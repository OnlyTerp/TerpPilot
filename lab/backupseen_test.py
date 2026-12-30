"""copies.Seen: what a backup read once is not read again while nothing has touched it, and everything else is read as before. Practice folders only, no scheduler, no window.

    python lab/backupseen_test.py [sequences]      how many random sequences of edits, 40 if nothing is said

On Windows it asks Windows itself, so there it also shows that ChangeTime moves on that drive. Anywhere else a few of Windows' calls are stood in for, and the time of the last change is Linux' own.
What is counted is files opened and bytes read, never time.
"""
from here import LAB, ROOT, SCRATCH
import base64, contextlib, ctypes, hashlib, json, mmap, os, random, shutil, stat, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if os.name != "nt":
    import native; native.k.GetUserDefaultUILanguage = lambda: 0x409          # backup.py asks which language to speak
import backup, copies, privacy, undo

HERE, WINDOWS, good = Path(os.path.realpath(tempfile.mkdtemp(prefix="backupseen-", dir=SCRATCH))), os.name == "nt", []
REAL = copies.k
T, DAY, sha = 1_730_000_000, 86400, lambda data: hashlib.md5(data).hexdigest()
def check(name, ok, more=""): print(("PASS  " if ok else "FAIL  ") + name + (f"   {more}" if more != "" and not ok else ""), flush=True); good.append(bool(ok))
class Killed(BaseException): "Nothing catches this, as nothing catches the end of a program."


# ---- the PC it runs on ------------------------------------------------------------
class Linux:
    """The calls of copies.py that Linux does not have, with what Windows documents for them."""
    def __init__(s): s.drive, s.kind, s.name = 3, "NTFS", {}
    def CreateFileW(s, path, access, share, *_):
        try: h = os.open(path, os.O_RDONLY)
        except OSError: return copies.NONE
        s.name[h] = path; return h
    def CloseHandle(s, h): h in s.name and (s.name.pop(h), os.close(h)); return 1
    def GetFileInformationByHandleEx(s, h, what, out, size):
        x = os.fstat(h); at = lambda ns: ns // 100 + 116444736000000000
        out._obj[:] = {0: (at(x.st_ctime_ns), at(x.st_atime_ns), at(x.st_mtime_ns), at(x.st_ctime_ns), 32), 1: (x.st_blocks * 512, x.st_size, x.st_nlink), 18: (x.st_dev, x.st_ino, 0)}[what]; return 1
    def DeviceIoControl(s, h, code, a, b, out, *_):
        """A journal in which every change of a file has a number of its own."""
        out._obj[0 if code == 0x900F4 else 3] = 7 if code == 0x900F4 else os.fstat(h).st_ctime_ns; return 1
    def GetVolumeInformationByHandleW(s, h, *a): a[-2].value = s.kind; return 1
    def GetFinalPathNameByHandleW(s, h, out, n, how): out.value = os.path.realpath(s.name[h]); return len(out.value)
    def GetDriveTypeW(s, root): return s.drive
    def CopyFileExW(s, a, b, *_): shutil.copyfile(a, b); shutil.copystat(a, b); return 1
    def __getattr__(s, name): return lambda *a: 0 if name in ("WaitForSingleObject", "GetVolumeInformationW") else 1


class Without:
    """Windows itself, on a drive that keeps no journal: one is stood in for, and what needs a real one is left out."""
    def __getattr__(s, name): return getattr(REAL, name)
    def DeviceIoControl(s, h, code, a, b, out, *_):
        x = (ctypes.c_longlong * 5)(); REAL.GetFileInformationByHandleEx(h, 0, ctypes.byref(x), 40); out._obj[0 if code == 0x900F4 else 3] = 7 if code == 0x900F4 else x[3]; return 1


def keeps_one():
    h = REAL.CreateFileW(copies.long(str(HERE)), 0x80, 7, None, 3, 0x02000000, None); x = copies.Seen.journal(h, 0x900F4, 0); REAL.CloseHandle(h); return bool(x)
JOURNALED = WINDOWS and keeps_one()


class PC:
    """What copies.py calls, counted, and told otherwise where a test wants that: says {(path, what, which number): value} in place of what Windows says about a file."""
    def __init__(s): s.real, s.says, s.locked, s.writing, s.paths, s.skew, s.calls, s.at = REAL if JOURNALED else Without() if WINDOWS else Linux(), {}, set(), set(), {}, 10.0, 0, None; s.reset()
    def __getattr__(s, name): return getattr(s.real, name)
    def reset(s): s.opened, s.read = [], 0
    def CreateFileW(s, path, access, share, *rest):
        s.step("ask")
        if path in s.locked or path in s.writing and not share & 2: return copies.NONE
        h = s.real.CreateFileW(path, access, share, *rest); s.paths[h] = path; s.calls += 1; return h
    def GetFileInformationByHandleEx(s, h, what, out, size):
        return s.told(h, what, out, s.real.GetFileInformationByHandleEx(h, what, out, size))
    def DeviceIoControl(s, h, code, a, b, out, *rest): return s.told(h, code, out, s.real.DeviceIoControl(h, code, a, b, out, *rest))
    def told(s, h, what, out, ok):
        for (path, kind, n), x in s.says.items():
            if kind == what and path == s.paths[h]: out._obj[n] = x(out._obj[n]) if callable(x) else x
        return ok
    def step(s, what):
        """The program ends here, or something else happens at this moment."""
        if s.at: s.at(what)
    def open(s, path, mode="r", *a, **k):
        if mode != "rb": s.step("write"); return open(path, mode, *a, **k)
        s.step("open")
        if path in s.locked: raise PermissionError(13, "Permission denied")
        s.opened.append(path); return Reads(s, open(path, "rb"))
    def time(s): return time.time() + s.skew
    def time_ns(s): return time.time_ns() + int(s.skew * 1e9)


