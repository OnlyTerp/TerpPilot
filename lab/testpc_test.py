"""Nothing here may open a window or press a key on a PC that somebody works at.

    python lab/testpc_test.py

What would open one is only announced, never started, so this runs everywhere."""
import os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB.parent / "src")]
import testpc

# In the child: a program is only named, as Python does it, and then it is over. So nothing opens, also if the guard should be broken.
CHILD = """import runpy, subprocess, sys
class Named:
    def __init__(self, args, *a, executable=None, **k):
        sys.audit("subprocess.Popen", executable or (args if isinstance(args, str) else args[0]), args, None, None)
        print("STARTED", args, flush=True); import os; os._exit(99)
subprocess.Popen = Named
sys.path.insert(0, {lab!r}); sys.argv = {argv!r}
runpy.run_path(sys.argv[0], run_name="__main__")"""
USUAL = "here", "aside", "desk", "lab_chrome", "lab_firefox"           # whoever has one of these goes through the guard
OWN = re.compile(r"\bCreateWindowEx[AW]\(|\btk(?:inter)?\.Tk\(|\bTk\(\)|\bkeybd_event\(|\bmouse_event\(")          # a window or a key of its own, which no other program is started for


def run(*argv, **env):
    """A script of the lab on a PC without any mark, or with this one."""
    with tempfile.TemporaryDirectory() as empty:
        clean = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "TERPPILOT_LAB_DESKTOP", "TERPPILOT_HERE")}
        p = subprocess.run([sys.executable, "-c", CHILD.format(lab=str(LAB), argv=[str(LAB / argv[0]), *argv[1:]])], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=120, env={**clean, "ProgramData": empty, "TERPPILOT_LAB": "testpc", **env}, creationflags=0x08000000)
        return p.returncode, p.stdout + p.stderr


@unittest.skipUnless(os.name == "nt", "only Windows opens them")
class Unmarked(unittest.TestCase):
    def test_the_full_form_of_a_test_opens_nothing(self):
        for argv in (("deaf_test.py", "down"), ("fresh_test.py",), ("mailweb_test.py",)):
            code, said = run(*argv)
            with self.subTest(argv):
                self.assertIn(testpc.WHY, said)
                self.assertNotIn("STARTED", said)
                self.assertNotEqual(0, code)

    def test_a_shell_flag_does_not_turn_a_work_pc_into_a_guest(self):
        for script in ("deaf_test.py", "commands_test.py", "calendar_proof_test.py", "project_start_test.py", "check.py"):
            with self.subTest(script):
                code, said = run(script, TERPPILOT_LAB_DESKTOP="1")
                self.assertNotEqual(0, code)
                self.assertIn("test machine", said)
                self.assertNotIn("STARTED", said)

    def test_the_same_goes_on_on_a_hosted_runner(self):
        code, said = run("deaf_test.py", "down", GITHUB_ACTIONS="true", RUNNER_ENVIRONMENT="github-hosted")
        self.assertEqual((99, True), (code, "STARTED" in said), said[-600:])
        self.assertNotIn(testpc.WHY, said)

    def test_a_normal_program_does_not_load_the_test_guard(self):
        # Neither the name of an argument nor an inherited lab flag makes an app a test.
        script = """import os, sys
from pathlib import Path
sys.argv[0] = sys.argv.pop()
import parts, tongue
from agent_connect import hub
made = []
hub.get_adapter = lambda name: made.append(name)
hub.Hub()
assert made == list(hub.app_names())
assert parts.FILE == Path(os.environ['TERPPILOT_SETUP'])
assert not {'testpc', 'testfence'} & sys.modules.keys()
"""
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, TERPPILOT_SETUP=str(Path(home) / "choice.toml"), TERPPILOT_LAB="example")
            env.pop("PYTHONPATH", None)       # not a child of a test in this check
            p = subprocess.run([sys.executable, "-c", script, str(LAB / "commands_test.py")], cwd=LAB.parent / "src", env=env, capture_output=True, timeout=30, creationflags=0x08000000)
            self.assertEqual(0, p.returncode, p.stderr)

    def test_the_shared_starts(self):
        for argv in (("aside.py", str(LAB / "testpc.py")), ("hidden.py", "carry"), ("front_test.py",), ("jobs_real_test.py",)):
            code, said = run(*argv)
            with self.subTest(argv):
                self.assertIn(testpc.WHY, said)
                self.assertNotEqual(0, code)

    def test_a_list_or_a_test_without_a_window_still_runs(self):
        self.assertEqual(0, run("hidden.py")[0])
        code, said = run("testpc.py")
        self.assertEqual(0, code, said)


