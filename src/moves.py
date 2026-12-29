"""Cut, Copy and Paste in File Explorer, without the user's clipboard. His Ctrl+V works at any moment as if nobody else was there.

Which files are meant is asked of Explorer, and noted here. Paste is then a move or a copy by Windows itself, with Undo, as Explorer does it. Where it is not certain what is meant,
or a file of that name is there already, nothing happens and it is said why. His clipboard is not lent for this: he can paste at any moment, and must get what he copied.
"""
import contextlib
import ctypes as c
import os
import re
import threading
import time
from ctypes import wintypes as w

import borrow
import leases
import native
from borrow import FILES, Clip, u
from pc import Trouble

DROP = u.RegisterClipboardFormatW("Preferred DropEffect")          # 2: these files are to be moved
WORDS = dict(cut={"cut", "ausschneiden", "cortar", "couper", "taglia", "recortar", "knippen"}, copy={"copy", "kopieren", "copiar", "copier", "copia", "kopi\u00ebren"},
             paste={"paste", "einf\u00fcgen", "pegar", "coller", "incolla", "colar", "plakken"})
plain = lambda word: re.sub(r"\(&?\w\)|&", "", word.split("\t")[0]).strip().casefold()


def own():
    """What Windows itself calls the three in the language it speaks here."""
    k, text = c.WinDLL("kernel32"), c.create_unicode_buffer(200)
    k.LoadLibraryExW.argtypes, k.LoadLibraryExW.restype = [w.LPCWSTR, w.HANDLE, w.DWORD], w.HMODULE
    u.LoadStringW.argtypes = [w.HMODULE, w.UINT, w.LPWSTR, c.c_int]
    file = k.LoadLibraryExW("shell32.dll", None, 0x22)          # only what is written in it
    for number, verb in enumerate(WORDS, 33560):
        if u.LoadStringW(file, number, text, 200):
            WORDS[verb].add(plain(text.value))


own()
KEYS = dict(x="cut", c="copy", v="paste")


def asked(step):
    """cut, copy, paste or None: what this step does with files."""
    if step["do"] == "key":
        keys = step["keys"].casefold().replace(" ", "").split("+")
        return KEYS.get(keys[-1]) if len(keys) == 2 and keys[0] in ("ctrl", "control") else None
    word = plain(step["path"][0]) if len(step["path"]) == 1 else ""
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
        import win32com.client
        desktop = native.kind(hwnd) in ("Progman", "WorkerW")
        view = None if desktop else getattr(carry.tab(hwnd), "Document", None)
        folder = win32com.client.Dispatch("Shell.Application").NameSpace(0) if desktop else view.Folder
        if into and label is None:
            return [str(folder.Self.Path)]
        if label is not None and not (one := carry.real(folder.Items(), label)):
            return []
        if into or desktop:                     # what is picked out on the desktop it does not say
            return one if label is not None else []
        all_ = [str(i.Path) for i in view.SelectedItems()]
        return all_ if label is None or one[0].casefold() in map(str.casefold, all_) else one
    found = apart(look, wait=4) or []
    return found if all(map(os.path.isdir if into else os.path.exists, found)) else []


def carried(paths, to, move, beside=False):
    """Windows moves or copies them, and Explorer's own Undo takes it back. beside: as a second one in the same folder, with another name. True when it was all done, as far as it says."""
    import pythoncom
    from win32com.shell import shell
    job = pythoncom.CoCreateInstance(shell.CLSID_FileOperation, None, pythoncom.CLSCTX_ALL, shell.IID_IFileOperation)
    job.SetOperationFlags(0x40 | 0x200 | 0x400 | 0x20000000 | 8 * beside)           # with undo, no question for a new folder, no window for an error, on Explorer's list of what can be undone
    item = lambda p: shell.SHCreateItemFromParsingName(p, None, shell.IID_IShellItem)
    for p in paths:
        (job.MoveItem if move else job.CopyItem)(item(p), item(to), None, None)
    job.PerformOperations()
    return not job.GetAnyOperationsAborted()


