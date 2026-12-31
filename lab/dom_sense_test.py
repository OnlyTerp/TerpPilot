"""Reading a page from its DOM: cards of nothing but divs, open shadow roots, dialogs, tables, canvases, and that no secret comes along.

    python lab/dom_sense_test.py            pages as text, and the same on a live page in a Chrome without a window, where there is one
    python lab/dom_sense_test.py files      only the pages as text
"""
from here import LAB, ROOT
import json, sys, time
from dataclasses import asdict
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dom_sense, effects, privacy
from dom_sense import SENSE_JS, from_dom, from_html
bad, count = [], [0]


def check(what, ok, more=""):
    count[0] += 1; print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:700], flush=True)
    bad.append(what) if not ok else None


def named(some, label): return next((x for x in some if x.get("label", x.get("title")) == label), None)
def labels(rows): return [r["label"] for r in rows]


SHOP = """<title>Shop</title><div class="flex"><div class="css-1x9">Free delivery this week</div>
<div class="css-9ab p-4"><div><span>Blue mug</span></div><div class="flex"><span>Price</span><span>$5.00</span></div><div class="flex"><span>In stock</span><span>12</span></div><button>Add to cart</button></div>
<div class="css-77z p-2 bg-white"><div><span>Red mug</span></div><div class="flex"><span>Price</span><span>$7.50</span></div><div class="flex"><span>In stock</span><span>0</span></div><em>Sold out</em><button disabled>Add to cart</button></div>
<div class="css-k"><div><span>Tall mug</span></div><div>Price: $9.00</div><div class="flex"><span>In stock</span><span>3</span></div><button>Add to cart</button></div></div>
<div><div><span>Subtotal</span><span>$5.00</span></div><div><span>Total</span><span>$8.00</span></div></div>"""


def cards():
    s = from_html(SHOP, "https://shop.test/")
    check("three cards that no word calls cards", [c["title"] for c in s.cards] == ["Blue mug", "Red mug", "Tall mug"], s.cards)
    check("what stands in them, by name", [c["fields"] for c in s.cards] == [{"Price": "$5.00", "In stock": "12"}, {"Price": "$7.50", "In stock": "0"}, {"Price": "$9.00", "In stock": "3"}], [c["fields"] for c in s.cards])
    check("three buttons of one name, each with its card", [(c["label"], c["near"], c["enabled"]) for c in s.controls] == [("Add to cart", "Blue mug", True), ("Add to cart", "Red mug", False), ("Add to cart", "Tall mug", True)] and [c["controls"] for c in s.cards] == [[1], [2], [3]], s.controls)
    check("the sums below are no cards, and stand in the text", "Total $8.00" in s.lines and "Free delivery this week" in s.lines, s.lines); check("no tables", not s.tables)
    s = from_html("<header><div>Logo</div><nav><a href=/a>Home</a><a href=/b>Shop</a></nav></header><div><h1>About us</h1><p>We make mugs.</p><p>Since 1990.</p></div><div><form><input name=q><button>Go</button></form></div>")
    check("the parts of an ordinary page are no cards", not s.cards, s.cards)
    s = from_html("<ul><li><h3>Mail one</h3><p>Ada</p><li><h3>Mail two</h3><p>Bob</p></ul><article><h2>One story</h2><p>Text</p><a href=/more>More</a></article>"); check("lists whose ends nobody wrote, and an article alone", [c["title"] for c in s.cards] == ["Mail one", "Mail two", "One story"], s.cards)
    s = from_html('<div><a href="/1"><h3>Flat in Bonn</h3><p>900 a month</p></a><a href="/2"><h3>Flat in Kiel</h3><p>700 a month</p></a></div>', "https://x.test/"); check("a card that is one link", [(c["title"], c["controls"]) for c in s.cards] == [("Flat in Bonn", [1]), ("Flat in Kiel", [2])] and s.controls[1]["value"] == "https://x.test/2", s)
    s = from_html("<dl><div><dt>Owner</dt><dd>Ada</dd></div></dl><article><h3>Order</h3><dl><dt>Ships</dt><dd>Friday</dd><dt>To</dt><dd>Bonn</dd></dl></article>"); check("a list of terms", s.cards[0]["fields"] == {"Ships": "Friday", "To": "Bonn"}, s.cards)


