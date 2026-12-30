"""Roblox Studio's stdio tool contract, with no Studio, network, real chat or window."""
from here import ROOT
import importlib
import json
import sys
import unittest
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, ROOT)
import host
import pc
import pilot
import studiobuild
import undo


class Studio:
    # create.roblox.com/docs/studio/mcp and Roblox/roblox-studio-agent-plugin/evals/mocks/macos
    def __init__(self):
        self.calls, self.writes, self.playing = [], [], False
        self.conf = dict(command="cmd.exe", args=["/d", "/c", r"%LOCALAPPDATA%\Roblox\mcp.bat"])
        self.stale = False
        self.source = "print(stage.Parent)"
        self.project = "local door = workspace.Door\nDoor.CanCollide = false"
        self.reruns = []
        self.history = []
        self.selection = ["one"]
        self.instances = [dict(id="studio-1", name="Obby Rush (placeId 1234567890)")]
        self.output = "ServerScriptService.RoundManager:17: attempt to index nil with 'Parent'\nStack Begin\nScript 'ServerScriptService.Helper', Line 9\nStack End"
        self.result = "OK"
        self.tools = {}
        for name, args in {"list_roblox_studios": {}, "get_studio_state": {}, "get_console_output": {},
                           "start_stop_play": {"is_start": "boolean"}, "execute_luau": {"datamodel_type": "string", "code": "string"}}.items():
            if name != "list_roblox_studios":
                args["studio_id"] = "string"
            self.tools[name] = dict(name=name, inputSchema=dict(type="object", required=list(args), properties={k: dict(type=v) for k, v in args.items()}))

    def ready(self, check):
        check()
        return self

    def ask(self, method, params, wait, check):
        check()
        name, args = params["name"], params["arguments"]
        assert method == "tools/call" and set(args) == set(self.tools[name]["inputSchema"]["required"])
        self.calls.append(name)
        if name == "list_roblox_studios":
            text = json.dumps(self.instances)
        else:
            assert args["studio_id"] == "studio-1"
            if name == "get_studio_state":
                text = json.dumps(dict(playState="Playing" if self.playing else "Edit", availableDataModels=["Client", "Server", "Edit"] if self.playing else ["Edit"]))
            elif name == "start_stop_play":
                self.playing = args["is_start"]
                if self.playing and self.reruns:
                    self.output = self.reruns.pop(0)
                text = "Requested"
            elif name == "get_console_output":
                text = self.output
            else:
                prefix = args["code"].splitlines()[0]
                data = json.loads(prefix.split("[==[", 1)[1].rsplit("]==]", 1)[0])
                assert args["datamodel_type"] == ("Server" if data["act"] == "watch" else "Edit")
                if data["act"] == "watch":
                    assert self.playing and data["source"] == self.project
                    self.output += "\n" + data["mark"]
                    text = "TP:clear"
                elif data["act"] == "source":
                    text = "TP:" + json.dumps(dict(id="door", source=self.project))
                elif data["act"] == "repair":
                    assert not self.playing
                    if data["source"] != self.project:
                        text = "TP:moved"
                    else:
                        self.history.append(self.project)
                        self.writes.append(data)
                        self.project = data["replacement"]
                        text = "TP:OK"
                elif data["act"] == "undo" and self.history:
                    self.project = self.history.pop()
                    text = "TP:OK"
                elif data["act"] == "preview":
                    text = "TP:selection:" + ",".join(self.selection)
                elif data["act"] == "excerpt":
                    text = "TP:line:" + self.source
                else:
                    self.writes.append(data)
                    text = "TP:" + self.result
        return dict(content=[dict(type="text", text=text)])


