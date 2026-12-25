"""tidy.py by itself: what it plans for a folder and how it names things. Files of its own in a temporary folder; no window, no model. What system.py does with it is in tidy_test.py.

    python lab/order_test.py
"""
import builtins, os, shutil, sys, tempfile, time, zipfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import system, tidy

OUT, good, OLD = Path(os.path.realpath(tempfile.mkdtemp(prefix="order-"))), [], time.time() - 9 * 86400
def check(name, f):
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(bool(ok)); print("ok   " if ok else "FAIL ", name, why, flush=True)
def put(name, data=b"x" * 100, when=OLD): p = OUT / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data); os.utime(p, (when, when)); return p
class Row:                          # one line of a folder. The day a file was made cannot be set everywhere, so here it is the day it was changed
    def __init__(s, e): t = e.stat(); s.name, s.path, s.is_dir, s.is_file, s.is_symlink = e.name, e.path, e.is_dir, e.is_file, e.is_symlink; s.stat = lambda **k: Fake(st_file_attributes=0, st_size=t.st_size, st_mtime=t.st_mtime, st_ctime=t.st_mtime)
def plan(folder, **more):
    real, away = os.scandir, tidy.away; os.scandir, tidy.away = lambda d: [Row(e) for e in real(d)], lambda p: False
    try: return tidy.plan(str(OUT / folder), system.KINDS, **more)
    finally: os.scandir, tidy.away = real, away


def unreadable():
    for n in ("bill.pdf", "bill (1).pdf", "cat.png", "cat (1).png"): put("mess/" + n)
    real = builtins.open
    def shut(path, *a, **k):
        if str(path).endswith("bill (1).pdf"): raise PermissionError(13, "in use", str(path))
        return real(path, *a, **k)
    builtins.open = shut
    try: moves, out = plan("mess")
    finally: builtins.open = real
    return {os.path.basename(a) for a, _ in moves} == {"bill.pdf", "bill (1).pdf", "cat.png"} and [os.path.basename(p) for p, _ in out] == ["cat (1).png"]
check("one file that nobody can read does not stop the whole folder, and is not called a copy", unreadable)

shutil.rmtree(OUT, True); print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
