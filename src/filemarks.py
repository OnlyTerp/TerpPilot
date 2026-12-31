"""Mark files in the list he sees, without opening, copying or confirming anything."""
import os
import re
import threading
from pathlib import Path

import carry
import door
import native
import page
import pointing
import words
from pc import Trouble

ORDER = re.compile(r'(?i)(?:please |can you |could you )?(?:(?:in (?:file )?explorer|on (?:my |the )?desktop),? )?'
                   r'(?:select|pick|mark|highlight|take) (.{1,400}?)(?: (?:in here|here|in this folder|on (?:my |the )?desktop))?\.?')
REMAINDER = re.compile(r'(?:all|everything) (?:but|except) (?:the )?last(?: one| file)?', re.I)
COUNT = {word: n for n, word in enumerate('one two three four five six seven eight nine ten'.split(), 1)}
CHANGED = "I couldn't verify that exact selection. Please check the highlighted files before continuing."
UNCLEAR = "I couldn't match that to one set of files here. Please say their full names."
DESK = ('Progman', 'WorkerW')


def choose(what, paths, kinds):
    """In view order. Counts without a ranking are constraints, not permission to truncate."""
    files = [p for p in paths if p.is_file()]
    available = set(files)
    if not files or len(available) != len(files):
        raise Trouble(UNCLEAR)
    what = what.casefold()
    if REMAINDER.fullmatch(what):
        if len(files) < 2 or files[-1] != paths[-1]:
            raise Trouble(UNCLEAR)
        return files[:-1]
    parts = re.split(r',\s*(?:and )?| and ', what)
    names = {}
    for p in paths:
        names.setdefault(p.name.casefold(), []).append(p)
        if p.suffix:
            names.setdefault(p.stem.casefold(), []).append(p)
    if len(parts) > 1 and what in names:
        raise Trouble(UNCLEAR)
    number_word = r'\d{1,3}|' + '|'.join(COUNT)
    picked = []
    for part in parts:
        name = re.sub(r'^(?:the |both (?:the )?|all (?:the )?)', '', part).strip('" ')
        ranked = re.sub(r'^(first|last|latest|newest|oldest) (' + number_word + r')\b', r'\2 \1', name)
        group = re.fullmatch(r'(?:(' + number_word + r') )?(?:(first|last|latest|newest|oldest)(?: |$))?(.*)', ranked)
        number, rank, kind = group.groups()
        count = (int(number) if number.isdecimal() else COUNT[number]) if number else None
        kind = kind.removesuffix('s')
        ending = kinds.get('text file' if kind == 'text' else kind)
        if ending or kind in ('file', 'one', 'item') or not kind and rank:
            if name in names or part in names:
                raise Trouble(UNCLEAR)       # a file literally called "the two pictures"
            fits = [p for p in files if not ending or p.suffix[1:].casefold() in ending]
            if rank:
                count = 1 if count is None else count
                if rank == 'last':
                    fits.reverse()
                elif rank != 'first':
                    dates = {p: p.stat().st_mtime_ns for p in fits}
                    fits.sort(key=dates.get, reverse=rank != 'oldest')
                    if 0 < count < len(fits) and dates[fits[count - 1]] == dates[fits[count]]:
                        raise Trouble(UNCLEAR)
                fits = fits[:count]
            elif count is None and not name.endswith('s') and not part.startswith(('all ', 'both ')):
                count = 1
            if part.startswith('both '):
                count = 2
        else:
            if part in names and name != part and name in names:
                raise Trouble(UNCLEAR)
            fits = names.get(part) or names.get(name, [])
            count = 1
        if not fits or count is not None and len(fits) != count or not available.issuperset(fits):
            raise Trouble(UNCLEAR)
        picked.extend(fits)
        available.difference_update(fits)
    return picked


def target(window, raw):
    if re.search(r'(?i)(?:^(?:please |can you |could you )?on (?:my |the )?desktop\b| on (?:my |the )?desktop\.?$)', raw.strip()):
        return native.u.GetShellWindow()
    if not getattr(window, 'at', None) or hasattr(window, 'tap'):
        return
    h = window.at['window_id']
    kind = native.kind(h)
    if kind in (*DESK, 'CabinetWClass') and window.app.casefold() == 'explorer.exe':
        return h
    if kind == '#32770':
        import pickers
        if (picker := pickers.file_window(h)) and picker.kind == 'file':
            return h


class Mark(dict):
    def __init__(self, h, what):
        super().__init__(do='sys', act='mark files')
        self.h, self.what = h, what

    @classmethod
    def request(cls, window, raw):
        raw = raw.strip()
        if (REMAINDER.fullmatch(raw.rstrip('.')) or re.fullmatch(
                r'(?i)the (?:\d{1,3}|' + '|'.join(COUNT) + r') (?:newest|latest|oldest)(?: files)?\.?', raw)):
            raw = 'select ' + raw
        match = ORDER.fullmatch(raw)
        if not match or not re.search(r'(?i)\b(?:and|both|newest|latest|first|last|oldest|pictures|photos|images|videos|files|pdfs)\b|,', match[1]):
            return
        if re.search(r'(?i)\b(?:then|move|copy|delete|send|open|upload|attach|save|to|into|screenshot)\b', match[1]):
            return
        if h := target(window, raw):
            return cls(h, match[1])

    def run(self, host, window, kinds):
        request = self.request(window, getattr(host, 'order', '') or '')
        if not pointing.local(host) or not request or (request.h, request.what) != (self.h, self.what):
            raise Trouble('Please ask directly in the file window.')
        h = self.h
        def check():
            if door.left() or not native.u.IsWindowEnabled(h) or carry.renaming(h):
                raise Trouble(CHANGED)
        check()
        if native.kind(h) == 'CabinetWClass':
            return explorer(h, self.what, kinds, check)
        return other(h, self.what, kinds, check)


