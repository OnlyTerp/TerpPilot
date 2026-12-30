"""The menus and shortcuts of LibreOffice, without its window in front.

Its menus have no names until they are open, they only open while it is in front, and shortcuts do nothing before that either. But it tells other programs all of its menus, which command each
entry stands for and which key belongs to which command, and carries a command out where it is, also behind other windows. That is the way here. The words are the ones that he sees, in his language.
What was asked for by name goes through the same questions as ever before it gets here: "Delete sheet" is asked about, whichever way it goes.
"""
import hashlib
from pathlib import Path
import re
import shutil
import stat
import tempfile
import threading
import time
from urllib.parse import urlsplit
from urllib.request import url2pathname
import zipfile

import page                                 # noqa: F401  it sets up COM the same way for every part
import pythoncom                            # noqa: E402
from win32com.client import VARIANT         # noqa: E402
import win32com.client.dynamic as late      # noqa: E402

import deaf
import gaming
import knobs
import native
from native import u, w

KIND = "SALFRAME"
UNO = "com.sun.star."
KEYS = dict(enter=1280, escape=1281, tab=1282, backspace=1283, space=1284, insert=1285, delete=1286, plus=1287, minus=1288, down=1024, up=1025, left=1026, right=1027, home=1028, end=1029, pageup=1030, pagedown=1031,
            **{f"f{i}": 767 + i for i in range(1, 25)}, **{chr(48 + i): 256 + i for i in range(10)}, **{chr(97 + i): 512 + i for i in range(26)}, **{"*": 1289, "/": 1290, ".": 1291, ",": 1292, "=": 1295})
EDITING = {"a", "c", "x", "v", "z", "y"}        # in a box these are about what stands in the box
SAME = "the menu there has no such command that can be given to it"


def ours(hwnd):
    return native.kind(hwnd) == KIND


