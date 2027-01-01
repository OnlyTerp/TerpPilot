"""What tells controls of one name apart, in a window with a lot of text in it: the names in front of them are gone through once, and what is said is the same as when each was compared with all before it.

    python lab/alike_test.py         no model, no window
"""
import random, re, sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import alike

good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


links = {i: dict(role="Hyperlink", label="Open", value=f"https://example.org/{i}", at=(10, 20, 60, 40), enabled=True) for i in (1, 2)}
check("links to different pages at the same position still need a choice", not alike.equal(links, [1, 2]))
links[2]["value"] = links[1]["value"]
check("two copies of the same link still agree", alike.equal(links, [1, 2]))


def words(self, some, field):
    """Lines.words as it was: slow, and plainly right."""
    out = []
    for x in (self.all[n] for n in some):
        if x["role"] not in alike.PRESSED and re.search(r"\w", x["name"]) and not (field and alike.flat(x["name"]) in self.fields) and alike.flat(x["name"]) not in map(alike.flat, out):
            out.append(x["name"])
    return out


def behind(level, at, before):
    """The texts behind the last field without a name, as labels() found them."""
    return [x["name"] for x in level[at[-1] + 1:] if x["role"] == "Text" and x["deep"] in {b["deep"] for b in before + level[at[0]:at[-1]] if b["role"] == "Text"}]


def labels(lines, ids):
    """alike.labels as it was, with the depths put together anew for each text."""
    groups, out = {}, {}
    for i in ids: groups.setdefault(lines.box(lines.at[i]), []).append(i)
    for box, some in groups.items():
        level, ours = [lines.all[n] for n in lines.level(box)], set(some); at = [k for k, x in enumerate(level) if x["id"] in ours]
        if len(at) != len(some) or at[0] == 0: continue
        before = [level[k - 1] for k in at]
        if not all(b["role"] == "Text" and re.search(r"\w", b["name"]) and abs(b["deep"] - level[k]["deep"]) <= 2 for b, k in zip(before, at)): continue
        if any(k > 1 and level[k - 2]["role"] in ("CheckBox", "RadioButton") and not level[k - 2]["name"] for k in at): continue
        rest, ends = behind(level, at, before), (":", "*")
        if not rest or all(b["name"].endswith(ends) for b in before) and not any(x.endswith(ends) for x in rest):
            out.update({level[k]["id"]: {"after": b["name"][:alike.SHORT]} for k, b in zip(at, before)})
    return out


def as_it_was(ask):
    now = alike.Lines.words, alike.labels; alike.Lines.words, alike.labels = words, labels
    try: return ask()
    finally: alike.Lines.words, alike.labels = now


# ---- random windows ----------------------------------------------------------------
R = random.Random(7)
NAMES = ["Ada", "ada", "ADA ", "A&da", " Ada:", "Ada  Bo", "ada bo", "Ada\nBo", "Zoë", "ZOË", "Zoe\u0308", "Zoe", "Straße", "STRASSE", "Name", "name *", "Name:", "Total", "total", "Bill", "Parcel", "", " ", "...", "İzmir", "Bo", "Cy"]
SAME = [("Button", "Copy"), ("Button", "Delete"), ("Edit", "Name"), ("Edit", ""), ("CheckBox", "Total"), ("ComboBox", "Bill"), ("Hyperlink", "ada")]
BOXES = ["Group", "Pane", "ListItem", "DataItem", "List", "Custom", "Window", ""]          # "": left out by the driver, and what is in it stands further in all the same


