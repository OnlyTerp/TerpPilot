"""What accessibility says on the second desk."""
import os, sys, subprocess, time, shutil
from pathlib import Path
sys.path.insert(0, os.getcwd())
from terp import layer, desk
IN = r'''
import sys, os, subprocess, time
sys.path.insert(0, sys.argv[1])
os.makedirs("/tmp/desk/own", exist_ok=True)
from terp import desk_inside as D
def run(*a, t=8):
    try:
        r = subprocess.run(a, capture_output=True, text=True, timeout=t); print("$", " ".join(a)[:110], "->", r.returncode, (r.stdout + r.stderr).strip()[-900:], flush=True)
    except Exception as e: print("$", a, e, flush=True)
print("fence", D.fence(), flush=True)
D.screen()
run("cat", "/proc/self/attr/current")
run("gdbus", "call", "--session", "-d", "org.a11y.Bus", "-o", "/org/a11y/bus", "-m", "org.a11y.Bus.GetAddress")
run("gdbus", "call", "--session", "-d", "org.a11y.Bus", "-o", "/org/a11y/bus", "-m", "org.freedesktop.DBus.Properties.GetAll", "org.a11y.Status")
run("sh", "-c", "ps -eo pid,ppid,args | grep -i 'spi\\|dbus' | grep -v grep")
m = subprocess.Popen(["mousepad"], stderr=open("/tmp/mp", "w"))
time.sleep(4)
run("cat", "/tmp/mp")
from terp import atspi
try: print("windows", [(w[2], w[3]) for w in atspi.windows()], flush=True)
except Exception as e: print("windows", type(e), e, flush=True)
run("sh", "-c", "A=$(gdbus call --session -d org.a11y.Bus -o /org/a11y/bus -m org.a11y.Bus.GetAddress | cut -d\\' -f2); echo $A; gdbus call --address \"$A\" -d org.a11y.atspi.Registry -o /org/a11y/atspi/accessible/root -m org.freedesktop.DBus.Properties.Get org.a11y.atspi.Accessible ChildCount")
run("sh", "-c", "ls -la /tmp/desk-run /tmp/desk-run/at-spi; ls /usr/share/dbus-1/services | grep -i a11y; ls /usr/libexec/at-spi* /usr/share/defaults/at-spi2")
'''
print("why", repr(layer.why_not()), "bubblewrap", layer._by_bwrap)
lay = layer.Layer()
at = lay.at / "desk"; at.mkdir(0o700); (at / "in.py").write_text(IN)
env = desk.environment()
p = lay.open(["/bin/sh", "-c", f"{sys.executable} -I /tmp/desk/in.py {os.getcwd()} > /tmp/desk/out 2>&1"], env=env, share=[(str(at), "/tmp/desk")], hide=desk.hidden())
p.wait(60)
print((at / "out").read_text())
lay.drop()
