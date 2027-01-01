"""The thinker is the same kind as the brain unless the settings say otherwise, and a model on this PC stays one."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import brains  # noqa: E402

HERE, THERE = "http://127.0.0.1:1234/v1", "http://127.0.0.1:8080/v1"


def test_another_address_is_not_another_kind():
    settings = dict(brain=dict(use="local", address=HERE, model="small"), thinker=dict(address=THERE, model="large"))
    got = brains.pick(settings, "thinker")
    assert brains.leaves(settings, "thinker") == "" and isinstance(got, brains.OpenBrain)
    assert brains.mind(settings, "thinker")["address"] == THERE and got.name == "large"


def test_the_key_of_the_brain_does_not_go_to_another_address():
    settings = dict(brain=dict(use="api", address="https://one.example/v1", key="ONE_KEY", model="a"), thinker=dict(address="https://two.example/v1", model="b"))
    got = brains.mind(settings, "thinker")
    assert got["use"] == "api" and got["key"] != "ONE_KEY" and brains.leaves(settings, "thinker") == "two.example"


@pytest.mark.parametrize("brain, thinker", [({}, dict(address=brains.OLLAMA)), (dict(address=brains.OLLAMA), dict(use="local")), (dict(address=brains.OLLAMA), {}), ({}, dict(use="local", address=brains.OLLAMA))])
def test_the_usual_address_written_out_is_the_same_server(brain, thinker):
    got = brains.mind(dict(brain=dict(use="local", model="m", context=8192, **brain), thinker=thinker), "thinker")
    assert (got["model"], got["context"], got["address"]) == ("m", 8192, brains.OLLAMA)


def test_what_the_settings_say_counts():
    settings = dict(brain=dict(use="local", address=HERE, model="small"), thinker=dict(use="claude"))
    got = brains.mind(settings, "thinker")
    assert got["use"] == "claude" and got["model"] == brains.MODELS["claude"][1] and "address" not in got
    assert brains.mind({}, "thinker")["use"] == "claude"
