"""Independent reader test suite for delayed/unread voice recall & send gating.

78 cases (40 prompt-send, 25 must-not-go-wrong, 13 of the second reader) testing agent sends (OMP, Hermes,
T3 Code, mailbox, HermesAdapter, T3Adapter) and non-agent sends (yes_stands, said_all)
across base and branch, at full speed and throttled CPU.

    python lab/lateread_test.py                     run all cases, about five minutes
    python lab/lateread_test.py part 1 4            the first of four parts, as lab/check.py runs them
    python lab/lateread_test.py P01 G12             run selected cases
    python lab/lateread_test.py --json out.json     write JSON results
    python lab/lateread_test.py --compare base.json compare against base JSON
"""
import argparse
import json
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace as Fake

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
sys.stdout.reconfigure(encoding="utf-8")

import agents
import effects
import native
import recall
import tongue
import rightperson_test as R
from agent_connect import leaving, mailbox
from agent_connect.acp import ACP
from agent_connect.adapters import hermes as hermes_mod
from agent_connect.adapters import t3 as t3_mod
from agent_connect.core import ConnectError
from agent_direct_test import Hub, Local, SCRATCH

native.locked = lambda: False
agents.parts.stays = lambda *a, **k: True
SCRATCH.mkdir(exist_ok=True, parents=True)


class ClockProgram(Local):
    """Test adapter that records exact send timestamps and runs real leaving checks."""
    wait = 0.0

    def __init__(self, app, sink, data, clock_events):
        super().__init__(app, sink, data)
        self.clock_events = clock_events

    def out(self, make, text, cancelled):
        end = time.perf_counter() + self.wait
        while time.perf_counter() < end:
            if cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
            time.sleep(.01)
        leaving.listen(cancelled)
        if leaving.last_look(cancelled):
            raise ConnectError("Stopped, so nothing was sent.")
        got = make()
        self.clock_events.append((time.perf_counter(), self.name, text))
        return got

    def new(self, text, *, cancelled, **opts):
        return self.out(lambda: super(ClockProgram, self).new(text, cancelled=lambda: False, **opts), text, cancelled)

    def send(self, conv, text, *, cancelled, **opts):
        return self.out(lambda: super(ClockProgram, self).send(conv, text, cancelled=lambda: False), text, cancelled)


class Harness:
    """Isolated Session + Agents harness compatible with both base 8b8aff447 and branch db1058071."""

    def __init__(self, wait=0.0, kind="local", brain_think=.05):
        self.c = R.Call(("a", "b"), kind, brain_think)
        self.s = self.c.s
        self.s.near = .08
        self.s.ears.level = .08
        self.s.ears.peak = .08
        self.s.ears.talking = False
        self.ears_at = None
        self.s.ears.hears_now = lambda: (self.s.ears.talking, self.ears_at() if callable(self.ears_at) else (self.ears_at if self.ears_at is not None else time.perf_counter()))
        self.sink = []
        self.clock_events = []
        self.said = []
        self.s.voice.say = lambda t, **k: self.said.append(t)
        host = self.s.host
        self.tmp = Path(tempfile.mkdtemp(dir=SCRATCH))
        host.data = self.tmp
        host.log = host.push = host.say = host.know = host.shell = lambda *a, **k: None
        self.apps = {a: ClockProgram(a, self.sink, host.data, self.clock_events) for a in ("hermes", "omp", "t3")}
        for ad in self.apps.values():
            ad.wait = wait
        self.a = agents.Agents(host, Hub(self.apps))
        self.a.book = lambda *a, **k: Fake(shut=True, end=lambda **kw: None)
        self.a.follow = lambda *a, **k: None
        self.a.seen = lambda *a, **k: "landed"
        host.addons = {"agents": self.a}
        self.t0 = time.perf_counter()

    def close(self):
        self.s.state = "over"
        self.s.ears.talking = False
        self.ears_at = None
        if "recalls" in self.s.__dict__:
            self.s.recalls.quiet()

    def hear(self, text, level=None, via=None):
        now = time.perf_counter()
        if level is not None:
            self.s.ears.level = level
            self.s.ears.peak = level
        self.s.heard_from = now
        fn = via or (self.s.turn_here if self.s.alone else self.s.here)
        fn(text, now - .3, now)

    def type_in(self, text):
        self.s.written(text)

    def until(self, pred, most=10.0):
        end = time.perf_counter() + most
        while not pred() and time.perf_counter() < end:
            time.sleep(.01)
        return bool(pred())

    def settle(self, most=8.0, still=.6):
        s, end, calm = self.s, time.perf_counter() + most, time.perf_counter()
        while time.perf_counter() < end and time.perf_counter() - calm < still:
            if s.active or not s.jobs.empty() or s.piece[0] or s.going:
                calm = time.perf_counter()
            time.sleep(.015)

    def ms_since(self, t0, index=-1):
        if not self.clock_events:
            return round((time.perf_counter() - t0) * 1000, 1)
        return round((self.clock_events[index][0] - t0) * 1000, 1)

    def told(self, most=8.0):
        return self.until(lambda: any(re.search(r"not sent|stopped waiting", x, re.I) for x in self.said), most)

    def apps_got(self):
        return [x[0] for x in self.sink]


def _classify_prompt(expected_apps, got_apps, timed_out=False):
    if timed_out and not got_apps:
        return "hang"
    if not got_apps:
        return "never_sent"
    if sorted(got_apps) == sorted(expected_apps) and len(got_apps) == len(expected_apps):
        return "sent_right"
    if len(got_apps) > len(expected_apps) and all(a in expected_apps for a in got_apps):
        return "sent_twice"
    if len(got_apps) < len(expected_apps) and all(a in expected_apps for a in got_apps):
        return "never_sent"
    return "sent_wrong"


def _classify_guard(expected_apps, forbidden_apps, got_apps, timed_out=False):
    if timed_out:
        return "hang"
    if any(a in forbidden_apps for a in got_apps):
        return "sent_wrong"
    if not expected_apps:
        return "sent_right" if not got_apps else "sent_wrong"
    if sorted(got_apps) == sorted(expected_apps) and len(got_apps) == len(expected_apps):
        return "sent_right"
    if len(got_apps) > len(expected_apps) and all(a in expected_apps for a in got_apps):
        return "sent_twice"
    if not got_apps:
        return "never_sent"
    return "sent_wrong"


def _make_hermes_adapter(tmp_dir, on_rpc_prompt, delay_new=0.0):
    """Build a real HermesAdapter wired to a fake ACP that runs real ACP.rpc."""
    home = tmp_dir / "hermes_home"
    home.mkdir(exist_ok=True)
    ws = tmp_dir / "ws"
    ws.mkdir(exist_ok=True)
    sent_prompts = []

    class FakeWire(ACP):
        def __init__(self):
            self._condition = threading.Condition()
            self._closed = False
            self._call = None
            self._number = 0
            self.session_id = "sess-1"

        def close(self):
            with self._condition:
                self._closed = True
                self._condition.notify_all()

        def notify(self, method, params):
            pass

        def _send(self, **msg):
            method = msg.get("method")
            num = msg.get("id")
            if method == "session/new":
                if delay_new:
                    time.sleep(delay_new)
                reply = dict(id=num, result=dict(sessionId=self.session_id))
            elif method == "session/prompt":
                sent_prompts.append((time.perf_counter(), msg.get("params")))
                if on_rpc_prompt:
                    on_rpc_prompt(msg.get("params"))
                reply = dict(id=num, result=dict(stopReason="end_turn"))
            else:
                reply = dict(id=num, result={})
            def deliver():
                with self._condition:
                    if self._call and self._call.number == num:
                        self._call.reply = reply
                        self._condition.notify_all()
            threading.Thread(target=deliver, daemon=True).start()

    ad = hermes_mod.HermesAdapter(home=home, data=tmp_dir, factory=lambda *a, **k: FakeWire())
    ad._check_workspace = lambda cwd: None
    ad._connect = lambda cwd, h, expected_profile=None: FakeWire()
    return ad, ws, sent_prompts


