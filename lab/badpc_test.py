"""Whole requests on a PC that behaves badly: it reads slowly, its controls get other numbers from one look to the next, a line comes in on top, a button lights up late, a press is lost,
a window closes and comes back, the result shows late. Each time the right thing has to happen, no more than once, and what he is told at the end has to be true.

    python lab/badpc_test.py                    the real planner and window on pretend programs, with a scripted model. No window
    python lab/badpc_test.py send 17            one of them with one seed, and all that happened

The time is made up as well: a look that takes four seconds costs none, and the same seed always gives the same day.
"""
import json, random, sys, time as real
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import knobs, native, pilot, saves
good, SEEDS = [], 12


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:1500]}", flush=True)


# ---- the time -------------------------------------------------------------------
class Clock:
    """Stands still but for sleep, and for what the pretend PC takes. Asking for it costs a little, so nobody who only looks at it waits for good."""
    def __init__(s): s.at = 1000.0
    def perf_counter(s): s.at += 2e-5; return s.at
    monotonic = perf_counter
    def time(s): return 1.8e9 + s.perf_counter()
    def sleep(s, n): s.at += max(n, 0)
    def __getattr__(s, name): return getattr(real, name)
clock = Clock()
for m in list(sys.modules.values()):
    if str(getattr(m, "__file__", "")).startswith(str(Path(pilot.__file__).parent)) and getattr(m, "time", None) is real: m.time = clock


# ---- the PC ---------------------------------------------------------------------
class Control:
    def __init__(s, role, label, on=None, inside=None, **k): s.is_, s.on, s.inside = dict(dict(enabled=True), role=role, label=label, **k), on, inside
    def __getattr__(s, name): return s.is_.get(name)


class Win:
    """One window. rows: its controls, top to bottom."""
    def __init__(s, title, *rows, of=0): s.title, s.rows, s.of, s.up, s.there = title, list(rows), of, True, True
    def row(s, label): return next((c for c in s.rows if c.label == label), None)


