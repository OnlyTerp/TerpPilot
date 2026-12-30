"""The disk as Windows has it: files behind handles, copies that tell how far they are, and the Recycle Bin. Real files here, asked for in Windows' words. install() is for one box and one version of a program."""
import ctypes as c, os, random, re, shutil, stat, string, struct, sys, threading, time
from pathlib import Path
import windows
from windows import HANDLES, KNOWN, fails, hold, number, thing

NONE = (1 << 64) - 1          # INVALID_HANDLE_VALUE
SID, VOLUME = "S-1-5-21-1000-1000-1000-1001", "\\\\?\\Volume{7c1f0a52-0000-0000-0000-100000000000}\\"
since = lambda ns: 116444736000000000 + ns // 100          # Windows counts from 1601
flag = lambda s: (0x10 if stat.S_ISDIR(s.st_mode) else 0x20) | (0x400 if stat.S_ISLNK(s.st_mode) else 0) | (not s.st_mode & 0o222)


class File:
    def __init__(s, fd): s.fd = fd
    def __del__(s):
        try: os.close(s.fd)
        except OSError: pass
    path = property(lambda s: os.readlink(f"/proc/self/fd/{s.fd}"))
    stat = property(lambda s: os.stat(s.fd))


def behind(h): x = HANDLES.get(number(h)); return x if isinstance(x, File) else None
def words(x): x = getattr(x, "value", x); return os.fsdecode(x) if isinstance(x, (str, bytes)) else c.wstring_at(number(x)) if number(x) else ""
def plain(path): return path.removeprefix("\\\\?\\")
def put(out, raw, size=None):
    if size is not None and number(size) < len(raw): return fails(0, 122)()
    x = thing(out); c.memmove(c.addressof(x) if not isinstance(x, int) else x, raw, len(raw)); return 1
def why(e): return {2: 2, 13: 5, 17: 80, 20: 3, 21: 5, 28: 112, 39: 145}.get(e.errno, 31)


def create(path, access, share, safe, how, flags, like=None):
    path, access, how = plain(words(path)), number(access), number(how)
    if path.startswith("\\\\"): return fails(NONE, 2)()          # no pipe and no device
    if path.startswith("CON"): return None
    writes = access & 0x40000000 or access & 6; there = os.path.lexists(path)
    if there and how == 1: return fails(NONE, 80)()
    if os.path.isdir(path) and not number(flags) & 0x02000000: return fails(NONE, 5)()
    try: fd = os.open(path, (os.O_RDWR if writes and not os.path.isdir(path) else os.O_RDONLY) | {1: os.O_CREAT | os.O_EXCL, 2: os.O_CREAT | os.O_TRUNC, 4: os.O_CREAT, 5: os.O_TRUNC}.get(how, 0), 0o644)
    except OSError as e: return fails(NONE, why(e))()
    windows.LAST.error = 183 if there and how in (2, 4) else 0; return hold(File(fd))


def about(h, what, out, size):
    f, what = behind(h), number(what)
    if not f: return fails(0, 6)()
    s = f.stat
    if what == 18: return put(out, struct.pack("<QQQ", s.st_dev, s.st_ino, 0), size)
    if what == 0: return put(out, struct.pack("<qqqqI4x", *(since(x) for x in (s.st_ctime_ns, s.st_atime_ns, s.st_mtime_ns, s.st_ctime_ns)), flag(s)), size)
    if what == 1: return put(out, struct.pack("<qqIBB2x", s.st_blocks * 512, s.st_size, s.st_nlink, 0, stat.S_ISDIR(s.st_mode)), size)
    if what == 9: return put(out, struct.pack("<II", flag(s), 0), size)
    if what == 7:
        if stat.S_ISDIR(s.st_mode): return fails(0, 38)()
        name = "::$DATA".encode("utf-16le"); return put(out, struct.pack("<IIqq", 0, len(name), s.st_size, s.st_size) + name, size)
    return None


