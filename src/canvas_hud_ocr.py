"""Fast Local Canvas HUD & Numbered-Shape OCR + Causal HUD-Delta Rule Sensor (`canvas_hud_ocr.py`).

100% general, zero-API-cost, clean-room local perception engine for interactive HTML5/WebGL canvases:
- Multi-font vectorized glyph bank (Windows TTF + OpenCV Hershey + PIL default, built once & cached)
  with aspect-preserving + stretched soft-correlation, topological hole/centroid features, vertical
  multi-part glyph merging (`:`, `i`, `j`, `!`, `=`), and projection-valley splitting for touching
  characters (`12`, `45`, `100`).
- Local-contrast background estimation (median-filtered color distance) so light-on-dark, dark-on-light,
  and colored HUD text extract cleanly in a single pass with zero hardcoded palette assumptions.
- Unified filled + hollow numbered-shape detector: recovers digits (`0..999`) inside circles, squares,
  rounded boxes, diamonds, and polygons of arbitrary color on any background.
- `HudDeltaTracker`: automatically separates autonomous ticking timers from event-driven counters,
  builds a live causal `(event_or_contact -> hud_delta)` attribution table, guards against single-frame
  OCR flicker via persistence confirmation, and detects mid-episode hidden rule flips (sign reversals,
  two-class role swaps, and HUD mode/banner changes) in < 2 seconds.
"""

from __future__ import annotations

import collections
import math
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


# ---- Canonical Multi-Font Glyph Bank (Built Once, Cached in Memory) ------------------------------

TPL_H = 20
TPL_W = 16
STR_H = 16
STR_W = 12

DIGITS_CHARS = "0123456789"
UPPER_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
LOWER_CHARS = "abcdefghijklmnopqrstuvwxyz"
PUNCT_CHARS = ":/.,-+%!#"
ALL_CHARS = DIGITS_CHARS + UPPER_CHARS + LOWER_CHARS + PUNCT_CHARS


def _count_holes_and_cy(mask_u8: np.ndarray) -> tuple[int, float]:
    """Return `(n_holes, mean_hole_cy_norm)` for a binary glyph mask (0/255)."""
    pad = np.zeros((mask_u8.shape[0] + 2, mask_u8.shape[1] + 2), dtype=np.uint8)
    pad[1:-1, 1:-1] = (mask_u8 > 0).astype(np.uint8)
    inv = (pad == 0).astype(np.uint8)
    num, labels, stats, centroids = cv2.connectedComponentsWithStats(inv, connectivity=4)
    if num <= 2:
        return 0, -1.0
    bg_label = int(labels[0, 0])
    holes = 0
    cy_sum = 0.0
    h_f = float(max(1, mask_u8.shape[0]))
    for i in range(1, num):
        if i == bg_label:
            continue
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area >= 2:
            holes += 1
            cy_sum += (float(centroids[i, 1]) - 1.0) / h_f
    if holes == 0:
        return 0, -1.0
    return min(holes, 3), cy_sum / float(holes)


def _featurize_glyph(soft_crop: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, int, float]:
    """Convert tight soft-intensity glyph crop `[0..1]` into normalized aspect/stretched vectors + topology."""
    gh, gw = soft_crop.shape[:2]
    if gh <= 0 or gw <= 0:
        return (
            np.zeros(TPL_H * TPL_W, dtype=np.float32),
            np.zeros(STR_H * STR_W, dtype=np.float32),
            0.0,
            0,
            -1.0,
        )

    # 1. Aspect-preserving fit inside (TPL_H - 2, TPL_W - 2) centered on (TPL_H, TPL_W)
    inner_h = TPL_H - 2
    inner_w = TPL_W - 2
    scale = min(inner_h / float(gh), inner_w / float(gw))
    nh = max(1, min(inner_h, int(round(gh * scale))))
    nw = max(1, min(inner_w, int(round(gw * scale))))
    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
    resized = cv2.resize(soft_crop, (nw, nh), interpolation=interp)

    canvas = np.zeros((TPL_H, TPL_W), dtype=np.float32)
    y0 = (TPL_H - nh) // 2
    x0 = (TPL_W - nw) // 2
    canvas[y0 : y0 + nh, x0 : x0 + nw] = resized

    # Topology before blur
    bin_u8 = (canvas >= 0.42).astype(np.uint8) * 255
    n_holes, hole_cy = _count_holes_and_cy(bin_u8)

    # Soft Gaussian smoothing bridges 1px stroke width & font-serif shifts
    soft_asp = cv2.GaussianBlur(canvas, (3, 3), 0.65)
    v_asp = soft_asp.reshape(-1)
    v_asp = v_asp - float(v_asp.mean())
    n_asp = float(np.linalg.norm(v_asp))
    if n_asp > 1e-6:
        v_asp = v_asp / n_asp

    # 2. Stretched canonical fit (bridges condensed vs extended font variants)
    str_im = cv2.resize(soft_crop, (STR_W, STR_H), interpolation=cv2.INTER_AREA if (gh > STR_H or gw > STR_W) else cv2.INTER_LINEAR)
    soft_str = cv2.GaussianBlur(str_im, (3, 3), 0.6)
    v_str = soft_str.reshape(-1)
    v_str = v_str - float(v_str.mean())
    n_str = float(np.linalg.norm(v_str))
    if n_str > 1e-6:
        v_str = v_str / n_str

    log_asp = math.log((float(gw) + 0.5) / (float(gh) + 0.5))
    return v_asp.astype(np.float32), v_str.astype(np.float32), log_asp, n_holes, hole_cy


def _discover_system_fonts() -> list[tuple[str, int]]:
    """Locate diverse crisp system TTF fonts (sans-serif, bold, monospace) across OSes."""
    win_dir = Path(r"C:\Windows\Fonts")
    candidates: list[tuple[Path, int]] = []
    if win_dir.is_dir():
        font_specs = [
            ("arial.ttf", 22),
            ("arialbd.ttf", 22),
            ("segoeuib.ttf", 22),
            ("consolab.ttf", 22),
            ("cour.ttf", 22),
            ("courbd.ttf", 22),
            ("timesbd.ttf", 22),
            ("georgiab.ttf", 22),
        ]
        for fname, sz in font_specs:
            p = win_dir / fname
            if p.is_file():
                candidates.append((p, sz))
    else:
        unix_specs = [
            ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22),
            ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22),
            ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 22),
            ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 22),
            ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 22),
            ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 22),
            ("/System/Library/Fonts/Helvetica.ttc", 22),
        ]
        for fpath, sz in unix_specs:
            p = Path(fpath)
            if p.is_file():
                candidates.append((p, sz))
    return [(str(p), sz) for p, sz in candidates]


class _GlyphBank:
    """Precomputed vectorized multi-font template bank for sub-millisecond batch OCR."""

    def __init__(self) -> None:
        self.chars: list[str] = []
        self.mat_asp: np.ndarray = np.zeros((0, TPL_H * TPL_W), dtype=np.float32)
        self.mat_str: np.ndarray = np.zeros((0, STR_H * STR_W), dtype=np.float32)
        self.log_asp: np.ndarray = np.zeros(0, dtype=np.float32)
        self.holes: np.ndarray = np.zeros(0, dtype=np.int32)
        self.hole_cy: np.ndarray = np.zeros(0, dtype=np.float32)

        # Subset indices for fast domain-specific decoding
        self.idx_digits: np.ndarray = np.zeros(0, dtype=np.int32)
        self.idx_alnum_upper: np.ndarray = np.zeros(0, dtype=np.int32)
        self.idx_all: np.ndarray = np.zeros(0, dtype=np.int32)
        self._build()

    @staticmethod
    def _tight_crop(gray: np.ndarray) -> np.ndarray | None:
        ys, xs = np.nonzero(gray > 24)
        if ys.size < 3:
            return None
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        sub = gray[y0:y1, x0:x1].astype(np.float32)
        mx = float(sub.max())
        if mx <= 1e-3:
            return None
        return sub / mx

    def _add_template(
        self,
        ch: str,
        crop: np.ndarray,
        v_asps: list[np.ndarray],
        v_strs: list[np.ndarray],
        l_asps: list[float],
        h_cnts: list[int],
        h_cys: list[float],
    ) -> None:
        va, vs, la, nh, hcy = _featurize_glyph(crop)
        if float(np.linalg.norm(va)) < 1e-5:
            return
        self.chars.append(ch)
        v_asps.append(va)
        v_strs.append(vs)
        l_asps.append(la)
        h_cnts.append(nh)
        h_cys.append(hcy)

    def _build(self) -> None:
        v_asps: list[np.ndarray] = []
        v_strs: list[np.ndarray] = []
        l_asps: list[float] = []
        h_cnts: list[int] = []
        h_cys: list[float] = []

        # 1. System TTF fonts via PIL (matches HTML5 Canvas Chrome/Chromium rendering)
        ttf_fonts = _discover_system_fonts()
        for fpath, sz in ttf_fonts:
            try:
                font = ImageFont.truetype(fpath, sz)
            except Exception:
                continue
            for ch in ALL_CHARS:
                im = Image.new("L", (44, 44), 0)
                dr = ImageDraw.Draw(im)
                dr.text((8, 6), ch, fill=255, font=font)
                crop = self._tight_crop(np.asarray(im, dtype=np.uint8))
                if crop is not None:
                    self._add_template(ch, crop, v_asps, v_strs, l_asps, h_cnts, h_cys)

        # 2. PIL default bitmap font
        try:
            def_font = ImageFont.load_default()
            for ch in DIGITS_CHARS + UPPER_CHARS + PUNCT_CHARS:
                im = Image.new("L", (32, 32), 0)
                dr = ImageDraw.Draw(im)
                dr.text((4, 4), ch, fill=255, font=def_font)
                crop = self._tight_crop(np.asarray(im, dtype=np.uint8))
                if crop is not None:
                    self._add_template(ch, crop, v_asps, v_strs, l_asps, h_cnts, h_cys)
        except Exception:
            pass

        # 3. OpenCV Hershey vector fonts (always available; matches cv2.putText synthetic canvases)
        cv_specs = [
            (cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2),
            (cv2.FONT_HERSHEY_DUPLEX, 0.8, 2),
        ]
        for face, fscale, thick in cv_specs:
            for ch in ALL_CHARS:
                img = np.zeros((44, 44), dtype=np.uint8)
                cv2.putText(img, ch, (6, 34), face, fscale, 255, thick, cv2.LINE_AA)
                crop = self._tight_crop(img)
                if crop is not None:
                    self._add_template(ch, crop, v_asps, v_strs, l_asps, h_cnts, h_cys)

        self.mat_asp = np.asarray(v_asps, dtype=np.float32)
        self.mat_str = np.asarray(v_strs, dtype=np.float32)
        self.log_asp = np.asarray(l_asps, dtype=np.float32)
        self.holes = np.asarray(h_cnts, dtype=np.int32)
        self.hole_cy = np.asarray(h_cys, dtype=np.float32)

        self.idx_all = np.arange(len(self.chars), dtype=np.int32)
        self.idx_digits = np.array([i for i, c in enumerate(self.chars) if c in DIGITS_CHARS], dtype=np.int32)
        self.idx_alnum_upper = np.array(
            [i for i, c in enumerate(self.chars) if (c in DIGITS_CHARS or c in UPPER_CHARS or c in PUNCT_CHARS)],
            dtype=np.int32,
        )

    def match_batch(
        self,
        crops: list[np.ndarray],
        *,
        mode: str = "all",
    ) -> list[tuple[str, float, list[tuple[str, float]]]]:
        """Match a batch of tight soft crops `[0..1]` in <0.3 ms using BLAS matrix multiplication.

        Returns list of `(best_char, best_score, top3_list)` per crop.
        """
        if not crops or len(self.chars) == 0:
            return []
        if mode == "digits":
            sub_idx = self.idx_digits
        elif mode == "upper":
            sub_idx = self.idx_alnum_upper
        else:
            sub_idx = self.idx_all

        n = len(crops)
        q_asp = np.empty((n, TPL_H * TPL_W), dtype=np.float32)
        q_str = np.empty((n, STR_H * STR_W), dtype=np.float32)
        q_la = np.empty(n, dtype=np.float32)
        q_holes = np.empty(n, dtype=np.int32)
        q_hcy = np.empty(n, dtype=np.float32)

        for i, cr in enumerate(crops):
            va, vs, la, nh, hcy = _featurize_glyph(cr)
            q_asp[i] = va
            q_str[i] = vs
            q_la[i] = la
            q_holes[i] = nh
            q_hcy[i] = hcy

        M_asp = self.mat_asp[sub_idx]
        M_str = self.mat_str[sub_idx]
        M_la = self.log_asp[sub_idx]
        M_holes = self.holes[sub_idx]
        M_hcy = self.hole_cy[sub_idx]

        # Vectorized cosine similarity + aspect consistency + topological hole bonus
        sim_asp = q_asp @ M_asp.T
        sim_str = q_str @ M_str.T
        asp_pen = np.abs(q_la[:, None] - M_la[None, :])
        scores = 0.72 * sim_asp + 0.28 * sim_str - 0.16 * asp_pen

        # Topological hole agreement (cleanly separates 0/6/8/9/5/3/B/O/D)
        hole_diff = np.abs(q_holes[:, None] - M_holes[None, :])
        scores -= 0.055 * np.minimum(hole_diff, 2).astype(np.float32)
        both_one = (q_holes[:, None] == 1) & (M_holes[None, :] == 1)
        scores -= np.where(both_one, 0.14 * np.abs(q_hcy[:, None] - M_hcy[None, :]), 0.0).astype(np.float32)

        results: list[tuple[str, float, list[tuple[str, float]]]] = []
        for i in range(n):
            row = scores[i]
            # Collapse per-character max across font variants
            best_per_char: dict[str, float] = {}
            top_k = np.argpartition(-row, min(32, len(row) - 1))[: min(32, len(row))]
            for j in top_k:
                ch = self.chars[int(sub_idx[int(j)])]
                sc = float(row[int(j)])
                prev = best_per_char.get(ch)
                if prev is None or sc > prev:
                    best_per_char[ch] = sc
            ranked = sorted(best_per_char.items(), key=lambda kv: kv[1], reverse=True)
            if not ranked:
                results.append(("?", 0.0, []))
            else:
                # Include top 4 + highest-scoring uppercase/digit candidate so context disambiguation never misses it
                top_list = [(c, round(s, 4)) for c, s in ranked[:4]]
                seen_c = {c for c, _ in top_list}
                for c, s in ranked[4:]:
                    if (c.isupper() or c.isdigit()) and c not in seen_c:
                        top_list.append((c, round(s, 4)))
                        break
                results.append((ranked[0][0], round(ranked[0][1], 4), top_list))
        return results


