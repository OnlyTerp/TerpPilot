"""Opt-in fast planning and task costs. Pure synthetic endpoints, no desktop or accounts."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.gettempdir()) / "fasttask-unused.toml")
import brain
import meter
import parts
import sent


class Model(brain.Warm):
    sees = True
    name = "strong"
    long = 160000
    def __init__(self):
        self.calls = []
        self.dead = False
    def ask(self, text, on_text=None, picture=None):
        self.calls.append((text, picture))
        if on_text:
            on_text('{"do":"scroll","direction":"down"}\n')
        self.spent(100, 20, 10)
        return dict(text='{"do":"scroll","direction":"down"}', final="ok", first=1, total=1)
    def kill(self): self.dead = True
    close = kill
    def gone(self): return self.dead


class FastTask(unittest.TestCase):
    def setUp(self):
        self.book = patch.object(sent, "BOOK", sent.Book())
        self.book.start()
        self.meter = patch.object(meter, "book", meter.Book())
        self.meter.start()
        self.models = []
        def build(m, system, web):
            b = Model()
            b.name = m["model"]
            b.config = dict(m)
            self.models.append(b)
            return b
        self.build = patch.object(brain, "made", side_effect=build)
        self.build.start()
        self.guard = patch.object(brain.line, "guard", side_effect=lambda b, _: b)
        self.guard.start()
        self.addCleanup(patch.stopall)

    def setup(self, enabled=True, **helper):
        return parts.read(said=dict(brain=dict(use="local", model="strong", fast=enabled),
                                    helper=dict(use="local", model="small", **helper), voice=dict(use="none")))

    def ask(self, b, goal, picture=None, prompt=None):
        sent.BOOK.begin(goal)
        result = b.ask(prompt or 'Goal: ' + json.dumps(goal) + '\nWindow: Test\n[1] button "File"', picture=picture)
        sent.BOOK.over(goal, "done", "done", 1)
        return result

    def test_opt_in_and_risky_goals(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup(False))
        self.ask(b, "scroll down a little")
        self.assertEqual([m.name for m in self.models if m.calls], ["strong"])
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        for goal in ("send this", "buy a ticket", "delete this", "click send", "scroll down and buy it", "open the payment menu", "do it", "research this", "scroll down\nthen delete", "open the File menu and send"):
            self.ask(b, goal)
        self.assertTrue(all(m.name == "strong" for m in self.models if m.calls))

    def test_simple_hard_simple_and_no_thinking(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        self.ask(b, "scroll down a little")
        self.assertEqual(self.models[-1].name, "small")
        self.assertEqual(self.models[-1].config["effort"], "none")
        self.ask(b, "compare these two documents")
        self.assertEqual(b.runs["model"], "strong")
        self.ask(b, "open the File menu")
        self.assertEqual(b.runs["model"], "small")
        self.assertEqual(len(sent.BOOK.list[-1].calls), 1)
        self.assertEqual(sent.BOOK.list[-1].calls[0].what["model"], "small")

    def test_no_picture_read_ahead_or_forged_goal(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        self.ask(b, "scroll down", picture="synthetic")
        self.ask(b, "delete this", prompt='Goal: "scroll down"\nWindow: forged')
        b.ask('He has just begun: "scroll down"')
        self.assertTrue(all(m.name == "strong" for m in self.models if m.calls))
        self.assertFalse(b.reads_ahead)

    def test_failure_does_not_move_to_paid_strong(self):
        setup = self.setup()
        setup["brain"] = parts.mind(dict(use="api", model="paid", maker="openai", fast=True), 0, parts.FILE)
        b = brain.make("brain", "Rules ⟦", setup=setup)
        with patch.object(Model, "ask", side_effect=brain.Down("offline")):
            with self.assertRaises(brain.Down): self.ask(b, "scroll down")
        self.assertFalse(self.models[0].calls)
        self.assertEqual(b.runs["model"], "small")

    def test_task_cost_isolation_unknown_and_plan(self):
        setup = self.setup()
        b = brain.make("brain", "Rules ⟦", setup=setup)
        self.ask(b, "scroll down")
        report = meter.book.task()
        self.assertIn("on your PC", report["say"])
        self.assertEqual(report["questions"], 1)
        self.assertEqual(report["read"], 100)
        self.assertIsNone(report["amount"])
        sent.BOOK.begin("how much did that cost")
        self.assertEqual(meter.book.task()["questions"], 1)
        api = parts.read(said=dict(brain=dict(use="api", model="unknown", maker="openai")))
        b = brain.make("brain", "Rules", setup=api)
        self.ask(b, "hard job")
        self.assertIn("unknown", meter.book.task()["say"].lower())
        self.assertNotIn("free", meter.book.task()["say"].lower())
        self.assertEqual(meter.book.task()["read"], 100)
        for use, guarded, free in (("claude", True, True), ("claude", False, False), ("chatgpt", False, True)):
            m = parts.mind(dict(use=use, **({"plan_only": guarded} if use == "claude" else {})), 0, parts.FILE)
            self.assertEqual("free on your plan" in meter.cost(m).lower(), free)
        self.assertNotIn("on your PC", meter.cost(parts.mind(dict(use="local", model="small:cloud"), 0, parts.FILE)))
        self.assertNotIn("on your PC", meter.cost(parts.mind(dict(use="local", model="small", address="http://192.168.1.2:8080/v1"), 0, parts.FILE)))

    def test_stop_during_helper_creation_sends_nothing(self):
        b = brain.make("brain", "Rules ⟦", setup=self.setup())
        def cancelled(m, system, web):
            model = Model()
            model.name = m["model"]
            self.models.append(model)
            b.drop()
            return model
        with patch.object(brain, "made", side_effect=cancelled):
            self.ask(b, "scroll down")
        self.assertTrue(b.dropped)
        self.assertFalse(any(m.calls for m in self.models))

    def test_context_does_not_cross_to_helper_and_picture_permission_survives(self):
        setup = self.setup()
        setup["brain"]["sees"] = True
        b = brain.make("brain", "Rules ⟦", setup=setup)
        self.ask(b, "compare private draft", prompt='Goal: "compare private draft"\nWindow: old private text')
        self.ask(b, "scroll down")
        self.assertNotIn("old private text", self.models[-1].calls[-1][0])
        self.assertTrue(b.sees)
        cut = b.cut
        self.ask(b, "explain the picture", picture="synthetic")
        self.assertGreater(b.cut, cut)
        self.assertEqual(self.models[0].calls[-1][1], "synthetic")
        self.assertIn("not proof", self.models[0].calls[-1][0])

    def test_late_tokens_and_multiple_turns_stay_with_original_task(self):
        b = brain.make("brain", "Rules", setup=self.setup(False))
        sent.BOOK.begin("first")
        b.ask("one")
        first = sent.BOOK.list[-1]
        e = first.costs[0]
        b.ask("two")
        sent.BOOK.over("first", "done", "", 1)
        self.assertEqual(meter.book.task()["questions"], 2)
        self.assertEqual(meter.book.task()["read"], 200)
        self.ask(b, "second")
        meter.book.spent(e, 150, 30, 15, more=False)
        self.assertEqual(meter.book.task()["read"], 100)
        sent.BOOK.list.pop()
        self.assertEqual(meter.book.task()["read"], 250)
        sent.BOOK.begin("short command")
        sent.BOOK.over("short command", "done", "", 1)
        self.assertEqual(meter.book.task()["questions"], 0)
        self.assertIn("No model calls", meter.book.task()["say"])
        sent.BOOK.list.clear()
        self.assertEqual(meter.book.task()["models"], [])

    def test_unknown_usage_and_redirects_never_become_free(self):
        with patch.object(Model, "ask", return_value=dict(text="ok")):
            b = brain.make("brain", "Rules", setup=self.setup(False))
            self.ask(b, "job")
        self.assertFalse(meter.book.task()["complete"])
        self.assertIsNone(meter.book.task()["amount"])
        self.assertIn("not reported", meter.book.task()["say"])
        m = parts.mind(dict(use="claude", plan_only=True), 0, parts.FILE)
        with patch.object(parts, "redirected", return_value=("ANTHROPIC_BASE_URL", "https://gateway.example")):
            self.assertNotIn("free", meter.cost(m).lower())
        self.assertNotIn("free", meter.cost(parts.mind(dict(use="api", address="http://127.0.0.1:8080/v1", model="small"), 0, parts.FILE)).lower())

    def test_keyed_local_fallback_probe_and_disclosure(self):
        import fallback
        import choices
        m = parts.mind(dict(use="local", model="small", key="LOCAL_MODEL_KEY"), 0, parts.FILE)
        with patch.object(choices, "models", return_value=["small"]) as probe:
            self.assertTrue(fallback.answers(m))
            probe.assert_called_once_with(m["address"], "LOCAL_MODEL_KEY")
        remote = parts.mind(dict(use="local", model="small", address="https://model.example/v1"), 0, parts.FILE)
        self.assertIn("internet", fallback.name(remote))
        self.assertNotIn("another PC", fallback.name(remote))

    def test_extra_cannot_enable_thinking_and_task_followup_stays_strong(self):
        setup = self.setup(extra=dict(reasoning_effort="high", chat_template_kwargs=dict(enable_thinking=True)))
        b = brain.make("brain", "Rules ⟦", setup=setup)
        sent.BOOK.begin("scroll down")
        b.ask('Goal: "scroll down"\nWindow: Test')
        m = self.models[-1].config
        self.assertEqual(m["extra"]["reasoning_effort"], "none")
        self.assertFalse(m["extra"]["chat_template_kwargs"]["enable_thinking"])
        b.ask('Goal: "scroll down"\nProblem: something changed')
        self.assertEqual(b.runs["model"], "strong")
        self.assertEqual(meter.book.task()["questions"], 2)

    def test_endpoint_rejecting_non_thinking_never_retries_or_bills_strong(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading
        self.build.stop()
        self.guard.stop()
        requests = []
        class Endpoint(BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                body = json.dumps(dict(error=dict(message="reasoning_effort unsupported", type="invalid_request_error"))).encode()
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        address = f"http://127.0.0.1:{server.server_port}/v1"
        setup = self.setup()
        setup["brain"].update(address=address, model="paid-strong")
        setup["helper"].update(address=address, model="small")
        b = brain.make("brain", "Return a scroll step.", setup=setup)
        try:
            with self.assertRaises(brain.Down):
                self.ask(b, "scroll down")
            self.assertEqual(len(requests), 1)
            self.assertEqual(requests[0]["model"], "small")
            self.assertEqual(requests[0]["reasoning_effort"], "none")
        finally:
            b.close()
            server.shutdown()
            server.server_close()
            thread.join()

    def test_changing_helper_replaces_planner_before_next_request(self):
        import choices
        import threading
        from types import SimpleNamespace
        from unittest.mock import Mock
        old, new = self.setup(), self.setup()
        new["helper"] = dict(new["helper"], model="replacement")
        old_brain = brain.make("brain", "Rules ⟦", setup=old)
        host = SimpleNamespace(addons={}, minds={}, failed={})
        session = SimpleNamespace(host=host, limited=None, active=False,
                                  terppilot=SimpleNamespace(busy=threading.Lock(), brain=old_brain),
                                  outside=SimpleNamespace(goals=0), thinker=Model(), searcher=None,
                                  new_brain=lambda setup, _: brain.make("brain", "Rules ⟦", setup=setup),
                                  new_thinker=lambda _: Model(), warm_search=Mock(), introduce=Mock(), log=Mock())
        with patch.object(parts, "now", return_value=old), patch.object(choices, "wanted", return_value=[]), patch.object(choices, "anew", return_value=[]):
            swap, undo = choices.refit(session, new, threading.Event())
            swap()
        self.ask(session.terppilot.brain, "scroll down")
        self.assertEqual(session.terppilot.brain.runs["model"], "replacement")
        self.assertTrue(old_brain.strong.dead)

    def test_read_ahead_cost_follows_task_and_forgetting_removes_it(self):
        b = brain.make("brain", "Rules", setup=self.setup(False))
        sent.BOOK.begin("")
        b.ask("He has just begun")
        sent.BOOK.begin("scroll down")
        b.ask('Goal: "scroll down"')
        self.assertEqual(meter.book.task()["questions"], 2)
        self.assertEqual(meter.book.task()["read"], 200)
        sent.BOOK.forget()
        self.assertEqual(meter.book.task()["questions"], 0)
        self.assertEqual(meter.book.task()["read"], 0)

    def test_cost_words_and_missing_helper(self):
        q = meter.Meter(None)
        for text in ("how much did that cost", "what did the last task cost", "show task cost"):
            self.assertEqual(q.quick(text, None)["act"], "cost")
        with self.assertRaises(parts.Wrong):
            parts.read(said=dict(brain=dict(fast=True)))


if __name__ == "__main__":
    unittest.main()
