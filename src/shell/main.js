/* TerpPilot's windows. Python (app.py) is the program; this only shows its pages as if they were part of Windows.
     electron.exe <this folder> --port=47615 --key-stdin [--data=<folder>] [--show-in-captures=1|0] [--test]
     The line on stdin is the key, and behind it, if that was not known yet at the start, 1 or 0 for --show-in-captures. Nothing is shown before it comes.
   capsule    a clear stage that never changes size; the page grows and shrinks inside it, so nothing can flicker, jump or be cut off
   overlays   one per monitor, hidden until something is drawn, never in the way of a click
   panel      a normal window
   lesson     the practice window. The bar stands in it for as long as it is open
   board      his agents, beside the bar: as big as what is in it, so nothing has to look where the mouse is. Never takes the keyboard by itself
   All places are in DIP (Electron's units); what the server sends and gets is in physical pixels. */
const { app, BrowserWindow, Menu, Tray, ipcMain, nativeImage, nativeTheme, screen, session, shell, systemPreferences } = require('electron')
const fs = require('fs'), path = require('path')

const flag = (name, or) => { const a = process.argv.find(a => a.startsWith(`--${name}=`)); return a ? a.slice(name.length + 3) : or }
const TEST = process.argv.includes('--test'), PORT = +flag('port', 0), ORIGIN = `http://127.0.0.1:${PORT}`
const DATA = path.resolve(flag('data', path.join(__dirname, '..', '..', 'data'))), FILE = DATA.endsWith('.json') ? DATA : path.join(DATA, 'shell.json')
const STAGE = { w: 760, h: 760 }, ROOM = 760, PAD = 64, ABOVE = 22, EDGE = 8        // PAD: room for the shadow, same number as --shell-pad in preload.js. ROOM: the stage for a bar of the usual size
const BLANK = '#00000000', DARK = '#0c0e0a', ICON = path.join(__dirname, 'icon.ico')

let key = '', socket = null, tray = null, capsule = null, panel = null, leaving = false, captured = flag('show-in-captures', '1') !== '0'
let overlays = [], muted = false, lesson = null, seat = false        // seat: does the bar stand in the practice window
const born = process.getCreationTime(), marks = {}
const mark = name => { marks[name] ??= Math.round(Date.now() - born) }
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, Math.max(lo, v)))
const handle = w => w && !w.isDestroyed() ? Number(w.getNativeWindowHandle().readBigUInt64LE()) : null
const say = m => { if (socket && socket.readyState === 1) socket.send(JSON.stringify(m)) }

if (!PORT) app.exit(2)
app.setName('TerpPilot'); app.setAppUserModelId('OnlyTerp.TerpPilot')
app.setPath('userData', path.join(path.dirname(FILE), `shell-${PORT}`))         // its own profile, so one instance per port
app.commandLine.appendSwitch('disable-features', 'CalculateNativeWinOcclusion,HardwareMediaKeyHandling,MediaSessionService')   // always draw; leave the media keys to his music
app.commandLine.appendSwitch('disable-backgrounding-occluded-windows')
app.commandLine.appendSwitch('disable-component-update')
if (TEST) app.commandLine.appendSwitch('use-fake-device-for-media-stream')      // a test can never open his microphone
nativeTheme.themeSource = 'dark'
Menu.setApplicationMenu(null)

/* ---- what is remembered: one place per set of monitors ---- */
let saved = {}, unread = true
function recall() {         // another program may have the file open, a virus scanner at the start: then it is looked at again, and not taken for empty. What came since counts more
  let old = {}
  try { old = JSON.parse(fs.readFileSync(FILE, 'utf8')) || {}; unread = false } catch (e) { unread = !!e.code && e.code !== 'ENOENT' }
  for (const k in saved) old[k] = { ...old[k], ...saved[k] }
  saved = old
}
recall()
const setup = () => screen.getAllDisplays().map(d => { const b = physical(d); return `${b.x},${b.y},${b.width}x${b.height}@${d.scaleFactor}` }).sort().join(' ')
function remember(what, place) {
  (saved[setup()] ??= {})[what] = place
  if (unread) recall()
  if (unread) return          // written now, it would take the place of all the others
  try { fs.mkdirSync(path.dirname(FILE), { recursive: true }); fs.writeFileSync(FILE + '.new', JSON.stringify(saved, null, 1)); fs.renameSync(FILE + '.new', FILE) } catch (e) { say({ t: 'shell trouble', why: String(e.message) }) }
}

