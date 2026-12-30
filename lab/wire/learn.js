// From rows and the requests an app made for them to a recipe that makes the request for any row. No model.
//
// Every part of a request gets all the explanations that fit what was seen: always the same, a column written some way, an id looked up in
// something the page had read, a one-time value from the page, a new uuid. Each further row kills the explanations that were luck.
// `doubt` finds a row of the list for which those still alive disagree: that is the row to ask the app about next. When there is none,
// it does not matter any more which of them is the true one, for this list.
const { MONTHS } = require('./data.js')

const date = s => { const m = /^(\d{1,2}) (\w+) (\d{4})$/.exec(s); if (m && MONTHS.includes(m[2])) return `${m[3]}-${String(MONTHS.indexOf(m[2]) + 1).padStart(2, '0')}-${m[1].padStart(2, '0')}`; return /^\d{4}-\d\d-\d\d$/.test(s) ? s : undefined }
const num = s => /^-?\d{1,3}(,\d{3})*(\.\d+)?$|^-?\d+(\.\d+)?$/.test(s) ? s.replace(/,/g, '') : undefined
const yes = s => /^(yes|true|x|1)$/i.test(s) ? true : /^(no|false|0|)$/i.test(s) ? false : undefined
const on = (f, g) => s => { const x = f(s); return x === undefined ? undefined : g(x) }
const WAYS = {
  same: s => s, trim: s => s.trim(), crlf: s => s.replace(/\r?\n/g, '\r\n'), lower: s => s.toLowerCase(), upper: s => s.toUpperCase(),
  number: on(num, Number), digits: on(num, x => x), short: on(num, x => String(Number(x))), cents: on(num, x => Math.round(Number(x) * 100)), centsText: on(num, x => String(Math.round(Number(x) * 100))),
  day: on(date, x => x), us: on(date, x => `${x.slice(5, 7)}/${x.slice(8)}/${x.slice(0, 4)}`), eu: on(date, x => `${x.slice(8)}.${x.slice(5, 7)}.${x.slice(0, 4)}`),
  ms: on(date, x => Date.parse(x)), sec: on(date, x => Date.parse(x) / 1000), iso: on(date, x => new Date(x).toISOString()), space: on(date, x => new Date(x).toISOString().replace('T', ' ')), minute: on(date, x => x + 'T00:00'), second: on(date, x => x + 'T00:00:00'),
  yes: on(yes, x => x), yesText: on(yes, String), yesOne: on(yes, Number), yesOn: on(yes, x => x ? 'on' : undefined),
}
const GIVEN = { filled: s => s !== '', words: s => s.trim() !== '', yes: s => yes(s) === true, no: s => yes(s) === false }
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
const OWN = /^(user-agent|sec-|accept|origin|referer|cookie|host|content-length|connection|cache-control|pragma|upgrade-|if-|priority)/i
const eq = (a, b) => a === b
const parse = s => { try { return JSON.parse(s) } catch { return undefined } }
const plain = s => s.replace(/&#x([0-9a-f]+);/gi, (_, x) => String.fromCodePoint(parseInt(x, 16))).replace(/&#(\d+);/g, (_, x) => String.fromCodePoint(+x)).replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')

// ---------------------------------------------------------------- a request as parts, and back
function leaves(x, at = [], out = []) {
  if (x && typeof x === 'object' && Object.keys(x).length) for (const k of Object.keys(x)) leaves(x[k], [...at, Array.isArray(x) ? +k : k], out)
  else { const inner = typeof x === 'string' && /^\s*[{[]/.test(x) ? parse(x) : undefined; inner && typeof inner === 'object' && Object.keys(inner).length ? leaves(inner, [...at, '\0json'], out) : out.push([at, x]) }
  return out
}
function plant(list) {
  const top = { v: undefined }
  for (const [at, v] of list) { let o = top, k = 'v'; for (const s of at) { o[k] ??= typeof s === 'number' ? [] : {}; o = o[k]; k = s } o[k] = v }
  const fold = x => { if (!x || typeof x !== 'object') return x; if ('\0json' in x) return JSON.stringify(fold(x['\0json'])); for (const k of Object.keys(x)) x[k] = fold(x[k]); return x }
  return fold(top.v)
}
function split(q) {
  const u = new URL(q.url), type = Object.entries(q.headers).find(([k]) => /^content-type$/i.test(k))?.[1] ?? '', parts = new Map()
  const put = (kind, at, v) => parts.set(JSON.stringify([kind, ...at]), v)
  u.pathname.split('/').forEach((x, i) => put('path', [i], decodeURIComponent(x)))
  const seen = {}; for (const [k, v] of u.searchParams) put('query', [k, seen[k] = (seen[k] ?? -1) + 1], v)
  for (const [k, v] of Object.entries(q.headers)) if (!OWN.test(k) && !/^content-type$/i.test(k)) put('head', [k.toLowerCase()], v)
  let form = 'none'
  if (/json/.test(type)) { form = 'json'; for (const [at, v] of leaves(parse(q.body))) put('body', at, v) }
  else if (/urlencoded/.test(type)) { form = 'urlencoded'; const n = {}; for (const [k, v] of new URLSearchParams(q.body)) put('body', [k, n[k] = (n[k] ?? -1) + 1], v) }
  else if (/multipart/.test(type)) {
    form = 'multipart'; const n = {}, b = '--' + /boundary="?([^";]+)/.exec(type)[1]
    for (const x of q.body.split(b).slice(1, -1)) {
      const [, head, v] = /^\r\n([\s\S]*?)\r\n\r\n([\s\S]*)\r\n$/.exec(x), k = /name="([^"]*)"/.exec(head)[1]
      if (/filename="[^"]/.test(head)) throw new Error('a file goes with it')
      const i = n[k] = (n[k] ?? -1) + 1; for (const [at, y] of leaves({ v })) put('body', [k, i, ...at.slice(1)], y)
    }
  } else if (q.body) throw new Error(`a body of a kind I cannot read: ${type}`)
  return { method: q.method, origin: u.origin, form, parts }
}
function join(shape, list) {
  const of = kind => list.filter(([k]) => k[0] === kind).map(([k, v]) => [k.slice(1), v])
  const u = new URL(shape.origin); u.pathname = of('path').sort((a, b) => a[0][0] - b[0][0]).map(([, v]) => encodeURIComponent(v)).join('/')
  for (const [[k], v] of of('query')) u.searchParams.append(k, v)
  const b = of('body'), pairs = () => { const groups = new Map(); for (const [[k, i, ...at], v] of b) { const g = JSON.stringify([k, i]); groups.set(g, [...groups.get(g) ?? [], [at, v]]) } return [...groups].map(([g, l]) => [JSON.parse(g)[0], l.length === 1 && !l[0][0].length ? l[0][1] : plant(l)]) }
  return { method: shape.method, url: u.href, headers: Object.fromEntries(of('head').map(([[k], v]) => [k, v])), form: shape.form, body: shape.form === 'json' ? JSON.stringify(plant(b)) : shape.form === 'none' ? null : pairs() }
}

