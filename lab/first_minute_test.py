"""Somebody who has just installed it: what works before a sign-in, a key or any choice, and what one click in the setup decides. No model, no window, no sound, no internet.
    python lab/first_minute_test.py [part ...]        parts: nothing setup key gets signing starts connect bar tips"""
import json, os, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.mkdtemp(prefix="first-minute-")) / "setup.toml")
import offline_test as off
from offline_test import accounts, app, ask, cards, check, parts, quick, seen, soak, until
import configure, doctor, offline, welcome


def nothing():
    """[brain] use = "none": he has not connected anything."""
    s = parts.read(said=dict(brain=dict(use="none"), voice=dict(use="local")))
    check("nothing to think with is a setup like any other", s["brain"]["use"] == s["thinker"]["use"] == "none" and not s["brain"]["sees"])
    check("nobody is waited for and nobody is asked", parts.reaches(s) == [] and accounts.used(s) == [])
    check("the settings say it in plain words, and that nothing goes out", parts.told(s)["brain"] == "nothing yet, short commands only" and "leaves this PC" in parts.leaves(s) and parts.stays(dict(s, addons=dict(use=["none"]))), (parts.told(s)["brain"], parts.leaves(s)))
    for table in ("thinker", "spare", "helper"):
        try: parts.read(said={"brain": dict(use="claude"), table: dict(use="none")}); wrong = ""
        except parts.Wrong as e: wrong = str(e)
        check(f"only planning can be left open, not [{table}]", "not none" in wrong, wrong)
    doctor.rows.clear(); doctor.SHORT, doctor.ARGS = True, Fake(ask=True, patience=5); doctor.mind("brain", s["brain"], True)
    check("the health check says it and calls nothing broken", doctor.rows and all(r["ok"] or not r["needed"] for r in doctor.rows), doctor.rows)


def one(found, **more):
    """The picker without its window. What a page would show is written down."""
    w = object.__new__(welcome.Welcome); w.found, w.checks, w.instead, w.busy, w.page_number, w.answer, w.asked = found, {}, (), False, 0, None, []
    w.root = Fake(destroy=lambda: w.asked.append("closed"), after=lambda ms, do: (time.sleep(.01), do()))
    w.page = lambda step, title, hint: w.asked.append(title); w.paste = lambda note="", *a, **k: w.asked.append(note); w.refused = lambda why: w.asked.append(why); w.one_model = lambda: w.asked.append("which model")
    vars(w).update(more); return w


def saved(choice):
    """Through the real setup, into the real file."""
    for f in (parts.FILE, configure.settings_file(), parts.FILE.with_name("agreed")): f.unlink(missing_ok=True)
    was = configure.look; configure.look = lambda *a, **k: {}
    try:
        with patch.object(welcome, "choose", return_value=choice), patch.object(sys, "argv", ["configure.py", "--welcome"]), patch.object(sys.stdin, "isatty", return_value=True), patch("builtins.input", side_effect=AssertionError("it asked something more")):
            configure.main()
    finally: configure.look = was
    agreed = parts.FILE.with_name("agreed"); return parts.read(), agreed.read_text("utf-8") if agreed.exists() else ""


def setup():
    with patch.dict(os.environ), patch.object(welcome, "override", return_value=""):
        for k in [k for k in os.environ if k.endswith("_API_KEY")]: del os.environ[k]
        for plan, want, gets in (("none", ("none", "local"), ""), ("chatgpt", ("chatgpt", "chatgpt"), "chatgpt"), ("claude", ("claude", "local"), "claude"), ("both", ("claude", "chatgpt"), "claude chatgpt")):
            w = one(dict(claude="missing", chatgpt="missing")); w.quick(plan); s, agreed = saved(w.answer)
            check(f"one click and nothing more is asked: {plan}", w.asked == ["closed"] and (s["brain"]["use"], s["voice"]["use"]) == want, (w.asked, s["brain"], s["voice"]))
            check("  the program behind it is what he agreed to on that button, and only that", agreed == gets, agreed)
            check("  the microphone stays shut between calls", json.loads(configure.settings_file().read_text("utf-8"))["wake"] is False)
        w = one(dict(claude="unfit")); w.quick("claude"); check("a program that cannot run here is no answer", w.answer is None and "processor" in w.asked[0], w.asked)
        for found, want in ((dict(), ""), (dict(claude="missing", chatgpt="out"), ""), (dict(claude="key", chatgpt="in"), "chatgpt"), (dict(claude="in"), "claude"), (dict(claude="in", chatgpt="in"), "both")):
            check(f"only a plan that somebody is signed in to is put first: {found}", welcome.found_plan(found) == want)
    with patch.object(welcome, "override", return_value="Claude has a custom destination."):
        w = one(dict(claude="in")); w.quick("claude"); check("Claude sent somewhere else by Windows is not chosen with one click", w.answer is None and welcome.found_plan(dict(claude="in")) == "", w.asked)