def shadow():
    page = """<x-panel><template shadowrootmode="open"><h2><slot name="head">nothing</slot></h2><button aria-label="Save">s</button><x-inner><template shadowrootmode="open"><label>Your name <input name="who" value="Ada"></label><button>Deep</button></template></x-inner><slot></slot></template>
    <b slot="head">Settings</b><button>Light</button><i slot="nowhere">Never shown</i></x-panel><button>Outside</button><x-shut><template shadowrootmode="closed"><button>Inside a closed one</button></template></x-shut>"""
    s = from_html(page)
    check("controls in open shadow roots, also in one inside another, in the order they are shown", [(c["label"], c["shadow"]) for c in s.controls] == [("Save", ("x-panel",)), ("Your name", ("x-panel", "x-inner")), ("Deep", ("x-panel", "x-inner")), ("Light", ()), ("Outside", ())], s.controls)
    check("what the page gave stands in its slot, and what has none is not shown", "Settings" in s.lines and "Never shown" not in str(asdict(s)) and "nothing" not in s.lines, s.lines)
    check("a closed one is not read, and that is said", "Inside a closed one" not in str(asdict(s)) and [b["kind"] for b in s.blind] == ["closed"] and s.needs_eyes, s.blind)
    s = from_html("<x-t><template shadowrootmode=open><slot>Usual</slot></template></x-t>"); check("an empty slot shows what it has itself", s.lines == ["Usual"], s.lines)


def dialogs():
    page = """<button>Behind</button><canvas id="map" width="400" height="300"></canvas><div role="dialog" aria-modal="true" aria-labelledby="t"><h2 id="t">Delete the board?</h2><p>All 14 cards go with it.</p><button>Keep</button><button>Delete</button>%s</div><dialog><button>Not open</button></dialog>"""
    s = from_html(page % "")
    check("with a modal dialog open only what is in it can be used", labels(s.scope()) == ["Keep", "Delete"] and labels(s.controls) == ["Behind", "Keep", "Delete"], (labels(s.scope()), labels(s.controls)))
    check("what it is called and says", s.modal["title"] == "Delete the board?" and "All 14 cards go with it." in s.modal["lines"], s.overlays); check("a canvas behind it does not matter now", not s.needs_eyes and s.blind)
    s = from_html(page % '<div role="alertdialog" aria-modal="true" aria-label="Really?"><button>Yes</button></div>'); check("one over the other: the one on top", s.modal["title"] == "Really?" and labels(s.scope()) == ["Yes"], s.overlays)
    s = from_html(page % '<div role="dialog" aria-label="Hint"><button>Got it</button></div>'); check("a small one in it that stops nobody", s.modal["title"] == "Delete the board?" and labels(s.scope()) == ["Keep", "Delete", "Got it"], labels(s.scope()))
    s = from_html('<button>Page</button><dialog open><p>Hello</p><button>Close</button></dialog>'); check("one that is not modal leaves the page in reach", s.modal is None and s.overlays and labels(s.scope()) == ["Page", "Close"], s.overlays)
    s = from_html('<div role="dialog" aria-modal="true" style="display: none"><button>Old</button></div><button>Page</button>'); check("one that is hidden is not there", not s.overlays and labels(s.scope()) == ["Page"], s.overlays)


def tables():
    s = from_html("<table><thead><tr><th>Order<th>Buyer<th>Total<tbody><tr><td>#1042<td>Ada<td>$18.00<td><button>Refund</button><tr><td>#1043<td>Bob<td>$7.00<td><button>Refund</button></table>")
    check("rows by the names of their columns", [{k: r[k] for k in ("Order", "Buyer", "Total")} for r in s.tables[0]["rows"]] == [dict(Order="#1042", Buyer="Ada", Total="$18.00"), dict(Order="#1043", Buyer="Bob", Total="$7.00")], s.tables); check("each button with its row", [c["near"] for c in s.controls] == ["#1042", "#1043"], s.controls)
    s = from_html('<div role="grid"><div role="row"><div role="columnheader">Name</div><div role="columnheader">Name</div></div><div role="row"><div role="gridcell">Ada</div><div role="gridcell">Lovelace</div></div></div>'); check("one of divs, with two columns of one name", s.tables == [dict(columns=["Name", "Name 2"], rows=[{"Name": "Ada", "Name 2": "Lovelace"}])], s.tables)
    s = from_html("<table><tr><td><table><tr><th>A<th>B<tr><td>1<td>2</table></td></tr></table>"); check("one that only holds another one", s.tables == [dict(columns=["A", "B"], rows=[{"A": "1", "B": "2"}])], s.tables)


