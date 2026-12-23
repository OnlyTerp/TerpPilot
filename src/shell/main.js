/* TerpPilot's windows. Python (app.py) is the program; this only shows its pages as if they were part of Windows.
     electron.exe <this folder> --port=47615 --key-stdin [--data=<folder>] [--show-in-captures=1|0] [--test]
   capsule    a clear stage that never changes size; the page grows and shrinks inside it, so nothing can flicker, jump or be cut off
   overlays   one per monitor, hidden until something is drawn, never in the way of a click
   panel      a normal window
   All places are in DIP (Electron's units); what the server sends and gets is in physical pixels. */
const { app, BrowserWindow, Menu, Tray, globalShortcut, ipcMain, nativeImage, nativeTheme, screen, session, systemPreferences } = require('electron')
const fs = require('fs'), path = require('path')

const MAC = process.platform === 'darwin', WIN = process.platform === 'win32'
const flag = (name, or) => { const a = process.argv.find(a => a.startsWith(`--${name}=`)); return a ? a.slice(name.length + 3) : or }
const TEST = process.argv.includes('--test'), PORT = +flag('port', 0), ORIGIN = `http://127.0.0.1:${PORT}`
const DATA = path.resolve(flag('data', path.join(__dirname, '..', '..', 'data'))), FILE = DATA.endsWith('.json') ? DATA : path.join(DATA, 'shell.json')
const STAGE = { w: 760, h: 760 }, PAD = 64, ABOVE = 22, EDGE = 8        // PAD: room for the shadow, same number as --shell-pad in preload.js
const BLANK = '#00000000', DARK = '#0c0e0a', ICON = path.join(__dirname, MAC ? 'icon.png' : 'icon.ico')

let key = '', socket = null, tray = null, capsule = null, panel = null, leaving = false, captured = flag('show-in-captures', '1') !== '0', keyLabel = ''
let overlays = [], muted = false
const born = process.getCreationTime(), marks = {}
const mark = name => { marks[name] ??= Math.round(Date.now() - born) }
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, Math.max(lo, v)))
const handle = w => w && !w.isDestroyed() ? Number(w.getNativeWindowHandle().readBigUInt64LE()) : null
const say = m => { if (socket && socket.readyState === 1) socket.send(JSON.stringify(m)) }

if (!PORT) app.exit(2)
app.setName('TerpPilot')
if (WIN) app.setAppUserModelId('OnlyTerp.TerpPilot')
if (MAC && app.dock) app.dock.hide()
app.setPath('userData', path.join(path.dirname(FILE), `shell-${PORT}`))         // its own profile, so one instance per port
app.commandLine.appendSwitch('disable-features', 'CalculateNativeWinOcclusion,HardwareMediaKeyHandling,MediaSessionService')   // always draw; leave the media keys to his music
app.commandLine.appendSwitch('disable-backgrounding-occluded-windows')
app.commandLine.appendSwitch('disable-component-update')
if (TEST) app.commandLine.appendSwitch('use-fake-device-for-media-stream')      // a test can never open his microphone
nativeTheme.themeSource = 'dark'
Menu.setApplicationMenu(null)

/* ---- what is remembered: one place per set of monitors ---- */
let saved = {}
try { saved = JSON.parse(fs.readFileSync(FILE, 'utf8')) } catch {}
const setup = () => screen.getAllDisplays().map(d => { const b = physical(d); return `${b.x},${b.y},${b.width}x${b.height}@${d.scaleFactor}` }).sort().join(' ')
function remember(what, place) {
  (saved[setup()] ??= {})[what] = place
  try { fs.mkdirSync(path.dirname(FILE), { recursive: true }); fs.writeFileSync(FILE + '.new', JSON.stringify(saved, null, 1)); fs.renameSync(FILE + '.new', FILE) } catch (e) { say({ t: 'shell trouble', why: String(e.message) }) }
}

/* ---- windows ---- */
const physical = d => WIN && screen.dipToScreenRect
  ? screen.dipToScreenRect(null, d.bounds)
  : { x: Math.round(d.bounds.x * d.scaleFactor), y: Math.round(d.bounds.y * d.scaleFactor), width: Math.round(d.bounds.width * d.scaleFactor), height: Math.round(d.bounds.height * d.scaleFactor) }
