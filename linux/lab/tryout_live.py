"""A command is asked about, agreed to and taken back, with the whole program but its windows: python lab/tryout_live.py

It makes a home folder of its own in yours, and nothing outside of that is touched. The brain answers from a list, and the voice only writes down what it would say.
Not as root: the copy on which a command is tried is made by the kernel, for ordinary users.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent.parent / "tests")]
COMMANDS = {"tidy up my pictures": "mv ~/Desktop/*.png ~/Pictures/", "delete my old papers": "rm -r ~/Documents/old", "put the new list over the old one": "cp ~/Desktop/list.txt ~/Documents/list.txt",
            "how many files are on my desktop": "ls ~/Desktop | wc -l", "get the weather": "curl -s -m 2 https://example.invalid/w > ~/weather.txt", "copy my pictures to the shared folder": "cp ~/Pictures/* /tmp/"}
bad = 0


def ok(what: str, fine: object) -> None:
    global bad
    bad += not fine
    print(f"   {'ok ' if fine else 'BAD'} {what}", flush=True)


def until(do, seconds: float = 15):
    end = time.monotonic() + seconds
    while not (got := do()) and time.monotonic() < end:
        time.sleep(.01)
    return got


def main() -> int:
    if os.geteuid() == 0:
        sys.exit("Not as root")
    top = Path(tempfile.mkdtemp(prefix=".terp-tryout-", dir=Path.home()))
    home = top / "ada"
    for name, text in {"Desktop/a.png": "A", "Desktop/b.png": "B", "Desktop/c.png": "C", "Desktop/list.txt": "new", "Documents/list.txt": "old", "Documents/old/one.txt": "1", "Documents/old/two.txt": "2", "Pictures/z.png": "Z"}.items():
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_text(text)
    for x in [x for x in os.environ if x.startswith(("XDG_", "TERPPILOT_"))]:
        del os.environ[x]
    os.environ["HOME"] = str(home)
    look = lambda: {str(p.relative_to(home)): p.read_bytes() if p.is_file() else None for p in home.rglob("*") if not p.relative_to(home).parts[0].startswith(".")}

    from fake import FakeDesktop, FakeScreen
    from terp import app as A, layer
    from terp.services import LinuxServices
    from terp.wiring import Parts

    class Voice:
        said: list = []
        trouble = ""
        def say(self, t): self.said.append(t)
        def __getattr__(self, name): return lambda *a, **k: None
    print("Can this PC make a copy?", layer.why_not() or "yes")
    if layer.why_not():
        return 1
    answers = [{"if": goal, "once": not after, "say": [{"do": "answer", "say": "Done."}] if after else [{"do": "run", "command": c}, {"do": "done"}]} for goal, c in [*COMMANDS.items()] for after in (0, 1)]
    (top / "brain.json").write_text(json.dumps({"answers": [answers[0], *answers]}))        # the first one is asked for twice
    services, voice = LinuxServices(), Voice()
    parts = Parts(services.settings, fake=str(top / "brain.json"), made=dict(services=services, desktop=FakeDesktop(FakeScreen()), voice=voice, keys=None))
    a = A.Assistant(parts).start()
    try:
        assert until(lambda: all(e.is_set() for e in parts.events.values()))
        a.talk()                                                # only spoken questions are said aloud
        until(lambda: a.state()["open"])
        idle = lambda: until(lambda: not a.job and a.state()["phase"] in ("asleep", "listening"))

        def ask(goal: str, yes: bool = True) -> str:
            voice.said.clear()
            print(f"\nYou:   {goal}")
            t = time.monotonic()
            a.request(goal)
            until(lambda: a.state()["phase"] == "holding" and voice.said)
            q, took = a.state()["question"], time.monotonic() - t
            print(f"Terp asks after {took * 1000:.0f} ms:\n" + "\n".join("       | " + x for x in q.splitlines()) + f"\n       aloud: {voice.said[-1]}")
            time.sleep(A.CLICK + .05)
            a.answer(yes, a.state()["asked"])
            idle()
            print(f"You:   {'yes' if yes else 'no'}\nTerp:  {a.state()['line']}")
            return q

        def undo() -> None:
            print("You:   undo that")
            a.request("undo that")
            time.sleep(.05)
            idle()
            print(f"Terp:  {a.state()['line']}")
        first = look()
        q = ask("tidy up my pictures", yes=False)
        ok("the question begins with what it does", q.startswith("It moves 3 files from Desktop to Pictures.\nRun this command:\nmv ~/Desktop/*.png ~/Pictures/\n"))
        ok("aloud, too", voice.said[0].startswith("It moves 3 files"))
        ok("after a no, nothing is different", look() == first)
        ask("tidy up my pictures")
        ok("the files are moved", sorted(p.name for p in (home / "Pictures").iterdir()) == ["a.png", "b.png", "c.png", "z.png"] and not list((home / "Desktop").glob("*.png")))
        undo()
        ok("and back", look() == first)
        ask("delete my old papers")
        ok("the folder is gone", not (home / "Documents/old").exists())
        undo()
        ok("and back", look() == first)
        ask("put the new list over the old one")
        ok("the list is another one", (home / "Documents/list.txt").read_text() == "new")
        undo()
        ok("and the old one again", look() == first)
        ask("how many files are on my desktop")
        ask("get the weather", yes=False)
        ask("copy my pictures to the shared folder", yes=False)
        ok("nothing is different at the end", look() == first)
        ok("the history knows nothing of the trials", "files from" not in json.dumps(a.history()))
    finally:
        a.close()
    ok("nothing is kept", not any((home / ".local/share/terppilot/undo").iterdir()))
    shutil.rmtree(top, ignore_errors=True)
    print("\nAll fine" if not bad else f"\n{bad} BAD")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
