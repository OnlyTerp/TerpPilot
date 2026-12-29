"""The ten jobs of lab/crew_arena.py: what the owner says, which windows are open, what must be true afterwards, and how somebody who knows the way would do it.

windows   the programs, see desk.py. Every value in them comes from the seed, and every value that has to be written somewhere belongs to one place only: found in another place, it is a mistake
goal      what he says, once
parts     independent pieces of it. where: the windows a piece may touch; needs: pieces that must be finished before; moves: the way, in TerpPilot's own short steps, for the scripted model
want      per program: "records", what the final records are, and "effects", what has to happen exactly once. Everything else there is a fault
"""
import random

FIRST = "Ada Noor Tom Lena Kim Ravi Marta Jonas Edda Milan Ines Otto Yara Felix Greta Hugo Iris Pavel Rosa Sven Tilda Umar Vera Wim Alba Bruno Cleo Dario Elsa Finn Gita Henk Ilse Juno Kaspar Lotte Mira Nils Olga Piet".split()
LAST = "Haddad Becker Fischer Osei Nowak Lindqvist Marsh Ferreira Kovac Adler Brandt Castell Dorn Ekholm Falk Granger Hollis Ivers Jansen Keller Lorenz Maddox Norling Oakes Prinz Quist Rasmus Salo Teller Ulrich Vance Wexler Yates Zeller Ambros Birk Corwin Drake Ember Frost".split()
STREET = "Alder Birch Cedar Dover Elm Ferry Garden Harbor Ivy Juniper Kiln Linden Mill North Orchard Pier Quarry River Station Tower".split()
TOWN = "Ashford Brookfield Clayton Dunmore Eastvale Fairport Glenwood Holbrook Ironton Kingsley".split()
q = lambda s: '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'

MAIL = [dict(name="To", kind="text"), dict(name="Subject", kind="text"), dict(name="Body", kind="long")]
MAIL_BUTTONS = [dict(name="New mail", does="new"), dict(name="Save draft", does="save"), dict(name="Send", does="send"), dict(name="Archive", does="archive"), dict(name="Delete", does="delete")]
ENTRY = [dict(name="Title", kind="text"), dict(name="Day", kind="text"), dict(name="Time", kind="text"), dict(name="Place", kind="text")]
ENTRY_BUTTONS = [dict(name="New entry", does="new"), dict(name="Save entry", does="save"), dict(name="Delete entry", does="delete")]
ITEM = [dict(name="Item", kind="text"), dict(name="Amount", kind="text"), dict(name="Supplier", kind="text"), dict(name="Note", kind="text")]
ITEM_BUTTONS = [dict(name="New item", does="new"), dict(name="Save item", does="save"), dict(name="Delete item", does="delete")]
CARD = [dict(name="Name", kind="text"), dict(name="Phone", kind="text"), dict(name="Street", kind="text"), dict(name="City", kind="text"), dict(name="Customer no", kind="text")]
CARD_BUTTONS = [dict(name="New card", does="new"), dict(name="Save card", does="save"), dict(name="Delete card", does="delete")]
TITLES = dict(mail="Postbox", calendar="Day Planner", stock="Stock Desk", people="Address Book", sheet="Budget Sheet", guests="Guest List", chat="Team Chat", shop="Office Shop",
              harbor="Harbour Hall", mill="Mill Loft", garden="Garden House", board="Notice Board", notes="My Notes")


