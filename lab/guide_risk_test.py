"""A guide warns of what a button really does, and not of a word that only stands inside a name.

    python lab/guide_risk_test.py
"""
from here import ROOT
import sys
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from guide import WARN, Lesson
good = []


def check(name, kind, *labels):
    """What he hears before he presses each of these, with a brain that thought of no warning itself."""
    wrong = []
    for label in labels:
        step = Fake(act="click", warn=None, say="Press it.", row=dict(role="Button", label=label))
        said = Lesson.careful(None, step)
        if step.warn != kind or said != (f"{WARN[kind]} Press it." if kind else "Press it."): wrong.append((label, step.warn, said))
    good.append(not wrong); print("FAIL" if wrong else "PASS", name, wrong or "", flush=True)


check("a name with bin, sell or pay in it is no more than sending", "sends", "Send to Robin", "Publish bestseller list", "Post to Payton")
check("a cabin is not a bin", None, "Submit cabin request")
check("what deletes still says so, also when it is a payment", "deletes", "Empty Recycle Bin", "Empty RecycleBin", "Empty bin", "Empty dustbin", "Delete payment")
check("what costs money still says so", "buys", "Pay now", "Check out", "Place order", "Buy it now", "Sell shares")
check("a payment that is sent is money first", "buys", "Send payment", "Send payments", "Send payout", "Send PayID", "Send via PayID", "Send paycheck", "Send paycheque")
check("more than one payment, or one paid back or ahead, is money too", "buys", "Confirm payments", "Submit payments", "Confirm repayment", "Submit repayment",
      "Submit prepayment")
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
