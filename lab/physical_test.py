"""Physical approval, without a microphone, sound, windows or accounts."""
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent / "voice")]
import rules
import access
import effects
import tongue


class Physical(unittest.TestCase):
    def test_every_language_waits_for_a_physical_answer(self):
        categories = [("Shut the PC down", {}), ("Restart the PC", {}),
                      ('Press "Pay now"', {"does": effects.DOES["buy"]}),
                      ('Press "Sign out"', {"does": effects.DOES["out"]}),
                      ('Press "Allow"', {"does": effects.DOES["security"]}),
                      ('Press "Firewall"', {})]
        for what, card in categories:
            s = rules.fresh()
            s.terppilot.card = dict(card, what=what)
            shown = threading.Event()
            s.push = lambda **m: shown.set() if m.get("t") == "hold" else None
            s.put_aloud = lambda question, p: p.update(put=p["at"])
            result = []
            with patch.object(access, "reads", return_value=False), patch.object(access, "slow", return_value=False):
                worker = threading.Thread(target=lambda: result.append(s.approve(what)), daemon=True)
                worker.start()
                try:
                    self.assertTrue(shown.wait(2), what)
                    p = s.pending
                    p["shown"] -= 60
                    for code in ("en", *tongue.ALL):
                        tongue.use(code)
                        yeses = ["Yes"] if code == "en" else [p for x in tongue.ALL[code]["yes"] for p in tongue.spread(x)]
                        p["again"] = True               # the question goes on: unanswered it ends by itself after a while, and a slow PC needs longer for all these languages
                        for yes in yeses:
                            verdict = s.verdict(p, yes)
                            s.settled(yes, time.perf_counter())
                            if p["done"].is_set():
                                # "Send it" is a new request beside Pay, not a
                                # yes to Pay. Retiring that card is safe; granting
                                # it, or retiring it for a real yes, is not.
                                self.assertFalse(p["yes"], (what, code, yes))
                                if p["how"]:                # else nobody answered it: on a slow PC the question ran out meanwhile, and that is a no
                                    self.assertIsNone(verdict, (what, code, yes))
                                    self.assertTrue(s.goes_out(p), (what, code, yes))
                                worker.join(2)
                                self.assertEqual(result, [False], (what, code, yes))
                                result.clear()
                                shown.clear()
                                worker = threading.Thread(target=lambda: result.append(s.approve(what)), daemon=True)
                                worker.start()
                                self.assertTrue(shown.wait(2), (what, code, yes))
                                p = s.pending
                                p["shown"] -= 60
                            self.assertFalse(p["done"].is_set(), (what, code, yes))
                    self.assertTrue(p["card"].get("physical"), what)
                    # The final gate also refuses callers that bypass the transcript path.
                    s.answer(True, "voice", p)
                    self.assertFalse(p["done"].is_set())
                    p["card"]["dwell"] = "resting-mouse"
                    s.clicked(True, "resting-mouse")
                    self.assertFalse(p["done"].is_set())
                    s.clicked(True, p["card"]["of"])
                    worker.join(2)
                    self.assertEqual(result, [True])
                finally:
                    tongue.use("en")
                    s.answer(False, "test")
                    worker.join(2)

    def test_a_spoken_no_still_declines(self):
        s = rules.fresh()
        p = dict(done=threading.Event(), card=dict(physical=True), shown=time.perf_counter())
        s.answer(False, "voice", p)
        self.assertTrue(p["done"].is_set())
        self.assertFalse(p["yes"])

    def test_classification_uses_action_not_quoted_message(self):
        for what in ('Press "Pay now"', 'Press "Sign out"', 'Press "Restart"', 'Press "Shut down"', 'Press "Change password"', 'Press "Firewall"', 'Set remote access to Off'):
            self.assertTrue(effects.physical(what, {}), what)
        for kind in ("buy", "pay", "out", "security"):
            self.assertTrue(effects.physical("Press OK", dict(does=effects.DOES[kind])))
        self.assertFalse(effects.physical('Send "buy a lamp" in Chat', dict(does=effects.DOES["send"])))
        for what in ("Use your skill pay it", "Delete the routine restart the PC", "Set a timer: 5 minutes, sign out"):
            self.assertFalse(effects.physical(what, {}), what)
        self.assertFalse(effects.physical("Delete order", dict(does=effects.DOES["delete"])))


if __name__ == "__main__":
    unittest.main()
