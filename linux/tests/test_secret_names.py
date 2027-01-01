"""A password is taken out whatever the thing is called that it is for."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble  # noqa: E402
from terp.services.hush import GONE, scrub  # noqa: E402
from terp.services.notes import Notes  # noqa: E402
from terp.services.store import Store  # noqa: E402


@pytest.mark.parametrize("text", [
    "the password for the wi-fi is swordfish", "my password for ada@example.com is swordfish", "the password for my kid\u2019s tablet is swordfish",
    "the password for my e-mail: swordfish", "the passphrase for the back-up is swordfish",
])
def test_what_it_is_for(text, tmp_path):
    assert scrub(text).endswith(GONE) and "swordfish" not in scrub(text)
    with pytest.raises(Trouble, match="never keep"):
        Notes(Store(tmp_path)).add(text)
    assert not (tmp_path / "notes.json").exists()


def test_a_spoken_pin():
    assert "two" not in scrub("the pin for my e-bike is four two seven one")


@pytest.mark.parametrize("text", [
    "the password for the wi-fi is wrong", "the password for ada@example.com is not saved", "the wi-fi is called Harbor", "ada@example.com is my work address",
    "the code for the sign-in page is friendly",
])
def test_nothing_secret_in_it(text):
    assert scrub(text) == text
