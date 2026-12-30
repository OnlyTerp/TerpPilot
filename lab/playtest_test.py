"""playtest.py: "the jump feels floaty, fix it", for somebody who makes a game, a site or a program. No window, no model, no real agent: made-up projects in a folder of their own, and a stand-in that edits files.

    python lab/playtest_test.py
"""
from here import LAB, ROOT, SCRATCH          # noqa: F401
import json, os, shutil, subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import playtest, reflex
from pc import Trouble
bad, TMP = [], Path(SCRATCH) / f"playtest-{os.getpid()}"
playtest.away = lambda path, was=playtest.away: False if os.path.normcase(str(path)).startswith(os.path.normcase(str(TMP))) else was(path)      # the scratch folder lies where programs keep theirs


def check(what, good, more=""):
    print(("ok    " if good else "FAIL  ") + what + ("" if good else f"   {str(more)[:700]}"), flush=True); good or bad.append(what)


def refuses(do, *words):
    try: do()
    except Trouble as e: return all(w in str(e) for w in words) or str(e)
    return False


class Host:
    def __init__(self, yes=True):
        self.data, self.yes, self.cards, self.said, self.addons, self.went, self.order = TMP / f"data{time.monotonic_ns()}", yes, [], [], {}, [], ""
        self.data.mkdir(parents=True); self.live = True
        self.desktop = Fake(go=self.went.append, windows=lambda: [], known=lambda h: None)
    said_ = property(lambda s: " ".join(s.said))
    def approve(self, what, chosen="", who="", many=(), *, expiry=None, literal_lines=False): self.cards.append("\n".join([what, *many])); return self.yes
    def say(self, x, of=None): self.said.append(x)
    def log(self, *a, **k): pass
    push = shell = log
    def private(self): pass
    def brain(self, kind="fast", whose=None): return Fake(ask=lambda text, *a, **k: dict(final="<ok/>"))          # it finds nothing wrong with what the agent changed
    def forget(self, whose, *, finished=False): pass


def project(name, files, git=True):
    root = TMP / name
    for n, body in files.items():
        (root / n).parent.mkdir(parents=True, exist_ok=True); (root / n).write_bytes(body if isinstance(body, bytes) else body.encode())
    if git:
        for a in (["init", "-q", "-b", "main"], ["add", "-A", "-f"], ["-c", "user.name=x", "-c", "user.email=x@example.invalid", "commit", "-qm", "one"]): subprocess.run(["git", *a], cwd=root, check=True, capture_output=True)
    return str(root)


def window(title="", url="", app="python.exe", pid=0, **more): return Fake(at=dict(window_id=hash((title, url)) & 0xFFFF, pid=pid), title=title, url=url, app=app, text="", term=None, **more)


AGENT = TMP / "agent.py"
def agent(host, body, exe="codex"):
    """A stand-in for Codex without a window: it reads the request like the real one and does this in the folder."""
    AGENT.write_text("import sys, pathlib, time, os\nask = sys.stdin.read()\npathlib.Path(sys.argv[sys.argv.index('-o') + 1]).with_name('heard.txt').write_text(ask, 'utf-8')\n" + body, "utf-8")
    playtest.accounts = Fake(find=lambda n: str(AGENT) + ".cmd" if n == exe else None)
    playtest.shim = lambda path: [sys.executable, str(AGENT)]
    playtest.lent.cache_clear()
    p = playtest.Playtest(host); host.addons["playtest"] = p
    return p


def until(what, wait=20):
    end = time.time() + wait
    while time.time() < end and not what(): time.sleep(.02)
    return bool(what())


def over(p): until(lambda: p.hand.ident); p.hand.join(20); return not p.hand.is_alive()


