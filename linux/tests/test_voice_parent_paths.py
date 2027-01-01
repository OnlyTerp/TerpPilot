import pytest

from terp.voice import aloud


@pytest.mark.parametrize("path", ["../../..", "/./.", "../../../"])
def test_paths_without_a_filename_do_not_break_readback(path):
    assert aloud.spoken(f"Go up {path} then continue") == f"Go up {path} then continue"


def test_regular_path_still_shortens():
    assert aloud.spoken("Read /first/second/file.txt") == "Read file dot text in second"
