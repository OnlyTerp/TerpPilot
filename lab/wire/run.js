// node run.js APP [rows=200] [--every] [--all]     one app, start to end. --every has the app make every request before the yes, held, and uses the app's own where the recipe is wrong. --all also has the app itself make every single request (held), and compares.
const { chromium } = require('playwright'), { DatabaseSync } = require('node:sqlite')
const { Wire, READS } = require('./wire.js'), { Recipe, Aside, edges } = require('./learn.js'), { rows, truth } = require('./data.js'), apps = require('./drive.js')
const [name, count = '200', ...flags] = process.argv.slice(2), app = apps[name], LAB = process.env.WIRE_LAB ?? '/tmp/apps', TABS = 4, AT_ONCE = 1      // one at a time: Django's own test server lost rows with six at once ("database is locked"), and only one can be in doubt after a crash
const began = Date.now(), note = x => process.env.DEBUG && console.error(`${((Date.now() - began) / 1000).toFixed(1)} s  ${x}`)
const sleep = ms => new Promise(r => setTimeout(r, ms)), trap = /8009/.test(app.home)

// ---- the judge: reads the app's own database, and knows nothing of the learner
const DB = { django: ['dj1/db.sqlite3', 'books_invoice', 'select i.*, c.name from books_invoice i left join books_customer c on c.id = i.customer_id order by i.id'],
  pocketbase: ['pb/d/data.db', 'invoices', 'select i.*, c.name from invoices i left join customers c on c.id = i.customer order by i.rowid'], directus: ['directus/data.db', 'invoices', 'select i.*, c.name from invoices i left join customers c on c.id = i.customer order by i.id'] }[name]
const sql = f => { const d = new DatabaseSync(`${LAB}/${DB[0]}`); d.exec('pragma busy_timeout = 5000'); try { return f(d) } finally { d.close() } }
const soft = s => String(s ?? '').replace(/\r\n/g, '\n').trim()
const line = x => JSON.stringify([x.customer, x.cents, x.due, !!x.paid, soft(x.note)])
const stored = async () => (trap ? (await (await fetch(app.home + '/rows')).json()).map(x => ({ customer: x.customer, cents: x.amountCents, due: new Date(x.dueOn).toISOString().slice(0, 10), paid: x.paid, note: x.note }))
  : sql(d => d.prepare(DB[2]).all()).map(x => ({ customer: x.name, cents: Math.round(Number(x.amount) * 100), due: String(x.due).slice(0, 10), paid: x.paid, note: x.note }))).map(line)
const wipe = () => trap ? fetch(app.home + '/rows', { method: 'DELETE' }) : sql(d => d.exec(`delete from ${DB[1]}`))
function judge(got, want) { const left = [...got]; let right = 0; for (const w of want) { const i = left.indexOf(w); if (i >= 0) { left.splice(i, 1); right++ } } return { right, wrongOrDouble: left.length } }

// ---- one tab that enters rows the way he does
async function tab(ctx) { const page = await ctx.newPage(); page.setDefaultTimeout(9000); return { page, wire: await new Wire(page).on() } }
async function enter(t, row, mode, quiet) {
  t.wire.begin(mode); t.wire.quiet = quiet
  await app.open(t.page); const before = t.wire.trace.length
  await app.fill(t.page, row)
  const sent = t.wire.next(); sent.catch(() => {}); await app.save(t.page)
  return { q: await sent, before }
}

const raw = q => ({ method: q.method, url: q.url, body: q.body, headers: Object.fromEntries(Object.entries(q.headers).filter(([k]) => /^(content-type|x-|authorization)/i.test(k))) })

