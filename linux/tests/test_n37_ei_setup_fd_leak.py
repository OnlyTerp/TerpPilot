import errno
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble
from terp.hands import portal


def _is_closed(fd: int) -> bool:
    try:
        os.fstat(fd)
        return False
    except OSError as e:
        return e.errno == errno.EBADF


def test_ei_closes_fd_when_setup_backend_fd_fails(monkeypatch):
    r_fd, w_fd = os.pipe()
    os.close(w_fd)
    unreffed = []
    fake_lib = SimpleNamespace(
        ei_new_sender=lambda ctx: 101,
        ei_configure_name=lambda ei, name: None,
        ei_setup_backend_fd=lambda ei, fd: -errno.EINVAL,
        ei_unref=lambda ei: unreffed.append(ei),
    )
    monkeypatch.setattr(portal, "_ei", lambda: fake_lib)
    try:
        with pytest.raises(Trouble, match="did not open"):
            portal.Ei(r_fd)
        assert unreffed == [101]
        assert _is_closed(r_fd)
    finally:
        if not _is_closed(r_fd):
            os.close(r_fd)


def test_ei_closes_fd_when_new_sender_returns_null(monkeypatch):
    r_fd, w_fd = os.pipe()
    os.close(w_fd)
    configured = []
    fake_lib = SimpleNamespace(
        ei_new_sender=lambda ctx: None,
        ei_configure_name=lambda ei, name: configured.append((ei, name)),
        ei_setup_backend_fd=lambda ei, fd: 0,
        ei_unref=lambda ei: None,
    )
    monkeypatch.setattr(portal, "_ei", lambda: fake_lib)
    try:
        with pytest.raises(Trouble, match="did not open"):
            portal.Ei(r_fd)
        assert configured == []
        assert _is_closed(r_fd)
    finally:
        if not _is_closed(r_fd):
            os.close(r_fd)


def test_ei_closes_context_when_handshake_wait_raises(monkeypatch):
    r_fd, w_fd = os.pipe()
    os.close(w_fd)
    unreffed = []
    fake_lib = SimpleNamespace(
        ei_new_sender=lambda ctx: 202,
        ei_configure_name=lambda ei, name: None,
        ei_setup_backend_fd=lambda ei, fd: 0,
        ei_get_fd=lambda ei: r_fd,
        ei_unref=lambda ei: unreffed.append(ei),
    )
    monkeypatch.setattr(portal, "_ei", lambda: fake_lib)
    monkeypatch.setattr(portal.select, "select", lambda *a: (_ for _ in ()).throw(OSError("broken fd")))
    try:
        with pytest.raises(OSError, match="broken fd"):
            portal.Ei(r_fd)
        assert unreffed == [202]
    finally:
        os.close(r_fd)
