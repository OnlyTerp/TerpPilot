"""Regression test for negative-origin and off-screen clamping in kwin.crop."""
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Rect, Trouble
from terp.desktops import kwin


def _install_fake_gi(monkeypatch, width: int, height: int):
    cuts: list[tuple[int, int, int, int]] = []

    class _FakeError(Exception):
        pass

    class _FakeSubPixbuf:
        def save_to_bufferv(self, fmt, keys, values):
            return True, b"PNGDATA"

    class _FakePixbuf:
        def get_width(self):
            return width

        def get_height(self):
            return height

        def new_subpixbuf(self, x, y, w, h):
            cuts.append((x, y, w, h))
            return _FakeSubPixbuf()

    class _FakeLoader:
        def write(self, data):
            pass

        def close(self):
            pass

        def get_pixbuf(self):
            return _FakePixbuf()

    gi_mod = types.ModuleType("gi")
    gi_mod.require_version = lambda name, ver: None
    repo_mod = types.ModuleType("gi.repository")
    repo_mod.GdkPixbuf = types.SimpleNamespace(PixbufLoader=_FakeLoader)
    repo_mod.GLib = types.SimpleNamespace(Error=_FakeError)
    gi_mod.repository = repo_mod

    monkeypatch.setitem(sys.modules, "gi", gi_mod)
    monkeypatch.setitem(sys.modules, "gi.repository", repo_mod)
    return cuts


def test_crop_clamps_partially_offscreen_left_and_top_without_shifting(monkeypatch):
    cuts = _install_fake_gi(monkeypatch, 1000, 800)
    out = kwin.crop(b"raw", Rect(-40, -20, 100, 80), Rect(0, 0, 1000, 800))
    assert out == b"PNGDATA"
    assert cuts == [(0, 0, 60, 60)]


def test_crop_rejects_area_completely_offscreen_left_or_top(monkeypatch):
    cuts = _install_fake_gi(monkeypatch, 1000, 800)
    with pytest.raises(Trouble, match="nothing to take a picture of"):
        kwin.crop(b"raw", Rect(-200, 0, 100, 100), Rect(0, 0, 1000, 800))
    with pytest.raises(Trouble, match="nothing to take a picture of"):
        kwin.crop(b"raw", Rect(0, -150, 100, 100), Rect(0, 0, 1000, 800))
    assert cuts == []


def test_crop_respects_nonzero_whole_origin_and_scale(monkeypatch):
    cuts = _install_fake_gi(monkeypatch, 500, 400)
    out = kwin.crop(b"raw", Rect(80, 50, 100, 80), Rect(100, 50, 1000, 800))
    assert out == b"PNGDATA"
    assert cuts == [(0, 0, 40, 40)]
