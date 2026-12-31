"""Uses an app as a person would, in a browser of its own: at desktop, tablet and phone size, with its console read and its looks measured.

The checks are lines such as  click "Add"  or  see "Read a page"  (see STEPS). They come from whoever wrote the app, stay with it, and run again after each change.
What this says is what was seen here. A check is only as good as what it looks for, so what he asked for is compared with the pictures as well, see newapp.py.
"""
import asyncio
import base64
import io
import json
import re
import time
from dataclasses import dataclass, field

import projectcheck

DESKTOP, TABLET, PHONE = (1280, 800), (768, 1024), (360, 844)
STEPS = '''click "Add"                  a button, link, tab, checkbox or choice, by exactly the words on it (or its aria-label)
click "Delete" by "Read"     the one in the row or card in which "Read" stands
type "Habit" = Read          into the field with that label or placeholder; also dates (2031-05-20), numbers, times and choices of a list
key Enter                    one key. hold ArrowRight 600 keeps it down for so many milliseconds
wait 800                     milliseconds, 5000 at most
see "Read"                   this text stands on the page now, or in one of its fields. Waits up to 3 seconds for it
gone "Read"                  it no longer does
moves                        the picture changes by itself or by the last key, for games and drawings
reload                       as when he loads the page again'''
STEP = re.compile(r'''(?P<do>click|type|see|gone|key|hold|wait|moves|reload)\b\s*(?:"(?P<what>[^"]*)")?\s*(?:by\s+"(?P<by>[^"]*)")?\s*(?:=\s*(?P<text>.*))?(?P<rest>[^"]*)$''')
KEYS = {'enter': 'Enter', 'space': 'Space', 'escape': 'Escape', 'esc': 'Escape', 'tab': 'Tab', 'backspace': 'Backspace', 'delete': 'Delete',
        **{x.lower(): x for x in ('ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown')}, 'left': 'ArrowLeft', 'right': 'ArrowRight', 'up': 'ArrowUp', 'down': 'ArrowDown'}
CODES = {'Enter': 13, 'Space': 32, 'Escape': 27, 'Tab': 9, 'Backspace': 8, 'Delete': 46, 'ArrowLeft': 37, 'ArrowUp': 38, 'ArrowRight': 39, 'ArrowDown': 40}


def valid(text):
    """The lines of a check up to the first that is none, so that a slip in a check is no fault of the app."""
    out = []
    for line in filter(None, (x.strip() for x in text.splitlines())):
        try:
            steps(line)
        except ValueError:
            break
        out.append(line)
    return '\n'.join(out) if any(x.startswith(('see', 'gone', 'moves')) for x in out) else ''


def steps(text):
    """[(do, what, by, text, rest)] of one check, or ValueError with the line that is none."""
    out = []
    for line in filter(None, (x.strip() for x in text.splitlines())):
        m = STEP.fullmatch(line)
        if not m or m['do'] in ('click', 'see', 'gone', 'type') and not m['what'] or m['do'] == 'type' and m['text'] is None:
            raise ValueError(line[:120])
        given = (m['text'] or '').strip()
        out.append((m['do'], m['what'] or '', m['by'] or '', given[1:-1] if len(given) > 1 and given[0] == given[-1] == '"' else given, m['rest'].strip()))
    return out


