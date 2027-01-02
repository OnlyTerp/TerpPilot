"""Confirmation speech (whole=True) must speak shell '>' redirections as 'greater than', not ', then '."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.voice import aloud


def test_whole_mode_preserves_shell_redirect_before_capitalized_target():
    assert aloud.spoken("Run echo empty > README.md?", whole=True) == "Run echo empty greater than README dot M D?"
    assert aloud.spoken("Run cat a.txt > Output.txt?", whole=True) == "Run cat a dot text greater than Output dot text?"
    assert aloud.spoken("Run echo ok > Makefile?", whole=True) == "Run echo ok greater than Makefile?"


def test_non_whole_mode_still_speaks_menu_breadcrumb_as_then():
    assert aloud.spoken("Open File > Export.") == "Open File, then Export."
