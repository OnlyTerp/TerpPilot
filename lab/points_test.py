"""A new point of a list is a line of its own with the list's own mark, in what he says, in Markdown and other text, and in the step that goes to a box.

    python lab/points_test.py
"""
from here import LAB, ROOT
import sys, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pilot, points
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True)


for said, want in (("Add a point to the end of the list: trim the trees", "end"), ("Put another bullet at the bottom of the list that says call Ben", "end"), ("The list needs one more item, clean the gutters", "end"), ("Put call the plumber at the end of the list", "end"),
                   ("Add free delivery as the last point", "end"), ("Add butter to the ingredients list", "end"), ("Add a point under cut the hedge", "there"), ("Add a sub-point to the second point of the list", ""), ("Put eggs at the top of the list", "there"),
                   ("Add a paragraph after the list", ""), ("Add 'by May' to the last point", ""), ("Write a heading over the list", ""), ("Make the list bold", ""), ("What is on the list?", ""), ("Change 45 to 50 in the list", ""), ("Put 50 instead of 45 in the list", ""), ("Point the arrow at the door", ""), ("Add a closing sentence", ""), ("Delete the last bullet", ""),
                   ("Add a row to the table", ""), ("Add a step at the end: let it cool", "end"), ("Put batteries on my shopping list", ""), ("forward the club schedule to the new members list and add a welcome line", ""), ("show me how to add a breakpoint and step through this loop", ""),
                   ("how would I write a unit test for this parser, step by step", ""), ("add a spotlight above the stage and point it at the center", ""), ("Add a task to my to-do list", ""), ("Add tea to the list and a paragraph at the end that says thanks", ""), ("", "")):
    check(f"{said!r}: {want or 'no new point'}", points.wanted(said) == want, points.wanted(said))

GOAL = "add a point to the end of the list"
for had, value, want in (("- milk\n- eggs", "jam", "\n- jam"), ("- milk\n- eggs\n", "jam", "- jam"), ("- milk\n- eggs", "\n- jam", "\n- jam"), ("1. a\n2. b", "c\nd", "\n3. c\n4. d"), ("1) a\n2) b", "2) c", "\n3) c"), ("- [x] a\n- [ ] b", "c", "\n- [ ] c"), ("- [x] a", "c", "\n- [ ] c"),
                         ("- a\n  - b", "c", "\n  - c"), ("a\r\n* b", "c", "\r\n* c"), ("milk\neggs", "jam", "jam"), ("", "jam", "jam")):
    got = points.added(had, value, GOAL); check(f"{had!r} and {value!r}: {want!r}", got == want, got)
check("another wish changes nothing", points.added("- a", "b", "add a smiley") == "b")
try: points.added("- a\n- b\n\nBye", "c", GOAL); check("words behind a text that ends in no list are refused", False)
except ValueError as e: check("words behind a text that ends in no list are refused", "'- b'" in str(e), str(e))
for had, now, why in (("- a\n- b\n\nBye", "- a\n- b\n- c\n\nBye", ""), ("- a\n- b\n\nBye", "- a\n- b c\n\nBye", "of their own"), ("- a\n- b\n\nBye", "- a\n- b\nc\n\nBye", "of their own"), ("- a\n- b", "- c\n- a\n- b", ""), ("- a\n- b\n\nBye", "- a\n- b\n\nBye\n\n- c", "behind other words"), ("- a\n- b\n\nBye", "- a\n- b c\n\nBye now", ""), ("- a\n  more", "- a\n  more\n- c\n- d", ""), ("- a\n\n- b\n\nBye", "- a\n\n- b\n\n- c\n\nBye", ""), ("milk\neggs", "milk\neggs\njam", ""), ("- a\n- b\n\nBye", "- a\n- b\n\nBye\nc", "")):
    got = points.amiss(had, now, GOAL); check(f"{now!r} after {had!r}: {why or 'a new point'}", why in got if why else not got, got)

TOP, BEFORE_LAST = "Add a bullet at the top of the list", "Add a bullet before the last one"
AB = "- A\n- B"
try: points.added(AB, "X", TOP); check("a point at the top cannot be appended", False)
except ValueError as e: check("a point at the top cannot be appended", "whole text" in str(e), str(e))
check("a new first point belongs at the top", not points.amiss(AB, "- X\n" + AB, TOP))
check("a new last point is not at the top", points.amiss(AB, AB + "\n- X", TOP))
check("before the last one is not the end", points.wanted(BEFORE_LAST) == "there")
check("the new point stands before the last one", not points.amiss(AB, "- A\n- X\n- B", BEFORE_LAST))
check("a point at the end keeps the numbering", points.added("1. A\n2. B", "X", GOAL) == "\n3. X")


