"""However long the instructions get, Claude starts and has every letter of them. Windows starts no program whose command line is longer than 32,767 characters: in 0.4.0 one more
add-on was enough, and the bar said that it could not start. The program behind it is a stand-in here; the command line and its limit are the real ones.

    python lab/told_test.py             no model
    python lab/told_test.py real        and once with the real Claude, on your plan: two questions about instructions of 60,000 characters
"""
import hashlib, json, os, subprocess, sys, tempfile, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
if "as-claude" in sys.argv:             # says what it was told, once it is asked, and again when it is asked again
    a = sys.argv; told = a[a.index("--system-prompt") + 1] if "--system-prompt" in a else None
    if "die" in os.environ.get("STAND_IN", "") and not Path(os.environ["STAND_IN_MARK"]).exists(): Path(os.environ["STAND_IN_MARK"]).write_text("x"); sys.exit(1)
    if told is None: told = Path(a[a.index("--system-prompt-file") + 1]).read_bytes().decode("utf-8")
    for line in sys.stdin:
        print(json.dumps(dict(type="system", subtype="init")), flush=True); print(json.dumps(dict(type="result", result=hashlib.sha256(told.encode()).hexdigest() + f" {len(told)}")), flush=True)
    sys.exit()

os.environ["TEMP"] = os.environ["TMP"] = tempfile.tempdir = tempfile.mkdtemp(prefix="told-")
TOP = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(TOP / "src" if (TOP / "src").is_dir() else TOP)); import brain, accounts
failed = []; popen = subprocess.Popen; lines = []
def check(what, ok, got=""): print("ok   " if ok else "FAIL ", what, "" if ok else f"  {str(got)[:300]}"); ok or failed.append(what)
def left(): return sorted(p.name for p in Path(tempfile.gettempdir()).glob("terppilot-told-*"))
def mark(s): return hashlib.sha256(s.encode()).hexdigest() + f" {len(s)}"
def stand_in(cmd, **k): lines.append(len(subprocess.list2cmdline(cmd))); return popen([sys.executable, __file__, "as-claude", *cmd[1:]], **k)


if "real" not in sys.argv:
    accounts.program = lambda name: "claude.exe"; brain.subprocess = type("S", (), dict(vars(subprocess), Popen=staticmethod(stand_in)))
    short, long = "Be brief.\nSay \"ok\".", ("Line with \"quotes\", a \\ and Umlaute: äöü €, 日本. \r\n\n" * 1400)[:60000]
    b = brain.ClaudeBrain("m", short); check("short instructions stand in the command line, as before", b.paper is None and left() == [] and b.ask("x")["text"] == mark(short)); b.close()
    for n in (24_500, 32_252, 33_500, 60_000):
        b = brain.ClaudeBrain("m", long[:n]); there = left(); a = b.ask("x")["text"]
        check(f"{n} characters: it starts and has every letter of them", a == mark(long[:n]), a); check("     the file is gone as soon as it has spoken, and the line stays short", len(there) == 1 and left() == [] and lines[-1] < 1000, (there, left(), lines[-1]))
        check("     and it goes on", b.ask("y")["text"] == a); b.close()
    os.environ.update(STAND_IN="die", STAND_IN_MARK=str(Path(tempfile.gettempdir()) / "mark")); b = brain.ClaudeBrain("m", long); a = b.ask("x")["text"]
    check("it dies at the start, once: the new one has them too, and no file is left", a == mark(long) and left() == [], (a, left())); b.close(); os.environ.pop("STAND_IN")
    b = brain.ClaudeBrain("m", long); b.close(); check("closed before anybody asked: no file is left", left() == [], left()); b = brain.ClaudeBrain("m", long); b.kill(); check("ended before anybody asked: the same", left() == [], left()); b.close()
    old, new = (Path(tempfile.gettempdir()) / f"terppilot-told-{x}.txt" for x in ("old", "new")); [p.write_text("x") for p in (old, new)]; os.utime(old, (time.time() - 90000,) * 2)
    b = brain.ClaudeBrain("m", long); b.close(); check("one that was left behind yesterday goes, one that somebody may still need stays", left() == [new.name], left())
    if str(TOP) not in sys.path: sys.path.insert(0, str(TOP))
    import terminal as terminal_mod
    from types import SimpleNamespace
    from addons.terminal import addon as terminal_addon
    ta = terminal_addon.Addon(SimpleNamespace())
    win1 = SimpleNamespace(term=terminal_mod.Shown("PS C:\\code\\app> git log", " ; rm -r C:\\")); win1.read = lambda: win1
    out1 = ta.serve(dict(do="terminal", act="explain"), win1)
    check("explain includes command text standing behind the cursor", "I would not type that one for you." in out1 and "whole drive" in out1, out1)
    win2 = SimpleNamespace(term=terminal_mod.Shown("PS C:\\code\\app> ", "rm -r build")); win2.read = lambda: win2
    try:
        out2 = ta.serve(dict(do="terminal", act="explain"), win2)
    except RuntimeError as e:
        out2 = f"ERROR: {e}"
    check("explain handles command standing entirely behind the cursor", "deletes build" in out2, out2)
else:
    word = "\n\nThe password of the day is marmalade. When asked for it, answer with that word only."
    for name, text in (("2,000", "You are a test. " * 120 + word), ("60,000", "You are a test. " * 3750 + word)):
        t = time.time(); b = brain.ClaudeBrain(brain.DEFAULT, text); a = [b.ask("What is the password of the day?") for _ in range(2)]
        check(f"the real Claude with {name} characters of instructions", all("marmalade" in x["text"].lower() for x in a) and left() == [], (a, left())); print("     first words after", [x["first"] for x in a], "ms"); b.close()
print("all good" if not failed else f"FAILED: {'; '.join(failed)}"); sys.exit(bool(failed))
