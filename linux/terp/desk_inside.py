"""The second desk from the inside: the first program in the copy of the user's files (layer.py). desk.py starts it.

It brings up a screen that nobody sees, a window manager, a D-Bus and accessibility, all of its own, and then the same Pilot that works on the user's desktop. It has no bar, no voice, no keys, no timers and
no model. What it wants to know from a model, and every question for the user, goes over a socket to the TerpPilot that the user sees. When this program ends, the kernel ends all that was started here.

    one JSON object on each line. From here:    {"id", "call": "brain" | "ask" | "approve", ...}    {"stop": slot}  {"fresh": slot}  {"step", "ok"}  {"up"}  {"picture"}  {"over"}
    from the program outside:                   {"id", "text"}  {"id", "end": {...}}                {"goal"}  {"halt"}  {"look"}
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import queue
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

AT = Path("/tmp/desk")                                  # the folder that both sides see
RUN = Path("/tmp/desk-run")                             # sockets of this desk. Only seen in here
SIZE = "1280x1024x24"                                   # what the newest Xvfb tells window managers, whatever it is asked for
MANAGERS = (("openbox", "--sm-disable"), ("xfwm4", "--compositor=off"), ("marco", "--no-composite"), ("metacity", "--no-composite"), ("icewm",), ("kwin_x11",))
MOST = 16 << 20                                         # one line: a picture may be in it


def manager() -> tuple[str, ...]:
    return next((m for m in MANAGERS if shutil.which(m[0])), ())


# ---- the way out ----

class Line:
    """The socket, for either side. `call` waits for an answer, and gives pieces of it to `on` before."""

    def __init__(self, s: socket.socket):
        self.s, self.lock, self.open, self.n = s, threading.Lock(), True, 0
        self.waits: dict[int, queue.Queue] = {}

    def send(self, **m: Any) -> None:
        with self.lock:
            try:
                self.s.sendall(json.dumps(m, ensure_ascii=False).encode("utf-8", "replace") + b"\n")
            except OSError:
                self.open = False

    def call(self, what: str, on: Callable[[str], None] | None = None, **more: Any) -> dict:
        got: queue.Queue = queue.Queue()
        with self.lock:
            self.n += 1
            n = self.n
            self.waits[n] = got
        try:
            self.send(id=n, call=what, **more)
            while True:
                m = got.get() if self.open else {"end": {"gone": True}}
                if "end" in m:
                    return m["end"]
                if on:
                    on(str(m.get("text") or ""))
        finally:
            self.waits.pop(n, None)

    def lines(self) -> Any:
        """What the other side says, until it is gone. Answers go to whoever waits for them."""
        kept = bytearray()
        looked = 0
        while self.open:
            at = kept.find(b"\n", looked)
            if at < 0:
                looked = len(kept)
                try:
                    more = self.s.recv(1 << 18)
                except OSError:
                    more = b""
                if not more or len(kept) > MOST:
                    break
                kept += more
                continue
            line, looked = bytes(kept[:at]), 0
            del kept[:at + 1]
            try:
                m = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(m, dict):
                if "call" not in m and (to := self.waits.get(m.get("id"))):
                    to.put(m)
                else:
                    yield m
        self.close()

    def close(self) -> None:
        self.open = False
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        for to in list(self.waits.values()):
            to.put({"end": {"gone": True}})


class Remote:
    """core.Brain, for a brain that lives in the program outside. Its sign-in never comes in here."""

    def __init__(self, line: Line, slot: str):
        from .core import Down
        self.line, self.slot, self.ended = line, slot, True
        got = line.call("brain", slot=slot)
        if "name" not in got:
            raise Down(str(got.get("down") or "The brain cannot be reached from the second desk."))
        self.name, self.room, self.sees, self.near = str(got["name"]), int(got["room"]), bool(got["sees"]), bool(got["near"])

    def ask(self, text: str, picture: bytes | None = None, on_text: Callable[[str], None] | None = None) -> str:
        from .core import Down, Halt
        got = self.line.call("ask", on_text, slot=self.slot, text=text, picture=base64.b64encode(picture).decode() if picture else "")
        if "text" in got:
            self.ended = bool(got.get("ended"))
            return str(got["text"])
        if "down" in got:
            raise Down(str(got["down"]))
        raise Halt()                                    # it was stopped, or nobody is there any more

    def stop(self) -> None:
        self.line.send(stop=self.slot)

    def fresh(self) -> None:
        self.line.send(fresh=self.slot)

    def warm(self) -> None: ...                         # the other side does that by itself
    def close(self) -> None: ...


# ---- the desktop ----

def fence() -> bool:
    """Programs in here share the network with the user's, and some programs, the X server of the user among them, can be reached through a name in it. Linux 6.12 and newer can forbid that, for all that is started from now on."""
    libc = ctypes.CDLL(None, use_errno=True)
    want = ctypes.create_string_buffer(struct.pack("QQQ", 0, 0, 1), 24)         # LANDLOCK_SCOPE_ABSTRACT_UNIX_SOCKET
    fd = libc.syscall(444, want, ctypes.c_size_t(24), 0)
    if fd < 0:
        return False
    libc.prctl(38, 1, 0, 0, 0)
    ok = libc.syscall(446, fd, 0) == 0
    os.close(fd)
    return ok


