import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Outcome
from terp.services.history import History
from terp.services.hush import GONE
from terp.services.store import Store


def test_history_scrubs_app_label_before_saving_and_indexing(tmp_path):
    store = Store(tmp_path)
    history = History(store)
    example = "123456"
    entry = history.add("Read the window", Outcome("done"), "Editor verification code " + example)
    assert GONE in entry["app"]
    assert example not in store.path("history").read_text()
    assert not History(store).search(example)
    assert History(store).search("Editor")[0]["id"] == entry["id"]