class Files:
    """Files that TerpPilot cut or copied in File Explorer. Between its steps they lie here, and on the clipboard lies what he copied: his Ctrl+V works as if nobody else was there.
    One of these for each that works, so two that move files at the same time do not get each other's."""
    def __init__(self):
        self.held, self.used = None, False          # held: as it would lie on the clipboard. used: it was pasted somewhere

    def begin(self):
        self.held, self.used = None, False

    def end(self, good):
        """Copied and pasted nowhere: then he wanted it on his clipboard."""
        if good and self.held and not self.used:
            with contextlib.suppress(Trouble, leases.Taken), leases.HERE.take(None, leases.CLIPBOARD):
                Clip().fill(self.held)
        self.held = None

    @staticmethod
    def names(things):
        """The files that are meant."""
        if not (names := dict(things).get(FILES)):
            return []
        at = int.from_bytes(names[:4], "little")
        return [x for x in names[at:].decode("utf-16-le" if names[16:20] != bytes(4) else "mbcs", "replace").split("\0") if x]

    def take(self, hwnd, label, verb):
        if not (paths := meant(hwnd, label, False)):
            raise Trouble(f"I could not tell which file on the disk {label!r} is, so nothing was {'cut' if verb == 'cut' else 'copied'}. Two can have the same name in this list. Go to the folder it lies in, or use its menu there" if label else
                          "I could not tell what is picked out there, so nothing was cut or copied. Use the menu of the file itself")
        names = ("\0".join(paths) + "\0\0").encode("utf-16-le")
        self.held, self.used = [(FILES, (20).to_bytes(4, "little") + bytes(12) + b"\1\0\0\0" + names), (DROP, bytes([2 if verb == "cut" else 5, 0, 0, 0]))], False

    def paste(self, hwnd, label, check):
        paths, move = self.names(self.held), dict(self.held)[DROP][:1] == b"\2"
        name = lambda all_: ", ".join(map(os.path.basename, all_[:5]))
        if gone := [p for p in paths if not os.path.lexists(p)]:
            raise Trouble(f"{name(gone)} is not where it was any more, so nothing was pasted")
        if not (to := meant(hwnd, label, True)):
            raise Trouble("I could not tell which folder on the disk that is, so nothing was pasted. Open the folder first and paste there")
        to, same = to[0], lambda a, b: os.path.normcase(a) == os.path.normcase(b)
        there = lambda p: os.path.join(to, os.path.basename(p))
        if any(os.path.normcase(to + os.sep).startswith(os.path.normcase(p + os.sep)) for p in paths):
            raise Trouble("that folder lies in what is to be pasted, so nothing was pasted")
        beside = not move and all(same(os.path.dirname(p), to) for p in paths)
        if not beside and (twice := [p for p in paths if os.path.lexists(there(p))]):
            raise Trouble(f"{name(twice)} is in that folder already, so nothing was pasted. Ask him what to do about it, or give one of them another name first")
        check()
        done = apart(lambda: carried(paths, to, move, beside), check)
        left = [p for p in paths if move and os.path.lexists(p) or not os.path.lexists(there(p))]
        if left or beside and not done:
            raise Trouble(f"Windows did not {'move' if move else 'copy'} {name(left or paths)}. Look at both folders")
        self.held, self.used = None if move else self.held, True

    def step(self, window, row, step, use, check):
        """use: has Explorer do it. Says {"ok"}, as that does."""
        begun, hwnd, verb = time.perf_counter(), window.at["window_id"], asked(step)
        if not verb:
            return use() if step["do"] == "key" else self.watched(window.at["pid"], use)
        if verb == "paste" and not self.held:           # what he copied himself, or what was copied for him before
            return use()
        label = (row or {}).get("label") if step["do"] == "menu" else None
        self.paste(hwnd, label, check) if verb == "paste" else self.take(hwnd, label, verb)
        return dict(ok=True, text="", back=[], ms=round(1000 * (time.perf_counter() - begun), 1))

    def watched(self, pid, use):
        """Another entry. If it was one of the three after all, by another name, what he copied is back as soon as the menu has closed."""
        clip = Clip()
        try:
            clip.__enter__()
        except Trouble:                         # what he copied cannot be kept
            return use()
        try:
            was, r = borrow.turn(), use()
            end = time.perf_counter() + .1 * bool(r["ok"])
            while borrow.turn() == was and time.perf_counter() < end:
                time.sleep(.002)
            if borrow.turn() != was:
                with clip.open():
                    whose = w.DWORD()
                    u.GetWindowThreadProcessId(u.GetClipboardOwner(), c.byref(whose))
                    if whose.value == pid and u.IsClipboardFormatAvailable(FILES):      # the path of a file as text is what he wanted there
                        self.held, self.used = clip.read(), False
                        clip.seen, clip.used = borrow.turn(), True
            return r
        finally:
            clip.__exit__()
