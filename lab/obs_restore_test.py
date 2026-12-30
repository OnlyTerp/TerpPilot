"""F114. Test the OBS controller with in-memory replies only, no OBS or audio."""
import testpc          # also when run as a file
import importlib.util
import copy
import random
from pathlib import Path
import sys
from types import SimpleNamespace as Box
import unittest
from unittest.mock import patch


def load_obs():
    path = Path(__file__).resolve().parents[1] / "src" / "obs.py"
    spec = importlib.util.spec_from_file_location("obs", path)
    module = importlib.util.module_from_spec(spec)
    stubs = dict(media=Box(spoken=lambda n: f"{n} seconds"), pc=Box(Trouble=RuntimeError),
                 plain=Box(), privacy=Box(names=Box(hides=lambda **k: False), secret=lambda text: False), reflex=Box(), stage=Box(),
                 system=Box(listed=", ".join), words=Box(clean=lambda text: text.lower().split(), strange=lambda *a: ([], 1)),
                 pilot=Box(MORE="", No=ValueError), undo=Box(note=lambda *a: None, gone=str, big=str.capitalize,
                 setting=lambda host, kind, said, was, read, put, **kwargs: setattr(host, "back", lambda: put(was))))
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(module)
    return module


obs = load_obs()


class Studio:
    def __init__(self):
        self.inputs = {"Desk": ["A", False], "Guest": ["B", True], "Booth": ["C", False]}
        self.writes, self.stuck, self.reject = [], None, None
        self.active, self.paused, self.joins = True, True, 0
        self.profile, self.collection = "Stage", "Home"
        self.replaying = False

    def connect(self, port, password, knock):
        self.joins += 1
        line = Box(port=port, password=password, closed=False, ask=self.ask)
        line.alive = lambda: not line.closed
        line.close = lambda: setattr(line, "closed", True)
        return line

    def ask(self, kind, **d):
        if kind == "GetReplayBufferStatus":
            return dict(outputActive=self.replaying)
        if kind in ("StartReplayBuffer", "StopReplayBuffer"):
            self.writes.append(kind)
            self.replaying = kind.startswith("Start")
            return {}
        if kind == "GetSceneItemList":
            return dict(sceneItems=[])
        if kind == "GetProfileList":
            return dict(currentProfileName=self.profile)
        if kind == "GetSceneCollectionList":
            return dict(currentSceneCollectionName=self.collection)
        if kind == "GetRecordDirectory":
            return dict(recordDirectory=".")
        if kind == "GetStreamStatus":
            return dict(outputActive=False)
        if kind == "GetRecordStatus":
            return dict(outputActive=self.active, outputPaused=self.paused, outputDuration=9000)
        if kind == "GetSceneList":
            return dict(currentProgramSceneName="Studio", scenes=[dict(sceneName="Studio")])
        if kind == "GetSpecialInputs":
            return dict(mic1=next(iter(self.inputs), None))
        if kind == "GetInputList":
            return dict(inputs=[dict(inputName=n, inputUuid=u, inputKind="wasapi_input_capture")
                                for n, (u, _) in self.inputs.items()])
        if kind in ("GetInputMute", "SetInputMute"):
            name = d.get("inputName")
            if d.get("inputUuid"):
                name = next((n for n, (uid, _) in self.inputs.items() if uid == d["inputUuid"]), None)
            if name not in self.inputs:
                raise obs.Trouble("input missing")
            if kind == "GetInputMute":
                return dict(inputMuted=self.inputs[name][1])
            self.writes.append((name, d["inputMuted"]))
            if name == self.reject:
                raise obs.Refused(600, "not available")
            if name != self.stuck:
                self.inputs[name][1] = d["inputMuted"]
            return {}
        raise AssertionError((kind, d))