def key():
    made = "sk-pr" + "oj-" + "a1B2c3D4" * 5; registry, asked, says = {}, [], [(["gpt-6.2-sol", "other"], "")]
    for text, who in ((made, "OPENAI"), ("sk-ant-api03-xyz", "ANTHROPIC"), ("sk-or-v1-0", "OPENROUTER"), ("xai-1", "XAI"), ("gsk_1", "GROQ"), ("AIzaSy", "GEMINI"), ("sk" + "-0123456789abcdef", ""), ("", "")): check(f"whose key begins with {text[:7]!r}", welcome.belongs(text) == who, welcome.belongs(text))
    check("a line that was copied whole", welcome.pasted(f'OPENAI_API_KEY="{made}"\n') == welcome.pasted(f"Bearer {made}") == made)
    def tried(m, *, token=None): asked.append((configure.asked_at(m), token)); return says[0]
    with patch.dict(os.environ), patch.object(parts, "looked_up", side_effect=lambda n="": registry.get(n, "")), patch.object(parts, "keep_key", side_effect=lambda n, v: (registry.__setitem__(n, v), os.environ.__setitem__(n, v))) as keep, patch.object(configure, "tried", tried), patch.object(welcome, "override", return_value=""):
        for k in [k for k in os.environ if k.endswith(("_API_KEY", "_BASE_URL"))]: del os.environ[k]
        w = one({}); w.given("", "sk" + "-0123456789abcdef"); check("a key that could be anybody's is sent to nobody", not asked and "Choose which service" in w.asked[0], (asked, w.asked))
        says[0] = (None, "key"); w = one({}); w.given("OPENAI", made); check("a key that is refused is not kept, and he hears whose it is not", not keep.called and "OpenAI does not accept" in w.asked[-1] and w.answer is None, w.asked)
        says[0] = (None, "silent"); w = one({}); w.given("OPENAI", made); check("nobody answers: that is no fault of the key", "internet" in w.asked[-1] and not keep.called, w.asked)
        says[0] = (["gpt-6.2-sol", "other"], ""); w = one({}); w.given("OPENAI", made); check("one that works goes into Windows, and a tested model needs no choice", registry == {"OPENAI_API_KEY": made} and w.answer and w.answer[0] == "OPENAI" and w.answer[1] == "gpt-6.2-sol", w.answer and w.answer[:4])
        check("  it went to its own service and nowhere else", {a for a, _ in asked} == {"https://api.openai.com/v1"}, asked)
        s, _ = saved(w.answer); text = parts.FILE.read_text("utf-8"); check("  the file has the variable's name and never the key", s["brain"]["key"] == "OPENAI_API_KEY" and made not in text and made not in configure.settings_file().read_text("utf-8"), text)
        keep.reset_mock(); other = made + "9"; w = one({}); w.given("OPENAI", other); check("another key stands there already: it is not overwritten without a word", not keep.called and "another key" in w.asked[-1], w.asked)
        w.given("OPENAI", other); check("  once more does it", registry["OPENAI_API_KEY"] == other)
        says[0] = (["x-1", "x-2"], ""); w = one({}); w.given("GROQ", "gsk_1"); check("nobody has measured one of its models: he chooses, and nothing is guessed", w.asked[-1] == "which model" and w.answer is None, w.asked)


def gets():
    """Codex on a new PC: no npm, and Enter alone is no yes."""
    ran, said = [], ["", "n"]
    with patch.object(accounts, "program", return_value=None), patch.object(accounts.shutil, "which", side_effect=lambda n: r"C:\ps\powershell.exe" if n == "powershell" else None), patch.object(accounts.subprocess, "run", side_effect=lambda *a, **k: ran.append(a[0])), \
            patch.object(accounts.urllib.request, "urlopen", side_effect=lambda *a, **k: __import__("io").BytesIO(b"# theirs")) as web, patch("builtins.input", side_effect=lambda q="": (seen.append(q), said.pop(0))[1]):
        head, sub, click = accounts.words("chatgpt", "missing"); check("without npm the bar can still get Codex", click and "Sign in gets it" in sub, (head, sub, click))
        seen.clear(); accounts.get("chatgpt"); check("Enter alone and a no get nothing", not ran and not web.called and accounts.OFFICIAL["chatgpt"] in seen[0], (ran, seen))
        said[:] = ["y", ""]; accounts.get("chatgpt"); file = parts.FILE.parent / "installers/chatgpt.ps1"
        check("a yes runs the maker's own installer, from a file he can read", len(ran) == 1 and str(file) in ran[0] and file.read_bytes() == b"# theirs" and web.call_args[0][0].full_url == accounts.OFFICIAL["chatgpt"], ran)


