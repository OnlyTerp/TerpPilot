"""Hands: a persistent connection to the installed Cua Driver.

One private runtime per process (cua-driver mcp), so this never touches the
shared daemon. Delivery stays in the background: no focus change, no real pointer.
"""
import contextlib
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

import gaming
import java
import parts
import terminal
import tk
from native import kind

LOOKS = {"list_windows", "list_apps", "get_window_state", "set_agent_cursor_enabled"}       # these change nothing, so they can simply be asked again
GONE = re.compile(r"no reviewed risk classification|unknown tool|tool not found", re.I)            # it says so before anything has happened
NEW = dict(right_click=lambda a: ("click", dict(a, button="right")), double_click=lambda a: ("click", dict(a, count=2)), set_agent_cursor_enabled=lambda a: ("set_agent_cursor", a),
           hotkey=lambda a: ("press_key", dict({k: v for k, v in a.items() if k != "keys"}, key=a["keys"][-1], modifiers=list(a["keys"][:-1]))))        # Cua Driver 0.86 has dropped these four and does them this way
AGAIN = 30              # seconds at most between two tries to start a driver that does not start. It begins with one second, for a crash is over soon, and doubles, for security software that stops it may show something each time
STUCK = 60              # seconds after which it is not slow any more but stuck. The longest real call takes ten
DRIVER = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Cua/cua-driver/bin/cua-driver.exe"


class Missing(Exception):
    """There is no driver right now. It never leaves this file: call() gives it as an ordinary failure."""


