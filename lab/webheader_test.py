"""Who gets a mail that is written on a page: either everybody is proven by how the page is built, or the card says that not all could be read and shows a picture. Never does it leave one out without a word.

Pages made up at random, many hundreds of them, as trees and as plain rows. No window, no browser, no account.

    python lab/webheader_test.py
"""
from here import LAB, ROOT, SCRATCH
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import mailweb
import pilot
import sentproof_test
import webheader
from pc import Trouble
from sentproof_test import SUBJECT, TEXT, host, row
from webheader import Thing

NAMES = ["Ada Finch", "Bob Marsh", "all-staff", "Everyone", "To Do Team", "Karl von der Berg", "Friends of the Harbor e.V.", "R&D", "Sales2027", "Cc", "Send", "🎉", "O'Neill", "Ada"]
BOXES = dict(To=["To", "To recipients", "An"], Cc=["Cc", "Cc recipients"], Bcc=["Bcc", "Bcc recipients"])


class Made:
    """One form, with everybody who really gets the mail."""
    def __init__(self, seed, clean=False):
        self.r, self.clean, self.n, self.real, self.y = random.Random(seed), clean, 0, [], 40
        r = self.r
        some = r.random() < .4
        parts = [self.box(kind) for kind in BOXES if kind == "To" or r.random() < .5]
        parts.append(self.thing("Edit", "Subject", "Budget for bob@home.example"))
        if not clean:
            for _ in range(r.randint(0, 2)):
                parts.append(self.chip())           # one that stands in no box
            r.shuffle(parts)
        text = self.thing("Edit", "Message Body", "To everybody, and to tom@home.example: hello")
        text.key = "text"
        below = [self.thing("Button", x) for x in ("Send", "Discard draft", "Bold", "More options") if x == "Send" or r.random() < .6]
        below[0].key = "send"
        if not clean and r.random() < .2:           # last in the page, and yet over the text
            below.append(self.chip(up=True))
        self.form = self.thing("Group", "New Message" if some else "", kids=[*parts, text, *below])
        self.form.at = (0, 0, 400, 900)
        self.around = []
        if not clean and r.random() < .15:          # close by, and not in the form at all
            one = self.chip()
            self.around = [(x.role, x.label, x.value) for x in one.all() if x.label] or [("Image", "", "")]

    def thing(self, role, label="", value="", kids=(), up=False):
        self.n += 1
        self.y += 20
        return Thing(role, label, value, (10, 5, 90, 19) if up else (10, self.y, 90, self.y + 18), self.n, list(kids))

    def chip(self, up=False):
        r = self.r
        easy = self.clean or r.random() < .8
        name = r.choice(NAMES[:2] + NAMES[5:6] if self.clean else NAMES)
        mail = f"{r.choice(['ada', 'bob', 'x.y', 'eve+7'])}{len(self.real)}@work.example"
        how = r.choice(["whole", "brackets", "bare", "nested"] if easy else ["whole", "brackets", "bare", "nested", "name", "name", "parts", "more", "cut", "mute", "picture", "glued"])
        whole = f"{name} <{mail}>"
        self.real.append((name, mail if how in ("whole", "brackets", "bare", "nested") else None))
        role = r.choice(["Button", "ListItem", "Text", "Other"])
        if how == "nested":
            return self.thing(role, whole, kids=[self.thing("Text", name, up=up)] + [self.thing("Text", mail, up=up)] * (r.random() < .5), up=up)
        if how == "parts":
            return self.thing(role, "", kids=[self.thing("Text", name, up=up), self.thing("Text", mail, up=up)], up=up)
        if how == "glued":                          # the box around two of them says both in one breath
            other = f"{r.choice(NAMES[:2])} <eve{len(self.real)}@work.example>"
            self.real.append(("", other.split("<")[1][:-1]))
            return self.thing("Group", f"{name} {other}", kids=[self.thing(role, name, up=up), self.thing(role, other, up=up)], up=up)
        said = dict(whole=whole, brackets=f"{name} ({mail})", bare=mail, name=name, more=r.choice(["+3 more", "3 others", "+2", "and 4 more"]), cut=whole[:-6] + "...", mute="", picture=name)[how]
        return self.thing("Image" if how == "picture" else r.choice(["Button", "ListItem"]) if how == "mute" else role, said, up=up)

    def box(self, kind):
        """The word, the chips and the field, in any order and any depth."""
        r = self.r
        label, chips = r.choice(BOXES[kind]), [self.chip() for _ in range(r.randint(1 if kind == "To" else 0, 4))]
        typed = ""
        if r.random() < .2:
            typed = f"tom{self.n}@work.example, Zoe Quist <zoe{self.n}@work.example>"
            self.real += [("", f"tom{self.n}@work.example"), ("Zoe Quist", f"zoe{self.n}@work.example")]
        if self.clean or r.random() < .8:
            chips.append(self.thing(r.choice(["Edit", "ComboBox"]), label, typed or r.choice(["", label])))
        elif typed:
            chips.append(self.thing("Text", typed))
        if r.random() < .5:
            chips.insert(0, self.thing("Text", kind))
        if not self.clean:
            r.random() < .3 and r.shuffle(chips)
            r.random() < .3 and chips.append(self.thing("Button", r.choice(["Add Bcc", "Close", "Remove", "×", "Expand"])))
        while r.random() < .5:
            chips = [self.thing(r.choice(["Group", "List", "Other"]), "" if self.clean or r.random() < .7 else " ".join(x.label for x in chips), kids=chips)]
        return self.thing("Group", "", kids=chips)


