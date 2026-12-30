"""The first program inside a layer. layer.py starts it with `python -I`, alone in a process, because only a process with one thread may leave the user's namespaces.

It reads what to do from its input (JSON), makes the copy, starts the command in it and stays behind as the first process there: when it ends, the kernel ends all the others.
Uses nothing of TerpPilot, so that it starts in a blink. Linux 5.12 or newer, x86_64 and aarch64.
"""
from __future__ import annotations

import ctypes
import errno
import fcntl
import json
import os
import platform
import resource
import select
import signal
import struct
import sys

libc = ctypes.CDLL(None, use_errno=True)
TELL = int(sys.argv[1]) if len(sys.argv) > 1 else 2                      # the pipe on which it says how it went
NEWNS, NEWUTS, NEWIPC, NEWUSER, NEWPID, NEWNET = 0x20000, 0x4000000, 0x8000000, 0x10000000, 0x20000000, 0x40000000
RDONLY, NOSUID, NODEV, BIND, REC, PRIVATE = 1, 2, 4, 4096, 16384, 1 << 18
# syscalls by number: x86_64, aarch64
NR = dict(connect=(42, 203), socket=(41, 198), sendto=(44, 206), sendmsg=(46, 211), sendmmsg=(307, 269), io_uring_setup=(425, 425), ptrace=(101, 117), process_vm_writev=(311, 271), keyctl=(250, 219), add_key=(248, 217), request_key=(249, 218),
          mount=(165, 40), umount2=(166, 39), pivot_root=(155, 41), unshare=(272, 97), setns=(308, 268), open_tree=(428, 428), move_mount=(429, 429), fsopen=(430, 430), mount_setattr=(442, 442), bpf=(321, 280), perf_event_open=(298, 241),
          userfaultfd=(323, 282), pidfd_getfd=(438, 438), clone=(56, 220), clone3=(435, 435))
QUIET = (b"nscd", b"/sss/", b"systemd/userdb", b"systemd/io.systemd")     # who a program asks for the name of a user. No is a fine answer there


def fail(what: str) -> None:
    os.write(TELL, json.dumps({"why": what}).encode() + b"\n")
    os._exit(97)


def ok(r: int, what: str) -> int:
    if r < 0:
        fail(f"{what}: {errno.errorcode.get(ctypes.get_errno(), '?')}")
    return r


def mount(src: str, at: str, kind: str = "", flags: int = 0, data: str = "", must: bool = True) -> bool:
    r = libc.mount(os.fsencode(src), os.fsencode(at), kind.encode() or None, ctypes.c_ulong(flags), os.fsencode(data) or None)
    if r < 0 and must:
        fail(f"mount {kind or 'bind'} on {at}: {errno.errorcode.get(ctypes.get_errno(), '?')}")
    return r == 0


def attr(at: bytes, how: int, on: int, off: int) -> None:
    ok(libc.syscall(442, -100, at, how, ctypes.create_string_buffer(struct.pack("QQQQ", on, off, 0, 0)), 32), "read-only")


def mounted() -> list[str]:
    """Every place where something is mounted, in the order in which that was done."""
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as f:
        return [line.split(" ")[4].encode("utf-8", "surrogateescape").decode("unicode_escape").encode("latin-1", "replace").decode("utf-8", "surrogateescape") for line in f]


def opt(path: str) -> str:
    return path.replace("\\", "\\\\").replace(",", "\\,").replace(":", "\\:")


# ---- what a command that is only tried may not do: reach anybody. It is told no, and it is remembered that it wanted to ----

