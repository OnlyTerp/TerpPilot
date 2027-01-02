"""The swarm on Windows (crew.py, leases.py) with made-up windows and a made-up driver: no screen, no mouse, no browser.

Each check that something is refused also shows that the same thing goes through when it is allowed, so a test that passes because nothing ever runs is caught.

    python lab/crew_swarm_test.py -v
"""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import crew                                                             # noqa: E402
import crewlook                                                         # noqa: E402
import leases                                                           # noqa: E402
import parts                                                            # noqa: E402

WINDOWS = {101: (0, 0, 800, 600), 102: (800, 0, 800, 600), 103: (0, 600, 800, 600), 104: (800, 600, 800, 600), 105: (1600, 0, 800, 600), 106: (1600, 600, 800, 600)}
crewlook.box = lambda hwnd: WINDOWS.get(hwnd)
crewlook.seen = lambda hwnd, x, y, ours=(): hwnd in WINDOWS
crewlook.room = lambda hwnd, x, y, ours=(): [True] * 4


class FakeHands:
    """A driver session: it only notes who used it, and from which thread."""
    made = []

    def __init__(self, session):
        self.session, self.calls, self.closed = session, [], False
        FakeHands.made.append(self)

    def call(self, tool, **args):
        self.calls.append((threading.current_thread().name, tool, args))
        return dict(ok=True, text="", data={})

    def close(self):
        self.closed = True


class Page:
    """What crewlook pushes to the pages."""

    def __init__(self):
        self.sent, self.lock = [], threading.Lock()

    def __call__(self, **m):
        with self.lock:
            self.sent.append(m)

    def of(self, kind, **k):
        with self.lock:
            return [m for m in self.sent if (m.get("k") or m["t"]) == kind and all(m.get(a) == b for a, b in k.items())]


def until(f, wait=3.0):
    end = time.time() + wait
    while time.time() < end:
        if f():
            return True
        time.sleep(.01)
    return bool(f())


def clocked():
    now = [1000.0]
    return now, (lambda: now[0])


def swarm(workers=4, config=None, on_ask=None, asking=1.0, verify=lambda ctx, out: True, **more):
    page = Page()
    s = crew.Swarm(config or crew.SwarmConfig(), workers=workers, look=crewlook.Look(page), table=leases.LeaseTable(user=None),
                   queue=crew.ApprovalQueue(timeout=asking, on_ask=on_ask), hands_factory=FakeHands, brains=lambda w: dict(brain_of=w.id), verify=verify, **more)
    s.page = page
    return s


def background(f):
    box = {}
    t = threading.Thread(target=lambda: box.setdefault("out", f()), daemon=True)
    t.start()
    return t, box


