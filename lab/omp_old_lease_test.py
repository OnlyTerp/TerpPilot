"""Live OMP leases outlast the two-week closed history view. No real CLI."""
import json
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import agent_direct_test as support
import addressed
from agent_connect import mailbox
from agent_connect.adapters import omp
from agent_connect.core import ConnectError


class OldLease(unittest.TestCase):
    old = "00000000-1111-2222-3333-444444444444"
    live = "aaaabbbb-1111-2222-3333-444444444444"
    implicit = "Hey OMP, check the build"
    named = "Ask the Login chat in OMP to check the build"

    def setUp(self):
        direct = support.Direct()
        self.addCleanup(direct.doCleanups)
        direct.setUp()
        self.a, self.h = direct.a, direct.h
        self.home = self.h.data
        self.ad = direct.apps["omp"] = omp.OmpAdapter()
        self.a.private = lambda *args: False
        self.a.session_rules = lambda: ()
        self.pids = {41}
        self.lease = "held"
        self.history(self.old, "Login", 15)
        self.enterContext(patch.object(omp, "agent_dir", return_value=str(self.home)))
        self.enterContext(patch.object(omp, "program", return_value="fixture"))
        self.enterContext(patch.object(omp.procs, "pids", side_effect=lambda *args: self.pids.copy()))
        self.enterContext(patch.object(omp.procs, "is_running", return_value=True))
        self.enterContext(patch.object(omp.psutil, "Process", return_value=SimpleNamespace(create_time=lambda: 1000)))
        self.enterContext(patch.object(omp, "subprocess", SimpleNamespace(
            run=self.query, DEVNULL=-3, SubprocessError=RuntimeError)))
        self.launch = self.enterContext(patch.object(self.ad, "_start", side_effect=ConnectError("launch blocked")))
        self.send = self.enterContext(patch.object(mailbox, "hand_over", return_value={"ok": True}))

    def history(self, ident, title, days, folder=None):
        path = self.home / "sessions" / "team" / f"session_{ident}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = [dict(type="session", id=ident, cwd=str(folder or self.home)), dict(type="title", title=title)]
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        at = time.time() - days * 86400
        os.utime(path, (at, at))

    def query(self, argv, **kwargs):
        self.assertEqual(argv[:5], ["fixture", "session", "lease", "--json", "--"])
        result = dict(held=[], unknown=[])
        if self.lease and self.old in argv[5:]:
            result[self.lease].append(self.old)
        return SimpleNamespace(returncode=0, stdout=json.dumps(result))

    def connected(self, title):
        self.ad.ensure_outbound(lambda: False)
        self.pids.add(42)
        card = dict(v=1, id=self.live, pid=42, began=1000000, title=title, cwd=str(self.home),
                    file="", target="a"*32, connection=self.ad.connection(), state="idle",
                    changed=1000100, checksReady=True)
        folder = self.home / "terppilot"
        folder.mkdir(exist_ok=True)
        (folder / f"{self.live}.42.json").write_text(json.dumps(card), encoding="utf-8")

    def request(self, words, *, deliver=False):
        step = self.a.direct_request(words)
        self.assertIsNotNone(step)
        result = self.a.direct_run(step, cancelled=lambda: False, prepare=addressed.prepare)
        self.assertFalse(self.h.asked)
        self.assertFalse((self.home / "mcp.json").exists())
        self.launch.assert_not_called()
        if deliver:
            self.send.assert_called_once()
            self.assertEqual(self.send.call_args.args[2]["id"], self.live)
            self.assertEqual(result["status"], "done")
        else:
            self.send.assert_not_called()
            self.assertIn(result["status"], ("fail", "ask"))

    def test_open_before_connection_never_starts_another_session(self):
        self.request(self.implicit)

    def test_exact_old_session_never_starts_another(self):
        self.request(self.named)

    def test_generic_never_selects_connected_namesake(self):
        self.connected("Login")
        self.request(self.implicit)

    def test_exact_never_selects_connected_namesake(self):
        self.connected("Login")
        self.request(self.named)

    def test_unknown_lease_cannot_make_a_title_unique(self):
        self.lease = "unknown"
        self.connected("Login")
        self.request(self.named)

    def test_independent_exact_title(self):
        self.connected("Billing")
        self.request("Ask the Billing chat in OMP to check the build", deliver=True)

    def test_folder_label_can_also_collide(self):
        self.history(self.old, "", 15, self.home / "Login")
        self.connected("Login")
        self.request(self.named)

    def test_last_batch_unknown_cannot_make_a_title_unique(self):
        self.connected("Login")
        self.lease = "unknown"
        files = omp._Index({f"{n:08d}-1111-2222-3333-444444444444": ("", 0) for n in range(1, 513)})
        files[self.old] = ("", 0)
        with patch.object(self.ad, "_files", return_value=files), patch.object(
                omp.subprocess, "run", wraps=self.query) as lease:
            self.assertFalse(self.ad.implicit_target(self.live, same_title=lambda t: t == "Login"))
            self.assertEqual([len(c.args[0]) - 5 for c in lease.call_args_list], [512, 1])
        self.send.assert_not_called()

    def test_unheld_old_file_is_never_read(self):
        self.lease = None
        self.connected("Login")
        with patch.object(self.ad, "_head", side_effect=AssertionError("opened an old closed chat")):
            self.request(self.named, deliver=True)

    def test_closed_history_remains_limited(self):
        self.lease = None
        recent = "11111111-1111-2222-3333-444444444444"
        self.history(recent, "Recent", 13)
        self.connected("Login")
        rows = self.ad.list()
        self.assertEqual({r["id"] for r in rows if r["status"] == "closed"}, {recent})
        self.assertNotIn(self.old, [r["id"] for r in rows])
        self.request(self.named, deliver=True)


class TracePlaceJvm(unittest.TestCase):
    def test_java_in_opened_project_and_backslash_relative_path(self):
        import sys, tempfile
        from pathlib import Path
        repo = str(Path(__file__).resolve().parents[1])
        if repo not in sys.path:
            sys.path.insert(0, repo)
        from addons.trace import place, read
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(os.path.realpath(tmp))
            proj = root / "app"
            maven = proj / "src" / "main" / "java" / "com" / "acme" / "Cart.java"
            maven.parent.mkdir(parents=True)
            maven.write_text("class Cart {}\n", encoding="utf-8")
            flat_file = proj / "src" / "Local.java"
            flat_file.write_text("class Local {}\n", encoding="utf-8")
            (proj / "pom.xml").write_text("<project/>", encoding="utf-8")
            with patch.object(place, "opened", return_value=[str(proj)]):
                got, why = place.find(read.Spot("Cart.java", 3, 0, "com.acme.Cart.total"), "")
                self.assertEqual((got, why), (str(maven), ""))
                got_win, why_win = place.find(read.Spot(r"src\Local.java", 1, 0, "com.acme.Local.run"), str(proj))
                self.assertEqual((got_win, why_win), (str(flat_file), ""))


if __name__ == "__main__":
    unittest.main()
