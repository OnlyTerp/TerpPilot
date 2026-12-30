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
        self.shut = patch("privacy.names.shut", return_value=False).start()
        patch("native.title", return_value=self.window.title).start()
        self.addCleanup(patch.stopall)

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
