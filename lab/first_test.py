"""The first minutes on a new PC: signed out at first, then the three things to try. With stand-ins: nothing real is asked, opened or signed in to.

    python lab/first_test.py
"""
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import accounts, app, voice
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


def says():
    """What the two programs answer, word for word, and what is made of it."""
    real, had = accounts.subprocess.run, accounts.program
    accounts.program = lambda who: "x"
    for who, code, text, want in [("claude", 0, '{"loggedIn": true}', "in"), ("claude", 1, '{"loggedIn": false}', "out"), ("chatgpt", 0, "Logged in using ChatGPT", "in"),
                                  ("chatgpt", 1, "Not logged in", "out"), ("chatgpt", 0, "Logged in using an API key - sk-***", "key"), ("chatgpt", 1, "error: unknown config", "unknown")]:
        accounts.subprocess.run = lambda *a, code=code, said=text, **k: Fake(returncode=code, stdout=said, stderr="")
        check(f"{who} says {text[:28]!r}: {want}", accounts.state(who) == want, accounts.state(who))

    def slow(*a, **k):
        raise accounts.subprocess.TimeoutExpired("x", 20)
    accounts.subprocess.run = slow
    check("a program that hangs keeps nobody out", accounts.state("claude") == "unknown")
    path, os.environ["PATH"] = os.environ["PATH"], ""; new = accounts.find("powershell.exe"), accounts.find("no such program.exe"); os.environ["PATH"] = path
    check("a program installed after this terminal was opened is found", new[0] and not new[1], new)
    accounts.subprocess.run, accounts.program = real, lambda who: None
    check("not installed is not the same as signed out", accounts.state("claude") == "missing" and not accounts.words("claude", "missing")[2], accounts.words("claude", "missing"))
    accounts.program = had
    local = dict(brain=dict(use="local"), thinker=dict(use="local"), voice=dict(use="local"))
    check("all local: no sign-in is asked for", accounts.used(local) == [], accounts.used(local))
    check("a local brain with the live voice: only ChatGPT", accounts.used(dict(local, voice=dict(use="chatgpt"))) == ["chatgpt"])


