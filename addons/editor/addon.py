"""Works the code editor in front through its own keys, buttons and menus: "go to line forty two", "comment this out", "rename it to user count".

Everything goes through host.step, so TerpPilot asks wherever it would ask anyway. What this adds: which key does it in which editor (keys.py), whether the
cursor is in the code at all, and a look at what came of it. No text is typed before the box that it is for was seen: otherwise it would stand in the code.
"""
import collections
import re
import threading
import time

from .keys import FOR, HERE, LOOKS, MOVES, which
from .words import MOST, meant, number

BOXES = {"Edit", "ComboBox"}
SHELL = re.compile(r"terminal(?: \d+)?(?:[, ]|$)", re.I)      # "Terminal 1, pwsh". A file terminal.py is none
CLOSED = re.compile(r"editor is not accessible", re.I)      # what VS Code calls the code while no screen reader is in use
LOUD = re.compile(r"ctrl\+[cdsyz]\b")                       # in a terminal: end the program, close the shell, freeze it, paste, put it to sleep
VIM = re.compile(r"-- ?(?:NORMAL|INSERT|VISUAL|REPLACE)\b")
QUICK = re.compile(r"Type (?:the|a) (?:line|name)\b|Search files\b|Go to (?:line|symbol)\b", re.I)       # how VS Code names its box at the top, whatever it is asking for. "Type a message" is a chat
PLACE = re.compile(r"\bLn\s*:?\s*(\d[\d,.]*)|\bLine (\d+), Column")
PANEL = re.compile(r"\bDeveloper (?:PowerShell|Command Prompt)\b|\bTerminal\b")
CLOCK = re.compile(r"(?<![\d:])(\d+):\d+(?![\d:])")        # how JetBrains says it. A time of day looks the same, so it only counts for the line he wanted
FOUND = re.compile(r"\b[\d,.]+ results? in [\d,.]+ files?\b|\bNo results found\b", re.I)
REFERENCES = re.compile(r"\b(?:(?:[\d,]+|no) references?|(?<=Found )[\d,]+ symbols?)(?: in [\d,]+ files?)?\b|\bReferences \(\d+\)", re.I)
CHANGE = re.compile(r"(\d+) of (\d+)(?: changes?)?", re.I)
RENAMED = re.compile(r"Successfully renamed '[^'\n]*' to '([^'\n]*)'")       # what VS Code tells a screen reader
UNNAMED = re.compile(r"Rename failed to \w+ edits|\bNo result\.|error occurred while resolving rename")
RUNNING = re.compile(r"\((?:Debugging|Running)\) - ")          # in the title of Visual Studio
BAD = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]")
flat = lambda x: re.sub(r"[\s_-]+", "", str(x)).casefold()
bare = lambda x: re.sub(r"^[\w /]+: ", "", str(x)).strip().casefold()          # "View: Split Editor" is found as "Split Editor"
spoken = lambda keys: " and then ".join(re.sub(r"\b[a-z]\b|\bf\d+\b", lambda m: m[0].upper(), k.replace("+", " ")) for k in keys.split())


class Task(str):
    """Choosing a task in the editor is not proof that it succeeded."""
    verdict = "editor", "unknown", 0


