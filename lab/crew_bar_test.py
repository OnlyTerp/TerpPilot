"""The crew at the bar and in the panel: the pages themselves in a browser without a window, and a program that only says what it is told.

    python lab/crew_bar_test.py [msedge] [folder for pictures]
"""
import sys
import tomllib
from pathlib import Path

from playwright.sync_api import sync_playwright

UI = Path(__file__).resolve().parents[1] / "src/ui"
bad, shots = 0, Path(sys.argv[2]) if len(sys.argv) > 2 else None


def ok(what, true, seen=""):
    global bad
    bad += not true
    print("ok   " if true else "WRONG", what, "" if true else seen)


FAKE = """window.sent_ = []; window.WebSocket = class { constructor() { window.sock_ = this; this.readyState = 1; setTimeout(() => this.onopen && this.onopen()) } send(t) { typeof t === 'string' && sent_.push(JSON.parse(t)) } close() {} };
navigator.mediaDevices && (navigator.mediaDevices.enumerateDevices = async () => [{ kind: 'audioinput', deviceId: 'default', label: 'x', groupId: '' }]);"""
TONE = dict(blue="#5c9dff", coral="#ff8370", green="#52c97a", violet="#b79bff", amber="#ffc247", teal="#2fb5bd")
ROWS = [("blue", "flights", "working", "cheapest first"), ("coral", "hotel", "working", "Casa do Rio"), ("green", "budget", "working", "hotel, price"), ("violet", "invite", "working", "the text")]


def rows(*states, since=0, thumb=None):
    return [dict(id=f"{n}-1", name=n.title(), tone=TONE[n], title=t, state=(states[i] if i < len(states) else s), says=says, n=2, of=6, steps=["Only direct flights", "Sorted by price"], since=since, took=0, **(dict(thumb=thumb) if thumb else {})) for i, (n, t, s, says) in enumerate(ROWS)]


