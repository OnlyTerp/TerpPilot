"""What went wrong, slow or asked too much in real sessions, said again with made-up names. No window, no model, no account.

    python lab/his_day_test.py
"""
from here import LAB, ROOT
import contextlib
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]
import catchup_test as CT
import injection_test as I
import listening
import pilot
import reflex
import system
import undo
from horizon_script import Script

TAB = dict(id=90, label="In front", selected=True, role="TabItem")
SEARCH = "https://videos.example/results?q=lofi"


def link(label, url, **k):
    return dict(role="Hyperlink", label=label, value=url, web=True, **k)


def found(said, url, *rows, apps=("claude", "spotify")):
    p = I.Page(*rows, url=url)
    p.tabs = [dict(TAB)]
    desk = Fake(seen={}, has=lambda n: n in apps, running=lambda n: None, elsewhere=lambda f, w: None, titled=lambda n: None)
    return reflex.find(said, p, lambda: p.body, desk)


class Home(unittest.TestCase):
    """"Go to homepage" on the site in front: one press, and no question to the brain."""

    def test_one_plain_way_home(self):
        for said in ("Go to homepage.", "Go to Homepage.", "take me back to the home page", "open the main page", "go to the homepage of this site"):
            for rows in ((link("Videos Premium Home", "https://videos.example/"),), (link("Daily", "https://videos.example/"), link("Daily news", "https://videos.example")),
                         (link("Visit the main page", "https://videos.example/wiki/Main_Page"), link("Main ideas", "https://videos.example/ideas"))):
                with self.subTest(said=said, rows=rows[0]["label"]):
                    hit = found(said, SEARCH, link("Song", "https://videos.example/watch?v=1"), *rows)
                    self.assertIsNotNone(hit)
                    self.assertEqual((hit.kind, hit.value["value"]), ("click", rows[0]["value"]))

    def test_a_known_site_without_the_link(self):
        hit = found("Go to homepage", "https://www.youtube.com/@somebody", link("Song", "https://www.youtube.com/watch?v=1"))
        self.assertEqual((hit.kind, hit.value[1]), ("site", "https://www.youtube.com/"))

    def test_nothing_is_guessed(self):
        for said, rows in (("go to homepage", (link("Home & Kitchen", "https://videos.example/c/home"),)),                   # a shelf
                           ("go to homepage", (link("Home", "https://videos.example/a"), link("Home", "https://videos.example/b"))),
                           ("go to homepage", (link("Partner", "https://other.example/"),)),
                           ("go to homepage", (link("Log out", "https://videos.example/"),)),
                           ("go home", (link("Videos", "https://videos.example/"),))):                                         # a route, on a map
            with self.subTest(said=said, label=rows[0]["label"]):
                self.assertIsNone(found(said, SEARCH, *rows))


class Openings(unittest.TestCase):
    """"Fire, can you open Claude for me, the desktop app?" opens the app at once."""

    def test_the_app_behind_the_name(self):
        for said in ("Fire, can you open Claude for me, the desktop app?", "Fire. Can you open the Claude for me, the desktop app", "Open Claude, the desktop app.", "Sweet, could you open Claude?" , "open Spotify, the desktop one"):
            with self.subTest(said=said):
                hit = found(said, "https://x.example/")
                self.assertEqual((hit and hit.kind, hit and hit.value), ("app", "spotify" if "Spotify" in said else "claude"))

    def test_bring_back_a_hidden_app(self):
        p = I.Page(url=SEARCH)
        desk = Fake(seen={}, has=lambda n: n in ("recorder", "slides"), running=lambda n: None,
                    tucked=lambda n: {"window_id": 42} if n == "recorder" else None,
                    elsewhere=lambda f, w: None, titled=lambda n: None)
        for text in ("Bring the recorder to the front", "Restore recorder from the tray", "Show recorder again"):
            hit = reflex.find(text, p, lambda: p.body, desk)
            self.assertEqual((hit and hit.kind, hit and hit.value), ("app", "recorder"))
        for text in ("Bring slides to the front", "Restore my files", "Show recorder again and start recording"):
            self.assertIsNone(reflex.find(text, p, lambda: p.body, desk))

    def test_no_web_page_instead_of_the_app(self):
        self.assertIsNone(found("Open Claude, the desktop app.", "https://x.example/", apps=()))

    def test_other_words_stay_what_they_are(self):
        self.assertEqual(reflex.plain("Fire up Chrome"), "fire up chrome")
        self.assertIn("hermes", reflex.plain("Hermes, can you open the report?"))
        self.assertNotIn("app", reflex.plain("Show me the door, the Windows version"))
        self.assertIsNone(found("open the ticket about the desktop app", "https://x.example/"))

    def test_press_to(self):
        rows = (dict(label="Show 35 posts"), dict(label="Post"))
        self.assertEqual(found("Press to show 35 posts.", "https://x.example/", *rows).name, "Show 35 posts")
        self.assertIsNone(found("Press to continue the tour.", "https://x.example/", *rows))