def filter_() -> int:
    """Gives the end from which this process hears who wanted what."""
    arm = platform.machine() == "aarch64"
    nr = {k: v[arm] for k, v in NR.items()}
    out: list[tuple[int, int, int, int]] = []
    LD, JEQ, JGE, JSET, RET = 0x20, 0x15, 0x35, 0x45, 0x06
    NO, ALLOW, HEAR = 0x50000, 0x7fff0000, 0x7fc00000
    out += [(LD, 0, 0, 4), (JEQ, 1, 0, 0xC00000B7 if arm else 0xC000003E), (RET, 0, 0, NO | errno.ENOSYS), (LD, 0, 0, 0)]
    if not arm:
        out += [(JGE, 0, 1, 0x40000000), (RET, 0, 0, NO | errno.ENOSYS)]        # the x32 way in
    for name in ("io_uring_setup", "clone3"):                                   # both have another way that everybody falls back to
        out += [(JEQ, 0, 1, nr[name]), (RET, 0, 0, NO | errno.ENOSYS)]
    for name in ("ptrace", "process_vm_writev", "keyctl", "add_key", "request_key", "mount", "umount2", "pivot_root", "unshare", "setns", "open_tree", "move_mount", "fsopen", "mount_setattr", "bpf", "perf_event_open", "userfaultfd", "pidfd_getfd"):
        out += [(JEQ, 0, 1, nr[name]), (RET, 0, 0, NO | errno.EPERM)]
    out += [(JEQ, 0, 4, nr["clone"]), (LD, 0, 0, 16), (JSET, 0, 1, 0x7E020000), (RET, 0, 0, NO | errno.EPERM), (RET, 0, 0, ALLOW)]
    # socket(): a stream between programs of this PC may be made, as only connect() can tell where it goes. Everything else goes out
    out += [(JEQ, 0, 7, nr["socket"]), (LD, 0, 0, 16), (JEQ, 0, 4, 1), (LD, 0, 0, 24), (0x54, 0, 0, 0xF), (JEQ, 0, 1, 1), (RET, 0, 0, ALLOW), (RET, 0, 0, HEAR)]
    out += [(JEQ, 0, 1, nr["connect"]), (RET, 0, 0, HEAR), (RET, 0, 0, ALLOW)]
    code = b"".join(struct.pack("HBBI", *x) for x in out)
    buf = ctypes.create_string_buffer(code, len(code))
    prog = ctypes.create_string_buffer(struct.pack("HxxxxxxP", len(out), ctypes.addressof(buf)))
    ok(libc.prctl(38, 1, 0, 0, 0), "no_new_privs")
    return ok(libc.syscall(277 if arm else 317, 1, 8, prog), "seccomp")          # a filter, with a listener


def heard(fd: int, outside: set[str], arm: bool) -> None:
    ask = bytearray(80)
    try:
        fcntl.ioctl(fd, 0xC0502100, ask)
    except OSError:
        return                                                                  # it is gone already
    id_, pid, _flags, nr = struct.unpack_from("QIIi", ask)
    args = struct.unpack_from("6Q", ask, 32)
    error, who = errno.EAFNOSUPPORT, ""
    if nr == NR["connect"][arm]:
        error, who = errno.ECONNREFUSED, "program"
        try:
            with open(f"/proc/{pid}/mem", "rb", 0) as m:
                m.seek(args[1])
                to = m.read(min(110, args[2]))
            if any(q in to for q in QUIET):
                who = ""
        except (OSError, ValueError, OverflowError):
            pass
    elif args[0] == 16:                                                         # netlink: a question to the kernel, such as "which addresses do I have"
        who = ""
    else:
        who = "program" if args[0] == 1 else "internet"
    if who:
        outside.add(who)
    try:
        fcntl.ioctl(fd, 0xC0182101, struct.pack("QqiI", id_, 0, -error, 0))
    except OSError:
        pass


def main() -> None:
    job = json.load(sys.stdin)
    trial = job["trial"]
    if platform.machine() not in ("x86_64", "aarch64") or sys.maxsize < 2 ** 32:
        fail("not on this kind of processor")
    uid, gid = os.getuid(), os.getgid()
    if not uid:
        fail("not as root")
    libc.prctl(1, signal.SIGKILL, 0, 0, 0)                                      # it does not outlive TerpPilot
    if job.get("made"):                                                         # by bubblewrap, on a system that lets only that one do it. This is the first process in there already
        return tend(job, trial, job["bare"])
    ok(libc.unshare(NEWUSER | NEWNS | NEWPID | NEWIPC | NEWUTS | (NEWNET if trial else 0)), "unshare")
    for name, text in (("setgroups", "deny"), ("uid_map", f"{uid} {uid} 1"), ("gid_map", f"{gid} {gid} 1")):
        try:
            with open(f"/proc/self/{name}", "w") as f:
                f.write(text)
        except OSError as e:
            fail(f"{name}: {errno.errorcode.get(e.errno, '?')}")
    mount("none", "/", flags=REC | PRIVATE)
    pid = os.fork()                                                             # the first one of the new process namespace
    if pid:
        os.close(TELL)
        for fd in (0, 1, 2):
            os.close(fd)
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(s, lambda *_: os.kill(pid, signal.SIGKILL))
        while True:
            try:
                _, how = os.waitpid(pid, 0)
                os._exit(os.waitstatus_to_exitcode(how) if os.WIFEXITED(how) else 98)
            except InterruptedError:
                pass
    libc.prctl(1, signal.SIGKILL, 0, 0, 0)
    inside(job, trial)