with sync_playwright() as p:
    b = p.chromium.launch(channel=(sys.argv[1:] or ["chrome"])[0])

    def page(name, size=(760, 760), **more):
        g = b.new_context(viewport=dict(width=size[0], height=size[1]), **more).new_page()
        g.on("pageerror", lambda e: ok("no error on the page", False, str(e)))
        g.add_init_script(FAKE)
        g.goto((UI / name).as_uri() + "?k=x")
        g.wait_for_timeout(150)
        return g
    say = lambda g, **m: g.evaluate("m => sock_.onmessage({ data: JSON.stringify(m) })", m)
    text = lambda g, at: g.evaluate("a => document.querySelector(a).innerText.replace(/\\s+/g, ' ').trim()", at)
    shown = lambda g, at: g.evaluate("a => { const e = document.querySelector(a); return !!e && !!e.offsetParent }", at)
    sent = lambda g, t: g.evaluate("t => sent_.filter(m => m.t === t)", t)
    snap = lambda g, name: shots and g.screenshot(path=str(shots / f"{name}.png"))

    g = page("capsule.html")
    now = lambda: g.evaluate("Date.now()")
    say(g, t="ready", voice="local", learned=3)
    say(g, t="job", text="Plan the offsite in Lisbon")
    say(g, t="crew", rows=rows(since=now() - 5000), took=5000)
    g.wait_for_timeout(400)
    ok("the bar says how many, and has a line for each", text(g, "#line") == "4 at work" and g.evaluate("$('team').children.length") == 4, text(g, "#cap"))
    ok("a line: who, what, what now, how far, how long", text(g, "#team li") in ("Blue flights cheapest first 2 of 6 0:05", "Blue flights cheapest first 2 of 6 0:06"), text(g, "#team li"))
    ok("a screen reader hears it once, by name", "4 at work" in g.evaluate("$('aloud').textContent") and "Blue: flights" in g.evaluate("$('aloud').textContent"), g.evaluate("$('aloud').textContent"))
    snap(g, "bar-4")
    box = g.evaluate("JSON.stringify([...$('team').querySelectorAll('.halt')].map(e => e.getBoundingClientRect()).map(r => [r.width, r.height]))")
    ok("the stop of each can be hit", g.evaluate("[...$('team').querySelectorAll('.halt')].every(e => e.offsetWidth >= 24 && e.offsetHeight >= 24)"), box)
    g.evaluate("$('team').children[1].querySelector('.halt').click()")
    ok("it stops that one, and says so by its id", sent(g, "crew") == [dict(t="crew", do="stop", id="coral-1")] and not sent(g, "stop"), sent(g, "crew"))
    ok("its name is on the button for whoever does not see it", g.evaluate("$('team').children[1].querySelector('.halt').ariaLabel") == "Stop Coral")
    g.evaluate("$('team').children[0].querySelector('.hand').click()")
    ok("a click on a line asks to see that one", sent(g, "crew")[-1] == dict(t="crew", do="show", id="blue-1"))
    g.evaluate("window.first_ = $('team').children[2].querySelector('.halt')")
    say(g, t="crew", rows=rows("working", "stopped", "done", "checking", since=now() - 7000), took=7000)
    ok("what changed changes in its place: no button moves away under the mouse", g.evaluate("first_ === $('team').children[2].querySelector('.halt')"))
    ok("how each ended is a word", [text(g, f"#team li:nth-child({i}) .now") for i in (2, 3, 4)] == ["stopped", "done", "checks"])
    ok("and how many are left", text(g, "#line") == "2 at work" and text(g, "#sub") == "1 of 4 done", text(g, "#words"))
    ok("a sign and not only a colour", g.evaluate("new Set([...$('team').querySelectorAll('svg path')].map(e => e.getAttribute('d'))).size") == 4)
    g.wait_for_timeout(900)
    ok("somebody who is through is told to the reader", "Green: done" in g.evaluate("$('aloud').textContent"), g.evaluate("$('aloud').textContent"))
    say(g, t="crew", rows=rows(since=now()), took=9000, parts=dict(done=7, of=14))
    ok("more parts than lines: the count is of all of them", text(g, "#sub") == "7 of 14 done", text(g, "#sub"))

    say(g, t="crew", rows=rows("stopped", "stopped", "stopped", "stopped", since=now()), took=9000)
    ok("nobody left and no last word yet: it does not count to nothing", text(g, "#line") == "Stopping", text(g, "#line"))

    # the card
    say(g, t="crew", rows=rows("working", "asks", "asks", "asks", since=now()), took=9000)
    say(g, t="hold", who="Violet, invite", head="Send this email?", sub=["To 12 people", "Post"], body="Offsite in Lisbon", what="Send this email", yes="Send it", no="Don't send", of="aa", final=True)
    g.wait_for_timeout(400)
    ok("the card says who asks and what it works on, before the question", text(g, "#line").replace(" ", "") == "Violet,inviteSendthisemail?" and g.evaluate("getComputedStyle(document.querySelector('.who.mate')).backgroundColor") == "rgb(183, 155, 255)", text(g, "#line"))
    ok("the name can be read on its colour", g.evaluate("getComputedStyle(document.querySelector('.who.mate')).color") == "rgb(11, 12, 9)", g.evaluate("getComputedStyle(document.querySelector('.who.mate')).color"))
    ok("and how many questions wait behind it, from whom", text(g, "#queued") == "2 more questions wait: Coral, Green", text(g, "#queued"))
    ok("the lines make room for the question", not shown(g, "#team"))
    snap(g, "card-2-more")
    say(g, t="crew", rows=rows("working", "working", "working", "asks", since=now()), took=9000)
    ok("no other question: the others go on, and it says so", text(g, "#queued") == "The others go on", text(g, "#queued"))
    g.evaluate("$('yes').click()")
    ok("a yes in the first moment is none, as always", not sent(g, "answer"))
    g.wait_for_timeout(750)
    g.evaluate("$('yes').click()")
    ok("a yes is for this card", sent(g, "answer") == [dict(t="answer", yes=True, of="aa")], sent(g, "answer"))
    say(g, t="held", yes=True)
    g.wait_for_timeout(300)
    ok("then the lines are back", shown(g, "#team") and text(g, "#line") == "4 at work", text(g, "#line"))

    # the end
    for touched, want in ((0, "1:12 · Your mouse was yours"), (3, "1:12"), (None, "1:12")):
        say(g, t="crew", rows=rows(since=now()), took=60000)
        say(g, t="crew", rows=rows("done", "done", "done", "done", since=now()), took=72000, touched=touched, over=True, text="The offsite is planned.")
        say(g, t="result", status="done", text="The offsite is planned.", ms=72000)
        g.wait_for_timeout(350)
        ok(f"the end: what it did, how long, and the mouse only if it is true ({touched})", text(g, "#line") == "The offsite is planned." and text(g, "#sub") == want, text(g, "#words"))
    snap(g, "end")
    say(g, t="crew", rows=rows("done", "done", since=now()), took=72000, touched=0, over=True, text="The offsite is planned.", result=dict(title="T", columns=["A"], rows=[["1"]]))
    say(g, t="result", status="done", text="The offsite is planned.", ms=72000)
    ok("a table: one button for it", text(g, "#main") == "Show the table", text(g, "#main"))
    g.evaluate("$('main').click()")
    ok("which opens the page with it", sent(g, "panel")[-1:] == [dict(t="panel", page="crew")], sent(g, "panel"))

    # folded, full screen, one alone, narrow and big
    say(g, t="job", text="Plan it")
    say(g, t="crew", rows=rows(since=now()), took=0)
    g.evaluate("$('fold').click()")
    ok("folded it is one line, with the names", not shown(g, "#team") and text(g, "#line") == "4 at work" and text(g, "#sub") == "Blue, Coral, Green, Violet", text(g, "#words"))
    g.evaluate("$('fold').click()")
    ok("and open again", shown(g, "#team"))
    say(g, t="stopping")
    say(g, t="result", status="stopped", text="Stopped.", ms=900)
    g.wait_for_timeout(200)
    ok("stop: no line stays", not shown(g, "#team"), text(g, "#cap"))
    say(g, t="access", size=200, answer="usual", pace=2)
    say(g, t="job", text="Plan it")
    say(g, t="crew", rows=[dict(r, title="a very long name for a part", says="and very many words about what it does right now") for r in rows(since=now() - 4e6)], took=4e6)
    g.wait_for_timeout(400)
    ok("long words and an hour of work stay inside the bar", g.evaluate("[...$('team').querySelectorAll('em,.halt,.name')].every(e => { const r = e.getBoundingClientRect(), c = $('cap').getBoundingClientRect(); return r.left >= c.left && r.right <= c.right + .5 && e.scrollWidth <= e.clientWidth + 1 })"), text(g, "#team"))
    snap(g, "bar-long")

    # in his language
    de = tomllib.loads((UI.parent / "languages.toml").read_text("utf-8"))["de"]["bar"]
    say(g, t="tongue", lines=de)
    say(g, t="crew", rows=rows("asks", "working", "done", since=now()), took=2000)
    ok("in German", text(g, "#line") == "3 bei der Arbeit" and text(g, "#sub") == "1 von 4 fertig" and text(g, "#team li .now") == "fragt dich", text(g, "#cap"))

    # nobody asked for movement
    q = page("capsule.html", reduced_motion="reduce")
    say(q, t="ready", voice="none", learned=3)
    say(q, t="crew", rows=rows(since=now()), took=0)
    ok("less movement: nothing on the bar moves", q.evaluate("document.getAnimations().length") == 0)

    # the panel
    g = page("panel.html", (1040, 720))
    ok("without a crew there is no page for it in the list", not shown(g, "#to-crew"))
    g.evaluate("location.hash = 'crew'")
    g.wait_for_timeout(200)
    ok("and its page says how to get one", "Nobody is at work" in text(g, "#main") and "use six" in text(g, "#main"), text(g, "#main"))
    ok("only while it is open are pictures asked for", sent(g, "crew") == [dict(t="crew", do="look", on=True)], sent(g, "crew"))
    dot = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    say(g, t="crew", rows=rows("working", "asks", since=now() - 3000, thumb=dot), took=3000)
    g.wait_for_timeout(250)
    ok("a tile for each: picture, name, what, how far, the last steps", g.evaluate("document.querySelectorAll('.tile').length") == 4 and all(x in text(g, ".tile") for x in ("Blue flights", "cheapest first", "Step 2 of 6", "Only direct flights", "Sorted by price")) and g.evaluate("document.querySelectorAll('.tile img').length") == 4, text(g, ".tile"))
    ok("the list says that one needs him", text(g, "#n-crew") == "asks you", text(g, "#n-crew"))
    snap(g, "panel-4")
    g.evaluate("[...document.querySelectorAll('.tile')][2].querySelector('[aria-label=\"Stop: Green\"]').focus()")
    say(g, t="crew", rows=[dict(r, steps=[*r["steps"], "One more"]) for r in rows("working", "asks", since=now())], took=4000)
    g.wait_for_timeout(250)
    ok("a new step does not take the keyboard away, nor the picture", g.evaluate("document.activeElement.ariaLabel") == "Stop: Green" and g.evaluate("document.querySelectorAll('.tile img').length") == 4, g.evaluate("document.activeElement.outerHTML"))
    g.keyboard.press("Enter")
    ok("and it still stops the one it says", sent(g, "crew")[-1] == dict(t="crew", do="stop", id="green-1"), sent(g, "crew"))
    say(g, t="crew", rows=[dict(r, thumb="") for r in rows("working", "asks", since=now())], took=5000)
    g.wait_for_timeout(250)
    ok("a private window has no picture, and the old one is gone", g.evaluate("document.querySelectorAll('.tile img').length") == 0 and "No picture of this window" in text(g, ".tile"), text(g, ".tile"))
    say(g, t="crew", rows=rows("done", "done", "done", "failed", since=now()), took=72000, touched=0, over=True, text="Planned.", result=dict(title="Trip", columns=["Part", "Found"], rows=[["Hotel", "<img src=x onerror=alert(1)>"]]))
    g.wait_for_timeout(250)
    ok("the end: what came of it, as words and never as a page", "Your mouse was yours" in text(g, "#main") and "<img src=x" in text(g, ".found") and "Did not work" in text(g, "#main"), text(g, "#main"))
    say(g, t="veil", why="you are live")
    g.wait_for_timeout(200)
    ok("live, or with the screen shared: the page is hidden, and nobody takes a picture", "Hidden while you are live" in text(g, "#main") and "Trip" not in text(g, "#main") and sent(g, "crew")[-1] == dict(t="crew", do="look", on=False), text(g, "#main"))
    say(g, t="veil", why="")
    g.wait_for_timeout(200)
    ok("and comes back by itself", "Trip" in text(g, "#main") and sent(g, "crew")[-1]["on"] is True, text(g, "#main"))
    g.evaluate("location.hash = 'history'")
    g.wait_for_timeout(200)
    ok("he goes to another page: no more pictures", sent(g, "crew")[-1] == dict(t="crew", do="look", on=False), sent(g, "crew"))
    say(g, t="settings", crew="ask", keepfront=False)
    g.evaluate("location.hash = 'settings'")
    g.wait_for_timeout(300)
    pick = "document.querySelector('[aria-label=\"Split a big job\"]')"
    front = "document.querySelector('[data-k=\"sw Never take the front while I am here\"]')"
    ok("the settings: how a big job is split, as it is chosen now", g.evaluate(pick + ".value") == "ask" and g.evaluate(front + ".getAttribute('aria-checked')") == "false")
    g.evaluate(f"(e => {{ e.value = 'off'; e.onchange() }})({pick})")
    g.evaluate(front + ".click()")
    ok("and both are told to the program", sent(g, "set")[-2:] == [dict(t="set", crew="off"), dict(t="set", keepfront=True)], sent(g, "set"))
    g.set_viewport_size(dict(width=720, height=480))
    g.wait_for_timeout(200)
    ok("nothing sticks out in a small window", g.evaluate("$('main').scrollWidth <= $('main').clientWidth + 1"))
    g.evaluate(front + ".scrollIntoView({ block: 'center' })")
    snap(g, "settings")
    b.close()
print("crew at the bar: all good" if not bad else f"{bad} wrong")
sys.exit(bool(bad))
