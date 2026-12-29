"""Synthetic local-ear and service callback comparisons using isolated recording transports."""
from addressed_test import Joined, Complete
from unittest.mock import patch
import threading, unittest, sys

class Boundary(Joined):
    def pair(self,local,transcript,tool=None):
        s=self.service(transcript)
        now=s.ear
        with patch.object(threading,'Timer') as timer:
            s.here(local,now-1,now)
            self.assertTrue(s.owed, (s.piece,s.owed))
            s.on_voice('handoff',dict(text=tool or transcript,talk=[('user',transcript)]))
            self.assertTrue(s.jobs.empty())
            _,callback,args=timer.call_args.args
            callback(*args)
        self.assertEqual(s.jobs.qsize(),1)
        self.assertEqual(s.jobs.queue[0][1::2],(local,'whole'))
        with self.assertRaises(Complete):
            s.carry_out()
        s.terppilot.run.assert_not_called()
        s.desktop.current.assert_not_called()

    def test_wrong_agent(self):
        self.pair('Hey Hermes, check the build','Hey OMP, check the build')
        self.assertFalse(self.sink)

    def test_wrong_verb(self):
        self.pair('Hey Hermes, start the build','Hey Hermes, stop the build')
        self.assertFalse(self.sink)

    def test_wrong_name(self):
        self.pair('Hey Hermes, review branch Alpha','Hey Hermes, review branch Alpha2')
        self.assertFalse(self.sink)

    def test_close_name(self):
        self.pair('Hey Hermes, review branch Pilot','Hey Hermes, review branch Pilots')
        self.assertFalse(self.sink)

    def test_distinct_punctuation(self):
        self.pair('Hey Hermes, review branch Beta-1','Hey Hermes, review branch Beta 1')
        self.assertFalse(self.sink)

    def test_dropped_word(self):
        self.pair('Hey Hermes, review all local branches','Hey Hermes, review all branches')
        self.assertFalse(self.sink)

    def test_equivalent_alias(self):
        self.pair('Hey use Tiki Code and review tests','Hey use T3 Code and review tests.')
        self.assertEqual(self.sink,[('t3','a','review tests')])

    def test_equivalent_punctuation(self):
        self.pair('Hey Hermes, review branch Pilot.','hey hermes review branch pilot!')
        self.assertEqual(self.sink,[('hermes','new','review branch Pilot.')])

    def test_number(self):
        self.pair('Hey Hermes, check request 15','Hey Hermes, check request 50')
        self.assertFalse(self.sink)

    def test_negation(self):
        self.pair('Hey Hermes, deploy it','Hey Hermes, do not deploy it')
        self.assertFalse(self.sink)

    def test_exact_with_unrelated_tool(self):
        self.pair('Hey OMP, check the build','Hey OMP, check the build','Hey Hermes, check the release')
        self.assertEqual(self.sink,[('omp','new','check the build')])

    def test_no_local(self):
        raw='Open the calculator'
        s=self.service(raw)
        s.on_voice('handoff',dict(text='Hey OMP, check the build',talk=[('user',raw)]))
        self.assertTrue(s.jobs.empty())
        s.on_voice('handoff',dict(text=raw,talk=[]))
        self.assertEqual(list(s.jobs.queue),[(s.epoch,raw,[],None)])
        self.assertFalse(self.sink)

    def test_pending_tool(self):
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Moon'))
        self.turn('Hey use T3 Code and check the build')
        self.assertTrue(self.a.direct_pending())
        s=self.service('Beacon')
        s.on_voice('handoff',dict(text='Moon',talk=[('user','Beacon')]))
        self.assertTrue(s.jobs.empty())
        self.assertTrue(self.a.direct_pending())
        self.assertFalse(self.sink)
        self.a._direct_choice=(0,*self.a._direct_choice[1:])
        self.assertFalse(self.a.direct_pending())
        self.assertIsNone(self.a.direct_request('Moon'))
        self.assertFalse(self.sink)
        self.assertFalse(s.local_address('Open the calculator'))

    def test_disagree_choice(self):
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Beacon2'))
        self.turn('Hey use T3 Code and check the build')
        self.assertTrue(self.a.direct_pending())
        self.pair('Beacon','Beacon2')
        self.assertFalse(self.sink)

    def test_close_choice(self):
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Beacons'))
        self.turn('Hey use T3 Code and check the build')
        self.assertTrue(self.a.direct_pending())
        self.pair('Beacon','Beacons')
        self.assertFalse(self.sink)

    def test_parked_echo(self):
        raw='Hey OMP, review the tests'
        s=self.service(raw)
        s.playing=True
        s.saying='That request was '+raw
        with patch.object(threading,'Timer'):
            s.here(raw,s.ear-1,s.ear)
            s.on_voice('handoff',dict(text=raw,talk=[('assistant',raw)]))
        self.assertTrue(s.jobs.empty())
        self.assertFalse(s.owed)
        self.assertFalse(self.sink)

    def test_old_choice_tool(self):
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Moon'))
        self.turn('Hey use T3 Code and review the tests')
        self.a._direct_choice=(0,*self.a._direct_choice[1:])
        s=self.service('Open the calculator')
        s.on_voice('handoff',dict(text='Moon',talk=[('user','Open the calculator')]))
        self.assertTrue(s.jobs.empty())
        self.assertFalse(self.sink)
        s.on_voice('handoff',dict(text='Open the calculator',talk=[]))
        self.assertEqual(s.jobs.qsize(),1)
        self.assertEqual(s.jobs.queue[0][1::2],('Open the calculator',None))

if __name__=='__main__':
    suite=unittest.TestSuite(Boundary(k) for k in vars(Boundary) if k.startswith('test_'))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
