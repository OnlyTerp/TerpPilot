"""A newer voice turn beats an older effect, even between naming and withdrawal.

An optional count repeats every interleaving with seeded jitter. No real recipients,
desktop input or network: at each irreversible boundary the destination is local.
"""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from itertools import count
from random import Random
from statistics import median
from threading import Event, Lock
from time import perf_counter, perf_counter_ns, sleep
from types import SimpleNamespace as Fake
from unittest.mock import patch
import sys

from recall_test import Talk
from injection_test import Page
from agent_connect import leaving
from agent_connect.adapters import codex
import app, filework, mailapp, pilot, playit, recall, sentproof


class Delivered(Exception):
    pass


def delivered(*args):
    raise Delivered()


def effects(s):
    tp, host = s.terppilot, s.host
    host.terppilot = tp
    page = tp.window = Page(dict(label="Play"))
    row = page.rows[1]
    page.click = delivered
    mail = mailapp.Classic(host)
    mail.writing = lambda: Fake(Send=delivered)
    player = playit.Playit(host)
    player.free = lambda page, row: True
    thing = playit.Thing("key", "song", "Alex", row)
    files = filework.Filework(host)
    base = files.scratch()
    path = base / "note.txt"
    s.timers = Fake(list=[], ringing=[], add=delivered)

    def save():
        files.put(path, base, "", "note", None)
        assert path.read_bytes() == b"note"
        path.unlink()
        delivered()

    messages = count()

    def chat():
        ticket = sentproof.Ticket(host, {}, "chat", "Alex", f"hello {next(messages)}")
        with ticket.approval(), ticket.pressing():
            delivered()

    return dict(chat=chat, mail=mail.dispatch, timer=lambda: s.timer(dict(minutes=5), None),
                file=save, click=lambda: tp.on_page(dict(do="click", id=1), page, row),
                play=lambda: player.start(page, thing))


def prepare(s, at, goal):
    s.active, s.asked = goal, (at, at)
    s.job = s.epoch, goal, [], "local-final"
    s.piece, s.going = ("", 0.), None
    s.recalls = recall.Recall(s)
    s.ears.talking, s.ears.since = False, at
    tp = s.terppilot
    tp.halted, tp.gone = False, lambda: False
    live = tp.live_task = app.LiveTask(s.epoch)
    live.session, live.through = s, at
    return live


def went(action):
    try:
        action()
    except pilot.Halt:
        return False
    except Delivered:
        return True
    raise AssertionError("did not reach a destination or an explicit stop")


def requests(n):
    """An ordinary job from the Session queue to the agent, no transcription or network."""
    timings = []
    for _ in range(n):
        talk = Talk()
        start = perf_counter()
        talk.s.jobs.put((talk.s.epoch, "Hey OMP, draft a test plan.", [], "local-final"))
        talk.until(lambda: talk.sink)
        assert talk.apps_got() == ["omp"], talk.seen()
        timings.append(1000 * (perf_counter() - start))
        talk.until(lambda: not talk.s.active)
    print(f"quiet jobs n={n} median={median(timings):.2f} ms range={min(timings):.2f}-{max(timings):.2f}", flush=True)


def ordinary(s, acts, n):
    timings = []
    for _ in range(n):
        start = perf_counter_ns()
        prepare(s, perf_counter(), "Click Play.")
        assert went(acts["click"])
        timings.append(perf_counter_ns() - start)
    print(f"quiet dispatch n={n} median={median(timings)/1000:.2f} us", flush=True)
    for name, action in acts.items():
        prepare(s, perf_counter(), "Send 5 files to Alex.")
        assert went(action), name


def split(s, pool, rng, n):
    wrong = 0
    for _ in range(n):
        at = perf_counter() - 4
        prepare(s, at, "Hey Hermes, draft a test plan.")
        r, moved = s.recalls, []
        f = r.flight = recall.Flight(s, "hermes", "draft a test plan.", job=s.job)
        r.send, r.soon = moved.append, lambda text: None
        r.take("T3 Code.", at + .5)
        entered, take = Event(), f.take
        delay = rng.uniform(.0001, .001)

        def paused(what):
            entered.set()                # named has cleared, withdrawal isn't visible yet
            sleep(delay)
            return take(what)

        f.take = paused
        pending = pool.submit(s.turn_here, "Not Hermes.", at + 3, at + 3.3)
        if not entered.wait(2):
            pending.result()
            raise AssertionError("the correction never reached the flight")
        cancelled = lambda: False
        cancelled.flight = f
        leaving.listen(cancelled)
        sent = not leaving.last_look(cancelled)
        pending.result()
        wrong += sent or moved != ["Hey T3 Code, draft a test plan."]
    print(f"T3 Code ... 2.5s ... Not Hermes: {wrong}/{n} wrong", flush=True)
    return wrong


