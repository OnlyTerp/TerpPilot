"""Painted counters for plans (src/painted_counts.py) and the name check before Start (live_reflex.undefined_names)."""

from __future__ import annotations

import pathlib
import sys
from typing import Any

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex
import painted_counts as pc


class _Eye:
    """Stands in for the model: finds the counter line, reads what the test says is painted, as sure as told."""

    def __init__(self) -> None:
        self.shown, self.sure, self.reads = {"good": 0, "bad": 0}, 1.0, 0

    def locate(self, _img: Any, targets: dict[str, str], **_k: Any) -> dict[str, Any]:
        return {"_ok": True, **{n: {"present": True, "x0": 10, "y0": 12, "x1": 90, "y1": 28} for n in targets}}

    def ask(self, _state: Any, questions: dict[str, Any], *, images: Any, **_k: Any) -> dict[str, Any]:
        self.reads += 1
        assert images["strip"].shape[0] < 60, "the whole frame was sent instead of the counter line"
        return {"ok": True, "answers": {n: {"choice": f"n{self.shown[n]}", "confidence": self.sure} for n in questions}}


def _frame(mark: int) -> np.ndarray:
    img = np.zeros((300, 400, 3), dtype=np.uint8)
    img[15:25, 20 : 24 + mark] = 255
    return img


def test_every_change_is_reported_once_and_doubt_is_ignored() -> None:
    eye = _Eye()
    p = pc.PaintedCounts(eye, pc.clean_counters({"good": {"what": "tokens collected", "of": 15}, "bad": {"what": "bad touches", "of": 3}}), "task")
    p.step(_frame(1), 0.0)
    assert p.counts == {"good": 0, "bad": 0} and p.changes() == [], "the first reading is not a change"
    p.step(_frame(1), 0.2)
    assert eye.reads == 1, "read an unchanged line again at once"
    eye.shown["bad"] = 1
    p.step(_frame(2), 0.3)
    got = p.changes()
    assert [(c["name"], c["from"], c["to"]) for c in got] == [("bad", 0, 1)] and p.changes() == []
    eye.shown["good"], eye.sure = 1, 0.5
    p.step(_frame(3), 0.5)
    assert p.counts["good"] == 0 and p.changes() == [], "believed an unsure reading"
    eye.sure = 1.0
    p.step(_frame(3), 1.8)
    assert p.counts["good"] == 1 and len(p.changes()) == 1, "an unsure reading was never repeated"
    eye.shown["good"] = 9
    p.step(_frame(4), 2.0)
    assert p.counts["good"] == 1 and p.changes() == [], "believed a big jump read once"
    eye.shown["good"] = 1
    p.step(_frame(4), 2.1)
    assert p.counts["good"] == 1 and p.changes() == [], "a single misreading left a trace"
    eye.shown["good"] = 9
    p.step(_frame(5), 2.3)
    p.step(_frame(5), 2.4)
    assert p.counts["good"] == 9 and len(p.changes()) == 1, "a real big jump must get through"
    print("PASS every_change_is_reported_once_and_doubt_is_ignored")


def test_odd_counter_requests_are_dropped() -> None:
    assert pc.clean_counters(None) == {} and pc.clean_counters({"a": 3}) == {}
    assert pc.clean_counters({"a": {"what": "x", "of": 900}, "b": {"what": "", "of": 3}, "c": {"what": "x", "of": True}, "d d": {"what": "x", "of": 3}}) == {}
    assert pc.clean_counters({"ok": {"what": "hits", "of": 12.0}}) == {"ok": ("hits", 12)}
    print("PASS odd_counter_requests_are_dropped")


def test_a_plan_that_would_crash_on_a_name_is_caught_before_start() -> None:
    bad = "def helper(img):\n    return api.cv.blobs(img)\n\ndef solve(api, cfg):\n    return helper(api.frame()[0]), undefinedThing\n"
    assert live_reflex.undefined_names(bad) == ["api", "undefinedThing"]
    good = (
        "import math\nK = {'L': 1}\nstate = None\n"
        "def near(p, q):\n    return math.hypot(p[0] - q[0], p[1] - q[1])\n"
        "def solve(api, cfg):\n    global state, later\n    later = 1\n    state = [id(x) for x in sorted(K, key=lambda k: near((0, 0), (k, 1)))]\n"
        "    def inner():\n        nonlocal_ok = cfg\n        return nonlocal_ok, api, state, later\n"
        "    try:\n        return inner(), np.zeros(3), {a: b for a, b in K.items()}\n    except Exception as exc:\n        return str(exc)\n"
    )
    assert live_reflex.undefined_names(good) == [], live_reflex.undefined_names(good)
    print("PASS a_plan_that_would_crash_on_a_name_is_caught_before_start")


if __name__ == "__main__":
    test_every_change_is_reported_once_and_doubt_is_ignored()
    test_odd_counter_requests_are_dropped()
    test_a_plan_that_would_crash_on_a_name_is_caught_before_start()
    print("ALL PAINTED COUNTS TESTS PASSED")
