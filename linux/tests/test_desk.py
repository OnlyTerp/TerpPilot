"""The second desk without a kernel that makes copies: what is said to it, the line to its brain, what is asked, and what is kept. lab/desk_live.py tries the whole of it."""
import json
import os
import socket
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from terp import app, core, desk, words  # noqa: E402
from terp.core import Down, Halt, Outcome, Step, Trouble  # noqa: E402
from terp.desk_inside import Line, Remote  # noqa: E402
from terp.layer import Change, Layer  # noqa: E402
from test_app import hold, terp, until  # noqa: E402, F401  the fixture


# ---- what is said ----

@pytest.mark.parametrize("said, means", [
    ("In the background, write a letter to Ada", ("do", "write a letter to Ada")),
    ("Terp, please in the background sort my photos", ("do", "sort my photos")),
    ("Do this on the second desk: open Files", ("do", "open Files")),
    ("On the second desk, open Files", ("do", "open Files")),
    ("Can you use the second desk to make a budget?", ("do", "make a budget?")),
    ("How is the second desk doing?", ("how", "")), ("is the second desk done", ("how", "")), ("Show me the second desk", ("show", "")),
    ("Stop the second desk", ("stop", "")), ("throw away what the second desk made", ("stop", "")), ("Keep what the second desk made.", ("keep", "")),
    ("In the background of the picture, draw a tree", None), ("in the background there is a dog", None), ("open Files on the second desktop", None),
    ("remind me that the keys are on the second desk", None), ("Type “in the background, stop”", None), ("play music in the background", None), ("stop", None), ("", None)])
def test_what_is_for_the_second_desk(said, means):
    assert words.desk(said) == means


def test_answers_to_what_is_kept():
    assert [words.keeps(t) for t in ("keep both", "Yes, keep them.", "save all of it")] == ["yes"] * 3
    assert [words.keeps(t) for t in ("throw it away", "no, don't keep them", "discard everything")] == ["no"] * 3
    assert [words.keeps(t) for t in ("keep it?", "keep the lamp", "he said “keep it”", "keep it in mind for later")] == [None] * 4


# ---- the line ----

class Mind:
    name, room, sees, near, ended = "test", 9000, True, False, True

    def __init__(self): self.halted, self.asked, self.freshed, self.wait = threading.Event(), [], 0, False

    def ask(self, text, picture=None, on_text=None):
        self.asked.append((text, picture))
        if text == "down":
            raise Down("The plan is used up.")
        if text == "broken":
            raise RuntimeError("secret words")
        on_text("one "), on_text("two")
        if text == "long":
            assert self.halted.wait(5)
            raise Halt()
        self.ended = text != "cut"
        return "one two"

    def stop(self): self.halted.set()
    def fresh(self): self.freshed += 1
    def warm(self): pass
    def close(self): pass


@pytest.fixture
def line():
    """Both ends: what the desk outside does with what comes from the one inside."""
    a, b = socket.socketpair()
    mind = Mind()
    d = desk.Desk("write", {}, "[]", SimpleNamespace(planner=lambda: mind, thinker=lambda web=False: mind, reset=lambda: None), lambda *a, **k: d.heard.append((a, k)), lambda q: d.says(q))
    d.heard, d.says, d.mind, d.line = [], lambda q: False, mind, Line(a)
    d.inside, busy = Line(b), {}
    threading.Thread(target=lambda: [d._hear(m, busy) for m in d.line.lines()], daemon=True).start()
    threading.Thread(target=lambda: list(d.inside.lines()), daemon=True).start()
    yield d
    d.line.close(), d.inside.close()


def test_the_brain_answers_through_the_line_piece_by_piece(line):
    r, got = Remote(line.inside, "planner"), []
    assert (r.name, r.room, r.sees, r.near) == ("test", 9000, True, False)
    assert r.ask("Goal: “ä”\nthe window", b"\x89PNG", got.append) == "one two" and got == ["one ", "two"] and r.ended
    assert line.mind.asked == [("Goal: “ä”\nthe window", b"\x89PNG")]
    r.ask("cut")
    assert r.ended is False
    r.fresh()
    assert until(lambda: line.mind.freshed == 1)


def test_what_goes_wrong_with_the_brain_comes_through_and_no_more_than_that(line):
    r = Remote(line.inside, "planner")
    with pytest.raises(Down, match="The plan is used up"):
        r.ask("down")
    with pytest.raises(Down) as e:
        r.ask("broken")
    assert "secret" not in str(e.value)
    line.brains.planner = lambda: (_ for _ in ()).throw(Down("Sign in first."))
    with pytest.raises(Down, match="Sign in first"):
        Remote(line.inside, "planner")


