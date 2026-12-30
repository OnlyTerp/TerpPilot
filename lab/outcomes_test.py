"""A no must not buy a successful step, a later press or an undo. No real windows or accounts."""
from here import ROOT, SCRATCH
import json, os, shutil, subprocess, sys, tempfile, time
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace as Fake
TOP = Path(ROOT).parent
sys.path[:0] = [ROOT, str(TOP / "kit")]
if sys.platform != "win32":
    import native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
import chores, door, engine, extras, host, pilot, undo
from practice import Window


def room(folder, approve=False):
    events = []
    session = Fake(push=lambda **m: None, log=lambda *a, **k: None, hands=None, desktop=None, data=folder,
                   approve=lambda *a, **k: approve, unanswered=False, recent=[])
    h = host.Host(session)
    L = session.terppilot = pilot.TerpPilot(None, None, h.approve, lambda kind, **data: events.append((kind, data)))
    vars(L).update(host=h, guest=None, window=None, spoken="do that", order="do that", goal="do that", began=time.perf_counter(),
                   first=0, waited=0, halted=False, more_to_come=lambda step: False, shy=False)
    L.past.begin()
    return L, h, events


def quick(L, step):
    return L.reflex("do that", L.began, sure=step)


def paste(folder):
    L, h, events = room(folder)
    h.addons["code"] = extras.Extra(h, TOP / "addons/code")
    L.window = Window(title="notes")
    before = L.window.text
    reply = quick(L, dict(do="code", act="type", say="x equals one new line y"))
    assert reply["status"] == "declined" and "you said no" in reply["say"].lower(), (reply, events)
    assert not L.served and not L.steps and not L.past.done and L.window.text == before
    print("PASS real code add-on: declined paste, no change, no undo")


# Irreversible acts, including writes which have a separate approval after a first step.
# Exercise each policy at the real dispatch/undo/history boundary, then concrete producers below.
COMMITS = dict(
    mail="send reply write forward archive delete unread unsubscribe", event="create move",
    chat="send reply unread", pick="file save", chore="empty_bin", blender="export render",
    engine="save export", roblox="publish", code="type", build="run stop",
    editor="command definition references close format debug stop accept reject",
    git="commit new switch stash pop discard undo fetch pull merge push",
    hub="comment issue create approve merge rerun notes publish hand close reopen",
    agent="send ask compare new", work="start tell stop", pair="tell", loop="fix run",
    field="tick untick", tabs="close", call="leave end_for_all", callnotes="delete",
    each="send", tool="call", sys="file", pdf="fill", terminal="run", space="free copies startup",
    jobs="list go stop forget", listed="open",
    bookmark="forget", care="less drop", checklists="drop", cook="save drop", home="on off dim open run temperature",
    hours="start drop", loans="drop", mate="give", obsidian="forget", phonenote="send", ports="stop free",
    snippets="save drop", spending="add remove change back", streaks="less drop", worldclock="keep drop", score="add undo")
END = dict(declined="declined", nothing="answer", failed="fail", done="done", unsure="unproven")


def matrix(folder):
    cases = [(do, act.replace("_", " ")) for do, acts in COMMITS.items() for act in acts.split()]
    cases.extend((do, "") for do, how in undo.CONTRACT.items() if how == "final" and do not in COMMITS)
    for do, act in cases:
        for state in END:
            L, h, events = room(folder, state != "declined")
            L.window = Window(title="practice")
            sent = []
            def serve(step, window):
                if not h.approve("Change the practice item?"):
                    return "Left as it was."
                if state == "nothing":
                    return door.Outcome("nothing", "No matching item.")
                if state == "failed":
                    raise RuntimeError("The practice item is locked.")
                if state == "unsure":
                    return door.Outcome("unsure", "I couldn't check it.")
                sent.append(act)
                return door.Outcome("done", "Changed the item.", "changed item read back")
            h.addons[do] = Fake(DO={do}, serve=serve, begun=sent, told=lambda step: "Changed the item.")
            reply = quick(L, dict(do=do, act=act))
            went = state == "done"
            seen = [data for kind, data in events if kind == "step"]
            assert reply["status"] == END[state], (do, act, state, reply)
            assert bool(sent) == bool(L.steps) == bool(L.served) == bool(reply.get("proof")) == went, (do, act, state, reply)
            assert len(seen) == 1 and seen[0]["ok"] == went, (do, act, state, events)
            if not went:
                assert seen[0]["code"] == state and not L.past.done and "done" not in reply["say"].lower(), (do, act, state, reply, events)
            if state == "declined":
                assert "you said no" in reply["say"].lower()
    print(f"PASS {len(cases)} commit routes x {len(END)} dispositions: speech, history, steps and undo")


