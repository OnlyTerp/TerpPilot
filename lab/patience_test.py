"""Busy pages wait locally; clocks and repeated actions do not buy more turns.
Synthetic time and process identities; no windows, audio, model or network.
"""
from here import ROOT
import ast
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path.insert(0, ROOT)
import horizon
import psutil


class Clock:
    def __init__(self): self.now = 0.0
    def monotonic(self): return self.now
    def sleep(self, amount): self.now += amount


def page(status="Loading..."):
    return Fake(at=dict(window_id=7, pid=1), url="https://practice.invalid/job", title="Practice",
                rows={1: dict(role="StatusBar", label=status, enabled=True)}, labels=[])


class Waiting(unittest.TestCase):
    def test_delayed_pages(self):
        for status in ("Loading...", "Downloading 1%", "Uploading…", "Rendering 2%", "Queued"):
            for delay in (30, 90, 280):
                with self.subTest(status=status, delay=delay):
                    w, clock, notes = page(status), Clock(), []
                    progress = horizon.Progress(w)
                    def read():
                        if clock.now >= delay:
                            w.rows[1]["label"] = "Finished"
                        return w.rows[1]["label"]
                    with patch.object(horizon, "time", clock):
                        got = progress.still(w, lambda: clock.now > 305, read, False, notice=notes.append)
                    self.assertEqual(got, "Finished")
                    self.assertLess(clock.now, delay + 2.1)
                    self.assertTrue(any("300" in note and "Stop" in note for note in notes), notes)

    def test_only_the_target_window_wakes_a_busy_read(self):
        counts = {}
        events = method("pilot.py", "window_events", dict(fresh=Fake(changes=Fake(count=counts))))
        for source in (None, 0, 8, 7):
            with self.subTest(source=source):
                w, clock, reads = page(), Clock(), []
                progress = horizon.Progress(w)
                counts.clear()
                def counter(hwnd):
                    if source is None:
                        return None
                    if clock.now >= 3.2:
                        counts[source] = 1
                    return events(hwnd)
                def read():
                    reads.append(clock.now)
                    if clock.now >= 3.2:
                        w.rows[1]["label"] = "Finished"
                    return w.rows[1]["label"]
                with patch.object(horizon, "time", clock):
                    got = progress.still(w, lambda: clock.now > 6, read, False, counter=counter)
                self.assertEqual(got, "Finished")
                self.assertEqual(len(reads), 6, reads)
                if source == w.at["window_id"]:
                    self.assertTrue(3.2 <= clock.now < 3.26, reads)
                else:
                    self.assertAlmostEqual(clock.now, 5.1)
                self.assertAlmostEqual(progress.wait_left, horizon.WAIT_SECONDS - clock.now)

    def test_progress_storm_keeps_the_poll_schedule_and_deadline(self):
        def trace(noisy):
            w, clock, reads = page("Rendering 1%"), Clock(), []
            progress = horizon.Progress(w)
            progress.wait_left = 8
            def read():
                reads.append(clock.now)
                w.rows[1]["label"] = f"Rendering {len(reads) + 1}%"
                return w.rows[1]["label"]
            with patch.object(horizon, "time", clock):
                progress.still(w, lambda: clock.now > 9 or len(reads) > 30, read, False,
                               counter=lambda hwnd: int(clock.now * 100) if noisy else 0)
            self.assertTrue(progress.wait_expired)
            self.assertEqual(progress.wait_left, 0)
            self.assertEqual(clock.now, 8)
            return reads
        polls, storm = trace(False), trace(True)
        self.assertGreater(len(storm), len(polls))
        previous = 0
        for poll in polls:
            self.assertIn(poll, storm)
            self.assertLessEqual(sum(previous < read <= poll for read in storm), 2)
            previous = poll

    def test_stop_on_event_or_during_early_read_wins_over_ready(self):
        for during_read in (False, True):
            w, clock, reads = page(), Clock(), []
            def read():
                reads.append(clock.now)
                w.rows[1]["label"] = "Finished"
                return "Finished"
            def stopped():
                return bool(reads) if during_read else clock.now >= .05
            with patch.object(horizon, "time", clock):
                got = horizon.Progress(w).still(w, stopped, read, False, counter=lambda hwnd: int(clock.now * 100))
            self.assertIsNone(got)
            self.assertEqual(reads, [.05] if during_read else [])
            self.assertEqual(clock.now, .05)

    def test_budget_survives_status_changes(self):
        w, clock, notes = page("Loading..."), Clock(), []
        progress = horizon.Progress(w)
        def read():
            w.rows[1]["label"] = "Uploading..." if clock.now >= 150 else "Loading..."
            return w.rows[1]["label"]
        with patch.object(horizon, "time", clock):
            for _ in range(8):
                progress.still(w, lambda: clock.now > 301, read, False, notice=notes.append)
                if getattr(progress, "wait_expired", False):
                    break
        self.assertTrue(getattr(progress, "wait_expired", False))
        self.assertAlmostEqual(clock.now, 300, delta=.06)

    def test_last_tick_busy_change_does_not_reset_budget(self):
        w, clock = page(), Clock()
        progress = horizon.Progress(w)
        def read():
            if clock.now >= 300:
                w.rows[1]["label"] = "Uploading..."
            return w.rows[1]["label"]
        with patch.object(horizon, "time", clock):
            progress.still(w, lambda: clock.now > 301, read, False)
        self.assertTrue(progress.wait_expired)
        self.assertEqual(clock.now, 300)

    def test_game_opponent_wait_keeps_its_existing_horizon(self):
        w, clock = page("Opponent is thinking"), Clock()
        def read():
            if clock.now >= 601:
                w.rows[1]["label"] = "Your turn"
            return w.rows[1]["label"]
        with patch.object(horizon, "time", clock):
            got = horizon.Progress(w).still(w, lambda: clock.now > 610, read, True, True,
                                            counter=lambda hwnd: self.fail("opponent wait sampled app events"))
            self.assertEqual(got, "Your turn")
        self.assertTrue(601 <= clock.now < 603.1)

    def test_stop_inside_poll_and_read(self):
        for during_read in (False, True):
            w, clock, stop = page(), Clock(), [False]
            def read():
                stop[0] = during_read
                return "Loading..."
            with patch.object(horizon, "time", clock):
                got = horizon.Progress(w).still(w, lambda: stop[0] or clock.now >= 3, read, False)
            self.assertIsNone(got)
            self.assertLessEqual(clock.now, 3.05)

    def test_progress_percent_is_not_another_model_answer(self):
        w, clock = page("Rendering 1%"), Clock()
        def read():
            w.rows[1]["label"] = "Finished" if clock.now >= 280 else f"Rendering {1 + int(clock.now / 3)}%"
            return w.rows[1]["label"]
        with patch.object(horizon, "time", clock):
            self.assertEqual(horizon.Progress(w).still(w, lambda: clock.now > 305, read, False), "Finished")

    def test_progress_bar_values_and_queue_positions_do_not_cost_answers(self):
        for kind in ("bar", "queue", "status-value"):
            w, clock = page(), Clock()
            w.rows[1].update(role="ProgressBar" if kind == "bar" else "StatusBar",
                             label="Rendering..." if kind == "bar" else "Queue position: 9" if kind == "queue" else "",
                             value="Downloading 1%" if kind == "status-value" else 0)
            def read():
                if clock.now >= 90:
                    w.rows[1].update(label="Finished", value="")
                elif kind == "bar":
                    w.rows[1]["value"] = int(clock.now)
                elif kind == "queue":
                    w.rows[1]["label"] = f"Queue position: {9 - int(clock.now / 10)}"
                else:
                    w.rows[1]["value"] = f"Downloading {int(clock.now)}%"
                return w.rows[1]["label"]
            with patch.object(horizon, "time", clock):
                self.assertEqual(horizon.Progress(w).still(w, lambda: clock.now > 100, read, False), "Finished")
            self.assertTrue(90 <= clock.now < 92.1)

    def test_ready_control_and_errors_wake_despite_stale_status(self):
        for change in ("ready", "error", "target"):
            w, clock = page(), Clock()
            w.rows[2] = dict(role="Button", label="Continue", enabled=False)
            def read():
                if clock.now >= 2:
                    if change == "ready": w.rows[2]["enabled"] = True
                    elif change == "error": w.rows[3] = dict(role="Text", label="Failed")
                    else: w.url += "/new"
                return "fresh"
            with patch.object(horizon, "time", clock):
                self.assertEqual(horizon.Progress(w).still(w, lambda: clock.now > 10, read, False), "fresh")
            self.assertTrue(2 <= clock.now < 4.1, clock.now)

    def test_ten_idle_loops_keep_their_short_pause(self):
        for status in ("Ready", "Clock 0:01", "Failed", "Exporting failed", "Loading settings", "Download", "Upload", "Queue settings", "Rendering files", "Your turn"):
            w, clock = page(status), Clock()
            with patch.object(horizon, "time", clock):
                self.assertEqual(horizon.Progress(w).still(w, lambda: clock.now > 5, lambda: "same", False), "same")
            self.assertLess(clock.now, .2, status)


