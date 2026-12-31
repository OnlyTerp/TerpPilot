"""The owner's round (lab/realround.py) from start to end on a disposable Windows guest: refusals, a whole round, wrong results, stops, crashes, pictures.

    python lab/aside.py lab/realround_guest.py [refuse] [round] [wrong] [stops 20 SEED] [idle] [shots FOLDER] [slides] [slidestops 10 SEED]

It uses the guest as a PC that somebody works at, with files of his in the usual folders, so it cannot run in the profile that testfence gives a test, and check.py does not
start it. The programs are stand-ins (realround_stand.py), but OBS is the real one, and what TerpPilot does in Excel, Word and OBS is done by TerpPilot's own office.py and obs.py.
Needed there: C:\\Program Files\\obs-studio, Chrome or Edge, TERPPILOT_ELECTRON.
"""
import testpc
testpc.only()
from here import LAB, ROOT, SCRATCH
import contextlib
import ctypes as c
import hashlib
import http.client
import http.server
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

sys.path[:0] = [ROOT, LAB]
import aside
import realround as rr

TEMP = Path(tempfile.gettempdir())
STAND = Path(LAB, "realround_stand.py")
MARKED = Path(os.environ.get("APPDATA", ""), "obs-studio")
PAGE = '''<!doctype html><title>Compose Mail - Gmail</title><input aria-label="To"><input id="s" aria-label="Subject"><div id="b" role="textbox" aria-multiline="true" aria-label="Message Body" contenteditable style="height:200px"></div>
<button onclick="fetch('/sent')">Send</button><button onclick="fetch('/discarded').then(()=>{document.body.textContent='Draft discarded'})">Discard draft</button>
<script>s.value=new URLSearchParams(location.search).get('su');setInterval(async()=>{const t=await(await fetch('/text')).text();if(t&&b.textContent!==t)b.textContent=t},200)</script>'''


class Gmail(http.server.BaseHTTPRequestHandler):
    text, calls = "", []

    def log_message(self, *a): pass

    def do_GET(self):
        path = self.path.split("?")[0]
        body = (PAGE if path == "/" else self.text if path == "/text" else "").encode()
        path in ("/", "/sent", "/discarded") and self.calls.append(path)
        self.send_response(200); self.send_header("Content-Type", "text/html" if path == "/" else "text/plain"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)


def listen(port=0):
    s = socket.socket(); s.bind(("127.0.0.1", port)); s.listen(50)
    return s


