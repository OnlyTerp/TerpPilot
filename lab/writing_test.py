"""His words land on the bar, whatever opens meanwhile, and nothing is pressed while he holds Alt or Ctrl. The rules, on a made-up Windows: no window, no key.
The real thing is lab/writing_real_test.py.

    python lab/writing_test.py
"""
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import hands
import letup
import native
import pilot
import writing

BAR, BOARD, HIS, NEW = 1, 2, 3, 4
SHY = 0x08000000


class Windows:
    """One window has the keyboard. Which keys are down, and what was sent."""

    def __init__(self):
        self.front, self.style, self.down, self.under, self.stiff, self.sent = BAR, {}, set(), HIS, False, []

    def GetForegroundWindow(self): return self.front
    def GetWindowLongW(self, hwnd, which): return self.style.get(hwnd, 0)
    def IsWindowVisible(self, hwnd): return True
    def IsHungAppWindow(self, hwnd): return False
    def GetAsyncKeyState(self, key): return 0x8000 if key in self.down else 0
    def GetWindowThreadProcessId(self, hwnd, pid): return 10 + hwnd
    def AttachThreadInput(self, *a): return False
    def SetWindowsHookExW(self, *a): return 7
    def UnhookWindowsHookEx(self, hook): return 1
    def GetCursorPos(self, at): return 1
    def WindowFromPoint(self, at): return self.under
    def GetAncestor(self, hwnd, which): return hwnd
    def MapVirtualKeyW(self, *a): return 1
    def PostThreadMessageW(self, *a): return 1
    def BringWindowToTop(self, hwnd): return 1

    def SetForegroundWindow(self, hwnd):
        if not self.stiff:
            self.front = hwnd

    def GetGUIThreadInfo(self, thread, info):
        info._obj.focus = BAR
        return 1

    def SendInput(self, n, events, size):
        self.sent += [(e.press.code, bool(e.press.flags & 2)) for e in events]
        return n


