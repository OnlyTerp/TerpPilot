"""A PDF page with many blanks: its letters are split into pieces once for each set of blanks, and not again for every blank. The 1040 of the IRS has 132 on one page, and took 15 seconds to read.
What stands beside each blank is what the plain way finds, and nothing of a form is kept longer than the form. Made-up forms only, no window, no model, no clock.

    python lab/pdfonce_test.py
"""
import contextlib, gc, random, re, sys, weakref
from here import LAB, ROOT
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import pdf_pages as made, pdfpage
good, bad, dice = 0, 0, random.Random(1040)


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:700]}", flush=True)


def plain(sheet, cuts=()):
    """The pieces of a page without keeping anything, letter by letter."""
    out = []
    for row in sheet.rows:
        part = []
        for ch in row:
            if part and (ch[0] - part[-1][1] > 1.1 * ch[3] or any(part[-1][0] < c[0] + 1 <= ch[0] + 2 and c[1] - 3 <= ch[2] <= c[3] for c in cuts)): out.append(part); part = []
            if ch[4].strip() or part: part.append(ch)
        out.append(part)
    pieces = [(p[0][0], p[-1][1], p[0][2], max(c[3] for c in p), pdfpage.spelt(p)) for p in out if p]
    return [p for p in pieces if re.search(r"\w", p[4].replace("_", ""))]


@contextlib.contextmanager
def instead(name, new):
    was = getattr(pdfpage, name); setattr(pdfpage, name, new)
    try: yield
    finally: setattr(pdfpage, name, was)


class Rows(list):
    """The letters of one page, row by row. It counts how often somebody goes through all of them."""
    times = 0
    def __iter__(self): self.times += 1; return super().__iter__()


def times(raw):
    """How often the letters of each page are gone through while the form is read."""
    real = pdfpage.rows
    with instead("rows", lambda chars: Rows(real(chars))): return [s.rows.times for s in pdfpage.Form(raw).prints.values()]


def told(F): return [(b.kind, b.name, b.label, b.near, b.rest, b.choices, b.sign, b.parts, [(p, r) for p, r, _ in b.spots]) for b in F.blanks], F.text()