GAME = "import time, sys\nGRAVITY = 0.2\nprint('KEY is', 'sk-' + 'live1234567890abcdefgh')\nplayer = object()\nplayer.jump()\n"
OK = "print('fine')\n"
def fix_game(name="game", body="p = pathlib.Path('main.py'); p.write_bytes(p.read_bytes().replace(b'player.jump()', b'pass')); print('Looking around.\\n\\nI made the jump work.')", files=None, yes=True, git=True):
    h = Host(yes); root = project(name, files or {"main.py": GAME, "notes.txt": b"one\r\ntwo\r\n", "old.txt": "old", ".env": "TOKEN=abcdef123456\n"}, git)
    p = agent(h, body); p.touch(playtest.Place(root)); h.order = "it crashes when I jump, fix it"
    return h, p, root


def loop():
    h, p, root = fix_game()
    told = p.serve(dict(do="loop", act="run"), None)
    check("it is gone and something else is in front: it crashes when I open the shop still means his game", (p.quick("it crashes when i open the shop", window("Music", app="Spotify.exe", pid=4)) or {}).get("act") == "fix")
    check("a crash at the start is told with the line, not as running", told.status == "failed" and all(x in told for x in ("crashed", "line 5", "fix it")), told)
    h.cards.clear(); h.said.clear()
    head = subprocess.run(["git", "status", "--porcelain=v2", "--branch"], cwd=root, capture_output=True).stdout
    p.serve(dict(do="loop", act="fix"), None); over(p)
    job = p.job; card = h.cards[0] if h.cards else ""
    check("one question for the whole round, with his words, the error, the folder and what runs after it", len(h.cards) == 1 and all(x in card for x in ("it crashes when I jump", "jump", root, "main.py", "Codex")), h.cards)
    heard = (job.own / "heard.txt").read_text("utf-8")
    check("the agent gets his words, the error with its line and the file", all(x in heard for x in ("it crashes when I jump, fix it", "AttributeError", "main.py line 5", "Files that matter: main.py")), heard)
    check("no key goes along, though the program printed one", "sk-live" not in heard + card and "abcdef123456" not in heard + card, heard)
    check("then it runs again by itself and he hears what was done", job.state == "done" and "done. I made the jump work." in h.said_ and "ran" in h.said_.split("work.")[-1], h.said)
    check("his Git is as it was but for the changed file", subprocess.run(["git", "status", "--porcelain=v2", "--branch"], cwd=root, capture_output=True).stdout.split(b"\n1 ")[0].strip() == head.strip() and not subprocess.run(["git", "stash", "list"], cwd=root, capture_output=True).stdout)
    h.said.clear(); p.serve(dict(do="loop", act="back"), None)
    check("worse, go back: every file is as before", (Path(root) / "main.py").read_text() == GAME and "as before the fix" in h.said_, h.said)
    check("a second time there is nothing to go back from", refuses(lambda: p.serve(dict(do="loop", act="back"), None), "no fix") is True)
    p.close()


def going_back():
    body = "pathlib.Path('main.py').write_text('print(1)'); pathlib.Path('new.py').write_text('x'); os.remove('old.txt'); pathlib.Path('notes.txt').write_bytes(b'agent'); print('Done.')"
    project("around", {".gitignore": "*"})
    for git in (True, False, "ignored"):                    # ignored: it lies in a folder that the Git around it leaves out
        h, p, root = fix_game("around/back" if git == "ignored" else f"back{git}", body, git=git is True); r = Path(root)
        p.serve(dict(do="loop", act="fix"), None); over(p)
        check(f"git={git}: it knows what the agent changed", p.job.before.how == {"main.py": "changed", "new.py": "new", "old.txt": "gone", "notes.txt": "changed"}, p.job.before.how)
        (r / "notes.txt").write_bytes(b"his own since")
        h.said.clear(); p.serve(dict(do="loop", act="back"), None)
        check(f"git={git}: changed, new and deleted ones go back", (r / "main.py").read_text() == GAME and not (r / "new.py").exists() and (r / "old.txt").read_text() == "old")
        check(f"git={git}: what he wrote since stays, and he hears it", (r / "notes.txt").read_bytes() == b"his own since" and "notes.txt" in h.said_, h.said)
        p.job.before.swap(False)
        check(f"git={git}: and forward again", (r / "main.py").read_text() == "print(1)" and (r / "new.py").read_text() == "x" and not (r / "old.txt").exists())
        check(f"git={git}: a file with secrets is not copied", not any(f.read_bytes().startswith(b"TOKEN=") for f in (p.job.own / "was").iterdir()))
        p.close()


