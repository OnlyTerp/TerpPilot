"""The Windows Codex planner against a fake CLI inventory and an in-memory app-server."""
import json
import os
import queue
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import brain, chatgpt, line, pilot
import injection_test as rig


class Wire:
    """Only the driver of the test can publish an item. No provider or user settings."""
    def __init__(self, event=None, status=None, account="chatgpt"):
        self.stdin = self.stdout = self
        self.incoming, self.sent, self.killed = queue.Queue(), [], False
        self.event, self.status, self.account = event, status, account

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


class AccountOf(unittest.TestCase):
    """Which sign-in an auth.json names, whatever shape or encoding the file was left in."""
    BOM = b"\xef\xbb\xbf"

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def read(self, raw):
        (self.home / "auth.json").write_bytes(raw)
        return chatgpt.account_of(self.home)

    def test_a_list_of_tokens_is_no_sign_in(self):
        self.assertIsNone(self.read(b'{"tokens": []}'))

    def test_text_for_tokens_or_a_list_for_the_file_is_no_sign_in(self):
        for raw in (b'{"tokens": "str"}', b"[]"):
            with self.subTest(raw=raw):
                self.assertIsNone(self.read(raw))

    def test_a_byte_order_mark_does_not_hide_the_sign_in(self):
        raw = self.BOM + b'{"tokens": {"account_id": "acct_1", "login_owner_id": "own_1"}}'
        self.assertEqual(self.read(raw), ("acct_1", "own_1"))

    def test_a_byte_order_mark_without_a_login_owner(self):
        self.assertEqual(self.read(self.BOM + b'{"tokens": {"account_id": "acct_1"}}'), ("acct_1", None))

    def test_an_empty_account_is_no_sign_in(self):
        self.assertIsNone(self.read(b'{"tokens": {"account_id": ""}}'))

    def test_a_missing_or_broken_file_is_no_sign_in(self):
        self.assertIsNone(chatgpt.account_of(self.home))
        self.assertIsNone(self.read(b"{not json"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
