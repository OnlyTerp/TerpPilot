import io
import json

from terp.brains import web


def test_optional_metadata_does_not_break_model_discovery(monkeypatch):
    data = [{"id": "first", "meta": "custom"},
            {"id": "second", "meta": {"n_ctx_train": 8192}},
            {"id": "third", "context_length": 4096, "meta": {"n_ctx_train": 8192}}]

    def opened(*args):
        return io.BytesIO(), io.BytesIO(json.dumps({"data": data}).encode())

    monkeypatch.setattr(web.Web, "_open", opened)
    monkeypatch.setattr(web.OpenBrain, "_get", lambda *args, **kwargs: {})
    _, found = web.models("http://127.0.0.1/v1")
    assert [(row["id"], row["context"]) for row in found] == [
        ("first", 0), ("second", 8192), ("third", 4096)]