def no_means_no():
    h, p, root = fix_game("no", yes=False)
    got = refuses(lambda: p.serve(dict(do="loop", act="fix"), None))
    check("after a no nothing is sent, started or kept", got is not False and p.job is None and not list((h.data / "playtest").glob("job-*")) and (Path(root) / "main.py").read_text() == GAME, got)
    got = refuses(lambda: p.serve(dict(do="loop", act="run"), None))
    check("and nothing runs", got is not False and p.now is None, got)


def goes_wrong():
    h, p, root = fix_game("worse", "p = pathlib.Path('main.py'); p.write_text('def (:\\n'); print('Rewrote it.')")
    p.serve(dict(do="loop", act="fix"), None); over(p)
    check("a fix that does not even start is not called running", "does not start" in h.said_ and "go back" in h.said_, h.said)
    p.close()
    h, p, root = fix_game("empty", "print('I could not find a jump.')")
    p.serve(dict(do="loop", act="fix"), None); over(p)
    check("an agent that changed nothing is told so", "changed nothing" in h.said_ and "could not find" in h.said_, h.said)
    check("and going on without it has a question of its own", len(h.cards) >= 2 and "Go on myself" in h.cards[1], h.cards)
    p.close()
    h, p, root = fix_game("out", "print('Not logged in. Please run codex login', file=sys.stderr); sys.exit(1)")
    p.serve(dict(do="loop", act="fix"), None); over(p)
    check("signed out: what he has to do, and who else could", "not signed in" in h.said_ and "codex login" in h.said_, h.said)
    playtest.accounts = Fake(find=lambda n: str(AGENT) + ".cmd" if n in ("codex", "aider") else None); h.order = "try again"
    playtest.HEADLESS["aider"], was = ("Aider", "aider", lambda x: ["-o", str(x.own / "last.txt")], None), playtest.HEADLESS["aider"]
    p.serve(dict(do="loop", act="fix"), None); over(p); playtest.HEADLESS["aider"] = was
    check("try again: the same words, for another one that is there", p.job.who == "aider" and p.job.words == "it crashes when I jump, fix it", (p.job.who, p.job.words))
    p.close()
    h, p, root = fix_game("slow", "pathlib.Path('main.py').write_text('half'); time.sleep(60)")
    p.serve(dict(do="loop", act="fix"), None); until(lambda: p.job.run and (Path(root) / "main.py").read_text() == "half")
    playtest.QUIET, was = .3, playtest.QUIET
    check("an agent that says nothing for long is mentioned once", until(lambda: "Nothing has come from Codex" in h.said_, 5), h.said); playtest.QUIET = was
    pid = p.job.run.pid; h.said.clear(); p.serve(dict(do="loop", act="cancel"), None)
    import psutil
    check("stop the agent ends it, and says what it had changed", until(lambda: not psutil.pid_exists(pid), 5) and "main.py" in h.said_ and "go back" in h.said_, h.said)
    p.serve(dict(do="loop", act="back"), None)
    check("and that goes back as well", (Path(root) / "main.py").read_text() == GAME)
    p.close()
    h, p, root = fix_game("none"); playtest.accounts = Fake(find=lambda n: None)
    check("no agent on this PC: a sentence, no question", refuses(lambda: p.serve(dict(do="loop", act="fix"), None), "no coding agent") is True and not h.cards)


