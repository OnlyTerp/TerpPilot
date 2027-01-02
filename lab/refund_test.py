"""Money that goes back to a customer needs his yes, and a page about refunds does not. python lab/refund_test.py"""
from here import ROOT
import sys
sys.path[:0] = [ROOT]
if sys.platform != "win32":
    import native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
import effects
ASK = ("Refund", "Refund customer", "Refund $12.50", "Refund €74.10", "Refund now", "Refund order", "Refund this payment", "Refund 3 items", "Issue refund", "Issue a refund", "Issue full refund", "Process refund", "Send refund", "Approve refund", "Confirm refund",
       "Partial refund", "Full refund", "Reimburse", "Pay out", "Send payout", "Release funds", "Give store credit", "Erstatten", "Betrag erstatten", "Rückerstattung veranlassen", "Auszahlung bestätigen", "Reembolsar", "Emitir reembolso", "Rembourser",
       "Effectuer le remboursement", "Estornar", "Fazer o reembolso", "Rimborsa", "Rimborsa cliente")
FREE = ("Refunds", "Refund policy", "Refund status", "Refund history", "Refund details", "Refund requests", "Refunds and returns", "Refund number", "Refund date", "Refund reason", "Payouts", "Payout settings", "Refund ID", "Refund report", "How refunds work", "Refundable",
        "Erstattungen", "Rückerstattung", "Reembolsos", "Remboursements", "Rimborsi", "Politique de remboursement")
wrong = [f"no question for {x!r}: {effects.deed(x)}" for x in ASK if effects.deed(x) not in ("pay", "end", "hand")] + [f"needless question for {x!r}: {effects.deed(x)}" for x in FREE if effects.deed(x)]
for label in ("Refund customer", "Refund $12.50", "Issue refund"):          # the total of the order is not what he pays
    c = effects.card(label, dict(role="Button", label=label), [], "Order 1012", "", "Order total: $99.00", False, "click", label)
    if "pay" in f"{c.get('head')} {c.get('yes')}".lower() or "money" not in str(c.get("does")): wrong.append(f"the card for {label!r}: {c}")
from types import SimpleNamespace as Fake
import app, re, threading, tongue, words
edit = lambda label, value: dict(role="Edit", label=label, value=value)
button = dict(role="Button", label="Refund customer")
# The question names no sum: with several orders on a page nobody can tell for sure which one is his
session, out, heard = app.Session.__new__(app.Session), [], []
def speak(question):
    heard.append(question); session.answer(False, "click", session.pending)
session.__dict__.update(asking=threading.Lock(), showing=threading.Lock(), mode="", state="idle", alone=True, worker=None, pending=None, lastly="", push=lambda **m: out.append(m), log=lambda *a, **k: None, speak=speak)
def shown(what, label, rows, row, around="", dialog=False, card=None):
    """All the way through the app: (what the bar is given, what is said, both). A card that is not known as that of this question would be thrown away."""
    out.clear(); heard.clear(); session.terppilot = Fake(card=card or effects.card(what, row, rows, "Orders", "", around, dialog, "click", label), window=None, goal="", spoken="", halted=False); session.approve(what, "")
    c = {k: v for k, v in dict(dict(what="", lines=[], to="", says="", head="", yes="", body=""), **out[0]).items() if k not in ("t", "of", "item", "who")}
    return c, heard[0], f"{c} {heard[0]}"


def made(R):
    """A page with one to six orders: (rows, the button he means, is it a dialog, the sums that are truly this button's). Each box knows its order."""
    kind = R.choice(["under each other", "under each other", "table", "table", "cards", "button first", "panel", "dialog"]); known = R.random() < .7; rows, whose, buttons, count = [], {}, [], R.randint(1, 6)
    def put(order, role, label, value, x, y, wide=200):
        r = dict(role=role, label=label, value=value, at=(x, y, x + wide, y + 28) if known and R.random() < .98 else None); rows.append(r); whose[id(r)] = order; return r
    def order(n, x, y, line=False, front=False):
        title = R.choice([f"Order {n}", "Ada Lovelace", f"#10{n}", None, f"Order {n} $1{n}{n}.00"]); at = [x, y]
        def go(role, label, value, wide=200):
            r = put(n, role, label, value, *at, wide)
            if line: at[0] += wide + R.choice([10, 60])
            else: at[1] += 40
            return r
        go(R.choice(["Text", "Text", "Header", "DataItem"]), title, "")
        todo = [("Text", "Amount", "")] * (R.random() < .3) + [(R.choice(["Edit", "Edit", "Spinner", "ComboBox"]), R.choice(["Amount", "Refund amount"]), R.choice([str(R.randint(100, 999)), str(R.randint(100, 999)), "", None]))] * (R.random() < .8)
        todo += [("Edit", R.choice(["Note", "Reason", None]), R.choice(["", None, "sorry"]))] * (R.random() < .4) + [("Text", f"Refund amount: ${R.randint(1000, 9999)}.00", "")] * (R.random() < .2) + [("CheckBox", "Tell the customer", "")] * (R.random() < .2)
        press = R.choice([None, "Refund", "Refund", "Refund", "Refund", R.choice(["View", "Refunded", ""])])
        if front and press: buttons.append(go("Button", press, "", 90))
        for x_ in todo: go(*x_)
        if not front and press: buttons.append(go("Button", press, "", 90))
        return at[1] + 50
    y = 60
    if R.random() < .3: put(0, "Edit", R.choice(["Search orders", "Amount from", "Total"]), R.choice(["", "555"]), R.choice([0, 700]), 10)
    for n in range(1, count + 1):
        if kind == "table": order(n, 0, y, line=True); y += 40
        elif kind == "cards": low = order(n, 320 * ((n - 1) % 3), y); y = low + 60 if n % 3 == 0 else y
        else: y = order(n, 0, y, front=kind == "button first", line=kind in ("panel", "dialog") and R.random() < .5)
    if kind in ("panel", "dialog"): order(99, R.choice([250, 600, 1200]), R.choice([60, 100, 180]))
    if known and R.random() < .3: R.shuffle(rows)          # a page can be built in another order than it is seen
    his = [r for r in buttons if r["label"] == "Refund"]
    if not his: return None
    row = R.choice(his); mine = {str(r["value"]) for r in rows if whose[id(r)] == whose[id(row)] and r["value"]}
    return rows, row, kind == "dialog" and whose[id(row)] == 99, mine, count == 1 and kind not in ("panel", "dialog") and any(re.fullmatch(r"\d+", x) for x in mine)


