"""T3 Code adapter: the threads of the T3 Code app on this PC, whichever agent works in them.

Surface (surveyed + live-verified 2026-12-25, T3 Code 0.1.18-nightly.20261222):
- <home>/userdata/server-runtime.json says where its server listens ({origin, pid, port, serverVersion}).
  home = %T3CODE_HOME% or ~/.t3
- <home>/bin/t3.cmd is the app's own command, which the app writes and renews by itself. t3.codes/install.ps1 unpacks the
  command line version into <home>/runtime/versions/<version> instead, and puts a t3.cmd that runs it in ~/.local/bin.
- read: GET /api/orchestration/shell (every thread of every project, 12-30 ms) and .../threads/<id>/transcript.
  The command hands out a session for that which can only read and ends after an hour
  (`t3 auth session issue --scope orchestration:read`, 0.3 s). It is kept in memory, never on the disk, goes only to
  127.0.0.1, and is given back at the end. The app lists it under Settings, Sharing & access.
- write: `t3 thread send <thread> -` and `t3 thread start <project> -` (0.4 s). The text goes in through stdin and
  never stands on a command line. A busy thread gets it as its next turn; one that asked something takes it as the answer.
- open: the link t3code://threads/<environment>/<thread>, given to the app itself (0.3 s).
"""
from __future__ import annotations

import contextlib
import hashlib
import http.client
import json
import os
import re
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path, PureWindowsPath
from typing import Callable, List, Optional
from urllib.parse import quote

import psutil

from .. import leaving, link_files, t3_tools
from ..core import (IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, Needs, NotOpen, ThreadList, frame_text, parse_frame,
                    receipt_for, rest_state, strip_frame, when)

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_PROTOCOL = "2"
_STARTING = threading.Lock()
_FIRST_PROJECT = threading.Lock()
_HOUR = 3600
_LIVE = {"preparing", "queued", "starting", "running", "waiting"}
_ID = re.compile(r"[\w:.-]{1,200}")
_MODEL = re.compile(r"[\w:./+\[\]-]{1,200}")       # "openai/gpt-oss-120b", "opus[1m]"
_TITLE = re.compile(r"\w[\w '-]{0,79}")
_VERSION = re.compile(r"\d+\.\d+\.\d+(?:-[\w.]+)?")
_SHIM = re.compile(r'@echo off\r?\n"([^"\r\n]+)" %\*\s*')      # exactly as t3.codes/install.ps1 writes it
_HERMES = {"hermes", "hermesagent", "hermes-agent", "hermes_agent"}
_UNCERTAIN = "t3: I could not verify what T3 Code received. Check the thread before sending again"
_NO_MODEL = "T3 Code has no model for that project yet. Open T3 Code, sign in to a provider and pick a model there, then ask again."
_ABSENT = "I can't find T3 Code on this PC. Install it from t3.codes, then ask again."


class _NoGenerateTitle(ConnectError):
    """The command rejected this flag before trying to create a thread."""


def _home() -> str:
    return os.environ.get("T3CODE_HOME") or os.path.join(os.path.expanduser("~"), ".t3")