class Reads:
    def __init__(s, pc, f): s.pc, s.f = pc, f
    def __enter__(s): return s
    def __exit__(s, *_): s.f.close()
    def read(s, n): s.pc.step("read"); data = s.f.read(n); s.pc.read += len(data); return data


def at(module, pc):
    """copies.py on this PC. The clock is ten seconds ahead, or every test would have to wait two for its files to be old enough."""
    module.k, module.open, module.time = pc, pc.open, Fake(time=pc.time, time_ns=pc.time_ns, sleep=time.sleep)
    if not WINDOWS: module.long, module.stat = lambda path: path, Fake(S_ISDIR=stat.S_ISDIR, S_IWRITE=0o600)          # Linux would take it for "to write, and not to read"
    return module


def tick(): time.sleep(.02 if WINDOWS else .005)          # as long as Windows' clock may stand still: edits of one moment have one ChangeTime
def put(path, data, when=T):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists(): path.chmod(stat.S_IWRITE | stat.S_IREAD)
    path.write_bytes(data); os.utime(path, (when, when)); return path
def over(path, data, when=T): new = put(path.with_name("new one"), data, when); path.chmod(stat.S_IWRITE | stat.S_IREAD); os.replace(new, path); return path
def link(at, to): __import__("_winapi").CreateJunction(str(to), str(at)) if WINDOWS else os.symlink(to, at)
def gone(top): shutil.rmtree(top, onerror=lambda f, path, e: (os.chmod(path, stat.S_IWRITE), f(path)))          # read-only files too
def unlink(at): os.rmdir(at) if WINDOWS else os.unlink(at)


class World:
    """One set of originals with one backup of them. module: which copies.py. remembers: with the record, as Windows' scheduler runs it."""
    def __init__(s, name, module=copies, remembers=True, pc=None):
        s.top, s.module, s.remembers, s.pc = HERE / name, module, remembers, pc or PC(); s.src, s.to, s.file, s.id = s.top / "src", s.top / "to", s.top / "data/1.json", 1
        for x in (s.src, s.to, s.file.parent): x.mkdir(parents=True)
        s.copy = s.to / "Documents"; s.plan = dict(id=1, what="D", where="there", root=str(s.to), below="", drive=None, days=[6], at="19:00", **{"from": [[str(s.src), "Documents"]]}); s.save()
    def save(s): s.file.write_text(json.dumps(s.plan), "utf-8")
    book = property(lambda s: s.file.with_suffix(".seen.json"))
    def run(s):
        """What it reports, with the folder left out, so that two of them can be compared."""
        tick(); at(s.module, s.pc); s.pc.reset()
        try: r = s.module.run(s.plan, **({"seen": copies.Seen(s.file, s.plan)} if s.remembers else {}))
        except s.module.Away as e: return {"away": str(e)}
        finally: tick()
        cut = lambda path: str(path).replace(str(s.top), "")
        return dict(r, left=sorted([cut(a), b] for a, b in r["left"]), stayed=sorted(map(cut, r["stayed"])))
    def settled(s):
        """The second run reads all of it once. After that nothing is left to read."""
        s.run(); s.run(); return s
    def tree(s): return {str(p.relative_to(s.to)): "link" if p.is_symlink() else sha(p.read_bytes()) for p in s.to.rglob("*") if p.is_file()}
    def reads(s, *files): return sorted(set(s.pc.opened)) == sorted(copies.long(str(x)) for x in files)


def fresh(name, files=("a.txt", "b.txt"), data=b"old text", **more):
    w = World(name, **more); [put(w.src / x, data) for x in files]; return w.settled()


# ---- what it is for ----------------------------------------------------------------
def counts():
    w = World("counts"); size = (1 << 20) + 5; [put(w.src / f"{'sub/' * (n % 2)}{n}.bin", bytes([n]) * size) for n in range(20)]
    first = w.run(); check("the first run copies and reads nothing back", first["new"] == 20 and w.pc.read == 0 and not w.pc.opened and not w.pc.calls, first)
    second = w.run(); check("the second reads both sides of every file, once", second["same"] == 20 and w.pc.read == 40 * size and len(w.pc.opened) == 40, w.pc.read)
    book = w.book.read_bytes(); third = w.run(); check("from then on nothing is read, and it says the same", third == second and w.pc.read == 0 and not w.pc.opened, (third, w.pc.read))
    check("and nothing is written again either", w.book.read_bytes() == book)
    put(w.src / "0.bin", b"x" * size); r = w.run(); check("one that was edited: only that one is read and copied", r["changed"] == 1 and r["same"] == 19 and w.reads(w.src / "0.bin", w.copy / "0.bin") and (w.copy / "0.bin").read_bytes() == b"x" * size, r)
    (w.src / "2.bin").unlink(); w.run(); rows = json.loads(w.book.read_text())["rows"]; check("one that is deleted goes out of the record", len(base64.b64decode(rows)) == 19 * 24, len(rows))
    w = World("many"); [put(w.src / f"{n}.txt", b"") for n in range(500)]; w.settled(); each = w.book.stat().st_size / 500; check("less than 40 bytes for each file", each < 40, each)
    w = World("scheduled"); put(w.src / "a.txt", b"text"); at(copies, w.pc); codes = [(copies.main(str(w.file)), time.sleep(.02))[0] for _ in range(2)]; w.pc.reset(); check("the program that Windows starts goes by the record", [*codes, copies.main(str(w.file))] == [0, 0, 0] and w.book.exists() and w.pc.read == 0, (codes, w.pc.read))
    text = w.book.read_text(); check("no name and no path stands in it", not any(x in text for x in (".txt", "Documents", HERE.name)) and set(json.loads(text)) == {"sum", "key", "rows"}, text[:200])