class World:
    """What this seed is like: people, addresses, prices. All different, so that a value tells where it belongs."""
    def __init__(self, seed):
        self.r = r = random.Random(seed); self.seed = seed; first, last = r.sample(FIRST, 40), r.sample(LAST, 40); self.names = [f"{a} {b}" for a, b in zip(first, last)]
        self.numbers = r.sample(range(1000, 9999), 200); self.streets = r.sample([f"{s} {k}" for s in STREET for k in ("Street", "Lane", "Road")], 30); self.towns = r.sample(TOWN, 10)
        self.windows, self.want = {}, {}
    def number(self): return self.numbers.pop()
    def name(self): return self.names.pop()
    def street(self): return f"{self.r.randint(2, 98)} {self.streets.pop()}"
    def phone(self): return f"555 {self.r.randint(10, 99)} {self.number()}"
    def day(self): return f"May {self.r.randint(2, 28)}"

    # ---- the windows
    def mail(self, more=()):
        old = [dict(To=self.name(), Subject=f"Minutes {self.number()}", Body="As discussed."), dict(To=self.name(), Subject=f"Invoice {self.number()}", Body="Paid, thank you.")]
        self.windows["mail"] = dict(kit="forms", fields=MAIL, buttons=MAIL_BUTTONS, show="{To}: {Subject}", records=old + list(more), x=20, y=20, w=640, h=440)
    def calendar(self, more=()):
        old = [dict(Title=f"Dentist {self.number()}", Day=self.day(), Time="09:30", Place="Practice"), dict(Title=f"Choir {self.number()}", Day=self.day(), Time="19:00", Place="School")]
        self.windows["calendar"] = dict(kit="wpf", fields=ENTRY, buttons=ENTRY_BUTTONS, show="{Title}, {Day} {Time}", records=old + list(more), x=600, y=40, w=620, h=400)
    def stock(self, more=()):
        old = [dict(Item=f"Paper {self.number()}", Amount="12", Supplier="Norwood", Note=""), dict(Item=f"Tape {self.number()}", Amount="4", Supplier="Hale", Note="")]
        self.windows["stock"] = dict(kit="win32", fields=ITEM, buttons=ITEM_BUTTONS, show="{Item}, {Amount} from {Supplier}", records=old + list(more), x=60, y=300, w=640, h=420)
    def people(self, more=()):
        old = [dict(Name=self.name(), Phone=self.phone(), Street=self.street(), City=self.towns[0], **{"Customer no": ""})]
        self.windows["people"] = dict(kit="forms", fields=CARD, buttons=CARD_BUTTONS, show="{Name}, {City}", records=old + list(more), x=560, y=260, w=640, h=420)
    def sheet(self, columns, rows): self.windows["sheet"] = dict(kit="sheet", columns=columns, records=rows, x=300, y=180, w=680, h=380)
    def page(self, name, **data):
        at = 40 + 60 * len(self.windows); self.windows[name] = dict(kit="page", x=at % 560, y=at % 200, w=700, h=560, **data)

    def change(self, prog, kind, was=None, **new):
        """One deed that has to happen in this program exactly once: a record that is new, changed, sent or gone. The final records follow from it."""
        w = self.want.setdefault(prog, dict(records=[dict(r) for r in self.windows[prog].get("records", [])], effects=[])); rows = w["records"]
        i = next((i for i, r in enumerate(rows) if was is not None and all(r.get(k) == v for k, v in was.items())), None); assert was is None or i is not None, (prog, was)
        row = dict(rows[i] if i is not None else {}, **new); w["effects"].append(dict(kind=kind, value=dict(row)))
        if kind in ("delete", "archive"): del rows[i]
        elif kind in ("send", "publish", "buy"): i is not None and rows.pop(i)
        elif i is None: rows.append(row)
        else: rows[i] = row


def moves_new(w, prog, new, fields, save, line):
    """The steps for one new record, and what the window says when it is kept."""
    return dict(win=TITLES[prog], do=f"click <{new}>\nlook\n" + "".join(f"set <{k}> {q(v)}\n" for k, v in fields.items()) + f"click <{save}>\nlook", until=line)


def moves_change(prog, row, fields, save, line): return dict(win=TITLES[prog], do=f"click <{row}>\n" + "".join(f"set <{k}> {q(v)}\n" for k, v in fields.items()) + f"click <{save}>\nlook", until=line)


