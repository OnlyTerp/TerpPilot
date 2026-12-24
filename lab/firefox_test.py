"""A real Firefox with several windows and tabs: what is typed goes where it belongs, whatever he has in front of him.

    TERPPILOT_BROWSER=firefox python lab/aside.py lab/firefox_test.py

Firefox gives each key to the page that had the cursor last, in whichever of its windows and tabs that is. See wake() in gecko.py."""
import http.server, os, sys, threading, time
sys.coinit_flags = 0
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R / "src"), str(R / "lab")]
import lab_chrome as lc
if os.environ.get("TERPPILOT_BROWSER") != "firefox": print("only for Firefox: set TERPPILOT_BROWSER=firefox"); sys.exit()
import gecko, habits, native, page, privacy, reader
from across import Across
from ctypes import wintypes as w
from types import SimpleNamespace as Fake
from hands import Hands
bad, good, u = [], [0], native.u


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:500]), flush=True); good[0] += bool(ok); ok or bad.append(name)


PAGE = """<!doctype html><title>NAME</title><input id=a aria-label=Name><textarea id=b aria-label=Message></textarea><div id=e contenteditable role=textbox aria-label=Note style="border:1px solid;height:60px"></div>
<select id=s aria-label=Colour><option>red<option>green<option>blue</select><button id=go onclick="n=(window.n||0)+1;document.title='Pressed '+n">Go</button><form onsubmit="sent=1;return false"><input id=f aria-label=Order></form><input id=g aria-label=Find onfocus="if(!window.q){q=document.body.insertBefore(document.createElement('input'),document.body.firstChild);q.focus()}"><table><tr><td contenteditable id=c>x</td></tr></table>""" + "".join(f"<p>line {i}</p>" for i in range(150))


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(s): s.send_response(200); s.send_header("Content-Type", "text/html"); s.end_headers(); s.wfile.write(PAGE.replace("NAME", s.path[1:].capitalize()).encode())
    def log_message(s, *_): pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start(); base = f"http://127.0.0.1:{web.server_port}/"
gecko.IDLE = .8         # or the test waits for a quarter of a minute
hands = Hands("firefox"); proc, mine = lc.start(hands, base + "mine")
tab = lambda name: lc.Tab(next(x["webSocketDebuggerUrl"] for x in lc.pages() if x["url"].endswith("/" + name)))


def windows():
    out = []
    def look(x, _):
        z = w.DWORD(); u.GetWindowThreadProcessId(x, native.c.byref(z))
        if z.value == proc.pid and native.kind(x) == "MozillaWindowClass" and u.IsWindowVisible(w.HWND(x)): out.append(x)
        return True
    u.EnumWindows(native.PROC(look), 0); return out


lc.window(base + "his"); end = time.time() + 15
while time.time() < end and not (len(windows()) == 2 and any(x["url"].endswith("/his") for x in lc.pages())): time.sleep(.1)
his = next(x for x in windows() if x != mine); time.sleep(1); T, H = tab("mine"), tab("his")
P, O = page.Page(hands, proc.pid, mine, None), page.Page(hands, proc.pid, his, None)
row = lambda name, p=P: next(r for r in p.read().body if r["label"] == name and r["role"] != "Text")
has = lambda t: tuple(t.js(x) for x in ("a.value", "b.value", "e.innerText.trim()", "f.value"))
clear = lambda: [t.js("a.value=b.value=f.value='';e.innerHTML='';scrollTo(0,0);document.activeElement.blur();document.title='x';window.n=window.sent=0") for t in (T, H)]
real = gecko.front


def said(f):
    try: f(); return ""
    except page.Stop as e: return str(e)


def comes_back(h):
    """He clicks into this window: Windows makes it the active one, and there it stays."""
    gecko.front = real; gecko.woken.clear(); gecko.give(h, h); gecko.front = lambda: h; time.sleep(.2)


order = lambda: [x for x in windows() if x in (mine, his)]


