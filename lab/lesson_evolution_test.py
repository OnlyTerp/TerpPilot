"""Unit & behavioral tests for Transfer-Gated General Lesson Evolution (`src/lesson_evolution.py`)."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import lesson_evolution as le
import live_reflex


def test_generality_and_privacy_sanitizer() -> None:
    ok, _ = le.validate_lesson_generality("Before submitting a new entry, verify no duplicate pending entry is already active.")
    assert ok
    # Rejects URLs, emails, pixel coords, RGB values, paths, benchmark names, or oversized text
    bad_cases = [
        "Open https://example.com/admin to confirm.",
        "Email admin@example.com when stuck.",
        "Click at (416, 56) to start.",
        "Look for #ff3b30 color pixels.",
        "Inspect C:\\Users\\me\\secret.txt first.",
        "In task_foo_bar_99 always click the third row.",
        "short",
        "x " * 120,
    ]
    for bc in bad_cases:
        ok_b, reason = le.validate_lesson_generality(bc)
        assert not ok_b, f"Sanitizer should reject {bc!r}, got ok ({reason})"


def test_transfer_only_promotion_and_pruning_gate() -> None:
    with tempfile.TemporaryDirectory() as td:
        store = le.LessonStore(Path(td) / "lessons.jsonl")
        l1 = store.add_candidate(
            "Verify that an action changed the expected on-screen state before moving to the next step.",
            domain="web",
            origin_task_id="task_A",
        )
        assert l1 is not None and l1.status == "candidate"

        # Negative control: evaluating on the origin task MUST be rejected!
        rejected = False
        try:
            store.record_transfer_eval(l1.id, eval_task_ids=["task_A", "task_B"], baseline_wins=1, transfer_wins=2, trials=2)
        except ValueError:
            rejected = True
        assert rejected, "Transfer gate must forbid evaluating on origin_task_id"

        # Genuine positive transfer on OTHER tasks -> promoted!
        l1_after = store.record_transfer_eval(l1.id, eval_task_ids=["task_B", "task_C", "task_D"], baseline_wins=1, transfer_wins=3, trials=3)
        assert l1_after.status == "promoted" and l1_after.delta_transfer > 0.5

        # Zero-lift lesson on OTHER tasks -> pruned!
        l2 = store.add_candidate(
            "Wait five seconds after every single click just in case something loads slowly.",
            domain="web",
            origin_task_id="task_B",
        )
        assert l2 is not None
        l2_after = store.record_transfer_eval(l2.id, eval_task_ids=["task_C", "task_D"], baseline_wins=2, transfer_wins=2, trials=2)
        assert l2_after.status == "pruned"

        # Reload from disk and verify only promoted lessons render into the prompt block
        store2 = le.LessonStore(Path(td) / "lessons.jsonl")
        block = store2.render_prompt_block(domain="web", max_lessons=4)
        assert "changed the expected on-screen state" in block
        assert "Wait five seconds" not in block


def test_propose_lesson_from_failure_sanitizes_output() -> None:
    good_text, dom = le.propose_lesson_from_failure(
        "Action clicked behind an open modal dialog and had no effect.",
        ask_fn=lambda _p: json.dumps({"lesson": "Dismiss blocking dialogs and verify they closed before clicking controls behind them.", "domain": "web"}),
        extract_json_fn=live_reflex._extract_json_object,
    )
    assert dom == "web" and "blocking dialogs" in good_text

    # Model leaks a private email -> sanitizer blocks it cleanly
    bad_text, _ = le.propose_lesson_from_failure(
        "Email form failed.",
        ask_fn=lambda _p: json.dumps({"lesson": "Always fill user@private.org into email fields.", "domain": "web"}),
        extract_json_fn=live_reflex._extract_json_object,
    )
    assert bad_text == ""


if __name__ == "__main__":
    test_generality_and_privacy_sanitizer()
    print("[PASS] test_generality_and_privacy_sanitizer")
    test_transfer_only_promotion_and_pruning_gate()
    print("[PASS] test_transfer_only_promotion_and_pruning_gate")
    test_propose_lesson_from_failure_sanitizes_output()
    print("[PASS] test_propose_lesson_from_failure_sanitizes_output")
    print("ALL LESSON EVOLUTION TESTS PASSED")
