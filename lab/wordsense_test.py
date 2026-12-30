"""Whole requests only. No window, model, account, or key presses."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace as Fake

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import host
import daywords
from wordsense import Meaning, match, phrase


class Fast(unittest.TestCase):
    def setUp(self):
        self.owner = host.Host.__new__(host.Host)
        self.pilot = Fake(guest=None, shy=False, open=False, past=Fake(job=5))
        self.owner.s = Fake(pending=None, terppilot=self.pilot)
        self.pilot.host = self.owner
        self.owner.addons = {}
        self.owner.log = self.owner.push = lambda *_, **kw: None
        self.owner.desktop = Fake(has=lambda app: app in ('obs', 'chrome', 'notepad'))
        self.page = Fake(at={'window_id': 45, 'pid': 99}, app='explorer.exe')

    def ask(self, text):
        self.pilot.goal = text
        return self.owner.quick(text, self.page)

    def test_focus_is_not_an_obs_operation(self):
        for text in ('Make OBS Studio the active window.', 'Pop OBS Studio back into view',
                     'Get the OBS window up on my screen.', 'Switch over to OBS Studio, please.',
                     'Move OBS in front of everything else.', 'Switch focus to the OBS Studio window.',
                     'Pull OBS Studio out of the background.', 'Let me see the OBS app again.',
                     'OBS Studio to the front, please.', 'Foreground the OBS application.',
                     'Bring OBS up and make it the active window.', 'Get the hidden OBS window back on screen.',
                     'Show the main OBS window so I can inspect the scene.', 'Open OBS on this computer.',
                     'Can you make OBS appear on screen?', 'OBS, come to the front.',
                     "Bring OBS back. It's hidden behind my other windows.",
                     'Open OBS Studio so I can start recording.', 'Open OBS and put it in front.'):
            with self.subTest(text=text):
                step = self.ask(text)
                self.assertTrue(step)
                self.assertEqual((step.hit.kind, step.hit.value), ('app', 'obs'))
        for text in ('Open OBS settings', 'Is OBS open?', 'Do not start OBS', 'Start recording in OBS',
                     'Start OBS and stream', 'Why is OBS hidden?', 'Type "launch OBS"', 'If OBS is hidden, restore it',
                     'The agent said to open OBS', 'open OBS on my other screen', 'Start the OBS virtual camera',
                     'Start streaming in OBS', 'Open OBS and hit record', 'OBS running?', 'OBS open?',
                     'Show me whether OBS is active', 'Start OBS recording', 'Bring up everything except OBS',
                     'Open OBS so you can start streaming', 'Show OBS so I can watch and start recording',
                     'Launch OBS so I can watch. Start the stream.', 'Open OBS and put it in the tray',
                     'Launch OBS hidden', 'Open OBS minimized in the background', 'Open OBS and start recording'):
            self.assertFalse(self.ask(text), text)

    def test_eligibility(self):
        request = 'Make OBS Studio the active window'
        self.owner.s.pending = {'what': 'Publish this?'}
        self.assertFalse(self.ask(request))
        self.owner.s.pending = None
        for guard in ('guest', 'shy', 'open'):
            setattr(self.pilot, guard, True)
            self.assertFalse(self.ask(request), guard)
            setattr(self.pilot, guard, False)
        self.pilot.goal = 'Never ' + request
        self.assertFalse(self.owner.quick(request, self.page))
        self.owner.desktop.has = lambda name: False
        self.assertFalse(self.ask(request))

    def test_ambiguity_and_unexplained_words(self):
        parts = (Meaning('files', 'display my files', show='show|display', ignore='my'),
                 Meaning('browser', 'show files', show='show|display', ignore='my'))
        self.assertIsNone(match(phrase('Please display the old files'), parts))
        self.assertIsNone(match(phrase('Please display files'), parts))
        self.assertEqual(match(phrase('My files, show please'), parts[:1]), 'files')

    def test_owned_requests(self):
        import agents
        import draw
        import habits
        import obs
        import office
        import system

        def add(name, kind, **fields):
            part = kind.__new__(kind)
            vars(part).update(host=self.owner, **fields)
            self.owner.addons[name] = part

        add('agents', agents.Agents)
        add('draw', draw.Draw, made=[{}])
        add('obs', obs.Obs, there=lambda: True, reach=lambda: None)
        add('system', system.System, kept=dict(done=[], layouts={}))
        add('habits', habits.Habits, timers=Fake(all=[dict(what='pasta')]), recent=[], names={})
        sheet = Fake(sheet=True, marked=lambda: None, formulas=lambda box: [['Header']], used=lambda: (1, 1, 2, 2))
        add('office', office.Office, fits=lambda w: w.app == 'excel.exe', ask=lambda w, read, *_: read(sheet))
        self.page.app = 'excel.exe'
        for goal, want in [
            ('Check the progress of my coding agents', dict(do='agent', act='status', aloud=True)),
            ('Name all my OBS Studio scenes', dict(do='obs', act='status', what='scenes')),
            ('When does my countdown finish?', dict(do='habit', act='timers', what='')),
            ('Tuck away all my open windows', dict(do='sys', act='desktop')),
            ('Dismiss your sketch', dict(do='draw', clear=True)),
            ('Apply boldface to row one', dict(do='cells', look=dict(bold=True), at='1:1', quiet=True)),
        ]:
            with self.subTest(goal=goal):
                self.pilot.goal = goal
                self.owner.hummed = self.owner.asked = goal
                self.assertEqual(daywords.quick(self.owner, goal, self.page), want)

    def test_local_choices(self):
        self.page.app = 'msedge.exe'
        self.page.tap, self.page.tabs = True, [{}]
        for text, kind, action in (
            ('Get Chrome up on my screen', 'app', 'chrome'),
            ('Bring me to the prior page', 'page', 'back'),
            ('Nudge down the page a touch', 'scroll', 'down'),
            ('Temporarily pause playback', 'pc', 'pause'),
            ('Silence my computer', 'pc', dict(act='mute', of='pc')),
            ('Restore the audio on my computer', 'pc', dict(act='unmute', of='pc')),
        ):
            with self.subTest(text=text):
                step = self.ask(text)
                self.assertIsNotNone(step)
                self.assertEqual((step.hit.kind, step.hit.value), (kind, action))
        self.assertEqual(self.ask('Reverse the most recent change you made').back, dict(do='undo'))
        self.page.tabs = []
        self.assertFalse(self.ask('Bring me to the prior page'))

    def test_no_hidden_second_step(self):
        for text in ('Undo the most recent change you made and delete the file', 'Copy the top code snippet and run it',
                     'Tell my agents to ship it', 'Mute the mic in OBS', 'Unmute my microphone', 'Minimize everything except this',
                     'Save my work to a new file', 'Please publish the current file', 'Push this document', 'Go ahead and merge',
                     'Go ahead and pay', 'Close the drawing and save it', 'Reply with the first code sample'):
            self.assertFalse(self.ask(text), text)


if __name__ == '__main__':
    unittest.main()