def lines(many, word="Entry"):
    """Four fields on a line, each with a word at its left, and every eighth is a square to tick."""
    words, fields = [], []
    for i in range(many):
        x, y = 30 + 140 * (i % 4), 800 - 18 * (i // 4); words.append((x, y, f"{word} {i}", 8))
        fields.append(made.tick(x + 60, y - 2, f"t{i}") if i % 8 == 7 else made.box(x + 60, y - 3, x + 130, y + 10, f"f{i}"))
    return made.text(*words), fields


def circles():
    """Every group leaves out blanks of its own, so this page has many sets. Some words run right through a field."""
    words, groups = [], []
    for i in range(12):
        y = 780 - 40 * i; words += [(40, y, f"Question {i}"), (165, y, "yes"), (245, y, "no"), (300, y, "a sentence that goes on under the field")]
        groups += [("<</FT/Btn/Ff 49152/T(q%d)/V/Off/Kids[{KIDS}]>>" % i, [made.dot(150, y - 2, "1"), made.dot(230, y - 2, "0")]), made.box(360, y - 3, 420, y + 10, "same")]
    return made.text(*words), groups


def printed(): return made.text(*((50, 800 - 18 * i, f"Question {i}: ____________________  Date: ______________") for i in range(40))), []


FORMS = dict(rental=made.rental(), tax=made.tax(), paper=made.paper(), many=made.pdf([lines(160)], more=made.LOOKS), circles=made.pdf([circles(), lines(40), circles()], more=made.LOOKS), printed=made.pdf([printed()]))

# ---- how often
few, many = times(made.pdf([lines(40)], more=made.LOOKS)), times(FORMS["many"])
check("160 fields on a page: its letters are gone through a few times, and no more often than with 40", many == few and many[0] <= 4, (few, many))
got = times(FORMS["printed"]); check("80 printed blanks on a page: a few times as well", got[0] <= 6, got)

# ---- the same as the plain way
for name, raw in FORMS.items():
    F = pdfpage.Form(raw); now = told(F)
    with instead("pieces", plain): want = told(pdfpage.Form(raw))
    check(f"{name}: {len(F.blanks)} blanks, each with the words that the plain way finds", now == want and now[0], [x for x in zip(now[0], want[0]) if x[0] != x[1]][:2])
F = pdfpage.Form(FORMS["many"]); check("and those are the right ones", [b.near for b in F.blanks] == [f"Entry {i}" for i in range(160)], [b.near for b in F.blanks][:9])

wrong = []
for name in ("circles", "rental", "printed"):
    s = pdfpage.Form(FORMS[name]).prints[0]; pool = [(x := dice.uniform(-20, 560), y := dice.uniform(300, 810), x + dice.uniform(2, 200), y + dice.uniform(3, 40)) for _ in range(12)]
    pool += [(a, b, c, d + 50) for a, b, c, d in pool] + [(a + 9, b + 9, c + 9, d + 9) for a, b, c, d in pool]          # nearly the same place is another one
    for cuts in [[r] for r in pool] + [dice.choices(pool, k=dice.randint(0, 8)) for _ in range(120)]:
        got = pdfpage.pieces(s, cuts)
        if list(got) != plain(s, cuts): wrong.append((name, cuts))
        cuts.append((0, 0, 600, 850))          # whoever asked may go on with his own list
        for spoil in ("clear", "reverse"):     # and with what he got
            if hasattr(got, spoil): getattr(got, spoil)()
check("many different sets of blanks on one page, in any order and again: always the pieces of that set, whatever became of the last answer", not wrong, (len(wrong), wrong[:1]))

# ---- nothing of a form outlives it, and none gets the words of another
twins = [made.pdf([lines(24, word)], more=made.LOOKS) for word in ("Entry", "Other")]; near = [[b.near.split()[0] for b in pdfpage.Form(raw).blanks] for raw in (*twins, *twins)]
check("two forms with the same places and other words, by turns: each has its own", near == [["Entry"] * 24, ["Other"] * 24] * 2, [x[0] for x in near])
class Words(str): """Text that can be watched: a plain one does not say whether it is still there."""
real, seen = pdfpage.spelt, []
def spelt(row): text = Words(real(row)); seen.append(weakref.ref(text)); return text
with instead("spelt", spelt): F = pdfpage.Form(FORMS["circles"])
left = [weakref.ref(x) for x in (F, *F.prints.values())]; had = sum(r() is not None for r in seen); del F, s; gc.collect()
check("a form that is done with is gone, its pages and the pieces that were kept with them too", had and not any(r() is not None for r in left + seen), (had, sum(r() is not None for r in left + seen)))

# ---- the cells of one line, which a program did not put at quite the same height
def under(*ys): return [(b.kind, b.near, [tuple(round(v) for v in r) for _, r, _ in b.spots]) for b in pdfpage.Form(made.pdf([(made.text((50, 746, "Surname")) + "".join(f"0.7 w {100 + i * 60} {y} m {160 + i * 60} {y} l S\n" for i, y in enumerate(ys)), [])])).blanks]
even = under(*[743] * 5); check("a line in five pieces is one blank", [x[2][0][0::2] for x in even] == [(100, 400)], even)
for ys in ((743.24, 743.26) * 2 + (743.24,), (743.26, 743.24) * 2 + (743.26,), (743.2, 743.3, 743.2, 743.3, 743.2), (742.9, 743.1, 743.3, 743.1, 742.9)): check(f"and so it is when they lie a hair apart: {ys[:3]}", [x[2][0][0::2] for x in under(*ys)] == [(100, 400)], under(*ys))
J = pdfpage.joined; check("in whatever order they come", J([(100.3, 10, 20), (100.2, 20, 30), (100.2, 0, 10)]) == J([(100.2, 0, 10), (100.3, 10, 20), (100.2, 20, 30)]) == [(100.0, 0, 30)], J([(100.3, 10, 20), (100.2, 20, 30), (100.2, 0, 10)]))
check("two lines stay two: another height, or a gap", J([(100, 0, 10), (102, 10, 20)]) == [(100.0, 0, 10), (102.0, 10, 20)] and J([(100.24, 0, 10), (100.26, 12, 20)]) == [(100.0, 0, 10), (100.0, 12, 20)] and J([]) == [], J([(100, 0, 10), (102, 10, 20)]))
print(f"{good} of {good + bad}", flush=True); sys.exit(bool(bad))
