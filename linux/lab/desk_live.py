"""The second desk for real: python lab/desk_live.py [picture.png]        as an ordinary user, never as root

It starts the whole program with a brain that answers from a file, on a screen of its own that stands for the user's desktop, in a home folder made for this. Then Terp writes a letter in Mousepad
on the second desk, while the user presses buttons on the first. What reached the user's desktop is written down by its X server, and what came of the files is read from the disk.
"""
from __future__ import annotations

import json
import os
import re
import pty
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import app_live
from app_live import HERE, LINUX, tried, until

RUN = [sys.executable, "-m", "terp"]
PROBE = r"""
import os, socket, subprocess
def door(at):
    s = socket.socket(socket.AF_UNIX)
    try:
        s.connect(at)
        return "open"
    except OSError as e:
        return "shut"
print("screen", door("\0/tmp/.X11-unix/X%s"))
print("bus", door("/run/dbus/system_bus_socket"), os.path.exists(%r))
print("keys", os.listdir(os.path.expanduser("~/.ssh")), os.path.getsize(os.path.expanduser("~/.netrc")))
print("socket", door(os.path.expanduser("~/.vault-token")))
print("firefox", os.listdir(os.path.expanduser("~/.mozilla")))
print("controls", subprocess.run(["dbus-send", "--session", "--print-reply", "--dest=org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus.GetAddress"], capture_output=True).returncode)
print("display", os.environ.get("DISPLAY") != ":%s")
"""


def brain(home: Path, number: str) -> dict:
    letter, probe = f"{home}/Documents/Letter.txt", home / "probe.py"
    probe.write_text(PROBE % (number, os.environ["DBUS_SESSION_BUS_ADDRESS"].partition("path=")[2].partition(",")[0], number))
    return {"answers": [
        {"if": "write a letter", "once": True, "say": '{"do":"open","app":"Mousepad"}'},
        {"if": "write a letter", "once": True, "each": .3, "say": '{"do":"type","text":"Dear Ada, this was written on the second desk."}\n{"do":"key","keys":"ctrl+s"}\n{"do":"look"}'},
        {"if": "write a letter", "once": True, "say": '{"do":"type","text":"' + letter + '"}\n{"do":"look"}'},
        {"if": "write a letter", "once": True, "say": '{"do":"click","id":{Save}}\n{"do":"look"}'},
        {"if": "write a letter", "say": '{"do":"done","expect":[{"shows":"Dear Ada"}],"say":"The letter is written."}'},
        {"if": "tidy", "once": True, "say": json.dumps(dict(do="run", command=f"echo changed >> '{letter}'; rm '{home}/Documents/old.txt'"))},
        {"if": "tidy", "say": '{"do":"done","say":"It is tidy."}'},
        {"if": "look around", "once": True, "say": json.dumps(dict(do="run", command=f"python3 '{probe}' > '{home}/Documents/seen.txt' 2>&1"))},
        {"if": "look around", "say": '{"do":"done","say":"I looked."}'},
        {"if": "take for ever", "say": '{"do":"wait","seconds":15}\n{"do":"wait","seconds":15}'},
    ], "else": '{"do":"fail","say":"The fake brain has no answer for that"}'}


def hand(*words: str, seconds: float = 25) -> str:
    """The user in a terminal of their own, as in agents_live.py. What it printed."""
    at = Path(tempfile.mkdtemp(prefix="terp-hand-"))
    (at / "xterm").symlink_to(os.path.realpath(sys.executable))
    subprocess.run(["setsid", "-f", str(at / "xterm"), str(HERE.parent / "desk_live.py"), "--terminal", str(at / "said"), *words], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=12, check=True)
    until(lambda: (at / "said.whole").exists(), seconds)
    return (at / "said").read_text() if (at / "said").exists() else ""


def terminal(to: str, words: list[str]) -> int:
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(LINUX)
        os.execv("/bin/bash", ["bash", "--norc", "-i"])
    os.write(fd, (shlex.join([*RUN, *words]) + f" > {to} 2>&1; echo $? > {to}.whole; exit\n").encode() if words[0] != "yes" else (shlex.join([*RUN, *words]) + f"; echo $? > {to}.whole; exit\n").encode())
    out = b""
    while True:
        try:
            out += os.read(fd, 1000)
        except OSError:
            return 0
        if b"[y/N]" in out:
            os.write(fd, b"y\n")
            out = b""


