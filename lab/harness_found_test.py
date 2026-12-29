"""Where Hermes and OMP are looked for, and what is said when one is missing. Made-up folders; no app, process, network or account."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import agent_direct_test
import addressed
from here import SCRATCH
from agent_connect.adapters import hermes, omp, t3


class Found(unittest.TestCase):
    def setUp(self):
        agent_direct_test.Direct.setUp(self)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.local, self.home, self.other = (self.root / x for x in ("Local", "home", "writable"))
        for folder in (self.local, self.home, self.other):
            folder.mkdir()
        # The PATH this program was started with. An installer's own entry only reaches later programs.
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("HERMES_HOME", "T3CODE_HOME", "PI_CODING_AGENT_DIR", "PI_CONFIG_DIR")}
        env.update(LOCALAPPDATA=str(self.local), USERPROFILE=str(self.home), HOME=str(self.home), PATH=str(self.other))
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.enterContext(patch.object(omp.procs, "pids", return_value=set()))
        self.apps.update(hermes=hermes.HermesAdapter(), omp=omp.OmpAdapter(), t3=t3.T3Adapter())

    def put(self, path, text="x"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="")
        return str(path)

    def ask(self, raw):
        step = self.a.direct_request(raw)
        self.assertIsNotNone(step)
        out = self.a.direct_run(step, cancelled=lambda: False, prepare=addressed.prepare)
        self.assertEqual(self.sink, [])
        self.assertEqual(out["status"], "fail")
        return out["say"]

    def test_missing_app_and_where_to_get_it(self):
        for raw, app, where in (("Hey Hermes, draft a test plan", "Hermes", "hermesagent.com"),
                                ("Hey OMP, review the tests", "OMP", "omp.sh")):
            with self.subTest(app=app):
                self.assertEqual(self.ask(raw), f"Nothing was sent. I can't find {app} on this PC. Install it from {where}, then ask again.")

    def test_hermes_installed_meanwhile(self):
        self.assertIsNone(hermes.launcher())
        self.put(self.other / "hermes.exe")                     # a namesake is never Hermes
        self.assertIsNone(hermes.launcher())
        exe = self.put(self.local / "hermes" / "bin" / "hermes-acp.exe")
        self.assertEqual(hermes.launcher(), [exe])
        self.put(self.other / "hermes-acp.exe")                 # nor does one on PATH take the place of the installation
        self.assertEqual(hermes.launcher(), [exe])

    def test_omp_installed_meanwhile(self):
        self.assertIsNone(omp.program())
        exe = self.put(self.local / "omp" / "omp.exe")
        self.assertEqual(omp.program(), exe)
        self.put(self.other / "omp.exe")
        self.assertEqual(omp.program(), exe)


if __name__ == "__main__":
    unittest.main()
