"""Plain HTTP dialing must never connect to public IPs or send keys off-machine."""
import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import core
from terp.brains import web


class _FakeSocket:
    def __init__(self, dialed, fail=()):
        self._dialed = dialed
        self._fail = set(fail)

    def settimeout(self, _t):
        pass

    def setsockopt(self, *_a):
        pass

    def connect(self, addr):
        self._dialed.append(addr)
        if addr[0] in self._fail:
            raise OSError("refused")

    def shutdown(self, *_a):
        pass

    def close(self):
        pass


def test_http_dual_stack_never_dials_public_ipv6(monkeypatch):
    dialed = []
    monkeypatch.setattr(web, "_look_up", lambda *a: ["2a00::1", "10.0.0.5"])
    monkeypatch.setattr(socket, "socket", lambda *a: _FakeSocket(dialed))
    brain = web.OpenBrain("http://bigbox.local:11434/v1", "m", "r", local=True)
    conn = brain._dial(web.Job())
    conn.close()
    assert dialed == [("10.0.0.5", 11434)]


def test_http_does_not_fall_back_to_public_ipv6_when_private_fails(monkeypatch):
    dialed = []
    monkeypatch.setattr(web, "_look_up", lambda *a: ["10.0.0.5", "2a00::1"])
    monkeypatch.setattr(socket, "socket", lambda *a: _FakeSocket(dialed, fail=("10.0.0.5",)))
    brain = web.OpenBrain("http://bigbox.local:11434/v1", "m", "r", local=True)
    with pytest.raises(OSError):
        brain._dial(web.Job())
    assert dialed == [("10.0.0.5", 11434)]


def test_http_with_key_refuses_non_loopback_resolved_address(monkeypatch):
    dialed = []
    monkeypatch.setattr(web, "_look_up", lambda *a: ["192.168.1.5"])
    monkeypatch.setattr(socket, "socket", lambda *a: _FakeSocket(dialed))
    brain = web.OpenBrain("http://localhost:11434/v1", "m", "r", key="tok-123", local=True)
    with pytest.raises(core.Down, match="your key"):
        brain._dial(web.Job())
    assert dialed == []


def test_http_with_key_skips_non_loopback_and_dials_loopback(monkeypatch):
    dialed = []
    monkeypatch.setattr(web, "_look_up", lambda *a: ["192.168.1.5", "127.0.0.1"])
    monkeypatch.setattr(socket, "socket", lambda *a: _FakeSocket(dialed))
    brain = web.OpenBrain("http://localhost:11434/v1", "m", "r", key="tok-123", local=True)
    conn = brain._dial(web.Job())
    conn.close()
    assert dialed == [("127.0.0.1", 11434)]