class Seen:
    """All that the X server of the user's desktop saw: each key and each move of the mouse, wherever it came from, the windows, and which one is in front."""

    def __init__(self) -> None:
        from Xlib import X, display
        from Xlib.ext import record
        self.X, self.events, self.d, own = X, [], display.Display(), display.Display()
        about = own.record_create_context(0, [record.AllClients], [dict(core_requests=(0, 0), core_replies=(0, 0), ext_requests=(0, 0, 0, 0), ext_replies=(0, 0, 0, 0), delivered_events=(0, 0), device_events=(X.KeyPress, X.MotionNotify), errors=(0, 0), client_started=False, client_died=False)])
        threading.Thread(target=own.record_enable_context, args=(about, lambda r: self.events.append(len(r.data)) if r.category == record.FromServer else None), daemon=True).start()
        self.watched: list[tuple] = []
        self.on = True
        threading.Thread(target=self._watch, daemon=True).start()

    def now(self) -> tuple:
        root = self.d.screen().root
        read = lambda name: tuple(p.value) if (p := root.get_full_property(self.d.intern_atom(name), self.X.AnyPropertyType)) else ()
        at = root.query_pointer()
        return read("_NET_CLIENT_LIST"), read("_NET_ACTIVE_WINDOW"), (at.root_x, at.root_y), self.d.get_input_focus().focus.id

    def _watch(self) -> None:
        while self.on:
            now = self.now()
            if not self.watched or self.watched[-1] != now:
                self.watched.append(now)
            time.sleep(.02)


def nested() -> list[int]:
    """The user's programs that have process numbers of their own, as all in a copy do. Its environment would say more, but it cannot be read from out here on every system.
    Glycin reads picture files for the programs of newer desktops, and has some, too."""
    out = []
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if p.stat().st_uid == os.getuid() and b"glycin" not in (p / "cmdline").read_bytes() and len(re.search(r"^NSpid:(.*)$", (p / "status").read_text(), re.M)[1].split()) > 1:
                out.append(int(p.name))
        except (OSError, TypeError):
            pass
    return out


BEFORE = set(nested())                                  # a browser of the user's may have some, too


def there() -> list[int]:
    """The programs on the second desk."""
    return [p for p in nested() if p not in BEFORE]


def copies() -> list[str]:
    """Those with a desk in it: a trial of a command has none."""
    return [str(p.parent) for p in Path("/var/tmp").glob(f"terppilot-{os.getuid()}-*/desk")]