const toDip = q => {
  if (!q) return null
  if (WIN && screen.screenToDipRect) return screen.screenToDipRect(null, { x: Math.round(q.x), y: Math.round(q.y), width: Math.max(1, Math.round(q.w)), height: Math.max(1, Math.round(q.h)) })
  const d = screen.getPrimaryDisplay(), s = d.scaleFactor || 1
  return { x: Math.round(q.x / s), y: Math.round(q.y / s), width: Math.max(1, Math.round(q.w / s)), height: Math.max(1, Math.round(q.h / s)) }
}
function screens() {        // the main one first, then left to right: the number in ?screen=
  const main = screen.getPrimaryDisplay().id
  return screen.getAllDisplays().sort((a, b) => (b.id === main) - (a.id === main) || a.bounds.x - b.bounds.x || a.bounds.y - b.bounds.y)
}
function make(name, options, url, prefs) {
  const w = new BrowserWindow({
    show: false, title: 'TerpPilot', icon: ICON, ...options,
    webPreferences: { preload: path.join(__dirname, 'preload.js'), sandbox: true, contextIsolation: true, nodeIntegration: false, webviewTag: false,
      spellcheck: false, devTools: TEST, autoplayPolicy: 'no-user-gesture-required', ...prefs }
  })
  w.name = name; w.address = url
  w.on('page-title-updated', e => e.preventDefault())
  w.setContentProtection(!captured)
  const page = w.webContents
  page.setWindowOpenHandler(() => ({ action: 'deny' }))
  page.on('will-navigate', e => e.preventDefault()); page.on('will-redirect', e => e.preventDefault())
  page.on('render-process-gone', (_, d) => {
    if (leaving || w.isDestroyed()) return
    for (const o of overlays) if (o.w === w) { o.busy = false; w.hide() }
    const again = !(Date.now() - w.crashed < 60000); w.crashed = Date.now()
    say({ t: 'shell crash', window: name, why: d.reason, again })
    if (again) setTimeout(() => w.isDestroyed() || w.loadURL(w.address), 50)
  })
  page.on('did-fail-load', (_, code, why, u, top) => { if (top && code !== -3) say({ t: 'shell trouble', window: name, why }) })
  w.loadURL(url)
  return w
}
const CLEAR = { frame: false, transparent: true, backgroundColor: BLANK, hasShadow: false, ...(WIN ? { thickFrame: false, type: 'toolbar' } : { type: 'panel' }), roundedCorners: false, skipTaskbar: true,
  focusable: false, resizable: false, minimizable: false, maximizable: false, fullscreenable: false, alwaysOnTop: true, enableLargerThanScreen: true }
const url = (where, more = '') => `${ORIGIN}${where}?k=${encodeURIComponent(key)}${more}`

/* ---- the capsule ---- */
let home = null, at = null, box = { w: 210, h: 54 }, rects = null, block = null, force = null, held = false, solid = null, glide = null, drag = null
let cursor = () => screen.getCursorScreenPoint()

