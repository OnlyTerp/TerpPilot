"""A site that the user keeps to themselves stays private however the browser writes its address: in the reader view, as a file the page made itself, as a number, or with letters that an address cannot have."""
import sys
from pathlib import Path
from types import SimpleNamespace as Win

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import closed as c                        # noqa: E402
from terp.closed import Closed                      # noqa: E402


def page(url, title="Statement"):
    return Win(app="Firefox", bundle="org.mozilla.firefox", title=title, url=url, is_browser=True)


@pytest.mark.parametrize("name", ["bank.example.com", "example.com", "Example"])
@pytest.mark.parametrize("url", ["about:reader?url=https%3A%2F%2Fbank.example.com%2Fletters%3Fid%3D1", "about:reader?id=3&url=https%3A%2F%2Fbank.example.com%2F",
                                 "blob:https://bank.example.com/5b0f3c1e-0000-4000-8000-000000000000", "view-source:https://bank.example.com/", "ephy-reader:https://bank.example.com/letters"])
def test_an_address_inside_another(name, url):
    mine = Closed(False)
    mine.add(name)
    assert mine.is_private(page("https://bank.example.com/letters"))
    assert mine.is_private(page(url)) and c.why_not(page(url), mine) == c.NO


@pytest.mark.parametrize("name, url", [("münchen.example", "https://www.xn--mnchen-3ya.example/konto"), ("münchen.example", "https://login.xn--mnchen-3ya.example/"),
                                       ("192.168.1.20", "http://192.168.1.20:5000/"), ("localhost", "http://localhost:8080/notes")])
def test_an_address_that_browsers_write_in_another_way(name, url):
    mine = Closed(False)
    mine.add(name)
    assert mine.is_private(page(url, "Overview"))


def test_a_password_manager_inside_another_address():
    for url in ("about:reader?url=https%3A%2F%2Fvault.bitwarden.com%2F", "blob:https://vault.bitwarden.com/5b0f3c1e"):
        assert c.vault_page(url) and c.why_not(page(url)) == c.VAULT


def test_this_page_in_the_reader_view():
    mine = Closed(False)
    mine.add_this(page("about:reader?url=https%3A%2F%2Fwww.example.com%2Fletters"))
    assert mine.list() == ["example.com"]


def test_other_pages_stay_open():
    mine = Closed(False)
    for name in ("example.com", "münchen.example", "192.168.1.20", "localhost"):
        mine.add(name)
    for url in ("about:reader?url=https%3A%2F%2Fexample.org%2F%3Fto%3Dhttps%3A%2F%2Fexample.com", "blob:https://example.org/1", "https://example.org/?url=https%3A%2F%2Fexample.com", "http://192.168.1.2/", "http://2.192.168.1.20.example.org/",
                "https://notexample.com/", "about:blank", "about:reader", "blob:null/1", "http://[bad"):
        assert not mine.is_private(page(url)), url
