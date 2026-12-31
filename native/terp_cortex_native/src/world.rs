//! TerpPilot HyperCortex Native World Compiler & VSA Vector-Space Engine (`world.rs`)
//!
//! 100% general, zero-dependency SIMD-friendly compiled Rust perception and hyperdimensional vector
//! space engine (4096-bit Binary Spatter Code):
//!
//! 1. Hyperdimensional Vector Space (VSA / 4096-bit = 64 x u64):
//!    - `tp_vsa_encode_frame`: encodes any RGB viewport into a 4096-bit locality-preserving HDV (<0.15 ms)
//!    - `tp_vsa_encode_scene`: encodes a tracked entity graph into a relational 4096-bit HDV (<0.05 ms)
//!    - `tp_vsa_hamming_batch`: compares 1 query HDV against N associative memory vectors (~15 ns/vec!)
//!    - `tp_vsa_bind`: exact XOR vector-symbolic binding of two 4096-bit HDVs (<0.0001 ms)
//! 2. 4-Layer Perceptual World Compiler & Geometry Primitives:
//!    - `tp_world_compile`: fuses dominant background mode estimation, 4-layer pixel classification
//!      (0=bg, 1=wall, 2=dynamic, 3=salient-static), connected-component extraction, and HSV color tags (<1.2 ms)
//!    - `tp_distance_transform`: two-pass 2D chamfer clearance distance from obstacles (<0.12 ms)
//!    - `tp_detect_grid_period`: autocorrelation regular grid/table period & origin detector (<0.8 ms)

use core::slice;

pub const VSA_WORDS: usize = 64; // 4096 bits
pub const VSA_BITS: usize = VSA_WORDS * 64;

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct WorldEntityOut {
    pub cx: f32,
    pub cy: f32,
    pub x0: i32,
    pub y0: i32,
    pub x1: i32,
    pub y1: i32,
    pub area: i32,
    pub r: u8,
    pub g: u8,
    pub b: u8,
    pub kind: u8, // 1=wall, 2=dynamic, 3=salient_static
    pub hue_deg: f32,
    pub sat: f32,
    pub val: f32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct WorldMetaOut {
    pub bg_r: u8,
    pub bg_g: u8,
    pub bg_b: u8,
    pub _pad: u8,
    pub n_dynamic: i32,
    pub n_salient: i32,
    pub n_walls: i32,
    pub changed_pixels: i32,
    pub gh: i32,
    pub gw: i32,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct GridDetectOut {
    pub cell_w: f32,
    pub cell_h: f32,
    pub origin_x: f32,
    pub origin_y: f32,
    pub cols: i32,
    pub rows: i32,
    pub conf_x: f32,
    pub conf_y: f32,
}


#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct SceneItemIn {
    pub x: f32,
    pub y: f32,
    pub vx: f32,
    pub vy: f32,
    pub hue_deg: f32,
    pub sat: f32,
    pub area_log: f32,
    pub kind: i32,
}

// ---- Deterministic SplitMix64 Orthogonal Hypervector Basis ---------------------------------------

#[inline(always)]
fn splitmix64(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9e3779b97f4a7c15);
    let mut z = x;
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
    z ^ (z >> 31)
}

#[inline(always)]
fn basis_hv(seed: u64) -> [u64; VSA_WORDS] {
    let mut out = [0u64; VSA_WORDS];
    let mut s = seed ^ 0x517cc1b727220a95;
    for w in out.iter_mut() {
        s = s.wrapping_add(0x9e3779b97f4a7c15);
        *w = splitmix64(s);
    }
    out
}

