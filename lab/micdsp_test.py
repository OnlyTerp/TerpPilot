"""Windows microphone path, with synthetic PCM, a private profile and no audio devices."""
import asyncio
import json
import math
import os
import queue
import re
import sys
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

import numpy as np

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
from micdsp import CUTOFF_HZ, RATE, MicFilter, _BiquadHPF

FRAME = 512
QUIET = bytes(2 * FRAME)


def tone(hz, length=FRAME):
    x = np.sin(2 * math.pi * hz * np.arange(length) / RATE)
    return np.rint(0.2 * 32767 * x).astype("<i2").tobytes()


def reference(samples):
    """Sample-by-sample DF-II-T, using the sine/cosine form of the coefficients."""
    w = 2 * math.pi * 90 / 16000
    alpha = math.sin(w) / math.sqrt(2)
    b = (1 + math.cos(w)) / (2 * (1 + alpha))
    a1, a2 = -2 * math.cos(w) / (1 + alpha), (1 - alpha) / (1 + alpha)
    s1 = s2 = 0.0
    for x in samples:
        y = b * x + s1
        s1, s2 = -2 * b * x - a1 * y + s2, b * x - a2 * y
        yield y


class FilterTests(unittest.TestCase):
    def test_off_and_reset(self):
        f, data = MicFilter(), tone(410)
        self.assertIs(f.clean(data), data)
        f.configure(True)
        self.assertNotEqual(f.clean(data), data)
        self.assertNotEqual(f.clean(QUIET), QUIET)
        f.clean(data)
        f.reset()
        self.assertEqual(f.clean(QUIET), QUIET)
        f.clean(data)
        f.configure()
        self.assertIs(f.clean(data), data)
        f.configure(True)
        self.assertEqual(f.clean(QUIET), QUIET)

    def test_exact_across_chunks(self):
        sizes = (1, 3, 127, 513, 511, 5, 1025, 31, 1)
        x = np.random.default_rng(81).integers(-32768, 32768, sum(sizes), dtype=np.int16)
        chunks = np.split(x, np.cumsum(sizes)[:-1])
        expected = np.array(list(reference(x.astype(float))))
        hp = _BiquadHPF()
        actual = np.concatenate([hp.process(chunk) for chunk in chunks])
        np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-6)
        f = MicFilter(True)
        pcm = b"".join(f.clean(chunk.tobytes()) for chunk in chunks)
        self.assertEqual(pcm, np.rint(np.clip(expected, -32768, 32767)).astype("<i2").tobytes())

    def test_response(self):
        self.assertEqual((RATE, CUTOFF_HZ), (16000, 90.0))
        dc = np.full(RATE, 12000, dtype=np.int16).tobytes()
        self.assertEqual(MicFilter(True).clean(dc)[-len(QUIET):], QUIET)
        for hz in (30, 50, 60, 90, 200, 1000):
            with self.subTest(hz=hz):
                data = tone(hz, 2 * RATE)
                def rms(pcm):
                    return np.mean(np.frombuffer(pcm, "<i2")[-RATE:].astype(float) ** 2) ** 0.5
                gain = 20 * math.log10(rms(MicFilter(True).clean(data)) / rms(data))
                self.assertAlmostEqual(gain, -10 * math.log10(1 + (90 / hz) ** 4), delta=1.5)

    def test_impulse_without_framing_delay(self):
        data = np.array([20000] + [0] * (FRAME - 1), dtype="<i2").tobytes()
        out = MicFilter(True).clean(data)
        self.assertEqual(len(out), len(data))
        self.assertEqual(np.argmax(np.abs(np.frombuffer(out, "<i2"))), 0)

    def test_malformed_never_advances_state(self):
        f, control = MicFilter(True), MicFilter(True)
        for one in (f, control):
            one.clean(tone(410))
        for data in (b"", b"x", tone(500) + b"x", None, "abc", np.array([np.nan, np.inf])):
            self.assertIs(f.clean(data), data)
        self.assertEqual(f.clean(QUIET), control.clean(QUIET))
        hp, other = _BiquadHPF(), _BiquadHPF()
        for one in (hp, other):
            one.process(np.ones(127))
        for bad in (np.nan, np.inf, -np.inf):
            with self.assertRaises(ValueError):
                hp.process(np.r_[np.ones(513), bad])
        np.testing.assert_array_equal(hp.process(np.zeros(15)), other.process(np.zeros(15)))

    def test_concurrent_toggles(self):
        f, data, start = MicFilter(True), tone(410), threading.Barrier(3)
        def run(op):
            start.wait()
            for i in range(200):
                if op == "clean":
                    self.assertEqual(len(f.clean(data)), len(data))
                elif op == "toggle":
                    f.configure(bool(i % 2))
                else:
                    f.reset()
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(run, ("clean", "toggle", "reset")))
        f.configure(True)
        f.reset()
        self.assertEqual(f.clean(QUIET), QUIET)

    def test_frame_budget(self):
        f, data = MicFilter(True), tone(410)
        f.clean(data)
        began = time.perf_counter()
        for _ in range(100):
            f.clean(data)
        ms = (time.perf_counter() - began) * 1000
        print(f"100 x 512 samples in {ms:.2f} ms ({ms / 100:.3f} ms/frame)", flush=True)
        self.assertLess(ms, 25)

    def test_controls(self):
        panel = (SRC / "ui/panel.html").read_text("utf-8")
        self.assertNotIn("Measure room", panel)
        self.assertEqual(len(re.findall(r"\bgetUserMedia\s*\(", panel)), 1)
        self.assertIn("deviceId:{exact:id}", panel)
        for title, key in (("Reduce mic rumble", "mic_highpass"), ("External noise filter", "mic_external_dsp")):
            self.assertIn(f"sw('{title}','{key}',!!set.{key})", panel)
        bar = (SRC / "ui/capsule.html").read_text("utf-8")
        self.assertEqual(len(re.findall(r"\bgetUserMedia\s*\(", bar)), 1)
        self.assertIn("!micHighpass||micExternalDsp", bar)
        self.assertIn(".frequency.value=90", bar)
        self.assertNotIn("createDynamicsCompressor", bar)


