"""Which Claude session runs in which pane of Tern: the same answer as from psutil's parents() for each pair, from one list of all programs per look.
psutil's own code runs here as on Windows, over a made-up PC. No window, no agent, no model.

    python lab/tern_parents_test.py
"""
import copy, random, sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32":          # for lab/elsewhere.py: what agents.py takes from Windows while it loads
    import types, native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
    sys.modules["_winapi"] = types.ModuleType("_winapi"); sys.modules["_winapi"].__getattr__ = lambda name: lambda *a: 0
import psutil
import agents, habits
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Endless(Exception):
    """psutil goes round and round: two programs, each the parent of the other, that began in the same moment."""


PC, SHUT, N, AFTER = {}, set(), Counter(), []          # number: (its parent's, when it began); those Windows says nothing about; what was asked; what happens right after the list was made


class OnWindows:
    """What psutil asks Windows about one program."""
    def __init__(self, pid): self.pid = pid

    def create_time(self, **_):
        if self.pid not in PC: raise psutil.NoSuchProcess(self.pid)
        if self.pid in SHUT: raise psutil.AccessDenied(self.pid)
        return PC[self.pid][1]

    def ppid(self):          # _pswindows.py: ppid_map()[self.pid], and that is a list of all programs
        N["lists"] += 1
        if N["lists"] > 500: raise Endless
        if self.pid not in PC: raise psutil.NoSuchProcess(self.pid)
        return PC[self.pid][0]


def programs():
    N["lists"] += 1
    out = [(pid, over, "x.exe") for pid, (over, _) in PC.items()]
    for change in AFTER: change()
    return out


def was(pane, session):
    """What agents.py asked for each pair."""
    N.clear()
    try: return any(p.pid == pane for p in psutil.Process(session).parents())
    except psutil.Error: return False


def lists(panes, sessions):
    return [dict(app="claude", ok=True, rows=[dict(app="claude", id=f"c{i}", title=f"Chat {i}", _pid=pid, status="idle", state="idle") for i, pid in enumerate(sessions)]),
            dict(app="tern", ok=True, rows=[dict(app="tern", id=f"p{i}", title=f"Pane {i}", by="claude", _pid=pid, status="idle", state="idle", _binding=i) for i, pid in enumerate(panes)])]


def joined(got): return {r["id"]: r["_tern"]["id"] for r in got[0]["rows"] if r.get("_tern")}, [r["id"] for r in got[1]["rows"]]


def look(panes, sessions): got = lists(panes, sessions); N.clear(); agents.Agents.hosted(got); return joined(got)


def wanted(panes, sessions):
    """One to one, or not at all."""
    pairs = [(p, s) for p, pane in enumerate(panes) for s, session in enumerate(sessions) if pane and session and (pane == session or was(pane, session))]
    of = Counter(p for p, _ in pairs); pairs = [(p, s) for p, s in pairs if of[p] == 1]
    of = Counter(s for _, s in pairs); one = {f"c{s}": f"p{p}" for p, s in pairs if of[s] == 1}
    return one, [f"p{p}" for p in range(len(panes)) if f"p{p}" not in one.values()]


def pc(r):
    """Explorer, Tern with its shells and agents, agents elsewhere, and a good deal gone wrong."""
    PC.clear(); SHUT.clear(); AFTER.clear()
    PC.update({0: (0, 0.), 4: (0, 1.)}); number = iter(r.sample(range(8, 4000, 4), 60)); new = lambda over, born: (n := next(number), PC.update({n: (over, float(born))}))[0]
    top = new(4 if r.random() < .5 else 4004, 10); tern = new(top, 20); host = new(tern, 21) if r.random() < .7 else tern
    panes, sessions = [], []
    for i in range(r.randrange(1, 7)):
        shell = new(host if r.random() < .8 else top, 30 + i); between = new(shell, 40 + i) if r.random() < .3 else shell; claude = new(between, 40 + i)
        sessions.append(claude if r.random() < .95 else 0)
        if r.random() < .85: panes.append(r.choice([shell, shell, shell, claude, host, 0]))
    for pid in list(PC)[2:]:
        x = r.random()
        if x < .05: del PC[pid]                                                 # it has ended
        elif x < .10: PC[pid] = r.choice(list(PC)), r.choice([5., 35., 99.])     # its number belongs to another program now
        elif x < .13: PC[pid] = r.choice(list(PC)), PC[pid][1]                   # loops, also of programs that began together
        elif x < .16: SHUT.add(pid)
    r.shuffle(sessions); return panes, sessions


