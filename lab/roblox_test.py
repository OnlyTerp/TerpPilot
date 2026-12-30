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
import studioblocks
import studioplace
import studiowish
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
        for words in ("don't build an obby", "describe how to make a coin pickup", "find a button door", "make a shop pad with Robux purchases",
                      "set a timer for ten minutes", "make a note that the shop is broken", "add this to my calendar", "how do I make a door", "write an email to Tom"):
            self.assertIsNone(self.part.quick(words, self.window), words)

    def test_a_wish_it_does_not_cover_is_not_half_built(self):
        for words in ("Build an obby with a spinning saw", "Build an obby and put a dragon on it", "Build an obby with twelve jumps",
                      "Build an obby with moving platforms", "Build an obby with two checkpoints", "Add three coins", "Build a door with a button that needs a key",
                      "Make a round timer of two minutes", "Build a shop pad that sells swords", "Build an NPC that walks a path and sells potions"):
            self.assertEqual(self.part.quick(words, self.window)["act"], "wish", words)       # not the ready course: all of it is built anew
            self.assertTrue(self.part.whole(words, self.window), words)                         # and nobody splits it at "and"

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
        self.part.built = studiobuild.Build("studio-1", "test", studiobuild.Plan(), "checked")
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

    def test_map_changes_require_direct_review(self):
        words = "Anchor everything unanchored under Harbor"
        self.host.order = self.host.goal = words
        for step in (dict(do="roblox", words=words), dict(do="roblox", words="build it")):
            with self.assertRaises(pc.Trouble):
                self.part.serve(step, self.window)
        self.assertFalse(self.run.calls or self.cards)
        self.yes = True
        with patch("studioplace.studio", return_value=json.dumps(dict(note="Anchor 75 in Workspace.Harbor", bound="binding"))) as call:
            self.host.approve = lambda question, item="": not question.startswith("Change the map")
            with self.assertRaises(pc.Declined):
                self.say(words)
            self.assertEqual(call.call_count, 1)
            self.assertNotIn("expected", call.call_args.args[2])
        for text in ("What happens if I anchor all unanchored parts in Harbor?",
                     "Don't anchor every loose part in Harbor", "Only preview a night version of the map",
                     "Buy a tree from the Creator Store", "Put ten or twenty lamps on this road",
                     "Anchor all loose parts in Harbor except the ferry"):
            with self.subTest(text=text):
                self.assertEqual(self.say(text).end()[0], "ask")
        self.assertFalse(self.run.writes or self.keys)

    def test_unconnected_studio_leaves_the_planner_a_turn(self):
        self.host.addons.pop("servers")
        for words in ("Add a timer to the lobby", "Open the Output panel", "Make these neon",
                      "Insert a RemoteEvent named Moves in ReplicatedStorage"):
            self.assertFalse(self.part.whole(words, self.window))
            self.assertIsNone(self.part.quick(words, self.window))
        self.assertEqual(self.part.quick("Publish this place", self.window)["act"], "publish")
        self.window.rows = {2: dict(role="Button", label="Output", selected=False)}
        self.assertEqual(self.part.quick("Open the Output panel", self.window)["act"], "panel")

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
    def open(self, **options):
        import studio_map
        self.yes = True
        self.run = studio_map.place(Studio, **options)
        self.addCleanup(self.run.close)
        self.host.addons["servers"].all["roblox"] = self.run
        return self.run.state()

    def reverse(self, before):
        self.assertEqual(len(self.run.history), 1)
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual(self.run.state(), before)
        self.assertFalse(self.run.history)

    def check_walk(self, before, both=False):
        import studio_map
        self.assertEqual(studio_map.placement_faults(before, self.run.state(), both=both), [])

    def test_keep_tree_feet_and_heading_not_an_arbitrary_pivot(self):
        for terrain in ("hills", "sky"):
            with self.subTest(terrain=terrain):
                before = self.open(map=terrain)
                self.say("Replace all OldTree with NewTree. Keep their positions and facing.")
                after = self.run.state()
                def feet(state, name):
                    return sorted((*(round(c, 3) for c in p["at"]), round(p["dir"][2]))
                                  for p in state.values() if p["path"] == "Workspace.Grove."+name+".Stem")
                old = feet(before, "OldTree")
                self.assertEqual(feet(after, "NewTree"), [(x,y+1,z,d) for x,y,z,d in old])
                self.assertFalse(feet(after, "OldTree"))
                for k, p in before.items():
                    if not p["path"].startswith("Workspace.Grove.OldTree"):
                        self.assertEqual(p, after[k])
                self.reverse(before)

    def test_no_guessing_at_ambiguous_sites_or_freezing_mechanisms(self):
        trees = "Replace all OldTree with NewTree at the same positions"
        lamps = "Place six street lamps along this road"
        guide = "Lead players from spawn to the arena"
        # The larger crown in the city would leave only 3.75 studs by a crossing.
        for options, text in ((dict(map="city"), trees), (dict(map="hills", flood=True), trees),
                              (dict(map="sky", ledge=True), trees),
                              (dict(map="hills"), "Replace all OldTree with NewTree and keep the same pivot"),
                              (dict(map="sky"), "Anchor everything unanchored under Lifts"),
                              (dict(map="city", twins=True), "Anchor everything in City"),
                              (dict(map="hills", sel="road"), lamps),
                              (dict(map="city", sel="road"), lamps),
                              (dict(map="sky", sel="road"), lamps),
                              (dict(map="sky"), guide), (dict(map="hills"), guide)):
            with self.subTest(options=options, text=text):
                before = self.open(**options)
                self.assertEqual(self.say(text).end()[0], "ask")
                self.assertFalse(self.run.history)
                self.assertEqual(before, self.run.state())

    def test_city_sign_text_and_actual_lights(self):
        before = self.open(map="city")
        self.assertIn("24 lights", self.say("Why is the map laggy? Check parts, lights and scripts"))
        self.assertEqual(before, self.run.state())
        reply = self.say("Make the Lobby sign bigger from spawn but don't touch the wording")
        after = self.run.state()
        for k, p in before.items():
            if p["kind"] == "TextLabel":
                self.assertEqual(after[k]["text"], "Lobby")
                self.assertTrue(after[k]["scaled"])
            elif p["path"] == "Workspace.LobbySign":
                self.assertGreater(after[k]["size"][0], p["size"][0], reply)
                self.assertAlmostEqual(after[k]["at"][1]-after[k]["size"][1]/2, 5.5, places=4)
            else:
                self.assertEqual(after[k], p)
        self.reverse(before)

    def test_lamp_final_count_is_not_a_target_correction(self):
        before = self.open(sel="road")
        self.say("I was going to say twenty lamps along the selected road, but actually make it exactly sixteen")
        self.assertEqual(sum(p["path"] == "Workspace.StreetLamp" for p in self.run.state().values()), 16)
        self.reverse(before)

    def test_corrected_grounded_count_and_one_undo(self):
        before = self.open(sel="road")
        answer = self.say("Place eight street lamps, actually twelve total, from one end of this road to the other")
        state = self.run.state()
        lamps = [row for row in state.values() if row["path"] == "Workspace.StreetLamp"]
        self.assertEqual(len(lamps), 12)
        self.assertEqual(len(set(x["at"][2] for x in lamps)), 12)
        self.check_walk(before)
        self.assertGreaterEqual(self.run.stats[-1]["rays"], 12)
        self.assertEqual({k: state[k] for k in before}, before)
        self.assertIn("12", answer)
        self.reverse(before)

    def test_both_sides_must_be_explicit_and_total_must_be_even(self):
        before = self.open(sel="road")
        self.assertEqual(self.say("Put eleven street lamps total along both sides of this road").end()[0], "ask")
        self.assertEqual(before, self.run.state())
        self.say("Put twelve street lamps total along both sides of this road")
        lamps = [o for o in self.run.state().values() if o["path"] == "Workspace.StreetLamp"]
        self.assertEqual(sum(o["at"][0] > 0 for o in lamps), 6)
        self.assertEqual(sum(o["at"][0] < 0 for o in lamps), 6)
        self.check_walk(before, both=True)
        self.reverse(before)

    def test_sides_only_when_the_total_agrees(self):
        before = self.open(sel="road")
        text = "Put twelve street lamps total along this road, six on the left side and six on the right side"
        self.assertEqual(self.say(text.replace("twelve", "ten")).end()[0], "ask")
        self.assertEqual(before, self.run.state())
        self.say(text)
        lamps = [p for p in self.run.state().values() if p["path"] == "Workspace.StreetLamp"]
        self.assertEqual(len(lamps), 12)
        self.check_walk(before, both=True)
        self.reverse(before)

    def test_clear_verge_or_no_write(self):
        for obstacle in ("FrontDoor", "GardenPath", "SideSpawn", "ShopSign", "gap"):
            with self.subTest(obstacle=obstacle):
                before = self.open(sel="road", obstacle=obstacle)
                self.say("Put six street lamps along this road")
                lamps = [p for p in self.run.state().values() if p["path"] == "Workspace.StreetLamp"]
                self.assertEqual(len(lamps), 6)
                self.assertTrue(all(p["at"][0] < -7 for p in lamps))
                self.check_walk(before)
                self.reverse(before)

    def test_twenty_grounded_lamps_with_room_to_walk_between_them(self):
        before = self.open(sel="road")
        self.say("Put twenty street lamps along this road")
        lamps = [p for p in self.run.state().values() if p["path"] == "Workspace.StreetLamp"]
        self.assertEqual(len(lamps), 20)
        self.check_walk(before)
        self.reverse(before)

    def test_walk_judge_rejects_a_canyon_too_narrow_for_a_player(self):
        import studio_map
        before = self.open()
        after = dict(before)
        for side in (-1, 1):
            after[str(side)] = dict(path="Workspace.Wall", kind="Part", solid=True, size=[124, 8, 1],
                                    at=[63.5*side, 3, 30], dir=[0, 0, -1])
        self.assertIn("no walk to Workspace.Arena", studio_map.placement_faults(before, after))

    def test_no_walkable_guide_through_barrier_between_arrows(self):
        before = self.open(crossing=True)
        self.assertEqual(self.say("Lead players from spawn to the arena").end()[0], "ask")
        self.assertEqual(before, self.run.state())

    def test_no_substituting_the_donor_after_review(self):
        before = self.open(sel="road")
        def stale(question, item=""):
            if question.startswith("Change the map"):
                self.run.send(dict(stale=True))
            return True
        self.host.approve = stale
        with self.assertRaises(pc.Trouble):
            self.say("Line the selected road with ten street lamps")
        self.assertFalse(self.run.history)
        self.assertEqual(len(before), len(self.run.state()))
        self.assertFalse(any(o["path"] == "Workspace.StreetLamp" for o in self.run.state().values()))

    def test_idle_or_blocked_means_no_write(self):
        for option in ("duplicate", "scripted", "block", "live"):
            with self.subTest(option=option):
                before = self.open(sel="road", **{option: True})
                if option == "live":
                    with self.assertRaises(pc.Trouble):
                        self.say("Put five lamps along this road")
                else:
                    reply = self.say("Put five lamps along this road")
                    self.assertEqual(reply.end()[0], "ask")
                    if option == "scripted":
                        self.assertIn("scripts", reply)
                self.assertEqual(before, self.run.state())
                self.assertFalse(self.run.history)

    def test_road_and_button_name_must_match_selection(self):
        for selection, words in (("road", "Put 12 street lamps along Hill Road"),
                                 ("button", "Match every button to the selected Exit button")):
            before = self.open(sel=selection)
            self.assertEqual(self.say(words).end()[0], "ask")
            self.assertEqual(before, self.run.state())
            self.assertFalse(self.run.history)

    def test_free_model_scanned_not_run(self):
        before = self.open(sel="lamp", scripted=True)
        reply = self.say("Use this free model from the Toolbox")
        self.assertEqual(reply.end()[0], "ask")
        self.assertIn("1 script", reply)
        self.assertEqual(before, self.run.state())
        self.assertFalse(self.run.history or self.run.playing)

    def test_physics_evidence_then_anchor_only_in_district(self):
        before = self.open(district="Port")
        answer = self.say("Why does this map lag?")
        self.assertIn("2410 unanchored", answer)
        self.assertFalse(self.run.history)
        self.assertEqual(before, self.run.state())
        self.assertIn("2400", self.say("Anchor all unanchored parts under Port"))
        for key, row in self.run.state().items():
            expected = dict(before[key])
            if row["path"].startswith("Workspace.Port.") and row["kind"] == "Part":
                expected["anchor"] = True
            self.assertEqual(row, expected)
        self.assertGreater(self.run.stats[-1]["yields"], 0)
        self.reverse(before)

    def test_negated_and_superseded_district_is_not_a_fallback(self):
        for correction in ("I meant the Beach district, not Port. Anchor every loose part under Beach",
                           "anchor everything in Beach instead",
                           "make that every loose part of Beach",
                           "anchor all loose parts in the whole district of Beach",
                           "instead anchor all loose parts, not under Port"):
            with self.subTest(correction=correction):
                before = self.open(district="Port")
                reply = self.say("Anchor every loose part under Port. Actually, wait, " + correction)
                self.assertFalse(self.run.history)
                self.assertEqual(before, self.run.state())
                self.assertEqual(reply.end()[0], "ask")

    def test_style_alone_cannot_fulfill_a_second_objective(self):
        before = self.open(sel="button", neighbor=True)
        for objective in ("look and behaviour", "look and behavior", "click actions",
                          "hover animations", "font and captions", "layout and colors"):
            with self.subTest(objective=objective):
                text = f"Make all buttons here match the selected one. Copy its {objective}."
                self.assertEqual(self.say(text).end()[0], "ask")
                self.assertFalse(self.run.history)
                self.assertEqual(before, self.run.state())
        self.say("Make every button here look like the selected one. Keep the captions and behavior unchanged.")
        self.reverse(before)

    def test_night_values_do_not_prove_visibility(self):
        before = self.open(map="sky")
        text = "Make the map night. Set ClockTime to 22 and Brightness to 0.2 but keep the pads easy to see."
        self.assertEqual(self.say(text).end()[0], "ask")
        self.assertFalse(self.run.history)
        self.assertEqual(before, self.run.state())

    def test_lost_players_are_not_a_how_to_request(self):
        before = self.open(map="city")
        self.assertEqual(self.say("Show me how to add ground arrows from spawn to Arena").end()[0], "ask")
        self.assertEqual(before, self.run.state())
        self.say("Players don't know how to reach Arena from spawn. Put down ground arrows to guide them.")
        self.assertEqual(sum(p["path"].endswith(".Arrow") for p in self.run.state().values()), 26)
        self.reverse(before)

    def test_contextual_buttons_are_not_every_menu(self):
        for words in ("Match every button in this set to the selected one",
                      "Match the buttons in this set to the selected one. Don't change the captions.",
                      "Make all the buttons here match the selected one. Keep each caption and each position the same.",
                      "Make these buttons look like the selected one",
                      "Make all the buttons here look like this one",
                      "Give all buttons the same style as this button"):
            with self.subTest(words=words):
                before = self.open(sel="button", neighbor=True)
                self.say(words)
                after = self.run.state()
                for key, row in before.items():
                    if ".Neighbor." in row["path"] or ".Equip" in row["path"]:
                        self.assertEqual(after[key], row)
                donor = next(p for p in before.values() if p["path"].endswith(".Shop.Equip"))
                self.assertEqual({p["bg"] for p in after.values() if p["kind"] == "TextButton"
                                  and ".Shop." in p["path"]}, {donor["bg"]})
                self.reverse(before)

    def test_no_donor_or_target_asks_with_distinguishing_names(self):
        before = self.open(neighbor=True)
        for text in ("Match every button in this set to the selected one",
                     "Fit this window on phones"):
            reply = self.say(text)
            self.assertEqual(reply.end()[0], "ask")
            self.assertIn("Neighbor", reply)
            self.assertIn("Shop", reply)
            self.assertEqual(reply.count("?"), 1)
            self.assertFalse(self.run.history)
            self.assertEqual(before, self.run.state())

    def test_selected_objects_do_not_widen_to_the_place(self):
        before = self.open(sel="debris")
        self.say("Clean up these loose parts that fell below the map")
        after = self.run.state()
        self.assertEqual([p["path"] for k,p in before.items() if k not in after], ["Workspace.Debris1"])
        self.reverse(before)
        before = self.open(sel="frame", neighbor=True, broken=True)
        self.assertEqual(self.say("Fit the selected Missing window on phones").end()[0], "ask")
        self.assertEqual(before, self.run.state())
        self.say("Fit this window on phones")
        after = self.run.state()
        for k,p in before.items():
            if ".Neighbor" in p["path"]:
                self.assertEqual(after[k], p)
            elif p["kind"] == "TextButton":
                self.assertGreaterEqual(after[k]["size"][3], 44)
        self.reverse(before)
        before = self.open(sel="sign")
        self.say("Make this sign readable from spawn")
        self.assertTrue(next(p["scaled"] for p in self.run.state().values() if p["kind"] == "TextLabel"))
        self.reverse(before)

    def test_context_is_not_a_change_or_an_amount(self):
        before = self.open(map="city")
        self.say("The city has two floors. Put ground arrows to the Arena from spawn.")
        arrows = [v for v in self.run.state().values() if v["path"].endswith(".Arrow")]
        self.assertEqual(len(arrows), 26)
        self.assertTrue(all(not p["solid"] and p["anchor"] for p in arrows))
        self.reverse(before)
        for text in ("Put ground arrows to the Arena from spawn on two floors",
                     "The city has two floors, add two arrows to the Arena from spawn"):
            self.assertEqual(self.say(text).end()[0], "ask")
            self.assertFalse(self.run.history)
            self.assertEqual(before, self.run.state())

    def test_counts_only_not_estimates_and_lighting_only_not_geometry(self):
        before = self.open(map="hills")
        counts = self.say("This map is lagging. Just give me the counts for parts, lights and scripts in Workspace.")
        self.assertIn("3960 parts", counts)
        self.assertIn("24 lights", counts)
        self.assertNotIn("Physics", counts)
        self.assertEqual(before, self.run.state())
        self.say("Make this map night. Set Lighting ClockTime to 21 and Brightness to 0.2. Leave the road and bridge geometry alone.")
        state = self.run.state()
        for k,p in before.items():
            if p["kind"]=="Lighting":
                self.assertEqual((state[k]["clock"], state[k]["bright"]), (21, .2))
            else:
                self.assertEqual(state[k], p)
        self.reverse(before)

    def test_repeated_ui_height_must_agree(self):
        before = self.open(broken=True)
        text = "Fit the Shop panel on phones. Make the buttons exactly 49 pixels tall. Keep it at "
        self.assertEqual(self.say(text+"53 pixels.").end()[0], "ask")
        self.assertEqual(before, self.run.state())
        self.say(text+"49 pixels, no other value.")
        self.assertEqual({p["size"][3] for p in self.run.state().values() if p["kind"]=="TextButton"}, {49})
        self.reverse(before)

    def test_scoped_style_never_reaches_neighboring_list(self):
        before = self.open(sel="button", neighbor=True)
        self.say("Match every button in the list to the selected one")
        after = self.run.state()
        for key, row in before.items():
            if ".Neighbor." in row["path"]:
                self.assertEqual(after[key], row)
        self.assertEqual(len({row["bg"] for row in after.values()
                              if row["kind"] == "TextButton" and ".Shop." in row["path"]}), 1)
        self.reverse(before)

    def test_bulk_failure_reverts_entire_recording(self):
        before = self.open(failAt=700)
        with self.assertRaisesRegex(pc.Trouble, "could not confirm"):
            self.say("Anchor everything unanchored in the city")
        self.assertFalse(self.run.history)
        self.assertEqual(before, self.run.state())

    def test_replacement_keeps_pivots_and_the_original_template(self):
        before = self.open()
        self.say("Swap all old trees for the new one but keep where they stand")
        after = self.run.state()
        def positions(scene, name):
            return sorted((r["at"], r["dir"]) for r in scene.values() if r["path"] == "Workspace.Grove." + name)
        self.assertEqual(positions(before, "OldTree"), positions(after, "NewTree"))
        self.assertFalse(positions(after, "OldTree"))
        self.check_walk(before)
        for key, row in before.items():
            if not row["path"].startswith("Workspace.Grove.OldTree"):
                self.assertEqual(after[key], row)
        self.reverse(before)

    def test_guide_and_sign_from_spawn(self):
        before = self.open()
        self.say("Nobody finds the way to the arena, lead them there")
        arrows = [r for r in self.run.state().values() if r["path"].endswith(".Arrow")]
        self.assertGreater(len(arrows), 4)
        self.assertTrue(all(r["anchor"] and not r["solid"] and r["dir"][2] < 0 for r in arrows))
        self.check_walk(before)
        self.reverse(before)
        self.say("Make the lobby sign bigger and readable from the spawn")
        after = self.run.state()
        self.check_walk(before)
        for key, row in before.items():
            if row["path"] == "Workspace.LobbySign":
                self.assertGreater(after[key]["size"][1], row["size"][1])
            elif row["kind"] == "TextLabel":
                self.assertTrue(after[key]["scaled"])
                self.assertEqual(after[key]["text"], row["text"])
            else:
                self.assertEqual(after[key], row)
        self.reverse(before)

    def test_profiler_never_presents_counts_as_measured_frame_time(self):
        before = self.open()
        answer = self.say("Why is this map laggy? Check the micro profiler and tell me what's eating frame time.")
        self.assertEqual(answer.end()[0], "ask")
        self.assertIn("can't read", answer)
        self.assertIn("MicroProfiler", answer)
        self.assertEqual(before, self.run.state())

    def test_explicit_values_override_presets_or_stop(self):
        import random
        rng = random.Random(459)
        before = self.open(sel="road", broken=True)
        for _ in range(3):
            hour, brightness = rng.choice((21, 22, 23)), rng.randrange(1, 10)/10
            answer = self.say(f"Make a night version of the map. ClockTime to {hour} and Brightness to {brightness}.")
            light = next(p for p in self.run.state().values() if p["kind"] == "Lighting")
            self.assertEqual((light["clock"], light["bright"]), (hour, brightness))
            self.assertIn(str(brightness), answer)
            self.reverse(before)

            height = rng.randint(50, 72)
            self.say(f"Make the shop window fit on phones, with buttons {height} pixels tall")
            self.assertEqual({p["size"][3] for p in self.run.state().values() if p["kind"] == "TextButton"}, {height})
            self.reverse(before)

            count = rng.randint(5, 18)
            self.say(f"Place {count} street lamps along this road")
            self.assertEqual(sum(p["path"] == "Workspace.StreetLamp" for p in self.run.state().values()), count)
            self.reverse(before)

            for words in ("Put 12 street lamps along this road, spaced {n} studs apart",
                          "Make the night map with ambient red at {n} percent",
                          "Give every button the selected style but use {n} pixel borders",
                          "Make the shop window fit on phones, {n} pixels wide",
                          "Scale the lobby sign by {n} percent so players can read it from spawn",
                          "Guide players from spawn to the arena with {n} arrows",
                          "Clean up stray parts that fell {n} studs below the map",
                          "Anchor all the loose parts in City below {n} studs",
                          "Replace all OldTree with NewTree at {n} percent scale"):
                with self.subTest(words=words):
                    self.assertEqual(self.say(words.format(n=rng.randint(3, 37))).end()[0], "ask")
                    self.assertFalse(self.run.history)
        self.assertEqual(self.run.state(), before)

    def test_brightness_zero_and_fractional_are_not_the_preset(self):
        before = self.open()
        for brightness in (0, 0.5):
            self.say(f"Make a night version of the map. Set the ClockTime to 0 and the Brightness to {brightness}.")
            light = next(p for p in self.run.state().values() if p["kind"] == "Lighting")
            self.assertEqual((light["clock"], light["bright"]), (0, brightness))
            self.reverse(before)

    def test_shop_safe_area_and_tap_targets(self):
        self.check_layout("The shop window does not fit on phones")
        self.check_layout("My Shop panel is cutting off on my phone. Fix it so I can tap every button")

    def check_layout(self, words):
        before = self.open(broken=True)
        self.say(words)
        def pixels(ud, width, height):
            return ud[0]*width+ud[1], ud[2]*height+ud[3]
        state = self.run.state()
        frame = next(r for r in state.values() if r["kind"] == "Frame")
        for width, height in ((288, 512), (760, 944), (1366, 704)):
            w, h = pixels(frame["size"], width, height)
            cx, cy = pixels(frame["pos"], width, height)
            self.assertGreaterEqual(min(cx-w/2, cy-h/2, width-cx-w/2, height-cy-h/2), 0)
            bottom = 0
            for row in sorted((r for r in state.values() if r["kind"] == "TextButton"),
                              key=lambda r: pixels(r["pos"], w, h)[1]):
                x, y = pixels(row["pos"], w, h)
                a, b = pixels(row["size"], w, h)
                self.assertGreaterEqual(min(a, b), 44)
                self.assertGreaterEqual(min(x, y-bottom, w-x-a, h-y-b), 0)
                bottom = y+b
        self.reverse(before)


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


