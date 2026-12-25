"""Beside security software: files that a scanner holds for a moment, folders that Windows guards, parts that were taken away, connections that are opened on the way.

    python lab/pc_av_test.py        no model, no network, no window. Nothing on the PC is changed, and nobody is ever told to switch protection off
"""
import ctypes, json, os, re, ssl, subprocess, sys, tempfile, threading, time, types
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import brain, chores, configure, doctor, fixit, hands, media, parts, pc, pdfform, pilot, plain, stage, system, tidy             # noqa: E401
good, total, ROOT = 0, 0, Path(tempfile.mkdtemp(prefix="av-"))
KEPT = []


def check(name, ok, seen=""):
    global good, total
    total += 1; good += bool(ok); print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"\n        {seen!r}"[:600]), flush=True)


def failed(do):
    """What it says when it does not work, or None."""
    try: do()
    except Exception as e: return f"{type(e).__name__}: {e}"


def scanned(path, seconds=.6):
    """A scanner reads the file, and lets nobody rename it meanwhile."""
    f = open(path, "rb"); KEPT.append(threading.Timer(seconds, f.close)); KEPT[-1].start()


def locked(path):
    """Held by a program that lets others read it and nothing else."""
    k = ctypes.WinDLL("kernel32"); k.CreateFileW.restype = ctypes.c_void_p
    h = k.CreateFileW(str(path), 0x80000000, 1, None, 3, 0, None); return lambda: k.CloseHandle(ctypes.c_void_p(h))


def put(name, text="old"):
    p = ROOT / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, "utf-8"); return p


def held():
    p = put("settings.json"); scanned(p)
    check("a scanner holds a settings file for more than half a second: the new one is written all the same", failed(lambda: pc.keep(p, "new")) is None and p.read_text() == "new", p.read_text())
    p = put("mine.json"); f = open(p, "rb"); t = time.time(); said = failed(lambda: pc.keep(p, "new")); f.close()
    check("  held for good: said within seconds, and the old one is whole", said and "mine.json cannot be written" in said and time.time() - t < 4 and p.read_text() == "old", said)
    with mock.patch.object(parts, "FILE", put("data/setup.toml", '[brain]\nuse = "claude"\n')):
        scanned(parts.FILE); said = failed(lambda: configure.write(dict(brain=dict(use="chatgpt"))))
        check("setup.toml is held while install.cmd writes it: the choice is there afterwards", said is None and "chatgpt" in parts.FILE.read_text("utf-8"), said)
    a, b = put("clips/~1 Match.mp4", "video"), ROOT / "clips/Match.mp4"
    m = media.Media.__new__(media.Media); m.lock, m.kept, m.book = threading.RLock(), dict(made=[], renames=[]), ROOT / "media.json"
    scanned(a, 1.5); said = failed(lambda: m.done((a, b), "ready")); check("a scanner reads the finished video: it gets its name a moment later, and is not thrown away", said is None and b.exists(), said)
    a, b, m.book = put("clips/~2 Cup.mp4", "video"), ROOT / "clips/Cup.mp4", put("media2.json", "{}"); free = locked(m.book)
    said = failed(lambda: m.done((a, b), "ready")); free(); check("  the list of videos cannot be written: the video still counts as made", said is None and b.exists(), said)
    one, two, real, n = put("trip/a.txt", "a"), put("trip/b.txt", "b"), os.rename, []
    def rename(x, y):
        real(x, y); n.append(y)
        if len(n) == 2: scanned(y)
    with mock.patch.object(os, "rename", rename): said = failed(lambda: tidy.rename([(str(one), str(ROOT / "trip/1.txt")), (str(two), str(ROOT / "trip/2.txt"))]))
    time.sleep(.7); check("two files get new names, and a scanner looks at one in between: both are renamed, none is left with a name of ours", said is None and sorted(os.listdir(ROOT / "trip")) == ["1.txt", "2.txt"], (said, os.listdir(ROOT / "trip")))
    to = ROOT / "small.jpg"; said = failed(lambda: chores.write(str(to), lambda f: (f.write(b"x"), scanned(f"{to}.part")))); check("a small picture that a scanner reads gets its name", said is None and to.exists(), said)
    at = put("menus.json"); w = types.SimpleNamespace(at=dict(window_id=0), known=lambda: None, menus=[], memory=ROOT, file=lambda: at); free = locked(at)
    said = failed(lambda: pilot.Window.keep_paths(w, [["File", "Open"]])); free(); check("what a menu holds cannot be written down: the step goes on", said is None, said)