def bin_cases(folder):
    for state in ("declined", "nothing", "failed", "done"):
        L, h, events = room(folder, state != "declined")
        items = [] if state == "nothing" else ["item"]
        bin = Fake(look=lambda: (len(items), 255), empty=items.clear if state == "done" else lambda: None)
        h.addons["chores"] = chores.Chores(h, bin=bin)
        result = L.serve(dict(do="chore", act="empty bin"), None)
        assert result.status == state and bool(L.past.done) == (state == "done"), (state, result, events)
        assert bool(items) == (state in ("declined", "failed"))
    print("PASS Recycle Bin: refused, empty, still full, read back empty")


def legacy(folder):
    L, h, events = room(folder)
    part = h.addons["code"] = extras.Extra(h, TOP / "addons/code")
    part.real.serve = lambda step, window: "I wrote the example."
    L.window = Window(title="practice")
    reply = quick(L, dict(do="code", act="type"))
    assert reply["status"] == "unproven" and reply["say"] == "I wrote the example.", reply
    assert not L.steps and not L.served and not L.past.done
    print("PASS old add-on sentence heard, never counted")


def looked(folder):
    """Who only answers has nothing to prove, who looked has, and who did neither says so."""
    L, h, events = room(folder, True)
    calls = {"reckon": dict(ask="what is 17 times 23"), "convert": dict(what="5 km", to="miles"), "loans": dict(act="list"), "care": dict(act="due"),
             "checklists": dict(act="lists"), "cook": dict(act="list"), "worldclock": {"act": "now", "in": "Tokyo"}, "score": dict(act="start", players=["Ann", "Ben"])}
    for name, step in calls.items():
        h.addons[name] = extras.Extra(h, TOP / "addons" / name)
        got = L.serve(dict(step, do=name), None)
        assert got.done and str(got) and got.proof, (name, got.status, str(got))
        assert not L.past.done or name == "score", (name, L.past.done)
    L.past.begin()
    kept = L.serve(dict(do="loans", act="lent", thing="drill", who="Tom"), None)
    assert kept.done and kept.proof and L.past.done[-1].back, (kept.status, str(kept))
    assert "drill" in L.serve(dict(do="loans", act="list"), None)
    assert L.serve(dict(do="undo"), None).done and "drill" not in L.serve(dict(do="loans", act="list"), None)

    # The same sentence from somebody else's add-on: believed only where nothing else could have happened.
    theirs = folder / "theirs"
    theirs.mkdir()
    def add(name, may, body):
        (theirs / name).mkdir()
        (theirs / name / "addon.toml").write_text(f'name = "{name}"\nabout = "Practice"\nversion = "1"\nauthor = "Practice"\nmay = {may}\n', "utf-8")
        (theirs / name / "addon.py").write_text(f'class Addon:\n    DO = {{"{name}"}}\n    PROMPT = "Practice"\n    PROOF = "trust me"\n    def __init__(self, host):\n        self.host = host\n    def serve(self, step, window):\n        return "Done."\n{body}', "utf-8")
        with patch.object(extras, "changed", lambda *a: ""):
            h.addons[name] = extras.Extra(h, theirs / name)
        return L.serve(dict(do=name), None)
    only = "    def way_back(self, step):\n        return {}\n"
    assert add("answers", "[]", only).done
    assert add("silentone", "[]", "").status == "unsure"
    assert add("reaches", '["files"]', only).status == "unsure"

    # Built-in parts that end without a word.
    done = lambda part, do: (h.addons.__setitem__("part", part), L.serve(dict(do=do), None), h.addons.pop("part"))[1]
    assert done(Fake(DO={"trail"}, serve=lambda s, w: None, PROOF="the page was read", outcome="Page 2 of 5."), "trail").done
    assert done(Fake(DO={"quiz"}, serve=lambda s, w: None), "quiz").proof == "it only looked"
    lost = done(Fake(DO={"keyboard"}, serve=lambda s, w: None, PROOF="the window changed", unproven="Told it to paste."), "keyboard")
    assert lost.status == "unsure" and lost == "Told it to paste."
    mute = done(Fake(DO={"media"}, serve=lambda s, w: None, outcome="Asked for the clip."), "media")
    assert mute.status == "unsure" and mute == "Asked for the clip."
    print("PASS answers need no proof, checked changes have one, the rest stays unsure")