NONE = ['{"name": "New", "blocks": [], "links": [], "code": [], "cannot": []}'] * 2          # no block fits, asked twice: then it is new code
LIST = """NAME Coin Door
SAY A blue door that opens for players with 10 coins and shuts again after five seconds.
DEMAND "a blue door that only opens for people with 10 coins" | Door is a blue solid door; touching it with fewer than 10 Coins does nothing
  Door.color is blue
  set Coins to 9
  touch Door
  Door.open stays no
DEMAND "opens for people with 10 coins and it should shut again after five seconds" | touching Door with 10 Coins opens it for five seconds
  set Coins to 10
  touch Door
  Door.open is yes
  wait 4
  Door.open is yes
  wait 3
  Door.open is no"""
DOOR = """=== build
make("Part", root, {Name = "Door", Size = v3(8, 10, 1), Position = v3(0, 5, -24), Color = rgb(40, 90, 230), Material = "Metal"})
make("Part", root, {Name = "Lamp", Size = v3(1, 1, 1), Position = v3(0, 11, -24), Color = rgb(255, 210, 90), Material = "Neon"})
=== server CoinDoor
local build = workspace:WaitForChild("Coin Door")
local Players, TweenService = game:GetService("Players"), game:GetService("TweenService")
local function add(player)
    local stats = Instance.new("Folder")
    stats.Name = "leaderstats"
    local coins = Instance.new("IntValue")
    coins.Name = "Coins"
    coins.Parent = stats
    stats.Parent = player
end
Players.PlayerAdded:Connect(add)
for _, player in Players:GetPlayers() do add(player) end
local door, busy = build.Door, false
local shut = door.Position
door.Touched:Connect(function(hit)
    local player = Players:GetPlayerFromCharacter(hit.Parent)
    if not player or busy or player.leaderstats.Coins.Value < 10 then return end
    busy = true
    TweenService:Create(door, TweenInfo.new(0.4), {Position = shut + Vector3.new(0, 10, 0)}):Play()
    task.wait(5)
    TweenService:Create(door, TweenInfo.new(0.4), {Position = shut}):Play()
    busy = false
end)"""
WISH = "I want a blue door that only opens for people with 10 coins and it should shut again after five seconds"


