"""Keeping what is on a page, with the browser's own buttons and without a model: "bookmark this", "save this as a PDF", "download this as plain text".

None of it needs the keyboard, and each is only done when there is something to show for it: the star that says it is on, or the file on the disk.
What the browser would send to a real printer is never pressed, and a program is not fetched from here.
"""
import os
import re
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import disguise
import native
import page as pages
import pickers
import words
from page import comtypes
from pc import Trouble
from pilot import RUNS, Unsure

PAGE = r"(?:page|site|website|web page|article|tab)"
BOOKMARK = re.compile(rf"(?:bookmark|favou?rite) (?:this|the(?: current)?) {PAGE}|(?:bookmark|favou?rite) this|(?:add|save|put) (?:this|the(?: current)?)(?: {PAGE})? (?:to|in|into|under|as) (?:my |the |a )?(?:bookmarks?|favou?rites?)(?: bar)?|(?:make|set) a bookmark (?:of|for) (?:this|the)(?: {PAGE})?")
PDF = re.compile(rf"(?:save|print|export|download|turn|convert|keep) (?:this|the)(?: whole)?(?: {PAGE})? (?:as|to|into|in) (?:an? )?(?:pdf|p d f)(?: file)?(?: (?:called|named|as) (?P<name>.+))?|(?:make|create) (?:me )?a pdf (?:of|from|out of) (?:this|the)(?: whole)?(?: {PAGE})?(?: (?:called|named) (?P<other>.+))?")
FETCH = re.compile(r"(?:download|save) (?:this|the|that)(?: (?P<what>(?!pages?\b|sites?\b|website\b|tabs?\b)[\w-]+(?: [\w-]+)?))??(?: file)?(?: (?:as|in)(?: an?)? (?P<kind>[\w ]+?))?(?: (?:file|format|version))?(?: (?:to|in|into) (?:my |the )?downloads(?: folder)?)?")
FOLDER = re.compile(r"(?i)\b(?:and|then|,)\s+(?:then |please |just )*(?:put|save|move|file|add|name|call|rename|send|mail|email|share|open|attach) (?:it|this|that|the (?:file|bookmark|pdf|download))\b")
STAR = re.compile(r"(?i)bookmark|favou?rit|lesezeichen|marcador|signet|marque-page|preferit|segnalibr|bladwijzer|zak\u0142ad|ulubion|bokm\u00e4rk|bogm\u00e6rk|bokmerk")
# What each browser calls its own things, by class or by id: Chrome 1xx, Edge 159 and Firefox 162, as seen in the real ones
STARS = re.compile(r"StarView|PageActionView|^star-button-box$")
PRESS, CANCEL, MENUS = {"action-button", "print", "print-button"}, {"cancel-button", "cancel"}, {"p": "appMenu-print", "s": "appMenu-save-file"}
KEPT = re.compile(r"(?i)^(?:edit|remove|change)\b|bearbeiten|entfernen|modifier|supprimer|editar|quitar|modifica|rimuovi|bewerken")
KINDS = {"plain text": "txt", "text": "txt", "txt": "txt", "pdf": "pdf", "epub": "epub", "ebook": "epub", "e book": "epub", "kindle": "mobi azw3", "csv": "csv", "zip": "zip", "word": "docx doc", "excel": "xlsx xls", "spreadsheet": "xlsx xls ods csv", "json": "json",
         "xml": "xml", "mp3": "mp3", "audio": "mp3 m4a wav ogg", "png": "png", "jpg": "jpg jpeg", "jpeg": "jpg jpeg", "image": "png jpg jpeg webp gif", "picture": "png jpg jpeg webp gif", "photo": "jpg jpeg png webp", "powerpoint": "pptx ppt", "markdown": "md", "svg": "svg", "tar": "tar gz tgz"}
FILES = set(" ".join(KINDS.values()).split()) | {"rtf", "odt", "log", "yaml", "yml", "ini", "7z", "gz", "mp4", "webm"}
MORE = re.compile(r"(?i)\b(?:other|more|all|alle|weitere|otros|más|autres|altri|outros) (?:file )?(?:formats?|downloads?|formate|formatos|formati)\b")
COMING, READ = 6, 25                    # seconds until a file has to be on its way after a press, and for the browser to get a page ready to print