class PC:
    """Its driver and what Windows knows of its windows."""
    last = 1 << 28                          # no window of a real PC has such a number
    def __init__(s, seed, slow=(.05, .6), restless=True):
        s.dice, s.slow, s.restless, s.wins, s.due, s.did, s.seen, s.n, s.log, s.lose, s.noise, s.next = random.Random(seed), slow, restless, {}, [], [], {}, 0, [], 0, [], 0
    def open(s, win): PC.last += 1; s.wins[PC.last] = win; return PC.last
    def window(s, hwnd): return pilot.Window(s, 0, hwnd)
    def after(s, seconds, do): s.due.append((clock.at + seconds, len(s.due) + len(s.log), do))
    def go(s):
        """Everything that has happened by now."""
        while s.due and (first := min(s.due, key=lambda x: x[:2]))[0] <= clock.at: s.due.remove(first); first[2]()
    def settle(s): clock.at += 60; s.go()
    def takes(s, low, high): clock.at += s.dice.uniform(low, high); s.go()

    def call(s, what, **k):
        s.go(); no = lambda text: dict(ok=False, ms=1, text=text, data={}, image=None); ok = dict(ok=True, ms=1, text="", data={}, image=None); w = s.wins.get(k.get("window_id"))
        if what == "get_window_state":
            if not w or not w.there or not w.up: return no("window not found")
            if s.restless and clock.at > s.next:       # what comes and goes above everything else, so that all numbers move
                s.next = clock.at + s.dice.uniform(1, 9); s.noise = [Control("Text", f"Tip {n}") for n in range(s.dice.randint(0, 3))]
            now, need = [*s.noise, *w.rows], 1000 * s.dice.uniform(*s.slow)
            late = need > k["timeout_ms"]; now = now[:len(now) // 2] if late else now       # it ran out of time: a part of the window, and it looks like all of it
            s.n += 1; s.seen = {s.n: now}
            rows = [dict(c.is_, element_index=i, parent_index=now.index(c.inside) if c.inside in now else None) for i, c in enumerate(now)]
            title = w.title; clock.at += min(need, k["timeout_ms"]) / 1000            # it shows how the window was when the look began
            return dict(ok, data=dict(snapshot_id=f"s{s.n}", tree_markdown="", elements=rows, window_title=title, app_name="orders.exe", **(dict(truncation_reason="timeout") if late else {})))
        if what in ("click", "set_value"):
            snap, _, i = k["element_token"].partition(":"); c = s.seen.get(int(snap[1:]), [])[int(i):][:1]
            s.takes(.01, .15)
            if not w or not w.up or not c or c[0] not in w.rows: return no("that element is gone")
            c = c[0]; s.log.append((round(clock.at, 2), what, c.label, k.get("value")))
            if not c.enabled: return no("that element is disabled")
            if what == "set_value": c.is_["value"] = k["value"]; c.on and c.on(); return ok
            if s.lose: s.lose -= 1; s.log.append("  and that press was lost"); return ok
            c.on and c.on(); return ok
        return ok
pc = None


def enum(do, _): [do(h, 0) for h, w in list(pc.wins.items()) if w.up]; return 1
def up(h): pc.go(); w = pc.wins.get(getattr(h, "value", h)); return bool(w and w.up)
def free(h): return up(h) and not any(w.of == getattr(h, "value", h) and w.up and w.there for w in pc.wins.values())
class User:
    """The part of Windows that knows these windows."""
    IsWindow = staticmethod(lambda h: up(h)); IsWindowVisible = staticmethod(lambda h: up(h) and pc.wins[getattr(h, "value", h)].there); IsWindowEnabled = staticmethod(free); IsHungAppWindow = staticmethod(lambda h: 0)
    EnumWindows = staticmethod(enum); GetForegroundWindow = staticmethod(lambda: 0); IsIconic = staticmethod(lambda h: 0)
    def __getattr__(s, name, u=native.u): return getattr(u, name)
native.u = User(); native.PROC = lambda f: f
native.home = lambda h: (pc.wins.get(h) or Fake(of=0)).of
native.title = lambda h: (pc.wins.get(h) or Fake(title="")).title
native.message = lambda h: (" ".join(c.label for c in pc.wins[h].rows if c.role == "Text"), [c.label for c in pc.wins[h].rows if c.role == "Button"])
native.says = lambda h: not any(c.role in ("Edit", "ComboBox", "ListItem") for c in pc.wins[h].rows)
native.table, native.options, native.press, native.parts = lambda h: 0, lambda h, rows: {}, lambda *a: False, lambda h: []
knobs.put, saves.written = lambda window, row, value: False, lambda h: None


class Desk:
    """The windows of this PC, as desktop.py would tell them."""
    seen, numbers, front = {}, {}, None
    def windows(s): return [dict(window_id=h, pid=0, app_name="orders.exe", title=w.title, minimized=False) for h, w in reversed(pc.wins.items()) if up(h) and w.there]
    def known(s, h): return pc.window(h) if h and up(h) and pc.wins[h].there else None
    def current(s): return next((pc.window(x["window_id"]) for x in s.windows()), None)
    def describe(s, w=None): return "Open windows:\n" + "\n".join(json.dumps(dict(window=x["window_id"], title=x["title"], current=bool(w and w.at["window_id"] == x["window_id"]))) for x in s.windows())
    def view(s, n, show=False):
        if made := s.known(n): return made
        raise pilot.Stop(f"there is no window {n}")
    def titled(s, *a): return None
    def __getattr__(s, name): return lambda *a, **k: None


class Model:
    """Thinks for a while, meanwhile the PC goes on, and then writes what plan() makes of the window as it was told."""
    long, name, short, slow, dropped, careful = 10 ** 9, "m", False, True, False, False
    def __init__(s, plan): s.plan, s.asked, s.turn, s.wrong = plan, [], 0, None
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text); s.turn += 1
        try: steps = s.plan(s, text)
        except Exception as e: s.wrong = repr(e); steps = [dict(do="fail", say="the test itself broke")]
        pc.log.append((round(clock.at, 2), "MODEL", text.partition("\n")[0][:300] if s.turn > 1 else "", steps)); pc.takes(.4, 2.5)
        for x in steps: on_text(json.dumps(x) + "\n")
        return {}
    def id(s, name, inside=None):
        """The number a control had when the window was told."""
        rows = s.job.window.rows if s.job.window else {}
        return next((i for i, r in rows.items() if r.get("label") == name and (inside is None or (rows.get(r.get("parent_index")) or {}).get("label") == inside)), None)
    def shows(s, words): return s.job.window is not None and words in s.job.window.text
    def drop(s): return True
    def gone(s): return False


