//! TerpPilot Cortex Native Kernel (`terp_cortex_native.dll`)
//!
//! Zero-dependency, C-ABI SIMD-friendly native kernels operating directly on numpy buffer pointers:
//! - `tp_diff_blobs_u8`: fused 2-frame RGB diff + connected-component blob & mean-RGB extraction (<0.2 ms)
//! - `tp_bfs_grid`: flat zero-overhead 4-connected shortest-path BFS (<0.02 ms)
//! - `tp_raycast_sweep`: batch bouncing raycast across N angles in one call (<0.06 ms for 360 angles)
//! - `tp_grid_stats`: native (rows x cols) cell mean RGB + std (<0.04 ms)

use core::slice;

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct BlobOut {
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
    pub _pad: u8,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct RayHitOut {
    pub hit: i32,      // 0 = none, 1 = obstacle, 2 = top
    pub x: f32,
    pub y: f32,
    pub bounces: i32,
    pub steps: i32,
}

/// Fused 2-frame RGB L-inf diff + 4-connected blob extraction + average RGB from frame 2.
/// Returns number of blobs written (sorted by area descending).
#[no_mangle]
pub unsafe extern "C" fn tp_diff_blobs_u8(
    f1: *const u8,
    f2: *const u8,
    h: i32,
    w: i32,
    thresh: i32,
    min_area: i32,
    step: i32,
    out_blobs: *mut BlobOut,
    max_blobs: i32,
) -> i32 {
    if f1.is_null() || f2.is_null() || out_blobs.is_null() || h <= 0 || w <= 0 || max_blobs <= 0 {
        return 0;
    }
    let st = if step < 1 { 1usize } else { step as usize };
    let hh = h as usize;
    let ww = w as usize;
    let gh = (hh + st - 1) / st;
    let gw = (ww + st - 1) / st;
    let total_px = hh * ww * 3;
    let a = slice::from_raw_parts(f1, total_px);
    let b = slice::from_raw_parts(f2, total_px);
    let th = thresh.max(1);

    let mut mask = vec![0u8; gh * gw];
    for gy in 0..gh {
        let y = gy * st;
        let row_off = y * ww * 3;
        let m_off = gy * gw;
        for gx in 0..gw {
            let p = row_off + (gx * st) * 3;
            let dr = (a[p] as i32 - b[p] as i32).abs();
            let dg = (a[p + 1] as i32 - b[p + 1] as i32).abs();
            let db = (a[p + 2] as i32 - b[p + 2] as i32).abs();
            if dr >= th || dg >= th || db >= th {
                mask[m_off + gx] = 1;
            }
        }
    }

    let scale2 = (st * st) as i32;
    let mut stack: Vec<(usize, usize)> = Vec::with_capacity(256);
    let mut results: Vec<BlobOut> = Vec::with_capacity(64);

    for sy in 0..gh {
        for sx in 0..gw {
            let idx = sy * gw + sx;
            if mask[idx] != 1 {
                continue;
            }
            mask[idx] = 2;
            stack.clear();
            stack.push((sy, sx));
            let mut cnt: i64 = 0;
            let mut sum_x: i64 = 0;
            let mut sum_y: i64 = 0;
            let mut sum_r: i64 = 0;
            let mut sum_g: i64 = 0;
            let mut sum_b: i64 = 0;
            let mut x0 = sx;
            let mut x1 = sx;
            let mut y0 = sy;
            let mut y1 = sy;

            while let Some((cy, cx)) = stack.pop() {
                cnt += 1;
                sum_x += cx as i64;
                sum_y += cy as i64;
                let p = (cy * st * ww + cx * st) * 3;
                sum_r += b[p] as i64;
                sum_g += b[p + 1] as i64;
                sum_b += b[p + 2] as i64;
                if cx < x0 { x0 = cx; }
                if cx > x1 { x1 = cx; }
                if cy < y0 { y0 = cy; }
                if cy > y1 { y1 = cy; }

                if cy > 0 {
                    let ni = (cy - 1) * gw + cx;
                    if mask[ni] == 1 { mask[ni] = 2; stack.push((cy - 1, cx)); }
                }
                if cy + 1 < gh {
                    let ni = (cy + 1) * gw + cx;
                    if mask[ni] == 1 { mask[ni] = 2; stack.push((cy + 1, cx)); }
                }
                if cx > 0 {
                    let ni = cy * gw + (cx - 1);
                    if mask[ni] == 1 { mask[ni] = 2; stack.push((cy, cx - 1)); }
                }
                if cx + 1 < gw {
                    let ni = cy * gw + (cx + 1);
                    if mask[ni] == 1 { mask[ni] = 2; stack.push((cy, cx + 1)); }
                }
            }

            let area = (cnt as i32).saturating_mul(scale2);
            if area >= min_area {
                let fcnt = cnt as f32;
                let stf = st as f32;
                results.push(BlobOut {
                    cx: (sum_x as f32 / fcnt) * stf,
                    cy: (sum_y as f32 / fcnt) * stf,
                    x0: (x0 * st) as i32,
                    y0: (y0 * st) as i32,
                    x1: ((x1 + 1) * st - 1).min(ww - 1) as i32,
                    y1: ((y1 + 1) * st - 1).min(hh - 1) as i32,
                    area,
                    r: (sum_r / cnt).clamp(0, 255) as u8,
                    g: (sum_g / cnt).clamp(0, 255) as u8,
                    b: (sum_b / cnt).clamp(0, 255) as u8,
                    _pad: 0,
                });
            }
        }
    }

    results.sort_unstable_by(|a, b| b.area.cmp(&a.area));
    let n = results.len().min(max_blobs as usize);
    let out = slice::from_raw_parts_mut(out_blobs, n);
    out.copy_from_slice(&results[..n]);
    n as i32
}

/// Fast 4-connected BFS shortest path on uint8 walkable grid (nonzero = walkable).
/// Writes interleaved `(r, c)` pairs into `out_rc` (capacity `max_len * 2`). Returns path length (0 if unreachable).
#[no_mangle]
pub unsafe extern "C" fn tp_bfs_grid(
    walkable: *const u8,
    h: i32,
    w: i32,
    sr: i32,
    sc: i32,
    gr: i32,
    gc: i32,
    allow_goal_blocked: i32,
    out_rc: *mut i32,
    max_len: i32,
) -> i32 {
    if walkable.is_null() || out_rc.is_null() || h <= 0 || w <= 0 || max_len <= 0 {
        return 0;
    }
    if sr < 0 || sr >= h || sc < 0 || sc >= w || gr < 0 || gr >= h || gc < 0 || gc >= w {
        return 0;
    }
    let hh = h as usize;
    let ww = w as usize;
    let n = hh * ww;
    let grid = slice::from_raw_parts(walkable, n);
    let start = (sr as usize) * ww + (sc as usize);
    let goal = (gr as usize) * ww + (gc as usize);
    if start == goal {
        let out = slice::from_raw_parts_mut(out_rc, 2);
        out[0] = sr;
        out[1] = sc;
        return 1;
    }
    let mut parent = vec![-1i32; n];
    let mut q = vec![0usize; n];
    let mut head = 0usize;
    let mut tail = 0usize;
    parent[start] = -2;
    q[tail] = start;
    tail += 1;

    let mut found = false;
    while head < tail {
        let cur = q[head];
        head += 1;
        let r = cur / ww;
        let c = cur % ww;
        let nbrs = [
            (r > 0, cur.wrapping_sub(ww)),
            (r + 1 < hh, cur + ww),
            (c > 0, cur.wrapping_sub(1)),
            (c + 1 < ww, cur + 1),
        ];
        for (ok, nxt) in nbrs {
            if !ok || parent[nxt] != -1 {
                continue;
            }
            if nxt == goal {
                if allow_goal_blocked != 0 || grid[nxt] != 0 {
                    parent[nxt] = cur as i32;
                    found = true;
                    break;
                }
            } else if grid[nxt] != 0 {
                parent[nxt] = cur as i32;
                q[tail] = nxt;
                tail += 1;
            }
        }
        if found {
            break;
        }
    }
    if !found {
        return 0;
    }
    let mut rev: Vec<usize> = Vec::with_capacity(64);
    let mut cur = goal as i32;
    while cur >= 0 {
        rev.push(cur as usize);
        let p = parent[cur as usize];
        if p == -2 {
            break;
        }
        cur = p;
    }
    rev.reverse();
    let plen = rev.len().min(max_len as usize);
    let out = slice::from_raw_parts_mut(out_rc, plen * 2);
    for (i, &cell) in rev[..plen].iter().enumerate() {
        out[i * 2] = (cell / ww) as i32;
        out[i * 2 + 1] = (cell % ww) as i32;
    }
    plen as i32
}

/// Evaluate `n_angles` bouncing 2D raycasts simultaneously in native code (<0.06ms for 360 angles).
#[no_mangle]
pub unsafe extern "C" fn tp_raycast_sweep(
    blocked: *const u8,
    h: i32,
    w: i32,
    x0: f32,
    y0: f32,
    angles_rad: *const f32,
    n_angles: i32,
    step: f32,
    max_steps: i32,
    bounce_lo: f32,
    bounce_hi: f32,
    y_min: f32,
    out_hits: *mut RayHitOut,
) -> i32 {
    if blocked.is_null() || angles_rad.is_null() || out_hits.is_null() || h <= 0 || w <= 0 || n_angles <= 0 {
        return 0;
    }
    let hh = h as usize;
    let ww = w as usize;
    let grid = slice::from_raw_parts(blocked, hh * ww);
    let angles = slice::from_raw_parts(angles_rad, n_angles as usize);
    let out = slice::from_raw_parts_mut(out_hits, n_angles as usize);
    let use_bounce = bounce_hi > bounce_lo;
    let st = if step <= 0.1 { 1.0f32 } else { step };

    for i in 0..(n_angles as usize) {
        let ang = angles[i];
        let mut vx = ang.cos() * st;
        let vy = ang.sin() * st;
        let mut x = x0;
        let mut y = y0;
        let mut bounces = 0i32;
        let mut hit_kind = 0i32;
        let mut final_s = max_steps;

        for s in 1..=max_steps {
            x += vx;
            y += vy;
            if use_bounce {
                if x < bounce_lo {
                    x = bounce_lo + (bounce_lo - x);
                    vx = -vx;
                    bounces += 1;
                } else if x > bounce_hi {
                    x = bounce_hi - (x - bounce_hi);
                    vx = -vx;
                    bounces += 1;
                }
            }
            if y < y_min {
                y = y_min;
                hit_kind = 2;
                final_s = s;
                break;
            }
            let ix = x.round() as i32;
            let iy = y.round() as i32;
            if ix >= 0 && ix < w && iy >= 0 && iy < h {
                if grid[(iy as usize) * ww + (ix as usize)] != 0 {
                    hit_kind = 1;
                    final_s = s;
                    break;
                }
            } else {
                hit_kind = 0;
                final_s = s;
                break;
            }
        }
        out[i] = RayHitOut {
            hit: hit_kind,
            x,
            y,
            bounces,
            steps: final_s,
        };
    }
    n_angles
}

/// Native `(rows, cols)` cell mean-RGB and grayscale std classifier (<0.04 ms).
#[no_mangle]
pub unsafe extern "C" fn tp_grid_stats(
    img: *const u8,
    h: i32,
    w: i32,
    x0: i32,
    y0: i32,
    x1: i32,
    y1: i32,
    rows: i32,
    cols: i32,
    out_means: *mut f32,
    out_stds: *mut f32,
) -> i32 {
    if img.is_null() || out_means.is_null() || out_stds.is_null() || rows <= 0 || cols <= 0 || h <= 0 || w <= 0 {
        return 0;
    }
    let hh = h as usize;
    let ww = w as usize;
    let buf = slice::from_raw_parts(img, hh * ww * 3);
    let bx0 = x0.clamp(0, w - 1) as usize;
    let by0 = y0.clamp(0, h - 1) as usize;
    let bx1 = x1.clamp((bx0 + 1) as i32, w) as usize;
    let by1 = y1.clamp((by0 + 1) as i32, h) as usize;
    let bw = (bx1 - bx0) as f32;
    let bh = (by1 - by0) as f32;
    let rr = rows as usize;
    let cc = cols as usize;
    let means = slice::from_raw_parts_mut(out_means, rr * cc * 3);
    let stds = slice::from_raw_parts_mut(out_stds, rr * cc);

    for r in 0..rr {
        let ry0 = by0 + ((r as f32) * bh / (rr as f32)).round() as usize;
        let ry1 = (by0 + (((r + 1) as f32) * bh / (rr as f32)).round() as usize).max(ry0 + 1).min(by1);
        for c in 0..cc {
            let cx0 = bx0 + ((c as f32) * bw / (cc as f32)).round() as usize;
            let cx1 = (bx0 + (((c + 1) as f32) * bw / (cc as f32)).round() as usize).max(cx0 + 1).min(bx1);
            let mut sr = 0.0f64;
            let mut sg = 0.0f64;
            let mut sb = 0.0f64;
            let mut s2 = 0.0f64;
            let mut cnt = 0usize;
            for y in ry0..ry1 {
                let row_p = y * ww * 3;
                for x in cx0..cx1 {
                    let p = row_p + x * 3;
                    let fr = buf[p] as f64;
                    let fg = buf[p + 1] as f64;
                    let fb = buf[p + 2] as f64;
                    sr += fr;
                    sg += fg;
                    sb += fb;
                    s2 += fr * fr + fg * fg + fb * fb;
                    cnt += 1;
                }
            }
            let n3 = (cnt.max(1) * 3) as f64;
            let nc = cnt.max(1) as f64;
            let mr = sr / nc;
            let mg = sg / nc;
            let mb = sb / nc;
            let mall = (sr + sg + sb) / n3;
            let var = (s2 / n3 - mall * mall).max(0.0);
            let idx = r * cc + c;
            means[idx * 3] = mr as f32;
            means[idx * 3 + 1] = mg as f32;
            means[idx * 3 + 2] = mb as f32;
            stds[idx] = var.sqrt() as f32;
        }
    }
    1
}

// ---- Native Win32 Background Window Capture (zero focus/mouse steal, works on occluded windows) ---

#[cfg(windows)]
mod win_bg_capture {
    use core::ffi::c_void;
    use core::slice;

    type HWND = *mut c_void;
    type HDC = *mut c_void;
    type HBITMAP = *mut c_void;
    type HGDIOBJ = *mut c_void;
    type BOOL = i32;
    type UINT = u32;
    type DWORD = u32;

    #[repr(C)]
    #[derive(Default)]
    struct RECT {
        left: i32,
        top: i32,
        right: i32,
        bottom: i32,
    }

    #[repr(C)]
    #[derive(Default)]
    struct BITMAPINFOHEADER {
        bi_size: DWORD,
        bi_width: i32,
        bi_height: i32,
        bi_planes: u16,
        bi_bit_count: u16,
        bi_compression: DWORD,
        bi_size_image: DWORD,
        bi_x_pels_per_meter: i32,
        bi_y_pels_per_meter: i32,
        bi_clr_used: DWORD,
        bi_clr_important: DWORD,
    }

    #[repr(C)]
    #[derive(Default)]
    struct BITMAPINFO {
        bmi_header: BITMAPINFOHEADER,
        bmi_colors: [u32; 3],
    }

    #[link(name = "user32")]
    extern "system" {
        fn GetWindowRect(hwnd: HWND, lp_rect: *mut RECT) -> BOOL;
        fn IsWindow(hwnd: HWND) -> BOOL;
        fn GetDC(hwnd: HWND) -> HDC;
        fn ReleaseDC(hwnd: HWND, hdc: HDC) -> i32;
        fn PrintWindow(hwnd: HWND, hdc_blt: HDC, n_flags: UINT) -> BOOL;
    }

    #[link(name = "gdi32")]
    extern "system" {
        fn CreateCompatibleDC(hdc: HDC) -> HDC;
        fn DeleteDC(hdc: HDC) -> BOOL;
        fn CreateCompatibleBitmap(hdc: HDC, cx: i32, cy: i32) -> HBITMAP;
        fn SelectObject(hdc: HDC, h: HGDIOBJ) -> HGDIOBJ;
        fn DeleteObject(ho: HGDIOBJ) -> BOOL;
        fn GetDIBits(
            hdc: HDC,
            hbm: HBITMAP,
            start: UINT,
            c_lines: UINT,
            lpv_bits: *mut c_void,
            lpbmi: *mut BITMAPINFO,
            usage: UINT,
        ) -> i32;
    }

    /// Query window pixel dimensions `(w, h)` for any HWND without activating or focusing it.
    #[no_mangle]
    pub unsafe extern "C" fn tp_hwnd_size(hwnd_val: usize, out_w: *mut i32, out_h: *mut i32) -> i32 {
        let hwnd = hwnd_val as HWND;
        if hwnd.is_null() || IsWindow(hwnd) == 0 {
            return 0;
        }
        let mut rc = RECT::default();
        if GetWindowRect(hwnd, &mut rc) == 0 {
            return 0;
        }
        let w = (rc.right - rc.left).max(0);
        let h = (rc.bottom - rc.top).max(0);
        if !out_w.is_null() { *out_w = w; }
        if !out_h.is_null() { *out_h = h; }
        if w > 0 && h > 0 { 1 } else { 0 }
    }

    /// Capture any background/occluded Windows HWND directly into caller's RGB24 buffer (`h * w * 3`)
    /// using `PrintWindow(PW_RENDERFULLCONTENT)` + direct BGRA->RGB swizzle (0 focus/mouse steal!).
    #[no_mangle]
    pub unsafe extern "C" fn tp_capture_hwnd_rgb(
        hwnd_val: usize,
        out_rgb: *mut u8,
        buf_h: i32,
        buf_w: i32,
    ) -> i32 {
        let hwnd = hwnd_val as HWND;
        if hwnd.is_null() || out_rgb.is_null() || buf_w <= 0 || buf_h <= 0 || IsWindow(hwnd) == 0 {
            return 0;
        }
        let screen_dc = GetDC(core::ptr::null_mut());
        if screen_dc.is_null() {
            return 0;
        }
        let mem_dc = CreateCompatibleDC(screen_dc);
        if mem_dc.is_null() {
            ReleaseDC(core::ptr::null_mut(), screen_dc);
            return 0;
        }
        let bmp = CreateCompatibleBitmap(screen_dc, buf_w, buf_h);
        if bmp.is_null() {
            DeleteDC(mem_dc);
            ReleaseDC(core::ptr::null_mut(), screen_dc);
            return 0;
        }
        let old = SelectObject(mem_dc, bmp);
        // PW_RENDERFULLCONTENT = 2 (captures DirectComposition / Electron / Chrome / GPU windows cleanly)
        let mut ok = PrintWindow(hwnd, mem_dc, 2);
        if ok == 0 {
            ok = PrintWindow(hwnd, mem_dc, 0);
        }
        let mut wrote = 0i32;
        if ok != 0 {
            let npix = (buf_w as usize) * (buf_h as usize);
            let mut bgra = vec![0u8; npix * 4];
            let mut bmi = BITMAPINFO::default();
            bmi.bmi_header.bi_size = core::mem::size_of::<BITMAPINFOHEADER>() as DWORD;
            bmi.bmi_header.bi_width = buf_w;
            bmi.bmi_header.bi_height = -buf_h; // top-down DIB
            bmi.bmi_header.bi_planes = 1;
            bmi.bmi_header.bi_bit_count = 32;
            bmi.bmi_header.bi_compression = 0; // BI_RGB
            let lines = GetDIBits(
                mem_dc,
                bmp,
                0,
                buf_h as UINT,
                bgra.as_mut_ptr() as *mut c_void,
                &mut bmi,
                0,
            );
            if lines > 0 {
                let rgb = slice::from_raw_parts_mut(out_rgb, npix * 3);
                for i in 0..npix {
                    let s = i * 4;
                    let d = i * 3;
                    rgb[d] = bgra[s + 2];
                    rgb[d + 1] = bgra[s + 1];
                    rgb[d + 2] = bgra[s];
                }
                wrote = 1;
            }
        }
        SelectObject(mem_dc, old);
        DeleteObject(bmp);
        DeleteDC(mem_dc);
        ReleaseDC(core::ptr::null_mut(), screen_dc);
        wrote
    }
}
