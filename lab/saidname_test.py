"""Names said aloud: which one that is there he means, how it is written there, and what is never touched. No model, no window, no sound.

    python lab/saidname_test.py
"""
from here import LAB, ROOT
import collections
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import likely
import onejob
import saidname
from saidname import Name, Place, settle

CODE = '''
MAX_FUEL = 100
class Tank:
    def __init__(self, cust_id):
        self.fuel = MAX_FUEL
        self.cust_id = cust_id
def flush_queue(tank): pass
def readLedger(path): pass
'''
FILES = [Name(x, "file") for x in ("engine.py", "cart.js", "cart.css", "Tax_2023.pdf", "Tax_2024.pdf", "loot_table.json", "README.md", "Lindqvist_offer.pdf")] + [Name(x, "folder") for x in ("archive", "receipts")]
HERE = Place(saidname.in_file(CODE, "py") + FILES, "engine.py", True)
CHATS = Place(saidname.people(["Siobhan Keane", "Kristin Vogel", "Kristen Vogt", "Mateusz Wrobel", "Settings"]), whole=True)


def said(text, place=HERE):
    return settle(text, place).text


class Meant(unittest.TestCase):
    def test_written_as_it_is_there(self):
        for heard, want in (("Rename cust I.D. to customer I.D.", "Rename cust_id to customer I.D."), ("Rename Kust underscore ID to customer underscore ID.", "Rename cust_id to customer underscore ID."),
                            ("Delete the function flush cue.", "Delete the function flush_queue."), ("What does read ledger do?", "What does readLedger do?"), ("Change max fuel to 30.", "Change MAX_FUEL to 30."),
                            ("Open loot table dot jason.", "Open loot_table.json."), ("Open the loot table.", "Open the loot_table."), ("open readme", "open README"), ("Rename the class tank to vessel.", "Rename the class Tank to vessel."),
                            ("Rename the field fuels to petrol.", "Rename the field fuel to petrol."), ("Open Lindquist offer.pdf.", "Open Lindqvist_offer.pdf."), ("Move cart.js into archive.", "Move cart.js into archive.")):
            self.assertEqual(said(heard), want, heard)
        self.assertEqual(said("Open the chat with Shivon.", CHATS), "Open the chat with Siobhan.")

    def test_a_new_name_stays_as_it_was_heard(self):
        for x in ("Rename fuel to few.", "Rename fuel to duel.", "Make a file called loot tables.", "Add a function called flash queue.", "Create a new class called tanks.", "Save it as cart one.", "Create a folder called archives.",
                  "Commit it with the message flash queue is gone."):
            self.assertEqual(said(x), x)

    def test_what_is_no_name_stays(self):
        for x in ("Stop.", "Yes.", "No, leave it.", "Open the browser.", "Open the settings.", "Close the window.", "What's the weather tomorrow?", "Play some jazz.", "Turn the volume down.", "Undo that.", "Open Spotify.", "Delete that.",
                  "The queue at the shop was long, and the tank was empty.", "Open the budget.", "Call Henry.", "Write it to loot slash table dot json."):
            self.assertEqual(said(x), x)
            self.assertEqual(said(x, CHATS), x)
        self.assertEqual(said("Rename x to y.", Place()), "Rename x to y.")

    def test_two_that_fit(self):
        found = settle("Delete tax 2025.pdf.", Place([Name(x, "file") for x in ("Christine.docx", "Kristin.docx")], whole=True))
        self.assertEqual((found.text, found.doubts), ("Delete tax 2025.pdf.", []))
        found = settle("Delete Christin.", Place([Name(x, "file") for x in ("Kristen.docx", "Kristin.docx")], whole=True))
        self.assertEqual(len(found.doubts), 1)
        self.assertEqual({found.doubts[0][1], found.doubts[0][2]}, {"Kristen.docx", "Kristin.docx"})
        found = settle("Delete cart.", HERE)
        self.assertEqual(found.doubts, [("cart", "cart.js", "cart.css")])
        self.assertEqual(settle("Delete cart dot JS.", HERE).doubts, [])
        self.assertEqual(settle("Delete the file tax 2024.", HERE).changed, [("tax 2024", "Tax_2024")])          # a figure is never nearly another one
        self.assertEqual(settle("Delete the file tax 2025.", HERE).text, "Delete the file tax 2025.")

    def test_the_sound_has_a_say(self):
        class Judge:
            def __init__(self, new): self.new = new
            def weigh(self, words): return (self.new if "flush" in words else -3.0), []
            def rare(self, word): return 0
            def pieces(self, name): return 2
        self.assertEqual(settle("Delete the function flash cue.", HERE, Judge(-30.0)).text, "Delete the function flash cue.")
        self.assertEqual(settle("Delete the function flash cue.", HERE, Judge(-6.0)).text, "Delete the function flush_queue.")


