"""What crewlook.py tells the pages, with made-up windows: no screen, no browser.

    python lab/crew_look_test.py
"""
import sys
import threading
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
sys.stdout.reconfigure(encoding="utf-8")
import crewlook                                                         # noqa: E402
import tongue                                                           # noqa: E402

bad = 0


def ok(what, true, seen=""):
    global bad
    bad += not true
    print("ok   " if true else "WRONG", what, "" if true else seen)


def until(f, wait=3):
    end = time.time() + wait
    while time.time() < end and not f():
        time.sleep(.01)
    return f()


WINDOWS, COVERED, SECRET, TAKEN, SENT = {7: (100, 100, 800, 600), 8: (1000, 100, 800, 600)}, set(), set(), [], []
crewlook.box = lambda hwnd: WINDOWS.get(hwnd)
crewlook.seen = lambda hwnd, x, y, ours=(): hwnd not in COVERED and hwnd in WINDOWS
crewlook.room = lambda hwnd, x, y, ours=(): [True] * 4
of = lambda kind, **k: [m for m in SENT if (m.get("k") or m["t"]) == kind and all(m.get(a) == b for a, b in k.items())]


def take(hwnd):
    TAKEN.append(hwnd)
    return f"picture {hwnd} {len(TAKEN)}"


def row(id="b", name="blue", **k):
    return dict(dict(id=id, name=name, title="flights", state="working", n=1, of=4, says="reads prices", step="", hwnd=7), **k)


look = crewlook.Look(lambda **m: SENT.append(m), private=lambda hwnd: hwnd in SECRET, take=take)
look.rows([row(), row("c", "coral", title="hotel", hwnd=8)], took=1200)
ok("the bar hears who is at work, in words and with a colour", until(lambda: of("crew")) and [(r["name"], r["title"], r["says"], r["n"], r["of"], r["tone"]) for r in of("crew")[0]["rows"]] ==
   [("Blue", "flights", "reads prices", 1, 4, crewlook.TONES["blue"]), ("Coral", "hotel", "reads prices", 1, 4, crewlook.TONES["coral"])], of("crew"))
ok("the window of each is marked", until(lambda: len(of("hold")) == 2) and of("hold", who="b")[0]["rect"] == [100, 100, 800, 600], of("hold"))
look.point("b", 300, 200)
look.point("b", 300, 200, True)
ok("a goal, and then the press", [m["down"] for m in of("cursor", who="b")] == [False, True] and of("cursor")[0]["says"] == "reads prices" and of("cursor")[0]["away"] == "", of("cursor"))

n = len(of("crew"))
began = time.monotonic()
for i in range(200):
    look.rows([row(step=f"step {i}", n=2), row("c", "coral", title="hotel", hwnd=8)], took=2000)
    time.sleep(.003)
took = time.monotonic() - began
time.sleep(.3)
ok("two hundred changes are at most ten messages a second", 2 <= len(of("crew")) - n <= 10 * took + 4, (len(of("crew")) - n, took))
ok("and the last one is right, with the last three steps", of("crew")[-1]["rows"][0]["steps"] == ["step 197", "step 198", "step 199"], of("crew")[-1]["rows"][0])
ok("nobody looks at the tiles: no picture is taken", not TAKEN)

look.look(True)
ok("the page is open: a picture of each window comes", until(lambda: {7, 8} <= set(TAKEN)) and until(lambda: any(r.get("thumb") for m in of("crew") for r in m["rows"])))
time.sleep(1.3)
ok("about one a second, not more", len(TAKEN) <= 6, TAKEN)
SECRET.add(7)
time.sleep(.2)
TAKEN.clear()
ok("a window he keeps private is never pictured, and the old picture is taken back", until(lambda: [r["thumb"] for m in of("crew") for r in m["rows"] if r["id"] == "b" and "thumb" in r][-1] == "") and 7 not in TAKEN, TAKEN)
other, flip = crewlook.Look(lambda **m: None, private=lambda hwnd: flip.pop(0), take=take), [False, True]
other.panel, other.mates["c"] = True, crewlook.Mate()
other.mates["c"].row = row("c", "coral", hwnd=8)
other.shoot("c", other.mates["c"])
ok("nor one that became private while its picture was taken", TAKEN[-1:] == [8] and other.mates["c"].shot == "", TAKEN)
for what, change in (("it works in another window now", dict(hwnd=7)), ("it is through", dict(state="done")), ("he took the window himself and it waits", dict(state="waiting"))):
    pushed = []
    other = crewlook.Look(lambda **m: pushed.append(m), private=lambda hwnd: False, take=lambda hwnd: (other.rows([row("c", "coral", **{"hwnd": 8, **change})]) if other.late else None) or f"picture {hwnd}")
    other.run, other.panel, other.late = (lambda: None), True, False
    other.rows([row("c", "coral", hwnd=8)])
    other.shoot("c", other.mates["c"])
    other.rows([row("c", "coral", **{"hwnd": 8, **change})])
    other.send()
    ok(f"{what}: the picture that was not sent yet is not sent any more", pushed[-1]["rows"][0].get("thumb", "") == "", pushed[-1])
    other.rows([row("c", "coral", hwnd=8)])
    other.late = True
    other.shoot("c", other.mates["c"])
    other.send()
    ok(f"{what} while the picture is taken: thrown away", pushed[-1]["rows"][0].get("thumb", "") == "", pushed[-1])
look.look(False)
time.sleep(.3)
TAKEN.clear()
time.sleep(1.2)
ok("the page is closed: no more pictures", not TAKEN)