def left_out(real, who):
    mails = {m for _, m in who}
    return [x for x in real if not x[1] or x[1] not in mails]


def in_front(form):
    """A group whose whole name is "Cc", right in front of the box Cc: nobody could tell that from the name of the box. The one thing that is let pass here."""
    rows = [x for x in form.all() if x.label or x.role in webheader.TYPED]
    return any(x.label == "Cc" and x.role not in webheader.TYPED and next((y.label for y in rows[n + 1:] if y.role in webheader.TYPED), "").startswith("Cc") for n, x in enumerate(rows))


class Trees(unittest.TestCase):
    def test_nobody_is_left_out(self):
        sure = alike = 0
        for seed in range(6000):
            made = Made(seed)
            who = webheader.proven(made.form, "text", "send", made.around)
            if who is not None:
                sure += 1
                gone = left_out(made.real, who)
                if gone == [("Cc", None)] and in_front(made.form):
                    gone, alike = [], alike + 1
                self.assertEqual(gone, [], (seed, who))
        self.assertLess(alike, 10)
        self.assertGreater(sure, 50)                # else this says nothing

    def test_a_plain_form_is_read_alone(self):
        for seed in range(300):
            made = Made(seed, clean=True)
            who = webheader.proven(made.form, "text", "send")
            self.assertIsNotNone(who, seed)
            self.assertEqual({m for _, m in who}, {m for _, m in made.real}, seed)

    def test_one_thing_too_many(self):
        """Whatever is put into a plain form over its text, wherever it is put: either it is on the card, or nothing counts as proven."""
        for seed in range(200):
            for role, label in (("Text", "all-staff"), ("Button", "Bob Marsh"), ("ListItem", ""), ("Image", "Ada"), ("Text", "+3 more"), ("Text", "…"), ("Group", "Everyone"), ("Button", "×"), ("Edit", "Reply to"), ("CheckBox", "Send to all"), ("Text", "Draft saved"), ("Button", "Saving"), ("Edit", "Saved"), ("Button", "Discard"), ("Button", "Send"), ("Button", "Attach files"), ("ListItem", "Cc")):
                made = Made(seed, clean=True)
                places = [x for x in made.form.all() if x.role in ("Group", "List", "Other") and "@" not in x.label]
                kids = made.r.choice(places).kids
                top = next((n for n, x in enumerate(kids) if x.key == "text"), len(kids))
                kids.insert(made.r.randint(0, top), Thing(role, label, "", (10, 50, 90, 60), "new"))
                self.assertIsNone(webheader.proven(made.form, "text", "send"), (seed, role, label))

    def test_what_a_thing_holds_counts_as_well_as_its_name(self):
        for seed in range(100):
            for role, label in (("Text", ""), ("Text", "To"), ("Button", "Cc"), ("Group", ""), ("Text", "Ada Finch <ada@work.example>"), ("ListItem", "")):
                made = Made(seed, clean=True)
                made.form.kids.insert(0, Thing(role, label, "bob@home.example", (10, 50, 90, 60), "new"))
                self.assertIsNone(webheader.proven(made.form, "text", "send"), (seed, role, label))
        self.assertIsNone(webheader.proven(Made(1, clean=True).form, "text", "send", [("Button", "Cc", "bob@home.example")]))

    def test_a_title_or_a_window_button_only_comes_before_all_the_rest(self):
        for role, label in (("Text", "New Message"), ("Button", "Minimize"), ("Button", "Save & close")):
            for at in (0, 1, 2):
                parts = [Thing("Button", "Ada Finch <ada@work.example>", at=(0, 9, 9, 19)), Thing("Edit", "To", at=(0, 20, 9, 29))]
                parts.insert(at, Thing(role, label, at=(0, 1, 9, 8)))
                who = webheader.proven(Thing("Group", kids=[*parts, Thing("Edit", "Message Body", at=(0, 90, 9, 99), key="text"), Thing("Button", "Send", at=(0, 100, 9, 109), key="send")]), "text", "send")
                self.assertEqual(who, None if at else [("Ada Finch", "ada@work.example")], (label, at))

    def test_only_a_list_of_mails_may_stand_beside_it(self):
        form, mails = (300, 100, 700, 600), [row(n, "ListItem", f"Mail {n}", at=(10, 60 * n, 280, 60 * n + 55)) for n in range(9)]
        inner = row("in", "Text", "Bob Marsh", at=(20, 125, 90, 140))
        self.assertTrue(webheader.beside(inner, [*mails, inner], form, 300))
        self.assertFalse(webheader.beside(inner, [*mails[:4], inner], form, 300))          # it ends over the text: that could be those who get it
        self.assertFalse(webheader.beside(inner, [inner], form, 300))
        self.assertFalse(webheader.beside(row("x", "ListItem", "Bob Marsh", at=(200, 125, 310, 140)), mails, form, 300))

    def test_a_form_without_a_box_proves_nothing(self):
        text, ada = Thing("Edit", "Message Body", at=(0, 90, 9, 99), key="text"), Thing("Text", "Ada Finch <ada@work.example>", at=(0, 9, 9, 19))
        self.assertIsNone(webheader.proven(Thing("Group", kids=[ada, text]), "text", "send"))
        self.assertIsNone(webheader.proven(Thing("Group", kids=[ada, Thing("Edit", "Cc"), text]), "text", "send"))
        self.assertEqual(webheader.proven(Thing("Group", kids=[ada, Thing("Edit", "To", "To"), text]), "text", "send"), [("Ada Finch", "ada@work.example")])


