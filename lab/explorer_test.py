"""File Explorer itself: a double click goes into a folder, by its name, in the tab that is showing. python lab/explorer_test.py (opens a folder window for a few seconds)"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / "src")]
import native
import strokes
import system

bad = 0


def check(name, ok, more=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, more if not ok else "")


def windows():
    """The folder windows, and what each tab shows."""
    import carry
    out = []
    t = threading.Thread(target=lambda: out.extend(carry.folders()))
    t.start()
    t.join(20)
    return out


with tempfile.TemporaryDirectory() as d:
    d = os.path.realpath(d)
    for name in ("Harbor", "harbor_old", "Harbor/Boats"):
        os.mkdir(os.path.join(d, name))
    Path(d, "list.txt").write_text("three boats")
    had = {h for h, *_ in windows()}
    os.startfile(d)
    system.until(lambda: any(os.path.normcase(p) == os.path.normcase(d) for _, p, _ in windows()), 30, .5)
    mine = [(h, p) for h, p, _ in windows() if os.path.normcase(p) == os.path.normcase(d)]
    check("the folder window opened", len(mine) == 1, windows())
    if mine:
        h = mine[0][0]
        asked, opened, shows = [], [], lambda: [p for x, p, _ in windows() if x == h]
        s = system.System.__new__(system.System)
        s.host = Fake(approve=lambda what, item="": asked.append(what) and False)
        s.open = opened.append
        window = Fake(at=dict(window_id=h), rows={})
        try:
            check("it is a folder window", native.kind(h) == "CabinetWClass", native.kind(h))
            check("a name that is not there is left to the other way", s.enter(window, "harbour") is None)
            check("a file is not opened, its path comes back", s.enter(window, "list.txt") == os.path.join(d, "list.txt") and shows() == [d], shows())
            pen = strokes.Strokes.__new__(strokes.Strokes)
            pen.host = Fake(system=s)
            pen.find = lambda window, at: ((0, 0), dict(role="ListItem", label=at))
            began = time.perf_counter()
            check("a double click goes into the folder", pen.poke(window, "double", "Harbor", {}) is None and shows() == [os.path.join(d, "Harbor")], shows())
            print(f"     {1000 * (time.perf_counter() - began):.0f} ms")
            check("and from there into the next one, without a question", s.enter(window, "boats") is True and shows() == [os.path.join(d, "Harbor", "Boats")] and not asked + opened, (shows(), asked, opened))
        finally:
            if h not in had:
                native.u.PostMessageW(h, 0x10, 0, 0)
                system.until(lambda: not native.u.IsWindow(h), 5, .1)

def folder_jobs():
    import carry, pythoncom, reflex, undo
    # %TEMP% is inside AppData on a normal PC, where silent moves are not allowed.
    with tempfile.TemporaryDirectory(dir=Path.home()) as d:
        root = Path(os.path.realpath(d))
        files = [root / f"Teal {n}.txt" for n in range(4)]
        for p in files:
            p.write_text(p.name)
        had = {h for h, *_ in windows()}
        os.startfile(root)
        mine = lambda: [h for h, path, _ in windows() if h not in had and Path(path) == root]
        assert system.until(mine, 15, .2)
        h, = mine()
        window = Fake(at=dict(window_id=h), app="explorer.exe")
        asked = []
        host = Fake(said="", approve=lambda what, *args, **kw: asked.append(what) or True)
        s = system.System(host, clip=Fake(), sound=Fake(), power=Fake(), display=Fake(), where={"documents": [root]})
        host.system = s

        def choose(mode, count):
            picked = []
            def change():
                pythoncom.CoInitialize()
                try:
                    doc = carry.tab(h).Document
                    doc.CurrentViewMode = mode
                    def ready():
                        here = {Path(x.Path): x for x in doc.Folder.Items()}
                        if not all(p in here for p in files):
                            return False
                        for i, p in enumerate(files[:count]):
                            doc.SelectItem(here[p], 5 if not i else 1)
                        return {Path(x.Path) for x in doc.SelectedItems()} == set(files[:count])
                    system.until(ready, 5, .1)
                    picked.append((doc.CurrentViewMode, {Path(x.Path) for x in doc.SelectedItems()}))
                finally:
                    pythoncom.CoUninitialize()
            t = threading.Thread(target=change)
            t.start(); t.join(8)
            assert picked == [(mode, set(files[:count]))], picked

        def request(words):
            host.said = host.order = host.hummed = words
            asked.clear()
            step = s.quick(reflex.plain(words), window)
            if step:
                s.serve(step, window)
            return step

        try:
            host.terppilot = Fake(past=undo.Past(), check=lambda: None)
            host.terppilot.past.begin()
            choose(4, 1)
            def selected():
                return {Path(x) for x in carry.shows(h, "", selection=True)[1]}
            request("Select Teal 1.txt and Teal 3.txt")
            check("only the named pair in Details", selected() == {files[1], files[3]} and not asked, selected())
            for p in files:
                os.utime(p, (1600000000, 1600000000))
            for order in ("Select the two text files", "The three newest", "Select Teal 2 and Teal 5"):
                try:
                    request(order)
                except system.Trouble:
                    check("ambiguous count, date tie or missing file leaves the selection alone: " + order,
                          selected() == {files[1], files[3]} and not asked, selected())
                else:
                    check("no guess: " + order, False)
            request("All but the last one")
            check("all but the last uses view order", selected() == set(files[:-1]), selected())
            source, target = root / "Green crate", root / "Storage"
            source.mkdir()
            target.mkdir()
            (source / "inside.txt").write_text("fragile")
            request("Drag the folder Green crate into the folder Storage.")
            moved = target / source.name
            check("a whole folder moved", not source.exists() and (moved / "inside.txt").read_text() == "fragile")
            answer = undo.take(host.terppilot, dict(do="undo"))
            check("folder undo brings its contents back", answer and answer[0] and (source / "inside.txt").read_text() == "fragile" and not moved.exists(), answer)
            (source / "inside.txt").unlink()
            source.rmdir()
            target.rmdir()
            for mode in (3, 1):       # Explorer list and icons
                host.terppilot = Fake(past=undo.Past(), check=lambda: None)
                choose(mode, 1)
                host.terppilot.past.begin()
                made = root / "Old Clips"
                request("Make a folder in here called Old Clips")
                selected = [Path(x) for x in carry.shows(h, "", selection=True)[1]]
                check(f"view {mode}: created and selected the named folder without a card",
                      made.is_dir() and selected == [made] and not asked, (selected, asked))
                if made.is_dir():
                    try:
                        request("Create a folder named Old Clips")
                    except system.Trouble:
                        pass
                    check("a duplicate did not make or select a second folder", [p for p in root.iterdir() if p.is_dir()] == [made]
                          and len(host.terppilot.past.done) == 1)
                    if mode == 1:
                        (made / "his.txt").write_text("keep")
                    answer = undo.take(host.terppilot, dict(do="undo"))
                    if mode == 3:
                        check("undo removes the empty folder", answer and answer[0] and not made.exists(), answer)
                    else:
                        check("undo leaves his files in place", answer and not answer[0] and (made / "his.txt").read_text() == "keep", answer)
                for name in ("..", "a/b", "NUL", "A and move these to A"):
                    check("not a single new folder: " + name, not system.ExplorerFiles.request(h, "Make a folder called " + name))
                if mode == 3:
                    request("Create a folder named Spare")
                    spare = root / "Spare"
                    if spare.exists():
                        spare.rename(root / "Original")
                        spare.mkdir()
                        report = undo.take(host.terppilot, dict(do="undo"))
                        check("undo never removes a substitute empty folder", report and not report[0] and spare.is_dir(), report)
                        spare.rmdir()
                        (root / "Original").rmdir()
                del host.terppilot
                for n in (1, 3):
                    choose(mode, n)
                    step = request("Delete Teal 0.txt" if n == 1 else "Delete these files")
                    did = s.kept["done"][-1]["did"] if s.kept["done"] else []
                    check(f"view {mode}: exactly {n} sent to the bin on one yes", len(asked) == 1 and len(did) == n
                          and {Path(p) for kind, p, note in did if kind == "bin" and note and system.binned(p, note)} == set(files[:n])
                          and [p.exists() for p in files] == [i >= n for i in range(4)], (asked, did))
                    if did:
                        s.do_put_back(step, window)
                        check("undo restored the same files", all(p.read_text() == p.name for p in files))
            choose(3, 1)
            album = root / "Album"; album.mkdir()
            s.files.places["desktop"] = [album]    # stands in for a redirected Desktop
            namesake = root / "Desktop"; namesake.mkdir()
            step = request("Copy the selected file to my desktop")
            check("the active tab supplies the source, not the destination", step and not asked
                  and [p.name for p in album.iterdir()] == [files[0].name] and (album / files[0].name).read_bytes() == files[0].read_bytes()
                  and not list(namesake.iterdir()) and len(list(root.glob("Teal*"))) == len(files), asked)
            (album / files[0].name).unlink(missing_ok=True)
            namesake.rmdir()
            del s.files.places["desktop"]
            more = [root / x for x in ("lamp.jpg", "Boat.PNG", "setup-old.exe", "invoice-acme.txt", "invoice-bolt.txt")]
            for p in more:
                p.write_text(p.name)
            for words in ("Delete the invoice.", "Delete the old text file.", "Move everything but the pictures into Album.", "Delete the setup file and the invoice.", "Move all the screenshots into the Album folder."):
                host.said = host.order = host.hummed = words
                check(f"not certain, so the brain finds what he means: {words}", s.quick(reflex.plain(words), window) is None)
            step = request("Move all the pictures into the Album folder.")
            check("all the pictures, by their kind, without a question", step and not asked and {p.name for p in album.iterdir()} == {"lamp.jpg", "Boat.PNG"} and all(p.exists() for p in more[2:]), (step, asked))
            s.do_put_back(step, window)
            check("  and undo", not list(album.iterdir()) and all(p.exists() for p in more))
            host.approve = lambda what, *a, **k: asked.append((what, *a)) or False
            try: request("Delete the old setup file.")
            except system.Declined: pass
            check("the one file with that word in its name, and the question says which", len(asked) == 1 and "setup-old.exe" in asked[0][0] and more[2].exists(), asked)
            host.approve = lambda what, *args, **kw: asked.append(what) or True
            for p in more:
                p.unlink()
            album.rmdir()
            host.hummed = 'Move these to ""'
            check("an empty destination isn't a deletion", not s.quick("move these to", window))
            folder = root / "Finished"
            folder.mkdir()
            for what, n in (("Teal 0.txt", 1), ("these", 3), ("Teal 0.txt, Teal 1.txt and Teal 2.txt", 3)):
                choose(3, 3)
                step = request(f"Move {what} into Finished")
                check(f"move {what} without a second question", not asked and set(folder.iterdir()) == {folder / p.name for p in files[:n]}
                      and [p.exists() for p in files] == [i >= n for i in range(4)], asked)
                if step and s.kept["done"]:
                    s.do_put_back(step, window)
                    check("undo the move", not list(folder.iterdir()) and all(p.read_text() == p.name for p in files))
            prior = folder / files[0].name
            prior.write_text("not mine")
            host.approve = lambda what, *a: asked.append(what) or False
            try:
                request("Move Teal 0.txt to Finished")
            except system.Declined:
                pass
            check("replacing still asks, and no keeps both", len(asked) == 1 and "Replace" in asked[0]
                  and prior.read_text() == "not mine" and files[0].exists(), asked)
            for why in ("selection", "replacement", "missing"):
                choose(3, 1)
                def change(what, *args):
                    asked.append(what)
                    if why == "selection":
                        choose(3, 3)
                    else:
                        files[0].rename(root / "Old.txt")
                        files[0].write_text("replacement")
                    return True
                host.approve = change
                try:
                    request("Delete Missing.txt" if why == "missing" else "Delete these files")
                except system.Trouble:
                    pass
                check(f"{why}: no file removed", len(asked) == (why != "missing") and all(p.exists() for p in files) and not s.kept["done"], asked)
        finally:
            native.u.PostMessageW(h, 0x10, 0, 0)
            system.until(lambda: not native.u.IsWindow(h), 5, .1)


def by_name(h):
    import carry
    import pythoncom
    pythoncom.CoInitialize()
    try:
        carry.tab(h).Document.SortColumns = "prop:System.ItemNameDisplay;"
    finally:
        pythoncom.CoUninitialize()


def newest_files():
    """The planner's read-only newest-files step really sorts the visible Explorer view and changes no file."""
    import carry
    with tempfile.TemporaryDirectory(dir=Path.home()) as d:
        root = Path(os.path.realpath(d))
        now = time.time()
        for name, hours in (("alpha.txt", 9), ("zeta.txt", 0), ("mango.txt", 1), ("beta.txt", 7), ("gamma.txt", 4), ("omega.txt", 2)):
            p = root / name
            p.write_text(name + "\n")
            os.utime(p, (now - hours * 3600, now - hours * 3600))
        for name, hours in (("dir-new", .5), ("dir-old", 8)):
            p = root / name
            p.mkdir()
            os.utime(p, (now - hours * 3600, now - hours * 3600))
        before = {p.name: b"<dir>" if p.is_dir() else p.read_bytes() for p in root.iterdir()}
        host = Fake(hands=None, approve=lambda *a, **k: False, said="")
        s = system.System(host, clip=Fake(), sound=Fake(), power=Fake(), display=Fake(), where={"documents": [root]})
        h = 0
        try:
            answer = s.serve(dict(do="sys", act="recent", **{"in": str(root)}, n=4), None)
            mine = [x for x, p, _ in windows() if os.path.normcase(p) == os.path.normcase(str(root))]
            check("newest files: one folder window", len(mine) == 1, windows())
            if not mine:
                return
            h = mine[0]
            state = carry.view(h, 8)
            want = ["zeta", "mango", "omega", "gamma", "beta", "alpha", "dir-new", "dir-old"]
            check("newest files: visible view is date-sorted",
                  str(state.get("sort", "")).casefold().startswith("prop:-system.datemodified;")
                  and [x.get("name") for x in state.get("items", [])] == want
                  and state.get("visible") == want, state)
            check("newest files: answer names the top files", all(x in answer for x in ("zeta.txt", "mango.txt", "omega.txt", "gamma.txt")), answer)
            check("newest files: no file was created, renamed or changed", {p.name: b"<dir>" if p.is_dir() else p.read_bytes() for p in root.iterdir()} == before)
            window = Fake(at=dict(window_id=h), app="explorer.exe")
            again = s.serve(dict(do="sys", act="recent", **{"in": "this"}, n=2), window)
            check("newest files: this folder uses the open window", "zeta.txt" in again and "mango.txt" in again, again)
            check("newest files: the first one of them is what \"open it\" means", s.found[:1] == [str(root / "zeta.txt")], s.found)
            system.until(lambda: s.files.ready[str(root)].is_set(), 5, .1)
            had = windows()
            told = s.serve(dict(do="sys", act="recent", n=5), window)
            check("newest files: of all folders, told by their dates, and no window for it", [Path(p).name for p in s.found[:3]] == ["zeta.txt", "mango.txt", "omega.txt"] and "all of them together" in told and windows() == had, told)
            t = threading.Thread(target=by_name, args=(h,))
            t.start()
            t.join(10)
            host.terppilot = Fake(goal="what did I just save here", halted=False, steps=[])
            say = "You just saved alpha.txt and beta.txt."
            check("newest files: names in the order of the alphabet are no answer", system.until(lambda: s.undated("what did I just save here", say, []), 3, .1))
            carry.sort_newest(h)
            check("newest files: sorted by date they are", system.until(lambda: not s.undated("what did I just save here", say, []), 3, .1))
        finally:
            if h:
                native.u.PostMessageW(h, 0x10, 0, 0)
                system.until(lambda: not native.u.IsWindow(h), 5, .1)


newest_files()
folder_jobs()
print("all good" if not bad else f"{bad} failed")
os._exit(bool(bad))