const around = (a, b = box) => ({ x: a.x - b.w / 2, y: a.y - b.h, w: b.w, h: b.h })     // the visible box for a bottom centre
const nearest = a => screen.getDisplayNearestPoint({ x: Math.round(a.x), y: Math.round(a.y - 2) })
function inside(a, d = nearest(a)) {
  const b = d.bounds
  return { x: clamp(a.x, b.x + EDGE + box.w / 2, b.x + b.width - EDGE - box.w / 2), y: clamp(a.y, b.y + EDGE + box.h, b.y + b.height - EDGE) }
}
function start() {
  const a = screen.getPrimaryDisplay().workArea
  return { x: a.x + a.width / 2, y: a.y + a.height - ABOVE }
}
function put(a) {
  at = a
  const b = { x: Math.round(a.x - STAGE.w / 2), y: Math.round(a.y + PAD - STAGE.h), width: STAGE.w, height: STAGE.h }, d = nearest(a)
  if (screen.getDisplayMatching(b).id !== d.id) {           // most of the stage would hang over a screen above, and take on its scale
    const over = Math.max(0, d.bounds.y - PAD - b.y); b.y += over; b.height -= over
  }
  const now = capsule.getBounds()
  if (now.x !== b.x || now.y !== b.y || now.width !== b.width || now.height !== b.height) capsule.setBounds(b)
}
const hits = (r, q) => r.x < q.x + q.w && q.x < r.x + r.w && r.y < q.y + q.h && q.y < r.y + r.h
function spot() {           // where it belongs now: home, or the nearest place that leaves the box it must avoid free
  const a = inside(home)
  if (!block || !hits(around(a), block)) return a
  const G = 12, q = block, places = [{ x: q.x - G - box.w / 2, y: a.y }, { x: q.x + q.w + G + box.w / 2, y: a.y }, { x: a.x, y: q.y - G }, { x: a.x, y: q.y + q.h + G + box.h }]
  for (const d of screen.getAllDisplays()) {
    const w = d.workArea
    for (const x of [w.x + ABOVE + box.w / 2, w.x + w.width / 2, w.x + w.width - ABOVE - box.w / 2]) for (const y of [w.y + ABOVE + box.h, w.y + w.height - ABOVE]) places.push({ x, y })
  }
  const free = places.map(p => inside(p)).filter(p => !hits(around(p), q))
  return free.sort((p, r) => Math.hypot(p.x - a.x, p.y - a.y) - Math.hypot(r.x - a.x, r.y - a.y))[0] || a
}
function settle(smooth) {
  if (!capsule || drag) return
  const to = spot(), from = at
  clearInterval(glide); glide = null
  if (!smooth || !from || nearest(from).id !== nearest(to).id || systemPreferences.getAnimationSettings().prefersReducedMotion) return put(to)
  if (Math.hypot(to.x - from.x, to.y - from.y) < 1) return put(to)
  const t0 = performance.now()
  glide = setInterval(() => {
    const t = Math.min(1, (performance.now() - t0) / 220), k = 1 - (1 - t) ** 4
    put({ x: from.x + (to.x - from.x) * k, y: from.y + (to.y - from.y) * k })
    if (t === 1) { clearInterval(glide); glide = null }
  }, 8)
}
function avoid(q) {
  const b = toDip(q)
  block = b ? { x: b.x, y: b.y, w: b.width, h: b.height } : null
  settle(true)
}
/* Clicks: Windows either gives the whole window the mouse or none of it. So the cursor is looked up, often when it is near and seldom when it is far:
   no mouse hook (that would sit in the path of every mouse move of every game), and a card that opens under a resting cursor works at once. */
let looking = null
function look() {
  clearTimeout(looking)
  if (!capsule || capsule.isDestroyed()) return
  const c = cursor(), b = capsule.getBounds(), x = c.x - b.x, y = c.y - b.y
  let far = 0, want = force
  if (want === null) {
    const parts = rects || [{ x: (b.width - box.w) / 2, y: b.height - PAD - box.h, w: box.w, h: box.h }]
    far = Math.min(...parts.map(r => Math.hypot(Math.max(r.x - x, 0, x - r.x - r.w), Math.max(r.y - y, 0, y - r.y - r.h))))
    want = far === 0 || held || !!drag
  }
  if (want !== solid) {
    solid = want; capsule.setIgnoreMouseEvents(!want)
    capsule.webContents.sendInputEvent({ type: want ? 'mouseMove' : 'mouseLeave', x: Math.round(x), y: Math.round(y) })       // hover starts and ends with it, even when the mouse rests
  }
  looking = setTimeout(look, clamp(far / 8, 12, 120))
}
function endDrag() {
  if (!drag) return
  clearInterval(drag); drag = null; block = null
  home = inside(at); put(home); remember('capsule', { x: Math.round(home.x), y: Math.round(home.y) })
}
function openCapsule() {
  const p = saved[setup()]?.capsule
  home = p && Number.isFinite(p.x) && Number.isFinite(p.y) ? p : start()
  const a = inside(home)
  capsule = make('capsule', { ...CLEAR, x: Math.round(a.x - STAGE.w / 2), y: Math.round(a.y + PAD - STAGE.h), width: STAGE.w, height: STAGE.h }, url('/'), { backgroundThrottling: false })
  capsule.setAlwaysOnTop(true, 'screen-saver'); capsule.setIgnoreMouseEvents(true); solid = false
  if (MAC) capsule.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })
  capsule.once('ready-to-show', () => { settle(false); capsule.showInactive(); capsule.moveTop(); mark('capsule'); look(); mend() })
  capsule.on('blur', () => setImmediate(typing, false))
  if (WIN) capsule.on('session-end', () => leave('windows'))
  capsule.on('close', e => leaving || e.preventDefault())         // Alt+F4 in its text box
  capsule.on('closed', () => { capsule = null; leave('closed') })
}
let writes = false
function typing(on) {
  if (!capsule || on === writes) return writes
  writes = on
  if (WIN) capsule.setAlwaysOnTop(false)       // setFocusable hands the keyboard to the next window down; for this moment that is the one he is in, not the taskbar
  capsule.setFocusable(on)
  if (WIN) capsule.setSkipTaskbar(true)
  capsule.setAlwaysOnTop(true, 'screen-saver')
  if (on) { if (MAC) app.focus({ steal: true }); capsule.focus() }
  return on && capsule.isFocused()
}