def edits():
    """Same size and same write time every time: only the third time tells."""
    for side in ("original", "copy"):
        w = fresh("edit " + side); mine, other = (w.src, w.copy) if side == "original" else (w.copy, w.src)
        put(mine / "a.txt", b"new text"); r = w.run()
        check(f"{side}: edited, with its size and write time kept", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == (w.src / "a.txt").read_bytes() and w.reads(mine / "a.txt", other / "a.txt"), (r, w.pc.opened))
        w.run(); w.run(); over(mine / "b.txt", b"new text"); r = w.run()
        check(f"{side}: another file in its place, of the same size and time", r["changed"] == 1 and (w.copy / "b.txt").read_bytes() == (w.src / "b.txt").read_bytes(), r)
        w.run(); w.run(); w.pc.reset(); os.replace(mine / "a.txt", w.top / "aside"); os.replace(mine / "b.txt", mine / "a.txt"); os.replace(w.top / "aside", mine / "b.txt"); w.run()
        check(f"{side}: two of them swapped are read again", len(w.pc.opened) >= 4, w.pc.opened)
        w = fresh("write " + side); mine = w.src if side == "original" else w.copy; name = str(mine / "a.txt")
        # A program that keeps the file open: Windows may note the change only when it is closed
        still = unnoted(w.pc, name); put(mine / "a.txt", b"new text"); w.pc.says = still; w.pc.writing = {copies.long(name)}; r = w.run()
        check(f"{side}: still open for writing, and Windows has not noted the edit yet: read", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == (w.src / "a.txt").read_bytes(), r)


def through_memory():
    """A program writes through memory and never flushes: ChangeTime stays as it was, on NTFS too. Only the journal has it."""
    for side in ("original", "copy"):
        w = fresh("memory " + side); path = (w.src if side == "original" else w.copy) / "a.txt"; name = copies.long(str(path)); w.pc.says = {(name, 0, 3): asks(w.pc, str(path), 0)[3]}; put(path, b"new text"); r = w.run()
        check(f"{side}: an edit that only the journal has is found", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == (w.src / "a.txt").read_bytes(), (r, w.pc.opened))
        if JOURNALED:
            w = fresh("really memory " + side, data=bytes(300_000)); path = (w.src if side == "original" else w.copy) / "a.txt"; was = [asks(w.pc, str(path), x) for x in (0, JOURNAL)]
            with open(path, "r+b") as f:
                with mmap.mmap(f.fileno(), 0) as m: m[:3] = b"new"
            for _ in range(300):
                if asks(w.pc, str(path), JOURNAL) != was[1]: break
                time.sleep(.1)
            print("     ChangeTime " + ("stood still" if asks(w.pc, str(path), 0)[3] == was[0][3] else "moved")); r = w.run(); check(f"{side}: and a real one, by Windows itself", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == (w.src / "a.txt").read_bytes(), r)
            # A mapping that outlives its handles is noted only the first time it reaches the disk, but while there is one Windows lets nobody say that nobody may write
            w = fresh("held in memory " + side, ["a.txt"]); path = (w.src if side == "original" else w.copy) / "a.txt"; k = ctypes.WinDLL("kernel32"); P = ctypes.c_void_p
            k.CreateFileW.restype = k.CreateFileMappingW.restype = k.MapViewOfFile.restype = P; k.CreateFileW.argtypes, k.CreateFileMappingW.argtypes, k.MapViewOfFile.argtypes = REAL.CreateFileW.argtypes, [P, P, *[ctypes.c_uint32] * 3, P], [P, *[ctypes.c_uint32] * 3, ctypes.c_size_t]
            h = k.CreateFileW(copies.long(str(path)), 0xC0000000, 7, None, 3, 0, None); m = k.CreateFileMappingW(h, None, 4, 0, 0, None); v = k.MapViewOfFile(m, 2, 0, 0, 0); [k.CloseHandle(P(x)) for x in (m, h)]; w.run(); w.pc.reset(); w.run()
            check(f"{side}: still in the memory of a program that has closed it: read every time", v and w.reads(w.src / "a.txt", w.copy / "a.txt"), w.pc.opened); k.UnmapViewOfFile(P(v))


DRIVE, JOURNAL = 0x900F4, 0x900EB          # what the journal says about the drive, and about a file
def asks(pc, path, what):
    x = {0: ctypes.c_longlong * 5, 1: ctypes.c_longlong * 3, 18: ctypes.c_ulonglong * 3, JOURNAL: ctypes.c_longlong * 128}[what](); h = pc.real.CreateFileW(copies.long(path), 0x80, 7, None, 3, 0, None); n = ctypes.c_uint32()
    pc.real.DeviceIoControl(h, what, None, 0, ctypes.byref(x), ctypes.sizeof(x), ctypes.byref(n), None) if what == JOURNAL else pc.real.GetFileInformationByHandleEx(h, what, ctypes.byref(x), ctypes.sizeof(x)); pc.real.CloseHandle(h); return list(x)
def unnoted(pc, path): return {(copies.long(path), what, 3): asks(pc, path, what)[3] for what in (0, JOURNAL)}


