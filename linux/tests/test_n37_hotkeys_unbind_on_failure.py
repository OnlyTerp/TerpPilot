import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import hotkeys as h
from terp.core import Trouble


def test_hotkeys_unbinds_non_hypr_backend_when_all_candidates_fail(monkeypatch):
    said = []
    way = h.SwayKeys(lambda name, down: None)
    way.proc = object()
    monkeypatch.setattr(way, "_say", lambda cmd: said.append(cmd) or True)
    monkeypatch.setattr(h, "kind", lambda: "sway")

    busy = {}
    k = h.Hotkeys(lambda: None, lambda: None, taken=lambda: dict(busy), way=way)
    assert k.use("f9") == "f9"
    assert k.name == "SwayKeys"
    assert way.bound == {"talk": "F9"}

    busy.update({c: "is in use here already" for c in h.CHOICES})
    busy["f10"] = "is in use here already"
    assert k.use("f10") == ""
    assert k.combo == ""
    assert k.name == ""
    assert not way.bound
    assert "unbindsym --no-repeat F9" in said
    assert "unbindsym --release F9" in said


def test_hotkeys_clears_name_when_unbind_fails_on_broken_backend(monkeypatch):
    class FailingWay:
        releases = True

        def __init__(self):
            self.fail = False
            self.unbound = []

        def bind(self, name, combo):
            if self.fail:
                raise Trouble("taken")
            return combo

        def unbind(self, name):
            self.unbound.append(name)
            raise Trouble("desktop gone")

        def close(self):
            pass

    monkeypatch.setattr(h, "kind", lambda: "gnome")
    way = FailingWay()
    k = h.Hotkeys(lambda: None, lambda: None, taken=lambda: {}, way=way)
    assert k.use("f9") == "f9"
    assert k.name == "FailingWay"

    way.fail = True
    assert k.use("f10") == ""
    assert way.unbound == ["talk"]
    assert k.combo == ""
    assert k.name == ""
