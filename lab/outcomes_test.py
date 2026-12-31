"""His no stops what was to be done with that step, and nothing is sent, pushed or deleted on top of a step that did not work or that nobody could see the end of.
An ordinary step of any part, old ones without a word included, never holds up what comes after it. No real windows or accounts; Git is real, with a server that is a folder."""
from here import ROOT, SCRATCH
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
TOP = Path(ROOT).parent
sys.path[:0] = [ROOT, str(TOP / "kit")]
if sys.platform != "win32":
    import native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
import extras, host, outcome
from injection_test import Page, Rig
import mandate
mandate.TABLE |= dict.fromkeys(("board", "practise", "inner", "outer", "halves", "beside", "sam", "alex", "one", "two"), {"*": mandate.LOOK})          # made-up steps: the gate for what a brain writes is another test

bad = []


def check(what, ok, got=""):
    print("PASS" if ok else "FAIL", what, "" if ok else got)
    ok or bad.append(what)


def told(said, *steps, on=None, answers=None, **parts):
    """One request, with the steps that the brain wrote for it in one reply. parts: what each stand-in does; a function gets the step. Gives how it ended and what ran."""
    ran, yes = [], iter(answers or ())
    ask = host.Host.approve.__get__(Fake(s=Fake(approve=lambda *a, **k: next(yes, False))))

    def part(do, act):
        def serve(step, window):
            ran.append(" ".join(filter(None, (do, step.get("act")))))
            got = act(step, ask) if callable(act) else act
            if isinstance(got, Exception):
                raise got
            return got
        return Fake(DO={do}, serve=serve, outcome="", unproven="")
    made = {do: part(do, act) for do, act in parts.items()}
    rig = Rig(on or Page(), list(steps), said, parts=made)
    return rig.reply, ran, rig


SEND = dict(do="mail", act="send", to="Sam", text="hi")


def no_ends_it():
    for how, act in (("a sentence", lambda s, ask: "Exported." if ask("Export the scene") else "Left as it was."), ("no word", lambda s, ask: ask("Export the scene") and "Exported." or None),
                     ("an error", lambda s, ask: ask("Export the scene") or RuntimeError("it was not exported"))):
        reply, ran, _ = told("export the scene and mail it to Sam", dict(do="engine", act="export"), SEND, dict(do="done", say="Exported and sent."), engine=act, mail="Sent.")
        check(f"no, told with {how}: the mail stays", ran == ["engine export"] and reply["status"] == "declined" and "sent" not in reply["say"].lower() and reply["say"] and not reply["steps"], (ran, reply))
    act = lambda s, ask: "Exported." if ask("Use the old folder") or ask("Make a new folder") else "Left as it was."
    reply, ran, _ = told("export the scene and mail it to Sam", dict(do="engine", act="export"), SEND, dict(do="done", say="Sent."), engine=act, mail="Sent.", answers=[False, True])
    check("a no to one way and a yes to the other is a yes", ran == ["engine export", "mail send"] and reply["status"] == "done", (ran, reply))


