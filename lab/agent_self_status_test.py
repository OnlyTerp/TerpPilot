"""Addressed status checks stay local. Requests about a build still get sent."""
import unittest

import agent_direct_test as direct


class SelfStatus(unittest.TestCase):
    setUp = direct.Direct.setUp
    say = direct.Direct.say

    def test_local_activity(self):
        for name, app, body in (
            ("Hermes", "hermes", "what's the status?"),
            ("Hermes", "hermes", "what’s the status right now, please?"),
            ("Hermes", "hermes", "any updates yet?"),
            ("Hermes", "hermes", "are you done yet?"),
            ("OMP", "omp", "any update yet?"),
            ("Tiki Code", "t3", "are you finished yet?"),
            ("T3 Code", "t3", "what is the status?"),
            ("Hermes", "hermes", "did you finish yet?"),
        ):
            with self.subTest(name=name, body=body):
                ad = self.apps[app]
                ad.chats = [ad.row(title="Login", turn="one")]
                self.sink.clear()
                result = self.say(f"Hey {name}, {body}")
                self.assertEqual(self.sink, [])
                self.assertEqual(result["status"], "answer", result)
                self.assertIn("Login", result["say"])
                self.assertIn("working", result["say"].lower())
        self.follow.assert_not_called()
        self.assertFalse(self.h.asked)

    def test_use_harness_for_local_status(self):
        for name, app in [("Hermes", "hermes"), ("Tiki Code", "t3"), ("OMP", "omp")]:
            self.apps[app].chats = [self.apps[app].row(title="Login", turn="one")]
            with self.subTest(name=name):
                result = self.say(f"Hey, use {name} and what’s the status?")
                self.assertEqual(result["status"], "answer", result)
                self.assertIn("Login", result["say"])
        self.assertFalse(self.sink or self.h.asked)

    def test_sentence_break_after_address(self):
        for name, app in [("Hermes","hermes"), ("Tiki Code","t3"), ("O M P","omp")]:
            self.apps[app].chats = [self.apps[app].row(title="Login", turn="one")]
            with self.subTest(name=name):
                result = self.say(f"Hey {name}. What are you working on?")
                self.assertIn("Login", result["say"])
                self.assertEqual(result["status"], "answer")
        self.assertFalse(self.sink or self.h.asked)

    def test_period_not_permission_to_dispatch(self):
        for body in ("Stop.", "Check the build.", "Write the docs."):
            with self.subTest(body=body):
                self.assertIsNone(self.a.direct_request("Hey Hermes. " + body))
        self.assertFalse(self.sink or self.h.asked)

    def test_status_time_and_polite_forms(self):
        for name, app in (("Hermes", "hermes"), ("OMP", "omp"), ("T3 Code", "t3")):
            ad = self.apps[app]
            ad.chats = [ad.row(title="Login", turn="one")]
            for body in ("any updates for me?", "any updates so far?", "what's the current status?",
                         "what's the latest status?", "any progress yet?", "got any updates?",
                         "have you got any new updates?", "do you have an update for me?",
                         "what is your status at the moment?", "any news?"):
                with self.subTest(app=app, body=body):
                    result = self.say(f"Hey {name}, {body}")
                    self.assertEqual(result["status"], "answer")
                    self.assertIn("Login", result["say"])
        self.assertFalse(self.sink or self.h.asked)

    def test_explicit_work(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row()]
        for body in ("what's the status of the build?", "any updates on the code review?",
                     "any updates on that?", "any progress on the build?", "any news on the release?",
                     "write a status update for me", "did you finish testing the build?", 'write the text "any updates yet?"'):
            with self.subTest(body=body):
                self.sink.clear()
                result = self.say("Hey Hermes, " + body)
                self.assertEqual(result["status"], "done", result)
                self.assertEqual(self.sink, [("hermes", "abc", body)])
        self.assertFalse(self.h.asked)


if __name__ == "__main__":
    unittest.main(defaultTest="SelfStatus")
