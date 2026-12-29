"""Brings the copy of some folders up to date. Windows' scheduler starts it, so TerpPilot need not run and nothing else of it is loaded.

    pythonw copies.py data/backups/3.json

Nothing is ever deleted there. A file that has changed is copied beside the old one first, and then the old one goes to "Earlier versions", which keeps the last one of each.
What came of it stands in 3.result.json beside the plan. backup.py makes the plans and tells him.
3.seen.json beside it spares reading what was read before and has not changed since: see Seen.
"""
import base64
import contextlib
import ctypes as c
import hashlib
import json
import os
import platform
import shutil
import stat
import struct
import sys
import time
import zlib
from ctypes import wintypes as w
from pathlib import Path

k = c.WinDLL("kernel32", use_last_error=True)
k.CopyFileExW.argtypes = [w.LPCWSTR, w.LPCWSTR, c.c_void_p, c.c_void_p, c.c_void_p, w.DWORD]
k.CreateMutexW.argtypes, k.CreateMutexW.restype = [c.c_void_p, w.BOOL, w.LPCWSTR], c.c_void_p
k.WaitForSingleObject.argtypes, k.ReleaseMutex.argtypes, k.CloseHandle.argtypes = [c.c_void_p, w.DWORD], [c.c_void_p], [c.c_void_p]
k.CreateFileW.argtypes, k.CreateFileW.restype = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p], c.c_void_p
k.GetFileInformationByHandleEx.argtypes, k.GetFinalPathNameByHandleW.argtypes = [c.c_void_p, c.c_int, c.c_void_p, w.DWORD], [c.c_void_p, w.LPWSTR, w.DWORD, w.DWORD]
k.DeviceIoControl.argtypes = [c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, w.DWORD, c.c_void_p, c.c_void_p]
k.GetVolumeInformationByHandleW.argtypes = [c.c_void_p, w.LPWSTR, w.DWORD, c.c_void_p, c.c_void_p, c.c_void_p, w.LPWSTR, w.DWORD]
NONE = c.c_void_p(-1).value
LINKS = 0xA0000003, 0xA000000C                  # a folder that is really somewhere else
EARLIER = "Earlier versions"
SKIP = {"desktop.ini", "thumbs.db"}
FULL, NOT_READY = {39, 112}, {21, 53, 55, 59, 64, 67, 433, 1117, 1167, 1231}        # what Windows says when the disk is full, and when the drive or the network is gone


class Away(Exception):
    """Why nothing (more) can be copied, for him."""


def long(path):
    """A full path as Windows takes it at any length, and with names it would change, such as one that ends in a dot."""
    return path if path.startswith("\\\\?\\") else "\\\\?\\UNC" + path[1:] if path.startswith("\\\\") else "\\\\?\\" + path


def volume(path):
    """(number, name) of the drive this is on: the number stays with a drive, its letter does not. None if there is no such drive now."""
    k.SetErrorMode(1)                           # no "insert a disk" window
    name, number = c.create_unicode_buffer(261), w.DWORD()
    root = os.path.splitdrive(os.path.abspath(path))[0] + "\\"
    return (number.value, name.value) if k.GetVolumeInformationW(root, name, 261, c.byref(number), None, None, None, 0) else None


