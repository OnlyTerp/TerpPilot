"""Foreground changes during a menu, using only synthetic window handles."""
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import native
import page


class Focus(unittest.TestCase):
    def setUp(self):
        self.front, self.style, self.clock = 1, 0, 0.
        self.ids = {1: (10, 100), 2: (20, 200), 3: (30, 300), 4: (21, 200), 5: (22, 200)}
        self.owners, self.calls = {}, []

        def identity(hwnd, out):
            thread, out._obj.value = self.ids.get(hwnd, (0, 0))
            return thread

        api = Fake(GetForegroundWindow=lambda: self.front, IsWindow=self.ids.__contains__,
                   GetWindowLongW=lambda hwnd, index: self.style, GetWindowThreadProcessId=identity)
        self.enterContext(patch.object(native, "u", api))
        self.enterContext(patch.object(native, "home", self.owners.get))
        self.enterContext(patch.object(native, "time", Fake(perf_counter=lambda: self.clock, sleep=self.tick)))

    def tick(self, seconds):
        self.clock += seconds

    def bring(self, pid, window_id):
        self.calls.append((pid, window_id))
        self.front = window_id

    def test_no_restore_over_a_user_switch_even_on_stop(self):
        for other in (3, 4):                    # also a different window of the target program
            self.front = 1
            with self.assertRaises(InterruptedError):
                with native.keep_focus(2, self.bring):
                    self.front = other
                    raise InterruptedError()
            self.assertEqual((self.front, self.calls), (other, []))

    def test_a_switch_during_a_retry_ends_restoration(self):
        def refused(pid, window_id):
            self.calls.append((pid, window_id))
            self.front = 3

        with native.keep_focus(2, refused):
            self.front = 2
        self.assertEqual((self.front, self.calls), (3, [(100, 1)]))

    def test_user_switch_at_last_check_wins(self):
        def style(hwnd, index):
            self.front = 3
            return 0

        native.u.GetWindowLongW = style
        with native.keep_focus(2, self.bring):
            self.front = 2
        self.assertEqual((self.front, self.calls), (3, []))

    def test_cross_process_owner_and_replaced_target_do_not_count(self):
        self.owners[3] = 2
        with native.keep_focus(2, self.bring):
            self.front = 3
        self.front = 1
        with native.keep_focus(2, self.bring):
            self.front, self.ids[2] = 2, (29, 290)
        self.assertEqual(self.calls, [])

    def test_target_and_its_owned_dialogs_hand_back_the_keyboard(self):
        self.owners.update({4: 2, 5: 4})
        for front in (2, 4, 5):
            self.calls.clear()
            with native.keep_focus(2, self.bring) as focus:
                self.front = front
            self.assertTrue(focus.back)
            self.assertEqual((self.front, self.calls), (1, [(100, 1)]))

    def test_closed_dialog_hands_back_only_from_its_original_owner(self):
        self.owners[4] = 2
        with native.keep_focus(4, self.bring):
            del self.ids[4]
            self.front = 2
        self.assertEqual(self.calls, [(100, 1)])
        self.calls.clear()
        with native.keep_focus(2, self.bring):
            del self.ids[2]
            self.front = 3
        self.assertEqual(self.calls, [])

    def test_transient_no_foreground_settles_before_restore(self):
        def activate(seconds):
            self.tick(seconds)
            if not self.front:
                self.front = 2

        native.time.sleep = activate
        with native.keep_focus(2, self.bring):
            self.front = None
        self.assertEqual((self.front, self.calls), (1, [(100, 1)]))

    def test_never_restore_a_reused_handle_or_finished_bar(self):
        with native.keep_focus(2, self.bring):
            self.front = 2
            self.ids[1] = (91, 900)
        self.assertEqual(self.calls, [])
        self.front = 1
        with native.keep_focus(2, self.bring):
            self.front, self.style = 2, 0x08000000
        self.assertEqual(self.calls, [])

    def test_retries_stay_bounded_when_windows_refuses(self):
        def refused(pid, window_id):
            self.calls.append((pid, window_id))

        with native.keep_focus(2, refused) as focus:
            self.front = 2
        self.assertFalse(focus.back)
        self.assertEqual(self.calls, [(100, 1)] * 3)


