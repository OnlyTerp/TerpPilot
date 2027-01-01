"""The page's own safety checks when what it presses or writes in stops answering, using only synthetic windows."""
import contextlib
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import native
import page


def lost():
    """The shape of a UI Automation loss, on Windows and on the stand-in for it."""
    try:
        return page.comtypes.COMError()
    except TypeError:
        return page.comtypes.COMError(0x80004004, "the control is gone", None)


class Gone(unittest.TestCase):
    def test_a_com_error_in_the_focus_question_means_the_box_is_gone(self):
        class El:
            @property
            def CurrentHasKeyboardFocus(self):
                raise lost()

        self.enterContext(patch.object(page.Page, "fox", False))
        p = page.Page.__new__(page.Page)
        p.up_there = lambda: False
        self.assertIs(p.gone_from(dict(el=El())), True)


class PlaceProof(unittest.TestCase):
    def test_a_soft_press_needs_a_place_that_can_be_proven(self):
        class El:
            CurrentIsEnabled = True

            @property
            def CurrentBoundingRectangle(self):
                raise lost()

            def GetCurrentPropertyValue(self, key):
                return False

            def GetCurrentPattern(self, key):
                legacy = Fake(CurrentDefaultAction="press", DoDefaultAction=lambda: None)
                return Fake(QueryInterface=lambda kind: legacy) if key == 10018 else None

        self.enterContext(patch.object(page.Page, "fox", False))
        p = page.Page.__new__(page.Page)
        p.url, p.body = "https://example.invalid/", []
        p.first_line, p.point = lambda r: None, lambda r: (5, 5)
        p.loading, p.monaco, p.takes_it = lambda: False, lambda r: False, lambda r, x, y: False
        with self.assertRaises(page.Slid):
            p.default(dict(web=True, role="Button", label="It", el=El()), 5, 5)


class MouseGuards(unittest.TestCase):
    def test_a_held_modifier_does_not_excuse_a_press_that_no_longer_counts(self):
        sent, posted, states = [], [], []
        api = Fake(
            ScreenToClient=lambda hwnd, point: True,
            GetWindowThreadProcessId=lambda hwnd, out: 9,
            AttachThreadInput=lambda me, them, on: True,
            GetAsyncKeyState=lambda key: 0x8000 if key == 17 else 0,
            SendMessageTimeoutW=lambda hwnd, message, keys, spot, flags, ms, out: sent.append((message, keys, spot)) or True,
            PostMessageW=lambda hwnd, message, keys, spot: posted.append((message, keys, spot)) or True,
        )

        def keyboard_state(buf):
            buf[17] = 0x80                    # ctrl is down, in the browser's own queue as well
            return True

        api.GetKeyboardState = keyboard_state
        api.SetKeyboardState = lambda buf: states.append(bytes(buf)) or True
        self.enterContext(patch.object(page.Page, "fox", False))
        p = page.Page.__new__(page.Page)
        p.at, p.doc = dict(pid=70, window_id=2), object()
        p.stir, p.in_front = lambda: None, lambda: False
        for module in (native, page):
            self.enterContext(patch.object(module, "u", api))
        self.enterContext(patch.object(page, "fox", lambda hwnd: False))
        self.enterContext(patch.object(page, "box_of", lambda el: (0, 0, 100, 100)))
        with self.assertRaises(page.Slid):
            p.touch(50, 50, still=lambda: False)
        target, corner = (50 << 16) | 50, (1 << 16) | 1
        ups = [spot for message, keys, spot in sent if message == 0x202]
        self.assertEqual(ups, [corner])
        self.assertNotIn((0x202, 0, target), sent)
        self.assertEqual(posted, [])
        self.assertTrue(any(state[17] for state in states), "the ctrl key he holds is given back")

    def test_firefox_follows_the_same_release_guard(self):
        sent, posted = [], []
        api = Fake(
            ScreenToClient=lambda hwnd, point: True,
            GetWindowThreadProcessId=lambda hwnd, out: 9,
            AttachThreadInput=lambda me, them, on: True,
            GetKeyboardState=lambda buf: True,
            SetKeyboardState=lambda buf: True,
            GetAsyncKeyState=lambda key: 0,
            IsWindow=lambda hwnd: True,
            SendMessageTimeoutW=lambda hwnd, message, keys, spot, flags, ms, out: sent.append((message, keys, spot)) or True,
            PostMessageW=lambda hwnd, message, keys, spot: posted.append((message, keys, spot)) or True,
        )
        self.enterContext(patch.object(page.Page, "fox", True))
        p = page.Page.__new__(page.Page)
        p.at, p.doc = dict(pid=70, window_id=2), object()
        p.stir, p.fold, p.other_tab, p.ripe = lambda: None, lambda y: None, lambda: False, lambda: None
        self.enterContext(patch.object(page, "u", api))
        self.enterContext(patch.object(native, "u", api))
        self.enterContext(patch.object(page, "fox", lambda hwnd: True))
        self.enterContext(patch.object(page.gecko, "wake", lambda hwnd: True))
        self.enterContext(patch.object(page, "box_of", lambda el: (0, 0, 100, 100)))
        with self.assertRaises(page.Slid):
            p.touch(50, 50, still=lambda: False)
        target, corner = (50 << 16) | 50, (1 << 16) | 1
        ups = [spot for message, keys, spot in sent if message == 0x202]
        self.assertEqual(ups, [corner])
        self.assertNotIn((0x202, 0, target), sent)
        self.assertEqual(posted, [])


class KeyGuards(unittest.TestCase):
    def test_an_uncertain_keydown_is_followed_by_its_keyup(self):
        posted = []
        api = Fake(
            MapVirtualKeyW=lambda code, kind: 5,
            SendMessageTimeoutW=lambda *a: False,
            IsWindow=lambda hwnd: True,
            IsWindowEnabled=lambda hwnd: True,
            GetLastActivePopup=lambda hwnd: hwnd,
            PostMessageW=lambda hwnd, message, key, flags: posted.append((message, key)) or True,
        )
        self.enterContext(patch.object(page.Page, "fox", False))
        p = page.Page.__new__(page.Page)
        p.at = dict(window_id=7)
        p.hears, p.lit, p.disturbed = lambda again=False: True, lambda *a: True, lambda: False

        @contextlib.contextmanager
        def held(*a, **more):
            yield True

        p.held = held
        self.enterContext(patch.object(page, "u", api))
        with self.assertRaises(page.Deaf):
            p.stroke(38)                       # the up arrow has no letter of its own
        self.assertIn((0x101, 38), posted)


if __name__ == "__main__":
    unittest.main()