def find(plan):
    """The folder or drive he named, and the one for the copies in it, as they are now. Never onto another drive that happens to have the same letter."""
    root, want = plan["root"], plan.get("drive")
    if want and want[0] and (volume(root) or [None])[0] != want[0]:
        here = [f"{x}:" for i, x in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ") if i > 1 and k.GetLogicalDrives() >> i & 1]
        now = next((d for d in here if (volume(d + "\\") or [None])[0] == want[0]), None) if root[1:2] == ":" else None
        if not now:
            raise Away(f"{plan['where']} was not connected")
        root = now + root[2:]
    if not os.path.isdir(long(root)):
        raise Away(f"{plan['where']} was not there")
    return root, os.path.join(root, plan["below"]) if plan["below"] else root


def part(plan):
    """What a file is called there until it is whole. Every plan has a name of its own: two can be due at the same hour, for the same drive."""
    return f"unfinished {zlib.crc32(json.dumps([platform.node(), plan['id'], plan['from']]).encode()):08x}.terppilot"


def walk(top, not_in, left, links, check=lambda: None):
    """Every file below, as (path from the top, what Windows says about it). Links are not followed: some lead in circles."""
    todo = [""]
    while todo:
        rel = todo.pop()
        try:
            with os.scandir(long(os.path.join(top, rel))) as here:
                for e in here:
                    check()
                    s, name = e.stat(follow_symlinks=False), os.path.join(rel, e.name)
                    if s.st_reparse_tag in LINKS:
                        if not s.st_file_attributes & 6:        # hidden ones are Windows' own, such as "My Music" in the documents
                            links.append(os.path.join(top, name))
                        continue
                    if stat.S_ISDIR(s.st_mode):
                        if os.path.normcase(os.path.join(top, name)) != not_in:
                            todo.append(name)
                    elif e.name.casefold() not in SKIP and not e.name.startswith("~$"):         # Word's own mark beside an open document
                        yield name, s
        except OSError as e:
            left.append((os.path.join(top, rel), why(e)))


def inside(link, folders):
    """Does it lead to something that is copied anyway?"""
    try:
        return any(Path(os.path.realpath(link)).is_relative_to(top) for top, _ in folders)
    except OSError:                             # into a network that is not there now
        return False


def why(e):
    return {2: "it was gone by then", 3: "it was gone by then", 5: "Windows does not allow it", 32: "another program has it open", 33: "another program has it open", 223: "it is too big for that drive", 6002: "it is encrypted"}.get(getattr(e, "winerror", 0), e.strerror or str(e))


def like(a, b):
    """Could b be the copy of a? An older kind of drive keeps the time in steps of two seconds, and is an hour off when the clocks change. Others keep whole seconds."""
    apart = abs(a.st_mtime - b.st_mtime)
    rounded = b.st_mtime % 2 == 0 and (apart <= 2 or abs(apart - 3600) <= 2) or b.st_mtime_ns % 10_000_000 == 0 and apart < .01 or b.st_mtime_ns % 1_000_000_000 == 0 and 0 <= a.st_mtime - b.st_mtime < 1        # FAT, exFAT, and some drives in the network
    return a.st_size == b.st_size and (a.st_mtime_ns == b.st_mtime_ns or rounded)


def same_copy(src, dst, a, b, seen=None):
    """Even an exact timestamp can survive an edit. Verify before counting a match, unless seen knows that these very two were read and nothing has touched them since."""
    if not like(a, b):
        return False
    if a.st_file_attributes & 0x401000:
        return False
    mark = seen.mark(src, dst) if seen and not b.st_file_attributes & 0x401000 else None
    if mark and seen.knows(mark):
        return True
    result = compare(src, dst, lambda: None)
    if result == "match":
        if mark and mark == seen.mark(src, dst):         # taken before the reading and again after it: a change in between is never written down as read
            seen.add(mark)
        return True
    if result in ("different", "newer on the backup and different"):
        return False
    raise OSError(0, result)


class Seen:
    """What was read in full and found the same on both sides, so that it is not read again at every run while nothing has touched either file.

    Only a help: without it, or with one that is damaged or belongs to another plan, everything is read. Size and write time prove nothing, because an edit can keep both. Windows notes
    changes in a third time of its own, ChangeTime, but not those a program makes through memory and never flushes. Those stand only in the change journal of the drive, a second or so later. So a
    file has to be on one of Windows' own kinds of drive, and one that keeps a journal, as C: does. Anywhere else it is read as ever.
    There are no names in it, only fingerprints: of both paths and of all that Windows says about both files. If any of it is different, the fingerprint is another one, and nobody knows that.
    """

    def __init__(self, file, plan):
        self.plan, self.path, self.drives, self.name = Path(file), Path(file).with_suffix(".seen.json"), {}, c.create_unicode_buffer(32768)
        self.old, self.rows, self.had, key = {}, {}, False, os.urandom(16)
        try:
            text = self.path.read_text("utf-8")
            self.had, d = True, json.loads(text)
            raw, rows = (base64.b64decode(d[x], validate=True) for x in ("key", "rows"))
            if d["sum"] == self.sum(raw, rows):
                key, self.old = raw, dict(struct.iter_unpack("<16sq", rows))
        except (OSError, ValueError, LookupError, TypeError, RecursionError, struct.error):
            pass
        self.raw = key
        self.key = hashlib.blake2b(json.dumps([1, plan["id"], plan["from"], plan["root"], plan["below"], plan.get("drive")]).encode(), key=key).digest()         # 1: the first way to do this. Under another plan, or another way, no fingerprint is known

    @staticmethod
    def sum(key, rows):
        return hashlib.blake2b(rows, key=key, digest_size=16).hexdigest()

    def state(self, path):
        """Which file this is and when Windows last noted any change to it. None if that cannot be relied on: then it is read."""
        drive = os.path.splitdrive(path)[0]
        if self.drives.get(drive) is False:
            return None
        # To read, and only while nobody can write: of a file that is still being written to, Windows may note the change when it is closed. And one that is locked is not opened here either, so that is found out as ever
        h = k.CreateFileW(long(path), 0x80000000, 5, None, 3, 0, None)
        if h in (None, NONE):
            return None
        try:
            times, sizes, id = (c.c_longlong * 5)(), (c.c_longlong * 3)(), (c.c_ulonglong * 3)()         # FILE_BASIC_INFO, FILE_STANDARD_INFO, FILE_ID_INFO
            if not all(k.GetFileInformationByHandleEx(h, n, c.byref(x), c.sizeof(x)) for n, x in ((0, times), (1, sizes), (18, id))):
                return None
            if (drive, id[0]) not in self.drives:
                self.drives[drive, id[0]] = self.reliable(drive, h)
                if not self.drives[drive, id[0]]:
                    self.drives[drive] = False
            if not self.drives[drive, id[0]]:
                return None
            if not 0 < k.GetFinalPathNameByHandleW(h, self.name, 32768, 0) < 32768 or os.path.normcase(self.name.value) != os.path.normcase(long(path)):
                return None                     # a link stands in for one of its folders
            # None is no time, one in the future is from a wrong clock, and in the last two seconds another edit could get the same one
            if not 0 < times[3] < time.time_ns() // 100 + 116444736000000000 - 20_000_000:
                return None
            entry = self.journal(h, 0x900EB, 3)          # where the journal last names this file. 0: not since there is this journal
            return None if entry is None else (*id, sizes[1], times[2], times[3], self.drives[drive, id[0]], entry)
        finally:
            k.CloseHandle(h)

    @staticmethod
    def journal(h, code, n):
        """One number of what the journal says: about the drive (0x900F4) or about this file (0x900EB). None if the drive keeps none."""
        out, got = (c.c_longlong * 128)(), w.DWORD()
        return out[n] if k.DeviceIoControl(h, code, None, 0, c.byref(out), c.sizeof(out), c.byref(got), None) else None

    def reliable(self, drive, h):
        """The number of the drive's journal, if this is one of Windows' own kinds of drive, in or on this PC. FAT and exFAT have no such time, and what a server says about it is anybody's guess."""
        kind = c.create_unicode_buffer(261)
        return k.GetDriveTypeW(drive + "\\") in (2, 3) and bool(k.GetVolumeInformationByHandleW(h, None, 0, None, None, None, kind, 261)) and kind.value in ("NTFS", "ReFS") and self.journal(h, 0x900F4, 0)

    def mark(self, src, dst):
        """The fingerprint of these two as they are now, or None."""
        a = self.state(src)
        b = a and self.state(dst)
        return hashlib.blake2b(repr((src, dst, a, b)).encode(), key=self.key, digest_size=16).digest() if b else None

    def knows(self, mark):
        """Were they read just as they are, and not too long ago? A disk can damage a file without anybody touching it, so each one is read again after two to four weeks. When
        exactly goes by its fingerprint, or all of them would be due in the same night. The half days are for a plan that runs once a week."""
        at = self.old.get(mark)
        if at is None or not 0 <= time.time() - at < (13.5 + mark[0] % 15) * 86400:          # read in the future: the clock was put back
            return False
        self.rows[mark] = at
        return True

    def add(self, mark):
        self.rows[mark] = int(time.time())

    def keep(self):
        """Only what this run met goes in, so it does not grow. Not if somebody took the plan or the old one away meanwhile: that was deleting, or a check that found a damaged copy."""
        if self.rows == self.old or not self.plan.exists() or self.had and not self.path.exists():
            return
        rows = b"".join(struct.pack("<16sq", *x) for x in sorted(self.rows.items()))
        with contextlib.suppress(OSError):          # the backup is worth more than this
            write(self.path, dict(sum=self.sum(self.raw, rows), **{x: base64.b64encode(y).decode() for x, y in (("key", self.raw), ("rows", rows))}))


def newer(a, b):
    """A quick edit of the copy must stay there too, even if it changed size."""
    return b.st_mtime_ns > a.st_mtime_ns


def look(path):
    try:
        return os.stat(long(path), follow_symlinks=False)
    except (FileNotFoundError, NotADirectoryError):
        return None


def install(src, dst):
    """Only take an empty name. A file can appear during a copy or its rollback."""
    if os.name == "nt":
        os.rename(src, dst)                    # Windows refuses an existing destination
    else:
        os.link(src, dst)                      # rename would overwrite it on POSIX
        os.unlink(src)


def direct(folder):
    """The walk skipped links. Check again in case a parent changed since then."""
    path = long(folder)
    return os.path.normcase(os.path.realpath(path, strict=True)) == os.path.normcase(os.path.normpath(path))


def compare(src, dst, check):
    """Read both files, even when their dates and sizes agree. Neither may change under us."""
    a, b = look(src), look(dst)
    if not a:
        return "changed during the check"
    if a.st_file_attributes & 0x401000 or b and b.st_file_attributes & 0x401000:
        return "only in the cloud"
    if not b:
        return "missing"
    if a.st_reparse_tag in LINKS or b.st_reparse_tag in LINKS or a.st_ino and os.path.samestat(a, b):
        return "linked instead of copied"
    same = a.st_size == b.st_size
    if same:
        parents = os.path.dirname(src), os.path.dirname(dst)
        if not all(map(direct, parents)):
            return "linked instead of copied"
        with open(long(src), "rb") as original, open(long(dst), "rb") as copy:
            while same:
                check()
                block = original.read(1 << 20)
                same = block == copy.read(1 << 20)
                if not block:
                    break
        if not all(map(direct, parents)):
            return "changed during the check"
    stamp = lambda s: s and (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_reparse_tag)
    if stamp(a) != stamp(look(src)) or stamp(b) != stamp(look(dst)):
        return "changed during the check"
    return "match" if same else "newer on the backup and different" if newer(a, b) else "different"


def route(folder, links, check):
    """Identity of each folder, starting at the drive or share. Never step through a junction."""
    path = Path(folder)
    if not path.is_absolute() or ".." in path.parts:
        raise OSError("not a full backup path")
    chain = []
    for part in (*reversed(path.parents), path):
        check()
        info = look(str(part))
        if info is None:
            return None                         # a missing copy still counts as missing
        if info.st_reparse_tag in LINKS:
            links.append(str(part))
            return False
        chain.append((info.st_dev, info.st_ino))
    if not direct(str(path)):
        links.append(str(path))
        return False
    return chain


def verify(top, base, name, left, links, check, *, root):
    """Compare one pair of folders, never earlier versions or a link standing in for a folder."""
    target = os.path.join(base, name)
    if not Path(base).is_relative_to(root) or Path(target).parent != Path(base):
        raise OSError("outside the backup folder")
    source = route(top, links, check)
    if source is False:
        return
    if source is None:
        raise FileNotFoundError(top)
    copy = route(target, links, check)
    if copy is False:
        return
    # Only read files reached by walking the copy itself. A junction in place of a subfolder must not take us elsewhere.
    before = len(left)
    remaining = {os.path.normcase(rel) for rel, _ in walk(target, None, left, links, check)} if copy else set()
    unreadable = {Path(folder) for folder, _ in left[before:]}
    errors = len(left)
    for rel, entry in walk(top, os.path.normcase(base), left, links, check):
        key = os.path.normcase(rel)
        if key not in remaining:
            if entry.st_file_attributes & 0x401000:
                yield "only in the cloud"
            elif not unreadable or unreadable.isdisjoint(Path(target, rel).parents):
                yield "missing"                # a folder we could not list is already reported in left
            continue
        remaining.remove(key)
        try:
            yield compare(os.path.join(top, rel), os.path.join(target, rel), check)
        except OSError:
            yield "unreadable"
    if len(left) == errors:             # a folder we could not read might still have the originals
        for _ in remaining:
            check()
            yield "only on the backup"
    if source != route(top, links, check) or copy != route(target, links, check):
        raise OSError("a folder changed during the check")


def swap(old, new):
    """Moves it, also over one that is marked as read-only."""
    if os.path.lexists(new):
        os.chmod(new, stat.S_IWRITE)
    os.replace(old, new)


@contextlib.contextmanager
def alone(where):
    """Only one backup at a time touches this file or folder. It is held for one file and not for the whole run, so nobody waits long."""
    key = os.path.normcase(os.path.normpath(where))
    h = k.CreateMutexW(None, False, f"Local\\TerpPilot copies {zlib.crc32(json.dumps(key).encode()):08x}")
    try:
        if k.WaitForSingleObject(h, 60_000) not in (0, 0x80):          # 0x80: the one before was ended in the middle of it
            raise Away("another backup to the same place did not let go of it")
        try:
            yield
        finally:
            k.ReleaseMutex(h)
    finally:
        k.CloseHandle(h)


def folders(top, name, aside):
    """The folders for this file. Where one of them was a file until now, that one goes out of the way first. The uppermost is the folder of the backup itself."""
    for up in list(reversed(Path(name).parents))[2:]:
        if os.path.isfile(long(os.path.join(top, up))):
            aside(str(up))
    os.makedirs(os.path.dirname(long(os.path.join(top, name))), exist_ok=True)


def keep(base, name):
    """What stands there now goes to the earlier versions. A file and a folder of one name are both kept there. Says where it is now."""
    top = os.path.join(base, EARLIER)
    free = lambda path: next(x for n in range(2, 999) if not os.path.lexists(x := f"{path} {n}"))
    folders(top, name, lambda up: os.replace(old := long(os.path.join(top, up)), free(old)))
    old = long(os.path.join(top, name))
    old = free(old) if os.path.isdir(old) else old
    swap(long(os.path.join(base, name)), old)
    return old


@contextlib.contextmanager
def swept(part):
    """What does not get to its place goes again: it can be as big as a film, and after a backup that runs only once nobody comes back for it."""
    try:
        yield
    except Exception:
        with contextlib.suppress(OSError):
            os.chmod(part, stat.S_IWRITE)
            os.remove(part)
        raise


def copy(src, dst, base, name, part):
    """One file: whole or not at all. What stood there before goes to the earlier versions. False if already copied, None if a newer destination won the race."""
    part = long(os.path.join(base, part))
    with alone(part), swept(part):                  # two runs of one plan share its half-file name: only one uses it at a time
        for _ in range(2):
            before = os.stat(long(src))
            with alone(dst):
                same = (there := look(dst)) and same_copy(src, dst, before, there)
            if same:
                return False
            if os.path.lexists(part):
                os.chmod(part, stat.S_IWRITE)
            if not k.CopyFileExW(long(src), part, None, None, None, 0):
                raise c.WinError(c.get_last_error())
            after = os.stat(long(src))
            if (before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns) and like(after, os.stat(part)):
                break
        else:
            raise OSError(0, "it was being written to")
        with alone(dst), alone(base):               # two backups with a folder in common can run at the same hour: the second must not put the first one's new copy over the version before, and reading it must not stop the first moving it aside
            if (there := look(dst)) and (newer(after, there) or same_copy(src, dst, after, there)):
                os.chmod(part, stat.S_IWRITE)
                os.remove(part)
                return None if newer(after, there) else False
            kept = keep(base, name) if there is not None else None
            folders(base, name, lambda up: keep(base, up))
            try:
                install(part, long(dst))
            except OSError:                     # a virus scanner can be looking at it. Then the one from before goes back, or the backup would have none in its place
                if kept:
                    with contextlib.suppress(OSError):
                        install(kept, long(dst))
                raise
        return True


def run(plan, tell=lambda **more: None, seen=None):
    """Gives what came of it. Raises Away when nothing could be copied, or no more. seen: what need not be read again, see there."""
    (root, base), r, left, links, todo, need, stayed = find(plan), dict(new=0, changed=0, same=0, newer=0, cloud=0, bytes=0), [], [], [], 0, []
    for top, name in plan["from"]:
        if not os.path.isdir(long(top)):
            left.append((top, "the folder was not there"))
            continue
        for rel, s in walk(top, os.path.normcase(base), left, links):
            dst = os.path.join(base, name, rel)
            try:
                there = look(dst)
                same = False
                if there and like(s, there):        # only then does same_copy read the copy, and another backup must not be moving it aside
                    with alone(dst):
                        if fresh := look(dst):
                            same = same_copy(os.path.join(top, rel), dst, s, fresh, seen)
            except OSError as e:
                left.append((os.path.join(top, rel), why(e)))
                continue
            if same:
                r["same"] += 1
            elif there and newer(s, there):         # he worked on the copy: that one stays. Or an older file has taken the name here, and only he can tell
                r["newer"] += 1
                stayed.append(os.path.join(top, rel))
            elif s.st_file_attributes & 0x401000:                   # only in the cloud: copying would download it
                r["cloud"] += 1
            else:
                todo.append((os.path.join(top, rel), dst, os.path.join(name, rel), s.st_size, bool(there)))
                need += s.st_size
    if len([x for x in left if x[1] == "the folder was not there"]) == len(plan["from"]):
        raise Away("the folder to back up was not there")
    if r["cloud"] and not (todo or left or r["same"] or r["newer"]):         # there is no copy of anything: that is no good backup
        raise Away("all of its files are only in the cloud, not on this PC")
    r["links"] = sum(not inside(x, plan["from"]) for x in links)
    free = shutil.disk_usage(long(root)).free
    if seen:
        seen.keep()                             # before the copying, which can take hours and break off
    if need and need > free - (64 << 20):
        raise Away(f"there was not enough room: it takes {need / 2**30:.1f} GB and {free / 2**30:.1f} are free")
    if todo:
        os.makedirs(long(base), exist_ok=True)
    said = time.time()
    for src, dst, name, size, had in todo:
        try:
            copied = copy(src, dst, base, name, part(plan))
            if copied is None:
                r["newer"] += 1
                stayed.append(src)
            elif copied:
                r["changed" if had else "new"] += 1
                r["bytes"] += size
            else:
                r["same"] += 1
        except OSError as e:
            code = getattr(e, "winerror", 0) or 0
            done = f" after {r['new'] + r['changed']:,} of {len(todo):,} files"
            if code in FULL and size >= 0xFFFFFFFF and shutil.disk_usage(long(root)).free > size:
                code, e = 0, OSError(0, "it is too big for that drive")         # an older kind of drive takes no file over 4 GB
            if code in FULL:
                raise Away("the drive was full" + done)
            if code in NOT_READY or not os.path.isdir(long(base)):
                raise Away(f"{plan['where']} went away" + done)
            left.append((src, why(e)))
        if time.time() - said > 5:
            said = time.time()
            tell(done=r["new"] + r["changed"], of=len(todo))
    return dict(r, left=left[:50], missing=len(left), stayed=stayed[:50])


def cloudy(plan, r):
    """Are more of the files only in the cloud than he was told, and not just a few more? Then he has to hear of this run."""
    told = plan.get("cloud", 0)
    return r.get("cloud", 0) > told + (told and max(9, told // 10))


def behind(plan, r):
    """Are there more files here than he was told whose copy is newer? What they say now is in no backup, so he has to hear of this run."""
    return r.get("newer", 0) > plan.get("newer", 0)


def write(path, d):
    """The old file or the new one, never half of one."""
    new = path.with_suffix(".new")
    with open(new, "w", encoding="utf-8") as f:
        f.write(json.dumps(d))                  # as plain letters: half an emoji in a name could not be written, and the backup would stop there
        f.flush()
        os.fsync(f.fileno())                    # on the disk, and not only on its way there: else a power cut leaves the new name with nothing in it
    for again in range(10):
        try:
            return os.replace(new, path)
        except PermissionError:                 # somebody is reading it
            if again == 9:
                raise
            time.sleep(.1)


def main(file):
    plan, out = json.loads(Path(file).read_text("utf-8")), Path(file).with_suffix(".result.json")
    now = dict(began=time.time(), pid=os.getpid())
    write(out, now)
    k.SetThreadExecutionState(0x80000001)       # Windows does not count copying as work, and would go to sleep in the middle of it. Until this process ends
    try:
        now.update(run(plan, lambda **more: write(out, dict(now, **more)), Seen(file, plan)))
    except Away as e:
        now["trouble"] = str(e)
    except Exception as e:
        now["trouble"] = f"something went wrong ({e})"[:200]
    now.pop("pid")
    write(out, dict(now, ended=time.time()))
    bad = "trouble" in now or now["missing"]
    if (bad or cloudy(plan, now) or behind(plan, now)) and plan.get("bell"):         # in a minute, unless TerpPilot runs and says it aloud: then it takes this off Windows' list
        import bell
        far, n = cloudy(plan, now), now.get("newer", 0)
        text = now.get("trouble") or (f"{now['missing']:,} files could not be copied" if bad else "only in the cloud, not on this PC" if far else "the copy there is newer, so it stayed")
        title = f"The backup of {plan['what']} " + ("did not work" if bad else f"left out {now['cloud'] if far else n:,} file{'s' * ((now['cloud'] if far else n) != 1)}")
        bell.Bell(Path(file).parent.parent, "backup").keep({f"{plan['id']}-{int(now['began'])}"[-16:]: (time.time() + 60, title, text[:1].upper() + text[1:] + ".", False)}, f"{plan['id']}-")
    return 2 if "trouble" in now else 1 if now["missing"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else __doc__)
