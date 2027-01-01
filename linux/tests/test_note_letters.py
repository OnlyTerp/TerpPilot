"""A note keeps the joiners that a script or an emoji needs, and nothing else that nobody can see."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services.notes import Notes  # noqa: E402
from terp.services.store import Store  # noqa: E402

FAMILY = "Our sign is \U0001F468\u200d\U0001F469\u200d\U0001F467"
PERSIAN = "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645"


@pytest.mark.parametrize("note", [FAMILY, PERSIAN])
def test_letters_stay_together(tmp_path, note):
    notes = Notes(Store(tmp_path))
    notes.add(note)
    assert Notes(Store(tmp_path)).all() == [note]
    notes.forget(note)
    assert notes.all() == []


@pytest.mark.parametrize("note, kept", [
    ("I like\u200btea", "I like tea"), ("I like\u202etea", "I like tea"), ("I like\u200dtea", "I like tea"), ("I like\ntea\x07", "I like tea"),
])
def test_what_nobody_needs_becomes_a_space(tmp_path, note, kept):
    notes = Notes(Store(tmp_path))
    notes.add(note)
    assert notes.all() == [kept]
