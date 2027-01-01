"""Hermes Agent over its local ACP server. Only sessions started here belong here.

Each turn has its own pipe. An update from an old process cannot become part of
a later reply. Listing the user's agents never starts Hermes, scans its history
or attaches to a terminal, a messaging gateway or another app's ACP session.
"""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from .. import leaving
from ..acp import ACP, HermesUnsubmitted
from ..core import (IDLE, WORKING, Adapter, ConnectError, History, Needs, ThreadList,
                    frame_text, parse_frame, receipt_for, rest_state, strip_frame)

_ID = re.compile(r"[\w:.-]{1,200}")
_MISSING = "I can't find Hermes on this PC. Install it from hermesagent.com, then ask again."
_NO_MODEL = "Hermes has no AI model yet. Run hermes model in a terminal once, then ask again."
# What Hermes writes into the chat when it refused a turn without starting it. Any other failure keeps its general sentence.
_REFUSED = ((re.compile(r"\W*Hermes is not connected to any AI provider yet\b"), "It didn't run your request. " + _NO_MODEL),
            (re.compile(r"\W*provider 'auto' has no endpoint configured\b"), "That Hermes chat was opened before Hermes had a model, so it "
             "didn't run your request. Say start a new Hermes chat to, then your task."))
_UNKNOWN = "I lost contact with Hermes. Check that chat before trying again. I won't repeat the message."
_CHANGED = "That Hermes chat or its working folder changed. Choose the chat again."
_MAX_TEXT = 128_000


class HermesStopRequested(ConnectError):
    """Stop was queued locally for this receipt. No remote outcome is implied."""

    def __init__(self, message, latest, answer):
        super().__init__(message)
        self.latest, self.answer = latest, answer


def default_home() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local") / "hermes"
    return Path.home() / ".hermes"


def profile() -> Path:
    """Match Hermes' profile selection, including the native Windows installer."""
    if location := os.environ.get("HERMES_HOME", "").strip():
        home = Path(location)
        if not home.is_absolute():
            raise ConnectError("Use an absolute folder for HERMES_HOME.")
        return home
    home = default_home()
    try:
        selected = (home / "active_profile").read_text("utf-8").strip()
    except FileNotFoundError:
        selected = ""
    except (OSError, UnicodeError):
        raise ConnectError("I couldn't verify which Hermes profile is active.") from None
    if not selected or selected == "default":
        return home
    folder = home / "profiles" / selected
    if not re.fullmatch(r"[\w-]{1,64}", selected) or not folder.is_dir():
        raise ConnectError("Select an active profile in Hermes first.")
    return folder


def launcher():
    """An absolute executable. Never resolve 'hermes' in a project or run a .cmd file."""
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    roots = [local / "hermes", Path.home() / ".hermes"]
    # The current installer publishes its commands in bin. Its PATH entry only reaches programs started later.
    installed = [root / "bin" for root in roots] + [root / "hermes-agent" / env / "Scripts"
                                                    for root in roots for env in ("venv", ".venv")]
    # Hermes ships two ACP entry points. Only use the general hermes.exe
    # inside its own installation, never a namesake on PATH.
    candidates = [(folder / name, args) for name, args in (("hermes-acp.exe", []), ("hermes.exe", ["acp"]))
                  for folder in installed]
    for entry in os.get_exec_path():
        folder = Path(entry)
        if folder.is_absolute() and folder != Path.cwd() and not str(folder).startswith("\\\\"):
            candidates.append((folder / "hermes-acp.exe", []))
    return next(([str(p), *args] for p, args in candidates
                 if p.is_absolute() and not p.drive.startswith("\\\\") and p.is_file()), None)


def _no_model(wire, result):
    """Nothing chosen and no key found: the chat is on "auto", and the only way in that Hermes offers is its own setup."""
    methods, models = getattr(wire, "info", {}).get("authMethods"), result.get("models")
    return (isinstance(methods, list) and all(isinstance(m, dict) and m.get("id") == "hermes-setup" for m in methods) and bool(methods)
            and isinstance(models, dict) and str(models.get("currentModelId")).startswith("auto:"))