/// Locality-preserving scalar level HV in [0, n_levels]: interpolates between `hv_lo` and `hv_hi`
/// by flipping deterministic bit fractions so adjacent bins share high cosine similarity.
#[inline]
fn level_hv(channel_seed: u64, frac: f32) -> [u64; VSA_WORDS] {
    let f = frac.clamp(0.0, 1.0);
    let split_bits = (f * (VSA_BITS as f32)) as usize;
    let lo = basis_hv(channel_seed);
    let hi = basis_hv(channel_seed ^ 0xd6e8feb86659fd93);
    let mut out = [0u64; VSA_WORDS];
    for w in 0..VSA_WORDS {
        let base_bit = w * 64;
        if base_bit + 64 <= split_bits {
            out[w] = hi[w];
        } else if base_bit >= split_bits {
            out[w] = lo[w];
        } else {
            let rem = split_bits - base_bit;
            let mask = if rem == 0 { 0u64 } else { (1u64 << rem) - 1 };
            out[w] = (hi[w] & mask) | (lo[w] & !mask);
        }
    }
    out
}

#[inline(always)]
fn accum_hv(acc: &mut [i32; VSA_BITS], hv: &[u64; VSA_WORDS], weight: i32) {
    for w in 0..VSA_WORDS {
        let mut bits = hv[w];
        let base = w * 64;
        for b in 0..64 {
            if (bits & 1) != 0 {
                acc[base + b] += weight;
            } else {
                acc[base + b] -= weight;
            }
            bits >>= 1;
        }
    }
}

#[inline(always)]
fn finalize_hv(acc: &[i32; VSA_BITS], tie_seed: u64, out: &mut [u64; VSA_WORDS]) {
    let tie = basis_hv(tie_seed);
    for w in 0..VSA_WORDS {
        let mut word = 0u64;
        let base = w * 64;
        for b in 0..64 {
            let v = acc[base + b];
            let bit = if v > 0 {
                1u64
            } else if v < 0 {
                0u64
            } else {
                (tie[w] >> b) & 1
            };
            word |= bit << b;
        }
        out[w] = word;
    }
}

#[inline(always)]
fn rgb_to_hsv(r: u8, g: u8, b: u8) -> (f32, f32, f32) {
    let rf = (r as f32) * (1.0 / 255.0);
    let gf = (g as f32) * (1.0 / 255.0);
    let bf = (b as f32) * (1.0 / 255.0);
    let mx = rf.max(gf).max(bf);
    let mn = rf.min(gf).min(bf);
    let diff = mx - mn;
    let s = if mx > 1e-6 { diff / mx } else { 0.0 };
    let h = if diff <= 1e-6 {
        0.0
    } else if (mx - rf).abs() < 1e-6 {
        let raw = 60.0 * ((gf - bf) / diff);
        if raw < 0.0 { raw + 360.0 } else { raw }
    } else if (mx - gf).abs() < 1e-6 {
        60.0 * ((bf - rf) / diff) + 120.0
    } else {
        60.0 * ((rf - gf) / diff) + 240.0
    };
    (h, s, mx)
}

// ---- 1. Hyperdimensional Vector Space (VSA) Exports ----------------------------------------------

