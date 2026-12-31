"""Audio/text end-of-turn shadow evaluator, gate evaluation, and explicit voice hold mode.

TP-70: Provides a zero-extra-dependency TurnBackend protocol, a pure-numpy
AcousticBaselineBackend (< 2 ms on 16 kHz PCM), an isolated ExternalModelAdapter
for runtime-injected ONNX/callable detectors (Smart Turn, LiveKit, VAP), and
ShadowTurnEvaluator matching ears.Ears' ending hook in strict shadow mode by
default (plus conservative shorten_only mode with multilingual open-ending guard).

TP-78: Provides latency percentile summaries (p50/p95 across languages) and
HoldUntilGo for explicit "wait until I say go" multi-pause accumulation.
"""
from __future__ import annotations

import collections
from dataclasses import asdict, dataclass
import inspect
import json
import math
from pathlib import Path
import queue
import re
import threading
import time
from typing import Any, Callable, Iterable, Protocol, runtime_checkable

import numpy as np

import tongue
import words

RATE = 16000
DEFAULT_THRESHOLD = 0.88


@runtime_checkable
class TurnBackend(Protocol):
    """Protocol for acoustic/multimodal end-of-turn probability predictors."""

    name: str

    def predict(self, audio_16k: Any, text: str = "") -> float | None:
        """Return completion probability in [0, 1], or None on failure/unavailable."""


def _to_mono_float32(audio_16k: Any) -> np.ndarray | None:
    """Normalize arbitrary PCM array-like input into contiguous 1D float32 [-1, 1] audio."""
    if audio_16k is None:
        return None
    arr = np.asarray(audio_16k)
    if arr.size == 0:
        return np.zeros(0, dtype=np.float32)
    if arr.ndim > 1:
        arr = arr.mean(axis=-1) if arr.shape[-1] <= 8 else arr.reshape(-1)
    if np.issubdtype(arr.dtype, np.integer):
        arr = arr.astype(np.float32) / 32768.0
    else:
        arr = arr.astype(np.float32, copy=False)
    if not np.all(np.isfinite(arr)):
        return None
    return arr