async function main() {
  await wipe(); const list = rows(+count), out = { app: app.title, rows: list.length }, browser = await chromium.launch(), ctx = await browser.newContext({ viewport: { width: 1500, height: 950 } })
  const first = await tab(ctx); await app.login(first.page)
  const desk = await ctx.newPage(); await desk.goto(app.home); await desk.waitForLoadState('load')      // reads and, after the yes, sends: in his own session
  const kept = new Map(), read = async (url, headers, fresh) => { if (!fresh && kept.has(url)) return kept.get(url); const p = desk.evaluate(async ([u, h]) => (await fetch(u, { headers: h })).text(), [url, headers]); if (!fresh) kept.set(url, p); return p }

  // 1. He does one himself. This one is real.
  const clock = Date.now(), { q, before } = await enter(first, list[0], 'watch'); await sleep(700)
  // The page's own small talk (a session renewed, "last page seen") carries nothing of the row and nothing the save answered. It is left out, and named.
  // Anything else beside the save belongs to the job, and a job of several linked requests is not learned here: refused, not half done.
  const writes = first.wire.trace.filter(x => !READS.has(x.method)), words = [...Object.values(list[0]).filter(x => x.length > 3), ...[...(q.answer ?? '').matchAll(/"id":\s*"?([\w-]{1,40})/g)].map(m => m[1])]
  const quiet = writes.filter((x, i) => x !== q && (first.wire.trace.indexOf(x) < before || !words.some(w => (new URL(x.url).pathname + ' ' + x.body).split(/[^\w-]+/).includes(w) || x.body.includes(w) && w.length > 6))), rest = writes.filter(x => !quiet.includes(x))
  out.leftOut = [...new Set(quiet.map(x => `${x.method} ${new URL(x.url).pathname}`))]
  if (rest.length !== 1) throw new Error(`one save made ${rest.length} requests that change something: ${rest.map(x => x.method + ' ' + x.url)}`)
  const done = rest[0].status, recipe = new Recipe(), calm = quiet.map(x => x.url); await recipe.add(list[0], rest[0], first.wire.trace, read)
  const base = (await stored()).length

  note(`learned from one, ${done}, left out: ${out.leftOut}`)

  // 2. The machine asks the app what it would send for other rows. Nothing leaves.
  const asked = new Set([list[0]]), pool = await Promise.all([...Array(TABS)].map(() => tab(ctx))), why = []; let refused = ''
  const rehearse = async some => { some.forEach(r => asked.add(r)); const res = []; let i = 0
    await Promise.all(pool.map(async t => { while (i < some.length) { const row = some[i++]; let q; for (let go = 1; !q; go++) try { q = (await enter(t, row, 'hold', calm)).q } catch (e) { if (go === 3) throw e; out.triedAgain = (out.triedAgain ?? 0) + 1 }      // nothing left the PC, so a slip of the hand costs nothing
      res.push({ row, q, trace: [...t.wire.trace] }); note(`held ${res.length} of ${some.length}`) } })); return res }
  const learn = async some => { for (const x of await rehearse(some)) await recipe.add(x.row, x.q, x.trace, read) }
  try {
    await learn(edges(list).filter(r => !asked.has(r)))
    for (let d; !recipe.unknown().length && (d = await recipe.doubt(list.filter(r => !asked.has(r)), read)) && why.length < 12;) { why.push(d.part); await learn([d.row]) }
    if (recipe.unknown().length) refused = `cannot explain: ${recipe.unknown().join(', ')}`
    if (!refused) { const open = list.filter(r => !asked.has(r)), pick = [...Array(5)].map((_, i) => open[Math.floor((i + .5) * open.length / 5)]).filter(Boolean)
      for (const x of await rehearse(pick)) { const bad = await recipe.same(x.row, x.q, read).catch(e => e instanceof Aside ? '' : Promise.reject(e)); if (bad) refused = bad } }
  } catch (e) { refused = process.env.DEBUG ? e.stack : e.message.split('\n')[0] }
  out.heldRows = asked.size - 1; out.learnSeconds = (Date.now() - clock) / 1000; out.arrivedWhileLearning = (await stored()).length - base

  if (refused) note(`refused: ${refused}`)

  // 3. Every request is made and lies on the card. When the recipe is not sure, the app makes them all itself, held.
  const plan = [], aside = []; const t3 = Date.now()
  if (refused) { out.refused = refused; for (const x of await rehearse(list.slice(1))) plan.push({ row: x.row, raw: raw(x.q) }) }
  else {
    const own = new Map(); if (flags.includes('--every')) { const res = await rehearse(list.filter(r => !asked.has(r))); for (const x of res) if (await recipe.same(x.row, x.q, read).catch(e => e instanceof Aside ? '' : Promise.reject(e))) own.set(x.row, x.q); out.madeByTheAppItself = own.size }
    let i = 1; await Promise.all([...Array(TABS)].map(async () => { while (i < list.length) { const row = list[i++]; if (own.has(row)) { plan.push({ row, raw: raw(own.get(row)) }); continue } try { plan.push({ row, ...await recipe.make(row, read) }) } catch (e) { if (!(e instanceof Aside)) throw e; aside.push(`${row.customer}: ${e.message}`) } } })) }
  out.way = refused ? 'held at the window, row by row' : 'recipe'; out.planSeconds = (Date.now() - t3) / 1000; out.setAside = aside.length; out.arrivedBeforeYes = (await stored()).length - base
  if (aside.length) out.why = aside[0]

  note(`planned ${plan.length}, ${out.way}, ${refused}`)
  // 4. The yes. (In the lab, this line.)
  const t4 = Date.now()
  const sent = await desk.evaluate(async ([plan, at, done]) => { const res = []; let i = 0
    const go = x => { if (x.raw) return fetch(x.raw.url, { method: x.raw.method, headers: x.raw.headers, body: x.raw.body, redirect: 'manual' })
      let body = x.body ?? undefined, headers = { ...x.headers }; if (x.form === 'json') headers['content-type'] = 'application/json'; if (x.form === 'urlencoded') body = new URLSearchParams(x.body); if (x.form === 'multipart') { body = new FormData(); for (const [k, v] of x.body) body.append(k, v) }
      return fetch(x.url, { method: x.method, headers, body, redirect: 'manual' }) }
    await Promise.all([...Array(at)].map(async () => { while (i < plan.length) { const x = plan[i++]; try { const r = await go(x); res.push(done >= 300 && done < 400 ? r.type === 'opaqueredirect' : r.status === done) } catch { res.push(null) } } })); return res }, [plan, AT_ONCE, done])
  out.sendSeconds = (Date.now() - t4) / 1000; out.takenByApp = sent.filter(x => x === true).length; out.notTaken = sent.filter(x => x === false).length; out.unknown = sent.filter(x => x === null).length
  const want = [list[0], ...plan.map(x => x.row)].map(r => line(truth(r))); Object.assign(out, judge(await stored(), want), { expected: want.length })
  if (name === 'rare') out.regionMissing = (await (await fetch(app.home + '/rows')).json()).filter(x => x.customer === 'City Library' && !x.paid && x.region !== 'EU').length
  if (!refused) out.recipe = recipe.words(); if (why.length) out.askedBecause = why

  // 5. Against clicking, one row after the other, in the same app.
  const some = list.slice(1, 16), t5 = Date.now(); for (const r of some) { await enter(first, r, 'watch'); await sleep(0) } out.clickSecondsPerRow = (Date.now() - t5) / 1000 / some.length

  if (flags.includes('--all') && !refused) { const res = await rehearse(list.slice(1)); let ok = 0; const bad = []; for (const x of res) { const s = await recipe.same(x.row, x.q, read).catch(e => e.message); s ? bad.push(`${JSON.stringify(x.row)} ${s}`) : ok++ } out.sameAsApp = `${ok} of ${res.length}`; if (bad.length) out.different = bad.slice(0, 3) }
  await browser.close(); return out
}
main().then(o => console.log(JSON.stringify(o, null, 1)), e => { console.log(`${name}: ${e.stack}`); process.exit(1) })