/* ---- the drawing windows ---- */
function mend() {           // one per monitor, exactly as big as it. Runs at the start and whenever the monitors change
  const now = screens()
  for (const o of overlays.filter(o => !now.some(d => d.id === o.id))) { o.w.destroy(); overlays = overlays.filter(x => x !== o) }
  now.forEach((d, n) => {
    let o = overlays.find(o => o.id === d.id)
    const address = url('/overlay', `&screen=${n}&scale=${d.scaleFactor}`)
    if (!o) {
      o = { id: d.id, w: make('overlay', { ...CLEAR, movable: false, ...d.bounds }, address, { backgroundThrottling: false }) }
      o.w.setIgnoreMouseEvents(true); o.w.setAlwaysOnTop(true, 'screen-saver')
      if (MAC) o.w.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true })
      overlays.push(o)
    } else if (o.w.address !== address) { o.w.address = address; o.w.loadURL(address) }
    o.screen = n; o.w.name = `overlay ${n}`; o.box = physical(d); o.scale = d.scaleFactor
    for (let i = 0; i < 3; i++) {           // moving to a screen with another scale makes Windows resize it once more
      const b = o.w.getBounds(), q = d.bounds
      if (b.x === q.x && b.y === q.y && b.width === q.width && b.height === q.height) break
      o.w.setBounds(q)
    }
  })
  overlays.sort((a, b) => a.screen - b.screen)
  if (capsule) capsule.moveTop()
  mark('overlays'); up()
}
function overlay(n, on) {
  for (const o of overlays) if (n === undefined || n === null || o.screen === +n) {
    if (on === o.w.isVisible()) continue
    if (on) { o.w.showInactive(); o.w.setContentProtection(!captured); capsule && capsule.moveTop() } else o.w.hide()
  }
}
function up() {
  say({ t: 'shell up', pid: process.pid, ms: marks, windows: {
    capsule: handle(capsule), panel: handle(panel),
    overlays: overlays.map(o => ({ screen: o.screen, hwnd: handle(o.w), x: o.box.x, y: o.box.y, w: o.box.width, h: o.box.height, scale: o.scale })) } })
}

/* ---- the panel ---- */
function openPanel(page = '') {
  if (panel) { if (page) panel.webContents.send('shell', { do: 'page', page }); panel.show(); return }
  const a = nearest(at || start()).workArea, size = { width: Math.min(1040, a.width), height: Math.min(720, a.height) }
  let b = { x: Math.round(a.x + (a.width - size.width) / 2), y: Math.round(a.y + (a.height - size.height) / 2), ...size }
  const p = saved[setup()]?.panel
  if (p) { const w = screen.getDisplayMatching(p).workArea; if (hits({ x: p.x + 60, y: p.y, w: p.width - 120, h: 40 }, { x: w.x, y: w.y, w: w.width, h: w.height })) b = p }
  panel = make('panel', { ...b, minWidth: 720, minHeight: 480, titleBarStyle: MAC ? 'hiddenInset' : 'hidden', ...(WIN ? { titleBarOverlay: { color: BLANK, symbolColor: '#a0a69a', height: 44 } } : {}), backgroundColor: DARK },
    url('/panel') + (page ? '#' + encodeURIComponent(page) : ''))
  panel.once('ready-to-show', () => { panel.show(); up() })
  let wait
  const keep = () => { clearTimeout(wait); wait = setTimeout(() => panel && !panel.isMaximized() && !panel.isMinimized() && remember('panel', panel.getBounds()), 400) }
  panel.on('moved', keep); panel.on('resized', keep)
  panel.on('close', e => { if (!leaving) { e.preventDefault(); panel.hide() } })          // kept, so it opens at once the next time
  panel.on('closed', () => { panel = null })
}

