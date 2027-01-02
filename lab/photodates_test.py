"""The day an iPhone photo was taken: found without reading all of the photo, and the same day as when all of it is read.

    python lab/photodates_test.py

The photos are made here, in a temporary folder. It counts bytes, not seconds.
"""
import io, os, sys, tempfile
from pathlib import Path

LAB = Path(__file__).resolve().parent; sys.path[:0] = [str(LAB.parent / "src")]
from PIL import Image
if os.name != "nt": import native; native.k.GetUserDefaultUILanguage = lambda: 0x409          # nothing here depends on the language of Windows
import tidy

good = []
def check(name, ok, seen=""): good.append(bool(ok)); print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f": {seen}"), flush=True)


class Counted(io.FileIO):
    """A file that knows how much was read from it."""
    n = 0
    def readinto(s, b): got = super().readinto(b); Counted.n += got or 0; return got


def notes(day, big=False):
    e = Image.Exif(); e.endian = ">" if big else "<"; e[0x8769] = {0x9003: day}
    return b"Exif\0\0" + e.tobytes().removeprefix(b"Exif\0\0")


def day(path):
    """What it says, and how many bytes that took."""
    Counted.n = 0
    return tidy.exif(path).get_ifd(0x8769).get(0x9003), Counted.n


HEAD, A, B, PIECE = b"\0\0\0\x18ftypheic\0\0\0\0mif1heic", "2023:07:14 12:30:00", "2011:01:01 01:01:01", 65_536
tidy.open = lambda path, mode: io.BufferedReader(Counted(path))
with tempfile.TemporaryDirectory() as tmp:
    p = Path(tmp) / "a.heic"
    p.write_bytes(HEAD + bytes(20_000) + notes(A) + bytes(3_000_000)); said, n = day(p)
    check("notes in front of the picture: the day, without reading the picture", said == A and n < 200_000, (said, n))
    p.write_bytes(HEAD + bytes(3_000_000) + notes(A, True) + bytes(99)); said, n = day(p)
    check("notes behind the picture are found as well", said == A and n <= p.stat().st_size + PIECE, (said, n))
    p.write_bytes(HEAD + bytes(500) + notes(B) + bytes(90_000) + notes(A)); said, n = day(p)
    check("two sets of notes in one file: the first counts, as before", said == B, said)
    p.write_bytes(HEAD + bytes(3_000_000)); said, n = day(p)
    check("no notes: nothing, and the file is read once", said is None and n <= p.stat().st_size, (said, n))
    wrong = []
    for edge in (PIECE, PIECE + (1 << 18)):     # where one piece ends and the next begins
        for at in range(edge - 12, edge + 3):
            for big in (False, True):
                p.write_bytes(bytes(at) + notes(A, big) + bytes(50)); said, n = day(p)
                if said != A: wrong.append((at, big, said))
    check("notes that begin in one piece and end in the next", not wrong, wrong)
    p.write_bytes(b""); empty = day(p); p.write_bytes(HEAD + notes(A)[:8]); check("an empty file, and one that breaks off in its notes", empty == (None, 0) and day(p)[0] is None)
    with open(p, "wb") as f: f.seek(50_000_000 - 9); f.write(notes(A))
    past = day(p)
    with open(p, "wb") as f: f.seek(50_000_000 - 10); f.write(notes(A))
    last = day(p); check("it looks through the first 50 MB and no further", past[0] is None and past[1] < 50_100_000 and last[0] == A, (past, last))

import figures, lazy
lazy.warm()
before_todo = len(lazy.todo)
for _ in range(10):
    figures.figures("twenty five-year plans")
after_todo = len(lazy.todo)
check("repeated runtime re.compile in figures does not leak into lazy.todo", after_todo - before_todo <= 1, (before_todo, after_todo))
pat = lazy.re.compile(r"\d+")
try:
    got = (
        lazy.re.search(pat, "a12b").group(0),
        lazy.re.match(pat, "12b").group(0),
        lazy.re.fullmatch(pat, "12").group(0),
        lazy.re.sub(pat, "X", "a12b"),
        lazy.re.subn(pat, "X", "a12b"),
        lazy.re.findall(pat, "a1b23"),
        [m.group(0) for m in lazy.re.finditer(pat, "a1b23")],
        lazy.re.split(pat, "a1b2c"),
        lazy.re.compile(pat).search("a9b").group(0),
    )
    ok = got == ("12", "12", "12", "aXb", ("aXb", 1), ["1", "23"], ["1", "23"], ["a", "b", "c"], "9")
except Exception as e:
    ok, got = False, repr(e)
check("lazy.re module functions and re.compile accept a lazy.Pattern", ok, got)
print(f"{sum(good)} of {len(good)}"); sys.exit(sum(good) != len(good))
