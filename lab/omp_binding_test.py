"""The final OMP list can be stale by the time a direct request reaches the inbox."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agents_test import Host, Hub, SCRATCH, agents
from agent_connect import mailbox
from agent_connect.adapters import omp
from agent_connect.core import ConnectError


class Binding(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH)))
        self.ad = omp.OmpAdapter()
        self.enterContext(patch.object(omp, "agent_dir", return_value=str(self.home)))
        self.enterContext(patch.object(omp, "program", return_value="fixture"))
        self.enterContext(patch.object(omp.procs, "pids", return_value=set()))
        self.enterContext(patch.object(omp.procs, "is_running", return_value=True))
        self.enterContext(patch.object(omp.psutil, "Process", return_value=SimpleNamespace(create_time=lambda: 1000)))
        self.enterContext(patch.object(self.ad, "connection", return_value="b"*32))
        self.launch = self.enterContext(patch.object(self.ad, "_start", side_effect=AssertionError("no fallback")))
        self.mail = Path(self.ad._folder)
        self.mail.mkdir()
        self.original = dict(v=1, id="01234567-1111-2222-3333-456789abcdef", title="Login", cwd=str(self.home),
                             file="", checksReady=True, target="a"*32, connection="b"*32, state="working", changed=1000100, pid=41, began=1000000)
        self.write()
        self.enterContext(patch.object(agents.parts, "stays", return_value=True))
        self.host = Host()
        self.host.data = self.home
        self.a = agents.Agents(self.host, Hub({"omp":self.ad}))
        self.addCleanup(self.a.close)
        self.a.private = lambda *args: False
        self.a.session_rules = lambda: ()
        self.a.book = lambda *a, **kw: SimpleNamespace(shut=True, end=lambda **kw: None)
        self.a.seen = lambda *a, **kw: "landed"
        self.a.follow = lambda *a, **kw: None
        self.sink = []
        def pickup(delay):
            if delay == mailbox.POLL / 2:
                return  # Only simulate receiver pickup on a full mailbox poll.
            letter, = self.mail.glob("*.msg")
            self.sink.append(json.loads(letter.read_text(encoding="utf-8")))
            letter.unlink()
            letter.with_suffix(".yes").write_text('{"ok":true}', encoding="utf-8")
        clock = SimpleNamespace(time=lambda: 1001, monotonic=lambda: 10, sleep=pickup)
        self.enterContext(patch.object(mailbox, "time", clock))
        self.enterContext(patch.object(omp, "time", clock))

    def write(self, **changes):
        row = dict(self.original, **changes)
        (self.mail / f"{row['id']}.{row['pid']}.json").write_text(json.dumps(row), encoding="utf-8")

    def say(self, raw="Hey OMP, check the build"):
        step = self.a.direct_request(raw)
        self.assertIsNotNone(step)
        return self.a.direct_run(step, cancelled=lambda:False)

    def test_working(self):
        self.assertEqual(self.say()["status"], "done")
        self.assertEqual(len(self.sink), 1)
        self.assertEqual(self.sink[0]["target"], self.original["target"])
        self.assertTrue(self.sink[0]["text"].endswith("\ncheck the build"))
        self.assertFalse(self.sink[0]["now"])

    def test_uncapable_live_receiver(self):
        for value in (False, None, 1, "true", "false"):
            with self.subTest(value=value):
                self.write(checksReady=value)
                self.assertEqual(self.say()["status"], "fail")
                self.assertFalse(self.sink)
        del self.original["checksReady"]
        self.write()
        self.assertEqual(self.say()["status"], "fail")
        self.assertFalse(self.sink)
        self.ad.send(self.ad.list()[0], "ordinary")
        self.assertEqual([m["text"] for m in self.sink], ["ordinary"])

    def test_lost_capability_after_publication(self):
        publish = mailbox.write
        def update(path, text):
            publish(path, text)
            self.write(checksReady=False)
        with patch.object(mailbox, "write", side_effect=update) as attempted:
            self.assertEqual(self.say()["status"], "fail")
            attempted.assert_called_once()
        self.assertFalse(self.sink or list(self.mail.glob("*.msg")))

    def test_changed_after_list(self):
        send = self.ad.send
        for changes in [dict(target="e"*32), dict(began=1000100), dict(state="waiting", changed=1000200)]:
            with self.subTest(changes=changes):
                self.write()
                def update(*args, **options):
                    self.write(**changes)
                    return send(*args, **options)
                with patch.object(self.ad, "send", side_effect=update) as attempted:
                    result = self.say()
                    self.assertEqual(attempted.call_count, 1)
                self.assertFalse(self.sink)
                self.assertEqual(result["status"], "fail")

    def test_waiting_after_publication(self):
        publish = mailbox.write
        def update(path, text):
            publish(path, text)
            self.write(state="waiting", changed=1000200)
        with patch.object(mailbox, "write", side_effect=update) as attempted:
            result = self.say()
            self.assertEqual(attempted.call_count, 1)
        self.assertFalse(self.sink or list(self.mail.glob("*.msg")))
        self.assertEqual(result["status"], "fail")
        self.assertNotIn("Stopped", result["say"])

    def test_naming_read_interrupted(self):
        for case in ("stable", "changed", "stop", "unreadable"):
            with self.subTest(case=case):
                self.write()
                self.sink.clear()
                load = mailbox.load
                reads = []

                def read(path):
                    if path.endswith(".json") and any(self.mail.glob("*.msg")):
                        reads.append(path)
                        if len(reads) == 1 or case == "unreadable":
                            return None
                        if case == "changed":
                            self.write(target="c"*32)
                    return load(path)

                row = self.ad.list()[0]
                def send():
                    self.ad.send(row, "work", require_ready=True,
                                 cancelled=lambda: case == "stop" and bool(reads))
                with patch.object(mailbox, "load", side_effect=read), patch.object(mailbox, "write", wraps=mailbox.write) as pub:
                    if case == "stable":
                        send()
                    else:
                        with self.assertRaises(ConnectError) as error:
                            send()
                        self.assertEqual(str(error.exception), mailbox.STOPPED if case == "stop" else omp.CHANGED)
                    pub.assert_called_once()
                self.assertEqual(len(reads), 1 if case == "stop" else 2)
                self.assertEqual(len(self.sink), int(case == "stable"))
                self.assertFalse(list(self.mail.glob("*.msg")))

    def test_stop_after_publication(self):
        def stopped():
            return any(self.mail.glob("*.msg"))
        with self.assertRaises(ConnectError) as result:
            self.ad.send(self.ad.list()[0], "work", cancelled=stopped, require_ready=True)
        self.assertEqual(str(result.exception), mailbox.STOPPED)
        self.assertFalse(self.sink or list(self.mail.glob("*.msg")))

    def test_new_waiting_chat(self):
        for path in self.mail.glob("*.json"):
            path.unlink()
        self.launch.side_effect = lambda argv, folder: self.write(id=argv[2], cwd=folder, state="waiting")
        result = self.say()
        self.launch.assert_called_once()
        self.assertFalse(self.sink)
        self.assertEqual(result["status"], "fail")

    def test_new_chat_named_before_receipt(self):
        for path in self.mail.glob("*.json"):
            path.unlink()
        self.launch.side_effect = lambda argv, folder: self.write(id=argv[2], cwd=folder, title="", state="idle")
        publish = mailbox.write
        def update(path, text):
            publish(path, text)
            msg = json.loads(text)
            self.write(id=msg["id"], cwd=str(self.home/"agents"), title=msg["title"], state="working")
        with patch.object(mailbox, "write", side_effect=update):
            self.assertEqual(self.say()["status"], "done")
        self.assertEqual(len(self.sink), 1)
        self.assertEqual(self.sink[0]["title"], "check the build")

    def test_stop_belongs_to_selected_turn(self):
        row = dict(self.ad.list()[0], _targeted_stop=True)
        self.write(changed=1000200)
        with self.assertRaises(ConnectError):
            self.ad.send(row, "stop")
        self.assertFalse(self.sink)

    def test_other_send_keeps_its_queue(self):
        self.write(state="waiting")
        self.ad.send(self.ad.list()[0], "next")
        self.assertEqual([m["text"] for m in self.sink], ["next"])
        self.assertNotIn("requireReady", self.sink[0])

    def test_newest_connected_session_is_the_default(self):
        self.write(id="01234567-1111-2222-3333-000000000000", pid=43, changed=1000800, title="Other", target="d"*32)
        self.assertEqual(self.say()["status"], "done")
        self.assertEqual([m["target"] for m in self.sink], ["d"*32])

    def test_changed_during_clarification(self):
        for changes in [dict(pid=42), dict(began=1000100), dict(target="c"*32), dict(state="waiting", changed=1000200)]:
            with self.subTest(changes=changes):
                self.write()
                self.write(id="01234567-1111-2222-3333-000000000000", pid=43, cwd=str(self.home / "Other"), target="d"*32)
                self.assertEqual(self.say("Ask the Login chat in OMP to check the build")["status"], "ask")
                (self.mail/f"{self.original['id']}.41.json").unlink()
                self.write(**changes)
                options = self.a._direct_choice[2]
                rank = next(i for i, r in enumerate(options, 1) if r["id"] == self.original["id"])
                self.assertEqual(self.say(str(rank))["status"], "fail")
                self.assertFalse(self.sink)
                for path in self.mail.glob("*.json"):
                    path.unlink()

    def test_watch_drops_closed_native_window_when_another_stays_open(self):
        import draw, page
        pushed = []
        class _Host:
            def screens(self): return [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1.0, main=True)]
            def push(self, **kw): pushed.append(kw)
            def shell(self, *a, **kw): pass
            def when_up(self, warm, over): pass
        d = draw.Draw(_Host())
        def fake_frame(hwnd):
            return (0, 0, 0, 0) if hwnd == 1001 else (100, 100, 500, 500)
        with patch.object(draw, "frame", side_effect=fake_frame):
            g1 = draw.Glue(1001, [(120, 120, 180, 180)])
            g2 = draw.Glue(2002, [(120, 120, 180, 180)])
            d.made = [
                dict(id="1", name="m1", k="ring", screen=0, batch=1, glue=g1, raw=None, dx=0, dy=0, show=True, parts=[], words="", under=False, bare=True),
                dict(id="2", name="m2", k="ring", screen=0, batch=2, glue=g2, raw=None, dx=0, dy=0, show=True, parts=[], words="", under=False, bare=True),
            ]
            ticks = [0]
            def fake_sleep(_):
                ticks[0] += 1
                if ticks[0] >= 2:
                    d.closed = True
            fake_u = type("U", (), {
                "IsWindow": staticmethod(lambda h: getattr(h, "value", h) == 2002),
                "IsWindowVisible": staticmethod(lambda h: getattr(h, "value", h) == 2002),
                "IsIconic": staticmethod(lambda h: False),
                "WindowFromPoint": staticmethod(lambda pt: 0),
                "GetAncestor": staticmethod(lambda h, f: getattr(h, "value", h)),
            })()
            with patch.object(page, "client", return_value=None), \
                 patch.object(draw, "u", fake_u), \
                 patch.object(draw.time, "sleep", side_effect=fake_sleep):
                d.watch()
        self.assertEqual([m["id"] for m in d.made], ["2"])
        self.assertTrue(any(p.get("op") == "gone" and p.get("ids") == ["1"] for p in pushed))


if __name__ == "__main__":
    unittest.main()
