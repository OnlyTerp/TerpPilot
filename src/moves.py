"""Cut, Copy and Paste in File Explorer, without the user's clipboard. His Ctrl+V works at any moment as if nobody else was there.

Which files are meant is asked of Explorer, and noted here. Paste is then a move or a copy by Windows itself, with Undo, as Explorer does it. Where that is not certain
(search results, a file of that name is there already, a menu in a language that is not listed), Explorer does it over the clipboard, on loan, see borrow.py.
"""
import contextlib
import ctypes as c
import os
import threading
import time
from ctypes import wintypes as w

import borrow
import leases
from borrow import FILES, QUIET, Clip, u
from pc import Trouble

DROP = u.RegisterClipboardFormatW("Preferred DropEffect")          # 2: these files are to be moved
WORDS = dict(cut={"cut", "ausschneiden", "cortar", "couper", "taglia", "recortar", "knippen"}, copy={"copy", "kopieren", "copiar", "copier", "copia", "kopi\u00ebren"},
             paste={"paste", "einf\u00fcgen", "pegar", "coller", "incolla", "colar", "plakken"})
KEYS = dict(x="cut", c="copy", v="paste")


def asked(step):
    """cut, copy, paste or None: what this step does with files."""
    if step["do"] == "key":
        keys = step["keys"].casefold().replace(" ", "").split("+")
        return KEYS.get(keys[-1]) if len(keys) == 2 and keys[0] in ("ctrl", "control") else None
    word = step["path"][0].replace("&", "").split("\t")[0].strip().casefold() if len(step["path"]) == 1 else ""
    return next((k for k, all_ in WORDS.items() if word in all_), None)


def apart(do, check=lambda: None, wait=None):
    """In a thread of the old kind, as Explorer wants it. What it gives; None when it has not answered in time or could not."""
    import pythoncom
    out = []

    def go():
        pythoncom.CoInitialize()
        try:
            out.append(do())
        except Exception:                       # a tab that shows no folder, or one that is just closing
            pass
        finally:
            pythoncom.CoUninitialize()
    t = threading.Thread(target=go, daemon=True)
    t.start()
    end = time.monotonic() + (wait or 1e9)
    while t.is_alive() and time.monotonic() < end:
        check()
        t.join(.02)
    return out[0] if out else None


def meant(hwnd, label, into):
    """The files that a menu of this row is for, or the folder that something is pasted into. label None: what is picked out in the window, or its folder."""
    import carry                                # it needs pilot.py, which needs this file

    def look():
        if not (x := carry.tab(hwnd)):
            return []
        view = x.Document
        if into and label is None:
            return [str(view.Folder.Self.Path)]
        if label is not None and not (one := carry.real(view.Folder.Items(), label)):
            return []
        if into:
            return one
        all_ = [str(i.Path) for i in view.SelectedItems()]
        return all_ if label is None or one[0].casefold() in map(str.casefold, all_) else one
    found = apart(look, wait=4) or []
    return found if all(map(os.path.isdir if into else os.path.exists, found)) else []


def carried(paths, to, move):
    """Windows moves or copies them, and Explorer's own Undo takes it back. Gives what it says went wrong, or nothing."""
    import pythoncom
    from win32com.shell import shell
    job = pythoncom.CoCreateInstance(shell.CLSID_FileOperation, None, pythoncom.CLSCTX_ALL, shell.IID_IFileOperation)
    job.SetOperationFlags(0x40 | 0x200 | 0x400 | 0x20000000)           # with undo, no question for a new folder, no window for an error, on Explorer's list of what can be undone
    item = lambda p: shell.SHCreateItemFromParsingName(p, None, shell.IID_IShellItem)
    for p in paths:
        (job.MoveItem if move else job.CopyItem)(item(p), item(to), None, None)
    job.PerformOperations()
    return bool(job.GetAnyOperationsAborted())


