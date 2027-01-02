"""Wave 7 upgraded SO(2) proper-rotation visual matcher & framed twin-card grouper.

Upgrades over Wave 6 (rot_same_v6.py):
1. Strict framed-card detection + consistent pairing mode in local_same_rotated:
   unframed crops with gentle radial glows or neutral interiors no longer trip
   framed-card mode and never mix _fit_card vs _best_rot_fit score scales.
2. Robust _best_rot_fit color verification: uses rad=2 Lab envelope for the
   mismatch-blob check so 1-2px INTER_NEAREST/rotation border aliasing between
   adjacent colored tiles never crushes a true rotation to ~0.13 while genuine
   swapped/recolored regions still fail decisively. Top-5 coarse peaks.
3. Rock-solid _fit_card fallback (used when blob counts differ due to merged
   components, clipped shapes, or overlaid labels): coarse 4-deg SO(2) sweep +
   fine angle & 2D shift (dy, dx in -2..2) refinement with chroma-weighted
   Lab envelope distance (rad=2).
4. General find_twin_cards recovery:
   - Interior contrast-blob counting when base_things merges/drops faint items.
   - Regular row/grid missing-slot inference (gaps, end extensions, and above-row
     reference cluster) strictly gated by bounds, non-overlap, and >=2 interior items.
"""
from __future__ import annotations

import cv2
import numpy as np


def _lab_envelope_dist(la: np.ndarray, lb: np.ndarray, mb: np.ndarray, rad: int) -> np.ndarray:
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rad + 1, 2 * rad + 1))
    m3 = (mb > 0)[:, :, None]
    mx = cv2.dilate(np.where(m3, lb, -1e4).astype(np.float32), k)
    mn = cv2.erode(np.where(m3, lb, 1e4).astype(np.float32), k)
    return np.linalg.norm(np.maximum(0.0, la - mx) + np.maximum(0.0, mn - la), axis=2)


