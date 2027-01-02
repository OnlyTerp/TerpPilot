"""Windows Forget after a sharing failure, without a live session or desktop."""
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Stub
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pc
import privacy


class ForgetRetry(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.file = root / "system.json"
        self.older = dict(at=1, name="Older")
        self.recent = dict(at=time.time(), name="Birch")
        self.untouched = {"Desk": ["Tree"]}
        history = Stub(kept=dict(done=[self.older, self.recent], layouts=self.untouched),
                       clip=Stub(past=[]), pulse=Stub(forget=lambda since: None))
        history.save = lambda: pc.keep(self.file, json.dumps(history.kept))
        history.save()
        self.history = history
        self.notes = pc.Notes(root / "memory.md")
        self.notes.path.write_text("- Old\n- New\n", encoding="utf-8")
        self.notes.new["New"] = time.time()
        self.pending = root / "memory.md.new"
        self.pending.write_text("partial", encoding="utf-8")
        pilot = Stub(past=Stub(lock=threading.Lock(), done=[]))
        s = Stub(terppilot=pilot, forget_chess=lambda since: None, outside=Stub(now=True),
                 file=None, notes=self.notes, from_phone=lambda: False)
        privacy_action = self.action = privacy.Privacy.__new__(privacy.Privacy)
        self.allow = True
        privacy_action.host = Stub(data=root, approve=lambda *args: self.allow, s=s,
                                   addons=dict(system=history, notices=Stub(lately=lambda since: [])))
        privacy_action.began = 0
        privacy_action.notes = lambda since: []
        privacy_action.agents = lambda *a, **kw: ("", [])
        privacy_action.elsewhere = lambda: ""
        book = Stub(BOOK=Stub(forget=lambda *a: None))
        self.enterContext(patch.dict(sys.modules, dict(lastsaid=Stub(forget=lambda *a: None),
            sent=book, agentlog=book, extras=Stub(Extra=Stub))))
        self.enterContext(patch.object(privacy.rowbook, "forget", lambda *a: None))
        self.enterContext(patch.object(privacy, "threading", Stub(Lock=threading.Lock, Thread=lambda **kw: Stub(start=lambda: None))))

    def forget(self):
        return self.action.forget({"for": "10 minutes"}, None)

    def test_retry_history(self):
        before = self.file.read_bytes()
        with self.file.open("rb"):
            for attempt in range(2):
                with self.subTest(attempt=attempt), self.assertRaisesRegex(pc.Trouble, "system.json"):
                    self.forget()
        self.assertEqual(before, self.file.read_bytes())
        self.assertEqual(self.notes.all(True), ["Old"])
        self.assertFalse(self.pending.exists())
        self.assertIn("Done", self.forget())
        self.assertEqual(json.loads(self.file.read_bytes()), dict(done=[self.older], layouts=self.untouched))

    def test_never_loaded(self):
        before = self.file.read_bytes()
        self.history.layouts_unread = True
        self.history.kept = dict(layouts={}, done=[])
        with self.assertRaisesRegex(pc.Trouble, "system.json"):
            self.forget()
        self.assertEqual(before, self.file.read_bytes())
        self.assertEqual(self.notes.all(True), ["Old"])

    def test_refusal(self):
        self.allow = False
        before = self.file.read_bytes()
        with self.assertRaisesRegex(pc.Trouble, "nothing was forgotten"):
            self.forget()
        self.assertEqual(before, self.file.read_bytes())
        self.assertEqual(self.notes.all(True), ["Old", "New"])
        self.assertEqual(self.pending.read_bytes(), b"partial")


class PracticeInternetBool(unittest.TestCase):
    def test_bool_json_not_treated_as_http_status(self):
        kit_dir = str(Path(__file__).resolve().parents[1] / "kit")
        if kit_dir not in sys.path:
            sys.path.append(kit_dir)
        import practice
        import sites

        host = practice.Host()
        rules = {"api.example.com": {}}
        host.web["https://api.example.com/ok"] = True
        host.web["https://api.example.com/no"] = False
        host.web["https://api.example.com/missing"] = 404

        self.assertEqual(host.internet(rules, "api.example.com", "/ok", "GET", None, ""), (200, "", b"true"))
        self.assertEqual(host.internet(rules, "api.example.com", "/no", "GET", None, ""), (200, "", b"false"))
        self.assertEqual(host.internet(rules, "api.example.com", "/missing", "GET", None, ""), (404, "", b""))

        ans = sites.fetch(rules, "https://api.example.com/ok", None, None, "GET", lambda *a: False, host.pretend)
        self.assertEqual(ans.status, 200)
        self.assertIs(ans.json(), True)
        ans_false = sites.fetch(rules, "https://api.example.com/no", None, None, "GET", lambda *a: False, host.pretend)
        self.assertEqual(ans_false.status, 200)
        self.assertIs(ans_false.json(), False)


if __name__ == "__main__":
    unittest.main()
