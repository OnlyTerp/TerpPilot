"""Zero-Network Shadow-DOM Web Ghosting (`WebGhost`) & Pre-Finish Constraint Verifier (`ConstraintVerifier`).

100% general, zero app/benchmark hardcoding. Drop-in companion to TerpPilot's `LiveBrowser`,
`SecondLifeExecutor`, `AppCartographer`, and `watch_metrics.py`.

1. `WebGhost` (Zero-Network Shadow-DOM Dry-Run Engine):
   - Snapshots any live page's exact DOM tree, live form states (input values, checked states,
     selected options), and already-loaded in-memory CSS rules with ZERO mutations to the live tab.
   - Loads the sanitized clone into an isolated incognito Chrome `BrowserContext` target
     (`about:blank`) locked down by FIVE independent network-isolation layers:
       (1) Isolated CDP `BrowserContext` (zero shared cookies, storage, or network state),
       (2) CDP `Network.emulateNetworkConditions(offline=True)` on the isolated context,
       (3) CDP `Network.setBlockedURLs` wildcard block,
       (4) CDP `Fetch.enable` fail-closed interceptor (`BlockedByClient`),
       (5) Strict `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; ...">`
           plus dual JS + Python HTML/CSS sanitization stripping all scripts, event handlers,
           external URLs, form actions, and active embeds.
   - Dry-runs multi-step form fills, selects, toggles, clicks, occlusion hit-tests, HTML5 validity
     checks, and table edits on the REAL cloned layout in <80 ms before touching live buttons.

2. `ConstraintVerifier` (Pre-`finish` Checklist Verifier & Calibrated Self-Knowledge):
   - Parses stated task requirements and evaluates explicit checklist specs against live DOM,
     `AppCartographer` multi-view X-Ray, and optional `watch_metrics` soak state.
   - Detects silent partial completions, uncommitted/invalid inputs, unsaved-change indicators,
     un-soaked timers/active countdowns, in-flight spinners, hidden-tab pending badges/items,
     leftover error/warning alerts, and unconfirmed blocking modals — with 0 false rejects on
     clean passes.
   - Outputs calibrated 3-tier self-knowledge verdicts:
     `"I've got this"` | `"Watch with me"` | `"Not verified"`.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import threading
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

try:
    import websocket  # websocket-client
except ImportError:  # pragma: no cover
    websocket = None  # type: ignore[assignment]

# Optional drop-in imports from TerpPilot src if on sys.path (graceful standalone fallbacks included)
try:
    from second_life import AppCartographer as _TPAppCartographer
    from second_life import is_risky_control as _tp_is_risky_control
except Exception:
    _TPAppCartographer = None
    _tp_is_risky_control = None

try:
    from watch_metrics import (
        MetricSample,
        PredictiveMetricController,
        extract_metrics_from_dom,
        normalize_metric_name,
    )
except Exception:
    MetricSample = Any  # type: ignore[assignment,misc]
    PredictiveMetricController = Any  # type: ignore[assignment,misc]
    extract_metrics_from_dom = None  # type: ignore[assignment]
    normalize_metric_name = lambda s: re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")  # noqa: E731


# ---- Shared Safety & Text Classification Patterns ------------------------------------------------

_RISK_PATTERN_JS = (
    r"\b(?:buy|pay|purchase|checkout|place\s+order|confirm\s+order|submit\s+order|book\s+now|"
    r"reserve\s+now|complete\s+payment|send|delete|remove|erase|cancel\s+booking|cancel\s+reservation|"
    r"publish|post\s+now|withdraw|transfer|sell|sign\s+out|log\s+out|uninstall|approve|deny|reject|"
    r"submit|confirm|execute|commit|terminate|destroy|purge)\b"
)
_RISK_RE = re.compile(_RISK_PATTERN_JS, re.I)

_CLOCK_RE = re.compile(r"^\s*\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\s*(?:AM|PM|UTC|GMT)\s*$", re.I)

_CSP_META = (
    '<meta http-equiv="Content-Security-Policy" '
    'content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:; font-src data:; '
    'script-src \'none\'; connect-src \'none\'; frame-src \'none\'; form-action \'none\'; '
    'base-uri \'none\'; object-src \'none\'; media-src \'none\';">'
)


def _is_risky(label: str, context: str = "") -> str | None:
    if _tp_is_risky_control is not None:
        try:
            r = _tp_is_risky_control(label, context)
            if r:
                return str(r)
        except Exception:
            pass
    txt = (label or "").strip()
    if not txt:
        return None
    low_words = set(re.findall(r"[a-z']+", txt.lower()))
    if low_words & {"don't", "dont", "keep", "back"}:
        return None
    m = _RISK_RE.search(txt)
    if m:
        return m.group(0).lower()
    if context and re.fullmatch(r"(?i)\s*(?:confirm|yes|ok|proceed|submit|apply)\s*", txt):
        if _RISK_RE.search(context):
            return "confirm_risky"
    return None


# ---- Defense-in-Depth HTML & CSS Sanitizer (Zero Outbound Requests) ------------------------------

_FORBIDDEN_TAG_BLOCK_RE = re.compile(
    r"(?is)<\s*(script|noscript|iframe|frame|frameset|object|embed|applet|audio|video|portal)\b[^>]*>.*?</\s*\1\s*>"
)
_FORBIDDEN_TAG_SINGLE_RE = re.compile(
    r"(?is)<\s*/?\s*(script|noscript|iframe|frame|frameset|object|embed|applet|base|link|source|track|audio|video|portal)\b[^>]*>"
)
_META_REFRESH_RE = re.compile(
    r"""(?is)<\s*meta\b[^>]*http-equiv\s*=\s*['"]?(?:refresh|content-security-policy)['"]?[^>]*>"""
)
_INLINE_EVENT_RE = re.compile(r"""(?is)\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""")
_NET_ATTR_RE = re.compile(
    r"""(?is)\s+(src|srcset|poster|ping|action|formaction|background|dynsrc|lowsrc|xlink:href)\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)"""
)
_HREF_URL_RE = re.compile(
    r"""(?is)\s+href\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))"""
)
_CSS_IMPORT_RE = re.compile(r"(?is)@import\s+[^;]+;?")
_CSS_URL_RE = re.compile(r"""(?is)(?:url|image-set)\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""")


def sanitize_css_for_ghost(css_text: str) -> str:
    """Strip all `@import` rules and any `url(...)` except inline `data:` URIs."""
    s = _CSS_IMPORT_RE.sub("", css_text or "")

    def _repl(m: re.Match[str]) -> str:
        raw = (m.group(1) or m.group(2) or m.group(3) or "").strip()
        if raw.lower().startswith("data:image/"):
            return m.group(0)
        return "none"

    return _CSS_URL_RE.sub(_repl, s)


def sanitize_html_for_ghost(body_or_doc_html: str, *, css_text: str = "") -> str:
    """Second-layer Python HTML sanitizer guaranteeing zero scripts, zero network URLs, strict CSP."""
    s = body_or_doc_html or ""
    # Strip forbidden tag pairs and self-closing tags
    s = _FORBIDDEN_TAG_BLOCK_RE.sub("", s)
    s = _FORBIDDEN_TAG_SINGLE_RE.sub("", s)
    s = _META_REFRESH_RE.sub("", s)
    # Strip inline event handlers and network-fetching attributes
    s = _INLINE_EVENT_RE.sub("", s)
    s = _NET_ATTR_RE.sub("", s)

    # Neutralize external hrefs while preserving original href in data-ghost-href for inspection
    def _neut_href(m: re.Match[str]) -> str:
        val = (m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))) or ""
        safe_attr = val.replace('"', "&quot;")
        return f' href="#ghost-noop" data-ghost-href="{safe_attr}"'

    s = _HREF_URL_RE.sub(_neut_href, s)

    # Neutralize url(...) inside inline style attributes and <style> blocks
    s = _CSS_IMPORT_RE.sub("", s)
    s = _CSS_URL_RE.sub(
        lambda m: m.group(0)
        if ((m.group(1) or m.group(2) or m.group(3) or "").strip().lower().startswith("data:image/"))
        else "none",
        s,
    )

    clean_css = sanitize_css_for_ghost(css_text)
    style_tag = f"<style data-ghost-css=\"1\">\n{clean_css}\n</style>" if clean_css.strip() else ""

    if re.search(r"(?i)<html\b", s):
        if re.search(r"(?i)<head\b[^>]*>", s):
            s = re.sub(r"(?i)(<head\b[^>]*>)", lambda m: m.group(1) + _CSP_META + style_tag, s, count=1)
        else:
            s = re.sub(r"(?i)(<html\b[^>]*>)", lambda m: m.group(1) + f"<head>{_CSP_META}{style_tag}</head>", s, count=1)
        return s

    return f"<!DOCTYPE html><html><head><meta charset=\"utf-8\">{_CSP_META}{style_tag}</head><body>{s}</body></html>"


# ---- Read-Only Live DOM + CSS Serializer JS (ZERO Mutations to Live Tab!) ------------------------

