"""The crew on the screen: real windows, real presses, and the real bar and overlay around them. For a guest with a desktop, never for a PC that somebody uses.

    python lab/crew_show.py film OUT.mp4 --mates 4 --theme light --secs 20       four hands work in made-up programs in Edge while "he" writes in Notepad and answers the card with the real mouse
    python lab/crew_show.py replay lab/crew_events.jsonl [--still 6.5 OUT.png]    the messages of such a film once more, at their times, into the same bar and overlay
    python lab/crew_show.py cost --mates 6                                        what it costs while all pointers move all the time, and how many pictures a second they get

What is real: the windows, the presses and letters (through the browser's own input, so nobody's mouse moves), the places, the times, crewlook.py, the bar, the panel and the overlay in Electron,
and the mouse of the one who writes. What is not: nobody thinks. What each one does next is written down here, and the pauses of a model are short ones of chance.
Beside OUT.mp4 stands OUT.jsonl with every message that went to the pages.
"""
import argparse
import asyncio
import ctypes as c
import json
import os
import random
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB.parent / "src")]
c.windll.user32.SetProcessDpiAwarenessContext(c.c_void_p(-4))
from aiohttp import WSMsgType, web                                      # noqa: E402

import crewlook                                                         # noqa: E402
import sheet                                                            # noqa: E402
import stage                                                            # noqa: E402

u = c.windll.user32
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT, SITES = 47691, 47692
# name, title, the program, and where its window stands on 1920 x 1080 with four, and with six
CREW = [("blue", "flights", "flights", (28, 26, 700, 486), (20, 20, 600, 430)), ("coral", "hotel", "stays", (752, 60, 640, 500), (640, 44, 590, 470)), ("green", "budget", "budget", (64, 536, 610, 452), (44, 474, 560, 440)),
        ("violet", "invite", "mail", (1226, 540, 640, 460), (1330, 560, 560, 440)), ("amber", "dinner", "dinner", None, (1250, 28, 560, 400)), ("teal", "calendar", "calendar", None, (640, 540, 600, 330))]
HIS = (1424, 34, 470, 470), (1500, 250, 400, 290)
SIX_HIS = (1440, 330, 460, 300)
NOTE = ("Things to raise on Thursday\r\n\r\n- who looks after the demo while we travel\r\n- Lena asked for a slot about hiring\r\n- keep Friday afternoon free, nobody listens after lunch\r\n- ask Ben about the projector, last year it had the wrong cable\r\n"
        "- the retro worked better when we wrote first and talked second\r\n- bring the printed roadmap, the big one\r\n- photos for the site while the light is good\r\n")
# (what it does now, how it is written down afterwards, press, letters)
STEPS = dict(
    flights=[("direct flights", "Only direct flights", "#direct", ""), ("cheapest first", "Sorted by price", "#cheap", ""), ("reads the times", "Read 5 flights", "", ""), ("the 19:55", "Picked Iberwing 8820", "[data-f='Iberwing 8820']", ""), ("the 07:05", "Compared TAP 531", "[data-f='TAP 531']", ""), ("the 19:55", "Back to 87 euros", "[data-f='Iberwing 8820']", "")],
    stays=[("with breakfast", "Only with breakfast", "#direct", ""), ("free to cancel", "Only free to cancel", "#cheap", ""), ("Hotel Miradouro", "Looked at Hotel Miradouro", "[data-f='Hotel Miradouro']", ""), ("compares prices", "Compared 3 places", "", ""), ("Casa do Rio", "Picked Casa do Rio", "[data-f='Casa do Rio']", ""), ("saves the list", "Saved the list", "#go", "")],
    budget=[("flights, price", "Flights: 87", "#c2_1", "87\n"), ("hotel, price", "Hotel: 94", "#c3_1", "94\n"), ("dinner, price", "Dinner: 38", "#c4_1", "38\n"), ("taxis", "Taxis: 18", "#c6_1", "18\n"), ("the total", "Read the total", "#c8_3", "")],
    mail=[("the subject", "Wrote the subject", "#subject", "Offsite in Lisbon, 14 to 16 May"), ("the text", "Wrote the text", "#text", "Hi all,\n\nwe meet in Lisbon from 14 to 16 May. We fly on Thursday evening and stay in Alfama, 12 minutes from the office.\n\nPlease tell me by Friday if you cannot come.\n\nMarta"), ("send the invite", "Asked before sending", "#go", "")],
    dinner=[("12 people", "Set 12 people", "#direct", ""), ("Mesa Nove, 19:30", "Looked at Mesa Nove", "[data-f='Mesa Nove19:30']", ""), ("reads the menu", "Read the menu", "", ""), ("Taberna, 20:15", "Picked Taberna da Vila", "[data-f='Taberna da Vila20:15']", ""), ("Taberna, 19:00", "Moved it to 19:00", "[data-f='Taberna da Vila19:00']", "")],
    calendar=[("Thursday", "Blocked Thursday", "#s2_4", "Lisbon"), ("Friday", "Blocked Friday", "#s2_5", "Workshop"), ("the flight", "Added the flight", "#s9_4", "Flight 19:55"), ("dinner", "Added dinner", "#s9_5", "Dinner 19:00")])
