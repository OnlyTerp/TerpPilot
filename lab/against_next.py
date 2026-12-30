"""Is this branch better or worse than next, before anybody merges it? Both scores in one go, without a model, a window or a microphone. On Linux; on Windows only the first of them.

    python lab/against_next.py my/branch                  about five minutes
    python lab/against_next.py my/branch against v0.5.3

    1   5,900 spoken requests, and what is done in the first moment            lab/realspeech/versus.py
    2   130 whole requests in small made-up worlds, judged by how they end     lab/yard/score.py

Exit code: 0 it does nothing wrong that the other does not, 1 it does, 2 one of the two could not say.
"""
import os
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    codes = []
    for title, script in (("What it does at once", "realspeech/versus.py"), ("How whole requests end", "yard/score.py")):
        if os.name == "nt" and "yard" in script:
            print("\n==== How whole requests end: only on Linux")
            continue
        print(f"\n==== {title}", flush=True)
        codes.append(subprocess.run([sys.executable, str(LAB / script), *sys.argv[1:]]).returncode)
    print("\n==== " + ("One of them could not say" if max(codes) > 1 else "It does something wrong that the other does not: see the rows above" if any(codes) else "Nothing newly wrong"))
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
