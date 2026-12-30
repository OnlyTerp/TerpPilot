"""Said to one version of TerpPilot, whole: its session, its quick ways, its loop around the model, its hands, on the small Windows of lab/devday. Only the model is played.

    python lab/yard/play.py TREE WORLDS.json OUT.json HOME          score.py starts it. HOME: an empty folder that is thrown away afterwards
"""
import itertools
import json
import os
import sys
import threading
import time
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB)]
os.environ["DEVDAY_BRAIN"] = "http://127.0.0.1:9/v1"          # known once the brain is up
from devday import play as day          # noqa: E402  it makes this process a PC of its own: its HOME, its folders, Windows
from devday import little          # noqa: E402
from yard import app as yard_app, brain          # noqa: E402

QUIET, LONGEST, NUMBERS = .5, 25, itertools.count(1)          # so long nothing happens when it is over, and so long one request may take


class Pc:
    """What play.Terp needs of a world, and no more: a desk, and a person without projects, music or mail."""
    def __init__(self, home):
        self.home, self.person = home, dict(setup="yard", projects=[], name="Sam", user="sam")
        self.desk = little.Desk(home)
        self.desk.opens = lambda file, rest="": False
        self.state = dict(agents={}, music=dict(playing=False), video=dict(playing=False), commands=[])
        self.inner = None

    def media(self, act):
        return dict(ok=True) if act.split(":")[0] in ("now", "forget") else dict(ok=False, why="nothing is playing")

    def folder(self):
        return self.home


def one(terp, desk, model, world):
    """One world from its beginning to its end: what was so, what is so now, and what he was told."""
    s = terp.s
    s.forget() if hasattr(s, "forget") else None
    with little.LOCK:
        desk.apps.clear()
    n = next(NUMBERS)          # a program of its own each time: what TerpPilot learned in one world must not help or hurt in the next
    app = desk.open(yard_app.Book(desk, dict(world, title=f"{world['title']} {n}", exe=world["exe"].replace(".", f"{n}."))))
    model.begin(world, app, lambda words: threading.Thread(target=said, args=(terp, words), daemon=True).start())
    time.sleep(.15)
    begun = time.time()
    terp.notes.clear()
    said(terp, world["say"][0])
    rest, answered = None, 0
    while time.time() - begun < LONGEST:
        time.sleep(.05)
        if terp.asked() and answered < 3:
            answered += 1
            model.questions.append(terp.asked())
            said(terp, world.get("answer", "no"))
            time.sleep(.2)
        elif terp.busy() or model.busy or not (terp.moved(begun) or time.time() - begun > 6):
            rest = None
        else:
            rest = rest or time.time()
            if time.time() - rest > QUIET:
                break
    late = terp.busy()
    if late:
        s.stop()
        time.sleep(1)
    text, kind = terp.words(begun)
    return dict(id=world["id"], kept=app.kept, seen=app.seen, heard=text, kind=kind, late=late, questions=model.questions, asked=model.asked, unknown=model.unknown, wrote=model.wrote, did=[x[1:] for x in desk.did if x[0] >= begun], seconds=round(time.time() - begun, 1), notes=[n for n in terp.notes if "NeedsWindows" in n or n.startswith("broke")])


def said(terp, words):
    now = time.perf_counter()
    terp.s.state = "live"
    terp.s.turn_here(words, now - 1, now)


def main():
    tree, worlds, out, home = day.BUILD, day.DAY, day.OUT, day.HOME
    sys.path[:0] = [str(tree / "src")]
    os.chdir(tree)
    pc = day.here = Pc(home)
    little.install(pc.desk)
    import comtypes.gen.UIAutomationClient as accessibility
    from ctypes import wintypes
    accessibility.tagPOINT = wintypes.POINT          # the one name that the stand-in does not have yet
    day.at_home(pc.desk)
    day.real.eyes()
    model = brain.Brain()
    os.environ["DEVDAY_BRAIN"] = model.address
    terp, rows = day.Terp(pc), []
    time.sleep(1)
    for world in json.loads(worlds.read_text("utf-8")):
        try:
            rows.append(one(terp, pc.desk, model, world))
        except Exception:
            import traceback
            rows.append(dict(id=world["id"], broke=traceback.format_exc()[-1500:]))
        out.write_text(json.dumps(rows, ensure_ascii=False, default=str), "utf-8")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