# His own payment: the card shows its whole form as ever, and what he typed last is read out
form = [edit("Recipient", "Ada Finch"), edit("IBAN", "DE89 3704"), edit("Amount", "5000"), dict(role="Text", label="Payment 2 of 3", value=""), edit("Date", "2 January"), dict(role="Button", label="Open calendar", value="")]
for label in ("Transfer now", "Transfer funds", "Send payment", "Withdraw", "Swap"):
    for more in ([], [edit("Total", "5002")]):
        press = dict(role="Button", label=label, value="")
        for what in (label, f'{label}: "5000"'):
            c, q, told = shown(what, label, [*form, *more, press], press)
            if not all(x in told for x in ("Ada Finch", "DE89 3704", "5000")) or effects.LOOK in q or (effects.SUMS in q) != bool(more) or '"' in what and not more and "5000" not in q: wrong.append(f"{what}: {told}")
# A bank's page: the amount in a box, the fee as text. The fee once stood on the button and was said as the total
bank = [edit("Recipient", "Mila Hart"), edit("IBAN", "DE89 3704 0044"), edit("Amount", "250.00"), edit("Reference", "rent"), edit("Date", "30 December"), dict(role="Button", label="31", value="")]
for label in ("Transfer", "Send transfer", "Transfer now", "Withdraw", "Swap", "Pay"):
    press = dict(role="Button", label=label, value="")
    for what in (label, f"Press {label}: the total is EUR 1.50", f'{label}: "250.00"'):
        for around in ("Balance: EUR 3,120.40\nAmount\nEUR\nFee: EUR 1.50", "Fee\nEUR 1.50"):
            c, q, told = shown(what, label, [*bank, press], press, around)
            if c.get("cost") or "the total" in c["what"] or "1.50" in f"{q} {c['head']} {c['yes']} {c.get('sub')}" or effects.SUMS not in q or not all(any(x in l for l in [*c["lines"], "Recipient: " + c["to"]]) for x in ("Recipient: Mila Hart", "IBAN: DE89", "Amount: 250.00", "Reference: rent", "Fee: EUR 1.50")): wrong.append(f"{what}: {told}")
    c, q, told = shown(label, label, [*bank, press], press)          # one sum: as ever
    if c.get("sums") or "250.00" not in told: wrong.append(f"one sum, {label}: {told}")
# Nothing that a dialog says is lost for that, on the card or aloud, and a long form is listed whole
c, q, told = shown("Transfer", "Transfer", [*bank, *(edit(f"Line {n}", f"text {n}") for n in range(9)), dict(role="Button", label="Transfer", value="")], dict(role="Button", label="Transfer", value=""), "You have never paid this recipient before.\nFee: EUR 1.50\nThis cannot be undone.", True)
if not all(x in y for x in ("never paid this recipient", "cannot be undone") for y in (q, c["says"])) or "text 8" not in str(c["lines"]): wrong.append(f"words of a dialog: {told}")
# Money never goes out on a spoken yes, whatever the button is called: "Send transfer" did in 0.5.3
for label in ("Send transfer", "Send money", "Send payment", "Send funds", "Send the money", "Send wire", "Wire", "Wire now", "Wire money", "Wire transfer", "Pay out", "Transfer", "Transfer now", "Transfer money", "Transfer all", "Confirm transfer", "Make a transfer", "Submit transfer", "Submit payment", "Confirm payment", "Withdraw", "Withdraw all", "Request withdrawal",
              "Confirm withdrawal", "Cash out", "Release funds", "Release payment", "Swap", "Confirm swap", "Exchange now", "Stake", "Unstake", "Claim rewards", "Donate", "Send a tip", "Pay", "Pay now", "Buy now", "Place order", "Repay", "Bridge", "Refund", "Refund customer", "Issue refund", "Send payout", "Send refund", "Approve transaction", "Authorize payment", "Sign transaction", "Überweisen", "Geld senden", "Enviar transferencia", "Effectuer le virement", "Transferir", "Invia bonifico"):
    press = dict(role="Button", label=label, value="")
    for what in (label, f'{label}: "250.00"', f"Press {label}: the total is EUR 1.50"):
        for rows, around in (([press], ""), ([*bank, press], "Fee: EUR 1.50")):
            c, q, told = shown(what, label, rows, press, around)
            if effects.settles(label) == "pay" and not effects.physical(what, c) or label.isascii() and " " in label and not effects.physical(what, c) and label in ("Send transfer", "Send money", "Send payment", "Wire money", "Pay out", "Approve transaction", "Authorize payment", "Confirm transfer"): wrong.append(f"a spoken yes would send it: {what}: {c.get('does')}")
