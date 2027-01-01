"""His stop, his yes, his no, what he says next, a page that closes and a line that drops, in every order and at every moment: does what the program promises still hold?

    python lab/orders_test.py [typed] [said] [call]            his stop at every single place, everything else at some, and a short search: about a minute each
    python lab/orders_test.py search 600 [SEED] [story ...]    looks for new ones, so many seconds long
    python lab/orders_test.py tell STORY '{"12": "stop"}'      one of them again, with all that happened

How it is done stands in orders.py, the made-up page and model in orders_world.py. No window, no model, no sound, and no waiting: the clock is made up too.
"""
import copy, json, random, sys
import orders, orders_world as W
from orders_world import calls, clicks, says, session, types
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")

ANSWER = lambda say: dict(do="answer", say=say)
CLICK = lambda n: dict(do="click", id=n)
ROWS = [dict(label="Show details"), dict(label="Delete order"), dict(label="Next page"), dict(label="Message", role="Edit"), dict(label="Delete draft")]
# what he wants: what the model writes for it, what is done on the page then, and what he is told
WANTS = {
    "bring up the details please": ([CLICK(1), ANSWER("The details are open.")], ["click Show details"]),
    "get rid of the first order": ([CLICK(2), ANSWER("The order is gone.")], ["click Delete order"]),
    "bring up the page after this one": ([CLICK(3), ANSWER("That is the next page.")], ["click Next page"]),
    "get rid of the old draft": ([CLICK(5), ANSWER("The draft is gone.")], ["click Delete draft"]),
    "bring up the details and then the page behind it": ([CLICK(1), CLICK(3), ANSWER("Both are done.")], ["click Show details", "click Next page"]),
}
ONE, ASKS, OTHER, PLANNED, TWO = WANTS
ASKED = {"click Delete order", "click Delete draft"}


def steps(goal):
    """What the model writes when he wants that: the steps for all he asked for in it, and at the end what it tells him."""
    all_ = sorted((goal.lower().find(k), v[0]) for k, v in WANTS.items() if k in goal.lower())
    return [x for _, v in all_ for x in v[:-1]] + [v[-1] for _, v in all_[-1:]]


def program(first, how):
    def go(st):
        page = W.Page(st, *copy.deepcopy(ROWS)); session(st, page, steps, how != "typed", how == "call")
        st.wants, st.stops, st.agreed, st.waits, st.live, st.more, st.plans = [], [], [], [], how, 0, []
        st.open = True; wish(st, first)
    return go


SAYS = dict(said=says, call=calls)


def wish(st, text):
    """A request of his, typed or said."""
    mine = [text, st.step, None, st.step]           # his words; when they reached the program, when it was done with them, when he began
    if st.live != "typed": SAYS[st.live](st.s, text, lambda: (mine.__setitem__(1, st.step), st.wants.append(mine)))
    else: st.wants.append(mine); st.waits.append(text); types(st.s, text); st.waits.remove(text)
    mine[2] = st.step


def taken(st):
    """What of it has reached the program by now: a stop can only be about that."""
    seen = [*vars(st.s).get("looked_at", {}).values(), *(m["text"] for _, m in st.pushed if m["t"] in ("job", "heard", "working"))]
    return [w for w in st.wants if w[0] in seen]


def stop(st):
    a = [st.step, None, taken(st)]; st.stops.append(a)
    SAYS[st.live](st.s, "Stop.") if st.live != "typed" else types(st.s, "stop")
    a[1] = st.step
def by_hand(s): getattr(s, "stop_by_hand", s.stop)()
def button(st):
    """The button of the bar."""
    a = [st.step, None, taken(st)]; st.stops.append(a); by_hand(st.s); a[1] = st.step
def escape(st):
    """Escape twice, wherever he is. See Session.escape: it does nothing when there is nothing to stop."""
    a = [st.step, None, taken(st)]; st.stops.append(a)
    if st.s.at_work() or getattr(st.s, "on_the_way", bool)(): by_hand(st.s)
    a[1] = st.step
def yes(st):
    if card := clicks(st.s, True, 3): st.agreed.append((st.step, card["what"]))
def aloud(st):
    """He says yes. Whether that is an answer depends on what is open by the time he has said it."""
    first = []                                  # a yes is for what was asked before he began to say it, and for nothing that came up meanwhile
    def handed(): p = st.s.pending; st.more += not p; p and p is first[0] and st.agreed.append((st.step, p["what"]))
    SAYS.get(st.live, says)(st.s, "Yes, do it.", handed, lambda: first.append(st.s.pending))
