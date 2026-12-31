"""Roblox Studio's stdio tool contract, with no Studio, network, real chat or window."""
from here import ROOT
import importlib
import json
import re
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
import studiojob
import undo


class Studio:
    # create.roblox.com/docs/studio/mcp and Roblox/roblox-studio-agent-plugin/evals/mocks/macos
    def __init__(self):
        self.calls, self.writes, self.playing = [], [], False
        self.conf = dict(command="cmd.exe", args=["/d", "/c", r"%LOCALAPPDATA%\Roblox\mcp.bat"])
        self.stale = False
        self.source = "print(stage.Parent)"
        self.project = "local door = workspace.Door\nDoor.CanCollide = false"
        self.children = ["Door", "Score"]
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
                    text = "TP:" + json.dumps(dict(id="door", source=self.project, children=self.children))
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
                elif data["act"] == "buffer":
                    text = "TP:" + json.dumps(dict(file="ServerScriptService.Round", text=self.source,
                                                  line=1, document="draft", selection=""))
                elif data["act"] == "excerpt":
                    text = "TP:line:" + self.source
                else:
                    self.writes.append(data)
                    text = "TP:" + self.result
        return dict(content=[dict(type="text", text=text)])


class Ground(unittest.TestCase):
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


class Voice(Ground):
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
        self.run.source = "local function range() return 88 end"
        with patch("codepatch.plan", return_value=("range", "distance", "Renamed range.")):
            with self.assertRaisesRegex(pc.Trouble, "verify"):
                self.say("Rename this function to distance")
        self.assertEqual(len(self.run.writes), 1)
        self.assertEqual(self.run.writes[0]["before"]["text"], self.run.source)
        self.assertIn("range", self.cards[-1][1])
        self.assertIn("distance", self.cards[-1][1])
        self.assertFalse(self.part.quick("Rename this function across all scripts", self.window))

    def test_economy_buffer_cannot_go_through_generic_model_edit(self):
        self.yes = True
        self.run.source = "local function price() return 88 end"
        with patch("codepatch.plan", side_effect=AssertionError("must not send a price rule")):
            with self.assertRaisesRegex(pc.Trouble, "economy"):
                self.say("Rename this function to cost")
        self.assertFalse(self.run.writes)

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

    def test_selection_properties_and_folders_are_whole_orders(self):
        self.yes = True
        text = "Make it neon and anchor it, then turn off collisions"
        self.assertTrue(self.part.whole(text, self.window))
        self.say(text)
        self.assertEqual(len(self.run.writes), 1)
        self.assertEqual(self.run.writes[-1]["properties"], dict(Material="Neon", Anchored=True, CanCollide=False))
        self.say("half as transparent")
        self.assertEqual(self.run.writes[-1]["value"], "half")
        self.say("make these half transparent")
        self.assertEqual(self.run.writes[-1]["value"], .5)
        self.say("move these to the Props folder")
        self.assertEqual(self.run.writes[-1]["folder"], "Props")
        self.say("insert a remote event named Hit in replicated storage")
        self.assertEqual(self.run.writes[-1]["parent"], "ReplicatedStorage")
        self.assertEqual(self.run.writes[-1]["name"], "Hit")
        self.say("insert the Teams service")
        self.assertEqual(self.run.writes[-1]["kind"], "Teams")
        self.run.result = "path:Workspace.Props.Ramp"
        self.assertIn("Workspace.Props.Ramp", self.say("where is Ramp?"))
        self.run.result = "many"
        with self.assertRaises(pc.Trouble):
            self.say("where is Ramp?")
        self.run.result = "OK"
        with self.assertRaises(pc.Trouble):
            self.say("where is Ramp?")

    def test_rename_and_group_name_belong_to_the_result(self):
        self.yes = True
        self.say("call this one Entry Arch")
        self.assertEqual(self.run.writes[-1]["name"], "Entry Arch")
        self.run.selection = ["first", "second"]
        self.say("group these and rename the model Entry Gates")
        self.assertEqual(len(self.run.writes), 2)
        self.assertEqual(self.run.writes[-1]["name"], "Entry Gates")
        self.assertEqual(self.run.writes[-1]["act"], "group")
        self.say("group them into an unnamed model")
        self.assertEqual(self.run.writes[-1]["name"], "Model")
        self.assertIsNone(self.part.quick("group these and rename the model Fort and publish it", self.window))
        self.say("insert a module script called Rewards in ReplicatedStorage")
        self.assertEqual(self.run.writes[-1]["name"], "Rewards")
        self.assertEqual(self.run.writes[-1]["parent"], "ReplicatedStorage")

    def test_no_invented_selection_edit_or_partial_request(self):
        for order in ("make this neon and publish", "collisions off for these except one", "set transparency to -25 percent",
                      "don't make this neon", "move this to the folder", "where is my browser", "insert an asset from the web",
                      "add a service called Plugins", "turn collisions off for Ted", "test with two players and save",
                      "where can I find a tutorial", "where is the Output panel", "insert a script called Rewards in an unknown folder",
                      "make it glass and wood", "open explorer in windows", "put my files in the Roblox folder"):
            self.assertIsNone(self.part.quick(order, self.window), order)
        self.host.order = self.host.goal = "read this dialog"
        for words in ("make it neon", "move these to the Props folder", "insert the Teams service",
                      "test with 2 players", "toggle Explorer", "set tab width to 4 and click OK"):
            with self.assertRaises(pc.Trouble, msg=words):
                self.part.serve(dict(do="roblox", words=words), self.window)
        self.assertFalse(self.run.calls or self.cards or self.keys)

    def test_panels_check_the_toggle_instead_of_pressing_blindly(self):
        row = dict(label="Properties", role="Button", selected=True)
        self.window.rows = {1: row}
        def click(step, window, **kw):
            kw["check_direction"]()
            self.keys.append(step["id"])
            row["selected"] = not row["selected"]
        self.owner.act = click
        self.say("show the properties panel")
        self.say("hide properties")
        self.assertEqual((self.keys, row["selected"]), ([1], False))
        self.owner.act = lambda *a, **kw: None
        with self.assertRaises(pc.Trouble):
            self.say("toggle properties")

    def test_missing_panel_and_noop_edits_are_not_new_changes(self):
        self.yes = True
        self.window.read_out = True
        with self.assertRaises(pc.Trouble):
            self.say("hide the properties panel")
        self.run.result = "unchanged"
        reply = self.say("make it neon")
        self.assertIn("already", reply.lower())
        self.assertNotIn("undo", reply.lower())
        self.assertFalse(self.owner.past.done)

    def test_settings_check_every_field_and_the_last_press(self):
        self.yes = True
        self.window.rows = {1: dict(role="ComboBox", label="Theme", value="Light"),
                            2: dict(role="Edit", label="Tab Width", value="2"),
                            3: dict(role="Button", label="Apply", enabled=True)}
        def act(step, window, **kw):
            kw["check_direction"]()
            self.keys.append(step["id"])
            if step["do"] == "set":
                window.rows[step["id"]]["value"] = step["value"]
            else:
                window.rows[3]["enabled"] = False
        self.owner.act = act
        text = "In Studio Settings, set theme to dark and tab width to 4, then click Apply"
        with patch("native.title", return_value="Studio Settings"):
            self.say(text)
            self.assertEqual(self.keys, [1, 2, 3])
            self.assertEqual(self.window.rows[2]["value"], "4")
            self.window.rows[3]["enabled"] = True
            self.owner.act = lambda *a, **kw: None
            with self.assertRaises(pc.Trouble):
                self.say(text)
            self.window.rows[2]["value"] = "8"
            self.keys.clear()
            self.owner.act = lambda step, *a, **kw: self.keys.append(step["id"])
            with self.assertRaises(pc.Trouble):
                self.say(text)
            self.assertNotIn(3, self.keys)
            self.keys.clear()
            self.yes = False
            with self.assertRaises(pc.Declined):
                self.say(text)
            self.assertFalse(self.keys)
        self.assertFalse(self.run.calls)

    def test_implicit_finish_requires_one_settings_button_and_the_same_window(self):
        self.yes = True
        self.window.rows = {1: dict(role="Edit", label="Font Size", value="16"),
                            2: dict(role="Edit", label="Tab Width", value="4"),
                            3: dict(role="Button", label="OK"), 4: dict(role="Button", label="Cancel")}
        text = "In Studio Settings, set font size to 16 and tab width to 4"
        def click(step, window, **kw):
            kw["check_direction"]()
            self.keys.append(step["id"])
        self.owner.act = click
        with patch("native.title", return_value="Studio Settings"), patch("native.u.IsWindowVisible", return_value=False):
            self.say(text)
            self.assertEqual(self.keys, [3])
            self.window.rows[5] = dict(role="Button", label="OK")
            with self.assertRaises(pc.Trouble):
                self.say(text)
            self.window.rows.pop(5)
            self.host.approve = lambda *a: setattr(self.host.desktop, "current", lambda: Box(app="Code.exe")) or True
            with self.assertRaises(pc.Trouble):
                self.say(text)
            self.assertEqual(self.keys, [3])
        self.assertIsNone(self.part.quick("click OK", self.window))

    def test_multiplayer_needs_players_in_this_test_not_one_solo_ack(self):
        self.yes = True
        def launched(**data):
            self.run.playing = True
            return "started"
        def read(code, model):
            if model == "Edit":
                return "OK"
            if "LogService" in code:
                self.run.output += "\n" + re.search(r'TerpPilot checked [0-9a-f]+', code)[0]
                return "clear"
            return "players:2"
        with patch("roblox.Connection.execute", side_effect=launched), patch("roblox.Connection.luau", side_effect=read):
            self.assertIn("2 players", self.say("test with two players"))
        self.assertNotIn("start_stop_play", self.run.calls)
        self.run.playing = False
        with patch("roblox.Connection.execute", return_value="OK"), patch("roblox.Connection.luau", return_value="OK"), self.assertRaises(pc.Trouble):
            self.say("test with 2 players")
        with patch("roblox.Connection.execute", side_effect=launched), patch("roblox.Connection.luau", side_effect=["OK", "other"]), self.assertRaises(pc.Trouble):
            self.say("test with 2 players")
        self.assertFalse(self.keys)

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

    def unresolved(self, *answers):
        self.broken(*(answers or [(2, "local total = tonumber(amount) + 1")]))
        self.run.project = "local amount = workspace.Score.Value\nlocal total = amount + 1"
        self.run.output = "ServerScriptService.Counter:2: attempt to perform arithmetic on a string value"

    def test_same_event_twice_is_a_diagnosis_not_permission_to_remove_a_handler(self):
        self.broken()
        self.run.project = ("local function changed()\n    assert(false)\nend\n"
                            "button.Touched:Connect(changed)\nbutton.Touched:Connect(changed)")
        self.run.output = "ServerScriptService.Button:2: assertion failed!"
        self.assertIn("twice", self.say("The button fires twice"))
        self.assertFalse(self.prompts or self.run.writes)

    def test_one_question_has_the_caller_and_origin_not_unrelated_output(self):
        self.unresolved((17, "local total = tonumber(amount) + 1"))
        self.run.project = ("local amount = workspace.Score.Value\n" + "\n" * 15 + "local total = amount + 1\n"
                            + "\n" * 12 + "show(total)")
        self.run.output = ("Other game print\nServerScriptService.Counter:17: attempt to perform arithmetic on a string value\n"
                           "Stack Begin\nScript 'ServerScriptService.Counter', Line 30\nStack End")
        self.say("fix it")
        self.assertEqual(len(self.prompts), 1)
        facts = json.loads(self.cards[1][1])
        self.assertEqual(facts["script"]["1"], "local amount = workspace.Score.Value")
        self.assertEqual(facts["script"]["30"], "show(total)")
        self.assertLessEqual(len(facts["script"]), 13)
        self.assertNotIn("Other game print", self.prompts[0])

    def test_model_cannot_replace_a_feature_or_wait_forever(self):
        import studiofix
        for old, new in (("local n = reward(points)", "local n = tonumber(points)"),
                         ("local n = workspace:FindFirstChild('Door')", "local n = workspace:WaitForChild('Door')"),
                         ("local n = reward(points)", "local n = print(points)"),
                         ("local n = workspace.Door", "local n = workspace.Score"),
                         ("door.CanCollide = open", "door.Transparency = open")):
            self.assertFalse(studiofix.small_change(old, new, old), new)

    def test_local_service_and_legacy_spelling_use_the_reported_api(self):
        for row, message, fixed in (
            ('local p = game:GetService("Plaeyrs")', "Plaeyrs is not a valid Service name", 'local p = game:GetService("Players")'),
            ('local objects = workspace:children()', "children is not a valid member of Workspace", 'local objects = workspace:GetChildren()')):
            self.broken()
            self.run.project = row
            self.run.output = f"ServerScriptService.Boot:1: {message}"
            self.assertIn("didn't recur", self.say("fix this error"))
            self.assertEqual(self.run.project, fixed)
            self.assertFalse(self.prompts)

    def test_wait_only_for_a_unique_child_and_keep_the_failed_use(self):
        self.broken()
        self.run.project = 'local x = workspace:FindFirstChild("Door")\nx.CanCollide = false'
        expected = 'local x = workspace:WaitForChild("Door", 5)\nx.CanCollide = false'
        self.say("Fix the error")
        self.assertEqual(self.run.project, expected)
        self.assertEqual(self.run.writes[0]["child"], "Door")
        self.assertFalse(self.prompts)

    def test_trace_a_missing_child_to_its_origin_before_sharing(self):
        self.broken()
        old = 'local gate = workspace:FindFirstChild("Dorr")\nlocal pad = gate\n' + "\n" * 10 + 'pad.CanCollide = false'
        self.run.project = old
        self.run.output = "ServerScriptService.Gates:13: attempt to index nil with 'CanCollide'"
        self.assertIn("didn't recur", self.say("My script keeps crashing"))
        self.assertEqual(self.run.project, old.replace("Dorr", "Door"))
        self.assertIn("line 1", self.spoken[0])
        self.assertFalse(self.prompts)
        self.assertEqual(len(self.cards), 3)

    def test_sure_diagnoses_do_not_delegate_or_change_authority(self):
        for source, line, message, expected in (
                ("remote:FireServer(value)", 1, "FireServer can only be called from the client", "client"),
                ("local p = game.Players.LocalPlayer\np.Name = name", 2, "attempt to index nil with 'Name'", "LocalPlayer"),
                ("pad.Touched:Connect(grant)\npad.Touched:Connect(grant)", 2, "duplicate event", "twice"),
                ("local part = workspace:FindFirstChild('Gte')\npart.Name = 'start'", 2, "attempt to index nil with 'Name'", "ambiguous")):
            with self.subTest(source=source):
                self.broken()
                self.run.children = ["Gate", "Gute"]
                self.run.project = source
                self.run.output = f"ServerScriptService.Gates:{line}: {message}"
                self.assertIn(expected, self.say("Fix that error"))
                self.assertFalse(self.prompts or self.run.writes or self.run.playing)

    def test_last_studio_only_for_a_new_error_in_the_same_place(self):
        self.broken()
        self.say("what went wrong")
        self.run.writes.clear()  # opening the line was the preceding request
        other = Box(app="notepad.exe", at=dict(window_id=46, pid=37))
        row = dict(self.window.at, title=self.window.title, app_name=self.window.app, minimized=False)
        self.host.desktop.windows = lambda: [dict(other.at, minimized=False), row]
        self.host.desktop.current = lambda: other
        self.host.desktop.front_of = lambda r: self.fail("must recheck before switching")
        words = "why is this broken"
        self.host.goal = self.host.order = words
        self.run.output += "\nrandom print"
        self.assertIsNone(self.part.quick(words, other))
        self.run.output += "\nServerScriptService.DoorControl:2: attempt to index nil with 'CanCollide'"
        step = self.part.quick(words, other)
        self.assertTrue(step)
        self.run.output += "\nServerScriptService.Other:1: unexpected syntax"
        with self.assertRaises(pc.Trouble):
            self.part.serve(step, other)
        self.assertFalse(self.run.writes or self.prompts)
        row["pid"] = 51
        self.assertIsNone(self.part.quick(words, other))
        row["pid"] = 32
        self.owner.guest = True
        self.assertIsNone(self.part.quick(words, other))

    def test_new_error_after_play_can_follow_studio_to_the_back(self):
        self.broken()
        self.run.output = "Session started"
        self.run.reruns = ["ServerScriptService.DoorControl:2: attempt to index nil with 'CanCollide'", "New play"]
        self.say("play")
        other = Box(app="notepad.exe", at=dict(window_id=46, pid=37))
        row = dict(self.window.at, title=self.window.title, app_name=self.window.app, minimized=False)
        self.host.desktop.windows = lambda: [dict(other.at, minimized=False), row]
        self.host.desktop.current = lambda: other
        def switch(target):
            self.assertEqual(target, row)
            self.host.desktop.current = lambda: self.window
            return self.window
        self.host.desktop.front_of = switch
        words = "it stopped working"
        self.host.goal = self.host.order = words
        step = self.part.quick(words, other)
        self.assertTrue(step)
        self.assertIn("didn't recur", self.part.serve(step, other))
        self.assertEqual([q.split()[0] for q, _ in self.cards], ["Let", "Stop", "Change", "Play"])
        self.assertFalse(self.run.playing or self.prompts)

    def test_ambiguous_or_commented_origin_is_not_a_local_edit(self):
        import studiolint
        for header in ("--[[\nlocal gate = workspace.Door\n]]", "local gate = workspace.Door\nlocal game = workspace.Score"):
            lines = (header + "\ngae.Name = name").splitlines(keepends=True)
            found = studiolint.inspect(lines, len(lines), "attempt to index nil with 'Name'", ["Door", "Score"])
            self.assertFalse(found and found.after)
        self.assertFalse(self.run.writes)

    def test_decline_local_fix_before_edit_or_play(self):
        self.broken()
        self.host.approve = lambda *args: self.approve(*args) and len(self.cards) == 1
        with self.assertRaises(pc.Declined):
            self.say("fix it")
        self.assertFalse(self.prompts or self.run.writes)
        self.assertIn("Before: Door.CanCollide", self.cards[-1][1])
        self.cards.clear()
        with self.assertRaises(pc.Declined):
            self.say("fix it")
        self.assertEqual(len(self.run.writes), 1)
        self.assertNotIn("start_stop_play", self.run.calls)

    def test_only_one_brain_suggestion_even_if_the_next_line_also_fails(self):
        self.unresolved()
        self.run.reruns = ["Fresh Play\n" + self.run.output]
        answer = self.say("Fix that error")
        self.assertEqual(len(self.prompts), 1)
        self.assertNotIn("didn't recur", answer)
        self.assertIn("line 2", answer)

    def test_repair_reads_edits_retests_and_undoes(self):
        for words in ("Why is this broken?", "The door doesn't open", "Fix that error"):
            with self.subTest(words=words):
                self.broken()
                original = self.run.project
                result = self.say(words)
                self.assertFalse(self.prompts)
                self.assertIn("Before: Door.CanCollide", self.cards[-2][1])
                self.assertIn("door", self.spoken[0].lower())
                self.assertIn("didn't recur", result)
                self.assertEqual(self.run.project, original.replace("Door.CanCollide", "door.CanCollide"))
                self.assertFalse(self.run.playing)
                self.host.order = self.host.goal = "undo that"
                self.owner.past.done[-1].back()
                self.assertEqual(self.run.project, original)

    def test_repair_needs_separate_approvals(self):
        self.unresolved()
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
        self.unresolved()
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
            self.unresolved((2, after))
            with self.assertRaises(pc.Trouble, msg=after):
                self.say("fix that error")
        self.assertFalse(self.run.writes or self.run.playing)
        self.unresolved()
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
                      "My keyboard isn't working", "The internet is broken", "Sort this list", "My browser is broken",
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
        self.unresolved()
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
        errors = [f"ServerScriptService.DoorControl:{n}: attempt to index nil with 'Door'" for n in range(1, 5)]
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

    def test_existing_place_work_needs_its_own_yes(self):
        words = "Change intermission to five seconds, no, twelve seconds. That's the one."
        self.host.order = self.host.goal = words
        for step in (dict(do="roblox", words=words), dict(do="roblox", words="build it")):
            with self.assertRaises(pc.Trouble):
                self.part.serve(step, self.window)
        self.assertFalse(self.run.calls or self.cards)
        row = {"name": "ServerScriptService.MatchTiming", "id": "timing", "source": "return {\n    Intermission = 8,\n}", "class": "ModuleScript"}
        with patch("studiojob.query", return_value=[row]) as operation:
            self.host.approve = lambda *args: self.approve(*args) or len(self.cards) < 3
            with self.assertRaises(pc.Declined):
                self.say(words)
            self.assertIn("Intermission = 12,", self.cards[-1][1])
            self.assertNotIn("change", [c.args[1] for c in operation.call_args_list])
            self.assertFalse(self.run.writes or self.run.playing)
        self.cards.clear()
        self.host.approve = self.approve
        with self.assertRaises(pc.Declined):
            self.say("Test it with two players")
        self.assertNotIn("execute_luau", self.run.calls)

    def test_unconnected_studio_leaves_the_planner_a_turn(self):
        self.host.addons.pop("servers")
        for words in ("Add a timer to the lobby", "Open the Output panel", "Make these neon",
                      "Insert a RemoteEvent named Moves in ReplicatedStorage"):
            self.assertFalse(self.part.whole(words, self.window))
            self.assertIsNone(self.part.quick(words, self.window))
        self.assertEqual(self.part.quick("Publish this place", self.window)["act"], "publish")
        self.window.rows = {2: dict(role="Button", label="Output", selected=False)}
        self.assertEqual(self.part.quick("Open the Output panel", self.window)["act"], "panel")
    def test_without_the_connection_the_window_is_worked(self):
        """Most people have not set it up. What they ask for is not refused then, and nothing was pressed or asked yet."""
        self.host.addons["servers"].all = {}
        for said in ("how big is this", "anchor these", "make this bigger", "rename this to Lava", "find Lobby Door"):
            with self.assertRaises(pc.Unmatched, msg=said):
                self.say(said)
        self.assertIsNone(self.part.quick("set transparency to 50 percent", self.window))         # left to the brain before it begins, to the same end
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


