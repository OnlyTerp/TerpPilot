"""The thinker is made anew now and then, after a few pictures or a failure. What he asks in that moment is still answered once, by the old one, and that one is closed after it.

    python lab/afresh_test.py        with stand-ins for the models. No window
"""
import sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else str(seen)[:400], flush=True)
def until(ok, wait=5):
    end = time.time() + wait
    while time.time() < end and not ok(): time.sleep(.005)
    return ok()


class Mind:
    """Says one word after the other, and breaks off when it is closed, as every model that is reached over HTTP."""
    def __init__(self): self.dead, self.begun, self.go = False, threading.Event(), threading.Event()
    def gone(self): return self.dead
    def close(self): self.dead = True; self.go.set()
    kill = close
    def ask(self, text, on_text=None, picture=None):
        on_text("Because "); self.begun.set(); self.go.wait(5)
        if self.dead: raise RuntimeError("the connection was closed")
        on_text("it rains."); return dict(final="Because it rains.")


class Quiet(app.Session):
    active, alone, mode, state, pictures, searcher, voice = "why is that", True, "", "live", 0, None, None
    host, memory, terppilot = Fake(addons={}), Fake(general=lambda *a: []), Fake(window=None, gone=lambda: False)
    def __init__(self): self.said, self.voice = [], Fake(flow=lambda: self.said.append)
    def push(self, **m): pass
    def speak(self, text): pass
    def new_thinker(self): making.set(); ready.wait(5); m = Mind(); m.go.set(); return m


making, ready = threading.Event(), threading.Event()
s = Quiet(); s.thinker = old = Mind(); got = []
new = threading.Thread(target=s.renew, daemon=True); new.start(); making.wait(5)
asks = threading.Thread(target=lambda: got.append(s.think("why is that", [], None)), daemon=True); asks.start(); old.begun.wait(5)
ready.set(); until(lambda: s.thinker is not old); time.sleep(.3); early = old.dead
old.go.set(); asks.join(5); s.active = None; new.join(5)
check("a new thinker is ready while the old one still answers: that answer is not cut off", not early and got == ["Because it rains."], (early, got))
check("and none of it is said twice", s.said == ["Because ", "it rains."], s.said)
check("the next question goes to the new one, and the old one is closed", s.thinker is not old and not s.thinker.gone() and old.dead and not new.is_alive())
# ---- what he asks for is done to the text he marked, and is not typed over it
import rewrite
for said, text, want in (("change the day to Friday", "See you tomorrow at the office then.", True), ("change the date to Friday", "Dinner is tonight at my place, bring wine.", True), ("fix the day", "See you tomorrow at the office then.", True), ("change the day to Friday", "See you on Monday at the office then.", True),
                         ("change the time to six", "Let's meet at 5 in the lobby.", True), ("change the time to six", "Let's meet at five in the lobby.", True), ("change the time to six", "Let's meet at noon in the lobby.", True), ("change the time to six", "We leave at half past five, as always.", True),
                         ("change the time to six", "Let's meet at 5 pm in the lobby.", True), ("change the time to six", "I have five apples and 3 pears in the lobby.", False), ("change the day to Friday", "I have five apples in the lobby.", False)):
    check(f"{said!r} about {text!r} is {'an order' if want else 'text to type'}", rewrite.order(said, text) is want)
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