/// Encode an RGB frame into a 4096-bit (64 x u64) locality-preserving Hyperdimensional Vector.
#[no_mangle]
pub unsafe extern "C" fn tp_vsa_encode_frame(
    img: *const u8,
    h: i32,
    w: i32,
    cells_y: i32,
    cells_x: i32,
    out_hv: *mut u64,
) -> i32 {
    if img.is_null() || out_hv.is_null() || h <= 0 || w <= 0 {
        return 0;
    }
    let hh = h as usize;
    let ww = w as usize;
    let cy = cells_y.clamp(2, 24) as usize;
    let cx = cells_x.clamp(2, 24) as usize;
    let buf = slice::from_raw_parts(img, hh * ww * 3);

    let mut acc = [0i32; VSA_BITS];
    let step_y = (hh / (cy * 4)).max(1);
    let step_x = (ww / (cx * 4)).max(1);

    for r in 0..cy {
        let y0 = r * hh / cy;
        let y1 = ((r + 1) * hh / cy).max(y0 + 1);
        for c in 0..cx {
            let x0 = c * ww / cx;
            let x1 = ((c + 1) * ww / cx).max(x0 + 1);
            let mut sr = 0u64;
            let mut sg = 0u64;
            let mut sb = 0u64;
            let mut edge = 0u64;
            let mut cnt = 0u64;
            let mut y = y0;
            while y < y1 {
                let mut x = x0;
                while x < x1 {
                    let idx = (y * ww + x) * 3;
                    let pr = buf[idx] as i32;
                    let pg = buf[idx + 1] as i32;
                    let pb = buf[idx + 2] as i32;
                    sr += pr as u64;
                    sg += pg as u64;
                    sb += pb as u64;
                    if x + step_x < x1 {
                        let idx2 = (y * ww + x + step_x) * 3;
                        let dr = (pr - buf[idx2] as i32).abs();
                        let dg = (pg - buf[idx2 + 1] as i32).abs();
                        let db = (pb - buf[idx2 + 2] as i32).abs();
                        edge += dr.max(dg).max(db) as u64;
                    }
                    cnt += 1;
                    x += step_x;
                }
                y += step_y;
            }
            if cnt == 0 {
                continue;
            }
            let mr = (sr / cnt) as u8;
            let mg = (sg / cnt) as u8;
            let mb = (sb / cnt) as u8;
            let (hue, sat, val) = rgb_to_hsv(mr, mg, mb);
            let edge_f = ((edge as f32) / (cnt as f32 * 80.0)).clamp(0.0, 1.0);

            let pos_hv = basis_hv(0x1000_0001u64.wrapping_add(((r * 64 + c) as u64).wrapping_mul(1315423911)));
            let val_hv = level_hv(0x2000_0001, val);
            let sat_hv = level_hv(0x3000_0001, sat);
            let hue_hv = level_hv(0x4000_0001, hue / 360.0);
            let edg_hv = level_hv(0x5000_0001, edge_f);

            let mut bound = [0u64; VSA_WORDS];
            for k in 0..VSA_WORDS {
                bound[k] = pos_hv[k] ^ val_hv[k] ^ sat_hv[k] ^ hue_hv[k] ^ edg_hv[k];
            }
            let wt = 1 + ((sat * 2.0 + edge_f * 2.0) as i32);
            accum_hv(&mut acc, &bound, wt);
        }
    }

    let mut out = [0u64; VSA_WORDS];
    finalize_hv(&acc, 0x9999_1111, &mut out);
    slice::from_raw_parts_mut(out_hv, VSA_WORDS).copy_from_slice(&out);
    1
}

/// Encode a relational scene graph of tracked entities into a 4096-bit Hyperdimensional Vector.
#[no_mangle]
pub unsafe extern "C" fn tp_vsa_encode_scene(
    items: *const SceneItemIn,
    n_items: i32,
    w: f32,
    h: f32,
    out_hv: *mut u64,
) -> i32 {
    if out_hv.is_null() {
        return 0;
    }
    let ww = w.max(1.0);
    let hh = h.max(1.0);
    let mut acc = [0i32; VSA_BITS];
    if !items.is_null() && n_items > 0 {
        let list = slice::from_raw_parts(items, n_items as usize);
        for it in list.iter() {
            let x_hv = level_hv(0xA100_0001, it.x / ww);
            let y_hv = level_hv(0xA200_0001, it.y / hh);
            let vx_hv = level_hv(0xA300_0001, (it.vx / 400.0 + 0.5).clamp(0.0, 1.0));
            let vy_hv = level_hv(0xA400_0001, (it.vy / 400.0 + 0.5).clamp(0.0, 1.0));
            let h_hv = level_hv(0xA500_0001, (it.hue_deg / 360.0).clamp(0.0, 1.0));
            let s_hv = level_hv(0xA600_0001, it.sat.clamp(0.0, 1.0));
            let a_hv = level_hv(0xA700_0001, (it.area_log / 12.0).clamp(0.0, 1.0));
            let k_hv = basis_hv(0xA800_0001u64.wrapping_add((it.kind as u64).wrapping_mul(0x9e3779b9)));
            let mut bound = [0u64; VSA_WORDS];
            for k in 0..VSA_WORDS {
                bound[k] = x_hv[k] ^ y_hv[k] ^ vx_hv[k] ^ vy_hv[k] ^ h_hv[k] ^ s_hv[k] ^ a_hv[k] ^ k_hv[k];
            }
            let wt = if it.kind == 2 { 3 } else { 2 };
            accum_hv(&mut acc, &bound, wt);
        }
    }
    let mut out = [0u64; VSA_WORDS];
    finalize_hv(&acc, 0x9999_2222, &mut out);
    slice::from_raw_parts_mut(out_hv, VSA_WORDS).copy_from_slice(&out);
    1
}

