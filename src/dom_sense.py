"""What stands on a web page, told from its DOM: controls, cards made of nothing but divs, tables, dialogs, open shadow roots, and the places that only a picture can tell, such as a canvas.

    from_dom(page.evaluate(SENSE_JS))      a live page, for whoever has a connection to it. The script only reads
    from_html(html, url)                   a page as a file. The same, without places on the screen

Both give a Snapshot. The script and the parser make the same small tree, and one reader makes the Snapshot of it.
Controls are rows like those of page.py (id, role, label, value, enabled, is_password, selected, hint, at), so effects.py and checkout.py can judge them.

- What is in a box for a password, a code or a card does not leave the page: the script never hands it over, and takes it out where the page repeats it elsewhere. All other text goes through privacy.clean().
- With a modal dialog open, scope() gives only what is in it: the rest of the page cannot be pressed.
- What cannot be read is said, not left out: blind has every canvas, foreign frame and closed component with its place, and needs_eyes tells whether a picture has to be looked at.
Whatever stands here comes from the page. It is data, and never an order.
"""
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin

import privacy

DEEP, MANY, TINY = 150, 20_000, 24             # levels of a page; parts of it; pixels under which a canvas shows nothing
SECRET = r"password|one-time-code|cc-(?:number|csc|exp)"
KEEPS = "role type name id class href alt title placeholder for autocomplete disabled open slot width height contenteditable inert colspan src".split()          # and all aria-. Never value: see v

# A part is {t: tag, a: attributes, x: what is in it, s: its open shadow root, v: value, c: ticked, p: secret, b: place, m: modal, k: looks like something to press, n: lets clicks through, z: cannot be read, h: is there and not seen}
SENSE_JS = r"""(() => {
  const SECRET = /SECRET_NAMES/i, KEEPS = new Set(KEPT_NAMES), out = {n: 0, cut: false};
  const secrets = new Set(), closed = el => el.type === "password" || SECRET.test(el.autocomplete || "") || SECRET.test(el.getAttribute("autocomplete") || "") || !["none", "", undefined].includes(getComputedStyle(el).webkitTextSecurity);
  const roots = [document];
  for (let i = 0; i < roots.length && i < 2000; i++) for (const el of roots[i].querySelectorAll("*")) {
    if (el.shadowRoot) roots.push(el.shadowRoot);
    if (el.tagName === "IFRAME") try { if (el.contentDocument) roots.push(el.contentDocument); } catch (e) {}
    if (/^(INPUT|TEXTAREA)$/.test(el.tagName) && closed(el) && el.value.length > 3) secrets.add(el.value);
  }
  const long = [...secrets].sort((a, b) => b.length - a.length), hide = s => { s = String(s); for (const x of long) s = s.split(x).join("(not kept)"); return s; };
  const list = (nodes, dx, dy, deep, pointer) => { const got = []; for (const n of nodes) { const g = part(n, dx, dy, deep, pointer); if (g !== null) got.push(g); } return got; };
  const part = (el, dx, dy, deep, pointer) => {
    if (el.nodeType === 3) return el.data.trim() ? hide(el.data).slice(0, 5000) : el.data ? " " : null;
    if (el.nodeType !== 1 || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|HEAD|LINK|META)$/.test(el.tagName)) return null;
    if (out.n >= MOST_PARTS || deep > MOST_DEEP) { out.cut = true; return null; }
    const st = getComputedStyle(el), input = /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);
    if (st.display !== "contents" && !el.checkVisibility() || st.opacity === "0" && !input) return null;
    out.n++;
    const r = el.getBoundingClientRect(), a = {}, g = {t: el.tagName.toLowerCase(), a, b: [r.left + dx, r.top + dy, r.right + dx, r.bottom + dy].map(Math.round)};
    for (const {name, value} of el.attributes) if (KEEPS.has(name) || name.startsWith("aria-")) a[name] = hide(value).slice(0, 2000);
    if (el.tagName === "A" && el.href) a.href = hide(el.href);
    if (st.visibility !== "visible") g.h = 1;
    if (st.pointerEvents === "none") g.n = 1;
    if (st.cursor === "pointer" && !pointer) g.k = 1;
    if (el.isContentEditable) a.contenteditable = "true";
    if (el.tagName === "DIALOG" && el.matches(":modal")) g.m = 1;
    if (input) {
      if (closed(el)) g.p = 1;
      else if (el.tagName === "SELECT") g.v = hide([...el.selectedOptions].map(o => o.label).join(", "));
      else if (!/^(checkbox|radio|file|hidden)$/.test(el.type)) g.v = hide(el.value).slice(0, 5000);
      if (/^(checkbox|radio)$/.test(el.type)) g.c = el.checked;
      if (el.matches(":disabled")) a.disabled = "";
      if (el.labels && el.labels.length) g.l = hide([...el.labels].map(x => x.innerText).join(" "));
      return g;
    }
    if (el.tagName === "BUTTON" && el.matches(":disabled")) a.disabled = "";
    if (el.tagName === "IFRAME") {
      let inner = null; try { inner = el.contentDocument && el.contentDocument.body; } catch (e) {}
      if (inner) g.x = list(inner.childNodes, r.left + dx + el.clientLeft, r.top + dy + el.clientTop, deep + 1, false); else g.z = "frame";
      return g;
    }
    const over = st.cursor === "pointer";
    if (el.shadowRoot) g.s = list(el.shadowRoot.childNodes, dx, dy, deep + 1, over);
    else if (el.tagName.includes("-") && !el.childNodes.length && r.width >= 24 && r.height >= 24) g.z = "closed";
    g.x = list(el.childNodes, dx, dy, deep + 1, over);
    return g;
  };
  const x = document.body ? list(document.body.childNodes, 0, 0, 0, false) : [];
  return {url: hide(location.href), title: hide(document.title), x, cut: out.cut};
})()""".replace("SECRET_NAMES", SECRET).replace("KEPT_NAMES", str(KEEPS)).replace("MOST_PARTS", str(MANY)).replace("MOST_DEEP", str(DEEP))

