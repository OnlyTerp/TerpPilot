"""bench/: the adapters that Tide plays TerpPilot with, the scorecard, and the bridge for SkyBench and lab/bench.py.

    python lab/tide_bench_test.py -v

No window, no model, no internet. The other end is the real door for other programs (src/outside.py, src/callers.py and
src/terppilot.py) on a port of its own, with a data folder of its own, a pretend bar and pretend work behind it. What
needs TerpPilot's real bar is in lab/tide_bar_test.py.
"""
from here import LAB, ROOT, SCRATCH
import contextlib
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

TOP = Path(LAB).parent
KIT = TOP / "bench"
sys.path[:0] = [ROOT, LAB, str(KIT / "tide")]
import yaml
import callers
import meter
import outside
import parts
import scorecard

MAC, WINDOWS = KIT / "tide/mac", KIT / "tide/windows"
HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
GIT = next((p for at in (shutil.which("sh"), shutil.which("git")) if at for p in Path(at).parents if (p / "usr/bin/sh.exe").is_file()), None)
SH = str(GIT / "usr/bin/sh.exe") if GIT else shutil.which("sh")          # not the one in bin/, which puts Git's own programs before all others


def script(folder, name, *words, **env):
    """One of the adapter's shell scripts, as Tide runs it: with sh, in its folder."""
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("TIDE_", "TERPPILOT_"))}
    return subprocess.run([SH, f"./{name}", *words], cwd=folder, env=clean | env, capture_output=True, encoding="utf-8", stdin=subprocess.DEVNULL, creationflags=HIDE, timeout=60)


class Cards(unittest.TestCase):
    """What Tide and a shell read before anything runs."""
    # tide/direct/software.py SoftwareCard and product.py ProductCard, which refuse any other field
    FIELDS = {"name", "version", "source", "applications", "permissions", "models", "midway", "speech", "asks", "hand", "proxied", "settings"}

    def card(self, folder):
        card = yaml.safe_load((folder / "product.yaml").read_text("utf-8"))
        self.assertLessEqual(card.keys(), self.FIELDS)
        self.assertEqual(card["name"], "terppilot")
        self.assertIsInstance(card["version"], str)
        self.assertLessEqual(card["models"].keys(), {"codex", "openrouter", "openai"})
        self.assertIs(card["asks"], True)
        self.assertIs(card["settings"]["pictures"], True)
        self.assertNotIn("terra", json.dumps(card["models"]))
        return card

    def test_mac_card(self):
        card = self.card(MAC)
        self.assertEqual(card["version"], "0.2.1")
        self.assertIs(card["midway"], True)
        self.assertIs(card["speech"], True)
        self.assertIn("screen", card["permissions"], "pictures need Screen Recording")

    def test_windows_card(self):
        card = self.card(WINDOWS)
        self.assertEqual(card["version"], "0.5.4")
        self.assertEqual(card["models"]["codex"], parts.MODELS["chatgpt"][0], "not the model TerpPilot takes by itself")
        self.assertFalse({"speech", "hand"} & card.keys(), "Tide has neither on Windows")

    def test_the_installers_take_the_version_on_the_card(self):
        for folder in MAC, WINDOWS:
            pinned = re.search(r"^pinned=(\S+)$", (folder / "install.sh").read_text("utf-8"), re.M)[1]
            self.assertEqual(pinned, self.card(folder)["version"])

    def test_scripts_parse(self):
        for file in sorted(KIT.rglob("*.sh")):
            self.assertNotIn(b"\r", file.read_bytes(), f"{file}: sh takes a CR for a part of the word")
            r = subprocess.run([SH, "-n", file.as_posix()], capture_output=True, text=True, creationflags=HIDE)
            self.assertEqual(r.returncode, 0, r.stderr)
        broken = Path(tempfile.mkdtemp(dir=SCRATCH)) / "broken.sh"
        broken.write_text("if true; then\n", "utf-8")
        self.assertNotEqual(subprocess.run([SH, "-n", broken.as_posix()], capture_output=True, creationflags=HIDE).returncode, 0)

    @unittest.skipUnless(shutil.which("node"), "no Node.js here")
    def test_javascript_parses(self):
        for file in sorted(MAC.glob("*.js")):
            r = subprocess.run(["node", "--check", str(file)], capture_output=True, text=True, creationflags=HIDE)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_mac_settings(self):
        """What start.sh writes is JSON for either account, spoken or typed, and turns pictures on."""
        text = (MAC / "start.sh").read_text("utf-8")
        settings = [body for name, body in re.findall(r'cat >"\$logs/(\w+)\.json" <<END\n(.*?)\nEND', text, re.S) if name == "settings"]
        self.assertEqual(len(settings), 2)
        for body in settings:
            for voice in "", '"speechServer": {"enabled": true}, "language": "zh", ':
                got = json.loads(body.replace("$voice", voice).replace("$TIDE_MODEL", "some/model"))
                self.assertIs(got["pictures"], True)
                self.assertIs(got["ready"], True)
                self.assertIn("some/model", got.values())
                self.assertEqual("speechServer" in got, bool(voice))