def change(h, what, data, size):
    f, what, x = behind(h), number(what), thing(data)
    if not f: return fails(0, 6)()
    raw = c.string_at(x if isinstance(x, int) else c.addressof(x), number(size)); at = f.path
    try:
        if what in (4, 21):
            if raw[0] & 1: os.rmdir(at) if os.path.isdir(at) else os.unlink(at)
            return 1
        if what in (3, 22):
            long = struct.unpack_from("<I", raw, 16)[0]; to = plain(raw[20:20 + long].decode("utf-16le").rstrip("\0"))
            if os.path.lexists(to) and not raw[0] & 1: return fails(0, 183)()
            os.rename(at, to); return 1
        if what == 0:
            _, read, wrote = struct.unpack_from("<qqq", raw); s = f.stat; os.utime(f.fd, ns=tuple((v - 116444736000000000) * 100 if v > 0 else old for v, old in ((read, s.st_atime_ns), (wrote, s.st_mtime_ns)))); return 1
    except OSError as e: return fails(0, why(e))()
    return None


def copy(a, b, told, data, stop, how):
    a, b = plain(words(a)), plain(words(b))
    if number(how) & 1 and os.path.lexists(b): return fails(0, 80)()
    try:
        with open(a, "rb") as x, open(b, "wb") as y: shutil.copyfileobj(x, y)
        shutil.copystat(a, b)
    except OSError as e: return fails(0, why(e))()
    if told:
        size, h1, h2 = os.path.getsize(a), hold(File(os.open(a, os.O_RDONLY))), hold(File(os.open(b, os.O_RDONLY))); no = told(size, size, size, size, 1, 1, h1, h2, None); HANDLES.pop(h1, None); HANDLES.pop(h2, None)
        if no in (1, 2): os.unlink(b); return fails(0, 1235)()
    return 1


def again(process, h, other, out, access, inherit, how):
    x = HANDLES.get(number(h))
    if x is None: return None
    thing(out).value = hold(File(os.dup(x.fd)) if isinstance(x, File) else x); return 1


def where(h, buf, size, how):
    f = behind(h)
    if not f: return fails(0, 6)()
    at = f.path
    if len(at) < number(size): buf.value = at
    return len(at)


def seek(h, by, now, how):
    f = behind(h)
    if not f: return fails(0, 6)()
    at = os.lseek(f.fd, number(by), number(how))
    if now is not None: thing(now).value = at
    return 1


def read(h, buf, size, got, how):
    f = behind(h)
    if not f: return None
    raw = os.read(f.fd, number(size)); c.memmove(buf, raw, len(raw))
    if got is not None: thing(got).value = len(raw)
    return 1


def write(h, data, size, got, how):
    f = behind(h)
    if not f: return None
    n = os.write(f.fd, c.string_at(data, number(size)))
    if got is not None: thing(got).value = n
    return 1


def handle_facts(h, out):
    f = behind(h)
    if not f: return fails(0, 6)()
    s = f.stat; times = [since(x) for x in (s.st_ctime_ns, s.st_atime_ns, s.st_mtime_ns)]; return put(out, struct.pack("<I6I6I", flag(s), *(v for t in times for v in (t & 0xFFFFFFFF, t >> 32)), s.st_dev & 0xFFFFFFFF, s.st_size >> 32, s.st_size & 0xFFFFFFFF, s.st_nlink, s.st_ino >> 32, s.st_ino & 0xFFFFFFFF))