def _settings(result):
    """Compare model and approval mode before moving a rejected request."""
    options = result.get("configOptions")
    if not isinstance(options, list):
        return None
    found = {}
    for option in options:
        if isinstance(option, dict) and (key := option.get("id")) in ("model", "edit_approval_policy"):
            value = option.get("currentValue")
            if key in found or not isinstance(value, str) or not value.strip():
                return None
            found[key] = value
    return found if len(found) == 2 else None


@dataclass
class _Turn:
    session: str
    receipt: dict
    wire: ACP
    answer: str = ""
    error: str = ""
    unsubmitted: bool = False
    seen: bool = False
    worked: bool = False
    cancelled: bool = False
    stop_requested: bool = False
    recovery: tuple | None = None
    finished: threading.Event = field(default_factory=threading.Event)
    settled: threading.Event = field(default_factory=threading.Event)       # it has left for Hermes, or never will


@dataclass
class _Chat:
    id: str
    title: str
    cwd: str
    binding: str
    updated: float
    history: deque = field(default_factory=lambda: deque(maxlen=80))
    recent: deque = field(default_factory=lambda: deque(maxlen=10))
    revision: int = 0
    turn: _Turn | None = None
    loading: bool = False
    clipped: bool = False
    superseded: bool = False

    def row(self):
        latest = self.recent[-1] if self.recent else None
        # Transport failures are terminal, not questions. Preserve the failed
        # receipt for its watcher, but allow a fresh, explicit request.
        failed = latest and (latest.error or latest.stop_requested)
        status = WORKING if self.turn else IDLE if not latest or failed else rest_state(self.updated)
        row = dict(app="hermes", id=self.id, title=self.title, status="open", state=status,
                    updated=self.updated, steps=len(self.history), extra=self.cwd, place=Path(self.cwd).name,
                    _binding=self.binding, _live_turn=self.turn.receipt["id"] if self.turn else "",
                    _activity_unknown=not self.turn and (not latest or latest.stop_requested),
                    _status_revision=self.revision, _superseded=self.superseded)
        if self.turn and self.turn.cancelled:
            if self.turn.stop_requested:
                row["_stopping"] = "pending"
            else:
                row["_stopping"] = "unconfirmed"
        return row

    def add(self, message):
        self.clipped |= len(self.history) == self.history.maxlen
        self.history.append(message)


