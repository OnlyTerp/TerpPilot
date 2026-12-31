"""The step "project" (src/projectwork.py) on a real Git project in a temp folder: what only reads, what asks, and that nothing else is touched. No window, no model."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import bugmate, frontterm, mandate, native, pilot, playtest, projectwork, terminal, undo
from pc import Declined, Trouble

ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | dict(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
CART = "def total(prices):\n    return sum(prices)\n\n\n# TODO: taxes\ndef add(items, name):\n    return items + [name]\n"


class Project(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(t.cleanup)
        self.home, self.root = Path(t.name).resolve(), Path(t.name).resolve() / "shop"
        self.root.mkdir()
        for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
            self.enterContext(patch.dict(os.environ, {k: ENV[k]}))
        self.git("init", "-q", "-b", "main")
        for k, v in (("user.name", "Mina"), ("user.email", "mina@example.org"), ("core.autocrlf", "false")):
            self.git("config", k, v)
        self.put("src/cart.py", CART); self.put("src/look.css", "body { color: red }\n"); self.commit("Start the shop")
        self.put("README.md", "# Shop\n"); self.commit("Say what it is")
        self.put("src/cart.py", CART + "\nTAX = 7\n"); self.put("src/look.css", "body { color: blue }\n"); self.put("ideas.txt", "stickers\n"); self.put(".env", "API_KEY=abc\n")
        self.cards, self.yes, self.deeds = [], True, []
        pilot = Fake(check=lambda: None, guest=None)
        self.host = Fake(terppilot=pilot, data=self.home / "data", approve=self.approve, by_phone=False, brain=None, addons={}, desktop=Fake(windows=lambda *a: []))
        self.part = projectwork.Projectwork(self.host)
        self.enterContext(patch.object(self.part, "front", lambda window: str(self.root)))
        self.enterContext(patch.object(bugmate, "local_folder", lambda p: True))
        self.enterContext(patch.object(playtest, "linked", os.path.islink))
        self.titles = []
        self.enterContext(patch.object(native, "titles", lambda: self.titles))
        self.enterContext(patch.object(undo, "note", lambda host, kind, said, back=None, **more: self.deeds.append((kind, said, back))))

    def git(self, *a):
        r = subprocess.run(["git", *a], cwd=self.root, env=ENV, capture_output=True, text=True)
        self.assertEqual(0, r.returncode, (a, r.stderr))
        return r.stdout

    def put(self, name, text):
        f = self.root / name
        f.parent.mkdir(exist_ok=True)
        f.write_text(text, "utf-8", newline="\n")

    def commit(self, message):
        self.git("add", "-A"); self.git("commit", "-q", "-m", message)

    def approve(self, what, item=""):
        self.cards.append(what)
        return self.yes

    def ask(self, act, **more):
        return self.part.serve(dict(do="project", act=act, **more), None)

    def state(self):
        return self.git("status", "--porcelain"), self.git("rev-parse", "HEAD"), self.git("stash", "list"), {p.name: p.read_bytes() for p in self.root.rglob("*") if p.is_file() and ".git" not in p.parts}

    def test_only_reading(self):
        before = self.state()
        for line, says in (("git log -3 --oneline", "Say what it is"), ("git log -1 --format='%an, %ad: %s' --date=short -- src/cart.py", "Mina"), ("git diff -- src/cart.py", "+TAX = 7"), ("git status --short", "src/look.css"),
                           ("git log --all --oneline --grep=shop", "Start the shop"), ("git log -S TODO --oneline", None), ("git blame -L 1,2 src/cart.py", "Mina"), ("git show HEAD --stat", "README.md"), ("git branch --contains HEAD", "main"), ("git stash list", "nothing"), ("status", "ideas.txt")):
            if says is None:
                self.assertRaises(Trouble, self.ask, "look", line=line)         # -S and its word apart: the word would be taken for a branch
                continue
            self.assertIn(says, self.ask("look", line=line).brain, line)
        self.assertEqual(([], before), (self.cards, self.state()))

    def test_a_name_without_its_folder(self):
        """Git is silent about a file it does not find, and "no changes" was wrong."""
        for line in ("git diff HEAD -- cart.py", "git diff --stat -- cart", "git log -1 -p -- cart.py"):
            self.assertIn("src/cart.py", self.ask("look", line=line).brain, line)
        self.assertIn("no file of this project", self.ask("look", line="git diff -- basket.py").brain)
        with patch.object(self.part, "front", lambda window: str(self.root / "src")):          # his project is a folder inside the repository
            self.assertIn("+TAX = 7", self.ask("look", line="git diff -- cart.py").brain)
        self.assertRaises(Trouble, self.ask, "look", line="git diff -- .env")

    def test_lines_that_do_more(self):
        before = self.state()
        for line in ("git reset --hard", "git checkout .", "git restore src/cart.py", "git branch new", "git branch -D main", "git branch -m old", "git tag v1", "git tag -d v1", "git stash", "git stash drop", "git stash pop", "git push", "git fetch", "git commit -m x", "git clean -fd",
                     "git log --output=x.txt", "git diff --ext-diff", "git diff --output x", "git log --format=%GK", "git remote add x y", "git remote set-url origin x", "git reflog expire --all", "git config user.name x", "git grep -O TODO", "git grep --open-files-in-pager=calc TODO", "git -c alias.x=!calc x",
                     "git show HEAD:.env", "git diff -- .env", "git log --textconv", "git worktree add x", "rm -rf src", "git log --exec=x", 'git log "', "", "git diff --no-index a b", "git archive HEAD", "git gc"):
            self.assertRaises(Trouble, self.ask, "look", line=line)
        self.assertEqual(before, self.state())

    def test_private_files(self):
        self.git("add", "-f", ".env"); self.git("commit", "-q", "-m", "Oops")
        text = self.ask("look", line="git show HEAD").brain
        self.assertNotIn("abc", text); self.assertIn("left out", text)
        self.assertNotIn("abc", self.ask("look", line="git grep -n API").brain)
        self.assertNotIn("abc", self.ask("find", text="API").brain)
        self.assertRaises(Trouble, self.ask, "read", file=".env")

    def test_files(self):
        self.assertIn("src/cart.py:5: # TODO: taxes", self.ask("find", text="todo|fixme").brain)
        self.assertIn("src/cart.py has 9 lines", self.ask("find", text="todo").brain)
        self.assertIn("src/cart.py", self.ask("find", text="nowhere").brain)         # what there is instead
        self.assertIn("6: def add(items, name):", self.ask("read", file="cart").brain)
        with self.assertRaisesRegex(Trouble, "It has: .*src/cart.py"):
            self.ask("read", file="basket.py")
        for name in ("../outside.txt", "C:/Windows/win.ini", "/etc/passwd"):
            self.assertRaises(Trouble, self.ask, "read", file=name)

    def test_a_file_is_no_program(self):
        """"Open notes" over his project is notes.md there, and not the sticky notes of Windows. A program of exactly that name stays one."""
        self.put("notes.md", "- call Mina\n"); self.put("calculator.py", "")
        self.host.addons = dict(projectwork=self.part)
        desk = Fake(installed=lambda: {"sticky notes": dict(launch_path="x.exe"), "calculator": dict(launch_path="calc.exe")}, windows=lambda *a: [dict(app_name="Spotify.exe")])
        ours = lambda name: projectwork.ours(self.host, object(), name, desk)
        self.assertEqual(["notes.md", "src/cart.py", "src", "", "", "", ""], [ours(x) for x in ("the notes", "cart.py", "src folder", "calculator", "spotify", "paint", "")])
        self.part.front = lambda window: ""
        self.assertEqual("", ours("notes"))

    def test_one_file_back(self):
        got = self.ask("discard", files=["look.css"])
        self.assertEqual(("done", 1), (got.status, len(self.cards)))
        self.assertIn("look.css", self.cards[0])
        self.assertEqual("body { color: red }\n", (self.root / "src/look.css").read_text())
        self.assertIn("TAX", (self.root / "src/cart.py").read_text())
        self.deeds[-1][2]()                     # "undo that"
        self.assertEqual("body { color: blue }\n", (self.root / "src/look.css").read_text())

    def test_all_back(self):
        got = self.ask("discard", files="all")
        self.assertEqual(("done", 1), (got.status, len(self.cards)))
        self.assertTrue(all(x in self.cards[0] for x in ("cart.py", "look.css", "stash", "2 new files stay")), self.cards)
        self.assertEqual("?? .env\n?? ideas.txt\n", self.git("status", "--porcelain"))
        self.deeds[-1][2]()
        self.assertIn("TAX", (self.root / "src/cart.py").read_text()); self.assertIn("blue", (self.root / "src/look.css").read_text())
        self.assertEqual("", self.git("stash", "list"))

    def test_no_means_no(self):
        self.git("add", "src/look.css")
        self.yes, before = False, self.state()
        for step in (dict(act="discard", files="all"), dict(act="discard", files=["cart.py"]), dict(act="unstage", files="all"), dict(act="undo"), dict(act="stash"), dict(act="new", branch="x"), dict(act="commit", message="x")):
            n = len(self.cards)
            self.assertRaises(Declined, self.ask, step.pop("act"), **step)
            self.assertEqual((n + 1, before), (len(self.cards), self.state()))

    def test_changed_while_he_read_the_card(self):
        def slow(what, item=""):
            self.put("src/look.css", "body { color: green }\n")
            return True
        self.host.approve = slow
        for files in ("all", ["look.css"]):
            self.assertRaises(Trouble, self.ask, "discard", files=files)
            self.assertIn("green", (self.root / "src/look.css").read_text())
            self.put("src/look.css", "body { color: blue }\n")

    def test_unstage(self):
        self.git("add", "src/look.css", "src/cart.py")
        got = self.ask("unstage", files=["look.css"])
        self.assertEqual("done", got.status)
        self.assertEqual("M  src/cart.py\n M src/look.css\n?? .env\n?? ideas.txt\n", self.git("status", "--porcelain"))
        self.assertIn("blue", (self.root / "src/look.css").read_text())

    def test_stash_only_named_paths_and_keep_the_index(self):
        self.git("add", "src/look.css")
        before = self.state()
        import small
        with self.assertRaisesRegex(small.Which, "staged"):
            self.ask("stash", files=["cart.py"], message="Friday")
        self.assertEqual(before, self.state())
        self.assertEqual([], self.cards)
        self.git("reset", "-q", "HEAD", "--", "src/look.css")
        before = self.state()
        self.ask("stash", files=["cart.py"], message="Friday")
        self.assertEqual("src/cart.py\n", self.git("diff", "--name-only", "HEAD", "stash"))
        self.assertIn("Friday", self.git("stash", "list"))
        self.assertEqual((self.root / "src/cart.py").read_text(), CART)
        self.assertIn("TAX = 7", self.git("show", "stash:src/cart.py"))
        self.assertTrue((self.root / "ideas.txt").exists())
        self.ask("pop", message="Friday")
        self.assertEqual(before, self.state())

    def test_stash_and_pop_restore_staged_and_untracked(self):
        self.git("add", "src/look.css")
        self.put("src/look.css", "body { color: orange }\n")
        before = self.state()
        self.ask("stash", new=True, message="paint")
        self.assertEqual("", self.git("status", "--porcelain"))
        self.ask("pop", message="paint")
        self.assertEqual(before, self.state())
        self.assertEqual("body { color: blue }\n", self.git("show", ":src/look.css"))

    def test_stash_new_files_only_by_request(self):
        before = self.state()
        with self.assertRaises(Trouble):
            self.ask("stash", files=[])
        self.assertEqual(before, self.state())
        self.assertEqual([], self.cards)
        self.ask("stash", files=["ideas.txt"], message="Scratch")
        self.assertEqual(self.git("show", "stash^3:ideas.txt"), "stickers\n")
        self.assertFalse((self.root / "ideas.txt").exists())
        self.assertIn("TAX", (self.root / "src/cart.py").read_text())
        self.assertTrue((self.root / ".env").is_file())

    def test_stash_without_a_path_does_not_sweep_up_a_named_edit(self):
        before = self.state()
        self.host.order = "stash just the cart.py changes"
        self.assertRaises(Trouble, self.ask, "stash")
        self.assertEqual((before, []), (self.state(), self.cards))

    def test_stash_no_and_stale_selection(self):
        before = self.state()
        self.yes = False
        with self.assertRaises(Declined):
            self.ask("stash", files=["ideas.txt"])
        self.assertEqual(before, self.state())
        self.host.approve = lambda *a: self.put("ideas.txt", "more work\n") is None
        self.assertRaises(Trouble, self.ask, "stash", files=["ideas.txt"])
        self.assertEqual("", self.git("stash", "list"))
        self.assertEqual("more work\n", (self.root / "ideas.txt").read_text())

    def test_branch_creation_and_switch_are_different_orders(self):
        before = self.state()
        self.ask("new", branch="seasonal")
        self.assertEqual(self.git("branch", "--show-current"), "main\n")
        self.assertEqual(self.git("rev-parse", "seasonal"), before[1])
        self.assertEqual(before, self.state())
        self.ask("switch", branch="seasonal")
        self.assertEqual(self.git("branch", "--show-current"), "seasonal\n")
        self.assertEqual(before, self.state())
        self.host.order = "create a branch named shipping and switch to it"
        self.ask("new", branch="shipping", switch=True)
        self.assertEqual(self.git("branch", "--show-current"), "shipping\n")
        self.assertEqual(before, self.state())

    def test_no_switch_when_the_request_only_creates_a_branch(self):
        self.host.order = "make a branch named backup but don't switch to it"
        self.ask("new", branch="backup", switch=True)
        self.assertEqual(self.git("branch", "--show-current"), "main\n")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.git("rev-parse", "backup"))

    def test_stash_pop_checks_the_index_only_version_for_unsaved_work(self):
        self.git("add", "src/cart.py")
        self.put("src/cart.py", CART)
        self.git("stash", "push", "-q", "-m", "Tax work")
        self.titles = [(1, 2, "● cart.py - shop - Visual Studio Code")]
        before = self.state()
        self.assertRaisesRegex(Trouble, "not saved", self.ask, "pop", message="Tax work")
        self.assertEqual(before, self.state())
        self.assertEqual(self.cards, [])

    def test_no_half_stash_when_index_and_working_changes_cancel_out(self):
        self.git("add", "src/cart.py")
        self.put("src/cart.py", CART)
        before = self.state()
        self.assertRaises(Trouble, self.ask, "stash", files=["cart.py"])
        self.assertEqual(before, self.state())
        self.assertEqual(self.cards, [])

    def test_unsaved_file_stays_when_switching_or_stashing(self):
        self.git("branch", "winter", "HEAD~1")
        self.titles = [(1, 2, "● README.md - shop - Visual Studio Code")]
        self.assertRaises(Trouble, self.ask, "switch", branch="winter")
        self.titles = [(1, 2, "● cart.py - shop - Visual Studio Code")]
        self.assertRaises(Trouble, self.ask, "stash", files=["cart.py"])
        self.assertEqual(self.cards, [])
        self.assertEqual(self.git("branch", "--show-current"), "main\n")
        self.assertEqual(self.git("stash", "list"), "")

    def test_switch_does_not_overwrite_open_changes(self):
        self.git("branch", "winter", "HEAD~1")
        self.put("README.md", "more\n")
        before = self.state()
        self.assertRaises(Trouble, self.ask, "switch", branch="winter")
        self.assertEqual(before, self.state())
        self.assertEqual("main\n", self.git("branch", "--show-current"))

    def test_restart_shows_the_whole_line_and_folder_before_either_step(self):
        term = Fake(lines=[r"PS C:\my shop> npm run dev", "listening"], at=1, before="")
        w = Fake(app="WindowsTerminal.exe", at={"window_id": 43}, title="PowerShell", read=lambda: None)
        pilot = Fake(approve=self.approve, act=self.fail)
        self.yes = False
        proc = Fake(parents=lambda: [], ppid=lambda: 30, cwd=lambda: r"C:\my shop", cmdline=lambda: ["node", r"C:\npm\npm-cli.js", "run", "dev"])
        with patch.object(native, "kind", return_value="CASCADIA_HOSTING_WINDOW_CLASS"), \
                patch.object(frontterm, "session", return_value=((30, 14, "powershell"), (31, 15, "node"))), \
                patch.object(frontterm.psutil, "Process", return_value=proc), patch.object(frontterm, "shown", return_value=term):
            self.assertRaises(Declined, frontterm.restart, pilot, w)
            self.assertEqual(len(self.cards), 1)
            for text in ("Ctrl+C", "npm run dev", "run", r"C:\my shop"):
                self.assertIn(text, self.cards[0])
            term.lines[0] = r"PS C:\other> npm run dev"
            self.assertRaises(RuntimeError, frontterm.restart, pilot, w)
            term.lines[0] = r"PS C:\my shop> npm run build"
            self.assertRaises(RuntimeError, frontterm.restart, pilot, w)
            self.assertEqual(len(self.cards), 1)

    def test_verified_restart_finishes_only_a_single_order(self):
        receipt = 'Restarted. "npm run dev" is running again.'
        with patch.object(frontterm, "restart", return_value=receipt):
            self.host.order = "Restart the server"
            result = self.ask("restart")
            self.assertTrue(result.final)
            self.assertEqual(result.end(), ("done", receipt))
            self.host.order = "Restart the server then open it"
            self.assertFalse(self.ask("restart").final)

    def test_restart_may_return_only_from_our_card_to_the_same_terminal(self):
        now, actions = [3], []
        w = Fake(at={"window_id": 8, "pid": 70})
        def bring(tool, **target):
            actions.append((tool, target))
            now[0] = target["window_id"]
        actor = Fake(host=Fake(s=Fake(own={50}), desktop=Fake(front=8)), hands=Fake(call=bring), check=lambda: None)
        with patch.object(native.u, "GetForegroundWindow", side_effect=lambda: now[0]), \
                patch.object(terminal, "owner", side_effect=lambda h: {3: 50, 4: 60, 8: 70}[h]):
            now[0] = 4
            frontterm.from_bar(actor, w)
            self.assertEqual(actions, [])
            now[0] = 3
            actor.host.desktop.front = 4
            frontterm.from_bar(actor, w)
            self.assertEqual(actions, [])
            actor.host.desktop.front = 8
            frontterm.from_bar(actor, w)
            self.assertEqual(actions, [("bring_to_front", w.at)])

    def test_last_commit(self):
        self.assertEqual("done", self.ask("undo").status)
        self.assertEqual("Start the shop\n", self.git("log", "--format=%s")); self.assertTrue((self.root / "README.md").exists())
        self.assertIn("TAX", (self.root / "src/cart.py").read_text())

    def test_unsaved_in_an_editor(self):
        self.titles = [(1, 2, "● look.css - shop - Visual Studio Code")]
        before = self.state()
        for files in ("all", ["look.css"]):
            self.assertRaisesRegex(Trouble, "not saved", self.ask, "discard", files=files)
        self.assertEqual(([], before), (self.cards, self.state()))

    def test_new_files_are_not_thrown_away(self):
        for files in (["ideas.txt"], ["ideas.txt", "look.css"]):
            self.assertRaisesRegex(Trouble, "new", self.ask, "discard", files=files)
        self.assertTrue((self.root / "ideas.txt").exists())

    def bin(self):
        """The part for his files, as far as this step goes to it: it asks, and then the files are gone."""
        def away(step, paths):
            if not self.approve(f"Move {', '.join(map(os.path.basename, paths))} to the Recycle Bin"):
                raise Declined("no")
            for p in paths:
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        import system
        part = system.System.__new__(system.System)
        part.host, part.delete_files = self.host, away
        self.host.addons = dict(system=part)

    def test_a_file_he_names_goes_to_the_bin(self):
        """With and without its ending, from the terminal's own folder first; one question."""
        self.bin(); self.put("old/shopping.txt", "x"); self.put("logo.png", "x"); (self.root / "old/more").mkdir()
        window, at = object(), {}
        with patch.object(frontterm, "folder", lambda w: at.get("folder")):
            for said, gone in (("ideas", "ideas.txt"), ("logo.png", "logo.png"), (["look.css"], "src/look.css")):
                at["folder"] = self.root
                got = self.part.serve(dict(do="project", act="delete", files=said), window)
                self.assertEqual("done", got.status)
                self.assertFalse((self.root / gone).exists(), gone)
            self.assertEqual(3, len(self.cards))
            for said in ("", ".", "..", "../other.txt", ".git", ".git/config", str(self.home), "nowhere.txt", []):
                self.assertRaises(Trouble, self.part.serve, dict(do="project", act="delete", files=said), window)
            self.part.front = lambda w: ""      # no project, only a folder
            at["folder"] = self.root / "old"
            self.part.serve(dict(do="project", act="delete", files="shopping"), window)
            self.assertFalse((self.root / "old/shopping.txt").exists())
            at["folder"] = None
            self.assertRaisesRegex(Trouble, "sys find", self.part.serve, dict(do="project", act="delete", files="cart.py"), window)
        self.assertEqual(4, len(self.cards)); self.assertTrue((self.root / "src/cart.py").exists() and (self.root / ".git/config").exists())

    def test_two_of_that_name(self):
        self.bin(); self.put("a/notes.txt", "1"); self.put("b/notes.txt", "2")
        with patch.object(frontterm, "folder", lambda w: self.root), self.assertRaisesRegex(Trouble, "a/notes.txt, b/notes.txt"):
            self.part.serve(dict(do="project", act="delete", files="notes"), object())
        self.assertEqual([], self.cards)

    def test_not_by_a_command(self):
        why = lambda typed, said, folder=self.root: terminal.roundabout(typed, said, folder)
        for typed in ("Remove-Item -LiteralPath '.\\old.txt' -Confirm\n", "rm old.txt\n", "del old.txt\n", "cd x; Remove-Item old.txt\n", "if (Test-Path a) { ri a }\n", "cmd /c del old.txt\n"):
            self.assertIn("Recycle Bin", why(typed, "delete the old notes file"), typed)
            self.assertNotIn("Recycle Bin", why(typed, "delete the old notes file", None), typed)          # a shell on another PC
        for typed, said in (("rm old.txt\n", "run rm old.txt"), ("Remove-Item old.txt\n", "delete old.txt with powershell"), ("git status\n", "delete the old file"), ("npm run delete-old\n", "delete the old ones"), ("echo del\n", "say del")):
            self.assertEqual("", why(typed, said), typed)
        self.assertIn("-Confirm", why("Remove-Item old.txt -Confirm\n", "run remove-item old.txt"))
        for typed, said in (("Remove-Item old.txt -Confirm\n", "run remove-item old.txt -confirm"), ("Remove-Item old.txt -Confirm:$false\n", "run remove-item old.txt"), ("git commit --confirm\n", "commit it")):
            self.assertEqual("", why(typed, said), typed)

    def test_nothing_was_stopped(self):
        self.assertTrue(all(pilot.HALTED.search(x) for x in ("Okay, I've stopped the pantry work.", "Okay, I'm stopping on the pantry work.", "I paused it.")))
        self.assertFalse(any(pilot.HALTED.search(x) for x in ("The crash stopped on line 12.", "It stopped at line 3.", "I stopped there because the file is missing.")))
        self.assertTrue(pilot.HALT.search("ok thats enough on the pantry thing for now"))
        with patch.object(frontterm, "agent_in", lambda w: "Claude Code"):
            self.assertEqual("Nothing of mine was running, so I stopped nothing. If you mean Claude Code in front of you, say: tell Claude to stop.", pilot.idle_stop(None))

    def test_who_may(self):
        self.host.by_phone = True
        self.assertRaises(Trouble, self.ask, "discard", files="all"); self.ask("look", line="git status")
        self.host.by_phone, self.host.terppilot.guest = False, object()
        self.assertRaises(Trouble, self.ask, "look", line="git status")
        self.assertEqual([], self.cards)

    def test_only_asked(self):
        """A page or a file that talks the brain into it: he only asked, so nothing is taken back, and there is no card either."""
        me = Fake(order="what did I change in this project?")
        for act in projectwork.TAKES | {"restart", "restore", "nonsense"}:
            self.assertTrue(mandate.left(me, dict(do="project", act=act)), act)
        for act in projectwork.LOOK:
            self.assertFalse(mandate.left(me, dict(do="project", act=act)), act)


if __name__ == "__main__":
    unittest.main(warnings="ignore")
