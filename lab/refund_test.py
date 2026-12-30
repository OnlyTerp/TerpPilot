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
import app, words
edit = lambda label, value: dict(role="Edit", label=label, value=value)
button = dict(role="Button", label="Refund customer")
for boxes, head, back in (([edit("Amount", "74.10"), edit("Return number", "R610")], "Refund customer: 74.10?", "Amount 74.10, Return number R610"), ([edit("Note", "sorry")], "Refund customer?", "Note sorry"), ([], "Refund customer?", ""),
        ([edit("Amount", "74.10"), edit("Total refund", "80")], "Refund customer?", "Amount 74.10, Total refund 80")):
    what = "Refund customer" + (f': "{boxes[-1]["value"]}"' if boxes else "")
    c = effects.card(what, button, boxes + [button], "Order 1012", "", "Order total: $99.00", False, "click", "Refund customer")
    q = app.Session.question(Fake(terppilot=None), what, "", c)
    if c.get("head") != head or c.get("back", "") != back or len(c["lines"]) != len(boxes) or c.get("body") or back not in q or "99" in f"{c} {q}" or not words.puts(q, what): wrong.append(f"{head}: {c} | {q}")
print(*wrong, sep="\n")
print(f"{len(ASK) + len(FREE) - len(wrong)}/{len(ASK) + len(FREE)}")
sys.exit(bool(wrong))
