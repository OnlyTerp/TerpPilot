"""Synthetic samples and volume controls only: never opens any audio device."""
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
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

    def test_one_player_that_ended_does_not_leave_the_others_loud(self):
        from listening import Duck
        class Volume:
            def __init__(self, value, get=False, put=False): self.value, self.get, self.put = value, get, put
            def GetMasterVolume(self):
                if self.get: raise OSError("the session is gone")
                return self.value
            def SetMasterVolume(self, value, _):
                if self.put: raise OSError("the session is gone")
                self.value = value
        for bad in (dict(get=True), dict(put=True)):
            first, gone, last, quiet = Volume(.8), Volume(.5, **bad), Volume(.6), Volume(.01)
            d = Duck(lambda: [(1, first), (2, gone), (3, last), (4, quiet)], lambda pid: True)
            with self.assertRaises(OSError): d.set(True)          # still told, for the log
            self.assertAlmostEqual(first.value, .2)
            self.assertAlmostEqual(last.value, .15, msg="the one behind it is lowered too")
            self.assertEqual(quiet.value, .01)
            d.set(True)
            self.assertAlmostEqual(last.value, .15, msg="never twice")
            d.set(False)
            self.assertEqual((first.value, gone.value, last.value), (.8, .5, .6))
        def media(pid):
            if pid == 1: raise OSError("no such process")
            return True
        one, two = Volume(.8), Volume(.6); d = Duck(lambda: [(1, one), (2, two)], media)
        with self.assertRaises(OSError): d.set(True)
        self.assertEqual(one.value, .8)
        self.assertAlmostEqual(two.value, .15)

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
        for n in range(1, 14):                  # not one sound since it began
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

    def test_a_noise_filter_is_no_muted_microphone(self):
        """He was heard, and then his noise filter sends exact silence for as long as he only listens."""
        from listening import Health
        h = Health(); h.check(True, 0)
        for n in range(1, 200):
            h.feed(b"\x01\x00" if n in (3, 90) else bytes(32000), n)
            self.assertEqual(h.check(True, n), "", n)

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

    def test_real_session_muted_microphone_says_once_and_quiet_hangs_up(self):
        import soak_test as soak
        from listening import Listening as Monitor
        with patch.object(app.Session, "watch_idle", lambda self: None):
            s = soak.session("none")

        class EchoVoice:
            def __init__(self, session, original):
                self.s, self.original, self.words = session, original, []

            def say(self, text):
                self.words.append(text)
                self.s.on_voice("said", {"text": text, "final": False})
                self.s.sound(b"\x01\x00" * 512)      # the warning's own voice in the raw microphone
                self.s.on_voice("said", {"text": text, "final": True})

            def __getattr__(self, name):
                return getattr(self.original, name)

        clock, ends = [0.0], []
        m = Monitor(s, now=lambda: clock[0])
        m.duck = Fake(set=lambda on: None)
        s.listening, s.voice = m, EchoVoice(s, s.voice)
        s.after_silence = ends.append
        s.state, s.idle, s.mode, s.speaking, s.playing = "live", app.BRIEF, "", False, 0.0
        s.moved = s.his = started = time.time() - app.BRIEF - 5
        soak.seen.clear()
        with patch.object(app.silent, "on", False):
            for step in range(1, 301):              # 30 s of digital silence, warned at 12 and 24
                clock[0] = step / 10
                s.sound(bytes(1024))
                if step % 5 == 0:
                    m.poll()
            self.assertEqual(len(s.voice.words), 1, s.voice.words)
            self.assertTrue(any("only silence" in x for x in soak.texts("note")), soak.seen)

            s.speaking = False
            s.sound(b"\x01\x00" * 512)              # the microphone has sound again
            self.assertEqual(m.said, "", "sound again resets the warning at once")
            for step in range(301, 431):             # he was heard, so silence is his noise filter: not said again
                clock[0] = step / 10
                s.sound(bytes(1024))
                if step % 5 == 0:
                    m.poll()
            self.assertEqual(len(s.voice.words), 1, s.voice.words)

            s.limits()
            self.assertEqual(ends, ["Nobody spoke, so I hung up."])
            self.assertEqual(s.moved, started, "warning speech must not restart the 45 s quiet clock")


if __name__ == "__main__":
    unittest.main()
