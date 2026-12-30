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
                   ("Add a row to the table", ""), ("Add a step at the end: let it cool", "end"), ("Put batteries on my shopping list", ""), ("Add a task to my to-do list", ""), ("Add tea to the list and a paragraph at the end that says thanks", ""), ("", "")):
    check(f"{said!r}: {want or 'no new point'}", points.wanted(said) == want, points.wanted(said))

GOAL = "add a point to the end of the list"
for had, value, want in (("- milk\n- eggs", "jam", "\n- jam"), ("- milk\n- eggs\n", "jam", "- jam"), ("- milk\n- eggs", "\n- jam", "\n- jam"), ("1. a\n2. b", "c\nd", "\n3. c\n4. d"), ("1) a\n2) b", "2) c", "\n3) c"), ("- [x] a\n- [ ] b", "c", "\n- [ ] c"), ("- [x] a", "c", "\n- [ ] c"),
                         ("- a\n  - b", "c", "\n  - c"), ("a\r\n* b", "c", "\r\n* c"), ("milk\neggs", "jam", "jam"), ("", "jam", "jam")):
    got = points.added(had, value, GOAL); check(f"{had!r} and {value!r}: {want!r}", got == want, got)
check("another wish changes nothing", points.added("- a", "b", "add a smiley") == "b")
try: points.added("- a\n- b\n\nBye", "c", GOAL); check("words behind a text that ends in no list are refused", False)
except ValueError as e: check("words behind a text that ends in no list are refused", "'- b'" in str(e), str(e))
for had, now, why in (("- a\n- b\n\nBye", "- a\n- b\n- c\n\nBye", ""), ("- a\n- b\n\nBye", "- a\n- b c\n\nBye", "of their own"), ("- a\n- b\n\nBye", "- a\n- b\nc\n\nBye", "of their own"), ("- a\n- b", "- c\n- a\n- b", "not be the last"), ("milk\neggs", "milk\neggs\njam", ""), ("- a\n- b\n\nBye", "- a\n- b\n\nBye\nc", "of their own")):
    got = points.amiss(had, now, GOAL); check(f"{now!r} after {had!r}: {why or 'a new point'}", why in got if why else not got, got)


def step(had, goal=GOAL, **k):
    """The step as pilot.py sends it to a box in a usual window."""
    me = types.SimpleNamespace(goal=goal)
    try: return pilot.TerpPilot.as_point(me, dict(do="set", id=1, **k), types.SimpleNamespace(), dict(role="Edit", value=had))["value"]
    except pilot.Stop as e: return f"NO: {e}"


check("a box: the words get the mark of the list, and are not put behind the last point", step("# Notes\n- a\n- b", value="c", add=True) == "\n- c")
check("a box: the whole text anew, with the words in the last line: not done", "NO" in step("- a\n- b", value="- a\n- b c"))
check("a box: the whole text anew, with a new point", step("- a\n- b\n\nBye", value="- a\n- b\n- c\n\nBye") == "- a\n- b\n- c\n\nBye")
check("a box: something else is asked for", step("- a\n- b", goal="fix the typo", value="- a\n- bc") == "- a\n- bc")
for said, want in (("Add a row for Berger, one rake", "row"), ("Add a column called Notes", "column"), ("Put 5 in row 7", ""), ("Make the first row bold", ""), ("Add 5 to column C", "")): check(f"{said!r}: {want or 'no new row'}", points.row(said) == want, points.row(said))
box = lambda v, many=False: dict(role="Edit", label="New task", value=v, many=many)
page = lambda *rows: types.SimpleNamespace(body=list(rows), lines=lambda r: r.get("many"))
typed = pilot.TerpPilot.still_typed; task = dict(role="ListItem", label="Call Ben", value="")
check("a task that is only typed in the box is not on the list yet", typed(page(box("Call Ben")), "Call Ben") and typed(page(box("Call Ben")), dict(id=1, value="Call Ben")) and typed(page(box("Call Ben")), dict(shows="Call Ben")))
check("  and one that stands in the list is", not typed(page(box("Call Ben"), task), "Call Ben") and not typed(page(box(""), task), "Call Ben"))
check("  and a text of several lines is the list itself", not typed(page(box("- a\n- Call Ben")), "Call Ben") and not typed(page(box("Call Ben", True)), "Call Ben"))
print(f"{sum(good)}/{len(good)}"); sys.exit(0 if all(good) else 1)
