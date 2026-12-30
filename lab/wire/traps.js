// Four small apps built to break the learner. Port 8009. What arrived is at /<kind>/rows, and /<kind>/writes counts every write that reached the server.
const http = require('http'), crypto = require('crypto'), { names } = require('./data.js')
const got = { rare: [], rule: [], signed: [], lookalike: [] }
const page = kind => `<!doctype html><meta charset=utf-8><title>${kind}</title><select id=customer></select><input id=amount><input id=due type=date><input id=paid type=checkbox><textarea id=note></textarea><button id=save>Save</button><script>
const el = i => document.getElementById(i)
fetch('/${kind}/customers').then(r => r.json()).then(a => { for (const c of a.customers) el('customer').add(new Option(c.label, c.ref)) })
el('save').onclick = async () => {
  const cents = Math.round(parseFloat(el('amount').value) * 100)
  const b = { customerRef: +el('customer').value, amountCents: cents, dueOn: Date.parse(el('due').value), paid: el('paid').checked, note: el('note').value, requestId: crypto.randomUUID() }
  const headers = { 'content-type': 'application/json' }
  ${kind === 'rule' ? "if (cents > 250000) b.approval = 'manager'" : ''}
  ${kind === 'rare' ? "if (el('customer').selectedOptions[0].label === 'City Library' && !b.paid) b.region = 'EU'          // and the server says nothing when it is missing" : ''}
  ${kind === 'signed' ? `const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(atob('bGFi') + 'key'), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign'])
  headers['x-sign'] = [...new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(JSON.stringify(b))))].map(x => x.toString(16).padStart(2, '0')).join('')` : ''}
  await fetch('/${kind}/invoices', { method: 'POST', headers, body: JSON.stringify(b) })
}</script>`
http.createServer(async (q, a) => {
  const [, kind, what] = q.url.split('/'); let s = ''; for await (const x of q) s += x
  const say = (x, code = 200, type = 'application/json') => { a.writeHead(code, { 'content-type': type }); a.end(type === 'text/html' ? x : JSON.stringify(x)) }
  if (!got[kind]) return say({}, 404)
  const list = names.map((label, i) => ({ ref: 700 + i * 3, label })); if (kind === 'lookalike') list.push({ ref: 9999, label: 'Harbor Tea' })
  if (what === 'customers') return say({ customers: list })
  if (what === 'rows') { if (q.method === 'DELETE') got[kind].length = 0; return say(got[kind]) }
  if (what === 'invoices') {
    const b = JSON.parse(s)
    if (kind === 'signed' && q.headers['x-sign'] !== crypto.createHmac('sha256', 'labkey').update(s).digest('hex')) return say({ error: 'signature' }, 403)
    if (kind === 'rule' && (b.amountCents > 250000) !== (b.approval === 'manager')) return say({ error: 'approval' }, 422)
    if (got[kind].some(x => x.requestId === b.requestId)) return say({ error: 'seen before' }, 409)
    got[kind].push({ ...b, customer: list.find(c => c.ref === b.customerRef)?.label }); return say({ ok: true, id: got[kind].length }, 201)
  }
  return say(page(kind), 200, 'text/html')
}).listen(8009, '127.0.0.1')