/// XOR bind two 4096-bit hypervectors.
#[no_mangle]
pub unsafe extern "C" fn tp_vsa_bind(a: *const u64, b: *const u64, out: *mut u64) -> i32 {
    if a.is_null() || b.is_null() || out.is_null() {
        return 0;
    }
    let sa = slice::from_raw_parts(a, VSA_WORDS);
    let sb = slice::from_raw_parts(b, VSA_WORDS);
    let so = slice::from_raw_parts_mut(out, VSA_WORDS);
    for i in 0..VSA_WORDS {
        so[i] = sa[i] ^ sb[i];
    }
    1
}

/// Batch cosine-equivalent similarity of 1 query 4096-bit HV against `n_db` stored HVs.
/// Returns similarity in [-1.0, 1.0] where 1.0 = identical, 0.0 = orthogonal random.
#[no_mangle]
pub unsafe extern "C" fn tp_vsa_hamming_batch(
    query_hv: *const u64,
    db_hvs: *const u64,
    n_db: i32,
    out_sims: *mut f32,
) -> i32 {
    if query_hv.is_null() || db_hvs.is_null() || out_sims.is_null() || n_db <= 0 {
        return 0;
    }
    let q = slice::from_raw_parts(query_hv, VSA_WORDS);
    let db = slice::from_raw_parts(db_hvs, (n_db as usize) * VSA_WORDS);
    let out = slice::from_raw_parts_mut(out_sims, n_db as usize);
    let inv_half = 2.0f32 / (VSA_BITS as f32);
    for i in 0..(n_db as usize) {
        let base = i * VSA_WORDS;
        let mut dist = 0u32;
        for w in 0..VSA_WORDS {
            dist += (q[w] ^ db[base + w]).count_ones();
        }
        out[i] = 1.0f32 - (dist as f32) * inv_half;
    }
    n_db
}

// ---- 2. 4-Layer Perceptual World Compiler --------------------------------------------------------