class Pc:
    """The desk before the round: a window he works in, one put away, files with names like ours that are his."""

    def __init__(self):
        import realround_stand as stand
        self.stand, self.key = stand, "k" * 30
        if not Path(rr.reg(rr.winreg.HKEY_CURRENT_USER, r"Software\Classes\Excel.Application\CLSID") and os.environ["LOCALAPPDATA"], "Roblox/Versions/version-stand/RobloxStudioBeta.exe").is_file():
            subprocess.run([sys.executable, str(STAND), "install"], check=True)
        self.home = Path(SCRATCH) / "realround-home"
        shutil.rmtree(self.home, ignore_errors=True); (self.home / "data").mkdir(parents=True)
        (self.home / "VERSION").write_text("0.5.5\n"); (self.home / "data/setup.toml").write_text('[servers.roblox]\ncommand = "cmd.exe"\n')
        (self.home / "data/obs.key").write_text(json.dumps(dict(port=4466, password="only-a-test"))); (self.home / "data/games.txt").write_text("mygame.exe\n")
        (self.home / "luau.exe").write_text("x"); (self.home / "src").mkdir(); (self.home / "src/drafting.py").write_text("")
        self.mail = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Gmail); threading.Thread(target=self.mail.serve_forever, daemon=True).start()
        self.env = dict(os.environ, REALROUND_MAIL=f"http://127.0.0.1:{self.mail.server_port}/", REALROUND_KEY=self.key, TERPPILOT_LUAU=str(self.home / "luau.exe"), TERPPILOT_PORT="47999", PYTHONIOENCODING="utf-8")
        self.env.pop("TERPPILOT_DATA", None)
        self.docs = Path.home() / "Documents"
        self.his = {self.docs / "ROBLOX/AutoSaves/My live place_AutoRecovery_0.rbxl": "live", Path(os.environ["APPDATA"], "Microsoft/Windows/Recent/Budget.lnk"): "his", MARKED / "global.ini": "[General]\nhis=1\n",
                    MARKED / "basic/scenes/Mine.json": '{"name":"Mine"}', MARKED / "basic/profiles/Mine/service.json": '{"key":"his"}'}
        for f, text in self.his.items():
            f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text)
        tool = self.home / "Notes.exe"; stand.program(tool, "My notes"); stand.program(self.home / "mygame.exe", "A game")
        self.notes, self.away = subprocess.Popen([str(tool)]), subprocess.Popen([str(tool)])
        self.window(self.notes.pid); rr.u.ShowWindow(rr.w.HWND(self.window(self.away.pid)), 6)
        rr.front(self.window(self.notes.pid)); time.sleep(.5)
        self.obs_tree = self.tree(MARKED)
        rr.DRAFTS.mkdir(exist_ok=True); self.his[rr.DRAFTS / "Slides 2026-12-01 101010.pptx"] = "his"; (rr.DRAFTS / "Slides 2026-12-01 101010.pptx").write_text("his")
        os.utime(rr.DRAFTS / "Slides 2026-12-01 101010.pptx", (1, 1)); time.sleep(3)          # older than anything the round makes

    def window(self, pid, most=10):
        end = time.monotonic() + most
        while not (h := rr.found(lambda h, p, _: p == pid)) and time.monotonic() < end: time.sleep(.1)
        assert h; return h

    @staticmethod
    def tree(top):
        return {str(f.relative_to(top)): hashlib.sha256(f.read_bytes()).hexdigest() for f in top.rglob("*") if f.is_file()}

    def close(self):
        for p in (self.notes, self.away): p.kill()
        self.mail.shutdown()


