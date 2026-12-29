"""Several lines typed into an editor need no yes. In every other box a new line can send them. Real windows of Windows' own fields.

    python lab/aside.py lab/paper_test.py
"""
from here import LAB, ROOT
import ctypes as c, os, subprocess, sys, tempfile, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, system
from hands import Hands
u = c.windll.user32; good = bad = 0
FORM = r"""Add-Type -A System.Windows.Forms; $f=New-Object Windows.Forms.Form; $f.Text='Paper practice'; $f.ClientSize='600,400'
$t=New-Object Windows.Forms.TextBox; $t.Multiline=$true; $t.AcceptsReturn=$true; $t.SetBounds(0,{top},600,{high}); $f.Controls.Add($t); {more}
$f.Add_Shown({{ $f.Activate(); $t.Focus() }}); [void]$f.ShowDialog()"""
BUTTON = "$b=New-Object Windows.Forms.Button; $b.Text='Send'; $b.SetBounds(500,370,90,28); $f.Controls.Add($b); "


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:400]}", flush=True)


h, letter = Hands("paper"), os.path.join(tempfile.mkdtemp(), "Paper practice.txt"); open(letter, "w").close()
for name, command, free in (("Notepad", ["notepad.exe", letter], True), ("a chat: a small box at the bottom", FORM.format(top=330, high=70, more=""), False),
                            ("a large box with a button that sends", FORM.format(top=0, high=365, more=BUTTON), False), ("a large box that is not one of Windows' own", FORM.format(top=0, high=400, more=""), False)):
    pid = c.c_ulong(); p = subprocess.Popen(command if isinstance(command, list) else ["powershell", "-NoProfile", "-STA", "-Command", command], creationflags=0x08000000 if isinstance(command, str) else 0)
    try:
        found = lambda: next(filter(None, (u.FindWindowW(None, x) for x in ("Paper practice", "Paper practice.txt - Notepad", "Paper practice - Notepad"))), None)
        system.until(found, 20, .2); x = found(); time.sleep(1.5)
        if not x: check(name, False, "no window"); continue
        u.GetWindowThreadProcessId(x, c.byref(pid)); g = pilot.Window(h, pid.value, x).read(); agent = pilot.TerpPilot(h, None, lambda *a, **k: False); agent.spoken = agent.order = "Type tea and milk"
        asks = agent.risk(dict(do="type", text="tea\nmilk"), g); check(f"{name}: {'no question' if free else 'it asks'}", bool(asks) != free, (asks, [(r["role"], r["label"]) for r in g.rows.values()][:14]))
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid.value or p.pid)], capture_output=True); p.kill(); time.sleep(.5)
h.close(); print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