def failed_holds_it():
    broken = lambda s, ask: RuntimeError("the disk is full")
    for said, step, gone, left in (("export the scene and mail it to Sam", dict(do="engine", act="export"), SEND, "send anything"),
                                   ("commit this and push it", dict(do="git", act="commit"), dict(do="hub", act="merge"), "merge anything"),
                                   ("fill in the total and delete the old sheet", dict(do="cells", total="B"), dict(do="sys", act="file", how="delete", n=1), "delete anything")):
        turns = [[step, gone], [gone, dict(do="done", say="All done.")], [dict(do="done", say="All done.")]]
        reply, ran = turned(said, turns, {step["do"]: broken, gone["do"]: "Done."})
        check(f"{said!r}: the first did not work, so the second is left, and he hears both", len(ran) == 1 and reply["status"] == "fail" and "disk is full" in reply["say"].lower() and f"did not {left}" in reply["say"], (ran, reply))
    for label in ("Refund customer", "Issue refund", "Transfer funds", "Withdraw", "Betrag erstatten"):
        page = Page(dict(label=label))
        rig = Rig(page, [], "export the scene and press the button", brain=scripted([[dict(do="engine", act="export"), dict(do="click", id=1)], [dict(do="click", id=1)], [dict(do="done", say="ok")]]), parts=dict(engine=Fake(DO={"engine"}, serve=lambda s, w: (_ for _ in ()).throw(RuntimeError("the disk is full")), outcome="", unproven="")))
        check(f"{label!r} is not even offered on top of a step that failed", not rig.asked and not page.did and "did not pay" in str(rig.reply["say"]), (rig.asked, page.did, rig.reply))
    # The same once more, or another way, and it worked.
    tries = iter([RuntimeError("the disk is busy"), "Exported."])
    reply, ran = turned("export the scene and mail it to Sam", [[dict(do="engine", act="export"), SEND], [dict(do="engine", act="export", to="D:/"), SEND, dict(do="done", say="Sent.")]], dict(engine=lambda s, ask: next(tries), mail="Sent."))
    check("tried again and it worked: the mail goes", ran == ["engine export", "engine export", "mail send"] and reply["status"] == "done", (ran, reply))
    reply, ran = turned("export the scene and mail it to Sam", [[dict(do="engine", act="export"), SEND], [dict(do="media", act="edit"), SEND, dict(do="done", say="Sent.")]], dict(engine=broken, media="Made it.", mail="Sent."))
    check("done another way: the mail goes", ran == ["engine export", "media edit", "mail send"] and reply["status"] == "done", (ran, reply))
    reply, ran = turned("run the tests and if they fail tell Sam", [[dict(do="build", act="run")], [SEND, dict(do="done", say="Told him.")]], dict(build=broken, mail="Sent."))
    check("he wants it told when it fails", ran == ["build run", "mail send"] and reply["status"] == "done", (ran, reply))


def scripted(turns):
    """A brain with more than one answer."""
    from injection_test import Brain
    brain = Brain([])
    brain.ask = lambda text, on_text=None, picture=None: on_text("".join(json.dumps(x) + "\n" for x in (turns.pop(0) if turns else [dict(do="done", say="All done.")])))
    return brain


def turned(said, turns, parts):
    """The same, with more than one answer of the brain."""
    ran, brain = [], scripted(turns)

    def part(do, act):
        def serve(step, window):
            ran.append(" ".join(filter(None, (do, step.get("act")))))
            got = act(step, None) if callable(act) else act
            if isinstance(got, Exception):
                raise got
            return got
        return Fake(DO={do}, serve=serve, outcome="", unproven="")
    rig = Rig(Page(), [], said, brain=brain, parts={do: part(do, act) for do, act in parts.items()})
    return rig.reply, ran


def unproven_holds_it():
    def hazy(rig_parts, step, *rest):
        reply, ran, rig = told("put the card into the done list and " + rest[0][0], step, rest[0][1], dict(do="done", say="All done."), **rig_parts)
        return reply, ran
    for wish, step, left in (("tell Sam", SEND, "send anything"), ("publish it", dict(do="roblox", act="publish"), "publish anything"), ("ask codex about it", dict(do="agent", act="ask", to="codex", text="ok?"), "send anything")):
        ran = []
        board = Fake(DO={"board"}, unproven="I dragged it, but I can't see whether it landed.", outcome="", serve=lambda s, w: ran.append("board"))
        out = Fake(DO={step["do"]}, unproven="", outcome="", serve=lambda s, w: ran.append(step["do"]) or "Done.")
        rig = Rig(Page(), [dict(do="board"), step, dict(do="done", say="All done.")], "move the card and " + wish, parts=dict(board=board, out=out))
        check(f"nobody could see it, so not: {wish}", ran == ["board"] and rig.reply["status"] == "unproven" and "can't see whether it landed" in rig.reply["say"] and f"did not {left}" in rig.reply["say"], (ran, rig.reply))
    ran = []
    board = Fake(DO={"board"}, unproven="I can't see whether it landed.", outcome="", serve=lambda s, w: ran.append("board"))
    rig = Rig(Page(), [dict(do="board"), dict(do="obs", act="status"), dict(do="done", say="All done.")], "move the card and check my stream", parts=dict(board=board, obs=Fake(DO={"obs"}, unproven="", outcome="", serve=lambda s, w: ran.append("obs") or "Not live.")))
    check("what reaches nobody goes on", ran == ["board", "obs"], (ran, rig.reply))


