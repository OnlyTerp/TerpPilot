"""Four mates on a real desktop: one clipboard, one browser, new apps, and he types all the while.

    python lab/leases_real_test.py            all of it, about three minutes
    python lab/leases_real_test.py clipboard browser apps menus folder moved solo      some of it
    python lab/leases_real_test.py menus old      as it was, without a moment in front: his keys go into the menus

Only on a guest with a signed-in desktop: windows open, and the clipboard is used. Needs Cua Driver and a browser made from Chrome as the usual one.
"""
import ctypes as c
import http.server
import json
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w


import front_real_test as real
from front_real_test import OUT, u

sys.argv[0] = "guest"           # native.launch opens no address for a test, because of whoever uses the PC. Here nobody does
bad, NAMES = [], ["blue", "coral", "green", "violet"]


def check(what, good, more=""):
    print(("ok   " if good else "FAIL ") + what + (f"  {more}" if more != "" and not good else ""), flush=True)
    good or bad.append(what)


def windows(names):
    programs, at = [], {}
    for i, x in enumerate(names):
        programs.append(subprocess.Popen([sys.executable, str(real.HERE), "window", x, str(20 + 230 * i), str(20 + 60 * i)]))
        end = time.time() + 20
        while not (OUT / f"{x}.up").exists() and time.time() < end:
            time.sleep(.05)
        time.sleep(.2)
        at[x] = tuple(map(int, (OUT / f"{x}.up").read_text().split()))
    return programs, at


def text(box):
    n = u.SendMessageW(w.HWND(box), 14, 0, 0)
    b = c.create_unicode_buffer(n + 1)
    u.SendMessageW(w.HWND(box), 13, n + 1, b)
    return b.value


def close(programs, at):
    for x in at.values():
        u.PostMessageW(w.HWND(x[0]), 16, 0, 0)
    [p.wait(10) for p in programs]


def crew(jobs, wait=120):
    """name -> function. Each on its own thread, as that mate. Gives name -> what came of it."""
    import leases
    out = {}

    def go(name, job):
        from page import client
        client()
        try:
            with leases.HERE.join(name):
                out[name] = job(name)
        except Exception as e:
            out[name] = e
    all_ = [threading.Thread(target=go, args=x, daemon=True) for x in jobs.items()]
    [x.start() for x in all_]
    end = time.time() + wait
    [x.join(max(0, end - time.time())) for x in all_]
    return out | {f"{n} hangs": True for n, x in zip(jobs, all_) if x.is_alive()}


# ---- the clipboard -------------------------------------------------------------------------
def clipboard():
    import borrow
    import leases
    programs, at = windows([*NAMES, "his"])          # the last one is in front, and that is his
    own = u.RegisterClipboardFormatW("TerpPilot lab")
    his = [(13, "what he copied\0".encode("utf-16-le")), (u.RegisterClipboardFormatW("HTML Format"), b"<b>what he copied</b>\0"), (own, bytes(range(256)))]
    x = borrow.Clip()
    x.fill(his)
    before = [(n, d) for n, d in borrow.Clip().read() if n in dict(his)]

    def pastes(name):
        for i in range(25):
            with leases.HERE.step(at[name][0]), borrow.Clip() as clip:
                clip.put(f"{name} {i} ")
                time.sleep(.004 * (i % 3))
                leases.need(at[name][1])
                u.SendMessageW(w.HWND(at[name][1]), 0x302, 0, 0)
    out = crew({n: pastes for n in NAMES})
    check("nobody failed at the clipboard", not any(out.values()), out)
    check("100 pastes of four mates: each has only its own words, in their order", all(text(at[n][1]) == "".join(f"{n} {i} " for i in range(25)) for n in NAMES), {n: text(at[n][1])[:90] for n in NAMES})
    after = [(n, d) for n, d in borrow.Clip().read() if n in dict(his)]
    check("his things are on it again, every kind to the byte", before == after == [(n, d) for n, d in after] and len(after) == 3, (len(before), len(after)))

    def with_him(name):
        for i in range(10):
            with leases.HERE.step(at[name][0]), borrow.Clip() as clip:
                clip.put(f"{name} ")
                if name == "blue" and i == 5:
                    theirs = borrow.Clip()          # he copies something, by hand, in the middle of a loan
                    theirs.fill([(13, "copied meanwhile\0".encode("utf-16-le"))])
                time.sleep(.003)
    out = crew({n: with_him for n in NAMES})
    check("what he copies in the middle stays", not any(out.values()) and borrow.Clip().text() == "copied meanwhile", (out, borrow.Clip().text()))
    close(programs, at)