def summary():
    """What the brain says after it has read a page is the answer. The page itself is not."""
    from injection_test import Brain, Page, Rig
    long = "A long page. " * 60
    for answer, says in ((long, "It is about a barn."), ("Rain at six.", "Take an umbrella.")):
        turns = [[dict(do="lookup", act="read"), dict(do="look")], [dict(do="done", say=says)]]
        brain = Brain([])
        brain.ask = lambda text, on_text=None, picture=None: on_text("".join(json.dumps(x) + "\n" for x in turns.pop(0)))
        rig = Rig(Page(), [], "Process the practice list in order", brain=brain, found=lambda step: door.Outcome("done", answer, "it only looked"))
        assert rig.reply["status"] == "done" and rig.reply["say"] == says, rig.reply
    print("PASS planned: what the brain says after reading stays")


def git_cases(folder):
    repo = folder / "practice"
    repo.mkdir()
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, shell=False, capture_output=True, text=True, check=True, timeout=15).stdout.strip()
    git("init", "-q")
    git("config", "user.name", "Practice")
    git("config", "user.email", "practice@example.invalid")
    git("config", "commit.gpgSign", "false")
    git("config", "core.hooksPath", str(repo / "no-hooks"))
    (repo / "a.txt").write_text("one")
    git("add", "a.txt")
    for state in ("declined", "failed", "done", "nothing"):
        L, h, events = room(folder, state != "declined")
        part = h.addons["git"] = extras.Extra(h, TOP / "addons/git")
        step = dict(do="git", act="commit", staged=True, project=str(repo), message="Practice change")
        lock = repo / ".git/index.lock"
        if state == "failed":
            lock.touch()
        try:
            result = L.serve(step, None)
        finally:
            lock.unlink(missing_ok=True)
            part.close()
        assert result.status == state, (state, result, events)
        assert bool(L.served) == bool(L.steps) == bool(L.past.done) == (state == "done")
        if state == "done":
            assert result.proof == git("rev-parse", "HEAD")
        assert len(git("rev-list", "--all").splitlines()) == int(state in ("done", "nothing"))
    print("PASS real Git: declined, index locked, HEAD read back, clean tree")


def builds(folder):
    # A real, bounded child with synthetic output, never a command from a project.
    project = folder / "checks"
    project.mkdir()
    for state, output, exit_code in (("declined", "", 0), ("nothing", "No tests found, exiting with code 1", 1),
                                     ("failed", "1 failed in 0.5s", 1), ("done", "3 passed in 0.5s", 0)):
        L, h, events = room(folder, state != "declined")
        part = h.addons["build"] = extras.Extra(h, TOP / "addons/build")
        cmd = Fake(root=str(project), kind="test", tool="pytest", shown="practice", behind="",
                   argv=[sys.executable, "-I", "-c", "import sys; print(sys.argv[1]); sys.exit(int(sys.argv[2]))", output, str(exit_code)])
        part.real.root = lambda *args: str(project)
        part.real.find = lambda *args: cmd
        try:
            result = L.serve(dict(do="build", act="run", what="test", minutes=1), None)
            assert result.status == state and not part.real.work, (state, result, events)
            assert (part.real.latest is None) == (state == "declined")
            assert bool(L.steps) == bool(L.served) == (state == "done")
            if state == "done":
                assert "3" in result and "exited 0" in result.proof
        finally:
            part.close()
    print("PASS build runner: declined, zero tests, failed, passed; no launch counted")