// ---------------------------------------------------------------- what the page had read
function* tables(q) {          // every "this name belongs to that id" in an answer
  const j = parse(q.answer)
  if (j !== undefined) {
    const walk = function* (x) { if (!x || typeof x !== 'object') return; if (!Array.isArray(x)) yield x; for (const y of Object.values(x)) yield* walk(y) }
    for (const o of walk(j)) yield Object.entries(o).filter(([, v]) => v !== null && typeof v !== 'object')
  } else for (const m of (q.answer ?? '').matchAll(/<option\b[^>]*?\bvalue="([^"]*)"[^>]*>([^<]*)/gi)) yield [['value', plain(m[1])], ['label', plain(m[2]).trim()]]
}
function hidden(q) { return [...(q.answer ?? '').matchAll(/<input\b[^>]*>/gi)].map(([t]) => ({ name: /\bname="([^"]*)"/i.exec(t)?.[1], value: plain(/\bvalue="([^"]*)"/i.exec(t)?.[1] ?? '') })).filter(x => x.name && x.value) }

// Where to read it again for another row: the same address, with his column in the place where this row's words stood.
function address(q, row) {
  const u = new URL(q.url), out = [{ url: q.url }]
  for (const [k, v] of u.searchParams) for (const [col, said] of Object.entries(row)) if (said.trim().length > 1 && v.includes(said)) out.unshift({ url: q.url, param: k, col, before: v.slice(0, v.indexOf(said)), after: v.slice(v.indexOf(said) + said.length) })
  return out
}
function reach(a, row) { const u = new URL(a.url); if (a.param) u.searchParams.set(a.param, a.before + row[a.col] + a.after); return u.href }
const headers = q => Object.fromEntries(Object.entries(q.headers).filter(([k]) => !OWN.test(k) || /^accept$/i.test(k)))