def grown(tree):
    return studiowish.looks([dict(name=n, op="new", props=p, **{"class": "Part"}) for n, p in tree.items()])


class List(unittest.TestCase):
    """His sentence as checks, before any code is run."""

    def test_a_wrong_result_cannot_be_reworded_away(self):
        gate, _ = studiowish.understood("a gate that opens", 'DEMAND "a gate that opens" | opens\n  touch Gate\n  Gate.open is yes')
        self.assertEqual(studiowish.bent(gate, 'DEMAND 1 "a gate that opens" | does not\n  touch Gate\n  Gate.open is no')[1], 0)
        for request, check, answer in (
                ("add a checkpoint", "Checkpoint.there is yes", "respawn"),
                ("a lamp next to the dock", "Lamp.glows is yes", "distance"),
                ("give me a health bar", 'screen.text contains "100"', "health")):
            wish, _ = studiowish.understood(request, f'DEMAND "{request}" | x\n  {check}')
            self.assertIn(answer, " ".join(studiowish.lint(wish)))
        wish, _ = studiowish.understood("put music on the stage", 'DEMAND "music on the stage" | x\n  sound.playing is yes')
        self.assertTrue(wish.untried)
        self.assertEqual(studiowish.read("Beam.width is under 3 studs")["op"], "<")
        self.assertEqual(studiowish.read("unequip")["act"], "unequip")

    def test_rank_numbers_are_not_player_scores(self):
        wish, _ = studiowish.understood("show the top three stats", 'DEMAND "top three stats" | rank three values\n  set Coins to 20\n  screen.text contains "Coins: 20"\n  screen.text contains "2"\n  screen.text contains "3"')
        self.assertIn("ranking 3 distinct real values", wish.untried)
        self.assertFalse(studiowish.Made(wish, verdicts=("",)).done)
        self.assertEqual(studiowish.read("Flag.distance from me < 8"), studiowish.read("Flag.distance < 8"))

    def test_the_lists_own_holes_are_found(self):
        wish, wrong = studiowish.understood(WISH, LIST)
        self.assertEqual((wrong, studiowish.lint(wish), wish.left), ([], [], ()))
        self.assertEqual(wish.name, "Coin Door")
        for old, new, hole in (("set Coins to 10", "set Coins to 12", None), ("color is blue", "there is yes", "blue")):
            faults = studiowish.lint(studiowish.understood(WISH, LIST.replace(old, new))[0])
            if hole:
                self.assertTrue(any(hole in f for f in faults), (old, faults))
        self.assertTrue(any("he said 10" in f for f in studiowish.lint(studiowish.understood(WISH, LIST.replace("Coins to 10", "Coins to 30").replace("Coins to 9", "Coins to 3"))[0])))
        badge = studiowish.understood("Play a sound and give them 5 robux every Sunday", 'NOT "5 robux" | real money\nNOT "a sound" | not from the store\nDEMAND "Play a sound and give them 5 robux" | Pad gives a sound\n  touch Pad\n  sound.playing becomes yes')[0]
        self.assertEqual([q for q, _ in badge.missing], ["5 robux"])        # what stands in for it does not make it done
        self.assertEqual(badge.left, ("sunday",))
        half = studiowish.understood("Add a lava floor and a green flag at the end", 'DEMAND "a lava floor" | Lava\n  Lava.material is lava')[0]
        self.assertIn("flag", half.left)
        for line in ("Door.open is maybe", "Door.colour2 is red", "fly to Door", "Door.color is Door.color", "sky.rain is yes"):
            with self.assertRaises(ValueError, msg=line):
                studiowish.read(line)

    def test_a_check_may_be_mended_but_not_made_easier(self):
        wish = studiowish.understood(WISH, LIST)[0]
        for easy in ("Door.there is yes", "touch Door\n  Door.there is yes", "Door.open is yes", ""):
            self.assertEqual(studiowish.bent(wish, f'DEMAND 2 "x" | y\n  {easy}')[1], 0, easy)
        plain = studiowish.understood("a gate that opens", 'DEMAND "a gate that opens" | touching Gate opens it\n  touch Gate\n  Gate.open is yes')[0]
        for easy in ("Gate.open is no", "touch Gate\n  Gate.there is yes"):
            self.assertEqual(studiowish.bent(plain, f'DEMAND 1 "x" | y\n  {easy}')[1], 0, easy)
        fresh, count = studiowish.bent(wish, 'DEMAND 2 "other words" | y\n  set Coins to 10\n  touch Door\n  Door.open becomes yes\n  wait 7\n  Door.open is no')
        self.assertEqual((count, fresh.demands[1].quote), (1, wish.demands[1].quote))

    def test_speed_setting_is_not_a_slide_test(self):
        text = "Can the ice floor slide a little less so the precision jumps are fair?"
        wish, _ = studiowish.understood(text, '''NAME Ice
DEMAND "the ice floor" | ice
  IceFloor.material is Ice
DEMAND "slide a little less so the precision jumps are fair" | stops after release
  hold W
  release W
  wait 1.5
  me.speed is 0
  me.y stays 0''')
        made = studiowish.Made(wish, verdicts=("", ""))
        self.assertFalse(made.done)
        self.assertIn("not tried", studioplace.report(made).lower())
        self.assertNotIn("Both things", studioplace.report(made, ["", ""]))

    def test_bad_check_is_not_silently_dropped(self):
        wish, _ = studiowish.listen(lambda _: 'NAME Lamp\nDEMAND "a pulsing lamp" | lamp pulses\n Lamp.there is yes\n Lamp.pulses is yes', "a pulsing lamp")
        self.assertFalse(studiowish.Made(wish, verdicts=("",)).done)

    def test_partial_play_does_not_say_everything_worked(self):
        made = studiowish.Made(studiowish.understood(WISH, LIST)[0], verdicts=("", ""))
        said = studioplace.report(made, ["", None])
        self.assertNotIn("Both things", said)
        self.assertIn("not tried", said.lower())

    def test_the_allow_list(self):
        for kind, code, word in (("server", 'game:GetService("HttpService"):GetAsync("x")', "HttpService"), ("server", 'local s = "Http" .. "Service" game:GetService(s)', "service"), ("server", 'game:GetService("MarketplaceService"):PromptPurchase(p, 1)', "MarketplaceService"), ("server", 'local s = game:GetService("DataStoreService")', "DataStoreService"),
                                 ("server", "wait(1)", "task.wait"), ("server", 'local v = Instance.new("BodyVelocity")', None), ("server", "local p = game.Players.LocalPlayer", "client"),
                                 ("client", "event.OnServerEvent:Connect(f)", "server"), ("server", 'sound.SoundId = "rbxassetid://12345"', "asset"), ("server", "require(123) loadstring(x)", "loadstring"), ("server", "part:Explode()", "Explode"),
                                 ("server", "local g = game; g.X = 1", "game"), ("server", "getfenv().x = 1", "getfenv"), ("server", "_G.x = 1", "_G"), ("server", "player:Kick()", "Kick")):
            found = studiowish.allowed(kind, "Main", code)
            if word:
                self.assertTrue(any(word in f for f in found), (code, found))
        self.assertEqual(studiowish.allowed("server", "Main", DOOR.split("CoinDoor\n", 1)[1]), [])

    def test_unpainted_parts_and_foreign_files(self):
        self.assertTrue(grown(dict(Wall=dict(Size=["V3", 4, 4, 4]))))
        self.assertFalse(grown(dict(Wall=dict(Size=["V3", 4, 4, 4], Color=["C3", 1, 0, 0]))))
        self.assertTrue(studiowish.looks([dict(name="S", op="new", props=dict(SoundId="rbxassetid://1"), **{"class": "Sound"})]))


