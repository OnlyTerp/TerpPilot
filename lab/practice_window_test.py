"""Scripted keyboard user on a disposable Linux/Xvfb guest, never the user's PC.

python lab/practice_window_test.py /tmp/practice-shots
Requires Tk, xdotool and Pillow. Reads only visible lesson examples, not docs.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tkinter as tk

from PIL import ImageGrab

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from practice import Practice, Window

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
scratch = tempfile.TemporaryDirectory(prefix="practice-user-")
results = []


def command(*args):
    subprocess.run(list(args), cwd=scratch.name, shell=False, check=True, timeout=10,
                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


for scale in (1, 1.5):
    root = tk.Tk()
    window = Window(root, scale)
    root.update()
    root.focus_force()
    root.update()
    started = time.monotonic()
    snaps = []

    def pump():
        root.update()

    def key(name):
        command("xdotool", "key", "--clearmodifiers", name)
        pump()

    def focus(widget):
        for _ in range(24):
            if root.focus_get() == widget:
                return
            key("Tab")
        raise AssertionError("Keyboard cannot reach " + str(widget))

    def type_order(text):
        focus(window.entry)
        command("xdotool", "type", "--clearmodifiers", "--delay", "15", text)
        pump()
        key("Return")

    def example():
        text = window.example.cget("text").split(" (")[0]
        assert text
        type_order(text)

    def shot(name):
        pump()
        path = out / f"{int(scale * 100)}-{name}.png"
        x, y = root.winfo_rootx(), root.winfo_rooty()
        ImageGrab.grab().crop((x, y, x + root.winfo_width(), y + root.winfo_height())).save(path)
        snaps.append(str(path))

    shot("start")
    type_order("not an example")
    assert window.lesson.stage == 0 and "did nothing" in window.status.cget("text")
    example()
    assert window.form.get() == "Hello"
    shot("correct")
    example()
    assert window.form.get() == "Hello there"
    # The visible button is reachable by Tab and activated by Enter.
    focus(window.send)
    key("Return")
    assert window.lesson.pending and window.items.size() == 0
    shot("approve")
    root.after(1200, root.quit)
    root.mainloop()
    assert window.lesson.pending and window.items.size() == 0, "Silence approved a note"
    type_order("no")
    assert not window.lesson.pending and window.items.size() == 0
    example()
    example()
    assert window.items.get(0) == "Hello there" and window.lesson.stage == 3
    shot("stop-lesson")
    example()
    assert window.lesson.running
    root.after(1100, root.quit)
    root.mainloop()
    assert window.lesson.count > 0
    key("Escape")
    assert not window.lesson.running and window.lesson.stage == 4
    shot("done")
    elapsed = time.monotonic() - started
    assert elapsed < 180, elapsed
    # Exit and restart are reachable without a mouse, including in a short window.
    restart = next(w for w in root.winfo_children()[0].winfo_children() if w.cget("text") == "Restart")
    focus(restart)
    key("Return")
    assert window.lesson.stage == 0 and window.items.size() == 0
    root.geometry(f"{int(420 * scale)}x{int(420 * scale)}")
    pump()
    focus(window.entry)
    example()
    focus(window.stop_button)
    key("Return")
    assert not window.lesson.pending
    shot("small-recovery")
    skip = next(w for w in root.winfo_children()[0].winfo_children() if w.cget("text") == "Skip practice")
    focus(skip)
    command("xdotool", "key", "Return")
    pump()
    results.append(dict(scale=scale, seconds=round(elapsed, 2), keyboard_only=True,
                        silence_did_not_approve=True, cancel_retry=True, screenshots=snaps))

# Exercise the actual isolated child launcher with no model or app context.
child = Practice()
try:
    assert child.order("open").startswith("Practice is open")
    pid = child.proc.pid
    assert child.order("open").startswith("Practice is open") and child.proc.pid == pid
    for text in ("write hello", "change it to hello there", "send practice note"):
        assert "received" in child.order(text)
    child.stop()
    assert "received" in child.order("skip")
    child.proc.wait(timeout=5)
    assert child.order("open").startswith("Practice is open") and child.proc.pid != pid
finally:
    child.close()
assert child.proc is None
(out / "result.json").write_text(json.dumps(results, indent=2))
print(json.dumps(results, indent=2))
print("PASS keyboard journeys at 100% and 150%; child opens, reuses, stops and closes")
scratch.cleanup()