/* ---- windows ---- */
const physical = d => screen.dipToScreenRect(null, d.bounds)
function screens() {        // the main one first, then left to right: the number in ?screen=
  // in real pixels, as host.py does: in Electron's own units two screens of different scale can stand the other way round. A pixel or two is rounding.
  const main = screen.getPrimaryDisplay().id, at = new Map(screen.getAllDisplays().map(d => [d.id, physical(d)])), by = (a, b) => Math.abs(a - b) > 2 ? a - b : 0
  return screen.getAllDisplays().sort((a, b) => (b.id === main) - (a.id === main) || by(at.get(a.id).x, at.get(b.id).x) || by(at.get(a.id).y, at.get(b.id).y))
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
  if (TEST) page.setAudioMuted(true)            // and never be heard
  page.setWindowOpenHandler(() => ({ action: 'deny' }))
  page.on('will-navigate', e => e.preventDefault()); page.on('will-redirect', e => e.preventDefault())
  page.on('render-process-gone', (_, d) => {
    if (leaving || w.isDestroyed()) return
    for (const o of overlays) if (o.w === w) { o.busy = false; w.hide() }
    if (w === capsule) { held = false; endDrag(); force = null; rects = []; look() }       // nothing is there to click or to drag until the new page says so
    const again = !(Date.now() - w.crashed < 60000); w.crashed = Date.now()
    say({ t: 'shell crash', window: name, why: d.reason, again })
    setTimeout(() => w.isDestroyed() || w.loadURL(w.address), again ? 50 : 30000)          // twice in a minute: not at once, but never for good
  })
  page.on('did-fail-load', (_, code, why, u, top) => { if (top && code !== -3) say({ t: 'shell trouble', window: name, why }) })
  w.loadURL(url)
  return w
}
const CLEAR = { frame: false, transparent: true, backgroundColor: BLANK, hasShadow: false, thickFrame: false, roundedCorners: false, type: 'toolbar', skipTaskbar: true,
  focusable: false, resizable: false, minimizable: false, maximizable: false, fullscreenable: false, alwaysOnTop: true, enableLargerThanScreen: true }
const url = (where, more = '') => `${ORIGIN}${where}?k=${encodeURIComponent(key)}${more}`

/* ---- the capsule ---- */
let home = null, at = null, box = { w: 210, h: 54 }, rects = null, block = null, force = null, held = false, solid = null, glide = null, drag = null
let cursor = () => screen.getCursorScreenPoint()

