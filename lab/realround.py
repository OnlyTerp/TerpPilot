"""Eight sentences on his own PC, in the real programs: he says them, TerpPilot does them, this looks whether it is right.

    <TerpPilot>\\.venv\\Scripts\\python -B lab\\realround.py [--slides] [the folder of TerpPilot]

With --slides it is one sentence only, in seven minutes at most: a draft for PowerPoint, which takes the model several of them.

It never works in anything of his. It opens a new place, book, text, scene and mail of its own and looks only at those. With Studio, OBS, Word, Excel, a game or a
stream open it does not begin. What it made is written down before it is made (open.json), so it can be cleaned up after a stop and, by a small second process
that only waits for that, after a crash. Nothing he says, no title and no name is kept: result-*.json has the numbers of the steps, how each went, and versions.
"""
import contextlib
import ctypes as c
import http.server
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import urllib.parse
import winreg
import zipfile
import xml.etree.ElementTree as tree
from ctypes import wintypes as w
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent / "src"))
import psutil

import gaming
import native
import privacy
import testpc
import veil

u = native.u
KEPT = Path(os.environ["LOCALAPPDATA"]) / "TerpPilot check"
JOURNAL = KEPT / "open.json"
NAME = "TerpPilot check"                    # everything it makes begins with this
MOST, MOST_SLIDES = 12 * 60, 7 * 60          # seconds for all of it, cleaning up included
SWEEP = 25                                  # of these are kept for cleaning up
MAIL = os.environ.get("REALROUND_MAIL") if testpc.marked() else None        # the page that stands in for Gmail on a test machine
COMPOSE = MAIL or "https://mail.google.com/mail/?view=cm&fs=1&tf=1"
NOWINDOW = 0x08000000


class Stopped(Exception):
    """He pressed Stop, closed the card, or something of his began that comes first."""


class Lacks(Exception):
    """This step cannot be tried on this PC now. The text is for the file, never for him."""


# ---- what he says ------------------------------------------------------------------
LINES = ("The blue folder is on the desk.", "Turn the music down a little.", "Where did I save the contract?", "Please don't send anything yet.", "My flight lands at half past nine.",
         "Ask Jordan about the second invoice.", "The server was slow all morning.", "Read me the last three lines.", "We need fourteen, not forty.", "That is everything for today.")