# Runs beside the page in a world of its own, so nothing in the page can change what it says.
EYES = r'''(() => {
  const shown = e => e.checkVisibility({opacityProperty: true, visibilityProperty: true}) && [...e.getClientRects()].some(r => r.width > 2 && r.height > 2);
  const flat = s => (s || '').toLocaleLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim() || (s || '').trim();
  const names = e => {
    const by = (e.getAttribute('aria-labelledby') || '').split(/\s+/).map(i => i && document.getElementById(i)?.innerText);
    const out = [e.getAttribute('aria-label'), ...by, ...[...(e.labels || [])].map(l => l.innerText), e.placeholder, e.title, e.getAttribute('alt')];
    if (e.matches('input[type=button],input[type=submit]')) out.push(e.value);
    if (!e.matches('input,select,textarea')) out.push(e.innerText);
    return out.filter(Boolean);
  };
  const fits = (e, want) => {
    let best = 0;
    for (const n of names(e)) {
      const has = flat(n);
      best = Math.max(best, has === want ? 4 : has.startsWith(want + ' ') ? 3 : (' ' + has + ' ').includes(' ' + want + ' ') ? 2 : 0);
    }
    return best;
  };
  const near = (e, by) => {                    // how far up is what holds both
    let n = 0;
    for (let a = e; a && a !== document.body; a = a.parentElement, n++) {
      const has = flat(a.innerText + ' ' + [...a.querySelectorAll('input,textarea')].map(x => x.value).join(' '));
      if ((' ' + has + ' ').includes(' ' + by + ' ')) return n;
    }
    return 99;
  };
  const PRESS = 'button,a,summary,select,label,input,textarea,[role],[onclick],[tabindex]', FIELD = 'input:not([type=button]):not([type=submit]),select,textarea,[contenteditable=true]';
  const find = (want, by, fieldOnly) => {
    want = flat(want); by = flat(by);
    let hits = [...document.querySelectorAll(fieldOnly ? FIELD : PRESS)].map(e => [e, fits(e, want)]).filter(x => x[1]);
    if (!hits.length && !fieldOnly) hits = [...document.body.querySelectorAll('*')].filter(e => shown(e) && !e.children.length).map(e => [e, fits(e, want)]).filter(x => x[1] > 2);
    const seen = hits.filter(([e]) => shown(e) || [...(e.labels || [])].some(shown));
    if (!seen.length) return hits.length ? 'hidden' : null;
    seen.sort((a, b) => (by ? near(a[0], by) - near(b[0], by) : 0) || b[1] - a[1] || a[0].matches(':disabled') - b[0].matches(':disabled') || (a[0].innerText || '').length - (b[0].innerText || '').length);
    return seen[0][0];
  };
  const spot = e => {
    let at = shown(e) && e.getBoundingClientRect().width > 3 ? e : [...(e.labels || [])].find(shown) || e;
    at.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
    const r = at.getClientRects()[0], x = r.left + Math.min(r.width / 2, 300), y = r.top + r.height / 2, top = document.elementFromPoint(x, y);
    const mine = top && (at.contains(top) || top.contains(at) && top.matches('label,button,a') || [...(e.labels || [])].some(l => l.contains(top)));
    const v = visualViewport;                 // a phone zooms out from a page that is too wide
    return {x: (x - v.offsetLeft) * v.scale, y: (y - v.offsetTop) * v.scale, off: e.matches(':disabled'), under: mine ? '' : top ? (names(top)[0] || top.tagName).slice(0, 60) : 'nothing'};
  };
  const set = (e, text) => {
    if (e.matches('select')) {
      const o = [...e.options].find(o => flat(o.text) === flat(text) || o.value === text) || [...e.options].find(o => flat(o.text).includes(flat(text)));
      if (!o) return 'has no choice ' + text;
      e.value = o.value;
    } else e.value = text;
    e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true}));
    return '';
  };
  const words = () => {
    const live = [...document.querySelectorAll('input:not([type=password]):not([type=hidden]),textarea,select')].filter(shown).map(e => e.matches('select') ? e.selectedOptions[0]?.text : e.value);
    return document.body.innerText + '\n' + live.filter(Boolean).join('\n');
  };
  const has = want => { const all = words(), w = flat(want); return all.includes(want) || (' ' + flat(all) + ' ').includes(' ' + w + ' ') || !/^[\p{L}\p{N}]/u.test(want) && all.replace(/\s/g, '').includes(want.replace(/\s/g, '')); };

  const rgb = s => { const m = s.match(/[\d.]+/g); return m ? m.map(Number) : [0, 0, 0, 0]; };
  const lum = c => c.slice(0, 3).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0);
  const over = (a, b) => { const o = a[3] ?? 1; return [0, 1, 2].map(i => a[i] * o + b[i] * (1 - o)); };
  const hue = ([r, g, b]) => { const M = Math.max(r, g, b), m = Math.min(r, g, b), d = M - m; if (d < 60) return -1; return (M === r ? ((g - b) / d + 6) % 6 : M === g ? (b - r) / d + 2 : (r - g) / d + 4) * 60; };
  const behind = e => {                       // the plain colour under a text, or null where there is a picture
    const got = [];
    for (let a = e; a; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.backgroundImage !== 'none') return null;
      const c = rgb(s.backgroundColor);
      if ((c[3] ?? 1) > 0) { got.push(c); if ((c[3] ?? 1) === 1) break; }
    }
    return got.reverse().reduce((b, c) => over(c, b), [255, 255, 255]);
  };
  const EMOJI = /(?![©®™✓✔✕✖✗✘★☆♥♡♪♫☰♠♣♦♟♞♝♜♛♚♙♘♗♖♕♔▶◀⏸⏵☼☀☾])[\p{Emoji_Presentation}\p{Extended_Pictographic}]/u;
  const measure = (phone, expected) => {
    const out = [], once = {}, say = (kind, text) => { once[kind] = (once[kind] || 0) + 1; if (once[kind] <= 3) out.push(text); };
    const width = document.documentElement.clientWidth, wide = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - width;      // not innerWidth: a phone zooms out until all of it fits
    if (wide > 1) {
      const e = [...document.body.querySelectorAll('*')].filter(e => shown(e) && e.getBoundingClientRect().right > width + 1).sort((a, b) => a.childElementCount - b.childElementCount)[0];
      say('wide', `at ${width} pixels wide the page scrolls sideways by ${wide} pixels` + (e ? `, because of <${e.tagName.toLowerCase()}${e.className && typeof e.className === 'string' ? ' class="' + e.className + '"' : ''}>` : ''));
    }
    if (expected && width > expected + 1) say('wide', `at ${expected} pixels the page zooms out to ${width}; set the viewport to device-width`);
    const pen = document.createElement('canvas').getContext('2d'), faces = new Set();
    const sample = family => {
      pen.font = `48px ${family}`;
      return pen.measureText('Wishing 123478 Mfg').width;
    };
    const times = sample('"Times New Roman",serif');
    const checkFace = family => {
      if (faces.has(family)) return;
      faces.add(family);
      if (sample(family) === times) say('plain', `the font ${family} resolves to Times; choose an installed face with a matching fallback such as Georgia,"DejaVu Serif",serif`);
    };
    checkFace(getComputedStyle(document.body).fontFamily);
    let letters = 0;
    const chess = /\b(chess|checkmate|mate in \d|white to move|black to move)\b/i.test(document.title + ' ' + document.body.innerText);
    const clipped = (e, r, what) => {
      let left = -scrollX, right = width - scrollX;
      for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
        const s = getComputedStyle(a);
        if (s.overflowX === 'visible') continue;
        const box = a.getBoundingClientRect();
        left = Math.max(left, box.left); right = Math.min(right, box.right);
        if (/hidden|clip/.test(s.overflowY) && (r.top < box.top - 3 || r.bottom > box.bottom + 3)) {
          say('cut', `${what} is cut off vertically at ${width}px`); return;
        }
      }
      if (r.left < left - 2 || r.right > right + 2) say('cut', `${what} is cut off at ${width}px; wrap or stack it instead of hiding or scrolling sideways`);
    };
    const text = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let i = 0; i < 1500 && text.nextNode(); i++) {
      const t = text.currentNode.data.trim(), e = text.currentNode.parentElement;
      if (!t || !shown(e) || e.closest('script,style,noscript,svg')) continue;
      const s = getComputedStyle(e), size = parseFloat(s.fontSize), said = `"${t.slice(0, 40)}"`, off = e.closest(':disabled,[aria-disabled=true]');
      if (chess && /^[KQRBNP]$/i.test(t)) letters++;
      checkFace(s.fontFamily);
      if (!(once.cut >= 3) && !e.matches('option')) {
        const range = document.createRange();
        range.selectNodeContents(text.currentNode);
        clipped(e, range.getBoundingClientRect(), said);
      }
      if (EMOJI.test(t)) say('emoji', `${said} has an emoji in it; use words or a small inline SVG drawing`);
      if (s.textTransform === 'uppercase' || /[A-Z]{2,}(?:\s+[A-Z]{2,})+/.test(t) && t === t.toUpperCase() || /^[A-Z]{6,}$/.test(t)) say('caps', `${said} is in all capitals`);
      if (s.backgroundClip === 'text' || s.webkitBackgroundClip === 'text') say('clip', `${said} is filled with a gradient`);
      if (size < 12) say('small', `${said} is only ${size} pixels high`);
      const under = behind(e);
      if (under && !off) {
        const ink = rgb(s.color);
        ink[3] ??= 1;
        for (let p = e; p; p = p.parentElement) ink[3] *= +getComputedStyle(p).opacity;
        const a = lum(over(ink, under)), b = lum(under), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), need = size >= 24 || size >= 18.6 && +s.fontWeight >= 700 ? 3 : 4.5;
        if (ratio < need - .05) say('pale', `${said} is hard to read: contrast ${ratio.toFixed(1)} to 1 (${s.color} on rgb(${under.map(Math.round)})), it needs ${need}`);
      }
      if (e.clientWidth && e.scrollWidth > e.clientWidth + 2 && s.overflowX !== 'visible' && s.overflowX !== 'auto' && s.overflowX !== 'scroll' && s.textOverflow !== 'ellipsis') say('cut', `${said} is cut off`);
    }
    if (letters >= 3) say('pieces', 'the chess pieces are letters; draw each piece or use the chess signs ♔–♟ in Segoe UI Symbol, DejaVu Sans');
    for (const e of document.querySelectorAll('body,body *')) {
      if (!shown(e)) continue;
      const css = getComputedStyle(e), g = css.backgroundImage;
      if (!(once.cut >= 3) && (e.matches('canvas,svg,img,table,button,input,select,textarea,[role=grid]') || css.display === 'grid'))
        clipped(e, e.getBoundingClientRect(), `<${e.tagName.toLowerCase()}>`);
      if (g.includes('gradient') && (g.match(/rgba?\([^)]*\)/g) || []).some(c => { const h = hue(rgb(c)); return h > 235 && h < 320; })) say('purple', `<${e.tagName.toLowerCase()}> has a violet gradient`);
    }
    for (const box of document.querySelectorAll('body *')) {
      const kids = [...box.children].filter(shown);
      if (kids.length !== 3 || kids[0].matches('button,li,td,th,a,label,input')) continue;
      const r = kids.map(k => k.getBoundingClientRect());
      if (!phone && r.every(x => Math.abs(x.top - r[0].top) < 3 && Math.abs(x.width - r[0].width) < 3 && x.width > 180) && kids.every(k => k.querySelector('svg,img,[class*=icon]') && k.querySelector('h2,h3,h4') && k.querySelector('p')))
        say('three', 'three equal cards with an icon, a heading and a line stand in a row; that is what every generated page has');
    }
    const sheet = e => { for (let a = e; a && a !== document.body; a = a.parentElement) { const s = getComputedStyle(a); if (/fixed|absolute|sticky/.test(s.position) && (rgb(s.backgroundColor)[3] ?? 1) > .9 || a.matches('dialog[open]')) return a; } return null; };        // something that lies over the page on purpose
    const inked = r => ({left: r.left, right: r.right, width: r.width, top: r.top + r.height * .24, bottom: r.bottom - r.height * .24, height: r.height * .52});       // a line is higher than its letters
    const flat_ = [...document.body.querySelectorAll('button,input:not([type=hidden]),select,textarea,h1,h2,h3,p,li,td,th,label,span,a,div,summary')].filter(e => shown(e) && !e.closest('svg') && (e.matches('button,input,select,textarea') || [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()))).slice(0, 160)
      .map(e => { const range = document.createRange(); range.selectNodeContents(e); return [e, e.matches('button,input,select,textarea') ? e.getBoundingClientRect() : inked(range.getBoundingClientRect())]; });
    for (let i = 0; i < flat_.length; i++) for (let j = i + 1; j < flat_.length; j++) {
      const [a, p] = flat_[i], [b, q] = flat_[j];
      if (a.contains(b) || b.contains(a) || sheet(a) !== sheet(b) || a.closest('label') && a.closest('label') === b.closest('label') || a.parentElement === b.parentElement && [a, b].some(e => getComputedStyle(e).display === 'inline')) continue;
      const w = Math.min(p.right, q.right) - Math.max(p.left, q.left), h = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
      if (w > 6 && h > 6 && w * h > .15 * Math.min(p.width * p.height, q.width * q.height)) say('over', `"${(names(a)[0] || a.innerText || a.tagName).trim().slice(0, 40)}" and "${(names(b)[0] || b.innerText || b.tagName).trim().slice(0, 40)}" lie on each other` + (phone ? ' at phone size' : ' at desktop size'));
    }
    if (phone) for (const e of document.querySelectorAll('button,select,input:not([type=hidden]),[role=button]')) {
      if (!shown(e)) continue;
      const box = e.matches('[type=checkbox],[type=radio]') && e.labels?.[0] ? e.labels[0] : e, r = box.getBoundingClientRect();
      if (r.height < 36 && r.width < 200 || r.height < 28) say('tap', `"${(names(e)[0] || e.type || e.tagName).slice(0, 40)}" is only ${Math.round(r.width)} by ${Math.round(r.height)} pixels, hard to hit with a finger`);
    }
    return out;
  };
  const middle = a => a.length ? a.sort((x, y) => x - y)[a.length >> 1] : 0;
  const traits = () => {
    const b = [...document.querySelectorAll('button,input[type=button],input[type=submit],[role=button]')].filter(shown), css = getComputedStyle(document.body);
    const paper = behind(document.body) || rgb(getComputedStyle(document.documentElement).backgroundColor);
    const main = b.find(e => (rgb(getComputedStyle(e).backgroundColor)[3] ?? 1) > .5), head = document.querySelector('h1,h2');
    const each = {}, lines = {};
    for (const e of b) { const r = e.getBoundingClientRect(); each[(names(e)[0] || '').trim().slice(0, 40)] ??= [Math.round(r.width), Math.round(r.height), parseFloat(getComputedStyle(e).fontSize)]; }
    for (const e of document.querySelectorAll('p,li,td,th,label,h1,h2,h3,span,div')) if (shown(e) && !e.children.length && e.innerText.trim() && Object.keys(lines).length < 60) lines[e.innerText.trim().slice(0, 40)] ??= parseFloat(getComputedStyle(e).fontSize);
    return {controls: [...new Set([...document.querySelectorAll('button,input,select,textarea,a,[role=button]')].filter(shown).map(e => (names(e)[0] || '').trim().slice(0, 60)).filter(Boolean))].slice(0, 60),
      button: {height: Math.round(middle(b.map(e => e.getBoundingClientRect().height))), width: Math.round(middle(b.map(e => e.getBoundingClientRect().width))), text: middle(b.map(e => parseFloat(getComputedStyle(e).fontSize))), colour: main ? getComputedStyle(main).backgroundColor : 'none'},
      buttons: each, lines, head: head ? getComputedStyle(head).color : 'none',
      paper: `rgb(${paper.slice(0, 3).map(Math.round)})`, ink: css.color, text: parseFloat(css.fontSize), title: (document.querySelector('h1')?.innerText || document.title).slice(0, 80)};
  };
  const pressable = () => [...document.querySelectorAll('button,[role=button],[role=tab],summary')].filter(e => shown(e) && !e.matches(':disabled')).map(e => names(e)[0]).filter(Boolean).slice(0, 40);
  globalThis.terp = {find: (w, b) => { const e = find(w, b, false); return typeof e === 'string' ? {why: 'is there but not visible'} : e ? spot(e) : null; },
    field: (w, b, text) => {
      const e = find(w, b, true);
      if (!e || typeof e === 'string') return e ? {why: 'is there but not visible'} : null;
      const at = spot(e);
      if (e.matches('select,[type=date],[type=time],[type=month],[type=week],[type=datetime-local],[type=color],[type=range]')) return {...at, set: true, why: set(e, text)};
      return at;
    },
    clear: () => { const e = document.activeElement; if (!e?.matches('input,textarea,[contenteditable=true]')) return false; e.select ? e.select() : getSelection().selectAllChildren(e); return true; },
    where: want => { const w = flat(want), all = [...document.body.querySelectorAll('*')].filter(e => shown(e) && (' ' + flat(e.innerText || e.value) + ' ').includes(' ' + w + ' ')); const e = all[all.length - 1]; return e ? `<${e.tagName.toLowerCase()}> "${(e.innerText || e.value).trim().replace(/\s+/g, ' ').slice(0, 90)}"` : ''; },
    has, words, measure, traits, pressable, home: () => scrollTo(0, 0), high: () => Math.max(document.documentElement.scrollHeight, innerHeight)};
})()'''