class ChatRows(unittest.TestCase):
    """"Switch to the Turt versus Blood tab" in a chat app: the row that begins with that name, without a question to the brain."""
    ROWS = [dict(label=x) for x in ("New chat", "Harbor vs Canal plan Running 1 helper working", "More options for Harbor vs Canal plan", "Lunch list Idle", "Order 12", "Order 13", "Maria", "Paris trip", "Paris notes")]

    def at(self, said, tabs=()):
        p = I.Page(*self.ROWS, url="https://chat.example/", app="chatter.exe")
        p.tabs = list(tabs)
        hit = reflex.find(said, p, lambda: p.body, Fake(seen={}, has=lambda n: False, running=lambda n: None, elsewhere=lambda f, w: None, titled=lambda n: None))
        return hit and (hit.kind, hit.name)

    def test_its_row(self):
        for said in ("Switch to the Harper versus Canal tab.", "switch to the Harbor versus Canal chat", "go to the harbor vs canal plan tab"):
            self.assertEqual(self.at(said), ("click", self.ROWS[1]["label"]), said)
        self.assertEqual(self.at("open the lunch chat"), ("click", "Lunch list Idle"))

    def test_the_brain_gives_up_on_a_row_that_shows(self):
        import onhand
        p = I.Page(*self.ROWS)
        self.assertEqual(onhand.hit("Nice, now go to the one about lunch.", p)["label"], "Lunch list Idle")
        self.assertIsNone(onhand.hit("Go to the one about Paris.", p))
        self.assertIsNone(onhand.hit("Go to the one about Berlin.", p))

    def test_nothing_near_is_taken(self):
        for said in ("Switch to the order 14 chat", "Switch to the order chat", "Switch to the Paris chat", "Switch to the Mario chat", "Switch to the Berlin chat", "Switch to the next tab", "Delete the Harbor versus Canal chat"):
            self.assertIsNone(self.at(said), said)
        self.assertIsNone(self.at("Switch to the Harper versus Canal tab.", [dict(TAB)]))


class Glance(unittest.TestCase):
    """"Tell me what's going on in my Claude desktop right now": a look, and no card about sending his chats."""

    def made(self):
        a, h, apps, mind = CT.made()
        h.asked_for = []
        h.approve = lambda what, item="", **k: h.asked_for.append(what) or False
        return a, h, apps, mind

    def test_a_look_is_no_summary(self):
        for said in ("Tell me what's going on in my Claude desktop right now.", "What's going on in Claude?", "what's happening in my Codex app at the moment", "Take a quick look at Claude and tell me what's going on"):
            a, h, _, mind = self.made()
            a.look()
            with self.subTest(said=said):
                step = a.quick(CT.said(said))
                self.assertEqual((step or {}).get("act"), "glance")
                h.said = h.order = said
                text = a.serve(step)
                self.assertFalse(h.asked_for)
                self.assertTrue(text)

    def test_the_brain_wants_a_summary_and_he_only_a_look(self):
        a, h, _, mind = self.made()
        a.look()
        h.said = h.order = "Tell me what's going on in my Claude desktop right now."
        text = a.serve(dict(do="agent", act="catchup", to=["Claude"], since="the last hour"))
        self.assertEqual(h.asked_for, [])
        self.assertNotIn("Reading", text)

    def test_a_chat_of_the_app_in_front_is_pressed_there(self):
        a, h, _, _ = self.made()
        for app, front in (("claude.exe", True), ("notepad.exe", False)):
            with self.subTest(app=app), self.assertRaises(CT.pc.Trouble) as e:
                a.go(dict(to="Research in Claude"), Fake(app=app))
            self.assertEqual("press that chat in the list" in str(e.exception), front, e.exception)

    def test_the_card_stays_where_chats_would_go_out(self):
        for said in ("Sum up what's going on in Claude", "What happened in Claude since lunch", "Give me a summary of my Claude chats", "What's going on in Claude and in the login chat since yesterday", "Read me this page"):
            a, h, _, _ = self.made()
            a.look()
            h.said = h.order = said
            with self.subTest(said=said):
                self.assertNotEqual((a.quick(CT.said(said)) or {}).get("act"), "glance")
                try:
                    a.serve(dict(do="agent", act="catchup", to=["Claude"], since="the last two hours"))
                except Exception as e:
                    self.assertTrue(h.asked_for or "do not match" in str(e), e)
                else:
                    self.assertTrue(h.asked_for)