class Beside(unittest.TestCase):
    """He types in one window of the browser, and something is pressed in another one of the same browser."""
    def setUp(self):
        self.front, self.calls, self.soft = 1, [], []
        self.threads = {1: 7, 2: 7, 3: 9}
        def identity(hwnd, out):
            hwnd = getattr(hwnd, "value", hwnd)
            if out: out._obj.value = self.threads[hwnd] * 10
            return self.threads[hwnd]
        api = Fake(GetForegroundWindow=lambda: self.front, IsWindow=lambda h: True, GetWindowLongW=lambda *a: 0, GetWindowThreadProcessId=identity)
        for module in (native, page):
            self.enterContext(patch.object(module, "u", api))
        self.enterContext(patch.object(native, "home", lambda h: None))
        self.enterContext(patch.object(page.Page, "fox", False))
        self.p = page.Page.__new__(page.Page)
        self.p.at, self.p.hands, self.p.firm = dict(pid=70, window_id=2), Fake(call=self.call), False
        self.p.reach, self.p.stir, self.p.touch = lambda r, clear=True, strict=False: (5, 5), lambda: None, self.touch
        self.p.takes_it, self.p.lies_at, self.lies, self.p.doc = lambda *a: self.lies, lambda *a: None, True, None
        self.enterContext(patch.object(page, "client", lambda: Fake(wanted=None)))

    def call(self, tool, pid, window_id):
        self.calls.append(tool)
        self.front = window_id

    def touch(self, *a, **k):
        self.calls.append("mouse")
        if self.threads[self.front] == 7:       # Windows lets a program bring up a window of its own while it has the keyboard
            self.front = 2

    def row(self, role, action="press", opens=False, has=(10018,)):
        """has: 10018 the plain press, 10015 to and fro, 10000 the press of a round one."""
        legacy = Fake(CurrentDefaultAction=action, DoDefaultAction=lambda: self.soft.append(role), Toggle=lambda: self.soft.append("flip"), Invoke=lambda: self.soft.append("pick"))
        said = lambda name, ticked=False: Fake(CachedName=name, CachedControlType=5, CachedIsEnabled=True, GetCachedPropertyValue=lambda _: ticked)
        self.now = said("It")
        self.changes = lambda *a: setattr(self, "now", said(*a))
        el = Fake(**vars(said("It")), BuildUpdatedCache=lambda _: self.now, GetCurrentPattern=lambda n: Fake(QueryInterface=lambda _: legacy) if n in has else None, GetCurrentPropertyValue=lambda n: opens, CurrentIsEnabled=True)
        return dict(web=True, role=role, label="It", el=el)

    def test_a_button_is_pressed_without_the_mouse(self):
        self.p.click(self.row("Button"))
        self.assertEqual((self.front, self.calls, self.soft), (1, [], ["Button"]))

    def test_each_kind_is_pressed_in_the_way_that_works(self):
        """The plain press says nothing and does nothing on a button that stays down, as IKEA's filters, and on a round one that a page has made itself."""
        self.p.click(self.row("Button", has=(10018, 10015)))
        self.p.click(self.row("RadioButton", has=(10018, 10010, 10000)))
        self.p.click(self.row("Hyperlink"))
        self.assertEqual((self.calls, self.soft), ([], ["flip", "pick", "Hyperlink"]))
        self.p.click(self.row("RadioButton"))   # only the one that does nothing: then it is the mouse's
        self.assertEqual((self.calls, len(self.soft)), (["mouse", "bring_to_front"], 3))

    def test_one_that_changed_in_the_last_moment_is_not_pressed(self):
        """A button gets another name or state, or the page uses its row for another line, after it was looked at."""
        for firm in (False, True):
            for change in (("Delete",), ("Invoice 1002",), ("It", True)):
                self.p.firm, row = firm, self.row("Button")
                self.p.stir = lambda: self.changes(*change)
                with self.assertRaises(page.Stop):
                    self.p.click(row)
                self.assertEqual((self.calls, self.soft), ([], []))

    def test_the_check_of_the_step_comes_last(self):
        row = self.row("Button")
        def refuse():
            raise page.Stop("changed")
        self.p.sure = refuse                    # what stands beside it is another line by now
        with self.assertRaises(page.Stop):
            self.p.click(row)
        self.assertEqual((self.calls, self.soft), ([], []))
        self.p.sure = lambda: row
        self.p.click(row)
        self.assertEqual((self.calls, self.soft), ([], ["Button"]))
        again = self.row("Hyperlink")           # it was read again: the row of that reading is pressed, and looked at once more
        self.p.sure = lambda: again
        self.p.click(row)
        self.assertEqual(self.soft, ["Button", "Hyperlink"])
        self.p.sure = lambda: (self.changes("Delete"), again)[1]
        with self.assertRaises(page.Stop):
            self.p.click(row)
        self.assertEqual((self.calls, self.soft), ([], ["Button", "Hyperlink"]))

    def test_a_row_that_moved_is_not_pressed_at_its_old_place(self):
        row, again = self.row("Button"), self.row("Button")
        self.p.sure = lambda: again
        self.p.takes_it = lambda r, x, y: r is row
        self.p.reach = lambda r, clear=True, strict=False: (5, 5) if r is row else (5, 9)
        with self.assertRaises(page.Slid):
            self.p.click(row)
        self.assertEqual((self.calls, self.soft), ([], []))

    def test_a_drawn_tick_box_is_pressed_but_not_one_that_moved(self):
        self.lies = False                       # what lies there is its drawing, which reach() knows
        self.p.click(self.row("CheckBox"))
        self.assertEqual((self.calls, self.soft), ([], ["CheckBox"]))
        spots = iter([(5, 5), (5, 9)] * 3)
        self.p.reach = lambda r, clear=True, strict=False: next(spots)
        with self.assertRaises(page.Slid):
            self.p.click(self.row("CheckBox"))
        self.assertEqual((self.calls, self.soft), ([], ["CheckBox"]))

    def test_a_greyed_one_is_called_that(self):
        """Such as Twitch's search button while its box is empty. It has not moved."""
        row = self.row("Button")
        row["el"].CurrentIsEnabled = False
        with self.assertRaisesRegex(page.Stop, "is disabled$"):
            self.p.click(row)
        self.assertEqual((self.calls, self.soft), ([], []))

    def test_gone_or_under_a_sheet_nothing_is_pressed_there(self):
        """Neither with the mouse: something else can stand at that place by now."""
        self.lies, reach = False, self.p.reach
        def covered(r, clear=True, strict=False):
            if clear:
                return 5, 5
            raise page.Stop("something lies over it")
        self.p.reach = covered
        with self.assertRaises(page.Stop):
            self.p.click(self.row("Button"))
        self.p.reach = reach
        self.lies, row = True, self.row("Button")
        def gone(n):
            raise ValueError("it is not there any more")
        row["el"].GetCurrentPattern = gone
        with self.assertRaises(page.Slid):
            self.p.click(row)
        self.assertEqual((self.calls, self.soft), ([], []))

    def test_what_needs_the_mouse_gives_the_keyboard_back(self):
        for row in (self.row("Edit"), self.row("Button", opens=True), self.row("Button", action="")):
            self.calls.clear()
            self.p.click(row)
            self.assertEqual((self.front, self.calls, self.soft), (1, ["mouse", "bring_to_front"], []))

    def test_a_slow_page_takes_it_late(self):
        real = self.touch
        self.p.touch = lambda *a: threading.Timer(.15, real).start()
        self.p.click(self.row("Edit"))
        self.assertEqual((self.front, self.calls), (1, ["mouse", "bring_to_front"]))

    def test_in_front_or_in_another_program_nothing_is_different(self):
        for front in (2, 3):
            self.front = front
            self.calls.clear()
            self.p.click(self.row("Button"))
            self.assertEqual((self.front, self.calls, self.soft), (front, ["mouse"], []))


if __name__ == "__main__":
    unittest.main()