def once_more():
    """"Still crashes" goes back to the same agent with what was tried, and what he adds meanwhile waits for its turn. He agreed to that agent in that folder already."""
    h, p, root = fix_game("more", "n = len(ask); time.sleep(1); pathlib.Path('main.py').write_text(pathlib.Path('main.py').read_text() + '# touched\\n'); print('Moved the call to the end.')")
    p.serve(dict(do="loop", act="fix"), None); over(p); h.order = "it still crashes"
    p.serve(dict(do="loop", act="fix"), None); first = p.job
    heard = first.ask.read_text("utf-8")
    check("still crashes: the agent hears what was tried, and the error of now", all(x in heard for x in ("Before this he asked: it crashes when I jump, fix it", "Moved the call to the end.", "Files changed then: main.py", "main.py line 5")), heard)
    h.order = "tell it to also add a pause key"; h.said.clear(); p.serve(dict(do="loop", act="fix"), None)
    p.serve(dict(do="loop", act="run"), None)
    check("run it, while the agent has half of the files open: when it is done", "as soon as it is done" in h.said[-1], h.said)
    check("one more meanwhile waits", p.job is first and p.waits and "gets that next" in h.said_, h.said)
    until(lambda: p.job is not first); over(p)
    check("then it is done as well, and the game is run once, at the end", p.job.words == h.order and p.job.state == "done" and "The next one is under way." in h.said_ and len(list((h.data / "playtest").glob("run-*.log"))) == 2, (h.said, h.cards))
    check("one card for the project, not one for each round", len(h.cards) == 1, h.cards)
    p.close()


def his_own_order():
    """After the first yes "fix it" is enough, for that agent in that folder. Everything else is asked about, and a no holds it."""
    h, p, root = fix_game("order"); h.order = "fix it"
    p.serve(dict(do="loop", act="fix"), None); over(p)
    check("the first time there is a card, with the folder", len(h.cards) == 1 and root in h.cards[0], h.cards)
    p.serve(dict(do="loop", act="fix"), None); over(p); check("the next fix it starts at once", sum(c.startswith("Let Codex") for c in h.cards) == 1 and len(p.jobs) == 2 and "Codex is on it" in h.said_, (h.cards, h.said))
    p.serve(dict(do="loop", act="back"), None); h.yes = False
    def held(what, step=None):
        cards, jobs = len(h.cards), len(p.jobs); got = refuses(lambda: p.serve(step or dict(do="loop", act="fix"), None), "nothing was sent")
        check(f"asked, and held by a no: {what}", got is True and len(h.cards) == cards + 1 and len(p.jobs) == jobs, (got, h.cards[cards:]))
    for order in ("the jump feels floaty", "why does it crash", "read me what it says about fix the build", "don't fix it yet", "fix it and push it", "fix it and delete the old levels"): h.order = order; held(order)
    h.order = "go on"; held("what a planner made of it", dict(do="loop", act="fix", text="fix it and delete the old levels"))
    h.order = "fix it"; h.terppilot = Fake(guest="another program", window=None); held("another program asks"); h.terppilot = Fake(guest=None, window=None, check=lambda: None, said_more=lambda: False)
    playtest.accounts = Fake(find=lambda n: str(AGENT) + ".cmd" if n in ("codex", "claude") else None); h.order = "have claude fix it"; held("another agent")
    h.order = "fix it"; p.notes = {}; p.asked.clear(); held("a command that he has not seen")
    p.touch(playtest.Place(project("elsewhere", {"main.py": GAME}))); held("another project")
    p.close()