def signing():
    """The page to sign in on comes out from behind his other windows, and nothing else does."""
    import native, psutil
    rows, lifted, names = [(1, 10, "Welcome back - OpenAI - Edge"), (2, 10, "Shop - Edge")], [], {10: "msedge.exe", 11: "notepad.exe"}
    with patch.object(native, "titles", side_effect=lambda: list(rows)), patch.object(native, "uncover", side_effect=lambda h: lifted.append(h) or True), patch.object(psutil, "Process", side_effect=lambda pid: Fake(name=lambda: names[pid])):
        look = accounts.forward("chatgpt"); check("a page that was open before and no new one: nothing is moved", not look() and not lifted, lifted)
        rows.extend([(3, 11, "OpenAI notes - Notepad"), (4, 10, "News - Edge"), (5, 10, "Willkommen - OpenAI - Edge")]); check("the new page of that service in a browser comes forward, not a note with its name", look() and lifted == [5], lifted)
        rows.append((6, 10, "OpenAI again - Edge")); check("  once: what he does then is his", not look() and lifted == [5], lifted)
        look = accounts.forward("claude", -1); rows.append((7, 10, "Sign in - Claude - Edge")); check("  nor long after his click", not look() and lifted == [5], lifted)
    with patch.object(accounts, "program", side_effect=lambda who: who + ".exe"), patch.object(accounts.subprocess, "Popen") as ran:
        accounts.start("chatgpt"); accounts.start("claude"); (_, a), (_, b) = ran.call_args_list
        check("Codex only shows an address: its window waits in the taskbar. Claude Code may want a code: that one stays open", a["startupinfo"].wShowWindow == 7 and b["startupinfo"] is None, (a, b))


def fresh(**k):
    sv = off.server(**k); return sv, sv.session, [m["t"] for m in seen]


def starts():
    """Not signed in, no key, nothing chosen: it is up, and says what is missing only once it is needed."""
    was, how = accounts.state, ["out"]; accounts.state = lambda who, **k: how[0]
    try:
        for what in ("out", "missing"):
            how[0] = what; sv, s, kinds = fresh(); check(f"the sign-in is {what}: it starts all the same", s and s.limited and "ready" in kinds and "broken" not in kinds, kinds)
            check("  a short command works", quick(s)[0] == "done"); r = ask(s, "write a poem"); check("  what needs the model: the truth", r[0] == "error" and "Claude" in r[1] and "Short commands work without it" in r[1], r)
            card = cards()[-1]; check("  the bar has the button, and knows that it is he who has to do something", card["fix"] == "claude" and card["owed"], card)
            if what == "out": how[0] = "in"; s.limited.nudge.set(); check("  signed in: it joins by itself", until(lambda: not s.limited, 12) is True and ask(s)[1] == "Fine."); until(lambda: s.thinker, 10)
            s.close()
        os.environ.pop("FIRST_MINUTE_KEY", None); sv, s, kinds = fresh(brain=dict(use="api", maker="openai", key="FIRST_MINUTE_KEY", model="m", address="http://127.0.0.1:9/v1")); check("no key yet: it starts all the same, and the button is there", s and s.limited and cards()[-1]["fix"] == "key" and quick(s)[0] == "done", cards()); s.close()
        os.environ["TERPPILOT_TRYING"] = "1"; how[0] = "out"; off.setup(); sv = app.Server(port=soak.free(), logs=off.OUT / "data/calls"); push = sv.push; sv.push = lambda **m: (seen.append(m), push(**m)); t = threading.Timer(4, sv.closed.set); t.start(); sv.ahead(); sv.prepare(); t.join()
        check("a new version that is only being tried still waits for the sign-in, as before", not sv.session and any(m["t"] == "broken" and m["fix"] == "claude" for m in seen), seen[-3:])
    finally: accounts.state = was; os.environ.pop("TERPPILOT_TRYING", None)


