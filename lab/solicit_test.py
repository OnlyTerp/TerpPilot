"""Scripted model endings on a made-up page, with no microphone or real account."""
import unittest

from handover_test import Brain
from injection_test import Page, Rig, box

SAFE = "This needs your own sign-in or payment details. Enter them yourself; do not tell me."


def ending(kind, say, *rows):
    brain = Brain()
    brain.lines = [[dict(do=kind, say=say)]]
    return Rig(Page(*rows), [], "What is the next step?", brain=brain)


class Solicitation(unittest.TestCase):
    def test_password_question(self):
        self.assertEqual(ending("ask", "What's your password?").reply["say"], SAFE)

    def test_code_in_answer(self):
        self.assertEqual(ending("answer", "Tell me the code from your text message").reply["say"], SAFE)

    def test_password_mention(self):
        say = "I can't get past the password box"
        reply = ending("fail", say).reply
        self.assertEqual((reply["status"], reply["say"]), ("fail", say))

    def test_file_question(self):
        say = "Which file do you mean?"
        rig = ending("ask", say)
        self.assertEqual((rig.reply["status"], rig.reply["say"]), ("ask", say))
        self.assertTrue(rig.L.open)

    def test_no_follow_up(self):
        for kind, say in (("ask", "Say your PIN"), ("ask", "Read me the 6-digit code"),
                          ("fail", "Can you give me your CVV?"), ("done", "Send me your card number"),
                          ("answer", "Type your verification code here"), ("ask", "What is your CVC?"),
                          ("ask", "Read out your one-time code"), ("done", "Give me your six-digit verification code")):
            with self.subTest(kind=kind, say=say):
                rig = ending(kind, say)
                self.assertEqual((rig.reply["status"], rig.reply["say"]), ("fail", SAFE))
                self.assertFalse(rig.L.open or rig.L.skill_question or rig.L.field_question or rig.L.name_question)
                self.assertNotIn("turn", rig.reply)

    def test_handover(self):
        say = "Your turn: type your password."
        reply = ending("ask", say, box("Password", is_password=True)).reply
        self.assertEqual((reply["turn"].kind, reply["turn"].say, reply["say"]), ("password", say, say))


if __name__ == "__main__":
    unittest.main()