/* ---- tray ---- */
function menu() {
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: 'Open', click: () => openPanel() },
    { label: 'Mute', type: 'checkbox', checked: muted, click: () => { capsule && capsule.webContents.send('shell', { do: 'mute' }); say({ t: 'shell tray', do: 'mute' }) } },
    { type: 'separator' },
    { label: 'Quit', click: () => leave('tray') }]))
}
function openTray() {
  let img = nativeImage.createFromPath(ICON)
  if (MAC && !img.isEmpty()) img = img.resize({ width: 18, height: 18 })
  tray = new Tray(img); tray.setToolTip('TerpPilot')
  if (!MAC) tray.on('click', () => openPanel())
  menu()
}

/* ---- what the pages and the server ask for ---- */
const DO = {
  size: (w, m) => { if (w === capsule && !rects) { box = { w: clamp(m.w, 40, STAGE.w), h: clamp(m.h, 20, STAGE.h - PAD) }; settle(false) } },
  rects: (w, m) => {
    if (w !== capsule) return
    rects = m                           // the first one is the capsule, the others hang around it: together they have to fit on the screen
    const w_ = Math.max(...m.map(r => r.w)), h = m[0].y + m[0].h - Math.min(...m.map(r => r.y))
    if (Math.abs(w_ - box.w) > .5 || Math.abs(h - box.h) > .5) { box = { w: w_, h }; if (!glide) settle(!!block) }
    look()
  },
  solid: (w, m) => { if (w === capsule) { force = m; look() } },
  held: (w, m) => { if (w === capsule) { held = m; look() } },
  drag: w => {
    if (w !== capsule || drag) return
    clearInterval(glide); glide = null
    const c = cursor(), off = { x: at.x - c.x, y: at.y - c.y }
    drag = setInterval(() => { const c = cursor(), p = { x: c.x + off.x, y: c.y + off.y }; put(inside(p, screen.getDisplayNearestPoint(c))) }, 8)
  },
  drop: w => { if (w === capsule) endDrag() },
  avoid: (w, m) => avoid(m),
  show: w => { const o = overlays.find(o => o.w === w); if (o) { o.busy = true; overlay(o.screen, true) } },
  hide: w => { const o = overlays.find(o => o.w === w); if (o) { o.busy = false; overlay(o.screen, false) } else if (w === panel) panel.hide() },
  panel: (w, m) => openPanel(m),
  muted: (w, m) => { muted = m; tray && menu() },
  quit: () => leave('page')
}
const known = e => { const w = BrowserWindow.fromWebContents(e.sender); return e.senderFrame && e.senderFrame.origin === ORIGIN && w }
ipcMain.on('shell', (e, kind, data) => { const w = known(e); if (w && Object.hasOwn(DO, kind)) DO[kind](w, data) })
ipcMain.handle('typing', (e, on) => known(e) === capsule && typing(on))
const ORDER = {
  'show-overlay': m => overlay(m.screen, true), 'hide-overlay': m => { for (const o of overlays) if (!o.busy && (m.screen ?? o.screen) === o.screen) overlay(o.screen, false) },     // not when its page has just drawn something new
 
  'open-panel': m => openPanel(m.page), 'close-panel': () => panel && panel.hide(),
  'capture': m => { captured = m.on !== false; for (const w of BrowserWindow.getAllWindows()) w.setContentProtection(!captured) },      // on: he can record it
  'avoid': m => avoid(m), 'avoid-end': () => avoid(null), 'quit': () => leave('asked')
}
function connect(until = Date.now() + 10000) {
  const s = new WebSocket(`ws://127.0.0.1:${PORT}/live?k=${encodeURIComponent(key)}&role=shell`, { headers: { Origin: ORIGIN } })
  let open = false
  s.onopen = () => { open = true; socket = s; mark('socket'); if (overlays.length) up(); if (keyLabel) say({ t: 'key', name: keyLabel }) }
  s.onmessage = e => { let m; try { m = JSON.parse(e.data) } catch { return } if (m.t === 'shell' && Object.hasOwn(ORDER, m.do)) ORDER[m.do](m) }
  s.onclose = () => {                 // the program went away: a second to come back, then this goes too
    if (socket === s) socket = null
    if (leaving) return
    if (open) until = Date.now() + 1000
    if (Date.now() > until) return leave('no server')
    setTimeout(() => connect(until), 150)
  }
  s.onerror = () => {}
}
function leave(why) {
  if (leaving) return
  leaving = true; say({ t: 'shell gone', why }); app.releaseSingleInstanceLock()          // Windows may take seconds to clear the process away; a new start need not wait
  const all = BrowserWindow.getAllWindows()
  for (const w of all) w.hide()
  if (tray) tray.destroy()
  session.defaultSession.flushStorageData()
  setTimeout(() => { for (const w of all) if (!w.isDestroyed()) w.destroy() }, 60)        // ends the pages, and with them the microphone
  setTimeout(() => process.kill(process.pid, 'SIGKILL'), 250)             // app.quit() can take 4 s to leave after its last event; nothing is left to save
}