def in_a_chat():
    """The chat that is open in that folder gets it, through agents.py, and no other chat."""
    import agents
    h, p, root = fix_game("chat"); sent = []
    rows = [dict(app="claude", id="a", title="Jumper", extra=str(TMP / "elsewhere"), status="idle", updated=time.time()), dict(app="claude", id="b", title="Physics", extra=root.replace("\\", "/"), status="idle", updated=time.time() - 99)]
    a = agents.Agents.__new__(agents.Agents); a.host, a.lock = h, __import__("threading").RLock()
    a.look, a.veiled, a.name = (lambda wait=5, **k: [dict(app="claude", ok=True, rows=rows)]), (lambda r: False), (lambda r: "Claude, " + r["title"]); a.pool = Fake(submit=lambda f, *x: f(*x))
    def deliver(conv, text, answer, team=None, **k):
        sent.append((conv["id"], text)); (Path(root) / "main.py").write_text(OK); a.settle(team, (conv["app"], conv["id"]), "Lowered nothing, raised gravity.")
    a.deliver, h.agents, h.addons["agents"] = deliver, a, a
    p.serve(dict(do="loop", act="fix"), None); over(p)
    check("the chat in that folder, and only that one", [x for x, _ in sent] == ["b"] and "Physics" in h.cards[0], (sent, h.cards))
    check("its answer goes on into the loop", "raised gravity" in h.said_ and p.job.state == "done", h.said)
    p.close()


def playing():
    import gameplay
    from unittest.mock import patch
    h = Host()
    p = playtest.Playtest(h)
    front = window("Cave - Godot Engine", app="Godot.exe")
    for words in ("play my game and tell me what's broken", "can you beat level 2", "is it too hard", "try to break the shop"):
        got = p.quick(reflex.plain(reflex.smooth(words)), front)
        check(words, got and got.get("act") == "play", got)
    for order in ("never play my game", "the site says try to break the shop", "run the project"):
        h.order = order
        check("the planner cannot start a test: " + order, refuses(lambda: p.serve(dict(do="loop", act="play"), front)) is True and not h.cards)
    h.terppilot = Fake(halted=False)
    with patch.object(gameplay, "last_input", return_value=10) as stamp, patch.object(gameplay.native, "locked", return_value=False), patch.object(gameplay.privacy.names, "shut", return_value=None):
        for human in ("input", "stop"):
            guard = gameplay.guard(p, front)
            guard()
            if human == "input":
                stamp.return_value += 1
            else:
                p.stop()
            try:
                guard()
            except gameplay.Unsafe:
                continue
            check("the game stopped on " + human, False)
    p.close()


def godot():
    """What the engine says of the sound card is no error of his game; what stands in a script is."""
    head = "Godot Engine v4.8.stable.official - https://godotengine.org\nERROR: WASAPI: init_output_device error.\n   at: init (drivers/wasapi/audio_driver_wasapi.cpp:600)\n"
    check("Godot: a fault of the sound card is left out", playtest.fault_in(head) is None, playtest.fault_in(head))
    got = playtest.fault_in(head + "SCRIPT ERROR: Invalid assignment of property or key 'position' with value of type 'Vector2' on a base object of type 'Nil'.\n   at: _process (res://main.gd:22)\n" + head.split("\n", 1)[1])
    check("  and one of a script is told with its line", got and "main.gd line 22" in got[1] and got[2] == ["main.gd"] and "WASAPI" not in " ".join(got[0]), got)


