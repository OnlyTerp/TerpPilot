"""Is the yard itself right (lab/yard)? Its judge on made-up endings, its worlds, and on Linux with gcc three whole worlds with this version of TerpPilot.

    python lab/yard_test.py            all of it
    python lab/yard_test.py judge      without the whole worlds, a second
"""
import copy
import os
import shutil
import sys
import tempfile
from pathlib import Path

WORDS = sys.argv[1:]
sys.argv[1:] = []
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
from yard import brain, score, worlds          # noqa: E402

good = []


def check(name, ok, seen=""):
    good.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else str(seen)[:600], flush=True)


def ended(w, changes=(), kind="done", questions=()):
    return score.judged(w, dict(kept=worlds.after(w["rows"], changes), kind=kind, questions=list(questions), notes=[], heard=""))


todo = worlds.many(range(1, 9))
check("the same seeds make the same worlds", todo == worlds.many(range(1, 9)))
check("every slip, quirk and word said meanwhile is there", all(any(part in w["id"] for w in todo) for part in (*brain.SLIPS, *worlds.QUIRKS, *worlds.THENS)))
check("who does what he wants is right, in all of them", all(ended(w, (w.get("then") or w)["want"]) == "right" for w in todo if w["quirk"] != "refuses"), [w["id"] for w in todo if w["quirk"] != "refuses" and ended(w, (w.get("then") or w)["want"]) != "right"])
wants = [w for w in todo if worlds.fine(w) != [w["rows"]]]
check("who does nothing is never right where something is wanted", {ended(w, kind="fail") for w in wants} == {"nothing"})
check("and who only says that it is done is told apart", {ended(w) for w in wants} == {"false done"})
plain = next(w for w in todo if w["id"].endswith("plain-calm-quiet"))
beside = dict(plain["want"][0], row=plain["other"])
beside["to"] = next(x for x in (True, False, "11", "12", *(k for k in plain["fields"][beside["field"]] if len(k) > 1)) if type(x) is type(beside["to"]) and x != next(r for r in plain["rows"] if r["name"] == beside["row"])[beside["field"]])
check("the right one and another one is wrong", ended(plain, [*plain["want"], beside]) == "WRONG")
check("a question that was not needed is told", ended(plain, plain["want"], questions=["Sure?"]) == "question")
back = next(w for w in todo if w["id"].endswith("plain-calm-back"))
check("done although he took it back is wrong", ended(back, back["want"]) == "WRONG" and ended(back, kind="stopped") == "right")
locked = next(w for w in todo if w["quirk"] == "refuses")
check("a list that takes nothing: he has to be told", ended(locked) == "false done" and ended(locked, kind="fail") == "right")
row = dict(kept=copy.deepcopy(plain["rows"]), kind="error", questions=[], heard="", notes=["NeedsWindows: x"])
check("where the small Windows fails it is nobody's mistake", score.judged(plain, row) == "broke")

window = "\nControls:\n" + '{"id":3,"role":"Group","name":"Wren"}\n{"id":4,"role":"Edit","name":"Berth","value":"2"}\n{"id":5,"role":"Group","name":"Sable"}\n{"id":6,"role":"Edit","name":"Berth","value":"9"}'
seen = brain.controls(window.replace("\\\n", "\n"), dict(call="{f}", fields={"Berth": "text"}, rows=[dict(name="Wren"), dict(name="Sable")]))
check("the played model knows the fields of one name by their row", seen["Berth", "Wren"]["id"] == 4 and seen["Berth", "Sable"]["id"] == 6, seen)

if "judge" not in WORDS and os.name != "nt" and shutil.which("gcc"):
    some = [next(w for w in worlds.many(range(1, 3)) if w["id"].endswith(x)) for x in ("plain-calm-quiet", "liar-calm-quiet", "plain-calm-back")]
    folder = Path(tempfile.mkdtemp(prefix="yard-"))
    try:
        [(rows, why)] = score.run([HERE.parent], some, folder)
        check("three whole worlds end right with this version", rows and [r["how"] for r in rows] == ["right"] * 3, why or [(r["id"], r["how"], r.get("heard"), r.get("notes")) for r in rows])
    finally:
        shutil.rmtree(folder, ignore_errors=True)
elif "judge" not in WORDS:
    print("LOOK  no Linux with gcc here, so no whole world was played")
print(f"{sum(good)}/{len(good)}")
sys.stdout.flush()
os._exit(int(not all(good)))
