"""system.py: what must not stay behind, such as folders that have gone. No window, no model, nothing of this PC: the disk and the devices are made up.

    python lab/leftover_test.py
"""
import ntpath, sys, threading, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import pc, system, undo
Fake = types.SimpleNamespace; bad = []
def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if not ok else ""), flush=True); ok or bad.append(name)
def like(module, **other): return Fake(**{**{n: getattr(module, n) for n in dir(module) if not n.startswith("__")}, **other})

print("--- a folder is renamed, moved or thrown away: Windows tells only of the folder it was in")
top, disk = r"C:\Pictures", {r"C:\Pictures": ["Trip", "Work"], r"C:\Pictures\Trip": ["harbor.jpg", "Day 2"], r"C:\Pictures\Trip\Day 2": ["boat.jpg"], r"C:\Pictures\Work": ["desk.jpg"]}
shut, real = set(), system.os; system.os = Fake(path=like(ntpath, isdir=lambda p: p in disk))
F = system.Files.__new__(system.Files); F.places, F.dirs, F.dirty, F.limit, F.lock, F.hurry, F.halt, F.rest, F.stopped, F.roots = {}, {}, set(), 40_000, threading.RLock(), threading.Event(), False, {}, False, [top]
F.scan = lambda d, only=None: [] if d in shut else [(n, "folder" if f"{d}\\{n}" in disk else "jpg", 5, 1e9, 1e9) for n in disk.get(d, [])]
def knows(*changed): F.dirty.update(changed); F.fresh(); return sorted(f"{d}\\{r[0]}"[len(top) + 1:] for d, rows in F.dirs.items() for r in rows if r[1] != "folder")
F.hurry.set(); F.walk(top, top); check("all of it is known", knows() == [r"Trip\Day 2\boat.jpg", r"Trip\harbor.jpg", r"Work\desk.jpg"], knows())
disk[top] = ["Lisbon", "Work"]; disk[r"C:\Pictures\Lisbon"], disk[r"C:\Pictures\Lisbon\Day 2"] = disk.pop(r"C:\Pictures\Trip"), disk.pop(r"C:\Pictures\Trip\Day 2")
got = knows(top); check("renamed: its files are found once, where they are now", got == [r"Lisbon\Day 2\boat.jpg", r"Lisbon\harbor.jpg", r"Work\desk.jpg"], got)
shut.add(top); got = knows(top); check("a folder that cannot be read just now: what is in the folders below is still known", len(got) == 3, got); shut.clear(); knows(top)
disk[top] = ["Work"]; del disk[r"C:\Pictures\Lisbon"], disk[r"C:\Pictures\Lisbon\Day 2"]
got = knows(top + "\\*"); check("thrown away, and too much happened at once to tell of each: gone here as well", got == [r"Work\desk.jpg"], got); system.os = real

print(f"{len(bad)} failed: {'; '.join(bad)}" if bad else "all good"); import os; os._exit(bool(bad))
