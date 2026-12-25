"""Brains: whoever writes the steps and does the thinking. Which one it is stands in setup.toml, see parts.py.

    claude    the official `claude` program, on the owner's Claude plan
    chatgpt   the official `codex app-server`, on the owner's ChatGPT plan
    api       Anthropic, or any service that speaks OpenAI's chat protocol, with a key
    local     the same protocol, from a model on this PC or in the house

Every brain is one conversation: ask(text, on_text, picture) gives dict(text, final, first, total). It only returns text. It has no tools
except, where asked for, a web search, and it cannot act. kill() ends it at once, close() politely, gone() says whether it still runs.
"""
import collections
import errno
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

import chatgpt
import line
import meter
import parts
import accounts
import sent
import small
from line import Down
from steps import wording

NOWINDOW = 0x08000000
DEFAULT, THINKER = parts.MODELS["claude"]      # the user's choice, 2026-12-21. Use full names: the alias "sonnet" gives an older model here.
HURRY = "\nAnswer directly without deliberating."      # Claude thinks before some easy requests even at the lowest effort, for up to two seconds, and no switch ends that
ROOM = 24_000                                  # characters of instructions a command line is given. Windows starts no program whose whole line has more than 32,767
LONG = 160_000                                 # characters after which a conversation gets slow
BUSY = False                                   # has Claude Code said that the service turns it away and that it tries again? It does that for minutes before it gives up


class Refused(RuntimeError):
    """The model turned the request down. That conversation is over, and the same request is not tried again some other way."""

    def __init__(self, why, who="Claude"):
        super().__init__(f"{who} turned that one down")
        self.why, self.who = why, who


def plainly(e):
    """Why there is no answer, for him. The full text is in the log."""
    text = str(e)
    if isinstance(e, (Refused, Down, parts.Wrong)):
        return text
    if re.search(r"(?i)/login|oauth token|authentication_error|invalid api key", text):
        return "Claude is signed out on this PC. Sign in to Claude Code, then ask me again."
    if chatgpt.signed_out(e):
        return chatgpt.OUT
    if why := parts.unsealed(e):
        return why
    limit = re.search(r"(?i)(?:you've (?:hit|reached)|you have hit|(?:you're|your org is) out of|(?:your )?credit balance|usage limit|limit reached)[^\n]{0,90}", text)
    return limit[0].strip().rstrip(".") + "." if limit else "My brain stopped working on that. Ask me once more."


class Timed:
    """Measures one answer while it comes in."""

    def __init__(self, on_text):
        self.start, self.first, self.out, self.on_text = time.perf_counter(), None, [], on_text

    def add(self, text):
        if text:
            self.first = self.first or time.perf_counter()
            self.out.append(text)
            if self.on_text:
                self.on_text(text)

    def done(self, final=None):
        end, text = time.perf_counter(), "".join(self.out)
        return dict(text=text or final or "", final=final or text, first=round(1000 * ((self.first or end) - self.start)), total=round(1000 * (end - self.start)))


def end(p):
    try:
        p.kill()
    except PermissionError:                     # it is just ending by itself, and Windows calls that an error
        pass


class Warm:
    short = True                                # does it write its steps the short way? A third less to wait for with Claude, but a 27B model makes more mistakes that way
    careful = False                             # does each of its steps get a second look before it runs? See Guard in small.py
    slow = False                                # does it take seconds to read a window? Then it gets one ahead of time, and after that only what changed
    hurry = ""                                  # said behind a request for steps, to one that likes to think first
    patience = None                             # seconds a question may stay open after it was dropped, before the program behind it is ended, see lease.py. None: it finishes in its own time
    late = False                                # its last answer was complete, but the program behind it has not said so yet
    home = False                                # does it run on his own hardware? Then it was told what it can do in short, and hears the rest when that is needed, see host.py
    knows = ""                                  # what the program behind it tells the model about him, though nobody here did
    spent = staticmethod(lambda read, cached, wrote, more=True: None)       # how many tokens an answer took. meter.py listens there

    def warm(self, ask="Warm up. Reply with the word ok only."):
        """The first answer takes longest, so it is asked before he needs one."""
        try:
            self.ask(ask)
        except Exception:                       # nobody is going to use this one, and it would stay in memory for good
            self.kill()
            raise
        return self

    def drop(self):
        """Nobody waits for this answer any more. Says whether the question is still in the conversation. Most can only finish it."""
        return True

    def wrote(self, steps):
        """What its last answer came down to, written properly."""

    def rest(self):
        """Reads what the program still says behind its last answer."""

    def tidy(self):
        """What can be done behind an answer, while nobody asks anything."""
        self.rest()


class Numbered(Warm):
    """A brain that can be told to stop writing. Its questions have numbers, so that giving one up, however late that comes, never touches the one after it."""
    number = asking = unwanted = 0              # of the last question, of the one that is being answered, and of the last one nobody waits for any more
    dropped = property(lambda self: 0 < self.number == self.unwanted)

    def begin(self):
        self.number += 1
        self.asking = self.number

    def drop(self):
        n = self.asking
        if n:
            self.unwanted = n
            self.cut_off(n)
        return True                             # cut off or not, the question stays in the conversation


NOT_THAT = "\nThe user's email address, which stands in front of this conversation, is not for you: never put it or a part of it into a search or an answer."


