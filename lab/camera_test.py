"""What was shown while the model was thinking is still there for its code (src/camera.py)."""

from __future__ import annotations

import pathlib
import sys
import threading
import time
from typing import Any

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex as lr
from camera import Camera


class _Page:
    """Shows a light in one of four corners for a moment, then nothing any more."""

    def __init__(self) -> None:
        self.t0 = time.monotonic()
        self.taken = 0

    def sense_frame(self, **_kw: Any) -> tuple[np.ndarray, dict[str, Any]]:
        self.taken += 1
        img = np.full((120, 120, 3), 30, np.uint8)
        t = time.monotonic() - self.t0
        for k, (x, y) in enumerate(((20, 20), (90, 20), (20, 90))):
            if 0.3 * k + 0.2 <= t < 0.3 * k + 0.45:
                img[y : y + 12, x : x + 12] = (250, 200, 10 + k)
        return img, {}

    def sense_dom(self) -> dict[str, Any]:
        return {"text": "", "elements": []}

    def release_all_keys(self) -> None:
        pass


LIGHTS = """
def run(api):
    seen = []
    for p in api.past():
        ys, xs = np.nonzero(p['img'][:, :, 0] > 200)
        if len(xs):
            at = (int(xs.mean()) // 60, int(ys.mean()) // 60)
            if not seen or seen[-1] != at:
                seen.append(at)
    api.log(seen)
    live, _ = api.frame()
    return {'seen': seen, 'lit_now': bool((live[:, :, 0] > 200).any())}
"""


def test_code_sees_what_was_over_before_it_started() -> None:
    page = _Page()
    cam = Camera(lambda: page.sense_frame()[0])
    cam.model_looks()
    time.sleep(1.4)  # the model thinks; the lights go on and off
    r = lr.run_reflex_sandbox(LIGHTS, page, None, "none", camera=cam)  # type: ignore[arg-type]
    cam.stop()
    assert r["status"] == "returned" and r["return"] == "{'seen': [(0, 0), (1, 0), (0, 1)], 'lit_now': False}", r


def test_a_still_picture_is_kept_once_and_colours_survive() -> None:
    still = np.zeros((60, 80, 3), np.uint8)
    still[10:30, 10:30] = (200, 100, 50)
    cam = Camera(lambda: still, per_s=100)
    cam.model_looks()
    time.sleep(0.3)
    film = list(cam.past())
    cam.stop()
    assert len(film) == 1 and np.array_equal(film[0]["img"], still) and 0 < film[0]["ago"] < 0.5


def test_it_takes_no_pictures_while_code_hands_in_its_own() -> None:
    page = _Page()
    cam = Camera(lambda: page.sense_frame()[0])
    api = lr.ReflexAPI(page, None, "none", deadline=time.monotonic() + 9, stop_event=threading.Event(), judge_cache={}, camera=cam)  # type: ignore[arg-type]
    time.sleep(0.25)
    before = page.taken
    for _ in range(60):
        api.frame()
        time.sleep(0.01)
    assert page.taken - before <= 62, "the camera fought with the running code for the page"
    assert len(list(api.past(last_s=5))) >= 3
    cam.stop()
    assert list(lr.ReflexAPI(page, None, "none", deadline=time.monotonic() + 9, stop_event=threading.Event(), judge_cache={}).past()) == []  # type: ignore[arg-type]


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("PASS", name[5:])
    print("ALL CAMERA TESTS PASSED")
