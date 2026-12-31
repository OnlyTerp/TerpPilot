"""Runs one small Python script of the planner's own, with a fence around it. Started as a program of its own by filework.py, under whatever Python the PC has:

    python -I -B ownguard.py SHA256 SCRATCH ROOTS(json) SCRIPT [arguments]

The script may calculate, read his files in ROOTS and write into SCRATCH. The interpreter itself refuses the rest: the net, other programs, the registry, and every write, move or delete
anywhere else. ownscripts.py has read the script before, for what an interpreter cannot see. Only what comes with Python is used here.
"""
import sys


def fence(scratch, roots):
    import json, ntpath, os, re, shutil, tempfile                                       # noqa: E401
    real, norm, fsdecode, sep, null = os.path.realpath, os.path.normcase, os.fsdecode, os.sep, norm_null(os)
    home = norm(real(scratch))
    his = tuple(norm(real(r)) for r in (*roots, scratch))
    python = tuple(dict.fromkeys(norm(real(p)) for p in (sys.prefix, sys.base_prefix, sys.exec_prefix, os.path.dirname(os.__file__)) if p))
    hidden = re.compile(r"(?i)[\\/](?:\.[^\\/]*|[^\\/]*(?:secret|credential|password|passwort|contrase)[^\\/]*|id_(?:rsa|ed25519|ecdsa|dsa)[^\\/]*|[^\\/]+\.(?:pem|key|pfx|p12|kdbx|keystore|jks|wallet))(?=[\\/]|$)").search
    writes = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    changes = frozenset("os.remove os.rename os.rmdir os.mkdir os.link os.symlink os.truncate os.utime os.chmod os.chflags os.setxattr os.removexattr os.lchmod".split())
    looks = frozenset("os.listdir os.scandir os.chdir os.walk os.fwalk".split())
    never = ("socket.", "subprocess.", "ctypes.", "winreg.", "_winapi.", "urllib.", "http.", "ftplib.", "smtplib.", "poplib.", "imaplib.", "nntplib.", "telnetlib.", "webbrowser.", "msvcrt.", "sqlite3.", "pty.",
             "syslog.", "gc.", "pickle.", "code.", "cpython.", "sys.addaudithook", "sys.setprofile", "sys.settrace", "sys._current", "sys.remote_exec", "signal.pthread_kill", "resource.",
             "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.startfile", "os.kill", "os.chown", "os.lchown", "os.chroot", "os.lockf", "os.unshare", "os.setns")
    refused = "TerpPilot runs this script without asking for each run, so it may not {}. It may read his folders and write into {} only. Write there, or run it again with \"ask\":true, and he is asked."

    def below(path, tops):
        return any(path == t or path.startswith(t.rstrip(sep) + sep) for t in tops)

    def no(what):
        raise PermissionError(refused.format(what, scratch))

    def place(path):
        text = fsdecode(path)
        if text[:2] in ("\\\\", "//", "\\/", "/\\"):          # another PC, or a device: only to look there would call it
            no("reach another PC")
        return norm(real(text))

    def may_write(path):
        if path is None or isinstance(path, int):
            return
        if not below(place(path), (home,)):
            no(f"change {fsdecode(path)[:120]}")

    def may_read(path):
        if path is None or isinstance(path, int):
            return
        at = place(path)
        if below(at, python) or at == null:
            return
        top = next((t for t in his if below(at, (t,))), None)
        if top is None or top != home and hidden(at[len(top.rstrip(sep)):]):
            no(f"read {fsdecode(path)[:120]}")

    def heard(event, args):
        if event == "open":
            path, mode, flags = (*args, None, None, None)[:3]
            if isinstance(mode, str) and any(c in mode for c in "wax+") or isinstance(flags, int) and flags & writes:
                if isinstance(path, (str, bytes)) and place(path) == null:
                    return
                may_write(path)
            else:
                may_read(path)
        elif event in changes:
            if any(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in args[-2 if event in ("os.rename", "os.link") else -1:]) and event not in ("os.truncate", "os.chflags"):
                no("name a file by the number of its folder")
            for path in args[:2]:
                if isinstance(path, (str, bytes)) or hasattr(path, "__fspath__"):
                    may_write(path)
        elif event in looks:
            if args and args[0] is not None and not isinstance(args[0], int):
                place(args[0])
        elif event.startswith(never):
            no(f"use {event.partition('.')[0]}")

    # What only asks for a file's size or whether it is there tells no hook, and on Windows even that can call another PC
    def careful(ask):
        def f(path, *a, **k):
            if not isinstance(path, int):
                place_only(path)
            return ask(path, *a, **k)
        return f

    def place_only(path):
        if fsdecode(path)[:2] in ("\\\\", "//", "\\/", "/\\"):
            no("reach another PC")
    def by_name(ask):
        def f(path, *a, dir_fd=None, **k):
            if dir_fd is not None:              # the hook would hear only the last part of the path
                no("name a file by the number of its folder")
            return ask(path, *a, **k)
        return f
    os.open, shutil._use_fd_functions = by_name(os.open), False
    if hasattr(shutil, "_rmtree_unsafe"):
        shutil.rmtree.avoids_symlink_attacks = False
    for name in ("stat", "lstat", "access", "readlink", "statvfs"):
        if hasattr(os, name):
            setattr(os, name, careful(getattr(os, name)))
    if os.name == "nt":
        for name in ("exists", "isfile", "isdir", "islink", "isjunction", "isdevdrive", "lexists", "getsize", "getmtime", "samefile"):
            if hasattr(ntpath, name):
                setattr(ntpath, name, careful(getattr(ntpath, name)))
        shutil._winapi = object()               # it would copy past every hook
    tempfile.tempdir = scratch
    json.loads("0")
    sys.addaudithook(heard)


def norm_null(os):
    return os.path.normcase(os.path.realpath(os.devnull))


def begin():
    import hashlib, importlib, json, re                                              # noqa: E401
    sha, scratch, roots, script, *rest = sys.argv[1:]
    with open(script, "rb") as f:
        body = f.read()
    if hashlib.sha256(body).hexdigest() != sha:
        raise SystemExit("the script changed since it was read")
    for name in dict.fromkeys(re.findall(r"(?m)^\s*(?:import|from)\s+(PIL|numpy|scipy|openpyxl|docx|pptx|pypdf)\b", body.decode("utf-8", "replace"))):
        try:                                    # these bring libraries of their own along, so they come before the fence
            importlib.import_module(name)
            if name == "PIL":
                importlib.import_module("PIL.Image").init()
        except ImportError:
            pass
    sys.argv = [script, *rest]
    code = compile(body, script, "exec")
    fence(scratch, json.loads(roots))
    exec(code, {"__name__": "__main__", "__file__": script, "__builtins__": __builtins__})


if __name__ == "__main__":
    begin()