FOUND = dict(title="Offsite in Lisbon", columns=["Part", "Found", "Price"], rows=[["Flight", "Iberwing 8820, 19:55, direct", "87 EUR each"], ["Hotel", "Casa do Rio, Alfama, breakfast", "94 EUR a night"], ["Budget", "12 people, 2 nights", "3,184 EUR"], ["Invite", "To 12 people", "Sent"]])


class Server:
    """As much of app.py as the pages need: they come from here, and hear what is pushed."""

    def __init__(self):
        self.key, self.others, self.loop, self.log, self.t0, self.look = secrets.token_hex(8), {}, None, [], None, None
        self.windows, self.answered, self.halted, self.up, self.tests = {}, threading.Event(), set(), threading.Event(), {}
        self.yes, self.latest = None, None

    def push(self, **m):
        if self.t0 is not None and m["t"] != "shell":
            self.log.append((round(time.perf_counter() - self.t0, 3), {k: v if k != "rows" else [{a: b for a, b in r.items() if a != "thumb"} for r in v] for k, v in m.items()}))
        if m["t"] == "crew":
            self.latest = m
        if self.loop:
            asyncio.run_coroutine_threadsafe(self.send(m), self.loop)

    async def send(self, m):
        for ws, role in list(self.others.items()):
            if role == ("shell" if m["t"] == "shell" else "overlay" if m["t"] == "draw" else role if role in ("", "panel") else None):
                try:
                    await ws.send_json(m)
                except (ConnectionError, RuntimeError):
                    pass

    async def page(self, r):
        name = {"/overlay": "overlay.html", "/panel": "panel.html"}.get(r.path, "capsule.html")
        text = (LAB.parent / "src/ui" / name).read_text("utf-8")
        return web.Response(text=sheet.fonts(text) if name == "overlay.html" else text, content_type="text/html")

    async def live(self, r):
        ws, role = web.WebSocketResponse(), r.query.get("role", "")
        await ws.prepare(r)
        self.others[ws] = role
        if role == "":
            for m in (dict(t="ready", voice="none", learned=3), dict(t="key", name="Ctrl+Alt+L", write="Ctrl+Alt+K")):
                await ws.send_json(m)
        if role == "panel" and self.latest:
            await ws.send_json(self.latest)
        async for x in ws:
            if x.type == WSMsgType.TEXT:
                self.take(json.loads(x.data))
        self.others.pop(ws, None)
        return ws

    def take(self, m):
        if m["t"] == "shell up":
            self.windows = m["windows"]
            self.push(t="draw", op="here", at={o["screen"]: [o["x"], o["y"], o["w"], o["h"]] for o in self.windows["overlays"]})
            self.up.set()
        elif m["t"] == "draw ready" and self.windows:
            self.push(t="draw", op="here", at={o["screen"]: [o["x"], o["y"], o["w"], o["h"]] for o in self.windows["overlays"]})
        elif m["t"] == "answer":
            self.yes = m["yes"]
            self.answered.set()
        elif m["t"] == "crew" and m["do"] == "look":
            self.look.look(m["on"])
        elif m["t"] == "crew" and m["do"] == "stop":
            self.halted.add(m["id"])
            self.look.stop(m["id"])
        elif m["t"] == "stop":
            self.halted.add("*")
            self.look.stop()
        elif m["t"] == "test":
            self.tests[m["id"]] = m["out"]

    def ask(self, **m):
        id = secrets.token_hex(4)
        self.push(t="shell", do="test", id=id, **m)
        end = time.time() + 8
        while id not in self.tests and time.time() < end:
            time.sleep(.01)
        return self.tests.pop(id, None)

    def run(self):
        def go():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)

            async def start():
                a = web.Application()
                a.add_routes([web.get(x, self.page) for x in ("/", "/overlay", "/panel")] + [web.get("/live", self.live)])
                b = web.Application()
                photos = {f.stem: f for f in Path(r"C:\Windows\Web\Wallpaper").rglob("*.jpg")}
                b.add_routes([web.get("/app", lambda r: web.Response(text=(LAB / "crew_sites.html").read_text("utf-8"), content_type="text/html")), web.get("/photo/{n}.jpg", lambda r: web.FileResponse(photos[r.match_info["n"]]))])
                for app, port in ((a, PORT), (b, SITES)):
                    runner = web.AppRunner(app, access_log=None)
                    await runner.setup()
                    await web.TCPSite(runner, "127.0.0.1", port).start()
            self.loop.run_until_complete(start())
            self.loop.run_forever()
        threading.Thread(target=go, daemon=True).start()
        self.shell = stage.shell(PORT, self.key, tempfile.mkdtemp(prefix="crewshow"), "--test")
        assert self.up.wait(40), "the windows did not come up"


