"""Does Windows note every kind of edit on this drive? A backup skips reading a file only if it does: Seen in src/copies.py. For a real PC, by hand.

    .venv\\Scripts\\python lab\\changetime.py C:\\Temp E:\\folder \\\\server\\share\\folder

Name a folder on each drive to try: one on NTFS, one on a stick with exFAT or FAT32, one in the network, also as a letter if there is one. It works in a new folder in there, which is gone afterwards, and takes about a minute for each.
A plain external drive often has no journal: `fsutil usn createjournal m=33554432 a=4194304 E:` gives it one.
Every edit keeps the size and puts the write time back. On a drive that a backup relies on each one has to be noticed. On any other the answers are only shown, and what has to be right is that nothing is relied on.
It ends with 0 if all is well.
"""
import ctypes as c, mmap, os, shutil, stat, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import copies

T, SIZE, k = 1_730_000_000, 300_000, copies.k
k.SetFileInformationByHandle.argtypes = [c.c_void_p, c.c_int, c.c_void_p, c.c_uint32]


def says(path):
    """What Windows says about a file, without the rule that it has to be two seconds old: volume, number, size, write time, ChangeTime, and its place in the drive's journal."""
    h = k.CreateFileW(copies.long(str(path)), 0x80, 7, None, 3, 0, None)
    if h in (None, copies.NONE): raise c.WinError(c.get_last_error())
    times, sizes, id = (c.c_longlong * 5)(), (c.c_longlong * 3)(), (c.c_ulonglong * 3)()
    got = [bool(k.GetFileInformationByHandleEx(h, n, c.byref(x), c.sizeof(x))) for n, x in ((0, times), (1, sizes), (18, id))]; entry = copies.Seen.journal(h, 0x900EB, 3); k.CloseHandle(h)
    return got, (*id, sizes[1], times[2], times[3], entry)


def back(path): os.utime(path, (T, T))
def write(path):
    with open(path, "r+b") as f: f.write(b"new")
    back(path)
def last(path):
    with open(path, "r+b") as f: f.seek(SIZE - 1); f.write(b"!")
    back(path)
def before_closing(path):
    with open(path, "r+b") as f: f.write(b"new"); f.flush(); back(path)
def mapped(path):
    with open(path, "r+b") as f:
        with mmap.mmap(f.fileno(), 0) as m: m[:3] = b"new"; m.flush()
    back(path)
def mapped_only(path):
    with open(path, "r+b") as f:
        with mmap.mmap(f.fileno(), 0) as m: m[:3] = b"new"
def over(path): new = path.with_name("new"); new.write_bytes(b"new" + bytes(SIZE - 3)); back(new); os.replace(new, path)
def copied(path): new = path.with_name("new"); new.write_bytes(b"new" + bytes(SIZE - 3)); back(new); shutil.copy2(new, path); new.unlink()
def cut(path):
    with open(path, "r+b") as f: f.truncate(9); f.truncate(SIZE)
    back(path)
def moved(path): os.replace(path, path.with_name("away")); os.replace(path.with_name("away"), path)
def other_name(path): new = path.with_name("second name"); os.link(path, new); write(new); new.unlink()
def read_only(path): path.chmod(stat.S_IREAD); path.chmod(stat.S_IWRITE)
def only_time(path): os.utime(path, (T - 9, T - 9)); back(path)


EDITS = {"written to, and the write time put back": write, "only its last byte": last, "the time put back before it is closed": before_closing, "through memory, with a flush": mapped, "through memory, without one": mapped_only, "another file moved over it": over,
         "another file copied over it": copied, "cut off and filled up again": cut, "moved away and back": moved, "written to under a second name": other_name, "read-only and back": read_only, "only the write time, and back": only_time}


