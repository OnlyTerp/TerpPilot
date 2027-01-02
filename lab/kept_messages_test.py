"""A kept message gets one dispatch, even if the receipt never comes back."""
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from agents_test import agents, desk, pc


class KeptMessages(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "queue.json"
        self.enterContext(patch.object(agents.parts, "stays", return_value=True))
        self.enterContext(patch.object(agents.Agents, "LOOKS", .02))
        self.enterContext(patch.object(pc, "news", side_effect=lambda host, text, of=None, **kw: host.say(text, of=of)))
        a, self.host, apps = desk(file=self.path)
        self.addCleanup(a.close)
        self.a, self.app = a, apps["claude"]
        self.app.checks_dispatch = True
        a.look = lambda **kw: [dict(app="claude", ok=True, rows=self.app.list())]
        a.private = lambda *args: False
        a.book, a.follow = Mock(), Mock()
        self.enterContext(patch.object(a.off, "wait", side_effect=[False, True]))
        self.draft = dict(app="claude", name="Pricing page", id="c1", text="Check prices",
                          at=time.time(), answer=False, shut=True)
        a.kept.append(self.draft)
        self.assertTrue(a.save())
        self.assertEqual(self.reloaded(), [self.draft])

    def reloaded(self):
        fresh, _, _ = desk(file=self.path)
        try:
            return fresh.was["kept"]
        finally:
            fresh.close()

    def test_crash_inside_adapter(self):
        other = dict(self.draft, id="c2", text="Other draft")
        self.a.kept.append(other)
        self.assertTrue(self.a.save())
        send = self.app.send
        def interrupted(*args, **kw):
            send(*args, **kw)
            self.assertEqual(self.reloaded(), [other])
            # Saving unrelated state must not put the in-flight draft back.
            self.assertTrue(self.a.save())
            raise SystemExit
        self.app.send = interrupted
        with self.assertRaises(SystemExit):
            self.a.hand_over()
        self.assertEqual(len(self.app.sent), 1)
        self.assertEqual(self.reloaded(), [other])

    def test_disconnect_after_write_does_not_retry(self):
        send = self.app.send
        def disconnected(*args, **kw):
            send(*args, **kw)
            raise agents.NotOpen("connection closed")
        self.app.send = disconnected
        self.a.hand_over()
        self.assertEqual(len(self.app.sent), 1)
        self.assertIn("could not verify", self.host.spoken[-1])
        self.assertFalse(self.a.kept)
        self.assertEqual(self.reloaded(), [])

    def test_receipt_error_after_send(self):
        self.app.landed = Mock(side_effect=agents.ConnectError("receipt unavailable"))
        self.a.hand_over()
        self.assertEqual(len(self.app.sent), 1)
        self.assertIn("could not verify", self.host.spoken[-1])
        self.assertNotIn("did not go out", self.host.spoken[-1])
        self.assertEqual(self.reloaded(), [])

    def test_no_dispatch_without_durable_claim(self):
        saved = dict(self.draft)
        with patch.object(Path, "unlink", side_effect=PermissionError), patch.object(pc, "keep", side_effect=pc.Busy("held")):
            self.a.hand_over()
        self.assertFalse(self.app.sent)
        self.assertEqual(self.reloaded(), [saved])
        self.assertIn("did not send", self.host.spoken[-1])

    def test_pending_is_not_delivery(self):
        self.app.landed = Mock(return_value="pending")
        self.a.hand_over()
        self.assertEqual(len(self.app.sent), 1)
        self.assertIn("could not verify", self.host.spoken[-1])
        self.assertEqual(self.reloaded(), [])

    # ---- the claimed message stays on disk as doubtful --------------------
    def restart(self, app="claude"):
        """What a fresh TerpPilot does with that file, with the chat open and his yes to everything."""
        a, host, apps = desk(file=self.path, yes=True)
        self.addCleanup(a.close)
        a.private = lambda *args: False
        a.book, a.follow = Mock(), Mock()
        a.look = lambda **kw: [dict(app="claude", ok=True, rows=apps["claude"].list())]
        return a, host, apps["claude"]

    def on_disk(self):
        return json.loads(pc.bytes_of(self.path) or b'{"kept": []}')["kept"]     # patient: it may be replaced right now

    def until(self, what, wait=5):
        end = time.time() + wait
        while not what() and time.time() < end:
            time.sleep(.01)
        self.assertTrue(what())

    def crash(self, point):
        sent = self.path.with_name("sent.txt")
        sent.unlink(missing_ok=True)
        self.a.close()
        self.path.write_text(json.dumps(dict(kept=[self.draft], open=[])), "utf-8")
        p = subprocess.Popen([sys.executable, "-B", __file__, "--child", str(self.path), point], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(p.stdout.readline().strip(), point)
        finally:
            p.kill()
            p.communicate()
        return sent.read_text("utf-8").count("\n") if sent.exists() else 0

    def test_killed_process(self):
        for point, writes in (("claimed", 0), ("sent", 1), ("unnoted", 1)):
            with self.subTest(point):
                self.assertEqual(self.crash(point), writes)
                kept, = self.on_disk()
                self.assertEqual((kept["text"], kept["name"], kept["sent_to"]), ("Check prices", "Pricing page", "claude"))
                self.assertLess(time.time() - kept["at"], 30)
                a, host, app = self.restart()
                self.assertEqual(a.was["kept"], [])
                a.resume()
                self.until(lambda: not self.path.exists())
                a.off.wait(.2)
                self.assertFalse(app.sent or host.asked or a.kept)
                self.assertEqual(host.spoken, ["I'm not sure your message to Pricing page arrived. Check the chat before sending it again."])
                a.close()
                again, host, app = self.restart()
                again.resume()
                again.off.wait(.1)
                self.assertFalse(host.spoken or app.sent or again.unsure)
                again.close()

    def doubtful(self, **more):
        """A file as a crash leaves it."""
        self.draft.update(more)
        self.a._claim(self.draft)
        self.a.off.set()
        return self.on_disk()

    def test_stays_until_he_heard_it(self):
        self.doubtful()
        a, host, app = self.restart()
        with patch.object(pc, "news", side_effect=RuntimeError("no voice")):
            a._tell(a.unsure[0])
        self.assertEqual(len(self.on_disk()), 1)
        with patch.object(pc, "news"):          # said, but nobody heard it
            a._tell(a.unsure[0])
        self.assertTrue(a.save())
        self.assertEqual(len(self.on_disk()), 1)
        a.unsure[0]["_of"]["heard"] = True
        a._tell(a.unsure[0])
        self.assertEqual(self.on_disk(), [])

    def test_no_repeat_in_one_call_but_in_the_next(self):
        self.doubtful()
        a, host, app = self.restart()
        with patch.object(pc, "news") as news:
            for live, count in ((False, 1), (False, 1), (True, 2), (True, 2), (False, 2), (True, 3)):
                host.live = live
                a._tell(a.unsure[0])
                self.assertEqual(news.call_count, count)

    def test_telling_fails_in_the_same_run(self):
        self.app.landed = Mock(return_value="pending")
        with patch.object(pc, "news", side_effect=RuntimeError("no voice")):
            self.a.hand_over()
        self.assertEqual(len(self.on_disk()), 1)
        self.assertEqual(self.on_disk()[0]["sent_to"], "claude")

    def test_private_chat_stays_neutral(self):
        self.doubtful()
        a, host, app = self.restart()
        a.private = lambda app, title="": title == "Pricing page"
        self.assertEqual(a.held() + a.held(words=True), "")
        with self.assertRaises(pc.Trouble):
            a.serve(dict(do="agent", act="unsure"))
        a._tell(a.unsure[0])
        self.assertEqual(host.spoken, ["I could not verify delivery. Check the chat before trying again."])
        self.assertFalse(host.known)

    def test_private_since_it_was_sent(self):
        """The chat moved into a private project while it was handed over: no name and no words of it."""
        self.draft.update(shut=False, place="Shop")
        rows, private = self.app.list, []
        self.a.look = lambda **kw: [dict(app="claude", ok=True, rows=[dict(r, place="Secret" if private else "Shop") for r in rows()])]
        self.a.private = lambda app, title="": bool(private) and title in ("Secret", "Shop")
        self.app.landed = lambda *args, **kw: private.append(1) or "pending"
        self.a.hand_over()
        self.assertEqual(self.host.spoken, ["I could not verify delivery. Check the chat before trying again."])
        self.assertFalse(self.host.known)

    def test_look_send_again_forget(self):
        self.doubtful(shut=False)
        a, host, app = self.restart()
        a._tell(a.unsure[0])
        self.assertIn("Check prices", host.known[-1])
        self.assertEqual(self.on_disk(), [])
        self.assertNotIn("I still have", a.held())
        self.assertIn("Check prices", a.serve(dict(act="unsure")))
        for said in ("what is waiting", "don't send it again", "do not resend that"):
            host.said = said
            with self.assertRaises(pc.Trouble):
                a.serve(dict(act="unsure", again=True))
        self.assertFalse(app.sent or host.asked)
        host.said = "send it again"
        host.yes = False
        with self.assertRaises(pc.Trouble):
            a.serve(dict(act="unsure", again=True))
        self.assertTrue(host.asked and a.unsure and not app.sent)
        host.yes = True
        a.serve(dict(act="unsure", again=True))
        self.assertEqual([x[:2] for x in app.sent], [("c1", "Check prices")])
        with self.assertRaises(pc.Trouble):
            a.serve(dict(act="unsure", again=True))
        self.assertEqual(len(app.sent), 1)

    def test_forgotten(self):
        for how in ("step", "time", "all"):
            with self.subTest(how):
                self.draft.pop("_claimed", None)
                self.a.off.clear()
                self.a.unsure = []
                self.doubtful(at=time.time() - 3600)
                a, host, app = self.restart()
                host.said = "forget that message"
                if how == "step":
                    a.serve(dict(act="unsure", forget=True))
                else:                           # queued an hour ago, but it went out just now
                    self.assertTrue(a.forget(time.time() - 60 if how == "time" else 0)[1])
                self.assertFalse(a.unsure or self.on_disk())
                a.close()

    def test_stop_keeps_the_doubt(self):
        self.doubtful()
        a, host, app = self.restart()
        self.assertNotIn("does not go out", a.stop())
        self.assertEqual(len(self.on_disk()), 1)

    def test_stopped_before_dispatch_is_no_doubt(self):
        save = self.a.save
        def stop_now(**kw):
            done = save(**kw)
            if self.a.unsure:
                self.a.turn += 1
            return done
        self.a.save = stop_now
        self.a.hand_over()
        self.assertFalse(self.app.sent or self.a.unsure or self.host.spoken)
        self.assertEqual([k["app"] for k in self.on_disk()], ["claude"])

    def test_same_expiry(self):
        self.doubtful()
        kept = json.loads(self.path.read_text("utf-8"))
        kept["kept"][0]["at"] -= agents.KEEP + 1
        self.path.write_text(json.dumps(kept), "utf-8")
        a, host, app = self.restart()
        self.assertTrue(a.save())
        self.assertEqual(self.on_disk(), [])
        a._tell(a.unsure[0])                    # he still hears of it, but not its words
        self.assertEqual(len(host.spoken), 1)
        self.assertFalse(host.known or a.held(words=True))

    def test_older_version_never_sends_it(self):
        """Up to 0.5.3 a kept message is taken up only when its app is one of the connected ones."""
        kept, = self.doubtful()
        self.assertNotIn(kept["app"], agents.APPS)
        self.assertEqual(set(json.loads(self.path.read_text("utf-8"))), {"kept", "open"})
        self.assertIsNotNone(agents.Agents.saved(self.path))

    def test_older_file_and_strange_marks_load(self):
        strange = dict(self.draft, app=agents.UNSURE, sent_to="later app", queued=time.time())
        self.path.write_text(json.dumps(dict(kept=[self.draft, strange], open=[])), "utf-8")
        a, host, app = self.restart()
        self.assertEqual(a.was["kept"], [self.draft, strange])
        self.assertFalse(a.unsure)

    def test_waiting_hermes_request(self):
        """The line for a busy Hermes claims in the same way."""
        import agent_direct_test
        for fails in (False, True):
            with self.subTest(fails=fails):
                d = agent_direct_test.Direct("test_busy_hermes_restart_asks_again")
                self.addCleanup(d.doCleanups)
                d.setUp()
                d.busy_chat()
                self.path, seen, deliver = d.a.file, [], d.a.deliver
                def watched(*args, **kw):
                    seen.extend(self.on_disk())
                    if fails:
                        raise agents.ConnectError("connection lost")
                    return deliver(*args, **kw)
                with patch.object(d.a, "deliver", watched), patch.object(pc, "news"):       # news that nobody hears
                    d.say("Hey Hermes, list the open bugs")
                    d.wires[0].release.set()
                    self.until(lambda: seen and (d.a.teller if fails else not d.a.unsure and not self.on_disk()))
                self.assertEqual([(k["app"], k["sent_to"]) for k in seen], [(agents.UNSURE, "hermes")])
                self.assertEqual([k["text"] for k in self.on_disk()], ["list the open bugs"] * fails)

    def test_spending_spell_year_bounds(self):
        from datetime import date
        addons_dir = str(Path(__file__).resolve().parents[1] / "addons")
        if addons_dir not in sys.path:
            sys.path.insert(0, addons_dir)
        from spending import said
        today = date(2026, 12, 23)
        with self.assertRaises(RuntimeError):
            said.span("march 0000", today)
        self.assertEqual(said.span("december 9999", today)[:2], (date(9999, 12, 1), date(9999, 12, 31)))
        self.assertEqual(said.span("february 2024", today)[:2], (date(2024, 2, 1), date(2024, 2, 29)))


def child(path, point):
    """Hands the message over and stops at that point until it is killed."""
    path = Path(path)
    agents.parts.stays = lambda *a: True
    a, host, apps = desk(file=path)
    app = apps["claude"]
    a.private = lambda *args: False
    a.look = lambda **kw: [dict(app="claude", ok=True, rows=app.list())]
    a.book, a.follow, a.LOOKS = Mock(), Mock(), .01
    def here():
        print(point, flush=True)
        threading.Event().wait(30)
    send = app.send
    def sending(*args, **kw):
        if point == "claimed":
            here()
        got = send(*args, **kw)
        with path.with_name("sent.txt").open("a", encoding="utf-8") as f:
            f.write("sent\n")
        if point == "sent":
            here()
        return got
    app.send = sending
    app.landed = lambda *args, **kw: here() or "landed"
    draft = a.was["kept"].pop()
    a.kept.append(draft)
    a.hand_over()


if __name__ == "__main__":
    child(*sys.argv[2:]) if sys.argv[1:2] == ["--child"] else unittest.main()
