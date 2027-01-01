"""Roblox Studio's stdio tool contract, with no Studio, network, real chat or window."""
from here import ROOT
import importlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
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
                text = "Requested"
            elif name == "get_console_output":
                text = self.output
            else:
                assert args["datamodel_type"] == "Edit"
                prefix = args["code"].splitlines()[0]
                data = json.loads(prefix.split("[==[", 1)[1].rsplit("]==]", 1)[0])
                if data["act"] == "preview":
                    text = "TP:selection:" + ",".join(self.selection)
                elif data["act"] == "buffer":
                    text = "TP:" + json.dumps(dict(file="ServerScriptService.Round", text=self.source,
                                                  line=1, document="draft", selection=""))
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

    def test_script_edit_is_not_an_explorer_rename(self):
        self.yes = True
        self.say("focus on this")
        before = len(self.run.calls)
        self.yes = False
        with self.assertRaises(pc.Declined):
            self.say("Rename this function to awardPoints")
        self.assertIn("script", self.cards[-1][0].lower())
        self.assertNotIn("execute_luau", self.run.calls[before:])
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(words="Rename this function to awardPoints"), self.window)
        self.assertNotIn("execute_luau", self.run.calls[before:])

    def test_talking_about_fix_is_not_an_edit(self):
        for said in ('Fix it in the sense of "fix" as in "fix a bug report" format, not the code',
                     'Change the label but leave the script alone',
                     'Fix as in fix the function signature'):
            self.assertIsNone(self.part.quick(said, self.window), said)

    def test_no_script_proposal_returns_to_planner_without_a_write(self):
        self.yes = True
        with patch("codepatch.plan", return_value=None):
            with self.assertRaises(pc.Unmatched):
                self.say("Add a check here for an empty list")
        self.assertFalse(self.run.writes)

    def test_unchanged_studio_document_is_not_an_edit(self):
        self.yes = True
        self.run.source = "local function price() return 88 end"
        with patch("codepatch.plan", return_value=("price", "cost", "Renamed price.")):
            with self.assertRaisesRegex(pc.Trouble, "verify"):
                self.say("Rename this function to cost")
        self.assertEqual(len(self.run.writes), 1)
        self.assertEqual(self.run.writes[0]["before"]["text"], self.run.source)
        self.assertIn("price", self.cards[-1][1])
        self.assertIn("cost", self.cards[-1][1])
        self.assertFalse(self.part.quick("Rename this function across all scripts", self.window))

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

    def test_properties_are_set_together_and_only_known_ones(self):
        self.yes = True
        self.say("Make it neon and anchor it, then turn off collisions")
        self.assertEqual(len(self.run.writes), 1)
        self.assertEqual(self.run.writes[-1]["properties"], dict(Material="Neon", Anchored=True, CanCollide=False))
        self.say("paint this blue")
        self.assertEqual((self.run.writes[-1]["key"], self.run.writes[-1]["value"]), ("Color", "#0000FF"))
        self.say("half as transparent")
        self.assertEqual(self.run.writes[-1]["value"], "half")
        self.say("make these half transparent")
        self.assertEqual(self.run.writes[-1]["value"], .5)
        self.run.result = "properties:Material Neon"
        self.assertIn("Material Neon", self.say("read the properties of this part"))
        self.run.result = "unchanged"
        count = len(self.owner.past.done)
        self.assertIn("already", self.say("make it neon"))
        self.assertEqual(len(self.owner.past.done), count)
        for order in ("make this neon and publish", "collisions off for these except one", "set transparency to -25 percent", "don't make this neon",
                      "turn collisions off for Ted", "make it glass and wood"):
            self.assertIsNone(self.part.quick(order, self.window), order)
        self.host.order = self.host.goal = "read this dialog"
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(do="roblox", words="make it neon"), self.window)

    def test_a_question_about_a_value_reads_the_property(self):
        self.yes = True
        def reply(*rows, count=1, name="Ramp", kind="Part"):
            self.run.result = "values:" + json.dumps(dict(count=count, name=name, **{"class": kind}, rows=[
                dict(key=key, total=sum(n for _, n in values), values=[dict(value=v, count=n) for v, n in values]) for key, values in rows]))
        reply(("Size", [("4,1,2", 1)]))
        for order in ("How big is this part?", "What's the size of this?", "what size is it"):
            self.assertIn("4 wide, 1 tall and 2 deep", self.say(order))
            self.assertEqual(self.run.writes[-1], dict(act="values", keys="Size"))
        reply(("Color", [("Bright red#c4281c", 1)]), ("Material", [("SmoothPlastic", 1)]))
        self.assertIn("bright red", said := self.say("What color and material is this?"))
        self.assertIn("smooth plastic", said)
        reply(("Anchored", [("true", 2), ("false", 1)]), count=3)
        self.assertEqual(self.say("Are these anchored?"), "Of the 3 selected, 2 are anchored, 1 is not anchored.")
        self.assertIn("2 are anchored", self.say("Are these all anchored?"))
        self.assertIn("1 is not anchored", self.say("Is anything in this model not anchored?"))
        reply(("CanCollide", [("false", 1)]), name="Lobby Door")
        self.assertIn("Lobby Door has collisions off", self.say("Can players walk through the part Lobby Door?"))
        self.assertEqual(self.run.writes[-1]["name"], "Lobby Door")
        self.assertFalse(self.owner.past.done or self.keys)
        for miss in ("none", "property"):
            self.run.result = miss
            with self.assertRaises(pc.Unmatched):
                self.say("how transparent is the Lobby Door part")
        self.run.result = "missing"
        with self.assertRaisesRegex(pc.Trouble, "Select the right object"):
            self.say("how big is this")
        self.host.order = self.host.goal = "is the thing I clicked see through?"
        reply(("Transparency", [("0.5", 1)]))
        self.assertIn("50 percent transparent", self.part.serve(dict(do="roblox", words="how transparent is this"), self.window))
        for order in ("how big is the moon", "what color is my logo", "what's the size of this file", "how big should this be", "what color is the sky",
                      "is this good", "how big is this and publish it", "make this big", "what is the name of that song", "is this tutorial visible"):
            self.assertNotEqual((self.part.quick(order, self.window) or {}).get("act"), "values", order)
        self.run.playing = True
        with self.assertRaisesRegex(pc.Trouble, "Stop the test first"):
            self.say("how big is this")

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

    def test_without_the_connection_the_window_is_worked(self):
        """Most people have not set it up. What they ask for is not refused then, and nothing was pressed or asked yet."""
        self.host.addons["servers"].all = {}
        for said in ("how big is this", "anchor these", "make this bigger", "set transparency to 50 percent", "rename this to Lava", "find Lobby Door"):
            with self.assertRaises(pc.Unmatched, msg=said):
                self.say(said)
        self.assertEqual((self.keys, self.cards, self.run.calls), ([], [], []))
        self.assertNotIn("how big is this", self.part.around())
        with self.assertRaisesRegex(pc.Trouble, "Connect Studio"):
            self.say("have Codex fix this error")
        with self.assertRaises(pc.Declined):
            self.say("publish the game")
        self.assertEqual((len(self.cards), self.keys), (1, []))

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