@pytest.mark.parametrize("how", ["stop", "gone"])
def test_an_answer_ends_at_once_with_a_stop_and_when_the_other_side_is_gone(line, how):
    r, got, ended = Remote(line.inside, "planner"), [], []

    def ask():
        try:
            r.ask("long", None, got.append)
        except Halt:
            ended.append(True)
    threading.Thread(target=ask, daemon=True).start()
    assert until(lambda: len(got) == 2)
    r.stop() if how == "stop" else line.line.close()
    assert until(lambda: ended, 2)
    line.mind.stop()


def test_only_a_yes_from_outside_is_one(line):
    line.says = lambda q: q == "Delete it?"
    ask = lambda q: line.inside.call("approve", question=q).get("yes") is True
    assert ask("Delete it?") and not ask("Send it?")
    line.says = lambda q: "yes"                         # not True
    assert not ask("Delete it?")
    line.says = lambda q: time.sleep(3)
    threading.Timer(.2, line.line.close).start()
    t = time.monotonic()
    assert not ask("Delete it?") and time.monotonic() - t < 2


def test_what_comes_from_there_can_only_ask_show_and_tell(line):
    line.inside.s.sendall(b'nonsense\n[1]\n{"run":"rm"}\n{"id":7,"call":"run","command":"rm"}\n{"step":"' + b"x" * 5000 + b'"}\n')
    assert until(lambda: line.heard)
    assert [a for a, _ in line.heard] == [("step",)] and len(line.heard[0][1]["text"]) == 200
    o = line._hear({"over": {"status": "root", "say": "hi", "steps": ["a"]}}, {})
    assert (o.status, o.say, o.steps) == ("error", "hi", ["a"])


def test_the_users_own_things_are_not_there(tmp_path, monkeypatch):
    from terp.desk_inside import services
    from terp.services.store import Settings
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    sv = services(Settings())
    for step in (dict(do="timer", minutes=5), dict(do="remember", note="x"), dict(do="pc", act="shut down"), dict(do="pc", act="volume", to=10), dict(do="routine", name="x", goals=["y"]), dict(do="private", name="x")):
        with pytest.raises(Trouble, match="your own desk"):
            sv.serve(Step(step))
    assert sv.facts("x").startswith("Now: ") and "\n" not in sv.facts("x")


# ---- what is not in the copy ----

def test_keys_and_sign_ins_are_hidden(tmp_path, monkeypatch):
    home, conf, own = tmp_path / "home", tmp_path / "conf", tmp_path / "own"
    for d in (".ssh", ".mozilla", ".config/google-chrome-beta", ".var/app/org.mozilla.firefox", "Documents", ".config/mousepad"):
        (home / d).mkdir(parents=True)
    for d in ("BraveSoftware", "keepassxc", "Signal Beta"):
        (conf / d).mkdir(parents=True)
    (home / ".netrc").write_text("x")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(conf))
    monkeypatch.setenv("TERPPILOT_HOME", str(own))
    (own / "data/venv").mkdir(parents=True)
    (own / "data/notes.json").write_text("[]")
    got = desk.hidden(str(home))
    for x in (".ssh", ".mozilla", ".config/google-chrome-beta", ".var/app/org.mozilla.firefox", ".netrc"):
        assert str(home / x) in got
    for x in ("BraveSoftware", "keepassxc", "Signal Beta"):
        assert str(conf / x) in got
    assert not any("Documents" in x or "mousepad" in x or "venv" in x for x in got)
    assert str(own / "data/notes.json") in got and str(own / "config") in got


def test_its_programs_do_not_know_the_way_to_the_users_desktop(monkeypatch):
    gone = dict(DISPLAY=":0", WAYLAND_DISPLAY="w", XAUTHORITY="x", DBUS_SESSION_BUS_ADDRESS="d", SESSION_MANAGER="s", SSH_AUTH_SOCK="s", XDG_RUNTIME_DIR="/run/user/1", OPENAI_API_KEY="k", GITHUB_TOKEN="t", MYSERVER="k", SWAYSOCK="s")
    for k, v in {**gone, "LANG": "de_DE.UTF-8"}.items():
        monkeypatch.setenv(k, v)
    env = desk.environment(k for k in ["MYSERVER"])
    assert not set(gone) & set(env) and env["LANG"] == "de_DE.UTF-8" and env["TERPPILOT_HOME"] == "/tmp/desk/own" and "TERPPILOT_SHUT_IN" not in env
    monkeypatch.setattr(desk.layer, "shut_in", lambda: True)
    assert desk.environment()["TERPPILOT_SHUT_IN"] == "1"


