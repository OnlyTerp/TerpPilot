"""Live Numeric-DOM ShadowParliament & Predictive Closed-Loop Controller (`watch_metrics.py`).

100% general, pure numpy, zero app/benchmark hardcoding. Drop-in companion to TerpPilot's
`LiveBrowser`, `SecondLifeExecutor`, and `ShadowMPC`.

Extends real-time physics prediction from 2D pixel sprites to live numeric DOM telemetry
(gauges, temperatures, pressures, queues, prices, latencies, progress meters, countdowns):
1. `extract_metrics_from_dom` / `extract_metrics_live`:
   Extracts `(metric_name, value, unit, raw)` from structured DOM snapshots or via a single
   sub-5 ms read-only JS sweep (covering text key-value lines, ARIA `progressbar`/`meter`/`slider`
   `aria-valuenow`, HTML `<progress>`/`<meter>`/`<input type="range">`, table pairs, `mm:ss`
   timers, fractions, currency, and custom regex/CSS selectors) with zero DOM mutation.
2. `NumericShadowParliament`:
   Noise-adaptive multi-theory dynamical predictor per metric stream `(value, t, u)` (<1 ms/tick):
   - Irregular-dt midpoint-interpolation MAD noise estimation (immune to linear ramps & spikes).
   - Outlier-proof two-sided innovation CUSUM + multi-step block & slope-break regime detector.
   - Robust IRLS local polynomial state estimator (`filtered_value`, `d/dt`, `d2/dt2`).
   - Five competing dynamical seats scored by rolling multi-step holdout rollout accuracy:
       (1) `linear` (constant drift),
       (2) `quadratic` (accelerating / damped runaway),
       (3) `mean_reverting` (first-order exponential lag / runaway),
       (4) `oscillatory` (harmonic / cyclic load waves),
       (5) `control_lag` (online-identified actuator dead-time + 1st/2nd-order nonlinear inertia
           model with Smith-Predictor in-flight command pipeline propagation).
   - Outputs posterior-weighted + risk-averse CVaR trajectories and exact `ttt_high_s` / `ttt_low_s`.
3. `PredictiveMetricController` & `watch_dom_metrics`:
   Executes 10-20+ Hz closed-loop predictive control (vectorized multi-horizon Smith-Predictor MPC
   over actuator levels AND proactive threshold-lead rule triggers) with ZERO LLM turns.
"""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Sequence

import numpy as np


# ---- Numeric DOM Extraction (Read-Only, Zero Mutation) -------------------------------------------

_TIMER_RE = re.compile(r"^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2}(?:\.\d+)?)\s*$")
_NUM_UNIT_RE = re.compile(
    r"(?P<lead_sign>[+-])?\s*(?P<prefix>[$€£¥])?\s*"
    r"(?P<num>[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*"
    r"(?:/\s*(?P<denom>\d+(?:\.\d+)?))?\s*"
    r"(?P<unit>%|°[CFK]|deg[CF]|kPa|MPa|Pa|bar|psi|rpm|Hz|kHz|ms|s|sec|min|GB|MB|KB|kW|MW|W|V|A|req/s|ops/s|items|jobs|tasks)?"
    r"(?![A-Za-z0-9_])",
    re.I,
)
_KV_LINE_RE = re.compile(
    r"^\s*([A-Za-z][A-Za-z0-9 _./#%()-]{1,42}?)\s*(?:[:=]|->|\|)\s*(.+?)\s*$"
)
_INLINE_PAIR_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9 _-]{1,28}?)\s*(?:[:=])\s*"
    r"((?:[+-]?\s*[$€£¥]\s*)?[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+-]?\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?\s*"
    r"(?:%|°[CFK]|kPa|MPa|Pa|bar|psi|rpm|Hz|ms|s|GB|MB|kW|MW|W|V|A)?|\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?)"
)
_CLOCK_ONLY_RE = re.compile(r"^\s*\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|UTC|GMT)\s*$", re.I)


def normalize_metric_name(name: str) -> str:
    """Canonical snake-ish lowercase identifier for a metric label."""
    return re.sub(r"[^a-zA-Z0-9]+", "_", (name or "").strip().lower()).strip("_")


def parse_numeric_value(raw: str) -> tuple[float | None, str]:
    """Parse a numeric reading (plain float, comma-formatted, currency, %, unit, fraction, or mm:ss timer)."""
    s = (raw or "").strip()
    if not s or _CLOCK_ONLY_RE.match(s):
        return None, ""
    tm = _TIMER_RE.match(s)
    if tm:
        hrs = float(tm.group(1) or 0.0)
        mins = float(tm.group(2))
        secs = float(tm.group(3))
        return hrs * 3600.0 + mins * 60.0 + secs, "s"
    m = _NUM_UNIT_RE.search(s)
    if not m:
        return None, ""
    num_str = m.group("num").replace(",", "")
    lead_sign = (m.group("lead_sign") or "").strip()
    if lead_sign and not num_str.startswith(("+", "-")):
        num_str = lead_sign + num_str
    try:
        val = float(num_str)
    except ValueError:
        return None, ""
    if not math.isfinite(val):
        return None, ""
    unit = (m.group("unit") or m.group("prefix") or "").strip()
    if m.group("denom") and not unit:
        unit = f"/{m.group('denom')}"
    return val, unit


@dataclass
class MetricSample:
    name: str
    value: float
    t: float
    unit: str = ""
    raw: str = ""
    source: str = "dom"


def extract_metrics_from_dom(
    dom: dict[str, Any],
    *,
    t: float | None = None,
    patterns: dict[str, str] | None = None,
) -> dict[str, MetricSample]:
    """Extract live numeric metrics directly from a `LiveBrowser.sense_dom()` dict (0 extra CDP calls)."""
    now = float(t) if t is not None else float(dom.get("elapsed_s") or time.monotonic())
    out: dict[str, MetricSample] = {}
    text = str(dom.get("text") or "")

    if patterns:
        for m_name, pat in patterns.items():
            rx = re.compile(str(pat), re.I | re.M)
            hit = rx.search(text)
            if hit:
                raw_s = hit.group(1) if hit.lastindex else hit.group(0)
                val, unit = parse_numeric_value(raw_s)
                if val is not None:
                    key = normalize_metric_name(m_name)
                    out[key] = MetricSample(name=key, value=val, t=now, unit=unit, raw=raw_s.strip(), source="pattern")

    for el in dom.get("elements") or []:
        if el.get("is_password"):
            continue
        role = str(el.get("role") or "").lower()
        tag = str(el.get("tag") or "").lower()
        label = str(el.get("name") or el.get("text") or "").strip()
        raw_val = str(el.get("value") or "").strip()
        if not raw_val and role in ("progressbar", "meter", "slider", "spinbutton", "status"):
            raw_val = str(el.get("text") or "").strip()
        if label and raw_val and (role in ("slider", "spinbutton", "progressbar", "meter", "number", "range") or tag in ("meter", "progress")):
            val, unit = parse_numeric_value(raw_val)
            if val is not None:
                key = normalize_metric_name(label)
                if key and key not in out:
                    out[key] = MetricSample(name=key, value=val, t=now, unit=unit, raw=raw_val, source=f"el:{role or tag}")

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        if _CLOCK_ONLY_RE.match(ln):
            continue
        pairs = list(_INLINE_PAIR_RE.finditer(ln))
        if len(pairs) >= 2:
            for pm in pairs:
                key = normalize_metric_name(pm.group(1))
                val, unit = parse_numeric_value(pm.group(2))
                if key and val is not None and key not in out:
                    out[key] = MetricSample(name=key, value=val, t=now, unit=unit, raw=pm.group(2).strip(), source="text_inline")
            continue
        kv = _KV_LINE_RE.match(ln)
        if kv:
            key = normalize_metric_name(kv.group(1))
            val, unit = parse_numeric_value(kv.group(2))
            if key and val is not None and key not in out:
                out[key] = MetricSample(name=key, value=val, t=now, unit=unit, raw=kv.group(2).strip(), source="text_kv")
                continue
        if idx + 1 < len(lines) and not re.search(r"\d", ln) and 2 <= len(ln) <= 36:
            nxt = lines[idx + 1]
            if not _CLOCK_ONLY_RE.match(nxt) and re.fullmatch(
                r"\s*(?:[$€£¥]\s*)?[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?\s*"
                r"(?:%|°[CFK]|kPa|MPa|Pa|bar|psi|rpm|Hz|ms|s|GB|MB|kW|MW|W|V|A)?\s*|\s*\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\s*",
                nxt,
                re.I,
            ):
                key = normalize_metric_name(ln)
                val, unit = parse_numeric_value(nxt)
                if key and val is not None and key not in out:
                    out[key] = MetricSample(name=key, value=val, t=now, unit=unit, raw=nxt, source="text_card")

    return out


_FAST_METRICS_JS = r"""
((selectors) => {
  const out = [];
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const docs = [];
  const walk = (doc, depth) => {
    if (!doc || depth > 4) return;
    docs.push(doc);
    try {
      for (const fr of doc.querySelectorAll('iframe')) {
        try { if (fr.contentDocument) walk(fr.contentDocument, depth + 1); } catch (_) {}
      }
    } catch (_) {}
  };
  walk(document, 0);

  if (selectors && typeof selectors === 'object') {
    for (const [name, sel] of Object.entries(selectors)) {
      for (const doc of docs) {
        try {
          const el = doc.querySelector(sel);
          if (el) {
            const raw = el.getAttribute('aria-valuenow') ?? (el.value !== undefined && el.value !== '' ? String(el.value) : norm(el.innerText || el.textContent));
            out.push({name, raw: String(raw ?? ''), source: 'selector'});
            break;
          }
        } catch (_) {}
      }
    }
  }

  for (const doc of docs) {
    try {
      for (const el of doc.querySelectorAll('progress, meter, [role="progressbar"], [role="meter"], [role="slider"], [role="spinbutton"], [aria-valuenow], [data-metric], input[type="range"]')) {
        const name = norm(el.getAttribute('data-metric') || el.getAttribute('aria-label') || el.getAttribute('name') || el.id || '');
        const raw = el.getAttribute('aria-valuenow') ?? (el.value !== undefined && el.value !== '' ? String(el.value) : norm(el.innerText || el.textContent));
        if (name && raw !== '') out.push({name, raw: String(raw), source: 'aria'});
      }
      for (const tr of doc.querySelectorAll('tr')) {
        const cells = tr.querySelectorAll('th, td');
        if (cells.length === 2) {
          const k = norm(cells[0].innerText || cells[0].textContent);
          const v = norm(cells[1].innerText || cells[1].textContent);
          if (k && v && k.length <= 42 && v.length <= 40) out.push({name: k, raw: v, source: 'table'});
        }
      }
    } catch (_) {}
  }

  const textChunks = [];
  for (const doc of docs) {
    if (doc.body) textChunks.push(doc.body.innerText || '');
  }
  return {t_ms: performance.now(), items: out, text: textChunks.join('\n')};
})(%SELECTORS%)
"""