// ---------------------------------------------------------------- explanations
const carried = (trace, head, v) => trace.some(q => q.method === 'GET' && Object.entries(q.headers).some(([k, x]) => k.toLowerCase() === head && x === v))      // the page's reads carry it too: it says who he is, not what he does
function explain(v, row, trace, head) {
  const out = []
  for (const [col, said] of Object.entries(row)) for (const [way, f] of Object.entries(WAYS)) if (eq(f(said), v)) out.push({ k: 'column', col, way })
  for (const q of trace) if (q.method === 'GET' && q.answer) {
    for (const t of tables(q)) for (const [id, x] of t) if (eq(x, v)) for (const [name, y] of t) if (name !== id) for (const [col, said] of Object.entries(row)) if (y === said && said.trim() !== '')
      for (const from of address(q, row)) out.push({ k: 'lookup', col, id, name, from, headers: headers(q) })
    if (typeof v === 'string' && v.length > 7) for (const h of hidden(q)) if (h.value === v) out.push({ k: 'hidden', name: h.name, from: { url: q.url }, headers: headers(q) })
  }
  if (typeof v === 'string') for (const [col, said] of Object.entries(row)) if (said.trim().length > 2 && v !== said && v.includes(said)) out.push({ k: 'inside', col, before: v.slice(0, v.indexOf(said)), after: v.slice(v.indexOf(said) + said.length) })
  out.push({ k: 'always', v })
  if (head && carried(trace, head, v)) out.push({ k: 'session', head })
  if (UUID.test(v)) out.push({ k: 'uuid' })
  const seen = new Set(); return out.filter(x => { const s = JSON.stringify(x); return !seen.has(s) && seen.add(s) })
}
const RANK = { column: 0, lookup: 1, hidden: 1, inside: 2, uuid: 2, session: 2, always: 3 }

// `read(url, headers, fresh)` gives an answer of the app. A lookup counts only if exactly one id has this name.
async function value(e, row, read) {
  if (e.k === 'always') return e.v
  if (e.k === 'column') return WAYS[e.way](row[e.col])
  if (e.k === 'inside') return e.before + row[e.col] + e.after
  if (e.k === 'uuid' || e.k === 'session') return NEW
  if (e.k === 'hidden') { const h = hidden({ answer: await read(e.from.url, e.headers, true) }).filter(x => x.name === e.name); return h.length ? h[0].value : undefined }
  const ids = new Set(); for (const t of tables({ answer: await read(reach(e.from, row), e.headers) })) { const o = Object.fromEntries(t); if (o[e.name] === row[e.col] && o[e.id] !== undefined) ids.add(o[e.id]) }
  if (ids.size > 1) throw Object.assign(new Aside(`${ids.size} entries are called "${row[e.col]}"`), { ids })
  return [...ids][0]
}
class Aside extends Error {}
const NEW = Symbol('new'), GONE = Symbol('absent')

class Recipe {
  constructor() { this.seen = []; this.session = {}; this.parts = new Map() }

  async add(row, q, trace, read) {
    const s = split(q), n = this.seen.length
    if (n && (s.method !== this.shape.method || s.origin !== this.shape.origin || s.form !== this.shape.form)) throw new Error('the app sends another kind of request for this row')
    this.shape ??= { method: s.method, origin: s.origin, form: s.form }
    for (const [key, v] of s.parts) {
      const p = this.parts.get(key), [kind, name] = JSON.parse(key), head = kind === 'head' && name
      if (head) this.session[head] = v
      if (!p) { this.parts.set(key, { how: explain(v, row, trace, head), when: this.reasons(this.seen.map(x => x.row), [row]) }); continue }
      if (!p.how.length) continue
      const live = []; let spoke = false
      for (const e of p.how) {
        // The page was read again for this row, so a one-time value is compared with what stood in this reading.
        const was = e.k === 'uuid' ? UUID.test(v) : e.k === 'session' ? carried(trace, head, v) : e.k === 'hidden' ? trace.some(t => t.url === e.from.url && t.answer && hidden(t).some(h => h.name === e.name && h.value === v)) : await value(e, row, read).then(x => eq(x, v) || (e.k === 'lookup' && x === undefined && 'silent'), x => x.ids?.has(v))        // a list that does not hold the name (a page of 25) is not wrong, only silent. Two of one name: nothing learned
        if (was) live.push(e)
        if (was && was !== 'silent') spoke = true
      }
      if (!live.length && p.how.some(e => e.k === 'uuid')) p.how = []
      else p.how = spoke ? live : []
      p.when = p.when.filter(w => this.holds(w, row))
    }
    for (const [key, p] of this.parts) if (!s.parts.has(key)) p.when = p.when.length && p.when[0].k === 'ever' && p.when.length === 1 ? this.reasons([row], this.seen.filter(x => x.keys.has(key)).map(x => x.row)) : p.when.filter(w => !this.holds(w, row))
    this.seen.push({ row, keys: new Set(s.parts.keys()) })
  }

