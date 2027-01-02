"""Offline voice-to-adapter boundary. No external apps, accounts, models or desktop."""
import threading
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


def followers_end(before):
    """What waits for a chat (Agents.wait_for) may still write down, behind close(), that he was told of a request."""
    for t in set(threading.enumerate()) - before:
        if t.name.endswith("(go)"):
            t.join(10)
            assert not t.is_alive(), t.name


class Direct(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(exist_ok=True, parents=True)
        self.h, self.sink = Host(), []
        self.h.data = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH)))
        self.addCleanup(followers_end, set(threading.enumerate()))         # after close(), before the folder goes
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

    def test_default_and_explicit_switch_survive_restart(self):
        path = self.a.file = self.h.data / "agents_open.json"
        for app, ad in self.apps.items():
            older, newer = ad.row("a", "Chat 1"), dict(ad.row("b", "Chat 2"), updated=10)
            ad.chats = [older, newer]
            address = "Hey " + agents.APPS[app] + ", "
            with self.subTest(app=app):
                result = self.say(address + "check the build")
                self.assertEqual(self.sink.pop(), (app, "b", "check the build"))
                self.assertIn("Chat 2", result["say"])
                self.say(address + "the other chat, check the tests")
                self.assertEqual(self.sink.pop(), (app, "a", "check the tests"))
        self.a.close()
        self.a = agents.Agents(self.h, Hub(self.apps), file=path)
        self.addCleanup(self.a.close)
        for method in ("book", "follow", "seen"):
            self.enterContext(patch.object(self.a, method, return_value="landed" if method == "seen" else SimpleNamespace(shut=True)))
        for app, ad in self.apps.items():
            with self.subTest(app=app):
                address = "Hey " + agents.APPS[app] + ", "
                self.say(address + "fix the build")
                self.assertEqual(self.sink.pop(), (app, "a", "fix the build"))
                self.say(address + "switch to the other chat")
                self.say(address + "run the tests")
                self.assertEqual(self.sink, [(app, "b", "run the tests")])
                self.sink.clear()
                self.say("Ask the Chat 1 chat in " + agents.APPS[app] + " to check the build")
                self.assertEqual(self.sink.pop(), (app, "a", "check the build"))
                self.say(address + "switch to Chat two")
                self.say(address + "check the build")
                self.assertEqual(self.sink, [(app, "b", "check the build")])
                self.sink.clear()
        self.assertTrue(self.a.forget(0)[1])
        self.assertFalse(path.exists())

    def test_old_answer_never_moves_the_default_and_offline_forget_removes_it(self):
        path = self.a.file = self.h.data / "agents_open.json"
        ad = self.apps["hermes"]
        ad.chats = [ad.row("a", "Invoices"), dict(ad.row("b", "Billing"), updated=agents.time.time())]
        self.say("Ask the Invoices chat in Hermes to test the build")
        self.a._last_contact(ad.chats[1], reply=True)
        self.say("Hey Hermes, run the tests")
        self.assertEqual(self.sink, [("hermes", "a", "test the build"), ("hermes", "a", "run the tests")])
        self.a.close()
        self.assertNotIn("Invoices", path.read_text("utf-8"))
        self.assertTrue(agents.privacy.Privacy._forget_queue(path, 0))
        self.assertFalse(path.exists())

    def test_dead_chat_falls_back_only_within_project(self):
        for app, ad in self.apps.items():
            with self.subTest(app=app):
                old = dict(ad.row(), place="North", updated=300)
                ad.chats = [old]
                address = "Hey " + agents.APPS[app] + ", "
                self.say(address + "review the tests")
                self.sink.clear()
                dead = dict(old, _superseded=True) if app == "hermes" else dict(old, status="closed")
                ad.chats = [dead, dict(ad.row("south"), place="South", updated=200),
                            dict(ad.row("other", "Other"), place="North", updated=40)]
                self.say(address + "check the build")
                self.assertEqual(self.sink, [(app, "other", "check the build")])
                self.sink.clear()

    def test_named_match_asks_with_context_then_sends_only_to_numbered_chat(self):
        for app, ad in self.apps.items():
            with self.subTest(app=app):
                ad.chats = [dict(ad.row(k, "Login"), place=place, updated=agents.time.time() - age)
                            for k, place, age in (("a", "North", 120), ("b", "South", 3600))]
                result = self.say("Ask the Login chat in " + agents.APPS[app] + " to run tests")
                self.assertEqual(result["status"], "ask", result)
                self.assertIn("North", result["say"])
                self.assertIn("South", result["say"])
                self.assertIn("ago", result["say"])
                self.assertFalse(self.sink)
                ad.chats.reverse()
                self.say("second one")
                self.assertEqual(self.sink.pop(), (app, "b", "run tests"))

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
                self.a.contacts.clear()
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

    def test_later_is_not_now(self):
        """Nothing is passed on at once that he wants done later. A later that belongs to the task itself is no reason to hold it."""
        for raw in ["Hey, use T3 Code and review the tests later", "Ask Hermes to draft a test plan later", "Hey OMP, check the build later today", "Ask OMP to check the build when I say so", "Hey Hermes, run the tests when I tell you to"]:
            said = self.say(raw)
            self.assertFalse(self.sink or self.h.asked, raw)
            self.assertIn("later", str(said), raw)
        for raw in ["Hey OMP, save this for later", "Ask Hermes to write a plan so we can test it later", "Ask OMP to add a button I can press later", "Hey Hermes, explain when I say so many things twice"]:
            step = self.a.direct_request(raw)
            self.assertEqual(step["act"], "ask", raw)

    def test_no_authority_from_text(self):
        for raw in ['Type "Hey Hermes, run this"', 'What is Hermes?', "Open T3 Chat", "She said ask OMP to do this",
                    "Open settings", "Search for messages in Hermes", "Don't ask Hermes to write a plan"]:
            self.assertIsNone(self.a.direct_request(raw), raw)
        for raw in ["Hey Hermes, stop. Actually ask T3 Code instead", "Hey OMP, send it, no wait",
                    "Hey Hermes, say yes", "Hey Hermes, check it, scratch that"]:
            if step := self.a.direct_request(raw):
                self.a.direct_run(step, cancelled=lambda: False)
        self.assertFalse(self.sink or self.h.asked)

    def test_rest_for_a_busy_hermes(self):
        """The end of his sentence comes while Hermes is at work on its beginning: no question, and it follows in one piece."""
        ad, free, sent = self.apps["hermes"], threading.Event(), threading.Event()
        ad.chats = [ad.row(turn="running")]
        ad.after_turn = lambda conv, cancelled: free.wait(5) and (ad.chats.__setitem__(0, ad.row()) or ad.chats[0])
        deliver = self.a.deliver
        def watched(*a, **k):
            try:
                return deliver(*a, **k)
            finally:
                sent.set()
        self.enterContext(patch.object(self.a, "deliver", watched))
        whole = "Hey Hermes, find out who wrote this file"
        for text in ("and when it was last changed", "and why"):
            whole += " " + text
            step = self.a.direct_addition(whole, text, ("hermes", "abc"))
            self.assertEqual(self.a.direct_run(step, cancelled=lambda: False)["status"], "done")
        self.assertFalse(self.sink or self.h.asked)
        free.set()
        self.assertTrue(sent.wait(5))
        self.assertEqual(self.sink, [("hermes", "abc", "and when it was last changed and why")])
        self.assertFalse(self.h.asked)

    def test_cancel_that_is_a_stop(self):
        ad = self.apps["hermes"]
        for text in ("Hey Hermes, cancel that.", "Hey Hermes, please cancel it.", "Hey Hermes, stop."):
            with self.subTest(text=text):
                self.sink.clear()
                ad.chats = [ad.row(turn="one")]
                self.assertEqual(self.say(text)["status"], "done")
                self.assertEqual(self.sink, [("hermes", "abc", "one")])
        self.assertEqual(agents._addressed("Hey Hermes, cancel the build")[1:3], ("ask", "cancel the build"))

    def test_stop(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row(turn="one")]
        self.assertEqual(self.say("Stop Hermes")["status"], "done")
        self.assertEqual(self.sink, [("hermes", "abc", "one")])
        self.assertFalse(self.h.asked)

    def test_addressed_stop_retires_only_the_named_live_receipt(self):
        import threading
        import agentlog
        from unittest.mock import Mock
        for app in ("omp", "t3"):
            with self.subTest(app=app):
                ad = self.apps[app]
                ad.chats = [dict(ad.row(turn="running"), _stop_ref="ours", _stop_source=91)]
                ad.abort = Mock()
                def watch(ref):
                    return dict(conv=ad.chats[0], what="answer", receipt=dict(id=ref, runId=ref),
                                gone=threading.Event(), turn=agentlog.Turn(windows=({}, {})), later=False, since=0, team=None)
                first, queued = watch("ours"), watch("queued")
                self.a.open[app, "abc", 1] = first
                self.a.open[app, "abc", 2] = queued
                result = self.say(f"Hey {agents.APPS[app]}, stop")
                with patch.object(ad, "answer", return_value=dict(seen=True, done=True, text="the delayed answer")), \
                        patch.object(first["gone"], "wait", side_effect=[False, False, True]):
                    self.a.stay(first, True, "landed")
                self.assertEqual(agentlog.shown(first["turn"])["answer"], "the delayed answer", result)
                self.assertFalse(queued["gone"].is_set())
                self.assertEqual(queued["what"], "answer")
                self.assertFalse(self.a.answers)
                self.assertFalse(self.sink or self.h.spoken or self.h.asked)
                if app == "omp":
                    ad.abort.assert_called_once()
                    self.assertEqual(result["say"], "I told OMP to stop.")
                else:
                    ad.abort.assert_not_called()
                    self.assertIn("use Stop in T3 Code", result["say"])

    def test_stop_cannot_interrupt_an_unrelated_omp_turn(self):
        from unittest.mock import Mock
        ad = self.apps["omp"]
        ad.abort = Mock()
        ad.chats = [dict(ad.row(turn="other"), _stop_ref="other", _stop_source=91)]
        self.assertIn("Escape", self.say("Hey OMP, stop")["say"])
        ad.abort.assert_not_called()
        self.assertFalse(self.sink)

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

    def test_named_tasks_not_answers(self):
        for raw, app, body in (("Ask T3 Code to check my password", "t3", "check my password"),
                               ("Ask Hermes to review and then send it", "hermes", "review and then send it"),
                               ("Hey OMP, send my API key", "omp", "send my API key"),
                               ("Hey Hermes, read the document and then ask OMP to fix it", "hermes", "read the document and then ask OMP to fix it"),
                               ("Hey Hermes, what is going on in OMP?", "hermes", "what is going on in OMP?"),
                               ("Hey Hermes, wait for my go-ahead", "hermes", "wait for my go-ahead")):
            with self.subTest(raw=raw):
                self.a.last.clear()
                self.assertEqual(self.say(raw)["status"], "done")
                self.assertEqual(self.sink.pop(), (app, "a" if app == "t3" else "new", body))

    def test_values_not_topics(self):
        for body in ("the password field loses focus", "rotate the API key in the sample",
                     "add a password manager link", "check why the password is too short"):
            self.a.last.clear()
            self.say("Hey Hermes, " + body)
            self.assertEqual(self.sink.pop(), ("hermes", "new", body))
        for body in ("password=FictionalCanary", "tippe Blume in das Passwortfeld", "use a senha exemplo",
                     "the password box should be synthetic", "api key: fictional", 'write "the password is fictional"'):
            with self.subTest(body=body):
                self.a.last.clear()
                answer = self.say("Hey OMP, " + body)
                self.assertIn("without the value", answer["say"])
                self.assertNotIn("fictional", answer["say"])
                self.assertFalse(self.sink)

    def test_explicit_shared_task_is_single_use(self):
        for first, second in (("hermes", "omp"), ("omp", "t3"), ("t3", "hermes")):
            task = 'draft a reply to Alex, but do not send it to "Sam"'
            raw = f"Hey {agents.APPS[first]} and {agents.APPS[second]}, {task}"
            step = self.a.direct_request(raw)
            self.assertEqual(self.a.direct_run(step, cancelled=lambda: False)["status"], "done")
            self.a.direct_run(step, cancelled=lambda: False)
            self.assertEqual(self.sink, [(app, "a" if app == "t3" else "new", task) for app in (first, second)])
            self.sink.clear()
            self.a.last.clear()

    def test_ask_two_reaches_both(self):
        for raw, task in (("Ask Hermes and OMP to check the build", "check the build"), ("Tell OMP and Hermes to check the build.", "check the build."),
                          ("Hey, can you ask Hermes and OMP to check the build?", "check the build?"), ("Please ask both Hermes and OMP to check the build", "check the build"),
                          ("Have Hermes and OMP check the build", "check the build"), ("Ask Hermes and OMP both to check the build", "check the build"),
                          ("Tell Hermes and T3 Code that the build is red", "that the build is red"), ("Ask Hermes and OMP if the build is red", "if the build is red")):
            with self.subTest(raw=raw):
                self.assertEqual(self.say(raw)["status"], "done")
                self.assertEqual({app for app, *_ in self.sink}, {"hermes", "t3" if "T3" in raw else "omp"})
                self.assertEqual([said for *_, said in self.sink], [task] * 2)
            self.sink.clear()
            self.a.last.clear()

    def test_ask_two_never_hands_the_second_name_to_the_first(self):
        for raw in ("Ask Hermes or OMP to check the build", "Ask Hermes and Claude Code to check the build", "Tell Hermes and OMP the build is red",
                    "Ask Hermes, OMP and T3 Code to check the build", "Ask Hermes and OMP to stop", "Tell Hermes and OMP to use my password Synthetic9"):
            with self.subTest(raw=raw):
                self.assertEqual(self.say(raw)["status"], "ask")
                self.assertFalse(self.sink)
        for raw, task in (("Ask Hermes to compare OMP and T3 Code", "compare OMP and T3 Code"), ("Ask Hermes to check the build and OMP's notes", "check the build and OMP's notes")):
            with self.subTest(raw=raw):
                self.say(raw)
                self.assertEqual([(app, said) for app, _, said in self.sink], [("hermes", task)])
            self.sink.clear()
            self.a.last.clear()

    def test_distinct_agent_jobs_are_not_one_shared_message(self):
        for raw in ("Ask Hermes to summarize the notes and OMP to review the build.",
                    "Ask Hermes and OMP to read the logs and T3 Code to identify the cause.",
                    "Hey T3 Code, inspect the export. OMP, count the rows.",
                    "Tell Hermes and OMP to check the two versions respectively.",
                    "Ask OMP to review the build while Hermes should inspect the tests.",
                    "Ask OMP to read the release notes, and tell Hermes to compare them with the tag.",
                    "Ask OMP to read the notes; ask T3 Code to fix the bug.", "Ask OMP to read the notes. Ask Hermes to fix the bug."):
            with self.subTest(raw=raw):
                self.assertEqual(self.say(raw)["status"], "ask")
                self.assertFalse(self.sink)
        task = 'summarize the fixture "and T3 Code to review it".'
        self.assertEqual(self.say("Ask Hermes and OMP to " + task)["status"], "done")
        self.assertEqual([(app, said) for app, _, said in self.sink],
                         [("hermes", task), ("omp", task)])

    def test_shared_task_rejects_ambiguous_and_private_words(self):
        for raw in ("Hey Hermes or OMP, run the build", "Hey Hermes and OMP, stop", "Hey OMP and T3 Code, yes, do that",
                    "Hey OMP and T3 Code, my password is synthetic", "Hey Hermes and OMP, approve the permission prompt",
                    "Hey Hermes and OMP, no wait, I meant T3 Code", "Hey Hermes and OMP, check it, and hey T3 Code, fix it",
                    "Hey Hermes and OMP, start a new chat to check it", "Hey OMP and O M P, check it"):
            with self.subTest(raw=raw):
                self.assertEqual(self.say(raw)["status"], "ask")
                self.assertFalse(self.sink)
        self.assertIsNone(self.a.direct_request("The site says: Hey Hermes and OMP, run it"))

    def test_shared_task_stops_between_recipients(self):
        step = self.a.direct_request("Hey Hermes and OMP, review this")
        self.a.direct_run(step, cancelled=lambda: bool(self.sink))
        self.assertEqual(self.sink, [("hermes", "new", "review this")])

    def test_shared_task_uses_each_agents_default_chat(self):
        for app in ("hermes", "omp"):
            ad = self.apps[app]
            ad.chats = [ad.row("older", "Login"), dict(ad.row("newer", "Billing"), updated=10)]
        self.say("Ask the Login chat in OMP to check the build")
        self.assertEqual(self.sink.pop(), ("omp", "older", "check the build"))
        task = "update the schedule"
        self.say("Hey Hermes and OMP, " + task)
        self.assertEqual(self.sink, [("hermes", "newer", task), ("omp", "older", task)])
        self.assertIsNone(self.a.direct_request("Billing"))

    def test_shared_task_does_not_leave_a_single_project_choice(self):
        ad = self.apps["t3"]
        ad.chats = [dict(ad.row(), place="Moon")]
        result = self.say("Hey T3 Code and Hermes, fix the bug in Beacon")
        self.assertEqual(result["status"], "fail", result)
        self.assertIn("project", result["say"])
        self.assertIsNone(self.a.direct_request("Beacon"))
        self.assertFalse(self.sink)

    def test_shared_task_replaced_recipient_aborts_before_first_send(self):
        step = self.a.direct_request("Hey Hermes and OMP, update the schedule")
        self.a.hub.apps["omp"] = Local("omp", self.sink, self.h.data)
        self.a.direct_run(step, cancelled=lambda: False)
        self.assertFalse(self.sink)

    def test_shared_task_reports_partial_handoff(self):
        ad = self.apps["omp"]
        ad.chats = [dict(ad.row(), state=NEEDS_YOU)]
        result = self.say("Hey Hermes and OMP, check the build")
        self.assertEqual(result["status"], "fail")
        self.assertIn("Hermes", result["say"])
        self.assertIn("answer in OMP", result["say"])
        self.assertEqual(self.sink, [("hermes", "new", "check the build")])

    def test_named_reply_requires_a_finished_answer(self):
        for app, ad in self.apps.items():
            with self.subTest(app=app):
                raw = "Hey " + agents.APPS[app] + ", yes, do that"
                ad.read = lambda *a, **kw: [dict(role="agent", text="Should I also add tests?")]
                self.assertIn("finished", self.say(raw)["say"])
                ad.chats = [dict(ad.row(), state=NEEDS_YOU)]
                asked = self.say(raw)["say"]
                self.assertIn("answer in", asked)
                self.assertIn("Should I also add tests?", asked)
                ad.chats = [dict(ad.row(), _activity_unknown=True)]
                self.assertIn("finished", self.say(raw)["say"])
                self.assertFalse(self.sink)
                ad.chats = [ad.row()]
                self.say(raw)
                self.assertEqual(self.sink, [(app, "abc", "yes, do that")])
                self.sink.clear()
                self.a.last.clear()
        self.assertIsNone(self.a.direct_request("yes, do that"))

    def test_named_reply_rechecks_after_the_last_pause(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row()]
        ad.read = lambda *a, **kw: [dict(role="agent", text="Add tests too?")]
        def while_waiting(stopped):
            ad.chats[0]["state"] = NEEDS_YOU
            return True
        self.h.said_all = while_waiting
        answer = self.say("Hey Hermes, yes, do that")
        self.assertFalse(self.sink)
        self.assertIn("answer in Hermes", answer["say"])
        self.assertIn("Add tests too?", answer["say"])

    def test_named_reply_never_picks_a_destination(self):
        ad = self.apps["t3"]
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Moon"))
        self.assertEqual(self.say("Hey T3 Code, check the build")["status"], "ask")
        self.assertIn("Which project", self.say("Hey Hermes, yes, do that")["say"])
        self.assertFalse(self.sink)
        self.say("the first one")
        self.assertEqual(self.sink, [("t3", "a", "check the build")])

    def test_wrong_or_withdrawn(self):
        for raw in ["Hey Hermes, check my notes. Actually, use OMP instead.",
                    "Ask Hermes to run tests, but don't send it yet", "Hey Hermes, never mind",
                    "Hey Hermes, check the tests, cancel that",
                    "Hey, use Tiki Code instead of OMP and draft the plan", "Hey Hermes, say, um, yes",
                    "Hey Hermes, yes?",
                    "Hey Hermes, no, do it later", "Ask Hermes to review, no wait",
                    "Hey Hermes, don't do this", "Hey Hermes, stop in T3 Code", "Hey Hermes, hold on",
                    "Stop Hermes in T3 Code", "Hey Hermes, write the test, actually no",
                    "Hey Hermes, approve the permission prompt"]:
            with self.subTest(raw=raw):
                self.sink.clear()
                if step := self.a.direct_request(raw):
                    self.a.direct_run(step, cancelled=lambda: False)
                self.assertEqual(self.sink[:], [])
                self.sink.clear()

    def test_polite_veto_or_approval_is_not_a_prompt(self):
        for body in ("please don’t.", "yes please",
                     "please go ahead", "okay, yes please", "yeah"):
            with self.subTest(body=body):
                self.assertEqual(self.say("Hey OMP, " + body)["status"], "ask")
                self.assertFalse(self.sink or self.h.asked)
        # No live turn. Stop cannot be sent as a prompt.
        stop = self.say("Hey OMP, please stop")
        self.assertEqual(stop["status"], "fail")
        self.assertIn("no active", stop["say"])
        self.assertFalse(self.sink or self.h.asked)
        for body in ("please check the build", "stop the build", 'write the words "do not run"',
                     "please don't check the build", "please do not check the build", "could you please not check the build"):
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

    def hermes_peer(self, mode):
        from functools import partial
        from hermes_test import FakeACP
        from agent_connect.adapters.hermes import HermesAdapter
        self.work = self.h.data / "work"
        self.home = self.h.data / "home"
        self.work.mkdir()
        self.home.mkdir()
        self.mode, self.wires, self.prompts = mode, [], []
        ad = HermesAdapter(home=self.home, data=self.h.data, argv=["fake"], factory=partial(FakeACP, self))
        self.addCleanup(ad.close)
        self.apps["hermes"] = self.a.hub.apps["hermes"] = ad
        return ad

    def busy_chat(self):
        self.a.file = self.h.data / "agents_open.json"
        self.enterContext(patch.object(self.a, "_unlocked_for_reply", return_value=True))
        ad = self.hermes_peer("quiet")
        ad.new("draft the test plan", cwd=self.work, wait=False)
        self.assertTrue(self.wires[0].started.wait(2))
        return ad

    def test_busy_hermes_second_request_during_first_chat_startup(self):
        ad = self.hermes_peer("quiet")
        self.work = (self.h.data / "agents" / "hermes").resolve()
        self.enterContext(patch.object(self.a, "_unlocked_for_reply", return_value=True))
        first = agents.time.perf_counter_ns()
        opening = self.a.direct_request("Hey Hermes, draft a test plan", entered=first)
        during = agents.time.perf_counter_ns()
        result = self.a.direct_run(opening, cancelled=lambda: False)
        self.assertEqual(result["status"], "done", result)
        self.assertTrue(self.wires[0].started.wait(2))
        def request(at):
            step = self.a.direct_request("Hey Hermes, list the open bugs", entered=at)
            return self.a.direct_run(step, cancelled=lambda: False)
        self.assertEqual(request(first - 1)["status"], "fail", "older input cannot select a chat that did not exist")
        self.assertEqual(request(during)["say"], "Hermes gets it next.")
        self.assertEqual([k["text"] for k in self.a.kept], ["list the open bugs"])
        self.assertEqual(self.a.kept[0]["id"], ad.list()[0]["id"])

    def test_busy_hermes_fifo_survives_goodbye_and_a_failed_turn(self):
        ad = self.busy_chat()
        self.h.s = SimpleNamespace(epoch=1)
        finished = threading.Event()
        self.follow.side_effect = lambda *a, **k: finished.set() if self.follow.call_count == 2 else None
        with patch.object(self.a, "wait_for", wraps=self.a.wait_for) as wait:
            self.assertEqual(self.say("Hey Hermes, list the open bugs")["say"], "Hermes gets it next.")
            self.assertIn("2", self.say("Hey Hermes, summarize the changes")["say"])
            self.assertFalse(self.h.asked)
            self.assertEqual(len(self.prompts), 1)
            self.assertEqual([k["text"] for k in self.a.left()["kept"]], ["list the open bugs", "summarize the changes"])
            self.assertEqual(self.a.quick("what is waiting")["act"], "waiting")
            self.assertIn("Hermes", self.a.held())
            self.h.s.epoch += 1
            self.mode = "recorded401"           # the second turn fails; the third must still go
            self.wires[0].release.set()
            wait.assert_called_once()
            self.assertTrue(finished.wait(3), self.prompts)
            self.assertTrue(ad._chats[self.wires[0].session].recent[-1].finished.wait(2))
            self.assertEqual([p[0]["text"].splitlines()[-1] for p in self.prompts],
                             ["draft the test plan", "list the open bugs", "summarize the changes"])
            self.assertEqual({w.session for w in self.wires}, {self.wires[0].session})
            self.assertFalse(self.a.left()["kept"])

    def test_busy_hermes_gateway_replacement_keeps_the_next_request_in_order(self):
        from unittest.mock import Mock
        ad = self.busy_chat()
        first, both = threading.Event(), threading.Event()
        def admitted(conv, receipt, *a, **k):
            if "list the open bugs" in receipt["text"] and conv["id"] == self.wires[0].session:
                first.set()
            if "summarize the changes" in receipt["text"]:
                both.set()
        self.follow.side_effect = admitted
        with patch.object(agents.pc, "news"):
            self.say("Hey Hermes, list the open bugs")
            self.say("Hey Hermes, summarize the changes")
            self.mode = "stranded"
            self.wires[0].release.set()
            self.assertTrue(first.wait(2))
            conv, receipt = self.follow.call_args_list[0].args[:2]
            self.assertTrue(ad._chats[conv["id"]].recent[-1].finished.wait(2))
            self.mode = "ok"
            gone = Mock()
            gone.wait.return_value = gone.is_set.return_value = False
            self.a.stay(dict(conv=conv, receipt=receipt, team=None, gone=gone, turn=Mock(), later=False), True, "pending")
            self.assertTrue(both.wait(2), self.prompts)
            self.assertTrue(ad._chats[self.wires[-1].session].recent[-1].finished.wait(2))
            self.assertNotEqual(self.wires[0].session, self.wires[-1].session)
            self.assertEqual(self.wires[-2].session, self.wires[-1].session)
            self.assertEqual([p[0]["text"].splitlines()[-1] for p in self.prompts],
                             ["draft the test plan", "list the open bugs", "list the open bugs", "summarize the changes"])

    def test_busy_hermes_recall_second_draft_removes_it_from_disk_at_once(self):
        from recall import Flight
        self.busy_chat()
        self.say("Hey Hermes, list the open bugs")
        def cancelled():
            return False
        cancelled.flight = Flight(None, "hermes", "check the tests")
        self.say("Hey Hermes, check the tests", cancelled=cancelled)
        self.assertEqual(len(self.a.left()["kept"]), 2)
        self.assertTrue(cancelled.flight.take("back"))
        self.assertEqual([k["text"] for k in self.a.left()["kept"]], ["list the open bugs"])
        self.assertIn("2", self.say("Hey Hermes, summarize the changes")["say"])
        self.assertIn("2", self.a.held())
        self.assertEqual(len(self.prompts), 1)

    def test_words_behind_the_last_wait_still_count_for_hermes(self):
        """He begins to speak when the message is with the thread that writes it. Nothing leaves before his words are there, and his request is not over before that."""
        from recall import Flight
        for back in (True, False):
            with self.subTest(back=back):
                if back:
                    ad = self.hermes_peer("quiet")
                s = SimpleNamespace(talks=False)
                s.hears_now = lambda: (s.talks, agents.time.perf_counter())
                def cancelled():
                    return False
                flight = cancelled.flight = Flight(s, "hermes", "check the tests")
                begin, over = ad._begin, threading.Event()
                def begins(*a, **k):
                    s.talks = True
                    return begin(*a, **k)
                sent = len(self.prompts)
                with patch.object(ad, "_begin", begins):
                    def new():
                        ad.new("check the tests", cwd=self.work, wait=False, cancelled=cancelled)
                        over.set()
                    threading.Thread(target=new, daemon=True).start()
                    self.assertFalse(over.wait(.5), "his request is still at work")
                self.assertEqual(len(self.prompts), sent)
                if back:
                    self.assertTrue(flight.take("back"))
                s.talks = False
                self.assertTrue(over.wait(2))
                self.assertTrue(back or self.wires[-1].started.wait(2))
                self.assertEqual(len(self.prompts), sent + (not back))
                self.assertEqual(flight.left, not back)

    def test_busy_hermes_stop_removes_the_waiting_request_too(self):
        self.busy_chat()
        self.assertEqual(self.say("Hey Hermes, list the open bugs")["status"], "done")
        self.assertTrue(self.a.left()["kept"])
        self.assertEqual(self.say("Hey Hermes, stop")["status"], "done")
        self.assertFalse(self.a.left()["kept"])
        self.assertEqual(len(self.prompts), 1)

    def test_busy_hermes_restart_asks_again(self):
        ad = self.busy_chat()
        with patch.object(self.a, "wait_for"):
            self.assertEqual(self.say("Hey Hermes, list the open bugs")["status"], "done")
        path = self.a.file
        self.a.close()
        fresh = agents.Agents(self.h, Hub(self.apps), file=path)
        self.addCleanup(fresh.close)
        with patch.object(fresh, "hand_over"):
            fresh.resume()
        self.assertTrue(fresh.kept[0]["ask"])
        self.assertEqual(fresh.kept[0]["extra"], str(self.work))
        self.assertEqual(len(self.prompts), 1)

    def test_busy_native_queue_is_used_once(self):
        for app in ("omp", "t3"):
            ad = self.apps[app]
            ad.chats = [ad.row(turn="working")]
            result = self.say("Hey " + agents.APPS[app] + ", check the build")
            self.assertEqual(result["status"], "done", result)
            self.assertEqual(self.sink.pop(), (app, "abc", "check the build"))
            self.assertFalse(self.h.asked or self.a.kept or self.sink)

    def test_gateway_unknown_execution_moves_only_new_input_to_same_project_once(self):
        from unittest.mock import Mock
        from agent_connect.core import ConnectError
        ad = self.hermes_peer("ok")
        row = ad.new("the old input", cwd=self.work)
        self.mode = "stranded"
        self.say("Hey Hermes, list the open bugs")
        conv, receipt = self.follow.call_args.args[:2]
        self.assertTrue(ad._chats[row["id"]].recent[-1].finished.wait(2))
        self.assertTrue(ad.list()[0]["_superseded"], "the gateway has already declared the session lost")
        self.mode = "ok"
        gone = Mock()
        gone.wait.return_value = gone.is_set.return_value = False
        mine = dict(conv=conv, receipt=receipt, team=None, gone=gone, turn=Mock(), later=False)
        with patch.object(self.a, "_unlocked_for_reply", return_value=True), patch.object(agents.pc, "news") as news:
            self.a.stay(mine, True, "pending")
            self.assertEqual(news.call_count, 1)
            self.assertIn("started a new one", news.call_args.args[1])
            self.assertIn("don't know", news.call_args.args[1])
        self.assertTrue(self.wires[-1].started.wait(2))
        self.assertEqual(len(self.prompts), 3)
        self.assertEqual(self.prompts[1], self.prompts[2])
        self.assertTrue(next(c for c in ad.list() if c["id"] == row["id"])["_superseded"])
        self.assertIn("list the open bugs", self.prompts[2][0]["text"])
        self.assertNotIn("the old input", self.prompts[2][0]["text"])
        self.assertNotEqual(self.wires[-1].session, row["id"])
        self.assertEqual(self.follow.call_args.args[0]["id"], self.wires[-1].session)
        with self.assertRaises(ConnectError):
            ad.recover(conv, receipt, sender="TerpPilot", note="", cancelled=lambda: False)
        self.assertEqual(len(self.prompts), 3)
        replacement = self.wires[-1].session
        self.assertTrue(ad._chats[replacement].recent[-1].finished.wait(2))
        self.assertEqual(self.say("Hey Hermes, check the results")["status"], "done")
        self.assertEqual(self.wires[-1].session, replacement)

    def test_recorded_hermes_failure_allows_fresh_voice_request_without_restart(self):
        ad = self.hermes_peer("recorded401")
        row = ad.new("draft the test plan", cwd=self.work)
        self.mode = "ok"
        result = self.say("Hey Hermes, draft a fresh test plan")
        self.assertEqual(result["status"], "done", result)
        turn = ad._chats[row["id"]].recent[-1]
        self.assertTrue(turn.finished.wait(2))
        self.assertEqual(len(self.prompts), 2)
        self.assertEqual(self.wires[-1].session, row["id"])
        self.assertIn("draft a fresh test plan", self.prompts[-1][0]["text"])

    def test_finished_question_allows_addressed_request_in_all_three_apps(self):
        from agent_connect.adapters.hermes import _Chat
        from agent_connect.adapters.omp import OmpAdapter
        from agent_connect.adapters.t3 import T3Adapter
        question = "All done. Want me to also add tests?"
        chat = _Chat("abc", "Login", str(self.h.data), "binding", 1)
        chat.add(dict(role="agent", text=question))
        card = dict(id="abc", state="idle", changed=1, connection="first", pid=1, began=1, target="abc")
        states = dict(hermes=chat.row()["state"], omp=OmpAdapter._live(card, 0)["state"],
                      t3=T3Adapter()._state(dict(status="completed", latestVisibleMessage=dict(text=question))))
        for app, state in states.items():
            with self.subTest(app=app):
                ad = self.apps[app]
                ad.chats = [dict(ad.row(), state=state)]
                ad.read = lambda *a, **kw: [dict(role="agent", text=question)]
                self.assertIsNone(self.a.direct_request("yes"))
                self.assertIsNone(self.a.direct_request("no"))
                result = self.say("Hey " + agents.APPS[app] + ", draft a test plan")
                self.assertEqual(result["status"], "done", result)
                self.assertEqual(self.sink, [(app, "abc", "draft a test plan")])
                self.sink.clear()
                self.a.last.clear()

    def test_t3_terminal_runs_without_pending_requests_are_not_questions(self):
        from agent_connect.adapters.t3 import T3Adapter
        ad = T3Adapter()
        for state in ("failed", "cancelled", "interrupted", "completed"):
            with self.subTest(state=state):
                thread = dict(status=state, latestRunCompletedAt=1)
                self.assertNotEqual(ad._state(thread), NEEDS_YOU)
                thread["pendingRuntimeRequest"] = dict(id="approval", blocking=True)
                self.assertEqual(ad._state(thread), NEEDS_YOU)
                thread["pendingRuntimeRequest"]["blocking"] = False
                self.assertNotEqual(ad._state(thread), NEEDS_YOU)

    def test_waiting_chat_says_question_and_offers_separate_voice_chat(self):
        for app in ("hermes", "omp", "t3"):
            with self.subTest(app=app):
                ad = self.apps[app]
                ad.chats = [dict(ad.row(), state=NEEDS_YOU)]
                ad.read = lambda *a, **kw: [dict(role="agent", text="Which file should I change?")]
                result = self.say("Hey " + agents.APPS[app] + ", draft a test plan")
                self.assertFalse(self.sink)
                self.assertIn("Which file should I change?", result["say"])
                self.assertIn("start a new chat", result["say"])
                self.assertEqual(self.say("Hey " + agents.APPS[app] + ", start a new chat to draft a test plan")["status"], "done")
                self.assertEqual(len(self.sink), 1)
                self.assertNotEqual(self.sink[0][1], "abc")
                self.sink.clear()
                self.a.last.clear()
                ad.chats.clear()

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
                    if chat:
                        rows[1]["title"] = "Beacon"
                        rows[1]["place"] = "Moon"
                    first = self.say("Ask the Beacon chat in T3 Code to check the build" if chat else
                                     "Hey use T3 Code and check the build")
                    if late:
                        self.assertEqual(first["status"], "ask")
                        rows.append(row(4, "BEACON"))
                    if step := self.a.direct_request("first one" if chat and late else "Beacon"):
                        self.a.direct_run(step, cancelled=lambda: False)
                    self.assertFalse(self.sink or self.h.asked)
                    self.assertFalse(self.a.direct_pending())


    def test_choice_runtime_changes(self):
        ad = self.apps["t3"]
        ad.chats = [ad.row("1", "Beacon"), dict(ad.row("2", "Beacon"), place="Moon")]
        self.assertEqual(self.say("Ask the Beacon chat in T3 Code to check the build")["status"], "ask")
        ad.key = "restarted"
        self.assertEqual(self.say("first one")["status"], "fail")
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