class HermesAdapter(Adapter):
    name = "hermes"
    verbs = Adapter.verbs + ("new",)
    client_receipts = checks_dispatch = checks_profile = True
    joins_late = True                           # late=: asked for the text as it is when the message is written. It can take ten seconds until then

    def __init__(self, *, home=None, data=None, argv=None, factory=ACP):
        self._home = Path(home) if home else None
        self._argv = argv
        self._factory = factory
        self._lock = threading.RLock()
        self._closed = self._broken = self._dirty = False
        self._forget_epoch = 0
        self._file = self._bound = self._saved = None
        self._chats = {}
        if data:
            self.bind(data)

    def home(self):
        return self._home or profile()

    def available(self):
        return bool(self._argv or launcher())

    def ensure_outbound(self, cancelled):
        """Its helper starts with each turn, so there is only the installation to look for."""
        if not self.available():
            raise Needs(_MISSING)

    def doctor(self):
        with self._lock:
            running = any(c.turn for c in self._chats.values())
        return dict(app=self.name, available=self.available(), running=running)

    def bind(self, data):
        """Keep references for resuming, never a prompt, reply, key or approval."""
        self._file = Path(data) / "hermes_chats.json"
        try:
            self._file.lstat()
        except FileNotFoundError:
            return  # keep Agents startup independent of the Windows file helpers until first use
        except OSError:
            self._broken = True
            return
        from .. import link_files
        try:
            self._saved = link_files.read(self._file)
            if self._saved is None:
                return
            saved = json.loads(self._saved)
            if not isinstance(saved["chats"], list):
                raise ValueError
            if saved["chats"]:
                self._bound = Path(saved["profile"])
                if not self._bound.is_absolute():
                    raise ValueError
            for r in saved["chats"]:
                if (not _ID.fullmatch(r["id"]) or r["id"] in self._chats or not isinstance(r["title"], str)
                        or not Path(r["cwd"]).is_absolute() or not _ID.fullmatch(r["binding"])):
                    raise ValueError
                updated = float(r["updated"])
                if not math.isfinite(updated):
                    raise ValueError
                self._chats[r["id"]] = _Chat(r["id"], r["title"], r["cwd"], r["binding"], updated, clipped=True,
                                             superseded=r.get("superseded") is True)
        except (KeyError, TypeError, ValueError, OverflowError, RecursionError, link_files.FileError):
            self._chats.clear()
            self._broken = True

    def _save(self, *, changed=True):
        if not self._chats:
            self._bound = None
        if not self._file:
            return
        from .. import link_files
        # A cutoff that matches nothing must still detect other writers, but
        # leave older records byte for byte. Retry a previously failed write.
        self._dirty = changed or self._dirty
        after = self._saved
        if self._dirty:
            chats = [dict(id=c.id, title=c.title, cwd=c.cwd, binding=c.binding, updated=c.updated,
                          **({"superseded": True} if c.superseded else {}))
                     for c in self._chats.values()]
            after = json.dumps(dict(profile=str(self._bound), chats=chats)).encode() if chats else None
        try:
            link_files.commit([(self._file, self._saved, after)])
        except link_files.FileError:
            raise ConnectError("I couldn't update the local Hermes chat list. Check for changes or file permissions.") from None
        self._saved, self._dirty = after, False

    def _until_forget(self, cancelled):
        # session/new and session/load can return after Forget has removed the local references.
        epoch = self._forget_epoch
        return leaving.carry(lambda: epoch != self._forget_epoch or bool(cancelled and cancelled()), cancelled)

    def _check(self, cancelled=None):
        if self._closed or cancelled and cancelled():
            raise ConnectError("Stopped before sending to Hermes.")
        if self._broken:
            raise ConnectError("I couldn't read TerpPilot's Hermes chat list. Check the local data folder.")
        if self._bound and self.home() != self._bound:
            raise ConnectError("The active Hermes profile changed. Switch back before continuing these chats.")

    def list(self, limit=20):
        with self._lock:
            if not self._chats and not self._broken:
                return ThreadList([], limit)
            self._check()
            return ThreadList([c.row() for c in sorted(self._chats.values(), key=lambda c: -c.updated)], limit)

    def local_status(self, hidden, cancelled):
        """Explicit local question only. Never index outside chats or make them writable."""
        import contextlib
        import sqlite3
        home = self.home()
        path = home / "state.db"
        if cancelled() or not path.is_file() or path.resolve() != path.absolute():
            return ""
        key = home.name if home.parent.name == "profiles" else "default"
        try:
            with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=.2)) as db:
                db.execute("PRAGMA query_only=ON")
                db.execute("PRAGMA trusted_schema=OFF")
                db.set_progress_handler(lambda: int(cancelled()), 20000)
                # Only role and time, never message text, tools, gateway or child sessions.
                # Require the known privacy columns. Newer schemas may add
                # separate visibility flags or group/thread routing metadata.
                columns = {c[1].lower() for c in db.execute("PRAGMA table_info(sessions)")}
                optional = {"is_hidden": "s.is_hidden=0", "is_archived": "s.is_archived=0",
                            "group_id": "s.group_id IS NULL", "thread_id": "s.thread_id IS NULL",
                            "chat_type": "s.chat_type IS NULL"}
                extra = "".join(" AND " + rule for key, rule in optional.items() if key in columns)
                if "model_config" in columns:
                    # Hermes v30 marks delegated children even with a CLI source.
                    extra += """ AND CASE WHEN s.model_config IS NULL THEN 1
                                        WHEN json_valid(s.model_config) THEN
                                            json_type(s.model_config)='object'
                                            AND json_extract(s.model_config,'$._delegate_from') IS NULL
                                        ELSE 0 END"""
                fields = {c[1].lower() for c in db.execute("PRAGMA table_info(messages)")}
                flags = {"active": "m.active=1", "compacted": "m.compacted=0",
                         "_compressed_summary": "m._compressed_summary=0",
                         "tool_calls": "coalesce(m.tool_calls,'') IN ('','[]','null')",
                         "finish_reason": "coalesce(m.finish_reason,'') NOT IN ('tool_calls','tool_use')"}
                extra += "".join(" AND " + rule for field, rule in flags.items() if field in fields)
                row = db.execute(f"""
                    SELECT s.title, s.cwd, s.ended_at, m.role, m.timestamp
                    FROM sessions s JOIN messages m ON s.id=m.session_id
                    WHERE s.source='cli' AND s.hidden=0 AND s.archived=0
                      AND s.parent_session_id IS NULL AND s.chat_id IS NULL
                      AND coalesce(nullif(s.profile_name,''),'default')=?
                      AND m.role IN ('user','assistant')
                      AND typeof(m.timestamp) IN ('integer','real') AND m.timestamp BETWEEN 0 AND ?
                      {extra}
                    ORDER BY m.timestamp DESC, m.id DESC LIMIT 1
                """, (key, time.time())).fetchone()
        except (OSError, sqlite3.Error):
            return ""
        if not row or cancelled() or self.home() != home:
            return ""
        title, folder, ended, role, at = row
        if any(value is not None and not isinstance(value, str) for value in (title, folder)):
            return ""
        if ended is not None and (not isinstance(ended, (float, int)) or not at <= ended <= time.time()):
            return ""
        if hidden(title or "", folder or "") or cancelled() or self.home() != home or at <= 0:
            return ""
        minutes = int((time.time() - at) / 60)
        ago = "less than a minute ago" if not minutes else "one minute ago" if minutes == 1 else f"{minutes} minutes ago"
        event = "Hermes replied" if role == "assistant" else "The last request came in"
        return f"{event} {ago} in the local Hermes terminal. " + (
            "That session ended." if ended is not None else "I can't verify whether it's still running.")

    def _chat(self, conv):
        self._check()
        c = self._chats.get(conv["id"])
        if (not c or conv.get("app") != self.name or conv.get("_binding") != c.binding
                or conv.get("extra") != c.cwd or conv.get("title") != c.title):
            raise ConnectError(_CHANGED)
        return c

    def profile_key(self):
        with self._lock:
            self._check()
            home = self.home()
            argv = self._argv or launcher()
            if not argv:
                raise Needs(_MISSING)
            return home, tuple(argv)

    @staticmethod
    def _check_workspace(cwd):
        try:
            folder = Path(cwd)
            if folder.is_dir() and str(folder.resolve()) == cwd:
                return
        except (OSError, RuntimeError):
            pass
        raise ConnectError(_CHANGED)

    def _connect(self, cwd, home, expected=None):
        argv = self._argv or launcher()
        if not argv:
            raise Needs(_MISSING)
        if expected and (home, tuple(argv)) != expected:
            raise ConnectError("The active Hermes profile or installation changed. Choose the chat again.")
        if home != self.home():
            raise ConnectError(_CHANGED)
        self._check_workspace(cwd)
        env = dict(os.environ, HERMES_HOME=str(home), PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        # Start away from the user's project. Only the ACP session works there.
        return self._factory(argv, str(Path(__file__).resolve().parent), env=env)

    def new(self, text, title=None, model=None, sender=None, note="", cwd=None, wait=True, *, cancelled=None, expected_profile=None,
            expected_settings=None, late=None):
        if model:
            raise ConnectError("Choose the model in Hermes before starting a chat.")
        if not cwd or not Path(cwd).is_absolute() or not text.strip():
            raise ConnectError("I need a working folder and a message for Hermes.")
        # Agents already resolved and displayed the folder before approval.
        # A second resolution must never replace it with a new junction target.
        cwd = str(Path(cwd)) if expected_profile is not None else str(Path(cwd).resolve())
        with self._lock:
            cancelled = self._until_forget(cancelled)
            self._check(cancelled)
            home = self.home()
        wire = self._connect(cwd, home, expected_profile)
        try:
            self._check_workspace(cwd)
            self._check(cancelled)
            result = wire.rpc("session/new", dict(cwd=cwd, mcpServers=[]), timeout=45)
            if expected_settings is not None and (not isinstance(result, dict) or _settings(result) != expected_settings):
                raise ConnectError("I couldn't verify the same Hermes model and approval settings. Nothing was sent.")
            if isinstance(result, dict) and _no_model(wire, result):
                raise Needs(_NO_MODEL)
            ident = result.get("sessionId") if isinstance(result, dict) else None
            self._check_workspace(cwd)
            leaving.listen(cancelled)
            text = late(text) if late else text
            with self._lock:
                self._check(cancelled)
                if home != self.home() or not isinstance(ident, str) or not _ID.fullmatch(ident) or ident in self._chats:
                    raise ConnectError("Hermes didn't identify a new chat. I didn't send the message.")
                name = " ".join((title or "").split())[:72]
                if not name:
                    # Forget can leave Chat 2 without Chat 1. A second Chat 2 could not be told apart by name.
                    taken, number = {c.title.casefold() for c in self._chats.values()}, len(self._chats) + 1
                    while (name := f"Chat {number}").casefold() in taken:
                        number += 1
                chat = _Chat(ident, name, cwd, uuid.uuid4().hex, time.time())
                self._bound, self._chats[ident] = home, chat
                try:
                    turn = self._begin(chat, wire, text, sender, note, cancelled)
                except Exception:
                    self._chats.pop(ident, None)
                    self._save()
                    raise
        except Exception:
            wire.close()
            raise
        self._until_settled(turn, cancelled)
        if wait:
            turn.finished.wait()
        return dict(chat.row(), receipt=turn.receipt)

    def _load(self, wire, conv, c, cancelled):
        """Buffer the replay privately until Hermes proves which chat was loaded.

        Only explicit reads or follow-ups load a cold chat, never list/poll.
        The replay has no reliable timestamps. Do not invent activity times.
        """
        replay = deque(maxlen=c.history.maxlen)
        def update(params):
            u = params.get("update") or {}
            kind, content = u.get("sessionUpdate"), u.get("content")
            if (params.get("sessionId") != c.id or kind not in ("user_message_chunk", "agent_message_chunk")
                    or not isinstance(content, dict) or content.get("type") != "text"
                    or not isinstance(content.get("text"), str)):
                return
            role = "user" if kind == "user_message_chunk" else "agent"
            if not replay and role != "user":
                return
            if not replay or replay[-1]["role"] != role:
                replay.append(dict(role=role, text=""))
            replay[-1]["text"] = (replay[-1]["text"] + content["text"])[:_MAX_TEXT]

        self._check_workspace(c.cwd)
        self._check(cancelled)
        result = wire.rpc("session/load", dict(sessionId=c.id, cwd=c.cwd, mcpServers=[]), timeout=45,
                          update=update if c.clipped and not c.history else None)
        self._check_workspace(c.cwd)
        with self._lock:
            self._check(cancelled)
            if not isinstance(result, dict) or result.get("sessionId", c.id) != c.id or self._chat(conv) is not c:
                raise ConnectError(_CHANGED)
            # A missing session can come back as {}. A successful RPC alone is not a match.
            try:
                provenance = result["_meta"]["hermes"]["sessionProvenance"]["acpSessionId"]
            except KeyError:
                provenance = result.get("sessionId") if "_meta" not in result else None
            except TypeError:
                provenance = None
            if provenance != c.id:
                raise ConnectError(_CHANGED)
            if _no_model(wire, result):
                raise Needs(_NO_MODEL)
            for message in replay:
                if message["role"] == "user" and (sender := parse_frame(message["text"])):
                    message.update(role="inbox", sender=sender, text=strip_frame(message["text"]))
                c.add(message)
            return _settings(result)

    def restore(self, conv, *, cancelled=None):
        """A read-only session/load on request. It never sends a session/prompt."""
        with self._lock:
            c = self._chat(conv)
            if not c.clipped or c.history or c.turn:
                return
            if c.loading:
                raise ConnectError("Hermes is already loading this chat.")
            cancelled = self._until_forget(cancelled)
            self._check(cancelled)
            c.loading = True
        try:
            wire = self._connect(c.cwd, self._bound or self.home())
            try:
                self._load(wire, conv, c, cancelled)
            finally:
                wire.close()
        finally:
            with self._lock:
                c.loading = False

    def send(self, conv, text, sender=None, note="", wait=True, *, cancelled=None, late=None):
        """Load this exact session. ACP resume is allowed to create a substitute, so never use it."""
        with self._lock:
            c = self._chat(conv)
            cancelled = self._until_forget(cancelled)
            self._check(cancelled)
            if not text.strip() or c.turn or c.loading:
                raise ConnectError("Wait for Hermes to finish before sending another message.")
            c.loading = True
        try:
            profile = self.profile_key()
            wire = self._connect(c.cwd, self._bound or self.home(), profile)
            try:
                settings = self._load(wire, conv, c, cancelled)
                leaving.listen(cancelled)
                text = late(text) if late else text
                with self._lock:
                    if self._chat(conv) is not c:
                        raise ConnectError(_CHANGED)
                    turn = self._begin(c, wire, text, sender, note, cancelled)
                    if settings:
                        turn.recovery = profile, settings
            except Exception:
                wire.close()
                raise
        finally:
            with self._lock:
                c.loading = False
        self._until_settled(turn, cancelled)
        if wait:
            turn.finished.wait()
        return turn.receipt

    @staticmethod
    def _until_settled(turn, cancelled):
        """What he takes back is about a request that is still at work, so his is not over before the message has left."""
        if getattr(cancelled, "flight", None):
            turn.settled.wait()

    def after_turn(self, conv, cancelled):
        """Wait for exactly the predecessor of a queued request, even if it fails."""
        with self._lock:
            chat = self._chat(conv)
            latest = chat.recent[-1] if chat.recent else None
            if not latest or latest.receipt["id"] != conv.get("_live_turn"):
                raise ConnectError(_CHANGED)
        while not latest.finished.wait(.25):
            self._check(cancelled)
        with self._lock:
            self._check(cancelled)
            if self._chat(conv) is not chat or chat.recent[-1] is not latest or latest.cancelled:
                raise ConnectError(_CHANGED)
            if not latest.unsubmitted:
                return chat.row()
        # Only the receipt watcher can move a refused (never admitted) turn.
        # Never send another prompt into its retired gateway session.
        signal = latest.receipt.get("_recovered")
        if not signal:
            raise ConnectError(_CHANGED)
        while not signal.wait(.25):
            self._check(cancelled)
        if not (replacement := latest.receipt.get("_replacement")):
            raise ConnectError(_CHANGED)
        return self.after_turn(replacement, cancelled)

    def recover(self, conv, receipt, *, sender, note, cancelled):
        """Claim only the just-refused input, never the lost gateway turn."""
        with self._lock:
            self._check(cancelled)
            chat = self._chat(conv)
            turn = chat.recent[-1] if chat.recent else None
            if (not turn or turn.receipt is not receipt or not turn.recovery or chat.turn or chat.loading
                    or turn.seen or turn.worked or turn.cancelled or not turn.unsubmitted):
                raise ConnectError(_CHANGED)
            profile, settings = turn.recovery
            turn.recovery = None
            chat.loading = True
            cancelled = self._until_forget(cancelled)
        try:
            return self.new(receipt["text"], sender=sender, note=note, cwd=chat.cwd, wait=False,
                            cancelled=cancelled, expected_profile=profile, expected_settings=settings)
        finally:
            with self._lock:
                chat.loading = False

    def _begin(self, c, wire, text, sender, note, cancelled):
        self._check(cancelled)
        turn = _Turn(c.id, receipt_for(text, id=uuid.uuid4().hex), wire)
        # A recent follow-up on an old chat must still be forgettable after a restart.
        c.updated = turn.receipt["at"]
        self._save()
        self._check(cancelled)
        c.turn = turn
        c.recent.append(turn)
        c.revision += 1
        threading.Thread(target=self._run, args=(c, turn, frame_text(text, sender, note), cancelled),
                         daemon=True, name="Hermes reply").start()
        return turn

    def _run(self, c, turn, prompt, cancelled):
        def update(params):
            u = params.get("update") or {}
            if params.get("sessionId") != c.id or u.get("sessionUpdate") not in ("agent_message_chunk", "tool_call", "tool_call_update"):
                return
            with self._lock:
                if c.turn is not turn or turn.cancelled and not turn.stop_requested:
                    return
                chunk = u.get("content")
                if u.get("sessionUpdate") == "agent_message_chunk" and isinstance(chunk, dict) and chunk.get("type") == "text":
                    turn.answer = (turn.answer + str(chunk.get("text") or ""))[-_MAX_TEXT:]
                else:
                    turn.worked = True
                turn.seen = turn.seen or turn.worked or not any(refused.match(turn.answer) for refused, _ in _REFUSED)
                c.revision += 1

        gone = leaving.carry(lambda: turn.cancelled or bool(cancelled and cancelled()), cancelled)

        def held():
            stays = turn.cancelled or leaving.held(cancelled, turn.receipt["id"])
            turn.settled.set()
            return stays
        try:
            self._check_workspace(c.cwd)
            with self._lock:
                self._check(cancelled)
                if turn.cancelled or self._chats.get(c.id) is not c:
                    raise ConnectError("Stopped before sending to Hermes.")
            while True:                         # the rpc asks under its own lock, where nobody may wait for his words
                try:
                    result = turn.wire.rpc("session/prompt", dict(sessionId=c.id, prompt=[dict(type="text", text=prompt)]),
                                           timeout=12 * 3600, update=update, cancelled=held)
                    break
                except leaving.Undecided:
                    leaving.listen(gone)
                    self._check(gone)
            if result.get("stopReason") != "end_turn":
                raise ConnectError("Hermes stopped before finishing. Check the chat before trying again.")
            turn.seen = True
        except HermesUnsubmitted as e:
            turn.error = str(e)
            turn.unsubmitted = bool(turn.recovery and not turn.seen and not turn.worked)
        except ConnectError as e:
            turn.error = next((why for refused, why in _REFUSED if not turn.worked and refused.match(turn.answer)), str(e))
        except Exception:
            turn.error = _UNKNOWN
        finally:
            turn.settled.set()
            turn.wire.close()
            with self._lock:
                if c.turn is turn:
                    if turn.seen:
                        c.add(dict(role="inbox", text=turn.receipt["text"], client=turn.receipt["id"], at=turn.receipt["at"]))
                    # A late end_turn belongs in the chat, not in a later call's speech queue.
                    if not turn.error and turn.answer and (not turn.cancelled or turn.stop_requested):
                        c.add(dict(role="agent", text=turn.answer, at=time.time()))
                    c.turn = None
                    c.revision += 1
                    c.updated = time.time()
                    if turn.unsubmitted and self._chats.get(c.id) is c:
                        # The gateway has retired this session, even if replacement
                        # is cancelled or no longer has the same model available.
                        c.superseded = True
                        try:
                            self._save()
                        except ConnectError:
                            self._dirty = True
                if turn.cancelled:
                    if turn.error or not turn.stop_requested:
                        turn.answer = ""     # partial, rejected or uncertain, not a completed reply
                    turn.error = "I stopped waiting for this Hermes turn. Check what it did before trying again."
                turn.finished.set()

    def marker(self, conv):
        with self._lock:
            return self._chat(conv).revision

    def busy(self, conv):
        with self._lock:
            return self._chat(conv).turn is not None

    def read(self, conv, last=20, full=False):
        with self._lock:
            c = self._chat(conv)
            messages = [dict(m) for m in list(c.history)[-last:]]
            if not full:
                for m in messages:
                    m["text"] = strip_frame(m["text"])[:4000]
            return History(messages, clipped=c.clipped or len(c.history) > last)

    def _receipt(self, conv, receipt):
        c = self._chat(conv)
        turn = next((t for t in c.recent if t.receipt["id"] == receipt.get("id")), None)
        if not turn:
            raise ConnectError(_UNKNOWN)
        if turn.error:
            if turn.stop_requested:
                raise HermesStopRequested(turn.error, latest=turn is c.recent[-1], answer=turn.answer)
            if turn.unsubmitted:
                raise HermesUnsubmitted()
            raise ConnectError(turn.error)
        return turn

    def landed(self, conv, receipt):
        with self._lock:
            turn = self._receipt(conv, receipt)
            # A long first inference may emit no visible content. Keep
            # following this specific RPC without claiming it was echoed.
            return "landed" if turn.seen else "pending" if not turn.finished.is_set() else ""

    def answer(self, conv, receipt):
        with self._lock:
            turn = self._receipt(conv, receipt)
            return dict(seen=turn.seen, done=turn.finished.is_set(), text=turn.answer if turn.finished.is_set() else "")

    def _cancel(self, turn, *, drain=False):
        # Publish the outcome of queueing Stop before a poll can read the
        # terminal error. Never hold this lock waiting for the reply thread.
        with self._lock:
            if not turn or turn.finished.is_set() or turn.error:
                return False
            if turn.cancelled:
                if not drain:                # Forget or shutdown also retires a draining helper.
                    turn.wire.close()
                return False
            turn.cancelled = True
            try:
                turn.wire.notify("session/cancel", dict(sessionId=turn.session))
            except ConnectError:
                turn.wire.close()
                return None
            turn.stop_requested = True
        if not turn.finished.wait(.25 if drain else 1) and not drain:
            turn.wire.close()
        return True

    def cancel(self, conv):
        with self._lock:
            turn = self._chat(conv).turn
            if turn and conv.get("_live_turn") != turn.receipt["id"]:
                raise ConnectError("Hermes moved to another turn. Choose the chat again.")
            if turn and turn.cancelled:
                raise ConnectError("I can't confirm that Hermes has stopped yet.")
        sent = self._cancel(turn, drain=True)
        if sent is None:
            raise ConnectError("I lost contact with Hermes. Check the chat to see whether it stopped.")
        return sent

    def forget(self, since):
        remove = []
        try:
            with self._lock:
                self._forget_epoch += 1
                if since and self._broken:
                    raise ConnectError("I couldn't read the local Hermes chat list to check the dates.")
                remove = [c for c in self._chats.values() if c.updated >= since]
                for c in remove:
                    del self._chats[c.id]
                if not since:
                    self._broken = False
                self._save(changed=bool(remove) or not since)
        finally:
            for c in remove:
                self._cancel(c.turn)

    def close(self):
        with self._lock:
            self._closed = True
            pending = [c.turn for c in self._chats.values() if c.turn]
        for turn in pending:
            self._cancel(turn)