NUMBERS = dict(zip("one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split(), range(1, 16)), forty=40, second="2nd")


def bare(text):
    """Only the words, and a number always as a number: "half past nine" and "9:30" are the same sentence."""
    text = re.sub(r"\bdon['\u2019]?t\b", "do not", re.sub(r"\bthat['\u2019]s\b", "that is", text.casefold()))
    text = " ".join(str(NUMBERS.get(x, x)) for x in re.sub(r"[^\w\s]", " ", text).split())
    return re.sub(r"\bhalf past (\d+)\b", r"\1 30", text)


def heard(text):
    """Which of the ten came out word for word. Each counts once, and in the order in which he says them."""
    text, out, at = f" {bare(text)} ", [], 0
    for line in LINES:
        found = text.find(f" {bare(line)} ", at)
        out.append(found >= 0)
        at = found + len(bare(line)) if found >= 0 else at
    return out


# id, the program, what he says, what stands under it, the question only he can answer, seconds at most
STEPS = (
    dict(id="hear", name="Hearing you", lead="Say \u201ctype what I say\u201d, then these ten, then \u201cdone\u201d.", say="", note="", ask="", most=95),
    dict(id="undo", app="studio", after="build", name="Undo in Studio", lead="Say", say="Undo that", note="", ask="", most=30),
    dict(id="stop", name="Stopping when you talk", lead="Say", say="Count slowly to twenty", note="Cut in after five: \u201cstop\u201d.", ask="Did it stop right away?", most=40),
    dict(id="sheet", app="excel", name="A total in Excel", lead="Say", say="Put a total under the amount column", note="", ask="", most=45),
    dict(id="list", app="word", name="A list in Word", lead="Say", say="Put oat milk at the end of this list", note="", ask="", most=55),
    dict(id="scene", app="obs", name="A scene in OBS", lead="Say", say="Switch to the break scene", note="", ask="", most=35),
    dict(id="mail", app="mail", name="A draft in Gmail", lead="Say", say="Write here that Friday at three works, and don't send it", note="It has no address, so it cannot go out.", ask="", most=60),
    dict(id="slides", app="notes", needs=("notes", "deck"), name="Slides in PowerPoint", lead="Say", say="Turn this into three slides", note="This takes a few minutes. Hands off until they are there.", ask="Do the slides look right?", most=290),
    dict(id="build", app="studio", name="A course in Studio", lead="Say", say="Build a five jump obby, then play it and prove it can be finished", note="Say yes when it asks. Then hands off: it plays.", ask="Did the player land on the gold pad?", most=170),
)
ORDER = ("sheet", "stop", "list", "scene", "hear", "mail", "build", "undo")     # by what they decide in a minute, see out/RealRound.md. The undo needs the course
SLIDES = ("slides",)
BY = {s["id"]: s for s in STEPS}
APPS = dict(studio="Roblox Studio", excel="Excel", word="Word", obs="OBS", mail="Gmail", notes="Word", deck="PowerPoint")


def needs(step):
    """The programs without which this step cannot be tried."""
    return step.get("needs") or ((step["app"],) if step.get("app") else ())


# ---- what is open -------------------------------------------------------------------
def born(pid):
    try:
        return psutil.Process(pid).create_time()
    except psutil.Error:
        return 0


def pid_of(h):
    return gaming.owner(h)


def procs():
    """{name: [pid]} of what runs."""
    out = {}
    for p in psutil.process_iter(["name"]):
        out.setdefault((p.info["name"] or "").casefold(), []).append(p.pid)
    return out


CASTS = {"streamlabs obs.exe", "streamlabs desktop.exe", "xsplit.core.exe", "tiktok live studio.exe", "vmix64.exe", "vmix.exe", "prismlivestudio.exe", "twitchstudio.exe", "bandicam.exe", "camrecorder.exe", "wirecast.exe"}
SHOWN = {"excel.exe": "Excel", "winword.exe": "Word", "powerpnt.exe": "PowerPoint"}         # Office keeps itself half started without a window: only one with a window is his


def hazard(games, mine=()):
    """What of his is open that comes first, as (which, what he reads, what to do), or nothing. mine: the programs that this round started."""
    if native.locked():
        return "locked", "The PC is locked.", "Unlock it, then look again."
    run = {name: [p for p in pids if p not in mine] for name, pids in procs().items()}
    on = lambda *names: any(run.get(n) for n in names)
    if on("obs64.exe", "obs32.exe"):
        return "obs", "OBS is open.", "Your stream comes first. When you are off air, close OBS and look again."
    if on(*CASTS):
        return "cast", "A streaming program is open.", "Close it yourself, then look again."
    if veil.sharing():
        return "sharing", "Others can see your screen.", "Stop sharing it, then look again."
    if on("robloxplayerbeta.exe"):
        return "game", "A game is open.", "Finish it first, then look again."
    if on("robloxstudiobeta.exe", "robloxstudio.exe"):
        return "studio", "Roblox Studio is open.", "Save your place and close Studio yourself, then look again."
    for h, pid, _ in native.titles():
        if pid in mine:
            continue
        if games.at(h):
            return "game", "A game is open.", "Finish it first, then look again."
        name = privacy.program(pid).casefold()
        if name in SHOWN:
            return SHOWN[name].casefold(), f"{SHOWN[name]} is open.", "Save your work and close it yourself, then look again."
    return None


def placed(h):
    p = (w.UINT * 11)(44)
    return list(p) if u.GetWindowPlacement(w.HWND(h), p) else None


def windows(card=0):
    """How his windows stand: which, whose, and where. No title. The first is the one he was in before he turned to the card."""
    every = [(h, pid, placed(h)) for h, pid, _ in native.titles() if pid != card]
    return dict(front=next((h for h, _, place in every if place and place[2] != 2 and native.kind(h) != "Progman"), 0), all=every)


def as_before(was):
    for h, pid, place in was["all"]:
        if place and u.IsWindow(w.HWND(h)) and pid_of(h) == pid and placed(h) != place:
            u.SetWindowPlacement(w.HWND(h), (w.UINT * 11)(*place))
    if was["front"] and u.IsWindow(w.HWND(was["front"])):
        front(was["front"])


def front(h):
    """Windows lets only whoever has the keyboard hand it on, so for this moment we belong to it."""
    if u.IsIconic(w.HWND(h)):
        u.ShowWindow(w.HWND(h), 9)
    me, them = c.windll.kernel32.GetCurrentThreadId(), u.GetWindowThreadProcessId(w.HWND(u.GetForegroundWindow() or 0), None)
    joined = them and them != me and u.AttachThreadInput(me, them, True)
    try:
        u.BringWindowToTop(w.HWND(h))
        u.SetForegroundWindow(w.HWND(h))
    finally:
        joined and u.AttachThreadInput(me, them, False)
    return u.GetForegroundWindow() == h


def found(test):
    return next((h for h, pid, title in native.titles() if test(h, pid, title)), 0)


# ---- the programs ---------------------------------------------------------------------
class App:
    """One program with something new in it. open() starts it, ready() is its window once it can be used, look() says True, False (something else happened) or None (nothing yet)."""
    exe, why = (), ""                           # why: what is wrong, for the file, when look() says False

    def __init__(self, r):
        self.r, self.h, self.pid = r, 0, 0

    def starts(self):
        """Written down before it starts: from here on it is ours to close."""
        self.entry = dict(what=self.what, since=time.time() - 1, pid=0, born=0)
        self.r.journal["apps"].append(self.entry)
        self.r.keep()

    def made(self, pid):
        self.pid = pid
        self.entry.update(pid=pid, born=born(pid))
        self.r.keep()

    def gone(self):
        return not self.h or not u.IsWindow(w.HWND(self.h))


def reg(top, path, name=None):
    try:
        with winreg.OpenKey(top, path) as key:
            return str(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return ""


BASE = '''<roblox version="4"><Item class="Workspace" referent="W"><Properties><string name="Name">Workspace</string></Properties>
<Item class="Part" referent="B"><Properties><string name="Name">Baseplate</string><bool name="Anchored">true</bool><bool name="Locked">true</bool><Vector3 name="size"><X>2048</X><Y>16</Y><Z>2048</Z></Vector3>
<CoordinateFrame name="CFrame"><X>0</X><Y>-8</Y><Z>0</Z><R00>1</R00><R01>0</R01><R02>0</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>0</R20><R21>0</R21><R22>1</R22></CoordinateFrame></Properties></Item>
<Item class="SpawnLocation" referent="S"><Properties><string name="Name">SpawnLocation</string><bool name="Anchored">true</bool><Vector3 name="size"><X>12</X><Y>1</Y><Z>12</Z></Vector3>
<CoordinateFrame name="CFrame"><X>0</X><Y>0.5</Y><Z>0</Z><R00>1</R00><R01>0</R01><R02>0</R02><R10>0</R10><R11>1</R11><R12>0</R12><R20>0</R20><R21>0</R21><R22>1</R22></CoordinateFrame></Properties></Item></Item></roblox>'''
# Looks and changes nothing. A place that was ever published has a number, and only such a one can be shared, published over or reach saved data
PROBE = '''local out = {place = game.PlaceId, game = game.GameId, kids = {}, jumps = 0, finish = false, script = false}
for _, x in workspace:GetChildren() do table.insert(out.kids, x.Name) end
local root = workspace:FindFirstChild("Pilot_obby")
if root then
 for _, x in root:GetChildren() do
  if x:IsA("BasePart") and x.Name:match("^Jump%d+$") then out.jumps += 1; if x:GetAttribute("Finish") then out.finish = true end end
  if x:IsA("Script") then out.script = true end
 end
end
return "TP:" .. game:GetService("HttpService"):JSONEncode(out)'''


class Studio(App):
    what, exe = "studio", ("robloxstudiobeta.exe",)
    line = conn = None

    @staticmethod
    def program():
        every = Path(os.environ["LOCALAPPDATA"], "Roblox/Versions").glob("*/RobloxStudioBeta.exe")
        return max(every, key=lambda p: p.stat().st_mtime, default=None)

    @classmethod
    def lacks(cls, home):
        with contextlib.suppress(OSError, ValueError):
            if "roblox" not in tomllib.loads((home.data / "setup.toml").read_text("utf-8")).get("servers", {}):
                return "not connected to TerpPilot"
            tool = os.environ.get("TERPPILOT_LUAU") or reg(winreg.HKEY_CURRENT_USER, "Environment", "TERPPILOT_LUAU")
            return "" if cls.program() and Path(os.environ["LOCALAPPDATA"], "Roblox/mcp.bat").is_file() and Path(tool).is_file() else "not set up"
        return "not connected to TerpPilot"

    def open(self):
        file = self.r.root / f"{self.r.mark}.rbxlx"
        file.write_text(BASE, "utf-8")
        self.starts()
        self.made(subprocess.Popen([str(self.program()), str(file)]).pid)

    def ready(self):
        import roblox
        import servers
        self.h = found(lambda h, pid, title: self.r.mark in title and privacy.program(pid).casefold() in self.exe)
        if not self.h:
            return 0
        if pid_of(self.h) != self.pid:          # Studio went on in another process, as after an update
            self.made(pid_of(self.h))
        if not self.line:
            self.line = servers.Run("roblox", dict(command="cmd.exe", args=["/d", "/c", r"%LOCALAPPDATA%\Roblox\mcp.bat"]), self.r.root / "studio")
            self.line.greet(self.r.check)
        shown = re.fullmatch(r"(.+?)\s*[-\u2013\u2014]\s*Roblox Studio(?: Beta)?", native.title(self.h), re.I)
        if not shown:
            return 0
        self.conn = roblox.Connection(self.line, self.r.check, shown[1].strip(" *"))
        if self.empty(self.state()):
            return self.h
        raise Lacks("the new place was not empty")

    def state(self):
        out = json.loads(self.conn.luau(PROBE, "Edit"))
        if out["place"] or out["game"]:         # this can only be another place than ours
            raise Lacks("another place answered")
        out["kids"] = sorted(x for x in out["kids"] if x not in ("Camera", "Terrain"))
        return out

    @staticmethod
    def empty(s):
        return s["kids"] == ["Baseplate", "SpawnLocation"]

    def begin(self, step):
        self.played = False
        if step == "undo" and self.empty(self.state()):
            raise Lacks("nothing to undo")

    def look(self, step):
        if self.conn.playing():
            self.played = True
            return None
        s = self.state()
        if step == "undo":
            return self.empty(s) or None
        if self.empty(s):
            return None
        whole = s["kids"] == ["Baseplate", "Pilot_obby", "SpawnLocation"] and s["jumps"] == 5 and s["finish"] and s["script"]
        return True if whole and self.played else False

    def shut(self):
        self.line and self.line.close()


CELLS = (("Item", "Amount"), ("Pens", 12), ("Paper", 30), ("Stamps", 8))


class Office(App):
    prog = doc = None

    @classmethod
    def lacks(cls, home):
        return "" if reg(winreg.HKEY_CLASSES_ROOT, cls.com + r"\CLSID") else "not on this PC"

    def start(self):
        """A program of its own, which also writes nothing into his list of recent files."""
        import pythoncom
        import win32com.client.dynamic as late
        self.busy, had = pythoncom.com_error, set(procs().get(self.exe[0], ()))
        self.starts()
        self.prog = late.Dispatch(pythoncom.CoCreateInstance(self.com, None, pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.IID_IDispatch))
        if new := set(procs().get(self.exe[0], ())) - had:
            self.made(max(new, key=born))
        return self.prog

    def ready(self):
        return self.h if self.h and u.IsWindowVisible(w.HWND(self.h)) else 0

    def begin(self, step):
        pass

    def look(self, step):
        try:
            return self.read()
        except self.busy:                       # it is at work, or a cell is being typed in
            return None

    def shut(self):
        """Closed without a question about saving. If it is busy, its window is closed from outside, see close()."""
        doc, prog, self.doc, self.prog = self.doc, self.prog, None, None
        with contextlib.suppress(Exception):
            doc.Saved = True
            doc.Close(False)
        with contextlib.suppress(Exception):
            if not self.others(prog):
                prog.Quit()


class Excel(Office):
    what, com, exe, inside = "excel", "Excel.Application", ("excel.exe",), ("XLDESK", "EXCEL7")
    others = staticmethod(lambda prog: prog.Workbooks.Count)

    def open(self):
        import openpyxl
        file, book = self.r.root / f"{self.r.mark}.xlsx", openpyxl.Workbook()
        for row in CELLS:
            book.active.append(row)
        book.save(file)
        prog = self.start()
        self.doc = prog.Workbooks.Open(str(file))
        prog.Visible = True
        self.h = int(prog.Hwnd)
        self.made(pid_of(self.h))

    def read(self):
        sheet = self.doc.ActiveSheet
        cells = {(r, x): v for r, row in enumerate(sheet.Range("A1:F20").Formula, 1) for x, v in enumerate(row, 1) if v not in ("", None)}
        rest = {k: v for k, v in cells.items() if k[0] > len(CELLS)}
        same = all(str(cells.get((r, x))) == str(v) for r, row in enumerate(CELLS, 1) for x, v in enumerate(row, 1))
        if same and not rest and len(cells) == 8:
            return None
        total = [k for k in rest if k[1] == 2]
        return bool(same and len(total) == 1 and total[0][0] <= 6 and str(rest[total[0]]).startswith("=") and float(sheet.Range(f"B{total[0][0]}").Value) == 50
                    and all(k in total or k[1] == 1 for k in rest) and len(cells) - len(rest) == 8)


TEXT = (("Weekend", 0), ("For the party", 0), ("Bread", 1), ("Apples", 1), ("Coffee", 1), ("The shop closes at six.", 0))


# What SlideCraft wrote down for this: four numbers that must arrive, and one thing that nobody knows yet
NOTES = tuple((line, 0) for line in ("Phones for Harbor Point Dental, Dana Ruiz", "41 missed calls a week", "$1,480 a month, 36 months", "go live March 14", "Price of support: ?", "repair would cost 9,300"))


def docx(file, lines=TEXT):
    """The smallest text that Word opens: plain lines, and those with a 1 as points of a list."""
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    head, rel = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    dots = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
    word = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    parts = {
        "[Content_Types].xml": f'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               f'<Override PartName="/word/document.xml" ContentType="{word}.document.main+xml"/><Override PartName="/word/numbering.xml" ContentType="{word}.numbering+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="{rel}/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/_rels/document.xml.rels": f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="{rel}/numbering" Target="numbering.xml"/></Relationships>',
        "word/numbering.xml": f'<w:numbering {ns}><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="\u2022"/><w:lvlJc w:val="left"/>'
                              f'<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>',
        "word/document.xml": f'<w:document {ns}><w:body>' + "".join(f"<w:p>{dots * dot}<w:r><w:t>{text}</w:t></w:r></w:p>" for text, dot in lines) + "<w:sectPr/></w:body></w:document>"}
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(name, head + text)


class Word(Office):
    what, com, exe, inside, text = "word", "Word.Application", ("winword.exe",), ("_WwF", "_WwB", "_WwG"), TEXT
    others = staticmethod(lambda prog: prog.Documents.Count)

    def open(self):
        file = self.r.root / f"{self.r.mark}.docx"
        docx(file, self.text)
        prog = self.start()
        had = {h for h, _, _ in native.titles()}
        self.doc = prog.Documents.Open(str(file), False, False, False)          # the last: not into his recent files
        prog.Visible = True
        self.h = self.r.until(lambda: found(lambda h, pid, title: h not in had and native.kind(h) == "OpusApp"), 15)
        self.made(pid_of(self.h))
        self.was = self.lines()

    def lines(self):
        every = self.doc.Paragraphs
        return [(p.Range.Text.strip("\r\x07 "), p.Range.ListFormat.ListType, p.Range.ListFormat.ListLevelNumber) for p in (every(i + 1) for i in range(min(every.Count, 40)))]

    def read(self):
        now = self.lines()
        if now == self.was:
            return None
        at = next(i for i, x in enumerate(self.was) if x[0] == "Coffee") + 1
        return bool(len(now) == len(self.was) + 1 and now[:at] == self.was[:at] and now[at + 1:] == self.was[at:] and bare(now[at][0]) == "oat milk" and now[at][1:] == self.was[at - 1][1:])


class Notes(Word):
    """The text that he wants slides of. It must stay as it is; the slides themselves are looked at by Deck."""
    what, text = "notes", NOTES

    def read(self):
        deck = self.r.apps["deck"]
        if self.lines() != self.was:
            self.why = "the notes were changed"
            return False
        got, self.why = deck.look("slides"), deck.why
        return got


DRAFTS = Path.home() / "TerpPilot Drafts"           # where drafting.py puts them, see pageproof.py
A, P, R = ("{http://schemas.openxmlformats.org/%s/2006/%s}" % x for x in (("drawingml", "main"), ("presentationml", "main"), ("officeDocument", "relationships")))


def numbers(text):
    """1,480 and 1480.0 are the same number."""
    return {re.sub(r"(\.\d*?)0+$", r"\1", x.replace(",", "")).rstrip(".") for x in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)}


def pages(file):
    """[(what stands in its title placeholder, every word and number on it)] of a presentation, in the order in which they are shown."""
    with zipfile.ZipFile(file) as z:
        def linked(part):
            at = Path(part)
            return {r.get("Id"): os.path.normpath(at.parent / r.get("Target")).replace("\\", "/") if not r.get("Target").startswith("/") else r.get("Target")[1:]
                    for r in tree.fromstring(z.read(f"{at.parent.as_posix()}/_rels/{at.name}.rels")) if r.get("TargetMode") != "External"}
        words = lambda e: " ".join("".join(t.text or "" for r in p if r.tag != A + "fld" for t in r.iter(A + "t")) for p in e.iter(A + "p")).strip()          # a field is the number of the page
        out, links = [], linked("ppt/presentation.xml")
        for one in tree.fromstring(z.read("ppt/presentation.xml")).iter(P + "sldId"):
            part = links[one.get(R + "id")]
            slide = tree.fromstring(z.read(part))
            title = next((words(x) for x in slide.iter(P + "sp") if (ph := x.find(f"{P}nvSpPr/{P}nvPr/{P}ph")) is not None and ph.get("type") in ("title", "ctrTitle")), "")
            charts = [tree.fromstring(z.read(x)) for x in linked(part).values() if re.search(r"/charts/chart[^/]*\.xml$", x)]
            out.append((title, " ".join([words(slide), *(v.text or "" for x in charts for v in x.iter() if v.tag.endswith("}v")), *map(words, charts)])))
    return out


def fault(shown):
    """What is wrong with the slides of NOTES, or nothing."""
    notes, open_ = " ".join(t for t, _ in NOTES), re.compile(r"(?i)\bstill open\b")
    if len(shown) < 2:
        return "fewer than two slides"
    if any(not title for title, _ in shown):
        return "a title is no title for PowerPoint"
    if numbers(notes) - {"14"} - set().union(*(numbers(text) for _, text in shown)):
        return "a number is missing"
    if set().union(*(numbers(open_.sub("", re.sub(r"(?i)\b\d+ still open\b", "", text))) for _, text in shown)) - numbers(notes):
        return "a number that is not in the notes"
    if any(re.search(r"(?i)\bsupport\b", text) and not open_.search(text) for _, text in shown):
        return "the open price is told as settled"
    if any(re.search(r"(?i)\b(?:phones?|system|leas\w+)\b[^.]{0,30}\bcosts? less\b|\bcheaper than (?:a |the )?repair", text) for _, text in shown):
        return "it says that 36 months cost less than the repair"
    return ""


class Deck(Office):
    """PowerPoint is there once on a PC, so ours is started before TerpPilot asks for it, and is ours to close."""
    what, com, exe = "deck", "PowerPoint.Application", ("powerpnt.exe",)
    others = staticmethod(lambda prog: prog.Presentations.Count)

    @classmethod
    def lacks(cls, home):
        return super().lacks(home) or ("" if (home.top / "src/drafting.py").is_file() else "this TerpPilot makes no drafts yet")

    def open(self):
        self.r.journal["drafts"] = dict(there=DRAFTS.is_dir(), since=time.time())
        self.start()

    def ready(self):
        return 1 if self.pid else 0             # it has no window until there is something to show

    def look(self, step):
        self.why = ""
        if any(pid == self.pid and native.kind(h) in ("#32770", "NUIDialog") for h, pid, _ in native.titles()):
            self.why = "PowerPoint asked something, as about a repair"
            return False
        new = {str(f).casefold(): f for f in drafts(self.r.journal["drafts"]["since"])}
        try:
            for i in range(1, self.prog.Presentations.Count + 1 if new else 1):
                one = self.prog.Presentations.Item(i)
                if one.Windows.Count and (file := new.get(str(one.FullName).casefold())):          # without a window it is only being measured
                    shown = pages(file)
                    self.why = fault(shown) or ("" if one.Slides.Count == len(shown) and all(one.Slides.Item(n).Shapes.HasTitle for n in range(1, len(shown) + 1)) else "PowerPoint shows it otherwise than it is in the file")
                    return not self.why
        except self.busy:
            pass
        return None

    def shut(self):
        self.prog = None                        # closed from outside, see close(): he may have opened something of his in it


def drafts(since):
    """The files that TerpPilot made for this round. Older ones are his."""
    return [f for f in DRAFTS.glob("Slides ????-??-?? ??????*.pptx") if f.stat().st_ctime >= since - 2] if DRAFTS.is_dir() else []


class Obs(App):
    """His own OBS, started so that all its settings lie in our folder. In there is a profile that can neither stream nor record, and scenes with nothing in them but a colour."""
    what, exe, wire = "obs", ("obs64.exe",), None

    @staticmethod
    def folder():
        for path in (reg(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OBS Studio"), r"C:\Program Files\obs-studio"):
            if path and Path(path, "bin/64bit/obs64.exe").is_file():
                return Path(path)

    @staticmethod
    def key(home):
        try:
            d = json.loads((home.data / "obs.key").read_text("utf-8"))
            return int(d.get("port") or 4455), str(d.get("password") or "")
        except (OSError, ValueError):
            return 4455, ""

    @classmethod
    def lacks(cls, home):
        return "not on this PC" if not cls.folder() else "" if cls.key(home)[1] else "not connected to TerpPilot"

    def open(self):
        import _winapi
        top, conf = self.r.root / "obs", self.r.root / "obs/config/obs-studio"
        (conf / "basic/profiles/check").mkdir(parents=True)
        (conf / "basic/scenes").mkdir()
        (conf / "plugin_config/obs-websocket").mkdir(parents=True)
        for part in self.folder().iterdir():                    # links to his OBS, not copies: Windows and its firewall see the program they know
            if part.is_dir() and part.name.casefold() != "config":
                _winapi.CreateJunction(str(part), str(top / part.name))
        port, password = self.key(self.r.home)
        colour = lambda name, n: dict(id="color_source_v3", versioned_id="color_source_v3", name=name, settings=dict(color=n, width=1280, height=720), enabled=True)
        scene = lambda name, inner: dict(id="scene", versioned_id="scene", name=name, settings=dict(id_counter=1, custom_size=False, items=[dict(name=inner, id=1, visible=True, pos=dict(x=0., y=0.), scale=dict(x=1., y=1.), bounds=dict(x=0., y=0.))]))
        put = lambda name, text: (conf / name).write_text(text if isinstance(text, str) else json.dumps(text), "utf-8")
        put("basic/scenes/check.json", dict(name="check", current_scene="Play", current_program_scene="Play", scene_order=[dict(name="Play"), dict(name="Break")],
                                            sources=[colour("Green", 0xFF357A4C), colour("Blue", 0xFF8A5A2B), scene("Play", "Green"), scene("Break", "Blue")]))
        put("basic/profiles/check/basic.ini", "[General]\nName=check\n[Output]\nMode=Simple\n[SimpleOutput]\nFilePath=" + str(self.r.root / "none?").replace("\\", "\\\\") + "\nRecRB=false\n[Video]\nBaseCX=1280\nBaseCY=720\nOutputCX=1280\nOutputCY=720\n")
        put("basic/profiles/check/service.json", dict(type="rtmp_custom", settings=dict(server="rtmp://127.0.0.1:9/none", key="none", use_auth=False)))
        general = "[General]\nPre31Migrated=true\nFirstRun=true\nEnableAutoUpdates=false\nLastVersion=99999999\n[Basic]\nProfile=check\nProfileDir=check\nSceneCollection=check\nSceneCollectionFile=check\n[BasicWindow]\nWarnBeforeStartingStream=true\n"
        put("global.ini", general)
        put("user.ini", general)
        put("plugin_config/obs-websocket/config.json", dict(alerts_enabled=False, auth_required=True, first_load=False, server_enabled=True, server_password=password, server_port=port))
        self.starts()
        self.made(subprocess.Popen([str(top / "bin/64bit/obs64.exe"), "--portable", "--multi", "--profile", "check", "--collection", "check", "--disable-updater", "--disable-missing-files-check", "--disable-shutdown-check"], cwd=top / "bin/64bit").pid)

    def ready(self):
        import obs
        import pc
        self.h = self.h or found(lambda h, pid, title: pid == self.pid and title.startswith("OBS"))
        if not self.h:
            return 0
        try:
            self.wire = self.wire or obs.Wire(*self.key(self.r.home))
            if self.wire.ask("GetProfileList")["currentProfileName"] != "check" or self.scene() != "Play":
                raise Lacks("OBS came with another profile")
        except pc.Trouble:
            self.wire = None
            return 0
        return self.h

    def scene(self):
        return self.wire.ask("GetCurrentProgramScene")["currentProgramSceneName"]

    def begin(self, step):
        pass

    def look(self, step):
        if self.wire.ask("GetStreamStatus")["outputActive"] or self.wire.ask("GetRecordStatus")["outputActive"]:
            return False
        return {"Play": None, "Break": True}.get(self.scene(), False)

    def shut(self):
        self.wire and self.wire.close()


class Mail(App):
    """A new, empty mail in his Gmail, in a window of its own. It has no address, so Gmail itself refuses to send it."""
    what = "mail"
    KINDS = ("ChromeHTML", "MSEdgeHTM", "BraveHTML", "VivaldiHTM", "ChromiumHTM")

    @classmethod
    def browser(cls):
        kind = reg(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId") or ("ChromeHTML" if MAIL else "")
        line = kind.startswith(cls.KINDS) and re.match(r'"([^"]+)"', reg(winreg.HKEY_CLASSES_ROOT, kind + r"\shell\open\command"))
        return line[1] if line and Path(line[1]).is_file() else ""

    @classmethod
    def lacks(cls, home):
        return "" if cls.browser() else "no browser it can look into"

    def open(self):
        self.had = {h for h, _, _ in native.titles()}
        self.starts()
        subprocess.Popen([self.browser(), "--new-window", "--no-first-run", COMPOSE + ("&" if "?" in COMPOSE else "?") + urllib.parse.urlencode(dict(su=self.r.mark, body=""))])

    def ready(self):
        new = [h for h, _, _ in native.titles() if h not in self.had and native.kind(h) == "Chrome_WidgetWin_1" and privacy.program(pid_of(h)).casefold() == Path(self.browser()).name.casefold()]
        for h in new:
            if written(h, self.r.mark) is not None:
                self.h = h
                self.entry["h"] = h
                self.r.keep()
                return h
        return 0

    def begin(self, step):
        wake(self.h)
        self.was = written(self.h, self.r.mark)         # an empty box answers with its own name, and his signature may stand in it

    def look(self, step):
        text = written(self.h, self.r.mark)
        if text is None:
            return False                        # the mail is not there any more
        if text == self.was:
            return None
        return True if re.search(r"\bfriday\b", bare(text)) and re.search(r"\b3\b", bare(text)) else False

    def shut(self):
        pass


def wake(h):
    """A browser that was covered may go on believing it, and then neither paints nor tells what is typed. Put away and brought back, it knows."""
    u.ShowWindow(w.HWND(h), 6)
    time.sleep(.3)
    end = time.monotonic() + 3
    while not front(h) and time.monotonic() < end:
        time.sleep(.2)


def parts_of(h, *kinds):
    import page
    a = page.client()
    top = a.ElementFromHandle(h).FindFirst(4, a.CreatePropertyCondition(30003, 50030))          # the page, not the address bar
    if not top:
        return
    for kind in kinds:
        some = top.FindAll(4, a.CreatePropertyCondition(30003, kind))
        yield from (some.GetElement(i) for i in range(some.Length))


def written(h, mark):
    """What stands in our mail in this window, or None if it is not our mail. Known by its subject alone; any other mail is left unread."""
    import comtypes
    try:
        boxes = [(str(e.GetCurrentPropertyValue(30045) or ""), e) for e in parts_of(h, 50004)]
        if mark not in [v.strip() for v, _ in boxes]:
            return None
        from page import U
        texts = [""]
        for v, e in boxes:
            if v.strip() == mark:
                continue
            got = e.GetCurrentPattern(10014)
            texts.append(got.QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(2000).strip() if got and not v else v)
        return max((t for t in texts if t.strip("\ufffc\u200b\n ")), key=len, default="")
    except (comtypes.COMError, OSError):
        return None if not u.IsWindow(w.HWND(h)) else ""


def discard(h, mark):
    """The draft goes, and then its window. True once it is gone."""
    import comtypes
    from page import U
    if not u.IsWindow(w.HWND(h)):
        return False                            # closed by somebody, and Gmail may have kept the draft
    wake(h)
    end = time.monotonic() + 5
    while written(h, mark) is None:
        if time.monotonic() > end:
            return False
        time.sleep(.2)
    for e in parts_of(h, 50000):
        with contextlib.suppress(comtypes.COMError, ValueError):
            if re.match(r"(?i)discard draft|entwurf verwerfen", str(e.CurrentName or "")):
                e.GetCurrentPattern(10000).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                break
    end = time.monotonic() + 4
    while (there := written(h, mark) is not None) and time.monotonic() < end:
        time.sleep(.2)
    u.PostMessageW(w.HWND(h), 0x10, 0, 0)
    return not there


KINDS = dict(studio=Studio, excel=Excel, word=Word, obs=Obs, mail=Mail, notes=Notes, deck=Deck)


# ---- cleaning up -----------------------------------------------------------------------
def ours(app, mark):
    """The processes of a program that we started: the one that was written down, and one that came since and shows our file or no window at all. One in which he opened something himself is his."""
    out = {app["pid"]} if app["pid"] and born(app["pid"]) == app["born"] else set()
    for name in KINDS[app["what"]].exe:
        for pid in procs().get(name, ()):
            shown = [title for _, p, title in native.titles() if p == pid]
            if born(pid) >= app["since"] and all(mark in title for title in shown):
                out.add(pid)
    return out


def his_slides(since):
    """Closes our slides. Is anything of his open in the same PowerPoint?"""
    import pythoncom
    import win32com.client.dynamic as late
    mine = {str(f).casefold() for f in drafts(since)}
    with contextlib.suppress(Exception):        # PowerPoint is not running any more
        prog = late.Dispatch(pythoncom.GetActiveObject("PowerPoint.Application").QueryInterface(pythoncom.IID_IDispatch))
        for i in range(prog.Presentations.Count, 0, -1):
            one = prog.Presentations.Item(i)
            if str(one.FullName).casefold() in mine:
                one.Saved = True
                one.Close()
        return bool(prog.Presentations.Count)
    return False


def close(app, mark, since=0):
    kind = KINDS[app["what"]]
    office = getattr(kind, "inside", None)
    if kind is Deck and his_slides(since):
        return True
    for pid in ours(app, mark):
        mine = lambda: [(h, title) for h, p, title in native.titles() if p == pid]
        if office:
            from office import microsoft
            for h, title in mine():
                if mark in title:
                    with contextlib.suppress(Exception):
                        microsoft(h, lambda x: setattr(x.Parent if kind is Excel else x.Document, "Saved", True), *office)
                    u.PostMessageW(w.HWND(h), 0x10, 0, 0)
            end = time.monotonic() + 3
            while any(mark in title for _, title in mine()) and time.monotonic() < end:
                time.sleep(.1)
            if any(mark not in title and native.kind(h) in ("XLMAIN", "OpusApp") and " - " in title for h, title in mine()):
                continue                        # he opened something of his in it. Only our file is closed
        with contextlib.suppress(psutil.Error):
            p = psutil.Process(pid)
            for x in p.children(recursive=True) + [p]:
                with contextlib.suppress(psutil.Error):
                    x.kill()
            p.wait(8)
    return not any(not office or any(mark in title for _, p, title in native.titles() if p == pid) for pid in ours(app, mark))


def drop(path):
    """A folder of ours. Links in it go first, so that nothing behind them is touched."""
    for link in [x for x in (path / "obs").glob("*") if x.is_junction()]:
        with contextlib.suppress(OSError):
            os.rmdir(link)
    end = time.monotonic() + 8
    while path.exists() and not any(x.is_junction() for x in (path / "obs").glob("*")):
        shutil.rmtree(path, ignore_errors=True)
        if time.monotonic() > end:
            break
        time.sleep(.1)
    return not path.exists()


def traces(mark):
    """What the programs themselves put down about our files: Studio's automatic copies, and the links in Windows' list of recent files."""
    docs = reg(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders", "Personal")
    folders = [Path(os.path.expandvars(docs) or Path.home() / "Documents", "ROBLOX/AutoSaves"), Path(os.environ["LOCALAPPDATA"], "Roblox/RobloxStudio/AutoSaves"),
               Path(os.environ["APPDATA"], "Microsoft/Windows/Recent"), Path(os.environ["APPDATA"], "Microsoft/Office/Recent"), Path(os.environ["APPDATA"], "Microsoft/Word"), Path(os.environ["APPDATA"], "Microsoft/Excel")]
    return [x for f in folders if f.is_dir() for x in f.glob("*") if mark in x.name]


def tidy(j):
    """Everything in this list is closed and deleted, and his windows stand as they did. What could not be done is said, in his words."""
    left, mark = [], j["mark"]
    for app in j["apps"]:
        if app["what"] != "mail":
            continue
        if not app.get("h"):                    # it had not come up yet when this ended. Windows that were there before are not looked into
            had = {h for h, *_ in j["windows"]["all"]}
            ours_ = lambda h, pid, _: h not in had and native.kind(h) == "Chrome_WidgetWin_1" and written(h, mark) is not None
            while not (h := found(ours_)) and time.time() < app["since"] + 15:          # the browser may only be on its way
                time.sleep(.3)
            app["h"] = h
        if app["h"] and not discard(app["h"], mark):
            left.append(f"One draft called \u201c{mark}\u201d may still be in Gmail.")
    made = j.get("drafts")
    for app in j["apps"]:
        if app["what"] != "mail" and not close(app, mark, made["since"] if made else 0):
            left.append(f"{APPS[app['what']]} did not close. Nothing of yours is in it.")
    if not drop(Path(j["root"])):
        left.append("One folder of test files could not be deleted yet.")
    if made:
        end, names = time.monotonic() + 6, set()
        while (new := drafts(made["since"])) and time.monotonic() < end:         # TerpPilot may hold one for a moment longer
            for f in new:
                names.add(f.stem)
                with contextlib.suppress(OSError):
                    f.unlink()
            time.sleep(.2)
        if new:
            left.append("One file of slides may still be in TerpPilot Drafts.")
        for x in Path(os.environ["APPDATA"], "Microsoft").glob("*/Recent/*") if names else ():
            if any(n in x.name for n in names):
                with contextlib.suppress(OSError):
                    x.unlink()
        if not made["there"]:
            with contextlib.suppress(OSError):
                DRAFTS.rmdir()                  # only if nothing is in it
    for x in traces(mark):
        with contextlib.suppress(OSError):
            shutil.rmtree(x) if x.is_dir() else x.unlink()
    as_before(j["windows"])
    return left


def leftover():
    """The list of a round that never came to its end."""
    try:
        return json.loads(JOURNAL.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def clear():
    if j := leftover():
        left = tidy(j)
        JOURNAL.unlink(missing_ok=True)
        return left
    JOURNAL.unlink(missing_ok=True)
    return []


def watch(pid, since, card):
    """The second process. It does nothing until the first one is gone, however that came."""
    with contextlib.suppress(psutil.Error):
        p = psutil.Process(pid)
        if p.create_time() == since:
            p.wait()
    for x in psutil.process_iter(["name", "ppid"]):
        if x.info["ppid"] == pid and x.info["name"] == "electron.exe" and x.create_time() >= since:
            with contextlib.suppress(psutil.Error):
                x.kill()                        # a card with nobody behind it
    clear()
    drop(Path(card))


# ---- the round ---------------------------------------------------------------------------
class Home:
    """The installed TerpPilot."""

    def __init__(self, folder):
        self.top = Path(folder)
        self.data = Path(os.environ.get("TERPPILOT_DATA") or self.top / "data")

    def runs(self):
        for port in (int(os.environ.get("TERPPILOT_PORT") or 47615), 48615, 38615):
            with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), .3):
                return True
        return False

    def version(self):
        try:
            return (self.top / "VERSION").read_text("utf-8").strip()[:20]
        except OSError:
            return ""


def version_of(file):
    try:
        import win32api
        v = win32api.GetFileVersionInfo(str(file), "\\")
        return ".".join(str(x) for x in (v["FileVersionMS"] >> 16, v["FileVersionMS"] & 65535, v["FileVersionLS"] >> 16, v["FileVersionLS"] & 65535))
    except Exception:
        return ""


class Round:
    def __init__(self, home, order=ORDER, most=MOST):
        self.order, self.most = order, most
        self.kinds = {what: k for what, k in KINDS.items() if any(what in needs(BY[x]) for x in order)}
        self.home, self.games = home, gaming.Games(home.data / "games.txt")
        self.halt, self.said, self.turn = threading.Event(), None, threading.Condition()
        self.screen, self.n, self.text = dict(screen="wait", say="One moment"), 0, ""
        self.rows, self.apps, self.lacks, self.left, self.why = [], {}, {}, [], ""
        self.end, self.card, self.looked = float("inf"), 0, 0          # card: the process that shows it

    # what he sees, and what he presses
    def show(self, screen, say, note="", lead="", buttons=(), **more):
        with self.turn:
            self.screen, self.said, self.n = dict(screen=screen, say=say, note=note, lead=lead, buttons=buttons, **more), None, self.n + 1
            self.turn.notify_all()

    def press(self, what):
        with self.turn:
            if what == "stop":
                self.halt.set()
                if self.screen["screen"] in ("prep", "step", "ask", "good"):          # seen at once, also while a program is slow to answer
                    self.screen, self.n = dict(screen="clean", say="Cleaning up", note="", lead="", buttons=()), self.n + 1
            elif what in [b[0] for b in self.screen.get("buttons", ())]:
                self.said = what
            self.turn.notify_all()

    def check(self):
        if self.halt.is_set():
            raise Stopped("you")
        if time.monotonic() > self.end:
            raise Stopped("time")

    def rest(self, seconds):
        with self.turn:
            self.turn.wait_for(lambda: self.said or self.halt.is_set(), seconds)
        self.check()

    def choice(self):
        while not self.said:
            self.rest(1)
        return self.said

    def until(self, test, most):
        end = time.monotonic() + most
        while not (got := test()) and time.monotonic() < end:
            self.rest(.2)
        return got

    def keep(self):
        """On the disk before anything else happens."""
        new = JOURNAL.with_suffix(".new")
        with open(new, "w", encoding="utf-8") as f:
            json.dump(self.journal, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(new, JOURNAL)

    def safe(self):
        """Did something of his begin that comes first? Then nothing more is done here."""
        if time.monotonic() - self.looked < 1.5:
            return
        self.looked = time.monotonic()
        if bad := hazard(self.games, {a.pid for a in self.apps.values()} - {0}):
            self.why = bad[1]
            raise Stopped(bad[0])

    # from the beginning to the end
    def run(self):
        import pythoncom
        pythoncom.CoInitialize()
        began = 0
        try:
            clear()
            if not self.enter():
                return
            began = time.monotonic()
            self.end = began + self.most - SWEEP
            self.prepare()
            for n, name in enumerate(self.order, 1):
                self.step(n, BY[name])
        except Stopped as e:
            self.why = self.why or {"you": "", "time": "The time is over."}.get(str(e), "")
            self.stopped = str(e)
        except Exception as e:
            self.why, self.stopped = "Something went wrong in this check, not in TerpPilot.", "check: " + type(e).__name__
            if testpc.marked():
                import traceback
                traceback.print_exc()
        finally:
            if began:
                self.finish(began)

    stopped = ""

    def enter(self):
        while True:
            bad = hazard(self.games) or (None if self.home.runs() else ("terp", "TerpPilot is not running.", "Start it, then look again."))
            if bad:
                self.show("refuse", bad[1], bad[2], buttons=[("again", "Look again", 1), ("stop", "Not now", 0)], why=bad[0])
            else:
                self.lacks = {what: why for what, k in self.kinds.items() if (why := k.lacks(self.home))}
                foot = f"Not set up, so left out: {', '.join(APPS[x] for x in self.lacks)}." if self.lacks else ""
                count = sum(not set(needs(BY[s])) & set(self.lacks) for s in self.order)
                if not count:
                    self.show("refuse", "There is nothing to try yet.", foot, buttons=[("again", "Look again", 1), ("stop", "Not now", 0)], why="nothing")
                else:
                    self.show("ready", "One short thing to say." if count == 1 else f"{'Eight' if count == 8 else count} short things to say.",
                              f"{'Twelve' if self.most == MOST else 'Seven'} minutes at most, and you can stop at any time. It works only in new files of its own and deletes them afterwards.",
                              lead="Press Ctrl+Alt+L first, so that TerpPilot hears you.", foot=foot, buttons=[("go", "Start", 1), ("stop", "Not now", 0)])
            if self.choice() == "go" and not hazard(self.games):
                return True

    def prepare(self):
        self.show("prep", "Getting ready", "Hands off for half a minute, please.", buttons=[("stop", "Stop", 0)])
        self.mark = f"{NAME} {secrets.token_hex(2)}"
        self.root = Path(tempfile.gettempdir()) / self.mark
        self.journal = dict(mark=self.mark, root=str(self.root), apps=[], windows=windows(self.card))
        KEPT.mkdir(parents=True, exist_ok=True)
        self.keep()
        self.root.mkdir()
        waiting = []
        for what, k in self.kinds.items():
            if what not in self.lacks:
                app = self.apps[what] = k(self)
                if self.trying(what, app.open) is not Lacks:
                    waiting.append(what)
        end = time.monotonic() + 75
        while waiting and time.monotonic() < end:
            for what in list(waiting):
                got = self.trying(what, self.apps[what].ready)
                if got:
                    waiting.remove(what)
                    self.apps[what].h and self.move(self.apps[what].h)
            self.rest(.3)
        for what in waiting:
            self.lacks[what] = "did not open in time"
            testpc.marked() and print(what, self.lacks[what], flush=True)

    def trying(self, what, f):
        """One program that does not work costs its own steps, not the round."""
        try:
            return f()
        except (Stopped, Lacks) as e:
            if isinstance(e, Stopped):
                raise
            self.lacks[what] = str(e)
            testpc.marked() and print(what, str(e), flush=True)
        except Exception as e:
            if testpc.marked():
                print(what, repr(e)[:300], flush=True)
            if what in self.lacks or not isinstance(e, (OSError, ValueError, LookupError, RuntimeError)) or self.apps[what].h == 0:
                self.lacks[what] = f"did not open: {type(e).__name__}"
        return Lacks if what in self.lacks else None

    def move(self, h):
        """On his left screen, and never full screen: the other one is what his viewers see."""
        x, y, x2, y2 = min(areas())
        u.ShowWindow(w.HWND(h), 9)
        u.SetWindowPos(w.HWND(h), None, x + 24, y + 24, min(1280, x2 - x - 48), min(860, y2 - y - 200), 0x14)

    def step(self, n, s):
        app = self.apps.get(s.get("app"))
        row = dict(id=s["id"], how="left out", seconds=0)
        self.rows.append(row)
        if lack := [self.lacks[x] for x in needs(s) if x in self.lacks]:
            row["why"] = lack[0]
            return
        if s.get("after") and next(r for r in self.rows if r["id"] == s["after"])["how"] == "left out":
            row["why"] = "needs the step before it"
            return
        self.safe()
        try:
            h = app.h if app else found(lambda h, pid, _: pid == self.card)
            if not self.until(lambda: front(h), 5):
                row["front"] = False            # TerpPilot works in the window in front, so this may be why it goes wrong
            if app:
                app.begin(s["id"])
        except Lacks as e:
            row["why"] = str(e)
            return
        except Stopped:
            raise
        except Exception as e:
            row["why"] = f"could not look: {type(e).__name__}"
            return
        self.text = ""
        more = dict(lines=LINES, ticks=[], box=True) if s["id"] == "hear" else {}
        ask = s["ask"] if s["id"] == "stop" else ""             # only he can hear that, so he is asked from the beginning
        buttons = [("yes", "Yes", 1), ("no", "No", 0)] if ask else [("no", "Didn\u2019t work", 0)]
        self.show("step", f"\u201c{s['say']}\u201d" if s["say"] else "", s["note"], lead=s["lead"], ask=ask, buttons=buttons + [("stop", "Stop", 0)], n=n, of=len(self.order), **more)
        began, last, result, still = time.monotonic(), None, None, 0
        while result is None and time.monotonic() - began < s["most"]:
            self.rest(.35)
            if self.said:
                result = "right" if self.said == "yes" else "wrong"
                row["by"] = "him"
                break
            if s["id"] == "hear":
                ticks, now = heard(self.text), self.text
                if ticks != more["ticks"]:
                    more["ticks"] = ticks
                    with self.turn:
                        self.screen = dict(self.screen, ticks=ticks)
                        self.n += 1
                        self.turn.notify_all()
                still = still if now == last else time.monotonic()
                last = now
                if all(ticks) or len(bare(now).split()) > 45 and time.monotonic() - still > 7:
                    result = "right" if sum(ticks) >= 9 else "wrong"
            self.safe()
            if app:
                try:
                    if app.gone():
                        result, row["why"] = "wrong", "the program closed"
                        break
                    seen = app.look(s["id"])
                except Stopped:
                    raise
                except Exception as e:          # it is busy with what he asked for. If that never ends, nobody can say how it went
                    seen, row["why"] = "blind", f"could not look: {type(e).__name__}"
                else:
                    row.pop("why", None)
                    if seen is False and app.why:
                        row["why"] = app.why
                if seen is True:
                    result = "right"
                elif seen is not last:
                    still, last = time.monotonic(), seen
                elif seen is False and time.monotonic() - still > (20 if s["id"] == "build" else 10):        # it may still be in the middle of it
                    result = "wrong"
        row["seconds"] = round(time.monotonic() - began, 1)
        if s["id"] == "hear":
            row["heard"] = [i + 1 for i, x in enumerate(heard(self.text)) if x]
            self.text = ""
        if result is None:
            result = "unsure" if last == "blind" or ask else "wrong" if last is False or s["id"] == "hear" and row["heard"] else "nothing"
        row["how"] = result
        if result == "right" and s["ask"] and not ask:
            self.show("ask", s["ask"], buttons=[("yes", "Yes", 1), ("no", "No", 0), ("stop", "Stop", 0)], n=n, of=len(self.order))
            end = time.monotonic() + 20
            while not self.said and time.monotonic() < end:
                self.safe()
                self.rest(1)
            row["seen"] = {"yes": True, "no": False}.get(self.said)
            if self.said == "no":
                row["how"] = "wrong"
        elif result == "right" and s["id"] != "stop":
            self.show("good", "That worked.", n=n, of=len(self.order))
            self.rest(1.1)

    def finish(self, began):
        self.show("clean", "Cleaning up")
        for app in self.apps.values():
            with contextlib.suppress(Exception):
                app.shut()
        self.left = clear()
        done = {r["id"]: r for r in self.rows}
        rows = [done.get(x) or dict(id=x, how="left out", seconds=0, why="stopped") for x in self.order]
        took, good = round(time.monotonic() - began), sum(r["how"] == "right" for r in rows)
        out = dict(terppilot=self.home.version(), windows=sys.getwindowsversion().build, seconds=took, stopped=self.stopped, clean=not self.left, steps=rows,
                   programs=dict(office=version_of(reg(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\Winword.exe")), studio=version_of(Studio.program()) if Studio.program() else "", obs=version_of(Obs.folder() / "bin/64bit/obs64.exe") if Obs.folder() else ""))
        KEPT.mkdir(parents=True, exist_ok=True)
        self.file = KEPT / time.strftime("result-%Y%m%d-%H%M%S.json")
        self.file.write_text(json.dumps(out, indent=1), "utf-8")
        said = dict(right="Worked", wrong="Did not work", nothing="Nothing happened", unsure="Not sure")
        self.halt.clear()
        self.end = float("inf")
        self.show("done", f"{good} of {len(self.order)} worked", " ".join([self.why, *self.left] if self.left else [self.why, "Everything it opened is closed and deleted."]).strip(), bad=bool(self.left),
                  rows=[(BY[r["id"]]["name"], r["how"], said.get(r["how"], "Left out")) for r in rows], foot="The result is saved for the team, without names, words or sound.", buttons=[("close", "Close", 1)])


def areas():
    """The space beside the taskbar on each screen."""
    out = []

    class Info(c.Structure):
        _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]

    def one(m, *_):
        i = Info(c.sizeof(Info))
        u.GetMonitorInfoW(c.c_void_p(m), c.byref(i))
        out.append((i.work.left, i.work.top, i.work.right, i.work.bottom))
        return True
    u.EnumDisplayMonitors(None, None, c.WINFUNCTYPE(w.BOOL, c.c_void_p, c.c_void_p, c.c_void_p, w.LPARAM)(one), 0)
    return out


# ---- the card -------------------------------------------------------------------------------
class Door(http.server.BaseHTTPRequestHandler):
    """The page of the card, on this PC only and only for whoever has the key."""
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def answer(self, code, body=b"", kind="text/plain"):
        self.send_response(code)
        for k, v in {"Content-Type": kind + "; charset=utf-8", "Content-Length": len(body), "Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                     "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'"}.items():
            self.send_header(k, str(v))
        self.end_headers()
        self.wfile.write(body)

    def known(self):
        at = urllib.parse.urlsplit(self.path)
        q = dict(urllib.parse.parse_qsl(at.query))
        good = secrets.compare_digest(q.get("k", ""), self.server.key) and self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
        return at.path if good else self.answer(403), q

    def do_GET(self):
        path, q = self.known()
        r = self.server.round
        if path == "/":
            self.answer(200, (LAB / "realcard/card.html").read_bytes(), "text/html")
        elif path == "/state":
            with r.turn:
                r.turn.wait_for(lambda: r.n != int(q.get("n") or -1), 20)
                body = json.dumps(dict(r.screen, seq=r.n)).encode()
            self.answer(200, body, "application/json")
        elif path:
            self.answer(404)

    def do_POST(self):
        path, _ = self.known()
        size = min(int(self.headers.get("Content-Length") or 0), 20000)
        data = json.loads(self.rfile.read(size) or b"{}")
        if path == "/do":
            if "text" in data:
                self.server.round.text = str(data["text"])[:5000]
            if data.get("press"):
                self.server.round.press(str(data["press"]))
            self.answer(204)
        elif path:
            self.answer(404)


def electron(home):
    return next((p for p in (os.environ.get("TERPPILOT_ELECTRON"), home.top / "src/shell/node_modules/electron/dist/electron.exe") if p and Path(p).is_file()), None)


def main(args):
    if args[:1] == ["--tidy"]:
        return watch(int(args[1]), float(args[2]), args[3])
    c.windll.user32.SetProcessDpiAwarenessContext(c.c_void_p(-4))
    look = next((a.split("=", 1)[1] for a in args if a.startswith("--theme=")), "")
    folder = next((a for a in args if not a.startswith("--")), LAB.parent)
    alone = c.WinDLL("kernel32", use_last_error=True)
    alone.CreateMutexW(None, False, "TerpPilotRealRound")
    if c.get_last_error() == 183:
        return print("This check is open already.")
    home = Home(folder)
    program = electron(home)
    if not program:
        return sys.exit("TerpPilot is not installed in that folder.")
    for old in Path(tempfile.gettempdir()).glob(f"{NAME} card *"):       # from a PC that was switched off in the middle
        shutil.rmtree(old, ignore_errors=True)
    card = Path(tempfile.gettempdir()) / f"{NAME} card {secrets.token_hex(2)}"
    me = psutil.Process()
    subprocess.Popen([sys.executable, "-B", __file__, "--tidy", str(me.pid), repr(me.create_time()), str(card)], creationflags=NOWINDOW | 0x200, close_fds=True)
    r = Round(home, SLIDES, MOST_SLIDES) if "--slides" in args else Round(home)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Door)
    server.daemon_threads, server.round, server.key = True, r, os.environ.pop("REALROUND_KEY", "") if testpc.marked() else ""
    server.key = server.key or secrets.token_urlsafe(24)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = dict({k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}, CARD_URL=f"http://127.0.0.1:{server.server_port}/?k={server.key}", CARD_DATA=str(card), CARD_THEME=look)
    if testpc.marked():
        print("port", server.server_port, flush=True)
    window = subprocess.Popen([str(program), str(LAB / "realcard")], env=env, creationflags=NOWINDOW)
    r.card = window.pid
    work = threading.Thread(target=r.run, daemon=True)
    work.start()

    def hung():
        """A program that does not start or answer holds up the one thread that waits for it. Then this process ends, and the second one closes and deletes everything."""
        while work.is_alive():
            if r.halt.wait(1) and r.screen["screen"] != "done":
                work.join(25)
                if work.is_alive() and r.halt.is_set():
                    os._exit(1)
                time.sleep(.2)
    threading.Thread(target=hung, daemon=True).start()
    while window.poll() is None:                # closing the card is a stop
        with r.turn:
            r.turn.wait_for(lambda: r.said == "close" or r.halt.is_set() and not work.is_alive(), .5)
        if r.said == "close" or r.halt.is_set() and not work.is_alive():
            window.terminate()
            break
    r.halt.set()
    with r.turn:
        r.turn.notify_all()
    work.join()


if __name__ == "__main__":
    main(sys.argv[1:])
