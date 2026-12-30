"""\"Stop\" while TerpPilot does nothing: his game is meant if it is at hand. A server or a program at a prompt has to be named. While TerpPilot is at work, a stop is always for TerpPilot, and at once.

    python lab/stop_run_test.py        the real session and real programs without a window: one started from here, and one at a prompt, as in an editor. No sound, no model
"""
from here import ROOT, SCRATCH
import os, shutil, subprocess, sys, time, unittest
from pathlib import Path
from types import SimpleNamespace as Fake

sys.path[:0] = [ROOT]
from unittest.mock import patch
import playtest
from stop_scope_test import session

HOME = Path(SCRATCH) / f"stop-run-{os.getpid()}"
playtest.away = lambda path, was=playtest.away: False if os.path.normcase(str(path)).startswith(os.path.normcase(str(HOME))) else was(path)      # the scratch folder lies where programs keep theirs
LOOP = "import time\nprint('up', flush=True)\nwhile True: time.sleep(.05)\n"


def project(name, **files):
    (HOME / name / ".git").mkdir(parents=True, exist_ok=True)
    for n, body in dict({"main.py": LOOP}, **files).items():
        (HOME / name / n).write_text(body, "utf-8")
    return HOME / name


def until(test, wait=8):
    end = time.time() + wait
    while not (r := test()) and time.time() < end:
        time.sleep(.03)
    return r


def loop(host=None):
    host = host or Fake(data=HOME / "data", addons={}, desktop=Fake(current=lambda: None), private=lambda: None, said=[])
    host.say = host.said.append if hasattr(host, "said") else None
    p = playtest.Playtest(host)
    host.addons["playtest"] = p
    return p


def started(p, name):
    """As "run it" leaves it."""
    folder = project(name)
    it = playtest.Running([sys.executable, "-u", str(folder / "main.py")], str(folder), HOME / f"{name}.log")
    p.now = [os.path.normcase(str(folder)), it, None, "", name]
    return it


class Prompt:
    """A prompt without a window, a child of this test as a terminal is one of the editor."""

    def __init__(self, folder, line):
        self.p = subprocess.Popen(["cmd.exe"], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        self.type(line)

    def type(self, line):
        self.p.stdin.write((line + "\r\n").encode())
        self.p.stdin.flush()

    def close(self):
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.p.pid)], capture_output=True, creationflags=0x08000000)
        self.p.stdin.close()
        self.p.wait(5)


def asked(s, text):
    """What becomes of these typed words: the request, or what the bar says."""
    with s.looking_at(text) as turn:
        r = s.typed(text, turn, None, s.epoch, None)
    return r.asks[0] if r is not None and hasattr(r, "asks") else [m.get("text") for m in s.pushed if m.get("t") == "note"][-1:]