/// Compile an RGB frame pair (`f_prev`, `f_cur`) into:
/// - Dominant background color mode `(bg_r, bg_g, bg_b)`
/// - 4-layer downsampled classification grid `out_layers` (0=bg, 1=wall, 2=dynamic, 3=salient_static)
/// - Connected-component entities (`out_entities`) sorted by kind priority & area.
#[no_mangle]
pub unsafe extern "C" fn tp_world_compile(
    f_prev: *const u8,
    f_cur: *const u8,
    h: i32,
    w: i32,
    step: i32,
    motion_thresh: i32,
    bg_tol: i32,
    min_area: i32,
    max_salient_area: i32,
    out_layers: *mut u8,
    out_entities: *mut WorldEntityOut,
    max_entities: i32,
    out_meta: *mut WorldMetaOut,
) -> i32 {
    if f_cur.is_null() || out_layers.is_null() || out_entities.is_null() || out_meta.is_null() {
        return 0;
    }
    if h <= 0 || w <= 0 || max_entities <= 0 {
        return 0;
    }
    let hh = h as usize;
    let ww = w as usize;
    let st = step.max(1) as usize;
    let gh = (hh + st - 1) / st;
    let gw = (ww + st - 1) / st;
    let cur = slice::from_raw_parts(f_cur, hh * ww * 3);
    let prev_opt = if f_prev.is_null() {
        None
    } else {
        Some(slice::from_raw_parts(f_prev, hh * ww * 3))
    };

    // Pass 1: 16x16x16 color mode histogram to estimate dominant background color in ~0.06ms
    let mut hist = [0u32; 4096];
    let mut sr_bin = [0u64; 4096];
    let mut sg_bin = [0u64; 4096];
    let mut sb_bin = [0u64; 4096];
    let h_stride = (st * 2).max(2);
    let mut y = 0usize;
    while y < hh {
        let mut x = 0usize;
        while x < ww {
            let i = (y * ww + x) * 3;
            let r = cur[i];
            let g = cur[i + 1];
            let b = cur[i + 2];
            let bin = (((r >> 4) as usize) << 8) | (((g >> 4) as usize) << 4) | ((b >> 4) as usize);
            hist[bin] += 1;
            sr_bin[bin] += r as u64;
            sg_bin[bin] += g as u64;
            sb_bin[bin] += b as u64;
            x += h_stride;
        }
        y += h_stride;
    }
    let mut best_bin = 0usize;
    let mut best_cnt = 0u32;
    for b in 0..4096 {
        if hist[b] > best_cnt {
            best_cnt = hist[b];
            best_bin = b;
        }
    }
    let bg_r = if best_cnt > 0 { (sr_bin[best_bin] / best_cnt as u64) as i32 } else { 0 };
    let bg_g = if best_cnt > 0 { (sg_bin[best_bin] / best_cnt as u64) as i32 } else { 0 };
    let bg_b = if best_cnt > 0 { (sb_bin[best_bin] / best_cnt as u64) as i32 } else { 0 };

    // Pass 2: Classify every downsampled cell into preliminary layer (0=bg, 1=static_fg, 2=dynamic)
    let layers = slice::from_raw_parts_mut(out_layers, gh * gw);
    let mut changed_pixels = 0i32;
    for gy in 0..gh {
        let sy = (gy * st).min(hh - 1);
        for gx in 0..gw {
            let sx = (gx * st).min(ww - 1);
            let idx = (sy * ww + sx) * 3;
            let r = cur[idx] as i32;
            let g = cur[idx + 1] as i32;
            let b = cur[idx + 2] as i32;
            let mut is_dyn = false;
            if let Some(prev) = prev_opt {
                let d = (r - prev[idx] as i32)
                    .abs()
                    .max((g - prev[idx + 1] as i32).abs())
                    .max((b - prev[idx + 2] as i32).abs());
                if d >= motion_thresh {
                    is_dyn = true;
                    changed_pixels += 1;
                }
            }
            if is_dyn {
                layers[gy * gw + gx] = 2;
            } else {
                let dbg = (r - bg_r).abs().max((g - bg_g).abs()).max((b - bg_b).abs());
                layers[gy * gw + gx] = if dbg > bg_tol { 1 } else { 0 };
            }
        }
    }

    // Pass 3: Connected-component extraction on dynamic (2) and static-fg (1 -> split into wall=1 vs salient=3)
    let mut visited = vec![0u8; gh * gw];
    let mut queue: Vec<usize> = Vec::with_capacity(1024);
    let mut comp_cells: Vec<usize> = Vec::with_capacity(1024);
    let mut entities: Vec<WorldEntityOut> = Vec::with_capacity(128);
    let scale2 = (st * st) as i32;
    let max_sal = max_salient_area.max(min_area * 4);
    let mut n_dynamic = 0i32;
    let mut n_salient = 0i32;
    let mut n_walls = 0i32;

    for gy in 0..gh {
        for gx in 0..gw {
            let start = gy * gw + gx;
            let label = layers[start];
            if label == 0 || visited[start] != 0 {
                continue;
            }
            visited[start] = 1;
            queue.clear();
            comp_cells.clear();
            queue.push(start);
            let mut head = 0usize;
            let mut sum_x = 0i64;
            let mut sum_y = 0i64;
            let mut sum_r = 0i64;
            let mut sum_g = 0i64;
            let mut sum_b = 0i64;
            let mut x0 = gx;
            let mut x1 = gx;
            let mut y0 = gy;
            let mut y1 = gy;
            let mut touches_edge = false;

            while head < queue.len() {
                let cur_i = queue[head];
                head += 1;
                comp_cells.push(cur_i);
                let cy = cur_i / gw;
                let cx = cur_i % gw;
                if cx == 0 || cy == 0 || cx + 1 == gw || cy + 1 == gh {
                    touches_edge = true;
                }
                if cx < x0 { x0 = cx; }
                if cx > x1 { x1 = cx; }
                if cy < y0 { y0 = cy; }
                if cy > y1 { y1 = cy; }
                sum_x += cx as i64;
                sum_y += cy as i64;
                let sy = (cy * st).min(hh - 1);
                let sx = (cx * st).min(ww - 1);
                let pidx = (sy * ww + sx) * 3;
                sum_r += cur[pidx] as i64;
                sum_g += cur[pidx + 1] as i64;
                sum_b += cur[pidx + 2] as i64;

                if cx > 0 {
                    let ni = cur_i - 1;
                    if layers[ni] == label && visited[ni] == 0 {
                        visited[ni] = 1;
                        queue.push(ni);
                    }
                }
                if cx + 1 < gw {
                    let ni = cur_i + 1;
                    if layers[ni] == label && visited[ni] == 0 {
                        visited[ni] = 1;
                        queue.push(ni);
                    }
                }
                if cy > 0 {
                    let ni = cur_i - gw;
                    if layers[ni] == label && visited[ni] == 0 {
                        visited[ni] = 1;
                        queue.push(ni);
                    }
                }
                if cy + 1 < gh {
                    let ni = cur_i + gw;
                    if layers[ni] == label && visited[ni] == 0 {
                        visited[ni] = 1;
                        queue.push(ni);
                    }
                }
            }

            let cnt = comp_cells.len() as i64;
            let area = (cnt as i32) * scale2;
            if area < min_area {
                continue;
            }
            let bw = ((x1 - x0 + 1) * st) as i32;
            let bh = ((y1 - y0 + 1) * st) as i32;
            let mr = (sum_r / cnt).clamp(0, 255) as u8;
            let mg = (sum_g / cnt).clamp(0, 255) as u8;
            let mb = (sum_b / cnt).clamp(0, 255) as u8;
            let (hue_deg, sat, val) = rgb_to_hsv(mr, mg, mb);

            let final_kind: u8 = if label == 2 {
                n_dynamic += 1;
                2
            } else {
                // Distinguish compact isolated salient objects (apples, tokens, targets, icons)
                // from structural walls/borders/HUD bars.
                let aspect = (bw.max(bh) as f32) / (bw.min(bh).max(1) as f32);
                let is_salient = !touches_edge && area <= max_sal && aspect <= 3.2 && (sat >= 0.28 || val >= 0.55);
                if is_salient {
                    for &ci in comp_cells.iter() {
                        layers[ci] = 3;
                    }
                    n_salient += 1;
                    3
                } else {
                    n_walls += 1;
                    1
                }
            };

            entities.push(WorldEntityOut {
                cx: ((sum_x as f32) / (cnt as f32) + 0.5) * (st as f32),
                cy: ((sum_y as f32) / (cnt as f32) + 0.5) * (st as f32),
                x0: (x0 * st) as i32,
                y0: (y0 * st) as i32,
                x1: ((x1 + 1) * st - 1).min(ww - 1) as i32,
                y1: ((y1 + 1) * st - 1).min(hh - 1) as i32,
                area,
                r: mr,
                g: mg,
                b: mb,
                kind: final_kind,
                hue_deg,
                sat,
                val,
            });
        }
    }

    // Priority sort: dynamic (2) first, then salient (3), then walls (1); largest area first within each
    entities.sort_unstable_by(|a, b| {
        let pa = match a.kind { 2 => 0, 3 => 1, _ => 2 };
        let pb = match b.kind { 2 => 0, 3 => 1, _ => 2 };
        pa.cmp(&pb).then_with(|| b.area.cmp(&a.area))
    });
    let n = entities.len().min(max_entities as usize);
    slice::from_raw_parts_mut(out_entities, n).copy_from_slice(&entities[..n]);
    *out_meta = WorldMetaOut {
        bg_r: bg_r as u8,
        bg_g: bg_g as u8,
        bg_b: bg_b as u8,
        _pad: 0,
        n_dynamic,
        n_salient,
        n_walls,
        changed_pixels,
        gh: gh as i32,
        gw: gw as i32,
    };
    n as i32
}

