"""An addressed sentence that arrives while the planner is reading ahead. The real queue, Head and Agents; synthetic apps and planner."""
import threading
import time
import unittest

from addressed_test import Joined, Complete, SimpleNamespace, app, patch

SAID = {"Hey Hermes, draft a test plan.": ("hermes", "new", "draft a test plan."),
        "Ask Hermes to draft a test plan": ("hermes", "new", "draft a test plan"),
        "Hey OMP, check the build": ("omp", "new", "check the build"),
        "Hey, use T3 Code and review the tests.": ("t3", "a", "review the tests.")}


class Ahead(Joined):
    def ahead(self, first, *more, final=None, halt=False):
        """The planner starts on the first words, exactly as pilot.run() does, and asks for the rest."""
        s, planned = self.s, []
        head = s.head = app.Head(first)
        s.trying = s.standing = s.delivering = s.latest = s.begun = None
        s.dictation = SimpleNamespace(on=False)
        s.desktop.current.side_effect = None
        s.rested = lambda head: None
        s.think_ahead = lambda: True            # what it does with the first words while he still speaks is what is tried here
        reading = threading.Event()

        def planner(goal, *args, head=None, **options):
            reading.set()
            while head:
                goal, sure = head(goal)
                if not goal or s.terppilot.halted:
                    return None
                if sure:
                    head = None
            planned.append(goal)
            raise Complete()
        s.terppilot.run.side_effect = planner

        def speak():
            reading.wait(2)
            for text in more:
                head.more(text)
                time.sleep(.06)
            if halt:
                s.terppilot.halted = True
            elif final is None:
                head.over(None)
            else:
                s.going = head
                head.ended = time.perf_counter()
                head.over(final)
        talker = threading.Thread(target=speak)
        talker.start()
        with patch.object(s.jobs, "get", side_effect=[(s.epoch, first, [], head), Complete()]), self.assertRaises(Complete):
            s.carry_out()
        talker.join()
        s.going = None
        return planned

    def test_reaches_the_app_once(self):
        for first in ("", "Hey"):
            for said, sent in SAID.items():
                for more in ((), (said,)):
                    with self.subTest(first=first, said=said, more=more):
                        self.assertEqual(self.ahead(first, *more, final=said), [])
                        self.assertEqual(self.sink, [sent])
                        self.assertFalse(self.h.asked)
                    self.sink.clear()
                    self.a.last.clear()

    def test_revised_after_the_address(self):
        """Only the settled words count, not the first version of them."""
        self.assertEqual(self.ahead("", "Hey Hermes", "Hey Hermes, draft", final="Hey Hermes, draft a test plan."), [])
        self.assertEqual(self.sink, [("hermes", "new", "draft a test plan.")])

    def test_forgotten_or_stopped(self):
        for halt in (False, True):
            with self.subTest(halt=halt):
                self.assertEqual(self.ahead("", "Hey Hermes, draft a test plan.", halt=halt), [])
                self.assertEqual(self.sink, [])

    def test_ordinary_words_keep_the_planner(self):
        for said in ("Draft a test plan", "Compare Claude with Hermes"):
            with self.subTest(said=said):
                self.assertEqual(self.ahead("", final=said), [said])
                self.assertEqual(self.sink, [])


if __name__ == "__main__":
    unittest.main(defaultTest=["Ahead." + x for x in vars(Ahead) if x.startswith("test_")])