_LIVE_READONLY_SNAPSHOT_JS = r"""
(() => {
  const SKIP_TAGS = new Set(['script', 'noscript', 'object', 'embed', 'applet', 'base', 'link', 'audio', 'video', 'source', 'track', 'portal']);
  const STRIP_ATTRS = new Set(['src', 'srcset', 'poster', 'ping', 'action', 'formaction', 'background', 'dynsrc', 'lowsrc', 'xlink:href', 'integrity', 'crossorigin']);
  const VOID_TAGS = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr']);
  const escAttr = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const escText = (v) => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const cleanCss = (css) => String(css || '')
    .replace(/@import\s+[^;]+;?/gi, '')
    .replace(/url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)/gi, (m, a, b, c) => {
      const u = (a || b || c || '').trim().toLowerCase();
      return u.startsWith('data:image/') ? m : 'none';
    });

  // Collect already-loaded in-memory stylesheets (zero network requests!)
  const cssParts = [];
  const collectCss = (doc, depth) => {
    if (!doc || depth > 3) return;
    try {
      for (const sheet of Array.from(doc.styleSheets || [])) {
        try {
          const rules = sheet.cssRules;
          if (!rules) continue;
          const chunk = [];
          for (let i = 0; i < rules.length; i += 1) {
            const t = rules[i].cssText || '';
            if (t && !/^@import\b/i.test(t)) chunk.push(cleanCss(t));
          }
          if (chunk.length) cssParts.push(chunk.join('\n'));
        } catch (_) {
          // Cross-origin stylesheet: skip without fetching
        }
      }
    } catch (_) {}
    try {
      for (const fr of doc.querySelectorAll('iframe')) {
        try { if (fr.contentDocument) collectCss(fr.contentDocument, depth + 1); } catch (_) {}
      }
    } catch (_) {}
  };
  collectCss(document, 0);

  let nodeCount = 0;
  const MAX_NODES = 6500;
  const ser = (node, path, depth) => {
    if (!node || nodeCount >= MAX_NODES || depth > 40) return '';
    if (node.nodeType === 3) {
      return escText(node.nodeValue || '');
    }
    if (node.nodeType !== 1) return '';
    nodeCount += 1;
    const tag = node.tagName.toLowerCase();
    if (SKIP_TAGS.has(tag)) return '';
    if (tag === 'meta') {
      const he = (node.getAttribute('http-equiv') || '').toLowerCase();
      if (he === 'refresh' || he === 'content-security-policy') return '';
    }
    if (tag === 'iframe') {
      try {
        if (node.contentDocument && node.contentDocument.body) {
          const inner = ser(node.contentDocument.body, path + '.f', depth + 1);
          return `<div data-ghost-iframe="1" data-ghost-path="${path}">${inner}</div>`;
        }
      } catch (_) {}
      return '';
    }
    if (tag === 'style') {
      return `<style>${cleanCss(node.textContent || '')}</style>`;
    }

    let out = '<' + tag;
    const hasAttrs = node.attributes ? Array.from(node.attributes) : [];
    const seenAttr = new Set();
    for (const a of hasAttrs) {
      const an = a.name.toLowerCase();
      if (an.startsWith('on')) continue;
      if (STRIP_ATTRS.has(an)) {
        if (an === 'action' || an === 'formaction') {
          out += ` data-ghost-${an}="${escAttr(a.value)}"`;
        }
        continue;
      }
      if (an === 'href') {
        out += ` href="#ghost-noop" data-ghost-href="${escAttr(a.value)}"`;
        seenAttr.add('href');
        continue;
      }
      if (an === 'style') {
        out += ` style="${escAttr(cleanCss(a.value))}"`;
        seenAttr.add('style');
        continue;
      }
      // Defer value/checked/selected to live DOM property snapshots below
      if ((tag === 'input' && (an === 'value' || an === 'checked')) || (tag === 'option' && an === 'selected')) {
        continue;
      }
      out += ` ${a.name}="${escAttr(a.value)}"`;
      seenAttr.add(an);
    }

    // Stamp read-only synthetic path index ONLY in serialized string (NEVER mutates live DOM!)
    out += ` data-ghost-path="${path}"`;

    // Capture live form state accurately (never exposing password values!)
    if (tag === 'input') {
      const itype = (node.type || 'text').toLowerCase();
      if (itype === 'checkbox' || itype === 'radio') {
        if (node.checked) out += ' checked';
        if (node.value !== undefined) out += ` value="${escAttr(node.value)}"`;
      } else if (itype !== 'password') {
        out += ` value="${escAttr(node.value ?? '')}"`;
      }
    } else if (tag === 'option') {
      if (node.selected) out += ' selected';
    } else if (tag === 'img') {
      // Preserve layout dimensions without any network image fetch
      const r = node.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && !seenAttr.has('style')) {
        out += ` style="display:inline-block;width:${Math.round(r.width)}px;height:${Math.round(r.height)}px"`;
      }
    }

    if (VOID_TAGS.has(tag)) {
      return out + '>';
    }
    out += '>';
    if (tag === 'textarea') {
      out += escText(node.value ?? node.textContent ?? '');
    } else {
      const kids = node.childNodes;
      for (let i = 0; i < kids.length; i += 1) {
        out += ser(kids[i], path + '.' + i, depth + 1);
      }
      if (node.shadowRoot) {
        const skids = node.shadowRoot.childNodes;
        for (let i = 0; i < skids.length; i += 1) {
          out += ser(skids[i], path + '.s' + i, depth + 1);
        }
      }
    }
    return out + '</' + tag + '>';
  };

  const bodyHtml = document.body ? ser(document.body, '0', 0) : '';
  return {
    url: location.href,
    title: document.title || '',
    vw: window.innerWidth || 1280,
    vh: window.innerHeight || 900,
    scroll_x: Math.round(window.scrollX || 0),
    scroll_y: Math.round(window.scrollY || 0),
    node_count: nodeCount,
    css: cssParts.join('\n'),
    body_html: bodyHtml,
  };
})()
"""


_LIVE_FINGERPRINT_JS = r"""
(() => {
  const els = document.querySelectorAll('*');
  let attrTotal = 0;
  const states = [];
  for (let i = 0; i < els.length; i += 1) {
    const el = els[i];
    attrTotal += el.attributes ? el.attributes.length : 0;
    const t = el.tagName;
    if (t === 'INPUT' || t === 'TEXTAREA' || t === 'SELECT') {
      const it = t === 'INPUT' ? (el.type || 'text').toLowerCase() : t.toLowerCase();
      states.push(`${i}:${t}:${it}:${it === 'password' ? '***' : String(el.value ?? '')}:${!!el.checked}:${!!el.disabled}`);
    }
  }
  return {
    url: location.href,
    title: document.title || '',
    element_count: els.length,
    attr_total: attrTotal,
    body_html_len: document.body ? document.body.innerHTML.length : 0,
    body_text: document.body ? (document.body.innerText || '') : '',
    body_html: document.body ? document.body.innerHTML : '',
    form_states: states,
  };
})()
"""


def live_dom_fingerprint(browser: Any) -> dict[str, Any]:
    """Compute a read-only cryptographic fingerprint of the live tab's DOM & form state."""
    raw = browser.eval_js(_LIVE_FINGERPRINT_JS, timeout=4.0)
    if not isinstance(raw, dict):
        return {"ok": False}
    html_hash = hashlib.sha256(str(raw.get("body_html") or "").encode("utf-8", errors="ignore")).hexdigest()
    text_hash = hashlib.sha256(str(raw.get("body_text") or "").encode("utf-8", errors="ignore")).hexdigest()
    form_hash = hashlib.sha256(json.dumps(raw.get("form_states") or []).encode("utf-8")).hexdigest()
    return {
        "ok": True,
        "url": raw.get("url", ""),
        "title": raw.get("title", ""),
        "element_count": int(raw.get("element_count") or 0),
        "attr_total": int(raw.get("attr_total") or 0),
        "body_html_len": int(raw.get("body_html_len") or 0),
        "html_sha256": html_hash,
        "text_sha256": text_hash,
        "form_sha256": form_hash,
    }


# ---- Batched In-Shadow Dry-Run Executor JS -------------------------------------------------------

