"""Who gets a mail that is written on a page: proven by how the page is built, or shown to him as a picture.

The order of the words on a page proves nobody: a name in a row above can be one more who gets it, or belong to the mail he answers. So the lines over the text are certain only
if the page itself holds the box To, the text and Send in one form, and every single thing in that form is known: an address, the name of a box, the subject, a button of the page.
One thing left over, and the card says that not all could be read and has a picture of that part of the page."""
import base64
import io
import re
from collections import Counter
import page                                 # first: it decides how COM runs in this program
import comtypes
import mailstore
import system
import words
from pc import Trouble

TO = r"to|an|à|a|para|aan|naar|do|till|til"
CC = r"cc|cci|kopia|kopie|dw"
BCC = r"bcc|cco|ccn|udw"
FIELD = re.compile(rf"(?i)(?:(?P<to>{TO})|(?P<cc>{CC})|(?P<bcc>{BCC}))\W*(?:recipients?|field|empfänger|destinatarios?|destinataires?|destinatari)?\W*")          # what a page calls the boxes for those who get it
ABOUT = re.compile(r"(?i)(?:add a )?(?:subject|betreff|asunto|objet|oggetto|assunto|onderwerp)\W*(?:line)?\W*")
BUTTONS = re.compile(r"(?i)(?:add )?(?:cc|bcc)(?: recipients?)?(?:\W*\(?ctrl\W.*)?\W*")
FRAME = re.compile(r"(?i)minimi[sz]e|maximi[sz]e|exit full ?screen|full ?screen(?: \(shift for pop-?out\))?|save (?:&|and) close|pop ?out(?: reply)?")          # over all the rest of the form, never among those who get it
TITLES = re.compile(r"(?i)new message|new mail|neue nachricht|neue e-mail|mensaje nuevo|nouveau message|nova mensagem|nuovo messaggio")
SAVED = re.compile(r"(?i)draft saved(?: at [\d:]+(?: ?[ap]m)?)?|saving(?:\.\.\.|…)|entwurf gespeichert|wird gespeichert(?:\.\.\.|…)")
OWN, TYPED, CHIPS = ("Button", "Hyperlink", "SplitButton", "MenuItem"), ("Edit", "ComboBox", "Document"), ("Button", "ListItem", "Image", "Hyperlink", "SplitButton")
KINDS = page.ROLES | {50008: "List", 50030: "Document"}
MOST = 400                                  # things in such a form. More than that is a page


class Unclear(Exception):
    """Something in the form could be one more who gets it."""


class Thing:
    """One thing of the page with all that is in it."""
    __slots__ = "role", "label", "value", "at", "key", "kids"

    def __init__(self, role, label="", value="", at=(0, 0, 0, 0), key=None, kids=()):
        self.role, self.label, self.value, self.at, self.key, self.kids = role, label, value, at, key, kids

    def all(self):
        yield self
        for x in self.kids:
            yield from x.all()


shown = lambda text: " ".join(words.shown(str(text or "")).split())
bits = lambda text: Counter(re.findall(r"[\w.+@'’-]+", text.casefold()))


def saved(role, label, value=""):
    """Does the page only say that it keeps the draft? That comes and goes by itself. Only as plain words: a box, a button or a chip that is called so can be somebody."""
    return role in ("Text", "StatusBar") and not shown(value) and bool(SAVED.fullmatch(shown(label)))


def people(text):
    """Everybody in this text, each with an address: [(name, address)]. Anything besides them that is not a comma makes it unclear."""
    if re.search(r"\.\.\.|…", text):
        raise Unclear(text)                 # it was cut off
    out, rest, at = [], [], 0
    for m in mailstore.PEOPLE.finditer(text):
        name, mail = re.sub(rf"(?i)^(?:{TO}|{CC}|{BCC}) ?: ?", "", m[1].strip(" ,;")), m[2]
        if len(name.split()) > 5 or m.end(1) == m.start(2) and m[1].strip(" ,;") and not m[1][-1].isspace():
            raise Unclear(text)             # more than a name, or half of an address was taken for one
        rest.append(text[at:m.start()])
        at = m.end()
        out.append((name, mail))
    if re.sub(r"[\s,;:|<>()\"']+", "", "".join(rest) + text[at:]):
        raise Unclear(text)
    return out


