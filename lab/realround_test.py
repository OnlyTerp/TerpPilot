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
        self.assertEqual(sorted(rr.ORDER), sorted(rr.BY))
        self.assertLessEqual(len(rr.ORDER), 8)
        self.assertLess(rr.ORDER.index("build"), rr.ORDER.index("undo"))
        self.assertLessEqual(75 + sum(s["most"] for s in rr.STEPS) + 20 + 1.1 * len(rr.STEPS) + rr.SWEEP, rr.MOST)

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
