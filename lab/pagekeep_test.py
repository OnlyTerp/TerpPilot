"""Bookmark, save as PDF, download: which words mean it, and that each counts only with something to show for it, see src/pagekeep.py. No window: the browser is a stand-in.

    python lab/pagekeep_test.py
"""
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as Fake

from here import LAB, ROOT
sys.path[:0] = [ROOT, LAB]
import pagekeep as K
import surf
from pc import Trouble
from pilot import Unsure

good = []


def check(what, ok, more=""):
    good.append(bool(ok)); print("ok  " if ok else "NO  ", what, "" if ok else more, flush=True)


def fails(kind, f):
    try:
        f()
    except kind as e:
        return str(e) or "yes"
    return ""


# ---- his words ---------------------------------------------------------------------
wiki = Fake(tap=1, app="chrome.exe", url="https://en.wikipedia.org/wiki/Lighthouse", at=dict(window_id=1))
quick = lambda said, url=wiki.url: surf.Surf(Fake()).quick(said, Fake(**{**vars(wiki), "url": url})) or {}
for said in ("Bookmark this page.", "Bookmark this", "Can you add this to my favorites?", "Save this page to my bookmarks", "Favorite this site"):
    check(f"a bookmark: {said}", quick(said).get("act") == "bookmark", quick(said))
for said in ("Save this page as a PDF.", "Print this to PDF", "Make a PDF of this article", "Export this page as pdf", "Turn this into a PDF"):
    check(f"a PDF: {said}", quick(said).get("act") == "pdf", quick(said))
check("with its name", quick("Save this page as a PDF called harbour notes").get("name") == "harbour notes")
check("the book as text", quick("Download this book as plain text.") == dict(do="web", act="download", kind="plain text"), quick("Download this book as plain text."))
check("download this", quick("Download this.") == dict(do="web", act="download"))
check("save this is a download only where a file is showing", not quick("Save this") and quick("Save this", "https://a.example/b/report.pdf").get("act") == "download")
check("on the page is found, not saved", quick("Find the word Pharos on this page").get("act") == "find")
for said, url in (("Bookmark this", "https://x.com/home"), ("Download this video for me from the second tab", wiki.url), ("Save this post", wiki.url), ("Download Blender", wiki.url), ("Print this", wiki.url), ("Save it", wiki.url), ("Download this as a surprise", wiki.url), ("Bookmark this page and close it", wiki.url)):
    check(f"left to the brain: {said}", quick(said, url).get("act") not in ("bookmark", "pdf", "download"), quick(said, url))
for whole, mine in (("Bookmark this and put it in the travel folder", False), ("Save this page as a PDF, then send it to Anna", False), ("Bookmark this page and play some music", True), ("Bookmark this page", True)):
    first = re.split(" and |, then ", whole)[0]
    check(f"what comes behind says what is meant with it: {whole}", bool(surf.Surf(Fake(goal=whole)).quick(first, Fake(**vars(wiki)))) == mine)
check("what kind of file an address is", [K.ending(x) for x in ("https://g.org/ebooks/1342.txt.utf-8", "https://a.b/c.pdf?x=1", "https://a.b/wiki/Node.js", "https://a.b/c.html", "https://a.b/")] == ["txt", "pdf", "", "", ""])


# ---- what the browser shows decides ---------------------------------------------------
class Button:
    def __init__(self, name, press=lambda: None, kind="", value="", id=""): self.CurrentName, self.go, self.CurrentClassName, self.value, self.CurrentIsEnabled, self.CurrentAutomationId = name, press, kind, value, True, id


def keeper(folder, **over):
    k = K.Keeper.__new__(K.Keeper)
    k.host = Fake(addons=dict(system=Fake(files=Fake(places=dict(downloads=[Path(folder)])))), terppilot=Fake(spoken="", pressing=lambda *a: over.get("asks", ""), aim=lambda row, page: (40, 60)))
    k.page, k.check, k.hwnd = Fake(title="Lighthouse - Google Chrome", url=wiki.url, glance=lambda: Fake(tabs=[dict(selected=True, label="Lighthouse")])), lambda: None, 1
    k.small, k.root, k.fox, k.key = list, lambda h=0: None, False, id
    k.invoke = lambda b: b.go(); k.value = lambda b: b.value
    for name, what in over.items(): setattr(k, name, what)
    return k