def behind():
    """He is in another program. Before that he was in his window, with the cursor in a box there."""
    clear(); comes_back(his); O.tap(*O.reach(row("Message", O))); time.sleep(.2); gecko.front = real; gecko.rest(his); time.sleep(.2)
    was = order(); check("no window of Firefox is the active one", not gecko.active(mine) and not gecko.active(his) and not T.js("document.hasFocus()") and not H.js("document.hasFocus()"))
    check("where the cursor was then is not told as if it were there", not [r for r in O.read().body if r["focused"]] and O.writes_in() is None)
    P.set(row("Name"), "Ada"); P.add(row("Name"), "Lovelace"); check("a box in the window behind it", has(T)[0] == "Ada Lovelace" and has(H) == ("",) * 4, (has(T), has(H)))
    check("  the page knows that it is worked in, and the order of the windows is as before", T.js("document.hasFocus()") and order() == was, (was, order()))
    end = time.time() + 5
    while gecko.woken and time.time() < end: time.sleep(.05)
    time.sleep(.2); check("a moment later it is at rest again", not gecko.woken and not gecko.state(mine).active and not T.js("document.hasFocus()"))
    P.set(row("Message"), "one\ntwo"); P.add(row("Message"), "three"); P.set(row("Note"), "Milk"); P.add(row("Note"), "and eggs"); P.set(row("Colour"), "blue"); P.click(row("Go")); time.sleep(.2)
    check("several lines, an editor, a drop-down and a button", has(T)[1:3] == ("one\ntwo\nthree", "Milk and eggs") and T.js("s.value") == "blue" and T.js("document.title") == "Pressed 1" and has(H) == ("",) * 4, (has(T), has(H), T.js("s.value")))
    P.tap(*P.reach(row("Order"))); time.sleep(1.6); check("at rest, and asked whether something can be typed: then it says where the cursor is", not gecko.woken and P.typing() and next(r["label"] for r in P.body if r["focused"]) == "Order")
    P.write("tea", False); P.key("enter"); time.sleep(.2); check("letters and enter without a box go to where the cursor is on that page", has(T)[3] == "tea" and T.js("window.sent") == 1 and has(H) == ("",) * 4, (has(T), has(H)))


def beside():
    """He is typing in another window of the same Firefox."""
    clear(); comes_back(his); O.tap(*O.reach(row("Message", O))); time.sleep(.2); T.js("e.innerHTML='See <a href=x>this</a>'"); nothing = ("",) * 4
    P.set(row("Name"), "Ada"); P.add(row("Name"), "Lovelace"); P.set(row("Message"), "one\ntwo"); P.add(row("Message"), "three")
    check("he is in another window: boxes are given their text", has(T)[:2] == ("Ada Lovelace", "one\ntwo\nthree") and has(H) == nothing, (has(T), has(H)))
    P.click(row("Go")); P.scroll("down"); time.sleep(.3); check("  pressing and scrolling work", T.js("document.title") == "Pressed 1" and T.js("scrollY") > 100, (T.js("document.title"), T.js("scrollY"))); T.js("scrollTo(0,0)"); time.sleep(.2)
    why = [said(f) for f in (lambda: P.add(row("Note"), "and eggs"), lambda: P.key("x"), lambda: P.key("space"), lambda: P.key("enter"), lambda: P.chord("ctrl+a"), lambda: P.write("secret", True), lambda: P.visit(base + "two"))]
    check("  what needs a key is not done, and he hears why", all("another window of Firefox" in x for x in why) and has(T)[2] == "See this", (why, has(T)))
    check("  nothing arrived where he is typing, and his window is still the active one", has(H) == nothing and H.js("document.hasFocus()") and H.js("document.activeElement.id") == "b" and gecko.state(mine).active == his, (has(H), H.js("document.activeElement.id")))
    O.write("mine", False); check("  his own letters go where he is", has(H)[1] == "mine", has(H))
    comes_back(mine); P.add(row("Note"), "and eggs"); check("he comes to this one: the editor is written in, and its link is still there", "eggs" in has(T)[2] and T.js("e.querySelectorAll('a').length") == 1 and has(H)[1] == "mine", (has(T), has(H)))


def tabs():
    """Another tab of the same window, while he is in another program."""
    clear(); gecko.front = real; gecko.rest(his); gecko.rest(mine); lc.tab(base + "third"); end = time.time() + 10
    P.tap(*P.reach(row("Name"))); time.sleep(.2)
    while time.time() < end and len(P.read().tabs) < 2: time.sleep(.1)
    P.click(next(t for t in P.tabs if t["label"] == "Third")); time.sleep(1.5); N = tab("third"); P.set(row("Message"), "for the third"); P.add(row("Message"), "tab")
    check("a tab that has just come up: what is typed goes there", has(N)[1] == "for the third\ntab" and has(T) == has(H) == ("",) * 4, (has(N), has(T), has(H)))
    P.visit(base + "fourth"); check("an address, too", P.read().url.endswith("/fourth") and not [x for x in lc.pages() if x["url"].endswith("/third")] and len(lc.pages()) == 3, [x["url"] for x in lc.pages()])
    T.js("document.body.insertAdjacentHTML('afterbegin','<button aria-label=Raffle>r</button>')"); time.sleep(.3)
    def seen(): eye = habits.Eye(mine).read(); return eye.has("Raffle"), bool(habits.Habits.control(eye, ("Button", "Raffle", ""))), eye.has("Fourth")
    hidden = seen(); P.click(next(t for t in P.read().tabs if t["label"] != "Fourth")); time.sleep(.6); shown = seen()
    check("what is watched for counts on the tab he sees, not on one behind it", hidden == (False, False, True) and shown[:2] == (True, True), (hidden, shown))