class Office:
    """One LibreOffice window: its commands."""

    def __init__(self, hwnd):
        from office import LIBRE
        self.hwnd = hwnd
        self.made = late.Dispatch(pythoncom.CoCreateInstance(LIBRE, None, pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.IID_IDispatch))
        frames = self.new("frame.Desktop").Frames
        self.frame = next((f for f in (frames.getByIndex(i) for i in range(frames.getCount())) if self.handle(f) == hwnd), None)
        if self.frame is None:
            raise LookupError("no such window")
        self.module = self.new("frame.ModuleManager").identify(self.frame)
        self.words = self.new("frame.UICommandDescription").getByName(self.module)

    def new(self, name):
        return self.made.createInstance(UNO + name)

    @staticmethod
    def handle(frame):
        try:
            return int(frame.getContainerWindow().getWindowHandle([], 1))
        except (pythoncom.com_error, AttributeError):
            return 0

    def label(self, command, given=""):
        """What stands in the menu for it, without the mark of the underlined letter."""
        name = given
        if not name and command:
            try:
                got = {p.Name: p.Value for p in self.words.getByName(command)}
                name = got.get("Label") or got.get("Name") or ""
            except pythoncom.com_error:
                name = ""
        return re.sub(r"(?:\.{3}|\u2026)$", "", re.sub(r"~(.)", r"\1", str(name or ""))).strip()

    def bar(self):
        return self.frame.LayoutManager.getElement("private:resource/menubar/menubar").getSettings(True)

    def inside(self, menu):
        """[(name, command, what is behind it)] of one menu."""
        out = []
        for i in range(menu.getCount()):
            it = {p.Name: p.Value for p in menu.getByIndex(i)}
            if it.get("Type") == 1 or not it.get("CommandURL"):
                continue
            if name := self.label(it["CommandURL"], it.get("Label")):
                out.append((name, it["CommandURL"], it.get("ItemDescriptorContainer")))
        return out

    # ---- the list of toolbars is made by the program while the menu opens, so it is not in there
    def bars(self):
        kept, out = self.new("ui.WindowStateConfiguration").getByName(self.module), []
        for url in kept.getElementNames():
            if "/toolbar/" in url and (name := next((p.Value for p in kept.getByName(url) if p.Name == "UIName"), "")):
                out.append((name, "bar:" + url, None))
        return out

    def find(self, path):
        """The command at the end of these words, or the entries of the menu they lead to."""
        menu, there, command = self.bar(), None, None
        for n, want in enumerate(path):
            there = self.inside(menu) if menu is not None else there
            # Some versions put the PDF dialog one level deeper. Only the
            # window's actual, localised label for that exact command counts;
            # Export Directly is a different command, without the dialog.
            if (n == 1 and len(path) == 3 and command == ".uno:PickList"
                    and knobs.bare(knobs.flat(want)) == knobs.flat(self.label(".uno:ExportAsMenu"))
                    and not any(url == ".uno:ExportAsMenu" or knobs.flat(name) == knobs.flat(want) for name, url, _ in there)):
                # Calc exposes the dialog directly. Don't drop an arbitrary
                # path segment or let a similar command export immediately.
                last = knobs.bare(knobs.flat(path[2]))
                pdf = [item for item in there if knobs.bare(knobs.flat(item[0])) == last]
                if pdf and all(url == ".uno:ExportToPDF" and child is None for _, url, child in pdf):
                    there, menu = pdf, None
                    continue
            if n == 1 and len(path) == 2 and command == ".uno:PickList":
                pdf = [item for _, url, group in there if url == ".uno:ExportAsMenu" and group is not None
                       for item in self.inside(group) if item[1] == ".uno:ExportToPDF" and item[2] is None]
                there = there + pdf
            i = knobs.one(want, [x[0] for x in there], f"in the menu {' > '.join(path[:n])}".rstrip() if n else "in the menu bar")
            name, command, menu = there[i]
            if menu is not None and menu.getCount() == 0:
                menu = None
            if menu is None:
                there = self.bars() if command == ".uno:AvailableToolbars" else None
                if n < len(path) - 1 and not there:
                    raise ValueError(f"{name!r} has no menu behind it that can be read")
                if not there:
                    return command, None
        there = self.inside(menu) if menu is not None else there
        return None, [path + [x[0]] for x in there]

    def every(self, deep=3):
        """All of its menus: [(path, has something behind it)]."""
        def walk(menu, path, left):
            for name, _, more in self.inside(menu):
                behind = more is not None and more.getCount() > 0
                yield path + [name], behind
                if behind and left:
                    yield from walk(more, path + [name], left - 1)
        return list(walk(self.bar(), [], deep))

    def undone(self):
        """What its undo list names, the newest first."""
        return tuple(self.frame.getController().getModel().getUndoManager().getAllUndoActionTitles())

    def shortcut(self, held, last):
        """The command behind this key, in this document, this program and the whole of LibreOffice, in that order."""
        code = KEYS.get(last)
        if not code or "win" in held:
            return None
        key = self.struct("awt.KeyEvent")
        key.KeyCode, key.Modifiers = code, ("shift" in held) + 2 * ("ctrl" in held) + 4 * ("alt" in held)
        for where in (lambda: self.frame.getController().getModel().getUIConfigurationManager().getShortCutManager(),
                      lambda: self.new("ui.ModuleUIConfigurationManagerSupplier").getUIConfigurationManager(self.module).getShortCutManager(), lambda: self.new("ui.GlobalAcceleratorConfiguration")):
            try:
                if command := where().getCommandByKeyEvent(key):
                    return command
            except (pythoncom.com_error, AttributeError):        # none of its own, or none for this key
                continue
        return None

    def struct(self, name):
        it = self.made._oleobj_
        return late.Dispatch(it.Invoke(it.GetIDsOfNames("Bridge_GetStruct"), 0, pythoncom.DISPATCH_METHOD, True, UNO + name))

    def real(self, command):
        """The command that this one stands for: some entries only point at another."""
        for _ in range(3):
            try:
                to = next((p.Value for p in self.words.getByName(command) if p.Name == "TargetURL"), "")
            except pythoncom.com_error:
                break
            if not to or to == command:
                break
            command = to
        return command

    def takes(self, command):
        """Is there anybody in this window for that command right now?"""
        url = self.struct("util.URL")
        url.Complete = command
        whole = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_DISPATCH, url._oleobj_)
        self.new("util.URLTransformer").parseStrict(whole)
        return self.frame.queryDispatch(late.Dispatch(whole.value), "", 0) is not None

    def give(self, command):
        if command.startswith("bar:"):
            layout, bar = self.frame.LayoutManager, command[4:]
            if layout.isElementVisible(bar):
                return layout.hideElement(bar)
            layout.createElement(bar)
            return layout.showElement(bar)
        if not self.takes(command):
            raise ValueError("LibreOffice cannot do that right now. It is greyed out in its menu, or needs something else to be selected first")
        self.new("frame.DispatchHelper").executeDispatch(self.frame, command, "", 0, [])