def canvases():
    s = from_html('<canvas aria-label="Sales chart" width="640" height="320"></canvas>'); b = s.blind[0]
    check("a canvas: how large, and that a picture is needed", s.needs_eyes and (b["kind"], b["label"], b["size"], b["at"]) == ("canvas", "Sales chart", (640, 320), None) and "picture" in b["hint"], b)
    check("none, and none is needed", not from_html("<p>Text</p><img alt=Cat src=c.png>").needs_eyes)
    check("one of a pixel is no picture", not from_html("<canvas width=1 height=1></canvas>").blind); check("confetti over the page", not from_html('<canvas style="pointer-events: none"></canvas>').needs_eyes)
    s = from_html("<canvas><button>Bar 1</button></canvas>"); check("one that has real buttons in it", labels(s.controls) == ["Bar 1"] and not s.needs_eyes, s)


# Each of these must be in no part of what comes out. The keys are put together here, so that nobody takes this file for a leak
KEY = "sk-" + "a1B2c3D4e5F6g7H8i9J0"
SECRETS = {
    "in a password box": ('<label>Password <input type="password" value="hunter2horse"></label>', "hunter2horse"), "shown as plain text": ('<input type="text" autocomplete="current-password" value="correcthorse">', "correcthorse"),
    "a box that only its label gives away": ('<label for=p>Passwort</label><input id=p value="geheimnis">', "geheimnis"), "or its name": ('<input name="user_pin" value="8841">', "8841"), "in camel case": ('<input id="cardNumber" value="5555-0000-11">', "5555-0000-11"), "a password that the page repeats": ('<input type=password value="s3cretpw"><p>You typed s3cretpw</p><a href="/x?p=s3cretpw">x</a><button title="s3cretpw">Go</button>', "s3cretpw"),
    "a code in a box": ('<input autocomplete="one-time-code" value="482913">', "482913"), "a code in the text": ("<p>Your code is <b>482913</b></p>", "482913"), "a code below its words": ("<div>Your verification code</div><div>482913</div>", "482913"), "one digit in each box": ("<p>Your code is <span>4</span><span>8</span><span>2</span><span>9</span><span>1</span><span>3</span></p>", "4 8 2 9 1 3"),
    "a card number": ("<p>Card 4111 1111 1111 1111</p>", "4111 1111"), "the CVV box": ('<input placeholder="CVV" value="739">', "739"), "a key in a cell": (f"<table><tr><th>Name<th>API key<tr><td>Main<td>{KEY}</table>", KEY[3:]), "a password in a cell": ("<table><tr><th>User<th>Password<tr><td>Ada<td>tr0ubador</table>", "tr0ubador"), "a table of two columns": ("<table><tr><td>User<td>Ada<tr><td>Password<td>tr0ubador</table>", "tr0ubador"),
    "on a card": ("<article><h3>Wifi</h3><div><span>Network</span><span>Home</span></div><div><span>Password</span><span>tr0ubador</span></div></article><p>tr0ubador</p>", "tr0ubador"), "in a dialog": ('<div role=dialog aria-modal=true><h2>Recovery code</h2><p>ABCD-1234-EFGH</p></div>', "ABCD-1234"), "in an address": ('<a href="/in?token=abcdef123456">Sign in</a>', "abcdef123456"), "in a shadow root": ('<x-a><template shadowrootmode=open><input type=password value="hunter2horse"><p>hunter2horse</p></template></x-a>', "hunter2horse"),
    "in what can be edited": (f"<div contenteditable>{KEY}</div>", KEY[3:]), "in a hidden field": ('<input type=hidden name=csrf value="tok12345678">', "tok12345678"), "in the name of a button": (f'<button aria-label="Copy {KEY}">c</button>', KEY[3:]), "under a canvas": (f'<canvas aria-label="{KEY}"></canvas>', KEY[3:]), "in a textarea": ('<textarea name=secret autocomplete=new-password>longpassphrase</textarea>', "longpassphrase")}


