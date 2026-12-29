"""Draws the app's real screens on this computer, without a phone, and looks for faults in them.

  python lab/draw.py OUT                                  every page and bubble at 412 dp, 100 %
  python lab/draw.py OUT Settings Bubble* --width 280,412 --text 1,2 --lang de,ar --theme dark,light
  python lab/draw.py OUT Home --size 800x330 --bold       another size, bold text
  python lab/draw.py OUT --extremes                       every page at the sizes, texts and languages where it hurts
  python lab/draw.py --list | --prove                     the names of the pages | that every check can fail

OUT gets NAME_w280_t200_de_dark.png (what stands on the screen at once), ..._full.png (the whole page, if it
scrolls), sheets/NAME.png and faults.md. --quick leaves out Gradle: only if no code or text was changed.
"""
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from phone import ROOT, build, options

DRAW = ROOT / "app/build/draw"
CODE = ROOT / "app/src/draw/kotlin/com/onlyterp/terppilot/draw"
HIGH = {280: 653, 320: 690, 360: 780, 412: 915, 600: 960, 840: 1000}
EXTREMES = [  # width, height, text, language, theme, bold
    (280, 653, 1, "en", "dark", False), (280, 653, 2, "de", "dark", False), (280, 653, 2, "en", "dark", True),
    (320, 690, 2, "en", "dark", False), (320, 690, 1.3, "de", "dark", False), (360, 780, 1, "ar", "dark", False),
    (360, 780, 2, "ar", "dark", False), (412, 915, .85, "en", "dark", False), (412, 915, 1, "en", "light", False),
    (412, 915, 1, "de", "dark", False), (412, 915, 2, "en", "dark", False), (600, 960, 1, "en", "dark", False),
    (840, 1000, 1.3, "en", "dark", False), (800, 330, 1, "en", "dark", False), (800, 330, 2, "de", "dark", False),
]


def java(tests, *properties):
    home = os.environ.get("JAVA_HOME") or "C:/Program Files/Android/Android Studio/jbr"
    phone = (DRAW / "classpath.txt").read_text("utf-8").splitlines()[0]
    return subprocess.run([str(Path(home) / "bin/java"), "-Xmx1g", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-XX:ReservedCodeCacheSize=240m",
        "-Drobolectric.offline=true", "-Drobolectric.dependency.dir=" + phone, *properties, f"@{DRAW / 'args.txt'}",
        "org.junit.runner.JUnitCore", *("com.onlyterp.terppilot." + t for t in tests.split())], cwd=ROOT / "app", capture_output=True,
        text=True, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0))


def draw(jobs, out, workers):
    # Neighbours in the list are alike and take the same time, so deal them out like cards.
    # A page that no longer scrolls has no _full, so an old one must not stay behind.
    for job in jobs:
        for end in ("", "_full"):
            (out / f"{job['file']}{end}.png").unlink(missing_ok=True)
    parts = [jobs[i::workers] for i in range(workers) if jobs[i::workers]]

    def run(numbered):
        number, part = numbered
        file = DRAW / f"jobs{os.getpid()}-{number}.txt"
        file.write_text("\n".join(map(json.dumps, part)), "utf-8")
        result = Path(str(file) + ".result")
        result.unlink(missing_ok=True)
        done = java("draw.Draw", f"-Ddraw.jobs={file}", f"-Ddraw.out={out}")
        lines = result.read_text("utf-8").splitlines() if result.exists() else []
        if len(lines) != len(part):
            print(done.stdout[-3000:], done.stderr[-2000:])
        file.unlink(missing_ok=True)
        result.unlink(missing_ok=True)
        return [json.loads(line) for line in lines]
    with ThreadPoolExecutor(len(parts) or 1) as pool:
        return {r["file"]: r for rows in pool.map(run, enumerate(parts)) for r in rows}


def sheets(jobs, results, out):
    from PIL import Image, ImageDraw, ImageFont
    (out / "sheets").mkdir(exist_ok=True)
    try:
        font = ImageFont.truetype("arial.ttf", 17)
    except OSError:
        font = ImageFont.load_default()

    def sheet(scene):
        cells = []
        for job in jobs:
            found = results.get(job["file"], {})
            if job["scene"] != scene or "faults" not in found:
                continue
            with Image.open(out / (job["file"] + ("_full" if found["full"] else "") + ".png")) as picture:
                wide = round(job["width"] * .9)
                picture = picture.convert("RGB").resize((wide, round(picture.height * wide / picture.width)), Image.LANCZOS)
            n = len(found["faults"])
            cells.append((job["file"].partition("_")[2] + (f"  {n} faults" if n else ""), n, picture))
        rows, wide = [[]], 0
        for cell in cells:
            if rows[-1] and wide + cell[2].width > 2600:
                rows.append([])
                wide = 0
            rows[-1].append(cell)
            wide += max(cell[2].width, 250) + 20
        if not cells:
            return
        width = max(sum(max(c[2].width, 250) + 20 for c in row) for row in rows) + 20
        page = Image.new("RGB", (width, sum(max(c[2].height for c in row) + 50 for row in rows) + 10), "#8a8f98")
        pen, y = ImageDraw.Draw(page), 0
        for row in rows:
            x = 20
            for title, n, picture in row:
                pen.text((x, y + 15), title, "#7a0000" if n else "black", font)
                page.paste(picture, (x, y + 40))
                x += max(picture.width, 250) + 20
            y += max(c[2].height for c in row) + 50
        page.save(out / "sheets" / f"{scene}.png")
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(sheet, dict.fromkeys(j["scene"] for j in jobs)))