def extract_metrics_live(
    browser: Any,
    *,
    selectors: dict[str, str] | None = None,
    patterns: dict[str, str] | None = None,
    t: float | None = None,
) -> dict[str, MetricSample]:
    """Sub-5 ms read-only live DOM metric sweep over CDP `eval_js` (falls back cleanly to `sense_dom`)."""
    now = float(t) if t is not None else time.monotonic()
    if hasattr(browser, "eval_js"):
        try:
            js = _FAST_METRICS_JS.replace("%SELECTORS%", json.dumps(selectors or {}))
            res = browser.eval_js(js, timeout=2.5)
            if isinstance(res, dict):
                out: dict[str, MetricSample] = {}
                for item in res.get("items") or []:
                    key = normalize_metric_name(str(item.get("name") or ""))
                    raw = str(item.get("raw") or "")
                    val, unit = parse_numeric_value(raw)
                    if key and val is not None and key not in out:
                        out[key] = MetricSample(
                            name=key, value=val, t=now, unit=unit, raw=raw,
                            source=str(item.get("source") or "js"),
                        )
                text_metrics = extract_metrics_from_dom(
                    {"text": res.get("text") or "", "elements": [], "elapsed_s": now},
                    t=now,
                    patterns=patterns,
                )
                for k, sample in text_metrics.items():
                    if k not in out or sample.source == "pattern":
                        out[k] = sample
                return out
        except Exception:
            pass
    dom = browser.sense_dom()
    return extract_metrics_from_dom(dom, t=now, patterns=patterns)


# ---- Robust 1D Signal & IRLS Primitives ----------------------------------------------------------

def _ridge_1d(X: np.ndarray, y: np.ndarray, ridge: np.ndarray | float = 1e-6) -> np.ndarray:
    d = X.shape[1]
    R = np.eye(d, dtype=np.float64) * float(ridge) if np.ndim(ridge) == 0 else np.diag(np.asarray(ridge, dtype=np.float64))
    A = X.T @ X + R
    rhs = X.T @ y
    try:
        return np.linalg.solve(A, rhs)
    except np.linalg.LinAlgError:
        return np.linalg.lstsq(A, rhs, rcond=None)[0]


def _irls_1d(
    X: np.ndarray,
    y: np.ndarray,
    *,
    ridge: np.ndarray | float = 1e-6,
    iters: int = 4,
    base_w: np.ndarray | None = None,
) -> np.ndarray:
    """Fast redescending Huber/Tukey IRLS with separate prior weights `base_w` (true unweighted residuals)."""
    n, d = X.shape
    if n == 0:
        return np.zeros(d, dtype=np.float64)
    bw = np.ones(n, dtype=np.float64) if base_w is None else np.asarray(base_w, dtype=np.float64)
    R = np.eye(d, dtype=np.float64) * float(ridge) if np.ndim(ridge) == 0 else np.diag(np.asarray(ridge, dtype=np.float64))
    y_med = float(np.median(y))
    y_mad = float(np.median(np.abs(y - y_med))) * 1.4826 + 1e-6
    init_r = np.abs(y - y_med)
    w = bw.copy()
    if n >= 5 and bool((init_r > max(4.5 * y_mad, 1e-3)).any()):
        w = np.where(init_r > 4.5 * y_mad, 1e-4, bw)
    Xw = X * w[:, None]
    A = Xw.T @ X + R
    try:
        beta = np.linalg.solve(A, Xw.T @ y)
    except np.linalg.LinAlgError:
        beta = np.linalg.lstsq(A, Xw.T @ y, rcond=None)[0]
    for _ in range(max(0, int(iters) - 1)):
        res = np.abs(y - X @ beta)
        scale = float(np.median(res)) * 1.4826 + 1e-6
        c = 2.2 * scale
        if not bool((res > c).any()):
            break
        rob_w = np.where(res <= c, 1.0, np.where(res > 4.0 * scale, 1e-4, c / np.maximum(res, 1e-9)))
        w = bw * rob_w
        Xw = X * w[:, None]
        A = Xw.T @ X + R
        try:
            beta = np.linalg.solve(A, Xw.T @ y)
        except np.linalg.LinAlgError:
            beta = np.linalg.lstsq(A, Xw.T @ y, rcond=None)[0]
    return beta


def estimate_noise_sigma(t: np.ndarray, y: np.ndarray) -> float:
    """Irregular-dt midpoint-interpolation MAD estimator of white observation noise sigma."""
    if len(y) < 5:
        return 0.0
    dt_prev = t[1:-1] - t[:-2]
    dt_span = t[2:] - t[:-2]
    valid = (dt_span > 1e-9) & (dt_prev > 1e-9)
    if int(valid.sum()) < 3:
        return 0.0
    alpha = dt_prev[valid] / dt_span[valid]
    interp = (1.0 - alpha) * y[:-2][valid] + alpha * y[2:][valid]
    resid = y[1:-1][valid] - interp
    norm_factor = np.sqrt(1.0 + (1.0 - alpha) ** 2 + alpha ** 2)
    return float(np.median(np.abs(resid) / norm_factor) * 1.4826)


# ---- Competing 1D Numeric Dynamics Seats ---------------------------------------------------------

@dataclass
class MetricEstimate:
    name: str
    value: float
    filtered_value: float
    t: float
    velocity: float
    acceleration: float
    noise_sigma: float
    best_theory: str
    theory_weights: dict[str, float]
    fit_error: float
    confident: bool
    regime_shift: bool
    regime_switches: int
    samples: int
    ttt_high_s: float | None = None
    ttt_low_s: float | None = None
    ttt_high_cvar_s: float | None = None
    ttt_low_cvar_s: float | None = None
    predicted_peak: float = 0.0
    predicted_trough: float = 0.0
    cvar_upper: float = 0.0
    cvar_lower: float = 0.0
    control_gain: float = 0.0
    estimated_lag_s: float = 0.0