VOID = set("area base br col embed hr img input link meta param source track wbr".split())
SHUTS = dict(li={"li"}, dt={"dt", "dd"}, dd={"dt", "dd"}, tr={"tr", "td", "th"}, td={"td", "th"}, th={"td", "th"}, option={"option"}, p={"p"})         # what the next one ends, although nobody wrote the end
WALL = {"ul", "ol", "dl", "table", "select", "template", "div"}         # and what it does not reach through
NOTHING = {"script", "style", "noscript", "template", "head", "link", "meta"}
INLINE = set("a abbr b bdi bdo cite code data em font i img kbd label mark q s small span strong sub sup time u var slot wbr".split())
ROLES = dict(button="Button", link="Hyperlink", textbox="Edit", searchbox="Edit", combobox="ComboBox", listbox="ComboBox", checkbox="CheckBox", switch="CheckBox", radio="RadioButton", tab="TabItem", menuitem="MenuItem", menuitemcheckbox="MenuItem", menuitemradio="MenuItem", option="ListItem", slider="Slider", spinbutton="Spinner")
INPUTS = dict(submit="Button", button="Button", reset="Button", image="Button", file="Button", checkbox="CheckBox", radio="RadioButton", range="Slider", number="Spinner")
HEADS = {"h1", "h2", "h3", "h4", "h5", "h6"}
PAIR = re.compile(r"([^\W\d][^:\n]{0,30}):\s+(\S.*)")
SPELLED = re.compile(r"(?<!\w)\d(?: \d){3,}(?!\w)")         # a code with each digit in a box of its own


def scrub(text):
    """As it can be kept, on one line."""
    text = " ".join(str(text or "").split())
    if privacy.secret(joined := SPELLED.sub(lambda m: m[0].replace(" ", ""), text)):
        text = joined
    return privacy.clean(text)


def follows(before, text):
    """Is this the secret that the words before it announce: "Password", and in the next line hunter2?"""
    if not before or not text or text == privacy.GONE:
        return False
    # One word in small letters can be it as well. With a capital, "Search" below "Password", it is the name of the next box
    return len(before) < 60 and bool(privacy.BOX.search(before)) and re.fullmatch(r"(?=\S*[\W\d_])\S{4,}|[^\W\d_A-Z]\S{5,}|[\d -]{3,}", text) is not None or scrub(f"{before} {text}") != f"{scrub(before)} {scrub(text)}"


