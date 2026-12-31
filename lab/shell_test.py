"""The windows' program, src/shell/main.js, and its line to TerpPilot, when something goes wrong: a file that is held, a page that crashes, a PC that stood still.
No window, no model, nothing of his: main.js runs in plain node, and shell_stand.js takes the place of Electron, with made-up monitors.

    python lab/shell_test.py
"""
import testpc          # also when run as a file
import asyncio, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import stage
NODE = shutil.which("node") or stage.ELECTRON.is_file() and str(stage.ELECTRON)         # Electron is a node as well, if it is asked to be
TMP = tempfile.TemporaryDirectory(prefix="shell-", ignore_cleanup_errors=True); OUT = Path(TMP.name)
bad = 0


def check(name, ok, seen=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def play(name, js, kept=None):
    """main.js with its bar up, then this. What it puts into `out` comes back, and what is in shell.json afterwards."""
    folder = OUT / name; folder.mkdir(); (folder / "do.js").write_text(js, "utf-8")
    if kept is not None: (folder / "shell.json").write_text(json.dumps(kept), "utf-8")
    r = subprocess.run([NODE, str(LAB / "shell_stand.js"), f"--data={folder}"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "ELECTRON_RUN_AS_NODE": "1"}, creationflags=0x08000000)
    try: return json.loads(r.stdout.splitlines()[-1]), json.loads((folder / "shell.json").read_text("utf-8")) if (folder / "shell.json").exists() else {}
    except (IndexError, ValueError): return dict(error=r.stdout[-300:] + r.stderr[-900:]), {}


DRAG = "x.tell(bar, 'drag'); x.S.mouse = { x: 700, y: 500 }; await x.later(60); x.tell(bar, 'drop');"


def held_file():
    """A virus scanner or a backup has shell.json open in the moment TerpPilot starts."""
    kept = {"last": {"capsule": {"screen": 1, "x": .25, "up": 300}}, "0,0,1920x1080@1": {"capsule": {"x": 480, "y": 740}, "panel": {"x": 9, "y": 9, "width": 900, "height": 600}}, "at the office": {"capsule": {"x": 7, "y": 700}}}
    out, now = play("free", "out.at = x.middle(bar)", kept)
    check("the bar stands where he put it", out.get("at") == [480, 740], out)
    out, now = play("moment", "out.at = x.middle(bar)", dict(kept, hold=0))
    check("shell.json held for a moment at the start: the bar still stands there", out.get("at") == [480, 740], out)
    out, now = play("longer", DRAG, dict(kept, hold=1))
    check("held for longer, and then he moves the bar: the places with other monitors are still kept", now.get("at the office") == kept["at the office"], (out, now))
    mine = now.get("0,0,1920x1080@1", {})
    check("and so is that of the panel, beside the new one of the bar", mine.get("panel") == kept["0,0,1920x1080@1"]["panel"] and mine.get("capsule", dict(x=480))["x"] != 480, (out, now))
    out, now = play("never", DRAG, dict(kept, hold=2))
    check("held all the time: nothing is written over what could not be read", now.get("at the office") == kept["at the office"], (out, now))


def hidden():
    out, _ = play("hidden", """
        const visible = [{x:275, y:642, w:210, h:54}]
        x.S.mouse = {x:960, y:1000}
        x.tell(bar, 'rects', visible)
        out.before = bar.through
        x.tell(bar, 'rects', [])
        let reads = 0
        x.S.getCursorScreenPoint = () => { reads++; return x.S.mouse }
        await x.later(300)
        out.hidden = [bar.through, reads]
        x.tell(bar, 'rects', visible)
        out.back = bar.through
        out.server = x.said().filter(m => m.t === 'bar visible').map(m => m.on).slice(-2)
    """)
    check("nothing over a game: clicks fall through without polling the mouse", out.get("hidden") == [True, 0], out)
    check("the server may sleep only until something appears over the game", out.get("server") == [False, True], out)
    check("shown again under the resting mouse: it takes clicks at once", out.get("before") is False and out.get("back") is False, out)


def resting():
    out, _ = play("resting", """
        x.S.mouse = {x:5, y:5}
        x.order({do:'look', resting:true})
        let reads = 0
        x.S.getCursorScreenPoint = () => { reads++; return x.S.mouse }
        await x.later(400)
        out.rest = [bar.through, reads]
        x.S.mouse = {x:960, y:1000}
        x.order({do:'look', resting:false})
        out.over = bar.through
        x.S.mouse = {x:5, y:5}
        await x.later(150)
        out.off = bar.through
        x.order({do:'look', resting:true})
        x.S.mouse = {x:960, y:1000}
        x.tell(bar, 'rects', [{x:275, y:642, w:210, h:54}])
        out.card = bar.through
    """)
    check("a distant idle mouse needs no renderer timer", out.get("rest") == [True, 0], out)
    check("first movement wakes the hit test and it follows the mouse back out", out.get("over") is False and out.get("off") is True, out)
    check("a card under the resting pointer takes clicks without waiting for movement", out.get("card") is False, out)


def crashed():
    """The page of the bar dies while he has the mouse on it."""
    die = "bar.webContents.emit('render-process-gone', {}, { reason: 'crashed' }); await x.later(150);"
    out, _ = play("crash", "x.S.mouse = { x: 960, y: 1000 }; await x.later(150); out.before = bar.through; x.tell(bar, 'held', true); x.tell(bar, 'drag'); await x.later(30);" + die +
                  "x.S.mouse = { x: 960, y: 700 }; await x.later(150); out.moved = x.middle(bar); out.through = bar.through; x.S.mouse = { x: x.middle(bar)[0], y: x.middle(bar)[1] - 20 }; await x.later(150); out.there = bar.through;"
                  "x.tell(bar, 'rects', [{ x: 275, y: 642, w: 210, h: 54 }]); await x.later(150); out.again = bar.through; out.loads = bar.loads.length")
    check("before that it takes his clicks", out.get("before") is False, out)
    check("the page crashed while he dragged the bar: it does not run after the mouse any more", out.get("moved") == [960, 1018], out)
    check("while nothing is to be seen of it, clicks go to what lies under it", out.get("through") is True and out.get("there") is True, out)
    check("and once the page is back, it takes them again", out.get("again") is False and out.get("loads") == 2, out)


def keyboard():
    """He types a request into the bar. The keyboard has to go back to the window he was in, although one that nobody sees lies right over it, and never to a third one on the way."""
    answer = "const who = w => x.said().filter(m => m.t === 'front').length > (who.n || 0) && (who.n = x.said().filter(m => m.t === 'front').length, x.order({ do: 'front', window: w }));"
    out, _ = play("enter", "x.order({ do: 'front', window: 21 }); await x.typing(true); out.open = x.desk.fronts.splice(0); const t = Date.now(); await x.typing(false); out.shut = x.desk.fronts; out.ms = Date.now() - t")
    check("the shortcut opens the box, and no other window has the keyboard in between", out.get("open") == ["bar"], out)
    check("Enter: the keyboard is back in his window at once", out.get("shut") == [21] and out.get("ms", 99) < 50, out)
    out, _ = play("mouse", answer + "const open = x.typing(true); await x.later(20); who(21); await open; out.open = x.desk.fronts.splice(0); await x.typing(false); out.shut = x.desk.fronts")
    check("opened with the mouse: it asks which window he is in", out.get("open") == ["bar"] and out.get("shut") == [21], out)
    out, _ = play("away", answer + "x.order({ do: 'front', window: 21 }); await x.typing(true); x.desk.fronts.length = 0; x.desk.pile = ['bar', 22, 7, 21]; x.desk.go(22); await x.later(30); who(22); await x.later(30); out.fronts = x.desk.fronts")
    check("he clicks another window meanwhile: he is not pulled back", out.get("fronts") == [22], out)
    out, _ = play("admin", answer + "x.order({ do: 'front', window: 21, again: true }); await x.typing(true); x.desk.fronts.length = 0; x.desk.pile = ['bar', 7, 31, 21]; const shut = x.typing(false); await x.later(20); who(31); await shut; out.pile = x.desk.pile")
    check("a window that runs as administrator: it asks again at the end, where to lie down", out.get("pile", [0])[:3] == ["bar", 7, 31], out)
    out, _ = play("closed", answer + "x.order({ do: 'front', window: 21 }); await x.typing(true); x.desk.fronts.length = 0; x.desk.pile = ['bar', 7, 22]; const shut = x.typing(false); await x.later(20); who(22); await shut; out.fronts = x.desk.fronts")
    check("his window was closed meanwhile: the next one that he can write in", out.get("fronts") == [22], out)
    out, _ = play("silent", "x.order({ do: 'front', window: 21 }); await x.typing(true); x.desk.pile = ['bar', 22]; const t = Date.now(); await x.typing(false); out.ms = Date.now() - t; out.front = x.desk.front")
    check("nobody answers: the box closes all the same", out.get("front") == 22 and out.get("ms", 999) < 400, out)


def board():
    """The board with his agents: it comes without the keyboard, stays where he puts it, makes room for a film and gives the keyboard back."""
    start = """x.order({ do: 'open-board' }); const b = x.all.at(-1); out.took = 0; b.focus = () => { out.took++; x.desk.go('board') }; b.show = () => { out.took++ }; b.isFocused = () => x.desk.front === 'board'
        b.setPosition = (X, Y) => { b.b.x = X; b.b.y = Y }; out.options = [b.o.focusable, b.o.alwaysOnTop, b.o.skipTaskbar]; out.early = b.vis; b.emit('ready-to-show'); x.tell(b, 'size', { w: 400, h: 500 });"""
    out, _ = play("board", start + "out.shown = b.vis; out.at = b.b; x.tell(b, 'size', { w: 400, h: 300 }); out.less = b.b; x.tell(b, 'size', { w: 800, h: 3000 }); out.big = b.b; out.fronts = x.desk.fronts;"
                  "x.order({ do: 'close-board' }); await x.later(20); out.closed = b.vis; x.order({ do: 'open-board' }); out.again = b.vis; out.windows = x.all.filter(w => (w.loads[0] || '').includes('/board')).length")
    check("the board opens without the keyboard, and not before its page is there", out.get("options") == [False, True, True] and out.get("took") == 0 and out.get("fronts") == [] and out.get("early") is False and out.get("shown") is True, out)
    check("beside the bar, at the right edge, and it grows downwards", (out.get("at"), out.get("less")) == (dict(x=1498, y=22, width=400, height=500), dict(x=1498, y=22, width=400, height=300)), out)
    check("never higher than the screen", out.get("big", {}).get("height") == 1024 and out["big"]["x"] + 800 <= 1920, out)
    check("closed and opened again: the same window, at once", out.get("closed") is False and out.get("again") is True and out.get("windows") == 1, out)
    film = "x.order({ do: 'full', box: { x: 0, y: 0, w: 1920, h: 1080 } });"
    out, _ = play("board-film", start + film + "out.film = b.vis; x.order({ do: 'full', box: null }); out.over = b.vis;" + film + "x.order({ do: 'open-board' }); out.asked = b.vis; out.quiet = out.took")
    check("a game begins on its screen: it makes room, and comes back after it. Asked for in the game it is there, without the keyboard", [out.get(k) for k in ("film", "over", "asked", "quiet")] == [False, True, True, 0], out)
    two = "x.screens([{ id: 1, bounds: { x: 0, y: 0, width: 1920, height: 1080 }, workArea: { x: 0, y: 0, width: 1920, height: 1040 }, scaleFactor: 1 }, { id: 2, bounds: { x: -1920, y: 0, width: 1920, height: 1080 }, workArea: { x: -1920, y: 0, width: 1920, height: 1040 }, scaleFactor: 1 }]);"
    drag = "x.S.mouse = { x: 1600, y: 40 }; x.tell(b, 'drag'); x.S.mouse = { x: -900, y: 340 }; await x.later(40); x.tell(b, 'drop'); x.S.mouse = { x: 5, y: 5 }; await x.later(30);"
    out, now = play("board-second", two + start + drag + "out.at = b.b;" + film + "out.film = b.vis; x.order({ do: 'close-board' }); await x.later(20); x.order({ do: 'open-board' }); out.again = b.b")
    check("pulled to the second screen it stays there, also beside a game on the first, and the next time", (out.get("at") or {}).get("x", 0) < 0 and out.get("film") is True and out.get("again") == out.get("at") and any("board" in v for v in now.values()), (out, now))
    out, _ = play("board-keys", start + "const says = on => ipc(on), ipc = on => x.typingIn(b, on); x.order({ do: 'front', window: 21 }); await ipc(true); out.open = [out.took, x.desk.front]; b.setFocusable = on => on || x.desk.go(21); const t = Date.now(); await ipc(false); out.shut = x.desk.front; out.ms = Date.now() - t")
    check("the key for it takes the keyboard there, and Escape brings it back to his window", out.get("open") == [1, "board"] and out.get("shut") == 21 and out.get("ms", 99) < 50, out)


def works_in():
    """Which window gets the keyboard back? By their styles in Windows: 1 the bar, 7 the driver's pointer, 8 one that Windows keeps out of sight, 9 small in the taskbar, 21 and 22 real ones."""
    import app
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    now = Fake(front=21, pile=[1, 7, 8, 9, 22, 21]); num = lambda h: getattr(h, "value", h)
    u = Fake(GetForegroundWindow=lambda: now.front, IsWindowVisible=lambda h: num(h) in now.pile, IsIconic=lambda h: num(h) == 9, GetWindowLongW=lambda h, _: 0x080800A0 if num(h) == 7 else 0, EnumWindows=lambda f, _: [f(h, 0) for h in now.pile])
    me = Fake(came=None, windows=dict(capsule=1), session=Fake(desktop=Fake(front=21, prior=22))); ask = lambda: app.Server.works_in(me)
    with patch.object(app.native, "u", u), patch.object(app.native, "shape", lambda h: (0, 0, 9, 9, False, 2 * (h == 8))), patch.object(app.native, "PROC", lambda f: f), patch.object(app.native, "title", lambda h: "one"), patch.object(app, "window_owner", lambda h: h), patch.object(app.went, "bare", lambda h: False):
        check("the window in front", ask() == 21)
        now.front = 1; check("while the bar has the keyboard: the one he worked in", ask() == 21)
        now.front = 7; check("never the driver's pointer", ask() == 21)
        me.windows["board"] = 5; now.front = 5; check("while the board has it: the same", ask() == 21); now.front = 7
        now.pile.remove(21); check("that one is closed: the one before", ask() == 22)
        me.session = None; check("still starting: the top one he can write in", ask() == 22)
        now.pile = [1, 7, 8, 9]; check("there is none", ask() is None)
    # 31 runs as administrator, and 32 and 33 are what nobody sees of it. The pile of all windows, the top one first
    pile = [7, 32, 1, 33, 31, 21]; me.works_in = lambda: 31
    u = Fake(IsWindowVisible=lambda h: num(h) not in (32, 33), GetWindowThreadProcessId=lambda h, out: setattr(out._obj, "value", num(h)))
    with patch.object(app.native, "u", u), patch.object(app.native, "over", lambda h: dict(zip(pile[1:], pile)).get(h)), patch.object(app.handover, "above", lambda pid: pid == 31):
        check("one that runs as administrator: the top one of its unseen ones, and only for now", app.Server.goes_back(me) == dict(window=32, again=True), app.Server.goes_back(me))
        me.works_in = lambda: 21; check("any other window: itself", app.Server.goes_back(me) == dict(window=21))
        me.works_in = lambda: None; check("none: none", app.Server.goes_back(me) == dict(window=None))


def stood_still():
    """The windows' program does not answer for half a minute: the PC was waking up, or had no memory left. Its line is cut, and it comes back by itself."""
    import aiohttp, socket
    import app
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    real, beat = app.web.WebSocketResponse, [.4]
    app.web.WebSocketResponse = lambda **k: real(**dict(k, heartbeat=beat.pop() if beat else 20))          # only the first line: 20 seconds are too long for a test
    server = app.Server(port=port, logs=OUT / "calls"); server.shelled = True; server.run()

    async def go():
        async with aiohttp.ClientSession() as web:
            line = lambda **k: web.ws_connect(f"http://127.0.0.1:{port}/live?k={server.key}&role=shell", headers={"Origin": f"http://127.0.0.1:{port}"}, **k)
            still = await line(autoping=False)              # hears that it is asked, and says nothing
            for _ in range(100):
                await asyncio.sleep(.1)
                if not server.others: break
            check("a line that does not answer is cut", not server.others, server.others)
            check("TerpPilot does not end for it", not server.closed.is_set())
            back = await line(); await asyncio.sleep(.6)
            check("the windows are back, and it goes on", not server.closed.is_set() and list(server.others.values()) == ["shell"], server.others)
            await still.close(); await back.close()
            check("windows that really go still end it at once", await asyncio.to_thread(server.closed.wait, 5))
    asyncio.run(go()); app.web.WebSocketResponse = real


def beside():
    """A window of ours that opens beside the bar asks where the bar is, and how large it can get there."""
    ask = "const where = () => { x.order({ do: 'where' }); return x.said().filter(m => m.t === 'bar at').at(-1) }; out.home = where(); x.tell(bar, 'grow', 2); out.big = where(); x.tell(bar, 'drag'); x.S.mouse = { x: 5, y: 5 }; await x.later(60); x.tell(bar, 'drop'); out.corner = where();"
    out, _ = play("beside", ask)
    inside = lambda m: m["work"]["x"] <= m["most"]["x"] and m["most"]["x"] + m["most"]["width"] <= m["work"]["x"] + m["work"]["width"] + 1 and m["work"]["y"] <= m["most"]["y"] and m["most"]["y"] + m["most"]["height"] <= m["work"]["y"] + m["work"]["height"] + 1
    check("it says how much room the bar takes with an answer in it", out.get("home", {}).get("most", {}).get("width") == 460 and out["home"]["most"]["height"] == 190 and inside(out["home"]), out)
    check("  twice that when he made it twice as big", out.get("big", {}).get("most", {}).get("width") == 920 and inside(out["big"]), out)
    check("  and always on the screen", "corner" in out and inside(out["corner"]), out)


if NODE: held_file(); crashed(); hidden(); resting(); keyboard(); board(); beside()
else: print("skip  there is no node here to run main.js in")
works_in()
stood_still()
print(f"{bad} wrong", flush=True); os._exit(bool(bad))