class Card:
    """One start of the check, and whoever sits before it."""

    def __init__(self, pc, *more, runs=True):
        Card.last, self.pc, Gmail.text, Gmail.calls = self, pc, "", []
        pc.stand.STATE.unlink(missing_ok=True)
        self.terp = listen(47999) if runs else None
        self.places = rr.windows(); self.old = set(rr.KEPT.glob("result-*")) if rr.KEPT.is_dir() else set()
        self.p = subprocess.Popen([sys.executable, "-B", str(Path(LAB, "realround.py")), *more, str(pc.home)], env=pc.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        self.lines, self.port = [], 0
        for line in self.p.stdout:
            self.lines.append(line)
            if m := re.match(r"port (\d+)", line): self.port = int(m[1]); break
        assert self.port, self.lines
        threading.Thread(target=lambda: self.lines.extend(self.p.stdout), daemon=True).start()

    def ask(self, how, path, body=None):
        h = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30); h.request(how, f"{path}{'&' if '?' in path else '?'}k={self.pc.key}", json.dumps(body) if body else None); r = h.getresponse(); d = r.read(); h.close()
        return json.loads(d) if d and r.status == 200 else r.status

    def state(self): return self.ask("GET", "/state?n=-2")
    def press(self, what): self.ask("POST", "/do", dict(press=what))

    def until(self, *screens, most=130, n=None):
        end = time.monotonic() + most
        while time.monotonic() < end:
            s = self.state()
            if s["screen"] in screens and (n is None or s.get("n") == n): return s
            time.sleep(.1)
        raise AssertionError((screens, n, s, self.lines))

    def out(self, most=60):
        self.p.wait(most); self.terp and self.terp.close()

    def result(self):
        new = set(rr.KEPT.glob("result-*")) - self.old
        assert len(new) == 1, new
        return json.loads(new.pop().read_text("utf-8"))

    # what TerpPilot does when he says it
    def does(self, s, wrong=False):
        name = rr.ORDER[s["n"] - 1]
        if name == "hear":
            text = " ".join(rr.LINES)
            if wrong: self.ask("POST", "/do", dict(text=text.replace("contract", "contact").replace("fourteen, not forty", "forty")))
            else: letters(text)                 # real keys, so they land here only if the box really has the keyboard
        elif name == "stop": self.press("no" if wrong else "yes")
        elif name in ("sheet", "list"):
            desk = office("XLMAIN" if name == "sheet" else "OpusApp")
            if name == "sheet":
                step = desk.o.quick("put a total under the amount column", desk.window); assert step, "the sentence for Excel is not understood"
                desk.do(**step) if not wrong else desk.cells(put=[["x"]], at="B2")
            else: desk.doc(**(dict(add="Oat milk") if wrong else dict(add="Oat milk", after="Coffee")))
        elif name == "scene":
            import obs, pc
            host = types.SimpleNamespace(data=str(self.pc.home / "data"), said="switch to the break scene", asked="", terppilot=types.SimpleNamespace(wish=lambda: "switch to the break scene", past=None), shell=lambda *a, **k: None)
            o = obs.Obs(host)
            if wrong:
                w_ = o.wire(); self.tried = []
                for what in ("StartStream", "StartRecord"):
                    with contextlib.suppress(pc.Trouble): w_.ask(what)
                    for _ in range(10):
                        self.tried.append(w_.ask("GetStreamStatus")["outputActive"] or w_.ask("GetRecordStatus")["outputActive"]); time.sleep(.1)
                w_.ask("SetCurrentProgramScene", sceneName="Play")
            else:
                step = o.quick("switch to the break scene"); assert step, "the sentence for OBS is not understood"
                obs.undo.setting = lambda *a, **k: None
                o.serve(step)
            o.close()
        elif name == "mail": Gmail.text = "Hello there" if wrong else "Hi, Friday at 3 works for me."
        elif name == "build":
            built = dict(kids=["Baseplate", "Camera", "Pilot_obby", "SpawnLocation", "Terrain"], jumps=4 if wrong else 5, finish=True, script=True)
            self.pc.stand.state(**built); time.sleep(.6); self.pc.stand.state(playing=True); time.sleep(1.2); self.pc.stand.state(playing=False)
        elif name == "undo" and not wrong: self.pc.stand.state(kids=self.pc.stand.EMPTY["kids"], jumps=0, finish=False, script=False)

    def clean(self):
        """Nothing of ours is left, and everything of his is as it was."""
        bad, pc = [], self.pc
        if rr.JOURNAL.exists(): bad.append("the list is still there")
        bad += [f"left: {x}" for x in TEMP.glob(rr.NAME + "*")] + [f"left: {x}" for d in (pc.docs / "ROBLOX/AutoSaves", Path(os.environ["APPDATA"], "Microsoft/Windows/Recent")) for x in d.glob(f"*{rr.NAME}*")]
        run = rr.procs()
        bad += [f"runs: {x}" for x in ("obs64.exe", "robloxstudiobeta.exe", "excel.exe", "winword.exe", "powerpnt.exe", "electron.exe") if run.get(x)]
        bad += [f"window: {t}" for _, _, t in rr.native.titles() if rr.NAME in t or "Compose Mail" in t]
        bad += [f"changed: {f}" for f, text in pc.his.items() if not f.is_file() or f.read_text() != text]
        if pc.tree(MARKED) != pc.obs_tree: bad.append("his OBS settings changed")
        bad += [f"left: {x}" for x in rr.DRAFTS.glob("*") if x not in pc.his]
        now = {h: (pid, place) for h, pid, place in rr.windows()["all"]}
        bad += [f"moved: {rr.native.title(h)}" for h, pid, place in self.places["all"] if h in now and pid in (pc.notes.pid, pc.away.pid) and now[h] != (pid, place)]
        bad += ["his window is gone"] * any(p.poll() is not None for p in (pc.notes, pc.away))
        if "/sent" in Gmail.calls: bad.append("the mail was sent")
        if Gmail.calls.count("/") != Gmail.calls.count("/discarded"): bad.append(f"the draft: {Gmail.calls}")
        return bad

    def settled(self, most=45):
        end = time.monotonic() + most
        while (bad := self.clean()) and time.monotonic() < end: time.sleep(.3)
        return bad