def ending(url):
    """What kind of file this address is, or nothing. "1342.txt.utf-8" is a text."""
    name = unquote(urlsplit(str(url or "")).path).rpartition("/")[2].casefold()
    return next((x for x in reversed(name.split(".")[1:]) if x in FILES), "")


def asked(said, url="", whole=""):
    """The step for these words, or nothing. whole: all he said, when this is only its beginning. "And put it in the travel folder" says how the bookmark is meant, and alone it would not say what to put there."""
    if FOLDER.search(whole):
        return None
    if BOOKMARK.fullmatch(said) and not (said in ("bookmark this", "favorite this", "favourite this") and re.search(r"(?:^|[/.])(?:x|twitter|reddit|tiktok|instagram)\.com", url)):       # there it is the post
        return dict(act="bookmark")
    if m := PDF.fullmatch(said):
        name = m["name"] or m["other"]
        return dict(dict(act="pdf"), **(dict(name=name) if name else {}))
    if (m := FETCH.fullmatch(said)) and (not m["kind"] or m["kind"] in KINDS):
        if said.startswith("save") and not m["kind"] and (m["what"] or not ending(url)):
            return None                         # "save this": a form, a document or a post
        return dict(act="download", **(dict(kind=m["kind"]) if m["kind"] else dict(kind=m["what"]) if m["what"] in KINDS else {}))
    return None


