"""One change in the open file of VS Code: what the brain may answer, and what is done when the editor does not take the marking. A made-up editor, no window and no network."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import borrow
import codepatch
import codewindow
import openfile

TEXT = "import math\n\nFEE = 6\n\n\ndef total(items):\n    amount = sum(items)\n    return amount + FEE\n\n\ndef subtotal(items):\n    amount = 0\n    return amount\n"


def answer(old, new, text=TEXT, **more):
    return codepatch.proposal(text, json.dumps(dict(old=old, new=new, say="Changed it.", **more)))


def applied(edit, text=TEXT):
    assert text.count(edit[0]) == 1
    return text.replace(edit[0], edit[1], 1)


class Answers(unittest.TestCase):
    def test_every_place(self):
        self.assertEqual(applied(answer("FEE", "COST", every=True)), TEXT.replace("FEE", "COST"))
        got = applied(answer("total", "whole_sum", every=True))          # a name is not changed inside another one
        self.assertIn("def whole_sum(items)", got)
        self.assertIn("def subtotal(items)", got)
        self.assertEqual(applied(answer("EE", "OO", every=True)), TEXT.replace("EE", "OO"))
        self.assertIsNone(answer("nowhere", "x", every=True))

    def test_a_name_in_one_function(self):
        got = applied(answer("amount", "summe", every=True, within=[6, 8]))
        self.assertIn("    summe = sum(items)\n    return summe + FEE", got)
        self.assertIn("    amount = 0\n    return amount\n", got)

    def test_the_same_lines_twice(self):
        text = "a = 1\nb = a\n\na = 1\nb = a\n"
        self.assertEqual(applied(answer("a", "z", text, every=True, within=[4, 5]), text), "a = 1\nb = a\n\nz = 1\nb = z\n")

    def test_taking_something_out(self):
        self.assertEqual(applied(answer("def subtotal(items):\n    amount = 0\n    return amount\n", "")), TEXT[:TEXT.index("def subtotal")])

    def test_one_of_several_places_is_still_asked_about(self):
        self.assertTrue(answer("amount", "x").endswith("?"))


class Before(unittest.TestCase):
    def test_what_the_reader_found_is_known(self):
        import time
        me = Box(said_before=("user: why is this red?",), host=Box(addons=dict(reader=Box(answered=(time.monotonic(), "The word return is misspelled on line 5.")))))
        self.assertEqual(codewindow.before(me), ["user: why is this red?", "assistant: The word return is misspelled on line 5."])
        me.host.addons["reader"].answered = time.monotonic() - 900, "Something from long ago."
        self.assertEqual(codewindow.before(me), ["user: why is this red?"])
        for goal in ("fix it", "do that", "yes please", "go ahead", "correct the error"):
            self.assertTrue(codepatch.LEANS.search(goal), goal)
        self.assertFalse(codepatch.LEANS.search("Change the maximum number of items to 25"))


class Range:
    def __init__(self, editor, text):
        self.editor, self.text = editor, text

    def GetText(self, _):
        return self.text if self.editor.shows else ""

    def FindText(self, old, *_):
        return Range(self.editor, old) if old in self.editor.text else None

    def Select(self):
        self.editor.told = self.text
        if self.editor.takes:                   # else Windows says that it is marked, and the editor has not taken it
            self.editor.marked = self.text


class Editor:
    """The keys and the clipboard of VS Code, as far as change() uses them. shows: does it give its text to other programs?"""
    shows = True

    def __init__(self, takes=True, spoils=False):
        self.text, self.takes, self.spoils, self.marked, self.told, self.board, self.had = TEXT, takes, spoils, "", "", "", None

    def press(self, keys):
        if keys == "ctrl+a":
            self.marked = self.told = self.text
        elif keys == "left":
            self.marked = self.told = ""
        elif keys == "ctrl+c":
            self.board = self.marked or self.text.split("\n")[0] + "\n"         # with nothing marked it copies the line
        elif keys in ("ctrl+v", "backspace"):
            new = self.board if keys == "ctrl+v" else ""
            self.had, self.text = self.text, self.text.replace(self.marked, new + "}" * self.spoils, 1)
            self.marked = self.told = ""
        elif keys == "ctrl+z":
            self.text = self.had


class Marks(unittest.TestCase):
    def change(self, editor, old="FEE = 6", new="FEE = 8", path="C:\\demo\\price.py", yes=True, shows=True, saved=True):
        cards = []
        class Pattern:
            DocumentRange = property(lambda _: Range(editor, editor.text + "\n" * (bool(editor.told) and editor.text.endswith(editor.told))))         # to the end marked, it has one more line
            GetSelection = lambda _: Box(Length=1, GetElement=lambda _: Range(editor, editor.told))
        pattern = Pattern()
        name = path.rsplit("\\", 1)[-1]
        row = dict(id=1, label=name if shows else "The editor is not accessible at this time.", role="Edit", focused=True, unseen=not shows, el=Box(GetCurrentPattern=lambda _: Box(QueryInterface=lambda _: pattern)))
        window = Box(cursor=lambda: row if shows else None, body=[], monaco=lambda r: True, url=openfile.INSIDE, app="Code.exe", at=dict(window_id=1), marked=lambda r: (editor.told, ""), holds_cursor=lambda r: True, chord=lambda keys, stay=None: (stay and stay(), editor.press(keys)))
        me = Box(emit=lambda *a, **k: None, goal="Change the fee", check=lambda: None, person_working=lambda w: None, more_to_come=lambda s: False, risk=lambda *a: None,
                 host=Box(private=lambda: None, approve=lambda *a: cards.append(a) or yes))
        it = object.__new__(codewindow.Editor)
        it.me, it.window, it.path, it.pasted, it.moved, it.guard = me, window, path, False, False, lambda: None
        it.key, it.go = lambda keys, stay=None: (stay and stay(), editor.press(keys)), lambda line: None
        editor.shows = shows
        file = openfile.File(name, path, TEXT if shows else "", row)
        file.line = 1
        openfile.fill(file, TEXT if saved else "older\n", not saved)

        class Clip:
            owed = 0
            __init__ = lambda s, w: None
            __enter__ = lambda s: s
            __exit__ = lambda s, *a: None
            ours = lambda s: True
            text = lambda s: editor.board
            put = lambda s, t: setattr(editor, "board", t)
            copied = lambda s, press, wait=1: (press(), editor.board)[1]
        with patch.object(borrow, "Clip", Clip), patch.object(openfile, "unseen", lambda w: [row]), patch.object(openfile, "of", lambda w: file), patch.object(codepatch, "plan", lambda *a, **k: (old, new, "Changed the fee.")), \
                patch.object(codewindow, "SETTLES", 0), patch.object(codewindow.os.path, "basename", lambda p: p.rsplit("\\", 1)[-1]):
            return codewindow.change(me, it), me, cards

    def test_the_editor_takes_the_marking(self):
        editor = Editor()
        self.assertEqual(self.change(editor)[0][0], "done")
        self.assertEqual(editor.text, TEXT.replace("FEE = 6", "FEE = 8"))

    def test_taking_lines_out(self):
        for takes in (True, False):
            editor = Editor(takes)
            self.assertEqual(self.change(editor, old="FEE = 6\n", new="")[0][0], "done")
            self.assertEqual(editor.text, TEXT.replace("FEE = 6\n", ""))
        editor, last = Editor(), "def subtotal(items):\n    amount = 0\n    return amount\n"
        self.assertEqual(self.change(editor, old=last, new="")[0][0], "done")
        self.assertEqual(editor.text, TEXT.replace(last, ""))

    def test_an_editor_that_passes_over_the_marking_is_changed_all_the_same(self):
        editor = Editor(takes=False)
        self.assertEqual(self.change(editor)[0][0], "done")
        self.assertEqual(editor.text, TEXT.replace("FEE = 6", "FEE = 8"))

    def test_an_editor_that_shows_its_text_to_nobody(self):
        """VS Code as it comes, without a screen reader."""
        for saved in (True, False):
            editor = Editor(takes=False)
            self.assertEqual(self.change(editor, shows=False, saved=saved)[0][0], "done")
            self.assertEqual(editor.text, TEXT.replace("FEE = 6", "FEE = 8"))

    def test_what_did_not_arrive_exactly_goes_out_again_and_the_brain_does_it(self):
        editor = Editor(spoils=True)
        result, me, _ = self.change(editor)
        self.assertIsNone(result)
        self.assertEqual((editor.text, me.by_hand), (TEXT, me.goal))

    def test_a_file_that_tells_agents_what_to_do_shows_the_change_first(self):
        for path in ("C:\\demo\\AGENTS.md", "C:\\demo\\.github\\workflows\\test.yml", "C:\\demo\\.cursorrules", "C:\\demo\\.vscode\\tasks.json"):
            editor = Editor()
            result, _, cards = self.change(editor, path=path, yes=False)
            self.assertEqual((result[0], editor.text, len(cards)), ("declined", TEXT, 1), path)
            self.assertIn("FEE = 8", cards[0][1])
        self.assertEqual(self.change(Editor(), path="C:\\demo\\agents.py")[2], [])


if __name__ == "__main__":
    unittest.main()
