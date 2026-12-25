"""Is somebody at the PC? With a bus of its own and a screen saver made up here."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from terp import away  # noqa: E402


class Quiet(away.Away):
    """Without its thread."""
    def __init__(self):
        self.told = []
        super().__init__(self.told.append)

    def _run(self):
        self.ready.set()


@pytest.fixture
def a(monkeypatch):
    monkeypatch.setattr(away, "locker", lambda: False)
    return Quiet()


def test_waking_up_does_not_unlock(a):
    a.says("org.gnome.ScreenSaver", True)
    a.says("sleep", True)
    a.says("sleep", False)
    assert a.gone and a.told == [True]
    a.says("org.gnome.ScreenSaver", False)
    assert a.told == [True, False]


def test_a_lock_that_nobody_carries_out_ends(a, monkeypatch):
    a.says("asked", True)
    a.look()
    assert a.gone
    a.asked -= away.WORD + 1
    a.look()
    assert not a.gone
    a.says("asked", True)
    a.says("hint", True)
    a.says("hint", False)                       # GNOME: the password was typed, and no Unlock comes
    assert not a.gone


def test_a_locker_is_seen_because_it_runs(tmp_path):
    p = tmp_path / "swaylock"
    shutil.copy(shutil.which("sleep"), p)
    q = Quiet()
    assert not q.now()
    job = subprocess.Popen([str(p), "30"])
    try:
        end = time.monotonic() + 2
        while not q.now() and time.monotonic() < end:
            time.sleep(.01)
        assert q.now()
        q.look()
        assert q.told == [True]
    finally:
        job.kill()
        job.wait()
    q.look()
    assert q.told == [True, False]


SAVER = """
import sys, time
sys.path.insert(0, sys.argv[1])
from gi.repository import Gio, GLib
from terp import away
away.locker = lambda: False
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
N, P, on = "org.gnome.ScreenSaver", "/org/gnome/ScreenSaver", [True]
node = Gio.DBusNodeInfo.new_for_xml(f'<node><interface name="{N}"><method name="GetActive"><arg type="b" direction="out"/></method></interface></node>')
bus.register_object(P, node.interfaces[0], lambda *a: a[-1].return_value(GLib.Variant("(b)", (on[0],))), None, None)
Gio.bus_own_name_on_connection(bus, N, 0, None, None)
told = []
def until(what):
    end = time.monotonic() + 5
    while not what() and time.monotonic() < end:
        GLib.MainContext.default().iteration(False)
        time.sleep(.005)
    assert what(), told
end = time.monotonic() + .3
while time.monotonic() < end:
    GLib.MainContext.default().iteration(False)
import threading
a = away.Away(told.append)
until(lambda: told == [True])                   # it was locked before TerpPilot started
until(a.ready.is_set)
time.sleep(.1)
on[0] = False
bus.emit_signal(None, P, N, "ActiveChanged", GLib.Variant("(b)", (False,)))
until(lambda: told == [True, False])
print("fine")
"""


@pytest.mark.skipif(not shutil.which("dbus-run-session"), reason="no dbus-run-session")
def test_locked_before_the_start():
    pytest.importorskip("gi")
    r = subprocess.run(["dbus-run-session", "--", sys.executable, "-c", SAVER, str(Path(__file__).resolve().parent.parent)], capture_output=True, text=True, timeout=30, env={**os.environ, "DBUS_SYSTEM_BUS_ADDRESS": "unix:path=/nonexistent"})
    assert r.stdout.strip() == "fine", r.stderr[-1500:]
