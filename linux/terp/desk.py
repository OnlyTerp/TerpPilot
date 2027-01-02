"""The second desk: Terp does a job on a desktop of its own that nobody sees, in a copy of the user's files, while the user goes on working.

    why_not()       "" if this PC can do that, or else why not and what helps
    Desk            one job there: starts it, answers what it asks for, ends it. It has a thread of its own
    Second          the second desk as app.py sees it: what is said to it, its questions, and what is kept in the end
    clean()         takes away what an earlier TerpPilot left

Nothing that happens there reaches the user's windows, and nothing reaches the user's files before they said yes. What a program there does on the internet is real, so everything that needs a yes on the
user's own desktop needs one there as well. The brain stays out here: its sign-in is never in the copy. The other side of the socket is desk_inside.py.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import shutil
import socket
import struct
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable

from . import core, layer
from .core import Down, Halt, Outcome, Trouble, cut, flat
from .desk_inside import AT, Line, manager
from .layer import Change, Layer

log = logging.getLogger("terp")
LONGEST = 30 * 60                       # seconds that a job may take there
CODE = "import sys; sys.path.insert(0, sys.argv.pop(1)); from terp.desk_inside import main; sys.exit(main())"

# What is empty in there: keys, sign-ins, and the programs that are signed in as the user. A program with a copy of a sign-in could act as the user, and what it renews there would be lost, which signs the user out.
KEYS = (".ssh .gnupg .pki .password-store .aws .azure .kube .docker .netrc .git-credentials .npmrc .pypirc .Xauthority .ICEauthority .vault-token .terraform.d .config/gcloud .config/gh .config/glab-cli .config/hub .config/rclone "
        ".config/op .cargo/credentials.toml .cargo/credentials .local/share/keyrings .local/share/kwalletd .local/share/keybase .claude .claude.json .config/claude .codex .gemini .config/anthropic .config/github-copilot").split()
VAULTS = (".config/Bitwarden .config/1Password .config/keepassxc .cache/keepassxc .config/Enpass .local/share/Enpass .config/Proton* .config/Dashlane .config/NordPass .config/Passky .config/buttercup* .lastpass .local/share/lpass .local/share/pass "
          "snap/bitwarden snap/1password snap/keepassxc .var/app/com.bitwarden.desktop .var/app/com.onepassword.OnePassword .var/app/org.keepassxc.KeePassXC .var/app/me.proton.* .var/app/org.gnome.World.Secrets").split()
BROWSERS = (".mozilla .config/mozilla .librewolf .config/librewolf .zen .config/zen .waterfox .floorp .tor-browser .config/google-chrome* .config/chromium* .config/BraveSoftware .config/microsoft-edge* .config/vivaldi* .config/opera* .config/thorium* .config/net.imput.helium "
            ".config/epiphany .local/share/epiphany .local/share/falkon .local/share/qutebrowser snap/firefox snap/chromium snap/brave snap/opera snap/vivaldi .var/app/org.mozilla.* .var/app/com.google.Chrome* .var/app/org.chromium.* .var/app/com.brave.* .var/app/com.microsoft.Edge* "
            ".var/app/com.vivaldi.* .var/app/com.opera.* .var/app/io.gitlab.librewolf* .var/app/app.zen_browser.* .var/app/net.waterfox.* .var/app/one.ablaze.floorp .var/app/org.gnome.Epiphany .var/app/com.github.Eloston.*").split()
SIGNED_IN = (".thunderbird .config/evolution .local/share/evolution .cache/evolution .config/geary .local/share/geary .config/goa-1.0 .config/kmail* .local/share/akonadi* .config/Signal* .config/discord* .config/Slack .config/Element* .config/teams* .config/WhatsApp* .config/whatsapp* .config/zoom* .zoom "
             ".local/share/TelegramDesktop .config/telegram* .config/spotify .config/Nextcloud .config/Dropbox .dropbox .steam .local/share/Steam snap/thunderbird snap/slack snap/discord snap/signal-desktop snap/telegram-desktop snap/spotify snap/steam .var/app/org.mozilla.Thunderbird .var/app/org.signal.* "
             ".var/app/com.discordapp.* .var/app/com.slack.* .var/app/org.telegram.* .var/app/im.riot.* .var/app/com.spotify.* .var/app/com.valvesoftware.*").split()
# Doors to programs that run outside: the system's D-Bus can turn the PC off, and Docker's is as good as root. And what hears, sees, sounds and types.
DOORS = ("/run/dbus", "/run/docker.sock", "/run/podman", "/run/containerd", "/run/libvirt", "/run/snapd.socket", "/run/snapd-snap.socket", "/run/cups", "/run/avahi-daemon", "/run/pcscd", "/run/tailscale", "/run/screen", "/run/tmux", "/dev/snd", "/dev/input", "/dev/uinput", "/dev/video0", "/dev/video1", "/dev/video2", "/dev/video3")
NOT_THERE = re.compile(r"DISPLAY|WAYLAND_\w+|XAUTHORITY|SESSION_MANAGER|DBUS_\w+|SWAYSOCK|I3SOCK|HYPRLAND_\w+|GNOME_\w+|KDE_\w+|XDG_(?:RUNTIME_DIR|SESSION_\w+|SEAT\w*|VTNR|CURRENT_DESKTOP|ACTIVATION_TOKEN)|DESKTOP_\w+|SSH_\w+|GPG_\w+|INVOCATION_ID|JOURNAL_STREAM|NOTIFY_SOCKET|"
                       r"PULSE_\w+|PIPEWIRE_\w+|TMUX\w*|STY|TERPPILOT_\w+|PYTHON\w+|TMPDIR|WINDOWID|AT_SPI_\w+|.*(?:_KEY|_TOKEN|_SECRET|PASSWORD|_PASS|CREDENTIALS?)")
SCRAPS = re.compile(r"\..*|.*~|~\$.*|#.*#|.*\.(?:part|crdownload|swp|tmp|lock)|lost\+found|nohup\.out")          # what programs leave lying around while they work


def missing() -> str:
    """What has to be installed."""
    need = [n for n, there in (("Xvfb", shutil.which("Xvfb")), ("a window manager such as openbox", manager()), ("dbus-daemon", shutil.which("dbus-daemon"))) if not there]
    return " and ".join(need)


def why_not() -> str:
    if need := missing():
        return f"{need} {'are' if ' and ' in need else 'is'} not installed"
    return layer.why_not()


def hidden(home: str | None = None) -> list[str]:
    home = home or layer.home()
    out: list[str] = []
    for one in (*KEYS, *VAULTS, *BROWSERS, *SIGNED_IN):
        out += map(str, Path(home).glob(one)) if "*" in one else [f"{home}/{one}"]
    for var, or_, inside in (("XDG_CONFIG_HOME", ".config", KEYS + VAULTS + BROWSERS + SIGNED_IN), ("XDG_DATA_HOME", ".local/share", KEYS + VAULTS + BROWSERS + SIGNED_IN)):
        if (at := os.environ.get(var)) and os.path.realpath(at) != os.path.realpath(f"{home}/{or_}"):
            for one in inside:
                if one.startswith(or_ + "/"):
                    out += map(str, Path(at).glob(one[len(or_) + 1:]))
    # TerpPilot's own notes, history and settings. Its Python lies there as well, and is needed.
    for kind in ("data", "config", "cache"):
        at = core.folder(kind)
        out += [str(x) for x in at.iterdir() if x.name != "venv"] if (at / "venv").exists() else [str(at)]
    run = f"/run/user/{os.getuid()}"
    return [x for x in dict.fromkeys([*out, *DOORS, run]) if os.path.exists(x)]


def environment(keys: Iterable[str] = ()) -> dict[str, str]:
    """The user's, without the ways to their desktop and without keys. `keys`: names of variables that hold one."""
    keys = set(keys)
    env = {k: v for k, v in os.environ.items() if not NOT_THERE.fullmatch(k) and k not in keys}
    env.update(TERPPILOT_HOME=str(AT / "own"), PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1", **({"TERPPILOT_SHUT_IN": "1"} if layer.shut_in() else {}))
    return env


# ---- what came of it ----

def offered(changes: Iterable[Change], goal: str = "", roots: Iterable[str] = ()) -> list[Change]:
    """Only what people would call their files. Settings of programs change all the time, and nobody asked for that. A hidden file counts if the job named it."""
    roots, out = list(roots) or [layer.home()], []
    for c in changes:
        root = max((r for r in roots if c.path.startswith(r.rstrip("/") + "/")), key=len, default="")
        part = c.path[len(root):].strip("/").split("/") if root else []
        named = len(part) > 0 and all(re.search(rf"(?<![\w.]){re.escape(p)}(?!\w)", goal) for p in {*(p for p in part if p.startswith(".")), part[-1]}) and any(p.startswith(".") for p in part)
        if part and (named or part[0] != "snap" and not any(SCRAPS.fullmatch(p) for p in part)) and not (c.kind == "mode" and c.folder):
            out.append(c)
    # A new folder that holds nothing of all this is only there for a program.
    return [c for c in out if not (c.kind == "new" and c.folder and any(o.path.startswith(c.path + "/") for o in changes) and not any(o.path.startswith(c.path + "/") for o in out))]


def _place(path: str) -> str:
    home, at = layer.home(), os.path.dirname(path)
    return "your home folder" if at == home else at[len(home) + 1:] if at.startswith(home + "/") else at


def _join(all_: list[str]) -> str:
    return all_[0] if len(all_) < 2 else ", ".join(all_[:-1]) + " and " + all_[-1]


def told(changes: list[Change], most: int = 6) -> tuple[str, int]:
    """What it did to the files, for people: "made Budget.ods in Documents and changed notes.txt". And how many things that are."""
    say: dict[str, list[str]] = {}
    for c in changes:
        if any(o.folder and o.kind == c.kind and c.path.startswith(o.path + "/") for o in changes):
            continue                                        # it is counted with its folder
        name, inside = f"“{cut(flat(core.visible(os.path.basename(c.path))), 70)}”", ""
        if c.folder:
            n = sum(o.path.startswith(c.path + "/") and not o.folder and o.kind in (c.kind, "moved") for o in changes)
            name, inside = f"the folder {name}", f" with {n} file{'s' * (n != 1)}" if n else ""
        if c.kind == "new":
            say.setdefault("made", []).append(f"{name}{inside} in {_place(c.path)}")
        elif c.kind == "gone":
            say.setdefault("deleted", []).append(f"{name}{inside}")
        elif c.kind == "moved":
            to = f"to {_place(c.path)}" if os.path.basename(c.was) == os.path.basename(c.path) else f"as {name}" if os.path.dirname(c.was) == os.path.dirname(c.path) else f"to {_place(c.path)} as {name}"
            say.setdefault("moved" if not to.startswith("as") else "renamed", []).append(f"“{cut(flat(core.visible(os.path.basename(c.was))), 70)}” {to}")
        else:
            say.setdefault("changed", []).append(name)
    total, parts = sum(map(len, say.values())), []
    for verb in ("deleted", "changed", "renamed", "moved", "made"):         # what matters most is never among those that are only counted
        names = say.get(verb, [])
        if names:
            shown = names[:max(1, most - sum(len(p[1]) for p in parts))]
            parts.append((verb, shown + [f"{len(names) - len(shown)} more"] * (len(names) > len(shown))))
    return _join([f"{verb} {_join(names)}" for verb, names in parts]), total


def should(changes: list[Change]) -> str:
    did, n = told(changes)
    gone = " What it deleted goes to your trash." if any(c.kind == "gone" for c in changes) else ""
    return f"It {did}.{gone} Should I keep {'it' if n == 1 else 'both' if n == 2 else f'all {n}'}?"


# ---- one job ----

class Desk:
    """`brains`: wiring.Brains of its own. `tell(what, **more)` hears "up", "step" and "over", `approve(question)` waits for the user. Both are called on threads of this."""

    def __init__(self, goal: str, settings: dict, private: str, brains: Any, tell: Callable[..., None], approve: Callable[[str], bool]):
        self.goal, self.settings, self.private, self.brains, self.tell, self.approve = goal, settings, private, brains, tell, approve
        self.began, self.last, self.up = time.monotonic(), "", False
        self.layer: Layer | None = None
        self.line: Line | None = None
        self.outcome: Outcome | None = None
        self.changes: list[Change] = []
        self.shot, self.shown, self.shots = b"", 0, threading.Condition()
        self.stopped = self.late = False
        self.over = threading.Event()
        self.thread = threading.Thread(target=self._run, name="second-desk", daemon=True)         # the kernel ends the copy with the thread that made it

    def start(self) -> "Desk":
        self.thread.start()
        return self

    def stop(self, late: bool = False) -> None:
        """At once, from any thread."""
        if self.over.is_set():
            return
        self.stopped, self.late = self.stopped or not late, late
        if self.line:
            self.line.close()

    def drop(self) -> None:
        """The copy and all that was made in it are gone after this."""
        lay, self.layer, self.changes = self.layer, None, []
        if lay:
            lay.drop()

    def look(self, seconds: float = 5) -> bytes:
        """A picture of it now, or the last one."""
        with self.shots:
            if self.line and self.line.open and self.up and not self.over.is_set():
                before = self.shown
                self.line.send(look=True)
                self.shots.wait_for(lambda: self.shown > before or self.over.is_set(), seconds)
            return self.shot

    def _run(self) -> None:
        o = None
        try:
            if why := why_not():
                raise Trouble(f"the second desk does not work on this PC: {why}. terppilot doctor says what helps")
            self.layer = Layer()
            o = self._serve(self.layer)
        except Trouble as e:
            from .app import sentence
            o = Outcome("error", sentence(e))
        except Exception as e:
            from .app import trace
            log.error("desk: %s", trace(e))
            o = Outcome("error", "Something went wrong with the second desk, so I ended it")
        try:
            if self.layer:
                self.layer._end()                           # before the files are looked at: nothing writes there any more
                self._log()
                if not self.stopped:
                    self.changes = offered(self.layer.changes(), self.goal, self.layer.roots)
        except Exception as e:
            from .app import trace
            log.error("desk: %s", trace(e))
            o = Outcome("error", "I could not see what the second desk changed, so nothing of it was kept")
        self.outcome = Outcome("stopped", "Stopped") if self.stopped else o
        if self.stopped or not self.changes:
            self.drop()
        log.info("desk %s ms=%d", self.outcome.status, (time.monotonic() - self.began) * 1000)
        self.over.set()
        self.tell("over")

    def _log(self) -> None:
        """What went wrong inside. Like the log out here, it holds no words of the user."""
        try:
            at = self.layer.at / "desk/own/cache/terppilot.log"
            if at.resolve() != at or at.stat().st_size > 1_000_000:             # programs in there can write in this folder, and a link could lead anywhere
                return
            lines = at.read_text("utf-8", "replace").splitlines()
        except OSError:
            return
        for line in [x for x in lines if " E " in x][:10]:
            log.error("inside: %s", cut(line.partition(" E ")[2], 300))

    def _serve(self, lay: Layer) -> Outcome:
        at = lay.at / "desk"
        for d in (at, at / "own", at / "own/config", at / "own/data"):
            d.mkdir(0o700)
        (at / "own/config/settings.json").write_text(json.dumps(self.settings), "utf-8")
        (at / "own/data/private.json").write_text(self.private, "utf-8")
        door = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM | socket.SOCK_CLOEXEC)
        door.bind(str(at / "sock"))
        door.listen(1)
        door.settimeout(.3)
        timer = threading.Timer(LONGEST, self.stop, (True,))
        timer.daemon = True
        timer.start()
        busy: dict[str, Any] = {}
        try:
            top = str(Path(__file__).resolve().parents[1])
            p = lay.open([sys.executable, "-I", "-c", CODE, top], env=environment(str(v) for k, v in self.settings.items() if k.endswith("_key")), share=[(str(at), str(AT))], hide=hidden())
            s = None
            end = time.monotonic() + 20
            while s is None:                                # the first one that comes is ours: nothing else runs in there yet
                if self.stopped:
                    return Outcome("stopped", "Stopped")
                if p.poll() is not None or time.monotonic() > end:
                    raise Trouble("the second desk did not start")
                try:
                    s, _ = door.accept()
                except TimeoutError:
                    pass
            door.close()
            (at / "sock").unlink()
            if struct.unpack("3i", s.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1] != os.getuid():
                raise Trouble("somebody else came to the second desk, so I ended it")
            s.settimeout(None)
            self.line = line = Line(s)
            if self.stopped:                                # it was said just before there was a line
                line.close()
            got = None
            for m in line.lines():
                if got := self._hear(m, busy):
                    break
            if self.late:
                return Outcome("unproven", f"It did not get to the end in {LONGEST // 60} minutes, so I stopped it")
            return got or Outcome("stopped" if self.stopped else "error", "Stopped" if self.stopped else "The second desk ended by itself before the job was done")
        finally:
            timer.cancel()
            door.close()
            if self.line:
                self.line.close()
            with self.shots:
                self.shots.notify_all()
            for b in list(busy.values()):
                try:
                    b.stop()
                except Exception:
                    pass
            self.brains.reset()

    # ---- what it says ----

    def _hear(self, m: dict, busy: dict[str, Any]) -> Outcome | None:
        """Nothing that comes from there does anything out here but ask, show and tell."""
        if m.get("up"):
            self.up = True
            self.line.send(goal=self.goal)
            self.tell("up")
        elif "call" in m:
            threading.Thread(target=self._answer, args=(m, busy), name="second-desk-ask", daemon=True).start()
        elif "step" in m:
            self.last = cut(flat(str(m["step"])), 200)
            self.tell("step", text=self.last, ok=m.get("ok") is not False)
        elif "stop" in m or "fresh" in m:
            if b := busy.get(str(m.get("stop") or m.get("fresh"))):
                b.stop() if "stop" in m else b.fresh()
        elif "picture" in m:
            with self.shots:
                try:
                    self.shot = base64.b64decode(str(m["picture"])) or self.shot
                except ValueError:
                    pass
                self.shown += 1
                self.shots.notify_all()
        elif isinstance(o := m.get("over"), dict):
            status = str(o.get("status"))
            return Outcome(status if status in ("done", "answer", "ask", "fail", "declined", "stopped", "unproven", "error") else "error", cut(str(o.get("say") or "Done"), 4000),
                           [cut(str(x), 400) for x in o.get("steps") or []][:200], int(o.get("ms") or 0), bool(o.get("used_model")))
        return None

    def _brain(self, slot: str) -> Any:
        return self.brains.planner() if slot == "planner" else self.brains.thinker(slot == "web")

    def _answer(self, m: dict, busy: dict[str, Any]) -> None:
        id_, line = m.get("id"), self.line
        end: dict[str, Any] = {}
        try:
            if m["call"] == "approve":
                end = dict(yes=self.approve(cut(str(m.get("question") or ""), 4000)) is True and not self.over.is_set())
            elif m["call"] in ("brain", "ask"):
                slot = str(m.get("slot"))
                b = busy[slot] = self._brain(slot)
                if m["call"] == "brain":
                    end = dict(name=str(b.name), room=int(b.room), sees=bool(b.sees), near=bool(b.near))
                else:
                    shot = base64.b64decode(str(m.get("picture") or "")) or None
                    end = dict(text=b.ask(str(m.get("text") or ""), shot, lambda t: line.send(id=id_, text=t)))
                    end["ended"] = bool(b.ended)
        except Down as e:
            end = dict(down=str(e))
        except Halt:
            end = dict(halt=True)
        except Exception as e:
            log.error("desk: %s", type(e).__name__)
            end = dict(down="The brain did not answer.")
        line.send(id=id_, end=end)


