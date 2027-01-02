"""Stands between a benchmark and the TerpPilot that runs on this PC, with "Let other agents use this PC" switched on.

    python bench/skybench/bridge.py [--press-yes] [--log FILE]           lines of JSON, for lab/bench.py command
    python bench/skybench/bridge.py run "THE TASK" [--log FILE]          one task, for SkyBench's --cmd

Lines of JSON (docs/BENCHMARK.md): {"goal": "...", "new": true, "seconds": 150} comes in, and {"end": "done|ask|fail",
"say": "..."} goes out. Before something that cannot be taken back {"may": "..."} goes out, and {"yes": true} or
{"yes": false} comes in.

TerpPilot takes no yes from a program. So a no is carried out here, by its No button or by stopping the task, and a yes
is left to the person at the PC, who clicks it on the bar. With --press-yes the runner's yes is pressed on the bar as
well. That is only for practice windows, where nothing real can be sent or deleted. Letting this program in at all, the
first time, is always the person's own click, and with `run` so is every other yes.
"""

import argparse
import datetime as dt
import json
import os
import secrets
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOP = HERE.parents[1]
sys.path.insert(0, str(TOP / "bench/tide/windows"))
import control  # noqa: E402

LET_IN = "Let it look at your windows"  # how the question begins whether this program may come in (src/outside.py)
LIMIT_S = 600  # SkyBench's, for one form
ME = Path(__file__).name


def note(text):
    print(text, file=sys.stderr, flush=True)


class Person:
    """Leaves every question to the person at the PC."""

    def __init__(self):
        self.asked, self.number = [], 0

    def __call__(self, number, wants):
        if number != self.number:
            self.number = number
            self.asked.append({"question": wants, "answer": None})
            note(f"TerpPilot asks on its bar: {wants}")
        time.sleep(0.2)


class Runner(Person):
    """Asks the benchmark, each question once."""

    def __init__(self, may, press_yes):
        super().__init__()
        self.may, self.press_yes, self.yes = may, press_yes, None

    def __call__(self, number, wants):
        new = number != self.number
        super().__call__(number, wants)
        if wants.startswith(LET_IN):
            return
        if new:
            self.yes = self.may(wants)
            self.asked[-1]["answer"] = "yes" if self.yes else "no"
            self.since = time.monotonic()
        if self.yes and not self.press_yes:
            return
        code, said = control.bar("card")
        line = json.loads(said).get("line", "") if code == 0 and said else ""
        if line.startswith(f"{ME}: "):
            control.bar("yes" if self.yes else "no", said)
        elif time.monotonic() - self.since > 5:
            # Its bar cannot be read. Then the task ends, which TerpPilot takes for a no.
            raise control.Undelivered(f"the answer did not get through, so the task was stopped: {wants}")


def carry_out(goal, answers, limit_s, client, log=None):
    """The task to its end: {"end": ..., "say": ...}. Only what TerpPilot itself calls done is done."""
    began = time.monotonic()
    kept = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds"), "goal": goal}
    try:
        r = control.request("task", answers, began + limit_s, goal=goal, client=client)
    except (control.Undelivered, control.Quit) as error:
        r = {"status": "fail", "say": str(error)}
    if log:
        kept |= {"status": r["status"], "say": r.get("say", ""), "seconds": round(time.monotonic() - began, 3)}
        with open(log, "a", encoding="utf-8") as file:
            file.write(json.dumps(kept | {"asked": answers.asked}, ensure_ascii=False) + "\n")
    return {"end": r["status"] if r["status"] in ("done", "ask") else "fail", "say": r.get("say", "")}


def lines(coming):
    """The JSON objects that come in. Any other line is passed over."""
    for text in coming:
        try:
            got = json.loads(text)
        except ValueError:
            continue
        if isinstance(got, dict):
            yield got


def serve(coming, going, press_yes=False, log=None):
    """The whole test. It is over when no more lines come."""
    coming = lines(coming)

    def tell(**what):
        going.write(json.dumps(what, ensure_ascii=False) + "\n")
        going.flush()

    def may(question):
        tell(may=question)
        return next(coming, {}).get("yes") is True  # anything else, also no answer at all, is a no

    client = secrets.token_hex(6)
    for got in coming:
        goal = got.get("goal")
        if not isinstance(goal, str) or not goal.strip():
            continue
        if got.get("new", True) is not False:  # for another client TerpPilot begins with a planner that knows nothing
            client = secrets.token_hex(6)
        seconds = got.get("seconds")
        limit = seconds if type(seconds) in (int, float) and seconds > 0 else LIMIT_S
        # Its answer has to be there before the runner gives up, which would end the whole test.
        tell(**carry_out(goal, Runner(may, press_yes), max(1, limit - 3), client, log))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", choices=["run"])
    parser.add_argument("goal", nargs="?")
    parser.add_argument("--press-yes", action="store_true", help="press the runner's yes: for practice windows alone")
    parser.add_argument("--log", help="keep what TerpPilot said of each task in this file")
    a = parser.parse_args()
    if a.what and (not a.goal or a.press_yes):
        parser.error("run takes the task in quotes, and leaves every yes to the person at the PC")
    os.environ.setdefault("TERPPILOT_HOME", str(TOP))
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    if not a.what:
        return serve(sys.stdin, sys.stdout, a.press_yes, a.log)
    r = carry_out(a.goal, Person(), LIMIT_S, secrets.token_hex(6), a.log)
    print(json.dumps(r, ensure_ascii=False), flush=True)
    return 0 if r["end"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
