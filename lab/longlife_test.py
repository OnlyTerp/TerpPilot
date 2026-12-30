"""Resources which should not accumulate between requests or failed starts."""
import asyncio
import ctypes
import io
import itertools
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace as Fake
import unittest
from unittest.mock import patch
from aiohttp.web import WebSocketResponse

from here import ROOT, SCRATCH
sys.path.insert(0, ROOT)
import native
if sys.platform != "win32":
    native.k.GetUserDefaultUILanguage = lambda: 0x409  # only to pick the English window captions on lab/elsewhere.py
    import comtypes.client
    from types import ModuleType
    sys.modules["_winapi"] = ModuleType("_winapi")  # styles imports it for Windows subprocesses
    module = comtypes.client.GetModule
    comtypes.client.GetModule = lambda dll: None if dll == "oleacc.dll" else module(dll)  # no actual COM in this fixture
import app, agentlog, agents, brain, desktop, dictate, fresh, gecko, hands, page, pc, pilot, privacy, sent, terminal, workers


class LongLife(unittest.TestCase):
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH)))

    def test_picture_and_text_limit_even_inside_one_request(self):
        book = sent.Book()
        book.begin("compare views")
        with patch.object(sent, "MOST", 64):
            call = book.ask(dict(role="plan"), "first", "x" * 100, None)
            self.assertTrue(call.seen)
            self.assertIsNone(call.picture)
            for _ in range(4):
                book.ask(dict(role="other"), "y" * 28, None, None)
            request = book.list[-1]
            self.assertLessEqual(sum(c.size for c in request.calls), 64)
            self.assertEqual(request.attempts(request.calls), dict(planner=1, other=4))

    def test_an_agent_with_too_many_windows_stays_private(self):
        turn = agentlog.Turn(windows=({}, {}))
        with patch.object(agentlog, "LINES", 2), patch.object(sent.BOOK, "windows", return_value=({}, {})):
            for _ in range(20):
                turn.more()
            self.assertLessEqual(len(turn.more_windows), agentlog.LINES)
            self.assertTrue(turn.shut)

    def test_only_one_new_driver_even_if_the_replacement_exits(self):
        driver = hands.Hands.__new__(hands.Hands)
        driver.lock, driver.sending = threading.Lock(), threading.Lock()
        driver.p = Fake(poll=lambda: 1)
        for tool in ("list_windows", "click"):
            with patch.object(driver, "again") as start, patch.object(driver, "trade", side_effect=EOFError) as trade:
                if tool == "click":
                    result = driver.rpc("tools/call", dict(name=tool))
                    self.assertEqual(result["content"][0]["text"], hands.UNKNOWN)
                else:
                    with self.assertRaisesRegex(RuntimeError, "driver exited"):
                        driver.rpc("tools/call", dict(name=tool))
                self.assertEqual(start.call_count, 1)
                self.assertEqual(trade.call_count, 1)

    def test_typed_and_voice_logs_share_space_and_never_replace_history(self):
        session = app.Session.__new__(app.Session)
        session.logs, session.file = self.data / "calls", None
        session.mode, session.hush, session.secrets = "", False, []
        problems = []
        session.full = problems.append
        session.logs.mkdir()
        old = session.logs / "old.jsonl"
        old.write_bytes(b"old\n" * 100)
        with patch.object(app.Session, "LOG_BYTES", 650, create=True), patch.object(sent, "BOOK", sent.Book()):
            session.log("answer", yes=True)
            typed = next(session.logs.glob("*_typed.jsonl"))
            first = typed.read_bytes()
            with open(session.logs / "today.jsonl", "a", encoding="utf-8") as session.file:
                session.log("heard", text="hello")
                session.log("said", text="界" * 70)
            session.file = None
            session.log("answer", text="界" * 70)
            self.assertEqual(len(problems), 2)
            self.assertEqual(typed.read_bytes(), first)
            self.assertEqual(old.read_bytes(), b"old\n" * 100)
            self.assertIn("hello", (session.logs / "today.jsonl").read_text())
            self.assertLessEqual(sum(p.stat().st_size for p in session.logs.iterdir()), 650)
            old.unlink()
            with patch.object(time, "monotonic", return_value=time.monotonic() + 65):
                session.log("answer", text="界" * 70)
            self.assertIn("界" * 70, typed.read_text(encoding="utf-8"))

    def test_idle_orders_wake_only_for_due_work(self):
        session = app.Session.__new__(app.Session)
        session.state, session.begun, session.pending = "idle", None, None
        checks, updates, sleeps = [], [], []
        session.line = Fake(show=lambda: updates.append(sum(sleeps)))
        session.deaf = lambda: checks.append(sum(sleeps))
        session.overdue = lambda: None
        def advance(seconds):
            if sum(sleeps) + seconds > 1.0001:
                raise StopIteration
            sleeps.append(seconds)
        with patch.object(time, "sleep", advance), self.assertRaises(StopIteration):
            session.watch_orders()
        self.assertEqual([round(x, 3) for x in checks], [i / 10 for i in range(1, 11)])
        self.assertEqual([round(x, 3) for x in updates], [.3, .6, .9])
        self.assertLessEqual(len(sleeps), 10)

    def test_only_live_windows_keep_their_numbers(self):
        visible = {1, 2}
        def inventory(tool):
            rows = [dict(window_id=h, pid=1, title=str(h), app_name="editor.exe", minimized=False,
                         is_on_screen=True, bounds=dict(width=500), z_index=h) for h in visible]
            return dict(ok=True, data=dict(windows=rows))
        with patch.object(threading.Thread, "start"):
            desk = desktop.Desktop(Fake(call=inventory))
        with (patch.object(native, "titles", lambda: [(h, 1, str(h)) for h in visible]),
              patch.object(native, "shape", lambda h: (False, False)),
              patch.object(native, "elsewhere", lambda h: False),
              patch.object(native.u, "IsWindow", lambda h: getattr(h, "value", h) in (1, 2, 2001)),
              patch.object(fresh.u, "IsWindow", lambda h: getattr(h, "value", h) in (1, 2, 2001))):
            desk.windows()
            for h in range(3, 1003):
                visible.add(h)
                desk.windows()
                visible.remove(h)
            old = desk.numbers.copy()
            visible.remove(2)  # hidden but alive
            desk.windows()
            desk.watch_once = lambda: setattr(desk, "watching", False)
            desk.watch()
            visible.update((2, 2001))
            desk.windows()
        print("closed windows retained per 1000:", len(desk.numbers) - 3)
        self.assertEqual(len(desk.numbers), 3)
        self.assertEqual((desk.numbers[1], desk.numbers[2]), (old[1], old[2]))
        self.assertNotIn(desk.numbers[2001], old.values(), "a number in a plan must not target another window")

    def test_old_picture_is_not_held_alive_by_a_failed_model_traceback(self):
        import gc
        import weakref
        class Picture(str):
            pass
        def fail(text, on_text, picture):
            raise RuntimeError("authentication failed")
        book = sent.Book()
        book.begin("compare views")
        with patch.object(sent, "BOOK", book), patch.object(sent, "named", return_value=dict(role="plan")):
            model = sent.watch(Fake(ask=fail, sees=True), {}, "")
            picture = Picture("x" * 90)
            ref = weakref.ref(picture)
            try:
                model.ask("inspect", picture=picture)
            except RuntimeError as e:
                self.assertIn("authentication", str(e))
            else:
                self.fail("the model failure was swallowed")
            del picture
            with patch.object(sent, "MOST", 100):
                book.ask(dict(role="plan"), "second", "y" * 80, None)
            gc.collect()
            self.assertIsNone(ref())

    def test_a_closed_private_window_stays_hidden_if_windows_reuses_its_handle(self):
        book = sent.Book()
        book.session = Fake(desktop=Fake(numbers={88: 1}))
        book.veiled[88] = True
        call = book.ask(dict(role="plan"), '{"window":1,"app":"browser","title":"Private tab"}', None, None)
        with patch.object(threading.Thread, "start"), patch.object(sent, "BOOK", book), patch.object(native.u, "IsWindow", lambda h: False):
            desk = desktop.Desktop(Fake())
            desk.watch_once = lambda: setattr(desk, "watching", False)
            desk.watch()
        book.veiled[88] = False
        cover = sent.Cover(book.list[0], [call], book.veiled)
        self.assertNotIn("Private tab", cover("Private tab"))

    def test_browser_references_and_private_titles_expire_only_with_the_window(self):
        with patch.object(threading.Thread, "start"):
            desk = desktop.Desktop(Fake())
        caches = [(page, "fields"), (dictate.Box, "bars"), (native, "FED"), (pc, "SHIFTED"),
                  (pilot, "PATIENCE"), (terminal, "TOLD"), (privacy.names, "sites"),
                  (gecko, "known"), (privacy.names, "programs"), (sent.BOOK, "veiled"), (sent.BOOK, "looked")]
        held = []
        for owner, attr in caches:
            pair = attr in ("known", "programs")
            live = (1, 93) if pair else 1
            contents = {(i, 92) if pair else i: "private" for i in range(2, 1002)}
            contents[live] = "live"
            self.enterContext(patch.object(owner, attr, contents))
            held.append((attr, contents, live))
        desk.watch_once = lambda: setattr(desk, "watching", False)
        alive = lambda h: getattr(h, "value", h) == 1
        with patch.object(fresh.u, "IsWindow", alive), patch.object(native.u, "IsWindow", alive):
            desk.watch()
        print("stale entries per 1000:", {k: len(c) - 1 for k, c, _ in held})
        for name, contents, live in held:
            with self.subTest(cache=name):
                self.assertEqual(len(contents), 1)
                self.assertEqual(contents[live], "live")

    def test_writing_leaves_no_permanent_entry_for_every_private_path(self):
        path = self.data / "call.txt"
        def while_writing():
            lock = pc.KEEPS[os.path.normcase(path)]
            self.assertTrue(lock.locked())
            pc.keep(path.with_name("other.txt"), "independent")
            self.assertIs(pc.KEEPS[os.path.normcase(path)], lock)
        pc.keep(path, "one", before_replace=while_writing)
        def stopped():
            raise pc.Trouble("stop")
        with self.assertRaises(pc.Trouble):
            pc.keep(path, "two", before_replace=stopped)
        self.assertEqual(path.read_text(), "one")
        self.assertFalse(path.with_suffix(".txt.new").exists())
        with patch.object(pc.os, "fsync"):  # no need to force a thousand fixture files to stable storage
            for n in range(1000):
                pc.keep(self.data / f"{n}.txt", "hello")
        retained = [key for key in pc.KEEPS if key.startswith(os.path.normcase(self.data))]
        print("retained numerical file locks per 1000:", sum(Path(x).stem.isdigit() for x in retained))
        self.assertEqual(len(retained), 0)

    def test_only_agents_kept_for_follow_up_keep_waiting_threads(self):
        team = workers.Workers.__new__(workers.Workers)
        team.host, team.all, team.closed = Fake(), [], True
        timers, released = [], []
        team.let_go, team.pump = released.append, lambda: None
        # Capture real timers (and their cancellation flags) without starting hundreds of threads.
        with patch.object(threading.Timer, "start", lambda t: timers.append(t)), patch.object(workers, "WORK", self.data):
            for n in range(40):
                job = workers.Worker(team, str(n), "compare prices")
                job.card = job.save = lambda: None
                job.state, job.ended, job.claude = "done", n + 1, Fake(worker=job)
                team.all.append(job)
                team.finished(job)
            waiting = [timer for timer in timers if not timer.finished.is_set()]
            self.assertEqual(len(released), 40 - workers.KEEP)
            self.assertEqual(len(waiting), workers.KEEP)
            job.state, job.ended = "working", None     # follow-up raced expiry
            waiting[-1].function()
            self.assertIsNotNone(job.claude)
            for job in team.all:
                job.drop()
            self.assertFalse(any(not timer.finished.is_set() for timer in timers))

    def test_every_team_reply_arrives_but_only_latest_twenty_stay(self):
        a, delivered = object.__new__(agents.Agents), []
        a.answers, a.open, a.lock, a.answer_ids = {}, {}, threading.RLock(), itertools.count()
        a.host = Fake(log=lambda *args, **kwargs: None)
        a.veiled, a._unlocked_for_reply = lambda conv: False, lambda: True
        a.push = a._last_contact = lambda *args, **kwargs: None
        a.settle = lambda team, key, text: delivered.append(text)
        for i in range(1000):
            a.answered(dict(team="group", conv=dict(app="omp", id=i), since=0, turn=Fake(end=lambda *args: None)), str(i).zfill(2048))
        self.assertEqual(delivered, [str(i).zfill(2048) for i in range(1000)])
        print("team replies retained per 1000:", len(a.answers), "characters:", sum(len(x["text"]) for x in a.answers.values()))
        self.assertEqual(len(a.answers), 20)
        self.assertEqual(set(a.answers), {("omp", i) for i in range(980, 1000)})

    def test_restoring_old_replies_does_not_displace_newer_ones(self):
        a, now = object.__new__(agents.Agents), time.time()
        a.off, a.lock, a.answer_ids = threading.Event(), threading.RLock(), itertools.count()
        a.veiled, a.save = lambda conv: False, lambda: None
        rows = [dict(app="omp", id=i) for i in range(20)]
        a.was = dict(answers=[dict(conv=c, at=now - 20 + i) for i, c in enumerate(rows)])
        a.answers = {("omp", 20): dict(at=now)}
        a.restore_answers([dict(app="omp", ok=True, rows=rows)])
        self.assertEqual(set(a.answers), {("omp", i) for i in range(1, 21)})

    def test_stderr_without_line_breaks_keeps_a_diagnostic_not_the_whole_day(self):
        b, threads, start = object.__new__(brain.ClaudeBrain), [], threading.Thread.start
        end = "終" * 600
        b.plan_only, b.start = False, lambda: Fake(stderr=io.BytesIO(b"a" * 1024 * 1000 + end.encode()))
        def record(t):
            threads.append(t)
            start(t)
        with patch.object(threading.Thread, "start", record):
            b.up()
        for t in threads:
            t.join(2)
            self.assertFalse(t.is_alive())
        kept = b"".join(b.err) if isinstance(b.err, list) else bytes(b.err)
        print("stderr retained bytes per 1000 KiB plus Unicode tail:", len(kept))
        self.assertTrue(kept.endswith(end.encode()))
        self.assertLessEqual(len(kept), 4096)

    @unittest.skipUnless(sys.platform == "win32", "native handle table")
    def test_closed_workers_release_events_and_waitable_timers(self):
        import habits, pins
        def valid(h):
            return bool(pc.k.GetHandleInformation(ctypes.c_void_p(h), ctypes.byref(ctypes.c_ulong())))
        host = Fake(data=self.data, push=lambda **kw: None, log=lambda *a, **kw: None)
        for waits in (True, False):  # failed startup before starting the thread; normal exit
            with self.subTest(waits=waits):
                worker = pc.Timers(self.data / "timers.json", self.fail, bell=Fake(keep=lambda entries: True), waits=waits)
                handles = list(map(int, (worker.poke, worker.alarm.handle, worker.waker.handle)))
                self.assertTrue(all(map(valid, handles)))
                worker.close()
                self.assertEqual(list(map(valid, handles)), [False] * 3)
                worker.close()
        for kind in (pins.Pins, habits.Habits):
            with self.subTest(worker=kind.__name__):
                with patch.object(habits.Habits, "wakers"), patch.object(habits.Habits, "tell_windows"):
                    worker = kind(host)
                    h = int(worker.wake)
                    self.assertTrue(valid(h))
                    worker.close()
                    self.assertFalse(valid(h))