# ---- one browser -----------------------------------------------------------------------------
class Site(http.server.BaseHTTPRequestHandler):
    got = []

    def do_GET(self):
        n = self.path.strip("/")
        body = f"<!doctype html><title>Page {n}</title><h1>Page {n}</h1><form action='/sent'><label>Your name <input name=who></label><input type=hidden name=page value='{n}'><button>Save it</button></form>".encode()
        if n.startswith("sent"):
            Site.got.append(n)
            body = b"<!doctype html><title>Saved</title><h1>Saved</h1>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def desk():
    import desktop
    import hands
    h = hands.Hands(f"crew-{threading.get_ident()}")
    d = desktop.Desktop(h)
    d.watching = False
    return h, d


def browser():
    import desktop
    import leases
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{server.server_port}/"
    print("     the usual browser:", desktop.Desktop.browser(), flush=True)
    subprocess.Popen([desktop.Desktop.browser(), "--new-window", "--no-first-run", at + "his"])       # his own window of it
    import hands
    import native
    end = time.time() + 20
    found = []
    see = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)(lambda x, _: "Page his" in native.title(x) and found.append(x) or True)
    while time.time() < end and not found:
        time.sleep(.3)
        u.EnumWindows(see, 0)
    if found:
        pid = w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(found[0]), c.byref(pid))
        up = hands.Hands("crew-lab")
        up.call("bring_to_front", pid=pid.value, window_id=found[0])
        up.close()
        time.sleep(.5)
    his = u.GetForegroundWindow()
    check("his own browser window is in front", native.kind(his).startswith("Chrome_WidgetWin"), native.kind(his))        # closing what is there instead can be the desktop: that signs him out
    if bad:
        return
    time.sleep(3)
    steals, over = [], threading.Event()

    def looks():
        while not over.is_set():
            f = u.GetForegroundWindow()
            if f != his:
                steals.append((round(time.time() - begun, 2), f))
            time.sleep(.005)
    begun = time.time()
    threading.Thread(target=looks, daemon=True).start()

    def fills(name):
        h, d = desk()
        try:
            begun = time.time()
            page = d.go(at + name)
            print(f"      {name}: its window after {time.time() - begun:.1f} s", flush=True)
            hwnd = page.at["window_id"]
            row = next(r for r in page.read().body if r["role"] == "Edit")
            with leases.HERE.step(hwnd):
                page.set(row, f"typed by {name}")
            row = next(r for r in page.read().body if r["role"] == "Button")
            with leases.HERE.step(hwnd):
                page.click(row)
            end = time.time() + 8
            while "Saved" not in page.read().title and time.time() < end:
                time.sleep(.1)
            time.sleep(1)
            return hwnd, page.title
        finally:
            h.close()
    out = crew({n: fills for n in NAMES})
    over.set()
    good = {n: r for n, r in out.items() if isinstance(r, tuple)}
    print("     ", out, round(time.time() - begun, 1), "s")
    check("four mates on one site each have a window of their own, and none has his", len(good) == 4 and len({r[0] for r in good.values()}) == 4 and his not in [r[0] for r in good.values()], out)
    want = sorted(f"sent?who=typed+by+{n}&page={n}" for n in NAMES)
    check("each form went out once, with its own words", sorted(Site.got) == want, Site.got)
    gaps, last = [], -9
    for t, f in steals:                         # one row for each time that it was away
        gaps.append([f, t, t]) if t - last > .05 or gaps[-1][0] != f else gaps[-1].__setitem__(2, t)
        last = t
    print("      his window was away for (s):", [round(b - a, 2) for _, a, b in gaps])
    check("a new window that comes up in front of him goes behind again within half a second", all(b - a < .5 for _, a, b in gaps), gaps)
    server.shutdown()
    for r in good.values():
        u.PostMessageW(w.HWND(r[0]), 16, 0, 0)
    u.PostMessageW(w.HWND(his), 16, 0, 0)