def each_sign():
    """All that Windows says stays as it was, but for one thing."""
    for side in ("original", "copy"):
        w = fresh("sign " + side, ["a.txt"]); path = str((w.src if side == "original" else w.copy) / "a.txt"); name = copies.long(path)
        w.run(); check(f"{side}: nothing changed, nothing read", not w.pc.opened)
        for what, n, sign in ((1, 1, "size"), (0, 2, "write time"), (18, 1, "file number"), (18, 2, "second half of the file number"), (18, 0, "volume"), (0, 3, "ChangeTime"), (JOURNAL, 3, "place in the journal")):
            now = asks(w.pc, path, what)[n]; w.pc.says = {(name, what, n): now - 1 if sign == "ChangeTime" else now + 1}; w.run()
            check(f"{side}: another {sign} alone is enough to read both", w.reads(w.src / "a.txt", w.copy / "a.txt"), w.pc.opened); w.pc.says = {}; w.run()


def cannot_tell():
    """No ChangeTime, or one that proves nothing: all of it is read at every run, as before."""
    now = time.time_ns() // 100 + 116444736000000000
    for side in ("original", "copy"):
        for name, value in dict(an_old=now - 10**9, no=0, a_negative=-5, a_future=now + 10**12, a_brand_new=now - 10**7).items():
            w = World(f"time {side} {name}"); put(w.src / "a.txt", b"text"); w.pc.says = {(copies.long(str(x / "a.txt")), 0, 3): value if (x == w.src) == (side == "original") else 10**17 for x in (w.src, w.copy)}; w.pc.time_ns = lambda: (now - 116444736000000000) * 100          # this clock stands still
            for _ in range(3): w.run()
            check(f"{side}: {name.replace('_', ' ')} ChangeTime: {'not read again' if value == now - 10**9 else 'read every time'}", w.book.exists() and not w.pc.opened if value == now - 10**9 else len(w.pc.opened) == 2 and not w.book.exists(), w.pc.opened)
    for no in (0, 1, 18):
        w = World(f"fails {no}"); put(w.src / "a.txt", b"text"); w.pc.GetFileInformationByHandleEx = lambda h, what, *a, no=no, pc=w.pc: what != no and PC.GetFileInformationByHandleEx(pc, h, what, *a); [w.run() for _ in range(3)]; check(f"Windows does not answer one of the questions ({no}): read every time", len(w.pc.opened) == 2)
    for name, kind, drive in ("FAT", "FAT32", 2), ("exFAT", "exFAT", 2), ("a drive in the network that says NTFS", "NTFS", 4), ("a drive that Windows does not know", "NTFS", 0), ("another kind", "NTFS2", 3), ("a disk in memory", "NTFS", 6):
        w = World(name); [put(w.src / f"{n}.txt", b"text") for n in range(30)]
        def says(h, *a, kind=kind): a[-2].value = kind; return 1
        w.pc.GetVolumeInformationByHandleW, w.pc.GetDriveTypeW = says, lambda root, drive=drive: drive; w.run(); w.pc.calls = 0; w.run(); w.run()
        check(f"{name}: read every time, and Windows is asked once in a run", len(w.pc.opened) == 60 and w.pc.read == 60 * 4 and w.pc.calls == 2 and not w.book.exists(), (len(w.pc.opened), w.pc.calls))
    for name, no in ("keeps no journal", (DRIVE, JOURNAL)), ("says nothing about a file", (JOURNAL,)):
        w = World(name); put(w.src / "a.txt", b"text"); w.pc.DeviceIoControl = lambda h, code, *a, no=no, pc=w.pc: code not in no and PC.DeviceIoControl(pc, h, code, *a); [w.run() for _ in range(3)]; check(f"a drive that {name}: read every time", len(w.pc.opened) == 2 and not w.book.exists(), w.pc.opened)
    w = fresh("new journal", ["a.txt"]); w.pc.says = {(copies.long(str(x / "a.txt")), DRIVE, 0): 99 for x in (w.src, w.copy)}; w.run(); check("the journal was made anew: everything is read", len(w.pc.opened) == 2)
    w = World("one side"); put(w.src / "a.txt", b"text"); w.pc.says = {(copies.long(str(w.copy / "a.txt")), 18, 0): 7}
    def says(h, *a): a[-2].value = "exFAT" if str(w.to) in w.pc.paths[h] else "NTFS"; return 1
    w.pc.GetVolumeInformationByHandleW = says; [w.run() for _ in range(3)]; check("only the stick is of the other kind: both are read", len(w.pc.opened) == 2 and w.pc.read == 8)


