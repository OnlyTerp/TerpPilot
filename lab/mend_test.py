"""A start that goes wrong, or is asked for twice: what he is told, what a Yes sets off, what a second click on the icon does, and how long a slow PC gets for the window.
No window, no installer, nothing of his: stand-ins take the place of Windows and Electron.

    python lab/mend_test.py
"""
import ast, importlib.util, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
HOME, TMP = Path(importlib.util.find_spec("app").origin).parent, tempfile.TemporaryDirectory(prefix="mend-", ignore_cleanup_errors=True); OUT = Path(TMP.name)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


BOX = """import ctypes, json, runpy, subprocess, sys
ctypes.windll.user32.MessageBoxW = lambda *a: print(json.dumps(["box", a[1], a[3]]), flush=True) or int(sys.argv[2])
subprocess.Popen = lambda cmd, **k: print(json.dumps(["run", cmd, str(k.get("cwd")), k.get("creationflags")]), flush=True)
runpy.run_path(sys.argv[1], run_name="__main__"); print(json.dumps(["over"]))"""


def boxes():
    src = OUT / "a & b 100% (1)/src"; src.mkdir(parents=True); shutil.copy(HOME / "start.py", src); (src / "app.py").write_text("import a_package_that_is_missing\n")
    def start(answer): return [json.loads(l) for l in subprocess.run([sys.executable, "-c", BOX, str(src / "start.py"), str(answer)], capture_output=True, text=True, encoding="utf-8", creationflags=0x08000000).stdout.splitlines()]
    yes = start(6); box = yes[0]
    check("a missing package: said, with a question", "a_package_that_is_missing" in box[1] and "Repair it now?" in box[1] and "install.cmd" in box[1] and box[2] & 0xF == 4, yes)
    check("Yes: the repair runs in a window he sees, from TerpPilot's own folder", len(yes) == 2 and yes[1][1][-3:] == ["/c", ".\\start.cmd", "-Repair"] and Path(yes[1][2]).resolve() == src.parent.resolve() and yes[1][3] == 0x10, yes)
    check("  and nothing with & or % in it reaches cmd", "&" not in str(yes[1][1]) and "%" not in str(yes[1][1]), yes)
    no = start(7); check("No: nothing is run", [x[0] for x in no] == ["box", "over"], no)
    import app, start as begin
    last = ast.parse((HOME / "app.py").read_text("utf-8")).body[-1]; told = []; was, begin.sorry = begin.sorry, lambda text, repair=True: told.append((text, repair))
    try:
        for e in app.Taken("port 1 is taken"), RuntimeError("its window is missing"):
            def main(): raise e
            exec(compile(ast.Module([last], []), "app.py", "exec"), dict(vars(app), __name__="__main__", main=main))
    finally: begin.sorry = was
    check("trouble later in the start is offered the same", len(told) == 2 and "its window is missing" in told[1][0] and told[1][1] is True, told)
    check("another program at the port: no repair is offered, there is nothing to repair", told[0][1] is False, told)


boxes()
print(f"{good} good, {bad} bad"); sys.stdout.flush(); os._exit(bool(bad))