SENT.clear()
COVERED.add(7)
ok("he puts a window over it: the pointer goes to the edge, and nothing had to be asked for", until(lambda: of("cursor", who="b", away="covered")), SENT)
ok("and no corner of it is marked", until(lambda: of("hold", who="b") and of("hold", who="b")[-1]["seen"] == [False] * 4), of("hold"))
COVERED.clear()
ok("it is back when the window is", until(lambda: of("cursor", who="b") and of("cursor", who="b")[-1]["away"] == ""))
WINDOWS[7] = (140, 160, 800, 600)
ok("he moves the window: its mark and the pointer go along", until(lambda: of("cursor", who="b")[-1]["x"] == 340 and of("cursor", who="b")[-1]["y"] == 260 and of("hold", who="b")[-1]["rect"][0] == 140), of("cursor")[-1])

SENT.clear()
look.rows([row(state="asks"), row("c", "coral", title="hotel", hwnd=8)], took=3000)
ok("what it needs stands on the pointer in words", of("cursor", who="b")[-1]["says"] == "asks you" and of("cursor", who="b")[-1]["state"] == "asks", SENT)
t = time.perf_counter()
look.stop("c")
ok("one is stopped: its pointer is told to go within a hundredth of a second", of("cursor", who="c", gone=True) and time.perf_counter() - t < .01 and not of("cursor", who="b", gone=True), SENT)
look.point("c", 1, 1, True)
ok("nothing comes after it", not of("cursor", who="c", down=True))
look.rows([row("d", "blue", title="trains")], took=3500)
ok("the colour takes another part: the old pointer goes", of("cursor", who="b", gone=True) and until(lambda: of("crew") and [r["id"] for r in of("crew")[-1]["rows"]] == ["d"]))

for touched, want in ((0, 0), (2, 2), (None, None)):
    SENT.clear()
    look.rows([row("d", "blue", title="trains", state="done", says="")], took=4000)
    look.over(4200, touched, "The trip is planned.", result=dict(title="Trip", columns=["A", 1], rows=[["<b>x</b>", 2]] * 500))
    last = of("crew")[-1]
    ok(f"the end: what it did, how long, and his mouse as it was counted ({touched})", last["over"] and last["took"] == 4200 and last["touched"] == want and last["text"] == "The trip is planned." and len(last["result"]["rows"]) == 200 and last["result"]["columns"] == ["A", "1"], last)
ok("afterwards nothing runs any more", until(lambda: not [t for t in threading.enumerate() if t.name == "crewlook"]))

rows = [row(says="reads prices", n=3), row("c", "coral", title="hotel", state="asks"), row("g", "green", title="invite", state="done")]
ok("how far one is, said in one breath", crewlook.one(rows[0]) == "Blue, flights: reads prices, step 3 of 4.", crewlook.one(rows[0]))
ok("who is working: whoever needs him comes first", crewlook.all_of(rows).startswith("Coral, hotel: asks you, step 1 of 4.") and "Green, invite: done." in crewlook.all_of(rows), crewlook.all_of(rows))
ok("nobody is", crewlook.all_of([]) == "Nobody is at work")
ok("unknown state in all_of does not raise", crewlook.all_of([{"id": "1", "name": "blue", "state": "paused", "says": "waiting"}]) == "Blue: waiting.")
mixed_states = crewlook.all_of([
    {"id": "1", "name": "teal", "state": "paused", "says": "on hold"},
    {"id": "2", "name": "amber", "state": "stopped"},
    {"id": "3", "name": "blue", "state": "working", "says": "typing"},
    {"id": "4", "name": "coral", "state": "asks"},
])
ok("all_of orders asks before working and stopped before unknown state", mixed_states.index("Coral") < mixed_states.index("Blue") < mixed_states.index("Amber") < mixed_states.index("Teal"), mixed_states)
ok("all_of empty returns tongue.bar message", crewlook.all_of([]) == tongue.bar("Nobody is at work"))
first_name, first_tone = next(iter(crewlook.TONES.items()))
orig_his, orig_film = crewlook.his, crewlook.stage.film
crewlook.his, crewlook.stage.film = (lambda: []), (lambda: None)
try:
    for idx, label in ((6, "Glance.go wraps pressed tone index 6 to first tone"), (0, "Glance.go selects first tone for pressed index 0")):
        pushed, stop_calls = [], [False, True]
        g = object.__new__(crewlook.Glance)
        g.push, g.windows, g.works = (lambda **m: pushed.append(m)), {1: 7}, (lambda hwnd: False)
        g.halted, g.pressed, g.of, g.shown, g.through = (lambda: stop_calls.pop(0) if stop_calls else True), (idx, (100, 100, 140, 140)), idx + 100, {}, set()
        g.go()
        draws = [m for m in pushed if m.get("k") == "cursor" and not m.get("gone")]
        ok(label, len(draws) == 1 and draws[0]["name"] == crewlook.named(first_name) and draws[0]["tone"] == first_tone, draws)
finally:
    crewlook.his, crewlook.stage.film = orig_his, orig_film
ok("the first sentence", crewlook.opening(["flights", "hotel", "budget"]) == "3 at once: flights, hotel, budget.", crewlook.opening(["flights", "hotel"]))
tongue.use("de")
ok("in his language, also the name", crewlook.one(rows[1]) == "Koralle, hotel: fragt dich, Schritt 1 von 4." and crewlook.who(rows[0]) == "Blau, flights" and crewlook.opening(["Flug", "Hotel"]) == "2 auf einmal: Flug, Hotel.", (crewlook.one(rows[1]), crewlook.opening(["Flug", "Hotel"])))
print("crew look: all good" if not bad else f"{bad} wrong")
sys.exit(bool(bad))