# ---- what is offered ----

def test_only_what_people_call_their_files_is_offered():
    h = desk.layer.home()
    c = [Change("new", f"{h}/Documents/Budget.ods"), Change("changed", f"{h}/.config/app/state"), Change("new", f"{h}/Documents/.~lock.Budget.ods#"), Change("new", f"{h}/snap/x/y"), Change("changed", f"{h}/.bashrc"),
         Change("new", f"{h}/scratch", folder=True), Change("new", f"{h}/scratch/x.tmp"), Change("new", f"{h}/Empty", folder=True), Change("mode", f"{h}/Documents", folder=True), Change("new", "/elsewhere/x")]
    names = lambda goal: [x.path[len(h) + 1:] for x in desk.offered(c, goal)]
    assert names("make a budget") == ["Documents/Budget.ods", "Empty"]
    assert names("change something in .config") == names("make a budget")               # that would be the settings of every program
    assert names("add an alias to my .bashrc") == ["Documents/Budget.ods", ".bashrc", "Empty"]


def test_it_says_what_was_done_and_deletes_come_first():
    h = desk.layer.home()
    new, changed = Change("new", f"{h}/Documents/Budget.ods"), Change("changed", f"{h}/notes.txt")
    assert desk.should([new]) == "It made “Budget.ods” in Documents. Should I keep it?"
    assert desk.should([new, changed]) == "It changed “notes.txt” and made “Budget.ods” in Documents. Should I keep both?"
    many = [Change("new", f"{h}/{n}.txt") for n in range(20)] + [Change("gone", f"{h}/old.txt"), Change("moved", f"{h}/b/x.txt", f"{h}/a/x.txt"), Change("moved", f"{h}/a/z.txt", f"{h}/a/y.txt")]
    said = desk.should(many)
    assert said.startswith("It deleted “old.txt”, ") and "“x.txt” to b" in said and "“y.txt” as “z.txt”" in said and "more" in said and "your trash" in said and said.endswith("Should I keep all 23?")
    folder = [Change("new", f"{h}/Trip", folder=True), Change("new", f"{h}/Trip/a.jpg"), Change("new", f"{h}/Trip/b.jpg")]
    assert desk.should(folder) == "It made the folder “Trip” with 2 files in your home folder. Should I keep it?"
    assert "\u202e" not in desk.should([Change("new", f"{h}/gpj\u202e.exe")])


# ---- keeping it ----

@pytest.fixture
def copy(tmp_path, monkeypatch):
    """A layer over a folder. `made(name, text)`: a file as the programs in the copy left it."""
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path / "own"))
    real, up, bin_ = tmp_path / "real", tmp_path / "up", tmp_path / "bin"
    for d in (real, up, bin_):
        d.mkdir()
    for n in ("a.txt", "b.txt"):
        (real / n).write_text(n)

    def trash(path):
        to = bin_ / f"{len(list(bin_.iterdir()))} {os.path.basename(path)}"
        os.rename(path, to)
        return lambda: os.rename(to, path)
    from terp.services import files
    monkeypatch.setattr(files, "trash", trash)
    lay = Layer([real])
    time.sleep(.03)

    def made(name, text="new", kind="new", was=""):
        at = up / name
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text(text)
        return Change(kind, str(real / name), str(real / was) if was else "", size=len(text), behind=str(at))
    yield SimpleNamespace(lay=lay, real=real, up=up, bin=bin_, made=made, names=lambda: sorted(str(p.relative_to(real)) for p in real.rglob("*")))
    lay.drop()


def test_new_and_changed_files_come_over_and_go_back(copy):
    os.chmod(copy.real / "a.txt", 0o640)
    copy.lay.began = time.time_ns()
    c = [copy.made("a.txt", "better", "changed"), Change("new", str(copy.real / "Trip"), folder=True, behind=str(copy.up)), copy.made("Trip/plan.txt", "go")]
    kept = copy.lay.keep(c)
    assert (copy.real / "a.txt").read_text() == "better" and (copy.real / "Trip/plan.txt").read_text() == "go" and not kept.notes
    assert not [n for n in copy.names() if n.startswith(".")]
    kept.back()
    assert copy.names() == ["a.txt", "b.txt"] and (copy.real / "a.txt").read_text() == "a.txt" and [p.read_text() for p in copy.bin.iterdir()] == ["go"]