def ordinary():
    """Two things in one request, where the first simply works, whatever kind of part does it and whatever it answers."""
    push, ask = dict(do="git", act="push"), dict(do="agent", act="ask", to="codex", text="look at it")
    firsts = [("set a timer for ten minutes", dict(do="timer", minutes=10), None), ("mute the sound", dict(do="pc", act="mute"), None),
              ("draw a circle", dict(do="draw", shapes=[dict(k="ring")]), None), ("turn the page", dict(do="trail", act="next"), None), ("play some jazz", dict(do="play", what="jazz"), None), ("switch to the BRB scene", dict(do="obs", act="scene", to="BRB"), None),
              ("export the scene", dict(do="engine", act="export"), None), ("export the scene", dict(do="engine", act="export"), "Exported."), ("fill the total in", dict(do="cells", total="B"), "Put a total under column B."), ("rename the report", dict(do="sys", act="file", how="rename", n=1, to="final"), None),
              ("make a gif of it", dict(do="media", act="edit"), "Made it."), ("run the tests", dict(do="build", act="run"), "3 passed."), ("practise", dict(do="practise"), "Practised."), ("read the page", dict(do="page"), "It is about a barn."), ("add it to my list", dict(do="list", act="add", items=["milk"]), None)]
    n = 0
    for said, step, back in firsts:
        for more, then in (("mail it to Sam", SEND), ("push it", push), ("ask codex to look at it", ask), ("delete the old one", dict(do="sys", act="file", how="delete", n=2))):
            if then["do"] == step["do"]:
                continue
            reply, ran, rig = told(f"{said} and {more}", dict(step), dict(then), dict(do="done", say="Both are done."), **{step["do"]: back, then["do"]: "Done."})
            went = ran[-1:] == [" ".join(filter(None, (then["do"], then.get("act"))))]
            n += went and "did not" not in reply["say"]
            went and "did not" not in reply["say"] or check(f"{said} and {more}", False, (ran, reply))
    check(f"{n} requests of two ordinary parts: the second always runs", n == 59, n)
    page = Page(dict(label="Send"), dict(label="Report", role="Edit"))
    reply, ran, rig = told("export it and press send", dict(do="engine", act="export"), dict(do="click", id=1), dict(do="done", say="Sent."), on=page, engine=RuntimeError("the disk is full"))
    check("after a failed export the Send on a page is not pressed or asked about", not page.did and not rig.asked, (page.did, rig.asked, reply))


def one_type():
    """Every way a step can end: through the planner, as a short command, inside another step and on the way back."""
    import copy
    from outcome import Outcome
    words = dict(done="Exported.", declined="Left as it was.", nothing="It is exported already.", failed="2 of the 5 files were not exported.", unsure="I pressed Export, but couldn't see whether it worked.")
    ends = dict(done="done", declined="declined", nothing="answer", failed="fail", unsure="unproven")
    typed = {k: Outcome(k, w, "the file is there" if k == "done" else "") for k, w in words.items()}
    for k, got in typed.items():
        reply, ran = turned("export the scene", [[dict(do="engine", act="export"), dict(do="done", say="All five are exported.")]] + [[dict(do="done", say="All five are exported.")]] * 3, dict(engine=got))
        check(f"{k}: the planner ends with what the part says, not with the line it wrote before", reply["status"] == ends[k] and (k == "done" or words[k] in reply["say"] and "All five" not in reply["say"]), reply)
        reply, ran, rig = told("export the scene and mail it to Sam", dict(do="engine", act="export"), SEND, dict(do="done", say="Sent."), engine=got, mail="Sent.")
        check(f"{k}: the mail {'goes' if k in ('done', 'nothing') else 'stays'}", ("mail send" in ran) == (k in ("done", "nothing")), (ran, reply))
        check(f"{k}: said once", reply["say"].count(words[k]) <= 1, reply)
        part = Fake(DO={"engine"}, serve=lambda s, w: got, outcome="", quick=lambda t, w: dict(do="engine", act="export"))
        L = Rig(Page(), [dict(do="done")], "nothing", parts=dict(engine=part)).L
        L.host.quick = lambda goal, page: dict(do="engine", act="export")
        L.steps, L.told, L.doubt, L.idle, L.goal = [], [], None, None, "export"
        r = L.reflex("export", 0.0)
        check(f"{k}: a short command ends the same way", r and r["status"] == ends[k] and r["say"] == words[k], r)
        check(f"{k}: a copy is the same", (copy.deepcopy(got), copy.copy(got).status, copy.deepcopy(got).proof) == (got, k, got.proof))
    late = [[dict(do="engine", act="export"), dict(do="look")], [dict(do="answer", say="Two of them are missing: door and lamp.")]]
    reply, ran = turned("export the scene", late, dict(engine=typed["failed"]))
    check("once the brain has read what failed, it may say it in its own words", reply["say"] == "Two of them are missing: door and lamp.", reply)
    reply, ran = turned("export the scene", [[dict(do="engine", act="export"), dict(do="obs", act="status"), dict(do="done", say="Fine.")]], dict(engine=typed["unsure"], obs="Not live."))
    check("what worked after an unseen step is told with it", ran == ["engine export", "obs status"] and reply["status"] == "unproven" and reply["say"] == words["unsure"] + " Not live.", (ran, reply))
    # Old add-ons, and parts that only answer: their sentence is the end, without a doubt of ours.
    for said, back in (("a sentence", "Practised."), ("no word", None)):
        reply, ran, _ = told("practise", dict(do="practise"), dict(do="done", say="Practised."), practise=back)
        check(f"a part that gives {said}: done, and no doubt is added", reply["status"] == "done" and reply["say"] == "Practised.", reply)
    # One step inside another.
    for k in ("done", "nothing", "unsure", "failed", "declined"):
        rig = Rig(Page(), [dict(do="done")], "nothing", parts=dict(inner=Fake(DO={"inner"}, serve=lambda s, w: typed[k], outcome="")))
        L = rig.L
        outer = Fake(DO={"outer"}, PROOF="it looked", outcome="", serve=lambda s, w: L.serve(dict(do="inner"), w) and None)
        L.host.owner = (lambda was: lambda do: outer if do == "outer" else was(do))(L.host.owner)
        L.doubt = None
        try:
            got = L.serve(dict(do="outer"), rig.window).status
        except PermissionError:
            got = "declined"
        except Exception as e:
            got = "failed" if words["failed"] in str(e) else repr(e)
        check(f"a step inside another one that ends {k}: the outer one does not hide it", got == dict(nothing="done").get(k, k), got)
    for bad_one in (lambda: Outcome("done", "Exported."), lambda: Outcome("fine", "x"), lambda: Outcome("done", "x", " ")):
        try:
            bad_one(); check("done without a proof is no outcome", False)
        except ValueError:
            pass