class There(unittest.TestCase):
    def test_the_file_a_title_names(self):
        with tempfile.TemporaryDirectory() as d:
            shop, other = Path(d, "shop"), Path(d, "other")
            for p in (shop, other):
                p.mkdir()
                (p / "engine.py").write_text(CODE if p is shop else "x = 1", "utf-8")
            (shop / "wages.csv").write_text("x\n", "utf-8"); (shop / ".env").write_text("KEY=1", "utf-8"); (shop / "diary.txt").write_text("x", "utf-8")
            index = {str(p): [(x.name, x.suffix[1:]) for x in p.iterdir()] for p in (shop, other)}
            self.assertEqual(saidname.opened("engine.py - shop - Visual Studio Code", index), os.path.join(str(shop), "engine.py"))
            self.assertEqual(saidname.opened("engine.py - Visual Studio Code", index), "")              # two of that name: nobody knows
            self.assertEqual(saidname.opened("Inbox - Outlook", index), "")
            rows = [(7, 1, "engine.py - shop - Visual Studio Code"), (8, 1, "minutes.docx - LibreOffice Writer")]
            with patch("native.titles", return_value=rows), patch("native.kind", return_value="Chrome_WidgetWin_1"):
                place = saidname.around(7, index, ["I made summary_march.docx."], lambda name: name == "diary.txt")
            names = {n.text for n in place.names}
            self.assertLessEqual({"cust_id", "Tank", "flush_queue", "wages.csv", "minutes.docx", "summary_march.docx"}, names)
            self.assertFalse({".env", "diary.txt", "KEY"} & names)
            with patch("native.titles", return_value=[(9, 1, "Program Manager")]), patch("native.kind", return_value="Progman"):
                place = saidname.around(9, {"C:\\x": [("clientA-shop", "folder"), ("Haverkamp_offer.pdf", "pdf"), ("take_one.wav", "wav"), ("take_won.wav", "wav")]})
            self.assertEqual(settle("Open Havercamp offer.pdf.", place).text, "Open Haverkamp_offer.pdf.")
            self.assertEqual(settle("Open the client a shop folder.", place).text, "Open the clientA-shop folder.")
            self.assertEqual(settle("Open take wun.", place).doubts, [])                    # neither is in front of him

    def test_what_the_steps_read(self):
        told = set()
        came = ["C:/x/models.py, 3 lines:\ndef __init__(self, cust_id): ...", "note.txt: Tuesday period 2 is Brandt now"]
        goal = "I want Kust underscore id. Rename the customer underscore ID everywhere, and Tuesday shows brand."
        line = saidname.hints(goal, came, told)
        self.assertIn('"Kust underscore id" sounds like cust_id', line)
        self.assertIn('"brand" sounds like Brandt', line)
        self.assertEqual(saidname.hints(goal, came, told), "")                          # once
        self.assertEqual(saidname.hints("Rename cust underscore id and show Brandt.", came, set()), "")
        self.assertEqual(saidname.hints("Then run the tests and tell me if they pass.", came, set()), "")


class InACall(unittest.TestCase):
    """The way of a phrase in the program: from the ears to the order, and what he is told."""

    def session(self, place, mode=""):
        sys.path.insert(0, LAB + "/voice")
        import app
        s = app.Session.__new__(app.Session)
        s.two, s.renamed, s.logged = collections.deque(maxlen=8), {}, []
        s.log = lambda kind, **k: s.logged.append((kind, k.get("why")))
        desk = SimpleNamespace(front=7, shy=lambda h: False, names=lambda h: [])
        s.names = likely.Around(desk, sharing=lambda: s.mode not in ("hold", "dictate"), near=lambda front, shown: place, named=s.named)
        s.mode = mode
        s.names.look()
        with s.names.busy:
            pass
        end = time.time() + 5
        while not s.names.place and time.time() < end:
            time.sleep(.01)
        return s

    def test_the_ears_and_the_voice_service(self):
        s = self.session(HERE)
        heard = "Rename Kust underscore ID to client."
        self.assertEqual(s.names.mend(heard, None, 0), "Rename cust_id to client.")
        self.assertEqual(s.names.mend(heard, None, 0), "Rename cust_id to client.")         # the ears read it twice: written down once
        self.assertEqual(len(s.logged), 1)
        s.names.desktop.front = 8
        self.assertEqual(s.names.mend(heard, None, 0), heard)          # another window
        s = self.session(HERE, "dictate")
        self.assertEqual(s.names.settled(heard), heard)                 # he dictates: every word is text

    def test_two_that_fit_are_asked_or_told(self):
        s = self.session(HERE)
        goal = s.names.settled("Delete cart.")
        self.assertEqual(s.which(goal), "Do you mean cart.js or cart.css?")
        self.assertEqual(s.which(goal), "")                             # asked once, and his answer counts
        s = self.session(HERE)
        goal = s.names.settled("Open cart.")
        self.assertEqual((s.which(goal), len(s.two_names(goal))), ("", 1))        # nothing is lost by opening one: he hears which


class Commit(unittest.TestCase):
    def test_save_it_behind_a_breath(self):
        import saves
        self.assertTrue(saves.requested("and put my name where it says prepared by Marta Vidal Save it as summary."))       # no full stop: he only took a breath
        for x in ("Write that we save it for later", "Rename the menu to Save as", "Don't save it. Put Save it in the title"):
            self.assertFalse(saves.requested(x), x)

    def test_a_message_said_aloud(self):
        step = lambda message: dict(do="file", act="run", command=f'git commit -m "{message}"')
        talk, told = (onejob.ALOUD, "finish the merge with a commit, message, merge reverse charge for B2B."), set()
        self.assertIn("'Merge reverse charge for B2B'", onejob.misheard(step("merge reverse charge for B2B"), talk, told))
        self.assertEqual(onejob.misheard(step("merge reverse charge for B2B"), talk, told), "")
        self.assertEqual(onejob.misheard(step("fix: merge reverse charge"), talk, set()), "")
        self.assertEqual(onejob.misheard(step("merge reverse charge for B2B"), talk[1:], set()), "")       # he typed it


if __name__ == "__main__":
    unittest.main()
