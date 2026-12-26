"""Codex adapter — OpenAI Codex desktop app / CLI threads via the app-server protocol.

Surface (surveyed + live-verified 2026-12-08, codex 0.166.0):
- spawn `codex.exe app-server` (stdio), newline-delimited JSON-RPC, initialize with
  capabilities.experimentalApi=true (required for thread/queue/* methods).
- read: thread/list (useStateDbOnly), thread/read, thread/turns/list (itemsView "full").
- write: thread/queue/add (multi-process-safe queue table). If no running server
  drains the queue within a few seconds, thread/resume loads the thread into OUR
  server, which drains it itself (verified live).
- busy: thread/read status.type == active, or latest turn status == inProgress.
"""
from __future__ import annotations

import json
import os
import queue as queue_mod
import shutil
import subprocess
import threading
import time
import uuid
from typing import List, Optional

from .. import __version__, procs
from ..core import (DONE, IDLE, WORKING, Adapter, ConnectError, History, frame_text, parse_frame, receipt_for, rest_state,
                    strip_frame, when)

_ids = threading.Lock()
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _default_exe() -> Optional[str]:
    env = os.environ.get("CODEX_EXE")
    if env:
        return env
    pkg = os.path.join(os.path.expanduser("~"), ".codex", "packages", "standalone",
                       "current", "bin", "codex.exe" if os.name == "nt" else "codex")
    if os.path.isfile(pkg):
        return pkg
    return shutil.which("codex")


class AppServer:
    """One persistent codex.exe app-server child over stdio NDJSON JSON-RPC. Any thread may call it."""

    def __init__(self, argv: Optional[List[str]] = None):
        exe = _default_exe()
        if argv is None:
            if not exe:
                raise ConnectError("codex: CLI not found (set CODEX_EXE or install Codex)")
            argv = [exe, "app-server"]
        self.argv = argv
        self._p: Optional[subprocess.Popen] = None
        self._id = 0
        self._lock, self._write = threading.Lock(), threading.Lock()
        self._waiting: dict = {}                        # request id -> the queue its answer goes to
        self.turns: dict = {}                           # thread id -> status of the last turn that ended here
        self.ended = threading.Condition()

    def alive(self) -> bool:
        return self._p is not None and self._p.poll() is None

    def start(self) -> None:
        with self._lock:
            if self.alive():
                return
            try:
                self._p = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                           stderr=subprocess.DEVNULL, bufsize=0, creationflags=_NO_WINDOW)
            except OSError as e:
                raise ConnectError(f"codex: cannot start {self.argv[0]}: {e}")
            # A list of its own: what an old one started can hold its pipe open for seconds, and only then its reader ends.
            self._waiting = {}
            threading.Thread(target=self._reader, args=(self._p, self._waiting), daemon=True).start()
            try:
                self.init_result = self.call("initialize", {
                    "clientInfo": {"name": "agent-connect", "version": __version__},
                    "capabilities": {"experimentalApi": True}}, timeout=30)
                self._send({"method": "initialized", "params": {}})
            except ConnectError:
                self.close()                        # it runs, but refuses every call from now on: the next try needs a new one
                raise

    def _reader(self, p, waiting: dict) -> None:
        for line in iter(p.stdout.readline, b""):
            try:
                o = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue
            method = o.get("method")
            if method and "id" in o:
                # It asks for permission. Nobody sits in front of this process, so the answer is no;
                # the agent is told and goes on, instead of hanging for ever.
                self._send({"id": o["id"], "result": {"decision": "decline"}} if method.endswith("requestApproval")
                           else {"id": o["id"], "error": {"code": -32000, "message": "Nobody is here to answer."}})
            elif method == "turn/completed":
                with self.ended:
                    t = o.get("params") or {}
                    self.turns[t.get("threadId")] = (t.get("turn") or {}).get("status") or "completed"
                    self.ended.notify_all()
            elif (reply := waiting.pop(o.get("id"), None)) is not None:
                reply.put(o)                       # a timed-out request can disappear before its reply arrives
        for q in list(waiting.values()):          # it closed: nobody should wait for an answer
            q.put({"error": {"message": "Codex's helper closed"}})
        waiting.clear()
        with self.ended:
            self.ended.notify_all()

    def _send(self, obj: dict) -> None:
        try:
            with self._write:
                self._p.stdin.write(json.dumps(obj).encode() + b"\n")
                self._p.stdin.flush()
        except (OSError, ValueError, AttributeError) as e:
            raise ConnectError(f"codex: its helper is gone: {e}")

    def call(self, method: str, params: dict, timeout: float = 45.0) -> dict:
        q: "queue_mod.Queue" = queue_mod.Queue()
        with _ids:
            self._id += 1
            rid = self._id
        waiting = self._waiting
        waiting[rid] = q
        try:
            self._send({"method": method, "id": rid, "params": params})
            o = q.get(timeout=timeout)
        except queue_mod.Empty:
            raise ConnectError(f"codex: {method}: timed out")
        finally:
            waiting.pop(rid, None)
        if "error" in o:
            err = o["error"]
            raise ConnectError(f"codex: {method}: {err.get('message') or err}")
        return o.get("result") or {}

    def close(self) -> None:
        p, self._p = self._p, None
        if p is None:
            return
        try:
            p.terminate()
            p.wait(timeout=8)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