class StopRun(unittest.TestCase):
    def setUp(self):
        HOME.mkdir(parents=True, exist_ok=True)
        self.open = []

    def tearDown(self):
        for x in self.open:
            x.close() if isinstance(x, Prompt) else x.stop(0)
        shutil.rmtree(HOME, ignore_errors=True)

    def his(self, work=""):
        s = session(work)
        s.over, s.off, s.stilled, s.outcome, s.talk_began = 0.0, (0.0, ""), -9, None, time.time() - 60
        self.enterContext(patch.object(playtest, "windows_of", lambda pids: [5] if pids else []))          # his game has a window; nothing here opens one
        s.desktop = Fake(current=lambda: None, front=0)
        s.host.data, s.host.private, s.host.said, s.host.desktop = HOME / "data", lambda: None, [], s.desktop
        s.host.addons = {}
        s.host.addons["playtest"] = playtest.Playtest(s.host)
        return s, s.host.addons["playtest"]

    def test_typed(self):
        s, p = self.his()
        self.assertEqual(asked(s, "stop"), ["Nothing is running"])
        self.open.append(started(p, "hopper"))
        for text in ("stop", "Stop.", "ok stop", "please stop"):
            order = asked(s, text)
            self.assertEqual(order, "Stop the game.", text)
        self.assertEqual(p.quick("stop the game", None), dict(do="loop", act="stop"))
        for text in ("never mind", "cancel", "forget it", "hold on"):
            self.assertEqual(asked(s, text), ["Nothing is running"], text)

    def test_spoken_once(self):
        s, p = self.his()
        self.open.append(started(p, "hopper"))
        began = time.perf_counter()
        s.settled("Stop.", began, preview=True)
        self.assertTrue(s.jobs.empty())
        s.settled("Stop.", began)
        self.assertEqual(s.jobs.get_nowait()[1], "Stop the game.")
        s.settled("Stop.", began)               # the other listener writes the same word down
        self.assertTrue(s.jobs.empty())

    def test_what_is_done_for_him_ends_first(self):
        s, p = self.his("write the report")
        it = started(p, "hopper"); self.open.append(it)
        epoch = s.epoch
        self.assertFalse(s.stop_front("stop", time.perf_counter()))
        self.assertIsInstance(asked(s, "stop"), list)
        self.assertGreater(s.epoch, epoch)
        self.assertTrue(s.terppilot.halted)
        self.assertTrue(s.jobs.empty())
        s.active = None                         # and the second "stop" of somebody in a hurry is not for his game
        self.assertNotEqual(asked(s, "stop"), "Stop the game.")
        self.assertTrue(it.alive)
        s.over -= 5; s.off = (s.off[0] - 5, "")
        self.assertNotEqual(asked(s, "stop"), "Stop the game.")
        s.over -= 6; s.off = (s.off[0] - 6, "")
        self.assertEqual(asked(s, "stop"), "Stop the game.")

    def test_not_right_after_it_spoke_or_worked(self):
        s, p = self.his()
        self.open.append(started(p, "hopper"))
        s.stilled = time.perf_counter() - 6     # its voice ended six seconds ago
        self.assertEqual(asked(s, "stop"), ["Nothing is running"])
        s.stilled -= 5
        s.outcome = (time.time() - 6, "open the shop", "It is open.")
        self.assertEqual(asked(s, "stop"), ["Nothing is running"])
        s.outcome = (time.time() - 11, "open the shop", "It is open.")
        self.assertEqual(asked(s, "stop"), "Stop the game.")

    def test_a_bare_stop_is_not_for_everything(self):
        s, p = self.his()
        it = started(p, "hopper"); self.open.append(it)
        s.talk_began = time.time() + 1          # started in an earlier talk
        self.assertEqual(asked(s, "stop"), ["Nothing is running"])
        s.talk_began = 0
        p.now[3] = "http://localhost:5173/"     # a server
        self.assertEqual(asked(s, "stop"), ["Nothing is running"])
        self.assertEqual(p.quick("stop the server", None), dict(do="loop", act="stop"))          # named, it is meant
        self.assertTrue(it.alive)
        p.now = None
        with patch.object(playtest, "at_prompt", lambda pid: [("C:/work/shop", [])]):
            s.desktop.current = lambda: Fake(at=dict(window_id=0, pid=os.getpid()), app="Code.exe", title="Visual Studio Code", url="", term=None)
            self.assertEqual(asked(s, "stop"), ["Nothing is running"])
        with patch.object(p, "front", lambda w: playtest.Place("C:/work/snake", "app", 5, 77)):
            self.assertEqual(asked(s, "stop"), "Stop the game.")          # the game itself is in front

    def test_it_ends(self):
        p = loop()
        it = started(p, "hopper"); self.open.append(it)
        until(lambda: "up" in it.text())
        self.assertEqual(p.stop_it({}, None), "hopper is stopped.")
        self.assertTrue(until(lambda: not it.alive))
        self.assertEqual(p.running(None), [])

    def test_at_the_prompt_of_the_editor(self):
        p, folder = loop(), project("snake")
        prompt = Prompt(folder, f'"{sys.executable}" -u main.py'); self.open.append(prompt)
        editor = Fake(at=dict(window_id=0, pid=os.getpid()), app="Code.exe", title="main.py - snake - Visual Studio Code", url="", term=None)
        self.assertTrue(until(lambda: playtest.at_prompt(os.getpid()), 20))
        self.assertEqual([x[0] for x in p.running(editor)], ["snake"])
        self.assertEqual(p.quick("stop the game", editor), dict(do="loop", act="stop"))
        self.assertEqual(p.stop_it({}, editor), "snake is stopped.")
        self.assertEqual(playtest.at_prompt(os.getpid()), [])
        self.assertIsNone(prompt.p.poll())      # the prompt itself is still his
        self.assertIsNone(p.quick("stop the game", editor))

    def test_two_at_once_are_asked_about(self):
        p = loop()
        for name in ("snake", "shop"):
            self.open.append(Prompt(project(name), f'"{sys.executable}" -u main.py'))
        editor = Fake(at=dict(window_id=0, pid=os.getpid()), app="Code.exe", title="Visual Studio Code", url="", term=None)
        self.assertTrue(until(lambda: len(playtest.at_prompt(os.getpid())) == 2))
        with self.assertRaisesRegex(playtest.Trouble, "Which one should I stop"):
            p.stop_it({}, editor)
        self.assertEqual(p.stop_it({"folder": str(HOME / "shop")}, editor), "shop is stopped.")
        self.assertEqual([x[0] for x in p.running(editor)], ["snake"])

    def test_his_coding_agent_is_no_program_of_his(self):
        folder = project("snake", **{"claude.py": LOOP})
        self.open.append(Prompt(folder, f'"{sys.executable}" -u claude.py'))
        time.sleep(1)
        self.assertEqual(playtest.at_prompt(os.getpid()), [])


if __name__ == "__main__":
    unittest.main()
