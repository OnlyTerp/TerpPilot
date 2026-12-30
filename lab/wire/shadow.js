// node shadow.js APP [rows=40]     He just works, in the order of his list, and shows nothing. Before each Save the learner guesses the request.
// + right, ? it knew that it did not know, - wrong. After how many rows does it say that it is ready, and is it? All of it is held, so nothing is stored.
const { chromium } = require('playwright'), { Wire } = require('./wire.js'), { Recipe, Aside } = require('./learn.js'), { rows } = require('./data.js'), apps = require('./drive.js')
const [name, count = '40'] = process.argv.slice(2), app = apps[name]
;(async () => {
  const browser = await chromium.launch(), ctx = await browser.newContext({ viewport: { width: 1500, height: 950 } }), seen = [], out = []
  const page = await ctx.newPage(); await app.login(page); const desk = await ctx.newPage(); await desk.goto(app.home)
  const kept = new Map(), read = (url, headers, fresh) => { if (fresh || !kept.has(url)) kept.set(url, desk.evaluate(async ([u, h]) => (await fetch(u, { headers: h })).text(), [url, headers])); return kept.get(url) }
  for (const seed of [7, 11, 23]) {
    const list = rows(+count, seed), got = []; let i = 0
    await Promise.all([...Array(4)].map(async () => { const p = await ctx.newPage(); p.setDefaultTimeout(9000); const w = await new Wire(p).on(); w.quiet = { includes: u => /auth-refresh|auth\/refresh|track\/page/.test(u) }
      while (i < list.length) { const n = i++; w.begin('hold'); await app.open(p); await app.fill(p, list[n]); const s = w.next(); s.catch(() => {}); await app.save(p); got[n] = { row: list[n], q: await s, trace: [...w.trace] } } await p.close() }))
    const recipe = new Recipe(), right = []; let ready = null
    for (const [n, x] of got.entries()) {
      if (n) right.push(await recipe.same(x.row, x.q, read).then(s => !s ? '+' : / is open$/.test(s) ? '?' : '-', e => '?'))
      await recipe.add(x.row, x.q, x.trace, read)
      if (ready === null && !recipe.unknown().length && !await recipe.doubt(list.slice(n + 1), read)) ready = n + 1
    }
    out.push({ seed, guessed: right.join(''), saysReadyAfter: ready, wrongAfterReady: right.slice(ready - 1).filter(x => x !== '+').length })
  }
  console.log(app.title, JSON.stringify(out, null, 1)); await browser.close()
})().catch(e => { console.log(e.stack); process.exit(1) })
