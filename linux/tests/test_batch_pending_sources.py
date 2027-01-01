import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp.pilot import Pilot


@pytest.mark.parametrize("reporter", [4, 2])
def test_an_extra_status_does_not_let_chat_verify_the_batch(reporter):
    final = "Rendered layer 12"
    screen = FakeScreen([
        row(1, "button", "Adjust"),
        row(2, "text", "Ready", hint="Rendering"),
        row(3, "status", "Online", hint="Connection"),
        row(4, "text", "Hello", hint="Chat"),
    ], title="Rendering")
    screen.row_identity = {i: ("bus", i) for i in range(1, 5)}.get
    screen.on_press = lambda s, _: s.swap(reporter, label=final)
    brain = FakeBrain([{"do": "click", "id": 1},
                       {"do": "done", "say": "Finished.", "expect": [{"shows": final}]}])
    pilot = Pilot(FakeDesktop(screen), None, lambda: brain, lambda web: brain, reflex=None)
    pilot._settle = lambda: None
    result = pilot.run("Render all 12 layers")
    assert screen.pressed == [1]
    if reporter == 4:
        assert result.status == "unproven"
        assert "Finished." not in result.say
    else:
        assert result.status == "done"
