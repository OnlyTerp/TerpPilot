"""T3 Code without a project or a model. Made-up folders; no app, process, network or account."""
import unittest
from unittest.mock import patch

import harness_found_test


class T3(harness_found_test.Found):
    def test_t3_without_a_project(self):
        ad = self.apps["t3"]
        self.put(self.home / ".t3" / "bin" / "t3.cmd")          # the desktop app, which has no spoken first setup
        with (patch.object(ad, "ensure_outbound"), patch.object(ad, "runtime_key", return_value=("home", 1, 2, "v")),
              patch.object(ad, "_shell", return_value=dict(threads=[], projects=[]))):
            self.assertEqual(self.ask("Hey, use T3 Code and review the tests"),
                             "Nothing was sent. T3 Code has no project yet. Add a folder there, then ask again.")

    def test_t3_without_a_model(self):
        ad = self.apps["t3"]
        self.put(self.home / ".t3" / "bin" / "t3.cmd")
        shell = dict(threads=[], projects=[dict(id="p1", title="Moon", workspaceRoot=str(self.other))])
        with (patch.object(ad, "ensure_outbound"), patch.object(ad, "runtime_key", return_value=("home", 1, 2, "v")),
              patch.object(ad, "_shell", return_value=shell), patch.object(ad, "_settings", return_value=({}, {}))):
            self.assertEqual(self.ask("Hey, use T3 Code and review the tests"), "Nothing was sent. T3 Code has no model for that project yet. "
                             "Open T3 Code, sign in to a provider and pick a model there, then ask again.")


if __name__ == "__main__":
    unittest.main(defaultTest=["T3." + x for x in vars(T3) if x.startswith("test_")])