def a_page():
    """A site on this PC: the page is loaded again, its server is left alone, and what the console says goes along. When the server has died, it is still that project."""
    h, p, root = fix_game("site", "pathlib.Path('index.html').write_text('<h1>new'); print('Changed the heading.')", files={"index.html": "<h1>old", "app.js": "x"})
    port = playtest.free_port(); srv = playtest.Running([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], root, TMP / "srv.log"); until(lambda: playtest.listens(port)); url, did = f"http://127.0.0.1:{port}/", []
    page = window("Shop - Google Chrome", url, "chrome.exe", tabs=[1], doc=None); page.read = lambda: page; page.travel = did.append; page.at["window_id"] = 77
    h.desktop.known = lambda hwnd: page if hwnd == 77 else None; h.order = "the heading is wrong, fix it"
    was, playtest.looks = playtest.looks, lambda url, folder: (None, ["Uncaught TypeError: x is null (/app.js line 3)"] if not did else [])
    p.serve(dict(do="loop", act="fix"), page); over(p)
    heard = (p.job.own / "heard.txt").read_text("utf-8")
    check("a page: the project behind localhost, its address and its console", p.job.root == root and "x is null" in heard and url in heard, heard)
    check("the page is loaded again, and no second server is started", did == ["reload"] and p.now is None and playtest.listens(port) and "Changed the heading." in h.said_ and "loaded site again" in h.said_, (did, h.said))
    late, was_at, playtest.address = window("Shop - Google Chrome", "", "chrome.exe"), playtest.address, lambda hwnd: url
    late.hasty = True; first = p.quick("the heading is wrong fix it", late); late.hasty = False; second = p.quick("the heading is wrong fix it", late); late.hasty = True
    check("a page that was not read yet is looked up, but never while his ears wait", first is None and (second or {}).get("act") == "fix" and (p.quick("the heading is wrong fix it", late) or {}).get("act") == "fix", (first, second))
    playtest.address = was_at; srv.stop(0); until(lambda: not playtest.listens(port)); p.seen.clear()
    check("its server has died: still his site", (p.quick("this page keeps crashing, fix it", page) or {}).get("act") == "fix")
    playtest.looks = was; p.close()


CASES = [(front, said, want) for front, rows in json.loads((Path(LAB) / "playtest_says.json").read_text("utf-8")).items() for said, want in rows]
def what_he_says():
    h, p, root = fix_game("jumper", files={"main.py": "import time\ntime.sleep(300)\n", "web/index.html": "<h1>x"})
    run = playtest.Running([sys.executable, "main.py"], root, TMP / "run.log")
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(); port = s.getsockname()[1]; was = playtest.of_program
    playtest.of_program = lambda pid: (root, ["node"]) if pid == os.getpid() else was(pid)
    front = dict(game=window("Jumper", pid=run.pid), web=window("Corner shop - Google Chrome", f"http://localhost:{port}/", "chrome.exe"), code=window(f"main.py - {root} - Visual Studio Code", app="Code.exe"), mail=window("New message - Gmail", "https://mail.google.com/", "chrome.exe"),
                 music=window("Spotify", app="Spotify.exe", pid=4), term=window("Windows PowerShell", app="WindowsTerminal.exe"))
    code = window(front["code"].title, "vscode-file://vscode-app/out/workbench.html", "Code.exe")
    check("a loaded VS Code window still names its project, not a web preview",
          (place := p.front(code)) and place.kind == "code" and place.folder == p.front(front["code"]).folder, place and (place.kind, place.folder, str(root)))
    front["term"].term = Fake(lines=[f"PS {root}> "], at=0, before=f"PS {root}> ")
    p.job = Fake(state="done", ended=time.time(), called="Codex", words="x", place=Fake(name="jumper"), before=Fake(left={"main.py": "x"}, undone=False), run=None); p.jobs = [p.job]
    slow = 0
    for where, said, want in CASES:
        p.last = time.time(); began = time.perf_counter(); got = (p.quick(reflex.plain(reflex.smooth(said.lower())), front[where]) or {}).get("act", ""); slow = max(slow, time.perf_counter() - began)
        if want != "model": check(f"{where}: {said}", got == want, f"wanted {want or 'nothing'}, got {got or 'nothing'}")
    print(f"      the slowest answer took {1000 * slow:.0f} ms")
    p.jobs, p.job, p.at = [], None, None
    for said in ("still crashes", "nah that's worse, go back", "run it again", "is he done yet", "the jump feels floaty, fix it"): check(f"no project anywhere: {said}", p.quick(said, front["mail"]) is None)
    p.close(); run.stop(0); s.close(); playtest.of_program = was


try:
    only = sys.argv[1:]
    for part in (x for x in (what_he_says, loop, going_back, no_means_no, goes_wrong, once_more, his_own_order, in_a_chat, godot, a_page, playing) if not only or x.__name__ in only): part()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print(f"{len(bad)} failed" if bad else "all good"); sys.exit(bool(bad))
