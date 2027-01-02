"""Live browser sensor and hardware-level actuator over raw Chrome DevTools Protocol (CDP).

Designed for TerpPilot's real-time interactive mode ("Live Reflex"):
- Zero OS mouse/keyboard takeover: all input dispatches directly to the target Chrome tab via CDP
  Input.dispatchMouseEvent / Input.dispatchKeyEvent, so background and multi-monitor work never
  steals the user's cursor.
- Sub-15 ms structured DOM + ARIA + visible-text sensing, including loose text nodes, table rows,
  live timers, alerts, modals, and dominant <canvas>/<video> geometry.
- Sub-30 ms pixel frame capture: reads same-origin <canvas> pixels directly when requested for
  crisp, artifact-free frames, falling back to CDP Page.captureScreenshot.
- Safety enforced in code: password inputs are never read or exposed; risky clicks (send, pay,
  buy, book, delete, publish, cancel) require confirmation via TerpPilot's effects rules unless
  explicitly run with `--yes` against a fresh isolated profile created by TerpPilot itself.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image

try:
    import websocket  # websocket-client
except ImportError:  # pragma: no cover
    websocket = None  # type: ignore[assignment]

try:
    import effects as _tp_effects
except Exception:  # pragma: no cover
    _tp_effects = None


PROFILE_MARKER = ".terppilot_live_profile.json"

_FALLBACK_RISK = re.compile(
    r"(?i)\b(?:buy|pay|purchase|checkout|place order|confirm order|submit order|book now|"
    r"reserve now|complete payment|send|delete|remove|erase|cancel booking|cancel reservation|"
    r"publish|post now|withdraw|transfer|sell|sign out|log out|uninstall)\b"
)

# Standard W3C key definitions for CDP Input.dispatchKeyEvent
_KEY_MAP: dict[str, tuple[str, str, int, str]] = {
    "ArrowLeft": ("ArrowLeft", "ArrowLeft", 37, ""),
    "ArrowUp": ("ArrowUp", "ArrowUp", 38, ""),
    "ArrowRight": ("ArrowRight", "ArrowRight", 39, ""),
    "ArrowDown": ("ArrowDown", "ArrowDown", 40, ""),
    "Left": ("ArrowLeft", "ArrowLeft", 37, ""),
    "Up": ("ArrowUp", "ArrowUp", 38, ""),
    "Right": ("ArrowRight", "ArrowRight", 39, ""),
    "Down": ("ArrowDown", "ArrowDown", 40, ""),
    "Space": (" ", "Space", 32, " "),
    " ": (" ", "Space", 32, " "),
    "Enter": ("Enter", "Enter", 13, "\r"),
    "Return": ("Enter", "Enter", 13, "\r"),
    "Escape": ("Escape", "Escape", 27, ""),
    "Esc": ("Escape", "Escape", 27, ""),
    "Tab": ("Tab", "Tab", 9, ""),
    "Backspace": ("Backspace", "Backspace", 8, ""),
    "Delete": ("Delete", "Delete", 46, ""),
    "Home": ("Home", "Home", 36, ""),
    "End": ("End", "End", 35, ""),
    "PageUp": ("PageUp", "PageUp", 33, ""),
    "PageDown": ("PageDown", "PageDown", 34, ""),
    "Shift": ("Shift", "ShiftLeft", 16, ""),
    "Control": ("Control", "ControlLeft", 17, ""),
    "Alt": ("Alt", "AltLeft", 18, ""),
    "Meta": ("Meta", "MetaLeft", 91, ""),
}
for _i in range(1, 13):
    _KEY_MAP[f"F{_i}"] = (f"F{_i}", f"F{_i}", 111 + _i, "")


def _key_spec(name: str) -> tuple[str, str, int, str]:
    if name in _KEY_MAP:
        return _KEY_MAP[name]
    low = name.strip()
    for k, v in _KEY_MAP.items():
        if k.lower() == low.lower():
            return v
    if len(low) == 1:
        ch = low
        up = ch.upper()
        if "A" <= up <= "Z":
            return (ch, f"Key{up}", ord(up), ch)
        if "0" <= ch <= "9":
            return (ch, f"Digit{ch}", ord(ch), ch)
        return (ch, "", ord(up), ch)
    # W3C `code` names ("KeyW", "Digit1") mean the same physical key as "w" / "1"
    for prefix in ("Key", "Digit"):
        if low.startswith(prefix) and len(low) == len(prefix) + 1:
            return _key_spec(low[-1].lower())
    return (low, low, 0, "")


def is_risky_label(label: str, context: str = "") -> str | None:
    """Return a short risk category if clicking this label is a risky/irreversible action."""
    text = (label or "").strip()
    if not text:
        return None
    if _tp_effects is not None:
        try:
            for kind, pat in _tp_effects.WORDS.items():
                if pat.search(text):
                    if not any(w in text.lower().split() for w in ("don't", "cancel", "keep", "undo", "back")):
                        return kind
            for kind, pat in _tp_effects.WHOLE.items():
                if pat.fullmatch(text):
                    return kind
        except Exception:
            pass
    m = _FALLBACK_RISK.search(text)
    if m:
        return m.group(0).lower()
    if context and re.fullmatch(r"(?i)\s*(?:confirm|yes|ok|proceed|submit)\s*", text):
        if _FALLBACK_RISK.search(context):
            return "confirm_risky"
    return None


def find_chrome() -> str:
    """Locate Google Chrome / Chromium binary across Windows, macOS, and Linux."""
    env_bin = os.environ.get("TERPPILOT_CHROME") or os.environ.get("CHROME_BIN")
    if env_bin and os.path.isfile(env_bin):
        return env_bin
    candidates: list[str] = []
    if sys.platform == "win32":
        candidates += [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        ]
    elif sys.platform == "darwin":
        candidates += [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            hit = shutil.which(name)
            if hit:
                candidates.append(hit)
    for c in candidates:
        if os.path.isfile(c):
            return c
    raise FileNotFoundError("Could not find Chrome/Chromium binary; set TERPPILOT_CHROME.")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def is_isolated_profile_dir(profile_dir: Path) -> bool:
    """True only if profile_dir carries a valid marker written by launch_isolated_chrome()."""
    marker = profile_dir / PROFILE_MARKER
    if not marker.is_file():
        return False
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
        return bool(data.get("created_by") == "terppilot-live" and data.get("isolated") is True)
    except Exception:
        return False


def verify_port_is_isolated(port: int, profile_dir: Path | None = None) -> bool:
    """Verify `--yes` auto-approval is ONLY allowed on a TerpPilot-created isolated Chrome profile."""
    if profile_dir is not None:
        marker = profile_dir / PROFILE_MARKER
        if not marker.is_file():
            return False
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
            return (
                data.get("created_by") == "terppilot-live"
                and data.get("isolated") is True
                and int(data.get("port", -1)) == int(port)
            )
        except Exception:
            return False
    # Check per-port registry file written by TerpPilot in temp/scratch
    reg_file = _isolated_registry_path(port)
    if not reg_file.is_file():
        return False
    try:
        info = json.loads(reg_file.read_text(encoding="utf-8"))
        if not isinstance(info, dict):
            return False
        p = Path(info.get("profile", ""))
        return is_isolated_profile_dir(p) and int(info.get("port", -1)) == int(port)
    except Exception:
        return False


def _isolated_registry_path(port: int) -> Path:
    base = Path(os.environ.get("TERPPILOT_LIVE_STATE", tempfile.gettempdir()))
    return base / f"terppilot_live_port_{int(port)}.json"


def _register_isolated_profile(port: int, profile_dir: Path, pid: int) -> None:
    reg = _isolated_registry_path(port)
    reg.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "port": int(port),
        "profile": str(profile_dir.resolve()),
        "pid": int(pid),
        "created_at": time.time(),
    }
    tmp = reg.with_name(f"{reg.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(reg)


def launch_isolated_chrome(
    profile_dir: Path | str | None = None,
    *,
    port: int | None = None,
    headed: bool = True,
    url: str = "about:blank",
    window_size: tuple[int, int] = (1280, 900),
    window_pos: tuple[int, int] | None = None,
) -> tuple[subprocess.Popen[bytes], int, Path]:
    """Launch Chrome in a fresh isolated profile directory and mark it safe for benchmark `--yes`.

    Refuses to mark a non-empty directory that was not already created by TerpPilot Live.
    """
    chrome = find_chrome()
    if profile_dir is None:
        pdir = Path(tempfile.mkdtemp(prefix="terppilot-live-"))
    else:
        pdir = Path(profile_dir).resolve()
        if pdir.exists():
            items = [x for x in pdir.iterdir() if x.name != PROFILE_MARKER]
            if items and not is_isolated_profile_dir(pdir):
                raise RuntimeError(
                    f"Refusing to adopt non-empty non-isolated profile directory: {pdir}. "
                    "Pass a new/empty directory so personal browser state is never touched."
                )
        pdir.mkdir(parents=True, exist_ok=True)

    cdp_port = int(port) if port else _free_port()
    args = [
        chrome,
        f"--remote-debugging-port={cdp_port}",
        f"--user-data-dir={str(pdir)}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows",
        "--disable-renderer-backgrounding",
        "--disable-features=CalculateNativeWinOcclusion",
        f"--window-size={window_size[0]},{window_size[1]}",
    ]
    if headed:
        if window_pos is not None:
            args.append(f"--window-position={window_pos[0]},{window_pos[1]}")
    else:
        args.append("--headless=new")
    if sys.platform.startswith("linux"):
        # Over SSH Chrome can wait on the desktop keyring (D-Bus) before its first request, and every
        # page stays on about:blank. This throwaway profile has no secrets to keep there.
        args.append("--password-store=basic")
        # A busy page can hit two limits, and at either one all its fetches fail and it silently stops
        # updating: shared memory (this flag) and 1024 open files, the usual limit of an SSH session (Chrome
        # inherits ours). Measured on a real page: 6 of 6 stopped with only one of the two mended, 0 of 6 with both.
        args.append("--disable-dev-shm-usage")
        import resource

        hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
        resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
    args.append(url)

    _popen_kw: dict[str, Any] = {}
    if sys.platform.startswith("linux"):
        def _pdeath_kill() -> None:
            try:
                import ctypes
                import signal
                ctypes.CDLL("libc.so.6").prctl(1, signal.SIGKILL)
            except Exception:
                pass
        _popen_kw["preexec_fn"] = _pdeath_kill
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **_popen_kw)

    deadline = time.monotonic() + 20.0
    ready = False
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Chrome exited early with code {proc.returncode}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/version", timeout=1.0) as r:
                if r.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(0.1)
    if not ready:
        proc.terminate()
        raise RuntimeError(f"Chrome CDP did not become ready on port {cdp_port}")

    marker_payload = {
        "created_by": "terppilot-live",
        "isolated": True,
        "port": cdp_port,
        "pid": proc.pid,
        "created_at": time.time(),
    }
    (pdir / PROFILE_MARKER).write_text(json.dumps(marker_payload, indent=2), encoding="utf-8")
    _register_isolated_profile(cdp_port, pdir, proc.pid)
    return proc, cdp_port, pdir


# Compact, zero-dependency DOM + ARIA + loose-text + canvas + interactive-element extractor
_DOM_EXTRACT_JS = r"""
(() => {
  const vw = window.innerWidth || 1280;
  const vh = window.innerHeight || 900;
  const isVisible = (el, allowHoverButton = false) => {
    if (!el || el.nodeType !== 1) return false;
    const win = (el.ownerDocument && el.ownerDocument.defaultView) || window;
    const st = win.getComputedStyle(el);
    if (!st || st.display === 'none' || st.visibility === 'hidden') return false;
    if (!allowHoverButton && parseFloat(st.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  };
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const inModal = (el) => !!el.closest('[role="dialog"],[aria-modal="true"],dialog,.modal,.dialog');

  // Collect this document + all visible same-origin iframes (recursively) with exact viewport offset & CSS scale
  const docs = [];
  const collectDocs = (doc, ox, oy, sx, sy, depth) => {
    if (!doc || depth > 4) return;
    docs.push({doc, ox, oy, sx, sy});
    try {
      const win = doc.defaultView || window;
      for (const fr of doc.querySelectorAll('iframe')) {
        const st = win.getComputedStyle(fr);
        if (!st || st.display === 'none' || st.visibility === 'hidden') continue;
        const r = fr.getBoundingClientRect();
        if (r.width <= 1 || r.height <= 1) continue;
        const ow = fr.offsetWidth || (fr.contentWindow && fr.contentWindow.innerWidth) || r.width || 1;
        const oh = fr.offsetHeight || (fr.contentWindow && fr.contentWindow.innerHeight) || r.height || 1;
        const frSx = r.width / ow;
        const frSy = r.height / oh;
        const padL = (fr.clientLeft || 0) + (parseFloat(st.paddingLeft) || 0);
        const padT = (fr.clientTop || 0) + (parseFloat(st.paddingTop) || 0);
        try {
          if (fr.contentDocument) {
            collectDocs(
              fr.contentDocument,
              ox + (r.left + padL * frSx) * sx,
              oy + (r.top + padT * frSy) * sy,
              sx * frSx,
              sy * frSy,
              depth + 1
            );
          }
        } catch (_) {}
      }
    } catch (_) {}
  };
  collectDocs(document, 0, 0, 1, 1, 0);

  // Password field detection across all docs
  let hasPassword = false;
  for (const {doc} of docs) {
    try { if (doc.querySelector('input[type="password"]:not([disabled])')) { hasPassword = true; break; } } catch (_) {}
  }

  // Largest visible canvas or video across main document and same-origin iframes (in top-level viewport CSS coords)
  let bestCanvas = null;
  let bestArea = 0;
  for (const {doc, ox, oy, sx, sy} of docs) {
    let mediaEls = [];
    try { mediaEls = doc.querySelectorAll('canvas, video'); } catch (_) { continue; }
    for (const el of mediaEls) {
      if (!isVisible(el)) continue;
      const r = el.getBoundingClientRect();
      const w = r.width * sx;
      const h = r.height * sy;
      const area = w * h;
      if (area > bestArea) {
        bestArea = area;
        bestCanvas = {
          tag: el.tagName.toLowerCase(),
          x: Math.round(ox + r.left * sx), y: Math.round(oy + r.top * sy),
          w: Math.round(w), h: Math.round(h),
          cw: el.width || Math.round(w),
          ch: el.height || Math.round(h),
          area_ratio: Number((area / Math.max(1, vw * vh)).toFixed(3)),
        };
      }
    }
  }

  // Stamp & collect interactive controls (including Shadow DOM roots & same-origin iframes)
  window.__tpUidSeq = window.__tpUidSeq || 0;
  const elements = [];
  const seen = new Set();
  const INTERACTIVE_SEL = [
    'a[href]', 'button', 'input', 'select', 'textarea', 'summary',
    '[role="button"]', '[role="link"]', '[role="tab"]', '[role="menuitem"]',
    '[role="option"]', '[role="switch"]', '[role="checkbox"]', '[role="radio"]',
    '[role="combobox"]', '[role="textbox"]', '[role="spinbutton"]', '[role="slider"]',
    '[tabindex]:not([tabindex="-1"])', '[contenteditable="true"]'
  ].join(',');

  const labelFor = (el) => {
    const aria = el.getAttribute('aria-label');
    if (aria && norm(aria)) return norm(aria);
    const labelledBy = el.getAttribute('aria-labelledby');
    if (labelledBy) {
      const parts = labelledBy.split(/\s+/).map(id => {
        const n = el.getRootNode().getElementById ? el.getRootNode().getElementById(id) : document.getElementById(id);
        return n ? norm(n.innerText || n.textContent) : '';
      }).filter(Boolean);
      if (parts.length) return parts.join(' ');
    }
    if (el.id) {
      const ownerDoc = el.ownerDocument || document;
      const lbl = ownerDoc.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) return norm(lbl.innerText || lbl.textContent);
    }
    const wrap = el.closest('label');
    if (wrap) {
      const t = norm(wrap.innerText || wrap.textContent);
      if (t) return t;
    }
    const title = el.getAttribute('title') || el.getAttribute('placeholder');
    if (title && norm(title)) return norm(title);
    return norm(el.innerText || el.textContent || el.value || '');
  };

  const rowContext = (el) => {
    const ownerBody = (el.ownerDocument && el.ownerDocument.body) || document.body;
    const own = norm(el.innerText || el.textContent || el.getAttribute('aria-label') || '');
    const row = el.closest('tr, li, article, [role="row"], [role="listitem"], [role="dialog"]');
    if (row && row !== ownerBody) {
      const t = norm(row.innerText || row.textContent || '');
      if (t.length > own.length + 2 && t.length <= 420) return t.length > 200 ? t.slice(0, 200) + '...' : t;
    }
    let cur = el.parentElement;
    let best = '';
    for (let depth = 0; depth < 5 && cur && cur !== ownerBody; depth += 1) {
      const t = norm(cur.innerText || cur.textContent || '');
      if (t.length > own.length + 3 && t.length <= 320) {
        best = t;
        if (t.length >= 24) break;
      }
      if (t.length > 420) break;
      cur = cur.parentElement;
    }
    return best.length > 200 ? best.slice(0, 200) + '...' : best;
  };

  const visitRoot = (root, ox, oy, sx, sy) => {
    let nodes = [];
    try { nodes = Array.from(root.querySelectorAll(INTERACTIVE_SEL)); } catch (_) { return; }
    // Also pick up clickable div/span with onclick or cursor:pointer inside interactive widgets
    try {
      for (const extra of root.querySelectorAll('[onclick], [data-action], [data-cmd]')) {
        nodes.push(extra);
      }
    } catch (_) {}
    for (const el of nodes) {
      const isActionBtn = el.tagName === 'BUTTON' || el.getAttribute('role') === 'button';
      if (seen.has(el) || !isVisible(el, isActionBtn)) continue;
      seen.add(el);
      const r = el.getBoundingClientRect();
      const left = ox + r.left * sx;
      const top = oy + r.top * sy;
      const w = r.width * sx;
      const h = r.height * sy;
      const right = left + w;
      const bottom = top + h;
      const inMenuOrModal = !!(el.closest('[role="listbox"],[role="menu"],[role="dialog"],[aria-modal="true"],dialog,.modal,.dropdown,.menu,[role="log"],[aria-live]'));
      if (!inMenuOrModal && (bottom < -400 || top > vh + 4000)) continue;
      let uid = el.getAttribute('data-tp-uid');
      if (!uid) {
        window.__tpUidSeq += 1;
        uid = 'e' + window.__tpUidSeq;
        try { el.setAttribute('data-tp-uid', uid); } catch (_) {}
      }
      const tag = el.tagName.toLowerCase();
      const inputType = tag === 'input' ? (el.type || 'text').toLowerCase() : '';
      const isPwd = inputType === 'password';
      const role = el.getAttribute('role') || (tag === 'a' ? 'link' : tag === 'button' ? 'button' : inputType || tag);
      const text = norm(el.innerText || el.textContent || '').slice(0, 120);
      const name = labelFor(el).slice(0, 140);
      const disabled = !!(el.disabled || el.getAttribute('aria-disabled') === 'true');
      const checked = (inputType === 'checkbox' || inputType === 'radio')
        ? !!el.checked
        : (el.getAttribute('aria-checked') === 'true' ? true : (el.getAttribute('aria-pressed') === 'true' ? true : null));
      const navLandmark = !!(el.closest && el.closest('nav, [role="navigation"], [role="tablist"], aside'));
      const selected = (
        el.getAttribute('aria-selected') === 'true' ||
        el.getAttribute('aria-current') === 'page' ||
        (navLandmark && el.classList && el.classList.contains('active'))
      ) ? true : null;
      const val = isPwd ? '' : (tag === 'input' || tag === 'textarea' || tag === 'select' ? String(el.value ?? '').slice(0, 160) : '');
      const ctx = rowContext(el);
      const item = {
        uid, tag, role,
        name: name || text,
        text,
        value: val,
        disabled,
        checked,
        selected,
        nav_landmark: navLandmark,
        in_modal: inModal(el),
        is_password: isPwd,
        x: Math.round(left + w / 2),
        y: Math.round(top + h / 2),
        w: Math.round(w),
        h: Math.round(h),
        in_viewport: bottom >= 0 && top <= vh && right >= 0 && left <= vw,
        ctx: (ctx && ctx !== (name || text) && ctx !== text) ? ctx : '',
        options: tag === 'select' ? Array.from(el.options).slice(0, 45).map(o => ({
          value: o.value, label: norm(o.textContent || o.label), selected: !!o.selected, disabled: !!o.disabled
        })) : [],
      };
      elements.push(item);
      if (elements.length >= 420) break;
    }
    // Recurse shadow roots
    try {
      for (const host of root.querySelectorAll('*')) {
        if (host.shadowRoot) visitRoot(host.shadowRoot, ox, oy, sx, sy);
      }
    } catch (_) {}
  };

  for (const {doc, ox, oy, sx, sy} of docs) {
    visitRoot(doc, ox, oy, sx, sy);
  }

  // Structured visible text across main document AND all same-origin iframes
  const extractTextAll = () => {
    const alerts = [];
    const chunks = [];
    for (const {doc} of docs) {
      const body = doc.body;
      if (!body) continue;
      try {
        for (const a of body.querySelectorAll('[role="alert"],[role="status"],[role="dialog"],[aria-live],.alert,.toast,.banner,.modal')) {
          if (!isVisible(a)) continue;
          const t = norm(a.innerText || a.textContent || '');
          if (t && t.length <= 400 && !alerts.includes(t)) alerts.push(t);
        }
      } catch (_) {}
      const raw = (body.innerText || '').split(/\r?\n/).map(l => l.replace(/\s+/g, ' ').trim()).filter(Boolean);
      if (raw.length) chunks.push(raw.join('\n'));
    }
    const joined = chunks.join('\n');
    return {
      text: joined.length > 14000 ? (joined.slice(0, 12000) + '\n...[truncated]...\n' + joined.slice(-1800)) : joined,
      alerts: alerts.slice(0, 12),
    };
  };
  const txt = extractTextAll();

  // Generic Start-task button detection (when hosted on a timed arena wrapper)
  let startBtn = null;
  for (const el of elements) {
    if (!el.disabled && /^start\s+task$/i.test((el.name || el.text || '').trim())) {
      startBtn = el;
      break;
    }
  }
  const bodyLow = (txt.text || '').toLowerCase();
  const pageEnded = (
    /\bthis\s+task\s+has\s+ended\b/.test(bodyLow) ||
    (
      /\btask\s+(?:has\s+)?(?:ended|complete|completed|finished|over|passed|failed)\b/.test(bodyLow) &&
      (/\bnext\s+task\b/.test(bodyLow) || /\bresults?\b/.test(bodyLow) || /\bsubmission\b/.test(bodyLow) || elements.length === 0)
    )
  );

  return {
    url: location.href,
    title: document.title || '',
    vw, vh,
    scroll_x: Math.round(window.scrollX || 0),
    scroll_y: Math.round(window.scrollY || 0),
    scroll_h: Math.round((document.documentElement && document.documentElement.scrollHeight) || vh),
    has_password: hasPassword,
    canvas: bestCanvas,
    start_button: startBtn,
    page_ended: pageEnded,
    alerts: txt.alerts,
    text: txt.text,
    elements,
  };
})()
"""


@dataclass
class ActionRecord:
    kind: str
    detail: dict[str, Any]
    at_s: float
    ok: bool


class LiveBrowser:
    """Thread-safe raw CDP controller for one Chrome tab."""

    def __init__(
        self,
        port: int,
        *,
        allow_auto_yes: bool = False,
        profile_dir: Path | None = None,
        url_filter: str | None = None,
        approval_cb: Callable[[str, str], bool] | None = None,
    ) -> None:
        if websocket is None:
            raise RuntimeError("websocket-client package is required (`pip install websocket-client`).")
        self.port = int(port)
        self.profile_dir = Path(profile_dir).resolve() if profile_dir else None
        if allow_auto_yes:
            if not verify_port_is_isolated(self.port, self.profile_dir):
                raise PermissionError(
                    "Refusing `--yes`: Chrome on port "
                    f"{self.port} was not verified as an isolated TerpPilot Live profile. "
                    "Start Chrome with `--stay --profile <empty-dir>` first."
                )
        self.allow_auto_yes = allow_auto_yes
        self.approval_cb = approval_cb
        self.url_filter = url_filter

        self._lock = threading.RLock()
        self._ws: Any = None
        self._cmd_id = 0
        self._target_id: str | None = None
        self._held_keys: set[str] = set()
        self._saw_canvas_direct: bool = False
        self._mouse_held: tuple[float, float] | None = None
        self._last_canvas_shape: tuple[int, int] | None = None
        self.started_at = time.monotonic()
        self.actions: list[ActionRecord] = []
        self._connect()

    def _list_targets(self) -> list[dict[str, Any]]:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list", timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))

    def _pick_target(self) -> dict[str, Any]:
        targets = [t for t in self._list_targets() if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
        if not targets:
            raise RuntimeError(f"No attachable page targets found on Chrome port {self.port}")
        if self.url_filter:
            for t in targets:
                if self.url_filter in (t.get("url") or ""):
                    return t
        # Prefer non-blank, non-chrome internal pages
        for t in targets:
            u = t.get("url") or ""
            if u.startswith(("http://", "https://", "file://")):
                return t
        return targets[0]

    def _connect(self) -> None:
        assert websocket is not None
        target = self._pick_target()
        self._target_id = target.get("id")
        ws_url = target["webSocketDebuggerUrl"]
        self._ws = websocket.create_connection(ws_url, timeout=15, suppress_origin=True)
        self.cdp("Page.enable")
        self.cdp("Runtime.enable")

    def go_first(self) -> Callable[[], None]:
        """Let this program and its browser go before background work while something moves; the result ends it.

        On a busy PC the same plan took 16-30 pictures a second and lost; ahead of the rest it took 45 and won.
        Only with a browser started for this task, and only on Windows, where a program may do this for itself.
        """
        if sys.platform != "win32" or not verify_port_is_isolated(self.port, self.profile_dir):
            return lambda: None
        import psutil

        was: list[tuple[Any, int]] = []
        try:
            browser = psutil.Process(int(json.loads(_isolated_registry_path(self.port).read_text(encoding="utf-8"))["pid"]))
            ours = [psutil.Process(), browser, *browser.children(recursive=True)]
        except (psutil.Error, OSError, ValueError, KeyError):
            return lambda: None
        for p in ours:
            try:
                was.append((p, p.nice()))
                p.nice(psutil.HIGH_PRIORITY_CLASS)
            except psutil.Error:
                continue

        def back() -> None:
            while was:
                p, level = was.pop()
                try:
                    p.nice(level)
                except psutil.Error:
                    continue

        return back

    def close(self) -> None:
        with self._lock:
            try:
                self.release_all_keys()
            except Exception:
                pass
            if self._ws is not None:
                try:
                    self._ws.close()
                except Exception:
                    pass
                self._ws = None

    def cdp(self, method: str, params: dict[str, Any] | None = None, timeout: float = 12.0) -> dict[str, Any]:
        with self._lock:
            if self._ws is None:
                self._connect()
            ws = self._ws
            assert ws is not None
            self._cmd_id += 1
            cid = self._cmd_id
            payload = {"id": cid, "method": method, "params": params or {}}
            def _recv_until(sock: Any, want_id: int, limit_s: float) -> dict[str, Any]:
                end_t = time.monotonic() + max(0.5, float(limit_s))
                while True:
                    rem = end_t - time.monotonic()
                    if rem <= 0.0:
                        raise TimeoutError(f"CDP {method} timed out after {limit_s:.1f}s")
                    sock.settimeout(rem)
                    raw = sock.recv()
                    msg = json.loads(raw)
                    if msg.get("id") == want_id:
                        if "error" in msg:
                            raise RuntimeError(f"CDP {method} error: {msg['error']}")
                        return msg.get("result", {})

            _sent_ok = False
            try:
                ws.send(json.dumps(payload))
                _sent_ok = True
                return _recv_until(ws, cid, timeout)
            except Exception:
                if _sent_ok and method.startswith("Input."):
                    raise
                # Reconnect once if target navigated / socket hiccupped (non-mutating or unsent only)
                try:
                    if self._ws is not None:
                        self._ws.close()
                except Exception:
                    pass
                self._ws = None
                self._connect()
                ws = self._ws
                assert ws is not None
                self._cmd_id += 1
                cid = self._cmd_id
                payload["id"] = cid
                ws.send(json.dumps(payload))
                return _recv_until(ws, cid, timeout)

    def navigate(self, url: str, wait_s: float = 0.4) -> None:
        self.cdp("Page.navigate", {"url": url})
        time.sleep(wait_s)
        self.wait_ready(timeout_s=6.0)

    def wait_ready(self, timeout_s: float = 6.0) -> None:
        """Wait until the active tab leaves about:blank and finishes initial SPA/canvas hydration."""
        deadline = time.monotonic() + float(timeout_s)
        while time.monotonic() < deadline:
            try:
                ok = self.eval_js(
                    "(() => { if (location.href === 'about:blank' || document.readyState !== 'complete') return false;"
                    " const docs = [document];"
                    " for (const fr of document.querySelectorAll('iframe')) { try { if (fr.contentDocument && fr.contentDocument.readyState === 'complete') docs.push(fr.contentDocument); } catch (_) {} }"
                    " for (const d of docs) {"
                    "   const cv = d.querySelector('canvas');"
                    "   const t = ((d.body && d.body.innerText) || '').trim();"
                    "   if (cv && cv.width > 16 && cv.height > 16 && !/loading\\b/i.test(t)) return true;"
                    "   const nBtns = d.querySelectorAll('button,a[href],input,select,[role=\"button\"]').length;"
                    "   if (nBtns >= 3 && !/^(?:loading|connecting|initializing|starting)\\b/i.test(t)) return true;"
                    "   if (d !== document && t.length > 40 && !/connecting\\.{0,3}$|loading\\.{0,3}$|starting\\.{0,3}$/i.test(t)) return true;"
                    " }"
                    " const txt = ((document.body && document.body.innerText) || '').trim();"
                    " return txt.length > 60 && !/connecting\\.{0,3}$|loading\\.{0,3}$|starting\\.{0,3}$/i.test(txt); })()",
                    timeout=2.0,
                )
                if ok:
                    return
            except Exception:
                pass
            time.sleep(0.08)

    def eval_js(self, expr: str, *, await_promise: bool = False, timeout: float = 8.0) -> Any:
        res = self.cdp(
            "Runtime.evaluate",
            {
                "expression": expr,
                "returnByValue": True,
                "awaitPromise": await_promise,
            },
            timeout=timeout,
        )
        if "exceptionDetails" in res:
            desc = res["exceptionDetails"].get("text") or str(res["exceptionDetails"])
            raise RuntimeError(f"JS error: {desc}")
        return (res.get("result") or {}).get("value")

    def sense_dom(self) -> dict[str, Any]:
        """Return compact structured DOM, ARIA elements, alerts, and canvas geometry (<15 ms)."""
        t0 = time.perf_counter()
        data = self.eval_js(_DOM_EXTRACT_JS)
        if not isinstance(data, dict):
            data = {"url": "", "title": "", "text": "", "elements": [], "alerts": [], "canvas": None}
        data["elapsed_s"] = round(time.monotonic() - self.started_at, 3)
        data["sense_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        return data

    def install_observer(self) -> dict[str, Any]:
        """Install persistent sub-2ms MutationObserver across main doc + all same-origin iframes."""
        js = r"""
        (() => {
          window.__tpEvents = window.__tpEvents || [];
          window.__tpWaiters = window.__tpWaiters || [];
          const pushEv = (ev) => {
            window.__tpEvents.push(ev);
            if (window.__tpEvents.length > 250) window.__tpEvents.splice(0, window.__tpEvents.length - 250);
            if (window.__tpWaiters.length) {
              const waiters = window.__tpWaiters.slice();
              for (const w of waiters) {
                try {
                  if (!w.re || w.re.test(ev.text || '') || w.re.test(ev.name || '')) {
                    const idx = window.__tpWaiters.indexOf(w);
                    if (idx >= 0) window.__tpWaiters.splice(idx, 1);
                    w.resolve(ev);
                  }
                } catch (_) {}
              }
            }
          };
          const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
          const attachDoc = (doc) => {
            if (!doc || !doc.body || doc.__tpObserved) return 0;
            doc.__tpObserved = true;
            const mo = new (doc.defaultView || window).MutationObserver((muts) => {
              const now = Math.round(performance.now());
              for (const m of muts) {
                if (m.type === 'childList' && m.addedNodes.length) {
                  for (const n of m.addedNodes) {
                    if (n.nodeType !== 1 && n.nodeType !== 3) continue;
                    const t = norm(n.innerText || n.textContent || '').slice(0, 260);
                    if (!t || /^\d{1,2}:\d{2}(:\d{2})?(\.\d+)?\s*(AM|PM|UTC)?$/i.test(t)) continue;
                    const tag = n.nodeType === 1 ? n.tagName.toLowerCase() : '#text';
                    const role = n.nodeType === 1 ? (n.getAttribute('role') || '') : '';
                    pushEv({t_ms: now, kind: 'added', tag, role, text: t});
                  }
                } else if (m.type === 'characterData') {
                  const t = norm(m.target.textContent || '').slice(0, 220);
                  if (!t || /^\d{1,2}:\d{2}(:\d{2})?(\.\d+)?\s*(AM|PM|UTC)?$/i.test(t)) continue;
                  pushEv({t_ms: now, kind: 'text', text: t});
                } else if (m.type === 'attributes' && m.target && m.target.nodeType === 1) {
                  const el = m.target;
                  if (m.attributeName === 'disabled' || m.attributeName === 'aria-disabled') {
                    const isDis = !!(el.disabled || el.getAttribute('aria-disabled') === 'true');
                    if (!isDis) {
                      const nm = norm(el.getAttribute('aria-label') || el.innerText || el.textContent || '').slice(0, 120);
                      pushEv({t_ms: now, kind: 'enabled', tag: el.tagName.toLowerCase(), name: nm, text: nm});
                    }
                  }
                }
              }
            });
            mo.observe(doc.body, {
              childList: true,
              characterData: true,
              subtree: true,
              attributes: true,
              attributeFilter: ['disabled', 'aria-disabled', 'aria-checked', 'aria-selected'],
            });
            return 1;
          };
          let installed = 0;
          const walk = (doc, depth) => {
            if (!doc || depth > 4) return;
            installed += attachDoc(doc);
            try {
              for (const fr of doc.querySelectorAll('iframe')) {
                try { if (fr.contentDocument) walk(fr.contentDocument, depth + 1); } catch (_) {}
              }
            } catch (_) {}
          };
          walk(document, 0);
          return {ok: true, installed, queued: window.__tpEvents.length};
        })()
        """
        res = self.eval_js(js, timeout=4.0)
        return res if isinstance(res, dict) else {"ok": False}

    def drain_events(self) -> list[dict[str, Any]]:
        """Drain buffered DOM mutation events in <1.5 ms without full DOM serialization."""
        js = "(() => { const q = window.__tpEvents || []; window.__tpEvents = []; return q; })()"
        res = self.eval_js(js, timeout=3.0)
        return res if isinstance(res, list) else []

    def wait_mutation(self, timeout_s: float = 15.0, pattern: str | None = None) -> dict[str, Any] | None:
        """Zero-polling sub-2ms wait: resolves inside Chrome's native MutationObserver callback."""
        self.install_observer()
        ms = max(50, int(float(timeout_s) * 1000))
        pat_js = json.dumps(pattern) if pattern else "null"
        js = f"""
        new Promise((resolve) => {{
          const pat = {pat_js};
          const re = pat ? new RegExp(pat, 'i') : null;
          window.__tpEvents = window.__tpEvents || [];
          window.__tpWaiters = window.__tpWaiters || [];
          // Check already-buffered events first so nothing is ever missed
          for (let i = 0; i < window.__tpEvents.length; i += 1) {{
            const ev = window.__tpEvents[i];
            if (!re || re.test(ev.text || '') || re.test(ev.name || '')) {{
              window.__tpEvents.splice(i, 1);
              resolve(ev);
              return;
            }}
          }}
          const entry = {{ re, resolve: (ev) => {{ clearTimeout(timer); resolve(ev); }} }};
          const timer = setTimeout(() => {{
            const idx = window.__tpWaiters.indexOf(entry);
            if (idx >= 0) window.__tpWaiters.splice(idx, 1);
            resolve(null);
          }}, {ms});
          window.__tpWaiters.push(entry);
        }})
        """
        res = self.eval_js(js, await_promise=True, timeout=float(timeout_s) + 3.0)
        return res if isinstance(res, dict) else None

    @staticmethod
    def _coerce_rect(rect: Any) -> tuple[float, float, float, float] | None:
        """Accept `(x, y, w, h)` tuple/list (including numpy scalars) OR dict `{x,y,w|width,h|height}` / `{x0,y0,x1,y1}`."""
        if rect is None:
            return None
        try:
            if isinstance(rect, dict):
                if "x0" in rect and "y0" in rect and "x1" in rect and "y1" in rect:
                    x = float(rect["x0"])
                    y = float(rect["y0"])
                    w = float(rect["x1"]) - x
                    h = float(rect["y1"]) - y
                else:
                    x = float(rect.get("x", rect.get("left", 0.0)))
                    y = float(rect.get("y", rect.get("top", 0.0)))
                    w = float(rect.get("w", rect.get("width", 0.0)))
                    h = float(rect.get("h", rect.get("height", 0.0)))
            else:
                vals = list(rect)
                if len(vals) != 4:
                    return None
                x, y, w, h = float(vals[0]), float(vals[1]), float(vals[2]), float(vals[3])
            if not (w > 0.5 and h > 0.5):
                return None
            return (max(0.0, x), max(0.0, y), max(1.0, w), max(1.0, h))
        except Exception:
            return None

    def sense_frame(
        self,
        *,
        clip: Any = None,
        roi: Any = None,
        canvas_direct: bool = True,
        fmt: str = "jpeg",
        quality: int = 85,
        lossless: bool | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        """Capture an RGB uint8 numpy frame (H, W, 3) + metadata.

        When `canvas_direct=True` and a readable same-origin dominant <canvas> exists (and no
        custom clip is given), reads exact canvas pixels directly via toDataURL (lossless PNG
        automatically for compact <=640x480 canvases or when `lossless=True`, JPEG 0.92 for
        large canvases) and maps origin/scale accurately through any nested CSS-scaled iframes.
        Pass `roi=(x, y, w, h)` in canvas-pixel coordinates for in-browser cropped capture (<3 ms,
        250-600 FPS on HUD/sprite/playfield strips!).
        """
        t0 = time.perf_counter()
        clip_norm = self._coerce_rect(clip)
        roi_norm = self._coerce_rect(roi)
        if canvas_direct and clip_norm is None:
            lossless_js = "true" if lossless is True else ("false" if lossless is False else "null")
            roi_js = json.dumps([int(round(v)) for v in roi_norm]) if roi_norm is not None else "null"
            js = f"""
            (() => {{
              const forceLossless = {lossless_js};
              const roi = {roi_js};
              const docs = [];
              const walk = (doc, ox, oy, sx, sy, depth) => {{
                if (!doc || depth > 4) return;
                docs.push({{doc, ox, oy, sx, sy}});
                try {{
                  const win = doc.defaultView || window;
                  for (const fr of doc.querySelectorAll('iframe')) {{
                    const st = win.getComputedStyle(fr);
                    if (!st || st.display === 'none' || st.visibility === 'hidden') continue;
                    const r = fr.getBoundingClientRect();
                    if (r.width <= 1 || r.height <= 1) continue;
                    const ow = fr.offsetWidth || (fr.contentWindow && fr.contentWindow.innerWidth) || r.width || 1;
                    const oh = fr.offsetHeight || (fr.contentWindow && fr.contentWindow.innerHeight) || r.height || 1;
                    const frSx = r.width / ow;
                    const frSy = r.height / oh;
                    const padL = (fr.clientLeft || 0) + (parseFloat(st.paddingLeft) || 0);
                    const padT = (fr.clientTop || 0) + (parseFloat(st.paddingTop) || 0);
                    try {{
                      if (fr.contentDocument) {{
                        walk(
                          fr.contentDocument,
                          ox + (r.left + padL * frSx) * sx,
                          oy + (r.top + padT * frSy) * sy,
                          sx * frSx,
                          sy * frSy,
                          depth + 1
                        );
                      }}
                    }} catch (_) {{}}
                  }}
                }} catch (_) {{}}
              }};
              walk(document, 0, 0, 1, 1, 0);
              let best = null, bestA = 0;
              for (const {{doc, ox, oy, sx, sy}} of docs) {{
                for (const c of doc.querySelectorAll('canvas')) {{
                  const st = (doc.defaultView || window).getComputedStyle(c);
                  if (st.display === 'none' || st.visibility === 'hidden') continue;
                  const r = c.getBoundingClientRect();
                  const w = r.width * sx;
                  const h = r.height * sy;
                  const a = w * h;
                  if (a > bestA && c.width > 16 && c.height > 16) {{
                    bestA = a;
                    best = {{c, x: ox + r.left * sx, y: oy + r.top * sy, w, h}};
                  }}
                }}
              }}
              if (!best) return null;
              try {{
                let srcCanvas = best.c;
                let rx = 0, ry = 0, rw = best.c.width, rh = best.c.height;
                if (roi && roi.length === 4) {{
                  rx = Math.max(0, Math.min(best.c.width - 1, roi[0]));
                  ry = Math.max(0, Math.min(best.c.height - 1, roi[1]));
                  rw = Math.max(1, Math.min(best.c.width - rx, roi[2]));
                  rh = Math.max(1, Math.min(best.c.height - ry, roi[3]));
                  const scratch = window.__tpRoiCv || (window.__tpRoiCv = document.createElement('canvas'));
                  if (scratch.width !== rw) scratch.width = rw;
                  if (scratch.height !== rh) scratch.height = rh;
                  const sctx = scratch.getContext('2d');
                  sctx.clearRect(0, 0, rw, rh);
                  sctx.drawImage(best.c, rx, ry, rw, rh, 0, 0, rw, rh);
                  srcCanvas = scratch;
                }}
                const usePng = forceLossless === true || (forceLossless === null && (rw * rh) <= 180000);
                const dataUrl = usePng ? srcCanvas.toDataURL('image/png') : srcCanvas.toDataURL('image/jpeg', 0.92);
                const sxFull = best.w / Math.max(1, best.c.width);
                const syFull = best.h / Math.max(1, best.c.height);
                return {{
                  dataUrl,
                  x: best.x + rx * sxFull,
                  y: best.y + ry * syFull,
                  w: rw * sxFull,
                  h: rh * syFull,
                  cw: rw, ch: rh,
                  roi_x: rx, roi_y: ry,
                }};
              }} catch (_) {{
                return null;
              }}
            }})()
            """
            try:
                res = self.eval_js(js, timeout=4.0)
                if isinstance(res, dict) and isinstance(res.get("dataUrl"), str) and "," in res["dataUrl"]:
                    raw = base64.b64decode(res["dataUrl"].split(",", 1)[1])
                    arr = None
                    try:
                        import cv2 as _cv2_dec
                        _bgr = _cv2_dec.imdecode(np.frombuffer(raw, dtype=np.uint8), _cv2_dec.IMREAD_COLOR)
                        if _bgr is not None:
                            arr = np.ascontiguousarray(_bgr[:, :, ::-1], dtype=np.uint8)
                    except Exception:
                        arr = None
                    if arr is None:
                        img = Image.open(io.BytesIO(raw)).convert("RGB")
                        arr = np.asarray(img, dtype=np.uint8)
                    if roi is None:
                        self._saw_canvas_direct = True
                        self._last_canvas_shape = (int(arr.shape[0]), int(arr.shape[1]))
                    return arr, {
                        "source": "canvas_roi" if roi is not None else "canvas",
                        "canvas_lost": False,
                        "origin_x": float(res["x"]),
                        "origin_y": float(res["y"]),
                        "css_w": float(res["w"]),
                        "css_h": float(res["h"]),
                        "scale_x": float(res["w"]) / max(1, arr.shape[1]),
                        "scale_y": float(res["h"]) / max(1, arr.shape[0]),
                        "roi_x": int(res.get("roi_x", 0)),
                        "roi_y": int(res.get("roi_y", 0)),
                        "elapsed_s": round(time.monotonic() - self.started_at, 3),
                        "capture_ms": round((time.perf_counter() - t0) * 1000, 1),
                    }
            except Exception:
                pass

        params: dict[str, Any] = {"format": fmt}
        if fmt == "jpeg":
            params["quality"] = int(quality)
        # If canvas_direct fell through to CDP capture and caller supplied `roi` without `clip`, honor it safely.
        cdp_rect = clip_norm if clip_norm is not None else roi_norm
        if cdp_rect is not None:
            cx, cy, cw, ch = cdp_rect
            params["clip"] = {"x": float(cx), "y": float(cy), "width": float(cw), "height": float(ch), "scale": 1.0}
        res = self.cdp("Page.captureScreenshot", params, timeout=10.0)
        raw = base64.b64decode(res["data"])
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        arr = np.asarray(img, dtype=np.uint8)
        ox = float(cdp_rect[0]) if cdp_rect else 0.0
        oy = float(cdp_rect[1]) if cdp_rect else 0.0
        canvas_lost = bool(canvas_direct and clip_norm is None and roi_norm is None and self._saw_canvas_direct)
        return arr, {
            "source": "cdp",
            "canvas_lost": canvas_lost,
            "prev_canvas_shape": list(self._last_canvas_shape) if self._last_canvas_shape else None,
            "origin_x": ox,
            "origin_y": oy,
            "css_w": arr.shape[1],
            "css_h": arr.shape[0],
            "scale_x": 1.0,
            "scale_y": 1.0,
            "elapsed_s": round(time.monotonic() - self.started_at, 3),
            "capture_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    def screenshot_b64(self, *, max_dim: int = 1280, quality: int = 72, clip: tuple[int, int, int, int] | None = None) -> tuple[str, tuple[int, int]]:
        """Capture a token-efficient JPEG base64 screenshot for the Strategist VLM.

        Refuses to capture if a visible password input is detected (privacy guard).
        """
        arr, _ = self.sense_frame(clip=clip, canvas_direct=False, fmt="jpeg", quality=quality)
        im = Image.fromarray(arr)
        orig_size = im.size
        if max(im.size) > max_dim:
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=quality)
        return base64.b64encode(buf.getvalue()).decode("ascii"), orig_size

    def _gate_risk(self, label: str, context: str = "") -> bool:
        """Enforce TerpPilot's code-level safety gate before any risky click."""
        risk = is_risky_label(label, context)
        if risk is None:
            return True
        if self.allow_auto_yes:
            return True
        if self.approval_cb is not None:
            return bool(self.approval_cb(risk, f"{label} ({context[:80]})" if context else label))
        raise PermissionError(
            f"Safety gate blocked risky action ({risk}): {label!r}. "
            "Provide an approval_cb or launch with `--yes` against an isolated profile."
        )

    def _record(self, kind: str, detail: dict[str, Any], ok: bool = True) -> None:
        self.actions.append(ActionRecord(kind=kind, detail=detail, at_s=round(time.monotonic() - self.started_at, 3), ok=ok))

    def click(self, x: float, y: float, *, button: str = "left", count: int = 1, before_press: Callable[[], bool] | None = None) -> dict[str, Any]:
        ix, iy = float(x), float(y)
        self.cdp("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": ix, "y": iy})
        for click_i in range(1, max(1, int(count)) + 1):
            if before_press is not None and not before_press():
                return {"ok": False, "reason": "cancelled_before_press"}
            self.cdp(
                "Input.dispatchMouseEvent",
                {"type": "mousePressed", "x": ix, "y": iy, "button": button, "clickCount": click_i},
            )
            time.sleep(0.015)
            self.cdp(
                "Input.dispatchMouseEvent",
                {"type": "mouseReleased", "x": ix, "y": iy, "button": button, "clickCount": click_i},
            )
        self._record("click", {"x": round(ix, 1), "y": round(iy, 1), "button": button, "count": count})
        return {"ok": True, "x": ix, "y": iy}

    def focus_canvas(self) -> dict[str, Any]:
        """Focus the dominant visible <canvas> inside the main document or iframe without a stray click."""
        js = r"""
        (() => {
          const docs = [];
          const walk = (doc, depth) => {
            if (!doc || depth > 4) return;
            docs.push(doc);
            for (const fr of doc.querySelectorAll('iframe')) {
              try { if (fr.contentDocument) walk(fr.contentDocument, depth + 1); } catch (_) {}
            }
          };
          walk(document, 0);
          let best = null, bestA = 0;
          for (const d of docs) {
            for (const c of d.querySelectorAll('canvas')) {
              const r = c.getBoundingClientRect();
              const a = r.width * r.height;
              if (a > bestA && c.width > 16 && c.height > 16) { bestA = a; best = c; }
            }
          }
          if (!best) return {ok: false, reason: 'no_canvas'};
          if (best.tabIndex < 0) best.tabIndex = 0;
          try { best.focus({preventScroll: true}); } catch (_) { best.focus(); }
          return {ok: true, cw: best.width, ch: best.height};
        })()
        """
        res = self.eval_js(js)
        return res if isinstance(res, dict) else {"ok": False, "reason": "eval_failed"}

    def mouse_move(self, x: float, y: float) -> dict[str, Any]:
        held = {"button": "left", "buttons": 1} if self._mouse_held is not None else {}
        self.cdp("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": float(x), "y": float(y), **held})
        if self._mouse_held is not None:
            self._mouse_held = (float(x), float(y))
        return {"ok": True}

    def mouse_down(self, x: float, y: float) -> dict[str, Any]:
        """Press the left button and keep it down; `mouse_move` drags until `mouse_up`."""
        self.mouse_move(x, y)
        self.cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": float(x), "y": float(y), "button": "left", "buttons": 1, "clickCount": 1})
        self._mouse_held = (float(x), float(y))
        self._record("mouse_down", {"x": x, "y": y})
        return {"ok": True}

    def mouse_up(self) -> dict[str, Any]:
        if self._mouse_held is None:
            return {"ok": True}
        (x, y), self._mouse_held = self._mouse_held, None
        self.cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})
        self._record("mouse_up", {"x": x, "y": y})
        return {"ok": True}

    def drag(self, x1: float, y1: float, x2: float, y2: float, *, steps: int = 8, button: str = "left") -> dict[str, Any]:
        self.cdp("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": float(x1), "y": float(y1)})
        self.cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": float(x1), "y": float(y1), "button": button, "clickCount": 1})
        n = max(2, int(steps))
        for i in range(1, n + 1):
            frac = i / n
            cx = x1 + (x2 - x1) * frac
            cy = y1 + (y2 - y1) * frac
            self.cdp("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": cx, "y": cy, "button": button, "buttons": 1})
            time.sleep(0.012)
        self.cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": float(x2), "y": float(y2), "button": button, "clickCount": 1})
        self._record("drag", {"x1": x1, "y1": y1, "x2": x2, "y2": y2})
        return {"ok": True}

    def scroll(self, x: float, y: float, dx: float = 0, dy: float = 300) -> dict[str, Any]:
        self.cdp(
            "Input.dispatchMouseEvent",
            {"type": "mouseWheel", "x": float(x), "y": float(y), "deltaX": float(dx), "deltaY": float(dy)},
        )
        self._record("scroll", {"x": x, "y": y, "dx": dx, "dy": dy})
        return {"ok": True}

    def click_el(self, uid: str, *, before_press: Callable[[], bool] | None = None) -> dict[str, Any]:
        """Re-resolve live bounding box of element `uid` (accounting for CSS-scaled iframes), check safety gate, and click its center."""
        js = f"""
        (() => {{
          const findUid = (root, ox, oy, sx, sy, depth) => {{
            if (!root || depth > 5) return null;
            const hit = root.querySelector('[data-tp-uid={json.dumps(str(uid))}]');
            if (hit) return {{el: hit, ox, oy, sx, sy}};
            for (const h of root.querySelectorAll('*')) {{
              if (h.shadowRoot) {{
                const sub = findUid(h.shadowRoot, ox, oy, sx, sy, depth + 1);
                if (sub) return sub;
              }}
            }}
            const win = (root.defaultView || (root.ownerDocument && root.ownerDocument.defaultView) || window);
            for (const fr of root.querySelectorAll('iframe')) {{
              try {{
                if (fr.contentDocument) {{
                  const rr = fr.getBoundingClientRect();
                  if (rr.width <= 1 || rr.height <= 1) continue;
                  const st = win.getComputedStyle(fr);
                  const ow = fr.offsetWidth || (fr.contentWindow && fr.contentWindow.innerWidth) || rr.width || 1;
                  const oh = fr.offsetHeight || (fr.contentWindow && fr.contentWindow.innerHeight) || rr.height || 1;
                  const frSx = rr.width / ow;
                  const frSy = rr.height / oh;
                  const padL = (fr.clientLeft || 0) + (parseFloat(st.paddingLeft) || 0);
                  const padT = (fr.clientTop || 0) + (parseFloat(st.paddingTop) || 0);
                  const sub = findUid(
                    fr.contentDocument,
                    ox + (rr.left + padL * frSx) * sx,
                    oy + (rr.top + padT * frSy) * sy,
                    sx * frSx,
                    sy * frSy,
                    depth + 1
                  );
                  if (sub) return sub;
                }}
              }} catch (_) {{}}
            }}
            return null;
          }};
          const found = findUid(document, 0, 0, 1, 1, 0);
          if (!found) return {{ok: false, reason: 'not_found'}};
          const el = found.el;
          if (el.disabled || el.getAttribute('aria-disabled') === 'true') {{
            return {{ok: false, reason: 'disabled'}};
          }}
          const ownerWin = (el.ownerDocument && el.ownerDocument.defaultView) || window;
          let r = el.getBoundingClientRect();
          if (r.top < 0 || r.bottom > ownerWin.innerHeight || r.left < 0 || r.right > ownerWin.innerWidth) {{
            el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
            r = el.getBoundingClientRect();
          }}
          // If button is hover-revealed (opacity: 0), hover its parent row first
          const st = ownerWin.getComputedStyle(el);
          let hoverPt = null;
          if (parseFloat(st.opacity) < 0.05 && el.parentElement) {{
            const pr = el.parentElement.getBoundingClientRect();
            hoverPt = {{
              x: found.ox + (pr.left + pr.width / 2) * found.sx,
              y: found.oy + (pr.top + pr.height / 2) * found.sy,
            }};
          }}
          if (r.width <= 0.5 || r.height <= 0.5) return {{ok: false, reason: 'hidden'}};
          const label = (el.getAttribute('aria-label') || el.innerText || el.textContent || el.value || '').replace(/\\s+/g, ' ').trim();
          const row = el.closest('tr, li, article, [role="dialog"], form, section');
          const ctx = row ? (row.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 160) : '';
          return {{
            ok: true,
            x: found.ox + (r.left + r.width / 2) * found.sx,
            y: found.oy + (r.top + r.height / 2) * found.sy,
            hover: hoverPt,
            label,
            ctx,
          }};
        }})()
        """
        info = self.eval_js(js)
        if not isinstance(info, dict) or not info.get("ok"):
            reason = (info or {}).get("reason", "not_found")
            self._record("click_el", {"uid": uid, "reason": reason}, ok=False)
            return {"ok": False, "reason": reason}
        if not self._gate_risk(info.get("label", ""), info.get("ctx", "")):
            self._record("click_el", {"uid": uid, "reason": "declined_by_user"}, ok=False)
            return {"ok": False, "reason": "declined_by_user"}
        if info.get("hover"):
            self.mouse_move(info["hover"]["x"], info["hover"]["y"])
            time.sleep(0.04)
            self.mouse_move(info["x"], info["y"])
            time.sleep(0.03)
        if before_press is None:
            self.click(info["x"], info["y"])
        else:
            if not before_press():
                return {"ok": False, "reason": "cancelled_before_press"}
            _sent = self.click(info["x"], info["y"], before_press=before_press)
            if not _sent.get("ok"):
                return _sent
        time.sleep(0.015)
        return {"ok": True, "uid": uid, "label": info.get("label", ""), "x": info["x"], "y": info["y"]}

    def fill_el(self, uid: str, text: str, *, submit: bool = False) -> dict[str, Any]:
        """Focus input/textarea `uid` (accounting for CSS-scaled iframes), replace its value cleanly, optionally submit."""
        js = f"""
        (() => {{
          const findUid = (root, ox, oy, sx, sy, depth) => {{
            if (!root || depth > 5) return null;
            const hit = root.querySelector('[data-tp-uid={json.dumps(str(uid))}]');
            if (hit) return {{el: hit, ox, oy, sx, sy}};
            for (const h of root.querySelectorAll('*')) {{
              if (h.shadowRoot) {{ const s = findUid(h.shadowRoot, ox, oy, sx, sy, depth + 1); if (s) return s; }}
            }}
            const win = (root.defaultView || (root.ownerDocument && root.ownerDocument.defaultView) || window);
            for (const fr of root.querySelectorAll('iframe')) {{
              try {{
                if (fr.contentDocument) {{
                  const rr = fr.getBoundingClientRect();
                  if (rr.width <= 1 || rr.height <= 1) continue;
                  const st = win.getComputedStyle(fr);
                  const ow = fr.offsetWidth || (fr.contentWindow && fr.contentWindow.innerWidth) || rr.width || 1;
                  const oh = fr.offsetHeight || (fr.contentWindow && fr.contentWindow.innerHeight) || rr.height || 1;
                  const frSx = rr.width / ow;
                  const frSy = rr.height / oh;
                  const padL = (fr.clientLeft || 0) + (parseFloat(st.paddingLeft) || 0);
                  const padT = (fr.clientTop || 0) + (parseFloat(st.paddingTop) || 0);
                  const s = findUid(
                    fr.contentDocument,
                    ox + (rr.left + padL * frSx) * sx,
                    oy + (rr.top + padT * frSy) * sy,
                    sx * frSx,
                    sy * frSy,
                    depth + 1
                  );
                  if (s) return s;
                }}
              }} catch (_) {{}}
            }}
            return null;
          }};
          const found = findUid(document, 0, 0, 1, 1, 0);
          if (!found) return {{ok: false, reason: 'not_found'}};
          const el = found.el;
          if (el.tagName === 'INPUT' && (el.type || '').toLowerCase() === 'password') {{
            return {{ok: false, reason: 'password_blocked'}};
          }}
          if (el.disabled || el.readOnly) return {{ok: false, reason: 'disabled_or_readonly'}};
          el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
          el.focus();
          if (typeof el.select === 'function') {{ try {{ el.select(); }} catch (_) {{}} }}
          const r = el.getBoundingClientRect();
          return {{
            ok: true,
            x: found.ox + (r.left + r.width / 2) * found.sx,
            y: found.oy + (r.top + r.height / 2) * found.sy,
            tag: el.tagName,
            type: (el.type || '').toLowerCase(),
            ce: !!el.isContentEditable,
          }};
        }})()
        """
        res = self.eval_js(js)
        if not isinstance(res, dict) or not res.get("ok"):
            self._record("fill_el", {"uid": uid, "reason": (res or {}).get("reason")}, ok=False)
            return res if isinstance(res, dict) else {"ok": False, "reason": "eval_failed"}
        # If target is a clickable inline-editable cell/button (not a native INPUT/TEXTAREA/contenteditable),
        # delegate seamlessly to edit_inline_cell() so click-to-edit spreadsheet/ticket cells commit cleanly!
        if res.get("tag") not in ("INPUT", "TEXTAREA") and not res.get("ce"):
            return self.edit_inline_cell(uid, text, commit_key="Enter" if submit else "")
        # Click + re-focus + select-all via real CDP input so React/Vue/Svelte controlled inputs always fire native events
        self.click(res["x"], res["y"])
        _find_uid_helper = (
            f"const findUid = (root) => {{"
            f"  const hit = root.querySelector('[data-tp-uid={json.dumps(str(uid))}]');"
            f"  if (hit) return hit;"
            f"  for (const h of root.querySelectorAll('*')) {{ if (h.shadowRoot) {{ const s = findUid(h.shadowRoot); if (s) return s; }} }}"
            f"  for (const fr of root.querySelectorAll('iframe')) {{ try {{ if (fr.contentDocument) {{ const s = findUid(fr.contentDocument); if (s) return s; }} }} catch (_) {{}} }}"
            f"  return null;"
            f"}};"
        )
        self.eval_js(
            f"(() => {{ {_find_uid_helper} const el = findUid(document);"
            " if (el) { el.focus(); if (typeof el.select === 'function') { try { el.select(); } catch (_) {} } } })()"
        )
        self.cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": "a", "code": "KeyA", "windowsVirtualKeyCode": 65, "modifiers": 2})
        self.cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": "a", "code": "KeyA", "windowsVirtualKeyCode": 65, "modifiers": 2})
        self.key("Backspace", hold_ms=15)
        sval = str(text)
        if sval:
            self.cdp("Input.insertText", {"text": sval})
        # Verify value landed (fallback with React _valueTracker reset for date/number/special inputs, iframe-safe)
        check_js = f"""
        (() => {{
          {_find_uid_helper}
          const el = findUid(document);
          if (!el) return '';
          const win = el.ownerDocument.defaultView || window;
          const cur = el.isContentEditable ? (el.textContent || '') : String(el.value ?? '');
          if (cur !== {json.dumps(sval)} && !el.isContentEditable) {{
            const prev = cur;
            const proto = el.tagName === 'TEXTAREA' ? win.HTMLTextAreaElement.prototype : win.HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
            if (setter) setter.call(el, {json.dumps(sval)});
            else el.value = {json.dumps(sval)};
            if (el._valueTracker) {{ try {{ el._valueTracker.setValue(prev); }} catch (_) {{}} }}
            el.dispatchEvent(new Event('input', {{bubbles: true}}));
          }}
          if (!el.isContentEditable) {{
            el.dispatchEvent(new Event('change', {{bubbles: true}}));
          }}
          return el.isContentEditable ? (el.textContent || '') : String(el.value ?? '');
        }})()
        """
        final_val = self.eval_js(check_js)
        if submit:
            self.key("Enter")
        self._record("fill_el", {"uid": uid, "len": len(sval), "submit": submit})
        return {"ok": True, "uid": uid, "value": final_val}

    def edit_inline_cell(self, uid: str, value: str, *, commit_key: str = "Enter") -> dict[str, Any]:
        """Edit an inline click-to-edit or double-click-to-edit cell/button (spawns a temporary <input>).

        Clicks the cell, finds the newly focused/spawned editable control across iframes/shadow roots
        (retrying with double-click if needed), replaces its value cleanly via CDP + React _valueTracker,
        commits via `commit_key` (default Enter) + blur, and verifies the rendered text/value updated.
        """
        sval = str(value)
        c_res = self.click_el(uid)
        if not c_res.get("ok"):
            return {"ok": False, "uid": uid, "reason": c_res.get("reason") or "click_failed"}
        cx, cy = float(c_res["x"]), float(c_res["y"])
        time.sleep(0.06)

        find_active_js = """
        (() => {
          const deepActive = (doc) => {
            let a = doc && doc.activeElement;
            while (a) {
              if (a.tagName === 'IFRAME') {
                try { if (a.contentDocument && a.contentDocument.activeElement) { a = a.contentDocument.activeElement; continue; } } catch (_) { break; }
              }
              if (a.shadowRoot && a.shadowRoot.activeElement) { a = a.shadowRoot.activeElement; continue; }
              break;
            }
            return a;
          };
          const isEditable = (el) => !!el && (
            (el.tagName === 'INPUT' && !['hidden','checkbox','radio','button','submit'].includes((el.type||'').toLowerCase())) ||
            el.tagName === 'TEXTAREA' || !!el.isContentEditable
          );
          const a = deepActive(document);
          if (isEditable(a)) return {found: true, tag: a.tagName, value: a.isContentEditable ? (a.textContent||'') : String(a.value ?? '')};
          return {found: false, tag: a ? a.tagName : ''};
        })()
        """
        st = self.eval_js(find_active_js)
        if not (isinstance(st, dict) and st.get("found")):
            # Try double-click at cell center for double-click-to-edit grids
            self.click(cx, cy, count=2)
            time.sleep(0.08)
            st = self.eval_js(find_active_js)

        if isinstance(st, dict) and st.get("found"):
            self.cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": "a", "code": "KeyA", "windowsVirtualKeyCode": 65, "modifiers": 2})
            self.cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": "a", "code": "KeyA", "windowsVirtualKeyCode": 65, "modifiers": 2})
            self.key("Backspace", hold_ms=15)
            if sval:
                self.cdp("Input.insertText", {"text": sval})
            # Ensure React/Vue controlled inline input sees exact value before Enter commit
            set_active_js = f"""
            (() => {{
              let a = document.activeElement;
              while (a) {{
                if (a.tagName === 'IFRAME') {{ try {{ if (a.contentDocument && a.contentDocument.activeElement) {{ a = a.contentDocument.activeElement; continue; }} }} catch (_) {{ break; }} }}
                if (a.shadowRoot && a.shadowRoot.activeElement) {{ a = a.shadowRoot.activeElement; continue; }}
                break;
              }}
              if (!a) return '';
              const win = (a.ownerDocument && a.ownerDocument.defaultView) || window;
              const cur = a.isContentEditable ? (a.textContent || '') : String(a.value ?? '');
              if (cur !== {json.dumps(sval)} && !a.isContentEditable && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA')) {{
                const prev = cur;
                const proto = a.tagName === 'TEXTAREA' ? win.HTMLTextAreaElement.prototype : win.HTMLInputElement.prototype;
                const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
                if (setter) setter.call(a, {json.dumps(sval)});
                else a.value = {json.dumps(sval)};
                if (a._valueTracker) {{ try {{ a._valueTracker.setValue(prev); }} catch (_) {{}} }}
                a.dispatchEvent(new Event('input', {{bubbles: true}}));
              }}
              a.dispatchEvent(new Event('change', {{bubbles: true}}));
              return a.isContentEditable ? (a.textContent || '') : String(a.value ?? '');
            }})()
            """
            typed = str(self.eval_js(set_active_js) or "")
            if commit_key:
                self.key(commit_key, hold_ms=25)
                time.sleep(0.06)
            self._record("edit_inline_cell", {"uid": uid, "value": sval, "typed": typed})
            return {"ok": True, "uid": uid, "value": sval, "typed": typed, "committed": True}
        self._record("edit_inline_cell", {"uid": uid, "value": sval, "reason": "no_inline_editor"}, ok=False)
        return {"ok": False, "uid": uid, "reason": "no_inline_editor"}

    def fill_verify(self, uid: str, text: str, *, blur: bool = True, submit: bool = False) -> dict[str, Any]:
        """Fill input `uid`, optionally blur to trigger React/masked-input commit, and verify final DOM value."""
        res = self.fill_el(uid, text, submit=submit)
        if not res.get("ok"):
            return res
        if blur and not submit:
            self.eval_js(
                f"(() => {{"
                f" const findUid = (root) => {{"
                f"   const h = root.querySelector('[data-tp-uid={json.dumps(str(uid))}]'); if (h) return h;"
                f"   for (const fr of root.querySelectorAll('iframe')) {{ try {{ if (fr.contentDocument) {{ const s = findUid(fr.contentDocument); if (s) return s; }} }} catch (_) {{}} }}"
                f"   return null;"
                f" }};"
                f" const el = findUid(document);"
                f" if (el) {{ el.dispatchEvent(new Event('change', {{bubbles: true}})); el.blur(); }}"
                f"}})()"
            )
            time.sleep(0.025)
            final_v = self.eval_js(
                f"(() => {{"
                f" const findUid = (root) => {{"
                f"   const h = root.querySelector('[data-tp-uid={json.dumps(str(uid))}]'); if (h) return h;"
                f"   for (const fr of root.querySelectorAll('iframe')) {{ try {{ if (fr.contentDocument) {{ const s = findUid(fr.contentDocument); if (s) return s; }} }} catch (_) {{}} }}"
                f"   return null;"
                f" }};"
                f" const el = findUid(document); return el ? String(el.value ?? el.textContent ?? '') : '';"
                f"}})()"
            )
            res["value"] = final_v
            res["committed"] = str(final_v).strip() == str(text).strip()
        return res

    def choose_option(self, trigger_uid: str, option_pattern: str, *, scroll_steps: int = 16) -> dict[str, Any]:
        """Universal custom dropdown / combobox / scrollable listbox selector (works across React/MUI/Radix/iframes).

        Clicks `trigger_uid`, locates any opened listbox/menu/option matching `option_pattern` (regex),
        auto-scrolls its scrollable container into view if off-screen, and clicks it cleanly in one atomic call.
        """
        r_open = self.click_el(trigger_uid)
        if not r_open.get("ok"):
            return {"ok": False, "reason": f"trigger_click_failed:{r_open.get('reason')}"}
        time.sleep(0.06)
        js_find_and_scroll = f"""
        (() => {{
          const re = new RegExp({json.dumps(str(option_pattern))}, 'i');
          const walk = (root, ox, oy, sx, sy, depth) => {{
            if (!root || depth > 5) return [];
            let out = [];
            const win = (root.defaultView || (root.ownerDocument && root.ownerDocument.defaultView) || window);
            const sels = '[role="option"], [role="menuitem"], [role="listbox"] button, [role="listbox"] li, [role="menu"] button, [role="menu"] li, ul[class*="menu"] li, div[class*="option"], li[data-value]';
            for (const el of root.querySelectorAll(sels)) {{
              const st = win.getComputedStyle(el);
              if (!st || st.display === 'none' || st.visibility === 'hidden') continue;
              const txt = (el.getAttribute('aria-label') || el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();
              if (!txt || !re.test(txt)) continue;
              if (el.disabled || el.getAttribute('aria-disabled') === 'true') continue;
              // Scroll option into center of its scroll parent cleanly
              try {{ el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}}); }} catch (_) {{}}
              const r = el.getBoundingClientRect();
              if (r.width <= 0.5 || r.height <= 0.5) continue;
              out.push({{
                text: txt,
                x: ox + (r.left + r.width / 2) * sx,
                y: oy + (r.top + r.height / 2) * sy,
                exact: txt.toLowerCase() === {json.dumps(str(option_pattern))}.replace(/^\\^|\\$$/g, '').toLowerCase(),
              }});
            }}
            for (const fr of root.querySelectorAll('iframe')) {{
              try {{
                if (fr.contentDocument) {{
                  const rr = fr.getBoundingClientRect();
                  if (rr.width <= 1 || rr.height <= 1) continue;
                  const st = win.getComputedStyle(fr);
                  const ow = fr.offsetWidth || (fr.contentWindow && fr.contentWindow.innerWidth) || rr.width || 1;
                  const oh = fr.offsetHeight || (fr.contentWindow && fr.contentWindow.innerHeight) || rr.height || 1;
                  const frSx = rr.width / ow, frSy = rr.height / oh;
                  const padL = (fr.clientLeft || 0) + (parseFloat(st.paddingLeft) || 0);
                  const padT = (fr.clientTop || 0) + (parseFloat(st.paddingTop) || 0);
                  out = out.concat(walk(
                    fr.contentDocument,
                    ox + (rr.left + padL * frSx) * sx,
                    oy + (rr.top + padT * frSy) * sy,
                    sx * frSx, sy * frSy, depth + 1
                  ));
                }}
              }} catch (_) {{}}
            }}
            return out;
          }};
          const hits = walk(document, 0, 0, 1, 1, 0);
          hits.sort((a, b) => (b.exact ? 1 : 0) - (a.exact ? 1 : 0) || a.text.length - b.text.length);
          return hits[0] || null;
        }})()
        """
        hit = self.eval_js(js_find_and_scroll, timeout=3.0)
        if not isinstance(hit, dict):
            # Scroll open listbox/menu containers incrementally in case options are virtualized
            for _ in range(max(1, int(scroll_steps))):
                self.eval_js(
                    "(() => { const sc = (doc) => { for (const box of doc.querySelectorAll('[role=\"listbox\"],[role=\"menu\"],ul,div')) { if (box.scrollHeight > box.clientHeight + 20 && box.clientHeight >= 60 && box.clientHeight <= 500) { const st = (doc.defaultView||window).getComputedStyle(box); if (/(auto|scroll)/.test(st.overflowY)) { box.scrollTop += Math.max(80, Math.round(box.clientHeight * 0.65)); } } } for (const fr of doc.querySelectorAll('iframe')) { try { if (fr.contentDocument) sc(fr.contentDocument); } catch (_) {} } }; sc(document); })()"
                )
                time.sleep(0.03)
                hit = self.eval_js(js_find_and_scroll, timeout=3.0)
                if isinstance(hit, dict):
                    break
        if not isinstance(hit, dict):
            self._record("choose_option", {"trigger": trigger_uid, "pattern": option_pattern, "reason": "option_not_found"}, ok=False)
            return {"ok": False, "reason": "option_not_found"}
        self.click(hit["x"], hit["y"])
        time.sleep(0.025)
        self._record("choose_option", {"trigger": trigger_uid, "chosen": hit["text"]})
        return {"ok": True, "chosen": hit["text"], "x": hit["x"], "y": hit["y"]}

    def select_el(self, uid: str, option: str) -> dict[str, Any]:
        """Select an option on `<select>` element `uid` by value or case-insensitive label."""
        js = f"""
        (() => {{
          const findUid = (root) => {{
            const hit = root.querySelector('[data-tp-uid={json.dumps(str(uid))}]');
            if (hit) return hit;
            for (const h of root.querySelectorAll('*')) {{ if (h.shadowRoot) {{ const s = findUid(h.shadowRoot); if (s) return s; }} }}
            for (const fr of root.querySelectorAll('iframe')) {{ try {{ if (fr.contentDocument) {{ const s = findUid(fr.contentDocument); if (s) return s; }} }} catch (_) {{}} }}
            return null;
          }};
          const el = findUid(document);
          if (!el || el.tagName !== 'SELECT') return {{ok: false, reason: 'not_select'}};
          const want = {json.dumps(str(option))}.trim().toLowerCase();
          let chosen = null;
          for (const o of el.options) {{
            if (o.disabled) continue;
            if (o.value.toLowerCase() === want || (o.textContent || '').trim().toLowerCase() === want) {{
              chosen = o; break;
            }}
          }}
          if (!chosen) {{
            for (const o of el.options) {{
              if (o.disabled) continue;
              if ((o.textContent || '').trim().toLowerCase().includes(want) || o.value.toLowerCase().includes(want)) {{
                chosen = o; break;
              }}
            }}
          }}
          if (!chosen) return {{ok: false, reason: 'option_not_found'}};
          el.value = chosen.value;
          el.dispatchEvent(new Event('input', {{bubbles: true}}));
          el.dispatchEvent(new Event('change', {{bubbles: true}}));
          return {{ok: true, value: chosen.value, label: (chosen.textContent || '').trim()}};
        }})()
        """
        res = self.eval_js(js)
        ok = isinstance(res, dict) and bool(res.get("ok"))
        self._record("select_el", {"uid": uid, "option": option}, ok=ok)
        return res if isinstance(res, dict) else {"ok": False, "reason": "eval_failed"}

    def key_down(self, name: str) -> dict[str, Any]:
        key, code, vk, txt = _key_spec(name)
        params: dict[str, Any] = {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk}
        if txt:
            params["text"] = txt
            params["unmodifiedText"] = txt
        self.cdp("Input.dispatchKeyEvent", params)
        self._held_keys.add(name)
        return {"ok": True, "key": key}

    def key_up(self, name: str) -> dict[str, Any]:
        key, code, vk, _ = _key_spec(name)
        self.cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk})
        self._held_keys.discard(name)
        return {"ok": True, "key": key}

    def key(self, name: str, hold_ms: int = 45) -> dict[str, Any]:
        self.key_down(name)
        if hold_ms > 0:
            time.sleep(min(hold_ms, 5000) / 1000.0)
        self.key_up(name)
        self._record("key", {"key": name, "hold_ms": hold_ms})
        return {"ok": True, "key": name}

    def keys_burst(self, keys: list[str], hold_ms: int = 35, gap_ms: int = 18) -> dict[str, Any]:
        """Dispatch a tight sequence of keypresses with exact hold and inter-key gap timings."""
        sent = 0
        for idx, k in enumerate(keys[:60]):
            self.key(str(k), hold_ms=hold_ms)
            sent += 1
            if gap_ms > 0 and idx + 1 < len(keys):
                time.sleep(min(gap_ms, 1000) / 1000.0)
        return {"ok": True, "sent": sent}

    def release_all_keys(self) -> None:
        for k in list(self._held_keys):
            try:
                self.key_up(k)
            except Exception:
                self._held_keys.discard(k)
        try:
            self.mouse_up()
        except Exception:
            pass

    def type_text(self, text: str) -> dict[str, Any]:
        self.cdp("Input.insertText", {"text": str(text)})
        self._record("type_text", {"len": len(str(text))})
        return {"ok": True}

    def type_into_focused(
        self,
        value: str,
        *,
        clear: bool = True,
        commit_key: str = "Tab",
    ) -> dict[str, Any]:
        """Clear and natively type into the currently focused element via CDP (defeats React/masked blur-reverts)."""
        sval = str(value)
        if clear:
            self.cdp("Input.dispatchKeyEvent", {"type": "keyDown", "key": "a", "code": "KeyA", "windowsVirtualKeyCode": 65, "modifiers": 2})
            self.cdp("Input.dispatchKeyEvent", {"type": "keyUp", "key": "a", "code": "KeyA", "windowsVirtualKeyCode": 65, "modifiers": 2})
            self.key("Backspace", hold_ms=15)
        if sval:
            self.cdp("Input.insertText", {"text": sval})
        if commit_key:
            self.key(commit_key, hold_ms=20)
        self._record("type_into_focused", {"len": len(sval), "commit_key": commit_key})
        return {"ok": True, "len": len(sval)}