# Orders about a list that are no wish for a new point. 0.5.3 does them, so nothing may stand in their way, not on the way to the box and not afterwards.
MILK, CALL = "- milk\n- eggs\n- bread", "- milk\n- call Ben\n- bread"
OPEN = (("Add a title to the top of the list", "# Shopping\n" + MILK), ("Add prices to the list", "- milk 1\n- eggs 2\n- bread 3"), ("Add numbers to the list", "1. milk\n2. eggs\n3. bread"), ("Put the items of the list in alphabetical order", "- bread\n- eggs\n- milk"),
        ("Add a checkbox to every item", "- [ ] milk\n- [ ] eggs\n- [ ] bread"), ("Add a thank you under the list", MILK + "\nThank you"), ("Add a blank line after every item", "- milk\n\n- eggs\n\n- bread"), ("Add an emoji to each point", "- milk \u2b50\n- eggs \u2b50\n- bread \u2b50"),
        ("Add a short intro to the list", "We need:\n" + MILK), ("Put a star in front of every item", "* milk\n* eggs\n* bread"), ("Add a due date to the task call Ben", "- milk\n- call Ben, due Friday\n- bread"), ("Put the last item first in the list", "- bread\n- milk\n- eggs"),
        ("Add the price 3 euros to eggs in the list", "- milk\n- eggs, 3 euros\n- bread"), ("Add organic to the bread on the list", "- milk\n- eggs\n- organic bread"), ("Add a closing line below the list", MILK + "\nThat is all"), ("Add a deadline to the last step", MILK + " by May"),
        ("Add who brings what to the list", "- milk (Ada)\n- eggs (Ben)\n- bread (Ada)"), ("Add jam to the list and thank Anna at the end", MILK + "\n- jam\nThanks, Anna"))


class Me:
    """As much of the planner as these parts need."""
    listy, in_code, as_point, still_typed = pilot.TerpPilot.listy, staticmethod(pilot.TerpPilot.in_code), pilot.TerpPilot.as_point, pilot.TerpPilot.still_typed
    def __init__(self, goal): self.goal = goal


def step(had, goal=GOAL, app="notepad.exe", title="notes.txt - Notepad", label="", **k):
    """The step as pilot.py sends it to a box in a usual window."""
    try: return Me(goal).as_point(dict(do="set", id=1, **k), types.SimpleNamespace(app=app, title=title), dict(role="Edit", label=label, value=had))["value"]
    except pilot.Stop as e: return f"NO: {e}"


check("a box: the words get the mark of the list, and are not put behind the last point", step("# Notes\n- a\n- b", value="c", add=True) == "\n- c")
check("a box: the whole text anew, with the words in the last line: not done", "NO" in step("- a\n- b", value="- a\n- b c"))
check("a box: the whole text anew, with a new point", step("- a\n- b\n\nBye", value="- a\n- b\n- c\n\nBye") == "- a\n- b\n- c\n\nBye")
check("a box: something else is asked for", step("- a\n- b", goal="fix the typo", value="- a\n- bc") == "- a\n- bc")
for said, now in OPEN:
    had = CALL if "Ben" in said and "call" in said else MILK
    check(f"{said!r}: goes on", step(had, goal=said, title="list.txt - Notepad", value=now) == now and not points.amiss(had, now, said), (step(had, goal=said, value=now), points.amiss(had, now, said)))
for said in ("Add a thank you under the list", "Add a title to the top of the list", "Add a closing line below the list"): check(f"{said!r} written behind the text: no mark is put before it", step(MILK, goal=said, value="Thank you", add=True) == "Thank you")
ENUM = "/**\n * The colours.\n * Keep them short.\n */\nenum Colour {\n  Red,\n  Green,\n}\n"; FLOW = "on: push\njobs:\n  test:\n    steps:\n      - uses: checkout\n      - run: pytest\n"; CONF = "# 1. port\n# 2. host\nport = 1\nhosts:\n- a\n- b\n"
for said, was, now in (("add an item to the enum: blue", ENUM, ENUM.replace("Green,\n", "Green,\n  Blue,\n")), ("add a step to the workflow that runs the linter", FLOW, FLOW + "        name: tests\n      # lint\n"), ("add an entry to the config: timeout 5", CONF, CONF + "timeout = 5\n")):
    for app, title, label in (("Code.exe", "● colour.ts - shop - Visual Studio Code", ""), ("Cursor.exe", "Untitled-1 - Cursor", ""), ("windsurf.exe", "shop - Windsurf", "ci.yml, Editor Group 1"), ("notepad++.exe", "C:\\shop\\app.ini - Notepad++", ""), ("Notepad.exe", "ci.yaml - Notepad", ""), ("chrome.exe", "Editing shop/.github/workflows/ci.yml at main", "")):
        check(f"{said!r} in {title!r}: left alone", step(was, goal=said, app=app, title=title, label=label, value=now) == now and step(was, goal=said, app=app, title=title, label=label, value="blue", add=True) == "blue")
