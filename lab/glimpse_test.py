"""How soon is it seen that a text has arrived in a box, or that a tab is gone? And never before all of it is so. A clock and a page made up here: no window.

    python lab/glimpse_test.py"""
from here import LAB, ROOT, SCRATCH
import sys, types; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import page
from pilot import Stop
bad, n, clock = 0, 0, [0.0]
page.time = types.SimpleNamespace(perf_counter=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))


def check(what, ok, more=""):
    global bad, n
    n += 1; bad += not ok; print("ok   " if ok else "WRONG", what, more)


class Box(page.Page):
    """A box in which a letter shows so many seconds after it was typed, one every two thousandths of a second, up to a certain one."""
    def __init__(self, late, had="", most=999): self.late, self.had, self.most, self.typed, self.options, self.at = late, had, most, None, {}, dict(window_id=1); self.arrived_at = None
    def shown(self):
        if self.typed is None: return self.had
        text, at, before = self.typed; k = min(self.most, len(text), max(0, int((clock[0] - at - self.late) / .002 + 1e-6))); return before + text[:k]
    def value_of(self, r): return self.shown()
    def write(self, text, many, more=False, **k): self.typed = (text, clock[0], self.had if self.adding else ""); self.arrived_at = clock[0] + self.late + .002 * len(text)
    def chord(self, keys): pass
    def tap(self, *a, **k): pass
    def reach(self, r): return 1, 1
    def lines(self, r): return False
    def pictures(self, r): return 0
    def mark(self, r, had, mine, again=False): pass
    def elsewhere(self, r, wait=1): return False
    def got_it(self, r): return True
    def waits(self, r, had): return False
    def so_far(self, r, had): return ""
    def mixed(self, r): return False
    adding = False


row = dict(id=1, role="Edit", label="Name", web=True, el=None)
page.knobs.page_put = lambda *a: False
for do, had in (("set", ""), ("set", "old words"), ("add", "old words")):
    waits, early = [], 0
    for ms in range(5, 125, 3):
        b = Box(ms / 1000, had); b.adding = do == "add"; getattr(b, do)(row, "Ada Lovelace"); waits.append(clock[0] - b.arrived_at); early += waits[-1] < -1e-6
    mean = 1000 * sum(waits) / len(waits); check(f"{do} after {had!r}: seen soon after the last letter", max(waits) < .0101 and mean < 8, f"mean {mean:.1f} ms, at most {1000 * max(waits):.1f} ms"); check("    and never before it", not early)
for do in ("set", "add"):
    b = Box(.02, "old words", most=5); b.adding = do == "add"
    try: getattr(b, do)(row, "Ada Lovelace"); check(f"{do}: half of the text is not all of it", False)
    except Stop as e: check(f"{do}: half of the text is not all of it", True, str(e)[:60])
for do, had, text in (("add", "yes yes", "yes"), ("add", "go go", "go go go"), ("set", "Ada", "Ada")):
    b = Box(0, had); b.adding = do == "add"; getattr(b, do)(row, text); check(f"{do} {text!r} where {had!r} stood: the old text could pass for it, so not before 30 ms", clock[0] - b.typed[1] > .0299, f"{1000 * (clock[0] - b.typed[1]):.0f} ms")
b = Box(0); b.pictures = lambda r: 1; check("a text with emoji behind a picture could pass for whole when half of it is there, so it gets 30 ms as well", b.pause(row, "", ":tada: a") == .03 and b.pause(row, "", "Ada") == page.GLIMPSE)

waits = []
for ms in range(5, 200, 7):
    b, gone = Box(0), [None]
    rect = types.SimpleNamespace(left=0, right=9, top=0, bottom=9); cross = types.SimpleNamespace(CurrentBoundingRectangle=rect, CurrentClassName="TabCloseButton"); el = types.SimpleNamespace(FindAll=lambda *a: types.SimpleNamespace(Length=1, GetElement=lambda i: cross))
    page.client = lambda: types.SimpleNamespace(CreatePropertyCondition=lambda *a: None)
    def press(*a, stay=None, ms=ms):
        if stay: stay()
        gone[0] = clock[0] + ms / 1000
    b.tap = press
    page.tabs = lambda hwnd: [dict(id=1, selected=True, el=el)] * (gone[0] is None or clock[0] < gone[0]) + [dict(id=2, selected=False, el=el)]
    b.close_tab(); waits.append(clock[0] - gone[0])