_GLOBAL_GLYPH_BANK: _GlyphBank | None = None


def get_glyph_bank() -> _GlyphBank:
    global _GLOBAL_GLYPH_BANK
    if _GLOBAL_GLYPH_BANK is None:
        _GLOBAL_GLYPH_BANK = _GlyphBank()
    return _GLOBAL_GLYPH_BANK


# ---- Data Structures for OCR Results & HUD Fields ------------------------------------------------

@dataclass
class HudField:
    key: str
    raw_text: str
    kind: str  # "number" | "timer" | "ratio" | "text"
    value_num: float | None = None
    max_num: float | None = None
    value_str: str = ""
    bbox: tuple[int, int, int, int] = (0, 0, 0, 0)
    conf: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "raw_text": self.raw_text,
            "kind": self.kind,
            "value_num": self.value_num,
            "max_num": self.max_num,
            "value_str": self.value_str,
            "bbox": list(self.bbox),
            "conf": round(self.conf, 3),
        }


@dataclass
class NumberedShape:
    value: int
    text: str
    cx: float
    cy: float
    bbox: tuple[int, int, int, int]
    w: int
    h: int
    area: int
    rgb: tuple[int, int, int]
    conf: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "text": self.text,
            "cx": round(self.cx, 1),
            "cy": round(self.cy, 1),
            "bbox": list(self.bbox),
            "w": self.w,
            "h": self.h,
            "area": self.area,
            "rgb": list(self.rgb),
            "conf": round(self.conf, 3),
        }


# ---- Fast Local Canvas HUD & Numbered-Shape OCR Engine -------------------------------------------

_DIGIT_FROM_ALPHA = {"O": "0", "o": "0", "D": "0", "Q": "0", "I": "1", "l": "1", "i": "1", "Z": "2", "z": "2", "S": "5", "s": "5", "B": "8", "g": "9", "q": "9"}
_ALPHA_FROM_DIGIT = {"0": "O", "1": "I", "2": "Z", "5": "S", "6": "G", "8": "B"}


def _bg_fg_mask(img_rgb: np.ndarray, bg_rgb: tuple[int, int, int], tol: int) -> np.ndarray:
    """Fast AVX2 single-pass L-inf foreground mask (`255` where any channel differs from bg by > tol)."""
    r, g, b = int(bg_rgb[0]), int(bg_rgb[1]), int(bg_rgb[2])
    t = int(tol)
    lo = (max(0, r - t), max(0, g - t), max(0, b - t))
    hi = (min(255, r + t), min(255, g + t), min(255, b + t))
    return cv2.bitwise_not(cv2.inRange(img_rgb, lo, hi))