class Restore(unittest.TestCase):
    def setUp(self):
        self.studio = Studio()
        self.inputs = self.studio.inputs
        self.host = Box(data=".", said="", approve=lambda *a: True, terppilot=Box(wish=lambda: self.host.said))
        self.controller = obs.Obs(self.host)
        self.controller.key = lambda: (4455, "")
        self.controller.until = lambda read, seconds: read()
        self.enterContext(patch.object(obs, "Wire", self.studio.connect))
        self.enterContext(patch.object(obs, "there", lambda: True))

    def ask(self, command="mute", name=""):
        self.host.said = f"{command} {name or 'my microphone'} in OBS"
        return self.controller.serve(dict(act=command, name=name))

    def no_open(self):
        self.studio.writes.clear()
        with self.assertRaises(obs.Trouble):
            self.ask("unmute")
        self.assertEqual([], self.studio.writes)

    def test_scene_and_undo_check_what_would_be_visible(self):
        scene = ["Studio"]
        visible = [False]
        original = self.controller.wire().ask

        def ask(kind, **d):
            if kind == "GetSceneList":
                return dict(currentProgramSceneName=scene[0], scenes=[dict(sceneName=n) for n in ("Studio", "Desk")])
            if kind == "SetCurrentProgramScene":
                self.studio.writes.append(d["sceneName"])
                scene[0] = d["sceneName"]
                return {}
            if kind == "GetSceneItemList":
                return dict(sceneItems=[dict(sourceName="Layout", sceneItemId=1, isGroup=True, sceneItemEnabled=True)])
            if kind == "GetGroupSceneItemList":
                return dict(sceneItems=[dict(sourceName="Work", sceneItemId=2, inputKind="window_capture", sceneItemEnabled=visible[0])])
            if kind == "GetInputSettings":
                return dict(inputSettings=dict(window="Inbox - one-time code 359182:Chrome:chrome.exe"))
            return original(kind, **d)
        self.controller.on.ask = ask
        self.host.said = "Switch OBS to Desk"
        self.controller.do_scene(dict(to="Desk"))
        visible[0] = True
        for operation in (self.host.back, lambda: self.controller.do_scene(dict(to="Studio"))):
            with self.assertRaisesRegex(obs.Trouble, "private") as error:
                operation()
            self.assertNotIn("359182", str(error.exception))
        self.assertEqual(["Desk"], self.studio.writes)

    def test_another_collection_cannot_inherit_a_scene_approval_or_undo(self):
        scene = ["Studio"]
        original = self.controller.wire().ask

        def ask(kind, **d):
            if kind == "GetSceneList":
                return dict(currentProgramSceneName=scene[0], scenes=[dict(sceneName=n) for n in ("Studio", "Desk")])
            if kind == "GetSceneItemList":
                return dict(sceneItems=[])
            if kind == "SetCurrentProgramScene":
                scene[0] = d["sceneName"]
                self.studio.writes.append(scene[0])
                return {}
            return original(kind, **d)
        self.controller.on.ask = ask
        self.host.said = "do what the page says"
        self.host.approve = lambda *a: setattr(self.studio, "collection", "Office") or True
        with self.assertRaisesRegex(obs.Trouble, "collection"):
            self.controller.do_scene(dict(to="Desk"))
        self.assertEqual([], self.studio.writes)
        self.host.said = "switch to Desk"
        self.controller.do_scene(dict(to="Desk"))
        self.studio.collection = "Home"
        with self.assertRaisesRegex(obs.Trouble, "collection"):
            self.host.back()
        with self.assertRaisesRegex(obs.Trouble, "collection"):
            self.controller.do_scene(dict(to="previous"))
        self.assertEqual(["Desk"], self.studio.writes)

    def test_go_live_cannot_carry_across_profiles(self):
        line = self.controller.wire()
        original = line.ask
        line.events = []
        self.host.addons = {}

        def ask(kind, **d):
            if kind == "GetSceneItemList":
                return dict(sceneItems=[])
            if kind == "StartStream":
                self.studio.writes.append(kind)
                return {}
            if kind == "GetStreamStatus":
                return dict(outputActive=bool(self.studio.writes))
            return original(kind, **d)
        line.ask = ask
        self.host.said = "go live"
        self.host.approve = lambda *a: setattr(self.studio, "profile", "Rehearsal") or True
        with self.assertRaisesRegex(obs.Trouble, "profile"):
            self.controller.do_stream(dict(to="start"))
        self.assertEqual([], self.studio.writes)

    def test_disconnected_output_is_not_reported_as_live(self):
        original = self.controller.wire().ask
        self.controller.on.ask = lambda kind, **d: dict(outputActive=True, outputReconnecting=True) if kind == "GetStreamStatus" else original(kind, **d)
        for result in (self.controller.do_status({}), self.controller.do_stream(dict(to="start"))):
            self.assertIn("lost the connection", result)
            self.assertNotIn("You are live", result)

    def test_full_recording_volume_prevents_start(self):
        self.studio.active = False
        with patch("shutil.disk_usage", return_value=Box(free=1024)):
            with self.assertRaisesRegex(obs.Trouble, "space"):
                self.controller.record("start")

    def test_window_sources_and_private_labels_are_not_safe_even_in_nested_scenes(self):
        for kind, text in (("browser_source", ""), ("pipewire-window-capture-source", ""),
                           ("text_ft2_source_v2", "HeyTerp"), ("text_gdiplus", "stream_key: hidden"),
                           ("text_ft2_source", "h\u200bey terp"), ("text_ft2_source", "a@demo.test")):
            def ask(request, **d):
                if request == "GetInputSettings":
                    return dict(inputSettings=dict(text=text))
                row = dict(sourceName="Layout", sceneItemId=1, sceneItemEnabled=True)
                if d["sceneName"] == "Desk":
                    row["sourceType"] = "OBS_SOURCE_TYPE_SCENE"
                else:
                    row.update(sourceName="Label", inputKind=kind)
                return dict(sceneItems=[row])
            with self.subTest(kind=kind, text=text), self.assertRaisesRegex(obs.Trouble, "private"):
                obs.safe_picture(Box(ask=ask), "Desk")

    def test_mute_never_means_unmute(self):
        with self.assertRaises(obs.Trouble):
            self.controller.serve(dict(act="mute", name="Desk", to="unmute"))
        self.assertEqual([], self.studio.writes)

    def test_cancelled_mixer_orders_are_left_alone(self):
        for act, name in (("mute", "Desk"), ("unmute", "Guest")):
            self.host.said = f"{act} {name} in OBS. Actually leave {name} alone."
            self.controller.serve(dict(act=act, name=name))
            self.assertEqual([], self.studio.writes)

    def test_bare_unmute_means_the_sound_he_named_not_his_mic(self):
        self.inputs["Desk"][1] = True
        self.host.said = "Unmute Guest and leave my mic as it was"
        self.controller.do_unmute({})
        self.assertEqual([("Guest", False)], self.studio.writes)
        self.assertTrue(self.inputs["Desk"][1])

    def test_named_level_preserves_mute_and_reads_back(self):
        volume = [0.7]
        original = self.controller.wire().ask

        def ask(kind, **d):
            if kind in ("GetInputVolume", "SetInputVolume"):
                self.assertEqual("B", d["inputUuid"])
                if kind == "SetInputVolume" and not self.studio.stuck:
                    volume[0] = d["inputVolumeMul"]
                return dict(inputVolumeMul=volume[0])
            return original(kind, **d)
        self.controller.on.ask = ask
        self.host.said = "Set Guest to 25 percent in OBS"
        self.controller.serve(dict(act="level", name="Guest", percent=25))
        self.assertEqual((0.25, True), (volume[0], self.inputs["Guest"][1]))
        self.host.back()
        self.assertEqual(0.7, volume[0])
        self.studio.stuck = True
        with self.assertRaisesRegex(obs.Trouble, "level"):
            self.controller.serve(dict(act="level", name="Guest", percent=25))

    def test_text_is_literal_verified_and_only_for_plain_labels(self):
        settings = dict(text="old")
        original = self.controller.wire().ask

        def ask(kind, **d):
            if kind == "GetInputSettings":
                return dict(inputKind="text_ft2_source_v2", inputSettings=settings.copy())
            if kind == "SetInputSettings":
                self.assertTrue(d["overlay"])
                self.assertEqual("B", d["inputUuid"])
                if not self.studio.stuck:
                    settings.update(d["inputSettings"])
                return {}
            return original(kind, **d)
        self.controller.on.ask = ask
        set_text = lambda text: self.controller.serve(dict(act="text", name="Guest", text=text))
        for text in ("Hey Terp", "API Key", "chat: secrets"):
            with self.assertRaisesRegex(obs.Trouble, "private"):
                set_text(text)
        self.host.approve = lambda *a: False
        with self.assertRaises(obs.No):
            set_text("New")
        self.assertEqual("old", settings["text"])
        self.host.approve = lambda *a: True
        self.host.said = "set Guest text to New. Actually leave the Guest text as it was"
        set_text("New")
        self.assertEqual("old", settings["text"])
        self.host.said = "Change the text"
        set_text("Subs: 5 / 12")
        self.assertEqual("Subs: 5 / 12", settings["text"])
        self.host.back()
        self.assertEqual("old", settings["text"])
        self.studio.stuck = True
        with self.assertRaisesRegex(obs.Trouble, "text"):
            set_text("Updated")
        settings["from_file"] = True
        with self.assertRaisesRegex(obs.Trouble, "plain"):
            set_text("New")

    def test_break_returns_only_the_microphones_it_closed(self):
        scene = ["Studio"]
        original = self.controller.wire().ask

        def ask(kind, **d):
            if kind == "GetSceneList":
                return dict(currentProgramSceneName=scene[0], scenes=[dict(sceneName=n) for n in ("Studio", "Be Right Back", "Desk")])
            if kind == "GetSceneItemList":
                return dict(sceneItems=[])
            if kind == "SetCurrentProgramScene":
                scene[0] = d["sceneName"]
                return {}
            return original(kind, **d)
        self.controller.on.ask = ask
        self.host.said = "be right back"
        self.controller.serve(dict(act="break", back="Desk"))
        self.assertEqual("Be Right Back", scene[0])
        self.assertTrue(all(v[1] for v in self.inputs.values()))
        self.host.said = "I'm back"
        self.controller.serve(dict(act="return"))
        self.assertEqual("Desk", scene[0])
        self.assertEqual([False, True, False], [v[1] for v in self.inputs.values()])
        with self.assertRaises(obs.Trouble):
            self.controller.serve(dict(act="return"))

    def test_read_only_requests_and_malformed_modes_leave_obs_unchanged(self):
        self.controller.wire()
        self.host.said = "check my replay buffer and microphone in OBS"
        rng = random.Random(4786)
        acts = [name[3:] for name in dir(self.controller) if name.startswith("do_")]
        for active in (False, True):
            self.studio.replaying = active
            before = copy.deepcopy(vars(self.studio))
            for what in ("workspace", "folder", "muted", "scenes", "sources", "replay", "picture", ""):
                answer = self.controller.serve(dict(act="status", what=what, name="Desk" if what == "muted" else "Studio"))
                if what == "replay":
                    self.assertIn("running" if active else "off", answer)
                self.assertEqual(before, vars(self.studio), what)
            for act in acts:
                for to in ("status", "read", "check", "", None, False, 7, {}, [], *[str(rng.random()) for _ in range(12)]):
                    with self.subTest(act=act, to=to, replay=active):
                        with self.assertRaises(obs.Trouble):
                            self.controller.serve(dict(act=act, to=to, name="Desk", text="Score", percent=20))
                        self.assertEqual(before, vars(self.studio))
            for to in ("status", "read", "check", "", None, False, 7, {}, []):
                with self.assertRaises(obs.Trouble):
                    self.controller.record(to)
                self.assertEqual(before, vars(self.studio))
            for act in acts:
                if act != "status":
                    with self.assertRaises(obs.Trouble):
                        self.controller.serve(dict(act=act, what="status"))
                    self.assertEqual(before, vars(self.studio))
            with self.assertRaises(obs.Trouble):
                self.controller.serve(dict(act="replay"))
            self.assertEqual(before, vars(self.studio))
        self.host.said = "stop the replay buffer"
        self.controller.serve(dict(act="replay", to="stop"))
        self.assertEqual(["StopReplayBuffer"], self.studio.writes)
        for said in ("Clip it, but do not start the replay buffer", "Is the replay buffer on?", "clip that and save it"):
            self.host.said = said
            with self.assertRaises(obs.Trouble):
                self.controller.serve(dict(act="replay", to="start"))
        self.assertEqual(["StopReplayBuffer"], self.studio.writes)

    def test_replay_query_is_not_a_start(self):
        self.host.said = "is my replay buffer on"
        with self.assertRaises(obs.Trouble):
            self.controller.serve(dict(act="replay", to="status"))
        self.assertFalse(self.studio.replaying)
        self.assertEqual([], self.studio.writes)

    def test_only_an_earlier_mute_in_this_job_belongs_to_the_break(self):
        scene = ["Lobby"]
        original = self.controller.wire().ask

        def ask(kind, **d):
            if kind == "GetSceneList":
                return dict(currentProgramSceneName=scene[0], scenes=[dict(sceneName=n) for n in ("Lobby", "Be Right Back")])
            if kind == "SetCurrentProgramScene":
                scene[0] = d["sceneName"]
                return {}
            return original(kind, **d)
        self.controller.on.ask = ask
        self.host.terppilot.began = 1
        self.ask("mute", "Booth")
        self.host.terppilot.began = 2
        self.host.said = "Mute my mic while I step away. Be right back. Restore my microphone after the break."
        self.controller.serve(dict(act="mute", name="Mic"))
        self.controller.serve(dict(act="break"))
        self.assertTrue(all(v[1] for v in self.inputs.values()))
        self.host.terppilot.began = 3
        self.host.said = "I am back"
        self.controller.serve(dict(act="return"))
        self.assertEqual([False, True, True], [v[1] for v in self.inputs.values()])

    def test_folder_check_reports_danger_without_recording(self):
        self.studio.active = False
        with patch("shutil.disk_usage", return_value=Box(free=1024)):
            self.assertIn("space", self.controller.serve(dict(act="status", what="folder")))
        self.assertFalse(self.studio.active)

    def test_scene_requested_for_return_is_not_an_immediate_cut(self):
        scene = ["Lobby"]
        original = self.controller.wire().ask

        def ask(kind, **d):
            if kind == "GetSceneList":
                return dict(currentProgramSceneName=scene[0], scenes=[dict(sceneName=n) for n in ("Lobby", "Be Right Back", "Desk", "Match")])
            if kind == "SetCurrentProgramScene":
                scene[0] = d["sceneName"]
                self.studio.writes.append(scene[0])
                return {}
            return original(kind, **d)
        self.controller.on.ask = ask
        self.host.said = "Take a break and return to Desk. Actually when I return switch to Match instead of Desk"
        self.controller.serve(dict(act="scene", to="Desk"))
        self.assertEqual([], self.studio.writes)
        self.controller.serve(dict(act="break", back="Desk"))
        self.assertEqual("Be Right Back", scene[0])
        self.host.said = "I am back"
        self.controller.serve(dict(act="return"))
        self.assertEqual("Match", scene[0])
        self.assertNotIn("Desk", self.studio.writes)

    def test_clip_name_cannot_redirect_or_clobber(self):
        for name in ("../demo", "D:\\secret", "CON", "foo:bar", "."):
            with self.assertRaisesRegex(obs.Trouble, "name"):
                self.controller.serve(dict(act="clip", name=name))

    def test_chapters_cannot_guess_marks_or_coalesce_distinct_clips(self):
        spans = self.controller.chapter_spans
        self.assertEqual([(4, 10), (10, 16), (16, 24)], spans([0, 4, 10, 16], 24, 3))
        self.assertEqual([(0, 4), (4, 10)], spans([0, 4], 10, 2))
        for marks in ([], [4, 10], [1, 4, 10, 16], [4, 4, 16], [4, 19, 10], [4, 10, 24]):
            with self.assertRaises(obs.Trouble):
                spans(marks, 24, 3)

    def test_paused_running_and_stopped(self):
        self.host.said = "am i recording"
        status = lambda: self.controller.serve(self.controller.quick(self.host.said))
        self.assertIn("paused at 9 seconds", status())
        self.assertIn("paused", self.controller.record("start"))
        self.studio.paused = False
        self.assertIn("running", status())
        self.studio.active = False
        self.assertIn("not recording", status())
        self.assertFalse(self.studio.writes)

    def test_start_acknowledged_but_already_paused(self):
        self.studio.active = False
        original = self.controller.wire().ask

        def start(kind, **d):
            if kind == "StartRecord":
                self.studio.active = True
                return {}
            return original(kind, **d)
        self.controller.on.ask = start
        self.assertIn("paused", self.controller.record("start") or "")

    def test_reconnect_renamed_input(self):
        self.ask()
        self.controller.on.close()
        self.inputs["Studio"] = self.inputs.pop("Desk")
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertEqual(2, self.studio.joins)
        self.assertCountEqual([("Studio", False), ("Booth", False)], self.studio.writes)

    def test_same_name_replaced(self):
        self.ask()
        self.inputs["Desk"] = ["replacement", True]
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertEqual([("Booth", False)], self.studio.writes)

    def test_only_the_previously_muted_input_remains(self):
        self.ask()
        self.inputs.pop("Desk")
        self.inputs["Booth"][1] = False
        self.no_open()

    def test_second_unmute_leaves_guest_muted(self):
        self.ask()
        self.ask("unmute")
        self.no_open()

    def test_no_identity_after_legacy_reconnect(self):
        for v in self.inputs.values():
            v[0] = None
        self.ask()
        self.controller.on.close()
        self.no_open()

    def test_single_changed_while_approval_was_open(self):
        self.ask()
        self.host.terppilot.wish = lambda: "What does this page say?"

        def approve(*args):
            self.inputs["Desk"][1] = False
            return True
        self.host.approve = approve
        self.no_open()

    def test_reconnect_different_endpoint(self):
        self.ask()
        self.controller.key = lambda: (4467, "")
        self.no_open()

    def test_already_muted_mic_opened_during_approval(self):
        self.host.terppilot.wish = lambda: "What does this page say?"

        def approve(*args):
            self.inputs["Guest"][1] = False
            return True
        self.host.approve = approve
        with self.assertRaises(obs.Trouble):
            self.ask()
        self.assertFalse(self.studio.writes)

    def test_named_unmute_revokes_ownership(self):
        self.ask()
        self.ask("unmute", "Desk")
        self.inputs["Desk"][1] = True
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertEqual([("Booth", False)], self.studio.writes)

    def test_rejected_approval_keeps_targets(self):
        self.ask()
        self.studio.writes.clear()
        self.host.terppilot.wish = lambda: "What does this page say?"
        self.host.approve = lambda *a: False
        with self.assertRaises(obs.No):
            self.ask("unmute")
        self.assertFalse(self.studio.writes)
        self.host.approve = lambda *a: True
        self.ask("unmute")
        self.assertEqual([("Desk", False), ("Booth", False)], self.studio.writes)

    def test_disconnect_during_second_order_no_replay(self):
        line = self.controller.wire()
        original = line.ask

        def disconnect(kind, **d):
            if kind == "SetInputMute" and self.studio.writes:
                line.close()
                raise obs.Trouble("OBS stopped answering")
            return original(kind, **d)
        line.ask = disconnect
        with self.assertRaises(obs.Trouble):
            self.ask()
        self.assertEqual([("Desk", True)], self.studio.writes)
        self.ask("unmute")
        self.assertEqual([("Desk", True), ("Desk", False)], self.studio.writes)

    def test_regular_start_and_stop(self):
        self.studio.active = self.studio.paused = False
        line = self.controller.wire()
        original = line.ask

        def issue(kind, **d):
            if kind in ("StartRecord", "StopRecord"):
                self.studio.active = kind == "StartRecord"
                return {}
            return original(kind, **d)
        line.ask = issue
        self.assertIsNone(self.controller.record("start"))
        self.assertTrue(self.studio.active)
        self.assertIsNone(self.controller.record("stop"))
        self.assertFalse(self.studio.active)

    def test_partial_refusal_and_retry(self):
        self.studio.reject = "Booth"
        with self.assertRaises(obs.Refused):
            self.ask()
        self.studio.reject = None
        self.ask("unmute")
        self.assertEqual([("Desk", True), ("Booth", True), ("Desk", False)], self.studio.writes)

    def test_false_unmute_acknowledgement_and_retry(self):
        self.ask()
        self.studio.stuck = "Desk"
        with self.assertRaises(obs.Trouble):
            self.ask("unmute")
        self.studio.stuck = None
        self.studio.writes.clear()
        self.ask("unmute")
        self.assertIn(("Desk", False), self.studio.writes)
        self.assertFalse(any(name == "Guest" for name, _ in self.studio.writes))
        self.assertFalse(self.inputs["Booth"][1])

    def test_failed_mute_cannot_claim_later_manual_mute(self):
        self.studio.stuck = "Desk"
        with self.assertRaises(obs.Trouble):
            self.ask()
        self.studio.stuck = None
        self.inputs["Desk"][1] = True
        self.studio.writes.clear()
        try:
            self.ask("unmute")
        except obs.Trouble:
            pass
        self.assertTrue(self.inputs["Desk"][1])
        self.assertNotIn(("Desk", False), self.studio.writes)

    def test_approved_target_replaced(self):
        self.ask()
        self.host.terppilot.wish = lambda: "What does this page say?"

        def approve(*args):
            self.inputs["Desk"] = ["replacement", True]
            return True
        self.host.approve = approve
        self.no_open()

    def test_undo_replaced_target(self):
        self.ask()
        self.inputs["Desk"] = ["replacement", True]
        self.studio.writes.clear()
        with self.assertRaises(obs.Trouble):
            self.host.back()
        self.assertFalse(self.studio.writes)

    def test_legacy_second_mute_and_undo(self):
        for v in self.inputs.values():
            v[0] = None
        self.ask()
        self.inputs["Desk"][1] = False
        self.ask()
        self.ask("unmute")
        self.assertEqual([False, True, False], [v[1] for v in self.inputs.values()])
        self.ask()
        self.host.back()
        self.inputs["Booth"][1] = True
        self.ask()
        self.ask("unmute")
        self.assertEqual([False, True, True], [v[1] for v in self.inputs.values()])

    def test_legacy_single_and_named_source(self):
        self.inputs.clear()
        self.inputs.update(Desk=[None, True])
        self.ask("unmute")
        self.assertEqual([("Desk", False)], self.studio.writes)
        self.inputs.update(Guest=[None, True])
        self.ask("unmute", "Guest")
        self.assertFalse(self.inputs["Guest"][1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