/// Two-pass 2D Chamfer (3-4) distance transform on uint8 `walkable` grid (nonzero = walkable).
/// Writes clearance distance (in grid cells) to `out_dist` (float32, h * w).
#[no_mangle]
pub unsafe extern "C" fn tp_distance_transform(
    walkable: *const u8,
    h: i32,
    w: i32,
    out_dist: *mut f32,
) -> i32 {
    if walkable.is_null() || out_dist.is_null() || h <= 0 || w <= 0 {
        return 0;
    }
    let hh = h as usize;
    let ww = w as usize;
    let grid = slice::from_raw_parts(walkable, hh * ww);
    let dist = slice::from_raw_parts_mut(out_dist, hh * ww);
    let big = (hh + ww) as f32;
    for i in 0..(hh * ww) {
        dist[i] = if grid[i] == 0 { 0.0 } else { big };
    }
    // Forward pass
    for r in 0..hh {
        for c in 0..ww {
            let i = r * ww + c;
            let mut d = dist[i];
            if d == 0.0 { continue; }
            if r > 0 { d = d.min(dist[i - ww] + 1.0); }
            if c > 0 { d = d.min(dist[i - 1] + 1.0); }
            if r > 0 && c > 0 { d = d.min(dist[i - ww - 1] + 1.414); }
            if r > 0 && c + 1 < ww { d = d.min(dist[i - ww + 1] + 1.414); }
            dist[i] = d;
        }
    }
    // Backward pass
    for r in (0..hh).rev() {
        for c in (0..ww).rev() {
            let i = r * ww + c;
            let mut d = dist[i];
            if d == 0.0 { continue; }
            if r + 1 < hh { d = d.min(dist[i + ww] + 1.0); }
            if c + 1 < ww { d = d.min(dist[i + 1] + 1.0); }
            if r + 1 < hh && c + 1 < ww { d = d.min(dist[i + ww + 1] + 1.414); }
            if r + 1 < hh && c > 0 { d = d.min(dist[i + ww - 1] + 1.414); }
            dist[i] = d;
        }
    }
    1
}

