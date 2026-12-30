"""OMP adapter (Oh My Pi): the sessions of the terminal agent `omp`.

- open sessions: a card that TerpPilot's extension (bridges/omp.ts) keeps in <agent folder>/terppilot. It counts only
  while that very process runs: number, program and start time.
- write: a message in the same folder, which the extension gives to OMP's own sendUserMessage. Nothing is typed into
  a terminal, so what he has half written there stays his.
- read, closed sessions: <agent folder>/sessions/<project>/<time>_<id>.jsonl, a tree of entries.
- a session that was open before the extension was there: `omp session lease` says so. Readable, not reachable.
"""
from __future__ import annotations

import json
import ntpath
import os
import re
import shutil
import subprocess
import time
import uuid
from typing import List, Optional

import psutil

from .. import leaving, mailbox, procs
from ..core import (IDLE, NEEDS_YOU, WORKING, Adapter, ConnectError, History, Needs, NotOpen, ThreadList, frame_text, parse_frame,
                    receipt_for, rest_state, strip_frame)

EXE = "omp.exe"
_SLEEPS = 14 * 86400        # closed sessions older than this are not listed
_TAIL = 1_500_000
_REPLY_BYTES = 16_000_000  # A single tool result can exceed the ordinary history tail.
_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SETUP = "that session is open, but not connected yet. Close it and open it again"
MISSING = r"it is not connected yet. In TerpPilot's folder, run: .venv\Scripts\python src\terppilot.py connect omp"
CHANGED = "omp: that session changed before I could send the message"
ABSENT = "I can't find OMP on this PC. Install it from omp.sh, then ask again."
SIGN_IN = "OMP is open, but it has no model yet. Sign in to a provider in its window, then ask again."


class _Index(dict):
    """Coverage belongs to this particular read, even during overlapping polls."""
    partial = False


def agent_dir() -> str:
    return os.environ.get("PI_CODING_AGENT_DIR") or os.path.join(os.path.expanduser("~"), os.environ.get("PI_CONFIG_DIR") or ".omp", "agent")


def connection() -> str:
    from ..omp_tools import installed
    path = os.path.join(agent_dir(), "extensions", "terppilot.ts")
    try:
        if not os.path.islink(path):
            with open(path, encoding="utf-8", newline="") as f:
                return installed(f.read(100_000))
    except (OSError, ValueError):
        pass
    return ""


def program() -> Optional[str]:
    local = os.environ.get("LOCALAPPDATA") or ""
    # Its installer's own folder first, as for Hermes: a namesake elsewhere on PATH cannot take its place, and
    # the PATH entry it adds only reaches programs that are started later. Tern brings a copy along.
    here, own = (os.path.join(local, *folder, EXE) for folder in (("omp",), ("Tern", "omp", "bin")))
    if os.path.isabs(here) and os.path.isfile(here):
        return here
    return shutil.which("omp") or (own if os.path.isfile(own) else None)


def frame_message(text: str, sender: Optional[str], note: str = "") -> tuple[str, dict]:
    """An opaque per-message reference in the frame, not in the user's words."""
    if not sender:
        return text, {}
    ref = uuid.uuid4().hex
    return frame_text(text, sender, f"{note or 'peer agent message'}; ref={ref}"), {"id": ref}


def _alive(pid, began) -> bool:
    """Is this still the process that wrote the card? Windows gives a number out again."""
    try:
        return procs.is_running(pid, EXE) and abs(psutil.Process(pid).create_time() * 1000 - began) < 5000
    except (psutil.Error, TypeError, ValueError, OverflowError):
        return False


def _entries(path: str, most: int, since: Optional[int] = None) -> History:
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        first = max(0, size - most) if since is None else since
        if first > size:
            return History([], clipped=True)
        # Never clip the start of a receipt: a later identical prompt or a copied ref could take its place.
        if size - first > most:
            raise ConnectError("Too much new history to verify that reply. Check the session before trying again")
        f.seek(max(0, first - 1))
        partial = first and f.read(1) != b"\n"
        data = f.read(size - first)
        if len(data) != size - first:
            raise ConnectError("The session changed while reading its history")
    out, offset = [], first
    for n, line in enumerate(data.split(b"\n")):
        start, offset = offset, offset + len(line) + 1
        if partial and not n:
            continue                                # the read may start in the middle of an entry
        try:
            d = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            continue                                # the last line can be half written
        if isinstance(d, dict):
            d["_offset"] = start
            out.append(d)
    return History(out, clipped=first > 0)