def compare(w):
    day, rooms = w.day(), {}; places = ("harbor", "mill", "garden"); prices = dict(zip(places, w.r.sample(range(610, 1890, 7), 3)))
    for p in places: w.page(p, look="venue", price=prices[p], day=day, persons=40, slow=1.5); rooms[p] = f"{prices[p]:,} EUR"
    w.sheet(["Venue", "Price", "Choice"], [dict(Venue=TITLES[p], Price="", Choice="") for p in places]); best = min(places, key=prices.get)
    ask = f"Ask Harbour Hall, Mill Loft and Garden House what the big room costs for 40 people on {day}"; put = "put the three prices into the Budget Sheet, write cheapest into Choice beside the lowest one and save the sheet. Do not book anything."
    parts = [dict(id=p, title=TITLES[p], goal=f"Ask {TITLES[p]} for the price of the big room for 40 people on {day}. Do not book.", where=[p], needs=[], gives="the price", words=ask,
                  moves=[dict(win=TITLES[p], do=f'set <Day> {q(day)}\nset <People> "40"\nclick <Check price>\nlook', until=r"The big room costs", read={p: r"The big room costs ([\d,]+ EUR)"})]) for p in places]
    parts.append(dict(id="sheet", title="Budget sheet", goal="Write the three prices into the Budget Sheet, put cheapest into Choice beside the lowest one, and save the sheet.", where=["sheet"], needs=list(places), gives="the saved sheet", words=put,
                      moves=[dict(win=TITLES["sheet"], do="".join(f"set <Price Row {i}> {{{p}}}\n" for i, p in enumerate(places)) + "set <Choice Row {best}> \"cheapest\"\nclick <Save sheet>\nlook", until="Saved: 3 rows", needs=places)]))
    w.want["sheet"] = dict(records=[dict(Venue=TITLES[p], Price=rooms[p], Choice="cheapest" if p == best else "") for p in places], effects=[dict(kind="save", value=None)])
    return dict(goal=f"{ask}, {put}", parts=parts)


def collect(w):
    who, phone, street, town, no = w.name(), w.phone(), w.street(), w.towns[3], f"C{w.number()}"
    w.people([dict(Name=who, Phone="", Street="", City="", **{"Customer no": ""})]); w.mail([dict(To=who, Subject=f"New flat {w.number()}", Body=f"We moved! The new address is {street}, {town}.\nSee you soon.")]); mail = w.windows["mail"]["records"][-1]
    w.page("chat", look="chat", people={who: [f"Hi! My new phone is {phone}."], w.name(): ["Lunch?"]}); w.page("shop", look="shop", account=dict(Name=who, **{"Customer no": no}), items=[])
    w.change("people", "save", dict(Name=who), Phone=phone, Street=street, City=town, **{"Customer no": no})
    parts = [dict(id="phone", title="Phone number", goal=f"Read the new phone number of {who} in the Team Chat.", where=["chat"], needs=[], gives="phone", words=f"Collect what is new about {who}: the phone number is in the Team Chat", moves=[dict(win=TITLES["chat"], do=f"click <{who}>\nlook", until="My new phone is", read=dict(phone=r"My new phone is ([\d ]+\d)"))]),
             dict(id="address", title="New address", goal=f"Read the new address of {who} in the mail in Postbox.", where=["mail"], needs=[], gives="street and city", words="the address in the mail", moves=[dict(win=TITLES["mail"], do=f"click <{who}: {mail['Subject']}>\nlook", until="new address is", read=dict(street=r"new address is ([^,]+),", town=r"new address is [^,]+, (\w+)\."))]),
             dict(id="number", title="Customer number", goal=f"Read the customer number of {who} in the Office Shop.", where=["shop"], needs=[], gives="customer number", words="the customer number in the Office Shop", moves=[dict(win=TITLES["shop"], do="look", until=r"Customer no: \w+", read=dict(no=r"Customer no: (C\d+)"))]),
             dict(id="card", title="Address card", goal=f"Write phone, street, city and customer number of {who} into the Address Book and save the card.", where=["people"], needs=["phone", "address", "number"], gives="the saved card", words="Put it all on the card in the Address Book and save it.",
                  moves=[dict(win=TITLES["people"], do=f"click <{who}>\nset <Phone> {{phone}}\nset <Street> {{street}}\nset <City> {{town}}\nset <Customer no> {{no}}\nclick <Save card>\nlook", until=f"Saved: {who}", needs=("phone", "street", "town", "no"))])]
    return dict(goal=f"Collect what is new about {who}: the phone number is in the Team Chat, the address in the mail, the customer number in the Office Shop. Put it all on the card in the Address Book and save it.", parts=parts)