def secrets():
    for what, (page, secret) in SECRETS.items():
        out = json.dumps(asdict(from_html(f"<p>Hello Ada</p>{page}")), ensure_ascii=False); check(f"stays there: {what}", secret not in out and secret.replace(" ", "") not in out and "Hello Ada" in out, out)
    s = from_html(f"<title>{KEY}</title>", f"https://x.test/?token={KEY}"); check("also in the title and the address", KEY[3:] not in s.title + s.url, s)
    s = from_html('<label>Password <input type=password value=x1234></label><label>Search <input name=q value="blue mugs"></label>'); check("the box itself is there, and other boxes keep their text", [(c["label"], c["value"], c["is_password"]) for c in s.controls] == [("Password", "", True), ("Search", "blue mugs", False)], s.controls)
    s = from_html("<form><label>Email</label><input name=mail><label>Password</label><input type=password><label>Remember</label><input type=checkbox><p>Password</p><p>required</p><button>Sign in</button></form><p>Email is required</p>"); check("a form to sign in stays readable", {"Email", "Password", "Remember", "Email is required"} <= set(s.lines), s.lines)
    s = from_html("<p>Order 482913 of 90210 Springfield, call 555-0134</p><table><tr><th>Item<th>Units<tr><td>Mugs<td>1200</table>"); check("ordinary numbers stay", "482913" in s.lines[0] and s.tables[0]["rows"][0]["Units"] == "1200", s)
    real = privacy.clean, privacy.BOX, dom_sense.follows          # the same pages without the rules: so that the checks above see the rules
    try:
        privacy.clean, dom_sense.follows, privacy.BOX = (lambda x: x), (lambda a, b: False), dom_sense.re.compile("(?!)")
        leaks = [what for what, (page, secret) in SECRETS.items() if secret in json.dumps(asdict(from_html(page)), ensure_ascii=False)]
    finally: privacy.clean, privacy.BOX, dom_sense.follows = real
    check(f"without the rules {len(leaks)} of them do leak", {"a code in the text", "a password in a cell", "the CVV box", "in the name of a button"} <= set(leaks), leaks)


def odd():
    for page in ("", "<", "</div></p>", "<div" * 50, "<table><tr>", "<table></table>", "<select></select>", "<label for=x>L", '<div aria-labelledby="a a" id="a" role=button>', '<td colspan="99999999">x', "<x-a><template shadowrootmode=open><slot><slot></slot></slot></template><slot></slot></x-a>", '<dialog open><dialog open>', "\x00<p>\ud7ff"):
        try: from_html(page); ok = True
        except Exception as e: ok = repr(e)
        check(f"odd: {page[:40]!r}", ok is True, ok)
    began = time.perf_counter(); s = from_html("<div>" * 5000 + "<button>Deep down</button>"); check("5000 levels", labels(s.controls) == ["Deep down"] and time.perf_counter() - began < 10, time.perf_counter() - began)
    began = time.perf_counter(); s = from_html("<div>" + "<div><h3>Mug</h3><p>$5</p><button>Add</button></div>" * 400 + "</div>"); took = time.perf_counter() - began; check(f"400 cards in {1000 * took:.0f} ms", len(s.cards) == 400 and took < 5, (len(s.cards), took))
    s = from_html("<p>x</p>" * (dom_sense.MANY + 5)); check("a page that is too large says so", s.cut)
    r = named(from_html('<button name="btn-buy">Pay now</button>').controls, "Pay now"); check("a control fits the rules that judge a press", effects.effect(r["label"]) == "buy" and {"role", "label", "value", "enabled", "is_password", "selected", "hint", "at"} <= r.keys(), r)
    s = from_html("<label>Size <select><option>S<option selected>M</select></label><label><input type=checkbox checked> Gift</label><button aria-disabled=true>Buy</button><div inert><button>Off</button></div><div role=tab aria-selected=true>One</div>"); check("what is chosen, ticked and off", [(c["role"], c["label"], c["value"], c["selected"], c["enabled"]) for c in s.controls] == [("ComboBox", "Size", "M", None, True), ("CheckBox", "Gift", "", True, True), ("Button", "Buy", "", None, False), ("Button", "Off", "", None, False), ("TabItem", "One", "", True, True)], s.controls)