class Keeper:
    """One such request, in one browser window."""
    def __init__(self, host, page, check):
        self.host, self.page, self.check, self.hwnd = host, page, check, page.at["window_id"]
        self.a, self.fox = pages.client(), bool(getattr(page, "fox", False))
        if not getattr(page, "doc", None):
            page.steady()

    # ---- the browser's own buttons ------------------------------------------------
    def small(self):
        """The other windows of this browser that show: a menu, a list, the little window behind the star."""
        out, pid = [], native.w.DWORD()
        native.u.GetWindowThreadProcessId(self.hwnd, native.c.byref(pid))
        def one(h, _):
            of = native.w.DWORD()
            native.u.GetWindowThreadProcessId(h, native.c.byref(of))
            if of.value == pid.value and h != self.hwnd and native.u.IsWindowVisible(h) and native.kind(h).startswith(("Chrome_WidgetWin", "Mozilla")):
                out.append(h)
            return True
        native.u.EnumWindows(native.PROC(one), 0)
        return out

    def root(self, hwnd=0):
        return self.a.ElementFromHandle(hwnd or self.hwnd)

    def every(self, root, kind=None, **props):
        found = root.FindAll(4, self.a.CreatePropertyCondition(pages.KIND, kind) if kind else self.a.CreatePropertyCondition(30011, props["AutomationId"]) if "AutomationId" in props else self.a.CreateTrueCondition())
        return [e for e in map(found.GetElement, range(found.Length)) if all(getattr(e, "Current" + k) == v for k, v in props.items())]

    @staticmethod
    def key(e):
        return tuple(e.GetRuntimeId() or ())

    @staticmethod
    def invoke(e):
        e.GetCurrentPattern(10000).QueryInterface(pages.U.IUIAutomationInvokePattern).Invoke()

    @property
    def edge(self):
        """Edge writes no shortcuts into its menu on Windows, and its star cannot be pressed from here. There it is the shortcut itself, for this window only."""
        return str(getattr(self.page, "app", "")).casefold() == "msedge.exe"

    def order(self, key, *through):
        """The browser's own print or save."""
        self.page.chord("ctrl+" + key) if self.edge else self.invoke(self.menu(key, *through))

    def until(self, test, wait, step=.05):
        end = time.perf_counter() + wait
        while True:
            self.check()
            try:
                if hit := test():
                    return hit
            except comtypes.COMError:           # it is just being drawn
                pass
            if time.perf_counter() > end:
                return None
            time.sleep(step)

    def star(self):
        """The star of the browser itself. What a page calls so lies inside its document, and is not asked."""
        bars = [e for e in self.every(self.root(), 50021) if not pages.drawn(e, self.root(), vivaldi=False)]
        some = [b for bar in bars for b in self.every(bar, 50000) if STAR.search(b.CurrentName or "")]
        return next((b for b in some if STARS.search(b.CurrentClassName or "") or STARS.search(b.CurrentAutomationId or "")), None) or (some[0] if len(some) == 1 else None)       # beside it stands the button for the list of all of them, and one of his bookmarks can have that word in its name

    def bookmark(self):
        star = self.star()
        if not star:
            raise Unsure("this browser does not show its star, so nothing was marked")
        was, title = star.CurrentName, self.title()
        if KEPT.search(was):
            return "It is in your bookmarks already."
        before, says = set(self.small()), lambda: (s := self.star()) and s.CurrentName != was and s.CurrentName
        press = (lambda: self.page.chord("ctrl+d")) if self.edge else lambda: self.invoke(self.star())
        press()
        if self.fox:                            # its star changes when the little window behind it closes. Never with Escape: that takes the new mark away again
            if done := self.until(lambda: next((b for box in self.every(self.root(), AutomationId="editBookmarkPanelDoneButton") for b in self.every(box, 50000)), None), 1.5):
                self.invoke(done)
            now = self.until(says, 8)           # after a few seconds it closes by itself
        else:
            now = self.until(says, 3) or self.star() and self.star().CurrentName == was and not press() and self.until(says, 3)          # Edge does not hear it in its first seconds
        for h in set(self.small()) - before:         # the little window with its name: closing it keeps the mark, its other button takes it away again
            try:
                if close := next(iter(self.every(self.root(h), 50000, ClassName="ImageButton")), None):
                    self.invoke(close)
            except comtypes.COMError:
                pass
        if not now:
            raise Trouble("I pressed the star, and it does not say that the page is marked")
        return f"Bookmarked {' '.join(title.split())[:80] or 'this page'}."

    def menu(self, key, *through):
        """The entry of the browser's menu with this shortcut behind it, in whatever language. through: is it one level further down."""
        if self.fox:
            button = next(iter(self.every(self.root(), AutomationId="PanelUI-menu-button")), None)
            if not button:
                raise Unsure("this browser's menu cannot be read from here")
            self.invoke(button)
            if not (found := self.until(lambda: next((e for h in (0, *self.small()) for e in self.every(self.root(h), 50000) if (e.CurrentAutomationId or "").startswith(MENUS[key])), None), 2)):
                self.invoke(button)             # it closes again
                raise Unsure("the browser's menu has no such entry")
            return found
        button = next(iter(self.every(self.root(), 50000, ClassName="BrowserAppMenuButton")), None)
        if not button:
            raise Unsure("this browser's menu cannot be read from here")
        opened, had = set(), set(self.small())
        button.GetCurrentPattern(10005).QueryInterface(pages.U.IUIAutomationExpandCollapsePattern).Expand()
        ends = re.compile(rf"(?i)(?:ctrl|strg|control)\s*\+\s*{key}$")
        def hit():
            opened.update(set(self.small()) - had)
            return next((e for h in opened for e in self.every(self.root(h), 50011) if ends.search((e.CurrentName or "").strip())), None)
        found = self.until(hit, 1.5)
        if not found and through:
            items = [e for h in list(opened) for e in self.every(self.root(h), 50011)]
            for e in items:                     # those that lead further say so
                if not (p := e.GetCurrentPattern(10005)):
                    continue
                try:
                    p.QueryInterface(pages.U.IUIAutomationExpandCollapsePattern).Expand()
                except comtypes.COMError:
                    continue
                if found := self.until(hit, .5):
                    break
        if not found:
            self.shut(button)
            raise Unsure("the browser's menu has no such entry")
        return found

    def shut(self, button):
        try:
            button.GetCurrentPattern(10005).QueryInterface(pages.U.IUIAutomationExpandCollapsePattern).Collapse()
        except comtypes.COMError:
            pass

    def title(self):
        """The page's own name, as its tab says it: the window adds the browser's."""
        tab = next((t for t in self.page.glance().tabs if t["selected"]), None)
        return " ".join((tab or {}).get("label", "").split()) or " ".join(self.page.title.split())

    # ---- files ----------------------------------------------------------------------
    @property
    def folder(self):
        return Path(self.host.addons["system"].files.places["downloads"][0])

    def free(self, name):
        """A name that nothing has there, so nothing is replaced and nothing has to be asked."""
        stem, dot, end = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", name).strip(" .").rpartition(".")
        for n in range(1, 1000):
            path = self.folder / f"{stem[:100]}{f' ({n})' if n > 1 else ''}{dot}{end}"
            if not path.exists():
                return path.name

    def saved(self, name, wait=20):
        """Fills in the file window that comes up, and gives the file once it is whole."""
        part = self.host.addons.get("pickers") or self.host.owner("pick")
        if not part or not self.until(lambda: part.find(self.page), wait):
            raise Trouble("no window came up to save it in")
        name = self.free(name)
        part.serve(dict(do="pick", act="save", name=name, **{"in": "downloads"}), self.page)
        path = self.folder / name
        whole = lambda: path.exists() and path.stat().st_size and not pickers.written_to(path) and path
        if not self.until(whole, 30, .1):
            raise Trouble(f"{name} is not in the downloads folder")
        return path

    def pdf(self, name=""):
        had = {self.key(e) for kind in (50000, 50003) for e in self.every(self.root(), kind)}
        self.order("p")
        new = lambda kind: [e for e in self.every(self.root(), kind) if self.key(e) not in had]          # a page can have a "Save" and a list of printers of its own
        called = lambda e, names: bool(names & {*(e.CurrentClassName or "").split(), e.CurrentAutomationId})
        def form():
            return next((e for e in new(50000) if called(e, PRESS) and e.CurrentIsEnabled), None)
        save = self.until(form, READ, .2)
        if not save:
            raise Trouble("the browser did not get this page ready to print")
        cancel, boxes = next((e for e in new(50000) if called(e, CANCEL)), None), new(50003)
        to = next((e for e in boxes if e.CurrentAutomationId == "printer-picker"), None) or next((e for e in boxes if "pdf" in self.value(e).casefold()), None) or next(iter(boxes), None)
        try:
            if not to or "pdf" not in self.value(to).casefold():
                self.choose(to)
                save = self.until(form, READ, .2)
            if not to or not save or "pdf" not in self.value(to).casefold():
                raise Trouble("the printer that is chosen there makes no PDF, so I printed nothing")
            self.check()
            self.invoke(save)
            path = self.saved((name or self.title() or "page").removesuffix(".pdf") + ".pdf")
        except BaseException:
            try:
                cancel and self.invoke(cancel)
            except (comtypes.COMError, ValueError):
                pass
            raise
        with open(path, "rb") as f:
            if f.read(5) != b"%PDF-":
                raise Trouble(f"{path.name} was saved, and it is no PDF")
        return f"Saved {path.name} in Downloads."

    @staticmethod
    def value(e):
        try:
            return e.GetCurrentPattern(10002).QueryInterface(pages.U.IUIAutomationValuePattern).CurrentValue or ""
        except (comtypes.COMError, ValueError):
            return ""

    def choose(self, box):
        """Another printer is chosen there: the one that makes a PDF."""
        if not box:
            return
        try:
            box.GetCurrentPattern(10005).QueryInterface(pages.U.IUIAutomationExpandCollapsePattern).Expand()
        except (comtypes.COMError, ValueError):
            return
        option = self.until(lambda: next((e for h in [self.hwnd, *self.small()] for e in self.every(self.root(h), 50007) if "pdf" in (e.CurrentName or "").casefold()), None), 2)
        if option:
            try:
                option.GetCurrentPattern(10010).QueryInterface(pages.U.IUIAutomationSelectionItemPattern).Select()
            except (comtypes.COMError, ValueError):
                self.invoke(option)
            self.until(lambda: "pdf" in self.value(box).casefold(), 3)

    def there(self):
        """The files in the downloads folder: how large each is."""
        with os.scandir(self.folder) as entries:
            return {e.name: (e.stat().st_size, e.stat().st_mtime_ns) for e in entries if e.is_file()}

    def came(self, before):
        """A file that has come since, whole. None while nothing has, "" while one is on its way."""
        half = lambda n: n.casefold().endswith(pickers.PARTIAL + (".tmp",))
        new = [n for n, x in self.there().items() if before.get(n) != x]
        if not new:
            return None
        done = [n for n in new if not half(n) and self.there().get(n, (0,))[0]]
        return "" if len(done) != 1 or any(map(half, new)) or pickers.written_to(self.folder / done[0]) else done[0]

    def link(self, kind):
        """The one link on the whole page for this: by the kind of its file, or with "download" for a name. Two that differ are for the brain."""
        ends = set(KINDS.get(kind, "").split())
        rows = [r for r in pages.rows_of(self.page.doc.FindAllBuildCache(4, self.a.kinds, self.a.wanted), self.page.known_page, True) if r["role"] in ("Hyperlink", "Button") and r["label"]]
        said = lambda r: " ".join(words.clean(r["label"]))
        if kind:
            fits = [r for r in rows if r["role"] == "Hyperlink" and ending(r["value"]) in ends] or [r for r in rows if re.search(rf"\b(?:{re.escape(kind)}|{'|'.join(ends)})\b", said(r)) and "download" in said(r)]
            named = [r for r in fits if re.search(rf"\b{re.escape(kind)}\b", said(r))]
            fits = named or fits
        else:
            fits = [r for r in rows if re.fullmatch(r"(?:download|download (?:this|the|it|now|file|here)(?: \w+)?|herunterladen|télécharger|descargar|scarica|baixar)", said(r))]
        return fits[0] if fits and len({r["value"] or r["id"] for r in fits}) == 1 else None

    def shown(self, row):
        """It was found on the whole page. Here it comes into view, and is one of the controls that can be judged and pressed."""
        from surf import seen
        seen(self.page, row)
        self.page.read()
        if row["id"] not in self.page.rows:
            raise Unsure("that link does not come into view")
        return self.page.rows[row["id"]]

    def unfold(self, kind):
        """The other formats can lie behind one press that only shows them, on this same page."""
        rows = [r for r in pages.rows_of(self.page.doc.FindAllBuildCache(4, self.a.kinds, self.a.wanted), self.page.known_page, True) if MORE.search(r["label"] or "") and r["el"].GetCurrentPattern(10005)]
        if not kind or len(rows) != 1:
            return None
        try:
            rows[0]["el"].GetCurrentPattern(10005).QueryInterface(pages.U.IUIAutomationExpandCollapsePattern).Expand()
        except comtypes.COMError:
            return None
        return self.until(lambda: self.link(kind), 2, .15)

    def download(self, kind=""):
        here, ends = self.page.url, set(KINDS.get(kind, "").split())
        if ending(here) and (not kind or ending(here) in ends):
            return self.keep(here)
        if kind == "pdf" and not self.link(kind):
            return self.pdf()
        row = self.link(kind) or self.unfold(kind)
        if not row:
            raise Unsure("more than one thing here, or none, can be meant. Press the one he means, then wait for the file with pick download")
        row = self.shown(row)
        address = str(row.get("value") or "")
        if Path(unquote(urlsplit(address).path)).suffix.casefold() in RUNS or disguise.acts(address, self.host.terppilot.spoken) or self.host.terppilot.pressing(row["id"], self.page):
            raise Unsure("that one is no plain file, so it is pressed the usual way")
        if not (spot := self.host.terppilot.aim(row, self.page)):
            raise Unsure("something lies over that link")
        before = self.there()
        self.check()
        self.page.tap(*spot)
        def next_():
            if (name := self.came(before)) is not None:
                return ("file", name)
            now = self.page.read().url
            return ("page", now) if now != here and ending(now) and not self.page.loading() else None
        got = self.until(next_, COMING, .1)
        if not got:
            raise Trouble(f"I pressed {row['label'][:60]!r}, and no file came")
        if got[0] == "page":                    # the browser shows such a file instead of saving it
            return self.keep(got[1])
        name = got[1] or self.until(lambda: self.came(before), 240, .3)
        if not name:
            raise Trouble("the file is still coming")
        return f"Downloaded {name}."

    def keep(self, url):
        """The file that the browser is showing, as it is."""
        end = ending(url)
        name = unquote(urlsplit(url).path).rpartition("/")[2]
        if end and not name.casefold().endswith("." + end):
            name = name[:name.casefold().rindex("." + end)] + "." + end
        self.order("s", "further")
        return f"Saved {self.saved(name).name} in Downloads."
