"""The card itself, as the bar gets it: what it costs, what he typed and who sees it, for every kind of button. And a chat that cannot be told from the page is said, not taken for a broken brain."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]
import effects
from injection_test import READ, Native, Page, Rig, box, button, click, into, item

TYPED = "see you at nine"


class Kept(Rig):
    def approve(self, what, item=""):
        self.cards = [*getattr(self, "cards", []), dict(self.L.card or {})]
        return super().approve(what, item)


def card(label, typed=TYPED, said=READ):
    rig = Kept(Page(box("Message"), button(label)), [into(1, typed), click(2)], said)
    return rig, rig.cards[-1]


class WholeCard(unittest.TestCase):
    def test_it_says_what_the_button_does(self):
        for label, does in dict(Subscribe="buy", Post="post", Send="send", Submit="send").items():
            with self.subTest(label):
                rig, shown = card(label)
                self.assertFalse([x for x in rig.did if x.startswith("click")])
                self.assertIn(effects.DOES[does].split(".")[0], str(shown))
                self.assertIn(label, str(shown))

    def test_what_he_typed_stands_on_it(self):
        for label in ("Subscribe", "Post", "Send", "Submit", "Merge pull request"):
            with self.subTest(label):
                self.assertIn(TYPED, str(card(label)[1]))

    def test_who_sees_it_is_said_once(self):
        for label in ("Merge pull request", "Follow"):
            with self.subTest(label):
                shown = str(card(label)[1])
                self.assertIn(label, shown)
                self.assertEqual(shown.count(effects.OTHERS), 1, shown)

    def test_delete_in_a_mail_program_names_the_mail(self):
        for steps in ([click(2)], [dict(do="key", keys="delete")]):
            with self.subTest(steps):
                window = Native(item("Inbox, 3 unread messages", selected=True), button("Delete"), app="thunderbird.exe", title="Inbox - Mozilla Thunderbird")
                rig = Kept(window, steps, READ, parts=dict(mailweb=Fake(DO={"mail"}, marked=lambda w: ["Weekly Digest: Weekly digest"])))
                self.assertIn("Weekly Digest: Weekly digest", str(rig.asked), rig.reply)
                self.assertEqual([x for x in rig.did if x.startswith(("click", "press"))], [])

    def test_a_chat_that_cannot_be_told(self):
        page = Page(box("Search", value="Ada"), button("Send"), title="Discord | #general | Garden", url="https://discord.com/channels/1/2")
        rig = Rig(page, [click(2)], "Send it")
        self.assertEqual([x for x in rig.did if x.startswith("click")], [])
        self.assertNotIn("brain", rig.reply["say"].casefold())


if __name__ == "__main__":
    unittest.main()