check("close_tab: seen soon after it is gone, not before", -1e-6 < min(waits) and max(waits) < .0101, f"mean {1000 * sum(waits) / len(waits):.1f} ms")
page.tabs = lambda hwnd: [dict(id=1, selected=True, el=el), dict(id=2, selected=False, el=el)]
try: b.close_tab(); check("a tab that stays is not called closed", False)
except Stop as e: check("a tab that stays is not called closed", "still open" in str(e))
gone[0] = None
blink = iter([1]); page.tabs = lambda hwnd: [dict(id=1, selected=True, el=el), dict(id=2, selected=False, el=el)] if gone[0] is None or next(blink, 0) != 1 else []
try: b.close_tab(); check("tabs that cannot be read for a moment are not a tab that closed", False)
except Stop as e: check("tabs that cannot be read for a moment are not a tab that closed", "still open" in str(e))

# hub topic(): kind="issue" resolving to a pull request must fetch full PR fields
from pathlib import Path
import json as _json
sys.path.append(str(Path(ROOT).parent / "kit"))
from practice import load as _load_addon
_hub, _host = _load_addon(Path(ROOT).parent / "addons" / "hub" / "addon.py")
_hub.real.pace, _hub.real.gh.wide = 0, False
_R, _SHA = "acme/rocket", "a" * 40
_issue_pr = dict(number=42, title="Faster start", state="OPEN", author=dict(login="bob"), body="Body", comments=[], url=f"https://github.com/{_R}/pull/42")
_full_pr = dict(_issue_pr, isDraft=False, baseRefName="main", headRefName="fast", headRefOid=_SHA, additions=5, deletions=1, changedFiles=2, mergeable="MERGEABLE", mergeStateStatus="CLEAN", reviewDecision="", reviews=[], statusCheckRollup=[])
_repo_info = dict(nameWithOwner=_R, visibility="PUBLIC", defaultBranchRef=dict(name="main"), isFork=False, parent=None, viewerDefaultMergeMethod="SQUASH", mergeCommitAllowed=True, squashMergeAllowed=True, rebaseMergeAllowed=False, deleteBranchOnMerge=False)
def _fake_gh(*args, send=None, writes=False, part=False):
    line = " ".join(args)
    if "issue view 42" in line: return _json.dumps(_issue_pr)
    if "pr view 42" in line: return _json.dumps(_full_pr)
    if "repo view" in line: return _json.dumps(_repo_info)
    if "--method GET user" in line: return _json.dumps(dict(login="me"))
    if "pr comment 42" in line: return f"https://github.com/{_R}/pull/42#issuecomment-99\n"
    if "issues/comments/99" in line: return _json.dumps(dict(body="Looks good"))
    raise AssertionError("unexpected gh call: " + line)
_hub.real.gh.run = _fake_gh
try:
    _shown = _hub.serve(dict(do="hub", act="show", repo=_R, kind="issue", n=42), None)
    check("hub show with kind=issue on a PR loads full PR fields", "Pull request 42" in _shown and "2 files" in _shown, _shown)
except Exception as _e:
    check("hub show with kind=issue on a PR loads full PR fields", False, f"{type(_e).__name__}: {_e}")
_host.yes, _host.said = True, "Looks good"
try:
    _commented = _hub.serve(dict(do="hub", act="comment", repo=_R, kind="issue", n=42, text="Looks good"), None)
    check("hub comment with kind=issue on a PR does not crash after posting", "Your comment is on pull request 42." == _commented, _commented)
except Exception as _e:
    check("hub comment with kind=issue on a PR does not crash after posting", False, f"{type(_e).__name__}: {_e}")
_hub.close()
print(f"{n - bad}/{n}"); sys.exit(bool(bad))