def _branch(entries: List[dict]) -> List[dict]:
    """He can go back and take another way. Only the way that leads to the newest entry is this conversation."""
    by_id = {e["id"]: e for e in entries if isinstance(e.get("id"), str) and e["id"] and e.get("type") != "session"}
    at, out = next((e for e in reversed(entries) if isinstance(e.get("id"), str) and e["id"] in by_id), None), []
    while at:
        out.append(at)
        by_id.pop(at["id"])
        parent = at.get("parentId")
        at = by_id.get(parent) if isinstance(parent, str) else None
    return out[::-1]


def _text(content) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    return "\n".join(b["text"] for b in content if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)).strip()


class OmpAdapter(Adapter):
    name = "omp"
    connection = staticmethod(connection)
    verbs = ("ls", "read", "status", "send", "ask", "watch", "new")

    def __init__(self):
        self._heads: dict = {}          # session file -> (mtime, title, cwd, id)
        self._held = 0.0, frozenset(), frozenset()

    @property
    def _folder(self) -> str:
        return os.path.join(agent_dir(), "terppilot")

    def connected(self) -> bool:
        return bool(self.connection())

    def ensure_outbound(self, cancelled):
        """Install only the bundled inbox extension for a direct request. Never edit MCP."""
        import secrets
        from pathlib import Path
        from .. import link_files, omp_tools
        home = agent_dir()
        folder = os.path.join(home, "extensions")
        path = os.path.join(folder, "terppilot.ts")
        if cancelled():
            raise ConnectError(mailbox.STOPPED)
        if not program():
            raise Needs(ABSENT)
        if not os.path.isabs(home):
            raise ConnectError("OMP is unavailable.")
        if any(os.path.realpath(p) != os.path.abspath(p) for p in (folder, path)):
            raise ConnectError("The OMP extension folder is redirected.")
        if self.connection():
            return
        if os.path.lexists(path):
            raise ConnectError("The existing OMP extension is different. I left it alone.")
        key = secrets.token_hex(16)
        data = omp_tools.BRIDGE.read_text("utf-8").replace(omp_tools._PLACEHOLDER, key)
        if cancelled():
            raise ConnectError(mailbox.STOPPED)
        try:
            # Publish only a complete extension. None requires the destination to stay absent.
            link_files.commit([(Path(path), None, data.encode("utf-8"))], cancelled=cancelled)
        except link_files.FileError as e:
            if cancelled():
                raise ConnectError(mailbox.STOPPED) from e
            raise ConnectError("I couldn't install the OMP inbox safely. Check the extension and try again.") from e
        if cancelled():
            raise ConnectError(mailbox.STOPPED)
        if self.connection() != key:
            raise ConnectError("The OMP inbox was not ready.")

    def available(self) -> bool:
        return os.path.isdir(os.path.join(agent_dir(), "sessions")) or bool(program())

    def doctor(self) -> dict:
        rows = self.list(limit=1000)
        return {"app": "omp", "program": program() or "(none)", "connected": self.connected(), "running": bool(self._cards(self.connection())),
                "sessions_live": sum(r["status"] not in ("closed", "not connected") for r in rows), "sessions_total": len(rows)}

    # ------------------------------------------------------------------ who there is

    def _cards(self, link: str) -> _Index:
        out = _Index()
        if not link:
            return out
        try:
            names = os.listdir(self._folder)
        except FileNotFoundError:
            return out
        except OSError as e:
            raise ConnectError("omp: could not list its open sessions") from e
        for name in names:
            m = re.fullmatch(rf"({_ID.pattern})\.(\d+)\.json", name)
            if not m:
                continue
            card = mailbox.load(os.path.join(self._folder, name))
            if (not card or card.get("v") != 1 or card.get("id") != m[1] or card.get("pid") != int(m[2])
                    or type(card.get("pid")) is not int or type(card.get("began")) is not int):
                out.partial = True
                continue
            if _alive(card["pid"], card["began"]):
                if (card.get("connection") != link or not isinstance(card.get("target"), str) or not re.fullmatch("[0-9a-f]{32}", card["target"])
                        or not all(isinstance(card.get(k), str) for k in ("title", "file", "cwd"))
                        or not ntpath.isabs(card["cwd"]) or card.get("state") not in ("working", "idle", "waiting")
                        or type(card.get("changed")) not in (float, int)):
                    out.partial = True
                    continue
                if m[1] in out:
                    raise ConnectError("omp: the same session is open twice")
                out[m[1]] = card
            elif card["pid"] in procs.pids(EXE):
                out.partial = True                   # a process we cannot verify is not evidence of a closed chat
            else:                                   # it crashed or was ended: nobody else tidies up after it
                try:
                    os.remove(os.path.join(self._folder, name))
                except OSError:
                    pass
        return out

    def _files(self, *, for_leases=False) -> _Index:
        """Only recent history is listed. File age does not determine whether OMP still holds it."""
        out, now = _Index(), time.time()
        try:
            folders = [d.path for d in os.scandir(os.path.join(agent_dir(), "sessions")) if d.is_dir()]
        except FileNotFoundError:
            return out
        except OSError as e:
            raise ConnectError("omp: could not list its sessions") from e
        for folder in folders:
            try:
                for f in os.scandir(folder):
                    m = f.name.endswith(".jsonl") and _ID.search(f.name)
                    if m and (now - (at := f.stat().st_mtime) < _SLEEPS or for_leases):
                        if m[0] in out:
                            out.partial = True
                            out[m[0]] = ("", 0)
                            continue
                        out[m[0]] = f.path, at
            except OSError:
                out.partial = True
        return out

    def _head(self, path: str, at: float) -> Optional[tuple]:
        old = self._heads.get(path)
        if old and old[0] == at:
            return old[1:]
        title = cwd = ident = ""
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for _ in range(3):
                    line = f.readline(100_000)
                    if ident and len(line) == 100_000 and not line.endswith("\n"):
                        break  # No optional title before a large message. Don't parse a cut-off body as a header.
                    d = json.loads(line or "{}")
                    if d.get("type") == "session":
                        ident, cwd = d.get("id"), d.get("cwd")
                    elif d.get("type") == "title":
                        title = d.get("title", "")
                    if ident and title:
                        break
        except (OSError, ValueError, AttributeError):
            return None
        if not isinstance(ident, str) or not _ID.fullmatch(ident) or not isinstance(title, str) or not isinstance(cwd, str):
            return None
        self._heads[path] = at, " ".join(title.split()), cwd, ident
        return self._heads[path][1:]

    def _open_elsewhere(self, ids: List[str], cards: _Index, *, fresh=False) -> frozenset:
        """Those that a running omp has without telling us, because it began before it was connected."""
        rest = procs.pids(EXE) - {c["pid"] for c in cards.values()}
        if not ids or not rest:
            return frozenset()
        if not program():
            cards.partial = True
            return frozenset()
        at, asked, held = self._held
        if not fresh and time.time() - at < 15 and asked == set(ids):
            return held
        try:
            # Keep UUIDs under the Windows command line limit, sharing one timeout.
            end = time.monotonic() + 4
            held = frozenset()
            for offset in range(0, len(ids), 512):
                batch = ids[offset:offset + 512]
                left = end - time.monotonic()
                if left <= 0:
                    raise ValueError()
                p = subprocess.run([program(), "session", "lease", "--json", "--", *batch], capture_output=True,
                                   text=True, encoding="utf-8", stdin=subprocess.DEVNULL, timeout=left, creationflags=_HIDE)
                got = json.loads(p.stdout)
                if p.returncode or not all(isinstance(got[k], list) and set(got[k]) <= set(batch)
                                           for k in ("held", "unknown")):
                    raise ValueError()
                held |= frozenset(got["held"]) | frozenset(got["unknown"])
                if got["unknown"]:
                    cards.partial = True
                    return held
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            cards.partial = True
            return frozenset()
        self._held = time.time(), frozenset(ids), held
        return held

    def implicit_target(self, ident=None, *, same_title=None, connected=None) -> bool:
        """Match the complete advertised set for a default, or a unique spoken name."""
        link = self.connection()
        cards = self._cards(link)
        if connected is not None and ident not in connected:
            return False
        expected = connected if connected is not None else {ident} if ident else set()

        def unique():
            return not cards.partial and {i for i, c in cards.items()
                                          if not same_title or same_title(self._live(c, 0)["title"])} == expected

        if not link or not unique():
            return False
        # A process alone may belong to another profile. Check this profile's
        # leases, including untitled sessions omitted from the history panel.
        if procs.pids(EXE) - {c["pid"] for c in cards.values()}:
            files = self._files(for_leases=True)
            if files.partial:
                return False
            held = self._open_elsewhere([i for i in files if i not in cards], cards, fresh=True)
            if cards.partial or held and not same_title:
                return False
            for i in held:
                # Never read older closed chat contents to resolve a voice destination.
                head = self._head(*files[i])
                if not head or head[2] != i or same_title(head[0] or self._folder_name(head[1])):
                    return False
            cards = self._cards(link)  # another chat could appear during the lease check
        return unique() and self.connection() == link

    @staticmethod
    def _folder_name(cwd: str) -> str:
        return ntpath.basename(cwd.rstrip("\\/")) or "(unnamed)"

    @staticmethod
    def _live(card: dict, at: float) -> dict:
        cwd, state = str(card.get("cwd") or ""), card.get("state")
        changed = (card.get("changed") or 0) / 1000
        title = " ".join(str(card.get("title") or "").split())
        return {"app": "omp", "id": card["id"], "title": title or OmpAdapter._folder_name(cwd),
                "_folder_title": not title, "_no_model": card.get("noModel") is True,
                "status": state or "?", "state": {"working": WORKING, "waiting": NEEDS_YOU}.get(state) or (rest_state(changed) if at else IDLE),
                "updated": max(at, changed), "steps": 0, "extra": cwd, "place": ntpath.basename(cwd.rstrip("\\/")),
                "_connection": card["connection"], "_binding": [card["pid"], card["began"], card["connection"], card["target"]], "_pid": card["pid"],
                "_file": card.get("file") or "", "_stop_source": card["changed"] if state == "working" else None,
                "_stop_ref": card.get("activeRef") if state == "working" else None}

    def list(self, limit: int = 20) -> List[dict]:
        link = self.connection()
        if not link:
            return ThreadList([], limit)
        cards, files = self._cards(link), self._files()
        rows = [self._live(c, files.get(i, ("", 0))[1]) for i, c in cards.items()]
        shut = []
        for i, (path, at) in files.items():
            if i in cards or not path:
                continue
            head = self._head(path, at)
            if not head or head[2] != i:
                files.partial = True
                continue
            title, cwd, _ = head
            if title:                               # one without a title was never talked in, or a program ran it
                shut.append({"app": "omp", "id": i, "title": title, "status": "closed", "state": rest_state(at), "updated": at, "steps": 0,
                             "extra": cwd, "place": ntpath.basename(cwd.rstrip("\\/")), "_connection": link, "_binding": None, "_pid": 0, "_file": path})
        held = self._open_elsewhere([r["id"] for r in shut], cards)
        for r in shut:
            if r["id"] in held:
                r["status"] = "not connected"
        if self.connection() != link:
            raise ConnectError("omp: " + MISSING)
        return ThreadList(sorted(rows + shut, key=lambda r: -r["updated"]), limit, partial=cards.partial or files.partial)

    def _card(self, conv: dict) -> dict:
        link = self.connection()
        if not link or link != conv.get("_connection"):
            raise ConnectError("omp: " + MISSING)
        cards = self._cards(link)
        if cards.partial:
            raise ConnectError("omp: I could not verify every open session")
        card = cards.get(conv["id"])
        if not card:
            raise NotOpen("omp: that session is closed. Open it in OMP once, then it can be reached")
        current = self._live(card, 0)
        if any(current[k] != conv.get(k) for k in ("_binding", "_pid", "title", "extra", "_file")):
            raise ConnectError(CHANGED)
        return card

    # ------------------------------------------------------------------ read

    def _path(self, conv: dict) -> str:
        if not conv.get("_connection") or self.connection() != conv["_connection"]:
            raise ConnectError("omp: " + MISSING)
        if conv.get("_pid"):
            self._card(conv)
        path = conv.get("_file") or self._files().get(conv["id"], ("", 0))[0]
        if not path or not os.path.isfile(path):
            return ""
        try:
            head = self._head(path, os.path.getmtime(path))
        except OSError:
            head = None
        if (not head or head[2] != conv["id"] or not conv.get("_pid") and head[0] != conv["title"]
                or ntpath.normcase(ntpath.normpath(head[1])) != ntpath.normcase(ntpath.normpath(conv.get("extra") or ""))):
            raise ConnectError("omp: I could not verify that session's history")
        return path

    def read(self, conv: dict, last: int = 20, full: bool = False, most: int = _TAIL, *,
             positions: bool = False, since: Optional[int] = None) -> List[dict]:
        path, out = self._path(conv), []
        if not path:                                # nothing is written down before the first answer
            return History([], clipped=False)
        try:
            entries = _entries(path, most, since)
        except OSError as e:
            raise ConnectError(f"omp: could not read that session ({e.__class__.__name__})") from e
        for e in _branch(entries):
            m = e.get("message") if e.get("type") == "message" else None
            if not isinstance(m, dict):
                continue
            text, at, role = _text(m.get("content")), e.get("timestamp") or "", m.get("role")
            # Even an image-only follow-up ends the previous receipt's turn.
            if role == "user" and (text or positions):
                who = parse_frame(text)
                row = {"role": "inbox" if who else "user", "text": strip_frame(text), "at": at, "sender": who}
                if positions:
                    row["_offset"] = e["_offset"]
                    ref = re.match(r"\[From [^\]\r\n]*; ref=([0-9a-f]{32})\]\n", text) if who else None
                    row["client"] = ref[1] if ref else None
                out.append(row)
            elif role == "assistant":
                blocks = m.get("content")
                tools = [str(b.get("name")) for b in blocks if isinstance(b, dict) and b.get("type") == "toolCall"] if isinstance(blocks, list) else []
                reason = m.get("stopReason")
                # Keep progress in ordinary reads. It cannot answer a receipt or replace a failed attempt.
                if text and not (positions and (tools or reason in ("toolUse", "error", "aborted"))):
                    out.append({"role": "agent", "text": text if full or len(text) <= 1500 else text[:1500] + " …", "at": at, "sender": None})
                if tools:
                    out.append({"role": "tools", "text": f"({', '.join(tools)})", "at": at, "sender": None})
                if reason == "error":
                    # Provider diagnostics can contain headers, local paths or the original request.
                    out.append({"role": "event", "text": "It stopped with an error. Check the session for details", "at": at, "sender": None})
                elif positions and reason == "aborted":
                    out.append({"role": "event", "text": "It stopped before finishing the reply", "at": at, "sender": None})
        return History(out[-last:], clipped=entries.clipped or len(out) > last)

    def _size(self, conv: dict) -> int:
        try:
            return os.path.getsize(self._path(conv))
        except OSError:
            return 0

    def _mine(self, conv: dict, receipt: dict, msgs: Optional[List[dict]] = None):
        """Match the first new, complete prompt on this branch. A repeated ending is not a receipt."""
        start = receipt.get("size")
        if type(start) is not int or start < 0:
            return -1, []
        if msgs is None:
            msgs = self.read(conv, last=1_000_000, full=True, most=_REPLY_BYTES, positions=True, since=start)
        ref = receipt.get("id")
        found = -1
        for i, row in enumerate(msgs):
            if row["role"] not in ("user", "inbox") or row.get("_offset", -1) < start or row.get("client") != ref:
                continue
            if ref and found >= 0:
                return -1, msgs                     # a copied reference is not unique
            if row["text"].strip() == receipt["text"].strip():
                if not ref:
                    return i, msgs
                found = i
            elif ref:
                return -1, msgs
        return found, msgs

    def marker(self, conv: dict):
        try:
            state = self._card(conv).get("state")
        except NotOpen:
            state = "closed"
        return state, self._size(conv)

    def busy(self, conv: dict) -> bool:
        return bool(conv.get("_pid")) and self._card(conv).get("state") != "idle"

    def answer(self, conv: dict, receipt: dict) -> dict:
        """Up to the next message: what it writes after that one is no answer to this one."""
        busy = self.busy(conv)                      # asked first: then what is read below cannot be older than that
        pos, msgs = self._mine(conv, receipt)
        return self.reply(msgs, pos, busy, "omp")

    @staticmethod
    def reply(msgs: List[dict], pos: int, busy: bool, app: str) -> dict:
        if pos < 0:
            return {"seen": False, "done": False, "text": ""}
        end = next((i for i in range(pos + 1, len(msgs)) if msgs[i]["role"] in ("user", "inbox")), len(msgs))
        # OMP can retry in the same turn. An error after partial text wins until a new answer replaces it.
        last = next((msgs[i] for i in range(end - 1, pos, -1) if msgs[i]["role"] in ("agent", "event")), None)
        done = not busy or end < len(msgs) and end > pos + 1
        if done and last and last["role"] == "event":
            raise ConnectError(f"{app}: " + last["text"])
        return {"seen": True, "done": done, "text": last["text"] if last and last["role"] == "agent" else ""}

    # ------------------------------------------------------------------ write

    def abort(self, conv, *, cancelled):
        """Ask this receiver to interrupt only the turn it still attributes to our receipt."""
        card = self._card(conv)
        ref = conv.get("_stop_ref")
        if (not ref or card.get("activeRef") != ref or card["state"] != "working"
                or card["changed"] != conv.get("_stop_source")):
            raise ConnectError(CHANGED)
        message = {key: card[key] for key in ("id", "pid", "began", "connection", "target", "changed")}
        mailbox.hand_over(self._folder, f"{conv['id']}.{card['pid']}", dict(message, text="", abort=ref), "omp",
                          cancelled=lambda: cancelled() or self.connection() != card["connection"])

    def send(self, conv: dict, text: str, sender: Optional[str] = None, note: str = "", wait: bool = True, *, title: str = "",
             cancelled=None, require_ready=False) -> dict:
        if cancelled and cancelled():
            raise ConnectError(mailbox.STOPPED)
        if conv.get("status") == "not connected":
            raise ConnectError("omp: " + (SETUP if self.connected() else MISSING))
        card = self._card(conv)
        if card.get("noModel") is True:             # it would take the words and leave them behind its sign-in screen
            raise Needs(SIGN_IN)
        now = bool(conv.get("_targeted_stop"))
        # Installed bytes do not identify the receiver already loaded in this session.
        if require_ready and card.get("checksReady") is not True:
            raise ConnectError("omp: this session needs an updated inbox for direct requests. Nothing was sent.")
        if require_ready and card["state"] == "waiting":
            raise ConnectError(CHANGED)
        if now and (card["state"] != "working" or card["changed"] != conv.get("_stop_source")):
            raise ConnectError(CHANGED)
        framed, refs = frame_message(text, sender, note)
        receipt = receipt_for(text, size=self._size(conv), **refs)
        message = {key: card[key] for key in ("id", "pid", "began", "connection", "target", "changed")}
        message.update(text=framed, now=now, title=title)
        recipient = f"{conv['id']}.{card['pid']}"
        folder = self._folder
        if require_ready:
            message["requireReady"] = True

        # The mailbox uses the same withdrawal path for Stop and a lost binding.
        # Distinguish them only after a confirmed withdrawal, never on uncertain pickup.
        lost = False

        def revoked():
            nonlocal lost
            if cancelled and cancelled():
                return True
            if self.connection() != card["connection"]:
                lost = True
                return True
            if not require_ready:
                return bool(cancelled and cancelled())
            # A question can appear while sizing history or awaiting pickup.
            # Poll only the chosen card. The bridge can name a fresh chat
            # without changing its target, and a busy chat can queue work.
            path = os.path.join(folder, recipient + ".json")
            current = mailbox.load(path)
            if current is None:
                # On Windows the receiver's atomic rename during naming can
                # briefly deny reads. Yield half a poll so an immediate retry
                # does not hit the same rename. Never republish the letter.
                if cancelled and cancelled():
                    return True
                time.sleep(mailbox.POLL / 2)
                if cancelled and cancelled():
                    return True
                current = mailbox.load(path)
                if cancelled and cancelled():
                    return True
                if self.connection() != card["connection"]:
                    lost = True
                    return True
            if cancelled and cancelled():
                return True
            lost = (not current or current.get("checksReady") is not True
                    or current.get("state") not in ("idle", "working")
                    or any(current.get(k) != card[k] for k in ("id", "pid", "began", "connection", "target")))
            return lost

        try:
            mailbox.hand_over(folder, recipient, message, "omp", cancelled=leaving.carry(revoked, cancelled))
        except ConnectError as error:
            if lost and str(error) == mailbox.STOPPED:
                raise ConnectError(CHANGED) from error
            raise
        return receipt

    def _start(self, argv: List[str], folder: str) -> None:
        """In a window of its own, so that he sees it and can go on in it."""
        subprocess.Popen(argv, cwd=folder, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True)

    def new(self, text: str, title: Optional[str] = None, model: Optional[str] = None, sender: Optional[str] = None,
            note: str = "", cwd: Optional[str] = None, wait: bool = True, *, cancelled=None, expected_connection=None,
            require_ready=False) -> dict:
        """The words go through the bridge, never onto a command line, where every program could read them."""
        exe = program()
        if not exe:
            raise Needs(ABSENT)
        link = self.connection()
        if not link or expected_connection is not None and link != expected_connection:
            raise ConnectError("omp: " + MISSING)
        if not cwd or not os.path.isdir(cwd):
            raise ConnectError("omp: which folder should it work in?")
        ident = str(uuid.uuid4())
        connected = self.connection() == link
        if cancelled and cancelled():
            raise ConnectError(mailbox.STOPPED)
        if not connected:
            raise ConnectError(CHANGED)
        try:
            self._start([exe, "--session-id", ident, *(["--model", model] if model else [])], cwd)
        except OSError as e:
            raise ConnectError(f"omp: it did not start ({e.__class__.__name__})") from e
        end = time.monotonic() + 40
        while True:
            if cancelled and cancelled():
                raise ConnectError(mailbox.STOPPED)
            if self.connection() != link:
                raise ConnectError(CHANGED)
            cards = self._cards(link)
            if cards.partial:
                raise ConnectError("omp: I could not verify every open session")
            # A model server on this PC is only found a moment after the session opens.
            if (card := cards.get(ident)) and (card.get("noModel") is not True or time.time() * 1000 - card["changed"] > 4000):
                break
            if time.monotonic() > end:
                raise ConnectError("omp: it opened, but did not get ready in time. Your message was not sent")
            time.sleep(.2)
        conv = self._live(card, 0)
        if ntpath.normcase(ntpath.normpath(card["cwd"])) != ntpath.normcase(os.path.abspath(cwd)):
            raise ConnectError(CHANGED)
        receipt = self.send(conv, text, sender, note, title=title or "", cancelled=cancelled, require_ready=require_ready)
        if label := " ".join((title or "").split()):
            conv.update(title=label, _folder_title=False)
        return {**conv, "state": WORKING, "receipt": receipt}
