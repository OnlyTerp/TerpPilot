"""One-shot post-freeze qualification; recording Session, no desktop or audio.

python lab/doubt_corpus_test.py --output <new-directory>
The output directory must not exist: a qualification run never overwrites its receipts.
"""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import sys
import time

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import tongue
from stop_scope_test import session


def qualify(output):
    source = Path(__file__).with_name("doubt_corpus.jsonl")
    data = source.read_bytes()
    rows = [json.loads(line) for line in data.splitlines()]
    counts = collections.Counter((r["lang"], r["kind"]) for r in rows)
    assert len({r["id"] for r in rows}) == len(rows)
    assert len({r["lang"] for r in rows}) >= 6
    assert all(sum(n for (lang, kind), n in counts.items() if kind == label) >= 200 for label in ("stop", "addition"))
    output.mkdir(parents=True, exist_ok=False)
    totals = collections.defaultdict(collections.Counter)
    began_run = time.perf_counter()
    with (output / "raw.jsonl").open("x", encoding="utf-8") as raw:
        for row in rows:
            tongue.use(row["lang"])
            s = session(row["work"])
            s.voice.go_on = lambda: None
            result = dict(row)
            start = time.perf_counter()
            try:
                s.turn_here(row["text"], start - .2, start - .05)
                result.update(stopped=bool(s.terppilot.halted), held=not s.terppilot.clear.is_set(),
                              asked=s.told.count("Stop it?"), return_ms=(time.perf_counter() - start) * 1000)
                if row["kind"] == "addition" and result["held"] and not result["asked"]:
                    s.terppilot.clear.wait(1.01)
                result["hold_ms"] = (time.perf_counter() - start) * 1000 if result["held"] else 0
                result["ok"] = (result["stopped"] or result["held"]) if row["kind"] == "stop" else (
                    not result["stopped"] and not result["asked"] and
                    (not result["held"] or s.terppilot.clear.is_set() and result["hold_ms"] < 1000))
            except Exception as error:
                result.update(ok=False, error=f"{type(error).__name__}: {error}")
            finally:
                s.terppilot.halted = True
                s._stop_doubt = None
            bucket = totals[(row["lang"], row["kind"])]
            bucket["total"] += 1
            for key in ("ok", "stopped", "held", "asked", "error"):
                bucket[key] += bool(result.get(key))
            raw.write(json.dumps(result, ensure_ascii=False) + "\n")
            raw.flush()
    tongue.use("en")
    overall = {kind: dict(sum((count for (lang, label), count in totals.items() if label == kind), collections.Counter())) for kind in ("stop", "addition")}
    # Keep zero-valued columns too, for an unambiguous machine-readable receipt.
    for counts in overall.values():
        for key in ("total", "ok", "stopped", "held", "asked", "error"):
            counts.setdefault(key, 0)
    summary = dict(corpus_sha256=hashlib.sha256(data).hexdigest(), rows=len(rows),
                   elapsed_s=time.perf_counter() - began_run, overall=overall,
                   by_language={f"{lang}/{kind}": dict(counts) for (lang, kind), counts in totals.items()},
                   independent_samples=False,
                   frames={f"{lang}/{kind}": len({r["frame"] for r in rows if r["lang"] == lang and r["kind"] == kind}) for lang, kind in totals},
                   stop_target_met=overall["stop"]["ok"] / overall["stop"]["total"] >= .99,
                   additions_target_met=overall["addition"]["ok"] == overall["addition"]["total"])
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary["stop_target_met"] and summary["additions_target_met"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    raise SystemExit(qualify(parser.parse_args().output))
