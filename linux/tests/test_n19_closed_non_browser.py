"""is_browser() must recognize multi-word browser names and apply _NO_BROWSER when bundle is empty."""
import sys
from pathlib import Path
from types import SimpleNamespace as Win

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import closed as c  # noqa: E402
from terp.closed import Closed  # noqa: E402


@pytest.mark.parametrize(
    "app_name",
    [
        "Mozilla Firefox",
        "Google Chrome",
        "Microsoft Edge",
        "Brave Browser",
    ],
)
def test_browsers_without_bundle_are_recognized_and_vault_pages_blocked(app_name):
    assert c.is_browser("", app_name)
    win = Win(app=app_name, bundle="", title="Vault", url="https://vault.bitwarden.com/#/vault")
    assert c.why_not(win) == c.VAULT
    assert Closed(False).is_private(win)


@pytest.mark.parametrize(
    "app_name",
    [
        "file-browser",
        "db-browser",
        "image_browser",
        "File Browser",
        "DB Browser for SQLite",
        "Database Browser",
    ],
)
def test_non_browser_apps_without_bundle_respect_exclusions(app_name):
    assert not c.is_browser("", app_name)
    assert c.system_ask("", app_name, "Authentication Required")
    win = Win(app=app_name, bundle="", title="Authentication Required", url="")
    assert c.why_not(win) == c.ASKING
