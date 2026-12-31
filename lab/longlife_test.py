"""Resources which should not accumulate between requests or failed starts."""
import asyncio
import ctypes
import errno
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
import app, agentlog, agents, brain, desktop, dictate, fresh, gecko, hands, page, pc, pilot, privacy, receipts, sent, terminal, workers


class LongLife(unittest.TestCase):
    def setUp(self):
        self.data = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH)))

    def test_only_possible_chat_orders_read_the_current_address(self):
        import teamchat
        chat = teamchat.Teamchat.__new__(teamchat.Teamchat)
        browser = Fake(tap=True, at={"window_id": 7})
        with patch.object(page, "address", side_effect=["https://app.slack.com/client/T/C", "https://web.whatsapp.com/", "https://discord.com/channels/1/2"]) as address:
            for order in ("set a timer for ten minutes", "find receipt.pdf", "what is 23 times 7"):
                self.assertFalse(chat.whole(order, browser))
                self.assertIsNone(chat.quick(order, browser))
            address.assert_not_called()
            self.assertEqual(chat.quick("set my status to idle", browser)["text"], "Idle")
            self.assertIsNone(chat.quick("anything urgent in discord", browser))
            self.assertEqual(chat.quick("set my status to idle", browser)["set"], "idle")
            self.assertEqual(address.call_count, 3)
            self.assertEqual(chat.quick("anything urgent in discord", None)["in"], "discord")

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

    def test_confirmations_survive_conversation_limit_and_restart(self):
        logs = self.data / "calls"
        logs.mkdir()
        old = logs / "earlier.jsonl"
        old.write_text("hello\n")
        (self.data / "settings.json").write_text('{"keep": 30}')
        with patch.object(sent, "BOOK", sent.Book()):
            for i, what in enumerate(("Send the note", "Pay the bill", "Delete the draft")):
                session = app.Session.__new__(app.Session)
                session.logs, session.file, session.full = logs, None, lambda e: None
                session.mode, session.hush, session.secrets = "", False, []
                session.LOG_BYTES = 4096 if i == 1 else 1
                session.log("hold", asked=1, what=what, item="the first one", job=True)
                session.LOG_BYTES = 1  # even when the question fit but the answer didn't
                session.log("answer", asked=1, yes=True, how="click")
                session.log("step", text="Pressed it", ok=True, ms=3)
                session.log("result", status="unverified", say="I tried.", ms=20)
                session.log("result", status="done", say="small talk", ms=5)
        rows = receipts.page(logs)
        self.assertCountEqual([x["ask"] for x in rows], ["Send the note: the first one", "Pay the bill: the first one", "Delete the draft: the first one"])
        self.assertTrue(all(x["yes"] and "could not make sure" in x["came"] for x in rows))
        self.assertIn("yes to 3 things", receipts.told(logs))
        self.assertEqual(old.read_text(), "hello\n")
        self.assertNotIn("small talk", "".join(p.read_text() for p in logs.iterdir()))

    def writes(self, logs):
        """A program of its own on this folder, with its conversation log full from the start."""
        session = app.Session.__new__(app.Session)
        session.logs, session.file, session.full = logs, None, lambda e: None
        session.mode, session.hush, session.secrets, session.LOG_BYTES = "", False, [], 1
        return session

    def confirms(self, session, what, asked=1, yes=True):
        session.log("hold", asked=asked, what=what, job=True)
        session.log("answer", asked=asked, yes=yes, how="click")
        session.log("result", status="done", say=f"{what}: over.", ms=5)

    def test_a_full_disk_does_not_spoil_the_next_confirmation(self):
        logs, real = self.data / "calls", Path.open
        session, told = self.writes(logs), []
        session.full = told.append
        class Half:
            def __init__(self, file): self.file = file
            def __getattr__(self, name): return getattr(self.file, name)
            def __enter__(self): return self
            def __exit__(self, *a): self.file.close()
            def write(self, line):
                self.file.write(line[:len(line) // 2])
                raise OSError(errno.ENOSPC, "No space left on device")
        with patch.object(sent, "BOOK", sent.Book()):
            self.confirms(session, "Pay the first")
            with patch.object(Path, "open", lambda p, *a, **k: Half(real(p, *a, **k)) if p.suffix == ".answers" else real(p, *a, **k)):
                self.confirms(session, "Pay the second", 2)
            self.assertIn(errno.ENOSPC, [e.errno for e in told])
            self.confirms(session, "Pay the third", 3)
        rows = {r["ask"]: r["yes"] for r in receipts.page(logs)}
        self.assertEqual({k: v for k, v in rows.items() if k != "Pay the second"}, {"Pay the first": True, "Pay the third": True})
        self.assertIsNone(rows.get("Pay the second"), "an answer that was not kept is not made up")

    def test_two_programs_at_once_never_take_each_others_answer(self):
        logs = self.data / "calls"
        one, two = self.writes(logs), self.writes(logs)
        with patch.object(sent, "BOOK", sent.Book()):
            one.log("hold", asked=1, what="Pay the bill", job=True)
            two.log("hold", asked=1, what="Delete the draft", job=True)
            one.log("answer", asked=1, yes=False, how="click")
            two.log("answer", asked=1, yes=True, how="click")
            one.log("result", status="declined", say="Not paid.", ms=5)
            two.log("step", text="Deleted it", ok=True, ms=5)
            two.log("result", status="done", say="Deleted.", ms=5)
        rows = {r["ask"]: (r["yes"], r["came"]) for r in receipts.page(logs)}
        self.assertEqual(rows["Pay the bill"], (False, ""))
        self.assertEqual(rows["Delete the draft"][0], True)
        self.assertIn("Deleted it", rows["Delete the draft"][1])

    def test_an_open_question_never_gets_the_answer_of_another_program(self):
        logs = self.data / "calls"
        (self.data / "settings.json").write_text('{"keep": 30}')
        one, two = self.writes(logs), self.writes(logs)
        one.LOG_BYTES = two.LOG_BYTES = 1 << 20         # both in the one file for what is typed on a day
        with patch.object(sent, "BOOK", sent.Book()):
            one.log("hold", asked=1, what="Pay the bill", job=True)
            two.log("hold", asked=1, what="Delete the draft", job=True)
            one.log("answer", asked=1, yes=True, how="click")
        self.assertEqual({r["ask"]: r["yes"] for r in receipts.page(logs)}, {"Pay the bill": True, "Delete the draft": None})

    def test_what_another_program_did_is_not_what_came_of_his_yes(self):
        logs = self.data / "calls"
        one, two = self.writes(logs), self.writes(logs)
        one.LOG_BYTES = two.LOG_BYTES = 1 << 20
        with patch.object(sent, "BOOK", sent.Book()):
            one.log("hold", asked=1, what="Pay the bill", job=True)
            one.log("answer", asked=1, yes=True, how="click")
            two.log("step", text="Opened Spotify", ok=True, ms=5)
            two.log("result", status="done", say="Spotify is open.", ms=5)
            row = receipts.page(logs)[0]        # it crashed, or is still at it
            self.assertEqual((row["yes"], row["came"]), (True, "What came of it is not in the log."))
            one.log("step", text="Paid it", ok=True, ms=5)
            one.log("result", status="done", say="Paid.", ms=5)
        self.assertIn("Paid it", receipts.page(logs)[0]["came"])

    def test_confirmations_go_on_after_he_deletes_the_folder(self):
        import shutil
        logs = self.data / "calls"
        session, told = self.writes(logs), []
        session.full = told.append
        with patch.object(sent, "BOOK", sent.Book()):
            self.confirms(session, "Pay the first")
            shutil.rmtree(logs)
            self.confirms(session, "Pay the second", 2)
        self.assertEqual([r["ask"] for r in receipts.page(logs)], ["Pay the second"])
        self.assertFalse([e for e in told if e.errno != errno.EFBIG])

    def test_forgetting_takes_half_a_line_as_well(self):
        path, now = self.data / "today.answers", time.time()
        path.write_text(f'{{"at": {now - 900}, "kind": "hold", "what": "Pay the first"}}\n{{"at": {now - 60}, "kind": "hold", "what": "Pay Juniper', "utf-8")
        privacy.cut(path, lambda x: privacy.when(x) < now - 600)
        left = path.read_text("utf-8")
        self.assertIn("Pay the first", left)
        self.assertNotIn("Juniper", left)

    def test_restarts_do_not_keep_open_files_or_finish_an_earlier_payment(self):
        logs = self.data / "calls"
        with patch.object(sent, "BOOK", sent.Book()), patch.object(time, "time", return_value=time.time()):
            for verb in ("Pay", "Send", "Delete"):
                session = app.Session.__new__(app.Session)
                session.logs, session.file, session.full = logs, None, lambda e: None
                session.mode, session.hush, session.secrets, session.LOG_BYTES = "", False, [], 1
                session.log("hold", asked=1, what=verb, job=True)
                session.log("answer", asked=1, yes=True, how="click")
                if verb == "Delete":
                    session.log("step", text="Deleted", ok=True, ms=2)
                    session.log("result", status="done", say="Deleted.", ms=5)
        rows = {r["ask"]: r["came"] for r in receipts.page(logs)}
        self.assertIn("Deleted", rows["Delete"])
        self.assertNotIn("Deleted", rows["Pay"] + rows["Send"])

    def test_history_ignores_other_peoples_answers_even_after_expiry(self):
        logs = self.data / "calls"
        logs.mkdir()
        foreign = [logs / name for name in ("homework.answers", "2026-05-03_0000abef.answers")]
        text = '{"at":1,"kind":"hold","asked":1,"what":"Foreign question"}\n'
        for path in foreign:
            path.write_text(text, encoding="utf-8")
            os.utime(path, (1, 1))
        with patch.object(sent, "BOOK", sent.Book()):
            self.confirms(self.writes(logs), "Send the note")
        self.assertEqual([r["ask"] for r in receipts.page(logs)], ["Send the note"])
        self.assertEqual(len(receipts.read(logs)), 1)
        self.assertEqual(privacy.tidy(self.data, 1), 0)
        self.assertEqual(privacy.tidy(self.data, 0), 1)
        self.assertEqual({p.name: p.read_text("utf-8") for p in logs.iterdir()}, {p.name: text for p in foreign})

    def test_an_existing_file_is_not_the_new_journal(self):
        logs = self.data / "calls"
        logs.mkdir()
        existing = logs / (time.strftime("%Y-%m-%d") + "_0000abef.answers")
        existing.write_bytes(b"his notes")
        token = receipts.secrets.token_hex
        choices = iter(("0000abef", "1234cafe"))
        with patch.object(sent, "BOOK", sent.Book()), patch.object(receipts.secrets, "token_hex", lambda n: next(choices) if n == 4 else token(n)):
            self.confirms(self.writes(logs), "Pay the bill")
        self.assertEqual(existing.read_bytes(), b"his notes")
        self.assertEqual([r["ask"] for r in receipts.page(logs)], ["Pay the bill"])

    def test_separate_confirmation_history_never_outlasts_the_log_setting_or_90_days(self):
        p = privacy.Privacy.__new__(privacy.Privacy)
        s = Fake(notes=Fake(all=lambda *_: []), timers=Fake(all=[], ringing=[], unread=False))
        for keep, limit in ((1, 1), (30, 30), (90, 90), (180, 90)):
            with self.subTest(keep=keep), patch.object(sent, "BOOK", sent.Book()):
                data = self.data / str(keep)
                data.mkdir()
                (data / "settings.json").write_text(f'{{"keep": {keep}}}')
                p.host = Fake(data=data, s=s, addons={})
                logs = data / "calls"
                self.confirms(self.writes(logs), "Send to Ana")
                self.assertEqual(p.found(), ["separate confirmation history"])
                self.assertIn(f"confirmation history goes after {limit} day", p.have())
                journal = next(logs.glob("*.answers"))
                talk = logs / "talk.jsonl"
                talk.write_text("{}\n")
                now = time.time()
                for path in (journal, talk):
                    os.utime(path, (now, now))
                with patch.object(time, "time", return_value=now + limit * 86400 - 1):
                    privacy.tidy(data, p.days())
                    self.assertEqual([x["ask"] for x in receipts.page(logs)], ["Send to Ana"])
                with patch.object(time, "time", return_value=now + limit * 86400 + 1):
                    privacy.tidy(data, p.days())
                    self.assertEqual(receipts.read(logs), [])
                    self.assertFalse(journal.exists())
                    self.assertEqual(talk.exists(), keep > limit)

    def test_zero_disables_the_separate_copy_but_not_the_ordinary_log(self):
        logs, settings = self.data / "calls", self.data / "settings.json"
        with patch.object(sent, "BOOK", sent.Book()):
            self.confirms(self.writes(logs), "Pay the bill")
            journal = next(logs.glob("*.answers"))
            settings.write_text('{"keep":')
            privacy.tidy(self.data, privacy.retention(self.data))
            self.assertTrue(journal.exists(), "unreadable settings are not a request to delete")
            settings.write_text('{"keep": 0}')
            session = self.writes(logs)
            session.LOG_BYTES = 4096
            self.confirms(session, "Delete the draft")
            privacy.tidy(self.data, privacy.retention(self.data))
            self.assertFalse(journal.exists())
            self.confirms(session, "Send the note", 2)
        self.assertFalse(list(logs.glob("*.answers")))
        self.assertCountEqual([r["ask"] for r in receipts.page(logs)], ["Delete the draft", "Send the note"])

    def test_idle_orders_wake_only_for_due_work(self):
        session = app.Session.__new__(app.Session)
        session.state, session.begun, session.pending = "idle", None, None
        checks, updates, sleeps = [], [], []
        session.jobs = app.outside.Jobs()
        session.line = Fake(show=lambda: updates.append(sum(sleeps)), apart=[], shown=[])
        session.deaf = lambda: checks.append(sum(sleeps))
        session.overdue = lambda: None
        session.early = lambda: None
        session.next_look = lambda: .025
        def resume():
            self.assertFalse(sleeps, "an idle order watcher should wait for work, not poll")
            session.state = "live"
        session.orders = Fake(clear=lambda: None, wait=resume)
        def advance(seconds):
            if sum(sleeps) + seconds > .301:
                raise StopIteration
            sleeps.append(seconds)
        with patch.object(time, "sleep", advance), self.assertRaises(StopIteration):
            session.watch_orders()
        self.assertEqual([round(x, 3) for x in checks], [.1, .2, .3])
        self.assertEqual([round(x, 3) for x in updates], [.3])
        self.assertEqual(len(sleeps), 12)

    def test_talk_only_reads_the_end_of_a_long_call(self):
        session = app.Session.__new__(app.Session)
        session.logs = self.data
        log = self.data / "call.jsonl"
        with log.open("wb") as out:
            out.write(b'{"kind":"heard","text":"from the start"}\n')
            out.write(b'{"kind":"step","text":"' + b'x' * 2_000_000 + b'"}\n')
            for n in range(12):
                out.write(('{"kind":"heard","text":"tea %d"}\r\n' % n).encode())
            out.write(b'{"kind":"said","text":"Okay"}\n{"kind":"heard","text":"K\xc3')
        import tracemalloc
        tracemalloc.start()
        try:
            previous = session.earlier()
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(previous, [("user", f"tea {n}") for n in range(3, 12)] + [("assistant", "Okay")])
        print("opening Talk after a long call, peak bytes:", peak)
        self.assertLess(peak, 1_500_000)

    def test_talk_does_not_reach_past_a_long_silent_call(self):
        session = app.Session.__new__(app.Session)
        session.logs = self.data
        old = self.data / "old.jsonl"
        old.write_bytes(b'{"kind":"heard","text":"from yesterday"}\n')
        os.utime(old, (time.time() - 60,) * 2)
        with (self.data / "silent.jsonl").open("wb") as out:
            out.write(b'{"kind":"step","text":"' + b'x' * 2_000_000 + b'"}\n')
        self.assertEqual(session.earlier(), [])

    def test_history_does_not_copy_the_entire_call(self):
        path = self.data / "full.jsonl"
        with path.open("w", encoding="utf-8") as log:
            log.write('{"at":1,"kind":"hold","what":"Pay now"}\n')
            log.write('{"at":2,"kind":"said","text":"' + "a" * 1_000_000 + '"}\n')
        import tracemalloc
        tracemalloc.start()
        try:
            reader = receipts.entries(path)
            self.assertEqual(next(reader)["what"], "Pay now")
            peak = tracemalloc.get_traced_memory()[1]
            reader.close()
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 128 * 1024)

    def test_loading_commands_does_not_keep_every_unused_translation(self):
        import tongue, tracemalloc
        # A language change must not depend on reopening the installation folder.
        samples = {c: d["says"] for c, d in list(tongue.ALL.items())[:3]}
        with patch.object(Path, "read_bytes", side_effect=OSError):
            for c in tongue.ALL:
                self.assertIsInstance(tongue.ALL[c]["do"], dict)
            for c, says in samples.items():
                self.assertEqual(tongue.ALL[c]["says"], says)
        tracemalloc.start()
        try:
            packs = tongue.read()
            live = tracemalloc.get_traced_memory()[0]
        finally:
            tracemalloc.stop()
        self.assertEqual(packs.keys(), tongue.ALL.keys())
        print("translation tables retained bytes:", live)
        self.assertLess(live, 10 * 1024 * 1024)

    def test_identical_looks_share_pixels_and_closed_windows_let_go(self):
        import numpy as np
        import sight
        window = Fake(at={"window_id": 7654}, canvas=(0, 0, 64, 20))
        whole = np.arange(80 * 64 * 3, dtype=np.uint8).reshape(80, 64, 3)
        with (patch.object(sight.Sight, "windows", {}),
              patch.object(sight, "capture", return_value=(whole, (0, 0), 1.0, 1.0)) as snap,
              patch.object(native, "kind", return_value="Canvas"),
              patch.object(fresh.u, "IsWindow", lambda hwnd: hwnd.value != 7654)):
            watch = sight.Sight.of(window)
            watch.read = watch.given = watch.shot(window)
            watch.language = sight.tongue.code
            watch.place = watch.corner, watch.k, watch.size
            watch.look(window, None)
            self.assertEqual(snap.call_count, 2)
            np.testing.assert_array_equal(watch.image, whole[:20])
            self.assertFalse(np.shares_memory(watch.read, whole), "a narrow strip pins a full screenshot")
            self.assertIs(watch.image, watch.given)
            fresh.Kept.forget()
            self.assertNotIn(7654, sight.Sight.windows)
            np.testing.assert_array_equal(watch.given, whole[:20])

    def test_game_rows_do_not_accumulate_across_boards(self):
        import react
        for fn in (react.worth, react.slid):
            self.addCleanup(fn.cache_clear)
            fn.cache_clear()
            row = (4, 4, 2, 2)
            first = fn(row)
            for i in range(10000):
                fn(tuple(2 << (i // step % 10) for step in (1, 10, 100, 1000)))
            self.assertEqual(fn(row), first)
            self.assertLessEqual(fn.cache_info().currsize, 8192)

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