# ---- new apps while he types -------------------------------------------------------------------
def apps():
    import hands
    programs, at = windows(["his"])
    h = hands.Hands("crew-lab")
    h.call("bring_to_front", pid=at["his"][2], window_id=at["his"][0])
    time.sleep(.5)
    job = subprocess.Popen([sys.executable, str(real.HERE), "type", "260", "12", "3"])
    time.sleep(1)

    def opens(name):
        mine, d = desk()
        try:
            out = []
            for app in ("notepad", "notepad") if name != "violet" else ("wordpad", "paint"):
                try:
                    out.append(d.open(app).at["window_id"])
                except Exception as e:
                    out.append(str(e))
            return out
        finally:
            mine.close()
    out = crew({n: opens for n in NAMES})
    print("     ", out)
    job.wait(120)
    time.sleep(.3)
    close(programs, at)
    sent = [a for a, _ in json.loads((OUT / "typed.json").read_text())]
    seen = [a for m, a, _ in json.loads((OUT / "his.json").read_text()) if m == 0x100]
    got = [x for n in NAMES for x in {x for x in out.get(n) or [] if isinstance(x, int)}]          # asked for the same app again, a mate gets the one that it has
    check("mates that start the same app each get a window of their own", len(got) == len(set(got)) and len(got) >= 4, out)
    check("he typed all the while, and every key arrived in his window", seen == sent, f"{len(seen)} of {len(sent)}")
    for x in got:
        u.PostMessageW(w.HWND(x), 16, 0, 0)
    h.close()


# ---- one alone: menus while he types ------------------------------------------------------------
def pilot():
    import hands
    import pilot as p
    h, said = hands.Hands("crew-alone"), []
    x = p.TerpPilot(h, None, lambda what, chosen: said.append(("asked", what)) or True, lambda k, **f: said.append((k, f.get("text", ""))))
    x.waited = x.focus_ms = 0
    return h, x, said, p


OWN = """Add-Type -AssemblyName PresentationFramework
$w = [Windows.Markup.XamlReader]::Parse('<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" Title="Own menu" Width="420" Height="260" ShowActivated="False"><DockPanel><Menu DockPanel.Dock="Top"><MenuItem Header="Tools"><MenuItem Header="Count it"/><MenuItem Header="Leave it"/></MenuItem></Menu><TextBox AcceptsReturn="True"/></DockPanel></Window>')
$script:n = 0
$w.Content.Children[0].Items[0].Items[0].add_Click({ $script:n++; [IO.File]::WriteAllText('FILE', "$script:n") })
$w.add_ContentRendered({ [Console]::Out.WriteLine("$([Windows.Interop.WindowInteropHelper]::new($w).Handle) $PID"); [Console]::Out.Flush() })
[void]$w.ShowDialog()
"""                                 # a menu that the program draws itself


def menus():
    """Nobody else is at work, and a step needs a menu, which opens only in front."""
    import front
    front.LAB = "old" in sys.argv
    programs, at = windows(["his"])
    file = OUT / "own.ps1"
    file.write_text(OWN.replace("FILE", str(OUT / "menu.chosen")))
    own = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", str(file)], stdout=subprocess.PIPE, text=True)
    hwnd, pid = map(int, own.stdout.readline().split())
    h, x, said, p = pilot()
    h.call("bring_to_front", pid=at["his"][2], window_id=at["his"][0])
    time.sleep(.5)
    job, worked, no = subprocess.Popen([sys.executable, str(real.HERE), "type", "300", "12", "4"]), 0, []
    time.sleep(1)
    window = p.Window(h, pid, hwnd)
    import knobs
    was, knobs.menu = knobs.menu, lambda *_: None            # the way that is left for menus which cannot be used from behind
    while job.poll() is None:
        try:
            x.told, x.pressed, x.halted = [], None, False
            window.read()
            x.act(dict(do="menu", path=["Tools", "Count it"]), window)
            worked += 1
        except Exception as e:
            no.append(str(e)[:200])
        time.sleep(.2)
    time.sleep(.5)
    own.kill()
    knobs.menu = was
    chosen = int((OUT / "menu.chosen").read_text()) if (OUT / "menu.chosen").exists() else 0
    stuck = [k for k in range(1, 255) if u.GetAsyncKeyState(k) & 0x8000]
    close(programs, at)
    sent = [a for a, _ in json.loads((OUT / "typed.json").read_text())]
    rows = json.loads((OUT / "his.json").read_text())
    seen, ups = [a for m, a, _ in rows if m == 0x100], [a for m, a, _ in rows if m == 0x101]
    import collections
    print("      ups without a down:", dict(collections.Counter(ups) - collections.Counter(seen)), "downs without an up:", dict(collections.Counter(seen) - collections.Counter(ups)))
    print(f"      {worked} menu steps done, {chosen} chosen, {len(no)} not: {sorted(set(no))[:4]}; {len(seen)} of {len(sent)} keys arrived")
    check("he typed on while menus were used, and every key arrived in his window, in order", seen == sent, f"{len(seen)} of {len(sent)}")
    check("each with its up, and none is down at the end", sorted(ups) == sorted(seen) and not stuck, (len(ups), stuck))
    check("a menu step that says it is done was done, and once", chosen >= worked > 0, (chosen, worked))
    h.close()