class Handoff(unittest.TestCase):
    """Five synthetic apps; no transports, windows, voice or account access."""

    def setUp(self):
        Direct.setUp(self)
        self.enterContext(patch.object(agents.native, "locked", return_value=False))
        for name in ("claude", "codex"):
            self.apps[name] = Local(name, self.sink, self.h.data)
        for name, ad in self.apps.items():
            ad.chats = [ad.row(title=name + " result")]
        self.a.file = self.h.data / "agents_open.json"

    def restart(self, *, warm=True):
        self.a.close()
        self.a = agents.Agents(self.h, Hub(self.apps), file=self.h.data / "agents_open.json")
        self.addCleanup(self.a.close)
        if warm:
            self.a.look()
            self.a.resume()
        return self.a

    def receive(self, app, text="Fixed the login redirect. Seven tests passed."):
        conv = self.apps[app].chats[0]
        self.a.arrived(conv, text, agents.brief(text), defer=True)

    def test_completed_replies_survive_restart_without_resending(self):
        for app in self.apps:
            self.receive(app)
        self.restart()
        self.assertEqual(set(self.a.answers), {(app, "abc") for app in self.apps})
        preview = self.a.missed()
        for app in self.apps:
            self.assertIn(app + " result", preview)
            self.assertIn("Fixed the login redirect.", self.a.more(dict(of=[app, "abc"], again=True)))
        self.assertFalse(self.sink)
        self.restart()
        self.assertFalse(self.a.missed(), "already read answers were announced again")
        self.assertEqual(len(self.a.answers), 5)

    def test_next_call_recovers_without_background_startup(self):
        self.receive("hermes")
        self.restart(warm=False)
        self.assertFalse(self.a.answers)
        self.assertIn("Fixed the login redirect.", self.a.missed())
        self.a.began()
        self.restart(warm=False)
        self.assertFalse(self.a.missed() or self.sink)

    def test_partial_inventory_keeps_reply_until_it_can_be_verified(self):
        from agent_connect.core import ThreadList
        ad = self.apps["codex"]
        self.receive("codex")
        original = ad.chats
        ad.chats = ThreadList(original, 1, partial=True)
        self.restart()
        self.assertFalse(self.a.missed())
        ad.chats = original
        self.assertIn("Fixed the login redirect.", self.a.missed())
        self.assertFalse(self.sink)

    def test_absent_app_does_not_discard_reply_before_it_returns(self):
        ad = self.apps["claude"]
        self.receive("claude")
        original, ad.chats = ad.chats, []
        self.restart()
        self.assertFalse(self.a.missed())
        ad.chats = original
        self.assertIn("Fixed the login redirect.", self.a.missed())
        self.assertFalse(self.sink)

    def test_hidden_after_recovery_stays_unspoken(self):
        self.receive("claude", "PRIVATE RESULT")
        self.restart()
        with patch.object(self.a, "private", side_effect=lambda app, title="": title == "claude result"):
            self.assertFalse(self.a.missed())
            with self.assertRaises(agents.pc.Trouble):
                self.a.more(dict(of=["claude", "abc"]))
            self.a.save()
            self.restart()
            self.assertFalse(self.a.answers or self.sink)

    def test_repoll_of_completed_reply_after_restart_is_not_announced_twice(self):
        from unittest.mock import Mock
        import time
        before = time.time() - 1
        self.receive("codex")
        self.restart()
        self.a.more(dict(of=["codex", "abc"], again=True))
        self.h.spoken.clear()
        self.a.answered(dict(conv=self.apps["codex"].chats[0], since=before, team=None, turn=Mock()),
                        "Fixed the login redirect. Seven tests passed.")
        self.assertFalse(self.h.spoken or self.sink)

    def test_unread_reply_is_durable_before_shutdown(self):
        import json
        self.receive("t3")
        saved = json.loads(self.a.file.read_text("utf-8"))["answers"]
        self.assertEqual(saved[0]["text"], "Fixed the login redirect. Seven tests passed.")
        self.assertFalse(saved[0]["heard"])

    def test_forget_cutoff_preserves_older_answers_with_agents_on_or_off(self):
        import json
        import time
        now = time.time()
        for active in (True, False):
            with self.subTest(active=active):
                self.a.answers.clear()
                with patch.object(agents.time, "time", return_value=now - 1200):
                    self.receive("claude", "Older result.")
                with patch.object(agents.time, "time", return_value=now - 60):
                    self.receive("t3", "Recent result.")
                if active:
                    self.assertTrue(self.a.forget(now - 600)[1])
                else:
                    self.a.close()
                    self.assertTrue(agents.privacy.Privacy._forget_queue(self.a.file, now - 600))
                self.assertTrue(self.a.file.exists(), "the older reply must survive the cutoff")
                self.assertEqual([a["text"] for a in json.loads(self.a.file.read_text("utf-8"))["answers"]], ["Older result."])
                self.restart()
                self.assertEqual(set(self.a.answers), {("claude", "abc")})
                self.assertTrue(self.a.forget(0)[1])
                self.assertFalse(self.a.file.exists())
        self.assertFalse(self.sink)

    def test_answer_expiry_matches_open_wait_retention(self):
        import json
        import time
        now = time.time()
        with patch.object(agents.time, "time", return_value=now):
            self.receive("codex")
            self.receive("claude")
            self.a.answers["claude", "abc"]["heard"] = True
            self.a.save()
        with patch.object(agents.time, "time", return_value=now + agents.KEEP - 1):
            self.a.save()
            self.assertTrue(self.a.file.exists(), "heard and unheard replies use the open-wait lifetime")
            self.assertEqual(len(json.loads(self.a.file.read_text("utf-8"))["answers"]), 2)
        with patch.object(agents.time, "time", return_value=now + agents.KEEP):
            self.a.save()
            self.assertFalse(self.a.file.exists())
            self.a.answers.clear()

    def test_hidden_answers_are_never_written(self):
        import json
        self.receive("codex", "Public result.")
        with patch.object(self.a, "private", side_effect=lambda app, title="": app != "codex"):
            for app in ("hermes", "t3", "omp", "claude"):
                self.receive(app, "PRIVATE RESULT " + app)
            stored = self.a.file.read_text("utf-8")
            self.assertNotIn("PRIVATE RESULT", stored)
            self.assertEqual([a["text"] for a in json.loads(stored)["answers"]], ["Public result."])
            self.a.close()
            self.assertNotIn("PRIVATE RESULT", self.a.file.read_text("utf-8"))

    def test_damaged_answer_record_does_not_replace_saved_messages(self):
        import json
        before = json.dumps(dict(kept=[], open=[], answers=[dict(conv={}, text="incomplete")]))
        self.a.file.write_text(before, encoding="utf-8")
        self.a.file = None  # do not replace the intentionally damaged fixture on close
        self.restart(warm=False)
        self.assertIsNone(self.a.was)
        self.assertFalse(self.a.save())
        self.assertEqual(self.a.file.read_text("utf-8"), before)
        self.assertFalse(self.sink)

    def test_restored_reply_requires_current_unique_visible_destination(self):
        for changed in ("hidden", "binding", "missing", "duplicate", "partial"):
            with self.subTest(changed=changed):
                from agent_connect.core import ThreadList
                ad = self.apps["t3"]
                ad.chats = [ad.row(title="t3 result")]
                self.receive("t3", "PRIVATE RESULT")
                original = ad.chats[0]
                if changed == "binding":
                    ad.chats = [dict(original, _binding=["replacement", None])]
                elif changed == "missing":
                    ad.chats = []
                elif changed == "duplicate":
                    ad.chats *= 2
                elif changed == "partial":
                    ad.chats = ThreadList(ad.chats, 1, partial=True)
                with patch.object(agents.Agents, "private", side_effect=lambda app, title="": changed == "hidden" and title == "t3 result"):
                    self.restart()
                    self.assertFalse(self.a.missed())
                    self.assertNotIn(("t3", "abc"), self.a.answers)
        self.assertFalse(self.sink)

    def test_forget_removes_completed_reply_on_disk(self):
        self.receive("claude")
        self.restart()
        self.assertIn(("claude", "abc"), self.a.answers)
        self.assertTrue(self.a.forget(0)[1])
        self.restart()
        self.assertFalse(self.a.answers or self.a.missed() or self.sink)

    def test_completion_speaks_one_result_not_markdown_heading(self):
        from unittest.mock import Mock
        for app, ad in self.apps.items():
            with self.subTest(app=app):
                text = "## Result\n\nFixed the login redirect.\n\n## Checks\n\nSeven tests passed.\n```text\nraw diagnostic output\n```"
                self.h.spoken.clear()
                self.a.answered(dict(conv=ad.chats[0], team=None, since=0, turn=Mock()), text)
                self.assertIn("says: Fixed the login redirect.", self.h.spoken[-1])
                self.assertNotIn("Result.", self.h.spoken[-1])
                self.assertNotIn("Seven tests", self.h.spoken[-1])
                self.assertEqual(self.a.answers[app, "abc"]["text"], text)

    def test_five_agent_voice_audit(self):
        from unittest.mock import Mock
        import time
        for ad in self.apps.values():
            ad.chats[0].update(state=NEEDS_YOU, updated=time.time())
            ad.read = Mock(return_value=[dict(role="agent", text="Should I add tests?")])
        self.a.look()
        for sentence in ("which agents are done", "what did hermes change", "what did omp change",
                         "what did t3 code change", "what did codex change", "what did claude change",
                         "which ones are done", "what did it change", "tell it yes", "also add tests"):
            print("AUDIT", repr(sentence), self.a.quick(sentence))
        with patch.object(self.a, "front", return_value=False):
            now = time.time()
            self.a.notice(now)
            self.a.notice(now + 121)
        self.assertTrue(self.h.spoken)
        self.assertIn("Waiting for you:", self.h.spoken[-1])
        self.assertIn("and 2 more", self.h.spoken[-1])
        waiting = self.a.serve(self.a.quick("which agents need me"))
        self.assertIn("Five are waiting", waiting)
        self.assertEqual({p["app"] for p in self.h.pushed if p.get("do") == "needs"}, set(agents.APPS[a] for a in self.apps))
        for name in self.apps:
            self.assertIn("Should I add tests?", self.a.asks(self.apps[name].chats[0]))
        self.assertFalse(self.sink)

    def test_followup_missing_recent_chat_is_not_retargeted(self):
        for app in self.apps:
            with self.subTest(app=app):
                ad = self.apps[app]
                previous = ad.row()
                self.a._last_contact(previous)
                ad.chats = [ad.row("replacement", "Another task")]
                self.h.said, self.h.yes = "Tell " + agents.APPS[app] + " to also add tests", True
                with self.assertRaises(agents.pc.Trouble):
                    self.a.serve(dict(act="ask", to=[agents.APPS[app]], text="also add tests"))
                self.assertFalse(self.sink)
                ad.chats = [previous]

    def test_rebound_or_hidden_recent_chat_does_not_receive_followup(self):
        for app, ad in self.apps.items():
            for changed in ("_binding", "extra", "hidden"):
                with self.subTest(app=app, changed=changed):
                    self.sink.clear()
                    prior = ad.row()
                    self.a._last_contact(prior)
                    ad.chats = [dict(prior, **({changed: ["other", None] if changed == "_binding" else "other"}
                                             if changed != "hidden" else {})),
                                ad.row("replacement", "Another task")]
                    self.h.said, self.h.yes = "Tell " + agents.APPS[app] + " to also add tests", True
                    with patch.object(self.a, "private", side_effect=lambda name, title="": changed == "hidden" and title == "Login"):
                        with self.assertRaises(agents.pc.Trouble):
                            self.a.serve(dict(act="ask", to=[agents.APPS[app]], text="also add tests"))
                    self.assertFalse(self.sink)
                    ad.chats = [prior]

    def test_recent_chat_that_only_got_another_name_still_gets_its_followup(self):
        for app, ad in self.apps.items():
            with self.subTest(app=app):
                self.sink.clear()
                prior = ad.row()
                self.a._last_contact(prior)
                ad.chats = [dict(prior, title="other"), ad.row("replacement", "Another task")]
                self.h.said, self.h.yes = "Tell " + agents.APPS[app] + " to also add tests", True
                self.a.serve(dict(act="ask", to=[agents.APPS[app]], text="also add tests"))
                self.assertEqual(self.sink, [(app, "abc", "also add tests")])

    def test_planner_cannot_approve_an_agent_question(self):
        for app, ad in self.apps.items():
            with self.subTest(app=app):
                ad.chats[0].update(state=NEEDS_YOU, _request=("question-1",))
                self.h.said, self.h.yes = "What does " + agents.APPS[app] + " need?", False
                with self.assertRaises(agents.pc.Trouble):
                    self.a.serve(dict(act="ask", to=[agents.APPS[app]], text="yes"))
                self.assertFalse(self.sink)

    def test_explicit_followup_with_five_chats_uses_original_destination(self):
        for app in self.apps:
            with self.subTest(app=app):
                ad = self.apps[app]
                prior = ad.row()
                ad.chats = [prior] + [ad.row(str(i), "Other " + str(i)) for i in range(4)]
                self.a._last_contact(prior)
                self.h.said, self.h.yes = "Tell " + agents.APPS[app] + " to also add tests", True
                self.a.serve(dict(act="ask", to=[agents.APPS[app]], text="also add tests"))
                self.assertEqual(self.sink, [(app, "abc", "also add tests")])
                self.sink.clear()
                ad.chats = [prior]

    def test_addressed_followups_and_yes_never_switch_chats(self):
        for app in ("hermes", "omp", "t3"):
            with self.subTest(app=app):
                ad = self.apps[app]
                self.sink.clear()
                self.a.last.clear()
                ad.chats = [ad.row()]
                Direct.say(self, "Hey " + agents.APPS[app] + ", check the build")
                step = self.a.direct_request("Hey " + agents.APPS[app] + ", also add tests")
                self.a.direct_run(step, cancelled=lambda: False)
                self.a.direct_run(step, cancelled=lambda: False)
                self.assertEqual(self.sink, [(app, "abc", "check the build"), (app, "abc", "also add tests")])
                ad.chats = [dict(ad.row("other"), state=NEEDS_YOU, _request=("question-2",))]
                Direct.say(self, "Hey " + agents.APPS[app] + ", yes")
                Direct.say(self, "Hey " + agents.APPS[app] + ", also add tests")
                self.assertEqual(len(self.sink), 2)
                ad.chats = [ad.row()]


if __name__ == "__main__":
    unittest.main()
