"""Behavioral and negative-control tests for TP-70 (turnend shadow mode) & TP-78 (patience + HoldUntilGo)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace as Fake
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(SRC), str(LAB)]

import ears  # noqa: E402
import patience_bench  # noqa: E402
import tongue  # noqa: E402
import turnend  # noqa: E402
import words  # noqa: E402


def _make_complete_clip(seed: int = 1, speech_s: float = 0.9, silence_s: float = 0.36, offset: float = 0.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(speech_s * turnend.RATE)
    t = np.arange(n, dtype=np.float32) / turnend.RATE
    f0 = 158.0 - 38.0 * (t / speech_s)
    phase = 2.0 * np.pi * np.cumsum(f0) / turnend.RATE
    wave = 0.24 * np.sin(phase) + 0.08 * np.sin(2.0 * phase)
    env = np.where(t < 0.65 * speech_s, 1.0, 1.0 - 0.78 * ((t - 0.65 * speech_s) / (0.35 * speech_s)))
    speech = (wave * env + rng.normal(0.0, 0.002, n)).astype(np.float32)
    tail = rng.normal(0.0, 0.0003, int(silence_s * turnend.RATE)).astype(np.float32)
    return np.concatenate((speech, tail)) + np.float32(offset)


def _make_abrupt_clip(seed: int = 2, speech_s: float = 0.8, silence_s: float = 0.05) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(speech_s * turnend.RATE)
    t = np.arange(n, dtype=np.float32) / turnend.RATE
    f0 = 138.0 + 22.0 * (t / speech_s)
    phase = 2.0 * np.pi * np.cumsum(f0) / turnend.RATE
    wave = 0.24 * np.sin(phase) + 0.08 * np.sin(2.0 * phase)
    speech = (wave + rng.normal(0.0, 0.002, n)).astype(np.float32)
    tail = rng.normal(0.0, 0.0003, int(silence_s * turnend.RATE)).astype(np.float32)
    return np.concatenate((speech, tail))


def _make_hesitation_clip(seed: int = 3, speech_s: float = 0.75, silence_s: float = 0.26) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(speech_s * turnend.RATE)
    t = np.arange(n, dtype=np.float32) / turnend.RATE
    f0 = 132.0 + 18.0 * (t / speech_s)
    phase = 2.0 * np.pi * np.cumsum(f0) / turnend.RATE
    wave = 0.22 * np.sin(phase) + 0.05 * np.sin(2.0 * phase)
    env = 0.82 + 0.18 * (t / speech_s)
    speech = (wave * env + rng.normal(0.0, 0.002, n)).astype(np.float32)
    tail = rng.normal(0.0, 0.0003, int(silence_s * turnend.RATE)).astype(np.float32)
    return np.concatenate((speech, tail))


class TestAcousticBaselineBackend(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = turnend.AcousticBaselineBackend()

    def test_speed_under_two_milliseconds(self) -> None:
        clip = _make_complete_clip(speech_s=1.5, silence_s=0.38)
        self.backend.predict(clip)
        times_ms = []
        for _ in range(100):
            t0 = time.perf_counter()
            prob = self.backend.predict(clip)
            times_ms.append((time.perf_counter() - t0) * 1000.0)
            self.assertIsNotNone(prob)
        p50_ms = float(np.percentile(times_ms, 50))
        self.assertLess(p50_ms, 2.0, f"AcousticBaselineBackend p50 {p50_ms:.3f} ms exceeded 2 ms")

    def test_separates_completed_from_abrupt_hesitation_and_noise(self) -> None:
        done = _make_complete_clip(silence_s=0.36)
        done_read_edge = _make_complete_clip(silence_s=0.128)
        abrupt = _make_abrupt_clip(silence_s=0.05)
        hesitation = _make_hesitation_clip(silence_s=0.26)
        noise = np.random.default_rng(9).normal(0.0, 0.04, 16000).astype(np.float32)
        silence = np.zeros(16000, dtype=np.float32)

        self.assertGreaterEqual(self.backend.predict(done), 0.88)
        self.assertGreaterEqual(self.backend.predict(done_read_edge), 0.88)
        self.assertLess(self.backend.predict(abrupt), 0.40)
        self.assertLess(self.backend.predict(hesitation), 0.45)
        self.assertLess(self.backend.predict(noise), 0.35)
        self.assertLess(self.backend.predict(silence), 0.35)

    def test_handles_dc_offset_int16_stereo_and_nan(self) -> None:
        done = _make_complete_clip(silence_s=0.36)
        dc = _make_complete_clip(silence_s=0.36, offset=0.25)
        int16_pcm = (done * 32767.0).clip(-32768, 32767).astype(np.int16)
        stereo = np.stack([done, done], axis=-1)

        p_ref = self.backend.predict(done)
        self.assertAlmostEqual(p_ref, self.backend.predict(dc), delta=0.02)
        self.assertAlmostEqual(p_ref, self.backend.predict(int16_pcm), delta=0.02)
        self.assertAlmostEqual(p_ref, self.backend.predict(stereo), delta=0.02)

        corrupt = done.copy()
        corrupt[100] = np.nan
        self.assertIsNone(self.backend.predict(corrupt))


class TestExternalModelAdapter(unittest.TestCase):
    def test_callable_and_onnx_session_wrapping(self) -> None:
        text_only = turnend.ExternalModelAdapter("livekit-v1.1", lambda text: 0.91 if text.endswith(".") else 0.22)
        self.addCleanup(text_only.close)
        self.assertAlmostEqual(text_only.predict(np.zeros(8000, dtype=np.float32), "Open Chrome."), 0.91)
        self.assertAlmostEqual(text_only.predict(np.zeros(8000, dtype=np.float32), "Open Chrome and"), 0.22)

        fake_onnx = Fake(
            get_inputs=lambda: [Fake(name="input_features", shape=[1, 16000])],
            run=lambda _out, feed: [np.array([[0.89]], dtype=np.float32)] if "input_features" in feed else [],
        )
        onnx_adapter = turnend.ExternalModelAdapter("smart-turn-v3.2", fake_onnx)
        self.addCleanup(onnx_adapter.close)
        self.assertAlmostEqual(onnx_adapter.predict(np.zeros(16000, dtype=np.float32)), 0.89, places=4)

    def test_crashing_and_hanging_backends_fail_safely_to_none(self) -> None:
        def boom(_audio):
            raise RuntimeError("ONNX CUDA OOM")

        broken = turnend.ExternalModelAdapter("broken", boom)
        self.addCleanup(broken.close)
        self.assertIsNone(broken.predict(np.zeros(1600, dtype=np.float32)))
        self.assertEqual(broken.error_count, 1)
        self.assertIn("RuntimeError", broken.last_error or "")

        nan_adapter = turnend.ExternalModelAdapter("nan", lambda _a: float("nan"))
        self.addCleanup(nan_adapter.close)
        self.assertIsNone(nan_adapter.predict(np.zeros(1600, dtype=np.float32)))
        self.assertEqual(nan_adapter.error_count, 1)

        calls = {"n": 0}

        def slow_first(_audio):
            calls["n"] += 1
            if calls["n"] == 1:
                time.sleep(0.45)
                return 0.95
            return 0.87

        timed = turnend.ExternalModelAdapter("slow", slow_first, timeout_s=0.02)
        self.addCleanup(timed.close)
        t0 = time.perf_counter()
        self.assertIsNone(timed.predict(np.zeros(1600, dtype=np.float32)))
        self.assertLess(time.perf_counter() - t0, 0.25)
        self.assertEqual(timed.timeout_count, 1)
        # Subsequent call recovers via a fresh worker rather than blocking on the hung call.
        self.assertAlmostEqual(timed.predict(np.zeros(1600, dtype=np.float32)), 0.87)


class TestShadowAndGate(unittest.TestCase):
    def tearDown(self) -> None:
        tongue.use("en")

    def test_shadow_mode_logs_without_altering_waits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "shadow.jsonl"
            evaluator = turnend.ShadowTurnEvaluator(
                turnend.AcousticBaselineBackend(),
                mode="shadow",
                telemetry_path=log_path,
            )
            clip = _make_complete_clip(silence_s=0.36)
            res = evaluator(clip, "The mats arrived.")
            self.assertIsNone(res)
            self.assertEqual(len(evaluator.records), 1)
            rec = evaluator.records[0]
            self.assertEqual(rec.model_name, "acoustic-baseline")
            self.assertGreaterEqual(rec.prob or 0.0, 0.88)
            self.assertAlmostEqual(rec.heuristic_wait_ms, 1400.0)
            self.assertAlmostEqual(rec.predicted_wait_ms, 100.0)
            self.assertAlmostEqual(rec.would_shorten_ms, 1300.0)
            self.assertFalse(rec.cut_off_risk)
            self.assertEqual(rec.text_len, len("The mats arrived."))
            self.assertFalse(rec.applied)

            lines = log_path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 1)
            payload = json.loads(lines[0])
            self.assertEqual(payload["model_name"], "acoustic-baseline")
            self.assertEqual(payload["would_shorten_ms"], 1300.0)

    def test_shorten_only_guards_open_endings_multilingually(self) -> None:
        always_confident = turnend.ExternalModelAdapter("always-high", lambda _a, _t="": 0.96)
        self.addCleanup(always_confident.close)
        active = turnend.ShadowTurnEvaluator(always_confident, mode="shorten_only", threshold=0.88)
        clip = _make_complete_clip(silence_s=0.36)

        open_cases = [
            ("en", "send an email to"),
            ("en", "open Chrome and"),
            ("en", "change it to uh"),
            ("en", "open it with"),
            ("en", "check if"),
            ("en", "wait"),
            ("en", "Open Chrome,"),
            ("de", "Schick eine E-Mail an"),
            ("de", "Öffne Chrome und"),
            ("de", "Ich möchte das äh"),
            ("es", "Envía un correo a"),
            ("es", "Abre Chrome y"),
            ("fr", "Envoie un mail à"),
            ("fr", "Ouvre Chrome et"),
            ("zh", "帮我发邮件给"),
            ("zh", "打开设置并"),
            ("ja", "メールを送信してそして"),
            ("ja", "設定を開いてえっと"),
            ("ko", "이메일 보내줘 그리고"),
            ("ko", "설정을 열고"),
        ]
        for lang, text in open_cases:
            tongue.use(lang)
            self.assertTrue(turnend.is_open_ending(text), f"Expected open ending for ({lang}): {text!r}")
            self.assertIsNone(active(clip, text), f"Must NEVER shorten open ending ({lang}): {text!r}")

        # Complete sentences (including English stranded prepositions/questions & German separable verbs) must remain allowed.
        complete_cases = [
            ("en", "The mats arrived."),
            ("en", "Close the tab I'm on."),
            ("en", "Open the project we talked about."),
            ("en", "What is this for?"),
            ("en", "Who are they talking to?"),
            ("en", "Click on About."),
            ("de", "Mach den Tab zu."),
            ("de", "Halt das Video an."),
            ("es", "Abre la calculadora."),
            ("fr", "Ouvre la calculatrice."),
            ("zh", "打开谷歌浏览器。"),
            ("ja", "電卓を開いて。"),
            ("ko", "크롬 열어줘."),
        ]
        for lang, text in complete_cases:
            tongue.use(lang)
            self.assertFalse(turnend.is_open_ending(text), f"False open-ending block for ({lang}): {text!r}")
            score = active(clip, text)
            self.assertIsNotNone(score, f"Expected shortening score on complete ({lang}): {text!r}")
            self.assertGreaterEqual(score, 0.88)

        # Low-prob or empty text must never shorten.
        low_backend = turnend.ExternalModelAdapter("low", lambda _a, _t="": 0.50)
        self.addCleanup(low_backend.close)
        conservative = turnend.ShadowTurnEvaluator(low_backend, mode="shorten_only", threshold=0.88)
        tongue.use("en")
        self.assertIsNone(conservative(clip, "The mats arrived."))
        self.assertIsNone(active(clip, ""))

    def test_evaluate_shadow_gate_approval_and_negative_controls(self) -> None:
        good_records = [
            turnend.ShadowRecord("fast-clean", 0.94, 1400.0, 100.0, 1300.0, False, 18, baseline_cutoff=False, candidate_cutoff=False),
            turnend.ShadowRecord("fast-clean", 0.92, 700.0, 100.0, 600.0, False, 14, baseline_cutoff=False, candidate_cutoff=False),
            turnend.ShadowRecord("fast-clean", 0.40, 1800.0, 1800.0, 0.0, False, 20, baseline_cutoff=False, candidate_cutoff=False),
        ]
        ok = turnend.evaluate_shadow(good_records)
        self.assertTrue(ok.promote_safe)
        self.assertGreaterEqual(ok.median_saved_ms, 200.0)
        self.assertLessEqual(ok.candidate_cutoffs, ok.baseline_cutoffs)

        # Negative control: fast savings >= 200 ms, BUT increases cut-offs -> MUST reject.
        aggressive_records = [
            turnend.ShadowRecord("aggressive", 0.95, 1400.0, 100.0, 1300.0, False, 18, baseline_cutoff=False, candidate_cutoff=False),
            turnend.ShadowRecord("aggressive", 0.91, 1400.0, 100.0, 1300.0, True, 16, baseline_cutoff=False, candidate_cutoff=True),
            turnend.ShadowRecord("aggressive", 0.90, 700.0, 100.0, 600.0, False, 12, baseline_cutoff=False, candidate_cutoff=False),
        ]
        rejected_cutoffs = turnend.evaluate_shadow(aggressive_records)
        self.assertFalse(rejected_cutoffs.promote_safe)
        self.assertGreater(rejected_cutoffs.candidate_cutoffs, rejected_cutoffs.baseline_cutoffs)

        # Negative control: zero extra cut-offs, BUT savings < 200 ms -> MUST reject.
        tiny_gain = [
            turnend.ShadowRecord("tiny", 0.90, 250.0, 100.0, 150.0, False, 12, baseline_cutoff=False, candidate_cutoff=False),
        ]
        rejected_gain = turnend.evaluate_shadow(tiny_gain)
        self.assertFalse(rejected_gain.promote_safe)
        self.assertLess(rejected_gain.median_saved_ms, 200.0)

        # Empty records -> safe non-promotion.
        self.assertFalse(turnend.evaluate_shadow([]).promote_safe)


class TestEarsIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_read = ears.read
        self._orig_voices = ears.voices

    def tearDown(self) -> None:
        ears.read = self._orig_read
        ears.voices = self._orig_voices
        tongue.use("en")

    def _drive_phrase(self, text: str, ending: object, audio_body: np.ndarray) -> tuple[ears.Ears, list[tuple[str, object]]]:
        ears.voices = lambda: None
        ears.read = lambda model, sound, likely=None: text
        heard_events: list[tuple[str, object]] = []
        e = ears.Ears(lambda said, _b, _e: heard_events.append((said, e.sure)), Fake(), whole=True, ending=ending)
        self.addCleanup(e.close)
        self.assertTrue(e.up.wait(5))
        silence = np.zeros(int(0.45 * ears.RATE), dtype=np.float32)
        wav = np.concatenate((np.zeros(4000, dtype=np.float32), audio_body, silence))
        e.feed((wav * 32767.0).clip(-32768, 32767).astype(np.int16).tobytes())
        deadline = time.perf_counter() + 4.0
        while not heard_events and time.perf_counter() < deadline:
            time.sleep(0.02)
        self.assertTrue(heard_events, f"Ears failed to deliver phrase {text!r}, failed={e.failed!r}")
        return e, heard_events

    def test_ears_legacy_one_arg_and_shadow_and_active_modes(self) -> None:
        clip = _make_complete_clip(silence_s=0.02)

        # 1. Legacy 1-arg judge contract
        e1, ev1 = self._drive_phrase("Open Chrome.", lambda s: 0.77 if len(s) > 0 else 0.0, clip)
        self.assertAlmostEqual(ev1[0][1], 0.77)
        self.assertIsNone(e1.failed)

        # 2. Shadow mode receives decoded text, records telemetry, keeps e.sure == None
        shadow = turnend.ShadowTurnEvaluator(turnend.AcousticBaselineBackend(), mode="shadow")
        e2, ev2 = self._drive_phrase("The mats arrived.", shadow, clip)
        self.assertIsNone(ev2[0][1])
        self.assertIsNone(e2.failed)
        self.assertEqual(len(shadow.records), 1)
        self.assertEqual(shadow.records[0].text, "The mats arrived.")
        self.assertGreaterEqual(shadow.records[0].prob or 0.0, 0.88)

        # 3. shorten_only sets e.sure on completed utterance, keeps None on open ending
        active = turnend.ShadowTurnEvaluator(turnend.AcousticBaselineBackend(), mode="shorten_only")
        e3, ev3 = self._drive_phrase("The mats arrived.", active, clip)
        self.assertIsNotNone(ev3[0][1])
        self.assertGreaterEqual(ev3[0][1], 0.88)
        self.assertEqual(words.patience("The mats arrived.", ev3[0][1]), 0.1)

        e4, ev4 = self._drive_phrase("Send an email to", active, clip)
        self.assertIsNone(ev4[0][1])
        self.assertIsNone(e4.failed)

        # 4. Crashing backend inside ShadowTurnEvaluator never sets e.failed or drops speech
        crashing = turnend.ExternalModelAdapter("crasher", lambda _a: 1 / 0)
        self.addCleanup(crashing.close)
        safe_eval = turnend.ShadowTurnEvaluator(crashing, mode="shorten_only")
        e5, ev5 = self._drive_phrase("Open Chrome.", safe_eval, clip)
        self.assertEqual(ev5[0][0], "Open Chrome.")
        self.assertIsNone(ev5[0][1])
        self.assertIsNone(e5.failed)


class TestHoldUntilGo(unittest.TestCase):
    def test_accumulates_multi_pause_and_ignores_mid_dictation_go(self) -> None:
        now = [100.0]
        ctrl = turnend.HoldUntilGo(clock=lambda: now[0])

        # Normal pass-through outside hold mode
        self.assertEqual(ctrl.on_chunk("open calculator"), "open calculator")
        self.assertFalse(ctrl.active)

        # Enter hold mode
        self.assertIsNone(ctrl.on_chunk("Wait until I say go"))
        self.assertTrue(ctrl.active)

        chunks = [
            "open Chrome",
            "go to google.com",          # negative control: MUST NOT prematurely fire
            "let's go to the store",     # negative control: MUST NOT prematurely fire
            "go to settings",            # negative control: MUST NOT prematurely fire
            "tell him to go ahead",      # negative control: preposition before "go ahead"
            "click privacy and clear cache",
        ]
        for idx, chunk in enumerate(chunks, 1):
            now[0] += 4.5  # arbitrary long pauses between chunks
            self.assertIsNone(ctrl.on_chunk(chunk), f"Premature fire on chunk: {chunk!r}")
            self.assertTrue(ctrl.active)
            self.assertEqual(ctrl.pause_count, idx)

        self.assertGreater(ctrl.held_duration_ms, 20000.0)
        out = ctrl.on_chunk("okay go")
        self.assertFalse(ctrl.active)
        self.assertEqual(ctrl.last_status, "released")
        self.assertEqual(out, " ".join(chunks))

    def test_all_triggers_inline_and_terminal_releases_and_cancel(self) -> None:
        ctrl = turnend.HoldUntilGo()

        # Trigger + inline payload + terminal "go now"
        self.assertIsNone(ctrl.on_chunk("hold until I say go, open Notepad"))
        self.assertTrue(ctrl.active)
        self.assertEqual(ctrl.on_chunk("write hello world, go now"), "open Notepad write hello world")
        self.assertFalse(ctrl.active)

        # Trigger variant + "do it now"
        self.assertIsNone(ctrl.on_chunk("don't start until I say go"))
        self.assertIsNone(ctrl.on_chunk("open terminal"))
        self.assertEqual(ctrl.on_chunk("do it now"), "open terminal")

        # Trigger variant + "start now" + "go ahead" + "alright go"
        for trigger, release in (
            ("wait for my go", "go ahead"),
            ("wait until I say go", "start now"),
            ("hold until I say go", "alright go"),
            ("wait until I say go", "go"),
        ):
            self.assertIsNone(ctrl.on_chunk(trigger))
            self.assertIsNone(ctrl.on_chunk("check status"))
            self.assertEqual(ctrl.on_chunk(release), "check status")

        # Cancellation aborts cleanly with 0 actions
        for cancel_cue in ("never mind", "cancel", "stop"):
            self.assertIsNone(ctrl.on_chunk("wait until I say go"))
            self.assertIsNone(ctrl.on_chunk("delete all drafts"))
            self.assertIsNone(ctrl.on_chunk(cancel_cue))
            self.assertFalse(ctrl.active)
            self.assertEqual(ctrl.chunks, ())
            self.assertEqual(ctrl.last_status, "cancelled")

        # Empty hold + "go" produces no ghost action
        self.assertIsNone(ctrl.on_chunk("wait until I say go"))
        self.assertIsNone(ctrl.on_chunk("go"))
        self.assertFalse(ctrl.active)


class TestPatienceBenchmark(unittest.TestCase):
    def test_patience_bench_runs_fast_with_valid_multilang_stats(self) -> None:
        patience_bench.warm_languages()
        t0 = time.perf_counter()
        result = patience_bench.run_benchmark()
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 2.0)
        self.assertLess(result["elapsed_ms"], 2000.0)

        cand = result["candidate"]
        agg = result["aggressive_control"]
        self.assertTrue(cand["promote_safe"], cand)
        self.assertGreaterEqual(cand["median_saved_ms"], 200.0)
        self.assertLessEqual(cand["candidate_cutoffs"], cand["baseline_cutoffs"])
        self.assertFalse(agg["promote_safe"], agg)
        self.assertGreater(agg["candidate_cutoffs"], agg["baseline_cutoffs"])
        for lang in ("en", "de", "es", "fr", "zh", "ja"):
            self.assertIn(lang, cand["by_language"])
            stats = cand["by_language"][lang]
            self.assertGreaterEqual(stats["baseline_p95_ms"], stats["baseline_p50_ms"])
            self.assertGreaterEqual(stats["candidate_p95_ms"], stats["candidate_p50_ms"])

        proc = subprocess.run(
            [sys.executable, str(LAB / "patience_bench.py"), "--json"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        cli_data = json.loads(proc.stdout)
        self.assertTrue(cli_data["candidate"]["promote_safe"])


if __name__ == "__main__":
    unittest.main()