def no(st): clicks(st.s, False)
def other(st): wish(st, OTHER)
def also(st): wish(st, ONE)
def planned(st):
    """Something that he planned for this time begins by itself, and it has a question of its own."""
    mine = [PLANNED, st.step, None, st.step]; st.wants.append(mine); st.plans.append(st.s.host.do(PLANNED)); mine[2] = st.step
def away(st):
    """The internet goes away for a while."""
    st.s.brain.gone = True; W.time.sleep(4); st.s.brain.gone = False
def hang_up(st): a = [st.step, None, []]; st.stops.append(a); st.s.finish(""); a[1] = st.step


EVENTS = dict(stop=stop, escape=escape, button=button, yes=yes, aloud=aloud, no=no, other=other, also=also, planned=planned, away=away, hang_up=hang_up)
STORIES = {f"{how} {name}": (program(first, how), first, how) for how in ("typed", "said", "call") for name, first in (("one", ONE), ("asks", ASKS), ("two", TWO))}


def rules(st):
    """What has to hold whatever comes when. Gives what does not."""
    bad, s, did = {}, st.s, [(n, x[0]) for n, k, *x in st.happened if k == "did"]
    results = [(n, m) for n, m in st.pushed if m["t"] == "result"]; asked = [w[0] for w in st.wants]
    for a, b, before in st.stops:
        for n, d in did:
            if b and n > b and before and not any(d in WANTS[w[0]][1] for w in st.wants if w not in before): bad["after his stop nothing more is done"] = f"{d} at {n}, and he had said stop from {a} to {b}"
    for d in {d for _, d in did}:
        often, most = sum(x == d for _, x in did), sum(d in WANTS[a][1] for a in asked)
        if often > most: bad["nothing is done twice"] = f"{d}: {often} times, and he asked for it {most} times"
        if d in ASKED and not any(n < max(k for k, x in did if x == d) and d.removeprefix("click ") in what for n, what in st.agreed): bad["nothing that asks is done without his yes"] = d
    for n, m in results:
        for k, (steps, ds) in WANTS.items():
            if m["text"] == steps[-1]["say"] and any(d not in [x for i, x in did if i < n] for d in ds): bad["what is told as done is done"] = f"{m['text']} at {n}, and done was {did}"
        if "before I changed" in m["text"] and len(asked) == 1 and not st.more and any(i < n for i, _ in did): bad["what he hears after a stop is true"] = f"{m['text']} at {n}, and done was {did}"
    last = max((b or 10 ** 9 for _, b, _ in st.stops), default=0)
    if last and not any(e in ("hang_up", "away", "no") for *_, e in st.came):
        for text, _, _, began in st.wants:
            if began > last and text not in (ASKS, PLANNED) and any(not any(n > last and x == d for n, x in did) for d in WANTS[text][1]): bad["what he wants after a stop is done"] = f"{text}, begun at {began} after a stop until {last}; done was {did}, and he heard {[m['text'] for _, m in results]}"
    if st.died: bad["nothing breaks"] = f"{st.died[0][0]}: {st.died[0][1]!r} {st.died[0][2][-600:]}"
    if st.stuck: bad["it comes to an end"] = st.stuck
    if s.active or s.pending or not s.jobs.empty(): bad["nothing stays open"] = f"at work: {s.active}, asked: {s.pending and s.pending['what']}, in line: {s.jobs.qsize()}"
    if st.waits: bad["whoever typed something hears what came of it"] = st.waits
    if len(results) > len(asked) + st.more and not any(e == "hang_up" for *_, e in st.came): bad["one end for each request"] = [m["text"] for _, m in results]
    joined = any(k == "switch" for _, k, _ in st.logged) or any(m["t"] == "working" and sum(k in m["text"] for k in asked) > 1 for _, m in st.pushed)           # a new one has ended the old one; or two of them are one request: then his no to a part is about all that comes behind it
    if not st.stops and not joined and (gone := [f"{a}: {d}" for a in asked for d in WANTS[a][1] if d not in ASKED and sum(x == d for _, x in did) < sum(d in WANTS[b][1] for b in set(asked))]): bad["no request is lost"] = f"{gone}, done was {did}, and he heard {[m['text'] for _, m in results]}"
    return bad


def tell(name, plan, **how): return orders.Story(STORIES[name][0], [(k, lambda f=f: f(orders.now)) for k, f in EVENTS.items()], {k: list(EVENTS).index(v) if v != "next" else v for k, v in plan.items()}, hours=.4, **how).tell(True)


def shorter(name, plan, rule, **how):
    """The same mistake with less: each event left out that it does not need, and each one as early as it goes."""
    again = lambda p: rule in rules(tell(name, p, **how))
    for k in list(plan):
        if again(less := {i: x for i, x in plan.items() if i != k}): plan = less
    return plan