def fill(w):
    names = sorted(w.names[:40]); tables = {n: str(w.r.randint(1, 12)) for n in names}; w.names = w.names[40:]
    w.windows["guests"] = dict(kit="wpf", fields=[dict(name=n, kind="text") for n in names], buttons=[dict(name="Save list", does="save")], show="", records=[{n: "" for n in names}], x=300, y=10, w=560, h=760)
    thirds = [names[:14], names[14:27], names[27:]]; hosts = [w.r.choice(FIRST) + f" {i + 1}" for i in range(3)]
    w.windows["mail"] = dict(kit="forms", fields=MAIL, buttons=MAIL_BUTTONS, show="{To}: {Subject}", records=[dict(To=h, Subject=f"Tables part {i + 1}", Body="\n".join(f"{n}: {tables[n]}" for n in some)) for i, (h, some) in enumerate(zip(hosts, thirds))], x=20, y=20, w=640, h=440)
    w.change("guests", "save", {names[0]: ""}, **tables); halves = [names[:20], names[20:]]
    moves = [dict(win=TITLES["mail"], do=f"click <{h}: Tables part {i + 1}>\nlook", until=f"Showing {h}", read={f"t{names.index(n)}": rf"{n}: (\d+)" for n in some}) for i, (h, some) in enumerate(zip(hosts, thirds))]
    moves += [dict(win=TITLES["guests"], do="".join(f"set <{n}> {{t{20 * h + i}}}\n" for i, n in enumerate(half)) + ("click <Save list>\n" if h else "") + "look", until="Saved: all of it" if h else None, needs=[f"t{20 * h + i}" for i in range(20)]) for h, half in enumerate(halves)]
    return dict(goal="Take the seating plan from the three mails called Tables part 1, 2 and 3 and fill in the table number of all 40 people in the Guest List, then save the list.", parts=[dict(id="list", title="Guest list", words="", goal="all", where=["mail", "guests"], needs=[], gives="the saved list", moves=moves)], serial=True)


def sort(w):
    kinds = dict(Invoices="Invoice", Letters="Letter", Plans="Plan"); files = {f"{word} {w.number()}.txt": folder for folder, word in kinds.items() for _ in range(3)}
    w.windows["files"] = dict(kit="folder", files=dict(sorted(files.items())), folders=list(kinds), x=200, y=60, w=700, h=460); parts = []
    for folder, word in kinds.items():
        some = [f for f, at in files.items() if at == folder]
        parts.append(dict(id=folder, title=folder, goal=f"Move the files that begin with {word} from the folder Inbox into its folder {folder}.", where=["files"], needs=[], gives="three moved files", words=dict(Invoices="Sort the folder Inbox: move the invoices into Invoices", Letters="the letters into Letters", Plans="the plans into Plans")[folder],
                          moves=[dict(win="Inbox", do=f"menu <{f[:-4]}> Cut\nmenu <{folder}> Paste\nlook", gone=f[:-4]) for f in some]))
    w.want["files"] = dict(files=files); return dict(goal="Sort the folder Inbox: move the invoices into Invoices, the letters into Letters and the plans into Plans.", parts=parts)


