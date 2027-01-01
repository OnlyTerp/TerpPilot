import json

import pytest

np = pytest.importorskip("numpy")

from terp import core
from terp.voice import ears


@pytest.mark.parametrize("value", [None, False, 7, ["hello"], {"word": "hello"}])
def test_non_text_is_not_a_transcript(monkeypatch, value):
    server = ears.Server("http://127.0.0.1")
    reply = json.dumps({"text": value}).encode()
    monkeypatch.setattr(server.line, "ask", lambda *_: reply)
    with pytest.raises(core.Down, match="make sense"):
        server.read(np.zeros(160, dtype="float32"))


def test_empty_transcript_is_still_silence(monkeypatch):
    server = ears.Server("http://127.0.0.1")
    monkeypatch.setattr(server.line, "ask", lambda *_: b'{"text": ""}')
    assert server.read(np.zeros(160, dtype="float32")) == ""
