"""\"The second paragraph\": the title, headings, empty lines and the greeting are no paragraphs when he counts, and the first words of the one that is meant are said.

    python lab/whichpara_test.py        no window, no model
"""
from here import ROOT
import sys, unittest
from types import SimpleNamespace as Fake

sys.path[:0] = [ROOT]
import office, retouch, whichpara

ONE = "The river path was closed for most of March because of the flood."
TWO = "Two of the benches had to be taken out, and the small bridge got new boards."
THREE = "From April on the path is open again, also for bicycles."
NOTE = f"River path news\n\n{ONE}\n\n{TWO}\n\n{THREE}\n"


def told(goal, text):
    return [(x, other) for _, x, other in whichpara.meant(goal, whichpara.split(text))]


class Counting(unittest.TestCase):
    def test_the_title_is_no_paragraph(self):
        for goal, want in (("make the second paragraph shorter", TWO), ("Rewrite the 1st paragraph", ONE), ("delete paragraph 3", THREE), ("delete paragraph three please", THREE), ("fix the last paragraph", THREE),
                           ("make the second to last paragraph friendlier", TWO), ("shorten the third paragraph from the end", ONE), ("in the opening paragraph change March to May", ONE)):
            self.assertEqual([x for x, _ in told(goal, NOTE)], [want], goal)

    def test_what_else_is_none(self):
        for text in (f"# River path\n\n## What happened\n\n{ONE}\n\n## Repairs\n\n{TWO}\n\n{THREE}", f"River path\n==========\n\n{ONE}\n\n\n\n   \n{TWO}\n\n{THREE}", f"River path\n{ONE}\n{TWO}\n{THREE}",
                     f"Hi Anna,\n\n{ONE}\n\n{TWO}\n\n{THREE}\n\nBest,\nSam", f"RIVER PATH NEWS\n\nWhat happened\n{ONE}\n\nRepairs\n{TWO}\n\nOutlook\n{THREE}"):
            self.assertEqual([x for x, _ in told("shorten the second paragraph and the last paragraph", text)], [TWO, THREE], text)

    def test_lines_broken_by_hand_are_one(self):
        broken = "The river path was closed for most\nof March because of the flood. It\nopened again in April."
        self.assertEqual(told("shorten the second paragraph", f"River path\n\n{broken}\n\n{TWO}"), [(TWO, True)])
        self.assertEqual(told("shorten the first paragraph", f"River path\n\n{broken}\n\n{TWO}"), [(broken, True)])
        self.assertEqual(told("shorten the second paragraph", f"It rained.\nIt rained for days.\n\n{TWO}"), [(TWO, False)])

    def test_a_text_without_a_title_is_as_before(self):
        self.assertEqual(told("shorten the second paragraph", f"{ONE}\n\n{TWO}\n\n{THREE}"), [(TWO, False)])
        poem = "milk\nbread\neggs"
        self.assertEqual(told("remove the first paragraph", poem), [("milk", False)])

    def test_other_words_stay_with_the_brain(self):
        for goal in ("write three paragraphs", "swap the paragraphs", "write a paragraph 20 words long", "make the second sentence shorter", "the paragraph about benches", "counting the title, delete the second paragraph", "shorten the first two paragraphs"):
            self.assertEqual(whichpara.hint(goal, whichpara.split(NOTE)), "", goal)

    def test_the_program_knows_its_headings(self):
        pieces = ["River path is open again.", ONE, "Repairs.", TWO]          # with a full stop nobody could tell them by their looks
        self.assertEqual(whichpara.meant("cut the second paragraph", pieces, ["Title", "Text body", "Heading 1", "Text body"])[0][1], TWO)

    def test_too_few(self):
        self.assertIn("the text has 3", whichpara.hint("delete the fifth paragraph", whichpara.split(NOTE)))

    def test_what_the_brain_is_told(self):
        window = Fake(rows={1: dict(role="Document", value=NOTE, focused=True), 2: dict(role="Edit", value="", label="Find")})
        line = whichpara.at("make the second paragraph shorter", window)
        self.assertIn(f'reads "{TWO}"', line)            # the box itself is told with its first 300 letters only
        self.assertEqual(whichpara.at("make it shorter", window), "")