@dataclass
class Tour:
    """What was seen. broken: what does not work, worst first. looks: what is measurably wrong with how it looks."""
    broken: list = field(default_factory=list)
    looks: list = field(default_factory=list)
    checks: dict = field(default_factory=dict)          # its name -> '' or why it failed
    pictures: dict = field(default_factory=dict)        # desktop, tablet, phone, used: PNG
    traits: dict = field(default_factory=dict)
    words: str = ''
    seconds: float = 0

    @property
    def works(self):
        return not self.broken and not any(self.checks.values())

    @property
    def good(self):
        return self.works and bool(self.traits) and all(self.pictures.get(k) for k in ('desktop', 'tablet', 'phone'))

    @property
    def ran(self):
        return len(self.checks)


class Failed(Exception):
    pass


class Walk(projectcheck.Tab):
    """A page of the app itself, so what its console says may be told to whoever mends it."""

    def __init__(self, socket, url, stopped):
        super().__init__(socket, url, stopped)
        self.slips = []

    def slip(self, text):
        if text not in self.slips and len(self.slips) < 8:
            self.slips.append(text)

    def allows(self, request, kind):
        if request['url'].startswith((self.url, 'blob:', 'data:')):
            return True
        if request['url'].startswith(('http:', 'https:', 'ws:', 'wss:')):
            self.slip(f"it asks the internet for {request['url'][:100]}, and it has to work without")
        return False

    def answer(self, event, data):
        if event == 'Page.javascriptDialogOpening':
            self.slip(f"it opens a box of the browser ({data.get('type')}: \"{str(data.get('message'))[:80]}\") instead of saying it in the page")
            return 'Page.handleJavaScriptDialog', dict(accept=True)

    def event(self, method, p):
        if method == 'Page.loadEventFired':
            self.loaded = True
        elif method == 'Runtime.exceptionThrown':
            d = p['exceptionDetails']
            what = str(d.get('exception', {}).get('description') or d.get('text')).split('\n')[0]
            self.slip(f"{what[:240]} ({str(d.get('url') or '').removeprefix(self.url) or 'index.html'} line {int(d['lineNumber']) + 1})")
        elif method == 'Runtime.consoleAPICalled' and p['type'] in ('error', 'assert'):
            self.slip('the console says: ' + ' '.join(str(a.get('value', a.get('description', ''))) for a in p.get('args', []))[:240])
        elif method == 'Network.responseReceived' and p['response']['status'] >= 400 and not p['response']['url'].endswith('/favicon.ico') and not (p['response']['status'] == 400 and p['response']['url'].startswith(self.url + 'api/')):
            # 400 from its own server is an answer: "there is no such folder"
            self.slip(f"{p['response']['url'].removeprefix(self.url)[:80]} is not there (HTTP {p['response']['status']})")

    async def run(self, what):
        got = await self.call('Runtime.evaluate', expression=what, returnByValue=True, contextId=self.context)
        if 'exceptionDetails' in got:
            raise ValueError('The page could not be read')
        return got['result'].get('value')

    async def size(self, size):
        await self.call('Emulation.setDeviceMetricsOverride', width=size[0], height=size[1], deviceScaleFactor=1, mobile=size == PHONE)
        await self.call('Emulation.setTouchEmulationEnabled', enabled=size == PHONE)

    async def load(self, fresh=True):
        if fresh:
            await self.call('Storage.clearDataForOrigin', origin=self.url.rstrip('/'), storageTypes='all')
        self.loaded = False
        got = await self.call('Page.navigate', url=self.url)
        if got.get('errorText'):
            raise Failed('the page does not load')
        until = time.monotonic() + 8
        while not self.loaded:
            if time.monotonic() > until:
                raise Failed('the page was not loaded after 8 seconds')
            await asyncio.sleep(.03)
            await self.call('Page.getFrameTree')
        world = await self.call('Page.createIsolatedWorld', frameId=got['frameId'])
        self.context = world['executionContextId']
        await self.settle(.35)
        await self.run(EYES)

    async def shot(self, whole=False):
        clip = {}
        if whole:
            size = await self.run('[document.documentElement.clientWidth, Math.min(terp.high(), document.documentElement.clientHeight * 3)]')
            clip = dict(clip=dict(x=0, y=0, width=size[0], height=size[1], scale=1), captureBeyondViewport=True)
        return base64.b64decode((await self.call('Page.captureScreenshot', format='png', **clip))['data'])

    async def press(self, at):
        for kind in ('mouseMoved', 'mousePressed', 'mouseReleased'):
            await self.call('Input.dispatchMouseEvent', type=kind, x=at['x'], y=at['y'], **({} if kind == 'mouseMoved' else dict(button='left', clickCount=1)))

    async def key(self, name, hold=0):
        name = KEYS.get(name.lower(), name)
        text = {'Enter': '\r', 'Space': ' '}.get(name, name if len(name) == 1 else '')
        more = dict(key=' ' if name == 'Space' else name, code=name if len(name) > 1 else f'Key{name.upper()}' if name.isalpha() else f'Digit{name}',
                    windowsVirtualKeyCode=CODES.get(name) or ord(name[0].upper()))
        await self.call('Input.dispatchKeyEvent', type='keyDown' if text else 'rawKeyDown', **more, **(dict(text=text) if text else {}))
        await self.settle(max(.02, min(hold, 4000) / 1000))
        await self.call('Input.dispatchKeyEvent', type='keyUp', **more)

    async def until(self, what, seconds=3):
        end = time.monotonic() + seconds
        while not await self.run(what):
            if time.monotonic() > end:
                return False
            await self.settle(.08)
        return True

    async def one(self, step):
        do, what, by, text, rest = step
        said = f'"{what}"' + (f' by "{by}"' if by else '')
        if do in ('click', 'type'):
            ask = f"terp.{'field' if do == 'type' else 'find'}({json.dumps(what)}, {json.dumps(by)}, {json.dumps(text)})"
            end = time.monotonic() + 1.5
            while not (at := await self.run(ask)) and time.monotonic() < end:
                await self.settle(.1)
            if not at:
                raise Failed(f"there is no {'field' if do == 'type' else 'control'} {said}")
            if at.get('why'):
                raise Failed(f"{said} {at['why']}")
            if at['off']:
                raise Failed(f'{said} is switched off')
            if at['under']:
                raise Failed(f"{said} cannot be pressed, \"{at['under']}\" lies over it")
            if at.get('set'):
                return await self.settle(.1)
            await self.press(at)
            await self.settle(.12)
            if do == 'type':
                if not await self.run('terp.clear()'):
                    raise Failed(f'{said} does not take text')
                await self.call('Input.insertText', text=text) if text else await self.key('Backspace')
                await self.settle(.05)
        elif do in ('see', 'gone'):
            if not await self.until(f"{'!' if do == 'gone' else ''}terp.has({json.dumps(what)})"):
                if do == 'gone':
                    raise Failed(f"{said} still stands on the page, in {await self.run(f'terp.where({json.dumps(what)})')}")
                now = ' / '.join(x.strip() for x in (await self.run('terp.words()')).splitlines() if x.strip())
                raise Failed(f'{said} does not stand on the page. It says now: {now[:500]}')
        elif do == 'reload':
            await self.load(fresh=False)
        elif do == 'wait':
            await self.settle(min(5000, int(re.sub(r'\D', '', rest or what) or 500)) / 1000)
        elif do == 'moves':
            was = await self.shot()
            await self.settle(.6)
            if was == await self.shot():
                raise Failed('nothing moves in the picture')
        else:
            name, _, hold = (rest or what).partition(' ')
            await self.key(name, int(re.sub(r'\D', '', hold) or 0) if do == 'hold' else 0)
            await self.settle(.1)

    async def check(self, name, lines, tour, note=True):
        """One check from a fresh start. Gives why it failed, or ''."""
        await self.load()
        self.slips, before = [], self.slips
        why = ''
        for n, step in enumerate(lines, 1):
            try:
                await self.one(step)
            except Failed as e:
                why = f"step {n} ({step[0]} {step[1]}): {e}"
                break
        if self.slips:
            why = '; '.join([*filter(None, [why]), *self.slips[:3]])
        self.slips = before
        return why

    async def sliders(self, width):
        """Chrome lays out a range's real track and thumb in its own shadow tree. Pseudo-element computed styles describe the input instead."""
        if not await self.run('!!document.querySelector("input[type=range]")'):
            return []
        root = (await self.call('DOM.getDocument', depth=0))['root']
        ids = (await self.call('DOM.querySelectorAll', nodeId=root['nodeId'], selector='input[type=range]'))['nodeIds']
        out = []
        for index, node in enumerate(ids, 1):
            if not await self.run(f'document.querySelectorAll("input[type=range]")[{index - 1}]?.checkVisibility()'):
                continue
            tree = (await self.call('DOM.describeNode', nodeId=node, depth=-1, pierce=True))['node']
            parts = {}
            todo = list(tree.get('shadowRoots', ()))
            while todo:
                child = todo.pop()
                todo.extend(child.get('children', ()))
                attrs = child.get('attributes', ())
                name = dict(zip(attrs[::2], attrs[1::2])).get('id')
                if name in ('thumb', 'track'):
                    parts[name] = (await self.call('DOM.getBoxModel', backendNodeId=child['backendNodeId']))['model']['border']
            if len(parts) != 2:
                out.append(f'could not see the slider track and thumb at {width}px; use a native range with accent-color')
                break
            track, thumb = parts['track'], parts['thumb']
            axis = 1 if abs(track[2] - track[0]) > abs(track[5] - track[1]) else 0
            if abs(sum(track[axis::2]) - sum(thumb[axis::2])) > 8:
                out.append(f'slider {index} floats off its track at {width}px; remove custom thumb and track styles, use accent-color')
        return out

    async def measure(self, tour, size):
        faults = await self.run(f"terp.measure({'true' if size == PHONE else 'false'}, {size[0]})")
        faults += await self.sliders(size[0])
        tour.looks.extend(x for x in faults if x not in tour.looks)

    async def go(self, checks, tour, crawl):
        for domain in ('Page', 'Runtime', 'Network', 'Fetch'):
            await self.call(domain + '.enable')
        await self.call('Page.setDownloadBehavior', behavior='deny')
        for name, size in (('desktop', DESKTOP), ('tablet', TABLET), ('phone', PHONE)):
            await self.size(size)
            await self.load()
            await self.settle(.3)
            tour.pictures[name] = await self.shot(whole=True)
            if blank(tour.pictures[name]):
                await self.settle(1)
                tour.pictures[name] = await self.shot(whole=True)
                if blank(tour.pictures[name]):
                    tour.broken.append('the page is blank after loading')
            await self.measure(tour, size)
            if name == 'desktop':
                tour.traits, tour.words = await self.run('terp.traits()'), (await self.run('terp.words()'))[:4000]
        if self.slips or tour.broken:                       # nothing after this would tell more
            tour.broken += self.slips
            if any(x.startswith('the page is blank') for x in tour.broken):
                return
        self.slips = []
        await self.size(DESKTOP)
        for n, (name, lines) in enumerate(checks):
            why = await self.check(name, lines, tour) and await self.check(name, lines, tour)       # what fails once can be the moment
            if not why and n == 0:                          # the main one with a thumb as well
                tour.pictures['used'] = await self.shot()
                await self.size(PHONE)
                if why := await self.check(name, lines, tour):
                    why = 'at phone size: ' + why
                else:
                    tour.pictures['used phone'] = await self.shot()
                    await self.measure(tour, PHONE)
                await self.size(DESKTOP)
            tour.checks[name] = why
        if crawl:
            await self.load()
            self.slips = []
            for label in list(dict.fromkeys(await self.run('terp.pressable()')))[:14]:
                try:
                    at = await self.run(f'terp.find({json.dumps(label)}, "")')
                    if at and not at.get('why') and not at['off'] and not at['under']:
                        await self.press(at)
                        await self.settle(.12)
                except ValueError:                          # it went to another page of its own
                    await self.load()
                if self.slips:
                    tour.broken += [f'after a press on "{label}": {x}' for x in self.slips]
                    break


