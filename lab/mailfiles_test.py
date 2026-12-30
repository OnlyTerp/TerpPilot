"""A new mail with files in Thunderbird: the files are his, they show in the draft, the card names them, and what changes while he is asked is not sent.

The window is a stand-in with the names of Thunderbird's own controls. No window, no mailbox, no network.
"""
from here import LAB, ROOT, SCRATCH
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake

sys.path[:0] = [ROOT, LAB]
import mailapp
import mailstore
from pc import Trouble


class Files(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(dir=SCRATCH)).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.bill = self.home / "Fair, it's" / "invoice_A1.pdf"
        self.bill.parent.mkdir()
        self.bill.write_bytes(b"%PDF")
        self.there, self.cards, self.sent, self.asked, self.while_asked = ["invoice_A1.pdf 1 KB"], [], [], [], lambda: None
        part = Fake(where=lambda x: (self.home / x, self.home))
        pilot = Fake(check=lambda: None, spoken="mail the invoice", goal="", past=Fake(add=lambda *a, **k: None))
        host = Fake(addons=dict(filework=part), terppilot=pilot)
        bird = self.bird = mailapp.Bird(Fake(host=host, terppilot=pilot, says=lambda t: t, ask=lambda what, item="", lines=(): (self.cards.append(f"{what} {item}"), self.while_asked())))
        self.who, self.text = [("", "office@nordlicht.example")], ""
        bird.people, bird.windows = lambda: [], lambda: []
        bird.ask_it = lambda *a: self.asked.append(a)
        bird.begun = lambda had, wait=8: ("x", "root")
        bird.writing = lambda: ("x", "root")
        bird.type = lambda x, root, text, old="": setattr(self, "text", text)
        bird.draft = lambda: (self.who, "Invoice A1", self.text)
        bird.part = lambda root, id: "bucket" if id == "attachmentBucket" else None
        bird.parts = lambda root, prop, kind: [Fake(CurrentName=n) for n in self.there] if root == "bucket" else []
        bird.until = lambda test, wait: test()
        bird.dispatch = lambda: self.sent.append(list(self.there))

    def write(self, **more):
        return self.bird.write({**dict(do="mail", act="write", to="Nordlicht GmbH <office@nordlicht.example>", subject="Invoice A1", text="Here it is.", files=["Fair, it's/invoice_A1.pdf"], send=True), **more})

    def test_it_goes_out_with_the_file_that_the_card_names(self):
        self.write()
        self.assertEqual(self.asked[0][0], "-compose")
        self.assertIn("attachment='" + self.bill.as_uri().replace(",", "%2C").replace("'", "%27") + "'", self.asked[0][1])        # a comma or a quote in a name ends nothing
        self.assertIn("office@nordlicht.example", self.cards[0])
        self.assertIn("With 1 attached: invoice_A1.pdf", self.cards[0])
        self.assertEqual(self.sent, [["invoice_A1.pdf 1 KB"]])

    def test_a_file_that_does_not_show_is_not_sent(self):
        for there in ([], ["other.pdf"], ["invoice_A1.pdf 1 KB", "other.pdf"]):
            self.there = there
            self.assertRaisesRegex(Trouble, "do not show", self.write)
        self.assertEqual((self.cards, self.sent), ([], []))

    def test_what_changes_while_he_is_asked_is_not_sent(self):
        self.while_asked = lambda: self.there.append("payroll.xlsx")
        self.assertRaisesRegex(Trouble, "changed while I asked", self.write)
        self.assertEqual(self.sent, [])

    def test_a_file_that_is_not_there(self):
        self.assertRaisesRegex(Trouble, "no file gone.pdf", self.write, files=["gone.pdf"])
        self.assertEqual((self.asked, self.sent), ([], []))

    def test_not_sent_unless_the_step_says_so(self):
        self.write(send=False)
        self.assertEqual((self.cards, self.sent), ([], []))

    def test_an_address_with_a_name(self):
        self.assertEqual(mailstore.the_one("Nordlicht GmbH <office@nordlicht.example>", []).mail, "office@nordlicht.example")
        self.assertRaises(Trouble, mailstore.the_one, "Nordlicht GmbH", [])


if __name__ == "__main__":
    unittest.main()