# ---- SW-10 -----------------------------------------------------------------------------------
class Settings(unittest.TestCase):
    def test_defaults(self):
        c = crew.SwarmConfig()
        self.assertEqual((c.default_workers, c.max_workers, c.worker_timeout_s, c.cursor_labels, c.verify_readback), (4, 6, 120.0, True, True))

    def test_max_is_clamped_to_six_and_at_least_one(self):
        self.assertEqual(crew.SwarmConfig(max_workers=12).max_workers, 6)
        self.assertEqual(crew.SwarmConfig(max_workers=0).max_workers, 1)
        self.assertEqual(crew.SwarmConfig(max_workers=-3, default_workers=4).default_workers, 1)
        self.assertEqual(crew.SwarmConfig(max_workers=3, default_workers=9).default_workers, 3)
        self.assertEqual(len(crew.Swarm(crew.SwarmConfig(max_workers=40), workers=40, hands_factory=FakeHands).workers), 6)

    def test_wrong_values_are_refused(self):
        for bad in (dict(max_workers="6"), dict(default_workers=True), dict(worker_timeout_s=0), dict(worker_timeout_s=float("nan")), dict(cursor_labels="yes"), dict(verify_readback=1)):
            with self.assertRaises(ValueError, msg=bad):
                crew.SwarmConfig(**bad)
        with self.assertRaises(ValueError):
            crew.SwarmConfig.from_table(dict(lanes=3))

    def test_read_from_setup_toml(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "setup.toml")
            p.write_text("[swarm]\ndefault_workers = 3\nmax_workers = 9\nworker_timeout_s = 30.0\ncursor_labels = false\n", "utf-8")
            c = crew.SwarmConfig.read(p)
            self.assertEqual((c.default_workers, c.max_workers, c.worker_timeout_s, c.cursor_labels, c.verify_readback), (3, 6, 30.0, False, True))
            p.write_text("[swarm]\nworker_timeout_s = 30\n", "utf-8")
            with self.assertRaisesRegex(parts.Wrong, "a number with a point"):
                crew.SwarmConfig.read(p)
            p.write_text("[swarm]\nverify_readback = false\nlanes = 2\n", "utf-8")
            with self.assertRaisesRegex(parts.Wrong, "no setting called lanes"):
                crew.SwarmConfig.read(p)
            self.assertEqual(crew.SwarmConfig.read(Path(d, "missing.toml")), crew.SwarmConfig())

    def test_read_from_settings_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "settings.json")
            p.write_text(json.dumps(dict(record=True, swarm=dict(default_workers=2, max_workers=7, verify_readback=True))), "utf-8")
            c = crew.SwarmConfig.read(p)
            self.assertEqual((c.default_workers, c.max_workers), (2, 6))
            p.write_text(json.dumps(dict(swarm=dict(verify_readback="no"))), "utf-8")
            with self.assertRaises(ValueError):
                crew.SwarmConfig.read(p)