class StudioSelection(unittest.TestCase):
    @unittest.skipUnless(shutil.which("luau"), "requires the Luau CLI")
    def test_recording_and_readback(self):
        import roblox
        fixture = Path(__file__).with_name("studio_selection.luau").read_text("utf-8")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "selection.luau"
            path.write_text(fixture.replace("-- OPERATIONS", roblox.operations()), "utf-8")
            subprocess.run([shutil.which("luau"), str(path)], check=True, cwd=folder, timeout=10)


class Keys(unittest.TestCase):
    def test_raw_shortcut(self):
        self.assertTrue(shortcut_asks())

    def test_negative_wait_time_is_rejected(self):
        with self.assertRaises(pc.Trouble):
            studiobuild.keys("5,5.5,1,30,1,196.2")

    def test_valid_jump_has_non_negative_waits(self):
        actions = studiobuild.keys("6,14,2,16,6.37,196.2")
        waits = [a["wait_time_ms"] for a in actions if a["action"] == "wait"]
        self.assertTrue(waits and all(w >= 0 for w in waits), waits)

    def test_shorter_zero_is_rejected(self):
        with self.assertRaises(pc.Trouble):
            studiobuild.validate(studiobuild.Plan(kind="obby", count=5, shorter=(0,)))

    def test_shorter_negative_is_rejected(self):
        with self.assertRaises(pc.Trouble):
            studiobuild.validate(studiobuild.Plan(kind="obby", count=5, shorter=(-1,)))

    def test_property_value_accepts_one_point_zero(self):
        roblox = importlib.import_module("roblox")
        self.assertEqual(roblox.property_value("set transparency to 1.0", False), ("Transparency", 1.0))
        self.assertEqual(roblox.property_value("set reflectance to 1.00", False), ("Reflectance", 1.0))

    def test_property_value_rejects_above_one(self):
        roblox = importlib.import_module("roblox")
        self.assertIsNone(roblox.property_value("set transparency to 1.1", False))
        self.assertIsNone(roblox.property_value("set transparency to -0.1", False))


def shortcut_asks():
    w = Box(app="RobloxStudioBeta.exe", title="Obby Rush - Roblox Studio", rows={}, text="", at=dict(window_id=0))
    p = pilot.TerpPilot(None, None, lambda *_: False)
    p.goal = p.spoken = p.order = "press alt p"
    return all("publish" in (p.risk(dict(do="key", keys=k), w) or "").lower() for k in ("alt+p", "alt+shift+p"))


if __name__ == "__main__":
    unittest.main()