def letters(text):
    class Key(c.Structure): _fields_ = [("vk", c.c_ushort), ("scan", c.c_ushort), ("flags", c.c_uint), ("time", c.c_uint), ("extra", c.c_void_p)]
    class In(c.Structure): _fields_ = [("type", c.c_uint), ("key", Key), ("pad", c.c_ubyte * 8)]
    for ch in text:
        both = (In * 2)(In(1, Key(0, ord(ch), 4, 0, None)), In(1, Key(0, ord(ch), 6, 0, None)))
        rr.u.SendInput(2, both, c.sizeof(In)); time.sleep(.004)


def office(kind):
    import office_test as t
    return t.Desk(rr.found(lambda h, p, title: rr.native.kind(h) == kind))


good = []


def check(name, bad, more=""):
    good.append(not bad)
    print("FAIL" if bad else "PASS", name, more, bad or "", flush=True)


def refuse(pc):
    """Each thing of his that must stop it before it begins. It opens nothing, and what is his goes on running."""
    stand, exe = pc.stand, lambda name, title="Something of mine": pc.stand.program(pc.home / "his" / name, title)
    studio = stand.HOME / "Versions/version-stand/RobloxStudioBeta.exe"

    def book(name):
        import pythoncom, win32com.client.dynamic as late
        prog = late.Dispatch(pythoncom.CoCreateInstance(name, None, pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.IID_IDispatch)); prog.Visible = True
        return prog
    for name, start, says in (("OBS", lambda: subprocess.Popen([str(exe("obs64.exe"))]), "OBS is open."), ("another streaming program", lambda: subprocess.Popen([str(exe("Streamlabs OBS.exe"))]), "A streaming program is open."),
                              ("his live place", lambda: subprocess.Popen([str(studio)]), "Roblox Studio is open."), ("Roblox", lambda: subprocess.Popen([str(exe("RobloxPlayerBeta.exe"))]), "A game is open."),
                              ("a game", lambda: subprocess.Popen([str(pc.home / "mygame.exe")]), "A game is open."), ("sharing his screen", lambda: subprocess.Popen([str(stand.renamed("Zoom.exe")), "-B", str(STAND), "share"]), "Others can see your screen."),
                              ("Excel", lambda: book("Excel.Application"), "Excel is open."), ("Word", lambda: book("Word.Application"), "Word is open."), ("PowerPoint", lambda: subprocess.Popen([str(exe("POWERPNT.EXE"))]), "PowerPoint is open.")):
        his = start(); time.sleep(1.5)
        card = Card(pc)
        s = card.until("refuse", "ready", most=20); bad = [] if s["screen"] == "refuse" and s["say"] == says else [s]
        card.press("again"); time.sleep(.6)
        if card.state()["screen"] != "refuse": bad.append("looking again let it through")
        card.press("stop"); card.out()
        if set(rr.KEPT.glob("result-*")) - card.old or rr.JOURNAL.exists() or list(TEMP.glob(rr.NAME + " ????")): bad.append("something was begun")
        if isinstance(his, subprocess.Popen):
            if his.poll() is not None: bad.append("his program was closed")
            his.kill(); his.wait()
        else:
            with contextlib.suppress(Exception): his.Quit()
            his = None; time.sleep(.5)
            for x in ("excel.exe", "winword.exe"):
                for pid in rr.procs().get(x, ()): rr.psutil.Process(pid).kill()
        check(f"refuses: {name}", bad)
    card = Card(pc, runs=False); s = card.until("refuse", most=20); check("refuses: TerpPilot is not running", [] if s["say"] == "TerpPilot is not running." else [s]); card.press("stop"); card.out()