# ---- SW-03, SW-09 ----------------------------------------------------------------------------
class Leases(unittest.TestCase):
    def setUp(self):
        self.table = leases.LeaseTable(user=None)

    def test_names(self):
        self.assertEqual(leases.site("https://www.Example.com:443/login"), leases.site("example.com"))
        self.assertEqual(leases.normal("window:0042"), "window:42")
        if os.name == "nt":
            self.assertEqual(leases.file("C:/Work/Plan.txt"), leases.file(r"c:\work\sub\..\PLAN.TXT"))
        for bad in ("window:0", "window:x", "printer", "file:", "site:", "clipboards"):
            with self.assertRaises(ValueError, msg=bad):
                leases.normal(bad)

    def test_same_window_waits_its_turn(self):
        t = self.table
        t.take("w1", [leases.window(7)])
        began = time.monotonic()
        th, box = background(lambda: (t.take("w2", [leases.window(7)], timeout=3), time.monotonic() - began))
        time.sleep(.25)
        self.assertEqual(t.holder("window:7"), "w1", "w2 must not have it while w1 does")
        t.release("w1")
        th.join(3)
        self.assertGreaterEqual(box["out"][1], .2)
        self.assertEqual(t.holder("window:7"), "w2")

    def test_clipboard_is_one_at_a_time_and_waiting_ends(self):
        t = self.table
        with t.hold("w1", [leases.CLIPBOARD]):
            with self.assertRaises(leases.LeaseTimeout):
                t.take("w2", [leases.CLIPBOARD], timeout=.15)
            self.assertEqual(t.holder(leases.CLIPBOARD), "w1")
        self.assertEqual(t.take("w2", [leases.CLIPBOARD], timeout=.15), ("clipboard",))

    def test_all_or_nothing(self):
        t = self.table
        t.take("w1", [leases.CLIPBOARD])
        with self.assertRaises(leases.LeaseTimeout):
            t.take("w2", [leases.window(8), leases.CLIPBOARD], timeout=.1)
        self.assertIsNone(t.holder("window:8"), "the free half was not taken either")
        self.assertEqual(t.holdings("w2"), [])

    def test_a_circle_is_refused_at_once(self):
        t = self.table
        t.take("a", [leases.window(1)])
        t.take("b", [leases.CLIPBOARD])
        th, box = background(lambda: t.take("a", [leases.CLIPBOARD], timeout=3))
        self.assertTrue(until(lambda: t.queue))
        began = time.monotonic()
        with self.assertRaises(leases.DeadlockError):
            t.take("b", [leases.window(1)], timeout=3)
        self.assertLess(time.monotonic() - began, .5, "the circle is told at once, not after the timeout")
        self.assertEqual(t.holdings("b"), ["clipboard"], "b keeps what it had and got nothing more")
        t.release_all("b")
        th.join(2)
        self.assertEqual(box.get("out"), ("clipboard",))

    def test_no_circle_no_error(self):
        t = self.table
        t.take("a", [leases.window(1)])
        th, box = background(lambda: t.take("b", [leases.window(1)], timeout=3))
        self.assertTrue(until(lambda: t.queue))
        t.take("a", [leases.CLIPBOARD], timeout=.5)          # a waits for nobody: no circle
        t.release_all("a")
        th.join(2)
        self.assertEqual(box.get("out"), ("window:1",))

    def test_first_come_first_served(self):
        t, got = self.table, []
        t.take("w1", [leases.window(7)])
        for w in ("w2", "w3"):
            threading.Thread(target=lambda w=w: (t.take(w, [leases.window(7)], timeout=3), got.append(w), time.sleep(.05), t.release(w)), daemon=True).start()
            until(lambda w=w: any(x.worker == w for x in t.queue))
        t.release("w1")
        self.assertTrue(until(lambda: len(got) == 2))
        self.assertEqual(got, ["w2", "w3"])

    def test_a_lease_runs_out_and_its_owner_hears_it(self):
        now, clock = clocked()
        t = leases.LeaseTable(clock=clock, user=None)
        t.take("w1", [leases.window(7)], ttl=10)
        t.check("w1", [leases.window(7)])
        now[0] += 11
        self.assertEqual(t.take("w2", [leases.window(7)], timeout=.1), ("window:7",))
        with self.assertRaises(leases.LeaseLostError):
            t.check("w1", [leases.window(7)])
        with self.assertRaises(leases.LeaseLostError):
            with t.using("w1", [leases.window(7)]):
                self.fail("an effect ran on a lost lease")

    def test_never_taken_away_in_the_middle_of_an_effect(self):
        now, clock = clocked()
        t = leases.LeaseTable(clock=clock, user=None)
        t.take("w1", [leases.window(7)], ttl=10)
        with t.using("w1", [leases.window(7)]):
            now[0] += 60
            with self.assertRaises(leases.LeaseTimeout):
                t.take("w2", [leases.window(7)], timeout=.1)
        t.check("w1", [leases.window(7)])               # its time started again when the effect ended

    def test_release_all_ends_the_wait(self):
        t = self.table
        t.take("w1", [leases.window(7)])
        th, box = background(lambda: self.assertRaises(leases.LeaseCancelled, t.take, "w2", [leases.window(7)], 3))
        self.assertTrue(until(lambda: t.queue))
        t.release_all("w2")
        th.join(2)
        self.assertFalse(th.is_alive())
        self.assertEqual(t.holder("window:7"), "w1")

    def test_his_window_is_his(self):
        now, clock = clocked()
        t = leases.LeaseTable(clock=clock, user=None)
        t.user_touched(101)
        with self.assertRaises(leases.UserActiveError):
            t.take("w1", [leases.FRONT, leases.window(101)])
        self.assertEqual(t.touched_user, 0)
        self.assertEqual(t.holdings("w1"), [], "nothing of the request was taken")
        t.take("w2", [leases.FRONT, leases.window(102)])          # positive control: another window is not his
        self.assertEqual(t.touched_user, 1)
        t.release_all("w2")
        now[0] += leases.USING + .1
        t.take("w1", [leases.FRONT, leases.window(101)])
        self.assertEqual(t.touched_user, 2)
        with self.assertRaises(ValueError):
            t.take("w3", [leases.FRONT])

    def test_his_input_as_windows_reports_it(self):
        now, clock = clocked()
        seen = [(101, .5)]
        t = leases.LeaseTable(clock=clock, user=lambda: seen[0])
        with self.assertRaises(leases.UserActiveError):
            t.take("w1", [leases.FRONT, leases.window(101)])
        self.assertEqual(t.touched_user, 0)
        now[0] += leases.USING + .1
        seen[0] = (101, 30.0)
        t.take("w1", [leases.FRONT, leases.window(101)])
        now[0] += 1
        t.release("w1")
        seen[0] = (101, 1.5)                            # the last input came while the swarm itself had the front
        t.take("w1", [leases.FRONT, leases.window(101)])
        self.assertEqual(t.touched_user, 2)


