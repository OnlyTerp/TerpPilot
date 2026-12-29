"""The whole program without its bar, for lab/crew_arena.py: requests go in as if he had typed them, cards and results come out. ARENA_MATES: 0 keeps the crew off, more is how many it may have. Same lines as single.py."""
import json, os, queue, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve(); sys.path[:0] = [str(HERE.parents[2] / "src")]; os.environ.setdefault("TERPPILOT_LAB", "arena")
OUT, gate, MATES = sys.stdout, threading.Lock(), int(os.environ.get("ARENA_MATES", "0")); sys.stdout = sys.stderr


def tell(**x):
    with gate: OUT.buffer.write(json.dumps(x, default=str).encode() + b"\n"); OUT.flush()


def main():
    import app, parts
    # The brain is the only thing that this run chooses. No voice, no ears, nothing that asks the internet by itself.
    now = parts.NOW = parts.read("none"); now["voice"]["use"], now["ears"]["use"] = "none", "off"; now["brain"] = parts.mind(json.loads(os.environ["ARENA_BRAIN"]) | (dict(slots=MATES) if MATES else {}), 0, parts.FILE); now["thinker"] = dict(now["brain"])
    results, at = queue.Queue(), lambda: time.time_ns() / 1e6

    def push(**m):
        kind = m.get("t")
        if kind == "hold": card = m.get("card") or m; tell(may=str(card.get("of") or m.get("of") or ""), what=str(m.get("what") or card.get("what") or m.get("text") or m)[:600], who=str(m.get("who") or card.get("who") or ""), card={k: str(v)[:200] for k, v in m.items()}, t=at())
        elif kind == "result": results.put(m)
        tell(note=kind, t=at(), **{k: str(v)[:400] for k, v in m.items() if k not in ("t", "pic", "thumb")})
    data = Path(os.environ["TERPPILOT_DATA"]); (data / "calls").mkdir(parents=True, exist_ok=True); s = app.Session(push, None, data / "calls"); goals = queue.Queue()
    if hasattr(s, "crew_mode"): s.crew_mode = "auto" if MATES else "off"

    def listen():
        for line in sys.stdin:
            x = json.loads(line)
            if "stop" in x: s.stop()
            elif "yes" in x: threading.Thread(target=s.clicked, args=(x["ok"], x["yes"] or None), daemon=True).start()
            elif "say" in x: threading.Thread(target=lambda text=x["say"]: tell(said=text, came=s.written(text)), daemon=True).start()
            else: goals.put(x)
        goals.put(dict(quit=1))
    threading.Thread(target=listen, daemon=True).start(); tell(ready=True)
    while "goal" in (x := goals.get()):
        start = time.perf_counter()
        try:
            while not results.empty(): results.get()
            s.written(x["goal"]); crew = getattr(s, "crew", None); last = None          # as if he had typed it into the bar and pressed Enter
            while getattr(s, "crew", None):
                rows = [(w.id, w.name, w.title, w.state, w.n, w.says) for w in crew.status()]
                if rows != last: last = rows; tell(note="rows", t=at(), rows=rows)
                time.sleep(.02)
            m = {}
            try: m = results.get(timeout=3)
            except queue.Empty: pass
            while not results.empty(): m = results.get()
            tell(end=m.get("status", "none"), say=m.get("text", ""), crew=bool(crew), mates=crew and [vars(w) for w in crew.status()], ms=round(1000 * (time.perf_counter() - start)))
        except Exception as e:
            import traceback; tell(end="error", say=repr(e)[:300], why=traceback.format_exc()[-1500:])
    s.close(); tell(note="closed"); os._exit(0)


if __name__ == "__main__": main()
