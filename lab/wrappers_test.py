"""Many programs that start at once on a fresh installation: each of them has what it needs to speak to Windows' accessibility.

    python lab/wrappers_test.py             5 rounds of 20 programs
    python lab/wrappers_test.py 50          50 rounds
    python lab/wrappers_test.py 50 old      the same with comtypes alone, as it was up to 0.5.4: this must fail

It works on a copy of comtypes in a temp folder. The one of this Python is not touched.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
ROUNDS, OLD, MANY = int((sys.argv[1:] or [5])[0]), "old" in sys.argv, 20
WAITS = "import sys, time; sys.coinit_flags = 0; time.sleep(max(0, float(sys.argv[1]) - time.time())); "
USES = "; assert U.IUIAutomation2 and U.IUIAutomationTextPattern and A.IAccessible"
NEW = WAITS + "import wrappers; m = wrappers.ready(); U, A = m['UIAutomationClient'], m['Accessibility']" + USES
BEFORE = WAITS + "import comtypes.client as c; U = c.GetModule('UIAutomationCore.dll'); A = c.GetModule('oleacc.dll')" + USES
bad = 0


def check(what, good, more=""):
    global bad
    bad += not good
    print("ok   " if good else "FAIL ", what, "" if good else more, flush=True)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    top = Path(tmp) / "packages"
    shutil.copytree(Path(importlib.util.find_spec("comtypes").origin).parent, top / "comtypes", ignore=shutil.ignore_patterns("gen", "test", "__pycache__"))
    gen = top / "comtypes" / "gen"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(top), str(SRC), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)}

    def start(code, at=0.0):
        return subprocess.Popen([sys.executable, "-c", code, str(at)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", creationflags=0x08000000)

    def ends(programs):
        """The last line of each that did not come through."""
        said = [(p.communicate(timeout=120)[0].strip().splitlines() or ["nothing"], p.returncode) for p in programs]
        return [lines[-1] for lines, code in said if code]

    def made():
        return {p.name: p.read_bytes() for p in gen.glob("*.py")}

    def complete(file):
        """Its last lines are there and Python can read it. The order of the names in it differs each time."""
        text = file.read_text("mbcs")
        compile(text, file.name, "exec")
        return "\n__all__ = [" in text and len(text) > 500

    failed, spoilt, left = [], 0, 0
    for n in range(ROUNDS):
        shutil.rmtree(gen, ignore_errors=True)
        assert not gen.exists()
        failed += (now := ends([start(BEFORE if OLD else NEW, time.time() + 1.5) for _ in range(MANY)]))
        spoilt += bool(now)
        left += len(list(gen.glob("new-*")))
    print(f"      {ROUNDS} rounds of {MANY}: {len(failed)} programs did not start, in {spoilt} rounds. {sorted(set(failed))[:4]}")
    check("many programs at once on a fresh installation all start", not failed)
    check("nothing half done stays there", not left and len(made()) >= 5, f"{left} {sorted(made())}")

    if not OLD:
        good = made()
        for what, name, cut in (("half a file", "Accessibility.py", .6), ("a file cut off at the end of a line", "UIAutomationClient.py", None), ("an empty file", "Accessibility.py", 0),
                                ("half of the big one", next(x for x in good if x.startswith("_944DE083")), .5), ("half of what both need", next(x for x in good if x.startswith("_00020430")), .5),
                                ("the big one cut off at the end of a line", next(x for x in good if x.startswith("_944DE083")), None), ("what both need cut off at the end of a line", next(x for x in good if x.startswith("_00020430")), None)):
            shutil.rmtree(gen / "__pycache__", ignore_errors=True)
            whole = good[name]
            (gen / name).write_bytes(whole[:whole.index(b"__all__")] if cut is None else whole[:int(len(whole) * cut)])
            failed = ends([start(NEW, time.time() + 1) for _ in range(6)])
            check(f"{what} from before is made anew", not failed and complete(gen / name), str(failed))
        when = {p.name: p.stat().st_mtime_ns for p in gen.glob("*.py")}
        check("what is whole is not written again", not ends([start(NEW)]) and when == {p.name: p.stat().st_mtime_ns for p in gen.glob("*.py")})

        shutil.rmtree(gen, ignore_errors=True)
        holds = start("import time, wrappers; w = wrappers.alone(); w.__enter__(); print('has it', flush=True); time.sleep(60)")
        holds.stdout.readline()
        next_ = start(NEW)
        time.sleep(1)
        waits = next_.poll() is None
        holds.kill()
        check("one that is ended in the middle of it holds nobody up", waits and not ends([next_]), f"waited: {waits}")
        holds.communicate()

        shutil.rmtree(gen, ignore_errors=True)
        full = "import pathlib; real = pathlib.Path.mkdir\ndef mkdir(p, *a, **k):\n    if p.name.startswith('new-'): raise OSError(28, 'No space left on device')\n    return real(p, *a, **k)\npathlib.Path.mkdir = mkdir\n"
        check("where nothing can be written it starts all the same", not (failed := ends([start(full + NEW)])) and not (gen / "Accessibility.py").exists(), str(failed))
        shutil.rmtree(gen, ignore_errors=True)
        setup = subprocess.run([sys.executable, str(SRC / "wrappers.py")], env=env, capture_output=True, text=True, timeout=120, creationflags=0x08000000)
        check("the way setup calls it", not setup.returncode and not setup.stderr and len(made()) >= 5 and all(complete(gen / x) for x in made() if x != "__init__.py"), setup.stderr[-300:])

        shutil.rmtree(gen, ignore_errors=True)
        check("page.py comes up on a fresh installation", not (failed := ends([start("import page; assert page.U.IUIAutomation2 and page.U.IAccessible") for _ in range(3)])), str(failed))

print("ALL GOOD" if not bad else f"{bad} FAILED")
sys.exit(bool(bad))