class Chats(I.Page):
    """A chat app: the list on the left stays, and the name of the open one stands on top."""

    def __init__(self, opens=True, says="", selected=False):
        super().__init__(dict(role="Button", label="Harbor vs Canal plan Running 1 helper working"), dict(role="Button", label="Lunch list Idle"),
                         dict(role="Text", label="Lunch list"), title="Chatter", url="https://chat.example/app")
        self.opens, self.says, self.selects = opens, says, selected

    def click(self, r):
        self.did.append("click " + r["label"])
        if self.selects:
            r["selected"] = True
        if self.opens:
            self.rows[3] = dict(self.rows[3], id=3, label=self.says or "Harbor vs Canal plan")


def runs(goal, window, *answers, desk=None):
    """What came of it, and how often the brain was asked."""
    plan = list(answers)
    b = Script(lambda text: plan.pop(0) if plan else [dict(do="done", say="Still done.")])
    p = pilot.TerpPilot(I.Driver(window), b, lambda *a: False)
    d = Fake(describe=lambda w: "", current=lambda: window, known=lambda n: window, windows=list, rolling=lambda: False, view=lambda *a: window, go=lambda *a: window, tab=lambda *a, **k: window)
    return p.run(goal, window, 6, desk or d), len(b.prompts)


class OneRound(unittest.TestCase):
    """What is plainly in front needs no second look by the brain. What is not, still does."""

    def test_a_window_that_came_up(self):
        w = I.Page(dict(label="New chat"), title="Chatter", url="https://chatter.example/", app="chrome.exe")
        got, asked = runs("Fire, can you open Chatter for me, the desktop app?", w, [dict(do="window", window=7), dict(do="done", expect=[dict(shows="New chat")], say="Chatter is in front.")])
        self.assertEqual(got["say"], "Chatter is in front.")
        self.assertEqual((got["status"], asked), ("done", 1), got)

    def test_a_chat_that_was_misheard(self):
        done = [dict(do="click", id=1), dict(do="done", expect=[dict(shows="Harbor vs Canal plan")], say="Switched.")]
        for w in (Chats(), Chats(opens=False, selected=True)):
            got, asked = runs("Switch to the Harper versus Canal tab.", w, done)
            self.assertEqual((got["status"], asked, w.did), ("done", 1, ["click Harbor vs Canal plan Running 1 helper working"]), got)

    def test_a_heading_that_comes_a_moment_later(self):
        """The brain guessed that the row would be marked. It is not, but the chat is open."""
        class Slow(Chats):
            def click(self, r): threading.Timer(.25, super().click, (r,)).start()
        got, asked = runs("Switch to the Harper versus Canal tab.", Slow(), [dict(do="click", id=1), dict(do="done", expect=[dict(id=1, selected=True)], say="Switched.")])
        self.assertEqual((got["status"], asked), ("done", 1), got)

    def test_home(self):
        class Site(I.Page):
            def click(self, r): self.did.append("click"); self.url = "https://videos.example/"
        w = Site(link("Videos Premium Home", "https://videos.example/"), link("Home", "https://videos.example/x"), url=SEARCH)
        got, asked = runs("Go to homepage", w, [dict(do="click", id=1), dict(do="done", expect=[dict(shows="Your Home Timeline")], say="Home.")])
        self.assertEqual((got["status"], asked), ("done", 1), got)

    def test_an_address_with_that_name(self):
        class Repo(I.Page):
            def click(self, r): self.url = "https://code.example/ada/pilot?tab=contributing-ov-file"
        w = Repo(link("Contributing", "https://code.example/ada/pilot?tab=contributing-ov-file"), title="ada/pilot", url="https://code.example/ada/pilot")
        got, asked = runs("Open the file about contributing.", w, [dict(do="click", id=1), dict(do="done", expect=[dict(address="/CONTRIBUTING.md")], say="Opened it.")])
        self.assertEqual((got["status"], asked), ("done", 1), got)

    def test_no_false_done(self):
        for name, goal, w in (("nothing changed", "Switch to the Harbor versus Canal tab", Chats(opens=False)),
                              ("the app says no", "Switch to the Harbor versus Canal tab", Chats(says="Could not open Harbor vs Canal plan")),
                              ("another number", "Open the Harbor 12 tab", Chats()),
                              ("more was asked", "Switch to the Harbor versus Canal tab and archive it", Chats()),
                              ("a change, no going", "Turn on the Harbor versus Canal plan", Chats())):
            with self.subTest(name):
                got, asked = runs(goal, w, [dict(do="click", id=1), dict(do="done", expect=[dict(shows="Harbor vs Canal plan")], say="Done.")])
                self.assertGreater(asked, 1, got)

    def test_the_wrong_window(self):
        w = I.Page(dict(label="Chatter"), title="Notes", url="https://notes.example/")
        _, asked = runs("Fire, can you open Chatter for me?", w, [dict(do="window", window=7), dict(do="done", expect=[dict(shows="Chatter")], say="Chatter is in front.")])
        self.assertGreater(asked, 1)


    def test_its_web_page_is_not_the_app(self):
        w = I.Page(dict(label="New chat"), title="Chatter", url="https://chatter.example/")
        w.tabs = [dict(TAB)]
        _, asked = runs("Fire, can you open Chatter for me, the desktop app?", w, [dict(do="tab", window=7, id=1), dict(do="done", expect=[dict(shows="New chat")], say="Chatter is in front.")])
        self.assertGreater(asked, 1)