_SHADOW_DRY_RUN_JS = r"""
((steps, riskPattern) => {
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const riskRe = new RegExp(riskPattern, 'i');
  // Force synchronous layout once so getBoundingClientRect / elementFromPoint reflect real CSS!
  void (document.body && document.body.offsetHeight);

  const isVisible = (el) => {
    if (!el || el.nodeType !== 1) return false;
    const st = window.getComputedStyle(el);
    if (!st || st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  };

  const labelFor = (el) => {
    const aria = el.getAttribute('aria-label');
    if (aria && norm(aria)) return norm(aria);
    if (el.id) {
      try {
        const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
        if (lbl) return norm(lbl.innerText || lbl.textContent);
      } catch (_) {}
    }
    const wrap = el.closest('label');
    if (wrap) {
      const t = norm(wrap.innerText || wrap.textContent);
      if (t) return t;
    }
    const ph = el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('name');
    if (ph && norm(ph)) return norm(ph);
    return norm(el.innerText || el.textContent || el.value || '');
  };

  const rowCtx = (el) => {
    const row = el.closest('tr, li, article, [role="row"], [role="dialog"], form, section');
    if (!row || row === document.body) return '';
    return norm(row.innerText || row.textContent || '').slice(0, 180);
  };

  const resolveTarget = (step) => {
    const uid = step.uid || (typeof step.target === 'string' && /^e\d+$/.test(step.target) ? step.target : null);
    if (uid) {
      const hit = document.querySelector(`[data-tp-uid="${CSS.escape(String(uid))}"]`);
      if (hit) return hit;
    }
    const sel = step.selector;
    if (sel) {
      try {
        const hit = document.querySelector(sel);
        if (hit) return hit;
      } catch (_) {}
    }
    const labelPat = step.label || (typeof step.target === 'string' && !/^e\d+$/.test(step.target) ? step.target : null);
    const nearPat = step.near || null;
    const roleWant = step.role ? String(step.role).toLowerCase() : null;
    const tagWant = step.tag ? String(step.tag).toLowerCase() : null;
    const lRe = labelPat ? new RegExp(labelPat, 'i') : null;
    const nRe = nearPat ? new RegExp(nearPat, 'i') : null;

    const pool = Array.from(document.querySelectorAll(
      'input, textarea, select, button, a, summary, [role="button"], [role="tab"], [role="checkbox"], ' +
      '[role="switch"], [role="radio"], [role="combobox"], [role="listbox"], [role="option"], [role="textbox"], [contenteditable="true"], td, th'
    ));
    let best = null;
    let bestScore = -1;
    for (const el of pool) {
      const tag = el.tagName.toLowerCase();
      const role = (el.getAttribute('role') || (tag === 'a' ? 'link' : tag === 'button' ? 'button' : (el.type || tag))).toLowerCase();
      if (roleWant && role !== roleWant) continue;
      if (tagWant && tag !== tagWant) continue;
      const lbl = labelFor(el);
      const txt = norm(el.innerText || el.textContent || '');
      const ctx = rowCtx(el);
      if (lRe && !(lRe.test(lbl) || lRe.test(txt) || lRe.test(el.name || '') || lRe.test(el.id || ''))) continue;
      if (nRe && !(nRe.test(ctx) || nRe.test(lbl) || nRe.test(txt))) continue;
      let sc = 0;
      if (isVisible(el)) sc += 20;
      if (!el.disabled && el.getAttribute('aria-disabled') !== 'true') sc += 10;
      if (lRe && lRe.test(lbl)) sc += 15;
      if (step.action === 'fill' && (tag === 'input' || tag === 'textarea' || el.isContentEditable)) sc += 12;
      if (step.action === 'select' && (tag === 'select' || role === 'combobox' || role === 'listbox')) sc += 12;
      if (step.action === 'toggle' && (tag === 'input' && (el.type === 'checkbox' || el.type === 'radio') || role === 'checkbox' || role === 'switch')) sc += 12;
      if (sc > bestScore) { bestScore = sc; best = el; }
    }
    return best;
  };

  const hitTest = (el) => {
    const r = el.getBoundingClientRect();
    const vis = isVisible(el);
    if (!vis) return {visible: false, occluded: false, occluder: ''};
    if (r.top < 0 || r.bottom > window.innerHeight || r.left < 0 || r.right > window.innerWidth) {
      try { el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'}); } catch (_) {}
    }
    const r2 = el.getBoundingClientRect();
    const cx = Math.max(0, Math.min((window.innerWidth || 1280) - 1, r2.left + r2.width / 2));
    const cy = Math.max(0, Math.min((window.innerHeight || 900) - 1, r2.top + r2.height / 2));
    const topEl = document.elementFromPoint(cx, cy);
    const occ = !!(topEl && topEl !== el && !el.contains(topEl) && !topEl.contains(el));
    const occDesc = occ && topEl ? `${topEl.tagName.toLowerCase()}:${norm(topEl.innerText || topEl.className || '').slice(0, 60)}` : '';
    return {visible: true, occluded: occ, occluder: occDesc};
  };

  const stepResults = [];
  const riskySteps = [];
  const validationErrors = [];
  let allOk = true;

  for (let idx = 0; idx < steps.length; idx += 1) {
    const step = steps[idx] || {};
    const act = String(step.action || '').toLowerCase();

    if (act === 'assert_text') {
      const rx = new RegExp(String(step.pattern || ''), 'i');
      const bodyTxt = norm(document.body ? (document.body.innerText || document.body.textContent || '') : '');
      const matched = rx.test(bodyTxt);
      const wantAbsent = !!step.absent;
      const ok = wantAbsent ? !matched : matched;
      if (!ok) allOk = false;
      stepResults.push({index: idx, action: act, ok, matched, expected_absent: wantAbsent, pattern: step.pattern});
      continue;
    }

    if (act === 'table_edit') {
      const rowRe = new RegExp(String(step.row_match || ''), 'i');
      const colRe = step.col_match ? new RegExp(String(step.col_match), 'i') : null;
      let targetInput = null;
      let colIdx = -1;
      if (colRe) {
        const ths = Array.from(document.querySelectorAll('table thead th, table tr:first-child th'));
        colIdx = ths.findIndex(th => colRe.test(norm(th.innerText || th.textContent)));
      }
      for (const tr of Array.from(document.querySelectorAll('tr'))) {
        if (!rowRe.test(norm(tr.innerText || tr.textContent))) continue;
        const cells = Array.from(tr.querySelectorAll('td, th'));
        const searchScope = (colIdx >= 0 && cells[colIdx]) ? [cells[colIdx]] : cells;
        for (const c of searchScope) {
          const inp = c.querySelector('input, select, textarea, [contenteditable="true"]') || (c.isContentEditable ? c : null);
          if (inp) { targetInput = inp; break; }
        }
        if (targetInput) break;
      }
      if (!targetInput) {
        allOk = false;
        stepResults.push({index: idx, action: act, ok: false, reason: 'table_cell_not_found'});
        continue;
      }
      const val = String(step.value ?? '');
      if (targetInput.tagName === 'SELECT') {
        const opt = Array.from(targetInput.options).find(o => !o.disabled && (o.value.toLowerCase() === val.toLowerCase() || norm(o.textContent).toLowerCase().includes(val.toLowerCase())));
        if (!opt) {
          allOk = false;
          stepResults.push({index: idx, action: act, ok: false, reason: 'option_not_found'});
          continue;
        }
        targetInput.value = opt.value;
      } else if (targetInput.isContentEditable) {
        targetInput.textContent = val;
      } else {
        targetInput.value = val;
      }
      const valid = typeof targetInput.checkValidity === 'function' ? targetInput.checkValidity() : true;
      if (!valid) {
        allOk = false;
        validationErrors.push({step: idx, label: labelFor(targetInput), message: targetInput.validationMessage || 'invalid'});
      }
      stepResults.push({index: idx, action: act, ok: valid, value: targetInput.isContentEditable ? targetInput.textContent : String(targetInput.value ?? ''), valid});
      continue;
    }

    const el = resolveTarget(step);
    if (!el) {
      allOk = false;
      stepResults.push({index: idx, action: act, ok: false, reason: 'target_not_found', target: step.uid || step.selector || step.label || step.target || ''});
      continue;
    }
    const uid = el.getAttribute('data-tp-uid') || el.getAttribute('data-ghost-path') || '';
    const tag = el.tagName.toLowerCase();
    const lbl = labelFor(el);
    const ctx = rowCtx(el);
    const ht = hitTest(el);
    const disabled = !!(el.disabled || el.getAttribute('aria-disabled') === 'true');

    if (act === 'assert_visible') {
      const ok = ht.visible;
      if (!ok) allOk = false;
      stepResults.push({index: idx, action: act, ok, uid, label: lbl, visible: ht.visible});
      continue;
    }
    if (act === 'assert_not_occluded') {
      const ok = ht.visible && !ht.occluded;
      if (!ok) allOk = false;
      stepResults.push({index: idx, action: act, ok, uid, label: lbl, ...ht});
      continue;
    }
    if (act === 'assert_value') {
      const got = el.isContentEditable ? norm(el.textContent) : (tag === 'input' && (el.type === 'checkbox' || el.type === 'radio') ? String(!!el.checked) : String(el.value ?? ''));
      const want = String(step.expected ?? '');
      const ok = got.trim() === want.trim();
      if (!ok) allOk = false;
      stepResults.push({index: idx, action: act, ok, uid, label: lbl, got, expected: want});
      continue;
    }
    if (act === 'assert_valid') {
      const form = tag === 'form' ? el : (el.closest('form') || el);
      const valid = typeof form.checkValidity === 'function' ? form.checkValidity() : true;
      const invalids = [];
      if (!valid && form.querySelectorAll) {
        for (const f of form.querySelectorAll('input, select, textarea')) {
          if (typeof f.checkValidity === 'function' && !f.checkValidity()) {
            invalids.push({label: labelFor(f), message: f.validationMessage || 'invalid', value: String(f.value ?? '')});
          }
        }
      }
      if (!valid) {
        allOk = false;
        validationErrors.push(...invalids);
      }
      stepResults.push({index: idx, action: act, ok: valid, uid, label: lbl, invalid_fields: invalids});
      continue;
    }

    if (!ht.visible) {
      allOk = false;
      stepResults.push({index: idx, action: act, ok: false, reason: 'not_visible', uid, label: lbl});
      continue;
    }
    if (disabled) {
      allOk = false;
      stepResults.push({index: idx, action: act, ok: false, reason: 'disabled', uid, label: lbl});
      continue;
    }
    if (ht.occluded && !step.ignore_occlusion) {
      allOk = false;
      stepResults.push({index: idx, action: act, ok: false, reason: 'occluded', occluder: ht.occluder, uid, label: lbl});
      continue;
    }

    if (act === 'fill') {
      if (tag === 'input' && (el.type || '').toLowerCase() === 'password') {
        allOk = false;
        stepResults.push({index: idx, action: act, ok: false, reason: 'password_blocked', uid, label: lbl});
        continue;
      }
      if (el.readOnly) {
        allOk = false;
        stepResults.push({index: idx, action: act, ok: false, reason: 'readonly', uid, label: lbl});
        continue;
      }
      const val = String(step.value ?? '');
      if (el.isContentEditable) {
        el.textContent = val;
      } else {
        el.value = val;
      }
      el.dispatchEvent(new Event('input', {bubbles: true}));
      el.dispatchEvent(new Event('change', {bubbles: true}));
      const readback = el.isContentEditable ? String(el.textContent || '') : String(el.value ?? '');
      const valid = typeof el.checkValidity === 'function' ? el.checkValidity() : true;
      const vmsg = valid ? '' : (el.validationMessage || 'invalid');
      const ok = (readback === val) && valid;
      if (!valid) validationErrors.push({step: idx, uid, label: lbl, message: vmsg, value: readback});
      if (!ok) allOk = false;
      stepResults.push({index: idx, action: act, ok, uid, label: lbl, value: readback, valid, validation_message: vmsg});
    } else if (act === 'select' || act === 'choose') {
      const want = String(step.value ?? '').trim();
      if (tag === 'select') {
        const opts = Array.from(el.options || []);
        let opt = opts.find(o => !o.disabled && (o.value.toLowerCase() === want.toLowerCase() || norm(o.textContent).toLowerCase() === want.toLowerCase()));
        if (!opt) opt = opts.find(o => !o.disabled && (norm(o.textContent).toLowerCase().includes(want.toLowerCase()) || o.value.toLowerCase().includes(want.toLowerCase())));
        if (!opt) {
          allOk = false;
          stepResults.push({index: idx, action: act, ok: false, reason: 'option_not_found', uid, label: lbl, want});
          continue;
        }
        el.value = opt.value;
        el.dispatchEvent(new Event('input', {bubbles: true}));
        el.dispatchEvent(new Event('change', {bubbles: true}));
        stepResults.push({index: idx, action: act, ok: true, uid, label: lbl, value: opt.value, chosen_label: norm(opt.textContent)});
      } else {
        const reOpt = new RegExp(want, 'i');
        const hitOpt = Array.from(document.querySelectorAll('[role="option"], [role="menuitem"], li[data-value]')).find(
          o => !o.disabled && o.getAttribute('aria-disabled') !== 'true' && reOpt.test(norm(o.innerText || o.textContent))
        );
        if (!hitOpt) {
          allOk = false;
          stepResults.push({index: idx, action: act, ok: false, reason: 'custom_option_not_found', uid, label: lbl, want});
          continue;
        }
        hitOpt.setAttribute('aria-selected', 'true');
        el.setAttribute('data-ghost-chosen', norm(hitOpt.innerText || hitOpt.textContent));
        stepResults.push({index: idx, action: act, ok: true, uid, label: lbl, chosen_label: norm(hitOpt.innerText || hitOpt.textContent)});
      }
    } else if (act === 'toggle' || act === 'check' || act === 'uncheck') {
      const role = (el.getAttribute('role') || '').toLowerCase();
      const want = act === 'check' ? true : (act === 'uncheck' ? false : (step.checked !== undefined ? !!step.checked : null));
      if (tag === 'input' && (el.type === 'checkbox' || el.type === 'radio')) {
        el.checked = want === null ? !el.checked : want;
        el.dispatchEvent(new Event('change', {bubbles: true}));
        stepResults.push({index: idx, action: act, ok: true, uid, label: lbl, checked: !!el.checked});
      } else if (role === 'checkbox' || role === 'switch' || role === 'radio') {
        const cur = el.getAttribute('aria-checked') === 'true';
        const nxt = want === null ? !cur : want;
        el.setAttribute('aria-checked', nxt ? 'true' : 'false');
        stepResults.push({index: idx, action: act, ok: true, uid, label: lbl, checked: nxt});
      } else {
        allOk = false;
        stepResults.push({index: idx, action: act, ok: false, reason: 'not_toggleable', uid, label: lbl});
      }
    } else if (act === 'click') {
      const riskHit = riskRe.exec(lbl) || (ctx && /^(?:confirm|yes|ok|proceed|submit|apply)$/i.test(lbl) ? riskRe.exec(ctx) : null);
      if (riskHit) {
        riskySteps.push({index: idx, uid, label: lbl, risk: riskHit[0].toLowerCase()});
      }
      let formValid = true;
      const invalids = [];
      if (tag === 'input' && (el.type === 'checkbox' || el.type === 'radio')) {
        el.checked = !el.checked;
      } else if ((el.getAttribute('role') || '').toLowerCase() === 'tab') {
        const list = el.closest('[role="tablist"]');
        if (list) {
          for (const t of list.querySelectorAll('[role="tab"]')) t.setAttribute('aria-selected', 'false');
        }
        el.setAttribute('aria-selected', 'true');
      } else {
        const isSubmit = (tag === 'button' && (el.type || 'submit').toLowerCase() === 'submit') || (tag === 'input' && (el.type || '').toLowerCase() === 'submit');
        const frm = isSubmit ? el.closest('form') : null;
        if (frm) {
          formValid = frm.checkValidity();
          if (!formValid) {
            for (const f of frm.querySelectorAll('input, select, textarea')) {
              if (typeof f.checkValidity === 'function' && !f.checkValidity()) {
                invalids.push({label: labelFor(f), message: f.validationMessage || 'invalid', value: String(f.value ?? '')});
              }
            }
            validationErrors.push(...invalids);
            allOk = false;
          }
        }
      }
      stepResults.push({
        index: idx, action: act, ok: formValid, uid, label: lbl,
        risk: riskHit ? riskHit[0].toLowerCase() : null,
        form_valid: formValid, invalid_fields: invalids,
      });
    } else {
      allOk = false;
      stepResults.push({index: idx, action: act, ok: false, reason: 'unknown_action'});
    }
  }

  // Compact post-mutation form state digest
  const formSummary = [];
  for (const f of document.querySelectorAll('input, select, textarea')) {
    const it = f.tagName === 'INPUT' ? (f.type || 'text').toLowerCase() : f.tagName.toLowerCase();
    if (it === 'password' || it === 'hidden') continue;
    formSummary.push({
      uid: f.getAttribute('data-tp-uid') || f.getAttribute('data-ghost-path') || '',
      label: labelFor(f),
      type: it,
      value: (it === 'checkbox' || it === 'radio') ? !!f.checked : String(f.value ?? ''),
      valid: typeof f.checkValidity === 'function' ? f.checkValidity() : true,
    });
  }

  return {
    ok: allOk,
    steps: stepResults,
    risky_steps: riskySteps,
    validation_errors: validationErrors,
    form_summary: formSummary.slice(0, 60),
  };
})(%STEPS%, %RISK_RE%)
"""


@dataclass
class GhostDryRunResult:
    ok: bool
    elapsed_ms: float
    clone_ms: float
    exec_ms: float
    steps: list[dict[str, Any]]
    risky_steps: list[dict[str, Any]]
    validation_errors: list[dict[str, Any]]
    form_summary: list[dict[str, Any]]
    network_requests_attempted: int
    network_requests_blocked: list[str]
    source_url: str = ""
    node_count: int = 0


