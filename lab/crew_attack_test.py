"""Crew integration races, with invented windows, clocks and driver receipts only."""
import threading
import unittest
from unittest.mock import patch

from leases_test import Desk, leases


class Ownership(unittest.TestCase):
    def setUp(self):
        self.now = 100.
        self.desk = Desk({1: (10, 0, False), 2: (20, 0, False)})
        self.table = leases.Leases(self.desk, lambda: self.now)
        self.enterContext(patch.object(leases, 'HERE', self.table))
        self.enterContext(patch.object(self.table, '_watch', lambda: None))
        self.enterContext(patch.object(leases, 'WAIT', 0))
        self.blue = self.enterContext(self.table.join('blue'))

    def test_reused_handle_before_next_step(self):
        self.table.need(1)
        self.desk.windows[1] = (11, 0, False)
        with self.assertRaises(leases.Taken), self.table.step(1, wait=0):
            self.fail('step ran on the replacement window')
        with self.table.join('coral'):
            self.table.need(1)
            self.assertTrue(self.table.mine(1))

    def test_reused_handle_during_step(self):
        with self.table.step(1):
            self.desk.windows[1] = (11, 0, False)
            with self.assertRaises(leases.Taken):
                self.table.need(1)
            with self.assertRaises(leases.Taken), self.table.effect('click', 1):
                self.fail('driver entered the replacement window')

    def test_timeout_without_a_competing_owner(self):
        self.table.need(1)
        self.now += leases.LONG + 1
        with self.assertRaises(leases.Taken):
            self.table.need(1)

    def test_idle_front_and_user_return(self):
        self.desk.types(2)
        self.table.look()
        self.now += 10
        with self.assertRaises(leases.Taken):
            self.table.need(2)
        self.table.need(1)
        self.desk.types(1)
        with self.assertRaises(leases.Taken), self.table.step(1, wait=0):
            self.fail('typed over the user after they took the window back')
        self.table.allow(None, 1)
        with self.table.step(1, wait=0):
            self.assertTrue(self.table.mine(1))

    def test_tabs_share_one_window_until_the_owner_exits(self):
        typed = []
        with self.table.step(1):
            typed.append('blue')
        with self.table.join('coral'):
            with self.assertRaises(leases.Taken), self.table.step(1, wait=0):
                typed.append('coral early')
            self.table.free(self.blue)
            with self.table.step(1, wait=0):
                typed.append('coral')
        self.assertEqual(typed, ['blue', 'coral'])

    def test_dead_thread_no_longer_owns_window(self):
        def exit_without_release():
            m = leases.Member('green', thread=threading.current_thread())
            self.table.take(m, leases.window(1), stay=True)
            owners.append(self.table.who(leases.window(1)))
        owners = []
        worker = threading.Thread(target=exit_without_release)
        worker.start()
        worker.join(1)
        self.table.need(1)
        self.assertEqual(owners + [self.table.who(leases.window(1))], ['Green', 'Blue'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