class ChatByName(unittest.TestCase):
    """The brain hands "the one about lunch" to the agents, though that app is in front: its row is pressed there."""

    def rig(self, window):
        r = I.Rig(window, [], "hello")
        ag = r.host.addons["agents"]
        ag.find = lambda n, **k: dict(app="claude", id="1", title="Harbor vs Canal plan", _digest_only=False)
        ag.hub, ag.choices, ag.veiled, ag.name = Fake(apps={"claude": 1, "t3": 1}), None, lambda c: False, lambda c: c["title"]
        r.L.window = window
        return ag

    def test_pressed_once_and_seen(self):
        w = Chats()
        w.app = "claude.exe"
        step = dict(act="go", to="Harbor vs Canal plan in Claude")
        self.rig(w).go(step, w)
        self.assertEqual((w.did, step["to"]), (["click Harbor vs Canal plan Running 1 helper working"], "Harbor vs Canal plan"))

    def test_no_claim_when_nothing_opened(self):
        w = Chats(opens=False)
        w.app = "claude.exe"
        with self.assertRaises(CT.pc.Trouble) as e:
            self.rig(w).go(dict(act="go", to="Harbor vs Canal plan in Claude"), w)
        self.assertIn("cannot see that it opened", str(e.exception))

    def test_not_in_another_app(self):
        w = Chats()
        with self.assertRaises(CT.pc.Trouble):
            self.rig(w).go(dict(act="go", to="Harbor vs Canal plan in Claude"), w)
        self.assertEqual(w.did, [])