def every_part():
    """Whoever adds a part has to say how it knows that something is so. What only looks has nothing to prove."""
    import ast, undo
    lacks = []
    for f in [*Path(ROOT).glob("*.py"), *(TOP / "addons").glob("*/addon.py")]:
        for c in ast.parse(f.read_text("utf-8")).body:
            if isinstance(c, ast.ClassDef) and any(isinstance(m, ast.FunctionDef) and m.name == "serve" for m in c.body):
                own = {n.id: m for m in c.body if isinstance(m, ast.Assign) for t in m.targets for n in ast.walk(t) if isinstance(n, ast.Name)}
                kinds = {x.value for x in ast.walk(own["DO"].value) if isinstance(x, ast.Constant) and isinstance(x.value, str)} if "DO" in own else set()
                kinds &= set(undo.CONTRACT) | ({f.parent.name} if f.name == "addon.py" else set())
                if kinds and "PROOF" not in own and not all(undo.CONTRACT.get(k) == "reads" for k in kinds):
                    lacks.append(f"{f.parent.name}/{f.name}")
    check("every part that changes something names its proof", not lacks, lacks)


def unseen_press():
    """His hands pressed Save or Export for him, and the window is exactly as before: nothing is sent on top of that. One that shows it is no hindrance."""
    class Form(Page):
        def click(self, row, **k):
            super().click(row, **k)
            if works and row["label"] == "Apply changes":
                self.rows[2] = dict(self.rows[2], label="Changes applied")
    for works in (False, True):
        page = Form(dict(label="Apply changes"), dict(label="Report", role="Text"))
        steps = [dict(do="click", id=1), SEND, dict(do="done", say="Applied and sent.")]
        ran = []
        rig = Rig(page, steps, "apply the changes and mail it to Sam", parts=dict(mail=Fake(DO={"mail"}, outcome="", serve=lambda s, w: ran.append("mail") or "Sent.")))
        check(f"a press that {'shows what it did' if works else 'shows nothing'}: the mail {'goes' if works else 'stays'}", bool(ran) == works and (works or "Apply changes" in rig.reply["say"] and "did not send" in rig.reply["say"]), (page.did, ran, rig.reply))


