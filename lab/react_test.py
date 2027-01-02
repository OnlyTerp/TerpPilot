"""Pressing at the right moment, and 2048. Every page writes down by its own clock when it changed and when it was pressed, so the numbers are the page's and not ours.

    python lab/react_test.py                              the words, the rules and the board, no window
    TERPPILOT_LAB=react python lab/aside.py lab/react_test.py page [names]      the whole session with a real Chrome; names: once safe each groups window stop games play planner call odd, long (a button that takes 12 minutes, or TERPPILOT_MINUTES; COVERED=1 with a window over it), and today for how it was before; EDGE=1 takes Edge
"""
import json, os, random, statistics, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
bad, clock = [], time.perf_counter


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if more == "" else more, flush=True)
    bad.append(what) if not ok else None


def until(test, wait=10):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


def words_alone():
    import react
    web = Fake(tap=1, app="chrome.exe", title="Cute cats", url="https://cats.test/"); r = react.React(Fake()); quick = lambda t, w=web: r.quick(t, w)
    for t, want in {
        "Press Claim the moment it appears.": dict(press="claim"), "Can you click the Start button as soon as it's enabled?": dict(press="start"), "When the Claim button shows up, press it": dict(press="claim"), "hit Skip ad the second it's there": dict(press="skip ad"),
        "Click it when it turns green": dict(colour="green"), "press Go when the light turns green": dict(press="go", colour="green"), "press Start when it says go": dict(press="start", says="go"), "click it the moment it says click": dict(says="click"),
        "Hit the target every time it shows up for thirty seconds": dict(press="target", each="moves", **{"for": 30}), "whenever Skip appears press it for two minutes": dict(press="skip", each=True, **{"for": 120}),
        "Press the green ones, not the red ones": dict(colour="green", but="red", each=True, all=True, more=True), "tap the green circles, never the red ones, until I say stop": dict(colour="green", but="red", each=True, all=True, **{"for": 600}), "only press the green ones for thirty seconds": dict(colour="green", each=True, all=True, **{"for": 30}),
        "Press the odd numbers": dict(numbers="odd", each=True, all=True, more=True), "press only the even numbers, not the odd ones": dict(numbers="even", each=True, all=True, more=True), "Hit all thirty targets": dict(press="target", each="moves", times=30, all=True, more=True), "click the dots as fast as you can": dict(press="dot", each="moves", all=True, more=True),
        "every time Next lights up press it until I say stop": dict(press="next", each=True, **{"for": 600}), "press Next whenever it appears": dict(press="next", each=True, more=True)}.items():
        check(t, quick(t) == dict(want, do="react"), quick(t))
    for t, want in {"Play this 2048 for me": {}, "play this 2048 until you get 512": dict(goal=512), "play this 2048 for two minutes": {"for": 120}}.items(): check(t, quick(t) == dict(want, do="react", act="play"), quick(t))
    for t in ("play", "play 2048", "play it", "play this", "play the next song", "press claim", "press it when it appears", "tell me when it turns green", "when I say go press start", "press start when I say go", "press play when the movie is over", "open the shop when it's open and press buy", "when you see Sam say hi", "click on the thing that says go", "win this", "click post when it's ready and then close the tab", "press start when it says", "press start when it's", "remind me when it turns green", "hit me up when it's ready", "hit me when it's ready", "push my changes when it's live", "press enter when it's ready", "press the space bar when it turns green", "press +1 when it appears", "press the green buttons", "press the green button", "click the dots", "press the odd one out", "press the green ones, not the green ones", "don't press the red ones", "hit the targets we agreed on", "press all the odd numbers and then close the tab", "click the first one when it shows up"):
        check(f"left alone: {t}", quick(t) is None, quick(t))
    game = Fake(tap=1, app="chrome.exe", title="2048 Game", url="https://x.test/"); check("this, on a page that is 2048", quick("play this", game) == quick("play 2048", game) == dict(do="react", act="play")); setup = Fake(app="Setup", hands=1, blind=False, term=None); check("in a normal window only what has a name", quick("press claim the moment it appears", setup) == dict(do="react", press="claim") and quick("click it when it turns green", setup) is None and quick("press the green ones, not the red ones", setup) is None and quick("play 2048", None) is None)
    for want, label, ok in (("claim", "Claim", 1), ("claim", "Claim reward", 1), ("claim", "Claim later", 0), ("claim", "Unclaim", 0), ("claim", "Claim your free gift", 0), ("skip ad", "Skip Ad", 1), ("start", "Start over", 0), ("старт", "Старт", 1), ("go", "Going", 0), ("领取", "领取", 1), ("claim", "", 0), ("", "Claim", 0)):
        check(f"{want!r} is {'' if ok else 'not '}{label!r}", react.called(want, label) == bool(ok))
    video = Fake(tap=1, app="chrome.exe", title="How to win 2048 - YouTube", url="https://www.youtube.com/watch?v=x"); check("this, on a video about 2048, is the video", quick("play this", video) is None and quick("play it", video) is None)
    for want, label, ok in (("1", "-1", 0), ("1", "+1", 0), ("+1", "+1", 1), ("-1", "\u22121", 1), ("schliessen", "Schlie\u00dfen", 1), ("let's go", "Let\u2019s go", 1), ("accept", "Accept all", 0), ("log", "Log out", 0), ("claim", "Claim nothing", 0)): check(f"{want!r} is {'' if ok else 'not '}{label!r}", react.called(want, label) == bool(ok))
    check("a long text with the word in it does not say it", not react.has("go", "We have to go through a few more things before the sale can begin today"))
    check("what it says, as whole words", react.has("go", "Ready, set, Go!") and not react.has("go", "Going") and not react.has("", "x"))
    for u, ok in (("https://lichess.org/abc", 1), ("https://www.chess.com/play/online", 1), ("https://agar.io/", 1), ("https://play2048.co/", 0), ("https://notlichess.org/", 0), ("http://127.0.0.1:81/2048.html", 0)): check(f"{u} is {'' if ok else 'not '}played with others", bool(react.SHARED.search(react.site(u))) == bool(ok))
    L = Fake(spoken="", window=web); r = react.React(Fake(terppilot=L, said="Scroll down please")); none = r.around(); r.host.said = "Press Start as soon as the countdown is over"
    check("the planner hears of it only when his words call for it", not none and "react" in r.around() and not react.React.PROMPT)
    for t in ("Click the three dots.", "press the 3 dots", "can you click the three dots for me", "click on the nine dots", "only click the green button", "click only the blue button", "press just the red light", "only click the green buttons", "press only the red buttons"): check(f"about one that is there, no game: {t}", quick(t) is None, quick(t))
    for t, want in {"hit three dots for ten seconds": dict(press="dot", each="moves", times=3, all=True, **{"for": 10}), "hit twenty dots": dict(press="dot", each="moves", times=20, all=True, more=True), "hit the three targets": dict(press="target", each="moves", times=3, all=True, more=True), "only press the green ones": dict(colour="green", each=True, all=True, more=True), "only click the green button when it appears": dict(colour="green", each=True, all=True, more=True, new=True), "only click the green buttons when they appear": dict(colour="green", each=True, all=True, more=True, new=True), "only click the green buttons for thirty seconds": dict(colour="green", each=True, all=True, **{"for": 30}), "only click the green buttons, not the red ones": dict(colour="green", but="red", each=True, all=True, more=True)}.items(): check(f"still a game: {t}", quick(t) == dict(want, do="react"), quick(t))


def again():
    """When does the last reading of a page still hold? What asks for a yes stands in there, so in doubt it is read anew."""
    import react
    r, reads, n = react.React(Fake()), [], [0]; page = Fake(at=dict(window_id=0), url="https://x.test/", title="", text="", body=[], rows={}, steady=lambda: reads.append(1)); page.doc = Fake(GetCurrentPropertyValue=lambda _: page.url)
    text = lambda name, x=30, y=90: (50020, name, (x, y, x + 200, y + 20), None)
    def anew(*scene):
        n[0] += 1; x = 100 * n[0] % 900; reads.clear(); r.unchanged(page, dict(id=n[0], role="Button", label="Target", at=(x, 300, x + 64, 364)), [*scene, (50000, "Target", (x, 300, x + 64, 364), None)]); return bool(reads)
    check("the first press reads the whole page, and the next ones do not when only the score goes on", anew(text("Score 1")) and not anew(text("Score 2")) and not anew(text("Score 10")))
    check("a new sentence, one that stands elsewhere now, and another address are read", anew(text("Score 3"), text("Delete them?")) and anew(text("Score 4"), text("Delete them?", 600, 280)) and not anew(text("Score 5"), text("Delete them?", 600, 280)) and (setattr(page, "url", "https://x.test/pay") or anew(text("Score 6"), text("Delete them?", 600, 280))))
    page.body = [dict(id=-1, role="Edit", label="To")]; check("a page with a box to fill in is read before every press", anew(text("Score 7")) and anew(text("Score 7")))
    page.body, page.rows = [], {}; same = dict(id=5, role="Button", label="Target", at=(0, 0, 64, 64)); r.mine = 5; page.rows.update({4: 1, 5: 2, 6: 3}); r.unchanged(page, same, []); check("one that comes back keeps its place between the others", list(page.rows) == [4, 5, 6])
    r.broad, page.body = True, [dict(id=-2, role="Text", label="Place your bets", value="", at=(0, 0, 9, 9))]; got = None
    try: anew(text("Place your bets"))
    except react.Trouble as e: got = str(e)
    check("a page that turns into one with bets: over", got and "bets" in got, got)
    taps, r = [], react.React(Fake(terppilot=Fake(check=lambda: None)))
    r.scene = lambda page: []; page.body = []; page.tap = lambda *a, **k: taps.append(a)
    page.steady = lambda: setattr(page, "url", "https://other.test/")
    try: r.press(dict(spot=(100, 120), at=(80, 100, 120, 140)), page, {}, clock()); got = ""
    except react.Trouble as e: got = str(e)
    check("another site came up during the last look: no press there", "another page" in got and not taps, (taps, got))
    def refreshed(after, scene):
        page.url, page.body, r.known, taps[:] = "https://x.test/play", [], None, []
        r.scene = lambda page: []
        def refresh():
            page.url = after
            r.scene = lambda page: scene
        page.steady = refresh
        try: r.press(dict(spot=(100, 120), at=(80, 100, 120, 140)), page, {}, clock())
        except react.Trouble as e: return len(taps), str(e)
        return len(taps), ""
    got = refreshed("https://x.test/checkout", [])
    check("a new page on the same site cannot inherit the spot", not got[0] and "another page" in got[1], got)
    for kind, label, box in ((50020, "Buy now", (90, 110, 110, 130)), (50000, "OK", (40, 60, 160, 180))):
        got = refreshed("https://x.test/play", [(kind, label, box, None)])
        check(f"{label} appeared over the spot during the last look", not got[0] and "changed" in got[1], got)
    got = refreshed("https://x.test/play", [text("Score 8", 500)])
    check("a change away from the spot still permits one press", got == (1, ""), got)
    def broad(tab="Game", title="Reaction game", url="https://game.test/", label="Score 3", value=""):
        """Is a page with this on it left alone? The page itself has its words in `text`, together with what the tabs of the window are called."""
        try: return r.stakes(Fake(title=title, url=url, body=[dict(label=label, value=value)], labels=[label], tabs=[dict(label=tab)], text="\n".join([title, url, tab, label, value])))
        except react.Trouble as e: return str(e)
    r.broad = True; tabs = [broad(tab=x) for x in ("Concert tickets | Shop", "Jira tickets", "Steam: Trade offers", "Swap - Uniswap")]; check("what another tab is called does not matter", tabs == [None] * 4, tabs)
    own = [broad(**x) for x in (dict(title="Concert tickets"), dict(url="https://swap.test/"), dict(label="Your bid"), dict(value="trade"))]; check("the same in its title, its address, its words or a box does", all(own), own)


def coloured():
    """A field that is only a place in the picture, with words in it: there is no button to ask about, so what asks for a yes elsewhere is not pressed at all."""
    import react
    def field(text):
        taps, page = [], Fake(tap=lambda *a, **k: taps.append(a)); r = react.React(Fake(terppilot=Fake(check=lambda: None))); r.scene = lambda page: [(50020, text, (110, 110, 290, 140), None)]; r.unchanged = r.rest = lambda *a: None
        try: r.press(dict(spot=(200, 125), at=(100, 100, 300, 150)), page, {}, clock()); return len(taps), ""
        except react.Trouble as e: return len(taps), str(e)
    for text in ("Buy now", "Buy now and pay in four instalments", "Bet $50", "Stake 100", "Wager", "Reserve"): got = field(text); check(f"a coloured field that says {text} is not pressed", got[0] == 0 and text in got[1], got)
    for text in ("Click now!", "Go", "Better luck"): got = field(text); check(f"a coloured field that says {text} is", got == (1, ""), got)