def closed(hwnd):
    if not u.IsWindowEnabled(hwnd):
        raise ValueError("a dialog of this program is open and has to be answered first")


def quietly(hwnd, bring, do):
    """Its dialogs, and a press in one of them, take the keyboard from the window he is typing in. That one gets it back, with what he typed meanwhile. bring: puts a window in front."""
    if deaf.owner(u.GetForegroundWindow() or 0) == deaf.owner(hwnd):
        return do()                             # he is in there himself
    gaming.keys_free()                          # its dialogs would come up over his game, and his next keys go into them
    before = set(knobs.tops(deaf.owner(hwnd)))
    with native.keep_focus(hwnd, bring) as focus:
        got = do()
        end = time.perf_counter() + .25
        while u.GetForegroundWindow() == focus.before and time.perf_counter() < end:
            if set(knobs.tops(deaf.owner(hwnd))) - before:
                end, before = time.perf_counter() + .9, set(knobs.tops(deaf.owner(hwnd)))           # a dialog puts itself in front when it is drawn, which can be a moment after it is there
            time.sleep(.02)
    return got


UNSAVED = "I could not verify the save. Treat it as not saved. I left the document open."


def questions(window):
    """The dialogs of this document that stand there, also those that leave the window behind them usable."""
    import asking
    return asking.beside([window.at["window_id"]])


def answer_format(check, window, h, ext):
    """Keeps the format of the file, when that is the one question that stands there."""
    import deskwork
    a = page.client()
    all_rows = a.ElementFromHandle(h).FindAll(4, a.CreateTrueCondition())
    descriptions, buttons = [], []
    for i in range(all_rows.Length):
        e = all_rows.GetElement(i)
        if e.CurrentControlType == 50020:
            descriptions.append(e.CurrentName or '')
        elif e.CurrentControlType == 50000 and e.CurrentIsEnabled:
            buttons.append(e)
        elif e.CurrentControlType in (50004, 50003):
            return False
    labels = [e.CurrentName or '' for e in buttons]
    i = deskwork.keep(' '.join(descriptions), labels, ext)
    if i is None or questions(window) != [h] or buttons[i].CurrentName != labels[i] or not buttons[i].CurrentIsEnabled:
        return False
    check()
    knobs.invoke(buttons[i])
    return True