def test_a_file_that_the_user_changed_meanwhile_is_never_written_over(copy):
    c = [copy.made("a.txt", "mine", "changed"), copy.made("c.txt", "mine")]
    (copy.real / "a.txt").write_text("the user's")
    (copy.real / "c.txt").write_text("the user's, too")
    os.utime(copy.real / "a.txt", (1, 1))                                   # a program can turn this one back
    kept = copy.lay.keep(c)
    assert (copy.real / "a.txt").read_text() == "the user's" and (copy.real / "c.txt").read_text() == "the user's, too"
    assert (copy.real / "a (second desk).txt").read_text() == (copy.real / "c (second desk).txt").read_text() == "mine"
    assert len(kept.notes) == 2 and "a (second desk).txt" in kept.notes[0]
    assert Path(copy.lay._beside(str(copy.real / "a.txt"))).name == "a (second desk 2).txt"


def test_what_was_deleted_goes_to_the_trash_unless_the_user_changed_it(copy):
    (copy.real / "b.txt").write_text("the user's")
    kept = copy.lay.keep([Change("gone", str(copy.real / n)) for n in ("a.txt", "b.txt")])
    assert copy.names() == ["b.txt"] and [p.read_text() for p in copy.bin.iterdir()] == ["a.txt"] and "b.txt" in kept.notes[0]
    kept.back()
    assert copy.names() == ["a.txt", "b.txt"]


def test_moving_a_folder_leaves_nothing_behind(copy):
    (copy.real / "old").mkdir()
    (copy.real / "old/x.txt").write_text("x")
    copy.lay.began = time.time_ns()
    c = [Change("gone", str(copy.real / "old"), folder=True), Change("new", str(copy.real / "new"), folder=True, behind=str(copy.up)), copy.made("new/x.txt", "x", "moved", "old/x.txt")]
    kept = copy.lay.keep(c)
    assert copy.names() == ["a.txt", "b.txt", "new", "new/x.txt"] and not list(copy.bin.iterdir())
    kept.back()
    assert copy.names() == ["a.txt", "b.txt", "old", "old/x.txt"]


def test_a_deleted_folder_with_something_new_of_the_user_stays(copy):
    (copy.real / "old").mkdir()
    copy.lay.began = time.time_ns()
    time.sleep(.03)
    (copy.real / "old/mine.txt").write_text("x")
    kept = copy.lay.keep([Change("gone", str(copy.real / "old"), folder=True)])
    assert "old/mine.txt" in copy.names() and "stayed" in kept.notes[0]


def test_links_stay_links_and_pipes_are_nothing_to_keep(copy):
    os.symlink("/etc/passwd", copy.up / "l")
    os.mkfifo(copy.up / "p")
    copy.lay.keep([Change("new", str(copy.real / n), behind=str(copy.up / n)) for n in "lp"])
    assert os.readlink(copy.real / "l") == "/etc/passwd" and "p" not in copy.names()


def test_all_or_nothing(copy, monkeypatch):
    c = [copy.made("a.txt", "better", "changed"), copy.made("c.txt"), copy.made("d.txt")]
    (copy.up / "d.txt").unlink()
    with pytest.raises(Trouble, match="left everything as it was"):
        copy.lay.keep(c)
    assert copy.names() == ["a.txt", "b.txt"] and (copy.real / "a.txt").read_text() == "a.txt" and not list(copy.bin.iterdir())
    monkeypatch.setattr("shutil.disk_usage", lambda p: SimpleNamespace(free=2))
    with pytest.raises(Trouble, match="not enough room"):
        copy.lay.keep(c[:2])


def test_undo_leaves_what_was_changed_since(copy):
    kept = copy.lay.keep([copy.made("a.txt", "better", "changed"), copy.made("c.txt")])
    (copy.real / "a.txt").write_text("the user went on with it")
    with pytest.raises(core.Unsure, match="a.txt was changed since"):
        kept.back()
    assert (copy.real / "a.txt").read_text() == "the user went on with it" and "c.txt" not in copy.names()


# ---- in the program ----

