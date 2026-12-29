"""Local speech output, with synthetic samples, no player or device."""
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import app
import host
import speech


class Inert(speech.Reader):
    def __init__(self, *args, **kwargs):
        pass

    def sound(self, text):
        if "missing" in text.lower():
            raise ValueError("synthetic failure")
        return np.full(2000, 900, np.int16), 16000


class Delivery(unittest.TestCase):
    def setUp(self):
        self.events = []
        s = self.session = object.__new__(app.Session)
        h = s.host = object.__new__(host.Host)
        h.s, h.addons = s, {}
        s.last, s.speaking, s.recent, s.news, s.secrets = None, False, [], [], []
        s.mode, s.state, s.speech_cut, s.pending = "", "live", 0, None
        s.log = lambda *args, **kw: None
        s.push = lambda **event: self.events.append(event)
        self.enterContext(patch.object(speech, "Engine", Inert))
        with patch.object(speech.threading, "Thread"):
            self.voice = s.voice = speech.LocalVoice(s.on_voice, s.push, {"engine": "windows"})
        self.voice.start("")

    def process(self):
        # Run the real queue synchronously, terminating only its consumer.
        self.voice.lines.put((None, "", False))
        self.voice.talk()
        return [e["n"] for e in self.events if e.get("wav")]

    def ask(self, question):
        self.session.pending = dict(at=time.perf_counter(), full=True, question=question,
                                    what="Send the note", item="", own="", card={}, put=None, heard=None)
        self.voice.say(question)

    def test_failure_does_not_present_a_question(self):
        self.ask("Should I send the missing note?")
        self.assertEqual(self.process(), [])
        self.assertIsNone(self.session.pending["put"])
        self.assertFalse(self.session.recent)
        self.assertFalse(self.voice.saying)
        self.assertFalse(self.events)

    def test_next_answer_survives_and_only_played_text_is_reported(self):
        self.ask("Missing details. Should I send the note?")
        self.voice.say("Still here.")
        self.assertEqual(self.process(), [3])
        self.voice.spoke(1, True)
        self.voice.spoke(2, True)
        self.assertIsNone(self.session.pending["put"])
        self.assertFalse(self.session.recent)
        self.voice.spoke(3, False)
        self.voice.spoke(3, True)
        self.assertEqual(self.session.recent, [("assistant", "Still here.")])
        self.assertFalse(self.voice.saying)

    def test_a_healthy_question_still_needs_playback(self):
        self.ask("Should I send the note?")
        self.assertEqual(self.process(), [1])
        self.voice.spoke(1, False)
        self.assertIsNone(self.session.pending["put"])
        self.voice.spoke(1, True)
        self.assertIsNotNone(self.session.pending["put"])

    def test_failed_tail_finishes_only_the_acknowledged_prefix(self):
        self.voice.say("Ready. Missing.")
        def play(**event):
            if event.get("wav"):
                self.voice.spoke(event["n"], False)
                self.voice.spoke(event["n"], True)
        self.voice.push = play
        self.process()
        self.assertFalse(self.session.speaking)
        self.assertEqual(self.session.recent, [("assistant", "Ready.")])
        self.assertFalse(self.voice.saying)

    def test_old_failure_after_hush_cannot_clear_another_question(self):
        def stop(kind, data):
            if kind == "note":
                self.voice.hush()
                self.ask("Should I send the note?")
        self.voice.on_event = stop
        self.ask("Should I send the missing note?")
        self.assertEqual(self.process(), [])
        self.assertEqual(self.process(), [2])
        self.assertEqual([row[0] for row in self.voice.saying], [2])

    def test_incomplete_question_is_not_presented_by_its_prefix(self):
        self.voice.say("Ready.")
        self.ask("Should I send the note? Missing details?")
        def play(**event):
            if event.get("wav"):
                self.voice.spoke(event["n"], False)
                self.voice.spoke(event["n"], True)
        self.voice.push = play
        self.process()
        self.assertFalse(self.session.speaking)
        self.assertIsNone(self.session.pending["put"])
        self.assertFalse(self.voice.saying)

    def test_an_unplayed_prefix_cannot_confirm_after_failure(self):
        self.ask("Should I send the note? Missing details?")
        self.assertEqual(self.process(), [1])
        self.voice.spoke(1, False)
        self.voice.spoke(1, True)
        self.assertFalse(self.voice.saying)
        self.assertIsNone(self.session.pending["put"])


if __name__ == "__main__":
    unittest.main()