class Files:
    """Files that TerpPilot cut or copied in File Explorer. Between its steps they lie here, and on the clipboard lies what he copied: his Ctrl+V works as if nobody else was there.
    One of these for each that works, so two that move files at the same time do not get each other's."""
    PASTES, MOVES = .6, 5.0                     # seconds Explorer gets to read the names of copied files, and to take away the ones that were cut

    def __init__(self):
        self.held, self.used, self.last = None, False, None         # last: the number of the clipboard when we were done with it

    def begin(self):
        self.held, self.used, self.last = None, False, borrow.turn()

    def end(self, good):
        """Copied and pasted nowhere: then he wanted it on his clipboard."""
        if good and self.held and not self.used:
            with contextlib.suppress(Trouble, leases.Taken), leases.HERE.take(None, leases.CLIPBOARD):
                Clip().fill(self.held)
        self.held = None

    def settled(self, check):
        """He copied something since the last step, so he is about to paste it: that goes first. Two seconds at most, and not while he holds ctrl."""
        now = borrow.turn()
        if now != self.last:
            u.GetAsyncKeyState(86)
            end = time.perf_counter() + 2
            while time.perf_counter() < end:
                check()
                time.sleep(.02)
                if borrow.turn() != now:
                    now, end = borrow.turn(), time.perf_counter() + 2
                if u.GetAsyncKeyState(86) & 0x8001 and u.GetAsyncKeyState(17) & 0x8000:
                    time.sleep(.15)             # his program is reading it
                    break
        end = time.perf_counter() + 1
        while u.GetAsyncKeyState(17) & 0x8000 and time.perf_counter() < end:
            check()
            time.sleep(.01)

    @staticmethod
    def names(things):
        """The files that are meant."""
        if not (names := dict(things).get(FILES)):
            return []
        at = int.from_bytes(names[:4], "little")
        return [x for x in names[at:].decode("utf-16-le" if names[16:20] != bytes(4) else "mbcs", "replace").split("\0") if x]

    def direct(self, hwnd, label, verb, check):
        """Without the clipboard. False: this one is for Explorer itself."""
        if verb != "paste":
            if not (paths := meant(hwnd, label, False)):
                return False
            names = ("\0".join(paths) + "\0\0").encode("utf-16-le")
            self.held, self.used = [(FILES, (20).to_bytes(4, "little") + bytes(12) + b"\1\0\0\0" + names), (DROP, bytes([2 if verb == "cut" else 5, 0, 0, 0]))], False
            return True
        paths, move = self.names(self.held or []), self.held and dict(self.held).get(DROP, b"")[:1] == b"\2"
        to = meant(hwnd, label, True) if paths else []
        if not to or not all(map(os.path.exists, paths)):
            return False
        inside = lambda p: os.path.normcase(to[0] + os.sep).startswith(os.path.normcase(p + os.sep))
        if any(inside(p) or os.path.lexists(os.path.join(to[0], os.path.basename(p))) for p in paths):
            return False                        # Explorer asks what to do about that
        check()
        apart(lambda: carried(paths, to[0], move), check)
        left = [p for p in paths if not os.path.lexists(os.path.join(to[0], os.path.basename(p))) or move and os.path.lexists(p)]
        if left:
            raise Trouble(f"Windows did not {'move' if move else 'copy'} {len(left)} of {len(paths)}: {', '.join(map(os.path.basename, left[:5]))}. Look at both folders")
        self.held, self.used = None if move else self.held, True
        return True

    def step(self, window, row, step, use, check):
        """use: has Explorer do it. Says {"ok"}, as that does."""
        begun, verb = time.perf_counter(), asked(step)
        if verb and self.direct(window.at["window_id"], (row or {}).get("label") if step["do"] == "menu" else None, verb, check):
            return dict(ok=True, text="", back=[], ms=round(1000 * (time.perf_counter() - begun), 1))
        return self.lent(window.at["pid"], use, check, bool(verb))

    def lent(self, pid, use, check, sure):
        """use: does one thing in the window of this process, over the clipboard. sure: it is one of the three. Any other entry may be one as well, in another language."""
        self.settled(check)
        clip = Clip()
        try:
            clip.__enter__()
        except Trouble:                         # what he copied cannot be put back
            if sure:
                raise
            return use()
        try:
            if self.held:
                clip.mine()
                with clip.open():
                    clip.renew()
                    clip.fill(self.held + [x for x in QUIET if x[0] not in {number for number, _ in self.held}])
            was, cut = borrow.turn(), self.names(self.held or []) if dict(self.held or []).get(DROP, b"")[:1] == b"\2" else []
            r = use()
            end = time.perf_counter() + (0 if not r["ok"] else self.MOVES if cut else self.PASTES if self.held else .3 if sure else .1)
            while True:
                if borrow.turn() != was:
                    self.new(clip, pid)
                    break
                if cut and not any(map(os.path.exists, cut)):
                    self.held = None
                    clip.give()
                    clip.used, end = False, time.perf_counter() + .3
                    while borrow.turn() == clip.seen and time.perf_counter() < end:           # a moment later Explorer may empty the clipboard
                        time.sleep(.005)
                    if not u.CountClipboardFormats():
                        with clip.open():
                            clip.fill(clip.kept)
                            clip.used = False
                    break
                if time.perf_counter() > end:
                    self.used = self.used or bool(self.held) and r["ok"]
                    break
                check()
                time.sleep(.005)
        finally:
            clip.__exit__()
            self.last = borrow.turn()
        return r

    def new(self, clip, pid):
        """Something else lies there since the step. From that window: ours, and his goes back on it. From anywhere else he copied it, and it stays."""
        with clip.open():
            whose = w.DWORD()
            u.GetWindowThreadProcessId(u.GetClipboardOwner(), c.byref(whose))
            files = u.IsClipboardFormatAvailable(FILES)
            if whose.value == pid and files or not u.CountClipboardFormats():          # after a move Explorer leaves it empty. The path of a file as text is what he wanted there
                self.held, self.used = clip.read() if files else None, False
                clip.seen, clip.used = borrow.turn(), True
