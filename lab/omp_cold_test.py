"""Direct OMP routing over disposable history, process and bridge inventories."""
import json
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import agent_direct_test
import addressed
from agent_connect.adapters import omp
from agent_connect.core import strip_frame


class Cold(unittest.TestCase):
    def setUp(self):
        agent_direct_test.Direct.setUp(self)
        self.ad = self.apps["omp"] = omp.OmpAdapter()
        self.pids, self.held, self.starts = set(), [], []
        self.enterContext(patch.object(omp, "agent_dir", return_value=str(self.h.data)))
        self.enterContext(patch.object(omp, "program", return_value="fixture.exe"))
        self.enterContext(patch.object(omp.procs, "pids", return_value=self.pids))
        self.enterContext(patch.object(omp, "_alive", side_effect=lambda pid, _: pid in self.pids))
        self.lease_query = self.enterContext(patch.object(omp.subprocess, "run", side_effect=self.leases))
        self.enterContext(patch.object(self.ad, "_start", side_effect=self.start))
        self.enterContext(patch.object(omp.mailbox, "hand_over", side_effect=self.send))

    def leases(self, args, **kw):
        self.assertEqual(args[:5], ["fixture.exe", "session", "lease", "--json", "--"])
        held = [i for i in args[5:] if i in self.held]
        return SimpleNamespace(returncode=0, stdout=json.dumps(dict(held=held, unknown=[])))

    def history(self, title):
        key = str(uuid4())
        root = self.h.data / "sessions" / "demo"
        root.mkdir(parents=True, exist_ok=True)
        lines = [dict(type="session", id=key, cwd=str(root)), dict(type="title", title=title)]
        (root / f"{key}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines), encoding="utf-8")
        return key

    def card(self, key, folder):
        pid = 800 + len(self.pids)
        self.pids.add(pid)
        row = dict(id=key, v=1, pid=pid, began=1, cwd=str(folder), changed=int(time.time()*1000),
                   state="idle", checksReady=True, connection=self.ad.connection(), title="Project Blue", file="", target=uuid4().hex)
        root = self.h.data / "terppilot"
        root.mkdir(exist_ok=True)
        (root / f"{key}.{pid}.json").write_text(json.dumps(row), encoding="utf-8")

    def start(self, args, folder):
        self.starts.append(args[2])
        self.card(args[2], folder)

    def send(self, folder, name, msg, app, *, cancelled):
        self.assertFalse(cancelled())
        self.assertEqual(name, f"{msg['id']}.{msg['pid']}")
        self.sink.append((msg["id"], strip_frame(msg["text"])))

    def ask(self, raw="Hey OMP, check the build", progress=None):
        step = self.a.direct_request(raw)
        self.assertIsNotNone(step)
        return self.a.direct_run(step, cancelled=lambda: False, prepare=addressed.prepare, progress=progress)

    def blocked(self):
        out = self.ask()
        self.assertEqual((self.starts, self.sink), ([], []), out)
        self.assertIn(out["status"], ("fail", "ask"))

    def test_unrelated_process_is_not_a_session(self):
        self.pids.add(1)
        self.assertEqual(self.ask()["status"], "done")
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(self.sink, [(self.starts[0], "check the build")])

    def test_one_untitled_held(self):
        self.pids.add(1)
        self.held.append(self.history(""))
        self.blocked()

    def test_failed_lease_probe(self):
        self.pids.add(1)
        self.history("")
        self.lease_query.side_effect = OSError("fixture failed")
        self.blocked()

    def test_stop_during_lease_probe(self):
        self.pids.add(1)
        self.history("")
        def stop(*args, **kw):
            self.a.off.set()
            return self.leases(*args, **kw)
        self.lease_query.side_effect = stop
        self.assertEqual(self.ask()["status"], "stopped")
        self.assertEqual((self.starts, self.sink), ([], []))

    def test_two_untitled_held(self):
        self.pids.update([1, 2])
        self.held.extend([self.history(""), self.history("")])
        self.blocked()

    def test_titled_held(self):
        self.pids.add(1)
        self.held.append(self.history("Inbox"))
        self.blocked()

    def test_two_titled_held(self):
        self.pids.update([1, 2])
        self.held.extend([self.history("Inbox"), self.history("Work")])
        self.blocked()

    def test_no_running_session(self):
        self.history("Yesterday")
        self.assertEqual(self.ask()["status"], "done")
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(self.sink, [(self.starts[0], "check the build")])

    def test_explicit_new(self):
        self.pids.add(1)
        self.held.append(self.history(""))
        self.assertEqual(self.ask("Start a new OMP chat to check the build")["status"], "done")
        self.assertEqual(len(self.starts), 1)
        self.assertEqual(self.sink, [(self.starts[0], "check the build")])

    def test_stale_closed_lease(self):
        self.pids.add(1)
        row = self.history("Resumed")
        self.ad.ensure_outbound(lambda: False)
        self.assertEqual(self.ad.list()[0]["status"], "closed")
        self.held.append(row)
        self.blocked()

    def test_mixed_advertised_and_unseen(self):
        self.ad.ensure_outbound(lambda: False)
        self.card(str(uuid4()), self.h.data)
        self.pids.add(2)
        self.held.append(self.history(""))
        self.blocked()

    def test_advertised(self):
        self.ad.ensure_outbound(lambda: False)
        key = str(uuid4())
        self.card(key, self.h.data)
        self.pids.add(2)  # E.g. a process belonging to a separate profile.
        self.history("")
        out = self.ask()
        self.assertEqual(self.sink, [(key, "check the build")], out)
        self.assertFalse(self.starts)

    def receipt_status(self, *, fresh=False, flush=False):
        from pathlib import Path
        from unittest.mock import Mock
        import agents
        import native

        self.ad.ensure_outbound(lambda: False)
        if not fresh:
            self.card(str(uuid4()), self.h.data)
        now = 0
        clock = Mock(wraps=time)
        clock.time.side_effect = lambda: now
        def advance(delay):
            nonlocal now
            now += delay
        clock.sleep.side_effect = advance
        self.enterContext(patch.object(agents, "time", clock))
        self.enterContext(patch.object(self.a, "seen", agents.Agents.seen.__get__(self.a)))
        self.enterContext(patch.object(native, "locked", return_value=False))
        self.h.addons = {"agents": self.a}
        session = SimpleNamespace(address_sent=None, hears_now=lambda:(False,0), host=self.h, push=self.h.push, from_phone=lambda: False,
                                  terppilot=SimpleNamespace(halted=False, guest=False))
        def accept(folder, name, msg, app, *, cancelled):
            self.send(folder, name, msg, app, cancelled=cancelled)
            path = Path(folder) / (name + ".json")
            card = json.loads(path.read_text("utf-8"))
            card["state"] = "working"
            card["title"] = msg["title"] or card["title"]
            path.write_text(json.dumps(card), encoding="utf-8")
            self.path = self.h.data / "sessions" / "demo" / (msg["id"] + ".jsonl")
            self.path.parent.mkdir(parents=True)
            lines = [dict(type="session", id=msg["id"], cwd=card["cwd"]),
                     dict(type="message", id="u", message=dict(role="user", content=msg["text"]))]
            self.history_text = "".join(json.dumps(r) + "\n" for r in lines)
            if flush:
                self.path.write_text(self.history_text, encoding="utf-8")
            return {"ok": True}
        goal = "Start a new OMP chat to copy the sample" if fresh else "Hey OMP, copy the sample"
        with patch.object(omp.mailbox, "hand_over", side_effect=accept):
            result = addressed.run(session, goal, lambda: False)
        self.assertEqual(result["status"], "done", result)
        self.assertEqual(len(self.sink), 1)
        self.follow.assert_called_once()
        conv, receipt = self.follow.call_args.args[:2]
        self.assertEqual(self.ad.answer(conv, receipt)["seen"], flush)
        if not flush:
            self.path.write_text(self.history_text, encoding="utf-8")
        self.assertEqual(self.ad.landed(conv, receipt), "landed")
        self.assertFalse(self.ad.answer(conv, receipt)["done"])
        return self.h.pushed[-1]["step"], result["say"]

    def test_admitted_before_history(self):
        self.assertEqual(self.receipt_status(), ("Accepted", "OMP accepted the request."))

    def test_fresh_admitted_before_history(self):
        self.assertEqual(self.receipt_status(fresh=True), ("Accepted", "OMP accepted the request."))

    def test_flushed_working(self):
        self.assertEqual(self.receipt_status(flush=True), ("Sent", "OMP has it."))

    def prompt_chat(self, seen="landed"):
        import native
        self.enterContext(patch.object(native, "locked", return_value=False))
        self.enterContext(patch.object(self.ad, "connection", return_value="fixture"))
        self.enterContext(patch.object(self.ad, "ensure_outbound", return_value=None))
        self.enterContext(patch.object(self.a, "seen", return_value=seen))
        def accept(folder, name, msg, app, *, cancelled):
            from pathlib import Path
            self.send(folder, name, msg, app, cancelled=cancelled)
            self.card_path = Path(folder) / (name + ".json")
            card = json.loads(self.card_path.read_text("utf-8"))
            card["title"] = msg["title"]
            self.card_path.write_text(json.dumps(card), encoding="utf-8")
        with patch.object(omp.mailbox, "hand_over", side_effect=accept):
            out = self.ask("Hey OMP, copy the sample.")
        self.assertEqual(out["status"], "done", out)
        self.assertEqual(self.sink, [(self.starts[0], "copy the sample.")])
        self.follow.assert_called_once()
        self.conv = self.follow.call_args.args[0]
        self.assertEqual(self.conv["title"], "copy the sample.")
        self.assertFalse(self.h.asked)
        return out["say"]

    def test_prompt_speech(self):
        self.assertEqual(self.prompt_chat(), "OMP has it.")

    def test_prompt_not_seen(self):
        self.assertEqual(self.prompt_chat(""), "I opened OMP. I'm checking delivery.")

    def test_prompt_replay(self):
        from unittest.mock import Mock
        self.prompt_chat()
        self.a.answered(dict(conv=self.conv, turn=Mock(), team=None, since=0), "Copied.")
        self.assertEqual(self.h.spoken[-1], "OMP says: Copied.")
        self.assertEqual(self.a.more(dict(again=True)), self.h.spoken[-1])

    def test_prompt_status(self):
        self.prompt_chat()
        with patch.object(self.ad, "read", return_value=[dict(role="agent", text="Copied.")]):
            out = self.ask("What's going on in OMP?")
        self.assertEqual(out["say"], "OMP is idle. Last reply: Copied.")
        self.assertEqual(out["activity"], "Idle")
        self.assertEqual(len(self.sink), 1)

    def test_prompt_multiple(self):
        self.prompt_chat()
        self.card(str(uuid4()), self.h.data)
        card = json.loads(self.card_path.read_text("utf-8"))
        card["state"] = "working"
        self.card_path.write_text(json.dumps(card), encoding="utf-8")
        self.assertEqual(self.ask("OMP status")["say"], "OMP: copy the sample is working.")

    def test_prompt_rename(self):
        self.prompt_chat()
        card = json.loads(self.card_path.read_text("utf-8"))
        card["title"] = "Project Blue"
        self.card_path.write_text(json.dumps(card), encoding="utf-8")
        self.assertEqual(self.ask("OMP status")["say"], "OMP: Project Blue is idle.")

    def test_prompt_selected_again(self):
        from unittest.mock import Mock
        self.prompt_chat()
        out = self.ask("Ask the copy the sample chat in OMP to review the changes")
        self.assertEqual(out["status"], "done", out)
        self.assertEqual(self.sink[-1], (self.starts[0], "review the changes"))
        self.a.answered(dict(conv=self.follow.call_args.args[0], turn=Mock(), team=None, since=0), "Checked.")
        self.assertEqual(self.h.spoken[-1], "OMP in copy sample says: Checked.")

    def test_prompt_default_folder(self):
        self.prompt_chat()
        card = json.loads(self.card_path.read_text("utf-8"))
        card["title"] = ""
        self.card_path.write_text(json.dumps(card), encoding="utf-8")
        self.assertEqual(self.ask("OMP status")["say"], "OMP is idle.")

    def test_prompt_new_binding(self):
        self.prompt_chat()
        card = json.loads(self.card_path.read_text("utf-8"))
        card["target"] = uuid4().hex
        self.card_path.write_text(json.dumps(card), encoding="utf-8")
        self.assertEqual(self.ask("OMP status")["say"], "OMP: copy the sample is idle.")

    def test_prompt_named(self):
        from unittest.mock import Mock
        import native
        self.enterContext(patch.object(native, "locked", return_value=False))
        self.enterContext(patch.object(self.ad, "connection", return_value="fixture"))
        self.enterContext(patch.object(self.ad, "ensure_outbound", return_value=None))
        key = str(uuid4())
        self.card(key, self.h.data)
        out = self.ask("Ask the Project Blue chat in OMP to check the build")
        self.assertEqual(out["status"], "done")
        self.assertEqual(self.sink, [(key, "check the build")])
        self.a.answered(dict(conv=self.follow.call_args.args[0], turn=Mock(), team=None, since=0), "Checked.")
        self.assertEqual(self.h.spoken[-1], "OMP in Project Blue says: Checked.")

    def test_explicit_name_despite_unlisted_process(self):
        self.ad.ensure_outbound(lambda: False)
        key = str(uuid4())
        self.card(key, self.h.data)
        self.pids.add(2)
        self.held.append(self.history(""))
        out = self.ask("Ask the Project Blue chat in OMP to check the build")
        self.assertEqual(self.sink, [(key, "check the build")], out)
        self.assertFalse(self.starts)

    def test_process_appears_before_new(self):
        out = self.ask(progress=lambda _: self.card(str(uuid4()), self.h.data))
        self.assertEqual((self.starts, self.sink), ([], []), out)

    def test_process_appears_before_send(self):
        self.ad.ensure_outbound(lambda: False)
        self.card(str(uuid4()), self.h.data)
        out = self.ask(progress=lambda _: self.card(str(uuid4()), self.h.data))
        self.assertEqual((self.starts, self.sink), ([], []), out)


class EditorFoldAllCursorGuard(unittest.TestCase):
    def test_fold_all_and_unfold_all_require_code_cursor(self):
        import sys
        from pathlib import Path
        kit_dir = str(Path(__file__).resolve().parents[1] / "kit")
        if kit_dir not in sys.path:
            sys.path.insert(0, kit_dir)
        from practice import load

        a, host = load(Path(__file__).resolve().parents[1] / "addons" / "editor" / "addon.py")
        try:
            def make_win(focus="terminal", extra=""):
                rows = {
                    1: dict(role="Edit", label="main.py, Editor Group 1", value="", enabled=True, focused=focus == "code"),
                    2: dict(role="Edit", label="Terminal 1, pwsh", value="", enabled=True, focused=focus == "terminal"),
                    3: dict(role="Edit", label="Search: Type Search Term", value="", enabled=True, focused=focus == "box"),
                }
                w = SimpleNamespace(app="Code.exe", title="main.py - shop - Visual Studio Code", at=dict(pid=7, window_id=70),
                                    term=None, rows=rows, text="main.py" + extra)
                w.read = lambda: w
                return w

            host.terppilot.act = lambda step, window: host.steps.append(step)
            for focus, extra, want in (("terminal", "", "in the terminal"), ("box", "", "not in your code"), ("code", "\n-- NORMAL --", "Vim")):
                for act in ("fold_all", "unfold_all"):
                    host.steps.clear()
                    with self.assertRaises(RuntimeError) as ctx:
                        a.serve(dict(do="editor", act=act), make_win(focus, extra))
                    self.assertIn(want, str(ctx.exception))
                    self.assertEqual(host.steps, [])

            for act, expected in (("fold_all", ["ctrl+k", "ctrl+0"]), ("unfold_all", ["ctrl+k", "ctrl+j"])):
                host.steps.clear()
                said = a.serve(dict(do="editor", act=act), make_win("code"))
                self.assertTrue(said.startswith("Pressed "), said)
                self.assertEqual([s["keys"] for s in host.steps], expected)
        finally:
            a.close()


if __name__ == "__main__":
    unittest.main()
