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


class Element:
    """A live editable UI Automation stand-in."""
    CurrentFrameworkId = "Chrome"
    CurrentIsKeyboardFocusable = True

    def __init__(self, name="Message", kind=50004, at=(10, 10, 200, 30), focus=False, password=False, readonly=False, enabled=True):
        self.CurrentName, self.CurrentControlType, self.at, self.focus = name, kind, at, focus
        self.CurrentIsPassword, self.readonly, self.CurrentIsEnabled, self.focus_asked, self.dead = password, readonly, enabled, 0, False

    @property
    def CurrentBoundingRectangle(self):
        return Fake(left=self.at[0], top=self.at[1], right=self.at[2], bottom=self.at[3])

    @property
    def CurrentHasKeyboardFocus(self):
        self.focus_asked += 1
        if self.dead:
            raise lost()
        return self.focus

    def GetCurrentPropertyValue(self, key):
        return {page.CANTYPE: True, page.CANFOCUS: True, page.READONLY: self.readonly, page.PASSWORD: self.CurrentIsPassword}.get(key)

    def BuildUpdatedCache(self, wanted):
        self.CachedControlType, self.CachedName, self.CachedIsEnabled = self.CurrentControlType, self.CurrentName, self.CurrentIsEnabled
        self.CachedBoundingRectangle = self.CurrentBoundingRectangle
        return self

    def GetCachedPropertyValue(self, key):
        return self.GetCurrentPropertyValue(key)


class DeadElement:
    """A UI Automation element whose page has thrown it away; its cached answers remain."""
    def __init__(self, kind=50004):
        self.CachedControlType, self.asked = kind, 0

    def __getattr__(self, name):
        self.asked += 1
        raise lost()


class FlakyElement(Element):
    """The first answer is lost in the browser; after that the same box is healthy."""
    def __init__(self, *a, **more):
        super().__init__(*a, **more)
        self.asked = 0

    @property
    def CurrentHasKeyboardFocus(self):
        self.asked += 1
        if self.asked == 1:
            raise lost()
        return True


class Gone(unittest.TestCase):
    at = (10, 10, 200, 30)

    def bare_page(self, writes=False):
        self.enterContext(patch.object(page.Page, "fox", False))
        self.enterContext(patch.object(page, "client", lambda: Fake(wanted=object())))
        p = page.Page.__new__(page.Page)
        p.up_there, p.writes_in, p.focused = lambda: False, lambda: writes, lambda: None
        p.astray, p.was_in = lambda box: True, False
        return p

    def box(self, el, **more):
        return dict(dict(id=1, el=el, at=self.at, role="Edit", label="Message", is_password=False), **more)

    def writer(self, p):
        typed, chords = [], []
        p.body, p.fed_in, p.left_mid = [], "", False
        p.had_stop, p.quit, p.lit = lambda: False, lambda: False, lambda *a: True
        p.mention = lambda bit, old: False
        p.chars = lambda text, *a: typed.append(text)
        p.chord = lambda keys: chords.append(keys)
        return typed, chords

    def test_box_dead_and_nothing_focused_is_gone(self):
        p = self.bare_page(False)
        self.assertIs(p.gone_from(self.box(DeadElement())), True)
        self.assertIs(p.was_in, False)

    def test_box_dead_and_the_cursor_in_another_box_is_gone(self):
        other = Element(name="Other", at=(10, 100, 200, 120))
        p = self.bare_page(other)
        self.assertIs(p.gone_from(self.box(DeadElement())), True)
        self.assertIs(p.was_in, False)
        p.writes_in = lambda: Element(name="Other", at=self.at)
        self.assertIs(p.gone_from(self.box(DeadElement())), True)
        p.writes_in = lambda: Element(kind=50003, at=self.at)
        self.assertIs(p.gone_from(self.box(DeadElement())), True)
        self.assertIs(p.was_in, False)

    def test_a_box_made_anew_in_place_while_typing_gets_the_whole_text(self):
        dead = DeadElement()
        remade = Element(at=(10, 10, 200, 48), focus=True)       # the editor has grown with the text
        p = self.bare_page(remade)
        typed, chords = self.writer(p)
        row = self.box(dead)
        p.body = [row]
        p.write("first line\nsecond line", True, box=row)
        self.assertEqual(typed, ["first line", "second line"])
        self.assertEqual(chords, ["shift+enter"])
        self.assertIs(p.was_in, True)
        self.assertIs(row["el"], remade)
        self.assertIs(p.body[0]["el"], remade)
        self.assertEqual(dead.asked, 2, "the second piece asks the living element directly")
        self.assertGreater(remade.focus_asked, 0)
        self.assertIs(p.got_it(self.box(DeadElement())), True)
        p.writes_in = lambda: False
        self.assertIs(p.got_it(self.box(DeadElement())), False)
        p.writes_in = lambda: Element(kind=50016, at=(10, 10, 200, 48))
        self.assertIs(p.gone_from(self.box(DeadElement(kind=50016), role="Spinner")), False)

    def test_a_box_made_anew_twice_while_typing_still_gets_the_whole_text(self):
        first = Element(at=(10, 10, 200, 44), focus=True)
        second = Element(at=(10, 10, 200, 58), focus=True)
        now = dict(e=first)
        p = self.bare_page(False)
        p.writes_in = lambda: now["e"]
        typed, chords = self.writer(p)
        row = self.box(DeadElement())
        p.body = [row]

        def chars(text, *a):
            typed.append(text)
            if text == "first line":
                first.dead, now["e"] = True, second

        p.chars = chars
        p.write("first line\nsecond line", True, box=row)
        self.assertEqual(typed, ["first line", "second line"])
        self.assertEqual(chords, ["shift+enter"])
        self.assertIs(row["el"], second)

    def test_a_password_readonly_disabled_or_moved_box_is_not_remade(self):
        dead = DeadElement()
        p = self.bare_page(Element(password=True))
        typed, chords = self.writer(p)
        with self.assertRaises(page.Astray):
            p.write("ordinary words", True, box=self.box(dead))
        self.assertEqual(typed, [], "a normal box replaced by a password box gets nothing more")

        p.writes_in = lambda: Element()
        self.assertIs(p.gone_from(self.box(DeadElement(), is_password=True)), True, "a password box replaced by a normal one")
        p.writes_in = lambda: Element(readonly=True)
        self.assertIs(p.gone_from(self.box(DeadElement())), True)
        p.writes_in = lambda: Element(enabled=False)
        self.assertIs(p.gone_from(self.box(DeadElement())), True)
        p.writes_in = lambda: Element(name="", at=(10, 20, 200, 40))
        self.assertIs(p.gone_from(self.box(DeadElement(), label="")), True, "an unnamed box ten points lower is another place")
        self.assertIs(p.was_in, False)

    def test_one_lost_answer_and_then_a_healthy_box_does_not_stop_typing(self):
        healthy = FlakyElement()
        p = self.bare_page(healthy)
        typed, chords = self.writer(p)
        p.write("afterwards", True, box=self.box(healthy))
        self.assertEqual(typed, ["afterwards"])
        self.assertEqual(healthy.asked, 2)
        self.assertIs(p.was_in, True)

    def test_the_address_field_is_gone_even_when_the_old_box_is_dead(self):
        answers = iter((False, False, True))
        p = self.bare_page(False)
        p.up_there = lambda: next(answers, True)
        self.assertIs(p.gone_from(self.box(DeadElement())), True)
        self.assertIs(p.was_in, False)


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
