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
print(*wrong, sep="\n")
print(f"{len(ASK) + len(FREE) - len(wrong)}/{len(ASK) + len(FREE)}")
sys.exit(bool(wrong))
