"""Disposable local sessions and recording transports only."""
from agent_direct_test import Direct
import app, addressed, wake
from unittest.mock import patch
from types import SimpleNamespace
import unittest
import queue
import threading
import time
from unittest.mock import Mock

class Complete(BaseException):
    pass

class Joined(Direct):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(app.native, "locked", return_value=False))
        s = self.s = object.__new__(app.Session)
        s.host = self.h
        self.h.addons = {"agents": self.a}
        self.h.noted = Mock()
        self.h.shown = 0
        from pilot_fixture import recording
        self.h.terppilot = s.terppilot = recording(halted=False, guest=False, run=Mock(side_effect=AssertionError("planner")))
        s.epoch, s.state, s.alone, s.goals = 1, "live", True, -1
        s.lane, s.jobs = threading.RLock(), queue.Queue()
        s.wrote = s.onset = s.heard_from = time.perf_counter()
        s.asked = (s.wrote, s.wrote)
        s.mode, s.active, s.pending, s.outcome, s.going = "", None, None, None, None
        s.piece, s.recent, s.answered, s.breaths = ("",0), [], 0, []
        s.ears = SimpleNamespace(talking=False, hears_now=lambda: (False, time.perf_counter()))
        self.enterContext(patch.object(addressed, "HOLD", 0.))           # the wait for the rest of a request has tests of its own
        self.enterContext(patch.object(app.Session,"only_shown",False))
        s.takes = lambda *a: None
        s.from_phone = lambda: False
        s.playing, s.speaking, s.stilled, s.saying = 0., False, 0., ""
        s.push = self.h.push
        s.log = self.h.log
        s.voice = SimpleNamespace(sure=True,say=self.h.say,kind="local")
        self.enterContext(patch.object(app.access,"reads",return_value=False))
        s.offers = lambda before: {}
        s.rests = Mock(side_effect=Complete())
        s.aside = lambda: False
        import host
        self.h.awaits = host.Host.awaits.__get__(self.h)
        s.desktop = SimpleNamespace(current=Mock(side_effect=AssertionError("unrelated screen read")))
        self.h.desktop = s.desktop
        for obj, method, value in [(app.spare,"between",None),(app.spare,"hand",Mock()),
                                  (app.undo,"past",None),(app.sent,"BOOK",Mock(here=lambda:False,windows=lambda:({},{}))),
                                  (app.gaming,"brief",None)]:
            self.enterContext(patch.object(obj,method, (lambda s,t:t) if method=="brief" else value if method=="BOOK" else Mock(return_value=value)))

    def test_local_start_phrase_control(self):
        s = self.s
        server = object.__new__(app.Server)
        server.session, server.held = s, False
        server.settings = dict(wake=False, silent=False, phrase="Hey Terp")
        changes = []
        def save(**new):
            changes.append(new)
            server.settings.update(new)
            server.waits_for()
        server.set = save
        s.spoken_wake, s.speak = server.spoken_wake, Mock()
        s.ears.model, s.ears.level, s.near = object(), 1., 1.
        s.dictation = SimpleNamespace(on=False)
        s.wake = object.__new__(wake.Wake)
        s.wake.s, s.wake.mode, s.wake.told, s.wake.sound = s, "", None, queue.Queue()
        self.enterContext(patch.object(app.silent, "on", False))
        self.enterContext(patch.object(app.parts, "now", return_value={"ears": {"use": "auto"}}))
        server.waits_for()
        self.assertFalse(s.wake.listens())
        def deliver(text, cut=0):
            s.deliver_turn(text, time.perf_counter(), s.epoch, s.speech_cut + cut, None)
        on = "Turn on my start phrase listening."
        for text in ("Ask Hermes to " + on, "Do not " + on, on + " Never mind.", "Turn on the mic"):
            self.assertIsNone(wake.preference(text))
        ad = self.apps["t3"]
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Moon"))
        def choose():
            self.assertEqual(self.say("Hey use T3 Code and check the build")["status"], "ask")
            self.assertTrue(self.a.direct_pending())
        choose()
        deliver(on, -1)
        self.assertTrue(self.a.direct_pending())
        with patch.object(app.native, "locked", return_value=None):
            deliver(on)
        with patch.object(s, "from_phone", return_value=True):
            deliver(on)
        with patch.object(app.silent, "on", True):
            deliver(on)
        self.assertEqual(changes, [])
        deliver(on)
        self.assertFalse(self.a.direct_pending())
        self.assertIsNone(self.a.direct_request("Beacon"))
        self.assertEqual(s.wake.told, "Hey Terp")
        with patch.object(app.native, "locked", return_value=None):
            s.wake.look()
            self.assertFalse(s.wake.listens())
        s.wake.look()
        self.assertTrue(s.wake.listens())
        choose()
        deliver("Turn off start phrase listening.")
        self.assertFalse(self.a.direct_pending())
        self.assertIsNone(self.a.direct_request("the second one"))
        self.assertFalse(self.sink)
        self.assertEqual(changes, [dict(wake=True), dict(wake=False)])
        self.assertEqual(s.speak.call_count, 2)
        said = s.speak.call_args_list[0].args[0]
        for words in ("Hey Terp", *addressed.WAKES):
            self.assertIn(f"\u201c{words}\u201d", said)
        self.assertIn("microphone stays open", said)
        self.assertFalse(s.wake.listens())
        self.assertTrue(s.jobs.empty())
        s.terppilot.run.assert_not_called()

    def paused_hermes(self, tail, *, gap=1.35, active=False, ahead=False, interrupted=False):
        """Two settled local phrases. Run the real deadline if it precedes the next onset."""
        s = self.s
        ad = self.apps["hermes"]
        ad.chats = [ad.row(turn="running")]
        s.head = app.Head("") if ahead else None  # the empty preread was dequeued already
        s.active = "another task" if active else None
        s.trying = s.latest = s.begun = s.standing = s.delivering = None
        s.near = s.ears.level = s.ears.peak = .1
        s.voice.hush, s.voice.go_on = Mock(), Mock()
        s.saying, s.speaking, s.stilled, s.cut = "", False, 0., 0.
        s.off, s.dictation = (0., ""), SimpleNamespace(on=False)
        s.terppilot.roll, s.terppilot.clear = SimpleNamespace(on=False), threading.Event()
        s.stop, s.noted_here = Mock(), Mock()
        s.his_part = lambda: ""
        s.played = s.rung = s.in_line = lambda *a: False
        s.later = Mock()
        start = time.perf_counter() - 10
        s.turn_here("Hey Hermes!", start, start + 1, capture=s.voice_capture())
        self.assertTrue(s.jobs.empty())
        self.assertTrue(s.later.called)
        if gap > s.later.call_args.args[0]:
            s.turn_over(*s.piece, s.epoch)
            self.assertTrue(s.jobs.empty(), "an address alone cannot be a job")
        if ahead == "refreshed":
            s.head = app.Head("")
            s.jobs.put((s.epoch, "", [], s.head))
        if interrupted:
            s.saying = "Hermes Agent has a request in progress."
            s.cut = start + 1 + gap + .1
            s.speakers = Mock()
            self.enterContext(patch.object(wake, "clear_source", return_value=True))
        s.turn_here(tail, start + 1 + gap, start + 2 + gap, capture=s.voice_capture())
        if ahead == "refreshed":
            self.assertTrue(s.jobs.get_nowait()[-1].aborted_read)
        if s.piece[0]:
            s.turn_over(*s.piece, s.epoch)
        if not s.jobs.empty():
            self.assertEqual(s.jobs.qsize(), 1)
            self.assertEqual(s.jobs.queue[0][-1], "local-final")
            with self.assertRaises(Complete):
                s.carry_out()
        s.terppilot.run.assert_not_called()
        s.desktop.current.assert_not_called()
        self.assertFalse(self.h.asked)
        self.assertTrue(s.jobs.empty())

    def test_paused_hermes_stop(self):
        self.paused_hermes("Stop.", gap=.352)
        self.s.stop.assert_not_called()
        self.assertEqual(self.sink, [("hermes", "abc", "running")])

    def test_stop_across_handoff_speech(self):
        self.paused_hermes("Stop.", gap=.352, interrupted=True)
        self.s.stop.assert_not_called()
        self.assertEqual(self.sink, [("hermes", "abc", "running")])
        self.assertEqual(self.h.spoken, ["I asked Hermes to stop."])

    def test_silent_read_restarted_between_address_and_stop(self):
        self.paused_hermes("Stop.", gap=.352, ahead="refreshed")
        self.s.stop.assert_not_called()
        self.assertEqual(self.sink, [("hermes", "abc", "running")])

    def test_retired_read_is_not_pending_work(self):
        s = self.s
        pre = app.Head("")
        s.jobs.put((s.epoch, "", [], pre))
        self.assertFalse(s.address_queue_clear())
        pre.over(None)
        self.assertTrue(s.address_queue_clear())
        other = app.Head("Edit the draft")
        other.over(None)
        s.jobs.put((s.epoch, "", [], other))
        self.assertFalse(s.address_queue_clear())

    def test_paused_hermes_status(self):
        self.paused_hermes("What are you working on?")
        self.assertFalse(self.sink)
        self.assertIn("Login is working", str(self.h.spoken))

    def test_paused_hermes_short_status(self):
        self.paused_hermes("What’s the status?")
        self.assertFalse(self.sink)
        self.assertIn("Login is working", str(self.h.spoken))

    def test_paused_hermes_expired(self):
        self.paused_hermes("Stop.", gap=6.)
        self.assertFalse(self.sink)
        self.assertEqual(self.h.spoken, ["What should Hermes do?"])
        self.assertIsNone(self.s.address_open)              # "Stop" is no answer to that, and ends the wait

    def test_paused_hermes_local_work(self):
        self.paused_hermes("Stop.", gap=.352, active=True)
        self.assertFalse(self.sink)
        self.s.stop.assert_called_once()

    def test_paused_hermes_stop_all(self):
        self.paused_hermes("Stop everything.", gap=.352)
        self.assertFalse(self.sink)
        self.s.stop.assert_called_once_with(said="Stop everything.")

    def test_paused_hermes_preread(self):
        self.paused_hermes("Stop.", ahead=True)
        self.s.stop.assert_not_called()
        self.assertEqual(self.sink, [("hermes", "abc", "running")])

    def turn(self, raw):
        s = self.s
        if s.alone:
            s.onset = time.perf_counter()
            s.deliver_turn(raw,time.perf_counter(),s.epoch,s.speech_cut,None)
        else:
            ended = time.perf_counter()
            s.head = s.claim = s.trying = None
            s.piece, s.owed, s.covered = (raw,ended),ended,0
            s.off, s.truth = (0,""),("",0)
            s.put_off, s.turn, s.since = [],app.words.clean(raw),[]
            s.kept, s.raw, s.taken, s.phrase = "",raw,0,0
            s.whole(raw,ended,s.epoch)
            s.whole(raw,ended,s.epoch)
            self.assertEqual(s.taken,len(s.turn))
        self.assertEqual(s.jobs.qsize(),1)
        with self.assertRaises(Complete):
            s.carry_out()
        s.terppilot.run.assert_not_called()
        s.desktop.current.assert_not_called()
        self.assertFalse(self.h.asked)
        s.going = None
        self.assertTrue(self.h.spoken)

    def service(self, raw):
        s = self.s
        s.alone = False
        s.ears.level = .1
        s.voice.kind = "chatgpt"
        s.traced, s.handed, s.since, s.put_off = [], [], [], []
        s.covered = s.caught = s.near = s.owed = s.turned = 0
        s.head = s.claim = s.trying = s.put_by = None
        s.off, s.truth, s.silenced = (0, ""), ("", 0), (0, "")
        s.playing, s.dictation = False, SimpleNamespace(on=False)
        s.withheld = app.dictate.Withheld()
        s.terppilot.clear = threading.Event()
        s.closed, s.begun, s.quiet, s.began = 0, None, None, None
        s.running = lambda *_:False
        s.his_part = lambda:None
        s.played = s.moded = s.rung = s.in_line = s.beside = self.h.doing = lambda *_:False
        s.called_off = lambda *_:None
        s.onto = lambda *_:[]
        s.meant = lambda t:t
        s.turn, s.raw, s.kept, s.taken, s.phrase = app.words.clean(raw), raw, "", 0, 0
        s.ear = time.perf_counter()
        return s

    def test_ordinary_service(self):
        raw = "Open the calculator"
        s = self.service(raw)
        s.on_voice("handoff", dict(text=raw, talk=[]))
        self.assertEqual(list(s.jobs.queue), [(s.epoch, raw, [], None)])
        self.assertFalse(self.sink)

    def test_service_only(self):
        raw = "Hey Hermes, draft a test plan."
        s = self.service(raw)
        s.unheard(raw)
        s.on_voice("handoff", dict(text=raw, talk=[]))
        self.assertEqual(s.covered, 0)
        self.assertTrue(s.jobs.empty())
        self.assertFalse(self.sink)

    def test_service_first(self):
        self.service_race("Hey Hermes, draft a test plan.", True)

    def test_service_late(self):
        raw = "Hey Hermes, draft a test plan."
        s = self.service(raw)
        now = s.ear
        with patch.object(threading, "Timer") as timer, patch.object(threading, "Thread") as delayed:
            s.here(raw, now-1, now)
            with patch.object(s, "may_go_on", side_effect=(True,False,False)):         # when it comes, at the end of the wait, and once more before it goes on
                s.on_voice("handoff", dict(text="draft a wrong plan.", talk=[]))
                delayed.call_args.kwargs["target"]()
            self.assertEqual(s.piece,(raw,now))
            s.epoch += 1
            _, callback, args = timer.call_args.args
            callback(*args)
        self.assertTrue(s.jobs.empty())
        self.assertFalse(self.sink)

    def test_service(self):
        self.service_race("Hey Hermes, draft a test plan.", False)

    def service_race(self, raw, first):
        s = self.service(raw)
        now = s.ear
        def tool():
            s.on_voice("handoff", dict(text="draft a wrong plan.", talk=[]))
        with patch.object(threading, "Timer") as timer:
            if first:
                s.on_voice("heard", dict(text=raw, final=True))
                tool()
            s.here(raw, now-1, now)
            self.assertTrue(s.owed)
            tool()
            self.assertTrue(s.jobs.empty(), list(s.jobs.queue))
            _, callback, args = timer.call_args.args
            callback(*args)
            s.on_voice("handoff", dict(text=raw, talk=[]))
            callback(*args)
        self.assertEqual(s.jobs.qsize(), 1)
        self.assertEqual(s.jobs.queue[0][1::2], (raw, "whole"))
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(self.sink, [("hermes", "new", "draft a test plan.")])
        s.terppilot.run.assert_not_called()
        s.desktop.current.assert_not_called()
        self.assertFalse(self.h.asked)

    def repeated(self, order, duplicate=None, twice=False):
        raw, body = "Hey Hermes, draft a test plan.", "draft a test plan."
        s = self.service("")
        self.apps["hermes"].chats = [self.apps["hermes"].row()]
        s.ears.sound = object()
        s.ears.model = object()
        class Clock:
            now = time.perf_counter()
            def __getattr__(self, key): return getattr(time,key)
            def perf_counter(self): return self.now
            def sleep(self, delay): self.now += delay
        clock = Clock()
        self.enterContext(patch.object(app,"time",clock))
        later = []
        class Alarm:
            def __init__(self, delay, fn, args=()):
                self.at, self.fn, self.args = clock.now + delay, fn, args
            def start(self):
                if self.fn == s.whole: later.append(self)
            def cancel(self): pass
        self.enterContext(patch.object(threading,"Timer",Alarm))
        def local():
            s.here(raw, begin, end, capture=capture)
        def heard(text=raw):
            s.on_voice("heard", dict(text=text,final=True))
        def hand(text=raw):
            s.on_voice("handoff", dict(text=text,talk=[]))
        def fire():
            while later:
                timer = later.pop(0)
                clock.now = max(clock.now,timer.at)
                timer.fn(*timer.args)
        def check(n):
            fire()
            self.assertEqual(s.jobs.qsize(), n, (list(s.jobs.queue),s.claim,s.since,s.piece))
            if n:
                self.assertEqual(s.jobs.queue[0][1::2],(raw,"whole"))
                with self.assertRaises(Complete): s.carry_out()
        for idx in range(1 + int(twice)):
            begin = s.onset = s.heard_from = s.ears.since = clock.now + 1.
            end = s.ear = begin + 1.5
            capture = s.voice_capture()
            clock.now = end + .1
            if order == "service":
                heard()
                hand()
            local()
            if order == "local":
                heard()
                hand()
            if duplicate == "pending": local()
            check(1)
            if order == "late":
                heard()
                hand()
            if isinstance(duplicate, tuple):
                other, echo = duplicate
                other_start = s.onset = s.heard_from = s.ears.since = clock.now + .7
                other_end = s.ear = other_start + .9
                clock.now = other_end + .1
                s.here(other, other_start, other_end, capture=s.voice_capture())
                heard(other)
                hand(other)
                fire()
                if other.startswith("What's"):
                    self.assertEqual(s.jobs.qsize(), 1)
                    self.assertEqual(s.jobs.queue[0][1::2], (other, "whole"))
                    with self.assertRaises(Complete): s.carry_out()
                self.assertEqual(s.jobs.qsize(), 0, ("prior",list(s.jobs.queue)))
                self.assertEqual(len(self.sink), 1)
                self.assertEqual(len(self.h.spoken),1+int(other.startswith("What's")))
                previous = len(self.h.spoken)
                clock.now += .3
                if echo == 'full': heard()
                if echo == 'body': heard(body)
                hand() if echo=="full" else hand(body)
                fire()
                self.assertEqual(self.sink,[("hermes","abc",body)])
                self.assertEqual(s.jobs.qsize(),0)
                self.assertEqual(len(self.h.spoken),previous)
                s.terppilot.run.assert_not_called()
                self.assertFalse(self.h.asked)
                self.assertFalse(s.address_echo("Stop"))
                self.assertFalse(s.address_echo("Open the calculator."))
                clock.now += .7
                s.ears.since = s.heard_from = clock.now
                self.assertFalse(s.address_echo(body))
                clock.now += 1.
                s.here(body, s.ears.since, clock.now, capture=s.voice_capture())
                self.assertFalse(s.address_echo(body))
                return
            if duplicate == "full": heard()
            if duplicate == "stripped": heard(body)
            if duplicate == "local": local()
            hand(body)
            check(0)
            self.assertEqual(self.sink,[("hermes","abc",body)]*(idx+1),self.h.spoken)
            self.assertEqual(len(self.h.spoken),idx+1)
            s.terppilot.run.assert_not_called()
            s.desktop.current.assert_not_called()
            self.assertFalse(self.h.asked)

    for order in ("service","local","late"):
        for other in ("Could you", "What's going on in Hermes?"):
            for echo in ("full", "body", "tool"):
                locals()[f"test_delayed_{order}_{other[0]}_{echo}"] = lambda self,o=order,a=other,e=echo:self.repeated(o,(a,e))
        for duplicate in (None,"pending","local","full","stripped"):
            for twice in (False,True):
                locals()[f"test_repeat_{order}_{duplicate}_{twice}"] = lambda self,o=order,d=duplicate,t=twice:self.repeated(o,d,t)

    def test_turn(self):
        self.turn("Hey Hermes, draft a test plan.")
        self.assertEqual(self.sink,[("hermes","new","draft a test plan.")])
        stages = [e for e in self.h.pushed if e.get("do") in ("progress","status")]
        self.assertEqual([e["step"] for e in stages], ["Finding chat","Sending","Sent"])
        self.assertEqual(len({e["id"] for e in stages}), 1)

    def test_two_names_in_one_address(self):
        self.turn("Hey Hermes and OMP, check the password field.")
        self.assertEqual(self.sink, [(name, "new", "check the password field.") for name in ("hermes", "omp")])
        self.s.terppilot.run.assert_not_called()

    def test_ask_two_names(self):
        self.turn("Ask Hermes and OMP to check the password field.")
        self.assertEqual(self.sink, [(name, "new", "check the password field.") for name in ("hermes", "omp")])
        self.s.terppilot.run.assert_not_called()

    def test_named_reply_does_not_answer_a_card(self):
        ad = self.apps["hermes"]
        ad.chats = [ad.row()]
        ad.read = lambda *a, **kw: [dict(role="agent", text="Add tests too?")]
        self.s.pending = {"question": "Save?"}
        got = addressed.run(self.s, "Hey Hermes, yes, do that", lambda: False)
        self.assertIn("open question", got["say"])
        self.assertFalse(self.sink)
        self.assertEqual(self.s.pending, {"question": "Save?"})

    def test_named_request_after_a_pause_is_not_a_local_reply(self):
        for text in ("Hey Terp, open settings", "Hey TerpPilot, stop"):
            addressed.opened(self.s, "Hey OMP")
            self.assertEqual(addressed.joined(self.s, text), text)
        self.assertFalse(self.sink)

    def project(self, answer, key):
        ad = self.apps["t3"]
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Moon"))
        self.turn("Hey use T3 Code and check the build")
        self.assertFalse(self.sink)
        self.assertTrue(self.a.direct_pending())
        self.assertIn("Beacon", str(self.h.spoken))
        self.turn(answer)
        self.assertEqual(self.sink,[("t3",key,"check the build")])
        self.assertFalse(self.a.direct_pending())

    def test_goes_on_before_it_left(self):
        """He speaks again while the request still waits: one message, and nothing for the planner."""
        now = time.perf_counter()
        said = [(True, now), (True, now), (False, now + 9)]
        def hears():
            if len(said) == 2:
                self.s.takes_turn("and make it twice as fast.", self.s.address_sent.ended + 1.5, self.s.address_sent.ended + 2.5, capture=self.s.voice_capture())
            return said.pop(0) if len(said) > 1 else said[0]
        self.s.hears_now = hears
        s = self.s
        s.voice.hush, s.voice.go_on = Mock(), Mock()
        s.near = s.ears.level = s.ears.peak = .1
        s.trying = s.latest = s.begun = s.standing = s.delivering = s.head = None
        s.cut, s.off, s.dictation = 0., (0., ""), SimpleNamespace(on=False)
        s.noted_here = Mock()
        s.played = s.rung = s.in_line = lambda *a: False
        self.turn("Hey Hermes, find the slowest test")
        self.assertEqual(self.sink, [("hermes", "new", "find the slowest test and make it twice as fast.")])

    def starting_hermes(self, meanwhile):
        """An app that takes long to start, and what he says until the message is written."""
        ad = self.apps["hermes"]
        ad.joins_late = True
        new = ad.new
        def slow(text, *, late=None, **options):
            meanwhile()
            return new(late(text) if late else text, **options)
        ad.new = slow

    def test_goes_on_while_the_app_starts(self):
        """The wait is over and Hermes is still starting: his words are written with the beginning, not as a new request."""
        s, heard = self.s, []
        s.hears_now = lambda: (False, time.perf_counter() + 9)
        def goes_on():
            last = s.address_sent
            heard.append(addressed.follows(s, "and when it was last changed.", last.ended + 1.7))
        self.starting_hermes(goes_on)
        self.turn("Hey Hermes, find out who wrote this file.")
        self.assertEqual((heard, self.sink), ([""], [("hermes", "new", "find out who wrote this file. and when it was last changed.")]))
        self.assertTrue(s.address_sent.left)

    def test_taken_back_or_moved_while_the_app_starts(self):
        """He goes on, and then takes it back or meant OMP: Hermes gets nothing, and what moves is all of it."""
        import recall
        s, seen = self.s, []
        s.hears_now = lambda: (False, time.perf_counter() + 9)
        def goes_on():
            last = s.address_sent
            seen.append((addressed.follows(s, "and when it was last changed.", last.ended + 1.7), recall.of(s).take(said, last.ended + 3), recall.of(s).flight.body))
        self.starting_hermes(goes_on)
        self.enterContext(patch.object(recall.Recall, "send"))
        for said in ("No, wait.", "No, I meant OMP."):
            with self.subTest(said=said):
                seen.clear()
                goal = "Hey Hermes, find out who wrote this file."
                addressed.sent(s, goal, time.perf_counter())
                self.assertEqual(addressed.run(s, goal, lambda: False)["status"], "stopped")
                self.assertEqual(seen, [("", True, "find out who wrote this file. and when it was last changed.")])
                self.assertFalse(self.sink)

    def test_command_for_this_pc_does_not_end_the_request(self):
        """A timer while Hermes starts: it waits its turn, and Hermes still gets its request. It replaces only work of this PC."""
        s, seen = self.s, []
        s.hears_now = lambda: (False, time.perf_counter() + 9)
        s.in_video, s.near, s.ears.level = lambda *a: False, .1, .1
        s.dictation, s.line, s.unasked = SimpleNamespace(on=False), SimpleNamespace(first=Mock()), Mock()
        s.terppilot.roll = SimpleNamespace(on=False, stop=Mock())
        s.head = None
        def says():
            began = time.perf_counter()
            for text in ("Set a timer for ten minutes.", "What time is it?", "Open YouTube."):
                seen.append(s.steer(text, began, confirmed=True))
        self.starting_hermes(says)
        self.turn("Hey Hermes, draft a test plan.")
        self.assertEqual(seen, [False] * 3)
        self.assertEqual(self.sink, [("hermes", "new", "draft a test plan.")])
        s.active, s.terppilot.halted, s.terppilot.gone = "find the invoice from May", False, lambda: False
        s.terppilot.live_task = app.LiveTask(s.epoch)
        self.assertTrue(s.steer("Set a timer for ten minutes.", time.perf_counter(), confirmed=True))

    def test_what_comes_while_the_app_starts_is_judged_too(self):
        s = self.s
        s.hears_now = lambda: (False, time.perf_counter() + 9)
        self.starting_hermes(lambda: addressed.follows(s, "the password is sunshine", s.address_sent.ended + 1.7))
        self.turn("Hey Hermes, log in to the test server and")
        self.assertFalse(self.sink)
        self.assertIn("private value", str(self.h.spoken))

    def test_end_was_given_before_the_beginning_had_a_chat(self):
        """The end stands in line while the beginning is still on its way. Which chat it is for shows when its turn comes."""
        s, ad = self.s, self.apps["hermes"]
        turn = {}
        def goes_on():
            last = s.address_sent
            last.left = True                    # it is being written this moment
            turn["rest"] = addressed.follows(s, "and when it was last changed.", last.ended + 1.7)
            addressed.sent(s, turn["rest"], last.ended + 3)
        new = ad.new
        ad.new = lambda *a, **k: (goes_on(), new(*a, **k))[1]
        self.turn("Hey Hermes, find out who wrote this file.")
        free, sent = threading.Event(), threading.Event()
        ad.chats = [ad.row(turn="running")]
        def after_turn(conv, cancelled):
            self.assertTrue(free.wait(3))
            ad.chats = [ad.row()]
            return ad.chats[0]
        ad.after_turn = after_turn
        self.follow.side_effect = lambda *a, **k: sent.set()
        got = addressed.run(s, turn["rest"], lambda: False)
        self.assertEqual(got["status"], "done")
        self.assertFalse(self.h.asked or sent.is_set())
        free.set()
        self.assertTrue(sent.wait(3))
        self.assertEqual(self.sink[-1], ("hermes", "abc", "and when it was last changed."))

    def test_end_of_a_request_that_failed(self):
        s = self.s
        first = addressed.Sent("Hey Hermes", "find out who wrote this file", time.perf_counter() - 3)
        first.left = True
        s.address_sent = first
        rest = addressed.follows(s, "and when it was last changed", first.ended + 1.7)
        addressed.sent(s, rest, first.ended + 2.5)
        first.failed = True
        self.assertEqual(addressed.run(s, rest, lambda: False)["status"], "stopped")
        self.assertFalse(self.sink)

    def test_goes_on_after_it_left(self):
        """It is an addition then, for the same chat and word for word, though it has a verb of its own."""
        for app_name, chat in (("Hermes", "hermes"), ("OMP", "omp"), ("T3 Code", "t3")):
            with self.subTest(app=app_name):
                self.sink.clear()
                self.turn(f"Hey {app_name}, find the slowest test")
                self.apps[chat].chats = [self.apps[chat].row()]
                self.turn("and make it twice as fast.")
                self.assertEqual([(x[0], x[2]) for x in self.sink], [(chat, "find the slowest test"), (chat, "and make it twice as fast.")])
                self.assertEqual(self.sink[1][1], "abc")

    def test_name(self):
        self.project("Beacon","a")

    def test_acoustic_rank(self):
        self.project("2nd 1","b")

    def test_acoustic_status(self):
        self.turn("What's going on in TE3 code?")
        self.assertFalse(self.sink)
        self.assertIn("T3 Code", str(self.h.spoken))

    def test_negative_project_name(self):
        ad = self.apps["t3"]
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Neither"))
        self.turn("Hey use T3 Code and check the build")
        self.assertTrue(self.a.direct_pending())
        self.turn("Neither.")
        self.assertFalse(self.sink)

    def test_homophone_projects(self):
        ad = self.apps["t3"]
        ad.workspaces = [dict(ad.workspaces[0], title="Chat 1"),
                         dict(ad.workspaces[0], id="b", title="Chat One")]
        self.turn("Use T3 Code in Chat one project to check the build")
        self.assertFalse(self.sink)
        self.assertTrue(self.a.direct_pending())
        self.assertIn("Which T3 Code project", str(self.h.spoken))
        self.turn("Cancel that")
        self.assertFalse(self.a.direct_pending())
        self.assertFalse(self.sink)

    def test_spoken_project_number(self):
        self.s.alone = False
        self.apps["t3"].workspaces[0]["title"] = "Chat 1"
        self.turn("Use T3 Code in Chat one project to check the build")
        self.assertEqual(self.sink, [("t3", "a", "check the build")])
        self.assertIn("Chat 1", str(self.h.spoken))

    def test_second(self):
        self.s.alone = False
        self.project("second one","b")

    def test_status(self):
        self.turn("What's going on in Hermes?")
        self.assertFalse(self.sink)
        self.assertIn("Hermes",str(self.h.spoken))

    def test_omp(self):
        self.turn("Hey OMP, check the build")
        self.assertEqual(self.sink,[("omp","new","check the build")])

    def omp_handoff_interrupted(self, switch, acknowledged, *, spoken=False):
        from agent_connect.core import receipt_for
        from agent_connect.mailbox import Uncertain

        s, ad = self.s, self.apps["omp"]
        ad.chats = [ad.row()]
        s.showing, s.off = threading.RLock(), (0., "")
        s.wake = s.standing = s.head = s.trying = None
        s.ears.level = s.near = .1
        s.dictation = SimpleNamespace(on=False, drop=Mock())
        s.voice.hush, self.h.stop = Mock(), Mock()
        s.terppilot.roll = SimpleNamespace(stop=Mock())
        s.terppilot.brain = s.terppilot.serving = None
        s.terppilot.past = SimpleNamespace(done=[])
        s.terppilot.midway = app.TerpPilot.midway.__get__(s.terppilot)
        s.line = SimpleNamespace(first=Mock())
        s.in_video = lambda *a: False

        def send(conv, text, **kw):
            self.assertFalse(kw["cancelled"]())
            self.sink.append((conv["id"], text))
            if switch:
                s.address_sent.ended -= 9       # long after the request, so it is no part of it
                s.deliver_turn("Open calculator", time.perf_counter(), s.epoch, s.speech_cut, None)
            else:
                s.stop(said="Stop." if spoken else "")
            if acknowledged:
                return receipt_for(text)
            raise Uncertain("omp")

        ad.send = send
        s.deliver_turn("Hey OMP, check the build", time.perf_counter(), s.epoch, s.speech_cut, None)
        self.assertEqual(s.jobs.qsize(), 1)
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(self.sink, [("abc", "check the build")])
        told = "OMP has it." if acknowledged else "I couldn't verify the result in OMP. I haven't retried."
        self.assertEqual(self.h.spoken, [told] if switch else ["I stopped waiting for OMP."] if spoken else [])
        self.assertFalse(self.h.asked)
        self.assertEqual(self.follow.call_count, int(switch and acknowledged))         # his next command does not cost him the answer
        s.terppilot.run.assert_not_called()
        s.desktop.current.assert_not_called()
        self.assertEqual(s.jobs.qsize(), int(switch))
        old = [e for e in self.h.pushed if e.get("t") == "result"]
        self.assertEqual([e["status"] for e in old], [("done" if acknowledged else "fail") if switch else "stopped"])
        if switch:
            self.h.spoken.clear()
            self.assertEqual(s.jobs.queue[0][1], "Open calculator")
            s.desktop.current = Mock(return_value=SimpleNamespace())
            s.terppilot.run = Mock(return_value=dict(status="answer", say="Replacement result.", calls=0, steps=[]))
            with self.assertRaises(Complete):
                s.carry_out()
            self.assertEqual(s.terppilot.run.call_count, 1)
            self.assertEqual(s.terppilot.run.call_args.args[0], "Open calculator")
            self.assertEqual(self.h.spoken, ["Replacement result."])
            self.assertTrue(s.jobs.empty())
            self.assertEqual(self.sink, [("abc", "check the build")])
            last = next(i for i,e in enumerate(self.h.pushed) if e.get("t") == "working" and e.get("text") == "Open calculator")
            self.assertFalse(any(e.get("t") == "agent" for e in self.h.pushed[last:]))
            self.assertEqual([e["text"] for e in self.h.pushed[last:] if e.get("t") == "result"], ["Replacement result."])
        self.assertEqual(old[0]["text"], told if switch else "", "OMP may have the message. Never claim nothing changed.")

    def test_spoken_stop_while_agent_handoff_is_uncertain(self):
        self.omp_handoff_interrupted(False, False, spoken=True)

    def test_omp_stop_during_ack(self):
        self.omp_handoff_interrupted(False, True)

    def test_omp_stop_after_claim(self):
        self.omp_handoff_interrupted(False, False)

    def test_omp_goes_on_during_ack(self):
        self.omp_handoff_interrupted(True, True)

    def test_omp_goes_on_after_claim(self):
        self.omp_handoff_interrupted(True, False)

    def test_every_phrase_that_is_shown_wakes(self):
        self.assertEqual([addressed.wake_target(x + ", check the build") for x in addressed.WAKES], ["hermes", "omp", "t3"])

    def test_omp_spoken_name_requires_instruction(self):
        for ordinary in ("Oh my pie, that is hot", "Hey oh my pie, that is hot",
                         "Hey, oh my", "Hey, oh my pine tree"):
            self.assertFalse(addressed.wake_target(ordinary))
            self.assertFalse(addressed.mentions(ordinary))
        self.assertEqual(addressed.wake_target("Hey, ask oh my pi to check the build"), "omp")
        self.turn("Ask oh my pi to check the build")
        self.assertEqual(self.sink, [("omp", "new", "check the build")])

    def test_omp_conversation_during_other_app_choice(self):
        ad = self.apps["t3"]
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Moon"))
        self.turn("Hey use T3 Code and run tests")
        self.assertTrue(self.a.direct_pending())
        self.turn("Oh my pie, that is hot")
        self.assertFalse(self.sink or self.a.direct_pending())

    def test_lock(self):
        def push(**event):
            self.h.push(**event)
            if event.get("step") == "Sending":
                app.native.locked.return_value = True
        self.s.push = push
        result = addressed.run(self.s,"Hey Hermes, review the tests",lambda:False)
        self.assertEqual(result["status"],"stopped")
        self.assertFalse(self.sink)
        self.assertEqual(self.h.pushed[-1]["state"],"stopped")

    def test_hermes_status_hidden_before_delivery(self):
        import privacy
        ad = self.apps["hermes"]
        ad.chats = [ad.row(title="Juniper", turn="active")]
        ad.read = lambda *a, **kw: [dict(role="agent", text="Orchid build is running.")]
        for stage in ("visible", "status", "receipt", "log", "noted", "result"):
            with self.subTest(stage=stage), patch.object(privacy, "names", privacy.Names(self.h.data / stage)):
                self.h.spoken.clear()
                self.h.logged.clear()
                self.h.pushed.clear()
                before = self.a.session_rules()
                def push(**event):
                    self.h.push(**event)
                    if (event.get("do") or event["t"]) == stage:
                        privacy.names.add("Juniper")
                self.h.noted.side_effect = (lambda *_: privacy.names.add("Juniper")) if stage == "noted" else None
                app.sent.BOOK.over.side_effect = (lambda *_: privacy.names.add("Juniper")) if stage == "receipt" else None
                def log(kind, **data):
                    self.h.log(kind, **data)
                    if kind == "result" and stage == "log":
                        privacy.names.add("Juniper")
                self.s.log = log
                self.s.push = push
                self.s.deliver_turn("What's going on in Hermes?", time.perf_counter(), 1, self.s.speech_cut, None)
                with self.assertRaises(Complete):
                    self.s.carry_out()
                self.s.going = None
                self.assertEqual(before != self.a.session_rules(), stage != "visible")
                self.assertFalse(self.sink or self.h.asked)
                self.s.terppilot.run.assert_not_called()
                for marker in ("Juniper", "Orchid"):
                    if stage == "visible":
                        self.assertIn(marker, str(self.h.spoken))
                    else:
                        # The result was already visible if the rule changed on its own push.
                        if stage in ("status", "receipt"):
                            self.assertNotIn(marker, str(self.h.logged))
                        if stage in ("status", "receipt", "log"):
                            self.assertNotIn(marker, str(self.s.outcome))
                        if stage != "result":
                            self.assertNotIn(marker, str(self.h.pushed))
                        self.assertNotIn(marker, str(self.h.spoken))

    def live_status(self, stage):
        """A call is open. The title becomes private after the result was allowed."""
        import privacy, speech
        self.enterContext(patch.object(privacy, "names", privacy.Names(self.h.data / stage)))
        goal = "What's going on in Hermes?"
        s = self.service(goal)
        s.alone = True
        s.news, s.speaking, s.saying, s.spoke = [], False, "", 0
        s.secret = lambda _: False
        self.h.heard, s.cut_short = Mock(), Mock()
        with patch.object(threading, "Thread"):
            v = s.voice = speech.LocalVoice(s.on_voice, s.push)
        v.start(None)
        v.know = Mock()
        engine = Mock(least=0, english=True)
        engine.speaks.return_value = True
        engine.wav.return_value = bytes(96)
        self.enterContext(patch.object(speech, "choose", return_value=engine))
        self.enterContext(patch.object(app, "answers", lambda _, t: t))
        self.enterContext(patch.object(app.silent, "typed", lambda t: t))
        self.enterContext(patch.object(app.tongue, "say", lambda t: t))
        self.enterContext(patch.object(threading, "Timer"))
        ad = self.apps["hermes"]
        ad.chats = [ad.row(title="Juniper", turn="active")]
        ad.read = lambda *a, **kw: [dict(role="agent", text="Orchid build is running.")]
        before = self.a.session_rules()

        def catch_up():
            if stage == "catchup":
                privacy.names.add("Juniper")

        self.h.narrate = SimpleNamespace(catch_up=catch_up)
        s.deliver_turn(goal, time.perf_counter(), s.epoch, s.speech_cut, None)
        with self.assertRaises(Complete):
            s.carry_out()
        s.going = None
        if stage in ("queued", "locked"):
            self.assertIn("Juniper", str([line[1] for line in v.saying]))
            if stage == "locked":
                self.enterContext(patch.object(app.native, "locked", return_value=True))
            else:
                privacy.names.add("Juniper")
        self.assertEqual(before != self.a.session_rules(), stage in ("catchup", "queued"))
        if stage in ("catchup", "queued"):
            self.assertTrue(privacy.names.hides("Hermes", "Juniper"))
        barrier = len(self.h.pushed)
        v.lines.put((None, "", False))
        v.talk()
        generated = [call.args[0] for call in engine.wav.call_args_list if call.args[0] != "Ready."]
        sent = [x["n"] for x in self.h.pushed[barrier:] if x.get("t") == "speak" and x.get("wav")]
        for n in sent:
            v.spoke(n, False)
            v.spoke(n, True)
        spoken = [x.get("text") for x in self.h.pushed[barrier:] if x.get("t") == "said" and x.get("final")]
        self.assertFalse(self.sink or self.h.asked)
        s.terppilot.run.assert_not_called()
        s.desktop.current.assert_not_called()
        for marker in ("Juniper", "Orchid"):
            self.assertEqual(marker in str(generated), stage == "visible")
            self.assertEqual(marker in str(spoken), stage == "visible")
            if stage in ("queued", "locked"):
                self.assertNotIn(marker, s.lastly)

    def test_live_status_visible(self):
        self.live_status("visible")

    def test_live_status_hidden_during_catch_up(self):
        self.live_status("catchup")

    def test_live_status_hidden_in_queue(self):
        self.live_status("queued")

    def test_live_status_locked_in_queue(self):
        self.live_status("locked")

    def test_interrupt_does_not_detach_reply_from_owner(self):
        import privacy, speech
        s = self.s
        s.last = s.rest = None
        s.news, s.secrets = [], []
        self.h.heard = Mock()
        conv = self.apps["hermes"].row(title="Juniper")
        key = conv["app"], conv["id"]
        with patch.object(privacy, "names", privacy.Names(self.h.data / "cut")), patch.object(threading, "Timer"):
            with patch.object(threading, "Thread"), patch.object(speech, "Engine", side_effect=AssertionError("audio")):
                voice = s.voice = speech.LocalVoice(s.on_voice, self.h.push)
                voice.start(None)
            for change in ("replaced", "hidden"):
                of = self.a.answers[key] = dict(conv=conv, reply_id=77, heard=False)
                reply = of, s.speech_cut, of["reply_id"]
                self.assertTrue(s.current_reply(reply))
                s.speak("Juniper says hello. Orchid was changed.", reply=reply)
                self.assertEqual(len(voice.saying), 2)
                if change == "hidden":
                    voice.spoke(voice.saying[0][0], True, audible=False)
                    privacy.names.add("Juniper")
                else:
                    self.a.answers[key] = dict(of, reply_id=78)
                self.assertFalse(s.current_reply(reply))
                before, s.log = len(s.recent), Mock()
                voice.hush()
                self.assertFalse(of["heard"])
                self.assertNotIn("Orchid", str((s.rest, s.lastly, s.recent[before:], s.log.call_args_list)))

    def test_interrupted_status_resumes_only_in_its_original_scope(self):
        import host, narrate, privacy, speech
        h, s = self.h, self.s
        h.s, h.busy, h.private, h.heard = s, host.Host.busy.__get__(h), Mock(), Mock()
        s.secrets, s.news = [], []
        service = narrate.Narrate(h)
        ad = self.apps["hermes"]
        ad.chats = [ad.row(title="Juniper", turn="active")]
        ad.read = lambda *a, **kw: [dict(role="agent", text="Orchid build is running.")]
        with patch.object(privacy, "names", privacy.Names(h.data / "resume")), patch.object(threading, "Timer"):
            with patch.object(threading, "Thread"), patch.object(speech, "Engine", side_effect=AssertionError("audio")):
                voice = s.voice = speech.LocalVoice(s.on_voice, h.push)
                voice.start(None)
            s.deliver_turn("What's going on in Hermes?", time.perf_counter(), s.epoch, s.speech_cut, None)
            with self.assertRaises(Complete):
                s.carry_out()
            s.going = None
            self.assertEqual(len(voice.saying), 2)
            voice.spoke(voice.saying[0][0], True, audible=False)
            s.speech_cut += 1
            s.log = Mock()
            before = len(s.recent)
            voice.hush()
            self.assertNotIn("Orchid", str(s.log.call_args_list) + str(s.recent[before:]))
            self.assertIn("Orchid", s.rest["text"])
            s.desktop.current = Mock(return_value=None)

            def go_on(goal, *args, **kw):
                self.assertEqual(goal, "go on")
                step = service.quick(goal, None)
                self.assertEqual(step["act"], "on")
                answer = app.door.step(h, service, step, None, lambda: False)
                return dict(status="answer", say=answer, steps=[step], calls=0)

            s.terppilot.run = Mock(side_effect=go_on)
            s.jobs.put((s.epoch, "go on", [], None))
            with self.assertRaises(Complete):
                s.carry_out()
            self.assertEqual([line[1] for line in voice.saying], ["Last reply: Orchid build is running."])
            privacy.names.add("Juniper")
            with voice.lock:
                self.assertIsNone(voice._current(voice.saying[0][0]))
            self.assertFalse(self.sink or h.asked)

    def test_hermes_status_stays_private_through_speech(self):
        self.status_speech("hidden", ("visible", "narration", "queue", "playback", "retry", "clear", "reader"))

    def test_hermes_status_loses_local_ownership(self):
        self.s.from_phone = app.Session.from_phone.__get__(self.s)
        for change in ("locked", "unknown", "phone"):
            self.status_speech(change, ("narration", "queue", "playback", "retry"))

    def status_speech(self, change, stages):
        import privacy, speech
        ad = self.apps["hermes"]
        ad.chats = [ad.row(title="Juniper", turn="active")]
        ad.read = lambda *a, **kw: [dict(role="agent", text="Orchid build is running.")]
        for stage in stages:
            with self.subTest(change=change, stage=stage), patch.object(privacy, "names", privacy.Names(self.h.data / stage)):
                self.s.job = None
                app.native.locked.return_value = False
                def invalidate():
                    if change == "hidden":
                        privacy.names.add("Juniper")
                    elif change == "phone":
                        self.s.job = (*self.s.job[:-1], SimpleNamespace(phone="Other device"))
                    else:
                        app.native.locked.return_value = True if change == "locked" else None
                with patch.object(speech.threading, "Thread"), patch.object(speech, "Engine", side_effect=AssertionError("audio")):
                    voice = self.s.voice = speech.LocalVoice(self.s.on_voice, self.h.push)
                    voice.start(None)
                self.s.lastly = self.s.saying = ""
                ask, say = app.door.ask, voice.say
                after_narration = False
                def before(*args, **kw):
                    nonlocal after_narration
                    if args[1:3] == ("narrate", "catch_up"):
                        after_narration = True
                        if stage == "narration":
                            invalidate()
                    return ask(*args, **kw)
                def enqueue(text, **kw):
                    if stage == "queue":
                        invalidate()
                    return say(text, **kw)
                def reader():
                    if stage == "reader" and after_narration:
                        invalidate()
                        return True
                    return False
                with patch.object(app.door, "ask", before), patch.object(voice, "say", enqueue), patch.object(threading, "Timer"), \
                        patch.object(app.access, "reads", reader), patch.object(self.s, "give") as give:
                    self.s.deliver_turn("What's going on in Hermes?", time.perf_counter(), self.s.epoch, self.s.speech_cut, None)
                    with self.assertRaises(Complete):
                        self.s.carry_out()
                    self.s.going = None
                self.assertFalse(self.sink or self.h.asked)
                if stage in ("narration", "queue", "reader"):
                    give.assert_not_called()
                    self.assertFalse(voice.saying)
                    self.assertIsNone(self.s.last)
                    self.assertNotIn("Orchid", self.s.lastly)
                    continue
                self.assertIn("Juniper", str(voice.saying))
                self.assertIn("Orchid", str(voice.saying))
                if stage == "playback":
                    first = voice.saying[0][0]
                    voice.say("A separate announcement.")
                    invalidate()
                    with voice.lock:
                        self.assertIsNone(voice._current(first))
                    self.assertEqual([line[1] for line in voice.saying], ["A separate announcement."])
                else:
                    last = self.s.last
                    self.assertIsNotNone(last)
                    voice.hush()
                    if stage == "retry":
                        invalidate()
                    if stage == "clear":
                        self.s.last = None
                    self.s.tell_again(last)
                    self.assertEqual("Orchid" in str(voice.saying), stage == "visible")

    def test_ordinary_answer_during_privacy_change(self):
        import privacy
        self.s.desktop.current = Mock(return_value=None)
        self.s.terppilot.run = Mock(return_value=dict(status="answer", say="The sum is ten.", steps=[], calls=0))
        with patch.object(privacy, "names", privacy.Names(self.h.data / "ordinary")):
            self.h.noted.side_effect = lambda *_: privacy.names.add("Juniper")
            self.s.jobs.put((self.s.epoch, "Add seven and three", [], None))
            with self.assertRaises(Complete):
                self.s.carry_out()
            self.assertTrue(privacy.names.hides("Hermes", "Juniper"))
            self.assertEqual(self.h.spoken, ["The sum is ten."])
            self.assertFalse(self.sink)

    def test_locked_on_receipt(self):
        def push(**event):
            self.h.push(**event)
            if event.get("t") == "result":
                app.native.locked.return_value = None
        self.s.push = push
        self.s.deliver_turn("What's going on in Hermes?",time.perf_counter(),1,self.s.speech_cut,None)
        with self.assertRaises(Complete):
            self.s.carry_out()
        self.assertFalse(self.h.spoken)
        self.assertIsNone(app.native.locked.return_value)

    def test_hermes_status_scope(self):
        import json
        from agent_connect.adapters.hermes import HermesAdapter, _Chat, _Turn, ConnectError
        root = self.h.data
        (root / "hermes_chats.json").write_text(json.dumps(dict(profile=str(root), chats=[
            dict(id="cold", title="Remembered", cwd=str(root), binding="saved", updated=time.time())])))
        adapter = self.apps["hermes"] = HermesAdapter(home=root, data=root)
        self.assertEqual(len(adapter.list()), 1)
        adapter._connect = Mock(side_effect=AssertionError("unexpected ACP"))
        self.s.alone = False

        def status():
            self.h.spoken.clear()
            self.h.pushed.clear()
            self.turn("What's going on in Hermes?")
            self.assertEqual(len(self.h.spoken), 1)
            self.assertFalse(self.sink)
            adapter._connect.assert_not_called()
            chip = next(e for e in self.h.pushed if e.get("do") == "status")
            return self.h.spoken[0], chip["step"]

        def unknown(case):
            with self.subTest(case=case):
                say, chip = status()
                self.assertNotIn(chip, ("Idle", "Done"))
                self.assertNotIn("Last reply", say)
                self.assertNotIn(" is idle", say)
                self.assertNotIn(" is done", say)

        unknown("restored")
        chat = _Chat("live", "Beacon", str(root), "key", time.time()-90)
        receipt = _Turn(chat.id, {"id":"verified"}, None)
        receipt.finished.set()
        chat.recent.append(receipt)
        chat.add(dict(role="agent", text="Build passed."))

        def arrived(*args):
            adapter._chats[chat.id] = chat
            return ""

        with patch.object(adapter, "local_status", side_effect=arrived):
            unknown("arrival during lookup")
        adapter._chats[chat.id] = chat
        with self.subTest(case="cold reference must not mask a verified reply"):
            self.assertIn("Build passed.", status()[0])
        adapter._chats.pop("cold")
        with patch.object(adapter, "read", side_effect=ConnectError("read failed")):
            unknown("failed read")
        read = adapter.read

        def replacing(*args, **kw):
            result = read(*args, **kw)
            chat.revision += 1
            return result

        with patch.object(adapter, "read", side_effect=replacing):
            unknown("changed while reading")
        chat.turn = _Turn(chat.id, {"id":"running"}, None)
        self.assertEqual(status()[1], "Working")
        chat.turn = None
        receipt.stop_requested = True
        unknown("stop requested")

    def test_terminal(self):
        import sqlite3
        from agent_connect.adapters.hermes import HermesAdapter
        adapter = self.apps["hermes"] = HermesAdapter(home=self.h.data)
        db = sqlite3.connect(self.h.data/"state.db")
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE sessions(id,title,cwd,ended_at,source,hidden,archived,parent_session_id,chat_id,profile_name);
            CREATE TABLE messages(id,session_id,role,timestamp);
            INSERT INTO sessions VALUES (1,'Example','',NULL,'cli',0,0,NULL,NULL,'default'),
            (2,'Hidden','',NULL,'cli',1,0,NULL,NULL,'default'), (3,'Elsewhere','',NULL,'cli',0,0,NULL,NULL,'other');
            INSERT INTO messages VALUES (1,1,'assistant',unixepoch()-125),(2,2,'user',unixepoch()),(3,3,'user',unixepoch());
        """)
        self.turn("What's going on in Hermes?")
        self.assertIn("Hermes replied 2 minutes ago",str(self.h.spoken))
        self.assertEqual(adapter.list(),[])
        self.assertFalse(adapter.local_status(lambda *_:True,lambda:False))
        self.assertFalse(self.sink)

        # A metadata query must not cross a profile or privacy boundary.
        visible = lambda *_: False
        def status():
            return adapter.local_status(visible, lambda: False)

        db.executescript("""
            ALTER TABLE sessions ADD COLUMN is_hidden INTEGER DEFAULT 0;
            ALTER TABLE sessions ADD COLUMN is_archived INTEGER DEFAULT 0;
            ALTER TABLE sessions ADD COLUMN group_id;
            ALTER TABLE sessions ADD COLUMN thread_id;
            ALTER TABLE sessions ADD COLUMN chat_type;
            ALTER TABLE sessions ADD COLUMN model_config TEXT;
            ALTER TABLE messages ADD COLUMN active INTEGER NOT NULL DEFAULT 1;
            ALTER TABLE messages ADD COLUMN compacted INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE messages ADD COLUMN _compressed_summary INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE messages ADD COLUMN tool_calls TEXT;
            ALTER TABLE messages ADD COLUMN finish_reason TEXT;
        """)
        for column, masked in (("is_hidden", 1), ("is_archived", 1), ("group_id", "g"),
                               ("thread_id", "t"), ("chat_type", "group"), ("parent_session_id", "s"),
                               ("archived", 1), ("model_config", '{"_delegate_from":"original"}'),
                               ("model_config", "{"), ("title", b"unreadable"), ("cwd", b"unreadable"),
                               ("ended_at", "broken"), ("ended_at", time.time()+3600)):
            with self.subTest(column=column):
                original = db.execute(f"SELECT {column} FROM sessions WHERE id=1").fetchone()[0]
                with db:
                    db.execute(f"UPDATE sessions SET {column}=? WHERE id=1", (masked,))
                self.assertEqual(status(), "")
                with db:
                    db.execute(f"UPDATE sessions SET {column}=? WHERE id=1", (original,))
        db.executescript("""
            INSERT INTO messages(id,session_id,role,timestamp) VALUES(4,1,'user','bad'),(5,1,'user',unixepoch()+600);
            INSERT INTO messages(id,session_id,role,timestamp) VALUES(6,1,'user',unixepoch()-200);
        """)
        self.assertIn("Hermes replied", status())
        for column, masked in (("active", 0), ("compacted", 1), ("_compressed_summary", 1),
                               ("tool_calls", "[{}]"), ("finish_reason", "tool_calls")):
            with self.subTest(column=column):
                original = db.execute(f"SELECT {column} FROM messages WHERE id=1").fetchone()[0]
                with db:
                    db.execute(f"UPDATE messages SET {column}=? WHERE id=1", (masked,))
                self.assertIn("The last request came in", status())
                with db:
                    db.execute(f"UPDATE messages SET {column}=? WHERE id=1", (original,))
        stopped = threading.Event()
        self.assertEqual(adapter.local_status(lambda *_: stopped.set(), stopped.is_set), "")
        with patch.object(adapter, "home", side_effect=[self.h.data, self.h.data, self.h.data/"other"]):
            self.assertEqual(status(), "")

    def test_activity_only(self):
        from agent_direct_test import Local
        for name, text in (("codex", "What's going on in Codex?"), ("claude", "Claude Code status"),
                           ("agy", "Check the status of Antigravity"), ("tern", "What's happening in Tern?")):
            ad = self.apps[name] = Local(name, self.sink, self.h.data)
            ad.chats = [ad.row(title="Hidden example title", turn="1")]
            for method in ("read", "send", "new", "cancel", "ensure_outbound"):
                setattr(ad, method, Mock(side_effect=AssertionError(method)))
            for self.s.alone in (True, False):
                with self.subTest(name=name, alone=self.s.alone):
                    self.h.spoken.clear()
                    self.turn(text)
                    self.assertEqual(self.h.spoken, [addressed.NAMES[name] + " has a visible session working."])
                    self.assertFalse(self.sink)
            for method in ("read", "send", "new", "cancel", "ensure_outbound"):
                getattr(ad, method).assert_not_called()
            self.assertIsNone(self.a.direct_request("Hey " + addressed.NAMES[name] + ", fix this"))

    def test_wire(self):
        from agent_connect.adapters.hermes import HermesAdapter
        calls, heard = [], threading.Event()
        def rpc(method, params, **kw):
            calls.append((method,params))
            if method == "session/new":
                return {"sessionId":"isolated"}
            if method != "session/prompt":
                raise AssertionError(method)
            kw["update"](dict(sessionId="isolated",update=dict(sessionUpdate="agent_message_chunk",
                         content=dict(type="text",text="All seven tests passed."))))
            return {"stopReason":"end_turn"}
        wire = SimpleNamespace(rpc=rpc,close=lambda:None)
        ad = HermesAdapter(home=self.h.data,argv=["fixture"],factory=lambda *_a,**_k:wire)
        self.apps["hermes"] = ad
        self.a.seen = type(self.a).seen.__get__(self.a)
        self.a.follow = type(self.a).follow.__get__(self.a)
        self.a.book.return_value = SimpleNamespace(shut=True,over=True,end=Mock(),along=Mock())
        def say(text, of=None):
            self.h.spoken.append(text)
            if "seven tests passed" in text:
                heard.set()
        self.h.say = say
        self.turn("Hey Hermes, check the build")
        self.assertTrue(heard.wait(4), (calls, self.h.spoken, self.h.logged[-2:]))
        self.assertEqual([m for m,_ in calls],["session/new","session/prompt"])
        self.assertEqual(calls[0][1]["mcpServers"],[])
        from agent_connect.core import strip_frame
        self.assertEqual([(p["type"],strip_frame(p["text"])) for p in calls[1][1]["prompt"]],
                         [("text","check the build")])
        self.assertTrue(any(e.get("do")=="answer" for e in self.h.pushed))

    def test_named_omp_replay_stays_scoped(self):
        """The first replay is allowed. It must not become ordinary repeatable speech."""
        import narrate, speech
        s, h = self.s, self.h
        s.showing, s.lastly, s.rest, s.news, s.secrets = threading.RLock(), "", None, [], []
        s.secret = lambda *a: False
        h.s, h.busy, h.heard = s, lambda: False, Mock()
        self.enterContext(patch.object(app.privacy, "names", app.privacy.Names(h.data / "private")))
        self.enterContext(patch.object(app.silent, "on", False))
        self.enterContext(patch.object(app, "answers", lambda s, text: text))
        self.enterContext(patch.object(threading, "Timer"))
        with patch.object(threading.Thread, "start"):
            s.voice = speech.LocalVoice(s.on_voice, s.push)
        s.voice.live, s.voice.know = True, Mock()
        row = self.apps["omp"].row(title="Juniper")
        self.apps["omp"].chats = [row]
        self.a.arrived(row, "The count is 94802.", "", defer=True)
        n = narrate.Narrate(h)
        s.desktop.current = Mock(return_value=None)
        s.terppilot.gone = lambda: False
        def replay(goal, *args, **kwargs):
            h.order = h.said = goal
            step = self.a.quick("what did omp say")
            self.assertEqual(step["act"], "more")
            self.assertEqual(step["do"], "agent")
            return dict(status="done", say=self.a.serve(step), calls=0, steps=[step], quick=False)
        s.terppilot.run.side_effect = replay
        s.deliver_turn("What did OMP say?", time.perf_counter(), s.epoch, s.speech_cut, None)
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertIn("94802", str(s.voice.saying))
        for i, *_ in list(s.voice.saying):
            s.voice.spoke(i, False)
            s.voice.spoke(i, True)
        self.assertFalse(self.sink)
        app.privacy.names.add("Juniper")
        self.assertTrue(self.a.veiled(row))
        step = n.quick("say that again", None)
        self.assertNotIn("94802", n.serve(step, None) if step else "")
        self.assertNotIn("94802", str(s.planner_talk(s.recent)))
        s.speak("The tide is low.")
        self.assertEqual(n.serve(n.quick("say that again", None), None), "The tide is low.")

    def test_bridge(self):
        from agent_connect.adapters import omp
        from agent_connect.core import ConnectError
        with patch.object(omp,"program",return_value="fixture"),patch.object(omp,"agent_dir",return_value=str(self.h.data)):
            ad = omp.OmpAdapter()
            ad.ensure_outbound(lambda:False)
            first = ad.connection()
            self.assertTrue(first)
            ad.ensure_outbound(lambda:False)
            self.assertEqual(first,ad.connection())
            path = self.h.data/"extensions"/"terppilot.ts"
            path.write_text("unrelated",encoding="utf-8")
            with self.assertRaises(ConnectError):
                ad.ensure_outbound(lambda:False)
            self.assertEqual(path.read_text(),"unrelated")

class Pieces(unittest.TestCase):
    """A request that comes in two pieces, or with the address written another way."""

    def test_full_stop_behind_the_name(self):
        for text, want in (("Hey Hermes. Draft a plan.", "Hey Hermes, Draft a plan."), ("Hey! Use T3 Code. And check it.", "Hey, use T3 Code, And check it."), ("Hey OMP.", "Hey OMP"), ("Hey, how are you?", "Hey, how are you?")):
            with self.subTest(text=text):
                self.assertEqual(addressed.plain(text), want)

    def test_answer_to_what_should_it_do(self):
        for text, want in (("Draft a plan.", "Hey Hermes, Draft a plan."), ("Stop.", "Stop."), ("No.", "No."), ("Hey OMP, run the tests.", "Hey OMP, run the tests.")):
            with self.subTest(text=text):
                session = SimpleNamespace(address_open=None)
                self.assertEqual(addressed.opened(session, "Hey Hermes"), "What should Hermes do?")
                self.assertEqual(addressed.joined(session, text), want)
                self.assertEqual(addressed.joined(session, "Open YouTube."), "Open YouTube.")          # only the next thing he says

    def test_rest_of_a_request(self):
        rows = (("and make it twice as fast.", 1.6, "Hey Hermes, and make it twice as fast."), ("run the tests", 2.0, "Hey Hermes, run the tests"), ("Open the settings page.", 1.0, "Hey Hermes, Open the settings page."),
                ("Make it twice as fast.", 4.0, False), ("and the notes beside it", 4.0, "Hey Hermes, and the notes beside it"), ("Open YouTube.", 4.0, None), ("and fix what fails.", 9.0, None),
                ("Stop.", 1.0, None), ("No, wait.", 1.0, None), ("Hey OMP, and fix it.", 1.0, None), ("Hey Terp, open notepad.", 1.0, None))
        for text, gap, want in rows:
            with self.subTest(text=text, gap=gap):
                session = SimpleNamespace(address_sent=None, wake=None)
                addressed.sent(session, "Hey Hermes, find the slowest test", 10.0)
                session.address_sent.left = True
                self.assertEqual(addressed.follows(session, text, 10.0 + gap), want)

    def test_command_for_this_pc_behind_a_request(self):
        """The time, a timer and the sound are his PC's, behind a pause and only if the task has nothing to do with them."""
        session = SimpleNamespace(address_sent=None, wake=None, sound_step=app.Session.sound_step)
        def way(task, text, gap):
            addressed.sent(session, "Hey Hermes, " + task, 10.0)
            return addressed.follows(session, text, 10.0 + gap)
        for text in ("Pause the music.", "Turn it down.", "Volume up.", "Next song.", "Set a timer for ten minutes.", "Wake me at seven.", "What time is it?"):
            with self.subTest(text=text):
                self.assertIsNone(way("find the slowest test", text, 1.0))
                self.assertEqual(way("find the slowest test", text, .4), "")
                self.assertEqual(session.address_sent.body, "find the slowest test " + text)
        for task, text in (("write a music player", "Pause the music."), ("fix the volume slider", "Turn it down."), ("add a countdown to the page", "Set a timer for ten minutes."), ("fix the clock in the corner", "What time is it?"),
                           ("find the slowest test", "and set a timer for ten minutes."), ("find the slowest test", "Run the tests."), ("find the slowest test", "Make it louder."), ("find the slowest test", "Open the settings page."),
                           ("find the slowest test", "Fix it."), ("find the slowest test", "Add a timer to the page."), ("find the slowest test", "Pause the music and run it again.")):
            with self.subTest(task=task, text=text):
                self.assertEqual(way(task, text, 1.0), "")

    def test_rest_before_it_has_left(self):
        session = SimpleNamespace(address_sent=None, wake=None)
        addressed.sent(session, "Hey Hermes, find the slowest test", 10.0)
        self.assertEqual(addressed.follows(session, "and make it twice as fast.", 11.6), "")
        self.assertEqual(session.address_sent.body, "find the slowest test and make it twice as fast.")

    def test_rest_after_it_was_refused(self):
        """Nothing went out and he is asked to say it again: what he says next is still for that app, with the beginning."""
        session = SimpleNamespace(address_sent=None, wake=None, host=SimpleNamespace(addons={}))
        addressed.sent(session, "Hey Hermes, refactor the parson", 10.0)
        session.address_sent.left, session.address_sent.refused = True, 11.7
        rest = addressed.follows(session, "but don't touch the tests", 12.0)
        self.assertEqual(rest, "Hey Hermes, but don't touch the tests")
        addressed.sent(session, rest, 13.0)
        self.assertEqual((session.address_sent.body, session.address_sent.before), ("refactor the parson but don't touch the tests", ""))

    def test_for_hermes(self):
        for answer, want in (("Yes.", "Hey Hermes, make it faster"), ("No.", "make it faster"), ("Open YouTube.", "Open YouTube.")):
            with self.subTest(answer=answer):
                session = SimpleNamespace(address_sent=None, address_doubt=None, wake=None)
                addressed.sent(session, "Hey Hermes, find the slowest test", 10.0)
                self.assertEqual(addressed.doubt(session, "make it faster"), "For Hermes?")
                self.assertEqual(addressed.told(session, answer), want)


if __name__ == "__main__":
    unittest.main(defaultTest=[f"Joined.{name}" for name in vars(Joined) if name.startswith("test_")]
                  + ["Direct", "Pieces"])