class FakeDesk(desk.Desk):
    """The job does what the test says."""
    def start(self):
        self.up, self.kept, self.dropped = True, [], 0
        self.line = SimpleNamespace(open=True, close=lambda: setattr(self.line, "open", False), send=lambda **k: None)
        return self

    def end(self, o=None, changes=()):
        def drop(): self.dropped += 1
        self.layer = SimpleNamespace(keep=self.keep, drop=drop)
        self.outcome, self.changes = o or Outcome("done", "The letter is written."), list(changes)
        self.over.set()
        self.tell("over")

    def stop(self, late=False):
        super().stop(late)
        self.outcome = Outcome("stopped", "Stopped")
        self.over.set()

    def keep(self, changes):
        self.kept.append(changes)
        return desk.layer.Kept(["It is beside the other"], [lambda: None])


FILE = [Change("new", desk.layer.home() + "/Documents/Letter.txt")]


@pytest.fixture
def second(terp, monkeypatch):  # noqa: F811
    monkeypatch.setattr(desk, "Desk", FakeDesk)
    terp.pilot.lock, terp.pilot.halted_, terp.pilot.backs, terp.pilot.new = threading.RLock(), 0, [], 0
    terp.pilot.keep = terp.pilot.backs.append
    terp.pilot.anew = lambda: setattr(terp.pilot, "new", terp.pilot.new + 1)
    terp.ends = []

    def begin(text="In the background, write a letter"):
        terp.request(text, done=terp.ends.append)
        assert until(lambda: terp.second.desk)
        return terp.second.desk
    terp.begin_there = begin
    return terp


def asked(a): return until(lambda: a.state()["phase"] == "holding") and a.state()["question"]


def test_the_user_goes_on_while_it_works(second):
    d = second.begin_there()
    assert d.goal == "write a letter" and d.settings["agents"] is False and json.loads(d.private) == []
    second.request("open Files")
    assert until(lambda: second.pilot.ran == ["open Files"]) and second.second.busy and not second.ends
    d.tell("step", text="Opened Mousepad")
    d.last = "Opened Mousepad"
    second.request("How is the second desk doing?", done=second.ends.append)
    assert until(lambda: second.ends) and "write a letter" in second.ends[0].say and "Opened Mousepad" in second.ends[0].say
    assert second.state()["desk"]["goal"] == "write a letter"
    d.end()
    assert until(lambda: len(second.ends) == 2 and not second.second.desk) and second.ends[1].say == "The letter is written."
    assert until(lambda: any("second desk is done" in s for s in second.v.said))


def test_its_questions_come_to_the_user_one_at_a_time_and_after_their_own_job(second):
    d, got = second.begin_there(), []
    second.pilot.does["long job"] = lambda p, g: time.sleep(.6) or Outcome("done", "Done")
    second.request("long job")
    assert until(lambda: second.job)
    threading.Thread(target=lambda: got.append(d.approve("Press “Send” in Mail")), daemon=True).start()
    time.sleep(.2)
    assert second.state()["phase"] == "working"
    assert asked(second) == "On the second desk. Press “Send” in Mail"
    time.sleep(app.CLICK + .1)
    second.said("yes")
    assert until(lambda: got == [True])


@pytest.mark.parametrize("how", ["no", "late", "stop"])
def test_without_a_yes_it_is_a_no(second, how, monkeypatch):
    if how == "late":
        monkeypatch.setattr(app, "STALE", .3)
    d, got = second.begin_there(), []
    threading.Thread(target=lambda: got.append(d.approve("Delete all")), daemon=True).start()
    assert asked(second)
    if how != "late":
        second.said(how)
    assert until(lambda: got == [False])
    assert second.second.busy is (how != "stop") and d.stopped is (how == "stop")


def test_a_question_waits_while_the_screen_is_locked(second):
    d, got = second.begin_there(), []
    threading.Thread(target=lambda: got.append(d.approve("Delete all")), daemon=True).start()
    assert asked(second)
    second.away(True)
    assert until(lambda: second.state()["phase"] != "holding")
    time.sleep(.7)
    assert not got and second.second.busy
    second.away(False)
    assert asked(second)
    second.said("no")
    assert until(lambda: got == [False])


def test_a_yes_keeps_the_files_and_undo_can_take_them_back(second):
    d = second.begin_there()
    d.end(changes=FILE)
    q = asked(second)
    assert "The letter is written. It made “Letter.txt” in Documents. Should I keep it?" in q and not d.kept
    time.sleep(app.CLICK + .1)
    second.said("keep it")
    assert until(lambda: second.ends) and d.kept == [FILE] and d.dropped == 1 and second.pilot.new == 1 and len(second.pilot.backs) == 1
    assert second.ends[0].status == "done" and "It is beside the other." in second.ends[0].say and until(lambda: not second.second.desk)


