"""A new point in an editor on a page that draws its lists itself: a point of its own, or he hears that it is none. A line break of TerpPilot's stays inside a point there.

    python lab/aside.py lab/newpoint_test.py       editors in the test Chrome, on the hidden desktop
"""
from here import LAB, ROOT
import sys, tempfile, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc, page, pilot
from hands import Hands
good, GOAL = [], "add a point to the end of the list: bring the projector"
PAGE = """<!doctype html><meta charset=utf-8><title>New points</title><style>body{font:12px system-ui;columns:2;margin:4px}p,ul,ol{margin:0}div{border:1px solid;margin:4px;padding:4px;break-inside:avoid}</style>
<div id=a contenteditable role=textbox aria-multiline=true aria-label="Paper"><p>We need:</p><ul><li>Find a room</li><li>Invite the speakers</li></ul></div>
<div id=b contenteditable role=textbox aria-multiline=true aria-label="Trip"><ul><li>Check the passports</li></ul><p>The train goes at 8.</p></div>
<div id=n contenteditable role=textbox aria-multiline=true aria-label="Steps"><ol><li>Count the till</li><li>Switch off the lights</li></ol></div>
<div id=c contenteditable role=textbox aria-multiline=true aria-label="Outline"><ul><li>One</li></ul></div>
<div id=e contenteditable role=textbox aria-multiline=true aria-label="Message Ada"><ul><li>Plan</li></ul></div><div id=f contenteditable role=textbox aria-multiline=true aria-label="Message Ben">- Plan</div>
<div id=g style="border:0"><p contenteditable role=textbox aria-label="Text">For the weekend:</p><p contenteditable role=textbox aria-label="Block one">Bread</p><p contenteditable role=textbox aria-label="Block two">Olives</p></div>
<textarea id=d rows=5 aria-label="Markdown">- fix the box&#10;- check the links</textarea>
<script>window.sent=0;window.breaks=0;for(const x of [e,f])x.onkeydown=k=>{if(k.key=='Enter'){if(k.shiftKey)breaks++;else{k.preventDefault();sent++;x.innerHTML=''}}};c.onkeydown=e=>{if(e.key=='Enter'){e.preventDefault();document.execCommand('insertParagraph')}}</script>"""


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