def method(file, name, namespace, owner=None):
    """Run the production method alone: the Windows imports are not exercised."""
    tree = ast.parse(Path(ROOT, file).read_text(encoding="utf-8"))
    body = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == owner).body if owner else tree.body
    node = next(n for n in body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(Path(ROOT, file)), "exec"), namespace)
    return namespace[name]


class ClientFollow(unittest.TestCase):
    def exercise(self, wait):
        import terppilot
        clock, requests, news = Clock(), [], []
        def ask(verb, who, **fields):
            requests.append((verb, fields))
            clock.sleep(min(fields["wait"], max(0, 280 - clock.now)))
            return dict(status="done" if clock.now >= 280 else "running", job="practice-job",
                        news=["Waiting for loading, up to 300 seconds. Say Stop to cancel."] if verb == "task" else [])
        with patch.object(terppilot, "time", Fake(time=lambda: clock.now)), patch.object(terppilot, "ask", ask):
            result = terppilot.follow("task", "Practice", news.append, wait, goal="Finish this job")
            if wait == 50:
                self.assertEqual(result["status"], "running")
                self.assertEqual(result["job"], "practice-job")
                result = terppilot.follow("check", "Practice", news.append, 600, job=result["job"])
        self.assertEqual(result["status"], "done")
        self.assertEqual(clock.now, 280)
        self.assertEqual(sum(verb == "task" for verb, _ in requests), 1)
        self.assertTrue(all(fields.get("job") == "practice-job" for verb, fields in requests if verb == "check"))
        self.assertEqual(len(news), 1)

    def test_cli_keeps_following_the_same_long_job(self):
        self.exercise(600)

    def test_mcp_returns_a_live_job_and_check_resumes_it(self):
        self.exercise(50)


