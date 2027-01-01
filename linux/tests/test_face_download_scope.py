from unittest.mock import Mock

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import face


def test_server_model_named_download_is_not_a_speech_install(monkeypatch):
    view = face.Face.__new__(face.Face)
    view.names = Mock()
    thread = Mock()
    monkeypatch.setattr(face, "threading", Mock(Thread=thread))
    view.setting("server_model", "download:latest")
    thread.assert_not_called()
    view.names.set.assert_called_once_with("server_model", "download:latest")
    for key in ("voice", "ears"):
        view.setting(key, "download:example")
        thread.assert_called_with(target=view.fetch, args=(key, "example"), daemon=True)
    assert thread.return_value.start.call_count == 2