class CodexAdapter(Adapter):
    name = "codex"
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")
    # The watch asks for 80 rows, resolve() for 100. Share a deadline instead of
    # allowing every summary to block the next interactive list for 30 seconds.
    STATUS_LIMIT = 100
    STATUS_SECONDS = 1.5

    def __init__(self, argv: Optional[List[str]] = None):
        self._srv: Optional[AppServer] = None
        self._argv = argv
        self._lock = threading.Lock()
        self._working = set()
        self._finished = {}

    def _server(self) -> AppServer:
        """The one warm app-server; a new one when the old one has died."""
        with self._lock:
            if self._srv is None:
                self._srv = AppServer(self._argv)
            self._srv.start()
            return self._srv

    def close(self) -> None:
        if self._srv is not None:
            self._srv.close()

    def available(self) -> bool:
        return _default_exe() is not None or self._argv is not None

    def doctor(self) -> dict:
        exe = _default_exe()
        out = {"app": "codex", "exe": exe or "(none)", "running": False}
        pkg = os.path.join(os.path.expanduser("~"), ".codex", "packages", "standalone",
                           "current", "codex-package.json")
        try:
            with open(pkg, encoding="utf-8") as fh:
                out["version"] = json.load(fh).get("version")
        except (OSError, ValueError):
            pass
        srv = self._server()
        out["running"] = True
        out["codex_home"] = srv.init_result.get("codexHome")
        try:
            out["threads"] = len(self._threads(100))
        except ConnectError:
            out["threads"] = None
        return out

    # ------------------------------------------------------------------ reads

    def _threads(self, limit: int) -> List[dict]:
        # From Codex's own index. Without useStateDbOnly it first reads through every rollout file on the
        # disk (33 GB here): 24 s for a list that takes 60 ms.
        data = self._server().call("thread/list", {"limit": limit, "sortKey": "updated_at", "sortDirection": "desc",
                                                   "useStateDbOnly": True}, timeout=20).get("data")
        if not isinstance(data, list):
            raise ConnectError("codex: incomplete thread list")
        return data[:limit]

    def list(self, limit: int = 20) -> List[dict]:
        rows = []
        for t in self._threads(limit):
            preview = strip_frame(t.get("preview") or "").strip()
            title = t.get("name") or (preview.splitlines() or [""])[0][:80] or "(untitled)"
            rows.append({"app": "codex", "id": t.get("id"), "title": title, "status": (t.get("status") or {}).get("type") or "?",
                         "state": IDLE, "updated": t.get("updatedAt") or "",
                         "steps": t["turns"] if isinstance(t.get("turns"), int) else 0,
                         "extra": t.get("cwd") or "", "kind": t.get("originator") or "", "_path": t.get("path")})
        # The index knows our active turns. Desktop turns can belong to a different
        # process, so check the latest summary even beyond the first screen.
        end, left = time.monotonic() + self.STATUS_SECONDS, self.STATUS_LIMIT
        self._finished = {r["id"]: self._finished[r["id"]] for r in rows[:self.STATUS_LIMIT]
                          if r["status"] != "active" and r["id"] in self._finished}
        for r in rows:
            if r["status"] == "active":
                r["state"] = WORKING
            elif r["id"] in self._working or time.time() - when(r["updated"]) < 86400:
                left -= 1
                if left < 0:
                    raise ConnectError("codex: too many thread statuses for one check")
                # A slow first scan can resume past confirmed, unchanged completions.
                # Never cache a running turn or infer completion from a file date.
                stamp = self._stamp(r)
                if stamp and self._finished.get(r["id"]) == stamp:
                    r["state"] = rest_state(r["updated"])
                    continue
                self._finished.pop(r["id"], None)
                r["state"] = self._state(r, end)
                if stamp and r["state"] == DONE and self._stamp(r) == stamp:
                    self._finished[r["id"]] = stamp
        self._working = {r["id"] for r in rows if r["state"] == WORKING}
        return rows

    @staticmethod
    def _stamp(row):
        if row["_path"]:
            try:
                st = os.stat(row["_path"])
                return row["updated"], row["status"], st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns
            except OSError:
                pass

    def _state(self, conv: dict, end: float) -> str:
        """An incomplete scan must not replace the watch's last good observation."""
        def remaining():
            left = end - time.monotonic()
            if left <= 0:
                raise ConnectError("codex: thread status check timed out")
            return left

        srv, tid = self._server(), conv["id"]
        try:
            turn = self._last_turn(srv, tid, timeout=remaining())
        except ConnectError:
            turn = {}                              # some servers refuse a summary during a live turn
        if turn is None and tid not in self._working:
            return IDLE                            # an empty thread has not finished a job
        status = (turn or {}).get("status")
        if status == "completed":
            return rest_state(conv["updated"])
        if status in ("failed", "interrupted"):
            return IDLE
        if status == "inProgress":
            try:
                if time.time() - os.path.getmtime(conv.get("_path") or "") < 1800:
                    return WORKING
            except OSError:
                return WORKING
        thread = srv.call("thread/read", {"threadId": tid, "includeTurns": False}, timeout=remaining()).get("thread") or {}
        live = (thread.get("status") or {}).get("type")
        if live == "active":
            return WORKING
        if status == "inProgress" and live in ("idle", "notLoaded"):
            return IDLE                            # an abandoned rollout can stay inProgress indefinitely
        raise ConnectError("codex: incomplete thread status")

    def _last_turn(self, srv: AppServer, tid: str, full: bool = False, timeout: float = 30) -> Optional[dict]:
        r = srv.call("thread/turns/list", {"threadId": tid, "limit": 1, "sortDirection": "desc",
                                           "itemsView": "full" if full else "summary"},
                     timeout=timeout)
        data = r.get("data")
        if not isinstance(data, list) or data and not isinstance(data[0], dict):
            raise ConnectError("codex: incomplete turn summary")
        return data[0] if data else None

    def read(self, conv: dict, last: int = 20, full: bool = False) -> List[dict]:
        srv = self._server()
        need_turns = min(10, max(2, last // 4 + 1))
        r = srv.call("thread/turns/list", {"threadId": conv["id"], "limit": need_turns,
                                           "sortDirection": "desc", "itemsView": "full"},
                     timeout=45)
        turns = list(reversed(r.get("data", [])))  # chronological
        out: List[dict] = []
        for turn in turns:
            for it in turn.get("items", []):
                t = it.get("type")
                at = it.get("completedAtMs") or it.get("startedAtMs")
                if t == "userMessage":
                    text = "".join(x.get("text", "") for x in it.get("content", [])
                                   if x.get("type") == "text").strip()
                    if text:
                        who = parse_frame(text)
                        out.append({"role": "inbox" if who else "user", "text": strip_frame(text), "at": at, "sender": who,
                                    "client": it.get("clientId")})
                elif t == "agentMessage":
                    text = (it.get("text") or "").strip()
                    if text:
                        if not full and len(text) > 1500:
                            text = text[:1500] + " …"
                        out.append({"role": "agent", "text": text, "at": at, "sender": None})
                elif t == "commandExecution":
                    cmd = (it.get("command") or "")
                    if isinstance(cmd, list):
                        cmd = " ".join(str(c) for c in cmd)
                    first = cmd.splitlines()[0][:200] if cmd else "?"
                    text = "$ " + first
                    if full:
                        agg = (it.get("aggregatedOutput") or "").strip()
                        if agg:
                            text += "\n" + agg[:2000]
                    out.append({"role": "command", "text": text, "at": at, "sender": None})
                elif t in ("mcpToolCall", "collabToolCall", "dynamicToolCall", "webSearchCall"):
                    name = it.get("tool") or it.get("server") or t
                    out.append({"role": "tools", "text": f"({name})", "at": at, "sender": None})
                # reasoning / plan / fileChange etc. are skipped as noise
        # Some versions omit the cursor. A full page then leaves coverage unknown.
        older = r.get("nextCursor") or ("nextCursor" not in r and len(turns) >= need_turns)
        return History(out[-last:], clipped=older or 0 < last < len(out))

    def marker(self, conv: dict):
        srv = self._server()
        try:
            th = srv.call("thread/read", {"threadId": conv["id"], "includeTurns": False},
                          timeout=30).get("thread", {})
        except ConnectError:
            th = {}
        lt = self._last_turn(srv, conv["id"])
        return (th.get("updatedAt"), (th.get("status") or {}).get("type"),
                (lt or {}).get("id"), (lt or {}).get("status"))

    def busy(self, conv: dict) -> bool:
        srv = self._server()
        try:
            if (self._last_turn(srv, conv["id"]) or {}).get("status") != "inProgress":
                return False
        except ConnectError:
            pass                                    # some versions refuse this call while a turn runs
        if (srv.call("thread/read", {"threadId": conv["id"], "includeTurns": False}, timeout=20).get("thread", {})
                .get("status") or {}).get("type") == "active":
            return True                             # it runs in our own app-server
        try:                                        # a turn whose program was killed says "inProgress" for ever
            return time.time() - os.path.getmtime(conv.get("_path") or "") < 1800
        except OSError:
            return True

    # ------------------------------------------------------------------ writes

    def _queued(self, srv: AppServer, tid: str) -> int:
        return len(srv.call("thread/queue/list", {"threadId": tid}, timeout=20).get("data", []))

    def _wait_turn(self, srv: AppServer, tid: str, timeout: float = 3600.0) -> str:
        """Until the turn that runs in OUR app-server ends. It dies with this process, so whoever started it stays."""
        end = time.time() + timeout
        while time.time() < end:
            with srv.ended:
                st = srv.turns.pop(tid, None)
                if st is None and srv.alive():
                    srv.ended.wait(2)
                    st = srv.turns.pop(tid, None)
            if st:
                return st
            if not srv.alive():
                raise ConnectError("codex: its helper closed while the agent was working")
            try:                                    # in case the event was missed
                st = (self._last_turn(srv, tid) or {}).get("status")
            except ConnectError:
                continue
            if st in ("completed", "failed", "interrupted"):
                return st
        raise ConnectError("codex: still working after %.0f minutes" % (timeout / 60))

    def _let_go(self, srv: AppServer, tid: str) -> None:
        """Unload a thread we ran, so the desktop app is alone with it again."""
        try:
            srv.call("thread/unsubscribe", {"threadId": tid}, timeout=10)
        except ConnectError:
            pass

    def _drain(self, srv: AppServer, conv: dict) -> None:
        """See to it that a queued message is taken up. A program that has the thread loaded does that itself;
        if none does, load it here and stay until the turn is over."""
        tid = conv["id"]
        end = time.time() + (4 if self._argv or procs.pids("ChatGPT.exe", "Codex.exe") else 0)
        while True:
            if not self._queued(srv, tid):
                return
            if time.time() >= end:
                break
            time.sleep(.15)
        if self.busy(conv):
            return                                  # it comes after the turn that is running: that is what the queue is for
        srv.turns.pop(tid, None)
        srv.call("thread/resume", {"threadId": tid}, timeout=45)
        end = time.time() + 6
        while self._queued(srv, tid):
            if time.time() > end:
                raise ConnectError("codex: message queued but no server drained it (thread stuck in another client?)")
            time.sleep(.15)
        st = self._wait_turn(srv, tid)
        self._let_go(srv, tid)
        if st != "completed":
            raise ConnectError(f"codex: turn ended {st}: the message was delivered but the reply may be missing")

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True) -> dict:
        srv, mid = self._server(), str(uuid.uuid4())
        receipt = receipt_for(text, id=mid)
        srv.call("thread/queue/add", {"threadId": conv["id"], "clientUserMessageId": mid,
                                      "input": _input(frame_text(text, sender, note))}, timeout=30)
        if wait:
            self._drain(srv, conv)
        else:
            _later(receipt, self._drain, srv, conv)
        return receipt

    def landed(self, conv: dict, receipt: dict) -> str:
        if receipt.get("trouble"):
            raise ConnectError(receipt["trouble"])
        pos, _ = self._mine(conv, receipt)
        if pos >= 0:
            return "landed"
        return "queued" if self._queued(self._server(), conv["id"]) and self.busy(conv) else ""

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True) -> dict:
        srv, cwd, mid = self._server(), cwd or os.getcwd(), str(uuid.uuid4())
        params = {"cwd": cwd}
        if model:
            params["model"] = model
        th = srv.call("thread/start", params, timeout=45).get("thread") or {}
        tid = th.get("id")
        if not tid:
            raise ConnectError("codex: thread/start returned no thread id")
        try:
            srv.call("thread/name/set", {"threadId": tid, "name": title or text.strip().splitlines()[0][:60]}, timeout=20)
        except ConnectError:
            pass
        go = lambda: srv.call("turn/start", {"threadId": tid, "clientUserMessageId": mid,
                                             "input": _input(frame_text(text, sender, note))}, timeout=45)
        conv = {"app": "codex", "id": tid, "title": title or text.strip()[:60], "status": "active", "state": WORKING,
                "updated": time.time(), "steps": 0, "extra": cwd, "_path": th.get("path"),
                "receipt": receipt_for(text, id=mid)}
        go()

        def see_through():
            st = self._wait_turn(srv, tid)
            # The desktop app may interrupt a brand new thread once while it takes notice of it. Start again
            # when it did so before any answer.
            if st == "interrupted" and not self.answer(conv, conv["receipt"])["text"]:
                time.sleep(3)
                go()
                st = self._wait_turn(srv, tid)
            self._let_go(srv, tid)
            conv["status"] = st
        if wait:
            see_through()
        else:
            _later(conv["receipt"], see_through)
        return conv

    def discard(self, conv: dict) -> None:
        self._server().call("thread/archive", {"threadId": conv["id"]}, timeout=30)


def _input(text: str) -> List[dict]:
    return [{"type": "text", "text": text, "text_elements": []}]


def _later(receipt: dict, what, *args) -> None:
    """Run on a thread; what goes wrong is kept in the receipt for whoever asks."""
    def run():
        try:
            what(*args)
        except ConnectError as e:
            receipt["trouble"] = str(e)
    threading.Thread(target=run, daemon=True).start()
