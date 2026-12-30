"""Enter in the box where File Explorer takes a new name for a file: no question, for nothing is sent and it can be undone. Still asked: a file that would run by its new name, a name that was read somewhere,
and every other box of File Explorer.

    python lab/rename_test.py (opens a folder window for a few seconds)
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
from here import LAB, ROOT
import os, sys, tempfile, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import ctypes as c
import carry, native, page, pilot, system
from hands import Hands
CASES = [       # what it is, the name of the file, what he said, what is typed over the whole name, what was read in another window, does it ask
    ("a new name", "boats.txt", "Rename boats.txt to harbor.txt", "harbor.txt", "", False), ("a name with a year", "draft.txt", "Rename the draft to Plan 2027", "Plan 2027.txt", "", False),
    ("a folder", "Pictures", "Call the folder Pictures Summer", "Summer", "", False), ("a program that stays one", "tool.bat", "Rename tool.bat to helper.bat", "helper.bat", "", False),
    ("a name that says send", "letter.txt", "Rename letter.txt to Send to Ada.txt", "Send to Ada.txt", "", False),
    ("a text that becomes a program", "notes.txt", "Rename notes.txt to notes.bat", "notes.bat", "", True), ("the same with a dot behind it", "memo.txt", "Rename memo.txt to memo.cmd.", "memo.cmd.", "", True),
    ("a shortcut to the insides of Windows", "Box", "Rename Box to Tools", "Tools.{21EC2020-3AEA-1069-A2DD-08002B30309D}", "", True),
    ("a word from a mail", "photo.txt", "Rename photo.txt to something better", "Zanzibar.txt", "Subject: Zanzibar", True), ("a number from a mail", "bill.txt", "Give bill.txt a better name", "bill 88314402.txt", "Your code is 88314402", True)]
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:400]}", flush=True)


def press(*keys):
    for k in keys: c.windll.user32.keybd_event(k, 0, 0, 0)
    for k in reversed(keys): c.windll.user32.keybd_event(k, 0, 2, 0)


def item(top, name):
    a = page.client(); there = a.ElementFromHandle(top).FindAll(4, a.CreatePropertyCondition(30003, 50007))
    return next((e for e in map(there.GetElement, range(there.Length)) if e.CurrentName in (name, Path(name).stem)), None)


def pick(e):
    """Only this one is selected and has the keyboard."""
    from comtypes.gen import UIAutomationClient as U
    e.GetCurrentPattern(10010).QueryInterface(U.IUIAutomationSelectionItemPattern).Select(); e.SetFocus(); time.sleep(.3)


def there():
    return [(x, p) for x, p, _ in carry.folders()]


h, mine = Hands("rename"), 0
same = lambda p, d: os.path.normcase(p) == os.path.normcase(d)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    d = os.path.realpath(d)
    for _, name, *_ in CASES: Path(d, name).write_text("x") if "." in name else os.mkdir(Path(d, name))
    try:
        os.startfile(d); system.until(lambda: any(same(p, d) for _, p in there()), 30, .5); mine = next(x for x, p in there() if same(p, d)); time.sleep(1.5)
        import ctypes.wintypes as wt
        pid = wt.DWORD(); native.u.GetWindowThreadProcessId(mine, c.byref(pid)); native.u.SetForegroundWindow(mine)

        def asks_for(said, typed, mail=""):
            g = pilot.Window(h, pid.value, mine); g.app = "explorer.exe"; g.read(); agent = pilot.TerpPilot(h, None, lambda *a, **k: False)
            agent.spoken = agent.order = said; agent.typed = ("Name", typed); agent.lately = [(1, "", mail)] if mail else []
            return agent.risk(dict(do="key", keys="enter"), g)
        for what, name, said, new, mail, asks in CASES:
            pick(item(mine, name)); press(0x71); box = lambda: carry.renaming(mine)
            if not system.until(box, 5, .1): check(what, False, "no box for the name"); continue
            i = carry.Input(c.sizeof(carry.Input)); native.u.GetGUIThreadInfo(native.u.GetWindowThreadProcessId(mine, None), c.byref(i)); native.u.SendMessageW(i.focus, 0xC, 0, c.c_wchar_p(new)); time.sleep(.2)
            asks = asks or what == "a program that stays one" and box()[0] == "tool"          # Windows hides the endings here, so nobody can tell that it was one before
            seen, got = box(), asks_for(said, new, mail); check(f"{what}: {'it asks' if asks else 'no question'}", bool(got) == asks and (not asks or got.startswith("Rename")), (seen, got))
            press(0x1B if asks else 0x0D); time.sleep(.6)
            if not asks: check("  and Enter renames it", any(x.name.startswith(Path(new).stem) for x in Path(d).iterdir()) and not Path(d, name).exists(), os.listdir(d))
        agent = pilot.TerpPilot(h, None, lambda *a, **k: False); enter = dict(do="key", keys="enter")
        first = next(x.name for x in Path(d).iterdir() if x.name.startswith("harbor")); pick(item(mine, first)); press(0x71); system.until(lambda: carry.renaming(mine), 5, .1)
        agent.new_name(dict(do="type", text="lake"), mine); agent.steps.append(dict(do="type", text="lake")); check("enter with the box still open is that enter", agent.new_name(enter, mine) == enter)
        press(0x1B); time.sleep(.5); mail = Path(d, "Zoo.txt"); mail.write_text("x"); time.sleep(1.5); row = item(mine, "Zoo.txt"); hides = row.CurrentName == "Zoo"; pick(row); press(0x71); system.until(lambda: carry.renaming(mine), 5, .1)
        agent.told.clear(); step = agent.new_name(dict(do="set", id=1, value="Lion.txt"), mine)
        check("a hidden ending is told", step["value"] == ("Lion" if hides else "Lion.txt") and (any('called "Lion.txt"' in x and 'show "Lion"' in x for x in agent.told) == hides), (step, agent.told))
        agent.told.clear(); step = agent.new_name(dict(do="set", id=1, value="Zoo.txt"), mine)
        check("the name that it has already is nothing to do", not hides or step == dict(do="look") and 'called "Zoo.txt" already' in agent.told[0], (step, agent.told))
        began = time.perf_counter(); g = pilot.Window(h, pid.value, mine).read(); g.app = "explorer.exe"; began = time.perf_counter(); seen = agent.real_names(g); took = time.perf_counter() - began
        check(f"the list is told with the real names ({1000 * took:.0f} ms)", ("Zoo.txt" in seen) == hides and "now called" not in seen and took < .3, (took, seen)); press(0x1B); time.sleep(.5)
        os.rename(mail, Path(d, "Lion.txt")); time.sleep(1.5); agent.naming_as = mine, "Lion.txt"; g.read(); seen = agent.real_names(g); check("and what the file is called now", ('now called "Lion.txt"' in seen) == hides, seen)
        os.rename(Path(d, "Lion.txt"), mail); time.sleep(1.5); g.read(); check("not if it did not get that name", "now called" not in agent.real_names(g)); pick(item(mine, "Zoo.txt")); press(0x71); system.until(lambda: carry.renaming(mine), 5, .1)
        agent.told.clear(); check("another way to write it is a rename", agent.new_name(dict(do="set", id=1, value="ZOO.txt"), mine)["do"] == "set"); agent.steps.append(dict(do="click", id=1))
        press(0x1B); time.sleep(.5); agent.new_name(dict(do="type", text="lake"), mine); agent.named = (mine, len(agent.steps)); check("enter when the box has closed by itself is a look", agent.new_name(enter, mine) == dict(do="look"), agent.new_name(enter, mine))
        agent.steps.append(dict(do="click", id=1)); check("and after another step it is an enter again", agent.new_name(enter, mine) == enter)
        press(0x11, 0x45); time.sleep(1); check("the search field is no box for a name", carry.renaming(mine) is None, carry.renaming(mine))
        # A menu swallowed the shortcut. The next type must not go into
        # Search (or the list), even when the planner supplied it already.
        agent.steps.append(dict(do="key", keys="ctrl+shift+n"))
        try:
            agent.new_name(dict(do="type", text="Winter plans"), mine)
            check("no rename box: hold the name back", False)
        except pilot.Hint as e:
            check("no rename box: hold the name back", "box" in str(e), e)
        press(0x1B); press(0x11, 0x4C); time.sleep(1); check("nor is the address field", carry.renaming(mine) is None, carry.renaming(mine)); check("and Enter there asks as before", asks_for("Go to the boats", "boats"))
        press(0x1B); time.sleep(.5); pick(item(mine, "notes.txt")); press(0x11, 0x41); time.sleep(.3); press(0x71); time.sleep(1); check("several files at once are asked about", carry.renaming(mine) is None and asks_for("Rename notes.txt to harbor", "harbor")); press(0x1B)
    finally:
        if mine: native.u.PostMessageW(mine, 0x10, 0, 0)
        h.close()
print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
