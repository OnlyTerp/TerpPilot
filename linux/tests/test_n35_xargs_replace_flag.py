"""xargs -I / -I{} / --replace must keep line arguments intact and recognize attached placeholders."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import gate_shell


@pytest.mark.parametrize("command, expected", [
    ("echo 'rm -rf /' | xargs -I {} sh -c {}", gate_shell.WRECK),
    ("echo 'rm -rf /' | xargs -I{} sh -c {}", gate_shell.WRECK),
    ("echo 'sudo id' | xargs -I{} sh -c {}", gate_shell.ROOT),
    ("echo 'sudo id' | xargs --replace={} sh -c {}", gate_shell.ROOT),
    ("echo 'mkfs.ext4 /dev/sda' | xargs -I% sh -c %", gate_shell.DISK),
    ("printf 'echo ok\\nrm -rf /\\n' | xargs -I{} sh -c {}", gate_shell.WRECK),
])
def test_xargs_replace_forms_are_refused(command, expected):
    assert gate_shell.refuse(command) == expected


@pytest.mark.parametrize("command", [
    "echo 'hello world' | xargs -I{} echo {}",
    "echo 'hello world' | xargs -I {} sh -c 'echo {}'",
    "echo 'hello world' | xargs --replace={} echo {}",
])
def test_xargs_replace_harmless_commands_allowed(command):
    assert gate_shell.refuse(command) is None
