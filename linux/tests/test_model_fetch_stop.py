import hashlib
import io
from unittest.mock import Mock

import pytest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import core
from terp.voice import models


@pytest.mark.parametrize("already_stopped", [False, True])
def test_stop_before_download_or_at_last_progress(tmp_path, monkeypatch, already_stopped):
    data = b"test model"
    model = models.Model("vad", "example", len(data), hashlib.sha256(data).hexdigest(), "example", "file")
    monkeypatch.setitem(models.CATALOG, "example", model)
    monkeypatch.setenv("TERPPILOT_MODELS", str(tmp_path))
    download = Mock(return_value=io.BytesIO(data))
    monkeypatch.setattr(models.urllib.request, "urlopen", download)
    stopped = already_stopped

    def progress(done, size):
        nonlocal stopped
        stopped = done == size

    with pytest.raises(core.Halt):
        models.fetch("example", progress, lambda: stopped)
    assert download.call_count == int(not already_stopped)
    assert not list(tmp_path.iterdir())