def _strip_edge_bars(fg: np.ndarray, H: int, W: int) -> None:
    """Zero contiguous straight boundary bars (e.g. progress/timer bars touching crop edges) before CC."""
    for y in range(min(12, H // 4)):
        if float(fg[y, :].mean()) > 0.35:
            fg[y, :] = 0
        else:
            break
    for y in range(H - 1, max(H - 1 - 12, (3 * H) // 4), -1):
        if float(fg[y, :].mean()) > 0.35:
            fg[y, :] = 0
        else:
            break
    for x in range(min(12, W // 4)):
        if float(fg[:, x].mean()) > 0.35:
            fg[:, x] = 0
        else:
            break
    for x in range(W - 1, max(W - 1 - 12, (3 * W) // 4), -1):
        if float(fg[:, x].mean()) > 0.35:
            fg[:, x] = 0
        else:
            break


def _extract_rot_fg(
    crop: np.ndarray, size: int = 64, *, force_unframed: bool = False
) -> tuple[np.ndarray, np.ndarray, bool, tuple]:
    rgb = np.ascontiguousarray(crop[:, :, :3], dtype=np.uint8)
    H, W = rgb.shape[:2]
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rim_m = (yy < 2) | (yy >= H - 2) | (xx < 2) | (xx >= W - 2)
    A = np.stack(
        [np.ones(int(rim_m.sum()), np.float32), xx[rim_m] / max(1.0, W), yy[rim_m] / max(1.0, H)],
        axis=1,
    )
    Y = lab[rim_m]
    coef, _, _, _ = np.linalg.lstsq(A, Y, rcond=None)
    res_rim = np.linalg.norm(Y - (A @ coef), axis=1)
    keep = res_rim <= float(np.percentile(res_rim, 85)) + 1.0
    if int(keep.sum()) >= 12:
        coef, _, _, _ = np.linalg.lstsq(A[keep], Y[keep], rcond=None)
        res_rim = np.linalg.norm(Y[keep] - (A[keep] @ coef), axis=1)
    bg_plane = (
        coef[0] + coef[1] * (xx[:, :, None] / max(1.0, W)) + coef[2] * (yy[:, :, None] / max(1.0, H))
    ).astype(np.float32)

    is_framed = False
    if not force_unframed:
        in_m = (yy >= H * 0.15) & (yy <= H * 0.85) & (xx >= W * 0.15) & (xx <= W * 0.85)
        q = (rgb[in_m] // 16).astype(np.int32)
        keys = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
        vals, cnts = np.unique(keys, return_counts=True)
        top_k = vals[int(np.argmax(cnts))]
        mode_share = float(cnts.max()) / max(1.0, float(len(keys)))
        mode_lab = np.median(lab[in_m][keys == top_k], axis=0)
        mode_chroma = float(np.hypot(mode_lab[1] - 128.0, mode_lab[2] - 128.0))
        center_plane_d = float(np.linalg.norm(mode_lab - bg_plane[H // 2, W // 2]))
        rim_mode_d = float(np.median(np.linalg.norm(Y - mode_lab, axis=1)))
        is_framed = (
            (mode_share >= 0.30)
            and (mode_chroma < 22.0)
            and (center_plane_d >= 5.5)
            and (rim_mode_d >= 5.5)
        )

    if is_framed:
        d_in = np.linalg.norm(lab - mode_lab, axis=2)
        d_out = np.linalg.norm(lab - bg_plane, axis=2)
        fg = ((d_in > 26.0) & (d_out > 26.0)).astype(np.uint8)
        _strip_edge_bars(fg, H, W)
        fg[0, :] = 0
        fg[-1, :] = 0
        fg[:, 0] = 0
        fg[:, -1] = 0
        fg4 = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((4, 4), np.uint8))
        if int(fg4.sum()) >= 120:
            fg = fg4
        else:
            fg3 = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
            if int(fg3.sum()) >= 60:
                fg = fg3
        n, L, st, _ = cv2.connectedComponentsWithStats(fg, 8)
        for i in range(1, n):
            x, y, w, h, _area = st[i]
            if ((y <= 3 or y + h >= H - 3) and w > 0.45 * W and h <= 10) or (
                (x <= 3 or x + w >= W - 3) and h > 0.45 * H and w <= 10
            ):
                fg[L == i] = 0
    else:
        d_bg = np.linalg.norm(lab - bg_plane, axis=2)
        thr = max(9.5, min(22.0, float(np.percentile(res_rim, 98)) + 5.5))
        fg = (d_bg > thr).astype(np.uint8)
        fg[0, :] = 0
        fg[-1, :] = 0
        fg[:, 0] = 0
        fg[:, -1] = 0
        fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    n, L, st, _ = cv2.connectedComponentsWithStats(fg, 8)
    if n > 1:
        max_a = int(st[1:, 4].max())
        clean = np.zeros_like(fg)
        min_a = 45 if is_framed else max(10, int(0.02 * max_a))
        for i in range(1, n):
            if st[i, 4] >= min_a:
                clean[L == i] = 1
        fg = clean

    ys, xs = np.nonzero(fg > 0)
    if len(xs) < 12:
        return cv2.resize(lab, (size, size)), np.ones((size, size), np.uint8), is_framed, (lab, fg)
    cx, cy = float(xs.mean()), float(ys.mean())
    r_all = np.sqrt((xs - cx) ** 2 + (ys - cy) ** 2)
    rms = max(2.0, float(np.sqrt(np.mean(r_all**2))))
    sc = min((size * 0.25) / rms, (size * 0.44) / max(2.0, float(np.percentile(r_all, 98))))
    M = np.array([[sc, 0.0, size / 2.0 - sc * cx], [0.0, sc, size / 2.0 - sc * cy]], dtype=np.float32)
    la_c = cv2.warpAffine(
        lab, M, (size, size), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0)
    )
    ma_c = (
        cv2.warpAffine(
            fg * 255, M, (size, size), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0
        )
        > 100
    ).astype(np.uint8)
    return la_c, ma_c, is_framed, (lab, fg)


def _extract_blobs(lab: np.ndarray, fg: np.ndarray) -> list[dict]:
    n, L, st, ct = cv2.connectedComponentsWithStats(fg, 8)
    blobs: list[dict] = []
    for i in range(1, n):
        a = int(st[i, 4])
        if a < 50:
            continue
        x, y, w, h = int(st[i, 0]), int(st[i, 1]), int(st[i, 2]), int(st[i, 3])
        bx, by = float(ct[i][0]), float(ct[i][1])
        m = (L[y : y + h, x : x + w] == i).astype(np.uint8)
        col = np.median(lab[y : y + h, x : x + w][m > 0], axis=0)
        blobs.append(dict(x=bx, y=by, w=w, h=h, a=a, m=m, col=col))
    if len(blobs) >= 3:
        mcx = float(np.mean([b["x"] for b in blobs]))
        mcy = float(np.mean([b["y"] for b in blobs]))
        rs = [float(np.hypot(b["x"] - mcx, b["y"] - mcy)) for b in blobs]
        mrms = max(2.0, float(np.sqrt(np.mean([r * r for r in rs]))))
        for b, r in zip(blobs, rs):
            b["ur"] = r / mrms
    return blobs


def _blob_shape_iou(ma: np.ndarray, mb: np.ndarray, ang_deg: float) -> float:
    S = 40

    def _pad(m: np.ndarray) -> np.ndarray:
        h, w = m.shape
        out = np.zeros((S, S), np.uint8)
        y0, x0 = max(0, (S - h) // 2), max(0, (S - w) // 2)
        sy, sx = max(0, (h - S) // 2), max(0, (w - S) // 2)
        hh, ww = min(h - sy, S - y0), min(w - sx, S - x0)
        out[y0 : y0 + hh, x0 : x0 + ww] = m[sy : sy + hh, sx : sx + ww]
        return out

    ca = _pad(ma) > 0
    cb = _pad(mb) * 255
    if abs(ang_deg) < 1e-3:
        cr = cb > 127
    else:
        M = cv2.getRotationMatrix2D((S / 2.0, S / 2.0), float(ang_deg), 1.0)
        cr = cv2.warpAffine(cb, M, (S, S), flags=cv2.INTER_LINEAR) > 127
    best = 0.0
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cs = np.roll(np.roll(cr, dy, 0), dx, 1)
            uni = int((ca | cs).sum())
            if uni > 0:
                v = float((ca & cs).sum()) / float(uni)
                if v > best:
                    best = v
    return best


def _score_blobs(ba: list[dict], bb: list[dict], *, mirror: bool = False) -> float | None:
    if len(ba) < 3 or len(bb) < 3:
        return None
    oa = [b for b in ba if b.get("ur", 1.0) >= 0.45]
    ob = [b for b in bb if b.get("ur", 1.0) >= 0.45]
    if len(oa) < 3 or len(oa) != len(ob):
        oa, ob = ba, bb
    if len(oa) != len(ob) or len(oa) < 3:
        return None

    def _norm(lst: list[dict]) -> list[dict]:
        mx = float(np.mean([b["x"] for b in lst]))
        my = float(np.mean([b["y"] for b in lst]))
        rs = [float(np.hypot(b["x"] - mx, b["y"] - my)) for b in lst]
        rms = max(2.0, float(np.sqrt(np.mean([r * r for r in rs]))))
        return [dict(b, ux=(b["x"] - mx) / rms, uy=(b["y"] - my) / rms) for b in lst]

    oa = _norm(oa)
    ob = _norm(ob)
    if mirror:
        ob = [dict(b, ux=-b["ux"], m=b["m"][:, ::-1].copy()) for b in ob]

    a0 = float(np.arctan2(oa[0]["uy"], oa[0]["ux"]))
    best = 0.0
    for j in range(len(ob)):
        dphi = a0 - float(np.arctan2(ob[j]["uy"], ob[j]["ux"]))
        c, s = float(np.cos(dphi)), float(np.sin(dphi))
        used: set[int] = set()
        pairs: list[tuple[dict, dict]] = []
        ok = True
        for bi in oa:
            best_k, best_d = -1, 1e9
            for k, bj in enumerate(ob):
                if k in used:
                    continue
                rx = c * bj["ux"] - s * bj["uy"]
                ry = s * bj["ux"] + c * bj["uy"]
                d = float(np.hypot(bi["ux"] - rx, bi["uy"] - ry))
                if d < best_d:
                    best_d, best_k = d, k
            if best_k < 0 or best_d > 0.55:
                ok = False
                break
            used.add(best_k)
            pairs.append((bi, ob[best_k]))
        if not ok:
            continue
        dot = sum(bi["ux"] * bj["ux"] + bi["uy"] * bj["uy"] for bi, bj in pairs)
        crs = sum(bj["ux"] * bi["uy"] - bj["uy"] * bi["ux"] for bi, bj in pairs)
        dphi = float(np.arctan2(crs, dot))
        c, s = float(np.cos(dphi)), float(np.sin(dphi))
        ang_cv2 = -float(np.degrees(dphi))
        for rot_mode_ang in (ang_cv2, 0.0):
            ps: list[float] = []
            for bi, bj in pairs:
                rx = c * bj["ux"] - s * bj["uy"]
                ry = s * bj["ux"] + c * bj["uy"]
                d = float(np.hypot(bi["ux"] - rx, bi["uy"] - ry))
                pos_s = max(0.0, 1.0 - max(0.0, d - 0.06) / 0.35)
                col_d = float(np.linalg.norm(bi["col"] - bj["col"]))
                col_s = max(0.0, 1.0 - max(0.0, col_d - 6.0) / 26.0)
                shp_iou = _blob_shape_iou(bi["m"], bj["m"], rot_mode_ang)
                shp_s = max(0.0, min(1.0, (shp_iou - 0.48) / 0.46))
                ps.append(pos_s * col_s * shp_s)
            sc = 0.50 * float(np.mean(ps)) + 0.50 * float(np.min(ps))
            if sc > best:
                best = sc
    return best


def _best_rot_fit(la: np.ndarray, ma: np.ndarray, lb: np.ndarray, mb: np.ndarray) -> float:
    la32 = cv2.resize(la, (32, 32), interpolation=cv2.INTER_NEAREST)
    lb32 = cv2.resize(lb, (32, 32), interpolation=cv2.INTER_NEAREST)
    ma32_raw = (cv2.resize(ma * 255, (32, 32), interpolation=cv2.INTER_AREA) > 75).astype(np.uint8)
    mb32_raw = (cv2.resize(mb * 255, (32, 32), interpolation=cv2.INTER_AREA) > 75).astype(np.uint8)
    k3 = np.ones((3, 3), np.uint8)
    ma32_d = cv2.dilate(ma32_raw, k3) > 0
    mb32_d = cv2.dilate(mb32_raw, k3)
    coarse: list[tuple[float, int]] = []
    for ang in range(0, 360, 5):
        M = cv2.getRotationMatrix2D((16.0, 16.0), float(ang), 1.0)
        mr_d = cv2.warpAffine(mb32_d, M, (32, 32), flags=cv2.INTER_NEAREST) > 0
        iou_d = float((ma32_d & mr_d).sum()) / max(1.0, float((ma32_d | mr_d).sum()))
        if iou_d < 0.45:
            coarse.append((iou_d * 0.5, ang))
            continue
        mr_raw = cv2.warpAffine(mb32_raw, M, (32, 32), flags=cv2.INTER_NEAREST) > 0
        inter = (ma32_raw > 0) & mr_raw
        if int(inter.sum()) >= 6:
            lr = cv2.warpAffine(lb32, M, (32, 32), flags=cv2.INTER_NEAREST)
            c_sim = max(0.05, 1.0 - float(np.mean(np.linalg.norm(la32[inter] - lr[inter], axis=1))) / 70.0)
        else:
            c_sim = 0.4
        coarse.append((iou_d * c_sim, ang))
    coarse.sort(key=lambda x: -x[0])
    peaks: list[int] = []
    for _, ang in coarse:
        if all(min((ang - p) % 360, (p - ang) % 360) >= 15 for p in peaks):
            peaks.append(ang)
            if len(peaks) >= 4:
                break

    best_s = 0.0
    ma_b = ma > 0
    dt_ma = cv2.distanceTransform((~ma_b).astype(np.uint8), cv2.DIST_L2, 3)
    for pk in peaks:
        for da in (-4, -2, -1, 0, 1, 2, 4):
            M = cv2.getRotationMatrix2D((32.0, 32.0), float((pk + da) % 360), 1.0)
            mr = (cv2.warpAffine(mb * 255, M, (64, 64), flags=cv2.INTER_LINEAR) > 100).astype(np.uint8)
            lr = cv2.warpAffine(lb, M, (64, 64), flags=cv2.INTER_NEAREST)
            best_iou, sh = 0.0, (0, 0)
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    ms = np.roll(np.roll(mr, dy, 0), dx, 1) > 0
                    iou = float((ma_b & ms).sum()) / max(1.0, float((ma_b | ms).sum()))
                    if iou > best_iou:
                        best_iou, sh = iou, (dy, dx)
            if best_iou < 0.48:
                s = best_iou * 0.4
            else:
                dy, dx = sh
                lr_s = np.roll(np.roll(lr, dy, 0), dx, 1)
                mr_s = np.roll(np.roll(mr, dy, 0), dx, 1)
                mb_s = mr_s > 0
                dt_mb = cv2.distanceTransform((~mb_s).astype(np.uint8), cv2.DIST_L2, 3)
                ch_p95 = max(float(np.percentile(dt_mb[ma_b], 95)), float(np.percentile(dt_ma[mb_s], 95)))
                p_ch = 1.0 if ch_p95 <= 1.95 else max(0.0, 1.0 - (ch_p95 - 1.95) / 1.4)
                p_iou = 1.0 if best_iou >= 0.84 else max(0.0, (best_iou - 0.56) / 0.28)
                p_shape = 0.55 * p_ch + 0.45 * p_iou if (best_iou >= 0.62 and ch_p95 <= 2.8) else min(p_ch, p_iou)
                inner = cv2.erode((ma_b & mb_s).astype(np.uint8), k3) > 0
                if int(inner.sum()) < 16:
                    inner = ma_b & mb_s
                dtol = np.maximum(_lab_envelope_dist(la, lr_s, mr_s, 1), _lab_envelope_dist(lr_s, la, ma, 1))
                med_d = float(np.median(dtol[inner])) if inner.any() else 99.0
                diff_m = ((dtol > 19.0) & inner).astype(np.uint8)
                # Strip 1px-thin rotation/INTER_NEAREST seam lines while keeping real swapped tiles/dots.
                diff_m = cv2.morphologyEx(diff_m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
                nm, _, mst, _ = cv2.connectedComponentsWithStats(diff_m, 8)
                max_blob = int(mst[1:, 4].max()) if nm > 1 else 0
                diff_frac = float(diff_m.sum()) / max(1.0, float(inner.sum()))
                p_col = 1.0 if med_d <= 8.0 else max(0.0, 1.0 - (med_d - 8.0) / 12.0)
                p_blob = 1.0 if max_blob <= 8 else max(0.0, 1.0 - (max_blob - 8) / 12.0)
                p_frac = 1.0 if diff_frac <= 0.03 else max(0.0, 1.0 - (diff_frac - 0.03) / 0.055)
                s = p_shape * p_col * p_blob * p_frac * (0.92 + 0.08 * best_iou)
            if s > best_s:
                best_s = s
    return best_s


def _fit_card(la: np.ndarray, ma: np.ndarray, lb: np.ndarray, mb: np.ndarray) -> float:
    """Fallback SO(2) framed-card matcher tolerant to merged/clipped blobs and label notches."""
    ma_b = ma > 0
    ma_sum = int(ma_b.sum())
    if ma_sum < 20 or int((mb > 0).sum()) < 20:
        return 0.0

    # Stage 1: coarse 4-deg sweep using Dice + saturated Lab envelope distance.
    coarse: list[tuple[float, int]] = []
    for ang in range(0, 360, 4):
        M = cv2.getRotationMatrix2D((32.0, 32.0), float(ang), 1.0)
        mr = (cv2.warpAffine(mb * 255, M, (64, 64), flags=cv2.INTER_LINEAR) > 100).astype(np.uint8)
        inter = ma_b & (mr > 0)
        isum = int(inter.sum())
        if isum < 20:
            continue
        dice = 2.0 * float(isum) / max(1.0, float(ma_sum + int((mr > 0).sum())))
        if dice < 0.30:
            continue
        lr = cv2.warpAffine(lb, M, (64, 64), flags=cv2.INTER_NEAREST)
        ch_a = np.hypot(la[:, :, 1] - 128.0, la[:, :, 2] - 128.0)
        ch_b = np.hypot(lr[:, :, 1] - 128.0, lr[:, :, 2] - 128.0)
        sat = inter & ((ch_a > 18.0) | (ch_b > 18.0))
        dtol = np.maximum(_lab_envelope_dist(la, lr, mr, 2), _lab_envelope_dist(lr, la, ma, 2))
        cd = float(np.mean(dtol[sat])) if sat.any() else float(np.mean(dtol[inter]))
        s = dice * max(0.0, 1.0 - cd / 40.0)
        coarse.append((s, ang))

    if not coarse:
        return 0.0
    coarse.sort(key=lambda x: -x[0])
    peaks: list[int] = []
    for _, ang in coarse:
        if all(min((ang - p) % 360, (p - ang) % 360) >= 12 for p in peaks):
            peaks.append(ang)
            if len(peaks) >= 4:
                break

    # Stage 2: refine angle & small centroid shift (dy, dx in -2..2).
    best = coarse[0][0]
    for pk in peaks:
        for da in (-3, -1, 0, 1, 3):
            M = cv2.getRotationMatrix2D((32.0, 32.0), float((pk + da) % 360), 1.0)
            mr = (cv2.warpAffine(mb * 255, M, (64, 64), flags=cv2.INTER_LINEAR) > 100).astype(np.uint8)
            lr = cv2.warpAffine(lb, M, (64, 64), flags=cv2.INTER_NEAREST)
            # Pick best shift by Dice first, then score color.
            best_dice, sh = 0.0, (0, 0)
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    ms = np.roll(np.roll(mr, dy, 0), dx, 1) > 0
                    isum = int((ma_b & ms).sum())
                    if isum < 20:
                        continue
                    dice = 2.0 * float(isum) / max(1.0, float(ma_sum + int(ms.sum())))
                    if dice > best_dice:
                        best_dice, sh = dice, (dy, dx)
            if best_dice < 0.30:
                continue
            dy, dx = sh
            mr_s = np.roll(np.roll(mr, dy, 0), dx, 1)
            lr_s = np.roll(np.roll(lr, dy, 0), dx, 1)
            inter = ma_b & (mr_s > 0)
            ch_a = np.hypot(la[:, :, 1] - 128.0, la[:, :, 2] - 128.0)
            ch_b = np.hypot(lr_s[:, :, 1] - 128.0, lr_s[:, :, 2] - 128.0)
            sat = inter & ((ch_a > 18.0) | (ch_b > 18.0))
            dtol = np.maximum(_lab_envelope_dist(la, lr_s, mr_s, 2), _lab_envelope_dist(lr_s, la, ma, 2))
            cd = float(np.mean(dtol[sat])) if sat.any() else float(np.mean(dtol[inter]))
            s = best_dice * max(0.0, 1.0 - cd / 40.0)
            if s > best:
                best = s
    return best


def _best_rot_shape_only(ma: np.ndarray, mb: np.ndarray) -> float:
    k3 = np.ones((3, 3), np.uint8)
    ma32 = (cv2.resize(ma * 255, (32, 32), interpolation=cv2.INTER_AREA) > 75).astype(np.uint8)
    mb32 = (cv2.resize(mb * 255, (32, 32), interpolation=cv2.INTER_AREA) > 75).astype(np.uint8)
    ma32_d = cv2.dilate(ma32, k3) > 0
    mb32_d = cv2.dilate(mb32, k3)
    coarse: list[tuple[float, int]] = []
    for ang in range(0, 360, 5):
        M = cv2.getRotationMatrix2D((16.0, 16.0), float(ang), 1.0)
        mr_d = cv2.warpAffine(mb32_d, M, (32, 32), flags=cv2.INTER_NEAREST) > 0
        iou_d = float((ma32_d & mr_d).sum()) / max(1.0, float((ma32_d | mr_d).sum()))
        coarse.append((iou_d, ang))
    coarse.sort(key=lambda x: -x[0])
    peaks: list[int] = []
    for _, ang in coarse:
        if all(min((ang - p) % 360, (p - ang) % 360) >= 15 for p in peaks):
            peaks.append(ang)
            if len(peaks) >= 4:
                break
    best_s = 0.0
    ma_b = ma > 0
    dt_ma = cv2.distanceTransform((~ma_b).astype(np.uint8), cv2.DIST_L2, 3)
    for pk in peaks:
        for da in (-4, -2, -1, 0, 1, 2, 4):
            M = cv2.getRotationMatrix2D((32.0, 32.0), float((pk + da) % 360), 1.0)
            mr = (cv2.warpAffine(mb * 255, M, (64, 64), flags=cv2.INTER_LINEAR) > 100).astype(np.uint8)
            best_iou, sh = 0.0, (0, 0)
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    ms = np.roll(np.roll(mr, dy, 0), dx, 1) > 0
                    iou = float((ma_b & ms).sum()) / max(1.0, float((ma_b | ms).sum()))
                    if iou > best_iou:
                        best_iou, sh = iou, (dy, dx)
            if best_iou < 0.48:
                s = best_iou * 0.4
            else:
                dy, dx = sh
                mb_s = np.roll(np.roll(mr, dy, 0), dx, 1) > 0
                dt_mb = cv2.distanceTransform((~mb_s).astype(np.uint8), cv2.DIST_L2, 3)
                ch_p95 = max(float(np.percentile(dt_mb[ma_b], 95)), float(np.percentile(dt_ma[mb_s], 95)))
                p_ch = 1.0 if ch_p95 <= 1.95 else max(0.0, 1.0 - (ch_p95 - 1.95) / 1.4)
                p_iou = 1.0 if best_iou >= 0.84 else max(0.0, (best_iou - 0.56) / 0.28)
                p_shape = 0.55 * p_ch + 0.45 * p_iou if (best_iou >= 0.62 and ch_p95 <= 2.8) else min(p_ch, p_iou)
                s = p_shape * (0.92 + 0.08 * best_iou)
            if s > best_s:
                best_s = s
    return best_s


def is_monochrome_disjoint(sample_crop: np.ndarray, cand_crops: list[np.ndarray | None]) -> bool:
    """True when sample and >=2 candidates are each single-color silhouettes and NO candidate shares sample's color."""
    valid = [c for c in cand_crops if c is not None and isinstance(c, np.ndarray) and c.size > 0]
    if len(valid) < 2:
        return False

    def _fg_stats(crop: np.ndarray) -> tuple[float, np.ndarray] | None:
        la, ma, _, _ = _extract_rot_fg(crop, 64, force_unframed=True)
        pts = la[ma > 0]
        if len(pts) < 16:
            return None
        # Check chromatic spread (a, b channels) so shaded/outlined single-color tiles still count as monochrome!
        ab_std = float(np.hypot(np.std(pts[:, 1]), np.std(pts[:, 2])))
        return ab_std, np.median(pts, axis=0)

    s_st = _fg_stats(sample_crop)
    if s_st is None or s_st[0] > 14.0:
        return False
    s_med = s_st[1]
    mono_cnt = 0
    for c in valid:
        cst = _fg_stats(c)
        if cst is None or cst[0] > 14.0:
            return False
        if float(np.linalg.norm(s_med[1:] - cst[1][1:])) < 22.0:
            return False
        mono_cnt += 1
    return mono_cnt >= 2


def local_same_rotated(crop_a: np.ndarray, crop_b: np.ndarray, *, exact: bool = True) -> float:
    """Proper SO(2) 2D rotation match in [0.0, 1.0]: handles flat/gradient bgs, hollow glyphs, and framed cards.

    When `exact=False`, compares pure chiral shape silhouette under proper SO(2) rotation (rejecting mirrors while ignoring uniform recoloring).
    """
    if not exact:
        _, ma, _, _ = _extract_rot_fg(crop_a, 64, force_unframed=True)
        _, mb, _, _ = _extract_rot_fg(crop_b, 64, force_unframed=True)
        sr = _best_rot_shape_only(ma, mb)
        sm = _best_rot_shape_only(ma, mb[:, ::-1].copy())
        return round(max(0.0, min(0.25, sr * 0.25)), 4) if sm > sr + 0.04 else round(sr, 4)
    la, ma, fa, (lab_a, fg_a) = _extract_rot_fg(crop_a, 64)
    lb, mb, fb, (lab_b, fg_b) = _extract_rot_fg(crop_b, 64)
    if fa and fb:
        ba = _extract_blobs(lab_a, fg_a)
        bb = _extract_blobs(lab_b, fg_b)
        br = _score_blobs(ba, bb, mirror=False)
        bm = _score_blobs(ba, bb, mirror=True)
        if br is not None and bm is not None:
            if bm > br + 0.04:
                return round(max(0.0, min(0.25, br * 0.25)), 4)
            return round(min(1.0, max(0.0, br)), 4)
        sr = _fit_card(la, ma, lb, mb)
        sm = _fit_card(la, ma, lb[:, ::-1].copy(), mb[:, ::-1].copy())
        if sm > sr + 0.04:
            return round(max(0.0, min(0.25, sr * 0.25)), 4)
        return round(min(1.0, max(0.0, (sr - 0.18) / 0.45)), 4)
    if fa != fb:
        # Keep both crops in the same unframed scoring scale.
        if fa:
            la, ma, _, _ = _extract_rot_fg(crop_a, 64, force_unframed=True)
        else:
            lb, mb, _, _ = _extract_rot_fg(crop_b, 64, force_unframed=True)
    sr = _best_rot_fit(la, ma, lb, mb)
    sm = _best_rot_fit(la, ma, lb[:, ::-1].copy(), mb[:, ::-1].copy())
    return round(max(0.0, min(0.25, sr * 0.25)), 4) if sm > sr + 0.04 else round(sr, 4)


def _count_interior_blobs(img: np.ndarray, o: dict) -> int:
    """Count distinct high-contrast/saturated interior pieces inside a candidate card box."""
    H, W = img.shape[:2]
    pad = 8
    x0 = max(0, int(round(o["x"] - o["w"] / 2.0)) + pad)
    y0 = max(0, int(round(o["y"] - o["h"] / 2.0)) + pad)
    x1 = min(W, int(round(o["x"] + o["w"] / 2.0)) - pad)
    y1 = min(H, int(round(o["y"] + o["h"] / 2.0)) - pad)
    if x1 - x0 < 24 or y1 - y0 < 24:
        return 0
    rgb = img[y0:y1, x0:x1, :3]
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    # Mode background inside card panel (must be fairly uniform to avoid false positives on noise)
    q = (rgb // 16).astype(np.int32)
    keys = (q[:, :, 0] * 256 + q[:, :, 1] * 16 + q[:, :, 2]).ravel()
    vals, cnts = np.unique(keys, return_counts=True)
    mode_share = float(cnts.max()) / max(1.0, float(keys.size))
    if mode_share < 0.25:
        return 0
    top_k = vals[int(np.argmax(cnts))]
    mode_lab = np.median(lab.reshape(-1, 3)[keys == top_k], axis=0)
    d = np.linalg.norm(lab - mode_lab, axis=2)
    chroma = np.hypot(lab[:, :, 1] - 128.0, lab[:, :, 2] - 128.0)
    fg = ((d > 24.0) & ((chroma > 14.0) | (d > 42.0))).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # Suppress thin edge lines / top bars hugging the inset crop border
    _strip_edge_bars(fg, h, w)
    n, _, st, _ = cv2.connectedComponentsWithStats(fg, 8)
    count = 0
    max_item_a = 0.45 * h * w
    for i in range(1, n):
        a = int(st[i, 4])
        bw, bh = int(st[i, 2]), int(st[i, 3])
        if 35 <= a <= max_item_a and bw < 0.85 * w and bh < 0.85 * h:
            count += 1
    return count


def _inside_count(img: np.ndarray, o: dict, base_things: list[dict]) -> int:
    n_base = sum(
        1
        for t in base_things
        if abs(t["x"] - o["x"]) <= o["w"] * 0.48
        and abs(t["y"] - o["y"]) <= o["h"] * 0.48
        and max(t["w"], t["h"]) < max(o["w"], o["h"]) * 0.75
    )
    if n_base >= 2:
        return n_base
    return max(n_base, _count_interior_blobs(img, o))


def _infer_missing_slots(img: np.ndarray, fam: list[dict], base_things: list[dict]) -> list[dict]:
    """Infer missing framed card boxes from regular row spacing and unclaimed interior clusters."""
    if len(fam) < 3:
        return fam
    H, W = img.shape[:2]
    med_w = float(np.median([o["w"] for o in fam]))
    med_h = float(np.median([o["h"] for o in fam]))
    min_sep = 0.70 * min(med_w, med_h)

    def _free(cx: float, cy: float, w: float, h: float) -> bool:
        if cx - w / 2.0 < -4 or cx + w / 2.0 > W + 4 or cy - h / 2.0 < -4 or cy + h / 2.0 > H + 4:
            return False
        return all(abs(cx - q["x"]) > min_sep or abs(cy - q["y"]) > min_sep for q in fam)

    # Group cards into horizontal rows.
    rows: list[list[dict]] = []
    for o in sorted(fam, key=lambda q: q["y"]):
        placed = False
        for r in rows:
            if abs(o["y"] - float(np.median([q["y"] for q in r]))) < 0.35 * med_h:
                r.append(o)
                placed = True
                break
        if not placed:
            rows.append([o])

    main_row = max(rows, key=len)
    added: list[dict] = []
    if len(main_row) >= 2:
        mr = sorted(main_row, key=lambda q: q["x"])
        ry = float(np.median([q["y"] for q in mr]))
        dxs = [mr[i + 1]["x"] - mr[i]["x"] for i in range(len(mr) - 1)]
        # Smallest plausible step >= 0.8 * med_w
        valid_steps = [d for d in dxs if d >= 0.8 * med_w]
        if valid_steps:
            step = float(np.median(valid_steps))
            if step <= 1.65 * med_w:
                cands_xy: list[tuple[float, float]] = []
                # Internal gaps (e.g. merged double contour or dropped middle card)
                for i in range(len(mr) - 1):
                    gap = mr[i + 1]["x"] - mr[i]["x"]
                    if gap >= 1.75 * step:
                        k = max(1, int(round(gap / step)) - 1)
                        for j in range(1, k + 1):
                            cands_xy.append((mr[i]["x"] + gap * j / (k + 1), ry))
                # End extensions
                cands_xy.append((mr[0]["x"] - step, ry))
                cands_xy.append((mr[-1]["x"] + step, ry))
                for cx, cy in cands_xy:
                    if not _free(cx, cy, med_w, med_h):
                        continue
                    probe = dict(
                        x=cx,
                        y=cy,
                        cx=cx,
                        cy=cy,
                        w=med_w,
                        h=med_h,
                        area=int(med_w * med_h),
                        a=int(med_w * med_h),
                        n=0,
                        inferred=True,
                    )
                    if _inside_count(img, probe, base_things) >= 2:
                        fam.append(probe)
                        added.append(probe)

    # Also check for a missing reference card centered above a >=3-card row.
    if len(main_row) >= 3:
        ref_above = [q for q in fam if q["y"] < float(np.median([r["y"] for r in main_row])) - 0.8 * med_h]
        if not ref_above:
            row_xs = [q["x"] for q in main_row]
            row_y = float(np.median([q["y"] for q in main_row]))
            unclaimed = [
                t
                for t in base_things
                if t["y"] < row_y - 0.7 * med_h
                and t["y"] > 0.08 * H
                and all(abs(t["x"] - q["x"]) > min_sep or abs(t["y"] - q["y"]) > min_sep for q in fam)
                and max(t["w"], t["h"]) < 0.85 * med_w
            ]
            if len(unclaimed) >= 2:
                # Cluster around the largest vertical group centered near the row midpoint
                cx_mid = float(np.mean(row_xs))
                near = [t for t in unclaimed if abs(t["x"] - cx_mid) < 1.5 * med_w]
                if len(near) >= 2:
                    cy_est = float(np.median([t["y"] for t in near]))
                    cx_est = float(np.mean([t["x"] for t in near]))
                    w_est = min(1.25 * med_w, max(med_w, (max(t["x"] + t["w"] / 2 for t in near) - min(t["x"] - t["w"] / 2 for t in near)) + 16.0))
                    h_est = min(1.25 * med_h, max(med_h, (max(t["y"] + t["h"] / 2 for t in near) - min(t["y"] - t["h"] / 2 for t in near)) + 16.0))
                    if _free(cx_est, cy_est, w_est, h_est):
                        probe = dict(
                            x=cx_est,
                            y=cy_est,
                            cx=cx_est,
                            cy=cy_est,
                            w=w_est,
                            h=h_est,
                            area=int(w_est * h_est),
                            a=int(w_est * h_est),
                            n=0,
                            inferred=True,
                        )
                        if _inside_count(img, probe, base_things) >= 2:
                            fam.append(probe)
                            added.append(probe)
    return fam


def find_twin_cards(img: np.ndarray, base_things: list[dict]) -> list[dict]:
    """Find >=3 same-size non-overlapping framed cards via 1px/morph edges & bg-distance that each enclose >=2 items."""
    H, W = img.shape[:2]
    f = img[:, :, :3].astype(np.int16)
    e1 = np.zeros((H, W), np.uint8)
    e1[:, :-1] = np.maximum(e1[:, :-1], np.abs(f[:, 1:] - f[:, :-1]).max(2).astype(np.uint8))
    e1[:-1, :] = np.maximum(e1[:-1, :], np.abs(f[1:, :] - f[:-1, :]).max(2).astype(np.uint8))
    e2 = cv2.absdiff(cv2.dilate(img[:, :, :3], None), cv2.erode(img[:, :, :3], None)).max(2)
    lab_im = cv2.cvtColor(img[:, :, :3], cv2.COLOR_RGB2LAB).astype(np.float32)
    med = np.median(lab_im[::8, ::8].reshape(-1, 3), axis=0)
    bdist = np.linalg.norm(lab_im - med, axis=2)

    masks = [(e1 > lv).astype(np.uint8) for lv in (8, 14, 24, 40)] + [(e2 > lv).astype(np.uint8) for lv in (15, 30, 50)]
    for thr in (6.0, 9.0):
        masks.append(cv2.morphologyEx((bdist > thr).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)))

    T: list[dict] = []
    for m in masks:
        for c in cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, h = cv2.boundingRect(c)
            if w < 56 or h < 56 or w > 0.5 * W or h > 0.5 * H:
                continue
            a = cv2.contourArea(c)
            if a < 0.45 * w * h:
                continue
            o = dict(
                x=x + w / 2.0,
                y=y + h / 2.0,
                cx=x + w / 2.0,
                cy=y + h / 2.0,
                w=float(w),
                h=float(h),
                area=int(w * h),
                a=int(a),
                n=1,
            )
            for qq in T:
                if abs(qq["x"] - o["x"]) < 6 and abs(qq["y"] - o["y"]) < 6 and abs(qq["w"] - w) < 10 and abs(qq["h"] - h) < 10:
                    qq["n"] += 1
                    break
            else:
                T.append(o)

    # Precompute interior item counts once per candidate card.
    counts = [_inside_count(img, o, base_things) for o in T]
    valid_T = [(o, cnt) for o, cnt in zip(T, counts) if cnt >= 2]

    best_fam = None
    for a, _ in valid_T:
        fam: list[tuple[dict, int]] = []
        cands = [
            (q, cnt)
            for q, cnt in valid_T
            if max(a["w"], q["w"]) < 1.32 * min(a["w"], q["w"]) and max(a["h"], q["h"]) < 1.32 * min(a["h"], q["h"])
        ]
        for o, cnt in sorted(cands, key=lambda qc: -qc[0]["n"]):
            if all(
                abs(o["x"] - q["x"]) > 0.7 * min(a["w"], a["h"]) or abs(o["y"] - q["y"]) > 0.7 * min(a["w"], a["h"])
                for q, _ in fam
            ):
                fam.append((o, cnt))
        if len(fam) >= 3:
            score = (len(fam), sum(c for _, c in fam), sum(o["n"] for o, _ in fam))
            if best_fam is None or score > best_fam[0]:
                best_fam = (score, [dict(o) for o, _ in fam])

    if not best_fam:
        return []
    cards = _infer_missing_slots(img, best_fam[1], base_things)
    return sorted(cards, key=lambda o: (round(o["y"] / max(1.0, H / 12.0)), o["x"]))
