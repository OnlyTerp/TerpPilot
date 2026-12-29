"""T3 Code from its command line installer: where it is found, and what is said when it is missing or does not start. Made-up folders; no app, process, network or account."""
import os
import unittest
from unittest.mock import patch

import harness_found_test
from agent_connect.adapters import t3


class T3(harness_found_test.Found):
    def version(self, name, *, complete=True, at=1000):
        folder = self.home / ".t3" / "runtime" / "versions" / name
        exe = self.put(folder / "t3.exe")
        if complete:
            os.utime(self.put(folder / ".install-complete", name), (at, at))
        return exe

    def shim(self, target):
        return self.put(self.home / ".local" / "bin" / "t3.cmd", f'@echo off\r\n"{target}" %*')

    def test_missing(self):
        self.put(self.home / ".t3" / "userdata" / "server-runtime.json", '{"port": 1, "pid": 1}')      # left behind by one that was removed
        self.assertEqual(self.ask("Hey, use T3 Code and review the tests"),
                         "Nothing was sent. I can't find T3 Code on this PC. Install it from t3.codes, then ask again.")

    def test_t3_installed_meanwhile(self):
        ad = self.apps["t3"]
        self.put(self.other / "t3.exe")
        self.shim(self.other / "t3.exe")                        # a t3.cmd of his own that runs something else
        self.assertFalse(ad.available())
        self.version("0.1.19", complete=False)
        self.assertFalse(ad.available(), "still being unpacked")
        old, new = self.version("0.1.17", at=1000), self.version("0.1.18", at=2000)
        self.assertEqual(ad._command(), new)
        self.shim(old)
        self.assertEqual(ad._command(), old, "the version that his own command runs")
        self.shim(self.home / ".t3/runtime/versions/0.1.17/../../../../../writable/t3.exe")
        self.assertEqual(ad._command(), new)
        desktop = self.put(self.home / ".t3" / "bin" / "t3.cmd")
        self.assertEqual(ad._command(), desktop, "the app itself still comes first")

    def test_t3_that_does_not_start(self):
        self.version("0.1.18")
        with patch.object(self.apps["t3"], "_standalone", side_effect=t3.NotOpen("T3 Code didn't become ready.")):
            self.assertEqual(self.ask("Hey, use T3 Code and review the tests"), "Nothing was sent. T3 Code is installed but isn't running, "
                             "and I couldn't start it. Open T3 Code, then ask again.")


if __name__ == "__main__":
    unittest.main(defaultTest=["T3." + x for x in vars(T3) if x.startswith("test_")])