const around = (a, b = box) => ({ x: a.x - b.w / 2, y: a.y - b.h, w: b.w, h: b.h })     // the visible box for a bottom centre
const nearest = a => screen.getDisplayNearestPoint({ x: Math.round(a.x), y: Math.round(a.y - 2) })
function inside(a, b = nearest(a).bounds) {
  return { x: clamp(a.x, b.x + EDGE + box.w / 2, b.x + b.width - EDGE - box.w / 2), y: clamp(a.y, b.y + EDGE + box.h, b.y + b.height - EDGE) }
}
/* Where it lives: the place he gave it with these monitors; with others the same corner of the same screen, or of the main one when that is gone; else the bottom middle. */
function place() {
  const p = saved[setup()]?.capsule, q = saved.last?.capsule, all = screen.getAllDisplays()
  if (p && Number.isFinite(p.x) && Number.isFinite(p.y)) return p
  const d = q && all.find(d => d.id === q.screen) || screen.getPrimaryDisplay(), a = d.workArea
  if (q && [q.x, q.up].every(Number.isFinite)) return { x: a.x + a.width * q.x, y: q.up < 0 ? a.y - q.up : a.y + a.height - q.up }
  return { x: a.x + a.width / 2, y: a.y + a.height - ABOVE }
}
/* the same place in words that hold on any screen: how far across, and how far up from the bottom (or, below zero, down from the top) */
function corner(p) {
  const d = nearest(p), a = d.workArea, up = a.y + a.height - p.y, down = p.y - a.y
  return { screen: d.id, x: (p.x - a.x) / a.width, up: down < up ? -Math.max(1, down) : Math.max(0, up) }
}
function put(a) {
  at = a
  const b = { x: Math.round(a.x - STAGE.w / 2) || 0, y: Math.round(a.y + PAD - STAGE.h) || 0, width: STAGE.w, height: STAGE.h }, d = nearest(a)
  if (screen.getDisplayMatching(b).id !== d.id) {           // most of the stage would hang over a screen above, and take on its scale
    const over = Math.max(0, d.bounds.y - PAD - b.y); b.y += over; b.height -= over
  }
  const now = capsule.getBounds()
  if (now.x !== b.x || now.y !== b.y || now.width !== b.width || now.height !== b.height) capsule.setBounds(b)
  if (publicBar) followBar()
  room()
}
const hits = (r, q) => r.x < q.x + q.w && q.x < r.x + r.w && r.y < q.y + q.h && q.y < r.y + r.h
function spot() {           // where it belongs now: home, or the nearest place that leaves the box it must avoid free
  if (seat && lesson && lesson.isVisible() && !lesson.isMinimized()) { const b = lesson.getContentBounds(), a = { x: b.x + b.width / 2, y: b.y + b.height - SEAT }; return inside(a, nearest(a).workArea) }
  const d = nearest(home), w = d.workArea, on = home.x >= w.x && home.x <= w.x + w.width && home.y >= w.y && home.y <= w.y + w.height
  const a = inside(home, on ? w : d.bounds)          // it grows beside the taskbar, not over it, unless he put it there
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
/* He wants the bar bigger: the page draws it so, and the stage it stands on grows with it. Its lower middle stays where it is. */
let grown = 1
function growStage(m) {
  const z = clamp(+m || 1, 1, 2)
  if (z === grown) return
  grown = z; STAGE.w = STAGE.h = Math.round(ROOM * z)
  if (capsule && at) { put(at); settle(false) }
}
function growPanel(m) {         // the same words need more room. Back at the usual size it is as it was, unless he has pulled it bigger himself
  const z = clamp(+m || 1, 1, 2)
  if (panel.isMaximized() || panel.isMinimized()) return
  const b = panel.getBounds()
  if (z === 1) { if (panel.before && same(b, panel.grown)) panel.setBounds(panel.before); panel.before = null; return }
  const a = screen.getDisplayMatching(b).workArea, w = Math.min(a.width, Math.max(b.width, Math.round(1040 * z))), h = Math.min(a.height, Math.max(b.height, Math.round(720 * z)))
  if (w <= b.width && h <= b.height) return
  panel.before ??= b
  panel.setBounds({ x: clamp(Math.round(b.x + (b.width - w) / 2), a.x, a.x + a.width - w), y: clamp(Math.round(b.y + (b.height - h) / 2), a.y, a.y + a.height - h), width: w, height: h }); panel.grown = panel.getBounds()
}
const same = (a, b) => !!b && a.x === b.x && a.y === b.y && a.width === b.width && a.height === b.height
function avoid(q) {
  const b = q && screen.screenToDipRect(null, { x: Math.round(q.x), y: Math.round(q.y), width: Math.max(1, Math.round(q.w)), height: Math.max(1, Math.round(q.h)) })
  block = b ? { x: b.x, y: b.y, w: b.width, h: b.height } : null
  settle(true)
}
/* Clicks: Windows either gives the whole window the mouse or none of it. So the cursor is looked up, often when it is near and seldom when it is far:
   no mouse hook (that would sit in the path of every mouse move of every game), and a card that opens under a resting cursor works at once. */
// Electron's main-process timer can spin between ticks on Windows. Sleep in
// the bar's unthrottled preload instead. Only the main process tests the hit.
let looking = false, looked = Date.now(), beat = 0, sure = 0, pressed = 0
function look() {
  if (!capsule || capsule.isDestroyed()) return
  // Over a game there is nothing to hit. The next rects, drop or override wakes us immediately.
  if (rects && !rects.length && !solid && !held && !drag && force === null) { looking = false; return }
  let far = 960
  try { far = feel() } catch (e) { odd('a look at the mouse failed: ' + (e.message || e)) } finally {       // whatever goes wrong in one look, the next one comes: without it every click would fall through the bar for good
    looked = Date.now(); looking = true
    capsule.webContents.send('look', clamp(far / 8 || 12, 12, 120))
  }
}
/* What nobody can see from outside, for the log: once a minute for each kind */
const told = {}
function odd(why, times) {
  const kind = why.slice(0, 24), c = screen.getCursorScreenPoint(), b = capsule && !capsule.isDestroyed() ? capsule.getBounds() : {}
  if (Date.now() - (told[kind] || 0) < 60000) return
  told[kind] = Date.now(); say({ t: 'shell trouble', why, again: times, state: { solid, held, drag: !!drag, force, parts: rects && rects.length, mouse: [c.x - b.x, c.y - b.y] } })
}
/* A press of the mouse began there, says Windows. If the page heard nothing of it, that is written down, and the window lets go of the mouse and takes it anew. The window is not hidden for that: shown again, it often
   takes no click until TerpPilot is started anew. Never while he holds or drags it: a press the page knows of is no lost one, however long it lasts. */
let lost = 0
function clicked(m) {
  const at_ = Date.now(), p = screen.screenToDipPoint({ x: Math.round(m.x), y: Math.round(m.y) }), b = capsule.getBounds(), x = p.x - b.x, y = p.y - b.y
  if (held || drag || !(rects || []).some(r => x > r.x + 3 && x < r.x + r.w - 3 && y > r.y + 3 && y < r.y + r.h - 3)) return
  setTimeout(() => {
    if (!capsule || capsule.isDestroyed()) return
    if (held || drag || pressed > at_ - 700) { lost = 0; return }
    odd('a click did not reach the bar', ++lost); force = null; solid = false; capsule.setIgnoreMouseEvents(true)
    look()
  }, 350)
}
/* The button is up again, says Windows. The page tells it as well, and a little sooner; should it have missed that, the bar would hang on the mouse for good. */
function letGo() {
  setTimeout(() => {
    if (!capsule || capsule.isDestroyed() || !held && !drag || Date.now() - pressed < 200) return
    odd('the bar did not hear that the button was let go'); held = false; endDrag(); look()
  }, 200)
}
function feel() {
  const c = cursor(), b = capsule.getBounds(), x = c.x - b.x, y = c.y - b.y
  let far = 0, want = force
  if (want === null) {
    const parts = rects ? rects.filter(r => r.w > 0 && r.h > 0) : [{ x: (b.width - box.w) / 2, y: b.height - PAD - box.h, w: box.w, h: box.h }]
    far = Math.min(...parts.map(r => Math.hypot(Math.max(r.x - x, 0, x - r.x - r.w), Math.max(r.y - y, 0, y - r.y - r.h))))
    want = far === 0 || held || !!drag
  }
  if (want === solid && !held && !drag && Date.now() - sure > 700) { sure = Date.now(); capsule.setIgnoreMouseEvents(!want) }      // said again now and then: something else may have changed the window meanwhile
  if (want !== solid) {
    solid = want; sure = Date.now(); capsule.setIgnoreMouseEvents(!want)
    capsule.webContents.sendInputEvent({ type: want ? 'mouseMove' : 'mouseLeave', x: Math.round(x), y: Math.round(y), globalX: Math.round(c.x), globalY: Math.round(c.y) })       // hover starts and ends with it, even when the mouse rests
  }
  return far
}
function endDrag() {
  if (!drag) return
  clearInterval(drag); drag = null; block = null; seat = false          // he wants it somewhere else, so it stays there
  home = inside(at); put(home); (saved.last ??= {}).capsule = corner(home); remember('capsule', { x: Math.round(home.x), y: Math.round(home.y) }); full()
}
function openCapsule() {
  if (unread) recall()
  home = place()
  const a = inside(home)
  capsule = make('capsule', { ...CLEAR, x: Math.round(a.x - STAGE.w / 2), y: Math.round(a.y + PAD - STAGE.h), width: STAGE.w, height: STAGE.h }, url('/'), { backgroundThrottling: false })
  capsule.webContents.on('did-finish-load', full)
  capsule.setAlwaysOnTop(true, 'screen-saver'); capsule.setIgnoreMouseEvents(true); solid = false
  capsule.once('ready-to-show', () => { settle(false); capsule.showInactive(); capsule.moveTop(); mark('capsule'); look(); mend() })
  capsule.on('blur', () => setImmediate(lostKeys, capsule)); capsule.on('session-end', () => leave('windows'))
  capsule.on('close', e => leaving || e.preventDefault())         // Alt+F4 in its text box
  capsule.on('closed', () => { capsule = null; leave('closed') })
}
/* A full screen app on the screen the bar is on: the page decides what it still shows there. */
let film = null
function full() {
  const d = film && screen.getDisplayMatching(screen.screenToDipRect(null, { x: film.x, y: film.y, width: film.w, height: film.h }))
  if (capsule && home) capsule.webContents.send('shell', { do: 'full', on: !!d && d.id === nearest(home).id })
}
/* Captions stand at the bottom and never under the bar: a drawing window that shows some is told how high the taskbar is and where the bar is now, in its own units. */
function room() {
  for (const o of overlays) if (o.wants) {
    const d = screen.getAllDisplays().find(d => d.id === o.id)
    if (!d) continue
    const b = d.bounds, bar = capsule && at && !(rects && !rects.length) && nearest(at).id === o.id ? around(at) : null
    const m = { do: 'room', below: b.y + b.height - d.workArea.y - d.workArea.height, bar: bar && { x: bar.x - b.x, y: bar.y - b.y, w: bar.w, h: bar.h } }, was = JSON.stringify(m)
    if (was !== o.told) { o.told = was; o.w.webContents.send('shell', m) }
  }
}
/* setFocusable hands the keyboard to the next window down, whatever that is: the taskbar, or one that nobody sees and that types nowhere, such as Cua Driver's own pointer.
   So for this moment the bar goes right above the window he is in. Only the program can see which one that is: it says so with the shortcut, and else it is asked. */
let writes = null, his = null, again = false, named = -1e9, turn = 0, asked = null, stays = false         // writes: the window of ours that has the keyboard. stays: he is still writing there, and another one only took it, see writing.py
const front = m => { stays = !!m.stay; if (!stays) { his = m.window || null; again = !!m.again; named = Date.now() } asked && asked() }
const whose = () => new Promise(done => { asked = () => { asked = null; done() }; say({ t: 'front' }); setTimeout(done, 150) })
function above(w) {
  w.setAlwaysOnTop(false)
  try { return !!his && (w.moveAbove(`window:${his}:0`), true) } catch { return false }       // that one is closed by now
}
const gone = w => !w || w.isDestroyed()
/* Another window has the keyboard. Where he went himself, the bar takes none any more. Where a window took it while he writes, it stays open, and writing.py brings the keyboard back. */
async function lostKeys(w) {
  const lost = () => !gone(w) && writes === w && !w.isFocused()
  while (lost()) {
    stays = false
    await whose()
    if (!lost()) return
    if (!stays) return typing(false, w)
    await new Promise(done => setTimeout(done, 100))
  }
}
async function typing(on, w = capsule) {
  if (gone(w) || on === (writes === w) && (!on || w.isFocused())) return on
  if (on && writes && writes !== w) { const other = writes; writes = null; if (!gone(other)) { other.setFocusable(false); other.setSkipTaskbar(true) } }       // from the bar to the board, or the other way
  writes = on ? w : null
  const mine = ++turn, had = !on && w.isFocused()
  // Enter and Esc: at once, to where he came from. He went elsewhere himself: only the program knows where to, and he must not be pulled back
  if (!(had ? !again && above(w) : on && Date.now() - named < 500)) {
    his = null; await whose()
    if (mine !== turn || gone(w)) return writes === w
  }
  above(w); w.setFocusable(on); w.setSkipTaskbar(true); w.setAlwaysOnTop(true, 'screen-saver')
  if (on) w.focus()
  return on && w.isFocused()
}

/* ---- the board ---- */
const WIDE = 400, REST = +flag('spare', 300) * 1000          // REST: so long after it was closed its page is kept, and it opens at once
let board = null, wanted = false, covered = false, tall = 160, late = null, pulled = null, off = null
/* Where he put it with these monitors. Else at the right edge of the screen the bar is on: clear of the bar, of captions and of what Windows says in the corner below.
   It hangs from its upper edge, so that what is in front stays where it is when a line comes or goes. */
function boardPlace(h = tall, w = board && !board.isDestroyed() ? board.getBounds().width : WIDE) {
  const p = saved[setup()]?.board, d = p ? screen.getDisplayNearestPoint({ x: p.x + (w >> 1), y: p.y + 20 }) : nearest(at || home || place()), a = d.workArea
  const high = Math.min(h, a.height - 2 * EDGE), x = p ? p.x : a.x + a.width - ABOVE - w, y = p ? p.y : a.y + ABOVE
  return { x: Math.round(clamp(x, a.x + EDGE, a.x + a.width - EDGE - w)), y: Math.round(clamp(y, a.y + EDGE, a.y + a.height - EDGE - high)), width: Math.round(w), height: Math.round(high) }
}
function boardAt(b) { if (gone(board)) return; const was = board.getBounds(); if (was.x !== b.x || was.y !== b.y || was.width !== b.width || was.height !== b.height) board.setBounds(b) }
/* A film or a game that began on its screen after it was opened: it makes room, and is back when that is over. Opened over one, he wants to see it there. */
function boardShows() {
  if (gone(board)) return
  const d = film && screen.getDisplayMatching(screen.screenToDipRect(null, { x: film.x, y: film.y, width: film.w, height: film.h })), hidden = covered && d && d.id === screen.getDisplayMatching(board.getBounds()).id
  if (wanted && board.ready && !hidden) { if (!board.isVisible()) { boardAt(boardPlace()); board.showInactive(); board.setContentProtection(!captured); board.moveTop() } }
  else if (board.isVisible()) { typing(false, board); board.hide() }
}
function openBoard() {
  clearTimeout(late); clearTimeout(off); wanted = true; covered = false
  if (!gone(board)) return boardShows()
  const w = board = make('board', { ...CLEAR, icon: undefined, ...boardPlace(tall, WIDE), paintWhenInitiallyHidden: true }, url('/board'))
  w.setAlwaysOnTop(true, 'screen-saver')
  w.once('ready-to-show', () => { if (w !== board) return; w.ready = true; boardShows(); up() })
  w.on('blur', () => setImmediate(lostKeys, w))
  w.on('close', e => leaving || e.preventDefault())
  w.on('closed', () => { if (writes === w) writes = null; if (board === w) board = null; if (!leaving) up() })
}
function closeBoard() {         // its page fades first
  clearTimeout(late); wanted = false
  late = setTimeout(() => { boardShows(); clearTimeout(off); off = setTimeout(() => { if (!wanted && !gone(board)) board.destroy() }, REST) }, systemPreferences.getAnimationSettings().prefersReducedMotion ? 0 : 170)
}
function pullBoard() {
  if (pulled || gone(board)) return
  const c = screen.getCursorScreenPoint(), b = board.getBounds(), dx = b.x - c.x, dy = b.y - c.y
  pulled = setInterval(() => { if (gone(board)) return dropBoard(); const c = screen.getCursorScreenPoint(); board.setPosition(Math.round(c.x + dx), Math.round(c.y + dy)) }, 8)
}
function dropBoard() {
  if (!pulled) return
  clearInterval(pulled); pulled = null
  if (gone(board)) return
  const { x, y } = board.getBounds(); remember('board', { x, y }); boardAt(boardPlace()); const b = board.getBounds(); remember('board', { x: b.x, y: b.y })
}

/* ---- the drawing windows ---- */
function mend() {           // one per monitor, exactly as big as it. Runs at the start and whenever the monitors change. Without an icon: nobody sees it, and Windows never gets it back
  const now = screens()
  for (const o of overlays.filter(o => !now.some(d => d.id === o.id))) { o.w.destroy(); overlays = overlays.filter(x => x !== o) }
  now.forEach((d, n) => {
    let o = overlays.find(o => o.id === d.id)
    const address = url('/overlay', `&screen=${n}&scale=${d.scaleFactor}`)
    if (!o) {
      // Unlike the microphone page, drawings can sleep until showInactive. No hidden full-screen first paint.
      o = { id: d.id, w: make('overlay', { ...CLEAR, icon: undefined, movable: false, paintWhenInitiallyHidden: false, ...d.bounds }, address) }
      o.w.setIgnoreMouseEvents(true); o.w.setAlwaysOnTop(true, 'screen-saver'); overlays.push(o)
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
    capsule: handle(capsule), panel: handle(panel), practice: handle(lesson), board: handle(board),
    overlays: overlays.map(o => ({ screen: o.screen, hwnd: handle(o.w), x: o.box.x, y: o.box.y, w: o.box.width, h: o.box.height, scale: o.scale })) } })
}

/* ---- the panel ---- */
const SPARE = +flag('spare', 300) * 1000       // so long after it was closed it is kept. Then its memory goes back, and it opens where he was, as long as nothing he typed would be lost
let bye = null, stood = '', wide = false
async function spare() {
  const was = panel
  if (!was || was.isVisible()) return
  const at = await was.webContents.executeJavaScript(`[...typed.keys()].some(k => !/^(voice|way)$/.test(k)) || q || writing || C?.doing || document.activeElement?.matches('input,textarea') ? null : page`).catch(() => null)
  if (was.isDestroyed() || was !== panel || was.isVisible()) return
  if (typeof at !== 'string') { clearTimeout(bye); bye = setTimeout(spare, SPARE); return }       // not now, so later
  stood = at; wide = was.isMaximized(); was.destroy(); up()
}
/* A small screen, or large text in Windows' settings (Electron adds it to the scale), can have less room than its smallest size, and while it was hidden its monitor may have gone:
   its title bar with the way to close it is always somewhere he can reach. The 16 are for the edges Windows hides on a window that fills a side of the screen. */
const least = a => [Math.min(720, a.width), Math.min(480, a.height)]
function reach(b) {
  const a = screen.getDisplayMatching(b).workArea, on = r => screen.getAllDisplays().map(d => d.workArea).filter(q => hits(r, { x: q.x, y: q.y, w: q.width, h: q.height })).length
  const title = { x: b.x + 60, y: b.y, w: b.width - 120, h: 40 }, wide = on(title) > 1 && on({ x: b.x + b.width - 60, y: b.y, w: 44, h: 40 })       // pulled across two monitors on purpose: that is his, as long as its X is on one of them
  if (on(title) && (b.width <= a.width + 16 || wide) && b.height <= a.height + 16) return b
  const width = Math.min(b.width, a.width), height = Math.min(b.height, a.height)
  return { x: clamp(b.x, a.x, a.x + a.width - width), y: clamp(b.y, a.y, a.y + a.height - height), width, height }
}
function fitPanel() {
  if (!panel || panel.isMaximized() || panel.isMinimized()) return
  const b = panel.getBounds(), to = reach(b)
  panel.setMinimumSize(...least(screen.getDisplayMatching(b).workArea))
  if (to !== b) panel.setBounds(to)
}
function openPanel(page = '') {
  clearTimeout(bye)
  if (!panel) page = page || stood
  if (panel) { fitPanel(); if (page) panel.webContents.send('shell', { do: 'page', page }); panel.show(); return }
  const a = nearest(at || place()).workArea, size = { width: Math.min(1040, a.width), height: Math.min(720, a.height) }
  let b = { x: Math.round(a.x + (a.width - size.width) / 2), y: Math.round(a.y + (a.height - size.height) / 2), ...size }
  const p = saved[setup()]?.panel
  if (p) { const w = screen.getDisplayMatching(p).workArea; if (hits({ x: p.x + 60, y: p.y, w: p.width - 120, h: 40 }, { x: w.x, y: w.y, w: w.width, h: w.height })) b = p }
  const [minWidth, minHeight] = least(screen.getDisplayMatching(b).workArea)
  panel = make('panel', { ...b, minWidth, minHeight, titleBarStyle: 'hidden', titleBarOverlay: { color: BLANK, symbolColor: '#a0a69a', height: 44 }, backgroundColor: DARK },
    url('/panel') + (page ? '#' + encodeURIComponent(page) : ''))
  panel.once('ready-to-show', () => { if (wide) panel.maximize(); wide = false; panel.show(); up() })
  let wait
  const keep = () => { clearTimeout(wait); wait = setTimeout(() => panel && !panel.isMaximized() && !panel.isMinimized() && remember('panel', panel.getBounds()), 400) }
  panel.on('moved', keep); panel.on('resized', keep)
  panel.on('close', e => { if (!leaving) { e.preventDefault(); panel.hide() } })          // kept, so it opens at once the next time
  panel.on('hide', () => { clearTimeout(bye); if (!leaving) bye = setTimeout(spare, SPARE) })
  panel.on('show', () => clearTimeout(bye))
  panel.on('closed', () => { panel = null })
}

/* ---- the practice window ---- */
const SEAT = 18             // so far over its lower edge the bar stands
function bench() {          // the page leaves room for the bar, as high as it is now
  if (lesson && !lesson.isDestroyed()) lesson.webContents.send('shell', { do: 'bar', h: seat ? Math.round(box.h) + 2 * SEAT : SEAT })
}
function openPractice() {
  if (lesson) { if (lesson.isMinimized()) lesson.restore(); lesson.show(); return }
  const a = nearest(at || place()).workArea, width = Math.min(920, a.width), height = Math.min(720, a.height)
  lesson = make('practice', { x: Math.round(a.x + (a.width - width) / 2), y: Math.round(a.y + (a.height - height) / 2), width, height, minWidth: Math.min(380, a.width), minHeight: Math.min(440, a.height),
    titleBarStyle: 'hidden', titleBarOverlay: { color: BLANK, symbolColor: '#a0a69a', height: 44 }, backgroundColor: DARK }, url('/practice'))
  const w = lesson, moved = () => { if (seat) settle(false) }
  w.webContents.on('did-finish-load', bench)
  w.once('ready-to-show', () => { if (w.isDestroyed()) return; seat = true; w.show(); settle(true); bench(); capsule && capsule.moveTop(); up() })
  for (const e of ['move', 'resize', 'maximize', 'unmaximize']) w.on(e, moved)
  for (const e of ['minimize', 'restore']) w.on(e, () => seat && settle(true))
  w.on('closed', () => { if (lesson === w) { lesson = null; seat = false; settle(true) } })
}

/* The stream sees a separate, scriptless status strip behind the protected capsule.
   No preload, app URL, key, transcript, card or user-supplied text ever enters it. */
let publicBar = null
const strip = `data:text/html;charset=utf-8,${encodeURIComponent(`<!doctype html><style>
body{margin:0;background:#10110f;color:#fafaf8;border:1px solid #585952;border-radius:21px;
height:40px;display:flex;align-items:center;justify-content:center;gap:10px;font:600 14px "Segoe UI"}
body:before{content:"";width:8px;height:8px;border-radius:50%;background:#ffba50}
span{color:#cccfc7;font-weight:400}span:not(:target){display:none}
</style>TerpPilot<span id="ready">Ready</span><span id="thinking">Thinking</span><span id="working">Working</span>`)}`
function followBar() {
  const a = at || home, b = nearest(a).bounds
  publicBar.setPosition(Math.round(clamp(a.x - 100, b.x, b.x + b.width - 200)), Math.round(Math.max(a.y - 42, b.y)))
}
function activity(state) {
  if (!publicBar) return
  const next = state === 'thinking' || state === 'working' ? state : 'ready'
  if (publicBar.state === next) return
  publicBar.state = next
  publicBar.loadURL(strip + '#' + next).catch(e => { if (e.code !== 'ERR_ABORTED') say({ t: 'shell trouble', why: e.message }) })
}
function broadcast(on) {
  if (!on) { publicBar?.destroy(); publicBar = null; return }
  if (publicBar) return
  const w = publicBar = new BrowserWindow({ ...CLEAR, title: 'TerpPilot status', show: false, width: 200, height: 42,
    webPreferences: { sandbox: true, javascript: false, devTools: false } })
  w.setIgnoreMouseEvents(true)
  w.once('ready-to-show', () => { if (publicBar === w) { followBar(); w.showInactive(); capsule?.moveTop() } })
  w.on('closed', () => { if (publicBar === w) publicBar = null })
  activity('ready')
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
  tray = new Tray(nativeImage.createFromPath(ICON)); tray.setToolTip('TerpPilot')
  tray.on('click', () => openPanel()); menu()
}

/* ---- what the pages and the server ask for ---- */
const WINDOWS = { microphone: 'ms-settings:privacy-microphone', sound: 'ms-settings:sound' }       // the only pages of Windows' own settings the bar can open. It sends the name, never an address
const DO = {
  look: w => { if (w === capsule && looking) look() },
  size: (w, m) => { if (w === board) { tall = clamp(m.h, 60, 4000); return boardAt(boardPlace(tall, clamp(m.w, WIDE, 2 * WIDE))) } if (w === capsule && !rects) { box = { w: clamp(m.w, 40, STAGE.w), h: clamp(m.h, 20, STAGE.h - PAD) }; settle(false) } },
  rects: (w, m) => {
    if (w !== capsule) return
    rects = m.filter(r => !r.passive) // Passive status rows affect placement only, never the hit test or lost-click recovery.
    if (!m.length) { room(); return look() }         // nothing shown at all
    // the first one is the capsule, the others hang around it: together they have to fit on the screen (what stands beside it takes the side with room by itself)
    const w_ = Math.max(...m.filter(r => r.x < m[0].x + m[0].w && r.x + r.w > m[0].x).map(r => r.w)), h = m[0].y + m[0].h - Math.min(...m.map(r => r.y))
    if (Math.abs(w_ - box.w) > .5 || Math.abs(h - box.h) > .5) { box = { w: w_, h }; if (!glide) settle(!!block); bench() }
    room(); look()
  },
  grow: (w, m) => { if (w === capsule) growStage(m); else if (w === panel) growPanel(m) },
  solid: (w, m) => { if (w === capsule) { force = m; look() } },
  held: (w, m) => { if (w === capsule) { held = m; if (m) pressed = Date.now(); look() } },
  drag: w => {
    if (w === board) return pullBoard()
    if (w !== capsule || drag) return
    clearInterval(glide); glide = null
    const c = cursor(), off = { x: at.x - c.x, y: at.y - c.y }
    drag = setInterval(() => { const c = cursor(), p = { x: c.x + off.x, y: c.y + off.y }; put(inside(p, screen.getDisplayNearestPoint(c).bounds)) }, 8)
  },
  drop: w => { if (w === capsule) endDrag(); else if (w === board) dropBoard() },
  avoid: (w, m) => avoid(m),
  show: w => { const o = overlays.find(o => o.w === w); if (o) { o.busy = true; overlay(o.screen, true) } },
  hide: w => { const o = overlays.find(o => o.w === w); if (o) { o.busy = false; overlay(o.screen, false) } else if (w === panel) panel.hide() },
  room: (w, m) => { const o = overlays.find(o => o.w === w); if (o) { o.wants = m; o.told = ''; room() } },
  panel: (w, m) => openPanel(m),
  front: w => { if (w === capsule) capsule.moveTop() },
  muted: (w, m) => { muted = m; tray && menu() },
  settings: (w, m) => { if (w === capsule && Object.hasOwn(WINDOWS, m)) shell.openExternal(WINDOWS[m]).catch(e => say({ t: 'shell trouble', why: String(e.message || e) })) },
  quit: () => leave('page')
}
const known = e => { const w = BrowserWindow.fromWebContents(e.sender); return e.senderFrame && e.senderFrame.origin === ORIGIN && w }
ipcMain.on('shell', (e, kind, data) => { const w = known(e); if (w && Object.hasOwn(DO, kind)) DO[kind](w, data) })
ipcMain.handle('typing', (e, on) => { const w = known(e); return !!w && (w === capsule || w === board) && typing(on, w) })
ipcMain.handle('mic', e => known(e) === capsule ? systemPreferences.getMediaAccessStatus('microphone') : 'unknown')        // what Windows' switches say; nothing is opened for it
const ORDER = {
  'show-overlay': m => overlay(m.screen, true), 'hide-overlay': m => { for (const o of overlays) if (!o.busy && (m.screen ?? o.screen) === o.screen) overlay(o.screen, false) },     // not when its page has just drawn something new
 
  'open-panel': m => openPanel(m.page), 'close-panel': () => panel && panel.hide(),
  'open-board': openBoard, 'close-board': closeBoard,
  'open-practice': openPractice, 'close-practice': () => lesson && lesson.destroy(),
  'capture': m => {
    captured = m.on !== false
    for (const w of BrowserWindow.getAllWindows()) if (w !== publicBar) w.setContentProtection(!captured)
    broadcast(!captured && m.bar === true)
  },
  'activity': m => activity(m.state),
  'look': () => { if (looking && Date.now() - looked > 1500 && Date.now() - beat < 9000) odd('the bar had stopped looking for the mouse'); beat = Date.now(); if (looking) look() },           // from the program every few seconds, so that it cannot stay that way
  'clicked': m => capsule && !capsule.isDestroyed() && clicked(m),
  'let-go': letGo,
  'full': m => { film = m.box || null; covered = !!film; full(); boardShows() },
  front,
  'stay': () => { if (!gone(writes) && !writes.isFocused()) writes.focus() },
  /* A window of ours opens beside the bar and never under it. most: all that the bar takes up with an answer in it, for as big as he made it; it grows upwards from where it stands */
  'where': () => {
    if (!capsule || !at) return
    const z = grown, real = r => screen.dipToScreenRect(null, { x: Math.floor(r.x), y: Math.floor(r.y), width: Math.ceil(r.width ?? r.w), height: Math.ceil(r.height ?? r.h) })
    const d = nearest(at), a = d.workArea, most = { w: Math.min(a.width, Math.max(box.w, 460 * z)), h: Math.min(a.height, Math.max(box.h, 190 * z)) }, p = around(at, most)
    p.x = clamp(p.x, a.x, a.x + a.width - p.w); p.y = clamp(p.y, a.y, a.y + a.height - p.h)
    say({ t: 'bar at', most: real(p), work: real(a), scale: d.scaleFactor })
  },
  'reader': m => app.setAccessibilitySupportEnabled(!!m.on),        // beside a screen reader the pages tell Windows what is on them, without waiting to be found
  'avoid': m => avoid(m), 'avoid-end': () => avoid(null), 'quit': () => leave('asked')
}
function connect(until = Date.now() + 10000) {
  const s = new WebSocket(`ws://127.0.0.1:${PORT}/live?k=${encodeURIComponent(key)}&role=shell`, { headers: { Origin: ORIGIN } })
  let open = false
  s.onopen = () => { open = true; socket = s; mark('socket'); if (overlays.length) up() }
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
const secret = new Promise((ok, no) => {        // one line on stdin; a key on the command line could be read by any program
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
/* The icon was clicked again. While it starts that is impatience, and the bar is on its way. Later he looks for TerpPilot, and the bar alone, which was there all along, looks like nothing happened: its window opens. */
app.on('second-instance', () => {
  if (!capsule || leaving) return
  capsule.showInactive(); capsule.moveTop()
  if (Date.now() - born > marks.capsule + 10000) openPanel()
})
app.on('child-process-gone', (_, d) => {        // the graphics part above all. Electron starts it again by itself; when that has failed a few times this whole program ends, and app.py brings it back without the graphics card
  if (!leaving && d.reason !== 'clean-exit') odd(`${d.type}${d.name ? ` (${d.name})` : ''} went away: ${d.reason}, ${d.exitCode}`)
})
app.on('window-all-closed', () => leave('closed'))
app.on('web-contents-created', (_, page) => page.on('will-attach-webview', e => e.preventDefault()))
Promise.all([secret, app.whenReady()]).then(([line]) => {
  let shown; [key, shown = +captured] = line.split(' '); captured = +shown !== 0; mark('ready')
  session.defaultSession.setSpellCheckerLanguages([])          // or it fetches a dictionary from Google, although no page checks spelling
  const s = session.defaultSession, mic = (o, d) => { try { return new URL(o).origin === ORIGIN && d } catch { return false } }
  s.setPermissionRequestHandler((_, what, done, d) => done(what === 'media' && mic(d.securityOrigin || d.requestingUrl, d.mediaTypes?.length && d.mediaTypes.every(t => t === 'audio'))))
  s.setPermissionCheckHandler((_, what, origin, d) => what === 'media' && mic(origin, d.mediaType === 'audio'))
  s.setDevicePermissionHandler(() => false)
  s.webRequest.onBeforeRequest((d, done) => done({ cancel: !(d.url.startsWith(ORIGIN + '/') || d.url.startsWith(`ws://127.0.0.1:${PORT}/`) || /^(data|blob|devtools):/.test(d.url)) }))
  s.on('will-download', e => e.preventDefault())
  connect(); openCapsule()
  let wait
  const changed = () => { clearTimeout(wait); wait = setTimeout(() => { if (leaving || !capsule) return; home = place(); block = null; settle(false); fitPanel(); mend(); full(); if (!gone(board)) boardAt(boardPlace()) }, 300) }
  for (const e of ['display-added', 'display-removed', 'display-metrics-changed']) screen.on(e, changed)
  if (TEST) require('./test/hooks.js')({ ORDER, DO, say, setCursor: f => { cursor = f }, stop: () => capsule.webContents.send('look', 0), win: n => n === 'capsule' ? capsule : n === 'panel' ? panel : n === 'practice' ? lesson : n === 'board' ? board : overlays[+n.slice(8)]?.w, state: () => ({ solid, held, drag: !!drag, at, home, block, box, marks, menu: !!tray, silent: !!capsule?.webContents.isAudioMuted() }), changed })
  setTimeout(openTray, 400)
}).catch(e => { console.error(String(e)); app.exit(3) })
