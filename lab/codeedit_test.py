"""One change in the open file of VS Code: what the brain may answer, and what is done when the editor does not take the marking. A made-up editor, no window and no network."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import codepatch
import codewindow
from codesafe_test import Code

TEXT = "import math\n\nFEE = 6\n\n\ndef total(items):\n    amount = sum(items)\n    return amount + FEE\n\n\ndef subtotal(items):\n    amount = 0\n    return amount\n"


def answer(old, new, text=TEXT, within=None, **more):
    """What becomes of a model's answer. within: the first and the last line of one function."""
    if within is not None:
        place = codepatch.function(text, *within) if isinstance(within, list) and len(within) == 2 and all(isinstance(x, str) for x in within) else None
        return (text[slice(*place)], codepatch.between(text, old, new, *place)) if place else codepatch.BOUNDS
    change = dict(old=old, new=new, say="Changed it.", **more)
    return codepatch.everywhere(text, change) or codepatch.proposal(text, json.dumps(change))


def held(edit, said, text, line=None):
    """The same held to his words, as plan() does it: a new name in one function needs no model, and every other one is what he said."""
    if own := codepatch.inside(said, text, line):
        return own
    return codepatch.said(edit, said, text, line) if isinstance(edit, tuple) else edit


def applied(edit, text=TEXT):
    assert text.count(edit[0]) == 1
    return text.replace(edit[0], edit[1], 1)


