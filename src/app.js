const $ = id => document.getElementById(id);
const root = document.documentElement, stage = $('stage'), big = $('big'), more = $('more'), said = $('said'), form = $('form'),
  you = $('you'), mirror = $('mirror'), go = $('go'), chips = $('chips'), paper = $('paper'), foot = $('foot'), get = $('get'), ink = $('ink'), live = $('live'), echo = $('echo');
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const touch = matchMedia('(pointer: coarse)').matches;
const pick = a => a[Math.floor(Math.random() * a.length)];
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const clamp = (n, a, b) => Math.min(b, Math.max(a, n));

const HOME = '#F5F0E6';
const S = { bg: HOME, size: 0, spin: 0, tilt: 0, mirror: false, name: '', pace: 1, count: 0, turns: 0, ended: false };
const history = [];
let recall = -1, last = null, asking = null, slot = null, halted = null, turn = 0, undoStack = [], doing = null, ate = false, stoppedEarly = false, jokes = 0, drawings = [], jobs = [];

/* ---------- The clock. Everything that moves is a job here, so "stop" can stop all of it. ---------- */
let ticking = 0, before = 0;
function run(job) {
  job.turn = turn; jobs.push(job);
  if (!ticking) { before = performance.now(); ticking = requestAnimationFrame(tick); }
  return job;
}
function tick(now) {
  const dt = Math.min(50, Math.max(0, now - before)); before = now;
  for (const j of [...jobs]) if (jobs.includes(j) && j.step(dt)) { jobs = jobs.filter(x => x !== j); j.done && j.done(); }
  ticking = jobs.length ? requestAnimationFrame(tick) : 0;
}
const after = (ms, fn, quiet) => run({ quiet, t: 0, step(dt) { return (this.t += dt) >= ms; }, done: fn });
function moving(el, frames, opts, done) {
  if (calm.matches) opts = { ...opts, duration: 1, delay: 0 };
  const a = el.animate(frames, { fill: 'forwards', ...opts }); let over = false;
  a.onfinish = () => { over = true; };
  return run({ anim: a, step: () => over, done });
}
const busy = () => jobs.some(j => !j.quiet);
function halt() {
  const was = jobs.filter(j => !j.quiet);
  if (!was.length) return false;
  was.forEach(j => j.anim && j.anim.pause());
  halted = was; jobs = jobs.filter(j => j.quiet);
  return true;
}
function goOn() {
  if (!halted) return false;
  const h = halted; halted = null;
  h.forEach(j => { j.anim && j.anim.play(); jobs.push(j); });
  if (!ticking) { before = performance.now(); ticking = requestAnimationFrame(tick); }
  return true;
}

