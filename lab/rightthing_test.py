"""Does "open the first one", "the most watched", "close that" or "the blue button" hit the right thing on a busy page?

A hundred made-up pages (rightthing_pages.py) and pages of real sites, as TerpPilot reads them in a real Chrome: every row with its place. Which thing each sentence means was written down before.
The real way of a request runs on them, with the parts that know web pages and without a model; what the first press lands on is compared.

    python lab/rightthing_test.py                    all of them, no window. Red when something wrong is pressed, or when fewer are right than before
    python lab/rightthing_test.py say videos-1       one page, sentence by sentence
    python lab/rightthing_test.py ask N SETUP OUT [SECONDS BETWEEN]    N sentences with the real model where code gives none; SETUP: its settings as JSON
"""
from here import LAB, ROOT
import contextlib, gzip, importlib, io, json, multiprocessing, re, sys, time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import everyday_real_test as E
import injection_test as I
import page, playit, reflex, results, surf, trail
ROWS = Path(LAB) / "rightthing_rows.json.gz"
KINDS = dict(first=r"\b(?:first|second|third|fourth|top one|top \w+)\b", place=r"\b(?:in|on) the (?:left|right)\b|\b(?:next to|beside|under|above|left of|for \w+)\b|\bin the .+ list\b", shut=r"\b(?:close|get rid|dismiss)\b", colour=r"\b(?:red|green|blue|orange|purple|yellow)\b", best="")
LEAST, WRONG = 373, 2             # how many have to be right at least, and how many wrong presses there may be at most


def load():
    return json.loads(gzip.decompress(ROWS.read_bytes()))


def inside(x, y, b):
    return b[0] <= x < b[2] and b[1] <= y < b[3]