def luau():
    try:
        return studiowish.tool("luau")
    except pc.Trouble:
        return None


class Place(Studio):
    """Studio that keeps what was put into it, played by the stand-in for Roblox. The client code of the live check runs too."""

    def __init__(self):
        super().__init__()
        self.instances = [dict(id="studio-1", name="Obby Rush")]
        self.edits, self.marks, self.inputs, self.before, self.pending = [], [], [], "", []
        for name in ("user_keyboard_input", "user_mouse_input"):
            self.tools[name] = dict(name=name, inputSchema=dict(type="object", required=["studio_id"], properties=dict(studio_id=dict(type="string"), datamodel_type=dict(type="string"), actions=dict(type="array"))))

    def lab(self, **q):
        world = studiowish.source("studioworld")
        code = Path(ROOT).parent.joinpath("lab", "studio_fake.luau").read_text("utf-8")
        got = studiowish.launch(studiowish.world() + studiowish.literal(dict(mode="lab", lab=code, before=self.before, **q)) + "\n" + world, 60)
        assert got.returncode == 0, got.stderr + got.stdout
        return json.loads(got.stdout.strip().splitlines()[-1])

    def ask(self, method, params, wait, check):
        name, args = params["name"], params["arguments"]
        if name in ("user_keyboard_input", "user_mouse_input"):
            self.inputs.append(args["actions"])
            return dict(content=[dict(type="text", text="done")])
        if name != "execute_luau":
            return super().ask(method, params, wait, check)
        check()
        self.calls.append(name)
        code, model = args["code"], args["datamodel_type"]
        assert (model == "Edit") != self.playing
        if '"act":' in code.splitlines()[0] and "JSONDecode" in code.splitlines()[0]:       # the undo of roblox.luau
            data = json.loads(code.splitlines()[0].split("[==[", 1)[1].rsplit("]==]", 1)[0])
            assert data["act"] == "undo" and data["mark"] == self.marks[-1], data
            self.edits.pop(), self.marks.pop()
            text = "TP:OK"
        elif model == "Edit":
            text = self.lab(calls=[*self.edits, code])[-1]
            if text.startswith("TP:built:"):
                self.edits.append(code)
                self.marks.append(text[9:])
        elif model == "Server":
            text = "TP:OK"
        elif '["act"]="start"' in code.splitlines()[0]:
            got = self.lab(calls=self.edits, start=code, live=code.split("\n", 1)[1])
            assert got["out"][-1] == "TP:started", got
            self.pending = [f"TP:ask:{i}:{row}" for i, row in enumerate(got["asks"], 1)] + [got["result"]]
            text = "TP:started"
        else:
            text = self.pending.pop(0)
        return dict(content=[dict(type="text", text=text)])