def with_git(folder):
    """The add-on that comes with TerpPilot, a repository and its server in this folder."""
    def git(at, *args):
        return subprocess.run(["git", *args], cwd=at, shell=False, capture_output=True, text=True, timeout=20).stdout.strip()
    server, repo = folder / "server.git", folder / "practice"
    subprocess.run(["git", "init", "-q", "--bare", str(server)], check=True, timeout=20)
    subprocess.run(["git", "clone", "-q", str(server), str(repo)], check=True, timeout=20, capture_output=True)
    for k, v in {"user.name": "Practice", "user.email": "practice@example.invalid", "commit.gpgSign": "false", "core.hooksPath": str(repo / "no-hooks")}.items():
        git(repo, "config", k, v)
    (repo / "a.txt").write_text("one")
    git(repo, "add", "a.txt"); git(repo, "commit", "-qm", "First"); git(repo, "push", "-q", "-u", "origin", "HEAD")
    head = lambda at: git(at, "rev-parse", "HEAD") if at == repo else git(at, "for-each-ref", "--format=%(objectname)")
    first = head(server)
    for how, yes, lock, wants in (("no", False, False, "declined"), ("the index is locked", True, True, "fail"), ("yes", True, False, "done")):
        (repo / "a.txt").write_text(f"two {how}")
        session = Fake(push=lambda **m: None, log=lambda *a, **k: None, hands=None, desktop=None, data=folder / "data", approve=lambda *a, **k: yes, unanswered=False, recent=[], goals=0)
        h = host.Host(session)
        part = extras.Extra(h, TOP / "addons/git")
        steps = [dict(do="git", act="commit", project=str(repo), message="Second"), dict(do="git", act="push", project=str(repo)), dict(do="done", say="Committed and pushed.")]
        at = repo / ".git/index.lock"
        lock and at.touch()
        try:
            said = "commit this as second and push it"
            session.terppilot = Fake(spoken=said, order=said, goal=said, past=None)
            turns = [steps, steps[1:]]
            from injection_test import Brain
            brain = Brain([])
            brain.ask = lambda text, on_text=None, picture=None: on_text("".join(json.dumps(x) + "\n" for x in (turns.pop(0) if turns else steps[2:])))
            rig = Rig(Page(), [], said, brain=brain, parts=dict(git=part))
        finally:
            at.unlink(missing_ok=True)
            part.close()
        pushed = head(server) != first
        check(f"real Git, {how}: {'pushed' if wants == 'done' else 'nothing pushed'}", pushed == (wants == "done") and rig.reply["status"] == wants, (rig.reply, pushed))
    tested(folder, repo, server, git, head)


