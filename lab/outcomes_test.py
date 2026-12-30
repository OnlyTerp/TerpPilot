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
import extras, host
from injection_test import Page, Rig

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
        rig = Rig(page, [], "export the report and press the button", brain=scripted([[dict(do="engine", act="export"), dict(do="click", id=1)], [dict(do="click", id=1)], [dict(do="done", say="ok")]]), parts=dict(engine=Fake(DO={"engine"}, serve=lambda s, w: (_ for _ in ()).throw(RuntimeError("the disk is full")), outcome="", unproven="")))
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


no_ends_it()
failed_holds_it()
unproven_holds_it()
ordinary()
half(Path(SCRATCH))
if shutil.which("git"):
    with tempfile.TemporaryDirectory(dir=SCRATCH, ignore_cleanup_errors=True) as home:
        with_git(Path(home))
print("all good" if not bad else f"{len(bad)} failed: {bad}")
sys.exit(bool(bad))