def window():
    lines, rows, some, depth = ['- Window "x"'], {}, R.sample(SAME, R.choice((1, 2, 3, 4))), R.random() < .5
    def add(deep, role, name, up, numbered):
        i = len(rows) if numbered else None
        if numbered: rows[i] = dict(role=role, label=name, parent_index=up, **({"depth": deep} if depth else {}), **({"automation_id": R.choice(("btnAda", "btnBo", "1001"))} if R.random() < .1 else {}))
        lines.append("  " * deep + "- " + f"[{i}] " * numbered + role + (f' "{name}"' if name or R.random() < .1 else "")); return i
    def fill(deep, up, left):
        for _ in range(R.randrange(1, 9)):
            kind = R.random()
            if kind < .5: add(deep, "Text", R.choice(NAMES) + (f" {R.randrange(4)}" if R.random() < .3 else ""), up, R.random() < .1)
            elif kind < .78: add(deep, *R.choice(some), up, True)
            elif left:
                box = R.choice(BOXES); own = add(deep, box, R.choice(NAMES), up, True) if box and R.random() < .6 else add(deep, box, R.choice(NAMES), up, False) if box else None
                fill(deep + 1, up if own is None else own, left - 1)
    for _ in range(R.randrange(1, 5)): fill(1, None, 3)
    return "\n".join(lines), rows


def form():
    """Texts and fields without a name that take turns, more or less, not all as far in."""
    lines, rows, deep = ['- Window "x"'], {}, lambda: "  " * R.choice((1, 1, 1, 2, 3))
    text = lambda most: lines.extend(f'{deep()}- Text "{R.choice(NAMES)}"' for _ in range(R.randrange(most)))
    for i in range(R.randrange(1, 5)):
        text(3); lines.append(f'{deep()}- Text "{R.choice(NAMES)}"'); lines.append(f"  - [{i}] Edit"); rows[i] = dict(role="Edit", label="", parent_index=None)
    text(5); return "\n".join(lines), rows


wrong, said, folded, groups = [], Counter(), 0, 0
for n in range(8000):
    tree, rows = window() if n % 4 else form(); told = [i for i in rows if R.random() < .9]; order, whole = R.random() < .8, R.random() < .9
    ask = lambda: alike.context(tree, rows, told, order, whole)
    now, was = ask(), as_it_was(ask)
    if now != was or list(now) != list(was): wrong.append((tree, was, now))
    said.update(k for x in now.values() for k in x); groups += len({(rows[i]["role"], rows[i]["label"]) for i, x in now.items() if "in" in x}) > 1
    lines = alike.Lines(tree, rows, whole); every = range(len(lines.all))
    for field in (True, False):
        a, b = lines.words(every, field), words(lines, every, field); folded += len({x["name"] for x in lines.all}) > len(b)
        if a != b: wrong.append((tree, b, a))
    for i in R.sample(list(rows), min(2, len(rows))):
        if (now := alike.its_place(tree, rows, i)) != (was := as_it_was(lambda: alike.its_place(tree, rows, i))): wrong.append((tree, was, now))
check(f"8000 random windows: the same is said, {dict(said)}, in {groups} of them about several names at once", not wrong and said["in"] > 2000 and said["after"] > 200 and groups > 200 and folded > 3000, (len(wrong), said, groups, wrong[:1]))

copies = {i: dict(role="Button", label="Copy") for i in (0, 1)}
def between(*texts, rows=copies): return alike.context("\n".join(['- Window "x"', *(f'  - Text "{x}"' for x in texts[0]), '  - [0] Button "Copy"', *(f'  - Text "{x}"' for x in texts[1]), '  - [1] Button "Copy"']), rows, rows)
got = between(["Ada", "Report", "ADA", "report :"], ["Bo", "bo ", "Notes"])
check("a name that comes again in other letters is said once, as it was written first", got == {0: {"in": "Ada, Report"}, 1: {"in": "Bo"}}, got)


# ---- how the work grows ----------------------------------------------------------------
def work(ask):
    """How many names are made plain for one answer."""
    n, flat = 0, alike.flat
    def counted(text):
        nonlocal n; n += 1; return flat(text)
    alike.flat = counted
    try: ask()
    finally: alike.flat = flat
    return n
long = lambda n: lambda: between([f"Entry {i}" for i in range(n)], ["Bo"])
few, many = work(long(300)), work(long(1200))
check("four times the text in front of them is four times the work, not sixteen", many < 5 * few, (few, many))

print(f"\n{sum(good)} of {len(good)}"); sys.exit(not all(good))
