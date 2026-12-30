"""The board beside the bar: who stands on it, how, and what a click does. Real Git projects and lists, scripted agents, no window.

    python lab/agent_board_test.py
"""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import agent_queue_test as Q
from agents_test import Agents, App, Host, Hub, agents, until, receipt_for, WORKING, NEEDS_YOU, DONE
import agentboard

RAN = "Ran 41 tests in 3.1s\n\nOK\n"


class Chats(App):
    """Rows as an app gives them, and what stands in each chat."""
    def __init__(self, name, rows, said):
        super().__init__(name, [])
        self.all, self.said = rows, said

    def list(self, limit=20):
        return [dict(dict(app=self.name, status="idle", extra="", steps=0), **r) for r in self.all]

    def read(self, conv, last=20, full=False):
        return self.said.get(conv["id"], []) + super().read(conv)[:1]


def said(*lines, at=None):
    return [dict(role=role, text=text, at=at or time.time() - 60) for role, text in lines]


class Board(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(agents.parts, "stays", return_value=True))
        self.enterContext(patch.object(agents.native, "locked", return_value=False))
        now = time.time()
        self.codex = Chats("codex", [
            dict(id="ask", title="Login", state=NEEDS_YOU, updated=now - 240),
            dict(id="yes", title="Payments", state=NEEDS_YOU, updated=now - 60, _request=(("waitingOnApproval", 1),)),
            dict(id="work", title="Dark mode", state=WORKING, updated=now - 5),
            dict(id="over", title="Coupons", state=DONE, updated=now - 30),
            dict(id="wonders", title="Banners", state=DONE, updated=now - 90),
            dict(id="old", title="Last week", state="idle", updated=now - 9e5)], {
            "ask": said(("user", "Fix the login"), ("command", RAN), ("agent", "The cookie works. Should it last 14 days or 30?")),
            "yes": said(("user", "Upgrade the library"), ("agent", "May I run the installer?")),
            "work": said(("user", "Make it dark"), ("agent", "I am on it.")),
            "over": said(("user", "Test the coupons"), ("agent", "All of it works.")),
            "wonders": said(("user", "Clean up the banners"), ("agent", "Two are left. Should I delete them?"))})
        self.t3 = Chats("t3", [dict(id="t", title="Mail", state=NEEDS_YOU, updated=now - 9, _request=("r1",))], {"t": said(("agent", "May I send it?"))})
        self.h = Host()
        self.h.addons = {}
        self.a = Agents(self.h, Hub({"codex": self.codex, "t3": self.t3}))
        self.addCleanup(self.a.close)
        self.b = self.a.board

    def rows(self):
        """As the page gets them once every chat was read."""
        self.b.on = True
        self.b.rows(self.a.look())
        while self.b.learn():
            self.b.rest = 0
        return {r["name"]: r for r in self.b.rows(self.a.look())}

    def test_states_and_what_can_be_done(self):
        r = self.rows()
        self.assertEqual({n: x["state"] for n, x in r.items()}, {"Login": "waits", "Payments": "waits", "Dark mode": "working", "Coupons": "done", "Banners": "waits", "Mail": "waits"})
        self.assertEqual(r["Login"]["ask"], "Should it last 14 days or 30?")
        self.assertIn("answer", r["Login"]["can"])
        self.assertEqual(r["Banners"]["ask"], "Should I delete them?")
        # a permission is given in its app or on its card, never typed here
        for name in ("Payments", "Mail"):
            self.assertEqual((r[name]["ask"], "answer" in r[name]["can"]), ("", False))
        self.assertNotIn("stop", r["Dark mode"]["can"])     # nothing here can really stop that turn, so nothing says so
        self.assertAlmostEqual(r["Dark mode"]["sign"], time.time() - 5, delta=3)

    def test_a_count_says_whose_it_is(self):
        r = self.rows()
        self.assertEqual(r["Login"]["tests"], dict(by="agent", failed=0, ran=41, old=False))
        self.assertIsNone(r["Coupons"]["tests"])            # "all of it works" is no count
        self.assertIsNone(r["Coupons"]["files"])
        self.b.facts["c/codex/ask"]["last"] = time.time()       # a file was written after that run
        self.assertTrue({x["name"]: x for x in self.b.rows(self.a.look())}["Login"]["tests"]["old"])
        folder, stamps = object(), {"cart.py": 5.0}
        check = SimpleNamespace(looks=dict(seen=stamps), state="done", named=folder, runs=[("python -m unittest in\\shop", 1, "Ran 9 tests in 1s\n\nFAILED (failures=2)\n")])
        team = SimpleNamespace(all=[check])
        self.assertEqual(agentboard.seen(team, folder, stamps), dict(by="seen", failed=2, ran=9, old=False))
        self.assertIsNone(agentboard.seen(team, folder, {"cart.py": 6.0}), "changed since: that run says nothing any more")

    def test_an_answer_goes_only_to_the_question_he_saw(self):
        self.rows()
        self.h.pushed.clear()
        self.b.clicked(dict(do="board answer", key="c/codex/ask", ask="Should it last 14 days?", text="30"))
        self.b.clicked(dict(do="board answer", key="c/codex/yes", ask="", text="yes"))
        self.b.clicked(dict(do="board answer", key="c/codex/gone", ask="?", text="yes"))
        self.assertEqual(self.codex.sent, [])
        self.assertEqual([m["ok"] for m in self.h.pushed if m.get("do") == "told"], [False] * 3)
        self.b.clicked(dict(do="board answer", key="c/codex/ask", ask="Should it last 14 days or 30?", text="30"))
        self.assertEqual([m[:2] for m in self.codex.sent], [("ask", "30")])
        self.assertTrue([m for m in self.h.pushed if m.get("do") == "told"][-1]["ok"])

    def test_files_since_it_began_and_nobody_elses(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root, old = Path(tmp).resolve() / "shop", time.time() - 9000
            root.mkdir()
            Q.git(root, "init", "-q")
            Q.git(root, "config", "user.name", "Fixture")
            Q.git(root, "config", "user.email", "test@example.invalid")
            for name in ("his.txt", "a.txt", "b.txt"):
                (root / name).write_text("before")
            Q.git(root, "add", ".")
            subprocess.run(["git", "commit", "-qm", "before"], cwd=root, check=True, creationflags=subprocess.CREATE_NO_WINDOW, env=dict(os.environ, GIT_COMMITTER_DATE="2020-01-01T00:00:00Z"))
            (root / "his.txt").write_text("his own, long before")
            os.utime(root / "his.txt", (old, old))
            Q.change(root, "new.txt", "committed by it")
            (root / "a.txt").write_text("changed by it")
            (root / "loose.txt").write_text("not even added")
            work = self.codex.all[2]
            work["extra"] = str(root)
            self.assertEqual(self.rows()["Dark mode"]["files"], 3)
            self.codex.all[0]["extra"] = str(root)          # now two of them work in there
            r = self.rows()
            self.assertEqual((r["Login"]["files"], r["Login"]["shared"]), (None, True))

    def test_private_ones_are_not_on_it(self):
        with patch.object(self.a, "private", lambda app, title="": "Login" if title == "Login" else ""):
            self.assertNotIn("Login", self.rows())

    def test_it_opens_without_the_keyboard_and_goes_by_itself(self):
        shells = lambda: [m["shell"] for m in self.h.pushed if "shell" in m]
        with patch.object(self.b, "watch"):
            for words in ("show me my agents", "open the agent board", "pull up my agents"):
                self.assertIsNone(self.a.serve(self.a.quick(words)))
            self.assertEqual(shells(), ["open-board"] * 3)
            self.assertFalse([m for m in self.h.pushed if m.get("do") == "keyboard"])
            self.a.serve(self.a.quick("hide my agents"))
            self.assertEqual((shells()[-1], self.b.on), ("close-board", False))
            self.assertNotEqual((self.a.quick("close my agents") or {}).get("act"), "show")
            self.assertTrue(self.a.quick("show me my agents list")["panel"])
            self.b.key()
            self.assertTrue(self.b.on)
            self.b.key()
            self.assertFalse(self.b.on)
            self.b.key(inside=True)
            self.assertTrue([m for m in self.h.pushed if m.get("do") == "keyboard"])
            clock = [time.time()]
            with patch.object(agentboard.time, "time", lambda: clock[0]):
                self.b.tell(self.a.look())
                clock[0] += 3 * agentboard.LINGER
                self.b.tell(self.a.look())
                self.assertTrue(self.b.on, "somebody works or waits")
                self.t3.all = []
                self.codex.all = [dict(r, state=DONE, updated=clock[0]) for r in self.codex.all if r["id"] == "over"]
                self.b.tell(self.a.look())
                self.assertTrue(self.b.on, "he may still see how it ended")
                clock[0] += agentboard.LINGER + 1
                self.b.tell(self.a.look())
            self.assertFalse(self.b.on)

    def test_a_new_question_does_not_wait_for_its_turn(self):
        self.rows()
        self.b.rest = time.monotonic() + 1000           # it has just spent what it may
        self.codex.all[2].update(updated=time.time())
        self.b.rows(self.a.look())
        self.assertFalse(self.b.learn(), "one that only goes on can wait")
        self.codex.all[2].update(state=NEEDS_YOU)
        self.codex.said["work"] = said(("agent", "Black or dark grey?"))
        self.b.rows(self.a.look())
        self.assertTrue(self.b.learn())
        self.assertEqual({r["name"]: r["ask"] for r in self.b.rows(self.a.look())}["Dark mode"], "Black or dark grey?")

    def test_nothing_is_said_twice_to_the_page(self):
        with patch.object(self.b, "watch"):
            self.b.show()
        got = self.a.look()
        self.b.tell(got)
        n = len(self.h.pushed)
        self.b.tell(got)
        self.assertEqual(len(self.h.pushed), n)


class Answers(Q.Writers):
    def send(self, conv, text, sender=None, note="", wait=True, *, cancelled=None):
        assert not (cancelled and cancelled())
        self.answered = getattr(self, "answered", []) + [(conv["id"], text)]
        self.jobs[conv["id"]].text = text
        return receipt_for(text, id="again-" + conv["id"], turn_id="turn-again")


class Listed(Q.Queue):
    """The jobs of a list: his own words, what each touched, and the usual card before one is stopped."""
    def start(self):
        self.w.__class__ = Answers
        super().start()

    def board(self):
        b = self.a.board
        b.on = True
        b.rows(self.a.look())
        while b.learn():
            b.rest = 0
        return {r["key"].rsplit("/", 1)[1]: r for r in b.rows(self.a.look())}

    def test_list(self):
        self.say(Q.SIX)
        self.assertTrue(until(lambda: len(self.w.jobs) == 3))
        self.assertTrue(until(lambda: (self.w.sent[1][0] / "notes.txt").exists() and all(j["state"] != "starting" for j in self.a.queue.lists[0]["jobs"])))
        self.assertTrue(until(lambda: self.board()["3"]["ask"]))
        b = self.a.board
        b.clicked(dict(do="board see", key=self.board()["2"]["key"]))      # with so many, git is asked only about the one he looks at
        r = self.board()
        self.assertIsNone(b.facts[r["1"]["key"]]["counted"])
        self.assertEqual(set(r), {*"123456", "existing"}, "a chat of the list stands on it once")
        self.assertEqual([r[n]["state"] for n in "123456"], ["working", "working", "waits", "next", "next", "next"])
        self.assertIn("login bug", r["1"]["name"].lower())
        self.assertEqual((r["2"]["files"], r["3"]["ask"]), (1, "Should I push to main?"))
        self.assertTrue(time.time() - 60 < r["1"]["began"] <= time.time())
        self.assertNotIn("start", r["4"]["can"], "it starts by itself")
        self.h.yes = False
        b.clicked(dict(do="board stop", key=r["2"]["key"]))
        self.assertIn("Stop agent 2", self.h.asked[-1])
        self.assertEqual(self.w.stops, [])
        self.h.yes = True
        b.clicked(dict(do="board stop", key=r["2"]["key"]))
        self.assertEqual(self.w.stops, ["2"])
        b.clicked(dict(do="board answer", key=r["3"]["key"], ask="Should I push to main?", text="No, leave it here"))
        self.assertEqual(self.w.answered, [("3", "No, leave it here")])
        job = self.a.queue.lists[0]["jobs"][2]
        self.assertEqual((job["state"], job["receipt"]), ("working", "again-3"))
        self.assertTrue(self.h.asked[-1].startswith("Stop agent 2"), "an answer that he typed needs no card")


for name in dir(Q.Queue):                               # those of the list itself run in its own file
    if name.startswith("test_"):
        setattr(Listed, name, None)
del Q.Queue, name

if __name__ == "__main__":
    unittest.main(verbosity=2)