def proven(form, editor, send, around=()):
    """Everybody who gets it, as [(name, address)], or None if anything here is not known for what it is.
    form: the part of the page that holds the box To, the text and Send; editor and send: the keys of the text and of its button; around: (role, label, value) of what stands close over that form or among its lines and are not in it."""
    who, names, order, seen = [], Counter(), [], dict(text=False, about=False)
    text = next((x for x in form.all() if x.key == editor), None)
    if not text or any(value or not (role in OWN and BUTTONS.fullmatch(label)) for role, label, value in around):
        return None

    def read(x, said):
        """What this thing says is known for what it is. Gives the words that things inside it may say again."""
        if x.role not in TYPED and x.role not in ("ListItem", "Image", "Hyperlink") and (m := FIELD.fullmatch(said)):
            order.append((m.lastgroup, x.role in OWN))
            return {said, m[m.lastgroup]}
        elif x.role in OWN and BUTTONS.fullmatch(said):
            names[said] += 1
            if names[said] > 1:
                raise Unclear(said)
            return {said, *re.findall(r"(?i)\b(?:cc|bcc)\b", said)}
        elif x.key == send or not who and not order and (x.role == "Text" and TITLES.fullmatch(said) or x.role in OWN and FRAME.fullmatch(said)):
            return {said}
        return those(said)

    def those(said):
        who.extend(some := people(said))
        return {said, *(f(p) for p in some for f in (lambda p: p[0], lambda p: p[1], lambda p: f"{p[0]} <{p[1]}>", lambda p: f"{p[0]} ({p[1]})"))}

    def walk(x, left, may):
        """left: the words of the thing around this one that nothing in it has said yet, may: the pieces of it that can be said again. The name inside a chip is that of the chip, half of that name is somebody else."""
        if x is text:
            seen["text"] = True
            return
        label, value = shown(x.label), shown(x.value)
        if seen["text"] and x.at[3] <= x.at[1] or seen["text"] and x.at[1] >= text.at[1]:          # under the text stand the buttons to write with and the files. Nobody who gets it, unless it looks like that
            if x.role in TYPED or FIELD.fullmatch(label) or "@" in label + value or re.search(r"\+ ?\d", label):
                raise Unclear(label)
            for k in x.kids:
                walk(k, Counter(), ())
            return
        if x.role not in TYPED and value and value != label:
            raise Unclear(value)            # it says one thing and holds another
        if x.role in TYPED:
            if ABOUT.fullmatch(label):
                if seen["about"]:
                    raise Unclear(label)
                seen["about"] = True
                return
            if not (m := FIELD.fullmatch(label)):
                raise Unclear(label)
            order.append((m.lastgroup, None))
            value = "" if value == label else value          # an empty one says its name
            left, may = bits(value), those(value)
        elif x is form:
            left, may = Counter(), ()       # what the page calls all of it
        elif not label:
            if x.role in CHIPS and not any(shown(k.label) for k in x.all()):
                raise Unclear(x.role)       # somebody without a name
        elif label in may and not bits(label) - left:
            left -= bits(label)
            left, may = bits(label), {label}
        else:
            left, may = bits(label), read(x, label)
        for k in x.kids:
            walk(k, left, may)

    try:
        walk(form, Counter(), ())
    except Unclear:
        return None
    boxes = {kind for kind, own in order if own is None}
    missing = Counter(kind for kind in ("cc", "bcc") if kind not in boxes)
    offered = Counter(kind for kind, own in order if own and kind not in boxes)
    for n, (kind, own) in enumerate(order):         # a group can be called "Cc" as well: such a word is only that of a box if its box comes next, or if it is one of the buttons for those that are not there yet
        if own is not None and kind in boxes and next((x for x in order[n + 1:] if x[1] is not True or x[0] == kind), None) != (kind, None) or own is False and kind not in boxes:
            return None
    return list(dict.fromkeys(who)) if seen["text"] and "to" in boxes and who and offered in (Counter(), missing) else None


def key(el):
    return tuple(el.GetRuntimeId() or ())


def thing(el, room):
    """This element with everything in it, out of what came with it. room: how many more there may be."""
    get = el.GetCachedPropertyValue
    r, kids, out = el.CachedBoundingRectangle, el.GetCachedChildren(), []
    for i in range(kids.Length if kids else 0):
        room[0] -= 1
        if room[0] < 0:
            raise ValueError("a whole page")
        out.append(thing(kids.GetElement(i), room))
    return Thing(KINDS.get(el.CachedControlType, "Other"), el.CachedName or "", "" if get(page.PASSWORD) else str(get(page.VALUE) or ""), (r.left, r.top, r.right, r.bottom), tuple(get(page.RUNTIME) or ()), out)


def form_of(rows):
    """(the smallest part of the page that holds all of these rows, what that part is in itself), or (None, ()). Asked of the page itself, also for what is scrolled out of view."""
    if not all(r.get("el") for r in rows):          # rows of a page that tells no more than those
        return None, ()
    try:
        walk, chains = page.client().RawViewWalker, []
        for r in rows:
            chain, el = [], r["el"]
            while el and len(chain) < 40:
                chain.insert(0, (key(el), el))
                el = walk.GetParentElement(el)
            chains.append(chain)
        both, over = None, []
        for level in zip(*chains):
            if len({k for k, _ in level}) > 1:
                break
            over.append(level[0][0])
            both = level[0][1]
        if not both:
            return None, ()
        ask = page.client().raw.Clone()
        ask.TreeScope = 7
        return thing(both.BuildUpdatedCache(ask), [MOST]), over
    except (comtypes.COMError, ValueError, AttributeError):       # a page that is drawn anew, or a form that is the whole page
        return None, ()