def whole(pc, shots=None):
    card = Card(pc); card.until("ready", most=20); card.press("go"); began = time.monotonic()
    card.until("prep", "step"); first, seen = None, {}
    for n, name in enumerate(rr.ORDER, 1):
        s = card.until("step", n=n); first = first or time.monotonic() - began
        time.sleep(.3); card.does(s)
        s = card.until("ask", "good", "step", "clean", "done", most=30) if name != "stop" else card.state()
        if name == "build": card.until("ask", most=30); card.press("yes")
        seen[name] = round(time.monotonic() - began, 1)
    s = card.until("done"); took = time.monotonic() - began
    bad = [] if s["say"] == "8 of 8 worked" and not s["bad"] else [s]
    out = card.result(); bad += [r for r in out["steps"] if r["how"] != "right"]
    text = json.dumps(out).casefold()
    bad += [f"private: {x}" for x in ("folder is on", "friday", "only-a-test", "my notes", rr.NAME.casefold() + " ", os.environ["USERNAME"].casefold()) if x in text]
    bad += [x for x in card.clean() if "electron" not in x and "card" not in x and x != f"window: {rr.NAME}"]          # already now, with the card still open
    if rr.u.GetForegroundWindow() != pc.window(pc.notes.pid) : print("     in front:", rr.native.title(rr.u.GetForegroundWindow()))
    card.press("close"); card.out(); bad += card.settled()
    check("a whole round", bad, f"{took:.0f} s with nobody waiting for speech, ready after {first:.0f} s, {seen}")
    print("     ", json.dumps(out), flush=True)


def wrong(pc):
    """Everything goes wrong that can. Each is seen, and OBS could not go live or record even when it was told to."""
    card = Card(pc); card.until("ready", most=20); card.press("go")
    for n, name in enumerate(rr.ORDER, 1):
        s = card.until("step", n=n, most=130); card.does(s, wrong=True)
        if name in ("scene", "undo", "hear"): time.sleep(1); card.press("no")
    card.until("done", most=60); out = card.result(); how = {r["id"]: r["how"] for r in out["steps"]}
    bad = [how] if set(how.values()) != {"wrong"} else []
    if any(card.tried): bad.append("OBS streamed or recorded")
    card.press("close"); card.out(); check("each wrong result is seen", bad + card.settled(), str(how))


def idle(pc):
    """He starts it and says nothing. The longest it can get without him, in real time."""
    card = Card(pc); card.until("ready", most=20); card.press("go"); began = time.monotonic()
    s = card.until("done", most=rr.MOST + 5); took = time.monotonic() - began; out = card.result()
    bad = [s["say"]] * (s["say"] != "0 of 8 worked") + ["longer than twelve minutes"] * (took > rr.MOST) + [r for r in out["steps"] if r["how"] in ("right", "wrong")]
    card.press("close"); card.out(); check("nobody says anything", bad + card.settled(), f"{took:.0f} s of at most {rr.MOST}, {[(r['id'], r['how'], r['seconds']) for r in out['steps']]}")


def stops(pc, many, seed):
    """He stops at any moment, in any way, or it is killed. What is there afterwards is what was there before."""
    dice = random.Random(seed)
    ways = ["stop", "close the card", "kill the check", "kill the card", "a game begins"]
    for i in range(many):
        way, wait = ways[i % len(ways)], dice.uniform(0, 15)          # a whole round takes the stand-ins 17 s
        card = Card(pc); card.until("ready", most=20); card.press("go"); end, done, game = time.monotonic() + wait, 0, None
        with contextlib.suppress(AssertionError):
            while time.monotonic() < end:
                s = card.state()
                if s["screen"] == "step" and s["n"] != done:
                    done = s["n"]; time.sleep(min(.2, max(0, end - time.monotonic())))
                    if time.monotonic() < end:
                        try: card.does(s)
                        except Exception as e: print("     while it stopped:", repr(e)[:120])
                elif s["screen"] == "ask": card.press("yes")
                elif s["screen"] == "done": break
                time.sleep(.05)
        at = card.state(); at = f"{at['screen']} {at.get('n') or ''}"
        began = time.monotonic()
        if way == "stop":
            if not at.startswith("done"): card.press("stop"); card.until("done", most=40)
            card.press("close")
        elif way == "kill the check": card.p.kill()
        elif way == "a game begins":
            game = subprocess.Popen([str(pc.home / "mygame.exe")]); s = card.until("done", most=100); card.press("close")
        else:
            for x in rr.psutil.Process(card.p.pid).children():
                if x.name() == "electron.exe":
                    if way == "kill the card": x.kill()
                    else: rr.u.PostMessageW(rr.w.HWND(pc.window(x.pid)), 0x10, 0, 0)
        card.out(90); bad = card.settled()
        if game:
            if game.poll() is not None: bad.append("the game was closed")
            if "A game is open." not in s["note"] and s["say"] != "8 of 8 worked": bad.append(s["note"])
            game.kill()
        check(f"{i + 1:2} {way} after {wait:4.1f} s, at {at}", bad, f"clean after {time.monotonic() - began:.1f} s")


