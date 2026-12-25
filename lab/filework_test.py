"""media.py without ffmpeg and without a recording: which file is meant, which moment, and what lies in a zip. Everything in a folder of its own.

    python lab/filework_test.py
"""
from here import LAB, ROOT, SCRATCH
import os, shutil, sys, threading, time, types, zipfile
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import media, pc
RUN, good = Path(SCRATCH) / "filework", []
def check(name, f):
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(ok is True); print("PASS" if ok is True else "FAIL", name, why or ("" if ok is True else repr(ok)[:300]), flush=True)
def refuses(f):
    try: return f()
    except pc.Trouble: return True

class Host:
    """What host.py gives, as far as it is needed here."""
    data, said, yes = RUN, "", staticmethod(lambda: True)
    push = log = say = lambda s, *a, **k: None
    def approve(s, *a): return s.yes()
class Files:
    how, places = "", {}
    def __init__(s): s.dirty = set()
    def find(s, *a): return [], 0, []
shutil.rmtree(RUN, ignore_errors=True); (RUN / "obs").mkdir(parents=True)
host = Host(); host.system = types.SimpleNamespace(found=[], fresh=0, files=Files()); host.system.whole = lambda: host.system.found
m = media.Media(host, RUN / "obs"); m.marked = lambda w: ([], None)
def done():
    j = m.jobs[-1]; assert j.over.wait(20), "it did not end"
    return j

# ---- a name in another alphabet
for n, name in enumerate(("Интервью", "会議 2", "Größe", "newest")):
    (RUN / "obs" / f"{name}.mp4").write_text(name, "utf-8"); os.utime(RUN / "obs" / f"{name}.mp4", (time.time() - 900 + n, time.time() - 900 + n))
check("a name in another alphabet is that file, and not his newest recording", lambda: [m.named(x).stem for x in ("Интервью", "会議 2.mp4", "größe")] == ["Интервью", "会議 2", "Größe"])
check("one that is not there is said, and nothing else is taken", lambda: refuses(lambda: m.named("Отчёт")))
check("\"the last video\" still is the newest", lambda: [m.named(x).stem for x in ("the last video", "recording")] == ["newest"] * 2)

print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
