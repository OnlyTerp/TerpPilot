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


PARTS = [tray]

if __name__ == "__main__":
    with sync_playwright() as play:
        b = browser(play)
        for part in PARTS: part(b)
        b.close()
    print(f"{count[0] - len(bad)}/{count[0]}", bad or "", flush=True); os._exit(bool(bad))