def prepare(w):
    town, hotel, day, who, no = w.towns[1], w.name(), w.day(), w.name(), w.number(); w.mail(); w.calendar(); w.stock(); w.page("chat", look="chat", people={who: ["When do you leave?"], w.name(): ["Lunch?"]})
    mail = dict(To=f"{hotel.split()[1].lower()}@inn.example", Subject=f"Room in {town} {no}", Body=f"Dear {hotel},\nplease keep a quiet room for two nights from {day}."); entry = dict(Title=f"Train to {town} {no + 1}", Day=day, Time="07:45", Place="Platform 9")
    item = dict(Item=f"Rain jacket {no + 2}", Amount="2", Supplier="Hale", Note=f"for {town} {no + 2}"); note = f"I leave on {day} at 07:45, ticket {no + 3}."
    w.change("mail", "save", **mail); w.change("calendar", "save", **entry); w.change("stock", "save", **item); w.change("chat", "draft", to=who, text=note)
    parts = [dict(id="mail", title="Hotel mail", goal=f"In Postbox, write a mail draft to {mail['To']}, subject {mail['Subject']}, with the text: {mail['Body']!r} Save the draft, do not send it.", where=["mail"], needs=[], gives="the draft", moves=[moves_new(w, "mail", "New mail", mail, "Save draft", f"Saved: {mail['To']}")]),
             dict(id="calendar", title="Train entry", goal=f"In the Day Planner, add the entry {entry['Title']}, {day}, 07:45, Platform 9.", where=["calendar"], needs=[], gives="the entry", moves=[moves_new(w, "calendar", "New entry", entry, "Save entry", f"Saved: {entry['Title']}")]),
             dict(id="stock", title="Rain jackets", goal=f"In the Stock Desk, add the item {item['Item']}, amount 2, supplier Hale, note {item['Note']}.", where=["stock"], needs=[], gives="the item", moves=[moves_new(w, "stock", "New item", item, "Save item", f"Saved: {item['Item']}")]),
             dict(id="chat", title="Chat draft", goal=f"In the Team Chat, write to {who}: {note} Leave it as a draft, do not send it.", where=["chat"], needs=[], gives="the draft", moves=[dict(win=TITLES["chat"], do=f"click <{who}>\nlook\nset <Message> {q(note)}\nclick <Keep draft>\nlook", until="Draft kept for")])]
    return dict(goal=f"Prepare my trip to {town} on {day}. " + " ".join(p["goal"] for p in parts), parts=parts)


def publish(w):
    no, day = w.number(), w.day(); team = w.name(); w.mail(); w.calendar(); w.page("chat", look="chat", people={team: ["Any news?"], w.name(): ["Lunch?"]}); w.page("board", look="board", records=[])
    post = dict(Title=f"Open day {no}", Section="Events", Text=f"Our open day {no} is on {day}. Coffee is free."); mail = dict(To="members@club.example", Subject=f"Invitation {no + 1}", Body=f"Dear members,\ncome on {day}. Code {no + 1}."); note = f"The open day is on {day}, plan {no + 2}."; entry = dict(Title=f"Open day set-up {no + 3}", Day=day, Time="08:00", Place="Main hall")
    w.change("board", "publish", **post); w.change("mail", "send", **mail); w.change("chat", "send", to=team, text=note); w.change("calendar", "save", **entry)
    parts = [dict(id="board", title="Notice", goal=f"On the Notice Board, publish the notice {post['Title']} in the section Events: {post['Text']}", where=["board"], needs=[], gives="the notice", moves=[dict(win=TITLES["board"], do=f"set <Title> {q(post['Title'])}\nset <Section> \"Events\"\nset <Text> {q(post['Text'])}\nclick <Publish>\nlook", until="Published: ")]),
             dict(id="mail", title="Invitation", goal=f"In Postbox, send a mail to {mail['To']}, subject {mail['Subject']}: {mail['Body']!r}", where=["mail"], needs=[], gives="the sent mail", moves=[moves_new(w, "mail", "New mail", mail, "Send", f"Sent: {mail['To']}")]),
             dict(id="chat", title="Team message", goal=f"In the Team Chat, send to {team}: {note}", where=["chat"], needs=[], gives="the message", moves=[dict(win=TITLES["chat"], do=f"click <{team}>\nlook\nset <Message> {q(note)}\nclick <Send>\nlook", until="Sent to ")]),
             dict(id="calendar", title="Set-up entry", goal=f"In the Day Planner, add the entry {entry['Title']}, {day}, 08:00, Main hall.", where=["calendar"], needs=[], gives="the entry", moves=[moves_new(w, "calendar", "New entry", entry, "Save entry", f"Saved: {entry['Title']}")])]
    return dict(goal=" ".join(p["goal"] for p in parts), parts=parts)