class Answers(unittest.TestCase):
    def test_every_place(self):
        self.assertEqual(applied(answer("FEE", "COST", all=True)), TEXT.replace("FEE", "COST"))
        got = applied(answer("total", "whole_sum", all=True))          # a name is not changed inside another one
        self.assertIn("def whole_sum(items)", got)
        self.assertIn("def subtotal(items)", got)
        self.assertEqual(applied(answer("EE", "OO", all=True)), TEXT.replace("EE", "OO"))
        self.assertIsNone(answer("nowhere", "x", all=True))

    def test_a_name_in_one_function(self):
        got = applied(answer("amount", "summe", all=True, within=["def total(items):", "    return amount + FEE"]))
        self.assertIn("    summe = sum(items)\n    return summe + FEE", got)
        self.assertIn("    amount = 0\n    return amount\n", got)

    def test_a_function_that_is_not_certain_is_asked_about(self):
        for within in ([6, 8], ["def total(items):", "    return amount"], ["def total(rows):", "    return amount + FEE"], ["", ""], ["def total(items):"], "def total(items):", ["def total(items):", "def total(items):"]):
            with self.subTest(within=within):
                self.assertEqual(answer("amount", "summe", all=True, within=within), codepatch.BOUNDS)
        twice = "class One:\n    def go(self, n):\n        return n\n\nclass Two:\n    def go(self, n):\n        return n\n"
        self.assertEqual(answer("n", "k", twice, all=True, within=["    def go(self, n):", "        return n"]), codepatch.BOUNDS)
        got = answer("n", "k", twice, all=True, within=["class Two:\n    def go(self, n):", "        return n"])
        at = twice.index("class Two")            # its place counts, for the same words stand in the other one
        self.assertEqual(twice[:at] + twice[at:].replace(*got), "class One:\n    def go(self, n):\n        return n\n\nclass Two:\n    def go(self, k):\n        return k\n")

    def test_an_answer_that_thinks_aloud(self):
        """It is asked for once more, alone, and nothing is cut out of the talk."""
        edit = dict(old="FEE = 6", new="FEE = 8")
        aloud = f"The braces {{ }} are fine. The edit is\n\n```json\n{json.dumps(dict(edit, say='Changed it.'))}\n```"
        for replies, ends in (([json.dumps(dict(edit, say="Changed it."))], True), ([aloud, json.dumps(edit)], True), (["No edit fits."], False), (["{}", "{}"], False), (["[" + json.dumps(edit) + "]"], False)):
            left = iter(replies)
            host = Box(brain=lambda *a, **k: Box(ask=lambda prompt, before: dict(final=next(left, "No edit fits."))), forget=lambda *a, **k: None)
            got = codepatch.plan(host, "Change the fee to 8", "price.py", TEXT, lambda: None, line=3)
            self.assertEqual(got and applied(got), TEXT.replace("FEE = 6", "FEE = 8") if ends else None, replies)

    def test_the_ends_of_functions(self):
        """In six languages, each with a neighbour that has the same names and the same last line."""
        for one in ("def {}(\n    n,\n):\n    if (n):\n        return 0\n\n    return n", "function {}(n) {{\n  if (n) {{\n    return 0;\n  }}\n  return n;\n}}", "static int {}(int n)\n{{\n    return n;\n}}",
                    "func {}(n int) int {{\n\treturn n\n}}", "local function {}(n)\n  if n then\n    return 0\n  end\n  return n\nend", "fn {}(n: i32) -> i32 {{\n    n\n}}"):
            a, b, c = (one.format(x) for x in ("first", "second", "third"))
            text = f"{a}\n\n{b}\n{c}\n"
            with self.subTest(one):
                got = applied(answer("n", "count", text, all=True, within=[b.split("\n")[0], b.split("\n")[-1]]), text)
                self.assertEqual(got[:len(a) + 2], a + "\n\n")
                self.assertTrue(got.endswith(f"\n{c}\n"))
                self.assertNotRegex(got[len(a) + 2:-len(c) - 2], r"\bn\b")

    def test_a_new_name_for_one_function_never_goes_to_all_of_the_file(self):
        for said, line, start, end in (("Rename amount to summe in total", None, 24, 97), ("Rename amount to summe in this function", 12, 97, 999), ("In the function subtotal call amount summe", 1, 97, 999)):
            want = TEXT[:start] + TEXT[start:end].replace("amount", "summe") + TEXT[end:]
            self.assertEqual(applied(held(answer("amount", "summe", all=True), said, TEXT, line)), want, said)
        for said, line in (("Rename amount to summe in this function", 3), ("Rename amount to summe in this function", None)):
            self.assertEqual(held(answer("amount", "summe", all=True), said, TEXT, line), codepatch.BOUNDS, said)
        self.assertIsInstance(held(answer("amount", "summe", all=True), "Rename amount to summe in this file", TEXT), tuple)

    def test_the_same_lines_twice(self):
        text = "a = 1\nb = a\n\nif 1:\n    a = 1\nb = a\n\nif 2:\n    a = 1\nb = a\n"
        self.assertEqual(applied(answer("a", "z", text, all=True, within=["if 2:", "    a = 1"]), text), text[::-1].replace("1 = a", "1 = z", 1)[::-1])
        rows = "x\nx\nx\n"                      # places that overlap
        self.assertEqual(codepatch.swapped(rows, "x", "y", 2, 5), "x\ny\ny\n")
        page = "def a():\n    n = 1\n\x0c\ndef b():\n    n = '\u2028'\n    return n\n"
        self.assertEqual(applied(answer("n", "k", page, all=True, within=["def b():", "    return n"]), page), "def a():\n    n = 1\n\x0c\ndef b():\n    k = '\u2028'\n    return k\n")

    def test_both_names_are_his(self):
        said = "Rename amount to summe in total"
        self.assertIsNone(codepatch.renamed("def total(", "def summe(", said, TEXT))
        whole = TEXT.replace("amount = sum(items)\n    return amount + FEE", "summe = sum(items)\n    return summe + FEE")
        part = "amount = sum(items)", "summe = sum(items)", "Renamed it."          # it forgot the other place
        for said, line in ((said, None), ("Rename the variable amount in this function to summe", 7), ("In the function total rename amount to summe", 1)):
            self.assertEqual(applied(held(part, said, TEXT, line)), whole, said)
        self.assertIsNone(codepatch.renamed(*part[:2], "Rename amount to summe in subtotal", TEXT))         # it is in another function
        odd = "class Shop {\n  sum(rows) {\n    const n = rows.length;\n    if (rows.length) {\n      return rows;\n    }\n    return n;\n  }\n}\n\nconst list = (rows) => {\n  return rows;\n};\n"
        for name, line in (("sum", None), ("list", None), ("this function", 5), ("this function", 12)):
            a, b = (0, odd.index("const list")) if name == "sum" or line == 5 else (odd.index("const list"), len(odd))
            first = odd.index("rows", a)
            part = odd[first - 5:first + 5], odd[first - 5:first + 5].replace("rows", "items"), "Renamed it."
            got = held(part, f"Rename rows to items in {name}", odd, line)
            self.assertEqual(applied(got, odd), odd[:a] + odd[a:b].replace("rows", "items") + odd[b:], (name, line))
        shell = "total() {\n  local n=1\n}\n:: n\n"
        self.assertEqual(held(("local n=1", "local k=1", "x"), "Rename n to k in this function", shell, 4), codepatch.BOUNDS)
        text = "def a(rows):\n    return rows\n"
        got = codepatch.proposal(text, json.dumps(dict(old=text, new=text.replace("rows", "entries"), say="Renamed it.")))
        self.assertEqual(applied(held(got, "Rename rows to entries in a", text), text), text.replace("rows", "entries"))
        for said, edit in (("Rename the function total to whole", ("def total(", "def whole(", "x")), ("Rename this function to whole", ("def total(", "def whole(", "x")), ("Change the fee to 8", ("FEE = 6", "FEE = 8", "x")), ("Rename amount to summe", "Which one?"), ("Rename amount to summe", None)):
            got = held(edit, said, TEXT)
            self.assertEqual(applied(got) if isinstance(got, tuple) else got, applied(edit) if isinstance(edit, tuple) else edit, said)

    def test_a_new_name_is_all_that_a_rename_brings(self):
        A, W = ("amount = sum(items)", "summe = sum(items)", "x"), TEXT.replace("amount = sum(items)\n    return amount + FEE", "summe = sum(items)\n    return summe + FEE")
        for said in ("In the function total call amount summe instead", "in total call amount summe", "Could you call amount summe in this function?", "In this function rename amount to summe", "Name amount summe instead in this function",
                     "Rename the variable amount in this function to summe", "Change the name of amount in this function to summe", "Call it summe instead in this function"):
            self.assertEqual(applied(held(A, said, TEXT, 7)), W, said)
        half = "return amount + FEE", "summe = amount\n    return summe + FEE", "Added a call."
        other = "amount = sum(items)", "total = sum(items)", "x"
        for said in ("In the function total call amount summe instead", "Call it summe instead", "Rename amount to summe", "Name the variable amount summe", "Change the name of amount to summe"):
            for wrong in (half, other):
                got = held(wrong, said, TEXT, 7)            # with the place in his words no model is asked, so its answer cannot be wrong
                self.assertEqual(got if isinstance(got, str) else applied(got), W if codepatch.inside(said, TEXT, 7) else codepatch.NAMES, said)
        self.assertEqual(held(("def total(", "def whole_sum(", "x"), "Rename total to whole sum", TEXT)[1][:14], "def whole_sum(")        # said, not typed
        self.assertEqual(held(("def total(", "def whole(", "x"), "Change the name of this function to whole", TEXT, 7)[1][:10], "def whole(")
        self.assertEqual(held(A, "Rename the sum to summe", TEXT, 7), codepatch.NAMES)      # no such name was said
        def reply(said, old, new):
            return held(("amount = sum(items)", f"amount = sum(items)".replace(old, new), "x"), said, TEXT, 7)
        for said, new in (("Rename amount to summe", "sum_"), ("Rename amount to summe in total", "summe_in"), ("Rename amount to summe", "summ"), ("In the total function, rename amount to summe", "summe2"), ("Within total rename amount to summe", "summe2"), ("Rename it to summe in total", "summe_in_total")):
            got = reply(said, "amount", new)
            self.assertEqual(got if isinstance(got, str) else applied(got), W if codepatch.inside(said, TEXT, 7) else codepatch.NAMES, (said, new))
        for said in ("Within total rename amount to summe", "In the total function, rename amount to summe", "Please, in total, rename amount to summe", "Within the function total call amount summe"):
            self.assertEqual(applied(reply(said, "amount", "summe")), W, said)
        tiny = "def a(n):\n    return n\n\ndef b(n):\n    return n + 1\n"
        for said in ("in the function a rename n to k", "In a rename n to k", "Within a, rename n to k", "In function a call n k instead", "rename n to k in a"):
            self.assertEqual(applied(held(("def a(n)", "def a(k)", "x"), said, tiny, 1), tiny), tiny.replace("a(n):\n    return n", "a(k):\n    return k"), said)
            self.assertIsNone(codepatch.renamed("n + 1", "k + 1", said, tiny, 5), said)
        part = "amount = sum(items)", "summe = sum(items)", "x"           # he names no place: the function that the cursor is in, or he is asked
        both = "amount = sum(items)\n    return amount", "summe = sum(items)\n    return summe", "x"
        self.assertEqual(applied(held(both, "Call amount summe instead", TEXT, 7)), W)
        for edit, line in ((part, 7), (both, 3), (both, None)):          # all of its places in that function, on a card that shows them
            self.assertEqual(applied(held(edit, "Call amount summe instead", TEXT, line)), W, line)
        self.assertEqual(held(both, "Call amount summe instead", TEXT, 12), codepatch.NAMES)
        for old in ("FEE = 6\n", "\n\nFEE = 6", "    return amount + FEE\n", "FEE = 6\n\n\ndef total(items):\n    amount = sum(items)\n    return amount + FEE"):       # wherever it begins and ends, it still stands in the file
            for text in (TEXT, TEXT.replace("import math", "n = 0")):
                got = held((old, old.replace("FEE", "COST"), "x"), "Rename the constant fee to cost", text.replace("return amount + FEE", "return amount + FEE", 1), 3)
                self.assertTrue(got == codepatch.NAMES or text.count(got[0]) == 1, (old, got))
        both = "    amount = sum(items)\n    return amount", "    summe = sum(items)\n    return summe", "x"
        text = TEXT.replace("def total(items):", "def total(items):\n    n = 0")
        self.assertEqual(applied(held(both, "Call amount summe instead", text, 7), text), W.replace("def total(items):", "def total(items):\n    n = 0"))
        calls = "def save(n):\n    return n\n\nsave(4)\nstore.save('save')\n"           # another thing of the same name stays
        edit = "def save(n):\n    return n\n\nsave(4)\n", "def persist(n):\n    return n\n\npersist(4)\n", "x"
        self.assertEqual(applied(held(edit, "Rename the function save to persist", calls, 1), calls), edit[1] + "store.save('save')\n")
        for said in ("Call total recursively", "Call total again", "Call total asynchronously", "Add a rename button", "Fix the rename function", "Call save after the push", "Call total twice", "Add a function called half_price", "Call total from subtotal", "Make total call subtotal", "Replace all FEE with COST"):
            self.assertEqual(applied(held(half, said, TEXT, 7)), applied(half), said)

    def test_the_lines_of_a_question_are_counted_here(self):
        ask = lambda *lines: codepatch.proposal(TEXT, json.dumps(dict(lines=lines)))
        self.assertEqual(ask("def total(items):", "def subtotal(items):"), "Do you mean line 6 or line 11?")
        self.assertEqual(ask("    amount = 0", "    return amount"), "Do you mean line 12 or line 13?")
        self.assertEqual(ask(3, 12), codepatch.WHICH)          # what a model counts is not told to him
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


