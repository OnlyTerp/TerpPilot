"""The notes in lab/news come into CHANGELOG.md whole, each once and at its place, and the ones that lie there now are fit to go out. And a test that says itself how it runs is taken at its word.

    python lab/news_test.py
"""
# check.py: runs
import testpc          # also when run as a file
import shutil
import sys
import tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
import byitself as c
import news
import release

BAD = []
OLD = "# What is new\n\nEvery release.\n\n## 1.1.0\n\n### New\n\n- **Doors.** They open. Try this: \"Open the door.\"\n\n### Known gaps\n\n- Windows stay shut.\n\n## 1.0.0\n\n### New\n\n- **Walls.** They stand. Try this: \"Lean on it.\"\n\n### Known gaps\n\n- No roof.\n"


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {more}")
    if not ok:
        BAD.append(what)


def why(what):
    try:
        what()
    except ValueError as e:
        return str(e)
    return ""


# ---- notes ----
got = news.joined(OLD, {"b.md": "### Fixed\n\n- Hinges no longer squeak.\n", "a.md": "### New\n\n- **Bells.** They ring. Try this: \"Ring the bell.\"\n- **Locks.** They hold. Try this: \"Lock up.\"\n  A second line of it.\n"})
part = got.split("## 1.0.0")[0]
check("each note stands under its heading, behind the ones that were there, in the version at the top", [part.index(x) for x in ("**Doors.**", "**Bells.**", "**Locks.**", "A second line", "### Fixed", "Hinges", "### Known gaps", "Windows stay")] == sorted(part.index(x) for x in ("**Doors.**", "**Bells.**", "**Locks.**", "A second line", "### Fixed", "Hinges", "### Known gaps", "Windows stay")), got)
check("the older versions stay to the letter", got.split("## 1.0.0")[1] == OLD.split("## 1.0.0")[1])
check("  and what came of it is fit to go out", not release.problems("1.1.0", got), release.problems("1.1.0", got))
check("nothing to bring in changes nothing", news.joined(OLD, {}) == OLD, news.joined(OLD, {}))
only = OLD.split("## 1.0.0")[0].rstrip() + "\n"; check("  also when there is one version only", news.joined(only, {}) == only, news.joined(only, {}))
for what, text, says in (("no heading", "- **A.** b", "without a heading"), ("a heading nobody knows", "### Better\n- a", "no heading 'Better'"), ("a line that is no note", "### New\nHello", "begins with a hyphen"), ("nothing", "\n", "no note"), ("one that is there already", "### New\n- **Doors.** Again.", "stands there already")):
    said = why(lambda: news.joined(OLD, {"x.md": text})); check(f"{what} is said, with the name of the file", says in said and "lab/news/x.md" in said, said)
said = why(lambda: news.joined(OLD, {"x.md": "### New\n- **Bells.** One.", "y.md": "### New\n- **Bells.** Two."})); check("two files with the same title are found", "y.md" in said and "'Bells.'" in said, said)
twice = OLD.replace("- Windows stay shut.\n", "- Windows stay shut.\n- Windows stay shut.\n"); check("a line that stands there twice after a merge does not go out", any("twice" in x for x in release.problems("1.1.0", twice)))
files = news.notes(); real = next(p for p in (news.LAB.parent / "release/public/CHANGELOG.md", news.LAB.parent / "CHANGELOG.md") if p.is_file()).read_text("utf-8")
said = why(lambda: news.joined(real, files)); check("the notes that lie in lab/news now can be brought in", not said, said)
if files and not said:
    bad = release.problems((news.LAB.parent / "VERSION").read_text("utf-8").strip(), news.joined(real, files)); check("  and are fit to go out", not bad, bad)

# a small project of its own: a note that lies there keeps the release back, in the commit itself
top = Path(tempfile.mkdtemp(prefix="news-release-"))
(top / "lab/news").mkdir(parents=True); (top / "VERSION").write_text("1.1.0\n"); (top / "CHANGELOG.md").write_text(OLD, "utf-8"); (top / "lab/news/README.md").write_text("How.\n"); (top / "lab/news/bells.md").write_text("### New\n- a\n")
git = lambda *a: release.git("-c", "user.name=t", "-c", "user.email=t@example.com", *a, top=top)
git("init", "-q"); git("add", "-A"); git("commit", "-qm", "one")
try:
    release.ready(top); said = ""
except SystemExit as e:
    said = str(e)
check("a note that is not in CHANGELOG.md yet keeps the release back", "bells.md" in said and "news.py join" in said, said)
git("rm", "-q", "lab/news/bells.md"); git("commit", "-qm", "two"); check("  and without one it can go out", release.ready(top)[0] == "1.1.0")

# ---- what a test says about itself ----
check("nothing said is nothing", c.words_of("import sys\n") is None)
for line, want in (("runs", ([""], False, "")), ("strict", ([""], True, "")), ("strict | runs words", (["words"], True, "")), ("runs words | runs table en", (["words", "table en"], False, "")), ("elsewhere, a real Chrome", ([], False, "a real Chrome"))):
    got = c.words_of(f'"""x"""\n# check.py: {line}\nimport sys\n'); check(f"understood: {line}", got == want, got)
for line in ("run", "", "elsewhere", "strict | elsewhere, a Mac", "runs | runs", "runs a | runs a"):
    check(f"not understood, and said: {line!r}", why(lambda: c.words_of(f"# check.py: {line}\n")))
check("far down in a file it is no such line", c.words_of("x = 1\n" * 40 + "# check.py: runs\n") is None)
folder = Path(tempfile.mkdtemp(prefix="news-"))
for n, line in (("one", "strict"), ("two", "runs a | runs b"), ("three", "elsewhere, a Mac"), ("four", "sometimes"), ("listed", "runs again")):
    (folder / f"{n}_test.py").write_text(f"# check.py: {line}\n", "utf-8")
(folder / "silent_test.py").write_text("x = 1\n", "utf-8")
tests, strict, other = ["listed_test.py"], set(), {}; bad = c.lists(folder, tests, strict, other); shutil.rmtree(folder)
check("each goes where it says, and the lists count first", (sorted(tests), strict, other) == (["listed_test.py", "one_test.py", "two_test.py a", "two_test.py b"], {"one"}, {"three": "a Mac"}), (tests, strict, other))
check("  and what makes no sense is told with its file", [(p.name, line) for p, line, _ in bad] == [("four_test.py", 1)], bad)
print(f"{len(BAD)} failed" if BAD else "all good")
sys.exit(bool(BAD))