# ---- as the assistant sees it ----

class Second:
    """Runs on the loop of app.Assistant, but for the methods that say otherwise. There is one desk at a time, and what it made stays in the copy until the user has answered or TerpPilot ends."""

    def __init__(self, app: Any):
        self.app = app
        self.desk: Desk | None = None
        self.n: Any = None                                  # who asked for it, and waits for the end
        self.asks: list[tuple[str, Callable[[bool], None]]] = []        # questions from there. They wait until the user is free, and here
        self.asked = False                                  # was the user asked what to keep?
        self.looked = 0.0

    @property
    def busy(self) -> bool:
        return self.desk is not None and not self.desk.over.is_set()

    def state(self) -> dict | None:
        d = self.desk
        return d and dict(goal=d.goal, line=d.last, phase="working" if self.busy else "waiting", since=round(time.time() - (time.monotonic() - d.began)))

    # ---- what the user says to it ----

    def say(self, n: Any, text: str, status: str = "answer") -> None:
        a = self.app
        if a.busy or a.job:
            a.sub = cut(text, 160)
        else:
            a._tell(text, bad=status == "error")
        n.over(Outcome(status, text))

    def order(self, kind: str, job: str, n: Any) -> None:
        d = self.desk
        if kind == "do":
            return self.begin(job, n)
        if kind == "stop":
            self.app._stop() if self.app.job and self.app.job.desk else self.stop()         # with the question, if one is open
            return self.say(n, "The second desk is empty again. Nothing of it was kept" if d else "Nothing is on the second desk", "done")
        if not d:
            return self.say(n, "Nothing is on the second desk. Say “in the background” and then what I should do there")
        if kind == "show":
            self.app.parts.later(self.show, d, n)
        elif self.busy:
            m = int((time.monotonic() - d.began) / 60)
            since = "just began" if not m else f"has been at it for {m} minute{'s' * (m > 1)}"
            asks = " It has a question for you, which comes next." if self.asks else ""
            self.say(n, "It is still at work, so there is nothing to keep yet" if kind == "keep" else f"The second desk {since}: {cut(flat(d.goal), 100)}." + (f" Last: {d.last}." if d.last else "") + asks)
        else:
            self.asked = False                              # the question comes up again
            self.say(n, "It is done. One moment")

    def begin(self, job: str, n: Any) -> None:
        a = self.app
        if not job:
            return self.say(n, "What should I do on the second desk? Say it in one sentence, such as “in the background, write a letter to the landlord”", "ask")
        if self.busy:
            return self.say(n, f"The second desk is busy: {cut(flat(self.desk.goal), 100)}. It does one job at a time", "error")
        if self.desk:
            self.asked = False
            return self.say(n, "First tell me what to do with what the second desk made", "error")
        parts, sv = a.parts, a.parts.services
        if not sv:                                          # without it nobody knows what is private
            return self.say(n, parts.why("services") or "I am still starting. Ask me again in a moment", "error")
        private = json.dumps([dict(name=e.name, bundle=e.bundle) for e in sv.closed.all])
        from .services.store import FIELDS
        from .wiring import Brains
        settings = {k: a.settings.get(k) for k in FIELDS if a.settings.get(k) is not None}
        settings.update(agents=False, history=False, sounds=False, speaks=False, login=False, ready=True)
        brains = Brains(parts._brain, None if parts.fake else a.settings)
        n.shown = n.shown or f"In the background: {job}"
        self.n, self.asked, self.asks = n, False, []
        d = self.desk = Desk(job, settings, private, brains, lambda what, **more: a._do(self.hear, d, what, more), lambda q: self.approve(d, q))
        d.start()
        if not parts.tests:
            parts.later(brains.warm)
        text = "I do that on the second desk. Go on with your work"
        if a.busy or a.job:
            a.sub = text
        else:
            a._tell(text)

    def stop(self) -> bool:
        """Ends it, and throws away what it made. Gives whether there was anything."""
        d, self.desk = self.desk, None
        if not d:
            return False
        asks, self.asks = self.asks, []
        for _, reply in asks:
            reply(False)
        d.stop()
        self.app.parts.later(self._gone, d)
        self._over(Outcome("stopped", "Stopped"))
        return True

    @staticmethod
    def _gone(d: Desk) -> None:
        """On another thread."""
        d.over.wait(5)
        d.drop()

    def close(self) -> None:
        """TerpPilot ends. On any thread."""
        d, self.desk = self.desk, None
        if d:
            d.stop()
            self._gone(d)
        clean()

    def _over(self, o: Outcome) -> None:
        n, self.n = self.n, None
        if n:
            n.over(o)

    # ---- what comes from there ----

    def hear(self, d: Desk, what: str, more: dict) -> None:
        if d is not self.desk:
            return
        if what == "step" and self.n:
            self.n.tell("step", **more)
        elif what == "over":
            self.asks = []
            o, a = d.outcome, self.app
            if d.changes:                                   # tick() asks what to keep
                return
            self.desk = None
            said = f"The second desk is done. {o.say}" if o.status in ("done", "answer") else f"From the second desk: {o.say}"
            if self.n:
                a._remember(self.n, o, "", False)
            self._notify(said)
            a._announce(said.rstrip("."))
            self._over(o)

    def _notify(self, text: str) -> None:
        if self.app.unseen():
            self.app.parts.later(self.app.parts.notify, "The second desk", text)

    def approve(self, d: Desk, question: str) -> bool:
        """On a thread of the desk. A question from there is one like all others: only the user's yes counts, and none is a no."""
        got, said = threading.Event(), [False]

        def reply(yes: bool) -> None:
            said[0] = yes
            got.set()
        self.app._do(lambda: self.asks.append((question, reply)) if d is self.desk else reply(False))
        while not got.wait(.25):
            if d.stopped or d.over.is_set() or d.line is None or not d.line.open or self.app.over.is_set():
                return False
        return said[0]

    def tick(self) -> None:
        """Questions from there come up one at a time, when the user is not in the middle of something else."""
        a, d = self.app, self.desk
        if not d or not (self.asks or d.changes and not self.asked and d.over.is_set()):
            return
        now = time.monotonic()
        if a.job or a.busy or a.waiting or a.dictating or a.partial or a.begun or a._opening or a.locked or a._talks() or a.pushing or a.settling or now - self.looked < .5:
            return
        self.looked = now
        if a._nobody():
            return
        from .app import Next
        n, ran = Next("A question from the second desk", desk=True), []
        n.keep_talk = n.keep_history = False
        if self.asks:
            ask = self.asks.pop(0)
            text, do = ask[0], lambda p: self.question(*ask)
            again = lambda: self.asks.insert(0, ask)
        else:
            self.asked = True
            text = f"{self.result(d)} {should(d.changes)}"
            do, again = lambda p: self.keep(p, d, text), lambda: setattr(self, "asked", False)
        n.enter = lambda p: ran.append(1) or do(p)
        n.done = lambda o: None if ran else again()         # something came in between, and nobody was asked
        if self.n:
            self.n.tell("hold", question=text)
        a._begin(n)

    @staticmethod
    def result(d: Desk) -> str:
        o = d.outcome
        said = cut(flat(o.say), 300).rstrip()
        return f"The second desk is {'done' if o.status in ('done', 'answer') else 'not done with it'}. {said}{'' if said[-1:] in '.!?…' else '.'}"

    # ---- on the thread of a job ----

    def question(self, q: str, reply: Callable[[bool], None]) -> Outcome:
        yes = self.app.approve(f"On the second desk. {q}")
        if not yes and self.app.locked:                     # nobody was there to answer. It waits until they are back
            self.app._do(lambda: self.asks.insert(0, (q, reply)))
        else:
            reply(yes)
        return Outcome("done", "It goes on there" if yes else "Okay, I left that", aloud=False)

    def keep(self, p: Any, d: Desk, text: str) -> Outcome:
        from .app import STALE, sentence
        a, t = self.app, time.monotonic()
        yes = a.approve(text)
        if not yes and (a.locked or time.monotonic() - t > STALE - 2):
            if a.locked:
                self.asked = False
            return Outcome("done", "Nothing is kept yet. What the second desk made waits for you: say “keep what the second desk made”", aloud=False)
        lay = d.layer
        if d is not self.desk or lay is None:
            return Outcome("stopped", "Stopped")
        if not yes:
            o = Outcome("declined", "Thrown away. Your files are as they were")
        else:
            p.anew()
            try:
                kept = lay.keep(d.changes)
            except Trouble as e:
                return Outcome("error", sentence(e) + " The second desk still has it: say “keep what the second desk made” to try again")
            p.keep(kept.back)
            o = Outcome("done", " ".join(["Kept.", *map(sentence, kept.notes)]), undo=True)
        d.drop()
        a._do(self.finished, d, o)
        return o

    def finished(self, d: Desk, o: Outcome) -> None:
        if d is not self.desk:
            return
        self.desk = None
        whole = Outcome(d.outcome.status, f"{d.outcome.say.rstrip('. ')}. {o.say}", d.outcome.steps, d.outcome.ms, d.outcome.used_model)
        if self.n:
            self.app._remember(self.n, whole, "", False)
        self._over(whole)

    def show(self, d: Desk, n: Any) -> None:
        """On another thread. The picture opens in the user's own program for pictures."""
        from .app import sentence
        say = lambda text, status: self.app._do(self.say, n, text, status)
        try:
            shot = d.look()
            if not shot:
                return say("The second desk is still starting. Ask me again in a moment", "error")
            at = core.folder("cache") / "second desk.png"
            with open(os.open(at, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
                f.write(shot)
            self.app.parts.desktop.apps.picture(at)
            say("This is the second desk now" if self.busy else "This is how the second desk looked at the end", "done")
        except Trouble as e:
            say(sentence(e), "error")
        except Exception as e:
            log.error("desk.show: %s", type(e).__name__)
            say("I could not show the second desk", "error")


def clean() -> None:
    """What was kept for the way back is of no use after the program has ended, and neither is the copy of one that was killed."""
    for at in core.folder("cache").glob("before-*"):
        shutil.rmtree(at, ignore_errors=True)
    (core.folder("cache") / "second desk.png").unlink(missing_ok=True)
    layer.sweep()