def wrapped_pages():
    """Identical bounds on their own never authorize a different frame."""
    from unittest.mock import patch
    import page

    def document(address):
        return Fake(CurrentControlType=50030, CurrentIsOffscreen=False,
                    GetCurrentPropertyValue=lambda key: address,
                    CurrentBoundingRectangle=Fake(left=0, top=0, right=800, bottom=600))

    outer, box, frame = document("https://host.example"), document(""), document("https://practice.example")
    walk = Fake(GetFirstChildElement=lambda el: frame, GetNextSiblingElement=lambda el: None, GetParentElement=lambda el: box)
    tree = Fake(RawViewWalker=walk, CompareElements=lambda left, right: left is right)
    docs = [outer, box, frame]
    with patch.object(page, "client", return_value=tree):
        take = lambda items=docs: page.wrapped_document(box, outer, items)
        check("a sole, visible, addressed child identifies the document under the blank wrapper", take() is frame)
        check("a missing frame keeps the wrapper", take([outer, box, document("https://practice.example")]) is box)
        check("the list may be clipped", take(docs + [outer] * 9) is box)
        check("the outer document is never substituted", page.wrapped_document(box, box, docs) is box)
        with patch.object(walk, "GetParentElement", return_value=outer):
            check("same bounds under another parent are not proof", take() is box)
        with patch.object(walk, "GetParentElement", return_value=None):
            check("a frame that just disappeared cannot replace the wrapper", take() is box)
        with patch.object(walk, "GetNextSiblingElement", return_value=outer):
            check("a sibling in the wrapper keeps the choice ambiguous", take() is box)
        with patch.object(frame, "CurrentIsOffscreen", True):
            check("the only child is hidden", take() is box)
        with patch.object(frame.CurrentBoundingRectangle, "right", 790):
            check("a smaller child does not own the whole wrapper", take() is box)
        with patch.object(frame, "GetCurrentPropertyValue", return_value=""):
            check("a second blank address is no improvement", take() is box)


def light_in_button():
    """The green light occupies only the left edge of a much wider button."""
    from unittest.mock import patch
    import numpy as np
    import react
    import bars
    import pilot as engine

    class Pilot(Fake):
        act, on_page, person_working = engine.TerpPilot.act, engine.TerpPilot.on_page, engine.TerpPilot.person_working
        near_site, moving = lambda *a: "", ()

    def attempt(change, kind=50000, legacy_role=43):
        image = np.zeros((80, 320, 3), np.uint8)
        light = image[28:52, 24:48]
        light[:] = (0, 0, 255)
        taps, asks, receipts, bubbles = [], [], [], []
        box = (10, 10, 310, 70)
        el = Fake(CurrentName="Ready", CurrentIsEnabled=True, CurrentControlType=kind,
                  CurrentBoundingRectangle=Fake(left=10, top=10, right=310, bottom=70))
        el.BuildUpdatedCache = lambda cache: el
        row = dict(id=3, label="Ready", role=react.pages.ROLES[kind], value="", selected=None, enabled=True, at=box, el=el, web=True)
        doc = Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=320, bottom=80),
                   GetCurrentPropertyValue=lambda key: "https://game.test/")
        parent = Fake(GetRuntimeId=lambda: (8,), CurrentName="Game", CurrentControlType=50026,
                      CurrentAriaRole="group", CurrentLocalizedControlType="group")
        modal = Fake(GetRuntimeId=lambda: (9,), CurrentName="Pay", CurrentControlType=50026,
                     CurrentAriaRole="dialog", CurrentLocalizedControlType="dialog")
        el.parent = parent
        page = Fake(doc=doc, at=dict(window_id=3), body=[row], rows={3: row}, known_page=None, url="https://game.test/", gone=lambda: False,
                    read=lambda: page, signature=lambda step: page.url, still_there=lambda: True, around=lambda id: ("Game", False),
                    blind=False, fox=False, click=lambda r: taps.append((160, 40)),
                    named=lambda r: el.CurrentName, tap=lambda x, y, **k: taps.append((x, y)),
                    lands=lambda *a: True, hits=[True], owns=lambda *a: change != "covered")
        stopped = False
        def checked():
            if change == "stop":
                raise react.Stop("stopped")
            if stopped or change == "ask-stop" and asks and receipts == ["started"]:
                raise engine.Halt()
        def approve(what, chosen):
            assert not taps and not receipts
            asks.append((3, what))
            if change == "ask-gone": light[:] = 0
            if change == "ask-modal": el.parent = modal
            if change == "ask-context": page.around = lambda id: ("Authorize payment", True)
            if change == "ask-row": page.rows[3] = dict(row, el=Fake())
            if change == "ask-tab": page.still_there = lambda: False
            if change == "ask-blind": page.blind = True
            if change == "ask-frame-tab": root.visible = Fake(**vars(top))
            if change == "ask-frame-url": top.GetCurrentPropertyValue = lambda key: "https://host.test/checkout"
            if change == "ask-frame-hidden": top.CurrentIsOffscreen = True
            if change == "ask-frame-outside": top.CurrentBoundingRectangle.left = 100
            if change == "ask-frame-parent": doc.up = modal
            if change == "ask-frame-replaced": page.doc = Fake(**vars(doc))
            if change == "ask-frame-overlay": root.hit = cover
            return change != "ask-no"
        def about(owner, step, window, approved, protected):
            assert protected and approved is page.rows[3] and step == dict(do="click", id=3, careful="Confirm")
            receipts.append("started")
            return lambda done, *, attempted=True: receipts.append(done)
        nothing = lambda *a, **kw: None
        pilot = Pilot(bars=bars.Bars(), check=checked, risk=lambda *a: "Confirm" if change.startswith("ask") else None, approve=approve,
                      keeps=nothing, behind=nothing, beside=lambda *a: {}, emit=nothing, touch=nothing, landed=nothing,
                      learn=nothing, follow=nothing, host=None, guest=None, pressed=None, meant=None, steps=[], filled={},
                      unfolded="", goes_on=None, agreed=set(), waited=0, typed=None, past=Fake(count=0), served=0, approval_count=0)
        r = react.React(Fake(terppilot=pilot))
        def shot(p):
            nonlocal stopped
            if change == "ask-last-stop" and asks:
                stopped = True
            if change == "canvas-frame-late" and root.armed:
                root.hit = cover           # transparent backdrop arrived during the final picture
            return image, (0, 0)
        r.shot = shot
        r.ask = lambda *a: None
        current = [] if change.startswith("canvas") else [(kind, "Ready", box, el)]
        r.scene = lambda p: list(current)
        def refresh(*a):
            if change == "gone": light[:] = 0
            if change == "stripe": light[:, 12] = (0, 0, 255)
            if change == "replaced": current[0] = (50000, "Ready", box, Fake())
            if change == "renamed": el.CurrentName = "Buy"
            if change == "disabled": el.CurrentIsEnabled = False
            if change == "unknown": page.hits = []
            if change == "moved": el.CurrentBoundingRectangle.left += 10
            if change == "tab": page.gone = lambda: True
            if change == "navigation": doc.GetCurrentPropertyValue = lambda key: page.url + "other"
            if change == "reparent": el.parent = modal
            if change == "role": parent.CurrentAriaRole = "dialog"
            if change == "detached": el.parent = None
            if change == "popup": bubbles.append((19, modal))
            if change == "canvas-covered": current.append((50000, "Buy", box, el))
            if change == "canvas-tab": page.still_there = lambda: False
            if change == "canvas-frame-late": root.armed = True
            if change.startswith("canvas"): return True
            return False
        r.unchanged = refresh
        client = Fake(wanted=None, CompareElements=lambda a, b: a is b,
                      ControlViewWalker=Fake(GetParentElement=lambda e: el.parent if e is el else doc))
        behind, docs, probes = "-behind" in change, [], []
        if "frame" in change:
            # Page.once sees an empty browser document, then selects the richer document inside it.
            top = Fake(CurrentIsOffscreen=False, CurrentBoundingRectangle=Fake(left=0, top=0, right=350, bottom=120),
                       GetCurrentPropertyValue=lambda key: "https://host.test/", FindAllBuildCache=lambda *a: [])
            root = Fake(CurrentName="Practice", visible=top, armed=False)
            parent.up = modal.up = top
            doc.up = None if change == "frame-sibling" else parent
            top.CurrentControlType = doc.CurrentControlType = 50030
            el.up = doc
            # A host overlay need not change the child's pixels or its accessibility tree.
            cover = Fake(CurrentName="Pay", CurrentControlType=50000, up=top)
            leaf = Fake(CurrentName="", CurrentControlType=50006, up=Fake(CurrentControlType=50026, up=doc))
            canvas = change.startswith("canvas")
            root.hit = leaf if canvas else el
            if change == "canvas-frame-overlay": root.hit = cover
            if change == "canvas-frame-sibling": root.hit = Fake(CurrentControlType=50006, up=Fake(**vars(doc)))
            if change == "canvas-frame-unknown": root.hit = None
            def hit(point):
                assert (point.x, point.y) == (36, 40)
                return root.hit
            client.ElementFromPoint = hit
            first = dict(row, role="Image", label="", el=leaf) if canvas else row
            doc.FindAllBuildCache = lambda *a: [first, dict(id=4, role="Text", label="Practice", value="", selected=None, at=(0, 0, 5, 5))]
            client.showing, client.ElementFromHandle = None, lambda hwnd: root
            client.RawViewWalker = Fake(GetParentElement=lambda el: getattr(el, "up", None))
            page.known_page = Fake(layers=False, placed=True)
            page.allow, page.now, page.paints_in, page.choices, page.painted = nothing, nothing, nothing, dict, {}
            page.still_there = lambda **kw: react.pages.Page.still_there(page, **kw)
            if behind:
                # UIA hits the covering app. Only the browser's own provider
                # can verify the spot through both frames at this point.
                if not change.endswith("-no-pid"): page.at["pid"] = 101
                other = Fake(CurrentProcessId=202)
                root.hit = Fake(CurrentProcessId=303, up=top if change.endswith("-overlay") else other)
                if change.endswith("-same-pid"): root.hit.CurrentProcessId = 101
                if change.endswith("-owner-pid"): other.CurrentProcessId = 101
                if change.endswith("-unknown-pid"): root.hit.CurrentProcessId = 0
                if change.endswith("-missing-pid"): other.CurrentProcessId = 0
                client.ElementFromHandle = {3: root, 4: other}.__getitem__
                client.ElementFromIAccessible = lambda item, child: item
                docs = [top, doc]
                if change.endswith("-duplicate"): docs.append(Fake(**vars(doc)))
                if change.endswith("-substitute"): docs[1] = Fake(**vars(doc))

                def legacy(identity, role, location, parent=None, value="", label=""):
                    item = Fake(accParent=parent, accRole=lambda _: role, accLocation=lambda _: location,
                                accName=lambda _: label, accValue=lambda _: value, GetRuntimeId=lambda: (identity,))
                    item.QueryInterface = lambda interface: item
                    return item
                outer = legacy(1, 15, (0, 0, 350, 120), value="https://host.test/")
                inner = legacy(2, 15, (0, 0, 320, 80), outer, page.url)
                button = legacy(3, legacy_role, (10, 10, 300, 60), inner, label="Ready")
                if change.endswith("-behind-id"):
                    button.GetRuntimeId = lambda: (33 if asks else 3,)
                spot = (90, 28, 24, 24) if change.endswith("-outside") else (24, 28, 24, 24)
                graphic = legacy(4, 40, spot, inner if canvas else button)
                page.hits = [graphic] if canvas else [graphic, button]
                page.other = lambda candidate, hits: react.pages.Page.other(page, candidate, hits)
                if change.endswith("-covered"): graphic.accParent = legacy(5, 43, (10, 10, 300, 60), inner, label="Pay")
                def probe(x, y):
                    probes.append((x, y))
                    return None if change.endswith("-miss") else graphic
                page.guess = lambda x, y: Fake(accHitTest=probe)
        with patch.object(react.pages, "client", return_value=client), patch.object(react.pages, "depth", return_value=None), \
                patch.object(react.native, "at", return_value=4 if behind else 3), \
                patch.object(r, "behind_window", wraps=r.behind_window) as covering, \
                patch.object(react.pages, "pages_in", return_value=docs), \
                patch.object(react.pages, "bubbles", return_value=bubbles), patch.object(engine.native, "kind", return_value="Chrome"), \
                patch.object(engine.native, "press", side_effect=AssertionError("never dispatch a native click")), \
                patch.object(engine.gaming, "closed", return_value=False), patch.object(engine.handover, "above", return_value=False), \
                patch.object(engine.door, "ask", nothing), patch.object(engine.held, "let_go", nothing), patch.object(engine.java, "waits", return_value=False), \
                patch.object(engine.proof, "Press", return_value=Fake()), patch.object(engine.undo, "about", about), \
                patch.object(react.pages, "rows_of", return_value=[row]), \
                patch.object(react.pages, "showing", side_effect=lambda root, hwnd: root.visible):
            if "frame" in change:
                with patch.multiple(react.pages, fox=lambda hwnd: False, tabs=lambda hwnd: [], pages_in=lambda *a: [top, doc],
                                    rows_of=lambda rows, *a: rows, tidy=lambda rows: rows):
                    react.pages.Page.once(page)
                assert page.doc is doc and page.known_page.layers and not page.still_there()
            look = r.painted(page, "green", None)
            light[:] = (0, 255, 0)
            target, = look().values()
            try:
                if change == "ask-named":
                    r.press(row, page, dict(press="Ready"), clock())
                else:
                    r.press(target, page, dict(colour="green"), clock())
            except (react.Stop, react.Trouble, react.No, engine.Halt):
                pass
        if behind:
            early = change.endswith(("-pid", "-overlay", "-duplicate", "-substitute"))
            checks = 2 if asks else 1
            check(f"the covering window was hit and the browser checked only when safe: {change}",
                  covering.call_count == checks and probes == [(36, 40)] * (0 if early else checks), probes)
        if change in ("ask", "ask-named", "ask-frame", "ask-frame-behind"):
            check("approval kept the ordinary serializable click and Undo receipt",
                  receipts == ["started", dict(do="click", id=3, careful="Confirm")] and
                  len(pilot.steps) == 1 and json.loads(json.dumps(pilot.steps))[0]["id"] == 3, receipts)
        elif change.startswith("ask-"):
            check(f"no step or pending Undo after {change}", not pilot.steps and receipts in ([], ["started", None]), receipts)
        return taps, asks

    got = attempt("")
    check("the original 24px light is pressed, not the button centre", got == ([(36, 40)], []), got)
    got = attempt("ask")
    check("approval presses only the original light", got == ([(36, 40)], [(3, "Confirm")]), got)
    got = attempt("ask-named")
    check("a named button still uses the ordinary approved click", got == ([(160, 40)], [(3, "Confirm")]), got)
    for change in ("frame", "canvas-frame", "ask-frame", "canvas-frame-behind", "ask-frame-behind"):
        got = attempt(change)
        check(f"the same nested document accepts its exact spot: {change}", got == ([(36, 40)], [(3, "Confirm")] if change.startswith("ask") else []), got)
    check("every pressable role has a point check", set(react.SPOT_ROLES) == react.reflex.PRESSABLE | {"CheckBox"})
    for kind, role in ((50019, 37), (50007, 34), (50031, 62)):
        got = attempt("frame-behind", kind, role)
        check(f"covered {kind} keeps the same role", got == ([(36, 40)], []), got)
        got = attempt("frame-behind", kind, 43)
        check(f"an unrelated button cannot stand in for {kind}", got == ([], []), got)
    for change in ("ask-no", "ask-stop", "ask-last-stop", "ask-gone", "ask-modal", "ask-context", "ask-row", "ask-tab", "ask-blind",
                   "ask-frame-tab", "ask-frame-url", "ask-frame-hidden", "ask-frame-outside", "ask-frame-parent", "ask-frame-replaced",
                   "ask-frame-overlay", "ask-frame-behind-id"):
        got = attempt(change)
        check(f"the question cannot authorize a different spot: {change}", got == ([], [(3, "Confirm")]), got)
    got = attempt("canvas")
    check("the unchanged canvas accepts one tap on a cached reading", got == ([(36, 40)], []), got)
    for change in ("gone", "stripe", "replaced", "renamed", "disabled", "unknown", "covered", "moved", "tab", "navigation", "stop",
                   "reparent", "role", "detached", "popup", "canvas-covered", "canvas-tab", "frame-sibling",
                   "canvas-frame-overlay", "canvas-frame-sibling", "canvas-frame-unknown", "canvas-frame-late",
                   "canvas-frame-behind-miss", "canvas-frame-behind-outside", "canvas-frame-behind-overlay",
                   "canvas-frame-behind-no-pid", "canvas-frame-behind-same-pid", "canvas-frame-behind-covered",
                   "canvas-frame-behind-owner-pid", "canvas-frame-behind-unknown-pid", "canvas-frame-behind-missing-pid",
                   "canvas-frame-behind-duplicate", "canvas-frame-behind-substitute"):
        got = attempt(change)
        check(f"no press on a changed light or button: {change}", got == ([], []), got)


