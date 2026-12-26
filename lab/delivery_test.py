"""Delivery checks and retries on in-memory pages. No browser, network, model or real key presses."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pilot
import proof


def page(text, status="", label="Message", box=1):
    rows = [dict(id=box, role="Edit", label=label, value=text, focused=True),
            dict(id=2, role="Button", label="Send")]
    if status:
        rows.append(dict(id=3, role="Text", label=status))
    w = Fake(tap=True, at=dict(window_id=42), url="https://chat.invalid/", body=rows, rows={r["id"]: r for r in rows})
    w.read, w.cursor = lambda: w, lambda: rows[0]
    return w


def send(text, keys="", draft=False, label="Message"):
    step = dict(do="key", keys=keys) if keys else dict(do="click", id=2)
    return proof.Press(step, keys or "Send", page(text, label=label), [] if draft else [dict(do="set", id=1, value=text)])


class Delivery(unittest.TestCase):
    def test_pending_outlives_wait(self):
        for text, keys, draft in (("OK", "", False), ("hello", "ctrl+enter", False), ("hello", "", True), ("OK", "enter", True)):
            with self.subTest(text=text, keys=keys, draft=draft):
                p, queued = send(text, keys, draft), page("", "Queued")
                self.assertTrue(p.clears(dict(changed=1)))
                self.assertTrue(p.busy(queued))
                p.slow -= 11
                self.assertFalse(p.busy(queued))
                self.assertTrue(p.pending)
                self.assertFalse(p.arrived(queued))
                self.assertFalse(p.busy(page("", "Sent")))
                self.assertFalse(p.pending)

    def test_confirmed_reply_with_and_without_queue(self):
        p, w = send("OK", "ctrl+enter"), page("", "Working...")
        w.rows[4] = dict(id=4, role="Button", label="Stop generating")
        w.body.extend([w.rows[4], dict(id=5, role="Text", label="OK")])
        self.assertTrue(p.sent(w))
        self.assertFalse(p.arrived(w))
        p.since -= p.GRACE
        self.assertTrue(p.arrived(w))
        w.body.append(dict(id=6, role="Text", label="Queued"))
        self.assertFalse(p.arrived(w))
        self.assertTrue(p.busy(w))
        self.assertTrue(p.pending)

    def test_restore_during_grace(self):
        for restored in (False, True):
            with self.subTest(restored=restored):
                p, w = send("OK"), page("")
                p.moved = lambda w: True
                clock = Fake(now=10.0)
                clock.perf_counter = lambda: clock.now
                def advance(seconds):
                    clock.now += seconds
                    self.assertLess(clock.now, 15)
                    if restored and clock.now >= 10.8:
                        w.rows[1]["value"] = "OK"
                        w.body.append(dict(id=3, role="Text", label="Failed to send message."))
                clock.sleep = advance
                job = Fake(window=w, pressed=p, guest=None, goal="Send OK", names={}, anew={}, check=lambda: None,
                           prior={1: pilot.looks(p.rows[1])})
                with patch.object(pilot, "time", clock), patch.object(proof, "time", clock):
                    missing = pilot.TerpPilot.shows(job, w, [dict(changed=1)])
                self.assertEqual(bool(missing), restored)
                if restored:
                    self.assertIn("Failed to send", job.no)
                else:
                    self.assertGreaterEqual(clock.now - 10, p.GRACE)

    def test_retry_uses_the_original_box(self):
        for keys in ("", "ctrl+enter"):
            p = send("OK", keys)
            p.open = True
            for step in (dict(do="set", id=1, value="OK"), dict(do="set", id=1, value="OK", add=True),
                         dict(do="type", text="OK"), dict(do="key", keys="ctrl+enter")):
                with self.subTest(keys=keys, step=step):
                    self.assertTrue(p.again(step, None, page("")))
                    self.assertFalse(p.again(step, None, page("", "Failed to send message.")))
            self.assertTrue(p.again(dict(do="type", text="OK"), None, page("", box=9)))
            unknown = page("")
            unknown.cursor = lambda: None
            self.assertTrue(p.again(dict(do="type", text="OK"), None, unknown))
            self.assertFalse(p.again(dict(do="type", text="different"), None, page("")))
            self.assertFalse(p.again(dict(do="type", text="OK"), None, page("", box=9, label="Other")))

    def test_search_and_editing_are_not_delivery(self):
        for p in (send("OK", "enter", label="Search messages"), send("hello", "ctrl+s"), send("hello", "shift+enter")):
            self.assertFalse(p.sends())
            self.assertFalse(p.busy(page("", "Queued")))


if __name__ == "__main__":
    unittest.main()
