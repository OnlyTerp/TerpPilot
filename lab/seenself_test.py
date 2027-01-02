"""What the program saw to itself counts, whatever stands in front, and three small things a day of work brought up. Through the whole app with a scripted brain, like forget_test.py.

    python lab/seenself_test.py        no model, no window, no sound
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "src")]
import forget_test as whole
from forget_test import OUT, app, check, tell
import memory, reflex, results

# "Delete the file old build on my desktop": the yes was given and the file is in the Recycle Bin, but no window showed it before or after
for name in ("downloads", "documents"): (OUT / "files" / name).mkdir(parents=True, exist_ok=True)
a, b = OUT / "files/downloads/report.pdf", OUT / "files/documents/report.pdf"; a.write_text("report")
s = whole.session()
r = tell(s, "move the report to documents", dict(do="sys", act="find", words="report"), dict(do="sys", act="file", n=1, how="move", to="documents"), end=dict(do="done", expect=[dict(gone="report.pdf")], say="The report is in Documents."))
check("a file that was moved, with a check that no window can prove: he hears that it is done", b.exists() and not a.exists() and r[:2] == ("done", "The report is in Documents."), r)

# A row without a name, as the sheet and folder windows of some programs have one, made every short command there wait for the brain
rows = [dict(id=1, role="Button", at=(0, 0, 9, 9)), dict(id=2, role="Button", label=None, at=(0, 9, 9, 18)), dict(id=3, role="Button", label="Show more", at=(0, 18, 9, 27))]
try: got = reflex.in_full("click show more", "show more", rows)
except KeyError as e: got = repr(e)
check("a control without a name does not stop the others from being found", got == "show more", got)

# Three shops in three windows were compared, and then: "Which one is the cheapest?" It gave the cheapest thing of the shop in front
web, shops = Fake(tap=1, app="chrome.exe"), lambda ago: results.Results(Fake(terppilot=Fake(compared=time.monotonic() - ago)))
check("the cheapest of what was compared is not looked up in the page in front", shops(20).quick("which one is the cheapest", web) is None)
check("on this page means this page", shops(20).quick("which one is the cheapest on this page", web))
check("and later it is about the page again", shops(400).quick("which one is the cheapest", web) and results.Results(Fake()).quick("which one is the cheapest", web))

# "Open the brawl folder in my documents": the brain once stopped at Documents and called it done. Learned, that was the answer for good
opens = lambda name: dict(path=[dict(do="open", name=name)])
check("half of what he asked for is no way to it", not memory.arrives("open the brawl folder in my documents", opens("Documents")))
for goal, name in {"open my documents folder": "Documents", "open the brawl folder": "Brawl", "open my mail": "Outlook", "open the folder with my recordings": "Clips"}.items():
    check(f"still a way: {goal}", memory.arrives(goal, opens(name)))
check("nor where more was done than opening", memory.arrives("open the brawl folder in my documents", dict(path=[dict(do="open", name="Documents"), dict(do="click", name="brawl")])))

# He begins his sentence in the last second before a quiet call ends
ends = []; s.after_silence = ends.append; s.state, s.idle, s.mode = "live", app.BRIEF, ""; ears, s.ears = s.ears, Fake(talking=True)
def quiet(n): ends.clear(); s.moved = s.his = time.time() - n; s.limits(); return list(ends)
check("he is speaking just then: the call stays", quiet(app.BRIEF + 3) == [], ends)
check("a television that talks on and on does not keep it open", len(quiet(app.BRIEF + 60)) == 1, ends)
s.ears = Fake(talking=False); check("and in silence it ends as before", quiet(app.BRIEF + 3) == ["Nobody spoke, so I hung up."], ends)
s.state, s.idle, s.ears = "off", 0, ears

# "No, make that thirty": the brain called the new timer "timer"
for name, want in {"timer": "Okay, I cancelled the timer.", "pasta timer": "Okay, I cancelled the pasta timer.", "pasta": "Okay, I cancelled the pasta timer."}.items():
    made = tell(s, "remind me when it is time", {"do": "timer", "minutes": 30, "for": name}); r = tell(s, "cancel the timer"); check(f"cancelled, called {name!r}", want in r[1], (made, r))

# "Forget that", right after a note: only "Nothing is running", and the note stayed
def forgets(words_="forget that"): n = len(whole.seen); s.written(words_); until(lambda: any(m["t"] == "result" or m["t"] == "note" for m in whole.seen[n:]), 6); time.sleep(.3); return [m.get("text") for m in whole.seen[n:] if m["t"] in ("result", "note")]
until = whole.until; FACT = "My Steam page goes live on March 3"; note = lambda: tell(s, "remember that my Steam page goes live on March 3", dict(do="remember", note=FACT))
note(); had = list(s.notes.all()); got = forgets(); check("forget that: the note he has just given is gone, and he hears which", FACT in had and FACT not in s.notes.all() and "Steam page" in " ".join(map(str, got)), (had, s.notes.all(), got))
got = forgets(); check("once more: nothing else goes, and it does not come back", FACT not in s.notes.all() and "Nothing is running" in got, (s.notes.all(), got))
note(); tell(s, "when does my steam page go live", end=dict(do="answer", say="On March 3.")); forgets("forget it"); check("also after a question about it", FACT not in s.notes.all(), s.notes.all())
note(); tell(s, "volume 60"); got = forgets(); check("something else was done since: that is not taken back, and the note stays", FACT in s.notes.all() and whole.HIS[0] == 60, (s.notes.all(), whole.HIS, got))
note(); forgets("stop"); check("a stop forgets nothing", FACT in s.notes.all(), s.notes.all())

r = tell(s, "go to documents and tell me about the fridge", end=dict(do="done", expect=[dict(gone="fridge")], say="It is cold."))
check("without a single step the same words prove nothing", r[0] != "done", r)

repo_root = str(Path(__file__).resolve().parents[1])
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)
from addons.trace import addon as trace_addon
shell_label = "Terminal 1, cmd Use Alt+F1 for terminal accessibility help"
panel_win = Fake(app="Code.exe", term=None, text="Hide Panel (Ctrl+J)\n\nError: Cannot find module missing-package\n\n" + shell_label,
                 rows={1: dict(role="Edit", label=shell_label, focused=True)}, read=lambda: None)
tr = trace_addon.Addon(Fake(step=lambda *a, **k: None))
panel_lines = tr.panel(panel_win, shell_label)
panel_said = tr.terminal_error(panel_win)
check("trace panel reads terminal lines when Hide Panel is on the first line", panel_lines == ["Error: Cannot find module missing-package"] and "missing-package" in panel_said, (panel_lines, panel_said))

s.close(); failed = whole.soak.failed
print("FAILED: " + ", ".join(failed) if failed else "seenself: all good", flush=True)
import os; os._exit(bool(failed))
