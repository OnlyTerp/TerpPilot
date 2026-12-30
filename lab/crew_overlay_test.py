"""Several pointers at once in overlay.html, in a browser without a window: where each one is, what it says, and what is never shown.

    python lab/crew_overlay_test.py [msedge]
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = (Path(__file__).resolve().parents[1] / "src/ui/overlay.html").as_uri()
bad = 0


def ok(what, true, seen=""):
    global bad
    bad += not true
    print("ok   " if true else "WRONG", what, "" if true else seen)


ON = dict(t="draw", k="cursor", who="b", name="Blue", tone="#5c9dff", x=500, y=300, down=False, state="working", says="reads prices", away="", room=None)
WHERE = """id => { const m = mates.get(id); if (!m) return null; const t = m.tag.getBoundingClientRect(), a = m.arrow.getBoundingClientRect();
  return { tag: [t.x, t.y, t.right, t.bottom], tip: [a.x + 3, a.y + 3], arrow: getComputedStyle(m.arrow).display !== 'none', words: m.tag.innerText, brief: m.tag.classList.contains('brief'), sign: m.sign.getAttribute('class') !== 'none', moving: !!m.run } }"""

with sync_playwright() as p:
    b = p.chromium.launch(channel=(sys.argv[1:] or ["chrome"])[0])

    def fresh(scale=1, calm=False, screen=0):
        c = b.new_context(viewport=dict(width=1600, height=900), device_scale_factor=scale, reduced_motion="reduce" if calm else "no-preference")
        g = c.new_page()
        g.on("pageerror", lambda e: ok("no error on the page", False, str(e)))
        g.add_init_script("window.shellCalls = []; window.shell = { on: f => { window.fromShell = f }, show: () => shellCalls.push('show'), hide: () => shellCalls.push('hide'), room: on => shellCalls.push('room ' + on) }")
        g.goto(f"{PAGE}?screen={screen}&scale={scale}")
        g.evaluate("m => take(m)", dict(t="draw", op="here", at={"0": [0, 0, 1600 * scale, 900 * scale], "1": [1600 * scale, 0, 1600 * scale, 900 * scale]}))
        return g
    say = lambda g, **m: g.evaluate("m => take(m)", {**ON, **m})
    at = lambda g, id="b": g.evaluate(WHERE, id)
    near = lambda a, b, d=1.5: abs(a[0] - b[0]) <= d and abs(a[1] - b[1]) <= d

    g = fresh()
    say(g)
    g.wait_for_timeout(200)
    x = at(g)
    ok("a pointer comes where the work is, with its name and what it does", near(x["tip"], (500, 300)) and x["words"].split() == ["Blue", "reads", "prices"], x)
    say(g, x=900, y=500)
    g.wait_for_timeout(120)
    half = at(g)
    ok("it is on its way and not there at once", half["moving"] and 505 < half["tip"][0] < 895, half)
    say(g, x=300, y=400)
    now = at(g)
    ok("another goal turns it round where it is, it does not jump", abs(now["tip"][0] - half["tip"][0]) < 90, (half, now))
    g.wait_for_timeout(600)
    ok("and it arrives", near(at(g)["tip"], (300, 400)), at(g))
    say(g, x=1200, y=700)
    g.wait_for_timeout(30)
    say(g, x=1200, y=700, down=True)
    ok("the ring of a press is at the place itself at once, wherever the pointer is", g.evaluate("held.querySelectorAll('circle').length && held.querySelector('g[transform]').getAttribute('transform')") == "translate(1200 700)")
    g.wait_for_timeout(110)
    ok("and the pointer is there within a tenth of a second", near(at(g)["tip"], (1200, 700)), at(g))
    g.wait_for_timeout(400)
    ok("the ring is gone after a moment", g.evaluate("held.querySelectorAll('circle').length") == 0)
    for x_, y_ in ((1590, 890), (1595, 5), (3, 895), (2, 2)):
        say(g, x=x_, y=y_)
        g.wait_for_timeout(700)
        t = at(g)["tag"]
        ok(f"in the corner {x_}, {y_} the tag stays on the screen", t[0] >= 0 and t[1] >= 0 and t[2] <= 1600 and t[3] <= 900, t)

    # its window: the tag stays over it, and only the corners that can be seen are marked
    g.evaluate("m => take(m)", dict(t="draw", k="hold", who="b", tone="#5c9dff", rect=[200, 100, 700, 500], seen=[True, True, False, True]))
    say(g, x=880, y=580)
    g.wait_for_timeout(700)
    t = at(g)["tag"]
    ok("at the edge of its window the tag hangs inwards, not over the window beside it", t[2] <= 900 and t[3] <= 600, t)
    ok("a covered corner is not marked", g.evaluate("marks.get('b').lastChild.getAttribute('d').split('M').length - 1") == 3)
    say(g, x=600, y=300, room=[False, False, True, True])
    g.wait_for_timeout(700)
    ok("below it lies another window: the tag hangs above", at(g)["tag"][3] <= 300, at(g))

    # covered, or on no screen
    say(g, x=1100, y=400, away="covered")
    say(g, who="c", name="Coral", x=1200, y=405, away="covered", tone="#ff8370")
    g.wait_for_timeout(700)
    one, two = at(g), at(g, "c")
    ok("its window is covered: no pointer, and its tag waits at the nearer edge", not one["arrow"] and one["tag"][2] >= 1599 and one["tag"][0] > 1300 and abs(one["tag"][1] - 400) < 30, one)
    ok("two at one edge do not lie on each other", abs(one["tag"][1] - two["tag"][1]) >= 22, (one, two))
    ok("what is not seen is not pressed for show", g.evaluate("held.querySelectorAll('circle').length") == 0)
    seen = g.evaluate("(() => { const t = mates.get('b').tag.getBoundingClientRect(); return document.elementsFromPoint ? getComputedStyle(mates.get('b').el).visibility + getComputedStyle(mates.get('b').el).opacity : '' })()")
    ok("and it can be seen there", seen == "visible1", seen)
    say(g, x=700, y=400)
    g.wait_for_timeout(700)
    ok("the window is back: the pointer too", at(g)["arrow"] and near(at(g)["tip"], (700, 400)), at(g))
    say(g, x=-900, y=400, away="covered")
    g.wait_for_timeout(700)
    ok("its place is on no monitor at all: it waits on the nearest one", at(g)["tag"][0] == 0 and g.evaluate("getComputedStyle(mates.get('b').tag).visibility") == "visible", at(g))
    say(g, x=2500, y=400, away="covered")
    ok("covered on the other monitor: it waits there and not here", g.evaluate("getComputedStyle(mates.get('b').tag).visibility") == "hidden")
    say(g, x=700, y=400, away="film")
    ok("a film has the whole screen: nothing of it is over that", g.evaluate("getComputedStyle(mates.get('b').tag).visibility") == "hidden")
    say(g, x=700, y=400)
    g.evaluate("fromShell({ do: 'room', below: 40, bar: { x: 600, y: 700, w: 400, h: 150 } })")
    say(g, x=800, y=780)
    g.wait_for_timeout(700)
    x = at(g)
    ok("the place lies under the bar: the tag stands on it, and no pointer over the bar", not x["arrow"] and x["tag"][3] <= 700 and x["tag"][3] > 660, x)

    # states are words and signs, not colours
    for state, sign in dict(asks=True, waiting=True, blocked=True, checking=True, working=False, failed=True).items():
        say(g, x=700, y=300, state=state, says=state)
        ok(f"{state}: {'a sign' if sign else 'no sign'} beside the words", at(g)["sign"] == sign)
    say(g, x=700, y=300, state="done", says="done")
    ok("done stays for a moment", at(g) is not None)
    g.wait_for_timeout(3000)
    ok("and goes by itself", at(g) is None and g.evaluate("!marks.has('b')"))

    # stop
    # The window can be held before the first point inside it.
    early = dict(t="draw", k="hold", who="early", tone="#2fb5bd", rect=[50, 100, 300, 200], seen=[True] * 4)
    g.evaluate("m => take(m)", early)
    g.evaluate("m => take(m)", dict(t="draw", k="cursor", who="early", gone=True))
    ok("stopping before the first point removes the window corners", g.evaluate("!held.childElementCount"))
    g.evaluate("m => take(m)", early)
    for n in range(6):
        say(g, who=f"m{n}", name="Teal", x=200 + 200 * n, y=600)
        g.evaluate("m => take(m)", dict(t="draw", k="hold", who=f"m{n}", tone="#2fb5bd", rect=[200 * n, 500, 190, 200], seen=[True] * 4))
    g.evaluate("m => take(m)", dict(t="draw", k="cursor", who="m3", gone=True))
    ok("one is stopped: it is gone in the same moment, the others are not", at(g, "m3") is None and at(g, "m2") is not None and g.evaluate("!marks.has('m3') && marks.has('m2')"))
    g.evaluate("m => take(m)", dict(t="draw", k="cursor", who="*", gone=True))
    ok("stop: nothing is left, at once", g.evaluate("[mates.size, marks.size, stand_in.childElementCount, held.childElementCount].join()") == "0,0,0,0")
    g.wait_for_timeout(2800)
    ok("and then the window goes too", g.evaluate("shellCalls.at(-1)") == "hide", g.evaluate("shellCalls.slice(-3)"))

    # a window that was only read: the pointer leaves gently, and leaves nothing
    say(g, who="read-1-2", says="Reading")
    g.wait_for_timeout(200)
    g.evaluate("m => take(m)", dict(t="draw", k="cursor", who="read-1-2", gone=True, slowly=True))
    g.wait_for_timeout(150)
    pale = g.evaluate("stand_in.firstChild ? +getComputedStyle(stand_in.firstChild).opacity : 0")
    ok("read: it fades and does not vanish", 0 < pale < 1, pale)
    g.wait_for_timeout(300)
    ok("and then nothing of it is left", g.evaluate("[mates.size, stand_in.childElementCount, held.childElementCount].join()") == "0,0,0")
    # it rests: only its name stays
    g.set_default_timeout(9000)
    say(g)
    g.wait_for_timeout(4300)
    ok("at rest only its name stays on the screen", at(g)["brief"] and at(g)["words"].strip() == "Blue", at(g))
    say(g, x=520)
    ok("and what it does is back with the next step", not at(g)["brief"])

    # 200 percent, a second monitor, less movement
    g = fresh(2)
    say(g, x=1000, y=600)
    g.wait_for_timeout(200)
    ok("at 200 percent the place is the same", near(at(g)["tip"], (500, 300)), at(g))
    say(g, x=3300, y=600)
    g.wait_for_timeout(700)
    ok("on the other monitor nothing of it is shown here", at(g)["tip"][0] >= 1600, at(g))
    other = fresh(2, screen=1)
    say(other, x=3300, y=600)
    other.wait_for_timeout(200)
    ok("but there", near(at(other)["tip"], (50, 300)), at(other))
    g = fresh(calm=True)
    say(g)
    say(g, x=900, y=500)
    ok("less movement: it is there at once and does not glide", near(at(g)["tip"], (900, 500)) and not at(g)["moving"], at(g))
    say(g, x=900, y=500, down=True)
    ok("and the ring stands still", g.evaluate("document.getAnimations().length") == 0, g.evaluate("document.getAnimations().length"))
    g.evaluate("m => take(m)", dict(t="draw", k="cursor", who="b", gone=True, slowly=True))
    ok("and it goes without fading", g.evaluate("stand_in.childElementCount") == 0)
    b.close()
print("crew overlay: all good" if not bad else f"{bad} wrong")
sys.exit(bool(bad))