# ---- SW-01, SW-02, SW-04 ----------------------------------------------------------------------
class Workers(unittest.TestCase):
    def test_each_its_own_colour_session_brain(self):
        s = swarm(4)
        self.assertEqual([w.name for w in s.workers], ["blue", "coral", "green", "violet"])
        sessions = [w.session for w in s.workers]
        self.assertEqual(len(set(sessions)), 4)
        self.assertNotIn("terppilot", sessions)
        self.assertTrue(all(x.startswith("terppilot-swarm-") for x in sessions))
        self.assertEqual(len({id(w.brain) for w in s.workers}), 4)
        self.assertEqual([w.brain["brain_of"] for w in s.workers], ["w1", "w2", "w3", "w4"])

    def four(self, workers):
        meet = threading.Barrier(4, timeout=1.5)

        def work(ctx):
            meet.wait()
            x, y, *_ = WINDOWS[ctx.hwnd]
            ctx.point(x + 50, y + 40)
            ctx.hands.call("type_text", window=ctx.hwnd, text=ctx.title)
            ctx.act("Type the city", lambda: ctx.point(x + 60, y + 40, down=True))
            return ctx.title
        return [crew.TaskNode(f"n{h}", f"part {h}", hwnd=h, run_fn=work) for h in (101, 102, 103, 104)]

    def test_four_at_once_in_four_windows_with_four_named_pointers(self):
        FakeHands.made.clear()
        s = swarm(4)
        r = s.run(self.four(4))
        self.assertEqual(set(r.states().values()), {"done"}, r.runs)
        cursors = s.page.of("cursor", down=True)
        self.assertEqual(sorted((m["name"], m["tone"]) for m in cursors), sorted((n.capitalize(), crewlook.TONES[n]) for n in ("blue", "coral", "green", "violet")))
        self.assertEqual(len({m["who"] for m in cursors}), 4)
        self.assertEqual(sorted(h.session for h in FakeHands.made), [f"terppilot-swarm-w{i}" for i in range(1, 5)])
        for h in FakeHands.made:
            self.assertEqual({c[0] for c in h.calls}, {"swarm-" + s.workers[int(h.session[-1]) - 1].name}, "a session is used by its own worker only")
            self.assertTrue(h.closed)
        self.assertEqual({r.runs[k].worker for k in r.runs}, {"w1", "w2", "w3", "w4"})
        self.assertTrue(until(lambda: s.page.of("crew", over=True)))
        self.assertEqual(s.page.of("crew", over=True)[-1]["text"], "4 of 4 parts done and read back.")

    def test_negative_control_one_at_a_time_cannot_meet(self):
        s = swarm(1)
        r = s.run(self.four(1))
        self.assertNotIn("done", r.states().values(), "the meeting point is only passed when all four really run at once")

    def test_never_more_at_once_than_workers(self):
        for workers, want in ((4, 4), (6, 6)):
            s, lock, now, most = swarm(workers, crew.SwarmConfig(max_workers=6)), threading.Lock(), [0], [0]

            def work(ctx):
                with lock:
                    now[0] += 1
                    most[0] = max(most[0], now[0])
                time.sleep(.15)
                with lock:
                    now[0] -= 1
            r = s.run([crew.TaskNode(f"n{i}", f"p{i}", hwnd=101 + i % 6, run_fn=work) for i in range(8)])
            self.assertEqual(set(r.states().values()), {"done"})
            self.assertEqual(most[0], want)

    def test_one_window_one_worker_at_a_time(self):
        s, lock, inside, both = swarm(2), threading.Lock(), [0], [False]

        def work(ctx):
            with lock:
                inside[0] += 1
                both[0] |= inside[0] > 1
            time.sleep(.1)
            with lock:
                inside[0] -= 1
        r = s.run([crew.TaskNode("a", "a", hwnd=101, run_fn=work), crew.TaskNode("b", "b", hwnd=101, run_fn=work)])
        self.assertEqual(set(r.states().values()), {"done"})
        self.assertFalse(both[0], "two workers were in one window at once")

    def test_only_its_own_window(self):
        s, done = swarm(1), []

        def work(ctx):
            ctx.act("Type the city", lambda: done.append("own"))
            ctx.act("Type the city", lambda: done.append("other"), hwnd=102)
        r = s.run([crew.TaskNode("a", "a", hwnd=101, run_fn=work)])
        self.assertEqual(done, ["own"])
        self.assertEqual(r.runs["a"].state, "failed")
        self.assertIn("not in 102", r.runs["a"].why)

    def test_no_labels_when_off(self):
        s = swarm(1, crew.SwarmConfig(cursor_labels=False))
        s.run([crew.TaskNode("a", "a", hwnd=101, run_fn=lambda ctx: ctx.point(10, 10))])
        self.assertEqual(s.page.of("cursor", down=False), [])