@unittest.skipUnless(luau(), "needs TERPPILOT_LUAU")
class Whole(Ground):
    """One sentence to a finished part, with the real rehearsal and a Studio that keeps what it gets."""

    def setUp(self):
        super().setUp()
        self.run = Place()
        self.host.addons["servers"] = Box(all={"roblox": self.run})
        self.said, self.asked, self.answers, self.yes = [], [], [], True
        self.host.say = self.said.append
        self.host.forget = lambda *a, **kw: None
        self.host.brain = lambda *a, **kw: Box(ask=lambda text, **kw: self.asked.append(text) or dict(final=self.answers.pop(0)))

    def tree(self):
        return [x for t in self.part.placed for x in t.made.tree if x["op"] == "new"]

    def plan(self, *blocks, links=(), name="Coin Door", **more):
        return json.dumps(dict(name=name, blocks=[dict(block=k, name=n, set=v, **{"for": q}) for k, n, q, v in blocks], links=links, code=[], cannot=[], **more))

    BLOCK = ("door", "CoinDoor", WISH, dict(color="blue", needs="Coins", amount=10, seconds=5))

    def test_blocks_for_one_sentence_one_card_one_undo_and_a_correction(self):
        self.answers = [self.plan(self.BLOCK), "PLAY it opens.\nOK"]
        said = self.say(WISH)
        self.assertIn("All of it works", said)
        self.assertIn("Studio's Play too", said)
        self.assertEqual((len(self.asked), len(self.run.edits), self.run.playing), (2, 1, False))
        self.assertIn("Build Coin Door in Obby Rush", self.cards[-1][0])
        self.assertIn("10 Coins", self.cards[-1][1])
        before = {x["name"]: x for x in self.tree()}
        self.assertIn("CoinDoor", before)
        self.assertTrue(all("TerpPilot" not in (x.get("source") or "") for x in before.values()))
        red = dict(self.BLOCK[3], color="red")
        self.answers = [self.plan(("door", "CoinDoor", WISH, red))]
        self.assertIn("works", self.say("make the door red"))
        after = {x["name"]: x for x in self.tree()}
        self.assertEqual({n for n in after if after[n] != before[n]}, {"CoinDoorLeaf", "CoinDoor"})        # the colour, and the line that says it in the script
        self.assertEqual(len(self.run.edits), 2)
        for left in (1, 0):
            self.host.order = self.host.goal = "undo that"
            self.owner.past.done[-1 if left else 0].back()
            self.assertEqual(len(self.run.edits), left)
        self.assertEqual(self.part.placed, [])

    def test_a_no_puts_nothing_in_and_what_is_missing_stands_on_the_card(self):
        self.answers = [self.plan(self.BLOCK), 'MISSING "after five seconds" | it stays open', "1. NO", self.plan(self.BLOCK), 'MISSING "after five seconds" | it stays open', "1. NO"]
        self.host.approve = lambda what, item="": self.cards.append((what, item)) or "Build" not in what
        with self.assertRaises(pc.Declined):
            self.say(WISH)
        self.assertIn('Not in it: "after five seconds"', self.cards[-1][1])
        self.assertEqual(self.run.edits, [])

    GAME = [("pickup", "Gem", "collect gems", dict(style="gem", gives="Gems", count=4)), ("door", "Vault", "open the vault", dict(needs="Gems", amount=3, takes="yes")), ("saving", "Keep", "it saves", dict(keeps="Gems"))]

    def test_a_game_is_played_through_and_is_one_undo(self):
        self.answers = [self.plan(*self.GAME, name="Gem Hunt"), "OK"]
        said = self.say("make a game where players collect gems to open a vault and it saves their gems")
        self.assertIn("nothing is kept", self.cards[-1][1].lower())
        self.assertNotIn("start_stop_play", self.run.calls)
        self.assertIn("saving in a published game", said)
        self.assertIn("nothing given", self.part.placed[-1].made.wish.demands[-1].want)
        self.assertEqual(len(self.run.edits), 1)
        module = [x for x in self.tree() if x["class"] == "ModuleScript"]
        self.assertEqual([x["name"] for x in module], ["Profiles"])
        self.assertIn("defaults = {Gems = 0}", module[0]["source"])
        self.owner.past.done[-1].back()
        self.assertEqual((self.run.edits, self.part.placed), ([], []))

    def test_never_installs_a_second_save_system(self):
        self.run.before = 'local m=Instance.new("ModuleScript") m.Name="ProfileStore" m.Parent=game:GetService("ServerStorage")'
        self.answers = [self.plan(*self.GAME, name="Gem Hunt"), "OK"]
        with self.assertRaisesRegex(pc.Trouble, "Which module"):
            self.say("make a game where players collect gems to open a vault and it saves their gems")
        self.assertEqual(self.run.edits, [])

    def test_new_code_beside_blocks_is_named_as_such(self):
        plan = json.loads(self.plan(("pickup", "Coin", "a coin", dict(count=1)), name="Coins"))
        plan["code"] = [[WISH, "a blue door for 10 coins"]]
        self.answers = [json.dumps(plan), "1. NO", "OK", LIST, DOOR]
        said = self.say(WISH + " and a coin to pick up")
        self.assertIn("New code, no finished block", said)
        self.assertIn("New code", self.cards[-1][1])
        self.assertEqual({x["name"] for x in self.tree() if x["class"] == "Folder" and x["up"] == [["Workspace", 1]]}, {"Coins", "Coin Door"})
        self.assertEqual(len(self.run.edits), 1)

    def test_one_sentence_two_questions_one_undo(self):
        self.answers = [*NONE, LIST, DOOR]
        said = self.say(WISH)
        self.assertIn("Both things you asked for work", said)
        self.assertIn("Studio's Play", said)
        self.assertRegex(said, "Both things you asked for work, tried in Studio.s Play")
        self.assertEqual((len(self.asked), len(self.run.edits), self.run.playing), (4, 1, False))
        self.assertEqual(self.said, ["A blue door that opens for players with 10 coins and shuts again after five seconds."])
        self.assertIn("Build Coin Door in Obby Rush", self.cards[-1][0])
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual((self.run.edits, self.part.placed), ([], []))

    def test_what_fails_only_in_play_is_said_and_goes_back_once(self):
        waits = LIST.replace("  Door.color is blue\n", "  wait 1\n  Door.color is blue\n")       # a wait in Studio gives a number back, which is no failure
        self.answers = [*NONE, waits, DOOR]
        self.assertIn("Studio's Play", self.say(WISH))
        self.assertEqual(len(self.asked), 4)
        self.setUp()
        self.answers = [*NONE, LIST, DOOR, DOOR.replace("rgb(255, 210, 90)", "rgb(255, 200, 90)")]
        real, once = studioplace.played, []
        with patch("studioplace.played", side_effect=lambda *a: once.append(1) or (["", '"Door.open is yes" failed: it was no, then no'] if len(once) == 1 else real(*a))):
            said = self.say(WISH)
        self.assertIn("in Studio's Play:", self.asked[-1])
        self.assertIn("Both things", said)
        self.assertEqual((len(self.asked), len(self.run.edits)), (5, 1))        # the first version is out again, so one undo is enough

    def test_a_word_left_over_is_not_done(self):
        self.answers = [*NONE, LIST, LIST, DOOR]
        said = self.say(WISH.rstrip(".") + ", but only every Sunday.")
        self.assertIn("I did not check: sunday", said)
        self.assertNotRegex(said, "All|Both|It works")

    def test_made_up_players_are_not_his_players(self):
        self.answers = [*NONE, LIST.replace(" | ", " | with six local sample players: ", 1), DOOR]
        said = self.say(WISH)
        self.assertIn("made-up players", said)
        self.assertNotRegex(said, "All|Both|It works")

    def test_no_yes_no_code_and_nothing_put_in(self):
        self.answers = [*NONE, LIST, DOOR]
        self.host.approve = lambda what, item="": self.cards.append((what, item)) or "Build" not in what
        with self.assertRaises(pc.Declined):
            self.say(WISH)
        self.assertEqual((len(self.asked), self.run.edits), (3, []))

    def test_a_broken_build_goes_back_with_the_failure_and_is_never_called_done(self):
        bad = DOOR.replace("task.wait(5)", "task.wait(500)")
        self.answers = [*NONE, LIST, bad, "FAIR 2", DOOR]
        self.assertIn("Both things", self.say(WISH))
        self.assertIn('Door.open is no" failed', self.asked[4])
        self.assertIn('Door.open is no" failed', self.asked[5])
        self.setUp()
        self.answers = [*NONE, LIST, bad, "FAIR 2", bad, bad, bad]
        said = self.say(WISH)
        self.assertIn("1 of 2 things", said)
        self.assertIn("Not right yet", said)
        self.assertNotRegex(said, "All|Both|It works")
        self.assertNotIn("Both", said)

    def test_a_correction_changes_only_what_he_named(self):
        self.answers = [*NONE, LIST, DOOR]
        self.say(WISH)
        before = {x["name"]: x for x in self.tree()}
        moved = DOOR.replace("rgb(40, 90, 230)", "rgb(230, 40, 40)").split("=== server")[0]
        listed = 'SAY The door is red now.\nNAMES Door\nDEMAND 1 "a red door" | Door is red; fewer than 10 Coins do nothing\n  Door.color is red\n  set Coins to 9\n  touch Door\n  Door.open stays no\n'
        # it moves the lamp as well: that goes back, and only the door arrives
        self.answers = [listed + moved.replace("v3(0, 11, -24)", "v3(0, 12, -24)"), moved]
        said = self.say("make the door red")
        self.assertIn("did not name", self.asked[-1])
        self.assertIn("Lamp", self.asked[-1])
        self.assertIn("work", said)
        after = {x["name"]: x for x in self.tree()}
        self.assertEqual([n for n in after if after[n] != before[n]], ["Door"])
        self.assertEqual(len(self.run.edits), 2)
        self.assertNotIn("Lamp", self.run.edits[-1].splitlines()[0])
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual(len(self.run.edits), 1)
        self.assertEqual({x["name"]: x for x in self.tree()}, before)

    def test_a_part_he_changed_by_hand_is_left_alone(self):
        self.answers = [*NONE, LIST, DOOR]
        self.say(WISH)
        self.run.edits.append("workspace['Coin Door'].Door.Color = Color3.new(1, 1, 0) return 'TP:built:hand'")
        self.answers = [DOOR.replace("rgb(40, 90, 230)", "rgb(230, 40, 40)").split("=== server")[0].replace("=== build", 'SAY Red.\nNAMES Door\nDEMAND 1 "red" | red\n  Door.color is red\n  set Coins to 9\n  touch Door\n  Door.open stays no\n=== build')]
        with self.assertRaisesRegex(pc.Trouble, "changed that part"):
            self.say("make the door red")
        self.assertEqual(len(self.run.edits), 2)

    def test_a_place_with_his_own_scripts_is_not_played_and_gets_a_free_spot(self):
        self.run.before = "local s = Instance.new('Script') s.Name = 'Mine' s.Parent = game:GetService('ServerScriptService') local p = Instance.new('Part') p.Size = Vector3.new(30, 30, 30) p.Position = Vector3.new(0, 15, -20) p.Anchored = true p.Parent = workspace"
        self.answers = [*NONE, LIST, DOOR]
        said = self.say(WISH)
        self.assertIn("not in Studio yet", said)
        self.assertNotIn("start_stop_play", self.run.calls)
        door = next(x for x in self.tree() if x["name"] == "Door")
        self.assertNotEqual(door["props"]["CFrame"][1:4], [0, 5, -24])

    def test_without_the_checker_nothing_is_asked_or_written(self):
        with patch.dict("os.environ", TERPPILOT_LUAU="luau-analyze.exe"), self.assertRaisesRegex(pc.Trouble, "TERPPILOT_LUAU"):
            self.say(WISH)
        self.assertFalse(self.asked or self.run.edits)

    def test_the_planner_only_points_at_his_own_sentence(self):
        self.answers = [*NONE, LIST, LIST, DOOR]       # the first list does not cover all his words, so it is asked for again
        self.host.goal = self.host.order = self.owner.goal = "a door like that over there please, blue, ten coins"
        self.owner.past.begin()
        self.part.serve(dict(do="roblox", words="build it"), self.window)
        self.assertIn("a door like that over there please, blue, ten coins", self.asked[0])
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(do="roblox", words="build a bomb"), self.window)