def explorer(folder):
    """Its window. Those of an earlier run are closed first: they can have the same name."""
    import native
    while hwnd := u.FindWindowW("CabinetWClass", None):
        u.PostMessageW(w.HWND(hwnd), 16, 0, 0)
        time.sleep(.3)
    subprocess.Popen(["explorer.exe", str(folder)])
    end = time.time() + 30
    while not ((hwnd := u.FindWindowW("CabinetWClass", None)) and folder.name in native.title(hwnd)):
        if time.time() > end:
            raise RuntimeError("Explorer did not open the folder")
        time.sleep(.3)
    pid = w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    time.sleep(2)
    return hwnd, pid.value


def folder():
    """File Explorer comes to the front for the menu of a file. Six files go into a folder by it while he types."""
    import tempfile
    from pathlib import Path

    import front
    front.LAB = "old" in sys.argv
    at_, names = Path(tempfile.mkdtemp()) / "Inbox", [f"Plan {n}.txt" for n in range(6)]
    (at_ / "Box").mkdir(parents=True)
    [(at_ / n).write_text(n) for n in names]
    hwnd, pid = explorer(at_)
    programs, at = windows(["his"])
    h, x, said, p = pilot()
    h.call("bring_to_front", pid=at["his"][2], window_id=at["his"][0])
    time.sleep(1)
    job, no, took = subprocess.Popen([sys.executable, str(real.HERE), "type", "400", "12", "6"]), [], []
    time.sleep(1)
    window = p.Window(h, pid, hwnd)

    def step(label, entry):
        """Until it is done, as a brain would go on that is told what came of it."""
        begun = time.time()
        while time.time() < begun + 40:
            try:
                x.told, x.pressed, x.halted = [], None, False
                window.read()
                row = next((i for i, r in window.rows.items() if (r.get("label") or "").casefold() in (label.casefold(), label.casefold().removesuffix(".txt")) and r["role"] in ("ListItem", "DataItem")), None)
                if row is None:
                    raise ValueError(f"no row {label}: {[(r['role'], r.get('label')) for r in window.rows.values()][:60]}")
                x.act(dict(do="menu", id=row, path=[entry]), window)
                took.append(round(time.time() - begun, 1))
                return
            except Exception as e:
                no.append(str(e)[:160] if "no row" not in str(e) else str(e)[:900])
                time.sleep(.3)
    import borrow
    board, over, wrong, away, start = borrow.Clip(), threading.Event(), [], [], time.time()
    board.fill([(13, "what he copied\0".encode("utf-16-le"))])

    def looks():
        """Would his Ctrl+V work now?"""
        while not over.wait(.01):
            try:
                wrong.append(borrow.Clip().text() != "what he copied")
                away.append(round(time.time() - start, 2)) if wrong[-1] else None
            except Exception:
                pass                            # somebody has it open just now
    watcher = threading.Thread(target=looks)
    hasattr(x, "files") and x.files.begin()
    watcher.start()
    for n in names:
        step(n, "Cut")
        step("Box", "Paste")
        end = time.time() + 3
        while (at_ / n).exists() and time.time() < end:
            time.sleep(.1)
    over.set()
    watcher.join()
    print(f"      his copied words were not on the clipboard in {sum(wrong)} of {len(wrong)} looks: {away}"[:1500])
    check("what he copied can be pasted nearly all the time, and is there at the end", sum(wrong) < .15 * len(wrong) and borrow.Clip().text() == "what he copied", (sum(wrong), len(wrong)))
    if hasattr(x, "files"):
        step("Box", "Copy")
        x.files.end(True)
        check("a copy that was pasted nowhere is on the clipboard when the job is done", str(at_ / "Box") in next((d.decode("utf-16-le", "replace") for n, d in borrow.Clip().read() if n == 15), ""))
    before = job.poll() is None
    job.wait(120)
    time.sleep(.5)
    stuck = [k for k in range(1, 255) if u.GetAsyncKeyState(k) & 0x8000]
    close(programs, at)
    sent = [a for a, _ in json.loads((OUT / "typed.json").read_text())]
    rows = json.loads((OUT / "his.json").read_text())
    seen, ups = [a for m, a, _ in rows if m == 0x100], [a for m, a, _ in rows if m == 0x101]
    print(f"      in the folder: {sorted(y.name for y in (at_ / 'Box').iterdir())}, steps took {took}, he typed to the end: {before}, not at once: {no[:5]} ({len(no)}); {len(seen)} of {len(sent)} keys arrived")
    check("he typed on while files were moved in Explorer, and every key arrived in his window, in order", seen == sent, f"{len(seen)} of {len(sent)}")
    check("each with its up, and none is down at the end", sorted(ups) == sorted(seen) and not stuck, (len(ups), stuck))
    check("the files are in the folder", sorted(y.name for y in (at_ / "Box").iterdir()) == names, list(at_.iterdir()))
    u.PostMessageW(w.HWND(hwnd), 16, 0, 0)
    h.close()


