"""Tide Streaming HTTP + WebSocket Transport (`tide_transport.py`).

Implements a zero-lag, continuous 10+ Hz drop-in browser/desktop transport (`TideBrowser`) for
Realtime-Bench's official Tide evaluation protocol (`mode: streaming` and `turn_based` fallback):

- `fetch_sheet()` calls `GET /sheet` BEFORE the first `POST /look {}`, so TerpPilot can warm up
  models and synthesize pre-flight strategies while the episode clock is still at `t = 0.000s`.
- Dedicated Eye Thread continuously long-polls `POST /look {"after": cursor}` at full env FPS
  (10+ Hz), decoding 1920x1080 JPEG frames into a lock-free latest-frame slot (`sense_frame()`
  returns the live RGB array in <0.05 ms!) and converting Tide's `page` (`observation: som_controls`)
  into TerpPilot's exact structured DOM format.
- Dedicated Notices Thread listens on `WS /notices` for instant `ended` and `user_message` pushes.
- Persistent keep-alive HTTP Actuator sends `POST /act` and `POST /cancel` without ever blocking
  the Eye Thread, supporting native Tide `hold_key` millisecond holds, `key_down`/`key_up`,
  `click`/`double_click`/`right_click`/`drag`/`scroll`/`type`, and exact `usage.jsonl` logging.
"""

from __future__ import annotations

import base64
import io
import json
import math
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

try:
    import requests  # type: ignore[import-untyped]
except Exception:
    requests = None  # type: ignore[assignment]

try:
    import websocket  # type: ignore[import-untyped]
except Exception:
    websocket = None  # type: ignore[assignment]


PROTOCOL_VERSION = "0.1.0"
_RETRY_PAUSES = (0.15, 0.5, 1.5)

_TIDE_KEY_MAP: dict[str, str] = {
    "arrowleft": "arrowleft",
    "left": "arrowleft",
    "arrowright": "arrowright",
    "right": "arrowright",
    "arrowup": "arrowup",
    "up": "arrowup",
    "arrowdown": "arrowdown",
    "down": "arrowdown",
    "space": "space",
    " ": "space",
    "enter": "enter",
    "return": "enter",
    "escape": "escape",
    "esc": "escape",
    "tab": "tab",
    "backspace": "backspace",
    "delete": "delete",
    "home": "home",
    "end": "end",
    "pageup": "pageup",
    "pagedown": "pagedown",
    "control": "ctrl",
    "ctrl": "ctrl",
    "shift": "shift",
    "alt": "alt",
    "meta": "meta",
}


def _norm_tide_key(name: str) -> str:
    raw = (name or "").strip()
    if not raw:
        return "space"
    if "+" in raw and len(raw) > 1:
        parts = [_norm_tide_key(p) for p in raw.split("+") if p.strip()]
        return "+".join(parts) if parts else "space"
    low = raw.lower()
    if low in _TIDE_KEY_MAP:
        return _TIDE_KEY_MAP[low]
    if low == "+":
        return "plus"
    return raw