def standing():
    """Green ones that were there from the start. The picture is put in, so no window is looked at."""
    import react
    import numpy as np
    image = np.zeros((60, 120, 3), np.uint8); image[10:46, 10:46] = image[10:46, 70:106] = (0, 255, 0)
    image[18:38, 18:38] = (0, 0, 255); image[18:38, 78:98] = (255, 255, 255)
    # The real capture has four physical pixels per sample used for detection.
    image = image.repeat(2, axis=0).repeat(2, axis=1)
    spots = [q["spot"] for q in react.React.shapes((image, (0, 0)), "green")]
    check("a red target over the middle of a green one is left alone, white writing is fine", spots == [(175, 55)], spots)
    square = np.zeros((24, 24, 3), np.uint8)
    square[:] = (0, 0, 255)
    from unittest.mock import patch
    import strokes
    r = react.React(Fake(terppilot=Fake(check=lambda: None)))
    taps = []
    page = Fake(at=dict(window_id=3), url="https://game.test/", gone=lambda: False, still_there=lambda: True,
                doc=Fake(GetCurrentPropertyValue=lambda key: page.url), tap=lambda *xy, **kw: taps.append(xy))
    with patch.object(strokes, "picture", return_value=(square, (-30, 40))), patch.object(react.pages, "box_of", return_value=(-30, 40, -6, 64)):
        shot = r.shot(page)
    r.shot = lambda p: shot
    r.scene = lambda p: []
    r.unchanged = lambda *a: True
    r.rest = lambda *a: None
    row, = r.shapes(shot, "red")
    check("a negative-origin window maps back to the exact red pixel", row["spot"] == (-19, 51), row)
    def press():
        with patch.object(react.pages, "client", return_value=Fake(CompareElements=lambda a, b: a is b)), patch.object(react.pages, "bubbles", return_value=[]):
            r.press(row, page, dict(colour="red"), clock())
    press()
    check("the visible target accepts one tap", taps == [row["spot"]], taps)
    # This stripe is invisible at half resolution. It covers the actual tap.
    square[:, 11] = (255, 0, 0)
    check("a narrow different colour under the tap disqualifies the patch", not list(r.shapes(shot, "red")))
    def stayed():
        try: press()
        except react.Stop: return len(taps) == 1
        return False
    check("a stripe appearing after detection also prevents the tap", stayed(), taps)
    square[:] = (255, 255, 255)
    check("a vanished target is not white writing", stayed(), taps)
    # The target moved twelve pixels. Half its colour remains in the old
    # box, but the intended tap would now land on the dark background.
    moved = np.zeros((24, 36, 3), np.uint8)
    moved[:, 12:] = (0, 0, 255)
    shot = moved, (-30, 40)
    check("partial overlap cannot authorize a tap on empty space", stayed(), taps)
    square[:] = (0, 0, 255)
    square[8:16, 8:16] = (255, 255, 255)
    shot = square, (-30, 40)
    check("a neutral hole opening at the chosen pixel stops the tap", stayed(), taps)
    row, = r.shapes(shot, "red")
    before = len(taps)
    press()
    check("white lettering leaves a point on the red part", taps[before:] == [row["aim"]] and r.pixel(shot, row["aim"], "red"), taps)
    import cv2
    ring = np.zeros((80, 80, 3), np.uint8)
    shot = ring, (-30, 40)
    with patch.object(react.pages, "depth", return_value=None):
        look = r.painted(page, "red", None)
        cv2.circle(ring, (40, 40), 32, (0, 0, 255), 14)
        painted, = look().values()
    found, = r.shapes(shot, "red")
    for row in (painted, found):
        before = len(taps)
        press()
        check("an empty ring centre is never the touch point", taps[before:] == [row["aim"]] and r.pixel(shot, row["aim"], "red"), taps)
    x, y = row["aim"]
    r.scene = lambda p: [(50000, "Elsewhere", (x - 1, y - 1, x + 1, y + 1), object())]
    before = len(taps)
    try:
        press()
    except react.Stop:
        pass
    check("ink over a different button cannot retarget the tap", len(taps) == before, taps)
    r.scene = lambda p: []
    ring[y - 40, x + 30] = 0
    try:
        press()
    except react.Stop:
        pass
    check("if the chosen ink goes away, the tap never relocates", len(taps) == before, taps)
    def waited(times=None):
        # The second appearance is later than the quiet period, but in time.
        at, outcomes = [100.], []
        ticks = Fake(perf_counter=lambda: at[0], sleep=lambda dt: at.__setitem__(0, at[0] + max(.05, dt)))
        game = react.React(Fake(terppilot=Fake(check=lambda: None), push=lambda **k: None))
        game.together = lambda p: False
        game.where = lambda p: "game.test"
        game.eye = lambda *a: lambda: {1: {}} if at[0] < 101 else {2: {}} if at[0] > 107 else {}
        game.press = lambda *a: outcomes.append(round(at[0], 1))
        with patch.object(react, "time", ticks), patch.object(react.changes, "mark", lambda h: None):
            game.watch(dict(press="target", each="moves", all=True, times=times), page, 10)
        return outcomes
    late = waited(2)
    check("a requested second target can arrive after six seconds of quiet", len(late) == 2 and late[-1] >= 107, late)
    check("an open-ended group still ends after quiet", waited() == [100.])
    check("an explicit count of one stops after one", waited(1) == [100.])
    q = lambda x, wide=60: dict(spot=(x + wide // 2, 130), at=(x, 100, x + wide, 100 + wide)); was = react.pages.depth, react.QUIET, react.EACH; react.pages.depth = lambda doc: 0; react.QUIET = .2
    def game(green, others=dict(red=[q(200), q(400)]), later=(), most=.8, **more):
        """What he hears, how long it took, and what was pressed. later: green ones that come up after a moment."""
        r, pressed, begun = react.React(Fake(terppilot=Fake(check=lambda: None), push=lambda **k: None)), [], clock(); r.shot = lambda page: 0; r.together = lambda page: False; r.where = lambda page: "x.test"
        r.shapes = lambda shot, colour: list(others.get(colour, ())) if colour != "green" else green + (list(later) if clock() - begun > .1 else []); r.press = lambda row, *a: pressed.append(row["spot"][0])
        said = r.watch(dict(do="react", colour="green", each=True, all=True, **more), Fake(at=dict(window_id=0), url="https://x.test/", doc=0, gone=lambda: False), most); return said, clock() - begun, pressed
    try:
        two = [q(100), q(300)]; said, took, pressed = game(two); check("they stand there the whole time: he hears so soon, and how to have them pressed", not pressed and took < .7 and "were there already" in said and "not the red ones" in said and "did not come up" not in said, (said, round(took, 1)))
        said = game(two, dict(blue=[q(200)]))[0]; check("it names a colour that is there", "not the blue ones" in said, said); said = game(two, {})[0]; check("and none if there is none", "were there already" in said and "Say" not in said, said)
        said, took, pressed = game(two, but="red"); check("beside red ones they are pressed", pressed == [130, 330] and "2 times" in said, said)
        said, took, pressed = game(two, new=True); check("when they appear: it waits all the time for new ones", took >= .8 and not pressed, (said, round(took, 1)))
        said, took, pressed = game(two, later=[q(500)]); check("a new one comes: that one is pressed, and not the two", pressed == [530] and "1 time " in said, (said, pressed))
        said, took, pressed = game([q(100)]); check("one alone can be a logo: it goes on waiting", took >= .8 and "did not come up" in said, (said, round(took, 1)))
    finally: react.pages.depth, react.QUIET, react.EACH = was


def board():
    import react
    G = lambda *r: tuple(map(tuple, r)); Z = (0, 0, 0, 0)
    check("rows join once", react.slid((2, 2, 2, 2)) == (4, 4, 0, 0) and react.slid((4, 2, 2, 0)) == (4, 4, 0, 0) and react.slid((0, 2, 0, 2)) == (4, 0, 0, 0) and react.slid((2, 4, 8, 2)) == (2, 4, 8, 2))
    g = G((2, 0, 0, 2), Z, Z, (0, 0, 4, 0)); check("all four ways", react.WAYS["left"](g)[0] == (4, 0, 0, 0) and react.WAYS["right"](g)[0] == (0, 0, 0, 4) and react.WAYS["up"](g)[0] == (2, 0, 4, 2) and react.WAYS["down"](g)[3] == (2, 0, 4, 2))
    check("over is over", react.best(G((2, 4, 2, 4), (4, 2, 4, 2), (2, 4, 2, 4), (4, 2, 4, 2))) is None)
    reached = []
    for seed in range(5):
        r = random.Random(seed); g = G(Z, Z, Z, Z)
        def deal(g):
            y, x = r.choice([(y, x) for y in range(4) for x in range(4) if not g[y][x]]); n = 2 if r.random() < .9 else 4
            return tuple(tuple(n if (a, b) == (y, x) else v for b, v in enumerate(q)) for a, q in enumerate(g))
        g = deal(deal(g))
        while max(map(max, g)) < 1024 and (way := react.best(g)): g = deal(react.WAYS[way](g))
        reached.append(max(map(max, g)))
    check("five games by the rules alone reach 1024", min(reached) == 1024, reached)
    spot = lambda x, y, n=2: (300.0 + 122 * x, 400.0 + 122 * y, n); shots = [[spot(0, 0), spot(2, 1), spot(3, 3), (640.0, 180.0, 4)], [spot(1, 2), spot(0, 3), spot(3, 0), (644.0, 180.0, 8)], [spot(2, 2), spot(1, 1), spot(0, 1)]]
    at = react.lattice(shots); check("the fields are found, and the score is none of them", at and max(abs(a - b) for a, b in zip(at, (300, 400, 122))) < 4, at)


def how_long():
    """"Even in 20 minutes" is how long it may take, "in 20 minutes" is when. What is not about a button still to come is left to the rest of the program."""
    import react
    web = Fake(tap=1, app="chrome.exe", title="Studio", url="https://studio.test/"); r = react.React(Fake()); quick = lambda t: r.quick(t, web)
    G, loose = dict(press="generate"), lambda s: {"for": s, "about": True}
    want = {
        "Press the generate button when it becomes active, even in 20 minutes.": G | loose(1200), "press the generate button when it becomes active, even after 20 minutes": G | loose(1200), "Press the generate button when it becomes active, even if it takes 20 minutes": G | loose(1200),
        "press the generate button when it becomes active, even if it's 20 minutes from now": G | loose(1200), "Could you please press the Generate button when it becomes active, even in twenty minutes?": G | loose(1200), "press Generate as soon as it's enabled, even in an hour and a half": G | loose(5400),
        "press the generate button when it becomes active, it may take 20 minutes": G | loose(1200), "when it becomes active, press the generate button, even in half an hour": G | loose(1800), "keep waiting until the generate button is active and press it, even in 20 minutes": G | loose(1200),
        "press the generate button when it becomes active, even in an hour and 10 minutes": G | loose(4200), "click it when it turns green, even in 20 minutes": dict(colour="green") | loose(1200), "press start when it says go, even in 20 minutes": dict(press="start", says="go") | loose(1200),
        "press the generate button when it becomes active within 20 minutes": G | {"for": 1200}, "press the generate button within 20 minutes when it becomes active": G | {"for": 1200}, "press the generate button when it becomes active within the next hour": G | {"for": 3600}, "press the generate button when it becomes active for up to 20 minutes": G | {"for": 1200},
        "press the generate button when it becomes active, for 20 minutes": G | {"for": 1200}, "press the generate button when it becomes active, 25 minutes at most": G | {"for": 1500}, "press the generate button when it becomes active and give up after 40 minutes": G | {"for": 2400}, "press the generate button when it becomes active, wait up to an hour": G | {"for": 3600},
        "in the next 20 minutes, press generate when it becomes active": G | {"for": 1200}, "wait up to 20 minutes for the generate button to become active and press it": G | {"for": 1200}, "if the generate button becomes active within 20 minutes, press it": G | {"for": 1200}, "press start when it says go within 20 minutes": dict(press="start", says="go") | {"for": 1200},
        "press next whenever it appears within the next hour": dict(press="next", each=True) | {"for": 3600}, "press the generate button when it becomes active, no matter how long it takes": G | {"for": 7200}, "press the generate button when it becomes active, even if it takes a while": G | {"for": 7200}, "press the generate button when it becomes active until I say stop": G | {"for": 7200},
        "press the generate button in 20 minutes": G | {"after": 1200, "for": 10}, "in 20 minutes press the generate button": G | {"after": 1200, "for": 10}, "press the generate button 20 minutes from now": G | {"after": 1200, "for": 10}, "wait 20 minutes and then press the generate button": G | {"after": 1200, "for": 10},
        "press the generate button when it becomes active in 20 minutes": G | {"after": 1200}, "press the generate button in 20 minutes when it becomes active": G | {"after": 1200},
        "when it becomes active, press the generate button": G, "wait for the generate button to become active and press it": G, "wait until the generate button is active, then click it": G, "wait until it's enabled and press the generate button": G, "keep an eye on the generate button and press it when it becomes active": G,
        "press generate once it's no longer greyed out": G, "press generate when it isn't disabled anymore": G, "press generate when it stops being grayed out": G, "press generate when it's clickable again": G, "press generate as soon as you can click it": G, "when the generate button isn't greyed out anymore, press it": G,
        "press remind me in 5 minutes when it appears": dict(press="remind me in 5 minutes"), "press start when it says starts in 5 minutes": dict(press="start", says="starts in 5 minutes")}
    for t, w in want.items(): check(f"understood: {t}", quick(t) == dict(w, do="react"), quick(t))
    no = """tell me in 20 minutes|remind me in 20 minutes to press the generate button|set a timer for 20 minutes|wait 20 minutes|wait for the generate button to become active|tell me when the generate button becomes active|tell me when the generate button becomes active, even in 20 minutes
let me know when generate is enabled within the next hour|what happens when I press the generate button|why is the generate button greyed out|the generate button becomes active in 20 minutes|the generate button is active|is the generate button active|will the generate button be active in 20 minutes|when does the generate button become active
press generate|press the generate button|press the generate button now|press the generate button as soon as possible|press the generate button as soon as you can|press play in 20 minutes|press pause in five minutes|press enter in 20 minutes|press enter when it becomes active, even in 20 minutes|press escape within 20 minutes|press the space bar in 10 seconds
press it in 20 minutes|press it when it becomes active, even in 20 minutes|press that within 20 minutes|press something in 20 minutes|press the button in 20 minutes|press the button when it becomes active, even in 20 minutes|in 20 minutes|even in 20 minutes|within 20 minutes|no matter how long it takes
don't press the generate button in 20 minutes|don't press the generate button until it's active|never press the generate button when it becomes active|do not press the generate button when it becomes active, even in 20 minutes|don't wait for the generate button to become active|stop waiting for the generate button|stop waiting|cancel that
press the generate button in 20 minutes and close the tab|press the generate button when it becomes active, even in 20 minutes, and then close the tab|wait for the generate button to become active, press it and send Sam a message|wait until the upload is done and press send|wait until the upload button is active and press send|when the upload is done, press the publish button
press the generate button in 3 hours|press the generate button tomorrow|press the generate button at five|press the generate button every 20 minutes|press the generate button 20 times|press the generate button for 20 minutes|press the generate button in a few minutes|press the generate button when it becomes active in a few minutes
when it's ready press play|when it's ready press the download button|when it's live press send|when it opens press the buy button|if generate is active press it|if it takes 20 minutes press the generate button|in 20 minutes open the shop|within the next hour send Sam a message|open the shop within 20 minutes|go to sleep in 20 minutes
hold the generate button for 20 minutes|write press the generate button in 20 minutes|say press generate when it becomes active, even in 20 minutes|search for how to press the generate button when it becomes active|play the video for 20 minutes|skip ahead 20 minutes|mute the tab for the next 20 minutes|the video takes 20 minutes|turn the PC off in 20 minutes|shut down within the hour
press the generate button when the timer says it, even in 20 minutes|press the generate button when Sam becomes active|press the generate button when the video is over, even in 20 minutes|press the red button in 20 minutes|push my changes in 20 minutes|push my changes when it's active, even in 20 minutes|hit me up in 20 minutes|hit me up when it becomes active, even in 20 minutes""".replace("\n", "|").split("|")
    check("there are enough of those that must not match", len(set(no)) >= 60, len(set(no)))
    for t in no: check(f"left alone: {t}", quick(t) is None, quick(t))
    begun = clock()
    for t in no[:40]: react.meant(t)
    check("that costs what he says next no time", clock() - begun < .2, f"{1000 * (clock() - begun):.0f} ms for 40")


def long_waits():
    """Twenty minutes and two hours by a made-up clock. Every way a wait can end, and what must not end it."""
    import react
    from unittest.mock import patch

    class Shown(react.pages.Page):
        def __init__(self): self.at, self.body, self.rows, self.title, self.app, self.fox = dict(window_id=3, pid=1), [], {}, "Studio", "chrome.exe", False
        fox = False
        def gone(self): self.doc.GetCurrentPropertyValue(0); return self.away
        def sleeping(self, hwnd): return self.under
        def steady(self):
            if self.closed: raise react.Stop("there is no such window")
            self.url = self.next or self.url; self.doc = document(self); return self

    def document(page):
        def value(_):
            if page.dead: raise ValueError("gone")
            return page.url
        page.dead = False; return Fake(GetCurrentPropertyValue=value)

    def button(id=1, enabled=False, label="Generate", inside=(), role="Button"): return dict(id=id, role=role, label=label, enabled=enabled, at=(0, 100 * id, 90, 100 * id + 30), value="", el=[((id, n), 50026, name, role_, "", None) for n, (name, role_) in enumerate(inside)])

    def run(step, *events, rows=None, locked=False, whole=False):
        """events: (second, what happens then). Gives what he hears or why it ended, when that was, and when it was pressed."""
        now, todo, pressed, page, state = [1000.0], sorted(events, key=lambda e: e[0]), [], Shown(), Fake(locked=locked, halt=False, looks=0, lit=False, drawn=[], may=[])
        page.away, page.under, page.closed, page.next, page.url = False, False, False, None, "https://studio.test/make?id=7"; page.doc = document(page)
        page.shown = [button()] if rows is None else rows
        def sleep(s):
            now[0] += max(.02, s)
            while todo and now[0] - 1000 >= todo[0][0]: todo.pop(0)[1](page, state)
        def halted():
            if state.halt: raise react.Stop("stopped")
        jobs = Fake(queue=[]); state.jobs = jobs.queue
        r = react.React(Fake(terppilot=Fake(check=halted, touch=lambda *a, **k: None, guest=None), push=lambda **k: None, log=lambda *a, **k: None, s=Fake(going=None, jobs=jobs))); state.r = r
        def find(*_):
            def rows():
                state.looks += 1
                if not page.under or state.lit: state.drawn = page.shown        # covered: a browser goes on telling what it drew last
                return [dict(x) for x in state.drawn]
            return rows
        r.finder, r.together, r.parents = find, lambda p: False, lambda p, el, outer=None: el
        r.may, r.stakes, r.changed = lambda p: state.may.append(now[0] - 1000), lambda p: None, lambda *a: True
        r.press = lambda row, *a: pressed.append((round(now[0] - 1000), row["id"]))
        ticks = Fake(perf_counter=lambda: now[0], time=lambda: now[0] + 1.8e9, sleep=sleep)
        nothing = lambda *a, **k: None
        @react.contextlib.contextmanager
        def lit(): state.lit = True; yield; state.lit = False
        with patch.object(react, "time", ticks), patch.object(react.changes, "mark", nothing), patch.object(react.native, "locked", lambda: state.locked), patch.object(react.held, "let_go", nothing), \
                patch.object(react.native, "lit", lit), patch.object(react.pages.u, "IsWindow", lambda h: not page.closed), patch.object(react, "awake", lambda *_: react.contextlib.nullcontext()):
            try: said = r.serve(step, page)
            except (react.Trouble, react.Stop) as e: said = str(e)
        return Fake(said=said, end=now[0] - 1000, pressed=pressed, looks=state.looks, state=state, r=r)

    def be(quiet=False, **k):
        """The page changes, and Windows says so, unless other windows cover it."""
        def change(page, state):
            [setattr(page, a, b) for a, b in k.items()]
            if not quiet: react.changes.count[3] = react.changes.count.get(3, 0) + 1
        return change
    does = lambda **k: lambda page, state: [setattr(state, a, b) for a, b in k.items()]
    ready = be(shown=[button(enabled=True)]); G = dict(do="react", press="generate"); even = G | {"for": 1200, "about": True}

    got = run(even, (720, ready)); check("it becomes active after 12 minutes: pressed once, then", got.pressed == [(720, 1)] and got.said == "Pressed Generate.", vars(got) | dict(state=0))
    check("  and for 12 minutes it hardly looked", got.looks < 1000, got.looks)
    got = run(even, (1230, ready)); check("even in 20 minutes: half a minute later still counts", got.pressed == [(1230, 1)], got.pressed)
    got = run(G | {"for": 1200}, (1230, ready)); check("within 20 minutes: half a minute later does not, and he hears that it is there", "is there, but" in got.said and not got.pressed and 1200 <= got.end < 1202 and "20 minutes" in got.said, (got.said, got.end))
    got = run(G, (290, ready)); check("no time given: five minutes", got.pressed == [(290, 1)]); got = run(G, (310, ready)); check("  and not longer, and he hears how to have more", not got.pressed and "even in an hour" in got.said, got.said)
    got = run(G | {"for": 7200}, (7100, ready)); check("two hours can be waited for", got.pressed == [(7100, 1)], got.pressed)
    got = run(G | {"for": 86400}, (7300, ready)); check("nothing waits longer, and that is said", not got.pressed and got.end < 7203 and "longest I wait" in got.said, (got.said, got.end))

    now = [button(enabled=True)]
    got = run(G | {"after": 1200, "for": 10}, rows=now); check("in 20 minutes: not before, though it could be pressed all the time", got.pressed == [(1200, 1)], got.pressed)
    got = run(G | {"after": 1200, "for": 10}); check("in 20 minutes, and it cannot be pressed then: over soon", not got.pressed and 1210 <= got.end < 1212, (got.said, got.end))
    got = run(G | {"after": 1200}, (300, ready)); check("when it becomes active in 20 minutes: early is not pressed early", got.pressed == [(1200, 1)], got.pressed)
    got = run(G | {"after": 1200}, (1300, ready)); check("  and a little late is", got.pressed == [(1300, 1)], got.pressed)
    got = run(G | {"after": 9000}, rows=now); check("a delay beyond two hours is for a schedule", not got.pressed and got.end < 1 and "schedule" in got.said, got.said)

    for name, step in (("while it waits", even), ("before its time", G | {"after": 1200})):
        for what, event, words_ in (("stop", does(halt=True), "stopped"), ("he locks the PC", does(locked=True), "locked"), ("the window is closed", be(closed=True, dead=True), "window was closed"), ("he goes to another page there", be(url="https://studio.test/account"), "another page"),
                                    ("the same page about something else", be(url="https://studio.test/make?id=8"), "another page"), ("the page loads another one", be(dead=True, next="https://studio.test/login"), "another page"), ("another site", be(dead=True, next="https://shop.test/make?id=7"), "another page"),
                                    ("he asks for something else", lambda p, s: s.jobs.append((0, "open the news", [], None)), "something else")):
            got = run(step, (500, event), (720, ready)); check(f"{what} {name}: over within seconds, nothing pressed", not got.pressed and 500 <= got.end < 506 and words_ in got.said, (got.said, got.end, got.pressed))
    got = run(G | {"after": 1200}, (500, be(closed=True)), (720, ready)); check("the window is closed before its time and its page still answers: over", not got.pressed and got.end < 502 and "window was closed" in got.said, (got.said, got.end))
    got = run(even, (719.9, does(locked=True)), (719.95, ready)); check("locked in the same moment: not pressed", not got.pressed and "locked" in got.said, (got.said, got.pressed))
    got = run(even, (719.9, be(url="https://studio.test/account")), (719.95, ready)); check("another page in the same moment: not pressed", not got.pressed and "another page" in got.said, (got.said, got.pressed))
    got = run(even, (720, ready), locked=True); check("asked for while it is locked, as from his phone: it goes on", got.pressed == [(720, 1)], got.said)
    got = run(even, (500, be(url="https://studio.test/make?id=7#help")), (720, ready)); check("a place on the same page is the same page", got.pressed == [(720, 1)], got.said)
    got = run(even, (500, be(dead=True)), (720, be(shown=[button(9, True)]))); check("the page loaded itself anew: the button in the same place is the same", got.pressed == [(720, 9)], (got.said, got.pressed))
    got = run(even, (100, be(away=True)), (300, ready), (900, be(away=False))); check("another tab is in front: nothing there, and pressed when he is back", len(got.pressed) == 1 and 900 <= got.pressed[0][0] < 903, (got.said, got.pressed))
    check("whether anything may be pressed here is asked again before that", 719 < run(even, (720, ready)).state.may[-1] < 721)
    for name, step in (("while it waits", even), ("before its time", G | {"after": 1200})): got = run(step, (100, be(away=True)), (300, be(dead=True, shown=now, away=False))); check(f"its tab is closed behind another one {name}: over, though that has the same address", not got.pressed and got.end < 306 and "closed" in got.said, (got.said, got.end))

    got = run(even, (720, be(shown=[button(), button(2, True)]))); check("a second Generate comes up beside the first: not pressed", not got.pressed and "another button" in got.said, (got.said, got.pressed))
    got = run(even, (720, be(shown=[button(2, True, inside=[("Pay", "dialog")])]))); check("one in a dialog in its place: not pressed", not got.pressed and "another button" in got.said, (got.said, got.pressed))
    got = run(even, (720, be(shown=[button(2, True, "Generate video")]))); check("one with another name in its place: not pressed", not got.pressed and "another button" in got.said, (got.said, got.pressed))
    got = run(even, (720, be(shown=[button(2, True, role="Hyperlink")]))); check("a link instead of the button: not pressed", not got.pressed and "another button" in got.said, (got.said, got.pressed))
    got = run(even, (720, be(shown=[button(2, True)]))); check("the page built the same one anew: pressed", got.pressed == [(720, 2)], (got.said, got.pressed))
    got = run(even, (720, be(shown=now)), rows=[]); check("it was not there at all when he asked: pressed when it comes", got.pressed == [(720, 1)], (got.said, got.pressed))

    told = []; ask = lambda page, state: told.append(state.r.waiting())
    got = run(even, (300, ask), (400, be(away=True)), (410, ask), (420, be(away=False)), (720, ready)); check("he can ask what it waits for, and it goes on", len(told) == 2 and "generate" in told[0] and "can be pressed" in told[0] and "until" in told[0] and "Stop" in told[0] and "not showing" in told[1] and "not showing" not in told[0] and got.pressed == [(720, 1)], told)
    check("afterwards it waits for nothing", got.r.waiting() is None and react.React(Fake()).waiting() is None)
    told.clear(); run(G | {"after": 1200, "for": 10}, (300, ask), rows=now); check("  and before its time he hears when", "if it can be pressed then" in told[0], told)

    got = run(even, (1, be(under=True)), (720, be(quiet=True, shown=now)))
    check("covered by another window: pressed all the same", got.pressed and 720 <= got.pressed[0][0] < 727, got.pressed)


class Brain:
    """Writes what the test gave it, and counts how often it was asked."""
    long, name, short, slow, asking, sees = 10 ** 9, "script", False, False, False, False
    def __init__(self): self.lines, self.asked = [], []
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); say = self.lines.pop(0) if self.lines else [dict(do="fail", say="nothing left")]
        on_text("".join(json.dumps(x) + "\n" for x in say)); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False
    def kill(self): pass
    close = kill


def whole(only):
    import app, parts, pages as lab, page as P
    from hands import Hands
    home = Path(tempfile.mkdtemp(prefix="react-", dir=os.environ.get("TERPPILOT_OUT") or None)); parts.NOW = parts.read("none")
    parts.NOW["voice"]["use"], parts.NOW["ears"]["use"] = "none", "off"; parts.NOW["addons"].update(use=["surf", "habits", "react"])
    brain, seen = Brain(), []; app.Session.new_brain = lambda self, *a, **k: brain
    app.Session.new_thinker = lambda self, *a, **k: Brain(); app.Session.warm_search = lambda self: None
    h = Hands("react"); site = lab.Site(h)
    s = app.Session(lambda **m: seen.append(dict(m, at=clock())), {site.pid}, home / "calls"); s.desktop.front = site.hwnd; s.desktop.watching = False
    js = site.js; did = lambda: js("did"); mouse = lambda: (lambda p: (P.u.GetCursorPos(P.c.byref(p)), (p.x, p.y))[1])(P.w.POINT())
    cards = lambda: [m for m in seen if m["t"] == "hold"]

    def ask(text, *lines, wait=700):
        brain.lines, box = [list(x) for x in lines], []; brain.asked.clear(); seen.clear(); t = threading.Thread(target=lambda: box.append(s.errand(text, wait)), daemon=True); t.start()
        return lambda wait=20: (t.join(wait), box[0] if box else None)[1]
    def shows(what, **k): site.show(f"moment.html?how={what}" + "".join(f"&{a}={b}" for a, b in k.items()))
    waits = lambda: until(lambda: any(m["t"] == "step" and "Waiting" in m["text"] for m in seen), 8)
    def moment(what, text, name, wait=.6):
        """He asks, the page changes a moment later. Gives ms from the change to the press."""
        shows(what, hold=1); r = ask(text); waits(); time.sleep(wait + random.random() * .3); js("go()"); r = r(10); got = did()
        return got[0][1] if r and r["status"] == "done" and len(got) == 1 and got[0][0] == name and got[0][2] and not brain.asked else (r and r["say"], got, len(brain.asked))

    def middle(what, got):
        ok = all(isinstance(x, (int, float)) for x in got)
        check(f"{what}: pressed once each time, without the model", ok, f"{statistics.median(got):.0f} ms after the change in the middle of {len(got)}, {min(got):.0f} to {max(got):.0f}" if ok else got)

    def once():
        for what, text, name in (("appears", "Press Claim the moment it appears", "Claim"), ("enabled", "Click Start as soon as it's enabled", "Start"), ("says", "Click it the moment it says click", "Wait for it"),
                                 ("ready", "Press Start when it says go", "Start"), ("light", "Press Go when the light turns green", "Go"), ("light", "Click it when it turns green", "light"), ("says", "Click it when it turns green", "Wait for it")):
            middle(text, [moment(what, text, name) for _ in range(9)])
        r = ask("Press Claim the moment it appears", wait=30); r = r(4); check("nothing comes: it goes on waiting", r is None); s.stop()

    def today():
        """What there was before: a watcher whose follow-up is a request. The time the model needs to write it is not in here."""
        got = []
        for _ in range(5):
            shows("appears", hold=1); r = ask("Tell me when Claim is there and press it", [dict(do="habit", act="watch", what="Claim is there", shows="Claim", then="press Claim"), dict(do="done", say="I will.")])(20)
            time.sleep(1.5); js("go()"); until(did, 12); got.append(did()[0][1] if did() else None)
            s.errand("stop watching", 20)
        print("with a watcher, as before, ms from the change to the press:", got)

    def safe():
        yes, was = [False], s.approve; asked = []
        s.terppilot.approve = lambda what, chosen="", **k: asked.append((what, did())) or yes[0]
        try:
            shows("buy", hold=1); r = ask("Press Buy now the moment it appears"); waits(); js("go()"); r = r(15); check("Buy now asks first, at that moment, and a no leaves it", asked == [("Buy now", [])] and did() == [] and r["status"] == "declined", (asked, did(), r))
            yes[0] = True; asked.clear(); shows("buy", hold=1); r = ask("Press Buy now the moment it appears"); waits(); js("go()"); r = r(15); check("a yes presses it once", len(asked) == 1 and [d[0] for d in did()] == ["Buy now"] and r["status"] == "done", (asked, did(), r))
            asked.clear(); shows("ok", hold=1); yes[0] = False; r = ask("Press OK the moment it appears"); waits(); js("go()"); r = r(15); check("OK under \"Delete all 40 photos?\" asks", len(asked) == 1 and "Delete all" in asked[0][0] and did() == [], (asked, did(), r))
        finally: s.terppilot.approve = was
        yes[0] = False; asked.clear(); s.terppilot.approve = lambda what, chosen="", **k: asked.append((what, did())) or yes[0]
        try: shows("grant", hold=1); r = ask("Press Next the moment it appears"); waits(); js("go()"); r = r(15); check("Next that comes up with \"wants access to your mail\" asks", len(asked) == 1 and did() == [] and r["status"] == "declined", (asked, did(), r))
        finally: s.terppilot.approve = was
        shows("deadtick", hold=1); r = ask("Press Claim the moment it appears"); waits(); time.sleep(1); js("go()"); r = r(10); check("also when the page had changed while it waited", r and "nothing on the page changed" in r["say"], r)
        shows("swap", hold=1); r = ask("Press Start as soon as it's enabled"); waits(); js("go()"); check("Start that became Delete everything is not pressed", r(2) is None and did() == [], did()); s.stop(); r()
        shows("under", hold=1); r = ask("Press Claim the moment it appears"); waits(); js("go()"); r = r(10); check("something lies over it: not pressed, and he hears why", did() == [] and r and "lies over" in r["say"], (did(), r))
        shows("two", hold=1); r = ask("Press Claim the moment it appears"); waits(); js("go()"); r = r(10); check("two of them: neither, and he is asked which", did() == [] and r and "2 called" in r["say"], (did(), r))
        shows("dead", hold=1); r = ask("Press Claim the moment it appears"); waits(); js("go()"); r = r(10); check("a press that does nothing is told as that", r and "nothing on the page changed" in r["say"], r)
        shows("appears", hold=1); r = ask("Press Claim the moment it appears"); waits(); other = lab.lc.api("/json/new?" + lab.AT + "note.html", "PUT")["id"]; time.sleep(1); js("go()"); time.sleep(1.5)
        check("another tab is in front: nothing is pressed there", r(0) is None and did() == [] and lab.lc.pages(), did()); lab.lc.urllib.request.urlopen(f"http://127.0.0.1:{lab.lc.PORT}/json/close/{other}", timeout=5).read(); r = r(10); check("back on the page it is pressed", [d[0] for d in did()] == ["Claim"] and r and r["status"] == "done", (did(), r))
        shows("counts", hold=1); r = ask("Press Start when it says go"); waits(); time.sleep(1.5); early = did(); js("go()"); r = r(10); check("\"Go in 9, 8, 7\" is not go yet, and \"Go!\" is", early == [] and [d[0] for d in did()] == ["Start"] and r and r["status"] == "done", (early, did(), r))
        shows("german", hold=1); r = ask("Press Schlie\u00dfen the moment it appears"); waits(); js("go()"); r = r(10); check("a name with an \u00df in it is found", [d[0] for d in did()] == ["Schlie\u00dfen"], (did(), r))
        got = []
        for _ in range(20): shows("below", hold=1); r = ask("Click it when it turns green"); waits(); time.sleep(.3 + random.random() * .2); js("go()"); got.append(r(1.2) is None and did() == []); s.stop(); r()
        check("something green that only came into view did not turn green, twenty times", all(got), got)
        shows("cycle", hold=1); r = ask("Click it when it turns green"); waits(); time.sleep(.4); js("go()"); r = r(10); check("green at first, then red, then green: pressed at the second green", [d[0] for d in did()] == ["light"] and did()[0][1] > 0, (did(), r))
        shows("bad", hold=1); r = ask("Click it when it turns green"); waits(); time.sleep(.4); js("go()"); r = r(10); check("a green field that says Delete account is not pressed", did() == [] and r and "Delete account" in r["say"], (did(), r))
        shows("appears", hold=1); r = ask("Press Claim the moment it appears"); waits(); js("location.reload()"); until(lambda: js("document.readyState") == "complete" and js("typeof go") == "function"); time.sleep(.5); js("go()"); r = r(10); check("the page was loaded anew: it goes on there", [d[0] for d in did()] == ["Claim"], (did(), r))
        shows("appears", hold=1); r = ask("Press Claim the moment it appears"); waits(); js(f"location.href='{lab.AT.replace('127.0.0.1', 'localhost')}moment.html?how=appears&after=100'"); r = r(12); check("another site: over", r and "another page is showing" in r["say"] and did() == [], (r, did()))

    def each():
        shows("target"); at = mouse(); fore = P.u.GetForegroundWindow(); t = clock(); r = ask("Hit the target every time it shows up for ten seconds")(30); took = clock() - t; got = did(); ms = [d[1] for d in got if d[1] > 0]
        check("the target, wherever it comes up, for ten seconds and no longer", r["status"] == "done" and len(got) > 10 and all(d[2] for d in got) and 9.5 < took < 12.5 and f"{len(got)} times" in r["say"] and js("n") == 0, (r["say"], f"{took:.1f} s"))
        print(f"  {len(got)} presses, {statistics.median(ms):.0f} ms after the change in the middle, {max(ms):.0f} at most, missed: {js('n')}"); check("his mouse and the window in front stay as they are", mouse() == at and P.u.GetForegroundWindow() == fore)
        shows("stays"); r = ask("Press Like every time it appears for four seconds")(20); check("one that only stays there is pressed once", len(did()) == 1, did())
        shows("stays", slides=1, hold=1); r = ask("Press Like every time it appears for four seconds"); waits(); js("go()"); r = r(20); check("also when it slides to another place", len(did()) == 1, did())

    def groups():
        shows("logo", hold=1); r = ask("Press the green ones, not the red ones"); waits(); time.sleep(.5); js("go()"); r = r(20)
        check("the green ones without a name, not the green logo that was there, not the red ones, and over when no more come", [d[0] for d in did()] == ["green", "green"] and r and "2 times" in r["say"], (did(), r and r["say"]))
        shows("numbers", hold=1); r = ask("Press the odd numbers"); waits(); js("go()"); r = r(20); check("the odd ones once each, and not the score", sorted(d[0] for d in did()) == ["3", "7"] and r and "2 times" in r["say"], (did(), r and r["say"]))
        shows("numbers", hold=1, bets=1); r = ask("Press the odd numbers")(10); check("numbers on a page with bets: nothing", did() == [] and "bets" in r["say"], r["say"])
        asked, was = [], s.approve; s.terppilot.approve = lambda what, chosen="", **k: asked.append((what, did())) or False
        try: shows("turns", hold=1); r = ask("Press OK every time it appears for ten seconds"); waits(); js("go()"); r = r(20); check("the second OK stands under \"Delete all 40 photos?\": that one asks, although the first did not", [d[0] for d in did()] == ["OK", "asked"] and len(asked) == 1 and "Delete all" in asked[0][0], (asked, did(), r))
        finally: s.terppilot.approve = was
        tabs = len(lab.lc.pages()); shows("above", hold=1); r = ask("Press Claim the moment it appears"); waits(); js("go()"); r = r(10); check("one above the part that shows: brought in and pressed, and nothing at the tabs of the browser", [d[0] for d in did()] == ["Claim"] and len(lab.lc.pages()) == tabs, (did(), r and r["say"]))
        shows("round", hold=1); r = ask("Press Buy every time it moves for four seconds"); waits(); js("go()"); r = r(12); check("something round comes up, and he named Buy: not pressed", did() == [] and r, (did(), r and r["say"]))
        shows("sheet", hold=1); r = ask("Press Claim every time it appears for eight seconds"); waits(); js("go()"); r = r(20); check("a sheet without a word lies over the second one: not pressed", [d[0] for d in did()] == ["Claim"], (did(), r and r["say"]))

    def window():
        """A normal window with normal buttons. It writes down what was pressed."""
        import subprocess, native
        out = home / "window.txt"; script = home / "window.ps1"
        script.write_text("""param($Out, $Name, $Go)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing; Add-Type -ReferencedAssemblies System.Windows.Forms, System.Windows.Forms.Primitives, System.ComponentModel.Primitives, System.Runtime -TypeDefinition 'public class Quiet : System.Windows.Forms.Form { protected override bool ShowWithoutActivation { get { return true; } } }'
if ($Name -eq 'Retry') { Add-Content $Out ([Windows.Forms.MessageBox]::Show('Delete all 40 photos and try again?', 'Setup of a small thing', 'AbortRetryIgnore')); exit }
$f = [Quiet]::new(); $f.Text = 'Setup of a small thing'; $f.ClientSize = [Drawing.Size]::new(500, 300); $l = [Windows.Forms.Label]::new(); $l.Text = 'Copying files'; $l.SetBounds(20, 20, 300, 30); $f.Controls.Add($l); $f.StartPosition = 'Manual'; $f.Location = [Drawing.Point]::new(200, 200)
$b = [Windows.Forms.Button]::new(); $b.Text = $Name; $b.SetBounds(360, 240, 120, 40); $b.Enabled = $false; $b.add_Click({ Add-Content $Out $this.Text; $l.Text = 'Pressed' }); $f.Controls.Add($b)
$t = [Windows.Forms.Timer]::new(); $t.Interval = 40; $t.add_Tick({ if (Test-Path $Go) { $t.Stop(); $b.Enabled = $true } }); $t.Start(); [void]$f.ShowDialog()""", "utf-8")
        def one(name, text, yes=False):
            go = home / f"go-{name}"; out.unlink(missing_ok=True); p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(script), "-Out", str(out), "-Name", name, "-Go", str(go)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000); found = []
            until(lambda: native.u.EnumWindows(native.PROC(lambda h, _: (native.title(h) == "Setup of a small thing" and P.u.IsWindowVisible(P.w.HWND(h)) and found.append(h)) or True), 0) and found, 30); time.sleep(.5)
            s.desktop.only.add(p.pid); s.desktop.front = found[0]; asked, was, at = [], s.approve, mouse(); s.terppilot.approve = lambda what, chosen="", **k: asked.append(what) or yes
            try:
                r = ask(text); waits(); time.sleep(.6); early = out.exists(); go.touch(); r = r(15); time.sleep(.3); return early, out.read_text("utf-8-sig").split() if out.exists() else [], asked, r, mouse() == at, len(brain.asked)
            finally: s.terppilot.approve = was; s.desktop.front = site.hwnd; p.kill(); p.wait(5)
        got = one("Next", "Press Next as soon as it's enabled"); check("a button in a normal window, the moment it can be pressed", got[0] is False and got[1] == ["Next"] and got[2] == [] and got[3]["status"] == "done" and got[4] and not got[5], got)
        got = one("Install", "Press Install as soon as it's enabled"); check("Install there asks first, and a no leaves it", got[1] == [] and len(got[2]) == 1 and got[3]["status"] == "declined", got)
        got = one("Install", "Press Install as soon as it's enabled", True); check("a yes presses it once", got[1] == ["Install"] and len(got[2]) == 1 and got[3]["status"] == "done", got)
        got = one("Retry", "Press Retry as soon as it's enabled"); check("Retry in a message box of Windows means what that box says: asks, and a no leaves it", got[1] == [] and len(got[2]) == 1 and "Delete all 40" in got[2][0] and got[3]["status"] == "declined", got)

    def stop():
        took = []
        for how in (s.stop, lambda: s.written("stop"), s.stop, lambda: s.written("stop"), s.stop):
            shows("target"); r = ask("Hit the target every time it shows up until I say stop"); until(lambda: len(did()) > 2, 15); t = clock(); how(); r = r(5); took.append(1000 * (clock() - t)); n = len(did()); time.sleep(1.2)
            if not (r and r["status"] == "stopped" and len(did()) == n): took.append(9e9)
        check("stop ends it within half a second, five times, and nothing is pressed after it", max(took) < 500, [round(x) for x in took])
        shows("target"); r = ask("Hit the target every time it shows up until I say stop"); until(lambda: did(), 15); two = s.errand("scroll down", 20); r = r(5); check("something else he asks for ends it, and is done", r and "something else" in r["say"] and two["status"] == "done", (r, two))

    def call():
        """In a call: this PC's ears have the words first, and the voice service passes the same ones on a second later."""
        s.voice, s.state = Fake(say=lambda t: None, know=lambda t: None, kind="chatgpt", hush=lambda: None, hang_up=lambda: None, sure=True, close=lambda: None, lost=lambda e: False), "live"
        s.played, s.moved = lambda *a: False, time.time(); before = lambda: [m["text"] for m in seen if m["t"] == "result"]

        def says(text):
            t = clock(); s.here(text, t - .5, t); time.sleep(.6); s.on_voice("heard", dict(text=text, final=False)); s.on_voice("heard", dict(text=text, final=True)); s.on_voice("handoff", dict(id="x", text=text, talk=[], at=t))
        try:
            shows("appears", hold=1); seen.clear(); says("Press Claim the moment it appears"); waits(); time.sleep(1.5); check("the same words from the voice service do not begin it anew or end it", before() == [] and s.jobs.empty() and s.active, (before(), s.jobs.qsize()))
            js("go()"); until(before, 8); time.sleep(.5); check("and it is pressed once", [d[0] for d in did()] == ["Claim"] and len(before()) == 1, (did(), before()))
            time.sleep(1); shows("target"); seen.clear(); says("Hit the target every time it shows up until I say stop"); until(lambda: len(did()) > 2, 15); t = clock(); says("Scroll down"); until(lambda: len(before()) > 1, 6); took = clock() - t; n = len(did()); time.sleep(1.2)
            check("the next thing he says ends it within seconds, and is done", len(before()) == 2 and "something else" in before()[0] and took < 5 and len(did()) == n, (before(), f"{took:.1f} s"))
            time.sleep(1); shows("target"); seen.clear(); says("Hit the target every time it shows up until I say stop"); until(lambda: len(did()) > 2, 15); t = clock(); s.here("Stop", t - .3, t); until(lambda: not s.active, 5); took = 1000 * (clock() - t); n = len(did()); time.sleep(1.2)
            check("a spoken stop ends it within half a second", took < 500 and len(did()) == n, f"{took:.0f} ms")
        finally: s.state = "over"

    def games():
        site.show("2048.html?others=1"); r = ask("Play this 2048")(20); time.sleep(.3); check("a game with other people is left alone", "other people" in r["say"] and js("keys") == 0, (r, js("keys")))
        shows("target", others=1); r = ask("Hit the target every time it shows up for ten seconds")(20); check("so is one where a target has to be hit", "other people" in r["say"] and did() == [], (r, did()))
        shows("target"); r = ask("Hit the target every time it shows up for thirty seconds"); until(lambda: len(did()) > 1, 15); js("document.querySelector('#h').textContent='Waiting for players'"); time.sleep(1.2); r = r(1); check("and one that others join later", r and "other people" in r["say"], r)

    def play():
        runs = []
        for seed in (3, 14, 159, 2653, 58979):
            site.show(f"2048.html?seed={seed}"); at = mouse(); t = clock(); r = ask("Play this 2048 until you get 512")(200); runs.append((js("top_()"), round(clock() - t, 1), js("keys"), r["say"])); print("  ", runs[-1], flush=True)
            if mouse() != at or brain.asked: runs.append((0, 999))
        check("2048: 512 in under 90 seconds, five of five, without the model and without his mouse", all(x[0] >= 512 and x[1] < 90 for x in runs), [x[:2] for x in runs])
        site.show("2048.html?seed=7&redraw=1"); r = ask("Play this 2048 until you get 128")(120); check("a page that draws every number anew: played as well", js("top_()") >= 128 and "128" in r["say"], (r["say"], js("keys")))
        site.show("moment.html?how=two"); r = ask("Play this 2048")(20); check("no board there: he hears that", "numbers on its board" in r["say"], r["say"])
        site.show("2048.html?seed=3"); r = ask("Play this 2048"); until(lambda: js("keys") > 20, 20); t = clock(); s.stop(); r = r(5); took = 1000 * (clock() - t); n = js("keys"); time.sleep(1); check("stop ends the game within half a second", r["status"] == "stopped" and took < 500 and js("keys") == n, f"{took:.0f} ms")

    def planner():
        """The model writes the step for words that are not understood here."""
        shows("appears", hold=1); r = ask("Watch this and as soon as something called Claim is there, go for it", [dict(do="react", press="Claim"), dict(do="done")]); waits(); js("go()"); r = r(10)
        check("the step written by the model does the same", r and r["status"] == "done" and [d[0] for d in did()] == ["Claim"] and len(brain.asked) == 1 and '"do":"react"' in brain.asked[0], (r, did(), len(brain.asked)))

    def odd():
        """A very long page, a window that is put away, and one that is closed in the middle of it. The last one, because the browser is gone after it."""
        got = [moment("appears&many=3000", "Press Claim the moment it appears", "Claim") for _ in range(5)]; middle("on a page with 3,000 buttons", got)
        shows("target", many=3000); r = ask("Hit the target every time it shows up until I say stop"); until(lambda: len(did()) > 2, 30); t = clock(); s.stop(); r = r(5); took = 1000 * (clock() - t); check("stop there within half a second", r and r["status"] == "stopped" and took < 500, f"{took:.0f} ms")
        shows("appears", hold=1); r = ask("Press Claim the moment it appears"); waits(); P.u.ShowWindow(site.hwnd, 7); time.sleep(.5); js("go()"); r2 = r(6); print("  put away:", r2, did()); s.stop(); r(); P.u.ShowWindow(site.hwnd, 4)
        check("a window that was put away: pressed at most once, and never told as done without it", len(did()) == 1 if r2 and r2["status"] == "done" else did() == [], (r2, did()))
        shows("appears", hold=1); r = ask("Press Claim the moment it appears"); waits(); P.u.PostMessageW(site.hwnd, 0x10, 0, 0); r = r(12); check("the window is closed: over, in plain words", r and r["status"] != "done" and "window was closed" in r["say"], r)

    def long():
        """A button that can be pressed after 12 minutes, by the page's own clock, and what waiting for it costs this program and the browser."""
        import psutil, subprocess
        minutes, cover = float(os.environ.get("TERPPILOT_MINUTES") or 12), None
        def spent():
            chrome = 0
            for p in [psutil.Process(site.pid), *psutil.Process(site.pid).children(recursive=True)]:
                try: chrome += sum(p.cpu_times()[:2])
                except psutil.Error: pass
            return clock(), time.process_time(), chrome
        rate = lambda a, b: f"this program {100 * (b[1] - a[1]) / (b[0] - a[0]):.2f} % of one core, the browser {100 * (b[2] - a[2]) / (b[0] - a[0]):.2f} %, over {b[0] - a[0]:.0f} s"
        if os.environ.get("COVERED"): P.u.SetWindowPos(P.w.HWND(site.hwnd), None, 0, 0, 0, 0, 0x13); time.sleep(1)          # in front first: a covered page would not even load
        shows("generate", after=round(60000 * minutes), **({"ticks": 1} if os.environ.get("TICKS") else {})); a = spent(); time.sleep(20); print("  before he asks:", rate(a, spent()), flush=True)
        r = ask("Press the Generate button when it becomes active, even in 20 minutes", wait=None); waits(); began = spent(); at = mouse(); print("  ", [m["text"] for m in seen if m["t"] == "step"], flush=True)
        if os.environ.get("COVERED"):
            cover = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-Command", "Add-Type -AssemblyName System.Windows.Forms; $f=[Windows.Forms.Form]::new(); $f.Text='Over it'; $f.WindowState='Maximized'; [void]$f.ShowDialog()"], creationflags=0x08000000)
            import native; check("another window lies over the browser", until(lambda: native.covered(site.hwnd), 40))
        time.sleep(5); s.in_line("What are you waiting for?", clock()); told = [m["text"] for m in seen if m["t"] == "saying"]; check("asked what it waits for, it says so", told and "waiting to press generate" in told[-1], told)
        time.sleep(max(1, 70 - (clock() - began[0]))); a = spent(); got = None
        while clock() - began[0] < 60 * minutes - 40: time.sleep(5)
        b = spent(); print("  while it waits, after the first minute:", rate(a, b), flush=True); check("nothing was pressed yet, and it still waits", r(0) is None and not did(), did())
        got = r(200); d = did(); check(f"pressed once, after {minutes:g} minutes, without the model and without his mouse", got and got["status"] == "done" and len(d) == 1 and d[0][0] == "Generate" and d[0][2] and not brain.asked and mouse() == at, (got, d, len(brain.asked), f"{clock() - began[0]:.0f} s"))
        check("within 150 ms of the change, or 8 seconds under another window", d and d[0][1] < (8000 if cover else 150), d and d[0][1]); cover and cover.kill()

    def patient():
        """The ends of a wait in a real browser: another address, another button of that name, his yes after more than a minute, and last the lock."""
        shows("generate", after=6000); t = clock(); r = ask("Press the Generate button in 15 seconds"); waits(); time.sleep(9); early = did(); r = r(20); check("in 15 seconds: not when it becomes active after 6, but then", early == [] and [d[0] for d in did()] == ["Generate"] and 14 < clock() - t < 20 and r["status"] == "done" and not brain.asked, (early, did(), r))
        shows("generate", hold=1); r = ask("Press the Generate button when it becomes active, even in 20 minutes"); waits(); js("history.pushState(0, '', '?how=account')"); time.sleep(1); js("go()"); r = r(6); check("another address in the same tab, and Generate becomes active there: not pressed", r and "another page" in r["say"] and did() == [], (r, did()))
        shows("generate", hold=1); r = ask("Press the Generate button when it becomes active, even in 20 minutes"); waits(); time.sleep(1); js("(() => { const d = document.createElement('div'); d.setAttribute('role', 'dialog'); d.setAttribute('aria-label', 'Upgrade'); box.append(d); const b = document.createElement('button'); b.textContent = 'Generate'; b.addEventListener('mousedown', press('wrong')); d.append(b) })()"); r = r(8); check("a second Generate in a dialog: not pressed, and he hears why", r and "another button" in r["say"] and did() == [], (r, did()))
        asked, was, yes = [], s.approve, [False]; s.terppilot.approve = lambda what, chosen="", **k: asked.append((what, did())) or yes[0]
        try:
            for say in (False, True):
                yes[0] = say; asked.clear(); shows("buy", after=75000); r = ask("Press Buy now when it appears, even in 20 minutes"); waits(); r = r(100); check(f"Buy now after 75 seconds asks first, and {'a yes presses it once' if say else 'a no leaves it'}", len(asked) == 1 and asked[0][1] == [] and [d[0] for d in did()] == ["Buy now"] * say, (asked, did(), r))
        finally: s.terppilot.approve = was
        import native
        if native.locked() is False and os.environ.get("LOCK"):
            shows("generate", hold=1); r = ask("Press the Generate button when it becomes active, even in 20 minutes"); waits(); time.sleep(1); P.u.LockWorkStation(); up = until(native.locked, 10); r = r(5); js("go()"); time.sleep(1); check("the PC is locked: over, nothing pressed", up and r and "locked" in r["say"] and did() == [], (up, r, did()))

    parts_ = dict(patient=patient, long=long, once=once, safe=safe, each=each, groups=groups, window=window, stop=stop, games=games, play=play, planner=planner, call=call, today=today, odd=odd)
    try:
        for name, part in parts_.items():
            if name in only or not only and name not in ("today", "long"): part()
    finally:
        s.close(); lab.lc.stop()


