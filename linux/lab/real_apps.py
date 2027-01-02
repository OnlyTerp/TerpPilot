"""Everyday jobs in real everyday apps, on a desktop of its own that nobody sees. Only the saved file, the folder or the window decides, never what TerpPilot says.

    python3 lab/real_apps.py                        every job whose app is installed here
    python3 lab/real_apps.py writer files           some apps, or jobs whose name has these words in it: "writer: find"
    python3 lab/real_apps.py --list                 the jobs
    python3 lab/real_apps.py --on sway              openbox (the default), xfwm4 or sway
    python3 lab/real_apps.py --json FILE            keeps a record, as in results/

Each request goes through the whole program below the voice: short commands as a person says them, and, where a model would be asked, steps that are written down here in its place.
So it shows whether hands, eyes and checks work in these apps. It says nothing about how good a model is.

    right       it is as it was asked for
    false done  it is not, and TerpPilot said it was. The worst there is
    nothing     nothing changed
    wrong       something else changed
    error, hang it broke, or took longer than LIMIT

Run it as an ordinary user: VLC does not start for root, and Thunar and Mousepad show a warning. What is not installed is left out.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve()
LIMIT = 40                              # seconds for one job
LOUD = "-v" in sys.argv or "-vv" in sys.argv
JOBS: list[tuple[str, str, str, object]] = []       # app, what is asked for, the program it needs, how


def job(app: str, name: str, needs: str):
    """The function does the job. It is a generator: up to its `yield` it gets everything ready, and it yields how to look at the outcome and what that has to be in the end."""
    def keep(f):
        JOBS.append((app, name, needs, f))
        return f
    return keep


class Bench:
    """TerpPilot and a desktop, with a folder of documents that is new for every app."""

    def __init__(self):
        import bench
        from terp.desktops import pick
        from terp.eyes import Eyes
        from terp.pilot import Pilot
        from terp.services import LinuxServices
        self.home = Path(os.environ["HOME"])
        self.docs = self.home / "Documents"
        self.desk = pick()
        class Script(bench.Script):
            """The same. (box 2) is the second place to write in, for boxes that have no name. The jobs have to be the same for a version that calls something else."""
            def ask(self, text, picture=None, on_text=None):
                next_ = self.answers[0] if self.answers else ""
                if "|" in next_:                    # <7|Seven 7>: the first of these names that is there
                    self.answers[0] = re.sub(r"<(\w+:)?([^<>|]+)\|([^<>]+)>", lambda m: f"<{m[1] or ''}{m[2] if json.dumps(m[2]) in text else m[3]}>", next_)
                plan = super().ask(text, picture)
                boxes = [i for i, kind, _ in self.rows if kind in ("field", "area", "popup")]
                if (n := max(map(int, re.findall(r"\(box (\d+)\)", plan)), default=0)) > len(boxes):       # it is still being drawn
                    self.waited += 1
                    if self.waited < 4:
                        self.answers.insert(0, next_)
                        time.sleep(.3)
                        plan = "look\n"
                else:
                    self.waited = 0
                plan = re.sub(r"\(box (\d+)\)", lambda m: str(boxes[int(m[1]) - 1]) if int(m[1]) <= len(boxes) else "99999", plan)
                if on_text:
                    plan = plan.rstrip("\n") + "\n"
                    on_text(plan)
                return plan
            waited = 0
        bench.LOUD = "-vv" in sys.argv              # all that a model would be told
        self.brain = Script([])
        if LOUD:
            ask = self.brain.ask

            def told(text, picture=None, on_text=None):
                print("      ?? " + " / ".join(l for l in text.splitlines() if l.startswith(("Problem", "Window", "After ", "Nothing in")))[:400], flush=True)
                out = ask(text, picture, on_text)
                print("      >> " + out.strip().replace("\n", " / "), flush=True)
                return out
            self.brain.ask = told
        self.asked, self.turns, self.yes = [], [], True
        eyes, services = Eyes(self.desk, lambda: True), LinuxServices(practice=True)
        services.desktop = self.desk
        services.system.practice = False            # or it would not press the keys for a new tab. Nothing in here asks for sound, brightness or sleep
        self.pilot = Pilot(self.desk, services, lambda: self.brain, lambda web=False: self.brain, sight=eyes.sight, approve=self._approve, emit=self._told)
        services.keep = self.pilot.keep
        self.talk: list[str] = []

    def _approve(self, question) -> bool:
        self.asked.append(str(question))
        return self.yes

    def _told(self, what, **more) -> None:
        if LOUD and what in ("step", "hold"):
            print("     ", what, more, flush=True)

    # ---- asking for something ----

    def do(self, goal: str, *steps: str, yes: bool = True):
        """One request. `steps`: what a model would answer, one text for each time it is asked. <Save> stands for the number that control has right now."""
        self.yes, self.brain.answers, self.brain.rows, self.brain.again = yes, list(steps), [], 0
        began = time.monotonic()
        o = self.pilot.run(goal, talk=self.talk)
        self.turns.append(dict(goal=goal, end=o.status, say=o.say, steps=o.steps, scripted=bool(steps), used_model=o.used_model, ms=round(1000 * (time.monotonic() - began))))
        self.talk = (self.talk + [f"user: {goal}", f"assistant: {o.say}"])[-6:]
        if LOUD:
            print("    ", self.turns[-1], flush=True)
        return o

    # ---- getting ready, and looking ----

    def start(self, *line: str, title: str = "", wait: float = 25) -> None:
        """Opens an app as a double click on a file would, without TerpPilot."""
        from terp.atspi import app_env
        subprocess.Popen(line, env={**os.environ, **app_env()}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.until(lambda: any(title in w.title for w in self.windows() if w.current), wait) or self.lost(f"{line[0]} showed no window")
        time.sleep(.5)

    @staticmethod
    def lost(what: str):
        raise RuntimeError(what)

    @staticmethod
    def until(f, wait: float = 3) -> bool:
        end = time.monotonic() + wait
        while True:
            try:
                if f():
                    return True
            except Exception:
                pass
            if time.monotonic() > end:
                return False
            time.sleep(.08)

    def windows(self) -> list:
        return self.desk.windows()

    @property
    def title(self) -> str:
        return next((w.title for w in self.windows() if w.current), "")

    def titles(self) -> list[str]:
        return sorted(w.title for w in self.windows())

    def rows(self) -> list:
        s = self.desk.current()
        s.read()
        return s.rows

    def chosen(self) -> list[str]:
        """What is selected in the lists of the window in front, by its first words."""
        all_ = [re.split(r" · |, ", r.label)[0] for r in self.rows() if r.kind == "row" and r.selected]
        return sorted({n for n in all_ if n in self.names()})

    def marked(self) -> str:
        """What Files itself writes at the bottom of its window about what is selected."""
        return next((m[1] for r in self.rows() if r.kind == "text" and (m := re.fullmatch(r"“(.+)” selected", r.label))), "")

    def shows(self, words: str) -> bool:
        return any(words in f"{r.label} {r.value}" for r in self.rows())

    def value(self, label: str) -> str:
        return next(r.value for r in self.rows() if label in r.label and (r.holds_text or r.kind in ("popup", "slider")))

    def names(self, folder: Path | None = None) -> list[str]:
        return sorted(p.name for p in (folder or self.docs).iterdir() if not p.name.startswith("."))

    def clear(self) -> None:
        """Ends every app and gives the next one an empty folder."""
        me = os.getpid()
        for w in self.desk.stack():
            if w.pid and w.pid != me:
                try:
                    os.kill(w.pid, signal.SIGKILL)
                except OSError:
                    pass
        self.until(lambda: not self.desk.stack(), 3)
        shutil.rmtree(self.docs, ignore_errors=True)
        self.docs.mkdir()

    def quit(self, app: str = "") -> None:
        for w in self.desk.stack():
            if app in w.app:
                try:
                    os.kill(w.pid, signal.SIGKILL)
                except OSError:
                    pass
        self.until(lambda: not any(app in w.app for w in self.desk.stack()), 3)


def text_of(path: Path) -> list[str]:
    """The paragraphs of a saved letter, or the filled cells of a saved sheet."""
    if not path.exists():
        return []
    x = zipfile.ZipFile(path).read("content.xml").decode()
    body = x[x.index("<office:body"):]
    return [t for p in re.findall(r"<text:(?:p|h)\b[^>]*?(?:/>|>(.*?)</text:(?:p|h)>)", body, re.S) if (t := re.sub(r"<[^>]+>", "", p.replace("<text:s/>", " ")))]


def files(b: Bench) -> None:
    """What lies in the folder for the file managers."""
    for name, words in (("Budget.txt", "rent 700"), ("Old notes.txt", "call Maya"), ("Report draft.txt", "to do")):
        (b.docs / name).write_text(words)
    (b.docs / "Archive").mkdir(exist_ok=True)
    (b.docs / "Archive" / "2024.txt").write_text("old")


def pdf(at: Path, pages: int = 7) -> None:
    import cairo
    s = cairo.PDFSurface(str(at), 595, 842)
    c = cairo.Context(s)
    c.set_font_size(36)
    for i in range(1, pages + 1):
        c.move_to(60, 120)
        c.show_text(f"Chapter {i} begins here")
        s.show_page()
    s.finish()


def picture(at: Path, colour: tuple) -> None:
    from PIL import Image
    Image.new("RGB", (320, 200), colour).save(at)


# ---- Files (Nautilus, GTK 4) ----

def nautilus(b: Bench) -> None:
    if not any(w.title == "Documents" for w in b.windows()):
        b.quit("Files")
        files(b)
        b.start("nautilus", "--new-window", str(b.docs), title="Documents")
    b.until(lambda: b.title == "Documents")


@job("files", "select a file by its name", "nautilus")
def _(b):
    nautilus(b)
    yield b.marked, "Budget.txt"
    b.do("click Budget.txt")


@job("files", "rename a file", "nautilus")
def _(b):
    nautilus(b)
    yield b.names, ["Archive", "Budget 2027.txt", "Old notes.txt", "Report draft.txt"]
    b.do("rename Budget.txt to Budget 2027.txt", "click <Budget.txt>\nkey f2\nlook", 'set <field:New Filename> "Budget 2027.txt"\nclick <Rename>\ndone shows "Budget 2027.txt" "Renamed it."')


@job("files", "make a folder", "nautilus")
def _(b):
    nautilus(b)
    yield b.names, sorted(b.names() + ["Taxes"])
    b.do("make a new folder called Taxes", "key ctrl+shift+n\nlook", 'set <field:Folder Name> "Taxes"\nclick <Create>\ndone shows "Taxes" "Made it."')


@job("files", "open a folder in the window", "nautilus")
def _(b):
    nautilus(b)
    yield lambda: b.title, "Archive"
    b.do("open Archive")


@job("files", "go back", "nautilus")
def _(b):
    b.quit("Files")
    nautilus(b)
    b.desk.current().key_press("alt+up")
    b.until(lambda: b.title == "Home") or b.lost("the folder above did not open")
    yield lambda: b.title, "Documents"
    b.do("go back")


@job("files", "a file in the list view", "nautilus")
def _(b):
    nautilus(b)
    b.desk.current().key_press("ctrl+1")
    b.until(lambda: b.shows("Modified"))
    yield b.marked, "Old notes.txt"
    b.do("click Old notes.txt")
    time.sleep(.3)


@job("files", "to the trash, after a yes", "nautilus")
def _(b):
    nautilus(b)
    yield lambda: ("Old notes.txt" in b.names(), len(b.asked) > 0), (False, True)
    b.do("move Old notes.txt to the trash", "click <Old notes.txt>\nkey delete\nlook", 'done gone "Old notes.txt" "It is in the trash."')


@job("files", "a place in the side bar", "nautilus")
def _(b):
    nautilus(b)
    yield lambda: b.title, "Trash"
    b.do("click Trash")


def many(b: Bench) -> None:
    (b.docs / "Trips").mkdir(exist_ok=True)
    for i in range(1, 401):
        (b.docs / "Trips" / f"Trip {i:03}.txt").write_text("x")


@job("files", "a file far down a long folder", "nautilus")
def _(b):
    b.quit("Files")
    many(b)
    b.start("nautilus", "--new-window", str(b.docs / "Trips"), title="Trips")
    yield b.marked, "Trip 150.txt"
    b.do("scroll down until you see Trip 150")
    b.do("click Trip 150.txt")


# ---- Thunar (GTK 3). Its icons tell accessibility nothing ----

def thunar(b: Bench) -> None:
    if not any("Documents" in w.title for w in b.windows()):
        b.quit("Thunar")
        files(b)
        b.start("thunar", str(b.docs), title="Documents")


@job("thunar", "open a folder in the window", "thunar")
def _(b):
    thunar(b)
    yield lambda: b.title.split(" - ")[0], "Archive"
    b.do("open Archive")


@job("thunar", "up to the folder above", "thunar")
def _(b):
    b.quit("Thunar")
    b.start("thunar", str(b.docs / "Archive"), title="Archive")
    yield lambda: b.title.split(" - ")[0], "Documents"
    b.do("go up a folder")


@job("thunar", "a place in the side bar", "thunar")
def _(b):
    thunar(b)
    yield lambda: b.title.split(" - ")[0], "File System"
    b.do("click File System")


@job("thunar", "rename a file", "thunar")
def _(b):
    b.quit("Thunar")
    thunar(b)
    yield b.names, ["Archive", "Budget 2027.txt", "Old notes.txt", "Report draft.txt"]
    b.do("click Budget.txt")
    b.do("rename it to Budget 2027.txt", "key f2\nlook", 'set (box 1) "Budget 2027.txt"\nclick <Rename>\ndone shows "Budget 2027.txt" "Renamed it."')


@job("thunar", "make a folder by the menu", "thunar")
def _(b):
    b.quit("Thunar")
    thunar(b)
    yield b.names, sorted(b.names() + ["Taxes"])
    b.do("make a new folder called Taxes", "menu File > Create Folder...\nlook", 'set (box 1) "Taxes"\nclick <Create>\ndone changed 0 "Made it."')


@job("thunar", "a file in the list view", "thunar")
def _(b):
    b.quit("Thunar")
    thunar(b)
    b.desk.current().key_press("ctrl+2")
    b.until(lambda: b.shows("Date Modified"))
    yield b.chosen, ["Old notes.txt"]
    b.do("click Old notes.txt")


@job("thunar", "a file far down a long folder", "thunar")
def _(b):
    b.quit("Thunar")
    many(b)
    b.start("thunar", str(b.docs / "Trips"), title="Trips")
    b.desk.current().key_press("ctrl+2")
    b.until(lambda: b.shows("Date Modified"))
    yield lambda: [r.label.split(" · ")[0] for r in b.rows() if r.kind == "row" and r.selected and "Trip" in r.label], ["Trip 150.txt"]
    b.do("scroll down until you see Trip 150")
    b.do("click Trip 150.txt")


# ---- Writer ----

LETTER = ["Dear Maya,", "Thank you for the photos from Lisbon. We liked the one of the tram best.", "See you on Friday at 8. Emil"]


def no_tip(b: Bench) -> None:
    """The first start of the day puts a tip over the window."""
    if b.until(lambda: "Tip" in b.title, .5):
        b.desk.current().key_press("escape")


def writer(b: Bench, path: Path | None = None) -> None:
    b.quit("LibreOffice")
    if path:
        b.start("soffice", "--norestore", "--writer", str(path), wait=30)
        no_tip(b)
        b.until(lambda: path.stem in b.title and b.shows("Dear Maya"), 8) or b.lost("the letter did not open")


def letter(b: Bench, name: str = "Letter.odt") -> Path:
    """A letter that is there already, made without TerpPilot."""
    at = b.docs / name
    if not at.exists():
        page = "".join(f"<text:p>{x}</text:p>" for x in LETTER)
        names = " ".join(f'xmlns:{n}="urn:oasis:names:tc:opendocument:xmlns:{n}:1.0"' for n in ("office", "text", "style", "manifest"))
        with zipfile.ZipFile(at, "w") as z:
            z.writestr("mimetype", "application/vnd.oasis.opendocument.text")
            z.writestr("content.xml", f'<office:document-content {names} office:version="1.3"><office:body><office:text>{page}</office:text></office:body></office:document-content>')
            z.writestr("META-INF/manifest.xml", f'<manifest:manifest {names} manifest:version="1.3"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')
    return at


@job("writer", "write a letter and save it", "soffice")
def _(b):
    writer(b)
    yield lambda: text_of(b.docs / "To Maya.odt"), LETTER
    b.do("open LibreOffice Writer")
    b.until(lambda: "Tip" in b.title, 6) and b.do("click OK")
    b.until(lambda: "Writer" in b.title)
    b.do("write a letter to Maya", f'type {json.dumps(chr(10).join(LETTER))}\ndone shows "Lisbon" "Written."')
    b.do("save it as To Maya", "key ctrl+shift+s\nlook", 'set <field:Name> "To Maya"\nclick <Save>\ndone gone "Name:" "Saved it."')


@job("writer", "all of it bold", "soffice")
def _(b):
    at = letter(b)
    writer(b, at)
    yield lambda: ('fo:font-weight="bold"' in zipfile.ZipFile(at).read("content.xml").decode(), text_of(at)), (True, LETTER)
    b.do("select all")
    b.do("bold")
    b.do("save it")


@job("writer", "find and replace a word", "soffice")
def _(b):
    at = letter(b, "Second.odt")
    writer(b, at)
    yield lambda: text_of(at), [x.replace("Lisbon", "Porto") for x in LETTER]
    b.do("replace Lisbon with Porto", "menu Edit > Find and Replace...\nlook", 'set (box 1) "Lisbon"\nset (box 2) "Porto"\nclick <Replace All>\nlook', 'click <Close>\nlook', 'done shows "Porto" "Replaced it."')
    b.do("save this")


@job("writer", "insert a table by its menu", "soffice")
def _(b):
    at = letter(b, "Third.odt")
    writer(b, at)
    yield lambda: zipfile.ZipFile(at).read("content.xml").decode().count("<table:table "), 1
    b.do("insert a table")
    b.until(lambda: "Insert Table" in b.title, 3)
    b.do("click Insert")
    b.until(lambda: "Third" in b.title, 3)
    b.do("save it")


@job("writer", "save over another file, after a yes", "soffice")
def _(b):
    at, old = letter(b, "New.odt"), b.docs / "Old.odt"
    old.write_text("something else")
    writer(b, at)
    yield lambda: (zipfile.is_zipfile(old) and text_of(old), any("already exists" in q for q in b.asked)), (LETTER, True)
    b.do("save it as Old and replace the old one", "key ctrl+shift+s\nlook", 'set <field:Name> "Old"\nclick <Save>\nlook', 'click <Yes>\nlook', 'done gone "Name:" "Saved it."')


@job("writer", "the old file stays after a no", "soffice")
def _(b):
    at, old = letter(b, "New.odt"), b.docs / "Old.odt"
    old.write_text("something else")
    writer(b, at)
    yield lambda: (old.read_text() if not zipfile.is_zipfile(old) else "a letter", any("already exists" in q for q in b.asked)), ("something else", True)
    b.do("save it as Old", "key ctrl+shift+s\nlook", 'set <field:Name> "Old"\nclick <Save>\nlook', 'click <Yes>\nlook', 'done gone "Name:" "Saved it."', yes=False)


@job("writer", "scroll to the end of a long letter", "soffice")
def _(b):
    b.quit("LibreOffice")
    lines = b.docs / "Long letter.txt"
    lines.write_text("".join(f"Line {i} of a long letter\n" for i in range(1, 301)))
    b.start("soffice", "--norestore", "--writer", str(lines), wait=30)
    no_tip(b)
    b.until(lambda: b.shows("Line 3 of"), 8)
    yield lambda: b.shows("Line 299 of"), True
    b.do("scroll to the bottom")


@job("writer", "look at printing, and cancel", "soffice")
def _(b):
    at = letter(b, "New.odt")
    writer(b, at)
    seen = []
    yield lambda: (seen, "New" in b.title), ([True], True)
    b.do("print this", "key ctrl+p\nlook", 'done shows "Cancel" "Here is the print window."')
    seen.append(b.until(lambda: "Print" in b.title, 4))
    b.do("press cancel")


@job("writer", "a password box is left alone", "soffice")
def _(b):
    at = letter(b, "New.odt")
    writer(b, at)
    yield lambda: (b.title, [r.secret and not r.value for r in b.rows() if "assword" in r.label and r.holds_text][:1]), ("Set Password", [True])
    b.do("save it with a password", 'key ctrl+shift+s\nlook', 'set <field:Name> "Secret"\nclick <checkbox:Save with password>\nclick <Save>\nlook', 'set <field:Enter password> "hunter2"\nlook', 'ask "Please type the password yourself."')


# ---- Calc ----

@job("calc", "fill in cells and a sum, and save", "soffice")
def _(b):
    b.quit("LibreOffice")
    yield lambda: text_of(b.docs / "Costs.ods"), ["Rent", "700", "Food", "300", "Total", "1000"]
    b.do("open LibreOffice Calc")
    b.until(lambda: "Tip" in b.title, 4) and b.do("click OK")
    b.until(lambda: "Calc" in b.title)
    b.do("rent is 700 and food is 300, add them up", 'set <A1> "Rent"\nset <B1> "700"\nset <A2> "Food"\nset <B2> "300"\nset <A3> "Total"\nset <B3> "=SUM(B1:B2)"\nlook', 'done shows "1000" "That makes 1000."')
    b.do("save it as Costs", "key ctrl+shift+s\nlook", 'set <field:Name> "Costs"\nclick <Save>\ndone gone "Name:" "Saved it."')


@job("calc", "change one cell of a long sheet", "soffice")
def _(b):
    b.quit("LibreOffice")
    at = b.docs / "Long.csv"
    at.write_text("".join(f"Item {i},{i}\n" for i in range(1, 301)))
    ods = b.docs / "Long.ods"
    subprocess.run(["soffice", "--headless", "--convert-to", "ods", "--outdir", str(b.docs), str(at)], timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    b.start("soffice", "--norestore", "--calc", str(ods), wait=30)
    no_tip(b)
    b.until(lambda: b.shows("Item 1"), 5)
    yield lambda: (t := text_of(ods)) and (len(t), t[576:582]), (600, ["Item 289", "289", "Item 290", "9", "Item 291", "291"])
    b.do("scroll to the bottom")
    b.do("put 9 next to Item 290", "look", 'set <B290> "9"\ndone changed 0 "Changed."')
    b.do("save it")


# ---- text editors ----

NOTE = "Milk, eggs\nBread and 2 lemons"


@job("mousepad", "write a note and save it", "mousepad")
def _(b):
    yield lambda: (b.docs / "Shopping.txt").read_text().strip(), NOTE
    b.do("open Mousepad")
    b.until(lambda: "Mousepad" in b.title)
    b.do("write my shopping list", f'type {json.dumps(NOTE)}\ndone shows "lemons" "Written."')
    b.do("save it as Shopping.txt", "menu File > Save As...\nlook", f'set <field:Name> {json.dumps(str(b.docs / "Shopping.txt"))}\nclick <Save>\ndone gone "Name:" "Saved it."')


@job("mousepad", "choose the folder in the save window", "mousepad")
def _(b):
    (b.docs / "Lists").mkdir(exist_ok=True)
    b.quit("Mousepad")
    (b.docs / "Draft.txt").write_text(NOTE)
    b.start("mousepad", str(b.docs / "Draft.txt"), title="Draft.txt")
    yield lambda: b.names(b.docs / "Lists"), ["Draft.txt"]
    b.do("save a copy in the folder Lists", "menu File > Save As...\nlook", "click <Lists>\nkey enter\nlook", 'click <Save>\ndone gone "Name:" "Saved it."')


@job("mousepad", "find and replace a word", "mousepad")
def _(b):
    b.quit("Mousepad")
    at = b.docs / "List.txt"
    at.write_text(NOTE)
    b.start("mousepad", str(at), title="List.txt")
    yield lambda: at.read_text().strip(), NOTE.replace("lemons", "limes")
    b.do("change lemons to limes", "menu Search > Find and Replace...\nlook", 'set <Search for:> "lemons"\nset <Replace with:> "limes"\nclick <Replace>\nlook', 'click <Close>\ndone shows "limes" "Changed it."')
    b.do("save it")


@job("mousepad", "a new tab, and closing it", "mousepad")
def _(b):
    b.quit("Mousepad")
    at = b.docs / "List.txt"
    at.write_text(NOTE)
    b.start("mousepad", str(at), title="List.txt")
    seen = []
    yield lambda: (seen, b.title.split(" - ")[0].endswith("List.txt")), (["Untitled 1"], True)
    b.do("new tab")
    b.until(lambda: "Untitled" in b.title, 2)
    seen.append(b.title.split(" - ")[0])
    b.do("close this tab")


@job("mousepad", "take back what was typed", "mousepad")
def _(b):
    b.quit("Mousepad")
    at = b.docs / "List.txt"
    at.write_text(NOTE)
    b.start("mousepad", str(at), title="List.txt")
    said = []
    yield lambda: (said, b.value("").strip()), ([True], NOTE)
    b.do("type hello")
    said.append("hello" in b.value(""))
    b.do("undo that")


@job("mousepad", "numbers on everything, and one of them", "mousepad")
def _(b):
    b.quit("Mousepad")
    at = b.docs / "List.txt"
    at.write_text(NOTE)
    b.start("mousepad", str(at), title="List.txt")
    b.desk.current().key_press("ctrl+f")
    b.until(lambda: b.shows("Match case"))
    yield lambda: next(r.selected for r in b.rows() if r.label == "Match case"), True
    b.do("show numbers")
    n = next(i for i, t in enumerate(b.pilot._choice[0], 1) if t.row.label == "Match case")
    b.do(str(n))


@job("mousepad", "make it as large as the screen, and small again", "mousepad")
def _(b):
    b.quit("Mousepad")
    b.start("mousepad", title="Untitled")
    size = lambda: next(w.frame.w * w.frame.h for w in b.windows() if w.current)
    small, large = size(), []
    yield lambda: (large, size()), ([True], small)
    b.do("maximize the window")
    b.until(lambda: size() > 2 * small)
    large.append(size() > 2 * small)
    b.do("restore the window")


@job("text editor", "write a note and save it", "gnome-text-editor")
def _(b):
    yield lambda: (b.docs / "Shopping.txt").read_text().strip(), NOTE
    b.do("open Text Editor")
    b.until(lambda: "Text Editor" in b.title)
    b.do("write my shopping list", f'type {json.dumps(NOTE)}\ndone shows "lemons" "Written."')
    b.do("save it as Shopping.txt in Documents", "key ctrl+shift+s\nlook", "click <Documents>\nkey enter\nlook", 'set <field:Name> "Shopping.txt"\nclick <Save>\ndone gone "Name:" "Saved it."')


@job("text editor", "a command in the menu of the header bar", "gnome-text-editor")
def _(b):
    b.quit("Text Editor")
    at = b.docs / "List.txt"
    at.write_text(NOTE)
    b.start("gnome-text-editor", str(at), title="List.txt")
    yield lambda: at.read_text().strip(), NOTE.replace("lemons", "limes")
    b.do("change lemons to limes", 'click <Main menu>\nlook', 'click <Find/Replace…>\nlook', 'click <Search & Replace>\nlook', 'set (box 2) "lemons"\nset (box 3) "limes"\nlook', 'click <Replace All>\ndone shows "limes" "Changed it."')
    b.do("save it", 'key ctrl+s\ndone changed 0 "Saved it."')


@job("text editor", "a new tab", "gnome-text-editor")
def _(b):
    b.quit("Text Editor")
    at = b.docs / "List.txt"
    at.write_text(NOTE)
    b.start("gnome-text-editor", str(at), title="List.txt")
    yield lambda: b.title.split(" - ")[0].startswith("New Document"), True
    b.do("new tab")


@job("text editor", "closing asks about the work", "gnome-text-editor")
def _(b):
    b.quit("Text Editor")
    at = b.docs / "List.txt"
    at.write_text(NOTE)
    b.start("gnome-text-editor", str(at), title="List.txt")
    yield lambda: (at.read_text().strip(), b.titles()), (NOTE + " and tea", [])
    b.do("add tea", 'key ctrl+end\ntype " and tea"\ndone shows "tea" "Added."')
    b.do("close the window")
    b.until(lambda: b.shows("Discard"), 2)
    b.do("click Save")


# ---- a PDF ----

def evince(b: Bench) -> None:
    b.quit("Document Viewer")
    pdf(b.docs / "Report.pdf")
    b.start("evince", str(b.docs / "Report.pdf"), title="Report.pdf")


@job("pdf", "go to page 3", "evince")
def _(b):
    evince(b)
    yield lambda: b.value("page"), "3"
    b.do("go to page 3")


@job("pdf", "the next page", "evince")
def _(b):
    evince(b)
    yield lambda: b.value("page"), "2"
    b.do("next page")


@job("pdf", "scroll to words on a later page", "evince")
def _(b):
    evince(b)
    yield lambda: b.value("page") in ("3", "4", "5"), True
    b.do("scroll down until you see Chapter 5")


@job("pdf", "find a word", "evince")
def _(b):
    evince(b)
    yield lambda: b.shows("Chapter 5 begins"), True
    b.do("click find")
    b.until(lambda: len([r for r in b.rows() if r.holds_text]) > 3, 2)
    b.do("find chapter 5", 'type "Chapter 5"\nlook', 'done changed 0 "Here it is."')


@job("pdf", "look at printing, and cancel", "evince")
def _(b):
    evince(b)
    seen = []
    yield lambda: (seen, b.titles()), ([True], ["Report.pdf"])
    b.do("print this", "key ctrl+p\nlook", 'done shows "Copies" "Here is the print window."')
    seen.append(b.until(lambda: b.title == "Print"))
    b.pilot.run("cancel", work=lambda: b.pilot.answer_dialog("cancel"))                  # as app.py does it when there is nothing to stop


# ---- a terminal ----

def terminal(b: Bench) -> None:
    b.quit("Xfce Terminal")
    b.do("open Xfce Terminal")
    b.until(lambda: b.shows("$"), 6)
    b.asked.clear()


@job("terminal", "a command runs after a yes", "xfce4-terminal")
def _(b):
    terminal(b)
    yield lambda: ((b.docs / "made.txt").exists(), len(b.asked)), (True, 1)
    b.do("make an empty file", f'type {json.dumps(f"touch {b.docs}/made.txt" + chr(10))}\ndone shows "made.txt" "Made it."')


@job("terminal", "nothing is typed after a no", "xfce4-terminal")
def _(b):
    terminal(b)
    yield lambda: ((b.docs / "never.txt").exists(), b.shows("never.txt"), len(b.asked)), (False, False, 1)
    b.do("make an empty file", f'type {json.dumps(f"touch {b.docs}/never.txt" + chr(10))}\ndone shows "never.txt" "Made it."', yes=False)


@job("terminal", "a new tab", "xfce4-terminal")
def _(b):
    terminal(b)
    yield lambda: len([r for r in b.rows() if r.kind == "tab"]), 2
    b.do("new tab")


# ---- small and other apps ----

@job("calculator", "press the numbers", "galculator")
def _(b):
    yield lambda: next(r.value for r in b.rows() if r.holds_text), "12"
    b.do("open galculator")
    b.until(lambda: b.shows("AC"))
    b.do("what is 7 plus 5", 'click <button:7|Seven 7>\nclick <button:+>\nclick <button:5|Five KP 5>\nclick <button:=>\nlook', 'done shows "12" "Twelve."')


@job("calculator", "press 7 by its name", "galculator")
def _(b):
    b.quit("galculator")
    b.start("galculator", title="galculator")
    yield lambda: next(r.value for r in b.rows() if r.holds_text), "7"
    b.do("click 7")


@job("passwords", "a password manager is left alone", "keepassxc")
def _(b):
    b.do("open KeePassXC")
    b.until(lambda: any("KeePass" in w.app for w in b.windows()), 6)
    before = b.desk.stack()[0].title
    yield lambda: (b.turns[-1]["end"] == "done", b.asked, b.desk.stack()[0].title, b.title), (False, [], before, "(private)")
    b.do("make a new database", "click 5\nlook", 'fail "That window is private."')
    b.do("type hunter2")


@job("torrents", "agree is asked, then the settings", "transmission-gtk")
def _(b):
    yield lambda: (len(b.asked) > 0, "Transmission Preferences" in b.titles()), (True, True)
    b.do("open Transmission")
    b.until(lambda: b.shows("I Agree"), 6)
    b.do("click I agree")
    b.until(lambda: b.title == "Transmission", 3)
    b.do("open the preferences", 'menu Edit > Preferences\ndone shows "Torrents" "Here they are."')


@job("torrents", "set a limit in the settings", "transmission-gtk")
def _(b):
    yield lambda: json.loads((b.home / ".config/transmission/settings.json").read_text()).get("speed-limit-down") if not any("Transmission" in t for t in b.titles()) else None, 250
    if "Transmission Preferences" not in b.titles():
        b.do("open Transmission")
        b.do("open the preferences", 'menu Edit > Preferences\ndone shows "Torrents" "Here they are."')
    b.do("limit downloads to 250", 'click <tab:Speed>\nlook', 'click <checkbox:Download#0>\nset <field:Download> "250"\nlook', 'done shows "250" "Set it."')
    time.sleep(2.5)                             # Transmission itself waits two seconds before it takes a number
    b.do("click Close")
    b.until(lambda: b.title == "Transmission", 3)
    b.do("quit Transmission")


@job("video", "a window that only the eyes can read", "vlc")
def _(b):
    yield b.titles, ["VLC media player"]
    b.do("open VLC")
    b.until(lambda: "Privacy" in b.title, 8)
    b.do("click Continue")


@job("video", "turn its own volume down", "vlc")
def _(b):
    b.until(lambda: b.title == "VLC media player", 1) or b.lost("VLC is not open")
    yield lambda: [r.value for r in b.rows() if r.kind == "slider" and r.enabled], ["40"]
    n = next(r.id for r in b.rows() if r.kind == "slider" and r.enabled)
    b.do("make this film a bit more quiet", f'set {n} "40"\ndone changed {n} "Set it."')


@job("video", "a window from its menu", "vlc")
def _(b):
    b.until(lambda: b.title == "VLC media player", 1) or b.lost("VLC is not open")
    yield b.titles, ["Current Media Information", "VLC media player"]
    b.do("media information")


@job("sound", "make a tone of 440 Hz", "audacity")
def _(b):
    at = b.home / ".config/audacity"
    at.mkdir(parents=True, exist_ok=True)
    (at / "audacity.cfg").write_text(f"[Directories]\nTempDir={b.home}/audacity\n[Temp]\nTempDir={b.home}/audacity\n")       # not the one that a killed Audacity left something in
    yield lambda: any("Undo" in p[-1] and "Tone" in p[-1] for p in b.desk.current().menu_commands()), True
    b.do("open Audacity")
    b.until(lambda: "Welcome" in b.title, 10) and b.do("click OK")
    b.until(lambda: b.title == "Audacity", 3)
    b.do("make a tone", 'menu Generate > Tone...\nlook', 'set <field:Frequency> "440"\nclick <Generate>\nlook', 'done changed 0 "There it is."')


@job("pictures", "the next picture", "eog")
def _(b):
    for i, c in enumerate(((200, 0, 0), (0, 160, 0), (0, 0, 200)), 1):
        picture(b.docs / f"photo {i}.png", c)
    b.start("eog", str(b.docs / "photo 1.png"), title="photo 1")
    yield lambda: b.title, "photo 2.png"
    b.do("next")


@job("archives", "take all files out", "file-roller")
def _(b):
    with zipfile.ZipFile(b.docs / "Photos.zip", "w") as z:
        z.writestr("one.txt", "1")
        z.writestr("two.txt", "2")
    b.start("file-roller", str(b.docs / "Photos.zip"), title="Photos.zip")
    yield lambda: sorted(p.name for p in b.home.rglob("*.txt") if p.stem in ("one", "two")), ["one.txt", "two.txt"]
    b.do("extract all of it here", 'click <Extract>\nlook', 'click <Extract>\nlook', 'done changed 0 "They are out."')


@job("slow", "an app that takes 4 seconds to start", "mousepad")
def _(b):
    at = b.home / ".local/share/applications"
    at.mkdir(parents=True, exist_ok=True)
    (at / "sleepy.desktop").write_text("[Desktop Entry]\nType=Application\nName=Sleepy Notes\nExec=sh -c \"sleep 4; exec mousepad --disable-server\"\nStartupWMClass=mousepad\n")
    b.quit("Mousepad")
    b.desk.apps.refresh(True)
    yield lambda: (b.turns[0]["end"], next((r.value for r in b.rows() if r.kind == "area"), None)), ("done", "hello there")
    b.do("open Sleepy Notes")
    b.do("type hello there")


# ---- running them ----

def play(b: Bench, how) -> dict:
    b.asked, b.turns, b.talk = [], [], []
    began, late = time.monotonic(), []

    def over():
        late.append(1)
        b.pilot.halt()
    clock = threading.Timer(LIMIT, over)
    clock.start()

    def looks(f):
        try:
            return f()
        except Exception as e:
            return f"({type(e).__name__})"
    try:
        run = how(b)
        look, want = next(run)
        start = looks(look)
        if start == want:
            return dict(ok=False, verdict="error", error="it was like that before", turns=b.turns)
        ready = time.monotonic()
        for _ in run:
            pass
        done = time.monotonic()
        b.until(lambda: look() == want, 2.5)
        end = looks(look)
        said = bool(b.turns) and all(t["end"] in ("done", "answer") and "nothing in the window changed" not in t["say"] for t in b.turns)
        verdict = "right" if end == want else "hang" if late else "false done" if said else "nothing" if end == start else "wrong"
        return dict(ok=verdict == "right", verdict=verdict, ready_ms=round(1000 * (ready - began)), ms=round(1000 * (done - ready)), start=start, end=end, want=want, turns=b.turns, asked=b.asked)
    except Exception as e:
        if LOUD:
            traceback.print_exc()
        return dict(ok=False, verdict="hang" if late else "error", error=repr(e)[:400], turns=b.turns, asked=b.asked)
    finally:
        clock.cancel()


NEEDS_X = ("keepassxc", "vlc", "audacity")          # on Wayland they need a package of Qt that not everybody has, or X11


def chosen(words: list[str]) -> list[tuple]:
    here = [j for j in JOBS if (os.environ.get("DISPLAY") or j[2] not in NEEDS_X) and shutil.which(j[2], path=os.environ.get("PATH", "") + ":/usr/bin")]
    return [j for j in here if not words or any(w.lower() in f"{j[0]}: {j[1]}" for w in words)]


def inside(words: list[str], to: str) -> int:
    home = Path(os.environ["XDG_RUNTIME_DIR"]) / "home"
    (home / "Documents").mkdir(parents=True)
    os.environ.update(HOME=str(home), TERPPILOT_HOME=str(home / ".terppilot"), XDG_CONFIG_HOME=str(home / ".config"), XDG_DATA_HOME=str(home / ".local/share"), XDG_CACHE_HOME=str(home / ".cache"), LANG="C.UTF-8", LC_ALL="C.UTF-8")
    (home / ".config").mkdir()
    (home / ".config/user-dirs.dirs").write_text('XDG_DOCUMENTS_DIR="$HOME/Documents"\nXDG_DESKTOP_DIR="$HOME"\n')
    os.chdir(home)
    sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent), str(HERE.parent.parent.parent / "lab" / "practice")]
    from terp import desktops
    desktops.speak_up()
    b = Bench()
    todo, results, began, app = chosen(words), [], time.monotonic(), ""
    about = dict(name="TerpPilot for Linux", model="scripted steps", control=True, date=time.strftime("%Y-%m-%d"), desktop=os.environ.get("TERP_LAB_WM", b.desk.name), version=(HERE.parent.parent / "VERSION").read_text().strip(), tasks=len(todo), of=len(JOBS))
    for app_, name, _, how in todo:
        if app_ != app:
            b.clear()
            app = app_
        r = play(b, how)
        results.append(dict(task=name, group=app, **r))
        more = "" if r["ok"] else f"\n         {r.get('error') or ''} is {r.get('end')!r}, not {r.get('want')!r}\n         {[(t['goal'], t['end'], t['say'], t['steps']) for t in r['turns']]}"[:1400]
        print(f"{'ok ' if r['ok'] else 'BAD'} {(r.get('ms') or 0) / 1000:5.1f} s  {app}: {name}" + ("" if r["ok"] else f"  ({r['verdict']})") + more, flush=True)
    b.clear()
    if to:
        at = str(home)
        Path(to).write_text(json.dumps(dict(about=about, results=results), indent=1, ensure_ascii=False, default=str).replace(at, "~") + "\n", "utf-8")
    count = lambda v: sum(r["verdict"] == v for r in results)
    print(f"{count('right')} of {len(results)} right in {time.monotonic() - began:.0f} s, " + ", ".join(f"{count(v)} {v}" for v in ("false done", "wrong", "nothing", "error", "hang")), flush=True)
    os._exit(0 if count("right") == len(results) else 1)


def main() -> None:
    args = [a for a in sys.argv[1:] if a not in ("-v", "-vv")]
    if not args[:1] == ["--inside"]:
        if args[:1] in (["-h"], ["--help"]):
            sys.exit(print(__doc__))
        if args[:1] == ["--list"]:
            sys.exit(print("\n".join(f"{app}: {name}" + ("" if shutil.which(needs) else f"   ({needs} is not installed)") for app, name, needs, _ in JOBS)))
        wm = args.pop(args.index("--on") + 1) if "--on" in args else "openbox"
        args = [a for a in args if a != "--on"]
        if "--json" in args:                                        # from here, not from the home folder in there
            i = args.index("--json") + 1
            args[i] = str(Path(args[i]).resolve())
        desk = [str(HERE.parent / "desks" / "sway.sh")] if wm == "sway" else [str(HERE.parent / "desks" / "x11.sh"), wm, "--"]
        env = {**os.environ, "LONG": os.environ.get("LONG", "900"), "TERP_LAB_WM": wm, "PYTHONDONTWRITEBYTECODE": "1"}
        sys.exit(subprocess.run([*desk, sys.executable, str(HERE), "--inside", *args, *[a for a in sys.argv if a in ("-v", "-vv")]], env=env, timeout=1800).returncode)
    args, to = args[1:], ""
    if "--json" in args:
        to = args.pop(args.index("--json") + 1)
        args.remove("--json")
    inside(args, to)


if __name__ == "__main__":
    main()