def file_stamp(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x401400:
        raise ValueError(UNSAVED)
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


def content(path):
    """Compare document parts, not the timestamp, view or ZIP container that changes with every save."""
    ext = path.suffix.lower()
    main = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml", ".pptx": "ppt/presentation.xml",
            ".odt": "content.xml", ".ods": "content.xml", ".odp": "content.xml"}.get(ext)
    if not main:
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").digest()
    with zipfile.ZipFile(path) as z:
        if not z.getinfo(main).file_size:
            raise ValueError(UNSAVED)
        result = {}
        for item in z.infolist():
            name = item.filename
            if name == main or name == "styles.xml" or name.startswith(("word/", "xl/", "ppt/", "Pictures/")):
                if name in result or item.file_size > 60_000_000 or item.flag_bits & 1:
                    raise ValueError(UNSAVED)
                with z.open(item) as f:
                    if name in ("content.xml", "styles.xml"):
                        # Calc's copy can list extra installed fonts. Compare every style and cell, not this catalogue.
                        data = f.read()
                        start = data.find(b"<office:font-face-decls>")
                        if start >= 0:
                            stop = data.index(b"</office:font-face-decls>", start)
                            view = memoryview(data)
                            digest = hashlib.sha256(view[:start])
                            digest.update(view[stop:])
                            result[name] = digest.digest()
                        else:
                            result[name] = hashlib.sha256(data).digest()
                    else:
                        result[name] = hashlib.file_digest(f, "sha256").digest()
        return result


class Save:
    """A private copy of what stood there, and an independent export of the edits to compare against."""
    def __init__(self, doc):
        import parts
        self.url, self.uid = doc.getURL(), doc.RuntimeUID
        url = urlsplit(self.url)
        if url.scheme != "file" or url.netloc or url.query or url.fragment:
            raise ValueError(UNSAVED)
        self.path = Path(url2pathname(url.path))
        if not self.path.is_absolute() or self.path.drive.startswith("\\\\"):
            raise ValueError(UNSAVED)
        self.before = file_stamp(self.path)
        root = parts.FILE.parent / "before-save"
        root.mkdir(parents=True, exist_ok=True)
        if self.before[2]:
            copy = Path(tempfile.mkdtemp(dir=root)) / self.path.name
            shutil.copyfile(self.path, copy)
            if copy.stat().st_size != self.before[2] or file_stamp(self.path) != self.before:
                raise ValueError(UNSAVED)
        # Never pass a URL, overwrite flag or password from the original load to the export.
        args = []
        for arg in doc.getArgs():
            if arg.Name in ("Password", "EncryptionData"):
                raise ValueError(UNSAVED)
            if arg.Name in ("FilterName", "FilterOptions"):
                args.append(arg)
        if not any(a.Name == "FilterName" and a.Value for a in args):
            raise ValueError(UNSAVED)
        with tempfile.TemporaryDirectory(dir=root) as folder:
            sample = Path(folder) / self.path.name
            doc.storeToURL(sample.as_uri(), args)
            if not sample.stat().st_size:
                raise ValueError(UNSAVED)
            self.expected = content(sample)

    def same(self, doc):
        return doc.RuntimeUID == self.uid and doc.getURL() == self.url

    def saved(self, doc):
        try:
            now = file_stamp(self.path)
            return bool(now[2] and now[3] > self.before[3] and self.same(doc) and not doc.isModified()
                        and content(self.path) == self.expected and file_stamp(self.path) == now)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            return False