def lost():
    """Firefox drops a press now and then, and Windows does not always make a window the active one. What he has written so far must not be in the way of the keys then."""
    lc.pages(); clear(); comes_back(mine); draft = "Dear Tom, thank you"; P.set(row("Message"), draft); tap = P.tap; before = P.read().url
    P.tap = lambda *a, **k: None
    try: took = P.seek(row("Order"), "tea"), P.seek(row("Find"), "tea"); why = said(lambda: P.visit(base + "two"))
    finally: P.tap = tap
    check("the press on a search box or on the address is lost: his draft stays, and nothing is sent", took == (False, False) and "cursor" in why and has(T)[1] == draft and has(T)[3] == "" and not T.js("window.sent") and P.read().url == before, (took, why, has(T), P.url))
    took = P.seek(row("Order"), "tea"); time.sleep(.2); check("  it is not lost: the words are searched for", took and has(T)[3] == "tea" and T.js("window.sent") == 1 and has(T)[1] == draft, (took, has(T)))
    P.tap(*P.reach(row("Message"))); took = P.seek(row("Find"), "milk"); check("  a box that brings up another one for it: the words are in that one", took and T.js("window.q&&q.value") == "milk" and has(T)[1] == draft, (took, T.js("window.q&&q.value"), has(T)))
    clear(); P.set(row("Message"), draft); T.js("k=document.body.insertBefore(document.createElement('input'),document.body.firstChild);k.setAttribute('aria-label','Site');k.onfocus=()=>{const n=document.createElement('input');n.setAttribute('aria-label','Site now');n.id='k2';k.replaceWith(n);n.focus()}"); time.sleep(.3)
    took = P.seek(row("Site"), "bread"); check("  a box that the page puts another one in the place of, as Wikipedia does", took and T.js("k2.value") == "bread" and has(T)[1] == draft, (took, T.js("k2.value"), has(T))); T.js("k2.remove()")
    clear(); T.js("e.innerText='Dear Tom';h=document.body.appendChild(document.createElement('input'));h.setAttribute('aria-label','Over');r=e.getBoundingClientRect();h.style.cssText=`position:absolute;left:${r.x+90}px;top:${r.y+scrollY+20}px`;e.focus()"); time.sleep(.3); P.tap = lambda *a, **k: None; took = []
    try:
        for size in ("", "const q_=e.getBoundingClientRect();h.style.cssText+=`;left:${q_.x}px;top:${q_.y+scrollY}px;width:${q_.width}px;height:${q_.height}px;box-sizing:border-box`"): T.js(size or "1"); time.sleep(.3); took.append((P.seek(row("Over"), "tea"), has(T)[2], T.js("h.value")))
    finally: P.tap = tap
    check("  a search box that lies over what he is writing, also one of the same size: the same", took == [(False, "Dear Tom", "")] * 2, took); T.js("h.remove()")
    clear(); gecko.front = real; gecko.rest(mine); gecko.rest(his); time.sleep(.2); give, gecko.give = gecko.give, lambda *_: None; box = row("Name"), row("Note")
    try: why = [said(f) for f in (lambda: P.key("x"), lambda: P.chord("ctrl+a"), lambda: P.write("secret", True), lambda: P.add(box[1], "secret"), lambda: Across.letters(P, "secret"))]
    finally: gecko.give = give
    check("Windows does not make it the active window: no key is sent, and he hears why", all("does not take keys" in x for x in why) and has(T) == has(H) == ("",) * 4, (why, has(T), has(H)))