class ReusedPID(unittest.TestCase):
    def setUp(self):
        self.saved = psutil._pmap.copy()
        psutil.process_iter.cache_clear()
        self.generation, self.samples = 0, 0
        owner = self
        class Process:
            def __init__(self, pid):
                self.pid = pid
                self.born = 10 if owner.generation == 0 else 110
                self.name = "ended.exe" if owner.generation == 0 else "chrome.exe"
            def create_time(self): return self.born
            def memory_info(self):
                owner.samples += 1
                return Fake(num_page_faults=owner.samples * 100)
            def cpu_times(self): return Fake(user=0, system=0)
            def as_dict(self, attrs=None, ad_value=None): return dict(name=self.name, create_time=self.born)
        self.patches = [patch.object(psutil, "pids", lambda: [424242]), patch.object(psutil, "Process", Process)]
        for p in self.patches: p.start()
        list(psutil.process_iter())
        self.generation = 1

    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        psutil.process_iter.cache_clear()
        psutil._pmap.update(self.saved)

    def test_slow_start_uses_current_process_age(self):
        starting = method("desktop.py", "starting", dict(psutil=psutil, time=Fake(sleep=lambda _: None)), "Desktop")
        self.assertTrue(starting(Fake(allowed=lambda pid: True), 100))

    def test_screen_share_uses_current_name_and_age(self):
        taking = method("veil.py", "taking", dict(CALLS={"chrome": "Chrome"}, TAKES=("capture",),
                        stem=lambda p: p.lower().removesuffix(".exe"), pulse=Fake(using=lambda _: {"chrome.exe": 115})))
        self.assertEqual(taking(), ["Chrome"])

    def test_old_capture_does_not_belong_to_reused_process(self):
        psutil._pmap[424242].name = "chrome.exe"
        taking = method("veil.py", "taking", dict(CALLS={"chrome": "Chrome"}, TAKES=("capture",),
                        stem=lambda p: p.lower().removesuffix(".exe"), pulse=Fake(using=lambda _: {"chrome.exe": 20})))
        self.assertEqual(taking(), [])


class RepoLinksJunction(unittest.TestCase):
    def test_links_checks_windows_junctions_without_descending(self):
        import importlib.util
        import os
        import subprocess
        import tempfile

        spec = importlib.util.spec_from_file_location("repo_look_n21", Path(ROOT).parent / "addons" / "repo" / "look.py")
        look = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(look)

        with tempfile.TemporaryDirectory() as td:
            base = Path(td) / "gitdir"
            refs = base / "refs"
            refs.mkdir(parents=True)
            loop = refs / "loop"
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "mklink", "/J", str(loop), str(refs)], check=True, capture_output=True)
                with patch.object(look, "ENTRIES", 40):
                    look.links(str(base))
                seen_dirs = []
                real_scandir = look.os.scandir

                def spy_scandir(p):
                    seen_dirs.append(os.path.normcase(str(p)))
                    return real_scandir(p)

                hooks = base / "hooks"
                subprocess.run(["cmd", "/c", "mklink", "/J", str(hooks), str(refs)], check=True, capture_output=True)
                real_readlink = os.readlink
                with patch.object(look.os, "scandir", spy_scandir), patch.object(look.os, "readlink", lambda p: "//far/away" if os.path.normcase(str(p)) == os.path.normcase(str(hooks)) else real_readlink(p)):
                    with self.assertRaises(look.Cannot) as ctx:
                        look.links(str(base))
                self.assertIn("another PC", str(ctx.exception))
                self.assertNotIn(os.path.normcase(str(hooks)), seen_dirs)
            else:
                fake_junc = Fake(name="hooks", path=str(base / "hooks"), is_symlink=lambda: False,
                                 is_dir=lambda follow_symlinks=False: True,
                                 stat=lambda follow_symlinks=False: Fake(st_reparse_tag=0xA0000003))
                class Ctx:
                    def __enter__(self): return [fake_junc]
                    def __exit__(self, *a): return False
                with patch.object(look.os, "scandir", lambda p: Ctx()), patch.object(look, "leads", side_effect=look.Cannot(look.AWAY)):
                    with self.assertRaises(look.Cannot):
                        look.links(str(base))


if __name__ == "__main__":
    unittest.main()
