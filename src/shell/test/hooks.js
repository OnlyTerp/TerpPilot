/* Only loaded with --test: lets the stub server look and act where no real mouse or screen exists. */
const fs = require('fs'), { screen } = require('electron')
/* Other monitors than this PC has: [{x, y, width, height, taskbar: {left, top, right, bottom}, scale, px: the same in real pixels}], the first one is the main one. */
const pretend = some => {
  const all = some.map((s, i) => { const b = { x: s.x, y: s.y, width: s.width, height: s.height }, t = { left: 0, top: 0, right: 0, bottom: 0, ...s.taskbar }
    return { id: s.id ?? i + 1, bounds: b, scaleFactor: s.scale || 1, px: s.px, workArea: { x: b.x + t.left, y: b.y + t.top, width: b.width - t.left - t.right, height: b.height - t.top - t.bottom } } })
  const off = (d, p) => Math.hypot(Math.max(d.bounds.x - p.x, 0, p.x - d.bounds.x - d.bounds.width + 1), Math.max(d.bounds.y - p.y, 0, p.y - d.bounds.y - d.bounds.height + 1))
  const shared = (d, r) => Math.max(0, Math.min(d.bounds.x + d.bounds.width, r.x + r.width) - Math.max(d.bounds.x, r.x)) * Math.max(0, Math.min(d.bounds.y + d.bounds.height, r.y + r.height) - Math.max(d.bounds.y, r.y))
  Object.assign(screen, { getAllDisplays: () => all, getPrimaryDisplay: () => all[0], dipToScreenRect: (_, r) => all.find(d => d.px && d.bounds === r)?.px || r, screenToDipRect: (_, r) => r,
    getDisplayNearestPoint: p => [...all].sort((a, b) => off(a, p) - off(b, p))[0], getDisplayMatching: r => [...all].sort((a, b) => shared(b, r) - shared(a, r))[0] })
}
module.exports = ({ ORDER, DO, say, setCursor, stop, win, state, changed }) => {
  ORDER['test'] = async m => {
    let out = null
    try {
      if (m.cursor) { setCursor(() => m.cursor); ORDER.look({ resting: false }) }  // a synthetic move has no Windows input timestamp
      if (m.fault) { let n = m.fault; setCursor(() => { if (n-- > 0) throw new Error('made for a test'); return m.then }) }
      if (m.stop) stop()
      if (m.screens) pretend(m.screens)
      if (m.changed) changed()
      if (m.move) { setCursor(() => state().at); DO.drag(win('capsule')); setCursor(() => m.move); await new Promise(r => setTimeout(r, 60)); DO.drop(win('capsule')); setCursor(() => ({ x: -9999, y: -9999 })) }        // dragged there and let go
      if (m.media) { const d = win(m.window).webContents.debugger; if (!d.isAttached()) d.attach('1.3'); await d.sendCommand('Emulation.setEmulatedMedia', { features: m.media }) }
      if (m.crash) win(m.crash).webContents.forcefullyCrashRenderer()
      if (m.js) out = await win(m.window).webContents.executeJavaScript(m.js, true)
      if (m.keys) for (const k of m.keys) win(m.window).webContents.sendInputEvent(k)        // real key presses, as far as the page can tell
      if (m.picture) { const i = await win(m.window).webContents.capturePage(); fs.writeFileSync(m.picture, i.toPNG()); out = i.getSize() }
      if (m.state) out = state()
    } catch (e) { out = { error: String(e) } }
    say({ t: 'test', id: m.id, out })
  }
}