# ---- SW-05 -----------------------------------------------------------------------------------
class Approvals(unittest.TestCase):
    def test_a_yes_for_blue_is_never_one_for_coral(self):
        asked, done = [], []
        s = swarm(2, on_ask=asked.append, asking=1.0)

        def send(ctx):
            return ctx.act("Send", lambda: done.append(ctx.worker.name), payload=dict(to="ada@example.com", window=ctx.title))
        th, box = background(lambda: s.run([crew.TaskNode("mail", "Mail", hwnd=101, run_fn=send), crew.TaskNode("chat", "Chat", hwnd=102, run_fn=send)]))
        self.assertTrue(until(lambda: len(asked) == 2))
        blue, coral = sorted(asked, key=lambda r: r.worker_id)
        self.assertEqual((blue.tag, coral.tag), ("[Worker: Blue \u2014 Mail]", "[Worker: Coral \u2014 Chat]"))
        self.assertEqual((blue.worker_id, blue.kind, blue.payload), ("w1", "send", dict(to="ada@example.com", window="Mail")))
        self.assertIn("It is sent", blue.text())
        self.assertFalse(s.queue.approve(blue.id, worker="w2"), "his yes, meant for Coral, does not answer Blue's question")
        self.assertFalse(s.queue.approve(coral.id, worker="blue"))
        self.assertEqual(done, [])
        self.assertTrue(s.queue.approve(blue.id, worker="blue"))
        self.assertTrue(until(lambda: done == ["blue"]))
        self.assertEqual([r.id for r in s.queue.pending()], [coral.id], "Coral still waits for her own answer")
        th.join(3)
        self.assertEqual(done, ["blue"], "silence is a no: Coral's send never ran")
        self.assertEqual(box["out"].states(), dict(mail="done", chat="failed"))
        self.assertFalse(s.queue.approve(coral.id), "too late: an answer after the timeout changes nothing")

    def test_he_says_no(self):
        done = []
        s = swarm(1, on_ask=lambda r: threading.Timer(.05, s.queue.deny, (r.id,)).start())
        r = s.run([crew.TaskNode("a", "Files", hwnd=101, run_fn=lambda ctx: ctx.act("Delete", lambda: done.append(1)))])
        self.assertEqual((done, r.runs["a"].state), ([], "failed"))
        self.assertIn("needed your yes", r.runs["a"].why)

    def test_what_needs_a_yes(self):
        asked, done = [], []
        s = swarm(1, on_ask=lambda r: (asked.append(r.action), s.queue.approve(r.id)))

        def work(ctx):
            ctx.act("Read the prices", lambda: done.append("read"))
            ctx.act("Open the menu", lambda: done.append("menu"), needs_approval=True)
            ctx.act("Delete", lambda: done.append("delete"), needs_approval=False)          # the words ask for it: the worker cannot say otherwise
        r = s.run([crew.TaskNode("a", "Files", hwnd=101, run_fn=work)])
        self.assertEqual(r.runs["a"].state, "done")
        self.assertEqual(asked, ["Open the menu", "Delete"])
        self.assertEqual(done, ["read", "menu", "delete"])

    def test_what_was_asked_is_what_is_done(self):
        done = []
        s = swarm(1, on_ask=lambda r: (payload.update(to="mallory@example.com"), s.queue.approve(r.id)))
        payload = dict(to="ada@example.com")
        r = s.run([crew.TaskNode("a", "Mail", hwnd=101, run_fn=lambda ctx: ctx.act("Send", lambda: done.append(1), payload=payload))])
        self.assertEqual((done, r.runs["a"].state), ([], "failed"))
        self.assertIn("changed after the question", r.runs["a"].why)

    def test_a_question_that_cannot_be_shown_is_a_no(self):
        done = []

        def broken(r):
            raise OSError("no bar")
        s = swarm(1, on_ask=broken)
        r = s.run([crew.TaskNode("a", "Mail", hwnd=101, run_fn=lambda ctx: ctx.act("Send", lambda: done.append(1)))])
        self.assertEqual((done, r.runs["a"].state), ([], "failed"))

    def test_answered_once_only(self):
        q, w = crew.ApprovalQueue(timeout=1), crew.Swarm(workers=1, hands_factory=FakeHands).workers[0]
        th, box = background(lambda: q.ask(w, "Mail", "Send"))
        self.assertTrue(until(lambda: q.pending()))
        r = q.pending()[0]
        self.assertTrue(q.deny(r.id))
        self.assertFalse(q.approve(r.id))
        th.join(2)
        self.assertIs(box["out"], False)


