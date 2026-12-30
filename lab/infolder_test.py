"""Orders about the folder that File Explorer shows: copy named files into another one, and how many files there are. Real files, a stand-in for the window.

    python lab/infolder_test.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

from here import ROOT
sys.path[:0] = [ROOT]
import reflex
import system
import undo

good = []


def check(what, ok, more=""):
    good.append(bool(ok)); print("ok  " if ok else "NO  ", what, "" if ok else more, flush=True)


NAMES = ("photo-team.jpg", "photo-desk.jpg", "meeting-notes.txt", "budget-2026.csv")
with tempfile.TemporaryDirectory(dir=Path.home()) as d, patch.object(system.native, "kind", lambda h: "CabinetWClass"), patch.object(system.carry, "renaming", lambda h: False), patch.object(system.u, "IsWindowEnabled", lambda h: True):
    root = Path(os.path.realpath(d)) / "Office"
    for x in ("Clients", "Archive"):
        (root / x).mkdir(parents=True)
    for x in NAMES:
        (root / x).write_text(x)
    (root / "Clients/novak.txt").write_text("hers")
    (root / "desktop.ini").write_text("x"); system.k.SetFileAttributesW(str(root / "desktop.ini"), 6)
    marked = []
    with patch.object(system.carry, "shows", lambda h, name="", selection=False, **k: (str(root), [str(p) for p in marked])):
        asked, yes = [], [True]
        host = Fake(said="", approve=lambda what, *a, **k: asked.append(what) or yes[0], terppilot=Fake(past=undo.Past(), check=lambda: None))
        s = system.System(host, clip=Fake(), sound=Fake(), power=Fake(), display=Fake(), where={"documents": [root]})
        window = Fake(at=dict(window_id=7), app="explorer.exe")

        def say(words, window=window):
            host.said = host.order = host.hummed = words
            asked.clear(); host.terppilot.past.begin()
            step = s.quick(reflex.plain(words), window)
            return step, s.serve(step, window) if step else None

        inside = lambda f: sorted(p.name for p in (root / f).iterdir())
        step, told = say("Copy photo-team.jpg and photo-desk.jpg into the Clients folder.")
        check("two named files are copied, and the first ones stay", step and inside("Clients") == ["novak.txt", "photo-desk.jpg", "photo-team.jpg"] and all((root / x).read_text() == x for x in NAMES) and not asked, (step, told, asked))
        check("he hears which and where", told == "Copied photo-team.jpg and photo-desk.jpg to Clients.", told)
        back = undo.take(host.terppilot, dict(do="undo")); check("undo that takes the copies away and nothing else", inside("Clients") == ["novak.txt"] and all((root / x).exists() for x in NAMES), back)
        marked[:] = [root / NAMES[2]]; say("Copy this file to Archive"); check("the marked one", inside("Archive") == [NAMES[2]] and (root / NAMES[2]).exists(), inside("Archive")); marked.clear()
        (root / "Clients/photo-team.jpg").write_text("another one"); yes[0] = False
        try: say("Copy photo-team.jpg to the Clients folder"); told = ""
        except Exception as e: told = type(e).__name__
        check("one of that name is there already: it asks, and a no keeps it", len(asked) == 1 and (root / "Clients/photo-team.jpg").read_text() == "another one", (asked, told)); yes[0] = True
        for words in ("Copy that to the clipboard.", "Copy this to my notes", "Copy photo-team.jpg to Nowhere", "Copy the invoice into Clients", "Copy ../secret.txt to Clients"):
            host.said = host.order = host.hummed = words; asked.clear(); step = s.quick(reflex.plain(words), window)
            check(f"left to the brain: {words}", step is None and not asked, step)
        check("moving still works", say("Move budget-2026.csv to Archive")[1] == "Moved budget-2026.csv to Archive." and not (root / "budget-2026.csv").exists())
        check("files and folders are not the same", say("How many files are in this folder?")[1] == "There are 3 files and 2 folders in Office.", say("How many files are in this folder?"))
        check("only those of a kind", (say("How many pictures are in here?")[1], say("how many folders are there in here")[1]) == ("There are 2 pictures in Office.", "There are 2 folders in Office."), say("How many pictures are in here?"))
        check("where the new folder goes is no part of its name", [(x := system.ExplorerFiles.request(7, w)) and x.what for w in ("Create a new folder called Reports here.", "Make a folder named Tax papers in this folder", 'Make a folder called "Reports here"', "Make a folder here called Hereford")] == ["Reports", "Tax papers", "Reports here", "Hereford"], [(x := system.ExplorerFiles.request(7, w)) and x.what for w in ("Create a new folder called Reports here.", "Make a folder named Tax papers in this folder", 'Make a folder called "Reports here"', "Make a folder here called Hereford")])
        for words, w in (("How many files are in this folder?", Fake(at=dict(window_id=7), app="chrome.exe")), ("How many files are in the zip?", window), ("How many people work here?", window)):
            step = s.quick(reflex.plain(words), w); check(f"not about this folder: {words} {w.app}", not step or step.get("act") != "inside", step)
print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))
