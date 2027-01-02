"""Fast ~130 ms visual-cognitive eye helpers (`things`, `which`, `each`, `tell`, `glance`) and `GlanceGuard`.

Implements Set-of-Marks numbering ("The Line-Up") over local salient foreground segmentation so
`JevSystemOne` answers calibrated choice/noul questions by tag number (8/8, 12/12) instead of
imprecise bounding-box coordinates, while keeping `api.spot` for high-Hz continuous steering.
"""

from __future__ import annotations

import math
import re
import threading
import time
from typing import Any

import cv2
import numpy as np

GLANCE_DEFAULT = "the one thing the player has to click now, going by the task and the words on the screen"

VALID_INPUT_MODES = ("click", "hold", "keys", "both", "drag")


def _clean_task(task_prompt: str) -> str:
    """Strip wrapper prefixes like 'Click Start task, then complete:' before passing task text to the eye."""
    return re.sub(r"^\s*click\s+start\s+task[^:\n]*:\s*", "", task_prompt or "", flags=re.I).strip()


def normalize_input_mode(raw: Any) -> str:
    """Normalize a planner/eye input-mode label into one of click|keys|both|drag, or '' if unknown."""
    s = str(raw or "").strip().lower()
    return s if s in VALID_INPUT_MODES else ""


def classify_input_mode(jev: Any, task_prompt: str, *, timeout_s: float = 2.0) -> tuple[str, bool]:
    """Ask the fast model once (~90 ms, no hardcoded word list) how the task is played and if it starts with a wait/watch phase.

    Returns `(mode, wait_first)` where `mode` is one of `'click'`, `'keys'`, `'both'`, `'drag'`, or `''` on failure.
    """
    clean = _clean_task(task_prompt)
    if not clean or jev is None or not getattr(jev, "available", True):
        return "", False
    r = jev.ask(
        {"task": clean},
        {
            "mode": {
                "type": "choice",
                "instructions": "How does the player primarily interact with the canvas in `task`?",
                "criteria": {
                    "click": "quick discrete single clicks on items, buttons, or targets",
                    "hold": "pressing and holding a button/target until a growing size, gauge, or charge enters a target zone before releasing",
                    "keys": "keyboard steering, jumping, flapping, or pressing keys",
                    "both": "both keyboard controls and clicking items on the canvas",
                    "drag": "dragging, drawing, or guiding a pointer continuously along a path",
                },
            },
            "wait": {
                "type": "noul",
                "instructions": "Must the player wait passively without clicking at the start while a preview, clue, or shuffle finishes before making the first click?",
            },
        },
        timeout_s=float(timeout_s),
    )
    ans = r.get("answers") or {}
    mode = normalize_input_mode((ans.get("mode") or {}).get("choice"))
    # Doubt means act: require clear wait_first evidence (>0.65) so active click guards are not silenced needlessly.
    wait_first = float((ans.get("wait") or {}).get("noul", 0.0)) > 0.65
    return mode, wait_first


def parse_input_policy(pf: Any) -> tuple[str, bool, bool]:
    """Extract `(mode, wait_first, wait_known)` from a Pre-Flight JSON dict without turning missing fields into False."""
    if not isinstance(pf, dict):
        return "", False, False
    mode = normalize_input_mode(pf.get("input_mode"))
    raw_wait = pf.get("wait_first")
    wait_known = isinstance(raw_wait, bool)
    wait_first = bool(raw_wait) if wait_known else False
    return mode, wait_first, wait_known


def resolve_input_policy(
    mode: str,
    wait_first: bool,
    wait_known: bool,
    jev: Any,
    task_prompt: str,
    *,
    timeout_s: float = 2.0,
) -> tuple[str, bool]:
    """Fill missing input_mode / wait_first via `classify_input_mode`, keeping any explicit `wait_first=True` latched."""
    if mode and wait_known:
        return mode, wait_first
    eye_mode, eye_wait = classify_input_mode(jev, task_prompt, timeout_s=timeout_s)
    return mode or eye_mode, bool(wait_first or eye_wait)


def thumb(img: np.ndarray) -> np.ndarray:
    """Tiny downsampled snapshot for cheap change detection after an action."""
    return img[::4, ::4, :3].astype(np.int16)


def canvas_changed(prev_thumb: np.ndarray | None, img: np.ndarray, *, thresh: int = 36, min_frac: float = 0.004) -> bool:
    """True when enough canvas pixels moved/changed since `prev_thumb` (detects small 12-24px moves, ignores 1-digit timer ticks)."""
    if prev_thumb is None:
        return True
    cur = thumb(img)
    if cur.shape != prev_thumb.shape:
        return True
    changed = np.abs(cur - prev_thumb).max(axis=2) > thresh
    return int(changed.sum()) >= 8 or float(changed.mean()) >= min_frac


# ---- The Line-Up: Local Salient Object Segmentation + Numbered Tag Overlay ---------------------