def moved():
    """500 files are cut and pasted in Explorer while he copies a text, a picture or files at any moment, and pastes at any moment: what he gets is always his."""
    import random
    import tempfile
    from pathlib import Path

    import borrow
    import moves
    inbox = Path(tempfile.mkdtemp()) / "Moves"
    box, names = inbox / "Box", [f"Plan {n:02}.txt" for n in range(6)]             # so few that none lies below the edge of the window
    box.mkdir(parents=True)
    [(inbox / n).write_text(n) for n in names]
    hwnd, pid = explorer(inbox)
    h, x, said, p = pilot()
    window, over = p.Window(h, pid, hwnd), threading.Event()
    drop = lambda *paths: (20).to_bytes(4, "little") + bytes(12) + b"\1\0\0\0" + ("\0".join(paths) + "\0\0").encode("utf-16-le")
    dib = (40).to_bytes(4, "little") + (2).to_bytes(4, "little") + (2).to_bytes(4, "little") + b"\1\0\x18\0" + bytes(24) + bytes(range(16))

    def he(book):
        """copies, and pastes a while later, sometimes twice"""
        r, mine = random.Random(7), borrow.Clip()
        while not over.is_set():
            sort = r.choice(("text", "picture", "files"))
            things = {"text": [(13, f"his {r.random()}\0".encode("utf-16-le"))], "picture": [(8, dib + bytes(r.choices(range(256), k=4)))], "files": [(15, drop(f"C:\\his\\{r.random()}.txt"))]}[sort]
            while True:
                try:
                    mine.fill(things)
                    break
                except Exception:
                    time.sleep(.002)
            for _ in range(r.choice((1, 1, 2, 3))):
                if over.wait(r.uniform(.02, 1.4)):
                    return
                while True:
                    try:
                        got = dict(borrow.Clip().read())
                        break
                    except Exception:
                        time.sleep(.002)
                book.append((sort, all(got.get(n, b"")[:len(d)] == d for n, d in things)))

    def act(label, entry):
        end, row = time.time() + 5, None
        while row is None and time.time() < end:            # the file was put back by this test a moment ago, and Explorer has to notice
            window.read()
            row = next((i for i, r in window.rows.items() if (r.get("label") or "").casefold() in (label.casefold(), label.casefold().removesuffix(".txt")) and r["role"] in ("ListItem", "DataItem")), None)
        x.told, x.pressed, x.halted = [], None, False
        x.act(dict(do="menu", id=row, path=[entry]), window, (window.rows[row]["role"], window.rows[row].get("label")))

    words = moves.WORDS
    for how, n in (("without the clipboard", int(next((a[6:] for a in sys.argv if a.startswith("moves=")), 500))), ("cut by a name that is not known", 100)):
        moves.WORDS = words if how.startswith("without") else dict(words, cut=set())
        over.clear()
        book, no, done, begun = [], [], 0, time.time()
        x.files.begin()
        him = threading.Thread(target=he, args=(book,))
        him.start()
        for i in range(n):
            name = names[i % len(names)]
            try:
                act(name, "Cut")
                act("Box", "Paste")
                end = time.time() + 3
                while not (box / name).exists() and time.time() < end:
                    time.sleep(.01)
                done += (box / name).exists() and not (inbox / name).exists()
            except Exception as e:
                no.append(repr(e)[:200])
            if (box / name).exists():
                os.replace(box / name, inbox / name)
                time.sleep(.15)
        over.set()
        him.join()
        print(f"      {how}: {done} of {n} moved in {time.time() - begun:.0f} s, not: {sorted(set(no))[:4]} ({len(no)}); he pasted {len(book)} times, {sum(not g for _, g in book)} of them were not his: {sorted({s for s, g in book if not g})}")
        check("every file was moved", done == n, (done, no[:3]))
        if how.startswith("without"):
            check("what he pastes is always what he copied", book and all(g for _, g in book), sum(not g for _, g in book))
    moves.WORDS = words
    (box / names[1]).write_text("another one")
    act(names[1], "Cut")
    try:
        act("Box", "Paste")
        check("a file of that name is there: nothing is replaced, and it is said", False)
    except Exception as e:
        check("a file of that name is there: nothing is replaced, and it is said", "already" in str(e) and (box / names[1]).read_text() == "another one" and (inbox / names[1]).exists(), e)
    x.files.begin()
    act(names[0], "Cut")
    act("Box", "Paste")
    there = (box / names[0]).exists()
    try:
        x.told, x.pressed, x.halted = [], None, False
        x.act(dict(do="key", keys="ctrl+z"), window)
    except Exception as e:
        print("      undo:", repr(e)[:200])
    end = time.time() + 5
    while not (inbox / names[0]).exists() and time.time() < end:
        time.sleep(.05)
    check("Explorer's own Undo takes a move back", there and (inbox / names[0]).exists(), (there, os.listdir(box)))
    u.PostMessageW(w.HWND(hwnd), 16, 0, 0)
    h.close()


