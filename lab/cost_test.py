"""What a request costs in text stays what it is: the instructions, the first question and those after it are measured with lab/cost.py and may not grow past a ceiling a little above what they were on 2026-12-25.
Whoever means them to grow raises the ceiling here, and says what that is worth. Then what is counted as told, and when a planner gets a clean conversation. No model, no window.

    python lab/cost_test.py
"""
import queue, sys, threading
from types import SimpleNamespace as Fake
import cost
import app, bars, brain, pilot
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


# ---- how long it is ------------------------------------------------------------
told, asked = cost.measure()
# 36,000 and 16,000 until 0.5.4. Worth 2 lines for his own game or site, one each for notes of a call, Roblox Studio and showing a window in a call. What only counts over a folder, his project or a chat is told there, see around() in those files
for kind, most in dict(short=36_450, json=36_450, small=16_200).items(): check(f"the instructions, {kind}: {told[kind]:,} characters, at most {most:,}", 5000 < told[kind] <= most, told)
MOST = {("form", False): (3450, 3200, 3550), ("long", False): (6250, 6000, 6350), ("page", False): (7550, 7250, 7650), ("form", True): (3450, 450, 550), ("long", True): (6250, 450, 550), ("page", True): (7550, 350, 550)}
for (name, slow), most in MOST.items():
    n = [len(asked[name, slow][i]) for i in (0, 1, 4)]
    check(f"{name}, {'at home' if slow else 'quick'}: {n[0]:,} to begin with, {n[1]:,} after a step, {n[2]:,} for a later request", all(100 < a <= b for a, b in zip(n, most)), (n, most))
check("the parts together are all of it", all(sum(cost.split(p).values()) == len(p) for x in asked.values() for p in x) and not any(cost.split(p)["the rest"] for x in asked.values() for p in x))
check("at home the notes, the other windows and the player are told once and not again while nothing changes there", all(not any(cost.split(p)[k] for k in ("notes", "other windows", "now, playing, sound")) for (_, slow), x in asked.items() if slow for p in x[1:]))

# ---- what a service or a server keeps of it only helps while it begins the same way ---------
for kind in told:
    text = cost.instructions(kind); lines = [x.strip() for x in text.split("\n") if len(x.strip()) > 20]
    check(f"{kind}: letter for letter the same each time, no clock in it, and no line twice", text == cost.instructions(kind) and app.NOW not in text and "Now: " not in text and len(lines) == len(set(lines)), [x for x in lines if lines.count(x) > 1])


class Server(brain.OpenBrain):
    """Keeps what would go over the wire."""
    def read(self, t): self.wire.append([dict(m) for m in self.talk]); t.add('{"do":"answer","say":"ok"}\n')
b = Server("m", "rules", "http://127.0.0.1:9/v1", client=Fake()); b.wire = []; [b.ask(f"question {i}") for i in range(4)]
check("each question goes out behind exactly what went out before it", all(b.wire[i + 1][:len(b.wire[i])] == b.wire[i] for i in range(3)))

# ---- what counts as told --------------------------------------------------------
class Slow(cost.Asked):
    def ask(s, *a, **k): s.go.wait(5); return super().ask(*a, **k)
b = Slow(False, [cost.END] * 3); b.go = threading.Event(); l = pilot.TerpPilot(None, b, lambda *a: False); l.sent = 0; l.window = Fake(painted={})
one, two = queue.Queue(), queue.Queue(); first = threading.Thread(target=l.think, args=("a" * 100, one)); first.start()
while l.posed is not one: pass
two.unwanted = True; second = threading.Thread(target=l.think, args=("b" * 5000, two)); second.start(); b.go.set(); first.join(5); second.join(5)
check("a question that was given up before it was put does not count as told", b.asked == ["a" * 100] and l.sent == 100, (len(b.asked), l.sent))
l.think("c" * 50, queue.Queue()); check("the next one does", l.sent == 150, l.sent)


# ---- when it begins anew ------------------------------------------------------------
def renewed(calls, sent=0, times=30, goals=0):
    """After which of these requests a clean planner was asked for."""
    class Over(BaseException): pass
    class Session(Fake):
        latest = None
        begun = None                    # each request arrives whole
        speech_cut, voice_app = 0, None
        chess_revision, chess_report = 0, ""
        takes = app.Session.takes
        from_phone, status_visible, planner_talk, resumed_scope = app.Session.from_phone, app.Session.status_visible, app.Session.planner_talk, None
        doubt, took_for, doubted, took = app.Session.doubt, app.Session.took_for, app.Session.doubted, app.Session.took

        def log(self, kind, **fields):
            if kind == "result" and fields["status"] != "answer":
                raise AssertionError(fields)    # an internal error also counts as a call

    left, at = list(range(times)), []
    def get():
        if not left: raise Over
        left.pop(); return 1, "Which one is it", [], None
    s = Session(jobs=Fake(get=get), epoch=1, state="live", active=None, alone=False, pending=None, asked=(0, 0), wrote=0, goals=goals, push=lambda **m: None, desktop=Fake(current=lambda: None), lane=threading.RLock(), rests=lambda: None, tell=lambda x: None, done_quietly=lambda *a: None, offers=lambda *a: {}, only_shown=lambda *a: None,
             terppilot=Fake(bars=bars.Bars(), run=lambda *a, **k: dict(status="answer", say="This one.", steps=[], total_ms=9, **(dict(calls=calls) if calls is not None else {})), sent=sent, brain=Fake(long=1000), shown=None, clock=[]), host=Fake(addons={}, noted=lambda *a: None, shown=0))
    def refresh(): at.append(times - len(left)); s.goals = s.terppilot.sent = 0
    s.refresh = refresh
    try: app.Session.carry_out(s)
    except Over: return at
check(f"a planner that was asked {app.FRESH} times gets a clean memory, as before", renewed(1) == [app.FRESH], renewed(1))
check("one that nobody asked anything keeps the one it has: it holds nothing yet, and a clean one would read all its instructions again", renewed(0, times=100) == [], renewed(0, times=100))
check("a request that broke off counts", renewed(None) == [app.FRESH], renewed(None))
check("and a talk that is too long ends also when the last requests needed no model", renewed(0, sent=2000) == [1], renewed(0, sent=2000))
check("as does one that is to be forgotten", renewed(0, goals=10 ** 6) == [1], renewed(0, goals=10 ** 6))

# ---- editor: multi-key chord with ctrl+d asks before sending its first key into a terminal ----
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import addons.editor.addon as editor_addon
_asked, _steps = [], []
def _ed_step(step, w):
    _steps.append(step)
    if step.get("careful"): raise PermissionError("no")
_ed = editor_addon.Addon(Fake(approve=lambda msg: _asked.append(msg) or False, step=_ed_step, desktop=None))
_vs = Fake(app="devenv.exe", title="Shop - Microsoft Visual Studio", text="Developer PowerShell", rows={}, term=None, at=dict(pid=9, window_id=90))
_vs.read = lambda: _vs
try: _res = _ed.serve(dict(do="editor", act="format"), _vs)
except PermissionError as e: _res = f"! {e}"
check("Visual Studio format with terminal open asks before sending ctrl+k",
      _res == "Nothing was pressed." and not _steps and len(_asked) == 1 and "ctrl K" in _asked[0],
      (_res, _steps, _asked))

print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