check("  a Markdown file in VS Code is a list all the same", step("- a\n- b", app="Code.exe", title="todo.md - shop - Visual Studio Code", value="c", add=True) == "\n- c" and "NO" in step("- a\n- b", app="notepad++.exe", title="todo.txt - Notepad++", value="- a\n- b c"))
for said, was, now in (("add an item to the enum: blue", ENUM, 1),): check("  and without a file name in Notepad it is a list as before", "NO" in step("- a\n- b", goal=said, title="Untitled - Notepad", value="- a\n- b c"))
for said, want in (("Add a row for Berger, one rake", "row"), ("Add a column called Notes", "column"), ("Put 5 in row 7", ""), ("Make the first row bold", ""), ("Add 5 to column C", "")): check(f"{said!r}: {want or 'no new row'}", points.row(said) == want, points.row(said))
box = lambda v, many=False: dict(role="Edit", label="New task", value=v, many=many)
page = lambda *rows: types.SimpleNamespace(body=list(rows), lines=lambda r: r.get("many"), tap=None)
typed = Me("add a task: call Ben").still_typed; task = dict(role="ListItem", label="Call Ben", value="")
check("a task that is only typed in the box is not on the list yet", typed(page(box("Call Ben")), "Call Ben") and typed(page(box("Call Ben")), dict(id=1, value="Call Ben")) and typed(page(box("Call Ben")), dict(shows="Call Ben")))
check("  and one that stands in the list is", not typed(page(box("Call Ben"), task), "Call Ben") and not typed(page(box(""), task), "Call Ben"))
check("  and a text of several lines is the list itself", not typed(page(box("- a\n- Call Ben")), "Call Ben") and not typed(page(box("Call Ben", True)), "Call Ben"))
import injection_test as I


def ends(step, expect, goal):
    """How a request ends whose one step the add-on has read back, when the model wants to see its words in the window as well, where they never are."""
    office = types.SimpleNamespace(DO={"doc", "cells"}, serve=lambda s, w: "Wrote it", quick=lambda *a: None, close=lambda: None, stop=lambda: None)
    done = dict(do="done", say="I did it.", expect=[expect])
    return I.Rig(I.Page(), [step, done, done, done], goal, parts=dict(office=office)).reply["status"]


for step_, expect, goal in ((dict(do="doc", add="Trim the trees", after="x"), "Trim the trees", "add a point to the list: trim the trees"),):
    got = ends(step_, expect, goal); check(f"{step_['do']}: what the step has read back is not looked for in the window again", got == "done", got)
got = ends(dict(do="cells", put=[["Miller", "Muller"]], at="B3"), "Muller", "change Miller to Muller"); check("cells: that the value stands in one of them says nothing about which, so it is looked for as before", got != "done", got)
got = ends(dict(do="doc", add="Trim the trees"), "Order sent", "add a point to the list: trim the trees"); check("  and anything else still is", got != "done", got)


class Turns(I.Brain):
    """One answer after the other, as a real one gives them."""
    def __init__(self, *turns): self.turns = list(turns)
    def ask(self, text, on_text=None, picture=None): self.steps = self.turns.pop(0) if self.turns else []; super().ask(text, on_text, picture)


class Board(I.Page):
    """A page of tasks: what was typed goes on the list when its button is pressed."""
    def click(self, r):
        super().click(r); b = next(x for x in self.body if x["role"] == "Edit")
        if r["role"] == "Button" and b["value"]: n = len(self.rows) + 9; self.rows[n] = dict(b, id=n, role="ListItem", label=b["value"], value="", focused=False); b["value"] = ""


class Pad(I.Native):
    """Notepad, where typing goes to the end of the text."""
    def heard(self, text=""): self.rows[1]["value"] += text


NOTE = "- a\n- b\n\nBye\n"
def pad(value, text): p = Pad(dict(role="Document", label="Text editor", value=value, focused=True), title="notes.md - Notepad", app="notepad.exe"); r = I.Rig(p, None, GOAL, brain=Turns([dict(do="type", text=text), dict(do="done", say="It is the last point.", expect=[text.strip("- ")])], [dict(do="done", say="It is the last point.", expect=[text.strip("- ")])])); return r.reply["status"], p.rows[1]["value"]
got = pad(NOTE, "- c"); check("a line with the mark, typed behind the last words of a note: not called done", got[0] != "done" and got[1].endswith("- c"), got)
for box_, button, goal, words_ in (("New task", "Add", "add a task to call Mom", "Call Mom"), ("Card title", "Add card", "add a card: fix the login", "Fix the login"), ("Step name", "Add step", "add a step: check the oil", "Check the oil"), ("What needs to be done?", "Create", "add an item to the list: bread", "Bread"), ("Add a to-do", "OK", "add water the plants to my to-do list", "Water the plants")):
    set_, press, done = dict(do="set", id=1, value=words_), dict(do="click", id=2), dict(do="done", say="It is on the list.", expect=[words_])
    def run(*turns): p = Board(dict(role="Edit", label=box_), dict(role="Button", label=button)); r = I.Rig(p, None, goal, brain=Turns(*turns)); return p.did, r.asked, r.reply["status"], [x["label"] for x in p.body if x["role"] == "ListItem"]
    got = run([set_, press, done]); check(f"{box_!r} and {button!r}: typed and pressed as before, without a question, and done", got == (["click " + button], [], "done", [words_]), got)
    got = run([set_, done], [press, done]); check("  said to be done too early: the button is pressed then, once", got == (["click " + button], [], "done", [words_]), got)
    got = run([set_, done], [done], [done]); check("  never pressed: not called done", got[2] != "done" and not got[3], got)
print(f"{sum(good)}/{len(good)}"); sys.exit(0 if all(good) else 1)
