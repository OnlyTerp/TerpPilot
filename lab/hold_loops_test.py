"""Repeated native effects, with recording transports only: no windows/input/audio."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import contextlib
import threading
import time
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
import pilot
import held
import glide
import roll
import page
import deaf


def until(f):
    end = time.monotonic() + 1
    while not f() and time.monotonic() < end:
        time.sleep(.001)
    return bool(f())


def fresh():
    return pilot.TerpPilot(Fake(), Fake(), lambda *a: True)


class Loops(unittest.TestCase):
    def test_backgrounds_started_after_an_old_job_stop_run_hold_and_stop(self):
        for kind in ("held", "glide", "scroll"):
            with self.subTest(kind=kind), contextlib.ExitStack() as stack:
                p, sent = fresh(), []
                p.halted = True
                p.gone = lambda: True
                helper = Fake(stdin=Fake(write=lambda _: None, close=lambda: None), wait=lambda: None)
                stack.enter_context(patch.object(held.subprocess, "Popen", return_value=helper))
                for name, value in (("IsWindow", True), ("IsIconic", False), ("IsHungAppWindow", False), ("GetAsyncKeyState", 0)):
                    stack.enter_context(patch.object(roll.u, name, return_value=value))
                stack.enter_context(patch.object(held, "FIRST", .005))
                stack.enter_context(patch.object(held, "NEXT", .005))
                if kind == "held":
                    it = held.Held(1, 1, "key", lambda data, **_: sent.extend(data), ["down"], ["up"], ["repeat"], gate=p.background())
                    stop = held.let_go
                    thread = it.thread
                elif kind == "glide":
                    at = [50, 50]
                    def put(x, y):
                        at[:] = round(x), round(y)
                        sent.append(tuple(at))
                        return tuple(at)
                    it = glide.Glide(Fake(where=lambda: tuple(at), put=put), [dict(x=0, y=0, w=500, h=500, scale=1)], (1, 0), gate=p.background())
                    stop = glide.let_go
                    thread = it.thread
                else:
                    r = p.roll
                    r.on, r.starts = True, 1
                    window = Fake(at=dict(window_id=1), doc=Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=100, bottom=100)))
                    stack.enter_context(patch.object(roll.native, "free", return_value=(1, 1)))
                    stack.enter_context(patch.object(page, "depth", return_value=50))
                    stack.enter_context(patch.object(page, "turns_at", return_value=True))
                    stack.enter_context(patch.object(roll.u, "PostMessageW", side_effect=lambda *a: sent.append(a)))
                    thread = threading.Thread(target=r.run, args=(window, -1, 1, lambda: False, lambda: False))
                    stop = r.stop
                    thread.start()
                try:
                    self.assertTrue(until(lambda: sent), "new background owner was killed by the previous job")
                    self.assertTrue(p.halted, "starting a background must not revive the old job")
                    self.assertTrue(p.hold("speech", "uncertain stop", timeout=5))
                    time.sleep(.04)
                    count = len(sent)
                    time.sleep(.02)
                    self.assertEqual(len(sent), count)
                    p.release("speech")
                    self.assertTrue(until(lambda: len(sent) > count))
                    p.halted = True
                    stop()
                    thread.join(1)
                    self.assertFalse(thread.is_alive())
                    count = len(sent)
                    time.sleep(.02)
                    self.assertEqual(len(sent), count)
                finally:
                    p.halted = True
                    stop()
                    thread.join(1)

    def test_held_key_releases_for_hold_then_resumes(self):
        p, sent = fresh(), []
        helper = Fake(stdin=Fake(write=lambda _: None, close=lambda: None), wait=lambda: None)
        with patch.object(held.subprocess, "Popen", return_value=helper), patch.object(held, "FIRST", .005), patch.object(held, "NEXT", .005), \
             patch.object(held.u, "IsWindow", return_value=True), patch.object(held.u, "IsIconic", return_value=False), patch.object(held.u, "IsHungAppWindow", return_value=False):
            h = held.Held(1, 1, "key", lambda data, **_: sent.extend(data), ["down"], ["up"], ["repeat"], gate=p.background())
            try:
                self.assertTrue(until(lambda: "repeat" in sent))
                p.hold("owner", "uncertain stop", timeout=5)
                self.assertTrue(until(lambda: sent[-1] == "up"))
                at = len(sent)
                time.sleep(.02)
                self.assertEqual(len(sent), at)
                p.release("owner")
                self.assertTrue(until(lambda: sent.count("down") == 2))
                p.hold("owner", "second hold", timeout=5)
                self.assertTrue(until(lambda: sent[-1] == "up"))
                p.halted = True
                h.thread.join(1)
                self.assertFalse(h.thread.is_alive())
                self.assertEqual(sent[-1], "up")
            finally:
                p.halted = True
                held.let_go()

    def test_glide_waits_and_can_stop_without_releasing_other_owner(self):
        p, moved, at = fresh(), [], [50, 50]
        def put(x, y):
            at[:] = round(x), round(y)
            moved.append(tuple(at))
            return tuple(at)
        p.hold("owner", "speech", timeout=5)
        g = glide.Glide(Fake(where=lambda: tuple(at), put=put), [dict(x=0, y=0, w=500, h=500, scale=1)], (1, 0), gate=p.background())
        try:
            time.sleep(.03)
            self.assertEqual(moved, [])
            p.release("owner")
            self.assertTrue(until(lambda: moved))
            p.hold("owner", "speech", timeout=5)
            time.sleep(.03)
            before = list(moved)
            time.sleep(.02)
            self.assertEqual(moved, before)
            glide.let_go()
            g.thread.join(1)
            self.assertFalse(g.thread.is_alive())
            self.assertFalse(p.clear.is_set())
        finally:
            p.halted = True
            glide.let_go()

    def test_scroll_loop_waits_before_posting(self):
        p, sent = fresh(), []
        r = p.roll
        r.on, r.starts = True, 1
        doc = Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=100, bottom=100))
        window = Fake(at=dict(window_id=1), doc=doc)
        p.hold("owner", "speech", timeout=5)
        with patch.object(roll.native, "free", return_value=(1, 1)), patch.object(page, "depth", return_value=50), \
             patch.object(page, "turns_at", return_value=True), patch.object(roll.u, "IsWindow", return_value=True), \
             patch.object(roll.u, "IsIconic", return_value=False), patch.object(roll.u, "GetAsyncKeyState", return_value=0), \
             patch.object(roll.u, "PostMessageW", side_effect=lambda *a: sent.append(a)):
            t = threading.Thread(target=r.run, args=(window, -1, 1, lambda: False, lambda: False))
            t.start()
            try:
                time.sleep(.03)
                self.assertEqual(sent, [])
                p.release("owner")
                self.assertTrue(until(lambda: sent))
                p.hold("owner", "speech", timeout=5)
                r.stop()
                t.join(1)
                self.assertFalse(t.is_alive())
            finally:
                p.halted = True
                r.stop()
                t.join(1)

    def test_a_window_that_enter_closes_is_a_press_that_went_out(self):
        import popup
        p, sent, there = fresh(), [], [True]
        p.focus_ms = 0
        p.hands.call = lambda tool, **kwargs: dict(ok=True, text="")

        def chord(keys):
            sent.append(keys)
            there[0] = False                    # Godot's Command Palette is gone with it

        def whole(hwnd):
            if not there[0]:
                raise popup.strokes.Trouble("I cannot see this window")
            return None, (0, 0), {}
        focus = lambda hwnd, restore: contextlib.nullcontext(Fake(ms=0, back=True, before=2))
        hand = Fake(chord=chord, pause=lambda s: None, where=lambda: (0, 0), at=(0, 0), backend=Fake(interrupted=False))
        with patch.object(deaf.physical, "Session", lambda *a, **k: contextlib.nullcontext(hand)), patch.object(deaf.native, "keep_focus", focus), patch.object(deaf.native, "untouched", return_value=10), \
             patch.object(deaf.gaming, "keys_free"), patch.object(deaf.u, "GetForegroundWindow", return_value=1), patch.object(deaf.u, "GetCursorPos"), patch.object(deaf, "itself", return_value=True), \
             patch.object(deaf.knobs, "tops", return_value=[]), patch.object(popup, "spot", return_value=None), patch.object(popup, "whole", whole), \
             patch.object(deaf, "watched", side_effect=lambda hwnd, what, how, f: f()):
            r = deaf.front(p, Fake(at=dict(window_id=1, pid=5)), "press_key", dict(window_id=1, key="enter"))
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(sent), 1)

    def test_foreground_retry_waits_and_restoration_is_not_blocked(self):
        p, sent, waiting = fresh(), [], threading.Event()
        p.focus_ms = 0
        def call(tool, **kwargs):
            sent.append((tool, kwargs.get("window_id")))
            return dict(ok=True, text="")
        p.hands.call = call
        @contextlib.contextmanager
        def focus(hwnd, restore):
            p.hold("owner", "speech before foreground retry", timeout=5)
            waiting.set()
            try:
                yield Fake(ms=0, back=True)
            finally:
                restore(window_id=2)
        @contextlib.contextmanager
        def physical(hwnd, check, own=False):
            check()
            yield Fake(chord=lambda keys: sent.append(("press_key", hwnd)), where=lambda: (0, 0), at=(0, 0), backend=Fake(interrupted=False))
        window = Fake(at=dict(window_id=1))
        with patch.object(deaf.physical, "Session", physical), patch.object(deaf.native, "keep_focus", focus), patch.object(deaf.native, "untouched", return_value=10), \
             patch.object(deaf.gaming, "keys_free"), patch.object(deaf.u, "GetForegroundWindow", return_value=1), \
             patch.object(deaf.u, "GetCursorPos"), patch.object(deaf, "watched", side_effect=lambda hwnd, what, how, f: f()):
            t = threading.Thread(target=lambda: deaf.front(p, window, "press_key", dict(window_id=1, key="a")))
            t.start()
            try:
                self.assertTrue(waiting.wait(1))
                time.sleep(.02)
                self.assertEqual(sent, [])
                p.release("owner")
                t.join(1)
                self.assertEqual(sent, [("bring_to_front", 1), ("press_key", 1), ("bring_to_front", 2)])
            finally:
                p.halted = True
                t.join(1)


if __name__ == "__main__":
    unittest.main()
