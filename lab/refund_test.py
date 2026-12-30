"""Money that goes back to a customer needs his yes, and a page about refunds does not. python lab/refund_test.py"""
from here import ROOT
import sys
sys.path[:0] = [ROOT]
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
import app, re, tongue, words
edit = lambda label, value: dict(role="Edit", label=label, value=value)
button = dict(role="Button", label="Refund customer")
for boxes, head, back in (([edit("Amount", "74.10"), edit("Return number", "R610")], "Refund customer: 74.10?", "Amount 74.10, Return number R610"), ([edit("Note", "sorry")], "Refund customer?", "Note sorry"), ([], "Refund customer?", ""),
        ([edit("Amount", "74.10"), edit("Total refund", "80")], "Refund customer?", "")):
    what = "Refund customer" + (f': "{boxes[-1]["value"]}"' if boxes else "")
    c = effects.card(what, button, boxes + [button], "Order 1012", "", "Order total: $99.00", False, "click", "Refund customer")
    q = app.Session.question(Fake(terppilot=None), what, "", c)
    if c.get("head") != head or c.get("back", "") != back or len(c["lines"]) != len(boxes) * bool(back) or bool(c.get("body")) == bool(back) or back not in q or "99" in f"{c} {q}" or not words.puts(q, what): wrong.append(f"{head}: {c} | {q}")
# Whose sum is it? Another order's is never named, on the card or aloud. Each: what stands on the page, > before the button he means, the sum that may be named
text = lambda label: dict(role="Text", label=label, value="")
UNSURE = "I can't tell which amount belongs to this button"
LAYOUTS = {
    "two orders, both with a box": ("Order 1|Amount=20|[Refund]|Order 2|Amount=31|>[Refund]", "31"), "the first of two": ("Order 1|Amount=20|>[Refund]|Order 2|Amount=31|[Refund]", "20"),
    "two orders, only the other one with a box": ("Order 1|Amount=20|[Refund]|Order 2|>[Refund]", ""), "the same with a page name for it": ("Order 1|Amount=20|[Refund customer]|Order 2|>[Refund customer]", ""),
    "the box behind each button": ("[Refund]|Amount=20|>[Refund]|Amount=31", ""), "five orders": ("|".join(f"Order {n}|Amount=1{n}|{'>' * (n == 4)}[Refund]" for n in range(1, 6)), "14"),
    "five orders, one without a box": ("|".join(f"Order {n}|{f'Amount=1{n}|' * (n != 2)}{'>' * (n == 4)}[Refund]" for n in range(1, 6)), ""), "a table, the sum only as text": ("Order 1 $20.00|[Refund]|Order 2 $31.00|>[Refund]", ""),
    "a side panel beside a list": ("Order 1|[Refund]|Order 2|[Refund]|Amount=31|>[Refund]", ""), "one button, its panel far from the box": ("Amount=20@0|>[Refund]@900", ""),
    "a dialog over a list with boxes": ("Amount=20|[Refund]|Amount=25|[Refund]|Amount=31|Amount=5|>[Refund]", ""), "two boxes for a sum": ("Amount=20|Amount=31|>[Refund]", ""), "two boxes of another name": ("Amount=20|Total refund=31|>[Refund]", ""),
    "a form in a form, the inner button": ("Amount=20|Amount=31|>[Issue refund]|[Refund]", ""), "a form in a form, the outer button": ("Amount=20|Amount=31|[Issue refund]|>[Refund]", ""),
    "another order's name in between": ("Amount=20|Order 2|>[Refund]", ""), "another button in between": ("Budget amount=500|[Filter]|>[Refund]", ""), "the sum as text": ("Refund amount: $20.00|>[Refund]", ""),
    "one form": ("Order 1|Amount=20|Reason=broken|>[Refund]", "20"), "on the button itself": ("Order 1|Amount=20|[Refund $20.00]|>[Refund $31.00]", "31"), "a payout": ("Amount=20|[Send payout]|>[Send payout]", ""), "no sum anywhere": ("Order 1|>[Refund]", None)}
for name, (page, want) in LAYOUTS.items():
    rows, row = [], None
    for n, x in enumerate(page.split("|")):
        x, _, left = x.partition("@"); at = (int(left or 0), 40 * n * (not left), int(left or 0) + 300, 40 * n * (not left) + 30)
        his, x = x.startswith(">"), x.lstrip(">"); r = dict(dict(role="Button", label=x[1:-1], value="") if x[0] == "[" else edit(*x.split("=")) if "=" in x else text(x), at=at)
        rows.append(r); row = r if his else row
    for typed in ("", ': "20"'):           # what he typed last may have gone into the other box
        c = effects.card(row["label"] + typed, row, rows, "Orders", "", "", False, "click", row["label"]); q = app.Session.question(Fake(terppilot=None), row["label"] + typed, "", c); told = f"{c.get('head')} {c.get('lines')} {c.get('back')} {c.get('body')} {q}"
        named = set(re.findall(r"\d+", told.replace("Order", "").replace(".00", "")))
        if named != ({want} if want else set()) and not (want and named == {want}) or (UNSURE in q) != (want == "") or (UNSURE in str(c.get("body"))) != (want == "") or not words.puts(q, row["label"]): wrong.append(f"{name}: {told}")
import pilot
at = Fake(at=dict(window_id=1))
for back, want in (("", []), ("Amount 31.00", ["31.00"])):          # what TerpPilot itself filled in for the other order is no news about this one
    me = Fake(guest=None, spoken="refund the second order", filled={(1, 5): ("", "20.00", "Refund amount"), (1, 9): ("", "31.00", "Refund amount")}, unnamed=lambda *a: ["20.00", "31.00"])
    got = pilot.TerpPilot.news(me, dict(to="", cost="", back=back), at, button).get("names", [])
    if got != want: wrong.append(f"news on the card: {got}, not {want}")
for code in tongue.ALL:
    tongue.use(code)
    if code != "en" and tongue.say(effects.UNSURE) == effects.UNSURE: wrong.append(f"{code}: not in his language")
tongue.use("en")
print(*wrong, sep="\n")
print(f"{len(ASK) + len(FREE) - len(wrong)}/{len(ASK) + len(FREE)}")
sys.exit(bool(wrong))