def blank(png):
    from PIL import Image
    with Image.open(io.BytesIO(png)) as image:
        return all(low == high for low, high in image.convert('RGB').getextrema())


def tour(preview, checks, stopped, crawl=True, seconds=75, once=False):
    """checks: [(name, steps)]. None when there is no browser here to look with."""
    got, begun = Tour(), time.monotonic()

    async def work(socket, url):
        try:
            await Walk(socket, url, stopped).go(checks, got, crawl)
        except Failed as e:
            got.broken.append(str(e))
        return got
    done = projectcheck.browse(preview, stopped, work, seconds)
    got.seconds = time.monotonic() - begun
    if done is None and not once and got.seconds > 20 and not stopped():        # the first start of a browser on a cold PC can take that long
        return tour(preview, checks, stopped, crawl, seconds, once=True)
    if done is None and got.pictures and not stopped():     # it came up and then took too long
        got.broken.append('the page stopped answering while it was used')
        return got
    return done


def sheet(pictures, high=1500):
    """The desktop and the phone side by side, as one PNG."""
    from PIL import Image
    ims = [Image.open(io.BytesIO(x)).convert('RGB') for x in pictures]
    ims = [im.crop((0, 0, im.width, min(im.height, round(im.width * (1.35 if im.width > 600 else 2.6))))) for im in ims]
    out = Image.new('RGB', (sum(im.width for im in ims) + 24 * (len(ims) - 1), max(im.height for im in ims)), '#7a7a7a')
    x = 0
    for im in ims:
        out.paste(im, (x, 0))
        x += im.width + 24
    if out.height > high or out.width > high:
        out.thumbnail((high, high))
    data = io.BytesIO()
    out.save(data, 'PNG')
    return data.getvalue()