def connect():
    """He began with nothing and signs in later: the click on "Sign in" was his choice."""
    sv, s, kinds = fresh(brain=dict(use="none"), thinker=dict(use="none")); check("nothing is connected: it starts, and asks no model", s and s.limited and "broken" not in kinds and quick(s)[0] == "done", kinds)
    r = ask(s, "write a poem"); check("what needs one says what to do, not that something is broken", r[0] == "error" and "Click Connect" in r[1] and "ChatGPT or Claude" in r[1], r); check("  and the button for it", cards()[-1]["fix"] == "connect" and cards()[-1]["owed"], cards())
    looked = []; real = offline.line.reaches; offline.line.reaches = lambda *a, **k: looked.append(a) or real(*a, **k)
    try: s.limited.nudge.set(); time.sleep(1); check("nobody is looked for in vain", not looked, looked)
    finally: offline.line.reaches = real
    asked = []; sv.choices.asked = asked.append; sv.signed("chatgpt"); check("he signs in to ChatGPT: that is tried and taken", asked == [dict(do="use", what="brain", id="chatgpt")], asked)
    parts.NOW = off.copy.deepcopy(parts.NOW); parts.NOW["brain"], parts.NOW["thinker"] = dict(parts.read("none")["brain"]), dict(parts.read("none")["thinker"]); asked.clear(); sv.signed("claude"); check("with a plan chosen already a sign-in changes no choice", asked == [], asked)
    check("  and the planner joins", until(lambda: not s.limited, 12) is True and ask(s)[1] == "Fine."); until(lambda: s.thinker, 10); s.close()


def tips():
    import hello
    host = lambda limited: Fake(s=Fake(limited=limited), live=False, data=Path(tempfile.mkdtemp()), addons=dict.fromkeys(("draw", "workers", "system", "guide", "agents", "habits")), push=lambda **m: None, log=lambda *a, **k: None, desktop=Fake(current=lambda: None, front=None))
    for level, limited, want in ((0, None, "open Notepad"), (0, 1, "open Notepad"), (1, None, "make me a small game"), (1, 1, "make me a small game")):
        h = host(limited); H = hello.Hello(h); H.begin(lambda: level, None); H.closed.set(); H.engine = False; check(f"to try first, step {level + 1}: {want}", H.tip(None) == want, H.tip(None))
    H.engine = True; check("with Godot on this PC it is a game for that", H.tip(None) == "make me a small Godot game", H.tip(None)); H.noted("Make me a small Godot game.", dict(status="fail")); check("  one that did not work is offered again", H.tip(None) == "make me a small Godot game")
    H.noted("Make me a small Godot game.", dict(status="done")); H.level = lambda: 2; check("  done once, practice is next, and the game is not offered again", H.tip(None) == "let me practise" and "game" in H.told_, H.tip(None))
    h = host(1); h.live, h.s.active, h.s.ears = True, "Open notes.", Fake(level=.02); H = hello.Hello(h); H.level = lambda: 0; needs = dict(status="error", say="That needs something that thinks for me. Click Connect.")
    quiet = H.helped(needs)["say"]; check("a quiet microphone and half a word: he hears what was understood and what helps, not that he needs an account", "I heard \u201cOpen notes\u201d" in quiet and "closer to the microphone" in quiet and "Connect" not in quiet, quiet)
    h.s.ears.level = .1; loud = H.helped(needs)["say"]; check("  understood well: what was heard, and the usual answer whole behind it", loud.startswith("I heard \u201cOpen notes\u201d.") and loud.endswith(needs["say"]), loud)
    h.live = False; check("  typed: nothing was heard", "I heard" not in H.helped(needs)["say"]); h.live = True; h.s.limited = None; check("  with a model that is not said", "I heard" not in H.helped(needs)["say"])
    h.s.limited = 1; h.s.active = "write me a long poem about the sea and send it"; check("  a real longer request is one", "I heard" not in H.helped(needs)["say"])
    H = hello.Hello(host(1)); some = H.three(None) + H.anywhere() + H.ideas(None); check("without a model nothing is suggested that needs one", all(hello.short(x) or x == hello.BROWSER for x in some), some)


if __name__ == "__main__":
    want = sys.argv[1:] or ["nothing", "setup", "key", "gets", "signing", "tips", "starts", "connect"]; left = []
    for name in want:
        print("==", name, flush=True)
        try: globals()[name]()
        except Exception as e: __import__("traceback").print_exc(); check(f"{name} ran to its end", False, repr(e))
    print(f"{len(soak.failed)} failed" if soak.failed else "all good", *soak.failed, sep="\n  "); os._exit(bool(soak.failed))