class Disconnected(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        s = self.server = object.__new__(app.Server)
        s.others, s.latest, s.program, s.session, s.keys = {}, {}, None, None, {}
        s.current_settings, s.phone_state = lambda: {}, lambda: dict(t="phone")

    async def test_reset_during_panel_open(self):
        class Panel(WebSocketResponse):
            async def send_json(self, m):
                raise ConnectionResetError
        with patch.object(app.tongue, "choices", return_value=[]), patch.object(app.terppilot, "connect", return_value={}):
            for _ in range(1000):
                with self.assertRaises(ConnectionResetError):
                    await self.server.other(Panel(), "panel")
        print("failed sockets retained per 1000:", len(self.server.others))
        self.assertEqual(len(self.server.others), 0)

    async def test_cancelled_panel_drops_ear_monitor(self):
        began, left = asyncio.Event(), asyncio.Event()
        async def listen(ws):
            began.set()
            try:
                await asyncio.Future()
            finally:
                left.set()
        self.server.tell_ears = listen
        class Panel:
            async def send_json(self, m):
                pass
            def __aiter__(self):
                return self
            async def __anext__(self):
                await asyncio.Future()
        handler = asyncio.create_task(self.server.other(Panel(), "panel"))
        await asyncio.wait_for(began.wait(), 2)
        handler.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await handler
        await asyncio.sleep(0)
        self.assertTrue(left.is_set())
        self.assertFalse(self.server.others)

    async def test_practice_reset_returns_words_to_the_user(self):
        shown, back = threading.Event(), threading.Event()
        s = self.server.session = Fake(mode="", state="idle", pending=None, drafting=False, push=lambda **kw: None)
        room = s.room = app.rehearsal.Room(Fake(s=s))
        room.on = True
        room.show = shown.set
        there = room.there
        def change(on, *args):
            there(on, *args)
            if not on:
                back.set()
        room.there = change
        class Practice:
            def __aiter__(self):
                return self
            async def __anext__(self):
                if not await asyncio.to_thread(shown.wait, 2):
                    raise TimeoutError
                raise ConnectionResetError
        with self.assertRaises(ConnectionResetError):
            await self.server.other(Practice(), "practice")
        await asyncio.to_thread(back.wait, 1)
        with patch.object(app.rehearsal.time, "perf_counter", return_value=time.perf_counter() + 10):
            room.look()
        print("practice still intercepts words after disconnect and grace:", room.on)
        self.assertFalse(room.on)
        self.assertFalse(self.server.others)


if __name__ == "__main__":
    unittest.main()
