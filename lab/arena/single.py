"""Today's TerpPilot, for lab/crew_arena.py: one pair of hands, one job after the other. A process of its own, told what to do line by line.
in: {"goal"}, {"stop"}, {"yes": id, "ok": true}, {"quit"}     out: {"ready"}, {"may": id, "what", "who"}, {"end", "say"}, {"note"}"""
import json, os, queue, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve(); sys.path[:0] = [str(HERE.parents[2] / "src")]
OUT, gate = sys.stdout, threading.Lock(); sys.stdout = sys.stderr


def tell(**x):
    with gate: OUT.buffer.write(json.dumps(x, default=str).encode() + b"\n"); OUT.flush()


def main():
    import page                       # before anything else loads comtypes, see app.py
    import app, parts, native
    from brain import make; from desktop import Desktop; from hands import Hands; from pilot import DESK, LOCAL_TURNS, SYSTEM, TerpPilot
    setup = dict(brain=parts.mind(json.loads(os.environ["ARENA_BRAIN"]), 0, parts.FILE)); brain = make("brain", SYSTEM + DESK, setup=setup); hands = Hands("terppilot-live"); hands.call("set_agent_cursor_enabled", enabled=False)
    desktop = Desktop(hands, eyes=app.LazyEyes(lambda text: None)); asked, orders, talk = {}, queue.Queue(), []

    def approve(what, chosen=False):
        id = len(asked) + 1; asked[id] = queue.Queue(); tell(may=id, what=str(what), who="", t=time.time_ns() / 1e6); ok = asked[id].get(); return ok
    L = TerpPilot(hands, brain, approve, lambda kind, **f: tell(note=kind, t=time.time_ns() / 1e6, **{k: str(v)[:300] for k, v in f.items()})); L.services = dict(pc=app.Session.__new__(app.Session).pc)

    def listen():
        for line in sys.stdin:
            x = json.loads(line)
            if "stop" in x: L.halted = True; brain.drop(); [q.put(False) for q in asked.values()]
            elif "yes" in x: asked[x["yes"]].put(x["ok"])
            else: orders.put(x)
        orders.put(dict(quit=1))
    threading.Thread(target=listen, daemon=True).start(); tell(ready=True)
    while "goal" in (x := orders.get()):
        start = time.perf_counter()
        try: r = L.run(x["goal"], desktop.current(), LOCAL_TURNS, desktop, talk)
        except Exception as e: tell(end="error", say=repr(e)[:600]); continue
        talk = (talk + [f"user: {x['goal']}", f"assistant: {r['say']}"])[-6:]; tell(end=r["status"], say=r["say"], steps=len(r["steps"]), calls=r["calls"], repairs=r["repairs"], first=r["first_action_ms"], ms=round(1000 * (time.perf_counter() - start)), why=r.get("why"))
    desktop.watching = False; brain.close(); hands.close(); os._exit(0)


main()