with tempfile.TemporaryDirectory() as folder:
    star = Button("Bookmark this tab"); star.go = lambda: setattr(star, "CurrentName", "Edit bookmark for this tab")
    k = keeper(folder, star=lambda: star)
    check("the star says that it is on", k.bookmark() == "Bookmarked Lighthouse.")
    pressed = []; star.go = lambda: pressed.append(1)
    check("a second time it is there already, and nothing is pressed", "already" in k.bookmark() and not pressed)
    dead = Button("Bookmark this tab"); k = keeper(folder, star=lambda: dead); real, K.time.perf_counter = K.time.perf_counter, iter(range(0, 9999, 3)).__next__
    said = fails(Trouble, k.bookmark); K.time.perf_counter = real
    check("a star that stays off is no bookmark", "does not say" in said, said)
    check("no star: the brain hears so", fails(Unsure, keeper(folder, star=lambda: None).bookmark))

    # Edge does not hear the first press in its first seconds, and Firefox says it only when its little window has closed
    real, K.time.perf_counter = K.time.perf_counter, lambda n=iter(range(0, 99999)): next(n)
    count = []; edge = Button("Add this page to favorites (Ctrl+D)", kind="StarView"); edge.go = lambda: count.append(1) or len(count) > 1 and setattr(edge, "CurrentName", "Edit favorite for this page (Ctrl+D)")
    said = keeper(folder, star=lambda: edge).bookmark(); check("Edge: pressed once more when nothing changed", said == "Bookmarked Lighthouse." and len(count) == 2, (said, count))
    fire = Button("Bookmark this page (Ctrl+D)", id="star-button-box"); panel = Button("", id="editBookmarkPanelDoneButton"); done = Button("Save", lambda: setattr(fire, "CurrentName", "Edit this bookmark (Ctrl+D)"), id="main-button"); count.clear(); fire.go = lambda: count.append(1)
    k = keeper(folder, star=lambda: fire, fox=True, root=lambda h=0: None, every=lambda root, kind=None, **p: [panel] if p.get("AutomationId") == panel.CurrentAutomationId else [done] if root is panel else [])
    said = k.bookmark(); check("Firefox: its little window is closed with its own button, and the star is pressed once", said == "Bookmarked Lighthouse." and len(count) == 1, (said, count))
    slow = Button("Bookmark this page (Ctrl+D)"); slow.go = lambda: count.append(1); count.clear(); k = keeper(folder, star=lambda: slow, fox=True, every=lambda *a, **p: []); said = fails(Trouble, k.bookmark); check("Firefox: a star that stays off is no bookmark, and is not pressed again", "does not say" in said and len(count) == 1, (said, count))
    K.time.perf_counter = real
    bar = Button("bar"); mine = Button("Bookmarks of mine"); menu = Button("Favorites"); K.pages.drawn, was = lambda *a, **k: False, K.pages.drawn
    pick = lambda *some: K.Keeper.star(Fake(root=lambda: None, every=lambda root, kind: [bar] if kind == 50021 else list(some)))
    check("the star, and not the list of favorites or a bookmark called so", pick(menu, mine, edge) is edge and pick(mine, fire) is fire and pick(menu, mine) is None and pick(menu) is menu); K.pages.drawn = was
    pressed = []; item = Button("Print\u2026 Ctrl+P", id="appMenu-print-button2"); top = Button("Firefox", lambda: pressed.append("menu"), id="PanelUI-menu-button")
    fx = keeper(folder, fox=True, every=lambda root, kind=None, **p: [top] if p.get("AutomationId") == "PanelUI-menu-button" else [item, top]); check("Firefox: its menu by its own names", fx.menu("p") is item and pressed == ["menu"], pressed)

    # Edge 159 on Windows, as its real window showed: no shortcut stands in the menu, and the star only knows its default action
    keys = []; ed = keeper(folder); ed.page.app = "msedge.exe"; ed.page.chord = keys.append; ed.menu = lambda *a: keys.append("menu"); ed.order("p"); ed.order("s", "further"); check("Edge: print and save by its own keys, for this window only", keys == ["ctrl+p", "ctrl+s"], keys)
    mark = Button("Add this page to favorites (Ctrl+D)", lambda: keys.append("invoke")); ed.star = lambda: mark; keys.clear(); ed.page.chord = lambda k: (keys.append(k), setattr(mark, "CurrentName", "Edit favorite for this page (Ctrl+D)"))
    said = ed.bookmark(); check("Edge: so is the star, which cannot be pressed there, and the star still has to say it", said == "Bookmarked Lighthouse." and keys == ["ctrl+d"], (said, keys))

    printed = []
    def shown(to, writes=b"%PDF-1.7", names=(dict(kind="action-button"), dict(kind="cancel-button"), dict(kind="md-select")), page=()):
        def save(): printed.append(to); (Path(folder) / "Lighthouse.pdf").write_bytes(writes)
        rows = {50000: [x for x in page if not x.value], 50003: [x for x in page if x.value]}
        def sheet(): rows[50000] += [Button("Save", save, **names[0]), Button("Cancel", lambda: printed.append("cancel"), **names[1])]; rows[50003] += [Button("Destination", value=to, **names[2])]
        return keeper(folder, menu=lambda *a: Button("Print", sheet), every=lambda root, kind=None, **p: rows.get(kind, []), choose=lambda box: None, saved=lambda name: Path(folder) / name)
    check("saved as a PDF, and it is one", shown("Save as PDF").pdf() == "Saved Lighthouse.pdf in Downloads." and printed == ["Save as PDF"], printed)
    # as the real ones name them: Edge 159 and Firefox 162, seen with a screen reader's eyes on Linux
    for who, names in dict(Edge=(dict(kind="fui-Button print"), dict(kind="fui-Button cancel"), dict(id="input-39")), Firefox=(dict(kind="primary", id="print-button"), dict(id="cancel-button"), dict(id="printer-picker"))).items():
        printed.clear(); check(f"{who}: saved as a PDF", shown("Save to PDF", names=names).pdf() == "Saved Lighthouse.pdf in Downloads." and printed == ["Save to PDF"], printed)
        printed.clear(); said = fails(Trouble, shown("HP LaserJet", names=names).pdf); check(f"{who}: a real printer never prints", said and printed == ["cancel"], (said, printed))
    printed.clear(); own = [Button("Save", lambda: printed.append("his form"), "action-button"), Button("Format", kind="md-select", value="PDF")]
    check("a Save and a PDF list on the page itself are not the browser's", shown("Save as PDF", page=own).pdf() and printed == ["Save as PDF"], printed)
    printed.clear(); said = fails(Trouble, shown("HP LaserJet", page=own).pdf); check("nor does such a list pass for the printer", said and printed == ["cancel"], (said, printed))
    printed.clear(); said = fails(Trouble, shown("HP LaserJet").pdf)
    check("a real printer never prints", said and printed == ["cancel"], (said, printed))
    printed.clear()
    check("a file that is no PDF is not called one", "no PDF" in fails(Trouble, shown("Save as PDF", b"<html>").pdf))

    (Path(folder) / "a.txt").write_text("x")
    check("a name that is taken gets a number", keeper(folder).free("a.txt") == "a (2).txt" and "/" not in keeper(folder).free("a/b.txt"))

    def pressing(name, content, url=wiki.url, **over):
        row = dict(id=5, label="Plain Text", value=url, role="Hyperlink")
        k = keeper(folder, link=lambda kind: row, shown=lambda r: r, **over); k.page.loading = lambda: False; k.page.read = lambda: k.page
        taps = []
        def tap(x, y): taps.append((x, y)); (Path(folder) / name).write_text(content)
        k.page.tap = tap
        return k, taps
    written, K.pickers.written_to = K.pickers.written_to, lambda p: False
    k, taps = pressing("book.txt", "words " * 9)
    check("the file that came is named", k.download("plain text") == "Downloaded book.txt." and len(taps) == 1)
    k, taps = pressing("setup.exe", "x", "https://a.example/setup.exe")
    check("a program is not fetched from here", fails(Unsure, k.download) and not taps)
    k, taps = pressing("x.txt", "x", asks="Press Download")
    check("nor what he would be asked about", fails(Unsure, k.download) and not taps)
    K.pickers.written_to = written
    k = keeper(folder, link=lambda kind: None, unfold=lambda kind: None)
    check("nothing that fits: the brain takes it", fails(Unsure, lambda: k.download("epub")))

print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