def give(window, office, command, check, wait=6):
    hwnd = office.hwnd
    if not command.startswith("bar:"):
        command = office.real(command)

    def act():
        proof = None
        if command == ".uno:Save":
            check()
            if questions(window):
                raise ValueError(UNSAVED)
            try:
                doc = office.frame.getController().getModel()
                if doc.getURL() and not doc.isReadonly():
                    if not doc.isModified():
                        return False
                    proof = Save(doc)
            except (pythoncom.com_error, AttributeError, OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
                raise ValueError(UNSAVED) from e
        return hand_over(window, command, check, wait, proof)
    return quietly(hwnd, bringer(window), act)


def put(me, window, row, text):
    """Into a box that takes no value from outside, as those of its dialogs. The cursor only goes into another box while the dialog is in front, so that is lent to it for a moment, see deaf.py.
    Then it is read again."""
    f = knobs.frame(row)
    if not f or f[2] - f[0] < 8 or knobs.element(window, row) is None:
        raise ValueError("that box is not there any more, so nothing was typed")

    def act(hand):
        hand.click(f[0] + min(18, (f[2] - f[0]) // 3), (f[1] + f[3]) // 2)
        hand.pause(.05)
        hand.chord([17, 65])
        hand.pause(.03)
        hand.plain(str(text))
        hand.pause(.06)
    r = deaf.lend(me, window, "keys", act)
    if not r["ok"]:
        raise ValueError(r["text"])
    end = time.perf_counter() + .8
    while True:
        now = window.read().rows.get(row["element_index"])
        if now and (now["role"] != row["role"] or now.get("label") != row.get("label") and row.get("label") != row.get("value")):      # the box for the place in a sheet is called like what stands in it
            now = None
        if now and str(now.get("value") or "").strip() == str(text).strip():
            return True
        if time.perf_counter() > end and now and now.get("value") and now["value"] != row.get("value"):
            return f"the box shows {now['value']!r} now"         # 5 cm as 1.97\u2033, where he measures in inches
        if time.perf_counter() > end:
            raise ValueError(f"the box shows {(now or {}).get('value')!r} now. Look at it before you go on")
        time.sleep(.1)


def hand_over(window, command, check, wait, proof):
    """Hand it over and look what comes of it. A command that opens a dialog only comes back when that is closed again, so another thread waits for it. False: nothing could be seen."""
    hwnd = window.at["window_id"]
    closed(hwnd)
    if proof:
        answered = None
        if questions(window):
            raise ValueError(UNSAVED)
    before, watch, bad, done = set(knobs.tops(deaf.owner(hwnd))), deaf.Watch(hwnd), [], threading.Event()

    def go():
        try:
            pythoncom.CoInitialize()
            office = Office(hwnd)
            if proof and (not proof.same(office.frame.getController().getModel()) or file_stamp(proof.path) != proof.before):
                raise ValueError(UNSAVED)
            office.give(command)
        except (pythoncom.com_error, LookupError, AttributeError, ValueError, OSError) as e:
            if u.IsWindow(hwnd):                # it closed itself, as it was asked to
                bad.append(e)
        finally:
            done.set()
    check()
    threading.Thread(target=go, daemon=True).start()
    end = time.perf_counter() + wait
    while time.perf_counter() < end:
        check()
        if proof:
            visible = questions(window)
            if visible:
                if not answered and len(visible) == 1 and answer_format(check, window, visible[0], proof.path.suffix):
                    answered = visible[0]
                elif visible != [answered]:
                    raise ValueError(UNSAVED + " The dialog needs your choice.")
                time.sleep(.05)
                continue
            if done.wait(.03):
                break
        elif done.wait(.03):
            break
        elif set(knobs.tops(deaf.owner(hwnd))) - before or not u.IsWindow(hwnd):
            return "opened"
    if proof:
        try:
            if done.is_set() and not bad and not questions(window) and proof.saved(Office(hwnd).frame.getController().getModel()):
                return True
        except (pythoncom.com_error, LookupError, AttributeError) as e:
            raise ValueError(UNSAVED) from e
        raise ValueError(UNSAVED)
    if bad:
        raise bad[0] if isinstance(bad[0], ValueError) else ValueError(f"LibreOffice did not take that ({type(bad[0]).__name__})")
    return "opened" if set(knobs.tops(deaf.owner(hwnd))) - before else watch.saw(.6) is True


MENUS = {}                      # the menus of a window as they were read last, by window: they do not change while it is open
FEW = 14


def fitting(hwnd, wish):
    """The entries of its menus that share words with what he wants, the best first, with their whole path: then nothing has to be opened to find them."""
    if hwnd not in MENUS:
        try:
            all_ = Office(hwnd).every()
        except (pythoncom.com_error, LookupError, AttributeError):
            all_ = []
        for old in [h for h in MENUS if not u.IsWindow(h)]:
            del MENUS[old]
        MENUS[hwnd] = all_
    stem = lambda text: {re.sub(r"(?:ing|es|s|e)$", "", x) for x in re.findall(r"\w{3,}", str(text).casefold())} - {"the", "and", "libreoffic", "writ", "calc", "impres", "thi", "that", "with", "from", "into", "for", "my", "menu", "default"}
    want, found = stem(wish), []
    for path, behind in MENUS[hwnd]:
        last, whole = stem(path[-1]), stem(" ".join(path))
        if (hits := len(want & last)) and not behind:
            found.append((hits / len(last) + hits + .2 * len(want & whole), path))
    return [path for _, path in sorted(found, key=lambda x: -x[0])[:FEW]]


def trace(hwnd):
    """What stands in its undo list, or nothing where that cannot be asked."""
    try:
        return Office(hwnd).undone()
    except (pythoncom.com_error, LookupError, AttributeError, ValueError):
        return None


def news(hwnd, before, wait=.25):
    """What a step added to the undo list: LibreOffice's own word for what was done."""
    end = time.perf_counter() + wait
    while (now := trace(hwnd)) == before and time.perf_counter() < end:
        time.sleep(.05)
    return now[0] if now and before is not None and now != before and len(now) >= len(before) else ""


def menu(window, path, check=lambda: None):
    """As knobs.menu: [] when it is done, the names when the path only led to a menu, and nothing when this window is no part of LibreOffice that can be asked."""
    hwnd = window.at["window_id"]
    if not path:
        return None
    try:
        office = Office(hwnd)
        command, names = office.find([str(x) for x in path])
    except (pythoncom.com_error, LookupError, AttributeError):       # an older one, or it runs with other rights
        return None
    if names is not None:
        window.ticks, inner = set(), {}
        for way, _ in MENUS.get(hwnd) or office.every():
            if len(way) == len(path) + 2 and [knobs.flat(x) for x in way[:len(path)]] == [knobs.flat(x) for x in names[0][:len(path)]]:
                inner.setdefault(way[len(path)], []).append(way[-1])
        window.inner = inner
        return names
    window.unseen = not (saw := give(window, office, command, check))
    window.took = bool(saw)
    return []


def bringer(window):
    return lambda **at: window.hands.call("bring_to_front", **at)


def press(window, held, last, check=lambda: None):
    """A shortcut, as the command it stands for. True or False: was anything to be seen; nothing when LibreOffice knows none for it, or it belongs to the box he writes in."""
    hwnd = window.at["window_id"]
    if not (held & {"ctrl", "alt"} or re.fullmatch(r"f\d+", last)):
        return None
    if last in EDITING and held == {"ctrl"} and boxed(hwnd):
        return None
    try:
        office = Office(hwnd)
        command = office.shortcut(held, last)
    except (pythoncom.com_error, LookupError, AttributeError):
        return None
    return give(window, office, command, check) if command else None


def boxed(hwnd):
    """Is the cursor in a box of its toolbars or its sidebar, and not in the document?"""
    try:
        at, pid = knobs.uia()[0].GetFocusedElement(), w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(hwnd), native.c.byref(pid))
        return at.CurrentProcessId == pid.value and at.CurrentControlType in (50003, 50004)
    except (knobs.COMError, ValueError, AttributeError):
        return False


def named(rows):
    """Its closed menus are listed entry by entry without any name, some 500 of them, and took the place of its buttons. What says nothing about itself is left out."""
    menus, out = {e["element_index"] for e in rows if e.get("role") == "MenuItem"}, []
    for e in rows:
        if e.get("parent_index") in menus:
            menus.add(e["element_index"])
            if not e.get("label"):
                continue
        out.append(dict(e, role="Edit") if e.get("role") == "Role_0x34" else e)        # a number with two small arrows: the driver has no name for it
    return out
