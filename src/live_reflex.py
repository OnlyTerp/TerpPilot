"""TerpPilot Live Reflex: AST-sandboxed high-Hz DOM + visual micro-program runtime & dual-model strategist.

100% general real-time interactive computer-use engine:
- System 2 (Strategist, e.g. Claude Opus 5.6): inspects the live DOM + screenshot + 2-frame motion
  diff, executes batched exploratory/direct actions, or deploys a short sandboxed Python reflex
  program `def run(api): ...` that watches the live page/canvas at 10-30 Hz with zero LLM latency.
- System 1 (Sandboxed Reflex Runtime + Fast Semantic Oracle): executes LLM-synthesized Python in an
  air-gapped AST-verified sandbox (NO filesystem, NO network, NO os/sys/subprocess/open; ONLY pure
  math/re/collections/heapq/numpy/PIL + the safe `api` surface). Supports both:
    1. Event-driven live web workflows (DOM polling, change detection, verified clicks/fills,
       cached sub-second semantic checks via `api.judge(...)`), and
    2. Continuous visual/canvas real-time control (`api.frame()`, `api.cv.*` pure-numpy blob/color/
       diff/grid/BFS/raycast primitives, low-latency key holds and canvas clicks).
- Clean escalation & self-correction: if a reflex throws, stalls, or encounters an unexpected state,
  all held keys are released immediately and control returns to System 2 with fresh DOM, screenshot,
  and reflex logs.
"""

from __future__ import annotations

import argparse
import ast
import base64
import collections
import functools
import heapq
import io
import itertools
import json
import math
import os
import re
import shutil
import signal
import statistics
import symtable
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

try:
    import cv2  # type: ignore[import-not-found]
except Exception:
    cv2 = None  # type: ignore[assignment]

from live_page import LiveBrowser, launch_isolated_chrome
import cortex as _cortex
import cortex_workflow as _workflow
import hyper_world as _hyper_world
import jev_system1 as _jev_s1
import lesson_evolution as _lesson_evolution
import sim_rehearsal as _rehearsal
import second_life as _second_life
import shadow_mpc as _shadow_mpc
import canvas_hud_ocr as _canvas_hud_ocr
import frame0_grounder as _frame0_grounder
import camera as _camera
import continuity as _continuity
import glance as _glance
import survival_cerebellum as _survival_cerebellum
import watch_metrics as _watch_metrics
import web_ghost as _web_ghost
import things as _things
import word_sight as _word_sight
import painted_counts as _painted_counts


# ---- AST-Verified Air-Gapped Sandbox -------------------------------------------------------------

ALLOWED_IMPORTS = frozenset(
    {
        "math",
        "random",
        "re",
        "time",
        "collections",
        "heapq",
        "itertools",
        "functools",
        "statistics",
        "json",
        "typing",
        "dataclasses",
        "copy",
        "numpy",
        "PIL",
        "PIL.Image",
    }
)

FORBIDDEN_CALLS = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "open",
        "input",
        "__import__",
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
        "dir",
        "breakpoint",
        "help",
        "memoryview",
    }
)


class SandboxViolation(ValueError):
    """Raised when synthesized reflex code attempts a forbidden import, builtin, or dunder access."""