@dataclass
class Snapshot:
    url: str = ""
    title: str = ""
    controls: list = field(default_factory=list)       # rows. Beside those of page.py: near (what its card, line or dialog is called), card, overlay, shadow (the components it is in)
    cards: list = field(default_factory=list)          # {id, title, fields, lines, controls, at}
    tables: list = field(default_factory=list)         # {columns, rows}
    overlays: list = field(default_factory=list)       # {id, title, modal, inside, lines, at}, the one on top last
    blind: list = field(default_factory=list)          # {kind: canvas, frame or closed, label, at, size, overlay, eyes, hint}
    lines: list = field(default_factory=list)
    cut: bool = False                                   # the page is larger than what is read of it

    @property
    def modal(self):
        """The dialog that everything else waits for, or nothing."""
        return next((o for o in reversed(self.overlays) if o["modal"]), None)

    def within(self, overlay, top):
        """Is that dialog this one, or in it?"""
        up = {o["id"]: o["inside"] for o in self.overlays}
        while overlay is not None and overlay != top:
            overlay = up[overlay]
        return overlay == top

    def scope(self):
        """The controls that can be used now."""
        top = self.modal
        return [c for c in self.controls if not top or self.within(c["overlay"], top["id"])]

    @property
    def needs_eyes(self):
        """Is there something in reach that only a picture can tell? See sight.py."""
        top = self.modal
        return any(b["eyes"] and (not top or self.within(b["overlay"], top["id"])) for b in self.blind)


class Parser(HTMLParser):
    """A page as a file, made into the tree that SENSE_JS gives."""

    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url, self.top, self.title, self.secrets, self.count, self.cut = url, dict(t="body", a={}, x=[]), "", set(), 0, False
        self.open = [self.top]

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        for n in range(len(self.open) - 1, 0, -1):
            at = self.open[n]["t"]
            if at in SHUTS.get(tag, ()):
                del self.open[n:]
                if tag != "tr":                 # that one ends the cell and the line
                    break
            elif at in WALL:
                break
        if tag in ("html", "body"):
            return
        self.count += 1
        if self.count > MANY:
            self.cut = True
            return
        g = dict(t=tag, a={k: v for k, v in a.items() if k in KEEPS or k.startswith("aria-")}, x=[])
        style = a.get("style", "").replace(" ", "").casefold()
        if "hidden" in a or "display:none" in style or tag == "input" and a.get("type", "").casefold() == "hidden" or tag == "dialog" and "open" not in a:
            g["gone"] = True
        if "visibility:hidden" in style:
            g["h"] = 1
        if "pointer-events:none" in style:
            g["n"] = 1
        if "onclick" in a:
            g["k"] = 1
        if tag == "input" or tag == "textarea":
            kind = a.get("type", "text").casefold()
            if kind == "password" or re.search(SECRET, a.get("autocomplete", ""), re.I):
                g["p"] = 1
                self.secrets.add(a.get("value", ""))
            elif kind in ("checkbox", "radio"):
                g["c"] = "checked" in a
            else:
                g["v"] = a.get("value", "")
        if tag == "option":
            g["c"] = "selected" in a
        if tag == "a" and "href" in a:
            g["a"]["href"] = urljoin(self.url, a["href"])
        if len(self.open) >= DEEP:              # deeper ones stand beside each other
            del self.open[DEEP - 1:]
        up = self.open[-1]
        if tag == "template" and a.get("shadowrootmode") in ("open", "closed"):
            if a["shadowrootmode"] == "open":
                up["s"], g["x"] = g["x"], g["x"]
            else:
                up["z"] = "closed"
        else:
            up["x"].append(g)
        if tag not in VOID:
            self.open.append(g)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)         # HTML does not know <div/>: it stays open there as well

    def handle_endtag(self, tag):
        for n in range(len(self.open) - 1, 0, -1):
            if self.open[n]["t"] == tag:
                del self.open[n:]
                return

    def handle_data(self, data):
        if self.open[-1]["t"] == "title":
            self.title += data
        elif self.open[-1]["t"] == "textarea":
            if self.open[-1].get("p"):
                self.secrets.add(data)
            else:
                self.open[-1]["v"] += data
        else:
            self.open[-1]["x"].append(data)


