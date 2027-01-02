"""Standalone T3 lifecycle. No CLI, running process, listener, or user profile."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, Mock, patch

from here import ROOT, SCRATCH

sys.path.insert(0, ROOT)
# T3 imports a Windows-only settings writer. This suite never reads or writes settings.
with patch.dict(sys.modules, {} if os.name == "nt" else {"agent_connect.link_files": ModuleType("link_files")}):
    from agent_connect.adapters import t3


class Standalone(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.home = self.root / "T3 fixture"
        self.exe = self.home / "bin" / "t3.exe"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"not an executable")
        self.runtime = self.home / "userdata" / "server-runtime.json"
        self.runtime.parent.mkdir()
        self.ad = t3.T3Adapter(str(self.home))
        self.stopped = False
        self.clock = 0
        self.order = []
        self.folders = []
        self.port = 40321
        self.child = Mock(pid=42, _handle=54321)
        self.child.poll.return_value = None
        self.job = Mock()
        self.jobs = Mock(JobObjectExtendedLimitInformation=9, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE=8192)
        self.jobs.CreateJobObject.return_value = self.job
        self.jobs.QueryInformationJobObject.return_value = {"BasicLimitInformation": {"LimitFlags": 1}}
        self.jobs.AssignProcessToJobObject.side_effect = lambda job, handle: self.order.append("assigned")
        self.ps = Mock()
        self.alive = {self.child.pid}
        self.ps.pid_exists.side_effect = self.alive.__contains__
        self.ps.Process.return_value.resume.side_effect = self.resume
        self.enterContext(patch.dict(sys.modules, {"win32job": self.jobs, "psutil": self.ps}))
        self.enterContext(patch.object(t3, "psutil", self.ps))
        win = Mock(wraps=os, name="Windows OS")
        win.name, win.path = "nt", os.path
        win.environ = {"T3CODE_PORT": "9000", "ELECTRON_RUN_AS_NODE": "1", "VITE_HOST": "inherited", "PATH": "fixture"}
        self.enterContext(patch.object(t3, "os", win))
        self.reservation = MagicMock()
        self.reservation.getsockname.return_value = ("127.0.0.1", self.port)
        fake = MagicMock()
        fake.socket.return_value.__enter__.return_value = self.reservation
        self.enterContext(patch.object(t3, "socket", fake))
        self.enterContext(patch.object(t3, "time", Mock(monotonic=lambda: self.clock, sleep=self.tick)))
        self.temp = self.enterContext(patch.object(t3, "tempfile", Mock(mkdtemp=Mock(side_effect=self.folder))))
        self.launch = self.enterContext(patch.object(t3.subprocess, "Popen", return_value=self.child))
        self.enterContext(patch.object(t3.http.client, "HTTPConnection", side_effect=AssertionError("no HTTP")))
        self.probe = self.enterContext(patch.object(self.ad, "_ask", side_effect=self.answer))
        self.addCleanup(self.ad.close)

    def folder(self, **kwargs):
        folder = tempfile.mkdtemp(dir=self.root, **kwargs)
        self.folders.append(Path(folder))
        return folder

    def tick(self, seconds):
        self.clock += seconds

    def announce(self, pid=42, port=None):
        self.runtime.write_text(json.dumps({"pid": pid, "port": port or self.port}), encoding="utf8")

    def resume(self):
        self.order.append("resumed")
        self.announce()

    def answer(self, path, *, port, timeout):
        self.assertEqual(path, "/.well-known/t3/environment")
        self.assertEqual(port, self.port)
        self.assertLessEqual(timeout, 1)
        return 200, b'{"environmentId":"fixture"}'

    def start(self):
        self.ad.ensure_outbound(lambda: self.stopped)

    def assert_disposed(self):
        self.assertIsNone(self.ad._server)
        self.job.Close.assert_called_once()
        self.child.terminate.assert_called_once()
        self.child.wait.assert_called_once_with(timeout=2)
        self.assertFalse(any(folder.exists() for folder in self.folders))

    def test_launch_bound_once_and_close_once(self):
        self.start()
        self.start()
        self.launch.assert_called_once()
        args, opts = self.launch.call_args
        self.assertEqual(args[0], [str(self.exe), "serve", "--host", "127.0.0.1", "--port", str(self.port),
                                   "--base-dir", str(self.home), "--no-browser"])
        self.assertFalse(opts["shell"])
        self.assertEqual(opts["env"], {"PATH": "fixture", "T3CODE_HOME": str(self.home),
                                           "T3CODE_TELEMETRY_ENABLED": "false", "T3CODE_TELEMETRY_TIER": "off"})
        self.assertTrue(opts["creationflags"] & 4)
        self.assertEqual(Path(opts["cwd"]), self.folders[0])
        self.reservation.bind.assert_called_once_with(("127.0.0.1", 0))
        self.jobs.AssignProcessToJobObject.assert_called_once_with(self.job, self.child._handle)
        self.jobs.SetInformationJobObject.assert_called_once_with(self.job, 9, {"BasicLimitInformation": {"LimitFlags": 8193}})
        self.ps.Process.assert_called_once_with(self.child.pid)
        self.assertEqual(self.order, ["assigned", "resumed"])
        self.ad.close()
        self.ad.close()
        self.assert_disposed()

    def test_directory_still_held_after_exit(self):
        self.start()
        sharing = PermissionError()
        sharing.winerror = 32
        remove = os.rmdir
        def delayed(folder):
            if drop.call_count < 3:
                raise sharing
            remove(folder)
        with patch.object(t3.os, "rmdir", side_effect=delayed) as drop:
            self.ad.close()
        self.assertEqual(drop.call_count, 3)
        self.assert_disposed()

    def test_existing_contents_survive_close(self):
        self.start()
        keep = self.folders[0] / "preserve.txt"
        keep.write_bytes(b"owned elsewhere")
        self.ad.close()
        self.assertEqual(keep.read_bytes(), b"owned elsewhere")

    def test_ready_existing_server_is_never_owned(self):
        self.alive.add(77)
        self.announce(pid=77)
        self.start()
        self.ad.close()
        self.assertIsNone(self.ad._server)
        self.launch.assert_not_called()
        self.jobs.CreateJobObject.assert_not_called()
        self.ps.Process.assert_not_called()

    def test_active_pid_not_answering(self):
        self.announce(pid=77)
        self.probe.side_effect = t3.NotOpen("offline")
        self.alive.add(77)
        with self.assertRaises(t3.NotOpen):
            self.start()
        self.ps.pid_exists.assert_called_with(77)
        self.launch.assert_not_called()

    def test_malformed_existing_runtime(self):
        self.runtime.write_bytes(b"{")
        with self.assertRaises(t3.NotOpen):
            self.start()
        self.launch.assert_not_called()

    def test_dead_pid_replaced(self):
        self.announce(pid=77)
        self.start()
        self.assertEqual(self.ad._server[0].pid, self.child.pid)
        self.probe.assert_called_once()
        self.ps.pid_exists.assert_called_with(42)

    def test_second_pid_guard(self):
        self.jobs.SetInformationJobObject.side_effect = lambda *args: self.announce(pid=77)
        self.alive.add(77)
        with self.assertRaises(t3.NotOpen):
            self.start()
        self.launch.assert_not_called()
        self.job.Close.assert_called_once()
        self.assertFalse(self.folders[0].exists())

    def test_mismatched_pid(self):
        self.ps.Process.return_value.resume.side_effect = lambda: self.announce(pid=77)
        with self.assertRaises(t3.NotOpen):
            self.start()
        self.probe.assert_not_called()
        self.assert_disposed()

    def test_mismatched_port(self):
        self.ps.Process.return_value.resume.side_effect = lambda: self.announce(port=42222)
        with self.assertRaises(t3.NotOpen):
            self.start()
        self.probe.assert_not_called()
        self.assert_disposed()

    def test_stop_before_start(self):
        self.stopped = True
        with self.assertRaisesRegex(t3.ConnectError, "Stopped"):
            self.start()
        self.launch.assert_not_called()

    def test_stop_while_waiting(self):
        self.ps.Process.return_value.resume.side_effect = lambda: setattr(self, "stopped", True)
        with self.assertRaisesRegex(t3.ConnectError, "Stopped"):
            self.start()
        self.assert_disposed()

    def test_command_replaced(self):
        self.jobs.SetInformationJobObject.side_effect = lambda *args: self.exe.with_suffix(".cmd").touch()
        with self.assertRaises(t3.NotOpen):
            self.start()
        self.launch.assert_not_called()
        self.job.Close.assert_called_once()

    def test_changed_during_probe(self):
        def swapped(*args, **kwargs):
            self.exe.with_suffix(".cmd").touch()
            return self.answer(*args, **kwargs)
        self.probe.side_effect = swapped
        with self.assertRaises(t3.NotOpen):
            self.start()
        self.assert_disposed()

    def test_no_resume_after_job_failure(self):
        self.jobs.AssignProcessToJobObject.side_effect = OSError("job refused")
        with self.assertRaises((OSError, t3.ConnectError)):
            self.start()
        self.ps.Process.assert_not_called()
        self.assert_disposed()

    def test_termination_started_by_job_still_waits(self):
        self.start()
        self.child.terminate.side_effect = OSError("job already terminating")
        self.ad.close()
        self.assert_disposed()

    def test_occupied_folder_not_removed(self):
        self.start()
        occupied = self.folders[0] / "unrelated.txt"
        occupied.write_bytes(b"unchanged")
        self.ad.close()
        self.assertEqual(occupied.read_bytes(), b"unchanged")
        self.job.Close.assert_called_once()

    def test_closed_adapter_cannot_start(self):
        self.ad.close()
        with self.assertRaises(t3.ConnectError):
            self.start()
        self.launch.assert_not_called()

    def test_stop_on_second_ready_probe(self):
        def stopped(*args, **kwargs):
            if self.probe.call_count == 1:
                raise t3.NotOpen("starting")
            self.stopped = True
            return self.answer(*args, **kwargs)

        self.alive.add(77)
        self.announce(pid=77)
        self.probe.side_effect = stopped
        with self.assertRaisesRegex(t3.ConnectError, "Stopped"):
            self.start()
        self.launch.assert_not_called()
        self.jobs.CreateJobObject.assert_not_called()

    def test_stop_before_resume(self):
        self.jobs.AssignProcessToJobObject.side_effect = lambda *args: setattr(self, "stopped", True)
        with self.assertRaisesRegex(t3.ConnectError, "Stopped"):
            self.start()
        self.ps.Process.assert_not_called()
        self.assert_disposed()

    def test_job_creation_failure_cleanup(self):
        self.jobs.CreateJobObject.side_effect = OSError("job unavailable")
        with self.assertRaises((OSError, t3.ConnectError)):
            self.start()
        self.launch.assert_not_called()
        self.assertFalse(self.folders[0].exists())

    def test_start_fails(self):
        self.launch.side_effect = OSError("launch refused")
        with self.assertRaises((OSError, t3.ConnectError)):
            self.start()
        self.job.Close.assert_called_once()
        self.ps.Process.assert_not_called()
        self.assertFalse(self.folders[0].exists())

    def test_changed_before_resume(self):
        self.jobs.AssignProcessToJobObject.side_effect = lambda *args: self.exe.write_bytes(b"replaced")
        with self.assertRaises(t3.ConnectError):
            self.start()
        self.ps.Process.assert_not_called()
        self.assert_disposed()

    def test_pid_changes_during_probe(self):
        def switched(*args, **kwargs):
            self.announce(pid=77)
            return self.answer(*args, **kwargs)
        self.probe.side_effect = switched
        with self.assertRaises(t3.ConnectError):
            self.start()
        self.assert_disposed()

    def test_same_path_executable_replaced(self):
        def replace(*args):
            self.exe.rename(self.exe.with_suffix(".old"))
            self.exe.write_bytes(b"changed file")
        self.jobs.SetInformationJobObject.side_effect = replace
        with self.assertRaises(t3.ConnectError):
            self.start()
        self.launch.assert_not_called()

    def test_folder_failure_leaves_no_job(self):
        self.temp.mkdtemp.side_effect = OSError("disk unavailable")
        with self.assertRaises((OSError, t3.ConnectError)):
            self.start()
        self.assertEqual(self.jobs.CreateJobObject.call_count, self.job.Close.call_count)
        self.launch.assert_not_called()

    def test_stop_during_last_pid_check(self):
        self.announce(pid=77)
        self.probe.side_effect = t3.NotOpen("offline")
        def stopped(pid):
            if self.jobs.SetInformationJobObject.called:
                self.stopped = True
            return False
        self.ps.pid_exists.side_effect = stopped
        with self.assertRaisesRegex(t3.ConnectError, "Stopped"):
            self.start()
        self.launch.assert_not_called()


class TeamchatStatusTarget(unittest.TestCase):
    def test_status_keeps_explicit_other_app_target(self):
        import teamchat
        chat = teamchat.Teamchat(Mock())
        got = chat.sure("set my status in discord to busy", "slack")
        self.assertEqual(got, {"act": "status", "set": "busy", "in": "discord"})
        got_teams = chat.sure("set my status on teams to do not disturb until 3 pm", "slack")
        self.assertEqual(got_teams, {"act": "status", "set": "do not disturb", "in": "teams", "until": "3 pm"})
        got_slack = chat.sure("set my status in slack to lunch till one", "discord")
        self.assertEqual(got_slack, {"act": "status", "text": "Lunch", "in": "slack", "until": "one"})


if __name__ == "__main__":
    unittest.main()
