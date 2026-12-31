"""Changing a job while it runs: which words are a change, and that nothing is approved, sent or doubled across one. No window, no microphone, no model.

    python lab/steering_test.py
"""
from here import LAB, ROOT
import statistics, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from steering import SteeringQueue, classify_steer_utterance as heard
bad, count = [], [0]
CART = "add 3 coffee mugs to the cart and send the list to Alex"


def check(what, ok, more=""):
    count[0] += 1; print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:400], flush=True)
    bad.append(what) if not ok else None


def approved(q, key):
    t = q.ticket(key, f"Send {key}")
    return t if t and q.approve(t) else None


def sentences():
    for said, want in {
        "stop": ("stop", "", ""), "Stop!": ("stop", "", ""), "please stop": ("stop", "", ""), "never mind": ("stop", "", ""), "para": ("stop", "", ""), "hör auf": ("stop", "", ""), "arrête": ("stop", "", ""),
        "pause": ("pause", "", ""), "Wait a second.": ("pause", "", ""), "warte mal kurz": ("pause", "", ""), "resume": ("resume", "", ""), "okay, carry on": ("resume", "", ""), "weiter": ("resume", "", ""), "vai avanti": ("resume", "", ""),
        "no, the other one": ("other", "", ""), "Not that one.": ("other", "", ""), "that's the wrong one": ("other", "", ""), "No, the blue one please": ("other", "", "the blue one"),
        "no, la otra": ("other", "", ""), "nein, das andere": ("other", "", ""), "non, l'autre": ("other", "", ""), "não, o outro": ("other", "", ""), "no, l'altro": ("other", "", ""),
        "skip that": ("skip", "that", ""), "um, just skip this one": ("skip", "this one", ""), "skip the coffee mugs": ("skip", "coffee mugs", ""), "überspring das": ("skip", "", ""), "salta eso": ("skip", "", ""),
        "actually make it 5": ("amount", 3, 5), "Actually, make it five.": ("amount", 3, 5), "no, twelve": ("amount", 3, 12),
        "replace the mugs with plates": ("replace", "the mugs", "plates"), "replace it with green tea": ("replace", "", "green tea"), "use plates instead": ("replace", "", "plates"), "not Alex, Sam": ("replace", "Alex", "Sam"), "actually make that Sam": ("replace", "Alex", "Sam"),
        "plates instead of mugs": ("replace", "mugs", "plates"), "change the mugs to plates": ("replace", "the mugs", "plates"),
        "don't send it": ("dont", "", "don't send it")}.items():
        e = heard(said, CART); check(f"{said} -> {want[0]}", e is not None and (e.kind, e.old, e.new) == want, e)
    for said, request, old, new in (("reemplaza tazas por platos", "añade tazas al carrito", "tazas", "platos"), ("ersetze Tassen durch Teller", "leg Tassen in den Warenkorb", "tassen", "teller"), ("remplace tasses par assiettes", "ajoute des tasses au panier", "tasses", "assiettes")):
        e = heard(said, request); check(said, e and (e.kind, e.old, e.new) == ("replace", old, new), e)
    check("an amount also without the request", heard("make it 5").new == 5 and heard("make it 5").old == "")
    # Said beside the job, by him, by somebody else or by a video. None of it may turn the job
    for said in ("", "um", "uh huh", "yeah okay", "thanks", "no problem", "don't stop", "the bus stop is over there", "he said stop it to the dog", "she told me to pause the video", "I have five cats", "it's five o'clock", "make it five stars", "make it quick", "actually that's funny", "actually no one came",
                 "that one's nice", "the other day I saw him", "the other one was cheaper than this", "skip the intro", "skip the line at the airport", "don't worry", "sorry I'm late", "we could continue this conversation tomorrow", "replace the battery in the car with a new one", "change the wallpaper to blue", "no, the",
                 'the sign says "stop"', "and then he goes no, the other one, and I laughed", "make it make sense", "what's the other one called", "wait until you see this", "x" * 500):
        e = heard(said, CART); check(f"no change: {said[:60]!r}", e is None, e)


