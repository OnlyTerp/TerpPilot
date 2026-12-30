"""A comment in code is a comment, stands where he said, and nothing else changes.

    python lab/remarks_test.py
"""
from here import LAB, ROOT
import sys, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, remarks
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


PY = 'import os\n\nTAX = 0.19\n\n\n# adds two\ndef add(a, b):\n    return a + b\n\n\n@cached\ndef calculate_tax(amount):\n    url = "http://x"  # home\n    return amount * TAX\n'
JS = 'const rate = 2;\n\nfunction addItem(item) {\n  cart.push(item);\n}\n\nexport async function total() {\n  return cart.length * rate;\n}\n'
SQL, HTML, LUA = "select a\nfrom b\nwhere c = 1;\n", "<ul>\n  <li>One</li>\n</ul>\n", "local speed = 4\n\nlocal function run()\n  return speed\nend\n"
for said, want in (("add a comment above calculate tax that says German rate", True), ("put a to-do in the code that says check this", True), ("add a docstring to total", True), ("write a comment on the pull request", False), ("comment out the last line", False), ("add a comment and rename the function", False), ("add a to-do list app", False), ("fix the comment", False), ("add a row", False)):
    check(f"{said!r}: {'a comment' if want else 'something else'}", remarks.wanted(said) == want)
TAX = "add a comment above calculate tax that says German rate"
for name, goal, ext, old, new, why in (
        ("right above it", TAX, "py", PY, PY.replace("@cached", "# German rate\n@cached"), ""), ("between decorator and function", TAX, "py", PY, PY.replace("def calc", "# German rate\ndef calc"), ""), ("as the first line in it", "add a docstring to calculate_tax: German rate", "py", PY, PY.replace("(amount):\n", '(amount):\n    """German rate"""\n'), ""),
        ("on the same line", TAX, "py", PY, PY.replace("(amount):", "(amount):  # German rate"), ""), ("above another function", TAX, "py", PY, PY.replace("# adds two", "# adds two\n# German rate"), "calculate_tax is in line"), ("at the end of the file", TAX, "py", PY, PY + "# German rate\n", "calculate_tax is in line"),
        ("without its mark", TAX, "py", PY, PY.replace("@cached", "German rate\n@cached"), "no comment"), ("with another change in the code", TAX, "py", PY, PY.replace("@cached", "# German rate\n@cached").replace("0.19", "0.07"), "changes the code"), ("with a line lost", TAX, "py", PY, PY.replace("@cached", "# German rate\n@cached").replace("import os\n", ""), "changes the code"),
        ("a mark of another language", "add a comment above add item", "js", JS, JS.replace("function addItem", "# puts it in\nfunction addItem"), "no comment"), ("in JavaScript", "add a comment above add item that says puts it in", "js", JS, JS.replace("function addItem", "// puts it in\nfunction addItem"), ""), ("in it", "add a comment in total", "js", JS, JS.replace("total() {\n", "total() {\n  // all\n"), ""),
        ("at the wrong one", "add a comment above the function total", "js", JS, JS.replace("function addItem", "// all\nfunction addItem"), "total is in line"), ("the top of the file", "add a comment at the top of the file", "sql", SQL, "-- report\n" + SQL, ""), ("not at the top", "add a comment at the top of the file", "sql", SQL, SQL + "-- report\n", "top of the file"),
        ("in a page", "add a comment that says menu", "html", HTML, "<!-- menu -->\n" + HTML, ""), ("in Luau", "add a comment above run", "luau", LUA, LUA.replace("local function", "-- goes\nlocal function"), ""), ("a constant", "add a comment for TAX that says Germany", "py", PY, PY.replace("TAX = 0.19", "TAX = 0.19  # Germany"), ""),
        ("no place named", "add a comment that says old", "py", PY, PY + "# old\n", ""), ("a file nobody knows", TAX, "xyz", PY, "German rate", ""), ("something else asked for", "set tax to 0.07", "py", PY, PY.replace("0.19", "0.07"), ""), ("laid out anew by the editor", TAX, "py", PY, PY.replace("@cached", "# German rate\n@cached").replace("a + b", "a+b"), "")):
    got = remarks.amiss(old, new, goal, ext); check(f"{name}: {why or 'fine'}", why in got if why else not got, got)


class Me:
    as_remark, remark_in = pilot.TerpPilot.as_remark, staticmethod(pilot.TerpPilot.remark_in)
    goal = TAX
def step(title, **k):
    try: return Me().as_remark(dict(do="set", id=1, **k), types.SimpleNamespace(app="Code.exe", title=title), dict(role="Edit", label="", value=PY)) and "goes on"
    except pilot.Stop as e: return str(e)
check("the step in an editor: refused before anything is written", "nothing was changed" in step("tax.py - shop - Visual Studio Code", value=PY + "# German rate\n"), step("tax.py - shop - Visual Studio Code", value=PY + "# German rate\n"))
check("  the right one goes on, and one in a text file", step("tax.py - shop", value=PY.replace("@cached", "# German rate\n@cached")) == "goes on" == step("tax.txt - Notepad", value="x"))
print(f"{sum(good)}/{len(good)}"); sys.exit(0 if all(good) else 1)