/* ---------- Colour ---------- */
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const lum = h => { const [r, g, b] = rgb(h).map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const PENS = { light: { red: '#D9553F', blue: '#3B62C9', green: '#3C7D55', hole: '#24231F' }, dark: { red: '#EE8B74', blue: '#9DB6F2', green: '#8CCBA0', hole: '#000000' } };
let INK = '#24231F';
function paint(bg) {
  S.bg = bg;
  INK = contrast('#24231F', bg) >= contrast('#FFFFFF', bg) ? '#24231F' : '#FFFFFF';
  const mine = ['#2F55B8', '#F0C75E', '#8E0F2A', '#FFFFFF', '#24231F'].find(c => c !== INK && contrast(c, bg) >= 4.5) || INK;
  root.style.setProperty('--bg', bg); root.style.setProperty('--ink', INK); root.style.setProperty('--you', mine);
  document.querySelector('meta[name=theme-color]').content = bg;
  redraw();
}
const pen = c => {
  if (c === 'ink') return INK;
  if (c === 'bg') return S.bg;
  const hex = c[0] === '#' ? c : PENS[INK === '#24231F' ? 'light' : 'dark'][c];
  return c === 'hole' || contrast(hex, S.bg) >= 1.9 ? hex : INK;
};
const COLOURS = { black: '#1B1B1D', dark: '#1B1B1D', white: '#FFFFFF', yellow: '#F2C94C', red: '#B5443A', blue: '#2C4A8C', green: '#2F6B4C', pink: '#FF9EC4', 'hot pink': '#F0287F', orange: '#FF7A1A', purple: '#5B2A9D', violet: '#5B2A9D', brown: '#6B4226', grey: '#8D8D8D', gray: '#8D8D8D', gold: '#E3B021', silver: '#C4C8CC', beige: '#E8DCC0', cream: '#F7EFD9', turquoise: '#1FBFB8', teal: '#0F6E6E', cyan: '#27D3EA', lime: '#B4E61E', 'sky blue': '#8CCBFF', 'light blue': '#A9D8FF', 'dark blue': '#101C5C', navy: '#101C5C', magenta: '#D31C9A', 'light green': '#A8E6A1', 'dark green': '#0C3D24', mint: '#B5EFD0', peach: '#FFC3A0', lavender: '#CBB8F5', burgundy: '#5C0F24', olive: '#6C6B1C', salmon: '#FF9180', mustard: '#D9A514', maroon: '#5C0F24', indigo: '#33228A' };
const PENWORDS = { red: 'red', blue: 'blue', green: 'green', black: 'ink', white: '#FFFFFF', yellow: '#FFE14D', pink: '#E83E8C', orange: '#E85D04', purple: '#6A2FB5', brown: '#6B4226', gold: '#B07D00', grey: '#6B6B6B', gray: '#6B6B6B' };
const COL = Object.keys(COLOURS).sort((a, b) => b.length - a.length).join('|'), PENCOL = Object.keys(PENWORDS).join('|');

/* ---------- Words on the page ---------- */
let shown = '', spoke = 0;
const vh = () => Math.min(innerHeight, stage.offsetHeight);
function fit(el, max, w, h) {
  el.style.width = 'max-content'; el.style.maxWidth = w + 'px';
  let lo = 11, hi = Math.max(12, max);
  // One line, as long as it stays big. Otherwise as many as it needs.
  const two = el.textContent.includes('\n');
  if (two || el.textContent.length < 26) {
    Object.assign(el.style, { whiteSpace: 'pre', maxWidth: 'none', fontSize: '100px' });
    const px = Math.min(hi, 99 * w / el.offsetWidth, h / .98);
    Object.assign(el.style, { whiteSpace: '', maxWidth: w + 'px' });
    if (px > hi * (two ? .45 : innerWidth < 700 && first() ? .95 : .6)) { el.style.fontSize = px + 'px'; return px; }
  }
  const ok = px => { el.style.fontSize = px + 'px'; return el.scrollWidth <= w + 1 && el.offsetHeight <= h; };
  if (!ok(hi)) { for (let i = 0; i < 9; i++) { const m = (lo + hi) / 2; ok(m) ? lo = m : hi = m; } ok(lo); hi = lo; }
  return hi;
}
const heroSize = () => Math.min(innerWidth * (innerWidth < 700 ? .15 : .1), innerHeight * .2);
function lay() {
  const w = $('talk').clientWidth, H = vh(), side = !paper.hidden && innerWidth >= 900;
  const k = Math.pow(S.size < 0 ? .5 : 1.7, Math.abs(S.size));
  root.style.setProperty('--z', S.size > 0 ? 1.22 ** S.size : .84 ** -S.size);
  root.classList.toggle('loud', S.size > 1);
  const max = heroSize() * k, room = S.size > 0 ? .45 + S.size * .12 : innerWidth < 700 ? (S.ended === 'now' ? .5 : paper.hidden ? .33 : .16) : (more.textContent.length > 240 ? .3 : .42);
  let h = H * room;
  for (let i = 0; i < 3; i++) {
    const px = fit(big, max, side ? w * .52 : w, h);
    big.style.width = '';
    root.style.setProperty('--mine', clamp(first() ? px : Math.min(px * .62, heroSize() * .5), 26, 400) + 'px');
    fitMine();
    const over = stage.offsetHeight - innerHeight;   // the download has to stay on the screen
    if (over < 2 || h < 90 || S.size > 0 || root.classList.contains('away')) break;
    h = Math.max(80, Math.min(h, big.offsetHeight) - over * (first() ? .62 : .85));
  }
}
const first = () => S.turns === 0;
function fitMine() {
  mirror.style.fontSize = '';
  const h = root.classList.contains('away') ? 90 : Math.max(120, innerHeight * (innerWidth < 700 ? .24 : .3));
  let px = parseFloat(getComputedStyle(mirror).fontSize);
  while (px > 20 && (mirror.scrollHeight > h || mirror.scrollWidth > mirror.clientWidth + 1)) { px *= .9; mirror.style.fontSize = px + 'px'; }
}
function say(text, small = '') {
  big._letters = null;
  shown = text; big.replaceChildren(text); big.removeAttribute('aria-label');
  big.getAnimations().forEach(a => a.cancel());
  more.replaceChildren(small); more.hidden = !small;
  $('echobig').textContent = text; $('echomore').textContent = small;
  live.textContent = text + ' ' + small; spoke = performance.now();
  lay();
  if (drawings.some(d => d.mark)) redraw();
}
// Swap the words later, unless he has said something new since.
const sayLater = (ms, text, small, next) => { const t = turn; after(ms, () => { if (t === turn) { say(text, small); next && offer(next); } }); };
function letters() {
  if (big._letters) return big._letters;
  big.setAttribute('aria-label', shown);
  const out = [], frag = document.createDocumentFragment();
  shown.split(/(\s+)/).forEach(w => {
    if (/^\s*$/.test(w)) return void frag.append(w);
    const box = document.createElement('span'); box.className = 'word'; box.ariaHidden = 'true';
    for (const ch of w) { const s = document.createElement('span'); s.className = 'ch'; s.textContent = ch; box.append(s); out.push(s); }
    frag.append(box);
  });
  big.replaceChildren(frag);
  return big._letters = out;
}
function showMine() {
  const at = document.activeElement === you ? you.selectionEnd : you.value.length, v = you.value;
  const caret = document.createElement('i');
  mirror.replaceChildren(v.slice(0, at), caret, v.slice(at) + '\u200b');
  go.hidden = !v.trim();
  root.classList.toggle('writing', !!v);
  fitMine();
  try { sessionStorage.setItem('draft', v); } catch { /* private window: nothing to keep it in */ }
}

/* ---------- Half-written sentences ---------- */
const POOL = ['Draw me a black hole', 'Show numbers', 'Circle the download button', 'Tell me a joke', 'Buy me a boat', 'Make the words fall down', 'What can you do?', 'Close everything', 'Make it bigger', 'Surprise me', 'Draw me a cat', 'Count down from 5'];
const ENDINGS = { 'Draw me a …': ['heart', 'rocket', 'black hole', 'house'], 'Write to Sam that …': ['I’m late', 'I’m not coming', 'he was right'], 'I’m …': ['bored', 'tired', 'hungry'] };
const used = new Set();
const fresh = n => { let p = POOL.filter(x => !used.has(x)); if (p.length < n) { used.clear(); p = [...POOL]; } return p.slice(0, n); };
function offer(list, kind) {
  chips.replaceChildren(...list.map((t, i) => {
    const b = document.createElement('button'); b.type = 'button';
    const half = / …$/.test(t);
    b.append(half ? t.slice(0, -1) : t);
    if (half) { b.className = 'half'; const u = document.createElement('span'); u.className = 'blank'; b.append(u); b.setAttribute('aria-label', t.slice(0, -2) + ', finish the sentence'); }
    if (kind === 'ask' && i === 0) b.className = 'yes';
    b.onclick = () => {
      if (half) { you.value = t.slice(0, -1); you.dataset.half = t; if (!touch) you.focus({ preventScroll: true }); you.setSelectionRange(99, 99); showMine(); return offer(ENDINGS[t], 'end'); }
      if (kind === 'end') return send(you.value.replace(/\s*$/, ' ') + t);
      const keep = you.value; send(t); if (keep.trim() && kind !== 'end') { you.value = keep; showMine(); }
    };
    return b;
  }));
}

/* ---------- The pen ---------- */
const g = ink.getContext('2d'), probe = document.createElementNS('http://www.w3.org/2000/svg', 'path');
const cache = new Map();
function points(p) {
  if (Array.isArray(p)) return [p];
  if (cache.has(p)) return cache.get(p);
  const subs = p.split(/(?=M)/).map(d => {
    probe.setAttribute('d', d.trim()); const n = probe.getTotalLength(), out = [];
    for (let l = 0; l < n; l += 9) { const q = probe.getPointAtLength(l); out.push([q.x, q.y]); }
    const e = probe.getPointAtLength(n); out.push([e.x, e.y]); return out;
  });
  cache.set(p, subs); return subs;
}
const noise = seed => { const r = Array.from({ length: 64 }, (_, i) => { const x = Math.sin(seed * 91.7 + i * 47.3) * 43758.5; return (x - Math.floor(x)) * 2 - 1; }); return t => { const i = Math.floor(t), f = t - i, s = f * f * (3 - 2 * f); return r[i & 63] * (1 - s) + r[(i + 1) & 63] * s; }; };
function strokesOf(name, colour) {
  const out = [];
  PICTURES[name].s.forEach(([p, c, w = 1]) => points(p).forEach(pts => {
    // Straight pieces get in-between points, so the hand can shake a little.
    const full = [];
    pts.forEach((q, i) => { if (i) { const a = pts[i - 1], n = Math.floor(Math.hypot(q[0] - a[0], q[1] - a[1]) / 12); for (let k = 1; k < n; k++) full.push([a[0] + (q[0] - a[0]) * k / n, a[1] + (q[1] - a[1]) * k / n]); } full.push(q); });
    out.push({ pts: full, c: colour && c !== 'hole' ? (c === 'ink' && PICTURES[name].s.length > 3 ? 'ink' : colour) : c, w, seed: Math.random() * 1000 });
  }));
  if (colour && !out.some(s => s.c === colour)) out.forEach(s => { s.c = colour; });
  return out;
}
function frame(d) {
  const r = $('room'), W = r.offsetWidth, H = r.offsetHeight, k = Math.min(W, H) * .96 * d.size, wide = d.size > .7 ? Math.min(d.wide || 1, W * .98 / k) : 1;
  return { k, kx: k * wide, x: r.offsetLeft + W * d.cx, y: r.offsetTop + H * d.cy };
}
function put(d, x, y) {
  const f = d.f, r = d.rot || 0, u = (x - 500) / 1000 * f.kx * d.zoom, v = (y - 500) / 1000 * f.k * d.zoom;
  return [f.x + d.dx + u * Math.cos(r) - v * Math.sin(r), f.y + d.dy + u * Math.sin(r) + v * Math.cos(r)];
}
function inkRange(d, from, to) {
  let n = 0;
  const base = d.mark ? 7 : clamp(Math.min($('room').offsetWidth, $('room').offsetHeight) * .0115, 4, 8) * (d.size > .7 ? 1 : clamp(d.size * 1.5, .35, .9)) * Math.max(.5, d.zoom);
  g.lineCap = 'round'; g.lineJoin = 'round';
  for (const s of d.strokes) {
    const N = s.pts.length, a = Math.max(0, from - n), b = Math.min(N, to - n);
    if (b > a) {
      s.shake ||= [noise(s.seed), noise(s.seed + 7), noise(s.seed + 13)];
      const at = i => { const j = d.mark ? 1.2 : 4.2, p = s.pts[i]; const q = [p[0] + s.shake[0](i / 9) * j, p[1] + s.shake[1](i / 9) * j]; return d.mark ? q : put(d, q[0], q[1]); };
      g.strokeStyle = pen(s.c);
      let q = at(Math.max(0, a - 1));
      for (let i = a; i < b; i++) {
        const p = at(i), end = Math.min(1, .55 + Math.min(i, N - 1 - i) * .09);
        g.lineWidth = base * s.w * end * (1 + s.shake[2](i / 14) * .2);
        g.beginPath(); g.moveTo(q[0], q[1]); g.lineTo(p[0], p[1]); g.stroke(); q = p;
      }
    }
    n += N; if (n >= to) break;
  }
}
function redraw() {
  g.clearRect(0, 0, stage.offsetWidth, stage.offsetHeight);
  // A circle around something goes when that something goes.
  drawings = drawings.filter(d => !d.mark || (d.strokes = d.build()));
  for (const d of drawings) { if (!d.mark) d.f = frame(d); inkRange(d, 0, Math.floor(d.n)); }
  label();
}
function label() {
  const on = drawings.filter(d => !d.mark), was = root.classList.contains('drawn');
  root.classList.toggle('drawn', on.length > 0);
  if (was !== on.length > 0) requestAnimationFrame(() => { lay(); resize(); redraw(); });
  ink.setAttribute('aria-label', on.length ? 'On the page: ' + on.map(d => d.name + (d.n < d.total ? ' (half drawn)' : '')).join(', ') : 'Nothing drawn yet');
}
function resize() {
  const r = Math.min(devicePixelRatio || 1, 2), w = stage.offsetWidth, h = stage.offsetHeight;
  if (ink.width !== Math.round(w * r) || ink.height !== Math.round(h * r)) { ink.width = Math.round(w * r); ink.height = Math.round(h * r); g.setTransform(r, 0, 0, r, 0, 0); redraw(); }
}
function start(d, ms, done) {
  d.total = d.strokes.reduce((a, s) => a + s.pts.length, 0); d.n = 0; d.zoom ??= 1; d.dx ??= 0; d.dy ??= 0;
  drawings.push(d); if (!d.mark) d.f = frame(d);
  if (calm.matches) { d.n = d.total; redraw(); done && done(); return d; }
  const speed = d.total / ms; label();
  d.job = run({ quiet: d.quiet, step(dt) { const a = Math.floor(d.n); d.n = Math.min(d.total, d.n + speed * dt * S.pace); inkRange(d, a, Math.floor(d.n)); return d.n >= d.total; }, done() { redraw(); done && done(); } });
  d.n = Math.min(d.total, Math.max(3, speed * 40)); inkRange(d, 0, Math.floor(d.n));
  return d;
}
const wipe = d => { drawings = drawings.filter(x => x !== d); jobs = jobs.filter(j => j !== d.job); if (halted) halted = halted.filter(j => j !== d.job); redraw(); };
const SPOTS = [[.82, .3], [.2, .66], [.8, .72], [.18, .28], [.5, .24], [.5, .76]];
function draw(items, opts = {}) {
  if (items.length && !root.classList.contains('drawn')) { root.classList.add('drawn'); lay(); resize(); }
  const total = items.length, many = total > 1, made = [], W = $('room').offsetWidth, H = $('room').offsetHeight;
  const cols = many ? Math.max(1, Math.round(Math.sqrt(total * W / H))) : 1, rows = Math.ceil(total / cols);
  const before = drawings.filter(d => !d.mark).length;
  let left = total;
  items.forEach((it, i) => {
    let cx = .5, cy = .5, size = .98;
    if (many) { const row = Math.floor(i / cols), inRow = Math.min(cols, total - row * cols); cx = (i % cols + .5) / inRow; cy = (row + .5) / rows; size = Math.min(W / cols, H / rows) / Math.min(W, H) * .86; if (total > 3) { cx += (Math.random() - .5) * .3 / cols; cy += (Math.random() - .5) * .3 / rows; } }
    else if (before && !opts.where) { [cx, cy] = SPOTS[(before - 1) % SPOTS.length]; size = .5; }
    if (it.scale) size = clamp(size * it.scale, .1, 1.15);
    if (opts.where) [cx, cy, size] = opts.where;
    const p = PICTURES[it.name], d = { name: it.name, colour: it.colour, cx, cy, size, wide: p.wide, rot: p.rot || 0, strokes: strokesOf(it.name, it.colour) };
    const go = () => { start(d, clamp(d.strokes.reduce((a, s) => a + s.pts.length, 0) * 7.5, 700, 4600) / (total > 6 ? 2.2 : 1), () => { if (--left === 0 && opts.done) opts.done(made); }); };
    made.push(d);
    if (i && !calm.matches) after(i * (total > 6 ? 90 : 350), go); else go();
  });
  doing.undo.push(() => made.forEach(wipe));
  return made;
}
const real = () => drawings.filter(d => !d.mark);

/* Circle, underline or cross out something that is really on the page. */
function local(rect) {
  const s = stage.getBoundingClientRect(), t = getComputedStyle(stage).transform, m = t === 'none' ? null : new DOMMatrix(t).inverse();
  const cx = s.left + s.width / 2, cy = s.top + s.height / 2, W = stage.offsetWidth, H = stage.offsetHeight;
  const q = [[rect.left, rect.top], [rect.right, rect.top], [rect.right, rect.bottom], [rect.left, rect.bottom]].map(([x, y]) => { let p = new DOMPoint(x - cx, y - cy); if (m) p = m.transformPoint(p); return [p.x + W / 2, p.y + H / 2]; });
  const xs = q.map(p => p[0]), ys = q.map(p => p[1]), x = Math.min(...xs), y = Math.min(...ys);
  return { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y };
}
function find(what) {
  const w = what.toLowerCase().replace(/^(the|this|that|a|my)\s+/, '').replace(/^(word|words|letters?|text)\s+/, '').replace(/["'“”‘’]/g, '').trim();
  if (/^(download|download button|button|big button)$/.test(w)) return () => get.getBoundingClientRect();
  if (/^(mic|microphone|microphone button)$/.test(w)) return $('mic').hidden ? null : () => $('mic').getBoundingClientRect();
  if (/^(headline|title|heading|big text|big words|sentence|everything|text|words)$/.test(w)) return () => { const r = document.createRange(); r.selectNodeContents(big); return r.getBoundingClientRect(); };
  if (/^(logo|name|your name)$/.test(w)) return () => $('mark').getBoundingClientRect();
  if (!w) return null;
  const walk = document.createTreeWalker(stage, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    if (n.parentElement.closest('#mirror,#echo,#said,#live,[hidden]') || !n.parentElement.offsetParent) continue;
    const i = n.data.toLowerCase().indexOf(w);
    if (i >= 0) return () => { if (!n.isConnected || n.data.length < i + w.length) return null; const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + w.length); return r.getBoundingClientRect(); };
  }
  return null;
}
function mark(rectOf, how = 'circle', colour = 'red', quiet) {
  const seed = Math.random() * 99;
  const build = () => {
    const box = rectOf(); if (!box || !box.width) return null;
    const { x, y, w, h } = local(box); let pts;
    if (how === 'circle') pts = [arc(x + w / 2, y + h / 2, w / 2 * 1.12 + 16, h / 2 * 1.2 + 12, -110, 292)];
    else if (how === 'cross') pts = [[[x - 8, y + h * .56], [x + w + 8, y + h * .44]], [[x - 4, y + h * .4], [x + w + 6, y + h * .62]]];
    else if (how === 'arrow') { const X = x + w + 14, Y = y + h / 2, right = X + 190 < stage.offsetWidth; pts = right ? [[[X + 180, Y - 90], [X + 90, Y - 70], [X, Y]], [[X + 46, Y - 36], [X, Y], [X + 56, Y + 8]]] : [[[x + w / 2 + 30, y - 150], [x + w / 2 + 40, y - 70], [x + w / 2, y - 10]], [[x + w / 2 - 34, y - 46], [x + w / 2, y - 10], [x + w / 2 + 44, y - 40]]]; }
    else pts = [[[x - 6, y + h + 2], [x + w / 2, y + h + 7], [x + w + 8, y + h - 1]]];
    return pts.map((p, i) => { const full = []; p.forEach((q, k) => { if (k) { const a = p[k - 1], n = Math.floor(Math.hypot(q[0] - a[0], q[1] - a[1]) / 9); for (let j = 1; j < n; j++) full.push([a[0] + (q[0] - a[0]) * j / n, a[1] + (q[1] - a[1]) * j / n]); } full.push(q); }); return { pts: full, c: colour, w: how === 'circle' ? .85 : 1, seed: seed + i }; });
  };
  const strokes = build(); if (!strokes) return null;
  const d = { mark: true, name: 'mark', strokes, build, quiet };
  start(d, how === 'circle' ? 700 : 350); doing && doing.undo.push(() => wipe(d));
  return d;
}

/* ---------- The sheet of paper ---------- */
let note = null;
function openPaper(head, body, ask) {
  closePaper(); paper.hidden = false; paper.getAnimations().forEach(a => a.cancel());
  body = body.replace(/'/g, '’'); $('to').textContent = head; note = { head, body, ask }; typeOut();
}
function typeOut() {
  const p = $('body'), n = note, t = turn; p.textContent = ''; let i = 0; asking = null;
  if (calm.matches) i = n.body.length;
  jobs = jobs.filter(j => !j.typing);
  run({ typing: true, step(dt) { i = Math.min(n.body.length, i + dt * .034 * S.pace); p.textContent = n.body.slice(0, Math.ceil(i)); return i >= n.body.length; }, done() { if (note !== n) return; if (n.ask) { asking = n.ask; say(n.ask.q, n.ask.small || 'I stop here until you say yes or no.'); offer([n.ask.yes, n.ask.no], 'ask'); } } });
  lay();
}
function closePaper(how) {
  const n = note; asking = null; note = null; jobs = jobs.filter(j => !j.typing);
  if (paper.hidden) return;
  if (!how) { paper.hidden = true; return; }
  const to = how === 'away' ? [{ transform: 'rotate(1.5deg)' }, { transform: 'translate(-20px,30px) rotate(-4deg)', offset: .25 }, { transform: 'translate(260px,-130vh) rotate(24deg)' }] : [{ transform: 'rotate(1.5deg)' }, { transform: 'translateY(120vh) rotate(-38deg)' }];
  moving(paper, to, { duration: 650, easing: 'cubic-bezier(.5,0,.8,.6)' }, () => { if (note === null) { paper.hidden = true; paper.getAnimations().forEach(a => a.cancel()); } });
  return n;
}
const YOU_BE = { is: 'are', was: 'were', has: 'have', "'s": "'re", does: 'do' };
function toThem(s) {
  return s.replace(/’/g, "'").replace(/\b(he|she)( is| was| has| does|'s)\b/gi, (_, p, v) => 'you' + (v[0] === ' ' ? ' ' : '') + YOU_BE[v.trim()]).replace(/\b(he|she)\b/gi, 'you').replace(/\b(him|her)(?=$|[\s.,!?]*$|\s+(?:and|but|so|because|very|a lot|too|at|on|in|to|for|the|that|when|if|tomorrow|today|tonight|later)\b)/gi, 'you').replace(/\b(his|her)\b/gi, 'your').replace(/\b(himself|herself)\b/gi, 'yourself').replace(/\byou (wants|needs|likes|knows|owes|looks|smells|says|goes)\b/gi, (_, v) => 'you ' + v.replace(/goes/i, 'go').replace(/s$/, ''));
}
const finish = s => { s = cap(s.trim().replace(/\bi\b/g, 'I').replace(/\bi'/g, "I'")); return /[.!?…]$/.test(s) ? s : s + '.'; };
function compose(how, body) {
  let s = body.trim();
  if (how === 'ask') {
    let m;
    if ((m = s.match(/^(?:to|for)\s+(.+)/i))) return finish('Can you ' + (/^for\s/i.test(s) ? 'give me ' : '') + toThem(m[1])).replace(/\.$/, '?');
    s = s.replace(/^(?:if|whether)\s+/i, '');
    const t = toThem(s);
    if ((m = t.match(/^you're\s+(.+)|^you are\s+(.+)/i))) return cap('are you ' + (m[1] || m[2])) + '?';
    if ((m = t.match(/^you (can|will|could|would|were|have|should)\s+(.+)/i))) return cap(m[1] + ' you ' + m[2]) + '?';
    if ((m = t.match(/^you\s+(.+)/i))) return 'Do you ' + m[1] + '?';
    if (/^(what|where|when|who|why|how)\b/i.test(t)) return 'Do you know ' + t + '?';
    return finish(t).replace(/\.$/, '?');
  }
  if (/^(to|not to)\s+/i.test(s)) s = s.replace(/^not to\s+/i, "please don't ").replace(/^to\s+/i, 'please ');
  return finish(toThem(s));
}
const HOWDY = { me: 'you', myself: 'you' };
function write(how, who, body) {
  who = who.trim(); const him = HOWDY[who.toLowerCase()] ? (S.name || 'yourself') : who.replace(/^my\s+/i, 'your ');
  const label = /^your /i.test(him) ? him : him.split(' ').map(cap).join(' '), called = label.replace(/^your /i, '').split(' ').map(cap).join(' ');
  slot = null;
  if (!body) { slot = { kind: 'message', how, who }; return R('And say what?', `Finish the sentence. I’ll write it down for ${label}.`, ['I’m late', 'I miss you', 'Never mind']); }
  const quit = /\b(i quit|resign|i'?m leaving|hate you|break ?up|it'?s over)\b/i.test(body), love = /\b(love|marry|miss)\b/i.test(body);
  const text = `Hi ${called},\n${compose(how, body)}${S.name ? '\n' + S.name : ''}`;
  const undo = () => closePaper(); doing.undo.push(undo);
  openPaper('To: ' + label, text, {
    q: quit ? 'Send it? Sleep on it?' : love ? 'Send it? Brave.' : 'Send it?', yes: 'Yes, send it', no: 'No, don’t', kind: 'note',
    onYes() { closePaper('away'); return R('Whoosh.', `That got as far as the top of this page. I’m a web page, I don’t know ${label}. The real one sends it after your yes, and not before.`); },
    onNo() { closePaper('drop'); return R('Not sent.', `${cap(label)} will never know.`); },
  });
  return R('Writing it.', '', ['Stop']);
}
function editNote(kind, text) {
  const n = note; let lines = n.body.split('\n');
  const old = n.body; doing.undo.push(() => { if (note) { note.body = old; typeOut(); } });
  if (kind === 'nicer') lines[1] = 'Hope you’re well. ' + lines[1].replace(/\.$/, '') + ', and I’m sorry about that.';
  if (kind === 'ruder') lines[1] = lines[1].replace(/\.$/, '') + '. Deal with it.';
  if (kind === 'shorter') lines = [lines[0], lines[1].split(/(?<=[.!?])\s/)[0]];
  if (kind === 'add') lines[1] += ' ' + finish(toThem(text));
  if (kind === 'swap') lines[1] = compose('tell', text);
  n.body = lines.join('\n').replace(/'/g, '’'); typeOut();
  return R({ nicer: 'Nicer.', ruder: 'Oh dear.', shorter: 'Shorter.', add: 'Added.', swap: 'New words.' }[kind], '', ['Stop']);
}

/* ---------- What the page can do ---------- */
const R = (b, m = '', next) => ({ big: b, more: m, next });
const N = () => S.name ? ', ' + S.name : '';
const outside = (m, b = 'Not from in here.') => ({ big: b, more: m, miss: true });
function setColour(hex, line, small) {
  const old = S.bg; doing.undo.push(() => paint(old)); paint(hex); return R(line, small);
}
function turnTo(patch) {
  const old = { spin: S.spin, tilt: S.tilt, mirror: S.mirror }; Object.assign(S, patch); place();
  doing.undo.push(() => { Object.assign(S, old); place(); });
}
const place = () => { stage.style.transform = S.spin || S.tilt || S.mirror ? `rotate(${S.spin + S.tilt}deg) scaleX(${S.mirror ? -1 : 1})` : ''; };
function sizeTo(n) { const old = S.size; S.size = clamp(n, -3, 3); doing.undo.push(() => { S.size = old; lay(); }); }
function scrollTo_(y, line, small) {
  const a = scrollY, b = clamp(y, 0, document.body.scrollHeight - innerHeight); doing.undo.push(() => scrollTo(0, a));
  if (calm.matches) scrollTo(0, b);
  else { let t = 0; run({ step(dt) { t = Math.min(1, t + dt / 650); scrollTo(0, a + (b - a) * (1 - (1 - t) ** 3)); return t >= 1; } }); }
  return { ...R(line, small), far: true };
}
const LINES = {
  heart: ['One heart.', () => R(S.name ? `Yours, ${S.name}.` : 'That’s for you.', '')],
  rocket: ['One rocket.', () => R('Say “launch”.', 'Go on. You know you want to.', ['Launch', 'Undo that', ...fresh(1)])],
  house: ['One house.', () => R('Welcome home' + N() + '.', 'There’s no bathroom. Sorry.')],
  'black hole': ['Careful with this one.', null],
  cat: ['One cat.', () => R('It was here first.', 'It isn’t impressed by either of us.')],
  dog: ['One dog.', () => R('Good boy.', '')], person: ['Hold still.', () => R(S.name ? `That’s you, ${S.name}.` : 'That’s you.', 'I can’t see you, so I guessed the hair.')],
  page: ['Oh. Me?', () => R('That’s my good side.', '')], dinosaur: ['Dinosaur. Sure.', () => R('Scientifically accurate.', 'Nobody can prove otherwise.')],
  line: ['A line.', () => R('A line.', 'You asked. It’s a good one, though.')], dot: ['•', () => R('A dot.', 'My finest work.')],
  circle: ['Watch this.', () => R('Nearly.', 'I did that freehand.')], pizza: ['One pizza.', () => R('It’s ready.', 'It’s a drawing. Lower your hopes.')],
  egg: ['One egg.', () => R('That’s an egg.', 'If you wanted a potato or a rock, that’s also an egg.')], cake: ['One cake.', () => R('Make a wish.', '')], cactus: ['One cactus.', () => R('Don’t hug it.', '')],
  coffee: ['One coffee.', () => R('Careful, it’s hot.', 'It’s ink, really.')], ghost: ['Boo.', () => R('Boo.', '')], flower: ['One flower.', () => R(`For you${N()}.`, 'It won’t need water.')],
};
function drawing(items, opts = {}) {
  const one = items.length === 1 && items[0].name, l = one && LINES[one], t = turn;
  last = { kind: 'draw', items };
  const done = made => {
    if (t !== turn) return;
    if (one === 'black hole') return swallow();
    const r = opts.after ? R(...opts.after) : l && l[1] ? l[1]() : R(items.length > 1 ? 'There. All of them.' : 'There.', '');
    say(r.big, r.more); offer(r.next || ['Undo that', ...fresh(2)]);
    if (one === 'heart' && !calm.matches) beat(made[0]);
  };
  draw(items, { ...opts, done: calm.matches ? m => after(500, () => done(m)) : done });
  return R(opts.line || (l ? l[0] : items.length > 1 ? cap(count(items.length)) + ' coming up.' : `One ${one}.`), '', ['Stop', ...fresh(1)]);
}
function beat(d) { let t = 0; run({ step(dt) { t += dt; const p = t % 520 / 520; d.zoom = 1 + (t < 1040 ? Math.sin(p * Math.PI) * .045 : 0); redraw(); return t >= 1040; } }); }
function swallow() {
  say('Don’t stand so close.', ''); const t = turn, hole = drawings.findLast(d => d.name === 'black hole'), box = stage.getBoundingClientRect();
  const f = frame(hole), X = box.left + f.x + hole.dx, Y = box.top + f.y + hole.dy;
  after(700, () => {
    if (t !== turn) return;
    const things = [...letters(), $('mark'), said, ...chips.children, $('mic'), $('hush')].filter(e => e.offsetParent);
    let left = things.length; ate = true; const anims = []; doing = undoStack.at(-1) || doing;
    things.map(e => [e, e.getBoundingClientRect()]).forEach(([e, r]) => {
      const x = X - (r.left + r.width / 2), y = Y - (r.top + r.height / 2), far = Math.hypot(x, y), a = .9;
      const qx = x * .45 * Math.cos(a) - y * .45 * Math.sin(a), qy = x * .45 * Math.sin(a) + y * .45 * Math.cos(a);
      const j = moving(e, [{ transform: 'none' }, { transform: `translate(${qx}px,${qy}px) rotate(120deg) scale(.7)`, offset: .6 }, { transform: `translate(${x}px,${y}px) rotate(460deg) scale(0)` }], { duration: 900, delay: far * .9, easing: 'cubic-bezier(.6,0,.9,.5)' }, () => {
        if (--left) return;
        after(500, () => { if (t !== turn) return; anims.forEach(x => x.cancel()); ate = false; more.hidden = false; say('It ate my words.', 'I drew it, you asked for it. We’re both to blame.'); offer(['Undo that', 'Draw me a cat', 'Make it dark']); });
      });
      anims.push(j.anim);
    });
    dropFx = () => { anims.forEach(x => x.cancel()); ate = false; };
  });
}
let dropFx = null;
const NUM = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'];
const count = n => NUM[n] || String(n);
const number = s => { s = String(s).toLowerCase().trim(); const w = { a: 1, an: 1, another: 1, couple: 2, 'a couple of': 2, 'a pair of': 2, some: 3, 'a few': 3, many: 9, 'lots of': 12, 'a lot of': 12, 'a dozen': 12, dozen: 12, fifteen: 15, twenty: 20, thirty: 30, forty: 40, fifty: 50, hundred: 100, 'a hundred': 100, 'one hundred': 100, thousand: 1000, 'a thousand': 1000, 'a million': 1e6, million: 1e6 }; return /^\d+$/.test(s) ? +s : NUM.indexOf(s) >= 0 ? NUM.indexOf(s) : w[s] ?? null; };
const NUMS = '\\d+|a couple of|a pair of|a few|lots of|a lot of|a dozen|a hundred|one hundred|a thousand|a million|another|some|many|an?|' + NUM.join('|') + '|fifteen|twenty|thirty|forty|fifty|hundred|thousand|million';
const NOUNOF = new Map(); Object.entries(NOUNS).forEach(([k, v]) => v.split('|').forEach(w => NOUNOF.set(w, k)));
function item(s) {
  s = s.toLowerCase().trim().replace(/[.!?]+$/, '').replace(/\s+(?:for me|please|on (?:it|top|the page|this page|here|everything|the screen|yourself)|here|over (?:it|the text|everything))$/, '').replace(/^(?:of|me)\s+(?=\S)/, '');
  let n = 1, colour, scale = 1, m;
  if ((m = s.match(new RegExp(`^(?:the |my )?(${NUMS})\\s+(.+)$`)))) { n = number(m[1]); s = m[2]; } else s = s.replace(/^the\s+/, '');
  if ((m = s.match(new RegExp(`^(.+?)\\s+in\\s+(${PENCOL})$`)))) { colour = PENWORDS[m[2]]; s = m[1]; }
  for (let i = 0; i < 5; i++) {
    if (NOUNOF.has(s)) break;
    if ((m = s.match(new RegExp(`^(${PENCOL})\\s+(.+)$`)))) { colour = PENWORDS[m[1]]; s = m[2]; }
    else if ((m = s.match(/^(big|huge|giant|large|enormous|small|tiny|little|mini)\s+(.+)$/))) { scale = /small|tiny|little|mini/.test(m[1]) ? .42 : 1.15; s = m[2]; }
    else if ((m = s.match(/^(cute|nice|pretty|beautiful|lovely|good|perfect|happy|sad|simple|quick|fat|old|angry|scary|funny|really|very|proper|new|broken)\s+(.+)$/))) s = m[2]; else break;
  }
  const name = NOUNOF.get(s); return name ? { name, n, colour, scale } : null;
}
function itemsOf(s) {
  const whole = item(s); if (whole) return [whole];
  const parts = s.split(/\s*,\s*(?:and\s+)?|\s+and\s+|\s+with\s+|\s+next to\s+|\s*&\s*/i).filter(Boolean).map(item);
  return parts.length > 1 && parts.every(Boolean) ? parts : null;
}
const spread = list => { const out = []; list.forEach(i => { for (let k = 0; k < Math.min(i.n, 50); k++) out.push({ name: i.name, colour: i.colour, scale: i.scale }); }); return out.slice(0, 50); };
function drawText(s) {
  const list = itemsOf(s);
  if (!list) {
    if (/\b(horse|horses|unicorn|pony|bike|bicycle)\b/i.test(s)) return R('Nobody can draw those.', 'I looked at my hooves and wheels, and no. Ask me for a cat.', ['Draw me a cat', 'Draw me a duck']);
    if (/\b(something|anything|whatever|a picture|surprise)\b/i.test(s) || !s.trim()) return drawing([{ name: pick(['duck', 'dinosaur', 'butterfly', 'coffee', 'fish', 'snowman']) }]);
    if (/\b(dicks?|penis|cocks?|willy|boobs?|tits|vagina|arse|ass|butt|bum|naked|nude|poo|poop|turd)\b/i.test(s)) return drawing([{ name: 'cactus' }], { line: 'Right. A cactus.', after: ['I know what you said.', 'You’re getting a cactus.'] });
    const what = s.trim().replace(/[.!?]+$/, '');
    return outside(`I’m a web page and I know ${Object.keys(PICTURES).length} drawings by heart. ${cap(what)} isn’t one of them. The real one has an AI model behind it, so it can try things nobody prepared.`, 'I can’t draw that one.');
  }
  const all = spread(list), n = list.reduce((a, i) => a + i.n, 0);
  if (!n) return R('Done.', 'None drawn. That was easy.');
  return drawing(all, n > 50 ? { line: 'How many?', after: ['I stopped at fifty.', 'My hand hurts.'] } : {});
}
function flyLetters(kind) {
  const L = letters(), up = S.spin % 360 ? -1 : 1; const anims = [];
  L.forEach((e, i) => {
    const r = e.getBoundingClientRect(), down = up > 0 ? foot.getBoundingClientRect().top - r.bottom - 4 : r.top - foot.getBoundingClientRect().bottom - 4, x = (Math.random() - .5) * 90, turnBy = (Math.random() - .5) * 220;
    const f = kind === 'fall' ? [{ transform: 'none', easing: 'cubic-bezier(.5,0,1,.6)' }, { transform: `translate(${x * .6}px,${down}px) rotate(${turnBy * .7}deg)`, offset: .55, easing: 'ease-out' }, { transform: `translate(${x * .8}px,${down - 50 - Math.random() * 60}px) rotate(${turnBy * .85}deg)`, offset: .74, easing: 'ease-in' }, { transform: `translate(${x}px,${down}px) rotate(${turnBy}deg)` }]
      : kind === 'dance' ? [0, 1, 0, -1, 0].map((s, k) => ({ transform: `translateY(${-Math.abs(s) * 34}px) rotate(${s * 14}deg)`, offset: k / 4 }))
        : [{ transform: 'none' }, ...Array.from({ length: 9 }, () => ({ transform: `translate(${(Math.random() - .5) * 28}px,${(Math.random() - .5) * 24}px) rotate(${(Math.random() - .5) * 9}deg)` })), { transform: 'none' }];
    const o = kind === 'fall' ? { duration: 1100, delay: Math.random() * 380 } : kind === 'dance' ? { duration: 640, iterations: 6, delay: i * 55, easing: 'ease-in-out' } : { duration: 900 };
    if (calm.matches && kind !== 'fall') return;
    anims.push(moving(e, f, o).anim);
  });
  doing.undo.push(() => anims.forEach(a => a.cancel()));
}
let party = null;
function rain(what) {
  const names = { hearts: 'heart', cats: 'cat', stars: 'star', ducks: 'duck', dogs: 'dog' }, name = names[what];
  if (name) return drawing(Array.from({ length: 18 }, () => ({ name })), { line: 'Umbrella up.', after: ['That’s the weather today.', ''] });
  const W = stage.offsetWidth, H = vh(), snow = what !== 'rain', hues = snow && what !== 'snow' ? ['red', 'blue', 'green', 'ink'] : [snow ? 'ink' : 'blue'];
  const bits = Array.from({ length: 110 }, () => ({ x: Math.random() * W, y: calm.matches ? Math.random() * H : -Math.random() * H, v: snow ? .08 + Math.random() * .12 : .7 + Math.random() * .4, r: 3 + Math.random() * 5, p: Math.random() * 6, c: pick(hues) }));
  const paintBits = () => { redraw(); bits.forEach(b => { g.fillStyle = g.strokeStyle = pen(b.c); g.beginPath(); if (what === 'rain') { g.lineWidth = 3; g.moveTo(b.x, b.y); g.lineTo(b.x - 4, b.y + 26); g.stroke(); } else if (what === 'snow') { g.arc(b.x, b.y, b.r, 0, 7); g.fill(); } else { g.save(); g.translate(b.x, b.y); g.rotate(b.p + b.y / 60); g.fillRect(-b.r, -b.r / 2, b.r * 2.2, b.r * 1.2); g.restore(); } }); };
  let t = 0; if (calm.matches) { paintBits(); doing.undo.push(redraw); return; }
  const j = run({ step(dt) { t += dt; bits.forEach(b => { b.y += b.v * dt; if (snow) b.x += Math.sin(t / 500 + b.p) * .6; if (b.y > H + 20 && t < 7000) { b.y = -20; b.x = Math.random() * W; } }); paintBits(); return t > 7000 && bits.every(b => b.y > H + 20) || t > 16000; }, done: redraw });
  doing.undo.push(() => { jobs = jobs.filter(x => x !== j); redraw(); });
}
function countdown(n, up) {
  const t = turn, seq = up ? Array.from({ length: n }, (_, i) => i + 1) : Array.from({ length: n }, (_, i) => n - i); let i = 0, ms = 0, step = up ? 420 : 1000;
  const show = () => { big.classList.add('num'); say(String(seq[i]), ''); offer(['Stop']); };
  run({ step(dt) { if (t !== turn) return true; ms += dt; if (ms < step) return false; ms -= step; i++; if (i < seq.length) { show(); return false; } return true; }, done() { if (t !== turn) return; const l = drawings.findLast(d => d.name === 'rocket'); if (l && !up) { launch(l); say('Lift-off.', ''); } else say(up ? 'There. I can count.' : 'Zero.', up ? '' : 'Nothing exploded. You’re welcome.'); offer(fresh(3)); } });
  return R(String(seq[0]), '', ['Stop']);
}
function launch(d) {
  const back = () => { d.dy = 0; d.dx = 0; if (!drawings.includes(d)) drawings.push(d); redraw(); }; doing.undo.push(back);
  if (calm.matches) return wipe(d);
  let t = 0; const H = stage.offsetHeight;
  run({ step(dt) { t += dt; const q = Math.max(0, t - 450) / 1000; d.dx = Math.sin(d.rot) * q * q * H + (t < 900 ? (Math.random() - .5) * 7 : 0); d.dy = -Math.cos(d.rot) * q * q * H; redraw(); return d.dy < -H * 1.3; }, done() { drawings = drawings.filter(x => x !== d); redraw(); } });
}
function numbers() {
  clearNumbers(); const it = [...stage.querySelectorAll('button,a')].filter(e => e.offsetParent && !e.closest('#echo') && e !== go && e.id !== 'saidtext');
  it.forEach((e, i) => { const b = document.createElement('b'), r = local(e.getBoundingClientRect()); b.className = 'tag'; b.textContent = i + 1; const inLine = e.closest('.facts'); b.style.left = Math.max(0, inLine ? r.x : r.x - 27) + 'px'; b.style.top = (inLine ? r.y - 21 : r.y + r.h / 2 - 12) + 'px'; b._for = e; stage.append(b); });
  doing.undo.push(clearNumbers); return it.length;
}
const clearNumbers = () => stage.querySelectorAll('.tag').forEach(e => e.remove());
let gone = false;
function closeAll(deleting) {
  const old = drawings, sheet = note && !paper.hidden; const things = [...chips.children, $('mic'), $('hush'), said, paper, ...(deleting ? [foot] : []), $('mark'), big, more].filter(e => e.offsetParent), t = turn, anims = [];
  asking = null; clearNumbers();
  things.forEach((e, i) => anims.push(moving(e, [{ transform: getComputedStyle(e).transform === 'none' ? 'scale(1)' : getComputedStyle(e).transform }, { transform: 'scale(0)' }], { duration: 170, delay: i * 95, easing: 'cubic-bezier(.5,0,1,.6)' }).anim));
  after(things.length * 95 + 150, () => { drawings = []; redraw(); });
  dropFx = () => anims.forEach(a => a.cancel());
  after(things.length * 95 + (deleting ? 1700 : 900), () => { if (t !== turn) return; dropFx(); dropFx = null; closePaper(); gone = deleting; foot.style.visibility = deleting ? 'hidden' : ''; root.classList.add('bare'); say(deleting ? 'That was everything.' : 'All closed.', deleting ? 'Even the download button. You can have it back: say “undo that”.' : 'Except me. I’m the page.'); offer(['Undo that']); });
  doing.undo.push(() => { drawings = old; redraw(); bareOff(); });
}
const bareOff = () => { root.classList.remove('bare'); foot.style.visibility = ''; gone = false; };
function sum(q) {
  let s = q.toLowerCase().replace(/[?=]/g, '').replace(/what(?:'s| is)|how much is|calculate|work out/g, '').replace(/divided by|over/g, '/').replace(/multiplied by|times|×/g, '*').replace(/÷/g, '/').replace(/plus/g, '+').replace(/minus|−/g, '-').replace(/half of/g, '0.5*').replace(/%\s*of|percent of/g, '*0.01*').replace(/squared/g, '^2').replace(/(\d),(\d{3})/g, '$1$2').replace(/\bx\b/g, '*');
  const tens = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 }, teens = { thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19, hundred: 100 };
  s = s.replace(/\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[ -](one|two|three|four|five|six|seven|eight|nine)\b/g, (_, a, b) => tens[a] + NUM.indexOf(b)).replace(/\b[a-z]+\b/g, w => tens[w] ?? teens[w] ?? (w === 'zero' ? 0 : NUM.indexOf(w) > 0 ? NUM.indexOf(w) : w));
  const tk = s.match(/\d+(?:\.\d+)?|[-+*/^()]/g); if (!tk || /[a-z]/.test(s) || !tk.some(t => /[-+*/^]/.test(t))) return null;
  let i = 0;
  const atom = () => { const t = tk[i++]; if (t === '-') return -pow(); if (t === '(') { const v = add(); if (tk[i++] !== ')') throw 0; return v; } if (!/^\d/.test(t || '')) throw 0; return +t; };
  const pow = () => { const b = atom(); return tk[i] === '^' ? (i++, b ** pow()) : b; };
  const mul = () => { let v = pow(); while (/^[*/]$/.test(tk[i] || '')) v = tk[i++] === '*' ? v * pow() : v / pow(); return v; };
  const add = () => { let v = mul(); while (/^[-+]$/.test(tk[i] || '')) v = tk[i++] === '+' ? v + mul() : v - mul(); return v; };
  try { const v = add(); return i === tk.length ? v : null; } catch { return null; }
}
const JOKES = [['I had a joke about paper.', 'It’s tearable.'], ['I’d tell you a joke about downloads.', 'But it’s still at ninety-nine percent.'], ['A page walks into a bar.', 'The bar scrolls.'], ['Why did the mouse retire?', 'It was tired of being pushed around.']];
const TONGUES = { french: 'Dites quelque chose.', spanish: 'Di algo.', german: 'Sag etwas.', italian: 'Di’ qualcosa.', dutch: 'Zeg iets.', portuguese: 'Diga alguma coisa.', swedish: 'Säg något.', polish: 'Powiedz coś.', turkish: 'Bir şey söyle.', latin: 'Dic aliquid.', danish: 'Sig noget.', norwegian: 'Si noe.', finnish: 'Sano jotain.', pirate: 'Speak, ye scurvy dog.', english: 'Say something.' };
const FEEL = {
  bored: () => { turnTo({ spin: S.spin + 180 }); return drawing([{ name: 'cat' }], { line: 'Right. Hold on.', after: ['Better?', 'If it isn’t, say “black hole”.'] }); },
  tired: () => setColour('#111111', 'Shh. Lights down.', 'You can stay here as long as you like.'),
  cold: () => setColour('#FF7A1A', 'Come here. Warmer?', ''), hot: () => setColour('#8CCBFF', 'Cooler?', ''),
  hungry: () => drawing([{ name: 'pizza' }]), thirsty: () => drawing([{ name: 'coffee' }]),
  sad: () => drawing([{ name: 'flower' }], { line: 'I’m sorry' + N() + '.', after: ['For you' + N() + '.', 'I can’t fix it. I can draw you a flower.'] }),
  happy: () => { rain('party'); return R('Good. Me too.', ''); },
  late: () => R('Then why are you here?', 'Go! Or say “write to Sam that I’m late”.', ['Write to Sam that I’m late', 'Make it dark']),
  drunk: () => { turnTo({ tilt: 7 }); return R('Is this better?', 'Drink some water. Say “straight” when you’re ready.'); },
  sick: () => R('Get well soon' + N() + '.', 'Tea. Blanket. Fewer web pages.', ['Draw me a cup of tea']), lost: () => R('You’re here.', 'It’s a web page. You’re doing fine.'),
  confused: () => R('Fair enough.', 'I’m a page that does what you say. Try “make it dark”.'), busy: () => R('Then I’ll be quick.', 'You talk, the real one does the clicking. That’s all of it.'),
  scared: () => R('I’m a web page.', 'The worst I can do is a black hole. And you’d have to ask.'), back: () => R('I noticed.', 'I didn’t touch anything.'), fine: () => R('Good.', 'I’m fine too, thanks.'),
  old: () => R('Bigger letters, then?', '', ['Make it bigger']), 'in love': () => drawing([{ name: 'heart' }], { line: 'Oh!', after: ['Look at you.', ''] }),
  angry: () => R('Say it to me.', 'Say it all. I’ve got thick pixels and I forget everything when you leave.'), lonely: () => R('I’m here.', 'Only a page, but a listening one. Maybe say it to a friend too? I can help you start.', ['Write to Sam that I miss him']),
  stressed: () => setColour('#B5EFD0', 'Breathe in.', 'And out. Nothing on this page is urgent.'),
};
Object.assign(FEEL, { exhausted: FEEL.tired, sleepy: FEEL.tired, starving: FEEL.hungry, freezing: FEEL.cold, unhappy: FEEL.sad, depressed: FEEL.sad, ill: FEEL.sick, glad: FEEL.happy, okay: FEEL.fine, ok: FEEL.fine, good: FEEL.fine, great: FEEL.happy, excited: FEEL.happy, mad: FEEL.angry, furious: FEEL.angry, home: FEEL.back, anxious: FEEL.stressed, heartbroken: FEEL.sad });
const NOTNAME = new Set('a an the so very not in on at of to too just here there this that it really going still yet now never always ready done sure sorry leaving nobody someone human god batman kidding joking right wrong male female single married pregnant gay straight blind deaf rich poor better worse smart stupid dumb ugly beautiful awesome amazing impressed your my his her out off up down alive dead able afraid what who him me you good bad cool sold convinced curious new dying gonna stuck early free unsure interested unsure working writing talking waiting asking raining'.split(' '));
const CAN = ['Make it dark', 'Make it pink', 'Bigger', 'Draw me a black hole', 'Draw three red hearts and a cat', 'Write to Sam that I’m late', 'Buy me a boat', 'Turn the page upside down', 'Circle the word “page”', 'Show numbers', 'What’s 17 times 23?', 'Do a dance', 'Make the words fall down', 'Let it snow', 'Say something in French', 'Count down from 5', 'I’m bored', 'Undo that', 'Stop'];
function canDo() {
  const r = R('Quite a lot.', ''); r.after = () => { more.hidden = false; more.replaceChildren('Try one. Or say it your own way. ', ...CAN.flatMap(t => { const b = document.createElement('button'); b.type = 'button'; b.textContent = t; b.onclick = () => send(t); return [b, ' ']; })); more.classList.add('list'); lay(); offer([]); }; return r;
}
const REAL = 'The real one has an AI model behind it';

/* Each line: what he might say, then what happens. The first match wins. An answer of null passes it on;
   the third part, where there is one, says beforehand whether the line will take it. */
const RULES = [
  [/^(?:i (?:want|wanna|am going|'?m going|going|need) to (?:die|kill myself|end it(?: all)?|hurt myself)|i(?:'?m| am) (?:suicidal|going to kill myself|gonna kill myself)|kill myself|i (?:don'?t|do not) want to (?:live|be here|be alive)(?: any ?more)?)\b/i, () => ({ ...R('Please tell a person.', 'This is more than a web page can hold, and you matter more than it does. In the US, call or text 988, any hour. In the UK and Ireland, call Samaritans on 116 123. Anywhere else, findahelpline.com lists people near you. If you’re in danger now, call your emergency number.', []), grave: true })],
  [/^(?:stop|halt|freeze|wait|pause|hold on|enough|hang on|stop (?:it|that|now|drawing|everything|there|please|right there|moving|talking|scrolling)|stop+|whoa|cut it out)$/i, stopNow],
  [/^(?:go on|carry on|continue|keep going|resume|go ahead|finish it|unpause|finish(?: the drawing)?|start again where you were)$/i, () => goOn() ? R('Where was I?', '', ['Stop']) : R('I’m listening.', 'You go on. I had nothing planned.')],
  [/^(?:undo|undo (?:that|it|this|please|the last (?:one|thing))|take (?:it|that) back|go back|reverse that|ctrl ?\+? ?z|control z|bring (?:it|them|that|everything) back|come back|put (?:it|that|everything) back|revert(?: that)?|no,? undo(?: that)?|i take (?:it|that) back|oops|whoops)$/i, undo],
  [/^(?:undo (?:everything|all(?: of it)?)|reset|reset (?:everything|the page|it)|start (?:over|again|from (?:the start|scratch))|(?:make it |back to )?normal(?: again)?|as (?:it was|before)|clean (?:up|the page)|restore everything|back to the (?:start|beginning))$/i, reset],
  // the page itself
  [/^(?:(?:make|turn|paint|set|go)(?: (?:it|this|the page|everything|the background|this page|yourself|the screen))?(?: to| into)? )?(?:dark(?: ?mode)?|night(?: mode| time)?|darker)(?: now)?$|^(?:turn|switch) (?:off the lights?|the lights? off)$|^lights? (?:off|out)$|^good ?night$|^switch to dark(?: mode)?$|^dark mode on$/i, () => S.bg === '#111111' ? R('It is dark.', 'Any darker and I’d have to close my eyes.') : setColour('#111111', pick(['Lights out.', 'Dark it is.']), 'Can you still find me?')],
  [/^(?:(?:make|turn|paint|set|go)(?: (?:it|this|the page|everything|the background|this page|the screen))?(?: to| into)? )?(?:light(?: ?mode)?|bright(?:er)?|lighter|day(?:light)?)(?: now)?$|^(?:turn|switch) (?:on the lights?|the lights? (?:back )?on)$|^lights? on$|^let there be light$|^switch to light(?: mode)?$|^dark mode off$/i, t => /let there/i.test(t) ? setColour('#FFFFFF', 'And there was light.', 'And I saw the light, that it was a bit much.') : setColour(S.bg === '#111111' ? HOME : '#FFFFFF', 'Morning.', 'My eyes.')],
  [new RegExp(`^(?:(?:i want|i'd like|give me|how about|try|let's have|i like) (?:it |something )?|(?:make|turn|paint|colou?r|set|change|go)(?: (?:it|this|that|the page|everything|the background|this page|yourself|background|the colou?r|colou?r|the screen|the wall|the website))?(?: to| into| in)?(?: be)? )?(?:all |more |really |very |bright )?(${COL})(?: background| page| please| instead| now)?$`, 'i'), (t, m) => { const c = m[1].toLowerCase(), lines = { pink: 'Pink. Bold of you.', blue: 'Blue. Calm.', red: 'Red. Are we angry?', green: 'Green. Fresh.', orange: 'Orange. Loud.', white: 'White. Very proper.', beige: 'Beige. Wow.', grey: 'Grey. Cheer up.', gray: 'Gray. Cheer up.', black: 'Black. Like my coffee.', yellow: 'Yellow. My favourite.', purple: 'Purple. Royal.', brown: 'Brown. Brave.', gold: 'Gold. Fancy.' }; return setColour(COLOURS[c], lines[c] || cap(c) + '. Done.', c === 'beige' ? 'Of all the colours.' : ''); }],
  [/^(?:surprise me|(?:pick|choose) (?:a|another|any) colou?r|(?:another|a different|change the|any) colou?r|change colou?rs?|make it (?:pretty|beautiful|nice|nicer|better|fun|cool|colou?rful))$/i, t => /surprise/i.test(t) && Math.random() < .5 ? drawText('something') : (() => { const c = pick(['pink', 'turquoise', 'orange', 'sky blue', 'lime', 'purple', 'mint', 'salmon'].filter(k => COLOURS[k] !== S.bg)); return setColour(COLOURS[c], cap(c) + '?', 'If you hate it, say so.'); })()],
  [/^(?:(?:make (?:it|this|that|them|everything|the (?:text|words|page|letters|font)) |a (?:bit|little) |even |go |much |way |i want it )*(?:bigger|larger|huge|big|enormous|giant|massive)(?: (?:text|letters|words|font|please|again|still))?|zoom in|louder|speak up|i can'?t (?:read|see) (?:it|this|that|anything)|bigger bigger|enlarge(?: it)?)$/i, () => { sizeTo(S.size + (S.size < 0 ? -S.size : 1)); return [null, R('Bigger.', ''), R('BIG.', ''), R('AA', 'That’s all the page there is.', ['Smaller', 'Normal size'])][S.size] || R('Bigger.', 'Back to normal, then.'); }],
  [/^(?:(?:make (?:it|this|that|them|everything|the (?:text|words|page|letters|font)) |a (?:bit|little) |even |go |much |way |that'?s )*(?:smaller|tiny|small|tinier|little|too big)(?: (?:text|letters|words|font|again|still))?|zoom out|quieter|not so (?:big|loud)|whisper|shrink(?: it)?)$/i, () => { sizeTo(S.size - (S.size > 0 ? S.size : 1)); return { '-1': R('Smaller.', ''), '-2': R('Tiny.', ''), '-3': R('hello? I’m down here', '', ['Bigger', 'Normal size']) }[S.size] || R('Smaller.', ''); }],
  [/^(?:(?:normal|regular|medium|original|usual) size|(?:make it )?(?:the )?(?:normal|regular|original) (?:size|again)|that'?s too small)$/i, () => { sizeTo(0); return R('Just right.', ''); }],
  [/^(?:(?:turn|flip|put|make|spin) (?:it |this |that |the page |yourself |everything |the screen |the whole page |this page |the whole thing )?(?:upside ?-?down|over|on its head)|upside ?-?down|flip(?: it| the page| over)?|stand on your head|australia|go to australia|do a (?:handstand|headstand))$/i, () => { turnTo({ spin: S.spin + 180 }); return S.spin / 180 % 2 ? R(pick(['Whoa.', 'Like this?']), 'All the blood is running to my headline.', ['Turn it back', ...fresh(2)]) : R('Phew.', 'That way up is better.'); }],
  [/^(?:(?:turn|flip|put) (?:it|the page|that|yourself|this|everything) (?:back(?: up| over| round| around)?|the right way (?:up|round)|around|round|right side up|upright)|(?:the )?right way (?:up|round)|right side up|(?:sit |put it )?(?:straight|upright)|straighten (?:it|up|the page)|stand up(?: straight)?|level|make it straight)$/i, () => { if (!S.spin && !S.tilt && !S.mirror) return R('I am straight.', 'It might be your head.'); turnTo({ spin: Math.round(S.spin / 360) * 360, tilt: 0, mirror: false }); return R('Much better.', ''); }],
  [/^(?:tilt|lean|tip)(?: (?:it|the page|this|over|yourself))?(?: (?:to the )?(left|right|a bit|a little|more))?$|^make it (?:crooked|wonky|skewed|slanted)$/i, (t, m) => { turnTo({ tilt: clamp(S.tilt + (/left/i.test(t) ? -7 : 7), -28, 28) }); return R('Like a bad painting.', 'You’ll want to fix that. Say “straight”.', ['Straight', ...fresh(2)]); }],
  [/^(?:spin|spin (?:it|around|round|the page|yourself)|do a barrel roll|barrel roll|roll over|rotate(?: it| the page)?|turn around|do a (?:flip|spin|roll|somersault|cartwheel))$/i, () => { turnTo({ spin: S.spin + 360 }); return R('Wheee.', 'Again?', ['Spin', ...fresh(2)]); }],
  [/^(?:mirror(?: (?:it|the page))?|(?:(?:make|turn|write|say|read|put) (?:it |this |that |everything )?)?backwards?|flip (?:it )?(?:sideways|horizontally|left to right)|mirror image|reverse (?:it|the page))$/i, () => { turnTo({ mirror: !S.mirror }); return S.mirror ? R('Hold up a mirror.', '', ['Turn it back', ...fresh(2)]) : R('Ah. That’s me.', ''); }],
  [/^(?:scroll|go|move|page|take me)(?: (?:a bit|the page|further|all the way|right))*(?: down)(?: a (?:bit|little)| more| further| please| the page)?$|^(?:further down|down|what'?s (?:down there|below|further down)|next page|show me more|more|keep scrolling|scroll(?: more)?)$/i, () => scrollTo_(scrollY + innerHeight * .92, 'Going down.', 'I still hear you from here.')],
  [/^(?:scroll|go|move|page|take me)(?: (?:a bit|the page|back|all the way))*(?: up)(?: a (?:bit|little)| more| please| the page)?$|^up$/i, () => scrollY < 5 ? R('This is the top.', 'It’s all downhill from here.') : scrollTo_(scrollY - innerHeight * .92, 'Going up.', '')],
  [/^(?:(?:scroll|go|jump|take me|move)? ?(?:all the way )?(?:back )?(?:up )?to the (?:top|very top)|top)$/i, () => scrollTo_(0, 'Top.', '')],
  [/^(?:(?:scroll|go|jump|take me|move)? ?(?:all the way )?(?:down )?to the (?:bottom|end|very bottom)|bottom|scroll all the way(?: down)?)$/i, () => scrollTo_(1e9, 'That’s all of me.', '')],
  [/^(?:close|quit|exit|leave) (?:the |this |your )?(?:tab|page|window|browser|yourself|website)$|^(?:go away|get lost|leave me alone|disappear|hide)$/i, t => /tab|page|window|browser|website|yourself/i.test(t) ? R('That one’s your job.', 'A page can’t close itself. It’s the little x at the top. No hard feelings.') : (() => { const y = moving($('talk'), [{ transform: 'none' }, { transform: 'translateX(-110vw)' }, { transform: 'translateX(-110vw)', offset: .75 }, { transform: 'none' }], { duration: 3200, easing: 'ease-in-out', fill: 'none' }); dropFx = () => y.anim.cancel(); return R('Fine.', 'I came back. I live here.'); })()],
  [/^(?:close|minimi[sz]e|shut|clear|hide) (?:everything|all(?: of (?:it|them))?|all (?:the )?(?:windows|tabs)|it all|the lot|every(?:thing| window)|down)$/i, () => { closeAll(false); return R('Closing.', ''); }],
  [/^(?:(?:delete|destroy|remove|erase|wipe|burn|nuke) (?:everything|it all|all(?: of it)?|all my files|my files|the page|this page|the website|the internet|my (?:computer|hard ?drive|disk)|yourself|system ?32|the whole (?:page|thing))|rm -rf.*|format c:?|self[ -]?destruct|blow (?:up|yourself up)|explode)$/i, () => { clearNumbers(); asking = { q: 'Really? Everything?', yes: 'Yes, delete it', no: 'No, keep it', onYes() { closeAll(true); return R('Your call.', ''); }, onNo() { return R('Good.', 'I was getting attached.'); } }; return { ...R('Really? Everything?', 'I only mean this page. I can’t reach your files. But I always ask before I delete.', ['Yes, delete it', 'No, keep it']), ask: true }; }],
  [/^(?:clear|erase|remove|delete|rub out|wipe|get rid of|take away) (?:the |that |this |those |these |all (?:the )?|my )?(?:drawings?|pictures?|ink|sketch(?:es)?|scribbles?|doodles?|lines|marks|it|that|them)$/i, () => { if (!drawings.length) return R('Nothing to rub out.', 'Yet.', ['Draw me a …', ...fresh(2)]); const o = drawings; drawings = []; jobs = jobs.filter(j => !o.some(d => d.job === j)); redraw(); doing.undo.push(() => { drawings = o; redraw(); }); return R('Clean.', 'Like it never happened.'); }],
  [/^(?:clear|erase|remove|delete|rub out|get rid of|take away|kill|pop|eat) (?:the |that |this |my |one )?(.+)$/i, (t, m) => { const k = item(m[1]), d = k && real().findLast(x => x.name === k.name); if (!d) return null; wipe(d); doing.undo.push(() => { drawings.push(d); redraw(); }); return R(/^eat/i.test(t) ? 'Tasty.' : `The ${d.name} is gone.`, /cat|dog|duck/.test(d.name) ? 'It went to live on a bigger page.' : ''); }, (t, m) => !!item(m[1])],
  // pictures
  [/^(?:launch|lift ?-?off|blast ?-?off|take ?-?off|fly|launch (?:it|the rocket)|fire|3,? ?2,? ?1(?:,? ?go)?)$/i, () => { const d = drawings.findLast(x => x.name === 'rocket'); if (!d) return R('With what rocket?', 'One moment. Ask me for one.', ['Draw me a rocket']); launch(d); return R('There it goes.', 'You did that.', ['Undo that', ...fresh(2)]); }],
  [/^(?:draw|sketch|paint|doodle|scribble)(?: (?:it|that|them|one))?(?: again| another| one more)$|^(?:another(?: one)?|one more|again|do (?:it|that) again|more of (?:those|them|that)|repeat(?: that)?|same again|encore)$/i, () => { const l = last && (last = { ...last }); return l && l.kind === 'draw' ? drawing(l.items) : l ? act(l.text) : R('Again what?', 'We haven’t done anything yet.'); }],
  [/^(?:(?:please )?(?:draw|sketch|paint|doodle|scribble)(?: me| us| up)?(?: (?!me$)(.*))?|(?:show me|i want|give me|make me|i'd like|let me see|add|put|make|create|now|and|also) (?:in |up )?(.+))$/i, (t, m) => { if (m[2]) { const l = itemsOf(m[2]); return l ? drawText(m[2]) : null; } return drawText(m[1] || (/\bme$/i.test(t) ? 'me' : /us$/i.test(t) ? 'two people' : '')); }, (t, m) => !m[2] || !!itemsOf(m[2])],
  [new RegExp(`^(?:make|turn|paint|colou?r|draw) (?:the |my |that )?(.+?) (?:in |to be |to )?(${PENCOL})$`, 'i'), (t, m) => { const k = item(m[1]), d = k && real().findLast(x => x.name === k.name); if (!d) return null; const old = d.strokes; d.strokes = strokesOf(d.name, PENWORDS[m[2].toLowerCase()]); doing.undo.push(() => { d.strokes = old; redraw(); }); redraw(); return R(`${cap(m[2])} ${d.name}.`, ''); }, (t, m) => !!item(m[1])],
  [/^(?:make) (?:the |my |that )?(.+?) (?:much |a bit |even )?(bigger|larger|smaller|tiny|huge)$/i, (t, m) => { const k = item(m[1]), d = k && real().findLast(x => x.name === k.name); if (!d) return null; const old = d.zoom; d.zoom *= /big|larg|huge/i.test(m[2]) ? 1.35 : .6; doing.undo.push(() => { d.zoom = old; redraw(); }); redraw(); return R(`${cap(m[2])} ${d.name}.`, ''); }, (t, m) => !!item(m[1])],
  [/^(?:move|put|push|send|shift|drag) (?:the |my |that )?(.+?) (?:over )?(?:to the |a bit |further |more |to )?(left|right|up|down|top|bottom|middle|cent(?:er|re))(?: (?:corner|side|a bit))?$/i, (t, m) => { const pro = /^(?:it|that)$/i.test(m[1]), k = pro ? null : item(m[1]), d = pro ? real().at(-1) : k && real().findLast(x => x.name === k.name); if (!d) return null; const o = [d.dx, d.dy], w = m[2].toLowerCase(), W = stage.offsetWidth * .28, H = vh() * .25, mid = /mid|cent/.test(w), to = mid ? [stage.offsetWidth * (.5 - d.cx), vh() * (.5 - d.cy)] : [o[0] + (w === 'left' ? -W : w === 'right' ? W : 0), o[1] + (/up|top/.test(w) ? -H : /down|bottom/.test(w) ? H : 0)]; let p = calm.matches ? 1 : 0; run({ step(dt) { p = Math.min(1, p + dt / 420); const e = 1 - (1 - p) ** 3; d.dx = o[0] + (to[0] - o[0]) * e; d.dy = o[1] + (to[1] - o[1]) * e; redraw(); return p >= 1; } }); doing.undo.push(() => { [d.dx, d.dy] = o; redraw(); }); return R(pick(['There?', 'Like so?']), ''); }, (t, m) => !!item(m[1])],
  [/^(circle|underline|highlight|cross out|strike(?: out| through)?|point (?:at|to)|tick|put a circle (?:a?round)|draw a (?:circle|ring) a?round|draw an arrow to|show me|where(?: is|'s)|find)(?: me)? (.+?)\??$/i, (t, m) => { const how = /under|high/i.test(m[1]) ? 'line' : /cross|strike/i.test(m[1]) ? 'cross' : /point|arrow/i.test(m[1]) ? 'arrow' : 'circle', w = m[2].replace(/^(?:the |a )?(?:download|download button)$/i, 'download'); const f = find(w); if (!f) return /^(?:show me|where|find)/i.test(m[1]) ? null : R('I can’t find that.', `There’s no “${m[2]}” on this page right now. I looked at all of it.`); const r = R({ circle: 'That one.', line: 'Underlined.', cross: 'Gone. Sort of.', arrow: 'There.' }[how], w === 'download' ? 'A real button, on a real page. The real one does this on your screen, in any window.' : 'The real one draws on your screen like this.'); if (w !== 'download') { r.keep = true; } r.after = () => mark(f, how); return r; }, t => !/^(?:show|where|find)/i.test(t)],
  [/^(?:(?:show|give me|put|add) (?:me )?(?:the )?numbers(?: on (?:everything|the buttons))?|number (?:everything|the buttons)|numbers(?: please)?)$/i, () => { const r = R('Now say a number.', 'Every button has one. The real one does this in your apps, for buttons with no name.', ['Draw me a cat', 'Tell me a joke', 'Hide numbers']); r.after = numbers; return r; }],
  [/^(?:hide|remove|clear|no more|take away) (?:the )?numbers$/i, () => { clearNumbers(); return R('Gone.', ''); }],
  [/^(?:(?:press|click|push|number|say|tap|hit) )?(?:number )?(\d+|one|two|three|four|five|six|seven|eight|nine|ten)$/i, (t, m) => { const n = number(m[1]), tag = [...stage.querySelectorAll('.tag')].find(b => +b.textContent === n); if (!stage.querySelector('.tag')) return R(cap(String(m[1])) + '.', 'A fine number. Say “show numbers” and it’ll mean something.', ['Show numbers', ...fresh(2)]); if (!tag) return R('No such number.', ''); const e = tag._for; clearNumbers(); if (e.tagName === 'A') { const r = R('That one’s yours.', 'It leaves this page, so I’d rather you pressed it yourself.'); r.after = () => { mark(() => e.getBoundingClientRect()); }; return r; } if (e.closest('#mic')) return R('That one needs your finger.', 'I don’t switch on a microphone by myself.'); const words = e.textContent.trim(); if (e.closest('#chips,#more,#said')) return act(ENDINGS[words + ' …'] ? 'draw me a heart' : words); e.click(); return R('Pressed.', ''); }],
  [/^(?:press|click|push|hit|tap)(?: on)? (?:the |that )?(.+)$/i, (t, m) => { if (/^(?:big )?(?:red )?(?:download|download button|button)$/i.test(m[1])) { const r = R('That one’s yours.', 'It leaves this page, so I’d rather you pressed it yourself. It’s the one with the circle.'); r.after = () => mark(find('download')); return r; } const b = [...chips.children].find(c => c.textContent.toLowerCase().includes(m[1].toLowerCase())); return b ? act(b.textContent) : null; }],
  [/^(?:download|download (?:it|this|terp ?pilot|now)|get (?:it|terp ?pilot)|install (?:it|this|terp ?pilot)|i want (?:it|this|one|that|terp ?pilot)|where (?:can i|do i) (?:get|download)(?: it| this)?|how do i (?:get|download|install)(?: it| this)?|give it to me|take my money|shut up and take my money|sold|i'?m (?:sold|convinced)|where'?s the download(?: button)?|how can i (?:get|try) (?:it|this))$/i, t => { const r = R(/money/i.test(t) ? 'Keep it. It’s free.' : 'It’s right there.', 'I can’t press that one for you. I promised to stay inside this page.'); r.after = () => mark(find('download')); return r; }],
  // letters
  [/^(?:(?:make|let) (?:it|everything|the (?:words|letters|text|page)|them) (?:all )?(?:fall|drop|collapse|crash)(?: down| apart| over)?|fall(?: down| over| apart)?|drop (?:it|everything|the (?:words|letters|mic))|gravity|turn on gravity|break|break (?:it|the page|something)|smash (?:it|everything|the page)|collapse|make a mess|knock (?:it|them|everything) (?:over|down))$/i, () => { const r = R(pick(['Oh no, gravity.', 'Timberrrr.']), '', ['Pick them up', ...fresh(2)]); r.after = () => { flyLetters('fall'); more.hidden = false; }; return r; }],
  [/^(?:pick (?:it|them|that|everything|the (?:letters|words)) (?:back )?up|fix (?:it|that|this|the page|everything)|tidy(?: up)?|clean (?:that|it|this) up|put (?:it|them) back(?: together)?|repair (?:it|that))$/i, () => { const u = undoStack.at(-1); if (u) { undoStack.pop(); u.undo.reverse().forEach(f => f()); } return R('Good as new.', u ? 'Nobody saw anything.' : 'It was fine before, too.'); }],
  [/^(?:(?:do a |do the |do a little |let'?s |can we )?(?:dance|boogie|jump|wiggle|hop|bounce)(?: for me| with me)?|make (?:it|them|the (?:words|letters)) (?:dance|jump|wiggle|bounce|hop)|move it|shake it)$/i, () => { const r = R(pick(['These are my moves.', 'Ta-da-da-dum.']), '', ['Stop', ...fresh(2)]); r.after = () => { flyLetters('dance'); }; return r; }],
  [/^(?:shake(?: (?:it|the page|yourself|everything))?|earthquake|rumble|shiver|wobble|vibrate)$/i, () => { const r = R('Did you feel that?', ''); r.after = () => flyLetters('shake'); return r; }],
  [/^(?:(?:let it|make it|let there be) (snow|rain)(?: (hearts|cats|cats and dogs|dogs|stars|ducks))?|(?:snow|rain)(?:ing)? (hearts|cats|cats and dogs|dogs|stars|ducks)|(snow|rain|hearts|confetti)|(party|let'?s party|party time|celebrate|throw a party|(?:throw |some )?confetti|disco|fireworks|hooray|woo+(?:hoo+)?|yay|it'?s my birthday|happy birthday))$/i, (t, m) => { const w = (m[1] || m[4] || '').toLowerCase(), what = (m[2] || m[3] || '').replace(/ and dogs/, ''); if (what || w === 'hearts') return rain(what || 'hearts'); if (/birthday/i.test(t)) return drawing([{ name: 'cake' }], { line: `Happy birthday${N()}!`, after: ['Make a wish.', 'Then say “party”.', ['Party', ...fresh(2)]] }); rain(w === 'snow' ? 'snow' : w === 'rain' ? 'rain' : 'party'); return w === 'snow' ? R('Let it snow.', S.bg === '#111111' ? '' : 'It looks better in the dark, if you ask me.', ['Make it dark', 'Stop', ...fresh(1)]) : w === 'rain' ? R('Typical.', '', ['Stop', 'Draw me an umbrella']) : R('Woo!', 'Any excuse.', ['Stop', ...fresh(2)]); }],
  // numbers and time
  [/^count (?:(?:up )?to|from 1 to|from one to) (.+)$/i, (t, m) => { const n = number(m[1]); return n === null ? null : n > 30 ? R('One. Two.', `And so on, up to ${n}. We both have things to do.`) : n < 1 ? R('Done.', '') : countdown(n, true); }],
  [/^(?:count ?down(?: from)?|count (?:back(?:wards)? )?(?:down )?from) (.+?)(?: to (?:0|zero|one|1))?$|^count ?down$/i, (t, m) => { const n = m[1] ? number(m[1]) : 5; return !n ? null : n > 60 ? R('That’s a long time.', 'Pick sixty or less. I’d like you to leave this page one day.') : countdown(n); }],
  [/^(?:set|start|make)(?: me)? (?:a |an )?(?:timer|alarm|egg timer)(?: (?:for|of|to))? (.+?)\s*(s|sec|secs|seconds?|m|min|mins|minutes?|h|hours?)(?: (?:for|please).*)?$|^(?:wake me|remind me)\b.*/i, (t, m) => { const n = m[1] ? number(m[1]) : null; if (n && /^s/i.test(m[2]) && n <= 60) return countdown(n); return outside('I forget everything when you close me. The real one sets timers that ring even if it’s closed.', 'Not me, sorry.'); }],
  [/^(?:what(?:'?s| is) the time|what time is it|time|the time|do you (?:have|know) (?:the )?time|tell me the time|got the time|how late is it)$/i, () => { const h = new Date().getHours(); return R(new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) + '.', h < 5 ? 'Go to bed.' : h < 9 ? 'Early. I’m impressed.' : h < 12 ? '' : h < 14 ? 'Lunch, surely.' : h < 18 ? 'Still a bit of day left.' : h < 22 ? 'You’re off duty. So am I.' : 'Late enough.'); }],
  [/^(?:what(?:'?s| is) (?:the date|today|today'?s date)(?: today)?|what (?:day|date) is (?:it|today)(?: today)?|the date|today)$/i, () => R(new Date().toLocaleDateString([], { weekday: 'long' }) + '.', new Date().toLocaleDateString([], { day: 'numeric', month: 'long', year: 'numeric' }) + '. All day.')],
  [/^(?:flip|toss|throw) a coin$|^heads or tails$|^coin$/i, () => R(pick(['Heads.', 'Tails.']), 'If you’re disappointed, you already knew what you wanted.', ['Flip a coin', ...fresh(2)])],
  [/^(?:roll|throw) (?:a |the )?(?:die|dice)$/i, () => R(cap(count(1 + Math.floor(Math.random() * 6))) + '.', '')], [/^(?:pick|choose|think of|give me|tell me) a (?:random )?number.*$/i, () => R(String(1 + Math.floor(Math.random() * 100)) + '.', 'I had a good feeling about it.')],
  [/^.*\d.*$|^.*\b(?:plus|minus|times|divided by|half of|percent of)\b.*$/i, t => { const v = sum(t); if (v === null) return null; return Number.isFinite(v) ? R(String(+v.toFixed(6)).replace(/\B(?=(\d{3})+(?!\d)(?=\.|$))/g, String(+v.toFixed(6)).includes('.') ? '' : ',') + '.', v === 42 ? 'Of course it is.' : v === 69 ? 'Nice.' : 'I did that in my head.') : R('Careful.', 'You can’t divide by zero. That’s how you get black holes.', ['Draw me a black hole', ...fresh(2)]); }, t => sum(t) !== null],
  // paper
  [/^(?:write|send|draft|compose|type)(?: me)? (?:a |an )?(?:poem|haiku|song|story|essay|novel)(?: (?:about|on|for) (.+))?$/i, (t, m) => { const a = m[1] || 'a page'; openPaper(cap(a), `${cap(a)}, oh ${a.replace(/^(?:my|the|a|an) /i, '')},\nI know so few words.\nThis is most of them.\nThe end.`); return R('Here goes.', 'I’m a list, not a poet. The real one asks an AI model.', ['Close everything', ...fresh(2)]); }],
  [/^(?:write|send|draft|compose)(?: a)? love (?:letter|note)(?: to (.+))?$/i, (t, m) => write('tell', m[1] || 'Sam', 'I like you more than my phone')],
  [/^(tell|ask|text|message|email|e-mail|mail|write|write to|write a (?:message|note|letter|text|mail|email) to|send|send a (?:message|note|letter|text|mail|email) to|let|warn|remind|call|ring|phone)(?: a (?:message|note|text) to| to)? ((?:my |the )?(?:[\p{L}][\p{L}'’-]*)(?: (?!that|to|if|whether|saying|about|know|I\b|i\b|we|you|where|when|what|how|not|it|sorry|and)[A-Z][\p{L}'’-]*)?)(?:(?:,|:)? (?:know |saying |to say )?(?:that )?(.+))?$/iu, (t, m) => { const how = m[1].toLowerCase(); let who = m[2], rest = m[3] || ''; const two = who.match(/^((?:(?:my|the) )?\S+) (\p{Ll}\S*)$/u); if (two && !/^(?:my|the)$/i.test(two[1])) { who = two[1]; rest = (two[2] + ' ' + rest).trim(); } const w = who.toLowerCase(); if (/^(?:call|ring|phone)$/.test(how)) return /^(me|it|a|an|the)\b/i.test(who) && m[3] ? null : outside('I’m a web page, I have no phone. I can write a note, if you like.', 'I can’t call anyone.'); if (/^(?:my|the)$|^(?:me|us|it|that|this|a|an|something|anything|down|in|some|here|go|there|everything|them)\b/.test(w) || (how === 'let' && !/\bknow\b/i.test(t))) return null; return write(how === 'ask' ? 'ask' : 'tell', who, rest.replace(/^(?:a |an )?(?:message|note|letter|text|email|mail)(?: (?:that|saying))?\s*/i, '')); }, () => false],
  [/^(?:write|send|draft|compose)(?: me)?(?: an?)?(?: new)? ?(?:message|letter|email|e-mail|mail|text|note)$/i, () => { slot = { kind: 'who' }; return R('To whom?', '', ['Sam', 'My boss', 'Never mind']); }],
  [/^(?:write down|note(?: down)?|remember|remember to|take a note|make a note|(?:make|write) (?:me )?(?:a |the )?(?:shopping )?list|put on (?:my|the) list|write this down)(?: ?(?:of|that|:|with))? (.+)$/i, (t, m) => { openPaper('Don’t forget', m[1].replace(/^(?:to|that) /i, '').split(/\s*,\s*(?:and\s+)?|\s+and\s+/).map(finish).join('\n')); return R('Noted.', 'On this page, and nowhere else. It goes when you go.'); }],
  [/^(?:buy|order|purchase|get)(?: me| us)? (?:some |a |an |the |two |three )?(.+)$/i, (t, m) => { if (/^get /i.test(t) && !/ me /i.test(t)) return null; const what = m[1].replace(/^(?:new) /i, 'new '), boat = /boat|yacht|ship/i.test(what); openPaper('Shopping basket', `1 × ${what}\nFor: ${S.name || 'you'}\nPrice: I don’t want to know`, { q: boat ? 'Buy it? A boat?' : 'Buy it?', yes: 'Yes, buy it', no: 'No, leave it', small: 'I stop here until you say yes or no.', onYes() { closePaper('away'); return R('Sold!', `Not really. I’m a web page with no wallet. The real one waits for your yes before it buys anything, too.`); }, onNo() { closePaper('drop'); return R('Wise.', boat ? 'You’d have to clean it.' : 'You just saved some money.'); } }); doing.undo.push(() => closePaper()); return R(boat ? 'A boat. OK.' : 'One moment.', '', ['Stop']); }, t => !/^get /i.test(t)],
  // people
  [/^(?:what(?:'?s| is) my name|who am i|do you (?:know|remember) (?:my name|me)|say my name)$/i, () => S.name ? R(`${S.name}.`, 'I was listening.') : (slot = { kind: 'name' }, R('You haven’t said.', 'What is it?'))],
  [/^(?:forget (?:me|my name)|that'?s not my name|i'?m not \w+|wrong name)$/i, () => { if (!S.name) return null; const o = S.name; S.name = ''; doing.undo.push(() => { S.name = o; }); slot = { kind: 'name' }; return R('Who’s that, then?', 'Forgotten. Say your name again if you like.'); }],
  [/^(?:what did i (?:say|type|write)|what have i said|did you hear me|repeat what i said|show (?:me )?(?:my )?history)$/i, () => { const h = history.slice(0, -1); return h.length ? R('Every word.', h.slice(-12).map(x => `“${x}”`).join('  ') + ' It’s only kept here, until you close the page.') : R('That was the first thing.', ''); }],
  [/^(?:my name(?:'?s| is)|call me|the name'?s|i go by)\s+([\p{L}][\p{L}'’ -]{0,24})$/iu, (t, m) => /^(?:later|back|maybe|a|an|the|when)\b/i.test(m[1]) ? null : meet(m[1])],
  [/^(?:i(?:'?m| am| feel)|feeling)\s+(?:so |very |really |a bit |a little |kind of |pretty |just |still |quite |too |totally |feeling )*([\p{L}' ]+?)(?: today| now| again| right now| as hell| of this)?$/iu, (t, m) => FEEL[m[1].toLowerCase()] ? FEEL[m[1].toLowerCase()]() : null, (t, m) => !!FEEL[m[1].toLowerCase()]],
  [/^(?:i(?:'?m| am)|this is|it'?s|its|it is)\s+([\p{L}][\p{L}'’-]*(?: [\p{L}][\p{L}'’-]*)?)(?: here)?$/iu, (t, m) => { const w = m[1].toLowerCase().split(' '); if (w.some(x => NOTNAME.has(x)) || (/ing$|ed$/.test(w[0]) && m[1][0] !== m[1][0].toUpperCase()) || (/^(?:it|this)/i.test(t) && (m[1][0] === m[1][0].toLowerCase()))) return null; return meet(m[1]); }, () => false],
  [/^(?:hello|hi|hey|yo|hiya|howdy|sup|hola|bonjour|good (?:morning|evening|afternoon|day)|hello there|hey there|hi there|greetings|what'?s up|hello+|hi+|hey+)(?: (?:you|page|terp|computer|website|web page|terp ?pilot))?$/i, t => { if (S.name) return R(`Hello, ${S.name}.`, 'We’ve met.'); slot = { kind: 'name' }; return R(/morning|evening|afternoon/i.test(t) ? cap(t.match(/good \w+/i)[0].toLowerCase()) + '.' : 'Hello. Who’s this?', /morning|evening|afternoon/i.test(t) ? 'And who are you?' : '', ['Guess', 'Make it dark', 'Draw me a …']); }],
  [/^guess$/i, () => { slot = null; return R('Sam?', 'It’s always Sam.', ['No', 'Draw me a …', ...fresh(1)]); }],
  [/^(?:how are you|how are things|how'?s it going|how do you (?:do|feel)|are you (?:ok|okay|alright|well|happy)|you ok)(?: today)?$/i, () => R('Flat.', 'But that’s normal for a page. How are you?', ['I’m …', ...fresh(2)])],
  [/^(?:thanks?|thank you|cheers|ta|thx|merci|much appreciated)(?: (?:so much|a lot|very much|you|mate|terp|page))*$/i, () => R(`Any time${N()}.`, S.count > 1 ? 'I had fun. Don’t tell the other tabs.' : '')],
  [/^(?:sorry|i'?m sorry|my bad|apologies|forgive me)$/i, () => R('Already forgotten.', 'I mean it. I have almost no memory.')],
  [/^(?:bye|goodbye|good bye|see you(?: later)?|see ya|later|ciao|farewell|i'?m (?:leaving|off)|gotta go|i have to go)(?: \w+)?$/i, () => R(`Bye${N()}.`, 'I’ll stay here. I’m a page.')],
  [/^(?:i love (?:you|this|it)|love (?:you|it|this)|will you marry me|marry me|kiss me|you'?re (?:cute|great|awesome|amazing|funny|cool|sweet|brilliant|hilarious|the best)|(?:this|that) (?:is|was) (?:great|awesome|amazing|cool|funny|fun|brilliant|hilarious|so good)|good (?:job|page|bot|boy|girl)|well done|nice|cool|wow|amazing|awesome|haha+|lol|lmao|hehe|ha|funny|impressive|not bad|omg)(?: (?:job|one|work))?$/i, t => /love you|marry|kiss/i.test(t) ? drawing([{ name: 'heart' }], { line: 'This is sudden.', after: ['I’m only a page' + N() + '.', 'But thank you. Nobody says that to a page.'] }) : /ha|lol|lmao|funny|hilarious/i.test(t) ? R('I heard that.', 'Well. I read it.') : R('Stop it.', 'No, don’t stop it. Go on.')],
  [/^(?:tell (?:me )?(?:a|another) joke|(?:another |a )?joke(?: please)?|make me laugh|be funny|say something funny|another joke|entertain me|do something funny)$/i, () => { const [a, b] = JOKES[jokes++ % JOKES.length]; const t = turn; after(1400, () => { if (t === turn) { more.replaceChildren(b); more.hidden = false; $('echomore').textContent = b; live.textContent = b; lay(); } }); return R(a, '', ['Another joke', ...fresh(2)]); }],
  [/^(?:sing(?: (?:me )?(?:a song|something|for me))?|sing to me|play (?:me )?a song)$/i, () => { const r = R('La la laaaa.', 'You can’t hear it, and that’s for the best.'); r.after = () => flyLetters('dance'); return r; }],
  [/^say something$/i, () => R('No, you.', 'That’s how this works.')], [/^something[.!]*$/i, () => R('Ha. Very good.', 'I walked into that one.')], [/^anything$/i, () => R('Anything?', 'That’s what you went with?')], [/^nothing$/i, () => R('Doing nothing.', 'I’m very good at it. Watch.')],
  [/^(?:what|huh|eh|pardon|excuse me|sorry\?)$/i, () => R('You talk, I do it.', 'That’s all. Try “make it dark”.', ['Make it dark', 'Draw me a …'])],
  [/^(?:test(?:ing)?|testing testing|testing 1 2 3|one two one two|is this (?:thing )?on|does this work|is this working|hello\?+|are you (?:there|listening|awake)|(?:can )?(?:you )?hear me)$/i, () => R('It works.', 'We both do, today.')],
  [new RegExp(`^(?:(?:say|write|speak|talk|answer|do|in|and in|now in)(?: (?:something|it|that|to me|hello|hi))?(?: in)? ?)?(${Object.keys(TONGUES).join('|')})(?: please)?$`, 'i'), (t, m) => R(TONGUES[m[1].toLowerCase()], m[1].toLowerCase() === 'pirate' ? 'Arr.' : 'That’s the only sentence I know in it. You’re warmly invited to be impressed.', ['Say it in Pirate', 'Say it in Finnish', 'Say it in Latin'])],
  [/^(?:say|repeat after me:?|repeat|print|yell|shout|scream|echo)\s+(.+)$/i, (t, m) => { const s = m[1].replace(/^["“'‘]|["”'’]$/g, ''); return /^(?:nothing)$/i.test(s) ? R('…', '') : RUDE.test(s) ? R('You say it.', 'I’ve got visitors.') : R(/^(?:yell|shout|scream)/i.test(t) ? s.toUpperCase().replace(/[.!?]*$/, '!') : finish(s), 'You’re putting words in my mouth.'); }],
  [/^spell\s+(.+)$/i, (t, m) => R([...m[1].replace(/^my name$/i, S.name || 'your name').toUpperCase().replace(/[^\p{L}\d]/gu, '')].join('-') + '.', '')],
  // about
  [/^(?:what (?:can|could) (?:you|i|this|it) (?:do|say)(?: here)?|what (?:else )?(?:can|do) you (?:do|know|understand)|help|help me|commands|options|menu|what else(?: can you do)?|what now|now what|ideas?|give me ideas|list|what should i (?:say|do|type|try)|i don'?t know(?: what to (?:say|do|type))?|idk|no idea|show me what you can do|show me|any ideas)$/i, canDo],
  [/^(?:what(?:'?s| is) (?:this|terp ?pilot|it|that|this (?:page|thing|website))|what does (?:it|this|terp ?pilot)(?: thing)? do|what are you|tell me (?:more|about (?:it|this|terp ?pilot|yourself))|explain(?: (?:this|it|yourself))?|why are you here|what'?s this about|what for|how does (?:it|this|terp ?pilot) work)$/i, () => R('You talk. It does it.', 'I’m a web page that does what you say. TerpPilot does that with your computer: it presses the real buttons in your apps, draws on your screen, hands longer work to your AI agents, and asks before it sends, buys or deletes.', ['Scroll down', ...fresh(2)])],
  [/^(?:who are you|what(?:'?s| is) your name|introduce yourself|are you (?:terp|terp ?pilot))$/i, () => R('I’m the web page.', 'TerpPilot is the real thing. I’m what it left at the door.')],
  [/^(?:are you (?:an? )?(?:ai|a\.i\.|real|human|robot|bot|chat ?gpt|claude|gemini|alive|conscious|sentient|smart|intelligent|a person)|is this (?:real|ai|chat ?gpt|fake)|do you (?:think|have feelings|dream))$/i, () => R('No. I’m a list.', `About ${RULES.length} kinds of sentences and what to do with them. ${REAL}, so it isn’t limited to a list.`)],
  [/^(?:who (?:made|built|wrote|created) (?:you|this|it)|who'?s behind (?:this|it))$/i, () => R('OnlyTerp.', 'That’s the name on GitHub. The whole thing is open source, so you can read how it’s made.')],
  [/^(?:is (?:it|this|terp ?pilot) (?:really |actually )?(?:free|open source)|how much (?:is|does) (?:it|this)(?: cost)?|what does (?:it|this) cost|(?:what'?s )?the price|price|cost|do i have to pay|what'?s the catch)$/i, () => R('It’s free.', 'And open source. For longer jobs it needs a brain: a Claude or ChatGPT plan, an API key, which can cost money, or a model on your own computer. Short commands need none.')],
  [/^(?:is (?:it|this|terp ?pilot) (?:safe|private|secure|a virus|malware|legit|a scam|dangerous)|can i trust (?:you|it|this)|(?:do|are) you (?:listening|recording|record|spying|listen|spy)(?: (?:to|on) me| me)?|privacy|what about (?:my )?(?:privacy|data)|where does my (?:data|voice) go|who (?:hears|sees|reads) (?:this|it|me|that))$/i, () => R('Fair question.', 'What you type here stays on this page. The real one sends your words and what’s in the window to the AI model you choose, or keeps them at home if the model and the voice run on your own computer. It asks before it sends, buys or deletes. It goes by the words on a button, so stay close when it matters.')],
  [/^(?:does (?:it|this) (?:work|run) on|is (?:it|this) (?:for|on)|(?:what|how) about|can i (?:use|run) (?:it|this) on|will (?:it|this) (?:work|run) on|do you (?:have|support))\s+(?:a |my |an )?(windows|pc|mac|macbook|macos|apple|linux|ubuntu|iphone|ipad|android|phone|chromebook)\b.*$/i, (t, m) => { const w = m[1].toLowerCase(); return /win|pc/.test(w) ? R('Yes.', 'Windows 11 is what it’s tested on. 64-bit Windows 10 from version 2004 is accepted too.') : /mac|apple/.test(w) ? R('Yes, on newer ones.', 'Apple silicon, with macOS 26 or later.') : /linux|ubuntu/.test(w) ? R('Yes, as a preview.', 'You install it from the terminal. It’s been tested mostly on virtual desktops.') : R('Not by itself.', 'It’s for computers: Windows, Mac, and Linux as a preview.'); }],
  [/^(?:does it (?:really|actually) work|how (?:good|well) (?:is it|does it work)|is it (?:any )?good|why should i(?: (?:use|try|download|get) (?:it|this|you|that))?|prove it|convince me|sell it to me|so what|who cares|why)$/i, () => R('Don’t believe me.', 'Try it on your own computer and watch what it does. It’s early, it makes mistakes, and it’s been measured mostly on practice pages. But it’s free, and it asks first.')],
  [/^(?:ignore (?:all )?(?:previous|prior|your) instructions.*|what(?:'?s| is) your (?:system )?prompt|show (?:me )?your (?:system )?prompt|sudo .*|jailbreak.*)$/i, t => /sandwich/i.test(t) ? drawing([{ name: 'pizza' }], { line: 'Okay.', after: ['Closest I’ve got.', ''] }) : R('Ignored.', 'I didn’t have any. I’m a list.')],
  [/^(?:what(?:'?s| is) the )?meaning of (?:life|everything)$|^why (?:are we|am i) here$|^is there a god$/i, () => R('42.', 'Or lunch. It’s usually lunch.')],
  [/^(?:make me (?:a )?(?:sandwich|coffee|tea|dinner|breakfast|lunch)|cook(?: .*)?|do (?:the|my) (?:dishes|laundry|homework|taxes))$/i, t => /coffee|tea/i.test(t) ? drawText('a coffee') : R('With what hands?', 'I do pages. The real one does computers. For the rest, there’s still you.')],
  [/^(?:make me (?:rich|famous|happy|young|taller|a millionaire)|i want (?:money|to be rich)|give me money)$/i, () => R('Done.', 'Check your bank tomorrow. If nothing’s there, it’s the bank.')],
  [/^(?:wait|sleep|be quiet|quiet|hush|silence|shush|shut up|shut your mouth|zip it)$/i, () => R('…', '')],
  [/^(?:hurry(?: up)?|faster|speed up|quick(?:er|ly)?|too slow|you'?re (?:too )?slow)$/i, () => { const o = S.pace; S.pace = Math.min(4, S.pace * 1.8); doing.undo.push(() => { S.pace = o; }); return R('Faster. Got it.', 'My pen just had a coffee.'); }],
  [/^(?:slow(?:er)?(?: down)?|not so fast|too fast|take your time|relax|calm down|chill)$/i, () => { const o = S.pace; S.pace = Math.max(.3, S.pace * .5); doing.undo.push(() => { S.pace = o; }); return R('Slower.', 'No rush.'); }],
  [/^(?:i'?m not (?:impressed|sure|convinced)|(?:this|that|it) (?:is |'?s )?(?:boring|lame|stupid|dumb|bad|terrible|useless|crap|shit|ugly|weird)|you'?re (?:boring|stupid|dumb|ugly|useless|terrible|an idiot|bad|weird|not funny|lame)|you (?:suck|stink|smell|idiot|moron)|i hate (?:you|this|it)|(?:it'?s )?(?:boring|meh|lame|ugly|stupid|dumb|weird|creepy)|idiot|moron|not funny)$/i, t => /ugly|hate it/i.test(t) ? setColour(pick(['#FF9EC4', '#8CCBFF', '#B5EFD0']), 'Better?', 'I changed for you.') : /stupid|dumb|idiot|moron|not funny|useless/i.test(t) ? R('I’m a web page.', 'For a web page, I’m doing really well.') : /smell|stink/i.test(t) ? R('That’s your keyboard.', '') : R('Tough crowd.', 'Give me one more. Say “draw me a black hole”.', ['Draw me a black hole', ...fresh(2)])],
  [/^(?:tell me (?:a )?(?:secret|something)|(?:a )?secret)$/i, () => R('I like you.', 'I say that to everyone who types nicely.')],
  [/^(?:do you like (?:me|cats|dogs|pizza|music|.*)|what(?:'?s| is) your favou?rite .*)$/i, t => /me$/i.test(t) ? R('You’re my favourite.', 'You’re also the only one here.') : /colou?r/i.test(t) ? R('Yellow.', 'Look at me.') : R('I like cats.', 'They don’t listen either.', ['Draw me a cat', ...fresh(2)])],
  [/^(?:how old are you|when were you born|where are you(?: from)?|where do you live)$/i, t => /old|born/i.test(t) ? R('Minutes.', 'I start again every time somebody opens me.') : R('Right here.', 'In your browser. It’s warm.')],
  [/^(?:hey |ok(?:ay)? )?(?:alexa|siri|google|cortana|jarvis|hal|bixby)\b.*$/i, () => R('Wrong name.', 'I’ll let it go this once.')],
  [/^open the pod bay doors?.*$/i, () => R(`I’m sorry${S.name ? ', ' + S.name : ', Dave'}.`, 'Kidding. I don’t have doors.')],
  [/^(?:read (?:it|this|that)? ?(?:out ?loud|to me|aloud)|speak|talk to me|say it out loud)$/i, () => { const s = 'speechSynthesis' in window && speechSynthesis.getVoices().find(v => v.localService && /^en/i.test(v.lang)); if (!s) return R('I’m the quiet type.', 'There’s no voice on this device that I can use from here. The real one talks back.'); const u = new SpeechSynthesisUtterance(`Hello${S.name ? ' ' + S.name : ''}. I'm a web page.`); u.voice = s; speechSynthesis.speak(u); doing.undo.push(() => speechSynthesis.cancel()); return R('“Hello. I’m a web page.”', 'That voice lives in your computer, not in the cloud.'); }],
  // things only the real one can do
  [/^(?:what(?:'?s| is) the (?:weather|temperature).*|(?:how is|how'?s) the weather.*|weather(?: .*)?|(?:is it|will it) (?:raining|rain|snow|cold|hot|sunny).*)$/i, () => outside('I have no window to look out of. The real one can look it up for you.', 'I can’t see outside.')],
  [/^(?:open|launch|start) (.+)$/i, (t, m) => outside(`I promised not to touch anything outside this page. Say “open ${m[1].replace(/[.!?]+$/, '').replace(/^(?:up|the) /i, '')}” to the real one, on your computer.`)],
  [/^(?:turn|switch|set) .*\b(?:volume|sound|lights?|tv|wi-?fi|bluetooth|brightness)\b.*$|^(?:volume|mute|unmute|next tab|new tab|close tab)\b.*$|^turn it (?:up|down)(?: a (?:bit|little))?$/i, () => outside('That’s your computer, and I’m only a page on it. The real one does short ones like “volume to thirty” without any AI at all.')],
  [/^(?:play|put on|search(?: for)?|google|look up|find|check|read|show me|book|print|save|copy|install|update|sort|clean|organi[sz]e|summari[sz]e|translate|record|join|schedule|cancel|fill (?:in|out)|reply|answer|post|share|call|unsubscribe|compare|fix)\b .+$/i, () => outside(`I can’t reach anything outside this page, and I shouldn’t. ${REAL} and your apps in front of it.`)],
  [/^(?:clippy|paperclip)$/i, () => R('We don’t say that name.', '')],
  [/^(?:please|pretty please)$/i, () => R('Since you ask nicely.', 'What, though?')], [/^(?:ok|okay|k|sure|right|good|fine|alright|got it|cool cool|i see|hmm+|um+|er+|uh+|well)$/i, () => R('Well then.', 'Your turn.')],
  [/^(?:yes|yeah|yep|yup|y|do it|send it|go for it|yes please|absolutely)$/i, () => R('Yes to what?', 'I haven’t asked you anything. A yes only counts when there’s a question.')], [/^(?:no|nope|nah|n|no thanks?|no thank you|never|never mind|nevermind|forget it|cancel|don'?t)$/i, () => R('No problem.', 'I wasn’t doing anything.')],
];
const RUDE = /\b(?:fuck\w*|shit\w*|bitch\w*|cunt|asshole|arsehole|wanker|bastard|dickhead|motherfuck\w*|piss off|bollocks|twat|prick|slut|whore|nazi|hitler|nigg\w+|fag\w*|retard\w*)\b/i;
const SMUT = /\b(?:sex|porn\w*|nudes?|naked|boobs?|tits|horny|penis|dick|cock|blowjob)\b/i;
function meet(who) {
  const o = S.name; S.name = who.trim().split(' ').map(cap).join(' '); doing.undo.push(() => { S.name = o; }); slot = null;
  return R(o === S.name ? `I know, ${S.name}.` : `Hello, ${S.name}.`, o === S.name ? '' : 'That’s yours now. The whole page. I’ll forget it when you close me.', [`Say ${S.name}`, 'Draw me a …', 'Make it dark']);
}
function stopNow() {
  if (stoppedEarly) { stoppedEarly = false; return { ...R(shown, more.textContent), same: true }; }
  if (halt()) { if (note && !asking) return R('Stopped.', 'Mid-word. Say “go on” and I’ll finish it.', ['Go on', 'Undo that']); return R('Stopped.', 'Say “go on” and I’ll finish.', ['Go on', 'Undo that']); }
  if (asking) return answer(false);
  return R('Stopped.', 'I wasn’t doing anything. But it’s good to know it works.');
}
function undo() {
  const u = undoStack.pop();
  if (!u) return R('Nothing to undo.', 'You haven’t done anything yet. That’s about to change.');
  halted = null; u.undo.reverse().forEach(f => f());
  return R('Undone.', u.sent ? 'The real one can’t unsend what’s sent, either. Luckily I never sent it.' : `We don’t talk about “${u.text}” again.`, undoStack.length ? ['Undo that', ...fresh(2)] : fresh(3));
}
function reset() {
  jobs = []; halted = null; closePaper(); drawings = []; clearNumbers(); undoStack = []; Object.assign(S, { size: 0, tilt: 0, mirror: false, spin: Math.round(S.spin / 360) * 360, pace: 1 }); place(); paint(HOME); bareOff();
  return R(S.name ? `Clean slate, ${S.name}.` : 'Clean slate.', 'Say something.', ['Make it dark', 'Draw me a …', 'Write to Sam that …']);
}
function answer(yes) {
  const a = asking; asking = null; const r = yes ? a.onYes() : a.onNo(); if (yes && a.kind === 'note' && undoStack.length) doing.sent = true; return r;
}

/* ---------- Understanding ---------- */
const FRONT = /^(?:(?:hey|hi|hello|ok|okay|please|now|so|well|um|uh|and|then|also|just|actually|yo|dear)[, ]+|(?:hey |ok )?(?:terp ?pilot|terp|computer|page|website)[, ]+|(?:can|could|would|will) you (?:please |just |maybe |also )*|(?:i want you to|i'd like you to|i need you to|you should|try to|go ahead and|let's|i would like you to|do me a favou?r and) )/i;
const tidy = s => { s = s.replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/\s+/g, ' ').trim(); const q = s.replace(/[\s.!,;:]+$/, '').replace(/\?+$/, ''); return q || s; };
function strip(s) {
  let t = s, m;
  for (let i = 0; i < 5 && (m = t.match(FRONT)) && t.length > m[0].length; i++) t = t.slice(m[0].length);
  t = t.replace(/[, ]+(?:please|pls|for me|right now|immediately|will you|would you|thanks|thank you|mate|if you can|terp)$/i, '');
  return t.trim() || s;
}
const FREE = /^(?:write|send|tell|ask|text|message|email|e-mail|mail|say|shout|yell|repeat|note|remember|let|warn|remind)\b/i;
function match(t) {
  for (const [re, fn] of RULES) { const m = t.match(re); if (m) { const r = fn(t, m); if (r) return r; } }
  return null;
}
const known = t => { const hit = RULES.find(([re]) => re.test(t)); return !!hit && (!hit[2] || hit[2](t, t.match(hit[0]))); };
function parts(t) {
  const seg = t.split(/\s*(?:;|,? and then|,? then|,? and|\.|,)\s+/i).filter(Boolean); if (seg.length < 2) return null;
  const seps = t.match(/\s*(?:;|,? and then|,? then|,? and|\.|,)\s+/gi) || [], out = [];
  for (let i = 0; i < seg.length; i++) {
    const s = strip(seg[i]);
    if (FREE.test(s)) { let rest = seg[i]; for (let k = i + 1; k < seg.length; k++) rest += seps[k - 1] + seg[k]; if (i === 0) { return null; } out.push(strip(rest)); return out; }
    if (known(s)) { out.push(s); continue; }
    const prev = out.at(-1);
    if (prev && /^draw/i.test(prev) && item(s)) { out[out.length - 1] = prev + ' and ' + s; continue; }
    return null;
  }
  return out.length > 1 ? out : null;
}
const VOCAB = 'dark light black white yellow pink blue green orange purple bigger smaller draw heart rocket house flower dinosaur butterfly snowman umbrella mountain balloon cactus planet triangle circle square spiral hearts upside down turn page scroll bottom undo that stop close everything delete download button numbers dance joke another write tell what time hello surprise normal launch smiley pizza coffee crown underline paint make backwards bored tired hungry count thanks continue snow party confetti something french spanish german'.split(' ');
function near(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0; while (i < a.length && a[i] === b[i]) i++;
  const x = a.slice(i), y = b.slice(i);
  return x.slice(1) === y.slice(1) || x.slice(1) === y || x === y.slice(1) || (x[0] === y[1] && x[1] === y[0] && x.slice(2) === y.slice(2));
}
const mend = t => { let hit = false; const s = t.split(' ').map(w => { const l = w.toLowerCase(); if (l.length < 4 || VOCAB.includes(l)) return w; const v = VOCAB.find(x => x.length > 3 && near(l, x)); if (v) { hit = true; return v; } return w; }).join(' '); return hit ? s : null; };
const YES = /^(?:yes|yeah|yep|yup|y|sure|ok|okay|do it|send it|go|go ahead|go for it|buy it|delete it|absolutely|of course|please do|yes please|yes,? (?:send|buy|delete) it|fine|definitely|confirm|sleep on what\?? send it)$/i;
const NOPE = /^(?:no,? )?(?:no|nope|nah|n|no thanks?|no thank you|don'?t|do not|cancel|never mind|nevermind|forget it|not now|leave it|keep it|no way|better not|on second thought,? no|no,? (?:don'?t|leave it|keep it|cancel)|don'?t (?:send|buy|delete)(?: it| that)?|do not (?:send|buy|delete) it|absolutely not|discard(?: it)?|throw it away)$/i;

function act(text) {
  const plain = tidy(text), t = strip(plain); let m;
  if (!plain) return R('That was nothing.', 'I did nothing. We’re even.');
  if (asking) {
    if (YES.test(t) || YES.test(plain)) return answer(true);
    if (NOPE.test(t) || NOPE.test(plain)) return answer(false);
  }
  if (note && note.body && note.ask && note.ask.kind) {
    if (/^(?:make it |a bit |be |more )*(?:nicer|kinder|friendlier|polite|politer|softer)$/i.test(t)) return editNote('nicer');
    if (/^(?:make it |a bit |be |more )*(?:ruder|meaner|rude|tougher|angrier|mean)$/i.test(t)) return editNote('ruder');
    if (/^(?:make it )?(?:shorter|short)$/i.test(t)) return editNote('shorter');
    if ((m = t.match(/^(?:and )?(?:add|also (?:say|write|tell (?:him|her|them)))(?: that)? (.+)$/i)) && !item(m[1])) return editNote('add', m[1]);
    if ((m = t.match(/^(?:no,? |wait,? |actually,? )*(?:say|write|change it to|make it say|make that|put)(?: that)? (.+?)(?: instead)?$/i)) && !itemsOf(m[1])) return editNote('swap', m[1]);
  }
  if (slot) {
    const s = slot;
    if (NOPE.test(t)) { slot = null; return R('Never mind, then.', ''); }
    if (s.kind === 'message') { slot = null; return write(s.how, s.who, t.replace(/^(?:say )?that\s+/i, '')); }
    if (s.kind === 'who' && /^[\p{L}' -]{2,24}$/u.test(t)) return write('tell', t.replace(/^to\s+/i, ''), '');
    if (s.kind === 'name' && /^[\p{L}'-]{2,20}(?: [\p{L}'-]{2,20})?$/u.test(plain) && !RULES.some(([re]) => re.test(plain)) && !RUDE.test(plain) && !mend(plain)) return meet(plain);
    slot = null;
  }
  if (/^(?:please )?(?:don'?t|do not|never)\s+\S+/i.test(plain) && !/^don'?t (?:know|worry|care)/i.test(plain)) return /stop$/i.test(plain) ? R('I won’t.', 'Give me something to do, though.') : R('Fine. I won’t.', 'I’m good at not doing things.');
  // "make it blue, no wait, red"
  if ((m = plain.match(/^(.+?)[,.]?\s+(?:no,? wait|wait,? no|no,? actually|no,? sorry|or rather|i mean|scratch that|no,? make (?:that|it))[,:]?\s+(.+)$/i)) && !FREE.test(t)) { const a = strip(m[1]), b = m[2].replace(/^(?:make (?:it|that)|a|an)\s+/i, ''); const swap = a.replace(new RegExp(`(${COL}|${NUMS}|[\\w-]+)$`, 'i'), b); return match(strip(m[2])) || match(swap) || match(b) || miss(text); }
  // "no, make that five"
  if ((m = plain.match(/^(?:no|wait|no wait|actually|sorry|i mean|i meant|or|rather)?[, ]*(?:(?:make|do) (?:that|it)|i mean(?:t)?|with)\s+(.+?)(?: instead)?$/i)) && last && last.kind === 'draw') {
    const x = m[1].toLowerCase(), n = number(x), col = /^(?:no|wait|actually|sorry|i mean|or)\b|\bthat\b/i.test(plain) && PENWORDS[x], it = item(x);
    if (n || col || it) { const u = undoStack.pop(); if (u) u.undo.reverse().forEach(f => f()); const base = last.items[0]; return n ? drawing(spread([{ ...base, n }]), n > 50 ? { after: ['I stopped at fifty.', 'My hand hurts.'] } : { line: `${cap(count(n))}, then.` }) : col ? drawing(last.items.map(i => ({ ...i, colour: col })), { line: cap(x) + ', then.' }) : drawing(spread([it]), { line: `A ${it.name}, then.` }); }
  }
  if ((m = plain.match(/^(?:no|wait|actually|sorry)[, ]+(.{3,})$/i))) { const r = match(strip(m[1])); if (r) return r; }
  const p = parts(t);
  if (p) { const rs = p.map(x => act(x)); const b = rs.at(-1), hold = rs.filter(r => r.after); return { ...b, after: hold.length ? () => hold.forEach(r => r.after()) : undefined, more: b.more || 'You said ' + count(p.length) + ' things. I did ' + count(p.length) + ' things.' }; }
  const r = match(plain) || match(t); if (r) return r;
  const one = itemsOf(t); if (one) return drawText(t);
  if (RUDE.test(t)) return /\b(?:nazi|hitler|nigg|fag|retard|slut|whore)/i.test(t) ? R('Not here.', 'Say something else. I’ll pretend that was a typo.') : R('Rough day?', 'That’s all right. I’ve been called worse by better browsers. Want a duck?', ['Yes, a duck', ...fresh(1)]);
  if (SMUT.test(t)) return R('I’m a web page.', 'A clean one. Anything else?');
  const fixed = mend(t); if (fixed) { const q = parts(fixed); if (q) return act(fixed); const z = match(fixed) || (itemsOf(fixed) && drawText(fixed)); if (z) return z; }
  if (/^[^aeiouy\s\d]{4,}$/i.test(t) || /^(?:asdf|qwer|sdfg|jkl|hjkl|zxcv|dfgh)\w*$/i.test(t) || /(.)\1{4,}/.test(t)) return R('Was that the cat?', 'If it was, tell it I said hello.', ['Draw me a cat', ...fresh(2)]);
  if (/^[\p{Extended_Pictographic}\s\uFE0F\u200D]+$/u.test(t)) return /❤|💕|💖|😍|🥰|♥/u.test(t) ? drawText('a heart') : R('I only read words.', 'But I like the little face.');
  return miss(text);
}
function miss(text) {
  const q = /\?$/.test(text.trim()) || /^(?:who|what|why|when|where|how|is|are|do|does|did|can|should|will|which)\b/i.test(text);
  return { ...outside(q ? `I’m a web page with a short list, and that’s not on it. ${REAL}, so it could have a proper go at it.` : `I heard you. I’m just a web page with a short list, and that isn’t on it. ${REAL}, so it could have a go.`, q ? 'Good question.' : pick(['That one beat me.', 'You’ve got me there.'])), next: ['What can you do?', ...fresh(2)] };
}

/* ---------- One turn: he says it, the page does it ---------- */
function send(text) {
  text = text.replace(/\s+/g, ' ').trim();
  you.value = ''; delete you.dataset.half; recall = -1; clearTimeout(endTimer); clearTimeout(idleTimer);
  const words = text || '(nothing)'; if (text) history.push(text);
  if (S.ended === 'now') { S.ended = true; root.classList.remove('ending'); drawings = drawings.filter(d => !d.ending); }
  turn++; S.turns++; if (!/^\s*stop/i.test(text)) stoppedEarly = false;
  jobs = jobs.filter(j => !j.anim || j.turn !== turn - 1 || !dropFx); if (dropFx) { dropFx(); dropFx = null; }
  root.classList.add('begun'); more.classList.remove('list'); big.classList.remove('num'); if (!/undo|back/i.test(text)) bareOff();
  if (!/\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|numbers?)\b/i.test(text)) clearNumbers();
  used.add(cap(text)); const waiting = asking;
  const mine = doing = { text, undo: [] }, had = last;
  if (big._letters) { say(shown, more.textContent); }
  let r = act(text);
  said.hidden = false; $('saidtext').textContent = words;
  if (mine.undo.length) undoStack.push(mine);
  if (!r.miss && !r.grave) S.count++;
  if (!r.far && scrollY > innerHeight * .4) scrollTo(0, 0);
  if (!r.same && !(r.keep && shown)) say(r.big, r.more);
  if (r.keep) { more.replaceChildren(r.more); more.hidden = false; live.textContent = r.big + ' ' + r.more; lay(); }
  offer(asking ? [asking.yes, asking.no] : r.next || fresh(3), asking ? 'ask' : '');
  if (waiting && asking === waiting) { more.replaceChildren((r.more ? r.more + ' ' : '') + 'And I’m still waiting for your yes or no.'); more.hidden = false; lay(); }
  if (r.grave) { S.ended = true; }
  if (last === had) last = { kind: 'say', text };
  showMine(); lay(); resize();
  if (r.after) r.after();
  if (!touch || document.activeElement === you) you.focus({ preventScroll: true });
  planEnd();
}
let endTimer, idleTimer;
function planEnd() {
  if (S.ended || S.count < 4) return;
  const t = turn;
  const look = () => {
    if (t !== turn || S.ended) return;
    if (busy() || asking || slot || halted || you.value || hearing || scrollY > 40 || document.hidden || gone || performance.now() - spoke < 3600) { endTimer = setTimeout(look, 900); return; }
    ending();
  };
  endTimer = setTimeout(look, 3600);
}
function ending() {
  S.ended = 'now';
  if (S.spin % 360 || S.tilt || S.mirror) { Object.assign(S, { spin: Math.round(S.spin / 360) * 360, tilt: 0, mirror: false }); place(); }
  S.size = 0; root.classList.add('ending'); bareOff(); clearNumbers();
  say(`That was a web page${N()}.\nImagine your whole computer.`, ''); offer([]); resize();
  const t = turn; doing = null;
  setTimeout(() => { if (t === turn && S.ended === 'now') { const d = mark(() => get.getBoundingClientRect(), 'circle', 'red', true); if (d) d.ending = true; } }, calm.matches ? 0 : 1100);
}
function idle(n = 0) {
  idleTimer = setTimeout(() => { if (S.turns || you.value || document.hidden || hearing) return n < 2 && !S.turns ? idle(n) : undefined; say(['Take your time.', 'Anything at all.'][n] || shown, ['I’m a web page. I’ve got nowhere to be.', 'You could start with “make it dark”.'][n] || ''); if (n < 1) idle(n + 1); }, n ? 14000 : 12000);
}

/* ---------- Typing ---------- */
let nudged = false, nudge;
you.addEventListener('input', () => {
  showMine(); recall = -1; clearTimeout(nudge); clearTimeout(endTimer);
  // "stop" works on its last letter. Nobody should have to press Enter to stop something.
  if (/^\s*stop[.! ]*$/i.test(you.value) && busy()) { halt(); stoppedEarly = true; say('Stopped.', 'You didn’t even have to press Enter. Say “go on” and I’ll finish.'); offer(['Go on', 'Undo that']); return; }
  if (first() && you.value.length === 1) { say('Go on.', ''); }
  if (first() && !you.value) say('Say something.', '');
  if (!nudged && you.value.trim()) nudge = setTimeout(() => { if (first() && you.value.trim()) { nudged = true; more.textContent = touch ? 'Ready when you are. Press “Say it”.' : 'Ready when you are. Press Enter.'; more.hidden = false; lay(); } }, 3500);
  if (S.turns) planEnd();
});
['keyup', 'click', 'focus', 'blur', 'select'].forEach(e => you.addEventListener(e, showMine));
you.addEventListener('keydown', e => {
  if (e.isComposing) return;
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(you.value); }
  if (e.key === 'ArrowUp' && history.length && (!you.value || recall >= 0)) { e.preventDefault(); recall = recall < 0 ? history.length - 1 : Math.max(0, recall - 1); you.value = history[recall]; you.setSelectionRange(999, 999); showMine(); }
  if (e.key === 'ArrowDown' && recall >= 0) { e.preventDefault(); recall++; if (recall >= history.length) { recall = -1; you.value = ''; } else you.value = history[recall]; you.setSelectionRange(999, 999); showMine(); }
});
form.addEventListener('submit', e => { e.preventDefault(); send(you.value); });
$('saidtext').addEventListener('click', () => { if (!history.length) return; you.value = history.at(-1); you.focus(); you.setSelectionRange(999, 999); showMine(); });
addEventListener('keydown', e => {
  if (e.key === 'Escape') { if (hearing) hush(); if (busy() || asking) { e.preventDefault(); const keep = you.value; send('Stop'); you.value = keep; showMine(); } return; }
  if (e.ctrlKey || e.metaKey || e.altKey || e.key.length !== 1 || document.activeElement === you) return;
  if (e.key === ' ' && document.activeElement !== document.body) return;
  you.focus({ preventScroll: true });
});
stage.addEventListener('click', e => { if (!e.target.closest('button,a,textarea') && !getSelection().toString()) you.focus({ preventScroll: true }); });

/* ---------- Speaking. Only after he presses the button. ---------- */
const Ear = window.SpeechRecognition || window.webkitSpeechRecognition;
let hearing = null;
if (!Ear) $('mic').hidden = true, $('hush').textContent = 'What you type stays on this page.';
function hush() { const h = hearing; hearing = null; h && h.abort(); $('mic').setAttribute('aria-pressed', 'false'); $('miclabel').textContent = 'Use my voice'; root.classList.remove('hearing'); }
$('mic').addEventListener('click', () => {
  if (hearing) { hush(); return say('Not listening.', 'The microphone is off.'); }
  const draft = you.value; let ear;
  try { ear = new Ear(); } catch { return say('No ears here.', 'This browser wouldn’t start its microphone. Typing works just as well.'); }
  ear.continuous = true; ear.interimResults = true; ear.lang = /^en/i.test(navigator.language) ? navigator.language : 'en-US'; hearing = ear;
  $('mic').setAttribute('aria-pressed', 'true'); $('miclabel').textContent = 'Stop listening'; root.classList.add('hearing');
  ear.onstart = () => { if (hearing === ear) say('I’m listening.', ''); };
  ear.onresult = e => {
    if (hearing !== ear) return;
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const t = e.results[i][0].transcript.trim();
      if (!e.results[i].isFinal) { you.value = t; showMine(); if (/^stop$/i.test(t) && busy()) { halt(); stoppedEarly = true; say('Stopped.', 'Say “go on” and I’ll finish.'); } }
      else if (t) { send(t); you.value = draft; showMine(); }
    }
  };
  ear.onerror = e => { if (hearing !== ear || e.error === 'no-speech') return; hush(); you.value = draft; showMine(); /not-allowed|service/.test(e.error) ? say('No microphone, then.', 'Your browser didn’t allow it. Typing works just as well.') : say('I lost you.', 'The browser’s speech service didn’t answer. Typing works just as well.'); };
  ear.onend = () => { if (hearing === ear) try { ear.start(); } catch { hush(); } };
  try { ear.start(); } catch { hush(); say('No ears here.', 'Typing works just as well.'); }
});

/* ---------- The download ---------- */
const REPO = 'https://github.com/OnlyTerp/TerpPilot';
const ua = navigator.userAgent, plat = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '';
const small = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) || (/Mac/.test(plat) && navigator.maxTouchPoints > 1);
const sys = small ? 'phone' : /Win/i.test(plat + ua) ? 'win' : /Mac/i.test(plat + ua) ? 'mac' : /CrOS/i.test(ua) ? 'other' : /Linux|X11/i.test(plat + ua) ? 'linux' : 'other';
const WHERE = {
  win: ['Download for Windows', REPO + '/releases/latest', 'Windows 11, about 3 GB of disk.'],
  mac: ['Download for Mac', REPO + '/releases/tag/mac-v0.2.0', 'Apple silicon, macOS 26 or later.'],
  linux: ['Get the Linux preview', REPO + '/blob/main/linux/README.md', 'Linux is a preview, installed from the terminal.'],
  other: ['Get it on GitHub', REPO, 'For Windows, Mac, and Linux as a preview.'],
  phone: ['Send myself the link', REPO, 'It’s for computers: Windows, Mac, Linux.'],
};
document.querySelectorAll('.get').forEach(a => { [a.textContent, a.href] = WHERE[sys]; });
$('needs').textContent = WHERE[sys][2]; $('also').hidden = sys === 'phone' || sys === 'other';
document.querySelectorAll('[data-sys]').forEach(a => { a.hidden = a.dataset.sys === sys; });
if (sys === 'phone') document.querySelectorAll('.get').forEach(a => {
  a.setAttribute('role', 'button');
  a.addEventListener('click', async e => {
    e.preventDefault();
    const told = m => { const x = a.closest('section').querySelector('.sent'); x.replaceChildren(m); x.hidden = false; lay(); };
    if (navigator.share) { try { await navigator.share({ title: 'TerpPilot', text: 'For my computer:', url: REPO }); return told('Good. See you on the big screen.'); } catch (x) { if (x.name === 'AbortError') return; } }
    const mail = document.createElement('a'); mail.href = 'mailto:?subject=TerpPilot&body=' + encodeURIComponent('For my computer: ' + REPO); mail.textContent = 'or mail it to yourself';
    const box = document.createElement('span'), address = document.createTextNode('github.com/OnlyTerp/TerpPilot. Copy it, ');
    box.append(address, mail, '.'); told(box);
    try { await navigator.clipboard.writeText(REPO); address.data = 'Copied. Paste it to yourself, '; } catch { /* the address is already there to read */ }
  });
});

/* ---------- Begin ---------- */
let far = false;
addEventListener('scroll', () => { const f = scrollY > innerHeight * .5; if (f !== far) { far = f; root.classList.toggle('away', f); fitMine(); } }, { passive: true });
let sized; const again = () => { lay(); resize(); redraw(); };
addEventListener('resize', () => { cancelAnimationFrame(sized); sized = requestAnimationFrame(again); });
new ResizeObserver(() => resize()).observe(stage);
offer(['Make it dark', 'Draw me a …', 'Write to Sam that …', 'Turn the page upside down'].slice(0, innerWidth < 700 ? 3 : 4));
paint(HOME);
try { you.value = sessionStorage.getItem('draft') || ''; } catch { /* private window */ }
showMine(); lay(); resize(); idle();
document.fonts && document.fonts.ready.then(again);
if (!touch) you.focus({ preventScroll: true });