def cases(s, pool, rng, acts, n):
    # Stop the fixture after recognition: no subsequent work or second plan can
    # rescue the original one. Each attempted dispatch gets its own request.
    s.pause_doubt = lambda *a: True
    goals = dict(chat="Send 5 files to Alex.", mail="Email Alex the 5 files.",
                 timer="Set a 5 minute timer called Alex.", file="Save 5 items in Alex.",
                 click="Click Alex in row 5.", play="Play track 5 by Alex.")
    wrong = 0
    for text in ("Not Alex.", "No wait.", "Stop.", "Never mind.", "The other one.", "Sam.", "10."):
        failures = dict.fromkeys([*acts, "agent"], 0)
        for i in range(n):
            order = list(acts)
            rng.shuffle(order)
            for name in order:
                at = perf_counter() - 5
                prepare(s, at, goals[name])
                began = at + rng.uniform(.01, 4.5)
                if i % 20 == 0:
                    s.ears.talking, s.ears.since = True, began
                    delay = rng.uniform(.0001, .003)

                    def finish():
                        sleep(delay)
                        s.turn_here(text, began, began + .3)
                        s.ears.talking = False

                    pending = pool.submit(finish)
                    failures[name] += went(acts[name])
                    pending.result()
                else:
                    s.turn_here(text, began, began + .3)
                    failures[name] += went(acts[name])
            assert not (s.host.data / "scratch" / "note.txt").exists()
            body = goals["chat"]
            prepare(s, at, "Hey Hermes, " + body)
            r = s.recalls
            f = r.flight = recall.Flight(s, "hermes", body, job=s.job)
            r.soon = lambda text: None
            s.turn_here(text, began, began + .3)
            failures["agent"] += f.leave()
        print(f"{text} wrong of {n} each: {failures}", flush=True)
        wrong += sum(failures.values())
    return wrong


def pipe(s):
    """A late stop while another writer has the Codex pipe."""
    at = perf_counter() - 1
    prepare(s, at, "Ask Codex to check this.")
    options = dict(cancelled=lambda: False)
    s.host.addons["agents"].before_send(options)
    data = BytesIO()
    server = Fake(_write=Lock(), _p=Fake(stdin=data))
    s.turn_here("No wait.", at + .1, at + .2)
    try:
        codex.AppServer._send(server, dict(message="old"), **options)
    except codex._Stopped:
        assert not data.getvalue()
    else:
        raise AssertionError(data.getvalue())


def not_that():
    """Which bare "not" holds a message that has not left."""
    for text in ("Not Alex.", "Nicht Alex.", "Not Hermes", "Not now."): assert recall._NOT_THAT.fullmatch(text), text
    for text in ("Not a problem.", "Not bad!", "Not yet", "Not that bad.", "Nicht schlimm.", "No rush, I need coffee.", "Nothing else"): assert not recall._NOT_THAT.fullmatch(text), text


def main():
    not_that()
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    if n >= 100 or "ordinary" in sys.argv:
        requests(25)
    rng, s = Random(553), Talk().s
    acts = effects(s)
    ordinary(s, acts, max(n, 100))
    if "ordinary" in sys.argv:
        return
    # No COM objects in these destinations. Skip retaining thousands of frames
    # for delayed COM release; the actual Halt and every decision still run.
    with ThreadPoolExecutor(1) as pool, patch.object(pilot.Halt, "__init__", Exception.__init__):
        wrong = split(s, pool, rng, n)
        wrong += cases(s, pool, rng, acts, n)
        with sentproof.book(s.host.data) as (db, _):
            assert db.execute("select count(*) from attempts where state='absent'").fetchone()[0] == 7 * n
        assert not wrong, wrong
        at = perf_counter() - 1
        prepare(s, at, "Click Play.")
        s.turn_here("Stop.", at - .5, at - .2)       # old callback, not a new stop
        assert went(acts["click"])
        s.turn_here("Open Chrome.", at + .1, at + .2)
        assert went(acts["click"])
        s.ears.talking, s.ears.since = True, at - .1
        assert went(acts["click"])                   # still finishing the request itself
        s.ears.talking = False
        f = s.recalls.flight = recall.Flight(s, "hermes", "draft a test plan.", job=s.job)
        s.recalls.take("Not Hermes.", at - .5)
        assert not f.withdrawn
        f.listen()
        s.ears.talking, s.ears.since = True, at + .3
        assert not f.leave()                         # voice started after listen()
        start = perf_counter()
        assert not went(acts["click"])               # never heard the end: fail closed
        assert perf_counter() - start < 1.5
        prepare(s, at, "Send the note to Alex.")
        s.pending = dict(job=True, what="Send to Alex")
        s.changed_order("Sam.", at + .2)
        s.pending = None
        assert not went(acts["mail"])
        pipe(s)
    print("PASS latenot", flush=True)


if __name__ == "__main__":
    main()