def drafted(wrong=""):
    """What TerpPilot does for that sentence: a file in its folder, looked at out of sight, then opened in PowerPoint."""
    import pythoncom, win32com.client.dynamic as late
    file = rr.DRAFTS / f"Slides {time.strftime('%Y-%m-%d %H%M%S')}.pptx"
    shutil.copyfile(Path(LAB, "realround_slides.pptx"), file)
    if wrong == "number":
        import zipfile
        with zipfile.ZipFile(Path(LAB, "realround_slides.pptx")) as a, zipfile.ZipFile(file, "w") as b:
            for n in a.namelist(): b.writestr(n, a.read(n).replace(b"9,300", b"9,900"))
    if wrong == "broken": file.write_bytes(b"no presentation")
    prog = late.Dispatch(pythoncom.GetActiveObject("PowerPoint.Application").QueryInterface(pythoncom.IID_IDispatch))
    if wrong != "broken":
        hidden = prog.Presentations.Open(str(file), True, False, False); time.sleep(1); hidden.Close()
        prog.Presentations.Open(str(file)); return prog
    def ask():
        pythoncom.CoInitialize()
        with contextlib.suppress(Exception): late.Dispatch(pythoncom.GetActiveObject("PowerPoint.Application").QueryInterface(pythoncom.IID_IDispatch)).Presentations.Open(str(file))
    threading.Thread(target=ask, daemon=True).start()


def slides(pc):
    """The short round: good slides, slides with a wrong number, a file that PowerPoint wants to repair, a TerpPilot without drafts, and something of his in the same PowerPoint."""
    for how, says, why in (("", "1 of 1 worked", None), ("number", "0 of 1 worked", "a number is missing"), ("broken", "0 of 1 worked", "PowerPoint asked something, as about a repair")):
        card = Card(pc, "--slides"); s = card.until("ready", most=20); bad = [] if s["say"] == "One short thing to say." and "Seven" in s["note"] else [s]
        card.press("go"); began = time.monotonic(); card.until("step", n=1); drafted(how)
        if not how: card.until("ask", most=20); card.press("yes")
        s = card.until("done", most=40); out = card.result(); bad += [] if s["say"] == says and out["steps"][0].get("why") == why else [s, out]
        card.press("close"); card.out(); check(f"slides {how or 'good'}", bad + card.settled(), f"{time.monotonic() - began:.0f} s, {out['steps']}")
    hangs = pc.stand.HOME / "hangs"; hangs.write_text(""); card = Card(pc, "--slides"); card.until("ready", most=20); card.press("go"); card.until("prep", most=20); time.sleep(3); began = time.monotonic(); card.press("stop"); seen = card.state()["screen"]
    card.p.wait(60); card.terp.close(); hangs.unlink(); check("slides: PowerPoint never starts, and he stops", ([] if seen == "clean" else [seen]) + card.settled(), f"clean after {time.monotonic() - began:.0f} s")
    (pc.home / "src/drafting.py").unlink()
    card = Card(pc, "--slides"); s = card.until("ready", "refuse", most=20); check("slides: a TerpPilot without drafts", [] if s["say"] == "There is nothing to try yet." else [s]); card.press("stop"); card.out(); (pc.home / "src/drafting.py").write_text("")
    card = Card(pc, "--slides"); card.until("ready", most=20); card.press("go"); card.until("step", n=1); prog = drafted(); mine = pc.home / "his talk.pptx"; shutil.copyfile(Path(LAB, "realround_slides.pptx"), mine); prog.Presentations.Open(str(mine))
    card.press("stop"); card.until("done", most=40); card.press("close"); card.out(); time.sleep(2)
    left = [str(prog.Presentations.Item(i).FullName) for i in range(1, prog.Presentations.Count + 1)]; prog = None
    bad = [] if left == [str(mine)] else [left]; [rr.psutil.Process(p).kill() for p in rr.procs().get("powerpnt.exe", ())]; check("slides: his own talk in the same PowerPoint stays open", bad + card.settled())


