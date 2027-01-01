import pytest

from fake import FakeScreen, row
from terp import film
from terp.core import Step, Trouble


@pytest.mark.parametrize("start, delta, target", [(600, 1200, 1800), (1800, -1200, 600), (2400, 1200, 3600)])
def test_long_seek_counts_from_original_position(start, delta, target):
    screen = FakeScreen([row(1, "slider", "Seek", str(start)), row(2, "button", "0 Seconds of 1 Hour")])

    def move(s, key):
        change = {"left": -5, "right": 5, "j": -10, "l": 10}
        at = int(key) * 360 if key.isdigit() else int(s.rows[0].value) + change[key]
        s.swap(1, value=str(at))

    screen.on_key = move
    film.do(Step({"do": "film", "by": delta}), screen, lambda s: s.read(), lambda _: None, lambda _: None)
    assert int(screen.rows[0].value) == target


def test_known_out_of_range_seek_does_not_move_first():
    screen = FakeScreen([row(1, "slider", "Seek", "2500"), row(2, "button", "0 Seconds of 1 Hour")])
    with pytest.raises(Trouble, match="only"):
        film.do(Step({"do": "film", "by": 1200}), screen, lambda s: s.read(), lambda _: None, lambda _: None)
    assert not screen.did