  // Why a part was there for these rows and not for those.
  reasons(without, having) {
    const all = [{ k: 'ever' }, ...Object.keys(having[0]).flatMap(col => Object.keys(GIVEN).map(g => ({ k: g, col })))]
    return all.filter(w => having.every(r => this.holds(w, r)) && without.every(r => !this.holds(w, r)))
  }
  holds(w, row) { return w.k === 'ever' || GIVEN[w.k](row[w.col]) }

  unknown() { return [...this.parts].filter(([, p]) => !p.how.length || !p.when.length).map(([k]) => JSON.parse(k).filter(x => x !== '\0json').join('.')) }

  async ways(p, row, read) {           // all that the living explanations say for this row
    const here = new Set(p.when.map(w => this.holds(w, row))), out = []
    if (here.has(false)) out.push(GONE)
    if (here.has(true)) for (const e of p.how) { const v = await value(e, row, read); if (v === undefined) { if (e.k === 'lookup') continue; out.push(GONE) } else out.push(e.k === 'hidden' ? NEW : v) }
    if (p.how.some(e => e.k === 'session')) return [NEW]
    return [...new Set(out)]
  }

  // The first row for which it still matters who is right, or nothing.
  async doubt(rows, read) {
    for (const row of rows) for (const [key, p] of this.parts) { let w; try { w = await this.ways(p, row, read) } catch (e) { if (e instanceof Aside) continue; throw e } if (w.length > 1) return { row, part: JSON.parse(key).slice(1).join('.'), says: w.map(String) } }
    return null
  }

  async make(row, read) {
    const list = []
    for (const [key, p] of this.parts) {
      if (!this.holds(p.when[0], row)) continue
      const how = [...p.how].sort((a, b) => RANK[a.k] - RANK[b.k]); let v
      for (const e of how) { v = await value(e, row, read); if (v !== undefined) break }
      if (v === undefined) { if (how[0].k === 'column') continue; throw new Aside(`nothing is called "${row[how[0].col]}"`) }
      list.push([JSON.parse(key), v !== NEW ? v : how.some(e => e.k === 'uuid') ? crypto.randomUUID() : this.session[JSON.parse(key)[1]]])
    }
    return join(this.shape, list)
  }

  // The same request, apart from what is new every time?
  async same(row, q, read) {
    const real = split(q).parts, mine = new Map()
    for (const [key, p] of this.parts) { if (!this.holds(p.when[0], row)) continue; const w = (await this.ways(p, row, read)); if (w.length !== 1) return `${key} is open`; if (w[0] !== GONE) mine.set(key, w[0]) }
    for (const [k, v] of mine) if (!real.has(k) || (v !== NEW && !eq(real.get(k), v))) return `${k}: it says ${String(v)}, the app says ${String(real.get(k))}`
    for (const k of real.keys()) if (!mine.has(k)) return `${k}: only the app has it`
    return ''
  }

  words() { return [...this.parts].filter(([k]) => /^\["(body|head|query)/.test(k)).map(([k, p]) => { const e = [...p.how].sort((a, b) => RANK[a.k] - RANK[b.k])[0], w = p.when[0]; return `${JSON.parse(k).filter(x => x !== '\0json' && x !== 0).slice(1).join('.')} = ${!e ? '?' : e.k === 'column' ? `${e.col} (${e.way})` : e.k === 'lookup' ? `${e.id} of the one whose ${e.name} is ${e.col}` : e.k === 'hidden' ? `one-time value ${e.name}` : e.k === 'uuid' ? 'new uuid' : e.k === 'session' ? '(his session)' : e.k === 'inside' ? `${e.before}{${e.col}}${e.after}` : /^\["head/.test(k) ? '(his session)' : JSON.stringify(e.v)}${w && w.k !== 'ever' ? `, only if ${w.col} is ${w.k}` : ''}` }) }
}

// The rows most likely to be treated in another way: the smallest, the largest, the longest, the empty and the odd ones of each column.
function edges(rows) {
  const out = new Set()
  for (const col of Object.keys(rows[0])) {
    const by = f => [...rows].sort((a, b) => f(a[col]) - f(b[col])), n = x => Number(num(x) ?? NaN), d = x => Date.parse(date(x) ?? '')
    for (const f of [n, d].filter(f => rows.every(r => !Number.isNaN(f(r[col])))).concat([x => x.length, x => (x.match(/[^\w ,.]/g) ?? []).length])) { const s = by(f); out.add(s[0]).add(s.at(-1)) }
  }
  return [...out]
}
module.exports = { Recipe, Aside, edges, split, join }