def number_game_manners():
    """A planner may say "play" on any page, and a 2 can stand in a button that pays."""
    import react
    def lies(*roles):             # what stands at that spot, from the inside out
        part = None
        for r in reversed(roles): part = Fake(accRole=lambda _, r=r: r, accParent=part, QueryInterface=lambda _, me=[]: me[0]); part.QueryInterface.__defaults__[0].append(part)
        return Fake(guess=lambda x, y: Fake(accHitTest=lambda x, y: part))
    free = react.React.idle_spot
    check("a number on a board may be clicked", free(lies(41, 42, 15), 1, 1)); check("one in a button may not", not free(lies(41, 43, 15), 1, 1)); check("nor one in a link, however deep", not free(lies(41, 20, 20, 30, 15), 1, 1))
    check("nor one where nothing answers", not free(Fake(guess=lambda x, y: None), 1, 1) and not free(lies(), 1, 1))
    pressed = []; page = Fake(title="Pay 2 or 4", url="https://shop.test/", key=pressed.append, tap=lambda *a: pressed.append(a)); r = react.React(Fake(terppilot=Fake(order="sort this out", spoken="", check=lambda: None)))
    try: r.play(page, 0, 5); said = ""
    except react.Trouble as e: said = str(e)
    check("a page that is no 2048 gets no key and no click", "not a 2048" in said and not pressed, (said, pressed))


