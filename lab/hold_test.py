"""Owned effect barriers; real pilot methods, recording hands, no desktop or audio."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import threading
import time
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
import pilot


def fresh():
    return pilot.TerpPilot(Fake(), Fake(), lambda *a: True)


class Holds(unittest.TestCase):
    def test_abandoned_hold_ends_instead_of_acting(self):
        p = fresh()
        p.hold("ears", "unfinished stop", timeout=.015)
        with self.assertRaises(pilot.Halt):
            p.check()
        self.assertTrue(p.halted)

    def test_two_owners_and_stop_500_times(self):
        for _ in range(500):
            p = fresh()
            p.hold("ears", "speech", timeout=5)
            p.hold("question", "doubt", timeout=5)
            self.assertFalse(p.release("stranger"))
            start = threading.Barrier(4)
            def release(owner):
                start.wait()
                p.release(owner)
            def stop():
                start.wait()
                p.halted = True
            threads = [threading.Thread(target=release, args=(owner,)) for owner in ("ears", "question")]
            threads.append(threading.Thread(target=stop))
            for thread in threads:
                thread.start()
            start.wait()
            for thread in threads:
                thread.join(1)
                self.assertFalse(thread.is_alive())
            self.assertFalse(p.release("question"))
            p.hold("late", "late callback", timeout=5)
            with self.assertRaises(pilot.Halt):
                p.check()
            self.assertTrue(p.clear.is_set())

    def test_stop_during_hold_500_times(self):
        for _ in range(500):
            p, reached, result = fresh(), threading.Event(), []
            p.hold("ears", "speech", timeout=5)
            def work():
                reached.set()
                try:
                    p.check()
                    result.append("effect")
                except pilot.Halt:
                    result.append("stopped")
            t = threading.Thread(target=work)
            t.start()
            self.assertTrue(reached.wait(1))
            p.halted = True
            t.join(1)
            self.assertEqual(result, ["stopped"])

    def test_release_at_expiry_500_times(self):
        for _ in range(500):
            p, expired = fresh(), []
            with patch.object(pilot.time, "monotonic", return_value=10):
                p.hold("ears", "speech", timeout=5, on_expiry=lambda: expired.append(True))
            entry, start, released = p._holds["ears"], threading.Barrier(3), []
            def release():
                start.wait()
                released.append(p.release("ears"))
            def expire():
                start.wait()
                p._expire_hold("ears", entry)
            with patch.object(pilot.time, "monotonic", return_value=15):
                a, b = threading.Thread(target=release), threading.Thread(target=expire)
                a.start()
                b.start()
                start.wait()
                a.join(1)
                b.join(1)
            self.assertEqual(released, [False])
            self.assertTrue(p.halted)
            self.assertEqual(expired, [True])

    def test_release_resumes_and_old_timer_cannot_end_replacement(self):
        p = fresh()
        p.hold("ears", "first", timeout=5)
        old = p._holds["ears"]
        p.hold("ears", "replacement", timeout=5)
        p._expire_hold("ears", old)
        self.assertFalse(p.halted)
        self.assertTrue(p.release("ears"))
        p.check()

    def test_expiry_callback_is_outside_lock_and_never_resumes(self):
        p, result = fresh(), []
        def callback():
            t = threading.Thread(target=lambda: result.append(p.release("other")))
            t.start()
            t.join(1)
            result.append(not t.is_alive())
        p.hold("ears", "speech", timeout=.015, on_expiry=callback)
        with self.assertRaises(pilot.Halt):
            p.check()
        limit = time.monotonic() + 1
        while len(result) < 2 and time.monotonic() < limit:
            time.sleep(.001)
        self.assertEqual(result, [False, True])

    def test_effect_dispatches_wait_for_owner(self):
        for kind in ("click", "key", "type", "set", "scroll", "drag", "agent", "timer", "file", "addon", "retry"):
            with self.subTest(kind=kind):
                p, effects, entered = fresh(), [], threading.Event()
                p.hold("owner", "thinking", timeout=5)
                window = Fake(rows={1: dict(role="Edit", is_password=False)}, tap=lambda *a: effects.append(kind),
                              click=lambda *a: effects.append(kind), key=lambda *a: effects.append(kind),
                              write=lambda *a: effects.append(kind), set=lambda *a: effects.append(kind),
                              scroll=lambda *a: effects.append(kind), at=dict(window_id=1), snapshot="one")
                window.read = lambda: window
                p.hands.call = lambda *a, **k: effects.append(kind)
                step = dict(do=kind, id=1, keys="a", text="hello", value="hello", way="down")
                p.wanted = lambda s: ""
                p.services[kind] = lambda *a: effects.append(kind)
                p.sent_off = False
                def effect():
                    entered.set()
                    if kind in ("click", "key", "type", "set", "scroll"):
                        p.on_page(step, window, None)
                    elif kind == "retry":
                        p.put(dict(id=1), window, "hello")
                    else:
                        p.serve(step, None)
                with patch.object(pilot.undo, "before", return_value=None), patch.object(pilot.small, "flags"), patch.object(pilot.undo, "after", return_value=None):
                    t = threading.Thread(target=effect)
                    t.start()
                    self.assertTrue(entered.wait(1))
                    time.sleep(.002)
                    self.assertEqual(effects, [])
                    p.release("owner")
                    t.join(1)
                    self.assertFalse(t.is_alive())
                    self.assertEqual(effects, [kind])


if __name__ == "__main__":
    unittest.main()
