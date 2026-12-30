"""Display requests and Stop, without touching the display or starting the driver."""
from here import ROOT
import sys
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, ROOT)
import hands
import pilot
import screenpower as power


class DisplayWork(unittest.TestCase):
    def setUp(self):
        self.state, self.wakes = {}, []
        self.locked = self.enterContext(patch.object(power.native, 'locked', return_value=False))
        self.enterContext(patch.object(power, 'enabled', True))
        self.user = self.enterContext(patch.object(power, 'u'))
        self.user.SystemParametersInfoW.return_value = False
        self.user.CreateWindowExW.return_value = 42
        self.user.PeekMessageW.return_value = False
        self.user.DefWindowProcW.side_effect = lambda *args: self.wakes.append(args)
        self.enterContext(patch.object(power.Display, 'wait_for', self.light))
        self.enterContext(patch.object(power, 'k', SetThreadExecutionState=self.execution_state))

    @staticmethod
    def light(display, hwnd, old, seconds):
        display.level = 0 if old is None else 1

    def execution_state(self, flags):
        thread = threading.current_thread()
        previous = self.state.get(thread, power.CONTINUOUS)
        if flags == power.CONTINUOUS:
            self.state.pop(thread, None)
        elif flags & power.CONTINUOUS:
            self.state[thread] = flags
        return previous

    def test_wait_then_work_then_exception(self):
        with self.assertRaisesRegex(ValueError, 'bad page'):
            with power.job():
                self.assertFalse(self.wakes or self.state)
                power.need()
                self.assertEqual(list(self.state.values()), [power.CONTINUOUS | power.DISPLAY])
                power.resting()
                self.assertFalse(self.state)
                with power.job():
                    power.need()
                self.assertTrue(self.state)
                raise ValueError('bad page')
        self.assertFalse(self.state)

    def test_stop_while_a_hand_has_not_returned(self):
        worker = pilot.TerpPilot(None, None, None)
        with power.job() as worker.screen_job:
            power.need()
            self.assertTrue(self.state)
            stop = threading.Thread(target=setattr, args=(worker, 'halted', True))
            stop.start()
            stop.join(2)
            self.assertFalse(self.state)
            with self.assertRaises(power.letgo.Halt):
                power.need()
        self.assertEqual(len(self.wakes), 1)

    def test_no_work_without_an_unlocked_desktop(self):
        worker = pilot.TerpPilot(hands.Hands.__new__(hands.Hands), None, None)
        worker._work = Mock(return_value={'status': 'done'})
        for locked in True, None:
            self.locked.return_value = locked
            result = worker.run('click Print', None)
            self.assertEqual(result['status'], 'fail')
            self.assertIn("Your PC is locked, so I'm waiting", result['say'])
        worker._work.assert_not_called()
        self.assertFalse(self.wakes or self.state)

    def test_lock_during_work_releases_before_another_step(self):
        with power.job():
            power.need()
            self.locked.return_value = True
            with self.assertRaisesRegex(power.Unavailable, 'locked'):
                power.need()
            self.assertFalse(self.state)
        self.assertEqual(len(self.wakes), 1)

    def test_switch_off_or_failed_wake_cannot_be_an_empty_page(self):
        for enabled in False, True:
            power.enabled = enabled
            with power.job(), patch.object(power.Display, 'wait_for', lambda display, *_: setattr(display, 'level', 0)):
                with self.assertRaisesRegex(power.Unavailable, "screen is off.*can't read"):
                    power.need()
                self.assertEqual(len(self.wakes), int(power.enabled))
                self.assertFalse(self.state)


if __name__ == '__main__':
    unittest.main()
