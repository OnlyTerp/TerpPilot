import sys, os, subprocess, tempfile, time
sys.path.insert(0, os.getcwd())
from terp import layer, desk
print("why", repr(layer.why_not()), layer._by_bwrap)
h = layer.home()
for name, cmd in (("chrome", "google-chrome --headless=new --user-data-dir=/tmp/c --dump-dom data:text/html,hello"), ("firefox", "firefox --version"), ("userns", "unshare -Ur id -u"), ("bwrap", "bwrap --ro-bind / / true"),
                  ("eog", "python3 -c \"import gi; gi.require_version('GdkPixbuf','2.0'); from gi.repository import GdkPixbuf as G; print(G.Pixbuf.new_from_file('/usr/share/pixmaps/debian-logo.png').get_width())\"")):
    lay = layer.Layer()
    out = h + "/probe-out"
    p = lay.open(["/bin/sh", "-c", f"timeout 25 {cmd} > {out} 2>&1; echo ends $? >> {out}"], hide=desk.hidden())
    p.wait(40)
    at = lay.layers[0][0] + "/probe-out"
    print("==", name, open(at).read()[-900:] if os.path.exists(at) else "nothing")
    lay.drop()
