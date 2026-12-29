"""Offline voice-to-adapter boundary. No external apps, accounts, models or desktop."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from agents_test import Host, agents, App, Hub, WORKING, IDLE, NEEDS_YOU, receipt_for, SCRATCH


class Local(App):
    checks_dispatch = True

    def available(self):
        return True

    def __init__(self, name, sink, root):
        super().__init__(name, [])
        self.sink, self.root, self.chats = sink, root, []
        self.workspaces = [dict(id="a", title="Beacon", folder=str(root))]
        self.key = "first"

    def row(self, ident="abc", title="Login", turn=""):
        return dict(app=self.name, id=ident, title=title, status="open", state=WORKING if turn else IDLE,
                    extra=str(self.root), updated=1, steps=0, _live_turn=turn, _connection=self.key, _binding=[ident, None])

    def list(self, limit=20):
        return self.chats

    def projects(self, *, fresh=False):
        assert fresh
        return self.workspaces

    def runtime_key(self):
        return self.key

    profile_key = connection = runtime_key
    checks_profile = checks_project = True

    def launch_key(self, project, model):
        return "codex", self.key

    def send(self, conv, text, *, cancelled, **options):
        assert not cancelled()
        self.sink.append((self.name, conv["id"], text))
        return receipt_for(text)

    def new(self, text, *, cwd, cancelled, **opts):
        assert not cancelled()
        if self.name == "t3":
            assert opts["expected_runtime"] == self.key and opts["expected_project"]["id"] == cwd
            assert opts["expected_provider"] == ("codex", self.key)
        else:
            assert opts["expected_profile" if self.name == "hermes" else "expected_connection"] == self.key
        self.sink.append((self.name, cwd if self.name == "t3" else "new", text))
        return dict(self.row(), receipt=receipt_for(text))

    def cancel(self, conv):
        self.sink.append((self.name, conv["id"], conv["_live_turn"]))
        return True


class Direct(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(exist_ok=True, parents=True)
        self.h, self.sink = Host(), []
        self.h.data = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH)))
        self.enterContext(patch.object(agents.parts, "stays", return_value=True))
        self.apps = {app: Local(app, self.sink, self.h.data) for app in ("hermes", "t3", "omp")}
        self.a = agents.Agents(self.h, Hub(self.apps))
        self.addCleanup(self.a.close)
        self.enterContext(patch.object(self.a, "book", return_value=SimpleNamespace(shut=True, end=lambda **kw: None)))
        self.follow = self.enterContext(patch.object(self.a, "follow"))
        self.enterContext(patch.object(self.a, "seen", return_value="landed"))

    def say(self, raw, **kw):
        step = self.a.direct_request(raw)
        self.assertIsNotNone(step, raw)
        return self.a.direct_run(step, cancelled=kw.get("cancelled", lambda: False))

    def test_fresh(self):
        for app, raw, body in [
            ("hermes", "Hey Hermes, draft a test plan.", "draft a test plan."),
            ("hermes", "Do this in Hermes", "Do this"),
            ("omp", "Hey O M P, cancel the build", "cancel the build"),
            ("t3", "Hey, use Tiki Code and check Build_v2.py", "check Build_v2.py")]:
            with self.subTest(raw=raw):
                result = self.say(raw)
                self.assertEqual(result["status"], "done", result)
                self.assertEqual(self.sink, [(app, "a" if app == "t3" else "new", body)])
                self.sink.clear()
                self.a.last.clear()
        self.assertFalse(self.h.asked)
        self.assertEqual(self.follow.call_count, 4)

    def test_only_current_chat(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row()]
        step = self.a.direct_request("Ask Hermes to check A.py")
        self.a.direct_run(step, cancelled=lambda: False)
        self.a.direct_run(step, cancelled=lambda: False)
        self.assertEqual(self.sink, [("hermes", "abc", "check A.py")])
        ad.chats = [ad.row("replacement")]
        self.say("Hey Hermes, continue")
        self.assertEqual(len(self.sink), 1)
        self.assertFalse(self.h.asked)

    def test_spoken_scope(self):
        for text in ("Hey Hermes, stop what you're doing", "Tell Hermes to stop", "Hey Hermes, stop that"):
            self.assertEqual(self.a.direct_request(text)["act"], "cancel")
        for text in ("Compare Claude with Hermes", "Summarize what happened in Hermes", "Write a tweet about how I built this with OMP"):
            self.assertIsNone(self.a.direct_request(text))
        ad = self.apps["t3"]
        ad.chats = [dict(ad.row(), place="Moon")]
        self.assertEqual(self.say("Hey T3 Code, fix the bug in Beacon")["status"], "ask")
        self.assertFalse(self.sink)
        pick = self.a.direct_request("Hey Tiki Code, Beacon")
        self.assertEqual(pick.selected[1]["title"], "Beacon")
        self.assertEqual(pick["text"], "fix the bug in Beacon")

    def test_status_is_read_only(self):
        self.apps["hermes"].chats = [self.apps["hermes"].row(turn="one")]
        for raw in ["What’s going on in Hermes?", "Hey Hermes, what are you working on?"]:
            answer = self.say(raw)
            self.assertEqual(answer["status"], "answer")
            self.assertIn("working", answer["say"].lower())
        self.assertFalse(self.sink or self.h.asked)

    def test_status_no_new_task(self):
        for raw in ("Hey Hermes, what's your status?", "Hey OMP, any updates?",
                    "Hey Tiki Code, what are you up to?", "Hey Hermes, status, please.",
                    "What's the status of Hermes?", "How's OMP doing?", "Is T3 Code still working?"):
            with self.subTest(raw=raw):
                self.assertEqual(self.say(raw)["status"], "answer")
        self.assertFalse(self.sink or self.h.asked)

    def test_status_private_or_stale(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row()]
        for text in ('password=FictionalCanary', 'passphrase="FictionalCanary"', '**password**=FictionalCanary'):
            with self.subTest(text=text):
                ad.read = lambda *a, **kw: [dict(role="agent", text=text)]
                self.assertNotIn("FictionalCanary", self.say("What's going on in Hermes?")["say"])
        ad.read = lambda *a, **kw: [dict(role="agent", text="Old reply"), dict(role="inbox", text="New task")]
        self.assertNotIn("Old reply", self.say("What's going on in Hermes?")["say"])

    def test_no_implicit_actions(self):
        for raw in ("Hey Hermes isn’t working", "Hey OMP failed to start", "Hey Hermes settings",
                    "Hey T3 Code, back to the other thread", "Check my messages in Hermes", "Hey Hermes, not now",
                    "Hey Hermes, deploy, don't do that.", "Hey OMP, check the files no wait",
                    "Hey Hermes, check the build wrong chat", "Hey OMP, run tests cancel that",
                    'Write the literal "do this in Hermes', 'Hey T3 Code, print "check in Beacon project',
                    "Hey Hermes, run the tests ask Claude instead"):
            with self.subTest(raw=raw):
                self.sink.clear()
                self.a.last.clear()
                if step := self.a.direct_request(raw):
                    self.a.direct_run(step, cancelled=lambda: False)
                self.assertFalse(self.sink)

    def test_literal_target_and_preserved_work(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row()]
        for body in ('write "Ask the Login thread in OMP to run tests."', 'edit src/agent_connect/hermes.py',
                     'stop the build', 'update documentation but don’t touch the tests', 'fix the cancel button',
                     'test the wrong chat', 'open settings.json', 'write "cancel that"'):
            with self.subTest(body=body):
                self.sink.clear()
                self.say("Tell Hermes to " + body)
                self.assertEqual(self.sink, [("hermes", "abc", body)])

    def test_no_project_substitution(self):
        ad = self.apps["t3"]
        ad.chats = [dict(ad.row(), _project="other", place="Market")]
        ad.workspaces.append(dict(ad.workspaces[0], id="other", title="Market"))
        for suffix in ("in the Beacon project?", "in project Beacon", "for the Beacon project", "in Beacon project please"):
            with self.subTest(suffix=suffix):
                self.sink.clear()
                self.say("Hey T3 Code, run tests " + suffix)
                self.assertEqual(self.sink, [("t3", "a", "run tests")])
        for raw in ("Ask the Login thread in T3 Code to run tests in the Beacon project",
                    "Hey T3 Code, run tests in the Beacon project and show me the results",
                    "Hey T3 Code, run tests in this project"):
            with self.subTest(raw=raw):
                self.sink.clear()
                self.say(raw)
                self.assertFalse(self.sink)

    def test_offer_ambiguity(self):
        ad = self.apps["t3"]
        for names, answer in ((["Beacon", "Moon", "Other", "Mars", "Beacon"], "Beacon"),
                              (["Beacon", "One."], "One."), (["Beacon", "Open calculator"], "Open calculator"),
                              (["Beacon", "Stop Hermes"], "Stop Hermes")):
            with self.subTest(names=names):
                self.sink.clear()
                self.apps["hermes"].chats = [self.apps["hermes"].row(turn="one")]
                ad.workspaces = [dict(id=str(i), title=name, folder=str(self.h.data)) for i, name in enumerate(names)]
                self.say("Hey T3 Code, check tests")
                if step := self.a.direct_request(answer):
                    self.a.direct_run(step, cancelled=lambda: False)
                self.assertFalse(self.sink)

    def test_late_duplicate(self):
        ad = self.apps["hermes"]
        a, b = ad.row(turn="1"), ad.row("b", "Billing", "2")
        ad.chats = [a, b]
        self.assertEqual(self.say("Stop Hermes")["status"], "ask")
        ad.chats = [a, dict(b, title="Login")]
        self.say("Login")
        with patch.object(ad, "list", side_effect=[[a, b], ad.chats]):
            self.say("Ask the Login chat in Hermes to run tests")
        self.assertFalse(self.sink)

    def test_named_stop(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row(turn="1"), ad.row("b", "Billing", "2"), ad.row("c", "Chat 2", "3")]
        for raw, target in (("Stop the Billing chat in Hermes", ("b", "2")),
                            ("Hey Hermes, stop the Billing chat", ("b", "2")),
                            ("Stop Hermes chat 2", ("c", "3")), ("Hey Hermes, stop chat two", ("c", "3"))):
            with self.subTest(raw=raw):
                self.sink.clear()
                self.say(raw)
                self.assertEqual(self.sink, [("hermes", *target)])
        self.assertFalse(self.h.asked)

    def test_localized_refusal(self):
        for code, text in (("fr", "non"), ("de", "nein"), ("es", "cancela eso"), ("pt", "não"), ("it", "fermati")):
            with self.subTest(code=code), patch.object(agents.tongue, "code", code):
                self.sink.clear()
                self.a.last.clear()
                self.say("Hey Hermes, " + text)
                self.assertFalse(self.sink)

    def test_no_authority_from_text(self):
        for raw in ['Type "Hey Hermes, run this"', 'What is Hermes?', "Open T3 Chat", "She said ask OMP to do this",
                    "Open settings", "Search for messages in Hermes", "Don't ask Hermes to write a plan"]:
            self.assertIsNone(self.a.direct_request(raw), raw)
        for raw in ["Hey Hermes, stop. Actually ask T3 Code instead", "Hey OMP, send it, no wait",
                    "Hey Hermes, say yes", "Hey Hermes, check it, scratch that", "Ask T3 Code to check my password"]:
            if step := self.a.direct_request(raw):
                self.a.direct_run(step, cancelled=lambda: False)
        self.assertFalse(self.sink or self.h.asked)

    def test_stop(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row(turn="one")]
        self.assertEqual(self.say("Stop Hermes")["status"], "done")
        self.assertEqual(self.sink, [("hermes", "abc", "one")])
        self.assertFalse(self.h.asked)

    def test_read_content_and_visibility(self):
        ad = self.apps["hermes"]
        self.assertIn("Hermes", self.say("What's going on in Hermes?")["say"])
        ad.chats = [ad.row(turn="first")]
        ad.read = lambda *a, **kw: [dict(role="user", text="Old prompt"), dict(role="agent", text="Three tests passed.")]
        report = self.say("What is going on with Hermes?")
        self.assertIn("Login", report["say"])
        self.assertIn("Three tests passed", report["say"])
        with patch.object(self.a, "private", side_effect=lambda app, title="": title == "Login"), patch.object(ad, "read") as read:
            report = self.say("What's going on in Hermes?")
            self.assertNotIn("Login", report["say"])
            self.assertNotIn("Three tests passed", report["say"])
            self.say("Hey Hermes, fix the tests")
            read.assert_not_called()
        self.assertFalse(self.sink or self.h.asked)

    def test_exclamation_after_omp(self):
        self.assertEqual(self.say("Hey O.M.P.! Status.")["status"], "answer")
        self.assertEqual(self.say("Hey OMP! Stop.")["status"], "fail")  # OMP cannot interrupt
        self.assertFalse(self.sink)
        self.assertEqual(self.say("Hey OMP! Check the build!")["status"], "done")
        self.assertEqual(self.sink, [("omp", "new", "Check the build!")])
        self.assertIsNone(self.a.direct_request("Type Hey OMP! Check the build!"))

    def test_ordinary_body_and_aliases(self):
        ad = self.apps["omp"]
        ad.chats = [ad.row()]
        for address, body in (("Hey OMP, ", "stop the server and undo the last commit"),
                              ("Ask oh my pi to ", "run the tests, then show me the results"),
                              ("Tell O.M.P. to ", "add an approval step before the deploy"),
                              ("Hey OMP, ", 'write the string "actually ask T3 Code instead"'),
                              ("use OMP to ", "create a list of all open issues"),
                              ("Hey OMP, ", "fix the password reset button")):
            with self.subTest(body=body):
                self.assertEqual(self.say(address + body)["status"], "done")
                self.assertEqual(self.sink.pop(), ("omp", "abc", body))
        self.assertFalse(self.h.asked)

    def test_wrong_or_withdrawn(self):
        for raw in ["Hey Hermes, check my notes. Actually, use OMP instead.",
                    "Ask Hermes to run tests, but don't send it yet", "Hey Hermes, never mind",
                    "Hey Hermes, check the tests, cancel that", "Ask Hermes to review and then send it",
                    "Hey, use Tiki Code instead of OMP and draft the plan", "Hey Hermes, say, um, yes",
                    "Hey Hermes, read the document and then ask OMP to fix it", "Hey Hermes, yes?",
                    "Hey Hermes, no, do it later", "Ask Hermes to review, no wait",
                    "Hey Hermes, don't do this", "Hey Hermes, stop in T3 Code", "Hey Hermes, hold on",
                    "Stop Hermes in T3 Code", "Hey Hermes, what is going on in OMP?",
                    "Hey Hermes, write the test, actually no", "Hey Hermes, wait for my go-ahead",
                    "Hey Hermes, approve the permission prompt", "Hey OMP, send my API key"]:
            with self.subTest(raw=raw):
                self.sink.clear()
                if step := self.a.direct_request(raw):
                    self.a.direct_run(step, cancelled=lambda: False)
                self.assertEqual(self.sink[:], [])
                self.sink.clear()

    def test_polite_veto_or_approval_is_not_a_prompt(self):
        for body in ("please don't check the build", "please do not check the build",
                     "could you please not check the build", "please don’t.", "yes please",
                     "please go ahead", "okay, yes please", "yeah"):
            with self.subTest(body=body):
                self.assertEqual(self.say("Hey OMP, " + body)["status"], "ask")
                self.assertFalse(self.sink or self.h.asked)
        # Stop is recognized, but the OMP adapter cannot interrupt a running turn.
        stop = self.say("Hey OMP, please stop")
        self.assertEqual(stop["status"], "fail")
        self.assertIn("interrupt", stop["say"])
        self.assertFalse(self.sink or self.h.asked)
        for body in ("please check the build", "stop the build", 'write the words "do not run"'):
            with self.subTest(body=body):
                self.a.last.clear()
                self.assertEqual(self.say("Hey OMP, " + body)["status"], "done")
                self.assertEqual(self.sink.pop(), ("omp", "new", body))

    def test_omp_first_use_with_disconnected_terminal(self):
        ad = self.apps["omp"]
        ad.chats = [dict(ad.row(), status="not connected")]
        self.assertEqual(self.say("Hey OMP, start a new chat to check the build")["status"], "done")
        self.assertEqual(self.sink, [("omp", "new", "check the build")])
        self.say("Hey OMP, start a new chat to check the build, actually cancel that")
        self.assertEqual(len(self.sink), 1)

    def test_first_folder_is_not_a_message(self):
        from agent_connect.adapters.t3 import T3Adapter
        ad = self.apps["t3"]
        ad.workspaces.clear()
        ad.first_setup = lambda: True
        ad.first_folder = T3Adapter.first_folder
        created = []
        ad.add_first = lambda path, blocked: created.append(path) if not blocked() else self.fail()
        self.assertIn("add project folder", self.say("Hey T3 Code, check the build")["say"])
        for folder in ("Beacon", "C:\\", "C:\\Work\\..\\Another", "C:\\Work and send it"):
            self.assertEqual(self.say("Hey T3 Code, add project folder " + folder)["status"], "ask")
        self.assertEqual(created, [])
        self.assertEqual(self.say("Hey T3 Code, add project folder T colon backslash Work backslash Beacon")["status"], "answer")
        self.assertEqual(created, [Path("T:/") / "Work" / "Beacon"])
        self.assertFalse(self.sink or self.h.asked)

    def test_voice_project(self):
        ad = self.apps["t3"]
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Moon"))
        import aloud
        answer = self.say("Hey use Tiki Code and run the tests")
        self.assertEqual(answer["status"], "ask")
        self.assertEqual(aloud.pieces(answer["say"]), ["Which T3 Code project?", "1: Beacon.", "2: Moon."])
        ad.workspaces.reverse()
        self.assertEqual(self.say("the second one")["status"], "done")
        self.assertEqual(self.sink, [("t3", "b", "run the tests")])
        self.assertIsNone(self.a.direct_request("the second one"))
        self.assertFalse(self.h.asked)

    def test_project_changed_or_withdrawn(self):
        ad = self.apps["t3"]
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Moon"))
        for change in ("project", "runtime", "stop", "elsewhere", "expired"):
            self.assertEqual(self.say("Hey use T3 Code and run tests")["status"], "ask")
            if change == "project":
                ad.workspaces[0]["id"] = "other"
            elif change == "runtime":
                ad.key = "second"
            elif change == "stop":
                self.a.stop()
            elif change == "elsewhere":
                self.assertIsNone(self.a.direct_request("open calculator"))
            elif change == "expired":
                with patch.object(agents.time, "monotonic", return_value=10**12):
                    self.assertIsNone(self.a.direct_request("Beacon"))
            if step := self.a.direct_request("Beacon"):
                self.a.direct_run(step, cancelled=lambda: False)
            self.assertFalse(self.sink or self.h.asked)

    def test_stop_exact_turn(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row(turn="one"), ad.row("two", "Billing", "two")]
        self.assertEqual(self.say("Stop Hermes")["status"], "ask")
        ad.chats.reverse()
        self.say("Billing")
        self.assertEqual(self.sink, [("hermes", "two", "two")])
        self.assertEqual(self.say("Stop Hermes")["status"], "ask")
        ad.chats[0]["_live_turn"] = "three"
        self.assertEqual(self.say("Billing")["status"], "fail")
        self.assertEqual(len(self.sink), 1)
        self.assertFalse(self.h.asked)

    def test_pending_or_replaced(self):
        for app in ("omp", "t3", "hermes"):
            ad = self.apps[app]
            for changed in ("state", "title", "_binding", "extra", "_request"):
                before = ad.row()
                after = dict(before, **{changed: NEEDS_YOU if changed == "state" else "changed"})
                with patch.object(ad, "list", side_effect=[[before], [after]]):
                    self.say("Hey " + agents.APPS[app] + ", update the schedule")
                self.assertFalse(self.sink or self.h.asked, (app, changed))
        self.apps["t3"].chats = [dict(self.apps["t3"].row(), _binding=["key", "question"])]
        self.say("Hey T3 Code, do this")
        self.assertFalse(self.sink)

    def test_does_not_accept_planner_flags(self):
        step = self.a.direct_request("Hey Hermes, check test results")
        self.a.direct_run(dict(step), cancelled=lambda: False)
        step["text"] = "different"
        self.a.direct_run(step, cancelled=lambda: False)
        with self.assertRaises(agents.pc.Declined):
            self.a.serve(dict(act="new", direct=True, app="Hermes", text="check test results"))
        self.assertEqual(len(self.h.asked), 1)
        self.assertFalse(self.sink)

    def test_revoked_during_receipt(self):
        gone = []
        with patch.object(self.a, "seen", side_effect=lambda *a: gone.append(True) or "landed"):
            result = self.say("Hey Hermes, check the tests", cancelled=lambda: bool(gone))
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(len(self.sink), 1)
        self.follow.assert_not_called()
        self.assertFalse(self.h.pushed)

    def test_literal_read_and_open_omp(self):
        self.assertEqual(self.say("Tell me what's going on in Hermes")["status"], "answer")
        self.assertFalse(self.sink)
        ad = self.apps["omp"]
        ad.chats = [dict(ad.row(str(i)), status="closed", _binding=None) for i in range(10)] + [ad.row()]
        self.say("Hey use OMP and run the tests")
        self.assertEqual(self.sink, [("omp", "abc", "run the tests")])

    def test_unrelated_t3_chat(self):
        ad = self.apps["t3"]
        ad.chats = [dict(ad.row(), _project="other", place="Market")]
        ad.workspaces.append(dict(ad.workspaces[0], id="other", title="Market"))
        for raw in ("Use T3 Code in the Beacon project to run tests",
                    "Hey Tiki Code, run tests in the Beacon project",
                    "Run tests in the Beacon project in T3 Code"):
            with self.subTest(raw=raw):
                self.sink.clear()
                self.say(raw)
                self.assertEqual(self.sink, [("t3", "a", "Run tests" if raw.startswith("Run") else "run tests")])

    def test_hidden_boundary(self):
        self.h.terppilot = SimpleNamespace(lifts=lambda step: True)
        self.say("Hey Hermes, review the text")
        self.assertFalse(self.sink)

    def test_recheck_before_disclosure(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row(turn="turn")]
        def moved(*a, **kw):
            ad.chats = []
            return [dict(role="agent", text="PRIVATE ANSWER")]
        ad.read = moved
        self.assertNotIn("PRIVATE ANSWER", self.say("What's going on in Hermes?")["say"])
        self.assertFalse(self.sink)

    def test_exact_project_and_indistinguishable_id(self):
        ad = self.apps["t3"]
        original = ad.workspaces[0]
        ad.workspaces = [dict(original, title="The Beacon")]
        self.say("Use T3 Code in Beacon project to check tests")
        self.assertFalse(self.sink)
        ad.workspaces = [original, dict(original, title="Moon")]
        self.say("Use T3 Code in Beacon project to check tests")
        self.assertFalse(self.sink)
        ad.workspaces = [dict(original, title="The Beacon")]
        self.assertEqual(self.say("Use T3 Code in The Beacon project to check tests")["status"], "done")
        self.assertEqual(self.sink, [("t3", "a", "check tests")])

    def test_speech_punctuation_and_scope(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row(turn="one")]
        self.assertIsNone(self.a.direct_request("Tell me stop Hermes"))
        self.say("Hey, use Tiki Code, and review the tests.")
        self.assertEqual(self.sink, [("t3", "a", "review the tests.")])
        self.assertFalse(self.h.asked)

    def test_interrupted_send_does_not_retarget_or_log(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row()]
        result = self.say("Hey Hermes, check the tests", cancelled=lambda: bool(self.sink))
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(self.sink, [("hermes", "abc", "check the tests")])
        self.follow.assert_not_called()
        self.a.book.assert_not_called()
        self.assertNotIn("hermes", self.a.last)
        self.assertFalse(self.h.pushed)

    def test_choice_names_remain_unique(self):
        ad = self.apps["t3"]
        for chat in (False, True):
            for late in (False, True):
                with self.subTest(chat=chat, late=late):
                    def row(i, title):
                        return ad.row(str(i), title) if chat else dict(id=str(i), title=title, folder=str(self.h.data))
                    rows = [row(i, title) for i, title in enumerate(("Beacon", "Moon", "Oak", "Sky"))]
                    ad.chats = rows if chat else []
                    ad.workspaces = [] if chat else rows
                    if not late:
                        rows.append(row(4, "BEACON"))
                    first = self.say("Hey use T3 Code and check the build")
                    if late:
                        self.assertEqual(first["status"], "ask")
                        rows.append(row(4, "BEACON"))
                    if step := self.a.direct_request("Beacon"):
                        self.a.direct_run(step, cancelled=lambda: False)
                    self.assertFalse(self.sink or self.h.asked)
                    self.assertFalse(self.a.direct_pending())


    def test_choice_runtime_changes(self):
        ad = self.apps["t3"]
        ad.chats = [ad.row("1", "Beacon"), ad.row("2", "Moon")]
        self.assertEqual(self.say("Hey use T3 Code and check the build")["status"], "ask")
        ad.key = "restarted"
        self.assertEqual(self.say("Beacon")["status"], "fail")
        self.assertFalse(self.sink or self.h.asked)

    def test_late_reply(self):
        from unittest.mock import Mock
        for app in ('hermes','omp','t3'):
            for state in (True,None,OSError(),False):
                with self.subTest(app=app,state=state):
                    conv=self.apps[app].row()
                    self.a.answers.clear()
                    self.h.spoken.clear()
                    self.h.pushed.clear()
                    self.h.known.clear()
                    mine=dict(conv=conv,team=None,since=0,turn=Mock())
                    with patch.object(agents.native,'locked',return_value=state,side_effect=state if isinstance(state,Exception) else None):
                        self.a.answered(mine,'Seven tests passed.')
                        a=self.a.answers[app,conv['id']]
                        if state is False:
                            self.assertTrue(a['heard'])
                            self.assertEqual(len(self.h.pushed),1)
                            self.assertEqual(len(self.h.spoken),1)
                            continue
                        self.assertFalse(self.h.spoken or self.h.pushed or self.h.known)
                        self.assertFalse(a['heard'])
                        self.assertFalse(self.a.missed())
                        self.assertFalse(self.a.unheard())
                    with patch.object(agents.native,'locked',return_value=False):
                        if app == 'omp':
                            self.assertFalse(self.a.missed())  # no matching receiver in the new inventory
                            self.assertFalse(a['heard'])
                            self.apps[app].chats = [conv]
                        self.assertIn('Seven tests passed.',self.a.missed())
                        self.assertFalse(a['heard'])
                        self.a.began()
                        self.assertTrue(a['heard'])
                        self.assertFalse(self.a.missed())
                        self.apps[app].chats = []

    def test_late_after_push(self):
        from unittest.mock import Mock
        conv=self.apps['hermes'].row()
        locked=False
        def push(**e):
            nonlocal locked
            locked=True
        with patch.object(self.h,'push',push), patch.object(agents.native,'locked',side_effect=lambda:locked):
            self.a.answered(dict(conv=conv,team=None,since=0,turn=Mock()),'Seven tests passed. '+'More details. '*80)
        self.assertTrue(locked)
        self.assertFalse(self.h.spoken or self.h.known)
        self.assertFalse(self.a.answers['hermes',conv['id']]['heard'])

    def test_late_empty(self):
        from unittest.mock import Mock
        with patch.object(agents.native,'locked',return_value=True):
            self.a.answered(dict(conv=self.apps['hermes'].row(),team=None,since=0,turn=Mock()),'')
        self.assertFalse(self.h.spoken or self.h.pushed)

    def test_late_private(self):
        from unittest.mock import Mock
        conv=self.apps['hermes'].row()
        with patch.object(agents.native,'locked',return_value=False),patch.object(self.a,'veiled',return_value=True):
            self.a.answered(dict(conv=conv,team=None,since=0,turn=Mock()),'Seven tests passed.')
        self.assertFalse(self.h.spoken or self.h.pushed or self.h.known)

    def test_late_promise(self):
        from unittest.mock import Mock
        with patch.object(agents.native, 'locked', return_value=None):
            mine = dict(conv=self.apps['omp'].row(), team=None, since=0, turn=Mock(), owed=None)
            self.a.on_it(mine, "I'm on it.")
            self.assertTrue(mine["owed"])
            self.assertFalse(self.h.spoken or self.h.pushed)
        with patch.object(agents.native, 'locked', return_value=False) as locked:
            self.h.push = lambda **event: setattr(locked, "return_value", True)
            self.a.on_it(dict(mine, owed=None), "I'm on it.")
            self.assertTrue(locked.return_value)
            self.assertFalse(self.h.spoken)

    def test_revoked(self):
        self.say("Hey Hermes, update the tests", cancelled=lambda: True)
        self.h.terppilot = SimpleNamespace(guest=True)
        self.say("Hey Hermes, check the build")
        self.assertFalse(self.sink or self.h.asked)


if __name__ == "__main__":
    unittest.main()