def validate_reflex_ast(code: str, *, require_run: bool = True) -> ast.Module:
    """Strictly validate reflex Python source before compilation."""
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise SandboxViolation(f"SyntaxError in reflex code: {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if alias.name not in ALLOWED_IMPORTS and root not in ALLOWED_IMPORTS:
                    raise SandboxViolation(f"Forbidden import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            root = mod.split(".")[0]
            if node.level != 0 or (mod not in ALLOWED_IMPORTS and root not in ALLOWED_IMPORTS):
                raise SandboxViolation(f"Forbidden from-import: {mod}")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                raise SandboxViolation(f"Forbidden dunder attribute access: {node.attr}")
        elif isinstance(node, ast.Name):
            if node.id.startswith("__") and node.id not in ("__name__",):
                raise SandboxViolation(f"Forbidden dunder name: {node.id}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_CALLS:
                    raise SandboxViolation(f"Forbidden call: {node.func.id}")
                if node.func.id == "type" and len(node.args) > 1:
                    raise SandboxViolation("3-argument type() is forbidden")

    if require_run:
        has_run = any(isinstance(n, ast.FunctionDef) and n.name == "run" for n in tree.body)
        if not has_run:
            raise SandboxViolation("Reflex code must define a top-level `def run(api):` function.")
    return tree


SANDBOX_MODULES = (
    "np", "math", "re", "time", "collections", "heapq", "itertools", "functools", "statistics", "json", "Image", "VisionKit",
)


def undefined_names(code: str) -> list[str]:
    """Names the code would look up at run time that neither it nor the sandbox defines (crash on first use)."""
    top = symtable.symtable(code, "<plan>", "exec")
    known = set(SANDBOX_MODULES) | set(_make_safe_builtins(lambda *_a: None)) | {"__name__"}
    tables = [top]
    for table in tables:
        tables += table.get_children()
    for table in tables:
        for s in table.get_symbols():
            if (s.is_assigned() or s.is_imported() or s.is_namespace()) and (table is top or s.is_declared_global()):
                known.add(s.get_name())
    return sorted(
        {
            s.get_name()
            for table in tables
            for s in table.get_symbols()
            if s.is_referenced() and (table is top or s.is_global()) and s.get_name() not in known
        }
    )


def _safe_import(name: str, globals_: Any = None, locals_: Any = None, fromlist: Any = (), level: int = 0) -> Any:
    root = name.split(".")[0]
    if level != 0 or (name not in ALLOWED_IMPORTS and root not in ALLOWED_IMPORTS):
        raise SandboxViolation(f"Blocked runtime import: {name}")
    mod = __import__(name, globals_, locals_, fromlist, 0)
    return mod


def _make_safe_builtins(log_fn: Any) -> dict[str, Any]:
    return {
        "__import__": _safe_import,
        "abs": abs,
        "all": all,
        "any": any,
        "ascii": ascii,
        "bin": bin,
        "bool": bool,
        "bytearray": bytearray,
        "bytes": bytes,
        "callable": callable,
        "chr": chr,
        "complex": complex,
        "dict": dict,
        "divmod": divmod,
        "enumerate": enumerate,
        "filter": filter,
        "float": float,
        "format": format,
        "frozenset": frozenset,
        "hash": hash,
        "hex": hex,
        "id": id,
        "int": int,
        "isinstance": isinstance,
        "issubclass": issubclass,
        "iter": iter,
        "len": len,
        "list": list,
        "map": map,
        "max": max,
        "min": min,
        "next": next,
        "oct": oct,
        "ord": ord,
        "pow": pow,
        "print": lambda *a, **_k: log_fn(" ".join(str(x) for x in a)),
        "range": range,
        "repr": repr,
        "reversed": reversed,
        "round": round,
        "set": set,
        "slice": slice,
        "sorted": sorted,
        "str": str,
        "sum": sum,
        "tuple": tuple,
        "zip": zip,
        "Exception": Exception,
        "ValueError": ValueError,
        "TypeError": TypeError,
        "KeyError": KeyError,
        "IndexError": IndexError,
        "RuntimeError": RuntimeError,
        "StopIteration": StopIteration,
        "ZeroDivisionError": ZeroDivisionError,
        "AssertionError": AssertionError,
        "True": True,
        "False": False,
        "None": None,
    }


# ---- Pure-Numpy General Vision Toolkit (api.cv) --------------------------------------------------

class VisionKit:
    """Fast, general, pure-numpy pixel perception & 2D spatial helpers (zero task hardcoding)."""

    @staticmethod
    def color_mask(img: np.ndarray, rgb: tuple[int, int, int], tol: int = 25) -> np.ndarray:
        """Boolean (H, W) mask where |img - rgb| <= tol across all 3 RGB channels (L-inf)."""
        arr = np.asarray(img, dtype=np.int16)
        r, g, b = int(rgb[0]), int(rgb[1]), int(rgb[2])
        return (
            (np.abs(arr[:, :, 0] - r) <= tol)
            & (np.abs(arr[:, :, 1] - g) <= tol)
            & (np.abs(arr[:, :, 2] - b) <= tol)
        )

    @staticmethod
    def hsv_mask(
        img: np.ndarray,
        h_range: tuple[float, float] = (0.0, 360.0),
        s_min: float = 0.25,
        v_min: float = 0.25,
        s_max: float = 1.0,
        v_max: float = 1.0,
    ) -> np.ndarray:
        """Vectorized RGB->HSV threshold mask (h in [0, 360], s,v in [0, 1]). Wraps if h_low > h_high."""
        f = np.asarray(img, dtype=np.float32) / 255.0
        r, g, b = f[:, :, 0], f[:, :, 1], f[:, :, 2]
        mx = np.maximum(np.maximum(r, g), b)
        mn = np.minimum(np.minimum(r, g), b)
        diff = mx - mn
        v = mx
        s = np.where(mx > 1e-6, diff / np.maximum(mx, 1e-6), 0.0)
        h = np.zeros_like(mx)
        nz = diff > 1e-6
        rm = nz & (mx == r)
        gm = nz & (mx == g) & ~rm
        bm = nz & ~rm & ~gm
        h[rm] = (60.0 * ((g[rm] - b[rm]) / diff[rm])) % 360.0
        h[gm] = (60.0 * ((b[gm] - r[gm]) / diff[gm]) + 120.0) % 360.0
        h[bm] = (60.0 * ((r[bm] - g[bm]) / diff[bm]) + 240.0) % 360.0
        lo, hi = float(h_range[0]) % 360.0, float(h_range[1]) % 360.0
        if h_range[1] - h_range[0] >= 360.0:
            hm = np.ones_like(h, dtype=bool)
        elif lo <= hi:
            hm = (h >= lo) & (h <= hi)
        else:
            hm = (h >= lo) | (h <= hi)
        return hm & (s >= s_min) & (s <= s_max) & (v >= v_min) & (v <= v_max)

    @staticmethod
    def diff_mask(img1: np.ndarray, img2: np.ndarray, thresh: int = 22) -> np.ndarray:
        """Boolean (H, W) mask of pixels whose max channel delta exceeds `thresh` (shape-mismatch safe)."""
        a = np.asarray(img1)
        b = np.asarray(img2)
        if a.ndim != 3 or b.ndim != 3:
            raise ValueError(f"Expected 3D RGB frames, got {a.shape} vs {b.shape}")
        if a.shape[:2] != b.shape[:2]:
            th, tw = int(a.shape[0]), int(a.shape[1])
            if cv2 is not None:
                b = cv2.resize(b[:, :, :3].astype(np.uint8), (tw, th), interpolation=cv2.INTER_NEAREST)
            else:
                ys = np.linspace(0, max(0, b.shape[0] - 1), th).astype(np.int32)
                xs = np.linspace(0, max(0, b.shape[1] - 1), tw).astype(np.int32)
                b = b[np.ix_(ys, xs)]
        a16 = np.asarray(a[:, :, :3], dtype=np.int16)
        b16 = np.asarray(b[:, :, :3], dtype=np.int16)
        return np.max(np.abs(a16 - b16), axis=2) >= int(thresh)

    @staticmethod
    def blobs(
        mask: np.ndarray,
        *,
        min_area: int = 4,
        max_area: int = 500000,
        downsample: int = 1,
        max_blobs: int = 80,
    ) -> list[dict[str, Any]]:
        """Fast connected components (4-connected) returning sorted blob dicts (~0.3ms via OpenCV)."""
        m = np.asarray(mask, dtype=bool)
        ds = max(1, int(downsample))
        if ds > 1:
            m = m[::ds, ::ds]
        if not m.any():
            return []
        if cv2 is not None:
            num, _labels, stats, centroids = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4)
            out: list[dict[str, Any]] = []
            scale2 = ds * ds
            for i in range(1, num):
                area = int(stats[i, cv2.CC_STAT_AREA]) * scale2
                if min_area <= area <= max_area:
                    x0 = int(stats[i, cv2.CC_STAT_LEFT]) * ds
                    y0 = int(stats[i, cv2.CC_STAT_TOP]) * ds
                    w = int(stats[i, cv2.CC_STAT_WIDTH]) * ds
                    h = int(stats[i, cv2.CC_STAT_HEIGHT]) * ds
                    out.append(
                        {
                            "cx": round(float(centroids[i, 0]) * ds, 1),
                            "cy": round(float(centroids[i, 1]) * ds, 1),
                            "x": x0,
                            "y": y0,
                            "x0": x0,
                            "y0": y0,
                            "x1": x0 + w - 1,
                            "y1": y0 + h - 1,
                            "w": w,
                            "h": h,
                            "area": area,
                        }
                    )
            out.sort(key=lambda b: b["area"], reverse=True)
            return out[:max_blobs]
        ys, xs = np.nonzero(m)
        if ys.size == 0:
            return []
        H, W = m.shape
        visited = np.zeros((H, W), dtype=np.uint8)
        out = []
        for idx in range(ys.size):
            sy, sx = int(ys[idx]), int(xs[idx])
            if visited[sy, sx]:
                continue
            stack = [(sy, sx)]
            visited[sy, sx] = 1
            count = 0
            sum_x = 0
            sum_y = 0
            x0 = x1 = sx
            y0 = y1 = sy
            while stack:
                cy, cx = stack.pop()
                count += 1
                sum_x += cx
                sum_y += cy
                if cx < x0:
                    x0 = cx
                if cx > x1:
                    x1 = cx
                if cy < y0:
                    y0 = cy
                if cy > y1:
                    y1 = cy
                if cy > 0 and m[cy - 1, cx] and not visited[cy - 1, cx]:
                    visited[cy - 1, cx] = 1
                    stack.append((cy - 1, cx))
                if cy + 1 < H and m[cy + 1, cx] and not visited[cy + 1, cx]:
                    visited[cy + 1, cx] = 1
                    stack.append((cy + 1, cx))
                if cx > 0 and m[cy, cx - 1] and not visited[cy, cx - 1]:
                    visited[cy, cx - 1] = 1
                    stack.append((cy, cx - 1))
                if cx + 1 < W and m[cy, cx + 1] and not visited[cy, cx + 1]:
                    visited[cy, cx + 1] = 1
                    stack.append((cy, cx + 1))
            area = count * ds * ds
            if min_area <= area <= max_area:
                out.append(
                    {
                        "cx": round((sum_x / count) * ds, 1),
                        "cy": round((sum_y / count) * ds, 1),
                        "x": x0 * ds,
                        "y": y0 * ds,
                        "x0": x0 * ds,
                        "y0": y0 * ds,
                        "x1": (x1 + 1) * ds - 1,
                        "y1": (y1 + 1) * ds - 1,
                        "w": (x1 - x0 + 1) * ds,
                        "h": (y1 - y0 + 1) * ds,
                        "area": area,
                    }
                )
        out.sort(key=lambda b: b["area"], reverse=True)
        return out[:max_blobs]

    @classmethod
    def diff_blobs(
        cls, img1: np.ndarray, img2: np.ndarray, *, thresh: int = 22, min_area: int = 6, downsample: int = 2
    ) -> list[dict[str, Any]]:
        """Detect moving/changed objects between two frames with average new RGB (<0.2ms via native DLL)."""
        native_res = _cortex.native_diff_blobs(img1, img2, thresh=thresh, min_area=min_area, downsample=downsample)
        if native_res is not None:
            return native_res
        mask = cls.diff_mask(img1, img2, thresh=thresh)
        bs = cls.blobs(mask, min_area=min_area, downsample=downsample)
        for b in bs:
            patch = img2[b["y0"] : b["y1"] + 1, b["x0"] : b["x1"] + 1]
            subm = mask[b["y0"] : b["y1"] + 1, b["x0"] : b["x1"] + 1]
            if subm.any():
                rgb = patch[subm].mean(axis=0)
                b["rgb"] = [int(round(rgb[0])), int(round(rgb[1])), int(round(rgb[2]))]
        return bs

    @staticmethod
    def dominant_colors(img: np.ndarray, *, step: int = 4, quant: int = 16, top_k: int = 12) -> list[dict[str, Any]]:
        """Return top quantized RGB palette entries with fraction and bounding box."""
        sub = np.asarray(img[:: max(1, step), :: max(1, step), :3], dtype=np.uint8)
        q = max(1, int(quant))
        binned = (sub // q) * q + (q // 2)
        flat = binned.reshape(-1, 3)
        codes = (flat[:, 0].astype(np.int32) << 16) | (flat[:, 1].astype(np.int32) << 8) | flat[:, 2].astype(np.int32)
        uniq, counts = np.unique(codes, return_counts=True)
        order = np.argsort(-counts)[:top_k]
        total = max(1, flat.shape[0])
        out: list[dict[str, Any]] = []
        for idx in order:
            c = int(uniq[idx])
            cnt = int(counts[idx])
            r, g, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
            m = (binned[:, :, 0] == r) & (binned[:, :, 1] == g) & (binned[:, :, 2] == b)
            ys, xs = np.nonzero(m)
            bbox = (
                [int(xs.min() * step), int(ys.min() * step), int(xs.max() * step), int(ys.max() * step)]
                if ys.size
                else [0, 0, 0, 0]
            )
            out.append({"rgb": [r, g, b], "frac": round(cnt / total, 4), "bbox": bbox})
        return out

    @staticmethod
    def grid_stats(
        img: np.ndarray, rows: int, cols: int, bbox: tuple[int, int, int, int] | None = None
    ) -> dict[str, np.ndarray]:
        """Downsample `img` (or `bbox=(x0,y0,x1,y1)`) into `(rows, cols, 3)` mean RGB and std (<0.05ms native)."""
        native_res = _cortex.native_grid_stats(img, rows, cols, bbox)
        if native_res is not None:
            return native_res
        arr = np.asarray(img, dtype=np.float32)
        if bbox is not None:
            x0, y0, x1, y1 = [int(v) for v in bbox]
            arr = arr[y0:y1, x0:x1]
        H, W = arr.shape[:2]
        means = np.zeros((rows, cols, 3), dtype=np.float32)
        stds = np.zeros((rows, cols), dtype=np.float32)
        for r in range(rows):
            ry0 = int(round(r * H / rows))
            ry1 = max(ry0 + 1, int(round((r + 1) * H / rows)))
            for c in range(cols):
                cx0 = int(round(c * W / cols))
                cx1 = max(cx0 + 1, int(round((c + 1) * W / cols)))
                cell = arr[ry0:ry1, cx0:cx1]
                means[r, c] = cell.mean(axis=(0, 1))
                stds[r, c] = float(cell.std())
        return {"mean_rgb": means, "std": stds}

    @staticmethod
    def bfs_path(
        walkable: np.ndarray,
        start_rc: tuple[int, int],
        goal_rc: tuple[int, int],
        *,
        allow_goal_blocked: bool = True,
    ) -> list[tuple[int, int]]:
        """Shortest 4-connected path from start_rc to goal_rc on boolean 2D grid (<0.02ms native)."""
        native_res = _cortex.native_bfs_grid(walkable, start_rc, goal_rc, allow_goal_blocked=allow_goal_blocked)
        if native_res is not None:
            return native_res
        grid = np.asarray(walkable, dtype=bool)
        H, W = grid.shape
        sr, sc = int(start_rc[0]), int(start_rc[1])
        gr, gc = int(goal_rc[0]), int(goal_rc[1])
        if not (0 <= sr < H and 0 <= sc < W and 0 <= gr < H and 0 <= gc < W):
            return []
        if (sr, sc) == (gr, gc):
            return [(sr, sc)]
        q = collections.deque([(sr, sc)])
        parent: dict[tuple[int, int], tuple[int, int] | None] = {(sr, sc): None}
        while q:
            r, c = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if not (0 <= nr < H and 0 <= nc < W):
                    continue
                if (nr, nc) in parent:
                    continue
                if (nr, nc) == (gr, gc):
                    if allow_goal_blocked or grid[nr, nc]:
                        parent[(nr, nc)] = (r, c)
                        path = [(nr, nc)]
                        cur: tuple[int, int] | None = (r, c)
                        while cur is not None:
                            path.append(cur)
                            cur = parent[cur]
                        path.reverse()
                        return path
                elif grid[nr, nc]:
                    parent[(nr, nc)] = (r, c)
                    q.append((nr, nc))
        return []

    @staticmethod
    def raycast(
        blocked: np.ndarray,
        x0: float,
        y0: float,
        dx: float,
        dy: float,
        *,
        step: float = 2.0,
        max_steps: int = 800,
        bounce_x: tuple[float, float] | None = None,
        y_min: float = 0.0,
    ) -> dict[str, Any]:
        """2D raycast with optional left/right wall reflection until hitting a True cell in `blocked`."""
        grid = np.asarray(blocked, dtype=bool)
        H, W = grid.shape
        mag = math.hypot(dx, dy)
        if mag < 1e-9:
            return {"hit": False, "x": x0, "y": y0, "bounces": 0, "steps": 0}
        vx, vy = (dx / mag) * step, (dy / mag) * step
        x, y = float(x0), float(y0)
        bounces = 0
        for s in range(1, int(max_steps) + 1):
            x += vx
            y += vy
            if bounce_x is not None:
                lo, hi = float(bounce_x[0]), float(bounce_x[1])
                if x < lo:
                    x = lo + (lo - x)
                    vx = -vx
                    bounces += 1
                elif x > hi:
                    x = hi - (x - hi)
                    vx = -vx
                    bounces += 1
            if y < y_min:
                return {"hit": True, "reason": "top", "x": x, "y": y_min, "bounces": bounces, "steps": s}
            ix, iy = int(round(x)), int(round(y))
            if 0 <= iy < H and 0 <= ix < W:
                if grid[iy, ix]:
                    return {"hit": True, "reason": "obstacle", "x": x, "y": y, "bounces": bounces, "steps": s}
            else:
                return {"hit": False, "reason": "oob", "x": x, "y": y, "bounces": bounces, "steps": s}
        return {"hit": False, "reason": "max_steps", "x": x, "y": y, "bounces": bounces, "steps": max_steps}

    @staticmethod
    def find_template(img: np.ndarray, patch: np.ndarray, *, step: int = 2) -> dict[str, Any]:
        """Fast template match returning best (x, y, cx, cy, score) where score in [0, 1] (<1ms via OpenCV)."""
        a_u8 = np.asarray(img, dtype=np.uint8)
        p_u8 = np.asarray(patch, dtype=np.uint8)
        H, W = a_u8.shape[:2]
        ph, pw = p_u8.shape[:2]
        if ph > H or pw > W or ph == 0 or pw == 0:
            return {"ok": False, "x": 0, "y": 0, "cx": 0.0, "cy": 0.0, "score": 0.0}
        if cv2 is not None:
            res = cv2.matchTemplate(a_u8, p_u8, cv2.TM_CCOEFF_NORMED)
            _min_v, max_v, _min_l, max_l = cv2.minMaxLoc(res)
            bx, by = int(max_l[0]), int(max_l[1])
            return {"ok": True, "x": bx, "y": by, "cx": bx + pw / 2.0, "cy": by + ph / 2.0, "score": round(max(0.0, float(max_v)), 4)}
        a = a_u8.astype(np.int16)
        p = p_u8.astype(np.int16)
        best_err = 1e18
        bx, by = 0, 0
        st = max(1, int(step))
        for y in range(0, H - ph + 1, st):
            for x in range(0, W - pw + 1, st):
                err = float(np.abs(a[y : y + ph, x : x + pw] - p).mean())
                if err < best_err:
                    best_err = err
                    bx, by = x, y
        return {"ok": True, "x": bx, "y": by, "cx": bx + pw / 2.0, "cy": by + ph / 2.0, "score": round(max(0.0, 1.0 - best_err / 255.0), 4)}

    @staticmethod
    def find_all_templates(
        img: np.ndarray,
        patch: np.ndarray,
        *,
        thresh: float = 0.78,
        nms_dist: int = 10,
        max_hits: int = 60,
    ) -> list[dict[str, Any]]:
        """Return all non-overlapping matches of `patch` inside `img` sorted by score descending."""
        a_u8 = np.asarray(img, dtype=np.uint8)
        p_u8 = np.asarray(patch, dtype=np.uint8)
        H, W = a_u8.shape[:2]
        ph, pw = p_u8.shape[:2]
        if ph > H or pw > W or ph == 0 or pw == 0 or cv2 is None:
            return []
        res = cv2.matchTemplate(a_u8, p_u8, cv2.TM_CCOEFF_NORMED)
        ys, xs = np.nonzero(res >= float(thresh))
        if ys.size == 0:
            return []
        scores = res[ys, xs]
        order = np.argsort(-scores)
        hits: list[dict[str, Any]] = []
        d2 = float(max(1, nms_dist)) ** 2
        for idx in order:
            x, y, sc = int(xs[idx]), int(ys[idx]), float(scores[idx])
            if any((x - h["x"]) ** 2 + (y - h["y"]) ** 2 < d2 for h in hits):
                continue
            hits.append({"x": x, "y": y, "cx": x + pw / 2.0, "cy": y + ph / 2.0, "score": round(sc, 4)})
            if len(hits) >= max_hits:
                break
        return hits

    @staticmethod
    def bbox_diff(img1: np.ndarray, img2: np.ndarray, bbox: tuple[int, int, int, int]) -> float:
        """Mean absolute pixel difference inside `(x0, y0, x1, y1)` for instant HUD/action verification."""
        x0, y0, x1, y1 = [int(v) for v in bbox]
        c1 = np.asarray(img1[y0:y1, x0:x1], dtype=np.int16)
        c2 = np.asarray(img2[y0:y1, x0:x1], dtype=np.int16)
        if c1.size == 0 or c1.shape != c2.shape:
            return 0.0
        return float(np.abs(c1 - c2).mean())

    @staticmethod
    def tracker(*, max_dist: float = 65.0, ema: float = 0.55, max_missed: int = 4) -> _cortex.SpriteTracker:
        """Create a persistent multi-object ID + smoothed velocity tracker with lead-target prediction."""
        return _cortex.SpriteTracker(max_dist=max_dist, ema=ema, max_missed=max_missed)

    auto_grid = staticmethod(_cortex.auto_grid)
    find_angle = staticmethod(_cortex.find_angle)
    hsv_palette = staticmethod(_cortex.hsv_palette)
    raycast_sweep = staticmethod(_cortex.native_raycast_sweep)
    pixel_hash = staticmethod(_cortex.pixel_hash_roi)

    @classmethod
    def color_blobs(
        cls,
        img: np.ndarray,
        rgb: tuple[int, int, int],
        *,
        tol: int = 25,
        min_area: int = 6,
        downsample: int = 1,
        max_blobs: int = 80,
    ) -> list[dict[str, Any]]:
        """Fused RGB color mask + 4-connected blob extraction in one pass (<0.12 ms native)."""
        native_res = _cortex.native_color_blobs(img, rgb, tol=tol, min_area=min_area, downsample=downsample, max_blobs=max_blobs)
        if native_res is not None:
            return native_res
        return cls.blobs(cls.color_mask(img, rgb, tol=tol), min_area=min_area, downsample=downsample, max_blobs=max_blobs)


# ---- OpenAI-Compatible Multi-Model Client + Exact Usage Accounting -------------------------------

class ModelClient:
    """Thin OpenAI-compatible HTTP client (OpenRouter / Anthropic proxy / custom base URL)."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        usage_file: Path | None = None,
    ) -> None:
        self.base_url = (
            base_url
            or os.environ.get("TERPPILOT_LIVE_BASE_URL")
            or os.environ.get("OPENROUTER_BASE_URL")
            or "https://openrouter.ai/api/v1"
        ).rstrip("/")
        self.api_key = (
            api_key
            or os.environ.get("TERPPILOT_LIVE_API_KEY")
            or os.environ.get("OPENROUTER_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
            or ""
        )
        self.usage_file = Path(usage_file) if usage_file else None
        self.total_cost_usd = 0.0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.calls = 0
        self._lock = threading.Lock()

    def _record_usage(self, model: str, usage: dict[str, Any] | None) -> None:
        if not isinstance(usage, dict):
            return
        in_tok = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        out_tok = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or usage.get("cached_input_tokens") or 0)
        cost = usage.get("cost")
        if cost is None:
            cost = (usage.get("cost_details") or {}).get("upstream_inference_cost")
        with self._lock:
            self.calls += 1
            self.total_input_tokens += in_tok
            self.total_output_tokens += out_tok
            if isinstance(cost, (int, float)):
                self.total_cost_usd += float(cost)
            if self.usage_file is not None:
                self.usage_file.parent.mkdir(parents=True, exist_ok=True)
                usage_obj: dict[str, Any] = {
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "cached_input_tokens": cached,
                }
                if isinstance(cost, (int, float)):
                    usage_obj["cost"] = round(float(cost), 8)
                rec: dict[str, Any] = {"model": model, "usage": usage_obj}
                if isinstance(cost, (int, float)):
                    rec["cost"] = round(float(cost), 8)
                with self.usage_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")

    def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
        max_tokens: int = 2400,
        temperature: float = 0.0,
        reasoning: dict[str, Any] | None = None,
        timeout: float = 60.0,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
        }
        if tools:
            body["tools"] = tools
            if tool_choice is not None:
                body["tool_choice"] = tool_choice
        if reasoning is not None:
            body["reasoning"] = reasoning
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/OnlyTerp/TerpPilot",
            "X-Title": "TerpPilot Live Reflex",
        }
        last_err: Exception | None = None
        for attempt in range(3):
            req = urllib.request.Request(
                f"{self.base_url}/chat/completions",
                data=json.dumps(body).encode("utf-8"),
                headers=headers,
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                self._record_usage(data.get("model") or model, data.get("usage"))
                return data
            except urllib.error.HTTPError as exc:
                err_txt = exc.read().decode("utf-8", errors="ignore")[:300]
                last_err = RuntimeError(f"HTTP {exc.code} from {model}: {err_txt}")
                if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(0.8 * (attempt + 1))
                    continue
                raise last_err from exc
            except Exception as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(0.6 * (attempt + 1))
                    continue
                raise
        raise last_err or RuntimeError("Model request failed")


def _find_claude_cli() -> str:
    env_bin = os.environ.get("TERPPILOT_CLAUDE_BIN")
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    if sys.platform == "win32":
        # Prefer native claude.exe directly so cmd.exe never truncates multi-line --system-prompt args.
        native = Path(os.path.expandvars(r"%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe"))
        if native.is_file():
            return str(native)
        cmd_hit = shutil.which("claude.cmd")
        if cmd_hit:
            cand = Path(cmd_hit).parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
            if cand.is_file():
                return str(cand)
    for name in ("claude", "claude.cmd"):
        hit = shutil.which(name)
        if hit:
            return hit
    raise FileNotFoundError("Could not find `claude` CLI on PATH.")


def _extract_json_object(text: str) -> dict[str, Any] | None:
    """Parse a JSON object from raw model output (tolerates markdown fences or surrounding prose)."""
    s = (text or "").strip()
    if not s:
        return None
    # Try fenced json block first
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", s, re.S)
    cand = m.group(1) if m else s
    try:
        obj = json.loads(cand)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    # Fallback: scan for outermost balanced {...}
    start = s.find("{")
    if start < 0:
        return None
    depth = 0
    in_str = False
    esc = False
    for idx in range(start, len(s)):
        ch = s[idx]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(s[start : idx + 1])
                        if isinstance(obj, dict):
                            return obj
                    except Exception:
                        return None
    return None


HEDGE_S = 7.5


def _end_process(p: subprocess.Popen[str]) -> None:
    for step in (p.kill, getattr(p.stdin, "close", None), getattr(p.stdout, "close", None), lambda: p.wait(timeout=2)):
        try:
            if step is not None:
                step()
        except Exception:
            pass


class _Turn:
    """One question to one CLI process, read on its own thread. Whoever speaks first has the `floor`, the other is not heard."""

    def __init__(self, proc: subprocess.Popen[str], text: str, image: dict[str, Any] | None, on_delta: Any, floor: list[_Turn]) -> None:
        self.proc, self.on_delta, self.floor = proc, on_delta, floor
        self.over = threading.Event()
        self.result: dict[str, Any] = {}
        self.error: Exception | None = None
        self.active = time.monotonic()
        content = [{"type": "text", "text": text}] + ([image] if image else [])
        assert proc.stdin is not None
        proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n")
        proc.stdin.flush()
        threading.Thread(target=self._read, name="claude-turn", daemon=True).start()

    def _read(self) -> None:
        try:
            assert self.proc.stdout is not None
            for line in self.proc.stdout:
                self.active = time.monotonic()
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                if ev.get("type") not in ("stream_event", "result"):
                    continue
                if not self.floor:
                    self.floor.append(self)
                if self.floor[0] is not self:
                    return
                if ev["type"] == "result":
                    self.result = ev
                    return
                delta = (ev.get("event") or {}).get("delta") or {}
                if self.on_delta is not None and delta.get("type") == "text_delta" and delta.get("text"):
                    try:
                        self.on_delta(delta["text"])
                    except Exception:
                        pass
        except Exception as exc:
            self.error = exc
        finally:
            self.over.set()


class ClaudeStreamSession:
    """Warm persistent `claude -p --input-format stream-json --output-format stream-json` session.

    Keeps the CLI process warm across turns (~1.0s/turn), accepts native base64 JPEG images,
    uses the signed-in Claude subscription with zero OpenRouter credits needed, and logs exact
    per-turn token usage and USD cost to `usage_file`.
    """

    def __init__(
        self,
        *,
        model: str,
        system_prompt: str,
        effort: str = "medium",
        usage_file: Path | None = None,
        shared_stats: ModelClient | None = None,
    ) -> None:
        self.model = model
        self.system_prompt = system_prompt
        self.effort = effort
        self.usage_file = Path(usage_file) if usage_file else None
        self.shared_stats = shared_stats
        self._relay_url = (os.environ.get("TERPPILOT_BRAIN_RELAY") or "").strip().rstrip("/")
        self._relay_sid: str | None = None
        self._proc: subprocess.Popen[str] | None = None
        self._lock = threading.RLock()
        self._cum_cost = 0.0
        self._said: list[tuple[str, str]] = []  # the conversation, for a process that has to take over
        self._heard = 0  # how much of it the running process was part of
        # Opus-style "anthropic/claude-opus-5.6" -> "claude-opus-5-6"
        self._cli_model = self.model.split("/")[-1].replace(".", "-")
        self._start()

    def _start(self) -> None:
        if self._relay_url:
            req = urllib.request.Request(
                f"{self._relay_url}/claude/session",
                data=json.dumps({
                    "model": self._cli_model,
                    "system_prompt": self.system_prompt,
                    "effort": self.effort,
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            self._relay_sid = str(data["session_id"])
            return
        self._proc, self._cum_cost, self._heard = self._spawn(), 0.0, 0

    def _spawn(self) -> subprocess.Popen[str]:
        cmd = [
            _find_claude_cli(),
            "-p",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--verbose",
            "--include-partial-messages",
            "--model",
            self._cli_model,
            "--tools",
            "",
            "--no-session-persistence",
            "--setting-sources",
            "",
            "--system-prompt",
            self.system_prompt,
        ]
        if self.effort:
            cmd.extend(["--effort", self.effort])
        return subprocess.Popen(
            cmd,
            # The CLI writes its working folder into the prompt, and that line alone can turn a plan around.
            # One folder that says nothing about the task keeps every run the same.
            cwd=Path.home().anchor,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

    def close(self) -> None:
        with self._lock:
            if self._relay_url and self._relay_sid:
                sid = self._relay_sid
                self._relay_sid = None
                try:
                    req = urllib.request.Request(
                        f"{self._relay_url}/claude/close",
                        data=json.dumps({"session_id": sid}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    urllib.request.urlopen(req, timeout=3.0).close()
                except Exception:
                    pass
            p, self._proc = self._proc, None
            if p is not None:
                _end_process(p)

    def _with_past(self, text: str, heard: int) -> str:
        """`text`, after what was said before for a process that was not there."""
        past = self._said[heard:][-8:]
        if not past:
            return text
        told = "\n\n".join(f"[host]\n{q}\n\n[you]\n{a}" for q, a in past)
        return f"THE CONVERSATION SO FAR (pictures left out):\n{told[-60000:]}\n\n[host, now]\n{text}"

    def _ask_via_relay(
        self,
        text: str,
        *,
        image_b64: str | None = None,
        media_type: str = "image/jpeg",
        timeout: float = 65.0,
        on_delta: Any = None,
    ) -> str:
        if not self._relay_sid:
            self._start()
        body = {
            "session_id": self._relay_sid,
            "text": text,
            "image_b64": image_b64,
            "media_type": media_type,
            "timeout": float(timeout),
        }
        ep = "/claude/ask_stream" if on_delta is not None else "/claude/ask"
        req = urllib.request.Request(
            f"{self._relay_url}{ep}",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        out_text = ""
        usage: dict[str, Any] = {}
        with urllib.request.urlopen(req, timeout=float(timeout) + 5.0) as resp:
            if on_delta is not None:
                for raw_line in resp:
                    ln = raw_line.decode("utf-8", errors="ignore").strip()
                    if not ln:
                        continue
                    try:
                        ev = json.loads(ln)
                    except Exception:
                        continue
                    et = ev.get("type")
                    if et == "delta":
                        chunk = ev.get("text") or ""
                        if chunk:
                            try:
                                on_delta(chunk)
                            except Exception:
                                pass
                    elif et == "done":
                        out_text = str(ev.get("text") or "")
                        usage = ev.get("usage") or {}
                    elif et == "error":
                        emsg = str(ev.get("error") or "relay_error")
                        if "timed out" in emsg.lower() or "timeout" in emsg.lower():
                            raise TimeoutError(emsg)
                        raise RuntimeError(emsg)
            else:
                data = json.loads(resp.read().decode("utf-8"))
                if not data.get("ok"):
                    emsg = str(data.get("error") or "relay_error")
                    if "timed out" in emsg.lower() or "timeout" in emsg.lower():
                        raise TimeoutError(emsg)
                    raise RuntimeError(emsg)
                out_text = str(data.get("text") or "")
                usage = data.get("usage") or {}

        if self.shared_stats is not None and usage:
            rec_fn = getattr(self.shared_stats, "record", None)
            if callable(rec_fn):
                rec_fn(
                    model=str(usage.get("model") or self._cli_model),
                    effort=str(usage.get("effort") or self.effort) or None,
                    input_tokens=int(usage.get("input_tokens") or 0),
                    output_tokens=int(usage.get("output_tokens") or 0),
                    cost_usd=float(usage.get("cost_usd") or 0.0),
                )
            else:
                self.shared_stats._record_usage(
                    self._cli_model,
                    {
                        "input_tokens": int(usage.get("input_tokens") or 0),
                        "output_tokens": int(usage.get("output_tokens") or 0),
                        "cost": float(usage.get("cost_usd") or 0.0),
                    },
                )
        return out_text

    def ask(
        self,
        text: str,
        *,
        image_b64: str | None = None,
        media_type: str = "image/jpeg",
        timeout: float = 65.0,
        on_delta: Any = None,
    ) -> str:
        with self._lock:
            if self._relay_url:
                return self._ask_via_relay(
                    text,
                    image_b64=image_b64,
                    media_type=media_type,
                    timeout=timeout,
                    on_delta=on_delta,
                )
            if self._proc is None or self._proc.poll() is not None:
                self._start()
            assert self._proc is not None
            image = {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_b64}} if image_b64 else None
            began = time.monotonic()
            idle_limit = min(float(timeout), 24.0)
            floor: list[_Turn] = []
            turns = [_Turn(self._proc, self._with_past(text, self._heard), image, on_delta, floor)]
            while not (floor and floor[0].over.is_set()):
                now_w = time.monotonic()
                if not floor and len(turns) == 1 and (now_w - began >= HEDGE_S or turns[0].over.is_set()):
                    # Answers start within about 7 s or hang for 20 and more: ask once more and take whoever speaks first.
                    turns.append(_Turn(self._spawn(), self._with_past(text, 0), image, on_delta, floor))
                alive = floor[:1] or [t for t in turns if not t.over.is_set()]
                if now_w - began >= float(timeout) or not any(now_w - t.active < idle_limit for t in alive):
                    break
                alive[0].over.wait(0.05)
            speaker = floor[0] if floor else None
            for t in turns:
                if t is not speaker:
                    _end_process(t.proc)
            self._proc = speaker.proc if speaker else None
            if speaker is None or not speaker.over.is_set():
                self.close()
                raise TimeoutError(f"Claude CLI turn timed out after {time.monotonic() - began:.1f}s")
            if speaker is not turns[0]:
                self._cum_cost = 0.0
            if not speaker.result:
                self.close()
                raise speaker.error or RuntimeError("Claude CLI ended stream without a result event")
            result_box = speaker.result
            self._said.append((text, str(result_box.get("result") or "")))
            self._heard = len(self._said)

            usage = result_box.get("usage") or {}
            in_tok = int(usage.get("input_tokens") or 0) + int(usage.get("cache_creation_input_tokens") or 0)
            cached = int(usage.get("cache_read_input_tokens") or 0)
            out_tok = int(usage.get("output_tokens") or 0)
            in_tok += (in_tok + cached) * (len(turns) - 1)  # the silent one was sent the question too
            cum_cost = float(result_box.get("total_cost_usd") or 0.0)
            delta_cost = max(0.0, cum_cost - self._cum_cost)
            self._cum_cost = max(self._cum_cost, cum_cost)

            if self.shared_stats is not None:
                self.shared_stats._record_usage(
                    self._cli_model,
                    {
                        "input_tokens": in_tok + cached,
                        "output_tokens": out_tok,
                        "cached_input_tokens": cached,
                        "cost": delta_cost,
                    },
                )
            elif self.usage_file is not None:
                self.usage_file.parent.mkdir(parents=True, exist_ok=True)
                rec = {
                    "model": self._cli_model,
                    "usage": {
                        "input_tokens": in_tok + cached,
                        "output_tokens": out_tok,
                        "cached_input_tokens": cached,
                        "cost": round(delta_cost, 8),
                    },
                    "cost": round(delta_cost, 8),
                }
                with self.usage_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")

            return str(result_box.get("result") or "")


# ---- Sandboxed Reflex API Exposed to Synthesized Scripts -----------------------------------------

class _ReflexExit(Exception):
    def __init__(self, status: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason


class ReflexAPI:
    """Safe, bounded surface exposed as `api` inside LLM-synthesized `def run(api):` scripts."""

    def __init__(
        self,
        browser: LiveBrowser,
        client: ModelClient | None,
        fast_model: str,
        *,
        deadline: float,
        stop_event: threading.Event,
        judge_cache: dict[str, str],
        fast_fn: Any = None,
        script_source: str = "",
        auto_escalate_new_buttons: bool = False,
        initial_dom: dict[str, Any] | None = None,
        signal_fn: Any = None,
        world: _hyper_world.HyperWorld | None = None,
        jev: _jev_s1.JevSystemOne | None = None,
        theories_file: Path | str | None = None,
        sight: _word_sight.WordSight | None = None,
        painted: _painted_counts.PaintedCounts | None = None,
        camera: _camera.Camera | None = None,
        task_prompt: str = "",
        glance_rescue: bool = False,
    ) -> None:
        self._camera = camera
        self._task_prompt = task_prompt
        self._glance_rescue = bool(glance_rescue)
        self._rescue_start_t = time.monotonic()
        self._rescue_delay_s = 0.0
        self._mouse_held = False
        self._keys_held: set[str] = set()
        self._lineup = _glance.LineupTracker()
        self._follower: _continuity.Tracker | None = None
        self._last_plan_action_t = time.monotonic()
        self._last_rescue_t = 0.0
        self._rescue_thumb: np.ndarray | None = None
        self.frames_taken = 0
        self._sight = sight
        self._unnamed: _word_sight.Unnamed | None = None
        self.seen: dict[str, dict[str, Any] | None] = sight.seen if sight is not None else {}
        self._painted = painted
        self.counts: dict[str, int | None] = painted.counts if painted is not None else {}
        self._b = browser
        self._client = client
        self._fast_model = fast_model
        self._fast_fn = fast_fn
        self._deadline = deadline
        self._stop = stop_event
        self._judge_cache = judge_cache
        self._script_low = (script_source or "").lower()
        self._auto_escalate_new_buttons = auto_escalate_new_buttons
        self._signal_fn = signal_fn
        self.world: _hyper_world.HyperWorld = world if world is not None else _hyper_world.HyperWorld()
        self.jev: _jev_s1.JevSystemOne = jev if jev is not None else _jev_s1.JevSystemOne(shared_stats=client)
        self._theories_file: Path | None = Path(theories_file) if theories_file else None
        self._second_life = _second_life.SecondLifeExecutor(browser)
        self.last_debug_b64: str | None = None
        # Anchor baseline to the last DOM the Strategist actually saw so events arriving
        # during Strategist think-time NEVER fall into a Think-Gap Blind Spot!
        self.prev_dom: dict[str, Any] = initial_dom or {}
        if initial_dom:
            self._baseline_url: str | None = initial_dom.get("url") or ""
            self._baseline_buttons: set[str] | None = {
                (el.get("name") or el.get("text") or "").strip().lower()
                for el in (initial_dom.get("elements") or [])
                if not el.get("disabled")
                and (el.get("role") in ("button", "menuitem") or el.get("tag") == "button")
                and (el.get("name") or el.get("text") or "").strip()
            }
        else:
            self._baseline_url = None
            self._baseline_buttons = None
        self._t0 = time.monotonic()
        self.cv = VisionKit
        self.logs: list[str] = []
        self._actions_taken = 0
        self._judge_calls = 0

    def _check(self) -> None:
        if self._stop.is_set():
            raise _ReflexExit("stopped", "external_stop")
        if time.monotonic() >= self._deadline:
            raise _ReflexExit("timeout", "reflex_max_seconds_reached")

    @property
    def actions_taken(self) -> int:
        return self._actions_taken

    @actions_taken.setter
    def actions_taken(self, value: int) -> None:
        if value > self._actions_taken:
            self._last_plan_action_t = time.monotonic()
        self._actions_taken = int(value)

    @property
    def elapsed_s(self) -> float:
        return round(time.monotonic() - self._t0, 3)

    @property
    def remaining_s(self) -> float:
        return round(max(0.0, self._deadline - time.monotonic()), 3)

    def log(self, msg: Any) -> None:
        line = f"[{self.elapsed_s:5.2f}s] {str(msg)[:600]}"
        self.logs.append(line)
        if len(self.logs) > 80:
            self.logs = self.logs[-80:]

    def sleep(self, ms: float) -> None:
        end = min(self._deadline, time.monotonic() + max(0.0, float(ms)) / 1000.0)
        while time.monotonic() < end:
            if self._stop.is_set():
                raise _ReflexExit("stopped", "external_stop")
            time.sleep(min(0.05, max(0.0, end - time.monotonic())))
        self._check()

    def dom(self) -> dict[str, Any]:
        self._check()
        d = self._b.sense_dom()
        if d.get("page_ended"):
            raise _ReflexExit("page_ended", "page_reported_task_ended")
        return d

    def find(
        self,
        dom: dict[str, Any] | None = None,
        *,
        text: str | None = None,
        role: str | None = None,
        tag: str | None = None,
        near: str | None = None,
        enabled_only: bool = True,
        in_modal: bool | None = None,
    ) -> list[dict[str, Any]]:
        """Filter interactive elements from `dom` (fetches fresh DOM if omitted)."""
        snap = dom if dom is not None else self.dom()
        els = snap.get("elements") or []
        t_re = re.compile(text, re.I) if text else None
        n_re = re.compile(near, re.I) if near else None
        out: list[dict[str, Any]] = []
        for el in els:
            if enabled_only and el.get("disabled"):
                continue
            if role and (el.get("role") or "").lower() != role.lower():
                continue
            if tag and (el.get("tag") or "").lower() != tag.lower():
                continue
            if in_modal is not None and bool(el.get("in_modal")) != bool(in_modal):
                continue
            if t_re:
                nm = str(el.get("name") or "")
                tx = str(el.get("text") or "")
                vl = str(el.get("value") or "")
                if not (t_re.search(nm) or t_re.search(tx) or t_re.search(vl) or t_re.search(f"{nm} {tx} {vl}")):
                    continue
            if n_re:
                ctx = f"{el.get('ctx', '')} {el.get('name', '')} {el.get('text', '')}"
                if not n_re.search(ctx):
                    continue
            out.append(el)
        return out

    def first(
        self,
        dom: dict[str, Any] | None = None,
        *,
        text: str | None = None,
        role: str | None = None,
        tag: str | None = None,
        near: str | None = None,
        enabled_only: bool = True,
        in_modal: bool | None = None,
    ) -> dict[str, Any] | None:
        """Safe first matching element from `find()` — returns None instead of throwing IndexError."""
        hits = self.find(dom, text=text, role=role, tag=tag, near=near, enabled_only=enabled_only, in_modal=in_modal)
        return hits[0] if hits else None

    def click_text(
        self,
        pattern: str,
        *,
        role: str | None = None,
        near: str | None = None,
        in_modal: bool | None = None,
        dom: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Find first enabled element matching regex `pattern` and click it safely without IndexError."""
        el = self.first(dom, text=pattern, role=role, near=near, in_modal=in_modal, enabled_only=True)
        if el is None:
            return {"ok": False, "reason": f"not_found:{pattern}"}
        return self.click_el(el)

    def on_dom_match(
        self,
        pattern: str,
        action_fn: Any,
        *,
        timeout_s: float = 30.0,
        rearm_fn: Any = None,
        poll_ms: int = 50,
    ) -> Any:
        """Sub-2ms MutationObserver event trap with continuous precondition re-arming."""
        rx = re.compile(pattern, re.I | re.S)
        try:
            self.install_observer()
        except Exception:
            pass
        end = min(self._deadline, time.monotonic() + float(timeout_s))
        prev = self.prev_dom or self.dom()
        while time.monotonic() < end:
            d = self.dom()
            if rearm_fn is not None:
                try:
                    rearm_fn(d)
                except Exception:
                    pass
            diff = self.dom_diff(prev, d)
            blob = "\n".join(diff["new_lines"] + diff["new_alerts"])
            if rx.search(blob) or rx.search(d.get("text") or ""):
                return action_fn(d, diff)
            rem_slice = min(max(0.05, float(poll_ms) / 1000.0 * 4.0), max(0.05, end - time.monotonic()))
            ev = self.wait_mutation(timeout_s=rem_slice, pattern=pattern)
            if ev is not None:
                d2 = self.dom()
                if rearm_fn is not None:
                    try:
                        rearm_fn(d2)
                    except Exception:
                        pass
                return action_fn(d2, self.dom_diff(prev, d2))
            prev = d
        return None

    def dom_diff(self, prev_dom: dict[str, Any], cur_dom: dict[str, Any], *, ignore_clocks: bool = True) -> dict[str, Any]:
        """Fast semantic diff between two `api.dom()` snapshots (immune to SPA DOM re-renders/uid churn & clock ticks)."""
        prev_lines = set((prev_dom.get("text") or "").splitlines())
        clock_re = re.compile(r"^\s*\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\s*(?:AM|PM|UTC)?\s*$", re.I)
        cur_lines = [
            ln
            for ln in (cur_dom.get("text") or "").splitlines()
            if ln not in prev_lines and (not ignore_clocks or not clock_re.match(ln))
        ]
        prev_alerts = set(prev_dom.get("alerts") or [])
        new_alerts = [a for a in (cur_dom.get("alerts") or []) if a not in prev_alerts]
        def _key(el: dict[str, Any]) -> tuple[str, str]:
            return (
                str(el.get("role") or ""),
                str(el.get("name") or el.get("text") or ""),
            )
        def _full(el: dict[str, Any]) -> tuple[str, str, str]:
            return (*_key(el), str(el.get("ctx") or "")[:90])
        prev_keys = {_key(el) for el in (prev_dom.get("elements") or [])}
        prev_full = {_full(el): el for el in (prev_dom.get("elements") or [])}
        new_els = []
        enabled_els = []
        for el in cur_dom.get("elements") or []:
            k = _key(el)
            f = _full(el)
            old = prev_full.get(f)
            if old is None:
                # Only treat as a genuinely new control if its (role, name) is new OR it has its own row ctx
                if (k not in prev_keys) or bool(el.get("ctx")):
                    new_els.append(el)
            elif old.get("disabled") and not el.get("disabled"):
                enabled_els.append(el)
        return {
            "new_lines": cur_lines,
            "new_alerts": new_alerts,
            "new_elements": new_els,
            "enabled_elements": enabled_els,
        }

    def wait_event(self, prev_dom: dict[str, Any], *, timeout_s: float = 30.0, poll_ms: int = 75) -> tuple[dict[str, Any], dict[str, Any]]:
        """Poll `dom()` until `dom_diff(prev_dom, d)` reports any new line, alert, new control, or enabled control."""
        end = min(self._deadline, time.monotonic() + float(timeout_s))
        last_d = prev_dom
        empty = {"new_lines": [], "new_alerts": [], "new_elements": [], "enabled_elements": []}
        while time.monotonic() < end:
            d = self.dom()
            diff = self.dom_diff(prev_dom, d)
            if diff["new_lines"] or diff["new_alerts"] or diff["new_elements"] or diff["enabled_elements"]:
                return d, diff
            last_d = d
            self.sleep(poll_ms)
        return last_d, empty

    def wait_until(self, predicate: Any, *, timeout_s: float = 30.0, poll_ms: int = 75) -> Any:
        """Poll `dom()` until `predicate(dom)` returns truthy; returns that truthy value or None on timeout."""
        end = min(self._deadline, time.monotonic() + float(timeout_s))
        while time.monotonic() < end:
            d = self.dom()
            res = predicate(d)
            if res:
                return res
            self.sleep(poll_ms)
        return None

    def close_modals(self, *, max_attempts: int = 3) -> dict[str, Any]:
        """Close any active modal/dialog (Cancel/Close/× or Escape) and verify it is actually gone."""
        self._check()
        closed_any = False
        for _ in range(max(1, int(max_attempts))):
            d = self.dom()
            modal_els = [e for e in (d.get("elements") or []) if e.get("in_modal")]
            if not modal_els:
                return {"ok": True, "closed": closed_any, "remaining_modal_els": 0}
            btn = None
            for pat in (r"^(?:cancel|close|dismiss|back|done|×|✕|x)$", r"(?:cancel|close|dismiss)"):
                rx = re.compile(pat, re.I)
                for e in modal_els:
                    if not e.get("disabled") and rx.search(f"{e.get('name', '')} {e.get('text', '')}".strip()):
                        btn = e
                        break
                if btn is not None:
                    break
            if btn is not None:
                self.click_el(btn)
            else:
                self.key("Escape", hold_ms=40)
            closed_any = True
            self.sleep(140)
        d = self.dom()
        rem = sum(1 for e in (d.get("elements") or []) if e.get("in_modal"))
        return {"ok": rem == 0, "closed": closed_any, "remaining_modal_els": rem}

    def install_observer(self) -> dict[str, Any]:
        """Install persistent sub-2ms DOM MutationObserver across main doc and iframes."""
        self._check()
        return self._b.install_observer()

    def drain_events(self) -> list[dict[str, Any]]:
        """Drain buffered DOM mutation events in <1.5 ms."""
        self._check()
        return self._b.drain_events()

    def wait_mutation(self, timeout_s: float = 15.0, pattern: str | None = None) -> dict[str, Any] | None:
        """Zero-polling sub-2ms wait resolved inside Chrome's native MutationObserver callback."""
        self._check()
        cap = min(float(timeout_s), max(0.1, self.remaining_s))
        return self._b.wait_mutation(timeout_s=cap, pattern=pattern)

    def signal(self, reason: str, data: Any = None) -> None:
        """Non-blocking signal to System 2 while a Cortex background loop keeps executing."""
        if self._signal_fn is not None:
            self._signal_fn(str(reason), data)
        else:
            raise _ReflexExit("escalate", str(reason))

    def frame(
        self,
        *,
        clip: Any = None,
        roi: Any = None,
        canvas_direct: bool = True,
        lossless: bool | None = None,
        allow_canvas_loss: bool = False,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        self._check()
        self.frames_taken += 1
        arr, meta = self._b.sense_frame(clip=clip, roi=roi, canvas_direct=canvas_direct, lossless=lossless)
        if meta.get("canvas_lost") and not allow_canvas_loss:
            try:
                if self._b.sense_dom().get("page_ended"):
                    raise _ReflexExit("page_ended", "canvas_lost_page_ended")
            except _ReflexExit:
                raise
            except Exception:
                pass
            raise _ReflexExit(
                "escalate",
                f"canvas_lost: expected {meta.get('prev_canvas_shape')}, got {list(arr.shape[:2])}",
            )
        if clip is None and roi is None:
            if self._sight is not None:
                self._sight.offer(arr)
            if self._painted is not None:
                self._painted.offer(arr)
            if self._camera is not None:
                self._camera.offer(arr)
            # Never-silent rescue: if a Tier-0 click plan has taken no action of its own for 1.4s on a
            # clickable non-watch task, fire high-certainty glance clicks until the plan itself acts.
            now_r = time.monotonic()
            if (
                self._glance_rescue
                and (not self._mouse_held)
                and (not self._keys_held)
                and (now_r - self._rescue_start_t) >= self._rescue_delay_s
                and (now_r - self._last_plan_action_t) >= 1.4
                and (now_r - self._last_rescue_t) >= 0.35
                and _glance.canvas_changed(self._rescue_thumb, arr)
            ):
                self._last_rescue_t = now_r
                items = _glance.find_things(arr, most=24)
                hit: dict[str, Any] | None = None
                if items:
                    picked, p = _glance.which(self.jev, arr, self._task_prompt, _glance.GLANCE_DEFAULT, items, timeout_s=1.8)
                    if picked is not None and p >= 0.72:
                        hit = picked
                else:
                    hit = _glance.glance(self.jev, arr, self._task_prompt, min_p=0.85, timeout_s=1.8)
                if hit is not None:
                    self._rescue_thumb = _glance.thumb(arr)
                    px, py = self._map_canvas_pt(hit["x"], hit["y"], meta)
                    self._before_click()
                    self._b.click(px, py)
                    self._actions_taken += 1
        return arr, meta

    def things(self, img: np.ndarray | None = None, *, most: int = 30) -> list[dict[str, Any]]:
        """Local foreground finder (~20 ms, no LLM): `[{'id','x','y','cx','cy','w','h','vx','vy','area'}, ...]`."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if img is None else img
        return self._lineup.step(arr, most=most)

    def which(
        self,
        question: str,
        things: list[dict[str, Any]] | None = None,
        *,
        img: np.ndarray | None = None,
        timeout_s: float = 2.5,
    ) -> tuple[dict[str, Any] | None, float]:
        """The Line-Up (~130 ms): puts small number tags on every thing and asks the eye which tag matches `question`."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if img is None else img
        items = self._lineup.step(arr) if things is None else things
        return _glance.which(self.jev, arr, self._task_prompt, question, items, timeout_s=timeout_s)

    def each(
        self,
        question: str,
        things: list[dict[str, Any]] | None = None,
        *,
        img: np.ndarray | None = None,
        timeout_s: float = 3.0,
    ) -> list[tuple[dict[str, Any], float]]:
        """One batched yes/no question about every tagged thing at once (~130 ms): `[(thing, p), ...]`."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if img is None else img
        items = self._lineup.step(arr) if things is None else things
        return _glance.each(self.jev, arr, self._task_prompt, question, items, timeout_s=timeout_s)

    def glance(self, what: str | None = None, *, img: np.ndarray | None = None, min_p: float = 0.5, timeout_s: float = 2.5) -> dict[str, Any] | None:
        """Ask the fast (~120 ms) visual eye to locate a zone/text/target in plain words: `{'x','y','cx','cy','w','h','p'}` or None."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if img is None else img
        return _glance.glance(self.jev, arr, self._task_prompt, what, min_p=min_p, timeout_s=timeout_s)

    def tell(self, question: str, options: Any = None, *, at: Any = None, img: np.ndarray | None = None, timeout_s: float = 2.5) -> dict[str, Any]:
        """Ask the fast (~120 ms) visual eye a yes/no or multiple-choice question on the screen or a zoomed crop `at`."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if img is None else img
        return _glance.tell(self.jev, arr, self._task_prompt, question, options, at=at, timeout_s=timeout_s)

    def crop(self, thing: Any, *, img: np.ndarray | None = None, pad: int | None = None) -> np.ndarray | None:
        """Return a tight RGB crop of `thing` (dict/box/point) so it can be compared on later frames with `same`/`match`."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if (img is None and not isinstance(thing, np.ndarray)) else img
        return _glance.crop_thing(arr, thing, pad=pad)

    def same(self, a: Any, b: Any, *, img: np.ndarray | None = None, exact: bool = True, rotated: bool = False, fast: bool = False, timeout_s: float = 2.5) -> float:
        """Compare two pictures/things directly (~2 ms local; `>= 0.5` match; `exact=False` ignores overlay digits/labels; `rotated=True` matches SO(2) rotations)."""
        self._check()
        need_frame = img is None and not (isinstance(a, np.ndarray) and isinstance(b, np.ndarray))
        arr = self.frame(canvas_direct=True)[0] if need_frame else img
        return _glance.same(a, b, arr, jev=self.jev, exact=exact, rotated=rotated, fast=fast, timeout_s=timeout_s)

    def match(
        self,
        sample: Any,
        things: list[Any] | None = None,
        *,
        img: np.ndarray | None = None,
        min_p: float = 0.5,
        exact: bool = True,
        rotated: bool = False,
        fast: bool = False,
        timeout_s: float = 2.5,
    ) -> tuple[Any, float]:
        """Find the single item in `things` matching `sample` (`(thing | None, score)`), skipping `sample` itself (`exact=False` ignores overlay labels; `rotated=True` matches SO(2) rotations)."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if img is None else img
        cands = self._lineup.step(arr) if things is None else things
        return _glance.match(sample, cands, arr, jev=self.jev, min_p=min_p, exact=exact, rotated=rotated, fast=fast, timeout_s=timeout_s)

    def follow(self, thing: Any = None, *, img: np.ndarray | None = None, most: int = 30) -> Any:
        """Crossing-aware tracker: `api.follow(target, img=img)` keeps tracking ONE object through shuffles/crossings (coasting with `seen=False` while overlapped); `api.follow(img=img)` returns all tracked items."""
        self._check()
        arr = self.frame(canvas_direct=True)[0] if img is None else img
        if self._follower is None:
            self._follower = _continuity.Tracker()
        if thing is None:
            return self._follower.step(arr, most=most)
        return self._follower.follow(thing, arr, most=most)

    def wait_change(self, prev_img: np.ndarray, timeout_s: float = 0.6) -> tuple[np.ndarray, dict[str, Any]]:
        """Wait up to `timeout_s` for the canvas to change after an action, returning the fresh `(img, meta)`."""
        base = _glance.thumb(prev_img)
        until = time.monotonic() + max(0.05, float(timeout_s))
        img, meta = self.frame(canvas_direct=True)
        while time.monotonic() < until and not _glance.canvas_changed(base, img):
            self.sleep(35)
            img, meta = self.frame(canvas_direct=True)
        return img, meta

    def past(self, last_s: float | None = None) -> Iterator[dict[str, Any]]:
        """What happened while the model was thinking: `{"img", "ago"}` for every picture that differed, oldest first."""
        for p in self._camera.past(last_s) if self._camera is not None else ():
            self._check()
            yield p

    def count_changes(self) -> list[dict[str, Any]]:
        """Painted counters that changed since the last call: `[{"name", "from", "to", "at_s"}]`."""
        return self._painted.changes() if self._painted is not None else []

    def spot(self, img: np.ndarray, name: str) -> list[dict[str, Any]]:
        """Every thing of the kind `name` in this frame, biggest first; empty while none has been seen yet."""
        return self._sight.spot(img, name, self.cv.color_blobs) if self._sight is not None else []

    def others(self, img: np.ndarray) -> list[dict[str, Any]]:
        """Everything of a similar size that no name covers, with a `kind` number per look."""
        if self._sight is None:
            return []
        if self._unnamed is None:
            self._unnamed = _word_sight.Unnamed(self._sight)
        return self._unnamed.find(img, time.monotonic())

    def canvas_box(self) -> dict[str, Any] | None:
        return self.dom().get("canvas")

    def focus_canvas(self) -> dict[str, Any]:
        """Focus the active <canvas> for keyboard events without dispatching a stray click."""
        self._check()
        return self._b.focus_canvas()

    def _before_click(self) -> None:
        """Reject clicks immediately if the page already reached its terminal ended state (VS-0176)."""
        self._check()
        if getattr(self, "_terminal_observed", False) or (self._b is not None and self._b.sense_dom().get("page_ended")):
            self._terminal_observed = True
            raise _ReflexExit("page_ended", "page_reported_task_ended")
        self._check()

    def click(self, x: float, y: float, *, button: str = "left", count: int = 1) -> dict[str, Any]:
        self._check()
        self._before_click()
        self.actions_taken += 1
        return self._b.click(x, y, button=button, count=count)

    def _map_canvas_pt(self, cx: float, cy: float, meta: dict[str, Any] | None = None) -> tuple[float, float]:
        if meta is None:
            box = self.canvas_box() or {"x": 0, "y": 0, "w": 1, "h": 1, "cw": 1, "ch": 1}
            return (
                box["x"] + cx * (box["w"] / max(1, box["cw"])),
                box["y"] + cy * (box["h"] / max(1, box["ch"])),
            )
        return (
            meta.get("origin_x", 0.0) + cx * meta.get("scale_x", 1.0),
            meta.get("origin_y", 0.0) + cy * meta.get("scale_y", 1.0),
        )

    def click_canvas(self, cx: float, cy: float, meta: dict[str, Any] | None = None, *, button: str = "left", count: int = 1) -> dict[str, Any]:
        """Click pixel coordinates (cx, cy) inside the captured canvas/frame mapped to exact page CSS coords."""
        self._check()
        px, py = self._map_canvas_pt(cx, cy, meta)
        self._before_click()
        self.actions_taken += 1
        self._last_plan_action_t = time.monotonic()
        return self._b.click(px, py, button=button, count=count)

    def hover_canvas(self, cx: float, cy: float, meta: dict[str, Any] | None = None) -> dict[str, Any]:
        self._check()
        px, py = self._map_canvas_pt(cx, cy, meta)
        return self._b.mouse_move(px, py)

    def mouse_down(self, cx: float, cy: float, meta: dict[str, Any] | None = None) -> dict[str, Any]:
        """Press and hold at a canvas point; `hover_canvas` then drags along any path, `mouse_up` lets go."""
        self._check()
        px, py = self._map_canvas_pt(cx, cy, meta)
        self._mouse_held = True
        self.actions_taken += 1
        return self._b.mouse_down(px, py)

    def mouse_up(self) -> dict[str, Any]:
        self._check()
        self._mouse_held = False
        self._last_plan_action_t = time.monotonic()
        return self._b.mouse_up()

    def drag_canvas(self, x1: float, y1: float, x2: float, y2: float, meta: dict[str, Any] | None = None, *, steps: int = 8) -> dict[str, Any]:
        self._check()
        p1 = self._map_canvas_pt(x1, y1, meta)
        p2 = self._map_canvas_pt(x2, y2, meta)
        self.actions_taken += 1
        return self._b.drag(p1[0], p1[1], p2[0], p2[1], steps=steps)

    def click_el(self, el_or_uid: dict[str, Any] | str) -> dict[str, Any]:
        self._check()
        uid = el_or_uid["uid"] if isinstance(el_or_uid, dict) else str(el_or_uid)
        self.actions_taken += 1
        return self._b.click_el(uid)

    def fill_el(self, el_or_uid: dict[str, Any] | str, value: str, *, submit: bool = False) -> dict[str, Any]:
        self._check()
        uid = el_or_uid["uid"] if isinstance(el_or_uid, dict) else str(el_or_uid)
        self.actions_taken += 1
        return self._b.fill_el(uid, str(value), submit=submit)

    def edit_inline_cell(self, el_or_uid: dict[str, Any] | str, value: str, *, commit_key: str = "Enter") -> dict[str, Any]:
        """Click/double-click an inline-editable cell or button, type `value` into the spawned editor, and commit."""
        self._check()
        uid = el_or_uid["uid"] if isinstance(el_or_uid, dict) else str(el_or_uid)
        self.actions_taken += 2
        return self._b.edit_inline_cell(uid, str(value), commit_key=commit_key)

    def fill_verify(self, el_or_uid: dict[str, Any] | str, value: str, *, blur: bool = True, submit: bool = False) -> dict[str, Any]:
        """Fill input, commit via blur/change, and verify the live DOM value in one atomic call."""
        self._check()
        uid = el_or_uid["uid"] if isinstance(el_or_uid, dict) else str(el_or_uid)
        self.actions_taken += 1
        return self._b.fill_verify(uid, str(value), blur=blur, submit=submit)

    def choose(self, trigger_el_or_uid: dict[str, Any] | str, option_pattern: str, *, scroll_steps: int = 16) -> dict[str, Any]:
        """Open any custom dropdown/combobox/scrollable listbox, scroll if needed, and click matching option in one call."""
        self._check()
        uid = trigger_el_or_uid["uid"] if isinstance(trigger_el_or_uid, dict) else str(trigger_el_or_uid)
        self.actions_taken += 2
        return self._b.choose_option(uid, str(option_pattern), scroll_steps=scroll_steps)

    def click_verified(self, el_or_uid: dict[str, Any] | str, *, allow_retry_on_no_effect: bool = True) -> dict[str, Any]:
        """Transactional SecondLife click: auto-clears occluders, regrounds churned UIDs, waits for enable, 0 risky double-fires."""
        self._check()
        self.actions_taken += 1
        return self._second_life.click_verified(el_or_uid, allow_retry_on_no_effect=allow_retry_on_no_effect)

    def fill_verified(self, el_or_uid: dict[str, Any] | str, value: str, *, submit: bool = False) -> dict[str, Any]:
        """Transactional SecondLife fill: auto-regrounds, promotes inline cells/comboboxes, falls back to native typing on blur-revert."""
        self._check()
        self.actions_taken += 1
        return self._second_life.fill_verified(el_or_uid, str(value), submit=submit)

    def choose_verified(self, el_or_uid: dict[str, Any] | str, option_pattern: str) -> dict[str, Any]:
        """Transactional SecondLife select/dropdown chooser with auto-reground and custom portal support."""
        self._check()
        self.actions_taken += 1
        return self._second_life.choose_verified(el_or_uid, str(option_pattern))

    def map_app(self, *, max_views: int = 8, settle_ms: int = 35, tabs_only: bool = True) -> dict[str, Any]:
        """Zero-LLM read-only multi-tab topology X-Ray (discovers hidden alerts/controls and restores starting view)."""
        self._check()
        return _second_life.AppCartographer.map_app(self._b, max_views=max_views, settle_ms=settle_ms, tabs_only=tabs_only)

    def extract_metrics(
        self,
        *,
        selectors: list[str] | None = None,
        patterns: list[str] | None = None,
    ) -> dict[str, Any]:
        """Read-only live numeric DOM metric sweep (gauges, timers, queues, prices; zero DOM mutations)."""
        self._check()
        return _watch_metrics.extract_metrics_live(self._b, selectors=selectors, patterns=patterns)

    def watch_metrics(
        self,
        constraints: list[Any],
        *,
        action_handler: Any = None,
        selectors: list[str] | None = None,
        patterns: list[str] | None = None,
        hz: float = 12.0,
        max_s: float = 15.0,
        soak_s: float | None = None,
        stop_when: Any = None,
    ) -> dict[str, Any]:
        """Opt-in 10-20 Hz predictive closed-loop numeric DOM controller (ShadowParliament + Smith-Predictor CVaR MPC)."""
        self._check()
        rem = max(0.2, min(float(max_s), float(self.remaining_s)))
        return _watch_metrics.watch_dom_metrics(
            self._b,
            constraints,
            action_handler=action_handler,
            selectors=selectors,
            patterns=patterns,
            hz=hz,
            max_s=rem,
            soak_s=soak_s,
            stop_when=stop_when,
        )

    def ghost_dry_run(self, actions: list[dict[str, Any]], *, timeout_s: float = 5.0) -> Any:
        """Opt-in 5-layer zero-network Shadow-DOM dry-run on an isolated incognito copy of the current page."""
        self._check()
        with _web_ghost.WebGhost(self._b) as ghost:
            return ghost.dry_run(actions, timeout_s=timeout_s)

    def verify_before_finish(
        self,
        task_text: str = "",
        *,
        requirements: Any = (),
        run_xray: bool = False,
        strict_confidence: bool = False,
    ) -> Any:
        """Opt-in pre-finish visible-DOM constraint verifier & 3-tier calibration check."""
        self._check()
        return _web_ghost.verify_before_finish(
            self._b,
            task_text,
            requirements=requirements,
            run_xray=run_xray,
            strict_confidence=strict_confidence,
        )

    def read_hud(
        self,
        frame_rgb: np.ndarray | None = None,
        *,
        hud_boxes: list[tuple[int, int, int, int]] | None = None,
    ) -> dict[str, Any]:
        """Opt-in sub-15 ms local canvas HUD OCR (zero API calls, returns parsed HudField dict + boxes)."""
        self._check()
        if frame_rgb is None:
            frame_rgb, _ = self.frame()
        if not hasattr(self, "_hud_ocr"):
            self._hud_ocr = _canvas_hud_ocr.CanvasHudOcr()
        return self._hud_ocr.scan_hud(frame_rgb, hud_boxes=hud_boxes)

    def read_numbered_shapes(self, frame_rgb: np.ndarray | None = None) -> list[Any]:
        """Opt-in sub-10 ms local OCR for numbered shapes/waypoints drawn on a canvas."""
        self._check()
        if frame_rgb is None:
            frame_rgb, _ = self.frame()
        if not hasattr(self, "_hud_ocr"):
            self._hud_ocr = _canvas_hud_ocr.CanvasHudOcr()
        return self._hud_ocr.detect_numbered_shapes(frame_rgb)

    def ground_frame0(
        self,
        *,
        burst: bool = True,
        burst_gap_ms: int = 40,
        role_queries: dict[str, str] | None = None,
        task_hint: str = "",
        use_jev: bool = True,
        jev_budget_ms: float = 115.0,
    ) -> Any:
        """Opt-in <150 ms parallel Frame-0 grounder (Jev + local CanvasHudOcr + HyperWorld -> live EntityGraph)."""
        self._check()
        return _frame0_grounder.Frame0Grounder.from_reflex(
            self,
            burst=burst,
            burst_gap_ms=burst_gap_ms,
            role_queries=role_queries,
            task_hint=task_hint,
            use_jev=use_jev,
            jev_budget_ms=jev_budget_ms,
        )

    def fill_form(self, spec: dict[str, Any], *, in_modal: bool | None = None) -> dict[str, Any]:
        """Declaratively fill & verify an entire multi-field form (inputs, selects, custom listboxes, checkboxes) in ONE call."""
        self._check()
        self.actions_taken += max(1, len(spec))
        return _workflow.fill_form(self._b, spec, in_modal=in_modal)

    def peek_views(self, tab_patterns: list[str], *, return_to: str | None = None, settle_ms: int = 120) -> dict[str, Any]:
        """Safe read-only multi-tab/accordion reconnaissance in <1s (zero LLM turns; blocks risky controls)."""
        self._check()
        self.actions_taken += len(tab_patterns)
        return _workflow.peek_views(self._b, tab_patterns, return_to=return_to, settle_ms=settle_ms)

    def select_el(self, el_or_uid: dict[str, Any] | str, option: str) -> dict[str, Any]:
        self._check()
        uid = el_or_uid["uid"] if isinstance(el_or_uid, dict) else str(el_or_uid)
        self.actions_taken += 1
        return self._b.select_el(uid, str(option))

    def key(self, name: str, hold_ms: int = 45) -> dict[str, Any]:
        self._check()
        self.actions_taken += 1
        self.world.dream.press_key(name)
        try:
            return self._b.key(name, hold_ms=hold_ms)
        finally:
            self.world.dream.release_key(name)

    def key_down(self, name: str) -> dict[str, Any]:
        self._check()
        self._keys_held.add(str(name))
        self.actions_taken += 1
        self.world.dream.press_key(name)
        return self._b.key_down(name)

    def key_up(self, name: str) -> dict[str, Any]:
        self._keys_held.discard(str(name))
        self._last_plan_action_t = time.monotonic()
        self.world.dream.release_key(name)
        return self._b.key_up(name)

    def key_hold(self, name: str, hold_ms: int) -> dict[str, Any]:
        return self.key(name, hold_ms=hold_ms)

    def keys_burst(self, keys: list[str], hold_ms: int = 35, gap_ms: int = 18) -> dict[str, Any]:
        self._check()
        ks = list(keys)[:60]
        self.actions_taken += len(ks)
        if ks:
            self.world.dream.press_key(ks[-1])
        try:
            return self._b.keys_burst(ks, hold_ms=hold_ms, gap_ms=gap_ms)
        finally:
            self.world.dream.clear_keys()

    def dream(
        self,
        key_seq: Any = None,
        *,
        entity_id: int | None = None,
        pos: tuple[float, float] | np.ndarray | None = None,
        vel: tuple[float, float] | np.ndarray | None = None,
        steps: int = 30,
        dt: float | None = None,
    ) -> np.ndarray:
        """Counterfactual mental rollout under PhysicsDream's learned laws (<5 ms for 100+ futures)."""
        return self.world.dream.rollout(
            entity_id=entity_id, pos=pos, vel=vel, key_seq=key_seq, steps=steps, dt=dt
        )

    def dream_surprise(self, *, err_thresh_px: float = 34.0) -> dict[str, Any]:
        """Return latest PhysicsDream prediction-vs-reality error; includes compact text tracks on surprise."""
        ents = [tr.to_dict() for tr in self.world._tracks.values()]
        res = self.world.dream.check_surprise(ents, err_thresh_px=err_thresh_px)
        if res.get("surprised"):
            lines = ["RECENT TRACKS (id: (x,y) vx,vy):"]
            for e in ents[:10]:
                lines.append(
                    f"  e{e.get('id')}=({float(e.get('cx', 0)):.1f},{float(e.get('cy', 0)):.1f}) "
                    f"v=({float(e.get('vx', 0)):.1f},{float(e.get('vy', 0)):.1f})"
                )
            res["tracks_text"] = "\n".join(lines)
        return res

    def shadow(
        self,
        width: float = 800.0,
        height: float = 600.0,
        *,
        dt: float = 1.0 / 60.0,
        risk_aversion: float = 0.35,
    ) -> _shadow_mpc.ShadowMPC:
        """Create a <5 ms ShadowMPC (Analytic-Warmstarted Parliament + ActionID + Risk-Averse CVaR MPC)."""
        return _shadow_mpc.ShadowMPC(
            width,
            height,
            dt=dt,
            risk_aversion=risk_aversion,
            theories_file=self._theories_file,
        )

    def mouse_move(self, x: float, y: float) -> dict[str, Any]:
        self._check()
        return self._b.mouse_move(x, y)

    def drag(self, x1: float, y1: float, x2: float, y2: float, steps: int = 8) -> dict[str, Any]:
        self._check()
        self.actions_taken += 1
        return self._b.drag(x1, y1, x2, y2, steps=steps)

    def scroll(self, x: float, y: float, dx: float = 0, dy: float = 300) -> dict[str, Any]:
        self._check()
        self.actions_taken += 1
        return self._b.scroll(x, y, dx=dx, dy=dy)

    def type_text(self, text: str) -> dict[str, Any]:
        self._check()
        self.actions_taken += 1
        return self._b.type_text(str(text))

    def judge(self, question: str, text: str = "", img: np.ndarray | None = None) -> str:
        """Sub-second semantic check via the fast model (cached on identical text inputs)."""
        self._check()
        if self._client is None and self._fast_fn is None:
            raise RuntimeError("No model client configured for api.judge")
        if self._judge_calls >= 40:
            raise _ReflexExit("escalate", "judge_call_budget_exceeded")
        if img is None:
            cache_key = f"{question}||{text}"
        else:
            _ja = np.asarray(img)
            _j3 = np.ascontiguousarray(_ja[:, :, :3] if _ja.ndim == 3 else _ja)
            import hashlib as _hl
            _jh = _hl.sha256(memoryview(_j3).cast("B") if _j3.size else b"").hexdigest()
            cache_key = f"{question}||{text}||{_ja.shape}||{_jh}"
        if cache_key and cache_key in self._judge_cache:
            return self._judge_cache[cache_key]
        self._judge_calls += 1
        b64: str | None = None
        if img is not None:
            im = Image.fromarray(np.asarray(img, dtype=np.uint8))
            if max(im.size) > 768:
                im.thumbnail((768, 768), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=75)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        prompt = f"{question}\nContext:\n{text[:3000]}\nAnswer concisely."
        if self._fast_fn is not None:
            ans = str(self._fast_fn(prompt, b64)).strip()
        else:
            assert self._client is not None
            content: Any = (
                [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                ]
                if b64
                else prompt
            )
            extra = {"reasoning": {"enabled": False}} if "deepseek" in self._fast_model.lower() else None
            resp = self._client.chat(
                model=self._fast_model,
                messages=[{"role": "user", "content": content}],
                max_tokens=120,
                temperature=0.0,
                reasoning=extra,
                timeout=15.0,
            )
            ans = str(((resp.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
        if cache_key:
            self._judge_cache[cache_key] = ans
        return ans

    def debug_frame(
        self,
        img: np.ndarray,
        *,
        points: list[tuple[Any, ...]] | None = None,
        boxes: list[tuple[Any, ...]] | None = None,
        lines: list[tuple[Any, ...]] | None = None,
        caption: str = "",
    ) -> dict[str, Any]:
        """Draw your script's own detected points/boxes/vectors onto `img` for instant visual self-debugging!

        When your reflex later escalates or finishes, the Strategist receives THIS annotated image so
        you can visually verify what your parser saw vs ground truth and fix any bug in 1 turn.
        """
        out = np.array(np.asarray(img)[:, :, :3], dtype=np.uint8, copy=True)
        if cv2 is not None:
            for pt in (points or [])[:40]:
                x, y = int(round(float(pt[0]))), int(round(float(pt[1])))
                lbl = str(pt[2]) if len(pt) > 2 else ""
                cv2.circle(out, (x, y), 6, (255, 40, 40), 2)
                if lbl:
                    cv2.putText(out, lbl[:24], (x + 8, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 0), 1, cv2.LINE_AA)
            for bx in (boxes or [])[:30]:
                x0, y0, x1, y1 = [int(round(float(v))) for v in bx[:4]]
                lbl = str(bx[4]) if len(bx) > 4 else ""
                cv2.rectangle(out, (x0, y0), (x1, y1), (0, 255, 255), 2)
                if lbl:
                    cv2.putText(out, lbl[:24], (x0 + 2, max(12, y0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 255, 255), 1, cv2.LINE_AA)
            for ln in (lines or [])[:30]:
                x0, y0, x1, y1 = [int(round(float(v))) for v in ln[:4]]
                cv2.arrowedLine(out, (x0, y0), (x1, y1), (40, 255, 80), 2, tipLength=0.2)
            if caption:
                bar = np.zeros((28, out.shape[1], 3), dtype=np.uint8)
                cv2.putText(bar, str(caption)[:96], (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 110), 1, cv2.LINE_AA)
                out = np.vstack([out, bar])
        im = Image.fromarray(out)
        if max(im.size) > 1024:
            im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=82)
        self.last_debug_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {"ok": True, "bytes": len(self.last_debug_b64)}

    def escalate(self, reason: str) -> None:
        """Immediately return control to the Strategist LLM with current logs + fresh screen."""
        raise _ReflexExit("escalate", str(reason))

    def done(self, summary: str = "completed") -> None:
        """Signal that the reflex verified the task goal is complete."""
        raise _ReflexExit("done", str(summary))


def run_reflex_sandbox(
    code: str,
    browser: LiveBrowser,
    client: ModelClient | None,
    fast_model: str,
    *,
    max_seconds: float = 45.0,
    stop_event: threading.Event | None = None,
    judge_cache: dict[str, str] | None = None,
    fast_fn: Any = None,
    initial_dom: dict[str, Any] | None = None,
    prelude_code: str = "",
    world: _hyper_world.HyperWorld | None = None,
    jev: _jev_s1.JevSystemOne | None = None,
    theories_file: Path | str | None = None,
    sight: _word_sight.WordSight | None = None,
    painted: _painted_counts.PaintedCounts | None = None,
    camera: _camera.Camera | None = None,
    task_prompt: str = "",
    glance_rescue: bool = False,
    rescue_delay_s: float = 0.0,
) -> dict[str, Any]:
    """Compile and execute an AST-validated reflex script (plus optional validated prelude) with key cleanup.

    NEVER raises SandboxViolation/SyntaxError out of the sandbox — always returns a structured dict so
    the Strategist can self-correct in 1 turn instead of crashing the agent process.
    """
    ev = stop_event or threading.Event()
    cap_s = max(0.5, min(float(max_seconds), 240.0))
    api = ReflexAPI(
        browser,
        client,
        fast_model,
        deadline=time.monotonic() + cap_s,
        stop_event=ev,
        judge_cache=judge_cache if judge_cache is not None else {},
        fast_fn=fast_fn,
        script_source=code,
        initial_dom=initial_dom,
        world=world,
        jev=jev,
        theories_file=theories_file,
        sight=sight,
        painted=painted,
        camera=camera,
        task_prompt=task_prompt,
        glance_rescue=glance_rescue,
    )
    api._rescue_delay_s = float(rescue_delay_s)
    ns: dict[str, Any] = {
        "__builtins__": _make_safe_builtins(api.log),
        "__name__": "__reflex__",
        "np": np,
        "math": math,
        "re": re,
        "time": time,
        "collections": collections,
        "heapq": heapq,
        "itertools": itertools,
        "functools": functools,
        "statistics": statistics,
        "json": json,
        "Image": Image,
        "VisionKit": VisionKit,
    }
    t0 = time.monotonic()
    status = "returned"
    reason = ""
    ret_val: Any = None
    try:
        prelude_compiled = None
        if prelude_code.strip():
            ptree = validate_reflex_ast(prelude_code, require_run=False)
            prelude_compiled = compile(ptree, "<terppilot-prelude>", "exec")
        tree = validate_reflex_ast(code)
        compiled = compile(tree, "<terppilot-reflex>", "exec")
        if prelude_compiled is not None:
            exec(prelude_compiled, ns, ns)
        exec(compiled, ns, ns)
        fn = ns.get("run")
        if not callable(fn):
            raise SandboxViolation("Reflex did not define callable `run(api)`.")
        ret_val = fn(api)
    except _ReflexExit as ex:
        status = ex.status
        reason = ex.reason
    except SandboxViolation as exc:
        status = "sandbox_violation"
        reason = str(exc)
    except Exception as exc:
        status = "error"
        tb = traceback.format_exc().splitlines()[-4:]
        reason = f"{type(exc).__name__}: {exc} | {' / '.join(tb)}"
    finally:
        try:
            browser.release_all_keys()
        except Exception:
            pass
    out_res: dict[str, Any] = {
        "status": status,
        "reason": reason,
        "return": str(ret_val)[:400] if ret_val is not None else None,
        "elapsed_s": round(time.monotonic() - t0, 2),
        "actions_taken": api.actions_taken,
        "frames_per_s": round(api.frames_taken / max(0.05, time.monotonic() - t0), 1),
        "logs": api.logs[-25:],
    }
    if api.last_debug_b64 is not None:
        out_res["debug_image_b64"] = api.last_debug_b64
    return out_res


# ---- Dual-Model Strategist System Prompt & Tools (Clean-Room Universal Computer Use) -------------

STRATEGIST_SYSTEM_PROMPT = """You are TerpPilot, a real-time computer-use agent operating live web applications and interactive canvas viewports.
The interface continues running while you think: timers advance, feeds update, and visual simulations move continuously.

You have two complementary execution modes:
1. Direct batched actions (`act`) for immediate navigation, clicks, fills, and short UI sequences (actions stream as JSON objects complete).
2. Sandboxed Python Reflex / Cortex loops (`deploy_reflex`, or non-blocking background `deploy_cortex` + `patch_cortex`) that run at 10-60 Hz directly inside the browser loop with zero LLM round-trip latency.

### Sandbox API (`def run(api):` or `def tick(api, state):`)
Pre-imported modules: `np` (numpy), `math`, `re`, `time`, `collections`, `heapq`, `itertools`, `functools`, `statistics`, `json`, `Image`, `VisionKit`.
Sandbox constraints: no filesystem/os/sys/network/dunder access; never call `globals()`, `locals()`, `getattr()`, `setattr()`, `delattr()`, `vars()`, `dir()`, `eval()`, `exec()`, or `open()`. Keep mutable state in plain dicts or closures.

- **DOM Sensing & UI Control** (element `(x, y)` and canvas `meta` are exact top-level viewport CSS coordinates, including inside CSS-scaled iframes):
  - `d = api.dom()` -> `{url, title, vw, vh, text, alerts, elements, canvas, elapsed_s}`
    Each element has `{uid, tag, role, name, text, value, disabled, checked, selected, options, x, y, w, h, in_modal, ctx}`.
  - `api.find(d, text=None, role=None, tag=None, near=None, enabled_only=True, in_modal=None)` (regex match for `text`/`near`)
  - `api.first(d, ...)` (returns first match or `None`) / `api.click_text(pattern, role=None, near=None, in_modal=None)`
  - `api.prev_dom` -> DOM snapshot captured right before your reasoning turn.
  - `diff = api.dom_diff(prev_dom, cur_dom)` -> `{new_lines, new_alerts, new_elements, enabled_elements}`
  - `api.install_observer()` / `api.drain_events()` / `api.wait_mutation(timeout_s=15, pattern=None)` / `api.on_dom_match(pattern, action_fn, timeout_s=30, rearm_fn=None)` -> Chrome `MutationObserver` push events (<2 ms).
  - `api.wait_event(prev_dom, timeout_s=30, poll_ms=65)` / `api.wait_until(predicate, timeout_s=30, poll_ms=60)`
  - `api.click_verified(el_or_uid)` / `api.fill_verified(el_or_uid, value, submit=False)` / `api.choose_verified(el_or_uid, option_regex)` / `api.map_app(max_views=8)` (transactional SecondLife actions with auto-reground, occlusion clearing, enable wait, inline/combobox promotion, 0 risky double-fires, and read-only multi-tab X-Ray)
  - `api.click_el(el_or_uid)` / `api.fill_el(el_or_uid, value, submit=False)` / `api.edit_inline_cell(el_or_uid, value, commit_key="Enter")` / `api.fill_verify(el_or_uid, value, blur=True)` / `api.choose(trigger_el_or_uid, option_regex)` / `api.fill_form({label_regex: value})` / `api.peek_views([tab_patterns], return_to=...)` / `api.close_modals()` / `api.select_el(el_or_uid, option)`
  - `api.click(x, y, button="left", count=1)` / `api.drag(x1, y1, x2, y2)` / `api.scroll(x, y, dx, dy)`
  - `api.key(name, hold_ms=45)` / `api.key_down(name)` / `api.key_up(name)` / `api.key_hold(name, hold_ms)` / `api.keys_burst(keys, hold_ms=35, gap_ms=18)` / `api.type_text(text)`

- **Canvas Perception & Control (`api.cv`):**
  - `img, meta = api.frame(clip=None, roi=None, canvas_direct=True, lossless=None)` -> uint8 `(H, W, 3)` RGB array (`roi=(x, y, w, h)` captures cropped strips in <3 ms).
  - `api.focus_canvas()` / `api.click_canvas(cx, cy, meta)` / `api.hover_canvas(cx, cy, meta)` / `api.drag_canvas(x1, y1, x2, y2, meta)` / `api.mouse_down(cx, cy, meta)` holds the button, `api.hover_canvas(...)` then drags along any path, `api.mouse_up()`
  - `api.cv.color_blobs(img, (r,g,b), tol=25, min_area=6)` / `api.cv.color_mask(img, (r,g,b), tol=25)` / `api.cv.hsv_mask(img, h_range=(lo,hi), s_min=0.25, v_min=0.25)`
  - `api.cv.diff_mask(img1, img2, thresh=22)` / `api.cv.diff_blobs(img1, img2, thresh=22, min_area=6)` / `api.cv.blobs(mask, min_area=4, max_area=500000, downsample=1)`
  - `api.cv.pixel_hash(img, bbox=None)` / `api.cv.bbox_diff(img1, img2, (x0, y0, x1, y1))`
  - `tr = api.cv.tracker(max_dist=65, ema=0.55)` -> `tr.update(blobs)` and `tr.predict(track, lead_s)`
  - `api.cv.auto_grid(img, bbox=None)` / `api.cv.find_angle(img, pivot, r_min, r_max, bg_rgb=None)` / `api.cv.hsv_palette(img, bbox=None, top_k=8)` / `api.cv.dominant_colors(img)` / `api.cv.grid_stats(img, rows, cols, bbox=None)`
  - `api.cv.bfs_path(walkable_2d, start_rc, goal_rc)` / `api.cv.raycast(blocked_2d, x0, y0, dx, dy, step=2.0, bounce_x=None)` / `api.cv.raycast_sweep(blocked_2d, x0, y0, angles_rad, step=2.0, bounce_x=None)`
  - `api.cv.find_template(img, patch)` / `api.cv.find_all_templates(img, patch, thresh=0.78, nms_dist=10)`

- **Compiled World Engine, PhysicsDream & Episodic Memory (`api.world`, `api.dream`):**
  - `snap = api.world.step(img)` -> 4-layer segmentation (`api.world.layers`: 0=bg, 1=wall, 2=dynamic, 3=salient), sub-pixel tracked `snap["moving"]`, `snap["salient"]`, `snap["grid"]`, and 4096-bit `vsa_novelty` (<1.5 ms).
  - `api.world.detect_grid(img, roi=None)` / `api.world.distance_transform(walkable_2d)`
  - `api.world.probe_action(api, action_fn, roi=None)` -> execute one probe action and measure exact `changed_px`, `diff_blobs`, and `track_deltas` empirically.
  - `api.world.servo_to(api, measure_fn, target_val, dec_key="ArrowLeft", inc_key="ArrowRight", tol=2.0)` -> adaptive gain-scheduled damped proportional controller.
  - `api.world.record_transition(action_key, prev_hv, prev_moving, after_snap)` / `api.world.recall_similar(top_k=5)`
  - `api.dream(key_seq, entity_id=..., pos=..., vel=..., steps=30)` -> counterfactual future rollout under online-learned physics laws (drag, acceleration, key control, boundary bounce/wrap/stop).
  - `api.dream_surprise(err_thresh_px=34.0)` -> compare predicted vs observed motion (returns compact `tracks_text` when surprised so you can infer missing laws in text).
  - `mpc = api.shadow(W, H, dt=1/30)` -> <4 ms Analytic-Warmstarted Parliament + The Mirror + ActionID + Risk-Averse CVaR MPC (handles variable-count spawning hazards/targets automatically):
      `mpc.observe((ax, ay), (kx, ky), {"hazards": haz_xy_list, "targets": tgt_xy_list})`
      `(kx, ky, fire), info = mpc.plan(hazard_group="hazards", target_group="targets", goal_point=None, hazard_radius=24.0, target_radius=22.0)`
      `rep = mpc.surprise_report()` (returns `{surprised, worst_err_px, control_kind, tracks_text}`).
  - `api.debug_frame(img, points=..., boxes=..., lines=..., caption=...)` -> annotate your script's detected geometry onto `img` so you can visually verify it on escalation.
  - Frame-0 canvas screenshots include a coordinate ruler and tracked motion/salient annotations paired with the `HYPERWORLD X-RAY` text digest.

- **Fast Visual Eye & The Line-Up (`api.things`, `api.which`, `api.each`, `api.tell`, `api.glance`, ~130 ms):**
  - `ts = api.things(img=None)` -> `[{'id','x','y','cx','cy','w','h','vx','vy','area'}, ...]` (~20 ms local foreground finder with stable IDs).
  - `hit, p = api.which(question, things=None, img=None)` -> `(thing | None, confidence)`: numbers every thing on screen and asks the eye which tag matches. **Use `which()` to click/pick objects** (far more exact than raw boxes).
  - `pairs = api.each(question, things=None, img=None)` -> `[(thing, p), ...]`: asks one yes/no question about every tagged thing at once (~130 ms) for counting, sorting, or good vs bad; cache under `thing['id']`.
  - `ans = api.tell(question, options=None, at=None, img=None)` -> `{'answer','p','probs','ok'}`: yes/no (`options=None`) or multiple choice (`options=['left','right']` or `[str(n) for n in range(21)]`) on the whole screen or zoomed crop `at=(cx, cy, r)` / thing dict.
  - `hit = api.glance(what=None, img=None, min_p=0.5)` -> `{'x','y','cx','cy','w','h','p'}` or `None`: locates a zone or text line that is not a discrete thing; follow clicks with `api.wait_change(img, 0.6)`.
  - `locs = api.jev.locate(img, {"target": "visual description of element"})` -> `{present, p_present, cx, cy, x0, y0, x1, y1, w, h}` in pixel coords.
  - `api.jev.noul(state, "Does the update satisfy the condition?", img=None)` or single-key dict `{"is_match": "..."}` -> `{ok, p, yes, no, uncertain, results}` (multi-key dict returns `results[k] -> {p, yes, no, uncertain}`).
  - `api.jev.choice(state, instructions, {"opt_a": "meaning A", "opt_b": "meaning B"}, img=None, null_question=...)`
  - `api.jev.classify_event(state, target_desc="exact user condition", decoy_desc="near-miss or unrelated update")` -> `{is_target, is_decoy, p_target, p_decoy, choice}`
  - `api.jev.score(state, instructions, ["level 0", "level 1", "level 2"], img=None)` / `api.jev.ask(state, questions_dict, images={"screen": img})`
  - Fallback free-text oracle: `api.judge(question, text="", img=None)`.

- **Non-Blocking Cortex & Lifecycle:**
  - `deploy_cortex` runs `def tick(api, state):` continuously in the background while you reason; call `api.signal("reason", info)` to wake yourself without pausing `tick()`, and `patch_cortex` to update `state` or hot-swap `tick()`.
  - `api.sleep(ms)` / `api.log(msg)` / `api.elapsed_s` / `api.remaining_s` / `api.escalate("reason")` / `api.done("summary")`.

### General Principles
1. **Read the full task carefully** and satisfy every stated requirement and constraint before calling `finish`.
2. **Minimize LLM round-trips during live execution:** batch up to 20 immediate UI actions in ONE `act` call (actions stream live as tokens arrive through `SecondLifeExecutor`), use verified form/dropdown helpers (`fill_form`, `choose`, `fill_verify`, `edit_inline_cell`), and run continuous polling, empirical rule discovery, or visual control loops inside ONE `deploy_reflex` or `deploy_cortex` so there are zero LLM pauses between state verification and final commit.
3. **Never rewrite preloaded prelude functions:** if pre-flight already loaded helper functions in scope, call them concisely with observed parameters.
4. **Verify state and assumptions empirically:** re-check DOM after critical actions, dismiss blocking dialogs before interacting with controls behind them, and on visual/canvas tasks use `probe_action`, `dream_surprise`, or `debug_frame` early if observed outcomes diverge from expectations rather than running blindly. On continuously updating interfaces, re-verify all required conditions right before clicking a final/terminal commit action (ideally inside the same reflex loop with zero LLM think-gap between verification and commit) and keep conservative margins below hard physical/rate limits.
5. **Inspect all live updates:** when monitoring a dynamic DOM feed, inspect `diff["new_lines"]`, `diff["new_alerts"]`, and `diff["new_elements"]` together, using `api.jev.classify_event` or `api.jev.noul` to filter non-matching updates cleanly in-loop without unnecessary escalations.
"""


STRATEGIST_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "act",
            "description": "Execute a fast sequence of 1-10 immediate browser actions and return fresh DOM + screenshot.",
            "parameters": {
                "type": "object",
                "properties": {
                    "actions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {
                                    "type": "string",
                                    "enum": ["click_el", "click", "fill_el", "fill_verify", "edit_inline_cell", "choose", "select_el", "close_modals", "key", "key_hold", "type_text", "scroll", "wait_ms"],
                                },
                                "uid": {"type": "string"},
                                "x": {"type": "number"},
                                "y": {"type": "number"},
                                "value": {"type": "string"},
                                "submit": {"type": "boolean"},
                                "key": {"type": "string"},
                                "ms": {"type": "number"},
                                "dx": {"type": "number"},
                                "dy": {"type": "number"},
                            },
                            "required": ["type"],
                        },
                    }
                },
                "required": ["actions"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "deploy_reflex",
            "description": "Run an AST-sandboxed Python `def run(api):` real-time watcher, visual probe, or closed-loop canvas controller at 10-30 Hz with zero LLM latency.",
            "parameters": {
                "type": "object",
                "properties": {
                    "label": {"type": "string", "description": "Short description of what this reflex watches or controls."},
                    "max_seconds": {"type": "number", "description": "Wall-clock timeout in seconds (1-220)."},
                    "code": {"type": "string", "description": "Python code defining `def run(api): ...` using only allowed modules and `api`."},
                },
                "required": ["label", "max_seconds", "code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_crop",
            "description": "Capture a full-resolution 1:1 crop of a screen region plus its dominant RGB palette.",
            "parameters": {
                "type": "object",
                "properties": {
                    "x": {"type": "integer"},
                    "y": {"type": "integer"},
                    "w": {"type": "integer"},
                    "h": {"type": "integer"},
                },
                "required": ["x", "y", "w", "h"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "wait_and_look",
            "description": "Wait briefly (0.3-5s) and capture a fresh DOM snapshot, screenshot, and 2-frame motion diff.",
            "parameters": {
                "type": "object",
                "properties": {
                    "seconds": {"type": "number"},
                },
                "required": ["seconds"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finish",
            "description": "Declare the task complete once every requirement is verified (or the task page reports ended).",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                },
                "required": ["summary"],
            },
        },
    },
]


def _fmt_el_line(el: dict[str, Any]) -> str:
    flags = []
    if el.get("disabled"):
        flags.append("DISABLED")
    if el.get("checked") is True:
        flags.append("CHECKED")
    if el.get("selected") is True:
        flags.append("SELECTED")
    if el.get("in_modal"):
        flags.append("MODAL")
    if el.get("value"):
        flags.append(f"val={el['value']!r}")
    if el.get("options"):
        opts = [f"{o['label']}{'*' if o.get('selected') else ''}" for o in el["options"][:12]]
        flags.append("opts=[" + ", ".join(opts) + "]")
    flag_s = (" " + " ".join(flags)) if flags else ""
    ctx_s = f" | ctx={el['ctx'][:85]!r}" if el.get("ctx") else ""
    return f"  [{el['uid']}] {el['role']} {el['name']!r} @({el['x']},{el['y']}){flag_s}{ctx_s}"


def _format_dom_for_llm(
    dom: dict[str, Any],
    *,
    max_elements: int = 110,
    prev_dom: dict[str, Any] | None = None,
) -> str:
    """Format live DOM for the Strategist; emits a compact token-saving DELTA when staying on the same view."""
    header = (
        f"URL: {dom.get('url', '')} | Title: {dom.get('title', '')} | Viewport: {dom.get('vw')}x{dom.get('vh')} "
        f"| ScrollY: {dom.get('scroll_y')}/{dom.get('scroll_h')} | t={dom.get('elapsed_s', 0)}s"
    )
    if prev_dom and (prev_dom.get("url") == dom.get("url")) and (prev_dom.get("title") == dom.get("title")):
        prev_lines_list = [ln for ln in (prev_dom.get("text") or "").splitlines() if ln.strip()]
        cur_lines_list = [ln for ln in (dom.get("text") or "").splitlines() if ln.strip()]
        prev_set = set(prev_lines_list)
        cur_set = set(cur_lines_list)
        shared = len(prev_set & cur_set)
        denom = max(1, min(len(prev_set), len(cur_set)))
        # Only use compact delta when >=55% of visible lines remained on the same view
        if len(prev_set) >= 6 and (shared / denom) >= 0.55:
            clock_re = re.compile(r"^\s*\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\s*(?:AM|PM|UTC)?\s*$", re.I)
            added = [ln for ln in cur_lines_list if ln not in prev_set and not clock_re.match(ln)]
            removed_n = sum(1 for ln in prev_lines_list if ln not in cur_set and not clock_re.match(ln))
            prev_by_uid = {e.get("uid"): e for e in (prev_dom.get("elements") or [])}
            cur_els = dom.get("elements") or []
            changed_els = []
            modal_els = []
            for e in cur_els:
                if e.get("in_modal"):
                    modal_els.append(e)
                    continue
                old = prev_by_uid.get(e.get("uid"))
                if old is None or any(
                    old.get(k) != e.get(k) for k in ("name", "value", "disabled", "checked", "selected", "x", "y")
                ):
                    changed_els.append(e)
            lines = [header + " [SAME-VIEW DELTA]"]
            if dom.get("canvas"):
                lines.append(f"CANVAS: {json.dumps(dom['canvas'])}")
            if dom.get("alerts"):
                lines.append("ALERTS/MODALS: " + " | ".join(dom["alerts"][:6]))
            if modal_els:
                lines.append(f"ACTIVE MODAL ELEMENTS ({len(modal_els)}):")
                for el in modal_els[:45]:
                    lines.append(_fmt_el_line(el))
            if changed_els:
                lines.append(f"NEW/CHANGED ELEMENTS ({len(changed_els)} of {len(cur_els)} total):")
                for el in changed_els[:50]:
                    lines.append(_fmt_el_line(el))
            else:
                lines.append(f"ELEMENTS: unchanged ({len(cur_els)} active; prior UIDs still valid)")
            if added:
                lines.append("NEW VISIBLE TEXT:\n" + "\n".join(added)[:3500])
            else:
                lines.append(f"VISIBLE TEXT: unchanged ({removed_n} lines removed)")
            return "\n".join(lines)

    lines = [header]
    if dom.get("canvas"):
        lines.append(f"CANVAS: {json.dumps(dom['canvas'])}")
    if dom.get("alerts"):
        lines.append("ALERTS/MODALS: " + " | ".join(dom["alerts"][:6]))
    els = dom.get("elements") or []
    if els:
        lines.append(f"INTERACTIVE ELEMENTS ({len(els)} total, showing up to {max_elements}):")
        for el in els[:max_elements]:
            lines.append(_fmt_el_line(el))
    text = dom.get("text") or ""
    if text:
        lines.append("VISIBLE TEXT:\n" + text[:7500])
    return "\n".join(lines)


CLAUDE_JSON_PROTOCOL_SUFFIX = """

### Response Format (STRICT JSON ONLY)
Respond with ONLY a single valid JSON object (no markdown outside the JSON object) choosing ONE tool:
1. Direct action batch:
   {"thought": "brief reasoning", "tool": "act", "args": {"actions": [{"type": "click_el", "uid": "e12"}, {"type": "fill_el", "uid": "e15", "value": "100", "submit": false}, {"type": "fill_verify", "uid": "e15", "value": "100"}, {"type": "edit_inline_cell", "uid": "e17", "value": "42"}, {"type": "choose", "uid": "e18", "value": "OptionRegex"}, {"type": "select_el", "uid": "e16", "value": "Option"}, {"type": "close_modals"}, {"type": "click", "x": 400, "y": 300}, {"type": "key", "key": "ArrowRight", "ms": 30}, {"type": "key_hold", "key": "ArrowLeft", "ms": 250}, {"type": "scroll", "x": 640, "y": 450, "dy": 400}, {"type": "wait_ms", "ms": 200}]}}
2. Deploy sandboxed high-Hz reflex script (`def run(api):`):
   {"thought": "brief reasoning", "tool": "deploy_reflex", "args": {"label": "short name", "max_seconds": 60, "code": "def run(api):\\n    ..."}}
3. Zoom into a screen crop at 1:1 resolution + RGB palette:
   {"thought": "brief reasoning", "tool": "inspect_crop", "args": {"x": 100, "y": 100, "w": 300, "h": 200}}
4. Launch non-blocking background Cerebellum (`def tick(api, state):` keeps running while you think!):
   {"thought": "brief reasoning", "tool": "deploy_cortex", "args": {"label": "short name", "hz": 30, "max_seconds": 180, "state": {}, "code": "def tick(api, state):\\n    ..."}}
5. Atomically hot-patch `state` and/or hot-swap `tick` on the running Cerebellum (0 freeze frames!):
   {"thought": "brief reasoning", "tool": "patch_cortex", "args": {"state": {}, "code": "optional new def tick(api, state): ...", "wait_seconds": 30}}
6. Stop background Cerebellum:
   {"thought": "brief reasoning", "tool": "stop_cortex", "args": {}}
7. Brief wait + fresh 2-frame motion diff:
   {"thought": "brief reasoning", "tool": "wait_and_look", "args": {"seconds": 1.5}}
8. Finish ONLY after verifying every requirement is satisfied:
   {"thought": "brief reasoning", "tool": "finish", "args": {"summary": "what was completed and verified"}}
"""


_PLAN_IN_WORDS = (
    "- Also return `\"input_mode\"` as one of `\"click\"`, `\"hold\"`, `\"keys\"`, `\"both\"`, or `\"drag\"` (use `\"hold\"` for press-and-hold timing/charging/inflating tasks), and `\"wait_first\": true/false` "
    "(true ONLY if the player must wait passively without clicking while a preview, clue, or shuffle finishes before the first click).\n"
    "- First decide whether this can be planned before anything is visible. Return `prelude_code` as `\"\"` ONLY for multi-screen web/DOM workflows or static wall-navigation mazes/labyrinths "
    "whose fixed corridors must be read before moving. For ANY timed visual task — steering, dodging, catching, aiming, sorting, timing, matching, counting, reading on-screen text/values, "
    "or clicking targets — write `def solve(api, cfg):` now.\n"
    "- Choose the right eye for the task (or mix both):\n"
    "  A) DECISIONS NEEDING UNDERSTANDING (on-screen text/values/symbols, matching, sorting, counting, memory): do NOT write hand-rolled pixel OCR — ask the ~130 ms visual eye directly:\n"
    "     * `ts = api.things(img)` -> `[{'id','x','y','cx','cy','w','h','vx','vy','area'}, ...]` (~20 ms local finder, persistent `id` across frames); `api.follow(target, img=img)` optionally tracks one moving object across crossings (`seen=False` while overlapped).\n"
    "     * `hit, p = api.which(question, things=None, img=img)` -> `(thing | None, p)`: puts small number tags on every thing and asks which tag matches. **Use `which()` to click/pick a thing** (far more accurate than raw boxes).\n"
    "     * `pairs = api.each(question, things=None, img=img)` -> `[(thing, p), ...]`: asks one yes/no question about every tagged thing at once (~130 ms) for counting, sorting, or good vs bad; remember answers under `thing['id']`.\n"
    "     * `ans = api.tell(question, options=None, at=None, img=img)` -> `{'answer','p','probs','ok'}`: yes/no (`options=None`) or multiple choice on the screen or a crisp zoom `at=(x, y, r)` / thing dict.\n"
    "     * `api.same(a, b, img=img, exact=True, rotated=False)` (~2 ms; `exact=False` ignores overlay numbers; `rotated=True` matches arbitrary 2D rotations while rejecting mirror reflections), `api.match(sample, things=None, img=img, exact=True, rotated=False)` -> `(thing | None, p)`, `api.crop(thing, img=img)`: optional picture matching for fine marks, unlabeled icons, or rotated-vs-mirrored patterns (otherwise prefer `tell`/`which`).\n"
    "     * `hit = api.glance(what=None, img=img)` -> `{'x','y','p'}` or None for zones/text that are not a discrete thing; `img, meta = api.wait_change(img, 0.6)` waits up to 0.6 s for the screen to change after clicking.\n"
    "     What experience says on decision tasks: (1) Instructions, targets, numbers and progress are often PAINTED on the canvas — read them with `tell`/`which`, and re-read them because conditions can change. "
    "(2) Silence loses (rounds can be <3 s): act on the best answer rather than stalling for certainty; wait at most 0.6 s for a change after clicking (for moving targets, find and click immediately). "
    "(3) Split a hard decision into two simple questions (first read the current criterion with `tell`, then pick the matching item with `which`); use `at=(x, y, r)` to read one small symbol cleanly. "
    "(4) If items are shown briefly and then hidden, record WHERE each kind sits (`(x, y)`) via `things` + `tell`/`each` while visible, then click the remembered position when asked.\n"
    "  B) CONTINUOUS STEERING / DODGING / CATCHING / AIMING: you cannot see the screen yet, but your code will not run blind. "
    "Also return `\"look_for\": {\"name\": \"description\", ...}` with one entry per KIND of thing your code must recognise "
    "(2-6 entries; describe what it is in the task's own words; a kind, never 'left', 'right' or 'nearest'), the thing the player controls first. "
    "The moment the task starts the host finds each one in the first frame and calls your `def solve(api, cfg):` at once. "
    "In every loop take a full frame (`img, meta = api.frame()`) and call `api.spot(img, name)`: it returns every thing of that kind in this frame as "
    "{spot}"
    "- `solve` must act from its first frame on with whatever is there and treat the rest as not there yet: NEVER escalate because a kind is still missing. "
    "Assume arrow keys unless the task says otherwise, and check in the first half second that they move the thing you steer. "
    "Do not write a `calibrate` function.\n"
    "- If an unknown scale/timing must be learned and the first try costs less than the round, take one small careful try and update from the result; if one miss ends it, use what is visible first.\n"
    "- Build `solve` on general primitives (`api.world.step`, `api.shadow`, `api.dream`, `api.dream_surprise`, `api.world.probe_action`, `api.world.servo_to`, "
    "`api.world.detect_grid`, `api.world.distance_transform`, `api.cv.*`, `api.jev.*`, `api.debug_frame`).\n"
)


_SPOT_COLOURS = (
    "`[{'cx','cy','w','h','area'}, ...]` in canvas pixels, biggest first, and `[]` while none has turned up; kinds that appear later start to work by themselves. "
    "`cfg['seen'][name]` holds the first sighting `{'x','y','w','h','rgb'}` or None. Follow things from frame to frame yourself; two that touch come back as one.\n"
)
_SPOT_THINGS = (
    "`[{'id','cx','cy','vx','vy','w','h','area'}, ...]` in canvas pixels and pixels per second, biggest first, and `[]` while none has turned up; kinds that appear later start to work by themselves. "
    "Each entry is one connected shape (a two-part target such as a pair of posts comes back as two entries; two things that touch come back as one). "
    "The host looks at every new thing once (~0.3 s) and keeps tracking it by what it is, whatever its colour — so give things that need different actions (good vs bad, each distinct shape) "
    "their own name in `look_for` with a clear description. For internal state inside a spotted object (brightness/glow flashes, gauge fill level, tilt/slope, or tiny printed symbols), "
    "read `img` pixels inside its box directly. `cfg['seen'][name]` holds the first sighting `{'x','y','w','h','rgb'}` or None.\n"
)


# Opt-in: on the open games this text won nothing overall and talked the model into blind plans for a maze (5/6 -> 2/6).
_PLAN_WITH_COUNTS = (
    "- One word can have several looks: `api.spot` follows only the look it found first. `api.others(img)` returns everything of a similar size that none of your names covers, "
    "`[{'cx','cy','vx','vy','w','h','area','kind','still'}, ...]`: `kind` is a number per look and stays the same from frame to frame, `still` things never moved (mostly labels and scenery). "
    "Use it whenever the task says that things differ or something unexpected may be about.\n"
    "- Scores are usually painted on the canvas and are NOT in `api.dom()['text']`. If progress or mistakes are counted, also return "
    "`\"counters\": {\"name\": {\"what\": \"what it counts\", \"of\": highest number}, ...}` (at most 4, `of` from the task, e.g. how many are needed or allowed). "
    "`api.counts[name]` is then the painted number, or None until it has been read, and `api.count_changes()` returns what changed since you last asked as "
    "`[{'name','from','to','at_s'}, ...]`. It follows the screen by about 0.3 s, so put a change down to what you touched 0.1 to 0.6 s before. "
    "That is how to find out what is good and what is bad when the task does not say, and to notice when a rule flips; a counter that is None is never a reason to stop.\n"
)


_WHILE_YOU_THINK = (
    "\n\nTHE PICTURE YOU SEE IS OLD WHEN YOUR CODE STARTS: the task goes on for the 5-20 s your answer takes. All of it is filmed. "
    "`for p in api.past(): img, ago = p['img'], p['ago']` goes through every picture that differed since the one you see, oldest first, in the same pixels as `api.frame()`; "
    "`ago` is how many seconds before now it was. `api.past(last_s=30)` goes further back. Whatever is shown only for a while (a light, a sequence, a code, a card, a hint) must be read from there first; "
    "then carry on live with `api.frame()`. Never wait for something you can already see above: by then it is over.\n"
)


def find_self_by_sight(jev: _jev_s1.JevSystemOne, task: str) -> Callable[[np.ndarray], tuple[float, float] | None]:
    """One ~0.1 s look at a frame: where is the thing this task has me steer?"""

    def look(img: np.ndarray) -> tuple[float, float] | None:
        res = jev.locate(
            img,
            {"player": "the one object the player steers, as named in the context"},
            context=task,
            present_thresh=0.3,
            timeout_s=2.0,
        )
        me = res.get("player") or {}
        return (float(me["cx"]), float(me["cy"])) if me.get("present") else None

    return look

class LiveAgent:
    """End-to-end dual-system real-time agent orchestrating LiveBrowser + ReflexSandbox."""

    def __init__(
        self,
        browser: LiveBrowser,
        client: ModelClient,
        *,
        provider: str = "claude",
        model: str = "claude-opus-5-6",
        fast_model: str = "claude-sonnet-5-6",
        effort: str = "low",
        max_turns: int = 35,
        max_seconds: float = 310.0,
        log_file: Path | None = None,
        rehearse: bool = False,
        rehearse_worlds: int = 1,
        rehearse_rounds: int = 2,
        rehearse_seeds: int = 4,
        rehearse_budget_s: float = 52.0,
        lessons_file: Path | str | None = None,
        theories_file: Path | str | None = None,
        verify_finish: bool = False,
        log_web_calibration: bool = False,
        survival_cerebellum: bool = False,
        word_sight: bool = True,
        painted_counts: bool = False,
        object_permanence: bool = True,
        keep_filming: bool = True,
    ) -> None:
        self.browser = browser
        self.client = client
        self.provider = provider
        self.model = model
        self.fast_model = fast_model
        self.effort = effort
        self.max_turns = max_turns
        self.max_seconds = max_seconds
        self.log_file = Path(log_file) if log_file else None
        self.rehearse = bool(rehearse)
        self.rehearse_worlds = max(1, int(rehearse_worlds))
        self.rehearse_rounds = max(1, int(rehearse_rounds))
        self.rehearse_seeds = max(1, int(rehearse_seeds))
        self.rehearse_budget_s = max(20.0, float(rehearse_budget_s))
        self.lessons_file = Path(lessons_file) if lessons_file else None
        self.theories_file = Path(theories_file) if theories_file else None
        self.verify_finish = bool(verify_finish)
        self.log_web_calibration = bool(log_web_calibration)
        self.survival_cerebellum = bool(survival_cerebellum)
        self.word_sight = bool(word_sight)
        self.painted_counts = bool(painted_counts)
        self.object_permanence = bool(object_permanence)
        self.keep_filming = bool(keep_filming)
        self._camera: _camera.Camera | None = None
        self._go_back: Callable[[], None] = lambda: None  # ends the right of way the browser gave us while something moves
        self._sight: _word_sight.WordSight | None = None
        self._painted: _painted_counts.PaintedCounts | None = None
        self._learned_block = (
            _lesson_evolution.LessonStore(self.lessons_file).render_prompt_block(max_lessons=6)
            if self.lessons_file is not None
            else ""
        )
        self.stop_event = threading.Event()
        self.judge_cache: dict[str, str] = {}
        self._claude_main: ClaudeStreamSession | None = None
        self._claude_fast: ClaudeStreamSession | None = None
        self._claude_spine: ClaudeStreamSession | None = None
        self._claude_canvas: ClaudeStreamSession | None = None
        self._cortex: _cortex.CortexRuntime | None = None
        self._survival_bridge: _survival_cerebellum.SurvivalCortexBridge | None = None
        self.world: _hyper_world.HyperWorld = _hyper_world.HyperWorld()
        self.jev: _jev_s1.JevSystemOne = _jev_s1.JevSystemOne(shared_stats=client)
        self._second_life = _second_life.SecondLifeExecutor(browser)
        self._last_rehearsal: dict[str, Any] | None = None
        self._last_web_calibration: dict[str, Any] | None = None

    def _stop_cortex(self) -> dict[str, Any] | None:
        br = self._survival_bridge
        self._survival_bridge = None
        cx = self._cortex
        self._cortex = None
        if br is not None:
            try:
                snap = br.snapshot()
                br.stop()
                return snap
            except Exception:
                pass
        if cx is not None:
            return cx.stop()
        return None

    def _exec_one_action(self, act: dict[str, Any]) -> dict[str, Any]:
        t = act.get("type")
        try:
            if t == "click_el":
                uid_s = str(act["uid"])
                cur_el = next((e for e in (self.browser.sense_dom().get("elements") or []) if e.get("uid") == uid_s), None)
                if cur_el is not None and (str(cur_el.get("tag") or "").lower() == "canvas" or str(cur_el.get("role") or "").lower() == "application"):
                    r = self.browser.click_el(uid_s)
                else:
                    r = self._second_life.click_verified(uid_s, allow_retry_on_no_effect=True)
            elif t == "click":
                r = self.browser.click(float(act["x"]), float(act["y"]))
            elif t == "fill_el":
                r = self._second_life.fill_verified(str(act["uid"]), str(act.get("value", "")), submit=bool(act.get("submit", False)))
            elif t == "fill_verify":
                r = self._second_life.fill_verified(str(act["uid"]), str(act.get("value", "")), submit=bool(act.get("submit", False)))
            elif t == "edit_inline_cell":
                r = self._second_life.fill_verified(str(act["uid"]), str(act.get("value", "")))
            elif t == "choose":
                r = self._second_life.choose_verified(str(act["uid"]), str(act.get("value", "")))
            elif t == "select_el":
                r = self._second_life.choose_verified(str(act["uid"]), str(act.get("value", "")))
            elif t == "close_modals":
                r = self._second_life._dismiss_safe_obstruction(self.browser.sense_dom(), target_in_modal=False)
                if not r.get("cleared"):
                    r = self.browser.key("Escape", hold_ms=35)
                else:
                    r = {"ok": True, **r}
            elif t == "key":
                r = self.browser.key(str(act["key"]), hold_ms=int(act.get("ms", 45)))
            elif t == "key_hold":
                r = self.browser.key(str(act["key"]), hold_ms=int(act.get("ms", 200)))
            elif t == "type_text":
                r = self.browser.type_text(str(act.get("value", "")))
            elif t == "scroll":
                r = self.browser.scroll(float(act.get("x", 640)), float(act.get("y", 450)), float(act.get("dx", 0)), float(act.get("dy", 350)))
            elif t == "wait_ms":
                time.sleep(min(float(act.get("ms", 200)), 5000.0) / 1000.0)
                r = {"ok": True}
            else:
                r = {"ok": False, "reason": f"unknown_action:{t}"}
        except Exception as exc:
            r = {"ok": False, "reason": str(exc)}
        return {"type": t, **r}

    def _fast_judge_fn(self) -> Any:
        if self.provider != "claude":
            return None

        def _call(prompt: str, img_b64: str | None) -> str:
            if self._claude_fast is None:
                self._claude_fast = ClaudeStreamSession(
                    model=self.fast_model,
                    system_prompt="You are a fast, exact semantic classifier and visual judge. Answer in as few words as possible.",
                    effort="low",
                    shared_stats=self.client,
                )
            return self._claude_fast.ask(prompt, image_b64=img_b64, timeout=18.0)

        return _call

    def _trace(self, kind: str, data: dict[str, Any]) -> None:
        if self.log_file is None:
            return
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        rec = {"t": round(time.monotonic() - self.browser.started_at, 3), "kind": kind, **data}
        with self.log_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")

    def _prune_old_images(self, messages: list[dict[str, Any]], keep_last: int = 2) -> None:
        img_indices = []
        for idx, m in enumerate(messages):
            c = m.get("content")
            if isinstance(c, list) and any(isinstance(p, dict) and p.get("type") == "image_url" for p in c):
                img_indices.append(idx)
        for idx in img_indices[:-keep_last]:
            c = messages[idx]["content"]
            messages[idx]["content"] = [
                {"type": "text", "text": "[earlier screenshot omitted for token efficiency]"}
                if (isinstance(p, dict) and p.get("type") == "image_url")
                else p
                for p in c
            ]

    def _capture_observation(
        self,
        *,
        motion_probe: bool = False,
        include_image: bool = True,
        initial_frame: tuple[np.ndarray, dict[str, Any]] | None = None,
    ) -> tuple[dict[str, Any], str | None, dict[str, Any] | None]:
        dom = self.browser.sense_dom()
        if dom.get("has_password"):
            return dom, None, None
        if self._camera is not None:
            self._camera.model_looks()
        has_canvas = bool(
            dom.get("canvas")
            and dom["canvas"].get("tag") == "canvas"
            and dom["canvas"].get("area_ratio", 0) >= 0.15
        )
        motion_info: dict[str, Any] | None = None
        f2_arr: np.ndarray | None = None
        # Stage-0 Rust HyperWorld Compile: 3-frame micro-burst (160ms total) + SoMO overlay on interactive canvases
        if motion_probe and has_canvas:
            t_b0 = time.monotonic()
            if initial_frame is not None:
                f1, meta1 = initial_frame
            else:
                f1, meta1 = self.browser.sense_frame(canvas_direct=True)
            t_f1 = time.monotonic()
            time.sleep(0.08)
            f2_mid, _ = self.browser.sense_frame(canvas_direct=True)
            t_f2 = time.monotonic()
            time.sleep(0.08)
            f2_arr, _ = self.browser.sense_frame(canvas_direct=True)
            t_f3 = time.monotonic()
            self.world = _hyper_world.HyperWorld(step_px=2)
            wsnap = self.world.compile_burst([(f1, t_f1), (f2_mid, t_f2), (f2_arr, t_f3)])
            dbs = VisionKit.diff_blobs(f1, f2_arr, thresh=20, min_area=6, downsample=2)
            motion_info = {
                "frame_shape": list(f2_arr.shape),
                "frame_meta": meta1,
                "burst_ms": round((time.monotonic() - t_b0) * 1000.0, 1),
                "moving_blobs_count": len(dbs),
                "moving_blobs_top8": dbs[:8],
                "canvas_palette": VisionKit.dominant_colors(f2_arr, step=4, quant=16, top_k=10),
                "hyperworld_digest": self.world.digest_text(max_items=8),
                "hyperworld_grid": wsnap.get("grid"),
            }
        b64 = None
        if motion_probe and has_canvas and f2_arr is not None:
            # Send Set-of-Motion-Objects (SoMO) annotated screenshot so VLM reads exact coords/velocities in 1 glance
            somo_arr = self.world.annotate_frame(f2_arr)
            im = Image.fromarray(somo_arr)
            if max(im.size) > 800:
                im.thumbnail((800, 800), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=70)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        elif include_image or has_canvas:
            b64, _ = self.browser.screenshot_b64(max_dim=800 if has_canvas else 900, quality=62)
        return dom, b64, motion_info

    def _run_act_batch(self, actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for act in actions[:20]:
            if self.stop_event.is_set():
                break
            r = self._exec_one_action(act)
            results.append(r)
            if not r.get("ok"):
                break
            time.sleep(0.012)
        return results

    def _run_claude_loop(self, task_prompt: str, t0: float, deadline: float) -> tuple[str, str]:
        # Pre-warm clean Opus 5.6 strategist, Sonnet 5.6 fast oracle, and fast spine BEFORE clicking Start task!
        # Rehearsal runs in its OWN throwaway session so live `_claude_main` starts at ~2k tokens (5-8s/turn)
        # instead of carrying 70k+ tokens of stale rehearsal drafts into a ticking live episode!
        _sys_prompt = STRATEGIST_SYSTEM_PROMPT + self._learned_block + CLAUDE_JSON_PROTOCOL_SUFFIX
        self._claude_main = ClaudeStreamSession(
            model=self.model,
            system_prompt=_sys_prompt,
            effort=self.effort,
            shared_stats=self.client,
        )
        self._claude_fast = ClaudeStreamSession(
            model=self.fast_model,
            system_prompt="You are a fast, exact semantic classifier and visual judge. Answer in as few words as possible.",
            effort="low",
            shared_stats=self.client,
        )
        self._claude_spine = ClaudeStreamSession(
            model=self.fast_model,
            system_prompt=_sys_prompt,
            effort="low",
            shared_stats=self.client,
        )
        # Pre-warm Jev 1.16 TLS keep-alive AND live Claude fast/spine subprocesses in background while clock=0.0s!
        _jev_warm_t: threading.Thread | None = None
        if self.jev.available:
            _jev_warm_t = threading.Thread(
                target=lambda: self.jev.noul("ready", "Is this text non-empty?", timeout_s=4.0),
                name="tp-jev-warm",
                daemon=True,
            )
            _jev_warm_t.start()
        _warm_threads: list[threading.Thread] = []
        try:
            _wb = io.BytesIO()
            Image.new("RGB", (32, 32), (64, 64, 64)).save(_wb, format="JPEG", quality=60)
            _warm_b64 = base64.b64encode(_wb.getvalue()).decode("ascii")

            def _warm_one(sess: Any, prompt_txt: str) -> None:
                try:
                    sess.ask(prompt_txt, image_b64=_warm_b64, timeout=24.0)
                except Exception:
                    pass

            for _wn, _ws, _wp in (
                ("tp-fast-warm", self._claude_fast, "Warmup only. Reply: ok"),
                ("tp-spine-warm", self._claude_spine, 'Warmup ping before task starts. Reply with {"note":"ready"}.'),
            ):
                if _ws is not None:
                    _wt = threading.Thread(target=_warm_one, args=(_ws, _wp), name=_wn, daemon=True)
                    _wt.start()
                    _warm_threads.append(_wt)
        except Exception:
            pass
        is_tide = hasattr(self.browser, "fetch_sheet") and hasattr(self.browser, "start_eye")
        prelude_code = ""
        prelude_plan = ""
        prelude_fns: list[str] = []
        initial_dom: dict[str, Any] = {}
        first_canvas_frame: tuple[np.ndarray, dict[str, Any]] | None = None
        calibrate_smoke_ok = False
        pf_input_mode = ""
        pf_wait_first = False
        pf_wait_known = False

        def _dry_run_calibrate(ptree_obj: ast.Module, fns_list: list[str]) -> tuple[bool, str]:
            if "calibrate" not in fns_list:
                return False, ""
            try:
                _dry_ns: dict[str, Any] = {
                    "__builtins__": _make_safe_builtins(lambda *a, **kw: None),
                    "np": np, "math": math, "re": re, "time": time,
                    "collections": collections, "heapq": heapq,
                    "itertools": itertools, "functools": functools,
                    "statistics": statistics, "json": json,
                    "Image": Image, "VisionKit": VisionKit,
                }
                exec(compile(ptree_obj, "<terppilot-prelude-dry>", "exec"), _dry_ns, _dry_ns)
                _cal_fn = _dry_ns.get("calibrate")
                if not callable(_cal_fn):
                    return False, "calibrate is not callable"
                _cal_res = _cal_fn(np.zeros((480, 640, 3), dtype=np.uint8))
                if (_cal_res is None) or isinstance(_cal_res, dict):
                    return True, ""
                return False, f"calibrate returned {type(_cal_res).__name__}, expected dict or None"
            except Exception as _dry_exc:
                err_s = str(_dry_exc)[:180]
                self._trace("preflight_calibrate_dryrun_fail", {"error": err_s})
                return False, err_s

        def _validate_and_heal_prelude(cand_src: str, heal_sess: ClaudeStreamSession | None = None) -> tuple[str, list[str], bool]:
            """Validate AST + calibrate dry-run at t=0.000s; on sandbox/syntax typo, self-heal once before Start."""
            src = cand_src
            asker = heal_sess if heal_sess is not None else self._claude_main
            for attempt in range(2):
                err_msg = ""
                try:
                    pt = validate_reflex_ast(src, require_run=False)
                    fns = [n.name for n in pt.body if isinstance(n, ast.FunctionDef)]
                    missing = undefined_names(src)
                    if missing and attempt == 0:
                        raise SandboxViolation(
                            f"these names are used but never defined: {', '.join(missing)} (`api` exists only as the parameter of `solve`; pass it on)"
                        )
                    cal_ok, cal_err = _dry_run_calibrate(pt, fns)
                    if not cal_err:
                        return src, fns, cal_ok
                    err_msg = f"calibrate() dry-run failed on 480x640 uint8 frame: {cal_err}"
                except Exception as exc_v:
                    err_msg = str(exc_v)[:220]
                if attempt == 0 and asker is not None:
                    self._trace("preflight_prelude_heal", {"error": err_msg})
                    try:
                        fix_raw = asker.ask(
                            f"PRE-FLIGHT FIX (still t=0.0s before Start): Your `prelude_code` failed validation:\n"
                            f"{err_msg}\n"
                            "Fix ONLY that violation (no dunders, no getattr/setattr/globals/locals/vars, valid syntax, "
                            "safe `calibrate(frame)` returning dict or None) and return ONE JSON object: "
                            '{"prelude_code": "..."}.',
                            timeout=40.0,
                        )
                        fixed = str((_extract_json_object(fix_raw) or {}).get("prelude_code") or "").strip()
                        if fixed:
                            src = fixed
                            continue
                    except Exception:
                        pass
                raise SandboxViolation(err_msg)
            return "", [], False

        if is_tide:
            # Tide protocol: GET /sheet does NOT start the episode clock (POST /look {} starts it!).
            # Synthesize pre-flight plan & prelude_code at t=0.000s before the clock begins!
            tide_b: Any = self.browser
            sheet = getattr(tide_b, "sheet", None) or tide_b.fetch_sheet()
            keys_hint = ((sheet.get("actions") or {}).get("keys")) or []
            lim_s = ((sheet.get("limits") or {}).get("time_s")) or self.max_seconds
            scr = sheet.get("screen") or {}
            sheet_summary = (
                f"Screen: {scr.get('width', 1920)}x{scr.get('height', 1080)} | Time limit: {lim_s}s | "
                f"Mode: {(sheet.get('rules') or {}).get('mode', 'streaming')} | "
                f"Allowed keys: {keys_hint or 'any'}"
            )
            try:
                _tide_pf_sess = (
                    ClaudeStreamSession(model=self.model, system_prompt=_sys_prompt, effort=self.effort, shared_stats=self.client)
                    if self.rehearse
                    else self._claude_main
                )
                try:
                    assert _tide_pf_sess is not None
                    pf_raw = _tide_pf_sess.ask(
                        "PRE-FLIGHT (clock has not started yet). Read the task carefully and return ONE JSON object:\n"
                        '{"plan": "3-6 concise bullets covering requirements and constraints", '
                        '"prelude_code": "optional pure-Python helper functions using only np/math/re/time/collections/heapq/VisionKit/api (no dunders/getattr/setattr/globals/locals/vars)"}.\n'
                        "Guidelines:\n"
                        "- If the task describes a continuous visual/canvas control problem, define `def calibrate(frame): -> dict | None` "
                        "(infers layout/geometry/colors from Frame 0 in <5 ms, returning None if uncertain) alongside `def solve(api, cfg):` "
                        "built on general primitives (`api.world.step`, `api.shadow`, `api.dream`, `api.dream_surprise`, `api.world.probe_action`, `api.world.servo_to`, "
                        "`api.world.detect_grid`, `api.world.distance_transform`, `api.cv.*`, `api.jev.*`, `api.debug_frame`).\n"
                        "- Verify early action effects empirically (`probe_action` / `dream_surprise`) and call `api.debug_frame(...)` + `api.escalate(...)` "
                        "within 5s if zero progress or reality diverges from expectations (NEVER spin blind until timeout).\n"
                        "- For exploratory multi-screen web workflows where controls must be seen first, leave `prelude_code` as `\"\"`.\n\n"
                        f"ENVIRONMENT:\n{sheet_summary}\n\nTASK:\n{task_prompt}",
                        timeout=90.0,
                    )
                    pf = _extract_json_object(pf_raw)
                    prelude_plan = str((pf or {}).get("plan") or "").strip()
                    cand = str((pf or {}).get("prelude_code") or "").strip()
                    if cand:
                        prelude_code, prelude_fns, calibrate_smoke_ok = _validate_and_heal_prelude(cand, heal_sess=_tide_pf_sess)
                        if self.rehearse and calibrate_smoke_ok and "solve" in prelude_fns and self._claude_fast is not None:
                            def _make_world_asker(_wi: int) -> Any:
                                def _ask(prompt_w: str) -> str:
                                    s_w = ClaudeStreamSession(
                                        model=self.fast_model,
                                        system_prompt="Return ONLY one valid JSON object.",
                                        effort="low",
                                        shared_stats=self.client,
                                    )
                                    try:
                                        return s_w.ask(prompt_w, timeout=65.0)
                                    finally:
                                        s_w.close()
                                return _ask

                            r_res = _rehearsal.rehearse_prelude(
                                task_prompt,
                                prelude_code,
                                solver_ask_fn=lambda p: _tide_pf_sess.ask(p, timeout=85.0),
                                world_ask_factory=_make_world_asker,
                                extract_json_fn=_extract_json_object,
                                validate_ast_fn=validate_reflex_ast,
                                safe_builtins_fn=_make_safe_builtins,
                                vision_kit=VisionKit,
                                n_worlds=self.rehearse_worlds,
                                max_rounds=self.rehearse_rounds,
                            )
                            if r_res.best_code and r_res.best_code != prelude_code:
                                prelude_code, prelude_fns, calibrate_smoke_ok = _validate_and_heal_prelude(r_res.best_code, heal_sess=_tide_pf_sess)
                            self._trace("preflight_rehearsal_done", {"wins": r_res.best_wins, "total": r_res.total_episodes, "worlds": r_res.worlds_built, "rounds": r_res.rounds_run, "elapsed_s": r_res.elapsed_s, "tide": True})
                finally:
                    if self.rehearse and _tide_pf_sess is not None and _tide_pf_sess is not self._claude_main:
                        _tide_pf_sess.close()
                    self._trace("preflight_prelude_ready", {"len": len(prelude_code), "fns": prelude_fns, "calibrate_smoke_ok": calibrate_smoke_ok, "tide": True})
                    if self.log_file is not None:
                        self.log_file.parent.mkdir(parents=True, exist_ok=True)
                        (self.log_file.parent / "prelude.py").write_text(prelude_code, encoding="utf-8")
            except Exception as exc:
                self._trace("preflight_prelude_skip", {"reason": str(exc)[:180], "tide": True})
            # NOW start Tide streaming eye (sends first POST /look {} and starts the episode clock!)
            tide_b.start_eye(timeout_s=25.0)
            t0 = time.monotonic()
            deadline = t0 + self.max_seconds
            initial_dom = self.browser.sense_dom()
            if initial_dom.get("canvas"):
                try:
                    first_canvas_frame = self.browser.sense_frame(canvas_direct=True)
                except Exception:
                    pass
        else:
            self.browser.wait_ready(timeout_s=6.0)
            initial_dom = self.browser.sense_dom()

        if (not is_tide) and initial_dom.get("start_button") and "start task" in task_prompt.lower():
            # Pre-flight library & strategy synthesis BEFORE clicking Start task (0.0s of live task clock!).
            # When `--rehearse` is enabled, generate the 1 independent PracticeEnv on the fast model IN PARALLEL
            # with primary Pre-Flight synthesis under a hard wall-clock budget so Start ALWAYS clicks on time!
            t_pf_start = time.monotonic()
            pf_budget_deadline = t_pf_start + self.rehearse_budget_s
            self._trace("preflight_start", {"rehearse": self.rehearse, "budget_s": self.rehearse_budget_s})
            bg_world_box: dict[str, Any] = {"envs": [], "errs": []}
            bg_world_thread: threading.Thread | None = None
            if self.rehearse and self._claude_fast is not None:
                def _bg_build_worlds() -> None:
                    def _make_world_asker(_wi: int) -> Any:
                        def _ask(prompt_w: str) -> str:
                            rem_w = max(12.0, min(110.0, pf_budget_deadline - time.monotonic() - 10.0))
                            s_w = ClaudeStreamSession(
                                model=self.fast_model,
                                system_prompt="Return ONLY one valid JSON object.",
                                effort="low",
                                shared_stats=self.client,
                            )
                            try:
                                return s_w.ask(prompt_w, timeout=rem_w)
                            finally:
                                s_w.close()
                        return _ask

                    try:
                        envs, errs = _rehearsal.build_practice_worlds(
                            task_prompt,
                            world_ask_factory=_make_world_asker,
                            extract_json_fn=_extract_json_object,
                            validate_ast_fn=validate_reflex_ast,
                            safe_builtins_fn=_make_safe_builtins,
                            n_worlds=self.rehearse_worlds,
                            max_attempts=2 if self.rehearse_budget_s >= 120.0 else 1,
                            deadline=pf_budget_deadline - 10.0,
                        )
                        bg_world_box["envs"] = envs
                        bg_world_box["errs"] = errs
                    except Exception as exc_bg:
                        bg_world_box["errs"] = [f"bg:{type(exc_bg).__name__}:{exc_bg}"]

                bg_world_thread = threading.Thread(target=_bg_build_worlds, name="tp-rehearse-world", daemon=True)
                bg_world_thread.start()

            rehearsal_wins = -1
            rehearsal_total = 0
            rehearsal_error_rate = 0.0
            # Dedicated throwaway Pre-Flight/Rehearsal session when `--rehearse` is enabled so live
            # `_claude_main` stays sparkling clean (~2k tokens, 5-8s/turn) instead of carrying 70k+ tokens of stale drafts!
            pf_session: ClaudeStreamSession | None = (
                ClaudeStreamSession(model=self.model, system_prompt=_sys_prompt, effort=self.effort, shared_stats=self.client)
                if self.rehearse
                else self._claude_main
            )
            try:
                assert pf_session is not None
                pf_to = min(110.0, max(18.0, self.rehearse_budget_s * 0.45 if self.rehearse_budget_s >= 120.0 else self.rehearse_budget_s * 0.72)) if self.rehearse else 95.0
                cal_hint = (
                    "- If the task describes a continuous visual/canvas control problem, define `def calibrate(frame): -> dict` "
                    "(NEVER stub `return None` — dynamically infer layout/geometry/colors from Frame 0 in <5 ms, or return `{'self_ground': True}` "
                    "so `solve(api, cfg)` discovers entities/controls empirically in the first 0.4s via motion-diff & action probes) "
                    "alongside `def solve(api, cfg):` built on general primitives (`api.world.step`, `api.shadow`, `api.dream`, `api.dream_surprise`, "
                    "`api.world.probe_action`, `api.world.servo_to`, `api.world.detect_grid`, `api.world.distance_transform`, `api.cv.*`, `api.jev.*`, `api.debug_frame`).\n"
                    if self.rehearse
                    else (
                        "- If the task describes a continuous visual/canvas control problem, define `def calibrate(frame): -> dict | None` "
                        "(infers layout/geometry/colors from Frame 0 in <5 ms, returning None if uncertain) alongside `def solve(api, cfg):` "
                        "built on general primitives (`api.world.step`, `api.shadow`, `api.dream`, `api.dream_surprise`, `api.world.probe_action`, `api.world.servo_to`, "
                        "`api.world.detect_grid`, `api.world.distance_transform`, `api.cv.*`, `api.jev.*`, `api.debug_frame`).\n"
                    )
                )
                if self.word_sight and not self.rehearse:
                    cal_hint = _PLAN_IN_WORDS.replace("{spot}", _SPOT_THINGS if self.object_permanence else _SPOT_COLOURS)
                    cal_hint += _PLAN_WITH_COUNTS if self.painted_counts else ""
                pf_raw = pf_session.ask(
                    "PRE-FLIGHT (clock has not started yet). Read the task carefully and return ONE JSON object:\n"
                    '{"plan": "3-6 concise bullets covering requirements and constraints", '
                    '"prelude_code": "optional pure-Python helper functions using only np/math/re/time/collections/heapq/VisionKit/api (no dunders/getattr/setattr/globals/locals/vars)"}.\n'
                    "Guidelines:\n"
                    + cal_hint +
                    "- Verify early action effects empirically (`probe_action` / `dream_surprise`), keep your code concise (<8 KB) using built-in `api.cv`/`api.world`/`api.shadow` helpers instead of hand-rolling 150-line Python flood-fill loops, and call `api.debug_frame(...)` + `api.escalate(...)` within 5-6s if zero progress or reality diverges (NEVER spin blind until timeout).\n"
                    "- For exploratory multi-screen web workflows where controls must be seen first, leave `prelude_code` as `\"\"`.\n\n"
                    f"TASK:\n{task_prompt}",
                    timeout=pf_to,
                )
                pf = _extract_json_object(pf_raw)
                prelude_plan = str((pf or {}).get("plan") or "").strip()
                pf_input_mode, pf_wait_first, pf_wait_known = _glance.parse_input_policy(pf)
                cand = str((pf or {}).get("prelude_code") or "").strip()
                look_for = _word_sight.clean_names((pf or {}).get("look_for")) if self.word_sight else {}
                if cand:
                    try:
                        import prelude_lint as _plint
                        cand = _plint.lint(cand)
                    except Exception:
                        pass
                    prelude_code, prelude_fns, calibrate_smoke_ok = _validate_and_heal_prelude(cand, heal_sess=pf_session)
                    if look_for and "solve" in prelude_fns:
                        eye = _things.Things(self.jev, look_for, task_prompt) if self.object_permanence else None
                        self._sight = _word_sight.WordSight(self.jev, look_for, task_prompt, eye)
                        counters = _painted_counts.clean_counters((pf or {}).get("counters")) if self.painted_counts else {}
                        if counters:
                            self._painted = _painted_counts.PaintedCounts(self.jev, counters, task_prompt)
                        self._trace("plan_in_words", {"look_for": look_for, "counters": counters})
                    if self.rehearse and calibrate_smoke_ok and "solve" in prelude_fns:
                        if bg_world_thread is not None:
                            bg_world_thread.join(timeout=max(0.5, pf_budget_deadline - time.monotonic() - 12.0))
                        rem_reh = max(2.0, pf_budget_deadline - time.monotonic())
                        if bg_world_box.get("envs") and rem_reh >= 2.0:
                            r_res = _rehearsal.rehearse_prelude(
                                task_prompt,
                                prelude_code,
                                solver_ask_fn=lambda p: pf_session.ask(p, timeout=max(10.0, pf_budget_deadline - time.monotonic())),
                                extract_json_fn=_extract_json_object,
                                validate_ast_fn=validate_reflex_ast,
                                safe_builtins_fn=_make_safe_builtins,
                                vision_kit=VisionKit,
                                n_worlds=self.rehearse_worlds,
                                seeds_per_world=self.rehearse_seeds,
                                max_rounds=self.rehearse_rounds,
                                pre_built_envs=bg_world_box["envs"],
                                pre_built_errors=bg_world_box["errs"],
                                max_wall_s=rem_reh,
                            )
                            rehearsal_wins = int(r_res.best_wins)
                            rehearsal_total = int(r_res.total_episodes)
                            if r_res.history and rehearsal_total > 0:
                                last_h = r_res.history[-1]
                                rehearsal_error_rate = float(last_h.get("errors", 0)) / float(rehearsal_total)
                            self._last_rehearsal = {
                                "wins": rehearsal_wins,
                                "total": rehearsal_total,
                                "rounds": int(r_res.rounds_run),
                                "predicted_win": bool(rehearsal_total > 0 and rehearsal_wins >= 7),
                            }
                            if r_res.best_code and r_res.best_code != prelude_code:
                                prelude_code, prelude_fns, calibrate_smoke_ok = _validate_and_heal_prelude(r_res.best_code, heal_sess=pf_session)
                            self._trace("preflight_rehearsal_done", {"wins": r_res.best_wins, "total": r_res.total_episodes, "worlds": r_res.worlds_built, "rounds": r_res.rounds_run, "elapsed_s": r_res.elapsed_s, "total_pf_s": round(time.monotonic() - t_pf_start, 2)})
                        else:
                            self._trace("preflight_rehearsal_skip", {"errs": bg_world_box.get("errs"), "rem_s": round(rem_reh, 2)})
                    self._trace("preflight_prelude_ready", {"len": len(prelude_code), "fns": prelude_fns, "calibrate_smoke_ok": calibrate_smoke_ok, "total_pf_s": round(time.monotonic() - t_pf_start, 2)})
                    if self.log_file is not None:
                        self.log_file.parent.mkdir(parents=True, exist_ok=True)
                        (self.log_file.parent / "prelude.py").write_text(prelude_code, encoding="utf-8")
            except Exception as exc:
                self._trace("preflight_prelude_skip", {"reason": str(exc)[:180], "total_pf_s": round(time.monotonic() - t_pf_start, 2)})
            finally:
                if self.rehearse and pf_session is not None and pf_session is not self._claude_main:
                    pf_session.close()
            if self._sight is not None or self.word_sight:
                self.jev.open_connections(4)
            self._go_back = getattr(self.browser, "go_first", lambda: lambda: None)()
            sb = initial_dom["start_button"]
            def _eye_block_now() -> str:
                if not self.word_sight:
                    return ""
                fn_eb = getattr(self.jev, "eye_blocked_reason", None)
                return str(fn_eb() or "") if callable(fn_eb) else ""

            _wj_end = time.monotonic() + 8.0
            for _wt in _warm_threads:
                if self.stop_event.is_set():
                    break
                _wrem = _wj_end - time.monotonic()
                if _wrem <= 0.0:
                    break
                _wt.join(timeout=_wrem)
            # Directly before physical Start press: wait at most 2.0s in all for any open Jev request (e.g. slow warm-up),
            # then block ONLY on a real refusal (402 / open breaker / jev_unavailable), never on a healthy open request!
            _pre_start_wait_end = time.monotonic() + 2.0
            if _jev_warm_t is not None and not self.stop_event.is_set():
                _jev_warm_t.join(timeout=max(0.0, _pre_start_wait_end - time.monotonic()))
            if self.word_sight and not self.stop_event.is_set():
                _w_fn = getattr(self.jev, "wait_inflight", None)
                if callable(_w_fn):
                    _w_fn(timeout_s=max(0.0, _pre_start_wait_end - time.monotonic()))
            _eye_err = _eye_block_now()
            if _eye_err:
                self._trace("infra_error", {"reason": _eye_err})
                return "infra_error", _eye_err
            self._trace("auto_start_task", {"uid": sb["uid"], "x": sb["x"], "y": sb["y"]})

            def _start_current() -> bool:
                return (not self.stop_event.is_set()) and time.monotonic() < deadline and (not _eye_block_now())

            if not _start_current():
                _eb = _eye_block_now()
                if _eb:
                    self._trace("infra_error", {"reason": _eb})
                    return "infra_error", _eb
                return ("stopped", "external_stop") if self.stop_event.is_set() else ("timeout", "preflight_deadline")
            if isinstance(self.browser, LiveBrowser):
                _started = self.browser.click_el(sb["uid"], before_press=_start_current)
            else:
                _started = self.browser.click_el(sb["uid"])
            if not _start_current():
                _eb = _eye_block_now()
                if _eb:
                    self._trace("infra_error", {"reason": _eb})
                    return "infra_error", _eb
                return ("stopped", "external_stop") if self.stop_event.is_set() else ("timeout", "start_deadline")
            if isinstance(_started, dict) and _started.get("ok") is False:
                return "stopped", "start_not_confirmed"
            # Poll tightly (50ms) until the task iframe mounts and renders real UI or non-black canvas pixels
            start_wait_end = time.monotonic() + 15.0
            while time.monotonic() < start_wait_end:
                time.sleep(0.05)
                chk = self.browser.sense_dom()
                txt_low = (chk.get("text") or "").lower()
                if chk.get("start_button"):
                    continue
                if "starting…" in txt_low or "starting..." in txt_low or "loading " in txt_low:
                    continue
                has_cv = bool(chk.get("canvas") and chk["canvas"].get("tag") == "canvas")
                if has_cv:
                    try:
                        arr, meta_c = self.browser.sense_frame(canvas_direct=True)
                        _rgb = arr[:, :, :3]
                        _ch_std = max(float(_rgb[:, :, 0].std()), float(_rgb[:, :, 1].std()), float(_rgb[:, :, 2].std()))
                        _bg = np.median(_rgb[::16, ::16], axis=(0, 1)).astype(np.int16)
                        _non_bg = int(np.count_nonzero(np.max(np.abs(_rgb.astype(np.int16) - _bg), axis=2) >= 24))
                        if _ch_std > 5.0 or _non_bg >= 24:
                            first_canvas_frame = (arr, meta_c)
                            break
                    except Exception:
                        pass
                    continue
                # Non-canvas web task: verify an iframe or real task controls appeared beyond the wrapper
                has_frame_ui = self.browser.eval_js(
                    "(() => { const frs = document.querySelectorAll('iframe'); if (!frs.length) return true;"
                    " for (const fr of frs) { try { const d = fr.contentDocument; if (d && d.readyState === 'complete' && ((d.body && (d.body.innerText||'').trim().length > 20) || d.querySelector('canvas'))) return true; } catch (_) {} } return false; })()"
                )
                if has_frame_ui and (len(chk.get("elements") or []) >= 2 or len(txt_low) > 40):
                    break
            # Reset episode clock & deadline now that the real task clock has actually started (pre-flight is t=0.0s!)
            t0 = time.monotonic()
            deadline = t0 + self.max_seconds

        summary = ""
        ended_reason = "max_turns"
        fast_fn = self._fast_judge_fn()
        turn1_spine_handoff = ""
        tier0_note = ""
        tier0_debug_b64: str | None = None

        # TIER-0 ZERO-MS LAUNCH: if Opus pre-flight synthesized `auto_run(api)` OR a smoke-tested
        # self-calibrating `calibrate(frame) -> cfg` + `solve(api, cfg)` pair, launch IMMEDIATELY at
        # t≈0.15s with ZERO blocking LLM call between Start and the first real action!
        tier0_mode = ""
        rehearsal_crashed = bool(self.rehearse and rehearsal_total > 0 and rehearsal_wins == 0 and rehearsal_error_rate >= 0.5)
        if first_canvas_frame is not None:
            t_look = time.monotonic()
            sight = self._sight
            first_canvas_frame, found = _word_sight.first_game_picture(
                first_canvas_frame, lambda: self.browser.sense_frame(canvas_direct=True), sight.look if sight is not None else None
            )
            if self.keep_filming:
                self._camera = _camera.Camera(lambda: self.browser.sense_frame(canvas_direct=True)[0])
                self._camera.offer(first_canvas_frame[0])
            if sight is not None:
                if sight.things is not None:
                    sight.begin(first_canvas_frame[0], found)
                self._trace("first_look", {"ms": round((time.monotonic() - t_look) * 1000), "found": found, "missing": sight.missing(), "seen": sight.seen})
            if self.word_sight and (not pf_input_mode or not pf_wait_known):
                pf_input_mode, pf_wait_first = _glance.resolve_input_policy(
                    pf_input_mode, pf_wait_first, pf_wait_known, self.jev, task_prompt
                )
            if found or ("solve" in prelude_fns and self.word_sight and not rehearsal_crashed):
                tier0_mode = "sight_solve"
        if tier0_mode:
            pass
        elif "auto_run" in prelude_fns and not rehearsal_crashed:
            tier0_mode = "auto_run"
        elif calibrate_smoke_ok and "calibrate" in prelude_fns and "solve" in prelude_fns and first_canvas_frame is not None and not rehearsal_crashed:
            tier0_mode = "calibrate_solve"

        if tier0_mode and not self.stop_event.is_set():
            self.world = _hyper_world.HyperWorld(step_px=2)
            if first_canvas_frame is not None:
                try:
                    self.world.step(first_canvas_frame[0], ts=time.monotonic(), detect_grid_now=True)
                except Exception:
                    pass
            tier0_entry = (
                "def run(api):\n    return auto_run(api)\n"
                if tier0_mode == "auto_run"
                else "def run(api):\n    return solve(api, {'seen': api.seen})\n"
                if tier0_mode == "sight_solve"
                else (
                    "def run(api):\n"
                    "    img, meta = api.frame(canvas_direct=True)\n"
                    "    cfg = calibrate(img)\n"
                    "    if not isinstance(cfg, dict):\n"
                    "        api.escalate('calibrate_unsure')\n"
                    "    api.log(f'zero_llm_calibrate_ok: {cfg}')\n"
                    "    return solve(api, cfg)\n"
                )
            )
            self._trace("episode_start", {"url": self.browser.sense_dom().get("url"), "tier0_mode": tier0_mode})
            self._trace("tier0_auto_run_start", {"fns": prelude_fns, "mode": tier0_mode})
            rem_t0 = max(2.0, min(180.0, deadline - time.monotonic() - 4.0))
            r0 = run_reflex_sandbox(
                tier0_entry,
                self.browser,
                self.client,
                self.fast_model,
                max_seconds=rem_t0,
                stop_event=self.stop_event,
                judge_cache=self.judge_cache,
                fast_fn=fast_fn,
                initial_dom=self.browser.sense_dom(),
                prelude_code=prelude_code,
                world=self.world,
                jev=self.jev,
                theories_file=self.theories_file,
                sight=self._sight,
                painted=self._painted,
                camera=self._camera,
                task_prompt=task_prompt,
                glance_rescue=(
                    self.word_sight
                    and pf_input_mode == "click"
                ),
                rescue_delay_s=6.0 if pf_wait_first else 0.0,
            )
            tier0_debug_b64 = r0.pop("debug_image_b64", None)
            self._trace(
                "tier0_auto_run_end",
                {
                    **{k: v for k, v in r0.items() if k != "logs"},
                    "has_debug_image": tier0_debug_b64 is not None,
                    "log_tail": r0["logs"][-8:],
                },
            )
            chk_d = self.browser.sense_dom()
            if r0["status"] == "page_ended" or chk_d.get("page_ended"):
                return "page_ended", str(r0.get("reason") or f"completed by Tier-0 {tier0_mode}")
            if r0["status"] == "done":
                tier0_note = (
                    f"\nTIER-0 ZERO-MS `{tier0_mode}` ALREADY RAN AND REPORTED DONE: {json.dumps(r0)}\n"
                    "Verify on the live state below whether every goal requirement is satisfied; if yes, call `finish` immediately!\n"
                )
            elif r0.get("reason") == "calibrate_unsure" and r0.get("actions_taken", 0) == 0:
                # Calibrate cleanly deferred to Frame-0 VLM — keep normal fast-spine Turn 1 active!
                tier0_note = ""
            else:
                _pf_ctx = f"\nPRE-FLIGHT PLAN:\n{prelude_plan[:800]}\n" if prelude_plan else ""
                _pf_fns = f"Preloaded helpers in scope: {prelude_fns}\n" if prelude_fns else ""
                if self._sight is not None:
                    _pf_fns += f"`api.seen` (same as `cfg['seen']`, still filling in): {json.dumps(self._sight.seen)}\n"
                if self._painted is not None:
                    _pf_fns += f"`api.counts` (painted counters, still being read): {json.dumps(self._painted.counts)}\n"
                tier0_note = (
                    f"\nTIER-0 ZERO-MS `{tier0_mode}` RAN FIRST (t=0.15s) AND HANDED OFF: {json.dumps(r0)}\n"
                    f"{_pf_ctx}{_pf_fns}"
                    "Inspect the live screenshot & HUD carefully, diagnose the exact root cause of the handoff, "
                    "and deploy a concise, FIXED reflex/cortex NOW (do NOT blindly re-run the unchanged prelude function!).\n"
                )


        dom, b64, motion = self._capture_observation(motion_probe=True, initial_frame=None if tier0_note else first_canvas_frame)
        if tier0_note:
            if tier0_debug_b64 is not None:
                b64 = tier0_debug_b64
            elif not dom.get("has_password"):
                # Send a crisp full-res screenshot on Tier-0 escalation so HUD labels are legible on Turn 1 without an extra crop turn
                try:
                    b64, _ = self.browser.screenshot_b64(max_dim=1152, quality=80)
                except Exception:
                    pass
        last_seen_dom = dom
        if not tier0_note:
            self._trace("episode_start", {"url": dom.get("url"), "canvas": dom.get("canvas"), "motion": motion})

        # Zero-LLM Turn-1 App Topology X-Ray on multi-tab non-canvas web apps (strictly safe read-only tabs)
        xray_block = ""
        has_big_canvas = bool(
            dom.get("canvas")
            and dom["canvas"].get("tag") == "canvas"
            and dom["canvas"].get("area_ratio", 0) >= 0.15
        )
        if (not has_big_canvas) and any(
            str(e.get("role") or "").lower() == "tab" or bool(e.get("nav_landmark"))
            for e in (dom.get("elements") or [])
        ):
            try:
                topo = _second_life.AppCartographer.map_app(self.browser, max_views=6, settle_ms=35, tabs_only=True)
                xray_block = _second_life.AppCartographer.format_xray(topo)
                if xray_block:
                    self._trace("turn1_app_xray", {"views": topo.get("views_mapped"), "ms": topo.get("elapsed_ms")})
                    dom = self.browser.sense_dom()
                    last_seen_dom = dom
            except Exception as exc:
                self._trace("turn1_app_xray_skip", {"reason": str(exc)[:140]})

        started_note = (
            "\nSTATUS: `Start task` was ALREADY clicked by the harness and the live task/game is RUNNING RIGHT NOW! "
            "Do NOT look for a Start button and do NOT waste Turn 1 on a passive 'look' probe — act immediately!\n"
            if (initial_dom.get("start_button") and "start task" in task_prompt.lower())
            else ""
        )
        prelude_hint = ""
        if prelude_fns and not tier0_note:
            prelude_hint = (
                f"\nPRE-FLIGHT PRELUDE LOADED (functions ready in scope: {prelude_fns}). "
                "DO NOT rewrite these functions on Turn 1 — emit ONLY a 2-12 line `def run(api):` calling them with exact Frame-0/DOM-0 parameters so action begins in <2.5s!\n"
            )
        next_text = f"TASK INSTRUCTION:\n{task_prompt}\n{started_note}{tier0_note}{prelude_hint}\n" + _format_dom_for_llm(dom)
        if xray_block:
            next_text += "\n\n" + xray_block
        if motion:
            hw_dig = motion.get("hyperworld_digest") or ""
            motion_compact = {k: v for k, v in motion.items() if k != "hyperworld_digest"}
            if hw_dig:
                next_text += "\n\n" + hw_dig
            next_text += "\n\nINITIAL HYPERWORLD BURST PROBE:\n" + json.dumps(motion_compact)
        next_img: str | None = b64
        finish_bounces = 0
        self._last_web_calibration = None

        if self.survival_cerebellum and has_big_canvas and not last_seen_dom.get("page_ended"):
            rem_boot = max(2.0, deadline - time.monotonic() - 1.5)
            base_globs_boot = {
                "np": np, "math": math, "re": re, "time": time,
                "collections": collections, "heapq": heapq, "itertools": itertools,
                "functools": functools, "statistics": statistics, "json": json, "Image": Image,
            }
            try:
                br = _survival_cerebellum.SurvivalCortexBridge(
                    api_factory=lambda ev, sig_fn: ReflexAPI(
                        self.browser, self.client, self.fast_model,
                        deadline=time.monotonic() + rem_boot,
                        stop_event=ev,
                        judge_cache=self.judge_cache,
                        fast_fn=fast_fn,
                        initial_dom=last_seen_dom,
                        signal_fn=sig_fn,
                        world=self.world,
                        jev=self.jev,
                        theories_file=self.theories_file,
                    ),
                    validate_fn=validate_reflex_ast,
                    builtins_fn=_make_safe_builtins,
                    release_keys_fn=self.browser.release_all_keys,
                    hz=30.0,
                    max_seconds=rem_boot,
                    base_globals=base_globs_boot,
                    cerebellum=_survival_cerebellum.SurvivalCerebellum(
                        hz=30.0,
                        release_all_fn=self.browser.release_all_keys,
                        find_self_fn=find_self_by_sight(self.jev, task_prompt),
                    ),
                )
                self._survival_bridge = br
                self._cortex = br.runtime
                br.start()
                self._trace("survival_cerebellum_start", {"hz": 30.0, "max_seconds": round(rem_boot, 1)})
            except Exception as exc:
                self._survival_bridge = None
                self._trace("survival_cerebellum_skip", {"error": str(exc)[:140]})

        for turn in range(1, self.max_turns + 1):
            if self.stop_event.is_set():
                ended_reason = "stopped"
                break
            rem = deadline - time.monotonic()
            if rem <= 1.5:
                ended_reason = "timeout"
                break

            # Streaming Token-to-Action Execution: when no background Cortex loop owns the browser,
            # execute completed `"tool": "act"` actions LIVE the exact millisecond each JSON object closes!
            stream_results: list[dict[str, Any]] = []
            stream_q: Any = None
            stream_worker: threading.Thread | None = None
            stream_extractor = _cortex.StreamingActionExtractor()
            can_stream_act = self._cortex is None or not self._cortex.is_alive()
            if can_stream_act:
                import queue as _qmod
                stream_q = _qmod.Queue()

                def _stream_runner() -> None:
                    halted = False
                    while True:
                        item = stream_q.get()
                        if item is None:
                            break
                        if halted or self.stop_event.is_set():
                            continue
                        r_act = self._exec_one_action(item)
                        stream_results.append(r_act)
                        if not r_act.get("ok"):
                            halted = True
                        else:
                            time.sleep(0.012)

                stream_worker = threading.Thread(target=_stream_runner, name="tp-stream-act", daemon=True)
                stream_worker.start()

            def _on_delta(chunk: str) -> None:
                if not can_stream_act or stream_q is None:
                    return
                for act_obj in stream_extractor.feed(chunk):
                    if len(stream_results) < 20:
                        stream_q.put(act_obj)

            # Dual-Brain Parallel Hemispheres:
            # 1) Pre-Flight + Rehearsal (clock=0.0s before Start) AND all non-canvas web apps use primary Opus (`_claude_main`).
            # 2) Live ticking canvas games (`is_visual_canvas == True`) stay continuously on the fast Motor Cortex (`_claude_spine`,
            #    Sonnet 5.6) across Turn 1, post-Tier-0 escalations, and Turn 2+ so repairs land in 4-10s instead of 35-40s Opus
            #    output latency AND never lose conversation memory by switching sessions mid-game!
            is_visual_canvas = bool(
                last_seen_dom.get("canvas")
                and last_seen_dom["canvas"].get("tag") == "canvas"
                and last_seen_dom["canvas"].get("area_ratio", 0) >= 0.15
            )
            use_fast_spine = bool(
                self._claude_spine is not None
                and (
                    is_visual_canvas
                    or (turn == 1 and (not tier0_note) and bool(prelude_fns))
                )
            )
            ask_session = self._claude_spine if use_fast_spine else self._claude_main
            prompt_payload = next_text
            bg_prefrontal_box: dict[str, Any] | None = None
            bg_prefrontal_thread: threading.Thread | None = None
            if use_fast_spine and turn == 1 and (not tier0_note) and prelude_fns:
                prompt_payload = (
                    f"FAST-SPINE TURN 1 LAUNCHER: Pre-flight ALREADY compiled and loaded `prelude_code` in scope:\n"
                    f"```python\n{prelude_code[:4200]}\n```\n"
                    f"PLAN:\n{prelude_plan[:1200]}\n\n"
                    "DO NOT rewrite `prelude_code`! Emit ONLY a tiny 2-12 line `deploy_reflex` (or `deploy_cortex` if `tick` is defined) "
                    "calling the loaded function with the exact Frame-0/DOM-0 parameters observed below so execution starts in <2 seconds!\n\n"
                    + next_text
                )
            elif use_fast_spine and is_visual_canvas and turn == 1 and tier0_note:
                prompt_payload = (
                    "LIVE CANVAS FAST REPAIR (clock is ticking — respond in <8s with concise <75-line code!):\n"
                    "Look at the live screenshot & HUD below, diagnose what went wrong in Tier-0, and IMMEDIATELY deploy "
                    "a self-contained FIXED `deploy_reflex` (or `deploy_cortex` with short `wait_seconds=8`) using the EXACT visual "
                    "coordinates/colors/rules you observe right now (`api.world.step`, `api.shadow`, `api.cv.*`, `api.jev.locate`).\n\n"
                    + next_text
                )
            elif use_fast_spine and is_visual_canvas and turn == 1:
                prompt_payload = (
                    "FAST TURN 1 LAUNCH (target <6s, concise <75-line code):\n"
                    "The live canvas is running now. Emit ONE compact `deploy_reflex` (or `deploy_cortex`) built on "
                    "`api.world.step`, `api.shadow`, `api.dream`, `api.world.probe_action`, `api.world.servo_to`, `api.cv.*`, and `api.jev.locate` "
                    "so closed-loop control starts immediately.\n\n"
                    + next_text
                )
            elif use_fast_spine and is_visual_canvas and turn >= 2:
                prompt_payload = (
                    "LIVE CANVAS FAST FOLLOW-UP (keep code concise <75 lines, respond in <8s!):\n\n"
                    + next_text
                )
            elif turn1_spine_handoff:
                prompt_payload = turn1_spine_handoff + "\n\n" + next_text
                turn1_spine_handoff = ""
            if self._camera is not None and is_visual_canvas:
                prompt_payload += _WHILE_YOU_THINK
            glance_guard: _glance.GlanceGuard | None = None
            if (
                is_visual_canvas
                and self.word_sight
                and self._cortex is None
                and pf_input_mode == "click"
                and ((not pf_wait_first) or (time.monotonic() - t0) >= 6.0)
            ):
                glance_guard = _glance.GlanceGuard(self.browser, self.jev, task_prompt).start()
            try:
                assert ask_session is not None
                ask_to = min(26.0 if use_fast_spine else 55.0, max(10.0, rem))
                try:
                    raw = ask_session.ask(
                        prompt_payload,
                        image_b64=next_img,
                        timeout=ask_to,
                        on_delta=_on_delta if can_stream_act else None,
                    )
                except TimeoutError:
                    if (not use_fast_spine) and self._claude_spine is not None and (deadline - time.monotonic()) > 10.0:
                        self._trace("strategist_fast_fallback", {"turn": turn, "after_s": round(ask_to, 1)})
                        fallback_payload = (
                            f"FAST REPAIR FALLBACK (primary timed out after {ask_to:.0f}s; remaining={max(0, int(deadline - time.monotonic()))}s). "
                            f"TASK:\n{task_prompt}\n\n"
                            + prompt_payload
                        )
                        raw = self._claude_spine.ask(
                            fallback_payload,
                            image_b64=next_img,
                            timeout=min(22.0, max(9.0, deadline - time.monotonic())),
                            on_delta=_on_delta if can_stream_act else None,
                        )
                    else:
                        raise
                if use_fast_spine and turn == 1:
                    if not is_visual_canvas:
                        turn1_spine_handoff = (
                            f"[DUAL-BRAIN HANDOFF: Turn 1 was launched instantaneously by Motor Cortex ({self.fast_model}) "
                            f"(prelude={prelude_fns}) on Frame-0/DOM-0. Motor Cortex response: {raw[:900]}]"
                        )
                    self._trace("fast_spine_turn1", {"model": self.fast_model, "fns": prelude_fns, "visual_canvas": is_visual_canvas, "post_tier0": bool(tier0_note)})
                    # Launch async Prefrontal Opus 5.6 analysis of Frame 0 IN PARALLEL while Motor Cortex runs its reflex
                    # (only when Pre-Flight didn't already run on _claude_main, so Turn 2 never stalls behind it!).
                    if is_visual_canvas and (not prelude_fns) and (not tier0_note) and self._claude_main is not None and next_img is not None:
                        _pf_text = (
                            "PARALLEL PREFRONTAL ANALYSIS (Motor Cortex is ALREADY executing Phase 1 live right now!): "
                            "Study Frame 0 + SoMO below and reply with a 4-bullet terse tactical endgame blueprint "
                            "(exact coordinates, sequence, and failure traps for Phase 2+). Keep reply under 180 words.\n\n"
                            + next_text
                        )
                        _pf_img = next_img
                        _box: dict[str, Any] = {"done": False, "text": ""}
                        bg_prefrontal_box = _box

                        def _run_bg_pf(box: dict[str, Any] = _box) -> None:
                            try:
                                assert self._claude_main is not None
                                out_pf = self._claude_main.ask(_pf_text, image_b64=_pf_img, timeout=35.0)
                                box["text"] = out_pf
                            except Exception as exc_pf:
                                box["error"] = str(exc_pf)[:180]
                            finally:
                                box["done"] = True

                        bg_prefrontal_thread = threading.Thread(target=_run_bg_pf, name="tp-prefrontal-bg", daemon=True)
                        bg_prefrontal_thread.start()
            except TimeoutError as exc:
                if stream_q is not None:
                    stream_q.put(None)
                if stream_worker is not None:
                    stream_worker.join(timeout=2.0)
                self._trace("strategist_timeout", {"turn": turn, "fast_spine": use_fast_spine, "error": str(exc)})
                d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=bool(is_visual_canvas or next_img))
                last_seen_dom = d
                if d.get("page_ended"):
                    ended_reason = "page_ended"
                    break
                # Keep pre-flight prelude hint intact so fallback turn launches immediately without rewriting code!
                _p_hint = (
                    f"Preloaded prelude functions `{prelude_fns}` are STILL in scope — emit ONLY a 3-10 line `deploy_reflex` calling `solve(api, cfg)` NOW!\n"
                    if prelude_fns
                    else ""
                )
                next_text = f"Previous turn timed out; respond concisely NOW.\n{_p_hint}CURRENT STATE (remaining={max(0, int(deadline - time.monotonic()))}s):\n{_format_dom_for_llm(d)}"
                next_img = img_b64
                continue
            finally:
                if glance_guard is not None:
                    g_stats = glance_guard.stop()
                    if g_stats["looks"] > 0:
                        self._trace("glance_guard", {"turn": turn, **g_stats})
                if stream_q is not None:
                    stream_q.put(None)
                if stream_worker is not None:
                    stream_worker.join(timeout=4.0)

            if glance_guard is not None and glance_guard.page_ended:
                ended_reason = "page_ended"
                summary = f"page_ended_during_glance ({glance_guard.clicks} clicks)"
                break

            parsed = _extract_json_object(raw)
            if not parsed or "tool" not in parsed:
                self._trace("strategist_parse_miss", {"turn": turn, "raw": raw[:300]})
                d = self.browser.sense_dom()
                if d.get("page_ended"):
                    ended_reason = "page_ended"
                    summary = raw[:200]
                    break
                next_text = "Respond with ONLY one valid JSON object: {\"thought\": ..., \"tool\": \"act\"|\"deploy_reflex\"|\"deploy_cortex\"|\"patch_cortex\"|\"stop_cortex\"|\"inspect_crop\"|\"wait_and_look\"|\"finish\", \"args\": {...}}."
                next_img = None
                continue

            fn = str(parsed.get("tool") or "")
            _raw_args = parsed.get("args")
            args: dict[str, Any] = _raw_args if isinstance(_raw_args, dict) else {}
            self._trace(
                "strategist_turn",
                {"turn": turn, "thought": str(parsed.get("thought") or "")[:240], "tool": fn, "streamed_actions": len(stream_results)},
            )

            if fn == "finish":
                if (self.verify_finish or self.log_web_calibration) and not is_visual_canvas:
                    try:
                        vr = _web_ghost.verify_before_finish(
                            self.browser,
                            task_prompt,
                            run_xray=bool(self.verify_finish),
                        )
                        cal = {
                            "allow_finish": bool(vr.allow_finish),
                            "confidence_tier": str(vr.confidence_tier),
                            "confidence_score": float(vr.confidence_score),
                            "blockers": list(vr.blockers),
                            "warnings": list(vr.warnings),
                            "elapsed_ms": float(vr.elapsed_ms),
                            "bounced": False,
                        }
                        self._last_web_calibration = cal
                        if self.verify_finish and (not vr.allow_finish) and finish_bounces < 1 and (deadline - time.monotonic()) > 12.0:
                            finish_bounces += 1
                            cal["bounced"] = True
                            self._trace("web_verify_bounce", cal)
                            d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=False)
                            last_seen_dom = d
                            if d.get("page_ended"):
                                self._stop_cortex()
                                ended_reason = "page_ended"
                                summary = "page ended during pre-finish verification"
                                break
                            next_text = (
                                "PRE-FINISH VERIFICATION CAUGHT UNRESOLVED ITEMS (fix these before calling finish):\n"
                                + vr.format_for_llm()
                                + f"\n\nCURRENT STATE (remaining={max(0, int(deadline - time.monotonic()))}s):\n"
                                + _format_dom_for_llm(d)
                            )
                            next_img = img_b64
                            continue
                        self._trace("web_calibration", cal)
                    except Exception as exc:
                        self._trace("web_verify_error", {"error": str(exc)[:160]})
                self._stop_cortex()
                summary = str(args.get("summary") or "completed")
                ended_reason = "finished"
                break
            elif fn == "act":
                self._stop_cortex()
                all_acts = list(args.get("actions") or [])[:20]
                # Only execute actions that were not already dispatched live during token streaming!
                if stream_results:
                    res = list(stream_results)
                    if all(x.get("ok") for x in res) and len(res) < len(all_acts):
                        res.extend(self._run_act_batch(all_acts[len(res) :]))
                else:
                    res = self._run_act_batch(all_acts)
                time.sleep(0.04)
                want_img = (turn % 4 == 0) or any(not x.get("ok") for x in res)
                d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=want_img)
                prev_for_fmt = last_seen_dom
                last_seen_dom = d
                if d.get("page_ended"):
                    ended_reason = "page_ended"
                    summary = "page ended after act"
                    break
                next_text = (
                    f"ACT RESULT (streamed_live={len(stream_results)}):\n{json.dumps(res)}\n\n"
                    f"CURRENT STATE (remaining={max(0, int(deadline - time.monotonic()))}s):\n"
                    f"{_format_dom_for_llm(d, prev_dom=prev_for_fmt)}"
                )
                next_img = img_b64
            elif fn == "deploy_reflex":
                self._stop_cortex()
                rem_now = max(1.0, deadline - time.monotonic() - 1.5)
                req_s = min(float(args.get("max_seconds") or 45.0), rem_now)
                label = str(args.get("label") or "reflex")
                code = str(args.get("code") or "")
                if self.log_file is not None:
                    self.log_file.parent.mkdir(parents=True, exist_ok=True)
                    (self.log_file.parent / f"reflex_t{turn}.py").write_text(code, encoding="utf-8")
                self._trace("reflex_start", {"turn": turn, "label": label, "max_seconds": req_s, "code_len": len(code)})
                r = run_reflex_sandbox(
                    code,
                    self.browser,
                    self.client,
                    self.fast_model,
                    max_seconds=req_s,
                    stop_event=self.stop_event,
                    judge_cache=self.judge_cache,
                    fast_fn=fast_fn,
                    initial_dom=last_seen_dom,
                    prelude_code=prelude_code,
                    world=self.world,
                    jev=self.jev,
                    theories_file=self.theories_file,
                    sight=self._sight,
                    painted=self._painted,
                    camera=self._camera,
                    task_prompt=task_prompt,
                )
                debug_b64 = r.pop("debug_image_b64", None)
                self._trace("reflex_end", {"turn": turn, "label": label, **{k: v for k, v in r.items() if k != "logs"}, "log_tail": r["logs"][-8:]})
                pf_note = ""
                if bg_prefrontal_thread is not None and bg_prefrontal_box is not None:
                    # Join briefly so Opus's parallel background analysis finishes cleanly before Turn 2 uses _claude_main
                    bg_prefrontal_thread.join(timeout=12.0)
                    if bg_prefrontal_box.get("text"):
                        self._trace("prefrontal_bg_ready", {"len": len(bg_prefrontal_box["text"])})
                        pf_note = f"\nPARALLEL PREFRONTAL BLUEPRINT READY:\n{bg_prefrontal_box['text'][:900]}\n"
                want_img = (debug_b64 is None) and ((r["status"] in ("error", "sandbox_violation")) or (turn % 3 == 1) or is_visual_canvas)
                d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=want_img)
                prev_for_fmt = last_seen_dom
                last_seen_dom = d
                if r["status"] == "page_ended" or d.get("page_ended"):
                    ended_reason = "page_ended"
                    summary = r.get("reason") or "page ended"
                    break
                next_text = (
                    f"REFLEX RESULT ({label}):\n{json.dumps(r)}\n{pf_note}\n"
                    f"CURRENT STATE (remaining={max(0, int(deadline - time.monotonic()))}s):\n"
                    f"{_format_dom_for_llm(d, prev_dom=prev_for_fmt)}"
                )
                next_img = debug_b64 or img_b64
            elif fn == "deploy_cortex":
                rem_now = max(1.0, deadline - time.monotonic() - 1.5)
                req_s = min(float(args.get("max_seconds") or 120.0), rem_now)
                hz = float(args.get("hz") or 30.0)
                label = str(args.get("label") or "cortex")
                code = str(args.get("code") or "")
                init_state = args.get("state") if isinstance(args.get("state"), dict) else {}
                if self.log_file is not None:
                    self.log_file.parent.mkdir(parents=True, exist_ok=True)
                    (self.log_file.parent / f"cortex_t{turn}.py").write_text(code, encoding="utf-8")
                base_globs = {
                    "np": np, "math": math, "re": re, "time": time,
                    "collections": collections, "heapq": heapq, "itertools": itertools,
                    "functools": functools, "statistics": statistics, "json": json, "Image": Image,
                }
                try:
                    if self._survival_bridge is not None and self._survival_bridge.runtime.is_alive():
                        full_code = (prelude_code + "\n\n" + code) if prelude_code else code
                        swap_res = self._survival_bridge.patch_cortex(code=full_code, state_updates=init_state)
                        if not swap_res.get("ok"):
                            raise RuntimeError(str(swap_res.get("error") or "survival hot-swap failed"))
                        cx = self._survival_bridge.runtime
                        self._cortex = cx
                        self._trace("cortex_hot_swap", {"turn": turn, "label": label, "swap": swap_res})
                    else:
                        self._stop_cortex()
                        cx = _cortex.CortexRuntime(
                            code=code,
                            initial_state=init_state,
                            api_factory=lambda ev, sig_fn: ReflexAPI(
                                self.browser, self.client, self.fast_model,
                                deadline=time.monotonic() + req_s,
                                stop_event=ev,
                                judge_cache=self.judge_cache,
                                fast_fn=fast_fn,
                                script_source=code,
                                initial_dom=last_seen_dom,
                                signal_fn=sig_fn,
                                world=self.world,
                                jev=self.jev,
                                theories_file=self.theories_file,
                                sight=self._sight,
                                painted=self._painted,
                                camera=self._camera,
                                task_prompt=task_prompt,
                            ),
                            validate_fn=validate_reflex_ast,
                            builtins_fn=_make_safe_builtins,
                            prelude_code=prelude_code,
                            hz=hz,
                            max_seconds=req_s,
                            release_keys_fn=self.browser.release_all_keys,
                            base_globals=base_globs,
                        )
                        self._cortex = cx
                        cx.start()
                        self._trace("cortex_start", {"turn": turn, "label": label, "hz": hz, "max_seconds": req_s})
                    req_wait = float(args.get("wait_seconds") or 10.0)
                    sig = cx.wait_signal(timeout_s=min(req_wait, max(3.0, rem_now * 0.35), rem_now))
                    snap = cx.snapshot_status()
                    self._trace("cortex_signal", {"turn": turn, "label": label, "signal": sig, "ticks": snap["ticks"], "running": snap["running"]})
                    d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=True)
                    prev_for_fmt = last_seen_dom
                    last_seen_dom = d
                    if snap["status"] == "page_ended" or d.get("page_ended"):
                        self._stop_cortex()
                        ended_reason = "page_ended"
                        summary = snap.get("reason") or "page ended"
                        break
                    next_text = (
                        f"CORTEX SIGNAL ({label}, still_running={snap['running']}):\n{json.dumps({'signal': sig, 'cortex': snap})}\n\n"
                        f"CURRENT STATE (remaining={max(0, int(deadline - time.monotonic()))}s):\n"
                        f"{_format_dom_for_llm(d, prev_dom=prev_for_fmt)}"
                    )
                    next_img = img_b64
                except Exception as exc:
                    self._stop_cortex()
                    d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=True)
                    next_text = f"CORTEX START ERROR ({type(exc).__name__}: {exc}). Fix and retry:\n{_format_dom_for_llm(d)}"
                    next_img = img_b64
            elif fn == "patch_cortex":
                rem_now = max(1.0, deadline - time.monotonic() - 1.5)
                if self._cortex is None or not self._cortex.is_alive():
                    d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=True)
                    next_text = f"No running Cortex to patch; use deploy_cortex or deploy_reflex.\n{_format_dom_for_llm(d)}"
                    next_img = img_b64
                else:
                    p_state = args.get("state") if isinstance(args.get("state"), dict) else None
                    p_code = str(args.get("code") or "") or None
                    patch_res = self._cortex.patch(state_updates=p_state, code=p_code)
                    sig = self._cortex.wait_signal(timeout_s=min(float(args.get("wait_seconds") or 30.0), rem_now))
                    snap = self._cortex.snapshot_status()
                    self._trace("cortex_patch", {"turn": turn, "patch": patch_res, "signal": sig, "ticks": snap["ticks"], "swaps": snap["swaps"]})
                    d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=True)
                    prev_for_fmt = last_seen_dom
                    last_seen_dom = d
                    if snap["status"] == "page_ended" or d.get("page_ended"):
                        self._stop_cortex()
                        ended_reason = "page_ended"
                        summary = snap.get("reason") or "page ended"
                        break
                    next_text = (
                        f"CORTEX PATCHED ({json.dumps(patch_res)}, still_running={snap['running']}):\n{json.dumps({'signal': sig, 'cortex': snap})}\n\n"
                        f"CURRENT STATE (remaining={max(0, int(deadline - time.monotonic()))}s):\n"
                        f"{_format_dom_for_llm(d, prev_dom=prev_for_fmt)}"
                    )
                    next_img = img_b64
            elif fn == "stop_cortex":
                snap = self._stop_cortex()
                d, img_b64, _ = self._capture_observation(motion_probe=False, include_image=True)
                last_seen_dom = d
                next_text = f"CORTEX STOPPED:\n{json.dumps(snap)}\n\n{_format_dom_for_llm(d)}"
                next_img = img_b64
            elif fn == "inspect_crop":
                cx, cy = int(args.get("x", 0)), int(args.get("y", 0))
                cw, ch = max(16, int(args.get("w", 200))), max(16, int(args.get("h", 200)))
                arr, _ = self.browser.sense_frame(clip=(cx, cy, cw, ch), canvas_direct=False, fmt="png")
                pal = VisionKit.dominant_colors(arr, step=2, quant=12, top_k=10)
                im = Image.fromarray(arr)
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                next_text = f"CROP [{cx},{cy},{cw},{ch}] PALETTE:\n{json.dumps(pal)}"
                next_img = base64.b64encode(buf.getvalue()).decode("ascii")
            elif fn == "wait_and_look":
                secs = max(0.2, min(5.0, float(args.get("seconds") or 1.0)))
                time.sleep(secs)
                d, img_b64, mot = self._capture_observation(motion_probe=True)
                last_seen_dom = d
                if d.get("page_ended"):
                    ended_reason = "page_ended"
                    summary = "page ended during wait"
                    break
                next_text = f"AFTER WAIT ({secs}s, remaining={max(0, int(deadline - time.monotonic()))}s):\n{_format_dom_for_llm(d)}\nMOTION:\n{json.dumps(mot)}"
                next_img = img_b64
            else:
                next_text = f"Unknown tool {fn!r}. Choose one of: act, deploy_reflex, deploy_cortex, patch_cortex, stop_cortex, inspect_crop, wait_and_look, finish."
                next_img = None

        return ended_reason, summary

    def run(self, task_prompt: str) -> dict[str, Any]:
        """Run one episode to completion (or time limit / external stop)."""
        t0 = time.monotonic()
        deadline = t0 + self.max_seconds

        if self.provider == "claude":
            try:
                ended_reason, summary = self._run_claude_loop(task_prompt, t0, deadline)
            finally:
                self._go_back()
                if self._camera is not None:
                    self._camera.stop()
                if self._claude_main is not None:
                    self._claude_main.close()
                    self._claude_main = None
                if self._claude_fast is not None:
                    self._claude_fast.close()
                    self._claude_fast = None
                if self._claude_spine is not None:
                    self._claude_spine.close()
                    self._claude_spine = None
                self._stop_cortex()
                if self._claude_canvas is not None:
                    self._claude_canvas.close()
                    self._claude_canvas = None
                _eye_blk = ""
                if self.word_sight:
                    _w_fn = getattr(self.jev, "wait_inflight", None)
                    if callable(_w_fn):
                        _w_fn(timeout_s=1.0)
                    _fn_eb = getattr(self.jev, "eye_blocked_reason", None)
                    if callable(_fn_eb):
                        _eye_blk = str(_fn_eb() or "")
                _eye_blk_at = getattr(self.jev, "eye_blocked_at", None) if _eye_blk else None
                if _eye_blk and _eye_blk_at is None:
                    _eye_blk_at = round(time.time(), 3)
                self.jev.close()
            result = {
                "ended_reason": ended_reason,
                "summary": summary,
                "eye_blocked": _eye_blk or None,
                "eye_blocked_at": _eye_blk_at,
                "elapsed_s": round(time.monotonic() - t0, 2),
                "actions": len(self.browser.actions),
                "llm_calls": self.client.calls,
                "input_tokens": self.client.total_input_tokens,
                "output_tokens": self.client.total_output_tokens,
                "cost_usd": round(self.client.total_cost_usd, 5),
                "rehearsal": self._last_rehearsal,
                "web_calibration": self._last_web_calibration,
            }
            self._trace("episode_end", result)
            return result

        # OpenAI / OpenRouter native tool-calling path
        initial_dom = self.browser.sense_dom()
        if initial_dom.get("start_button") and "start task" in task_prompt.lower():
            sb = initial_dom["start_button"]
            self._trace("auto_start_task", {"uid": sb["uid"], "x": sb["x"], "y": sb["y"]})
            self.browser.click_el(sb["uid"])
            time.sleep(0.18)

        dom, b64, motion = self._capture_observation(motion_probe=True)
        last_seen_dom = dom
        self._trace("episode_start", {"url": dom.get("url"), "canvas": dom.get("canvas"), "motion": motion})

        obs_text = f"TASK INSTRUCTION:\n{task_prompt}\n\n" + _format_dom_for_llm(dom)
        if motion:
            obs_text += "\n\nINITIAL 2-FRAME MOTION PROBE (0.32s apart):\n" + json.dumps(motion)
        first_content: list[dict[str, Any]] = [{"type": "text", "text": obs_text}]
        if b64:
            first_content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": STRATEGIST_SYSTEM_PROMPT},
            {"role": "user", "content": first_content},
        ]

        summary = ""
        ended_reason = "max_turns"
        for turn in range(1, self.max_turns + 1):
            if self.stop_event.is_set():
                ended_reason = "stopped"
                break
            rem = deadline - time.monotonic()
            if rem <= 1.5:
                ended_reason = "timeout"
                break

            self._prune_old_images(messages, keep_last=2)
            resp = self.client.chat(
                model=self.model,
                messages=messages,
                tools=STRATEGIST_TOOLS,
                max_tokens=3000,
                temperature=0.0,
                timeout=min(60.0, max(12.0, rem)),
            )
            msg = (resp.get("choices") or [{}])[0].get("message") or {}
            messages.append(msg)
            tool_calls = msg.get("tool_calls") or []
            self._trace("strategist_turn", {"turn": turn, "text": (msg.get("content") or "")[:300], "tools": [tc.get("function", {}).get("name") for tc in tool_calls]})

            if not tool_calls:
                # Model answered in text without calling finish; nudge or check page end
                cur = self.browser.sense_dom()
                if cur.get("page_ended"):
                    ended_reason = "page_ended"
                    summary = str(msg.get("content") or "page ended")
                    break
                messages.append({"role": "user", "content": "Use a tool (`act`, `deploy_reflex`, `wait_and_look`, or `finish`) to proceed."})
                continue

            finished = False
            latest_img_b64: str | None = None
            latest_dom_text = ""
            for tc in tool_calls:
                tc_id = tc.get("id") or f"tc-{turn}"
                fn = (tc.get("function") or {}).get("name")
                raw_args = (tc.get("function") or {}).get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except Exception:
                    args = {}

                if fn == "finish":
                    summary = str(args.get("summary") or "completed")
                    ended_reason = "finished"
                    messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps({"ok": True, "finished": True})})
                    finished = True
                    break
                elif fn == "act":
                    res = self._run_act_batch(args.get("actions") or [])
                    time.sleep(0.08)
                    d, img_b64, _ = self._capture_observation(motion_probe=False)
                    latest_img_b64 = img_b64
                    latest_dom_text = _format_dom_for_llm(d)
                    messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps({"results": res, "url": d.get("url"), "page_ended": d.get("page_ended")})})
                    if d.get("page_ended"):
                        ended_reason = "page_ended"
                        summary = "page ended after act"
                        finished = True
                        break
                elif fn == "deploy_reflex":
                    rem_now = max(1.0, deadline - time.monotonic() - 1.5)
                    req_s = min(float(args.get("max_seconds") or 45.0), rem_now)
                    label = str(args.get("label") or "reflex")
                    code = str(args.get("code") or "")
                    self._trace("reflex_start", {"turn": turn, "label": label, "max_seconds": req_s, "code_len": len(code)})
                    r = run_reflex_sandbox(
                        code,
                        self.browser,
                        self.client,
                        self.fast_model,
                        max_seconds=req_s,
                        stop_event=self.stop_event,
                        judge_cache=self.judge_cache,
                    )
                    self._trace("reflex_end", {"turn": turn, "label": label, **{k: v for k, v in r.items() if k != "logs"}, "log_tail": r["logs"][-6:]})
                    d, img_b64, _ = self._capture_observation(motion_probe=False)
                    latest_img_b64 = img_b64
                    latest_dom_text = _format_dom_for_llm(d)
                    messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps(r)})
                    if r["status"] == "page_ended" or d.get("page_ended"):
                        ended_reason = "page_ended"
                        summary = r.get("reason") or "page ended"
                        finished = True
                        break
                elif fn == "inspect_crop":
                    cx, cy = int(args.get("x", 0)), int(args.get("y", 0))
                    cw, ch = max(16, int(args.get("w", 200))), max(16, int(args.get("h", 200)))
                    arr, _ = self.browser.sense_frame(clip=(cx, cy, cw, ch), canvas_direct=False, fmt="png")
                    pal = VisionKit.dominant_colors(arr, step=2, quant=12, top_k=10)
                    im = Image.fromarray(arr)
                    buf = io.BytesIO()
                    im.save(buf, format="PNG")
                    latest_img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                    messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps({"crop": [cx, cy, cw, ch], "palette": pal})})
                elif fn == "wait_and_look":
                    secs = max(0.2, min(5.0, float(args.get("seconds") or 1.0)))
                    time.sleep(secs)
                    d, img_b64, mot = self._capture_observation(motion_probe=True)
                    latest_img_b64 = img_b64
                    latest_dom_text = _format_dom_for_llm(d) + ("\nMOTION:\n" + json.dumps(mot) if mot else "")
                    messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps({"waited_s": secs, "page_ended": d.get("page_ended")})})
                    if d.get("page_ended"):
                        ended_reason = "page_ended"
                        finished = True
                        break
                else:
                    messages.append({"role": "tool", "tool_call_id": tc_id, "content": json.dumps({"error": f"unknown tool {fn}"})})

            if finished:
                break

            # Attach fresh observation once per strategist turn
            if latest_dom_text or latest_img_b64:
                follow: list[dict[str, Any]] = [{"type": "text", "text": f"CURRENT STATE (remaining={max(0, int(deadline - time.monotonic()))}s):\n{latest_dom_text}"}]
                if latest_img_b64:
                    follow.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{latest_img_b64}"}})
                messages.append({"role": "user", "content": follow})

        result = {
            "ended_reason": ended_reason,
            "summary": summary,
            "elapsed_s": round(time.monotonic() - t0, 2),
            "actions": len(self.browser.actions),
            "llm_calls": self.client.calls,
            "input_tokens": self.client.total_input_tokens,
            "output_tokens": self.client.total_output_tokens,
            "cost_usd": round(self.client.total_cost_usd, 5),
        }
        self._trace("episode_end", result)
        return result