def _taken() -> set[int]:
    """The displays of other people on this PC, the user's own among them. A program asks for a display by its number, and the network is shared, so this desk takes one that nobody has."""
    try:
        return {int(n) for n in re.findall(r"/tmp/\.X11-unix/X(\d+)", Path("/proc/net/unix").read_text(errors="replace"))}
    except OSError:
        return set()


def _until(ok: Callable[[], Any], seconds: float, p: subprocess.Popen | None = None) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if ok():
            return True
        if p is not None and p.poll() is not None:
            return False
        time.sleep(.03)
    return False


def _start(*args: str) -> subprocess.Popen:
    return subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def screen() -> None:
    """Xvfb, D-Bus and the window manager. Raises Trouble."""
    from .core import Trouble
    if not shutil.which("Xvfb") or not manager() or not shutil.which("dbus-daemon"):
        raise Trouble("Xvfb, a window manager or dbus-daemon is not installed")
    RUN.mkdir(mode=0o700, exist_ok=True)
    os.makedirs("/tmp/.X11-unix", mode=0o1777, exist_ok=True)
    os.makedirs("/tmp/.ICE-unix", mode=0o1777, exist_ok=True)
    taken = _taken()
    n = next(n for n in range(90, 10_000) if n not in taken)
    # Only who knows this number gets in. It is written for this PC by its name, and for any.
    key, part = secrets.token_bytes(16), lambda b: struct.pack(">H", len(b)) + b
    name = part(str(n).encode()) + part(b"MIT-MAGIC-COOKIE-1") + part(key)
    auth = RUN / "xauthority"
    auth.write_bytes(struct.pack(">H", 256) + part(os.uname().nodename.encode()) + name + struct.pack(">H", 0xFFFF) + part(b"") + name)
    auth.chmod(0o600)
    os.environ.update(DISPLAY=f":{n}", XAUTHORITY=str(auth), XDG_RUNTIME_DIR=str(RUN), DBUS_SESSION_BUS_ADDRESS=f"unix:path={RUN}/bus", XDG_SESSION_TYPE="x11", GDK_BACKEND="x11", QT_QPA_PLATFORM="xcb",
                      LIBGL_ALWAYS_SOFTWARE="1", GNOME_ACCESSIBILITY="1", QT_ACCESSIBILITY="1", QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1", MOZ_ENABLE_WAYLAND="0", TMPDIR="/tmp")
    x = _start("Xvfb", f":{n}", "-screen", "0", SIZE, "-nolisten", "tcp", "-noreset", "-auth", str(auth))
    if not _until(lambda: os.path.exists(f"/tmp/.X11-unix/X{n}"), 15, x):
        raise Trouble("the screen of the second desk did not start")
    bus = _start("dbus-daemon", "--session", "--nofork", "--nopidfile", f"--address=unix:path={RUN}/bus")
    if not _until((RUN / "bus").exists, 5, bus):
        raise Trouble("the second desk has no D-Bus")
    from .desktops import x11
    d = x11.connect()
    try:
        from Xlib import X
        root = d.screen().root
        root.change_attributes(background_pixel=0x2E3440)
        root.clear_area()
        d.sync()
        m = _start(*manager())
        if not _until(lambda: root.get_full_property(d.intern_atom("_NET_SUPPORTING_WM_CHECK"), X.AnyPropertyType), 15, m):
            raise Trouble("the window manager of the second desk did not start")
    finally:
        d.close()


# ---- the work ----

HERE = "that only works on your own desk, not on the second one"


def services(settings: Any) -> Any:
    """Windows, pages, files and commands work here. The sound, the power, timers, notes and the like are the user's own things, and belong to the TerpPilot that the user sees."""
    from .core import Step, Trouble, flat
    from .services import GUEST, LinuxServices

    class Services(LinuxServices):
        def serve(self, step: Step, screen: Any = None) -> str:
            act = str(step.get("do") or "")
            if act not in ("find", "run") and not (act == "pc" and flat(str(step.get("act") or "")).lower() in GUEST):
                raise Trouble(HERE)
            return super().serve(step, screen)

        def facts(self, goal: str = "") -> str:
            return f"Now: {self._day(self.timers.local(self.timers.clock.now()))}."
    return Services(settings=settings)


class Worker:
    """What wiring.Parts calls the app, as far as the pilot asks for it."""
    job = None

    def __init__(self, line: Line):
        self.line = line
        self.pilot: Any = None
        self.desktop: Any = None

    def approve(self, question: str) -> bool:
        return self.line.call("approve", question=question).get("yes") is True

    def tell(self, what: str, **more: Any) -> None:
        if what == "step":
            self.line.send(step=str(more.get("text") or "")[:400], ok=bool(more.get("ok", True)))

    def room(self, watch: Any) -> bool:
        from .core import Trouble
        raise Trouble(HERE)

    def look(self) -> None:
        try:
            self.line.send(picture=base64.b64encode(self.desktop.picture()[0]).decode() if self.desktop else "")
        except Exception:
            self.line.send(picture="")

    def begin(self) -> None:
        from . import desktops
        from .pilot import Pilot
        from .services.store import Settings
        from .wiring import Brains, Parts, voice_settings
        screen()
        settings = Settings()
        sv = services(settings)
        self.desktop = d = desktops.pick(closed=sv.closed)
        sv.desktop = d
        brains = Brains(lambda thinking, web: Remote(self.line, "web" if web else "thinker" if thinking else "planner"))
        parts = Parts(settings=settings, made={"brains": brains}, tests=True)
        parts.services, parts.desktop = sv, d
        self.pilot = p = Pilot(d, sv, brains.planner, brains.thinker, sight=parts._sight, approve=self.approve, emit=self.tell)
        p.room, p.lang = self.room, lambda: voice_settings(settings)["language"].lower()
        sv.keep, sv.stopped, sv.app = p.keep, lambda: p.halted, parts._app

    def work(self, goal: str) -> None:
        o = self.pilot.run(goal)
        time.sleep(.3)                                  # the last window may still be drawing
        self.look()
        self.line.send(over=dict(status=o.status, say=o.say or (o.steps[-1] if o.steps else "Done"), steps=o.steps, ms=o.ms, used_model=o.used_model))

    def hear(self) -> None:
        for m in self.line.lines():
            if "goal" in m and self.pilot:
                threading.Thread(target=self._work, args=(str(m["goal"]),), name="job", daemon=True).start()
            elif m.get("halt") and self.pilot:
                self.pilot.halt()
            elif m.get("look"):
                threading.Thread(target=self.look, name="look", daemon=True).start()

    def _work(self, goal: str) -> None:
        try:
            self.work(goal)
        except Exception as e:
            self.broke(e)

    def broke(self, e: Exception) -> None:
        from .app import log, sentence, trace
        from .core import Trouble
        if not isinstance(e, Trouble):
            log.error("second desk: %s", trace(e))
        self.line.send(over=dict(status="error", say=sentence(e) if isinstance(e, Trouble) else f"The second desk did not work ({type(e).__name__}).", steps=[], ms=0, used_model=False))


def main() -> int:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
    s.connect(str(AT / "sock"))                         # before anything else runs here: the other side lets in only one
    fence()
    w = Worker(Line(s))
    try:
        w.begin()
    except Exception as e:
        w.broke(e)
    else:
        w.line.send(up=True)
    w.hear()                                            # until the other side is gone
    return 0


if __name__ == "__main__":
    sys.exit(main())
