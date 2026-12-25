"""The sums behind the tables of lab/bench.py, and what makes its records checkable. docs/BENCHMARK.md says in plain words what they mean.

    python lab/bench_sums.py open FILE              what is in the second set, or in a record of it. Whoever has read it must not improve TerpPilot with it
    python lab/bench_sums.py pack JOBS.json FILE    makes such a set out of a list of jobs
"""
import base64, ctypes, hashlib, json, locale, platform, re, subprocess, sys, textwrap, zlib
from pathlib import Path
TOP = Path(__file__).resolve().parents[1]; SRC = TOP / "src" if (TOP / "src").is_dir() else TOP
plain = lambda x: json.dumps(json.loads(json.dumps(x)), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")       # the same for the same content, however a file is laid out


def filed(model): return re.sub(r"[^a-z0-9.-]+", "-", model.lower())         # in the name of a record: no Windows file name takes the ":" of qwen3.8:27b or the "/" of maker/model
def first(kind):
    """The model when none was named: the one that plans on that plan."""
    import parts
    return parts.MODELS.get(dict(codex="chatgpt").get(kind, kind), parts.MODELS["claude"])[0]


# ---- how much a number says -----------------------------------------------
def span(shares, runs=1):
    """From the share of its runs in which each job went right: where the share for jobs like these lies, 95 times out of 100 (Wilson's range).
    Three runs of 48 jobs are not 144 jobs: how much more they say than one run depends on how alike they went."""
    n = len(shares); p = sum(shares) / n; apart = sum((x - p) ** 2 for x in shares) / n; z = 1.96
    n = min(n * runs, n * p * (1 - p) / apart) if apart > 1e-12 else n * runs if 0 < p < 1 else n
    middle, half = p + z * z / (2 * n), z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5
    return max(0, (middle - half) / (1 + z * z / n)), min(1, (middle + half) / (1 + z * z / n))


def luck(a, b, runs_a=1, runs_b=1):
    """How often a gap this big or bigger comes up when both are equally good, from how many runs of each job went right for one and for the other.
    Then every job that went differently could as well have gone the other way round, and all those ways are counted. With one run each this is McNemar's exact test."""
    gaps = [x * runs_b - y * runs_a for x, y in zip(a, b, strict=True) if x * runs_b != y * runs_a]; ways = {0: 1}
    for g in gaps:
        more = {}
        for total, n in ways.items():
            for t in (total + g, total - g): more[t] = more.get(t, 0) + n
        ways = more
    return sum(n for t, n in ways.items() if abs(t) >= abs(sum(gaps))) / 2 ** len(gaps)


def fair(chances):
    """The same chances, made larger for how many comparisons there are: among twenty, one looks real by luck alone (Holm's way)."""
    out, most = [0] * len(chances), 0
    for place, i in enumerate(sorted(range(len(chances)), key=chances.__getitem__)): most = out[i] = max(most, min(1, (len(chances) - place) * chances[i]))
    return out


# ---- what a record says about itself --------------------------------------
def checksum(record): return hashlib.sha256(plain({k: v for k, v in record.items() if k != "sha256" and (k != "results" or "packed" not in record)})).hexdigest()


def made_with():
    """Which TerpPilot this is, and on what kind of PC. No names and no folders: records are public."""
    code = hashlib.sha256()
    for p in sorted(SRC.glob("*.py")) + sorted((TOP / "lab").glob("bench*.py")): code.update(p.name.encode() + b"\0" + p.read_bytes().replace(b"\r", b""))
    def git(*a): r = subprocess.run(["git", "-C", str(TOP), *a], capture_output=True, encoding="utf-8", creationflags=0x08000000); return r.stdout.strip() if not r.returncode else None
    try: commit = git("rev-parse", "HEAD") if (TOP / ".git").exists() else None; changed = bool(git("status", "--porcelain", "--untracked-files=no")) if commit else None
    except OSError: commit = changed = None
    u = ctypes.windll.user32; u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))          # or Windows tells a smaller screen than there is
    return dict(version=(TOP / "VERSION").read_text("utf-8").strip(), program=code.hexdigest()[:12], **(dict(commit=commit, changed_since=changed) if commit else {}),
                pc=dict(windows=platform.version(), language=locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "?"), screen=[u.GetSystemMetrics(0), u.GetSystemMetrics(1)], scale=round(u.GetDpiForSystem() / .96), python=platform.python_version()))


# ---- jobs that nobody should see by accident ------------------------------
# Packed, not locked: a search through the code, or a look at a failed run, does not show them, and anybody can open them on purpose. There is no program in it, only text.
def pack(x): return base64.b64encode(zlib.compress(plain(x), 9)).decode()
def unpack(text): return json.loads(zlib.decompress(base64.b64decode(text)))
def packed(path): return unpack(Path(path).read_text("utf-8").partition("\n\n")[2])
HEAD = """The second set of jobs for lab/bench.py. They are packed so that nobody reads them by accident while improving TerpPilot.
python lab/bench_sums.py open lab/second.txt shows them. Whoever has read them should not tune TerpPilot any more, and then a new set is due.
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); args = sys.argv[1:]
    if args[:1] == ["open"] and len(args) == 2:
        text = Path(args[1]).read_text("utf-8"); print(json.dumps(unpack(json.loads(text)["packed"]) if text.startswith("{") else packed(args[1]), indent=1, ensure_ascii=False))
    elif args[:1] == ["pack"] and len(args) == 3: Path(args[2]).write_text(HEAD + "\n" + "\n".join(textwrap.wrap(pack(json.loads(Path(args[1]).read_text("utf-8"))), 150)) + "\n", "utf-8")
    else: sys.exit(__doc__)