@unittest.skipUnless(luau(), "needs TERPPILOT_LUAU")
class Rehearsed(unittest.TestCase):
    """The stand-in for Roblox says no where Roblox would."""

    def faults(self, code, steps="set Coins to 10\n  touch Door\n  Door.open is yes"):
        wish = studiowish.understood("x", f'NAME Coin Door\nDEMAND "x" | x\n  {steps}')[0]
        made = studiowish.checked(wish, studiowish.merged((), studiowish.sections(code)))
        return " ".join([*made.verdicts, *made.faults])

    def test_what_roblox_refuses_is_refused_here(self):
        self.assertEqual(self.faults(DOOR), "")
        for old, new, word in (("Color = rgb(40, 90, 230)", "Colour = rgb(40, 90, 230)", "Colour is not a valid member"), ("Position = v3(0, 5, -24)", 'Position = "up"', "Vector3 expected"), ('Material = "Metal"', 'Material = "Gold"', "Gold is not a valid member"),
                               ("build.Door, false", "build.Dor, false", "Dor is not a valid member"), ("TweenInfo.new(0.4), {Position = shut}", "TweenInfo.new(0.4), {Color = shut}", None), ("task.wait(5)", "task.wait(5) end while true do", None),
                               ("local shut = door.Position", "local shut = door.Position while true do end", "task.wait"), ('=== server CoinDoor', '=== server CoinDoor\nprnt("x")', "prnt"), ("local shut = door.Position", "local shut = door.Position\ndoor.Velocity = shut", "deprecated")):
            if word:
                self.assertIn(word, self.faults(DOOR.replace(old, new)), new)

    def test_a_value_that_only_the_client_changes_does_not_count(self):
        code = DOOR + '\n=== client Cheat\nlocal me = game:GetService("Players").LocalPlayer\nme:WaitForChild("leaderstats"):WaitForChild("Coins").Value = 50'
        self.assertIn("never see it", self.faults(code))

    def test_a_check_that_needs_no_script_proves_nothing(self):
        steps = 'jump\n  me.y rises by at least 5'
        self.assertIn("no scripts at all", self.faults(DOOR, steps))
        self.assertIn("no scripts at all", self.faults(DOOR, "touch Door\n  Door.open is no"))      # alone, that nothing happens shows nothing
        self.assertIn("no scripts at all", self.faults(DOOR, "Door.there is yes"))      # scripts that nobody looked at
        wish = studiowish.understood(WISH, LIST)[0]
        self.assertEqual(studiowish.checked(wish, studiowish.merged((), studiowish.sections(DOOR))).verdicts, ("", ""))     # beside the door that does open, it does
        jumpy = DOOR + '\n=== server Jump\ngame:GetService("Players").PlayerAdded:Connect(function(p) p.CharacterAdded:Connect(function(c) c:WaitForChild("Humanoid").UseJumpPower = false c.Humanoid.JumpHeight = 15 end) end)'
        self.assertEqual(self.faults(jumpy, "jump\n  me.y rises by at least 10"), "")

    def test_progress_failure_contention_leave_and_migration(self):
        module = studiowish.source("studioprogress")
        fixture = Path(ROOT).parent.joinpath("lab", "studioprogress_test.luau").read_text("utf-8")
        result = studiowish.launch("local Progress = (function()\n" + module + "\nend)()\n" + fixture, 10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("invalid data: OK", result.stdout)

    def test_empty_and_damaged_controls(self):
        lamp = '''=== build
make("Part",root,{Name="Bulb", Size=v3(2,2,2), Position=v3(0,2,-20), Color=rgb(255,30,20), Material="Neon"})'''
        self.assertIn("empty", self.faults(lamp, "me.speed is 16"))
        self.assertIn("damaged", self.faults(lamp, "Bulb.count >= 0\n  Bulb.height > 0"))
        self.assertEqual(self.faults(lamp, "Bulb.color is red\n  Bulb.glows is yes"), "")
        self.assertIn("failed", self.faults(lamp, "touch Bulb\n  Bulb.glows becomes yes"))

    def test_particles_and_sound_are_measured_not_inferred_from_a_name(self):
        effects = '''=== build
local cloud=make("Part",root,{Name="Cloud", Size=v3(3,1,2), Position=v3(0,7,-15), Color=rgb(80,100,140)})
make("ParticleEmitter",cloud,{Name="Rain", Rate=20, Speed=NumberRange.new(8)})
make("Sound",cloud,{Name="Ping",Volume=.15, PlaybackSpeed=.7, SoundId="rbxasset://sounds/button.wav"})'''
        self.assertEqual(self.faults(effects, "Rain.rate is 20\n  Rain.speed is 8\n  Ping.pitch < 1\n  Ping.volume is 0.15"), "")
        self.assertIn("failed", self.faults(effects.replace("Rate=20", "Rate=3"), "Rain.rate is 20"))

    def test_two_anchored_parts_never_touch(self):
        code = DOOR.replace("door.Touched:Connect(function(hit)", "build.Lamp.Touched:Connect(function(hit) door.Color = Color3.new(1, 0, 0) end)\nbuild.Lamp.Position = door.Position\ndoor.Touched:Connect(function(hit)")
        self.assertIn("failed", self.faults(code, "wait 1\n  Door.color is red"))

    def test_joined_parts_stand_where_they_were_put(self):
        code = DOOR.replace("=== server", """for i = 1, 6 do
    local post = make("Part", root, {Name = "Post" .. i, Size = v3(1, 6, 1), Position = v3(i * 4, 3, -30), Color = rgb(120, 80, 50)})
    local sign = make("Part", root, {Name = "Sign" .. i, Size = v3(3, 1, 0.4), Position = v3(i * 4, 6.5, -30), Color = rgb(230, 200, 90), Anchored = false})
    weld(post, sign)
end
npc("Guard", root, v3(20, 0, -10), {})
=== server""", 1)
        self.assertEqual(self.faults(code, "Sign3.y > Post3.y\n  Guard.y > 2\n  set Coins to 10\n  touch Door\n  Door.open is yes"), "")

    def test_loose_parts_and_the_edge_of_the_screen(self):
        self.assertIn("falls down", self.faults(DOOR.replace("=== server", 'make("Part", root, {Name = "Roof", Size = v3(4, 1, 4), Position = v3(20, 30, -20), Anchored = false, Color = rgb(200, 50, 50)})\n=== server', 1)))
        self.assertIn("outside the screen", self.faults(DOOR.replace("=== server", 'make("TextLabel", make("ScreenGui", game.StarterGui, {Name = "Hud"}), {Name = "Score", Text = "0", Position = UDim2.fromScale(0.9, 0), Size = UDim2.fromScale(0.3, 0.1)})\n=== server', 1)))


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