def checked(what, paths, kinds):
    if any(not p.is_absolute() or p.drive.startswith('\\\\') or '$recycle.bin' in str(p).casefold()
           or words.shown(str(p)) != str(p) for p in paths):
        raise Trouble(UNCLEAR)
    return choose(what, paths, kinds)


def explorer(h, what, kinds, check):
    """IFolderView indexes the actual tab, including a sorted or filtered search, not the directory."""
    import pythoncom
    from win32com.shell import shell
    top = pythoncom.MakeIID('{4C96BE40-915C-11CF-99D3-00AA004AE837}')
    result, expired = [], threading.Event()

    def active():
        tab = carry.tab(h)
        if not tab:
            raise Trouble(CHANGED)
        browser = tab._oleobj_.QueryInterface(pythoncom.IID_IServiceProvider).QueryService(top, shell.IID_IShellBrowser)
        view = browser.QueryActiveShellView().QueryInterface(shell.IID_IFolderView)
        folder = view.GetFolder(shell.IID_IShellFolder)
        def path(i):
            return Path(folder.GetDisplayNameOf([view.Item(i)], 0x8000))
        if not 0 < (count := view.ItemCount(2)) <= 2000:
            raise Trouble(UNCLEAR)
        return tab.Document, view, path, [path(i) for i in range(count)]

    def mark():
        _, view, path, paths = active()
        want = checked(what, paths, kinds)
        positions = {p: i for i, p in enumerate(paths)}
        for i, p in enumerate(want):
            index = positions[p]
            check()
            if expired.is_set() or path(index) != p:
                raise Trouble(CHANGED)
            view.SelectItem(index, 1 if i else 1 | 4 | 8 | 16)
        doc, _, _, now = active()
        if checked(what, now, kinds) != want or {Path(x.Path) for x in doc.SelectedItems()} != set(want):
            raise Trouble(CHANGED)
        return want

    def worker():
        pythoncom.CoInitialize()
        try:
            result.append(mark())
        except Trouble as e:
            result.append(e)
        except (pythoncom.com_error, OSError, AttributeError, ValueError):
            result.append(Trouble(CHANGED))
        finally:
            pythoncom.CoUninitialize()
    thread = threading.Thread(target=worker, daemon=True)
    thread.by = threading.current_thread()
    thread.start()
    thread.join(5)
    expired.set()
    check()
    if not result:
        raise Trouble(CHANGED)
    if isinstance(result[0], Trouble):
        raise result[0]
    return result[0]


def other(h, what, kinds, check):
    """Desktop and Open dialogs expose their own Shell list, not an Explorer tab.
    Bind displayed names to disk names only where the hidden extension is unambiguous."""
    import pickers
    from win32com.shell import shell, shellcon
    desktop = native.kind(h) in DESK
    a = page.client()

    def roots():
        if desktop:
            return [Path(shell.SHGetFolderPath(0, n, 0, 0)) for n in (shellcon.CSIDL_DESKTOPDIRECTORY, shellcon.CSIDL_COMMON_DESKTOPDIRECTORY)]
        picker = pickers.file_window(h)
        if picker and picker.kind == 'file' and picker.address:
            root = Path(pickers.text(picker.address).partition(': ')[2])
            if root.is_absolute() and not root.drive.startswith('\\\\'):
                return [root]
        raise Trouble(UNCLEAR)

    def read():
        names = {}
        for root in roots():
            for p in root.iterdir():
                if not p.stat().st_file_attributes & 6:
                    for name in {p.name.casefold(), p.stem.casefold()}:
                        names.setdefault(name, []).append(p)
        kind = 'SysListView32' if desktop else 'UIItemsView'
        lists = a.ElementFromHandle(h).FindAll(4, a.CreatePropertyCondition(30012, kind))
        if lists.Length != 1:
            raise Trouble(UNCLEAR)
        view = lists.GetElement(0)
        selection = view.GetCurrentPattern(10001).QueryInterface(page.U.IUIAutomationSelectionPattern)
        if not selection.CurrentCanSelectMultiple:
            raise Trouble('This window only lets you choose one file.')
        rows = view.FindAll(4, a.CreatePropertyCondition(30003, 50007))
        if not 0 < rows.Length <= 2000:
            raise Trouble(UNCLEAR)
        mapped = {}
        for i in range(rows.Length):
            item = rows.GetElement(i)
            label = item.CurrentName.casefold()
            matches = names.get(label, [])
            if not matches and desktop:           # Recycle Bin, This PC
                continue
            if len(matches) != 1 or matches[0] in mapped:
                raise Trouble(UNCLEAR)
            mapped[matches[0]] = (item, label)
        return selection, mapped

    try:
        selection, mapped = read()
        want = checked(what, list(mapped), kinds)
        for i, p in enumerate(want):
            item, label = mapped[p]
            button = item.GetCurrentPattern(10010).QueryInterface(page.U.IUIAutomationSelectionItemPattern)
            check()
            if item.CurrentName.casefold() != label or p.parent not in roots():
                raise Trouble(CHANGED)
            button.AddToSelection() if i else button.Select()
        check()
        selection, mapped = read()
        picked = selection.GetCurrentSelection()
        if (checked(what, list(mapped), kinds) != want or picked.Length != len(want)
                or {tuple(picked.GetElement(i).GetRuntimeId()) for i in range(picked.Length)} !=
                {tuple(mapped[p][0].GetRuntimeId()) for p in want}):
            raise Trouble(CHANGED)
        return want
    except (page.comtypes.COMError, OSError, AttributeError, ValueError):
        raise Trouble(CHANGED) from None
