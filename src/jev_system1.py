"""TerpPilot Jev 1.16 System-One Neural Perception & Decision Client (`jev_system1.py`).

Integrates TypeSafe's `jev-1.16.0` System One model (~90-150ms, $0.042/M input tokens, free output)
directly into TerpPilot HyperCortex alongside our <1.5ms AVX2 Rust World Compiler and Opus 5.6:

- Persistent HTTP/1.1 keep-alive TLS session (zero per-call TLS handshake overhead).
- Full support for all 4 Jev 1.16 primitives in a single parallel fan-out request:
    * `noul`   : calibrated probability P(yes) in [0, 1]
    * `choice` : calibrated discrete selection + probability distribution
    * `score`  : graded level position + level probability distribution
    * `box`    : ~100ms pixel-exact neural object grounding `{top, bottom, left, right}` on any image
- Follows TypeSafe SKILL.md craft strictly:
    * Companion null-case Noul paired with every `locate()` box and optional `choice()` so code
      never acts on a hallucinated box/choice when nothing fits.
    * Explicit error propagation (`ok=False, error=...`) — never turns API failure into "no".
    * Exact `jev-1.16.0` model pinning and full token + USD accounting into `ModelClient` / `usage.jsonl`.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

try:
    import requests  # type: ignore[import-untyped]
except Exception:
    requests = None  # type: ignore[assignment]

import urllib.error
import urllib.request


JEV_MODEL_ID = "jev-1.16.0"
JEV_ENDPOINT = "https://api.typesafe.ai/v1/systemone"
# Standard Jev 1.16 rate ($0.042 / 1M input tokens; output tokens free) — conservative accounting
JEV_PRICE_PER_MTOK_IN = 0.042


def find_typesafe_key() -> str | None:
    """Resolve TYPESAFE_API_KEY from env or ~/.omp/agent/.env without ever printing or logging it."""
    val = os.environ.get("TYPESAFE_API_KEY", "").strip()
    if val:
        return val
    for cand in (Path.home() / ".omp" / "agent" / ".env", Path.home() / ".env"):
        try:
            if not cand.is_file():
                continue
            for ln in cand.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = ln.strip()
                if s.startswith("TYPESAFE_API_KEY="):
                    k = s.split("=", 1)[1].strip().strip("\"'")
                    if k:
                        return k
        except OSError:
            continue
    return None


def _encode_image_asset(
    img: Any,
    *,
    max_dim: int = 960,
    quality: int = 82,
) -> tuple[str, dict[str, Any], tuple[int, int, float, float]]:
    """Convert numpy RGB array, PIL Image, or path into a TypeSafe `assets` entry + `(orig_w, orig_h, sx, sy)`.

    Automatically enforces TypeSafe's strict `[280..1568]` width/height bounds (upscaling or padding
    small crops and clamping large frames) and returns `(orig_w, orig_h, frac_w, frac_h)` where
    `frac_w = content_w / sent_w` so normalized Box coordinates map back to exact original pixels.
    """
    if isinstance(img, np.ndarray):
        arr = np.asarray(img[:, :, :3], dtype=np.uint8)
        im = Image.fromarray(arr)
    elif isinstance(img, Image.Image):
        im = img.convert("RGB")
    elif isinstance(img, (str, Path)):
        im = Image.open(img).convert("RGB")
    else:
        raise TypeError(f"Unsupported image type for Jev asset: {type(img).__name__}")

    orig_w, orig_h = im.size
    lim_hi = max(280, min(int(max_dim), 1568))
    send_im = im

    # Scale down if larger than lim_hi
    if max(send_im.size) > lim_hi:
        scale = lim_hi / float(max(send_im.size))
        nw = max(1, int(round(send_im.size[0] * scale)))
        nh = max(1, int(round(send_im.size[1] * scale)))
        send_im = send_im.resize((nw, nh), Image.Resampling.LANCZOS)

    # Scale up if either side is under TypeSafe's 280px minimum (without exceeding 1568)
    if min(send_im.size) < 280:
        up = 280.0 / float(max(1, min(send_im.size)))
        max_up = 1568.0 / float(max(1, max(send_im.size)))
        s = min(up, max_up)
        if s > 1.0:
            nw = min(1568, max(1, int(round(send_im.size[0] * s))))
            nh = min(1568, max(1, int(round(send_im.size[1] * s))))
            send_im = send_im.resize((nw, nh), Image.Resampling.BICUBIC)

    # Pad extreme aspect-ratio crops (e.g. 600x40 HUD strip) to >=280px on both sides
    content_w, content_h = send_im.size
    sent_w = max(280, content_w)
    sent_h = max(280, content_h)
    if sent_w != content_w or sent_h != content_h:
        canvas = Image.new("RGB", (sent_w, sent_h), (0, 0, 0))
        canvas.paste(send_im, (0, 0))
        send_im = canvas

    frac_w = float(content_w) / float(sent_w)
    frac_h = float(content_h) / float(sent_h)

    buf = io.BytesIO()
    send_im.save(buf, format="JPEG", quality=max(92, int(quality)), subsampling=0, progressive=False)
    ref = f"img_{uuid.uuid4().hex[:12]}"
    asset = {
        "type": "image",
        "format": "jpg",
        "data_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
    }
    return ref, asset, (orig_w, orig_h, frac_w, frac_h)


class JevSystemOne:
    """Thread-safe persistent-keepalive TypeSafe `jev-1.16.0` System-One client."""

    def __init__(
        self,
        *,
        model: str = JEV_MODEL_ID,
        endpoint: str = JEV_ENDPOINT,
        api_key: str | None = None,
        shared_stats: Any = None,
        timeout_s: float = 6.0,
        relay_url: str | None = None,
    ) -> None:
        self.model = model
        self.endpoint = endpoint
        self._relay_url = (relay_url or os.environ.get("TERPPILOT_BRAIN_RELAY") or "").strip().rstrip("/")
        self._api_key = api_key if api_key is not None else find_typesafe_key()
        self.shared_stats = shared_stats
        self.default_timeout_s = float(timeout_s)
        self._lock = threading.Lock()
        self._eye_cond = threading.Condition(self._lock)
        self._tls = threading.local()
        self._session = requests.Session() if requests is not None else None
        self.calls: int = 0
        self.total_input_tokens: int = 0
        self.total_cost_usd: float = 0.0
        self.last_latency_ms: float = 0.0
        self._circuit_open_until: float = 0.0
        self.out_of_credits: bool = False
        self.eye_blocked_at: float | None = None
        self._inflight: int = 0

    def _get_session(self) -> Any:
        if self._session is None:
            return None
        sess = getattr(self._tls, "session", None)
        if sess is None:
            sess = requests.Session()
            self._tls.session = sess
        return sess

    def _mark_blocked(self, *, out_of_credits: bool = False) -> None:
        with self._eye_cond:
            if out_of_credits:
                self.out_of_credits = True
            self._circuit_open_until = max(self._circuit_open_until, time.monotonic() + 300.0)
            if self.eye_blocked_at is None:
                self.eye_blocked_at = round(time.time(), 3)
            self._eye_cond.notify_all()

    def wait_inflight(self, timeout_s: float = 2.0) -> None:
        """Wait up to `timeout_s` for open Jev requests to settle (or until a real refusal trips)."""
        end = time.monotonic() + max(0.0, float(timeout_s))
        with self._eye_cond:
            while self._inflight > 0 and (not self.out_of_credits) and time.monotonic() >= self._circuit_open_until:
                rem = end - time.monotonic()
                if rem <= 0.0:
                    break
                self._eye_cond.wait(timeout=rem)

    def eye_blocked_reason(self) -> str:
        """Non-empty reason ONLY on a real refusal (402 out-of-credits or open circuit breaker); never on open requests."""
        with self._eye_cond:
            if self.out_of_credits:
                return "jev_402_out_of_credits"
            if time.monotonic() < self._circuit_open_until:
                return "jev_circuit_open"
            return ""

    @property
    def available(self) -> bool:
        return bool(self._api_key or self._relay_url) and (time.monotonic() >= self._circuit_open_until)

    def open_connections(self, n: int) -> None:
        """A first look on a cold connection takes 450 ms, on a warm one 100. Open `n` while nothing is urgent."""
        if not self.available:
            return
        ready = [threading.Thread(target=lambda: self.noul("ready", "Is this text non-empty?", timeout_s=2.0), daemon=True) for _ in range(n)]
        for t in ready:
            t.start()
        for t in ready:
            t.join(timeout=2.0)

    def close(self) -> None:
        if self._session is not None:
            try:
                self._session.close()
            except Exception:
                pass

    def _record_usage(self, model_used: str, inp_tok: int, out_tok: int) -> float:
        cost = (float(inp_tok) / 1_000_000.0) * JEV_PRICE_PER_MTOK_IN
        with self._lock:
            self.calls += 1
            self.total_input_tokens += inp_tok
            self.total_cost_usd += cost
        st = self.shared_stats
        if st is not None:
            try:
                if hasattr(st, "record") and callable(st.record):
                    st.record(
                        model=model_used,
                        input_tokens=inp_tok,
                        output_tokens=out_tok,
                        cost_usd=cost,
                    )
                else:
                    if hasattr(st, "calls"):
                        st.calls += 1
                    if hasattr(st, "total_input_tokens"):
                        st.total_input_tokens += inp_tok
                    if hasattr(st, "total_output_tokens"):
                        st.total_output_tokens += out_tok
                    if hasattr(st, "total_cost_usd"):
                        st.total_cost_usd += cost
                    usage_file = getattr(st, "usage_file", None)
                    if usage_file is not None:
                        Path(usage_file).parent.mkdir(parents=True, exist_ok=True)
                        rec = {
                            "model": model_used,
                            "usage": {
                                "input_tokens": inp_tok,
                                "output_tokens": out_tok,
                                "cost": round(cost, 7),
                            },
                            "cost": round(cost, 7),
                            "cost_usd": round(cost, 7),
                        }
                        with Path(usage_file).open("a", encoding="utf-8") as fh:
                            fh.write(json.dumps(rec) + "\n")
            except Exception:
                pass
        return cost

    def ask(
        self,
        state: Any,
        questions: dict[str, dict[str, Any]],
        *,
        images: dict[str, Any] | None = None,
        long_context: bool = False,
        timeout_s: float | None = None,
        max_dim: int = 960,
    ) -> dict[str, Any]:
        """Execute ONE batched Jev 1.16 System-One request mixing noul/choice/score/box questions.

        If `images` is provided as `{state_key: np_or_pil_img}`, each image is encoded into
        `assets` and injected into `state[state_key]` (converting string `state` into a dict
        `{"context": state, ...}` automatically) with `TypeSafe-Danger-Zone-Images: true`.
        """
        if time.monotonic() < self._circuit_open_until:
            return {"ok": False, "error": "jev_circuit_open", "answers": {}}
        if not questions:
            return {"ok": False, "error": "empty_questions", "answers": {}}
        if self._relay_url and not self._api_key:
            with self._eye_cond:
                self._inflight += 1
            try:
                return self._ask_via_relay(
                    state,
                    questions,
                    images=images,
                    long_context=long_context,
                    timeout_s=timeout_s,
                    max_dim=max_dim,
                )
            finally:
                with self._eye_cond:
                    self._inflight = max(0, self._inflight - 1)
                    self._eye_cond.notify_all()
        if not self._api_key:
            return {"ok": False, "error": "missing_typesafe_api_key", "answers": {}}

        assets: dict[str, dict[str, Any]] = {}
        img_sizes: dict[str, tuple[int, int, float, float]] = {}
        req_state: Any = state

        if images:
            if not isinstance(req_state, dict):
                req_state = {"context": str(req_state)} if req_state else {}
            else:
                req_state = dict(req_state)
            for k, im_obj in images.items():
                ref, asset, meta_wh = _encode_image_asset(im_obj, max_dim=max_dim)
                assets[ref] = asset
                img_sizes[k] = meta_wh
                req_state[k] = ref

        # Normalize question type aliases (`bool` -> `noul` for seamless caller ergonomics)
        norm_qs: dict[str, dict[str, Any]] = {}
        has_box = False
        for qid, q in questions.items():
            qd = dict(q)
            qt = str(qd.get("type") or "noul").lower()
            if qt == "bool":
                qt = "noul"
            if qt == "box":
                has_box = True
                qd.pop("image", None)
            qd["type"] = qt
            norm_qs[str(qid)] = qd

        payload: dict[str, Any] = {
            "model": self.model,
            "state": req_state if req_state else "empty",
            "questions": norm_qs,
        }
        if assets:
            payload["assets"] = assets

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._api_key}",
        }
        if assets or has_box:
            headers["TypeSafe-Danger-Zone-Images"] = "true"
        if long_context:
            headers["TypeSafe-Danger-Zone-Long-Context"] = "true"

        t0 = time.perf_counter()
        t_out = float(timeout_s or self.default_timeout_s)
        with self._eye_cond:
            self._inflight += 1
        try:
            _sess = self._get_session()
            if _sess is not None:
                resp = _sess.post(self.endpoint, json=payload, headers=headers, timeout=t_out)
                status_code = resp.status_code
                raw_text = resp.text
            else:
                req = urllib.request.Request(
                    self.endpoint,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=t_out) as r:
                        status_code = r.status
                        raw_text = r.read().decode("utf-8")
                except urllib.error.HTTPError as he:
                    status_code = he.code
                    raw_text = he.read().decode("utf-8", errors="ignore")
        except Exception as exc:
            return {"ok": False, "error": f"jev_transport:{type(exc).__name__}:{exc}", "answers": {}}
        finally:
            with self._eye_cond:
                self._inflight = max(0, self._inflight - 1)
                self._eye_cond.notify_all()

        lat_ms = (time.perf_counter() - t0) * 1000.0
        self.last_latency_ms = lat_ms

        if status_code == 402:
            self._mark_blocked(out_of_credits=True)
            return {"ok": False, "error": "jev_http_402_out_of_credits", "status": 402, "answers": {}, "latency_ms": round(lat_ms, 1)}
        if status_code != 200:
            return {"ok": False, "error": f"jev_http_{status_code}:{raw_text[:200]}", "status": status_code, "answers": {}, "latency_ms": round(lat_ms, 1)}

        try:
            data = json.loads(raw_text)
        except Exception as exc:
            return {"ok": False, "error": f"jev_bad_json:{exc}", "answers": {}, "latency_ms": round(lat_ms, 1)}

        usage = data.get("usage") or {}
        inp_tok = int(usage.get("input_tokens") or 0)
        out_tok = int(usage.get("output_tokens") or 0)
        model_used = str(data.get("model") or self.model)
        cost = self._record_usage(model_used, inp_tok, out_tok)

        return {
            "ok": True,
            "model": model_used,
            "answers": data.get("answers") or {},
            "usage": {"input_tokens": inp_tok, "output_tokens": out_tok, "cost_usd": round(cost, 7)},
            "img_sizes": img_sizes,
            "latency_ms": round(lat_ms, 1),
        }

    def locate(
        self,
        img: Any,
        targets: dict[str, str],
        *,
        context: str = "",
        present_thresh: float = 0.55,
        timeout_s: float = 6.0,
    ) -> dict[str, Any]:
        """Locate 1..N semantic visual targets in ONE ~100ms Jev 1.16 call with paired null-case Nouls!

        Returns `{name: {present, p_present, cx, cy, x0, y0, x1, y1, w, h, norm_box}}` in exact
        pixel coordinates of `img` (plus top-level `_ok`, `_latency_ms`, `_model`, `_error`).
        """
        if not targets:
            return {"_ok": True, "_latency_ms": 0.0, "_model": self.model}
        questions: dict[str, dict[str, Any]] = {}
        for name, desc in targets.items():
            questions[f"ex__{name}"] = {
                "type": "noul",
                "instructions": f"Is {desc} clearly visible in `screen`?",
                "criteria": {
                    "true": f"{desc} is visible in `screen`.",
                    "false": f"{desc} is absent or not shown in `screen`.",
                },
            }
            questions[f"bx__{name}"] = {
                "type": "box",
                "instructions": f"Locate {desc} in `screen`.",
            }
        st: dict[str, Any] = {}
        if context:
            st["context"] = context
        res = self.ask(st, questions, images={"screen": img}, timeout_s=timeout_s)
        if not res.get("ok"):
            return {"_ok": False, "_error": res.get("error"), "_latency_ms": res.get("latency_ms", 0.0)}

        w, h, fw, fh = res["img_sizes"].get("screen", (1, 1, 1.0, 1.0))
        ans = res["answers"]
        out: dict[str, Any] = {
            "_ok": True,
            "_model": res["model"],
            "_latency_ms": res["latency_ms"],
        }
        for name in targets:
            ex_a = ans.get(f"ex__{name}") or {}
            bx_a = ans.get(f"bx__{name}") or {}
            p_pres = float(ex_a.get("noul", 0.0))
            box = bx_a.get("box") or {}
            # Back-project out of any aspect-ratio padding onto exact [0..1] original image coords
            left = max(0.0, min(1.0, float(box.get("left", 0.0)) / max(fw, 1e-6)))
            right = max(0.0, min(1.0, float(box.get("right", 0.0)) / max(fw, 1e-6)))
            top = max(0.0, min(1.0, float(box.get("top", 0.0)) / max(fh, 1e-6)))
            bottom = max(0.0, min(1.0, float(box.get("bottom", 0.0)) / max(fh, 1e-6)))
            x0 = int(round(left * w))
            x1 = int(round(right * w))
            y0 = int(round(top * h))
            y1 = int(round(bottom * h))
            cx = round(((left + right) * 0.5) * w, 1)
            cy = round(((top + bottom) * 0.5) * h, 1)
            out[name] = {
                "present": bool(p_pres >= float(present_thresh) and right > left and bottom > top),
                "p_present": round(p_pres, 3),
                "cx": cx,
                "cy": cy,
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
                "w": max(0, x1 - x0),
                "h": max(0, y1 - y0),
                "confidence": bx_a.get("confidence"),
                "norm_box": {"left": left, "right": right, "top": top, "bottom": bottom},
            }
        return out

    def noul(
        self,
        state: Any,
        questions: dict[str, str] | str,
        *,
        img: Any = None,
        yes_thresh: float = 0.70,
        no_thresh: float = 0.30,
        timeout_s: float = 5.0,
    ) -> dict[str, Any]:
        """Evaluate 1 or N atomic yes/no statements in ONE ~100ms Jev 1.16 call."""
        single = isinstance(questions, str)
        qmap = {"q": questions} if single else dict(questions)
        req_qs = {k: {"type": "noul", "instructions": str(v)} for k, v in qmap.items()}
        imgs = {"screen": img} if img is not None else None
        res = self.ask(state, req_qs, images=imgs, timeout_s=timeout_s)
        if not res.get("ok"):
            return {"ok": False, "error": res.get("error")}
        parsed: dict[str, Any] = {}
        for k in qmap:
            p = float((res["answers"].get(k) or {}).get("noul", 0.5))
            parsed[k] = {
                "p": round(p, 4),
                "yes": p >= float(yes_thresh),
                "no": p <= float(no_thresh),
                "uncertain": float(no_thresh) < p < float(yes_thresh),
            }
        if single:
            return {"ok": True, "model": res["model"], "latency_ms": res["latency_ms"], **parsed["q"], "results": parsed}
        if len(parsed) == 1:
            only = next(iter(parsed.values()))
            return {"ok": True, "model": res["model"], "latency_ms": res["latency_ms"], **only, "results": parsed}
        return {"ok": True, "model": res["model"], "latency_ms": res["latency_ms"], "results": parsed}

    def choice(
        self,
        state: Any,
        instructions: str,
        criteria: dict[str, str],
        *,
        img: Any = None,
        null_question: str | None = None,
        null_thresh: float = 0.55,
        timeout_s: float = 5.0,
    ) -> dict[str, Any]:
        """Calibrated Choice selection (+ optional companion null-case Noul) in ONE ~100ms call."""
        req_qs: dict[str, dict[str, Any]] = {
            "pick": {"type": "choice", "instructions": str(instructions), "criteria": dict(criteria)},
        }
        if null_question:
            req_qs["applies"] = {"type": "noul", "instructions": str(null_question)}
        imgs = {"screen": img} if img is not None else None
        res = self.ask(state, req_qs, images=imgs, timeout_s=timeout_s)
        if not res.get("ok"):
            return {"ok": False, "error": res.get("error"), "choice": None}
        pick = res["answers"].get("pick") or {}
        app_p = float((res["answers"].get("applies") or {}).get("noul", 1.0)) if null_question else 1.0
        chosen = pick.get("choice") if app_p >= float(null_thresh) else None
        return {
            "ok": True,
            "model": res["model"],
            "latency_ms": res["latency_ms"],
            "choice": chosen,
            "raw_choice": pick.get("choice"),
            "confidence": pick.get("confidence"),
            "probabilities": pick.get("probabilities") or {},
            "applicable_p": round(app_p, 4),
        }

    def score(
        self,
        state: Any,
        instructions: str,
        criteria: list[str],
        *,
        img: Any = None,
        timeout_s: float = 5.0,
    ) -> dict[str, Any]:
        """Calibrated Score judgment in ONE ~100ms Jev 1.16 call."""
        imgs = {"screen": img} if img is not None else None
        res = self.ask(
            state,
            {"sc": {"type": "score", "instructions": str(instructions), "criteria": list(criteria)}},
            images=imgs,
            timeout_s=timeout_s,
        )
        if not res.get("ok"):
            return {"ok": False, "error": res.get("error"), "score": None}
        sc = res["answers"].get("sc") or {}
        return {
            "ok": True,
            "model": res["model"],
            "latency_ms": res["latency_ms"],
            "score": sc.get("score"),
            "confidence": sc.get("confidence"),
            "probabilities": sc.get("probabilities") or {},
        }

    def _ask_via_relay(
        self,
        state: Any,
        questions: dict[str, dict[str, Any]],
        *,
        images: dict[str, Any] | None = None,
        long_context: bool = False,
        timeout_s: float | None = None,
        max_dim: int = 960,
    ) -> dict[str, Any]:
        imgs_b64: dict[str, str] = {}
        if images:
            for k, im_obj in images.items():
                if isinstance(im_obj, np.ndarray):
                    im = Image.fromarray(np.asarray(im_obj[:, :, :3], dtype=np.uint8))
                elif isinstance(im_obj, Image.Image):
                    im = im_obj.convert("RGB")
                else:
                    im = Image.open(im_obj).convert("RGB")
                buf = io.BytesIO()
                if max(im.size) <= 320:
                    im.save(buf, format="PNG")
                else:
                    im.save(buf, format="JPEG", quality=95, subsampling=0)
                imgs_b64[str(k)] = base64.b64encode(buf.getvalue()).decode("ascii")
        payload = {
            "state": state,
            "questions": questions,
            "images_b64": imgs_b64,
            "long_context": bool(long_context),
            "timeout_s": float(timeout_s or self.default_timeout_s),
            "max_dim": int(max_dim),
        }
        t0 = time.perf_counter()
        t_out = float(timeout_s or self.default_timeout_s) + 2.0
        try:
            _sess = self._get_session()
            if _sess is not None:
                resp = _sess.post(f"{self._relay_url}/jev/ask", json=payload, timeout=t_out)
                if resp.status_code in (402, 503):
                    self._mark_blocked(out_of_credits=(resp.status_code == 402))
                    err_code = "jev_http_402_out_of_credits" if resp.status_code == 402 else "jev_unavailable"
                    return {"ok": False, "error": err_code, "status": int(resp.status_code), "answers": {}}
                data = resp.json()
            else:
                req = urllib.request.Request(
                    f"{self._relay_url}/jev/ask",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=t_out) as r:
                        data = json.loads(r.read().decode("utf-8"))
                except urllib.error.HTTPError as he:
                    if he.code in (402, 503):
                        self._mark_blocked(out_of_credits=(he.code == 402))
                        err_code = "jev_http_402_out_of_credits" if he.code == 402 else "jev_unavailable"
                        return {"ok": False, "error": err_code, "status": int(he.code), "answers": {}}
                    raise
        except Exception as exc:
            return {"ok": False, "error": f"jev_relay:{exc}", "answers": {}}
        lat_ms = (time.perf_counter() - t0) * 1000.0
        self.last_latency_ms = lat_ms
        if not data.get("ok"):
            err_s = str(data.get("error") or "")
            _is_402 = data.get("status") == 402 or bool(re.search(r"\b402\b", err_s)) or "out_of_credits" in err_s
            _is_503 = data.get("status") == 503 or "jev_circuit_open" in err_s or "jev_unavailable" in err_s
            if _is_402 or _is_503:
                self._mark_blocked(out_of_credits=_is_402)
        if data.get("ok"):
            ud = data.get("usage_delta") or {}
            inp_tok = int(ud.get("input_tokens") or 0)
            out_tok = int(ud.get("output_tokens") or 0)
            model_used = str(ud.get("model") or data.get("model") or self.model)
            self._record_usage(model_used, inp_tok, out_tok)
            data["latency_ms"] = round(lat_ms, 1)
            # Rehydrate img_sizes tuples cleanly
            if isinstance(data.get("img_sizes"), dict):
                data["img_sizes"] = {k: tuple(v) for k, v in data["img_sizes"].items()}
        return data

    def classify_event(
        self,
        state: Any,
        target_desc: str,
        *,
        decoy_desc: str = "a near-miss or partial match that does not satisfy the exact condition",
        img: Any = None,
        target_thresh: float = 0.72,
        timeout_s: float = 5.0,
    ) -> dict[str, Any]:
        """Contrastive 3-way event classifier (`target` vs `decoy` vs `unrelated`) in ONE ~65ms call."""
        c = self.choice(
            state,
            "Classify whether this update satisfies the exact target condition, is a near-miss, or is unrelated.",
            {
                "target": str(target_desc),
                "decoy": str(decoy_desc),
                "unrelated": "Unrelated background content.",
            },
            img=img,
            timeout_s=timeout_s,
        )
        if not c.get("ok"):
            return {"ok": False, "error": c.get("error"), "is_target": False, "is_decoy": False, "choice": None, "p_target": 0.0}
        probs = c.get("probabilities") or {}
        p_t = float(probs.get("target", 0.0))
        p_d = float(probs.get("decoy", 0.0))
        ch = c.get("choice")
        return {
            "ok": True,
            "model": c.get("model"),
            "latency_ms": c.get("latency_ms"),
            "choice": ch,
            "is_target": bool(ch == "target" and p_t >= float(target_thresh)),
            "is_decoy": bool(ch == "decoy" or p_d >= 0.45),
            "p_target": round(p_t, 4),
            "p_decoy": round(p_d, 4),
            "probabilities": probs,
        }
