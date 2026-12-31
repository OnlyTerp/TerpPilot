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
# 36,450 until 0.5.5, when it had grown to 38,342. Since then what is for one kind of job is told with the requests that are about it (IN_SHORT in host.py). What only counts over a folder, his project or a chat is told there, see around() in those files
for kind, most in dict(short=32_000, json=32_000, small=16_200).items(): check(f"the instructions, {kind}: {told[kind]:,} characters, at most {most:,}", 5000 < told[kind] <= most, told)
# Every block has its own ceiling, a little above what it was on 2026-12-30, so that whoever makes one longer or adds one sees it here, and not somebody else later in the sum. Raise or add the line of your own block only, and say in the commit what every request gets for it.
# Before you do: does it count for everybody, or in one program or for one kind of job? Then it belongs into around(), into IN_SHORT, or into a BRIEF, and costs nothing here
OWN = dict(SYSTEM=2_800, DESK=5_730, SOME=320, fits=1_360, about=950)
BLOCKS = dict(jobs=70, quiz=115, playtest=265, formcheck=220, backup=95, callnotes=120, roblox=35, captions=100, skills=80, lesson=110, teach=205, pins=120, lists=125, draw=2_100, agents=3_050, workers=1_220, meetings=145, fixit=115, space=120, chores=120, system=2_750, follow=110, guide=1_070, pickers=1_070, bulk=760,
              surf=240, reader=450, redpen=80, papers=120, weather=105, privacy=285, agenda=70, tweaks=120, programs=120, tunes=120, ease=390, pdfform=120, trail=230, sitesearch=90, results=285, gather=270, sift=315, checkout=230, tabkeeper=325)
SHORTS, FULL = dict(strokes=380, habits=630, media=460, listen=365), dict(strokes=2_400, habits=2_650, media=2_930, listen=1_470)       # what every request carries of these, and what one that is about them does
brief = lambda text: len(cost.wording(text, True)); parts_ = cost.addons(); used = {n: brief(cost.cleandoc(a.PROMPT)) for n, a in parts_.items() if a.PROMPT and n not in SHORTS}
used |= {n: brief(cost.cleandoc(parts_[n].SHORT)) for n in SHORTS}; own = dict(SYSTEM=brief(pilot.SYSTEM), DESK=brief(pilot.DESK), SOME=len(cost.host.SOME), fits=sum(len(line) + 3 for n, line in cost.host.FITS if n not in SHORTS), about=len(cost.parts.about(cost.parts.read("none"))))
check("the parts told in short are the ones listed here", set(SHORTS) == set(cost.host.IN_SHORT) == set(FULL), cost.host.IN_SHORT)
long_ = {n: f"{size:,} of {(OWN | BLOCKS | SHORTS).get(n, 0):,}" for n, size in {**used, **own}.items() if size > (OWN | BLOCKS | SHORTS).get(n, 0)}
check("no block is longer than its owner said", not long_, long_)
late = {n: brief(cost.host.Host.manual(Fake(addons=parts_), n)[1]) for n in FULL}
check("nor what comes along with a request that is about one of them", all(late[n] <= FULL[n] for n in FULL), late)
check("and none is counted nowhere", told["short"] - sum(used.values()) - sum(own.values()) < 2 * len(used) + 60, (told["short"], sum(used.values()), sum(own.values())))
print(f"room left: {32_000 - max(told['short'], told['json']):,} characters")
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
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