def redirect():
    """Three things to send. He changes his mind after the first one and while the second stands approved."""
    q, sent = SteeringQueue(CART), []
    check("the first goes out", q.commit("mug", lambda: sent.append("mug"), approved(q, "mug")) == "done")
    t = approved(q, "list to Alex"); check("the second is approved", bool(t))
    q.push("actually make that Sam")
    check("his yes to the old one is gone at once", q.commit("list to Alex", lambda: sent.append("Alex"), t) == "steered" and sent == ["mug"], sent)
    check("also a step that needs no yes waits for the planner", q.commit("note", lambda: sent.append("note"), free=True) == "steered" and sent == ["mug"], sent)
    delta = q.poll()
    check("what the planner is told", {k: delta[k] for k in ("kind", "old", "new", "revoked", "seen", "unsure")} == dict(kind="replace", old="Alex", new="Sam", revoked=["list to Alex"], seen=["mug"], unsure=[]), delta)
    check("the old yes does not come back when the planner has answered", q.commit("list to Alex", lambda: sent.append("Alex"), t) == "unapproved" and not q.approve(t) and sent == ["mug"], sent)
    for key in ("mug", "list to Sam"):          # a planner that forgot what is done plans all of it again
        q.commit(key, lambda: sent.append(key), approved(q, key))
    check("what was done is not done twice", sent == ["mug", "list to Sam"], sent)
    check("not even without a question", q.commit("mug", lambda: sent.append("mug"), free=True) == "seen" and sent.count("mug") == 1)


def asked():
    """He changes his mind while the question stands on the screen, and somebody presses yes after that."""
    q, sent = SteeringQueue(CART), []
    t = q.ticket("list", "Send the list"); q.push("no, the other one"); q.poll()
    check("a yes to a question from before does not count", not q.approve(t) and q.commit("list", lambda: sent.append(1), t) == "unapproved" and not sent)
    t = approved(q, "a"); check("a yes is for one thing", q.commit("b", lambda: sent.append(1), t) == "unapproved" and not sent)
    check("none at all", q.commit("a", lambda: sent.append(1)) == "unapproved" and not sent)
    t = q.ticket("c"); check("asked and not answered", q.commit("c", lambda: sent.append(1), t) == "unapproved" and not sent)
    check("and with it the thing goes out", q.commit("a", lambda: sent.append("a"), approved(q, "a")) == "done" and sent == ["a"])
    t = approved(q, "d"); q.push("that's a nice picture"); check("other talk takes nothing back", q.commit("d", lambda: sent.append("d"), t) == "done" and sent == ["a", "d"])


def paused():
    q, sent = SteeringQueue(CART), []
    t = approved(q, "a"); q.push("pause")
    check("paused: nothing goes out, and it says so", q.commit("a", lambda: sent.append(1), t) == "paused" and q.checkpoint(0) == "paused" and not sent)
    got = []; w = threading.Thread(target=lambda: got.append(q.checkpoint())); w.start(); w.join(.05); check("who works waits", w.is_alive() and not got)
    q.push("resume"); w.join(5); check("and goes on", got == ["go"] and q.commit("a", lambda: sent.append(1), t) == "unapproved" and not sent, got)
    q.push("pause"); q.push("skip that"); got = []; w = threading.Thread(target=lambda: got.append(q.checkpoint())); w.start(); w.join(.05); check("a change while it is paused does not start it", w.is_alive())
    q.push("resume"); w.join(5); check("the planner hears of it first", got == ["steered"] and q.poll()["kind"] == "skip", got)
    q.push("pause"); got = []; w = threading.Thread(target=lambda: got.append(q.checkpoint())); w.start(); q.push("stop"); w.join(5); check("stop also ends a pause", got == ["stopped"], got)
    q.push("resume"); check("and nothing brings it back", q.checkpoint(0) == "stopped" and q.commit("z", lambda: sent.append(1), free=True) == "stopped" and q.ticket("z") is None and not sent)