def same_as_psutil(times=4000):
    r, found, rounds, wrong = random.Random(7), 0, 0, []
    for _ in range(times):
        panes, sessions = pc(r)
        try: want = wanted(panes, sessions)
        except Endless: look(panes, sessions); rounds += 1; continue          # psutil never comes back from it; this does
        got = look(panes, sessions); found += len(got[0])
        if got != want: wrong.append((panes, sessions, dict(PC), got, want))
        if N["lists"] > 1: wrong.append(("lists", N["lists"]))
    check(f"{times} PCs, with programs that ended, numbers given out again, loops and refusals: the same pairs, {found} of them, and never more than one list", not wrong and found > times, wrong[:1] or found)
    check("programs that began together and are each other's parent: it ends", rounds > 0, rounds)


def counted():
    for n in (1, 6, 12):
        PC.clear(); SHUT.clear(); PC.update({0: (0, 0.), 8: (4, 10.), 12: (8, 20.), 16: (12, 21.)}); PC.update({100 + 8 * i: (16, 30. + i) for i in range(n)}); PC.update({104 + 8 * i: (100 + 8 * i, 50. + i) for i in range(n)})
        got = look([100 + 8 * i for i in range(n)], [104 + 8 * i for i in range(n)])
        check(f"{n} agents in Tern: each in its pane, one list of all programs", got == ({f"c{i}": f"p{i}" for i in range(n)}, []) and N["lists"] == 1, (got, N))
    look([104], [104]); check("the pane holds Claude itself: no list at all", N["lists"] == 0, N)
    look([], [104, 112]); check("no pane with Claude: no list at all", N["lists"] == 0, N)


def meanwhile(times=3000):
    """A program ends, or its number goes to a new one, right after the list was made: the answer is the one from before or the one from after."""
    r, wrong, moved = random.Random(3), [], 0
    for _ in range(times):
        panes, sessions = pc(r); SHUT.clear(); panes, sessions = panes[:1], sessions[:1]; before = dict(PC); pid = r.choice(list(PC)[2:])
        def change(): PC.pop(pid) if gone else PC.update({pid: (new, 200.)})
        gone, new = r.random() < .5, r.choice(list(PC))
        try:
            first = wanted(panes, sessions); change(); then = wanted(panes, sessions); PC.clear(); PC.update(before)
        except Endless: continue
        AFTER.append(change); got = look(panes, sessions); moved += first != then
        if got not in (first, then): wrong.append((panes, sessions, before, pid, got, first, then))
    check(f"something changes during the look, {moved} times to another answer: never a third one", not wrong and moved > 20, wrong[:1] or moved)


def between_two_looks():
    """His yes belongs to the pane he saw. Nothing of the first look may help the second."""
    PC.clear(); SHUT.clear(); AFTER.clear(); PC.update({0: (0, 0.), 8: (4, 10.), 12: (8, 20.), 100: (12, 30.), 108: (12, 31.), 104: (100, 50.)}); a = agents.Agents.__new__(agents.Agents); a.veiled = lambda _: False
    def looks(**_): got = lists([100, 108], [104]); agents.Agents.hosted(got); return got
    a.look = looks; chosen = copy.deepcopy(looks()[0]["rows"][0])
    check("nothing changed: the same agent in the same pane", chosen["_tern"]["id"] == "p0" and (a.still_open(chosen) or {}).get("_tern", {}).get("id") == "p0", chosen)
    PC[104] = (108, 60.); check("it runs in the other pane now: not the one he chose", a.still_open(chosen) is None)
    PC[104] = (8, 60.); check("it runs outside Tern now", a.still_open(chosen) is None)
    PC[104] = (100, 50.); PC[100] = (12, 70.); check("the number of its pane belongs to a younger program", a.still_open(chosen) is None)
    del PC[100]; check("its pane has ended", a.still_open(chosen) is None)
    PC[100] = (12, 30.); check("and as it was", a.still_open(chosen) is not None)


def spinner_amount_in_form():
    import effects
    amt = {"role": "Spinner", "label": "Amount", "value": "500"}
    btn = {"role": "Button", "label": "Pay"}
    near = effects.form([amt, btn], btn)
    card = effects.card('Press "Pay"', btn, [amt, btn], title="Bank", around="Total fee: $1.50", label="Pay")
    check("a Spinner amount box belongs to its form and prevents a fee from becoming the total",
          near == [amt] and card.get("sums") is True and card.get("cost") == ""
          and "Amount: 500" in card["lines"] and "Total fee: $1.50" in card["lines"],
          (near, card))


with patch.multiple(psutil, WINDOWS=True, LINUX=False, POSIX=False, _LOWEST_PID=0), patch.object(psutil._psplatform, "Process", OnWindows), patch.object(habits, "programs", programs):
    same_as_psutil(); counted(); meanwhile(); between_two_looks()
spinner_amount_in_form()
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