def job(p, goal, hwnd, plan, desk=True, yes=True, turns=7):
    """One request: how it ended, and the model."""
    m, asked = Model(plan), []
    it = m.job = pilot.TerpPilot(p, m, lambda what, *a: (asked.append(what), clock.sleep(p.dice.uniform(.5, 4)), p.go(), yes)[-1]); m.yes = asked
    r = it.run(goal, p.window(hwnd), turns, Desk() if desk else None)
    p.log.append((round(clock.at, 2), "END", r["status"], r["say"])); return r, m


click, put, done = lambda id: dict(do="click", id=id), lambda id, v: dict(do="set", id=id, value=v), lambda say, *x: dict(do="done", expect=list(x), say=say)


# ---- what he asks for -------------------------------------------------------------
def send(p, bad):
    """A form: Send lights up once a name is in, and then says that it was sent."""
    sent = []; w = Win("Orders", Control("Edit", "Customer", value=""), Control("Button", "Send"), Control("Button", "Close"), Control("Text", "New order"))
    def go(): sent.append(w.row("Customer").value); p.after(p.dice.uniform(*((.8, 6) if "late" in bad else (0, .4))), lambda: w.rows.append(Control("Text", "Order 7 is on its way")))
    w.row("Send").on = go
    if "off" in bad: w.row("Send").is_["enabled"] = False; w.row("Customer").on = lambda: p.after(p.dice.uniform(.05, .7), lambda: w.row("Send").is_.update(enabled=True))
    p.lose = "lost" in bad
    def plan(m, text):
        if m.shows("on its way"): return [done("The order is sent.", dict(shows="on its way"))]
        if m.turn == 1: return [put(m.id("Customer"), "Ada"), click(m.id("Send")), done("The order is sent.", dict(shows="on its way"))]
        if "was pressed already" in text: return [dict(do="ask", say="I pressed Send, but I cannot see whether the order went out. Should I press it again?")]
        if "disabled" in text or "Send" in text.partition("\n")[0] or m.turn < 4: return [click(m.id("Send")), done("The order is sent.", dict(shows="on its way"))]
        return [dict(do="fail", say="I cannot see whether it was sent.")]
    r, m = job(p, "Fill in Ada as the customer and send the order", p.open(w), plan)
    p.settle(); return r, m, sent, ["Ada"], ["Ada"] * (not {"lost", "crawls"} & set(bad))        # where half of the window is missing in every look, nobody can promise more than that nothing wrong is said


PRESSES = {"Send"}
CASES = dict(send=(send, ["", "late", "off", "lost", "off late", "slow", "slow late", "crawls"]))


def run(name, bad, seed):
    global pc
    clock.at = 1000.0; pc = p = PC(seed, (.05, .5) if not {"slow", "crawls"} & set(bad.split()) else (.8, 2.8) if "slow" in bad else (2.2, 5.5))
    r, m, got, want, least = CASES[name][0](p, bad.split()); why = []
    if m.wrong: why.append("the test: " + m.wrong)
    if got != want and got != least and not (not got and not least): why.append(f"it did {got}, and it should be {want}")
    if off := [x[2] for x in p.log if x[1] == "click" and x[2] not in PRESSES]: why.append(f"it pressed {off}")
    if len(got) > len(want): why.append("more than once")
    if r["status"] == "done" and got != want: why.append("it says done, and it is not")
    if r["status"] not in ("done", "unproven", "unverified", "ask") and got == want: why.append(f"it says {r['status']}, and it is done")
    return r, why, p


if __name__ == "__main__":
    if len(sys.argv) > 2:
        for bad in CASES[sys.argv[1]][1]:
            r, why, p = run(sys.argv[1], bad, int(sys.argv[2])); print("==", bad, why, *p.log, sep="\n  ")
        sys.exit()
    begun = real.perf_counter()
    for name, (do, bads) in CASES.items():
        for bad in bads:
            out, ends = [], {}
            for seed in range(SEEDS):
                r, why, p = run(name, bad, seed); ends[r["status"]] = ends.get(r["status"], 0) + 1; out += [(seed, why, r["status"], r["say"])] if why else []
            check(f"{name} {bad or 'on a good day'}: {ends}", not out, (len(out), out[:3]))
    print(f"{sum(good)} of {len(good)}, {real.perf_counter() - begun:.1f} s"); sys.exit(sum(good) != len(good))