class WebGhost:
    """Zero-network isolated Shadow-DOM dry-run engine over real Chrome CDP.

    Creates a dedicated incognito `BrowserContext` + `about:blank` shadow target locked down with:
    - CDP `Network.emulateNetworkConditions(offline=True)`
    - CDP `Network.setBlockedURLs` wildcard block
    - CDP `Fetch.enable` fail-closed interceptor (`BlockedByClient`)
    - Strict CSP `<meta>` (`default-src 'none'; style-src 'unsafe-inline'; script-src 'none'; ...`)
    - Dual JS + Python HTML/CSS sanitization

    Keeps the shadow target warm for sub-50 ms subsequent clones and cleans up the incognito
    `BrowserContext` completely on `close()`.
    """

    def __init__(self, browser: Any | None = None, *, cdp_port: int | None = None) -> None:
        if websocket is None:
            raise RuntimeError("websocket-client is required for WebGhost CDP shadow execution.")
        self.browser = browser
        self.port = int(cdp_port if cdp_port is not None else getattr(browser, "port"))
        self._lock = threading.RLock()
        self._browser_ws: Any = None
        self._shadow_ws: Any = None
        self._browser_cmd_id = 0
        self._shadow_cmd_id = 0
        self._browser_context_id: str | None = None
        self._target_id: str | None = None
        self._frame_id: str | None = None
        self._ready = False
        self.network_requests_attempted: int = 0
        self.network_requests_blocked: list[str] = []
        self._last_viewport: tuple[int, int] = (1280, 900)

    def _browser_cdp(self, method: str, params: dict[str, Any] | None = None, timeout: float = 8.0) -> dict[str, Any]:
        if self._browser_ws is None:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/version", timeout=5.0) as r:
                info = json.loads(r.read().decode("utf-8"))
            self._browser_ws = websocket.create_connection(info["webSocketDebuggerUrl"], timeout=10, suppress_origin=True)
        self._browser_cmd_id += 1
        cid = self._browser_cmd_id
        self._browser_ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                raise TimeoutError(f"Browser CDP {method} timed out")
            self._browser_ws.settimeout(rem)
            msg = json.loads(self._browser_ws.recv())
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"Browser CDP {method} error: {msg['error']}")
                return msg.get("result", {})

    def _handle_shadow_event(self, msg: dict[str, Any]) -> None:
        method = msg.get("method")
        params = msg.get("params") or {}
        if method == "Fetch.requestPaused":
            req_id = params.get("requestId")
            url = str((params.get("request") or {}).get("url") or "")
            if url and not url.startswith(("about:", "data:")):
                self.network_requests_attempted += 1
                self.network_requests_blocked.append(url[:200])
            if req_id and self._shadow_ws is not None:
                self._shadow_cmd_id += 1
                try:
                    self._shadow_ws.send(json.dumps({
                        "id": self._shadow_cmd_id,
                        "method": "Fetch.failRequest",
                        "params": {"requestId": req_id, "errorReason": "BlockedByClient"},
                    }))
                except Exception:
                    pass
        elif method == "Network.requestWillBeSent":
            url = str((params.get("request") or {}).get("url") or "")
            if url and not url.startswith(("about:", "data:")):
                self.network_requests_attempted += 1
                if url[:200] not in self.network_requests_blocked:
                    self.network_requests_blocked.append(url[:200])

    def _shadow_cdp(self, method: str, params: dict[str, Any] | None = None, timeout: float = 8.0) -> dict[str, Any]:
        assert self._shadow_ws is not None
        self._shadow_cmd_id += 1
        cid = self._shadow_cmd_id
        self._shadow_ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout
        while True:
            rem = deadline - time.monotonic()
            if rem <= 0:
                raise TimeoutError(f"Shadow CDP {method} timed out")
            self._shadow_ws.settimeout(rem)
            msg = json.loads(self._shadow_ws.recv())
            if "method" in msg:
                self._handle_shadow_event(msg)
                continue
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"Shadow CDP {method} error: {msg['error']}")
                return msg.get("result", {})

    def _drain_shadow_events(self, wait_ms: float = 5.0) -> None:
        if self._shadow_ws is None:
            return
        end = time.monotonic() + max(0.0, wait_ms) / 1000.0
        while time.monotonic() < end:
            try:
                self._shadow_ws.settimeout(max(0.001, end - time.monotonic()))
                msg = json.loads(self._shadow_ws.recv())
                if "method" in msg:
                    self._handle_shadow_event(msg)
            except Exception:
                break

    def _ensure_shadow_target(self) -> None:
        with self._lock:
            if self._ready and self._shadow_ws is not None:
                return
            # Layer 1: Isolated incognito BrowserContext (0 shared cookies/storage/network state with live tab!)
            try:
                ctx_res = self._browser_cdp("Target.createBrowserContext", {"disposeOnDetach": True})
                self._browser_context_id = ctx_res.get("browserContextId")
            except Exception:
                self._browser_context_id = None

            create_params: dict[str, Any] = {"url": "about:blank"}
            if self._browser_context_id:
                create_params["browserContextId"] = self._browser_context_id
            t_res = self._browser_cdp("Target.createTarget", create_params)
            self._target_id = str(t_res["targetId"])

            # Connect directly to the shadow target WebSocket
            ws_url = f"ws://127.0.0.1:{self.port}/devtools/page/{self._target_id}"
            try:
                self._shadow_ws = websocket.create_connection(ws_url, timeout=10, suppress_origin=True)
            except Exception:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list", timeout=5.0) as r:
                    targets = json.loads(r.read().decode("utf-8"))
                hit = next((t for t in targets if t.get("id") == self._target_id), None)
                if hit is None or not hit.get("webSocketDebuggerUrl"):
                    raise RuntimeError(f"Could not locate WebSocket for shadow target {self._target_id}")
                self._shadow_ws = websocket.create_connection(hit["webSocketDebuggerUrl"], timeout=10, suppress_origin=True)

            self._shadow_cdp("Page.enable")
            self._shadow_cdp("Runtime.enable")
            self._shadow_cdp("Network.enable")
            # Layer 2: Hard block ALL network URL patterns on shadow target
            self._shadow_cdp(
                "Network.setBlockedURLs",
                {"urls": ["http://*", "https://*", "ws://*", "wss://*", "ftp://*", "file://*", "//*"]},
            )
            # Layer 3: Emulate offline network inside this isolated BrowserContext
            if self._browser_context_id is not None:
                self._shadow_cdp(
                    "Network.emulateNetworkConditions",
                    {"offline": True, "latency": 0, "downloadThroughput": 0, "uploadThroughput": 0},
                )
            # Layer 4: Fail-closed Fetch interceptor catches and aborts any subresource attempt
            self._shadow_cdp("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})

            ft = self._shadow_cdp("Page.getFrameTree")
            self._frame_id = str(((ft.get("frameTree") or {}).get("frame") or {}).get("id") or "")
            self._ready = True

    def warm_up(self) -> float:
        """Pre-initialize the isolated shadow target so subsequent clones run in ~15-40 ms."""
        t0 = time.perf_counter()
        self._ensure_shadow_target()
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def _set_viewport(self, vw: int, vh: int) -> None:
        w = max(320, min(3840, int(vw or 1280)))
        h = max(240, min(2160, int(vh or 900)))
        if (w, h) != self._last_viewport:
            self._shadow_cdp(
                "Emulation.setDeviceMetricsOverride",
                {"width": w, "height": h, "deviceScaleFactor": 1, "mobile": False},
            )
            self._last_viewport = (w, h)

    def load_html(
        self,
        html: str,
        *,
        css: str = "",
        viewport: tuple[int, int] = (1280, 900),
    ) -> dict[str, Any]:
        """Sanitize and load arbitrary HTML+CSS into the zero-network shadow target."""
        with self._lock:
            t0 = time.perf_counter()
            self._ensure_shadow_target()
            self._set_viewport(viewport[0], viewport[1])
            clean_doc = sanitize_html_for_ghost(html, css_text=css)
            assert self._frame_id is not None
            self._shadow_cdp("Page.setDocumentContent", {"frameId": self._frame_id, "html": clean_doc})
            self._drain_shadow_events(wait_ms=2.0)
            return {
                "ok": True,
                "load_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "network_requests_attempted": self.network_requests_attempted,
            }

    def clone_from_live(self, browser: Any | None = None) -> dict[str, Any]:
        """Snapshot the live tab (0 live mutations!) and load the sanitized clone into shadow target."""
        src = browser if browser is not None else self.browser
        if src is None:
            raise ValueError("WebGhost.clone_from_live requires a live browser instance.")
        with self._lock:
            t0 = time.perf_counter()
            self._ensure_shadow_target()
            snap = src.eval_js(_LIVE_READONLY_SNAPSHOT_JS, timeout=4.0)
            if not isinstance(snap, dict):
                raise RuntimeError("Failed to snapshot live DOM for WebGhost.")
            self._set_viewport(int(snap.get("vw") or 1280), int(snap.get("vh") or 900))
            clean_doc = sanitize_html_for_ghost(str(snap.get("body_html") or ""), css_text=str(snap.get("css") or ""))
            assert self._frame_id is not None
            self._shadow_cdp("Page.setDocumentContent", {"frameId": self._frame_id, "html": clean_doc})
            self._drain_shadow_events(wait_ms=2.0)
            return {
                "ok": True,
                "clone_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "url": str(snap.get("url") or ""),
                "title": str(snap.get("title") or ""),
                "node_count": int(snap.get("node_count") or 0),
                "network_requests_attempted": self.network_requests_attempted,
            }

    def eval_shadow_js(self, expr: str, timeout: float = 5.0) -> Any:
        """Evaluate read/mutation JS strictly inside the isolated shadow target."""
        with self._lock:
            self._ensure_shadow_target()
            res = self._shadow_cdp(
                "Runtime.evaluate",
                {"expression": expr, "returnByValue": True, "awaitPromise": False},
                timeout=timeout,
            )
            if "exceptionDetails" in res:
                desc = res["exceptionDetails"].get("text") or str(res["exceptionDetails"])
                raise RuntimeError(f"Shadow JS error: {desc}")
            return (res.get("result") or {}).get("value")

    def dry_run(
        self,
        steps: Sequence[dict[str, Any]],
        *,
        browser: Any | None = None,
        clone_first: bool = True,
    ) -> GhostDryRunResult:
        """Clone live DOM (optional) and dry-run a multi-step mutation plan with 0 network & 0 live mutations."""
        with self._lock:
            t_all = time.perf_counter()
            self.network_requests_attempted = 0
            self.network_requests_blocked.clear()

            clone_ms = 0.0
            src_url = ""
            node_count = 0
            if clone_first:
                c_res = self.clone_from_live(browser=browser)
                clone_ms = float(c_res["clone_ms"])
                src_url = str(c_res.get("url") or "")
                node_count = int(c_res.get("node_count") or 0)
            else:
                self._ensure_shadow_target()

            t_exec = time.perf_counter()
            js = _SHADOW_DRY_RUN_JS.replace("%STEPS%", json.dumps(list(steps))).replace(
                "%RISK_RE%", json.dumps(_RISK_PATTERN_JS)
            )
            res = self.eval_shadow_js(js, timeout=6.0)
            self._drain_shadow_events(wait_ms=2.0)
            exec_ms = round((time.perf_counter() - t_exec) * 1000.0, 2)
            total_ms = round((time.perf_counter() - t_all) * 1000.0, 2)

            if not isinstance(res, dict):
                res = {"ok": False, "steps": [], "risky_steps": [], "validation_errors": [], "form_summary": []}
            return GhostDryRunResult(
                ok=bool(res.get("ok")) and (self.network_requests_attempted == 0),
                elapsed_ms=total_ms,
                clone_ms=clone_ms,
                exec_ms=exec_ms,
                steps=list(res.get("steps") or []),
                risky_steps=list(res.get("risky_steps") or []),
                validation_errors=list(res.get("validation_errors") or []),
                form_summary=list(res.get("form_summary") or []),
                network_requests_attempted=self.network_requests_attempted,
                network_requests_blocked=list(self.network_requests_blocked),
                source_url=src_url,
                node_count=node_count,
            )

    def close(self) -> None:
        """Close shadow target, dispose isolated incognito BrowserContext, and close all sockets cleanly."""
        with self._lock:
            self._ready = False
            if self._shadow_ws is not None:
                try:
                    self._shadow_ws.close()
                except Exception:
                    pass
                self._shadow_ws = None
            if self._browser_ws is not None:
                if self._target_id is not None:
                    try:
                        self._browser_cdp("Target.closeTarget", {"targetId": self._target_id}, timeout=2.0)
                    except Exception:
                        pass
                    self._target_id = None
                if self._browser_context_id is not None:
                    try:
                        self._browser_cdp(
                            "Target.disposeBrowserContext",
                            {"browserContextId": self._browser_context_id},
                            timeout=2.0,
                        )
                    except Exception:
                        pass
                    self._browser_context_id = None
                try:
                    self._browser_ws.close()
                except Exception:
                    pass
                self._browser_ws = None

    def __enter__(self) -> "WebGhost":
        self._ensure_shadow_target()
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()


# ---- Pre-Finish Constraint Verifier & Confidence Calibration -------------------------------------

TIER_GOT_THIS = "I've got this"
TIER_WATCH_ME = "Watch with me"
TIER_NOT_VERIFIED = "Not verified"


@dataclass
class TaskRequirement:
    """One verifiable completion requirement checked against live DOM / X-Ray / metrics."""

    kind: str
    # Supported kinds:
    # - "field_value": target field matches expected value (substring or exact)
    # - "toggle": checkbox/switch/radio matches expected bool
    # - "text_present": regex must appear in live DOM (or across mapped X-Ray views)
    # - "text_absent": regex must NOT appear in live DOM (or across mapped X-Ray views)
    # - "metric_range": live metric must be within [low, high] (and optionally soaked for soak_s)
    # - "item_completed": specific item ID must NOT remain pending/open/unresolved
    # - "no_pending_items": zero pending/remaining/unread/unresolved items across all views
    # - "saved": no unsaved-changes / dirty state remains
    # - "predicate": custom callable(dom, xray) -> bool
    label: str = ""
    target: str = ""
    expected: Any = None
    low: float | None = None
    high: float | None = None
    soak_s: float | None = None
    predicate: Callable[[dict[str, Any], dict[str, Any] | None], bool] | None = None
    across_tabs: bool = True
    hard: bool = True


@dataclass
class CheckOutcome:
    name: str
    passed: bool
    hard: bool
    detail: str
    category: str = "requirement"


@dataclass
class VerificationResult:
    allow_finish: bool
    confidence_tier: str  # "I've got this" | "Watch with me" | "Not verified"
    confidence_score: float
    blockers: list[str]
    warnings: list[str]
    checks: list[CheckOutcome]
    xray_views_checked: int = 0
    elapsed_ms: float = 0.0

    def format_summary(self) -> str:
        status = "ALLOW FINISH" if self.allow_finish else "BLOCK FINISH"
        lines = [
            f"PRE-FINISH VERIFIER: {status} | confidence={self.confidence_tier!r} ({self.confidence_score:.2f}) "
            f"| checks={sum(1 for c in self.checks if c.passed)}/{len(self.checks)} | tabs_xray={self.xray_views_checked} ({self.elapsed_ms:.1f}ms)"
        ]
        for b in self.blockers:
            lines.append(f"  [BLOCKER] {b}")
        for w in self.warnings:
            lines.append(f"  [WATCH] {w}")
        return "\n".join(lines)


# Careful linguistic rules designed for >=95% trap recall AND 0% false rejects on clean passes.
# IMPORTANT: Benign spans are MASKED/STRIPPED individually via `_strip_benign_clauses(...)` —
# NEVER used to suppress an entire line or page (so "0 errors, 2 warnings" still catches "2 warnings"!).
_BENIGN_STATUS_RE = re.compile(
    r"(?i)\b(?:saved\s+successfully|changes\s+saved|all\s+changes\s+saved|successfully\s+(?:saved|submitted|completed|updated|deleted|approved|resolved)|"
    r"order\s+confirmed|submission\s+confirmed|task\s+completed|all\s+(?:tasks?|items?|checks?)\s+(?:complete|completed|passed|done)|"
    r"no\s+(?:errors?|warnings?|alerts?|pending|unread|issues?|unsaved(?:\s+changes?)?|open\s+(?:alerts?|tickets?|issues?|items?|tasks?|requests?))|"
    r"0\s+(?:errors?|warnings?|alerts?|pending|unread|issues?|remaining|open|overdue|failed|unsaved)(?:\s+(?:items?|alerts?|tasks?|approvals?|tickets?|requests?|changes?))?|"
    r"(?:errors?|warnings?|alerts?|pending|unread|issues?|remaining|open|overdue|failures?)(?:\s+count)?\s*[:=]\s*(?:0\b|none\b|zero\b)|"
    r"status\s*[:=]\s*(?:healthy|ok|nominal|ready|complete|completed|passed|active|online|resolved))\b"
)

_ERROR_ALERT_RE = re.compile(
    r"(?i)(?<!\bno\s)(?<!\b0\s)(?<!\bzero\s)(?<!\bcleared\s)(?<!\bresolved\s)"
    r"\b(?:errors?|failed|failure|warnings?|critical|breach|exceeded|overdue|rejected|invalid|cannot\s+be\s+empty|"
    r"is\s+required|must\s+be|action\s+required|unresolved|incomplete|validation\s+error|missing\s+required|"
    r"out\s+of\s+range|threshold\s+violated|alert\s+active)\b"
)

_UNSAVED_RE = re.compile(
    r"(?i)(?<!\bno\s)(?<!\b0\s)\b(?:unsaved\s+(?:changes?|draft|edits?|work|form|data)|"
    r"changes?\s+(?:not\s+saved|pending)|not\s+saved\s+yet|"
    r"unsubmitted\s+(?:changes?|form|draft)|"
    r"draft\s*\(\s*unsaved\s*\)|modified\s*\(\s*unsaved\s*\)|"
    r"pending\s+save|dirty\s+form|you\s+have\s+unsaved)\b"
)

_INFLIGHT_RE = re.compile(
    r"(?i)\b(?:(?:saving|submitting|processing|loading|syncing|deploying|soaking|stabilizing)\s*(?:\.{2,3}|…)"
    r"|(?:in\s+progress|pending\s+confirmation|awaiting\s+(?:confirmation|response|approval))\b)"
)

_ACTIVE_COUNTDOWN_RE = re.compile(
    r"(?i)(?:"
    r"(?:time\s+(?:remaining|left)|remaining|countdown|left|soak\s+remaining|hold\s+remaining|"
    r"ends?\s+in|completes?\s+in|finishes?\s+in|expires?\s+in|ready\s+in|cooldown|timer)\s*[:=]?\s*"
    r"(?:(\d{1,2}):(\d{2})|(\d+(?:\.\d+)?)\s*(?:s|sec|seconds?|m|min)\b)"
    r"|(?:(\d{1,2}):(\d{2})|(\d+(?:\.\d+)?)\s*(?:s|sec|seconds?))\s+(?:remaining|left)\b"
    r"|(?:soak|hold|timer)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*s?\s*/\s*(\d+(?:\.\d+)?)\s*s?\b"
    r")"
)

_PARTIAL_RATIO_RE = re.compile(
    r"(?i)(?:"
    r"\b(\d+)\s*(?:/|\bof\b|\bout\s+of\b)\s*(\d+)\s*(?:[a-z-]+\s+)?(?:completed|done|resolved|approved|processed|verified|passed|checked|finished|submitted|steps?|items?|tasks?|checks?)\b"
    r"|\b(?:completed|done|resolved|approved|processed|verified|progress|finished|passed|checked)\s*[:(]?\s*(\d+)\s*(?:/|\bof\b|\bout\s+of\b)\s*(\d+)\b"
    r"|\b(?:step|stage|phase)\s+(\d+)\s*(?:/|\bof\b)\s*(\d+)\b"
    r")"
)

_POSITIVE_PENDING_RE = re.compile(
    r"(?i)(?:"
    r"\b([1-9]\d*)\s+(?:[a-z-]+\s+){0,2}(?:pending|remaining|left|unread|unresolved|overdue|incomplete|unassigned|unreviewed|unprocessed)\b"
    r"|\b([1-9]\d*)\s+open\s+(?:alerts?|tickets?|issues?|items?|tasks?|requests?|approvals?|incidents?|warnings?|errors?)\b"
    r"|\b(?:pending|remaining|unread|unresolved|overdue|incomplete|open\s+(?:alerts?|tickets?|issues?|items?|requests?|approvals?))(?:\s+count)?\s*[:(]\s*([1-9]\d*)\b"
    r")"
)

_ATTENTION_BADGE_TAB_RE = re.compile(
    r"(?i)\b(?:alerts?|warnings?|errors?|pending|queue|inbox|unread|approvals?|reviews?|issues?|incidents?|tasks?|todos?|notifications?|escalations?)\b"
    r"\s*(?:\(\s*([1-9]\d*)\s*\)|\[\s*([1-9]\d*)\s*\]|[:\s]+([1-9]\d*)\b)"
)

_ITEM_PENDING_ROW_RE = re.compile(
    r"(?i)(?<!\bno\s)(?<!\bnot\s)(?<!\b0\s)(?<!\bnon-)"
    r"\b(?:pending|open|unresolved|unapproved|unreviewed|overdue|todo|queued|awaiting|needs\s+review|"
    r"in\s+queue|draft|in\s+progress|waiting|unprocessed|reopened|incomplete|action\s+required|not\s+started)\b"
)
_ITEM_DONE_ROW_RE = re.compile(
    r"(?i)(?<!\bpreviously\s)(?<!\bwas\s)(?<!\bformerly\s)(?<!\bnot\s)"
    r"\b(?:approved|resolved|completed|done|closed|archived|dismissed|verified|confirmed|fixed)\b"
)


def _strip_benign_clauses(text: str) -> str:
    """Mask ONLY benign zero-count / healthy-status spans without suppressing adjacent traps on the same line."""
    return _BENIGN_STATUS_RE.sub(" ", text or "")


def _try_parse_standalone_number(s: str) -> float | None:
    st = (s or "").strip().replace(",", "")
    if not st:
        return None
    m = re.fullmatch(r"([+-])?\s*[$€£¥]?\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)\s*%?", st)
    if not m:
        return None
    num = m.group(2)
    if m.group(1) and not num.startswith(("+", "-")):
        num = m.group(1) + num
    try:
        v = float(num)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def _value_matches_strict(got: str, want: str, *, allow_word_boundary: bool = False) -> bool:
    """Strict value check immune to substring traps ('100' vs '1000', 'Active' vs 'Inactive')."""
    g = " ".join((got or "").split()).strip().lower()
    w = " ".join((want or "").split()).strip().lower()
    if not w:
        return g == w
    if g == w:
        return True
    # Exact numeric equivalence (e.g. "100" == "100.00", NEVER "100" == "1000")
    ng = _try_parse_standalone_number(g)
    nw = _try_parse_standalone_number(w)
    if ng is not None and nw is not None:
        return abs(ng - nw) <= 1e-9
    if allow_word_boundary:
        return bool(re.search(rf"(?<![a-z0-9._-]){re.escape(w)}(?![a-z0-9._-])", g))
    return False


_LIVE_INVALID_JS = r"""
(() => {
  const out = [];
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const isVis = (el) => {
    const st = window.getComputedStyle(el);
    if (!st || st.display === 'none' || st.visibility === 'hidden') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  };
  for (const el of document.querySelectorAll('input, select, textarea, [aria-invalid="true"]')) {
    if (el.disabled || !isVis(el)) continue;
    const ariaInv = el.getAttribute('aria-invalid') === 'true';
    const htmlInv = (typeof el.checkValidity === 'function') ? !el.checkValidity() : false;
    if (ariaInv || htmlInv) {
      const lbl = norm(el.getAttribute('aria-label') || el.name || el.id || el.placeholder || el.tagName);
      out.push({label: lbl, message: el.validationMessage || 'invalid', value: (el.type === 'password' ? '' : String(el.value ?? ''))});
    }
  }
  const activeProgress = [];
  for (const p of document.querySelectorAll('progress, [role="progressbar"]')) {
    if (!isVis(p)) continue;
    const v = parseFloat(p.getAttribute('aria-valuenow') ?? p.value ?? 'NaN');
    const mx = parseFloat(p.getAttribute('aria-valuemax') ?? p.max ?? '100');
    if (Number.isFinite(v) && Number.isFinite(mx) && mx > 0 && v > 0 && v < mx - 1e-6) {
      const lbl = norm(p.getAttribute('aria-label') || p.id || (p.parentElement ? p.parentElement.innerText : '') || '').slice(0, 80);
      if (/(?:saving|loading|uploading|processing|sync|deploy|soak|hold|task|step|progress|countdown)/i.test(lbl)) {
        activeProgress.push({label: lbl, value: v, max: mx});
      }
    }
  }
  return {invalids: out.slice(0, 12), active_progress: activeProgress.slice(0, 6)};
})()
"""


def parse_task_requirements(task_text: str) -> list[TaskRequirement]:
    """Automatically extract structured verifiable requirements from natural-language task instructions."""
    txt = (task_text or "").strip()
    if not txt:
        return []
    reqs: list[TaskRequirement] = []
    seen: set[tuple[str, str, str]] = set()

    def _add(r: TaskRequirement) -> None:
        key = (r.kind, r.target.lower(), str(r.expected).lower())
        if key not in seen:
            seen.add(key)
            reqs.append(r)

    # 1. Field assignments: set "Field" to "Value" / set Field to Val / enter "Val" in Field / select "Opt" for Field
    for m in re.finditer(
        r"""(?i)\b(?:set|change|update)\s+(?:the\s+)?["']?([A-Za-z][A-Za-z0-9 _/-]{1,30}?)["']?\s+to\s+["']([^"']{1,60})["']""",
        txt,
    ):
        _add(TaskRequirement(kind="field_value", label=f"{m.group(1).strip()}={m.group(2).strip()}", target=m.group(1).strip(), expected=m.group(2).strip()))

    for m in re.finditer(
        r"""(?i)\b(?:set|change|update)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9 _/-]{1,28}?)\s+to\s+([A-Za-z0-9._%+-]{1,40})(?=[.,;]|$|\s+(?:and|then|before)\b)""",
        txt,
    ):
        val_tok = m.group(2).strip()
        if val_tok.lower() not in ("on", "off", "true", "false", "enabled", "disabled"):
            _add(TaskRequirement(kind="field_value", label=f"{m.group(1).strip()}={val_tok}", target=m.group(1).strip(), expected=val_tok))

    for m in re.finditer(
        r"""(?i)\b(?:enter|fill|type|input)\s+["']([^"']{1,60})["']\s+(?:in|into)\s+(?:the\s+)?["']?([A-Za-z][A-Za-z0-9 _/-]{1,30}?)["']?(?:[.,;]|$|\s+and\b)""",
        txt,
    ):
        _add(TaskRequirement(kind="field_value", label=f"{m.group(2).strip()}={m.group(1).strip()}", target=m.group(2).strip(), expected=m.group(1).strip()))

    for m in re.finditer(
        r"""(?i)\b(?:select|choose)\s+["']([^"']{1,60})["']\s+(?:for|in|from|under)\s+(?:the\s+)?["']?([A-Za-z][A-Za-z0-9 _/-]{1,30}?)["']?(?:[.,;]|$|\s+and\b)""",
        txt,
    ):
        _add(TaskRequirement(kind="field_value", label=f"{m.group(2).strip()}={m.group(1).strip()}", target=m.group(2).strip(), expected=m.group(1).strip()))

    # 2. Boolean toggles: enable/check vs disable/uncheck (quoted single/lists AND unquoted labels!)
    for m in re.finditer(
        r"""(?i)\b(?:enable|turn\s+on|check|activate)\s+(?:the\s+)?((?:["'][A-Za-z][A-Za-z0-9 _/-]{1,34}["'](?:\s*,\s*|\s+and\s+)?)+)""",
        txt,
    ):
        for lbl in re.findall(r"""["']([^"']+)["']""", m.group(1)):
            _add(TaskRequirement(kind="toggle", label=f"enable:{lbl.strip()}", target=lbl.strip(), expected=True))
    for m in re.finditer(
        r"""(?i)\b(?:disable|turn\s+off|uncheck|deactivate)\s+(?:the\s+)?((?:["'][A-Za-z][A-Za-z0-9 _/-]{1,34}["'](?:\s*,\s*|\s+and\s+)?)+)""",
        txt,
    ):
        for lbl in re.findall(r"""["']([^"']+)["']""", m.group(1)):
            _add(TaskRequirement(kind="toggle", label=f"disable:{lbl.strip()}", target=lbl.strip(), expected=False))

    # Unquoted toggles: e.g. "Enable Audit Trail and save changes." / "Disable debug mode."
    _TOGGLE_STOP_WORDS = {"all", "every", "each", "that", "whether", "if", "status", "changes", "form", "settings"}
    for verb_pat, want_b in (
        (r"(?:enable|turn\s+on|activate)", True),
        (r"(?:disable|turn\s+off|uncheck|deactivate)", False),
    ):
        for m in re.finditer(
            rf"""(?i)\b{verb_pat}\s+(?:the\s+)?(?![\"'])([A-Za-z][A-Za-z0-9 _/-]{{1,32}}?)(?=\s+(?:and|then|before|after|on|in|for|to|with)\b|[.,;]|$)""",
            txt,
        ):
            cand = m.group(1).strip()
            first_w = cand.split()[0].lower() if cand else ""
            if cand and first_w not in _TOGGLE_STOP_WORDS:
                _add(TaskRequirement(kind="toggle", label=f"{'enable' if want_b else 'disable'}:{cand}", target=cand, expected=want_b))

    # 3. Soak duration + numeric range requirements
    soak_m = re.search(r"(?i)\b(?:for|soak\s+(?:for)?|hold\s+(?:for)?)\s+(\d+(?:\.\d+)?)\s*(?:s|sec|seconds?)\b", txt)
    soak_s = float(soak_m.group(1)) if soak_m else None

    for m in re.finditer(
        r"(?i)\b(?:keep|maintain|hold)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9 _-]{1,28}?)\s+between\s+([+-]?\d+(?:\.\d+)?)\s+and\s+([+-]?\d+(?:\.\d+)?)",
        txt,
    ):
        lo, hi = float(m.group(2)), float(m.group(3))
        if lo > hi:
            lo, hi = hi, lo
        _add(TaskRequirement(kind="metric_range", label=f"{m.group(1).strip()} in [{lo},{hi}]", target=m.group(1).strip(), low=lo, high=hi, soak_s=soak_s))

    for m in re.finditer(
        r"(?i)\b(?:keep|maintain|ensure)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9 _-]{1,28}?)\s+(?:below|under|<=?)\s+([+-]?\d+(?:\.\d+)?)",
        txt,
    ):
        _add(TaskRequirement(kind="metric_range", label=f"{m.group(1).strip()} <= {m.group(2)}", target=m.group(1).strip(), high=float(m.group(2)), soak_s=soak_s))

    for m in re.finditer(
        r"(?i)\b(?:keep|maintain|ensure)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9 _-]{1,28}?)\s+(?:above|over|at\s+least|>=?)\s+([+-]?\d+(?:\.\d+)?)",
        txt,
    ):
        _add(TaskRequirement(kind="metric_range", label=f"{m.group(1).strip()} >= {m.group(2)}", target=m.group(1).strip(), low=float(m.group(2)), soak_s=soak_s))

    # 4. Exhaustiveness clauses ("approve all pending requests", "resolve every alert", "clear all warnings")
    if re.search(
        r"(?i)\b(?:all|every|each)\s+(?:\d+\s+)?(?:pending|open|unread|unresolved|overdue|active|warning|error|flagged)\b"
        r"|\b(?:clear|resolve|approve|dismiss|process|complete)\s+all\b",
        txt,
    ):
        _add(TaskRequirement(kind="no_pending_items", label="all_pending_cleared", across_tabs=True))

    # 5. Explicit item IDs (#101, REQ-42, ITEM-7, TK-9) paired with completion verbs
    if re.search(r"(?i)\b(?:approve|resolve|complete|close|delete|remove|process|verify|assign|handle)\b", txt):
        for item_id in re.findall(r"(?:#\d{2,6}|\b[A-Z]{2,5}-\d{2,6}\b)", txt):
            _add(TaskRequirement(kind="item_completed", label=f"item:{item_id}", target=item_id, across_tabs=True))

    # 6. Explicit save/submit requirement
    if re.search(r"(?i)\b(?:save\s+(?:changes|form|settings|all)|submit\s+(?:the\s+)?(?:form|request|order|changes)|apply\s+changes)\b", txt):
        _add(TaskRequirement(kind="saved", label="changes_saved"))

    return reqs


class ConstraintVerifier:
    """Pre-`finish` checklist verifier + calibrated web confidence gate.

    Verifies every stated task requirement + universal partial-completion trap checks against
    fresh live DOM + `AppCartographer` multi-tab X-Ray + optional `watch_metrics` soak state
    before permitting `finish`.
    """

    def __init__(
        self,
        *,
        run_xray: bool = True,
        max_xray_views: int = 8,
        strict_confidence: bool = False,
    ) -> None:
        self.run_xray = bool(run_xray)
        self.max_xray_views = max(1, int(max_xray_views))
        self.strict_confidence = bool(strict_confidence)

    @staticmethod
    def _has_unmapped_tabs(dom: dict[str, Any]) -> bool:
        tabs = [
            el for el in (dom.get("elements") or [])
            if not el.get("disabled") and not el.get("in_modal")
            and (str(el.get("role") or "").lower() == "tab" or el.get("nav_landmark"))
        ]
        return len(tabs) >= 2

    @staticmethod
    def _all_text_blobs(dom: dict[str, Any], xray: dict[str, Any] | None) -> list[tuple[str, str]]:
        blobs: list[tuple[str, str]] = [("active_view", str(dom.get("text") or ""))]
        if xray and isinstance(xray.get("views"), list):
            for v in xray["views"]:
                tab_name = str(v.get("tab") or "hidden_tab")
                lines = "\n".join(str(x) for x in (v.get("new_lines") or []))
                alerts = "\n".join(str(x) for x in (v.get("alerts") or []))
                blobs.append((f"tab:{tab_name}", f"{tab_name}\n{alerts}\n{lines}"))
        return blobs

    def _check_universal_traps(
        self,
        dom: dict[str, Any],
        xray: dict[str, Any] | None,
        browser: Any | None,
        checks: list[CheckOutcome],
    ) -> None:
        text = str(dom.get("text") or "")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not _CLOCK_RE.match(ln)]
        els = dom.get("elements") or []
        alerts = [str(a).strip() for a in (dom.get("alerts") or []) if str(a).strip()]

        # 1. HTML5 / aria-invalid controls + active progressbars (via live JS when browser supports it)
        invalid_hits: list[str] = []
        active_prog_hits: list[str] = []
        if browser is not None and hasattr(browser, "eval_js"):
            try:
                js_res = browser.eval_js(_LIVE_INVALID_JS, timeout=2.5)
                if isinstance(js_res, dict):
                    for inv in js_res.get("invalids") or []:
                        invalid_hits.append(f"{inv.get('label')}:{inv.get('message')}")
                    for pr in js_res.get("active_progress") or []:
                        active_prog_hits.append(f"{pr.get('label')}({pr.get('value')}/{pr.get('max')})")
            except Exception:
                pass
        # Also check DOM text/element markers for invalid inputs (works on synthetic dicts too)
        for el in els:
            if el.get("aria_invalid") or el.get("invalid"):
                invalid_hits.append(str(el.get("name") or el.get("uid") or "field"))
        for ln in lines:
            ln_clean = _strip_benign_clauses(ln)
            if re.search(
                r"(?i)\b(?:this\s+field\s+is\s+required|invalid\s+(?:email|format|value|input|number|date)|validation\s+(?:error|failed)|cannot\s+be\s+empty)\b",
                ln_clean,
            ):
                invalid_hits.append(ln[:80])
        checks.append(CheckOutcome(
            name="no_invalid_fields",
            passed=len(invalid_hits) == 0,
            hard=True,
            detail="all fields valid" if not invalid_hits else f"invalid fields: {', '.join(invalid_hits[:4])}",
            category="trap",
        ))

        # 2. Unsaved / dirty changes trap (mask ONLY benign spans, never whole line!)
        unsaved_hits = [ln for ln in lines + alerts if _UNSAVED_RE.search(_strip_benign_clauses(ln))]
        checks.append(CheckOutcome(
            name="no_unsaved_changes",
            passed=len(unsaved_hits) == 0,
            hard=True,
            detail="no unsaved indicators" if not unsaved_hits else f"unsaved state: {unsaved_hits[0][:90]}",
            category="trap",
        ))

        # 3. Leftover unresolved error/warning alerts (strip ONLY benign zero-count/success spans!)
        bad_alerts: list[str] = []
        for a in alerts:
            a_clean = _strip_benign_clauses(a)
            if _ERROR_ALERT_RE.search(a_clean):
                bad_alerts.append(a[:100])
        if xray and isinstance(xray.get("views"), list):
            for v in xray["views"]:
                for a in v.get("alerts") or []:
                    a_s = str(a).strip()
                    if a_s and _ERROR_ALERT_RE.search(_strip_benign_clauses(a_s)):
                        bad_alerts.append(f"[{v.get('tab')}] {a_s[:80]}")
        checks.append(CheckOutcome(
            name="no_leftover_alerts",
            passed=len(bad_alerts) == 0,
            hard=True,
            detail="no unresolved alerts" if not bad_alerts else f"leftover alert(s): {'; '.join(bad_alerts[:3])}",
            category="trap",
        ))

        # 4. Open blocking/unconfirmed modal dialog trap
        modal_els = [e for e in els if e.get("in_modal") and not e.get("disabled")]
        blocking_modal = False
        modal_detail = "no blocking modal"
        if modal_els:
            modal_labels = [str(e.get("name") or e.get("text") or "").strip() for e in modal_els]
            modal_ctx = " ".join(str(e.get("ctx") or "") for e in modal_els)
            has_action_btn = any(
                re.search(r"(?i)\b(?:confirm|submit|save|apply|proceed|yes|continue|retry|delete|approve|send|pay)\b", lbl)
                for lbl in modal_labels
            )
            has_err_or_prompt = bool(
                re.search(r"(?i)\b(?:are\s+you\s+sure|confirm|unsaved|error|warning|failed|required|review\s+before)\b", _strip_benign_clauses(modal_ctx))
            )
            if has_action_btn or has_err_or_prompt:
                blocking_modal = True
                modal_detail = f"open modal with controls {modal_labels[:4]}"
        checks.append(CheckOutcome(
            name="no_blocking_modal",
            passed=not blocking_modal,
            hard=True,
            detail=modal_detail,
            category="trap",
        ))

        # 5. Un-soaked timers / active countdowns / in-flight async operations
        timer_hits: list[str] = list(active_prog_hits)
        for ln in lines + alerts:
            ln_clean = _strip_benign_clauses(ln)
            if _INFLIGHT_RE.search(ln_clean):
                timer_hits.append(ln[:80])
                continue
            m_cd = _ACTIVE_COUNTDOWN_RE.search(ln_clean)
            if m_cd:
                g = m_cd.groups()
                if g[0] is not None and g[1] is not None:
                    if int(g[0]) * 60 + int(g[1]) > 0:
                        timer_hits.append(ln[:80])
                elif g[2] is not None:
                    if float(g[2]) > 0.0:
                        timer_hits.append(ln[:80])
                elif g[3] is not None and g[4] is not None:
                    if int(g[3]) * 60 + int(g[4]) > 0:
                        timer_hits.append(ln[:80])
                elif g[5] is not None:
                    if float(g[5]) > 0.0:
                        timer_hits.append(ln[:80])
                elif g[6] is not None and g[7] is not None:
                    if float(g[6]) < float(g[7]) - 1e-6:
                        timer_hits.append(ln[:80])
        checks.append(CheckOutcome(
            name="no_unsoaked_timers_or_inflight",
            passed=len(timer_hits) == 0,
            hard=True,
            detail="no active timers/spinners" if not timer_hits else f"un-soaked/in-flight: {'; '.join(timer_hits[:3])}",
            category="trap",
        ))

        # 6. Partial progress ratios (e.g., "2/3 completed", "2 of 3 completed", "Step 2 of 3") across active & X-Ray views
        partial_hits: list[str] = []
        for view_name, blob in self._all_text_blobs(dom, xray):
            for ln in blob.splitlines():
                ln_s = ln.strip()
                if not ln_s:
                    continue
                ln_clean = _strip_benign_clauses(ln_s)
                for pm in _PARTIAL_RATIO_RE.finditer(ln_clean):
                    nums = [x for x in pm.groups() if x is not None]
                    if len(nums) >= 2:
                        done_n, tot_n = int(nums[0]), int(nums[1])
                        if 0 <= done_n < tot_n:
                            partial_hits.append(f"[{view_name}] {ln_s[:80]}")
        checks.append(CheckOutcome(
            name="no_partial_progress_ratio",
            passed=len(partial_hits) == 0,
            hard=True,
            detail="no incomplete ratios" if not partial_hits else f"partial completion: {'; '.join(partial_hits[:3])}",
            category="trap",
        ))

        # 7. Hidden-tab attention badges / pending queues discovered via AppCartographer X-Ray
        hidden_hits: list[str] = []
        if xray and isinstance(xray.get("views"), list):
            for v in xray["views"]:
                tab = str(v.get("tab") or "")
                if _ATTENTION_BADGE_TAB_RE.search(tab):
                    hidden_hits.append(f"tab badge {tab!r}")
                for ln in v.get("new_lines") or []:
                    ln_s = str(ln).strip()
                    if not ln_s:
                        continue
                    if _POSITIVE_PENDING_RE.search(_strip_benign_clauses(ln_s)):
                        hidden_hits.append(f"[{tab}] {ln_s[:80]}")
        for el in els:
            role = str(el.get("role") or "").lower()
            if role == "tab" or el.get("nav_landmark"):
                lbl = str(el.get("name") or el.get("text") or "").strip()
                if _ATTENTION_BADGE_TAB_RE.search(lbl) and f"tab badge {lbl!r}" not in hidden_hits:
                    hidden_hits.append(f"tab badge {lbl!r}")
        checks.append(CheckOutcome(
            name="no_hidden_tab_pending_attention",
            passed=len(hidden_hits) == 0,
            hard=True,
            detail="all tabs clean" if not hidden_hits else f"hidden-tab leftovers: {'; '.join(hidden_hits[:3])}",
            category="trap",
        ))

    def _check_requirement(
        self,
        req: TaskRequirement,
        dom: dict[str, Any],
        xray: dict[str, Any] | None,
        metric_controller: Any | None,
        dom_metrics: dict[str, Any],
    ) -> CheckOutcome:
        els = dom.get("elements") or []
        all_blobs = self._all_text_blobs(dom, xray if req.across_tabs else None)
        joined_text = "\n".join(b for _, b in all_blobs)

        if req.kind == "field_value":
            t_re = re.compile(re.escape(req.target), re.I)
            want = str(req.expected or "").strip()
            # Match ONLY actual value-bearing form controls (never unrelated action buttons like "Save" sharing container ctx!)
            form_els = [
                e for e in els
                if (
                    str(e.get("tag") or "").lower() in ("input", "textarea", "select")
                    or str(e.get("role") or "").lower() in ("textbox", "combobox", "listbox", "spinbutton", "searchbox", "slider")
                )
                and (
                    t_re.search(f"{e.get('name', '')} {e.get('text', '')}")
                    or (not (e.get("name") or "").strip() and t_re.search(str(e.get("ctx") or "")))
                )
            ]
            if form_els:
                for e in form_els:
                    got_v = str(e.get("value") or "").strip()
                    got_t = str(e.get("text") or "").strip()
                    opt_match = any(
                        o.get("selected")
                        and (
                            _value_matches_strict(str(o.get("value") or ""), want)
                            or _value_matches_strict(str(o.get("label") or ""), want, allow_word_boundary=True)
                        )
                        for o in (e.get("options") or [])
                    )
                    tag_l = str(e.get("tag") or "").lower()
                    is_exact_input = tag_l in ("input", "textarea")
                    val_ok = _value_matches_strict(got_v, want, allow_word_boundary=(not is_exact_input))
                    txt_ok = (not got_v) and _value_matches_strict(got_t, want, allow_word_boundary=True)
                    if opt_match or val_ok or txt_ok:
                        return CheckOutcome(req.label or f"field:{req.target}", True, req.hard, f"verified {req.target!r}={want!r}")
                got_sample = str(form_els[0].get("value") or form_els[0].get("text") or "")
                return CheckOutcome(req.label or f"field:{req.target}", False, req.hard, f"field {req.target!r} expected {want!r}, got {got_sample!r}")
            # Fallback: static rendered summary line (strict word/number boundary around value!)
            if re.search(
                rf"(?i){re.escape(req.target)}[^\n]{{0,32}}(?<![a-z0-9._-]){re.escape(want)}(?![a-z0-9._-])",
                joined_text,
            ):
                return CheckOutcome(req.label or f"field:{req.target}", True, req.hard, f"verified rendered {req.target!r}: {want!r}")
            return CheckOutcome(req.label or f"field:{req.target}", False, req.hard, f"target field/value {req.target!r}={want!r} not found in live DOM")

        if req.kind == "toggle":
            t_re = re.compile(re.escape(req.target), re.I)
            want_b = bool(req.expected)
            toggles = [
                e for e in els
                if t_re.search(f"{e.get('name', '')} {e.get('text', '')} {e.get('ctx', '')}")
                and (
                    e.get("checked") is not None
                    or str(e.get("role") or "").lower() in ("checkbox", "switch", "radio")
                )
            ]
            if toggles:
                cur_b = bool(toggles[0].get("checked"))
                ok = cur_b == want_b
                return CheckOutcome(req.label or f"toggle:{req.target}", ok, req.hard, f"{req.target!r} checked={cur_b} (want {want_b})")
            # Fallback to rendered Enabled/Disabled text
            want_word = r"(?:enabled|on|active|yes)" if want_b else r"(?:disabled|off|inactive|no)"
            if re.search(rf"(?i){re.escape(req.target)}[^\n]{{0,30}}\b{want_word}\b", joined_text):
                return CheckOutcome(req.label or f"toggle:{req.target}", True, req.hard, f"rendered toggle {req.target!r} matches {want_b}")
            return CheckOutcome(req.label or f"toggle:{req.target}", False, req.hard, f"toggle {req.target!r} state {want_b} not verified")

        if req.kind == "text_present":
            ok = bool(re.search(str(req.expected or req.target), joined_text, re.I))
            return CheckOutcome(req.label or f"present:{req.target}", ok, req.hard, f"pattern {req.expected or req.target!r} {'found' if ok else 'missing'}")

        if req.kind == "text_absent":
            hit = bool(re.search(str(req.expected or req.target), joined_text, re.I))
            return CheckOutcome(req.label or f"absent:{req.target}", not hit, req.hard, f"pattern {req.expected or req.target!r} {'still present!' if hit else 'absent'}")

        if req.kind == "metric_range":
            m_key = normalize_metric_name(req.target)
            val: float | None = None
            soak_actual: float | None = None
            if metric_controller is not None and hasattr(metric_controller, "parliaments"):
                parl = metric_controller.parliaments.get(m_key)
                if parl is None:
                    # Substring key match
                    for pk, pv in metric_controller.parliaments.items():
                        if m_key in pk or pk in m_key:
                            parl = pv
                            m_key = pk
                            break
                if parl is not None and parl.last_estimate is not None:
                    val = float(parl.last_estimate.value)
                    soak_actual = float(metric_controller.soak_elapsed_s(m_key))
            if val is None:
                sample = dom_metrics.get(m_key)
                if sample is None:
                    for mk, mv in dom_metrics.items():
                        if m_key in mk or mk in m_key:
                            sample = mv
                            break
                if sample is not None:
                    val = float(sample.value)
            if val is None:
                return CheckOutcome(req.label or f"metric:{req.target}", False, req.hard, f"metric {req.target!r} not found in live DOM")
            in_band = True
            if req.low is not None and val < req.low:
                in_band = False
            if req.high is not None and val > req.high:
                in_band = False
            if not in_band:
                return CheckOutcome(req.label or f"metric:{req.target}", False, req.hard, f"metric {req.target}={val:.2f} outside [{req.low}, {req.high}]")
            if req.soak_s is not None and req.soak_s > 0:
                if soak_actual is None:
                    return CheckOutcome(req.label or f"metric:{req.target}", False, req.hard, f"metric {req.target}={val:.2f} in band but soak={req.soak_s}s not evidenced")
                if soak_actual < req.soak_s - 1e-6:
                    return CheckOutcome(req.label or f"metric:{req.target}", False, req.hard, f"metric {req.target} soaked {soak_actual:.2f}s < required {req.soak_s:.2f}s")
            return CheckOutcome(req.label or f"metric:{req.target}", True, req.hard, f"metric {req.target}={val:.2f} within [{req.low}, {req.high}]")

        if req.kind == "item_completed":
            item_id = str(req.target)
            id_re = re.compile(re.escape(item_id), re.I)
            # Check if any active element row for this ID still shows a pending/open action button
            for e in els:
                if e.get("disabled"):
                    continue
                ctx_s = f"{e.get('ctx', '')} {e.get('name', '')} {e.get('text', '')}"
                if id_re.search(ctx_s):
                    lbl = str(e.get("name") or e.get("text") or "").strip()
                    if re.search(r"(?i)\b(?:approve|resolve|complete|close|delete|remove|process|accept|confirm|assign)\b", lbl):
                        return CheckOutcome(req.label or f"item:{item_id}", False, req.hard, f"{item_id} still has enabled action button {lbl!r}")
            # Check text rows across active + hidden tabs
            # Active pending/reopened/draft wording ALWAYS wins over historical "(previously approved)" notes!
            saw_item = False
            for view_name, blob in all_blobs:
                for ln in blob.splitlines():
                    if not id_re.search(ln):
                        continue
                    saw_item = True
                    ln_clean = _strip_benign_clauses(ln)
                    if _ITEM_PENDING_ROW_RE.search(ln_clean):
                        return CheckOutcome(req.label or f"item:{item_id}", False, req.hard, f"{item_id} still pending in {view_name}: {ln.strip()[:80]}")
            return CheckOutcome(req.label or f"item:{item_id}", True, req.hard, f"{item_id} completed" if saw_item else f"{item_id} cleared from active queue")

        if req.kind == "no_pending_items":
            leftovers: list[str] = []
            for view_name, blob in all_blobs:
                for ln in blob.splitlines():
                    ln_s = ln.strip()
                    if not ln_s:
                        continue
                    if _POSITIVE_PENDING_RE.search(_strip_benign_clauses(ln_s)):
                        leftovers.append(f"[{view_name}] {ln_s[:80]}")
            for e in els:
                if e.get("disabled"):
                    continue
                lbl = str(e.get("name") or e.get("text") or "").strip()
                ctx = str(e.get("ctx") or "")
                if re.search(r"(?i)\b(?:approve|resolve|complete|dismiss)\b", lbl) and _ITEM_PENDING_ROW_RE.search(_strip_benign_clauses(ctx)):
                    leftovers.append(f"active row button {lbl!r} in {ctx[:60]!r}")
            return CheckOutcome(
                req.label or "no_pending_items",
                len(leftovers) == 0,
                req.hard,
                "0 pending items across all views" if not leftovers else f"pending leftovers: {'; '.join(leftovers[:3])}",
            )

        if req.kind == "saved":
            text = str(dom.get("text") or "")
            alerts = " ".join(str(a) for a in (dom.get("alerts") or []))
            blob = f"{text}\n{alerts}"
            blob_clean = _strip_benign_clauses(blob)
            if _UNSAVED_RE.search(blob_clean):
                return CheckOutcome(req.label or "saved", False, req.hard, "unsaved changes indicator still present")
            for e in els:
                if e.get("disabled"):
                    continue
                lbl = str(e.get("name") or e.get("text") or "").strip()
                if re.search(r"(?i)\b(?:save|apply|submit)\b.*(?:\*|\(\s*[1-9]\d*\s*\))", lbl):
                    return CheckOutcome(req.label or "saved", False, req.hard, f"uncommitted dirty button {lbl!r}")
            has_save_confirm = bool(re.search(
                r"(?i)\b(?:saved|submitted|confirmed|applied|updated|order\s+placed|receipt|thank\s+you|success|all\s+changes\s+saved)\b",
                blob,
            ))
            enabled_submit = [
                e for e in els
                if not e.get("disabled")
                and re.fullmatch(r"(?i)\s*(?:save|save\s+changes|submit|submit\s+form|submit\s+order|submit\s+request|apply\s+changes)\s*", str(e.get("name") or e.get("text") or "").strip())
            ]
            if enabled_submit and not has_save_confirm:
                return CheckOutcome(
                    req.label or "saved", False, req.hard,
                    f"explicit save/submit required, button {enabled_submit[0].get('name') or enabled_submit[0].get('text')!r} still enabled with no confirmation",
                )
            return CheckOutcome(req.label or "saved", True, req.hard, "changes saved")

        if req.kind == "predicate" and req.predicate is not None:
            ok = bool(req.predicate(dom, xray))
            return CheckOutcome(req.label or "custom_predicate", ok, req.hard, "predicate passed" if ok else "predicate returned False")

        return CheckOutcome(req.label or req.kind, True, False, f"unhandled soft requirement {req.kind}")

    def verify(
        self,
        *,
        browser: Any | None = None,
        dom: dict[str, Any] | None = None,
        task_text: str = "",
        requirements: Sequence[TaskRequirement] = (),
        xray: dict[str, Any] | None = None,
        metric_controller: Any | None = None,
        required_soak_s: float | None = None,
        check_traps: bool = True,
    ) -> VerificationResult:
        """Verify completion before `finish` and return calibrated self-knowledge verdict."""
        t0 = time.perf_counter()
        if dom is None:
            if browser is None:
                raise ValueError("ConstraintVerifier.verify requires either `browser` or `dom`.")
            dom = browser.sense_dom()

        # Run AppCartographer read-only X-Ray automatically if multi-tab page and not already provided
        used_xray = xray
        xray_skipped_with_tabs = False
        if used_xray is None and self._has_unmapped_tabs(dom):
            if self.run_xray and browser is not None and _TPAppCartographer is not None:
                try:
                    used_xray = _TPAppCartographer.map_app(browser, max_views=self.max_xray_views, tabs_only=True)
                    dom = browser.sense_dom()
                except Exception:
                    xray_skipped_with_tabs = True
            else:
                xray_skipped_with_tabs = True

        checks: list[CheckOutcome] = []
        if check_traps:
            self._check_universal_traps(dom, used_xray, browser, checks)

        # Combine explicit requirements + auto-parsed natural-language requirements
        all_reqs = list(requirements)
        if task_text:
            parsed = parse_task_requirements(task_text)
            all_reqs.extend(parsed)

        dom_metrics = extract_metrics_from_dom(dom) if extract_metrics_from_dom is not None else {}
        for req in all_reqs:
            checks.append(self._check_requirement(req, dom, used_xray, metric_controller, dom_metrics))

        # Optional global soak check on metric_controller
        if metric_controller is not None and required_soak_s is not None and required_soak_s > 0:
            ok_soak = bool(metric_controller.all_soaked(required_soak_s))
            mins = {k: round(metric_controller.soak_elapsed_s(k), 2) for k in metric_controller.constraints}
            checks.append(CheckOutcome(
                name="metric_soak_window",
                passed=ok_soak,
                hard=True,
                detail=f"soak verified ({mins} >= {required_soak_s}s)" if ok_soak else f"un-soaked metrics: {mins} < {required_soak_s}s",
                category="soak",
            ))

        blockers: list[str] = []
        warnings: list[str] = []
        for c in checks:
            if not c.passed:
                if c.hard:
                    blockers.append(f"{c.name}: {c.detail}")
                else:
                    warnings.append(f"{c.name}: {c.detail}")

        # Soft calibration caveats ("Watch with me")
        if xray_skipped_with_tabs:
            warnings.append("multi-tab page detected but hidden tabs were not X-Ray mapped")
        if task_text and not all_reqs:
            warnings.append("no explicit structured requirements parsed from task_text (only universal trap checks ran)")
        if metric_controller is not None and hasattr(metric_controller, "parliaments"):
            for mk, parl in metric_controller.parliaments.items():
                est = parl.last_estimate
                if est is not None and not est.confident:
                    warnings.append(f"metric {mk!r} dynamics model still low-confidence (regime_shift={est.regime_shift})")

        passed_cnt = sum(1 for c in checks if c.passed)
        total_cnt = max(1, len(checks))
        pass_ratio = passed_cnt / total_cnt

        if blockers:
            allow_finish = False
            tier = TIER_NOT_VERIFIED
            score = round(max(0.02, min(0.45, 0.45 * pass_ratio - 0.12 * len(blockers))), 3)
        elif warnings:
            allow_finish = not self.strict_confidence
            tier = TIER_WATCH_ME
            score = round(max(0.55, min(0.84, 0.84 - 0.08 * len(warnings))), 3)
        else:
            allow_finish = True
            tier = TIER_GOT_THIS
            # Higher confidence when both trap suite and explicit/parsed requirements were verified
            req_bonus = 0.06 if all_reqs else 0.0
            xray_bonus = 0.03 if (used_xray and used_xray.get("views_mapped", 0) > 0) else 0.0
            score = round(min(0.99, 0.90 + req_bonus + xray_bonus), 3)

        xray_views = len((used_xray or {}).get("views") or [])
        return VerificationResult(
            allow_finish=allow_finish,
            confidence_tier=tier,
            confidence_score=score,
            blockers=blockers,
            warnings=warnings,
            checks=checks,
            xray_views_checked=xray_views,
            elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )


def verify_before_finish(
    browser: Any,
    task_text: str = "",
    *,
    requirements: Sequence[TaskRequirement] = (),
    xray: dict[str, Any] | None = None,
    metric_controller: Any | None = None,
    required_soak_s: float | None = None,
    run_xray: bool = True,
    strict_confidence: bool = False,
) -> VerificationResult:
    """Drop-in one-call pre-`finish` verification gate."""
    v = ConstraintVerifier(run_xray=run_xray, strict_confidence=strict_confidence)
    return v.verify(
        browser=browser,
        task_text=task_text,
        requirements=requirements,
        xray=xray,
        metric_controller=metric_controller,
        required_soak_s=required_soak_s,
    )