# ---- the windows
def top(title, wait=20):
    end = time.time() + wait
    while time.time() < end:
        hit = []

        def visit(h, _):
            t = c.create_unicode_buffer(200)
            u.GetWindowTextW(w.HWND(h), t, 200)
            if u.IsWindowVisible(w.HWND(h)) and title in t.value:
                hit.append(h)
            return True
        u.EnumWindows(c.WINFUNCTYPE(w.BOOL, c.c_size_t, w.LPARAM)(visit), 0)
        if hit:
            return hit[0]
        time.sleep(.1)
    raise SystemExit(f"no window called {title!r}")


def put(h, box, k):
    u.ShowWindow(w.HWND(h), 1)
    x, y, wide, high = (round(v * k) for v in box)
    u.SetWindowPos(w.HWND(h), None, x - round(7 * k), y, wide + round(14 * k), high + round(7 * k), 0x14)


def scale():
    return min(u.GetSystemMetrics(0) / 1920, u.GetSystemMetrics(1) / 1080)


class Input(c.Structure):
    class U(c.Union):
        class M(c.Structure):
            _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]

        class K(c.Structure):
            _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]
        _fields_ = [("m", M), ("k", K)]
    _fields_ = [("type", w.DWORD), ("u", U)]


class Him(threading.Thread):
    """The one whose PC it is: he writes in Notepad, looks around with the mouse, and answers the card. Everything through Windows' own input, like a keyboard and a mouse."""

    def __init__(self, server, note, k):
        super().__init__(daemon=True)
        self.s, self.note, self.k, self.over, self.moves, self.typed = server, note, k, False, 0, 0
        self.card = threading.Event()

    def key(self, ch):
        for up in (0, 2):
            i = Input(type=1)
            i.u.k = Input.U.K(vk=13 if ch == "\r" else 0, scan=0 if ch == "\r" else ord(ch), flags=up | (0 if ch == "\r" else 4))
            u.SendInput(1, c.byref(i), c.sizeof(Input))
        self.typed += 1

    def press(self):
        for f in (2, 4):
            i = Input(type=0)
            i.u.m = Input.U.M(flags=f)
            u.SendInput(1, c.byref(i), c.sizeof(Input))
            time.sleep(.07)

    def to(self, x, y):
        """As a mouse that is moved, and not as a place that is set: Windows shows no pointer for that."""
        i = Input(type=0)
        i.u.m = Input.U.M(dx=round(x * 65536 / u.GetSystemMetrics(0)) + 1, dy=round(y * 65536 / u.GetSystemMetrics(1)) + 1, flags=0x8001)
        u.SendInput(1, c.byref(i), c.sizeof(Input))

    def move(self, x, y, secs):
        p = w.POINT()
        u.GetCursorPos(c.byref(p))
        t0, a, b = time.perf_counter(), p.x, p.y
        while (t := (time.perf_counter() - t0) / secs) < 1:
            q = t * t * t * (10 - 15 * t + 6 * t * t)
            self.to(a + (x - a) * q, b + (y - b) * q + 14 * self.k * 4 * t * (1 - t))
            self.moves += 1
            time.sleep(.008)
        self.to(x, y)

    def run(self):
        r = w.RECT()
        u.GetWindowRect(w.HWND(self.note), c.byref(r))
        rng, x, y = random.Random(4), (r.left + r.right) / 2, r.bottom - 90 * self.k
        self.move(x, y, .5)
        self.press()
        text, n = NOTE.replace("\r\n", "\r"), 0
        while not self.over:
            if self.card.is_set() and not self.s.answered.is_set():
                time.sleep(1.1)                     # he reads it first
                b = self.s.ask(window="capsule", js="(()=>{const r=$('yes').getBoundingClientRect();return[screenX+r.x+r.width/2,screenY+r.y+r.height/2,devicePixelRatio]})()")
                self.move(b[0] * b[2], b[1] * b[2], .75)
                time.sleep(.15)
                self.press()
                self.s.answered.wait(3)
                self.move(x, y, .7)                 # and writes on where he was: the bar has not taken the keyboard
            elif n < len(text):
                self.key(text[n])
                n += 1
                time.sleep(rng.uniform(.035, .11) + (.25 if text[n - 1] == "\r" else 0))
                if n % 47 == 0:
                    self.move(x + rng.uniform(-120, 120) * self.k, y - rng.uniform(0, 180) * self.k, .45)
            else:
                time.sleep(.05)


