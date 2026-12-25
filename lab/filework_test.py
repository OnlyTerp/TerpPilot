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

# ---- moments the way they are said
check("\"1 minute 30\" is not one minute", lambda: [media.clock(x) for x in ("1 minute 30", "1m30", "1 minute and 30", "1h30", "2 hours 5 minutes 10")] == [90, 90, 90, 5400, 7510] or media.clock("1 minute 30"))
check("\"1:20 min\" is not twenty minutes", lambda: [media.clock(x) for x in ("1:20 min", "1:20s", "1:05:10")] == [80, 80, 3910])
check("what it says itself it understands", lambda: [media.clock(media.spoken(x)) for x in (45, 80, 600, 7500)] == [45, 80, 600, 7500])
check("and all the others as before", lambda: [media.clock(x, 600) for x in (80, "80", "1:20", "1m20s", "2 minutes", "-30", "-1:20", "-1 minute 30", "end", "2 minutes and 5 seconds", ".5s")] == [80, 80, 80, 80, 120, 570, 520, 510, 600, 125, .5])

print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