def _stamp(*parts) -> str:
    """Stable across Python processes. Only an equality check, never permission to operate."""
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class T3Adapter(Adapter):
    name = "t3"
    client_receipts = True
    checks_dispatch = True
    checks_project = True
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")

    def __init__(self, home: Optional[str] = None):
        self._home = _home() if home is None else home
        self.can_read: Optional[Callable[[dict], bool]] = None
        self._lock = threading.Lock()
        self._denied = False
        self._server = None
        self._closed = False
        self._session: Optional[dict] = None        # {"id", "token", "port", "pid", "ends"}
        self._last = (0.0, None)                    # when the threads were read, and they
        self._env = ("", "")                        # (server, the id its links have)

    # ------------------------------------------------------------------ the app

    def available(self) -> bool:
        return os.path.isfile(self._command())

    def _command(self) -> str:
        desktop = os.path.join(self._home, "bin", "t3.cmd" if os.name == "nt" else "t3")
        if os.name == "nt" and not os.path.isfile(desktop):
            return self._cli() or desktop
        return desktop

    def _cli(self) -> str:
        """The command line version, only from its fixed places in the T3 home. A t3 elsewhere on PATH is never run."""
        own = os.path.join(self._home, "bin", "t3.exe")
        if os.path.isfile(own):
            return own
        versions = os.path.join(self._home, "runtime", "versions")
        found = {}
        try:
            for name in os.listdir(versions):
                exe, mark = (os.path.join(versions, name, part) for part in ("t3.exe", ".install-complete"))
                # The installer writes the mark last. One it is still unpacking, or a link, does not count.
                if (_VERSION.fullmatch(name) and os.path.isfile(exe) and not os.path.islink(exe) and os.path.isfile(mark)
                        and os.path.normcase(os.path.realpath(exe)) == os.path.normcase(os.path.realpath(versions) + os.sep + name + os.sep + "t3.exe")):
                    found[os.path.normcase(exe)] = os.path.getmtime(mark), exe
            with open(os.path.join(os.path.expanduser("~"), ".local", "bin", "t3.cmd"), encoding="utf-8") as fh:
                shim = _SHIM.fullmatch(fh.read(2000))
            if shim and (chosen := found.get(os.path.normcase(os.path.normpath(shim[1])))):
                return chosen[1]                    # the one he gets when he types t3
        except (OSError, ValueError):
            pass
        return max(found.values())[1] if found else ""

    def _check_access(self) -> None:
        if self._denied:
            # Hub passes only the message to horizon.sessions. "Permission denied" ends a standing watch.
            raise ConnectError("t3: permission denied. Restart TerpPilot to try again")

    def _left(self) -> dict:
        """What its file says. That stays behind when T3 Code is ended the hard way."""
        self._check_access()
        try:
            with open(os.path.join(self._home, "userdata", "server-runtime.json"), encoding="utf-8") as fh:
                d = json.load(fh)
            port, pid = int(d["port"]), int(d.get("pid") or 0)
        except (OSError, ValueError, KeyError, TypeError):
            raise NotOpen("t3: T3 Code is not open")
        return {"port": port, "pid": pid, "version": str(d.get("serverVersion") or "")}

    def _runtime(self) -> dict:
        """Where its server listens right now."""
        now = self._left()
        if self._ended(now["pid"]):
            raise NotOpen("t3: T3 Code is not open")
        return now

    def _ended(self, pid: int) -> bool:
        """Is its server certainly gone? If in doubt its port tells, but Windows takes two seconds to say that nobody is there."""
        try:
            if pid <= 0 or psutil.pid_exists(pid):
                return False
        except (OSError, OverflowError):
            return False
        # A server on Linux, also in WSL, leaves this folder in its home. Its process ids mean nothing here.
        return not os.path.isdir(os.path.join(self._home, "userdata", "server-owner-machines"))

    def runtime_key(self) -> tuple:
        """Local identity for an in-flight choice, with no sign-in or session details."""
        now = self._runtime()
        return self._home, now["port"], now["pid"], now["version"]

    def _ready(self):
        """The runtime file may survive an exit, or precede the listener at startup."""
        try:
            current = self._runtime()
            port = current["port"]
            if not 0 < port <= 65535:
                return False
            if os.name == "nt" and self._command().lower().endswith(".exe"):
                # The standalone server leaves its runtime file on exit.
                # Never probe a dead owner's port, even if it has been reused.
                import psutil
                if current["pid"] <= 0 or not psutil.pid_exists(current["pid"]):
                    return False
            status, data = self._ask("/.well-known/t3/environment", port=port, timeout=.75)
            if current != self._runtime():
                return False
        except NotOpen:
            return False
        try:
            ident = json.loads(data)["environmentId"] if status == 200 else None
        except (ValueError, TypeError, KeyError, RecursionError):
            ident = None
        if not isinstance(ident, str) or not _ID.fullmatch(ident):
            raise ConnectError("I couldn't verify the running T3 Code server.")
        return True

    def ensure_outbound(self, cancelled):
        """Start only this installation, without a prompt, project or message on its command line."""
        def check():
            if self._closed or cancelled():
                raise ConnectError("Stopped.")
            self._check_access()

        check()
        if not self.available():                # what it left behind can still name a server
            raise Needs(_ABSENT)
        ready = self._ready()
        check()
        if ready:
            return
        exe = self._window()
        if not exe and os.name == "nt" and self._command().lower().endswith(".exe"):
            with _STARTING:
                check()
                if self._ready():
                    check()
                    return
                return self._standalone(check)
        if not exe or not os.path.isabs(exe) or Path(exe).name.lower() not in (
                "t3 code.exe", "t3code.exe", "t3-code.exe", "t3 code (nightly).exe", "t3 code (alpha).exe"):
            raise NotOpen("I couldn't verify the installed T3 Code app.")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ELECTRON_", "T3CODE_"))}
        env["T3CODE_HOME"] = self._home
        if exe != self._window():
            raise ConnectError("Stopped.")
        check()
        try:
            subprocess.Popen([exe], cwd=self._home, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        except OSError:
            raise NotOpen("T3 Code couldn't start. Nothing was sent.") from None
        until = time.monotonic() + 25
        while True:
            check()
            if time.monotonic() >= until:
                raise NotOpen("T3 Code didn't become ready. Nothing was sent.")
            if self._ready():
                check()
                return
            time.sleep(.15)

    def _standalone(self, check):
        """One private loopback server for this adapter. Never add a project or install a service."""
        import psutil
        import win32job

        exe = self._command()
        if (self._closed or not os.path.isabs(self._home) or exe != self._cli()
                or not os.path.isfile(exe) or os.path.islink(exe)):
            raise NotOpen("T3 Code is unavailable.")

        def identity():
            info = os.stat(exe, follow_symlinks=False)
            return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

        original = identity()
        if self._server:
            if self._server[0].poll() is None:
                raise NotOpen("The existing T3 Code server isn't ready.")
            self._retire_server()

        def inactive():
            check()
            if self._closed or self._command() != exe:
                raise NotOpen("T3 Code changed during startup.")
            try:
                pid = self._left()["pid"]
            except NotOpen:
                if os.path.lexists(os.path.join(self._home, "userdata", "server-runtime.json")):
                    raise NotOpen("I couldn't verify the previous T3 Code server.") from None
            else:
                if pid <= 0 or psutil.pid_exists(pid):
                    raise NotOpen("A T3 Code server may already be starting.")

        inactive()
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ELECTRON_", "T3CODE_", "VITE_"))}
        env["T3CODE_HOME"] = self._home
        env.update(T3CODE_TELEMETRY_ENABLED="false", T3CODE_TELEMETRY_TIER="off")
        argv = [exe, "serve", "--host", "127.0.0.1", "--port", str(port),
                "--base-dir", self._home, "--no-browser"]
        folder = tempfile.mkdtemp(prefix="terppilot-t3-")
        proc = job = None
        try:
            job = win32job.CreateJobObject(None, "")
            kind = win32job.JobObjectExtendedLimitInformation
            limits = win32job.QueryInformationJobObject(job, kind)
            limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(job, kind, limits)
            inactive()
            check()
            if self._closed or identity() != original:
                raise NotOpen("T3 Code changed during startup.")
            proc = subprocess.Popen(argv, cwd=folder, env=env, shell=False, creationflags=_NO_WINDOW | 4,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            win32job.AssignProcessToJobObject(job, int(proc._handle))
            check()
            if self._closed or identity() != original:
                raise NotOpen("T3 Code changed during startup.")
            psutil.Process(proc.pid).resume()
            end = time.monotonic() + 25
            while proc.poll() is None and time.monotonic() < end:
                check()
                try:
                    now = self._runtime()
                except NotOpen:
                    now = None
                if now and now["pid"] == proc.pid and now["port"] == port and self._ready():
                    check()
                    if (self._closed or proc.poll() is not None or self._runtime() != now
                            or self._command() != exe or identity() != original):
                        break
                    check()
                    self._server = proc, job, folder
                    return
                time.sleep(.15)
            raise NotOpen("T3 Code didn't become ready.")
        finally:
            if not self._server:
                self._dispose(proc, job, folder)

    @staticmethod
    def _dispose(proc, job, folder):
        if job is not None:
            job.Close()
        if proc is not None:
            try:
                if proc.poll() is None:
                    proc.terminate()
            except OSError:
                pass  # Closing the job may already have started termination.
            try:
                proc.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                pass
        # Windows can retain the child's working-directory handle briefly
        # after process exit. Only retry a sharing violation on the empty leaf.
        for delay in (0, .025, .075, .2, .4):
            if delay:
                time.sleep(delay)
            try:
                os.rmdir(folder)
                break
            except OSError as error:
                if getattr(error, "winerror", None) != 32:
                    break

    def _retire_server(self):
        server, self._server = self._server, None
        if server:
            self._dispose(*server)

    def _providers(self) -> dict:
        return self._settings()[0]

    def _settings(self) -> tuple:
        """One bounded read per snapshot. Keep no settings, paths or arguments in the rows."""
        try:
            data = link_files.read(Path(self._home) / "userdata" / "settings.json")
            if data is None:
                return {}, {}
            settings = json.loads(data.decode("utf-8-sig"), object_pairs_hook=t3_tools._unique, parse_constant=t3_tools._invalid_number)
            instances = t3_tools._child(settings, "providerInstances", {})
            if not isinstance(instances, dict):
                raise ValueError
            providers = {}
            for ident, entry in instances.items():
                key = ident.lower()
                if key in providers or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", ident) or not isinstance(entry, dict):
                    raise ValueError
                driver = t3_tools._child(entry, "driver", None)
                enabled = t3_tools._child(entry, "enabled", True)
                if not isinstance(driver, str) or not driver or type(enabled) is not bool:
                    raise ValueError
                hermes = False
                if driver == "acpRegistry":
                    config = t3_tools._child(entry, "config", {})
                    if t3_tools._child(config, "source", None) == "local":
                        path = t3_tools._child(config, "commandPath", None)
                        args = t3_tools._child(config, "commandArgs", [])
                        if t3_tools._local(path) or isinstance(path, str) and path.lower() in ("hermes.exe", "hermes-acp.exe"):
                            exe = PureWindowsPath(path).name.lower()
                            hermes = (exe == "hermes-acp.exe" and args == [] or exe == "hermes.exe" and args == ["acp"])
                providers[key] = (ident, enabled, hermes, _stamp(entry))
            projects = t3_tools._child(settings, "projectSettingsOverrides", {})
            if not isinstance(projects, dict):
                raise ValueError
            for project, override in projects.items():
                local = t3_tools._child(override, "providerInstances", {})
                if not isinstance(local, dict):
                    raise ValueError
                for ident, pref in local.items():
                    key = ident.lower()
                    enabled = t3_tools._child(pref, "enabled", None)
                    if enabled is None:
                        continue
                    configured, _, hermes, digest = providers.get(key, (ident, None, key in _HERMES, ""))
                    if configured != ident or type(enabled) is not bool or (project, key) in providers:
                        raise ValueError
                    providers[project, key] = (ident, enabled, hermes, digest)
            return providers, settings
        except (link_files.FileError, ValueError, RecursionError):
            raise ConnectError("t3: I could not verify the local provider settings") from None

    def _t3(self, *args: str, text: Optional[str] = None, timeout: float = 30.0, cancelled=None) -> dict:
        """Its own command. Only ids, fixed words and a title of plain letters may stand on the line: a .cmd file reads % and & in it as orders."""
        self._check_access()
        if not self.available():
            raise ConnectError("t3: its command is not there yet. Open T3 Code once, so that it writes it")
        if any(not {"--model": _MODEL, "--title": _TITLE}.get(before, _ID).fullmatch(a) for before, a in zip(("", *args), args)):
            raise ConnectError("t3: that is not the id of a thread or a project")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ELECTRON_", "T3CODE_"))}
        env["T3CODE_HOME"] = self._home
        command = [self._command(), *args, "--json"]
        data = (text or "").encode("utf-8", "replace")       # bytes keep every newline intact
        if cancelled and cancelled():
            raise ConnectError("Stopped, so nothing was sent.")
        try:
            if getattr(cancelled, "flight", None):
                r = self._handed(command, data, env, timeout, cancelled)
            else:
                r = subprocess.run(command, input=data, capture_output=True,
                                   env=env, cwd=self._home, timeout=timeout, creationflags=_NO_WINDOW)
        except subprocess.TimeoutExpired:
            if args[0] == "thread":
                raise ConnectError(_UNCERTAIN) from None
            raise ConnectError("t3: its command did not answer in time")
        except OSError as e:
            raise ConnectError(f"t3: its command cannot be started ({e.__class__.__name__})")
        if r.returncode:
            if args[0] == "thread":
                if "--generate-title" in args and re.match(rb"(?i)\s*(?:error:\s*)?(?:unknown|unrecognized) (?:flag|option)[: ]+['\"]?--generate-title\b", r.stderr):
                    raise _NoGenerateTitle("t3: this version cannot generate a title")
                # A disconnect after dispatch must not queue another send for when the app opens.
                raise ConnectError(_UNCERTAIN)
            self._refused((r.stderr + b"\n" + r.stdout).decode("utf-8", "replace"))
        try:
            got = json.loads(r.stdout)
            if not isinstance(got, dict):
                raise ValueError
            return got
        except ValueError:
            if args[0] == "thread":
                raise ConnectError(_UNCERTAIN) from None
            raise ConnectError("t3: its command answered in a way I do not know")

    def _handed(self, command, data, env, timeout, cancelled):
        """Its command takes a good part of a second to start. It gets the text only when it stands ready to read, so what he says until then still counts."""
        p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             env=env, cwd=self._home, creationflags=_NO_WINDOW)
        try:
            began = used = still = 0
            began = time.monotonic()
            while still < 3 and p.poll() is None and time.monotonic() - began < 2:
                if cancelled():
                    break
                spent = sum(self._spent(p.pid))
                still, used = still + 1 if spent == used and time.monotonic() - began > .1 else 0, spent
                time.sleep(.02)
            leaving.listen(cancelled)
            if leaving.last_look(cancelled):
                raise ConnectError("Stopped, so nothing was sent.")
            out, err = p.communicate(data, timeout=timeout)
        except BaseException:
            for child in self._family(p.pid):
                with contextlib.suppress(psutil.Error):
                    child.kill()
            p.kill()
            p.communicate()
            raise
        return subprocess.CompletedProcess(command, p.returncode, out, err)

    @staticmethod
    def _family(pid):
        try:
            return psutil.Process(pid).children(recursive=True)     # t3.cmd starts the real one
        except psutil.Error:
            return []

    @classmethod
    def _spent(cls, pid):
        for p in (psutil.Process(pid), *cls._family(pid)) if psutil.pid_exists(pid) else ():
            with contextlib.suppress(psutil.Error):
                yield sum(p.cpu_times()[:2])

    @staticmethod
    def _refused(said: str) -> None:
        said = [x.strip() for x in re.sub(r"\x1b\[[0-9;]*m", "", said).splitlines() if x.strip()]
        if any(re.search(r"(?i)unknown (?:subcommand|command|flag|option)|unrecognized", x) for x in said):
            raise ConnectError("t3: this T3 Code is too old for that. A newer version of it can do it")
        if any(re.search(r"(?i)not running|ECONNREFUSED|could not (?:reach|connect)|no running", x) for x in said):
            raise NotOpen("t3: T3 Code is not open")
        raise ConnectError("t3: " + (re.split(r"(?<=\w)\.(?:\s|$)", said[0])[0][:200] if said else "its command failed without a reason"))

    # ------------------------------------------------------------------ reads

    def _signed(self) -> dict:
        """The session that can only read. A new one before the old one ends, and when T3 Code was started again."""
        now = self._runtime()
        with self._lock:
            self._check_access()
            s = self._session
            if s and s["ends"] > time.time() + 60 and (s["port"], s["pid"]) == (now["port"], now["pid"]):
                return s
            got = self._t3("auth", "session", "issue", "--scope", "orchestration:read", "--ttl", "1h", "--label", "TerpPilot")
            if not got.get("token"):
                raise ConnectError("t3: it gave no access to its list of threads")
            self._session = dict(now, id=str(got.get("sessionId") or ""), token=str(got["token"]), ends=time.time() + _HOUR)
            return self._session

    def _ask(self, path: str, token: str = "", port: int = 0, timeout: float = 10):
        """Only ever to this PC, whatever address the app is told to use for others."""
        c = http.client.HTTPConnection("127.0.0.1", port or self._runtime()["port"], timeout=timeout)
        try:
            c.request("GET", path, headers={"Accept": "application/json", "x-t3-orchestration-protocol": _PROTOCOL,
                                            **({"Authorization": "Bearer " + token} if token else {})})
            r = c.getresponse()
            return r.status, r.read()
        except (OSError, http.client.HTTPException) as e:
            if isinstance(e, TimeoutError):
                raise ConnectError("t3: it did not answer in time")
            raise NotOpen("t3: T3 Code is not open")        # it ended just now, or another program has its process id
        finally:
            c.close()

    def _get(self, path: str) -> dict:
        s = self._signed()
        status, body = self._ask(path, s["token"], s["port"])
        if status in (401, 403):
            # Access may have been revoked. Neither this request nor a background poll should issue another session.
            with self._lock:
                if self._session is s:
                    self._denied = True
                    self._session = dict(s, token="")       # keep the id for close()
                    self._last = 0.0, None
        self._check_access()
        if status == 404:
            raise ConnectError("t3: that thread is gone")
        if status == 400:
            raise ConnectError("t3: this version of T3 Code speaks differently from the one I know")
        if status != 200:
            raise ConnectError(f"t3: it answered with an error ({status})")
        try:
            return json.loads(body)
        except ValueError:
            raise ConnectError("t3: it answered in a way I do not know")

    def _shell(self, old: float = 0.0) -> dict:
        """Every project and thread. old: this many seconds old is new enough. 0 asks in any case."""
        self._check_access()
        at, got = self._last
        if got is None or not old or time.time() - at > old:
            got = self._get("/api/orchestration/shell")
            self._last = time.time(), got
        return got

    def doctor(self) -> dict:
        out = {"app": "t3", "command": self._command() if self.available() else "(none)", "running": False}
        out["version"], s = self._runtime()["version"], self._shell()
        out.update(running=True, threads=len(s.get("threads", [])), projects=len(s.get("projects", [])))
        return out

    @staticmethod
    def _inside(t: dict) -> bool:
        """A subagent or a side chat. T3 Code shows these within another thread and not in its list."""
        of = t.get("lineage") or {}
        return of.get("relationshipToParent") == "subagent" or of.get("sideChat") is True

    @staticmethod
    def _asks(t: dict) -> bool:
        ask = t.get("pendingRuntimeRequest")
        return bool(ask) and ask.get("blocking") is not False

    @staticmethod
    def _works(t: dict) -> bool:
        return t.get("status") in _LIVE or bool(t.get("activityRunStatus"))

    def _state(self, t: dict, stuck: bool = False) -> str:
        if self._asks(t) or stuck:
            return NEEDS_YOU
        if self._works(t):
            return WORKING
        if t.get("settledOverride") == "settled":
            return IDLE
        return NEEDS_YOU if t.get("hasActionableProposedPlan") else rest_state(t.get("latestRunCompletedAt"))

    def list(self, limit: int = 20) -> List[dict]:
        return self._rows(self._shell(), self._providers(), limit)

    def _rows(self, s: dict, providers: dict, limit: int) -> List[dict]:
        threads = s.get("threads") if isinstance(s, dict) else None
        if not isinstance(threads, list):
            raise ConnectError("t3: incomplete thread list")
        ids = set()
        for t in threads:
            ident = t.get("id") if isinstance(t, dict) else None
            if not isinstance(ident, str) or not ident or ident in ids:
                raise ConnectError("t3: incomplete thread list")
            ids.add(ident)
        homes = {}
        for p in s.get("projects") or []:
            if p.get("deletedAt"):
                continue
            if p.get("id") in homes:
                raise ConnectError("t3: ambiguous project")
            homes[p.get("id")] = p
        all_ = [t for t in threads if not t.get("deletedAt") and not t.get("archivedAt")]
        # A helper's question belongs to its visible thread. Compare only
        # blocking request identities, independent of the shell's row order.
        stuck = {}
        for t in all_:
            if self._asks(t):
                root = t["lineage"].get("rootThreadId") if self._inside(t) else t["id"]
                requests = stuck.setdefault(root, set())
                request = t["pendingRuntimeRequest"].get("id")
                if isinstance(request, (str, int)) and request != "":
                    requests.add(_stamp(t["id"], request))
        rows, pulls, linked = [], {}, {}        # linked: only their numbers, also of those that it has not looked at yet
        for t in all_:                          # what its subagent opened belongs to the thread itself. "in": where it was really found, for that one can be private
            found = [" ".join(str(x or "").split()) for x in (t.get("title"), (homes.get(t.get("projectId")) or {}).get("title"))]
            root = (t.get("lineage") or {}).get("rootThreadId") if self._inside(t) else t["id"]
            # Keep one number per link. A second link on a helper may still be
            # unsynced even when the root already has a snapshot for that number.
            linked.setdefault(root, []).extend(p["number"] for p in t.get("pullRequests") or []
                                               if p.get("source") != "stack-dismissed" and type(p.get("number")) is int)
            pulls.setdefault(root, []).extend(dict(p, _source=(t["id"], t.get("projectId")), **{"in": found}) for p in self._pulls(t))
        for t in all_:
            if self._inside(t):
                continue
            home = homes.get(t.get("projectId")) or {}
            said = t.get("latestVisibleMessage") or {}
            seen = max(when(t.get("lastVisitedAt")), when((t.get("opens") or {}).get("openedAt")))
            rows.append({"app": "t3", "id": t["id"], "title": " ".join(str(t.get("title") or "").split()) or "(untitled)",
                         "status": t.get("status") or "?", "state": self._state(t, t["id"] in stuck),
                         "_stop_ref": t.get("latestRunId") if self._works(t) else None,
                         "updated": max(when(x) for x in (said.get("updatedAt"), t.get("latestUserMessageAt"), t.get("latestRunCompletedAt"), t.get("createdAt"))),
                         "steps": t.get("visibleItemCount") or 0, "extra": t.get("worktreePath") or home.get("workspaceRoot") or "",
                         "place": home.get("title") or "", "by": self._by(t, providers, listing=True), "_binding": self._binding(t, providers, home),
                         "seen": seen, "pulls": pulls[t["id"]], "linked": sorted(linked[t["id"]]), "_project": t.get("projectId") or ""})
            if requests := stuck.get(t["id"]):
                # Only current blockers, never a history or the original IDs.
                rows[-1]["_request"] = tuple(sorted(requests))
        rows.sort(key=lambda r: -r["updated"])
        return ThreadList(rows, limit)

    @staticmethod
    def _pulls(t: dict) -> List[dict]:
        """The pull requests that are linked to it, as T3 Code last saw them: it looks at an open one every one to five minutes. One it has not looked at yet is left out."""
        out, line = [], lambda x: " ".join(str(x or "").split())
        for p in t.get("pullRequests") or []:
            s = p.get("snapshot")
            if not s or type(p.get("number")) is not int or p.get("source") == "stack-dismissed":
                continue
            checks = s.get("checksState")
            out.append({"host": line(p.get("host")), "repo": line(p.get("repository")), "n": p["number"], "url": line(p.get("url")), "title": line(s.get("title")), "state": s.get("state") or "open", "draft": bool(s.get("isDraft")),
                        "checks": checks or "", "failed": [line(x) for x in (p.get("watch") or {}).get("failedChecks") or []] if checks == "failing" else [], "review": s.get("reviewDecision") or "",
                        "clash": s.get("mergeability") == "conflicting", "free": s.get("mergeability") == "mergeable", "behind": bool(s.get("rebaseRequired")),
                        "merged": when(s.get("mergedAt")), "closed": when(s.get("closedAt")), "at": when(s.get("syncedAt"))})
        return out

    @staticmethod
    def _instance(t, providers, who):
        return providers.get((t.get("projectId"), who), providers.get(who))

    @staticmethod
    def _by(t: dict, providers: dict, *, listing: bool = False) -> str:
        """A disabled instance still owns its history for privacy and panel labels."""
        ident = str((t.get("modelSelection") or {}).get("instanceId") or "")
        who = ident.lower()
        if entry := T3Adapter._instance(t, providers, who):
            configured, enabled, hermes, _ = entry
            if configured != ident or (not enabled and not listing):
                return ""
            if hermes:
                return "hermes"
            if who in _HERMES:
                return ""
        elif who in _HERMES:
            return "hermes"
        return next((name for start, name in (("claude", "claude"), ("codex", "codex"), ("antigravity", "agy"), ("grok", "grok")) if who.startswith(start)), who)

    def _provider_key(self, t: dict, providers: dict) -> str:
        model = t.get("modelSelection") or {}
        ident = str(model.get("instanceId") or "")
        return _stamp(str(self._home), ident, model.get("model"), self._instance(t, providers, ident.lower()))

    def _binding(self, t: dict, providers: dict, home: dict) -> list:
        """The destination survives a restart or generated title. A new question invalidates a send only."""
        ask = t.get("pendingRuntimeRequest")
        destination = _stamp(self._provider_key(t, providers), t["id"], t.get("createdAt"), t.get("projectId"),
                             home.get("title"), home.get("workspaceRoot"), t.get("worktreePath"))
        return [destination, _stamp(ask.get("id"), ask.get("kind"), ask.get("blocking"), ask.get("userOnly")) if ask else None]

    def _thread(self, conv: dict, *, writing: bool = False) -> dict:
        shell = self._shell()
        found = [t for t in shell.get("threads") or [] if t.get("id") == conv["id"]]
        if not found:
            raise ConnectError("t3: that thread is gone")
        if len(found) != 1:
            raise ConnectError("t3: that thread ID is ambiguous")
        live = found[0]
        homes = [p for p in shell.get("projects") or [] if p.get("id") == live.get("projectId") and not p.get("deletedAt")]
        if len(homes) != 1 or self._inside(live) or live.get("archivedAt") or live.get("deletedAt"):
            raise ConnectError("t3: that thread is no longer available")
        providers = self._providers()
        binding = self._binding(live, providers, homes[0])
        by = self._by(live, providers)
        title = " ".join(str(live.get("title") or "").split()) or "(untitled)"
        old = conv.get("_binding")
        if (not isinstance(old, list) or len(old) != 2 or old[0] != binding[0] or conv.get("app") != "t3"
                or conv.get("_project") != live.get("projectId") or conv.get("by") != by or not by
                or conv.get("place") != (homes[0].get("title") or "")
                or conv.get("extra") != (live.get("worktreePath") or homes[0].get("workspaceRoot") or "")
                or writing and old != binding
                or conv.get("title") != title and (writing or self.can_read is None)):
            raise ConnectError("t3: the thread or its question changed. Check it in T3 Code")
        if self.can_read and not self.can_read(dict(conv, title=title)):
            raise ConnectError("t3: this thread is private now")
        return live

    def marker(self, conv: dict):
        t = self._thread(conv)
        return t.get("updatedAt"), t.get("status"), t.get("visibleItemCount"), (t.get("pendingRuntimeRequest") or {}).get("id")

    def busy(self, conv: dict) -> bool:
        t = self._thread(conv)
        return self._works(t) or self._asks(t)

    def _transcript(self, conv: dict) -> list:
        self._thread(conv)
        body = self._get(f"/api/orchestration/threads/{quote(conv['id'], safe='')}/transcript")
        if body.get("threadId") != conv["id"] or not isinstance(body.get("items"), list):
            raise ConnectError("t3: I could not verify the transcript")
        self._thread(conv)  # A provider, project or privacy rule can change during the read.
        return body["items"]

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        out: List[dict] = []
        for x in self._transcript(conv):
            it = x.get("item") or {}
            m = self._entry(it, full)
            if m:
                out.append(dict(m, at=it.get("completedAt") or it.get("startedAt") or it.get("updatedAt")))
        return out[-last:]

    def _local_items(self, conv: dict):
        """Forked threads also show the parent's timeline. It cannot acknowledge a delivery here."""
        for x in self._transcript(conv):
            if not isinstance(x, dict) or not isinstance(x.get("item"), dict):
                raise ConnectError("t3: I could not verify the transcript")
            item = x["item"]
            if x.get("visibility") == "local" and x.get("sourceThreadId") == conv["id"] == item.get("threadId"):
                yield item

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """Find the local turn by native id, even after a restart or thousands of steps."""
        if not receipt.get("_destination") or (conv.get("_binding") or [None])[0] != receipt["_destination"]:
            raise ConnectError("t3: the original recipient cannot be verified")
        request, message = receipt.get("requestId"), receipt.get("id")
        if bool(request) == bool(message):
            raise ConnectError("t3: the original message cannot be verified")
        if msgs is None:
            msgs = []
            for item in self._local_items(conv):
                m = self._entry(item, True)
                if not m and item.get("type") == "user_message":
                    # Attachment-only messages also start a new turn.
                    m = dict(role="user", text="", client=item.get("messageId"))
                if m:
                    msgs.append(dict(m, _run=item.get("runId"),
                                     _question=item.get("requestId") if item["type"] == "user_input_request" else None))
        key, ident = ("_question", request) if request else ("client", message)
        matches = [i for i, m in enumerate(msgs) if m.get(key) == ident]
        if not matches:
            return -1, []  # A queued message may not be visible yet. Never fall back to its text.
        at = matches[0]
        run = msgs[at].get("_run")
        if len(matches) == 1 and run is None and receipt.get("runId"):
            return -1, []  # T3 can project a queued message before it has a run.
        if len(matches) != 1 or not isinstance(run, str) or not run.strip() or receipt.get("runId", run) != run:
            raise ConnectError("t3: I could not verify which run received the message")
        # Agents.after needs the next user boundary, but nothing written in reply to it.
        turn = [msgs[at]]
        for m in msgs[at + 1:]:
            if m["role"] in ("user", "inbox"):
                turn.append(m)
                break
            if m.get("_run") == run and not m.get("_question"):
                turn.append(m)
        return 0, turn

    @staticmethod
    def _entry(it: dict, full: bool) -> Optional[dict]:
        kind, text = it.get("type"), str(it.get("text") or "").strip()
        if kind == "user_message" and text:
            who = parse_frame(text) or ("another thread" if it.get("senderThreadId") else None)
            return {"role": "inbox" if who else "user", "text": strip_frame(text), "sender": who, "client": it.get("messageId")}
        if kind == "proposed_plan":
            text = str(it.get("markdown") or "").strip()
        if kind == "user_input_request":            # what it wants to know, as it would have written it
            text = " ".join(f"{q.get('question')}" + (f" ({', '.join(o.get('label') or '' for o in q['options'])})" if full and q.get("options") else "")
                            for q in it.get("questions") or [] if q.get("question"))
        if kind in ("assistant_message", "proposed_plan", "user_input_request") and text:
            return {"role": "agent", "text": text if full or len(text) <= 1500 else text[:1500] + " …", "sender": None}
        if kind == "command_execution" and it.get("input") and it.get("title") != "Workspace ready":
            text = "$ " + str(it["input"]).splitlines()[0][:200]
            if full and str(it.get("output") or "").strip():
                text += "\n" + str(it["output"]).strip()[:2000]
            return {"role": "command", "text": text, "sender": None}
        if kind == "approval_request":
            return {"role": "tools", "text": f"(wants an OK: {it.get('prompt') or it.get('reason') or it.get('requestKind') or 'a step'})"[:300], "sender": None}
        if kind in ("dynamic_tool", "file_change", "file_search", "web_search", "subagent"):
            return {"role": "tools", "text": f"({it.get('toolName') or it.get('title') or kind.replace('_', ' ')})"[:200], "sender": None}
        if kind == "error":
            return {"role": "event", "text": str((it.get("failure") or {}).get("message") or it.get("title") or "It stopped with an error"), "sender": None}
        return None                                 # reasoning, checkpoints and the like are noise here

    def answer(self, conv: dict, receipt: dict) -> dict:
        a = super().answer(conv, receipt)
        t = self._thread(conv)
        if (a["done"] and not a["text"] and t.get("status") == "failed"
                and receipt.get("runId") and t.get("latestRunId") == receipt["runId"]):
            raise ConnectError("t3: it stopped with an error: " + str(t.get("lastError") or "it does not say which").strip()[:200].rstrip("."))
        return a

    # ------------------------------------------------------------------ writes

    def phone_question(self, conv: dict) -> str:
        """Only a single, current free-text question. Never a fixed choice or a permission."""
        ask = self._thread(conv, writing=True).get("pendingRuntimeRequest") or {}
        if ask.get("kind") != "user_input" or ask.get("userOnly") or not ask.get("id"):
            return ""
        _, question = self._input_question(conv, ask)
        if question.get("options") or not question.get("allowCustomAnswer", True):
            return ""
        return question["question"]

    def _input_question(self, conv: dict, ask: dict) -> tuple:
        reason = "t3: answer that question in T3 Code"
        matches = [it for it in self._local_items(conv) if it.get("requestId") == ask["id"]]
        if len(matches) != 1 or matches[0].get("type") != "user_input_request":
            raise ConnectError(reason)
        item = matches[0]
        run, questions = item.get("runId"), item.get("questions")
        if (not isinstance(run, str) or not run.strip() or item.get("status") not in ("pending", "waiting", "running")
                or item.get("questionAnswer") is not None or not isinstance(questions, list) or len(questions) != 1
                or not isinstance(questions[0], dict)):
            raise ConnectError(reason)
        question = questions[0]
        options = question.get("options")
        if (not question.get("id") or not question.get("question") or not isinstance(options, list)
                or type(question.get("allowCustomAnswer", True)) is not bool or type(question.get("multiSelect", False)) is not bool
                or question.get("multiSelect") and question.get("minSelections", 1) != 1):
            raise ConnectError(reason)
        return run, question

    def _question(self, conv: dict, ask: dict, text: str) -> tuple:
        """The CLI matches a fixed choice against the entire input. Only a verified choice can lose its frame."""
        run, question = self._input_question(conv, ask)
        options = question["options"]
        reason = "t3: answer that question in T3 Code"
        if "_phone_question" in conv and (options or question["question"] != conv["_phone_question"]
                                          or not question.get("allowCustomAnswer", True)):
            raise ConnectError(reason)
        # Like T3's messageAnswer: exact provider values win over trimmed labels.
        named = set()
        exact = False
        for option in options:
            label = option.get("label") if isinstance(option, dict) else None
            value = option.get("value", label) if isinstance(option, dict) else None
            if not isinstance(label, str) or not isinstance(value, str):
                raise ConnectError(reason)
            exact = exact or text == value
            if text.strip() in (label.strip(), value.strip()):
                named.add(value)
        if not text.strip() or (not exact and len(named) > 1) or (not named and question.get("allowCustomAnswer") is False):
            raise ConnectError(reason)
        return run, exact or bool(named)

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *,
             cancelled: Optional[Callable[[], bool]] = None) -> dict:
        self._runtime()                             # not open: said at once, and by its right name
        if not _ID.fullmatch(conv["id"]):
            raise ConnectError("t3: that is not the id of a thread or a project")
        # The CLI treats a pending question as the recipient of this text. Recheck it immediately before writing.
        live = self._thread(conv, writing=True)
        ask = dict(live.get("pendingRuntimeRequest") or {})  # Keep the verified id through the transcript read and dispatch.
        if ask.get("userOnly") or ask and (not isinstance(ask.get("id"), str) or not ask["id"].strip()):
            raise ConnectError("t3: the thread or its question changed. Check it in T3 Code")
        if (ask or "_phone_question" in conv) and ask.get("kind") != "user_input":
            raise ConnectError("t3: handle that request in T3 Code")
        receipt = receipt_for(text, _destination=conv["_binding"][0])
        if cancelled and cancelled():
            raise ConnectError("Stopped, so nothing was sent.")
        wire = frame_text(text, sender, note)
        if ask:
            run, literal = self._question(conv, ask, text)
            if literal:
                wire = text
            current = self._thread(conv, writing=True)  # The request may have changed during the transcript read.
            if current.get("activeRunId") not in (None, run):
                raise ConnectError("t3: the question changed. Check it in T3 Code")
            if cancelled and cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
        got = self._t3("thread", "send", conv["id"], "-", text=wire, cancelled=cancelled)
        self._last = 0.0, None
        if got.get("threadId") != conv["id"]:
            raise ConnectError(_UNCERTAIN)
        if ask:
            if got.get("delivery") != "answered" or got.get("requestId") != ask["id"]:
                raise ConnectError(_UNCERTAIN)
            return dict(receipt, id=None, requestId=ask["id"], runId=run)
        if (got.get("delivery") not in ("queued", "started") or not isinstance(got.get("messageId"), str)
                or not got["messageId"].strip() or not isinstance(got.get("runId"), str) or not got["runId"].strip()):
            raise ConnectError(_UNCERTAIN)
        return dict(receipt, id=got["messageId"], runId=got["runId"])

    @staticmethod
    def first_folder(text):
        from pathlib import Path
        m = re.fullmatch(r"(?ai)(?:please )?(?:add|register) (?:the |a )?(?:project |workspace )?folder "
                         r"([a-z])(?::| colon)((?:(?:\\| backslash )[a-z0-9_][a-z0-9_-]{0,62}){1,16})[.]?", text)
        if m:
            return Path(m[1].upper() + ":" + re.sub("(?i) backslash ", lambda _: "\\", m[2]))

    def first_setup(self):
        return (os.name == "nt" and os.path.isabs(self._home)
                and self._command() == self._cli()
                and self._shell().get("projects") == [])

    def add_first(self, path, blocked):
        """Explicit first-folder setup only. No chat, send, inferred folder or retry."""
        from contextlib import ExitStack
        from pathlib import Path
        from ..link_files import _parents, files
        if blocked() or self.first_folder("add project folder " + str(path)) != path:
            raise ConnectError("Unverified project path.")
        exe = self._cli()

        def identity():
            info = os.stat(exe, follow_symlinks=False)
            if info.st_file_attributes & 0x400 or not os.path.isfile(exe):
                raise ConnectError("T3 Code changed.")
            return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

        if not exe or self._command() != exe or not os.path.isabs(self._home):
            raise ConnectError("Standalone T3 Code required.")
        with _FIRST_PROJECT, ExitStack() as stack:
            try:
                if not _parents(path / "check", stack) or not _parents(Path(exe), stack):
                    raise ConnectError("Missing folder or CLI.")
            except (ValueError, files.error):
                raise ConnectError("Unverified folder or CLI.") from None
            before = identity()
            if blocked() or self._command() != exe:
                raise ConnectError("T3 Code changed.")
            self.ensure_outbound(blocked)
            runtime = self.runtime_key()
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ELECTRON_", "T3CODE_", "VITE_"))}
            env.update(T3CODE_HOME=self._home, T3CODE_TELEMETRY_ENABLED="false", T3CODE_TELEMETRY_TIER="off")
            if (blocked() or not self.first_setup() or runtime != self.runtime_key()
                    or self._closed or before != identity() or blocked()):
                raise ConnectError("T3 Code isn't ready for first project setup.")
            try:
                result = subprocess.run([exe, "project", "add", str(path), "--title", path.name],
                                        input=b"", capture_output=True, shell=False, cwd=self._home,
                                        env=env, timeout=8, creationflags=_NO_WINDOW)
            except subprocess.TimeoutExpired:
                raise ConnectError("Unverified project setup.") from None
            if result.returncode or blocked():
                raise ConnectError("Unverified project setup.")
            rows = self.projects(fresh=True)
            if (len(rows) != 1 or rows[0]["title"] != path.name or Path(rows[0]["folder"]) != path
                    or runtime != self.runtime_key() or blocked()):
                raise ConnectError("Unverified project setup.")

    def projects(self, *, fresh: bool = False) -> List[dict]:
        """[{"id", "title", "folder"}]"""
        return self._projects(self._shell(0 if fresh else 5))

    @staticmethod
    def _projects(shell: dict) -> List[dict]:
        return [{"id": p["id"], "title": p.get("title") or "", "folder": p.get("workspaceRoot") or ""} for p in shell.get("projects") or []
                if p.get("id") and not p.get("deletedAt")]

    def launch_key(self, project: str, model: Optional[str] = None) -> tuple:
        """For approval: the actual provider family and a transient identity to recheck before launch."""
        return self._selection(project, model, self._shell())[1]

    @staticmethod
    def _preferred(settings, project, shell, want):
        """T3 0.1.18's projectSettings.ts. A stored null clears the default. Once
        folded, the old project row no longer controls the composer."""
        get = t3_tools._child
        try:
            local = get(get(settings, "projectSettingsOverrides", {}), project, {})
            folded = get(settings, "projectSettingsFolded", False)
            if type(folded) is not bool:
                raise ValueError
            row = next((p for p in shell.get("projects") or [] if p.get("id") == project and not p.get("deletedAt")), {})
            legacy = None if folded else row.get("defaultModelSelection")
            pick = get(local, "defaultModelSelection", legacy or get(settings, "defaultModelSelection", None))
            if pick is None:
                if not want and "defaultModelSelection" in local:
                    raise ConnectError("t3: Choose a model for this project in T3 Code first")
                return None, False
            ident, model = get(pick, "instanceId", None), get(pick, "model", None)
            if ident is None:
                ident = get(pick, "provider", None)
            if isinstance(model, str):
                model = model.strip()
            if not isinstance(ident, str) or not _ID.fullmatch(ident) or not isinstance(model, str) or not _MODEL.fullmatch(model):
                raise ValueError
            return dict(instanceId=ident, model=model, options=get(pick, "options", None)), (
                "defaultModelSelection" in local or not legacy or bool(get(settings, "fallbackModelSelection", None)))
        except ValueError:
            raise ConnectError("t3: I could not verify the project's model settings") from None

    @staticmethod
    def _visible(settings, pick):
        """Apply catalog visibility to the actual choice, including one from history."""
        get = t3_tools._child
        ident, model = pick["instanceId"], pick["model"]
        try:
            hidden = get(get(get(settings, "providerModelPreferences", {}), ident, {}), "hiddenModels", [])
            if not isinstance(hidden, list):
                raise ValueError
            if model in hidden:
                entry = get(get(settings, "providerInstances", {}), ident, {})
                custom = get(get(entry, "config", {}), "customModels", [])
                # A custom slug stays visible in T3 even if its catalog counterpart is hidden.
                if not isinstance(custom, list):
                    raise ValueError
                names = (item.get("slug") if isinstance(item, dict) else item for item in custom)
                if not any(isinstance(name, str) and name.strip() == model for name in names):
                    raise ConnectError("t3: choose a visible model for this project in T3 Code")
        except ValueError:
            raise ConnectError("t3: I could not verify which models are visible") from None

    def _selection(self, project: str, model: Optional[str], shell: dict) -> tuple:
        providers, settings = self._settings()
        default, pin = self._preferred(settings, project, shell, model)
        flags = self._model(project, model, shell, providers, default)
        pick = dict(instanceId=flags[1], model=flags[3]) if flags else default
        if not pick:
            raise Needs(_NO_MODEL)
        self._visible(settings, pick)
        selected = dict(projectId=project, modelSelection=pick)
        by = self._by(selected, providers)
        if not by:
            raise ConnectError("t3: the selected provider is disabled or could not be verified")
        options = None
        if default and (pick["instanceId"], pick["model"]) == (default["instanceId"], default["model"]):
            options = default["options"]
            # Keep settings out of process arguments. T3 applies its own options
            # when launched without flags. A usage fallback could redirect it.
            if options:
                if settings.get("fallbackModelSelection"):
                    raise ConnectError("t3: a fallback could switch models. Start this thread in T3 Code, then ask me to message it")
                flags = ()
            elif pin:
                flags = "--provider", pick["instanceId"], "--model", pick["model"]
        return flags, (by, self._provider_key(selected, providers), _stamp(options))

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled: Optional[Callable[[], bool]] = None,
            expected_project: Optional[dict] = None, expected_runtime: Optional[tuple] = None, expected_provider: Optional[tuple] = None) -> dict:
        """cwd: the folder of a project, or its id. model: "opus" or "codex", as he says it. Without a title T3 Code finds one itself, so that nothing of the text stands on the command line."""
        runtime = self.runtime_key() if expected_runtime is None else expected_runtime
        where = dict(expected_project) if expected_project is not None else None
        provider = expected_provider
        prior = set()
        receipt = receipt_for(text)
        name = " ".join(re.sub(r"[^\w '-]+", " ", (title or text.strip()).replace("\u2019", "'")).split())[:60].strip(" '-")
        told = frame_text(text, sender, note)

        def check():
            if cancelled and cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
            if self.runtime_key() != runtime:
                raise ConnectError("t3: T3 Code restarted or changed. Choose the project again")

        def start(*more):
            nonlocal where, provider
            check()
            # One uncached snapshot for both the destination and the provider, including on the older CLI fallback.
            shell = self._shell()
            matches = [p for p in self._projects(shell) if cwd and (cwd == p["id"] or p["folder"] and
                       os.path.normcase(os.path.normpath(cwd)) == os.path.normcase(os.path.normpath(p["folder"])))]
            if not matches:
                raise ConnectError("t3: that folder is no project in T3 Code")
            if len(matches) != 1 or where is not None and where != matches[0]:
                raise ConnectError("t3: the project changed or is ambiguous. Choose it again")
            where = matches[0]
            pick, selected = self._selection(where["id"], model, shell)
            if provider is not None and selected != provider:
                raise ConnectError("t3: the provider or model changed. Choose it again")
            provider = selected
            prior.update(t.get("id") for t in shell.get("threads") or [])
            check()
            # Command resolution can outlast the runtime we just checked.
            options = {"cancelled": leaving.carry(lambda: self.runtime_key() != runtime or cancelled(), cancelled)} if cancelled is not None else {}
            return self._t3("thread", "start", where["id"], "-", *more, *pick, text=told, **options)

        if title and name:
            got = start("--title", name)
        else:                                       # with none at all it is called like the first line, and that is who it is from
            try:
                got = start("--title", "New thread", "--generate-title")
            except _NoGenerateTitle:
                got = start("--title", "New thread")
        self._last = 0.0, None
        ident, run = got.get("threadId"), got.get("runId")
        if (got.get("projectId") != where["id"] or not isinstance(ident, str) or not _ID.fullmatch(ident)
                or ident in prior or not isinstance(run, str) or not run.strip()):
            raise ConnectError(_UNCERTAIN)
        # The launch response names a run, not a message. Resolve the actual row and its first local message.
        # Losing the connection now is an uncertain write, never a reason to queue another launch.
        try:
            check()
            shell, providers = self._shell(), self._providers()
            threads = shell["threads"]
            live = next(t for t in threads if t["id"] == ident)
            if (live.get("projectId") != where["id"] or where not in self._projects(shell)
                    or self._provider_key(live, providers) != provider[1]):
                raise ConnectError(_UNCERTAIN)
            row = next(r for r in self._rows(shell, providers, len(threads)) if r["id"] == ident)
            messages = [it for it in self._local_items(row) if it.get("type") == "user_message" and it.get("runId") == run]
            if (len(messages) != 1 or messages[0].get("text") != told.strip()
                    or not isinstance(messages[0].get("messageId"), str) or not messages[0]["messageId"].strip()):
                raise ConnectError(_UNCERTAIN)
            check()
        except (ConnectError, StopIteration, KeyError, TypeError, AttributeError):
            raise ConnectError(_UNCERTAIN) from None
        receipt.update(id=messages[0]["messageId"], runId=run, _destination=row["_binding"][0])
        return dict(row, receipt=receipt)

    def _model(self, project: str, want: Optional[str], shell: dict, providers: dict, default: Optional[dict]) -> tuple:
        """Use the project default first, then the most recent matching local selection."""
        if not want and default:
            return ()
        asked = [w for w in re.findall(r"[a-z]+|\d+", (want or "").lower()) if w not in ("the", "a", "model", "latest", "newest", "code", "with", "t")]
        hermes = "hermes" in asked or "hermesagent" in asked
        if hermes:
            asked = [w for w in asked if w not in ("hermes", "hermesagent", "agent")]
        version = " ".join(w for w in asked if w.isdigit())             # "6.3" and "6" are that, and "3" or "3.6" is not

        def words(name):
            return re.findall(r"[a-z]+|\d+", name.lower())
        used = sorted((t for t in shell.get("threads") or [] if not self._inside(t) and t.get("modelSelection") and not t.get("deletedAt")),
                      key=lambda t: (t.get("projectId") == project, when(t.get("latestUserMessageAt")) or when(t.get("createdAt"))), reverse=True)
        if hermes and default:
            used.insert(0, {"projectId": project, "modelSelection": default})
        best = None
        for t in used:
            # An implicit choice must belong to a visible thread in this project.
            if not want and (t.get("projectId") != project or t.get("archivedAt")):
                continue
            by = self._by(t, providers)
            if hermes and by != "hermes":
                continue
            pick = str(t["modelSelection"].get("instanceId") or ""), str(t["modelSelection"].get("model") or "")
            if not _ID.fullmatch(pick[0]) or not _MODEL.fullmatch(pick[1]) or best and pick[0] != best[0]:
                continue
            provider, model = words(pick[0]), words(pick[1])
            terms = provider + model
            if not all(w in terms or w == by for w in asked if not w.isdigit()):
                continue
            if version and not re.search(rf"(?<!\d )\b{version}\b", " ".join(terms)):
                continue
            best = best or pick
            # A provider alone means the last model. It can also qualify the model on either side.
            if not asked or asked == provider or asked == [by]:
                break
            for name in (model, words(pick[1].rsplit("/", 1)[-1])):
                if any(asked == prefix + name or asked == name + prefix for prefix in ([], provider, [by])):
                    return "--provider", pick[0], "--model", pick[1]
        if best:
            return "--provider", best[0], "--model", best[1]
        if want:
            raise ConnectError(f"t3: none of your threads there works with {want[:40]!r} yet, so I do not know its full name. Pick it once in T3 Code")
        return ()

    # ------------------------------------------------------------------ its window

    def show(self, conv: dict) -> None:
        """Opens this thread in the app's window, as a click on a link to it does."""
        now = self._runtime()
        if self._env[0] != f"{now['port']}/{now['pid']}":
            status, body = self._ask("/.well-known/t3/environment", port=now["port"])
            try:
                self._env = f"{now['port']}/{now['pid']}", str(json.loads(body)["environmentId"]) if status == 200 else ""
            except (ValueError, KeyError, TypeError):
                self._env = "", ""
        exe = self._window()
        if not self._env[1] or not exe or not _ID.fullmatch(conv["id"]) or not _ID.fullmatch(self._env[1]):
            raise ConnectError("t3: I cannot open a thread in this version")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("ELECTRON_")}
        env["T3CODE_HOME"] = self._home
        try:
            subprocess.Popen([exe, f"t3code://threads/{quote(self._env[1], safe='')}/{quote(conv['id'], safe='')}"], env=env, cwd=self._home, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        except OSError as e:
            raise ConnectError(f"t3: its window cannot be started ({e.__class__.__name__})")

    def _window(self) -> str:
        """The program that its command runs: the app itself. Its own link handler would be the last T3 Code that was installed, and that can be another one."""
        launcher = self._command()
        if not launcher.lower().endswith(".cmd"):
            return ""  # The standalone CLI is not the Electron window or a script.
        try:
            with open(launcher, encoding="utf-8", errors="replace") as fh:
                exe = re.search(r'(?mi)^"([^"\r\n]+\.exe)" ', fh.read())
        except OSError:
            return ""
        return exe[1] if exe and os.path.isfile(exe[1]) else ""

    def close(self) -> None:
        self._closed = True
        with _STARTING:
            self._retire_server()
        s, self._session = self._session, None
        if not s or not _ID.fullmatch(s["id"]):
            return
        env = dict(os.environ, T3CODE_HOME=self._home)          # nobody waits for it: this program is closing
        try:
            subprocess.Popen([self._command(), "auth", "session", "revoke", s["id"]], env=env, cwd=self._home, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_NO_WINDOW)
        except OSError:
            pass                                    # it ends by itself within the hour