def install(home, build):
    k, s32, a32 = KNOWN["kernel32"], KNOWN["shell32"], KNOWN.setdefault("advapi32", {}); bin_ = home / ".at" / "C:\\" / "$Recycle.Bin" / SID; bin_.mkdir(parents=True, exist_ok=True)
    for x in build.iterdir() if build.is_dir() else ():          # where the program runs: its own files as ever, and beside them the disk C: as its paths say it
        to = home / ".at" / x.name; to.is_symlink() or to.symlink_to(x)
    os.chdir(home / ".at")

    def size_of(h, out):
        f = behind(h)
        if not f: return fails(0, 6)()
        thing(out).value = f.stat.st_size; return 1
    def volume(at, out, size): out.value = VOLUME; return 1
    def volume_of(h, name, n, serial, long, flags, kind, m):
        for x, v in ((serial, 0x1A2B3C4D), (long, 255), (flags, 0x03E72EFF)):
            if x is not None: thing(x).value = v
        if name is not None: name.value = "Windows"
        if kind is not None: kind.value = "NTFS"
        return 1
    drive = k["GetDriveTypeW"]; k.update(GetDriveTypeW=lambda root: 3 if words(root)[:2].upper() == "C:" else drive(root), CreateFileW=create, GetFileInformationByHandleEx=about, GetFileInformationByHandle=handle_facts, SetFileInformationByHandle=change, CopyFileExW=copy, DuplicateHandle=again, GetFinalPathNameByHandleW=where, GetFileSizeEx=size_of, SetFilePointerEx=seek, ReadFile=read, WriteFile=write, FlushFileBuffers=lambda h: 1, CancelIoEx=lambda *a: 1,
             GetFileType=lambda h: 1 if behind(h) else 0, GetVolumeNameForVolumeMountPointW=volume, GetVolumeInformationByHandleW=volume_of, GetVolumeInformationW=volume_of, SetErrorMode=lambda n: 0)

    def ended(op):
        """SHFileOperationW, for what goes to the Recycle Bin: the thing under a new name, and a note of where it was."""
        op = thing(op); kind, flags = getattr(op, op._fields_[1][0]), getattr(op, op._fields_[4][0]); names, at = [], number(getattr(op, op._fields_[2][0]))
        while (x := c.wstring_at(at)): names.append(x); at += 4 * (len(x) + 1)
        if number(kind) != 3 or not number(flags) & 0x40: return None
        for x in names:
            if not os.path.lexists(x): return 2
            name = "".join(random.choices(string.ascii_uppercase + string.digits, k=6)) + os.path.splitext(x)[1]; raw = (x + "\0").encode("utf-16le"); size = 0 if os.path.isdir(x) else os.path.getsize(x)
            shutil.move(x, bin_ / ("$R" + name)); (bin_ / ("$I" + name)).write_bytes(struct.pack("<qqqI", 2, size, since(time.time_ns()), len(raw) // 2) + raw)
        return 0
    s32.update(SHFileOperationW=ended, SHGetFileInfoW=lambda *a: 0, SHChangeNotify=lambda *a: 0, SHUpdateRecycleBinIcon=lambda: 0)

    import win32api, win32security
    win32api.GetCurrentProcess = lambda: 0xFFFFFFFF
    for name, does in dict(OpenProcessToken=lambda *a: 1, GetTokenInformation=lambda *a: (SID, 0), ConvertSidToStringSid=lambda sid: sid, TokenUser=1).items(): setattr(win32security, name, does)

    # Python's own words for the disk, for the program that is tested: what it says on Windows
    ours = str(build); inside = lambda n=2: sys._getframe(n).f_code.co_filename.startswith(ours); split, scan, rename = windows._splitdrive, windows._scandir, os.rename
    def drive_of(p):
        """No path has a letter here, and a Recycle Bin belongs to a letter: who works with that one is told C."""
        f = sys._getframe(1); who = f.f_code.co_name + " " + (f.f_back.f_code.co_name if f.f_code.co_name.startswith("<") else ""); drive, rest = split(p); return ("C:" if re.search("bin|recycle", who) and str(p).startswith("/") else drive), rest
    def renamed(a, b, **more):
        if inside() and os.path.lexists(b) and not (os.path.lexists(a) and os.path.samefile(a, b)): e = FileExistsError(17, "Cannot create a file when that file already exists", str(b)); e.winerror = 183; raise e
        return rename(a, b, **more)
    os.path.splitdrive, os.rename = drive_of, renamed
    os.scandir = lambda path=".": windows.Folder(scan(path)) if inside() else scan(path)