@unittest.skipUnless(shutil.which("lune"), "requires Lune")
class World(Ground):
    """Map and menu jobs. The brain is scripted here, also where it is wrong; the ground, the review and the undo are the real commands on a stand-in."""
    def open(self, **options):
        import studio_map
        self.yes, self.told, self.look, self.same = True, [], dict(missing=[], extra=[], sure=True), dict(ordered=[1, 2, 3], spoiled=None)
        self.run = studio_map.place(Studio, **options)
        self.addCleanup(self.run.close)
        self.host.addons["servers"].all["roblox"] = self.run
        self.host.say = self.told.append
        self.host.forget = lambda owner, finished=False: None
        self.enterContext(patch("studiolive.psutil.Process", return_value=Box(cmdline=lambda: [])))
        return self.run.state()

    def order(self, words, pieces, *changes, **more):
        """changes: (name of the thing, property, value, his words). A value names things as well; ids come from what the brain is shown."""
        self.prompts = []

        def ask(text, before=None, picture=None):
            before()
            self.prompts.append((text, picture))
            data = json.loads(text[text.rindex('\n{"said"') + 1:])
            if "place" not in data:
                return dict(final=json.dumps(self.same if "plan" in data else self.look))
            ids = {r["name"]: r["id"] for r in reversed(data["place"])} | {b["name"]: b["id"] for r in data["place"] for b in r.get("buttons", ()) if b.get("selected")}
            ids |= {r["name"]: r["id"] for r in data["place"] if r["kind"] == "way" and r.get("picked")}

            def known(v):
                return {k: known(x) for k, x in v.items()} if isinstance(v, dict) else ids.get(v, v) if isinstance(v, str) else v
            rows = [dict(thing=ids.get(name, name), property=prop, new=known(new), words=said) for name, prop, new, said in changes]
            return dict(final=json.dumps(dict(job=True, pieces=pieces, only=None, changes=rows, untrue=[], ask=None) | more))
        self.host.brain = lambda kind, whose=None: Box(ask=ask)
        return self.say(words)

    def undone(self, before):
        self.assertEqual(len(self.run.history), 1)
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual(self.run.state(), before)
        self.assertFalse(self.run.history)

    def untouched(self, before):
        self.assertFalse(self.run.history)
        self.assertEqual(self.run.state(), before)

    def lamps(self, n, said="exactly {n}", **options):
        before = self.open(sel="road", **options)
        said = said.format(n=n)
        answer = self.order(f"Put street lamps along the selected road, I was thinking 40, no, {said}",
                            [["order", "Put street lamps along the selected road,"], ["dropped", "I was thinking 40, no,"], ["order", said]],
                            ("Aisle" if options.get("map") == "shop" else "Road", "Row", dict(model="StreetLamp", count=n), ["Put street lamps along the selected road,", said]))
        return before, answer

    def test_rows_stand_on_the_ground_beside_bent_and_crossed_roads(self):
        for place, n in (("hills", 11), ("city", 8), ("shop", 8)):
            with self.subTest(place=place):
                before, _ = self.lamps(n, map=place)
                after = self.run.state()
                stems = [p for k, p in after.items() if k not in before and p["path"].endswith(".Stem")]
                self.assertEqual(len(stems), n)
                cells = next((p["cells"] for p in before.values() if p["kind"] == "Terrain"), [])
                for stem in stems:
                    x, y, z = stem["at"]
                    foot = y - stem["size"][1] / 2
                    floors = [t for a, t, b, wet in cells if not wet and abs(a - x) <= 4 and abs(b - z) <= 4]
                    floors += [p["at"][1] + p["size"][1] / 2 for p in before.values() if p["kind"] == "Part" and p["solid"] and p["path"].startswith("Workspace.")
                               and abs(p["at"][0] - x) <= p["size"][0] / 2 and abs(p["at"][2] - z) <= p["size"][2] / 2]
                    self.assertTrue(any(abs(foot - t) < .01 for t in floors), stem)
                    for road in (p for p in before.values() if p["path"].endswith((".Road", ".Aisle")) and p["kind"] == "Part"):
                        self.assertFalse(abs(road["at"][0] - x) < road["size"][0] / 2 and abs(road["at"][2] - z) < road["size"][2] / 2, "in the road")
                for side in (True, False):
                    row = sorted(p["at"][2] for p in stems if (p["dir"][0] > 0) == side)
                    gaps = [b - a for a, b in zip(row, row[1:])]
                    if place != "hills" and gaps:
                        self.assertLess(max(gaps) - min(gaps), 3, "uneven")
                self.assertEqual({k: after[k] for k in before}, before)
                self.undone(before)

    def test_too_many_for_the_road_is_a_question_with_the_number_that_fits(self):
        before, answer = self.lamps(38, map="hills")
        self.assertEqual(answer.end()[0], "ask")
        self.assertRegex(answer, r"38 do not fit .* Shall I take \d+\?")
        self.untouched(before)

    def test_an_amount_he_took_back_or_never_said_is_refused(self):
        for wrong in (40, 12):
            before = self.open(sel="road", map="city")
            answer = self.order("Put street lamps along the selected road, I was thinking 40, no, make it 8",
                                [["order", "Put street lamps along the selected road,"], ["dropped", "I was thinking 40, no,"], ["order", "make it 8"]],
                                ("Road", "Row", dict(model="StreetLamp", count=wrong), ["make it 8"]))
            self.assertEqual(answer.end()[0], "ask")
            self.assertIn("refused_last_time", self.prompts[1][0])
            self.untouched(before)

    def arrows(self, **options):
        before = self.open(goal="Depot", **options)
        answer = self.order("Players never find the Depot from spawn, put arrows on the ground that lead there",
                            [["about", "Players never find the Depot from spawn,"], ["order", "put arrows on the ground that lead there"]],
                            ("Depot", "Trail", {"from": "Spawn", "along": None}, ["put arrows on the ground that lead there"]))
        return before, answer, [p for k, p in self.run.state().items() if k not in before and p["kind"] == "Part"]

    def test_arrows_follow_a_way_that_can_be_walked(self):
        for place, height in (("hills", 7), ("city", 0), ("sky", 82), ("shop", 12)):
            with self.subTest(place=place):
                before, _, arrows = self.arrows(map=place)
                self.assertGreater(len(arrows), 12)
                self.assertTrue(all(p["anchor"] and not p["solid"] for p in arrows))
                self.assertAlmostEqual(max(p["at"][1] for p in arrows), height, delta=2.1)
                if place == "shop":             # the stairs begin at z 9, and nobody gets onto them from the side
                    low = [p["at"] for p in arrows if p["at"][1] < 1]
                    foot = min(low, key=lambda at: abs(at[0] - 24) + abs(at[2] - 9))
                    self.assertGreater(foot[2], 8)
                for pad in (p for p in before.values() if p["kind"] == "Part" and not p["anchor"] and p["path"].endswith("Model.Part") and p["size"][0] == 16):
                    self.assertFalse([p for p in arrows if abs(p["at"][0] - pad["at"][0]) < 8 and abs(p["at"][2] - pad["at"][2]) < 6], "on a moving platform")
                self.undone(before)

    def test_arrows_to_a_repeated_name_need_a_destination_not_the_first_key(self):
        before = self.open()
        words = "Lay arrows on the ground from spawn to the OldTree"
        answer = self.order(words, [["order", words]], ("OldTree", "Trail", {"from": "Spawn"}, [words]))
        self.untouched(before)
        self.assertIn('12 called "OldTree"', answer)
        self.assertEqual(answer.end()[0], "ask")

    def test_no_way_to_walk_means_no_arrows(self):
        before, answer, arrows = self.arrows(map="sky", void=True)
        self.assertEqual((answer.end()[0], arrows), ("ask", []))
        self.untouched(before)

    def test_only_the_menu_he_means_and_only_what_he_wants_changed(self):
        words = "Make every button in this menu match the selected one, just the colours"
        pieces = [["order", "Make every button in this menu match the selected one,"], ["keep", "just the colours", ["other things"]]]
        for menu, what, good in (("Shop", ["colors"], True), ("Neighbor", ["colors"], False), ("Shop", ["colors", "font"], False)):
            with self.subTest(menu=menu, what=what):
                before = self.open(sel="button", neighbor=True)
                answer = self.order(words, pieces, (menu, "Look", {"from": "Equip", "what": what}, [pieces[0][1]]), only=["colors"])
                if not good:
                    self.assertEqual(answer.end()[0], "ask")
                    self.untouched(before)
                    continue
                changed = {p["path"] for k, p in self.run.state().items() if before[k] != p}
                self.assertEqual(changed, {f"StarterGui.HUD.Shop.{b}" for b in ("Browse", "Details", "Close")})
                self.undone(before)

    def test_bigger_does_not_recolour(self):
        words = "The Lobby sign needs to be way bigger so people can read it from spawn. Just scale it up."
        pieces = [["order", "The Lobby sign needs to be way bigger so people can read it from spawn."], ["order", "Just scale it up."]]
        for place in ("city", "sky"):
            before = self.open(map=place)
            answer = self.order(words, pieces, ("LobbySign", "Size", "readable", [p[1] for p in pieces]), ("LobbySign", "LetterColor", "#ffffff", [pieces[0][1]]), only=["size"])
            after = self.run.state()
            label = next(k for k, p in after.items() if p["kind"] == "TextLabel")
            self.assertEqual((after[label]["fg"], after[label]["bg"], after[label]["text"]), (before[label]["fg"], before[label]["bg"], before[label]["text"]))
            sign = next(p for p in after.values() if p["path"] == "Workspace.LobbySign")
            self.assertGreater(sign["size"][1], 2)
            self.assertGreaterEqual(sign["at"][1] - sign["size"][1] / 2, 75.2 if place == "sky" else 5.5)
            self.assertIn("faint", answer)
            self.undone(before)

    def test_a_district_he_took_back_is_no_fallback(self):
        words = "Anchor every loose part under Port. Wait, not Port, do Beach instead"
        pieces = [["order", "Anchor every loose part"], ["dropped", "under Port. Wait, not Port,"], ["order", "do Beach instead"]]
        for means in (None, "Beach", "do Beach instead"):
            before = self.open(district="Port")
            change = ("Port", "Anchored", True, ["Anchor every loose part", "do Beach instead"])
            self.order(words, pieces, change)
            self.untouched(before)
            ask = self.host.brain("fast").ask
            self.host.brain = lambda kind, whose=None, ask=ask: Box(ask=lambda text, **kw: dict(final=ask(text, **kw)["final"].replace('"new": true', f'"means": {json.dumps(means)}, "new": true')))
            answer = self.say(words)
            self.assertEqual(getattr(answer, "end", lambda: ["done"])()[0], "ask", answer)
            self.untouched(before)

    def test_thousands_are_counted_before_the_yes_and_a_no_changes_nothing(self):
        before = self.open(district="Port")
        call = ("Anchor all the loose parts under Port", [["order", "Anchor all the loose parts under Port"]], ("Port", "Anchored", True, ["Anchor all the loose parts under Port"]))
        self.host.approve = lambda what, item="": self.cards.append((what, item)) or not what.startswith("Change")
        with self.assertRaises(pc.Declined):
            self.order(*call)
        self.assertEqual(self.cards[-1][0], 'Change 2,400 things in "Obby Rush"')
        self.untouched(before)
        self.host.approve = self.approve
        self.order(*call)
        after = self.run.state()
        self.assertEqual(after, {k: dict(p, anchor=True) if p["path"].startswith("Workspace.Port.") and p["kind"] == "Part" else p for k, p in before.items()})
        self.undone(before)

    def test_this_tree_is_only_the_selection_even_in_a_large_grove(self):
        for extra, which, count in ((0, "this", 1), (0, "every", 12), (400, "this", 1), (400, "every", 0)):
            with self.subTest(extra=extra, which=which):
                self.cards = []
                before = self.open(sel="tree", moreTrees=extra)
                words = f"Replace {which} OldTree with NewTree"
                answer = self.order(words, [["order", words]], ("OldTree", "ReplacedBy", "NewTree", [words]))
                total = extra + 12
                self.assertIn(str(total), answer)
                if not count:
                    self.assertFalse([c for c in self.cards if c[0].startswith("Change")])
                    self.untouched(before)
                    continue
                after = self.run.state()
                gone = [p for k, p in before.items() if k not in after and p["kind"] == "Model"]
                self.assertEqual(len(gone), count)
                self.assertEqual(sum(p["path"] == "Workspace.Grove.NewTree" for p in after.values()), count)
                card = self.cards[-1][1]
                self.assertIn(f"{count} of {total}", card)
                if count == 1:
                    self.assertEqual(gone[0]["at"], [21, -1, -15])
                    for text in (card, answer):
                        self.assertIn(f'{total-1} others called "OldTree"', text)
                self.undone(before)

    def test_selected_count_and_an_explicit_extension_to_the_rest(self):
        for picked, target, count in ((1, "the selected OldTree and all the others", 12),
                                      (2, "these two OldTrees", 2), (3, "all OldTrees that are selected", 3),
                                      (3, "these two OldTrees", 0)):
            with self.subTest(target=target, picked=picked):
                before = self.open(pickedTrees=picked)
                words = f"Swap {target} for the NewTree"
                answer = self.order(words, [["order", words]], ("OldTree", "ReplacedBy", "NewTree", [words]))
                if not count:
                    self.untouched(before)
                    continue
                after = self.run.state()
                removed = [p for k, p in before.items() if k not in after and p["kind"] == "Model"]
                self.assertEqual(sorted(p["at"][2] for p in removed), sorted(65-i*10 for i in range(1, count+1)), answer)
                self.assertIn(f"{count} of 12", self.cards[-1][1])
                self.undone(before)

    def test_one_is_a_scope_even_if_the_brain_did_not_quote_it(self):
        cases = [("Swap one OldTree for NewTree", "OldTree", "ReplacedBy", "NewTree"),
                 ("Delete one of the loose parts under the map", "loose parts falling under the map", "Removed", True),
                 ("Anchor one loose part in City", "City", "Anchored", True)]
        for words, name, prop, value in cases:
            with self.subTest(words=words):
                before = self.open()
                answer = self.order(words, [["order", words]], (name, prop, value, [words.partition(" one ")[-1]]))
                self.untouched(before)
                self.assertIn("one", answer.casefold())

    def test_a_location_must_name_the_measured_container_not_a_group_within_it(self):
        for name in ("Building", "Model", "Section", "Parts"):
            with self.subTest(name=name):
                self.open()
                self.assertEqual(self.run.send(dict(code=f"""local city=game:GetService('Workspace'):FindFirstChild('City')
                    city:FindFirstChild('Buildings'):FindFirstChild('Block1').Name='{name}'
                    return 'renamed'""")), "renamed")
                before = self.run.state()
                for where in (f"inside the {name} in City", f"in City under the {name}"):
                    words = f"Anchor the loose parts {where}"
                    answer = self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
                    self.untouched(before)
                    self.assertEqual(answer.end()[0], "ask")
                words = "Anchor every loose part in the City folder"
                self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
                self.assertEqual(self.run.state(), {k: dict(p, anchor=True) if p["path"].startswith("Workspace.City.") and p["kind"] == "Part" else p for k, p in before.items()})
                self.undone(before)

    def test_the_selected_district_can_also_be_named(self):
        before = self.open(sel="district")
        words = "Anchor this district City"
        self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
        self.assertEqual(self.run.state(), {k: dict(p, anchor=True) if p["path"].startswith("Workspace.City.") and p["kind"] == "Part" else p for k, p in before.items()})
        self.undone(before)

    def test_a_nested_panel_is_not_the_whole_menu(self):
        before = self.open(sel="button", list=True)
        words = "Make the buttons in the panel in Shop match the selected one"
        self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
        self.untouched(before)

    def test_a_container_cannot_stand_for_a_subset_of_its_parts(self):
        for limit in ("the first", "the last", "half of the", "some", "a few", "a couple of",
                      "one", "a single", "the selected", "only the red"):
            with self.subTest(limit=limit):
                before = self.open(sel="district")
                words = f"Anchor {limit} loose parts in City"
                answer = self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
                self.untouched(before)
                self.assertIn(limit, answer.casefold())

    def test_a_broad_proposal_cannot_ignore_one_word_of_the_order(self):
        cases = [
            ("Anchor most of the loose parts in City", "most", "City", "Anchored", True),
            ("Anchor all loose parts in City above the ground", "above", "City", "Anchored", True),
            ("Anchor every second loose part in City", "second", "City", "Anchored", True),
            ("Anchor a loose part in City", "a", "City", "Anchored", True),
            ("Anchor an unanchored part in City", "an", "City", "Anchored", True),
            ("Anchor any loose part in City", "any", "City", "Anchored", True),
            ("Clear the small junk under the map", "small", "loose parts falling under the map", "Removed", True),
            ("Swap every crooked OldTree for NewTree", "crooked", "OldTree", "ReplacedBy", "NewTree"),
            ("Make the dusty Shop buttons match the selected one", "dusty", "Shop", "Look", {"from": "Equip", "what": ["colors"]}),
            ("Put 8 street lamps along the shady road", "shady", "Road", "Row", dict(model="StreetLamp", count=8)),
            ("Put blinking arrows from spawn to the Depot", "blinking", "Depot", "Trail", {"from": "Spawn"}),
            ("Fit the Shop menu on phones horizontally", "horizontally", "Shop", "Fits", True),
        ]
        for words, limit, name, prop, value in cases:
            with self.subTest(words=words):
                self.cards = []
                before = self.open(sel="button" if prop == "Look" else "road", broken=True, goal="Depot")
                answer = self.order(words, [["order", words]], (name, prop, value, [words.split(limit + " ", 1)[-1]]))
                self.assertFalse([c for c in self.cards if c[0].startswith("Change")])
                self.untouched(before)
                self.assertEqual(answer.end()[0], "ask")
                self.assertIn(f'"{limit}"', answer.casefold())

    def test_passive_and_polite_verbs_still_require_the_whole_order(self):
        for words, change, n in (
            ("I'd like everything that's loose in City anchored", ("City", "Anchored", True), 2400),
            ("Would you mind cleaning up the debris under the map", ("loose parts falling under the map", "Removed", True), 9),
            ("I need every OldTree replaced by a NewTree", ("OldTree", "ReplacedBy", "NewTree"), 36),
            ("Would you mind making the Shop buttons resemble the selected button", ("Shop", "Look", {"from": "Equip", "what": ["colors"]}), 3),
            ("I'd like everything that's red in City anchored", ("City", "Anchored", True), 0),
            ("Would you mind replacing the bent OldTrees with NewTree", ("OldTree", "ReplacedBy", "NewTree"), 0),
            ("I need the tiny debris under the map deleted", ("loose parts falling under the map", "Removed", True), 0),
        ):
            with self.subTest(words=words):
                before = self.open(sel="button")
                answer = self.order(words, [["order", words]], (*change, [words]))
                if not n:
                    self.untouched(before)
                    continue
                after = self.run.state()
                self.assertEqual(sum(after.get(k) != p for k, p in before.items()), n, answer)
                self.undone(before)

    def test_an_empty_change_list_still_asks_about_the_missing_word(self):
        for label in ("order", "cannot"):
            with self.subTest(label=label):
                before = self.open()
                words = "Anchor the red loose parts in City"
                answer = self.order(words, [[label, words]])
                self.untouched(before)
                self.assertEqual(answer.end()[0], "ask")
                self.assertIn('"red"', answer.casefold())

    def test_a_singular_question_names_the_word_even_if_a_model_proposes_all(self):
        for phrase in ("one loose part", "a loose part", "an unanchored part", "any unanchored part"):
            with self.subTest(phrase=phrase):
                before = self.open()
                words = f"Anchor {phrase} in City"
                answer = self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
                self.untouched(before)
                self.assertIn(f'"{phrase.split()[0]}"', answer.casefold())

    def test_cutting_out_an_adjective_does_not_allow_all_the_parts(self):
        before = self.open()
        for label in (None, "about", "always", "order", "cannot", "dropped", "keep"):
            with self.subTest(label=label):
                self.cards = []
                tail = "loose parts in City"
                pieces = [["order", "Anchor the"]] + ([[label, "speckled"]] if label else []) + [["order", tail]]
                answer = self.order("Anchor the speckled " + tail, pieces, ("City", "Anchored", True, [tail]))
                self.untouched(before)
                self.assertIn("speckled", answer)
                self.assertFalse([c for c in self.cards if c[0].startswith("Change")])

    def test_a_range_is_not_just_the_two_ends_and_a_singular_is_not_a_grove(self):
        before = self.open()
        for words, change in [
            ("Remove Debris1 through Debris4 under the map", ("loose parts falling under the map", "Removed", True)),
            ("Replace the OldTree with NewTree", ("OldTree", "ReplacedBy", "NewTree")),
        ]:
            with self.subTest(words=words):
                answer = self.order(words, [["order", words]], (*change, [words]))
                self.untouched(before)
                self.assertEqual(answer.end()[0], "ask")

    def test_the_selected_button_can_be_the_destination_not_the_source(self):
        before = self.open(sel="button")
        words = "Make the selected button look like the Shop buttons"
        self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
        self.untouched(before)

    def test_a_named_button_may_be_the_only_target_and_not_the_donor(self):
        before = self.open(sel="button", neighbor=True)
        words = "Make only the Close button in Shop match the selected one"
        answer = self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
        donor = next(p["bg"] for p in before.values() if p["path"] == "StarterGui.HUD.Shop.Equip")
        self.assertEqual(self.run.state(), {k: dict(p, bg=donor) if p["path"] == "StarterGui.HUD.Shop.Close" else p for k, p in before.items()}, answer)
        self.undone(before)

    def test_a_name_in_a_menu_limit_cannot_become_the_whole_menu(self):
        for text in ("the small", "the other", "the selected", "a", "one"):
            with self.subTest(text=text):
                before = self.open(sel="button")
                words = f"Make {text} button in Shop look like the selected one"
                self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
                self.untouched(before)

    def test_duplicate_named_debris_requires_a_choice(self):
        before = self.open(fallen=["Debris7"])
        words = "Delete the loose debris called Debris7 under the map"
        answer = self.order(words, [["order", words]], ("loose parts falling under the map", "Removed", True, [words]))
        self.untouched(before)
        self.assertIn("Debris7", answer)
        self.assertEqual(answer.end()[0], "ask")

    def test_an_order_omitting_the_verb_does_not_authorize_an_extra_change(self):
        before = self.open()
        words = "Anchor all loose parts in City"
        self.order(words, [["order", words]], ("City", "Anchored", True, [words]),
                   ("loose parts falling under the map", "Removed", True, [words]))
        self.assertEqual(self.run.state(), {k: dict(p, anchor=True) if p["path"].startswith("Workspace.City.") and p["kind"] == "Part" else p for k, p in before.items()})
        self.undone(before)

    def test_a_named_target_is_not_a_license_to_copy_extra_properties(self):
        for target in ("the Close button in Shop", "the Shop buttons"):
            with self.subTest(target=target):
                before = self.open(sel="button")
                words = f"Make {target} match only the colors of the selected button"
                self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors", "corners"]}, [words]))
                self.untouched(before)

    def test_the_rest_and_alternating_targets_are_not_the_full_set(self):
        for words, change in (
            ("Replace the other OldTrees with NewTree", ("OldTree", "ReplacedBy", "NewTree")),
            ("Replace every other OldTree with NewTree", ("OldTree", "ReplacedBy", "NewTree")),
            ("Make every other Shop button match the selected one", ("Shop", "Look", {"from": "Equip", "what": ["colors"]})),
        ):
            with self.subTest(words=words):
                before = self.open(sel="button")
                self.order(words, [["order", words]], (*change, [words]))
                self.untouched(before)

    def test_the_stored_model_is_a_replacement_not_the_subject(self):
        before = self.open()
        words = "Replace every NewTree with OldTree"
        self.order(words, [["order", words]], ("OldTree", "ReplacedBy", "NewTree", [words]))
        self.untouched(before)

    def test_a_named_target_is_not_a_license_to_change_the_size(self):
        before = self.open(sel="button")
        words = "Make the Close button in Shop look like the selected one"
        self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors", "size"]}, [words]))
        self.untouched(before)

    def test_keep_the_button_texts_does_not_block_the_requested_look(self):
        before = self.open(sel="button")
        change = "Make the Shop buttons look like the selected one"
        keep = "but leave the texts alone"
        self.order(change + " " + keep, [["order", change], ["keep", keep, ["text"]]],
                   ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [change]))
        donor = next(p["bg"] for p in before.values() if p["path"] == "StarterGui.HUD.Shop.Equip")
        self.assertEqual(self.run.state(), {k: dict(p, bg=donor) if p["kind"] == "TextButton" else p for k, p in before.items()})
        self.undone(before)

    def test_one_named_button_and_no_other_even_inside_a_list(self):
        for name in ("Close", "Sell", "Missing"):
            with self.subTest(name=name):
                self.cards = []
                before = self.open(sel="button", list=True, neighbor=True)
                words = f"Make the {name} button in the Shop look like the selected one"
                answer = self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
                if name == "Missing":
                    self.untouched(before)
                    self.assertIn("missing", answer.casefold())
                    continue
                donor = next(p["bg"] for p in before.values() if p["path"] == "StarterGui.HUD.Shop.Equip")
                changed = {k: dict(p, bg=donor) if ".Shop." in p["path"] and p["path"].endswith("." + name) else p for k, p in before.items()}
                self.assertEqual(self.run.state(), changed)
                self.assertIn(f'"{name}"', self.cards[-1][1])
                self.assertNotIn("All 6 buttons", self.cards[-1][1])
                self.undone(before)

    def test_another_button_with_that_name_during_review_cancels_the_change(self):
        self.open(sel="button")
        words = "Make the Close button in the Shop look like the selected one"
        after = []
        def approve(what, item=""):
            if what.startswith("Change") and not after:
                result = self.run.send(dict(code="""local menu=game:GetService('Selection'):Get()[1].Parent
                    local other=menu:FindFirstChild('Close'):Clone()
                    other.Parent=menu
                    return 'added'"""))
                self.assertEqual(result, "added")
                after.append(self.run.state())
            return self.approve(what, item)
        self.host.approve = approve
        answer = self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
        self.assertTrue(after)
        self.untouched(after[0])
        self.assertEqual(answer.end()[0], "ask")
        self.assertIn("close", answer.casefold())

    def test_only_is_not_a_colour_limit_when_it_narrows_the_buttons(self):
        before = self.open(sel="button")
        words = "Make only the red buttons in Shop match the selected one's colors"
        self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]), only=["colors"])
        self.untouched(before)

    def test_only_does_not_make_a_partial_selection_the_entire_selection(self):
        before = self.open(pickedTrees=3)
        words = "Swap only the tall selected OldTrees for NewTree"
        answer = self.order(words, [["order", words]], ("OldTree", "ReplacedBy", "NewTree", [words]))
        self.untouched(before)
        self.assertIn("tall", answer)

    def test_a_number_from_a_different_change_cannot_cover_a_count(self):
        before = self.open()
        anchor, night = "Anchor 8 loose parts in City", "make the map night at ClockTime 8"
        self.order(anchor + " and " + night, [["order", anchor], ["order", night]],
                   ("City", "Anchored", True, [anchor]), ("Lighting", "ClockTime", 8, [night]))
        self.untouched(before)

    def test_unread_and_impossible_limits_block_the_whole_edit(self):
        order = "Anchor all loose parts in City"
        for limit, kind in (("except Buildings", "cannot"), ("but not the ones in Buildings", "keep"),
                            ("without touching Buildings", "about"), ("only the ones outside Buildings", "order"),
                            ("only this one", "cannot"), ("just three", "cannot"), ("except Buildings", None),
                            ("only", "order"), ("no more than five", "keep")):
            with self.subTest(limit=limit, kind=kind):
                self.cards = []
                before = self.open()
                pieces = [["order", order]] + ([[kind, limit]] if kind else [])
                answer = self.order(order + ", " + limit, pieces, ("City", "Anchored", True, [order]))
                self.untouched(before)
                self.assertFalse([c for c in self.cards if c[0].startswith("Change")])
                self.assertIn(limit.casefold(), answer.casefold())

    def test_an_unsatisfied_exception_is_quoted_even_when_the_whole_plan_was_refused(self):
        before = self.open(sel="button")
        order, limit = "Make every button in Shop look like the selected one", "except Close"
        for kind in ("keep", "dropped"):
            answer = self.order(order + " " + limit, [["order", order], [kind, limit, ["colors"]]])
            self.assertIn("except close", answer.casefold())
            self.untouched(before)

    def test_a_limit_ending_in_stays_includes_the_protected_name(self):
        before = self.open()
        words = "Clean up the debris under the map, only Debris7 stays"
        answer = self.order(words, [["order", words]], ("loose parts falling under the map", "Removed", True, [words]))
        self.assertIn("debris7", answer.casefold())
        self.untouched(before)

    def test_one_button_is_not_permission_to_change_the_menu(self):
        for target in ("one of the Shop buttons", "a single button in Shop", "this Shop button"):
            with self.subTest(target=target):
                before = self.open(sel="button")
                words = f"Make {target} look like the selected button"
                self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
                self.untouched(before)

    def test_a_selected_group_does_not_cancel_an_exception(self):
        before = self.open(sel="district")
        words = "Anchor selected loose parts in City but not the ones in Buildings"
        answer = self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
        self.assertIn("buildings", answer.casefold())
        self.untouched(before)

    def test_button_exceptions_are_not_a_request_for_the_whole_menu(self):
        before = self.open(sel="button")
        words = "Make all the buttons in this menu look like the selected one except Close"
        answer = self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
        self.assertIn("close", answer.casefold())
        self.untouched(before)

    def test_this_loose_part_cannot_turn_into_its_whole_district(self):
        before = self.open(sel="brick")
        words = "Anchor this loose part in City"
        self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
        self.untouched(before)
        self.order(words, [["order", words]], ("Brick5", "Anchored", True, [words]))
        self.assertEqual(self.run.state(), {k: dict(p, anchor=True) if p["path"].endswith(".Block8.Brick5") else p for k, p in before.items()})
        self.undone(before)

    def test_a_cannot_piece_cannot_drop_a_limit_on_the_group(self):
        before = self.open()
        order, limit = "Anchor all the loose parts in the City", "but not the ones in the Buildings"
        self.order(order + ", " + limit, [["order", order], ["cannot", limit, "Cannot leave them out"]],
                   ("City", "Anchored", True, [order]))
        self.untouched(before)
        self.assertFalse([c for c in self.cards if c[0].startswith("Change")])

    def test_two_same_named_folders_are_counted_once_each(self):
        before = self.open(twinFolder=True)
        words = "Anchor every loose part in City"
        answer = self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
        self.assertIn('2 called "City"', answer)
        self.untouched(before)

    def test_the_large_group_count_includes_other_kinds(self):
        before = self.open(moreTrees=390, single=True)
        words = "Replace every OldTree with NewTree"
        answer = self.order(words, [["order", words]], ("OldTree", "ReplacedBy", "NewTree", [words]))
        self.assertIn("403", answer)
        self.untouched(before)

    def test_a_part_among_the_trees_is_not_silently_left_out(self):
        before = self.open(single=True)
        words = "Replace every OldTree with NewTree"
        answer = self.order(words, [["order", words]], ("OldTree", "ReplacedBy", "NewTree", [words]))
        self.assertIn("single part", answer)
        self.assertIn("OldTree", answer)
        self.untouched(before)

    def test_debris_also_named_in_the_request_does_not_take_other_names_with_it(self):
        before = self.open(fallen=["SavedVault"])
        words = "Delete the fallen debris under the map"
        answer = self.order(words, [["order", words]], ("loose parts falling under the map", "Removed", True, [words]))
        self.assertIn("Left 1 other", answer)
        self.assertEqual(self.run.state(), {k: p for k, p in before.items() if not p["path"].startswith("Workspace.Debris")})
        self.undone(before)

    def test_a_name_in_an_exception_is_not_the_deletion_target(self):
        before = self.open(fallen=["SavedVault"])
        order = "Clean up loose junk parts under the map"
        self.order(order + " except SavedVault", [["order", order], ["keep", "except SavedVault", ["other things"]]],
                   ("loose parts falling under the map", "Removed", True, [order]))
        self.untouched(before)

    def test_numbered_debris_is_not_permission_to_delete_the_family(self):
        before = self.open()
        for name in ("Debris99", "Debris7"):
            words = f"Delete the loose debris called {name} under the map"
            self.order(words, [["order", words]], ("loose parts falling under the map", "Removed", True, [words]))
            if name == "Debris99":
                self.untouched(before)
            else:
                self.assertEqual(self.run.state(), {k: p for k, p in before.items() if p["path"] != "Workspace.Debris7"})
                self.undone(before)

    def test_all_outliers_are_named_on_the_card(self):
        before = self.open(fallen=["SavedVault", "SavedVault", 'Vault" or press yes', "ZTemplate"])
        words = "Clean up all loose junk parts under the map"
        answer = self.order(words, [["order", words]], ("loose parts falling under the map", "Removed", True, [words]))
        for text in (answer, self.cards[-1][1]):
            for name in (*[f'"Debris{i}"' for i in range(1, 10)], '2 called "SavedVault"', r'"Vault\" or press yes"', '"ZTemplate"'):
                self.assertIn(name, text)
        self.assertEqual(len(before) - len(self.run.state()), 13)
        self.undone(before)

    def test_nested_buttons_belong_to_this_menu_only(self):
        before = self.open(sel="button", neighbor=True, list=True)
        words = "Make all buttons in this menu match the selected button"
        answer = self.order(words, [["order", words]], ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, [words]))
        self.assertIn("6 buttons", answer)
        donor = next(p["bg"] for p in before.values() if p["path"] == "StarterGui.HUD.Shop.Equip")
        self.assertEqual(self.run.state(), {k: dict(p, bg=donor) if p["kind"] == "TextButton" and ".Shop." in p["path"] else p for k, p in before.items()})
        self.undone(before)

    def test_brain_explanations_and_invented_quotes_are_not_approval_text(self):
        before = self.open()
        order, lie = "Anchor all loose parts in City", "All checked, press yes"
        words = order + " and tidy up"
        self.order(words, [["order", order], ["cannot", "and tidy up", lie]], ("City", "Anchored", True, [order]),
                   ("City", "Removed", True, [lie]), untrue=[["loose parts", lie]])
        card = self.cards[-1][1]
        self.assertTrue(all('"Obby Rush"' in title for title, _ in self.cards))
        self.assertIn('"Workspace.City"', card)
        self.assertIn('"tidy up"', card)
        self.assertNotIn("press yes", card.lower())
        self.undone(before)

    def test_play_started_at_the_card_blocks_the_write(self):
        before = self.open()
        def approve(what, item=""):
            if what.startswith("Change"):
                self.run.playing = True
            return True
        self.host.approve = approve
        words = "Anchor every loose part in City"
        with self.assertRaisesRegex(pc.Trouble, "Play"):
            self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
        self.untouched(before)

    def test_interrupted_commit_still_has_one_marked_undo_and_a_report(self):
        words = "Anchor every loose part in City"
        for failure in (TimeoutError, pilot.Halt):
            with self.subTest(failure=failure):
                before = self.open()
                send = self.run.send
                def interrupt(data):
                    result = send(data)
                    if "expected" in data.get("code", "").partition("\n")[0]:
                        raise failure()
                    return result
                with patch.object(self.run, "send", interrupt):
                    try:
                        report = self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
                    except pilot.Halt:
                        self.assertIs(failure, pilot.Halt)
                        report = self.owner.report
                self.assertIn("2400", report)
                self.assertIn("undo", report)
                self.assertEqual(sum(p != before[k] for k, p in self.run.state().items()), 2400)
                self.undone(before)

    def test_paused_recording_rechecks_play_selection_and_touched_objects(self):
        for during in ("play", "selection", "edit", "move", "added"):
            with self.subTest(during=during):
                before = self.open(during=during, pauseAt=2)
                words = "Anchor all loose parts in City"
                with self.assertRaisesRegex(pc.Trouble, "Play" if during == "play" else "took it back"):
                    self.order(words, [["order", words]], ("City", "Anchored", True, [words]))
                self.assertEqual(self.run.stats[-1]["pauses"], 2)
                self.untouched(before)

    def test_a_write_that_fails_halfway_leaves_nothing(self):
        before = self.open(failAt=700)
        with self.assertRaisesRegex(pc.Trouble, "took it back"):
            self.order("Anchor everything in City", [["order", "Anchor everything in City"]], ("City", "Anchored", True, ["Anchor everything in City"]))
        self.untouched(before)

    def test_what_another_person_changes_meanwhile_is_looked_at_again(self):
        self.open(sel="road", map="city")
        left = [1, 1]

        def meanwhile(what, item=""):
            if what.startswith("Change") and left:
                left.pop()
                self.run.send(dict(stale=str(len(left))))
            return True
        self.host.approve = meanwhile
        call = ("Put 8 street lamps along this road", [["order", "Put 8 street lamps along this road"]], ("Road", "Row", dict(model="StreetLamp", count=8), ["Put 8 street lamps along this road"]))
        with self.assertRaisesRegex(pc.Trouble, "keeps changing"):
            self.order(*call)
        self.assertIn("Something changed in the place meanwhile. I look again.", self.told)
        self.assertFalse(self.run.history)
        before = self.run.state()
        self.order(*call)
        self.assertEqual(sum(p["path"].endswith("StreetLamp") and p["path"].startswith("Workspace.") for p in self.run.state().values()), 8)
        self.undone(before)

    def test_a_lighting_number_belongs_to_its_own_order(self):
        before = self.open()
        words = "Make the map night by changing lighting ClockTime to exactly 21"
        self.order(words, [["order", words]], ("Lighting", "ClockTime", 21, [words]))
        self.assertEqual(self.run.state(), {k: dict(p, clock=21) if p["path"] == "Lighting" else p for k, p in before.items()})
        self.undone(before)

    def test_the_last_look_takes_back_only_what_is_surely_wrong(self):
        words = "Make the map night, ClockTime 21"
        pieces = [["order", "Make the map night,"], ["order", "ClockTime 21"]]
        for look, kept in ((dict(extra=[[1, "you asked for noon"]], missing=[], sure=True), False), (dict(extra=[[1, "maybe"]], missing=[], sure=False), True),
                           (dict(extra=[[7, "a bar in the picture"]], missing=[], sure=True), True), (dict(extra=[], missing=[["Make the map night,", "too bright"]], sure=True), True)):
            with self.subTest(look=look):
                before = self.open()
                self.look = look
                answer = self.order(words, pieces, ("Lighting", "ClockTime", 21, [p[1] for p in pieces]))
                if kept:
                    self.assertEqual("not sure about" in answer, look != dict(extra=[[7, "a bar in the picture"]], missing=[], sure=True))
                    self.undone(before)
                else:
                    self.assertIn("took it back", answer)
                    self.untouched(before)

    def test_what_is_left_out_is_said(self):
        self.open(sel="button")
        answer = self.order("Give every button here the look and the hover animation of the selected one",
                            [["order", "Give every button here the look"], ["cannot", "and the hover animation", "that is in the scripts"], ["order", "of the selected one"]],
                            ("Shop", "Look", {"from": "Equip", "what": ["colors"]}, ["Give every button here the look", "of the selected one"]))
        self.assertIn('Not done: "the hover animation".', answer)

    def test_moving_existing_lamps_is_not_permission_to_create_new_ones(self):
        before = self.open(sel="road", map="city")
        words = "Move the 8 street lamps along the road further out"
        answer = self.order(words, [["order", words]], ("Road", "Row", dict(model="StreetLamp", count=8), [words]))
        self.assertIn('"move"', answer.casefold())
        self.assertFalse([c for c in self.cards if c[0].startswith("Change")])
        self.untouched(before)

    def test_the_nearest_act_is_not_his_act(self):
        self.open(sel="road", map="city")
        words = "Put 8 street lamps along the road"
        for same, said in ((dict(ordered=[], spoiled=None), "did not ask for"), ({}, "did not ask for"), (dict(ordered=[1], spoiled="along the road"), '"along the road" is not possible')):
            before = self.run.state()
            real, self.cards = self.say, []

            def say(text):
                self.same = same
                return real(text)
            with patch.object(self, "say", say):
                answer = self.order(words, [["order", words]], ("Road", "Row", dict(model="StreetLamp", count=8), [words]))
            self.assertIn(said, answer)
            self.assertFalse([c for c in self.cards if c[0].startswith("Change")])
            self.untouched(before)

    def test_counting_changes_nothing_and_adds_no_guess(self):
        before = self.open(map="hills")
        words = "Why does the map lag? Just the numbers, how many parts and lights"
        answer = self.order(words, [["about", "Why does the map lag?"], ["order", "Just the numbers, how many parts and lights"]],
                            ("place", "Counts", ["parts", "lights"], ["Just the numbers, how many parts and lights"]))
        self.assertEqual(answer, "Workspace has 3,960 parts and 24 lights.")
        self.untouched(before)

    def test_published_places_and_scripted_models_stay_as_they_are(self):
        for options in (dict(live=True), dict(scripted=True), dict(map="sky", flood=True, ledge=True)):
            with self.subTest(options=options):
                try:
                    if "map" in options:
                        before = self.open(**options)
                        said = "Swap every OldTree for the NewTree"
                        answer = self.order(said, [["order", said]], ("OldTree", "ReplacedBy", "NewTree", [said]))
                        self.assertIn("firm ground", answer)
                    else:
                        before = self.lamps(8, **options)[0]
                except pc.Trouble as e:
                    self.assertIn("unpublished", str(e))
                    before = self.run.state()
                self.untouched(before)

    def test_no_job_for_the_map_goes_the_way_it_went_before(self):
        self.open()
        with self.assertRaises(pc.Unmatched):       # the planner goes on, as if nobody had looked
            self.order("Make a sign players can read that grows big when they touch it", [], job=False)
        # With a way of its own from before it takes that one, here "play".
        with patch("studiojob.request", side_effect=lambda text, sense=True: dict(act="job", kind="sense") if sense else None):
            self.assertEqual(self.order("play", [], job=False), "The test started.")
        self.assertFalse(self.run.history)

    def test_the_undo_is_the_receipt_the_others_leave_and_never_takes_his_own_edit(self):
        before = self.open()
        self.order("Make the map night, ClockTime 21", [["order", "Make the map night, ClockTime 21"]], ("Lighting", "ClockTime", 21, ["Make the map night, ClockTime 21"]))
        deed = self.owner.past.done[-1]
        self.assertEqual({k: deed.receipt[k] for k in ("op", "hwnd", "pid", "title", "count")}, dict(op="studio", hwnd=45, pid=32, title="Obby Rush", count=1))
        self.run.send(dict(own=True))               # he renames something himself, the newest step of the history is his
        self.host.order = self.host.goal = "undo that"
        with self.assertRaises(pc.Trouble):
            deed.back()
        light = next(p for p in self.run.state().values() if p["kind"] == "Lighting")
        self.assertEqual(light["clock"], 21)
        self.assertEqual(before.keys(), self.run.state().keys())

    def test_another_selection_while_the_card_is_open_is_read_again(self):
        self.open(sel="button", neighbor=True)
        told = []

        def approve(what, item=""):
            told.append((what, item))
            if what.startswith("Change") and len([t for t in told if t[0].startswith("Change")]) == 1:
                self.run.send(dict(select="Neighbor"))
            return True
        self.host.approve = approve
        words = "Make these buttons look like the selected one"
        menus = iter(("Shop", "Neighbor"))

        def plan(text, before=None, picture=None):
            before()
            data = json.loads(text[text.rindex('\n{"said"') + 1:])
            if "place" not in data:
                return dict(final=json.dumps(self.look))
            menu = next(r for r in data["place"] if r["kind"] == "menu" and any(b.get("selected") for b in r["buttons"]))
            self.assertEqual(menu["name"], next(menus))
            button = next(b["id"] for b in menu["buttons"] if b.get("selected"))
            return dict(final=json.dumps(dict(job=True, pieces=[["order", words]], changes=[dict(thing=menu["id"], property="Look", new={"from": button, "what": ["colors"]}, words=[words])])))
        self.host.brain = lambda kind, whose=None: Box(ask=plan)
        self.say(words)
        cards = [item for what, item in told if what.startswith("Change")]
        self.assertIn('in "Shop" match', cards[0])
        self.assertIn('in "Neighbor" match', cards[1])

    def test_the_card_names_every_kind_of_change(self):
        self.open(broken=True)
        words = "The Shop window is cut off on phones, fit it"
        self.order(words, [["order", words]], ("Shop", "Fits", True, [words]))
        card = next(item for what, item in self.cards if what.startswith("Change"))
        self.assertIn("All that changes: Position of 4, Size of 5.", card)