press = dict(role="Button", label="Pay now", value="")
c, q, told = shown("Press Pay now: the total is $55.00", "Pay now", [edit("Name", "Ada"), press], press, "Subtotal $50.00\nShipping $5.00\nTotal $55.00")
if "$55.00" not in q or c.get("sums"): wrong.append(f"a shop's own total: {told}")
import random
R, pages = random.Random(531), int(sys.argv[1]) if sys.argv[1:] else 500
for n in range(pages):
    if not (page := made(R)): continue
    rows, row, dialog, *_ = page
    for label in ("Refund", "Refund customer", "Send payout"):
        row["label"] = label; typed = R.choice(["", ': "777"'])
        c, q, told = shown(label + typed, label, rows, row, R.choice(["", "Order total: $888.00"]), dialog)
        if re.search(r"\d", told) or effects.LOOK not in q or effects.LOOK != c["body"] or not words.puts(q, label): wrong.append(f"page {n}: {told}")
import pilot
for label in ("Refund customer", "Send payout", "Transfer funds", "Withdraw"):          # whatever goes wrong in making the card: what he typed last is not read out
    for what in (f'{label}: "20.00"', label):
        me = Fake(typed=("20.00", ""), emit=lambda *a, **k: None); window = Fake(rows={1: dict(role="Button", label=label, value="")}, app="chrome.exe", title="Orders", text="", around=lambda id: 1 / 0)
        c, q, _ = shown(what, label, [], {}, card=pilot.TerpPilot.beside(me, dict(do="click", id=1), window, what))
        if "20" in f"{q} {c}" or label not in q: wrong.append(f"the card broke, {what!r}: {c} | {q}")
        if '"' in what and "20" in (q := app.Session.question(Fake(terppilot=None), what, "")): wrong.append(f"no card at all: {q}")
me = Fake(guest=None, spoken="refund the second order", filled={(1, 5): ("", "$20.00", "Refund amount")}, unnamed=lambda *a: ["20.00", "$31.00", "EUR 5"])
if got := pilot.TerpPilot.news(me, dict(to="", cost="", back=True), Fake(at=dict(window_id=1)), button).get("names"): wrong.append(f"news on the card: {got}")
for code in tongue.ALL:
    tongue.use(code)
    for name in (p for kind in ("pays", "refunds") for x in tongue.ALL[code].get("presses", {}).get(kind, ()) for p in tongue.spread(x)):       # as it is written, and as pilot.risk() hands it on
        for name in {f(x) for f in (str, words.plain) for x in (name, name.capitalize(), name.title(), name.upper())}:
            if not effects.physical(f"Press {name}", {}): wrong.append(f"{code}: a spoken yes presses {name}")
    if code != "en" and (tongue.say(effects.LOOK) == effects.LOOK or tongue.say(effects.SUMS) == effects.SUMS): wrong.append(f"{code}: not in his language")
tongue.use("en")
import results as _results
_m1 = _results.merge([_results.Item("k1", "Kettle", price=20.0, money="$", rating=4.5, reviews=None)],
                     [_results.Item("k1", "Kettle", price=20.0, money="$", rating=4.5, reviews=120)])
if _m1[0].reviews != 120: wrong.append(f"merge dropped reviews when rating already present: {_m1[0].reviews!r}")
_m2 = _results.merge([_results.Item("k2", "Kettle", price=20.0, money="$", rating=None, reviews=120)],
                     [_results.Item("k2", "Kettle", price=20.0, money="$", rating=4.5, reviews=None)])
if (_m2[0].rating, _m2[0].reviews) != (4.5, 120): wrong.append(f"merge clobbered reviews when filling rating: {(_m2[0].rating, _m2[0].reviews)!r}")
print(*wrong, sep="\n")
print(f"{len(ASK) + len(FREE) - len(wrong)}/{len(ASK) + len(FREE)}")
sys.exit(bool(wrong))