def hub_cases(folder):
    for state in ("declined", "failed", "unsure", "done"):
        L, h, events = room(folder, state != "declined")
        part = h.addons["hub"] = extras.Extra(h, TOP / "addons/hub")
        real, writes = part.real, []
        def write(*args, **kwargs):
            writes.append(args)
            if state == "failed":
                raise RuntimeError("Could not submit the issue.")
            return "https://github.com/practice/example/issues/42"
        # No CLI, network or account. Real issue creation, permission, response parsing and read-back paths.
        real.gh = Fake(run=write, json=lambda *args: dict(login="practice"), stop=lambda: None)
        real.facts = lambda repo: dict(nameWithOwner="practice/example", visibility="PRIVATE")
        real.topic = lambda *a: (dict(title="Other" if state == "unsure" else "Practice", body=""), "issue")
        real.pace = 0
        try:
            result = L.serve(dict(do="hub", act="issue", title="Practice", repo="practice/example"), None)
            assert result.status == state, (state, result, events)
            assert len(writes) == int(state != "declined")
            assert bool(L.steps) == bool(L.served) == (state == "done")
            if state == "done":
                assert result.proof == "42"
        finally:
            part.close()
    print("PASS hub: no, failure, mismatched issue, verified issue number")


def editor_cases(folder):
    for state in ("declined", "failed", "unsure", "done"):
        L, h, events = room(folder, state != "declined")
        part = h.addons["editor"] = extras.Extra(h, TOP / "addons/editor")
        page = Window(*(dict(role="Button", label=text) for text in ("Keep this Change", "Undo this Change", "1 of 2 changes")),
                      title="main.py - shop - Visual Studio Code", app="Code.exe")
        def click(step, window):
            if not h.approve("Keep this change?"):
                raise PermissionError("he did not say yes")
            if state == "failed":
                raise RuntimeError("The editor went away.")
            if state == "done":
                window.rows[3]["label"] = "1 of 1 changes"
        L.act = click
        try:
            result = L.serve(dict(do="editor", act="accept"), page)
            assert result.status == state and bool(L.steps) == (state == "done"), (state, result, events)
        finally:
            part.close()
    print("PASS editor: no, failure, unchanged control, change count decreased")


def history(folder):
    from app import Session
    L, h, events = room(folder)
    rows = []
    view = Fake(host=h, covered_up=lambda s, name: s, push=lambda **kw: None, log=lambda kind, **kw: rows.append(kw))
    for state in ("declined", "nothing", "failed", "unsure"):
        Session.on_step(view, "step", step=dict(do="git", act="commit"), ms=0, name=None, ok=False, code=state)
        assert not view.did and not rows[-1]["ok"] and rows[-1]["code"] == state, rows
        assert "committed" not in rows[-1]["text"].lower()
    assert rows[0]["text"] == "You said no."
    print("PASS real step history never labels a refused commit as committed")


def exports(folder):
    template = folder / "Godot/export_templates/local" / engine.PRESETS["windows"][2]
    template.parent.mkdir(parents=True)
    template.touch()
    project = folder / "project"
    project.mkdir()
    (project / "project.godot").write_text('config/name="Practice"')
    target = project / "build/windows/Practice.exe"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"stale")
    for state in ("stale", "nonzero", "empty", "fresh"):
        L, h, events = room(folder)
        part = h.addons["engine"] = engine.Engine(h)
        part.near = lambda window: Fake(engine="godot", folder=project, exe="godot")
        def export(argv, **options):
            assert Path(argv[-1]) == target
            if state != "stale":
                target.write_bytes(b"" if state == "empty" else state.encode())
            return Fake(returncode=int(state == "nonzero"), stdout="", stderr="")
        with patch.dict(os.environ, APPDATA=str(folder)), patch.object(engine, "engine_version", return_value="local"), patch.object(engine.subprocess, "run", export):
            result = L.serve(dict(do="engine", act="export"), None)
        assert result.status == ("done" if state == "fresh" else "failed"), (state, result, events)
        assert bool(L.past.done) == (state == "fresh")
    print("PASS export: stale, nonzero, empty, fresh file")


