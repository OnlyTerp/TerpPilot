"""A single press starts a job. Later reads can show progress without another press."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp.pilot import Pilot


CLICK = {"do": "click", "id": 1}
LOOK = {"do": "look"}
GOAL = "Render all 18 layers"


def label(n):
    return f"Rendered layers {n}/18"


def done(text):
    return {"do": "done", "say": "Finished.", "expect": [{"shows": text}]}


def render(updates, *, stop_at=None, replace_at=None, extra=None, button="Adjust", first=1):
    screen = FakeScreen([row(1, "button", button), row(2, "text", label(0))],
                        title="Rendering")
    identities = {1: ("bus", "adjust"), 2: ("bus", "counter")}
    screen.row_identity = identities.get
    screen.on_press = lambda s, _: s.swap(2, label=label(first))
    counts = iter(updates)

    def redraw(prompt):
        # The application advances while the planner considers the last view.
        # Nothing in the planner reply tells Pilot what the new count is.
        n = next(counts)
        if n == replace_at:
            identities[2] = ("bus", "another-counter")
        screen.swap(2, label=label(n))
        if n == stop_at:
            pilot.halt()
        return LOOK

    brain = FakeBrain([CLICK, LOOK], *([redraw] * len(updates)), extra or done(label(18)))
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run(GOAL)
    assert screen.pressed == [1] and screen.did == [f"press {button}"]
    return result, screen, brain


def test_single_press_can_finish_through_verified_incremental_looks():
    result, screen, brain = render(range(2, 19))
    assert result.status == "done", (result.say, screen.row(2).label, len(brain.asked))
    assert screen.row(2).label == label(18)
    assert len(brain.asked) == 19 and label(18) in brain.asked[-1]


@pytest.mark.parametrize("button", ["Render", "Start rendering", "Adjust"])
def test_renderer_does_not_have_to_finish_the_first_layer_immediately(button):
    result, screen, brain = render(range(1, 19), first=0, button=button)
    assert result.status == "done" and screen.row(2).label == label(18)
    assert len(brain.asked) == 20


def test_a_different_operation_cannot_start_a_background_job():
    result, _, brain = render(range(1, 19), first=0, button="Scan")
    assert result.status == "unproven" and len(brain.asked) < 19


@pytest.mark.parametrize("updates", [[1] * 48, [2, 3, 4, 1] * 12], ids=["stalled", "cycle"])
def test_idle_or_revisited_counts_cannot_renew_the_run(updates):
    result, _, brain = render(updates)
    assert result.status == "unproven" and "Finished." not in result.say
    assert len(brain.asked) < len(updates)


def test_reused_row_number_cannot_inherit_the_original_counter():
    result, _, brain = render(range(2, 19), replace_at=3)
    assert result.status in ("unproven", "stopped") and "Finished." not in result.say
    assert len(brain.asked) < 19


def test_stop_during_later_look_never_restarts_the_job():
    result, screen, brain = render(range(2, 19), stop_at=4)
    assert result.status == "stopped" and "Finished." not in result.say
    assert len(brain.asked) == 4 and screen.row(2).label == label(4)


def test_extra_observation_turns_cannot_authorize_a_second_press():
    result, _, brain = render(range(2, 10), extra=[CLICK, LOOK])
    assert result.status == "unproven" and len(brain.asked) == 10


@pytest.mark.parametrize("cancel", [True, False])
def test_stop_during_an_ordinary_final_proof_read_wins(cancel):
    screen = FakeScreen([row(1, "button", "Adjust"), row(2, "text", "Idle")])
    brain = FakeBrain([CLICK, done("Preview ready")])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)

    def press(s, _):
        s.swap(2, label="Preview ready")
        if cancel:
            s.on_read = lambda _: pilot.halt()

    screen.on_press = press
    result = pilot.run("Refresh the preview")
    assert bool(pilot.halted) == cancel and screen.pressed == [1] and len(brain.asked) == 1
    if cancel:
        assert result.status == "stopped" and "Finished." not in result.say
    else:
        assert result.status == "done"