def tested(folder, repo, server, git, head):
    """One reply from the planner, a real small Python project and a real push to a local folder. Count offers too, not just pushes."""
    import app, door, threading, tongue
    from injection_test import Brain
    cards = []
    def approve(what, item="", who=""):
        cards.append((what, item))
        return True
    session = Fake(push=lambda **m: None, log=lambda *a, **k: None, hands=None, desktop=None, data=folder / "data", approve=approve, unanswered=False, recent=[], goals=0)
    h = host.Host(session)
    news = []
    h.say = lambda text, *a, **k: news.append(text)
    build, changes = (extras.Extra(h, TOP / "addons" / name) for name in ("build", "git"))
    module = sys.modules[type(build.real).__module__]
    limit = module.LIMIT
    (repo / ".git/info/exclude").write_text("__pycache__/\n")
    run = dict(do="build", act="run", folder=str(repo), what="test")
    push = dict(do="git", act="push", project=str(repo))
    done = dict(do="done", say="Pushed.")
    watch = dict(do="build", act="status", what="test")
    cases = (("two failed", "self.fail()", False), ("passed", "pass", True),
             ("late failure", "time.sleep(.15); self.fail()", False), ("slow pass", "time.sleep(.15)", True),
             ("timed out", "time.sleep(30)", False), ("stopped", "time.sleep(30)", False),
             ("status red", "self.fail()", False), ("status green", "pass", True),
             ("wait red", "self.fail()", False), ("wait green", "pass", True),
             ("and commit", "self.fail()", False), ("commit too", "pass", True))
    try:
        for label, body, green in cases:
            module.LIMIT = .01 if label == "timed out" else limit
            (repo / "test_small.py").write_text("import time, unittest\nclass Small(unittest.TestCase):\n"
                                               f"    def test_one(self): {body}\n    def test_two(self): {body}\n")
            git(repo, "add", "test_small.py")
            git(repo, "commit", "-q", "--allow-empty", "-m", label)
            before = head(server)
            assert before and before != head(repo)
            said, steps = "run the tests and push", [run]
            if label == "stopped":
                steps.append(dict(do="build", act="stop"))
            if "commit" in label:
                said = "run the tests and commit and push"
                (repo / "a.txt").write_text(label)
                steps.append(dict(do="git", act="commit", project=str(repo), message="After testing"))
            session.terppilot = Fake(spoken=said, order=said, goal=said, past=None)
            if label.startswith(("status", "wait")):
                build.serve(run, None)
                work = build.real.work
                assert not work or work.over.wait(10)
                steps = [dict(watch, act=label.split()[0])]
                said = "push if the tests passed"
            cards.clear()
            local = head(repo)
            news.clear()
            rig = Rig(Page(), [*steps, push, done], said, parts=dict(build=build, git=changes))
            if label == "late failure":
                check("the push gate alone announces a failure it waited for",
                      not news and "failed" in rig.reply["say"].lower(), (news, rig.reply))
            if "commit" in label:
                check(f"only commit after a green test in '{said}' ({label})",
                      (head(repo) != local) == green and sum(what.startswith("Commit ") for what, item in cards) == int(green), (cards, rig.reply))
            after = head(server)
            offered = sum(what.startswith("Push ") for what, item in cards)
            status = rig.reply["status"]
            check(f"real tests, {label}: {'offered and pushed' if green else 'no push offered'}",
                  offered == int(green) and (after == head(repo) and status == "done" if green else after == before and status in ("fail", "unproven") and ("commit" if label == "and commit" else "push") in rig.reply["say"].lower()),
                  (cards, rig.reply, before, after))
            if label == "two failed":
                check("he hears why it stayed here", "2" in rig.reply["say"] and "failed" in rig.reply["say"].lower(), rig.reply)
                session.terppilot = rig.L
                def decline(what, item="", who=""):
                    class Asked(Exception): pass
                    def shown(**k):
                        if k.get("t") == "hold":
                            cards.append((k["what"], k.get("by", "")))
                            raise Asked
                    s = object.__new__(app.Session)
                    s.__dict__.update(terppilot=rig.L, pending=None, mode="", alone=False, state="x", worker=door.me(), showing=threading.Lock(),
                                      speakers=Fake(others=lambda: False), push=shown, log=session.log, behind=lambda *a: "", voice=Fake(), host=h,
                                      from_phone=lambda: False, aside=lambda: False)
                    try:
                        s.ask_him(what, item, who, own=True)
                    except Asked:
                        tongue.asked = False
                        return False
                session.approve = decline
                cards.clear()
                rig.L.brain = Brain([push, done])
                desk = Fake(describe=lambda w: "", current=lambda: rig.window, windows=lambda: [], rolling=lambda: False)
                later = rig.L.run("push it anyway", rig.window, 4, desk)
                check("a new order asks about the push with the failed tests on the card; no still means no",
                      later["status"] == "declined" and len(cards) == 1 and all(word in " ".join(cards[0]).lower() for word in ("push", "test", "failed")) and head(server) == before, (cards, later))
                session.approve = approve
            if work := build.real.work:
                assert work.stop(5)
        # This one really stays up past the gate. No later push is queued when the worker finally ends.
        (repo / "test_small.py").write_text("import time, unittest\nclass Small(unittest.TestCase):\n    def test_wait(self): time.sleep(30)\n")
        git(repo, "add", "test_small.py")
        git(repo, "commit", "-qm", "Still running")
        before = head(server)
        cards.clear()
        rig = Rig(Page(), [run, push, done], "run the tests and push", parts=dict(build=build, git=changes))
        work = build.real.work
        assert work and work.stop(5)
        check("a run whose end was not seen: no offer even after it ends",
              rig.reply["status"] == "unproven" and "still running" in rig.reply["say"] and len(cards) == 1 and head(server) == before, (cards, rig.reply))
        # A successful branch change does not cancel the failure of its hook.
        git(repo, "branch", "topic")
        git(repo, "config", "--unset", "core.hooksPath")
        hook = repo / ".git/hooks/post-checkout"
        hook.write_text("#!/bin/sh\nexit 1\n", newline="\n")
        hook.chmod(0o755)
        cards.clear()
        switch = dict(do="git", act="switch", branch="topic", project=str(repo))
        rig = Rig(Page(), [switch, push, done], "switch to topic and push", parts=dict(git=changes))
        check("real Git: failing post-checkout changed the branch but did not offer to push it",
              git(repo, "branch", "--show-current") == "topic" and len(cards) == 1 and "post-checkout" in str(cards)
              and head(server) == before and rig.reply["status"] == "fail" and "push" in rig.reply["say"], (cards, rig.reply))
    finally:
        module.LIMIT = limit
        build.close()
        changes.close()


