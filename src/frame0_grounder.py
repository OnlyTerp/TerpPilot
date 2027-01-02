"""Live Frame-0 Semantic Grounder & Dynamic EntityGraph (`frame0_grounder.py`).

100% general, zero-cheat, clean-room perception grounder that closes Wall 1A on unseen real-time
HTML5/WebGL canvases in a <150 ms parallel Frame-0 burst:
- Lane A (`JevSystemOne.locate`): single batched neural role grounding on Frame 0 with strict
  wall-clock budget and graceful offline/timeout fallback.
- Lane B (`CanvasHudOcr`): <20 ms local HUD counter/timer/mode OCR + filled/hollow numbered-shape
  waypoint detector.
- Lane C (`HyperWorld` + unsupervised appearance clustering): sub-3 ms background segmentation,
  foreground entity extraction, appearance prototype clustering (RGB + area + aspect + visual
  template), and motion/grid compilation — with ZERO hardcoded RGB-to-role heuristics.

Fuses all three lanes into a live `EntityGraph` that:
- Tracks locked semantic roles (`player`, `hazards`, `targets`, `numbered_waypoints`, `hud`) at
  <10 ms/tick locally with zero further LLM/API calls.
- Continuously feeds HUD OCR + entity-contact events into `HudDeltaTracker` to discover hidden
  scoring/damage rules and auto-remap roles (`hazards <-> targets`) within <2 s on mid-episode
  hidden rule flips.
- Exports native inputs directly to `ShadowMPC.observe()` / `ShadowMPC.plan()` and `ReflexAPI`.
"""

from __future__ import annotations

import concurrent.futures
import math
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

# Ensure sibling TerpPilot modules in src/ are importable regardless of cwd
_CORTEX_SRC = Path(__file__).resolve().parent
if _CORTEX_SRC.is_dir() and str(_CORTEX_SRC) not in sys.path:
    sys.path.insert(0, str(_CORTEX_SRC))

try:
    import hyper_world as _hyper_world
except Exception:
    _hyper_world = None  # type: ignore[assignment]

try:
    import jev_system1 as _jev_s1
except Exception:
    _jev_s1 = None  # type: ignore[assignment]

from canvas_hud_ocr import (
    CanvasHudOcr,
    HudDeltaTracker,
    HudField,
    NumberedShape,
    RuleFlipEvent,
)


DEFAULT_ROLE_QUERIES: dict[str, str] = {
    "player": "the player-controlled avatar, ship, cursor, paddle, or main controllable character",
    "hazards": "an obstacle, enemy, spike, projectile, or danger element to avoid",
    "targets": "a collectible goal, target, coin, orb, or objective item to collect",
    "hud": "the HUD score, timer, health, or status text bar",
}


# ---- Core Data Structures ------------------------------------------------------------------------

@dataclass
class ClusterPrototype:
    cluster_id: int
    rgb: tuple[int, int, int]
    rgb_tol: int
    area_min: int
    area_max: int
    mean_w: float
    mean_h: float
    count: int
    mean_speed: float = 0.0
    template: np.ndarray | None = None
    role: str = "unassigned"  # "player" | "hazards" | "targets" | "unassigned"
    source: str = "unsupervised"  # "jev" | "causal" | "structural" | "unsupervised"

    def matches_blob(self, blob: dict[str, Any]) -> float:
        """Return affinity score > 0 if blob matches this prototype's locked RGB & size, else -1."""
        br, bg, bb = blob["rgb"]
        r, g, b = self.rgb
        cdist = max(abs(br - r), abs(bg - g), abs(bb - b))
        if cdist > self.rgb_tol:
            return -1.0
        area = int(blob["area"])
        if area < max(8, int(self.area_min * 0.35)) or area > max(self.area_max * 2.8, self.area_max + 200):
            return -1.0
        c_score = 1.0 - (float(cdist) / float(max(1, self.rgb_tol + 12)))
        a_mid = 0.5 * (self.area_min + self.area_max)
        a_ratio = min(area, a_mid) / float(max(1.0, max(area, a_mid)))
        return 0.72 * c_score + 0.28 * a_ratio

    def to_dict(self) -> dict[str, Any]:
        return {
            "cluster_id": self.cluster_id,
            "role": self.role,
            "source": self.source,
            "rgb": list(self.rgb),
            "rgb_tol": self.rgb_tol,
            "area_range": [self.area_min, self.area_max],
            "mean_size": [round(self.mean_w, 1), round(self.mean_h, 1)],
            "count": self.count,
            "mean_speed": round(self.mean_speed, 1),
            "has_template": self.template is not None,
        }


@dataclass
class GroundedEntity:
    id: int
    role: str  # "player" | "hazards" | "targets" | "numbered_waypoints" | "unknown"
    cluster_id: int
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    w: int = 0
    h: int = 0
    bbox: tuple[int, int, int, int] = (0, 0, 0, 0)
    area: int = 0
    rgb: tuple[int, int, int] = (0, 0, 0)
    number: int | None = None
    label: str = ""
    conf: float = 1.0
    visited: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "cluster_id": self.cluster_id,
            "x": round(self.x, 1),
            "y": round(self.y, 1),
            "vx": round(self.vx, 1),
            "vy": round(self.vy, 1),
            "w": self.w,
            "h": self.h,
            "bbox": list(self.bbox),
            "area": self.area,
            "rgb": list(self.rgb),
            "number": self.number,
            "label": self.label,
            "conf": round(self.conf, 3),
            "visited": self.visited,
        }


# ---- Fast Foreground Extraction & Unsupervised Appearance Clustering -----------------------------

def _estimate_bg_rgb(frame_rgb: np.ndarray) -> tuple[int, int, int]:
    med = np.median(frame_rgb[::8, ::8].reshape(-1, 3), axis=0)
    return (int(round(med[0])), int(round(med[1])), int(round(med[2])))