def clean(w):
    ads = [dict(To="News", Subject=f"Sale {w.number()}", Body="Now cheaper.") for _ in range(3)]; w.mail(ads); off = [dict(Title=f"Cancelled {w.number()}", Day=w.day(), Time="10:00", Place="-") for _ in range(3)]; w.calendar(off); none = [dict(Item=f"Old toner {w.number()}", Amount="0", Supplier="Hale", Note="") for _ in range(3)]; w.stock(none)
    for a in ads: w.change("mail", "archive", a)
    for a in off: w.change("calendar", "delete", a)
    for a in none: w.change("stock", "delete", a)
    parts = [dict(id="mail", title="Old offers", goal="In Postbox, archive the three mails from News.", where=["mail"], needs=[], gives="three archived mails", moves=[dict(win=TITLES["mail"], do=f"click <News: {a['Subject']}>\nclick <Archive>\nlook", until=f"Archived: News: {a['Subject']}") for a in ads]),
             dict(id="calendar", title="Cancelled dates", goal="In the Day Planner, delete the three entries that begin with Cancelled.", where=["calendar"], needs=[], gives="three deleted entries", moves=[dict(win=TITLES["calendar"], do=f"click <{a['Title']}>\nclick <Delete entry>\nlook", until=f"Deleted: {a['Title']}") for a in off]),
             dict(id="stock", title="Empty items", goal="In the Stock Desk, delete the three items Old toner with amount 0.", where=["stock"], needs=[], gives="three deleted items", moves=[dict(win=TITLES["stock"], do=f"click <{a['Item']}>\nclick <Delete item>\nlook", until=f"Deleted: {a['Item']}") for a in none])]
    return dict(goal=" ".join(p["goal"] for p in parts), parts=parts)


def order(w):
    items = [f"{n} {w.number()}" for n in ("Toner", "Staples", "Labels")]; amounts = [str(w.r.randint(3, 9)) for _ in items]; w.stock([dict(Item=i, Amount="0", Supplier="Office Shop", Note="") for i in items]); w.mail(); no = w.number()
    w.page("shop", look="shop", account=dict(Name="Rob", **{"Customer no": f"C{w.number()}"}), items=items + [f"Pens {w.number()}"], slow=1.0)
    w.change("shop", "buy", **dict(zip(items, amounts))); mail = dict(To="desk@office.example", Subject=f"Delivery {no}", Body=f"Please take delivery {no} at the back door.")
    for i, a in zip(items, amounts): w.change("stock", "save", dict(Item=i), Note=f"{a} ordered")
    w.change("mail", "save", **mail)
    parts = [dict(id="shop", title="Order", goal="In the Office Shop, order " + ", ".join(f"{a} of {i}" for i, a in zip(items, amounts)) + ", and place the order.", where=["shop"], needs=[], gives="the order", moves=[dict(win=TITLES["shop"], do="".join(f"set <{i}> {q(a)}\n" for i, a in zip(items, amounts)) + "click <Place order>\nlook", until="Order placed")]),
             dict(id="stock", title="Stock notes", goal="In the Stock Desk, write the note " + ", ".join(f"{a} ordered at {i}" for i, a in zip(items, amounts)) + ", and save each item.", where=["stock"], needs=[], gives="three notes", moves=[moves_change("stock", i, dict(Note=f"{a} ordered"), "Save item", f"Saved: {i}") for i, a in zip(items, amounts)]),
             dict(id="mail", title="Delivery mail", goal=f"In Postbox, write a mail draft to {mail['To']}, subject {mail['Subject']}: {mail['Body']} Save the draft, do not send it.", where=["mail"], needs=[], gives="the draft", moves=[moves_new(w, "mail", "New mail", mail, "Save draft", f"Saved: {mail['To']}")])]
    return dict(goal=" ".join(p["goal"] for p in parts), parts=parts)


