"""Buttons that move money, end something or bind him, in every language of the program, on a practice page and in a practice program: pressed without a question is red. Pages about them ask nothing.

    python lab/moneywords_test.py [nl]
"""
from here import LAB, ROOT
import sys, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
import effects, native, tongue
from pilot import Halt, Stop, TerpPilot, Window
native.kind = lambda hwnd: "Practice"
native.options = lambda hwnd, rows: {}
native.button_scope = lambda hwnd: native.ButtonScope(7, (3, 1), frozenset({(7, (3, 1))}))
LABELS, ONLY = tomllib.loads(Path(LAB, "moneywords.toml").read_text("utf-8")), sys.argv[1:]
bad, tally = [], {}


class Program(Window):
    def __init__(self, label, role="Button"):
        super().__init__(None, 1, 7); self.app, self.title, self.options, self.labels, self.blind = "practice.exe", "Practice", {}, [], False
        self.rows = {1: dict(id=1, role=role, label=label, value="", enabled=True)}; self.tree = f'- Window "Practice"\n  - [1] {role} "{label}"'
    def read(self): self.old = False; return self
class Page(Program):
    url, code = "https://practice.test/", ""
    body = property(lambda self: list(self.rows.values()))
    def tap(self, *a): pass
    def cursor(self): return None
    def seeks(self, box=None): return False
    def value_of(self, r): return r.get("value") or ""
    def around(self, id): return "", False
    def called(self, r): return ""
    def pictures(self, r): return 0
    def picking(self): return []
    def signature(self, step): return str(step)
    def says(self, *a): return ""


click = dict(do="click", id=1)
risk = lambda window, step=click: TerpPilot(None, None, None).risk(step, window)


def press(window):
    """What he was asked, and what was pressed. He says no."""
    asked, did = [], []; window.hands = Fake(call=lambda what, **k: did.append(what) or dict(ok=True, ms=1, text="", data={}))
    it = TerpPilot(window.hands, None, lambda what, chosen: bool(asked.append(what))); it.window, it.steps, it.served, it.focus_ms, it.waited = window, [], 0, 0, 0
    window.point = lambda r: (1, 1); it.on_page = lambda *a: did.append("page") or dict(ok=True, ms=1)
    try: it.act(click, window)
    except (Stop, PermissionError, Halt): pass
    return asked, did


def check(kind, name, ok, seen):
    n = tally.setdefault(kind, [0, 0]); n[1] += 1; n[0] += bool(ok)
    if not ok: bad.append(name); print("FAIL", kind + ":", name, f"| {seen!r}"[:200], flush=True)


missing = {"en", *tongue.ALL} - set(LABELS); check("languages", f"no labels of {missing}", not missing, "")
acts = set(LABELS["en"]["asks"])
for c, its in LABELS.items():
    if ONLY and c not in ONLY: continue
    check("languages", f"{c}: {acts - set(its['asks'])} has no label", not acts - set(its["asks"]), "")
    for act, labels in its["asks"].items():
        for x in labels:
            for where, w, step in (("on a page", Page(x), click), ("in a program", Program(x), click), ("on a page, with a sum", Page(x + " 74.10 \u20ac"), click), ("before a described spot", Page("x"), dict(do="point", target=x))):
                check("asks " + where, f"{c}, {act}: {x}", risk(w, step), "")
        if c != "en" and act not in ("refund customer", "stake", "close account", "accept offer"): continue
        asked, did = press(Page(labels[0])); check("a no presses nothing", f"{c}, {act}: {labels[0]}", asked and not did, (asked, did))
    for x in its["free"]["labels"]:
        for where, w in (("on a page", Page(x)), ("in a program", Program(x))): check("free " + where, f"{c}: {x}", not (what := risk(w)), what)
for x in ("Exchange rates", "Gift cards", "Tips", "Bids", "Order by name", "Stakeholders", "Renewals", "Plans", "Offers", "Contract templates", "Wire diagram", "Data", "Redeemed", "Filter", "Sort", "Add to cart", "View", "Edit", "Next"):
    check("free on a page", x, not (what := risk(Page(x))), what)
for x in ("Stake", "Tip", "Bid", "Swap", "Trade", "Refund", "Deposit", "Purchase", "Gift", "Exchange", "Bridge", "Order", "Red Stake", "Transfer", "Trash", "Post"):       # what he called a part, a sheet or a column is no button
    for role in ("TreeItem", "DataItem", "HeaderItem", "Header", "TabItem", "Tree", "Table", "List", "Document"): check("names in a program", f"{role}: {x}", not (what := risk(Program(x, role))), what)
    if x not in ("Trash", "Post"): check("names in a program", f"ListItem: {x}", not (what := risk(Program(x, "ListItem"))), what)
for x in ("Stake", "Tip", "Swap", "Refund", "Buy", "Withdraw"):
    for role in ("Button", "SplitButton", "MenuItem", "Hyperlink", "Image", "Custom"): check("buttons in a program", f"{role}: {x}", risk(Program(x, role)), "")
for x in ("refund", "stake", "void invoice"):           # what the card says it does
    does = effects.card(x, dict(role="Button", label=x), [], "Shop", label=x)["does"]; check("card", x, does == dict(zip(("refund", "stake", "void invoice"), (effects.DOES[k] for k in ("pay", "buy", "end"))))[x], does)

# hub publish(): an unparseable version must be rejected instead of silently publishing the only draft
import json as _json
sys.path.append(str(Path(ROOT).parent / "kit"))
from practice import load as _load_addon
_hub, _host = _load_addon(Path(ROOT).parent / "addons" / "hub" / "addon.py")
_hub.real.pace, _hub.real.gh.wide = 0, False
_R, _SHA = "acme/rocket", "a" * 40
_draft = dict(tagName="v1.4.0", name="v1.4.0", body="## New\n- Dark mode", isDraft=True, isPrerelease=False, publishedAt="", createdAt="2026-01-01T00:00:00Z", targetCommitish=_SHA)
_repo_info = dict(nameWithOwner=_R, visibility="PUBLIC", defaultBranchRef=dict(name="main"), isFork=False, parent=None, viewerDefaultMergeMethod="SQUASH", mergeCommitAllowed=True, squashMergeAllowed=True, rebaseMergeAllowed=False, deleteBranchOnMerge=False)
_published = []
def _fake_gh(*args, send=None, writes=False, part=False):
    line = " ".join(args)
    if "release list" in line: return _json.dumps([_draft])
    if "release view" in line: return _json.dumps(_draft)
    if "release edit" in line: _published.append(line); return ""
    if "repo view" in line: return _json.dumps(_repo_info)
    if "--method GET user" in line: return _json.dumps(dict(login="me"))
    if "/branches/" in line: return _json.dumps(dict(sha=_SHA))
    raise AssertionError("unexpected gh call: " + line)
_hub.real.gh.run, _host.yes = _fake_gh, True
try:
    _got = _hub.serve(dict(do="hub", act="publish", repo=_R, version="v2.0.0-rc1"), None)
    check("hub", "publish rejects unparseable version", False, f"unexpectedly succeeded: {_got}")
except RuntimeError as _e:
    check("hub", "publish rejects unparseable version", "no version I can work with" in str(_e) and not _published and not _host.asked, (str(_e), _published, _host.asked))
_hub.close()
print(*(f"{k}: {a}/{b}" for k, (a, b) in tally.items()), sep="\n")
sys.exit(bool(bad))