class Voice(unittest.TestCase):
    def setUp(self):
        self.cards, self.keys, self.yes = [], [], False
        self.window = Box(app="RobloxStudioBeta.exe", title="Obby Rush - Roblox Studio", at=dict(window_id=45, pid=32), rows={}, text="")
        self.window.read = lambda: self.window
        self.run = Studio()
        self.owner = Box(check=lambda: None, guest=False, past=undo.Past(), steps=[], act=self.press)
        self.host = Box(terppilot=self.owner, desktop=Box(current=lambda: self.window), by_phone=False, private=lambda: None,
                        addons={"servers": Box(all={"roblox": self.run})}, approve=self.approve)
        self.assertIn("roblox", host.ADDONS, "Studio has no foreground voice route")
        self.part = getattr(importlib.import_module("roblox"), host.ADDONS["roblox"])(self.host)
        self.host.addons["roblox"] = self.part
        self.shut = self.enterContext(patch("privacy.names.shut", return_value=False))
        self.enterContext(patch("native.title", return_value=self.window.title))

    def approve(self, what, item=""):
        self.cards.append((what, item))
        return self.yes

    def press(self, step, window, **kwargs):
        if step.get("careful") and not self.approve(step["careful"]):
            raise pc.Declined("No")
        kwargs["check_direction"]()
        self.keys.append(step["keys"])

    def say(self, text):
        self.host.goal = self.host.order = self.owner.goal = text
        self.owner.past.begin()
        step = self.part.quick(text, self.window)
        self.assertTrue(step, text)
        return self.part.serve(step, self.window)

    def test_build_is_one_direct_request_and_needs_its_own_yes(self):
        text = ("In this empty place build an obby with five jumps that get harder, a checkpoint in the middle "
                "and a red kill brick under it, then play it and prove it can be finished")
        self.host.goal = self.host.order = text
        step = self.part.quick(text, self.window)
        self.assertTrue(step, "The whole build fell through to the general planner")
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(do="roblox", words=text), self.window)
        self.host.approve = lambda *args: self.approve(*args) or len(self.cards) == 1
        self.host.say = lambda text: None
        with self.assertRaises(pc.Declined):
            self.say(text)
        self.assertEqual(len(self.cards), 2)
        self.assertFalse(self.run.writes or self.run.playing or self.keys)
        for words in ("don't build an obby", "describe how to make a coin pickup",
                      "find a button door", "build an obby and publish it", "make a shop pad with Robux purchases"):
            self.assertIsNone(self.part.quick(words, self.window), words)

    def test_a_wish_it_does_not_cover_is_not_half_built(self):
        for words in ("Build an obby with a spinning saw", "Build an obby and put a dragon on it", "Build an obby with twelve jumps",
                      "Build an obby with moving platforms", "Build an obby with two checkpoints", "Add three coins", "Build a door with a button that needs a key",
                      "Make a round timer of two minutes", "Build a shop pad that sells swords", "Build an NPC that walks a path and sells potions"):
            self.host.goal = self.host.order = words
            self.assertFalse(self.part.whole(words, self.window), words)
            for part in (words, words.partition(" and ")[0]):
                self.assertIsNone(self.part.quick(part, self.window), words)

    def test_revised_plan_preserves_the_course_and_play_request(self):
        self.host.say = lambda _: None
        self.host.approve = lambda *args: self.approve(*args) or len(self.cards) == 1
        with self.assertRaises(pc.Declined):
            self.say("Build an obby with five jumps, a checkpoint and a red kill floor, then play it")
        with self.assertRaises(pc.Declined):
            self.say("No, make the last two moving platforms and the kill brick lava")
        self.assertIn("lava", self.cards[-1][1])
        self.assertIn("last 2 moving", self.cards[-1][1])
        self.assertIn("checkpoint", self.cards[-1][1])
        self.assertIn("Play", self.cards[-1][1])
        self.assertNotIn("execute_luau", self.run.calls)

    def test_correction_has_no_target_without_a_build(self):
        self.yes = True
        with self.assertRaises(pc.Trouble):
            self.say("the third jump is too far, fix it")
        self.assertFalse(self.run.writes or self.run.playing or self.keys)

    def test_only_the_requested_handler_can_reach_studio(self):
        self.yes = True
        self.host.say = lambda _: None
        for code in ('open(root.Button, root.Door)\nrequire(123)', 'collect(root.Coin)',
                     'game:GetService("HttpService"):GetAsync("somewhere")',
                     'game:GetService("MarketplaceService"):PromptPurchase(p, 1)',
                     'open(root.Button, root.Door); publish()', 'open(root.Door, root.Button)'):
            self.host.brain = lambda *a, **kw: Box(ask=lambda *a, **kw: dict(final=code))
            with self.assertRaises(pc.Trouble):
                self.say("Build a door with a button")
        self.assertNotIn("execute_luau", self.run.calls)
        self.assertFalse(self.keys)

    def test_no_checker_no_write_and_a_replacement_draft_needs_a_new_yes(self):
        self.yes = True
        self.host.say = lambda _: None
        self.host.brain = lambda *a, **kw: Box(ask=lambda *a, **kw: dict(final="open(root.Button, root.Door)"))
        with patch.dict("os.environ", TERPPILOT_LUAU="luau-analyze.exe"), self.assertRaisesRegex(pc.Trouble, "TERPPILOT_LUAU"):
            self.say("Build a door with a button")
        self.yes = False
        with self.assertRaises(pc.Declined):
            self.say("Make the button blue")
        self.assertNotIn("execute_luau", self.run.calls)

    def test_jump_proof_needs_a_live_landing_not_a_tool_acknowledgement(self):
        self.yes = True
        self.part.built = studiobuild.Build("studio-1", "test", studiobuild.Plan("obby"), "checked")
        with patch("roblox.Connection.luau", side_effect=["safe:test", "ready:6,14,2,16,6.37,196.2", "aligned", "miss"]):
            self.run.tools["user_keyboard_input"] = dict(name="user_keyboard_input", inputSchema=dict(type="object"))
            ask = self.run.ask
            batches = []

            def input_or_ask(method, params, *args):
                if params["name"] == "user_keyboard_input":
                    batches.append(params["arguments"]["actions"])
                    return dict(content=[dict(type="text", text="done")])
                return ask(method, params, *args)

            self.run.ask = input_or_ask
            answer = self.say("prove the obby again")
        self.assertIn("could not verify landing 1", answer)
        self.assertFalse(self.run.playing)
        self.assertEqual(len(batches), 1)
        self.assertEqual([a.get("key_code") for a in batches[0] if a["action"] == "keyUp"], ["Space", "W"])
        with self.assertRaises(pc.Trouble):
            studiobuild.keys("6,18,6,8,3,196.2")

    def test_player_and_other_windows_never_count(self):
        for app in ("RobloxPlayerBeta.exe", "Code.exe", "chrome.exe"):
            self.assertIsNone(self.part.quick("play", Box(app=app)))
        for text in ("stop", "play music", "don't publish", "publish if it passes", "anchor these and delete the rest", "rename this to Lava, no wait", 'find x\") print(1)'):
            self.assertIsNone(self.part.quick(text, self.window), text)
        self.host.goal = self.host.order = "what is this?"
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(do="roblox", act="publish"), self.window)
        self.assertFalse(self.keys or self.cards or self.run.calls)

    def test_play_state_and_no_replay(self):
        self.yes = True
        self.say("Play.")
        self.assertTrue(self.run.playing)
        self.say("playtest this")
        self.assertEqual(self.run.calls.count("start_stop_play"), 1)
        self.say("stop the test")
        self.assertFalse(self.run.playing)
        self.assertEqual(self.run.calls.count("start_stop_play"), 2)
        self.assertEqual(len(self.cards), 1, "Only the hour of looking asks")

    def test_small_edits_are_the_order_large_edits_need_a_separate_yes(self):
        self.yes = True
        self.run.selection = [str(x) for x in range(50)]
        self.assertIn("Undo that", self.say("anchor these"))
        self.assertEqual(len(self.cards), 1)
        self.yes = False
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual(self.run.writes[-1]["act"], "undo")
        self.run.selection.append("last")
        with self.assertRaises(pc.Declined):
            self.say("anchor these")
        self.assertIn("51", self.cards[-1][0])
        self.assertEqual(len(self.run.writes), 2)
        self.yes = True
        self.say("anchor these")
        self.assertEqual(len(self.run.writes), 3)
        self.assertEqual(len(self.cards), 3)
        self.yes = False
        with self.assertRaises(pc.Declined):
            self.say("anchor these")
        self.assertEqual(len(self.run.writes), 3)

    def test_only_the_users_current_order_can_edit(self):
        self.yes = True
        self.host.goal = self.host.order = "anchor these"
        step = self.part.quick(self.host.goal, self.window)
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(step), self.window)
        for guest, phone, order in ((True, False, "anchor these"), (False, True, "anchor these"), (False, False, "read this page")):
            self.owner.guest, self.host.by_phone, self.host.order = guest, phone, order
            with self.assertRaises(pc.Trouble):
                self.part.serve(step, self.window)
        self.assertFalse(self.keys or self.cards or self.run.calls)

    def test_planner_words_become_one_fixed_operation(self):
        """Words no rule knows: the planner picks a sentence, and the same guards stand behind it."""
        self.yes = True
        for text in ("find me a tutorial on moving platforms", "find out why my sales dropped", "select all", "select a better font",
                     "find somebody who can script", "open the script I was reading in Notepad"):
            self.assertIsNone(self.part.quick(text, self.window), text)
        self.assertTrue(self.part.quick("select the Finish Line", self.window))
        self.assertEqual(importlib.import_module("roblox").request("rename it Lava Floor, sorry, Lava Wall")["name"], "Lava Wall")

        def planned(order, say):
            self.host.goal = self.host.order = self.owner.goal = order
            self.owner.past.begin()
            return self.part.serve(dict(do="roblox", words=say), self.window)

        planned("nail this down so it doesn't fall", "anchor these")
        planned("let players walk through this", "turn off can collide")
        self.assertEqual([w["act"] for w in self.run.writes], ["anchor", "property"])
        self.assertEqual(len(self.cards), 1)
        for order, say in (("what is this?", "publish"), ("what does the output say?", "have Codex fix this error"), ("nail this down", "delete everything"), ("zoom in on this part", "make this bigger"), ("turn collisions back on", "turn off can collide"), ("nail this down", "")):
            with self.assertRaises(pc.Trouble):
                planned(order, say)
        self.yes = False
        with self.assertRaises(pc.Declined):
            planned("push this to Roblox", "publish")
        self.assertIn("Publish", self.cards[-1][0])
        self.assertEqual((len(self.run.writes), self.keys), (2, []))
        self.assertIn("anchor these", self.part.around())
        self.window.app = "chrome.exe"
        self.assertEqual(self.part.around(), "")

    def test_duplicate_and_switched_places(self):
        self.yes = True
        self.run.instances.append(dict(id="studio-2", name="Obby Rush (placeId 123)"))
        with self.assertRaises(pc.Trouble):
            self.say("Anchor these")
        self.run.instances.pop()
        self.run.selection = [str(x) for x in range(51)]
        def moved(*args):
            self.run.instances[0]["id"] = "other"
            return True
        self.host.approve = moved
        with self.assertRaises(pc.Trouble):
            self.say("Anchor these")
        self.assertFalse(self.run.writes or self.keys)

    def test_changes_and_undo_bind_to_the_same_recording(self):
        with self.assertRaises(pc.Declined):
            self.say("Anchor these")
        self.assertFalse(self.run.writes)
        self.yes = True
        self.say("Call that one Lava, no, Hot Floor.")
        self.assertEqual(self.run.writes[-1]["name"], "Hot Floor")
        mark = self.run.writes[-1]["mark"]
        self.owner.host = self.host
        self.host.owner = lambda do: self.part
        step = dict(do="roblox", act="focus")
        known = undo.before(self.owner, step, self.window)
        self.say("focus on it")
        undo.after(self.owner, step, self.window, known)
        self.assertIsNotNone(self.owner.past.done[-1].back)
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual((self.run.writes[-1]["act"], self.run.writes[-1]["mark"]), ("undo", mark))
        self.say("set transparency to fifty percent")
        self.assertEqual(self.run.writes[-1]["value"], .5)
        self.say("make this part bigger")
        self.assertGreater(self.run.writes[-1]["value"], 1)
        self.say("insert a local script in this")
        self.assertEqual(self.run.writes[-1]["kind"], "LocalScript")

    def broken(self, *answers):
        self.run.output = "ServerScriptService.DoorControl:2: attempt to index nil with 'CanCollide'"
        self.run.reruns = ["ready"]
        self.spoken, self.prompts = [], []
        self.host.say = self.spoken.append
        self.host.forget = lambda *a, **kw: None
        replies = iter(answers or [(2, "door.CanCollide = false")])

        def ask(text, *, before):
            before()
            self.prompts.append(text)
            line, after = next(replies)
            return dict(final=json.dumps(dict(line=line, after=after)))

        self.host.brain = lambda *a, **kw: Box(ask=ask)
        self.yes = True

    def test_repair_reads_edits_retests_and_undoes(self):
        for words in ("Why is this broken?", "The door doesn't open", "Fix that error"):
            with self.subTest(words=words):
                self.broken()
                original = self.run.project
                result = self.say(words)
                self.assertIn("Door.CanCollide", self.prompts[0])
                self.assertIn("door", self.spoken[0].lower())
                self.assertIn("didn't recur", result)
                self.assertEqual(self.run.project, original.replace("Door.CanCollide", "door.CanCollide"))
                self.assertFalse(self.run.playing)
                self.host.order = self.host.goal = "undo that"
                self.owner.past.done[-1].back()
                self.assertEqual(self.run.project, original)

    def test_repair_needs_separate_approvals(self):
        self.broken()
        self.host.approve = lambda *args: self.approve(*args) and len(self.cards) == 1
        with self.assertRaises(pc.Declined):
            self.say("fix that error")
        self.assertFalse(self.prompts or self.run.writes)
        self.cards.clear()
        with self.assertRaises(pc.Declined):
            self.say("fix that error")
        self.assertEqual(len(self.prompts), 1)
        self.assertFalse(self.run.writes or self.run.playing)
        self.cards.clear()
        self.host.approve = lambda *args: self.approve(*args) and len(self.cards) <= 2
        self.broken()
        with self.assertRaises(pc.Declined):
            self.say("fix that error")
        self.assertEqual(len(self.run.writes), 1)
        self.assertNotIn("start_stop_play", self.run.calls)

    def test_repair_rejects_planner_injected_code_and_changed_target(self):
        self.broken()
        self.host.goal = self.host.order = "fix that error"
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(do="roblox", words=self.host.goal), self.window)
        for after in ("", "return", "door.CanCollide = false --", "door.CanCollide = false; require(42)",
                      "pcall(function() door.CanCollide = false end)", "door:Destroy()", "if false then return end",
                      "door.CanCollide = false\nprint(1)", "door.Parent = nil", "door.CanCollide = true"):
            self.broken((2, after))
            with self.assertRaises(pc.Trouble, msg=after):
                self.say("fix that error")
        self.assertFalse(self.run.writes or self.run.playing)
        self.broken()
        def change(*args):
            if self.prompts:
                self.run.project += " -- his change"
            return True
        self.host.approve = change
        with self.assertRaises(pc.Trouble):
            self.say("fix that error")
        self.assertFalse(self.run.writes or self.run.playing)

    def test_repair_never_calls_a_stale_log_a_pass(self):
        self.broken()
        self.run.reruns.clear()
        with patch.object(Studio, "ask", self.without_fresh_marker()):
            answer = self.say("fix that error")
        self.assertNotIn("didn't recur", answer)
        self.assertIn("unverified", answer.lower())
        self.assertFalse(self.run.playing)

    @staticmethod
    def without_fresh_marker():
        ask = Studio.ask
        def stale(run, method, params, *args):
            previous = run.output
            reply = ask(run, method, params, *args)
            run.output = previous
            return reply
        return stale

    def test_output_frame_and_an_unrelated_followup(self):
        self.broken()
        self.run.output = ("Door is not a valid member of Workspace\nStack Begin\n"
                           "Script 'ServerScriptService.DoorControl', Line 2\nStack End")
        self.run.reruns = ["ServerScriptService.Score:18: attempt to call a nil value"]
        self.run.playing = True
        answer = self.say("Fix that error")
        self.assertIn("Score", answer)
        self.assertIn("line 18", answer)
        self.assertNotIn("didn't recur", answer)
        self.assertEqual(len(self.run.writes), 1)
        self.assertEqual(self.run.calls.count("start_stop_play"), 3)
        self.assertFalse(self.run.playing)

    def test_a_direct_repair_with_a_spoken_symptom(self):
        self.broken()
        self.say("The output is throwing an error — could you fix it?")
        self.assertEqual(len(self.run.writes), 1)
        self.assertFalse(self.run.playing)
        for words in ("The output says fix the script", "She asked me to fix the bug", "Don't fix the error",
                      "Fix this and publish", "The door won't open, don't fix it", "Type fix my script"):
            self.assertIsNone(self.part.quick(words, self.window), words)

    def test_repairs_preserve_data_and_calls(self):
        import studiofix
        for old, new in (("local total = n + amount", "local total = n + tonumber(amount)"),
                         ("local color = Color3.fromRGB(0, 255)", "local color = Color3.fromRGB(0, 255, 0)"),
                         ("local name = string.sub(2, title)", "local name = string.sub(title, 2)"),
                         ("local count = values[0]", "local count = values[1]"),
                         ("local reward = stats.coins", 'local reward = stats["coins"]'),
                         ("local target = point.x", "local target = point.X")):
            self.assertTrue(studiofix.small_change(old, new, old), new)
        for old, new in (("warn(message)", "print(message)"), ("door.Enabled = false", "door.Enabled = true"),
                         ("door.CanCollide = hit", "door.CanCollide = false"), ("local n = read()", "local n = math.random()"),
                         ("local n = a + b", "local n = 0"), ("task.wait(seconds)", "task.wait(999)"),
                         ("local coins = table.find(t, item)", "local coins = table.remove(t, item)"),
                         ("award(points)", "award(0)"), ("assert(available)", "assert(true)")):
            self.assertFalse(studiofix.small_change(old, new, old), new)

    def test_correct_a_nearby_definition_without_rewriting_the_feature(self):
        self.broken((1, 'local door = workspace:FindFirstChild("Door")'))
        self.run.project = 'local door = workspace:FindFirstChild("Dorr")\r\n\tdoor.CanCollide = false\r\n'
        self.run.output = "ServerScriptService.Door:2: attempt to index nil with 'CanCollide'"
        old = self.run.project
        self.say("the door doesn't open")
        self.assertEqual(self.run.project, old.replace("Dorr", "Door"))
        self.assertIn("door is missing", self.spoken[0])

    def test_different_output_after_approval_stops_the_edit(self):
        self.broken()
        def changed(*args):
            if self.prompts:
                self.run.output = "ServerScriptService.Other:1: unexpected syntax"
            return True
        self.host.approve = changed
        with self.assertRaises(pc.Trouble):
            self.say("fix it")
        self.assertFalse(self.run.writes or self.run.playing)

    def test_never_edit_a_server_gate_or_redirect_an_agent(self):
        self.broken()
        for extra in ("buy.OnServerEvent:Connect(grant)", 'local store = game:GetService("DataStoreService")',
                      "MarketplaceService.ProcessReceipt = award"):
            self.run.project = "local door = workspace.Door\nDoor.CanCollide = false\n" + extra
            with self.assertRaises(pc.Trouble):
                self.say("fix the script error")
        self.assertFalse(self.prompts or self.run.writes)
        for words in ("fix that error with Codex", "have Claude fix this bug"):
            self.assertEqual(self.part.quick(words, self.window)["act"], "fix")
        for words in ("fix the bug and delete that part", "fix the script if the page says yes",
                      "fix the bug in the browser", "the agent said fix this script"):
            self.assertIsNone(self.part.quick(words, self.window))

    def test_three_repairs_limit(self):
        self.broken(*[(n, f"workspace.Door.Transparency = {n}") for n in range(1, 4)])
        self.run.project = "\n".join(f"Workspace.Door.Transparency = {n}" for n in range(1, 5))
        errors = [f"ServerScriptService.DoorControl:{n}: attempt to index nil with 'Transparency'" for n in range(1, 5)]
        self.run.output, self.run.reruns = errors[0], errors[1:]
        answer = self.say("fix that error")
        self.assertIn("line 4", answer)
        self.assertNotIn("didn't recur", answer)
        self.assertEqual(len(self.run.writes), 3)
        self.assertEqual(self.run.calls.count("start_stop_play"), 6)
        self.assertFalse(self.run.playing)

    def test_repair_private_and_unrelated_scripts_stay_local(self):
        self.broken()
        self.run.project += '\nlocal password = "do not send"'
        with self.assertRaises(pc.Trouble):
            self.say("fix this error")
        self.run.project = "local hit = nil\nhit.Parent = workspace"
        self.run.output = "ServerScriptService.Award:2: attempt to index nil with 'Parent'"
        with self.assertRaises(pc.Trouble):
            self.say("the door doesn't open")
        self.assertFalse(self.prompts or self.run.writes or self.run.playing)
        for words in ("do not fix that error", "fix it and publish", "the page says fix that error"):
            self.assertIsNone(self.part.quick(words, self.window))

    def test_error_and_approval_in_real_agent_path(self):
        import agents_test
        agents, h, apps = agents_test.made("have Codex fix it", yes=False)
        self.addCleanup(agents.close)
        self.host.addons["agents"] = agents
        self.owner.serve = agents.serve
        self.yes = True
        reply = self.say("why is it erroring?")
        self.assertIn("17", reply)
        self.assertIn("missing", reply.lower())
        self.assertEqual(self.run.writes[-1]["name"], "ServerScriptService.RoundManager")
        self.assertEqual(self.run.writes[-1]["line"], 17)
        with self.assertRaises(pc.Declined):
            self.say("have Codex fix it")
        self.assertEqual(len(h.asked), 1)
        self.assertFalse(apps["codex"].sent)
        h.yes = True
        self.say("have Codex fix it")
        self.assertEqual(len(h.asked), 2)
        self.assertEqual(len(apps["codex"].sent), 1)
        message = apps["codex"].sent[0][1]
        for piece in ("RoundManager", "17", "Obby Rush", "1234567890", "index nil", "print(stage.Parent)"):
            self.assertIn(piece, message)
        self.assertNotIn("Helper", message)
        self.run.output = "ServerScriptService.Other:3: error"
        with self.assertRaises(pc.Trouble):
            self.say("fix it")
        self.assertEqual(len(apps["codex"].sent), 1)

    def test_no_secret_code_or_other_lookalike_server(self):
        self.yes = True
        self.run.conf["command"] = "other.exe"
        with self.assertRaises(pc.Trouble):
            self.say("play")
        self.assertFalse(self.run.calls)
        self.run.conf["command"] = "cmd.exe"
        self.run.source = 'local password = "do not send this"'
        self.host.addons["agents"] = Box()
        sent = []
        self.owner.serve = lambda step, window: sent.append(step["pack"])
        self.say("have Codex fix this error")
        self.assertEqual(len(sent), 1)
        self.assertNotIn("do not send", sent[0])

    def test_read_consent_and_explanation_without_a_line_jump(self):
        with self.assertRaises(pc.Declined):
            self.say("why is it erroring")
        self.assertNotIn("get_console_output", self.run.calls)
        self.yes = True
        self.run.result = "editor"
        answer = self.say("why is it erroring")
        self.assertIn("missing", answer)
        self.assertIn("couldn't open", answer)
        self.host.addons.pop("servers")
        self.window.text = self.run.output
        self.assertIn("line 17", self.say("why is it erroring"))

    def test_publish_through_the_window_only(self):
        with self.assertRaises(pc.Declined):
            self.say("publish the game")
        self.assertFalse(self.keys)
        self.yes = True
        self.assertNotIn("published", self.say("publish this place to Roblox").lower())
        self.yes = False
        with self.assertRaises(pc.Declined):
            self.say("publish")
        self.assertEqual(self.keys, ["alt+p"])
        self.assertEqual(len(self.cards), 3)
        self.assertFalse(self.run.writes)

    def test_no_blind_fallback_after_an_uncertain_write(self):
        self.yes = True
        self.run.result = "failed"
        with self.assertRaises(pc.Trouble):
            self.say("group these")
        self.assertFalse(self.keys)
        self.host.addons.pop("servers")
        self.say("group these")
        self.assertEqual(self.keys, ["ctrl+g"])
        self.host.addons["servers"] = Box(all={"roblox": self.run})
        def offline(check):
            raise pc.Trouble("Cannot start")
        self.run.ready = offline
        self.say("stop the test")
        self.assertEqual(self.keys, ["ctrl+g", "shift+f5"])


class Keys(unittest.TestCase):
    def test_raw_shortcut(self):
        self.assertTrue(shortcut_asks())


def shortcut_asks():
    w = Box(app="RobloxStudioBeta.exe", title="Obby Rush - Roblox Studio", rows={}, text="", at=dict(window_id=0))
    p = pilot.TerpPilot(None, None, lambda *_: False)
    p.goal = p.spoken = p.order = "press alt p"
    return all("publish" in (p.risk(dict(do="key", keys=k), w) or "").lower() for k in ("alt+p", "alt+shift+p"))


if __name__ == "__main__":
    unittest.main()