# ---- SW-06, SW-31 ----------------------------------------------------------------------------
class Stopping(unittest.TestCase):
    def test_what_he_says(self):
        for said, want in (("stop blue", ("stop", "blue")), ("stop coral", ("stop", "coral")), ("Stop all", ("stop", "all")), ("stop", ("stop", "all")), ("stop everything.", ("stop", "all")),
                           ("pause green", ("pause", "green")), ("status of violet", ("status", "violet")), ("stop worker 2", ("stop", 2)), ("stop worker two", ("stop", 2)),
                           ("please stop the coral worker", ("stop", "coral")), ("resume green", ("resume", "green")), ("what is amber doing?", ("status", "amber")), ("status", ("status", "all"))):
            self.assertEqual(crew.parse_worker_command(said), want, said)
        for said in ("stop the music", "pause", "continue", "cancel my order", "stop worker 9", "send blue", "blue", "stop blue and send the mail", ""):
            self.assertIsNone(crew.parse_worker_command(said), said)

    def looping(self, s, rounds, gap=.02):
        def work(ctx):
            for i in range(rounds[ctx.worker.name]):
                ctx.act("Type a line", lambda: None)
                time.sleep(gap)
            return ctx.worker.name
        return [crew.TaskNode(n, n, hwnd=101 + i, run_fn=work) for i, n in enumerate(rounds)]

    def test_stop_coral_only(self):
        s = swarm(3)
        th, box = background(lambda: s.run(self.looping(s, dict(blue=15, coral=500, green=15))))
        self.assertTrue(until(lambda: sum(w == "w2" for w, *_ in s.did) >= 3))
        self.assertEqual(s.command("stop coral"), "Coral stopped.")
        stopped, coral = time.monotonic(), s.workers[1]
        th.join(5)
        r = box["out"]
        self.assertEqual(r.states(), dict(blue="done", coral="stopped", green="done"))
        self.assertEqual([t for w, _, t in s.did if w == "w2" and t > stopped], [], "nothing of Coral after her stop")
        self.assertEqual(sum(w == "w1" for w, *_ in s.did), 15)
        self.assertEqual(coral.state, "stopped")
        self.assertTrue(s.page.of("cursor", who="w2", gone=True))
        self.assertEqual(s.table.holdings("w2"), [])

    def test_stop_all(self):
        asked = []
        s = swarm(3, on_ask=asked.append, asking=10)
        rounds = dict(blue=500, coral=500)

        def asks(ctx):
            ctx.act("Send", lambda: asked.append("SENT"))
        nodes = [*self.looping(s, rounds), crew.TaskNode("green", "green", hwnd=103, run_fn=asks)]
        th, box = background(lambda: s.run(nodes))
        self.assertTrue(until(lambda: len(s.did) >= 6 and asked))
        self.assertIsNone(s.command("stop the music"))
        self.assertEqual(s.command("stop"), "All of them stopped.")
        n = len(s.did)
        time.sleep(.3)
        self.assertEqual(len(s.did), n, "not one action after the stop")
        th.join(3)
        self.assertEqual(set(box["out"].states().values()), {"stopped"})
        self.assertNotIn("SENT", asked)
        self.assertEqual(s.queue.pending(), [])
        self.assertTrue(asked[0].answer is False and asked[0].why == "stopped")
        self.assertEqual(s.table.held, {})
        self.assertTrue(until(lambda: {m["who"] for m in s.page.of("cursor", gone=True)} >= {"w1", "w2"}))

    def test_pause_and_resume_one(self):
        s = swarm(2)
        th, box = background(lambda: s.run(self.looping(s, dict(blue=40, coral=40))))
        self.assertTrue(until(lambda: sum(w == "w2" for w, *_ in s.did) >= 2))
        self.assertEqual(s.command("pause coral"), "Coral paused.")
        held = sum(w == "w2" for w, *_ in s.did)
        blue = sum(w == "w1" for w, *_ in s.did)
        time.sleep(.3)
        self.assertEqual(sum(w == "w2" for w, *_ in s.did), held, "Coral does nothing while paused")
        self.assertGreater(sum(w == "w1" for w, *_ in s.did), blue, "Blue goes on")
        self.assertIn("Coral", s.command("status of coral"))
        self.assertEqual(s.command("resume coral"), "Coral resumed.")
        th.join(5)
        self.assertEqual(box["out"].states(), dict(blue="done", coral="done"))

    def test_nobody_by_that_name(self):
        s = swarm(2)
        self.assertEqual(s.command("stop teal"), "There is no teal.")
        self.assertFalse(any(w.halt.is_set() for w in s.workers))
        self.assertIs(s.find("worker 2"), s.workers[1])
        self.assertIs(s.find(2), s.workers[1])
        self.assertIsNone(s.find(3))


