"""Which one of them? "Edit" stands in every row of a list, "Name" in the part for the bill and in the part for the parcel, and a brain that is told only role and name has to guess.

For those, and only for those, this finds the few words that tell them apart: the row or the box they are in, or the line of text before them.
It goes by the tree the driver writes, where what is inside of something stands below it, further in. A guess would be worse than nothing,
because then the wrong one gets pressed with confidence: where the tree can be read in two ways, nothing is said.
"""
import re
from bisect import bisect_left
from functools import lru_cache

LINE = re.compile(r'(\s*)- (?:\[(\d+)\] )?(\w+)(?: "(.*?)")?(?= \[| = "|\s*$)')
ROWS = {"ListItem", "DataItem", "TreeItem"}
FIELDS = {"Edit", "ComboBox", "Spinner", "Slider", "Document"}
PRESSED = {"Button", "SplitButton", "MenuItem", "CheckBox", "RadioButton", "Hyperlink", "TabItem", "Image", "Thumb", "ScrollBar", "Separator", "TitleBar", "StatusBar"}      # their names say what they do, not what they belong to
SHORT, MOST = 60, 6000              # characters: of what is said about one; about all together


@lru_cache(4096)                    # the same names are compared again and again
def flat(text):
    return " ".join(str(text or "").replace("&", "").split()).rstrip(" :*").casefold()


class Lines:
    """The tree, line by line: how deep, its number, role and name, where what is in it ends, and what it is in."""

    def __init__(self, tree, rows):
        self.all, open_ = [], []
        for m in filter(None, map(LINE.match, tree.split("\n"))):
            deep, id, n = len(m[1]), int(m[2]) if m[2] else None, len(self.all)
            while open_ and self.all[open_[-1]]["deep"] >= deep:
                self.all[open_.pop()]["end"] = n
            name = rows[id].get("label") if id in rows else m[4]
            self.all.append(dict(deep=deep, id=id, role=m[3], name=" ".join(str(name or "").split()), up=open_[-1] if open_ else None))
            open_.append(n)
        for n in open_:
            self.all[n]["end"] = len(self.all)
        self.at = {x["id"]: n for n, x in enumerate(self.all) if x["id"] is not None}
        self.named, self.level = {}, {}
        for n, x in enumerate(self.all):
            self.level.setdefault(x["deep"], []).append(n)
            self.named.setdefault((x["role"], x["name"]), []).append(n)
        self.fields = {flat(x["name"]) for x in self.all if x["role"] in FIELDS}

    def path(self, n):
        while n is not None:
            yield n
            n = self.all[n]["up"]

    def own(self, n, same):
        """The biggest part around it that has no other one of them in it."""
        best = n
        for up in self.path(n):
            if self.all[up]["role"] == "Window" or bisect_left(same, self.all[up]["end"]) - bisect_left(same, up) > 1:
                break
            best = up
        return best

    def words(self, some, field):
        """What these lines call something. The name of a field says nothing about the field itself."""
        out = {}
        for x in (self.all[n] for n in some):
            if x["role"] not in PRESSED and (key := flat(x["name"])) not in out and re.search(r"\w", x["name"]) and not (field and key in self.fields):
                out[key] = x["name"]
        return list(out.values())

    def among(self, deep, up):
        """What stands so deep inside of that one, or in the whole tree."""
        there = self.level[deep]
        return there if up is None else there[bisect_left(there, up + 1):bisect_left(there, self.all[up]["end"])]

    def inside(self, n, part, told, field):
        """The names of what it is in, then the text beside it there. For a row itself: what is written in it, unless that is told right after it anyway."""
        around = [x for x in self.path(n) if part <= x < n][::-1]
        beside = range(part + 1, min(self.all[part]["end"], part + 60))
        return self.words(around + [x for x in beside if x != n and x not in around and (part != n or self.all[x]["id"] not in told)], field)

    def before(self, parts, want, field):
        """The words in front of each, where nothing in the tree holds them together: a heading, or a name on the same level.
        They can as well stand behind each. Then some come after the last one, too, and nobody can tell."""
        level = {(self.all[p]["deep"], self.all[p]["up"]) for p in parts}
        if len(level) != 1:
            return None
        (deep, up), out, last = level.pop(), [], -1
        taken = set(parts)
        beside = [n for n in self.among(deep, up) if n not in taken]
        if any(self.words([n], field) for n in beside if n > parts[-1]):
            return None
        for p in parts:
            out.append(self.words(beside[bisect_left(beside, last + 1):bisect_left(beside, p)], field))
            last = p
        near = min(map(len, out))                   # the first of them has the title of the whole window in front of it as well
        return [out[parts.index(p)][-near:] for p in want] if near else None


def left_of(rows, ids):
    """The field on the same line, to the left of each: "Browse..." belongs to the box beside it. Only if all of them have one."""
    fields, out = [(f, r["label"]) for r in rows.values() if r["role"] in ("Edit", "ComboBox") and (r.get("label") or "").strip() and not r.get("is_password") and (f := r.get("frame"))], []
    for i in ids:
        me = rows[i].get("frame")
        near = [(me["x"] - f["x"] - f["w"], name) for f, name in fields if f["y"] <= me["y"] + me["h"] / 2 <= f["y"] + f["h"] and -2 <= me["x"] - f["x"] - f["w"] < 200] if me else []
        if not near:
            return None
        out.append([min(near)[1]])
    return out