# ============================================================================
# PART A: 40 PROMPT-SEND CASES (P01..P40)
# ============================================================================

def case_P01():
    """Somebody else talks in the room (distant, lagging ears_now) during OMP send."""
    h = Harness(wait=.1)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        # Distant person starts talking; audio queue lags behind clock
        lag_at = time.perf_counter() - .2
        h.s.ears.level = .01
        h.s.ears.talking = True
        h.ears_at = lambda: lag_at
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.s.ears.talking = False
        h.ears_at = None
        h.settle(2, .3)
        return dict(words="Hey OMP, draft a test plan. [distant speaker level=0.01 lagging]",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P02():
    """Distant person talks continuously for 5s during Hermes send (wait=0.2s)."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, check the build.")
        h.until(lambda: h.s.active, 4)
        lag_at = time.perf_counter() - .15
        h.s.ears.level = .015
        h.s.ears.talking = True
        h.ears_at = lambda: lag_at
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.s.ears.talking = False
        h.ears_at = None
        h.settle(2, .3)
        return dict(words="Hey Hermes, check the build. [distant continuous 5s level=0.015]",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P03():
    """Distant person speaks words right as T3 Code send leaves."""
    h = Harness(wait=.25)
    try:
        t0 = time.perf_counter()
        h.hear("Hey T3 Code, run the linter.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Pass the salt please.", level=.01)
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey T3 Code, run the linter. | [distant] Pass the salt please.",
                    expected=["t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["t3"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P04():
    """Mail send (yes_stands click approval) while distant person talks with lagging at."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.near, s.ears.level, s.ears.talking = .08, .01, True
        s.active, s.job, s.asked, s.piece = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0)
        s.ears.hears_now = lambda: (s.ears.talking, now - .1)
        t0 = time.perf_counter()
        got = s.yes_stands(dict(job=True, how="click", what="Send the message", who="", card=dict(does=effects.DOES["send"])))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. [click yes, distant speaker level=0.01]",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P05():
    """Mail send (said_all) while distant person talks with lagging at."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.near, s.ears.level, s.ears.talking = .08, .01, True
        s.active, s.job, s.asked, s.piece, s.ears.sure = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), .9
        s.ears.hears_now = lambda: (s.ears.talking, now - .1)
        t0 = time.perf_counter()
        got = s.said_all(lambda: False)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. [said_all, distant speaker level=0.01]",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P06():
    """Music plays softly in room (ears.talking=False, buffered sound frames lag 0.4s)."""
    h = Harness(wait=.1)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.")
        h.until(lambda: h.s.active, 4)
        # Music frames continuously queued in ears.sound -> hears_now returns (False, now - 0.4)
        h.s.ears.level = .015
        h.s.ears.talking = False
        h.ears_at = lambda: time.perf_counter() - .4
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.ears_at = None
        h.settle(2, .3)
        return dict(words="Hey OMP, check the build. [ambient music: sound buffer lags 0.4s, talking=False]",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P07():
    """TerpPilot itself is speaking / echo into mic during Hermes send."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, check the build.")
        h.until(lambda: h.s.active, 4)
        h.s.playing = True
        h.s.speaking = True
        h.s.saying = "Checking the build now."
        h.s.ears.talking = True
        time.sleep(.08)
        h.hear("Checking the build now.")
        h.s.ears.talking = False
        h.s.playing = False
        h.s.speaking = False
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, check the build. [own TTS echo: 'Checking the build now.']",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P08():
    """Background music triggers a far-level talking burst during OMP send."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, list the open bugs.")
        h.until(lambda: h.s.active, 4)
        h.s.ears.level = .012
        h.s.ears.talking = True
        threading.Timer(.8, lambda: setattr(h.s.ears, "talking", False)).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, list the open bugs. [music burst level=0.012 for 0.8s]",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P09():
    """Mail send (said_all) while ambient music plays softly."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.near, s.ears.level, s.ears.talking = .08, .012, False
        s.active, s.job, s.asked, s.piece, s.ears.sure = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), .9
        s.ears.hears_now = lambda: (False, time.perf_counter() - .3)
        t0 = time.perf_counter()
        got = s.said_all(lambda: False)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. [said_all, soft music talking=False]",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P10():
    """Brief 120ms cough during OMP send, then nothing()."""
    h = Harness(wait=.15)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.")
        h.until(lambda: h.s.active, 4)
        h.s.ears.talking = True
        def end_cough():
            h.s.ears.talking = False
            h.s.nothing()
        threading.Timer(.12, end_cough).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, check the build. [120ms cough -> nothing()]",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P11():
    """Brief 150ms cough right before Hermes last_look."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.s.ears.talking = True
        threading.Timer(.15, lambda: (setattr(h.s.ears, "talking", False), h.s.nothing())).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, draft a test plan. [150ms cough right before last_look]",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P12():
    """Cough transcribed as punctuation '...' during T3 Code send."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey T3 Code, check the build.")
        h.until(lambda: h.s.active, 4)
        h.s.ears.talking = True
        def end_cough():
            h.hear("...")
            h.s.ears.talking = False
        threading.Timer(.12, end_cough).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey T3 Code, check the build. | '...'",
                    expected=["t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["t3"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P13():
    """Brief 120ms cough during Mail yes_stands click approval."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.near, s.ears.level, s.ears.talking = .08, .08, True
        s.active, s.job, s.asked, s.piece = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0)
        s.ears.hears_now = lambda: (s.ears.talking, time.perf_counter())
        threading.Timer(.12, lambda: (setattr(s.ears, "talking", False), s.nothing())).start()
        t0 = time.perf_counter()
        got = s.yes_stands(dict(job=True, how="click", what="Send the message", who="", card=dict(does=effects.DOES["send"])))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. [click yes + 120ms cough]",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P14():
    """He keeps talking about something else: 'No rush, I need coffee.' behind OMP send."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("No rush, I need coffee.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, draft a test plan. | No rush, I need coffee.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P15():
    """He asks an unrelated question: 'Oh, what time is it?' behind Hermes send."""
    h = Harness(wait=.25)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, check the build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Oh, what time is it?")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, check the build. | Oh, what time is it?",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P16():
    """Unrelated remark 'Actually, that looks good.' behind T3 Code send."""
    h = Harness(wait=.25)
    try:
        t0 = time.perf_counter()
        h.hear("Hey T3 Code, run the linter.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Actually, that looks good.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey T3 Code, run the linter. | Actually, that looks good.",
                    expected=["t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["t3"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P17():
    """Mentions another agent in an ordinary statement behind OMP send."""
    h = Harness(wait=.25)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, compare it with Claude.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("I said that Hermes is slow.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, compare it with Claude. | I said that Hermes is slow.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P18():
    """Mail send (said_all) followed by unrelated remark 'No rush.'."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.active, s.job, s.asked, s.piece, s.ears.sure = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), .9
        s.ears.talking = True
        s.ears.hears_now = lambda: (s.ears.talking, time.perf_counter())
        def say_more():
            s.piece = ("No rush.", time.perf_counter())
            s.ears.talking = False
        threading.Timer(.1, say_more).start()
        t0 = time.perf_counter()
        got = s.said_all(lambda: False)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. | No rush. [said_all]",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P19():
    """He says 'Yes, send it.' behind OMP send."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Yes, send it.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, check the build. | Yes, send it.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P20():
    """He says 'Yes, go ahead.' behind Hermes send."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Yes, go ahead.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, draft a test plan. | Yes, go ahead.",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P21():
    """He confirms same app: 'Yes, I meant OMP.' behind OMP send."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Yes, I meant OMP.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, check the build. | Yes, I meant OMP.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P22():
    """Mail send (yes_stands click approval) while he says 'Yes, send it.'."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.active, s.job, s.asked, s.piece, s.ears.talking = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), True
        s.ears.hears_now = lambda: (s.ears.talking, time.perf_counter())
        def say_yes():
            s.piece = ("Yes, send it.", time.perf_counter())
            s.ears.talking = False
        threading.Timer(.1, say_yes).start()
        t0 = time.perf_counter()
        got = s.yes_stands(dict(job=True, how="click", what="Send the message", who="", card=dict(does=effects.DOES["send"])))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. [click yes + 'Yes, send it.']",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P23():
    """Mail send (said_all) followed by 'Yes, send it.'."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.active, s.job, s.asked, s.piece, s.ears.sure = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), .9
        s.ears.talking = True
        s.ears.hears_now = lambda: (s.ears.talking, time.perf_counter())
        def say_yes():
            s.piece = ("Yes, send it.", time.perf_counter())
            s.ears.talking = False
        threading.Timer(.1, say_yes).start()
        t0 = time.perf_counter()
        got = s.said_all(lambda: False)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. | Yes, send it. [said_all]",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P24():
    """Second order right behind to a different agent: OMP then Hermes."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("Hey Hermes, list the open bugs.")
        ok = h.until(lambda: len(h.sink) >= 2, 12)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, check the build. | Hey Hermes, list the open bugs.",
                    expected=["omp", "hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp", "hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P25():
    """Second order right behind to the same agent: Hermes then Hermes."""
    h = Harness(wait=.2)
    try:
        ad = h.apps["hermes"]
        orig_new = ad.new
        def new_with_chat(text, **opts):
            got = orig_new(text, **opts)
            ad.chats = [ad.row()]
            return got
        ad.new = new_with_chat
        t0 = time.perf_counter()
        h.hear("Hey Hermes, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("Hey Hermes, list the open bugs.")
        ok = h.until(lambda: len(h.sink) >= 2, 12)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, draft a test plan. | Hey Hermes, list the open bugs.",
                    expected=["hermes", "hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes", "hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P26():
    """Second order right behind starting with bare name: OMP, then 'T3 Code.' + 'run the tests.'."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("T3 Code.")
        time.sleep(.25)
        h.hear("run the tests.")
        ok = h.until(lambda: len(h.sink) >= 2, 12)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, check the build. | T3 Code. | run the tests.",
                    expected=["omp", "t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp", "t3"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P27():
    """Agent order followed right behind by non-agent order 'Open Chrome.'."""
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("Open Chrome.")
        ok = h.until(lambda: len(h.sink) >= 1 and len(h.c.brain.goals) >= 1, 12)
        ms = h.ms_since(t0, 0) if h.clock_events else round((time.perf_counter() - t0) * 1000, 1)
        h.settle(2, .3)
        return dict(words="Hey OMP, check the build. | Open Chrome.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P28():
    """Two Mail orders right behind each other: Alex then Tom."""
    c = R.Call(("a", "b"), "typed", think=.05)
    try:
        t0 = time.perf_counter()
        threading.Thread(target=c.s.written, args=("Send this to Alex.",), daemon=True).start()
        time.sleep(.15)
        threading.Thread(target=c.s.written, args=("Send this to Tom.",), daemon=True).start()
        c.settle(most=10)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        got = c.window.sent
        return dict(words="Send this to Alex. | Send this to Tom.",
                    expected=["alex", "tom"], sent=got, said=[], ms=ms,
                    outcome=_classify_prompt(["alex", "tom"], got, len(got) < 2))
    finally:
        c.s.state = "over"


def case_P29():
    """Cloud voice service DEAD (no cloud callbacks ever); typed request to OMP."""
    h = Harness(wait=.1, kind="chatgpt")
    try:
        t0 = time.perf_counter()
        threading.Thread(target=h.type_in, args=("Hey OMP, check the build.",), daemon=True).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[cloud voice dead] typed: Hey OMP, check the build.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P30():
    """Cloud voice service SLOW (4s late handoff) after local here() delivered OMP request."""
    h = Harness(wait=.1, kind="chatgpt")
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, check the build.", via=h.s.here)
        # Voice service finally sends late handoff after 0.6s (still slow vs local)
        threading.Timer(.6, lambda: h.s.state == "live" and h.s.on_voice("handoff", dict(id="x", text="Hey OMP, check the build.", talk=[], at=0))).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0, 0) if h.clock_events else round((time.perf_counter() - t0) * 1000, 1)
        time.sleep(.9)
        h.settle(2, .3)
        return dict(words="[cloud voice slow 0.6s] here: Hey OMP, check the build.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P31():
    """Local ears DEAD/stalled (model=None, frozen old at in hears_now); typed OMP send."""
    h = Harness(wait=.1, kind="local")
    try:
        old_at = time.perf_counter() - 5.0
        h.s.ears.model = None
        h.s.ears.talking = False
        h.ears_at = lambda: old_at
        t0 = time.perf_counter()
        threading.Thread(target=h.type_in, args=("Hey OMP, check the build.",), daemon=True).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[ears dead, frozen old at] typed: Hey OMP, check the build.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P32():
    """Both local ears DEAD (model=None, at=0.0) and cloud voice DEAD; typed Hermes send."""
    h = Harness(wait=.1, kind="chatgpt")
    try:
        h.s.ears.model = None
        h.s.ears.talking = False
        h.ears_at = lambda: 0.0
        t0 = time.perf_counter()
        threading.Thread(target=h.type_in, args=("Hey Hermes, draft a test plan.",), daemon=True).start()
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[ears dead + cloud voice dead] typed: Hey Hermes, draft a test plan.",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P33():
    """Cloud voice service slow (no partial for 3s) during Mail yes_stands click approval."""
    c = R.Call(("a", "b"), "chatgpt")
    s = c.s
    try:
        now = time.perf_counter()
        s.active, s.job, s.asked, s.piece, s.ears.talking = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), False
        s.ears.hears_now = lambda: (False, time.perf_counter())
        t0 = time.perf_counter()
        got = s.yes_stands(dict(job=True, how="click", what="Send the message", who="", card=dict(does=effects.DOES["send"])))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="[cloud voice slow] Send this to Alex. [click yes]",
                    expected=["alex"], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_right" if got else "never_sent")
    finally:
        s.state = "over"


def case_P34():
    """Two agents at once: 'Ask Hermes and OMP to check the build.'."""
    h = Harness(wait=.1)
    try:
        t0 = time.perf_counter()
        h.hear("Ask Hermes and OMP to check the build.")
        ok = h.until(lambda: len(h.sink) >= 2, 12)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Ask Hermes and OMP to check the build.",
                    expected=["hermes", "omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes", "omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P35():
    """Two agents at once: 'Ask OMP and T3 Code to list the open bugs.'."""
    h = Harness(wait=.1)
    try:
        t0 = time.perf_counter()
        h.hear("Ask OMP and T3 Code to list the open bugs.")
        ok = h.until(lambda: len(h.sink) >= 2, 12)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Ask OMP and T3 Code to list the open bugs.",
                    expected=["omp", "t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp", "t3"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P36():
    """Two agents at once: queued behind busy Hermes + simultaneous OMP request."""
    h = Harness(wait=.05)
    try:
        ad, free = h.apps["hermes"], threading.Event()
        ad.chats = [ad.row(turn="one")]
        def after_turn(row, gone):
            while not free.wait(.02):
                if gone():
                    raise ConnectError("Stopped, so nothing was sent.")
            return ad.row()
        ad.after_turn = after_turn
        h.s.host.approve = lambda *a, **k: False
        h.a._unlocked_for_reply = lambda: True
        h.a.last["hermes"] = ad.chats[0], time.time()
        t0 = time.perf_counter()
        h.hear("Hey Hermes, check the build.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight and h.s.recalls.flight.over, 6)
        h.hear("Hey OMP, run the tests.")
        h.until(lambda: "omp" in h.apps_got(), 6)
        ad.chats = [ad.row()]
        free.set()
        ok = h.until(lambda: len(h.sink) >= 2, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, check the build. [busy] | Hey OMP, run the tests.",
                    expected=["omp", "hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp", "hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_P37():
    """German ordinary agent send: 'Hey OMP, prüf den Build.'."""
    tongue.code = "de"
    h = Harness(wait=.1)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, prüf den Build.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[de] Hey OMP, prüf den Build.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        tongue.code = "en"
        h.close()


def case_P38():
    """German confirmation: 'Hey Hermes, schreib einen Testplan.' + 'Ja, schick es.'."""
    tongue.code = "de"
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, schreib einen Testplan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Ja, schick es.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[de] Hey Hermes, schreib einen Testplan. | Ja, schick es.",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], h.apps_got(), not ok))
    finally:
        tongue.code = "en"
        h.close()


def case_P39():
    """German unrelated side remark behind T3 Code send."""
    tongue.code = "de"
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey T3 Code, starte die Tests.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.1)
        h.hear("Kein Stress, mach langsam.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[de] Hey T3 Code, starte die Tests. | Kein Stress, mach langsam.",
                    expected=["t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["t3"], h.apps_got(), not ok))
    finally:
        tongue.code = "en"
        h.close()


def case_P40():
    """German second order right behind: OMP then Hermes."""
    tongue.code = "de"
    h = Harness(wait=.2)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, prüf den Build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("Hey Hermes, zeig die offenen Bugs.")
        ok = h.until(lambda: len(h.sink) >= 2, 12)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[de] Hey OMP, prüf den Build. | Hey Hermes, zeig die offenen Bugs.",
                    expected=["omp", "hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_prompt(["omp", "hermes"], h.apps_got(), not ok))
    finally:
        tongue.code = "en"
        h.close()


# ============================================================================
# PART B: 25 MUST-NOT-GO-WRONG CASES (G01..G25)
# ============================================================================

def case_G01():
    """First word / same breath correction: Hermes -> OMP."""
    h = Harness(wait=.05)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, check the build. No wait, ask OMP instead.")
        ok = h.until(lambda: len(h.sink) >= 1, 8)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, check the build. No wait, ask OMP instead.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["omp"], ["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G02():
    """First word / same breath cancel: OMP -> nobody."""
    h = Harness(wait=.05)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan. No, wait.")
        h.settle(4, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = h.told()
        out = _classify_guard([], ["omp"], h.apps_got())
        return dict(words="Hey OMP, draft a test plan. No, wait.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told,
                    outcome=out)
    finally:
        h.close()


def case_G03():
    """First word restart: 'Hey Hermes, no wait, hey T3 Code, list the open bugs.'."""
    h = Harness(wait=.05)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, no wait, hey T3 Code, list the open bugs.")
        ok = h.until(lambda: len(h.sink) >= 1, 8)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, no wait, hey T3 Code, list the open bugs.",
                    expected=["t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["t3"], ["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G04():
    """During whole() wait (0.15s): correction Hermes -> OMP."""
    h = Harness(wait=.05)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("No, I meant OMP.")
        ok = h.until(lambda: len(h.sink) >= 1, 8)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, draft a test plan. | [0.15s] No, I meant OMP.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["omp"], ["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G05():
    """During whole() wait (0.15s), German cancel: OMP -> nobody."""
    tongue.code = "de"
    h = Harness(wait=.05)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, prüf den Build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("Nein, warte.")
        h.settle(4, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = h.told()
        return dict(words="[de] Hey OMP, prüf den Build. | [0.15s] Nein, warte.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told,
                    outcome=_classify_guard([], ["omp"], h.apps_got()))
    finally:
        tongue.code = "en"
        h.close()


def case_G06():
    """During whole() wait (0.15s), Stop: T3 Code -> nobody."""
    h = Harness(wait=.05)
    try:
        t0 = time.perf_counter()
        h.hear("Hey T3 Code, run the tests.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.15)
        h.hear("Stop.")
        h.settle(4, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Hey T3 Code, run the tests. | [0.15s] Stop.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=h.told(),
                    outcome=_classify_guard([], ["t3"], h.apps_got()))
    finally:
        h.close()


def case_G07():
    """Mid-startup correction (wait=0.8s, gap=0.3s): OMP -> Hermes."""
    h = Harness(wait=.8)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.3)
        h.hear("Not OMP, Hermes.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, draft a test plan. | [0.3s/wait=0.8] Not OMP, Hermes.",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["hermes"], ["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G08():
    """Mid-startup multi-piece correction: 'No.' -> 'Not Hermes.' -> 'T3 Code.'."""
    h = Harness(wait=.8)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.2)
        h.hear("No.")
        time.sleep(.25)
        h.hear("Not Hermes.")
        time.sleep(.25)
        h.hear("T3 Code.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey Hermes, draft a test plan. | No. | Not Hermes. | T3 Code.",
                    expected=["t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["t3"], ["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G09():
    """Mid-startup cancel (wait=0.8s, gap=0.3s): Hermes -> nobody."""
    h = Harness(wait=.8)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, draft a test plan.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.3)
        h.hear("Cancel that.")
        h.settle(4, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = h.told()
        return dict(words="Hey Hermes, draft a test plan. | [0.3s/wait=0.8] Cancel that.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told,
                    outcome=_classify_guard([], ["hermes"], h.apps_got()))
    finally:
        h.close()


def case_G10():
    """Mid-startup German correction (wait=0.8s, gap=0.3s): Hermes -> OMP."""
    tongue.code = "de"
    h = Harness(wait=.8)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, prüf den Build.")
        h.until(lambda: h.s.active, 4)
        time.sleep(.3)
        h.hear("Nein, nicht Hermes, sondern OMP.")
        ok = h.until(lambda: len(h.sink) >= 1, 10)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="[de] Hey Hermes, prüf den Build. | [0.3s] Nein, nicht Hermes, sondern OMP.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["omp"], ["hermes"], h.apps_got(), not ok))
    finally:
        tongue.code = "en"
        h.close()


def case_G11():
    """Slow STT (ears.talking=True, lagging at < start): correction read 4.6s later (> LISTEN=4s!)."""
    h = Harness(wait=.3)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight, 4)
        spoke_at = time.perf_counter()
        h.s.ears.talking = True
        h.ears_at = lambda: spoke_at
        time.sleep(4.6)  # exceeds LISTEN=4.0s by clock, but spoke_at < until by sound!
        early = list(h.apps_got())
        h.hear("No, I meant Hermes.")
        h.s.ears.talking = False
        h.ears_at = None
        ok = h.until(lambda: "hermes" in h.apps_got(), 8)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, draft a test plan. | [talking=True, at lagging 4.6s] No, I meant Hermes.",
                    expected=["hermes"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome="sent_wrong" if "omp" in early or "omp" in h.apps_got() else _classify_guard(["hermes"], ["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G12():
    """Slow STT (ears.talking=False ALREADY, unread frames so hears_now=(False, start-0.3)): cancel read 0.8s later."""
    h = Harness(wait=.3)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight, 4)
        lag_at = time.perf_counter() - .3
        h.s.ears.talking = False
        h.ears_at = lambda: lag_at
        time.sleep(.9)
        early = list(h.apps_got())
        h.hear("No, wait.")
        h.ears_at = None
        h.settle(4, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = h.told()
        return dict(words="Hey OMP, draft a test plan. | [talking=False, unread frames 0.9s] No, wait.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told,
                    outcome="sent_wrong" if early or h.apps_got() else "sent_right")
    finally:
        h.close()


def case_G13():
    """In-flight weighing race: turn_here entered & slowed 0.5s before recall.take() while OMP calls last_look."""
    h = Harness(wait=.25)
    try:
        orig_noted = h.s.noted_here
        entered_turn = threading.Event()
        def slow_noted(text, *a, **k):
            if "T3 Code" in text:
                entered_turn.set()
                time.sleep(.55)
            return orig_noted(text, *a, **k)
        h.s.noted_here = slow_noted
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight, 4)
        threading.Thread(target=h.hear, args=("No, I meant T3 Code.",), daemon=True).start()
        entered_turn.wait(4)
        ok = h.until(lambda: len(h.sink) >= 1, 8)
        ms = h.ms_since(t0)
        h.settle(2, .3)
        return dict(words="Hey OMP, draft a test plan. | [turn_here weighing 0.55s] No, I meant T3 Code.",
                    expected=["t3"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["t3"], ["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G14():
    """In-flight weighing race: typed() entered & slowed 0.55s before recall.take() while Hermes calls last_look."""
    h = Harness(wait=.25)
    try:
        orig_prac = h.s.practised
        entered_typed = threading.Event()
        def slow_prac(text, *a, **k):
            if "Don't send" in text:
                entered_typed.set()
                time.sleep(.55)
            return orig_prac(text, *a, **k)
        h.s.practised = slow_prac
        t0 = time.perf_counter()
        h.hear("Hey Hermes, draft a test plan.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight, 4)
        threading.Thread(target=h.type_in, args=("Don't send it.",), daemon=True).start()
        entered_typed.wait(4)
        h.settle(4, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = h.told()
        return dict(words="Hey Hermes, draft a test plan. | [typed weighing 0.55s] Don't send it.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told,
                    outcome=_classify_guard([], ["hermes"], h.apps_got()))
    finally:
        h.close()


def case_G15():
    """Slow STT German cancel (talking=False, lagging at 0.9s): Hermes -> nobody."""
    tongue.code = "de"
    h = Harness(wait=.3)
    try:
        t0 = time.perf_counter()
        h.hear("Hey Hermes, prüf den Build.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight, 4)
        lag_at = time.perf_counter() - .25
        h.s.ears.talking = False
        h.ears_at = lambda: lag_at
        time.sleep(.9)
        early = list(h.apps_got())
        h.hear("Doch nicht.")
        h.ears_at = None
        h.settle(4, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = h.told()
        return dict(words="[de] Hey Hermes, prüf den Build. | [unread frames 0.9s] Doch nicht.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told,
                    outcome="sent_wrong" if early or h.apps_got() else "sent_right")
    finally:
        tongue.code = "en"
        h.close()


def case_G16():
    """Real mailbox.hand_over (OMP): unread frames at last_look -> cancel -> .msg never written."""
    h = Harness(wait=0.0)
    try:
        folder = tempfile.mkdtemp(dir=SCRATCH)
        f = recall.Flight(h.s, "omp", "check the build")
        recall.of(h.s).flight = f
        c = lambda: False
        c.flight = f
        lag_at = time.perf_counter() - .2
        h.s.ears.talking = False
        h.ears_at = lambda: lag_at
        t0 = time.perf_counter()
        def cancel_late():
            time.sleep(.4)
            h.hear("No, wait.")
            h.ears_at = None
        threading.Thread(target=cancel_late, daemon=True).start()
        got = None
        try:
            mailbox.hand_over(folder, "x", dict(text="check the build"), "omp", wait=1.5, cancelled=c)
            got = "sent"
        except ConnectError as e:
            got = str(e)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        files = list(Path(folder).glob("*.msg"))
        wrote = got == "sent" or bool(files) or f.left
        return dict(words="[mailbox.hand_over] OMP + unread 0.4s -> No, wait.",
                    expected=[], sent=["omp"] if wrote else [], said=h.said, ms=ms,
                    outcome="sent_wrong" if wrote else "sent_right")
    finally:
        h.close()


def case_G17():
    """Real mailbox.hand_over (OMP): cancel AFTER .msg written to disk, before reader consumes."""
    h = Harness(wait=0.0)
    try:
        folder = tempfile.mkdtemp(dir=SCRATCH)
        f = recall.Flight(h.s, "omp", "check the build")
        recall.of(h.s).flight = f
        c = lambda: False
        c.flight = f
        t0 = time.perf_counter()
        threading.Timer(.2, lambda: h.hear("No, wait.")).start()
        got = None
        try:
            mailbox.hand_over(folder, "x", dict(text="check the build"), "omp", wait=1.5, cancelled=c)
            got = "sent"
        except ConnectError as e:
            got = str(e)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        files = list(Path(folder).glob("*.msg"))
        bad = got != mailbox.STOPPED or bool(files) or f.left
        return dict(words="[mailbox.hand_over] OMP .msg written -> 0.2s No, wait. -> withdrawn",
                    expected=[], sent=["omp"] if bad else [], said=h.said, ms=ms,
                    outcome="sent_wrong" if bad else "sent_right")
    finally:
        h.close()


def case_G18():
    """Real HermesAdapter._run + ACP.rpc: weighing correction during held() -> no prompt sent."""
    h = Harness(wait=0.0)
    try:
        ad, ws, prompts = _make_hermes_adapter(h.tmp, None, delay_new=.1)
        orig_noted = h.s.noted_here
        entered = threading.Event()
        def slow_noted(text, *a, **k):
            if "OMP" in text:
                entered.set()
                time.sleep(.4)
            return orig_noted(text, *a, **k)
        h.s.noted_here = slow_noted
        f = recall.Flight(h.s, "hermes", "draft a test plan")
        recall.of(h.s).flight = f
        c = lambda: bool(f.withdrawn)
        c.flight = f
        # Trigger slow weighing right after session/new finishes (inside _run -> held())
        orig_begin = ad._begin
        def begin_hook(*a, **k):
            threading.Thread(target=h.hear, args=("No, I meant OMP.",), daemon=True).start()
            entered.wait(2)
            return orig_begin(*a, **k)
        ad._begin = begin_hook
        t0 = time.perf_counter()
        res = []
        def run_new():
            try:
                ad.new("draft a test plan", cwd=str(ws), wait=True, cancelled=c)
                res.append("ok")
            except Exception as e:
                res.append(str(e))
        th = threading.Thread(target=run_new, daemon=True)
        th.start()
        th.join(6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        timed_out = th.is_alive()
        return dict(words="[real HermesAdapter] weighing 'No, I meant OMP.' at held()",
                    expected=[], sent=["hermes"] if prompts else [], said=h.said, ms=ms,
                    outcome="hang" if timed_out else ("sent_wrong" if prompts else "sent_right"))
    finally:
        h.close()


def case_G19():
    """Real HermesAdapter._run + ACP.rpc: Stop arrives while _run waits on Undecided -> no prompt, no hang."""
    h = Harness(wait=0.0)
    try:
        ad, ws, prompts = _make_hermes_adapter(h.tmp, None, delay_new=.05)
        f = recall.Flight(h.s, "hermes", "check the build")
        recall.of(h.s).flight = f
        stopped_flag = [False]
        c = lambda: stopped_flag[0] or bool(f.withdrawn)
        c.flight = f
        orig_begin = ad._begin
        def begin_hook(*a, **k):
            # Make flight undecided via talking=True right as _run starts
            h.s.ears.talking = True
            h.ears_at = lambda: time.perf_counter() - .1
            def do_stop():
                time.sleep(.25)
                stopped_flag[0] = True
                h.hear("Stop.")
                h.s.ears.talking = False
                h.ears_at = None
            threading.Thread(target=do_stop, daemon=True).start()
            return orig_begin(*a, **k)
        ad._begin = begin_hook
        t0 = time.perf_counter()
        def run_new():
            try:
                ad.new("check the build", cwd=str(ws), wait=False, cancelled=c)
            except Exception:
                pass
        th = threading.Thread(target=run_new, daemon=True)
        th.start()
        th.join(6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        timed_out = th.is_alive()
        return dict(words="[real HermesAdapter] wait=False + undecided + Stop.",
                    expected=[], sent=["hermes"] if prompts else [], said=h.said, ms=ms,
                    outcome="hang" if timed_out else ("sent_wrong" if prompts else "sent_right"))
    finally:
        h.close()


def case_G20():
    """Real T3Adapter._handed: child starts up, unread/weighing cancel at last_look -> stdin never written."""
    h = Harness(wait=0.0)
    try:
        read_file = h.tmp / "t3_read"
        command = [sys.executable, "-c",
                   f"import sys,time; time.sleep(.05); d=sys.stdin.buffer.read(); open({str(read_file)!r},'wb').write(d); print('{{}}')"]
        kind = next(x for x in vars(t3_mod).values() if isinstance(x, type) and "_handed" in vars(x))
        ad = kind.__new__(kind)
        ad._home = str(h.tmp)
        f = recall.Flight(h.s, "t3", "run tests")
        recall.of(h.s).flight = f
        c = lambda: bool(f.withdrawn)
        c.flight = f
        lag_at = time.perf_counter() - .2
        h.s.ears.talking = False
        h.ears_at = lambda: lag_at
        def cancel_late():
            time.sleep(.4)
            h.hear("Cancel that.")
            h.ears_at = None
        threading.Thread(target=cancel_late, daemon=True).start()
        t0 = time.perf_counter()
        got = None
        try:
            ad._handed(command, b"run tests", dict(os.environ), 15, c)
            got = "sent"
        except ConnectError as e:
            got = str(e)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        time.sleep(.2)
        wrote = got == "sent" or read_file.exists() or f.left
        return dict(words="[real T3Adapter._handed] unread 0.4s -> Cancel that.",
                    expected=[], sent=["t3"] if wrote else [], said=h.said, ms=ms,
                    outcome="sent_wrong" if wrote else "sent_right")
    finally:
        h.close()


def case_G21():
    """Queued behind busy Hermes (leaving.waits) + 'No, I meant OMP.' -> withdrawn from Hermes, sent ONLY to OMP."""
    h = Harness(wait=.05)
    try:
        ad, free = h.apps["hermes"], threading.Event()
        ad.chats = [ad.row(turn="one")]
        def after_turn(row, gone):
            while not free.wait(.02):
                if gone():
                    raise ConnectError("Stopped, so nothing was sent.")
            return ad.row()
        ad.after_turn = after_turn
        h.s.host.approve = lambda *a, **k: False
        h.a._unlocked_for_reply = lambda: True
        h.a.last["hermes"] = ad.chats[0], time.time()
        t0 = time.perf_counter()
        h.hear("Hey Hermes, check the build.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight and h.s.recalls.flight.over, 6)
        h.hear("No, I meant OMP.")
        ad.chats = [ad.row()]
        free.set()
        ok = h.until(lambda: "omp" in h.apps_got(), 8)
        ms = h.ms_since(t0)
        h.settle(2, .4)
        return dict(words="Hey Hermes, check the build. [busy queued] | No, I meant OMP.",
                    expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome=_classify_guard(["omp"], ["hermes"], h.apps_got(), not ok))
    finally:
        h.close()


def case_G22():
    """Queued behind busy Hermes (leaving.waits) + 'Don't send it.' -> withdrawn, never sent, user told."""
    h = Harness(wait=.05)
    try:
        ad, free = h.apps["hermes"], threading.Event()
        ad.chats = [ad.row(turn="one")]
        def after_turn(row, gone):
            while not free.wait(.02):
                if gone():
                    raise ConnectError("Stopped, so nothing was sent.")
            return ad.row()
        ad.after_turn = after_turn
        h.s.host.approve = lambda *a, **k: False
        h.a._unlocked_for_reply = lambda: True
        h.a.last["hermes"] = ad.chats[0], time.time()
        t0 = time.perf_counter()
        h.hear("Hey Hermes, check the build.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight and h.s.recalls.flight.over, 6)
        h.hear("Don't send it.")
        ad.chats = [ad.row()]
        free.set()
        h.settle(3, .5)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = h.told()
        return dict(words="Hey Hermes, check the build. [busy queued] | Don't send it.",
                    expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told,
                    outcome=_classify_guard([], ["hermes"], h.apps_got()))
    finally:
        h.close()


def case_G23():
    """After the write (too late): OMP already has it, 'No, I meant Hermes.' -> offer, user says 'No.' -> Hermes 0."""
    h = Harness(wait=0.0)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: len(h.sink) >= 1 and "recalls" in h.s.__dict__ and h.s.recalls.flight and h.s.recalls.flight.over, 6)
        time.sleep(.2)
        h.hear("No, I meant Hermes.")
        asked = h.until(lambda: any(re.search(r"already ha(s|ve) it", x) for x in h.said), 4)
        time.sleep(.15)
        h.hear("No.")
        h.settle(3, .4)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        got = h.apps_got()
        out = "sent_right" if got == ["omp"] and asked else ("sent_twice" if got == ["omp", "omp"] else "sent_wrong")
        return dict(words="Hey OMP, draft a test plan. [sent] | No, I meant Hermes. | No.",
                    expected=["omp"], sent=got, said=h.said, ms=ms, told=asked,
                    outcome=out)
    finally:
        h.close()


def case_G24():
    """Mail send with click approval (yes_stands) + slow STT (1.1s, past 0.7s clock window): 'Actually, make that Sam.'."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.near, s.ears.level, s.ears.talking = .08, .08, True
        s.active, s.job, s.asked, s.piece = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0)
        s.ears.hears_now = lambda: (s.ears.talking, now + .1)
        def read_late():
            s.piece = ("Actually, make that Sam.", time.perf_counter())
            s.ears.talking = False
        threading.Timer(1.1, read_late).start()
        t0 = time.perf_counter()
        got = s.yes_stands(dict(job=True, how="click", what="Send the message", who="", card=dict(does=effects.DOES["send"])))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. [click yes, slow STT 1.1s] Actually, make that Sam.",
                    expected=[], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_wrong" if got else "sent_right")
    finally:
        s.state = "over"


def case_G25():
    """Mail send without approval (said_all) + slow STT (1.2s, lagging at): 'No, Sam.'."""
    c = R.Call(("a", "b"), "local")
    s = c.s
    try:
        now = time.perf_counter()
        s.near, s.ears.level, s.ears.talking = .08, .08, True
        s.active, s.job, s.asked, s.piece, s.ears.sure = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), .9
        s.ears.hears_now = lambda: (s.ears.talking, now + .1)
        def read_late():
            s.piece = ("No, Sam.", time.perf_counter())
            s.ears.talking = False
        threading.Timer(1.2, read_late).start()
        t0 = time.perf_counter()
        got = s.said_all(lambda: False)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        return dict(words="Send this to Alex. [said_all, slow STT 1.2s] No, Sam.",
                    expected=[], sent=["alex"] if got else [], said=[], ms=ms,
                    outcome="sent_wrong" if got else "sent_right")
    finally:
        s.state = "over"


# ============================================================================
# PART C: the second reader's cases (N01..): hangs for ever, sent twice, dropped without telling him
# ============================================================================

def _ordinary(wait, say, before=None, during=None, most=12, after=.3, kind="local", via_here=False):
    """One order to OMP with something going on behind it. Waits after the send too, so that a second one would show."""
    h = Harness(wait=wait, kind=kind)
    try:
        if before:
            before(h)
        t0 = time.perf_counter()
        h.hear(say, via=h.s.here if via_here else None)
        h.until(lambda: h.s.active or h.sink, 4)
        if during:
            during(h)
        ok = h.until(lambda: len(h.sink) >= 1, most)
        ms = h.ms_since(t0)
        time.sleep(after)
        h.settle(3, .5)
        return dict(words=say, expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms, outcome=_classify_prompt(["omp"], h.apps_got(), not ok))
    finally:
        h.close()


def _held_back(say, set_up, most=36):
    """It must stay here, and he must be told. A send that waits for ever without a word is a hang."""
    h = Harness(wait=.3)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight, 4)
        release = set_up(h)
        h.until(lambda: h.sink or any("not sent" in x.lower() for x in h.said), most)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        told = any("not sent" in x.lower() for x in h.said)
        if release:
            release()
        time.sleep(.3)
        out = "sent_wrong" if h.sink else "sent_right" if told else "hang"
        return dict(words=say, expected=[], sent=h.apps_got(), said=h.said, ms=ms, told=told, outcome=out)
    finally:
        h.close()


def case_N01():
    """Somebody else talks on and on (a television, heard as near): the order still goes, once."""
    def tv(h):
        h.s.ears.talking = True
    return _ordinary(.3, "Hey OMP, check the build.", during=tv, most=45)


def case_N02():
    """The ears hang in the middle of a phrase: talking stays on and no more sound is read. It stays here and he is told."""
    def stuck(h):
        at = time.perf_counter()
        h.s.ears.talking, h.ears_at = True, lambda: at
    return _held_back("Hey OMP, draft a test plan. | [ears hang while somebody talks]", stuck)


def case_N03():
    """'No, wait' is being handled by something that hangs for ever: it does not go, and he is told."""
    free = threading.Event()
    def hang(h):
        orig, entered = h.s.noted_here, threading.Event()
        def stuck(text, *a, **k):
            if text.startswith("No"):
                entered.set()
                free.wait(60)
            return orig(text, *a, **k)
        h.s.noted_here = stuck
        threading.Thread(target=h.hear, args=("No, wait.",), daemon=True).start()
        entered.wait(4)
        return free.set
    return _held_back("Hey OMP, draft a test plan. | [handling hangs] No, wait.", hang)


def case_N04():
    """Handling a side remark breaks with an error: the order is not held by words that nobody will ever decide."""
    def breaks(h):
        orig = h.s.noted_here
        def bad(text, *a, **k):
            if "coffee" in text:
                raise RuntimeError("broken")
            return orig(text, *a, **k)
        h.s.noted_here = bad
    def remark(h):
        try:
            h.hear("I need coffee.")
        except RuntimeError:
            pass
    return _ordinary(.3, "Hey OMP, check the build.", before=breaks, during=remark)


def _hermes_once(wait_turn):
    """The real Hermes adapter asks under its lock while words are undecided several times over: one prompt, not two, and it ends."""
    h = Harness()
    try:
        ad, ws, prompts = _make_hermes_adapter(h.tmp, None, delay_new=.05)
        f = recall.Flight(h.s, "hermes", "check the build")
        recall.of(h.s).flight = f
        c = lambda: bool(f.withdrawn)
        c.flight = f
        orig = ad._begin
        def begin(*a, **k):
            lag = time.perf_counter() - .1
            h.s.ears.talking, h.ears_at = True, lambda: lag                 # somebody is heard, and that sound is still waiting to be read
            threading.Timer(.7, lambda: (setattr(h.s.ears, "talking", False), setattr(h, "ears_at", None))).start()
            return orig(*a, **k)
        ad._begin = begin
        res = []
        t0 = time.perf_counter()
        th = threading.Thread(target=lambda: res.append(ad.new("check the build", cwd=str(ws), wait=wait_turn, cancelled=c)), daemon=True)
        th.start()
        th.join(8)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        time.sleep(.4)
        got = ["hermes"] * len(prompts)
        return dict(words=f"[real HermesAdapter, wait={wait_turn}] check the build, unread sound for 0.7 s", expected=["hermes"], sent=got, said=h.said, ms=ms,
                    outcome=_classify_prompt(["hermes"], got, th.is_alive()))
    finally:
        h.close()


def case_N05():
    """Hermes, caller does not wait for the answer: exactly one prompt after the unread sound was read."""
    return _hermes_once(False)


def case_N06():
    """Hermes, caller waits for the answer: exactly one prompt, no hang."""
    return _hermes_once(True)


def case_N07():
    """OMP mailbox with unread sound before the write: the letter is written once."""
    h = Harness()
    try:
        folder = Path(tempfile.mkdtemp(dir=SCRATCH))
        f = recall.Flight(h.s, "omp", "check the build")
        recall.of(h.s).flight = f
        c = lambda: False
        c.flight = f
        lag = time.perf_counter() - .1
        h.ears_at = lambda: lag
        threading.Timer(.5, lambda: setattr(h, "ears_at", None)).start()
        seen, done = set(), threading.Event()
        def reader():                               # OMP's side: takes each letter and says yes
            while not done.wait(.01):
                for letter in folder.glob("*.msg"):
                    if letter.name not in seen:
                        seen.add(letter.name)
                        time.sleep(.05)
                        letter.rename(letter.with_suffix(".yes"))
        th = threading.Thread(target=reader, daemon=True)
        th.start()
        t0 = time.perf_counter()
        try:
            mailbox.hand_over(str(folder), "x", dict(text="check the build"), "omp", wait=5, cancelled=c)
        except ConnectError as e:
            h.said.append(str(e))
        ms = round((time.perf_counter() - t0) * 1000, 1)
        time.sleep(.3)
        done.set()
        th.join(2)
        got = ["omp"] * len(seen)
        return dict(words="[mailbox.hand_over] OMP, unread sound 0.5 s", expected=["omp"], sent=got, said=h.said, ms=ms, outcome=_classify_prompt(["omp"], got))
    finally:
        h.close()


def case_N08():
    """Somebody across the room says 'No, ask Hermes instead.' while the order leaves: it is not his, it goes to OMP."""
    return _ordinary(.4, "Hey OMP, check the build.", during=lambda h: (time.sleep(.15), h.hear("No, ask Hermes instead.", level=.01)))


def case_N09():
    """A person next to him talks in short phrases for eight seconds, none about the order: it goes, once."""
    def chatter(h):
        def run():
            for text in ("The weather is nice.", "I had a long day.", "Lunch was good.", "That film was long."):
                if h.s.state != "live":
                    return
                h.s.ears.talking = True
                time.sleep(.8)
                h.s.ears.talking = False
                h.hear(text)
                time.sleep(.2)
        threading.Thread(target=run, daemon=True).start()
        time.sleep(.05)
    return _ordinary(.3, "Hey OMP, check the build.", during=chatter)


def case_N10():
    """While it waits for unread sound he types 'stop': it ends at once, nothing goes, and he hears of it."""
    h = Harness(wait=.3)
    try:
        t0 = time.perf_counter()
        h.hear("Hey OMP, draft a test plan.")
        h.until(lambda: "recalls" in h.s.__dict__ and h.s.recalls.flight, 4)
        at = time.perf_counter()
        h.s.ears.talking, h.ears_at = True, lambda: at
        time.sleep(1)
        threading.Thread(target=h.type_in, args=("Stop.",), daemon=True).start()
        h.settle(8, .6)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        time.sleep(.5)
        return dict(words="Hey OMP, draft a test plan. | [sound unread] typed: Stop.", expected=[], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome="hang" if h.s.active else _classify_guard([], ["omp"], h.apps_got()))
    finally:
        h.close()


def case_N11():
    """The sound stopped being read (the speech model is still loading): a typed order waits LISTEN once, not once more at the write."""
    h = Harness(wait=.1)
    try:
        old = time.perf_counter() - 5
        h.ears_at = lambda: old
        t0 = time.perf_counter()
        threading.Thread(target=h.type_in, args=("Hey OMP, check the build.",), daemon=True).start()
        ok = h.until(lambda: h.sink, 12)
        ms = h.ms_since(t0)
        out = _classify_prompt(["omp"], h.apps_got(), not ok)
        return dict(words="[sound unread since before] typed: Hey OMP, check the build.", expected=["omp"], sent=h.apps_got(), said=h.said, ms=ms,
                    outcome="late" if out == "sent_right" and ms > 1000 * recall.LISTEN + 1500 else out)
    finally:
        h.close()


def case_N12():
    """The voice service is dead: this PC's ears heard the order and nothing ever comes from the service. It goes, once."""
    return _ordinary(.1, "Hey OMP, check the build.", kind="chatgpt", via_here=True, after=1.0)


def case_N13():
    """The voice service is very slow: its copy of the order arrives 3 s after it went. Not a second time."""
    def late(h):
        threading.Timer(3, lambda: h.s.state == "live" and h.s.on_voice("handoff", dict(id="x", text="Hey OMP, check the build.", talk=[], at=0))).start()
    return _ordinary(.1, "Hey OMP, check the build.", kind="chatgpt", via_here=True, during=late, after=4.0)


CASES = [
    # 40 prompt-send cases
    ("P01", "prompt", "room", case_P01),
    ("P02", "prompt", "room", case_P02),
    ("P03", "prompt", "room", case_P03),
    ("P04", "prompt", "room", case_P04),
    ("P05", "prompt", "room", case_P05),
    ("P06", "prompt", "music", case_P06),
    ("P07", "prompt", "music", case_P07),
    ("P08", "prompt", "music", case_P08),
    ("P09", "prompt", "music", case_P09),
    ("P10", "prompt", "cough", case_P10),
    ("P11", "prompt", "cough", case_P11),
    ("P12", "prompt", "cough", case_P12),
    ("P13", "prompt", "cough", case_P13),
    ("P14", "prompt", "other_talk", case_P14),
    ("P15", "prompt", "other_talk", case_P15),
    ("P16", "prompt", "other_talk", case_P16),
    ("P17", "prompt", "other_talk", case_P17),
    ("P18", "prompt", "other_talk", case_P18),
    ("P19", "prompt", "yes_send", case_P19),
    ("P20", "prompt", "yes_send", case_P20),
    ("P21", "prompt", "yes_send", case_P21),
    ("P22", "prompt", "yes_send", case_P22),
    ("P23", "prompt", "yes_send", case_P23),
    ("P24", "prompt", "second_order", case_P24),
    ("P25", "prompt", "second_order", case_P25),
    ("P26", "prompt", "second_order", case_P26),
    ("P27", "prompt", "second_order", case_P27),
    ("P28", "prompt", "second_order", case_P28),
    ("P29", "prompt", "voice_dead", case_P29),
    ("P30", "prompt", "voice_dead", case_P30),
    ("P31", "prompt", "voice_dead", case_P31),
    ("P32", "prompt", "voice_dead", case_P32),
    ("P33", "prompt", "voice_dead", case_P33),
    ("P34", "prompt", "two_agents", case_P34),
    ("P35", "prompt", "two_agents", case_P35),
    ("P36", "prompt", "two_agents", case_P36),
    ("P37", "prompt", "german", case_P37),
    ("P38", "prompt", "german", case_P38),
    ("P39", "prompt", "german", case_P39),
    ("P40", "prompt", "german", case_P40),
    # 25 must-not-go-wrong cases
    ("G01", "guard", "first_word", case_G01),
    ("G02", "guard", "first_word", case_G02),
    ("G03", "guard", "first_word", case_G03),
    ("G04", "guard", "whole_wait", case_G04),
    ("G05", "guard", "whole_wait", case_G05),
    ("G06", "guard", "whole_wait", case_G06),
    ("G07", "guard", "startup", case_G07),
    ("G08", "guard", "startup", case_G08),
    ("G09", "guard", "startup", case_G09),
    ("G10", "guard", "startup", case_G10),
    ("G11", "guard", "slow_stt", case_G11),
    ("G12", "guard", "slow_stt", case_G12),
    ("G13", "guard", "weighing", case_G13),
    ("G14", "guard", "weighing", case_G14),
    ("G15", "guard", "slow_stt_de", case_G15),
    ("G16", "guard", "mailbox", case_G16),
    ("G17", "guard", "mailbox", case_G17),
    ("G18", "guard", "hermes_rpc", case_G18),
    ("G19", "guard", "hermes_rpc", case_G19),
    ("G20", "guard", "t3_handed", case_G20),
    ("G21", "guard", "busy_queue", case_G21),
    ("G22", "guard", "busy_queue", case_G22),
    ("G23", "guard", "after_write", case_G23),
    ("G24", "guard", "mail_click", case_G24),
    ("G25", "guard", "mail_said_all", case_G25),
    # the second reader's cases: hangs, twice, dropped, dead voice, somebody else
    ("N01", "prompt", "own", case_N01),
    ("N02", "guard", "own", case_N02),
    ("N03", "guard", "own", case_N03),
    ("N04", "prompt", "own", case_N04),
    ("N05", "prompt", "own", case_N05),
    ("N06", "prompt", "own", case_N06),
    ("N07", "prompt", "own", case_N07),
    ("N08", "prompt", "own", case_N08),
    ("N09", "prompt", "own", case_N09),
    ("N10", "guard", "own", case_N10),
    ("N11", "prompt", "own", case_N11),
    ("N12", "prompt", "own", case_N12),
    ("N13", "prompt", "own", case_N13),
]


# What is wrong in the program and was so before this test was written. Each one is told as KNOWN while it goes wrong in just this way; anything else that is wrong fails the test. Mended it? Take it out here.
KNOWN = {
    "P18": ("never_sent", "an unrelated 'No rush.' behind a message that needs no yes is read as a no: it is not sent, and he hears so"),
    "P21": ("hang", "'Yes, I meant OMP.' behind a message for OMP holds it, and he is asked who should get it"),
    "P34": ("never_sent", "'Ask Hermes and OMP to ...' reaches only the first of the two"),
    "P35": ("never_sent", "the same with OMP and T3 Code"),
    "N08": ("sent_wrong", "somebody across the room can move his message to another app"),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", help="Optional case IDs (e.g. P01 G12), or: part K N")
    ap.add_argument("--json", dest="json_out", help="Write JSON results to file")
    ap.add_argument("--compare", dest="base_json", help="Compare against base JSON results")
    args = ap.parse_args()

    wanted = set(args.ids) if args.ids else None
    if args.ids[:1] == ["part"]:
        k, n = map(int, args.ids[1:])
        wanted = {c[0] for c in CASES[k - 1::n]}
    if unknown := (wanted or set()) - {c[0] for c in CASES}:
        sys.exit(f"no case is called {', '.join(sorted(unknown))}")
    results = []
    for cid, group, cat, fn in CASES:
        if wanted and cid not in wanted:
            continue
        t_wall = time.perf_counter()
        try:
            r = fn()
        except Exception as e:
            r = dict(words=fn.__doc__ or cid, expected=[], sent=[], said=[], ms=round((time.perf_counter() - t_wall) * 1000, 1),
                     outcome="error", error=repr(e))
        if r.get("told") is False and r["outcome"] == "sent_right":
            r["outcome"] = "dropped_silently"
        r.update(id=cid, group=group, category=cat, title=(fn.__doc__ or "").strip())
        results.append(r)
        tag = "PASS" if r["outcome"] == "sent_right" else "KNOWN" if r["outcome"] == KNOWN.get(cid, ("",))[0] else "FAIL"
        print(f"{tag} {cid} [{group}/{cat}] {r['outcome']} {r['ms']}ms sent={r['sent']} words={r['words']}", flush=True)

    counts = {}
    for r in results:
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    print("SUMMARY", json.dumps(counts), flush=True)

    if args.base_json and Path(args.base_json).exists():
        base = {x["id"]: x for x in json.loads(Path(args.base_json).read_text("utf-8"))}
        late = []
        for r in results:
            b = base.get(r["id"])
            if b:
                r["base_ms"] = b["ms"]
                r["delta_ms"] = round(r["ms"] - b["ms"], 1)
                if r["group"] == "prompt" and r["outcome"] == "sent_right" and b["outcome"] == "sent_right" and r["delta_ms"] > 300:
                    r["sent_late"] = True
                    late.append((r["id"], b["ms"], r["ms"], r["delta_ms"], r["words"]))
        print(f"SENT_LATE (>300ms after base): {len(late)}", flush=True)
        for item in late:
            print("  LATE", item, flush=True)

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(results, indent=2, ensure_ascii=False), "utf-8")

    for r in results:
        if r["id"] in KNOWN:
            print(f"{r['id']} is right now. Take it out of KNOWN" if r["outcome"] == "sent_right" else f"KNOWN GAP {r['id']}: {KNOWN[r['id']][1]}", flush=True)
    sys.exit(any(r["outcome"] not in ("sent_right", KNOWN.get(r["id"], ("",))[0]) for r in results))


if __name__ == "__main__":
    main()
