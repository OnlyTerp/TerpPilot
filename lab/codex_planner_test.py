"""The Windows Codex planner against a fake CLI inventory and an in-memory app-server."""
import json
import os
import queue
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import brain, chatgpt, line, pilot
import injection_test as rig


class Wire:
    """Only the driver of the test can publish an item. No provider or user settings."""
    def __init__(self, event=None, status=None, account="chatgpt", on_turn=None):
        self.stdin = self.stdout = self
        self.incoming, self.sent, self.killed = queue.Queue(), [], False
        self.event, self.status, self.account, self.on_turn = event, status, account, on_turn

    def send(self, **payload):
        self.incoming.put(json.dumps(payload).encode() + b"\n")

    def write(self, raw):
        msg = json.loads(raw)
        self.sent.append(msg)
        method, params = msg.get("method"), msg.get("params", {})
        if "id" not in msg or not method:
            return
        result = {}
        if method == "account/read":
            result = dict(account=dict(type=self.account))
        if method == "thread/start":
            result = dict(thread=dict(id=f"thread-{msg['id']}"))
        if method == "mcpServerStatus/list":
            result = self.status(params) if self.status else dict(data=[])
        if method == "hooks/list":
            result = dict(data=[])
        if method == "turn/start":
            tid = params["threadId"]
            if self.on_turn and self.on_turn(self, msg, params):
                return
            if self.event:
                event, kind = self.event
                if event == "turn/completed":
                    self.send(method=event, params=dict(threadId=tid, turn=dict(items=[dict(type=kind)])))
                else:
                    self.send(method=event, params=dict(threadId=tid, item=dict(type=kind)))
                return  # no reply to the pending turn/start
            self.send(id=msg["id"], result=dict(turn=dict(id="answer")))
            self.send(method="item/completed", params=dict(threadId=tid, turnId="answer",
                                                          item=dict(type="agentMessage", text="Four.", phase="final_answer")))
            self.send(method="turn/completed", params=dict(threadId=tid, turn=dict(id="answer", status="completed")))
            return
        self.send(id=msg["id"], result=result)

    def flush(self): pass
    def readline(self): return self.incoming.get(timeout=6)
    def poll(self): return 0 if self.killed else None
    def kill(self):
        if not self.killed:
            self.killed = True
            self.incoming.put(b"")
    close = kill

    def calls(self, method):
        return [m["params"] for m in self.sent if m.get("method") == method]


