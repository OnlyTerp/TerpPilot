"""Synthetic samples and volume controls only: never opens any audio device."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import app


class Listening(unittest.TestCase):
    def test_session_checks_raw_microphone_before_echo_cleaning(self):
        raw, seen = b"\x01\x00" * 512, []
        s = app.Session.__new__(app.Session)
        s.listening = Fake(feed=seen.append)
        s.speakers = Fake(clean=lambda data: bytes(len(data)))
        s.dictation, s.wake, s.state = Fake(on=False), None, "live"
        s.ears = Fake(feed=lambda data: None)
        with patch.object(app.silent, "on", False):
            s.sound(raw)
        self.assertEqual(seen, [raw])

    def test_music_returns_without_overriding_user_volume(self):
        from listening import Duck
        class Volume:
            def __init__(self, value): self.value = value
            def GetMasterVolume(self): return self.value
            def SetMasterVolume(self, value, _): self.value = value
        music, video, voice = Volume(.8), Volume(.6), Volume(.7)
        d = Duck(lambda: [(1, music), (2, video), (3, voice)], lambda pid: pid != 3)
        d.set(True)
        self.assertAlmostEqual(music.value, .2)
        self.assertAlmostEqual(video.value, .15)
        self.assertEqual(voice.value, .7)
        d.set(True)
        self.assertAlmostEqual(music.value, .2, msg="never compounds ducking")
        video.value = .4
        d.set(False)
        self.assertEqual(music.value, .8)
        self.assertEqual(video.value, .4, "the user's new level wins")
        self.assertEqual(voice.value, .7)

    def test_silence_missing_frames_and_recovery(self):
        from listening import Health
        h = Health()
        self.assertEqual(h.check(True, 0), "")
        for n in range(1, 14):
            h.feed(bytes(32000), n)
            said = h.check(True, n)
            if n == 12:
                self.assertIn("only silence", said)
            elif n != 13:
                self.assertFalse(said)
        self.assertEqual(h.check(True, 14), "")
        h.feed(b"\x01\x00", 15)
        self.assertEqual(h.check(True, 15), "")
        self.assertIn("stopped arriving", h.check(True, 21))
        self.assertEqual(h.check(True, 22), "")
        h.check(False, 23)
        self.assertEqual(h.check(True, 100), "")
        self.assertEqual(h.check(True, 104), "")
        self.assertIn("stopped arriving", h.check(True, 106))

    def test_fault_is_said_once_and_ducking_ends_when_capture_ends(self):
        from listening import Listening as Monitor
        clock, notes, said, volume = [0.0], [], [], []
        s = Fake(state="live", dictation=Fake(on=False), wake=None, ears=Fake(talking=True),
                 ear=0, heard_from=0, push=lambda **m: notes.append(m), speak=said.append,
                 log=lambda *a, **k: None)
        m = Monitor(s, now=lambda: clock[0])
        m.duck = Fake(set=volume.append)
        with patch.object(app.silent, "on", False):
            m.poll()
            clock[0] = 6
            m.poll()
            m.poll()
            self.assertEqual(len(said), 1)
            self.assertIn("stopped arriving", said[0])
            self.assertTrue(notes)
            s.state = "idle"
            m.poll()
            self.assertFalse(volume[-1])


if __name__ == "__main__":
    unittest.main()
