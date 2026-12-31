"""The rules of the owner's round (lab/realround.py): no window. The whole of it with programs: lab/realround_guest.py."""
from here import LAB, ROOT, SCRATCH
import json
import sys
import types
import unittest
import zipfile
from pathlib import Path

sys.path[:0] = [ROOT, LAB]
import realround as rr


class Rules(unittest.TestCase):
    def test_ten_sentences(self):
        said = "The blue folder is on the desk. Turn the music down a little. Where did I save the contract? Please don\u2019t send anything yet. My flight lands at 9:30. Ask Jordan about the 2nd invoice. " \
               "The server was slow all morning. Read me the last 3 lines. We need 14, not 40. That's everything for today."
        self.assertEqual([True] * 10, rr.heard(said))
        self.assertEqual([True] * 10, rr.heard(" ".join(rr.LINES)))
        self.assertEqual([False] * 10, rr.heard(""))

    def test_a_wrong_word_is_wrong(self):
        for a, b in (("fourteen, not forty", "forty, not fourteen"), ("don't send", "send"), ("Jordan", "Gordon"), ("half past nine", "half past five"), ("three lines", "free lines")):
            with self.subTest(a):
                self.assertEqual(9, sum(rr.heard(" ".join(rr.LINES).replace(a, b))))
        self.assertEqual(1, sum(rr.heard(f"{rr.LINES[0]} " * 3)))         # said three times it is still one

    def test_it_fits_into_twelve_minutes(self):
        self.assertEqual(sorted(rr.ORDER + rr.SLIDES), sorted(rr.BY))
        self.assertLessEqual(len(rr.ORDER), 8)
        self.assertLess(rr.ORDER.index("build"), rr.ORDER.index("undo"))
        for order, most in ((rr.ORDER, rr.MOST), (rr.SLIDES, rr.MOST_SLIDES)):
            self.assertLessEqual(75 + sum(rr.BY[x]["most"] for x in order) + 20 + 1.1 * len(order) + rr.SWEEP, most)

    def test_slides(self):
        good = rr.pages(Path(LAB) / "realround_slides.pptx")         # made by the program's own writer out of NOTES
        self.assertEqual(3, len(good))
        self.assertEqual("", rr.fault(good))
        for n, old, new, says in ((1, "41", "40", "missing"), (1, "$1,480", "$1,840", "missing"), (0, "March 14", "March 14 2027", "not in the notes"), (0, "March 14", "March 14, with support", "settled"), (1, "Would cost 9,300", "New phones cost less than 9,300", "cost less")):
            with self.subTest(new):
                self.assertIn(old, good[n][1])
                self.assertIn(says, rr.fault([(t, x.replace(old, new) if i == n else x) for i, (t, x) in enumerate(good)]))
        self.assertIn("title", rr.fault([("", good[0][1]), *good[1:]]))
        self.assertIn("fewer", rr.fault(good[:1]))

    def test_text_file(self):
        import xml.dom.minidom as dom
        file = Path(SCRATCH) / "realround.docx"
        rr.docx(file)
        with zipfile.ZipFile(file) as z:
            names = z.namelist()
            for name in names:
                dom.parseString(z.read(name))
            self.assertEqual("[Content_Types].xml", names[0])
            self.assertEqual(3, z.read("word/document.xml").count(b"<w:numId "))

    def test_place(self):
        import xml.dom.minidom as dom
        items = [i.getAttribute("class") for i in dom.parseString(rr.BASE).getElementsByTagName("Item")]
        self.assertEqual(["Workspace", "Part", "SpawnLocation"], items)       # what studiobuild.luau takes for an empty place
        self.assertNotRegex(rr.PROBE, r"Parent\s*=|Instance\.new|:Destroy|SetAttribute|\bSource\b")

    def test_only_an_unpublished_place(self):
        s = rr.Studio(types.SimpleNamespace())
        for numbers in (dict(place=5, game=0), dict(place=0, game=7)):
            s.conn = types.SimpleNamespace(luau=lambda *a: json.dumps(dict(numbers, kids=[])))
            with self.assertRaises(rr.Lacks):
                s.state()


if __name__ == "__main__":
    unittest.main()
