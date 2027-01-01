"""The sound programs are read in English, whatever language the desktop speaks. The programs here are small stand-ins that translate as the real ones do."""
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.voice import mic  # noqa: E402

GERMAN = 'case "$LC_ALL:$LANGUAGE" in C.UTF-8:) de= ;; *) de=1 ;; esac\n'      # LANGUAGE wins over LC_ALL in the C library of many systems


@pytest.fixture
def program(tmp_path, monkeypatch):
    for k, v in dict(LANG="de_DE.UTF-8", LANGUAGE="de", PATH=f"{tmp_path}:/usr/bin:/bin").items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("LC_ALL", raising=False)

    def make(name, body):
        at = tmp_path / name
        at.write_text("#!/bin/sh\n" + GERMAN + body, "utf-8")
        at.chmod(0o755)
    return make


def test_the_sound_server_is_found(program):
    program("pactl", '[ "$de" ] && echo "Name des Servers: PulseAudio" || echo "Server Name: PulseAudio"\n')
    assert mic.pulse() == "PulseAudio"


@pytest.mark.parametrize("german, english, kind", [
    ("Das Gerät oder die Ressource ist belegt", "Device or resource busy", "taken"),
    ("Keine Berechtigung", "Permission denied", "none"),
])
def test_why_the_recorder_gave_up(program, german, english, kind):
    program("arecord", f'[ "$de" ] && echo "{german}" >&2 || echo "{english}" >&2\nexit 1\n')
    got = mic.Mic(lambda frame: None)._program(threading.Event(), "arecord", "default")
    assert got == (kind, mic.TAKEN if kind == "taken" else mic.SHUT)