def _local_contrast_map(roi_rgb: np.ndarray, *, morph_k: int = 7) -> np.ndarray:
    """Flatness-gated morphological top-hat/black-hat contrast map (<1.2 ms, zero gap bleed).

    Mathematical polarity selector: morphological opening erases bright strokes (leaving a locally
    flat background on dark regions), while closing erases dark strokes (leaving a locally flat
    background on bright regions). Selecting whichever of `opened` vs `closed` has lower local
    spatial roughness (computed at 2x downsample for 4x speed) recovers crisp strokes on dark bars,
    light themes, gradients, colored text, and mixed-polarity HUD pills without bleeding across gaps.
    """
    h, w = roi_rgb.shape[:2]
    if h < 4 or w < 4:
        return np.zeros((h, w), dtype=np.uint8)

    k_sz = max(5, min(int(morph_k) | 1, max(5, min(h, w) // 2) | 1))
    kern = cv2.getStructuringElement(cv2.MORPH_RECT, (k_sz, k_sz))
    opened = cv2.morphologyEx(roi_rgb, cv2.MORPH_OPEN, kern)
    closed = cv2.morphologyEx(roi_rgb, cv2.MORPH_CLOSE, kern)

    # 2x-downsampled spatial roughness comparison (4x faster, identical polarity regions)
    if min(h, w) >= 24:
        op_s = opened[::2, ::2]
        cl_s = closed[::2, ::2]
        sh, sw = op_s.shape[:2]
        bk = max(5, min(9, (min(sh, sw) // 2) | 1))
        ro = cv2.boxFilter(cv2.absdiff(op_s, cv2.boxFilter(op_s, -1, (bk, bk))), -1, (bk, bk))
        rc = cv2.boxFilter(cv2.absdiff(cl_s, cv2.boxFilter(cl_s, -1, (bk, bk))), -1, (bk, bk))
        use_th = cv2.resize((ro <= rc).astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0
    else:
        bk = max(5, min(11, (min(h, w) // 2) | 1))
        ro = cv2.boxFilter(cv2.absdiff(opened, cv2.boxFilter(opened, -1, (bk, bk))), -1, (bk, bk))
        rc = cv2.boxFilter(cv2.absdiff(closed, cv2.boxFilter(closed, -1, (bk, bk))), -1, (bk, bk))
        use_th = ro <= rc

    th = cv2.subtract(roi_rgb, opened)
    bh = cv2.subtract(closed, roi_rgb)
    hat = np.where(use_th, th, bh)
    return hat.max(axis=2)


def _split_wide_crop(soft_crop: np.ndarray, n_parts: int) -> list[tuple[int, int, np.ndarray]]:
    """Split a wide touching glyph crop along vertical projection valleys into `n_parts` sub-crops."""
    h, w = soft_crop.shape[:2]
    if n_parts <= 1 or w < n_parts * 3:
        return [(0, w, soft_crop)]
    col_sum = soft_crop.sum(axis=0)
    cuts = [0]
    step = float(w) / float(n_parts)
    for k in range(1, n_parts):
        center = int(round(k * step))
        lo = max(cuts[-1] + 2, int(round(center - 0.34 * step)))
        hi = min(w - 2, int(round(center + 0.34 * step)))
        if hi <= lo:
            cuts.append(max(cuts[-1] + 1, min(w - 1, center)))
        else:
            rel = int(np.argmin(col_sum[lo : hi + 1]))
            cuts.append(lo + rel)
    cuts.append(w)

    out: list[tuple[int, int, np.ndarray]] = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a < 2:
            continue
        sub = soft_crop[:, a:b]
        ys, xs = np.nonzero(sub > 0.16)
        if ys.size < 2:
            continue
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        patch = sub[y0:y1, x0:x1]
        mx = float(patch.max())
        if mx > 1e-3:
            out.append((a + x0, a + x1, patch / mx))
    return out


class CanvasHudOcr:
    """Sub-15 ms zero-API-cost local Canvas HUD & Numbered-Shape OCR engine."""

    def __init__(self, *, preload_bank: bool = True) -> None:
        self._bank = get_glyph_bank() if preload_bank else None

    @property
    def bank(self) -> _GlyphBank:
        if self._bank is None:
            self._bank = get_glyph_bank()
        return self._bank

    def _decode_glyph_boxes(
        self,
        diff_u8: np.ndarray,
        boxes: list[tuple[int, int, int, int]],
        line_y0: int,
        line_h: float,
        *,
        mode: str = "all",
    ) -> list[dict[str, Any]]:
        """Decode sorted left-to-right glyph boxes on a single text line (handles punctuation & touching splits)."""
        bank = self.bank
        decoded: list[dict[str, Any]] = []
        pending_crops: list[np.ndarray] = []
        pending_meta: list[dict[str, Any]] = []

        # Estimate tall-glyph baseline y1 for accurate comma (descender) vs period (on-baseline) separation
        tall_y1s = [b[3] for b in boxes if (b[3] - b[1]) >= max(6.0, line_h * 0.55)]
        baseline_y1 = float(np.median(tall_y1s)) if tall_y1s else float(line_y0 + line_h)

        for (x0, y0, x1, y1) in boxes:
            gw = x1 - x0
            gh = y1 - y0
            if gw < 1 or gh < 2:
                continue
            sub = diff_u8[y0:y1, x0:x1].astype(np.float32)
            mx = float(sub.max())
            if mx < 28.0:
                continue
            soft = sub / mx
            # Trim weak outer fringes
            ys, xs = np.nonzero(soft >= 0.22)
            if ys.size < 2:
                continue
            ty0, ty1 = int(ys.min()), int(ys.max()) + 1
            tx0, tx1 = int(xs.min()), int(xs.max()) + 1
            soft = soft[ty0:ty1, tx0:tx1]
            ax0, ay0, ax1, ay1 = x0 + tx0, y0 + ty0, x0 + tx1, y0 + ty1
            cw = ax1 - ax0
            ch = ay1 - ay0
            aspect = float(cw) / float(max(1, ch))
            rel_h = float(ch) / float(max(1.0, line_h))
            rel_cy = ((ay0 + ay1) * 0.5 - float(line_y0)) / float(max(1.0, line_h))

            # Explicit punctuation rules using line-relative geometry (never confuse `,`, `.`, `-`, `:` with `0`/`1`)
            if mode != "digits":
                if rel_h < 0.36 and aspect >= 1.25 and 0.25 <= rel_cy <= 0.78:
                    decoded.append({"char": "-", "conf": 0.90, "bbox": (ax0, ay0, ax1, ay1), "top3": [("-", 0.90)]})
                    continue
                if rel_h <= 0.50 and aspect < 1.35 and rel_cy >= 0.58:
                    # Distinguish `,` (descends >=1px below tall-glyph baseline or >=2px taller than wide) from on-baseline `.`
                    is_comma = (y1 > baseline_y1 + 0.5) or (gh >= gw + 2)
                    if is_comma:
                        decoded.append({"char": ",", "conf": 0.89, "bbox": (ax0, ay0, ax1, ay1), "top3": [(",", 0.89)]})
                    else:
                        decoded.append({"char": ".", "conf": 0.88, "bbox": (ax0, ay0, ax1, ay1), "top3": [(".", 0.88)]})
                    continue
                # Colon detector: narrow vertical pair of separated dots with blank middle gap
                if aspect < 0.58 and ch >= 6 and rel_h >= 0.34:
                    row_max = soft.max(axis=1)
                    mid_lo = max(1, int(ch * 0.30))
                    mid_hi = min(ch - 1, int(ch * 0.70))
                    if mid_hi > mid_lo and float(row_max[mid_lo:mid_hi].min()) < 0.12:
                        top_ok = float(row_max[:mid_lo].max()) > 0.55
                        bot_ok = float(row_max[mid_hi:].max()) > 0.55
                        if top_ok and bot_ok:
                            # Distinguish `:` (two roughly equal short blobs) from `i`/`!` (long stem + small dot)
                            top_rows = int(np.count_nonzero(row_max[:mid_hi] > 0.35))
                            bot_rows = int(np.count_nonzero(row_max[mid_lo:] > 0.35))
                            if top_rows <= max(5, int(ch * 0.48)) and bot_rows <= max(5, int(ch * 0.48)):
                                decoded.append({"char": ":", "conf": 0.91, "bbox": (ax0, ay0, ax1, ay1), "top3": [(":", 0.91)]})
                                continue

            # Check if wide component may be 2+ touching glyphs (e.g. serif `RE`/`ME`/`TI` or touching `12`/`45`)
            if aspect > 1.32 and cw >= max(10, int(ch * 1.2)):
                # Evaluate candidate split counts around serif/sans widths (0.95*ch and 0.65*ch) in ONE batch!
                n_lo = max(2, min(5, int(round(cw / max(4.0, ch * 0.96)))))
                n_hi = max(n_lo, min(6, int(round(cw / max(4.0, ch * 0.66)))))
                cand_ns = [n_lo] if n_lo == n_hi else [n_lo, n_hi]
                cand_splits: list[list[tuple[int, int, np.ndarray]]] = []
                batch_in: list[np.ndarray] = []
                offsets: list[tuple[int, int]] = []
                for nc in cand_ns:
                    ps = _split_wide_crop(soft, nc)
                    if len(ps) >= 2:
                        offsets.append((len(batch_in), len(ps)))
                        cand_splits.append(ps)
                        batch_in.extend(p[2] for p in ps)
                if batch_in:
                    all_m = bank.match_batch(batch_in, mode=mode)
                    best_idx = 0
                    best_sc = -1e9
                    for ci, (off, cnt) in enumerate(offsets):
                        sl = all_m[off : off + cnt]
                        # Slight preference for fewer cuts when scores tie (prevents slicing `M`/`R`/`E` in half)
                        alnum_bonus = 0.04 * (sum(1 for m in sl if m[0].isalnum()) / float(cnt))
                        sc = float(np.mean([m[1] for m in sl])) + alnum_bonus - 0.025 * (cnt - n_lo)
                        if sc > best_sc:
                            best_sc = sc
                            best_idx = ci
                    off_b, cnt_b = offsets[best_idx]
                    for (pa, pb, _), (ch_p, sc_p, t3_p) in zip(cand_splits[best_idx], all_m[off_b : off_b + cnt_b]):
                        decoded.append({"char": ch_p, "conf": sc_p, "bbox": (ax0 + pa, ay0, ax0 + pb, ay1), "top3": t3_p})
                    continue
            elif 0.96 < aspect <= 1.32 and cw >= 10:
                # Could be wide single glyph (`M`, `W`, `O`, `%`) OR two touching glyphs (`12`, `45`, `TI`)
                parts = _split_wide_crop(soft, 2)
                if len(parts) == 2:
                    res_all = bank.match_batch([soft, parts[0][2], parts[1][2]], mode=mode)
                    res_unsplit, res_p0, res_p1 = res_all[0], res_all[1], res_all[2]
                    mean_split = 0.5 * (res_p0[1] + res_p1[1])
                    # Never split a high-confidence wide single glyph (`M`, `W`, `O`, `%`) or split into punctuation
                    strong_single = res_unsplit[1] >= 0.78 and (res_unsplit[0].isalnum() or res_unsplit[0] == "%")
                    both_alnum = res_p0[0].isalnum() and res_p1[0].isalnum()
                    margin = 0.10 if res_unsplit[0] in ("M", "W", "O", "Q", "G", "D", "0", "%", "m", "w") else 0.025
                    if (not strong_single) and both_alnum and mean_split > res_unsplit[1] + margin and min(res_p0[1], res_p1[1]) >= 0.58:
                        for (pa, pb, _), (ch_p, sc_p, t3_p) in zip(parts, (res_p0, res_p1)):
                            decoded.append({"char": ch_p, "conf": sc_p, "bbox": (ax0 + pa, ay0, ax0 + pb, ay1), "top3": t3_p})
                        continue

            pending_crops.append(soft)
            pending_meta.append({"bbox": (ax0, ay0, ax1, ay1)})

        if pending_crops:
            matches = bank.match_batch(pending_crops, mode=mode)
            for meta, (ch, sc, top3) in zip(pending_meta, matches):
                decoded.append({"char": ch, "conf": sc, "bbox": meta["bbox"], "top3": top3})

        decoded.sort(key=lambda g: g["bbox"][0])
        return decoded

    @staticmethod
    def _group_components_into_lines(
        boxes: list[tuple[int, int, int, int]],
    ) -> list[list[tuple[int, int, int, int]]]:
        """Group glyph bounding boxes into horizontal reading lines and merge vertically stacked parts (`:`, `i`, `!`)."""
        if not boxes:
            return []
        # Sort by vertical center then x0
        items = sorted(boxes, key=lambda b: ((b[1] + b[3]) * 0.5, b[0]))
        lines: list[list[tuple[int, int, int, int]]] = []
        line_spans: list[list[float]] = []  # [y0, y1, med_h]

        for b in items:
            x0, y0, x1, y1 = b
            bh = float(y1 - y0)
            bcy = 0.5 * (y0 + y1)
            placed = False
            for idx, span in enumerate(line_spans):
                ly0, ly1, lh = span
                lcy = 0.5 * (ly0 + ly1)
                overlap = min(y1, ly1) - max(y0, ly0)
                if overlap > 0 or abs(bcy - lcy) <= max(5.0, 0.58 * max(lh, bh)):
                    lines[idx].append(b)
                    span[0] = min(ly0, float(y0))
                    span[1] = max(ly1, float(y1))
                    hs = sorted(it[3] - it[1] for it in lines[idx])
                    span[2] = float(hs[len(hs) // 2])
                    placed = True
                    break
            if not placed:
                lines.append([b])
                line_spans.append([float(y0), float(y1), bh])

        # Within each line: sort by x0 and merge vertically aligned parts (colon dots, i/j dots, `=`)
        merged_lines: list[list[tuple[int, int, int, int]]] = []
        for ln in lines:
            ln.sort(key=lambda b: b[0])
            tall_hs = [b[3] - b[1] for b in ln]
            line_h = float(max(tall_hs)) if tall_hs else 12.0
            merged: list[tuple[int, int, int, int]] = []
            for b in ln:
                if not merged:
                    merged.append(b)
                    continue
                px0, py0, px1, py1 = merged[-1]
                x0, y0, x1, y1 = b
                pcx = 0.5 * (px0 + px1)
                cx = 0.5 * (x0 + x1)
                x_ov = min(px1, x1) - max(px0, x0)
                comb_h = max(py1, y1) - min(py0, y0)
                comb_w = max(px1, x1) - min(px0, x0)
                # Merge if vertically stacked (disjoint or barely overlapping in Y) and aligned in X
                y_ov = min(py1, y1) - max(py0, y0)
                if (
                    (x_ov >= 0 or abs(cx - pcx) <= max(2.5, 0.25 * line_h))
                    and y_ov <= 2
                    and comb_h <= max(14.0, 1.38 * line_h)
                    and comb_w <= max(10.0, 0.85 * line_h)
                ):
                    merged[-1] = (min(px0, x0), min(py0, y0), max(px1, x1), max(py1, y1))
                else:
                    merged.append(b)
            # Second pass: merge 3-part `%` triples (upper-left `o` + tall `/` + lower-right `o`)
            if len(merged) >= 3:
                ly_min = min(b[1] for b in merged)
                ly_max = max(b[3] for b in merged)
                l_mid = 0.5 * (ly_min + ly_max)
                lh_eff = max(8.0, float(ly_max - ly_min))
                merged_pct: list[tuple[int, int, int, int]] = []
                mi = 0
                while mi < len(merged):
                    if mi + 2 < len(merged):
                        a, m_b, c = merged[mi], merged[mi + 1], merged[mi + 2]
                        ah, mh, ch_b = a[3] - a[1], m_b[3] - m_b[1], c[3] - c[1]
                        acy = 0.5 * (a[1] + a[3])
                        ccy = 0.5 * (c[1] + c[3])
                        comb_w = max(a[2], m_b[2], c[2]) - min(a[0], m_b[0], c[0])
                        gap1 = m_b[0] - a[2]
                        gap2 = c[0] - m_b[2]
                        if (
                            ah <= lh_eff * 0.68
                            and ch_b <= lh_eff * 0.68
                            and mh >= lh_eff * 0.72
                            and acy < l_mid
                            and ccy > l_mid
                            and gap1 <= 2
                            and gap2 <= 2
                            and comb_w <= lh_eff * 1.45
                        ):
                            merged_pct.append(
                                (min(a[0], m_b[0], c[0]), min(a[1], m_b[1], c[1]), max(a[2], m_b[2], c[2]), max(a[3], m_b[3], c[3]))
                            )
                            mi += 3
                            continue
                    merged_pct.append(merged[mi])
                    mi += 1
                merged = merged_pct
            merged_lines.append(merged)

        merged_lines.sort(key=lambda ln: min(b[1] for b in ln))
        return merged_lines

    @staticmethod
    def _assemble_line_tokens(glyphs: list[dict[str, Any]], line_h: float) -> tuple[str, list[dict[str, Any]], float]:
        """Group decoded glyphs into spaced tokens and apply context-aware digit/alpha disambiguation."""
        if not glyphs:
            return "", [], 0.0
        widths = [g["bbox"][2] - g["bbox"][0] for g in glyphs]
        med_w = float(np.median(widths)) if widths else max(5.0, line_h * 0.55)
        # Adaptive inter-word space gap: estimate intra-word kerning from lower-tail positive gaps
        # so thin monospace fonts (like regular Courier New with 4-5px intra-word gaps) never shatter digits!
        base_gap = max(3.5, min(line_h * 0.40, max(med_w * 0.52, line_h * 0.34)))
        pos_gaps = [
            glyphs[i + 1]["bbox"][0] - glyphs[i]["bbox"][2]
            for i in range(len(glyphs) - 1)
            if (glyphs[i + 1]["bbox"][0] - glyphs[i]["bbox"][2]) > 0
        ]
        if len(pos_gaps) >= 4:
            intra_est = min(float(np.percentile(pos_gaps, 35)), line_h * 0.46)
            space_gap = max(base_gap, intra_est * 1.55)
        else:
            space_gap = base_gap

        raw_tokens: list[list[dict[str, Any]]] = [[glyphs[0]]]
        for g in glyphs[1:]:
            prev = raw_tokens[-1][-1]
            gap = g["bbox"][0] - prev["bbox"][2]
            # Narrow punctuation (`.`, `,`, `:`, `/` in monospace fonts) sits centered in a wide cell
            eff_gap = space_gap * 1.48 if (g["char"] in ".,:/" or prev["char"] in ".,:/") else space_gap
            if gap > eff_gap:
                raw_tokens.append([g])
            else:
                raw_tokens[-1].append(g)

        tok_objs: list[dict[str, Any]] = []
        words: list[str] = []
        confs: list[float] = []

        def _disambiguate_segment(seg: list[dict[str, Any]]) -> str:
            raw_s = "".join(g["char"] for g in seg)
            core_s = raw_s.rstrip(":!.,")
            n_dig = sum(1 for c in core_s if c.isdigit())
            n_num_punct = sum(1 for c in core_s if c in ":/.,-+%")
            n_alpha = sum(1 for c in core_s if c.isalpha())
            n_upper = sum(1 for c in core_s if c.isupper())

            all_digit_like = bool(core_s) and all(c in "OolIiSBZDQ0123456789:/.,-+%" for c in core_s)
            is_numeric_tok = (
                (n_dig > 0 and (n_dig + n_num_punct) >= len(core_s) * 0.5)
                or (n_dig >= 1 and all_digit_like)
                or (n_dig == 0 and len(core_s) >= 2 and any(c in core_s for c in ":/%") and all_digit_like)
            )
            is_alpha_tok = (not is_numeric_tok) and len(core_s) >= 2 and n_alpha >= max(2, len(core_s) - 1)
            is_all_caps = is_alpha_tok and n_upper >= max(2, n_alpha - 1)

            fixed_chars: list[str] = []
            for g_i, g in enumerate(seg):
                ch = g["char"]
                if is_numeric_tok and ch in _DIGIT_FROM_ALPHA:
                    top_chars = {c: s for c, s in g.get("top3", [])}
                    mapped = _DIGIT_FROM_ALPHA[ch]
                    if mapped in top_chars and top_chars[mapped] >= g["conf"] - 0.16:
                        ch = mapped
                    elif ch in ("O", "o", "D", "Q", "I", "l", "S", "B"):
                        ch = mapped
                elif is_alpha_tok and ch in _ALPHA_FROM_DIGIT:
                    top_chars = {c: s for c, s in g.get("top3", [])}
                    mapped = _ALPHA_FROM_DIGIT[ch]
                    if mapped in top_chars and top_chars[mapped] >= g["conf"] - 0.14:
                        ch = mapped
                    elif ch in ("0", "1", "5", "8"):
                        ch = mapped
                elif is_alpha_tok and ch == "!" and 0 < g_i < (len(seg) - 1):
                    ch = "I"

                if is_all_caps and ch.islower():
                    if ch in ("l", "i"):
                        ch = "I"
                    else:
                        up_cand = next((c for c, s in g.get("top3", []) if c.isupper() and s >= g["conf"] - 0.16), None)
                        ch = up_cand if up_cand is not None else ch.upper()

                fixed_chars.append(ch)
                confs.append(float(g["conf"]))
            return "".join(fixed_chars)

        for tok in raw_tokens:
            # If a `KEY:VALUE` token has no space after `:` (e.g. `CREDITS:5oo`, `SCORE:274D`),
            # disambiguate the alpha key and numeric value segments independently!
            colon_idxs = [idx for idx, g in enumerate(tok) if g["char"] == ":"]
            if len(colon_idxs) == 1 and 1 <= colon_idxs[0] < len(tok) - 1:
                ci = colon_idxs[0]
                left_s = _disambiguate_segment(tok[:ci])
                confs.append(float(tok[ci]["conf"]))
                right_s = _disambiguate_segment(tok[ci + 1 :])
                # Only keep split result if left looks like an alphabetic key (not a timer `01:23`)
                if any(c.isalpha() for c in left_s):
                    word = f"{left_s}:{right_s}"
                else:
                    word = _disambiguate_segment(tok)
            else:
                word = _disambiguate_segment(tok)

            tx0 = min(g["bbox"][0] for g in tok)
            ty0 = min(g["bbox"][1] for g in tok)
            tx1 = max(g["bbox"][2] for g in tok)
            ty1 = max(g["bbox"][3] for g in tok)
            words.append(word)
            tok_objs.append({"text": word, "bbox": (tx0, ty0, tx1, ty1), "conf": round(float(np.mean([g["conf"] for g in tok])), 3)})

        mean_conf = float(np.mean(confs)) if confs else 0.0
        return " ".join(words), tok_objs, mean_conf

    def scan_roi_lines(
        self,
        frame_rgb: np.ndarray,
        roi_bbox: tuple[int, int, int, int],
        *,
        mode: str = "all",
        exclude_mask: np.ndarray | None = None,
    ) -> list[dict[str, Any]]:
        """Extract & OCR all crisp text lines inside `roi_bbox=(x0, y0, x1, y1)`."""
        H, W = frame_rgb.shape[:2]
        rx0 = max(0, int(roi_bbox[0]))
        ry0 = max(0, int(roi_bbox[1]))
        rx1 = min(W, int(roi_bbox[2]))
        ry1 = min(H, int(roi_bbox[3]))
        if rx1 - rx0 < 8 or ry1 - ry0 < 8:
            return []

        patch = frame_rgb[ry0:ry1, rx0:rx1]
        # 0.08 ms fast empty-strip reject before running morphological ops
        if patch.shape[1] >= 6 and int(cv2.absdiff(patch[::2, 2::2], patch[::2, :-2:2]).max()) < 42:
            return []
        diff = _local_contrast_map(patch, morph_k=7)
        if exclude_mask is not None:
            sub_ex = exclude_mask[ry0:ry1, rx0:rx1]
            diff = np.where(sub_ex, 0, diff).astype(np.uint8)

        max_d = int(diff.max())
        if max_d < 40:
            return []
        thr = max(56, int(round(max_d * 0.34))) if max_d >= 130 else (50 if max_d >= 100 else max(34, int(max_d * 0.42)))
        bw = (diff >= thr).astype(np.uint8)

        num, _labels, stats, _centroids = cv2.connectedComponentsWithStats(bw, connectivity=8)
        boxes: list[tuple[int, int, int, int]] = []
        roi_h = ry1 - ry0
        max_gh = min(58, max(24, int(roi_h * 0.85)))
        for i in range(1, num):
            x = int(stats[i, cv2.CC_STAT_LEFT])
            y = int(stats[i, cv2.CC_STAT_TOP])
            w = int(stats[i, cv2.CC_STAT_WIDTH])
            h = int(stats[i, cv2.CC_STAT_HEIGHT])
            area = int(stats[i, cv2.CC_STAT_AREA])
            if area < 3:
                continue
            # Filter out HUD border rules, giant panels, and 1px noise
            if h > max_gh or w > max(120, max_gh * 4):
                continue
            if h < 2 or w < 1:
                continue
            if w > 45 and h <= 3:
                continue
            if h > 42 and w <= 2:
                continue
            # Allow small dots/dashes only if compact
            if h < 6 and (w > 16 or area > 45):
                continue
            boxes.append((x, y, x + w, y + h))

        if not boxes:
            return []

        raw_lines = self._group_components_into_lines(boxes)
        out_lines: list[dict[str, Any]] = []
        for ln in raw_lines:
            # Drop lone tiny speckle lines (must have at least one glyph >= 7px tall)
            tallest = max(b[3] - b[1] for b in ln)
            if tallest < 7:
                continue
            ly0 = min(b[1] for b in ln)
            ly1 = max(b[3] for b in ln)
            lh = float(max(7, ly1 - ly0))
            glyphs = self._decode_glyph_boxes(diff, ln, ly0, lh, mode=mode)
            if not glyphs:
                continue
            # Drop low-confidence garbage clusters (e.g. non-text UI icons)
            mean_c = float(np.mean([g["conf"] for g in glyphs]))
            if mean_c < 0.42:
                continue
            text, toks, conf = self._assemble_line_tokens(glyphs, lh)
            if not text.strip():
                continue
            # Shift bboxes back to full-frame coordinates
            abs_toks = [
                {
                    "text": t["text"],
                    "bbox": (t["bbox"][0] + rx0, t["bbox"][1] + ry0, t["bbox"][2] + rx0, t["bbox"][3] + ry0),
                    "conf": t["conf"],
                }
                for t in toks
            ]
            gx0 = min(t["bbox"][0] for t in abs_toks)
            gy0 = min(t["bbox"][1] for t in abs_toks)
            gx1 = max(t["bbox"][2] for t in abs_toks)
            gy1 = max(t["bbox"][3] for t in abs_toks)
            out_lines.append(
                {
                    "text": text,
                    "tokens": abs_toks,
                    "bbox": (gx0, gy0, gx1, gy1),
                    "conf": round(conf, 3),
                }
            )
        return out_lines

    @staticmethod
    def parse_hud_fields(lines: list[dict[str, Any]]) -> dict[str, HudField]:
        """Parse OCR'd HUD text lines into structured numeric counters, timers, ratios, and mode strings."""
        fields: dict[str, HudField] = {}
        anon_idx = 0

        timer_re = re.compile(r"^(\d{1,2}):(\d{2})(?:\.(\d+))?$")
        sec_re = re.compile(r"^(\d+(?:\.\d+)?)s$", re.I)
        ratio_re = re.compile(r"^([+-]?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)$")
        comma_num_re = re.compile(r"^([+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?)%?$")
        num_re = re.compile(r"^[+#$-]?([+-]?\d+(?:,\d{3})*(?:\.\d+)?)%?$")
        signed_num_re = re.compile(r"^([+-]?\d+(?:\.\d+)?)%?$")

        def _norm_key(raw_k: str) -> str:
            s = re.sub(r"[^a-zA-Z0-9]+", "_", raw_k.strip()).strip("_").lower()
            return s or f"hud_{anon_idx}"

        def _parse_val_token(tok: str) -> tuple[str, float | None, float | None, str] | None:
            t = tok.strip()
            if not t:
                return None
            m = timer_re.match(t)
            if m:
                mins = int(m.group(1))
                secs = int(m.group(2))
                frac = float(f"0.{m.group(3)}") if m.group(3) else 0.0
                return ("timer", round(mins * 60.0 + secs + frac, 3), None, t)
            m = sec_re.match(t)
            if m:
                return ("timer", round(float(m.group(1)), 3), None, t)
            m = ratio_re.match(t)
            if m:
                return ("ratio", float(m.group(1)), float(m.group(2)), t)
            clean = t.lstrip("$#xX")
            m = comma_num_re.match(clean)
            if m:
                return ("number", float(m.group(1).replace(",", "")), None, t)
            m = signed_num_re.match(clean)
            if m:
                return ("number", float(m.group(1)), None, t)
            if num_re.match(t):
                num_m = re.search(r"[+-]?\d+(?:,\d{3})*(?:\.\d+)?", t)
                if num_m:
                    return ("number", float(num_m.group(0).replace(",", "")), None, t)
            return None

        def _union_bbox(b1: tuple[int, int, int, int], b2: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
            return (min(b1[0], b2[0]), min(b1[1], b2[1]), max(b1[2], b2[2]), max(b1[3], b2[3]))

        for ln in lines:
            toks = ln.get("tokens") or []
            if not toks:
                continue
            # Split tokens within the same HUD line when horizontal gap is large (distinct HUD widgets!)
            groups: list[list[dict[str, Any]]] = [[toks[0]]]
            line_h = max(8, ln["bbox"][3] - ln["bbox"][1])
            widget_gap = max(24.0, line_h * 1.65)
            for t in toks[1:]:
                prev_b = groups[-1][-1]["bbox"]
                if (t["bbox"][0] - prev_b[2]) > widget_gap:
                    groups.append([t])
                else:
                    groups[-1].append(t)

            for grp in groups:
                # Flatten tokens containing inline `KEY:VAL` (e.g. `SCORE:120`, `HP:3/5`, `MODE:INVERT`)
                # or tightly-kerned `LABEL01:23` timer pairs.
                flat: list[tuple[str, tuple[int, int, int, int], float]] = []
                glued_timer_re = re.compile(r"^([A-Za-z]{2,12})(\d{1,2}:\d{2}(?:\.\d+)?)$")
                for t in grp:
                    s = t["text"].strip()
                    gm = glued_timer_re.match(s)
                    if gm:
                        flat.append((gm.group(1), t["bbox"], t["conf"]))
                        flat.append((gm.group(2), t["bbox"], t["conf"]))
                        continue
                    if ":" in s and not timer_re.match(s) and len(s) > 2:
                        k_part, v_part = s.split(":", 1)
                        if k_part.strip() and v_part.strip():
                            flat.append((k_part.strip() + ":", t["bbox"], t["conf"]))
                            flat.append((v_part.strip(), t["bbox"], t["conf"]))
                            continue
                    flat.append((s, t["bbox"], t["conf"]))

                # Collapse standalone `:` onto preceding label, decimal triples `['45', '.', '2s']`,
                # comma-thousands `['1', ',', '250']`, and trailing `%` `['85', '%']`
                collapsed: list[tuple[str, tuple[int, int, int, int], float]] = []
                fi = 0
                while fi < len(flat):
                    item = flat[fi]
                    if item[0] == ":" and collapsed and not collapsed[-1][0].endswith(":"):
                        ps, pbx, pcf = collapsed[-1]
                        collapsed[-1] = (ps + ":", _union_bbox(pbx, item[1]), round(0.5 * (pcf + item[2]), 3))
                        fi += 1
                    elif item[0] == "%" and collapsed and re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", collapsed[-1][0]):
                        ps, pbx, pcf = collapsed[-1]
                        collapsed[-1] = (f"{ps}%", _union_bbox(pbx, item[1]), round(0.5 * (pcf + item[2]), 3))
                        fi += 1
                    elif (
                        item[0] in (".", ",")
                        and collapsed
                        and fi + 1 < len(flat)
                        and re.fullmatch(r"[+-]?\d+(?:,\d{3})*", collapsed[-1][0])
                        and re.fullmatch(r"\d+s?%?", flat[fi + 1][0], re.I)
                    ):
                        ps, pbx, pcf = collapsed[-1]
                        ns, nbx, ncf = flat[fi + 1]
                        collapsed[-1] = (f"{ps}{item[0]}{ns}", _union_bbox(pbx, nbx), round(0.5 * (pcf + ncf), 3))
                        fi += 2
                    else:
                        collapsed.append(item)
                        fi += 1
                flat = collapsed

                i = 0
                while i < len(flat):
                    s, bx, cf = flat[i]
                    # Case 1: Key ending with `:` or alphabetic label followed by a value token
                    if s.endswith(":") and len(s) > 1 and i + 1 < len(flat):
                        k_raw = s[:-1]
                        vs, vbx, vcf = flat[i + 1]
                        # Handle spaced ratio `3 / 5`
                        if i + 3 < len(flat) and flat[i + 2][0] == "/":
                            comb = f"{vs}/{flat[i + 3][0]}"
                            pv = _parse_val_token(comb)
                            if pv is not None:
                                key = _norm_key(k_raw)
                                fields[key] = HudField(
                                    key=key,
                                    raw_text=f"{k_raw}: {comb}",
                                    kind=pv[0],
                                    value_num=pv[1],
                                    max_num=pv[2],
                                    value_str=pv[3],
                                    bbox=_union_bbox(bx, flat[i + 3][1]),
                                    conf=round(0.5 * (cf + vcf), 3),
                                )
                                i += 4
                                continue
                        pv = _parse_val_token(vs)
                        key = _norm_key(k_raw)
                        if pv is not None:
                            fields[key] = HudField(
                                key=key,
                                raw_text=f"{k_raw}: {vs}",
                                kind=pv[0],
                                value_num=pv[1],
                                max_num=pv[2],
                                value_str=pv[3],
                                bbox=_union_bbox(bx, vbx),
                                conf=round(0.5 * (cf + vcf), 3),
                            )
                        else:
                            # Collect remaining non-key words in this widget as text value (e.g. `MODE: INVERT`)
                            val_parts = [vs]
                            end_bx = vbx
                            j = i + 2
                            while j < len(flat) and not flat[j][0].endswith(":") and _parse_val_token(flat[j][0]) is None:
                                val_parts.append(flat[j][0])
                                end_bx = _union_bbox(end_bx, flat[j][1])
                                j += 1
                            v_joined = " ".join(val_parts)
                            fields[key] = HudField(
                                key=key,
                                raw_text=f"{k_raw}: {v_joined}",
                                kind="text",
                                value_num=None,
                                max_num=None,
                                value_str=v_joined,
                                bbox=_union_bbox(bx, end_bx),
                                conf=round(0.5 * (cf + vcf), 3),
                            )
                            i = j
                            continue
                        i += 2
                        continue

                    # Case 2: Label word followed directly by a numeric/timer/ratio token (e.g. `SCORE 120`, `TIME 01:23`, `HP 3/5`)
                    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,14}", s) and i + 1 < len(flat):
                        vs, vbx, vcf = flat[i + 1]
                        if i + 3 < len(flat) and flat[i + 2][0] == "/":
                            comb = f"{vs}/{flat[i + 3][0]}"
                            pv = _parse_val_token(comb)
                            if pv is not None:
                                key = _norm_key(s)
                                fields[key] = HudField(
                                    key=key,
                                    raw_text=f"{s} {comb}",
                                    kind=pv[0],
                                    value_num=pv[1],
                                    max_num=pv[2],
                                    value_str=pv[3],
                                    bbox=_union_bbox(bx, flat[i + 3][1]),
                                    conf=round(0.5 * (cf + vcf), 3),
                                )
                                i += 4
                                continue
                        pv = _parse_val_token(vs)
                        if pv is not None:
                            key = _norm_key(s)
                            fields[key] = HudField(
                                key=key,
                                raw_text=f"{s} {vs}",
                                kind=pv[0],
                                value_num=pv[1],
                                max_num=pv[2],
                                value_str=pv[3],
                                bbox=_union_bbox(bx, vbx),
                                conf=round(0.5 * (cf + vcf), 3),
                            )
                            i += 2
                            continue

                    # Case 3: Standalone numeric/timer/ratio token (unlabeled counter)
                    pv = _parse_val_token(s)
                    if pv is not None:
                        key = f"{pv[0]}_{anon_idx}"
                        anon_idx += 1
                        fields[key] = HudField(
                            key=key,
                            raw_text=s,
                            kind=pv[0],
                            value_num=pv[1],
                            max_num=pv[2],
                            value_str=pv[3],
                            bbox=bx,
                            conf=cf,
                        )
                        i += 1
                        continue

                    i += 1

        return fields

    def detect_numbered_shapes(
        self,
        frame_rgb: np.ndarray,
        *,
        bg_rgb: tuple[int, int, int] | None = None,
        bg_tol: int = 26,
        exclude_boxes: list[tuple[int, int, int, int]] | None = None,
    ) -> list[NumberedShape]:
        """Detect compact filled OR hollow shapes containing crisp digits `0..999` (<4 ms)."""
        H, W = frame_rgb.shape[:2]
        if bg_rgb is None:
            med = np.median(frame_rgb[::8, ::8].reshape(-1, 3), axis=0)
            bg_tup = (int(round(med[0])), int(round(med[1])), int(round(med[2])))
        else:
            bg_tup = (int(bg_rgb[0]), int(bg_rgb[1]), int(bg_rgb[2]))

        # Coarse contour discovery (~0.4 ms via AVX2 cv2.inRange), then full-res interior per candidate
        ds = 3 if min(H, W) >= 900 else (2 if min(H, W) >= 240 else 1)
        small = frame_rgb[::ds, ::ds] if ds > 1 else frame_rgb
        fg_s = _bg_fg_mask(small, bg_tup, int(bg_tol))
        if exclude_boxes:
            sH, sW = fg_s.shape
            for (ex0, ey0, ex1, ey1) in exclude_boxes:
                fg_s[max(0, ey0 // ds) : min(sH, (ey1 + ds - 1) // ds), max(0, ex0 // ds) : min(sW, (ex1 + ds - 1) // ds)] = 0

        contours, _hier = cv2.findContours(fg_s, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        bank = self.bank

        # Collect digit crops across all candidate shapes for ONE batched BLAS match call
        cand_records: list[dict[str, Any]] = []
        batch_crops: list[np.ndarray] = []

        for cnt in contours:
            sx, sy, sw, sh = cv2.boundingRect(cnt)
            x = max(0, sx * ds - ds)
            y = max(0, sy * ds - ds)
            w = min(W - x, sw * ds + 2 * ds)
            h = min(H - y, sh * ds + 2 * ds)
            if w < 14 or h < 14 or w > 180 or h > 180:
                continue
            aspect = float(w) / float(max(1, h))
            if aspect < 0.45 or aspect > 2.3:
                continue
            c_area = float(cv2.contourArea(cnt)) * float(ds * ds)
            if c_area < 130.0:
                continue

            # Compute exact full-res foreground contour inside this small patch (eliminates 2x polygon overhang!)
            patch = frame_rgb[y : y + h, x : x + w]
            fg_p = _bg_fg_mask(patch, bg_tup, int(bg_tol))
            p_cnts, _ = cv2.findContours(fg_p, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if not p_cnts:
                continue
            main_cnt = max(p_cnts, key=cv2.contourArea)
            if cv2.contourArea(main_cnt) < 130.0:
                continue
            poly = np.zeros((h, w), dtype=np.uint8)
            cv2.drawContours(poly, [main_cnt], -1, 255, thickness=-1)

            erode_px = max(3, min(8, int(round(0.16 * min(w, h)))))
            kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * erode_px + 1, 2 * erode_px + 1))
            inner = cv2.erode(poly, kern)
            inner_b = inner > 0
            n_inner = int(inner_b.sum())
            if n_inner < 36:
                continue

            inner_pixels = patch[inner_b]
            stride_p = max(1, len(inner_pixels) // 96)
            fill_rgb = np.median(inner_pixels[::stride_p], axis=0)
            fill_tup = (int(round(fill_rgb[0])), int(round(fill_rgb[1])), int(round(fill_rgb[2])))
            ink_diff = cv2.absdiff(patch, fill_tup).max(axis=2)
            ink_diff = np.where(inner_b, ink_diff, 0).astype(np.uint8)

            mx = int(ink_diff.max())
            if mx < 46:
                continue
            thr = max(40, int(round(mx * 0.42)))
            bw = (ink_diff >= thr).astype(np.uint8)
            num_cc, _lbl, stats, _cen = cv2.connectedComponentsWithStats(bw, connectivity=8)

            digit_boxes: list[tuple[int, int, int, int]] = []
            min_dh = max(6, int(round(0.20 * min(w, h))))
            max_dh = max(10, int(round(0.86 * h)))
            for ci in range(1, num_cc):
                cx0 = int(stats[ci, cv2.CC_STAT_LEFT])
                cy0 = int(stats[ci, cv2.CC_STAT_TOP])
                cw = int(stats[ci, cv2.CC_STAT_WIDTH])
                ch = int(stats[ci, cv2.CC_STAT_HEIGHT])
                ca = int(stats[ci, cv2.CC_STAT_AREA])
                if ca < 6 or ch < min_dh or ch > max_dh or cw > int(0.88 * w):
                    continue
                if cw > int(0.82 * w) and ch > int(0.82 * h):
                    continue
                if ch <= 3 or (cw / float(max(1, ch))) > 2.6:
                    continue
                digit_boxes.append((cx0, cy0, cx0 + cw, cy0 + ch))

            if not digit_boxes or len(digit_boxes) > 4:
                continue

            digit_boxes.sort(key=lambda b: b[0])
            ys_c = [0.5 * (b[1] + b[3]) for b in digit_boxes]
            hs_d = [b[3] - b[1] for b in digit_boxes]
            if max(ys_c) - min(ys_c) > max(6.0, 0.35 * max(hs_d)):
                continue

            max_dh_obs = max(hs_d)
            digit_boxes = [b for b in digit_boxes if (b[3] - b[1]) >= 0.58 * max_dh_obs]
            if not digit_boxes:
                continue

            # Extract normalized soft digit crops (handling touching double digits!)
            shape_crops: list[np.ndarray] = []
            for (dx0, dy0, dx1, dy1) in digit_boxes:
                sub_d = ink_diff[dy0:dy1, dx0:dx1].astype(np.float32)
                dmx = float(sub_d.max())
                if dmx < 28.0:
                    continue
                soft = sub_d / dmx
                ys_s, xs_s = np.nonzero(soft >= 0.22)
                if ys_s.size < 2:
                    continue
                soft = soft[int(ys_s.min()) : int(ys_s.max()) + 1, int(xs_s.min()) : int(xs_s.max()) + 1]
                sh_c, sw_c = soft.shape[:2]
                asp_c = float(sw_c) / float(max(1, sh_c))
                # No single digit 0-9 exceeds aspect 1.0; >=1.02 reliably indicates 2+ touching digits (e.g. `64`, `12`)
                if asp_c > 1.02 and sw_c >= max(10, int(sh_c * 0.98)):
                    n_est = max(2, min(3, int(round(sw_c / max(4.0, sh_c * 0.62)))))
                    parts = _split_wide_crop(soft, n_est)
                    if len(parts) >= 2:
                        for _, _, pc in parts:
                            shape_crops.append(pc)
                        continue
                shape_crops.append(soft)

            if not shape_crops or len(shape_crops) > 3:
                continue

            border_mask = (poly > 0) & (~inner_b)
            if int(border_mask.sum()) >= 12:
                bpix = patch[border_mask]
                shape_rgb_med = np.median(bpix[:: max(1, len(bpix) // 120)], axis=0)
            else:
                shape_rgb_med = fill_rgb
            shape_rgb = (int(round(shape_rgb_med[0])), int(round(shape_rgb_med[1])), int(round(shape_rgb_med[2])))

            start_idx = len(batch_crops)
            batch_crops.extend(shape_crops)
            cand_records.append(
                {
                    "start": start_idx,
                    "count": len(shape_crops),
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                    "area": int(c_area),
                    "rgb": shape_rgb,
                }
            )

        if not batch_crops:
            return []

        matches = bank.match_batch(batch_crops, mode="digits")
        results: list[NumberedShape] = []
        for rec in cand_records:
            sl = matches[rec["start"] : rec["start"] + rec["count"]]
            confs = [m[1] for m in sl]
            mean_conf = float(np.mean(confs))
            min_conf = float(min(confs))
            if mean_conf < 0.66 or min_conf < 0.58:
                continue
            txt = "".join(m[0] for m in sl)
            if not txt.isdigit():
                continue
            x, y, w, h = rec["x"], rec["y"], rec["w"], rec["h"]
            results.append(
                NumberedShape(
                    value=int(txt),
                    text=txt,
                    cx=x + w * 0.5,
                    cy=y + h * 0.5,
                    bbox=(x, y, x + w, y + h),
                    w=w,
                    h=h,
                    area=rec["area"],
                    rgb=rec["rgb"],
                    conf=round(mean_conf, 3),
                )
            )

        results.sort(key=lambda ns: (ns.value, ns.bbox[0], ns.bbox[1]))
        return results

    def scan_hud(
        self,
        frame_rgb: np.ndarray,
        hud_boxes: list[tuple[int, int, int, int]] | None = None,
    ) -> dict[str, Any]:
        """Ultra-fast (<6 ms) HUD OCR on locked `hud_boxes` (or default top+bottom 20% strips)."""
        t0 = time.perf_counter()
        rgb = np.asarray(frame_rgb[:, :, :3], dtype=np.uint8)
        H, W = rgb.shape[:2]
        if hud_boxes:
            rois = list(hud_boxes)
        else:
            strip_h = max(36, min(140, int(round(H * 0.20))))
            rois = [(0, 0, W, strip_h), (0, max(strip_h, H - strip_h), W, H)]

        all_lines: list[dict[str, Any]] = []
        for roi in rois:
            all_lines.extend(self.scan_roi_lines(rgb, roi, mode="all"))

        fields = self.parse_hud_fields(all_lines)
        widget_boxes = [f.bbox for f in fields.values()] or [t["bbox"] for ln in all_lines for t in (ln.get("tokens") or [])]
        detected_boxes = self._cluster_hud_boxes(widget_boxes, W, H)
        ms = (time.perf_counter() - t0) * 1000.0
        return {
            "lines": all_lines,
            "fields": fields,
            "hud_boxes": detected_boxes,
            "ms": round(ms, 2),
        }

    @staticmethod
    def _cluster_hud_boxes(
        line_boxes: list[tuple[int, int, int, int]],
        W: int,
        H: int,
        *,
        pad_x: int = 28,
        pad_y: int = 16,
    ) -> list[tuple[int, int, int, int]]:
        """Merge HUD boxes on the same top/bottom edge bar into one clean strip (gives generous
        vertical margin for morphological background estimation and cuts locked scan_hud to 1 pass!)."""
        if not line_boxes:
            return []
        padded = [
            (max(0, x0 - pad_x), max(0, y0 - pad_y), min(W, x1 + pad_x), min(H, y1 + pad_y))
            for (x0, y0, x1, y1) in line_boxes
        ]
        padded.sort(key=lambda b: (b[1], b[0]))
        top_edge = int(round(H * 0.16))
        bot_edge = int(round(H * 0.84))
        merged: list[list[int]] = []
        for (x0, y0, x1, y1) in padded:
            cy = 0.5 * (y0 + y1)
            on_edge_bar = (y1 <= top_edge + pad_y) or (y0 >= bot_edge - pad_y)
            hit = False
            for m in merged:
                m_on_edge = (m[3] <= top_edge + pad_y) or (m[1] >= bot_edge - pad_y)
                y_overlap = min(y1, m[3]) - max(y0, m[1])
                same_edge_row = on_edge_bar and m_on_edge and y_overlap > 0
                near_xy = x0 <= m[2] + 18 and x1 >= m[0] - 18 and y0 <= m[3] + 8 and y1 >= m[1] - 8
                if same_edge_row or near_xy:
                    m[0] = min(m[0], x0)
                    m[1] = min(m[1], y0)
                    m[2] = max(m[2], x1)
                    m[3] = max(m[3], y1)
                    hit = True
                    break
            if not hit:
                merged.append([x0, y0, x1, y1])
        # Guarantee at least 44px height where frame allows so morphological background stays clean
        out: list[tuple[int, int, int, int]] = []
        for m in merged:
            bh = m[3] - m[1]
            if bh < 44 and H >= 44:
                extra = (44 - bh) // 2 + 1
                m[1] = max(0, m[1] - extra)
                m[3] = min(H, m[3] + extra)
            out.append((m[0], m[1], m[2], m[3]))
        return out

    def scan_frame(
        self,
        frame_rgb: np.ndarray,
        *,
        bg_rgb: tuple[int, int, int] | None = None,
        scan_banners: bool = True,
    ) -> dict[str, Any]:
        """Full Frame-0 / periodic scan: numbered shapes + HUD strips + optional center banners (<20 ms)."""
        t0 = time.perf_counter()
        rgb = np.asarray(frame_rgb[:, :, :3], dtype=np.uint8)
        H, W = rgb.shape[:2]

        # 1. Detect compact numbered shapes FIRST so playfield waypoints near y=100 or y=H-120
        #    are never misclassified as HUD widgets or bridged across the playfield!
        shapes = self.detect_numbered_shapes(rgb, bg_rgb=bg_rgb)
        shape_mask = np.zeros((H, W), dtype=bool)
        for ns in shapes:
            sx0, sy0, sx1, sy1 = ns.bbox
            shape_mask[max(0, sy0 - 2) : min(H, sy1 + 2), max(0, sx0 - 2) : min(W, sx1 + 2)] = True

        # 2. Scan top and bottom HUD strips (excluding detected numbered shapes)
        strip_h = max(36, min(124, int(round(H * 0.19))))
        rois: list[tuple[int, int, int, int]] = [(0, 0, W, strip_h)]
        if H - strip_h > strip_h:
            rois.append((0, H - strip_h, W, H))

        hud_lines: list[dict[str, Any]] = []
        for roi in rois:
            hud_lines.extend(self.scan_roi_lines(rgb, roi, mode="all", exclude_mask=shape_mask))

        # 3. Optional fast center-banner scan (detects candidate text rows at 2x downsample <1 ms)
        banner_lines: list[dict[str, Any]] = []
        if scan_banners and H > 2 * strip_h + 24:
            mid_y0, mid_y1 = strip_h, H - strip_h
            mid_small = rgb[mid_y0:mid_y1:2, ::2]
            ex_small = shape_mask[mid_y0:mid_y1:2, ::2]
            gx = cv2.absdiff(mid_small[:, 1:], mid_small[:, :-1]).max(axis=2)
            edges = (gx > 48) & (~ex_small[:, 1:])
            row_edges = edges.sum(axis=1)
            active_rows = np.nonzero(row_edges >= max(8, int(W * 0.015)))[0]
            if active_rows.size >= 3:
                bands: list[tuple[int, int]] = []
                b_start = int(active_rows[0])
                b_prev = b_start
                for r_idx in active_rows[1:]:
                    ri = int(r_idx)
                    if ri <= b_prev + 5:
                        b_prev = ri
                    else:
                        if (b_prev - b_start) >= 2:
                            bands.append((b_start, b_prev))
                        b_start = b_prev = ri
                if (b_prev - b_start) >= 2:
                    bands.append((b_start, b_prev))
                for (bs, be) in bands[:4]:
                    ry0_b = max(mid_y0, mid_y0 + bs * 2 - 10)
                    ry1_b = min(mid_y1, mid_y0 + be * 2 + 12)
                    if ry1_b - ry0_b > 170:
                        continue
                    mid_lines = self.scan_roi_lines(rgb, (0, ry0_b, W, ry1_b), mode="all", exclude_mask=shape_mask)
                    for ml in mid_lines:
                        clean_alpha = sum(1 for c in ml["text"] if c.isalpha())
                        has_digit = any(c.isdigit() for c in ml["text"])
                        if (clean_alpha >= 3 or (clean_alpha >= 2 and has_digit)) and ml["conf"] >= 0.56:
                            banner_lines.append(ml)

        all_lines = hud_lines + banner_lines
        fields = self.parse_hud_fields(all_lines)
        # Cluster per-widget bboxes tightly so distant HUD items never bridge across playfield entities!
        widget_boxes = [f.bbox for f in fields.values()]
        if not widget_boxes:
            widget_boxes = [t["bbox"] for ln in all_lines for t in (ln.get("tokens") or []) if len(t["text"]) >= 2]
        hud_boxes = self._cluster_hud_boxes(widget_boxes, W, H, pad_x=24, pad_y=10)

        # Exclude any numbered shape that was actually inside a confirmed HUD widget box
        if hud_boxes and shapes:
            shapes = [
                ns
                for ns in shapes
                if not any(hx0 <= ns.cx <= hx1 and hy0 <= ns.cy <= hy1 for (hx0, hy0, hx1, hy1) in hud_boxes)
            ]

        ms = (time.perf_counter() - t0) * 1000.0
        return {
            "lines": all_lines,
            "hud_lines": hud_lines,
            "banner_lines": banner_lines,
            "fields": fields,
            "hud_boxes": hud_boxes,
            "numbered_shapes": shapes,
            "ms": round(ms, 2),
        }


# ---- Causal HUD-Delta Rule Sensor & Mid-Episode Rule-Flip Detector -------------------------------

@dataclass
class RuleFlipEvent:
    event_key: str
    field_key: str
    kind: str  # "sign_reversal" | "role_swap" | "mode_change" | "magnitude_shift"
    old_mean: float
    new_mean: float
    old_role: str
    new_role: str
    detected_at: float
    lag_s: float
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_key": self.event_key,
            "field_key": self.field_key,
            "kind": self.kind,
            "old_mean": round(self.old_mean, 3),
            "new_mean": round(self.new_mean, 3),
            "old_role": self.old_role,
            "new_role": self.new_role,
            "detected_at": round(self.detected_at, 3),
            "lag_s": round(self.lag_s, 3),
            "detail": self.detail,
        }


_NEG_FIELD_HINTS = re.compile(r"(?:err|miss|fail|penalt|damage|dmg|strike|death|fault|warn|cost)", re.I)


def _field_polarity(field_key: str) -> float:
    """Return +1.0 if higher is better (score/hp/pts/coins), -1.0 if higher is worse (errors/misses)."""
    return -1.0 if _NEG_FIELD_HINTS.search(field_key or "") else 1.0


class HudDeltaTracker:
    """Real-time causal HUD-delta rule sensor & mid-episode hidden rule-flip detector.

    Automatically:
    1. Filters single-frame OCR flicker via 2-frame persistence hysteresis before committing deltas.
    2. Separates autonomous ticking fields (countdown/elapsed timers) from event-driven counters.
    3. Attributes every non-autonomous HUD delta to the closest recent physical contact or action
       inside `lag_window_s`, constructing a live `(event_key, field_key) -> delta stats` table.
    4. Detects hidden mid-episode rule flips (sign reversals, correlated two-class role swaps, or
       HUD mode-string changes) in < 2 seconds with 0% false positives during steady state.
    """

    def __init__(
        self,
        *,
        lag_window_s: float = 0.45,
        confirm_frames: int = 2,
        flip_confirm_count: int = 2,
        eps: float = 1e-3,
    ) -> None:
        self.lag_window_s = float(lag_window_s)
        self.confirm_frames = max(1, int(confirm_frames))
        self.flip_confirm_count = max(1, int(flip_confirm_count))
        self.eps = float(eps)

        # Confirmed HUD state + flicker hysteresis staging
        self._confirmed_num: dict[str, tuple[float, float]] = {}  # key -> (ts, val)
        self._pending_num: dict[str, tuple[float, float, int]] = {}  # key -> (first_ts, val, streak)
        self._confirmed_str: dict[str, tuple[float, str]] = {}  # key -> (ts, str)
        self._pending_str: dict[str, tuple[float, str, int]] = {}

        # Autonomous timer estimation per numeric field
        self._field_delta_hist: dict[str, collections.deque[tuple[float, float, float, bool]]] = {}
        self._autonomous_rate: dict[str, float] = {}  # units per second if ticking autonomously

        # Rolling event/contact buffer: list of (ts, event_key, consumed_fields_set)
        self._recent_events: collections.deque[dict[str, Any]] = collections.deque(maxlen=160)

        # Causal table: (event_key, field_key) -> stats dict
        self._causal: dict[tuple[str, str], dict[str, Any]] = {}
        self._pending_reversals: dict[tuple[str, str], list[tuple[float, float]]] = {}
        self._last_mode_change_ts: float = -1e9
        self.rule_flips: list[RuleFlipEvent] = []
        self.hud_deltas: list[dict[str, Any]] = []

    def _is_autonomous_tick(self, fkey: str, delta: float, dt: float, has_recent_event: bool) -> bool:
        hist = self._field_delta_hist.setdefault(fkey, collections.deque(maxlen=24))
        rate = delta / max(1e-3, dt)
        hist.append((dt, delta, rate, has_recent_event))

        # Estimate autonomous rate from deltas that occurred WITHOUT any nearby contact/event
        unprompted = [r for (_dt, _d, r, had_ev) in hist if not had_ev and abs(r) > 0.05]
        if len(unprompted) >= 3:
            med_r = float(np.median(unprompted))
            mad_r = float(np.median([abs(r - med_r) for r in unprompted]))
            if abs(med_r) > 0.1 and mad_r <= max(0.35, 0.35 * abs(med_r)):
                self._autonomous_rate[fkey] = med_r

        auto_r = self._autonomous_rate.get(fkey)
        if auto_r is None:
            return False
        expected = auto_r * dt
        # If delta matches autonomous clock progression closely, treat as autonomous tick (NOT a contact rule!)
        return abs(delta - expected) <= max(0.35, 0.40 * abs(expected))

    def _record_causal_obs(
        self,
        event_key: str,
        field_key: str,
        delta: float,
        ts: float,
        *,
        new_flips: list[RuleFlipEvent],
    ) -> None:
        pair = (event_key, field_key)
        st = self._causal.get(pair)
        if st is None:
            st = {
                "history": collections.deque(maxlen=40),
                "baseline_mean": delta,
                "baseline_sign": 1 if delta > self.eps else (-1 if delta < -self.eps else 0),
                "baseline_count": 1,
                "recent_mean": delta,
                "count": 1,
                "last_ts": ts,
                "tentative_flip": False,
            }
            st["history"].append((ts, delta))
            self._causal[pair] = st
            return

        st["history"].append((ts, delta))
        st["count"] += 1
        st["last_ts"] = ts
        recent_vals = [d for (_t, d) in list(st["history"])[-4:]]
        st["recent_mean"] = float(np.mean(recent_vals))

        obs_sign = 1 if delta > self.eps else (-1 if delta < -self.eps else 0)
        base_sign = int(st["baseline_sign"])
        base_mean = float(st["baseline_mean"])
        base_cnt = int(st["baseline_count"])

        # Check for contradiction against an established baseline (base_cnt >= 2)
        # OR replacement of an unconfirmed 1-sample baseline (base_cnt == 1) after 2 consistent opposite obs!
        is_opposite = (base_sign != 0 and obs_sign != 0 and obs_sign != base_sign)

        if is_opposite and base_cnt == 1:
            revs = self._pending_reversals.setdefault(pair, [])
            revs[:] = [(rt, rd) for (rt, rd) in revs if (ts - rt) <= 6.0]
            revs.append((ts, delta))
            if len(revs) >= 2:
                # 2 consistent opposite observations outvote an unconfirmed 1-sample initial glitch
                new_mean = float(np.mean([rd for (_rt, rd) in revs]))
                st["baseline_mean"] = new_mean
                st["baseline_sign"] = obs_sign
                st["baseline_count"] = len(revs)
                st["tentative_flip"] = False
                self._pending_reversals[pair] = []
            return

        if is_opposite and base_cnt >= 2:
            revs = self._pending_reversals.setdefault(pair, [])
            # Keep only recent contradictory observations (within 4.0s)
            revs[:] = [(rt, rd) for (rt, rd) in revs if (ts - rt) <= 4.0]
            revs.append((ts, delta))
            st["tentative_flip"] = True

            # Trigger condition 1: >= flip_confirm_count contradictory contacts (default 2)
            # Trigger condition 2: recent HUD mode-string flip within 3.5s -> 1 contradictory contact suffices!
            # Trigger condition 3: correlated opposite reversal on ANOTHER event_key for same field within 3.0s!
            mode_boost = (ts - self._last_mode_change_ts) <= 3.5
            need = 1 if mode_boost else self.flip_confirm_count

            correlated_partner: tuple[str, str] | None = None
            if len(revs) < need:
                for other_pair, other_revs in self._pending_reversals.items():
                    if other_pair == pair or other_pair[1] != field_key:
                        continue
                    fresh_other = [(rt, rd) for (rt, rd) in other_revs if (ts - rt) <= 3.0]
                    if fresh_other:
                        ost = self._causal.get(other_pair)
                        if ost is not None and int(ost["baseline_sign"]) == -base_sign:
                            correlated_partner = other_pair
                            break

            if len(revs) >= need or correlated_partner is not None:
                kind = "role_swap" if correlated_partner is not None else "sign_reversal"
                first_rev_ts = revs[0][0]
                new_mean = float(np.mean([rd for (_rt, rd) in revs]))
                pol = _field_polarity(field_key)
                old_role = "reward" if (base_mean * pol) > 0 else "hazard"
                new_role = "reward" if (new_mean * pol) > 0 else "hazard"
                ev = RuleFlipEvent(
                    event_key=event_key,
                    field_key=field_key,
                    kind=kind,
                    old_mean=base_mean,
                    new_mean=new_mean,
                    old_role=old_role,
                    new_role=new_role,
                    detected_at=ts,
                    lag_s=max(0.0, ts - first_rev_ts),
                    detail=f"{event_key} on {field_key}: {base_mean:+.1f} -> {new_mean:+.1f}",
                )
                self.rule_flips.append(ev)
                new_flips.append(ev)

                # Reset baseline as confirmed (>=2) so a subsequent second flip BACK is never deadlocked!
                st["baseline_mean"] = new_mean
                st["baseline_sign"] = obs_sign
                st["baseline_count"] = max(2, len(revs))
                st["tentative_flip"] = False
                self._pending_reversals[pair] = []

                if correlated_partner is not None:
                    ost = self._causal[correlated_partner]
                    orevs = self._pending_reversals.get(correlated_partner, [])
                    o_new_mean = float(np.mean([rd for (_rt, rd) in orevs])) if orevs else -ost["baseline_mean"]
                    o_old_mean = float(ost["baseline_mean"])
                    o_old_role = "reward" if (o_old_mean * pol) > 0 else "hazard"
                    o_new_role = "reward" if (o_new_mean * pol) > 0 else "hazard"
                    oev = RuleFlipEvent(
                        event_key=correlated_partner[0],
                        field_key=field_key,
                        kind="role_swap",
                        old_mean=o_old_mean,
                        new_mean=o_new_mean,
                        old_role=o_old_role,
                        new_role=o_new_role,
                        detected_at=ts,
                        lag_s=max(0.0, ts - (orevs[0][0] if orevs else ts)),
                        detail=f"correlated swap {correlated_partner[0]} on {field_key}: {o_old_mean:+.1f} -> {o_new_mean:+.1f}",
                    )
                    self.rule_flips.append(oev)
                    new_flips.append(oev)
                    ost["baseline_mean"] = o_new_mean
                    ost["baseline_sign"] = 1 if o_new_mean > self.eps else -1
                    ost["baseline_count"] = max(2, len(orevs))
                    ost["tentative_flip"] = False
                    self._pending_reversals[correlated_partner] = []
        else:
            # Consistent with baseline (or establishing initial baseline)
            self._pending_reversals.pop(pair, None)
            st["tentative_flip"] = False
            if base_sign == 0 and obs_sign != 0:
                st["baseline_mean"] = delta
                st["baseline_sign"] = obs_sign
                st["baseline_count"] = 1
            elif obs_sign == base_sign:
                n_b = base_cnt + 1
                st["baseline_mean"] = (base_mean * base_cnt + delta) / float(n_b)
                st["baseline_count"] = n_b

    def update(
        self,
        ts: float,
        hud_fields: dict[str, HudField] | dict[str, dict[str, Any]],
        *,
        events: list[str] | None = None,
    ) -> dict[str, Any]:
        """Ingest one frame's HUD fields + physical/action events; return committed deltas & any rule flips."""
        t_now = float(ts)
        if events:
            for ev_key in events:
                if ev_key:
                    self._recent_events.append({"ts": t_now, "key": str(ev_key), "consumed": set(), "matched": False})

        committed_deltas: list[dict[str, Any]] = []
        new_flips: list[RuleFlipEvent] = []

        # 1. Process every parsed HUD field with persistence flicker filter
        for fkey, fobj in hud_fields.items():
            if isinstance(fobj, HudField):
                kind = fobj.kind
                vnum = fobj.value_num
                vstr = fobj.value_str
            else:
                kind = str(fobj.get("kind", "text"))
                vnum = fobj.get("value_num")
                vstr = str(fobj.get("value_str", ""))

            # A. Numeric / Timer / Ratio field
            if vnum is not None:
                val = float(vnum)
                if fkey not in self._confirmed_num:
                    self._confirmed_num[fkey] = (t_now, val)
                    self._pending_num.pop(fkey, None)
                    continue
                prev_ts, prev_val = self._confirmed_num[fkey]
                if abs(val - prev_val) <= self.eps:
                    self._pending_num.pop(fkey, None)
                    continue

                # Persistence & monotonic-continuation flicker filter:
                # - Single-frame OCR flicker reverts next frame -> discarded (0 FP).
                # - Real continuous counters (e.g. fuel drain 20->19.5->19.0 or rapid combo 0->10->20)
                #   continue strictly in the same direction with bounded step -> commit prior staged step
                #   and advance staging to `val` without starvation!
                need_streak = 1 if (kind == "timer" or fkey in self._autonomous_rate) else self.confirm_frames
                commit_ts: float | None = None
                commit_val: float | None = None
                next_pend: tuple[float, float, int] | None = None

                pend = self._pending_num.get(fkey)
                if need_streak <= 1:
                    commit_ts, commit_val = t_now, val
                elif pend is not None:
                    p_ts, p_val, p_streak = pend
                    d1 = p_val - prev_val
                    d2 = val - p_val
                    if abs(d2) <= max(self.eps, 0.01 * abs(p_val)):
                        # Exact persistence across consecutive frames
                        if p_streak + 1 >= need_streak:
                            commit_ts, commit_val = p_ts, val
                        else:
                            next_pend = (p_ts, val, p_streak + 1)
                    elif (
                        abs(d1) > self.eps
                        and abs(d2) > self.eps
                        and ((d1 > 0 and d2 > 0) or (d1 < 0 and d2 < 0))
                        and abs(d2) <= max(5.0, 4.0 * abs(d1))
                    ):
                        # Smooth monotonic continuation (continuous drain or rapid combo) -> confirm p_val!
                        commit_ts, commit_val = p_ts, p_val
                        next_pend = (t_now, val, 1)
                    else:
                        # Direction reversed / spike did not persist -> drop previous glitch and stage current
                        next_pend = (t_now, val, 1)
                else:
                    next_pend = (t_now, val, 1)

                if next_pend is not None:
                    self._pending_num[fkey] = next_pend
                else:
                    self._pending_num.pop(fkey, None)

                if commit_ts is None or commit_val is None:
                    continue

                # Commit the numeric delta!
                first_ts = commit_ts
                self._confirmed_num[fkey] = (first_ts, commit_val)
                delta = commit_val - prev_val
                dt = max(1e-3, first_ts - prev_ts)

                # Find matching unconsumed recent events within lag window `[first_ts - lag_window_s, first_ts + 0.05]`
                cands = [
                    ev
                    for ev in self._recent_events
                    if (first_ts - self.lag_window_s) <= ev["ts"] <= (first_ts + 0.05)
                    and fkey not in ev["consumed"]
                ]
                is_auto = self._is_autonomous_tick(fkey, delta, dt, has_recent_event=bool(cands))
                auto_r = self._autonomous_rate.get(fkey)
                eff_delta = delta if not (auto_r is not None and not is_auto) else (delta - auto_r * dt)

                rec = {
                    "ts": round(first_ts, 3),
                    "field": fkey,
                    "prev": prev_val,
                    "cur": commit_val,
                    "delta": round(delta, 4),
                    "autonomous": is_auto,
                    "attributed_event": None,
                }

                if not is_auto and abs(eff_delta) > self.eps and cands:
                    # Pick most recent causal event right before/at the HUD change
                    best_ev = min(cands, key=lambda e: abs(first_ts - e["ts"]))
                    best_ev["consumed"].add(fkey)
                    best_ev["matched"] = True
                    rec["attributed_event"] = best_ev["key"]
                    self._record_causal_obs(best_ev["key"], fkey, eff_delta, first_ts, new_flips=new_flips)

                committed_deltas.append(rec)
                self.hud_deltas.append(rec)
                if len(self.hud_deltas) > 300:
                    self.hud_deltas = self.hud_deltas[-300:]

            # B. Text / Mode field (e.g., `MODE: NORMAL -> MODE: INVERT`)
            elif kind == "text" and vstr:
                norm_s = vstr.strip().upper()
                if fkey not in self._confirmed_str:
                    self._confirmed_str[fkey] = (t_now, norm_s)
                    self._pending_str.pop(fkey, None)
                    continue
                prev_ts, prev_s = self._confirmed_str[fkey]
                if norm_s == prev_s:
                    self._pending_str.pop(fkey, None)
                    continue
                pend_s = self._pending_str.get(fkey)
                if pend_s is not None and pend_s[1] == norm_s:
                    first_ts, _, streak = pend_s
                    streak += 1
                    self._pending_str[fkey] = (first_ts, norm_s, streak)
                else:
                    first_ts = t_now
                    streak = 1
                    self._pending_str[fkey] = (first_ts, norm_s, streak)
                if streak >= self.confirm_frames:
                    self._pending_str.pop(fkey, None)
                    self._confirmed_str[fkey] = (first_ts, norm_s)
                    self._last_mode_change_ts = first_ts
                    ev = RuleFlipEvent(
                        event_key=f"hud:{fkey}",
                        field_key=fkey,
                        kind="mode_change",
                        old_mean=0.0,
                        new_mean=0.0,
                        old_role=prev_s,
                        new_role=norm_s,
                        detected_at=first_ts,
                        lag_s=0.0,
                        detail=f"HUD {fkey} changed: {prev_s!r} -> {norm_s!r}",
                    )
                    self.rule_flips.append(ev)
                    new_flips.append(ev)

        # 2. Age out unmatched events older than lag_window_s as neutral (0.0) observations
        for ev in list(self._recent_events):
            if not ev.get("aged_out") and (t_now - ev["ts"]) > (self.lag_window_s + 0.08):
                ev["aged_out"] = True
                if not ev["matched"]:
                    pair = (ev["key"], "__any__")
                    st = self._causal.get(pair)
                    if st is None:
                        self._causal[pair] = {
                            "history": collections.deque([(ev["ts"], 0.0)], maxlen=40),
                            "baseline_mean": 0.0,
                            "baseline_sign": 0,
                            "baseline_count": 1,
                            "recent_mean": 0.0,
                            "count": 1,
                            "last_ts": ev["ts"],
                            "tentative_flip": False,
                        }
                    else:
                        st["history"].append((ev["ts"], 0.0))
                        st["count"] += 1
                        st["last_ts"] = ev["ts"]

        return {
            "deltas": committed_deltas,
            "rule_flips": [f.to_dict() for f in new_flips],
            "rule_flip_events": new_flips,
            "autonomous_fields": dict(self._autonomous_rate),
            "causal_table": self.causal_table(),
        }

    def causal_table(self) -> dict[str, dict[str, Any]]:
        """Return structured causal attribution summary per `event_key`."""
        by_event: dict[str, dict[str, Any]] = {}
        for (ev_key, fkey), st in self._causal.items():
            entry = by_event.setdefault(ev_key, {"fields": {}, "inferred_role": "neutral", "confidence": 0.0, "tentative_flip": False})
            if fkey == "__any__":
                if not entry["fields"]:
                    entry["neutral_count"] = st["count"]
                continue
            mean_d = float(st["baseline_mean"])
            entry["fields"][fkey] = {
                "mean_delta": round(mean_d, 3),
                "recent_mean": round(float(st["recent_mean"]), 3),
                "sign": int(st["baseline_sign"]),
                "count": int(st["baseline_count"]),
                "total_obs": int(st["count"]),
                "tentative_flip": bool(st["tentative_flip"]),
            }
            if st["tentative_flip"]:
                entry["tentative_flip"] = True

        # Infer overall role ("reward" | "hazard" | "neutral") per event_key from signed deltas
        for ev_key, entry in by_event.items():
            score_sum = 0.0
            total_obs = 0
            for fkey, fstat in entry["fields"].items():
                pol = _field_polarity(fkey)
                score_sum += fstat["mean_delta"] * pol
                total_obs += fstat["count"]
            if total_obs == 0:
                entry["inferred_role"] = "neutral"
                entry["confidence"] = round(min(1.0, entry.get("neutral_count", 0) / 3.0), 3)
            elif score_sum > self.eps:
                entry["inferred_role"] = "reward"
                entry["confidence"] = round(min(1.0, total_obs / 3.0), 3)
            elif score_sum < -self.eps:
                entry["inferred_role"] = "hazard"
                entry["confidence"] = round(min(1.0, total_obs / 3.0), 3)
            else:
                entry["inferred_role"] = "neutral"
                entry["confidence"] = round(min(1.0, total_obs / 3.0), 3)
        return by_event
