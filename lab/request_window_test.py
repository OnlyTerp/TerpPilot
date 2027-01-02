"""The window a request was about can disappear while the bar or the planner has the turn."""
import time
import unittest
from unittest.mock import patch

import horizon_test as rig
from horizon_test import app, pilot


class RequestWindow(unittest.TestCase):
    begin, until = rig.Calls.begin, rig.Calls.until

    def setUp(self):
        self.first = rig.Stage()
        self.other = rig.Stage()
        self.other.at = dict(window_id=8, pid=1)
        self.other.mark('Confidential draft')
        self.windows = {7: self.first, 8: self.other}
        def pid(hwnd):
            return self.windows[hwnd].at['pid'] if hwnd in self.windows else 0
        self.enterContext(patch.object(pilot, 'owner', pid))
        self.enterContext(patch.object(app, 'window_owner', pid, create=True))
        self.s = self.begin(self.first, self.plan)
        self.s.outcome = None
        self.s.habit = app.turns.Habit()
        desk = self.s.desktop
        desk.front, desk.allowed = 7, lambda who: who == 1
        desk.known = self.windows.get
        desk.current = lambda: self.windows.get(desk.front, self.other)
        self.server = app.Server.__new__(app.Server)
        self.server.session, self.server.windows = self.s, dict(capsule=90)
        self.enterContext(patch.object(app.native.u, 'GetForegroundWindow', return_value=7))
        self.enterContext(patch.object(app.native.u, 'IsWindowVisible', return_value=True))
        self.enterContext(patch.object(app.native.u, 'IsIconic', return_value=False))
        self.enterContext(patch.object(app.native.u, 'GetWindowLongW', return_value=0))
        self.enterContext(patch.object(app.native, 'shape', return_value=(0,) * 6))
        self.server.works_in()
        app.native.u.GetForegroundWindow.return_value = 90
        self.during = False

    def leave(self):
        self.windows.pop(7, None)
        self.s.desktop.front = 8

    def plan(self, prompt):
        if self.during:
            self.leave()
        if len(self.s.terppilot.brain.prompts) == 1:
            return [dict(do='click', id=1), dict(do='look')]
        return [dict(do='answer', say='Adjusted.')]

    def submit(self, text='Adjust the layout here.', spoken=False):
        s = self.s
        if spoken:
            s.onset = time.perf_counter()
            s.begins()
            self.leave()
            s.deliver_turn(text, s.onset, s.epoch, s.speech_cut, None)
        else:
            self.server.asks(dict(t='type', text=text))
        self.until(s, lambda: any(k == 'result' for k, _ in s.records))
        return next(r for k, r in s.records if k == 'result')

    def closed(self, **kwargs):
        result = self.submit(**kwargs)
        self.assertEqual(self.first.did + self.other.did, [], result)
        self.assertNotIn('Confidential draft', str(self.s.terppilot.brain.prompts))
        self.assertIn('window was closed', result['say'])

    def test_closed_before_first_look(self):
        self.leave()
        self.closed(text='Adjust the layout.')

    def test_closed_while_the_text_shortcut_reads(self):
        def read(*args, **kwargs):
            self.leave()
            return dict(status='fail', say='That box does not let me read its text.', steps=[], calls=0)
        self.s.terppilot.reflex = read
        self.closed(text='Change the word grey to orange in this document.')

    def test_closed_while_answering(self):
        self.during = True
        self.closed()

    def test_same_program_and_title_after_close(self):
        self.leave()
        self.other.at = dict(window_id=7, pid=2)
        self.windows[7] = self.other
        self.closed(text='Adjust the layout in this document.')

    def test_spoken_when_he_began(self):
        self.closed(spoken=True)

    def test_focus_alone_does_not_redirect_work(self):
        self.s.desktop.front = 8
        result = self.submit()
        self.assertEqual((self.first.did, self.other.did), (['Adjust'], []), result)

    def test_spoken_question_on_the_bare_desktop_has_no_closed_window(self):
        s = self.s
        s.desktop.front = 42
        s.desktop.current = lambda: None
        self.enterContext(patch.object(app.went, "bare", lambda hwnd: hwnd == 42))
        self.enterContext(patch.object(app, "window_owner", lambda hwnd: 9))
        self.enterContext(patch.object(pilot, "owner", lambda hwnd: 9))
        s.terppilot.brain.plan = lambda prompt: [dict(do="answer", say="It bends light.")]
        result = self.submit("Explain refraction in one sentence.", spoken=True)
        self.assertIn("bends light", result["say"], s.records)
        self.assertEqual(self.first.did + self.other.did, [])

    def test_explicit_system_volume_needs_no_window(self):
        changes = []
        self.enterContext(patch.object(app.pc, "volume", return_value=(40, False)))
        self.s.terppilot.services["pc"] = lambda step, page: changes.append((step["act"], step.get("to"), step.get("of")))
        self.leave()
        result = self.submit("Set the system volume to 25 percent")
        self.assertEqual(changes, [("volume", 25, "pc")], result)
        self.assertEqual(self.first.did + self.other.did, [])
        self.assertFalse(self.s.terppilot.brain.prompts)

    def test_lost_video_mute_does_not_mute_the_pc(self):
        self.enterContext(patch.object(app.pc, "volume", return_value=(40, False)))
        changes = []
        self.s.terppilot.services["pc"] = lambda step, page: changes.append(step)
        self.leave()
        self.closed(text="Mute the video")
        self.assertEqual(changes, [])

    def test_lost_window_never_reappears_after_an_independent_step(self):
        self.leave()
        self.s.terppilot.brain.plan = lambda prompt: [dict(do="timer", seconds=60), dict(do="window", window=2)]
        timers, switches = [], []
        self.s.terppilot.services["timer"] = lambda step, page: timers.append(step)
        self.s.desktop.view = lambda *args: switches.append(args) or self.other
        self.closed(text="Set a timer for one minute while you adjust the layout.")
        self.assertEqual(len(timers), 1)
        self.assertFalse(switches)

    def test_knowledge_question_survives_a_close_before_dispatch(self):
        self.leave()
        self.s.desktop.describe = lambda *args: "Confidential draft"
        self.s.terppilot.brain.plan = lambda prompt: [dict(do="answer", say="Mary Shelley.")]
        result = self.submit("Who wrote Frankenstein?")
        self.assertEqual(result["say"], "Mary Shelley.", result)
        self.assertNotIn("Confidential draft", str(self.s.terppilot.brain.prompts))

    def test_time_needs_no_window(self):
        import narrate
        s = self.s
        s.host.s = s
        addon = narrate.Narrate(s.host)
        s.host.quick = addon.quick
        s.host.owner = lambda do: addon if do in addon.DO else None
        s.terppilot.host = s.host
        self.leave()
        result = self.submit('What time is it?')
        self.assertEqual(result['status'], 'done', result)
        self.assertEqual(s.terppilot.steps[0]['act'], 'clock')
        self.assertFalse(s.terppilot.brain.prompts, result)

    def test_convert_metric_volume_keeps_us_and_imperial_targets(self):
        from pathlib import Path
        import sys
        root = str(Path(__file__).resolve().parents[1])
        if root not in sys.path:
            sys.path.insert(0, root)
        from addons.convert import addon as conv, units

        self.assertEqual(
            units.fits([units.WORDS['metric cup'], units.WORDS['fluid ounces']]),
            [('mcup', 'usfl'), ('mcup', 'ukfl')],
        )
        self.assertEqual(
            units.fits([units.WORDS['metric cup'], units.WORDS['gallons']]),
            [('mcup', 'usgal'), ('mcup', 'ukgal')],
        )
        self.assertEqual(
            units.fits([units.WORDS['uk cup'], units.WORDS['tablespoons']]),
            [('ukcup', 'mtbsp')],
        )
        self.assertEqual(
            units.fits([units.WORDS['metric tablespoon'], units.WORDS['cups']]),
            [('mtbsp', 'mcup')],
        )
        self.assertIn('US fluid ounces', conv.convert(conv.words('1 metric cup'), conv.words('fluid ounces')))
        self.assertIn('imperial fluid ounces', conv.convert(conv.words('1 metric cup'), conv.words('fluid ounces')))


if __name__ == '__main__':
    unittest.main()