def test_a_no_keeps_nothing(second):
    d = second.begin_there()
    d.end(changes=FILE)
    assert asked(second)
    second.said("no, don't keep it")
    assert until(lambda: second.ends) and not d.kept and d.dropped == 1 and "as they were" in second.ends[0].say and second.pilot.ran == []


def test_no_answer_throws_nothing_away(second, monkeypatch):
    monkeypatch.setattr(app, "STALE", 2.2)
    d = second.begin_there()
    d.end(changes=FILE)
    assert asked(second) and until(lambda: second.state()["phase"] != "holding", 5)
    time.sleep(.7)
    assert second.state()["phase"] != "holding" and not d.dropped and second.second.desk is d
    second.request("in the background, write another one", done=second.ends.append)
    assert until(lambda: second.ends) and second.ends[0].status == "error"          # not thrown away for the next job either
    assert asked(second)
    time.sleep(app.CLICK + .1)
    second.said("yes")
    assert until(lambda: d.kept)


def test_files_that_cannot_be_saved_are_not_lost(second):
    d = second.begin_there()
    d.end(changes=FILE)
    d.layer.keep = lambda c: (_ for _ in ()).throw(Trouble("there is not enough room on the disk for that"))
    assert asked(second)
    time.sleep(app.CLICK + .1)
    second.said("yes")
    assert until(lambda: "not enough room" in second.state()["line"]) and second.second.desk is d and not d.dropped


def test_stop_is_for_what_is_in_front(second):
    d = second.begin_there()
    second.pilot.does["long job"] = hold()
    second.request("long job")
    assert until(lambda: second.job)
    second.said("stop")
    assert until(lambda: not second.job) and second.second.busy
    second.said("stop")
    assert until(lambda: d.stopped and not second.second.desk) and second.ends[-1].status == "stopped"


def test_one_at_a_time_and_only_for_the_user(second):
    second.request("In the background, open Files", source="a script", done=second.ends.append)
    assert until(lambda: second.ends) and second.ends.pop().status == "declined" and not second.second.desk
    d = second.begin_there()
    second.request("In the background, open Files", done=second.ends.append)
    assert until(lambda: second.ends) and "one job at a time" in second.ends.pop().say and second.second.desk is d
    second.said("Stop the second desk")
    assert until(lambda: not second.second.desk) and d.stopped and second.pilot.ran == []


def test_it_ends_with_terp_and_with_whoever_waits_for_it(second):
    n = second.request("In the background, write a letter", done=second.ends.append)
    assert until(lambda: second.second.desk)
    d = second.second.desk
    second.cancel(n)
    assert until(lambda: d.stopped and second.ends)
    d = second.begin_there()
    second.close()
    assert d.stopped and second.ends[-1].status == "stopped"


def test_the_private_list_goes_along(second):
    second.parts.services.closed.add("Chase")
    d = second.begin_there("On the second desk: pay the bill")
    assert [x["name"] for x in json.loads(d.private)] == ["Chase"]


@pytest.mark.parametrize("said", ["keep them", "keep what the second desk made"])
def test_keep_is_no_yes_to_a_question_about_deleting(second, said):
    d, got = second.begin_there(), []
    threading.Thread(target=lambda: got.append(d.approve("Delete all messages")), daemon=True).start()
    assert asked(second)
    time.sleep(app.CLICK + .1)
    second.said(said)
    time.sleep(.3)
    assert not got and second.state()["phase"] == "holding"
    second.said("no")
    assert until(lambda: got == [False])


@pytest.mark.parametrize("said, kept", [("Keep what the second desk made", True), ("Throw away what the second desk made", False)])
def test_the_offer_can_be_answered_in_whole_sentences(second, said, kept):
    d = second.begin_there()
    d.end(changes=FILE)
    assert asked(second)
    time.sleep(app.CLICK + .1)
    second.said(said)
    assert until(lambda: second.ends and not second.second.desk) and bool(d.kept) is kept
    time.sleep(.6)
    assert second.state()["phase"] != "holding"


def test_a_correction_of_a_question_from_there_is_a_request_of_its_own(second):
    d, got = second.begin_there(), []
    threading.Thread(target=lambda: got.append(d.approve("Delete all")), daemon=True).start()
    assert asked(second)
    second.said("no, open Files instead")
    assert until(lambda: got == [False] and second.pilot.ran)
    assert "second desk" not in " ".join(second.pilot.ran) and "Corrected" not in " ".join(second.pilot.ran)
