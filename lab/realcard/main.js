/* The card of lab/realround.py: one small window on his left screen, always in sight. Python is the program; closing this ends the round. */
const { app, BrowserWindow, Menu, nativeTheme, screen } = require('electron')
const path = require('path')
app.setPath('userData', process.env.CARD_DATA)
app.commandLine.appendSwitch('disable-component-update')
if (['light', 'dark'].includes(process.env.CARD_THEME)) nativeTheme.themeSource = process.env.CARD_THEME
Menu.setApplicationMenu(null)
app.on('window-all-closed', () => app.quit())
app.whenReady().then(() => {
  const a = screen.getAllDisplays().sort((p, q) => p.bounds.x - q.bounds.x || p.bounds.y - q.bounds.y)[0].workArea, w = Math.min(520, a.width - 32), h = Math.min(430, a.height - 32)
  const bar = () => ({ color: '#00000000', symbolColor: nativeTheme.shouldUseDarkColors ? '#a0a69a' : '#5c6455', height: 40 })
  const card = new BrowserWindow({ x: a.x + a.width - w - 16, y: a.y + 16, width: w, height: h, minWidth: 380, minHeight: 320, title: 'TerpPilot check', icon: path.join(__dirname, '../../src/shell/icon.ico'), show: false, alwaysOnTop: true,
    maximizable: false, fullscreenable: false, titleBarStyle: 'hidden', titleBarOverlay: bar(), backgroundColor: nativeTheme.shouldUseDarkColors ? '#0c0e0a' : '#f7f8f4',
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false } })
  nativeTheme.on('updated', () => card.setTitleBarOverlay(bar()))
  card.on('page-title-updated', e => e.preventDefault())
  card.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  card.webContents.on('will-navigate', e => e.preventDefault())
  card.once('ready-to-show', () => card.show())
  card.loadURL(process.env.CARD_URL)
})
