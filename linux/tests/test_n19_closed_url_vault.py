"""why_not() and check() must still guard password-manager URLs when closed is None."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import closed as c  # noqa: E402
from terp.core import Trouble  # noqa: E402


@pytest.mark.parametrize(
    "url",
    [
        "https://vault.bitwarden.com/#/vault",
        "https://passwords.google.com/",
        "https://my.1password.com/app",
        "about:logins",
        "chrome://password-manager/passwords",
    ],
)
def test_why_not_and_check_block_vault_url_strings_without_closed_list(url):
    assert c.why_not(url) == c.VAULT
    with pytest.raises(Trouble, match="password managers"):
        c.check(url)


def test_why_not_string_preserves_system_ask_and_allows_ordinary_strings():
    assert c.why_not("Authentication Required") == c.ASKING
    assert c.why_not("https://example.com/") is None
    assert c.why_not("Notes") is None