def find_things(img: np.ndarray, most: int = 30) -> list[dict[str, Any]]:
    """Find everything standing out from its local background (~20 ms), in reading order.

    Splits touching shapes at color edges and narrow waists, drops nested inner parts, and returns
    `[{'x','y','cx','cy','w','h','area'}, ...]` in canvas pixel coordinates.
    """
    H, W = img.shape[:2]
    s = 2 if max(H, W) > 700 else 1
    f = img[::s, ::s, :3]
    k = int(min(f.shape[:2]) * 0.28) | 1
    q = max(1, f.shape[1] // 160)
    sm = cv2.resize(f, None, fx=1.0 / q, fy=1.0 / q, interpolation=cv2.INTER_AREA)
    bg = cv2.medianBlur(sm, max(3, min(99, (k // q) | 1)))
    bg = cv2.resize(bg, (f.shape[1], f.shape[0]))
    d = np.abs(f.astype(np.int16) - bg.astype(np.int16)).max(axis=2)
    m = (d > 38).astype(np.uint8)
    fill = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))

    # Split touching objects along strong color jumps and narrow waists.
    g = f.astype(np.int16)
    e = np.zeros(m.shape, np.uint8)
    e[:, 1:-1] |= (np.abs(g[:, 2:] - g[:, :-2]).max(axis=2) > 46).astype(np.uint8)
    e[1:-1, :] |= (np.abs(g[2:, :] - g[:-2, :]).max(axis=2) > 46).astype(np.uint8)
    core = ((fill > 0) & (e == 0)).astype(np.uint8)
    _, C, cs, _ = cv2.connectedComponentsWithStats(core, connectivity=4)
    big = [i for i in range(1, len(cs)) if cs[i][4] >= 24 and min(cs[i][2], cs[i][3]) >= 5]
    mk = np.zeros(m.shape, np.int32)
    z = 0
    for idx in big:
        x, y, w, h, a = cs[idx]
        one = (C[y : y + h, x : x + w] == idx).astype(np.uint8)
        one = cv2.copyMakeBorder(one, 1, 1, 1, 1, cv2.BORDER_CONSTANT)
        ff = one.copy()
        cv2.floodFill(ff, None, (0, 0), 1)
        solid = one | (1 - ff)
        dt = cv2.distanceTransform(solid, cv2.DIST_L2, 5)
        _, P, ps, _ = cv2.connectedComponentsWithStats((dt > 0.72 * float(dt.max())).astype(np.uint8), connectivity=8)
        parts = [p for p in range(1, len(ps)) if ps[p][4] > 6]
        whole = a > 0.8 * 0.78 * w * h or len(parts) < 2 or len(parts) > 4
        for p in ([None] if whole else parts):
            z += 1
            r = (P == p) if p is not None else (solid > 0)
            mk[y : y + h, x : x + w][r[1:-1, 1:-1]] = z

    dil = mk.astype(np.float32)
    kernel = np.ones((3, 3), np.uint8)
    for _ in range(6):
        n2 = cv2.dilate(dil, kernel)
        dil = np.where((dil == 0) & (fill > 0), n2, dil)
    L = dil.astype(np.int32)
    n = z + 1
    st: list[tuple[int, int, int, int, int]] = [(0, 0, 0, 0, 0)]
    for idx in range(1, n):
        yy, xx = np.nonzero(L == idx)
        if len(xx):
            st.append((int(xx.min()), int(yy.min()), int(np.ptp(xx)) + 1, int(np.ptp(yy)) + 1, int(len(xx))))
        else:
            st.append((0, 0, 0, 0, 0))

    inner = {
        a
        for a in range(1, n)
        for b in range(1, n)
        if a != b
        and st[a][4]
        and st[b][4]
        and (st[b][2] * st[b][3]) > 1.35 * (st[a][2] * st[a][3])
        and st[a][0] >= st[b][0] - 2
        and st[a][1] >= st[b][1] - 2
        and st[a][0] + st[a][2] <= st[b][0] + st[b][2] + 2
        and st[a][1] + st[a][3] <= st[b][1] + st[b][3] + 2
    }
    out: list[dict[str, Any]] = []
    for idx in range(1, n):
        x, y, w, h, a = st[idx]
        if idx in inner or w < 7 or h < 7 or a < 36 or a > 0.2 * m.size or w > 0.7 * f.shape[1] or a < 0.18 * w * h or w > 9 * h:
            continue
        cx, cy = float(x + w / 2.0) * s, float(y + h / 2.0) * s
        out.append({"x": cx, "y": cy, "cx": cx, "cy": cy, "w": float(w * s), "h": float(h * s), "area": int(a * s * s), "a": int(a)})
    out = sorted(out, key=lambda o: -o["a"])[:most]
    if len(out) >= 6:
        try:
            import rot_match as _rot
            cards = _rot.find_twin_cards(img, out)
            if cards:
                kept = [
                    o
                    for o in out
                    if not any(
                        abs(o["x"] - c["x"]) <= c["w"] * 0.50
                        and abs(o["y"] - c["y"]) <= c["h"] * 0.50
                        and max(o["w"], o["h"]) < max(c["w"], c["h"]) * 0.78
                        for c in cards
                    )
                ]
                out = sorted(cards + kept, key=lambda o: -o["a"])[:most]
        except Exception:
            pass
    out.sort(key=lambda o: (round(o["y"] / max(1.0, H / 12.0)), o["x"]))
    return out


def mark(img: np.ndarray, items: list[dict[str, Any]]) -> np.ndarray:
    """Return a crisp copy of `img` with small numbered white tags (`1, 2, ...`) beside each item."""
    z = max(1.0, 900.0 / float(max(img.shape[:2])))
    canvas = cv2.resize(img[:, :, :3], None, fx=z, fy=z, interpolation=cv2.INTER_CUBIC).copy()
    for i, o in enumerate(items, 1):
        t = str(i)
        (tw, th), _ = cv2.getTextSize(t, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 2)
        cx = float(o.get("cx", o.get("x", 0.0)))
        cy = float(o.get("cy", o.get("y", 0.0)))
        w = float(o.get("w", 24.0))
        h = float(o.get("h", 24.0))
        x = int(np.clip((cx - w / 2.0) * z - tw / 2.0 - 4, 0, canvas.shape[1] - tw - 6))
        y = int(np.clip((cy - h / 2.0) * z - th - 6, 0, canvas.shape[0] - th - 8))
        cv2.rectangle(canvas, (x, y), (x + tw + 6, y + th + 8), (255, 255, 255), -1)
        cv2.rectangle(canvas, (x, y), (x + tw + 6, y + th + 8), (0, 0, 0), 1)
        cv2.putText(canvas, t, (x + 3, y + th + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 0), 2, cv2.LINE_AA)
    return canvas


class LineupTracker:
    """Maintains persistent IDs and velocities across calls to `find_things(img)`."""

    def __init__(self) -> None:
        self._track: list[dict[str, Any]] = []
        self._next_id = 0

    def step(self, img: np.ndarray, *, most: int = 30, now: float | None = None) -> list[dict[str, Any]]:
        items = find_things(img, most=most)
        t = time.monotonic() if now is None else float(now)
        old = [o for o in self._track if t - o["_at"] < 1.2]
        used: set[int] = set()
        for o in sorted(items, key=lambda q: -q["a"]):
            best: tuple[float, int] | None = None
            for idx, prev in enumerate(old):
                if idx in used:
                    continue
                dt = t - prev["_at"]
                d = math.hypot(o["x"] - prev["x"] - prev["vx"] * dt, o["y"] - prev["y"] - prev["vy"] * dt)
                if d < 0.8 * max(o["w"], o["h"]) + 60.0 * dt and 0.4 < o["a"] / max(1, prev["a"]) < 2.5:
                    if best is None or d < best[0]:
                        best = (d, idx)
            if best is not None:
                prev = old[best[1]]
                used.add(best[1])
                dt = max(0.02, t - prev["_at"])
                o["id"] = prev["id"]
                o["vx"] = 0.5 * prev["vx"] + 0.5 * (o["x"] - prev["x"]) / dt
                o["vy"] = 0.5 * prev["vy"] + 0.5 * (o["y"] - prev["y"]) / dt
            else:
                self._next_id += 1
                o["id"] = self._next_id
                o["vx"] = 0.0
                o["vy"] = 0.0
            o["_at"] = t
        self._track = items + [prev for idx, prev in enumerate(old) if idx not in used]
        return [{k: v for k, v in o.items() if k != "_at"} for o in items]


# ---- Fast Visual-Cognitive Queries (`which`, `each`, `tell`, `glance`) -------------------------


def which(
    jev: Any,
    img: np.ndarray,
    task_prompt: str,
    question: str,
    items: list[dict[str, Any]],
    *,
    timeout_s: float = 2.5,
) -> tuple[dict[str, Any] | None, float]:
    """The Line-Up: number every item on `img` and ask Jev which tag matches `question` (~130 ms)."""
    if jev is None or not getattr(jev, "available", True) or not items:
        return None, 0.0
    clean = _clean_task(task_prompt)
    crit = {str(i): f"the thing with tag {i}" for i in range(1, len(items) + 1)}
    crit["none"] = "none of them"
    instr = f"{question} Every thing in `screen` has a small white number tag at its upper left corner. Answer with that number."
    r = jev.ask(
        {"context": clean} if clean else {},
        {"q": {"type": "choice", "instructions": instr, "criteria": crit}},
        images={"screen": mark(img, items)},
        timeout_s=float(timeout_s),
    )
    a = (r.get("answers") or {}).get("q") or {}
    c = a.get("choice")
    probs = a.get("probabilities") or {}
    if not c or str(c) == "none" or not str(c).isdigit():
        return None, 0.0
    idx = int(str(c)) - 1
    if not (0 <= idx < len(items)):
        return None, 0.0
    p = float(probs.get(str(c), a.get("confidence", 0.0) or 0.0))
    return items[idx], round(p, 4)


def each(
    jev: Any,
    img: np.ndarray,
    task_prompt: str,
    question: str,
    items: list[dict[str, Any]],
    *,
    timeout_s: float = 3.0,
) -> list[tuple[dict[str, Any], float]]:
    """Ask ONE yes/no question about every tagged item in ONE batched Jev request (~130 ms)."""
    if jev is None or not getattr(jev, "available", True) or not items:
        return []
    clean = _clean_task(task_prompt)
    qs = {
        f"n{i}": {"type": "noul", "instructions": f"Look at the thing with the small white number tag {i} in `screen`. {question}"}
        for i in range(1, len(items) + 1)
    }
    r = jev.ask(
        {"context": clean} if clean else {},
        qs,
        images={"screen": mark(img, items)},
        timeout_s=float(timeout_s),
    )
    ans = r.get("answers") or {}
    return [(o, round(float((ans.get(f"n{i}") or {}).get("noul", 0.0)), 4)) for i, o in enumerate(items, 1)]


def glance(
    jev: Any,
    img: np.ndarray,
    task_prompt: str,
    what: str | None = None,
    *,
    min_p: float = 0.5,
    timeout_s: float = 2.5,
) -> dict[str, Any] | None:
    """Locate a zone, text line, or target described in plain words (~120 ms).

    Returns `{"x", "y", "cx", "cy", "w", "h", "p"}` in canvas pixel coordinates, or `None`.
    """
    if jev is None or not getattr(jev, "available", True):
        return None
    target = (what or "").strip() or GLANCE_DEFAULT
    res = jev.locate(img, {"t": target}, context=_clean_task(task_prompt), present_thresh=float(min_p), timeout_s=float(timeout_s))
    hit = res.get("t") if isinstance(res, dict) else None
    if not isinstance(hit, dict) or not hit.get("present"):
        return None
    p = float(hit.get("p_present", 0.0))
    if p < float(min_p):
        return None
    cx, cy = float(hit.get("cx", 0.0)), float(hit.get("cy", 0.0))
    return {
        "x": cx,
        "y": cy,
        "cx": cx,
        "cy": cy,
        "w": float(hit.get("w", 0.0)),
        "h": float(hit.get("h", 0.0)),
        "p": round(p, 4),
    }


def _crop_region(img: np.ndarray, at: Any) -> np.ndarray:
    """Crop an object/region (`(x,y)`, `(x,y,r)`, `(x0,y0,x1,y1)`, or spotted dict) and upscale to 256px."""
    h, w = img.shape[:2]
    if isinstance(at, dict):
        cx, cy = float(at.get("cx", at.get("x", w / 2))), float(at.get("cy", at.get("y", h / 2)))
        rx = max(14.0, float(at.get("w", 32.0)) * 0.7)
        ry = max(14.0, float(at.get("h", 32.0)) * 0.7)
        x0, y0, x1, y1 = cx - rx, cy - ry, cx + rx, cy + ry
    elif isinstance(at, (list, tuple)) and len(at) == 4:
        x0, y0, x1, y1 = [float(v) for v in at]
    elif isinstance(at, (list, tuple)) and len(at) == 3:
        cx, cy, r = [float(v) for v in at]
        r = max(10.0, r)
        x0, y0, x1, y1 = cx - r, cy - r, cx + r, cy + r
    elif isinstance(at, (list, tuple)) and len(at) == 2:
        cx, cy = float(at[0]), float(at[1])
        x0, y0, x1, y1 = cx - 32.0, cy - 32.0, cx + 32.0, cy + 32.0
    else:
        return img
    ix0, iy0 = max(0, int(round(x0))), max(0, int(round(y0)))
    ix1, iy1 = min(w, int(round(x1))), min(h, int(round(y1)))
    if ix1 - ix0 < 4 or iy1 - iy0 < 4:
        return img
    crop = img[iy0:iy1, ix0:ix1]
    side = max(crop.shape[:2])
    if side < 220:
        scale = 220.0 / float(side)
        crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return np.ascontiguousarray(crop[:, :, :3], dtype=np.uint8)


def tell(
    jev: Any,
    img: np.ndarray,
    task_prompt: str,
    question: str,
    options: Any = None,
    *,
    at: Any = None,
    timeout_s: float = 2.5,
) -> dict[str, Any]:
    """Ask the fast visual eye a yes/no or multiple-choice question on the screen or a zoomed crop `at` (~120 ms).

    - `options is None`: returns `{"answer": bool, "yes": bool, "p": float, "probs": dict, "ok": bool}`.
    - `options` is a list/tuple or dict: returns `{"answer": str | None, "p": float, "probs": dict, "ok": bool}`.
    """
    if jev is None or not getattr(jev, "available", True):
        return {"answer": None, "p": 0.0, "probs": {}, "ok": False}
    clean = _clean_task(task_prompt)
    state = {"context": clean} if clean else {}
    view = _crop_region(img, at) if at is not None else img
    import hashlib as _hl
    _tcache = getattr(jev, "_tp_tell_cache", None)
    if _tcache is None:
        _tcache = {}
        try:
            setattr(jev, "_tp_tell_cache", _tcache)
        except Exception:
            _tcache = None
    _okey = (
        tuple(sorted((str(k), str(v)) for k, v in options.items()))
        if isinstance(options, dict)
        else (tuple(str(o) for o in options) if options is not None else None)
    )
    _v3 = np.ascontiguousarray(view[:, :, :3] if view.ndim == 3 else view)
    _ph = _hl.sha256(memoryview(_v3).cast("B") if _v3.size else b"").digest()
    _ckey = (clean, str(question), _okey, view.shape, _ph)
    if _tcache is not None and _ckey in _tcache:
        _hit = _tcache[_ckey]
        return {**_hit, "probs": dict(_hit.get("probs") or {})}

    def _store_tell(res: dict[str, Any]) -> dict[str, Any]:
        if _tcache is not None and res.get("ok"):
            if len(_tcache) >= 128:
                _tcache.pop(next(iter(_tcache)), None)
            _tcache[_ckey] = {**res, "probs": dict(res.get("probs") or {})}
        return res

    images = {"screen": view}
    if options is None:
        r = jev.ask(state, {"q": {"type": "noul", "instructions": str(question)}}, images=images, timeout_s=float(timeout_s))
        a = (r.get("answers") or {}).get("q") or {}
        if not r.get("ok") or "noul" not in a:
            return {"answer": None, "yes": False, "p": 0.0, "probs": {}, "ok": False}
        p = float(a.get("noul", 0.5))
        return _store_tell({"answer": p > 0.5, "yes": p > 0.5, "p": round(p, 4), "probs": {"yes": round(p, 4), "no": round(1.0 - p, 4)}, "ok": True})

    if isinstance(options, dict):
        crit = {str(k): str(v) for k, v in options.items()}
    else:
        crit = {str(o): str(o) for o in options}
    if not crit:
        return {"answer": None, "p": 0.0, "probs": {}, "ok": False}
    r = jev.ask(
        state,
        {"q": {"type": "choice", "instructions": str(question), "criteria": crit}},
        images=images,
        timeout_s=float(timeout_s),
    )
    a = (r.get("answers") or {}).get("q") or {}
    if not r.get("ok") or not a:
        return {"answer": None, "p": 0.0, "probs": {}, "ok": False}
    choice = a.get("choice")
    probs = {str(k): round(float(v), 4) for k, v in (a.get("probabilities") or {}).items()}
    p = float(probs.get(str(choice), a.get("confidence", 0.0) or 0.0)) if choice is not None else 0.0
    return _store_tell({"answer": None if choice is None else str(choice), "p": round(p, 4), "probs": probs, "ok": True})


# ---- Direct Visual Comparison (`crop_thing`, `local_same`, `same`, `match`) --------------------


def crop_thing(img: np.ndarray | None, item: Any, *, pad: int | None = None) -> np.ndarray | None:
    """Return a tight RGB crop for `item` (already an `ndarray`, a `dict` with x/y/w/h, or a box/point tuple)."""
    if isinstance(item, np.ndarray):
        if item.ndim >= 2 and item.shape[0] >= 4 and item.shape[1] >= 4:
            return np.ascontiguousarray(item[:, :, :3] if item.ndim == 3 else np.repeat(item[:, :, None], 3, axis=2), dtype=np.uint8)
        return None
    if img is None:
        return None
    H, W = img.shape[:2]
    if isinstance(item, dict):
        cx = float(item.get("cx", item.get("x", W / 2.0)))
        cy = float(item.get("cy", item.get("y", H / 2.0)))
        bw = max(8.0, float(item.get("w", 28.0)))
        bh = max(8.0, float(item.get("h", 28.0)))
        p = int(pad) if pad is not None else max(3, min(8, int(round(0.18 * max(bw, bh)))))
        x0, y0, x1, y1 = cx - bw / 2.0 - p, cy - bh / 2.0 - p, cx + bw / 2.0 + p, cy + bh / 2.0 + p
    elif isinstance(item, (list, tuple)) and len(item) == 4:
        x0, y0, x1, y1 = [float(v) for v in item]
    elif isinstance(item, (list, tuple)) and len(item) == 3:
        cx, cy, r = float(item[0]), float(item[1]), max(8.0, float(item[2]))
        x0, y0, x1, y1 = cx - r, cy - r, cx + r, cy + r
    elif isinstance(item, (list, tuple)) and len(item) == 2:
        cx, cy = float(item[0]), float(item[1])
        x0, y0, x1, y1 = cx - 28.0, cy - 28.0, cx + 28.0, cy + 28.0
    else:
        return None
    ix0, iy0 = max(0, int(math.floor(x0))), max(0, int(math.floor(y0)))
    ix1, iy1 = min(W, int(math.ceil(x1))), min(H, int(math.ceil(y1)))
    if ix1 - ix0 < 4 or iy1 - iy0 < 4:
        return None
    return np.ascontiguousarray(img[iy0:iy1, ix0:ix1, :3], dtype=np.uint8)


def _item_center(item: Any) -> tuple[float, float] | None:
    if isinstance(item, dict):
        if "x" in item or "cx" in item:
            return float(item.get("cx", item.get("x", 0.0))), float(item.get("cy", item.get("y", 0.0)))
    elif isinstance(item, (list, tuple)):
        if len(item) == 4:
            return (float(item[0]) + float(item[2])) * 0.5, (float(item[1]) + float(item[3])) * 0.5
        if len(item) in (2, 3):
            return float(item[0]), float(item[1])
    return None


def _extract_fg(crop: np.ndarray, size: int = 64) -> tuple[np.ndarray, np.ndarray, float]:
    """Normalize a cropped item to `(size, size)` Lab + foreground mask, peeling striped backgrounds and border neighbors."""
    rgb = np.ascontiguousarray(crop[:, :, :3], dtype=np.uint8)
    H, W = rgb.shape[:2]
    lab_full = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)

    rim = np.concatenate([rgb[:2].reshape(-1, 3), rgb[-2:].reshape(-1, 3), rgb[:, :2].reshape(-1, 3), rgb[:, -2:].reshape(-1, 3)])
    bg = np.median(rim, axis=0).astype(np.float32)
    bg_lab = cv2.cvtColor(np.clip(bg, 0, 255).astype(np.uint8).reshape(1, 1, 3), cv2.COLOR_RGB2LAB).astype(np.float32).reshape(3)
    d_bg = np.linalg.norm(lab_full - bg_lab, axis=2)
    rim_d = np.concatenate([d_bg[:2].ravel(), d_bg[-2:].ravel(), d_bg[:, :2].ravel(), d_bg[:, -2:].ravel()])
    thr = max(10.0, min(18.0, float(np.median(rim_d)) + 7.0))
    fg = (d_bg > thr).astype(np.uint8)

    # Peel border-touching neighbor objects (e.g. an icon overlapping another sprite) without eroding the centered object.
    c_patch = lab_full[max(0, H // 2 - 2) : min(H, H // 2 + 3), max(0, W // 2 - 2) : min(W, W // 2 + 3)]
    c_lab = np.median(c_patch.reshape(-1, 3), axis=0)
    d_center = np.linalg.norm(lab_full - c_lab, axis=2)
    border_pts = (
        [(0, x) for x in range(W)]
        + [(H - 1, x) for x in range(W)]
        + [(y, 0) for y in range(1, H - 1)]
        + [(y, W - 1) for y in range(1, H - 1)]
    )
    tried: list[np.ndarray] = []
    peeled = np.zeros_like(fg)
    for by, bx in border_pts:
        if not fg[by, bx] or peeled[by, bx]:
            continue
        slab = lab_full[by, bx]
        if float(np.linalg.norm(slab - c_lab)) < 20.0:
            continue
        if any(float(np.linalg.norm(slab - t)) < 16.0 for t in tried):
            continue
        tried.append(slab)
        d_s = np.linalg.norm(lab_full - slab, axis=2)
        same_n = ((d_s < 24.0) & (d_s < d_center) & (fg > 0)).astype(np.uint8)
        _, L_c, _, _ = cv2.connectedComponentsWithStats(same_n, 4)
        blbl = int(L_c[by, bx])
        if blbl > 0 and int(L_c[H // 2, W // 2]) != blbl:
            reg = (L_c == blbl).astype(np.uint8)
            halo = cv2.dilate(reg, np.ones((5, 5), np.uint8)) & (d_center > 26.0).astype(np.uint8)
            peeled |= reg | halo
    if peeled.any():
        fg[peeled > 0] = 0

    pad = cv2.copyMakeBorder(fg, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=0)
    ff = pad.copy()
    cv2.floodFill(ff, None, (0, 0), 2)
    solid = (ff[1:-1, 1:-1] != 2).astype(np.uint8)
    n, L, st, cent = cv2.connectedComponentsWithStats(solid, 8)
    if n > 1:
        keep = np.zeros_like(solid)
        center_lbl = int(L[H // 2, W // 2])
        valid: list[tuple[int, int]] = []
        for i in range(1, n):
            x, y, w, h, area = st[i]
            touches_edge = x == 0 or y == 0 or x + w >= W or y + h >= H
            cx, cy = cent[i]
            near_center = abs(cx - W / 2.0) <= W * 0.34 and abs(cy - H / 2.0) <= H * 0.34
            if i == center_lbl or not touches_edge or near_center:
                valid.append((i, int(area)))
        if valid:
            max_a = max(a for _, a in valid)
            for i, area in valid:
                if area >= max(6, int(0.03 * max_a)):
                    keep[L == i] = 1
            solid = keep

    ys, xs = np.nonzero(solid)
    if len(xs) < 12:
        ri = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(ri, cv2.COLOR_RGB2LAB).astype(np.float32), np.ones((size, size), np.uint8), 1.0
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1
    side = max(y1 - y0, x1 - x0)
    scale = (size - 8) / float(max(1, side))
    nh, nw = max(1, int(round((y1 - y0) * scale))), max(1, int(round((x1 - x0) * scale)))
    ri = cv2.resize(rgb[y0:y1, x0:x1], (nw, nh), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR)
    rm = (cv2.resize(solid[y0:y1, x0:x1] * 255, (nw, nh), interpolation=cv2.INTER_AREA) > 127).astype(np.uint8)
    oy, ox = (size - nh) // 2, (size - nw) // 2
    out_i = np.zeros((size, size, 3), np.uint8)
    out_m = np.zeros((size, size), np.uint8)
    out_i[oy : oy + nh, ox : ox + nw] = ri
    out_m[oy : oy + nh, ox : ox + nw] = rm
    return cv2.cvtColor(out_i, cv2.COLOR_RGB2LAB).astype(np.float32), out_m, scale


def _lab_envelope_dist(la: np.ndarray, lb: np.ndarray, mb: np.ndarray, rad: int) -> np.ndarray:
    """Distance from each pixel of `la` to the local [min, max] Lab envelope of foreground `lb` within +-rad (AA-invariant)."""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rad + 1, 2 * rad + 1))
    m3 = (mb > 0)[:, :, None]
    mx = cv2.dilate(np.where(m3, lb, -1e4).astype(np.float32), k)
    mn = cv2.erode(np.where(m3, lb, 1e4).astype(np.float32), k)
    return np.linalg.norm(np.maximum(0.0, la - mx) + np.maximum(0.0, mn - la), axis=2)


def _dominant_body_lab(lab: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Median Lab color of foreground body pixels, preferring chromatic pixels so white/black overlay digits don't skew color."""
    fg = lab[mask > 0]
    if len(fg) < 10:
        return np.zeros(3, np.float32)
    chroma = np.hypot(fg[:, 1] - 128.0, fg[:, 2] - 128.0)
    use = fg[chroma >= 14.0] if int((chroma >= 14.0).sum()) >= max(16, int(0.18 * len(fg))) else fg
    return np.median(use, axis=0)


def local_same(crop_a: np.ndarray, crop_b: np.ndarray, *, exact: bool = True) -> float:
    """Fast (~2.4 ms) appearance similarity in `[0.0, 1.0]` across different sizes and backgrounds.

    `exact=True` checks silhouette + color + every interior mark/dot/stripe.
    `exact=False` checks silhouette + dominant body color while ignoring printed overlay digits/labels.
    """
    la, ma, sa = _extract_fg(crop_a)
    lb, mb, sb = _extract_fg(crop_b)
    best_iou, shift = 0.0, (0, 0)
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-2, -1, 0, 1, 2):
            ms = np.roll(np.roll(mb, dy, 0), dx, 1)
            iou = float(((ma > 0) & (ms > 0)).sum()) / max(1.0, float(((ma > 0) | (ms > 0)).sum()))
            if iou > best_iou:
                best_iou, shift = iou, (dy, dx)
    dy, dx = shift
    lb_s = np.roll(np.roll(lb, dy, 0), dx, 1)
    mb_s = np.roll(np.roll(mb, dy, 0), dx, 1)
    if not exact:
        col_d = float(np.linalg.norm(_dominant_body_lab(la, ma) - _dominant_body_lab(lb_s, mb_s)))
        p_iou = 1.0 if best_iou >= 0.86 else max(0.0, (best_iou - 0.74) / 0.12)
        p_col = 1.0 if col_d <= 10.0 else max(0.0, 1.0 - (col_d - 10.0) / 10.0)
        return round(float(p_iou * p_col), 4)
    max_sc = max(1.0, sa, sb)
    er = max(3, min(7, int(round(1.5 * max_sc)) * 2 + 1))
    inner = cv2.erode((ma & mb_s).astype(np.uint8), np.ones((er, er), np.uint8)) > 0
    if int(inner.sum()) < 20:
        inner = (ma & mb_s) > 0
    if int(inner.sum()) < 8:
        return 0.0

    rad = 4 if max_sc >= 1.8 else 3
    dtol = np.maximum(_lab_envelope_dist(la, lb_s, mb_s, rad), _lab_envelope_dist(lb_s, la, ma, rad))
    med_d = float(np.median(dtol[inner]))
    diff_m = ((dtol > 22.0) & inner).astype(np.uint8)
    nm, _, mst, _ = cv2.connectedComponentsWithStats(diff_m, 8)
    max_blob = int(mst[1:, 4].max()) if nm > 1 else 0
    diff_frac = float(diff_m.sum()) / float(inner.sum())

    ea = (ma > 0) ^ (cv2.erode(ma, np.ones((3, 3), np.uint8)) > 0)
    eb = (mb_s > 0) ^ (cv2.erode(mb_s, np.ones((3, 3), np.uint8)) > 0)
    if ea.any() and eb.any():
        dta = cv2.distanceTransform((~ea).astype(np.uint8), cv2.DIST_L2, 3)
        dtb = cv2.distanceTransform((~eb).astype(np.uint8), cv2.DIST_L2, 3)
        b_p95 = max(float(np.percentile(dtb[ea], 95)), float(np.percentile(dta[eb], 95)))
    else:
        b_p95 = 9.9

    p_iou = 1.0 if best_iou >= 0.90 else max(0.0, (best_iou - 0.80) / 0.10)
    p_bnd = 1.0 if b_p95 <= 2.3 else max(0.0, 1.0 - (b_p95 - 2.3) / 1.5)
    p_shape = 0.55 * p_iou + 0.45 * p_bnd if (best_iou >= 0.78 and b_p95 <= 4.0) else min(p_iou, p_bnd)
    p_col = 1.0 if med_d <= 6.0 else max(0.0, 1.0 - (med_d - 6.0) / 7.0)
    p_blob = 1.0 if max_blob <= 10 else max(0.0, 1.0 - (max_blob - 10) / 16.0)
    p_frac = 1.0 if diff_frac <= 0.035 else max(0.0, 1.0 - (diff_frac - 0.035) / 0.055)
    return round(float(p_shape * p_col * p_blob * p_frac), 4)


def _jev_confirm_same(jev: Any, crop_a: np.ndarray, crop_b: np.ndarray, *, timeout_s: float = 2.5) -> float | None:
    if jev is None or not getattr(jev, "available", True):
        return None
    aa = cv2.resize(crop_a[:, :, :3], (160, 160), interpolation=cv2.INTER_CUBIC)
    bb = cv2.resize(crop_b[:, :, :3], (160, 160), interpolation=cv2.INTER_CUBIC)
    r = jev.ask(
        {},
        {
            "q": {
                "type": "noul",
                "instructions": (
                    "Do `a` and `b` show the EXACT same item/icon "
                    "(same shape, orientation, color, and markings; ignore background and size)?"
                ),
            }
        },
        images={"a": aa, "b": bb},
        timeout_s=float(timeout_s),
    )
    ans = (r.get("answers") or {}).get("q") or {}
    if not r.get("ok") or "noul" not in ans:
        return None
    jp = float(ans.get("noul", 0.5))
    return 1.0 if jp >= 0.35 else (0.0 if jp <= 0.06 else jp / 0.35)


def same(
    a: Any,
    b: Any,
    img: np.ndarray | None = None,
    *,
    jev: Any = None,
    exact: bool = True,
    rotated: bool = False,
    fast: bool = False,
    timeout_s: float = 2.5,
) -> float:
    """Compare two items/crops directly without inventing labels (`>= 0.5` means match; `exact=False` ignores overlay numbers/labels; `rotated=True` matches SO(2) proper rotations while rejecting mirrors)."""
    pad_arg = 2 if rotated else None
    ca = crop_thing(img, a, pad=pad_arg)
    cb = crop_thing(img, b, pad=pad_arg)
    if ca is None or cb is None:
        return 0.0
    if rotated:
        import rot_match as _rot
        return _rot.local_same_rotated(ca, cb, exact=exact)
    p = local_same(ca, cb, exact=exact)
    if exact and (not fast) and 0.15 <= p <= 0.85:
        jp = _jev_confirm_same(jev, ca, cb, timeout_s=timeout_s)
        if jp is not None:
            p = round(0.45 * p + 0.55 * jp, 4)
    return p


def match(
    sample: Any,
    candidates: list[Any],
    img: np.ndarray | None = None,
    *,
    jev: Any = None,
    min_p: float = 0.5,
    exact: bool = True,
    rotated: bool = False,
    fast: bool = False,
    timeout_s: float = 2.5,
) -> tuple[Any, float]:
    """Find the single candidate in `candidates` that matches `sample` (`(best_item | None, score)`), skipping `sample` itself."""
    pad_arg = 2 if rotated else None
    cs = crop_thing(img, sample, pad=pad_arg)
    if cs is None or not candidates:
        return None, 0.0
    s_center = _item_center(sample)
    best_item: Any = None
    best_crop: np.ndarray | None = None
    best_p = 0.0
    for cand in candidates:
        if cand is sample:
            continue
        if s_center is not None:
            cc_pt = _item_center(cand)
            if cc_pt is not None and math.hypot(cc_pt[0] - s_center[0], cc_pt[1] - s_center[1]) < 6.0:
                continue
        cc = crop_thing(img, cand, pad=pad_arg)
        if cc is None:
            continue
        if rotated:
            import rot_match as _rot
            p = _rot.local_same_rotated(cs, cc, exact=exact)
        else:
            p = local_same(cs, cc, exact=exact)
        if p > best_p:
            best_p, best_item, best_crop = p, cand, cc
    if best_item is None:
        return None, 0.0
    if rotated and exact and best_p < 0.35:
        import rot_match as _rot
        if _rot.is_monochrome_disjoint(cs, [crop_thing(img, c, pad=pad_arg) for c in candidates if c is not sample]):
            for cand in candidates:
                if cand is sample:
                    continue
                if s_center is not None:
                    cc_pt = _item_center(cand)
                    if cc_pt is not None and math.hypot(cc_pt[0] - s_center[0], cc_pt[1] - s_center[1]) < 6.0:
                        continue
                cc = crop_thing(img, cand, pad=pad_arg)
                if cc is None:
                    continue
                p2 = _rot.local_same_rotated(cs, cc, exact=False)
                if p2 > best_p:
                    best_p, best_item, best_crop = p2, cand, cc
    if (not rotated) and exact and (not fast) and best_crop is not None and 0.20 <= best_p <= 0.85:
        jp = _jev_confirm_same(jev, cs, best_crop, timeout_s=timeout_s)
        if jp is not None:
            best_p = round(0.45 * best_p + 0.55 * jp, 4)
    return (best_item, best_p) if best_p >= float(min_p) else (None, best_p)


class GlanceGuard:
    """Never-Silent background clicker using The Line-Up (`which()`) while a slow LLM thinks.

    Uses `find_things` + `which` whenever discrete objects stand on the canvas (clicking dead center
    on the chosen tag instead of an imprecise bounding box), falling back to `glance` only when no
    discrete objects are segmented. Stops cleanly on `stop()` so input ownership never overlaps.
    """

    def __init__(
        self,
        browser: Any,
        jev: Any,
        task_prompt: str,
        *,
        min_p: float = 0.52,
        wait_change_s: float = 0.6,
        min_interval_s: float = 0.45,
        max_seconds: float = 45.0,
    ) -> None:
        self._b = browser
        self._jev = jev
        self._task = task_prompt
        self._min_p = float(min_p)
        self._wait_change_s = float(wait_change_s)
        self._min_interval_s = float(min_interval_s)
        self._max_seconds = float(max_seconds)
        self._stop = threading.Event()
        self._click_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self.looks = 0
        self.clicks = 0
        self.page_ended = False

    def start(self) -> GlanceGuard:
        if self._thread is not None:
            return self
        self._thread = threading.Thread(target=self._run, name="tp-glance-guard", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        with self._click_lock:
            pass
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None
        return {"looks": self.looks, "clicks": self.clicks, "page_ended": self.page_ended}

    def _run(self) -> None:
        deadline = time.monotonic() + self._max_seconds
        last_thumb: np.ndarray | None = None
        last_click_t = 0.0
        while not self._stop.is_set() and time.monotonic() < deadline:
            try:
                dom = self._b.sense_dom()
                if dom.get("page_ended"):
                    self.page_ended = True
                    return
                img, meta = self._b.sense_frame(canvas_direct=True)
            except Exception:
                self._stop.wait(0.08)
                continue
            now = time.monotonic()
            if last_thumb is not None and (
                (now - last_click_t) < self._min_interval_s
                or ((now - last_click_t) < self._wait_change_s and not canvas_changed(last_thumb, img))
            ):
                self._stop.wait(0.04)
                continue
            self.looks += 1
            items = find_things(img, most=24)
            hit: dict[str, Any] | None = None
            if items:
                picked, p = which(self._jev, img, self._task, GLANCE_DEFAULT, items, timeout_s=2.0)
                if picked is not None and p >= self._min_p:
                    hit = picked
            else:
                hit = glance(self._jev, img, self._task, min_p=max(0.65, self._min_p), timeout_s=2.0)
            if self._stop.is_set():
                return
            if hit is None:
                self._stop.wait(0.05)
                continue
            try:
                if self._b.sense_dom().get("page_ended"):
                    self.page_ended = True
                    return
            except Exception:
                self._stop.wait(0.05)
                continue
            with self._click_lock:
                if self._stop.is_set():
                    return
                px = float(meta.get("origin_x", 0.0)) + float(hit["x"]) * float(meta.get("scale_x", 1.0))
                py = float(meta.get("origin_y", 0.0)) + float(hit["y"]) * float(meta.get("scale_y", 1.0))
                try:
                    self._b.click(px, py)
                    self.clicks += 1
                    last_thumb = thumb(img)
                    last_click_t = time.monotonic()
                except Exception:
                    self._stop.wait(0.08)