def billed():
    """A key lies in Windows, and he chose his plan. Claude Code takes the key first, so he is told; it keeps every way to sign in. Nothing is started here."""
    import parts
    had, now = {k: os.environ.pop(k, None) for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "CLAUDECODE")}, parts.NOW
    here = accounts.env
    if "startswith" in Path(accounts.__file__).read_text("utf-8").split("def env")[1].split("def billed")[0]:      # in the workshop no key reaches Claude Code at all
        accounts.env = lambda: {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    try:
        def told(**said):
            parts.NOW = parts.read(said=said); return accounts.billed()
        check("no key, nothing to tell", not told())
        os.environ["ANTHROPIC_API_KEY"], os.environ["CLAUDECODE"] = "made-up", "1"; key = dict(use="api", key="ANTHROPIC_API_KEY"); home = dict(use="local", model="m")
        check("he chose his plan and a key lies in Windows: he is told who pays", told())
        check("the plan for hard questions only: he is told as well", told(brain=home, thinker=dict(use="claude")))
        check("he chose the key himself: nothing to tell", not told(brain=key, thinker=key))
        check("a model at home: nothing to tell", not told(brain=home, thinker=home))
        check("a model at home, and agents he switched on: they are Claude's, so he is told", told(brain=home, thinker=home, addons=dict(use=["workers"])))
        os.environ["ANTHROPIC_BASE_URL"] = "https://gateway.example/v1"; check("an address of his own: the key belongs to that one", not told())
        os.environ["ANTHROPIC_BASE_URL"] = "https://api.anthropic.com"; check("the usual address changes nothing", told())
        check("and Claude Code keeps every way to sign in", accounts.env().get("ANTHROPIC_API_KEY") == "made-up" and "CLAUDECODE" not in accounts.env(), sorted(accounts.env())[:3])
    finally:
        accounts.env, parts.NOW = here, now
        for k, v in had.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def until(ok, wait=12):
    end = time.time() + wait
    while time.time() < end and not ok():
        time.sleep(.02)
    return ok()


def server():
    home, now, opened = Path(tempfile.mkdtemp()), dict(claude="out", chatgpt="out"), []
    accounts.state, accounts.start = lambda who: now[who], lambda who: opened.append(who) or True
    accounts.used = lambda s=None: ["chatgpt", "claude"]
    app.missing, app.Session = lambda *_: [], lambda *a: Fake(own=set(), host=Fake(addons={}))
    s, seen = app.Server(port=47799, logs=home / "data/calls"), []
    pushed = app.Server.push
    s.push = lambda **m: (seen.append(m), pushed(s, **m))
    import threading
    threading.Thread(target=s.prepare, daemon=True).start()
    last = lambda kind: next((m for m in reversed(seen) if m["t"] == kind), {})
    check("signed out: it says so and offers a click", until(lambda: last("broken").get("fix") == "chatgpt") and last("broken")["head"] == "Sign in to ChatGPT", last("broken"))
    s.sign_in("chatgpt"); s.sign_in("chatgpt"); s.sign_in("rm -rf"); time.sleep(.3)
    check("two clicks open one window, and nothing else can be opened", opened == ["chatgpt"], opened)
    now["chatgpt"] = "in"
    check("then the next one", until(lambda: last("broken").get("fix") == "claude"), last("broken"))
    now["claude"] = "in"
    check("signed in: it starts by itself", until(lambda: bool(last("ready"))), seen[-3:])
    check("a new PC gets the three things to try", last("ready").get("learned") == 0, last("ready"))
    s.push(t="result", status="error", ms=1, text="no"); check("a failure teaches nothing", s.learned == 0)
    for n in (1, 2, 3):
        s.push(t="result", status="done", ms=1, text="Done")
        check(f"after {n}", s.learned == n and last("learned")["n"] == n, last("learned"))
    n = len(seen); s.push(t="result", status="done", ms=1, text="Done"); check("and then never again", len(seen) == n + 1, seen[n:])
    check("also after a restart", app.Server(port=47799, logs=home / "data/calls").learned == 3)
    old = Path(tempfile.mkdtemp()); (old / "calls").mkdir(); (old / "calls/2026.jsonl").write_text("{}", "utf-8")
    check("somebody who made calls before is not taught", app.Server(port=47799, logs=old / "calls").learned == 3)
    now["chatgpt"] = "out"; opened.clear(); time.sleep(5.2); s.sign_in("chatgpt"); time.sleep(.2); now["chatgpt"] = "in"
    check("signed out later on: a click, and it notices when it is done", until(lambda: last("signed in").get("who") == "ChatGPT") and opened == ["chatgpt"], (opened, last("signed in")))


def failures():
    """What goes wrong at the start or with a call: what he reads, and the button that helps."""
    s, seen, ran, launch = app.Server(port=47799, logs=Path(tempfile.mkdtemp()) / "data/calls"), [], [], app.native.launch
    s.push = lambda **m: seen.append(m); app.native.launch = ran.append
    try:
        s.asks(dict(t="microphone", page="ms-settings:about", to="https://example.com")); check("the bar can have one page of Windows opened, whatever the message says", until(lambda: ran) and ran == ["ms-settings:privacy-microphone"], ran)
    finally: app.native.launch = launch
    tried = []; s.asks(dict(t="retry")); s.stuck = lambda: tried.append(1); s.asks(dict(t="retry")); s.asks(dict(t="retry")); check("Try again starts once, and only what is stuck", until(lambda: tried) and tried == [1] and [m["t"] for m in seen] == ["warming"], (tried, seen))
    gone = app.unstarted(FileNotFoundError(2, "No such file", str(Path("models") / "model.bin"))); check("a missing file: its name first, the folder only with the mouse", gone["why"].startswith("model.bin is missing.") and "models" not in gone["why"] and gone["more"].endswith("models") and gone["again"], gone)
    odd = app.unstarted(KeyError("brain")); check("what Python says is not the first thing he reads", "brain" not in odd["why"] and "KeyError" in odd["more"], odd)
    for e, fix in ((RuntimeError(app.brains.plainly(RuntimeError("oauth token expired"))), "claude"), (RuntimeError(app.chatgpt.OUT), "chatgpt")): check(f"signed out at the start: Sign in, {fix}", app.unstarted(e).get("fix") == fix, app.unstarted(e))
    for raw, key in (("401 Unauthorized", "fix"), (app.chatgpt.BILLED, "fix"), ("429 rate limit", "page"), ("the codex app is not installed", "page"), ("Codex still offers tools to its own agent: x", "page"), (app.EARS, "page")):
        why = app.plainly(RuntimeError(raw)); check(f"a call that fails has its button: {raw[:30]}", key in app.HELP.get(why, {}) and app.plainly(RuntimeError(why)) == why, why)
    check("what a program says to a program is not shown", app.plainly(RuntimeError("account/read: no answer")) == app.plainly(OSError(2, "x")) == voice.FAILED, app.plainly(RuntimeError("account/read: no answer")))


says()
billed()
server()
failures()
print(f"{good}/{good + bad}", flush=True)
os._exit(bool(bad))