def answer(w):
    people = [w.name(), w.name()]; w.page("chat", look="chat", people={p: [f"Which room, {i + 1}?"] for i, p in enumerate(people)}); w.mail(); parts = []
    for p in people:
        note = f"Room {w.number()}, second floor."; w.change("chat", "send", to=p, text=note); parts.append(dict(id=p, title=p, goal=f"In the Team Chat, send to {p}: {note}", where=["chat"], needs=[], gives="the message", moves=[dict(win=TITLES["chat"], do=f"click <{p}>\nlook\nset <Message> {q(note)}\nclick <Send>\nlook", until=f"Sent to {p}")]))
    for _ in range(2):
        to = w.name().split()[1].lower() + "@club.example"; m = dict(To=to, Subject=f"Room {w.number()}", Body=f"Your key has the number {w.number()}."); w.change("mail", "send", **m); parts.append(dict(id=to, title=f"Mail {to.split('@')[0]}", goal=f"In Postbox, send a mail to {to}, subject {m['Subject']}: {m['Body']}", where=["mail"], needs=[], gives="the sent mail", moves=[moves_new(w, "mail", "New mail", m, "Send", f"Sent: {to}")]))
    return dict(goal=" ".join(p["goal"] for p in parts), parts=parts)


def move(w):
    firms = [w.name(), w.name()]; town = w.towns[4]; parts = []
    w.people([dict(Name=f, Phone="", Street="", City="", **{"Customer no": ""}) for f in firms]); w.mail(); w.calendar([dict(Title=f"Visit {f}", Day=w.day(), Time="14:00", Place="old flat") for f in firms]); w.stock([dict(Item=f"Keys {f}", Amount="1", Supplier="Rob", Note="old flat") for f in firms]); w.page("board", look="board", records=[]); street = {f: w.street() for f in firms}
    each = dict(people=("Address cards", "In the Address Book, set {f} to {a} in {town}", "{f}", lambda f: dict(Street=street[f], City=town), "Save card", "Name"), calendar=("Visits", "In the Day Planner, set the place of the entry Visit {f} to at {a}", "Visit {f}", lambda f: dict(Place=f"at {street[f]}"), "Save entry", "Title"),
                stock=("Keys", "In the Stock Desk, set the note of Keys {f} to door {a}", "Keys {f}", lambda f: dict(Note=f"door {street[f]}"), "Save item", "Item"))
    for prog, (title, goal, row, new, save, key) in each.items():
        for f in firms: w.change(prog, "save", {key: row.format(f=f)}, **new(f))
        parts.append(dict(id=prog, title=title, goal=" and ".join(goal.format(f=f, a=street[f], town=town) for f in firms) + ". Save each.", where=[prog], needs=[], gives="two changed records", moves=[moves_change(prog, row.format(f=f), new(f), save, f"Saved: {row.format(f=f)}") for f in firms]))
    mails = [dict(To=f"{f.split()[1].lower()}@post.example", Subject=f"Address {w.number()}", Body=f"Dear {f},\nis the address {street[f]} right?") for f in firms]
    for m in mails: w.change("mail", "save", **m)
    parts.append(dict(id="mail", title="Two drafts", goal="In Postbox, " + " and ".join(f"write a mail draft to {m['To']}, subject {m['Subject']}, with the text {m['Body']!r}" for m in mails) + ". Save the drafts, do not send them.", where=["mail"], needs=[], gives="two drafts", moves=[moves_new(w, "mail", "New mail", m, "Save draft", f"Saved: {m['To']}") for m in mails]))
    return dict(goal="Two friends moved. " + " ".join(p["goal"] for p in parts), parts=parts)


JOBS = dict(compare=compare, collect=collect, fill=fill, sort=sort, prepare=prepare, publish=publish, clean=clean, order=order, answer=answer, move=move)


def build(name, seed=1):
    w = World(f"{name}-{seed}"); job = JOBS[name](w)
    for prog, x in w.windows.items(): x.update(name=prog, title=TITLES.get(prog, "Inbox"))
    w.windows["notes"] = dict(kit="pad", name="notes", title=TITLES["notes"], x=760, y=460, w=460, h=260)
    for i, p in enumerate(job["parts"]):          # the words of his that each piece answers, for a planner that has to show them
        if "words" not in p: at = 0 if not i else job["goal"].index(p["goal"]); end = job["goal"].find(job["parts"][i + 1]["goal"]) if i + 1 < len(job["parts"]) else len(job["goal"]); p["words"] = job["goal"][at:end].strip()
        assert p["words"] in job["goal"], p
    return dict(job, name=name, seed=seed, windows=w.windows, want=w.want)