def inside(shot: Path) -> int:
    from terp import desk, ipc
    home = Path.home()
    docs, state = home / "Documents", Path(os.environ["XDG_RUNTIME_DIR"]) / "practice.json"
    if why := desk.why_not():
        print(f"There is no second desk on this PC: {why}")
        return 1
    for d in (".ssh", ".mozilla", "Documents", ".config/terppilot", ".local/share"):
        (home / d).mkdir(parents=True)
    (home / ".ssh/id_ed25519").write_text("secret")
    (home / ".mozilla/cookies").write_text("secret")
    (home / ".netrc").write_text("secret")
    (docs / "old.txt").write_text("old")
    door = socket.socket(socket.AF_UNIX)
    os.chdir(home)                                      # a socket's name may not be long
    door.bind(".vault-token")
    door.listen(1)
    (home / ".config/terppilot/settings.json").write_text(json.dumps(dict(ready=True, pictures=False, speaks=False, ears="off")))
    script = Path(os.environ["XDG_RUNTIME_DIR"]) / "brain.json"
    script.write_text(json.dumps(brain(home, os.environ["DISPLAY"].strip(":").split(".")[0])))
    before = copies()

    def practice() -> dict:
        return json.loads(state.read_text())

    def status() -> dict:
        return ipc.call(dict(cmd="status"))["state"]

    def question() -> str:
        """What the user is asked, as they see it."""
        if not until(lambda: status()["phase"] == "holding", 30):
            return ""
        said = hand("status", "--json")
        return json.loads(said)["state"]["question"]

    def files() -> dict:
        return {str(p.relative_to(home)): p.read_bytes() for p in sorted(docs.rglob("*")) if p.is_file()}

    def begin(job: str) -> bool:
        said = hand("desk", job)
        if said.strip():
            print("          ", said.strip())
        return bool(until(there, 10))
    window = subprocess.Popen([sys.executable, str(HERE.parent / "practice_gtk3.py"), str(state)], stderr=subprocess.DEVNULL)
    log = open(home / "terp.log", "w")
    program = subprocess.Popen([*RUN, "--fake-brain", str(script), "--no-window"], cwd=LINUX, stdout=log, stderr=log)
    try:
        tried("the user's window and Terp are there", lambda: until(practice, 30) and until(lambda: ipc.running() and ipc.call(dict(cmd="status"))["took"].get("pilot"), 15))
        tried("the user's own request", lambda: (o := hand("do", "click refresh", "--wait")) and until(lambda: "refresh" in practice()["log"], 3) or print("            " + o, practice()))
        time.sleep(1.5)
        seen = Seen()
        from terp import hands
        h = hands.pick("x11")
        h.key("shift")
        tried("the recorder sees a key on the user's desktop", lambda: until(lambda: seen.events, 3))
        time.sleep(.5)
        seen.events.clear()
        seen.watched.clear()

        # a letter, with nothing of it on the user's desktop
        tried("a script cannot start a second desk", lambda: "only for the user" in (o := subprocess.run([*RUN, "desk", "write a letter", "--wait"], cwd=LINUX, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)).stdout + o.stderr or "may not use" in o.stderr)
        start = time.monotonic()
        tried("the second desk begins", lambda: begin("write a letter"))
        most = until(lambda: len(there()) > 5 and len(there()), 10)
        tried("with programs of its own", lambda: most and f"{most} of them")
        tried("the real letter is not there while it works", lambda: not (docs / "Letter.txt").exists())
        q = tried("it asks what to keep", question)
        print(f"            after {time.monotonic() - start:.1f} s")
        if not q:                                       # what became of it
            for f in (home / ".local/share/terppilot").rglob("*istory*"):
                print("            " + f.read_text(errors="replace")[:2500] if f.is_file() else "")
        tried("and says what it made, and where", lambda: "Letter.txt" in q and "Documents" in q and "Should I keep it?" in q)
        tried("before the yes, nothing is there", lambda: list(files()) == ["Documents/old.txt"])
        tried("no key, no mouse, no window and no focus moved on the user's desktop", lambda: not seen.events and len(seen.watched) == 1 and f"{len(seen.events)} events, {len(seen.watched[0][0])} window")
        hand("desk", "show")
        picture = home / ".cache/terppilot/second desk.png"
        tried("a picture of the second desk", lambda: until(lambda: picture.exists() and picture.stat().st_size > 5000, 6) and (shutil.copy(picture, shot) or str(shot)))
        time.sleep(.7)
        hand("yes")
        tried("after the yes the letter is there", lambda: until(lambda: "second desk" in (docs / "Letter.txt").read_text(), 6) and (docs / "Letter.txt").read_text())
        tried("nothing else of the home folder changed", lambda: set(files()) == {"Documents/Letter.txt", "Documents/old.txt"} and not (home / ".config/Mousepad").exists())
        tried("and nothing of the second desk is left", lambda: until(lambda: not there() and copies() == before, 5))

        # the user works on the first desk meanwhile, a command asks, and the answer to the files is no
        was = files()
        tried("a job with a command", lambda: begin("tidy my documents"))
        q = tried("the command asks the user first", question)
        tried("and says where it wants to run", lambda: q.startswith("On the second desk") and "rm" in q)
        time.sleep(.7)
        hand("yes")
        q = tried("then it asks what to keep", lambda: until(lambda: "Should I keep" in question(), 10) and question())
        tried("it names what was deleted and changed", lambda: "deleted “old.txt”" in q and "changed “Letter.txt”" in q and "keep both" in q)
        time.sleep(.7)
        hand("no")
        tried("after a no the files are as they were", lambda: until(lambda: not there() and copies() == before, 5) and files() == was)

        # the same, kept, and taken back
        begin("tidy my documents")
        question()
        time.sleep(.7)
        hand("yes")
        until(lambda: "Should I keep" in question(), 10)
        time.sleep(.7)
        hand("yes")
        tried("after a yes both are done", lambda: until(lambda: "Documents/old.txt" not in files() and files()["Documents/Letter.txt"].endswith(b"changed\n"), 6))
        tried("the deleted one is in the trash", lambda: (home / ".local/share/Trash/files/old.txt").read_text() == "old")
        until(lambda: status()["phase"] == "asleep", 5)
        hand("undo")
        tried("undo takes both back", lambda: until(lambda: files() == was, 6))

        # what it cannot reach
        begin("look around")
        question()
        time.sleep(.7)
        hand("yes")
        until(lambda: "Should I keep" in question(), 10)
        time.sleep(.7)
        hand("yes")
        until(lambda: (docs / "seen.txt").exists(), 6)
        got = (docs / "seen.txt").read_text() if (docs / "seen.txt").exists() else ""
        print("            " + got.strip().replace("\n", " | "))
        tried("the keys and the browser's sign-ins are not in there", lambda: "keys [] 0" in got and "firefox []" in got and "socket shut" in got and "display True" in got)
        tried("windows there say what is in them", lambda: "controls 0" in got)
        tried("nor the system's and the user's D-Bus", lambda: "bus shut False" in got)
        if "screen open" in got:
            print("LOOK        this kernel is older than 6.12, so a program that is made for it could still find the user's X server")

        # stop, while the user works
        tried("a long job", lambda: begin("take for ever"))
        until(lambda: len(there()) > 5, 10)
        tried("the user's own request goes on beside it", lambda: (o := hand("do", "click refresh", "--wait")) and until(lambda: "refresh" in practice()["log"], 3) and there() or print("            " + o))
        tried("how is it doing", lambda: "take for ever" in (o := hand("desk")) and o.strip())
        t = time.monotonic()
        hand("desk", "stop")
        tried("stop ends all of it", lambda: until(lambda: not there() and copies() == before, 5) and f"after {time.monotonic() - t:.1f} s")
        begin("take for ever")
        until(lambda: len(there()) > 5, 10)
        program.kill()
        tried("a TerpPilot that is killed takes its second desk along", lambda: program.wait(5) is not None and until(lambda: not there(), 5))
        left = [c for c in copies() if c not in before]
        from terp import layer
        real = time.time
        layer.time.time = lambda: real() + 100
        layer.sweep()
        layer.time.time = real
        tried("and the next one clears up", lambda: left and not set(left) & set(copies()))
    finally:
        for p in (program, window):
            if p.poll() is None:
                p.terminate()
                p.wait(12)
        log.close()
        at = home / ".cache/terppilot/terppilot.log"
        errors = [x for x in at.read_text().splitlines() if " E " in x] if at.exists() else []
        if errors or (home / "terp.log").read_text().strip():
            print("--- what went wrong inside\n" + "\n".join(errors[:20]) + (home / "terp.log").read_text()[-2000:])
    bad = app_live.bad
    print("all good" if not bad else f"{bad} went wrong", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--terminal"]:
        sys.exit(terminal(a[1], a[2:]))
    if a[:1] == ["--inside"]:
        sys.exit(inside(Path(a[1])))
    if not os.getuid():
        sys.exit("Start this as an ordinary user: the kernel makes no copy for root.")
    # Not in /tmp: that is another one in the copy. And not the user's real home, although nothing in it would change.
    with tempfile.TemporaryDirectory(prefix="terp-desk-", dir=Path.home(), ignore_cleanup_errors=True) as own:
        to = Path(a[0] if a else tempfile.gettempdir() + "/terp-desk.png").resolve()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "TERPPILOT_"))}
        sys.exit(subprocess.run(["env", f"HOME={own}", "bash", str(HERE.parent / "desks" / "x11.sh"), "openbox", "--", "env", "-u", "XDG_CONFIG_HOME", "-u", "XDG_CACHE_HOME", "-u", "XDG_DATA_HOME",
                                 sys.executable, str(HERE.parent / "desk_live.py"), "--inside", str(to)], env=env, timeout=300).returncode)