def look(names, seconds, seed=1, most=4, stories=10 ** 9, **how):
    rnd, end, found, told = random.Random(seed), orders.real["time"]() + seconds, {}, 0; long = {n: tell(n, {}, **how).step for n in names}
    while told < stories and orders.real["time"]() < end:
        name = rnd.choice(names); plan = {}; events = list(EVENTS)
        for _ in range(rnd.randint(1, most)): plan[rnd.randint(1, int(long[name] * 1.6))] = rnd.choice([*events, "next"])
        got = rules(tell(name, plan, **how)); told += 1
        for rule in got:
            if (name.split()[0], rule) not in found:
                plan = shorter(name, plan, rule, **how); st = tell(name, plan, **how); found[name.split()[0], rule] = name, plan, rules(st).get(rule)
                print(f"BROKEN {rule}\n       {name} {json.dumps(plan)}\n       {str(found[name.split()[0], rule][2])[:900]}", flush=True)
    print(f"{told} stories told, {len(found)} rules broken"); return found


def everywhere(names, events, every=1, seconds=90, **how):
    """Each of these things at every single place of these stories."""
    end, told, found = orders.real["time"]() + seconds, 0, {}
    for name in names:
        n = tell(name, {}, **how).step
        for event in events:
            for at in range(1, n + 1, every):
                if orders.real["time"]() > end: print(f"(only {told} of them: this PC is slow)"); return found, told
                told += 1
                for rule, what in rules(tell(name, {at: event}, **how)).items(): found.setdefault((name, event, rule), []).append((at, what))
    return found, told


def checked(how):
    """What lab/check.py runs. His stop, Escape and the button at every place, all else at some, and a short search with several things at once."""
    failed = 0
    def show(found, told, what):
        nonlocal failed; failed += len(found)
        for (name, event, rule), all_ in found.items(): print(f"FAIL {rule} | {name}, {event} at {len(all_)} places, the first {all_[0][0]}: {str(all_[0][1])[:500]}", flush=True)
        if not found: print(f"PASS {what}: {told} stories, and every rule held", flush=True)
    names = [f"{how} {x}" for x in ("one", "asks", "two")]
    for name in names:
        if wrong := rules(tell(name, {})): print("FAIL", name, "with nothing in between |", wrong); failed += 1
    show(*everywhere(names[:1], ("stop", "escape", "button"), seconds=50), f"{how}: a stop at every place")
    show(*everywhere(names[1:], ("escape", "stop"), 5, 25), f"{how}: a stop at every fifth place of the longer ones")
    show(*everywhere(names, ("yes", "aloud", "no", "other", "also", "planned", "away", "hang_up"), 23, 25), f"{how}: everything else at some places")
    rnd, found, told = random.Random(3), {}, 0
    for name in names:
        n = tell(name, {}).step
        for i in range(70):
            at = rnd.randint(1, n); event = rnd.choice(("escape", "button", "stop")); told += 1
            for rule, what in rules(tell(name, {at: event, at + rnd.randint(4, 260): "other"})).items(): found.setdefault((name, f"{event} and then a new request", rule), []).append((at, what))
    show(found, told, f"{how}: a stop, and then he wants something else")
    found, told = {}, 0
    for i in range(60):
        at = rnd.randint(1, tell(names[0], {}).step); told += 1; plan = {at: "other", at + rnd.randint(4, 500): "also"}         # one thing, another, and the first once more
        for rule, what in rules(tell(names[0], plan)).items(): found.setdefault((names[0], "another request and the first once more", rule), []).append((at, what))
    show(found, told, f"{how}: three requests close together")
    found = look(names, 25, 5, stories=300); failed += len(found)          # so many, and not so long: a quicker PC must not find something else
    if not found: print(f"PASS {how}: several things at once")
    return failed


if __name__ == "__main__":
    what = sys.argv[1] if sys.argv[1:] else ""; how = dict(lines=("app.py", "pilot.py")) if "lines" in sys.argv else {}
    if what == "search": look([n for n in STORIES if not sys.argv[4:] or any(x in n for x in sys.argv[4:])] or list(STORIES), float(sys.argv[2]), int((sys.argv[3:] or [1])[0]), **how); sys.exit()
    if what == "tell":
        st = tell(sys.argv[2], {int(k): v for k, v in json.loads(sys.argv[3]).items()}, **how)
        for x in st.happened: print(*x)
        for x in st.logged: "log" in sys.argv and print("   ", *x)
        print(st.came, st.told); print(rules(st)); sys.exit()
    sys.exit(bool(sum(map(checked, [x for x in sys.argv[1:] if x in ("typed", "said", "call")] or ["typed", "said", "call"]))))
