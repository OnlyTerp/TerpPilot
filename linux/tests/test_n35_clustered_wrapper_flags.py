"""Clustered short options ending in a value-taking flag must still inspect the wrapped command."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import gate_shell


@pytest.mark.parametrize("command, expected", [
    ("env -iu PATH sudo id", gate_shell.ROOT),
    ("timeout -vk 5 10 rm -rf /", gate_shell.WRECK),
    ("echo / | xargs -0I {} rm -rf {}", gate_shell.WRECK),
    ("ssh -ti ~/.ssh/id_rsa host rm -rf /", gate_shell.WRECK),
])
def test_clustered_wrapper_short_flags_are_refused(command, expected):
    assert gate_shell.refuse(command) == expected


def test_clustered_sudo_short_flags_caught_by_wrecks():
    assert gate_shell.wrecks("sudo -nu root rm -rf /") == gate_shell.WRECK
    assert gate_shell.wrecks("sudo -nu root ls") is None


@pytest.mark.parametrize("command", [
    "env -iu PATH ls",
    "env -uPATH ls",
    "timeout -vk 5 10 echo ok",
    "echo hi | xargs -0I {} echo {}",
])
def test_harmless_clustered_wrapper_short_flags_allowed(command):
    assert gate_shell.refuse(command) is None
