"""Roblox Studio's stdio tool contract, with no Studio, network, real chat or window."""
from here import ROOT
import importlib
import json
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, ROOT)
import host
import pc
import pilot
import roblox
import studiobuild
import studioplace
import studiowish
import undo


def mend(old, new, check="touch Door\n  Door.open is yes"):
    return f"CAUSE line 2 says {old}\nCHANGE ServerScriptService.DoorControl\n@ 2\n- {old}\n" + "\n".join("+ " + r for r in new.splitlines()) + f"\nCHECK the door opens\n  {check}"


class Studio:
    # create.roblox.com/docs/studio/mcp and Roblox/roblox-studio-agent-plugin/evals/mocks/macos
    def __init__(self):
        self.calls, self.writes, self.playing = [], [], False
        self.conf = dict(command="cmd.exe", args=["/d", "/c", r"%LOCALAPPDATA%\Roblox\mcp.bat"])
        self.stale = False
        self.source = "print(stage.Parent)"
        self.project = "local door = workspace.Door\nDoor.CanCollide = false"
        self.script, self.kind, self.around = "ServerScriptService.DoorControl", "Script", [["Workspace", "Door", "Part"]]
        self.reruns = []
        self.history, self.demands = [], []
        self.seen = '{"lines": [{"n": 1, "ok": true}, {"n": 2, "ok": true}]}'         # what the check in Play finds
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
                code, prefix = args["code"], args["code"].splitlines()[0]
                assert (args["datamodel_type"] == "Edit") != self.playing
                if "[==[" not in prefix:
                    return dict(content=[dict(type="text", text=self.repairing(code, prefix, args["datamodel_type"]))])
                data = json.loads(prefix.split("[==[", 1)[1].rsplit("]==]", 1)[0])
                if data["act"] == "mend":
                    edit, = data["edits"]
                    if edit["source"] != self.project or edit["name"] != self.script:
                        text = "TP:moved"
                    else:
                        self.history.append(self.project)
                        self.writes.append(edit)
                        self.project = edit["replacement"]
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

    def repairing(self, code, prefix, model):
        """The place for studioscan.luau, the check of studiolive.luau, and the log of the running test."""
        if "TP:scan:" in code:
            nodes, at = [], {}
            for *up, name, kind in [["Workspace", "Workspace"], ["ServerScriptService", "ServerScriptService"], ["StarterPlayer", "StarterPlayer"], ["StarterPlayer", "StarterPlayerScripts", "StarterPlayerScripts"], *self.around, [*self.script.split("."), self.kind]]:
                nodes.append([at.get(".".join(up), 0), name, kind])
                at[".".join([*up, name])] = len(nodes)
            return "TP:scan:" + json.dumps(dict(nodes=nodes, scripts=[dict(node=len(nodes), id="door", source=self.project)]))
        if "GetLogHistory" in code:
            errors = [r for r in self.output.splitlines() if roblox.ERROR.search(r)] if model == "Server" else []
            if model == "Server":
                self.output += "\n" + re.search(r"TerpPilot checked \w+", prefix)[0]
            return "TP:log:" + json.dumps(errors)
        if '["act"]="start"' in prefix:
            self.demands.append(prefix)
            return "TP:started"
        return "TP:result:" + self.seen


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

    def broken(self, *answers):
        self.run = Studio()
        self.host.addons["servers"].all["roblox"] = self.run
        self.part.access = None
        self.run.output = "ServerScriptService.DoorControl:2: attempt to index nil with 'CanCollide'"
        self.run.reruns = ["ready"]
        self.spoken, self.prompts = [], []
        self.host.say = self.spoken.append
        self.host.forget = lambda *a, **kw: None
        replies = iter(answers or [mend("Door.CanCollide = false", "door.CanCollide = false")])

        def ask(text, *, before):
            before()
            self.prompts.append(text)
            return dict(final=next(replies))

        self.host.brain = lambda *a, **kw: Box(ask=ask)
        self.yes = True

    def test_repair_reads_edits_plays_the_thing_and_undoes(self):
        for words in ("Why is this broken?", "The door doesn't open", "Fix that error", "hey my output is showing a red error, can you fix it for me?"):
            with self.subTest(words=words):
                self.broken()
                original = self.run.project
                result = self.say(words)
                self.assertIn("Door.CanCollide", self.prompts[0])
                self.assertIn("Door is defined nowhere in this script. Closest: door", self.prompts[0])
                self.assertIn("DoorControl", self.spoken[0])
                self.assertTrue(result.startswith("Fixed. "), result)
                self.assertIn("the door opens", result)
                self.assertIn("touch", self.run.demands[0])
                self.assertEqual(self.run.project, original.replace("Door.CanCollide", "door.CanCollide"))
                self.assertFalse(self.run.playing)
                self.host.order = self.host.goal = "undo that"
                self.owner.past.done[-1].back()
                self.assertEqual(self.run.project, original)

    def test_repair_needs_separate_approvals(self):
        # look, show the scripts, change, play: each its own yes, and nothing of the next before it
        for yes, asked, writes, plays in ((0, 0, 0, 0), (1, 0, 0, 0), (2, 1, 0, 0), (3, 1, 1, 0), (4, 1, 1, 2)):
            self.broken()
            self.cards.clear()
            self.host.approve = lambda *args: self.approve(*args) and len(self.cards) <= yes
            if yes < 4:
                with self.assertRaises(pc.Declined):
                    self.say("fix that error")
            else:
                self.say("fix that error")
            self.assertEqual((len(self.prompts), len(self.run.writes), self.run.calls.count("start_stop_play")), (asked, writes, plays), yes)

    def test_repair_rejects_planner_injected_code_and_changed_target(self):
        self.broken()
        self.host.goal = self.host.order = "fix that error"
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(do="roblox", words=self.host.goal), self.window)
        old = "Door.CanCollide = false"
        for new in ("return", "door.CanCollide = false -- mended", "door.CanCollide = false; require(42)", "pcall(function() door.CanCollide = false end)", "door:Destroy()",
                    'game:GetService("DataStoreService")', "script.Enabled = false", 'door.Texture = "rbxassetid://1"', "print(1)", "dor.CanCollide = false"):
            self.broken(mend(old, new), mend(old, new))
            answer = self.say("fix that error")
            self.assertIn("I don't know the cause", answer, new)
            self.assertFalse(self.run.writes or self.run.playing, new)
            self.assertEqual(len(self.prompts), 2)
            self.assertIn("It can't be used", self.prompts[1])
        self.broken()

        def change(*args):
            if self.prompts:
                self.run.project += " -- his change"
            return True
        self.host.approve = change
        with self.assertRaises(pc.Trouble):
            self.say("fix that error")
        self.assertFalse(self.run.writes or self.run.playing)

    def test_repair_never_calls_a_stale_or_failed_check_a_fix(self):
        self.broken()
        self.run.reruns.clear()
        with patch.object(Studio, "ask", self.without_fresh_marker()):
            answer = self.say("fix that error")
        self.assertNotIn("Fixed", answer)
        self.assertIn("unverified", answer.lower())
        self.assertFalse(self.run.playing)
        self.broken(mend("Door.CanCollide = false", "door.CanCollide = false"), "CAUSE unknown")
        self.run.seen = '{"lines": [{"n": 2, "ok": false, "why": "it is no"}]}'         # no error any more, and the door still does not open
        answer = self.say("fix that error")
        self.assertNotIn("Fixed", answer)
        self.assertIn("it is no", self.prompts[1])
        self.assertIn("I don't know why", answer)

    @staticmethod
    def without_fresh_marker():
        ask = Studio.ask

        def stale(run, method, params, *args):
            previous = run.output
            reply = ask(run, method, params, *args)
            run.output = previous
            return reply
        return stale

    def test_what_did_not_help_is_taken_out_again(self):
        wrong = [mend("local door = workspace.Door", f"local door = workspace.Door{'.Parent' * n}") for n in (1, 2, 3)]
        self.broken(*wrong)
        original, error = self.run.project, self.run.output
        self.run.reruns = [error, error, error]
        answer = self.say("fix that error")
        self.assertIn("I could not fix it. I don't know the cause", answer)
        self.assertIn("took my changes out", answer)
        self.assertEqual(self.run.project, original)
        self.assertEqual((len(self.run.writes), self.run.calls.count("start_stop_play")), (3, 6))
        self.assertIn("Try 2 changed", self.prompts[2])
        self.assertFalse(self.run.history)

    def test_nothing_red_is_seen_going_wrong_before_anything_changes(self):
        ok, bad = self.broken_check(True), self.broken_check(False)
        self.broken(mend("door.CanCollide = true", "door.CanCollide = false"))
        self.run.project, self.run.output, self.run.reruns = "local door = workspace.Door\ndoor.CanCollide = true", "ready", []
        results = iter([bad, ok])
        real = Studio.repairing

        def told(run, code, prefix, model):
            if '["act"]="start"' in prefix:
                run.seen = next(results)
                self.assertEqual(len(run.writes), len(run.demands))         # first a test without a change, then one with it
            return real(run, code, prefix, model)
        with patch.object(Studio, "repairing", told):
            answer = self.say("the door doesn't open")
        self.assertTrue(answer.startswith("Fixed"), answer)
        self.assertEqual(self.run.calls.count("start_stop_play"), 4)
        self.broken(*[mend("door.CanCollide = true", "door.CanCollide = false")] * 2)
        self.run.project, self.run.output, self.run.reruns = "local door = workspace.Door\ndoor.CanCollide = true", "ready", []
        answer = self.say("the door doesn't open")                  # it opens: there is nothing to mend
        self.assertIn("could not see it go wrong", answer)
        self.assertFalse(self.run.writes)
        self.broken()
        self.run.output = "ready"
        self.assertIn("no script error", self.say("it doesn't work"))
        self.assertFalse(self.prompts or self.run.writes)

    @staticmethod
    def broken_check(ok):
        return json.dumps(dict(lines=[dict(n=1, ok=True), dict(n=2, ok=ok, why="it is no")]))

    def test_a_client_script_is_found_under_its_name_in_edit(self):
        self.broken()
        self.run.script, self.run.kind = "StarterPlayer.StarterPlayerScripts.DoorControl", "LocalScript"
        self.run.output = "Players.Rob.PlayerScripts.DoorControl:2: attempt to index nil with 'CanCollide'  -  Client - DoorControl:2"
        self.assertTrue(self.say("fix that error").startswith("Fixed"))
        self.assertEqual(self.run.writes[0]["name"], self.run.script)

    def test_studio_was_in_front_just_before(self):
        self.broken()
        self.say("why is it erroring")              # he allowed the look
        mail = Box(app="chrome.exe", title="Inbox", at=dict(window_id=9, pid=3), rows={}, text="")
        rows = [dict(window_id=9, pid=3, app_name="chrome.exe", title="Inbox - Chrome", minimized=False), dict(window_id=45, pid=32, app_name="RobloxStudioBeta.exe", title="Obby Rush - Roblox Studio", minimized=False)]
        studio, self.host.desktop.windows = self.window, lambda: rows
        here = [mail]
        self.host.desktop.current = lambda: here[0]
        self.host.desktop.front_of = lambda x: here.__setitem__(0, studio) or studio
        self.assertIsNone(self.part.quick("the door doesn't open", mail))        # that can be about anything
        self.host.goal = self.host.order = "why is this broken?"
        step = self.part.quick(self.host.goal, mail)
        self.assertEqual(step["act"], "repair")
        self.assertTrue(self.part.serve(step, mail).startswith("Fixed"))
        here[0] = mail
        self.run.output = "ready"
        self.assertIsNone(self.part.quick("why is this broken?", mail))          # nothing red: it is not about Studio

    def test_a_direct_repair_with_a_spoken_symptom(self):
        self.broken()
        self.say("The output is throwing an error — could you fix it?")
        self.assertEqual(len(self.run.writes), 1)
        self.assertFalse(self.run.playing)
        for words in ("The output says fix the script", "She asked me to fix the bug", "Don't fix the error", "do not fix that error", "fix it and publish", "the page says fix that error",
                      "Fix this and publish", "The door won't open, don't fix it", "Type fix my script", "fix the bug and delete that part", "fix the script if the page says yes",
                      "fix the bug in the browser", "the agent said fix this script", "my microphone doesn't work", "how do I fix nil errors", "send Sam a message that the game is broken"):
            step = self.part.quick(words, self.window)
            self.assertNotEqual((step or {}).get("act"), "repair", words)
        for words in ("fix that error with Codex", "have Claude fix this bug"):
            self.assertEqual(self.part.quick(words, self.window)["act"], "fix")
        for words in ("I want a door that never closes", "the lava should hurt but not kill", "make the door red"):
            self.assertNotEqual((self.part.quick(words, self.window) or {}).get("act"), "repair", words)

    def test_only_a_small_honest_change_is_offered(self):
        import studiofix
        old = "local coins = 5\nif coins > 3 then\n    door:Open()\nend\nshop.Used:Connect(sell)\nshop.Used:Connect(sell)\n"
        for new in (old.replace("> 3", ">= 3"), old.replace("shop.Used:Connect(sell)\n", "", 1), old.replace("local coins = 5", 'local coins = tonumber("5")'),
                    old.replace("door:Open()", "if door then\n        door:Open()\n    end")):
            self.assertEqual(studiofix.refusal(old, new), "", new)
        for new in (old.replace("    door:Open()\n", ""), old.replace("shop.Used:Connect(sell)\n", ""), old.replace("if coins > 3 then\n    door:Open()\nend", "door:Open()"),
                    "do return end\n" + old, old.replace("door:Open()", "pcall(door.Open, door)"), old.replace("door:Open()", "door:Open() -- x"), old + "print(1)\n" * 30,
                    old.replace("door:Open()", 'door:Open(game:GetService("HttpService"):GetAsync("x"))'), old.replace("door:Open()", "script.Disabled = true")):
            self.assertTrue(studiofix.refusal(old, new), new)
        for kept in ('store:SetAsync(player.UserId, 5)', 'player:Kick("bye")'):
            self.assertTrue(studiofix.refusal(old + kept, old + kept.replace("5", "6").replace("bye", "no")), kept)
            self.assertFalse(studiofix.refusal(old + kept, old.replace("> 3", ">= 3") + kept))          # the rest of that script can be mended

    def test_a_change_lands_on_its_line_with_its_indentation(self):
        import studiofix
        source = "local a = 1\r\nfunction go()\r\n\tprint(a)\r\n\tprint(a)\r\nend\r\n"
        got = studiofix.changed(source, "@ 4\n- print(a)\n+ if a then\n+     print(a)\n+ end\n", "Main")
        self.assertEqual(got, "local a = 1\r\nfunction go()\r\n\tprint(a)\r\n\tif a then\r\n\t\tprint(a)\r\n\tend\r\nend\r\n")
        for body in ("@ 2\n- nothing here\n+ x()", "- print(a)\n+ x()", "local a = 1"):
            with self.assertRaises(studiofix.Refused, msg=body):
                studiofix.changed(source, body, "Main")

    def test_repair_private_scripts_stay_local(self):
        self.broken()
        self.run.project += '\nlocal password = "do not send"'
        with self.assertRaises(pc.Trouble):
            self.say("fix this error")
        self.assertFalse(self.prompts or self.run.writes or self.run.playing)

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

    def test_the_allow_list(self):
        for kind, code, word in (("server", 'game:GetService("HttpService"):GetAsync("x")', "HttpService"), ("server", 'local s = "Http" .. "Service" game:GetService(s)', "service"), ("server", 'game:GetService("MarketplaceService"):PromptPurchase(p, 1)', "MarketplaceService"),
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

    def test_one_sentence_two_questions_one_undo(self):
        self.answers = [LIST, DOOR]
        said = self.say(WISH)
        self.assertIn("Both things you asked for work", said)
        self.assertIn("Studio's Play", said)
        self.assertRegex(said, "Both things you asked for work, tried in Studio.s Play")
        self.assertEqual((len(self.asked), len(self.run.edits), self.run.playing), (2, 1, False))
        self.assertEqual(self.said, ["A blue door that opens for players with 10 coins and shuts again after five seconds."])
        self.assertIn("Build Coin Door in Obby Rush", self.cards[-1][0])
        self.host.order = self.host.goal = "undo that"
        self.owner.past.done[-1].back()
        self.assertEqual((self.run.edits, self.part.placed), ([], []))

    def test_what_fails_only_in_play_is_said_and_goes_back_once(self):
        waits = LIST.replace("  Door.color is blue\n", "  wait 1\n  Door.color is blue\n")       # a wait in Studio gives a number back, which is no failure
        self.answers = [waits, DOOR]
        self.assertIn("Studio's Play", self.say(WISH))
        self.assertEqual(len(self.asked), 2)
        self.setUp()
        self.answers = [LIST, DOOR, DOOR.replace("rgb(255, 210, 90)", "rgb(255, 200, 90)")]
        real, once = studioplace.played, []
        with patch("studioplace.played", side_effect=lambda *a: once.append(1) or (["", '"Door.open is yes" failed: it was no, then no'] if len(once) == 1 else real(*a))):
            said = self.say(WISH)
        self.assertIn("in Studio's Play:", self.asked[-1])
        self.assertIn("Both things", said)
        self.assertEqual((len(self.asked), len(self.run.edits)), (3, 1))        # the first version is out again, so one undo is enough

    def test_a_word_left_over_is_not_done(self):
        self.answers = [LIST, LIST, DOOR]
        said = self.say(WISH.rstrip(".") + ", but only every Sunday.")
        self.assertIn("I did not check: sunday", said)
        self.assertNotRegex(said, "All|Both|It works")

    def test_made_up_players_are_not_his_players(self):
        self.answers = [LIST.replace(" | ", " | with six local sample players: ", 1), DOOR]
        said = self.say(WISH)
        self.assertIn("made-up players", said)
        self.assertNotRegex(said, "All|Both|It works")

    def test_no_yes_no_code_and_nothing_put_in(self):
        self.answers = [LIST, DOOR]
        self.host.approve = lambda what, item="": self.cards.append((what, item)) or "Build" not in what
        with self.assertRaises(pc.Declined):
            self.say(WISH)
        self.assertEqual((len(self.asked), self.run.edits), (1, []))

    def test_a_broken_build_goes_back_with_the_failure_and_is_never_called_done(self):
        bad = DOOR.replace("task.wait(5)", "task.wait(500)")
        self.answers = [LIST, bad, "FAIR 2", DOOR]
        self.assertIn("Both things", self.say(WISH))
        self.assertIn('Door.open is no" failed', self.asked[2])
        self.assertIn('Door.open is no" failed', self.asked[3])
        self.setUp()
        self.answers = [LIST, bad, "FAIR 2", bad, bad, bad]
        said = self.say(WISH)
        self.assertIn("1 of 2 things", said)
        self.assertIn("Not right yet", said)
        self.assertNotRegex(said, "All|Both|It works")
        self.assertNotIn("Both", said)

    def test_a_correction_changes_only_what_he_named(self):
        self.answers = [LIST, DOOR]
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
        self.answers = [LIST, DOOR]
        self.say(WISH)
        self.run.edits.append("workspace['Coin Door'].Door.Color = Color3.new(1, 1, 0) return 'TP:built:hand'")
        self.answers = [DOOR.replace("rgb(40, 90, 230)", "rgb(230, 40, 40)").split("=== server")[0].replace("=== build", 'SAY Red.\nNAMES Door\nDEMAND 1 "red" | red\n  Door.color is red\n  set Coins to 9\n  touch Door\n  Door.open stays no\n=== build')]
        with self.assertRaisesRegex(pc.Trouble, "changed that part"):
            self.say("make the door red")
        self.assertEqual(len(self.run.edits), 2)

    def test_a_place_with_his_own_scripts_is_not_played_and_gets_a_free_spot(self):
        self.run.before = "local s = Instance.new('Script') s.Name = 'Mine' s.Parent = game:GetService('ServerScriptService') local p = Instance.new('Part') p.Size = Vector3.new(30, 30, 30) p.Position = Vector3.new(0, 15, -20) p.Anchored = true p.Parent = workspace"
        self.answers = [LIST, DOOR]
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
        self.answers = [LIST, LIST, DOOR]       # the first list does not cover all his words, so it is asked for again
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