file = Path(tempfile.mkdtemp()) / "points.html"; file.write_text(PAGE, "utf-8"); h = Hands("newpointlab")
try:
    pid, hwnd = lc.reuse(h, file.as_uri()); time.sleep(1); tab = lc.Tab(next(p for p in lc.pages() if "points.html" in p["url"])["webSocketDebuggerUrl"]); P = page.Page(h, pid, hwnd)
    me = types.SimpleNamespace(goal=GOAL, in_code=pilot.TerpPilot.in_code, remark_in=pilot.TerpPilot.remark_in, stray="", block=pilot.TerpPilot.block.__get__(types.SimpleNamespace(in_code=pilot.TerpPilot.in_code)), listy=lambda *a: pilot.TerpPilot.listy(me, *a), check=lambda **k: None, writing=lambda: None, told=[], began=0, waited=0, first=0)
    row = lambda name: next(r for r in P.read().body if r["role"] == "Edit" and r["label"] == name)
    def does(name, goal=GOAL, **step):
        me.goal, r = goal, row(name)
        try: step = pilot.TerpPilot.as_point(me, step, P, r) if step["do"] == "set" else step
        except pilot.Stop as e: return str(e)
        got = pilot.TerpPilot.on_page(me, step, P, r); return "" if got["ok"] else got["text"]
    points = lambda id_: tab.js(f"JSON.stringify([...{id_}.querySelectorAll('li')].map(x=>x.innerText.trim()))")
    why = does("Paper", do="set", value="bring the projector", add=True)
    check("a new point at the end of a list that the page draws: a point of its own", not why and points("a") == '["Find a room","Invite the speakers","bring the projector"]' and tab.js("a.querySelectorAll('br').length") == 0, (why, tab.js("a.innerHTML")))
    P.chord("end"); P.key("enter"); time.sleep(.2); why = does("Paper", do="type", text="- book the hotel")
    check("in the new point that enter begins the words are typed, and they are a point of their own", not why and points("a") == '["Find a room","Invite the speakers","bring the projector","book the hotel"]', (why, points("a")))
    why = does("Paper", do="type", text="and the screen"); check("the cursor is in a point with words: they are not made longer, it is a point of its own", not why and points("a").endswith('"book the hotel","and the screen"]'), (why, points("a")))
    why = does("Steps", do="set", value="1. Count the till\n2. Switch off the lights\n3. Lock the door"); check("the whole text anew: only the new number is put in", not why and points("n") == '["Count the till","Switch off the lights","Lock the door"]' and tab.js("n.querySelectorAll('ol').length") == 1, (why, tab.js("n.innerHTML")))
    does("Steps", do="set", value="Set the alarm", add=True); P.chord("end"); P.key("enter"); time.sleep(.2); why = does("Steps", do="type", text="5. Go home")
    check("a numbered list: the empty point says its number, and the new one is one more", not why and points("n") == '["Count the till","Switch off the lights","Lock the door","Set the alarm","Go home"]', (why, points("n")))
    had = points("a"); why = does("Paper", do="type", text="- tea\n- cups"); check("two points at once are two", not why and points("a") == had[:-1] + ',"tea","cups"]', (why, points("a")))
    why = does("Message Ada", do="set", value="call Ben", add=True); check("a chat where enter sends: the point is put in, and nothing is sent", not why and tab.js("sent") == 0 and points("e") == '["Plan","call Ben"]', (why, tab.js("sent"), points("e")))
    does("Message Ada", do="type", text="call Ada"); tab.js("breaks=0")
    why = does("Message Ben", "add a joke", do="set", value="call Ben", add=True); check("  a chat without a drawn list: no line break is tried, and in all of it no enter was pressed", tab.js("sent") == 0 and tab.js("breaks") <= 1, (why, tab.js("sent"), tab.js("breaks")))
    why = does("Trip", do="set", value="\u2022 Check the passports\n\u2022 Book the room\nThe train goes at 8."); check("the whole text with the new line in its middle: a point there, and the text behind the list is none", not why and points("b") == '["Check the passports","Book the room"]' and tab.js("b.lastElementChild.innerText.trim()") == "The train goes at 8.", (why, tab.js("b.innerHTML")))
    why = does("Trip", do="set", value="water the plants", add=True); check("the list is not at the end: the new point is still the last of the list", not why and points("b") == '["Check the passports","Book the room","water the plants"]' and tab.js("b.lastElementChild.innerText.trim()") == "The train goes at 8.", (why, tab.js("b.innerHTML")))
    was = tab.js("g.innerHTML"); why = [does("Block two", do="set", value="Olives\nCheese"), does("Block two", do="set", value="Cheese", add=True)]; check("a page where every line is a box of its own: no second line in one of them, and he hears how it goes", all("box of its own" in x for x in why) and tab.js("g.innerHTML") == was, (why, tab.js("g.innerHTML")))
    why = does("Block two", do="set", value="Black olives"); check("  other words for that line are typed", not why and tab.js("g.lastElementChild.innerText") == "Black olives", (why, tab.js("g.innerHTML")))
    why = does("Outline", do="set", value="Two", add=True); check("an editor that begins a new point with shift+enter gets it at once", not why and points("c") == '["One","Two"]', (why, points("c")))
    why = does("Markdown", do="set", value="ask Ben", add=True); check("Markdown in a plain box: a line of its own with the mark", not why and tab.js("d.value") == "- fix the box\n- check the links\n- ask Ben", (why, tab.js("d.value")))
    was = tab.js("d.value"); why = does("Markdown", do="set", value="- fix the box\n- check the links\n- ask Ben and Ada"); check("the last line made longer is not done", "of their own" in why and tab.js("d.value") == was, (why, tab.js("d.value")))
    why = does("Markdown", "write more", do="set", value="more", add=True); check("without the wish for a point it is typed as before", not why and tab.js("d.value").endswith("more") and "- more" not in tab.js("d.value"), (why, tab.js("d.value")))
finally:
    try: tab.close()
    except NameError: pass
    h.close(); lc.stop()
print(f"{sum(good)}/{len(good)}"); sys.exit(0 if good and all(good) else 1)