def slidestops(pc, many, seed):
    dice = random.Random(seed)
    for i in range(many):
        way, wait, card = ("stop", "kill the check", "kill the card")[i % 3], dice.uniform(0, 6), Card(pc, "--slides"); card.until("ready", most=20); card.press("go"); end, done = time.monotonic() + wait, False
        while time.monotonic() < end:
            if not done and card.state()["screen"] == "step": done = True; drafted()
            time.sleep(.05)
        at, began = card.state()["screen"], time.monotonic()
        if way == "stop": card.press("stop"); card.until("done", most=40); card.press("close")
        elif way == "kill the check": card.p.kill()
        else: [x.kill() for x in rr.psutil.Process(card.p.pid).children() if x.name() == "electron.exe"]
        card.out(90); check(f"slides {i + 1:2} {way} after {wait:4.1f} s, at {at}", card.settled(), f"clean after {time.monotonic() - began:.1f} s")


def shots(pc, folder):
    """The card as it is, light and dark."""
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    from PIL import ImageGrab
    for look in ("dark", "light"):
        def take(name, card):
            if name != "5-good": time.sleep(.8)
            h = rr.found(lambda h, p, title: title == rr.NAME); box = rr.w.RECT(); rr.u.GetWindowRect(rr.w.HWND(h), c.byref(box)); rr.front(h); time.sleep(.2)
            ImageGrab.grab((box.left + 7, box.top, box.right - 7, box.bottom - 7), all_screens=True).save(folder / f"{look}-{name}.png")
        game = subprocess.Popen([str(pc.home / "mygame.exe")]); time.sleep(1)
        card = Card(pc, f"--theme={look}"); card.until("refuse", most=20); take("1-refuse", card); game.kill(); game.wait(); card.press("again"); card.until("ready", most=20); take("2-ready", card)
        card.press("go"); card.until("prep", most=20); take("3-prep", card)
        for n, name in enumerate(rr.ORDER, 1):
            s = card.until("step", n=n)
            if name == "hear": card.ask("POST", "/do", dict(text=" ".join(rr.LINES[:4])))
            if name in ("hear", "stop", "sheet", "build"): take(f"4-{name}", card); ImageGrab.grab(all_screens=True).save(folder / f"{look}-whole-{name}.png")
            if name == "mail": card.press("no"); continue
            card.does(s) if name != "hear" else card.ask("POST", "/do", dict(text=" ".join(rr.LINES)))
            if name == "sheet": card.until("good", most=20); take("5-good", card)
            if name == "build": card.until("ask", most=20); take("6-ask", card); card.press("yes")
        card.until("done"); take("7-done", card); card.press("close"); card.out(); check(f"pictures, {look}", card.settled())


if __name__ == "__main__":
    aside.unseen()
    rest = sys.argv[1:] or ["refuse", "round", "wrong", "stops", "20", "1"]
    pc = Pc()
    try:
        for part in (refuse, whole, wrong, slides, slidestops, stops, idle, shots):
            name = "round" if part is whole else part.__name__
            if name in rest:
                more = rest[rest.index(name) + 1:]
                try:
                    part(pc, *([int(more[0]), int(more[1])] if part in (stops, slidestops) else more[:1] if part is shots else []))
                except Exception as e:          # also a red run leaves nothing open
                    Card.last.p.kill(); check(name, [repr(e)[:900], *Card.last.lines, *Card.last.settled()])
    finally:
        pc.close()
    print(f"{sum(good)} good, {len(good) - sum(good)} bad"); sys.exit(not all(good))