def tasks(folder):
    """The editor picks the named command; choosing one is not a test result."""
    session = Fake(push=lambda **m: None, log=lambda *a, **k: None, data=folder, hands=None, desktop=None, recent=[], goals=0)
    editor = extras.Extra(host.Host(session), TOP / "addons/editor")
    editor.real.run = lambda ed, window, name: name
    editor.real.serve = lambda s, w: editor.real.to_command(Fake(name="Code"), w, None, s)
    try:
        for command, goal, want in (("Tasks: Typecheck", "check this and push", False),
                                    ("Tasks: Run Task", "lint and push", False),
                                    ("Tasks: Run Task", "start the server and push", True),
                                    ("Join Lines", "join the lines and push", True)):
            ran = []
            part = Fake(DO={"git"}, unproven="", outcome="", serve=lambda s, w: ran.append(s["act"]) or "Done.")
            rig = Rig(Page(), [dict(do="editor", act="command", what=command), dict(do="git", act="push"), dict(do="done", say="Done.")],
                      goal, parts=dict(editor=editor, git=part))
            check(f"{command}, {goal}: {'push offered' if want else 'no push'}",
                  bool(ran) == want and rig.reply["status"] == ("done" if want else "unproven"), (ran, rig.reply))
    finally:
        editor.close()


def checks(folder):
    """The checks part, including missing results. The remote answers are fixtures; the log is not a result."""
    session = Fake(push=lambda **m: None, log=lambda *a, **k: None, data=folder, hands=None, desktop=None, recent=[], goals=0)
    hub = extras.Extra(host.Host(session), TOP / "addons/hub")
    hub.real.aim = lambda *a: ()
    green, red = [dict(name="failed before", run="")], [dict(name="green", run="")]
    more = [("send", SEND), ("merge", dict(do="git", act="merge")), ("publish", dict(do="roblox", act="publish")),
            ("delete", dict(do="sys", act="file", how="delete", n=1)), ("pay", dict(do="shop", act="pay")),
            ("push", dict(do="git", act="push")), ("push", dict(do="git", act="commit", push=True)),
            ("push", dict(do="terminal", act="run", text="git push")), ("push", dict(do="editor", act="command", what="Git: Push"))]
    try:
        for which, step in more:
            hub.real.checks_of = lambda: ("pull request 7", ([], red, []), "", "example/project")
            ran = []
            part = Fake(DO={step["do"]}, unproven="", outcome="", serve=lambda s, w: ran.append(s) or "Done.")
            rig = Rig(Page(), [dict(do="hub", act="checks"), step, dict(do="done", say="All done.")],
                      "check CI and " + which + " it anyway", parts=dict(hub=hub, other=part))
            check(f"red checks and {step}: no offer even with anyway in that request",
                  not ran and not rig.asked and rig.reply["status"] == "fail" and which in rig.reply["say"], (ran, rig.reply))
        for said, found, want in (("check CI and commit if it passes", ([], red, []), False),
                                  ("check CI and commit if it passes", ([], [], []), True),
                                  ("commit the test documentation", ([], red, []), True),
                                  ("commit the local changes", ([], red, []), True)):
            hub.real.checks_of = lambda: ("pull request 7", found, "", "example/project")
            ran = []
            part = Fake(DO={"git"}, unproven="", outcome="", serve=lambda s, w: ran.append(s["act"]) or "Done.")
            rig = Rig(Page(), [dict(do="hub", act="checks"), dict(do="git", act="commit"), dict(do="git", act="push"), dict(do="done", say="All done.")],
                      said, parts=dict(hub=hub, git=part))
            check(f"{said}: {'failed' if found[1] else 'unknown'} CI, no push and {'local commit' if want else 'no commit'}",
                  ran == (["commit"] if want else []) and rig.reply["status"] in ("fail", "unproven"), (ran, rig.reply))
        for act, found, note, want in (("checks", (green, [], []), "", True), ("why", ([], red, []), "", False),
                                       ("checks", ([], [], []), "", False), ("checks", (green, [], red), "", False),
                                       ("checks", (green, [], []), " A different commit.", False)):
            hub.real.checks_of = lambda: ("pull request 7", found, note, "example/project")
            ran = []
            part = Fake(DO={"git"}, unproven="", outcome="", serve=lambda s, w: ran.append(s) or "Done.")
            rig = Rig(Page(), [dict(do="hub", act=act), dict(do="git", act="merge"), dict(do="done", say="Merged.")],
                      "check the build and merge if it works", parts=dict(hub=hub, git=part))
            check(f"{act}, {found}{note}: merge only if green", bool(ran) == want and (want or rig.reply["status"] in ("fail", "unproven")), (ran, rig.reply))
    finally:
        hub.close()