LIVE = """<!doctype html><title>Live</title><style>*{margin:0} .c{border:1px solid;cursor:pointer} canvas{position:absolute;left:200px;top:300px}</style>
<div id=list></div><x-live></x-live><x-shut style="display:block;width:80px;height:40px"></x-shut><canvas id=board width=320 height=160></canvas>
<button id=b style="position:absolute;left:10px;top:500px;width:100px;height:30px">Place</button><button style="visibility:hidden">Hidden</button><button style="display:none">None</button><p style="opacity:0">Trick</p>
<input id=pw type=password><p id=echo></p><input id=own value=before><iframe id=f style="position:absolute;left:400px;top:0;border:0" srcdoc="<button style='position:absolute;left:5px;top:6px;width:50px;height:20px'>Framed</button>"></iframe>
<dialog id=d><h2>Sure?</h2><button>Yes</button></dialog>
<script>for (const n of ['Ada','Bob']) { const e = document.createElement('div'); e.className = 'c'; e.innerHTML = `<div>${n}</div><div><span>Open</span><span>4</span></div><button>Reply</button>`; list.append(e); }
customElements.define('x-live', class extends HTMLElement { connectedCallback() { this.attachShadow({mode: 'open'}).innerHTML = '<button>In the root</button>'; } });
customElements.define('x-shut', class extends HTMLElement { connectedCallback() { this.attachShadow({mode: 'closed'}).innerHTML = '<button>Shut in</button>'; } });
board.getContext('2d').fillRect(9, 9, 50, 50); pw.value = 'hunter2horse'; echo.textContent = 'typed: hunter2horse'; own.value = 'after';</script>"""


def live():
    """The script on a page that builds itself: what no file has."""
    from playwright.sync_api import Error, sync_playwright
    with sync_playwright() as play:
        for how in (dict(channel="chrome"), dict(channel="msedge"), {}):
            try: b = play.chromium.launch(headless=True, **how); break
            except Error: b = None
        if not b: return print("LOOK  no Chrome or Edge here, so the live page was left out")
        g = b.new_page(viewport=dict(width=1000, height=700)); g.set_content(LIVE); g.frame_locator("#f").locator("button").wait_for()
        before = g.content(); raw = g.evaluate(SENSE_JS); s = from_dom(raw)
        check("live: the password does not even leave the page", "hunter2horse" not in json.dumps(raw) and named(s.controls, "") is not None and any("(not kept)" in x for x in s.lines), s.lines)
        check("live: the script changes nothing", g.content() == before)
        check("live: cards that a script made", [(c["title"], c["fields"]) for c in s.cards] == [("Ada", {"Open": "4"}), ("Bob", {"Open": "4"})], s.cards); check("live: in a shadow root that a script opened", named(s.controls, "In the root")["shadow"] == ("x-live",), s.controls)
        check("live: a closed one has a place and no words", "Shut in" not in json.dumps(raw) and [b["kind"] for b in s.blind if b["kind"] == "closed"] == ["closed"], s.blind)
        c = next(x for x in s.blind if x["kind"] == "canvas"); check("live: where the canvas is", c["at"] == (200, 300, 520, 460) and c["size"] == (320, 160) and "200,300" in c["hint"] and s.needs_eyes, c)
        check("live: where a button is, also in a frame", named(s.controls, "Place")["at"] == (10, 500, 110, 530) and named(s.controls, "Framed")["at"] == (405, 6, 455, 26), s.controls)
        check("live: what nobody sees is not there", not {"Hidden", "None"} & set(labels(s.controls)) and "Trick" not in s.lines, s.controls); check("live: what stands in a box now, not what the file had", any(c["value"] == "after" for c in s.controls) and "before" not in json.dumps(raw))
        g.evaluate("d.showModal()"); s = from_dom(g.evaluate(SENSE_JS)); check("live: showModal() alone makes it modal", s.modal and s.modal["title"] == "Sure?" and labels(s.scope()) == ["Yes"] and not s.needs_eyes, (s.overlays, labels(s.scope())))
        g.evaluate("d.close(); d.show()"); s = from_dom(g.evaluate(SENSE_JS)); check("live: show() does not", s.modal is None and "Place" in labels(s.scope()), s.overlays); b.close()


if __name__ == "__main__":
    for part in (cards, shadow, dialogs, tables, canvases, secrets, odd): part()
    if "files" not in sys.argv: live()
    print(f"{count[0] - len(bad)} of {count[0]} passed" + (f". Wrong: {bad}" if bad else "")); sys.exit(bool(bad))