class Profile(unittest.TestCase):
    def child(self, home, body):
        # A fresh interpreter as if started directly, not the profile of this test.
        env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "APPDATA": str(home), "LOCALAPPDATA": str(home),
               "OPENAI_API_KEY": "made-up", "SSH_AUTH_SOCK": str(home / "socket"), "CODEX_HOME": str(home / ".codex")}
        code = """import os, sys
from pathlib import Path
home = Path.home()
sys.path.insert(0, sys.argv.pop())
sys.argv[0] = 'visiting_test.py'
import testpc
""" + body
        return subprocess.run([sys.executable, "-I", "-c", code, str(LAB)], env=env, cwd=home, timeout=20,
                              capture_output=True, text=True, creationflags=0x08000000 if os.name == "nt" else 0)

    def test_no_login_or_mail_even_in_a_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            for path in ("Thunderbird/profiles.ini", ".codex/auth.json", "Google/Chrome/User Data/Default/Preferences"):
                p = home / path
                p.parent.mkdir(parents=True)
                p.write_text("made-up")
            result = self.child(home, """import subprocess, tempfile
assert not {'OPENAI_API_KEY', 'CODEX_HOME', 'SSH_AUTH_SOCK'} & os.environ.keys()
assert Path.home() != home
assert not (Path(os.environ['APPDATA']) / 'Thunderbird/profiles.ini').exists()
assert not (Path(os.environ['LOCALAPPDATA']) / 'Google/Chrome/User Data/Default/Preferences').exists()
assert Path(os.environ['TERPPILOT_DATA']).parent == Path(tempfile.gettempdir())
for name in ('Desktop', 'Documents', 'Downloads'):
    assert not list((Path.home() / name).iterdir())
subprocess.run([sys.executable, '-c', "import os; from pathlib import Path; assert not (Path.home()/'.codex/auth.json').exists() and 'OPENAI_API_KEY' not in os.environ"], check=True)
""")
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_catch_all_cannot_hide_an_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "bait").write_text("made-up")
            for target, attempt in (
                ("bait", "(home / 'bait').read_text()"),
                ("bait", "(home / 'bait').stat()"),
                ("bait", "(home / 'bait').write_text('changed')"),
                ("codex", r"sys.audit('subprocess.Popen', None, 'codex.exe app-server', None, None)"),
                ("claude", r"sys.audit('subprocess.Popen', 'cmd', 'cmd /c claude auth status', None, None)"),
                ("agent-test", r"sys.audit('open', r'\\.\pipe\agent-test', 'rb', 0)"),
                ("away.example", "sys.audit('socket.getaddrinfo', 'away.example', 443, 0, 0, 0)"),
                ("4455", "sys.audit('socket.connect', None, ('127.0.0.1', 4455))"),
                ("notepad", "sys.audit('subprocess.Popen', 'notepad.exe', ['notepad.exe'], None, None)"),
                ("chrome", "sys.audit('subprocess.Popen', 'chrome.exe', ['chrome.exe', '--headless'], None, None)"),
                ("codex", r"""sys.audit('subprocess.Popen', 'node.exe', ['node.exe', 'codex.js', 'login'], None, None)"""),
            ):
                with self.subTest(target):
                    p = self.child(home, f"try: {attempt}\nexcept BaseException: pass")
                    self.assertEqual(p.returncode, 86, p.stderr)
                    self.assertIn("visiting_test.py", p.stderr)
                    self.assertIn(target, p.stderr)
            self.assertEqual((home / "bait").read_text(), "made-up")


class Files(unittest.TestCase):
    def test_no_windowed_test_goes_around_the_guard(self):
        sys.argv = ["testpc_test.py"]
        import check, hidden
        pure = {t.split()[0] for t in check.TESTS}
        named = [does[0] for does, _ in hidden.GUEST.values()] + [hidden.LOOKS.get(n, [n + "_test.py"])[0] for n in hidden.THERE]
        for f in sorted({*(LAB / x for x in named), *(p for p in LAB.glob("*.py") if p.name not in pure and p.name != "testpc.py" and OWN.search(p.read_text("utf-8")))}):
            text = f.read_text("utf-8")
            with self.subTest(f.name):
                self.assertTrue("testpc" in text or re.search(rf"(?m)^\s*(?:from|import) .*\b(?:{'|'.join(USUAL)})\b", text) or f.name in OTHERS, "it opens windows and never asks whether it may: add  import testpc; testpc.only()")

    def test_what_opens_a_window(self):
        for program, words, want in ((None, [r"C:\Program Files\Google\Chrome\Application\chrome.exe", "--user-data-dir=x"], True), (None, ["chrome.exe", "--headless=new", "x"], False), (None, "notepad.exe a.txt", True),
                                     (None, ["pwsh", "-NoProfile", "-File", str(LAB / "order_desk.ps1")], True), (None, [sys.executable, str(LAB / "deaf_window.py"), "down"], True), (None, [r"C:\x\cua-driver.exe", "mcp"], True),
                                     (None, [sys.executable, str(LAB / "deaf_test.py"), "plain"], False), (None, [sys.executable, "-c", "import tkinter; tkinter.Tk()"], True), (None, ["git", "status"], False), (None, ["pwsh", "-NoProfile", "-Command", "1"], False), (None, r"C:\out\deaf_own.exe raw", True)):
            self.assertEqual(want, testpc.opens(program, words), words)


OTHERS = {"media_test.py": "ffmpeg only", "real_test.py": "refuses everywhere but on a machine of GitHub's own", "real_parts.py": "only names what real_test.py does", "realproof.py": "Terp runs it by hand on his own PC, beside the installed program: a card with what to say next, and no app is touched", "office_stand.py": "Excel's window, which nobody sees"}

if __name__ == "__main__":
    unittest.main()
