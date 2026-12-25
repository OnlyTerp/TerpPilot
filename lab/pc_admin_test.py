"""PCs where not everything is his to do: two people signed in at once, a PC that his company manages, an account without administrator rights.

    python lab/pc_admin_test.py        stand-ins only. Reads this PC and changes nothing on it
"""
from here import SCRATCH            # noqa: F401  a temp folder of its own
import ctypes, json, os, shutil, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src"), str(ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def free():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


def raised(do):
    try: return do()
    except Exception as e: return e


HOLDS = """import ctypes, sys, zlib
from pathlib import Path
k = ctypes.WinDLL("kernel32"); k.CreateMutexW(None, False, "Global\\\\TerpPilot-%08x" % zlib.crc32(str(Path(sys.argv[1]).resolve()).casefold().encode()))
print("ready", flush=True); sys.stdin.read()"""


def two_people(home):
    """Fast user switching: she is still signed in with her TerpPilot running, and he starts his."""
    import app, callers, system
    class Opened(Exception): pass
    def shell(port, *a, **k): raise Opened(port)
    kept = app.shell, app.SPARE, app.find_window, system.entries
    hers = app.Server(port=free(), logs=home / "her/calls"); hers.run(); spare = free()
    if not hasattr(ctypes.windll.ntdll, "wine_get_version"):            # Wine lists who listens without saying who that is
        check("who listens at a port is known without any rights", callers.holder(hers.port) == os.getpid() and callers.holder(spare) is None, (callers.holder(hers.port), os.getpid()))
    holder, callers.holder = callers.holder, lambda port: os.getpid() if port == hers.port else None
    app.shell, app.SPARE, app.find_window = shell, (spare,), lambda pid=None: None
    # here both run in one process, so the list of processes is asked twice: hers counts as one of another session
    sessions = lambda pid, there: lambda: [NS(pid=pid, c=(0, there)), NS(pid=pid + 1, c=(0, 1))]
    me, app.os = os, NS(**{**{n: getattr(os, n) for n in dir(os) if not n.startswith("__")}, "getpid": lambda: os.getpid() + 1})
    try:
        system.entries = sessions(me.getpid(), 1); check("one of his own session is his", not app.elsewhere(hers.port))
        system.entries = sessions(me.getpid(), 2); check("one of another session is somebody else's", app.elsewhere(hers.port)); check("nobody at that port: nobody's", not app.elsewhere(spare))
        his, t = home / "his", time.time(); server = app.Server(port=hers.port, logs=his / "calls"); r = raised(lambda: app.main(server, his))
        check("she has the usual port: his starts at the next one, at once and not never", isinstance(r, Opened) and r.args == (spare,) and time.time() - t < 6, (r, time.time() - t))
        check("  and other programs of his find it there", (his / "port").is_file() and (his / "port").read_text() == str(spare))
        both = home / "both"; both.mkdir(); p = subprocess.Popen([sys.executable, "-c", HOLDS, str(both)], stdin=subprocess.PIPE, stdout=subprocess.PIPE); p.stdout.readline()
        app.SPARE = (free(),); r = raised(lambda: app.main(app.Server(port=hers.port, logs=both / "calls"), both))
        check("both start it from one folder: it says so, and mixes nothing up", isinstance(r, app.Settled) and "same folder" in str(r) and not (both / "port").exists(), r)
        p.stdin.close(); p.wait(); check("she has closed hers: the folder is his", not app.taken(both)); check("  and his own is no reason against it", not app.taken(both))
        app.SPARE = (); r = raised(lambda: app.main(app.Server(port=hers.port, logs=home / "third/calls"), home / "third"))
        check("no port is left: that is said, and not that another program has it", isinstance(r, app.Settled) and "too many people" in str(r), r)
    finally: app.os = me; callers.holder = holder; app.shell, app.SPARE, app.find_window, system.entries = kept


def ruled_out(home):
    """AppLocker at work, or Smart App Control on a new PC at home: Windows does not let a file of ours run."""
    import doctor, hands, stage
    words, usual = "Dieses Programm wurde durch eine Gruppenrichtlinie geblockt.", ctypes.FormatError        # as a German Windows puts it
    ctypes.FormatError = lambda n=0: {1260: words, 4551: "Diese Datei wurde von einer Richtlinie blockiert."}.get(n) or usual(n); program, library = OSError(None, words, None, 1260), ImportError(f"DLL load failed while importing _core: {words}")
    check("a program that a rule refuses", "a rule on this PC" in stage.refusal(program) and "does not change that" in stage.refusal(program), stage.refusal(program))
    check("  App Control says it with a number of its own", bool(stage.refusal(OSError(None, "", None, 4551))))
    check("  a library, where only Windows' own words tell", stage.refusal(library) == stage.refusal(program), stage.refusal(library))
    check("a file that is gone, no rights, a missing package: none of that is a rule", not any(map(stage.refusal, (FileNotFoundError(2, "gone"), PermissionError(13, "no"), ImportError("No module named 'cv2'"), RuntimeError("")))))
    # the box at the start
    at, box, says = home / "start", ctypes.windll.user32.MessageBoxW, []; at.mkdir(); shutil.copy(ROOT / "src/start.py", at)
    import runpy
    ctypes.windll.user32.MessageBoxW = lambda _, text, *more: says.append(text)
    try:
        for e in (f"ImportError({str(library)!r})", "ImportError('No module named aiohttp')"):
            (at / "app.py").write_text("raise " + e, "utf-8")
            try: runpy.run_path(str(at / "start.py"), run_name="__main__")
            except SystemExit: pass
    finally: ctypes.windll.user32.MessageBoxW = box
    check("the start says so, and does not send him to install it again", len(says) == 2 and "a rule on this PC" in says[0] and "install.cmd" not in says[0], says)
    check("  where a part is only missing, it still does", "install.cmd" in says[1], says)
    # the hands, and the health check
    real, hands.subprocess = hands.subprocess, NS(Popen=lambda *a, **k: raised_(program), PIPE=-1, DEVNULL=-3)
    try:
        h = object.__new__(hands.Hands); h.closed, h.started, h.cursor, h.session, h.driver = False, -9e9, None, "x", "x"
        check("the driver is refused later on: the same words", str(raised(h.again)) == stage.refusal(program), raised(h.again))
        doctor.rows.clear(); doctor.SHORT, driver, hands.DRIVER = True, hands.DRIVER, Path(__file__); doctor.hands(); hands.DRIVER = driver
        check("the health check names the rule as well", doctor.rows[-1]["fix"] == stage.refusal(program), doctor.rows)
    finally: hands.subprocess = real
    load, doctor.importlib = doctor.importlib, NS(import_module=lambda name: raised_(library)); doctor.packages(); doctor.importlib = load
    ctypes.FormatError = usual; check("  also where it is a library", doctor.rows[-1]["fix"] == stage.refusal(program), doctor.rows[-1])


def raised_(e): raise e


def main():
    home = Path(tempfile.mkdtemp(prefix="admin-"))
    try:
        for part in PARTS: part(home)
    finally: shutil.rmtree(home, ignore_errors=True)
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)


PARTS = [two_people, ruled_out]
if __name__ == "__main__": main()