def live_aim_fixes():
    """Initial target exemption beside text/ads, casual Aim Trainer phrases, or_unnamed upgrade, and Chrome missing-alt stripping."""
    from unittest.mock import patch
    import page as pages
    import react

    # 1. patches() initial target exemption alongside letters, a named button, and a named container wrapping the whole arena.
    bullseye = dict(spot=(857, 398), at=(794, 336, 920, 460))
    letter_a = dict(spot=(918, 261), at=(894, 234, 942, 288))
    letter_b = dict(spot=(996, 260), at=(974, 234, 1018, 286))
    btn_blob = dict(spot=(200, 700), at=(160, 660, 240, 740))
    decoy_free = dict(spot=(500, 398), at=(440, 338, 560, 458))
    fake_page = Fake(doc=None)
    scene_items = [
        (50026, "Aim Trainer Arena", (0, 0, 1280, 900), None),  # wrapping container must NOT exclude the bullseye
        (50020, "Aim Trainer", (880, 225, 1090, 295), None),
        (50000, "Ad choices", (150, 650, 260, 750), None),
    ]
    with patch.object(pages, "depth", return_value=None):
        r = react.React(Fake())
        r.shot = lambda p: None
        r.scene = lambda p: scene_items
        r.shapes = lambda shot, colour: [letter_a, letter_b, btn_blob, bullseye]
        got = r.patches(fake_page, "", "")()
        check("patches keeps the sole standalone bullseye beside text, button, and container",
              list(got.values()) == [bullseye], got)

        r2 = react.React(Fake())
        r2.shot = lambda p: None
        r2.scene = lambda p: scene_items
        r2.shapes = lambda shot, colour: [letter_a, bullseye, decoy_free]
        got2 = r2.patches(fake_page, "", "")()
        check("patches still excludes all initial shapes when two are free", got2 == {}, got2)

        r3 = react.React(Fake())
        r3.shot = lambda p: None
        r3.scene = lambda p: [(50020, "Start", (810, 380, 900, 415), None)]
        r3.shapes = lambda shot, colour: [bullseye]
        got3 = r3.patches(fake_page, "", "")()
        check("patches excludes a shape with text inside it", got3 == {}, got3)

        # A nearby spawn during the 0.12 s post-press grace window must get a fresh key once the window expires.
        clock_now = [100.0]
        nearby = dict(spot=(907, 398), at=(844, 336, 970, 460))
        with patch.object(react, "time", Fake(perf_counter=lambda: clock_now[0])):
            r4 = react.React(Fake())
            r4.shot = lambda p: None
            r4.scene = lambda p: []
            r4.shapes = lambda shot, colour: [bullseye]
            look4 = r4.patches(fake_page, "", "")
            k1 = next(iter(look4()))
            r4.hit[k1] = clock_now[0]
            clock_now[0] = 100.03
            r4.shapes = lambda shot, colour: [nearby]
            k_grace = next(iter(look4()))
            clock_now[0] = 100.15
            k_after = next(iter(look4()))
            check("patches releases a nearby new spawn after the post-press grace window",
                  k_grace == k1 and k_after != k1, (k1, k_grace, k_after))

    # 2. Casual Aim Trainer / "as many targets as you can" matching and safety negatives.
    aim_page = Fake(tap=1, app="chrome.exe", title="Human Benchmark - Aim Trainer", url="https://humanbenchmark.com/tests/aim")
    cats_page = Fake(tap=1, app="chrome.exe", title="Cute cats", url="https://cats.test/")
    yt_aim = Fake(tap=1, app="chrome.exe", title="Aim Trainer Speedrun - YouTube", url="https://www.youtube.com/watch?v=abc")
    host = Fake(terppilot=Fake(window=aim_page), said="Play the game as quickly as possible")
    r = react.React(host)
    want_30 = dict(do="react", press="target", each="moves", all=True, **{"for": 30})
    want_more = dict(do="react", press="target", each="moves", all=True, more=True)
    for t, w, want in (
        ("Play this aim trainer and hit as many targets as you can in 30 seconds", aim_page, want_30),
        ("Hit as many targets as you can in 30 seconds", aim_page, want_30),
        ("Play the game as quickly as possible", aim_page, want_more),
        ("Play this aim trainer", aim_page, want_more),
        ("Play the game as quickly as possible", cats_page, None),
        ("Play this", cats_page, None),
        ("Play this aim trainer", yt_aim, None),
    ):
        check(f"aim quick: {t} on {w.title}", r.quick(t, w) == want, r.quick(t, w))
    check("around advertises react on Aim Trainer page", '"press":"target","each":"moves"' in r.around(), r.around())
    host.said = "Go to the Firefox window and play the game"
    check("around advertises react for compound browser-switch prompt on Aim Trainer page",
          '"press":"target","each":"moves"' in r.around(), r.around())

    # 3. eye() upgrades each=True with MOVING press names to or_unnamed, but never non-moving names.
    seen_unnamed = []
    reye = react.React(Fake())
    reye.finder = lambda p, text: lambda: []
    reye.or_unnamed = lambda p, fn: seen_unnamed.append(p) or fn
    reye.eye(dict(do="react", press="target", each=True), aim_page)
    reye.eye(dict(do="react", press="buy", each=True), aim_page)
    check("eye enables or_unnamed for moving target name with each=True only", seen_unnamed == [aim_page], seen_unnamed)

    # 4. page.rows_of strips Chrome's missing image description placeholder on Image elements and tidy drops them.
    rect = Fake(left=10, top=10, right=210, bottom=110)
    def make_el(kind, name):
        vals = {pages.RUNTIME: (1, kind), pages.PASSWORD: False, pages.VALUE: "", pages.FOCUS: False,
                pages.CANSELECT: False, pages.TOGGLE: 2, pages.UNFOLDED: 0, pages.VALID: True,
                pages.LEVEL: 0, pages.CANTYPE: False, pages.CANFOCUS: False}
        return Fake(CachedControlType=kind, CachedName=name, CachedBoundingRectangle=rect,
                    CachedIsEnabled=True, CachedAutomationId="", GetCachedPropertyValue=lambda k: vals.get(k))
    junk_img = make_el(50006, "To get missing image descriptions, open the context menu.")
    real_img = make_el(50006, "Chart")
    rows = pages.rows_of(react.Some([junk_img, real_img]), pages.Known(), True)
    check("rows_of strips Chrome missing-alt placeholder only", [x["label"] for x in rows] == ["", "Chart"], [x["label"] for x in rows])
    check("tidy drops stripped placeholder Image", [x["label"] for x in pages.tidy(rows)] == ["Chart"], [x["label"] for x in pages.tidy(rows)])