class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        env = patch.dict(os.environ, TERPPILOT_SETUP=str(Path(tmp.name) / "setup.toml"),
                         TERPPILOT_DATA=str(Path(tmp.name) / "data"))
        env.start()
        cls.addClassCleanup(env.stop)
        import app
        cls.app = app

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.logs = self.home / "calls"
        self.logs.mkdir()
        self.server = self.app.Server(logs=self.logs)
        self.messages = []
        self.server.push = lambda **m: self.messages.append(m)
        self.s = s = self.server.session = self.app.Session.__new__(self.app.Session)
        s.state, s.mode, s.push = "idle", "", self.server.push
        s.speakers = Fake(clean=lambda d: d)
        s.voice, s.names = Fake(kind="local"), Fake(look=lambda: None)
        s.dictation = Fake(on=False, drop=lambda: None)
        s.under, s.usual = Fake(on=False), []

    def test_settings(self):
        app, server, s = self.app, self.server, self.s
        defaults = {"mic_highpass": False, "mic_external_dsp": False}
        self.assertEqual({k: v for k, v in server.settings.items() if k.startswith("mic_")}, defaults)
        self.assertIs(s.mic_filter.clean(QUIET), QUIET)
        with patch.object(app.atlogin, "on", return_value=False):
            server._set(mic_highpass=True, mic_external_dsp=True)
            self.assertIsNot(s.mic_filter, app.Session.mic_filter)
            self.assertNotEqual(s.mic_filter.clean(tone(410)), tone(410))
            for bad in ("false", 0, 1, 1.0, None, [], float("nan")):
                server._set(mic_highpass=bad, mic_external_dsp=bad)
        saved = self.home / "settings.json"
        reloaded = app.Server(logs=self.logs)
        for key in defaults:
            self.assertIs(self.messages[-1][key], True)
            self.assertIs(json.loads(saved.read_text("utf-8"))[key], True)
            self.assertIs(reloaded.settings[key], True)
        saved.write_text(json.dumps(dict(mic_highpass=1, mic_external_dsp="true")), "utf-8")
        invalid = app.Server(logs=self.logs)
        for key in defaults:
            self.assertIs(invalid.settings[key], False)
        saved.write_text(json.dumps(dict(mic_filter="off", mic_highpass=True)), "utf-8")
        self.assertIs(app.Server(logs=self.logs).settings["mic_highpass"], False)

    def test_delivery_order(self):
        s, seen = self.s, []
        def step(name):
            def feed(data):
                seen.append((name, data))
                return data + b"++"
            return feed
        s.state = "live"
        s.listening, s.speakers = Fake(feed=step("listen")), Fake(clean=step("speaker"))
        s.mic_filter = Fake(clean=step("filter"), reset=lambda: None)
        s.ears = Fake(feed=step("ears"))
        s.both = step("both")
        for target in ("ears", "dictate", "wake"):
            seen.clear()
            s.dictation = Fake(on=target == "dictate", feed=step("dictate"))
            s.wake = Fake(takes=step("wake")) if target == "wake" else None
            s.sound(b"ab")
            self.assertEqual(seen, [("listen", b"ab"), ("speaker", b"ab"), ("filter", b"ab++"), (target, b"ab++++")])
        self.assertEqual(s.usual[-1][1], b"ab++++")
        pair = bytes(self.app.beside.PAIR)
        seen.clear()
        s.sound(pair)
        self.assertEqual(seen, [("both", pair)])

    def held_session(self):
        app, s = self.app, self.s
        self.server.settings["talk"] = True
        s.configure_mic({"mic_highpass": True})
        self.received = []
        model = app.ears.nearby.Hears.__new__(app.ears.nearby.Hears)
        def write(sound, *args, **kwargs):
            self.received.append(sound.copy())
            return [], None
        model.write = write
        s.ears = Fake(model=model, feed=lambda *args: None)
        # Drive the production queue consumer deterministically without a worker thread.
        s.wake = w = app.SessionWake.__new__(app.SessionWake)
        w.s, w.sound, w.mode, w.told = s, queue.Queue(), "", "Hey Terp"
        w.at, w.pressed = time.perf_counter(), 0.0
        w.fresh()
        w.talking = lambda frame: (False, 0.0)
        return w

    def test_pre_key_isolation(self):
        s, w = self.s, self.held_session()
        s.sound(tone(410))
        self.assertTrue(self.server.talk(True))
        self.assertEqual(w.mode, "held")
        s.sound(QUIET)                 # the packet before call setup resets the filter
        s.reset_mic()
        s.state = "live"
        s.sound(QUIET)
        self.server.talk(False, held=True)
        for _ in range(3):
            s.sound(QUIET)
        while not w.sound.empty():
            w.take(w.sound.get_nowait())
        self.assertEqual(len(self.received), 1)
        self.assertEqual(len(self.received[0]), 5 * FRAME)
        self.assertFalse(self.received[0].any())

    def test_press_during_wake_conversion(self):
        w = self.held_session()
        w.kept = [np.ones(FRAME)] * 4
        w.loud, w.quiet = 4, self.app.wake.EARLY - 1
        convert = np.frombuffer
        def press(*a, **kw):
            self.assertTrue(self.server.talk(True))
            return convert(*a, **kw)
        with patch.object(np, "frombuffer", press):
            w.take((time.perf_counter(), tone(410)))
        self.assertEqual(w.mode, "held")
        self.assertEqual(self.received, [])
        self.assertEqual(len(w.kept), 4)

    def test_press_serializes_cleanup_and_delivery(self):
        s, w = self.s, self.held_session()
        cleaning, resume = threading.Event(), threading.Event()
        def clean(data):
            cleaning.set()
            self.assertTrue(resume.wait(2))
            return data
        s.speakers.clean = clean
        with ThreadPoolExecutor(2) as pool:
            packet = pool.submit(s.sound, tone(410))
            try:
                self.assertTrue(cleaning.wait(2))
                press = pool.submit(self.server.talk, True)
            finally:
                resume.set()
            packet.result()
            self.assertTrue(press.result())
        before = w.sound.get_nowait()
        self.assertLess(before[0], w.pressed)
        self.assertEqual(w.sound.get_nowait(), "press")

    def test_idle_capture_stops_reset_the_filter(self):
        app, s = self.app, self.s
        s.configure_mic({"mic_highpass": True})
        def fresh(stop):
            s.mic_filter.clean(tone(410))
            stop()
            self.assertEqual(s.mic_filter.clean(QUIET), QUIET)
        fresh(lambda: s.finish(""))
        fresh(lambda: app.Server.push(self.server, t="wait", phrase="", on=True))
        s.door, s.timers, s.log = threading.Lock(), Fake(poke=None), lambda *a, **kw: None
        s.voice.hush, s.voice.lost = lambda: None, lambda reason: False
        with patch.object(app, "pc", Fake(k=Fake(SetEvent=lambda event: None))):
            for on in (True, False):
                with patch.object(app.silent, "on", on):
                    fresh(s.silence)

    def test_speaker_overlap_cleared_at_press(self):
        s = self.s
        self.held_session()
        s.speakers = monitor = self.app.Speakers()
        monitor.on = True
        s.sound(tone(410))
        self.assertTrue(monitor.mic.rest.any())
        monitor.tail = monitor.mic.rest.copy()
        self.server.talk(True)
        self.assertFalse(monitor.mic.rest.any())
        self.assertIsNone(monitor.tail)
        self.assertEqual(monitor.clean(QUIET), QUIET)

    def test_socket_capture_boundary(self):
        app, server, s = self.app, self.server, self.s
        w = self.held_session()
        server.shelled, server.known = True, lambda req: True
        s.back_again = s.rings = lambda: None
        s.line = Fake(shown=False)
        s.end = lambda *args: None
        outgoing = []
        class Socket:
            async def prepare(self, request):
                pass

            async def send_json(self, message):
                outgoing.append(message)

            async def __aiter__(sock):
                audio = lambda data: Fake(type=app.WSMsgType.BINARY, data=data)
                event = lambda **m: Fake(type=app.WSMsgType.TEXT, data=json.dumps(m))
                server.talk(True)
                cut = self.messages[-1]["cut"]
                yield audio(tone(410))
                yield event(t="mic ready", of="stale")
                yield audio(tone(410))
                yield event(t="mic ready", of=cut)
                yield audio(QUIET)
                yield audio(tone(500))
                yield event(t="mic reset")
                yield audio(QUIET)

        req = Fake(headers={"Origin": f"http://127.0.0.1:{server.port}"}, query={})
        with patch.object(app.web, "WebSocketResponse", return_value=Socket()), \
                patch.object(app.native, "locked", return_value=False), \
                patch.object(app.parts, "shown", return_value={"voice": {"use": "local"}, "brain": {"use": "local"}}):
            asyncio.run(server.live(req))
        self.assertIn(dict(t="settings", mic_highpass=False, mic_external_dsp=False), outgoing)
        frames = [x[1] for x in w.sound.queue if isinstance(x, tuple)]
        self.assertEqual(len(frames), 3)
        self.assertEqual(frames[0], QUIET)
        self.assertNotEqual(frames[1], QUIET)
        self.assertEqual(frames[2], QUIET)


if __name__ == "__main__":
    unittest.main(verbosity=2)
