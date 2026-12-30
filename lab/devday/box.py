"""A box for one person: his home, the folder of the run, the harness and one version of TerpPilot. No network, no other home, no key. Made with bwrap on Linux."""
import calendar, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def tools(at):
    """The two small programs of a box, made once."""
    Path(at).mkdir(parents=True, exist_ok=True)
    for name, more in (("clock", ["-shared", "-fPIC", "-ldl"]), ("idle", ["-static"])):
        to, of, now = Path(at) / name, Path(at) / f"{name}.c", (HERE / f"{name}.c").read_bytes()
        if not to.exists() or not of.exists() or of.read_bytes() != now: part = Path(at) / f"{name}.{os.getpid()}"; subprocess.run(["gcc", "-O1", "-o", str(part), str(HERE / f"{name}.c"), *more], check=True); part.replace(to); of.write_bytes(now)          # a new file, so that a box that has the old one open keeps it


def command(words, run, home, user, show=(), env=None, kit="", clock=""):
    """run and home can be written to, what is in show can be read, and nothing else is there."""
    show = [str(x) for x in dict.fromkeys([HERE.parent, Path(sys.prefix), *show, kit])]; more = [x for a in show for x in ("--ro-bind", a, a)]
    keep = dict(PATH="/usr/bin:/bin", LANG="C.UTF-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1", LIBGL_ALWAYS_SOFTWARE="1", __EGL_VENDOR_LIBRARY_FILENAMES="/usr/share/glvnd/egl_vendor.d/50_mesa.json", __GLX_VENDOR_LIBRARY_NAME="mesa", **(env or {}))
    return ["bwrap", "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home", *more, "--bind", str(run), str(run),
            "--bind", str(home), f"/home/{user}", "--unshare-net", "--unshare-pid", "--unshare-ipc", "--die-with-parent", "--clearenv", *[x for k, v in {**keep, **timed(kit, clock)}.items() for x in ("--setenv", k, str(v))], "--chdir", str(run), sys.executable, *map(str, words)]


def timed(kit, clock):
    """clock: the moment at which this box begins, as "2026-12-30T09:00:00". There is no summer time in it."""
    at = calendar.timegm(time.strptime(clock, "%Y-%m-%dT%H:%M:%S")); return dict(DEVDAY_IDLE=f"{kit}/idle", LD_PRELOAD=f"{kit}/clock", DEVDAY_SHIFT=str(at - int(time.time())), TZ="UTC")


def start(words, run, home, user, show=(), env=None, log=None, kit="", clock=""): return subprocess.Popen(command(words, run, home, user, show, env, kit, clock), stdin=subprocess.DEVNULL, stdout=log or None, stderr=subprocess.STDOUT if log else None)
