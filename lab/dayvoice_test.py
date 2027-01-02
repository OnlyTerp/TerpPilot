"""Things of one working day that went wrong: a question with every window made small, "forget that" after a note, "bring Chrome back" with five of them, "go to that one" after a comparison,
and a check for one sentence of the text that was just written.

    python lab/dayvoice_test.py        no model, no window, no sound. Seconds
"""
import time
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch

import horizon_test as rig
import request_window_test as window
from horizon_test import app, pilot
import desktop, manyeyes, native, reflex, undo


class EveryWindowSmall(unittest.TestCase):
    """The driver's pointer lies in front then. It is no window, so none "was closed"."""
    setUp, submit, begin, until, leave, closed = (getattr(window.RequestWindow, n) for n in ("setUp", "submit", "begin", "until", "leave", "closed"))
    POINTER = 66

    def plan(self, prompt):
        """The brain that looked at this on the day asked for a longer thought about "the window"."""
        return [dict(do="think", needs="window")]

    def small(self, *hwnds):
        app.native.u.IsIconic.side_effect = lambda at: getattr(at, "value", at) in hwnds
        app.native.u.GetWindowLongW.side_effect = lambda at, n: 0x08000000 if getattr(at, "value", at) == self.POINTER else 0
        self.s.desktop.current = lambda: None
        self.s.think = lambda *a, **k: "Everything is minimized."
        self.windows[self.POINTER] = Fake(at=dict(window_id=self.POINTER, pid=1))        # Windows knows it, and the list of windows does not
        self.s.desktop.known = lambda hwnd: None if hwnd == self.POINTER else self.windows.get(hwnd)

    def answered(self, result):
        self.assertEqual((result["status"], result["say"]), ("answer", "Everything is minimized."), result)

    def test_typed_with_the_pointer_in_front(self):
        self.small(7, 8)
        app.native.u.GetForegroundWindow.return_value = self.POINTER
        self.server.works_in()
        self.answered(self.submit("Tell me about my screen."))

    def test_typed_after_the_window_was_made_small(self):
        self.small(7, 8)                        # the box was open already
        self.answered(self.submit("Tell me about my screen."))

    def test_said_with_the_pointer_in_front(self):
        self.small(7, 8)
        self.s.desktop.front = self.POINTER
        self.leave = lambda: None
        self.answered(self.submit("Tell me about my screen.", spoken=True))

    def test_the_pointer_over_his_window_is_still_his_window(self):
        self.small(8)
        self.s.desktop.front = 7
        app.native.u.GetForegroundWindow.return_value = self.POINTER
        self.server.works_in()
        self.assertEqual(self.server.origin, (7, 1))


class LastUsed(unittest.TestCase):
    """Five Chrome windows, all small. Windows gives them in any order."""
    def setUp(self):
        self.rows = {n: dict(window_id=n, pid=1, title=f"Page {n} - Google Chrome", app_name="chrome.exe", minimized=True, is_on_screen=False, z_index=n, bounds=dict(width=900)) for n in range(1, 6)}
        self.rows[9] = dict(window_id=9, pid=2, title="notes.txt - Notepad", app_name="notepad.exe", minimized=True, is_on_screen=False, z_index=9, bounds=dict(width=900))
        self.enterContext(patch.object(native, "titles", lambda: [(n, x["pid"], x["title"]) for n, x in self.rows.items()]))
        self.enterContext(patch.object(native, "shape", lambda n: (0, 0, 9, 9, True, 0)))
        self.enterContext(patch.object(native, "elsewhere", lambda n: False))
        self.enterContext(patch.object(desktop.threading, "Thread", lambda **k: Fake(start=lambda: None)))
        self.d = desktop.Desktop(Fake(call=lambda what, **k: dict(ok=True, data=dict(windows=list(self.rows.values())))))
        self.d.front_of = lambda x: x["window_id"]
        for hwnd in (4, 1, 3, 2, 9):            # in this order he went to them. Never to 5
            self.d.front = hwnd
            self.d.use(hwnd)

    def test_the_one_he_used_last(self):
        self.assertEqual([x["window_id"] for x in self.d.windows()], [9, 2, 3, 1, 4, 5])
        self.assertEqual(self.d.open("chrome"), 2)

    def test_the_words_for_it_need_no_model(self):
        for said in ("bring Chrome back", "bring back Chrome", "Bring my Chrome window back up.", "get Chrome back please", "bring notepad back"):
            hit = reflex.find(said, None, lambda: [], self.d)
            self.assertEqual((hit and hit.kind, hit and hit.value), ("app", "notepad" if "notepad" in said else "chrome"), said)

    def test_what_is_not_open_or_no_app_is_left_to_the_brain(self):
        for said in ("bring Blender back", "bring back the good old days", "bring back what I just deleted", "bring the file back", "get my money back", "bring it back"):
            self.assertIsNone(reflex.find(said, None, lambda: [], self.d), said)