# ---- the work
class Work:
    def __init__(self, server, browser, mates, k):
        self.s, self.k, self.rows, self.done = server, k, [], {}
        self.look, self.pages = server.look, {}
        for name, title, app, *_ in mates:
            self.rows.append(dict(id=f"{name}-1", name=name, title=title, state="working", n=0, of=len(STEPS[app]), says="", step="", hwnd=0))
        self.began = time.perf_counter()

    def tell(self, row, **new):
        row.update(new)
        self.look.rows(self.rows, took=1000 * (time.perf_counter() - self.began), touched=0)

    async def spot(self, page, at, hwnd):
        """Where this control is on the screen, in real pixels: from the window in which the page is painted."""
        b = await page.locator(at).bounding_box()
        kid, r = [], w.RECT()

        def visit(h, _):
            t = c.create_unicode_buffer(80)
            u.GetClassNameW(w.HWND(h), t, 80)
            if t.value == "Chrome_RenderWidgetHostHWND":
                kid.append(h)
            return True
        u.EnumChildWindows(w.HWND(hwnd), c.WINFUNCTYPE(w.BOOL, c.c_size_t, w.LPARAM)(visit), 0)
        u.GetWindowRect(w.HWND(kid[0]), c.byref(r))
        d = await page.evaluate("devicePixelRatio")
        x, y = b["x"] + min(b["width"] / 2, 60), b["y"] + b["height"] / 2
        return (x, y), (r.left + x * d, r.top + y * d)

    async def one(self, i, app, page, hwnd, rng, quick):
        row = self.rows[i]
        await asyncio.sleep(.25 + .16 * i + rng.uniform(0, .2))
        self.tell(row, hwnd=hwnd)
        n = 0
        while n < len(STEPS[app]) or quick:
            says, did, at, text = STEPS[app][n % len(STEPS[app])]
            if self.s.halted & {"*", row["id"]}:
                return
            self.tell(row, state="working", n=n % len(STEPS[app]) + 1, says=says)
            if at:
                inside, real = await self.spot(page, at, hwnd)
                self.look.point(row["id"], *real)
                await asyncio.sleep(0 if quick else rng.uniform(.38, .6))
                if at == "#go" and app == "mail":
                    self.tell(row, state="asks")
                    self.s.push(t="hold", who=crewlook.who(row), head="Send this email?", sub=["To 12 people", "Post"], body="Offsite in Lisbon, 14 to 16 May", what="Send this email", yes="Send it", no="Don't send", of=secrets.token_hex(4), final=True)
                    self.him.card.set()
                    await asyncio.to_thread(self.s.answered.wait, 25)
                    self.s.push(t="held", yes=self.s.yes)
                    if not self.s.yes:
                        self.tell(row, state="stopped")
                        return
                    self.tell(row, state="working")
                self.look.point(row["id"], *real, True)
                if self.s.halted & {"*", row["id"]}:
                    return
                await page.mouse.click(*inside)
                for ch in text:
                    if self.s.halted & {"*", row["id"]}:
                        return
                    await (page.keyboard.press("Enter") if ch == "\n" else page.keyboard.type(ch))
                    await asyncio.sleep(.016)
            self.tell(row, step=did)
            n += 1
            await asyncio.sleep(rng.uniform(.05, .2) if quick else rng.uniform(.55, 1.25))
        self.tell(row, state="checking")
        await asyncio.sleep(rng.uniform(.8, 1.3))
        self.tell(row, state="done")

    async def all(self, mates, windows, quick=False):
        self.s.push(t="job", text="Plan the offsite in Lisbon: flights, hotel, budget and the invite")
        await asyncio.sleep(.9)
        self.began = time.perf_counter()
        self.look.rows(self.rows, took=0, touched=0)
        await asyncio.gather(*(self.one(i, m[2], *windows[i], random.Random(7 + i), quick) for i, m in enumerate(mates)))
        took = 1000 * (time.perf_counter() - self.began)
        if "*" in self.s.halted:
            self.look.over(took, 0, "")
            self.s.push(t="result", status="stopped", text="Stopped. Nothing was sent.", ms=round(took))
            return
        said = "The offsite is planned: 87 euros a flight, Casa do Rio for 94 a night, and the invite went to 12 people."
        said = said if len(mates) > 1 else "The invite went to 12 people."
        self.look.over(took, 0, said, result=FOUND if len(mates) > 1 else None)
        self.s.push(t="result", status="stopped" if "*" in self.s.halted else "done", text=said, ms=round(took))


