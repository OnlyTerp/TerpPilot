import sys, json, math, random, tempfile, time
from pathlib import Path
from pathlib import Path as _P
_HERE = _P(__file__).resolve().parent
sys.path.insert(0, str(_HERE)); sys.path.insert(0, str(_HERE.parent / 'src'))
import ledger_test as LT, course, ledger, pc, pilot, privacy, sent
from horizon_script import Script
from types import SimpleNamespace as Fake
from unittest.mock import patch

def probe(row, lab):
    name = "l" + row["id"].split("-")[1]
    rnd = random.Random(int(row["id"].split("-")[1]))
    halt = rnd.choice([3, 4])
    goal = row["text"]
    w = LT.Form()
    plan_calls = []
    seen = []
    def plan(text, p):
        left = [n for n in w.names if w.rows[w.names.index(n) + 1]["value"] != LT.FIELDS[n]]
        done = len(w.names) - len(left)
        plan_calls.append((text[:80], done))
        if done >= halt:
            p.halted = True
            return [dict(do="look")]
        if left:
            n = left[0]
            return [dict(do="set", id=w.names.index(n) + 1, value=LT.FIELDS[n]), dict(do="look")]
        return [dict(do="done", say="Sent.", expect=[dict(shows="Sent 1")])]
    p = lab.start(w, plan, name)
    old_news = pc.news
    news = []
    pc.news = lambda host, text, *a, **k: (news.append(text), old_news(host, text, *a, **k))[1]
    try:
        r = lab.say(p, goal, w)
        plan_sentence = course.plan_for(goal, w)
        # what the ledger kept
        run = None
        try:
            run = p.ledger.kept()
        except Exception:
            pass
        job = ledger.Job.of(run) if run else None
        out = dict(id=row["id"], lang=row["lang"], goal=goal, halt=halt, status=r.get("status"),
                   plan_for=plan_sentence, news=news[:2],
                   ledger=dict(goal=job.goal if job else None, goal_exact=bool(job and job.goal == goal),
                               did=[e["what"] for e in job.did] if job else [],
                               did_n=len(job.did) if job else 0, no=list(job.no) if job else [],
                               left=job.left() if job else [], where=job.where if job else {}, long=len(run["steps"]) if run else 0))
        # continue after stop at random step
        p.host.addons["habits"].close()
        def after(text, p):
            left = [n for n in w.names if w.rows[w.names.index(n) + 1]["value"] != LT.FIELDS[n]]
            if left:
                n = left[0]
                return [dict(do="set", id=w.names.index(n) + 1, value=LT.FIELDS[n]), dict(do="look")]
            if not w.sent:
                return [dict(do="click", id=len(w.names) + 1), dict(do="look")]
            return [dict(do="done", say="Sent.", expect=[dict(shows="Sent 1")])]
        p2 = lab.start(w, after, name)
        r2 = lab.say(p2, "continue", w, ["user: " + goal, "assistant: " + str(r.get("say") or ""), "user: continue"])
        first = p2.brain.prompts[0] if p2.brain.prompts else ""
        out.update(dict(cont_status=r2.get("status"), cont_prompt_len=len(first), cont_done=bool(r2.get("status") == "done"),
                        cont_goal=json.dumps(goal, ensure_ascii=False)[1:-1] in first, cont_do_not_restart="Do not start over" in first,
                        cont_knows_what_done=bool(out["ledger"]["did"]) and all(json.dumps(x, ensure_ascii=False)[1:-1] in first for x in out["ledger"]["did"][:2]),
                        cont_prompt=first[:900], sets=len(w.sets), sent=len(w.sent)))
        p2.host.addons["habits"].close()
        # refusal: a risky press said no to, then continue
        name2 = name + "r"
        w2 = LT.Form(button="Delete server")
        p3 = lab.start(w2, lambda text, p: ([dict(do="set", id=w2.names.index(n) + 1, value=LT.FIELDS[n]), dict(do="look")] if (n := next((n for n in w2.names if w2.rows[w2.names.index(n) + 1]["value"] != LT.FIELDS[n]), None)) else [dict(do="done", say="No.")] if lab.asked else [dict(do="click", id=len(w2.names) + 1), dict(do="look")]), name2, yes=False)
        r3 = lab.say(p3, goal.replace("submit it", "delete the server"), w2, ["user: " + goal])
        ref = p3.ledger.kept()
        rj = ledger.Job.of(ref) if ref else None
        out.update(dict(ref_status=r3.get("status"), ref_asked=[x.split(",")[0] for x in lab.asked],
                        ref_no=list(rj.no) if rj else [], ref_ledger_written=bool(ref)))
        p3.host.addons["habits"].close()
        p4 = lab.start(w2, lambda text, p: ([dict(do="done", say="Deleted.", expect=[dict(shows=f"Sent {len(w2.sent)}")])] if w2.did else ([dict(do="set", id=w2.names.index(n) + 1, value=LT.FIELDS[n]), dict(do="look")] if (n := next((n for n in w2.names if w2.rows[w2.names.index(n) + 1]["value"] != LT.FIELDS[n]), None)) else [dict(do="click", id=len(w2.names) + 1), dict(do="look")])), name2, yes=True)
        r4 = lab.say(p4, "continue", w2, ["user: " + goal, "assistant: " + str(r3.get("say") or ""), "user: continue"])
        fp = p4.brain.prompts[0] if p4.brain.prompts else ""
        out.update(dict(ref_cont_status=r4.get("status"), ref_cont_goal=json.dumps(goal, ensure_ascii=False)[1:-1] in fp,
                        ref_cont_no=("He said no to" in fp and bool(out["ref_no"]) and out["ref_no"][0] in fp),
                        ref_cont_asked_again=any("once more" in x or "Delete server" in x for x in lab.asked), ref_cont_sent=len(w2.sent) if hasattr(w2, "sent") else len(w2.did)))
        p4.host.addons["habits"].close()
        return out
    finally:
        pc.news = old_news

def main():
    rows = [json.loads(l) for l in open('_HERE.parent.parent / "orders" if False else __import__("os").environ.get("ORDERS", __import__("os").environ.get("ORDERS", "U:/scratch/terppilot/omp-swarm/orders/tune.jsonl"))', encoding='utf-8')]
    rows = [r for r in rows if r["kind"] == "long"]
    if len(sys.argv) > 1: rows = [r for r in rows if r["id"] in sys.argv[1].split(",")]
    lab = LT.Lab()
    res = []
    t0 = time.time()
    for n, row in enumerate(rows):
        lab.setUp()
        lab.asked = []
        try:
            res.append(probe(row, lab))
        except Exception as e:
            import traceback; traceback.print_exc()
            res.append(dict(id=row["id"], lang=row["lang"], goal=row["text"], error=repr(e)))
        finally:
            lab.doCleanups()
        if n % 20 == 0: print(n, len(rows), f"{time.time()-t0:.1f}s", flush=True)
    outp = Path("U:/scratch/terppilot/omp-swarm/scratch/DsRunLong/long-ledger.json")
    outp.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", outp, len(res), f"{time.time()-t0:.1f}s")

if __name__ == "__main__":
    main()