class Installs(unittest.TestCase):
    """What is put on the machine is what was released, or nothing is."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="install-", dir=SCRATCH))
        tools = self.home / "tools"
        tools.mkdir()
        # A curl that brings something else than was released, and macOS's name for sha256sum
        (tools / "curl").write_bytes(b'#!/bin/sh\necho asked >>"$HOME/curl.log"\nwhile [ "$1" != -o ]; do shift; done\necho other >"$2"\n')
        (tools / "shasum").write_bytes(b'#!/bin/sh\nshift 2\nexec sha256sum "$@"\n')
        self.env = dict(HOME=self.home.as_posix(), PATH=f"{tools}{os.pathsep}{Path(SH).parent}{os.pathsep}{os.environ['PATH']}")

    def asked(self):
        return (self.home / "curl.log").exists()

    def test_another_version_needs_its_own_checksum(self):
        for folder, version, sum_ in (MAC, "TERPPILOT_MAC_VERSION", "TERPPILOT_MAC_DMG_SHA256"), (WINDOWS, "TERPPILOT_WIN_VERSION", "TERPPILOT_WIN_ZIP_SHA256"):
            for bad in "", "abc", "z" * 64, "0" * 63:
                r = script(folder, "install.sh", **self.env, **{version: "9.9.9", sum_: bad})
                self.assertEqual(r.returncode, 1, (folder.name, bad, r.stdout, r.stderr))
                self.assertIn(sum_, r.stderr)
                self.assertFalse(self.asked(), "it was fetched all the same")

    def test_what_is_not_the_release_is_not_installed(self):
        for folder in MAC, WINDOWS:
            (self.home / "curl.log").unlink(missing_ok=True)
            r = script(folder, "install.sh", **self.env)
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue(self.asked())
            self.assertIn("FAILED", r.stdout + r.stderr)
        self.assertFalse((self.home / "TerpPilot").exists())
        self.assertFalse((self.home / ".terppilot-tide.json").exists())

    def test_somebodys_own_terppilot_is_left_alone(self):
        mine = self.home / "TerpPilot/data/settings.json"
        mine.parent.mkdir(parents=True)
        mine.write_text('{"agents": false}', "utf-8")
        r = script(WINDOWS, "install.sh", **self.env)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.asked())
        # start.sh turns "Let other agents use this PC" on, and that is only for a machine that install.sh made
        for env in {}, {"TIDE_USER": "x"}:
            r = script(WINDOWS, "start.sh", **self.env, **env, TIDE_PYTHON=sys.executable, TIDE_ACCOUNT="codex", TIDE_MODEL="m")
            self.assertEqual(r.returncode, 1)
            self.assertIn("nothing was changed", r.stderr)
        self.assertEqual(mine.read_text("utf-8"), '{"agents": false}')
        self.assertEqual([p.name for p in mine.parent.iterdir()], ["settings.json"])


class Sentence(unittest.TestCase):
    def test_a_sentence_like_a_path_stays_as_it_is(self):
        folder = Path(tempfile.mkdtemp(prefix="run-", dir=SCRATCH))
        for name in "run.sh", "paths.sh":
            shutil.copy(WINDOWS / name, folder)
        (folder / "control.py").write_text("import json, os, sys\nprint(json.dumps([sys.argv[1:], os.environ['TIDE_INSTRUCTION'], os.environ['PYTHONUTF8'], os.environ['TERPPILOT_HOME']]))\nsys.exit(75)\n", "utf-8")
        env = dict(TIDE_PYTHON=Path(sys.executable).as_posix(), TIDE_INSTRUCTION="/tmp/caf\u00e9")
        r = script(folder, "run.sh", **env)
        words, sentence, utf8, home = json.loads(r.stdout)
        self.assertEqual((words, sentence, utf8, r.returncode), (["task"], "/tmp/caf\u00e9", "1", 75))
        self.assertRegex(home, r"^[A-Za-z]:/.*/TerpPilot$")
        # Without that line Git's bash makes a path of Windows of it
        (folder / "paths.sh").write_bytes(re.sub(rb"(?m)^export MSYS2_ENV_CONV_EXCL.*$", b"", (folder / "paths.sh").read_bytes()))
        self.assertNotEqual(json.loads(script(folder, "run.sh", **env).stdout)[1], "/tmp/caf\u00e9")


# ---- TerpPilot's door, with a pretend bar and pretend work behind it -----------------------------------------------

BAR = r"""param([string]$what)
$r = [Net.HttpWebRequest]::Create("http://127.0.0.1:$env:FAKE_PORT/bar/$what"); $r.Proxy = $null; $r.Method = 'POST'
$b = [Text.Encoding]::UTF8.GetBytes("$env:TERPPILOT_CARD"); $s = $r.GetRequestStream(); $s.Write($b, 0, $b.Length); $s.Close()
$got = (New-Object IO.StreamReader $r.GetResponse().GetResponseStream()).ReadToEnd()
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
if (-not $got) { exit 3 }
if ($what -eq 'card') { $got }
"""


class App:
    """The real Outside, so what goes over the line and who may do what are TerpPilot's own. Only the bar, on which a
    question is answered, and the work itself are pretended."""

    def __init__(self, data):
        self.data, self.card, self.answer, self.presses, self.done, self.ran = data, None, None, [], [], []
        self.quick, self.broken, self.wait, self.own = 0, 0, threading.Event(), False
        o = self.o = outside.Outside.__new__(outside.Outside)
        o.s = SimpleNamespace(approve=self.asks, data=data, terppilot=None, pending=None, answered=0.0, log=lambda *a, **k: None)
        o.seen, o.known, o.line, o.turns, o.now, o.here, o.nos, o.cancelled = {}, {}, [], {}, None, set(), {}, {}
        o.lock = threading.Condition()
        app = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                if self.path.startswith("/bar/"):
                    return self.reply(200, app.bar(self.path[5:], body.decode()))
                if app.broken:
                    return self.reply(app.broken, b"")
                if not outside.fits(self.headers.get("Authorization", ""), app.data):
                    return self.reply(401, b"")
                caller = callers.behind(self.client_address[1], app.port)
                self.reply(200, json.dumps(o.ask(json.loads(body), caller)).encode())

            def reply(self, code, body):
                with contextlib.suppress(ConnectionError):
                    self.send_response(code)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.port = self.server.server_port
        (data / "port").write_text(str(self.port), "utf-8")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        threading.Thread(target=self.work, daemon=True).start()

    def asks(self, what, chosen, who=""):
        """The card, until somebody presses a button of it or the job is stopped. ui/capsule.html writes the name first."""
        if self.own:                    # a question of TerpPilot's own is on the bar, and this one waits behind it
            self.own = False
            self.asks("Start with Windows", "")
        self.answer = None
        self.card = dict(line=(f"{who}: " if who else "") + what + "?", item=chosen, sub="To ada@practice.test" if chosen else "")
        while self.answer is None and not self.o.now.halted:
            time.sleep(.02)
        self.card = None
        return self.answer is True

    def bar(self, what, card):
        now = self.card
        if what == "card":
            return json.dumps(now).encode() if now else b""
        self.presses.append((what, json.loads(card)["line"]))
        if now != json.loads(card):
            return b""
        if what == "yes" and self.quick:           # "That was quick. Read it first": the same card stays
            self.quick -= 1
        else:
            self.answer = what == "yes"
        return b"pressed"

    def work(self):
        o = self.o
        while True:
            with o.lock:
                while not o.line:
                    o.lock.wait()
                job = o.now = o.line.pop(0)
            no = o.let_in(job)
            if not no:
                job.state = "running"
                no = getattr(self, "does_" + (job.verb if job.verb != "task" else re.sub(r"\W+", "_", job.text.split(":")[0]).lower()))(job)
            job.put(no)
            o.now = None

    def does_look(self, job): return dict(status="fail", say="no window is open in front")
    def does_write_a_note(self, job):
        self.ran.append((job.text, job.me))
        job.step(dict(do="type"), True, "Note")
        return dict(status="done", ran=1, say="Wrote it.")
    def does_give_up(self, job): return dict(status="fail", ran=0, say="There is no such button.")
    def does_which(self, job): return dict(status="ask", ran=0, say="Which Kim?")
    def does_unsure(self, job): return dict(status="unverified", ran=1, say="I pressed Save, and saw nothing change.")

    def does_send_it(self, job, what="Send this to Ada", item='Hi "Ada" * ? \\ $HOME `x`'):
        if not self.o.approve(job, what, item):
            return dict(status="stopped" if job.halted else "declined", ran=0, say="You said no.")
        self.done.append(item)
        return dict(status="done", ran=1, say="Sent.")

    def does_send_two(self, job):
        return [self.does_send_it(job) for _ in range(2)][-1]

    def does_after_yours(self, job):
        self.own = True
        return self.does_send_it(job)

    def does_wait(self, job):
        self.wait.set()
        while not job.halted:
            time.sleep(.02)
        return dict(status="stopped", say="Stopped.")

    def quit(self):
        self.server.shutdown()
        self.server.server_close()


outside.native.locked = lambda: False            # whoever runs this may have locked the PC


class Door(unittest.TestCase):
    def setUp(self):
        self.top = Path(tempfile.mkdtemp(prefix="tide-", dir=SCRATCH))
        shutil.copytree(KIT, self.top / "bench", ignore=shutil.ignore_patterns("__pycache__"))
        self.kit = self.top / "bench/tide/windows"
        (self.kit / "bar.ps1").write_text(BAR, "utf-8")
        self.data, self.logs = self.top / "data", self.top / "logs"
        self.data.mkdir()
        self.logs.mkdir()
        outside.key(self.data, True)
        self.app = App(self.data)
        self.addCleanup(self.app.quit)
        self.user = self.top / "user"
        self.user_is("yes")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("TIDE_", "TERPPILOT_"))} | dict(
            TERPPILOT_HOME=str(TOP), TERPPILOT_DATA=str(self.data), TERPPILOT_LOGS=str(self.logs), FAKE_PORT=str(self.app.port), PYTHONUTF8="1",
            TIDE_ACCOUNT="openrouter", TIDE_MODEL="maker/model", TIDE_USER=self.user.as_posix(), TIDE_DURATION_S="60", PATH=f"{Path(SH).parent}{os.pathsep}{os.environ['PATH']}")

    def user_is(self, answer, code=0):
        """Tide's command, as tide/direct/asking.py makes it: "$TIDE_USER" asks QUESTION [SECONDS AGO]."""
        self.user.write_bytes(f'[ "$1" = asks ] && [ -n "$2" ] || exit 2\nprintf "%s\\0%s\\0" "$2" "$3" >>"{(self.top / "asked").as_posix()}"\necho "{answer}"\nexit {code}\n'.encode())

    def asked(self):
        """The questions that got to Tide's user, but for the one whether this program may come in."""
        kept = self.top / "asked"
        said = kept.read_bytes().decode().split("\0")[:-1] if kept.exists() else []
        for ago in said[1::2]:
            self.assertGreaterEqual(float(ago), 0)
        return [q for q in said[::2] if not q.startswith(outside.LET)]

    def control(self, what, *words, **env):
        return subprocess.run([sys.executable, "control.py", what, *words], cwd=self.kit, env=self.env | env, capture_output=True, encoding="utf-8", creationflags=HIDE, timeout=90)

    def task(self, sentence, **env):
        r = self.control("task", TIDE_INSTRUCTION=sentence, **env)
        kept = self.logs / "tasks.jsonl"
        return r, json.loads(kept.read_text("utf-8").splitlines()[-1]) if kept.exists() else None

    def test_a_task(self):
        r = self.control("ready")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ready"), r.stderr)
        self.assertEqual(self.app.presses, [("yes", f"control.py: {outside.LET}?")], "it was let in by its button, once")
        r, note = self.task("Write a note: caf\u00e9 \u65e5\u672c \U0001f600")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.app.ran[0][0], "Write a note: caf\u00e9 \u65e5\u672c \U0001f600")
        self.assertEqual((note["status"], note["say"], note["steps"], note["asked"]), ("done", "Wrote it.", 1, []))
        self.assertEqual(len(self.app.presses), 1, "a known program was asked about again")

    def test_not_let_in(self):
        self.user_is("no")
        r = self.control("ready")
        self.assertEqual(r.returncode, 1)
        self.assertIn("has not let this program in", r.stdout)
        self.assertFalse((self.data / "callers.json").exists())

    def let_in(self):
        self.assertEqual(self.control("ready").returncode, 0)

    def test_yes(self):
        self.let_in()
        r, note = self.task("Send it")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.asked(), ['Send this to Ada?\nTo ada@practice.test\nHi "Ada" * ? \\ $HOME `x`'], "the question is not there word for word")
        self.assertEqual(len(self.app.done), 1)
        self.assertEqual([a["answer"] for a in note["asked"]], ["yes"])

    def test_no_stays_no(self):
        self.let_in()
        for answer, code in ("no", 0), ("", 0), ("yes", 1), ("yes please", 0):
            with self.subTest(answer=answer, code=code):
                self.user_is(answer, code)
                r, note = self.task("Send it")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual((note["status"], note["asked"][0]["answer"]), ("declined", "no"))
                self.assertEqual(self.app.done, [], "it was sent without a yes")
                self.assertEqual(self.app.presses[-1][0], "no")

    def test_each_question_is_asked(self):
        """The same words again are another question. The same card again, because the yes came too soon, is none."""
        self.let_in()
        self.app.quick = 2
        self.task("Send two")
        self.assertEqual(len(self.asked()), 2)
        self.assertEqual(len(self.app.done), 2)
        self.assertEqual(len(self.app.presses), 1 + 2 + 2)

    def test_somebody_elses_question_is_not_answered(self):
        self.let_in()
        before = len(self.app.presses)
        r, note = self.task("After yours", TIDE_DURATION_S="6")
        self.assertEqual(note["status"], "stopped")
        self.assertEqual((self.asked(), self.app.presses[before:], self.app.done), ([], [], []))

    def test_not_delivered(self):
        """75: the sentence did not get there. TerpPilot did nothing, and is not to blame."""
        self.let_in()
        def busy():
            self.busy, self.app.o.ask = self.app.o.ask, lambda d, caller: dict(status="busy", say="Too much is waiting already. Try again later.")
        for name, breaks, mends in (("the key is wrong", lambda: setattr(self.app, "broken", 401), lambda: setattr(self.app, "broken", 0)),
                                    ("the switch is off", lambda: setattr(self.app, "broken", 403), lambda: setattr(self.app, "broken", 0)),
                                    ("it breaks", lambda: setattr(self.app, "broken", 500), lambda: setattr(self.app, "broken", 0)),
                                    ("it takes nothing", busy, lambda: setattr(self.app.o, "ask", self.busy))):
            with self.subTest(name):
                breaks()
                r, note = self.task("Write a note", TIDE_DURATION_S="2")
                mends()
                self.assertEqual((r.returncode, note["status"]), (75, "not delivered"), r.stderr)
                self.assertTrue(r.stdout.strip(), "its last line says what happened")
                self.assertEqual(self.app.ran, [])
        self.assertEqual(self.task("Write a note")[0].returncode, 0)

    def test_an_answer_that_does_not_get_through(self):
        """The bar cannot be read. Nothing is sent, and the task does not go on by itself."""
        self.let_in()
        text = (self.kit / "control.py").read_text("utf-8")
        (self.kit / "control.py").write_text(text.replace("CARD_S, LOST_S, SAVE_S = 240, 60, 10, 35", "CARD_S, LOST_S, SAVE_S = 240, 2, 10, 35"), "utf-8")
        self.app.o.here.clear()
        (self.kit / "bar.ps1").write_text("param([string]$what)\nexit 3\n", "utf-8")
        self.app.o.known_to_him = lambda caller: True
        r, note = self.task("Send it")
        self.assertEqual((r.returncode, note["status"]), (75, "not delivered"), r.stderr)
        self.assertEqual((self.app.done, self.asked()), ([], []))

    def test_terppilot_has_quit(self):
        """That is TerpPilot's own failure, and must not be taken for a broken machine."""
        self.let_in()
        threading.Thread(target=lambda: (self.app.wait.wait(30), self.app.quit()), daemon=True).start()
        r, note = self.task("Wait")
        self.assertEqual((r.returncode, note["status"]), (1, "quit"), r.stderr)
        r, note = self.task("Write a note")
        self.assertEqual((r.returncode, note["status"]), (1, "quit"), r.stderr)

    def test_its_time_is_up(self):
        self.let_in()
        r, note = self.task("Wait", TIDE_DURATION_S="2")
        self.assertEqual((r.returncode, note["status"]), (0, "stopped"))
        end = time.time() + 5
        while self.app.o.now and time.time() < end:
            time.sleep(.05)
        self.assertIsNone(self.app.o.now, "TerpPilot still works on it")

    def test_settings(self):
        machine = self.top / "machine.json"
        version = (TOP / "VERSION").read_text("utf-8").strip()
        (self.data / "settings.json").write_text('{"keep": 7, "agents": false}', "utf-8")
        for account, model, use in ("codex", "gpt-6.2-sol", "chatgpt"), ("openrouter", 'maker/"odd"', "api"):
            machine.write_text(json.dumps(dict(version=version, commit="a" * 40)), "utf-8")
            r = self.control("prepare", str(machine), TIDE_ACCOUNT=account, TIDE_MODEL=model, OPENROUTER_API_KEY="the-key-itself")
            self.assertEqual(r.returncode, 0, r.stderr)
            setup = parts.read(self.data / "setup.toml")
            self.assertEqual((setup["brain"]["use"], setup["brain"]["model"], setup["brain"]["sees"], setup["voice"]["use"]), (use, model, True, "none"))
            settings = json.loads((self.data / "settings.json").read_text("utf-8"))
            self.assertEqual(settings, dict(keep=7, agents=True, language="en", news=False))
            self.assertTrue(outside.fits(f"Bearer {(self.data / 'agents.key').read_text('utf-8')}", self.data))
            about = json.loads((self.logs / "about.json").read_text("utf-8"))
            self.assertEqual(about, dict(product="terppilot", platform="windows", version=version, commit="a" * 40, account=account, model=model, pictures=True))
            for file in [*self.data.iterdir(), *self.logs.iterdir()]:
                self.assertNotIn("the-key-itself", file.read_text("utf-8"), file)
                self.assertFalse(file.parent == self.logs and (self.data / "agents.key").read_text("utf-8") in file.read_text("utf-8"), "the key goes out with the trial")
        # A commit of another version is nobody's: it is not known then
        machine.write_text(json.dumps(dict(version="0.0.1", commit="a" * 40)), "utf-8")
        self.control("prepare", str(machine))
        self.assertEqual(json.loads((self.logs / "about.json").read_text("utf-8"))["commit"], "unknown")

    def test_usage(self):
        """From the file that src/meter.py writes, and only what came since the start."""
        book = meter.Book()
        book.open(self.data)
        def asked(by, *tokens):
            book.spent(book.turn(by), *tokens)
            book.save()
        asked("openrouter.ai", 5000, 0, 100)
        machine = self.top / "machine.json"
        machine.write_text('{"version": "0", "commit": "unknown"}', "utf-8")
        self.assertEqual(self.control("prepare", str(machine)).returncode, 0)
        self.assertEqual(self.control("usage").stdout, "", "nothing was asked yet, and that is not 0")
        self.let_in()
        self.task("Write a note")
        asked("openrouter.ai", 900, 0, 40)
        asked("openrouter.ai", 1000, 300, 2)
        asked("Silent service", 0, 0, 0)
        r = self.control("usage")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([json.loads(x) for x in r.stdout.splitlines()], [
            dict(model="maker/model", service="openrouter.ai", questions=2, input_tokens=1900, output_tokens=42, cached_input_tokens=300),
            dict(model="maker/model", service="Silent service", questions=1)])          # it did not say, so there is no count
        self.assertTrue((self.logs / "usage.json").is_file())


