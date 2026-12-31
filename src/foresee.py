"""What an act has to do is worked out before it is done, and compared with what it did, at that step and without a model.

Text is arithmetic. Who types T at line 7, column 3, with 12 letters marked, gets one next text and no other: which line and column the cursor is in then, how much
is marked, what a copy puts on the clipboard, and which bytes stand on the disk after a save. So a small copy of the text and the cursor runs along beside the program,
and where the two part is the step that went wrong. The rest of his files must not change at all while something is typed or copied.

    before(step, window)     right before an act: how things are, and what must hold afterwards
    after()                  right after it: what did not come true, in words for the brain, or nothing
    mend(want, window, clip) types it once more in one piece, where the whole text is known, and looks again

What cannot be known is not guessed: then nothing is said. Nothing in here approves anything, and only mend() writes: the same text, in the same place, once.
"""
import os
import re
import time
from pathlib import Path

LINE = re.compile(r"(?:Ln|Line) ([\d,.]+), (?:Col|Column) ([\d,.]+)(?: \(([\d,.]+) selected\))?")
CODE = re.compile(r"^(?:[\u25cf*] )?(.+?) - (?:.+ - )?(?:Visual Studio Code|Cursor|Windsurf)$")
SETTLE = .6             # a program may need this long to show what it did. An act that is right is through as soon as it shows
SLOW, STEADY = 4, .25   # and this long as long as nothing at all has happened; what it shows has to stand still before it counts
LATER = 10              # a command that was started a moment ago may still write files
MOST = 4000             # files that are looked at in the folders of the work
num = lambda t: int(re.sub(r"\D", "", t))
flat = lambda t: t.replace("\r\n", "\n").replace("\r", "\n")


def tree(roots):
    """Every file there with its size and time. No contents."""
    out, todo = {}, list(roots)
    while todo and len(out) < MOST:
        try:
            for e in os.scandir(todo.pop()):
                if e.is_dir(follow_symlinks=False):
                    if e.name not in (".git", "node_modules", "__pycache__", ".venv"):
                        todo.append(e.path)
                else:
                    s = e.stat()
                    out[e.path] = s.st_size, s.st_mtime_ns
        except OSError:
            pass
    return out


def place(text, at):
    """Line and column of a place in the text, both from 1."""
    return text.count("\n", 0, at) + 1, at - (text.rfind("\n", 0, at) + 1) + 1


def offset(text, line, column):
    """The other way round, or nothing when the text has no such place."""
    at = 0
    for _ in range(line - 1):
        at = text.find("\n", at) + 1
        if not at:
            return None
    end = text.find("\n", at)
    return at + column - 1 if at + column - 1 <= (len(text) if end < 0 else end) else None


