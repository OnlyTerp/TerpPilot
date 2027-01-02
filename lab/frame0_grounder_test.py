"""Fast unit & clean-room tests for src/canvas_hud_ocr.py + src/frame0_grounder.py."""

from __future__ import annotations

import pathlib
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import canvas_hud_ocr as cho
import frame0_grounder as fg
import live_reflex


def _load_font(sz: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, sz)
        except Exception:
            pass
    return ImageFont.load_default()


def test_clean_room_and_no_dev_paths() -> None:
    banned = (
        "cuewright", "labelcrest", "nightbell", "skyfold", "rushvale", "campfinch",
        "wrenfield", "hushgate", "tickmoor", "pingus", "quadrapassel", "nibbles",
        "frozen_bubble", "frozen-bubble", "aim_trainer", "click_grid", "neon_breakout",
        "realtime-bench", "realtimeagents",
    )
    for fname in ("canvas_hud_ocr.py", "frame0_grounder.py"):
        src = (ROOT / "src" / fname).read_text(encoding="utf-8")
        for b in banned:
            assert not re.search(b, src, re.I), f"banned string {b} in {fname}"
        assert r"T:\wt" not in src and "U:/scratch" not in src and r"U:\scratch" not in src, f"dev path in {fname}"
    print("PASS clean_room_and_no_dev_paths")


def test_hud_and_numbered_shapes_dark_and_light() -> None:
    ocr = cho.CanvasHudOcr()
    f_hud = _load_font(20)
    f_num = _load_font(16)
    for theme, bg, fg_c, box_c, txt_c in (
        ("dark", (14, 18, 28), (240, 245, 255), (46, 175, 95), (255, 255, 255)),
        ("light", (244, 246, 250), (20, 24, 34), (40, 110, 220), (255, 255, 255)),
    ):
        im = Image.new("RGB", (640, 420), bg)
        dr = ImageDraw.Draw(im)
        dr.text((16, 10), "SCORE: 145   LIVES: 3   TIME: 01:24", fill=fg_c, font=f_hud)
        # Draw numbered shapes
        want = [(1, 140, 180), (2, 290, 220), (3, 450, 160), (14, 520, 290)]
        for val, cx, cy in want:
            r = 22
            dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=box_c)
            s = str(val)
            bb = dr.textbbox((0, 0), s, font=f_num)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            dr.text((cx - tw // 2 - bb[0], cy - th // 2 - bb[1]), s, fill=txt_c, font=f_num)
        arr = np.asarray(im, dtype=np.uint8)
        hud = ocr.scan_hud(arr)
        fields = hud.get("fields") or {}
        assert fields["score"].value_num == 145.0, f"{theme} score mismatch: {fields}"
        assert fields["lives"].value_num == 3.0, f"{theme} lives mismatch: {fields}"
        assert fields["time"].value_num == 84.0, f"{theme} time mismatch: {fields}"
        shapes = ocr.detect_numbered_shapes(arr)
        got_vals = sorted(s.value for s in shapes)
        assert got_vals == [1, 2, 3, 14], f"{theme} numbered shapes mismatch: {got_vals}"
    print("PASS hud_and_numbered_shapes_dark_and_light")


def test_causal_hud_delta_rule_flip_detection() -> None:
    tracker = cho.HudDeltaTracker(flip_confirm_count=2, confirm_frames=2)

    def _hud(val: float) -> dict[str, dict[str, object]]:
        return {"score": {"kind": "number", "value_num": val, "value_str": str(int(val))}}

    t = 0.0
    score = 0.0
    tracker.update(t, _hud(score))
    # Phase 1: contact:c1 gives +10 score (good), contact:c2 gives -10 score (bad)
    for _ in range(3):
        t += 0.25
        score += 10.0
        tracker.update(t, _hud(score), events=["contact:c1"])
        tracker.update(t + 0.03, _hud(score))
        t += 0.25
        score -= 10.0
        tracker.update(t, _hud(score), events=["contact:c2"])
        tracker.update(t + 0.03, _hud(score))
    # Phase 2: silent mid-episode role swap! c1 now hurts (-10) and c2 helps (+10)
    flips = []
    for _ in range(2):
        t += 0.25
        score -= 10.0
        flips.extend(tracker.update(t, _hud(score), events=["contact:c1"]).get("rule_flips") or [])
        flips.extend(tracker.update(t + 0.03, _hud(score)).get("rule_flips") or [])
        t += 0.25
        score += 10.0
        flips.extend(tracker.update(t, _hud(score), events=["contact:c2"]).get("rule_flips") or [])
        flips.extend(tracker.update(t + 0.03, _hud(score)).get("rule_flips") or [])
    assert len(flips) >= 1, f"failed to detect silent mid-episode rule flip: {flips}"
    print(f"PASS causal_hud_delta_rule_flip_detection (flips={len(flips)})")


def test_frame0_grounder_offline_and_wiring() -> None:
    assert hasattr(live_reflex.ReflexAPI, "read_hud")
    assert hasattr(live_reflex.ReflexAPI, "read_numbered_shapes")
    assert hasattr(live_reflex.ReflexAPI, "ground_frame0")

    f_hud = _load_font(18)
    im0 = Image.new("RGB", (600, 400), (16, 20, 30))
    dr0 = ImageDraw.Draw(im0)
    dr0.text((14, 10), "SCORE: 10   HP: 5", fill=(245, 245, 250), font=f_hud)
    dr0.rectangle((285, 300, 315, 330), fill=(60, 170, 255))  # singleton player
    for hx in (120, 260, 420):
        dr0.ellipse((hx - 12, 120 - 12, hx + 12, 120 + 12), fill=(240, 70, 70))  # moving hazards
    arr0 = np.asarray(im0, dtype=np.uint8)

    im1 = Image.new("RGB", (600, 400), (16, 20, 30))
    dr1 = ImageDraw.Draw(im1)
    dr1.text((14, 10), "SCORE: 10   HP: 5", fill=(245, 245, 250), font=f_hud)
    dr1.rectangle((285, 300, 315, 330), fill=(60, 170, 255))
    for hx in (130, 270, 430):
        dr1.ellipse((hx - 12, 125 - 12, hx + 12, 125 + 12), fill=(240, 70, 70))
    arr1 = np.asarray(im1, dtype=np.uint8)

    g = fg.Frame0Grounder(jev=None)
    try:
        eg = g.ground(arr1, burst_frames=[(arr0, 0.0), (arr1, 0.05)], use_jev=False, ts=0.05)
        assert eg.hud_fields["score"].value_num == 10.0
        assert eg.hud_fields["hp"].value_num == 5.0
        roles = {e.role for e in eg.entities}
        assert "player" in roles and "hazards" in roles, f"unexpected roles: {roles}"
        assert eg.timing_ms["total_ms"] < 250.0
        print(f"PASS frame0_grounder_offline (total_ms={eg.timing_ms['total_ms']}, roles={sorted(roles)})")
    finally:
        g.close()


if __name__ == "__main__":
    test_clean_room_and_no_dev_paths()
    test_hud_and_numbered_shapes_dark_and_light()
    test_causal_hud_delta_rule_flip_detection()
    test_frame0_grounder_offline_and_wiring()
    print("ALL FRAME0 GROUNDER TESTS PASSED")
