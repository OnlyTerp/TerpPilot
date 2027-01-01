"""No outbound work or planner until an actual offered destination is chosen."""
import sys, unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
from cancel_choice_test import Cancellation
import app, addressed, agents

class Ambiguous(Cancellation):
    def test_the_date_is_for_this_pc(self):
        """Asked behind a pause, the date is no part of what the app was given."""
        def after(text, task="fix the login."):
            s = Fake(address_sent=None, wake=None, sound_step=lambda text: None)
            addressed.sent(s, "Hey Hermes, " + task, 10.0)
            return addressed.follows(s, text, 11.5), s.address_sent.body
        for text in ("What's the date today?", "What is the date today?", "What's today's date?", "What is today's date?", "What day is today?", "What's the current time?", "What's the date?", "What time is it?"):
            self.assertEqual(after(text), (None, "fix the login."), text)
        for text, task in (("What's the date today?", "add the date to the page."), ("And what's the date today?", "fix the login."), ("What's the date format?", "fix the login.")):
            self.assertEqual(after(text, task), ("", f"{task} {text}"), text)

    def test_idle_nod(self):
        self.input("Okay", "local")
        self.assertFalse(self.h.spoken or self.sink or self.a.direct_pending())
        self.s.desktop.current.assert_not_called()
        self.s.terppilot.run.assert_not_called()

    def test_delayed(self):
        self.ask("T3 Code")
        pending=self.a._direct_choice
        result=addressed.run(self.s,"yes",lambda:False,entered=pending[1].offered_at-1)
        self.assertIn("before I asked", result["say"])
        self.assertIs(self.a._direct_choice,pending)
        self.assertFalse(self.sink)

    def repeat(self, text, mode):
        self.ask("Tiki Code")
        pending = self.a._direct_choice
        generation = self.a._direct_generation
        self.h.spoken.clear()
        self.input(text,mode)
        self.assertEqual(self.sink, [])
        self.assertFalse(self.h.asked)
        self.s.desktop.current.assert_not_called()
        self.s.terppilot.run.assert_not_called()
        self.assertIs(self.a._direct_choice, pending)
        self.assertEqual(self.a._direct_generation,generation)
        self.assertIn("Which project?",str(self.h.spoken))
        self.apps["t3"].workspaces.reverse()
        self.input("second one")
        self.assertEqual(self.sink, [("t3", "b", "check the build")])

    def test_expiry(self):
        self.ask("T3 Code")
        expires = self.a._direct_choice[0]
        with patch.object(agents.time, "monotonic", return_value=expires-.1):
            self.assertEqual(self.say("yes")["status"],"ask")
        with patch.object(agents.time, "monotonic", return_value=expires):
            self.assertFalse(self.a.direct_pending())
            self.assertIsNone(self.a.direct_request("second one"))
        self.assertFalse(self.sink)

    def test_cancel(self):
        self.ask("T3 Code")
        self.input("OK")
        self.assertTrue(self.a.direct_pending())
        self.input("Cancel")
        self.assertFalse(self.a.direct_pending())
        self.input("second one")
        self.assertFalse(self.sink)

    def test_locked(self):
        for locked in (None,True):
            self.ask("T3 Code")
            with patch.object(app.native,'locked',return_value=locked):
                self.assertEqual(addressed.run(self.s,'go ahead',lambda:False)['status'],'stopped')
            self.assertFalse(self.a.direct_pending())
            self.assertIsNone(self.a.direct_request("second one"))
        self.assertFalse(self.sink)

    def test_changed(self):
        self.ask("T3 Code")
        self.input("okay")
        self.apps["t3"].key="other"
        self.input("second one")
        self.assertFalse(self.sink)

    def test_hermes(self):
        self.hermes_menu()
        pending=self.a._direct_choice
        self.h.spoken.clear()
        for text in ("yes","OK","okay.","Go ahead!"):
            self.input(text)
            self.assertIs(self.a._direct_choice,pending)
            self.assertFalse(self.sink or self.h.asked)
        self.assertEqual(str(self.h.spoken).count("Which chat?"),4)
        self.input("second one")
        self.assertEqual(self.sink,[("hermes","b","turn-b")])

    def test_superseded(self):
        self.ask("T3 Code")
        stale=self.a.direct_request("yes")
        self.assertIsNotNone(stale)
        self.hermes_menu()
        self.assertEqual(self.a.direct_run(stale,cancelled=lambda:False)["status"],"stopped")
        self.assertTrue(self.a.direct_pending())
        self.assertFalse(self.sink)

for answer in ("yes","OK","okay.","Go ahead!"):
    for mode in ("typed","local"):
        name='test_'+answer.strip('.!').replace(" ","_")+'_'+mode
        setattr(Ambiguous,name,lambda self,t=answer,m=mode:self.repeat(t,m))

if __name__=="__main__":
    suite=unittest.TestSuite(Ambiguous(name) for name in vars(Ambiguous) if name.startswith('test_'))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