def under(window, r):
    """Does the form lie over this one, as Gmail's lies over the list of mails? Then nobody sees it, and it is no part of the draft."""
    a = r["at"]
    try:
        return window.lands(a, (a[0] + a[2]) // 2, (a[1] + a[3]) // 2) is not True
    except (comtypes.COMError, AttributeError, OSError):
        return False


def beside(r, rows, form, down):
    """Does it stand in a list of mails left or right of the form? Such a list has rows of one edge, and goes on lower down than the text of the draft begins. Nobody who gets it stands there."""
    a = r["at"]
    if a[2] > form[0] and a[0] < form[2]:
        return False
    some = [x["at"] for x in rows if x["role"] in ("ListItem", "DataItem") and (x["at"][2] <= form[0] or x["at"][0] >= form[2]) and x["at"][0] <= a[0] and x["at"][2] >= a[2]]
    return any(len(same := [x for x in some if x[0] == left]) > 2 and max(x[1] for x in same) >= down for left in {x[0] for x in some})


class Header:
    """The part over the text as it is now. who: everybody who gets it, if that is proven; state: all that stands there, to be compared right before Send; box: where that is on the screen."""
    def __init__(self, who, state, box):
        self.who, self.state, self.box = who, state, box


def look(window, editor, send, files=()):
    """files: names of files that TerpPilot puts into this draft itself. They may come to stand there."""
    rows, mine = [r for r in window.body if r["web"]], editor["at"]
    n = next(i for i, r in enumerate(rows) if r["id"] == editor["id"])
    wide = [r["at"] for r in rows[:n] if r["at"][0] < mine[2] and r["at"][2] > mine[0] and r["at"][2] - r["at"][0] < 1.5 * (mine[2] - mine[0])]
    box = (min([mine[0] - 120, *(a[0] for a in wide)]), min([mine[1], *(r["at"][1] for r in rows if r["at"][3] > r["at"][1])]), max([mine[2] + 60, *(a[2] for a in wide)]), min(mine[3], mine[1] + 40))
    touches = lambda a: a[0] < box[2] and a[2] > box[0] and a[1] < mine[1] and a[3] > box[1]
    said = lambda r: (r["role"], shown(r["label"]), shown(r["value"]))
    keeps = lambda x: any(x[1:]) and not saved(*x) and not any(f in x[1] for f in files)
    boxes = [r for r in rows if r["role"] in TYPED and FIELD.fullmatch(shown(r["label"])) and r["at"][1] < mine[1] and touches(r["at"])]
    form, over = form_of([editor, send, *boxes]) if send and boxes else (None, ())
    if form:
        own, keys = key(editor["el"]), {x.key for x in form.all()} | {*over}
        lines = [x.at for x in form.all() if x.at[3] > x.at[1] and x.at[1] < mine[1]]
        top = min(a[1] for a in lines)
        near = [r for r in rows if not beside(r, rows, form.at, mine[1]) and r["id"] != editor["id"] and tuple(r["el"].GetCachedPropertyValue(page.RUNTIME) or ()) not in keys and touches(r["at"]) and r["at"][3] > top - 40 and any(said(r)[1:])]
        near = [r for r in near if len(near) > 12 or not under(window, r)]          # each one takes a moment. With that many he sees the picture
        who = proven(form, own, key(send["el"]), [said(r) for r in near])
        if who:
            state, over = [], True
            for x in form.all():
                over &= x.key != own
                if over or x.at[3] > x.at[1] and x.at[1] < mine[1]:
                    state.append((x.role, shown(x.label), shown(x.value)))
            return Header(who, [x for x in [*state, *map(said, near)] if keeps(x)], box)
    return Header(None, [x for x in (said(r) for r in rows if r["id"] != editor["id"] and touches(r["at"])) if keeps(x)], box)


def picture(window, box):
    """That part of the page as he would see it, for the card alone: it is written nowhere."""
    h = window.at["window_id"]
    im, at = system.picture(h), system.rect(h, True)
    x, y, x2, y2 = max(0, box[0] - at[0]), max(0, box[1] - at[1]), min(im.width, box[2] - at[0]), min(im.height, box[3] - at[1])
    if x2 - x < 80 or y2 - y < 20:
        raise Trouble("I could not read who gets this mail, and cannot show you that part of the page. It was not sent")
    im = im.crop((x, y, x2, y2))
    if max(b - a for a, b in im.getextrema()) < 24:
        raise Trouble("I could not read who gets this mail, and the picture of that part is empty. It was not sent")
    if im.width > 1100:
        im = im.resize((1100, round(im.height * 1100 / im.width)))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