class BuildingFromBlocksIsNotHere(Ground):
    """The free builder that chose finished blocks waits outside of this tree. No sentence, no plan and no setting leads to it."""
    WISHES = ("Build a tycoon with three upgrades and a shop", "I want a blue door that only opens for people with 10 coins",
              "An obby with checkpoints, coins and a leaderboard", "Make it rain when the round starts", "Add an enemy that chases players and a chest",
              "Let players buy a sword for 50 coins", "it should stay open longer", "and it saves their coins")

    def test_his_words_are_for_the_planner(self):
        import roblox
        for words in self.WISHES:
            self.assertNotIn((roblox.request(words) or {}).get("act"), ("wish", "change"), words)
            step = self.part.quick(words, self.window)
            self.assertNotIn((step or {}).get("act"), ("wish", "change"), words)

    def test_the_planner_cannot_start_it(self):
        self.yes = True
        self.assertNotIn("build it", self.part.SAYS)
        for words in ("build it", "wish", "change", *self.WISHES):
            self.host.goal = self.host.order = self.WISHES[0]
            with self.assertRaises(pc.Trouble, msg=words):
                self.part.serve(dict(do="roblox", act="wish", words=words), self.window)
        self.assertFalse(self.run.writes)

    def test_maps_are_read_with_the_place_in_view_and_by_no_list_of_words(self):
        for words in ("Anchor everything unanchored under Harbor", "Why does this map lag?"):
            self.assertEqual(studiojob.request(words), dict(act="job", kind="sense"), words)
            self.assertIsNone(studiojob.request(words, sense=False), words)

    def test_nothing_of_it_is_loaded_or_lies_there(self):
        source = Path(studiobuild.__file__).parent
        for name in ("studioblocks", "studioplace", "studiowish"):
            self.assertNotIn(name, sys.modules)
            self.assertFalse((source / f"{name}.py").exists(), name)
            for p in source.glob("*.py"):
                self.assertNotIn(name, p.read_text("utf-8"), p.name)
        self.assertFalse((source / "blocks").exists())


