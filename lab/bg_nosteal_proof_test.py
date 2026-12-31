"""Behavioral & negative-control tests for lab/bg_nosteal_proof.py (TP-68)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab"))
import bg_nosteal_proof as proof


class TestBackgroundNoStealProof(unittest.TestCase):
    def test_negative_control_detects_foreground_steal(self):
        """Monitor MUST trip when foreground switches to a background worker hwnd."""
        seq = iter([1001, 2002, 1001])  # 2002 is a worker window!
        mon = proof.FocusCursorMonitor(
            worker_hwnds={2002, 2003},
            get_foreground=lambda: next(seq),
            get_cursor=lambda: (500, 500),
        )
        mon.sample_once()
        mon.sample_once()
        mon.sample_once()
        self.assertEqual(mon.foreground_steals, 1)
        self.assertEqual(mon.steal_events[0]["fg"], 2002)
        self.assertEqual(mon.cursor_moves, 0)

    def test_negative_control_detects_cursor_steal(self):
        """Monitor MUST trip when pointer jumps during a background run."""
        pts = iter([(100, 100), (100, 100), (420, 260)])
        mon = proof.FocusCursorMonitor(
            worker_hwnds={2002},
            get_foreground=lambda: 1001,
            get_cursor=lambda: next(pts),
        )
        mon.sample_once()
        mon.sample_once()
        mon.sample_once()
        self.assertEqual(mon.foreground_steals, 0)
        self.assertEqual(mon.cursor_moves, 1)
        self.assertEqual(mon.cursor_max_px_delta, 320)

    def test_negative_control_tampered_checksum_rejected(self):
        rec = {
            "kind": "terppilot_windows_background_nosteal_proof",
            "foreground_steals_to_worker": 0,
            "passed": True,
        }
        import hashlib, json
        rec["sha256"] = hashlib.sha256(
            json.dumps(rec, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self.assertTrue(proof.verify_record(rec))
        tampered = dict(rec, foreground_steals_to_worker=3)
        self.assertFalse(proof.verify_record(tampered))

    @unittest.skipUnless(sys.platform == "win32", "Real Win32 proof runs on Windows")
    def test_real_windows_three_background_windows_zero_focus_steals(self):
        """Real Windows proof: 3 Win32 windows operated concurrently with 0 steals and 100% read-back."""
        rec = proof.run_windows_proof(ops_per_window=10)
        self.assertTrue(proof.verify_record(rec))
        self.assertTrue(rec["passed"], f"Expected passed proof, got: {rec}")
        self.assertEqual(rec["windows_operated"], 3)
        self.assertEqual(rec["operations_verified"], 30)
        self.assertEqual(rec["operations_failed"], 0)
        self.assertEqual(rec["foreground_steals_to_worker"], 0)
        self.assertFalse(rec["foreground_changed_to_worker"])


if __name__ == "__main__":
    unittest.main()
