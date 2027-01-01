from types import SimpleNamespace

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.brains.claude import ClaudeBrain


def test_result_without_usage_does_not_reuse_previous_tokens(monkeypatch):
    events = iter([
        dict(type="stream_event", event=dict(type="message_start", message=dict(usage=dict(input_tokens=12, output_tokens=4)))),
        dict(type="result", result="first"),
        dict(type="result", result="second"),
    ])
    process = SimpleNamespace(asked=False, running=True, owed=0, heard=0, told=0,
                              send=lambda *args: None, next=lambda timeout: next(events))
    brain = ClaudeBrain("example", "rules")
    brain.p = process
    monkeypatch.setattr(brain, "_spare", lambda off: None)
    assert brain.ask("one") == "first"
    first = brain.used
    assert brain.ask("two") == "second"
    assert not brain.used
    assert first == dict(read=12, cached=0, wrote=4)
