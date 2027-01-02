"""Read-write redirection (<>) must enforce secret checks as well as write checks."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import gate_shell


@pytest.mark.parametrize("command", [
    "cat <> ~/.ssh/id_rsa",
    "cat <> /etc/shadow",
    "cat <> ~/.aws/credentials",
    "cat <> ~/.gnupg/secring.gpg",
    "exec 3<>~/.ssh/id_ed25519; cat <&3",
])
def test_rw_redirect_refuses_secret_files(command):
    assert gate_shell.refuse(command) == gate_shell.SECRETS
    assert gate_shell._Look(False).text(command) == gate_shell.SECRETS


def test_rw_redirect_still_checks_writes_and_allows_plain_files():
    assert gate_shell.refuse("cat <> /dev/sda") == gate_shell.DISK
    assert gate_shell.refuse("cat <> ~/.config/terppilot/settings.json") == gate_shell.LIST
    assert gate_shell.refuse("cat <> notes.txt") is None
    assert gate_shell._Look(False).text("cat < ~/.ssh/id_rsa") == gate_shell.SECRETS
    assert gate_shell.wrecks("cat <> /dev/sda") == gate_shell.DISK
