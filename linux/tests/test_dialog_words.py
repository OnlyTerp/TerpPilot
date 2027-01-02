""""Cancel" and "OK" with a dialog open: the button if nothing of Terp's goes on, and otherwise what they always meant."""
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fake import FakeBrain, FakeDesktop, FakeScreen, row          # noqa: E402
from test_app import Brains, Settings, Voice, idle, until         # noqa: E402

from terp import gate, reflex, words                              # noqa: E402
from terp.app import Assistant                                    # noqa: E402
from terp.core import Outcome                                     # noqa: E402
from terp.pilot import Pilot                                      # noqa: E402
from terp.services import LinuxServices                           # noqa: E402
from terp.wiring import Parts                                     # noqa: E402


def box(*labels, said=("Scale the picture to 50 %?",), **more):
    s = FakeScreen([row(n, "button", x) for n, x in enumerate(labels or ("Cancel", "OK"), 1)], **more)
    s.dialog = list(said) if said is not None else None
    return s


@pytest.fixture
def terp(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    d, v, made = FakeDesktop(box()), Voice(), []
    settings = Settings(ready=True, speaks=True, ears="local", hotkey="", sounds=False, history=True, history_days=30)
    services, brain = LinuxServices(settings=settings, practice=True), FakeBrain(*[[dict(do="answer", say="Hello.")]] * 9)
    p = Pilot(d, services, lambda: brain, lambda web: brain, gate=gate, approve=lambda q: a.approve(q), emit=lambda what, **more: a.tell(what, **more))
    p.PROOF = .1, .1
    a = Assistant(Parts(settings, made=dict(services=services, desktop=d, pilot=p, voice=v, keys=None, brains=Brains()), tests=True))
    a.pilot, a.d, a.brain, a.v = p, d, brain, v
    a.start()
    assert until(lambda: all(e.is_set() for e in a.parts.events.values()))
    yield a
    a.close()


def told(a, text):
    a.said(text)
    time.sleep(.05)
    assert idle(a)


@pytest.mark.parametrize("text,label", [("cancel", "Cancel"), ("Cancel.", "Cancel"), ("cancel please", "Cancel"), ("Abbrechen", "Abbrechen"), ("OK", "OK"), ("okay", "OK"), ("ok.", "Ok")])
def test_the_button_is_pressed(terp, text, label):
    terp.d.s = s = box("Help", label)
    told(terp, text)
    assert s.pressed == [2] and not terp.brain.asked


@pytest.mark.parametrize("screen", [box(said=None), box("Close", "Save"), box("Cancel", "Cancel", "Save")], ids=["no dialog", "no such button", "two of them"])
def test_cancel_presses_nothing_else(terp, screen):
    terp.d.s = screen
    told(terp, "cancel")
    assert not screen.pressed and not terp.brain.asked


@pytest.mark.parametrize("text", ["stop", "never mind", "cancel that", "cancel the timer?", "forget it", "no, cancel"])
def test_other_words_for_stop_are_no_button(terp, text):
    terp.d.s = s = box("Stop", "Cancel", "Never mind")
    told(terp, text)
    assert not s.pressed


def test_cancel_stops_what_runs_and_leaves_the_dialog(terp):
    ended = []
    terp.request("something long", work=lambda p: (p._halted.wait(5), Outcome("stopped", "Stopped"))[1], done=ended.append)
    assert until(lambda: terp.job)
    told(terp, "cancel")
    assert ended[0].status == "stopped" and not terp.d.s.pressed
    told(terp, "cancel")                                                # now there is nothing to stop any more
    assert terp.d.s.pressed == [1]


@pytest.mark.parametrize("busy", ["asks", "chooses", "talks", "dictates", "begun", "watches", "second desk"])
def test_whatever_else_cancel_could_mean_comes_first(terp, monkeypatch, busy):
    from types import SimpleNamespace
    if busy == "asks":
        terp.pilot._open_question = True
    elif busy == "chooses":
        terp.pilot._choice = [], terp.d.s, 0.0
    elif busy == "talks":
        terp.speaking = True
    elif busy == "dictates":
        terp.dictating = True
    elif busy == "begun":
        terp.begun = "open", time.monotonic(), True, None
    elif busy == "watches":
        terp.watches.append(SimpleNamespace(repeat=True))
    else:
        monkeypatch.setattr(terp, "second", SimpleNamespace(busy=True), raising=False)
    a = terp._nothing_on()
    monkeypatch.undo()
    terp.speaking = False
    assert not a


def test_the_gate_asks_as_it_does_for_a_click(terp):
    """In "Cancel your order?" the button is no way out."""
    terp.d.s = s = box("Cancel", "Keep", said=("Cancel subscription",))
    terp.said("cancel")
    assert until(lambda: terp.phase == "holding") and not s.pressed
    time.sleep(.5)
    terp.answer(False)
    assert idle(terp) and not s.pressed


def test_an_ok_that_is_meant_for_terp():
    p = Pilot(FakeDesktop(box()), None, lambda: FakeBrain(), lambda web: FakeBrain(), gate=gate)
    p.screen = p._front()
    p._direct = True
    match = lambda voice: bool(p._match("okay", from_voice=voice))
    assert match(True) and match(False)
    p._finish("done", "The print window is open.")
    assert not match(True) and match(False)                             # typed into the bar, it is an order at any time
    p._told_at -= 11
    assert match(True)
    p._replying = True
    assert not match(False)


def test_a_page_and_half_a_window_are_left_alone():
    s = box()
    assert reflex.in_dialog("cancel", s)[0]["id"] == 1 and reflex.in_dialog("", s) is None and reflex.in_dialog("cancel", None) is None
    s.partial = True
    assert reflex.in_dialog("cancel", s) is None
    s.partial, s.rows = False, [row(1, "button", "Cancel", web=True), row(2, "button", "OK", enabled=False)]
    assert reflex.in_dialog("cancel", s) is None and reflex.in_dialog("ok", s) is None


def test_every_word_for_cancel_is_a_stop():
    """Or it would never get to the place where the button is thought of."""
    for w in ("cancel", "please cancel", "cancel please", "Abbrechen", "cancelar", "cancela", "annulla", "annule", "取消"):
        assert words.is_stop(w) and words.cancels(w), w
    assert not any(words.cancels(w) for w in ("cancel?", "cancel it", "cancel my order", "stop", ""))