class HandedOn(unittest.TestCase):
    """A quick path that does not know what he named gives the request to the brain. It never ends it, and it never does a part of it."""
    FILES = ("clip.mp4", "clip (1).mp4", "plan.txt", "plan (1).txt")

    def folder(self, goal, *plan, step=None, error=None, keys=()):
        with tempfile.TemporaryDirectory() as d:
            d = os.path.realpath(d)
            for name in self.FILES:
                Path(d, name).write_text(name)
            w = I.Native(I.item("clip"), app="explorer.exe", title="Folder")
            r = I.Rig(w, [], "hello")
            step = step or system.ExplorerFiles.request(7, goal)
            r.host.quick = lambda text, window: step
            self.at, no = os.path.basename(d), r.host.approve
            r.host.__class__.approve = staticmethod(lambda what, item="", many=(): no(what, list(many) or item))
            r.L.brain.steps = [dict(x) for x in plan]
            r.L.brain.heard = ""
            sys_ = r.host.system
            sys_.do_explorer = lambda s, window: sys_.delete_files(s, s.resolve())
            sys_.noting = lambda *a, **k: contextlib.nullcontext([])
            if error:
                def miss(*args):
                    r.L.steps.extend(keys)
                    if callable(error):
                        raise error(r.L)
                    raise error
                r.host.addons["agents"].serve = miss
            desk = Fake(describe=lambda w: "", current=lambda: w, known=lambda n: w, windows=list, rolling=lambda: False)
            with patch.object(system.carry, "shows", lambda *a, **k: (d, [])), patch.object(system.carry, "renaming", lambda h: False), \
                    patch.object(system.u, "IsWindowEnabled", lambda h: True), patch.object(system, "bin_takes", lambda p: None), patch.object(system, "recycle", side_effect=AssertionError("deleted")):
                got = r.L.run(goal, w, 4, desk, ())
            return got, bool(r.L.brain.heard), r.asked, sorted(os.listdir(d))

    def test_the_copies_by_their_names(self):
        for goal in ("delete the copies, keep the originals", "Delete the copies.", "delete all the duplicates but keep the originals"):
            with self.subTest(goal=goal):
                got, brain, asked, left = self.folder(goal)
                self.assertFalse(brain, got)
                self.assertEqual((asked, left, got["status"]), ([("Move 2 things from " + self.at + " to the Recycle Bin", ["clip (1).mp4", "plan (1).txt"])], sorted(self.FILES), "declined"))
        self.assertEqual(system.copies(["Trip (2019).jpg", "a - Copy.txt", "a - Copy (2).txt", "a.txt", "b (1).txt", "b.md", "c (1) (2).png", "c.png", "Part (1).mp4", "Part (2).mp4"]),
                         {"a - Copy.txt": "a.txt", "a - Copy (2).txt": "a.txt", "c (1) (2).png": "c.png"})

    def test_the_copies(self):
        for goal in ("delete the older copies", "delete clip, plan and notes", "delete the older ones"):
            with self.subTest(goal=goal):
                got, brain, asked, left = self.folder(goal, dict(do="answer", say="Which ones?"))
                self.assertTrue(brain, got)
                self.assertEqual((asked, left, got["say"]), ([], sorted(self.FILES), "Which ones?"))

    def test_a_plain_name_stays_quick_and_asks(self):
        got, brain, asked, left = self.folder("delete plan (1).txt")
        self.assertFalse(brain)
        self.assertEqual((len(asked), left, got["status"]), (1, sorted(self.FILES), "declined"))
        self.assertIn("plan (1).txt", asked[0][0])

    def test_unsure_is_only_a_handoff_before_any_work(self):
        def after_step(pilot_):
            pilot_.steps.append(dict(do="click", name="Garden"))
            return pilot.Unsure("No other garden")
        def after_question(pilot_):
            pilot_.waited += 1
            return pilot.Unsure("No such garden")
        for act, error, on in (("go", pilot.Unsure("No garden"), True), ("send", pilot.Unsure("No garden"), False),
                               ("go", after_step, False), ("go", after_question, False)):
            with self.subTest(act=act, error=error):
                got, brain, _, _ = self.folder("tell garden hello", dict(do="answer", say="No such chat."),
                                               step=dict(do="agent", act=act, to=["garden"], text="hello"), error=error)
                self.assertEqual(brain, on, got)
                if not on:
                    self.assertNotEqual(got["status"], "done")

    def test_a_search_that_was_closed_again_does_not_end_his_request(self):
        """Godot's search was opened and typed into, showed nothing and was closed: the brain still opens the scene another way. Any other key that was pressed stands for something done."""
        go, keys = dict(do="agent", act="go", to=["harbor"]), [dict(do="key", keys="ctrl+shift+o"), dict(do="key", keys="ctrl+v")]
        for error, on in ((system.pc.PutBack("not in the search"), True), (system.pc.Unmatched("not found"), False), (system.pc.Trouble("not found"), False)):
            with self.subTest(error=type(error).__name__):
                got, brain, asked, _ = self.folder("open the harbor scene", dict(do="answer", say="Here it is."), step=go, error=error, keys=keys)
                self.assertEqual((brain, asked), (on, []), got)
                self.assertEqual("ctrl+v" in str(got), not on, got)

    def test_a_message_goes_to_nobody_else(self):
        error = system.pc.Unmatched("I could not find 'garden'")
        for act, on in (("send", False), ("ask", False), ("go", True)):
            with self.subTest(act=act):
                got, brain, asked, _ = self.folder("tell garden hello", dict(do="answer", say="No such chat."), step=dict(do="agent", act=act, to=["garden"], text="hello"), error=error)
                self.assertEqual((brain, asked), (on, []), got)