class Hands:
    p, version, missing, tell = None, "?", "", None         # missing: what is wrong with the driver, in words for him, while there is none

    def __init__(self, session="terppilot", driver=DRIVER):
        self.session, self.driver, self.lock, self.n = session, driver, threading.Lock(), 0
        self.begun, self.closed, self.started, self.cursor = None, False, 0.0, None        # begun: since when a call is running
        self.absent, self.told, self.failed = False, False, 0           # was the file itself gone at the last try; was he told; how many tries in a row were in vain
        threading.Thread(target=self.watch, daemon=True).start()        # first, because it can also hang while it starts
        with self.lock, contextlib.suppress(Missing):           # without it there is still talking, timers and questions, and it is tried again
            self.up()

    def up(self):
        """Start it, or say in plain words that there is none. He is told once, not with each request."""
        try:
            self.start()
            if self.cursor:
                with contextlib.suppress(RuntimeError):         # it runs, and only does not know this one
                    self.trade("tools/call", self.cursor)
            self.missing, self.failed = "", 0
        except (EOFError, OSError, RuntimeError, ValueError, KeyError) as e:
            self.end()
            self.failed += 1
            self.started, self.why, self.absent = time.monotonic(), repr(e)[:200], not os.path.isfile(self.driver)
            self.missing = ("Cua Driver, which clicks and types for me, is not on this PC. Run install.cmd -Keep in the TerpPilot folder to put it back" if self.absent else
                            "Cua Driver, which clicks and types for me, does not start. Run install.cmd -Keep in the TerpPilot folder, and if that does not help, cua-driver doctor")
            if self.absent or self.failed > 1:              # one crash is no news yet
                self.say()
            raise Missing(self.missing)

    def end(self):
        """What is left of one that failed. Nothing may be sent to it any more."""
        p, self.p = self.p, None
        if p:
            with contextlib.suppress(OSError):
                p.kill()

    def tells(self, tell):
        """From now on somebody can show him that there is no driver. Also when that was found out before."""
        self.tell = tell
        self.say()

    def say(self):
        if self.missing and self.tell and not self.told:
            self.told = True
            self.tell(self.missing)

    def start(self):
        self.started, self.gone = time.monotonic(), set()            # gone: what this driver does not have any more
        self.p = subprocess.Popen([str(self.driver), "mcp", "--legacy-mcp"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  creationflags=0x08000000,
                                  env=dict(os.environ, CUA_DRIVER_RS_TELEMETRY_ENABLED="false", CUA_TELEMETRY_ENABLED="false"))    # it reports usage unless told not to
        r = self.trade("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                    clientInfo=dict(name="terppilot", version=parts.version())))
        self.version = str((r.get("serverInfo") or {}).get("version") or "?")
        self.send(dict(jsonrpc="2.0", method="notifications/initialized"))

    def watch(self):
        """A driver that hangs would hold up everything for good. It is ended, and the next call starts a new one."""
        while not self.closed:
            time.sleep(2)
            begun = self.begun
            if begun and time.monotonic() - begun > STUCK and (p := self.p):
                p.kill()

    def again(self):
        """It ended: a crash, an update, the PC was asleep. A new one takes a tenth of a second, but not over and over."""
        if self.closed:
            raise RuntimeError("driver exited")
        if self.missing:                        # one that was put back is taken at once, one that will not start is left alone for a while
            if not (self.absent and os.path.isfile(self.driver)) and time.monotonic() < self.started + min(AGAIN, 2 ** min(self.failed - 1, 9)):
                raise Missing(self.missing)
        else:
            time.sleep(max(0, self.started + 1 - time.monotonic()))
        self.up()

    def send(self, message):
        self.p.stdin.write(json.dumps(message).encode() + b"\n")
        self.p.stdin.flush()

    def rpc(self, method, params):
        with self.lock:
            try:
                if self.p is None or self.p.poll() is not None:
                    self.again()
            except Missing as e:                # nothing was sent, so nothing was done
                return dict(isError=True, missing=True, content=[dict(type="text", text=str(e))])
            try:
                return self.trade(method, params)
            except (EOFError, OSError):
                try:
                    self.again()
                except Missing as e:
                    unsure = "" if params.get("name") in LOOKS else ". It ended during this step, so nobody knows whether the step still ran: look at the window first"
                    return dict(isError=True, missing=True, content=[dict(type="text", text=str(e) + unsure)])
                if params.get("name") in LOOKS:
                    try:
                        return self.trade(method, params)
                    except (EOFError, OSError):
                        return dict(isError=True, missing=True, content=[dict(type="text", text="Cua Driver, which clicks and types for me, ends as soon as it is asked something. Run install.cmd -Keep in the TerpPilot folder, and if that does not help, cua-driver doctor")])
                return dict(isError=True, content=[dict(type="text", text="the driver had to be started again just now, so nobody knows whether this step still ran. Look at the window before doing it again")])

    def trade(self, method, params):
        """One question, one answer. A command that a newer driver has dropped is asked for the way it wants it now."""
        name = params.get("name") if method == "tools/call" else None
        if name not in NEW:
            return self.swap(method, params)
        if name not in self.gone:
            try:
                r = self.swap(method, params)
                why = " ".join(str(p.get("text")) for p in r.get("content", [])) if r.get("isError") else ""
            except RuntimeError as e:
                r, why = None, str(e)
            if not GONE.search(why):
                if r is None:
                    raise RuntimeError(why)
                return r
            self.gone.add(name)
        now, arguments = NEW[name](params["arguments"])
        return self.swap(method, dict(params, name=now, arguments=arguments))

    def swap(self, method, params):
        self.n += 1
        self.begun = time.monotonic() + len(str(params)) / 40       # a long text takes a while to type
        try:
            self.send(dict(jsonrpc="2.0", id=self.n, method=method, params=params))
            while True:
                line = self.p.stdout.readline()
                if not line:
                    raise EOFError("driver exited")
                reply = json.loads(line)
                if reply.get("id") == self.n:
                    if "error" in reply:
                        raise RuntimeError(str(reply["error"])[:400])
                    return reply["result"]
        finally:
            self.begun = None

    def call(self, tool, **args):
        at = args.get("window_id") or (args.get("target") or {}).get("window_id")
        shut = tool not in ("bring_to_front", "list_windows") and gaming.closed(at, look=tool == "get_window_state" and args.get("include_accessibility_tree") is False)
        if shut:                                # not read, not pictured, not touched
            return dict(ok=False, text=shut, data={}, ms=0, image=None, private=True)
        if tool in ("type_text", "press_key", "hotkey") and (terminal.WINDOW.match(kind(at)) or kind(at) == terminal.MINTTY):
            return terminal.hands(self.pass_on, tool, args)
        if java.WINDOW.match(kind(at)):
            return java.hands(self.pass_on, tool, args)
        if kind(at) == tk.KIND:
            return tk.hands(self.pass_on, tool, args)
        return self.pass_on(tool, **args)

    def pass_on(self, tool, **args):
        start, params = time.perf_counter(), dict(name=tool, arguments=dict(args, session=self.session))
        if tool == "set_agent_cursor_enabled":
            self.cursor = params                # a new driver has to be told this again
        result = self.rpc("tools/call", params)
        ms = round(1000 * (time.perf_counter() - start), 1)
        text = "\n".join(p.get("text", "") for p in result.get("content", []) if p.get("type") == "text")
        image = next((p["data"] for p in result.get("content", []) if p.get("type") == "image"), None)
        return dict(ok=not result.get("isError"), text=text, data=result.get("structuredContent") or {}, ms=ms, image=image, **(dict(missing=True) if result.get("missing") else {}))

    def close(self):
        self.closed, p = True, self.p
        if p is None:
            return
        try:
            p.stdin.close()
            p.wait(5)
        except Exception:
            p.kill()
