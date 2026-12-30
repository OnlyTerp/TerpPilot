// One tab, seen at the network. `watch` lets everything through and remembers it. `hold` stops every request that is not a plain read
// before it leaves the browser: the page did its work, and the server never hears of it.
const READS = new Set(['GET', 'HEAD', 'OPTIONS'])
const TEXT = /json|html|text|javascript-form/i

class Wire {
  constructor(page) { this.page = page; this.trace = []; this.held = []; this.mode = 'watch'; this.open = new Map() }

  async on() {
    this.cdp = await this.page.context().newCDPSession(this.page)
    this.cdp.on('Fetch.requestPaused', e => this.paused(e).catch(() => {}))      // the tab may be gone by now
    await this.cdp.send('Fetch.enable', { patterns: [...["Document", "XHR", "Fetch", "Ping", "Other"].map(resourceType => ({ urlPattern: "*", resourceType, requestStage: "Request" })),
      ...['Document', 'XHR', 'Fetch'].map(resourceType => ({ urlPattern: '*', resourceType, requestStage: 'Response' }))] })
    return this
  }

  async paused(e) {
    const { requestId, request: q } = e
    if (e.responseStatusCode === undefined && !e.responseErrorReason) {
      const seen = { method: q.method, url: q.url, headers: q.headers, body: body(q), at: Date.now() }
      if (!READS.has(q.method)) {
        if (this.mode === 'hold' && !this.quiet?.includes(q.url)) {      // quiet: what the page sends by itself before anything is filled in
          this.held.push(seen); this.tell?.(seen)
          return this.cdp.send('Fetch.failRequest', { requestId, errorReason: 'Aborted' })
        }
      }
      if (/Document|XHR|Fetch/.test(e.resourceType)) { this.trace.push(seen); this.open.set(e.networkId ?? requestId, seen) }
      return this.cdp.send('Fetch.continueRequest', { requestId })
    }
    const seen = this.open.get(e.networkId ?? requestId)
    if (seen) {
      seen.status = e.responseStatusCode
      const type = (e.responseHeaders ?? []).find(h => /^content-type$/i.test(h.name))?.value ?? ''
      if (TEXT.test(type) && !(seen.status >= 300 && seen.status < 400)) {
        const r = await this.cdp.send('Fetch.getResponseBody', { requestId }).catch(() => null)
        if (r) seen.answer = r.base64Encoded ? Buffer.from(r.body, 'base64').toString() : r.body
      }
      if (!READS.has(seen.method) && !this.quiet?.includes(seen.url)) this.tell?.(seen)
    }
    return this.cdp.send('Fetch.continueRequest', { requestId })
  }

  begin(mode) { this.mode = mode; this.trace = []; this.held = [] }

  // The next request that would change something, whether it was let through or held.
  next(ms = 8000) {
    return new Promise((ok, no) => {
      const t = setTimeout(() => no(new Error('nothing was sent')), ms)
      this.tell = x => { clearTimeout(t); this.tell = null; ok(x) }
    })
  }
}

const body = q => q.postDataEntries?.length ? Buffer.concat(q.postDataEntries.map(x => Buffer.from(x.bytes ?? '', 'base64'))).toString() : q.postData ?? ''
module.exports = { Wire, READS }
