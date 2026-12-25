"""The pages of src/ui in a browser that nobody sees: what they do when the program, Windows or he himself comes at a bad moment. No window, no microphone, no model.
    python lab/pages_test.py"""
from here import LAB, ROOT
import os, sys
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from playwright.sync_api import Error, sync_playwright
UI, bad, count = Path(ROOT) / "ui", [], [0]


def check(name, ok, seen=""):
    count[0] += 1; print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True); ok or bad.append(name)


def browser(play):
    """Chrome, or Edge, which every Windows has, or the one that came with Playwright."""
    for how in (dict(channel="chrome"), dict(channel="msedge"), {}):
        try: return play.chromium.launch(headless=True, **how)
        except Error as e: why = e
    raise why


def opened(b):
    g = b.new_page(viewport=dict(width=1000, height=900)); g.wrong = []; g.on("pageerror", lambda e: g.wrong.append(str(e))); return g


def tray(b):
    """Windows ticks Mute in the tray's menu by itself, whatever the page makes of the click."""
    g = opened(b); g.add_init_script("window.ticks=[];window.shell={typing(){},front(){},muted:x=>ticks.push(x),on:f=>{window.fromShell=f}}"); g.goto((UI / "capsule.html").as_uri() + "?preview")
    g.evaluate("preview({t:'ready',voice:'local',learned:3});fromShell({do:'mute'})")
    check("Mute in the tray while no microphone is open: the tick goes off again, because nothing is muted", g.evaluate("[ticks,muted]") == [[False], False], g.evaluate("[ticks,muted]")); check("  and no error", not g.wrong, g.wrong); g.close()


def boxes(b):
    """The settings ask five parts of the program how things are, and some answer only seconds later: he is typing by then."""
    g = opened(b); g.goto((UI / "panel.html").as_uri() + "?preview#settings")
    g.evaluate("window.out=[];ws={readyState:1,send:t=>out.push(JSON.parse(t))};on({t:'settings',words:'',skip:'',inbox:true,phrase:'',language:'en',tongues:[['en','English',true]]})")
    for box in ("own", "skip", "own-phrase"):
        for late in ("{t:'obs',say:'OBS is open',has:true,port:4455}", "{t:'skills',rows:[],more:0}", "{t:'agenda',rows:[]}", "{t:'agent',do:'hook',on:false}"):
            g.evaluate("()=>{set.words=set.skip=set.phrase='';draw();out.length=0}"); g.focus("#" + box); g.keyboard.type("Siob"); g.evaluate(f"on({late})"); g.wait_for_timeout(150); g.keyboard.type("han")
            got = g.evaluate("[document.activeElement.id,document.activeElement.value,out.filter(m=>m.t==='set')]"); check(f"{late[4:late.index(',') - 1]} comes while he types in {box}: he types on, and no half word is kept", got == [box, "Siobhan", []], got)
    g.evaluate("document.activeElement.blur()"); g.evaluate("on({t:'obs',say:'OBS is closed',has:true,port:4455})"); g.wait_for_timeout(150); check("out of the box: what came is shown", "OBS is closed" in g.inner_text("#main")); check("  and no error", not g.wrong, g.wrong); g.close()


def link(b):
    """A pasted link, a key or a picture as text: one word of thousands of letters."""
    g = opened(b); g.goto((UI / "capsule.html").as_uri() + "?preview"); g.evaluate("preview({t:'ready',voice:'none',learned:3})")
    took = g.evaluate("(()=>{const t=performance.now();preview({t:'job',text:'open https://practice.test/?a='+'aB3%'.repeat(990)});paint();return performance.now()-t})()"); check("a link of 4000 letters does not hold the bar and its Stop", took < 1500, f"{took:.0f} ms")
    rows = g.evaluate("(()=>{const t='aW.%i'.repeat(80);const r=wrap(t,300);return [r.join('')===t,r.every(x=>wide(x,15)<=300),r.slice(0,-1).every((x,i)=>wide(x+r[i+1][0],15)>300),wrap('i',20),wrap('two words',300)]})()"); check("each line of it is as full as it can be, and nothing is left out", rows == [True, True, True, ["i"], ["two words"]], rows); g.close()


PARTS = [tray, boxes, link]

if __name__ == "__main__":
    with sync_playwright() as play:
        b = browser(play)
        for part in PARTS: part(b)
        b.close()
    print(f"{count[0] - len(bad)}/{count[0]}", bad or "", flush=True); os._exit(bool(bad))