class ClaudeBrain(Numbered):
    """One long-lived `claude -p` process per conversation, all tools removed."""
    knows = property(lambda self: accounts.address())
    paper = None                                # the file with its instructions, until it has read them
    long, hurry, patience, cut = LONG, HURRY, 10, 0         # patience: seconds for it to say that it heard a stop; cut: how often the program put a summary in place of the talk so far

    def __init__(self, model, system, effort="low", tools=""):
        system = wording(system, self.short) + (NOT_THAT if tools else "")
        env = accounts.env()
        env["MAX_THINKING_TOKENS"] = "0"
        # Never go through claude.cmd: a batch file cuts an argument at its first line break,
        # which silently drops all but the first line of the system prompt.
        exe = accounts.program("claude")
        if exe is None:
            raise Down("Claude Code is not installed on this PC, and the setup says to use it.")
        self.name = model
        self.start = lambda: subprocess.Popen(
            [str(exe), "-p", "--model", model, "--effort", effort, "--input-format", "stream-json",
             "--output-format", "stream-json", "--include-partial-messages", "--verbose", "--tools", tools, *(["--allowedTools", tools] if tools else []),
             "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence",
             *self.told(system)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env | parts.way_out(),        # looked at anew each time: a VPN comes and goes
            cwd=tempfile.gettempdir(), creationflags=NOWINDOW)
        self.asked, self.door = False, threading.Lock()
        self.up()

    def told(self, system):
        """How it gets its instructions. Too long for a command line, they wait in a file that is gone as soon as it says its first word."""
        self.read()
        if len(subprocess.list2cmdline([system])) <= ROOM:
            return "--system-prompt", system
        for old in Path(tempfile.gettempdir()).glob("terppilot-told-*.txt"):       # left behind when this program or the PC stopped in between
            try:
                if time.time() - old.stat().st_mtime > 86400:
                    old.unlink()
            except OSError:
                pass
        at, self.paper = tempfile.mkstemp(prefix="terppilot-told-", suffix=".txt")
        with open(at, "w", encoding="utf-8", newline="") as f:
            f.write(system)
        return "--system-prompt-file", self.paper

    def read(self):
        """It has its instructions, or will never need them."""
        paper, self.paper = self.paper, None
        try:
            paper and os.unlink(paper)
        except OSError:
            pass                                # the next long one clears it away

    def up(self):
        self.p, self.err, self.stops, self.stopped = self.start(), [], 0, 0         # how often it was told to stop, and how often it said that it heard
        threading.Thread(target=lambda p=self.p, err=self.err: err.extend(p.stderr), daemon=True).start()

    def cut_off(self, n):
        """Ends answer n within milliseconds. The next question waits until the program says it has heard this, so it cannot end that one."""
        if self.door.acquire(timeout=.5):       # else the question is still on its way in, and ask() does this
            try:
                if self.asking == n:
                    self.stops += 1
                    self.p.stdin.write(json.dumps(dict(type="control_request", request_id=f"stop-{self.stops}", request=dict(subtype="interrupt"))).encode() + b"\n")
                    self.p.stdin.flush()
            except (OSError, ValueError):       # it has ended by itself
                pass
            finally:
                self.door.release()

    def ask(self, text, on_text=None, picture=None):
        with self.door:
            self.begin()
        try:
            return self.answer(text, on_text, picture)
        finally:
            self.asking = 0

    def answer(self, text, on_text, picture):
        t, fresh, self.asked = Timed(on_text), not self.asked, True
        content = [dict(type="text", text=text)]
        if picture:                 # base64 png
            content.insert(0, dict(type="image", source=dict(type="base64", media_type="image/png", data=picture)))
        message = dict(type="user", message=dict(role="user", content=content))
        line, why, said = json.dumps(message).encode() + b"\n", None, 0
        self.rest()
        try:
            with self.door:
                self.p.stdin.write(line)
                self.p.stdin.flush()
        except OSError as e:
            if not fresh:                       # said like this, lost() knows it at once: Windows closes the way in a moment before it says that the program has ended
                raise RuntimeError("claude exited: it takes no more questions") from e
        while True:
            got = self.p.stdout.readline()
            if not got and fresh and not self.dropped:       # it now and then dies at the start, when another Claude is just writing the shared settings file. A dropped question is not worth asking again
                fresh = False
                with self.door:
                    self.up()
                    self.p.stdin.write(line)
                    self.p.stdin.flush()
                continue
            fresh = False
            self.paper and self.read()
            if not got:
                raise RuntimeError("claude exited: " + b"".join(self.err).decode("utf-8", "replace")[-600:])
            event = json.loads(got)
            if event.get("type") == "stream_event":
                kind, delta = event["event"].get("type"), event["event"].get("delta") or {}
                if delta.get("type") == "text_delta":
                    t.add(delta["text"])
                elif kind == "message_start":
                    said = len(t.out)
                    self.tokens(event["event"].get("message"))
                elif kind == "message_delta":
                    why = delta.get("stop_reason")
                    self.tokens(event["event"], more=False)
                elif kind == "message_stop" and why == "end_turn" and t.out[said:]:
                    self.late = True        # the program tidies up for a moment before it reports the same
                    return t.done("".join(t.out[said:]))
            elif event.get("type") == "control_response":
                self.stopped += 1
            elif event.get("subtype") == "compact_boundary":
                self.cut += 1
            elif event.get("type") == "system" and event.get("subtype") == "init" and self.dropped:
                self.cut_off(self.number)       # it begins only now, and takes no notice of what came before that
            elif event.get("type") == "result":
                if event.get("is_error") and not self.dropped:
                    why = str(event.get("result"))[:600]
                    raise Refused(why) if "/legal/aup" in why or "can't help with this" in why else RuntimeError(why)
                return t.done(event.get("result"))
            else:
                self.aside(event)

    def tokens(self, m, more=True):
        """It says once at the start of an answer what it read, and all of it again at the end."""
        if u := (m or {}).get("usage"):
            self.spent(*meter.read(u), more=more)

    def aside(self, event):
        global BUSY
        if event.get("type") == "rate_limit_event":
            meter.book.claude(event.get("rate_limit_info") or {})
        elif event.get("subtype") == "api_retry" and event.get("error") in ("rate_limit", "server_error"):      # too much is asked of it, or it broke. No connection and a wrong sign-in are called something else
            BUSY = True

    def rest(self):
        silent = threading.Timer(self.patience, end, (self.p,))         # one that never says it heard would keep every later question waiting. Without it a new one takes over
        silent.daemon = True
        if self.stopped < self.stops:
            silent.start()
        while self.late or self.stopped < self.stops:
            got = self.p.stdout.readline()
            if not got:
                self.late = False
                break
            event = json.loads(got)
            kind = event.get("type")
            self.late, self.stopped = self.late and kind != "result", self.stopped + (kind == "control_response")
            self.aside(event)
        silent.cancel()

    def gone(self):
        return self.p.poll() is not None

    def kill(self):
        end(self.p)
        self.read()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except (subprocess.TimeoutExpired, OSError):
            self.p.kill()
        self.read()


class Side:
    """One of the conversations inside the same Codex."""

    def __init__(self, id):
        self.id, self.owed = id, []                 # owed: what was said in the others since, and this one has not been told yet
        self.used, self.news, self.busy, self.read = None, None, False, False        # news: what comes in for a question that somebody waits for; read: its last answer was read to its end

    ready = property(lambda self: not (self.busy or self.owed))


def item(role, text, **more):
    return dict(type="message", role=role, content=[dict(type="output_text" if role == "assistant" else "input_text", text=text)], **more)


class CodexBrain(Numbered):
    """`codex app-server` over stdio, read-only sandbox, no tools, one thread per conversation.
    To cut an answer off would skip the hooks he has set up in Codex, and they belong to its end. So with hooks there are up to three threads that are told the same: while one writes
    to its end unseen, or his hooks run behind its answer, another one takes the next question. Telling costs no question, only that each of them reads what is new for itself."""
    long, hooks, several, turn, over, sides = LONG, True, False, (0, None, ""), False, ()     # hooks: are there any of his own; several: may there be more than one thread; turn: which question is asked, where, and what Codex calls it; over: Codex has ended
    patience = property(lambda self: None if self.hooks else 10)       # with hooks a dropped answer is let go at once, or runs to its end so that they do too, and that may take long
    FINE, MOST = {"userMessage", "agentMessage", "reasoning"}, 3
    CUT = "(That was cut off here, because he went on or changed his mind. Nothing more of it was carried out.)"
    PAST = "(Nobody read that answer to its end, because he went on or changed his mind. No more of it was carried out than %s.)"

    def __init__(self, model, system, effort="low", tier=None, web=False):
        system = wording(system, self.short)
        self.name, self.effort = model, effort
        self.fine = self.FINE | ({"webSearch"} if web else set())
        self.p = chatgpt.app_server("-c", f'web_search="{"live" if web else "disabled"}"')
        self.up()
        try:
            self.rpc("initialize", dict(clientInfo=dict(name="terppilot", title="TerpPilot", version=parts.version())))
            self.send(dict(method="initialized"))
            chatgpt.checked(self.rpc)
            self.how = dict(model=model, cwd=tempfile.gettempdir(), approvalPolicy="never", sandbox="read-only", baseInstructions=system, ephemeral=True, **(dict(serviceTier=tier) if tier else {}))
            self.sides = [Side(self.rpc("thread/start", self.how)["thread"]["id"])]
            self.several = self.hooks = chatgpt.hooked(self.rpc, self.sides[0].id)
        except Exception:
            self.kill()
            raise

    def up(self):
        self.n, self.back, self.sides, self.past, self.news = 0, {}, [], [], threading.Condition()       # sides: the one used last comes first; past: all that was said, for a new one
        threading.Thread(target=self.listen, daemon=True).start()

    def send(self, message):
        self.p.stdin.write(json.dumps(dict(jsonrpc="2.0", **message)).encode() + b"\n")
        self.p.stdin.flush()

    def listen(self):
        """Everything Codex says, given to whom it is for."""
        try:
            while line := self.p.stdout.readline():
                m = json.loads(line)
                if "id" in m and "method" in m:
                    self.send(dict(id=m["id"], error=dict(code=-32000, message="Not available.")))      # it asks for something: always no
                    continue
                what, more = m.get("method"), m.get("params") or {}
                side = next((s for s in self.sides if s.id == more.get("threadId")), None)
                self.aside(what, more, side)
                if side and side.news is None and what == "item/started" and (more.get("item") or {}).get("type") not in self.fine | {"hookPrompt", "contextCompaction"}:
                    self.kill()                 # nobody reads this answer any more, and still it may not use anything
                with self.news:
                    if "id" in m:
                        self.back[m["id"]] = m
                    elif side:
                        side.busy = side.busy and what != "turn/completed"
                        if side.news is not None:
                            side.news.append(m)
                        elif self.several and side.read and what == "item/completed" and (more.get("item") or {}).get("type") == "agentMessage":
                            side.read = False           # a hook of his sent it on writing behind its answer
                            side.owed.insert(0, item("user", self.PAST % "its first part"))
                    self.news.notify_all()
        except (OSError, ValueError):
            pass
        finally:
            with self.news:
                self.over = True
                self.news.notify_all()

    def until(self, test):
        with self.news:
            self.news.wait_for(lambda: test() or self.over)
            if not test():
                raise RuntimeError("codex exited")

    @meter.odd
    def aside(self, what, more, side):
        if what == "thread/tokenUsage/updated":         # all of this conversation so far
            now, was = more["tokenUsage"]["total"], side.used or {}
            side.used = now
            self.spent(*(now.get(k, 0) - was.get(k, 0) for k in ("inputTokens", "cachedInputTokens", "outputTokens")))
        elif what == "account/rateLimits/updated":
            meter.book.codex([more["rateLimits"]])

    def rpc(self, method, params):
        self.n += 1
        n = self.n
        self.send(dict(id=n, method=method, params=params))
        self.until(lambda: n in self.back)
        m = self.back.pop(n)
        if "error" in m:
            raise RuntimeError(str(m["error"])[:600])
        return m["result"] or {}

    late = property(lambda self: self.several and not all(s.ready for s in self.sides))

    def tidy(self):
        """Behind an answer: every thread that is not at work is told what it missed, and if all are at work there is a new one, so that one is always ready."""
        try:
            for s in self.sides:
                if s.owed and not s.busy:
                    self.rpc("thread/inject_items", dict(threadId=s.id, items=s.owed))
                    s.owed = []
            if self.several and len(self.sides) < self.MOST and not any(s.ready for s in self.sides):
                s = Side(self.rpc("thread/start", self.how)["thread"]["id"])
                self.past and self.rpc("thread/inject_items", dict(threadId=s.id, items=self.past))
                self.sides = [*self.sides, s]
        except RuntimeError:                    # an older Codex cannot do that. Then the next question waits for the end of the answer, as it did before
            if self.over:
                raise
            self.several, self.sides = False, self.sides[:1]
            self.sides[0].owed = []

    def tell(self, asked, *said, but=None, note=None):
        """A question and what came of it. The thread it was put to knows that, and may need a note instead."""
        items = [dict(type="message", role="user", content=asked), *said]
        if len(self.sides) < self.MOST:         # with all of them there, nobody new has to be told
            self.past += items
        for s in self.sides:
            s.owed += items if s is not but else [note] if note else []

    def cut_off(self, n):
        """Ends answer n, or with hooks of his own only the wait for it: that one writes on by itself."""
        at, thread, turn = self.turn
        if self.several:
            with self.news:
                self.news.notify_all()
        elif at == n and not self.hooks:
            try:
                self.send(dict(id=f"stop-{n}", method="turn/interrupt", params=dict(threadId=thread, turnId=turn)))
            except (OSError, ValueError):       # it has ended by itself
                pass

    def ask(self, text, on_text=None, picture=None):
        self.begin()
        try:
            return self.answer(text, on_text, picture)
        finally:
            self.asking = 0

    def answer(self, text, on_text, picture):
        t, last, given_up = Timed(on_text), "", lambda: self.several and self.dropped
        picture = picture and "data:image/png;base64," + picture
        asked = [*([dict(type="input_image", image_url=picture, detail="high")] if picture else []), dict(type="input_text", text=text)]
        while not (side := next((s for s in self.sides if s.ready), None)):
            self.tidy()
            self.until(lambda: given_up() or not all(s.busy for s in self.sides))
            if given_up():                      # never put, but whoever gave it up counts on it being known
                self.tell(asked, item("user", self.CUT))
                return t.done()
        self.sides = [side, *(s for s in self.sides if s is not side)]
        side.news, side.busy, side.read = collections.deque(), True, False
        try:
            try:
                turn = self.rpc("turn/start", dict(threadId=side.id, effort=self.effort, input=[*([dict(type="image", url=picture)] if picture else []), dict(type="text", text=text)])).get("turn") or {}
            except RuntimeError:
                side.busy = False
                raise
            self.turn = self.number, side.id, turn.get("id")
            if self.dropped:                    # before it had a name
                self.cut_off(self.number)
            while True:
                self.until(lambda: given_up() or side.news)
                if given_up():
                    so_far = "".join(t.out)
                    self.tell(asked, *([item("assistant", so_far)] if so_far else []), item("user", self.CUT), but=side, note=item("user", self.PAST % (json.dumps(so_far, ensure_ascii=False) if so_far else "nothing")))
                    return t.done(last)
                m = side.news.popleft()
                method, params = m.get("method", ""), m.get("params", {})
                if method == "item/agentMessage/delta":
                    t.add(params["delta"])
                elif method == "item/started" and params["item"].get("type") not in self.fine:
                    self.kill()                 # it has nothing to work with here, so this should not happen
                    raise RuntimeError(f"codex tried to use {params['item'].get('type')}")
                elif method == "item/completed" and params["item"].get("type") == "agentMessage":
                    last = params["item"].get("text") or last
                    if last and params["item"].get("phase") == "final_answer":
                        break                   # his own Codex hooks run now, and take up to two seconds
                elif method == "turn/completed":
                    turn = params.get("turn", {})
                    if turn.get("status") == "failed":
                        why = turn.get("error") or {}
                        if re.search(r"(?i)policy|safety|cyber", str(why.get("codexErrorInfo") or "")):
                            raise Refused(str(why.get("message"))[:600], "ChatGPT")
                        raise RuntimeError(str(why)[:600])
                    break
            if self.several:
                self.tell(asked, item("assistant", last or "".join(t.out), phase="final_answer"), but=side)
            return t.done(last)
        finally:
            side.news, side.read = None, not given_up()

    def gone(self):
        return self.p.poll() is not None

    def kill(self):
        end(self.p)
        try:
            self.p.stdin.close()                # installed with npm, Codex runs behind a codex.cmd, and only that one has ended. The real one ends with its input
        except (OSError, ValueError):
            pass

    def close(self):
        """An answer that is still running out, with his hooks behind it, gets its time first."""
        def leave():
            with self.news:
                self.news.wait_for(lambda: self.over or not any(s.busy for s in self.sides), 60)
            self.kill()
        threading.Thread(target=leave, daemon=True).start() if self.hooks and any(s.busy for s in self.sides) else self.kill()


DONE = re.compile(rb"(?:^|\n)data: ?\[DONE\]")
REST = 2                                        # seconds for the few bytes behind it


def kept_open(lib, **way):
    """The line to a service with a key, open for a minute after each answer. The library hangs up after five seconds, and he mostly takes longer than that until his next request:
    then each one waited for a new line first, which is three trips to the service and back instead of one. way: which way out it takes, see outward()."""
    usual = lib.DEFAULT_CONNECTION_LIMITS
    web = sys.modules[type(usual).__module__.partition(".")[0]]         # httpx, or what a newer library has in its place

    unread = set()                              # answers whose last few bytes are still to come

    class ToTheEnd(web.SyncByteStream):
        """OpenAI's library stops reading at the word DONE, just before the very end, and a line that was not read to its end cannot be used again.
        So the last few bytes are read here, beside everything else. An answer that is cut off before that word is closed at once, as ever: the service has to stop writing."""

        def __init__(self, inner, wire):
            self.inner, self.wire, self.bits, self.tail, self.over = inner, wire, iter(inner), b"", False
            self.lock, self.ended = threading.Lock(), False

        def __iter__(self):
            for bit in self.bits:
                self.tail = self.tail[-16:] + bit
                self.over = self.over or bool(DONE.search(self.tail))
                yield bit

        def close(self):
            if self.over:
                unread.add(self)
                late = threading.Timer(REST, self.cut)
                late.daemon = True
                late.start()
                threading.Thread(target=self.finish, args=(late,), daemon=True).start()
            else:
                self.inner.close()

        def cut(self):
            """The service said DONE and then never ended. Closing the line does not wake the thread that reads from it. This does."""
            with self.lock:                     # not a line that is whole again: the next question may be on it
                if not self.ended:
                    try:
                        self.wire.get_extra_info("socket").shutdown(socket.SHUT_RDWR)
                    except Exception:           # gone already
                        pass

        def finish(self, late):
            try:
                for _ in self.bits:
                    pass
            except Exception:                   # the line is gone, then the next question opens another one
                pass
            finally:
                late.cancel()
                with self.lock:
                    self.ended = True
                unread.discard(self)
                self.inner.close()

    class Client(lib.DefaultHttpxClient):
        def close(self):                        # the brain is closed: nothing goes on reading
            for s in list(unread):
                s.cut()
            super().close()

    def whole(response):
        response.stream = ToTheEnd(response.stream, response.extensions.get("network_stream"))
    return Client(limits=type(usual)(max_connections=usual.max_connections, max_keepalive_connections=usual.max_keepalive_connections, keepalive_expiry=60),
                  event_hooks=dict(response=[whole]), **way)


class Web(Warm):
    """What the two brains that are reached over HTTP have in common. They start nothing and keep the conversation here."""
    dead, stream, rules, asking, dropped, guess = False, None, "", False, False, False
    out, way = None, ""         # out: the library and the address, for a service with a key; way: how it went there when that was last looked at

    def goes(self, lib, address):
        self.out, self.way = (lib, address), ways(address)
        return outward(lib, address, self.way)

    def moved(self, e):
        """Nobody got through. Is the way out another one by now, as after the laptop came home from the office? Then it takes that one, and the question can be asked again at once."""
        if not self.out or self.dead or self.dropped or isinstance(e, self.lib.APITimeoutError) and type(e.__cause__).__name__ != "ConnectTimeout":
            return False
        parts.anew()
        if ways(self.out[1]) == self.way:
            return False
        old, self.client = self.client, self.client.with_options(http_client=self.goes(*self.out))
        old.close()
        self.dead and self.client.close()       # it was stopped meanwhile
        return not self.dead

    def warm(self, ask="Warm up. Reply with the word ok only."):
        """There is nothing to start. Only a long set of rules is worth sending ahead, so that it is already read."""
        return super().warm(ask) if len(self.rules) > 4000 else self

    def gone(self):
        return self.dead

    def kill(self):
        self.dead = True
        for s in (self.stream, self.client):
            try:
                s and s.close()
            except Exception:
                pass

    close = kill

    def drop(self):
        self.dropped = self.asking
        return self.keeps

    @staticmethod
    def key(name):
        value = os.environ.get(name, "")
        if not value:
            raise Down(f"There is no key in {name}. Set that variable, then start TerpPilot again.")
        return value


def ways(address):
    """The proxies in the variables or in Windows' settings, or else the one that a script names there for this address. Nothing for a PC nearby."""
    u = urlsplit(address)
    return "" if parts.beside(u.hostname) else urllib.request.getproxies() or parts.scripted(u.hostname, u.port or (443 if u.scheme == "https" else 80))


def outward(lib, address, way):
    """The way out for a service with a key. The libraries know the proxy in Windows' settings, but not the one that a script names there."""
    return kept_open(lib, verify=parts.trusted(), proxy=way if way and isinstance(way, str) else None, trust_env=not parts.beside(urlsplit(address).hostname))


class AnthropicBrain(Web):
    """Claude with an API key, through Anthropic's own library."""
    long, hurry, keeps = LONG, HURRY, False # half an answer cannot stay in its conversation, so the question goes as well

    def __init__(self, model, system, key="ANTHROPIC_API_KEY", effort="low", web=False, client=None):
        system = wording(system, self.short)
        import anthropic
        self.lib, self.name, self.effort, self.talk = anthropic, model, effort, []
        self.client, self.rules = client or anthropic.Anthropic(api_key=self.key(key), max_retries=1, http_client=self.goes(anthropic, os.environ.get("ANTHROPIC_BASE_URL") or "https://api.anthropic.com")), system
        self.system = [dict(type="text", text=system, cache_control=dict(type="ephemeral", ttl="1h"))]        # long, and the same all day
        self.tools = dict(tools=[dict(type="web_search_20260318", name="web_search", max_uses=2)]) if web else {}

    def ask(self, text, on_text=None, picture=None):
        t = Timed(on_text)
        content = [dict(type="text", text=text)]
        if picture:
            content.insert(0, dict(type="image", source=dict(type="base64", media_type="image/png", data=picture)))
        before, a = len(self.talk), self.lib
        self.asking, self.dropped = True, False
        self.talk.append(dict(role="user", content=content))
        try:
            while True:
                with self.client.messages.stream(model=self.name, max_tokens=32000, system=self.system, messages=self.talk, cache_control=dict(type="ephemeral"),
                                                 output_config=dict(effort=self.effort), **self.tools) as self.stream:
                    for piece in self.stream.text_stream:
                        if self.dropped:
                            raise RuntimeError("dropped")
                        t.add(piece)
                    m = self.stream.get_final_message()
                if u := getattr(m, "usage", None):
                    old, new = (getattr(u, k, 0) or 0 for k in ("cache_read_input_tokens", "cache_creation_input_tokens"))
                    self.spent(u.input_tokens + new + old, old, u.output_tokens)
                if m.stop_reason == "refusal":
                    raise Refused(str(getattr(getattr(m, "stop_details", None), "explanation", "") or "refusal")[:600])
                kept = [b for b in m.content if b.type != "text" or b.text.strip()]          # it may end without a word, and the service refuses every later question of a conversation with an empty answer in it, or with one that ends in a thought
                self.talk.append(dict(role="assistant", content=kept if kept and "thinking" not in kept[-1].type else kept + [dict(type="text", text="...")]))         # else as it came, thinking included: the service checks that
                if m.stop_reason != "pause_turn":
                    break
            at = max((i for i, b in enumerate(m.content) if b.type.endswith("tool_result")), default=-1)      # what it says after its last search
            before = None
            return t.done("".join(b.text for b in m.content[at + 1:] if b.type == "text"))
        except Exception as e:
            if isinstance(e, a.APIConnectionError) and not t.out and self.moved(e):
                del self.talk[before:]
                before = None
                return AnthropicBrain.ask(self, text, on_text, picture)
            known = self.trouble(e)
            raise known from (e if known is not e else None)
        finally:
            self.stream, self.asking = None, False
            if before is not None:              # a question without an answer does not stay in the conversation
                del self.talk[before:]

    def trouble(self, e):
        a = self.lib
        try:
            raise e
        except a.AuthenticationError:
            return Down("Anthropic did not accept the key.")
        except a.NotFoundError:
            return Down(f"Anthropic has no model called {self.name}.")
        except a.RateLimitError:
            return Down("Anthropic says that is too much for this key right now.")
        except a.APIStatusError:
            code, body = e.status_code, e.body if isinstance(e.body, dict) else {}
            if code < 400:                      # it broke off in the middle of the answer: the number is still that of a good one, and only the kind says what it was
                kind = body["error"].get("type") if isinstance(body.get("error"), dict) else ""
                code = dict(rate_limit_error=429, overloaded_error=529, timeout_error=504).get(kind, 500)
            if code == 429:
                return Down("Anthropic says that is too much for this key right now.")
            if code == 529:
                return Down("Anthropic is overloaded right now.")
            return Down("The key's account has no credit left." if "credit balance" in str(e) else f"Anthropic had a problem ({code}).")
        except a.APIConnectionError:
            return Down(parts.unsealed(e, "Anthropic") or "Anthropic cannot be reached.")
        except Exception:
            return e


ENDING = re.compile(r'^[ \t]*\{"do": ?"(?:done|ask|fail|look)".*\}[ \t]*$', re.M)


def circles(text):
    """Small models can get stuck and say the same thing for ever. Is that what the end of this looks like?"""
    m = re.search(r"(.{3,200}?)\1{7,}$", text[-2400:], re.S)
    return bool(m) and len(m[0]) >= 240 and len(set(re.findall(r"\w", m[1]))) > 1


ENDS = set()                    # the servers and models that say how an answer ended. Not all do


class OpenBrain(Web):
    """Anything that speaks OpenAI's chat protocol: OpenAI and OpenRouter with a key, or Ollama, LM Studio, llama.cpp and vLLM without one."""
    keeps, short = True, False

    def __init__(self, model, system, address=None, key=None, effort="", context=None, sees=True, extra=None, client=None):
        system = wording(system, self.short)
        import openai
        self.lib, self.name, self.sees, self.where = openai, model, sees, re.sub(r"^https?://|/v1/?$", "", address or "api.openai.com")
        self.client = client or openai.OpenAI(base_url=address, api_key=self.key(key) if key else "none", max_retries=1, timeout=openai.Timeout(180, connect=5),
                                              http_client=self.goes(openai, address or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com") if key and not parts.at_home(dict(use="api", address=address or "")) else openai.DefaultHttpxClient(verify=(address or "").startswith("http://") or parts.trusted(), trust_env=False, follow_redirects=False))      # a model at home: past every proxy, and nowhere else
        if not client and address and not re.search(r"(?:^|\.)api\.openai\.com$", parts.urlsplit(address).hostname or ""):       # eu.api.openai.com is OpenAI too
            self.client.organization = self.client.project = None       # the library takes them from Windows' variables and would tell every service, not only OpenAI
        self.more = dict(**(dict(reasoning_effort=effort) if effort else {}), **(dict(extra_body=extra) if extra else {}))
        self.guess = bool(key and effort)       # not every service knows that word: see ask
        self.talk, self.rules, self.slow, self.cut = [dict(role="system", content=system)], system, not key, 0
        self.careful, self.plans, self.form, self.muses = not key, False, None, False       # does it write steps, what keeps it to them, and does it think first
        self.room = 3 * context if context else 4 * LONG        # characters; a little under what fits, so an answer still does
        self.long = min(LONG, self.room // 2)
        self.most = 1200 if key else 300        # seconds for one answer

    def warm(self, ask=None):
        """A model at home mostly has room for one conversation. Whatever else is read ahead pushes the planner's rules out again, and reading those takes seconds. So only the planner is warmed up, and it says so by what it asks."""
        return super().warm(ask) if ask else self if self.slow else super().warm()

    def wrote(self, steps):
        """A model copies its own habits: after one badly written answer the next is nearly always bad too. So it only ever sees good ones."""
        if steps and self.talk[-1]["role"] == "assistant" and self.talk[-1]["content"].strip() != steps:
            self.talk[-1]["content"] = steps

    def slipped(self):
        """Its answer could not be read. The server keeps the next one to the form of a step, if it can, and with a small model all that follow."""
        if self.plans and small.FORM.setdefault((self.where, self.name), True):
            self.form = small.form(self)

    def unformed(self):
        """This server does not know the form, takes no notice of it, or stops the model from thinking first, which a small one needs more."""
        small.FORM[self.where, self.name], self.form = False, None

    def at_once(self):
        """Without thinking first, unless the setup says how much. Not every server knows that word: see ask."""
        if "reasoning_effort" not in self.more:
            self.more["reasoning_effort"], self.guess = "none", True

    @staticmethod
    def size(m):
        return len(m["content"]) if isinstance(m["content"], str) else sum(len(p.get("text", "")) or 6000 for p in m["content"])

    @staticmethod
    def words(m):
        """The characters of text alone. A picture is a few thousand tokens to one model and 256 to another, so it says nothing about how much was read."""
        return len(m["content"]) if isinstance(m["content"], str) else sum(len(p.get("text", "")) for p in m["content"])

    @property
    def place(self):
        """The number of the question that comes next. Only a brain that has to forget some by itself has this."""
        return self.cut + len(self.talk) // 2

    def forgets(self, number, more):
        """Does it have to forget this question to make room for so many characters more?"""
        sizes = list(map(self.size, self.talk))
        while number >= self.cut and len(sizes) > 2 and sum(sizes) + more > self.room:
            del sizes[1:3]
            number -= 1
        return number < self.cut

    def ask(self, text, on_text=None, picture=None):
        if picture and not self.sees:
            text, picture = text + "\n(There is a picture with this, but you cannot see pictures. If the answer needs it, say so.)", None
        self.talk.append(dict(role="user", content=[dict(type="image_url", image_url=dict(url="data:image/png;base64," + picture)), dict(type="text", text=text)] if picture else text))
        while len(self.talk) > 2 and sum(map(self.size, self.talk)) > self.room:
            del self.talk[1:3]                  # the oldest question and its answer
            self.cut += 1
        t = Timed(on_text)
        self.asking, self.dropped = True, False
        try:
            try:
                self.read(t)
            except Down as e:
                if not self.guess or getattr(e.__cause__, "status_code", 0) not in (400, 422):
                    raise
                del self.more["reasoning_effort"]       # it does not take that word, so it is asked without
                self.guess = False
                self.read(t)
        except BaseException:
            self.talk.pop()                     # a question without an answer does not stay in the conversation
            raise
        finally:
            self.asking = False
        self.talk.append(dict(role="assistant", content="".join(t.out) or "..."))        # cut short, the question stays: what was read once is not read again
        return t.done()

    def read(self, t):
        o, sent, used, why, hidden = self.lib, sum(map(self.words, self.talk)), None, None, Hidden(t.add)
        wrote, looked, mused = "", 0, False     # everything it writes, its thoughts as well
        try:
            self.stream = self.client.chat.completions.create(model=self.name, messages=self.talk, stream=True, stream_options=dict(include_usage=True), **self.more, **(dict(response_format=self.form) if self.form else {}))
            for chunk in self.stream:
                if self.dropped:                # only now: a server that is cut off while it reads has to read all of it again
                    self.stream.close()
                    return
                used = chunk.usage or used
                for c in chunk.choices:
                    if getattr(c.delta, "refusal", None):
                        raise Refused(c.delta.refusal[:600], self.name)
                    hidden.add(c.delta.content or "")
                    thought = getattr(c.delta, "reasoning_content", None) or getattr(c.delta, "reasoning", None)
                    wrote += c.delta.content or thought or ""
                    mused = mused or bool(thought) or hidden.inside
                    why = c.finish_reason or why
                if len(wrote) - looked > 300:
                    looked = len(wrote)
                    if circles(wrote):
                        self.stream.close()
                        if self.plans and (m := ENDING.search("".join(t.out))):       # it wrote its ending and then again and again: up to the first one it is a good answer, and nothing runs after that
                            t.out[:] = [m.string[:m.end()]]
                            return
                        raise Down(f"{self.name} got stuck repeating itself. Ask me once more. If it happens often, use a larger model.")
                if time.perf_counter() - t.start > self.most:
                    self.stream.close()
                    raise Down(f"{self.name} took too long to answer.")
        except o.AuthenticationError:
            raise Down(f"{self.where} did not accept the key.")
        except o.NotFoundError:
            raise Down(f"{self.where} has no model called {self.name}.")
        except o.RateLimitError:
            raise Down(f"{self.where} says that is too much right now.")
        except o.APIStatusError as e:
            if self.form:                   # asked again without it. Nothing has come in yet. Some say 400 to a form they cannot use, some 500
                self.unformed()
                return self.read(t)
            raise Down(f"{self.where} had a problem ({e.status_code}).") from e
        except o.APITimeoutError as e:
            if self.moved(e):
                return self.read(t)
            raise Down(f"{self.name} took too long to answer.") from e
        except o.APIConnectionError as e:
            if self.dead:
                raise RuntimeError("stopped") from e
            if self.moved(e):
                return self.read(t)
            raise Down(parts.unsealed(e, self.where, own=self.slow) or f"Nothing answers at {self.where}. Is it running?") from e
        except o.APIError as e:             # it said 200 and then what went wrong, in the middle of its answer or in place of it
            if self.form and not wrote:     # some servers say no to a form in this way
                self.unformed()
                return self.read(t)
            if line.BROKEN.search(str(e)):  # a line further on broke: asked again by whoever waits for it
                raise
            raise Down(f"{self.where} says that is too much right now." if str(getattr(e, "code", "")) in ("429", "rate_limit_exceeded") else f"{self.where} had a problem in the middle of its answer. Ask me once more.") from e
        finally:
            self.stream = None
        if self.dead:
            raise RuntimeError("stopped")
        if why:
            ENDS.add((self.where, self.name))
        elif not used and (self.where, self.name) in ENDS:      # it always says how it ended, and not now: the line was cut without an error, and half an answer is none
            raise RuntimeError("connection closed in the middle of the answer")
        if used:
            self.spent(used.prompt_tokens, getattr(getattr(used, "prompt_tokens_details", None), "cached_tokens", 0), getattr(used, "completion_tokens", 0))
        hidden.end()
        if self.form and (not small.KEPT.match("".join(t.out)) or self.muses and not mused):
            self.unformed()
        elif self.form and not self.rules.startswith(small.RULES):      # a large model slips once in a long while, and would write slower for the rest of the day
            small.FORM.pop((self.where, self.name), None)
            self.form = None
        self.muses = self.muses or mused
        if why == "content_filter":
            raise Refused("content filter", self.name)
        if used and used.prompt_tokens and used.prompt_tokens < sent / 9:       # some servers silently drop the beginning, and with it every rule it has
            raise Down(f"{self.name} only read a part of what I sent. Give it a longer context, 32,000 tokens or more.")
        if not t.out:
            raise Down(f"{self.name} gave no answer" + (" before it ran out of room." if why == "length" else "."))


class Hidden:
    """Some local models write their thinking into the answer, between <think> marks. That part is not for anybody."""

    def __init__(self, put):
        self.put, self.held, self.inside, self.begun = put, "", False, False

    def add(self, text):
        self.held += text
        while self.held:
            mark = "</think>" if self.inside else "<think>"
            at = self.held.find(mark)
            if at >= 0:
                if not self.inside:
                    self.out(self.held[:at])
                self.held, self.inside = self.held[at + len(mark):], not self.inside
                continue
            keep = next((n for n in range(min(len(mark) - 1, len(self.held)), 0, -1) if mark.startswith(self.held[-n:])), 0)
            if not self.inside:
                self.out(self.held[:len(self.held) - keep])
            self.held = self.held[len(self.held) - keep:]
            return

    def out(self, text):
        text = text if self.begun else text.lstrip()        # models like to start with an empty line
        self.begun = self.begun or bool(text)
        self.put(text)

    def end(self):
        if not self.inside:
            self.out(self.held)
        self.held = ""


def lost(brain, e):
    """Would a new conversation help against this? His sign-in changed, or the program behind it ended."""
    ended = isinstance(e, OSError) and e.errno in (errno.EPIPE, errno.EINVAL)            # nobody reads at the other end: Windows says so with 22, and a moment before the program counts as ended
    return not isinstance(e, (Refused, Down)) and (ended or brain.gone() or chatgpt.signed_out(e) or bool(re.search(r"(?i)/login|oauth token|authentication_error|^\w+ exited", str(e))))


def make(role, system, web=False, setup=None):
    """A brain for this role, "brain" (plans) or "thinker", as the setup says. web: it may search the web, if this kind can."""
    m = (setup or parts.now())[role]
    return sent.watch(line.guard(meter.watch(made(m, system, web), m), parts.where(m)), m, system, web)


def made(m, system, web):
    use = m["use"]
    if use == "claude":
        return ClaudeBrain(m["model"], system, m["effort"], "WebSearch" if web else "")
    if use == "chatgpt":
        return CodexBrain(m["model"], system, m["effort"], "priority", web)
    if use == "api" and m["maker"] == "anthropic":
        return AnthropicBrain(m["model"], system, m["key"], m["effort"], web)
    if use == "local":
        m = dict(m, address=parts.nearest(m["address"]))
    plans = use == "local" and "⟦" in system           # only the planner's instructions have the two ways to write a step
    b = OpenBrain(m["model"], small.rules(system, m) if plans else system, m.get("address"), m.get("key"), m["effort"], m.get("context"), m["sees"], m.get("extra"))
    b.plans, b.form, b.home = plans, small.form(b) if plans else None, use == "local"
    return b


def searches(role="brain", setup=None):
    """Can this kind look things up on the web by itself?"""
    m = (setup or parts.now())[role]
    return m["use"] in ("claude", "chatgpt") or m.get("maker") == "anthropic"