class Addon:
    DO = {"editor"}
    PROOF = "the editor took the key or the command"         # where it saw no more than that, it says what it pressed and claims nothing
    WHOLE = True        # keep the spelling in userCount and lib/cart.js
    PROMPT = """
    The code editor in front (VS Code, Cursor, JetBrains, Visual Studio, Sublime Text, Notepad++). Not for browsers or other apps.
    {"do":"editor","act":"line","n":42}
    {"do":"editor","act":"file","what":"main.py"}      a file, only by its exact name. symbol: a function or class, the same. A name only heard: codefind, if there is one
    {"do":"editor","act":"search","what":"fetchUser"}  shows that text in all files
    {"do":"editor","act":"rename","to":"userCount"}    the symbol at the cursor, written as the code writes its names
    {"do":"editor","act":"new_terminal"}              a new integrated terminal, not the panel toggle
    {"do":"editor","act":"accept"}                    keeps one visible agent edit. "reject" throws it away. Never all edits or a merge
    {"do":"editor","act":"command","what":"Join Lines"}  one from its command palette
    {"do":"editor","act":"definition"}                 also implementation, references, next_error, previous_error, breakpoint, debug (starts the debugger), go_on, stop, over, into, out, comment, uncomment, format, fold, unfold, fold_all, unfold_all, duplicate, up, down, delete, next_match, all_matches, split, next_tab, previous_tab, terminal, palette, back, forward, save_all, close
    They work where the cursor is. End with done and no expect: the user is told what was seen. If it fails, tell him why and do not press again.
    """

    def __init__(self, host):
        self.host, self.over = host, threading.Event()

    def stop(self):
        self.over.set()

    close = stop

    def quick(self, text, window):
        return meant(text) if window is not None and which(window) else None

    def told(self, step):
        what = FOR.get(str(step.get("act")), "")
        return f"In the editor: {what}" if what else "Worked in the editor"

    # ---- looking ------------------------------------------------------------
    def rows(self, window):
        return [dict(r, id=i) for i, r in window.rows.items()]

    def until(self, look, wait):
        """What look() gives, as soon as it gives something. It reads the window itself."""
        end = time.monotonic() + wait
        while True:
            if self.over.is_set():
                raise RuntimeError("stopped")
            if (got := look()) or time.monotonic() > end:
                return got
            self.over.wait(.08)

    def cursor(self, window):
        """What has the keyboard, as far as the window says. Only VS Code and its children do."""
        return next((r for r in self.rows(window) if r.get("focused")), None)

    def where(self, ed, window):
        """code, terminal, box (with its name), or nothing when it cannot be seen."""
        at = self.cursor(window)
        if not at:
            return "", ""
        label = str(at.get("label") or "")
        if SHELL.match(label):
            return "terminal", label
        file = self.file(ed, window)
        if at["role"] in BOXES and (CLOSED.search(label) or file and re.match(re.escape(file) + r"(?:[,\s]|$)", label, re.I)):
            return "code", label
        return ("box", label) if at["role"] in BOXES else ("", "")

    def file(self, ed, window):
        """The file that is showing, as far as the title says it: "\u25cf main.py - shop - Visual Studio Code"."""
        parts = re.split(r" [-\u2013\u2014] ", str(window.title or ""))
        if ed.kind == "wpf" or ed.kind == "java" and len(parts) < 2:
            return ""                           # Visual Studio's title has only the project
        name = parts[-1 if ed.kind == "java" else 0].strip("\u25cf*\u2022 ")
        name = re.sub(r" \(.*\)$| \u2022.*$", "", name) if ed.kind == "sublime" else re.sub(r" \[.*\]$", "", name)
        return re.split(r"[/\\]", name)[-1].strip()[:80]

    def line(self, ed, window, want=None):
        text = str(window.text or "")
        if ed.kind == "java":
            return want if want and any(int(x) == want for x in CLOCK.findall(text)) else None
        bar = [m for r in self.rows(window) if r["role"] == "Button" and (m := PLACE.match(str(r.get("label") or "")))] if ed.kind == "page" else list(PLACE.finditer(text))       # the code itself can say "Ln 42", too
        return int(re.sub(r"\D", "", bar[-1][1] or bar[-1][2])) if bar else None

    def place(self, ed, window):
        window.read()
        return self.file(ed, window), self.line(ed, window)

    def button(self, window, names):
        """The one button of that name: "Step Over (F10)". With several of them, as in a split editor, nobody knows which is meant."""
        hits = [r for r in self.rows(window) if r["role"] in ("Button", "TabItem") and re.match(rf"(?:{names})(?: *[(\[]|$)", str(r.get("label") or ""), re.I) and r.get("enabled") is not False]
        return hits[0] if len(hits) == 1 else None

    # ---- doing --------------------------------------------------------------
    def serve(self, step, window):
        self.over.clear()
        act = str(step.get("act") or "").strip().casefold().replace(" ", "_")
        if act not in FOR:
            raise RuntimeError("I do not know that one for a code editor")
        ed = which(window) if window is not None else None
        if ed is None:
            raise RuntimeError("the window in front is not a code editor I know")
        if act in ("accept", "reject") and ed.kind == "page":
            return self.change(window, act)
        way = ed.ways.get(act)
        if way is None:
            raise RuntimeError("Rider can have the keys of three different programs, and I cannot see which ones yours has, so I pressed nothing" if ed.name.startswith("Rider") else
                               f"I know no key in {ed.name} to {FOR[act]}")
        window.read()
        if getattr(window, "term", None):
            raise RuntimeError("that window is a terminal")
        self.title, self.was = window.title, (self.file(ed, window), self.line(ed, window))
        at, label = self.where(ed, window)
        if act in HERE:
            if at == "terminal":
                raise RuntimeError(f"the cursor is in the terminal of {ed.name}, not in your code, so I pressed nothing. Click into the code first")
            if at == "box":
                raise RuntimeError(f"the cursor is not in your code but in {' '.join(label.split())[:40] or 'another box'}, so I pressed nothing. Click into the code first")
            if VIM.search(str(window.text or "")) and way["keys"]:
                raise RuntimeError(f"{ed.name} works with the keys of Vim right now, where the usual ones do something else, so I pressed nothing")
        if act in ("line", "file", "symbol", "search", "rename", "command"):
            return getattr(self, "to_" + act)(ed, window, way, step)
        if act in ("debug", "go_on", "stop", "over", "into", "out"):
            note = Task(self.program(ed, window, act, way))
            if act == "stop":
                note.verdict = "editor", "stopped", 0
            return note
        doubt = (act in HERE or act == "save_all") and not at and ed.shell and (ed.kind != "wpf" or PANEL.search(str(window.text or "")))
        if doubt and ed.kind != "page" and "ctrl+d" in way["keys"].split():       # TerpPilot asks about that key itself, outside of a page. One question is enough
            way = dict(way, careful=True)
        elif doubt and LOUD.search(way["keys"]) and not self.ask(window, f"Press {spoken(way['keys'])} in {ed.name} to {FOR[act]}. I cannot see where the cursor is, and in a terminal that key can end or freeze a program"):
            return self.host.result("declined", "Nothing was pressed.")
        if act == "terminal" and at == "terminal":
            return self.host.result("nothing", "The terminal is open already.")
        if act == "close" and ed.kind == "page" and at != "code":
            way = dict(way, keys="")            # ctrl+w closes the whole window when no file has the keyboard
        if act == "references":
            old = REFERENCES.findall(str(window.text or ""))
            done = self.press(ed, window, act, way)
            def found():
                window.read()
                now = REFERENCES.findall(str(window.text or ""))
                return next((x for x in now if now.count(x) > old.count(x)), None)
            count = self.until(found, 1.5)
            return self.host.result("done", f"{ed.name} shows {count}.", str(count)) if count else self.host.result("unsure", f"{done}, but I cannot see a new count.")
        return self.after(ed, window, act, self.press(ed, window, act, way))

    def change(self, window, act):
        """A single hunk, never a file, merge conflict, chat approval or ordinary Undo."""
        def counts():
            window.read()
            return [int(m[2]) for r in self.rows(window) if r["role"] in ("Button", "Text") and (m := CHANGE.fullmatch(str(r.get("label") or "")))]
        before = counts()
        buttons = collections.defaultdict(list)
        for row in self.rows(window):
            if row["role"] == "Button" and row.get("enabled") is not False:
                label = re.sub(r" \((?:(?:Ctrl|Alt|Shift)\+)+\w+\)$", "", str(row.get("label") or ""), flags=re.I)
                buttons[label.casefold()].append(row)
        # VS Code's short titles "Keep"/"Undo" are identical for a hunk and the entire file.
        pairs = [("keep this change", "undo this change"), ("keep change", "undo change"), ("accept change", "reject change")]
        choices = [buttons[keep if act == "accept" else undo][0] for keep, undo in pairs if len(buttons[keep]) == len(buttons[undo]) == 1]
        if len(choices) != 1 or len(before) > 1:
            raise RuntimeError("I cannot see one pair of buttons for this change. Show the edit in the file first")
        hit = choices[0]
        self.host.step(dict(do="click", id=hit["id"], careful=True), window)
        if before and self.until(lambda: counts() == [before[0] - 1], .7):
            return self.host.result("done", f"Clicked {hit['label']}. {before[0] - 1} changes left.", "change count decreased")
        return self.host.result("unsure", f"Clicked {hit['label']}, but I cannot verify the change.")

    def ask(self, window, what):
        """His yes, for this window as it is now."""
        ed, was = which(window), window.title
        at = self.where(ed, window)
        if not self.host.approve(BAD.sub(" ", what)):
            return False
        window.read()
        if window.title != was or self.where(ed, window) != at or self.over.is_set():
            raise RuntimeError("the editor changed while I asked, so I did nothing")
        return True

    def keys(self, window, keys, careful=False):
        """careful: ctrl+d gets a question in any case, also where TerpPilot would have none."""
        for n, one in enumerate(keys.split()):
            try:
                if self.over.is_set():
                    raise RuntimeError("stopped")
                self.host.step({"do": "key", "keys": one, **({"careful": True} if careful and one == "ctrl+d" else {})}, window)
            except Exception:
                if n:                           # else the editor goes on waiting for the second one, and takes his next key for it
                    self.leave(window)
                raise

    def press(self, ed, window, act, way):
        """The first way that can be gone: the key, the button, the menu, its list of commands. Says what was done."""
        if way["keys"]:
            try:
                self.keys(window, way["keys"], way.get("careful"))
                return f"Pressed {spoken(way['keys'])} to {FOR[act]}" + (", which is one key for both ways" if act in ed.toggles else "")
            except Exception as e:              # in a page TerpPilot can press only some keys. It says so before anything was sent
                if ed.kind != "page" or "cannot be pressed here" not in str(e):
                    raise
        if way["button"] and (hit := self.button(window, way["button"])):
            self.host.step({"do": "click", "id": hit["id"]}, window)
            return f"Clicked {hit['label'].split(' (')[0]}"
        if way["menu"]:
            bar = [r for r in self.rows(window) if r["role"] == "MenuItem" and str(r.get("label") or "").strip().casefold() == way["menu"][0].casefold()]
            if len(bar) == 1:
                try:
                    self.host.step({"do": "menu", "id": bar[0]["id"], "path": list(way["menu"][1:])}, window)
                    return f"Chose {way['menu'][-1]} from the {way['menu'][0]} menu" + (", which goes both ways" if act == "uncomment" or act == "comment" else "")
                except Exception as e:          # it never opened, so nothing was chosen
                    if "no menu came up" not in str(e):
                        raise
                    window.read()
        if way["command"]:
            return f"Chose {self.run(ed, window, way['command'], act not in LOOKS)} from the list of commands"
        raise RuntimeError(f"I found no way to {FOR[act]} in {ed.name}")

    def after(self, ed, window, act, done):
        """What can be seen of it. The code itself is painted, so of a change in it nothing is claimed: only what was pressed."""
        if act in MOVES:
            now = self.until(lambda: (p := self.place(ed, window)) != self.was and p, 1.2)
            if now:
                return self.host.result("done", f"You are in {now[0] or 'another place'}{f', line {now[1]}' if now[1] else ''}.", "editor location changed")
            if self.was[1] is None:
                return self.host.result("unsure", f"{done} in {ed.name}, which does not show me the line you are in.")
            return self.host.result("unsure", f"{done} in {ed.name}, but as far as I can see you are still in the same place.")
        if act == "save_all" and "\u25cf" in self.title:
            if not self.until(lambda: window.read() is not None and "\u25cf" not in window.title, 1.5):
                raise RuntimeError(f"{ed.name} still marks this file as not saved")
            if self.file(ed, window) != self.was[0]:         # the mark is gone because another file shows now
                return self.host.result("unsure", f"{done} in {ed.name}, but another file shows now, so I cannot see whether {self.was[0] or 'it'} is saved.")
            return self.host.result("unsure", f"{self.was[0] or 'This file'} is saved. {ed.name} was told to save the others as well, but those I cannot see.")
        if act == "close":
            gone = self.until(lambda: window.read() is not None and (self.file(ed, window) != self.was[0]), 1)       # only a mark for "not saved" is no other file
            return self.host.result("done", f"{self.was[0]} is closed.", "active file changed") if gone and self.was[0] else f"{done} in {ed.name}. If something in it was not saved, {ed.name} asks you about that itself."
        if act in ("terminal", "new_terminal") and ed.kind == "page":
            return self.host.result("done", "The terminal is open.", "terminal focused") if self.until(lambda: window.read() is not None and self.where(ed, window)[0] == "terminal", 1.5) else self.host.result("unsure", f"{done}, but I do not see the cursor in it.")
        return f"{done} in {ed.name}."

    # ---- running the program ------------------------------------------------
    def runs(self, ed, window):
        """Is a program being debugged? Nothing when that cannot be seen."""
        if ed.kind == "page":
            return any(r["role"] == "Button" and re.match(r"Step Over\b", str(r.get("label") or ""), re.I) for r in self.rows(window))       # it is there all the time. A coding agent has a Continue as well, and that one lets it run things
        return bool(RUNNING.search(str(window.title or ""))) if ed.kind == "wpf" else None

    def program(self, ed, window, act, way):
        on = self.runs(ed, window)
        if act == "debug":
            if on:
                raise RuntimeError(f"{ed.name} is debugging already. Say continue debugging, or stop debugging")
            if not self.ask(window, f"Start debugging in {ed.name}. That runs the program that is open: {' '.join(str(window.title).split())[:90]}"):
                return self.host.result("declined", "Nothing was started.")
            if self.runs(ed, window):
                raise RuntimeError("it was started meanwhile, so I did nothing")
        elif on is False:                       # in Visual Studio these keys would start the program, and F11 is full screen in VS Code
            raise RuntimeError(f"I see nothing being debugged in {ed.name}, so I pressed nothing")
        elif act == "go_on" and ed.kind == "page" and self.button(window, "Pause"):
            raise RuntimeError("the program is running already")
        elif act == "stop" and not self.ask(window, f"Stop debugging in {ed.name}. The program that runs there ends, and that cannot be undone"):
            return self.host.result("declined", "It goes on.")
        done = self.press(ed, window, act, way)
        if act not in ("debug", "stop") or on is None:
            return f"{done} in {ed.name}."
        if self.until(lambda: window.read() is not None and self.runs(ed, window) == (act == "debug"), 6):
            return self.host.result("done", "It is debugging." if act == "debug" else "Debugging has stopped.", "debug state changed")
        return self.host.result("unsure", f"{done} in {ed.name}, but I do not see yet that it {'started' if act == 'debug' else 'stopped'}. It may be building, or asking you something.")

    # ---- its boxes ----------------------------------------------------------
    def text(self, step, key="what"):
        """What he wants typed, as one plain line."""
        x = str(step.get(key) or "")
        if BAD.search(x):
            raise RuntimeError("there are characters in that which cannot be seen, so I typed nothing")
        x = " ".join(x.split())
        if not x or len(x) > 200:
            raise RuntimeError("that is too long to type into a box" if x else "say for what")
        return x

    def quickly(self, ed, window, keys, text):
        """VS Code's box at the top: opens it, makes sure that it has the cursor, and types. Gives what it offers."""
        prefix = {"ctrl+g": ":", "ctrl+shift+o": "@", "ctrl+shift+p": ">"}.get(keys, "")
        self.keys(window, keys)

        def picker():
            window.read()
            at = self.cursor(window)
            if not at:
                return None
            if at["role"] in BOXES and self.where(ed, window)[0] == "box" and QUICK.match(str(at.get("label") or "")):
                return at
            # With an active suggestion, Chromium reports focus on the list item.
            # Address only the named input immediately above it, never type blindly.
            if at["role"] == "ListItem" and (area := at.get("at")):
                boxes = [r for r in self.rows(window) if r["role"] in BOXES and QUICK.match(str(r.get("label") or ""))
                         and (rect := r.get("at")) and 0 <= area[1] - rect[3] < 80 and rect[0] < area[2] and rect[2] > area[0]]
                if len(boxes) == 1:
                    return boxes[0]

        box = self.until(picker, 2)
        if not box or str(box.get("value") or "").strip() != prefix:
            raise RuntimeError(f"the box for that did not come up in {ed.name}, so I typed nothing")
        had = [str(r.get("label")) for r in self.offers(window)]
        if box.get("focused"):
            self.host.step({"do": "type", "text": text}, window)
        else:
            self.host.step({"do": "set", "id": box["id"], "value": prefix + text}, window)
        last = [None]

        def settled():                          # it looks while he types, so what it offers has to stand still first
            at = picker()
            if not at or at.get("label") != box.get("label") or str(at.get("value") or "").strip() != prefix + text:
                raise RuntimeError("the editor box changed or lost focus, so I chose nothing")
            now = [str(r.get("label")) for r in self.offers(window)]
            same, last[0] = now == last[0], now
            return same and now != had and now
        self.until(settled, 2.5)
        return self.offers(window)

    def offers(self, window):
        """The entries under that box, top to bottom."""
        rows = [r for r in self.rows(window) if r["role"] == "ListItem" and str(r.get("label") or "").strip()]
        return sorted(rows, key=lambda r: (r.get("at") or (0, 0))[1])

    def leave(self, window):
        try:
            self.host.step({"do": "key", "keys": "escape"}, window)
        except Exception:                       # it only tidies up behind something that did not work
            pass

    def run(self, ed, window, name, careful=True):
        """One entry of the list of commands, by its own name. Asked about, because a command can do anything, but for the ones in LOOKS under exactly the name that the editor gives them."""
        hits = self.quickly(ed, window, ed.ways["palette"]["keys"], name)
        fits = [r for r in hits if (bare(r["label"]) + ",").startswith(bare(name) + ",")]          # its key stands behind it
        fits = fits if len(fits) < 2 else [r for r in fits if str(r["label"]).casefold().startswith(name.casefold())]
        if len(fits) != 1:
            self.leave(window)
            near = list(dict.fromkeys(str(r["label"]).split(",")[0][:50] for r in hits))[:3]
            raise RuntimeError(f"{ed.name} has no command called {name[:60]}" + (f". It offers {', '.join(near)}" if near else ""))
        try:
            careful = careful or not (str(fits[0]["label"]) + ",").casefold().startswith(name.casefold() + ",")         # "Evil: Rename Symbol" is one of an extension
            self.host.step({"do": "click", "id": fits[0]["id"], **({"careful": True} if careful else {})}, window)
        except PermissionError:
            self.leave(window)
            raise
        return name[:80]

    def dialog(self, ed, window, act, keys, text, box=".", go=""):
        """The other editors: opens the box, finds it, fills it in and presses its button. Gives whether a button was there. A box that cannot be seen gets nothing."""
        count = lambda x: collections.Counter((r["role"], r.get("label")) for r in self.rows(x) if r["role"] in BOXES)      # their numbers move when something comes up
        old = count(window)
        self.keys(window, keys)

        def new():
            for x, mine in ((window, True), (self.front(window), False)):
                if x is None:
                    continue
                x.read()
                now = count(x)
                rows = [r for r in self.rows(x) if r["role"] in BOXES and r.get("enabled") is not False and not r.get("is_password") and (not mine or now[r["role"], r.get("label")] > old[r["role"], r.get("label")])]
                rows = [r for r in rows if re.search(box, str(r.get("label") or ""), re.I)] or (rows if len(rows) == 1 and not mine else [])
                if len(rows) == 1:
                    return x, rows[0]
        hit = self.until(new, 2)
        if not hit:
            raise RuntimeError(f"I pressed {spoken(keys)} to {FOR[act]}, but I cannot see the box in {ed.name}, so I typed nothing. If it is open, type {text[:40]} yourself")
        x, row = hit
        self.host.step({"do": "set", "id": row["id"], "value": text}, x)
        x.read()
        button = go and next((r for r in self.rows(x) if r["role"] == "Button" and re.fullmatch(go, str(r.get("label") or "").replace("&", ""), re.I) and r.get("enabled") is not False), None)
        if button:
            self.host.step({"do": "click", "id": button["id"]}, x)
        return bool(button), x

    def front(self, window):
        """The window in front, if the key has opened one of its own and it belongs to the same program."""
        x = self.host.desktop.current() if self.host.desktop else None
        return x if x is not None and x.at.get("window_id") != window.at.get("window_id") and x.at.get("pid") == window.at.get("pid") else None

    def to_line(self, ed, window, way, step):
        n = step.get("n") if step.get("n") is not None else step.get("what")
        n = n if type(n) is int else number(n or "")
        if not n or not 0 < n <= MOST:
            raise RuntimeError("say which line")
        clock = ed.kind == "java" and self.line(ed, window, n)          # "10:30" stood there before, so it will not prove line 10
        if ed.kind == "page":
            hit = next((r for r in self.quickly(ed, window, way["keys"], str(n)) if re.search(r"\bgo to line \d", str(r["label"]), re.I)), None)
            if hit and not re.search(rf"\bgo to line {n}\b", str(hit["label"]), re.I):
                shown = re.search(r"\bgo to line (\d+)", str(hit["label"]), re.I)[1]
                self.leave(window)
                raise RuntimeError(f"{ed.name} shows line {shown}, not {n}. The file may be shorter")
            self.host.step({"do": "click", "id": hit["id"]} if hit else {"do": "key", "keys": "enter"}, window)
        else:
            pressed, x = self.dialog(ed, window, "line", way["keys"], str(n), r"\bline\b|want to go", r"go|go to|ok")
            if not pressed:
                self.host.step({"do": "key", "keys": "enter"}, x)
        now = None if clock else self.until(lambda: window.read() is not None and self.line(ed, window, n) == n and n, 1.5) or self.line(ed, window)
        if now and now != n:
            raise RuntimeError(f"{ed.name} shows line {now}, not {n}. The file may be shorter")
        return self.host.result("done", f"You are at line {n}.", str(n)) if now else self.host.result("unsure", f"I told {ed.name} to go to line {n}, but it does not show me where it is.")

    def to_file(self, ed, window, way, step, act="file"):
        said = self.text(step)
        want = re.sub(r"[^\w./\\+-]+", "", re.sub(r" dot (?=\w)", ".", said))          # > runs a command there, @ and # look for symbols, "task " starts one
        want = want.lstrip("+-") if act == "file" else re.sub(r"[^\w.]", "", want)
        if not re.search(r"\w", want):
            raise RuntimeError("say the name")
        if ed.kind != "page":
            _, x = self.dialog(ed, window, act, way["keys"], want)
            self.host.step({"do": "key", "keys": "enter"}, x)
            window.read()
            return f"You are in {self.file(ed, window)}." if act == "file" and flat(re.split(r"[/\\]", want)[-1]) in flat(self.file(ed, window)) else f"I looked for {want[:60]} in {ed.name}. Check whether it is the right one."
        hits = self.quickly(ed, window, way["keys"], want)
        def name(row):
            label = str(row["label"]).split(",")[0].strip()
            # Quick Open uses "file.js lib, recently opened"; symbols use "name (function)".
            return re.sub(r" \([^()]+\)$", "", label) if act == "symbol" else label.split(" ", 1)[0]
        last = flat(re.split(r"[/\\]", want)[-1])
        fits = [r for r in hits if last in flat(name(r))]
        exact = [r for r in fits if flat(name(r)) in (last, flat(want))]
        if act == "symbol":
            exact = [r for r in exact if name(r) == want] or exact
            fits = exact
        folder = flat(want)[:-len(last)].strip("/\\") if act == "file" and last else ""
        if folder:
            def parent(row):
                tail = str(row["label"])[len(name(row)):].lstrip(", ").split(",")[0]
                return flat(tail).replace("\\", "/")
            exact = [r for r in exact if folder.replace("\\", "/") == parent(r)]
        if act == "file" and (folder or "." in last):
            fits = exact
        if not fits:
            self.leave(window)
            raise RuntimeError(f"{ed.name} finds no {'file' if act == 'file' else 'symbol'} called {want[:60]}")
        if len(exact) > 1 or not exact and len({name(r) for r in fits}) > 1:
            self.leave(window)
            if act == "symbol" and len({name(r) for r in exact}) == 1:
                raise RuntimeError(f"I found {len(exact)} symbols called {name(exact[0])[:60]} in this file. Put the cursor on a use and say go to definition")
            some = [" ".join(str(r["label"]).split(", ")[:2])[:60] for r in (exact or fits)[:3]]
            raise RuntimeError(f"there are {len(exact or fits)} that fit: {', '.join(some)}. Say which one")
        hit = (exact or fits)[0]
        self.host.step({"do": "click", "id": hit["id"]}, window)
        if act == "symbol":
            place = self.until(lambda: (p := self.place(ed, window)) != self.was and p, 1.2)
            return f"You are at {name(hit)[:60]}" + (f", line {place[1]}." if place[1] else ".") if place else self.host.result("unsure", f"I chose {name(hit)[:60]}, but as far as I can see you are still in the same place.")
        if not self.until(lambda: window.read() is not None and flat(name(hit)) in flat(window.title), 2.5):
            raise RuntimeError(f"I chose {name(hit)[:60]}, but {ed.name} does not show it")
        return f"{name(hit)[:60]} is open."

    def to_symbol(self, ed, window, way, step):
        return self.to_file(ed, window, way, step, "symbol")

    def to_search(self, ed, window, way, step):
        what = self.text(step)
        if ed.kind != "page":
            pressed, _ = self.dialog(ed, window, "search", way["keys"], what, r"\bfind(?: what)?\b|\bsearch\b", r"find all")
            return f"{ed.name} is looking for {what[:60]}." if pressed else f"{what[:60]} is in the search box of {ed.name}."
        self.keys(window, way["keys"])
        box = self.until(lambda: window.read() is not None and (r := self.cursor(window)) and self.where(ed, window)[0] == "box" and re.match(r"search(?::|\s*$)", str(r.get("label") or ""), re.I) and r, 2)
        if not box:
            raise RuntimeError(f"the search box of {ed.name} did not come up, so I typed nothing")
        found = lambda: FOUND.search(str(window.text or ""))
        before = (m := found()) and str(box.get("value") or "") != what and m[0]       # it stands there until the new search has something
        self.host.step({"do": "set", "id": box["id"], "value": what}, window)
        hit = self.until(lambda: window.read() is not None and (m := found()) and m[0] != before and m, 5)
        if not hit and (hit := found()):
            return self.host.result("unsure", f"{ed.name} shows {hit[0]}, but that may still be from the search before {what[:60]}.")
        if not hit:
            return self.host.result("unsure", f"{what[:60]} is in the search box, but {ed.name} shows no results yet.")
        if hit[0].casefold().startswith("no"):
            return self.host.result("nothing", f"Nothing found for {what[:60]}.")
        return self.host.result("done", f"{hit[0]} for {what[:60]}.", hit[0])

    def to_rename(self, ed, window, way, step):
        to = self.text(step, "to") if step.get("to") else ""
        if to and not re.fullmatch(r"[^\W\d][\w$-]*|[$@][\w$-]+", to):
            raise RuntimeError(f"{to[:40]} cannot be the name of something in code. Say it as one word")
        old = {r["id"] for r in self.rows(window) if r["role"] in BOXES}
        done = self.press(ed, window, "rename", way)
        if not to:
            return f"{done} in {ed.name}. Now the new name."
        look = lambda: window.read() is not None and next((r for r in self.rows(window) if r["role"] in BOXES and r["id"] not in old and re.search(r"\brename\b|new name", str(r.get("label") or ""), re.I)), None)
        box = self.until(look, 3)
        if not box:
            raise RuntimeError(f"{done}, but I cannot see a box for the new name, so I typed nothing. The cursor may not be on a name")
        self.host.step({"do": "set", "id": box["id"], "value": to}, window)
        if ed.kind == "page":
            window.read()
            at = self.cursor(window)
            if not at or at["id"] != box["id"] or at.get("value") != to:
                raise RuntimeError("I cannot confirm the new name in the focused rename box, so I did not press Enter")
        said = lambda: (RENAMED.findall(str(window.text or "")).count(to), len(UNNAMED.findall(str(window.text or ""))))
        yes, no = said()
        try:
            self.host.step({"do": "key", "keys": "enter", "careful": True}, window)
        except PermissionError:
            self.leave(window)
            raise
        if not self.until(lambda: not look(), 4):
            raise RuntimeError(f"the box for the new name is still open in {ed.name}, so it did not take {to}")
        self.until(lambda: window.read() is not None and said() != (yes, no), 1.5)         # the box goes away first, and it also does when nothing comes of it
        if said()[1] > no:
            raise RuntimeError(f"{ed.name} says that it could not rename that")
        return self.host.result("done", f"Renamed to {to}. Control Z takes it back.", "new name appeared") if said()[0] > yes else self.host.result("unsure", f"I gave {ed.name} the new name {to}, but I cannot see whether it changed the code. Have a look. Control Z takes it back.")

    def to_command(self, ed, window, way, step):
        name = self.text(step)
        said = f"Chose {self.run(ed, window, name)} from the list of commands in {ed.name}."
        return Task(said) if re.search(r"(?i)\b(?:run|rerun|build|rebuild|compile|lint|tests?|type[ -]?check|check types|ci|checks|debug|terminate task)\b", name) else said