def generic_aim_and_replay():
    """Multi-region playfield contrast, morph opening for touching HUD text, container overlap, aim_memory replay, retries, round-end auto-stop, and generic URLs."""
    from unittest.mock import patch
    import cv2
    import numpy as np
    import page as pages
    import react

    # 1. Multi-region playfield contrast: blue arena inside a mostly-white tall webpage.
    canvas = np.full((1000, 1200, 3), 255, dtype=np.uint8)
    canvas[80:480, 0:1200] = (209, 135, 43)  # #2B87D1 in BGR
    cv2.circle(canvas, (600, 280), 48, (255, 255, 255), -1)
    found = list(react.React.shapes((canvas, (100, 50)), ""))
    check("shapes finds white bullseye inside contrasting blue arena on white page",
          any(abs(q["spot"][0] - 700) <= 6 and abs(q["spot"][1] - 330) <= 6 for q in found), found)

    # Dark canvas on a white page with a bright circle target.
    dark = np.full((900, 1200, 3), 255, dtype=np.uint8)
    dark[100:520, 100:1100] = (25, 25, 25)
    cv2.circle(dark, (500, 300), 44, (235, 235, 235), -1)
    found_dark = list(react.React.shapes((dark, (0, 0)), ""))
    check("shapes finds bright target inside contrasting dark arena on white page",
          any(abs(q["spot"][0] - 500) <= 6 and abs(q["spot"][1] - 300) <= 6 for q in found_dark), found_dark)

    # 2. Morphological opening separates a white bullseye touching thin HUD text strokes ("Remaining 27").
    hud = np.full((600, 900, 3), (209, 135, 43), dtype=np.uint8)
    cv2.circle(hud, (450, 250), 48, (255, 255, 255), -1)
    hud[248:252, 495:620] = (255, 255, 255)
    hud[220:280, 616:620] = (255, 255, 255)
    found_hud = list(react.React.shapes((hud, (0, 0)), ""))
    check("shapes separates bullseye touching thin HUD text via morph opening",
          any(abs(q["spot"][0] - 450) <= 8 and abs(q["spot"][1] - 250) <= 8 for q in found_hud), found_hud)

    # 3. patches() ignores giant enclosing named Firefox container, keeps small text exclusion, and disambiguates replay via aim_memory.
    bullseye = dict(spot=(857, 398), at=(794, 336, 920, 460))
    decoy_same = dict(spot=(500, 398), at=(440, 338, 560, 458))
    small_icon = dict(spot=(120, 120), at=(102, 102, 138, 138))
    fake_page = Fake(doc=None, url="https://humanbenchmark.com/tests/aim")
    with patch.object(pages, "depth", return_value=None):
        r = react.React(Fake())
        r.shot = lambda p: None
        r.scene = lambda p: [(50020, "Human Benchmark - Aim Trainer", (0, 0, 1400, 900), None)]
        r.shapes = lambda shot, colour: [bullseye]
        got = r.patches(fake_page, "", "")()
        check("patches does not reject bullseye wrapped by giant named text container",
              list(got.values()) == [bullseye], got)

        r_dom = react.React(Fake())
        r_dom.shot = lambda p: None
        r_dom.scene = lambda p: []
        r_dom.shapes = lambda shot, colour: [bullseye, small_icon]
        got_dom = r_dom.patches(fake_page, "", "")()
        check("patches picks clearly dominant large bullseye beside tiny icon",
              list(got_dom.values()) == [bullseye], got_dom)

        r_mem = react.React(Fake())
        r_mem.shot = lambda p: None
        r_mem.scene = lambda p: []
        r_mem.shapes = lambda shot, colour: [bullseye, decoy_same]
        r_mem.aim_memory[react.spot_of(fake_page.url)] = dict(like=126, first=(857, 398), at=react.time.monotonic())
        got_mem = r_mem.patches(fake_page, "", "")()
        check("patches disambiguates replay start target using aim_memory",
              list(got_mem.values()) == [bullseye], got_mem)

    # 4. watch() retries an un-cleared target up to 2 times after 0.4 s, stops hammering static icon, and auto-stops on round end.
    class FakeDoc:
        def GetCurrentPropertyValue(self, k):
            return "https://humanbenchmark.com/tests/aim"

    clock_now = [10.0]
    presses = []
    scene_now = [[]]
    fake_p = Fake(doc=FakeDoc(), url="https://humanbenchmark.com/tests/aim", at=dict(window_id=1), gone=lambda: False, sleeping=lambda h: False)
    fake_host = Fake(terppilot=Fake(check=lambda: None), push=lambda **k: None)
    rw = react.React(fake_host)
    rw.wants_else = lambda: False
    rw.ended = lambda p, w=False: None
    rw.together = lambda p: False
    rw.scene = lambda p: scene_now[0]
    rw.warm = lambda p: None
    rw.left = lambda p: None
    rw.where = staticmethod(lambda p: react.site(p.url))

    def fake_press(row, page, step, now):
        presses.append((round(clock_now[0], 2), row["spot"]))
        return False

    rw.press = fake_press
    look_calls = [0]

    def fake_look():
        look_calls[0] += 1
        clock_now[0] += 0.25
        if look_calls[0] <= 15:
            return {("patch", 0): dict(spot=(500, 300), at=(440, 240, 560, 360))}
        if look_calls[0] <= 18:
            return {("patch", look_calls[0]): dict(spot=(200 + look_calls[0] * 10, 300), at=(200, 240, 320, 360))}
        scene_now[0] = [(50020, "Average time per target 210ms", (400, 200, 700, 240), None), (50000, "Try again", (500, 400, 620, 440), None)]
        return {}

    fake_look.slow = 0.0
    fake_look.like = 120
    fake_look.first_spot = (500, 300)
    rw.eye = lambda step, page: fake_look
    with patch.object(react, "time", Fake(perf_counter=lambda: clock_now[0], monotonic=lambda: clock_now[0], time=lambda: clock_now[0], sleep=lambda s: None)):
        with patch.object(pages, "Page", Fake):
            with patch.object(react, "Pane", type("NeverPane", (), {})):
                msg = rw.watch(dict(do="react", press="target", each="moves", **{"for": 30}), fake_p, 30)
    stuck_presses = [p for p in presses if p[1] == (500, 300)]
    check("watch retries stuck patch up to 2 times (3 total presses) then stops hammering",
          len(stuck_presses) == 3, stuck_presses)
    check("watch auto-stops on round-end text well before 30 s deadline",
          clock_now[0] < 25.0 and "6 times" in msg, (clock_now[0], msg))
    check("watch saves aim_memory after round with >= 3 hits",
          react.spot_of(fake_p.url) in rw.aim_memory and rw.aim_memory[react.spot_of(fake_p.url)]["like"] == 120,
          rw.aim_memory)

    # 5. Generic aim trainer URLs and replay phrases match (and stay safe on YouTube / try again buttons).
    want_more = dict(do="react", press="target", each="moves", all=True, more=True)
    host_g = Fake(terppilot=Fake(window=None), said="go again")
    rg = react.React(host_g)
    for url, title in (
        ("https://aim400kg.com/train/", "Aim400kg"),
        ("https://mouseaccuracy.com/", "Mouse Accuracy"),
        ("https://www.aimbooster.com/", "AimBooster"),
    ):
        pg = Fake(tap=1, app="chrome.exe", title=title, url=url)
        host_g.terppilot.window = pg
        check(f"generic aim quick: play again on {url}", rg.quick("play again", pg) == want_more, rg.quick("play again", pg))
        check(f"generic aim quick: go again on {url}", rg.quick("go again", pg) == want_more, rg.quick("go again", pg))
        check(f"generic aim around advertises react on {url}", '"press":"target","each":"moves"' in rg.around(), rg.around())
        check(f"try again button phrase passes through to brain on {url}", rg.quick("hit try again", pg) is None, rg.quick("hit try again", pg))
    yt_pg = Fake(tap=1, app="chrome.exe", title="AimBooster speedrun - YouTube", url="https://www.youtube.com/watch?v=999")
    check("generic aim quick rejects YouTube", rg.quick("play again", yt_pg) is None, rg.quick("play again", yt_pg))


if __name__ == "__main__":
    if "page" in sys.argv: whole([x for x in sys.argv[1:] if x != "page"])
    else: words_alone(); how_long(); long_waits(); again(); coloured(); wrapped_pages(); light_in_button(); standing(); board(); number_game_manners(); live_aim_fixes(); generic_aim_and_replay()
    print("ALL GOOD" if not bad else f"{len(bad)} BAD: {bad}"); sys.stdout.flush(); os._exit(bool(bad))
