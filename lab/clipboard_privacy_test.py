"""A paste appears on the local approval card and stays out of both logs.

    python lab/clipboard_privacy_test.py     no real clipboard, window, model or sound
"""
import io
import json
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from here import ROOT
sys.path.insert(0, ROOT)
import app, host, native, pilot, sent, system


PHRASE = "Marigold lantern meadow"
COPIED = PHRASE + "\nTea at noon"  # Enter in a chat can send the first line.
CHANGED = "Cobalt willow orchard"


class Clipboard:
    text, past = COPIED, ()

    def look(self):
        return "text", self.text


class ClipboardPrivacy(unittest.TestCase):
    def setUp(self):
        s = self.session = app.Session.__new__(app.Session)
        s.file, s.hush, s.mode, s.state = io.StringIO(), False, "", "idle"
        s.asking, s.alone, s.pending = threading.Lock(), True, None
        self.cards, self.notes, self.writes = [], [], []
        s.push = lambda **event: self.cards.append(event)

        def note(kind, fields):
            # Snapshot the input before any later filtering for the JSON file.
            self.notes.append(dict(kind=kind, **fields))

        self.enterContext(patch.object(sent.BOOK, "note", note))

    def logs(self):
        lines = [json.loads(line) for line in self.session.file.getvalue().splitlines()]
        for name, events in (("sent.BOOK.note", self.notes), ("JSON", lines)):
            self.assertEqual(sum(e["kind"] == "hold" for e in events), 1, name)
            yield name, events

    def test_ordinary_hold_reaches_both_logs(self):
        # This phrase has no secrets that would be masked independently of Host.private.
        self.session.log("hold", what="Show this text", item=COPIED)
        for name, events in self.logs():
            self.assertIn(PHRASE, str(events), name)

    def paste(self, yes, changed=False):
        s = self.session
        s.host = host.Host.__new__(host.Host)
        s.host.s = s
        s.terppilot = pilot.TerpPilot(None, None, s.approve)
        action = system.System.__new__(system.System)
        action.host, action.clip = s.host, Clipboard()
        window = SimpleNamespace(app="Chat.exe", title="Chat", at={"window_id": "chat"}, rows={}, text="")
        window.read = lambda: window

        def answer(question):
            if changed:
                action.clip.text = CHANGED
            s.answer(yes, "test")

        def send(target, tool, **args):
            self.assertEqual(tool, "type_text")
            self.writes.append(args["text"])
            target.text += args["text"]
            return {"ok": True}

        s.speak, s.terppilot.send = answer, send
        s.terppilot.shortcut = lambda *args: self.fail("Unexpected keyboard shortcut")
        with patch.object(native, "kind", return_value="Chat"):
            action.do_paste({"do": "sys", "act": "paste"}, window)

    def check_paste(self, expected):
        self.assertEqual([c["item"] for c in self.cards if c["t"] == "hold"], [COPIED])
        for name, events in self.logs():
            self.assertNotIn(PHRASE, str(events), name)
            self.assertNotIn(CHANGED, str(events), name)
        self.assertEqual(self.writes, expected)

    def test_refused(self):
        with self.assertRaises(system.Declined):
            self.paste(False)
        self.check_paste([])

    def test_changed_while_asked(self):
        with self.assertRaisesRegex(system.Trouble, "clipboard changed"):
            self.paste(True, changed=True)
        self.check_paste([])

    def test_approved_and_unchanged(self):
        self.paste(True)
        self.check_paste([COPIED])


if __name__ == "__main__":
    unittest.main(verbosity=2)