class Step(unittest.TestCase):
    """The planner's openfile step, with an order that holds more than this one change."""
    BOTH = "Change the fee to 8 and add bread to my shopping list"

    def test_the_change_is_made_and_nothing_else(self):
        fee, out = ("FEE = 6", "FEE = 8"), ("FEE = 6\n", "")
        for edit in (fee, out, (TEXT[TEXT.index("def subtotal"):], "")):
            for saved in (True, False):
                code = Code(TEXT, saved)
                (status, say), _ = code.change(edit, self.BOTH)
                self.assertEqual((status, code.text, len(code.cards)), ("done", TEXT.replace(*edit), 1), say)

    def test_what_did_not_arrive_exactly_goes_out_again(self):
        code = Code(TEXT)
        code.put = lambda new, typing=False: Code.put(code, new + "}", typing)
        (status, say), _ = code.change(("FEE = 6", "FEE = 8"), self.BOTH)
        self.assertEqual((status, code.text), ("fail", TEXT))
        self.assertIn("The file is as it was", say)

    def test_a_file_that_tells_agents_what_to_do_shows_the_change_first(self):
        for path in ("C:\\demo\\AGENTS.md", "C:\\demo\\.github\\workflows\\test.yml", "C:\\demo\\.cursorrules", "C:\\demo\\.vscode\\tasks.json"):
            code = Code(TEXT)
            (status, _), _ = code.change(("FEE = 6", "FEE = 8"), self.BOTH, path=path, yes=False)
            self.assertEqual((status, code.text, len(code.cards)), ("declined", TEXT, 1), path)
            self.assertIn("FEE = 8", code.cards[0][1])

    def test_a_question_and_an_empty_file_are_no_change(self):
        for text, goal in ((TEXT, "What does the fee do here?"), ("", self.BOTH)):
            code = Code(text)
            self.assertIsNone(code.change(("FEE = 6", "FEE = 8"), goal)[0])
            self.assertEqual((code.text, code.cards), (text, []))


if __name__ == "__main__":
    unittest.main()