class Writes(unittest.TestCase):
    def setUp(self):
        self.u, self.words, self.told = Windows(), False, []
        bar = self.bar = writing.Bar()
        bar.u, bar.thread, bar.module, bar.look = self.u, object(), None, None
        bar.windows, bar.words, bar.push = lambda: (BAR, BOARD), lambda: self.words, lambda **m: self.told.append(m)
        self.enterContext(patch.object(writing, "bar", bar))
        self.enterContext(patch.object(native, "since", lambda key, who, ask=None: 0x8000 * (key in self.u.down)))
        bar.changed()

    def type(self, text):
        """What the windows get of it: the letters that nobody kept for the bar."""
        out = ""
        for x in text:
            out += "" if self.bar.catches(ord(x.upper()), 1, 0) else x
            self.bar.catches(ord(x.upper()), 1, 0x80)
        return out

    def settle(self):
        self.bar.changed()
        with patch.object(time, "perf_counter", return_value=time.perf_counter() + .1):
            self.bar.changed()

    def test_a_window_that_takes_the_keyboard_gets_no_letter(self):
        self.assertEqual(self.type("no wa"), "no wa")
        self.u.front = NEW                      # the table he waits for is there
        self.assertEqual(self.type("it"), "")
        self.assertTrue(self.bar.stays())
        self.settle()
        self.assertEqual(self.u.front, BAR)
        self.assertEqual([x for x in self.u.sent if x[0] != 0xE8], [(73, False), (73, True), (84, False), (84, True)])
        self.assertEqual(self.type("!"), "!")

    def test_a_second_popup_before_the_box_has_its_keyboard(self):
        self.type("a")
        self.u.front = NEW
        self.assertEqual(self.type("b"), "")
        self.bar.changed()                # foreground changed; the old keyboard owner is still going away
        self.assertFalse([k for k, _ in self.u.sent if k != 0xE8])
        self.assertEqual(self.type("c"), "")
        self.u.front = NEW
        self.bar.changed()
        self.assertFalse([k for k, _ in self.u.sent if k != 0xE8])
        self.assertEqual(self.type("d"), "")
        with patch.object(time, "perf_counter", return_value=time.perf_counter() + .1):
            self.bar.changed()
        self.assertEqual("".join(chr(k) for k, up in self.u.sent if not up and k != 0xE8), "BCD")
        self.assertEqual(self.type("e"), "e")

    def test_a_window_opening_under_alt_needs_no_extra_key(self):
        self.type("no")
        self.u.down = {18, 0xA4}
        self.u.front = NEW
        self.bar.changed()
        self.assertEqual((self.u.front, self.u.sent), (BAR, []))

    def test_words_that_are_not_sent_count_as_writing(self):
        self.type("no")
        self.words, self.bar.last, self.bar.opened = True, -99., -99.
        self.u.front = NEW
        self.bar.changed()
        self.assertEqual(self.u.front, BAR)

    def test_a_window_that_comes_before_the_box_is_open_gets_no_letter_either(self):
        self.bar.rest()
        self.u.front, self.u.style[BAR] = HIS, SHY
        self.bar.changed()
        self.bar.call()                         # Ctrl+Alt+K
        self.bar.changed()
        self.assertFalse(self.bar.catches(75, 1, 0x80))         # that key itself went down before, and comes up where it did
        self.u.front = NEW
        self.assertEqual(self.type("wait"), "")
        self.bar.changed()
        self.assertEqual((self.u.front, self.u.sent), (NEW, []))
        self.u.style[BAR] = 0                   # now the box is there
        self.settle()
        self.assertEqual(self.u.front, BAR)
        self.assertEqual("".join(chr(k) for k, up in self.u.sent if not up and k != 0xE8), "WAIT")

    def test_an_empty_box_that_lies_there_holds_nothing_back(self):
        self.bar.opened = -99.
        self.u.front = NEW
        self.bar.changed()
        self.assertEqual((self.u.front, self.bar.held), (NEW, None))

    def test_where_he_goes_himself_nothing_holds_him(self):
        for how in ("click", "alt+tab", "windows key"):
            with self.subTest(how):
                self.u.front, self.u.down = BAR, set()
                self.bar.changed()
                self.type("no")
                if how == "click":
                    self.u.down = {1}
                elif how == "alt+tab":
                    self.u.down = {18, 0xA4}
                    self.bar.catches(9, 1, 0)
                else:
                    self.bar.catches(0x5B, 1, 0)
                self.u.front = HIS
                self.assertEqual(self.type("a"), "a")
                self.bar.changed()
                self.assertEqual(self.u.front, HIS)

    def test_after_enter_the_keyboard_goes_back_to_his_window(self):
        self.type("stop")
        self.bar.catches(writing.ENTER, 1, 0)
        self.u.style[BAR], self.u.front = SHY, HIS
        self.assertFalse(self.bar.stays())
        self.assertEqual(self.type("dear ann"), "dear ann")

    def test_a_program_that_insists_does_not_cost_him_his_words(self):
        self.type("no")
        self.u.front, self.u.stiff = NEW, True
        with patch.object(self.bar, "read", return_value="wait"):
            self.type("wait")
            self.bar.away -= 9
            self.bar.changed()
        self.assertIn(dict(t="kept words", text="wait"), self.told)
        self.assertIsNone(self.bar.held)

    def test_keys_that_windows_does_not_take_are_kept_as_text_and_he_is_told(self):
        """SendInput gives how many it took. The others were gone without a word."""
        letters = lambda events, went=0: "".join(chr(e.press.code) for e in events[went:] if not e.press.flags & 2)
        for took in (0, 1, 2, 3):
            self.setUp()
            tries, whole = [], self.u.SendInput
            def send(n, events, size):
                if events[0].press.code == 0xE8:        # the key that means nothing, before the bar is brought back
                    return whole(n, events, size)
                tries.append([(e.press.code, bool(e.press.flags & 2)) for e in events])
                return took if len(tries) == 1 else n
            self.u.SendInput = send
            with patch.object(self.bar, "read", letters):
                self.type("a")
                self.u.front = NEW
                self.assertEqual(self.type("it"), "")
                self.settle()
            self.assertEqual("".join(m["text"] for m in self.told if m["t"] == "kept words"), "IT"[(took + 1) // 2:], took)
            self.assertTrue([m for m in self.told if m["t"] == "note"], took)
            self.assertFalse([x for x in tries[1:] if any(not up for _, up in x)], "no letter goes out a second time")
            self.assertEqual(bool(tries[1:]), took % 2 == 1)            # it went down there and did not come up
            self.assertEqual((self.bar.kept, self.bar.away), ([], None))

    def test_nothing_of_ours_comes_to_the_front_meanwhile(self):
        me, went = hands.Hands.__new__(hands.Hands), []
        me.pass_on = lambda tool, **a: went.append((tool, a["window_id"])) or dict(ok=True)
        self.enterContext(patch.object(hands.gaming, "closed", return_value=None))
        self.enterContext(patch.object(hands, "kind", return_value=""))
        self.type("no")
        self.assertEqual(me.call("bring_to_front", pid=1, window_id=NEW)["data"], dict(code="writing"))
        self.assertTrue(me.call("bring_to_front", pid=1, window_id=BAR)["ok"])
        self.assertEqual(writing.behind(), dict(show_cmd=4))
        self.bar.last = self.bar.opened = -99.
        self.assertTrue(me.call("bring_to_front", pid=1, window_id=NEW)["ok"])
        self.assertEqual((writing.behind(), went), ({}, [("bring_to_front", BAR), ("bring_to_front", NEW)]))

    def test_what_works_only_in_front_waits_until_he_has_sent_it(self):
        self.type("no")
        self.assertFalse(self.bar.wait(lambda: None, most=.05))
        threading.Timer(.1, lambda: self.bar.catches(writing.ENTER, 1, 0)).start()
        self.assertTrue(self.bar.wait(lambda: None, most=3))

    def test_a_stop_ends_that_wait(self):
        self.type("no")
        def stop(): raise InterruptedError
        self.assertRaises(InterruptedError, self.bar.wait, stop)

    def test_while_a_window_is_lent_he_loses_no_letter(self):
        with self.bar.lend():
            self.assertFalse(self.bar.keeps(NEW))
            self.type("no")
            self.u.front = NEW
            self.assertEqual(self.type("wait"), "")
            self.bar.changed()
            self.assertEqual(self.u.front, NEW)         # whoever lent it gives it back
            self.u.front = BAR
        self.settle()
        self.assertEqual("".join(chr(k) for k, up in self.u.sent if not up and k != 0xE8), "WAIT")


class Holds(unittest.TestCase):
    def setUp(self):
        self.u = Windows()
        self.enterContext(patch.object(letup, "u", self.u))
        self.me = hands.Hands.__new__(hands.Hands)
        self.at = []
        self.me.pass_on = lambda tool, **a: self.at.append((tool, bool(letup.down()))) or dict(ok=True)
        self.enterContext(patch.object(hands.gaming, "closed", return_value=None))
        self.enterContext(patch.object(hands, "kind", return_value=""))

    def test_a_press_waits_until_alt_is_up(self):
        for key in letup.KEYS:
            for tool in sorted(hands.ACTS):
                self.at.clear()
                self.u.down = {key}
                threading.Timer(.05, self.u.down.clear).start()
                self.me.call(tool, window_id=NEW, key="a", text="a", keys=["a"])
                self.assertEqual(self.at, [(tool, False)], (letup.KEYS[key], tool))

    def test_no_key_is_sent_to_get_his_alt_or_the_others_back(self):
        for key in letup.KEYS:
            self.u.sent.clear()
            self.u.down = {key}
            threading.Timer(.05, self.u.down.clear).start()
            letup.free()
            self.assertEqual(self.u.sent, [], hex(key))

    def test_what_only_looks_waits_for_nothing(self):
        self.u.down = {0xA4}
        start = time.perf_counter()
        self.me.call("get_window_state", window_id=NEW)
        self.assertLess(time.perf_counter() - start, .5)

    def test_in_the_middle_of_something_nothing_is_pressed_and_it_is_said(self):
        self.u.down = {0xA0, 1}                 # he marks something with shift and the mouse
        with patch.object(letup, "MOST", .05):
            with self.assertRaisesRegex(letup.Held, "Shift"):
                self.me.call("click", window_id=NEW)
        self.assertEqual(self.at, [])

    def test_a_stop_ends_the_wait(self):
        self.u.down = {0xA4}
        def stop(): raise InterruptedError
        with self.assertRaises(InterruptedError):
            letup.free(stop)

    def test_a_modifier_alone_or_with_his_talk_key_is_never_borrowed(self):
        for keys in ({0xA0}, {0xA2, 0xA4, ord("L")}, {0x5B}):
            self.u.down = keys
            with patch.object(letup, "MOST", .05), self.assertRaisesRegex(letup.Held, "nothing was pressed"):
                self.me.call("click", window_id=NEW)
            self.assertEqual((self.at, self.u.sent), ([], []))

    def test_a_new_modifier_after_the_final_check_cannot_delay_a_press(self):
        with letup.step():
            letup.before_checks(lambda: None)
            self.u.down = {0xA4}
            with patch.object(time, "sleep", side_effect=lambda _: self.u.down.clear()):
                with self.assertRaisesRegex(letup.Held, "Alt"):
                    self.me.call("click", window_id=NEW)
        self.assertEqual(self.at, [])
        self.assertEqual(self.u.down, {0xA4})

    def test_a_timeout_also_stops_the_steps_that_wait_directly(self):
        self.u.down = {0xA2}
        with patch.object(letup, "MOST", .05), self.assertRaisesRegex(letup.Held, "Ctrl"):
            letup.free()

    def test_a_held_key_ends_as_a_step_that_did_not_work(self):
        def press():
            raise letup.Held("he is holding Alt down")
        self.assertEqual(pilot.TerpPilot.knob(press)["text"], "he is holding Alt down")


class Vetoes(unittest.TestCase):
    def test_an_order_held_up_by_alt_is_still_his_to_cancel(self):
        import injection_test as rig

        class Mail(rig.Rig):
            def approve(self, what, item=""):
                self.asked.append(what)
                return True

        class Driver(hands.Hands):
            def __init__(self, window):
                self.window = window

            def pass_on(self, tool, **args):
                self.window.did.append((tool, self.window.rows[1]["label"]))
                return dict(ok=True, ms=1, text="", data={})

        for veto in ("Don't send it", "Please don't send my message", "changed", ""):
            with self.subTest(veto=veto):
                box = rig.Native(rig.button("Send"), title="Your mail", app="mail.exe")
                mail = Mail.__new__(Mail)
                held = iter((True, False))

                def down():
                    if not mail.asked:
                        return []
                    still = next(held, None)
                    if still:
                        return [0xA4]
                    if still is False:
                        if veto == "changed":
                            box.rows[1]["label"] = "Delete"
                        elif veto:
                            mail.L.bars.forbid({"send"}, set(), veto, time.perf_counter())
                    return []

                with patch.object(rig, "Driver", Driver), patch.object(letup, "down", down):
                    mail.__init__(box, [rig.click()], "Click Send")
                self.assertTrue(mail.asked)
                self.assertEqual(box.did, [] if veto else [("click", "Send")])


if __name__ == "__main__":
    unittest.main()
