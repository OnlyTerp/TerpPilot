"""Zero-dependency Chrome DevTools Protocol (CDP) perception and action adapter for HybridActor.

Connects strictly to loopback (127.0.0.1) Chrome/Edge DevTools endpoints over a minimal
RFC 6455 stdlib WebSocket client — no third-party packages required.

Provides:
- Live DOM + runtime Shadow DOM (el.shadowRoot) + Tailwind/div-card + modal + canvas sensing
- Real PNG screenshot capture for visual grounding and verification
- Real CDP mouse/text/navigation execution wrapped inside TerpPilot's guard, journal, and yes kernel
- Disposable headless Chrome launcher for isolated testing without touching the user's browser
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from typing import Any
import urllib.request
from urllib.parse import urlsplit

import hybrid_sense
from hybrid_safety import Val
import pilot
from hybrid_safety import Ack, Look, Route as FakeRoute


_WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


class CDPError(RuntimeError):
    """Raised on Chrome DevTools Protocol transport or command errors."""


class _MiniWS:
    """Minimal loopback-only RFC 6455 WebSocket client using Python stdlib sockets."""

    def __init__(self, ws_url: str, timeout: float = 15.0):
        parts = urlsplit(ws_url)
        if parts.scheme != "ws" or (parts.hostname or "").lower() not in _LOOPBACK:
            raise CDPError(f"CDP WebSocket restricted to loopback ws://, got {ws_url!r}")
        host = parts.hostname or "127.0.0.1"
        port = parts.port or 80
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        self._sock = socket.create_connection((host, port), timeout=timeout)
        self._sock.settimeout(timeout)
        self._buf = bytearray()
        self._handshake(host, port, path)

    def _handshake(self, host: str, port: int, path: str):
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        ).encode("ascii")
        self._sock.sendall(req)
        header_end = -1
        while header_end < 0:
            chunk = self._sock.recv(4096)
            if not chunk:
                raise CDPError("WebSocket handshake closed before response")
            self._buf.extend(chunk)
            header_end = self._buf.find(b"\r\n\r\n")
            if len(self._buf) > 65536:
                raise CDPError("WebSocket handshake header too large")
        raw_head = bytes(self._buf[:header_end]).decode("latin-1")
        del self._buf[:header_end + 4]
        if "101" not in raw_head.splitlines()[0]:
            raise CDPError(f"WebSocket upgrade refused: {raw_head.splitlines()[0]}")
        expected = base64.b64encode(hashlib.sha1((key + _WS_GUID).encode("ascii")).digest()).decode("ascii")
        if expected not in raw_head:
            raise CDPError("WebSocket Sec-WebSocket-Accept mismatch")

    def _read_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self._sock.recv(max(4096, n - len(self._buf)))
            if not chunk:
                raise CDPError("WebSocket closed unexpectedly")
            self._buf.extend(chunk)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def send_text(self, text: str):
        payload = text.encode("utf-8")
        mask = os.urandom(4)
        length = len(payload)
        head = bytearray([0x81])
        if length < 126:
            head.append(0x80 | length)
        elif length < 65536:
            head.append(0x80 | 126)
            head.extend(struct.pack("!H", length))
        else:
            head.append(0x80 | 127)
            head.extend(struct.pack("!Q", length))
        head.extend(mask)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
        self._sock.sendall(bytes(head) + masked)

    def _send_pong(self, data: bytes):
        mask = os.urandom(4)
        head = bytearray([0x8A, 0x80 | len(data)]) + bytearray(mask)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
        self._sock.sendall(bytes(head) + masked)

    def recv_text(self) -> str:
        chunks: list[bytes] = []
        while True:
            b1, b2 = self._read_exact(2)
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            mask = self._read_exact(4) if masked else b""
            data = self._read_exact(length)
            if masked:
                data = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
            if opcode == 0x8:
                raise CDPError("WebSocket closed by browser")
            if opcode == 0x9:
                self._send_pong(data)
                continue
            if opcode == 0xA:
                continue
            chunks.append(data)
            if fin:
                return b"".join(chunks).decode("utf-8", errors="replace")

    def close(self):
        try:
            self._sock.close()
        except OSError:
            pass


# Read-only JS snapshot executed inside Chrome: traverses live DOM + open Shadow DOM + cards + modals + canvas.
# Password field values are NEVER read (is_password flag only).
_SENSE_JS = r"""(() => {
  const isVisible = (el) => {
    if (!el || el.nodeType !== 1) return false;
    const st = window.getComputedStyle(el);
    if (!st || st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const controls = [];
  const cards = [];
  const tables = [];
  const overlays = [];
  const visuals = [];
  const lines = [];
  const typed_fields = [];
  let nextId = 1;

  const walk = (root, shadowHost, modalCtx, cardCtx) => {
    const children = root.children || [];
    for (const el of children) {
      const tag = (el.tagName || '').toLowerCase();
      if (tag === 'script' || tag === 'style' || tag === 'noscript') continue;
      if (!isVisible(el)) continue;

      const roleAttr = (el.getAttribute('role') || '').toLowerCase();
      const cls = typeof el.className === 'string' ? el.className : '';
      let myModal = modalCtx;
      let myCard = cardCtx;

      // Modal / overlay banner detection
      const isDialog = tag === 'dialog' && el.open || roleAttr === 'dialog' || roleAttr === 'alertdialog' || el.hasAttribute('data-overlay');
      if (isDialog) {
        const kind = el.getAttribute('data-overlay') || (roleAttr === 'alertdialog' && cls.includes('banner') ? 'banner' : 'modal');
        myModal = {
          id: el.id || ('overlay-' + (overlays.length + 1)),
          title: clean(el.getAttribute('aria-label') || el.getAttribute('data-title') || 'Dialog'),
          kind,
          text: clean(el.innerText || el.textContent).slice(0, 300),
          dismiss_control_id: null,
          confirm_control_id: null,
        };
        overlays.push(myModal);
      }

      // Div-card detection (Tailwind / React non-table cards)
      const isCard = el.hasAttribute('data-card') || roleAttr === 'article' || roleAttr === 'listitem' ||
        cls.split(/\s+/).some(c => c === 'card' || c === 'ticket-card' || c === 'item-card');
      if (isCard) {
        const data = {};
        if (el.dataset) {
          for (const [k, v] of Object.entries(el.dataset)) {
            if (k !== 'card') data[k] = String(v);
          }
        }
        myCard = { data, text: clean(el.innerText || el.textContent).slice(0, 400) };
        cards.push(myCard);
      }

      // Table extraction
      if (tag === 'table') {
        const cols = [];
        const rows = [];
        const trs = el.querySelectorAll('tr');
        trs.forEach((tr) => {
          const ths = tr.querySelectorAll('th');
          if (ths.length && !cols.length) {
            ths.forEach(th => cols.push(clean(th.innerText || th.textContent)));
          } else {
            const tds = tr.querySelectorAll('td');
            if (tds.length) {
              const row = {};
              tds.forEach((td, i) => {
                const col = cols[i] || ('col_' + (i + 1));
                row[col] = clean(td.innerText || td.textContent);
              });
              rows.push(row);
            }
          }
        });
        tables.push({ columns: cols, rows });
      }

      // Canvas visual regions
      if (tag === 'canvas') {
        const r = el.getBoundingClientRect();
        const raw = el.getAttribute('data-regions');
        if (raw) {
          try {
            const regs = JSON.parse(raw);
            regs.forEach((reg, idx) => {
              visuals.push({
                id: String(reg.id || ('vis-' + (idx + 1))),
                label: String(reg.label || ''),
                bbox: [Math.round(r.left + Number(reg.x || 0)), Math.round(r.top + Number(reg.y || 0)), Math.round(Number(reg.w || 20)), Math.round(Number(reg.h || 20))],
                color: String(reg.color || ''),
                confidence: Number(reg.confidence ?? 1.0),
                near: myCard ? myCard.text : '',
              });
            });
          } catch (_) {}
        } else {
          visuals.push({
            id: el.id || ('canvas-' + (visuals.length + 1)),
            label: clean(el.getAttribute('aria-label') || el.id || 'canvas'),
            bbox: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
            color: '',
            confidence: 0.9,
            near: myCard ? myCard.text : '',
          });
        }
      }

      // Interactive controls
      const isCtrl = tag === 'button' || tag === 'a' || tag === 'input' || tag === 'textarea' || tag === 'select' ||
        roleAttr === 'button' || roleAttr === 'link' || roleAttr === 'checkbox' || roleAttr === 'textbox';
      if (isCtrl) {
        const r = el.getBoundingClientRect();
        const itype = tag === 'input' ? (el.getAttribute('type') || 'text').toLowerCase() : tag;
        const isPw = tag === 'input' && itype === 'password';
        let crole = 'button';
        if (tag === 'a' && roleAttr !== 'button') crole = 'link';
        else if (tag === 'textarea' || roleAttr === 'textbox' || (tag === 'input' && !['button','submit','checkbox','radio'].includes(itype))) crole = 'box';
        else if (itype === 'checkbox' || roleAttr === 'checkbox') crole = 'tick';
        else if (itype === 'radio') crole = 'choice';
        else if (tag === 'select') crole = 'list';

        const ariaHint = clean(el.getAttribute('aria-label') || el.getAttribute('title') || el.getAttribute('data-action') || '');
        const label = crole === 'box'
          ? clean(ariaHint || el.getAttribute('placeholder') || el.getAttribute('name') || '')
          : clean(el.innerText || el.textContent || el.value || '');
        const val = isPw ? '' : (crole === 'box' || crole === 'list' ? String(el.value || '') : '');
        const cid = nextId++;
        const node = {
          id: cid,
          role: crole,
          name: label,
          value: val,
          near: myCard ? myCard.text : (myModal ? myModal.title : ''),
          href: tag === 'a' && el.href ? String(el.href) : '',
          enabled: !el.disabled && el.getAttribute('aria-disabled') !== 'true',
          is_password: isPw,
          shadow_host: shadowHost || '',
          aria_hint: ariaHint,
          bbox: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
          in_modal: Boolean(myModal),
        };
        controls.push(node);
        if (crole === 'box' && val) {
          typed_fields.push({ label: label || ariaHint, value: val, is_password: isPw });
        }
        if (myModal) {
          const ln = (label || ariaHint).toLowerCase();
          if (/^(dismiss|close|not now|got it|later|skip|no thanks|×|x)$/.test(ln)) {
            myModal.dismiss_control_id = cid;
          } else if (/(confirm|approve|submit|send|delete|pay)/.test(ln)) {
            myModal.confirm_control_id = cid;
          }
        }
      }

      // Recurse into light DOM and open Shadow DOM!
      if (el.shadowRoot) {
        walk(el.shadowRoot, el.id || el.tagName.toLowerCase(), myModal, myCard);
      }
      walk(el, shadowHost, myModal, myCard);
    }
  };

  if (document.body) {
    walk(document.body, '', null, null);
    const bodyText = clean(document.body.innerText || '');
    if (bodyText) lines.push(bodyText.slice(0, 4000));
  }
  return {
    url: String(location.href || ''),
    title: String(document.title || ''),
    controls,
    cards,
    tables,
    overlays,
    visuals,
    lines,
    typed_fields,
  };
})()"""


def find_browser_binary() -> str | None:
    """Locate installed Google Chrome or Microsoft Edge binary on Windows."""
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return shutil.which("chrome") or shutil.which("msedge")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class CDPClient:
    """Direct loopback Chrome DevTools Protocol client over stdlib sockets."""

    def __init__(self, ws_url: str, *, timeout: float = 15.0):
        self.ws_url = ws_url
        self._ws = _MiniWS(ws_url, timeout=timeout)
        self._next_id = 1
        self.events: list[dict] = []

    @classmethod
    def connect_port(cls, port: int, *, timeout: float = 15.0, url_hint: str = "") -> "CDPClient":
        deadline = time.monotonic() + timeout
        last_err = ""
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2.0) as resp:
                    targets = json.loads(resp.read().decode("utf-8"))
                pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
                if url_hint:
                    matched = [t for t in pages if url_hint in (t.get("url") or "")]
                    pages = matched or pages
                if pages:
                    return cls(pages[0]["webSocketDebuggerUrl"], timeout=timeout)
            except Exception as exc:
                last_err = str(exc)
            time.sleep(0.1)
        raise CDPError(f"no Chrome CDP page target on 127.0.0.1:{port} ({last_err})")

    def call(self, method: str, params: dict | None = None, *, timeout: float = 15.0) -> dict:
        cid = self._next_id
        self._next_id += 1
        self._ws.send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = json.loads(self._ws.recv_text())
            if msg.get("id") == cid:
                if "error" in msg:
                    raise CDPError(f"CDP {method} failed: {msg['error']}")
                return msg.get("result") or {}
            if "method" in msg:
                self.events.append(msg)
        raise CDPError(f"CDP {method} timed out after {timeout}s")

    def eval_js(self, expression: str, *, await_promise: bool = False) -> Any:
        res = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": await_promise})
        if "exceptionDetails" in res:
            raise CDPError(f"JS exception: {res['exceptionDetails']}")
        return (res.get("result") or {}).get("value")

    def navigate(self, url: str, *, settle_s: float = 0.25, timeout: float = 10.0):
        self.call("Page.enable")
        self.call("Page.navigate", {"url": url})
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            state = self.eval_js("document.readyState")
            cur = self.eval_js("location.href") or ""
            if state == "complete" and (url in cur or cur != "about:blank"):
                break
            time.sleep(0.05)
        if settle_s > 0:
            time.sleep(settle_s)

    def click_xy(self, x: int, y: int, *, settle_s: float = 0.12):
        for etype in ("mouseMoved", "mousePressed", "mouseReleased"):
            params: dict[str, Any] = {"type": etype, "x": int(x), "y": int(y)}
            if etype != "mouseMoved":
                params.update(button="left", clickCount=1)
            self.call("Input.dispatchMouseEvent", params)
        if settle_s > 0:
            time.sleep(settle_s)

    def type_text(self, text: str):
        self.call("Input.insertText", {"text": str(text)})

    def screenshot_png(self) -> bytes:
        res = self.call("Page.captureScreenshot", {"format": "png"})
        return base64.b64decode(res["data"])

    def sense_surface(self, *, app: str = "chrome.exe") -> hybrid_sense.Surface:
        raw = self.eval_js(_SENSE_JS) or {}
        controls = [
            hybrid_sense.ControlNode(
                id=int(c["id"]),
                role=str(c["role"]),
                name=str(c.get("name") or ""),
                value=str(c.get("value") or ""),
                near=str(c.get("near") or ""),
                href=str(c.get("href") or ""),
                enabled=bool(c.get("enabled", True)),
                is_password=bool(c.get("is_password", False)),
                shadow_host=str(c.get("shadow_host") or ""),
                aria_hint=str(c.get("aria_hint") or ""),
                bbox=tuple(int(v) for v in c["bbox"]) if c.get("bbox") else None,
                in_modal=bool(c.get("in_modal", False)),
            )
            for c in raw.get("controls", ())
        ]
        visuals = [
            hybrid_sense.VisualRegion(
                id=str(v["id"]),
                label=str(v.get("label") or ""),
                bbox=tuple(int(x) for x in v["bbox"]),
                color=str(v.get("color") or ""),
                confidence=float(v.get("confidence", 1.0)),
                near=str(v.get("near") or ""),
            )
            for v in raw.get("visuals", ())
        ]
        overlays = [
            hybrid_sense.Overlay(
                id=str(o["id"]),
                title=str(o.get("title") or ""),
                kind=str(o.get("kind") or "modal"),
                text=str(o.get("text") or ""),
                dismiss_control_id=o.get("dismiss_control_id"),
                confirm_control_id=o.get("confirm_control_id"),
            )
            for o in raw.get("overlays", ())
        ]
        cards = hybrid_sense.extract_cards(list(raw.get("cards") or ()))
        tables = []
        for t in raw.get("tables", ()):
            trows = [{str(k): Val(str(v), "screen") for k, v in r.items()} for r in t.get("rows", ())]
            tables.append({"columns": list(t.get("columns") or ()), "rows": trows})
        return hybrid_sense.Surface(
            kind="web",
            app=app,
            title=str(raw.get("title") or ""),
            url=str(raw.get("url") or ""),
            controls=controls,
            tables=tables,
            cards=cards,
            visuals=visuals,
            overlays=overlays,
            lines=[str(x) for x in raw.get("lines", ())],
            typed_fields=list(raw.get("typed_fields") or ()),
        )

    def close(self):
        self._ws.close()


class HeadlessBrowser:
    """Isolated disposable headless Chrome session for live E2E execution without touching user state."""

    def __init__(self, *, binary: str | None = None, profile_dir: str | Path | None = None, width: int = 1280, height: int = 860):
        self.binary = binary or find_browser_binary()
        if not self.binary:
            raise CDPError("Chrome/Edge binary not found")
        self._temp = tempfile.TemporaryDirectory(prefix="hybrid-cdp-") if profile_dir is None else None
        self.profile_dir = Path(profile_dir) if profile_dir is not None else Path(self._temp.name)
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.port = _free_port()
        self.width = width
        self.height = height
        self._proc: subprocess.Popen | None = None
        self.cdp: CDPClient | None = None

    def start(self, initial_url: str = "about:blank") -> CDPClient:
        flags = 0x08000000 if os.name == "nt" else 0
        cmd = [
            self.binary,
            "--headless=new",
            f"--remote-debugging-port={self.port}",
            "--remote-debugging-address=127.0.0.1",
            f"--user-data-dir={self.profile_dir}",
            f"--window-size={self.width},{self.height}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu",
            "--disable-extensions",
            "--mute-audio",
            initial_url,
        ]
        self._proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        self.cdp = CDPClient.connect_port(self.port, timeout=15.0)
        self.cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": self.width, "height": self.height, "deviceScaleFactor": 1, "mobile": False,
        })
        return self.cdp

    def close(self):
        if self.cdp is not None:
            self.cdp.close()
            self.cdp = None
        if self._proc is not None:
            try:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/T", "/F", "/PID", str(self._proc.pid)], capture_output=True, creationflags=0x08000000)
                else:
                    self._proc.terminate()
                self._proc.wait(timeout=5)
            except Exception:
                pass
            self._proc = None
        if self._temp is not None:
            try:
                self._temp.cleanup()
            except OSError:
                pass
            self._temp = None

    def __enter__(self) -> CDPClient:
        return self.start()

    def __exit__(self, *_exc):
        self.close()


class CDPWorld:
    """Real Chrome CDP World adapter for HybridActor + src/guard.py."""

    def __init__(self, me, cdp: CDPClient, *, surface_urls: dict[str, str] | None = None, contacts: dict[str, dict] | None = None, send_hook=None, workspace: Path | None = None, vision_grounder=None):
        self.pilot = me
        self.cdp = cdp
        self.surface_urls = dict(surface_urls or {})
        self.contacts = dict(contacts or {})
        self.send_hook = send_hook
        self.workspace = workspace
        self.vision_grounder = vision_grounder
        self.homes: list[str] = []
        self._last: hybrid_sense.Surface | None = None
        self.sent: list[dict] = []
        self.clicked: list[dict] = []
        self.written: list[str] = []

    def sense(self, name: str = "active") -> hybrid_sense.Surface:
        if name in self.surface_urls:
            target_url = self.surface_urls[name]
            cur = self.cdp.eval_js("location.href") or ""
            if cur != target_url:
                self.cdp.navigate(target_url)
        surf = self.cdp.sense_surface()
        if surf.origin and surf.origin not in self.homes:
            self.homes.append(surf.origin)
        self._last = surf
        return surf

    def ground_visual(self, surface_name: str, target_query: str) -> hybrid_sense.VisualRegion | None:
        """On-demand live screenshot grounding for canvas / custom-drawn widgets with zero DOM metadata."""
        if not callable(self.vision_grounder):
            return None
        dims = self.cdp.eval_js("({w: window.innerWidth, h: window.innerHeight})") or {"w": 1280, "h": 860}
        png = self.cdp.screenshot_png()
        pt = self.vision_grounder(png, target_query, int(dims["w"]), int(dims["h"]))
        if pt is None:
            return None
        x, y = int(pt[0]), int(pt[1])
        return hybrid_sense.VisualRegion(
            id=f"vis-{x}-{y}",
            label=target_query,
            bbox=(max(0, x - 12), max(0, y - 12), 24, 24),
            confidence=0.98,
        )

    def open(self, url: str, surface_name: str = "active") -> hybrid_sense.Surface:
        self.cdp.navigate(url)
        self.surface_urls[surface_name] = url
        surf = self.cdp.sense_surface()
        self._last = surf
        return surf

    def _center_of(self, surface: hybrid_sense.Surface, cid: int) -> tuple[int, int]:
        ctrl = surface.control_by_id(cid)
        if ctrl is None or ctrl.bbox is None:
            raise hybrid_sense.TargetNotFound(f"control {cid} has no live viewport bbox")
        x, y, w, h = ctrl.bbox
        return x + w // 2, y + h // 2

    def dismiss_banner(self, surface_name: str, cid: int):
        surf = self._last or self.sense(surface_name)
        cx, cy = self._center_of(surf, cid)
        self.cdp.click_xy(cx, cy)
        self._last = self.cdp.sense_surface()

    def fill(self, surface_name: str, cid: int, text: str):
        surf = self._last or self.sense(surface_name)
        cx, cy = self._center_of(surf, cid)
        self.cdp.click_xy(cx, cy, settle_s=0.05)
        self.cdp.type_text(text)

    def resolve(self, target):
        if isinstance(target, dict) and target.get("app") and target.get("id"):
            return target
        return self.contacts.get(str(target).strip().casefold().lstrip("@"))

    def same_app(self, _step, _old, _new):
        return True

    def control(self, step, args, resolved):
        """Supply a real pilot.Window + control id so src/guard.py runs every policy rule."""
        if step.do in ("send", "write_file", "look", "resolve"):
            return None
        surf = self._last or self.sense("active")
        win = pilot.Window(None, 1, 1)
        win.app, win.title, win.url = surf.app, surf.title, surf.url
        role_map = {"button": "Button", "box": "Edit", "link": "Hyperlink", "tick": "CheckBox", "choice": "RadioButton", "list": "ComboBox"}
        rows = {
            c.id: {
                "id": c.id,
                "role": role_map.get(c.role, "Button"),
                "label": c.name or c.aria_hint or "Action",
                "value": c.value,
                "enabled": c.enabled,
                "is_password": c.is_password,
            }
            for c in surf.controls
        }
        if isinstance(resolved, dict) and "visual_id" in resolved:
            rows[9999] = {"id": 9999, "role": "Button", "label": resolved.get("label") or "Visual Action", "enabled": True, "is_password": False}
            win.rows = rows
            return win, 9999
        win.rows = rows
        cid = resolved.get("id") if isinstance(resolved, dict) else None
        if cid is None and rows:
            want = str((resolved or {}).get("target") or args.get("target") or "").casefold()
            near = str((resolved or {}).get("near") or args.get("near") or "").casefold()
            for c in surf.controls:
                lbl = (c.name or c.aria_hint).casefold()
                if want and want in lbl and (not near or near in c.near.casefold()):
                    cid = c.id
                    break
            if cid is None:
                cid = next(iter(rows))
        return (win, cid) if cid in rows else (win, None)

    def make_route(self, name: str = "cdp-live"):
        delivered: dict[str, dict] = {}

        def _act(step, args, mid):
            if step.do == "write_file":
                p = Path(args["target"])
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(args["text"], encoding="utf-8")
                self.written.append(str(p))
                delivered[mid] = {"delivered": True, "path": str(p)}
                return Ack("ok", {"mid": mid})
            if step.do == "send":
                rec = {"mid": mid, "target": args["target"], "text": args["text"]}
                if callable(self.send_hook):
                    self.send_hook(rec)
                self.sent.append(rec)
                delivered[mid] = {"delivered": True, "mid": mid}
                return Ack("ok", {"mid": mid})

            # Real CDP click on live Chrome!
            res = args.get("resolved") or {}
            if "x" in res and "y" in res:
                cx, cy = int(res["x"]), int(res["y"])
            elif "id" in res:
                surf = self.cdp.sense_surface()
                cx, cy = self._center_of(surf, int(res["id"]))
            else:
                # Batch press: resolve freshly on live Chrome surface!
                surf = self.cdp.sense_surface()
                match = hybrid_sense.resolve_target(surf, str(args.get("target") or ""), near=str(args.get("near") or ""))
                if match.control is not None and match.control.bbox is not None:
                    x, y, w, h = match.control.bbox
                    cx, cy = x + w // 2, y + h // 2
                elif match.visual is not None:
                    cx, cy = match.visual.center
                else:
                    return Ack("failed_before", {"cause": "no_bbox"})

            self.cdp.click_xy(cx, cy)
            post = self.cdp.sense_surface()
            self._last = post
            self.clicked.append({"mid": mid, "step": step.id, "x": cx, "y": cy, "url": post.url})
            delivered[mid] = {"delivered": True, "mid": mid, "url": post.url, "xy": [cx, cy]}
            return Ack("ok", {"mid": mid})

        def _look(step, args, intent):
            mid = intent.get("mid")
            if mid in delivered:
                return Look("seen", delivered[mid])
            return Look("absent", {})

        return FakeRoute(name=name, deps=("chrome", "cdp"), act=_act, look=_look)