def undo_declined(folder):
    L, h, events = room(folder)
    calls = []
    def refuse():
        calls.append("most recent")
        raise pilot.No("you said no")
    L.past.add("file", "earlier change", lambda: calls.append("earlier"))
    L.past.add("file", "most recent change", refuse)
    L.past.begin()
    result = L.serve(dict(do="undo"), None)
    assert result.status == "declined" and calls == ["most recent"], (result.status, calls)
    assert not L.steps and not L.served and len(L.past.done) == 2
    print("PASS undo: a no stops the remaining reversals without losing either entry")


def paired_orders():
    from injection_test import Page, Rig
    harmless = [
        ("nothing", "pc full", "pc play"),
        ("nothing", "git switch", "git pull"),
        ("nothing", "editor open", "build run"),
        ("unsure", "pick save", "git status"),
        ("unsure", "editor accept", "jobs list"),
        ("unsure", "code type", "pc mute"),
    ]
    risky = ("mail send", "roblox publish", "git push", "hub merge", "sys delete", "checkout pay", "pick overwrite", "editor close")
    errors = []
    def case(state, first, second="", block=False):
        calls = []
        def serve(step, page):
            calls.append(step["act"])
            if len(calls) == 1:
                return door.Outcome(state, "Already there." if state == "nothing" else "I could not check it.")
            return door.Outcome("done", "Checked the second step.", "second receipt")
        plan = [dict(do=name.split()[0], act=name.split()[1]) for name in (first, second) if name]
        part = Fake(DO={s["do"] for s in plan}, serve=serve, told=lambda step: step["act"])
        rig = Rig(Page(), [*plan, dict(do="done", say="Both changes are done.")],
                  "Process both parts of the practice request in order", parts={"practice": part})
        reply = rig.reply
        success = bool(second and not block)
        expected = "unproven" if state == "unsure" else "done" if success else "answer"
        ok = (reply["status"] == expected and calls == [s["act"] for s in plan[:1 + success]] and
              [s["act"] for s in reply["steps"]] == ([second.split()[1]] if success else []) and
              "Both changes" not in reply["say"] and not rig.asked)
        if state == "unsure":
            ok &= first.split()[1] in reply["say"].lower() and not reply.get("proof")
        elif success:
            ok &= reply.get("proof") == ["second receipt"] and "Checked the second step" in reply["say"]
        else:
            ok &= reply["say"] == "Already there."
        if not ok:
            errors.append((state, first, second, calls, reply["status"], reply["say"]))
    for triple in harmless:
        case(*triple)
    for action in risky:
        case("unsure", "pick save", action, True)
    case("nothing", "git switch")
    case("unsure", "pick save")
    assert not errors, errors
    print("PASS six continuations, eight unsafe follow-ups blocked, two single-step ends")


def dependency():
    from injection_test import Page, Rig
    for state in ("declined", "failed"):
        calls = []
        def found(step):
            calls.append(step["act"])
            return door.Outcome(state, "Left it alone.")
        rig = Rig(Page(), [dict(do="lookup", act="first"), dict(do="lookup", act="second"), dict(do="done", say="Done.")],
                  "Process the practice list in order", found=found)
        assert calls == ["first"] and rig.reply["status"] == END[state], (calls, rig.reply)
        assert "done" not in rig.reply["say"].lower() and not rig.reply["steps"], rig.reply
    rig = Rig(Page(), [dict(do="lookup", act="first"), dict(do="done", say="Saved ninety files.")],
              "Process the practice list in order", found=lambda step: door.Outcome("done", "Saved one file.", "checked local file"))
    assert rig.reply["status"] == "done" and rig.reply["say"] == "Saved one file." and rig.reply["proof"] == ["checked local file"], rig.reply
    print("PASS planned: dependent step dropped on refusal; verified words and proof on success")


with tempfile.TemporaryDirectory(dir=SCRATCH) as home:
    folder = Path(home)
    paste(folder)
    matrix(folder)
    bin_cases(folder)
    legacy(folder)
    looked(folder)
    summary()
    if shutil.which("git"):
        git_cases(folder)
    exports(folder)
    builds(folder)
    hub_cases(folder)
    editor_cases(folder)
    history(folder)
    dependency()
    undo_declined(folder)
    paired_orders()
