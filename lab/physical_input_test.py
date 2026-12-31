"""Pure tests: no windows, hooks or synthetic input on the test host."""
import testpc          # also when run as a file
import ast
from contextlib import contextmanager, nullcontext
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import random
import re
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import physical


class Fake:
    interrupted = ""
    def __init__(self):
        self.events, self.armed, self.keys = [], {}, set()
        self.at, self.front = (0, 0), 7
        self.words, self.pos, self.identity = "", 0, (7, 8)
        self.lose, self.fail, self.insert, self.readable = False, None, "", True
        self.surrogate = None
    def open(self): pass
    def close(self): self.emergency()
    def foreground(self): return self.front
    def layout(self): return ((-100, -100, 400, 300), ((-100, -100, 300, 200),), 1)
    def where(self): return self.at
    def point(self, x, y, target): pass
    def side(self, side): return side
    def down(self, token): return token in self.keys
    def scan(self, vk): return vk
    def arm(self, token, event): self.armed[token] = event
    def disarm(self, token): self.armed.pop(token)
    def emergency(self):
        for token in self.armed:
            self.keys.discard(token)
        self.armed.clear()
    def send(self, event):
        self.events.append(event)
        if event == self.fail:
            raise physical.DeliveryError("receipt missing")
        kind, x, y, data, flags = event
        if kind == 0 and flags & 1:
            self.at = (x * 400 // 65536 - 100, y * 300 // 65536 - 100)
        if kind == 0 and flags in (2, 8, 32): self.keys.add(("button", {2: 1, 8: 2, 32: 4}[flags]))
        if kind == 0 and flags in (4, 16, 64): self.keys.discard(("button", {4: 1, 16: 2, 64: 4}[flags]))
        if kind == 1 and flags & 8:
            (self.keys.discard if flags & 2 else self.keys.add)(("key", y))
            if not flags & 2 and y == 8:
                self.words, self.pos = self.words[:self.pos - 1] + self.words[self.pos:], self.pos - 1
            if not flags & 2 and y == 13 and not self.lose:
                char = "\n" + self.insert
                self.words = self.words[:self.pos] + char + self.words[self.pos:]
                self.pos += len(char)
        if kind == 1 and flags == 4 and not self.lose:
            if 0xD800 <= y <= 0xDBFF:
                self.surrogate = y
                return
            char = chr(y) if self.surrogate is None else bytes([self.surrogate & 255, self.surrogate >> 8, y & 255, y >> 8]).decode("utf-16-le")
            self.surrogate = None
            char = physical.tidy(char)
            if char == "\n": char += self.insert
            self.words = self.words[:self.pos] + char + self.words[self.pos:]
            self.pos += len(char)
    def text_state(self):
        return physical.TextState(self.identity, (self.pos,), self.words if self.readable else None, self.pos, self.pos)


class InputTests(unittest.TestCase):
    def test_late_window_cannot_receive_a_press(self):
        class Late(Fake):
            def point(self, x, y, target):
                if target and self.armed:
                    raise physical.DeliveryError("covered")
        b = Late()
        with physical.Session(7, backend=b) as h:
            with self.assertRaisesRegex(physical.DeliveryError, "covered"):
                h.click(0, 0)
        self.assertEqual(b.events, [])

    def bar(self, card=None):
        """TerpPilot's own bar: a clear window over all of it takes the mouse while the mouse is over what shows, and lets go a moment after it has left. card: what shows of it."""
        class Bar(Fake):
            left = 0
            def shows(self, x, y):
                return y > 150 or card is not None and card[0] <= x < card[2] and card[1] <= y < card[3]
            def point(self, x, y, target):
                if not self.shows(*self.at):
                    self.left += 1              # it looks where the mouse is now and then
                if target and self.left < 3:
                    raise physical.Covered("my own bar")
        b = Bar()
        b.at = 20, 180                          # he has just clicked its yes
        return b

    def test_our_own_bar_lets_a_press_through(self):
        b = self.bar()
        with physical.Session(7, backend=b) as h:
            h.click(100, 50)
            self.assertEqual(h.where(), (100, 50))
        self.assertEqual([e[4] for e in b.events if e[4] in (2, 4)], [2, 4])

    def test_what_shows_of_the_bar_is_never_pressed(self):
        b = self.bar(card=(50, 0, 150, 200))
        with physical.Session(7, backend=b) as h:
            with self.assertRaises(physical.Covered):
                h.click(100, 50)
            self.assertEqual(h.where(), (20, 180))          # and his mouse is where he left it
        self.assertEqual([e for e in b.events if e[4] in (2, 4)], [])

    def test_blender_waits_for_the_approved_window_after_yes(self):
        import blender_setup as setup
        window = types.SimpleNamespace(at=dict(window_id=7, pid=8))
        clock = self.enterContext(patch.object(setup, "time"))
        clock.monotonic.return_value = 0
        def advance(seconds):
            clock.monotonic.return_value += seconds
        clock.sleep.side_effect = advance
        native = self.enterContext(patch.object(setup, "native"))
        native.kind.return_value = "GHOST_WindowClass"
        native.titles.return_value = [(7, 8, "scene")]
        self.enterContext(patch.object(setup.privacy, "program", return_value="blender.exe"))
        self.enterContext(patch.object(setup.gaming, "keys_free"))
        ready = self.enterContext(patch.object(setup, "ready", return_value=True))
        native.u.GetForegroundWindow.side_effect = lambda: 9 if clock.monotonic() < .1 else 7
        setup.install(window, {}, lambda: True)
        self.assertLess(clock.monotonic(), .2)
        ready.assert_called_once_with(8)
        ready.reset_mock()
        start = clock.monotonic()
        native.u.GetForegroundWindow.side_effect = lambda: 9
        with self.assertRaises(setup.pc.Trouble):
            setup.install(window, {}, lambda: True)
        self.assertAlmostEqual(clock.monotonic() - start, 3)
        native.u.GetForegroundWindow.side_effect = lambda: 7
        native.titles.return_value = [(7, 99, "scene")]
        with self.assertRaises(setup.pc.Trouble):
            setup.install(window, {}, lambda: True)
        ready.assert_not_called()

    def test_the_helper_goes_beside_an_open_card(self):
        import blender_setup
        for card in (None, (50, 0, 150, 200)):
            b = self.bar(card)
            with physical.Session(7, backend=b) as h:
                point = blender_setup.over(h, (-100, -100, 300, 200))
                self.assertEqual(h.where(), point)
                self.assertFalse(b.shows(*point))
        b = self.bar(card=(-100, -100, 300, 200))
        with physical.Session(7, backend=b) as h, self.assertRaisesRegex(Exception, "My own bar"):
            blender_setup.over(h, (-100, -100, 300, 200))

    @unittest.skipUnless(sys.platform == "win32", "Windows double-click settings")
    def test_drag_after_click_is_not_double_click(self):
        import strokes
        presses = []
        class Timed(Fake):
            def send(self, event):
                if event[4] == 2:
                    presses.append(time.monotonic())
                super().send(event)
        b = Timed()
        with physical.Session(7, backend=b) as h:
            h.click(22, 24)
        with physical.Session(7, backend=b) as h:
            strokes.Real(h).stroke([(22, 24), (150, 60)], 80)
        gap = presses[1] - presses[0]
        print("click to drag down, ms:", round(gap * 1000, 1))
        self.assertGreater(gap * 1000, c.windll.user32.GetDoubleClickTime())

    def test_confirmed_releases_do_not_wait_for_python_teardown(self):
        backend = physical.Windows.__new__(physical.Windows)
        backend.helper_armed, backend.helper_uncertain = set(), False
        backend.thread_id = backend.thread = None
        called = threading.Event()
        main = threading.get_ident()
        threads = []
        def wait(timeout):
            threads.append(threading.get_ident())
            called.set()
            return 0
        backend.helper = types.SimpleNamespace(stdin=types.SimpleNamespace(close=lambda:None),wait=wait)
        backend.close()
        self.assertTrue(called.wait(1))
        self.assertNotEqual(threads,[main])

    def test_unconfirmed_releases_still_wait_for_helper(self):
        backend = physical.Windows.__new__(physical.Windows)
        backend.helper_armed, backend.helper_uncertain = {("key",17)}, True
        backend.thread_id = backend.thread = None
        threads = []
        def wait(timeout):
            threads.append(threading.get_ident())
            return 0
        backend.helper = types.SimpleNamespace(stdin=types.SimpleNamespace(close=lambda:None),wait=wait)
        backend.close()
        self.assertEqual(threads,[threading.get_ident()])
    def test_edit_context_value_is_cursor_evidence_not_document_text(self):
        backend = physical.Windows.__new__(physical.Windows)
        backend.hwnd, backend.projected = 7, True
        backend.u = types.SimpleNamespace(GetWindowThreadProcessId=lambda *args: 2)
        backend.gui = lambda: types.SimpleNamespace(focus=3, caret=None)
        backend.reader = lambda: ((9,), "\n", 0, 0)
        state = backend.text_state()
        self.assertIsNone(state.text)
        self.assertEqual(state.caret, (0, 0))

    def test_paste_cursor_only_does_not_claim_exact_readback(self):
        class Projected(Fake):
            pasteable = True
            def __init__(self):
                super().__init__()
                self.readable = False
            @contextmanager
            def clipboard(self, text):
                self.pasted = text
                yield
            def send(self, event):
                super().send(event)
                if event == (1,0,86,0,8):
                    self.words = self.pasted
                    self.pos = len(self.pasted)
        backend = Projected()
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            result = session.text("a\nb")
        self.assertEqual(backend.words, "a\nb")
        self.assertFalse(result.exact)
        self.assertEqual((result.delivered,result.verified),(3,0))
    def test_stop_finishes_emoji_but_focus_change_does_not(self):
        for same_target, count in ((True,1),(False,0)):
            allowed = True
            receipt = physical.Batch([None]*6,{3:1,5:2},lambda:allowed,threading.Event(),target=lambda:same_target)
            self.assertTrue(receipt.observe(False))
            self.assertTrue(receipt.observe(True))
            allowed = False
            self.assertEqual(receipt.observe(False),same_target)
            self.assertTrue(receipt.observe(True))
            self.assertFalse(receipt.observe(False))
            self.assertTrue(receipt.observe(True))
            self.assertEqual(receipt.delivered,count)

    def test_batch_stops_each_down_but_passes_releases(self):
        allowed = True
        receipt = physical.Batch([None]*6, {1:1,3:2,5:3}, lambda: allowed, threading.Event())
        self.assertTrue(receipt.observe(False))
        self.assertTrue(receipt.observe(True))
        allowed = False
        self.assertFalse(receipt.observe(False))
        self.assertTrue(receipt.observe(True))
        self.assertFalse(receipt.observe(False))
        self.assertTrue(receipt.observe(True))
        self.assertEqual(receipt.delivered, 1)
        self.assertTrue(receipt.seen.is_set())

    def test_long_text_uses_bounded_receipted_runs(self):
        class Runs(Fake):
            def __init__(self):
                super().__init__()
                self.sizes = []
            def characters(self, text, permit, target):
                self.sizes.append(len(text))
                for char in text:
                    self.assert_permit = permit()
                    if not self.assert_permit: return 0, False
                    for unit in physical.units(char):
                        self.send((1,0,unit,0,4))
                        self.send((1,0,unit,0,6))
                return len(text), True
        backend = Runs()
        text = "abcdef\U0001f642" * 714 + "xy"
        with physical.Session(7, backend=backend) as session:
            result = session.text(text, method="keys")
        self.assertEqual(backend.words,text)
        self.assertEqual(result.verified,5000)
        self.assertLess(len(backend.sizes),50)
        self.assertLessEqual(max(backend.sizes),128)
    def test_paste_verified_once_and_clipboard_restored(self):
        class Paste(Fake):
            pasteable = True
            clipboard_value = "his original"
            @contextmanager
            def clipboard(self, text):
                old, self.clipboard_value = self.clipboard_value, text
                try: yield
                finally: self.clipboard_value = old
            def send(self, event):
                super().send(event)
                if event == (1, 0, 86, 0, 8):
                    self.words = self.words[:self.pos] + self.clipboard_value + self.words[self.pos:]
                    self.pos += len(self.clipboard_value)
        backend = Paste()
        text = ("word\t\U0001f642\n" * 625)[:5000]
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            result = session.text(text)
        self.assertEqual(backend.words, text)
        self.assertEqual((result.verified, result.method), (len(text), "paste"))
        self.assertEqual(backend.clipboard_value, "his original")
        self.assertEqual(sum(e == (1, 0, 86, 0, 8) for e in backend.events), 1)

    def test_unknown_paste_route_sends_nothing(self):
        backend = Fake()
        with physical.Session(7, backend=backend) as session:
            with self.assertRaisesRegex(physical.DeliveryError, "safe paste route"):
                session.text("hello", method="paste")
        self.assertFalse(backend.events)

    def test_paste_failure_never_falls_back_to_keys(self):
        class NoPaste(Fake):
            pasteable = True
            @contextmanager
            def clipboard(self, text):
                yield
        backend = NoPaste()
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            with patch.object(physical.time, "monotonic", side_effect=range(100)):
                with self.assertRaisesRegex(physical.DeliveryError, "no retry"):
                    session.text("hello")
        self.assertFalse(any(e[4] == 4 for e in backend.events))
    def test_uia_empty_object_is_not_literal_text(self):
        class Range:
            def __init__(self, text): self.text = text
            def GetText(self, count): return self.text
            def Clone(self): return Range(self.text)
            def MoveEndpointByRange(self, *args): self.text = ""
        selection = types.SimpleNamespace(Length=1, GetElement=lambda n: Range(""))
        text = types.SimpleNamespace(DocumentRange=Range("\ufffc"), GetSelection=lambda: selection)
        value = types.SimpleNamespace(CurrentValue="")
        element = types.SimpleNamespace(CurrentIsPassword=False, GetRuntimeId=lambda: (1, 2))
        element.GetCurrentPattern = lambda kind: types.SimpleNamespace(QueryInterface=lambda _: text if kind == 10014 else value)
        page = types.SimpleNamespace(
            client=lambda: types.SimpleNamespace(GetFocusedElement=lambda: element),
            U=types.SimpleNamespace(IUIAutomationTextPattern=object(), IUIAutomationValuePattern=object()),
            comtypes=types.SimpleNamespace(COMError=RuntimeError))
        backend = physical.Windows.__new__(physical.Windows)
        backend.u = types.SimpleNamespace(GetClassNameW=lambda *args: 0, GetWindowLongW=lambda *args: 0)
        with patch.dict(sys.modules, {"page": page}):
            reader = backend.text_reader(1)
            self.assertEqual(reader(), (((1, 2),), "", 0, 0))
            value.CurrentValue = "\ufffc"
            self.assertEqual(reader(), (((1, 2),), "\ufffc", 0, 0))
            text.DocumentRange = Range("hello\n\n")
            value.CurrentValue = "hello\n"
            self.assertEqual(reader(), (((1, 2),), "hello\n", 0, 0))
    def test_exact_pixels_negative_monitors_and_scaling(self):
        rng = random.Random(73)
        for size in (1920, 2560, 3840, 5120, 7680, 65536):
            for p in [0, size - 1] + [rng.randrange(size) for _ in range(1000)]:
                n = physical.absolute(p - 3840, -3840, size)
                self.assertEqual(n * size // 65536, p)
        with self.assertRaises(physical.DeliveryError): physical.absolute(-1, 0, 1920)

    def test_mouse_receipts_survive_windows_dword_roundtrip(self):
        backend = physical.Windows.__new__(physical.Windows)
        backend.pending, backend.serial = {}, (1 << 50) - 1
        def send(count, address, size):
            packet = c.cast(address, c.POINTER(physical.Input)).contents
            receipt = packet.payload.mouse.extra & 0xFFFFFFFF
            self.assertNotEqual(receipt, 0)
            backend.pending[receipt][1].set()
            return 1
        backend.u = types.SimpleNamespace(SendInput=send)
        backend.send((0, 100, 200, 0, 0xE001))
        self.assertFalse(backend.pending)

    def test_same_pixel_does_not_wait_for_nonexistent_move(self):
        backend = Fake()
        with physical.Session(7, backend=backend) as session:
            session.move(0, 0)
        self.assertFalse(backend.events)

    def test_stop_while_arming_prevents_down(self):
        backend = Fake()
        arm = backend.arm
        def interrupted(token, event):
            arm(token, event)
            backend.interrupted = "user input during helper acknowledgement"
        backend.arm = interrupted
        with physical.Session(7, backend=backend) as session:
            with self.assertRaises(physical.DeliveryError):
                session.key(65)
        self.assertEqual(backend.events, [(1, 0, 65, 0, 10)])
        self.assertFalse(backend.armed)

    def test_autocomplete_selection_removed(self):
        class Complete(Fake):
            selected = 0
            def send(self, event):
                if event == (1, 0, 8, 0, 8) and self.selected:
                    self.events.append(event)
                    self.words = self.words[:self.pos] + self.words[self.selected:]
                    self.selected = 0
                    return
                super().send(event)
                if event == (1, 0, ord("a"), 0, 4):
                    self.words, self.pos, self.selected = "alpha", 1, 5
            def text_state(self):
                return physical.TextState(self.identity, (self.pos,), self.words, self.pos, self.selected or self.pos)
        backend = Complete()
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            result = session.text("ab" + chr(9) + chr(10) + "c")
        self.assertEqual(backend.words, "ab" + chr(9) + chr(10) + "c")
        self.assertEqual(result.verified, 5)

    def test_smart_backspace_does_not_erase_newline(self):
        class Smart(Fake):
            def send(self, event):
                if event == (1, 0, 8, 0, 8) and self.words[:self.pos].endswith(" "):
                    self.events.append(event)
                    left = self.words[:self.pos].rstrip(" ")
                    self.words, self.pos = left + self.words[self.pos:], len(left)
                    return
                super().send(event)
        backend = Smart()
        backend.insert = "    "
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            session.text("x" + chr(10) + "  y")
        self.assertEqual(backend.words, "x" + chr(10) + "  y")

    def test_newline_reaches_keyboard_driven_editor(self):
        class KeyboardEditor(Fake):
            def send(self, event):
                if event == (1, 0, 13, 0, 4):
                    self.events.append(event)
                    return
                super().send(event)
        backend = KeyboardEditor()
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            result = session.text("a\nb")
        self.assertEqual(backend.words, "a\nb")
        self.assertEqual(result.verified, 3)

    def test_long_unicode_exact(self):
        text = ("a\U0001f600e\u0301\t\n" * 834)[:5000]
        backend = Fake()
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            result = session.text(text)
        self.assertEqual(backend.words, text)
        self.assertEqual((result.delivered, result.verified), (5000, 5000))

    def test_dropped_character_is_not_retried(self):
        backend = Fake()
        backend.lose = True
        with physical.Session(7, backend=backend) as session:
            with patch.object(physical.time, "monotonic", side_effect=range(100)):
                with self.assertRaisesRegex(physical.DeliveryError, "0/3 characters read back; 1 delivered"):
                    session.text("abc")
        self.assertEqual(len(backend.events), 2)

    def test_auto_indent_removed_not_duplicated(self):
        backend = Fake()
        backend.insert = "  "
        with physical.Session(7, backend=backend) as session:
            session.pause = lambda seconds: session.guard()
            session.text("x\n  y")
        self.assertEqual(backend.words, "x\n  y")

    def test_caret_only_never_claims_readback(self):
        backend = Fake()
        backend.readable = False
        with physical.Session(7, backend=backend) as session:
            result = session.text("hello")
        self.assertEqual(result.delivered, 5)
        self.assertEqual(result.verified, 0)
        self.assertFalse(result.exact)

    def test_foreground_change_blocks_next_event(self):
        backend = Fake()
        with physical.Session(7, backend=backend) as session:
            session.key(17)
            backend.front = 8
            with self.assertRaisesRegex(physical.DeliveryError, "front window"):
                session.key(65)
        self.assertEqual(backend.events, [(1, 0, 17, 0, 8), (1, 0, 17, 0, 10)])

    def test_missing_receipt_still_releases(self):
        backend = Fake()
        backend.fail = (0, 0, 0, 0, 2)
        with self.assertRaisesRegex(physical.DeliveryError, "receipt missing"):
            with physical.Session(7, backend=backend) as session:
                session.button("left", True)
        self.assertEqual(backend.events[-1], (0, 0, 0, 0, 4))
        self.assertFalse(backend.armed)

    def test_two_hundred_random_stops_release(self):
        rng = random.Random(51)
        for _ in range(200):
            backend = Fake()
            with physical.Session(7, backend=backend) as session:
                for key in (17, 16, 65)[:rng.randrange(4)]: session.key(key)
                if rng.randrange(2): session.button("left", True)
                if rng.randrange(2): backend.interrupted = "user input"
                physical.stop_all()
                with self.assertRaises(physical.DeliveryError): session.key(66)
            self.assertFalse(backend.keys)
            self.assertFalse(backend.armed)

    def test_user_held_key_not_released(self):
        backend = Fake()
        backend.keys.add(("key", 17))
        with self.assertRaisesRegex(physical.DeliveryError, "already held"):
            with physical.Session(7, backend=backend):
                self.fail("must refuse before input")
        self.assertFalse(backend.events)
        self.assertFalse(backend.armed)
        self.assertIn(("key", 17), backend.keys)

    def test_focus_change_stops_text_with_progress(self):
        backend = Fake()
        original = backend.send
        def send(event):
            original(event)
            if backend.words == "a": backend.identity = (7, 9)
        backend.send = send
        with physical.Session(7, backend=backend) as session:
            with self.assertRaisesRegex(physical.DeliveryError, "text box changed.*0/3"):
                session.text("abc")
        self.assertEqual(backend.words, "a")

    def test_isolated_surrogate_sends_nothing(self):
        backend = Fake()
        with physical.Session(7, backend=backend) as session:
            with self.assertRaises(UnicodeEncodeError): session.text("x\ud800")
        self.assertFalse(backend.events)

    def test_front_path_accepts_long_text(self):
        # Compile the production function with dependency doubles, not a rewritten
        # copy. It needs no app imports, COM, driver or foreground window.
        source = ast.parse((ROOT / "src/deaf.py").read_text("utf-8"))
        front = [n for n in source.body if isinstance(n, ast.FunctionDef) and n.name in ("front", "lend")]
        received = []
        class Hand:
            def __init__(self, *args, **kwargs):
                self.backend = types.SimpleNamespace(text_state=lambda: None)
                self.at = (0, 0)
            def where(self): return self.at
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def text(self, text):
                received.append(text)
                self.progress = physical.Progress(len(text), len(text), len(text), True)
                return self.progress
        focus = types.SimpleNamespace(ms=0, back=True)
        scope = dict(c=c, w=w, re=re, physical=types.SimpleNamespace(Session=Hand),
                     itself=lambda h: False,
                     u=types.SimpleNamespace(GetCursorPos=lambda p: 1, GetForegroundWindow=lambda: 7),
                     native=types.SimpleNamespace(untouched=lambda: 1, keep_focus=lambda *a: nullcontext(focus)),
                     gaming=types.SimpleNamespace(keys_free=lambda: None), outcome=lambda r: r,
                     writing=types.SimpleNamespace(bar=types.SimpleNamespace(wait=lambda *a, **k: True)),
                     watched=lambda h, what, how, go: go(), first=lambda h: False)
        exec(compile(ast.Module(body=front, type_ignores=[]), "deaf.py", "exec"), scope)
        calls = []
        def call(tool, **args):
            calls.append(tool)
            if tool == "type_text": received.append(args["text"])
            return dict(ok=True, text="")
        def knob(fn, *args):
            try: return dict(ok=True, back=fn(*args))
            except ValueError as exc: return dict(ok=False, text=str(exc))
        me = types.SimpleNamespace(hands=types.SimpleNamespace(call=call), check=lambda: None, knob=knob, focus_ms=0)
        result = scope["front"](me, types.SimpleNamespace(at={"window_id": 7}, app="synthetic.exe"), "type_text", {"text": "x" * 5000})
        self.assertTrue(result["ok"], result)
        self.assertEqual(received, ["x" * 5000])
        self.assertEqual(calls, ["bring_to_front"])


if __name__ == "__main__":
    unittest.main()