def meanwhile():
    """He goes to another window of the same Firefox while something is typed here."""
    clear(); comes_back(his); O.tap(*O.reach(row("Message", O))); time.sleep(.2); comes_back(mine); T.js("c.innerText=''"); T.js("c.focus()"); time.sleep(.2); n = []
    def leaves(): n.append(1); len(n) == 6 and comes_back(his)
    why = said(lambda: Across.letters(P, "4711 Main Street", leaves)); time.sleep(.2)
    check("he leaves while a cell is filled in: the rest of it does not land where he is typing", "another window of Firefox" in why and T.js("c.innerText.trim()") == "4711" and has(H) == ("",) * 4, (why, T.js("c.innerText"), has(H)))
    comes_back(mine); T.js("c.innerText=''"); T.js("c.focus()"); time.sleep(.2); Across.letters(P, "Tea \U0001F375 caf\u00e9"); time.sleep(.2); check("  he stays: all of it is there, also an emoji", T.js("c.innerText") == "Tea \U0001F375 caf\u00e9", T.js("c.innerText"))
    old = "See this. " + " ".join(f"This is sentence {i} of a long note." for i in range(150)); T.js("e.innerHTML='See <a href=x>this</a>. '+" + repr(old[10:])); new = "And one more thing that is long enough to be typed in several pieces, one after the other."
    def pieces(check):
        for i in range(0, len(new), 8):
            if i == 48: comes_back(his)
            yield new[i:i + 8]
    flow = Fake(text=new, over=True, pieces=pieces, whole=lambda _: new); why = said(lambda: P.pour(row("Note"), flow, True, False, lambda: None)); time.sleep(.3); now = " ".join(has(T)[2].split())
    check("he leaves while words are added to a long text: it keeps its end and its link, and he hears that not all of it is there", why and now.startswith(old) and new.startswith(now[len(old):].strip()) and T.js("e.querySelectorAll('a').length") == 1 and has(H) == ("",) * 4, (why, len(old), now[-200:], has(H)))
    comes_back(mine); fill = "e.innerHTML='See <a href=x>this</a>. '+" + repr(old[10:]); links = lambda: T.js("e.querySelectorAll('a').length") == 1; chord, write, ends, first = P.chord, P.write, [], []
    def pieces(check):
        for i in range(0, len(new), 8):
            if i == 48: T.js("a.focus()"); time.sleep(.2)
            yield new[i:i + 8]
    flow = Fake(text=new, over=True, pieces=pieces, whole=lambda _: new); clear(); T.js(fill); why = said(lambda: P.pour(row("Note"), flow, True, False, lambda: None)); now = " ".join(has(T)[2].split()); check("  he clicks into another box of the page: what is missing goes behind it", not why and now == old + " " + new and links() and has(T)[0] == "", (why, now[-200:], has(T)[0]))
    def moves(keys): chord(keys); ends.append(keys); ends.count("ctrl+end") == 2 and T.js("a.focus()")
    clear(); T.js(fill); P.chord = moves
    try: why = said(lambda: P.pour(row("Note"), flow, True, False, lambda: None))
    finally: P.chord = chord
    now = " ".join(has(T)[2].split()); check("  and once more just then: it ends there and says so", "only a part" in why and now.startswith(old) and links() and len(has(T)[0]) < 32, (why, now[-200:], has(T)[0]))
    clear(); T.js(fill + "+" + repr(" " + new + " So much for that.")); had = " ".join(has(T)[2].split()); P.write = lambda text, *a: write(text, *a) if first else first.append(1)
    try: why = said(lambda: P.pour(row("Note"), Fake(text=new, over=True, pieces=lambda _: iter([new[:20], new[20:]]), whole=lambda _: new), True, False, lambda: None))
    finally: P.write = write
    now = " ".join(has(T)[2].split()); check("  the same words stood there before, and some of the new ones are lost: that is not called done", "not all of the text" in why and now.startswith(had) and links(), (why, now[-300:]))
    T.js("e.innerHTML=''"); long = old + " The end."; P.set(row("Note"), long); P.add(row("Note"), "Really."); check("a long text for an editor, and a word behind it", " ".join(has(T)[2].split()) == long + " Really.", (len(long), has(T)[2][-80:]))


def private():
    """What is read ahead for questions about this page is not read where he wants to be left alone."""
    kept, s = [], reader.Reader.__new__(reader.Reader); s.host, s.warm, s.keep = Fake(brain=lambda _: Fake(real=1)), None, lambda key, text: kept.append(text); s.peek(mine); check("a page is read ahead", len(kept) == 1 and "line 3" in kept[0], [x[:80] for x in kept])
    names, privacy.names = privacy.names, Fake(shut=lambda h, url=None: "that site" if "127.0.0.1" in (url or "") else None)
    try: s.peek(mine); check("  a site that he wants left alone is not", len(kept) == 1, [x[:80] for x in kept])
    finally: privacy.names = names
    show, page.showing = page.showing, lambda *_: None
    try: s.peek(mine); check("  nor a window that does not say which page it shows", len(kept) == 1, [x[:80] for x in kept])
    finally: page.showing = show
    bar = page.field(mine).CurrentBoundingRectangle; P.tap((bar.left + bar.right) // 2, (bar.top + bar.bottom) // 2); time.sleep(.2); P.chord("ctrl+a"); P.chars("about:logins"); P.chord("enter"); end = time.time() + 8
    while time.time() < end and page.address(mine) != "about:logins": time.sleep(.1)
    time.sleep(1); s.peek(mine); check("  nor the page with the passwords", page.address(mine) == "about:logins" and len(kept) == 1, (page.address(mine), [x[:80] for x in kept]))


for f in (behind, beside, lost, meanwhile, tabs, private): f()
print(f"{good[0]} good, {len(bad)} bad: {bad}" if bad else f"firefox: {good[0]} good, all of them", flush=True); lc.stop() if hasattr(lc, "stop") else None; os._exit(bool(bad))