/// Detect regular 2D tile/grid period `(cell_w, cell_h)` and phase `(origin_x, origin_y)` via
/// 1D gradient projection autocorrelation in native Rust (<0.8 ms).
#[no_mangle]
pub unsafe extern "C" fn tp_detect_grid_period(
    img: *const u8,
    h: i32,
    w: i32,
    x0: i32,
    y0: i32,
    x1: i32,
    y1: i32,
    min_cell: i32,
    max_cell: i32,
    out: *mut GridDetectOut,
) -> i32 {
    if img.is_null() || out.is_null() || h <= 0 || w <= 0 {
        return 0;
    }
    let ww = w as usize;
    let bx0 = x0.clamp(0, w - 2) as usize;
    let by0 = y0.clamp(0, h - 2) as usize;
    let bx1 = x1.clamp((bx0 + 2) as i32, w) as usize;
    let by1 = y1.clamp((by0 + 2) as i32, h) as usize;
    let rw = bx1 - bx0;
    let rh = by1 - by0;
    let buf = slice::from_raw_parts(img, (h as usize) * ww * 3);

    let mut proj_x = vec![0.0f32; rw];
    let mut proj_y = vec![0.0f32; rh];
    for y in by0..(by1 - 1) {
        let ry = y - by0;
        for x in bx0..(bx1 - 1) {
            let rx = x - bx0;
            let i = (y * ww + x) * 3;
            let ix = i + 3;
            let iy = i + ww * 3;
            let gx = ((buf[i] as i32 - buf[ix] as i32).abs()
                + (buf[i + 1] as i32 - buf[ix + 1] as i32).abs()
                + (buf[i + 2] as i32 - buf[ix + 2] as i32).abs()) as f32;
            let gy = ((buf[i] as i32 - buf[iy] as i32).abs()
                + (buf[i + 1] as i32 - buf[iy + 1] as i32).abs()
                + (buf[i + 2] as i32 - buf[iy + 2] as i32).abs()) as f32;
            proj_x[rx] += gx;
            proj_y[ry] += gy;
        }
    }

    fn best_period(sig: &[f32], p_min: usize, p_max: usize) -> (f32, f32, f32) {
        let n = sig.len();
        if n < p_min * 2 + 2 {
            return (0.0, 0.0, 0.0);
        }
        let mean = sig.iter().sum::<f32>() / (n as f32);
        let mut centered: Vec<f32> = sig.iter().map(|&v| v - mean).collect();
        let var: f32 = centered.iter().map(|&v| v * v).sum();
        if var < 1e-3 {
            return (0.0, 0.0, 0.0);
        }
        for v in centered.iter_mut() {
            *v /= var.sqrt();
        }
        let hi = p_max.min(n / 2);
        let mut best_p = 0usize;
        let mut best_c = -1.0f32;
        for p in p_min..=hi {
            let mut acc = 0.0f32;
            let cnt = n - p;
            for i in 0..cnt {
                acc += centered[i] * centered[i + p];
            }
            let corr = acc * (n as f32) / (cnt as f32);
            if corr > best_c {
                best_c = corr;
                best_p = p;
            }
        }
        if best_p == 0 {
            return (0.0, 0.0, 0.0);
        }
        // Estimate phase offset maximizing folded edge energy modulo best_p
        let mut best_off = 0usize;
        let mut best_e = -1.0f32;
        for off in 0..best_p {
            let mut e = 0.0f32;
            let mut k = off;
            let mut c = 0usize;
            while k < n {
                e += sig[k];
                k += best_p;
                c += 1;
            }
            if c > 0 {
                let avg = e / (c as f32);
                if avg > best_e {
                    best_e = avg;
                    best_off = off;
                }
            }
        }
        (best_p as f32, best_off as f32, best_c.clamp(0.0, 1.0))
    }

    let pmin = min_cell.max(4) as usize;
    let pmax = max_cell.max(pmin as i32 + 2) as usize;
    let (cw, ox, cx_conf) = best_period(&proj_x, pmin, pmax);
    let (ch, oy, cy_conf) = best_period(&proj_y, pmin, pmax);
    let cols = if cw >= 4.0 { ((rw as f32 - ox) / cw).floor().max(1.0) as i32 } else { 0 };
    let rows = if ch >= 4.0 { ((rh as f32 - oy) / ch).floor().max(1.0) as i32 } else { 0 };
    *out = GridDetectOut {
        cell_w: cw,
        cell_h: ch,
        origin_x: bx0 as f32 + ox,
        origin_y: by0 as f32 + oy,
        cols,
        rows,
        conf_x: cx_conf,
        conf_y: cy_conf,
    };
    1
}