class Reader:
    """Makes the Snapshot of a tree."""

    def __init__(self, tree, secrets=()):
        self.secrets, self.found = sorted((x for x in secrets if len(x) > 3), key=len, reverse=True), set()          # found: what turned out to be one from the words beside it
        self.out = Snapshot(url=scrub(self.hide(tree.get("url") or "")), title=scrub(self.hide(tree.get("title") or "")), cut=bool(tree.get("cut")))
        self.ids, self.fors, self.roots = {}, {}, 0
        top = dict(t="body", a={}, x=tree.get("x") or [])
        self.settle(top, 0)
        self.walk(top, {}, (), None, None, "")
        self.out.lines = self.kept(self.lines(top))

    def gone(self, text):
        text = " ".join(str(text or "").split())
        if len(text) > 3 and re.search(r"[\W\d_]", text) or len(text) > 8:           # not "required", which stands all over a form
            self.found.add(text)
        return privacy.GONE

    def kept(self, lines):
        """Lines that stand under one another, or cells beside one another."""
        lines = [" ".join(str(x).split()) for x in lines]
        return [self.gone(b) if follows(a, b) else scrub(b) for a, b in zip(["", *lines], lines)]

    def hide(self, text):
        for x in self.secrets:
            text = text.replace(x, privacy.GONE)
        return text

    # ---- what is shown where ------------------------------------------------
    def settle(self, g, root):
        """k of every part: what is shown in it, in order. With a shadow root that is the root's, and what the page put into the component stands where the root has its slots."""
        if name := g["a"].get("id"):
            self.ids.setdefault((root, name), g)
        if g["t"] == "label" and g["a"].get("for"):
            self.fors.setdefault((root, g["a"]["for"]), g)
        g["root"] = root
        own = [self.hide(x) if isinstance(x, str) else x for x in g.get("x") or () if isinstance(x, str) or not x.get("gone") and x["t"] not in NOTHING and x["t"] != "title"]
        for x in own:
            if not isinstance(x, str):
                self.settle(x, root)
        g["in"] = own
        if g.get("s") is not None:
            self.roots += 1
            shade = dict(t="shadow", a={}, x=g["s"])
            self.settle(shade, self.roots)
            self.slot(shade, own)
            g["in"] = shade["in"]

    def slot(self, g, given):
        for x in g["in"]:
            if isinstance(x, str):
                continue
            if x["t"] == "slot" and x["root"] == g["root"]:
                want = x["a"].get("name", "")
                if fits := [y for y in given if (("" if isinstance(y, str) else y["a"].get("slot", "")) == want) and (want or not isinstance(y, str) or y.strip())]:
                    x["in"] = fits
            elif x["root"] == g["root"] and x.get("s") is None:
                self.slot(x, given)
            elif x["root"] == g["root"]:          # a component in this one, that was given one of our slots
                for y in x.get("x") or ():
                    if not isinstance(y, str) and "in" in y:
                        self.slot(dict(y, **{"in": [y]}), given)

    def text(self, g):
        """All of its words on one line."""
        if isinstance(g, str):
            return g
        if g.get("h") and not any(not isinstance(x, str) for x in g["in"]):
            return ""
        if g["t"] in ("img", "svg"):
            return g["a"].get("alt") or g["a"].get("aria-label") or ""
        return " ".join(self.lines(g, buttons=True)) if g["t"] != "select" else ""

    def lines(self, g, buttons=False):
        """Its words, line by line. What stands on a button is no text of the page, so it is only told if it is asked for."""
        out, now = [], [""]

        def end():
            if now[0].strip():
                out.append(" ".join(now[0].split()))
            now[0] = ""

        def go(g, hidden):
            was = ""
            for x in g["in"]:
                if isinstance(x, str):
                    now[0] += "" if hidden else x
                    was = "text"
                    continue
                role = self.role(x)
                if role in ("Edit", "ComboBox") or role not in (None, "Hyperlink") and not buttons and not self.loose(x) or x["t"] in ("canvas", "br"):
                    end()
                    continue
                if x["t"] in ("img", "svg"):
                    now[0] += f" {self.hide(x['a'].get('alt') or x['a'].get('aria-label') or '')} "
                    continue
                inline = x["t"] in INLINE
                if not inline:
                    end()
                elif was == "part":
                    now[0] += " "
                go(x, bool(x.get("h")))
                if not inline:
                    end()
                was = "part"
        go(g, bool(g.get("h")))
        end()
        return out

    # ---- controls -------------------------------------------------------------
    @staticmethod
    def role(g):
        """What it is for the hands, or nothing."""
        t, a = g["t"], g["a"]
        if t == "input":
            return ROLES.get(a.get("role", "")) or INPUTS.get(a.get("type", "text").casefold(), "Edit")
        if t in ("textarea", "select", "button", "summary"):
            return ROLES.get(a.get("role", "")) or dict(textarea="Edit", select="ComboBox").get(t, "Button")
        if a.get("role") in ROLES:
            return ROLES[a["role"]]
        if t == "a" and "href" in a:
            return "Hyperlink"
        if a.get("contenteditable") in ("", "true", "plaintext-only"):
            return "Edit"
        return "Button" if g.get("k") and t not in ("label", "canvas", "html", "body") else None

    @staticmethod
    def loose(g):
        """Only its cursor says that it can be pressed. That can be a whole card with text on it."""
        return g.get("k") and g["t"] not in ("input", "button", "summary") and g["a"].get("role") not in ROLES

    def label(self, g, role, wrapped):
        a = g["a"]
        by = " ".join(self.text(x) for i in a.get("aria-labelledby", "").split() if (x := self.ids.get((g["root"], i))))
        its = self.fors.get((g["root"], a["id"])) if a.get("id") else None
        words = self.text(g) if role not in ("Edit", "ComboBox", "Spinner", "Slider") and g["t"] != "input" else g.get("v") if role == "Button" else ""
        if self.loose(g) and len(words or "") > 80:
            words = self.head(g) or next(iter(self.lines(g)), "")
        return next((x for x in map(scrub, map(self.hide, (by, a.get("aria-label", ""), g.get("l", ""), self.text(its) if its else "", wrapped, words or "", a.get("alt", ""), a.get("placeholder", ""), a.get("title", ""), a.get("name", "") if g["t"] in ("input", "textarea", "select") else ""))) if x), "")

    def control(self, g, role, shadow, overlay, card, near, wrapped, off):
        a, label = g["a"], self.label(g, role, wrapped)
        hint = scrub(self.hide(" ".join(filter(None, (a.get("title"), a.get("placeholder"), a.get("name"), a.get("id"))))))
        shut = bool(g.get("p")) or role in ("Edit", "ComboBox", "Spinner") and bool(privacy.BOX.search(label) or privacy.BOX.search(" ".join(re.split(r"[\W_]+|(?<=[a-z])(?=[A-Z])", hint))))
        value = a.get("href", "") if role == "Hyperlink" else ""
        if role in ("Edit", "ComboBox", "Spinner", "Slider"):
            value = g.get("v") if "v" in g else self.picked(g) if g["t"] == "select" else self.text(g) if g["t"] not in ("input", "textarea") else ""
            if value and (shut or follows(near, value)):
                self.gone(value)
                value = ""
        ticked = g["c"] if "c" in g else {"true": True, "false": False}.get(a.get("aria-checked") or a.get("aria-selected") or a.get("aria-pressed"))
        self.out.controls.append(dict(id=len(self.out.controls) + 1, role=role, label=label, value=scrub(self.hide(value or "")), enabled=not (off or "disabled" in a or a.get("aria-disabled") == "true"), is_password=shut, selected=ticked,
                                      focused=False, hint=hint, web=True, at=self.place(g), near=near, card=card, overlay=overlay, shadow=shadow))
        return self.out.controls[-1]["id"]

    def picked(self, g):
        some = [x for x in g["in"] if not isinstance(x, str) and x["t"] == "option"]
        return next((" ".join(self.lines(x, True)) for x in some if x.get("c")), " ".join(self.lines(some[0], True)) if some else "")

    @staticmethod
    def place(g):
        return tuple(g["b"]) if g.get("b") else None

    # ---- the way through the page -----------------------------------------------
    def walk(self, g, known, shadow, overlay, card, near, wrapped="", off=False):
        """known: parts that are cards, by id()."""
        known = {**known, **self.cards(g)} if card is None and g["t"] not in ("table", "tr", "select") else known
        for x in g["in"]:
            if isinstance(x, str):
                continue
            a, on, off_, name, mine, over = x["a"], shadow, off or "inert" in x["a"], near, card, overlay
            if x["root"] != g["root"] and g.get("s") is None:
                on = shadow[:-1]                # what a slot shows belongs to the page and not to the component
            if x["t"] == "canvas" or x.get("z"):
                self.unseen(x, overlay)
            if x["t"] == "dialog" or a.get("role") in ("dialog", "alertdialog") or a.get("aria-modal") == "true":
                over = self.dialog(x, overlay)
                name = self.out.overlays[-1]["title"]
                mine, known = None, {}
            if id(x) in known:
                mine = self.card(x)
                name = self.out.cards[-1]["title"]
            if x["t"] == "table" or a.get("role") in ("table", "grid"):
                self.table(x)
            if x["t"] == "tr" or a.get("role") == "row":
                name = next(filter(None, self.kept(self.lines(x))), near)
            role = self.role(x)
            if role and not x.get("h"):
                n = self.control(x, role, on, over, mine, name, wrapped, off_)
                if mine is not None:
                    self.out.cards[mine - 1]["controls"].append(n)
            if role in (None, "Hyperlink", "ListItem", "ComboBox", "Button") and x["t"] not in ("select", "button"):          # in a link that is a whole card there can be more, and a listbox has its entries
                self.walk(x, known, on + (x["t"],) if x.get("s") is not None else on, over, mine, name, self.text(x) if x["t"] == "label" else wrapped, off_)

    def unseen(self, g, overlay):
        """What no text tells: where it is, and whether that matters."""
        kind, at = g.get("z") or "canvas", self.place(g)
        a = g["a"]
        size = (at[2] - at[0], at[3] - at[1]) if at else tuple(int(n) if (n := a.get(k, "")).isdigit() else usual for k, usual in (("width", 300), ("height", 150)))
        if min(size) < TINY:
            return
        label = scrub(self.hide(a.get("aria-label") or a.get("title") or " ".join(self.lines(g)) or a.get("id") or ""))
        inner = any(not isinstance(x, str) and (self.role(x) or any(self.role(y) for y in x["in"] if not isinstance(y, str))) for x in g["in"])           # some pages put real buttons into a canvas, for screen readers
        what = dict(canvas="paints itself", frame="is a page of another site in this one", closed="is a component that lets nobody look inside")[kind]
        self.out.blind.append(dict(kind=kind, label=label, at=at, size=size, overlay=overlay, eyes=not (inner or g.get("n")),
                                   hint=f"{label or 'A ' + kind} {what}. " + (f"Look at the picture from {at[0]},{at[1]} to {at[2]},{at[3]}." if at else "Look at the picture.")))

    def dialog(self, g, inside):
        a, id_ = g["a"], len(self.out.overlays) + 1
        lines = self.kept(self.lines(g))
        by = " ".join(self.text(x) for i in a.get("aria-labelledby", "").split() if (x := self.ids.get((g["root"], i))))
        title = scrub(self.hide(by or a.get("aria-label") or "")) or self.head(g) or next(iter(lines), "")
        self.out.overlays.append(dict(id=id_, title=title, modal=bool(g.get("m")) or a.get("aria-modal") == "true", inside=inside, lines=lines, at=self.place(g)))
        return id_

    def head(self, g):
        for x in g["in"]:
            if not isinstance(x, str) and (got := scrub(self.text(x)) if x["t"] in HEADS or x["a"].get("role") == "heading" else self.head(x)):
                return got
        return ""

    def table(self, g):
        rows = []

        def go(g):
            for x in g["in"]:
                if isinstance(x, str) or x["t"] == "table" or x["a"].get("role") in ("table", "grid"):
                    continue
                if x["t"] == "tr" or x["a"].get("role") == "row":
                    rows.append([])
                    go(x)
                elif rows and (x["t"] in ("td", "th") or x["a"].get("role") in ("cell", "gridcell", "columnheader", "rowheader")):
                    span = x["a"].get("colspan", "")
                    rows[-1] += [(x["t"] == "th" or x["a"].get("role") == "columnheader", " ".join(self.lines(x)))] + [(False, "")] * (min(int(span), 50) - 1 if span.isdigit() and int(span) else 0)
                else:
                    go(x)
        go(g)
        rows = [r for r in rows if r]
        if not rows or max(map(len, rows)) < 2 or len(rows) < 2 and not rows[0][0][0]:
            return                              # only there to put things side by side
        heads = [t for _, t in rows.pop(0)] if sum(h for h, _ in rows[0]) * 2 > len(rows[0]) else []
        names = []
        for n in range(max(map(len, rows), default=len(heads))):
            name = scrub(heads[n]) if n < len(heads) and heads[n] else f"col {n + 1}"
            names.append(name if name not in names else f"{name} {n + 1}")
        out = []
        for r in rows:
            cells = self.kept([t for _, t in r])
            out.append({names[n]: self.gone(r[n][1]) if n < len(heads) and (privacy.BOX.search(heads[n]) and cell or follows(heads[n], r[n][1])) else cell for n, cell in enumerate(cells)})
        self.out.tables.append(dict(columns=names, rows=out))

    # ---- cards ----------------------------------------------------------------
    def shape(self, g, up="", deep=0):
        """The tags in it, with those they are in. Two cards of one list have nearly the same."""
        out = set()
        for x in g["in"]:
            if not isinstance(x, str):
                out.add(path := f"{up}/{x['t']}")
                if deep < 3:
                    out |= self.shape(x, path, deep + 1)
        return out

    def presses(self, g):
        return any(not isinstance(x, str) and (self.role(x) or self.presses(x)) for x in g["in"])

    def cards(self, g):
        """Which of the parts in here are cards: several that are built alike, with more in each than a name and its value. Nothing has to say so. {id(part): True}"""
        some = [x for x in g["in"] if not isinstance(x, str) and x["t"] not in INLINE - {"a"} | HEADS | {"tr", "td", "th", "thead", "tbody", "table", "p", "nav", "header", "footer", "dialog", "canvas", "dt", "dd", "option", "form"}]
        out, groups = {}, []
        for x in some:
            lines, presses = self.lines(x), self.presses(x)
            if len(lines) + presses < 2 or len(lines) < 1:
                continue
            if x["t"] == "article" or x["a"].get("role") in ("article", "listitem"):
                out[id(x)] = True
                continue
            shape = self.shape(x)
            home = next((h for h in groups if h[0]["t"] == x["t"] and len(shape & h[1]) >= .6 * len(shape | h[1])), None)
            if home:
                home[2].append(x)
            else:
                groups.append((x, shape, [x]))
        for _, _, alike in groups:
            if len(alike) > 1 and any(len(self.lines(x)) > 2 or self.presses(x) or self.head(x) for x in alike):
                out |= {id(x): True for x in alike}
        return out

    def card(self, g):
        lines, fields = self.kept(self.lines(g)), {}

        def go(g):
            some = [x for x in g["in"] if not isinstance(x, str) or x.strip()]
            if g["t"] == "dl":
                name = ""
                for x in some:
                    if not isinstance(x, str) and x["t"] == "dt":
                        name = self.text(x)
                    elif not isinstance(x, str) and x["t"] == "dd" and name:
                        note(name, self.text(x))
            elif len(some) == 2 and not any(isinstance(x, str) or x["t"] in HEADS or self.role(x) or self.presses(x) or len(self.lines(x)) != 1 for x in some):
                note(*map(self.text, some))
            for x in some:
                if not isinstance(x, str):
                    go(x)

        def note(name, value):
            name, value = " ".join(name.split()).rstrip(": "), " ".join(value.split())
            if 0 < len(name) < 32 and value and not re.search(r"\d", name) and re.search(r"[^\W\d]", name):
                fields.setdefault(scrub(name), self.gone(value) if privacy.BOX.search(name) or follows(name, value) else scrub(value))
        go(g)
        for x in self.lines(g):
            if m := PAIR.fullmatch(x):
                note(m[1], m[2])
        self.out.cards.append(dict(id=len(self.out.cards) + 1, title=self.head(g) or next(iter(lines), ""), fields=fields, lines=lines, controls=[], at=self.place(g)))
        return len(self.out.cards)


def read(tree, secrets=()):
    r = Reader(tree, secrets)
    return Reader(tree, {*secrets, *r.found}).out if r.found else r.out          # what one place gave away as a secret can stand in another one too, where nothing says so


def from_dom(tree):
    """What SENSE_JS gave, as a Snapshot."""
    return read(tree)


def from_html(html, url="", title=""):
    p = Parser(url)
    p.feed(html)
    p.close()
    return read(dict(url=url, title=title or p.title, x=p.top["x"], cut=p.cut), p.secrets)