# ---- CLI Entry Point (Compatible with standard launcher harnesses & TerpPilot live mode) ---------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TerpPilot Live Reflex: real-time browser & canvas agent.")
    parser.add_argument("task", nargs="?", default="", help="Task instruction (or use --task-file).")
    parser.add_argument("--task-file", type=str, default="", help="Path to a text file containing the task prompt.")
    parser.add_argument("--url", type=str, default="", help="Navigate to this URL before running.")
    parser.add_argument("--port", type=int, default=0, help="Existing Chrome remote debugging port.")
    parser.add_argument("--profile", type=str, default="", help="Isolated Chrome user-data-dir path.")
    parser.add_argument("--stay", action="store_true", help="Launch isolated Chrome, print its port, and keep it open.")
    parser.add_argument("--headed", action="store_true", help="Run Chrome with a visible window (default headless unless --stay).")
    parser.add_argument("--yes", action="store_true", help="Auto-approve actions (ONLY permitted on a TerpPilot-created isolated profile).")
    parser.add_argument("--provider", type=str, default="claude", choices=["claude", "openrouter", "openai"], help="Model backend (default: claude CLI stream-json).")
    parser.add_argument("--model", type=str, default="claude-opus-5-6", help="Strategist model ID.")
    parser.add_argument("--fast-model", type=str, default="claude-sonnet-5-6", help="Fast semantic oracle model ID.")
    parser.add_argument("--effort", type=str, default="low", choices=["low", "medium", "high"], help="Strategist reasoning effort (default: low for real-time speed).")
    parser.add_argument("--base-url", type=str, default="", help="Override OpenAI-compatible API base URL.")
    parser.add_argument("--max-seconds", type=float, default=310.0, help="Max episode wall time in seconds.")
    parser.add_argument("--max-turns", type=int, default=24, help="Max strategist turns.")
    parser.add_argument("--usage-file", type=str, default="", help="Append per-call JSONL token/cost usage here.")
    parser.add_argument("--log", type=str, default="", help="Append structured JSONL trace here.")
    parser.add_argument("--rehearse", action="store_true", help="Run cross-model synthetic self-play rehearsal before Start on visual/canvas tasks.")
    parser.add_argument("--rehearse-worlds", type=int, default=1, help="Independent practice worlds for pre-Start rehearsal (empirical default: 1 teacher).")
    parser.add_argument("--rehearse-rounds", type=int, default=2, help="Max self-play mend rounds before Start.")
    parser.add_argument("--rehearse-seeds", type=int, default=4, help="Practice seeds per world during pre-Start rehearsal.")
    parser.add_argument("--rehearse-budget", type=float, default=52.0, help="Hard wall-clock budget (s) for parallel Pre-Flight + Rehearsal before Start.")
    parser.add_argument("--lessons-file", type=str, default="", help="Optional JSONL store of transfer-verified general lessons.")
    parser.add_argument("--theories-file", type=str, default="", help="Optional JSONL store of transfer-verified executable ShadowParliament theories.")
    args = parser.parse_args(argv)

    if args.stay:
        pdir = Path(args.profile) if args.profile else None
        proc, port, real_dir = launch_isolated_chrome(
            pdir,
            port=args.port or None,
            headed=True if args.headed or not args.url else False,
            url=args.url or "about:blank",
            window_pos=(-1400, 60) if sys.platform == "win32" else None,
        )
        print(json.dumps({"port": port, "profile": str(real_dir), "pid": proc.pid}), flush=True)
        try:
            proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
        return 0

    prompt = args.task
    if args.task_file:
        prompt = Path(args.task_file).read_text(encoding="utf-8").strip()
    if not prompt:
        print("Error: provide a task prompt or --task-file.", file=sys.stderr)
        return 2

    spawned_proc = None
    port = args.port
    profile_dir = Path(args.profile) if args.profile else None
    if not port:
        spawned_proc, port, profile_dir = launch_isolated_chrome(
            profile_dir,
            headed=args.headed,
            url=args.url or "about:blank",
            window_pos=(-1400, 60) if sys.platform == "win32" else None,
        )

    browser = LiveBrowser(port, allow_auto_yes=args.yes, profile_dir=profile_dir)
    client = ModelClient(
        base_url=args.base_url or None,
        usage_file=Path(args.usage_file) if args.usage_file else None,
    )
    agent = LiveAgent(
        browser,
        client,
        provider=args.provider,
        model=args.model,
        fast_model=args.fast_model,
        effort=args.effort,
        max_turns=args.max_turns,
        max_seconds=args.max_seconds,
        log_file=Path(args.log) if args.log else None,
        rehearse=args.rehearse,
        rehearse_worlds=args.rehearse_worlds,
        rehearse_rounds=args.rehearse_rounds,
        rehearse_seeds=args.rehearse_seeds,
        rehearse_budget_s=args.rehearse_budget,
        lessons_file=Path(args.lessons_file) if args.lessons_file else None,
        theories_file=Path(args.theories_file) if args.theories_file else None,
    )

    def _handle_sig(_sig: int, _frame: Any) -> None:
        agent.stop_event.set()

    signal.signal(signal.SIGINT, _handle_sig)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_sig)

    try:
        if args.url and not spawned_proc:
            browser.navigate(args.url)
        res = agent.run(prompt)
        print(json.dumps(res), flush=True)
        return 0
    finally:
        browser.close()
        if spawned_proc is not None:
            try:
                spawned_proc.terminate()
                spawned_proc.wait(timeout=3)
            except Exception:
                spawned_proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