GUARD = "Controlled folder access"
WEAKER = re.compile(r"(?i)exclu|white ?list|allow ?list|\ballow\b|exception|(?:switch|turn)(?:ed)? (?:it |them |this )?off|disable|anyway")


def guarded():
    there, no, gone = Path.home() / "Documents", PermissionError(13, "Permission denied"), FileNotFoundError(2, "No such file or directory")
    there.is_dir() or (there := Path.home())
    new = there / "never-made-by-this-test.txt"
    with mock.patch.object(pc, "guarding", lambda: True):
        for e in no, gone:
            said = pc.barred(e, new); check(f"Windows guards the folder ({e.strerror}): said, with the name of the setting", GUARD in said and "Ransomware protection" in said and there.name in said and not WEAKER.search(said), said)
        told = plain.failed(pc.Trouble(said)); check("  and he hears all of it", "Ransomware protection." in told and "..." not in told, told)
        check("a file that another program has open is not blamed on it", pc.barred(OSError(13, "in use", None, 32), new) == "")
        check("a folder that is not there is not, either", pc.barred(gone, there / "no such folder" / "x.txt") == "")
        check("nor what is denied outside his own folders", pc.barred(no, Path(os.environ.get("SystemRoot", r"C:\Windows")) / "x.txt") == "")
        with mock.patch.object(Path, "mkdir", side_effect=gone): said = failed(lambda: pc.keep(ROOT / "s.json", "x"))
        check("a file of ours that it stops says so", GUARD in said, said)
        z = ROOT / "holiday.zip"
        import zipfile
        with zipfile.ZipFile(z, "w") as f: f.writestr("a.txt", "a")
        with mock.patch.object(zipfile.ZipFile, "extract", side_effect=gone): said = failed(lambda: tidy.unzip(str(z)))
        check("a whole zip in a guarded folder is not called damaged", GUARD in said and "damaged" not in said, said)
        j = types.SimpleNamespace(start=None, check=lambda: None, note=None)
        def start(line, stderr, **more): stderr.write(b"Error opening output file: No such file or directory"); return types.SimpleNamespace(stdout=[], wait=lambda: 1)
        j.start = start; said = failed(lambda: media.Job.ffmpeg(j, ["-i", "x", str(ROOT / "y.mp4")], 1, "Cutting")); check("a video that cannot be put there says why, and not that something broke", said.startswith("Trouble") and GUARD in said, said)
    with mock.patch.object(pc, "guarding", lambda: False):
        check("where Windows guards nothing, nothing is said about it", pc.barred(no, new) == "")
    import winreg
    for values, on in ({"SOFTWARE\\Microsoft": 1}, True), ({"SOFTWARE\\Microsoft": 2}, False), ({"SOFTWARE\\Microsoft": 0}, False), ({}, False), ({"SOFTWARE\\Policies": 0, "SOFTWARE\\Microsoft": 1}, False), ({"SOFTWARE\\Policies": 1, "SOFTWARE\\Microsoft": 0}, True):
        def key(root, path):
            got = next((v for k, v in values.items() if path.startswith(k + "\\")), None)
            if got is None: raise FileNotFoundError(2, "no key")
            k = mock.MagicMock(); k.__enter__.return_value = got; return k
        with mock.patch.object(winreg, "OpenKey", key), mock.patch.object(winreg, "QueryValueEx", lambda k, n: (k, 4)): check(f"the setting is read as it stands: {values}", pc.guarding() is on, pc.guarding())


if __name__ == "__main__":
    for part in [held, guarded]:
        try: part()
        except Exception as e: check(f"{part.__name__} runs to its end", False, repr(e))
    [t.join() for t in KEPT]
    print(f"\n{good}/{total}")
    os._exit(good != total)