async def show(args):
    from playwright.async_api import async_playwright
    k = scale()
    server = Server()
    server.look = crewlook.Look(server.push, ours=lambda: {server.windows.get("capsule")} | {o["hwnd"] for o in server.windows.get("overlays", [])})
    dark = args.theme == "dark"
    for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
        subprocess.run(["reg", "add", r"HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "/v", name, "/t", "REG_DWORD", "/d", str(int(not dark)), "/f"], capture_output=True)
    paper = Path(r"C:\Windows\Web\Wallpaper") / ("Windows/img19.jpg" if dark else "Windows/img0.jpg")
    u.SystemParametersInfoW(20, 0, str(paper), 3)
    six = args.mates > 4
    mates = [m for m in CREW if m[4 if six else 3]][:args.mates] if args.mates > 1 else [CREW[3]]
    server.run()
    folder = tempfile.mkdtemp(prefix="crewedge")
    apps = [m for m in CREW if m[4 if six else 3]]
    for m in apps:                              # all the programs are open, also those that nobody works in
        subprocess.Popen([EDGE, f"--app=http://127.0.0.1:{SITES}/app?p={m[2]}&dark={int(dark)}", f"--user-data-dir={folder}", "--remote-debugging-port=47693", "--no-first-run", "--no-default-browser-check", "--disable-features=msEdgeWelcomePage,CalculateNativeWinOcclusion"])
        await asyncio.sleep(2.5 if m is apps[0] else .5)
    note = Path(folder) / "Offsite notes.txt"
    note.write_text("")
    subprocess.Popen(["notepad.exe", str(note)])
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:47693")
        pages = {re.search(r"p=(\w+)", x.url)[1]: x for c_ in browser.contexts for x in c_.pages if "app?p=" in x.url}
        titles = {m[2]: await pages[m[2]].title() for m in apps}
        hwnds = {a: top(t) for a, t in titles.items()}
        for m in apps:
            put(hwnds[m[2]], m[4 if six else 3], k)
        if args.left:                               # one of them works on the other monitor, on the left
            put(hwnds["stays"], (-1200 / k, 260 / k, 640, 480), k)
        h = top("Offsite notes")
        put(h, SIX_HIS if six else HIS[0], k)
        u.SetForegroundWindow(w.HWND(h))
        await asyncio.sleep(1.5)
        windows = [(pages[m[2]], hwnds[m[2]], ) for m in mates]
        work = Work(server, browser, mates, k)
        him = work.him = Him(server, h, k)
        if args.panel:
            server.push(t="shell", do="open-panel", page="crew")
            await asyncio.sleep(2)
        rec = None
        if args.out:
            size, x0, y0 = f"{u.GetSystemMetrics(0)}x{u.GetSystemMetrics(1)}", 0, 0
            if args.left:
                size, x0, y0 = f"{u.GetSystemMetrics(78)}x{u.GetSystemMetrics(79)}", u.GetSystemMetrics(76), u.GetSystemMetrics(77)
            rec = subprocess.Popen([args.ffmpeg, "-y", "-loglevel", "error", "-f", "gdigrab", "-framerate", str(args.fps), "-draw_mouse", "1", "-offset_x", str(x0), "-offset_y", str(y0), "-video_size", size, "-i", "desktop", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p", args.out], stdin=subprocess.PIPE)
            await asyncio.sleep(1.2)
        server.t0 = time.perf_counter()
        him.start()
        await asyncio.sleep(.6)
        job = asyncio.create_task(work.all(mates, windows))
        if args.stop:
            await asyncio.sleep(args.stop)
            server.take(dict(t="crew", do="stop", id=args.one) if args.one else dict(t="stop"))
        await asyncio.wait([job], timeout=args.secs)
        await asyncio.sleep(4)
        him.over = True
        if rec:
            rec.communicate(b"q", timeout=30)
            Path(args.out).with_suffix(".jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in server.log) + "\n", "utf-8")
        r = w.POINT()
        u.GetCursorPos(c.byref(r))
        print("done" if job.done() else "cut off", "messages", len(server.log), "his keys", him.typed, "his moves", him.moves, "answer", server.yes, job.exception() if job.done() else "", flush=True)


def replay(args):
    """The messages of an earlier film, at their times."""
    server = Server()
    server.look = crewlook.Look(server.push)
    server.run()
    time.sleep(2)
    stills = sorted((float(a), b) for a, b in args.still or [])
    log, t0 = [json.loads(x) for x in Path(args.events).read_text("utf-8").splitlines()], time.perf_counter()
    first = next(((at, min(r["since"] for r in m["rows"])) for at, m in log if m["t"] == "crew" and m["rows"]), (0, 0))
    shift = 1000 * (time.time() + first[0]) - first[1]              # the clocks of the lines begin when they did then

    def snap(name):
        import system
        system.picture(None, (0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1))).save(name)
    for at, m in log:
        while stills and stills[0][0] <= at:
            time.sleep(max(0, stills[0][0] - (time.perf_counter() - t0)))
            snap(stills.pop(0)[1])
        time.sleep(max(0, at - (time.perf_counter() - t0)))
        for r in m.get("rows", []):
            r["since"] += shift
        server.push(**m)
    for at, name in stills:
        time.sleep(max(0, at - (time.perf_counter() - t0)))
        snap(name)
    time.sleep(1)


def cost(args):
    """Processor time of the overlay while no pointer ever rests, by the kind of process, and how evenly its page gets its pictures. dwm is Windows putting the windows together."""
    import psutil
    server = Server()
    server.run()
    time.sleep(3)
    root, rng = psutil.Process(server.shell.pid), random.Random(3)
    wide, high = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    names, dwm = [x[0] for x in CREW][:args.mates], [p for p in psutil.process_iter(["name"]) if p.info["name"] == "dwm.exe"]

    def used():
        out = {}
        for p in (root, *root.children(recursive=True), *dwm):
            try:
                line = " ".join(p.cmdline()) if p not in dwm else "dwm"
                kind = "dwm" if line == "dwm" else "graphics" if "gpu-process" in line else "pages" if "type=renderer" in line else "other" if "utility" in line else "shell"
                out[p.pid] = kind, sum(p.cpu_times()[:2])
            except psutil.Error:
                pass
        return out

    def go(secs, moving=True):
        ends, due = time.perf_counter() + secs, dict.fromkeys(names, 0)
        while time.perf_counter() < ends:
            for n in names if moving else ():
                if time.perf_counter() >= due[n]:           # the next way begins before the last one ends
                    server.push(t="draw", k="cursor", who=n, name=n.title(), tone=crewlook.TONES[n], x=rng.randrange(wide), y=rng.randrange(high - 60), down=False, state="working", says="reads prices", away="", room=None)
                    due[n] = time.perf_counter() + rng.uniform(.38, .5)
            time.sleep(.004)

    def measure(what, moving, secs=12):
        a, t = used(), time.perf_counter()
        go(secs, moving)
        b, t, sums = used(), time.perf_counter() - t, {}
        for pid, (kind, v) in b.items():
            if pid in a:
                sums[kind] = sums.get(kind, 0) + 100 * (v - a[pid][1]) / t
        print(f"{what}, percent of one core:", {k: round(v, 1) for k, v in sums.items()}, flush=True)
    print(psutil.cpu_count(), "processors,", wide, "x", high, flush=True)
    measure("nobody at work", False)
    go(1)
    measure(f"{args.mates} pointers that never rest", True)
    server.ask(window="overlay 0", js="(()=>{window.gaps=[];let last=0;const f=t=>{if(last)gaps.push(t-last);last=t;window.raf_=requestAnimationFrame(f)};raf_=requestAnimationFrame(f);return 1})()")
    go(6)
    print("milliseconds between two pictures of the page:", server.ask(window="overlay 0", js="(()=>{cancelAnimationFrame(raf_);const g=gaps.slice(5).sort((a,b)=>a-b);return{pictures:g.length,middle:g[g.length>>1],late:g[Math.floor(.95*g.length)],over33:g.filter(x=>x>33).length}})()"), flush=True)


def end():
    for name in ("electron.exe", "msedge.exe", "notepad.exe"):
        subprocess.run(["taskkill", "/F", "/IM", name], capture_output=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("do", choices=("film", "replay", "cost"))
    a.add_argument("out", nargs="?", default="")
    a.add_argument("--mates", type=int, default=4)
    a.add_argument("--theme", default="light")
    a.add_argument("--secs", type=float, default=40)
    a.add_argument("--stop", type=float, default=0, help="after so many seconds he says stop")
    a.add_argument("--one", default="", help="and means only this one: coral-1")
    a.add_argument("--fps", type=int, default=60)
    a.add_argument("--panel", action="store_true")
    a.add_argument("--left", action="store_true", help="one of them works on a second monitor, left of the main one")
    a.add_argument("--ffmpeg", default="ffmpeg")
    a.add_argument("--still", nargs=2, action="append")
    args = a.parse_args()
    if os.environ.get("CREW_SHOW") != "guest":
        raise SystemExit("this opens windows, types and closes every Edge and Notepad: only on a machine nobody uses, with CREW_SHOW=guest")
    try:
        if args.do == "film":
            asyncio.run(show(args))
        elif args.do == "cost":
            cost(args)
        else:
            args.events = args.out
            replay(args)
    finally:
        end()
    os._exit(0)