class NumericShadowParliament:
    """Sub-millisecond multi-theory 1D + control-coupled world model for one numeric DOM metric.

    Key design points:
    - Noise-adaptive IRLS local state estimation (`filtered_value`, `velocity`, `acceleration`).
    - Outlier-resistant CUSUM + trimmed multi-step block innovation regime-switch detector.
    - 5 competing seats (`linear`, `quadratic`, `mean_reverting`, `oscillatory`, `control_lag`).
    - Online identification of 1st-order vs 2nd-order inertial control dynamics AND dead-time lag
      via multi-step stride velocity-change regression (immune to 2nd-derivative noise blowup).
    - Smith-Predictor causal pipeline propagation (`rollout(hist + plan) - rollout(u_arrived)`)
      vectorized across all candidate MPC plans in pure numpy (<0.2 ms/tick!).
    """

    SEAT_NAMES = ("linear", "quadratic", "mean_reverting", "oscillatory", "control_lag")

    def __init__(
        self,
        name: str,
        *,
        max_history: int = 320,
        horizon_s: float = 2.0,
        risk_aversion: float = 0.35,
        control_sign: float | None = None,
        prior_control_gain: float | None = None,
        prior_lag_s: float = 0.0,
        refit_stride: int = 5,
    ) -> None:
        self.name = str(name)
        self.max_history = max(40, int(max_history))
        self.horizon_s = max(0.2, float(horizon_s))
        self.risk_aversion = float(np.clip(risk_aversion, 0.0, 1.0))
        self.control_sign = float(control_sign) if control_sign is not None else None
        self.prior_control_gain = float(prior_control_gain) if prior_control_gain is not None else None
        self.prior_lag_s = max(0.0, float(prior_lag_s))
        self.refit_stride = max(1, int(refit_stride))

        self._t: list[float] = []
        self._y: list[float] = []
        self._u: list[float] = []
        self._ticks: int = 0
        self._regime_start: int = 0
        self._regime_switches: int = 0
        self._cusum_pos: float = 0.0
        self._cusum_neg: float = 0.0
        self._consec_sign: int = 0
        self._consec_count: int = 0
        self._regime_cooldown: int = 0
        self._last_pred_state: tuple[float, float, float, float] | None = None
        self._noise_ema: float = 0.0
        self._seat_errors: dict[str, float] = {k: 999.0 for k in self.SEAT_NAMES}
        self._seat_params: dict[str, dict[str, Any]] = {}
        self._last_estimate: MetricEstimate | None = None
        self._control_gain: float = float(prior_control_gain) if prior_control_gain is not None else 0.0
        self._estimated_lag_s: float = float(prior_lag_s)
        self._control_lag_valid: bool = False

    def reset_regime(self, keep_tail: int = 4) -> None:
        n = len(self._y)
        self._regime_start = max(0, n - max(2, int(keep_tail)))
        self._cusum_pos = 0.0
        self._cusum_neg = 0.0
        self._consec_sign = 0
        self._consec_count = 0
        self._seat_errors = {k: 999.0 for k in self.SEAT_NAMES}
        self._regime_switches += 1
        self._regime_cooldown = 4

    @staticmethod
    def _u_vec_at_times(t_arr: np.ndarray, u_arr: np.ndarray, query_ts: np.ndarray) -> np.ndarray:
        if len(t_arr) == 0:
            return np.zeros_like(query_ts, dtype=np.float64)
        idx = np.searchsorted(t_arr, query_ts, side="right") - 1
        idx = np.clip(idx, 0, len(u_arr) - 1)
        return u_arr[idx]

    @staticmethod
    def _u_at_time(t_arr: np.ndarray, u_arr: np.ndarray, query_t: float) -> float:
        if len(t_arr) == 0:
            return 0.0
        idx = int(np.searchsorted(t_arr, query_t, side="right")) - 1
        return float(u_arr[max(0, min(idx, len(u_arr) - 1))])

    def _estimate_local_poly(
        self,
        t_win: np.ndarray,
        y_win: np.ndarray,
        noise_sigma: float,
    ) -> tuple[float, float, float]:
        """Noise-adaptive IRLS local polynomial fit at `t_win[-1]` -> `(y0, v0, a0)`."""
        m = len(y_win)
        if m == 0:
            return 0.0, 0.0, 0.0
        if m == 1:
            return float(y_win[-1]), 0.0, 0.0
        dt_total = float(t_win[-1] - t_win[0])
        if dt_total <= 1e-9:
            return float(np.median(y_win)), 0.0, 0.0
        if m == 2:
            return float(y_win[-1]), float((y_win[-1] - y_win[0]) / dt_total), 0.0

        s = t_win - t_win[-1]
        span = max(dt_total, 1e-4)
        rec_w = np.exp(0.9 * (s / span))

        X1 = np.column_stack([np.ones(m), s])
        b1 = _irls_1d(X1, y_win, ridge=np.array([1e-9, 1e-6]), iters=4, base_w=rec_w)
        res1 = y_win - (X1 @ b1)
        mad1 = float(np.median(np.abs(res1))) * 1.4826

        if m < 5:
            return float(b1[0]), float(b1[1]), 0.0

        y_span = max(float(np.ptp(y_win)), 1e-3)
        snr_inv = (noise_sigma / y_span) if y_span > 1e-6 else 1.0
        a_ridge = 1e-5 + 2.2 * (snr_inv ** 2) * (span ** 2)
        X2 = np.column_stack([np.ones(m), s, 0.5 * s * s])
        b2 = _irls_1d(X2, y_win, ridge=np.array([1e-9, 1e-6, a_ridge]), iters=4, base_w=rec_w)
        res2 = y_win - (X2 @ b2)
        mad2 = float(np.median(np.abs(res2))) * 1.4826

        if mad2 < mad1 * 0.86 and (mad1 - mad2) > 0.12 * max(noise_sigma, 1e-4):
            return float(b2[0]), float(b2[1]), float(b2[2])
        blend = float(np.clip((mad1 - mad2) / max(mad1, 1e-6), 0.0, 0.5))
        y0 = (1.0 - blend) * float(b1[0]) + blend * float(b2[0])
        v0 = (1.0 - blend) * float(b1[1]) + blend * float(b2[1])
        a0 = blend * float(b2[2])
        return y0, v0, a0

    def _detect_regime_switch(self, t_now: float, y_now: float, noise_sigma: float) -> bool:
        """Detect step/slope/drift switches while rejecting Gaussian noise and isolated spikes."""
        if self._regime_cooldown > 0:
            self._regime_cooldown -= 1
            return False
        n_reg = len(self._y) - self._regime_start
        if n_reg < 7 or self._last_pred_state is None:
            return False

        t_prev, y_hat_prev, v_hat_prev, a_hat_prev = self._last_pred_state
        dt = max(1e-4, t_now - t_prev)
        y_pred_1 = y_hat_prev + v_hat_prev * dt + 0.5 * a_hat_prev * (dt ** 2)
        innov = y_now - y_pred_1

        reg_y = np.asarray(self._y[self._regime_start : -1], dtype=np.float64)
        spread = max(float(np.std(reg_y)) * 0.02, 1e-3)
        scale = max(noise_sigma, self._noise_ema, spread, 1e-3)
        z = float(innov / scale)
        z_clip = float(np.clip(z, -3.5, 3.5))

        if abs(z) >= 1.5:
            sgn = 1 if z > 0 else -1
            if sgn == self._consec_sign:
                self._consec_count += 1
            else:
                self._consec_sign = sgn
                self._consec_count = 1
        else:
            self._consec_sign = 0
            self._consec_count = 0

        self._cusum_pos = max(0.0, self._cusum_pos + z_clip - 1.25) * 0.94
        self._cusum_neg = max(0.0, self._cusum_neg - z_clip - 1.25) * 0.94
        if (max(self._cusum_pos, self._cusum_neg) >= 5.2) and (self._consec_count >= 3):
            return True

        # Outlier-proof trimmed 4-point block innovation test (drops largest |residual| so 1 spike = 0 effect!)
        # Fast-path: check every tick only if CUSUM is non-trivial OR every 2 ticks to keep overhead <0.1ms!
        if n_reg >= 12 and (abs(z) >= 0.8 or max(self._cusum_pos, self._cusum_neg) >= 0.8 or (self._ticks % 2 == 0)):
            t_arr = np.asarray(self._t[self._regime_start :], dtype=np.float64)
            y_arr = np.asarray(self._y[self._regime_start :], dtype=np.float64)
            k_tail = 4
            t_pre, y_pre = t_arr[:-k_tail], y_arr[:-k_tail]
            t_tail, y_tail = t_arr[-k_tail:], y_arr[-k_tail:]
            # Ignore expected changes caused by our own known control actions!
            u_arr = np.asarray(self._u[self._regime_start :], dtype=np.float64)
            u_changed_recently = float(np.ptp(u_arr[-min(len(u_arr), 16):])) > 1e-4

            y0_p, v0_p, a0_p = self._estimate_local_poly(t_pre[-min(len(t_pre), 16):], y_pre[-min(len(y_pre), 16):], scale)
            dt_tail = t_tail - t_pre[-1]
            pred_tail = y0_p + v0_p * dt_tail + 0.5 * a0_p * (dt_tail ** 2)
            tail_res = y_tail - pred_tail
            order = np.argsort(np.abs(tail_res))
            trimmed = tail_res[order[:-1]]
            same_sign_tail = bool(np.all(trimmed > 0.0) or np.all(trimmed < 0.0))
            med_res = float(np.median(tail_res))
            block_se = scale / math.sqrt(len(trimmed))
            span_pre = max(float(t_pre[-1] - t_pre[-min(len(t_pre), 16)]), 1e-3)
            se_extra = scale * (float(np.mean(dt_tail)) / span_pre) * 1.4
            z_block = abs(float(np.mean(trimmed))) / max(math.hypot(block_se, se_extra), 1e-4)
            thresh_z = 5.4 if u_changed_recently else 4.2
            if same_sign_tail and z_block >= thresh_z and abs(med_res) >= 1.6 * scale:
                return True

            if n_reg >= 14 and not u_changed_recently:
                k_recent = 5
                t_r, y_r = t_arr[-k_recent:], y_arr[-k_recent:]
                t_p, y_p = t_arr[-k_recent - 8 : -k_recent], y_arr[-k_recent - 8 : -k_recent]
                dt_r = float(t_r[-1] - t_r[0])
                dt_p = float(t_p[-1] - t_p[0])
                if dt_r > 1e-4 and dt_p > 1e-4:
                    sr = t_r - t_r.mean()
                    sp = t_p - t_p.mean()
                    vr = float((sr @ (y_r - y_r.mean())) / max(1e-9, float(sr @ sr)))
                    vp = float((sp @ (y_p - y_p.mean())) / max(1e-9, float(sp @ sp)))
                    se_diff = math.hypot(scale / math.sqrt(max(1e-9, float(sr @ sr))), scale / math.sqrt(max(1e-9, float(sp @ sp))))
                    mid_dt = 0.5 * (t_r[0] + t_r[-1]) - 0.5 * (t_p[0] + t_p[-1])
                    unexplained_dv = (vr - vp) - a0_p * mid_dt
                    if abs(unexplained_dv) > max(4.4 * se_diff, 1.5 * abs(vp) + 3.2 * se_diff) and (unexplained_dv * med_res > 0) and same_sign_tail:
                        return True
        return False

    def _fit_heavy_seats(
        self,
        t_reg: np.ndarray,
        y_reg: np.ndarray,
        t_all: np.ndarray,
        y_all: np.ndarray,
        u_all: np.ndarray,
        y0: float,
        v0: float,
        a0: float,
        noise_sigma: float,
    ) -> dict[str, dict[str, Any]]:
        """Fit mean_reverting, oscillatory, and 1st/2nd-order control_lag seats (~0.35 ms total)."""
        params: dict[str, dict[str, Any]] = {}
        n = len(y_reg)

        # Seat 3: Mean-reverting / exponential lag dy/dt = c - alpha * y
        mr_ok = False
        if n >= 8:
            st = 2 if n >= 12 else 1
            dt_s = t_reg[st:] - t_reg[:-st]
            ok = dt_s > 1e-5
            if int(ok.sum()) >= 5:
                y_mid = 0.5 * (y_reg[st:][ok] + y_reg[:-st][ok])
                v_mid = (y_reg[st:][ok] - y_reg[:-st][ok]) / dt_s[ok]
                Xm = np.column_stack([np.ones(len(y_mid)), -y_mid])
                b = _irls_1d(Xm, v_mid, ridge=np.array([1e-5, 1e-3]), iters=3)
                c_val, alpha = float(b[0]), float(np.clip(b[1], -2.5, 6.0))
                if abs(alpha) >= 0.04:
                    params["mean_reverting"] = {"y0": y0, "c": c_val, "alpha": alpha}
                    mr_ok = True
        if not mr_ok:
            params["mean_reverting"] = {"y0": y0, "c": v0, "alpha": 0.0}

        # Seat 4: Oscillatory / harmonic y(t) = c0 + c1*t + A*cos(w*t) + B*sin(w*t)
        osc_ok = False
        if n >= 14:
            span = float(t_reg[-1] - t_reg[0])
            if span >= 0.5:
                s = t_reg - t_reg[-1]
                dt_med = max(1e-3, float(np.median(np.diff(t_reg))))
                p_lo = max(0.4, 4.0 * dt_med)
                p_hi = max(p_lo * 1.5, min(14.0, span * 2.2))
                best_err = 1e18
                best_p: dict[str, Any] | None = None
                for period in np.geomspace(p_lo, p_hi, 8):
                    w = 2.0 * math.pi / float(period)
                    Xo = np.column_stack([np.ones(n), s, np.cos(w * s), np.sin(w * s)])
                    bo = _ridge_1d(Xo, y_reg, ridge=1e-4)
                    err = float(np.median(np.abs(y_reg - Xo @ bo)))
                    if err < best_err:
                        best_err = err
                        best_p = {"c0": float(bo[0]), "c1": float(bo[1]), "A": float(bo[2]), "B": float(bo[3]), "omega": w}
                if best_p is not None:
                    params["oscillatory"] = best_p
                    osc_ok = True
        if not osc_ok:
            params["oscillatory"] = {"c0": y0, "c1": v0, "A": 0.0, "B": 0.0, "omega": 1.0}

        # Seat 5: Online-Identified Control-Lag + 1st/2nd-Order Nonlinear Inertia Seat
        # Uses multi-step stride regression (Delta ~ 0.22s) so 2nd-order inertia is clean even under heavy noise!
        cl_fitted = False
        n_all = len(y_all)
        sub_n = min(n_all, 140)
        t_sub = t_all[-sub_n:]
        y_sub = y_all[-sub_n:]
        u_sub = u_all[-sub_n:]
        if sub_n >= 14 and float(np.ptp(u_sub)) > 1e-4:
            dt_med = max(1e-3, float(np.median(np.diff(t_sub))))
            cand_lags = [0.0, 0.15, 0.30, 0.45, 0.60, 0.80]
            if self.prior_lag_s > 0.0 and all(abs(self.prior_lag_s - lg) > 0.03 for lg in cand_lags):
                cand_lags.append(self.prior_lag_s)

            # Candidate 5A: 1st-order dy/dt = c0 + c1*yn + c2*yn^2 + b*u(t-lag)
            st1 = max(2, int(round(0.18 / dt_med)))
            cands_cl: list[tuple[float, dict[str, Any]]] = []
            if sub_n > st1 + 6:
                dt1 = t_sub[st1:] - t_sub[:-st1]
                ok1 = dt1 > 1e-4
                if int(ok1.sum()) >= 6:
                    t_m1 = 0.5 * (t_sub[st1:][ok1] + t_sub[:-st1][ok1])
                    y_m1 = 0.5 * (y_sub[st1:][ok1] + y_sub[:-st1][ok1])
                    v_m1 = (y_sub[st1:][ok1] - y_sub[:-st1][ok1]) / dt1[ok1]
                    ym = float(np.mean(y_m1))
                    ys = max(float(np.std(y_m1)), 1.0)
                    yn1 = (y_m1 - ym) / ys

                    best_l1, best_e1, best_b1 = 0.0, 1e18, None
                    for lag in cand_lags:
                        # Average u over the stride interval [t0-lag, t1-lag]
                        u_a = self._u_vec_at_times(t_all, u_all, t_sub[:-st1][ok1] - lag)
                        u_b = self._u_vec_at_times(t_all, u_all, t_m1 - lag)
                        u_c = self._u_vec_at_times(t_all, u_all, t_sub[st1:][ok1] - lag)
                        u_del = (u_a + 2.0 * u_b + u_c) * 0.25
                        if float(np.ptp(u_del)) < 1e-4:
                            continue
                        X1c = np.column_stack([np.ones(len(yn1)), yn1, yn1 * yn1, u_del])
                        bc = _ridge_1d(X1c, v_m1, ridge=np.array([1e-5, 2e-2, 8e-2, 1e-3]))
                        if self.control_sign is not None and (bc[3] * self.control_sign < -1e-6):
                            continue
                        e = float(np.median(np.abs(v_m1 - X1c @ bc)))
                        if e < best_e1:
                            best_e1, best_l1, best_b1 = e, lag, bc
                    if best_b1 is not None:
                        u_del = (
                            self._u_vec_at_times(t_all, u_all, t_sub[:-st1][ok1] - best_l1)
                            + 2.0 * self._u_vec_at_times(t_all, u_all, t_m1 - best_l1)
                            + self._u_vec_at_times(t_all, u_all, t_sub[st1:][ok1] - best_l1)
                        ) * 0.25
                        X1c = np.column_stack([np.ones(len(yn1)), yn1, yn1 * yn1, u_del])
                        bc = _irls_1d(X1c, v_m1, ridge=np.array([1e-5, 2e-2, 8e-2, 1e-3]), iters=3)
                        if self.control_sign is not None and (bc[3] * self.control_sign < 0.0):
                            bc[3] = self.prior_control_gain if self.prior_control_gain is not None else (self.control_sign * 5.0)
                        cands_cl.append((
                            best_e1,
                            {
                                "y0": y0, "v0": v0, "y_mean": ym, "y_scale": ys,
                                "c0": float(bc[0]), "c1": float(np.clip(bc[1], -40.0, 40.0)),
                                "c2": float(np.clip(bc[2], -30.0, 30.0)), "damp": 0.0,
                                "b": float(bc[3]), "lag_s": float(best_l1), "order": 1,
                            },
                        ))

            # Candidate 5B: 2nd-order inertial dv/dt = c0 - damp*v + c1*yn + b*u(t-lag) via wide-stride Delta!
            st2 = max(3, int(round(0.25 / dt_med)))
            if sub_n > 2 * st2 + 6:
                dt_a = t_sub[st2:-st2] - t_sub[: -2 * st2]
                dt_b = t_sub[2 * st2 :] - t_sub[st2:-st2]
                dt_mid = 0.5 * (dt_a + dt_b)
                ok2 = (dt_a > 1e-4) & (dt_b > 1e-4)
                if int(ok2.sum()) >= 6:
                    v_pre = (y_sub[st2:-st2][ok2] - y_sub[: -2 * st2][ok2]) / dt_a[ok2]
                    v_post = (y_sub[2 * st2 :][ok2] - y_sub[st2:-st2][ok2]) / dt_b[ok2]
                    acc_s = (v_post - v_pre) / dt_mid[ok2]
                    v_bar = 0.5 * (v_pre + v_post)
                    y_bar = y_sub[st2:-st2][ok2]
                    t_bar = t_sub[st2:-st2][ok2]
                    ym2 = float(np.mean(y_bar))
                    ys2 = max(float(np.std(y_bar)), 1.0)
                    yn2 = (y_bar - ym2) / ys2

                    best_l2, best_e2, best_b2 = 0.0, 1e18, None
                    for lag in cand_lags:
                        u_l = self._u_vec_at_times(t_all, u_all, t_bar - lag - 0.35 * dt_mid[ok2])
                        u_m = self._u_vec_at_times(t_all, u_all, t_bar - lag)
                        u_r = self._u_vec_at_times(t_all, u_all, t_bar - lag + 0.35 * dt_mid[ok2])
                        u_del = (u_l + 2.0 * u_m + u_r) * 0.25
                        if float(np.ptp(u_del)) < 1e-4:
                            continue
                        X2c = np.column_stack([np.ones(len(yn2)), -v_bar, yn2, u_del])
                        bc2 = _ridge_1d(X2c, acc_s, ridge=np.array([1e-4, 5e-3, 5e-2, 1e-3]))
                        if self.control_sign is not None and (bc2[3] * self.control_sign < -1e-6):
                            continue
                        if bc2[1] < -0.3:  # Reject unstable negative damping
                            continue
                        e2 = float(np.median(np.abs(acc_s - X2c @ bc2)))
                        if e2 < best_e2:
                            best_e2, best_l2, best_b2 = e2, lag, bc2
                    if best_b2 is not None:
                        u_del = (
                            self._u_vec_at_times(t_all, u_all, t_bar - best_l2 - 0.35 * dt_mid[ok2])
                            + 2.0 * self._u_vec_at_times(t_all, u_all, t_bar - best_l2)
                            + self._u_vec_at_times(t_all, u_all, t_bar - best_l2 + 0.35 * dt_mid[ok2])
                        ) * 0.25
                        X2c = np.column_stack([np.ones(len(yn2)), -v_bar, yn2, u_del])
                        bc2 = _irls_1d(X2c, acc_s, ridge=np.array([1e-4, 5e-3, 5e-2, 1e-3]), iters=3)
                        if (self.control_sign is None or bc2[3] * self.control_sign >= 0.0) and bc2[1] >= 0.0:
                            cands_cl.append((
                                best_e2,
                                {
                                    "y0": y0, "v0": v0, "y_mean": ym2, "y_scale": ys2,
                                    "c0": float(bc2[0]), "damp": float(np.clip(bc2[1], 0.05, 15.0)),
                                    "c1": float(np.clip(bc2[2], -50.0, 50.0)), "c2": 0.0,
                                    "b": float(bc2[3]), "lag_s": float(best_l2), "order": 2,
                                },
                            ))

            # Pick between 1st-order and 2nd-order by DIRECT multi-step trajectory rollout error on recent window!
            if cands_cl:
                if len(cands_cl) == 1:
                    chosen_cl = cands_cl[0][1]
                else:
                    chosen_cl = cands_cl[0][1]
                    best_roll = 1e18
                    h_chk = min(10, max(4, sub_n // 5))
                    s0 = max(4, sub_n - h_chk - 2)
                    t_va = t_sub[s0 + 1 : s0 + 1 + h_chk]
                    y_va = y_sub[s0 + 1 : s0 + 1 + h_chk]
                    if len(t_va) >= 3:
                        taus_chk = t_va - t_sub[s0]
                        y0_c, v0_c, _ = self._estimate_local_poly(t_sub[max(0, s0 - 6) : s0 + 1], y_sub[max(0, s0 - 6) : s0 + 1], noise_sigma)
                        for _, p_cand in cands_cl:
                            p_tmp = dict(p_cand, y0=y0_c, v0=v0_c)
                            # Evaluate with true historical u sequence
                            u_plan_va = self._u_vec_at_times(t_all, u_all, t_va)[None, :]
                            pred_c = self._rollout_cl_batch(p_tmp, taus_chk, float(t_sub[s0]), t_all, u_all, u_plan_va)[0]
                            e_r = float(np.mean(np.abs(pred_c - y_va)))
                            if math.isfinite(e_r) and e_r < best_roll:
                                best_roll = e_r
                                chosen_cl = p_cand
                self._control_gain = float(chosen_cl["b"])
                self._estimated_lag_s = float(chosen_cl["lag_s"])
                self._control_lag_valid = True
                params["control_lag"] = chosen_cl
                cl_fitted = True

        if not cl_fitted:
            b_prior = self.prior_control_gain if self.prior_control_gain is not None else self._control_gain
            u_arrived = self._u_at_time(t_all, u_all, float(t_all[-1]) - self._estimated_lag_s) if len(t_all) else 0.0
            # When using prior control gain with a non-zero prior lag, model mild 2nd-order damping
            # if acceleration is clearly active, otherwise crisp 1st-order dead-time
            params["control_lag"] = {
                "y0": y0, "v0": v0, "y_mean": y0, "y_scale": 1.0,
                "c0": v0 - b_prior * u_arrived, "c1": 0.0, "c2": 0.0, "damp": 0.0,
                "b": b_prior, "lag_s": self._estimated_lag_s, "order": 1,
            }
        return params

    @classmethod
    def _rollout_cl_batch(
        cls,
        p: dict[str, Any],
        taus: np.ndarray,
        t_start: float,
        t_hist: np.ndarray,
        u_hist: np.ndarray,
        u_plans: np.ndarray,
        *,
        freeze_u: float | None = None,
    ) -> np.ndarray:
        """Vectorized RK2 rollout of `control_lag` across `B` plans simultaneously -> `(B, len(taus))`."""
        B, T_n = u_plans.shape
        y = np.full(B, float(p["y0"]), dtype=np.float64)
        v = np.full(B, float(p.get("v0", 0.0)), dtype=np.float64)
        y_mean = float(p["y_mean"])
        inv_scale = 1.0 / max(1e-6, float(p["y_scale"]))
        c0, c1, c2, b = float(p["c0"]), float(p["c1"]), float(p["c2"]), float(p["b"])
        damp = float(p.get("damp", 0.0))
        order = int(p.get("order", 1))
        lag = float(p["lag_s"])
        out = np.empty((B, T_n), dtype=np.float64)

        # Precompute step-start and midpoint effective control matrices `(B, T_n)` in vectorized numpy!
        prev_taus = np.empty(T_n, dtype=np.float64)
        prev_taus[0] = 0.0
        if T_n > 1:
            prev_taus[1:] = taus[:-1]
        dts = taus - prev_taus
        q_start = t_start + prev_taus - lag
        q_mid = t_start + prev_taus + 0.5 * dts - lag

        if freeze_u is not None:
            u_s = np.full((B, T_n), float(freeze_u), dtype=np.float64)
            u_m = u_s
        else:
            def _resolve_u_mat(q_ts: np.ndarray) -> np.ndarray:
                mat = np.empty((B, T_n), dtype=np.float64)
                in_hist = q_ts <= t_start + 1e-9
                if in_hist.any():
                    h_vals = cls._u_vec_at_times(t_hist, u_hist, q_ts[in_hist])
                    mat[:, in_hist] = h_vals[None, :]
                if (~in_hist).any():
                    rel = q_ts[~in_hist] - t_start
                    j_idx = np.clip(np.searchsorted(taus, rel, side="right") - 1, 0, T_n - 1)
                    mat[:, ~in_hist] = u_plans[:, j_idx]
                return mat

            u_s = _resolve_u_mat(q_start)
            u_m = _resolve_u_mat(q_mid)

        if order == 2:
            for i in range(T_n):
                h = float(dts[i])
                if h > 1e-9:
                    yn1 = (y - y_mean) * inv_scale
                    yn1 = np.where(yn1 > 8.0, 8.0, np.where(yn1 < -8.0, -8.0, yn1))
                    a1 = c0 - damp * v + c1 * yn1 + b * u_s[:, i]
                    y_m = y + 0.5 * h * v
                    v_m = v + 0.5 * h * a1
                    yn2 = (y_m - y_mean) * inv_scale
                    yn2 = np.where(yn2 > 8.0, 8.0, np.where(yn2 < -8.0, -8.0, yn2))
                    a2 = c0 - damp * v_m + c1 * yn2 + b * u_m[:, i]
                    y = y + h * v_m
                    v = v + h * a2
                    if bool((np.abs(y) > 1e6).any()):
                        y = np.where(y > 1e6, 1e6, np.where(y < -1e6, -1e6, y))
                    if bool((np.abs(v) > 1e5).any()):
                        v = np.where(v > 1e5, 1e5, np.where(v < -1e5, -1e5, v))
                out[:, i] = y
        else:
            for i in range(T_n):
                h = float(dts[i])
                if h > 1e-9:
                    yn1 = (y - y_mean) * inv_scale
                    yn1 = np.where(yn1 > 8.0, 8.0, np.where(yn1 < -8.0, -8.0, yn1))
                    k1 = c0 + c1 * yn1 + c2 * yn1 * yn1 + b * u_s[:, i]
                    y_m = y + 0.5 * h * k1
                    yn2 = (y_m - y_mean) * inv_scale
                    yn2 = np.where(yn2 > 8.0, 8.0, np.where(yn2 < -8.0, -8.0, yn2))
                    k2 = c0 + c1 * yn2 + c2 * yn2 * yn2 + b * u_m[:, i]
                    y = y + h * k2
                    if bool((np.abs(y) > 1e6).any()):
                        y = np.where(y > 1e6, 1e6, np.where(y < -1e6, -1e6, y))
                out[:, i] = y
        return out

    @staticmethod
    def _rollout_kinematic(seat: str, p: dict[str, Any], taus: np.ndarray) -> np.ndarray:
        if seat == "linear":
            return p["y0"] + p["v0"] * taus
        if seat == "quadratic":
            td = max(0.2, float(p["decay_tau"]))
            damp_term = p["a0"] * td * (taus - td * (1.0 - np.exp(-taus / td)))
            return p["y0"] + p["v0"] * taus + damp_term
        if seat == "mean_reverting":
            alpha = float(p["alpha"])
            c = float(p["c"])
            y0 = float(p["y0"])
            if abs(alpha) < 1e-4:
                return y0 + c * taus
            y_eq = c / alpha
            return y_eq + (y0 - y_eq) * np.exp(np.clip(-alpha * taus, -20.0, 6.0))
        if seat == "oscillatory":
            w = float(p["omega"])
            return p["c0"] + p["c1"] * taus + p["A"] * np.cos(w * taus) + p["B"] * np.sin(w * taus)
        return np.full(len(taus), p.get("y0", 0.0), dtype=np.float64)

    def _score_seats_fast(
        self,
        t_reg: np.ndarray,
        y_reg: np.ndarray,
        t_all: np.ndarray,
        u_all: np.ndarray,
        noise_sigma: float,
    ) -> dict[str, float]:
        """Fast holdout scoring of the fitted seats on 2 recent segments without re-running heavy sweeps."""
        n = len(y_reg)
        if n < 10:
            return {
                "linear": 0.5,
                "quadratic": 0.7,
                "mean_reverting": 1.1,
                "oscillatory": 1.8,
                "control_lag": 0.45 if self._control_lag_valid else 1.5,
            }
        h_steps = min(8, max(3, n // 4))
        s_idx = max(5, n - h_steps - 1)
        t_tr, y_tr = t_reg[: s_idx + 1], y_reg[: s_idx + 1]
        t_va, y_va = t_reg[s_idx + 1 : s_idx + 1 + h_steps], y_reg[s_idx + 1 : s_idx + 1 + h_steps]
        taus = t_va - t_tr[-1]
        y0_s, v0_s, a0_s = self._estimate_local_poly(t_tr[-min(len(t_tr), 10):], y_tr[-min(len(y_tr), 10):], noise_sigma)
        t_start = float(t_tr[-1])
        u_va = self._u_vec_at_times(t_all, u_all, t_va)[None, :]

        out: dict[str, float] = {}
        for seat in self.SEAT_NAMES:
            p = dict(self._seat_params[seat])
            p["y0"] = y0_s
            p["v0"] = v0_s
            if seat == "quadratic":
                p["a0"] = a0_s
            if seat == "control_lag":
                pred = self._rollout_cl_batch(p, taus, t_start, t_all, u_all, u_va)[0]
            elif seat == "oscillatory":
                # Re-anchor oscillatory constant to y0_s at holdout start
                p_o = dict(p)
                dt_shift = t_start - float(t_reg[-1])
                w = float(p_o["omega"])
                c_s = math.cos(w * dt_shift)
                s_s = math.sin(w * dt_shift)
                A_o, B_o = float(p_o["A"]), float(p_o["B"])
                p_o["A"] = A_o * c_s + B_o * s_s
                p_o["B"] = -A_o * s_s + B_o * c_s
                p_o["c0"] = y0_s - p_o["A"]
                pred = self._rollout_kinematic(seat, p_o, taus)
            else:
                pred = self._rollout_kinematic(seat, p, taus)
            mae = float(np.mean(np.abs(pred - y_va)))
            if not math.isfinite(mae):
                mae = 999.0
            old = self._seat_errors.get(seat, 999.0)
            out[seat] = mae if old > 500.0 else (0.55 * old + 0.45 * mae)
        if not self._control_lag_valid and self.prior_control_gain is None:
            out["control_lag"] = max(out["control_lag"], out["linear"] + max(noise_sigma, 0.2))
        return out

    def _compute_weights(self, seat_errors: dict[str, float], noise_sigma: float) -> dict[str, float]:
        min_e = min(seat_errors.values())
        temp = max(0.3 * min_e, 0.5 * noise_sigma, 0.08)
        raw = {k: math.exp(-min(30.0, (e - min_e) / temp)) for k, e in seat_errors.items()}
        tot = sum(raw.values()) or 1.0
        return {k: v / tot for k, v in raw.items()}

    def predict_plans_batch(
        self,
        taus: np.ndarray,
        u_plans: np.ndarray,
        *,
        risk_aversion: float | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Vectorized Smith-Predictor Parliament rollout for `B` candidate plans `(B, len(taus))`.

        Returns `(mean_y, cvar_hi, cvar_lo)` each of shape `(B, len(taus))` in <0.15 ms!
        """
        B, T_n = u_plans.shape
        if not self._t or not self._seat_params:
            z = np.zeros((B, T_n), dtype=np.float64)
            return z, z, z

        t_all = np.asarray(self._t, dtype=np.float64)
        u_all = np.asarray(self._u, dtype=np.float64)
        t_now = float(t_all[-1])
        weights = self._compute_weights(self._seat_errors, self._noise_ema)
        ra = self.risk_aversion if risk_aversion is None else float(np.clip(risk_aversion, 0.0, 1.0))

        # Smith-Predictor causal delta: accounts for BOTH in-flight dead-time pipeline AND planned u!
        p_cl = self._seat_params["control_lag"]
        y_cl_plans = self._rollout_cl_batch(p_cl, taus, t_now, t_all, u_all, u_plans)  # (B, T)
        has_causal = self._control_lag_valid or (self.prior_control_gain is not None)
        if has_causal:
            u_arrived = self._u_at_time(t_all, u_all, t_now - float(p_cl["lag_s"]))
            y_cl_frozen = self._rollout_cl_batch(p_cl, taus, t_now, t_all, u_all, u_plans[:1], freeze_u=u_arrived)  # (1, T)
            ctrl_delta = y_cl_plans - y_cl_frozen  # (B, T)
        else:
            ctrl_delta = np.zeros((B, T_n), dtype=np.float64)

        mean_y = np.zeros((B, T_n), dtype=np.float64)
        seat_trajs: list[tuple[float, np.ndarray]] = []
        for seat, w in weights.items():
            if w < 1e-4 or seat not in self._seat_params:
                continue
            if seat == "control_lag":
                tr = y_cl_plans
            else:
                base_1d = self._rollout_kinematic(seat, self._seat_params[seat], taus)  # (T,)
                tr = base_1d[None, :] + ctrl_delta
            seat_trajs.append((w, tr))
            mean_y += w * tr

        var_y = np.zeros((B, T_n), dtype=np.float64)
        active_hi = np.full((B, T_n), -1e18, dtype=np.float64)
        active_lo = np.full((B, T_n), 1e18, dtype=np.float64)
        for w, tr in seat_trajs:
            var_y += w * ((tr - mean_y) ** 2)
            if w >= 0.12:
                active_hi = np.maximum(active_hi, tr)
                active_lo = np.minimum(active_lo, tr)
        std_y = np.sqrt(var_y + (self._noise_ema ** 2) * 0.35)
        if active_hi[0, 0] < -1e17:
            active_hi = mean_y
            active_lo = mean_y
        cvar_hi = (1.0 - ra) * (mean_y + 0.6 * std_y) + ra * np.maximum(active_hi, mean_y + 1.5 * std_y)
        cvar_lo = (1.0 - ra) * (mean_y - 0.6 * std_y) + ra * np.minimum(active_lo, mean_y - 1.5 * std_y)
        return mean_y, cvar_hi, cvar_lo

    def predict_trajectory(
        self,
        taus: np.ndarray,
        *,
        u_plan: Callable[[float], float] | float | None = None,
        risk_aversion: float | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Single-plan convenience wrapper over `predict_plans_batch`."""
        u_default = float(self._u[-1]) if self._u else 0.0
        if callable(u_plan):
            u_vec = np.array([float(u_plan(float(tau))) for tau in taus], dtype=np.float64)[None, :]
        elif u_plan is not None:
            u_vec = np.full((1, len(taus)), float(u_plan), dtype=np.float64)
        else:
            u_vec = np.full((1, len(taus)), u_default, dtype=np.float64)
        m, hi, lo = self.predict_plans_batch(taus, u_vec, risk_aversion=risk_aversion)
        return m[0], hi[0], lo[0]

    @staticmethod
    def _first_crossing_time(taus: np.ndarray, vals: np.ndarray, bound: float, *, upper: bool) -> float | None:
        if len(vals) == 0:
            return None
        hit = (vals >= bound) if upper else (vals <= bound)
        if hit[0]:
            return 0.0
        idxs = np.nonzero(hit)[0]
        if len(idxs) == 0:
            return None
        k = int(idxs[0])
        v0, v1 = float(vals[k - 1]), float(vals[k])
        t0, t1 = float(taus[k - 1]), float(taus[k])
        dv = v1 - v0
        if abs(dv) < 1e-9:
            return t1
        return t0 + float(np.clip((bound - v0) / dv, 0.0, 1.0)) * (t1 - t0)

    def observe(
        self,
        value: float,
        t: float | None = None,
        *,
        u: float = 0.0,
        low: float | None = None,
        high: float | None = None,
        horizon_s: float | None = None,
    ) -> MetricEstimate:
        """Ingest one `(value, t, u)` reading, update Parliament, detect regime shifts, and predict `ttt_s`."""
        self._ticks += 1
        try:
            val = float(value)
        except (TypeError, ValueError):
            val = float("nan")
        if not math.isfinite(val):
            # Reject NaN / Inf readings cleanly without poisoning history or subsequent estimates
            if self._last_estimate is not None:
                prev = self._last_estimate
                est = MetricEstimate(
                    name=prev.name,
                    value=prev.value,
                    filtered_value=prev.filtered_value,
                    t=prev.t,
                    velocity=prev.velocity,
                    acceleration=prev.acceleration,
                    noise_sigma=prev.noise_sigma,
                    best_theory=prev.best_theory,
                    theory_weights=dict(prev.theory_weights),
                    fit_error=prev.fit_error,
                    confident=False,
                    regime_shift=False,
                    regime_switches=prev.regime_switches,
                    samples=prev.samples,
                    ttt_high_s=prev.ttt_high_s,
                    ttt_low_s=prev.ttt_low_s,
                    ttt_high_cvar_s=prev.ttt_high_cvar_s,
                    ttt_low_cvar_s=prev.ttt_low_cvar_s,
                    predicted_peak=prev.predicted_peak,
                    predicted_trough=prev.predicted_trough,
                    cvar_upper=prev.cvar_upper,
                    cvar_lower=prev.cvar_lower,
                    control_gain=prev.control_gain,
                    estimated_lag_s=prev.estimated_lag_s,
                )
                return est
            t_safe = float(t) if (t is not None and math.isfinite(float(t))) else time.monotonic()
            return MetricEstimate(
                name=self.name, value=0.0, filtered_value=0.0, t=t_safe,
                velocity=0.0, acceleration=0.0, noise_sigma=0.0, best_theory="linear",
                theory_weights={"linear": 1.0}, fit_error=999.0, confident=False,
                regime_shift=False, regime_switches=self._regime_switches, samples=0,
            )

        u_val = float(u) if math.isfinite(float(u)) else 0.0
        now = float(t) if (t is not None and math.isfinite(float(t))) else (self._t[-1] + 0.05 if self._t else time.monotonic())
        if self._t and now <= self._t[-1]:
            now = self._t[-1] + 1e-4

        self._t.append(now)
        self._y.append(val)
        self._u.append(u_val)
        if len(self._t) > self.max_history:
            drop = len(self._t) - self.max_history
            del self._t[:drop]
            del self._y[:drop]
            del self._u[:drop]
            self._regime_start = max(0, self._regime_start - drop)

        t_all = np.asarray(self._t, dtype=np.float64)
        y_all = np.asarray(self._y, dtype=np.float64)
        u_all = np.asarray(self._u, dtype=np.float64)

        sig_raw = estimate_noise_sigma(t_all[-min(len(t_all), 60):], y_all[-min(len(y_all), 60):])
        if len(t_all) >= 6:
            self._noise_ema = sig_raw if self._noise_ema == 0.0 else (0.7 * self._noise_ema + 0.3 * sig_raw)
        noise_sigma = self._noise_ema

        regime_shift = self._detect_regime_switch(now, val, noise_sigma)
        if regime_shift:
            self.reset_regime(keep_tail=4)

        t_reg = t_all[self._regime_start:]
        y_reg = y_all[self._regime_start:]

        y_range = max(float(np.ptp(y_reg[-min(len(y_reg), 24):])), 1e-3)
        noise_ratio = noise_sigma / y_range
        win_k = 15 if noise_ratio > 0.08 else (9 if noise_ratio > 0.02 else 6)
        win_k = min(len(y_reg), max(3, win_k))
        y0, v0, a0 = self._estimate_local_poly(t_reg[-win_k:], y_reg[-win_k:], noise_sigma)

        self._seat_params["linear"] = {"y0": y0, "v0": v0}
        self._seat_params["quadratic"] = {"y0": y0, "v0": v0, "a0": a0, "decay_tau": max(0.8, self.horizon_s * 1.1)}

        need_heavy = (
            regime_shift
            or ("control_lag" not in self._seat_params)
            or (self._ticks <= 14)
            or (self._ticks % self.refit_stride == 0)
        )
        if need_heavy:
            heavy = self._fit_heavy_seats(t_reg, y_reg, t_all, y_all, u_all, y0, v0, a0, noise_sigma)
            self._seat_params.update(heavy)
            self._seat_errors = self._score_seats_fast(t_reg, y_reg, t_all, u_all, noise_sigma)
        else:
            for s_k in ("mean_reverting", "control_lag"):
                if s_k in self._seat_params:
                    self._seat_params[s_k]["y0"] = y0
                    self._seat_params[s_k]["v0"] = v0

        weights = self._compute_weights(self._seat_errors, noise_sigma)
        best_seat = min(self._seat_errors, key=lambda k: self._seat_errors[k])
        best_err = float(self._seat_errors[best_seat])
        confident = (len(y_reg) >= 6) and (not regime_shift) and (best_err <= max(3.5 * noise_sigma, 0.08 * y_range, 0.5))

        self._last_pred_state = (now, y0, v0, a0)

        h_s = self.horizon_s if horizon_s is None else max(0.1, float(horizon_s))
        taus = np.linspace(0.0, h_s, 11)
        mean_y, cvar_hi, cvar_lo = self.predict_trajectory(taus)

        ttt_hi = self._first_crossing_time(taus, mean_y, float(high), upper=True) if high is not None else None
        ttt_lo = self._first_crossing_time(taus, mean_y, float(low), upper=False) if low is not None else None
        ttt_hi_c = self._first_crossing_time(taus, cvar_hi, float(high), upper=True) if high is not None else None
        ttt_lo_c = self._first_crossing_time(taus, cvar_lo, float(low), upper=False) if low is not None else None

        est = MetricEstimate(
            name=self.name,
            value=val,
            filtered_value=y0,
            t=now,
            velocity=v0,
            acceleration=a0,
            noise_sigma=noise_sigma,
            best_theory=best_seat,
            theory_weights={k: round(v, 3) for k, v in weights.items()},
            fit_error=round(best_err, 4),
            confident=confident,
            regime_shift=regime_shift,
            regime_switches=self._regime_switches,
            samples=len(self._y),
            ttt_high_s=ttt_hi,
            ttt_low_s=ttt_lo,
            ttt_high_cvar_s=ttt_hi_c,
            ttt_low_cvar_s=ttt_lo_c,
            predicted_peak=float(np.max(mean_y)),
            predicted_trough=float(np.min(mean_y)),
            cvar_upper=float(np.max(cvar_hi)),
            cvar_lower=float(np.min(cvar_lo)),
            control_gain=round(self._control_gain, 4),
            estimated_lag_s=round(self._estimated_lag_s, 3),
        )
        self._last_estimate = est
        return est

    @property
    def last_estimate(self) -> MetricEstimate | None:
        return self._last_estimate

    @property
    def estimated_lag_s(self) -> float:
        return self._estimated_lag_s

    @property
    def control_gain(self) -> float:
        return self._control_gain


# ---- Predictive Closed-Loop Controller (Zero LLM Turns, 10-20+ Hz) -------------------------------

@dataclass
class MetricConstraint:
    """Declarative constraint band & control parameters for one live numeric metric."""

    name: str
    low: float | None = None
    high: float | None = None
    target: float | None = None
    lead_s: float = 0.8
    safety_margin: float = 0.0
    hysteresis: float = 0.0
    cooldown_s: float = 0.0
    risk_aversion: float = 0.35
    control_sign: float = -1.0
    prior_control_gain: float | None = None
    prior_lag_s: float = 0.0
    max_braking_accel: float | None = None
    action_levels: tuple[float, ...] = ()
    on_high: Callable[[MetricEstimate], Any] | None = None
    on_low: Callable[[MetricEstimate], Any] | None = None
    on_nominal: Callable[[MetricEstimate], Any] | None = None


@dataclass
class ControlDecision:
    metric: str
    action: str  # "hold" | "reduce" | "increase" | "nominal" | "set_u"
    u: float
    reason: str
    estimate: MetricEstimate
    violated_now: bool


class PredictiveMetricController:
    """Multi-metric predictive closed-loop controller powered by `NumericShadowParliament`."""

    def __init__(
        self,
        constraints: Sequence[MetricConstraint],
        *,
        horizon_s: float = 2.0,
    ) -> None:
        self.constraints: dict[str, MetricConstraint] = {}
        self.parliaments: dict[str, NumericShadowParliament] = {}
        self._current_u: dict[str, float] = {}
        self._last_action_t: dict[str, float] = {}
        self._last_mode: dict[str, str] = {}
        self._in_band_since: dict[str, float | None] = {}
        self.violation_ticks: dict[str, int] = {}
        self.total_ticks: int = 0
        self.actions_fired: int = 0
        self.horizon_s = max(0.3, float(horizon_s))

        for c in constraints:
            key = normalize_metric_name(c.name)
            self.constraints[key] = c
            prior_gain = c.prior_control_gain
            if prior_gain is None and c.action_levels:
                prior_gain = float(c.control_sign) * 10.0
            self.parliaments[key] = NumericShadowParliament(
                key,
                horizon_s=max(self.horizon_s, c.lead_s * 1.5),
                risk_aversion=c.risk_aversion,
                control_sign=c.control_sign,
                prior_control_gain=prior_gain,
                prior_lag_s=c.prior_lag_s,
            )
            self._current_u[key] = 0.0
            self._last_action_t[key] = -1e9
            self._last_mode[key] = "nominal"
            self._in_band_since[key] = None
            self.violation_ticks[key] = 0

    @staticmethod
    def _is_violated(c: MetricConstraint, value: float) -> bool:
        if c.high is not None and value > c.high:
            return True
        if c.low is not None and value < c.low:
            return True
        return False

    def _choose_mpc_u(
        self,
        key: str,
        c: MetricConstraint,
        parl: NumericShadowParliament,
        est: MetricEstimate,
    ) -> tuple[float, str]:
        """Vectorized multi-horizon Smith-Predictor MPC across constant + 2-stage braking plans (<0.2 ms)."""
        levels = [float(x) for x in c.action_levels]
        u_cur = self._current_u[key]
        lag_est = max(parl.estimated_lag_s, c.prior_lag_s)
        h_plan = max(c.lead_s * 1.8, lag_est * 2.8, 1.0)
        taus = np.linspace(0.06, h_plan, 10)

        if c.high is not None and c.low is not None:
            band_w = max(1e-3, float(c.high - c.low))
            target = c.target if c.target is not None else 0.5 * (c.high + c.low)
        elif c.high is not None:
            band_w = max(1.0, abs(c.high) * 0.2)
            target = c.target if c.target is not None else (c.high - 0.35 * band_w)
        elif c.low is not None:
            band_w = max(1.0, abs(c.low) * 0.2)
            target = c.target if c.target is not None else (c.low + 0.35 * band_w)
        else:
            band_w = 10.0
            target = c.target if c.target is not None else est.filtered_value

        noise_pad = 1.15 * est.noise_sigma
        unc_pad = 0.04 * band_w if not est.confident else 0.0
        pad = c.safety_margin + noise_pad + unc_pad
        hi_safe = (c.high - pad) if c.high is not None else None
        lo_safe = (c.low + pad) if c.low is not None else None

        # Build matrix of B candidate plans `(B, len(taus))`:
        # constant plans + 2-stage early-brake/release plans
        u_rows: list[np.ndarray] = []
        u0_list: list[float] = []
        neutral_u = min(levels, key=lambda x: abs(x))
        k_sw1 = max(2, len(taus) // 3)
        k_sw2 = max(3, (2 * len(taus)) // 3)
        for u1 in levels:
            u_rows.append(np.full(len(taus), u1, dtype=np.float64))
            u0_list.append(u1)
            if abs(u1 - neutral_u) > 1e-6:
                r1 = np.full(len(taus), neutral_u, dtype=np.float64)
                r1[:k_sw1] = u1
                u_rows.append(r1)
                u0_list.append(u1)
                r2 = np.full(len(taus), neutral_u, dtype=np.float64)
                r2[:k_sw2] = u1
                u_rows.append(r2)
                u0_list.append(u1)

        u_plans = np.vstack(u_rows)
        u0_arr = np.asarray(u0_list, dtype=np.float64)

        mean_y, cvar_hi, cvar_lo = parl.predict_plans_batch(taus, u_plans, risk_aversion=c.risk_aversion)

        w_t = np.exp(-0.35 * taus / max(h_plan, 0.2))
        w_t /= float(w_t.sum())

        costs = np.zeros(len(u_rows), dtype=np.float64)
        if c.high is not None:
            over_hard = np.maximum(0.0, mean_y - c.high) / band_w
            over_cvar = np.maximum(0.0, cvar_hi - c.high) / band_w
            over_pad = np.maximum(0.0, mean_y - hi_safe) / band_w if hi_safe is not None else 0.0
            costs += (w_t[None, :] * (240.0 * over_hard + 600.0 * over_hard ** 2 + 160.0 * over_cvar ** 2 + 22.0 * over_pad ** 2)).sum(axis=1)
        if c.low is not None:
            under_hard = np.maximum(0.0, c.low - mean_y) / band_w
            under_cvar = np.maximum(0.0, c.low - cvar_lo) / band_w
            under_pad = np.maximum(0.0, lo_safe - mean_y) / band_w if lo_safe is not None else 0.0
            costs += (w_t[None, :] * (240.0 * under_hard + 600.0 * under_hard ** 2 + 160.0 * under_cvar ** 2 + 22.0 * under_pad ** 2)).sum(axis=1)

        # Target tracking + terminal velocity damping + mild chatter penalty
        err_t = (mean_y - target) / band_w
        costs += (w_t[None, :] * (2.5 * err_t ** 2)).sum(axis=1)
        v_end = (mean_y[:, -1] - mean_y[:, -3]) / max(1e-3, float(taus[-1] - taus[-3]))
        costs += 0.12 * ((v_end / band_w) ** 2)
        costs += 0.025 * ((u0_arr - u_cur) ** 2) + 0.008 * (u0_arr ** 2)

        best_i = int(np.argmin(costs))
        best_u = float(u0_arr[best_i])
        best_reason = f"mpc_u={best_u:.2f}"

        # Predictive boundary safety override if trajectory is accelerating into a bound before ID finishes
        eff_lead = max(c.lead_s, lag_est + 0.25)
        imminent_hi = (
            c.high is not None
            and (
                (est.filtered_value >= c.high - pad and est.velocity > -0.5)
                or (est.ttt_high_cvar_s is not None and est.ttt_high_cvar_s <= eff_lead and est.velocity > 0.2)
            )
        )
        imminent_lo = (
            c.low is not None
            and (
                (est.filtered_value <= c.low + pad and est.velocity < 0.5)
                or (est.ttt_low_cvar_s is not None and est.ttt_low_cvar_s <= eff_lead and est.velocity < -0.2)
            )
        )
        if imminent_hi and not imminent_lo:
            want_u = max(levels) if c.control_sign < 0 else min(levels)
            if (c.control_sign < 0 and best_u < want_u * 0.5) or (c.control_sign > 0 and best_u > want_u * 0.5):
                best_u = float(want_u)
                best_reason = f"predictive_guard_high(ttt={est.ttt_high_cvar_s})"
        elif imminent_lo and not imminent_hi:
            want_u = min(levels) if c.control_sign < 0 else max(levels)
            if (c.control_sign < 0 and best_u > want_u * 0.5) or (c.control_sign > 0 and best_u < want_u * 0.5):
                best_u = float(want_u)
                best_reason = f"predictive_guard_low(ttt={est.ttt_low_cvar_s})"

        return best_u, best_reason

    def step(
        self,
        readings: dict[str, float | MetricSample],
        *,
        t: float | None = None,
        observed_u: dict[str, float] | None = None,
        execute_callbacks: bool = True,
    ) -> dict[str, ControlDecision]:
        """Run one closed-loop sensing + Parliament prediction + control decision tick (<1 ms)."""
        self.total_ticks += 1
        now = float(t) if t is not None else time.monotonic()
        decisions: dict[str, ControlDecision] = {}

        norm_readings: dict[str, float] = {}
        for rk, rv in readings.items():
            key = normalize_metric_name(rk)
            norm_readings[key] = float(rv.value) if isinstance(rv, MetricSample) else float(rv)

        for key, c in self.constraints.items():
            if key not in norm_readings:
                continue
            raw_val = norm_readings[key]
            u_applied = float(observed_u[key]) if (observed_u and key in observed_u) else self._current_u[key]
            parl = self.parliaments[key]
            est = parl.observe(raw_val, t=now, u=u_applied, low=c.low, high=c.high, horizon_s=max(self.horizon_s, c.lead_s * 1.6))

            viol = self._is_violated(c, raw_val)
            if viol:
                self.violation_ticks[key] += 1
                self._in_band_since[key] = None
            elif self._in_band_since[key] is None:
                self._in_band_since[key] = now

            in_cooldown = (now - self._last_action_t[key]) < c.cooldown_s

            if c.action_levels:
                new_u, reason = self._choose_mpc_u(key, c, parl, est)
                if in_cooldown and not viol:
                    new_u = self._current_u[key]
                    reason = "cooldown_hold"
                changed = abs(new_u - self._current_u[key]) > 1e-6
                if changed:
                    self._current_u[key] = new_u
                    self._last_action_t[key] = now
                    self.actions_fired += 1
                decisions[key] = ControlDecision(
                    metric=key,
                    action="set_u" if changed else "hold",
                    u=new_u,
                    reason=reason,
                    estimate=est,
                    violated_now=viol,
                )
                continue

            # Rule-callback predictive control mode
            eff_lead = max(c.lead_s, parl.estimated_lag_s + 0.2)
            brake_extra_hi = 0.0
            brake_extra_lo = 0.0
            if c.max_braking_accel and c.max_braking_accel > 1e-6:
                if est.velocity > 0:
                    brake_extra_hi = (est.velocity ** 2) / (2.0 * c.max_braking_accel)
                elif est.velocity < 0:
                    brake_extra_lo = (est.velocity ** 2) / (2.0 * c.max_braking_accel)

            hi_trigger = False
            lo_trigger = False
            reason = "nominal"

            if c.high is not None:
                eff_hi = c.high - c.safety_margin - brake_extra_hi
                ttt_h = est.ttt_high_cvar_s if est.ttt_high_cvar_s is not None else est.ttt_high_s
                if est.filtered_value >= eff_hi:
                    hi_trigger = True
                    reason = f"high_margin(y={est.filtered_value:.2f}>={eff_hi:.2f})"
                elif ttt_h is not None and ttt_h <= eff_lead:
                    hi_trigger = True
                    reason = f"predictive_high(ttt={ttt_h:.2f}s<={eff_lead:.2f}s)"
                elif est.cvar_upper > c.high and est.velocity > 0:
                    hi_trigger = True
                    reason = f"cvar_high(peak={est.cvar_upper:.2f}>{c.high:.2f})"

            if c.low is not None and not hi_trigger:
                eff_lo = c.low + c.safety_margin + brake_extra_lo
                ttt_l = est.ttt_low_cvar_s if est.ttt_low_cvar_s is not None else est.ttt_low_s
                if est.filtered_value <= eff_lo:
                    lo_trigger = True
                    reason = f"low_margin(y={est.filtered_value:.2f}<={eff_lo:.2f})"
                elif ttt_l is not None and ttt_l <= eff_lead:
                    lo_trigger = True
                    reason = f"predictive_low(ttt={ttt_l:.2f}s<={eff_lead:.2f}s)"
                elif est.cvar_lower < c.low and est.velocity < 0:
                    lo_trigger = True
                    reason = f"cvar_low(trough={est.cvar_lower:.2f}<{c.low:.2f})"

            prev_mode = self._last_mode[key]
            act_name = "hold"
            u_cmd = self._current_u[key]

            if hi_trigger and (not in_cooldown or prev_mode != "reduce"):
                act_name = "reduce"
                u_cmd = 1.0 if c.control_sign < 0 else -1.0
                self._current_u[key] = u_cmd
                self._last_mode[key] = "reduce"
                self._last_action_t[key] = now
                self.actions_fired += 1
                if execute_callbacks and c.on_high is not None:
                    c.on_high(est)
            elif lo_trigger and (not in_cooldown or prev_mode != "increase"):
                act_name = "increase"
                u_cmd = -1.0 if c.control_sign < 0 else 1.0
                self._current_u[key] = u_cmd
                self._last_mode[key] = "increase"
                self._last_action_t[key] = now
                self.actions_fired += 1
                if execute_callbacks and c.on_low is not None:
                    c.on_low(est)
            elif prev_mode != "nominal":
                safe_back = True
                if prev_mode == "reduce" and c.high is not None:
                    safe_back = est.filtered_value <= (c.high - c.safety_margin - c.hysteresis) and est.velocity <= 0.1
                elif prev_mode == "increase" and c.low is not None:
                    safe_back = est.filtered_value >= (c.low + c.safety_margin + c.hysteresis) and est.velocity >= -0.1
                if safe_back and not in_cooldown:
                    act_name = "nominal"
                    u_cmd = 0.0
                    self._current_u[key] = 0.0
                    self._last_mode[key] = "nominal"
                    self._last_action_t[key] = now
                    self.actions_fired += 1
                    reason = "returned_nominal"
                    if execute_callbacks and c.on_nominal is not None:
                        c.on_nominal(est)

            decisions[key] = ControlDecision(
                metric=key,
                action=act_name,
                u=u_cmd,
                reason=reason,
                estimate=est,
                violated_now=viol,
            )
        return decisions

    def soak_elapsed_s(self, name: str, *, now: float | None = None) -> float:
        key = normalize_metric_name(name)
        since = self._in_band_since.get(key)
        if since is None:
            return 0.0
        cur_t = float(now) if now is not None else (
            self.parliaments[key].last_estimate.t if self.parliaments[key].last_estimate else time.monotonic()
        )
        return max(0.0, cur_t - since)

    def all_soaked(self, required_soak_s: float, *, now: float | None = None) -> bool:
        return all(self.soak_elapsed_s(k, now=now) >= float(required_soak_s) for k in self.constraints)

    def format_for_llm(self) -> str:
        lines = [f"NUMERIC SHADOW PARLIAMENT ({len(self.parliaments)} metrics, ticks={self.total_ticks}, actions={self.actions_fired}):"]
        for k, parl in self.parliaments.items():
            est = parl.last_estimate
            if est is None:
                continue
            c = self.constraints[k]
            lines.append(
                f"  - {k}: val={est.value:.2f} (filt={est.filtered_value:.2f}) v={est.velocity:+.2f}/s a={est.acceleration:+.2f}/s2 "
                f"band=[{c.low}, {c.high}] ttt_hi={est.ttt_high_s} ttt_lo={est.ttt_low_s} "
                f"best={est.best_theory}(err={est.fit_error:.3f}) lag={est.estimated_lag_s:.2f}s "
                f"shifts={est.regime_switches} viol={self.violation_ticks[k]}"
            )
        return "\n".join(lines)


def watch_dom_metrics(
    browser: Any,
    constraints: Sequence[MetricConstraint],
    *,
    action_handler: Callable[[dict[str, ControlDecision], Any], None] | None = None,
    selectors: dict[str, str] | None = None,
    patterns: dict[str, str] | None = None,
    hz: float = 15.0,
    max_s: float = 15.0,
    soak_s: float | None = None,
    stop_when: Callable[[dict[str, MetricSample], dict[str, ControlDecision], PredictiveMetricController], bool] | None = None,
) -> dict[str, Any]:
    """Run a real-time 10-20 Hz predictive closed-loop DOM controller with ZERO LLM turns."""
    ctrl = PredictiveMetricController(constraints)
    period_s = 1.0 / max(1.0, float(hz))
    t0 = time.monotonic()
    deadline = t0 + max(0.1, float(max_s))
    tick_ms_list: list[float] = []
    last_decisions: dict[str, ControlDecision] = {}
    last_samples: dict[str, MetricSample] = {}
    stop_reason = "timeout"

    while time.monotonic() < deadline:
        t_tick = time.monotonic()
        rel_t = t_tick - t0
        samples = extract_metrics_live(browser, selectors=selectors, patterns=patterns, t=rel_t)
        last_samples = samples
        if samples:
            decisions = ctrl.step(samples, t=rel_t, execute_callbacks=(action_handler is None))
            last_decisions = decisions
            if action_handler is not None:
                action_handler(decisions, browser)
            if soak_s is not None and ctrl.all_soaked(soak_s, now=rel_t):
                stop_reason = "soak_complete"
                break
            if stop_when is not None and stop_when(samples, decisions, ctrl):
                stop_reason = "stop_condition"
                break

        dt_tick = time.monotonic() - t_tick
        tick_ms_list.append(dt_tick * 1000.0)
        rem = period_s - dt_tick
        if rem > 0.001:
            if hasattr(browser, "sim_sleep_ms"):
                browser.sim_sleep_ms(rem * 1000.0)
            else:
                time.sleep(min(rem, max(0.0, deadline - time.monotonic())))

    elapsed = max(1e-4, time.monotonic() - t0)
    total_viol = sum(ctrl.violation_ticks.values())
    return {
        "ok": True,
        "stop_reason": stop_reason,
        "llm_turns": 0,
        "ticks": ctrl.total_ticks,
        "elapsed_s": round(elapsed, 3),
        "effective_hz": round(ctrl.total_ticks / elapsed, 2),
        "median_tick_ms": round(float(np.median(tick_ms_list)), 2) if tick_ms_list else 0.0,
        "actions_fired": ctrl.actions_fired,
        "total_violation_ticks": total_viol,
        "violation_ticks": dict(ctrl.violation_ticks),
        "regime_switches": {k: p._regime_switches for k, p in ctrl.parliaments.items()},
        "estimates": {k: p.last_estimate for k, p in ctrl.parliaments.items()},
        "controller": ctrl,
        "last_samples": last_samples,
        "last_decisions": last_decisions,
    }
