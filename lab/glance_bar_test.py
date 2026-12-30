"""The bar while several windows are read at once: one quiet line under his words, and nothing moves. The page itself, in a browser without a window.

    python lab/glance_bar_test.py [msedge]
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = (Path(__file__).resolve().parents[1] / "src/ui/capsule.html").as_uri()
FAKE = """window.WebSocket = class { constructor() { window.sock_ = this; this.readyState = 1; setTimeout(() => this.onopen && this.onopen()) } send() {} close() {} };
navigator.mediaDevices && (navigator.mediaDevices.enumerateDevices = async () => [{ kind: 'audioinput', deviceId: 'default', label: 'x', groupId: '' }]);"""
GOAL = "Compare Skylane and Roomly with Offsite budget: what do two people pay for one flight and one night?"
bad = 0


def ok(what, true, seen=""):
    global bad
    bad += not true
    print("ok   " if true else "WRONG", what, "" if true else seen)


with sync_playwright() as p:
    b = p.chromium.launch(channel=(sys.argv[1:] or ["chrome"])[0])
    g = b.new_page(viewport=dict(width=760, height=760))
    g.on("pageerror", lambda e: ok("no error on the page", False, str(e)))
    g.add_init_script(FAKE)
    g.goto(PAGE + "?k=x")
    g.wait_for_timeout(150)
    say = lambda **m: g.evaluate("m => sock_.onmessage({ data: JSON.stringify(m) })", m)
    box = lambda: g.evaluate("(() => { const r = $('cap').getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round) })()")
    words = lambda: g.evaluate("[$('line').innerText, $('sub').innerText]")
    say(t="ready", voice="local", learned=3)
    say(t="job", text=GOAL)
    g.wait_for_timeout(400)
    before = box()
    say(t="reads", text="Reading: Skylane, Roomly, Offsite budget")
    boxes = []
    for _ in range(12):
        boxes.append(box())
        g.wait_for_timeout(30)
    ok("the bar does not change its size or place", all(x == before for x in boxes), (before, boxes))
    ok("his words stay, and what is read stands under them", words()[0].startswith("Compare Skylane") and words()[1] == "Reading: Skylane, Roomly, Offsite budget", words())
    ok("no line for each window", not g.evaluate("$('team').offsetParent"))
    g.wait_for_timeout(700)
    ok("and it stays until something else is known", words()[1].startswith("Reading") and box() == before, words())
    say(t="step", text="Opened the table", ok=True, do="click")
    ok("the next step takes its place", words() == ["Opened the table", ""], words())
    say(t="stopping")
    say(t="reads", text="Reading: Skylane, Roomly")
    ok("after Stop it says nothing of it any more", words()[0] == "Stopping", words())
    say(t="result", status="stopped", text="Stopped.", ms=900)
    say(t="reads", text="Reading: Skylane, Roomly")
    ok("nor when the request is over", "Reading" not in words()[1], words())
    b.close()
print("the bar at a look: all good" if not bad else f"{bad} wrong")
sys.exit(bool(bad))
