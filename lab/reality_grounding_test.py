"""Practice-to-Reality Domain-Shift Kill Test for `HyperWorld.ground_reality`.

Reproduces the Practice-to-Reality transfer wall (100% pass in Practice -> 0% pass in Reality
under severe appearance, HUD, resolution, speed, and key-binding shift) and verifies that
causal `api.world.ground_reality(api)` closes the gap to 100% with ZERO color/key hardcoding
and honest fail-closed detection (`verified=False`) when controls are dead.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex  # noqa: E402
import sim_rehearsal as rehearsal  # noqa: E402


class _DeflectArenaEnv:
    """Generic horizontal deflector + bouncing orb arena with full Practice vs Reality domain shift."""

    def __init__(self, *, reality: bool) -> None:
        self.reality = reality

    def reset(self, seed: int) -> np.ndarray:
        rng = np.random.default_rng(seed + (1000 if self.reality else 0))
        if not self.reality:
            self.W, self.H, self.hud_h = 360, 260, 0
            self.bg = np.array([12, 12, 18], dtype=np.uint8)
            self.actor_rgb = np.array([40, 220, 80], dtype=np.uint8)
            self.orb_rgb = np.array([245, 245, 245], dtype=np.uint8)
            self.left_key, self.right_key = "ArrowLeft", "ArrowRight"
            self.speed = 6.5
        else:
            # Severe unseen domain shift: light theme, flipped colors, HUD bar, bigger canvas, WASD keys!
            self.W, self.H, self.hud_h = 540, 380, 48
            self.bg = np.array([218, 222, 230], dtype=np.uint8)
            self.actor_rgb = np.array([210, 85, 25], dtype=np.uint8)
            self.orb_rgb = np.array([25, 65, 205], dtype=np.uint8)
            self.left_key, self.right_key = "a", "d"
            self.speed = 11.0

        self.px = float(self.W * 0.5 + rng.uniform(-35, 35))
        self.py = float(self.H - 26)
        self.pw, self.ph = (72, 14) if self.reality else (56, 12)
        self.bx = float(rng.uniform(self.W * 0.25, self.W * 0.75))
        self.by = float(self.hud_h + 40)
        self.bvx = float(rng.choice([-1.0, 1.0]) * (4.5 if self.reality else 3.2))
        self.bvy = float(4.2 if self.reality else 3.0)
        self.br = 8 if self.reality else 6
        self.catches = 0
        self.ticks = 0
        return self._render()

    def _render(self) -> np.ndarray:
        fr = np.empty((self.H, self.W, 3), dtype=np.uint8)
        fr[:] = self.bg
        if self.hud_h > 0:
            # Decorative HUD bar + static badges (must NEVER fool causal actor grounding!)
            fr[: self.hud_h, :] = [45, 52, 68]
            fr[12:34, 20:95] = [235, 195, 55]
            fr[12:34, self.W - 110 : self.W - 20] = [190, 210, 235]
        x0, x1 = int(max(0, self.px - self.pw // 2)), int(min(self.W, self.px + self.pw // 2))
        y0, y1 = int(max(0, self.py - self.ph // 2)), int(min(self.H, self.py + self.ph // 2))
        fr[y0:y1, x0:x1] = self.actor_rgb
        bx0, bx1 = int(max(0, self.bx - self.br)), int(min(self.W, self.bx + self.br))
        by0, by1 = int(max(0, self.by - self.br)), int(min(self.H, self.by + self.br))
        fr[by0:by1, bx0:bx1] = self.orb_rgb
        return fr

    def step(self, action: dict[str, Any]) -> tuple[np.ndarray, bool, bool, str]:
        t = action.get("type", "noop")
        reps = 1
        k = ""
        if t == "key":
            k = str(action.get("key", ""))
            reps = max(1, int(round(int(action.get("hold_ms", 33)) / 33.0)))
        for _ in range(reps):
            self.ticks += 1
            if k == self.left_key:
                self.px -= self.speed
            elif k == self.right_key:
                self.px += self.speed
            self.px = float(np.clip(self.px, self.pw * 0.5 + 4, self.W - self.pw * 0.5 - 4))
            self.bx += self.bvx
            self.by += self.bvy
            if self.bx <= self.br + 2:
                self.bx = self.br + 2
                self.bvx = abs(self.bvx)
            elif self.bx >= self.W - self.br - 2:
                self.bx = self.W - self.br - 2
                self.bvx = -abs(self.bvx)
            if self.by <= self.hud_h + self.br + 2:
                self.by = self.hud_h + self.br + 2
                self.bvy = abs(self.bvy)
            # Catch check
            if self.bvy > 0 and abs(self.by - (self.py - self.ph * 0.5)) <= self.br + 6 and abs(self.bx - self.px) <= self.pw * 0.55 + self.br:
                self.bvy = -abs(self.bvy)
                self.catches += 1
                if self.catches >= 2:
                    return self._render(), True, True, f"catches={self.catches}"
            if self.by >= self.H - 4:
                return self._render(), True, False, "missed"
            if self.ticks >= 480:
                return self._render(), True, False, "timeout"
        return self._render(), False, False, f"catches={self.catches}"


class _WaveBlasterEnv:
    """Generic horizontal emitter + projectile spawn + marching targets with full Practice vs Reality shift."""

    def __init__(self, *, reality: bool) -> None:
        self.reality = reality

    def reset(self, seed: int) -> np.ndarray:
        rng = np.random.default_rng(seed + (2000 if self.reality else 0))
        if not self.reality:
            self.W, self.H, self.hud_h = 360, 260, 0
            self.bg = np.array([10, 10, 14], dtype=np.uint8)
            self.actor_rgb = np.array([40, 220, 235], dtype=np.uint8)
            self.tgt_rgb = np.array([235, 55, 55], dtype=np.uint8)
            self.shot_rgb = np.array([245, 240, 60], dtype=np.uint8)
            self.left_key, self.right_key, self.fire_key = "ArrowLeft", "ArrowRight", "Space"
            self.speed = 8.0
        else:
            self.W, self.H, self.hud_h = 520, 380, 52
            self.bg = np.array([42, 20, 62], dtype=np.uint8)
            self.actor_rgb = np.array([240, 205, 40], dtype=np.uint8)
            self.tgt_rgb = np.array([70, 235, 140], dtype=np.uint8)
            self.shot_rgb = np.array([255, 110, 195], dtype=np.uint8)
            self.left_key, self.right_key, self.fire_key = "a", "d", "Space"
            self.speed = 11.5

        self.px = float(self.W * 0.5)
        self.py = float(self.H - 28)
        self.targets = [
            [float(self.W * 0.28 + i * (self.W * 0.22) + rng.uniform(-12, 12)), float(self.hud_h + 44)]
            for i in range(3)
        ]
        self.tvx = 1.8 if self.reality else 1.2
        self.shots: list[list[float]] = []
        self.ticks = 0
        self.cd = 0
        return self._render()

    def _render(self) -> np.ndarray:
        fr = np.empty((self.H, self.W, 3), dtype=np.uint8)
        fr[:] = self.bg
        if self.hud_h > 0:
            fr[: self.hud_h, :] = [24, 12, 38]
            fr[14:34, 24:110] = [185, 175, 220]
        fr[int(self.py - 9) : int(self.py + 9), int(self.px - 18) : int(self.px + 18)] = self.actor_rgb
        for tx, ty in self.targets:
            fr[int(ty - 10) : int(ty + 10), int(tx - 14) : int(tx + 14)] = self.tgt_rgb
        for sx, sy in self.shots:
            fr[int(max(0, sy - 7)) : int(min(self.H, sy + 7)), int(max(0, sx - 3)) : int(min(self.W, sx + 3))] = self.shot_rgb
        return fr

    def step(self, action: dict[str, Any]) -> tuple[np.ndarray, bool, bool, str]:
        t = action.get("type", "noop")
        reps = 1
        k = ""
        if t == "key":
            k = str(action.get("key", ""))
            reps = max(1, int(round(int(action.get("hold_ms", 33)) / 33.0)))
        for idx_r in range(reps):
            self.ticks += 1
            if self.cd > 0:
                self.cd -= 1
            if k == self.left_key:
                self.px -= self.speed
            elif k == self.right_key:
                self.px += self.speed
            elif k == self.fire_key and idx_r == 0 and self.cd == 0:
                self.shots.append([self.px, self.py - 20.0])
                self.cd = 4
            self.px = float(np.clip(self.px, 24.0, self.W - 24.0))
            hit_edge = False
            for tg in self.targets:
                tg[0] += self.tvx
                if tg[0] < 24 or tg[0] > self.W - 24:
                    hit_edge = True
            if hit_edge:
                self.tvx = -self.tvx
            new_shots = []
            for sh in self.shots:
                sh[1] -= 10.5 if self.reality else 8.0
                if sh[1] < self.hud_h + 4:
                    continue
                hit_i = None
                for ti, tg in enumerate(self.targets):
                    if abs(sh[0] - tg[0]) <= 18 and abs(sh[1] - tg[1]) <= 15:
                        hit_i = ti
                        break
                if hit_i is not None:
                    self.targets.pop(hit_i)
                else:
                    new_shots.append(sh)
            self.shots = new_shots
            if not self.targets:
                return self._render(), True, True, "cleared"
            if self.ticks >= 480:
                return self._render(), True, False, f"rem={len(self.targets)}"
        return self._render(), False, False, f"rem={len(self.targets)}"


class _DeadControlsEnv:
    def reset(self, _seed: int) -> np.ndarray:
        self.fr = np.full((240, 320, 3), 25, dtype=np.uint8)
        self.fr[100:130, 140:180] = [200, 120, 60]
        return self.fr.copy()

    def step(self, _action: dict[str, Any]) -> tuple[np.ndarray, bool, bool, str]:
        return self.fr.copy(), False, False, "static"


def _run_solver_on_env(env: Any, seed: int, fn: Any) -> tuple[bool, str]:
    fr0 = env.reset(seed)
    api = rehearsal.SyntheticAPI(env, fr0, live_reflex.VisionKit, max_steps=480, max_wall_s=4.0)
    try:
        fn(api)
    except rehearsal._SynthStop:
        pass
    return api.won_flag, api.last_status


def _arm_a_naive_deflect(api: Any) -> None:
    # Assumes practice RGB (green actor, white orb) + ArrowLeft/ArrowRight
    for _ in range(300):
        img, _ = api.frame()
        act = api.cv.color_blobs(img, (40, 220, 80), tol=30, min_area=20)
        orb = api.cv.color_blobs(img, (245, 245, 245), tol=25, min_area=12)
        if not act or not orb:
            api.sleep(33)
            continue
        dx = orb[0]["cx"] - act[0]["cx"]
        if dx < -8:
            api.key("ArrowLeft", hold_ms=33)
        elif dx > 8:
            api.key("ArrowRight", hold_ms=33)
        else:
            api.sleep(33)


def _arm_b_grounded_deflect(api: Any) -> None:
    # Zero RGB/key assumptions: discovers actor RGB, orb RGB, and exact live keys causally!
    g = api.world.ground_reality(api, hold_ms=66, settle_ms=33)
    assert g["verified"] and g["actor"] is not None, f"Grounder failed: {g}"
    act_rgb = tuple(g["actor"]["rgb"])
    lk, rk = g["move_keys"]["left"], g["move_keys"]["right"]
    assert lk and rk, f"Missing horizontal keys: {g['move_keys']}"
    assert g["autonomous"], f"Missed autonomous orb: {g}"
    orb_rgb = tuple(g["autonomous"][0]["rgb"])
    for _ in range(300):
        img, _ = api.frame()
        act = api.cv.color_blobs(img, act_rgb, tol=28, min_area=20)
        orb = api.cv.color_blobs(img, orb_rgb, tol=28, min_area=12)
        if not act or not orb:
            api.sleep(33)
            continue
        dx = orb[0]["cx"] - act[0]["cx"]
        if dx < -8:
            api.key(lk, hold_ms=33)
        elif dx > 8:
            api.key(rk, hold_ms=33)
        else:
            api.sleep(33)


def _arm_a_naive_blaster(api: Any) -> None:
    # Assumes practice cyan actor, red targets, ArrowLeft/ArrowRight + simple lead
    prev_tx: float | None = None
    for _ in range(360):
        img, _ = api.frame()
        act = api.cv.color_blobs(img, (40, 220, 235), tol=30, min_area=20)
        tgts = api.cv.color_blobs(img, (235, 55, 55), tol=30, min_area=20)
        if not act or not tgts:
            api.sleep(33)
            continue
        t0 = tgts[0]
        vx = (t0["cx"] - prev_tx) if (prev_tx is not None and abs(t0["cx"] - prev_tx) < 15) else 0.0
        prev_tx = t0["cx"]
        lead_x = float(np.clip(t0["cx"] + vx * 20.0, 24.0, img.shape[1] - 24.0))
        dx = lead_x - act[0]["cx"]
        if abs(dx) < 14:
            api.key("Space", hold_ms=33)
            api.sleep(33)
        elif dx < 0:
            api.key("ArrowLeft", hold_ms=33)
        else:
            api.key("ArrowRight", hold_ms=33)


def _arm_b_grounded_blaster(api: Any) -> None:
    # Zero RGB/key assumptions: causally discovers actor RGB, move keys, fire/spawn key, and marching target RGB!
    g = api.world.ground_reality(api, hold_ms=66, settle_ms=33)
    assert g["verified"] and g["actor"] is not None, f"Grounder failed: {g}"
    act_rgb = tuple(g["actor"]["rgb"])
    lk, rk = g["move_keys"]["left"], g["move_keys"]["right"]
    fk = g["action_keys"][0] if g["action_keys"] else None
    assert lk and rk and fk, f"Missing move/fire keys: move={g['move_keys']} act={g['action_keys']}"
    assert g["autonomous"], f"Missed autonomous targets: {g}"
    tgt_rgb = tuple(g["autonomous"][0]["rgb"])
    prev_tx: float | None = None
    for _ in range(360):
        img, _ = api.frame()
        act = api.cv.color_blobs(img, act_rgb, tol=28, min_area=20)
        tgts = api.cv.color_blobs(img, tgt_rgb, tol=28, min_area=20)
        if not act or not tgts:
            api.sleep(33)
            continue
        target = min(tgts, key=lambda b: abs(b["cx"] - act[0]["cx"]))
        vx = (target["cx"] - prev_tx) if (prev_tx is not None and abs(target["cx"] - prev_tx) < 15) else 0.0
        prev_tx = target["cx"]
        lead_x = float(np.clip(target["cx"] + vx * 22.0, 24.0, img.shape[1] - 24.0))
        dx = lead_x - act[0]["cx"]
        if abs(dx) < 14:
            api.key(fk, hold_ms=33)
            api.sleep(33)
        elif dx < 0:
            api.key(lk, hold_ms=33)
        else:
            api.key(rk, hold_ms=33)


def main() -> None:
    seeds = list(range(8))
    # 1. Deflect Arena: Practice vs Reality domain shift
    p_a = sum(_run_solver_on_env(_DeflectArenaEnv(reality=False), s, _arm_a_naive_deflect)[0] for s in seeds)
    r_a = sum(_run_solver_on_env(_DeflectArenaEnv(reality=True), s, _arm_a_naive_deflect)[0] for s in seeds)
    r_b = sum(_run_solver_on_env(_DeflectArenaEnv(reality=True), s, _arm_b_grounded_deflect)[0] for s in seeds)
    print(f"Deflect Arena (8 seeds): Naive Practice={p_a}/8 -> Reality={r_a}/8 | Grounded Reality={r_b}/8")
    assert p_a == 8 and r_a == 0 and r_b == 8

    # 2. Wave Blaster Arena: Practice vs Reality domain shift (incl. causal projectile spawn key discovery!)
    bp_a = sum(_run_solver_on_env(_WaveBlasterEnv(reality=False), s, _arm_a_naive_blaster)[0] for s in seeds)
    br_a = sum(_run_solver_on_env(_WaveBlasterEnv(reality=True), s, _arm_a_naive_blaster)[0] for s in seeds)
    br_b = sum(_run_solver_on_env(_WaveBlasterEnv(reality=True), s, _arm_b_grounded_blaster)[0] for s in seeds)
    print(f"Wave Blaster  (8 seeds): Naive Practice={bp_a}/8 -> Reality={br_a}/8 | Grounded Reality={br_b}/8")
    assert bp_a == 8 and br_a == 0 and br_b == 8

    # 3. Dead-Controls Honesty Check (fail-closed verified=False!)
    dead_env = _DeadControlsEnv()
    api_dead = rehearsal.SyntheticAPI(dead_env, dead_env.reset(0), live_reflex.VisionKit, max_steps=120, max_wall_s=2.0)
    g_dead = api_dead.world.ground_reality(api_dead, hold_ms=33, settle_ms=33)
    assert g_dead["verified"] is False and g_dead["actor"] is None and not g_dead["action_keys"], f"False positive on dead controls: {g_dead}"
    print(f"Dead-Controls Honesty Check: verified={g_dead['verified']} actor={g_dead['actor']} action_keys={g_dead['action_keys']} (PASS)")
    print("\nALL PRACTICE-TO-REALITY GROUNDING KILL TESTS PASSED (Naive 0/16 -> Grounded 16/16 = 100%)!")


if __name__ == "__main__":
    main()
