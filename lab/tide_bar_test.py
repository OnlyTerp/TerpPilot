"""bench/tide/windows/bar.ps1 against TerpPilot's real bar: does it read the question, and press the button it is told to?
Its real window on a hidden desktop, with a question of our own in it. No model, no microphone, no mouse and no keyboard.

    TERPPILOT_LAB=tide python lab/aside.py lab/tide_bar_test.py
"""
from here import LAB, ROOT, SCRATCH
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
sys.stdout.reconfigure(encoding="utf-8")
if not os.environ.get("TERPPILOT_LAB"):
    sys.exit("run this through lab/aside.py")
import app
import app_test
import stage
OUT, BAR = Path(SCRATCH) / "tide-bar", Path(LAB).parent / "bench/tide/windows/bar.ps1"
failed = []


def check(name, ok, seen=""):
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)
    ok or failed.append(name)


def bar(what, card=""):
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(BAR), what], capture_output=True, encoding="utf-8",
                       env=os.environ | dict(TERPPILOT_CARD=card, TERPPILOT_ELECTRON=str(stage.ELECTRON)), creationflags=0x08000000, timeout=60)
    return r.returncode, r.stdout.strip() or r.stderr.strip()


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / "data/calls").mkdir(parents=True)
    server = app.Server(port=app_test.port(47671), logs=OUT / "data/calls")
    server.run()
    window = stage.shell(server.port, server.key, OUT / "data", "--test")
    if not window:
        sys.exit("Electron is missing. TERPPILOT_ELECTRON names one")
    try:
        end = time.time() + 30
        while server.socket is None and time.time() < end:
            time.sleep(.05)
        check("the bar is there", server.socket is not None)
        time.sleep(1)
        answers = lambda: [(m["yes"], m["of"]) for _, m in list(server.seen.queue) if m.get("t") == "answer"]
        check("without a question there is none to read", bar("card")[0] == 3, bar("card"))
        text = 'Hi "Ada", caf\u00e9 \u65e5\u672c * ?'
        for n, yes in enumerate((True, False)):
            of = f"card{n}"
            server.push(t="hold", what="Send this to Ada", item=text, who="control.py", of=of, by="A script, run by python.exe", to="ada@practice.test")
            time.sleep(1)
            code, said = bar("card")
            card = json.loads(said) if code == 0 else {}
            check("it reads who asks, what and all of the text", card == dict(line="control.py: Send this to Ada?", item=text, sub=card.get("sub")) and "A script, run by python.exe\nTo ada@practice.test" in card["sub"], (code, said))
            before = len(answers())
            for other in dict(line="control.py: Send this to Bob?"), dict(item=text + "!"):
                code, said = bar("yes", json.dumps(card | other))
                check(f"another {list(other)[0]} than the one that was answered is not pressed", code == 3 and len(answers()) == before, (code, said, answers()))
            code, said = bar("yes" if yes else "no", json.dumps(card))
            time.sleep(.5)
            check(f"it presses {'Yes' if yes else 'No'}, once, for this card", code == 0 and answers()[before:] == [(yes, of)], (code, said, answers()))
            server.push(t="held", yes=yes)
            time.sleep(.5)
        check("after the answer nothing is left to press", bar("yes", json.dumps(card))[0] == 3 and len(answers()) == 2, answers())
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(window.pid)], capture_output=True, creationflags=0x08000000)
    print("all good" if not failed else f"{len(failed)} FAILED", flush=True)
    sys.stdout.flush()
    os._exit(bool(failed))


if __name__ == "__main__":
    main()