def held():
    for side in ("original", "copy"):
        w, old = fresh("held " + side), fresh("held before " + side, remembers=False)
        for x in (w, old): x.pc.locked = {copies.long(str((x.src if side == "original" else x.copy) / "a.txt"))}
        a, b = w.run(), old.run(); check(f"{side} is locked: said just as without the record", a == b and a["missing"] == 1 and a["same"] == 1, (a, b))
        w.pc.locked = set(); w.run(); check("and it is read again when it is free", w.reads(w.src / "a.txt", w.copy / "a.txt"))
    w, old, look = fresh("cloud"), fresh("cloud before", remembers=False), copies.look
    def far(path): x = look(path); return Fake(**{n: getattr(x, n) for n in ("st_dev", "st_ino", "st_size", "st_mtime", "st_mtime_ns", "st_reparse_tag")}, st_file_attributes=0x1000) if x and "Documents" in path else x
    with patch.object(copies, "look", far): a, b = w.run(), old.run()
    check("the copy is only in the cloud: said just as without the record", a == b and a["missing"] == 2 and "cloud" in a["left"][0][1], (a, b))
    if WINDOWS:          # by Windows itself, and not by what stands in for it
        k = ctypes.WinDLL("kernel32"); k.CreateFileW.restype, k.CreateFileW.argtypes = ctypes.c_void_p, REAL.CreateFileW.argtypes; k.CloseHandle.argtypes = [ctypes.c_void_p]
        for name, access, share, missing in ("locked", 0x80000000, 0, 1), ("open for writing", 0x40000000, 7, 0):
            w = fresh("really " + name); h = k.CreateFileW(copies.long(str(w.src / "a.txt")), access, share, None, 3, 0, None); assert h != copies.NONE
            try: r = w.run()
            finally: k.CloseHandle(h)
            check(f"the original is really {name}: not taken for the same unread", r["missing"] == missing and (missing or w.reads(w.src / "a.txt", w.copy / "a.txt")), (r, w.pc.opened))


def meanwhile():
    """Somebody writes to one of them while the two are being compared, and puts size and write time back."""
    big = (1 << 20) * 2 + 7          # three blocks, and the empty one at the end: two reads for each
    for side in ("original", "copy"):
        for moment, when in dict(before=("open", 1), start=("read", 1), middle=("read", 4), after_the_last=("read", 8)).items():
            for how in (put, over):
                if WINDOWS and how is over and when != ("open", 1): continue          # Windows does not let go of a file that is being read
                w = World(f"meanwhile {side} {moment} {how.__name__}"); put(w.src / "a.bin", b"a" * big); w.run(); path, n = (w.src if side == "original" else w.copy) / "a.bin", []
                def edit(what):
                    if what == when[0]:
                        n.append(1)
                        if len(n) == when[1]: how(path, b"a" * (big - 1) + b"b")
                w.pc.at = edit; w.run(); w.pc.at = None; done = len(n) >= when[1]; none = not w.book.exists(); r = w.run()
                check(f"{side}, edited {moment.replace('_', ' ')} block, by {how.__name__}: never written down as read", done and none and (w.copy / "a.bin").read_bytes() == (w.src / "a.bin").read_bytes(), (len(n), none, r))


def ended():
    """The program is ended at each single step it takes: the next run gives what it would have given."""
    steps, old = [], fresh("ended before", ["a.txt", "b.txt", "c.txt"], remembers=False); put(old.src / "b.txt", b"new text"); want = old.run()
    w = fresh("ended count", ["a.txt", "b.txt", "c.txt"]); put(w.src / "b.txt", b"new text"); w.pc.at = steps.append; w.run(); n = len(steps); bad = []
    for i in range(n):
        w = fresh(f"ended {i}", ["a.txt", "b.txt", "c.txt"]); put(w.src / "b.txt", b"new text"); left = [i]
        def end(what):
            left[0] -= 1
            if left[0] < 0: raise Killed
        w.pc.at = end
        with contextlib.suppress(Killed): w.run()
        w.pc.at = None; got = w.run()
        if got != want or w.tree() != old.tree(): bad.append((i, steps[i], got))
    check(f"ended at any of {n} steps, also while the record is written: nothing is taken for read that was not", not bad and "write" in steps, bad[:2])
    # half of the new record is on the disk, or all of it, and it has not taken the old one's place
    for name in ("fsync", "replace"):
        w = fresh("ended at " + name); put(w.src / "a.txt", b"new text"); book = w.book.read_bytes()
        def stop(*a): raise Killed
        with patch.object(copies.os, name, stop), contextlib.suppress(Killed): w.run()
        check(f"ended at {name}: the old record stands, whole", w.book.read_bytes() == book and w.run()["changed"] == 1 and (w.copy / "a.txt").read_bytes() == b"new text")
    w = fresh("disk full"); put(w.src / "a.txt", b"new text")
    def full(n): raise OSError(28, "full")
    with patch.object(copies.os, "fsync", full): r = w.run()
    check("the record cannot be written: the backup goes on", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == b"new text", r)
    w = fresh("taken away"); w.pc.at = lambda what: what == "ask" and (w.book.unlink(missing_ok=True), w.file.unlink(missing_ok=True)); put(w.src / "a.txt", b"new text"); w.run(); check("the plan is deleted while it runs: no record comes back", not list(w.file.parent.iterdir()), list(w.file.parent.iterdir()))
    w = World("taken early"); put(w.src / "a.txt", b"text"); w.run(); w.pc.at = lambda what: what == "ask" and w.file.unlink(missing_ok=True); w.run(); check("nor when there was none yet", not list(w.file.parent.iterdir()))
    w = fresh("found out"); w.pc.at = lambda what: what == "ask" and w.book.unlink(missing_ok=True); put(w.src / "a.txt", b"new text"); w.run(); check("a check took the record away while it runs: nor here", not w.book.exists())


