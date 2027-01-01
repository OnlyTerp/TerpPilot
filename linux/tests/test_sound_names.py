""""Built-in speakers" are the speakers of the PC, also where the system calls them only "Speaker"."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble  # noqa: E402
from terp.services.sound import Box, Sound, fits  # noqa: E402

LAPTOP = "Smart Sound Technology Audio Controller Speaker"


class Mixer:
    def __init__(self):
        self.now, self.all = "hdmi", [Box("hdmi", "hdmi", "Controller HDMI / DisplayPort 1 Output"), Box("speaker", "speaker", LAPTOP)]

    def boxes(self, mic=False):
        return self.all

    def standard(self, mic=False):
        return self.now

    def other_plugs(self, mic=False):
        return []

    def choose(self, box, port="", mic=False):
        self.now = box.name


@pytest.mark.parametrize("said", ["built-in speakers", "the built in speakers", "Built-In Speaker", "internal speakers", "speakers"])
def test_moves_the_sound_there(said):
    s = Sound()
    s._back = Mixer()
    assert s.choose(said) == LAPTOP and s._back.now == "speaker"


def test_other_words_still_count():
    assert fits("built-in audio", "Built-in Audio Analog Stereo") and fits("line in", "Line In") > fits("line", "Line In")
    assert not fits("line in", "Line Out") and not fits("built-in speakers", "Line Out")
    s = Sound()
    s._back = Mixer()
    with pytest.raises(Trouble, match="no sound output like that"):
        s.choose("kitchen speakers")
