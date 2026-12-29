"""Fixed 128-case dictation measure; no desktop, microphone, sends or model by default.

Even indices are development, odd indices held out. Freeze code before reading
held-out results. Speech mode is guest-only: espeak-ng WAVs, shipped CPU ears.
The window-name rows supply synthetic vocabulary, not a real window capture.
"""
from here import LAB, ROOT
import argparse
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path[:0] = [ROOT, LAB]
import dictate

CASES = Path(__file__).with_name("dictation_cases.json")


def tokens(text):
    return re.findall(r"\w+(?:['’]\w+)*", text.casefold())


def distance(expected, actual):
    """Word edit distance, with substitutions, deletions and insertions separate."""
    a, b = tokens(expected), tokens(actual)
    row = [(i, 0, 0, i) for i in range(len(b) + 1)]
    for i, left in enumerate(a, 1):
        new = [(i, 0, i, 0)]
        for j, right in enumerate(b, 1):
            cost, s, d, ins = row[j - 1]
            diagonal = (cost + (left != right), s + (left != right), d, ins)
            cost, s, d, ins = row[j]
            delete = (cost + 1, s, d + 1, ins)
            cost, s, d, ins = new[-1]
            insert = (cost + 1, s, d, ins + 1)
            new.append(min((diagonal, delete, insert), key=lambda x: x[0]))
        row = new
    return dict(zip(("wrong", "substitutions", "deletions", "insertions"), row[-1]))


def cases(split):
    for group, rows in json.loads(CASES.read_text("utf-8")).items():
        for index, row in enumerate(rows):
            if index % 2 != (split == "heldout"):
                continue
            yield dict(id=f"{group}-{index + 1:02}", group=group, index=index,
                       said=row[0], expected=row[1], own=dictate.word_list(row[2]) if len(row) > 2 else [])


def synthesize(text, folder):
    """File-only synthesis; 0.6 / 1.6-second pauses, never audio playback."""
    import numpy as np
    from faster_whisper.audio import decode_audio
    chunks = []
    for index, part in enumerate(re.split(r"(\|\|?)", text)):
        if part.startswith("|"):
            chunks.append(np.zeros(int((1.6 if part == "||" else .6) * 16000), np.float32))
        elif part.strip():
            path = folder / f"part-{index}.wav"
            subprocess.run(["espeak-ng", "-v", "en-us", "-s", "155", "-w", str(path), part.strip()],
                           shell=False, cwd=folder, check=True, timeout=30, capture_output=True)
            chunks.append(decode_audio(str(path), sampling_rate=16000))
    return np.concatenate(chunks)


def measure(args):
    before = dictate
    if args.baseline:
        spec = importlib.util.spec_from_file_location("dictation_before", args.baseline)
        before = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(before)
    rows = list(cases(args.split))
    report = dict(split=args.split, corpus_sha256=hashlib.sha256(CASES.read_bytes()).hexdigest(),
                  source_sha256=hashlib.sha256(Path(dictate.__file__).read_bytes()).hexdigest(),
                  baseline_sha256=hashlib.sha256(Path(before.__file__).read_bytes()).hexdigest(),
                  mode="generated speech" if args.speech else "written", groups={}, rows=[])
    model = None
    if args.speech:
        # light.whisper deliberately hides PyAV for array input. This benchmark
        # also decodes WAV files, so load the real decoder before ears.load().
        import av                                           # noqa: F401
        import ears
        model = ears.load(device="cpu")
        rows = [r for r in rows if r["index"] < 4]
        report.update(model=ears.whisper("auto", "cpu"), synthesis="espeak-ng en-us 155 wpm", streaming=False)
    with tempfile.TemporaryDirectory(prefix="dictation-bench-") as temp:
        for case in rows:
            start = time.perf_counter()
            heard = re.sub(r"\s*\|\|?\s*", " ", case["said"])
            seconds = None
            if model is not None:
                sound = synthesize(case["said"], Path(temp))
                seconds = len(sound) / 16000
                # Same decoder and segment filtering used by Dictation, not a cloud service.
                heard = dictate.hear(model, sound)
            old, new = (m.written(heard, case["own"]) for m in (before, dictate))
            entry = {**case, "heard": heard, "before": old, "after": new,
                     "before_errors": distance(case["expected"], old),
                     "after_errors": distance(case["expected"], new),
                     "seconds": seconds, "elapsed": round(time.perf_counter() - start, 3)}
            report["rows"].append(entry)
            group = report["groups"].setdefault(case["group"], dict(cases=0, words=0, before=0, after=0, exact_before=0, exact_after=0))
            group["cases"] += 1
            group["words"] += len(tokens(case["expected"]))
            for key, value in (("before", old), ("after", new)):
                group[key] += entry[f"{key}_errors"]["wrong"]
                group[f"exact_{key}"] += value == case["expected"]
            print(case["id"], entry["before_errors"]["wrong"], entry["after_errors"]["wrong"], flush=True)
            if args.split == "dev" and new != case["expected"]:
                print("expected:", repr(case["expected"]), "actual:", repr(new), flush=True)
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["groups"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "heldout"), default="dev")
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--speech", action="store_true")
    measure(parser.parse_args())