class Draft(sentproof_test.Web):
    """A page that gives nothing but its rows, in any order."""
    def __init__(self, h, heads):
        super().__init__(h, True, False, "redraw")          # what comes of it in Sent is no matter here
        self.heads = heads

    @property
    def body(self):
        if not self.writing or not self.url.endswith("#inbox"):
            return super().body
        return [*self.heads, row("subject", "Edit", "Subject", SUBJECT, at=(10, 400, 390, 420)), row("editor", "Edit", "Message body", TEXT, at=(10, 430, 390, 700)), row("send", "Button", "Send", at=(10, 710, 60, 730))]


def heads(seed):
    r, out, y = random.Random(seed), [], 10
    for kind in BOXES:
        if kind != "To" and r.random() < .5:
            continue
        x, line = 40, []
        if r.random() < .7:
            line.append(("Text", kind, "", 10, y, 35))
        for n in range(r.randint(1, 5)):
            name = r.choice(NAMES)
            said = r.choice([f"{name} <p{len(out)}{n}@work.example>", name, f"q{len(out)}{n}@work.example", "+3 more"])
            if x > 250 or r.random() < .3:
                x, y = 40, y + r.choice([20, 26, 60])
            line.append((r.choice(["Text", "Button", "ListItem"]), said, "", x, y, x + 120))
            x += 130
        r.random() < .6 and line.append(("Edit", kind, "", x, y, x + 40))
        r.random() < .3 and line.append(("Button", r.choice(["Cc", "Remove", "Close"]), "", 360, y, 390))
        r.random() < .3 and r.shuffle(line)
        out += line
        y += 30
    return [row(f"h{n}", role, label, value, at=(a, b, c, b + 18)) for n, (role, label, value, a, b, c) in enumerate(out)]