class Changing(unittest.TestCase):
    """A brain that counts along the title all the same is stopped before it writes."""

    def test_a_note(self):
        goal = "make the second paragraph shorter"
        self.assertIn("Two of the benches", whichpara.slip(goal, NOTE, NOTE.replace(ONE, "The path was closed.")))
        self.assertEqual(whichpara.slip(goal, NOTE, NOTE.replace(TWO, "Two benches are gone.")), "")
        for free in ("make the second paragraph shorter like the first one", "put a line after the second paragraph", "make the title shorter and leave the second paragraph"):
            self.assertEqual(whichpara.slip(free, NOTE, NOTE.replace(ONE, "The path was closed.")), "", free)

    def test_in_doubt_it_goes_through(self):
        """0.5.3 did all of these. The paragraph he names is what stays, a place or a measure."""
        for goal, new in (("Delete everything but the second paragraph", TWO), ("Delete everything except the second paragraph", TWO), ("Keep only the second paragraph", TWO), ("Replace the text with the second paragraph", TWO),
                          ("Shorten the whole text so that the second paragraph is the longest", f"River path\n\nIt was closed.\n\n{TWO}\n\nOpen again."), ("Remove the rest and leave the second paragraph", TWO),
                          ("Write a line under the second paragraph", NOTE.replace(THREE, "See you there.")), ("Move the second paragraph to the top", f"{TWO}\n\n{ONE}\n\n{THREE}"),
                          ("Make the text shorter but don't touch the second paragraph", NOTE.replace(ONE, "It was closed.")), ("Shorten the paragraph before the second paragraph", NOTE.replace(ONE, "It was closed.")),
                          ("Shorten the ninth paragraph", NOTE.replace(ONE, "It was closed.")), ("Shorten the second paragraph", NOTE.replace(ONE, "Closed.").replace(THREE, "Open."))):
            self.assertEqual(whichpara.slip(goal, NOTE, new), "", goal)
            if goal != "Shorten the second paragraph":          # the last one is held back only where one other alone is named
                self.assertEqual(whichpara.wrong(goal, whichpara.split(NOTE), ONE), "", goal)
                self.assertNotIn("Change that one alone", whichpara.hint(goal, whichpara.split(NOTE)))
        self.assertEqual(whichpara.wrong("Shorten the second paragraph", whichpara.split(NOTE), "River path news"), "")          # a title is no other paragraph
        for goal in ("Shorten the second paragraph", "Please delete the second paragraph", "Can you make the second paragraph shorter?"):
            self.assertIn("Two of the benches", whichpara.slip(goal, NOTE, NOTE.replace(ONE, "It was closed.")), goal)
            self.assertIn("Two of the benches", whichpara.wrong(goal, whichpara.split(NOTE), ONE), goal)

    def test_the_quick_way(self):
        """"Delete the third paragraph" needs no brain, and counts in the same way."""
        letter = f"River path, spring letter\n\nDear members,\n\n{ONE}\n\n{TWO}\n\n{THREE}\n\nBest wishes,\nRobin"
        for text, hard in ((letter, False), (NOTE, False), (f"River path\n{ONE}\n{TWO}\n{THREE}", True)):
            for n, want in enumerate((ONE, TWO, THREE), 1):
                a, b, _ = retouch.meant(["unit", "paragraph", n, 1], retouch.State(text, hard=hard))
                self.assertEqual(text[a:b], want)
            with self.assertRaisesRegex(retouch.Miss, "only 3 paragraphs"):
                retouch.meant(["unit", "paragraph", 4, 1], retouch.State(text, hard=hard))
        with self.assertRaisesRegex(retouch.Miss, "longer than I can read"):
            retouch.meant(["unit", "paragraph", 2, 1], retouch.State(TWO + "\n\n" + THREE, cut=(True, False)))

    def document(self, goal):
        text, o = ["River path news", "", ONE, "", TWO, "", THREE], office.Office(Fake(terppilot=Fake(goal=goal)))
        app = Fake(app="LibreOffice", text=lambda: list(text), kinds=lambda: ["Title"] + ["Text body"] * 6, find=lambda w: [w] if any(w in x for x in text) else [], words=lambda r: r, count=lambda: 30, before=lambda: (1, False), marked=lambda: [],
                   change=lambda r, new: text.__setitem__(slice(None), [x.replace(r, new) for x in text]))
        return o, app, text

    def test_a_document(self):
        o, app, text = self.document("delete the second paragraph")
        self.assertIn('begins "Two of the benches', o.paper(app))
        with self.assertRaisesRegex(office.Trouble, "Two of the benches"):
            o.doc_change(app, ONE, dict(to=""))
        question, go = o.doc_change(app, TWO, dict(to=""))
        self.assertIn("Two of the benches", str(vars(question) if hasattr(question, "__dict__") else question))          # the card names it by its words before it is gone
        go()
        self.assertNotIn(TWO, text)

    def test_other_changes_go_as_before(self):
        o, app, text = self.document("change March to May")
        self.assertNotIn("counted for you", o.paper(app))
        o.doc_change(app, "March", dict(to="May"))[1]()
        self.assertIn("most of May", text[2])


class Spans(unittest.TestCase):
    def check_spans(self, text, hard, want):
        got = whichpara.spans(text, hard)
        self.assertEqual([text[a:b] for a, b in got], want)
        prev = -1
        for a, b in got:
            self.assertTrue(0 <= a <= b <= len(text), (a, b, len(text)))
            self.assertGreater(a, prev)
            self.assertEqual(text[a:b], text[a:b].strip())
            self.assertFalse(text[a:b].endswith("\r"))
            prev = b
        return got

    def test_crlf_wrapped_paragraphs(self):
        text = "line one\r\nline two\r\n\r\npara two"
        self.check_spans(text, False, ["line one\r\nline two", "para two"])

    def test_bare_cr_paragraphs(self):
        text = "line one\rline two\r\rpara two"
        self.check_spans(text, False, ["line one\rline two", "para two"])

    def test_vertical_tab_paragraphs(self):
        text = "line one\x0bline two\n\npara two"
        self.check_spans(text, False, ["line one\x0bline two", "para two"])

    def test_hard_breaks_strip_cr(self):
        text = "first para\r\nsecond para"
        self.check_spans(text, True, ["first para", "second para"])

    def test_repeated_identical_crlf_paragraphs(self):
        para = "The river path was closed for most\r\nof March because of the flood."
        text = f"{para}\r\n\r\n{para}\r\n\r\n{para}"
        got = self.check_spans(text, False, [para, para, para])
        self.assertEqual(len(got), 3)
        self.assertTrue(all(got[i][0] < got[i][1] < got[i + 1][0] for i in range(len(got) - 1)))

    def test_crlf_letter_counts_only_body(self):
        wrapped = "Two of the benches had to be taken out,\r\nand the small bridge got new boards."
        text = f"River path, spring letter\r\n\r\nDear members,\r\n\r\n## Repairs\r\n\r\n{ONE}\r\n\r\n{wrapped}\r\n\r\n{THREE}\r\n\r\nBest wishes,\r\nRobin"
        self.check_spans(text, False, [ONE, wrapped, THREE])


if __name__ == "__main__":
    unittest.main()