class ThatOne(unittest.TestCase):
    TOLD = "Forest Pack costs EUR 18.40 at Pixel Depot, EUR 16.75 at Asset Harbor and EUR 21.10 at Model Barn. Asset Harbor is the cheapest."

    def setUp(self):
        titles = {1: "Pixel Depot - Google Chrome", 2: "Asset Harbor - Google Chrome", 3: "Model Barn - Google Chrome", 4: "New Tab - Google Chrome"}
        self.d = Fake(windows=lambda: [dict(window_id=n, title=t) for n, t in titles.items()], numbers={n: 10 + n for n in titles}, shy=lambda hwnd: False)

    def test_the_one_just_named(self):
        for said in ("go to that one", "Go to that one.", "take me to that one", "show me that one", "open that shop", "go there"):
            self.assertEqual(manyeyes.that_one(said, self.TOLD, self.d), (12, "Asset Harbor"), said)
        self.assertEqual(manyeyes.that_one("go to that one", "Asset Harbor is the cheapest, at EUR 16.75 for Forest Pack, including tax.", self.d), (12, "Asset Harbor"))

    def test_nothing_when_it_is_not_clear(self):
        self.assertIsNone(manyeyes.that_one("go to that one", "Pixel Depot and Asset Harbor cost the same.", self.d))
        self.assertIsNone(manyeyes.that_one("go to that one", "The cheapest is Rope Bridge.", self.d))
        self.assertIsNone(manyeyes.that_one("go to that one", "", self.d))
        self.assertIsNone(manyeyes.that_one("go to that one and buy it", self.TOLD, self.d))
        self.d.shy = lambda hwnd: hwnd == 2
        self.assertIsNone(manyeyes.that_one("go to that one", "Asset Harbor is the cheapest.", self.d))

    def test_through_the_program(self):
        class Shop(rig.Stage):
            tap = property(lambda s: (_ for _ in ()).throw(AttributeError("tap")))
        here, there, went = rig.Stage(), rig.Stage(), []
        p, d = rig.planner(here, lambda prompt: self.fail(prompt))
        d.windows, d.numbers, d.shy = self.d.windows, self.d.numbers, self.d.shy
        d.view = lambda n, show: went.append((n, show)) or there
        talk = app.PlannerTalk(["user: compare the price of Forest Pack"])
        talk.reply = Fake(text=self.TOLD, document=None, at=time.time(), pointer=None)
        with patch.object(undo, "went"), patch.object(undo, "spot", return_value=None):
            r = p.run("Go to that one.", here, pilot.LOCAL_TURNS, d, talk)
        self.assertEqual((went, r["status"], r["say"], r["calls"]), ([(12, True)], "done", "Here is Asset Harbor.", 0), r)


class OneSentenceOfIt(unittest.TestCase):
    TEXT = "Hi Omar,\n\nThanks for letting me know about the parking pass. I'll pick it up tomorrow.\n\nThanks again."

    def missing(self, value, text=TEXT, wrote=TEXT, role="Edit"):
        w = rig.Stage()
        w.rows[1].update(role=role, label="Message", value=text)
        p, _ = rig.planner(w, lambda prompt: [])
        p.filled = {(w.at["window_id"], 1): ("set", wrote, "Message")} if wrote else {}
        p.window = w
        return p.shows(w, [dict(id=1, value=value)])

    def test_a_whole_sentence_of_what_it_wrote(self):
        for value in ("I'll pick it up tomorrow.", "I\u2019ll pick it up tomorrow", "Thanks for letting me know about the parking pass.", self.TEXT):
            self.assertEqual(self.missing(value), [], value)

    def test_no_other_text_and_no_piece_of_a_sentence(self):
        for value in ("I'll pick it up on Friday.", "pick it up tomorrow", "Thanks", "again."):
            self.assertTrue(self.missing(value), value)
        self.assertTrue(self.missing("Pick it up tomorrow.", "I can't pick it up tomorrow.", "I can't pick it up tomorrow."))
        self.assertTrue(self.missing("I'll pick it up tomorrow.", wrote=None))          # it stood there before
        self.assertTrue(self.missing("I'll pick it up tomorrow.", text="Hi Omar"))       # and what it typed is not there


class PublicNamedDisambiguation(unittest.TestCase):
    def test_follow_counts_named_signal_buttons_and_handles_none_text(self):
        import effects
        ambiguous = Fake(
            title="Ada Lovelace - Profile",
            text="",
            url="https://example.com/ada",
            rows={
                1: {"role": "Button", "label": "Follow", "at": (10, 10, 80, 30)},
                2: {"role": "Button", "label": "Follow Tobias Bakes", "at": (10, 100, 150, 120)},
            },
        )
        self.assertFalse(effects.public_named("follow", "Follow this account", ambiguous, "Follow", id=1))
        single = Fake(
            title="Ada Lovelace - Profile",
            text=None,
            url="https://example.com/ada",
            rows={1: {"role": "Button", "label": "Follow", "at": (10, 10, 80, 30)}},
        )
        self.assertTrue(effects.public_named("follow", "Follow this account", single, "Follow"))


if __name__ == "__main__":
    unittest.main()