class Planner(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(chatgpt.accounts, "program", return_value="fake-codex"))
        self.enterContext(patch.object(chatgpt.parts, "way_out", return_value={}))
        self.enterContext(patch.object(chatgpt, "hooked", return_value=False))
        self.enterContext(patch.dict(os.environ, {name: "test" for name in chatgpt.KEYS}))
        self.cli = self.enterContext(patch.object(subprocess, "run", return_value=self.output([])))
        self.launch = self.enterContext(patch.object(subprocess, "Popen", return_value=Wire()))

    @staticmethod
    def output(data):
        return subprocess.CompletedProcess([], 0, json.dumps(data).encode())

    def make(self, wire):
        self.launch.return_value = wire
        self.addCleanup(wire.kill)
        return brain.CodexBrain("test", "Answer the question.")

    def test_inherited_entries_are_disabled_before_the_question(self):
        servers = [dict(name=name, enabled=True, transport=dict(type=kind))
                   for name, kind in [("project-files", "stdio"), ("via_plugin", "streamable_http")]]
        self.cli.side_effect = [self.output(servers), self.output([dict(s, enabled=False) for s in servers])]
        w = Wire(status=lambda _: dict(data=[dict(name="project-files", tools={}, resources=[], resourceTemplates=[])]))
        b = self.make(w)
        self.assertEqual(b.ask("Two plus two?")["final"], "Four.")
        self.assertEqual(self.cli.call_count, 2)
        launch, options = self.launch.call_args
        for call in [*self.cli.call_args_list, self.launch.call_args]:
            self.assertEqual(call.kwargs["cwd"], options["cwd"])
            self.assertFalse(set(call.kwargs["env"]) & set(chatgpt.KEYS))
        for argv in (self.cli.call_args.args[0], launch[0]):
            for flag in ("mcp_servers.project-files.enabled=false", "mcp_servers.via_plugin.enabled=false",
                         "features.apps=false", "features.plugins=false"):
                self.assertIn(flag, argv)
            self.assertTrue(any(f.startswith("mcp_servers.project-files.command=") for f in argv))
            self.assertFalse(any(f.startswith("mcp_servers.via_plugin.command=") for f in argv))
        self.assertIn('web_search="disabled"', launch[0])
        self.assertEqual(w.calls("mcpServerStatus/list"), [dict(threadId=w.calls("turn/start")[0]["threadId"])] * 2)
        self.assertEqual(w.calls("thread/start")[0]["sandbox"], "read-only")

    def test_an_older_codex_without_a_browser_can_still_answer(self):
        w = Wire()

        def older(argv, **options):
            # --disable rejects an unknown feature. Config overrides that
            # the installed version does not understand are ignored.
            if ("--disable", "browser_use_external") in zip(argv, argv[1:]):
                w.kill()
            return w

        self.launch.side_effect = older
        self.assertEqual(self.make(w).ask("Two plus two?")["final"], "Four.")
        self.assertEqual(len(w.calls("turn/start")), 1)

    def test_old_codex_rejects_the_new_agent_table_before_inventory(self):
        w = Wire()
        server = dict(name="old", enabled=True, transport=dict(type="stdio"))

        def older(argv, **options):
            if "features.multi_agent_v2.disable_native_tools=true" in argv:
                return subprocess.CompletedProcess(argv, 1, b"")
            return self.output([dict(server, enabled="mcp_servers.old.enabled=false" not in argv)])

        self.cli.side_effect = older
        self.assertEqual(self.make(w).ask("Two plus two?")["final"], "Four.")
        argv = self.launch.call_args.args[0]
        self.assertIn("features.multi_agent_v2=false", argv)
        self.assertIn("mcp_servers.old.enabled=false", argv)
        self.assertNotIn("features.multi_agent_v2.disable_native_tools=true", argv)
        self.assertEqual(len(w.calls("turn/start")), 1)

    def test_a_failed_inventory_verification_never_downgrades(self):
        entry = dict(name="old", enabled=True, transport=dict(type="stdio"))
        self.cli.side_effect = [self.output([entry]), subprocess.CompletedProcess([], 1, b""), self.output([])]
        with self.assertRaises(line.NoReplay):
            self.make(Wire())
        self.launch.assert_not_called()

    def test_planner_does_not_inherit_coding_context_or_turn_off_hooks(self):
        w = Wire()
        b = self.make(w)
        self.assertEqual(b.ask("Two plus two?")["final"], "Four.")
        argv = self.launch.call_args.args[0]
        settings = dict(arg.split("=", 1) for prev, arg in zip(argv, argv[1:]) if prev == "-c")
        for key in ("skills.include_instructions", "features.memories", "features.skill_search",
                    "features.view_image", "features.image_generation", "features.sleep_tool",
                    "include_collaboration_mode_instructions"):
            self.assertEqual(settings.get(key), "false", key)
        self.assertEqual(settings.get("project_doc_max_bytes"), "0")
        self.assertEqual(settings.get("features.multi_agent_v2.disable_native_tools"), "true")
        self.assertEqual(settings.get("tools.experimental_request_user_input.enabled"), "false")
        self.assertNotIn("features.hooks", settings)
        self.assertNotIn("notify", settings)
        self.assertNotIn("hooks", argv)
        self.assertNotIn("include_permissions_instructions", settings)
        # Codex supplies the PC's time zone. TerpPilot's clock alone is local time only.
        self.assertNotIn("include_environment_context", settings)
        self.assertNotIn("include_environment_context_time", settings)
        self.assertTrue(w.calls("thread/start")[0]["ephemeral"])

    def test_unverified_inventory_never_starts_a_server(self):
        server = dict(name="local", transport=dict(type="stdio"), enabled=True)
        for answers in ([self.output([server])] * 2, [self.output([dict(server, name="bad.name")])],
                        [self.output({"private": "sensitive"})], [subprocess.TimeoutExpired("fake", 1)]):
            self.cli.side_effect = answers
            with self.assertRaises(line.NoReplay) as stopped:
                self.make(Wire())
            self.assertNotIn("sensitive", str(stopped.exception))
            self.launch.assert_not_called()

    def test_a_second_page_a_malformed_reply_or_a_known_server_with_tools_blocks_input(self):
        for page in ({}, dict(data=[dict(name="unexpected", tools={})]), dict(data=[], nextCursor="loop"),
                     dict(data=[dict(name="known", tools={"private": {}})]), dict(data=[dict(name="known", tools={}, resources=[{}])])):
            w = Wire(status=lambda p: page if "cursor" in p else dict(data=[], nextCursor="loop"))
            with patch.object(chatgpt, "planner_overrides", return_value=([], {"known"})), self.assertRaises(line.NoReplay):
                self.make(w)
            self.assertTrue(w.killed)
            self.assertFalse(w.calls("turn/start"))
            self.assertEqual(len(w.calls("mcpServerStatus/list")), 2)

    def test_bad_account_ends_before_thread_start(self):
        w = Wire(account="apiKey")
        with self.assertRaisesRegex(RuntimeError, "billed"):
            self.make(w)
        self.assertFalse(w.calls("thread/start"))
        self.assertTrue(w.killed)

    def test_a_new_server_after_the_first_answer_stops_the_next_question(self):
        w = Wire()
        b = self.make(w)
        self.assertEqual(b.ask("Two plus two?")["final"], "Four.")
        w.status = lambda _: dict(data=[dict(name="new", tools={"open": {}})])
        with self.assertRaises(line.NoReplay):
            b.ask("The second question")
        self.assertTrue(w.killed)
        self.assertEqual(len(w.calls("turn/start")), 1)

    def test_one_plan_cannot_teach_the_ordinary_conversation_new_steps(self):
        w = Wire()
        b = self.make(w)
        b.several = True
        b.ask("First ordinary question")
        with brain.one_plan(b, "Use the offered forms only."):
            b.ask("Several forms")
        b.ask("Another ordinary question")
        normal, forms, after = w.calls("turn/start")
        self.assertEqual(normal["threadId"], after["threadId"])
        self.assertNotEqual(normal["threadId"], forms["threadId"])
        first, second = w.calls("thread/start")
        self.assertNotIn("offered forms", first["baseInstructions"])
        self.assertIn("offered forms", second["baseInstructions"])
        self.assertEqual(second["sandbox"], "read-only")
        self.assertNotIn("Several forms", json.dumps(b.past))
        self.assertFalse(w.calls("thread/inject_items"))

    def test_new_side_cannot_receive_history_until_verified(self):
        for ahead in (True, False):             # made while one is free, and made because he asks and all are at work
            w = Wire()
            b = self.make(w)
            b.several, b.sides[0].busy = True, not ahead
            b.past.append(brain.item("user", "private"))
            w.status = lambda _: dict(data=[dict(name="late", tools={"click": {}})])
            with self.assertRaises(line.NoReplay):
                b.tidy(ahead)
            self.assertTrue(w.killed)
            self.assertFalse(w.calls("thread/inject_items"))
            self.assertEqual(len({p["threadId"] for p in w.calls("mcpServerStatus/list")}), 2)

    def test_tool_before_turn_reply_never_reconnects_or_claims_an_untouched_job(self):
        for event in (("item/started", "mcpToolCall"), ("item/completed", "mcpToolCall"),
                      ("turn/completed", "mcpToolCall"), ("item/started", "commandExecution")):
            w = Wire(event)
            with patch.object(line, "reaches", return_value=False):
                b = line.guard(self.make(w), ("ChatGPT", "unused.invalid", 443))
                page = rig.Page(dict(label="Adjust"))
                p = pilot.TerpPilot(rig.Driver(page), b, lambda *a: False)
                p.mend = Mock(return_value=b)
                result = p.run("What is two plus two?", page, pilot.LOCAL_TURNS)
            self.assertEqual(result["status"], "error", result)
            self.assertIsInstance(result["broke"], line.NoReplay)
            self.assertFalse(brain.lost(b, result["broke"]))
            self.assertNotIn("mcpToolCall", result["say"])
            self.assertIn("without retrying", result["say"])
            self.assertFalse(result["untouched"])
            self.assertFalse(page.did)
            self.assertEqual(len(w.calls("turn/start")), 1)
            p.mend.assert_not_called()

    @staticmethod
    def has_image(payload):
        if isinstance(payload, dict):
            if payload.get("type") in ("input_image", "image") or "image_url" in payload:
                return True
            return any(Planner.has_image(v) for v in payload.values())
        if isinstance(payload, list):
            return any(Planner.has_image(v) for v in payload)
        return False

    @staticmethod
    def item_texts(items):
        return [(entry.get("role"), [part.get("text") for part in entry.get("content", [])]) for entry in items]

    def test_dropped_screenshot_before_dispatch_never_reaches_side_replay(self):
        sentinel = "CANCELLED_BEFORE_DISPATCH_SENTINEL"
        w = Wire()
        b = self.make(w)
        b.several = True
        b.sides = [b.sides[0], b.new_side(), b.new_side()]
        for s in b.sides:
            s.busy = True
        waiting, orig_until = threading.Event(), b.until

        def pause_until(test):
            waiting.set()
            return orig_until(test)

        b.until = pause_until
        out = {}
        worker = threading.Thread(target=lambda: out.setdefault("reply", b.ask("Before dispatch", picture=sentinel)))
        worker.start()
        self.assertTrue(waiting.wait(5))
        b.drop()
        b.drop()
        worker.join(5)
        self.assertFalse(worker.is_alive())
        b.until = orig_until

        self.assertFalse(w.calls("turn/start"))
        self.assertEqual(b.cut, 1)
        self.assertEqual(b.past, [])
        expected = [("user", ["Before dispatch"]), ("user", [b.CUT])]
        for s in b.sides:
            self.assertFalse(self.has_image(s.owed))
            self.assertNotIn(sentinel, json.dumps(s.owed))
            self.assertEqual(self.item_texts(s.owed), expected)

        # Stale drops after the request ended must not advance cut again.
        b.drop()
        b.cut_off(1)
        self.assertEqual(b.cut, 1)

        for s in b.sides:
            s.busy = False
        b.catch_up(False)
        injected = w.calls("thread/inject_items")
        self.assertEqual(len(injected), 3)
        self.assertEqual({p["threadId"] for p in injected}, {s.id for s in b.sides})
        self.assertFalse(self.has_image(injected))
        self.assertNotIn(sentinel, json.dumps(injected))
        for p in injected:
            self.assertEqual(self.item_texts(p["items"]), expected)
        self.assertTrue(all(not s.owed for s in b.sides))

    def test_dropped_screenshot_after_delta_replays_text_only_and_keeps_later_images(self):
        cancelled = "CANCELLED_AFTER_DELTA_SENTINEL"
        kept = "KEPT_LATER_IMAGE_SENTINEL"

        def on_turn(wire, msg, params):
            text = next((p["text"] for p in params["input"] if p.get("type") == "text"), "")
            tid = params["threadId"]
            if text == "After delta":
                wire.send(id=msg["id"], result=dict(turn=dict(id="dropped-turn")))
                wire.send(method="item/agentMessage/delta",
                          params=dict(threadId=tid, turnId="dropped-turn", itemId="m1", delta="Half step"))
                return True
            if text == "Later image":
                wire.send(id=msg["id"], result=dict(turn=dict(id="later-turn")))
                wire.send(method="item/agentMessage/delta",
                          params=dict(threadId=tid, turnId="later-turn", itemId="m2", delta="Fresh answer."))
                wire.send(method="item/completed",
                          params=dict(threadId=tid, turnId="later-turn",
                                      item=dict(type="agentMessage", text="Fresh answer.", phase="final_answer")))
                wire.send(method="turn/completed",
                          params=dict(threadId=tid, turn=dict(id="later-turn", status="completed")))
                return True
            return False

        w = Wire(on_turn=on_turn)
        b = self.make(w)
        b.several = True
        side1, side2 = b.sides[0], b.new_side()
        b.sides = [side1, side2]

        def drop_on_delta(_piece):
            b.drop()
            b.drop()

        b.ask("After delta", on_text=drop_on_delta, picture=cancelled)
        dropped_num = b.number
        expected_replay = [("user", ["After delta"]), ("assistant", ["Half step"]), ("user", [b.CUT])]
        expected_past = [("user", [b.PAST % '"Half step"'])]

        self.assertEqual(len(w.calls("turn/start")), 1)
        self.assertEqual(b.cut, 1)
        self.assertFalse(self.has_image(b.past))
        self.assertNotIn(cancelled, json.dumps(b.past))
        self.assertEqual(self.item_texts(b.past), expected_replay)
        self.assertTrue(side1.busy)
        self.assertFalse(self.has_image(side1.owed))
        self.assertNotIn(cancelled, json.dumps(side1.owed))
        self.assertEqual(self.item_texts(side1.owed), expected_past)
        self.assertFalse(self.has_image(side2.owed))
        self.assertNotIn(cancelled, json.dumps(side2.owed))
        self.assertEqual(self.item_texts(side2.owed), expected_replay)

        # Drain the active side, inject queued notes, and seed a third side from past.
        w.send(method="turn/completed", params=dict(threadId=side1.id, turn=dict(id="dropped-turn", status="completed")))
        b.until(lambda: not side1.busy)
        b.tidy(True)
        b.until(lambda: not any(s.busy for s in b.sides))
        self.assertEqual(len(b.sides), 3)
        side3 = next(s for s in b.sides if s not in (side1, side2))

        first_injects = w.calls("thread/inject_items")
        by_tid = {p["threadId"]: p["items"] for p in first_injects}
        self.assertEqual(set(by_tid), {side1.id, side2.id, side3.id})
        self.assertEqual(self.item_texts(by_tid[side1.id]), expected_past)
        self.assertEqual(self.item_texts(by_tid[side2.id]), expected_replay)
        self.assertEqual(self.item_texts(by_tid[side3.id]), expected_replay)
        self.assertFalse(self.has_image(first_injects))
        self.assertNotIn(cancelled, json.dumps(first_injects))

        # A stale drop for the earlier turn during a newer picture request must not invalidate cut.
        cut_during_later = []

        def stale_drop(_piece):
            b.cut_off(dropped_num)
            cut_during_later.append(b.cut)

        reply = b.ask("Later image", on_text=stale_drop, picture=kept)
        self.assertEqual(reply["final"], "Fresh answer.")
        self.assertEqual(cut_during_later, [1])
        self.assertEqual(b.cut, 1)
        b.drop()
        b.cut_off(b.number)
        self.assertEqual(b.cut, 1)

        later_start = [p for p in w.calls("turn/start") if any(part.get("text") == "Later image" for part in p["input"])]
        self.assertEqual(len(later_start), 1)
        self.assertIn(dict(type="image", url="data:image/png;base64," + kept), later_start[0]["input"])

        b.catch_up(False)
        later_injects = w.calls("thread/inject_items")[len(first_injects):]
        self.assertEqual(len(later_injects), 2)
        for p in later_injects:
            self.assertNotIn(cancelled, json.dumps(p))
            self.assertEqual(p["items"][0]["content"][0], dict(type="input_image", image_url="data:image/png;base64," + kept, detail="high"))
            self.assertEqual(p["items"][0]["content"][1], dict(type="input_text", text="Later image"))
            self.assertEqual(p["items"][1]["content"], [dict(type="output_text", text="Fresh answer.")])

    def test_text_only_drop_does_not_invalidate_cut_and_unverified_side_blocks_replay(self):
        # Dropping a text-only turn (or when sees is False) never advances cut.
        for picture, sees in ((None, True), ("IGNORED_IMAGE", False)):
            w = Wire()
            b = self.make(w)
            b.several, b.sees = True, sees
            b.sides = [b.sides[0], b.new_side(), b.new_side()]
            for s in b.sides:
                s.busy = True
            waiting, orig_until = threading.Event(), b.until

            def pause_until(test, ev=waiting, fn=orig_until):
                ev.set()
                return fn(test)

            b.until = pause_until
            worker = threading.Thread(target=lambda p=picture: b.ask("Text only", picture=p))
            worker.start()
            self.assertTrue(waiting.wait(5))
            b.drop()
            worker.join(5)
            self.assertFalse(worker.is_alive())
            self.assertEqual(b.cut, 0)
            self.assertFalse(self.has_image([s.owed for s in b.sides]))

        # After a dropped screenshot, an unverified side never receives thread/inject_items.
        for ahead in (True, False):
            sentinel = "CANCELLED_UNVERIFIED_SENTINEL"

            def on_turn(wire, msg, params):
                wire.send(id=msg["id"], result=dict(turn=dict(id="unverified-turn")))
                wire.send(method="item/agentMessage/delta",
                          params=dict(threadId=params["threadId"], turnId="unverified-turn", itemId="m1", delta="Half"))
                return True

            w = Wire(on_turn=on_turn)
            b = self.make(w)
            b.several = True
            side1, side2 = b.sides[0], b.new_side()
            b.sides = [side1, side2]
            b.ask("Blocked replay", on_text=lambda _: b.drop(), picture=sentinel)
            self.assertEqual(b.cut, 1)
            self.assertFalse(self.has_image(b.past))
            self.assertNotIn(sentinel, json.dumps(b.past))
            w.send(method="turn/completed", params=dict(threadId=side1.id, turn=dict(id="unverified-turn", status="completed")))
            b.until(lambda: not side1.busy)
            w.status = lambda _: dict(data=[dict(name="late", tools={"click": {}})])
            with self.assertRaises(line.NoReplay):
                b.tidy(ahead)
            self.assertTrue(w.killed)
            self.assertFalse(w.calls("thread/inject_items"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
