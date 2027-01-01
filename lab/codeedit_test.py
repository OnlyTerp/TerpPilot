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
        got = applied(answer("amount", "summe", every=True, within=["def total(items):", "    return amount + FEE"]))
        self.assertIn("    summe = sum(items)\n    return summe + FEE", got)
        self.assertIn("    amount = 0\n    return amount\n", got)

    def test_a_function_that_is_not_certain_is_asked_about(self):
        for within in ([6, 8], ["def total(items):", "    return amount"], ["def total(rows):", "    return amount + FEE"], ["", ""], ["def total(items):"], "def total(items):", ["def total(items):", "def total(items):"]):
            with self.subTest(within=within):
                self.assertEqual(answer("amount", "summe", every=True, within=within), codepatch.BOUNDS)
        twice = "class One:\n    def go(self, n):\n        return n\n\nclass Two:\n    def go(self, n):\n        return n\n"
        self.assertEqual(answer("n", "k", twice, every=True, within=["    def go(self, n):", "        return n"]), codepatch.BOUNDS)
        got = answer("n", "k", twice, every=True, within=["class Two:\n    def go(self, n):", "        return n"])
        self.assertEqual(applied(got, twice), "class One:\n    def go(self, n):\n        return n\n\nclass Two:\n    def go(self, k):\n        return k\n")

    def test_an_answer_that_thinks_aloud(self):
        edit = json.dumps(dict(old="FEE = 6", new="FEE = 8", say="Changed it."))
        for reply in (edit, f"The braces {{ }} are fine. The edit is\n\n```json\n{edit}\n```", f"  {edit}\n"):
            self.assertEqual(applied(codepatch.proposal(TEXT, reply)), TEXT.replace("FEE = 6", "FEE = 8"), reply)
        for reply in (edit + "\nBut do not make it.", edit[:-1], "{}", "No edit fits.", "[" + edit + "]"):
            self.assertIsNone(codepatch.proposal(TEXT, reply), reply)

    def test_the_ends_of_functions(self):
        """In six languages, each with a neighbour that has the same names and the same last line."""
        for one in ("def {}(\n    n,\n):\n    if (n):\n        return 0\n\n    return n", "function {}(n) {{\n  if (n) {{\n    return 0;\n  }}\n  return n;\n}}", "static int {}(int n)\n{{\n    return n;\n}}",
                    "func {}(n int) int {{\n\treturn n\n}}", "local function {}(n)\n  if n then\n    return 0\n  end\n  return n\nend", "fn {}(n: i32) -> i32 {{\n    n\n}}"):
            a, b, c = (one.format(x) for x in ("first", "second", "third"))
            text = f"{a}\n\n{b}\n{c}\n"
            with self.subTest(one):
                got = applied(answer("n", "count", text, every=True, within=[b.split("\n")[0], b.split("\n")[-1]]), text)
                self.assertEqual(got[:len(a) + 2], a + "\n\n")
                self.assertTrue(got.endswith(f"\n{c}\n"))
                self.assertNotRegex(got[len(a) + 2:-len(c) - 2], r"\bn\b")

    def test_a_comment_further_left_does_not_end_a_function(self):
        text = "def f(x):\n    a = x\n# note\n    return x\n\nprint(1)\n"
        start, end = codepatch.function(text, "def f(x):")
        self.assertEqual(text[start:end], "def f(x):\n    a = x\n# note\n    return x")
        got = codepatch.proposal(text, json.dumps(dict(old="x", new="value", say="Renamed x.", every=True)), "rename x to value in f", 2)
        self.assertEqual(applied(got, text), "def f(value):\n    a = value\n# note\n    return value\n\nprint(1)\n")

    def test_a_long_string_further_left_does_not_end_a_function(self):
        for quote, other in (('"""', "'''"), ("'''", '"""')):
            one = f"def f(x):\n    a = {quote}\nhello x\n\n# {other} x\n{quote}\n    return a + x"
            text = one + "\n\n\ndef g(x):\n    return x\n"
            with self.subTest(quote):
                self.assertEqual(codepatch.function(text, "def f(x):", "    return a + x"), (0, len(one)))
        for line in (f"a = {other[0]}{quote}{other[0]}", f"a = x  # {quote}", f"# don't {quote}", f"a = {quote}x{quote}", f"a = {quote}\\{quote} x{quote}"):         # none of these leaves a string open
            one = f"def f(x):\n    {line}\n    return x"
            with self.subTest(line):
                self.assertEqual(codepatch.function(one + "\n\ny = 1\n", "def f(x):"), (0, len(one)))
        self.assertIsNone(codepatch.function('def f(x):\n    a = """\nhello x\n\ndef g(x):\n    return x\n', "def f(x):"))

    def test_ifdef_does_not_end_a_function(self):
        one = "int f(int x)\n{\n#ifdef A\n    x++;\n#endif\n    return x;\n#ifdef B\n    x--;\n#endif\n}"
        text = one + "\n\n#ifdef A\nint g(int x)\n{\n    return x;\n}\n#endif\n"
        self.assertEqual(codepatch.function(text, "int f(int x)", "}"), (0, len(one)))

    def test_what_stands_above_the_next_function_belongs_to_that_one(self):
        one = "def f(x):\n    return x"
        self.assertEqual(codepatch.function(one + "\n\n# about g\ndef g(x):\n    return x\n", "def f(x):"), (0, len(one)))
        self.assertEqual(codepatch.function(one + "\n\n# the end\n", "def f(x):"), (0, len(one)))
        rust = "fn f(x: i32) -> i32 {\n    x\n}"
        self.assertEqual(codepatch.function(rust + "\n#[test]\nfn g() {\n    f(1);\n}\n", "fn f(x: i32) -> i32 {"), (0, len(rust)))
        method = "    def f(self, x):\n        return x"
        text = f"class Shop:\n{method}\n\n    # about g\n    def g(self, x):\n        return x\n"
        self.assertEqual(codepatch.function(text, "    def f(self, x):"), (12, 12 + len(method)))

    def test_a_wrong_last_line_is_still_no_function(self):
        text = "def f(x):\n    a = x\n# note\n    return x\n\n# about g\ndef g(x):\n    return 1\n"
        for last in ("    a = x", "# note", "# about g", "    return 1"):
            self.assertIsNone(codepatch.function(text, "def f(x):", last), last)
        self.assertIsNotNone(codepatch.function(text, "def f(x):", "    return x"))

    def test_a_new_name_for_one_function_never_goes_to_all_of_the_file(self):
        reply = json.dumps(dict(old="amount", new="summe", say="Renamed it.", every=True))
        for said, line, start, end in (("Rename amount to summe in total", None, 24, 97), ("Rename amount to summe in this function", 12, 97, 999), ("In the function subtotal call amount summe", 1, 97, 999)):
            want = TEXT[:start] + TEXT[start:end].replace("amount", "summe") + TEXT[end:]
            self.assertEqual(applied(codepatch.proposal(TEXT, reply, said, line)), want, said)
        for said, line in (("Rename amount to summe in this function", 3), ("Rename amount to summe in this function", None)):
            self.assertEqual(codepatch.proposal(TEXT, reply, said, line), codepatch.BOUNDS, said)
        self.assertIsInstance(codepatch.proposal(TEXT, reply, "Rename amount to summe in this file"), tuple)

    def test_the_same_lines_twice(self):
        text = "a = 1\nb = a\n\nif 1:\n    a = 1\nb = a\n\nif 2:\n    a = 1\nb = a\n"
        self.assertEqual(applied(answer("a", "z", text, every=True, within=["if 2:", "    a = 1"]), text), text[::-1].replace("1 = a", "1 = z", 1)[::-1])
        rows = "x\nx\nx\n"                      # places that overlap
        old, new, _ = codepatch.everywhere(rows, "x", "y", 2, 5) + ("",)
        self.assertEqual(rows.replace(old, new, 1), "x\ny\ny\n")
        page = "def a():\n    n = 1\n\x0c\ndef b():\n    n = '\u2028'\n    return n\n"
        self.assertEqual(applied(answer("n", "k", page, every=True, within=["def b():", "    return n"]), page), "def a():\n    n = 1\n\x0c\ndef b():\n    k = '\u2028'\n    return k\n")

    def test_both_names_are_his(self):
        said = "Rename amount to summe in total"
        self.assertEqual(codepatch.renamed(("def total(", "def summe(", "Renamed it."), said, TEXT), codepatch.NAMES)
        whole = TEXT.replace("amount = sum(items)\n    return amount + FEE", "summe = sum(items)\n    return summe + FEE")
        part = "amount = sum(items)", "summe = sum(items)", "Renamed it."          # it forgot the other place
        for said, line in ((said, None), ("Rename the variable amount in this function to summe", 7), ("In the function total rename amount to summe", 1)):
            self.assertEqual(applied(codepatch.renamed(part, said, TEXT, line)), whole, said)
        self.assertEqual(codepatch.renamed(part, "Rename amount to summe in subtotal", TEXT), codepatch.BOUNDS)         # it is in another function
        odd = "class Shop {\n  sum(rows) {\n    const n = rows.length;\n    if (rows.length) {\n      return rows;\n    }\n    return n;\n  }\n}\n\nconst list = (rows) => {\n  return rows;\n};\n"
        for name, line in (("sum", None), ("list", None), ("this function", 5), ("this function", 12)):
            a, b = (0, odd.index("const list")) if name == "sum" or line == 5 else (odd.index("const list"), len(odd))
            first = odd.index("rows", a)
            part = odd[first - 5:first + 5], odd[first - 5:first + 5].replace("rows", "items"), "Renamed it."
            got = codepatch.renamed(part, f"Rename rows to items in {name}", odd, line)
            self.assertEqual(applied(got, odd), odd[:a] + odd[a:b].replace("rows", "items") + odd[b:], (name, line))
        shell = "total() {\n  local n=1\n}\n:: n\n"
        self.assertEqual(codepatch.renamed(("local n=1", "local k=1", "x"), "Rename n to k in this function", shell, 4), codepatch.BOUNDS)
        text = "def a(rows):\n    return rows\n"
        got = codepatch.proposal(text, json.dumps(dict(old=text, new=text.replace("rows", "entries"), say="Renamed it.")))
        self.assertEqual(applied(codepatch.renamed(got, "Rename rows to entries in a", text), text), text.replace("rows", "entries"))
        for said, edit in (("Rename the function total to whole", ("def total(", "def whole(", "x")), ("Rename this function to whole", ("def total(", "def whole(", "x")), ("Change the fee to 8", ("FEE = 6", "FEE = 8", "x")), ("Rename amount to summe", "Which one?"), ("Rename amount to summe", None)):
            got = codepatch.renamed(edit, said, TEXT)
            self.assertEqual(applied(got) if isinstance(got, tuple) else got, applied(edit) if isinstance(edit, tuple) else edit, said)

    def test_a_new_name_is_all_that_a_rename_brings(self):
        A, W = ("amount = sum(items)", "summe = sum(items)", "x"), TEXT.replace("amount = sum(items)\n    return amount + FEE", "summe = sum(items)\n    return summe + FEE")
        for said in ("In the function total call amount summe instead", "in total call amount summe", "Could you call amount summe in this function?", "In this function rename amount to summe", "Name amount summe instead in this function",
                     "Rename the variable amount in this function to summe", "Change the name of amount in this function to summe", "Call it summe instead in this function"):
            self.assertEqual(applied(codepatch.renamed(A, said, TEXT, 7)), W, said)
        half = "return amount + FEE", "summe = amount\n    return summe + FEE", "Added a call."
        other = "amount = sum(items)", "total = sum(items)", "x"
        for said in ("In the function total call amount summe instead", "Call it summe instead", "Rename amount to summe", "Name the variable amount summe", "Change the name of amount to summe"):
            for wrong in (half, other):
                self.assertEqual(codepatch.renamed(wrong, said, TEXT, 7), codepatch.NAMES, said)
        self.assertEqual(codepatch.renamed(("def total(", "def whole_sum(", "x"), "Rename total to whole sum", TEXT)[1][:14], "def whole_sum(")        # said, not typed
        self.assertEqual(codepatch.renamed(("def total(", "def whole(", "x"), "Change the name of this function to whole", TEXT, 7)[1][:10], "def whole(")
        self.assertEqual(codepatch.renamed(A, "Rename the sum to summe", TEXT, 7), codepatch.NAMES)      # no such name was said
        def reply(said, old, new):
            return codepatch.renamed(("amount = sum(items)", f"amount = sum(items)".replace(old, new), "x"), said, TEXT, 7)
        for said, new in (("Rename amount to summe", "sum_"), ("Rename amount to summe in total", "summe_in"), ("Rename amount to summe", "summ"), ("In the total function, rename amount to summe", "summe2"), ("Within total rename amount to summe", "summe2"), ("Rename it to summe in total", "summe_in_total")):
            self.assertEqual(reply(said, "amount", new), codepatch.NAMES, (said, new))
        for said in ("Within total rename amount to summe", "In the total function, rename amount to summe", "Please, in total, rename amount to summe", "Within the function total call amount summe"):
            self.assertEqual(applied(reply(said, "amount", "summe")), W, said)
        tiny = "def a(n):\n    return n\n\ndef b(n):\n    return n + 1\n"
        for said in ("in the function a rename n to k", "In a rename n to k", "Within a, rename n to k", "In function a call n k instead", "rename n to k in a"):
            self.assertEqual(applied(codepatch.renamed(("def a(n)", "def a(k)", "x"), said, tiny, 1), tiny), tiny.replace("a(n):\n    return n", "a(k):\n    return k"), said)
            self.assertIsInstance(codepatch.renamed(("n + 1", "k + 1", "x"), said, tiny, 5), str, said)
        part = "amount = sum(items)", "summe = sum(items)", "x"           # he names no place: the function that the cursor is in, or he is asked
        both = "amount = sum(items)\n    return amount", "summe = sum(items)\n    return summe", "x"
        self.assertEqual(applied(codepatch.renamed(both, "Call amount summe instead", TEXT, 7)), W)
        for edit, line in ((part, 7), (both, 3), (both, 12), (both, None)):
            self.assertEqual(codepatch.renamed(edit, "Call amount summe instead", TEXT, line), codepatch.NAMES, line)
        for old in ("FEE = 6\n", "\n\nFEE = 6", "    return amount + FEE\n", "FEE = 6\n\n\ndef total(items):\n    amount = sum(items)\n    return amount + FEE"):       # wherever it begins and ends, it still stands in the file
            for text in (TEXT, TEXT.replace("import math", "n = 0")):
                got = codepatch.renamed((old, old.replace("FEE", "COST"), "x"), "Rename the constant fee to cost", text.replace("return amount + FEE", "return amount + FEE", 1), 3)
                self.assertTrue(got == codepatch.NAMES or text.count(got[0]) == 1, (old, got))
        both = "    amount = sum(items)\n    return amount", "    summe = sum(items)\n    return summe", "x"
        text = TEXT.replace("def total(items):", "def total(items):\n    n = 0")
        self.assertEqual(applied(codepatch.renamed(both, "Call amount summe instead", text, 7), text), W.replace("def total(items):", "def total(items):\n    n = 0"))
        calls = "def save(n):\n    return n\n\nsave(4)\nstore.save('save')\n"           # another thing of the same name stays
        edit = "def save(n):\n    return n\n\nsave(4)\n", "def persist(n):\n    return n\n\npersist(4)\n", "x"
        self.assertEqual(applied(codepatch.renamed(edit, "Rename the function save to persist", calls, 1), calls), edit[1] + "store.save('save')\n")
        for said in ("Call total recursively", "Call total again", "Call total asynchronously", "Add a rename button", "Fix the rename function", "Call save after the push", "Call total twice", "Add a function called half_price", "Call total from subtotal", "Make total call subtotal", "Replace all FEE with COST"):
            self.assertEqual(codepatch.renamed(half, said, TEXT, 7), half, said)

    def test_the_lines_of_a_question_are_counted_here(self):
        ask = lambda *lines: codepatch.proposal(TEXT, json.dumps(dict(lines=lines)))
        self.assertEqual(ask("def total(items):", "def subtotal(items):"), "Do you mean line 6 or line 11?")
        self.assertEqual(ask("    amount = 0", "    return amount"), "Do you mean line 12 or line 13?")
        self.assertEqual(ask(3, 40), codepatch.WHICH)          # what a model counts is not told to him
        self.assertIsNone(ask("nowhere", "def total(items):"))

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
        it.here = lambda: True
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