def _extract_playfield_blobs(
    frame_rgb: np.ndarray,
    bg_rgb: tuple[int, int, int],
    *,
    bg_tol: int = 24,
    min_area: int = 24,
    max_area_frac: float = 0.16,
    exclude_boxes: list[tuple[int, int, int, int]] | None = None,
    extract_templates: bool = True,
    downsample: int = 1,
) -> list[dict[str, Any]]:
    """Extract compact non-HUD foreground blobs with median RGB and optional visual templates (<2 ms)."""
    H, W = frame_rgb.shape[:2]
    ds = max(1, int(downsample))
    if ds > 1 and min(H, W) < 200:
        ds = 1
    work = frame_rgb[::ds, ::ds] if ds > 1 else frame_rgb
    wH, wW = work.shape[:2]
    r0, g0, b0 = int(bg_rgb[0]), int(bg_rgb[1]), int(bg_rgb[2])
    t0 = int(bg_tol)
    lo = (max(0, r0 - t0), max(0, g0 - t0), max(0, b0 - t0))
    hi = (min(255, r0 + t0), min(255, g0 + t0), min(255, b0 + t0))
    fg = cv2.bitwise_not(cv2.inRange(work, lo, hi))
    if exclude_boxes:
        for (ex0, ey0, ex1, ey1) in exclude_boxes:
            fg[max(0, ey0 // ds) : min(wH, (ey1 + ds - 1) // ds), max(0, ex0 // ds) : min(wW, (ex1 + ds - 1) // ds)] = 0

    num, labels, stats, centroids = cv2.connectedComponentsWithStats(fg, connectivity=4)
    scale2 = ds * ds
    max_area = int(round(H * W * float(max_area_frac)))
    blobs: list[dict[str, Any]] = []

    for i in range(1, num):
        area = int(stats[i, cv2.CC_STAT_AREA]) * scale2
        if area < min_area or area > max_area:
            continue
        sx0 = int(stats[i, cv2.CC_STAT_LEFT])
        sy0 = int(stats[i, cv2.CC_STAT_TOP])
        sw = int(stats[i, cv2.CC_STAT_WIDTH])
        sh = int(stats[i, cv2.CC_STAT_HEIGHT])
        x0, y0 = sx0 * ds, sy0 * ds
        w, h = sw * ds, sh * ds
        # Skip thin 1-3px full-span border/divider lines
        if (w > W * 0.65 and h <= 6) or (h > H * 0.65 and w <= 6):
            continue
        if w < 4 or h < 4:
            continue
        sub_lbl = labels[sy0 : sy0 + sh, sx0 : sx0 + sw]
        sub_im = work[sy0 : sy0 + sh, sx0 : sx0 + sw]
        pts = sub_im[sub_lbl == i]
        if pts.shape[0] == 0:
            continue
        stride = max(1, pts.shape[0] // 48)
        med = np.median(pts[::stride], axis=0)
        rgb = (int(round(med[0])), int(round(med[1])), int(round(med[2])))
        tpl: np.ndarray | None = None
        if extract_templates and w <= 96 and h <= 96:
            tpl = frame_rgb[y0 : min(H, y0 + h), x0 : min(W, x0 + w)].copy()
        blobs.append(
            {
                "cx": float(centroids[i, 0]) * ds,
                "cy": float(centroids[i, 1]) * ds,
                "x0": x0,
                "y0": y0,
                "x1": min(W, x0 + w),
                "y1": min(H, y0 + h),
                "w": w,
                "h": h,
                "area": area,
                "aspect": float(w) / float(max(1, h)),
                "fill_ratio": float(area) / float(max(1, w * h)),
                "rgb": rgb,
                "template": tpl,
                "vx": 0.0,
                "vy": 0.0,
                "speed": 0.0,
            }
        )

    blobs.sort(key=lambda b: b["area"], reverse=True)
    return blobs[:120]


def _box_iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    ix0 = max(a[0], b[0])
    iy0 = max(a[1], b[1])
    ix1 = min(a[2], b[2])
    iy1 = min(a[3], b[3])
    iw = max(0, ix1 - ix0)
    ih = max(0, iy1 - iy0)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    ua = max(1, (a[2] - a[0]) * (a[3] - a[1]))
    ub = max(1, (b[2] - b[0]) * (b[3] - b[1]))
    return float(inter) / float(max(1, ua + ub - inter))


def _rgb_linf(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


def _cluster_blobs(blobs: list[dict[str, Any]], *, rgb_tol: int = 44) -> tuple[list[ClusterPrototype], list[int]]:
    """Unsupervised appearance clustering by RGB + size + aspect (zero hardcoded colors!)."""
    if not blobs:
        return [], []
    clusters_members: list[list[int]] = []
    clusters_rgb: list[tuple[int, int, int]] = []
    clusters_area: list[float] = []
    clusters_asp: list[float] = []
    assignments = [-1] * len(blobs)

    for idx, b in enumerate(blobs):
        best_c = -1
        best_score = 1e9
        for cid, crgb in enumerate(clusters_rgb):
            cd = _rgb_linf(b["rgb"], crgb)
            if cd > rgb_tol:
                continue
            ca = clusters_area[cid]
            ar = max(b["area"], ca) / float(max(1.0, min(b["area"], ca)))
            if ar > 2.35:
                continue
            cas = clusters_asp[cid]
            asr = max(b["aspect"], cas) / float(max(0.1, min(b["aspect"], cas)))
            if asr > 1.85:
                continue
            sc = cd + (ar - 1.0) * 18.0
            if sc < best_score:
                best_score = sc
                best_c = cid
        if best_c >= 0:
            clusters_members[best_c].append(idx)
            assignments[idx] = best_c
            # Update running median/mean prototype stats
            mems = [blobs[m] for m in clusters_members[best_c]]
            med_rgb = np.median([m["rgb"] for m in mems], axis=0)
            clusters_rgb[best_c] = (int(round(med_rgb[0])), int(round(med_rgb[1])), int(round(med_rgb[2])))
            clusters_area[best_c] = float(np.median([m["area"] for m in mems]))
            clusters_asp[best_c] = float(np.median([m["aspect"] for m in mems]))
        else:
            cid = len(clusters_members)
            clusters_members.append([idx])
            clusters_rgb.append(b["rgb"])
            clusters_area.append(float(b["area"]))
            clusters_asp.append(float(b["aspect"]))
            assignments[idx] = cid

    protos: list[ClusterPrototype] = []
    for cid, idxs in enumerate(clusters_members):
        mems = [blobs[m] for m in idxs]
        areas = [int(m["area"]) for m in mems]
        ws = [float(m["w"]) for m in mems]
        hs = [float(m["h"]) for m in mems]
        spds = [float(m.get("speed", 0.0)) for m in mems]
        # Representative template from median-area member
        mid_m = sorted(mems, key=lambda m: m["area"])[len(mems) // 2]
        protos.append(
            ClusterPrototype(
                cluster_id=cid,
                rgb=clusters_rgb[cid],
                rgb_tol=max(36, int(rgb_tol)),
                area_min=min(areas),
                area_max=max(areas),
                mean_w=float(np.mean(ws)),
                mean_h=float(np.mean(hs)),
                count=len(mems),
                mean_speed=float(np.mean(spds)),
                template=mid_m.get("template"),
            )
        )
    return protos, assignments


# ---- Live EntityGraph (Real-Time Tracking + Causal Role Remapping + ShadowMPC Bridge) ------------

class EntityGraph:
    """Live grounded scene graph emitted by `Frame0Grounder`, directly wired to `ShadowMPC` & `ReflexAPI`."""

    def __init__(
        self,
        *,
        frame_shape: tuple[int, int],
        bg_rgb: tuple[int, int, int],
        prototypes: dict[int, ClusterPrototype],
        entities: list[GroundedEntity],
        numbered_waypoints: list[GroundedEntity],
        hud_boxes: list[tuple[int, int, int, int]],
        hud_fields: dict[str, HudField],
        ocr: CanvasHudOcr,
        world: Any = None,
        timing_ms: dict[str, Any] | None = None,
        jev_raw: dict[str, Any] | None = None,
        hud_tracker: HudDeltaTracker | None = None,
        ts: float | None = None,
    ) -> None:
        self.H, self.W = int(frame_shape[0]), int(frame_shape[1])
        self.bg_rgb = tuple(bg_rgb)
        self.prototypes: dict[int, ClusterPrototype] = dict(prototypes)
        self.entities: list[GroundedEntity] = list(entities)
        self.numbered_waypoints: list[GroundedEntity] = sorted(
            numbered_waypoints, key=lambda e: (e.number if e.number is not None else 9999, e.x, e.y)
        )
        self.hud_boxes: list[tuple[int, int, int, int]] = list(hud_boxes)
        self.hud_fields: dict[str, HudField] = dict(hud_fields)
        self.ocr = ocr
        self.world = world
        self.timing_ms = dict(timing_ms or {})
        self.jev_raw = jev_raw
        self.hud_tracker = hud_tracker if hud_tracker is not None else HudDeltaTracker()
        self.rule_flips: list[RuleFlipEvent] = []

        self.frame_idx: int = 0
        self._last_ts: float = time.monotonic() if ts is None else float(ts)
        self._next_eid: int = max([e.id for e in self.entities + self.numbered_waypoints], default=0) + 1
        self._last_contact_ts: dict[str, float] = {}
        self._prev_entities: list[GroundedEntity] = list(self.entities)
        self._last_player_seen_ts: float = self._last_ts

        # Seed HUD tracker with Frame-0 HUD values
        if self.hud_fields:
            self.hud_tracker.update(self._last_ts, self.hud_fields)

    @property
    def roles(self) -> dict[str, Any]:
        """Structured summary of all locked semantic roles."""
        by_role: dict[str, list[ClusterPrototype]] = {"player": [], "hazards": [], "targets": []}
        for p in self.prototypes.values():
            if p.role in by_role:
                by_role[p.role].append(p)
        return {
            "player": [p.to_dict() for p in by_role["player"]],
            "hazards": [p.to_dict() for p in by_role["hazards"]],
            "targets": [p.to_dict() for p in by_role["targets"]],
            "numbered_waypoints": [w.to_dict() for w in self.numbered_waypoints],
            "hud": [list(b) for b in self.hud_boxes],
        }

    @property
    def player(self) -> GroundedEntity | None:
        ps = [e for e in self.entities if e.role == "player"]
        return ps[0] if ps else None

    @property
    def hazards(self) -> list[GroundedEntity]:
        return [e for e in self.entities if e.role == "hazards"]

    @property
    def targets(self) -> list[GroundedEntity]:
        return [e for e in self.entities if e.role == "targets"]

    @property
    def causal_rules(self) -> dict[str, dict[str, Any]]:
        return self.hud_tracker.causal_table()

    def next_waypoint(self) -> GroundedEntity | None:
        """Return the lowest-numbered unvisited waypoint (1 -> 2 -> 3 -> ...)."""
        unvis = [w for w in self.numbered_waypoints if not w.visited]
        if not unvis:
            return None
        unvis.sort(key=lambda w: (w.number if w.number is not None else 9999, w.x, w.y))
        return unvis[0]

    def _detect_contacts(
        self,
        ts: float,
        player: GroundedEntity | None,
        cur_entities: list[GroundedEntity],
        prev_entities: list[GroundedEntity],
        *,
        contact_pad: float = 10.0,
        cooldown_s: float = 0.22,
    ) -> list[str]:
        """Detect player-entity collisions and pickups near the player (zero hardcoded roles)."""
        if player is None:
            return []
        pr = 0.5 * max(player.w, player.h)
        contacts: list[str] = []

        def _emit(key: str) -> None:
            last_t = self._last_contact_ts.get(key, -1e9)
            if (ts - last_t) >= cooldown_s:
                self._last_contact_ts[key] = ts
                contacts.append(key)

        # 1. Direct overlap / proximity with currently visible entities
        for e in cur_entities:
            if e.role == "player" or e.id == player.id:
                continue
            er = 0.5 * max(e.w, e.h)
            dist = math.hypot(e.x - player.x, e.y - player.y)
            if dist <= (pr + er + contact_pad):
                _emit(f"cluster:{e.cluster_id}")

        # 2. Pickup / disappearance near player (entity existed on prev frame close to player and vanished)
        for pe in prev_entities:
            if pe.role == "player" or pe.id == player.id:
                continue
            still_near = any(
                ce.cluster_id == pe.cluster_id and math.hypot(ce.x - pe.x, ce.y - pe.y) <= max(36.0, max(pe.w, pe.h) * 1.5)
                for ce in cur_entities
            )
            if not still_near:
                er = 0.5 * max(pe.w, pe.h)
                if math.hypot(pe.x - player.x, pe.y - player.y) <= (pr + er + contact_pad * 2.2):
                    _emit(f"cluster:{pe.cluster_id}")

        # 3. Waypoint visitation check
        for wp in self.numbered_waypoints:
            if wp.visited:
                continue
            wr = 0.5 * max(wp.w, wp.h)
            if math.hypot(wp.x - player.x, wp.y - player.y) <= (pr + wr + contact_pad):
                wp.visited = True
                _emit(f"waypoint:{wp.number}")

        return contacts

    def _apply_causal_role_updates(self, flips: list[RuleFlipEvent]) -> list[dict[str, Any]]:
        """Auto-remap prototype roles from confirmed causal HUD-delta rules and mid-episode flips."""
        applied: list[dict[str, Any]] = []

        # 1. Immediate remapping on confirmed RuleFlipEvents
        for fl in flips:
            self.rule_flips.append(fl)
            if fl.event_key.startswith("cluster:"):
                try:
                    cid = int(fl.event_key.split(":", 1)[1])
                except ValueError:
                    continue
                proto = self.prototypes.get(cid)
                if proto is not None and proto.role != "player":
                    old_r = proto.role
                    new_r = "targets" if fl.new_role == "reward" else ("hazards" if fl.new_role == "hazard" else old_r)
                    if new_r != old_r:
                        proto.role = new_r
                        proto.source = f"causal_flip:{fl.kind}"
                        applied.append({"cluster_id": cid, "old_role": old_r, "new_role": new_r, "reason": fl.kind})

        # 2. Initial empirical self-correction: override structural/offline guesses once >=2 consistent contacts arrive
        table = self.hud_tracker.causal_table()
        for ev_key, info in table.items():
            if not ev_key.startswith("cluster:"):
                continue
            try:
                cid = int(ev_key.split(":", 1)[1])
            except ValueError:
                continue
            proto = self.prototypes.get(cid)
            if proto is None or proto.role == "player":
                continue
            if info.get("tentative_flip"):
                continue
            total_obs = sum(int(f.get("count", 0)) for f in (info.get("fields") or {}).values())
            if total_obs >= 2:
                inf_role = info.get("inferred_role")
                target_role = "targets" if inf_role == "reward" else ("hazards" if inf_role == "hazard" else None)
                if target_role and proto.role != target_role:
                    old_r = proto.role
                    proto.role = target_role
                    proto.source = "causal_verified"
                    applied.append({"cluster_id": cid, "old_role": old_r, "new_role": target_role, "reason": "empirical_causal"})

        # Propagate updated prototype roles to live entities immediately
        if applied:
            for e in self.entities:
                p = self.prototypes.get(e.cluster_id)
                if p is not None:
                    e.role = p.role
        return applied

    def update(
        self,
        frame_rgb: np.ndarray,
        *,
        ts: float | None = None,
        extra_events: list[str] | None = None,
        ocr_hud: bool = True,
        rescan_waypoints: bool = False,
        step_world: bool = False,
        bg_tol: int = 24,
    ) -> dict[str, Any]:
        """Fast (<10 ms) per-frame update: locked tracking + HUD OCR + causal rule-flip adaptation."""
        t0 = time.perf_counter()
        rgb = np.asarray(frame_rgb[:, :, :3], dtype=np.uint8)
        t_now = time.monotonic() if ts is None else float(ts)
        dt = max(0.005, t_now - self._last_ts)
        self.frame_idx += 1

        if step_world and self.world is not None:
            try:
                self.world.step(rgb, ts=t_now)
            except Exception:
                pass

        # 1. Fast HUD OCR on locked HUD regions (~3-4 ms)
        hud_ms = 0.0
        if ocr_hud and self.hud_boxes:
            hud_res = self.ocr.scan_hud(rgb, self.hud_boxes)
            hud_ms = float(hud_res["ms"])
            if hud_res["fields"]:
                self.hud_fields.update(hud_res["fields"])

        # 2. Optional numbered-waypoint re-scan (when waypoints move or respawn)
        if rescan_waypoints:
            nshapes = self.ocr.detect_numbered_shapes(rgb, bg_rgb=self.bg_rgb, exclude_boxes=self.hud_boxes)
            prev_vis = {w.number: w.visited for w in self.numbered_waypoints if w.number is not None}
            new_wps: list[GroundedEntity] = []
            for ns in nshapes:
                new_wps.append(
                    GroundedEntity(
                        id=self._next_eid,
                        role="numbered_waypoints",
                        cluster_id=-1,
                        x=ns.cx,
                        y=ns.cy,
                        w=ns.w,
                        h=ns.h,
                        bbox=ns.bbox,
                        area=ns.area,
                        rgb=ns.rgb,
                        number=ns.value,
                        label=f"waypoint_{ns.value}",
                        conf=ns.conf,
                        visited=prev_vis.get(ns.value, False),
                    )
                )
                self._next_eid += 1
            if new_wps:
                self.numbered_waypoints = sorted(new_wps, key=lambda w: (w.number if w.number is not None else 9999, w.x, w.y))

        # 3. Fast locked-prototype entity tracking (<2 ms via 2x downsampled CC)
        wp_boxes = [w.bbox for w in self.numbered_waypoints if not w.visited]
        blobs = _extract_playfield_blobs(
            rgb,
            self.bg_rgb,
            bg_tol=bg_tol,
            exclude_boxes=self.hud_boxes,
            extract_templates=False,
            downsample=2,
        )

        # Match each blob to its best locked ClusterPrototype
        prev_by_cluster: dict[int, list[GroundedEntity]] = {}
        for pe in self._prev_entities:
            prev_by_cluster.setdefault(pe.cluster_id, []).append(pe)

        matched_prev_ids: set[int] = set()
        new_entities: list[GroundedEntity] = []

        for b in blobs:
            bx = (b["x0"], b["y0"], b["x1"], b["y1"])
            # Skip blobs overlapping active numbered waypoints
            if any(_box_iou(bx, wb) > 0.35 for wb in wp_boxes):
                continue

            best_cid = -1
            best_aff = 0.0
            for cid, proto in self.prototypes.items():
                aff = proto.matches_blob(b)
                if aff > best_aff:
                    best_aff = aff
                    best_cid = cid

            if best_cid < 0:
                continue
            proto = self.prototypes[best_cid]

            # Associate with nearest previous entity in same cluster for persistent ID + velocity
            best_pe: GroundedEntity | None = None
            best_dist = max(85.0, min(self.W, self.H) * 0.16)
            for pe in prev_by_cluster.get(best_cid, []):
                if pe.id in matched_prev_ids:
                    continue
                d = math.hypot(b["cx"] - pe.x, b["cy"] - pe.y)
                if d < best_dist:
                    best_dist = d
                    best_pe = pe

            if best_pe is not None:
                matched_prev_ids.add(best_pe.id)
                ivx = (b["cx"] - best_pe.x) / dt
                ivy = (b["cy"] - best_pe.y) / dt
                vx = 0.6 * ivx + 0.4 * best_pe.vx
                vy = 0.6 * ivy + 0.4 * best_pe.vy
                eid = best_pe.id
            else:
                vx, vy = 0.0, 0.0
                eid = self._next_eid
                self._next_eid += 1

            new_entities.append(
                GroundedEntity(
                    id=eid,
                    role=proto.role,
                    cluster_id=best_cid,
                    x=b["cx"],
                    y=b["cy"],
                    vx=vx,
                    vy=vy,
                    w=b["w"],
                    h=b["h"],
                    bbox=bx,
                    area=b["area"],
                    rgb=b["rgb"],
                    label=f"{proto.role}_{eid}",
                    conf=round(best_aff, 3),
                )
            )

        # Fast local-ROI recovery + occlusion coasting for `player` if blob merged with an overlapping entity.
        # Strictly bounded to a small search window around `prev_p` (<0.6 ms; never runs full-frame matchTemplate
        # and never false-matches a zero-variance solid sprite at (0, 0)!).
        if not any(e.role == "player" for e in new_entities):
            prev_p = self.player
            player_protos = [p for p in self.prototypes.values() if p.role == "player"]
            recovered: GroundedEntity | None = None
            if player_protos:
                pp = player_protos[0]
                if prev_p is not None:
                    spd_p = math.hypot(prev_p.vx, prev_p.vy)
                    rad = max(72, min(160, int(round(spd_p * dt * 2.5 + max(prev_p.w, prev_p.h) * 2.5 + 40))))
                    rx0 = max(0, int(round(prev_p.x)) - rad)
                    ry0 = max(0, int(round(prev_p.y)) - rad)
                    rx1 = min(self.W, int(round(prev_p.x)) + rad)
                    ry1 = min(self.H, int(round(prev_p.y)) + rad)
                else:
                    rx0, ry0, rx1, ry1 = 0, 0, self.W, self.H

                roi = rgb[ry0:ry1, rx0:rx1]
                # 1. Local color-mask recovery (<0.15 ms): works for both solid & partially-occluded sprites!
                if roi.size > 0:
                    pr, pg, pb = pp.rgb
                    pt = int(pp.rgb_tol)
                    lo = (max(0, pr - pt), max(0, pg - pt), max(0, pb - pt))
                    hi = (min(255, pr + pt), min(255, pg + pt), min(255, pb + pt))
                    pmask = cv2.inRange(roi, lo, hi)
                    ys_p, xs_p = np.nonzero(pmask)
                    if ys_p.size >= max(8, int(pp.area_min * 0.12)):
                        cx_p = rx0 + float(xs_p.mean())
                        cy_p = ry0 + float(ys_p.mean())
                        # Damp velocity on partial occlusion slivers so centroid shift never imparts fake coasting drift
                        full_vis = ys_p.size >= int(pp.area_min * 0.65)
                        vx_p = ((cx_p - prev_p.x) / dt if prev_p is not None else 0.0) if full_vis else (prev_p.vx * 0.5 if prev_p is not None else 0.0)
                        vy_p = ((cy_p - prev_p.y) / dt if prev_p is not None else 0.0) if full_vis else (prev_p.vy * 0.5 if prev_p is not None else 0.0)
                        pw = int(round(pp.mean_w))
                        ph = int(round(pp.mean_h))
                        recovered = GroundedEntity(
                            id=prev_p.id if prev_p is not None else self._next_eid,
                            role="player",
                            cluster_id=pp.cluster_id,
                            x=cx_p,
                            y=cy_p,
                            vx=vx_p,
                            vy=vy_p,
                            w=pw,
                            h=ph,
                            bbox=(int(cx_p - pw * 0.5), int(cy_p - ph * 0.5), int(cx_p + pw * 0.5), int(cy_p + ph * 0.5)),
                            area=int(ys_p.size),
                            rgb=pp.rgb,
                            label="player_roi_color",
                            conf=0.85,
                        )

                # 2. Local textured template recovery (<0.5 ms): ONLY when template INTERIOR has real texture
                #    (guards against solid single-color squares whose 1px outer AA fringe raises full-patch std!)
                if recovered is None and pp.template is not None and roi.size > 0:
                    tpl = pp.template
                    th, tw = tpl.shape[:2]
                    inner_tpl = tpl[2:-2, 2:-2] if (th > 6 and tw > 6) else tpl
                    # Measure SPATIAL texture variance per channel (never cross-channel RGB std!)
                    spatial_std = float(inner_tpl.reshape(-1, inner_tpl.shape[-1]).std(axis=0).max()) if inner_tpl.size else 0.0
                    if spatial_std > 12.0 and 4 <= th < roi.shape[0] and 4 <= tw < roi.shape[1]:
                        res = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
                        _mn, mx_v, _mnl, mx_l = cv2.minMaxLoc(res)
                        if float(mx_v) >= 0.72:
                            px0, py0 = rx0 + int(mx_l[0]), ry0 + int(mx_l[1])
                            cx_p, cy_p = px0 + tw * 0.5, py0 + th * 0.5
                            vx_p = (cx_p - prev_p.x) / dt if prev_p is not None else 0.0
                            vy_p = (cy_p - prev_p.y) / dt if prev_p is not None else 0.0
                            recovered = GroundedEntity(
                                id=prev_p.id if prev_p is not None else self._next_eid,
                                role="player",
                                cluster_id=pp.cluster_id,
                                x=cx_p,
                                y=cy_p,
                                vx=vx_p,
                                vy=vy_p,
                                w=tw,
                                h=th,
                                bbox=(px0, py0, px0 + tw, py0 + th),
                                area=tw * th,
                                rgb=pp.rgb,
                                label="player_roi_tpl",
                                conf=round(float(mx_v), 3),
                            )

                # 3. Brief full-occlusion coasting (up to 0.30s): preserves exact position & overlap contacts
                #    when a larger opaque hazard draws directly on top of the player sprite!
                if recovered is None and prev_p is not None and (t_now - self._last_player_seen_ts) <= 0.30:
                    cx_p = float(np.clip(prev_p.x + prev_p.vx * min(dt, 0.10), 0.0, float(self.W - 1)))
                    cy_p = float(np.clip(prev_p.y + prev_p.vy * min(dt, 0.10), 0.0, float(self.H - 1)))
                    recovered = GroundedEntity(
                        id=prev_p.id,
                        role="player",
                        cluster_id=prev_p.cluster_id,
                        x=cx_p,
                        y=cy_p,
                        vx=prev_p.vx * 0.85,
                        vy=prev_p.vy * 0.85,
                        w=prev_p.w,
                        h=prev_p.h,
                        bbox=(int(cx_p - prev_p.w * 0.5), int(cy_p - prev_p.h * 0.5), int(cx_p + prev_p.w * 0.5), int(cy_p + prev_p.h * 0.5)),
                        area=prev_p.area,
                        rgb=prev_p.rgb,
                        label="player_coasted",
                        conf=0.65,
                    )

            if recovered is not None:
                new_entities.append(recovered)
                if recovered.label != "player_coasted":
                    self._last_player_seen_ts = t_now
        else:
            self._last_player_seen_ts = t_now

        prev_ents = self._prev_entities
        self.entities = new_entities
        self._prev_entities = list(new_entities)

        # 4. Contact detection + HudDeltaTracker update + auto role-flip adaptation
        contacts = self._detect_contacts(t_now, self.player, new_entities, prev_ents)
        all_events = list(contacts)
        if extra_events:
            all_events.extend(str(ev) for ev in extra_events if ev)

        tracker_res = self.hud_tracker.update(t_now, self.hud_fields, events=all_events)
        role_updates = self._apply_causal_role_updates(tracker_res["rule_flip_events"])
        self._last_ts = t_now

        total_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "ms": round(total_ms, 2),
            "hud_ms": round(hud_ms, 2),
            "contacts": contacts,
            "hud_deltas": tracker_res["deltas"],
            "rule_flips": tracker_res["rule_flips"],
            "role_updates": role_updates,
            "n_hazards": len(self.hazards),
            "n_targets": len(self.targets),
            "player": self.player.to_dict() if self.player is not None else None,
        }

    # ---- ShadowMPC & ReflexAPI Integration Surface -----------------------------------------------

    def to_shadow_mpc_inputs(self) -> dict[str, Any]:
        """Export live grounded entities in native `ShadowMPC.observe()` / `ShadowMPC.plan()` format."""
        p = self.player
        actor_pos = np.array([p.x, p.y], dtype=np.float64) if p is not None else np.array([self.W * 0.5, self.H * 0.5], dtype=np.float64)
        haz_pts = np.array([[e.x, e.y] for e in self.hazards], dtype=np.float64).reshape(-1, 2) if self.hazards else np.zeros((0, 2), dtype=np.float64)
        tgt_pts = np.array([[e.x, e.y] for e in self.targets], dtype=np.float64).reshape(-1, 2) if self.targets else np.zeros((0, 2), dtype=np.float64)

        goal_point: tuple[float, float] | None = None
        nxt = self.next_waypoint()
        if nxt is not None:
            goal_point = (float(nxt.x), float(nxt.y))
        elif self.targets:
            nearest = min(self.targets, key=lambda t: math.hypot(t.x - actor_pos[0], t.y - actor_pos[1]))
            goal_point = (float(nearest.x), float(nearest.y))

        return {
            "actor_pos": actor_pos,
            "groups": {"hazards": haz_pts, "targets": tgt_pts},
            "goal_point": goal_point,
        }

    def feed_shadow_mpc(
        self,
        mpc: Any,
        last_action: tuple[float, float, float] | tuple[float, float] = (0.0, 0.0, 0.0),
        *,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
    ) -> dict[str, Any]:
        """Directly feed current grounded scene into `ShadowMPC.observe(...)`."""
        inp = self.to_shadow_mpc_inputs()
        mpc.observe(inp["actor_pos"], last_action, inp["groups"], wall_mask=wall_mask, wall_scale=wall_scale)
        return inp

    def plan_with_shadow_mpc(
        self,
        mpc: Any,
        *,
        hazard_radius: float = 24.0,
        target_radius: float = 22.0,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
        goal_point: tuple[float, float] | None = None,
    ) -> tuple[tuple[float, float, float], dict[str, Any]]:
        """Run `ShadowMPC.plan(...)` using live grounded hazards, targets, and ordered numbered waypoints."""
        inp = self.to_shadow_mpc_inputs()
        gp = goal_point if goal_point is not None else inp["goal_point"]
        has_haz = len(inp["groups"]["hazards"]) > 0
        has_tgt = len(inp["groups"]["targets"]) > 0
        return mpc.plan(
            hazard_group="hazards" if has_haz else None,
            target_group="targets" if has_tgt else None,
            goal_point=gp,
            hazard_radius=hazard_radius,
            target_radius=target_radius,
            wall_mask=wall_mask,
            wall_scale=wall_scale,
        )

    def digest_text(self) -> str:
        """Compact LLM-ready X-ray digest of grounded roles, HUD counters, waypoints, and causal rules."""
        lines = [f"FRAME0 ENTITY GRAPH ({self.W}x{self.H}, bg={list(self.bg_rgb)}, tick={self.frame_idx}):"]
        if self.player is not None:
            p = self.player
            lines.append(f"  PLAYER: ({p.x:.1f},{p.y:.1f}) v=({p.vx:.1f},{p.vy:.1f}) rgb={list(p.rgb)} cluster={p.cluster_id}")
        if self.hazards:
            pts = ", ".join(f"({h.x:.0f},{h.y:.0f})" for h in self.hazards[:8])
            lines.append(f"  HAZARDS ({len(self.hazards)}): {pts}")
        if self.targets:
            pts = ", ".join(f"({t.x:.0f},{t.y:.0f})" for t in self.targets[:8])
            lines.append(f"  TARGETS ({len(self.targets)}): {pts}")
        if self.numbered_waypoints:
            wps = ", ".join(
                f"#{w.number}@({w.x:.0f},{w.y:.0f}){'[V]' if w.visited else ''}"
                for w in self.numbered_waypoints[:12]
            )
            lines.append(f"  NUMBERED WAYPOINTS: {wps}")
        if self.hud_fields:
            hfs = ", ".join(
                f"{k}={f.value_num if f.value_num is not None else f.value_str}"
                for k, f in list(self.hud_fields.items())[:8]
            )
            lines.append(f"  HUD: {hfs}")
        ct = self.causal_rules
        if ct:
            rules = ", ".join(f"{k}->{v['inferred_role']}" for k, v in list(ct.items())[:6])
            lines.append(f"  CAUSAL RULES: {rules}")
        if self.rule_flips:
            lines.append(f"  RULE FLIPS ({len(self.rule_flips)}): {self.rule_flips[-1].detail}")
        return "\n".join(lines)


# ---- Live Frame-0 Parallel Semantic Grounder (<150 ms Burst) -------------------------------------

class Frame0Grounder:
    """<150 ms Parallel Frame-0 Semantic Grounder combining JevSystemOne + CanvasHudOcr + HyperWorld."""

    def __init__(
        self,
        *,
        jev: Any = None,
        world: Any = None,
        ocr: CanvasHudOcr | None = None,
    ) -> None:
        self.ocr = ocr if ocr is not None else CanvasHudOcr(preload_bank=True)
        if world is not None:
            self.world = world
        elif _hyper_world is not None:
            self.world = _hyper_world.HyperWorld()
        else:
            self.world = None
        if jev is not None:
            self.jev = jev
        elif _jev_s1 is not None:
            self.jev = _jev_s1.JevSystemOne()
        else:
            self.jev = None
        # Dedicated isolated thread pools: hung network Jev calls can NEVER starve local OCR/World lanes!
        self._local_pool = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="frame0-local")
        self._jev_pool = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="frame0-jev")
        self._jev_inflight: concurrent.futures.Future[Any] | None = None

    def close(self) -> None:
        self._local_pool.shutdown(wait=False)
        self._jev_pool.shutdown(wait=False)

    def _run_jev_lane(
        self,
        frame_rgb: np.ndarray,
        role_queries: dict[str, str],
        task_hint: str,
        timeout_s: float,
    ) -> tuple[dict[str, Any] | None, float, str | None]:
        t0 = time.perf_counter()
        if self.jev is None or not getattr(self.jev, "available", False):
            return None, 0.0, "jev_unavailable"
        try:
            res = self.jev.locate(
                frame_rgb,
                role_queries,
                context=task_hint,
                present_thresh=0.50,
                timeout_s=timeout_s,
            )
            ms = (time.perf_counter() - t0) * 1000.0
            if isinstance(res, dict) and res.get("_ok"):
                return res, ms, None
            return None, ms, str((res or {}).get("_error", "jev_not_ok"))
        except Exception as exc:
            ms = (time.perf_counter() - t0) * 1000.0
            return None, ms, f"jev_exc:{type(exc).__name__}:{exc}"

    def _run_world_lane(
        self,
        frame_rgb: np.ndarray,
        burst_frames: list[tuple[np.ndarray, float]] | None,
        bg_tol: int,
    ) -> tuple[tuple[int, int, int], list[dict[str, Any]], dict[str, Any], float]:
        t0 = time.perf_counter()
        bg_rgb = _estimate_bg_rgb(frame_rgb)
        world_snap: dict[str, Any] = {}
        if self.world is not None:
            try:
                if burst_frames and len(burst_frames) >= 2:
                    world_snap = self.world.compile_burst(burst_frames)
                else:
                    world_snap = self.world.step(frame_rgb)
                if world_snap.get("bg_rgb"):
                    b = world_snap["bg_rgb"]
                    bg_rgb = (int(b[0]), int(b[1]), int(b[2]))
            except Exception:
                world_snap = {}

        blobs = _extract_playfield_blobs(frame_rgb, bg_rgb, bg_tol=bg_tol, extract_templates=True, downsample=2)
        # Attach velocities from HyperWorld moving entities if available
        moving = world_snap.get("moving") or []
        for m in moving:
            mx, my = float(m.get("x", 0.0)), float(m.get("y", 0.0))
            mvx, mvy = float(m.get("vx", 0.0)), float(m.get("vy", 0.0))
            mspd = float(m.get("speed", math.hypot(mvx, mvy)))
            best_b = None
            best_d = 42.0
            for b in blobs:
                d = math.hypot(b["cx"] - mx, b["cy"] - my)
                if d < best_d:
                    best_d = d
                    best_b = b
            if best_b is not None:
                best_b["vx"] = mvx
                best_b["vy"] = mvy
                best_b["speed"] = mspd
        ms = (time.perf_counter() - t0) * 1000.0
        return bg_rgb, blobs, world_snap, ms

    def ground(
        self,
        frame0: np.ndarray,
        *,
        burst_frames: list[tuple[np.ndarray, float]] | None = None,
        role_queries: dict[str, str] | None = None,
        task_hint: str = "",
        use_jev: bool = True,
        jev_budget_ms: float = 115.0,
        actor_hint: tuple[float, float] | None = None,
        bg_tol: int = 24,
        ts: float | None = None,
    ) -> EntityGraph:
        """Execute <150 ms parallel Frame-0 burst and emit a live `EntityGraph`."""
        t_start = time.perf_counter()
        rgb = np.ascontiguousarray(frame0[:, :, :3], dtype=np.uint8)
        H, W = rgb.shape[:2]
        queries = dict(DEFAULT_ROLE_QUERIES if role_queries is None else role_queries)

        # Launch local CPU lanes on isolated pool + Jev on separate network pool (prevents starvation!)
        fut_ocr = self._local_pool.submit(self.ocr.scan_frame, rgb)
        fut_world = self._local_pool.submit(self._run_world_lane, rgb, burst_frames, bg_tol)
        fut_jev = None
        jev_skipped_reason: str | None = None
        if use_jev and self.jev is not None and getattr(self.jev, "available", False):
            # Do not pile new Jev requests behind a still-hung prior call
            if self._jev_inflight is not None and not self._jev_inflight.done():
                jev_skipped_reason = "jev_prior_call_inflight"
            else:
                fut_jev = self._jev_pool.submit(
                    self._run_jev_lane,
                    rgb,
                    queries,
                    task_hint,
                    max(0.04, float(jev_budget_ms) / 1000.0),
                )
                self._jev_inflight = fut_jev

        # Collect local lanes (always fast: ~12-20 ms total, never blocked by Jev)
        ocr_res = fut_ocr.result()
        bg_rgb, raw_blobs, _world_snap, world_ms = fut_world.result()

        # Wait on Jev lane ONLY up to remaining budget so wall-clock stays strictly < 150 ms!
        jev_res: dict[str, Any] | None = None
        jev_ms = 0.0
        jev_err: str | None = jev_skipped_reason
        if fut_jev is not None:
            elapsed_ms = (time.perf_counter() - t_start) * 1000.0
            rem_s = max(0.001, (float(jev_budget_ms) - elapsed_ms) / 1000.0)
            try:
                jev_res, jev_ms, jev_err = fut_jev.result(timeout=rem_s)
                self._jev_inflight = None
            except concurrent.futures.TimeoutError:
                jev_res = None
                jev_ms = (time.perf_counter() - t_start) * 1000.0
                jev_err = "jev_budget_timeout"
            except Exception as exc:
                jev_res = None
                jev_ms = (time.perf_counter() - t_start) * 1000.0
                jev_err = f"jev_future_err:{exc}"
                self._jev_inflight = None
        elif jev_err is None:
            jev_err = "jev_disabled_or_offline"

        # ---- Merge Lanes A + B + C (<3 ms) -------------------------------------------------------
        t_merge = time.perf_counter()

        # 1. HUD boxes = OCR HUD boxes + Jev HUD box (if reasonable HUD strip/corner)
        hud_boxes: list[tuple[int, int, int, int]] = list(ocr_res.get("hud_boxes") or [])
        if jev_res and isinstance(jev_res.get("hud"), dict) and jev_res["hud"].get("present"):
            jh = jev_res["hud"]
            jh_h = int(jh.get("h", 0))
            if 10 <= jh_h <= int(H * 0.35):
                hud_boxes.append((int(jh["x0"]), int(jh["y0"]), int(jh["x1"]), int(jh["y1"])))
        hud_boxes = CanvasHudOcr._cluster_hud_boxes(hud_boxes, W, H, pad_x=12, pad_y=6) if hud_boxes else []

        # 2. Numbered waypoints from OCR lane
        eid = 1
        numbered_waypoints: list[GroundedEntity] = []
        wp_boxes: list[tuple[int, int, int, int]] = []
        for ns in (ocr_res.get("numbered_shapes") or []):
            numbered_waypoints.append(
                GroundedEntity(
                    id=eid,
                    role="numbered_waypoints",
                    cluster_id=-1,
                    x=ns.cx,
                    y=ns.cy,
                    w=ns.w,
                    h=ns.h,
                    bbox=ns.bbox,
                    area=ns.area,
                    rgb=ns.rgb,
                    number=ns.value,
                    label=f"waypoint_{ns.value}",
                    conf=ns.conf,
                )
            )
            wp_boxes.append(ns.bbox)
            eid += 1

        # 3. Filter raw playfield blobs: remove anything inside HUD boxes or overlapping numbered waypoints
        play_blobs: list[dict[str, Any]] = []
        for b in raw_blobs:
            cx, cy = b["cx"], b["cy"]
            bx = (b["x0"], b["y0"], b["x1"], b["y1"])
            in_hud = any(hx0 <= cx <= hx1 and hy0 <= cy <= hy1 for (hx0, hy0, hx1, hy1) in hud_boxes)
            if in_hud:
                continue
            in_wp = any(_box_iou(bx, wb) > 0.35 for wb in wp_boxes)
            if in_wp:
                continue
            play_blobs.append(b)

        # 4. Unsupervised appearance clustering (ZERO hardcoded colors!)
        proto_list, blob_cids = _cluster_blobs(play_blobs, rgb_tol=44)
        prototypes: dict[int, ClusterPrototype] = {p.cluster_id: p for p in proto_list}

        def _snap_box_to_blob(box: dict[str, Any], *, taken_cids: set[int]) -> int | None:
            jbox = (int(box["x0"]), int(box["y0"]), int(box["x1"]), int(box["y1"]))
            jcx, jcy = float(box["cx"]), float(box["cy"])
            best_bi: int | None = None
            best_sc = -1e9
            norm_d = float(max(60.0, math.hypot(box.get("w", 40), box.get("h", 40))))
            for bi, b in enumerate(play_blobs):
                cid = blob_cids[bi]
                bb = (b["x0"], b["y0"], b["x1"], b["y1"])
                iou = _box_iou(jbox, bb)
                dist = math.hypot(b["cx"] - jcx, b["cy"] - jcy)
                if iou <= 0.0 and dist > max(85.0, norm_d * 1.35):
                    continue
                sc = iou * 2.5 - (dist / norm_d)
                if cid in taken_cids:
                    sc -= 1.25
                if sc > best_sc:
                    best_sc = sc
                    best_bi = bi
            return best_bi

        taken_cids: set[int] = set()

        # Priority 0: Explicit causal actor_hint `(x, y)` if provided (e.g. from HyperWorld.ground_reality)
        if actor_hint is not None and play_blobs:
            ax, ay = float(actor_hint[0]), float(actor_hint[1])
            best_bi = min(range(len(play_blobs)), key=lambda i: math.hypot(play_blobs[i]["cx"] - ax, play_blobs[i]["cy"] - ay))
            if math.hypot(play_blobs[best_bi]["cx"] - ax, play_blobs[best_bi]["cy"] - ay) <= 70.0:
                cid = blob_cids[best_bi]
                prototypes[cid].role = "player"
                prototypes[cid].source = "causal_hint"
                taken_cids.add(cid)

        # Priority 1: Jev batched semantic grounding snap -> binds entire visual prototype cluster!
        if jev_res is not None:
            for rname in ("player", "hazards", "targets"):
                if rname == "player" and any(p.role == "player" for p in prototypes.values()):
                    continue
                jitem = jev_res.get(rname)
                if not isinstance(jitem, dict) or not jitem.get("present"):
                    continue
                bi = _snap_box_to_blob(jitem, taken_cids=taken_cids)
                if bi is None:
                    continue
                cid = blob_cids[bi]
                if cid in taken_cids:
                    continue
                prototypes[cid].role = rname
                prototypes[cid].source = "jev+hyperworld"
                taken_cids.add(cid)

        # Priority 2: Domain-general structural & motion offline fallback (ZERO hardcoded color rules!)
        unbound = [p for p in prototypes.values() if p.cluster_id not in taken_cids]

        # 2a. Player fallback: prefer a compact singleton cluster (`count == 1`)
        if not any(p.role == "player" for p in prototypes.values()) and unbound:
            singletons = [p for p in unbound if p.count == 1]
            if singletons:
                # Prefer compact avatar-sized singleton closest to playfield center / lower-center
                def _player_prior(p: ClusterPrototype) -> float:
                    mem = next(b for i, b in enumerate(play_blobs) if blob_cids[i] == p.cluster_id)
                    dc = math.hypot((mem["cx"] - 0.5 * W) / max(1.0, W), (mem["cy"] - 0.62 * H) / max(1.0, H))
                    return dc
                pick = min(singletons, key=_player_prior)
                pick.role = "player"
                pick.source = "structural_singleton"
                taken_cids.add(pick.cluster_id)
                unbound = [p for p in unbound if p.cluster_id != pick.cluster_id]

        # 2b. Hazards / Targets fallback among remaining unbound clusters using motion & multiplicity priors
        #     (Remember: HudDeltaTracker empirically validates & auto-flips these on first contacts!)
        if unbound:
            has_haz = any(p.role == "hazards" for p in prototypes.values())
            has_tgt = any(p.role == "targets" for p in prototypes.values())
            if not has_haz and not has_tgt:
                # Sort by motion speed first (moving autonomous clusters are safer risk-averse hazard priors),
                # then by count descending.
                any_moving = any(p.mean_speed > 8.0 for p in unbound)
                if any_moving:
                    ordered = sorted(unbound, key=lambda p: (-p.mean_speed, -p.count))
                else:
                    ordered = sorted(unbound, key=lambda p: (-p.count, -p.area_max))
                ordered[0].role = "hazards"
                ordered[0].source = "structural_motion" if any_moving else "structural_cluster"
                taken_cids.add(ordered[0].cluster_id)
                if len(ordered) >= 2:
                    ordered[1].role = "targets"
                    ordered[1].source = "structural_cluster"
                    taken_cids.add(ordered[1].cluster_id)
            elif not has_haz:
                pick = max(unbound, key=lambda p: (p.mean_speed, p.count))
                pick.role = "hazards"
                pick.source = "structural_cluster"
                taken_cids.add(pick.cluster_id)
            elif not has_tgt:
                pick = max(unbound, key=lambda p: (-p.mean_speed, p.count))
                pick.role = "targets"
                pick.source = "structural_cluster"
                taken_cids.add(pick.cluster_id)

        # 5. Materialize grounded entities
        entities: list[GroundedEntity] = []
        for bi, b in enumerate(play_blobs):
            cid = blob_cids[bi]
            proto = prototypes[cid]
            entities.append(
                GroundedEntity(
                    id=eid,
                    role=proto.role,
                    cluster_id=cid,
                    x=b["cx"],
                    y=b["cy"],
                    vx=float(b.get("vx", 0.0)),
                    vy=float(b.get("vy", 0.0)),
                    w=b["w"],
                    h=b["h"],
                    bbox=(b["x0"], b["y0"], b["x1"], b["y1"]),
                    area=b["area"],
                    rgb=b["rgb"],
                    label=f"{proto.role}_{eid}",
                    conf=1.0 if proto.source.startswith("jev") else 0.8,
                )
            )
            eid += 1

        merge_ms = (time.perf_counter() - t_merge) * 1000.0
        total_ms = (time.perf_counter() - t_start) * 1000.0

        timing = {
            "total_ms": round(total_ms, 2),
            "ocr_ms": round(float(ocr_res.get("ms", 0.0)), 2),
            "world_ms": round(world_ms, 2),
            "jev_ms": round(jev_ms, 2),
            "merge_ms": round(merge_ms, 2),
            "jev_used": jev_res is not None,
            "jev_error": jev_err,
        }

        return EntityGraph(
            frame_shape=(H, W),
            bg_rgb=bg_rgb,
            prototypes=prototypes,
            entities=entities,
            numbered_waypoints=numbered_waypoints,
            hud_boxes=hud_boxes,
            hud_fields=dict(ocr_res.get("fields") or {}),
            ocr=self.ocr,
            world=self.world,
            timing_ms=timing,
            jev_raw=jev_res,
            ts=ts,
        )

    @classmethod
    def from_reflex(
        cls,
        api: Any,
        *,
        burst: bool = True,
        burst_gap_ms: int = 40,
        role_queries: dict[str, str] | None = None,
        task_hint: str = "",
        use_jev: bool = True,
        jev_budget_ms: float = 115.0,
    ) -> EntityGraph:
        """One-line helper for `ReflexAPI`: captures Frame 0 (or 2-frame burst) and returns live `EntityGraph`."""
        grounder = cls(
            jev=getattr(api, "jev", None),
            world=getattr(api, "world", None),
        )
        try:
            t0 = time.monotonic()
            f0, _ = api.frame()
            burst_frames: list[tuple[np.ndarray, float]] | None = None
            if burst:
                api.sleep(burst_gap_ms)
                t1 = time.monotonic()
                f1, _ = api.frame()
                burst_frames = [(f0, t0), (f1, t1)]
                target_frame = f1
            else:
                target_frame = f0
            return grounder.ground(
                target_frame,
                burst_frames=burst_frames,
                role_queries=role_queries,
                task_hint=task_hint,
                use_jev=use_jev,
                jev_budget_ms=jev_budget_ms,
                ts=time.monotonic(),
            )
        finally:
            grounder.close()