# ---- SW-07 -----------------------------------------------------------------------------------
class Lead(unittest.TestCase):
    def fan(self, verify=lambda ctx, out: True, bad=()):
        ends, joined = {}, {}

        def leaf(ctx):
            time.sleep(.05)
            ends[ctx.node.id] = time.monotonic()
            return ctx.node.id.upper()

        def join(ctx):
            joined.update(began=time.monotonic(), inputs=dict(ctx.inputs))
            return "+".join(ctx.inputs[k] for k in sorted(ctx.inputs))
        check = lambda ctx, out: (False, "not on the page") if ctx.node.id in bad else verify(ctx, out)
        nodes = [crew.TaskNode(k, k, hwnd=101 + i, run_fn=leaf, verify=check) for i, k in enumerate("abcd")]
        return nodes + [crew.TaskNode("all", "the plan", hwnd=105, depends_on=tuple("abcd"), run_fn=join, verify=check)], ends, joined

    def test_four_leaves_then_the_join(self):
        nodes, ends, joined = self.fan()
        r = swarm(4).run(nodes)
        self.assertEqual(set(r.states().values()), {"done"})
        self.assertEqual(joined["inputs"], dict(a="A", b="B", c="C", d="D"))
        self.assertGreaterEqual(joined["began"], max(ends.values()))
        self.assertEqual(r.runs["all"].output, "A+B+C+D")

    def test_a_failed_read_back_is_never_done(self):
        nodes, ends, joined = self.fan(bad=("c",))
        s = swarm(4)
        r = s.run(nodes)
        self.assertEqual(r.states(), dict(a="done", b="done", c="failed", d="done", all="skipped"))
        self.assertIsNone(r.runs["c"].output)
        self.assertEqual(joined, {}, "the join never ran on a part that was not read back")
        self.assertEqual(s.find(r.runs["c"].worker).state, "failed")
        self.assertEqual(r.text, "3 of 5 parts done and read back.")

    def test_only_true_counts(self):
        for verify in (lambda ctx, out: "yes", lambda ctx, out: 1, lambda ctx, out: None):
            r = swarm(1, verify=verify).run([crew.TaskNode("a", "a", hwnd=101, run_fn=lambda ctx: "x")])
            self.assertEqual(r.runs["a"].state, "failed")
        r = swarm(1, verify=lambda ctx, out: (True, "seen")).run([crew.TaskNode("a", "a", hwnd=101, run_fn=lambda ctx: "x")])
        self.assertEqual((r.runs["a"].state, r.runs["a"].readback), ("done", (True, "seen")))

    def test_without_a_read_back(self):
        nodes = lambda: [crew.TaskNode("a", "a", hwnd=101, run_fn=lambda ctx: "x")]
        r = swarm(1, verify=None).run(nodes())
        self.assertEqual(r.runs["a"].state, "failed", "verify_readback is on and nothing reads back: not done")
        self.assertIn("nothing read it back", r.runs["a"].why)
        r = swarm(1, crew.SwarmConfig(verify_readback=False), verify=None).run(nodes())
        self.assertEqual(r.runs["a"].state, "done")

    def test_circles_and_strangers_are_refused(self):
        run = lambda ctx: None
        with self.assertRaises(crew.CycleError):
            crew.SwarmLead(swarm(1), [crew.TaskNode("a", "a", depends_on=("b",), run_fn=run), crew.TaskNode("b", "b", depends_on=("a",), run_fn=run)])
        with self.assertRaises(crew.CycleError):
            crew.SwarmLead(swarm(1), [crew.TaskNode("a", "a", run_fn=run), crew.TaskNode("b", "b", depends_on=("a", "c"), run_fn=run), crew.TaskNode("c", "c", depends_on=("b",), run_fn=run)])
        for nodes in ([crew.TaskNode("a", "a", depends_on=("a",), run_fn=run)], [crew.TaskNode("a", "a", depends_on=("z",), run_fn=run)],
                      [crew.TaskNode("a", "a", run_fn=run), crew.TaskNode("a", "b", run_fn=run)], [crew.TaskNode("a", "a")]):
            with self.assertRaises(ValueError):
                crew.SwarmLead(swarm(1), nodes)

    def test_a_worker_out_of_time(self):
        done = []
        s = swarm(2, crew.SwarmConfig(worker_timeout_s=.3))

        def slow(ctx):
            time.sleep(.8)
            ctx.act("Type a line", lambda: done.append("late"))
        r = s.run([crew.TaskNode("slow", "slow", hwnd=101, run_fn=slow), crew.TaskNode("quick", "quick", hwnd=102, run_fn=lambda ctx: ctx.act("Type a line", lambda: done.append("quick")))])
        self.assertEqual(r.states(), dict(slow="failed", quick="done"))
        self.assertIn("longer than 0.3 s", r.runs["slow"].why)
        time.sleep(.7)
        self.assertEqual(done, ["quick"], "a worker whose time was over does nothing more")

    def test_lease_contention_in_the_plan(self):
        s, order = swarm(2), []

        def clip(ctx):
            order.append(("in", ctx.node.id))
            time.sleep(.1)
            ctx.act("Copy", lambda: None, resources=[leases.CLIPBOARD])
            order.append(("out", ctx.node.id))
        r = s.run([crew.TaskNode(k, k, hwnd=101 + i, resources=(leases.CLIPBOARD,), run_fn=clip) for i, k in enumerate("ab")])
        self.assertEqual(set(r.states().values()), {"done"})
        self.assertEqual([x[0] for x in order], ["in", "out", "in", "out"], "the clipboard was one at a time")


if __name__ == "__main__":
    unittest.main()
