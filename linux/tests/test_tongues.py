"""Commands in other languages, as people write them."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import words  # noqa: E402


@pytest.mark.parametrize("lang, said", [("fr", "va à l'espace de travail suivant"), ("fr", "passe à l’espace de travail suivant"), ("fr", "espace de travail suivant"), ("it", "vai all'area di lavoro successiva"),
                                        ("it", "passa all’area di lavoro successiva"), ("it", "area di lavoro successiva")])
def test_the_next_workspace_behind_an_apostrophe(lang, said):
    assert words.english(said, lang) == words.english(said) == "next workspace"