class Cards(unittest.TestCase):
    def send(self, some, during=lambda w: None, look=None):
        from PIL import Image
        self.folder = self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH, ignore_cleanup_errors=True))
        h = host(self.folder)
        w, mail, cards = Draft(h, some), h.addons["mailweb"], []

        def approve(what, item="", **more):
            cards.append((what, item, h.terppilot.picture))
            during(w)
            return True
        h.approve, mail.wait = approve, lambda w, test, *a: test(w.steady())
        photo = Image.linear_gradient("L").resize((800, 900)).convert("RGB")
        with patch.object(mailweb.page, "tabs", w.tabs), patch.object(mailweb.page, "address", lambda hwnd: w.url), patch.object(webheader.system, "picture", look or (lambda h: photo)), patch.object(webheader.system, "rect", lambda h, seen=False: (0, 0, 800, 900)):
            try:
                said = mail.serve(dict(do="mail", act="send"), w)
            except (Trouble, pilot.Stop, sentproof_test.settled.Unsettled) as e:
                said = f"NO: {e}"
        return said, w.count, cards

    def test_plain_rows_always_say_so_and_show_the_picture(self):
        asked = 0
        for seed in range(200):
            with self.subTest(seed=seed):
                said, count, cards = self.send(heads(seed))
                if not cards:                       # nobody with an address: it does not even ask
                    self.assertEqual(count, 0)
                    self.assertIn("cannot read who", said)
                    continue
                asked += 1
                (what, item, (of, picture)), = cards
                self.assertIn("Check all recipients in the open draft", what)
                self.assertIn("could not read all receivers", item)
                self.assertEqual(of, what)
                self.assertTrue(picture.startswith("data:image/jpeg;base64,"))
                self.assertEqual(count, 1)
        self.assertGreater(asked, 120)

    def test_what_changes_over_the_text_while_he_is_asked(self):
        some = lambda: [row("to", "Text", "To", at=(10, 30, 35, 48)), row("bob", "Button", "Bob Marsh <bob@work.example>", at=(50, 30, 200, 48)), row("staff", "Button", "all-staff", at=(210, 30, 300, 48)), row("ada", "Button", "Ada Finch <ada@work.example>", at=(50, 60, 200, 78)),
                        row("box", "Edit", "To", at=(210, 60, 300, 78))]
        for name, change in dict(another=lambda h: h[1].update(label="Eve March <eve@other.example>"), another_group=lambda h: h[2].update(label="all-hands"), one_more=lambda h: h.append(row("new", "Text", "Everyone", at=(50, 90, 200, 108))), one_less=lambda h: h.pop(2),
                                 written=lambda h: h[4].update(value="tom@home.example"), order=lambda h: h.insert(0, h.pop(2)), more=lambda h: h.append(row("new", "Button", "+3", at=(310, 60, 330, 78)))).items():
            with self.subTest(change=name):
                said, count, cards = self.send(some(), lambda w: change(w.heads))
                self.assertEqual((count, len(cards)), (0, 1), said)
                self.assertIn("The draft changed", said)
        for role, label, value in (("Edit", "Saved", "bob@work.example"), ("Button", "Saving", ""), ("Text", "Saved", ""), ("Text", "Draft saved", "bob@work.example"), ("Edit", "Draft saved", ""), ("ListItem", "Draft saved", ""), ("Text", "", "bob@work.example")):
            said, count, cards = self.send(some(), lambda w: w.heads.append(row("new", role, label, value, at=(210, 5, 300, 20))))
            self.assertEqual((count, len(cards)), (0, 1), (role, label, value))          # called like that, and still somebody
        self.assertEqual(self.send(some(), lambda w: w.heads.append(row("s", "Text", "Draft saved", at=(210, 5, 300, 20))))[1], 1)          # that comes and goes by itself

    def test_without_a_picture_nothing_is_sent(self):
        from PIL import Image
        for look in (lambda h: Image.new("RGB", (800, 900), "white"), lambda h: Image.new("RGB", (40, 40))):
            said, count, cards = self.send(heads(3), look=look)
            self.assertEqual((count, cards), (0, []), said)
            self.assertIn("not sent", said)


if __name__ == "__main__":
    unittest.main()
