"""The page of the board, ui/board.html, in a browser without a window: what is in front, what a click sends, what the keyboard and a screen reader get, how it moves and what it costs. No agents, no program behind it.

    python lab/board_page_test.py [chrome | msedge | a path to a browser]
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = (Path(__file__).resolve().parents[1] / "src/ui/board.html").as_uri() + "?preview=1"
FAKE = """window.sizes = []; window.typed = []; window.shell = { size: (w, h) => sizes.push([w, h]), typing: on => { typed.push(on); return Promise.resolve(on) }, on() {} };
Object.defineProperty(screen, 'availHeight', { value: 1040 }); Object.defineProperty(screen, 'availWidth', { value: 1920 });"""
bad = 0


def ok(what, true, seen=""):
    global bad
    bad += not true
    print("ok   " if true else "WRONG", what, "" if true else seen, flush=True)


def row(n, state, **more):
    now = time.time()
    return dict(dict(key=f"k{n}", n=n, name=f"Job {n}", app="Codex", place="shop", state=state, ask="", note="", began=now - 1200, since=now - 300, sign=now - 20, files=None, shared=False, tests=None,
                     can=["look", "open"]), **more)


ASK = [row(1, "working"), row(2, "done"), row(3, "waits", ask="14 days or 30?", can=["answer", "look", "open"]), row(4, "waits", ask="Keep it?", since=time.time() - 60, can=["answer", "open"]), row(5, "failed")]
MANY = [*ASK, *(row(n, "working") for n in range(6, 18)), *(row(n, "done") for n in range(18, 21))]

with sync_playwright() as p:
    which = (sys.argv[1:] or ["chrome"])[0]
    b = p.chromium.launch(**({"executable_path": which} if "/" in which else {"channel": which}))

    def fresh(rows=ASK, **context):
        g = b.new_context(viewport=dict(width=416, height=1040), **context).new_page()
        g.on("pageerror", lambda e: ok("no error on the page", False, str(e)))
        g.add_init_script(FAKE)
        g.goto(PAGE)
        tell(g, do="rows", rows=rows, now=time.time())
        g.mouse.move(410, 1030)
        g.wait_for_timeout(350)
        return g

    tell = lambda g, **m: g.evaluate("m => on(m)", dict(m, t="board"))
    names = lambda g: g.evaluate("[...document.querySelectorAll('#list>li .name')].map(e => e.textContent)")
    front = lambda g: g.evaluate("document.querySelector('li.open .name')?.textContent || ''")
    sent = lambda g: g.evaluate("sent.splice(0)")

    g = fresh()
    ok("whoever waits longest is in front and open, then the others that wait, what failed, who works, who is done", (names(g), front(g)) == (["Job 3", "Job 4", "Job 5", "Job 1", "Job 2"], "Job 3"), (names(g), front(g)))
    ok("the first words are how many wait", g.inner_text("h1") == "2 wait for you", g.inner_text("h1"))
    ok("the keyboard is not asked for", g.evaluate("[typed.length, document.activeElement === document.body]") == [0, True])

    # who counted
    tell(g, do="rows", now=time.time(), rows=[row(1, "working", files=9, tests=dict(by="agent", ran=41, failed=0, old=False)), row(2, "done", files=1, tests=dict(by="seen", ran=27, failed=2, old=False)), row(6, "done"), row(7, "done", tests=dict(by="seen", ran=None, failed=0, old=False))])
    lines = g.evaluate("[...document.querySelectorAll('.more')].map(e => e.textContent)")
    ok("a number says who counted it", "41 tests passed, says the agent" in lines[0] and "2 of 27 tests failed, seen by TerpPilot" in " ".join(lines) and "The tests passed, seen by TerpPilot" in " ".join(lines), lines)
    ok("and where nobody counted, no number stands", "Codex" in lines and not g.evaluate("/%/.test(document.body.innerText)"), lines)
    ok("those words are not cut off", g.evaluate("[...document.querySelectorAll('.more')].every(e => e.scrollHeight <= e.clientHeight + 1)"))

    # an answer
    g = fresh()
    g.fill("form input", "30 days")
    took = g.evaluate("""async () => { const t = performance.now(); document.querySelector('.go').click(); const at = performance.now() - t;
        await new Promise(r => requestAnimationFrame(() => setTimeout(r))); return [at, performance.now() - t, document.querySelector('li.open .name').textContent] }""")
    ok("an answer is off the front at once, and the next question stands there", took[2] == "Job 4" and took[1] < 100, took)
    ok("it went once, with the question he saw", [m for m in sent(g) if m["do"] == "board answer"] == [dict(t="agent", do="board answer", key="k3", ask="14 days or 30?", text="30 days")])
    tell(g, do="rows", rows=ASK, now=time.time())
    ok("an older list does not bring the question back", front(g) == "Job 4", front(g))
    tell(g, do="told", act="answer", key="k3", ok=False, text="It asks something else by now. Nothing was sent.")
    ok("it did not go: the question is back with his words and why", front(g) == "Job 3" and g.input_value("li.open form input") == "30 days" and names(g)[0] == "Job 3" and "Nothing was sent" in g.inner_text("li.open"), g.inner_text("li.open"))

    g = fresh([row(1, "working"), row(3, "waits", ask="14 days or 30?", can=["answer"])])
    tell(g, do="keyboard")
    g.keyboard.type("30")
    g.keyboard.press("Enter")
    ok("the last question is answered: the keyboard goes back by itself", g.evaluate("typed") == [True, False], g.evaluate("typed"))

    # nothing is pulled away from him
    g = fresh()
    g.fill("form input", "half a sen")
    tell(g, do="rows", now=time.time(), rows=[row(9, "waits", ask="New one?", since=time.time() - 9000, can=["answer"]), *[dict(r, sign=time.time()) for r in ASK]])
    ok("somebody else begins to wait while he types: his words and his place stay", g.input_value("li.open form input") == "half a sen" and front(g) == "Job 3" and g.evaluate("document.activeElement.value") == "half a sen", (front(g), names(g)))
    ok("but the count is right at once", g.inner_text("h1") == "3 wait for you", g.inner_text("h1"))

    # the mouse on it
    g = fresh(MANY)
    before = names(g)
    g.hover("li.failed .row")
    tell(g, do="rows", now=time.time(), rows=[dict(r, state="failed", note="It ended with an error") if r["key"] == "k9" else r for r in MANY])
    ok("under the mouse no line slips away", names(g) == before, names(g))
    g.mouse.move(410, 1030)
    g.wait_for_timeout(50)
    ok("once it leaves, what failed goes up", names(g).index("Job 9") < 4, names(g))

    # moving, and turning round half way
    g = fresh()
    g.evaluate("choose('k1')")
    g.wait_for_timeout(60)
    half, turned = g.evaluate("""async () => { const h = () => items.get('k1').fold.getBoundingClientRect().height, a = h(); choose('');
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); return [a, h()] }""")
    ok("a line that opens can be closed half way, from where it is", 0 < half and turned <= half + 1, (half, turned))
    ok("it stays closed, and nothing else is pushed in front", (g.wait_for_timeout(300), front(g))[1] in ("", "Job 3"), front(g))
    calm = fresh(reduced_motion="reduce")
    calm.evaluate("choose('k1')")
    ok("with less movement nothing moves", calm.evaluate("document.getAnimations().length") == 0 and calm.evaluate("items.get('k1').fold.getBoundingClientRect().height") > 60)

    # keyboard and reader
    g = fresh()
    tell(g, do="keyboard")
    g.wait_for_timeout(50)
    ok("asked for with its key, the keyboard goes to the line for the answer", g.evaluate("[typed.at(-1), document.activeElement.tagName]") == [True, "INPUT"])
    g.keyboard.press("ArrowDown")
    ok("down goes to the next one", g.evaluate("document.activeElement.querySelector('.name').textContent") == "Job 4")
    g.keyboard.press("Enter")
    ok("Enter opens it", front(g) == "Job 4")
    g.keyboard.press("Escape")
    ok("Escape gives the keyboard back", g.evaluate("[typed.at(-1), document.activeElement === document.body]") == [False, True])
    g.wait_for_timeout(300)
    heard = g.locator("#list").aria_snapshot()
    ok("a reader hears name, state and time of each", all(x in heard for x in ("Job 5 failed, 5 min", "Job 1 at work, 20 min", "Job 2 done, 5 min", "Job 3 waits for you, 5 min")), heard)
    ok("and every button says whom it is for", g.evaluate("[...document.querySelectorAll('li.open .b')].every(b => b.getAttribute('aria-label').endsWith(': Job 4'))"))
    tell(g, do="rows", now=time.time(), rows=[*ASK, row(12, "waits", ask="Blue or green?", can=["answer"])])
    ok("a new question is told to a reader once", "Job 12 waits for you: Blue or green?" == g.text_content("#told"), g.text_content("#told"))

    # it fits, at every size
    for size in (100, 200):
        for rows in (ASK, MANY):
            g = fresh(rows)
            tell(g, do="rows", rows=rows, now=time.time(), size=size, contrast="usual")
            g.set_viewport_size(dict(width=4 * size, height=1040))
            g.wait_for_timeout(350)
            w, h = g.evaluate("sizes.at(-1)")
            box = g.evaluate("(() => { const r = $('board').getBoundingClientRect(); return [r.width, r.height] })()")
            z = 1 if box[0] > 4 * size - 2 else size / 100
            ok(f"{len(rows)} agents at {size} percent: the window is as high as what is in it, and on the screen", w == 4 * size and abs(box[1] * z - h) < 3 and h <= 1008, ([w, h], box))
            small = g.evaluate("[...document.querySelectorAll('button')].filter(e => e.offsetParent).map(e => [e.offsetWidth, e.offsetHeight]).filter(([w, h]) => w < 24 || h < 24)")
            ok("every button can be hit", not small, small)

    # contrast, light and dark, of every word that shows
    CONTRAST = """() => { const c = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), rgb = s => { c.clearRect(0, 0, 1, 1); c.fillStyle = s; c.fillRect(0, 0, 1, 1); const d = c.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255] };
      const over = (a, b) => a.slice(0, 3).map((v, i) => v * a[3] + b[i] * (1 - a[3])), lum = a => { const [r, g, b] = a.map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b }, low = [];
      for (const e of document.querySelectorAll('#board *')) { if (![...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()) || !e.checkVisibility({ visibilityProperty: true }) || e.closest('.unseen')) continue;
        let back = [0, 0, 0]; const up = []; for (let x = e; x; x = x.parentElement) up.unshift(rgb(getComputedStyle(x).backgroundColor)); for (const u of up) back = over([...u.slice(0, 3), u[3]], back);
        const ink = over(rgb(getComputedStyle(e).color), back), [a, b] = [lum(ink), lum(back)].sort((x, y) => y - x), k = (a + .05) / (b + .05); if (k < 4.5) low.push([e.textContent.slice(0, 30), +k.toFixed(2)]) } return low }"""
    for light in (False, True):
        g = fresh(MANY)
        tell(g, do="rows", rows=MANY, now=time.time(), light=light)
        low = g.evaluate(CONTRAST)
        g.evaluate("choose('k5')")
        g.wait_for_timeout(300)
        low += g.evaluate(CONTRAST)
        ok(f"{'light' if light else 'dark'}: every word has a contrast of at least 4.5 to 1", not low, low)

    # what it costs, open with twenty
    g = fresh(MANY)
    cdp = g.context.new_cdp_session(g)
    cdp.send("Performance.enable")
    spent = lambda: next(m["value"] for m in cdp.send("Performance.getMetrics")["metrics"] if m["name"] == "ProcessTime")
    start, cpu = time.time(), spent()
    for n in range(4):                      # as the program does it: every five seconds a list, in which some went on
        g.wait_for_timeout(5000)
        tell(g, do="rows", now=time.time(), rows=[dict(r, sign=time.time() if (i + n) % 3 else r["sign"]) for i, r in enumerate(MANY)])
    share = 100 * (spent() - cpu) / (time.time() - start)
    print(f"      the page with 20 agents takes {share:.2f} percent of one core over {time.time() - start:.0f} s")
    ok("under half a percent of one core", share < .5, share)
    b.close()
print("board page:", "all good" if not bad else f"{bad} wrong")
sys.exit(bool(bad))