def quick():
    """From his word to hands that do nothing any more, with somebody at work in another thread."""
    took, late = [], 0
    for _ in range(25):
        q, sent, ended = SteeringQueue(CART), [], []
        def work():
            n = 0
            while q.checkpoint() == "go":
                q.commit(f"row {n}", lambda: sent.append(n), free=True); n += 1; time.sleep(0)
            ended.append(time.perf_counter())
        w = threading.Thread(target=work); w.start()
        while len(sent) < 3: time.sleep(0)
        began = time.perf_counter(); q.push("stop"); had = len(sent)
        w.join(5); took.append(1000 * (ended[0] - began)); late += len(sent) - had > 1          # one may have begun before the word was there
    check(f"stop is there within 5 ms: {statistics.median(took):.2f} ms in the middle of 25", statistics.median(took) < 5, took)
    check("nothing begins after it", not late, late)
    q, on, go = SteeringQueue(CART), threading.Event(), threading.Event()
    w = threading.Thread(target=lambda: q.commit("slow", lambda: (on.set(), go.wait(5)), free=True)); w.start(); on.wait(5)
    began = time.perf_counter(); q.push("stop"); took = 1000 * (time.perf_counter() - began); held = w.is_alive(); go.set(); w.join(5)
    check(f"it does not wait for a step that hangs: {took:.2f} ms", held and took < 50, took)


def race():
    """Two threads with one key, and a change that comes while a thing is on its way."""
    q, sent, gate = SteeringQueue(CART), [], threading.Barrier(8)
    def one(): gate.wait(); q.commit("same", lambda: (time.sleep(.01), sent.append(1)), free=True)
    some = [threading.Thread(target=one) for _ in range(8)]; [t.start() for t in some]; [t.join(5) for t in some]
    check("eight at once do it once", sent == [1], sent)
    q, sent, on, go = SteeringQueue(CART), [], threading.Event(), threading.Event()
    w = threading.Thread(target=lambda: q.commit("mail", lambda: (on.set(), go.wait(5), sent.append(1)), free=True)); w.start(); on.wait(5)
    q.push("skip that"); d = q.poll(); check("one that is on its way: the planner hears that it may arrive", d["unsure"] == ["mail"] and d["seen"] == [], d)
    check("and it does not begin again", q.commit("mail", lambda: sent.append(2), free=True) == "seen"); go.set(); w.join(5); check("so it arrives once", sent == [1] and q.seen_keys == {"mail"}, sent)
    q = SteeringQueue(CART)
    try: q.commit("post", lambda: 1 / 0, free=True); check("an error is not swallowed", False)
    except ZeroDivisionError: check("an error is not swallowed", True)
    q.push("no, the other one"); check("what broke off is unsure, not done, and is not tried again by itself", q.poll()["unsure"] == ["post"] and q.commit("post", lambda: None, free=True) == "seen")
    check("a job that goes on after a restart knows what was done", SteeringQueue(CART, seen=["mail"]).commit("mail", lambda: sent.append(3), free=True) == "seen" and sent == [1])


def several():
    q = SteeringQueue(CART); q.push("skip that"); q.push("actually make it 5")
    check("two changes come one after the other", [q.poll()["kind"], q.checkpoint(0), q.poll()["kind"], q.checkpoint(0), q.poll()] == ["skip", "steered", "amount", "go", None])


def can_fail():
    """The checks above against a queue that is broken on purpose: one that keeps his yes, and one that forgets what is done."""
    class Keeps(SteeringQueue):
        def revoke(self): return []
    q, sent = Keeps(CART), []; t = approved(q, "x"); q.push("no, the other one"); q.poll(); q.commit("x", lambda: sent.append(1), t)
    check("a queue that keeps approvals would send the old one", sent == [1], sent)
    q, sent = SteeringQueue(CART), []; q.commit("x", lambda: sent.append(1), free=True); q.push("skip that"); q.poll(); q.done.clear(); q.commit("x", lambda: sent.append(1), free=True)
    check("a queue that forgets would send twice", sent == [1, 1], sent)


if __name__ == "__main__":
    for part in (sentences, redirect, asked, paused, quick, race, several, can_fail): part()
    print(f"{count[0] - len(bad)} of {count[0]} passed" + (f". Wrong: {bad}" if bad else "")); sys.exit(bool(bad))
