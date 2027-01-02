"""Fast deterministic multi-language patience & shadow-mode benchmark runner (TP-70 + TP-78).

Usage:
    python lab/patience_bench.py [--json]
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import tongue  # noqa: E402
import turnend  # noqa: E402
import words  # noqa: E402

RATE = turnend.RATE


def _synth_complete(rng: np.random.Generator, speech_s: float = 0.9, silence_s: float = 0.36) -> np.ndarray:
    """Deterministic speech-like signal with prosodic taper, falling F0, and clean tail."""
    n = int(speech_s * RATE)
    t = np.arange(n, dtype=np.float32) / RATE
    f0 = 158.0 - 38.0 * (t / speech_s)
    phase = 2.0 * np.pi * np.cumsum(f0) / RATE
    wave = 0.24 * np.sin(phase) + 0.08 * np.sin(2.0 * phase)
    env = np.where(t < 0.65 * speech_s, 1.0, 1.0 - 0.78 * ((t - 0.65 * speech_s) / (0.35 * speech_s)))
    speech = (wave * env + rng.normal(0.0, 0.002, n)).astype(np.float32)
    tail = rng.normal(0.0, 0.0003, int(silence_s * RATE)).astype(np.float32)
    return np.concatenate((speech, tail))


def _synth_abrupt(rng: np.random.Generator, speech_s: float = 0.8, silence_s: float = 0.06) -> np.ndarray:
    """Deterministic mid-utterance cutoff with high terminal energy and flat/rising F0."""
    n = int(speech_s * RATE)
    t = np.arange(n, dtype=np.float32) / RATE
    f0 = 138.0 + 22.0 * (t / speech_s)
    phase = 2.0 * np.pi * np.cumsum(f0) / RATE
    wave = 0.24 * np.sin(phase) + 0.08 * np.sin(2.0 * phase)
    speech = (wave + rng.normal(0.0, 0.002, n)).astype(np.float32)
    tail = rng.normal(0.0, 0.0003, int(silence_s * RATE)).astype(np.float32)
    return np.concatenate((speech, tail))


def _synth_hesitation(rng: np.random.Generator, speech_s: float = 0.75, silence_s: float = 0.24) -> np.ndarray:
    """Deterministic held-vowel hesitation followed by a brief pause."""
    n = int(speech_s * RATE)
    t = np.arange(n, dtype=np.float32) / RATE
    f0 = 132.0 + 16.0 * (t / speech_s)
    phase = 2.0 * np.pi * np.cumsum(f0) / RATE
    wave = 0.20 * np.sin(phase) + 0.05 * np.sin(2.0 * phase)
    env = 0.82 + 0.18 * (t / speech_s)
    speech = (wave * env + rng.normal(0.0, 0.002, n)).astype(np.float32)
    tail = rng.normal(0.0, 0.0003, int(silence_s * RATE)).astype(np.float32)
    return np.concatenate((speech, tail))


CORPUS: tuple[tuple[str, str, str, bool, float], ...] = (
    # (language, category, text, actual_complete, pause_needed_ms)
    # English
    ("en", "complete", "The mats arrived.", True, 0.0),
    ("en", "complete", "Open Chrome.", True, 0.0),
    ("en", "complete", "The build finished cleanly.", True, 0.0),
    ("en", "multi_clause", "Open Excel, copy the first column, and save it.", True, 0.0),
    ("en", "mid_pause", "Send an email to", False, 900.0),
    ("en", "mid_pause", "Open Chrome and", False, 900.0),
    ("en", "hesitation", "Change it to uh", False, 900.0),
    ("en", "mid_pause", "The total looks wrong", False, 750.0),
    # German
    ("de", "complete", "Öffne den Rechner.", True, 0.0),
    ("de", "complete", "Die Unterlagen sind angekommen.", True, 0.0),
    ("de", "complete", "Ich möchte die Datei speichern.", True, 0.0),
    ("de", "multi_clause", "Öffne Excel und kopiere die erste Spalte.", True, 0.0),
    ("de", "mid_pause", "Schick eine E-Mail an", False, 900.0),
    ("de", "hesitation", "Ich möchte das äh", False, 900.0),
    # Spanish
    ("es", "complete", "Abre la calculadora.", True, 0.0),
    ("es", "complete", "Los documentos han llegado.", True, 0.0),
    ("es", "complete", "Quiero guardar el archivo.", True, 0.0),
    ("es", "multi_clause", "Abre Excel y copia la primera columna.", True, 0.0),
    ("es", "mid_pause", "Envía un correo a", False, 900.0),
    ("es", "hesitation", "Abre Chrome y", False, 900.0),
    # French
    ("fr", "complete", "Ouvre la calculatrice.", True, 0.0),
    ("fr", "complete", "Les fichiers sont prêts.", True, 0.0),
    ("fr", "complete", "Je voudrais enregistrer le fichier.", True, 0.0),
    ("fr", "multi_clause", "Ouvre Excel et copie la première colonne.", True, 0.0),
    ("fr", "mid_pause", "Envoie un mail à", False, 900.0),
    ("fr", "hesitation", "Je veux ouvrir le euh", False, 900.0),
    # Chinese
    ("zh", "complete", "打开计算器。", True, 0.0),
    ("zh", "complete", "文件已经准备好了。", True, 0.0),
    ("zh", "complete", "我想保存这个文件。", True, 0.0),
    ("zh", "mid_pause", "帮我发邮件给", False, 900.0),
    ("zh", "hesitation", "打开设置并", False, 900.0),
    # Japanese
    ("ja", "complete", "電卓を開いて。", True, 0.0),
    ("ja", "complete", "資料が届きました。", True, 0.0),
    ("ja", "complete", "このファイルを保存したいです。", True, 0.0),
    ("ja", "mid_pause", "メールを送信してそして", False, 900.0),
    ("ja", "hesitation", "設定を開いてえっと", False, 900.0),
)


def _build_audio_corpus() -> list[tuple[str, str, str, bool, float, np.ndarray]]:
    rng = np.random.default_rng(70)
    items = []
    for lang, category, text, complete, pause_needed_ms in CORPUS:
        if complete:
            audio = _synth_complete(rng)
        elif category == "hesitation":
            audio = _synth_hesitation(rng)
        else:
            audio = _synth_abrupt(rng)
        items.append((lang, category, text, complete, pause_needed_ms, audio))
    return items


def warm_languages() -> None:
    """Pre-compile language tables used in CORPUS once so timing reflects turn evaluation."""
    prev_lang = tongue.code
    try:
        for lang in ("en", "de", "es", "fr", "zh", "ja"):
            tongue.use(lang)
    finally:
        tongue.use(prev_lang)


def _eval_corpus(
    backend: Any,
    items: list[tuple[str, str, str, bool, float, np.ndarray]],
    *,
    guard_open_endings: bool = True,
) -> dict[str, Any]:
    evaluator = turnend.ShadowTurnEvaluator(backend, mode="shadow")
    prev_lang = tongue.code
    records: list[turnend.ShadowRecord] = []
    by_lang_base: dict[str, list[float]] = {}
    by_lang_cand: dict[str, list[float]] = {}

    try:
        for lang, _category, text, complete, pause_needed_ms, audio in items:
            tongue.use(lang)
            evaluator(audio, text)
            rec = evaluator.records[-1]

            if not guard_open_endings and rec.prob is not None and rec.prob >= evaluator.threshold:
                # Unguarded counterfactual (models Smart Turn v3.2 firing without open-ending guard)
                raw_cand_ms = round(min(rec.heuristic_wait_ms, words.patience(text, rec.prob) * 1000.0), 2)
                rec.predicted_wait_ms = raw_cand_ms
                rec.would_shorten_ms = round(max(0.0, rec.heuristic_wait_ms - raw_cand_ms), 2)

            rec.baseline_cutoff = (not complete) and (rec.heuristic_wait_ms < pause_needed_ms)
            rec.candidate_cutoff = (not complete) and (rec.predicted_wait_ms < pause_needed_ms)
            rec.cut_off_risk = bool(rec.candidate_cutoff)
            records.append(rec)

            by_lang_base.setdefault(lang, []).append(rec.heuristic_wait_ms)
            by_lang_cand.setdefault(lang, []).append(rec.predicted_wait_ms)
    finally:
        tongue.use(prev_lang)

    gate = turnend.evaluate_shadow(records)
    per_language = {}
    for lang in sorted(by_lang_base):
        b_stats = turnend.summarize_latencies(by_lang_base[lang])
        c_stats = turnend.summarize_latencies(by_lang_cand[lang])
        lang_recs = [r for r in records if r.language == lang]
        per_language[lang] = {
            "count": b_stats.count,
            "baseline_p50_ms": b_stats.p50_ms,
            "baseline_p95_ms": b_stats.p95_ms,
            "candidate_p50_ms": c_stats.p50_ms,
            "candidate_p95_ms": c_stats.p95_ms,
            "baseline_cutoffs": sum(int(bool(r.baseline_cutoff)) for r in lang_recs),
            "candidate_cutoffs": sum(int(bool(r.candidate_cutoff)) for r in lang_recs),
        }

    return {
        "model": getattr(backend, "name", type(backend).__name__),
        "total_turns": gate.total_turns,
        "baseline_p50_ms": gate.baseline_p50_ms,
        "baseline_p95_ms": gate.baseline_p95_ms,
        "candidate_p50_ms": gate.candidate_p50_ms,
        "candidate_p95_ms": gate.candidate_p95_ms,
        "median_saved_ms": gate.median_saved_ms,
        "baseline_cutoffs": gate.baseline_cutoffs,
        "candidate_cutoffs": gate.candidate_cutoffs,
        "promote_safe": gate.promote_safe,
        "by_language": per_language,
    }


def run_benchmark() -> dict[str, Any]:
    warm_languages()
    items = _build_audio_corpus()
    started = time.perf_counter()
    safe_report = _eval_corpus(turnend.AcousticBaselineBackend(), items, guard_open_endings=True)
    aggressive = turnend.ExternalModelAdapter("aggressive-mock-v3.2", lambda _a, _t="": 0.94)
    try:
        aggressive_report = _eval_corpus(aggressive, items, guard_open_endings=False)
    finally:
        aggressive.close()
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    return {
        "elapsed_ms": elapsed_ms,
        "candidate": safe_report,
        "aggressive_control": aggressive_report,
    }


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    result = run_benchmark()
    if "--json" in args:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    cand = result["candidate"]
    agg = result["aggressive_control"]
    print(f"Patience & Shadow Benchmark ({cand['total_turns']} turns, 6 languages) in {result['elapsed_ms']:.1f} ms")
    print(
        f"  [{cand['model']}] base p50={cand['baseline_p50_ms']:.0f}ms p95={cand['baseline_p95_ms']:.0f}ms"
        f" -> cand p50={cand['candidate_p50_ms']:.0f}ms p95={cand['candidate_p95_ms']:.0f}ms"
        f" | saved={cand['median_saved_ms']:.0f}ms | cutoffs {cand['candidate_cutoffs']}/{cand['baseline_cutoffs']}"
        f" | promote_safe={cand['promote_safe']}"
    )
    for lang, stats in cand["by_language"].items():
        print(
            f"    {lang}: n={stats['count']} base={stats['baseline_p50_ms']:.0f}/{stats['baseline_p95_ms']:.0f}ms"
            f" -> cand={stats['candidate_p50_ms']:.0f}/{stats['candidate_p95_ms']:.0f}ms"
            f" (cutoffs {stats['candidate_cutoffs']}/{stats['baseline_cutoffs']})"
        )
    print(
        f"  [{agg['model']}] cand p50={agg['candidate_p50_ms']:.0f}ms"
        f" | cutoffs {agg['candidate_cutoffs']}/{agg['baseline_cutoffs']}"
        f" | promote_safe={agg['promote_safe']}"
    )
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