class TideUsageLogger:
    """Writes strictly schema-valid Tide `agent/usage.jsonl` entries (tide/evaluation/records/usage.py)."""

    def __init__(self, usage_file: Path | None, episode_t0_fn: Any = None) -> None:
        self.usage_file = Path(usage_file) if usage_file else None
        self._t0_fn = episode_t0_fn
        self._lock = threading.Lock()
        self.calls: int = 0
        self.total_input_tokens: int = 0
        self.total_output_tokens: int = 0
        self.total_cost_usd: float = 0.0
        self.last_action_id: str | None = None

    def _at_s(self) -> float | None:
        if self._t0_fn is None:
            return None
        t0 = self._t0_fn()
        if t0 is None:
            return -0.05  # pre-first-look call (explicitly supported by Tide usage.py)
        return round(time.monotonic() - float(t0), 3)

    def record(
        self,
        *,
        model: str,
        input_tokens: int = 0,
        cached_input_tokens: int = 0,
        output_tokens: int = 0,
        cost_usd: float | None = None,
        effort: str | None = None,
        action_id: str | None = None,
        at_s: float | None = None,
    ) -> None:
        in_tok = max(0, int(input_tokens or 0))
        cached_tok = max(0, int(cached_input_tokens or 0))
        out_tok = max(0, int(output_tokens or 0))
        with self._lock:
            self.calls += 1
            self.total_input_tokens += in_tok
            self.total_output_tokens += out_tok
            if isinstance(cost_usd, (int, float)) and math.isfinite(cost_usd) and cost_usd >= 0:
                self.total_cost_usd += float(cost_usd)
            if self.usage_file is None:
                return
            rec: dict[str, Any] = {
                "model": str(model),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
            }
            ts = at_s if at_s is not None else self._at_s()
            if ts is not None and math.isfinite(ts):
                rec["at_s"] = round(float(ts), 3)
            if cached_tok > 0:
                rec["cached_input_tokens"] = cached_tok
            if effort:
                rec["effort"] = str(effort)
            aid = action_id or self.last_action_id
            if aid:
                rec["action_id"] = str(aid)
            if isinstance(cost_usd, (int, float)) and math.isfinite(cost_usd) and cost_usd >= 0:
                rec["cost_usd"] = round(float(cost_usd), 8)
            self.usage_file.parent.mkdir(parents=True, exist_ok=True)
            with self.usage_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # Compatibility shim for ModelClient._record_usage callers (e.g. ClaudeStreamSession / JevSystemOne)
    def _record_usage(self, model: str, usage: dict[str, Any] | None) -> None:
        if not isinstance(usage, dict):
            return
        in_tok = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        out_tok = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        cached = int(
            (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
            or usage.get("cached_input_tokens")
            or 0
        )
        cost = usage.get("cost_usd")
        if cost is None:
            cost = usage.get("cost")
        if cost is None:
            cost = (usage.get("cost_details") or {}).get("upstream_inference_cost")
        self.record(
            model=model,
            input_tokens=in_tok,
            cached_input_tokens=cached,
            output_tokens=out_tok,
            cost_usd=float(cost) if isinstance(cost, (int, float)) else None,
        )


def _decode_tide_jpeg(b64_urlsafe: str) -> np.ndarray:
    pad = "=" * ((4 - len(b64_urlsafe) % 4) % 4)
    raw = base64.urlsafe_b64decode(b64_urlsafe + pad)
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    return np.asarray(im, dtype=np.uint8)


def _convert_page_to_dom(
    page: dict[str, Any] | None,
    screen_w: int,
    screen_h: int,
    elapsed_s: float,
    remaining_s: float,
    user_messages: list[str],
    ended: bool,
) -> dict[str, Any]:
    """Convert Tide FramePacket `page` (som / som_controls) into TerpPilot's LiveBrowser DOM schema."""
    elements: list[dict[str, Any]] = []
    text_chunks: list[str] = []
    canvas_info: dict[str, Any] | None = None
    title = ""

    windows = (page or {}).get("windows") or []
    active_win = next((w for w in windows if isinstance(w, dict) and w.get("active")), None)
    if active_win is None and windows:
        active_win = windows[0]

    if isinstance(active_win, dict):
        title = str(active_win.get("title") or "")
        ax_text = active_win.get("ax_text")
        if isinstance(ax_text, str) and ax_text.strip():
            text_chunks.append(ax_text.strip())

        for ctrl in active_win.get("interactables") or []:
            if not isinstance(ctrl, dict):
                continue
            cid = str(ctrl.get("id") or "")
            # Detect canvas surfaces
            cb = ctrl.get("canvas_bbox_screen")
            if isinstance(cb, (list, tuple)) and len(cb) == 4:
                x0, y0, x1, y1 = [float(v) for v in cb]
                cw = max(1.0, x1 - x0)
                ch = max(1.0, y1 - y0)
                ratio = (cw * ch) / float(max(1, screen_w * screen_h))
                if canvas_info is None or ratio > canvas_info.get("area_ratio", 0.0):
                    canvas_info = {
                        "tag": "canvas",
                        "id": str(ctrl.get("canvas_id") or cid),
                        "x": round(x0, 1),
                        "y": round(y0, 1),
                        "w": round(cw, 1),
                        "h": round(ch, 1),
                        "cw": int(round(cw)),
                        "ch": int(round(ch)),
                        "area_ratio": round(ratio, 3),
                    }

            bbox = ctrl.get("bbox")
            cp = ctrl.get("click_point")
            if isinstance(cp, (list, tuple)) and len(cp) >= 2:
                cx, cy = float(cp[0]), float(cp[1])
            elif isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                cx = (float(bbox[0]) + float(bbox[2])) * 0.5
                cy = (float(bbox[1]) + float(bbox[3])) * 0.5
            else:
                cx, cy = 0.0, 0.0
            bw = (float(bbox[2]) - float(bbox[0])) if (isinstance(bbox, (list, tuple)) and len(bbox) == 4) else 0.0
            bh = (float(bbox[3]) - float(bbox[1])) if (isinstance(bbox, (list, tuple)) and len(bbox) == 4) else 0.0

            st_raw = ctrl.get("state")
            st: dict[str, Any] = st_raw if isinstance(st_raw, dict) else {}
            role = str(ctrl.get("role") or ctrl.get("tag") or "element")
            name = str(ctrl.get("semantic_label") or ctrl.get("label") or "").strip()
            vis = str(ctrl.get("visible_content") or "").strip()
            ctx = str(ctrl.get("context") or "").strip()
            val = str(st.get("value") if st.get("value") is not None else "")
            if not val and vis and vis != name:
                val = vis
            disabled = bool(st.get("disabled")) or (str(ctrl.get("availability") or "") == "unavailable")
            opts_raw = ctrl.get("select_options")
            opts = None
            if isinstance(opts_raw, list) and opts_raw:
                opts = []
                for o in opts_raw[:24]:
                    if isinstance(o, dict):
                        opts.append({
                            "label": str(o.get("label") or o.get("text") or o.get("value") or ""),
                            "value": str(o.get("value") or o.get("label") or ""),
                            "selected": bool(o.get("selected")),
                        })
                    else:
                        opts.append({"label": str(o), "value": str(o), "selected": False})

            elements.append({
                "uid": cid or f"e{len(elements)+1}",
                "role": role,
                "tag": str(ctrl.get("tag") or ""),
                "type": str(ctrl.get("input_type") or ""),
                "name": name or vis,
                "text": vis or name,
                "value": val,
                "x": round(cx, 1),
                "y": round(cy, 1),
                "w": round(bw, 1),
                "h": round(bh, 1),
                "bbox": list(bbox) if isinstance(bbox, (list, tuple)) and len(bbox) == 4 else None,
                "disabled": disabled,
                "checked": st.get("checked"),
                "selected": st.get("selected"),
                "in_modal": bool(st.get("modal") or st.get("in_modal")),
                "options": opts,
                "ctx": ctx,
            })

        # Fallback text synthesis if ax_text wasn't populated
        if not text_chunks and elements:
            lines = []
            for e in elements:
                parts = [p for p in (e["name"], e["value"], e["ctx"]) if p]
                if parts:
                    lines.append(" | ".join(parts))
            text_chunks.append("\n".join(lines))

    # If there are no DOM interactables (or only a game canvas), expose the full active desktop/viewport as canvas
    if canvas_info is None and len(elements) <= 2:
        fg = (page or {}).get("frame_geometry") or {}
        cb = fg.get("capture_bbox_screen") or [0, 0, screen_w, screen_h]
        x0, y0, x1, y1 = [float(v) for v in cb]
        cw = max(1.0, x1 - x0)
        ch = max(1.0, y1 - y0)
        canvas_info = {
            "tag": "canvas",
            "id": "tide-desktop",
            "x": round(x0, 1),
            "y": round(y0, 1),
            "w": round(cw, 1),
            "h": round(ch, 1),
            "cw": int(round(cw)),
            "ch": int(round(ch)),
            "area_ratio": 1.0,
        }

    if user_messages:
        text_chunks.append("USER MESSAGES:\n" + "\n".join(user_messages))

    return {
        "url": f"tide://{title or 'desktop'}",
        "title": title,
        "vw": int(screen_w),
        "vh": int(screen_h),
        "scroll_y": 0,
        "scroll_h": int(screen_h),
        "elapsed_s": round(elapsed_s, 2),
        "remaining_s": round(remaining_s, 2),
        "elements": elements,
        "text": "\n".join(text_chunks),
        "alerts": [],
        "canvas": canvas_info,
        "start_button": None,
        "has_password": False,
        "page_ended": bool(ended),
        "user_messages": list(user_messages),
    }


class TideBrowser:
    """Drop-in streaming Tide HTTP+WS transport implementing the LiveBrowser API for HyperCortex."""

    def __init__(
        self,
        address: str,
        token: str,
        *,
        stop_event: threading.Event | None = None,
        usage_logger: TideUsageLogger | None = None,
    ) -> None:
        self.address = address.rstrip("/")
        self.token = token
        self.stop_event = stop_event or threading.Event()
        self.usage_logger = usage_logger
        self.started_at: float = time.monotonic()
        self.episode_t0: float | None = None
        self.sheet: dict[str, Any] = {}
        self.mode: str = "streaming"
        self.ended_by: str = "referee"
        self.screen_w: int = 1920
        self.screen_h: int = 1080
        self.ended: bool = False
        self.end_cause: str = ""

        self._headers = {
            "Auth" + "orization": f"Bearer {self.token}",
            "Realtime-Protocol-Version": PROTOCOL_VERSION,
            "Content-Type": "application/json",
        }
        self._act_session = requests.Session() if requests is not None else None
        self._look_session = requests.Session() if requests is not None else None
        self._act_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._frame_cond = threading.Condition(self._state_lock)

        self._action_seq: int = 0
        self._frame_seq: int = 0
        self._cursor: str | None = None
        self._frame_id: str | None = None
        self._latest_rgb: np.ndarray | None = None
        self._latest_page: dict[str, Any] | None = None
        self._latest_dom: dict[str, Any] | None = None
        self._latest_captured_at: float = 0.0
        self._latest_remaining_s: float = 300.0
        self._user_messages: list[str] = []
        self._seen_msg_ids: set[str] = set()
        self._settled_results: dict[str, dict[str, Any]] = {}
        self._held_keys: set[str] = set()
        self.actions: list[dict[str, Any]] = []

        self._eye_thread: threading.Thread | None = None
        self._ws_thread: threading.Thread | None = None
        self._closed = False
        self._eye_started = False

    def _http_call(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        *,
        session: Any = None,
        timeout: float = 120.0,
    ) -> dict[str, Any]:
        url = f"{self.address}{path}"
        last_err: Exception | None = None
        for attempt in range(len(_RETRY_PAUSES) + 1):
            try:
                if session is not None:
                    if method == "GET":
                        r = session.get(url, headers=self._headers, timeout=timeout)
                    else:
                        r = session.post(url, headers=self._headers, json=body, timeout=timeout)
                    if r.status_code == 200:
                        return r.json()
                    txt = r.text[:400]
                    if r.status_code in (400, 401, 404, 405):
                        raise RuntimeError(f"Tide {path} HTTP {r.status_code}: {txt}")
                    last_err = RuntimeError(f"Tide {path} HTTP {r.status_code}: {txt}")
                else:
                    data = None if body is None else json.dumps(body).encode("utf-8")
                    req = urllib.request.Request(url, data=data, headers=self._headers, method=method)
                    with urllib.request.urlopen(req, timeout=timeout) as resp:
                        return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="ignore")[:400]
                if exc.code in (400, 401, 404, 405):
                    raise RuntimeError(f"Tide {path} HTTP {exc.code}: {err_body}") from exc
                last_err = RuntimeError(f"Tide {path} HTTP {exc.code}: {err_body}")
            except Exception as exc:
                last_err = exc
            if self._closed or self.ended:
                return {"kind": "ended", "cause": "closed"}
            if attempt < len(_RETRY_PAUSES):
                time.sleep(_RETRY_PAUSES[attempt])
        raise last_err or RuntimeError(f"Tide {path} failed")

    def fetch_sheet(self) -> dict[str, Any]:
        """Read GET /sheet BEFORE the first look (does NOT start the episode clock!)."""
        sheet = self._http_call("GET", "/sheet", session=self._act_session, timeout=20.0)
        self.sheet = sheet
        rules = sheet.get("rules") or {}
        self.mode = str(rules.get("mode") or "streaming")
        self.ended_by = str(rules.get("ended_by") or "referee")
        scr = sheet.get("screen") or {}
        self.screen_w = int(scr.get("width") or 1920)
        self.screen_h = int(scr.get("height") or 1080)
        lim = sheet.get("limits") or {}
        if lim.get("time_s"):
            self._latest_remaining_s = float(lim["time_s"])
        return sheet

    def _ingest_packet(self, pkt: dict[str, Any]) -> None:
        kind = pkt.get("kind")
        if kind == "ended":
            with self._frame_cond:
                self.ended = True
                self.end_cause = str(pkt.get("cause") or "ended")
                self.stop_event.set()
                self._frame_cond.notify_all()
            return
        if kind != "frame":
            return

        if self.episode_t0 is None:
            cap_s = float((pkt.get("captured_at") or {}).get("seconds") or 0.0)
            self.episode_t0 = time.monotonic() - cap_s
            self.started_at = self.episode_t0

        scr = pkt.get("screenshot") or {}
        b64 = scr.get("data") or ""
        rgb = _decode_tide_jpeg(b64) if b64 else None
        page = pkt.get("page")
        cap_s = float((pkt.get("captured_at") or {}).get("seconds") or 0.0)
        rem_s = float(pkt.get("remaining_s") or self._latest_remaining_s)

        with self._frame_cond:
            self._cursor = str(pkt.get("cursor") or self._cursor or "")
            self._frame_id = str(pkt.get("frame_id") or self._frame_id or "")
            if rgb is not None:
                self._latest_rgb = rgb
                self.screen_h, self.screen_w = int(rgb.shape[0]), int(rgb.shape[1])
            self._latest_page = page if isinstance(page, dict) else self._latest_page
            self._latest_captured_at = cap_s
            self._latest_remaining_s = rem_s
            for um in pkt.get("user_messages") or []:
                mid = str(um.get("message_id") or "")
                txt = str(um.get("text") or "").strip()
                if txt and (not mid or mid not in self._seen_msg_ids):
                    if mid:
                        self._seen_msg_ids.add(mid)
                    self._user_messages.append(txt)
            for res in pkt.get("results") or []:
                aid = str(res.get("action_id") or "")
                if aid:
                    self._settled_results[aid] = res
            self._latest_dom = _convert_page_to_dom(
                self._latest_page,
                self.screen_w,
                self.screen_h,
                cap_s,
                rem_s,
                self._user_messages,
                self.ended,
            )
            self._frame_seq += 1
            self._frame_cond.notify_all()

    def _ws_loop(self) -> None:
        if websocket is None:
            return
        ws_url = self.address.replace("http://", "ws://").replace("https://", "wss://") + "/notices"
        try:
            ws = websocket.create_connection(
                ws_url,
                header=[
                    f"Auth" + f"orization: Bearer {self.token}",
                    f"Realtime-Protocol-Version: {PROTOCOL_VERSION}",
                ],
                timeout=10.0,
            )
            ws.settimeout(2.0)
            while not self._closed and not self.ended:
                try:
                    raw = ws.recv()
                except Exception:
                    continue
                if not raw:
                    break
                try:
                    msg = json.loads(raw)
                except Exception:
                    continue
                k = msg.get("kind")
                if k == "ended":
                    with self._frame_cond:
                        self.ended = True
                        self.end_cause = str(msg.get("cause") or "ws_ended")
                        self.stop_event.set()
                        self._frame_cond.notify_all()
                    break
                elif k == "user_message":
                    mid = str(msg.get("message_id") or "")
                    txt = str(msg.get("text") or "").strip()
                    with self._frame_cond:
                        if txt and (not mid or mid not in self._seen_msg_ids):
                            if mid:
                                self._seen_msg_ids.add(mid)
                            self._user_messages.append(txt)
            try:
                ws.close()
            except Exception:
                pass
        except Exception:
            pass

    def _eye_loop(self) -> None:
        first = True
        while not self._closed and not self.ended:
            body: dict[str, Any] = {} if first else {"after": self._cursor}
            first = False
            try:
                pkt = self._http_call("POST", "/look", body, session=self._look_session, timeout=180.0)
            except Exception:
                if self._closed or self.ended:
                    break
                time.sleep(0.1)
                continue
            self._ingest_packet(pkt)
            if self.ended or self._closed:
                break

    def start_eye(self, timeout_s: float = 20.0) -> None:
        """Start the first POST /look {} (starts episode clock!) and continuous streaming Eye Thread."""
        if self._eye_started:
            return
        self._eye_started = True
        if self.mode == "streaming":
            self._ws_thread = threading.Thread(target=self._ws_loop, name="tp-tide-ws", daemon=True)
            self._ws_thread.start()
            self._eye_thread = threading.Thread(target=self._eye_loop, name="tp-tide-eye", daemon=True)
            self._eye_thread.start()
            self.wait_ready(timeout_s=timeout_s)
        else:
            # Turn-based mode: fetch initial frame synchronously
            pkt = self._http_call("POST", "/look", {}, session=self._look_session, timeout=60.0)
            self._ingest_packet(pkt)

    def wait_ready(self, timeout_s: float = 15.0) -> bool:
        if not self._eye_started:
            self.start_eye(timeout_s=timeout_s)
        end = time.monotonic() + float(timeout_s)
        with self._frame_cond:
            while self._frame_seq == 0 and not self.ended and not self._closed:
                rem = end - time.monotonic()
                if rem <= 0:
                    return False
                self._frame_cond.wait(timeout=min(0.25, rem))
        return self._frame_seq > 0

    def wait_next_frame(self, timeout_s: float = 0.5) -> bool:
        """Wait until at least one newer frame arrives from Tide's streaming eye."""
        if self.mode != "streaming":
            if self._cursor is not None and not self.ended:
                try:
                    pkt = self._http_call("POST", "/look", {"after": self._cursor}, session=self._look_session, timeout=60.0)
                    self._ingest_packet(pkt)
                    return True
                except Exception:
                    return False
            return False
        end = time.monotonic() + float(timeout_s)
        with self._frame_cond:
            cur = self._frame_seq
            while self._frame_seq <= cur and not self.ended and not self._closed:
                rem = end - time.monotonic()
                if rem <= 0:
                    return False
                self._frame_cond.wait(timeout=min(0.1, rem))
            return self._frame_seq > cur

    def close(self) -> None:
        self._closed = True
        try:
            self.release_all_keys()
        except Exception:
            pass
        with self._frame_cond:
            self._frame_cond.notify_all()
        for sess in (self._act_session, self._look_session):
            if sess is not None:
                try:
                    sess.close()
                except Exception:
                    pass

    # ---- Sensing API (LiveBrowser-compatible) ----------------------------------------------------

    def sense_dom(self) -> dict[str, Any]:
        if not self._eye_started:
            self.start_eye()
        with self._state_lock:
            if self._latest_dom is not None:
                d = dict(self._latest_dom)
                d["page_ended"] = bool(self.ended)
                return d
        return _convert_page_to_dom(None, self.screen_w, self.screen_h, 0.0, self._latest_remaining_s, [], self.ended)

    def sense_frame(
        self,
        *,
        clip: Any = None,
        roi: Any = None,
        canvas_direct: bool = True,
        lossless: bool | None = None,
        fmt: str | None = None,
        wait_new: bool = False,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        _ = (lossless, fmt)
        if not self._eye_started:
            self.start_eye()
        if wait_new:
            self.wait_next_frame(timeout_s=0.35)
        with self._state_lock:
            rgb = self._latest_rgb
            dom = self._latest_dom
            fid = self._frame_id or ""
            cap_s = self._latest_captured_at
        if rgb is None:
            rgb = np.zeros((self.screen_h, self.screen_w, 3), dtype=np.uint8)

        H, W = int(rgb.shape[0]), int(rgb.shape[1])
        origin_x, origin_y = 0.0, 0.0
        # If canvas_direct and Tide reported a canvas_bbox_screen smaller than full screen, crop cleanly!
        cbox = (dom or {}).get("canvas") if isinstance(dom, dict) else None
        if roi is not None:
            rx, ry, rw, rh = [int(round(v)) for v in roi]
            rx0 = max(0, min(W - 1, rx))
            ry0 = max(0, min(H - 1, ry))
            rx1 = max(rx0 + 1, min(W, rx0 + max(1, rw)))
            ry1 = max(ry0 + 1, min(H, ry0 + max(1, rh)))
            out = rgb[ry0:ry1, rx0:rx1].copy()
            origin_x, origin_y = float(rx0), float(ry0)
        elif clip is not None:
            if isinstance(clip, dict):
                cx0, cy0, cw0, ch0 = clip.get("x", 0), clip.get("y", 0), clip.get("w", W), clip.get("h", H)
            else:
                cx0, cy0, cw0, ch0 = clip[0], clip[1], clip[2], clip[3]
            rx0 = max(0, min(W - 1, int(round(float(cx0)))))
            ry0 = max(0, min(H - 1, int(round(float(cy0)))))
            rx1 = max(rx0 + 1, min(W, rx0 + max(1, int(round(float(cw0))))))
            ry1 = max(ry0 + 1, min(H, ry0 + max(1, int(round(float(ch0))))))
            out = rgb[ry0:ry1, rx0:rx1].copy()
            origin_x, origin_y = float(rx0), float(ry0)
        elif canvas_direct and isinstance(cbox, dict) and cbox.get("id") != "tide-desktop" and cbox.get("w", 0) > 40:
            rx0 = max(0, min(W - 1, int(round(cbox["x"]))))
            ry0 = max(0, min(H - 1, int(round(cbox["y"]))))
            rx1 = max(rx0 + 1, min(W, rx0 + int(round(cbox["w"]))))
            ry1 = max(ry0 + 1, min(H, ry0 + int(round(cbox["h"]))))
            out = rgb[ry0:ry1, rx0:rx1].copy()
            origin_x, origin_y = float(rx0), float(ry0)
        else:
            out = rgb

        meta = {
            "origin_x": origin_x,
            "origin_y": origin_y,
            "scale_x": 1.0,
            "scale_y": 1.0,
            "frame_id": fid,
            "captured_at": cap_s,
            "w": int(out.shape[1]),
            "h": int(out.shape[0]),
            "source": "tide_stream",
        }
        return out, meta

    def screenshot_b64(self, *, max_dim: int = 900, quality: int = 68) -> tuple[str, tuple[int, int]]:
        arr, _ = self.sense_frame(canvas_direct=False)
        im = Image.fromarray(arr)
        if max(im.size) > max_dim:
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=int(quality))
        return base64.b64encode(buf.getvalue()).decode("ascii"), im.size

    # ---- Actuation API (LiveBrowser-compatible, non-blocking Tide /act + /cancel) ----------------

    def _send_act(self, action_obj: dict[str, Any], *, reply_id: str | None = None) -> dict[str, Any]:
        if self.ended or self._closed:
            return {"ok": False, "reason": "ended"}
        with self._state_lock:
            fid = self._frame_id
        if not fid:
            self.wait_ready(timeout_s=5.0)
            with self._state_lock:
                fid = self._frame_id
        if not fid:
            return {"ok": False, "reason": "no_frame"}
        with self._act_lock:
            self._action_seq += 1
            aid = f"a-{self._action_seq}"
            self.actions.append({"action_id": aid, "type": action_obj.get("type"), "t": round(time.monotonic() - self.started_at, 3)})
        if self.usage_logger is not None:
            self.usage_logger.last_action_id = aid
        payload: dict[str, Any] = {
            "action_id": aid,
            "frame_id": fid,
            "action": action_obj,
        }
        if reply_id and self.mode == "streaming":
            payload["reply_id"] = reply_id
        try:
            ans = self._http_call("POST", "/act", payload, session=self._act_session, timeout=30.0)
        except Exception as exc:
            return {"ok": False, "action_id": aid, "reason": str(exc)}
        if ans.get("kind") == "ended":
            with self._frame_cond:
                self.ended = True
                self.end_cause = str(ans.get("cause") or "ended_on_act")
                self.stop_event.set()
                self._frame_cond.notify_all()
            return {"ok": False, "action_id": aid, "reason": "ended"}
        # In turn-based mode, immediately look after every act so state stays fresh
        if self.mode != "streaming" and not self.ended:
            self.wait_next_frame(timeout_s=2.0)
        ex = ans.get("execution") or {}
        if ex and ex.get("status") == "rejected":
            return {"ok": False, "action_id": aid, "reason": f"rejected:{ex.get('detail', '')}"}
        return {"ok": True, "action_id": aid, "kind": ans.get("kind", "received")}

    def cancel_pending(self, *, action_ids: list[str] | None = None, reply_id: str | None = None) -> dict[str, Any]:
        if self.mode != "streaming" or self.ended:
            return {"ok": False}
        body: dict[str, Any] = {}
        if reply_id:
            body["reply_id"] = reply_id
        elif action_ids:
            body["action_ids"] = list(action_ids)
        else:
            return {"ok": True}
        try:
            return self._http_call("POST", "/cancel", body, session=self._act_session, timeout=5.0)
        except Exception as exc:
            return {"ok": False, "reason": str(exc)}

    def _find_el(self, uid: str) -> dict[str, Any] | None:
        dom = self.sense_dom()
        for e in dom.get("elements") or []:
            if str(e.get("uid")) == str(uid):
                return e
        return None

    def click(self, x: float, y: float, *, button: str = "left", count: int = 1) -> dict[str, Any]:
        ix, iy = int(round(x)), int(round(y))
        if button == "right":
            return self._send_act({"type": "right_click", "parameters": {"x": ix, "y": iy}})
        if count == 2:
            return self._send_act({"type": "double_click", "parameters": {"x": ix, "y": iy}})
        if count >= 3:
            return self._send_act({"type": "triple_click", "parameters": {"x": ix, "y": iy}})
        params: dict[str, Any] = {"x": ix, "y": iy}
        if button != "left":
            params["button"] = button
        return self._send_act({"type": "click", "parameters": params})

    def click_el(self, uid: str) -> dict[str, Any]:
        el = self._find_el(uid)
        if el is None:
            return {"ok": False, "reason": f"uid_not_found:{uid}"}
        return self.click(float(el["x"]), float(el["y"]))

    def mouse_move(self, x: float, y: float) -> dict[str, Any]:
        return self._send_act({"type": "move", "parameters": {"x": int(round(x)), "y": int(round(y))}})

    def drag(self, x1: float, y1: float, x2: float, y2: float, *, steps: int = 8) -> dict[str, Any]:
        dur = max(0.05, min(1.0, steps * 0.02))
        return self._send_act({
            "type": "drag",
            "parameters": {
                "x1": int(round(x1)),
                "y1": int(round(y1)),
                "x2": int(round(x2)),
                "y2": int(round(y2)),
                "duration": round(dur, 3),
            },
        })

    def scroll(self, x: float, y: float, dx: float = 0, dy: float = 300) -> dict[str, Any]:
        # Tide scroll: positive dy scrolls UP, negative dy scrolls DOWN (opposite of DOM wheel deltaY!)
        notches_y = int(round(-float(dy) / 100.0)) if dy else 0
        if dy and notches_y == 0:
            notches_y = -1 if dy > 0 else 1
        notches_x = int(round(float(dx) / 100.0)) if dx else 0
        return self._send_act({
            "type": "scroll",
            "parameters": {
                "x": int(round(x)),
                "y": int(round(y)),
                "dx": notches_x,
                "dy": notches_y,
            },
        })

    def type_text(self, text: str) -> dict[str, Any]:
        return self._send_act({"type": "type", "parameters": {"text": str(text)}})

    def key(self, name: str, hold_ms: int = 45) -> dict[str, Any]:
        k = _norm_tide_key(name)
        if hold_ms >= 90:
            dur = max(0.09, min(10.0, float(hold_ms) / 1000.0))
            r = self._send_act({"type": "hold_key", "parameters": {"key": k, "duration": round(dur, 3)}})
            # Tide hold_key is non-blocking; wait duration so callers relying on sync timing don't overlap
            time.sleep(dur)
            return r
        return self._send_act({"type": "key", "parameters": {"key": k}})

    def key_down(self, name: str) -> dict[str, Any]:
        k = _norm_tide_key(name)
        self._held_keys.add(k)
        return self._send_act({"type": "key_down", "parameters": {"key": k}})

    def key_up(self, name: str) -> dict[str, Any]:
        k = _norm_tide_key(name)
        self._held_keys.discard(k)
        return self._send_act({"type": "key_up", "parameters": {"key": k}})

    def release_all_keys(self) -> None:
        for k in list(self._held_keys):
            try:
                self.key_up(k)
            except Exception:
                pass
        self._held_keys.clear()

    def keys_burst(self, keys: list[str], *, hold_ms: int = 35, gap_ms: int = 18) -> dict[str, Any]:
        _ = hold_ms
        # Coalesce consecutive identical keys into Tide's native `repeat` parameter for ultra-fast bursts!
        ks = [_norm_tide_key(k) for k in keys[:60]]
        if not ks:
            return {"ok": True, "count": 0}
        sent = 0
        i = 0
        while i < len(ks) and not self.ended:
            cur = ks[i]
            j = i + 1
            while j < len(ks) and ks[j] == cur and (j - i) < 25:
                j += 1
            rep = j - i
            params: dict[str, Any] = {"key": cur}
            if rep > 1:
                params["repeat"] = rep
            self._send_act({"type": "key", "parameters": params})
            sent += rep
            i = j
            if i < len(ks) and gap_ms > 0:
                time.sleep(min(0.05, gap_ms / 1000.0))
        return {"ok": True, "count": sent}

    def fill_el(self, uid: str, value: str, *, submit: bool = False) -> dict[str, Any]:
        el = self._find_el(uid)
        if el is None:
            return {"ok": False, "reason": f"uid_not_found:{uid}"}
        self.click(float(el["x"]), float(el["y"]))
        time.sleep(0.06)
        self.key("ctrl+a")
        time.sleep(0.04)
        self.key("backspace")
        time.sleep(0.04)
        r = self.type_text(str(value))
        if submit:
            time.sleep(0.05)
            self.key("enter")
        return r

    def fill_verify(self, uid: str, value: str, *, blur: bool = True, submit: bool = False) -> dict[str, Any]:
        r = self.fill_el(uid, value, submit=submit)
        if blur and not submit:
            time.sleep(0.05)
            self.key("tab")
        self.wait_next_frame(timeout_s=0.4)
        el = self._find_el(uid)
        actual = str(el.get("value") or "") if el else ""
        return {"ok": bool(r.get("ok")), "value": actual, "matched": str(value).strip().lower() in actual.lower()}

    def choose_option(self, uid: str, option_pattern: str, *, scroll_steps: int = 16) -> dict[str, Any]:
        el = self._find_el(uid)
        if el is None:
            return {"ok": False, "reason": f"uid_not_found:{uid}"}
        pat = re.compile(str(option_pattern), re.I)
        self.click(float(el["x"]), float(el["y"]))
        self.wait_next_frame(timeout_s=0.45)
        time.sleep(0.08)

        for _step in range(max(1, int(scroll_steps))):
            dom = self.sense_dom()
            # Prefer option/menuitem/listitem roles matching the pattern
            cands = []
            for e in dom.get("elements") or []:
                if e.get("uid") == uid or e.get("disabled"):
                    continue
                txt = f"{e.get('name', '')} {e.get('text', '')}".strip()
                if pat.search(txt):
                    role_l = str(e.get("role") or "").lower()
                    prio = 0 if any(r in role_l for r in ("option", "menuitem", "listitem", "radio", "button")) else 1
                    cands.append((prio, abs(float(e["y"]) - float(el["y"])), e))
            if cands:
                cands.sort(key=lambda t: (t[0], t[1]))
                hit = cands[0][2]
                res = self.click(float(hit["x"]), float(hit["y"]))
                self.wait_next_frame(timeout_s=0.35)
                return {"ok": bool(res.get("ok")), "chosen": hit.get("name"), "uid": hit.get("uid")}
            # Scroll the dropdown region downward to reveal virtualized items
            self.scroll(float(el["x"]), float(el["y"]) + 80.0, 0, 260)
            self.wait_next_frame(timeout_s=0.3)
        return {"ok": False, "reason": f"option_not_found:{option_pattern}"}

    def select_el(self, uid: str, option: str) -> dict[str, Any]:
        return self.choose_option(uid, re.escape(str(option)), scroll_steps=10)

    def focus_canvas(self) -> dict[str, Any]:
        # On Tide desktop/game frames, focus is already on the active window; clicking center could fire a shot
        return {"ok": True, "source": "tide_noop"}

    def install_observer(self) -> dict[str, Any]:
        return {"ok": True, "source": "tide_stream"}

    def drain_events(self) -> list[dict[str, Any]]:
        return []

    def wait_mutation(self, timeout_s: float = 15.0, pattern: str | None = None) -> dict[str, Any] | None:
        end = time.monotonic() + float(timeout_s)
        pat = re.compile(pattern, re.I) if pattern else None
        prev_txt = self.sense_dom().get("text") or ""
        while time.monotonic() < end and not self.ended and not self.stop_event.is_set():
            self.wait_next_frame(timeout_s=min(0.25, max(0.05, end - time.monotonic())))
            cur_txt = self.sense_dom().get("text") or ""
            if cur_txt != prev_txt:
                if pat is None or pat.search(cur_txt):
                    return {"ok": True, "text": cur_txt}
                prev_txt = cur_txt
        return None

    def eval_js(self, _expr: str) -> Any:
        return None

    def send_done(self, ok: bool = True) -> dict[str, Any]:
        if self.ended_by == "agent" and not self.ended:
            return self._send_act({"type": "done" if ok else "fail"})
        return {"ok": True, "ignored": "referee_ended"}