class AcousticBaselineBackend:
    """Pure-numpy acoustic tail analyzer running in < 2 ms on 16 kHz float32 audio.

    Combines four complementary acoustic finality cues without external packages:
    1. Trailing silence duration (ms) relative to utterance dynamic floor.
    2. Terminal energy drop (core active RMS vs final active syllable RMS).
    3. RMS decay slope across the active tail envelope.
    4. F0 (pitch) slope on voiced tail windows via batched rFFT autocorrelation.
    """

    def __init__(self, *, name: str = "acoustic-baseline", sample_rate: int = RATE, frame_ms: int = 20):
        self.name = name
        self.sample_rate = int(sample_rate)
        self.frame_ms = int(frame_ms)
        self._frame_len = max(160, (self.sample_rate * self.frame_ms) // 1000)
        self._hann = np.hanning(512).astype(np.float32)

    def _analyze_array(self, x: np.ndarray) -> dict[str, float]:
        if len(x) < self.sample_rate // 10:
            return {
                "trailing_silence_ms": 0.0,
                "active_duration_ms": 0.0,
                "rms_decay_slope": 0.0,
                "terminal_energy_drop": 0.0,
                "pitch_slope_hz": 0.0,
                "prob": 0.25,
            }

        x = x - float(np.mean(x))
        n_frames = len(x) // self._frame_len
        if n_frames < 4:
            return {
                "trailing_silence_ms": 0.0,
                "active_duration_ms": 0.0,
                "rms_decay_slope": 0.0,
                "terminal_energy_drop": 0.0,
                "pitch_slope_hz": 0.0,
                "prob": 0.25,
            }

        frames = x[: n_frames * self._frame_len].reshape(n_frames, self._frame_len)
        rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
        ref = float(np.percentile(rms, 92))
        floor = float(np.min(rms))
        if ref < 2e-3 or ref < 1.8 * max(floor, 1e-4):
            return {
                "trailing_silence_ms": float(n_frames * self.frame_ms),
                "active_duration_ms": 0.0,
                "rms_decay_slope": 0.0,
                "terminal_energy_drop": 0.0,
                "pitch_slope_hz": 0.0,
                "prob": 0.15,
            }

        sil_thresh = max(floor * 2.5, 0.14 * ref, 1.5e-3)
        active_idx = np.flatnonzero(rms > sil_thresh)
        if active_idx.size == 0:
            return {
                "trailing_silence_ms": float(n_frames * self.frame_ms),
                "active_duration_ms": 0.0,
                "rms_decay_slope": 0.0,
                "terminal_energy_drop": 0.0,
                "pitch_slope_hz": 0.0,
                "prob": 0.15,
            }

        first_active = int(active_idx[0])
        last_active = int(active_idx[-1])
        trailing_silence_ms = float((n_frames - 1 - last_active) * self.frame_ms)
        speech_rms = rms[first_active : last_active + 1]
        active_duration_ms = float(len(speech_rms) * self.frame_ms)
        if len(speech_rms) < 3:
            return {
                "trailing_silence_ms": trailing_silence_ms,
                "active_duration_ms": active_duration_ms,
                "rms_decay_slope": 0.0,
                "terminal_energy_drop": 0.0,
                "pitch_slope_hz": 0.0,
                "prob": 0.25,
            }

        tail_n = min(8, max(2, len(speech_rms) // 4))
        core_slice = speech_rms[: max(1, len(speech_rms) - tail_n)]
        core_rms = max(float(np.percentile(core_slice, 75)), 1e-6)
        tail_rms = float(np.mean(speech_rms[-tail_n:]))
        terminal_energy_drop = max(0.0, min(1.0, 1.0 - (tail_rms / core_rms)))

        env = speech_rms[-min(len(speech_rms), 25) :]
        norm_env = env / max(float(env.max()), 1e-6)
        t = np.arange(len(norm_env), dtype=np.float32)
        t_c = t - float(t.mean())
        denom = float(np.dot(t_c, t_c))
        rms_decay_slope = float(np.dot(t_c, norm_env - float(norm_env.mean())) / denom) if denom > 1e-9 else 0.0

        pitch_slope_hz = 0.0
        end_sample = (last_active + 1) * self._frame_len
        win_len = 512
        max_wins = 8
        start_sample = max(0, end_sample - max_wins * win_len)
        tail_audio = x[start_sample:end_sample]
        k = len(tail_audio) // win_len
        if k >= 3:
            w_frames = tail_audio[len(tail_audio) - k * win_len :].reshape(k, win_len)
            w_frames = (w_frames - w_frames.mean(axis=1, keepdims=True)) * self._hann
            spec = np.fft.rfft(w_frames, n=1024, axis=1)
            acf = np.fft.irfft(spec.real * spec.real + spec.imag * spec.imag, axis=1)[:, :300]
            acf0 = acf[:, 0:1] + 1e-9
            norm_acf = acf / acf0
            min_lag, max_lag = 45, 250  # ~64 Hz to ~355 Hz at 16 kHz
            search = norm_acf[:, min_lag:max_lag]
            best_rel = np.argmax(search, axis=1)
            best_val = search[np.arange(k), best_rel]
            voiced_mask = best_val > 0.35
            if int(np.count_nonzero(voiced_mask)) >= 3:
                f0 = float(self.sample_rate) / (best_rel[voiced_mask].astype(np.float32) + min_lag)
                tv = np.flatnonzero(voiced_mask).astype(np.float32)
                tv_c = tv - float(tv.mean())
                v_denom = float(np.dot(tv_c, tv_c))
                if v_denom > 1e-9:
                    pitch_slope_hz = float(np.dot(tv_c, f0 - float(f0.mean())) / v_denom)

        sil_score = (trailing_silence_ms - 135.0) / 60.0
        drop_score = (terminal_energy_drop - 0.22) * 5.0
        slope_score = (-rms_decay_slope - 0.012) * 55.0
        pitch_score = float(np.clip(-pitch_slope_hz * 0.14, -1.2, 1.4))
        dur_bonus = 0.25 if active_duration_ms >= 300.0 else -0.6

        # Require both trailing silence AND prosodic decay rather than silence alone.
        z = sil_score + drop_score + slope_score + pitch_score + dur_bonus - 0.45
        if trailing_silence_ms < 80.0 or terminal_energy_drop < 0.12 or (trailing_silence_ms < 200.0 and terminal_energy_drop < 0.25):
            z = min(z, -0.6)
        prob = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
        return {
            "trailing_silence_ms": round(trailing_silence_ms, 2),
            "active_duration_ms": round(active_duration_ms, 2),
            "rms_decay_slope": round(rms_decay_slope, 5),
            "terminal_energy_drop": round(terminal_energy_drop, 4),
            "pitch_slope_hz": round(pitch_slope_hz, 3),
            "prob": round(prob, 4),
        }

    def analyze(self, audio_16k: Any, text: str = "") -> dict[str, float]:
        del text
        x = _to_mono_float32(audio_16k)
        if x is None:
            return {
                "trailing_silence_ms": 0.0,
                "active_duration_ms": 0.0,
                "rms_decay_slope": 0.0,
                "terminal_energy_drop": 0.0,
                "pitch_slope_hz": 0.0,
                "prob": 0.25,
            }
        return self._analyze_array(x)

    def predict(self, audio_16k: Any, text: str = "") -> float | None:
        try:
            x = _to_mono_float32(audio_16k)
            if x is None:
                return None
            return float(self._analyze_array(x)["prob"])
        except Exception:
            return None


def _signature_dispatcher(fn: Callable[..., Any]) -> Callable[[Any, str], Any]:
    """Bind a callable without swallowing genuine runtime TypeErrors inside fn."""
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return lambda audio, _text: fn(audio)
    names = {p.name: p for p in params}
    if "text" in names and names["text"].kind in (
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
        inspect.Parameter.KEYWORD_ONLY,
    ):
        pos_only = [p for p in params if p.kind == inspect.Parameter.POSITIONAL_ONLY]
        if any(p.name == "audio" or p.name == "audio_16k" for p in pos_only) or params[0].name != "text":
            return lambda audio, text: fn(audio, text=text)
        return lambda _audio, text: fn(text=text)
    pos = [
        p
        for p in params
        if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    if len(pos) == 1 and pos[0].name == "text":
        return lambda _audio, text: fn(text)
    if len(pos) >= 2 or any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params):
        return lambda audio, text: fn(audio, text)
    return lambda audio, _text: fn(audio)


def _onnx_runner(session: Any) -> Callable[[Any, str], float | None]:
    """Wrap a duck-typed ONNX Runtime InferenceSession (get_inputs + run)."""
    meta = session.get_inputs()[0]
    input_name = meta.name
    shape = getattr(meta, "shape", None) or (1, -1)
    rank = len(shape)

    def run(audio_16k: Any, _text: str) -> float | None:
        arr = _to_mono_float32(audio_16k)
        if arr is None:
            return None
        if rank >= 3:
            tensor = arr.reshape((1,) * (rank - 1) + (-1,))
        elif rank == 2:
            tensor = arr.reshape(1, -1)
        else:
            tensor = arr
        outputs = session.run(None, {input_name: tensor})
        if not outputs:
            return None
        out = np.asarray(outputs[0], dtype=np.float64).ravel()
        if out.size == 0:
            return None
        return float(out[-1])

    return run


class ExternalModelAdapter:
    """Timeout- and error-isolated wrapper for LiveKit / Smart Turn / MaAI VAP models."""

    def __init__(
        self,
        name: str,
        predict_fn: Any,
        *,
        timeout_s: float = 0.05,
        sample_rate: int = RATE,
    ):
        self.name = str(name)
        self.predict_fn = predict_fn
        self.timeout_s = float(timeout_s)
        self.sample_rate = int(sample_rate)
        self.error_count = 0
        self.timeout_count = 0
        self.last_error: str | None = None
        self._lock = threading.Lock()
        self._worker_q: queue.Queue[tuple[Any, str, queue.Queue[tuple[bool, Any]]] | None] | None = None
        self._worker: threading.Thread | None = None

        if hasattr(predict_fn, "run") and hasattr(predict_fn, "get_inputs"):
            self._invoke = _onnx_runner(predict_fn)
        elif callable(predict_fn):
            self._invoke = _signature_dispatcher(predict_fn)
        else:
            raise TypeError(f"{name}: predict_fn must be callable or ONNX InferenceSession")

    def _ensure_worker(self) -> queue.Queue[tuple[Any, str, queue.Queue[tuple[bool, Any]]] | None]:
        if self._worker is not None and self._worker.is_alive() and self._worker_q is not None:
            return self._worker_q
        q_in: queue.Queue[tuple[Any, str, queue.Queue[tuple[bool, Any]]] | None] = queue.Queue()

        def loop() -> None:
            while True:
                item = q_in.get()
                if item is None:
                    return
                audio, text, resp_q = item
                try:
                    val = self._invoke(audio, text)
                    resp_q.put((True, val))
                except Exception as exc:
                    resp_q.put((False, repr(exc)[:300]))

        t = threading.Thread(target=loop, name=f"turnend-{self.name}", daemon=True)
        t.start()
        self._worker_q = q_in
        self._worker = t
        return q_in

    @staticmethod
    def _coerce_prob(raw: Any) -> float | None:
        if raw is None:
            return None
        val = float(raw)
        if math.isnan(val) or math.isinf(val):
            raise ValueError(f"non-finite probability: {raw!r}")
        return max(0.0, min(1.0, val))

    def predict(self, audio_16k: Any, text: str = "") -> float | None:
        if self.timeout_s <= 0:
            try:
                return self._coerce_prob(self._invoke(audio_16k, text))
            except Exception as exc:
                self.error_count += 1
                self.last_error = repr(exc)[:300]
                return None

        resp_q: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)
        with self._lock:
            q_in = self._ensure_worker()
            q_in.put((audio_16k, text, resp_q))
            try:
                ok, payload = resp_q.get(timeout=self.timeout_s)
            except queue.Empty:
                # Abandon the stuck worker so subsequent turns stay unblocked.
                self._worker = None
                self._worker_q = None
                self.timeout_count += 1
                self.last_error = f"timeout>{self.timeout_s}s"
                return None

        if not ok:
            self.error_count += 1
            self.last_error = str(payload)
            return None
        try:
            return self._coerce_prob(payload)
        except Exception as exc:
            self.error_count += 1
            self.last_error = repr(exc)[:300]
            return None

    def close(self) -> None:
        with self._lock:
            if self._worker_q is not None:
                self._worker_q.put(None)
            self._worker_q = None
            self._worker = None


# ---- Multilingual Open-Ending Guard -----------------------------------------
_TRAILING_CONT_PUNCT = re.compile(r"(?:[,،、，；;:…]|\.\.|(?:\s|^)[-–—])\s*$")
_STRIP_FINAL_PUNCT = re.compile(r"[.!?。！？\s\"'”’」』）】]+$")

# English open endings checked even when global tongue.code is another language.
_EN_HESITATION = re.compile(
    r"(?i)(?:^|\b)(?:uh+|um+|uhm|er+|erm|hmm+|hm|wait|hold on|hang on|let me (?:think|see)|you know|i mean)\W*$"
)
_EN_OPEN_CONJ = re.compile(
    r"(?i)\b(?:and|but|or|nor|yet|so|because|if|unless|although|though|while|whereas|since|until|whether|once|whenever)\W*$"
)
_EN_OPEN_DET = re.compile(
    r"(?i)\b(?:a|an|the|my|your|his|her|our|their|whose|which|that|called|named|titled|saying|says|some|every|each)\W*$"
)
_EN_OPEN_PREP = re.compile(
    r"(?i)\b(?:to|for|with|from|into|onto|between|among|through|toward|towards|without|against|during|about)\W*$"
)
_EN_COMPLETE_Q_END = re.compile(
    r"(?i)^(?:who|what|where|which|when)\b.*\b(?:for|like|with|of|to|about|by|from)\?$"
)

# German open endings (avoid false positives on separable verb completions like "Mach den Tab zu.")
_DE_OPEN = re.compile(
    r"(?i)(?:^|\b)(?:und|oder|aber|denn|weil|ob|wenn|falls|dass|daß|während|obwohl|bevor|nachdem|bis|sobald|sondern|"
    r"für|mit|von|vom|bei|beim|nach|seit|ohne|gegen|über|unter|zwischen|zum|zur|am|im|"
    r"der|die|das|den|dem|des|ein|eine|einen|einem|einer|mein|meine|meinen|dein|deine|namens|genannt|"
    r"äh+|ähm|hm|warte)\W*$"
)
_DE_SEPARABLE_END = re.compile(
    r"(?i)\b(?:mach|schalt|stell|halt|dreh|nimm|leg|zieh|häng|setz|gib|fang|hör|schau|sieh|ruf|lies)\b.*\b(?:an|aus|auf|zu|ein|ab|um|weg|weiter)\W*$"
)
_DE_OPEN_AN_ZU = re.compile(r"(?i)\b(?:an|zu|auf)\W*$")

# Spanish open endings (keep "si" = if, never "sí" = yes)
_ES_OPEN = re.compile(
    r"(?i)(?:^|\b)(?:y|e|o|u|pero|sino|porque|aunque|mientras|cuando|hasta|para|por|con|sin|de|del|desde|hacia|entre|sobre|"
    r"a|al|en|el|la|los|las|un|una|unos|unas|mi|tu|su|que|como|llamad[oa]|eh+|em+|pues|espera|si)\W*$"
)

# French open endings
_FR_OPEN = re.compile(
    r"(?i)(?:(?:^|\b)(?:et|ou|mais|donc|car|parce que|puisque|si|quand|lorsque|pendant|jusqu['’]à|pour|avec|sans|de|du|des|"
    r"à|au|aux|en|dans|sur|sous|vers|chez|entre|le|la|les|un|une|mon|ma|mes|ton|ta|son|sa|qui|que|dont|"
    r"euh+|ben|attends|attendez)\W*|(?:^|\b)(?:d|l|j|n|qu)['’]\s*)$"
)

# Chinese open endings (packed script, trailing check)
_ZH_OPEN = re.compile(
    r"(?:把|给|給|和|跟|与|與|或者|还有|還有|以及|并且|並且|并|並|然后|然後|接着|接著|而且|但是|可是|不过|不過|"
    r"因为|因為|所以|如果|要是|那个|那個|这个|這個|的|叫做|名叫|关于|關于|对于|對于|呃|额|額|等一下|等等)$"
)

# Japanese open endings (packed script, trailing check; never blocks "-te" imperatives like 開いて)
_JA_OPEN = re.compile(
    r"(?:を|が|に|へ|の|と|で|から|まで|より|とか|でも|けど|けれど|だから|なので|それと|それから|そして|"
    r"また|または|あるいは|もし|この|その|あの|どの|えっと|えーと|ええと|あのー|あのう|うーん|ちょっと待って|待って|という|っていう)$"
)
_JA_COMPLETE_SUFFIX = re.compile(r"(?:開いて|送って|閉じて|消して|して|ください|ました|ですよ|ですね|ますか|ですか|ません)$")

# Korean open endings (space-delimited words; single-syllable particles require leading boundary)
_KO_OPEN = re.compile(
    r"(?:^|\s)(?:그리고|또|또는|아니면|그래서|그런데|근데|하지만|그러면|만약|왜냐하면|그러니까|"
    r"잠깐|잠깐만|어|음|그|이|저|나의|내|제|열고|하고|가서|들어가서|해서|그다음에|그 다음에|한테|에서|으로|때문에|라는|이름이)$"
)


def is_open_ending(text: str, *, language: str | None = None) -> bool:
    """Return True if transcript clearly ends on an incomplete clause, pause, or hesitation."""
    raw = (text or "").strip()
    if not raw:
        return False
    if _TRAILING_CONT_PUNCT.search(raw) or words.OPENED.search(raw):
        return True

    stripped = _STRIP_FINAL_PUNCT.sub("", raw).strip()
    if not stripped:
        return False

    lang = language or tongue.code
    if _DE_SEPARABLE_END.search(stripped):
        return False

    if lang == "en":
        is_question = "?" in raw or "？" in raw or raw.lstrip().startswith("¿")
        en_complete = bool(
            words.STRANDED.match(raw)
            or words.ALL_SAID.search(raw)
            or words.BY_QUESTION.fullmatch(" ".join(words.clean(raw)))
            or (is_question and _EN_COMPLETE_Q_END.match(raw))
        )
        if _EN_HESITATION.search(stripped) or _EN_OPEN_CONJ.search(stripped) or _EN_OPEN_DET.search(stripped):
            return True
        if not en_complete and _EN_OPEN_PREP.search(stripped):
            return True
        if tongue.code == "en" and (words.trails(raw) or words.unfinished(raw)):
            return True
        if not words.STRANDED.match(raw) and not en_complete:
            if words.TRAILS.search(raw) or words.HALFWAY.search(raw) or words.ONSET.match(raw) or words.TOWARDS.search(raw):
                return True
    elif lang == tongue.code and tongue.has("more", raw) and not tongue.finished(raw):
        return True

    if _DE_OPEN.search(stripped) or _DE_OPEN_AN_ZU.search(stripped):
        return True
    if _ES_OPEN.search(stripped) or _FR_OPEN.search(stripped):
        return True
    if _ZH_OPEN.search(stripped):
        return True
    if _JA_OPEN.search(stripped) and not _JA_COMPLETE_SUFFIX.search(stripped):
        return True
    if _KO_OPEN.search(stripped):
        return True
    return False


def _call_heuristic(fn: Callable[..., float], text: str, sure: float | None = None) -> float:
    if sure is None:
        return float(fn(text))
    try:
        params = list(inspect.signature(fn).parameters.values())
    except (TypeError, ValueError):
        return float(fn(text))
    if len(params) >= 2 or any(p.name == "sure" or p.kind == inspect.Parameter.VAR_POSITIONAL for p in params):
        return float(fn(text, sure))
    return float(fn(text))


@dataclass(slots=True)
class ShadowRecord:
    """Single turn telemetry row captured in shadow or conservative shorten_only mode."""

    model_name: str
    prob: float | None
    heuristic_wait_ms: float
    predicted_wait_ms: float
    would_shorten_ms: float
    cut_off_risk: bool
    text_len: int
    text: str = ""
    language: str = "en"
    mode: str = "shadow"
    open_ending: bool = False
    applied: bool = False
    baseline_cutoff: bool | None = None
    candidate_cutoff: bool | None = None
    timestamp: float = 0.0

    def as_tuple(self) -> tuple[str, float | None, float, float, float, bool, int]:
        return (
            self.model_name,
            self.prob,
            self.heuristic_wait_ms,
            self.predicted_wait_ms,
            self.would_shorten_ms,
            self.cut_off_risk,
            self.text_len,
        )


@dataclass(slots=True)
class GateReport:
    """Promotion gate summary comparing baseline heuristic waits vs shadow candidate."""

    total_turns: int
    baseline_p50_ms: float
    candidate_p50_ms: float
    baseline_p95_ms: float
    candidate_p95_ms: float
    median_saved_ms: float
    baseline_cutoffs: int
    candidate_cutoffs: int
    promote_safe: bool


def evaluate_shadow(records: Iterable[ShadowRecord | dict[str, Any]]) -> GateReport:
    """Compute p50/p95 wait stats, cutoffs, and promotion safety gate from shadow records."""
    rows = list(records)
    if not rows:
        return GateReport(
            total_turns=0,
            baseline_p50_ms=0.0,
            candidate_p50_ms=0.0,
            baseline_p95_ms=0.0,
            candidate_p95_ms=0.0,
            median_saved_ms=0.0,
            baseline_cutoffs=0,
            candidate_cutoffs=0,
            promote_safe=False,
        )

    def field(row: ShadowRecord | dict[str, Any], name: str, default: Any = None) -> Any:
        return row.get(name, default) if isinstance(row, dict) else getattr(row, name, default)

    base_waits = np.array([float(field(r, "heuristic_wait_ms", 0.0)) for r in rows], dtype=np.float64)
    cand_waits = np.array([float(field(r, "predicted_wait_ms", 0.0)) for r in rows], dtype=np.float64)

    baseline_p50 = round(float(np.percentile(base_waits, 50)), 2)
    candidate_p50 = round(float(np.percentile(cand_waits, 50)), 2)
    baseline_p95 = round(float(np.percentile(base_waits, 95)), 2)
    candidate_p95 = round(float(np.percentile(cand_waits, 95)), 2)
    median_saved = round(baseline_p50 - candidate_p50, 2)

    baseline_cutoffs = 0
    candidate_cutoffs = 0
    for r in rows:
        b_cut = field(r, "baseline_cutoff", None)
        c_cut = field(r, "candidate_cutoff", None)
        risk = bool(field(r, "cut_off_risk", False))
        baseline_cutoffs += int(bool(b_cut) if b_cut is not None else False)
        candidate_cutoffs += int(bool(c_cut) if c_cut is not None else risk)

    promote_safe = bool(candidate_cutoffs <= baseline_cutoffs and median_saved >= 200.0)
    return GateReport(
        total_turns=len(rows),
        baseline_p50_ms=baseline_p50,
        candidate_p50_ms=candidate_p50,
        baseline_p95_ms=baseline_p95,
        candidate_p95_ms=candidate_p95,
        median_saved_ms=median_saved,
        baseline_cutoffs=baseline_cutoffs,
        candidate_cutoffs=candidate_cutoffs,
        promote_safe=promote_safe,
    )


class ShadowTurnEvaluator:
    """Callable matching ears.Ears.ending(audio_16k, text='') in shadow or shorten_only mode."""

    def __init__(
        self,
        backend: TurnBackend | None = None,
        *,
        mode: str = "shadow",
        threshold: float = DEFAULT_THRESHOLD,
        telemetry_path: str | Path | None = None,
        max_records: int = 2048,
        heuristic_fn: Callable[..., float] | None = None,
        cutoff_oracle: Callable[[str, float], bool] | None = None,
    ):
        if mode not in ("shadow", "shorten_only"):
            raise ValueError(f"Unsupported mode {mode!r}; expected 'shadow' or 'shorten_only'")
        if not 0.0 <= float(threshold) <= 1.0:
            raise ValueError(f"threshold must be in [0, 1], got {threshold!r}")
        self.backend: TurnBackend = backend or AcousticBaselineBackend()
        self.mode = mode
        self.threshold = float(threshold)
        self.telemetry_path = Path(telemetry_path) if telemetry_path is not None else None
        self.heuristic_fn = heuristic_fn or words.patience
        self.cutoff_oracle = cutoff_oracle
        self._records: collections.deque[ShadowRecord] = collections.deque(maxlen=max(1, int(max_records)))
        self._lock = threading.Lock()
        self._acoustic_check = AcousticBaselineBackend(name="cutoff-check")
        self.backend_errors = 0

    @property
    def records(self) -> list[ShadowRecord]:
        with self._lock:
            return list(self._records)

    def clear(self) -> None:
        with self._lock:
            self._records.clear()

    def report(self) -> GateReport:
        return evaluate_shadow(self.records)

    def _safe_predict(self, audio_16k: Any, text: str) -> float | None:
        try:
            prob = self.backend.predict(audio_16k, text)
        except Exception:
            self.backend_errors += 1
            return None
        if prob is None:
            return None
        try:
            val = float(prob)
        except (TypeError, ValueError):
            self.backend_errors += 1
            return None
        if math.isnan(val) or math.isinf(val):
            self.backend_errors += 1
            return None
        return max(0.0, min(1.0, val))

    def _estimate_cutoff_risk(self, audio_16k: Any, text: str, prob: float | None, open_end: bool, predicted_wait_ms: float, would_shorten_ms: float) -> bool:
        if self.cutoff_oracle is not None:
            return bool(self.cutoff_oracle(text, predicted_wait_ms))
        if prob is not None and prob >= self.threshold and open_end:
            return True
        if would_shorten_ms <= 0.0:
            return False
        feats = self._acoustic_check.analyze(audio_16k, text)
        return bool(feats["trailing_silence_ms"] < 120.0 or feats["terminal_energy_drop"] < 0.12)

    def __call__(self, audio_16k: Any, text: str = "") -> float | None:
        clean_text = (text or "").strip()
        prob = self._safe_predict(audio_16k, clean_text)
        heuristic_s = _call_heuristic(self.heuristic_fn, clean_text)
        heuristic_wait_ms = round(heuristic_s * 1000.0, 2)
        open_end = is_open_ending(clean_text)

        can_shorten = prob is not None and prob >= self.threshold and not open_end and bool(clean_text)
        if can_shorten:
            cand_s = min(heuristic_s, _call_heuristic(self.heuristic_fn, clean_text, prob))
            predicted_wait_ms = round(cand_s * 1000.0, 2)
        else:
            predicted_wait_ms = heuristic_wait_ms

        would_shorten_ms = round(max(0.0, heuristic_wait_ms - predicted_wait_ms), 2)
        cut_off_risk = self._estimate_cutoff_risk(audio_16k, clean_text, prob, open_end, predicted_wait_ms, would_shorten_ms)
        applied = bool(self.mode == "shorten_only" and can_shorten)

        rec = ShadowRecord(
            model_name=getattr(self.backend, "name", type(self.backend).__name__),
            prob=None if prob is None else round(prob, 4),
            heuristic_wait_ms=heuristic_wait_ms,
            predicted_wait_ms=predicted_wait_ms,
            would_shorten_ms=would_shorten_ms,
            cut_off_risk=cut_off_risk,
            text_len=len(clean_text),
            text=clean_text,
            language=tongue.code,
            mode=self.mode,
            open_ending=open_end,
            applied=applied,
            timestamp=time.time(),
        )
        with self._lock:
            self._records.append(rec)
            if self.telemetry_path is not None:
                try:
                    self.telemetry_path.parent.mkdir(parents=True, exist_ok=True)
                    with self.telemetry_path.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(asdict(rec), ensure_ascii=False) + "\n")
                except OSError:
                    pass

        return float(prob) if applied else None


# ---- TP-78: Patience Latency Statistics & Explicit Hold Mode ----------------
@dataclass(slots=True)
class LatencySummary:
    count: int
    p50_ms: float
    p95_ms: float
    mean_ms: float
    max_ms: float


def summarize_latencies(latencies_ms: Iterable[float]) -> LatencySummary:
    """Compute p50/p95/mean/max latency in milliseconds from last word to dispatch."""
    vals = [float(x) for x in latencies_ms]
    if not vals:
        return LatencySummary(count=0, p50_ms=0.0, p95_ms=0.0, mean_ms=0.0, max_ms=0.0)
    arr = np.asarray(vals, dtype=np.float64)
    return LatencySummary(
        count=len(vals),
        p50_ms=round(float(np.percentile(arr, 50)), 2),
        p95_ms=round(float(np.percentile(arr, 95)), 2),
        mean_ms=round(float(np.mean(arr)), 2),
        max_ms=round(float(np.max(arr)), 2),
    )


_HOLD_LEAD = r"(?:(?:hey(?:\s+terp(?:pilot)?)?|ok(?:ay)?|alright|all right|please|just)[\s,;:\u2014-]*)*"
_HOLD_TRIGGER = re.compile(
    rf"(?i)^{_HOLD_LEAD}(?:"
    r"(?:wait|hold(?:\s+off)?|don['’]?t\s+(?:start|act|run|go|do\s+anything)|do\s+not\s+(?:start|act|run|go|do\s+anything))\s+until\s+i\s+say\s+go(?:\s+ahead)?|"
    r"wait\s+for\s+my\s+go(?:\s*-?\s*ahead)?)"
    r"(?:\s*,?\s*please)?(?:\s*[,.;:!\u2014-]+\s*|\s+|$)"
)
_HOLD_CANCEL = re.compile(
    r"(?i)^(?:(?:ok(?:ay)?|alright|all right|actually|wait|hey|no|please)[\s,]*)*"
    r"(?:cancel(?:\s+(?:that|it|this|holding))?|never\s*mind|stop(?:\s+(?:it|that|holding))?|abort(?:\s+(?:that|it))?|"
    r"forget\s+(?:it|that)|scratch\s+that|drop\s+it)"
    r"(?:[\s,]+(?:please|now))?[.!?]*$"
)
_HOLD_STANDALONE_RELEASE = re.compile(
    r"(?i)^(?:(?:ok(?:ay)?|alright|all right|ready|please|now)[\s,]*)*"
    r"(?:(?:okay|ok|alright|all right)\s+)?(?:go(?:\s+(?:ahead|now|for it))?|start\s+now|do\s+it\s+now|execute\s+now|run\s+it\s+now)"
    r"(?:[\s,]+please)?[.!?]*$"
)
# Terminal release cues only fire after punctuation, or as explicit multi-word cues
# not preceded by prepositions/modals/subjects like "let's go now" or "to start now".
_NO_RELEASE_BEFORE = r"(?<!\bto)(?<!\blet's)(?<!\blets)(?<!\bwe)(?<!\bi)(?<!\byou)(?<!\bthey)(?<!\bdon't)(?<!\bdont)(?<!\bnot)(?<!\bcan)(?<!\bcould)(?<!\bwill)(?<!\bwould)(?<!\bshould)(?<!\bwhen)(?<!\bif)(?<!\bthat)(?<!\bwhich)(?<!\bbefore)"
_HOLD_TERMINAL_RELEASE = re.compile(
    rf"(?i)(?:"
    rf"(?:[,.;:!\u2014–-]+)\s*(?:(?:okay|ok|alright|all right)[\s,]+)?(?:go(?:\s+(?:ahead|now))?|start\s+now|do\s+it\s+now)|"
    rf"(?:^|\s){_NO_RELEASE_BEFORE}\s+(?:(?:okay|ok|alright|all right)[\s,]+go(?:\s+ahead)?|go\s+now|start\s+now|do\s+it\s+now|go\s+ahead)"
    rf")(?:[\s,]+please)?[.!?]*$"
)


class HoldUntilGo:
    """TP-78 explicit hold controller accumulating multi-pause dictation until released.

    Recognizes hold triggers ("wait until I say go", "hold until I say go",
    "don't start until I say go", "wait for my go"), buffers all chunks across
    arbitrary pauses (`on_chunk(text)` returns `None`), ignores mid-dictation
    uses of "go" such as "go to google.com" or "let's go to the store", aborts
    cleanly on "cancel"/"never mind"/"stop", and dispatches the joined command
    on explicit release cues ("go", "okay go", "alright go", "go ahead",
    "start now", "do it now").
    """

    def __init__(self, *, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self.active = False
        self._chunks: list[str] = []
        self._started_at: float | None = None
        self.last_status = "idle"

    @property
    def holding(self) -> bool:
        return self.active

    @property
    def chunks(self) -> tuple[str, ...]:
        return tuple(self._chunks)

    @property
    def pause_count(self) -> int:
        return len(self._chunks)

    @property
    def buffered_text(self) -> str:
        return " ".join(self._chunks)

    @property
    def held_duration_ms(self) -> float:
        if not self.active or self._started_at is None:
            return 0.0
        return round(max(0.0, (self._clock() - self._started_at) * 1000.0), 2)

    def reset(self) -> None:
        self.active = False
        self._chunks.clear()
        self._started_at = None
        self.last_status = "idle"

    def _finish_release(self) -> str | None:
        joined = " ".join(c for c in self._chunks if c).strip()
        self.active = False
        self._chunks.clear()
        self._started_at = None
        if not joined:
            self.last_status = "idle"
            return None
        self.last_status = "released"
        return joined

    def _consume_held_chunk(self, clean: str) -> str | None:
        if _HOLD_CANCEL.fullmatch(clean):
            self.active = False
            self._chunks.clear()
            self._started_at = None
            self.last_status = "cancelled"
            return None

        if _HOLD_STANDALONE_RELEASE.fullmatch(clean):
            return self._finish_release()

        if m := _HOLD_TERMINAL_RELEASE.search(clean):
            prefix = clean[: m.start()].rstrip(" ,;:—–-")
            if prefix:
                self._chunks.append(prefix)
            return self._finish_release()

        # Ignore repeated hold triggers inside an active hold session.
        if trig := _HOLD_TRIGGER.match(clean):
            remainder = clean[trig.end() :].strip()
            if not remainder:
                return None
            clean = remainder

        self._chunks.append(clean)
        self.last_status = "holding"
        return None

    def on_chunk(self, text: str | None) -> str | None:
        clean = " ".join((text or "").split()).strip()
        if not clean:
            return None

        if not self.active:
            trig = _HOLD_TRIGGER.match(clean)
            if not trig:
                return clean
            self.active = True
            self._chunks.clear()
            self._started_at = self._clock()
            self.last_status = "holding"
            remainder = clean[trig.end() :].strip()
            if not remainder:
                return None
            return self._consume_held_chunk(remainder)

        return self._consume_held_chunk(clean)