class Foresee:
    def __init__(self, roots, clipboard=lambda: None, console=lambda window: None):
        self.roots, self.clipboard, self.console = roots, clipboard, console
        self.texts, self.marked, self.want, self.el = {}, {}, None, None          # path -> what must stand in the editor now; path -> (from, to) of what is marked; the prediction; where the program shows its line
        self.ms, self.loose, self.mine = [], 0.0, set()          # mine: files whose unsaved changes are all known here

    def lost(self):
        """Something was done that did not come through here, so what is not saved is not known any more."""
        self.mine.clear()

    # ---- how things are -------------------------------------------------------
    def status(self, window):
        """(line, column, marked) as the program shows it, or nothing."""
        if self.el is not None:
            try:
                if m := LINE.search(self.el.CurrentName or ""):
                    return num(m[1]), num(m[2]), num(m[3] or "0")
            except Exception:           # drawn anew
                pass
            self.el = None
        for r in getattr(window, "body", None) or window.rows.values():
            if m := LINE.search(str(r.get("label") or "")):
                self.el = r.get("el")
                return num(m[1]), num(m[2]), num(m[3] or "0")

    def file(self, title):
        """The open file: the only one of that name in his folders."""
        names = {x.rsplit("\u2022 ", 1)[-1].strip("\u25cf* ") for x in re.split(r" - | \u2014 | \u2013 ", title or "")}
        hits = [p for p in self.files if os.path.basename(p) in names]
        return hits[0] if len(hits) == 1 else None

    def disk(self, path):
        try:
            return flat(Path(path).read_bytes().decode("utf-8-sig"))
        except (OSError, UnicodeError):
            return None

    # ---- before ---------------------------------------------------------------
    def before(self, step, window, title="", terminal=False):
        start = time.perf_counter()
        do, keys = step.get("do"), re.sub(r"\s", "", str(step.get("keys") or "")).casefold()
        self.files = tree(self.roots)
        path, code = self.file(title), bool(CODE.match(title or ""))
        at = self.status(window) if code and not terminal else None         # others do not say how much is marked, so there the text is not worked out
        dirty = title.startswith(("\u25cf", "*"))
        if path and not dirty:
            self.texts[path] = self.disk(path)          # it is saved, so what stands there is known whatever happened before
            self.mine.discard(path)
        elif path not in self.mine:                     # somebody else changed it: he, or a step that does not come through here
            self.texts[path] = None
        text = self.texts.get(path)
        w = dict(do=do, keys=keys, path=path, step=step, files=self.files, may=set(), terminal=terminal, window=window, was=at, had=text)
        if do == "type" and terminal:
            w["line"] = str(step["text"])
        elif do == "type" and path and at:
            put, spot = flat(str(step["text"])), None
            if text is not None:
                if at[2] and at[2] in (len(text), len(text) + text.count("\n")):          # a file with Windows line ends counts each as two
                    spot = 0, len(text)
                elif not at[2]:
                    o = offset(text, *at[:2])
                    spot = o is not None and (o, o) or None
            if spot:
                w["text"] = text[:spot[0]] + put + text[spot[1]:]
                w["at"] = *place(w["text"], spot[0] + len(put)), 0
            elif not at[2]:
                lines = put.split("\n")
                w["at"] = at[0] + len(lines) - 1, (at[1] if len(lines) == 1 else 1) + len(lines[-1]), 0
        elif do == "key" and not terminal and path and at:
            if keys == "ctrl+home":         # the program may show the old line a moment longer, and the next step counts from here
                w["at"] = 1, 1, 0
            elif keys == "ctrl+end" and text is not None:
                w["at"] = *place(text, len(text)), 0
            elif keys in ("down", "up") and not at[2] and text is not None and 0 < at[0] + (keys == "down") - (keys == "up") <= text.count("\n") + 1:
                w["line_is"] = at[0] + (1 if keys == "down" else -1)
            elif keys == "ctrl+a" and text:
                w["marks"] = {len(text), len(text) + text.count("\n")}
            elif keys == "ctrl+s":
                w["text"] = text
                if text is not None and dirty:
                    w["saved"] = text
            elif keys == "ctrl+c" and at[2]:
                w["copies"], w["clip"] = at[2], text if text is not None and at[2] in (len(text), len(text) + text.count("\n")) else None
        if do not in ("type", "set") and not (do == "key" and keys in ("ctrl+a", "ctrl+c", "ctrl+s", "ctrl+home", "ctrl+end", "up", "down", "left", "right", "home", "end", "escape")) or terminal:
            w["may"] = None             # what a button or a command does to files nobody knows beforehand
            self.loose = start + LATER
        elif keys == "ctrl+s":
            w["may"] = {path} if path else None
        if start < self.loose:          # and it may still be at it
            w["may"] = None
        self.want, self.spent = w, time.perf_counter() - start
        return w

    # ---- after ----------------------------------------------------------------
    def after(self):
        """What did not come true: (what kind, words), or nothing."""
        w, self.want = self.want, None
        if not w:
            return None
        begun, took, last, since = time.perf_counter(), 0, (), 0
        while True:
            start = time.perf_counter()
            why, at = self.differs(w), self.status(w["window"]) if w["was"] else None
            took += time.perf_counter() - start
            if at != last:
                last, since = at, start
            # As long as nothing at all has moved it may only be slow, and what still moves is not done
            if not why or start - begun > (SLOW if w["was"] and at == w["was"] and why[0] in ("cursor", "marked") else SETTLE) and start - since > STEADY or start - begun > 2 * SLOW:
                break
            time.sleep(.03)
        self.ms.append(1000 * (self.spent + took))
        if w["path"] and "text" in w:
            self.texts[w["path"]] = None if why else w["text"]
            if w["do"] == "type" and not why:
                self.mine.add(w["path"])
        elif w["path"] and w["do"] in ("type", "set") or w["path"] and w["do"] == "key" and w["keys"] in ("delete", "backspace", "enter", "tab", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+y"):
            self.texts[w["path"]] = None
        return why

    def differs(self, w):
        if "line" in w:
            now = self.console(w["window"])
            if now is not None and w["line"].strip():
                last = w["line"].strip("\r\n").split("\n")[-1].strip()
                said = "".join(now.split())
                if "".join(last.split()) not in said:
                    return "letters", f"I typed {last[:80]!r}, and the terminal shows {now.strip().splitlines()[-1][-90:] if now.strip() else 'nothing'!r}"
        at = self.status(w["window"]) if {"at", "marks", "line_is"} & set(w) else None
        if "at" in w and at and at != w["at"]:
            return "cursor", f"after {'this text' if w['do'] == 'type' else w['keys']} the cursor has to be in line {w['at'][0]}, column {w['at'][1]}, and it is in line {at[0]}, column {at[1]}" + (f" with {at[2]} letters marked" if at[2] else "") + ": the text does not stand there as it was meant" * (w["do"] == "type")
        if "line_is" in w and at and at[0] != w["line_is"]:
            return "cursor", f"the cursor should be in line {w['line_is']}, and it is in line {at[0]}"
        if "marks" in w and at and at[2] not in w["marks"]:
            return "marked", f"all {min(w['marks'])} letters should be marked, and {at[2]} are"
        if "saved" in w:
            now = self.disk(w["path"])
            if now is not None and now != w["saved"] and now != w["saved"] + "\n":
                n = next((i for i, (a, b) in enumerate(zip(now, w["saved"])) if a != b), min(len(now), len(w["saved"])))
                line, _ = place(w["saved"], n)
                return "saved", f"the saved file is not what was written: line {line} should be {w['saved'].split(chr(10))[line - 1][:80]!r} and is {(now.split(chr(10)) + [''] * line)[line - 1][:80]!r}"
        if "copies" in w:
            got = self.clipboard()
            if got is not None:
                got = flat(got)
                if w["clip"] is not None and got != w["clip"] or w["clip"] is None and w["copies"] not in (len(got), len(got) + got.count("\n")):
                    return "clipboard", f"{w['copies']} letters were marked, and the clipboard holds another text of {len(got)}"
        if w["may"] is not None:
            now = tree(self.roots)
            odd = [p for p in {*now, *w["files"]} if now.get(p) != w["files"].get(p) and p not in w["may"]]
            if odd:
                what = ["is new" if p not in w["files"] else "is gone" if p not in now else "has changed" for p in odd]
                return "elsewhere", "a file that this step has nothing to do with: " + "; ".join(f"{os.path.basename(p)} {x}" for p, x in list(zip(odd, what))[:3])

    # ---- and put right --------------------------------------------------------
    def mend(self, w, window, clip):
        """The text that had to stand there is known to the letter, so the same step can be done once more in one piece and looked at again. Only what was typed, only
        where all of the text is known, once, and only what this very step was allowed to do. clip: borrow.Clip. True when it stands there as it was meant."""
        if w["do"] != "type":
            return False
        if w["terminal"]:                       # nothing has been entered yet, so the line can be emptied and typed again
            if "\n" in flat(str(w["step"]["text"])):
                return False
            window.chord("escape")
            time.sleep(.15)
            window.chars(str(w["step"]["text"]))
        elif "text" in w and w["path"] and w["had"] is not None:
            if self.whole(w, window, clip, w["text"]):
                line, column, _ = w["at"]
                if (line, column) != place(w["text"], len(w["text"])):
                    window.chord("ctrl+g")
                    time.sleep(.2)
                    window.chars(f"{line}:{column}")
                    window.key("enter")
                if self.comes(lambda: not self.differs(w)):
                    self.texts[w["path"]] = w["text"]
                    self.mine.add(w["path"])
                    return True
            self.texts[w["path"]] = w["had"] if self.whole(w, window, clip, w["had"]) else None         # as it was before the step, so that a second try does not find half of this one
            return False
        else:
            return False
        return self.comes(lambda: not self.differs(w))

    def whole(self, w, window, clip, text):
        """All of the text becomes this one, and the cursor stands behind it."""
        window.chord("ctrl+a")
        with clip(window) as held:              # his own clipboard comes back only when the program has taken this
            held.put(text)
            window.chord("ctrl+v")
            return self.comes(lambda: self.status(w["window"]) == (*place(text, len(text)), 0))

    @staticmethod
    def comes(so):
        end = time.perf_counter() + SLOW
        while not so():
            if time.perf_counter() > end:
                return False
            time.sleep(.05)
        return True