def inside(job: dict, trial: bool) -> None:
    hold = job["hold"]                                                          # a folder of ours, open to nobody else
    roots, keep = job["roots"], []
    all_ = mounted()
    for r in roots:                                                             # a disk that hangs below a root would be an empty folder in the copy
        keep += [m for m in all_ if m.startswith(r.rstrip("/") + "/") and m not in roots and m not in keep]
    aside = {}
    for n, m in enumerate(keep):
        at = f"{hold}/aside{n}"
        try:
            os.mkdir(at) if os.path.isdir(m) else os.close(os.open(at, os.O_CREAT | os.O_WRONLY, 0o600))
        except OSError:
            continue
        if mount(m, at, flags=BIND, must=False):
            aside[m] = at
    # everything is read-only first, whatever hangs anywhere, but for the folder with the layers
    mount(job["at"], job["at"], flags=BIND)
    attr(b"/", 0x8000, 1, 0)
    attr(os.fsencode(job["at"]), 0, 0, 1)
    # "volatile": nothing is forced onto the disk for something that is thrown away in a moment
    bare = []                                                                   # a disk that cannot be copied this way, such as many a USB stick, is there to be read
    for n, (r, (upper, work)) in enumerate(zip(roots, job["layers"])):
        if not mount("overlay", r, "overlay", NOSUID | NODEV, f"lowerdir={opt(r)},upperdir={opt(upper)},workdir={opt(work)},userxattr" + ",volatile" * trial, must=not n):
            bare.append(r)
    for m, at in aside.items():
        mount(at, m, flags=BIND, must=False)
    if trial:
        dev = f"{hold}/dev"
        os.mkdir(dev)
        mount("tmpfs", dev, "tmpfs", NOSUID, "mode=0755,size=64k")
        for n in ("null", "zero", "full", "random", "urandom"):
            os.close(os.open(f"{dev}/{n}", os.O_CREAT | os.O_WRONLY, 0o600))
            mount(f"/dev/{n}", f"{dev}/{n}", flags=BIND)
        for n, to in (("fd", "/proc/self/fd"), ("stdin", "/proc/self/fd/0"), ("stdout", "/proc/self/fd/1"), ("stderr", "/proc/self/fd/2")):
            os.symlink(to, f"{dev}/{n}")
        os.mkdir(f"{dev}/shm", 0o1777)
        mount(dev, "/dev", flags=BIND | REC)
    share = [(os.open(src, os.O_PATH), at) for src, at in job["share"]]         # held by hand: the next lines cover the place where they lie
    for m in job["empty"]:                                                      # nobody's sockets, pipes and scratch files
        if os.path.isdir(m) and not os.path.islink(m):
            mount("tmpfs", m, "tmpfs", NOSUID | NODEV, f"mode={'0700' if m.startswith('/run/user/') else '1777'},size=25%")
        elif os.path.exists(m) and not os.path.islink(m):                       # a file, a socket or a device
            mount("/dev/null", m, flags=BIND)
    for src, at in share:                                                       # what the inside and the outside both see
        if not os.path.isdir(at):
            os.makedirs(at, 0o700)
        mount(f"/proc/self/fd/{src}", at, flags=BIND | REC)
        os.close(src)
    mount("proc", "/proc", "proc", NOSUID | NODEV | 8)                          # without this one, other programs of the user stand in it
    tend(job, trial, bare)


def tend(job: dict, trial: bool, bare: list[str]) -> None:
    """Starts the command and looks after it, in a copy that is there."""
    for what, most in job.get("limits", {}).items():
        try:
            resource.setrlimit(getattr(resource, "RLIMIT_" + what), (most, most))
        except (OSError, ValueError):
            pass
    if trial:
        try:
            os.nice(5)
        except OSError:
            pass
    listener = filter_() if trial else -1
    try:
        os.chdir(job["cwd"])
    except OSError:
        fail("the folder is not there")
    child = os.fork()
    if not child:
        try:
            os.setsid()
            for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP, signal.SIGPIPE):
                signal.signal(s, signal.SIG_DFL)
            null = os.open("/dev/null", os.O_RDONLY)
            os.dup2(null, 0)
            os.closerange(3, 4096)
            os.execve(job["args"][0], job["args"], job["env"])
        finally:
            os._exit(127)
    os.write(TELL, json.dumps({"up": True, "bare": bare}).encode() + b"\n")
    wake, tell = os.pipe()
    os.set_blocking(tell, False)
    signal.set_wakeup_fd(tell, warn_on_full_buffer=False)
    signal.signal(signal.SIGCHLD, lambda *_: None)
    for fd in (0, 1, 2):                                                        # the pipe ends when the command does
        os.close(fd)
    outside: set[str] = set()
    arm, poll = platform.machine() == "aarch64", select.poll()
    poll.register(wake, select.POLLIN)
    if listener >= 0:
        poll.register(listener, select.POLLIN)
    code = None
    while code is None:
        for fd, _ in poll.poll(1000):
            if fd == wake:
                os.read(wake, 4096)
            else:
                heard(fd, outside, arm)
        while True:
            try:
                p, how = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                break
            if not p:
                break
            if p == child:
                code = os.waitstatus_to_exitcode(how)
    os.write(TELL, json.dumps({"code": code, "outside": sorted(outside)}).encode() + b"\n")
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                                                      # the reason goes back, never a trace on somebody's pipe
        fail(f"{type(e).__name__} {e}"[:300])
