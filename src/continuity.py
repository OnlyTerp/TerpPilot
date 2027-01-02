"""Crossing-aware identity tracker (`Tracker`, `Track`) maintaining separate velocities when foregrounds fuse.

Uses the same foreground detector (`glance.find_things`) and item dict shape as `LineupTracker`,
keeping established tracks coasting through overlaps instead of dragging velocities off course.
"""

from __future__ import annotations

import math
import time
from typing import Any

import numpy as np

import glance


def assign(cost: list[list[float]]) -> list[int | None]:
    """Shortest augmenting paths (Hungarian assignment) over rectangular costs with a spare column per row."""
    n = len(cost)
    if not n:
        return []
    m = len(cost[0])
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        path = [0] * (m + 1)
        slack = [float("inf")] * (m + 1)
        seen: set[int] = set()
        j = 0
        while p[j]:
            seen.add(j)
            a = p[j]
            delta = float("inf")
            step = 0
            for k, c in enumerate(cost[a - 1], 1):
                if k in seen:
                    continue
                r = c - u[a] - v[k]
                if r < slack[k]:
                    slack[k], path[k] = r, j
                if slack[k] < delta:
                    delta, step = slack[k], k
            for k in range(m + 1):
                if k in seen:
                    u[p[k]] += delta
                    v[k] -= delta
                else:
                    slack[k] -= delta
            j = step
        while j:
            p[j], j = p[path[j]], path[j]
    out: list[int | None] = [None] * n
    for j in range(1, m + 1):
        if p[j]:
            out[p[j] - 1] = j - 1
    return out


class Track:
    """Single velocity-tracked object history that resists merged-silhouette area jumps."""

    def __init__(self, item: dict[str, Any], t: float, number: int) -> None:
        self.number = number
        self.w = float(item["w"])
        self.h = float(item["h"])
        self.area = int(item["a"])
        self.full_area = int(item.get("area", item["a"]))
        self.hist: list[tuple[float, float, float]] = []
        self.vx = 0.0
        self.vy = 0.0
        self.add(item, t)

    def add(self, item: dict[str, Any], t: float) -> None:
        x, y = float(item["x"]), float(item["y"])
        if self.hist:
            base = [r for r in self.hist[-3:] if t - r[0] < 0.165] or self.hist[-1:]
            den = sum((t - at) ** 2 for at, _, _ in base)
            if den > 1e-6:
                self.vx = sum((t - at) * (x - px) for at, px, _ in base) / den
                self.vy = sum((t - at) * (y - py) for at, _, py in base) / den
        self.hist = self.hist[-3:] + [(t, x, y)]

    def predict(self, t: float) -> tuple[float, float, float]:
        at, x, y = self.hist[-1]
        dt = t - at
        return x + self.vx * dt, y + self.vy * dt, dt

    def cost(self, item: dict[str, Any], t: float) -> float:
        x, y, dt = self.predict(t)
        scale = max(self.w, self.h)
        d = math.hypot(x - float(item["x"]), y - float(item["y"]))
        shape = abs(math.log(max(1.0, float(item["w"])) / max(1.0, self.w))) + abs(math.log(max(1.0, float(item["h"])) / max(1.0, self.h)))
        area = abs(math.log(max(1.0, float(item["a"])) / max(1.0, float(self.area))))
        if shape > 0.46 or area > 0.39:
            return 10.0
        radius = 0.5 * scale + 125.0 * dt + 110.0 * dt * dt
        if len(self.hist) == 1:
            radius = 0.86 * scale + 165.0 * dt
        return d / radius + 0.88 * shape + 0.56 * area + min(0.15, 0.30 * dt)


class Tracker:
    """Crossing-aware multi-object tracker using Hungarian assignment and fusion hold-over."""

    def __init__(self) -> None:
        self.tracks: list[Track] = []
        self.next = 0
        self.last: float | None = None

    def step(self, img: np.ndarray, *, most: int = 30, now: float | None = None) -> list[dict[str, Any]]:
        t = time.monotonic() if now is None else float(now)
        if self.last is not None and t < self.last:
            self.tracks = []
        self.last = t
        items = glance.find_things(img, most=most)
        old = [tr for tr in self.tracks if t - tr.hist[-1][0] < 0.75]
        old = sorted(old, key=lambda tr: tr.hist[-1][0], reverse=True)[: max(60, 2 * most)]
        self.tracks = old[:]
        cost = [[tr.cost(it, t) for tr in old] + [1.0] * len(items) for it in items]
        choices = assign(cost)
        for row, (it, j) in enumerate(zip(items, choices)):
            near = []
            for tr in old:
                x, y, _dt = tr.predict(t)
                if abs(x - float(it["x"])) < 0.52 * float(it["w"]) + 0.22 * tr.w and abs(y - float(it["y"])) < 0.52 * float(it["h"]) + 0.22 * tr.h:
                    near.append(tr)
            contenders = [tr for tr in near if len(tr.hist) >= 2 and tr.cost(it, t) < 1.0]
            uncertain = len(contenders) >= 2 and sum(min(tr.area, int(it["a"])) for tr in contenders) > 1.5 * int(it["a"])
            if j is not None and j < len(old) and cost[row][j] < 1.0 and not uncertain:
                tr = old[j]
                tr.add(it, t)
            else:
                self.next += 1
                tr = Track(it, t, self.next)
                if not near or all(len(q.hist) == 1 for q in near):
                    self.tracks.append(tr)
            it.update(id=tr.number, vx=tr.vx, vy=tr.vy, seen=True)
        return items

    def follow(self, target: Any, img: np.ndarray, *, most: int = 30, now: float | None = None) -> dict[str, Any] | None:
        """Follow ONE object across frames and crossings, returning its updated dict (with `seen=False` while coasting)."""
        t = time.monotonic() if now is None else float(now)
        items = self.step(img, most=most, now=t)
        target_id: int | None = None
        if isinstance(target, int) and not isinstance(target, bool):
            target_id = target
        elif isinstance(target, dict) and target.get("_follow_id") is not None:
            target_id = int(target["_follow_id"])

        if target_id is not None:
            for it in items:
                if it["id"] == target_id:
                    out = dict(it)
                    out["_follow_id"] = target_id
                    return out
            for tr in self.tracks:
                if tr.number == target_id:
                    px, py, _dt = tr.predict(t)
                    return {
                        "id": tr.number,
                        "_follow_id": tr.number,
                        "x": px,
                        "y": py,
                        "cx": px,
                        "cy": py,
                        "w": tr.w,
                        "h": tr.h,
                        "vx": tr.vx,
                        "vy": tr.vy,
                        "area": tr.full_area,
                        "seen": False,
                    }
            return None

        # Initial lock by nearest position from dict (`x`/`cx`, `y`/`cy`) or `(x, y)` tuple.
        tx: float | None = None
        ty: float | None = None
        if isinstance(target, dict) and ("x" in target or "cx" in target):
            tx = float(target.get("cx", target.get("x", 0.0)))
            ty = float(target.get("cy", target.get("y", 0.0)))
        elif isinstance(target, (list, tuple)) and len(target) >= 2:
            tx, ty = float(target[0]), float(target[1])
        if tx is None or ty is None or not items:
            return None
        best = min(items, key=lambda o: math.hypot(float(o["x"]) - tx, float(o["y"]) - ty))
        if math.hypot(float(best["x"]) - tx, float(best["y"]) - ty) > max(48.0, 1.5 * max(float(best["w"]), float(best["h"]))):
            return None
        out = dict(best)
        out["_follow_id"] = int(best["id"])
        return out