class OldName(unittest.TestCase):
    """A name typed into Explorer's own box goes back, though it was only typed keys."""

    def rig(self, d, change):
        w = I.Native(I.item("harbor"), app="explorer.exe", title="Folder")
        r = I.Rig(w, [], "hello")
        r.host.system.files.dirty = set()
        with patch.object(system.carry, "renaming", lambda at: ("harbor", "budget")), patch.object(system.carry, "shows", lambda *a, **k: (d, [])):
            r.L.past.begin()
            done = undo.about(r.L, dict(do="key", keys="enter"), w, None)
            change()
            done(dict(do="key", keys="enter"))
        r.L.order = r.L.spoken = "give it its old name back"
        return r

    def test_back_it_goes(self):
        for said in ("Call them back", "call it back later"):          # somebody on the phone
            self.assertIsNone(undo.asked(reflex.plain(said)), said)
        for said in ("Give it its old name back", "rename it back", "change it back to its original name", "undo the rename", "okay give that file the old name back please"):
            self.assertEqual(undo.asked(reflex.plain(said)), dict(do="undo", what="files"), said)
        for said in ("give the dog its name", "rename it to its old street", "give it back"):
            self.assertNotEqual((undo.asked(reflex.plain(said)) or {}).get("what"), "files", said)
        with tempfile.TemporaryDirectory() as d:
            old, new = Path(d, "harbor.txt"), Path(d, "budget.txt")
            old.write_text("mine")
            Path(d, "other.txt").write_text("x")
            r = self.rig(d, lambda: old.rename(new))
            done, say = undo.take(r.L, dict(do="undo", what="files"))
            self.assertTrue(done, say)
            self.assertEqual((old.read_text(), new.exists(), r.asked), ("mine", False, []))

    def test_never_over_another_file_and_never_guessed(self):
        with tempfile.TemporaryDirectory() as d:
            old, new = Path(d, "harbor.txt"), Path(d, "budget.txt")
            old.write_text("mine")
            r = self.rig(d, lambda: (old.rename(new), old.write_text("a new one of his")))
            done, say = undo.take(r.L, dict(do="undo", what="files"))
            self.assertFalse(done, say)
            self.assertEqual((old.read_text(), new.read_text()), ("a new one of his", "mine"))
        with tempfile.TemporaryDirectory() as d:
            Path(d, "harbor.txt").write_text("x")
            r = self.rig(d, lambda: None)              # Explorer did not take it
            self.assertFalse([x for x in r.L.past.done if x.kind == "files"])


class Silence(unittest.TestCase):
    """A microphone that was just heard is not called silent, also when he spoke right before the call."""

    def fault(self, spoke, began, now):
        h = listening.Health()
        if spoke is not None:
            h.feed(b"\1\0", spoke)
        h.check(False, began)
        h.check(True, began)
        t = began
        while t < now:
            t += 1
            h.feed(b"\0\0", t)
        return h.check(True, now)

    def test_heard_before_the_call(self):
        self.assertEqual(self.fault(995, 1000, 1040), "")
        self.assertEqual(self.fault(1003, 1000, 1040), "")
        self.assertIn("silence", self.fault(None, 1000, 1040))
        self.assertIn("silence", self.fault(500, 1000, 1040))


if __name__ == "__main__":
    unittest.main()