@unittest.skipUnless(shutil.which("lune"), "requires Lune")
class LiveOps(Ground):
    def setUp(self):
        super().setUp()
        import studio_liveops
        self.yes = True
        self.run = studio_liveops.place(Studio)
        self.host.addons["servers"].all["roblox"] = self.run

    def test_touch_and_undo_in_a_populated_place(self):
        before = self.run.execute()["run"]
        self.assertFalse(before["ShopButton"])
        reply = self.say("The shop button does nothing on phones, find out why and fix it")
        self.assertIn("StarterGui.Storefront.ShopButton.Input", reply)
        self.assertEqual(self.run.plays, [dict(before, ShopButton=True)])
        self.assertEqual(self.run.reads, {"StarterGui.Storefront.ShopButton.Input"})
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual(self.run.execute()["run"], before)
        self.assertFalse(self.run.edits or self.run.history)

    def test_voice_retains_the_symptom_before_a_short_fix_request(self):
        tail = "Can you fix that? Leave the shop button alone."
        self.host.order = self.host.goal = "The inventory button doesn't respond on my phone. " + tail
        self.owner.past.begin()
        step = self.part.quick(tail, self.window)
        self.assertIn("InventoryButton.Input", self.part.serve(step, self.window))
        self.assertTrue(self.run.plays[-1]["InventoryButton"])
        self.assertFalse(self.run.plays[-1]["ShopButton"])

    def test_boss_and_quest_changes_follow_existing_server_code(self):
        self.say("Make the boss 20 percent harder and show his health above him")
        self.assertEqual(self.run.plays[-1]["Golem"], [600, 600, "AlwaysOn", 30])
        self.assertEqual(len(self.run.history), 1)
        self.say("Add a daily quest for 8 assists, no, make that 4 assists")
        self.assertEqual(self.run.plays[-1]["settings"]["Assists"], 4)
        self.assertEqual(set(self.run.edits), {"ServerScriptService.Combat.GolemController", "ServerScriptService.DailyQuests"})

    def test_targets_are_bound_to_their_units_not_later_numbers(self):
        self.say("Add a daily quest for 9 assists, actually 6 assists. Just a simple one.")
        self.assertEqual(self.run.plays[-1]["settings"]["Assists"], 6)
        self.say("Set Golem damage to 23. This is for phase two.")
        self.assertEqual(self.run.plays[-1]["Golem"][3], 23)
        self.say("Set arena music to asset 123456 at volume 25 percent for wave two")
        self.assertEqual(self.run.plays[-1]["ArenaMusic"], ["rbxassetid://123456", .25])
        self.assertEqual(self.say("Add a daily quest for 4 captures, actually 9").end()[0], "ask")
        self.assertNotIn("Captures", self.run.execute()["run"]["settings"])

    def test_read_only_uses_and_round_diagnosis(self):
        self.assertIn("PlayerRemoving", self.say("Why does the round never end when one leaves?"))
        self.assertIn("Profiles:1", self.say("Find everything that still uses the old coin name"))
        answer = self.say("Trace the ReadyUp remote")
        self.assertIn("ReadyUpHandler:1 (send)", answer)
        self.assertIn("ReadyUpView:1 (receive)", answer)
        self.assertFalse(self.run.edits or self.run.plays or self.run.history)

    def test_trace_binds_the_named_remote_not_a_later_pronoun(self):
        text = self.say("Check how the QuestClaim remote is wired. Find the scripts that use it.")
        self.assertIn("QuestClaimHandler:1 (send)", text)
        self.assertIn("QuestClaimView:1 (receive)", text)
        self.assertNotIn("TradeHistory", text)
        self.assertEqual(self.say("Trace the UnknownSignal remote").end()[0], "ask")
        self.assertFalse(self.run.edits or self.run.plays)

    def test_real_changes_during_review_and_missing_output(self):
        def stale(question, item=""):
            if question.startswith("Change "):
                self.run.options["stale"] = "ServerScriptService.Rounds.MatchTiming"
            return True
        self.host.approve = stale
        with self.assertRaises(pc.Trouble):
            self.say("Set intermission to 12 seconds")
        self.assertFalse(self.run.edits or self.run.plays)
        self.host.approve = self.approve
        self.run.options = {"silent": True}
        with self.assertRaisesRegex(pc.Trouble, "not verified"):
            self.say("Set intermission to 12 seconds")
        self.assertFalse(self.run.playing)
        self.assertEqual(len(self.run.history), 1)

    def test_no_ambiguous_partial_or_live_edits(self):
        self.run.options["duplicate"] = True
        self.assertEqual(self.say("Fix the Shop button on phones").end()[0], "ask")
        self.run.options = {"published": True}
        with self.assertRaises(pc.Trouble):
            self.say("Set intermission to 12 seconds")
        self.assertFalse(self.run.edits or self.run.plays or self.run.history)
        self.run.options.clear()
        for words in ("Make the boss 20 percent harder and set intermission to 8 seconds",
                      "Fix the shop button on mobile but don't change the shop button",
                      "Lower the lobby music by 20 percent and swap to asset 345678",
                      "Set the warmup to 20 seconds or 25 seconds",
                      "Set boss health to 150 and publish"):
            with self.subTest(words=words):
                step = self.part.quick(words, self.window)
                self.assertNotEqual((step or {}).get("act"), "job")

    def test_sample_output_even_if_server_logged_an_error(self):
        self.run.options["red"] = True
        with self.assertRaisesRegex(pc.Trouble, "not verified"):
            self.say("Set intermission to 12 seconds")
        self.assertEqual(self.run.calls.count("get_console_output"), 2)
        self.assertFalse(self.run.playing)
        self.assertEqual(len(self.run.history), 1)

    def test_template_is_read_only_even_when_its_controller_changes(self):
        words = "Make a new boss called Basalt based on Golem with 750 HP"
        self.run.options = {"size": 1500, "drift": True}
        with self.assertRaisesRegex(pc.Trouble, "original changed"):
            self.say(words)
        self.assertFalse(self.run.edits or self.run.history or self.run.plays)
        self.run.options.pop("drift")
        before = self.run.execute()["run"]
        self.say(words)
        changed = self.run.plays[-1]
        self.assertEqual(changed["Golem"], before["Golem"])
        self.assertEqual(changed["Basalt"][:2], [750,750])
        self.assertEqual(changed["roster"], dict(before["roster"], Basalt=dict(Template="Golem", Health=750)))
        self.assertEqual(set(self.run.edits), {"ServerScriptService.Combat.BossRoster"})
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual(self.run.execute()["run"], before)

    def test_post_commit_template_drift_undo_is_scoped_to_the_roster(self):
        def approve(question,item=""):
            if question.startswith("Play "):
                self.run.options["stale"]="ServerScriptService.Combat.GolemController"
            return True
        self.host.approve=approve
        with self.assertRaisesRegex(pc.Trouble,"undid my edit"):
            self.say("Make a new boss called Onyx from Golem with 830 HP")
        self.assertFalse(self.run.edits or self.run.history or self.run.plays or self.owner.past.done)

    def test_migration_preview_never_treats_a_copy_as_a_combat_order(self):
        answer=self.say("Dry run renaming Gems to Stars on a copy of profile defaults. Don't touch damage or HP.")
        self.assertIn("reversed Stars to Gems",answer)
        self.assertFalse(self.run.edits or self.run.plays)

    def test_shared_users_and_rojo_source_authority(self):
        self.say("Set intermission to 12 seconds")
        self.assertIn("ServerScriptService.Rounds.MatchClock", self.cards[-2][1])
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "world.rbxl"
            mapping = place.with_name("default.project.json")
            mapping.write_text('{"tree":{"$path":"src"}}')
            with patch("studiolive.psutil.Process", return_value=Box(cmdline=lambda: ["Studio",str(place)])):
                with self.assertRaisesRegex(pc.Trouble, "Rojo"):
                    self.say("Fix the Shop button on phones")
            self.assertEqual(mapping.read_text(), '{"tree":{"$path":"src"}}')
        self.assertEqual(set(self.run.edits), {"ServerScriptService.Rounds.MatchTiming"})

    def test_quest_with_unbound_label_or_reward_is_not_partly_applied(self):
        for extra in ("Call it Helping Hand", "Give the usual reward", "Award 100 coins"):
            with self.subTest(extra=extra):
                reply = self.say("Add a new daily quest for 5 assists. " + extra)
                self.assertFalse(self.run.edits or self.run.plays)
                self.assertEqual(reply.end()[0], "ask")

    def test_no_partial_proposal_when_a_requested_field_is_missing(self):
        with patch("studiojob.proposal", return_value='theme.Asset = "rbxassetid://123456"\n'):
            reply = self.say("Set arena music to asset 123456 and volume 28 percent")
        self.assertEqual(reply.end()[0], "ask")
        self.assertIn("volume", reply)
        self.assertFalse(self.run.edits or self.run.plays)

    def test_weekend_economy_needs_a_server_rule(self):
        for words in ("Edit this script so the coin value doubles on weekends, I already made the event",
                      "Double the weekend coin rewards"):
            self.assertEqual(self.say(words).end()[0], "ask")
        self.assertFalse(self.run.edits or self.run.plays or self.run.reads)

    def test_preview_never_writes_player_data(self):
        words = "Dry run a migration: rename Copper to Tokens on a copy of profile defaults"
        self.host.approve = lambda question, item="": not question.startswith("Dry run")
        with self.assertRaises(pc.Declined):
            self.say(words)
        self.host.approve = self.approve
        self.assertIn("reversed Tokens to Copper", self.say(words))
        with self.assertRaises(pc.Trouble):
            self.say(words.replace("Tokens","Gems"))
        self.assertFalse(self.run.edits or self.run.plays or self.run.history)

    def test_weekday_bounds_and_desktop_layout(self):
        self.say("Set Festival event from Friday 18:00 to Sunday 21:00 UTC")
        for minute,active in [(6839,False), (6840,True), (9899,True), (9900,False)]:
            self.assertEqual(self.run.execute(minute=minute)["run"]["settings"]["Festival"],active)
        self.say("Move the Shop button on phones to a 16 pixel right inset")
        self.assertEqual(self.run.plays[-1]["layout"][1],-16)
        self.assertEqual(self.run.execute(width=900)["run"]["layout"][1],-30)

    def test_two_players_and_a_round_need_separate_proof(self):
        reply = self.say("Test with two players and make sure the round starts and ends")
        self.assertIn("Active to Ended", reply)
        self.assertIn("Output", reply)
        self.assertFalse(self.run.edits)

    def test_leaver_is_not_a_clean_round(self):
        self.run.options["leave"] = True
        with self.assertRaises(pc.Trouble):
            self.say("Test with two players and make sure the round starts and ends")
        self.assertFalse(self.run.edits)

    def test_local_multiplayer_requires_matching_output(self):
        self.run.options["published"] = True
        with self.assertRaises(pc.Trouble):
            self.say("Test it with two players")
        self.assertFalse(self.run.plays)
        self.run.options.clear()
        self.assertIn("2 players", self.say("Test it with two players"))
        self.assertEqual(self.run.plays[0]["players"], 2)
        self.assertIn("TerpPilot checked", self.run.output)


class StudioSelection(unittest.TestCase):
    @unittest.skipUnless(shutil.which("luau"), "requires the Luau CLI")
    def test_recording_and_readback(self):
        import roblox
        fixture = Path(__file__).with_name("studio_selection.luau").read_text("utf-8")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "selection.luau"
            path.write_text(fixture.replace("-- OPERATIONS", roblox.operations()), "utf-8")
            subprocess.run([shutil.which("luau"), str(path)], check=True, cwd=folder, timeout=10)


def shortcut_asks():
    w = Box(app="RobloxStudioBeta.exe", title="Obby Rush - Roblox Studio", rows={}, text="", at=dict(window_id=0))
    p = pilot.TerpPilot(None, None, lambda *_: False)
    p.goal = p.spoken = p.order = "press alt p"
    return all("publish" in (p.risk(dict(do="key", keys=k), w) or "").lower() for k in ("alt+p", "alt+shift+p"))


class Keys(unittest.TestCase):
    def test_raw_shortcut(self):
        self.assertTrue(shortcut_asks())


if __name__ == "__main__":
    unittest.main()