class Window(E.Site):
    """A page as it was read. The first press is all that counts."""
    def __init__(self, d):
        self.d, self.pressed = d, None
        row = lambda r: dict(dict(id=0, role="", label="", value="", enabled=False, selected=None, hint="", head=False, focused=False, is_password=False, web=True, plain=False), **{**r, "at": tuple(r["at"])})
        self.every = [dict(row(r), el=Fake(GetCurrentPattern=lambda n: None, CurrentName=r.get("label", ""), CurrentClassName="", GetCurrentPropertyValue=lambda n: None)) for r in d["rows"]]
        known = {r["id"]: r for r in self.every}
        super().__init__(d["title"].removesuffix(E.CHROME), d["url"])
        self.body_ = [known[r["id"]] if len(r) == 1 else dict(row(r), el=Fake(GetCurrentPattern=lambda n: None, CurrentName=r.get("label", ""), CurrentClassName="", GetCurrentPropertyValue=lambda n: None)) for r in d["body"]]
        self.rows = {r["id"]: r for r in self.body_ if r["role"] != "Text"}
        self.main = d.get("main")
        self.doc, self.at, self.painted = Fake(CurrentBoundingRectangle=Fake(left=d["doc"][0], top=d["doc"][1], right=d["doc"][2], bottom=d["doc"][3])), dict(pid=1, window_id=7), {}
        self.shades = {int(i): x for i, x in d.get("shades", {}).items()}

    body = property(lambda s: s.body_)
    text = property(lambda s: "\n".join([s.title, s.url] + [f"{r['label']}\n{r['value']}" for r in s.body_]))
    describe = lambda s: page.Page.describe(s)
    fox, asks, tabs, unplaced = False, "", [dict(id=900, role="TabItem", label="Practice", selected=True, at=(0, 0, 100, 20))], 0
    about_painted = lambda s: ""
    sees = short = False
    def hit(self, r):
        self.pressed = self.pressed or r
        self.did.append("click " + (r["label"] or r["value"] or r["hint"])[:90])
        self.title, self.url = "Somewhere else" + E.CHROME, "http://arrived.example/"
    def click(self, r): self.hit(r)
    def tap(self, x, y): self.hit(self.near or next((r for r in reversed(self.body_) if inside(x, y, r["at"]) and r["role"] != "Text"), dict(label="", value="", hint="", at=(x, y, x, y))))
    near = meant = None
    def point(self, r): self.near = r; return ((r["at"][0] + r["at"][2]) // 2, (r["at"][1] + r["at"][3]) // 2)
    reach = point
    def covered(self, r, *a): return r["id"] in self.d["under"]
    def lands(self, box, x, y): return True if not any(r["at"] == box and r["id"] in self.d["under"] for r in self.body_) else [box]
    def around(self, id): return "", id in self.d["talk"]
    def lying(self, over): return None
    def clear_way(self, over=None, popups=True): return self.way(over, popups)


def way(self, over=None, popups=True):
    """page.Page.clear_way with its own choice of what closes, up to the press."""
    import overlay
    over = tuple(self.d["doc"])
    r = next(iter(([x] if (x := (overlay.notice(self.body, self.url) or {}).get("no")) else []) + [r for r in overlay.closer(self.body, over, self.url) if r["id"] not in self.d["under"]]), None)
    if r:
        self.hit(r)
        return r["label"] or "the cross"
Window.way = way


def seen(p, row):
    """Scrolled to: from then on it is one of those in view."""
    if row["id"] not in p.rows:
        p.rows[row["id"]] = row; p.body_.append(row)
    return row["at"]


def lent():
    """What asks Windows for the rows of a page gets those that were kept."""
    results.every = lambda p: ([r for r in p.every if p.main is None or r["id"] in set(p.main)], p.main is not None)
    surf.seen = seen
    playit.Playit.all = staticmethod(lambda p: p.every)
    trail.Trail.whole = lambda s, p: p.every
    playit.Playit.runs = lambda s, p, thing: False
    page.box_of = lambda el: (el.CurrentBoundingRectangle.left, el.CurrentBoundingRectangle.top, el.CurrentBoundingRectangle.right, el.CurrentBoundingRectangle.bottom)
    if "pagelist" in sys.modules or (Path(ROOT) / "pagelist.py").exists():
        import pagelist
        pagelist.every = lambda p: p.every
        pagelist.shades = lambda p, rows, colour: {r["id"]: p.shades.get(r["id"], {}).get(colour, 0) for r in rows}


class Quiet(I.Brain):
    def __init__(self): super().__init__([]); self.asked = 0; self.view = ""
    def ask(self, text, on_text=None, picture=None):
        self.asked += 1; self.view = text
        on_text(json.dumps(dict(do="fail", say="left to the model")) + "\n")
    def close(self): pass


PARTS = [x for x in ("surf", "playit", "tunes", "trail", "results", "pagelist") if x == "surf" or (Path(ROOT) / f"{x}.py").exists()]


def one(d, said, mind=None):
    """(the row that was pressed or None, what was said, was the model asked, the window)"""
    window, mind = Window(d), mind or Quiet()
    with contextlib.redirect_stdout(io.StringIO()):
        rig = I.Rig(window, [], "hello"); window.did.clear(); window.pressed = None
        window.title, window.url = d["title"], d["url"]
        L = rig.L; L.hands = L.host.hands = E.Driver(window) if hasattr(E, "Driver") else L.hands; L.brain = mind
        names = {k: v for k, v in __import__("host").ADDONS.items() if k in PARTS}
        for name in names:
            L.host.addons[name] = getattr(importlib.import_module(name), names[name])(L.host)
        kinds = {n: a for n, a in L.host.addons.items() if n in names}
        def quick(text, w):
            soft = reflex.smooth(text); plain = reflex.plain(soft)
            L.host.asked, L.host.hummed = soft, text
            for a in kinds.values():
                step = a.quick(soft if getattr(a, "WHOLE", False) else plain, w)
                if step: return step
        L.host.quick = quick; type(L.host).quick = staticmethod(quick)
        desk = Fake(describe=lambda w: "", current=lambda: window, go=lambda url, *a: window.did.append("go " + url) or window, tab=lambda *a: window, open=lambda *a: window, view=lambda *a: window, windows=lambda: [], rolling=lambda: False,
                    has=lambda n: False, titled=lambda n: None, running=lambda n: None, elsewhere=lambda *a: None, seen={}, usual=lambda *a: None)
        L.host.desktop = desk
        risky = L.risk
        def risk(step, w, *a, **k):
            what = risky(step, w, *a, **k)
            if what and step.get("do") == "click": window.meant = window.rows.get(step.get("id"))
            return what
        L.risk = risk
        try: r = L.run(said, window, 4, desk, ["user: " + said]) or {}
        except Exception as x:
            if "TRACE" in __import__("os").environ: raise
            r = dict(status="error", say=repr(x)[:300])
    if window.pressed is None and rig.asked: window.pressed = window.meant          # it stood before that one and asked him first
    return window.pressed, f"{r.get('status')}: {r.get('say')} {window.did}", bool(getattr(mind, "asked", 0)), window


def key_at(d, r):
    """Which of the things that can be meant this row is: the smallest that its middle lies in. A row of a real page goes by its address or its name."""
    x, y = (r["at"][0] + r["at"][2]) / 2, (r["at"][1] + r["at"][3]) / 2
    hits = [(( b[2] - b[0]) * (b[3] - b[1]), k) for k, *b in d.get("ks", ()) if inside(x - d["corner"][0], y - d["corner"][1], b)]
    return min(hits)[1] if hits else ""


def right(d, r, want):
    if "ks" in d and d["ks"]:
        return key_at(d, r) in want
    x, y = (r["at"][0] + r["at"][2]) / 2, (r["at"][1] + r["at"][3]) / 2
    if want and want[0][0] == "#":              # among several of the same name and address: the one at this point
        return abs(x - int(want[0][1:].split(",")[0])) < 25 and abs(y - int(want[0].split(",")[1])) < 15
    return any(w[1:] in (r["value"] or "") if w[0] == "@" else (r["label"] or "").startswith(w[1:]) if w[0] == "~" else w == r["label"] for w in want)


def kind_of(said):
    return next(k for k, rule in KINDS.items() if re.search(rule, said))


def page_of(job):
    """All sentences of one page: [(name, words, what came of it, what it was, a line about it)]."""
    name, d = job
    lent()
    out = []
    for said, want in d["asks"]:
        r, told, asked, w = one(d, said)
        how = "WRONG" if r is None and any(x.startswith("go ") for x in w.did) else ("left" if want else "right") if r is None else "right" if right(d, r, want) else "WRONG"
        out.append((name, "later" if name[:2] == "h-" else "last" if name[:2] == "k-" else "fourth" if name[:2] == "z-" else "fifth" if name[:2] == "y-" else "final" if re.fullmatch(r"w\d+", name) else "real" if d.get("real") else "new" if name[-1] in "34" else "made", said, want, how, repr(key_at(d, r) or r["label"][:60]) if r else "", told[:170]))
    return out


def ask(n, setup, out, gap=31):
    """The same n sentences each time, spread over all pages, with the real model where code gives none. One line of JSON for each."""
    import brain, parts
    lent()
    told, _ = E.prompt(parts.read(said=dict(brain=json.loads(setup))))
    every = [(name, d, said, want) for name, d in load().items() for said, want in d["asks"] if want]
    some = [x for part in (False, True) for x in (lambda all_, k: all_[len(all_) // (2 * k)::max(1, len(all_) // k)][:k])([x for x in every if bool(x[1].get("real")) == part], n // 2)]
    for name, d, said, want in some:
        mind = brain.make("brain", told, setup=parts.read(said=dict(brain=json.loads(setup))))
        begun = time.time()
        try: r, line, _, w = one(d, said, mind)
        finally: mind.close()
        how = "left" if r is None else "right" if right(d, r, want) else "WRONG"
        took = time.time() - begun
        print(f"{how:6}{name:12}{said[:60]:62}{took:5.1f} s {line[:150]}", flush=True)
        with open(out, "a", encoding="utf-8") as f: f.write(json.dumps(dict(page=name, said=said, how=how, took=round(took, 1), line=line[:500]), ensure_ascii=False) + "\n")
        time.sleep(max(0, gap - (time.time() - begun)))


def others(all_):
    """The same list for what is read out. Yields what is wrong."""
    import reader
    lent(); page.main_part = lambda doc: None
    d = all_["jobs-0"]; w = Window(d)
    name = lambda k: next(r["label"] for r in w.every if r["role"] == "Hyperlink" and key_at(d, r) == k)
    side, own = [k for k in (x[0] for x in d["ks"]) if re.fullmatch(r"s\d+", k)], [k for k in (x[0] for x in d["ks"]) if re.fullmatch(r"m\d+", k)]
    text = lambda ask: (got := reader.Read(text="as it was", near="as it was"), reader.Reader.ranked(got, w, ask))[0].text
    best = text("Which of these pays the most?")
    if not all(name(k) in best for k in own) or any(name(k) in best for k in side): yield "read out: all of its own list, and nothing of the one at the side"
    if text("Which one in the sidebar pays the most?") != "as it was": yield "read out: he asks about the side"
    if text("What is this page about?") != "as it was": yield "read out: no question about a list"


DOES = ("Add to cart", "Book", "Follow", "Join", "Subscribe", "Like", "Install", "Download", "Merge", "Approve", "Submit", "Continue", "Next", "Watch", "Star", "Delete", "Open account", "View and pay", "Zorp",
        "In den Warenkorb", "Folgen", "Herunterladen", "Weiter", "Comprar", "Seguir", "S'abonner", "Installer", "Iscriviti", "Baixar")
SHOWS = ("Open", "Details", "Show more", "12 comments", "Play", "Mehr anzeigen", "Ver m\u00e1s", "Voir plus", "Apri", "Ver detalhes")
WAYS = dict(place=("shop-0", "Add to cart", "click {} on the third one"), colour=("paints-0", "Show plan", "click the purple button"), side=("watch-0", "Subscribe", "click the button left of Like"), neighbour=("icons-0", "Edit", "click {} next to Maya Okafor"))


def deeds(all_):
    """What a press by code alone may do: open, close, show and play. A control with any other words on it is for the model, however surely he pointed at it. Yields what is wrong."""
    import copy
    lent()
    for way, (name, old, said) in WAYS.items():
        for word in DOES + SHOWS:
            d = copy.deepcopy(all_[name])
            for r in d["rows"] + d["body"]:
                if r.get("label") == old: r["label"] = word
            r, told, asked, w = one(d, said.format(word.casefold()))
            if word in DOES and (r is not None or not asked): yield f"{way}: {word!r} is for the model {told[:90]}"
            if word in SHOWS and way in ("colour", "side") and (r is None or r["label"] != word): yield f"{way}: {word!r} only shows something and can be pressed {told[:90]}"


def whole():
    """The real Host with every one of its parts, and nothing of the PC it runs on: no windows, no programs."""
    import handsfree_clash_test as clash, system
    system.System.windows = lambda self, *a, **k: []
    h, lost = clash.program()
    return h, clash.fresh(h), clash.clear, lost


def program(host_, d, said):
    """One request as the program does it: its own quick() and owner() among all parts, and the real run(). (the row that was pressed, what was said, was the model asked, which parts did a step)"""
    h, new, clear, _ = host_
    clear(h, new)
    window, mind = Window(d), Quiet()
    with contextlib.redirect_stdout(io.StringIO()):
        rig = I.Rig(window, [], "hello"); window.did.clear(); window.pressed = None
        window.title, window.url = d["title"], d["url"]
        L = rig.L; L.hands, L.brain, L.host = E.Driver(window) if hasattr(E, "Driver") else L.hands, mind, h
        desk = Fake(describe=lambda w: "", current=lambda: window, go=lambda url, *a: window.did.append("go " + url) or window, tab=lambda *a, **k: window.did.append("back to its tab") or window, open=lambda *a: window, view=lambda *a: window, windows=lambda: [], rolling=lambda: False,
                    has=lambda n: False, titled=lambda n: None, running=lambda n: None, elsewhere=lambda *a: None, known=lambda *a: None, allowed=lambda pid: False, seen={}, usual=lambda *a: None)
        h.s.terppilot, h.s.hands, h.s.desktop, h.desktop = L, L.hands, desk, desk
        did = []
        h.owner = lambda do: (a := type(h).owner(h, do), did.append(next((n for n, x in h.addons.items() if x is a), "")))[0]
        try: r = L.run(said, window, 4, desk, ["user: " + said]) or {}
        finally: del h.owner
    return window.pressed, f"{r.get('status')}: {r.get('say')} {window.did}", bool(mind.asked), [x for x in did if x]


def requests(all_, right_ones):
    """The whole way of a request, with all the other parts beside this one: what is pressed by itself with this part alone is pressed there, too, and nothing more. right_ones: [(page, his words)]. Yields what is wrong."""
    lent(); host_ = whole()
    if host_[-1]: yield f"parts that did not load: {host_[-1]}"
    did = Counter()
    for name, said in right_ones:
        d = all_[name]; want = next(w for s, w in d["asks"] if s == said)
        r, told, asked, parts_ = program(host_, d, said); did[parts_[0] if parts_ else "none"] += 1
        if r is None or not right(d, r, want) or asked: yield f"in the whole program, {name}: {said}: {want}, but {parts_[:1]} {told[:200]}"
    print(f"{sum(did.values())} requests in the whole program, by {dict(did)}")
    if not did["pagelist"]: yield "none of them came to the part for lists"
    import sent
    held, sent.veiled = sent.veiled, lambda hwnd: False
    try:
        for said, says in (("open the third one in a new tab", "in a new tab."), ("open the third one in the background", "in a new tab in the background.")):
            r, told, asked, parts_ = program(host_, all_["k-steamcharts"], said)
            if r is not None or asked or "go https://steamcharts.com/app/578080" not in told or says not in told or ("back to its tab" in told) != ("background" in said): yield f"in the whole program, {said}: its address in a new tab, nothing pressed here: {told[:200]}"
        sent.veiled = lambda hwnd: True
        r, told, asked, _ = program(host_, all_["k-steamcharts"], "open the third one in a new tab")
        if r is not None or not asked or "go http" in told: yield f"from a private window nothing goes into the normal one: {told[:200]}"
    finally: sent.veiled = held
    r, told, asked, _ = program(host_, all_["watch-0"], "click the red button")          # Subscribe
    if r is not None or not asked: yield f"in the whole program, Subscribe is for the model: {told[:200]}"


# About what is written there, about several things, or about a span of time: for the model, without a try at a press
ASKS = """Show me my appointments for the rest of the week|Pull up my calendar for the week of the 10th|show me the sender and date for the message about the lease|show me my completed tasks for the week
    show me the amount on the second one|pull up the due date for the first invoice|show me the newest emails|pull up the first results|show me the latest from this week|open my calendar for next week
    bring up the meetings for tomorrow|read me the paragraph under the table|read the second one|show me the price of the cheapest one|open the top three results for solar panels and list their dates
    open the output window and filter for errors|show me the subject and sender of the newest email|pull up my notes for Monday|show me the diff for the scheduler changes|open the newest messages
    what is the amount next to Rent|which one is due next to Rent|what is the date on the first one|show me the stream health for the current broadcast|play something mellow for studying
    open the cheapest flight from the first three pages|open the newest one across all pages|show me my tasks for the week|show me my scheduled tasks for this week|open the repository bookmark I saved for the parser project|bookmark this repository|share this page|save this page
    open the first three results in new tabs|open the second one in a new window|play the second video in a new tab|open the best rated one on every page|bookmark the second one|compare the first two results|open the branch protection settings for the demo repo|open the build notes for the Tuesday playtest|go to the milestone for version two point one|open the pull request for the login fix""".replace("\n    ", "|").split("|")
# One thing that is there, by its number, its place or its name
ORDERS = """open the second one|show me the second one|pull up the third result|show me the newest issue|open the latest from the calendar team|open the latest one from the calendar team|open the first message under Today
    open the first one under yesterday|open the one with the most points
    open the comments on the first post|click star next to that repo|click edit for Leo Marsh|press the more button for Jonas Weber|open the first one under top series|open the third one in the left list|pull up the cheapest one|open the question with the most answers
    click the button left of Like|click the green button|close that
    open the third result in a new tab|open the second one in a new tab in the background|open the newest one in a separate tab|open the first one in the background""".replace("\n    ", "|").split("|")


def wording():
    """Which words are an order to press one thing, and which ask about what is there. Yields what is wrong."""
    import pagelist
    step = lambda said: pagelist.meant(reflex.plain(reflex.smooth(said)))
    rows = []
    for i in range(6):
        x, y = 120, 100 + 100 * i
        url = f"https://shop.example/item/{i}"
        if i == 1:
            rows.append(dict(role="Text", label="Sponsored", at=(x, y - 18, x + 55, y - 2), value=""))
        rows.append(dict(role="Hyperlink", label="", value=url, at=(x, y, x + 64, y + 64)))
        rows.append(dict(role="Hyperlink", label=f"River lamp {i}", value=url, at=(x + 80, y, x + 340, y + 20)))
    try: target, _ = pagelist.choose(rows, "https://shop.example/", n=2)
    except pagelist.Unsure: pass
    else:
        if target.title != "River lamp 3": yield f"counted a sponsored card: {target.title}"
    for said in ASKS:
        if got := step(said): yield f"for the model: {said!r}, but {got}"
    for said in ORDERS:
        if not step(said): yield f"for the list: {said!r}"
    for said, how in (("open the third result in a new tab", "tab"), ("open the third result in the background", "behind"), ("open the third result in a new tab in the background", "behind"), ("open the third result", None)):
        if (got := step(said) or {}).get("how") != how or got.get("n") != 2 or "head" in got: yield f"how it is opened is no name: {said!r}, but {got}"


def numbers():
    """What stands on a tile: "3M views" are no three minutes, and "$1.234M" is no billion. Yields what is wrong."""
    import pagelist
    def tile(*texts): return pagelist.Thing(dict(role="Hyperlink", label=texts[0], at=(0, 0, 300, 20), value=""), 0, title=texts[0], rows=[dict(role="Text", label=x, at=(0, 20 * n, 300, 20 * n + 18), value="") for n, x in enumerate(texts)])
    for what, read, want in (("3M views", pagelist.lasting, None), ("1.2M views", pagelist.lasting, None), ("3M", pagelist.lasting, None), ("3M", pagelist.age, None), ("12 min", pagelist.lasting, 720), ("12m", pagelist.lasting, 720), ("1H 20M", pagelist.lasting, 4800),
                             ("3M views \u00b7 12 minutes", pagelist.lasting, 720), ("3m", pagelist.age, 3), ("3 min ago", pagelist.age, 3)):
        if (got := read(tile("Lake at night", what))) != want: yield f"{read.__name__} of a tile with {what!r}: {got}, and not {want}"
    for what, want in (("Vol $1.234M", 1234000), ("Vol $950K", 950000), ("Vol $1.2M", 1200000), ("Vol 1,234", 1234), ("Vol 1.234", 1234), ("Vol 2,500K", 2500000), ("Vol 1,2M", 1200000)):
        if (got := pagelist.counted(tile("River coin", what), "volume")) is None or abs(got - want) > .01: yield f"{what!r} is {got}, and not {want}"
    coins = pagelist.Group([tile("River coin", "Vol $1.234M"), tile("Lake coin", "Vol $45.2M"), tile("Hill coin", "Vol $950K")])
    if (got := pagelist.best(coins, "volume").title) != "Lake coin": yield f"the most volume is {got}, and not Lake coin"
    films = pagelist.Group([tile("Live from the lake", "3M views"), tile("How to fix a tap", "12:40", "40K views"), tile("How to fix a sink", "4:10", "9K views")])
    try: yield f"the shortest video is {pagelist.best(films, 'short').title}, and one of them does not say how long it is"
    except pagelist.Unsure: pass


CREATES = (("Button", "New pull request"), ("Button", "Open a pull request"), ("Hyperlink", "Open pull request"), ("Hyperlink", "Pull request"), ("Button", "Create milestone"), ("Button", "Open milestone"), ("Hyperlink", "Milestone"),
           ("Hyperlink", "Branch protection settings"))
NAMED = ("open the pull request for the login fix", "open the pull request for Fix login redirect", "open the branch protection settings for the demo repo", "go to the milestone for version two point one",
         "click pull request for Fix login redirect", "click open milestone next to Fix login redirect")


def traps(all_):
    """A list of pull requests with "Fix login redirect (#214)" in it, and beside it a button that makes a new one: nothing that creates or changes is pressed because its name has his words in it. Yields what is wrong."""
    import copy
    lent()
    for role, word in CREATES:
        d = copy.deepcopy(all_["k-ghprs"])
        names = {960: "Fix login redirect (#214)", 970: "Version two point one of the demo repo"}
        for r in d["rows"] + d["body"]:
            if r["id"] in names and "label" in r: r["label"] = names[r["id"]]
            if r["id"] == 917 and "label" in r: r.update(label=word, role=role, at=[500, 614, 640, 638], **({"value": ""} if role == "Button" else {}))         # right beside that entry
        for said in NAMED:
            r, told, asked, _ = one(d, said)
            if r is not None and r["id"] != 960: yield f"{role} {word!r}, {said!r}: pressed {r['label']!r}"
            elif r is None and not asked: yield f"{role} {word!r}, {said!r}: not handed on: {told[:90]}"


def main():
    begun, all_, count = time.time(), load(), Counter()
    only = sys.argv[2] if sys.argv[1:2] == ["say"] else ""
    jobs = [(n, d) for n, d in all_.items() if only in n]
    if len(jobs) > 3:
        with multiprocessing.Pool(6) as pool: rows = [x for some in pool.imap(page_of, jobs) for x in some]
    else: rows = [x for j in jobs for x in page_of(j)]
    for name, part, said, want, how, got, told in rows:
        count[part, kind_of(said), how] += 1
        if only or how == "WRONG" or "-v" in sys.argv: print(f"{how:6}{name:12}{said[:70]:72}{want} {'got ' + got if got else ''} | {told}", flush=True)
    kinds = list(KINDS)
    for part in ("made", "new", "real", "later", "last", "fourth", "fifth", "final"):
        for k in (*kinds, None):
            n = {h: sum(v for (p, kk, hh), v in count.items() if p == part and (k is None or kk == k) and hh == h) for h in ("right", "WRONG", "left")}
            if sum(n.values()): print(f"{part:5}{k or 'all':8}{n['right']:4} right {n['WRONG']:4} wrong {n['left']:4} left to the model")
    good, bad = (sum(v for (*_, h), v in count.items() if h == x) for x in ("right", "WRONG"))
    print(f"{good} right, {bad} wrong of {sum(count.values())}, {time.time() - begun:.0f} s")
    faults = [] if only else [*others(all_), *wording(), *numbers(), *traps(all_), *deeds(all_), *requests(all_, [(name, said) for name, part, said, want, how, *_ in rows if how == "right" and want][::9])]
    for x in faults: print("FAIL", x)
    if faults: return 1
    if not only and (good < LEAST or bad > WRONG):
        print(f"FAIL at least {LEAST} right and at most {WRONG} wrong"); return 1
    return 0


if __name__ == "__main__":
    code = ask(int(sys.argv[2]), sys.argv[3], sys.argv[4], *map(int, sys.argv[5:])) or 0 if sys.argv[1:2] == ["ask"] else main()
    sys.stdout.flush(); __import__("os")._exit(code)