def one(folder):
    top, bad = Path(tempfile.mkdtemp(prefix="changetime ", dir=os.path.realpath(folder))), []
    def told(ok, text): print(("ok    " if ok else "FAIL  ") + text, flush=True); ok or bad.append(text)
    def fresh(name): path = top / name; path.write_bytes(bytes(SIZE)); back(path); return path
    try:
        path = fresh("first"); seen, kind = copies.Seen(top / "1.json", dict(id=1, root="", below="", **{"from": []})), c.create_unicode_buffer(261); time.sleep(2.5)
        h = k.CreateFileW(copies.long(str(path)), 0x80, 7, None, 3, 0, None); k.GetVolumeInformationByHandleW(h, None, 0, None, None, None, kind, 261); journal = copies.Seen.journal(h, 0x900F4, 0); k.CloseHandle(h); relied = seen.state(str(path)) is not None
        drive = k.GetDriveTypeW(os.path.splitdrive(str(path))[0] + "\\"); print(f"\n{folder}: {kind.value or '?'} {'with' if journal else 'without'} a journal, {({2: 'can be pulled out', 3: 'a disk of this PC', 4: 'in the network'}).get(drive, drive)}. A backup {'relies on what Windows notes here' if relied else 'reads everything here at every run'}. Windows answers {says(path)}")
        told(not relied or journal and kind.value in ("NTFS", "ReFS") and drive in (2, 3) and not str(path).startswith("\\\\"), "it relies only on NTFS and ReFS with a journal on a drive of this PC")
        if journal and kind.value in ("NTFS", "ReFS") and drive in (2, 3) and not relied: told(False, "this one could be relied on, and is not: every run reads all of it")
        for name, edit in EDITS.items():
            path = fresh("a file"); time.sleep(.05); was = says(path)[1]
            try: edit(path)
            except OSError as e: print(f"      {name}: not possible here ({e})"); path.unlink(missing_ok=True); continue
            at = time.time()
            while (now := says(path)[1]) == was and time.time() - at < 12: time.sleep(.1)
            waited = time.time() - at; text = f"{name}: " + ("not noticed" if now == was else "noticed" + f" after {waited:.1f} s" * (waited > .1) + (", by ChangeTime" if now[5] != was[5] else ", by the journal only" if now[6] != was[6] else ", by its number only" if now[:3] != was[:3] else ", but not by ChangeTime"))
            told(now != was, text) if relied else print("      " + text)
            path.unlink()
        # while a program has it open, or in memory, the change may be noted later. Then it must not be relied on
        for name in "open for writing", "still in memory, with the file closed":
            path = fresh("held"); time.sleep(2.5); was = seen.state(str(path)); f = open(path, "r+b"); m = None
            if name[0] == "o": f.write(b"new"); f.flush()
            else: m = mmap.mmap(f.fileno(), 0); m[:3] = b"new"; f.close()
            time.sleep(2.5); now = seen.state(str(path)); text = f"{name}: " + ("not relied on" if now is None else "noticed" if now != was else "TAKEN FOR UNCHANGED"); told(now is None or now != was, text) if relied else print("      " + text)
            m and m.close(); f.close(); path.unlink()
        path = fresh("set"); was = says(path)[1]; write(path); h = k.CreateFileW(copies.long(str(path)), 0x100, 7, None, 3, 0, None); times = (c.c_longlong * 5)(0, 0, 0, was[5], 0); k.SetFileInformationByHandle(h, 0, c.byref(times), 40); k.CloseHandle(h)
        print(f"      a program that sets ChangeTime itself: {'cannot be noticed, as expected. Such a change waits for the next full reading' if says(path)[1] == was else 'noticed'}"); path.unlink()
        files = [fresh(f"{n}.txt") for n in range(300)]; time.sleep(2.5); t = time.perf_counter(); [seen.state(str(x)) for x in files]; print(f"      asking takes {(time.perf_counter() - t) / 300 * 1000:.2f} ms for each file")
    finally: shutil.rmtree(top, ignore_errors=True)
    return bad


if __name__ == "__main__":
    if os.name != "nt" or len(sys.argv) < 2: sys.exit(__doc__)
    bad = {x: one(x) for x in sys.argv[1:]}; print("\n" + ("All is well." if not any(bad.values()) else f"NOT WELL: {({x: y for x, y in bad.items() if y})}")); sys.exit(any(bad.values()))
