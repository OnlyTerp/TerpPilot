"""Direct OMP status. No real profile, process, connection, speech, or device."""
import time
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import agent_direct_test
from agent_connect.adapters import omp
import addressed
import native


class OmpStatus(unittest.TestCase):
    def setUp(self):
        agent_direct_test.Direct.setUp(self)
        self.ad = self.apps["omp"] = omp.OmpAdapter()
        self.cards, self.files, self.held = omp._Index(), omp._Index(), set()
        self.link, self.installed, self.hidden = "fake", True, set()
        self.now = time.time()
        self.h.addons = {"agents": self.a}
        self.s = SimpleNamespace(address_sent=None, hears_now=lambda:(False,0), host=self.h, from_phone=lambda: False, push=self.h.push,
                                 terppilot=SimpleNamespace(halted=False, guest=False))
        self.enterContext(patch.object(native, "locked", return_value=False))
        self.enterContext(patch.object(omp, "program", side_effect=lambda: "mock" if self.installed else None))
        self.enterContext(patch.object(omp, "agent_dir", return_value=str(self.h.data)))
        self.enterContext(patch.object(self.a, "private", side_effect=lambda app, title="": title in self.hidden))
        self.enterContext(patch.object(self.ad, "connection", side_effect=lambda: self.link))
        self.enterContext(patch.object(self.ad, "_cards", return_value=self.cards))
        self.enterContext(patch.object(self.ad, "_files", return_value=self.files))
        self.enterContext(patch.object(self.ad, "_open_elsewhere", return_value=self.held))
        self.enterContext(patch.object(self.ad, "_head", side_effect=lambda name, _: (name, str(self.h.data), name)))
        self.read = self.enterContext(patch.object(self.ad, "read", side_effect=self.messages))
        for method in ("send", "new", "ensure_outbound"):
            m = self.enterContext(patch.object(self.ad, method, side_effect=AssertionError(method)))
            self.addCleanup(m.assert_not_called)

    def live(self, name, state="idle", age=900):
        self.cards[name] = dict(id=name, title=name, cwd=str(self.h.data), state=state, changed=int((self.now-age)*1000),
                                connection=self.link, pid=15+len(self.cards), began=123, target=name, file=name)

    def messages(self, row, **kwargs):
        return [dict(role="agent", text="Reply from " + row["title"])]

    def status(self):
        result = addressed.run(self.s, "What's going on in OMP?", lambda: False)
        event = self.h.pushed[-1]
        self.assertEqual(event["state"], result["status"])
        self.assertFalse(self.h.asked)
        return event["step"], result["say"]

    def test_live_older_than_history(self):
        self.live("Draft")
        self.files["Archive"] = ("Archive", self.now)
        self.assertEqual(self.status()[0], "Idle")
        self.assertEqual(self.read.call_args.args[0]["title"], "Draft")

    def test_waiting_and_working(self):
        self.live("Question", "waiting", 45)
        self.live("Build", "working", 2)
        label, reply = self.status()
        self.assertEqual(label, "Waiting")
        self.assertIn("Question is waiting for you", reply)
        self.assertIn("1 other active", reply)

    def test_history_only(self):
        self.files["Archive"] = ("Archive", self.now)
        label, reply = self.status()
        self.assertNotIn(label, ("Idle", "Waiting", "Working"))
        self.assertIn("closed", reply.lower())
        self.read.assert_not_called()

    def test_not_connected_only(self):
        self.files["Detached"] = ("Detached", self.now)
        self.held.add("Detached")
        label, reply = self.status()
        self.assertFalse(self.h.pushed[-1]["ok"])
        self.assertIn("connect", reply.lower())
        self.read.assert_not_called()

    def test_empty_connected(self):
        label, reply = self.status()
        self.assertTrue(self.h.pushed[-1]["ok"])
        self.assertIn("OMP", reply)
        self.read.assert_not_called()

    def test_stop_while_reading(self):
        self.live("Draft", "working")
        def halt(row, **kwargs):
            self.s.terppilot.halted = True
            return self.messages(row)
        self.read.side_effect = halt
        self.assertEqual(self.status(), ("Stopped", ""))

    def test_disconnected_and_idle(self):
        self.files["Loose"] = ("Loose", self.now)
        self.held.add("Loose")
        self.live("Draft")
        label, reply = self.status()
        self.assertEqual(label, "Idle")
        self.assertIn("Draft", reply)
        self.assertNotIn("Loose", reply)

    def test_missing_program_and_bridge(self):
        self.link, self.installed = "", False
        label, reply = self.status()
        self.assertFalse(self.h.pushed[-1]["ok"])
        self.assertIn("OMP", reply)
        self.read.assert_not_called()

    def test_missing_program_leftover_bridge(self):
        self.installed = False
        self.status()
        self.assertFalse(self.h.pushed[-1]["ok"])
        self.read.assert_not_called()

    def test_program_without_bridge(self):
        self.link = ""
        label, reply = self.status()
        self.assertFalse(self.h.pushed[-1]["ok"])
        self.assertIn("connect", reply.lower())
        self.read.assert_not_called()

    def test_hidden_and_visible(self):
        self.hidden.add("Private")
        self.live("Private", "waiting")
        self.live("Visible", "working")
        label, reply = self.status()
        self.assertEqual(label, "Working")
        self.assertIn("Visible is working", reply)
        self.assertNotIn("Private", reply)
        self.assertNotIn("other active", reply)
        self.assertEqual(self.read.call_count, 1)
        self.assertEqual(self.read.call_args.args[0]["title"], "Visible")

    def test_hidden_only(self):
        self.hidden.add("Private")
        self.live("Private", "working")
        label, reply = self.status()
        self.assertNotIn("Private", reply)
        self.assertNotIn(label, ("Idle", "Waiting", "Working"))
        self.read.assert_not_called()

    def test_state_changes_while_reading(self):
        self.live("Draft", "working")
        def changing(row, **kwargs):
            self.cards["Draft"]["state"] = "waiting"
            return self.messages(row)
        self.read.side_effect = changing
        label, reply = self.status()
        self.assertEqual(label, "Waiting")
        self.assertIn("waiting for you", reply)

    def test_recent_idle_is_not_proof_of_completion(self):
        self.live("Draft", "idle", 2)
        self.files["Draft"] = ("Draft", self.now)
        label, reply = self.status()
        self.assertEqual(label, "Idle")
        self.assertIn("Draft is idle", reply)

    def deferred_omp(self, name="Alpha"):
        self.live(name)
        row = next(r for r in self.ad.list() if r["id"] == name)
        self.a.arrived(row, name + " sentinel.", "", defer=True)
        return self.a.answers["omp", name]

    def test_deferred_visible(self):
        answer = self.deferred_omp()
        self.assertIn("Alpha sentinel.", self.a.missed())
        self.assertFalse(answer["heard"])
        self.h.s = SimpleNamespace(alone=True)
        self.a.began()
        self.assertFalse(answer["heard"])  # LocalVoice ignores the opening context.
        self.h.s.alone = False
        self.assertIn("Alpha sentinel.", self.a.missed())
        self.a.began()
        self.assertTrue(answer["heard"])
        self.assertEqual(self.a.missed(), "")

    def test_deferred_hidden_before_call(self):
        answer = self.deferred_omp()
        self.hidden.add("Secret")
        self.cards["Alpha"]["title"] = "Secret"
        self.assertEqual(self.a.missed(), "")
        self.a.began()
        self.assertFalse(answer["heard"])

    def test_deferred_mixed(self):
        hidden = self.deferred_omp()
        visible = self.deferred_omp("Beta")
        self.hidden.add("Secret")
        self.cards["Alpha"]["cwd"] = str(self.h.data / "Secret")
        context = self.a.missed()
        self.assertNotIn("Alpha", context)
        self.assertIn("Beta sentinel.", context)
        self.a.began()
        self.assertFalse(hidden["heard"])
        self.assertTrue(visible["heard"])

    def test_deferred_rebound_before_call(self):
        self.deferred_omp()
        self.cards["Alpha"]["target"] = "c" * 32
        self.assertEqual(self.a.missed(), "")

    def test_deferred_status(self):
        answer = self.deferred_omp()
        self.hidden.add("Secret")
        self.cards["Alpha"]["title"] = "Secret"
        self.assertNotIn("Alpha", self.a.status(app="omp"))
        self.assertNotIn("Alpha", self.a.waiting(app="omp"))
        self.assertFalse(answer["heard"])

    def test_deferred_around(self):
        self.deferred_omp()
        self.hidden.add("Secret")
        self.cards["Alpha"]["title"] = "Secret"
        self.a.look()
        self.assertNotIn("Alpha", self.a.around())

    def test_deferred_hidden_after_offer(self):
        answer = self.deferred_omp()
        self.assertIn("Alpha sentinel.", self.a.missed())
        self.hidden.add("Secret")
        self.cards["Alpha"]["title"] = "Secret"
        self.a.began()
        self.assertFalse(answer["heard"])

    def test_deferred_locked_at_offer(self):
        answer = self.deferred_omp()
        with patch.object(native, "locked", return_value=True):
            self.assertEqual(self.a.missed(), "")
        self.a.began()
        self.assertFalse(answer["heard"])
        self.assertIn("Alpha sentinel.", self.a.missed())

    def test_visibility_changed(self):
        self.live("Draft", "working")
        def hide(row, **kwargs):
            self.hidden.add("Draft")
            return self.messages(row)
        self.read.side_effect = hide
        label, reply = self.status()
        self.assertFalse(self.h.pushed[-1]["ok"])
        self.assertNotIn("Draft", reply)

    def omp_repeat(self, *, archived=False):
        if archived:
            self.files["Alpha"] = ("Alpha", self.now)
        else:
            self.live("Alpha")
        row = self.ad.list()[0]
        self.a.arrived(row, "Alpha sentinel.", "Alpha sentinel.")
        self.h.said = self.h.order = "What did OMP say?"
        step = self.a.quick("what did omp say")
        self.assertEqual(step["act"], "more")
        self.assertEqual(step["of"], ["omp", "Alpha"])
        return step

    def refused_repeat(self, step):
        import pc
        try:
            result = self.a.serve(step)
        except pc.Trouble as exc:
            result = str(exc)
        self.assertNotIn("sentinel", result or "")
        self.assertNotIn("Alpha", result or "")

    def test_repeat_visible(self):
        step = self.omp_repeat()
        self.cards["Alpha"]["state"] = "working"
        self.assertEqual(self.a.serve(step), "OMP in Alpha says: Alpha sentinel.")

    def test_repeat_archive(self):
        step = self.omp_repeat(archived=True)
        self.assertEqual(self.a.serve(step), "OMP in Alpha says: Alpha sentinel.")

    def test_repeat_changed_current(self):
        step = self.omp_repeat()
        self.live("Beta", age=2)
        beta = next(r for r in self.ad.list() if r["id"] == "Beta")
        self.a._last_contact(beta)
        self.a.look()
        self.assertIn("Beta", self.status()[1])
        self.refused_repeat(step)
        self.refused_repeat(self.a.quick("what did omp say"))
        self.h.said = self.h.order = "what did the alpha chat in omp say"
        self.assertIn("Alpha sentinel", self.a.serve(self.a.quick(self.h.order)))

    def test_repeat_replaced_during_inventory(self):
        step = self.omp_repeat()
        row = self.ad.list()[0]
        original = self.a.look
        def replace(**kwargs):
            result = original(**kwargs)
            self.a.arrived(row, "New result.", "New result.")
            return result
        with patch.object(self.a, "look", side_effect=replace):
            self.refused_repeat(step)
        self.assertIn("New result", self.a.serve(self.a.quick("what did omp say")))

    def test_repeat_incomplete(self):
        step = self.omp_repeat()
        self.cards.partial = True
        self.refused_repeat(step)

    def test_repeat_locked(self):
        step = self.omp_repeat()
        with patch.object(native, "locked", return_value=True), patch.object(self.ad, "list") as scan:
            self.refused_repeat(step)
            scan.assert_not_called()

    def test_repeat_hidden_rename(self):
        step = self.omp_repeat()
        self.hidden.add("Secret")
        self.cards["Alpha"]["title"] = "Secret"
        self.refused_repeat(step)

    def test_repeat_after_hidden_status(self):
        self.omp_repeat()
        self.hidden.add("Secret")
        self.cards["Alpha"]["title"] = "Secret"
        self.assertEqual(self.status()[0], "Status checked")
        self.read.assert_not_called()
        for phrase in ("what did omp say", "what did the alpha chat in omp say"):
            with self.subTest(phrase=phrase):
                self.h.said = self.h.order = phrase
                if step := self.a.quick(phrase):
                    self.refused_repeat(step)

    def test_repeat_rebound(self):
        step = self.omp_repeat()
        self.cards["Alpha"]["target"] = "b" * 32
        self.refused_repeat(step)

    def test_repeat_changed_folder(self):
        step = self.omp_repeat()
        self.cards["Alpha"]["cwd"] = str(self.h.data / "OtherProject")
        self.refused_repeat(step)

    def test_repeat_hidden_folder(self):
        step = self.omp_repeat()
        self.hidden.add("Secret")
        self.cards["Alpha"]["cwd"] = str(self.h.data / "Secret")
        self.refused_repeat(step)

    def test_repeat_wait_hidden_at_serve(self):
        self.live("Alpha", "working")
        row = self.ad.list()[0]
        with patch.dict(self.a.open, {("omp", "Alpha"): dict(what="answer", since=self.now, conv=row)}):
            self.h.said = self.h.order = "Did OMP answer yet?"
            step = self.a.quick("did omp answer yet")
            self.assertEqual(step["act"], "yet")
            self.assertIn("Alpha", self.a.serve(step))
            self.hidden.add("Alpha")
            self.refused_repeat(step)

    def test_t3_control(self):
        ad = self.apps["t3"]
        ad.chats = [ad.row(title="Other", turn="one")]
        ad.read = lambda *args, **kw: []
        result = addressed.run(self.s, "What's going on in T3 Code?", lambda: False)
        self.assertEqual(result["status"], "answer")
        self.assertIn("Other is working", result["say"])
        self.assertEqual(self.h.pushed[-1]["step"], "Working")


if __name__ == "__main__":
    unittest.main(defaultTest="OmpStatus")
