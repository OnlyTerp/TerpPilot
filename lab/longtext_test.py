"""A long text in Notepad can be written over a second time. Read with its first 400 letters only, it counted as changed.

    python lab/aside.py lab/longtext_test.py
"""
from here import LAB, ROOT
import ctypes as c, os, subprocess, sys, tempfile, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import knobs, native, pilot, system
from hands import Hands
h, f, title = Hands("longtext"), os.path.join(tempfile.mkdtemp(), "Long practice.txt"), "Long practice.txt - Notepad"
open(f, "w").close(); p = subprocess.Popen(["notepad.exe", f]); good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:400]}", flush=True)


try:
    system.until(lambda: native.u.FindWindowW(None, title), 20, .2); x = native.u.FindWindowW(None, title); time.sleep(1)
    pid = c.c_ulong(); native.u.GetWindowThreadProcessId(x, c.byref(pid)); g = pilot.Window(h, pid.value, x).read(); a = pilot.TerpPilot(h, None, lambda *a, **k: True); a.spoken = a.order = a.goal = "Write it down"
    at = next(i for i, r in g.rows.items() if r["role"] == "Edit")
    for n in range(3):
        text = "\r\n".join(f"Row {k} of text number {n}" for k in range(60))
        try: g.read(); a.form.stirred = True; a.act(dict(do="set", id=at, value=text), g); why = ""
        except pilot.Stop as e: why = str(e)
        edit = native.u.FindWindowExW(x, None, "Edit", None); check(f"written, time {n + 1}", not why and knobs.text_of(edit) == text, (why, len(knobs.text_of(edit))))
finally:
    p.kill(); h.close()
print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