def faults(jobs, results, out):
    lines = ["# Faults", "", f"{len(jobs)} drawings. Each line: the kind, the text or control, what is wrong, and where.",
             "cut: does not fit or is covered. split: a word broken in two lines. outside: out of reach. bars: under Android's bars. "
             "hidden: a card at the bubble goes on without the line and arrow, or a button is only half in sight. edge: under 8 dp from the edge of its card. "
             "overlap. small: under 48 dp for a finger. contrast: under 4.5, or 3 for large text.", ""]
    total = 0
    for scene in dict.fromkeys(j["scene"] for j in jobs):
        found = {}
        for job in jobs:
            if job["scene"] != scene:
                continue
            result = results.get(job["file"], {"error": "no answer"})
            place = job["file"].partition("_")[2]
            if "error" in result:
                found.setdefault(("not drawn", result["error"].splitlines()[0]), ["", []])[1].append(place)
            for kind, what, more in result.get("faults", []):
                found.setdefault((kind, what), [more, []])[1].append(place)
        total += len(found)
        lines.append(f"## {scene}: " + (str(len(found)) if found else "none"))
        lines += [f"- **{kind}** {what} ({more}): {', '.join(places)}" for (kind, what), (more, places) in found.items()]
    (out / "faults.md").write_text("\n".join(lines) + "\n", "utf-8")
    return total


def main():
    parser = options(phone=False)
    parser.description = __doc__
    parser.formatter_class = __import__("argparse").RawDescriptionHelpFormatter
    parser.add_argument("out", nargs="?", type=Path)
    parser.add_argument("pages", nargs="*", default=["*"])
    parser.add_argument("--width", default="412", help="in dp: " + ", ".join(map(str, HIGH)) + " or others")
    parser.add_argument("--size", help="instead of --width, such as 800x330")
    parser.add_argument("--text", default="1", help="size of the text: .85, 1, 1.3, 2")
    parser.add_argument("--lang", default="en", help="en, de, ar, zh-rCN ...")
    parser.add_argument("--theme", default="dark", help="dark, light")
    parser.add_argument("--bold", action="store_true", help="Android's setting for bold text")
    parser.add_argument("--dpi", type=int, help="only sharpness: the size is in dp already")
    parser.add_argument("--extremes", action="store_true")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--workers", type=int, default=2, help="each takes about 1 GB")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--prove", action="store_true")
    args = parser.parse_args()
    lab = ROOT.parents[1] / "a.py"
    if not args.wrapper and ROOT.parent.name == "w" and lab.is_file():
        args.wrapper = lab
    names = []
    for file in sorted(CODE.glob("Scenes*.kt"), key=lambda f: (f.name != "Scenes.kt", f.name)):
        for kind, name in re.findall(r'\b(Scene|bubble)\(\s*(?:name\s*=\s*)?"(\w+)"', file.read_text("utf-8")):
            names.append("Bubble" + name if kind == "bubble" else name)
    twice = {n for n in names if names.count(n) > 1}
    if twice:
        parser.error("two drawings with one name: " + ", ".join(sorted(twice)))
    if args.list:
        print("\n".join(names))
        return 0
    start = time.monotonic()
    if not args.quick:
        if build(args, ["-Pdraw", "--max-workers=3", ":app:drawing"]):
            return 1
        rest = (DRAW / "classpath.txt").read_text("utf-8").splitlines()[1:]
        (DRAW / "args.txt").write_text('-cp\n"' + os.pathsep.join(rest).replace("\\", "/") + '"\n', "utf-8")
    built = time.monotonic() - start
    if args.prove:
        # Everything that needs Android's own code and no phone.
        home = CODE.parent
        tests = [".".join(f.relative_to(home).with_suffix("").parts) for f in sorted(home.rglob("*Test.kt"))]
        with ThreadPoolExecutor(3) as pool:
            done = list(pool.map(java, tests))
        for d in done:
            print("\n".join(l for l in d.stdout.splitlines() if not l.startswith("\tat ")))
        return max(d.returncode for d in done)
    if not args.out:
        parser.error("OUT is missing")
    # "Bubble*" and such, whatever the shell made of it.
    chosen = [n for n in names if any(fnmatchcase(n, p) for p in args.pages)]
    if not chosen:
        parser.error("no such page. --list shows them")
    if args.extremes:
        looks = EXTREMES
    else:
        sizes = [tuple(map(int, s.split("x"))) for s in args.size.split(",")] if args.size else \
            [(int(w), HIGH.get(int(w), int(int(w) * 2.2))) for w in args.width.split(",")]
        looks = [(w, h, float(t), lang, theme, args.bold) for w, h in sizes for t in args.text.split(",")
                 for lang in args.lang.split(",") for theme in args.theme.split(",")]
    jobs = []
    for scene in chosen:
        for w, h, text, lang, theme, bold in looks:
            name = f"{scene}_w{w}{'' if HIGH.get(w) == h else f'x{h}'}_t{round(text * 100)}_{lang}_{theme}{'_bold' if bold else ''}"
            jobs.append({"scene": scene, "file": name, "width": w, "height": h, "text": text, "language": lang,
                         "dpi": args.dpi or (420 if w <= 412 else 320), "dark": theme == "dark", "bold": bold})
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    results = draw(jobs, out, args.workers)
    drawn = time.monotonic() - start - built
    sheets(jobs, results, out)
    count = faults(jobs, results, out)
    bad = [j["file"] for j in jobs if "faults" not in results.get(j["file"], {})]
    print(f"{len(jobs) - len(bad)} of {len(jobs)} drawn, {count} faults, in {out}")
    print(f"build {built:.0f} s, drawing {drawn:.0f} s, sheets {time.monotonic() - start - built - drawn:.0f} s")
    if bad:
        print("NOT DRAWN:", *bad)
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
