"""Pure recording-driver checks: no windows, sound, network or microphone.

    python lab/rehearsal_test.py
"""
from here import ROOT
import copy
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
import course
import habits
import teach


class Driver:
    def __init__(self):
        self.effects, self.spoken = [], []
        self.said, self.order, self.by_phone = "", "", False
        self.addons = {}
        self.desktop = SimpleNamespace(current=lambda: SimpleNamespace(at={"window_id": 7}, app="editor.exe"))
    def effect(self, *args, **kwargs):
        self.effects.append((args, kwargs))
        raise AssertionError("Rehearsal reached an effect")
    do = approve = log = push = effect
    def say(self, text): self.spoken.append(text)


def row(name, role="Button", **more):
    return dict(id=1, label=name, role=role, hint="", at=(0, 0, 100, 30),
                enabled=True, focused=False, selected=None, value="", **more)


def recorded(name, **more):
    return dict(do="click", name=name, role="Button", auto="", near=[], side=[],
                of=1, nth=0, asks=False, app="editor.exe", url="", title="Editor", on=None, **more)


class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.host = Driver()
        self.h = habits.Habits.__new__(habits.Habits)
        self.h.host = self.host
        self.h.state = dict(course={}, routines={}, watchers=[], schedules=[])
        self.h.names, self.h.running, self.h.turn, self.h.closed = {}, set(), 0, False
        self.h.lock, self.h.timers, self.h.recent = threading.RLock(), None, []
        self.h.begun()
        self.h.jot = self.h.save = self.host.effect
        self.t = teach.Teach(self.host)
        self.host.teach = self.t
        self.host.addons.update(teach=self.t, habits=self.h,
                                agent=SimpleNamespace(quick=self.host.effect, serve=self.host.effect),
                                custom=SimpleNamespace(quick=self.host.effect, serve=self.host.effect))
        self.view = SimpleNamespace(app="editor.exe", title="Editor", url="", body=[row("Next"), row("Send")], tabs=[], extra=[], text="Ready")
        self.view.body[1]["id"] = 2
        self.snapshot = patch.object(teach.Teach, "snapshot", return_value=self.view, create=True)
        self.snapshot.start()
        self.addCleanup(self.snapshot.stop)

    def routine(self, name="morning check", steps=None, taught=None, **more):
        self.h.state["routines"][name] = dict(steps=steps or ['Press "Next"', 'Press "Send"', 'Press "Gone"'], **more)
        if taught is not None: self.h.state["routines"][name]["taught"] = taught
        self.h.names[name] = name
        return name

    def rehearse(self, text):
        self.host.said = text
        before = copy.deepcopy(self.h.state)
        step = self.h.quick(text)
        self.assertIsNotNone(step, text)
        self.assertEqual(step["act"], "rehearse")
        with patch("builtins.open", side_effect=self.host.effect), patch("io.open", side_effect=self.host.effect):
            result = self.h.serve(step)
        self.assertEqual(self.h.state, before)
        self.assertEqual(self.host.effects, [])
        self.assertFalse(self.h.running)
        return result

    def test_saved_controls_report_found_yes_missing(self):
        self.routine(taught={f'Press "{n}"': recorded(n) for n in ("Next", "Send", "Gone")}, blanks={})
        result = self.rehearse("show me what morning check would do")
        self.assertIn("would work", result)
        self.assertIn("needs your yes", result)
        self.assertIn("cannot find", result)
        self.assertIn("Nothing was done", result)

    def test_current_routine_alias_never_runs(self):
        self.routine(steps=["press Next"])
        self.h.state["course"] = course.new("morning check", ["press Next"])
        self.assertIn("would work", self.rehearse("show me what this routine would do"))

    def test_addons_agents_and_unknown_steps_are_not_invoked(self):
        self.routine(steps=["ask Codex to send the report", "custom export to file", "save the report", "press Next"])
        result = self.rehearse("dry run morning check")
        self.assertIn("cannot check", result)
        self.assertIn("needs your yes", result)
        self.assertIn("would work", result)

    def test_nested_repeats_and_both_branches_are_inspected(self):
        self.routine("inner work", ["press Send", "press Gone"])
        self.routine(steps=["repeat 2 times: press Next", "if it says Ready, run inner work, otherwise press Missing", "wait 10 seconds", "say: yes"])
        result = self.rehearse("rehearse morning check")
        self.assertGreaterEqual(result.count("would work"), 2)
        self.assertIn("Missing", result)
        self.assertIn("Gone", result)
        self.assertEqual(self.host.spoken, [])

    def test_taught_blanks_do_not_reset_live_replay(self):
        d = recorded("Subject")
        d.update(do="set", role="Edit", text="launch", **{"as": "topic"}, add=False, empty=True)
        self.view.body = [row("Subject", "Edit")]
        self.routine(steps=["write launch"], taught={"write launch": d}, blanks={"topic": "launch"})
        self.t.hwnd, self.t.armed = 99, ("live step", {"do": "click"})
        result = self.rehearse("dry run morning check with roadmap")
        self.assertIn("roadmap", result)
        self.assertEqual(self.t.hwnd, 99)
        self.assertEqual(self.t.armed, ("live step", {"do": "click"}))

    def test_disabled_and_ambiguous_are_not_working(self):
        self.view.body = [dict(row("Next"), enabled=False), row("Send"), dict(row("Send"), id=3)]
        self.routine(taught={f'Press "{n}"': recorded(n) for n in ("Next", "Send", "Gone")}, blanks={})
        result = self.rehearse("dry run morning check")
        self.assertIn("disabled", result)
        self.assertIn("cannot tell", result)
        self.assertNotIn("would work", result)

    def test_missing_window_and_missing_blanks_never_execute(self):
        self.routine(steps=["press Next", "send {topic}"])
        with self.assertRaises(habits.Trouble): self.rehearse("dry run morning check")
        self.view = None
        with patch.object(teach.Teach, "snapshot", return_value=None):
            self.assertIn("cannot", self.rehearse("dry run morning check with news"))

    def test_passive_snapshot_never_wakes_or_acts(self):
        self.snapshot.stop()
        rows = self.view.body
        root = SimpleNamespace(CurrentName="Editor", FindAllBuildCache=lambda *a: rows)
        client = SimpleNamespace(ElementFromHandle=lambda hwnd: root, showing=object(), wanted=object())
        with patch("teach.page.client", return_value=client), patch("teach.page.showing", return_value=None), \
                patch("teach.page.rows_of", side_effect=lambda got, known, web: got), \
                patch("teach.gaming.closed", return_value=""), \
                patch("teach.page.wake", side_effect=self.host.effect), \
                patch("teach.page.awake", side_effect=self.host.effect), \
                patch("teach.Sight.read", side_effect=self.host.effect), \
                patch("builtins.open", side_effect=self.host.effect), patch("io.open", side_effect=self.host.effect):
            got = teach.Teach.snapshot(self.host)
        self.assertEqual(got.body, rows)
        self.assertEqual(got.title, "Editor")
        self.assertEqual(self.host.effects, [])

    def test_private_window_is_not_read(self):
        self.snapshot.stop()
        with patch("teach.page.client", return_value=SimpleNamespace(ElementFromHandle=self.host.effect)), \
                patch("teach.gaming.closed", return_value="private"):
            with self.assertRaises(habits.Trouble):
                teach.Teach.snapshot(self.host)
        self.assertEqual(self.host.effects, [])

    def test_name_and_manners_around_it(self):
        self.routine(steps=["press Next"]); self.routine("breakfast for me", steps=["press Send"])
        for text in ("Hey Terp, dry run morning check", "Hey TerpPilot, show me what morning check would do.", "Um, rehearse morning check", "Hmm, rehearse morning check", "Dry run morning check, please.",
                     "Could you show me what morning check would do, please?", "rehearse morning check for me", "Do a dry run of morning check, thanks."):
            self.assertIn("Rehearsal of morning check", self.rehearse(text), text)
            with self.assertRaises(habits.Trouble): self.h.run(dict(name="morning check"), None)
        self.assertIn("Rehearsal of breakfast for me", self.rehearse("rehearse breakfast for me"))
        self.assertEqual(self.host.effects, [])

    def test_rehearsal_is_not_learned_as_an_action(self):
        self.routine(steps=["press Next"])
        self.h.lesson_noted = self.host.effect
        self.h.noted("dry run morning check", dict(status="done", steps=[dict(do="habit", act="rehearse")]))
        self.assertEqual(self.h.recent, [])
        self.assertEqual(self.host.effects, [])

    def test_model_cannot_change_rehearsal_to_run(self):
        self.routine(steps=["press Next"])
        self.host.said = "show me what morning check would do"
        with self.assertRaises(habits.Trouble):
            self.h.run(dict(name="morning check"), None)
        self.assertEqual(self.host.effects, [])

    def test_two_step_run_does_not_announce_or_wait(self):
        self.h.jot = lambda: None
        self.h.followed = lambda: None
        self.host.push = lambda **k: None
        self.host.log = lambda *a, **k: None
        events = []
        self.host.say = lambda text: events.append("said")
        self.h.dispatch = lambda *a: (events.append("acted"), dict(status="done"))[1]
        asks = [("press Next", None, None), ("press Finish", None, None)]
        run = course.new("morning check", [a[0] for a in asks])
        self.h.state["course"] = run
        self.h.running.add("morning check")
        with patch("course.preview", side_effect=self.host.effect):
            self.h.go("morning check", asks, 0, [0, 1], run)
        self.assertEqual(events[:2], ["acted", "acted"])
        self.assertEqual(self.host.effects, [])

    def test_short_plan_is_empty(self):
        self.assertEqual(course.preview(["press Next"]), "")
        self.assertEqual(course.preview(["press Next", "press Send"]), "")

    def test_long_plan_is_short_and_before_dispatch(self):
        self.h.runs, self.h.pausing, self.h.touched = 0, False, False
        self.h.followed = lambda: None
        self.h.jot = lambda: None
        self.host.push = lambda **k: None
        self.host.log = lambda *a, **k: None
        events = []
        self.host.say = lambda text: events.append(("plan", text))
        self.h.dispatch = lambda *a: (events.append(("act", a[0])), dict(status="done"))[1]
        asks = [(s, None, None) for s in ("press Next", "press Send", "press Finish")]
        run = course.new("morning check", [a[0] for a in asks])
        self.h.state["course"] = run
        self.h.running.add("morning check")
        self.h.go("morning check", asks, 0, [0, 1, 2], run)
        self.assertEqual(events[0][0], "plan")
        self.assertLessEqual(len(events[0][1]), 220)
        self.assertIn("let me do it", events[0][1])
        self.assertEqual([e[0] for e in events[1:4]], ["act"] * 3)

    def test_stop_during_plan_prevents_first_action(self):
        self.h.jot = lambda: None
        self.h.followed = lambda: None
        self.host.push = lambda **k: None
        self.host.say = lambda text: self.h.stop()
        self.h.dispatch = self.host.effect
        asks = [(s, None, None) for s in ("one", "two", "three")]
        run = course.new("morning check", [a[0] for a in asks])
        self.h.state["course"] = run
        self.h.running.add("morning check")
        self.h.go("morning check", asks, 0, [0, 1, 2], run)
        self.assertEqual(self.host.effects, [])
        self.assertEqual(run["how"], "stopped")


if __name__ == "__main__":
    unittest.main()
