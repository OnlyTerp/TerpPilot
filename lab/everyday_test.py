"""How well does it understand what people really say? 40 requests for each area of life, written by 20 Claude agents that had not seen the program's rules.

    python lab/everyday_test.py                 the table, and no worse than lab/everyday/score.json
    python lab/everyday_test.py show [area ...]  every request that came out wrong, or slower than it could be
    python lab/everyday_test.py keep             writes the new score down

No model is asked and nothing is done: the real session runs with stand-ins for hands, screen and planner, as in said_test.py. Each request ends as one of these:

    at once    the right kind of thing, without waiting for a model
    planner    handed to the model. Right for what needs thought, and only slower for the rest
    WRONG      something was done at once, and it was not what he meant. This is the number that must go down
    lost       nothing was done and nobody was asked

What the model then makes of a request is not measured here; lab/bench.py and lab/sentences_test.py do that. The labels are opinions of careful readers, so a rule that is made only
to please one row makes the number worth less. See docs/BENCHMARK.md."""
import collections, datetime, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent / "everyday"; SCORE = HERE / "score.json"
WORDS = sys.argv[1:]; sys.argv[1:] = []

# what each family may come to: the names said_test.py writes down
FAMILY = dict(
    tab="tab go web open pc:tab", page="page web", click="click item web tab", search="go web", scroll="scroll roll pace web", app="open tab", window="move full close sys min pc", sound="pc sys call", media="pc play item listen tab open hearsay",
    timer="timer habit rung", clock="narrate agenda", list="list", memory="remember recall privacy forget", weather="weather", agenda="agenda", files="sys chore space media saved", system="sys tweak fix program space meter java gaming go open",
    call="call pc sys", read="listen page narrate", draw="draw", agent="agent work", mode="mode silent goodbye", dictate="type mode", undo="undo sys draw", routine="habit teach skill", game="gamefeed gaming react", help="hello guide numbers", stop="stop rung", think="")
AREAS = [p for p in sorted(HERE.glob("*.json")) if p != SCORE]


def rows():
    for p in AREAS:
        for r in json.loads(p.read_text("utf-8")): yield p.stem, r


def verdict(r, did, asked, steps):
    """One of the four, from what was written down."""
    if asked: return "planner"
    if not did: return "at once" if r["want"] == "stop" else "lost"            # nothing runs here, so there is nothing to stop, and that is what it says
    first = [d.split()[0] for d in did]; text = steps.casefold()
    fits = all(f in FAMILY[r["want"]].split() or f == "pc" and "pc:tab" in FAMILY[r["want"]] and "tab" in text for f in first)
    if '["timer", "set"]' in text: return "at once" if fits else "WRONG"          # which time it was is not written down there; whendeep_test.py looks at times
    return "at once" if fits and str(r.get("has", "")).casefold() in text else "WRONG"


def clock(t):
    """When a timer rings and what for, the way a label may say it."""
    at = datetime.datetime.fromtimestamp(t["at"]); return f' {at:%H:%M} {at.hour % 12 or 12}:{at:%M} {t.get("what", "")}'


def itself():
    """Does the judge know right from wrong?"""
    ok = [verdict(dict(want="sound", has="30"), ["pc"], False, "volume 30") == "at once", verdict(dict(want="sound", has="30"), ["pc"], False, "volume 13") == "WRONG", verdict(dict(want="think"), ["pc"], False, "") == "WRONG",
          verdict(dict(want="think"), [], True, "") == "planner", verdict(dict(want="timer"), [], False, "") == "lost", verdict(dict(want="tab"), ["pc"], False, "close tab") == "at once", verdict(dict(want="tab"), ["pc"], False, "next") == "WRONG",
          verdict(dict(want="stop"), [], False, "") == "at once", verdict(dict(want="mode"), ["mode hush"], False, "") == "at once", verdict(dict(want="sound"), ["pc", "close"], False, "") == "WRONG"]
    bad = [f"{a}: {r}" for a, r in rows() if r.get("want") not in FAMILY or not str(r.get("say", "")).strip()]
    said = collections.Counter(re.sub(r"\W+", " ", r["say"].casefold()).strip() for _, r in rows()); bad += [f"twice: {k}" for k, n in said.items() if n > 1]
    return all(ok), bad


def main():
    fine, bad = itself(); print("PASS" if fine else "FAIL", "the judge knows right from wrong"); print("FAIL" if bad else "PASS", f"{sum(1 for _ in rows())} requests in {len(AREAS)} areas can be read", *bad[:9], sep="\n      " if bad else " ")
    if not fine or bad: return 1
    import said_test as said
    s = said.world(); table, wrong, slow = collections.defaultdict(collections.Counter), [], []
    for area, r in rows():
        page = r.get("page", "social"); did, asked, _ = said.say(s, r["say"], "\0", page if page in said.PAGES else "social"); steps = json.dumps(said.STEP, default=str, ensure_ascii=False) + " ".join(did) + "".join(clock(t) for t in s.timers.list)
        how = verdict(r, did, bool(asked), steps); table[area][how] += 1; table[area]["plain"] += r["want"] != "think"; table[area]["trap"] += r["want"] == "think"; table[area]["trap wrong"] += r["want"] == "think" and how == "WRONG"
        if how in ("WRONG", "lost"): wrong.append((area, r, how, steps))
        elif how == "planner" and r["want"] != "think": slow.append((area, r, how, ""))
    total = sum(table.values(), collections.Counter())
    print(f"\n{'':22}{'at once':>9}{'planner':>9}{'WRONG':>9}{'lost':>9}    of")
    for a, c in [*sorted(table.items()), ("all", total)]: print(f"{a:22}{c['at once']:9}{c['planner']:9}{c['WRONG']:9}{c['lost']:9}{c['plain'] + c['trap']:6}")
    print(f"\nplain commands done at once: {100 * total['at once'] / max(total['plain'], 1):.1f} %.  requests that need thought and were acted on too early: {100 * total['trap wrong'] / max(total['trap'], 1):.1f} %")
    if "show" in WORDS:
        for area, r, how, steps in wrong + slow:
            if len(WORDS) == 1 or area in WORDS: print(f"{how:8}{area:16}{r['want']:9}{r['say']}   {steps[:170]}")
    now = dict(requests=total["plain"] + total["trap"], at_once=total["at once"], wrong=total["WRONG"], lost=total["lost"], wrong_rows=sorted(r["say"] for _, r, _, _ in wrong))
    if "keep" in WORDS: SCORE.write_text(json.dumps(now, indent=1, ensure_ascii=False) + "\n", "utf-8"); print("written down"); return 0
    old = json.loads(SCORE.read_text("utf-8")) if SCORE.is_file() else None
    if not old or old["requests"] != now["requests"]: print("FAIL the requests are not those of the score: python lab/everyday_test.py keep"); return 1
    new = [x for x in now["wrong_rows"] if x not in old["wrong_rows"]]
    print("FAIL" if new else "PASS", "nothing that was right has become wrong", *new, sep="\n      " if new else " ")
    fewer = now["at_once"] < old["at_once"] - 5; print("FAIL" if fewer else "PASS", f"at once: {now['at_once']}, and {old['at_once']} when the score was written down")
    if len(now["wrong_rows"]) < len(old["wrong_rows"]): print("      better than the score. Write it down: python lab/everyday_test.py keep")
    return int(bool(new) or fewer)


if __name__ == "__main__":
    import os
    code = main(); sys.stdout.flush(); os._exit(code)