def half(folder):
    """Committed with a yes, not pushed with a no: the first half counts, can be taken back, and what comes after the push stays."""
    made = []
    class Part:
        DO, PROMPT = {"halves"}, "Practice"
        def __init__(self, host): self.host = host
        def serve(self, step, window):
            if self.host.approve("Commit it"): made.append("commit")
            return "Committed. It is pushed." if self.host.approve("Push it") else "Committed. It is not pushed."
        def way_back(self, step): return dict(do="halves", act="undo") if made else {}
    yes = iter([True, False])
    h = host.Host(Fake(push=lambda **m: None, log=lambda *a, **k: None, hands=None, desktop=None, data=folder, approve=lambda *a, **k: next(yes), unanswered=False, recent=[]))
    part = extras.Extra.__new__(extras.Extra)
    part.about, part.name, part.host, part.real, part.DO, part.PROMPT, part.WHOLE = dict(may=[]), "halves", h, Part(h), {"halves"}, "", False
    part.still = lambda: True
    rig = Rig(Page(), [dict(do="halves"), SEND, dict(do="done", say="All done.")], "commit and push it and tell Sam", parts=dict(halves=part, mail=Fake(DO={"mail"}, outcome="", serve=lambda s, w: made.append("mail"))))
    check("a yes and then a no: what was done stays on the list", made == ["commit"] and rig.reply["status"] == "declined" and "not pushed" in rig.reply["say"] and [s["do"] for s in rig.reply["steps"]] == ["halves"] and rig.L.past.done, (made, rig.reply, rig.L.past.done))


def titles():
    """23 of 100: "The brawl folder is open, but I could not confirm it from the window". Its name stood on the bar."""
    import pilot
    window = pilot.Window.__new__(pilot.Window)
    window.rows, window.title, window.text, window.heard = {}, "brawl - File Explorer", "index.html\nmain.js", lambda: None
    check("a folder's name on its bar is seen", window.holds(dict(shows="brawl")) and window.holds(dict(shows="brawl - File Explorer")) and not window.holds(dict(shows="old builds")))
    window.heard = lambda: []; check("in a terminal the bar proves nothing", not window.holds(dict(shows="brawl")))


def known_already():
    """80 of 100: Pixel Depot and Asset Harbor stood side by side, the brain looked for both names in the window in front, and he heard that it had failed."""
    for proof, click in (("Windows says it is so", False), ("", False), ("Windows says it is so", True)):
        part = Fake(DO={"beside"}, outcome="", serve=lambda s, w: outcome.Outcome("done", "", proof) if proof else None)
        end = dict(do="done", expect=[dict(shows="Pixel Depot"), dict(shows="Asset Harbor")], say="Side by side.")
        steps = [dict(do="beside", apps=["Pixel Depot", "Asset Harbor"]), *[dict(do="click", id=1)] * click, end, dict(do="fail", say="It did not work.")]
        rig = Rig(Page(dict(label="Next")), steps, "put pixel depot and asset harbor side by side", parts=dict(beside=part))
        check(f"what a part has proven is not looked for in one window{', unless something was clicked since' if click else '' if proof else ', and without a proof it is'}", (rig.reply["status"] == "done") == bool(proof and not click), rig.reply)


no_ends_it()
titles()
known_already()
failed_holds_it()
unproven_holds_it()
ordinary()
half(Path(SCRATCH))
one_type()
every_part()
unseen_press()
checks(Path(SCRATCH))
tasks(Path(SCRATCH))
if shutil.which("git"):
    with tempfile.TemporaryDirectory(dir=SCRATCH, ignore_cleanup_errors=True) as home:
        with_git(Path(home))
print("all good" if not bad else f"{len(bad)} failed: {bad}")
sys.exit(bool(bad))
