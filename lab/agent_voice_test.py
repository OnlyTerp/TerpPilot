"""Exercise explicit local requests with isolated settings and no real transports."""
import os
import sys
import tempfile
import unittest
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for key in ("USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA"):
            os.environ[key] = tmp
        os.environ.update(TERPPILOT_DATA=str(Path(tmp) / "data"), TERPPILOT_SETUP=str(Path(tmp) / "empty.toml"),
                          TERPPILOT_OUT=tmp, TERPPILOT_LAB="DirectVoice", HF_HUB_OFFLINE="1")
        tempfile.tempdir = tmp
        import addressed_test
        import agent_race_test
        import agent_wake_test
        import agent_status_test
        import origin_test
        import service_origin_test
        import agent_dispatch_test
        import trust_probe, trust_paths, trust_secrets

        class WorkbookNumeric(unittest.TestCase):
            def test_chart_and_repair_reject_bool_and_nonfinite_numbers(self):
                from types import SimpleNamespace
                import pc, workbook

                for bad_val in (True, False, float("nan"), float("inf")):
                    app = SimpleNamespace(
                        marked=lambda: (0, 0, 2, 1),
                        values=lambda box, v=bad_val: [["Item", "Value"], ["Lamp", v], ["Desk", 5]],
                        chart=lambda box: None,
                    )
                    with self.assertRaises(pc.Trouble):
                        workbook.work(None, app, "chart")

                for bad_val in (True, False, float("nan"), float("inf")):
                    app = SimpleNamespace(
                        marked=lambda: (0, 0, 0, 0),
                        formulas=lambda box: [["=SUM(B1:B2"]],
                        values=lambda box, v=bad_val: [[v]],
                        calculate=lambda box: None,
                    )
                    owner = SimpleNamespace(cells_put=lambda a, got, where: (None, lambda: None))
                    _, fix = workbook.work(owner, app, "repair")
                    with self.assertRaises(pc.Trouble):
                        fix()

                good_app = SimpleNamespace(
                    marked=lambda: (0, 0, 2, 1),
                    values=lambda box: [["Item", "Value"], ["Lamp", 10], ["Desk", 5.5]],
                    chart=lambda box: None,
                )
                _, draw = workbook.work(None, good_app, "chart")
                self.assertIn("A1:B3", draw())

        classes = (addressed_test.Direct, addressed_test.Joined, agent_race_test.Race, agent_wake_test.Proof,
                   agent_status_test.Parity, agent_status_test.Routes, origin_test.Origin,
                   service_origin_test.Boundary, agent_dispatch_test.Dispatch,
                   trust_probe.Trust, trust_probe.Idle, trust_secrets.Secret,
                   trust_paths.Paths, trust_paths.Modes, trust_paths.Alone, trust_paths.Kept,
                   WorkbookNumeric)
        suite = unittest.TestSuite(cls(name) for cls in classes for name in vars(cls) if name.startswith("test_"))
        return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(not main())