def code(row):
    """What the program itself calls a control, if that is a word: "btnRefresh", and not "1001"."""
    x = str(row.get("automation_id") or row.get("hint") or "")
    return x[:SHORT] if re.search(r"[^\W\d_]{3}", x) and not re.search(r"\d{4}|[{}]", x) else ""


def apart(some):
    """From the words of each, as few as tell them apart, or nothing."""
    full = [set(map(flat, x)) for x in some if x]
    everywhere = set.intersection(*full) if len(full) > 1 else set()
    some = [[w for w in x if flat(w) not in everywhere] for x in some]
    kinds = lambda n: len({tuple(map(flat, x[:n])) for x in some if x})
    best = max((1, 2, 3), key=lambda n: (kinds(n), -n))
    if not any(some) or all(some) and kinds(best) < 2:
        return None
    long = [", ".join(x[:best]) for x in some]
    cut = [x if len(x) <= SHORT else x[:SHORT].rstrip() + "..." for x in long]
    return cut if len(set(cut)) == len(set(long)) else [x[:160] for x in long]


def context(tree, rows, told, order=True):
    """{number: more to say about it} for those of the controls told that cannot be told apart. order: they are told in the order of the tree."""
    out, sets, found = {}, {}, []
    told = {i: rows[i] for i in told if not rows[i].get("seen")}         # what was found in the picture has numbers of its own
    for i in told:
        name = (rows[i].get("label") or "").strip()
        if not name and rows[i]["role"] in FIELDS | PRESSED and (own := code(rows[i])):
            out[i] = {"called": own}
        sets.setdefault((rows[i]["role"], name, "" if name else code(rows[i])), []).append(i)
    lone = [i for i, r in rows.items() if r["role"] in ("Edit", "ComboBox", "Spinner") and not (r.get("label") or "").strip()]
    if not tree or not lone and all(len(x) < 2 for x in sets.values()):
        return out
    lines = Lines(tree, rows)
    near = labels(lines, [i for i in lone if i in lines.at])
    out.update({i: x for i, x in near.items() if i in told})
    for (role, name, _), ids in sets.items():
        if len(ids := [i for i in ids if i in lines.at and i not in near]) < 2:
            continue
        row_of = lambda n, part: next((x for x in lines.path(n) if part <= x < n and lines.all[x]["role"] in ROWS and lines.all[x]["name"]), None)
        same, field = lines.named.get((role, " ".join(name.split())), []), role in FIELDS       # also those further down that are not told: what stands before the next one can belong to them
        parts = {n: lines.own(n, same) for n in same}
        in_rows = {i: row_of(lines.at[i], parts[lines.at[i]]) for i in ids}
        clear = {i for i, r in in_rows.items() if order and None not in in_rows.values() and lines.all[r]["id"] in told}        # its row is told right before it, and so it is with all of them: "Ada Lovelace", "Edit", "Grace Hopper", "Edit"
        if len(clear) == len(ids) or 9 * (len(ids) - len(clear)) > MOST:
            continue
        want = [lines.at[i] for i in ids]
        said, key = apart([lines.inside(n, parts[n], told, field) for n in want]), "in"
        for other in () if said else (lambda: not field and left_of(rows, ids), lambda: len(set(parts.values())) == len(parts) and lines.before([parts[n] for n in same], [parts[n] for n in want], field)):
            said = said or (words := other()) and apart(words)
        if not said and len({re.sub(r"[\W\d_]+", "", x) for x in map(code, map(rows.get, ids))} - {""}) == len(ids):        # "txtBillingName", "txtParcelName"
            said, key = [code(rows[i]) for i in ids], "called"
        if said:
            found.append({i: {key: x} for i, x in zip(ids, said) if x and i not in clear})
    size = 0
    for some in sorted(found, key=len):             # of a huge window the smaller sets first, and each whole or not at all
        size += sum(len(x) + 8 for more in some.values() for x in more.values())
        if size > MOST:
            break
        for i, more in some.items():
            out[i] = out.get(i, {}) | more
    return out


def labels(lines, ids):
    """The text in front of fields that have no name. In a form they take turns: text, field, text, field. Text behind the last one can mean that each text belongs to the field before it,
    unless they end with a colon; and where all the texts come first and then all the fields, the last text would go to the first field."""
    groups, out = {}, {}
    for i in ids:
        x = lines.all[lines.at[i]]
        groups.setdefault((x["deep"], x["up"]), []).append(i)
    for (deep, up), some in groups.items():
        level = lines.among(deep, up)
        before = [lines.all[level[k - 1]] if (k := bisect_left(level, lines.at[i])) else None for i in some]
        if not all(b and b["role"] == "Text" and re.search(r"\w", b["name"]) for b in before):
            continue
        last = level.index(max(lines.at[i] for i in some))
        if all(b["name"].endswith((":", "*")) for b in before) or not any(lines.all[n]["role"] == "Text" for n in level[last + 1:]):
            out.update({i: {"after": b["name"][:SHORT]} for i, b in zip(some, before)})
    return out