# ---- a program that takes only real keys ------------------------------------------------------------
def solo():
    """lab/arena/apps/solo.ps1: a text set from outside is thrown out again. Then it is typed in a moment in front, or nothing is asked and nothing pressed."""
    import front
    front.LAB = "old" in sys.argv
    app, log = real.HERE.parent / "arena" / "apps" / "solo.ps1", OUT / "solo.jsonl"
    programs, at = windows(["his"])
    run = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", str(app), "--log", str(log)], stdout=subprocess.PIPE, stdin=subprocess.PIPE, text=True)
    it = json.loads(run.stdout.readline())
    h, x, said, p = pilot()
    h.call("bring_to_front", pid=at["his"][2], window_id=at["his"][0])
    time.sleep(1)
    window = p.Window(h, it["pid"], it["hwnd"])

    def row(label):
        return next((i, r) for i, r in window.read().rows.items() if r.get("label") == label and r["role"] in ("Edit", "Button"))

    def step(**what):
        x.told, x.pressed, x.halted = [], None, False
        try:
            x.act(what, window)
            return "done"
        except Exception as e:
            return f"{type(e).__name__}: {e}"
    say = "Key 12 is back at the desk."
    said.clear()
    got = step(do="set", id=row("Note")[0], value=say)
    stands = row("Note")[1].get("value")
    print("      set:", got[:200], "| stands there:", repr(stands), "| said:", said)
    check("the text stands in a box that takes only real keys", stands == say, stands)
    check("and his window is in front again", u.GetForegroundWindow() == at["his"][0])
    import deaf
    said.clear()
    fill, deaf.fill = deaf.fill, lambda *a: dict(ok=False, text="the user is typing, so nothing was sent", data={}, ms=0, image=None)
    got = step(do="set", id=row("Note")[0], value="something else")
    deaf.fill = fill
    check("when it cannot be typed the step says so", got != "done", got)
    said.clear()
    got = step(do="click", id=row("Submit")[0])
    print("      press:", got[:300], "| said:", said)
    check("and he is not asked about sending what is not there", not [s for s in said if s[0] == "asked"] and "does not have the text" in got, (got, said))
    u.PostMessageW(w.HWND(it["hwnd"]), 16, 0, 0)
    close(programs, at)
    h.close()
    run.kill()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for x in OUT.iterdir():
        x.unlink()
    for f in (clipboard, browser, apps, menus, folder, moved, solo):
        if not [x for x in sys.argv[1:] if x != "old" and "=" not in x] or f.__name__ in sys.argv[1:]:
            print(f.__name__, flush=True)
            for x in OUT.glob("*.up"):
                x.unlink()
            f()
    print(f"{len(bad)} failed" if bad else "all good")
    os._exit(bool(bad))