/* ---- start ---- */
process.on('uncaughtException', e => { try { fs.writeSync(2, `${e.stack || e}\n`) } catch {} say({ t: 'shell trouble', why: String(e.message || e) }) })      // never Electron's error box on his screen
const keyFile = flag('key-file', '')
const secret = keyFile
  ? new Promise((ok, no) => {
      try {
        const k = fs.readFileSync(keyFile, 'utf8').split('\n')[0].trim()
        try { fs.unlinkSync(keyFile) } catch {}
        k ? ok(k) : no(new Error('empty key file'))
      } catch (e) { no(e) }
    })
  : new Promise((ok, no) => {        // one line on stdin; a key on the command line could be read by any program
      const some = Buffer.alloc(4096); let text = ''
      const more = () => fs.read(0, some, 0, some.length, null, (e, n) => {
        if (!e) text += some.toString('utf8', 0, n)
        if (text.includes('\n') || ((e || !n) && text.trim())) return ok(text.split('\n')[0].trim())
        if (e || !n) return no(e || new Error('no key on stdin'))
        more()
      })
      more()
    })
if (!app.requestSingleInstanceLock()) app.exit(0)
app.on('second-instance', () => { if (capsule) { capsule.showInactive(); capsule.moveTop() } })
app.on('window-all-closed', () => leave('closed'))
app.on('web-contents-created', (_, page) => page.on('will-attach-webview', e => e.preventDefault()))
Promise.all([secret, app.whenReady()]).then(([k]) => {
  key = k; mark('ready')
  const s = session.defaultSession, mic = (o, d) => { try { return new URL(o).origin === ORIGIN && d } catch { return false } }
  s.setPermissionRequestHandler((_, what, done, d) => {
    const ok = what === 'media' && mic(d.securityOrigin || d.requestingUrl, d.mediaTypes?.length && d.mediaTypes.every(t => t === 'audio'))
    if (!ok) return done(false)
    if (MAC && !TEST) {
      systemPreferences.askForMediaAccess('microphone').then(granted => done(!!granted), () => done(false))
      return
    }
    done(true)
  })
  s.setPermissionCheckHandler((_, what, origin, d) => what === 'media' && mic(origin, d.mediaType === 'audio'))
  s.setDevicePermissionHandler(() => false)
  s.webRequest.onBeforeRequest((d, done) => done({ cancel: !(d.url.startsWith(ORIGIN + '/') || d.url.startsWith(`ws://127.0.0.1:${PORT}/`) || /^(data|blob|devtools):/.test(d.url)) }))
  s.on('will-download', e => e.preventDefault())
  connect(); openCapsule()
  if (MAC && !TEST) {
    const wanted = flag('hotkey', 'CommandOrControl+Shift+Space')
    const choices = [...new Set([wanted, 'CommandOrControl+Shift+Space', 'Control+Alt+L', 'Control+Alt+J'].filter(Boolean))]
    const accel = choices.find(k => { try { return globalShortcut.register(k, () => say({ t: 'toggle' })) } catch { return false } })
    if (accel) {
      const nice = { CommandOrControl: 'Cmd', Command: 'Cmd', CmdOrCtrl: 'Cmd', Alt: 'Option', Control: 'Ctrl' }
      keyLabel = accel.split('+').map(p => nice[p] || p).join(' + ')
      say({ t: 'key', name: keyLabel })
    }
  }
  let wait
  const changed = () => { clearTimeout(wait); wait = setTimeout(() => { if (leaving || !capsule) return; home = saved[setup()]?.capsule || start(); block = null; settle(false); mend() }, 300) }
  for (const e of ['display-added', 'display-removed', 'display-metrics-changed']) screen.on(e, changed)
  if (TEST) require('./test/hooks.js')({ ORDER, DO, say, setCursor: f => { cursor = f }, win: n => n === 'capsule' ? capsule : n === 'panel' ? panel : overlays[+n.slice(8)]?.w, state: () => ({ solid, at, home, block, box, marks, menu: !!tray }), changed })
  setTimeout(openTray, 400)
}).catch(e => { console.error(String(e)); app.exit(3) })