def damaged():
    w = fresh("damaged"); whole = w.book.read_bytes(); d = json.loads(whole); r = random.Random(4); other = fresh("another plan"); rows = base64.b64decode(d["rows"])
    def bits(n): x = bytearray(whole); x[n % len(x)] ^= 1 << r.randrange(8); return bytes(x)
    later = lambda: json.dumps(dict(d, rows=base64.b64encode(rows[:16] + (10**12).to_bytes(8, "little") + rows[24:]).decode())).encode()
    for name, data in {"missing": None, "empty": b"", "cut off": whole[:-9], "only zeros": bytes(len(whole)), "a list": b"[1]", "nested": b"[" * 5000, "without its sum": json.dumps({x: y for x, y in d.items() if x != "sum"}).encode(), "of numbers": b'{"sum":1,"key":2,"rows":3}',
                       "without its last row": json.dumps(dict(d, rows=base64.b64encode(rows[:-24]).decode())).encode(), "with another day": later(), "from another plan": other.book.read_bytes()}.items():
        w.book.unlink(missing_ok=True); data is None or w.book.write_bytes(data); res = w.run(); check(f"a record that is {name}: both sides of everything are read", res["same"] == 2 and w.pc.read == 2 * 2 * 8, (res, w.pc.read))
        w.run(); check("   and after that it is right again", w.pc.read == 0 or data == whole[:0] and w.pc.read == 0)
    bad = []
    for n in range(0, len(whole), max(1, len(whole) // 150)):
        w.book.write_bytes(bits(n)); w.run()
        if w.pc.read != 32: bad.append((n, w.pc.read))
    check("a flipped bit anywhere: everything is read", not bad, bad)
    w.book.write_bytes(whole)
    for name, more in dict(another_number=dict(id=2), other_folders={"from": [[str(w.src), "Documents"], [str(w.top / "none"), "More"]]}, another_drive=dict(drive=[0, "x"])).items():
        w.book.write_bytes(whole); real, w.plan = w.plan, dict(w.plan, **more); w.run(); check(f"the plan has {name.replace('_', ' ')} now: everything is read", w.pc.read == 32, w.pc.read); w.plan = real
    # one that was put back from an old backup of the data folder is still true, or says nothing
    w.book.unlink(); w.run(); old = w.book.read_bytes(); put(w.src / "a.txt", b"new text"); w.run(); w.run(); w.book.write_bytes(old); put(w.copy / "a.txt", b"bad text"); r = w.run(); check("an old record put back: what was edited since is read", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == b"new text", r)


def ages():
    w = World("ages"); [put(w.src / f"{n}.txt", b"text") for n in range(300)]; w.settled(); start, by_day = w.pc.skew, []
    for day in range(1, 30): w.pc.skew = start + day * DAY; w.run(); by_day.append(len(w.pc.opened) // 2)
    check("everything is read again within four weeks, and nothing in the first 13 days", sum(by_day[:28]) >= 300 and not any(by_day[:13]), by_day); check("and never more than a third of it in one night", max(by_day) < 100, by_day)
    w = World("weekly"); [put(w.src / f"{n}.txt", b"text") for n in range(100)]; w.settled(); start, n = w.pc.skew, []
    for week in range(1, 5): w.pc.skew = start + week * 7 * DAY - 60; w.run(); n.append(len(w.pc.opened) // 2)
    check("also with one run a week, a minute early", sum(n) >= 100 and n[0] == 0, n)
    w = fresh("back"); start = w.pc.skew; w.pc.skew -= 3600; w.run(); check("the clock was put back: everything is read", len(w.pc.opened) == 4); w.pc.skew = start; put(w.copy / "a.txt", b"bad text"); r = w.run(); check("and an edit under the wrong clock is found", r["changed"] == 1, r)
    w = World("back, old files"); put(w.src / "a.txt", b"text"); w.pc.says = {(copies.long(str(x / "a.txt")), 0, 3): 10**17 for x in (w.src, w.copy)}; w.settled(); w.run(); none = not w.pc.opened; w.pc.skew -= 3600; w.run(); check("also when no file has changed for years", none and len(w.pc.opened) == 2, w.pc.opened)


def places():
    """Drives and folders that are not the ones they seem to be."""
    w = fresh("link", ["sub/a.txt", "b.txt"]); os.replace(w.copy / "sub", w.top / "moved"); link(w.copy / "sub", w.top / "moved"); old = fresh("link before", ["sub/a.txt", "b.txt"], remembers=False); os.replace(old.copy / "sub", old.top / "moved"); link(old.copy / "sub", old.top / "moved")
    a, b = w.run(), old.run(); check("a link stands in for a folder of the backup, with the very same files behind it: said as before", a == b and a["missing"] == 1 and "linked" in a["left"][0][1], (a, b))
    for x in (w, old): unlink(x.copy / "sub"); os.replace(x.top / "moved", x.copy / "sub")
    r = w.run(); check("and when the folder is back, all is well", r["same"] == 2, r)
    w = fresh("hard"); (w.copy / "a.txt").unlink(); os.link(w.src / "a.txt", w.copy / "a.txt"); r = w.run(); check("a hard link to the original is no copy", r["missing"] == 1 and "linked" in r["left"][0][1], r)
    w = fresh("unplugged"); os.replace(w.to, w.top / "drawer"); r = w.run(); check("the drive is not there: the record stays", "away" in r and w.book.exists(), r); put(w.top / "drawer/Documents/a.txt", b"bad text"); os.replace(w.top / "drawer", w.to); r = w.run(); check("it is back, and somebody edited a copy on it: found", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == b"old text", r)
    # it goes while the files are being looked at, and comes back with a damaged one
    w = fresh("pulled out", [f"{n}.txt" for n in range(9)]); left = [7]
    def pull(what):
        left[0] -= what == "ask"
        if left[0] == 0 and w.to.exists(): os.replace(w.to, w.top / "drawer")
    w.pc.at = pull
    try: r = w.run()
    except OSError as e: r = e          # said as "something went wrong", as before
    w.pc.at = None; check("the drive is pulled out in the middle", not w.to.exists(), r); [put(w.top / f"drawer/Documents/{n}.txt", b"bad text") for n in range(9)]; os.replace(w.top / "drawer", w.to); r = w.run(); check("and is back with other copies: every one is found", r["changed"] == 9, r)
    # another drive with the same names under the same path; the same one, formatted and filled again: everything is as before but the volume, and what is in the files
    w = fresh("other drive"); was = {x: {n: asks(w.pc, str(w.copy / x), n) for n in (0, 1, 18, JOURNAL)} for x in ("a.txt", "b.txt")}; os.replace(w.to, w.top / "drawer"); [put(w.copy / x, b"bad text") for x in was]
    def like_before(volume): w.pc.says = {(copies.long(str(w.copy / x)), what, n): v[what][n] + (volume if what == 18 and n == 0 else 0) for x, v in was.items() for what, n in ((0, 2), (0, 3), (JOURNAL, 3), (1, 1), (18, 0), (18, 1), (18, 2))}
    like_before(1); r = w.run(); check("another drive, or this one formatted, with the same numbers and times on every file: read, and put right", r["changed"] == 2 and (w.copy / "a.txt").read_bytes() == b"old text", r)
    w = fresh("letter"); new = w.top / "F"; os.replace(w.to, new); w.plan["root"] = str(new); w.to, w.copy = new, new / "Documents"; r = w.run(); check("the same drive in another place: everything is read once", r["same"] == 2 and w.pc.read == 32, w.pc.read); w.run(); check("   and then not any more", w.pc.read == 0)


def app():
    """What TerpPilot itself does with the record: checking a backup, ending one, deleting everything."""
    w = fresh("app", ["a.txt", "b.txt"]); data = w.top / "app"; (data / "backups").mkdir(parents=True); w.file = data / "backups/1.json"; w.plan["made"] = 1; w.save(); w.settled(); book = w.book.read_bytes()
    host = Fake(data=data, terppilot=Fake(check=lambda: None, report="", past=undo.Past()), addons={}, log=lambda *a, **k: None, approve=lambda *a: True, s=Fake()); rows = {"1": 1}; tasks = Fake(list=lambda: dict(rows), drop=lambda id: rows.pop(str(id), None))
    b = backup.Backup(host, tasks, wait=9999); at(copies, w.pc)
    def checked(): w.pc.reset(); return b.verify(dict(what="all"))
    for name, text in ("whole", book), ("empty", b""), ("damaged", book[:-20]), ("missing", None):
        w.book.unlink(missing_ok=True); text is None or w.book.write_bytes(text); said = checked()
        check(f"Check my backup, with a record that is {name}: both sides of everything are read, and it stays as it is", "2 matches" in said and w.pc.read == 32 and len(w.pc.opened) == 4 and (w.book.read_bytes() if w.book.exists() else None) == text, (said, w.pc.read))
    # the disk damaged a copy: nobody touched it, so Windows has noted nothing
    w.book.write_bytes(book); path = str(w.copy / "a.txt"); same = unnoted(w.pc, path); put(w.copy / "a.txt", b"rot text"); w.pc.says = same
    w.run(); check("a copy that the disk damaged is not found by the next run", w.pc.read == 0); said = checked(); check("Check my backup finds it, and takes the record away", "1 different" in said and not w.book.exists(), said)
    r = w.run(); check("so the next run puts it right", r["changed"] == 1 and (w.copy / "a.txt").read_bytes() == b"old text", r); w.pc.says = {}
    w.settled(); w.book.with_suffix(".new").write_text("half"); b.back(b.plans["1"]); check("the backup is stopped: its record goes with the plan", not list((data / "backups").iterdir()), list((data / "backups").iterdir()))
    w.save(); w.settled(); p = privacy.Privacy.__new__(privacy.Privacy); p.host = host; there = w.book.exists(); check("delete everything takes the folder it is in", there and any(name == "backups" and goes for name, _, goes in privacy.FILES))
    (data / "backups/1.seen.new").write_text("half"); privacy.unfinished(data, 1); check("half a record from a power cut goes when he says forget", not (data / "backups/1.seen.new").exists() and w.book.exists())
    w.file.write_text("{"); rows["1"] = 1; b2 = backup.Backup(host, tasks, wait=9999); b2.list({}); check("a damaged plan is put aside: its record goes", not w.book.exists(), list((data / "backups").iterdir())); [x.close() for x in (b, b2)]


# ---- any order of anything ----------------------------------------------------------
NAMES = "a.txt", "b.txt", "sub/c.txt", "sub/d.txt", "sub/deep/e.txt"
TEXTS = b"one text", b"two text", b"six text", b"longer than those"


def edit(w, op, side, x, y, data, when):
    """One thing that somebody does, on the original's side or on the copy's. The same in both worlds."""
    top = w.src if side else w.copy; a, b, there = top / x, top / y, w.copy.exists(); keeps = lambda p: p.stat().st_mtime
    if op == "record":
        if w.remembers and w.book.exists() and (raw := w.book.read_bytes()):
            w.book.write_bytes((b"", raw[:when % len(raw)], bytes([raw[0] ^ 4]) + raw[1:], raw[:200] + bytes([raw[200 % len(raw)] ^ 1]) + raw[201:])[when % 4])
    elif op == "clock": w.pc.skew += (-3600, 3600, -DAY, DAY, 20 * DAY)[when % 5]
    elif op == "ended":
        if w.remembers:
            left = [when % 40]
            def end(what):
                left[0] -= 1
                if left[0] < 0: raise Killed
            real = copies.shutil; w.pc.at = end; copies.shutil = Fake(disk_usage=lambda path: Fake(free=0))          # it does not come to the copying, which the other world did not begin either
            try: w.run()
            except Killed: pass
            finally: w.pc.at, copies.shutil = None, real
    elif not there and not side: pass
    elif op == "swap folders" and (top / "sub").is_dir() and os.path.realpath(top / "sub") == str(top / "sub"): os.replace(top / "sub", w.top / "aside"); shutil.copytree(w.top / "aside", top / "sub"); gone(w.top / "aside")
    elif op == "away and back" and (top / "sub").exists(): os.replace(top / "sub", w.top / "aside"); os.replace(w.top / "aside", top / "sub")
    elif op == "link" and not side:
        if (w.top / "linked").exists(): unlink(w.copy / "sub"); os.replace(w.top / "linked", w.copy / "sub")
        elif (w.copy / "sub").is_dir(): os.replace(w.copy / "sub", w.top / "linked"); link(w.copy / "sub", w.top / "linked")
    elif not a.is_file():
        if op in ("edit", "new", "keep") and side: put(a, data, when)
    elif op == "keep": put(a, data[:a.stat().st_size].ljust(a.stat().st_size, b"."), keeps(a))
    elif op == "edit": put(a, data, when)
    elif op == "touch": a.chmod(stat.S_IWRITE | stat.S_IREAD); os.utime(a, (when, when))
    elif op == "both":
        for n, p in enumerate((w.src / x, w.copy / x)):
            if p.is_file(): put(p, (data if when % 2 else data[::-1] if n else data), T)
    elif op == "over": over(a, data[:a.stat().st_size].ljust(a.stat().st_size, b"."), keeps(a))
    elif op == "swap" and b.is_file() and x != y: os.replace(a, w.top / "aside"); os.replace(b, a); os.replace(w.top / "aside", b)
    elif op == "moved over" and b.is_file() and x != y: b.chmod(stat.S_IWRITE | stat.S_IREAD); os.replace(a, b)
    elif op == "delete": a.chmod(stat.S_IWRITE | stat.S_IREAD); a.unlink()
    elif op == "read-only": a.chmod(stat.S_IREAD if a.stat().st_mode & stat.S_IWRITE else stat.S_IWRITE | stat.S_IREAD)
    elif op == "hard link" and (w.src / x).is_file(): (w.copy / x).is_file() and ((w.copy / x).chmod(stat.S_IWRITE | stat.S_IREAD), (w.copy / x).unlink()); (w.copy / x).parent.is_dir() and os.link(w.src / x, w.copy / x)
    elif op == "locked": w.pc.locked = {copies.long(str(a))}
    elif op == "writing": path = copies.long(str(a)); w.pc.says.update(unnoted(w.pc, str(a))); put(a, data[:a.stat().st_size].ljust(a.stat().st_size, b"."), keeps(a)); w.pc.writing.add(path)


OPS = "keep keep keep edit touch both both over over swap moved_over delete read-only hard_link locked writing swap_folders away_and_back link record clock ended new".replace("_", "\0").split()


def sequence(seed, name, before, says=lambda pc: None, runs=6):
    """The same edits in two worlds, one with the record and one with the program as it was. After every run the backup and the report have to be the same. Gives what was read in each."""
    r = random.Random(seed); new, old = World(f"{name} {seed} new"), World(f"{name} {seed} old", before, False); done, read = [], [0, 0]
    for w in (new, old): says(w.pc); [put(w.src / x, TEXTS[n % 3]) for n, x in enumerate(NAMES)]
    try:
        for _ in range(runs):
            got = new.run(), old.run(); read[0] += new.pc.read; read[1] += old.pc.read
            for w in (new, old): w.pc.locked, w.pc.writing, w.pc.says = set(), set(), {}
            if got[0] != got[1] or new.tree() != old.tree(): return done, got, {x: (new.tree().get(x), old.tree().get(x)) for x in {*new.tree(), *old.tree()} if new.tree().get(x) != old.tree().get(x)}
            for _ in range(r.choice((0, 0, 1, 1, 2, 3))):
                op = r.choice(OPS).replace("\0", " "), r.random() < .5, r.choice(NAMES), r.choice(NAMES), r.choice(TEXTS), T + r.randrange(-9, 9) * 1000; done.append(op)
                for w in (new, old): edit(w, *op)
            done.append("run")
        return read
    finally: [gone(w.top) for w in (new, old)]


def anything(n, before=copies):
    read = [0, 0]
    for seed in range(n):
        got = sequence(seed, "any", before)
        if isinstance(got, tuple): check(f"sequence {seed}: as without the record", False, got); return
        read = [a + b for a, b in zip(read, got)]
    check(f"{n} random sequences: after every run the backup and the report are as without the record", True); check("and less is read", read[0] < read[1] * .8, read)
    def none(pc): real = pc.real.GetFileInformationByHandleEx; pc.GetFileInformationByHandleEx = lambda h, what, out, size: real(h, what, out, size) and (what != 0 or out._obj.__setitem__(3, 0) or 1)
    got = [sequence(seed, "none", before, none) for seed in range(n // 4)]; check("without a ChangeTime just as many bytes are read as before", all(isinstance(x, list) and x[0] == x[1] for x in got), [x for x in got if isinstance(x, tuple) or x[0] != x[1]][:1])


if __name__ == "__main__":
    if WINDOWS and not JOURNALED: print("     this drive keeps no journal of changes, so one is stood in for")
    try: [part() for part in (counts, edits, through_memory, each_sign, cannot_tell, held, meanwhile, ended, damaged, ages, places, app)]; anything(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
    finally: gone(copies.long(str(HERE)))
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))