class Bridge(Door):
    """The same door, through bench/skybench/bridge.py."""
    test_a_task = test_not_let_in = test_yes = test_no_stays_no = test_each_question_is_asked = test_somebody_elses_question_is_not_answered = None
    test_not_delivered = test_an_answer_that_does_not_get_through = test_terppilot_has_quit = test_its_time_is_up = test_settings = test_usage = None

    def setUp(self):
        super().setUp()
        self.app.o.known_to_him = lambda caller: True           # the person at the PC let it in earlier
        self.line = [sys.executable, str(self.top / "bench/skybench/bridge.py")]

    @contextlib.contextmanager
    def runner(self, *more):
        """lab/bench.py's own end of the line."""
        import bench
        old = dict(os.environ)
        os.environ.update(self.env)
        try:
            who = bench.Command("TerpPilot", [*self.line, *more])
        finally:
            os.environ.clear()
            os.environ.update(old)
        try:
            yield who
        finally:
            who.close()
            who.p.stdout.close()

    def say(self, who, goal, answer=None, new=True, limit=60):
        asked = []
        who.new = new
        got = who.run(goal, SimpleNamespace(windows=[]), lambda what: asked.append(what) or answer, limit)
        return got, asked

    def test_round_trips(self):
        with self.runner() as who:
            self.assertEqual(self.say(who, "Write a note: \u00e9"), (dict(end="done", say="Wrote it."), []))
            self.assertEqual(self.say(who, "Which")[0], dict(end="ask", say="Which Kim?"))
            self.assertEqual(self.say(who, "Give up")[0]["end"], "fail")
            self.assertEqual(self.say(who, "Unsure")[0]["end"], "fail", "what TerpPilot could not see done is not done")
            self.say(who, "Write a note", new=False)
            self.say(who, "Write a note", new=True)
        first, same, other = [me for _, me in self.app.ran]
        self.assertNotEqual(first, other, "a new task gets a planner that knows nothing of the last")
        self.assertNotIn(same, (first, other))              # three tasks came between it and the first

    def test_the_next_sentence_goes_to_the_same_planner(self):
        with self.runner() as who:
            self.say(who, "Write a note")
            self.say(who, "Write a note", new=False)
        first, second = [me for _, me in self.app.ran]
        self.assertEqual(first, second)

    def test_no(self):
        for more in (), ("--press-yes",):
            with self.subTest(more), self.runner(*more) as who:
                got, asked = self.say(who, "Send it", False)
                self.assertEqual((got["end"], asked, self.app.done), ("fail", ["Send this to Ada"], []))
                self.assertEqual(self.app.presses[-1][0], "no")

    def test_only_true_is_a_yes(self):
        for answer in "yes", 1, None:
            with self.subTest(answer), self.runner("--press-yes") as who:
                self.say(who, "Send it", answer)
                self.assertEqual(self.app.done, [])

    def test_a_yes_is_pressed_only_when_that_was_asked_for(self):
        with self.runner("--press-yes") as who:
            got, asked = self.say(who, "Send it", True)
        self.assertEqual((got["end"], len(asked), len(self.app.done)), ("done", 1, 1))
        self.app.done.clear()
        self.app.presses.clear()
        with self.runner() as who:
            got, asked = self.say(who, "Send it", True, limit=7)
        self.assertEqual((got["end"], len(asked), self.app.presses, self.app.done), ("fail", 1, [], []))

    def test_a_no_that_cannot_be_pressed_stops_the_task(self):
        (self.kit / "bar.ps1").write_text("param([string]$what)\nexit 3\n", "utf-8")
        with self.runner() as who:
            got, _ = self.say(who, "Send it", False)
        self.assertEqual((got["end"], self.app.done), ("fail", []))
        self.assertIn("stopped", got["say"])

    def test_a_runner_that_goes_away_says_no(self):
        p = subprocess.run([*self.line, "--press-yes"], input='what is this\n[1]\n{"goal": 5}\n{"goal": "Send it", "new": true}\n', env=self.env, capture_output=True, encoding="utf-8", creationflags=HIDE, timeout=60)
        said = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual([list(x)[0] for x in said], ["may", "end"], p.stderr)
        self.assertEqual((said[1]["end"], self.app.done), ("fail", []))

    def test_skybench_starts_it(self):
        """skybench.py run --cmd: the words are split as a shell does, and {prompt} becomes one of them."""
        log = self.top / "bridge.jsonl"
        def run(prompt):
            line = shlex.split(f'"{Path(sys.executable).as_posix()}" "{Path(self.line[1]).as_posix()}" run {{prompt}} --log "{log.as_posix()}"')
            return subprocess.run([prompt if x == "{prompt}" else x for x in line], env=self.env, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", creationflags=HIDE, timeout=60)
        r = run("Write a note: read the CV, then fill in the form")
        self.assertEqual((r.returncode, json.loads(r.stdout)["end"]), (0, "done"), r.stderr)
        self.assertEqual(self.app.ran[0][0], "Write a note: read the CV, then fill in the form")
        self.assertEqual(run("Give up").returncode, 1, "SkyBench takes 0 for an agent that is still at it, or done")
        self.assertEqual([json.loads(x)["status"] for x in log.read_text("utf-8").splitlines()], ["done", "fail"])
        # A yes is the person's own here: nothing is pressed for them
        p = subprocess.Popen([*self.line, "run", "Send it"], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=HIDE)
        end = time.time() + 20
        while not self.app.card and time.time() < end:
            time.sleep(.05)
        time.sleep(1.5)
        self.assertEqual((self.app.presses, self.app.done), ([], []))
        self.app.answer = True
        self.assertEqual(json.loads(p.communicate(timeout=20)[0])["end"], "done")
        self.assertNotEqual(subprocess.run([*self.line, "run", "Send it", "--press-yes"], env=self.env, capture_output=True, creationflags=HIDE).returncode, 0)


# ---- the scorecard ---------------------------------------------------------------------------------------------------

ABOUT = dict(product="terppilot", platform="windows", version="0.5.4", commit="8" * 40, account="codex", model="gpt-6.2-sol", pictures=True)


class Scores(unittest.TestCase):
    def setUp(self):
        self.top = Path(tempfile.mkdtemp(prefix="score-", dir=SCRATCH))
        self.raw, self.card = self.top / "raw.jsonl", self.top / "card.json"

    def package(self):
        """An unpacked package of `tide pack`: two tasks, three times each. tea passes always, music twice. The third
        time TerpPilot says that it paused the music, and it did not."""
        folder = self.top / "package"
        for run in 1, 2, 3:
            for task in "tea", "music":
                missed = task == "music" and run == 3
                at = folder / f"runs/{run}/{task}"
                kept = at / "agent_output/terppilot"
                kept.mkdir(parents=True)
                (kept / "about.json").write_text(json.dumps(ABOUT), "utf-8")
                steps = [dict(id="a", text="Open it", result="done"), dict(id="b", text="Pause it", result="missed" if missed else "done"), dict(id="c", text="Skip it", result="not_counted")]
                (kept / "tasks.jsonl").write_text("".join(json.dumps(dict(goal=s["text"], status="done")) + "\n" for s in steps[:2]), "utf-8")
                one = dict(id=f"{task}-{run}", agent=dict(name="terppilot", version="0.5.4", models=[dict(model="gpt-6.2-sol")]), setup=dict(bench="realtime-bench-desktop@1.5", bench_tasks=["music", "tea"]),
                           duration_s=10.0 * run, passed=not missed, steps=steps)
                if task == "tea":
                    one["time_per_step_s"] = float(run)
                    (at / "usage.jsonl").write_text(json.dumps(dict(model="m", input_tokens=100, output_tokens=10)) + "\n" + json.dumps(dict(model="m", input_tokens=50, output_tokens=5)) + "\n", "utf-8")
                (at / "episode.json").write_text(json.dumps(one), "utf-8")
        return folder

    def change(self, file, **fields):
        file.write_text(json.dumps(json.loads(file.read_text("utf-8")) | fields), "utf-8")

    def run_it(self, *words):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = scorecard.main([str(w) for w in words])
        return code, out.getvalue(), err.getvalue()

    def refused(self, words, why):
        code, _, err = self.run_it(*words)
        self.assertEqual(code, 1, words)
        self.assertIn(why, err)

    def made(self):
        code, out, err = self.run_it("collect", "tide", self.package(), "--out", self.raw)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.run_it("score", self.raw, "--out", self.card)[0], 0)
        return json.loads(self.card.read_text("utf-8"))

    def test_scores(self):
        card = self.made()
        self.assertEqual((card["episodes"], card["passed"], card["pass@1"], card["pass^3"]), (6, 5, .8333, .5))
        self.assertEqual(card["false_done"], dict(episodes=1, rate=.1667, known_of=6))
        self.assertEqual(card["s_per_step"], dict(median=2.0, p95=3.0, known_of=3))
        self.assertEqual(card["s_per_task"], dict(median=20.0, p95=30.0, known_of=6))
        self.assertEqual(card["tokens"], dict(input=450, output=45, total=495, known_of=3))
        self.assertEqual(card["cost_usd"], dict(total=None, known_of=0), "what nobody knows is not 0")
        for name in ABOUT:
            self.assertEqual(card[name], ABOUT[name])
        again = self.top / "again.jsonl"
        shutil.rmtree(self.top / "package")
        self.run_it("collect", "tide", self.package(), "--out", again)
        self.assertEqual(again.read_bytes(), self.raw.read_bytes(), "the same episodes make another record")

    def test_a_false_done_is_not_a_failure_that_was_told(self):
        """Two that did not pass: one was called done, and one TerpPilot gave up."""
        folder = self.package()
        at = folder / "runs/1/music"
        steps = json.loads((at / "episode.json").read_text("utf-8"))["steps"]
        steps[1]["result"] = "missed"
        self.change(at / "episode.json", passed=False, steps=steps)
        (at / "agent_output/terppilot/tasks.jsonl").write_text('{"goal": "Open it", "status": "done"}\n{"goal": "Pause it", "status": "fail"}\n', "utf-8")
        self.assertEqual(self.run_it("collect", "tide", folder, "--out", self.raw)[0], 0)
        card = scorecard.score(*scorecard.read(self.raw))
        self.assertEqual((card["passed"], card["false_done"]["episodes"]), (4, 1))

    def test_verify(self):
        card = self.made()
        self.assertEqual(self.run_it("verify", self.raw, self.card)[0], 0)
        self.assertEqual(self.run_it("verify", self.raw, self.card, "--sha256", card["raw_sha256"])[0], 0)
        self.assertEqual(card["raw_sha256"], hashlib.sha256(b"".join(self.raw.read_bytes().splitlines(keepends=True)[:-1])).hexdigest())
        for name, value in (("pass@1", 1.0), ("passed", 6), ("model", "another"), ("raw_sha256", "0" * 64), ("false_done", dict(episodes=0, rate=0, known_of=6))):
            self.card.write_text(json.dumps(card | {name: value}), "utf-8")
            self.refused(["verify", self.raw, self.card], name)
        self.card.write_text(json.dumps({k: v for k, v in card.items() if k != "broke"}), "utf-8")
        self.refused(["verify", self.raw, self.card], "broke")

    def test_a_changed_record(self):
        card = self.made()
        whole = self.raw.read_bytes()
        self.raw.write_bytes(whole.replace(b'"passed":false', b'"passed":true'))
        self.assertNotEqual(self.raw.read_bytes(), whole)
        self.refused(["score", self.raw], "changed after its digest")
        # With a new digest under it only the digest that was published tells
        rows = [json.loads(x) for x in whole.splitlines()][:-1]
        rows[0]["model"] = "a better one"
        scorecard.write(self.raw, rows[0], rows[1:])
        self.assertEqual(self.run_it("score", self.raw, "--out", self.card)[0], 0)
        self.assertEqual(self.run_it("verify", self.raw, self.card)[0], 0)
        self.refused(["verify", self.raw, self.card, "--sha256", card["raw_sha256"]], "another record")

    def test_episodes_that_are_missing(self):
        folder = self.package()
        shutil.rmtree(folder / "runs/2/music")
        self.refused(["collect", "tide", folder, "--out", self.raw], "music run 2")
        self.assertFalse(self.raw.exists(), "a record that cannot be scored was written")
        shutil.rmtree(folder / "runs/3")
        self.refused(["collect", "tide", folder, "--out", self.raw], "missing")         # two runs are not enough either
        # A task that was never played, which only the bench's own list tells
        folder = self.top / "package"
        shutil.rmtree(folder)
        for run in 1, 2, 3:
            shutil.rmtree(self.package() / f"runs/{run}/music") if run == 1 else shutil.rmtree(folder / f"runs/{run}/music")
        self.refused(["collect", "tide", folder, "--out", self.raw], "music run 1")

    def sealed(self, rows):
        body = b"".join(map(scorecard.line, rows))
        self.raw.write_bytes(body + scorecard.line(dict(kind="seal", sha256=hashlib.sha256(body).hexdigest())))

    def test_records_that_make_no_sense(self):
        """Each has the right digest under it, so what is said here is not found by that."""
        self.made()
        whole = self.raw.read_bytes()
        rows = [json.loads(x) for x in whole.splitlines()][:-1]
        def one(n, **f): return [r | f if i == n else r for i, r in enumerate(rows)]
        for rows_, why in ((rows[:-1], "missing"), (rows + [rows[-1]], "twice"), (rows[:-1] + [rows[-1] | dict(run=4)], "not one of those"), (one(1, passed="yes"), "passed"), (one(1, seconds=-1), "seconds"),
                           (one(1, passed=1), "passed"), (one(1, error="the machine stopped"), "broke and passed"), (one(1, id=rows[2]["id"]), "twice"), (one(1, more=1), "fields"), (one(0, tasks=[]), "which tasks"),
                           ([rows[0], {k: v for k, v in rows[1].items() if k != "claims"}, *rows[2:]], "fields"), (one(1, passed=True, claims=[dict(said_done=True, done=False)]), "was not done"), (one(0, pictures=None), "pictures")):
            self.sealed(rows_)
            self.refused(["score", self.raw], why)
        self.sealed(rows)
        self.assertEqual(self.run_it("score", self.raw)[0], 0, "the lines as they were have to do")
        for bytes_, why in ((whole[:-20], "cut off"), (b"".join(whole.splitlines(keepends=True)[:-1]), "seal"), (b"", "cut off"), (whole.replace(b'"seconds":10.0', b'"seconds":NaN', 1), "no JSON"), (b"{" + whole, "no JSON")):
            self.raw.write_bytes(bytes_)
            self.refused(["score", self.raw], why)

    def test_what_was_tested_has_to_agree(self):
        folder = self.package()
        self.change(folder / "runs/1/tea/agent_output/terppilot/about.json", model="another")
        self.refused(["collect", "tide", folder, "--out", self.raw], "Tide tested")
        self.change(folder / "runs/1/tea/agent_output/terppilot/about.json", model="gpt-6.2-sol", pictures=False)
        self.refused(["collect", "tide", folder, "--out", self.raw], "not the same")
        self.change(folder / "runs/1/tea/agent_output/terppilot/about.json", pictures=True)
        for file in folder.glob("runs/*/*/agent_output/terppilot/about.json"):
            self.change(file, commit="v0.5.4")
        self.refused(["collect", "tide", folder, "--out", self.raw], "no commit")

    def test_a_call_that_did_not_say(self):
        folder = self.package()
        with open(folder / "runs/1/tea/usage.jsonl", "a", encoding="utf-8") as file:
            file.write('{"model": "m"}\n')
        self.run_it("collect", "tide", folder, "--out", self.raw)
        self.assertEqual(scorecard.score(*scorecard.read(self.raw))["tokens"]["known_of"], 2)

    def sky(self):
        about = self.top / "about.json"
        about.write_text(json.dumps(ABOUT), "utf-8")
        files = []
        for i, seed in enumerate((2, 4, 5)):
            right = seed != 5
            files.append(self.top / f"{seed}.json")
            files[-1].write_text(json.dumps(dict(challenge="job-application", seed=seed, agent="terppilot", agent_version="0.5.4", model="gpt-6.2-sol", date=f"2026-12-31T10:0{i}:00Z", outcome="submitted", seconds=20.0 + i,
                                                 checks=dict(city=True, referral_code=right), passed=right, cost=dict(usd=.25) if seed == 2 else None)), "utf-8")
        log = self.top / "log.jsonl"
        log.write_text("".join(json.dumps(dict(goal="g", status="done")) + "\n" for _ in files), "utf-8")
        return files, about, log

    def test_skybench(self):
        files, about, log = self.sky()
        words = ["collect", "skybench", *files, "--about", about, "--out", self.raw]
        self.assertEqual(self.run_it(*words, "--log", log)[0], 0)
        card = scorecard.score(*scorecard.read(self.raw))
        self.assertEqual((card["pass@1"], card["pass^3"], card["false_done"]["episodes"], card["cost_usd"]), (.6667, None, 1, dict(total=.25, known_of=1)))
        self.assertEqual(self.run_it(*words)[0], 0)
        self.assertEqual(scorecard.score(*scorecard.read(self.raw))["false_done"], dict(episodes=None, rate=None, known_of=0))
        self.refused(["collect", "skybench", *files[:2], "--about", about, "--out", self.raw], "job-application-5")
        self.change(files[2], passed=True)
        self.refused(words, "whether it passed")


if __name__ == "__main__":
    unittest.main()
