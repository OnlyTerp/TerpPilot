"""The desktop portal is started anew, after an update for instance. Its sessions are gone then, and nobody says so. The bus is made up here, so this needs no PyGObject."""
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble                       # noqa: E402
from terp.hands import portal                       # noqa: E402
from terp.hands.keymap import Keymap                # noqa: E402


class Variant:
    def __init__(self, _kinds, value):
        self.value = value

    def unpack(self):
        out = lambda v: out(v.value) if isinstance(v, Variant) else {k: out(x) for k, x in v.items()} if isinstance(v, dict) else tuple(map(out, v)) if isinstance(v, (tuple, list)) else v  # noqa: E731
        return out(self.value)


class Failure(Exception):
    message = "Invalid session"

    def matches(self, *_):
        return False


class Connection:
    """The bus with a portal on it. A session lives as long as the portal that gave it."""
    def __init__(self):
        self.heard, self.n, self.life, self.sessions, self.keys = {}, 0, 1, set(), []

    def get_unique_name(self):
        return ":1.7"

    def signal_subscribe(self, sender, face, member, path, about, _flags, do):
        self.n += 1
        self.heard[self.n] = (sender, face, member, path, about, do)
        return self.n

    def signal_unsubscribe(self, n):
        del self.heard[n]

    def tell(self, sender, face, member, path, args):
        for s, f, m, p, about, do in list(self.heard.values()):
            if (s, f, m) == (sender, face, member) and p in (None, path) and about in (None, args[0]):
                do(self, s, path, f, m, Variant("", args))

    def restart(self):
        self.sessions.clear()
        name = "org.freedesktop.DBus"
        for old, new in ((f":1.{self.life}00", ""), ("", f":1.{self.life + 1}00")):
            self.tell(name, name, "NameOwnerChanged", "/org/freedesktop/DBus", (portal.NAME, old, new))
        self.life += 1

    def call_sync(self, _name, path, _face, method, v, *_):
        args = v.unpack()
        if method == "Get":
            return Variant("", (1 if args[1] == "version" else 3,))
        if method.startswith("Notify"):
            if args[0] not in self.sessions:
                raise Failure()
            if "Keycode" in method or "Keysym" in method:
                self.keys.append(args[2:])
            return Variant("", ())
        if method == "Close":
            self.sessions.discard(path)
            return Variant("", ())
        at = f"{portal.PATH}/request/1_7/{args[-1]['handle_token']}"
        given = {}
        if method == "CreateSession":
            given = {"session_handle": f"{portal.PATH}/session/{len(self.heard)}-{self.life}"}
            self.sessions.add(given["session_handle"])
        if method == "Start":
            given = {"devices": 3}
        self.tell(portal.NAME, portal.P + "Request", "Response", at, (0, given))
        return Variant("", (at,))


class Bus(portal.Bus):
    def __init__(self):
        self.con = Connection()
        self.GLib = types.SimpleNamespace(Variant=Variant, Error=Failure)
        self.Gio = types.SimpleNamespace(DBusSignalFlags=types.SimpleNamespace(NONE=0), DBusCallFlags=types.SimpleNamespace(NONE=0), io_error_quark=lambda: 0, IOErrorEnum=types.SimpleNamespace(TIMED_OUT=0),
                                         dbus_error_get_remote_error=lambda e: "org.freedesktop.DBus.Error.AccessDenied", dbus_error_strip_remote_error=lambda e: None)

    def later(self, do):
        return do()


@pytest.fixture
def hands(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    bus = Bus()
    monkeypatch.setattr(portal.Bus, "get", classmethod(lambda cls: bus))
    monkeypatch.setattr(Keymap, "now", classmethod(lambda cls: (_ for _ in ()).throw(Trouble("no layout is needed here"))))
    h = portal.PortalHands(ei=False)
    yield h
    h.close()
    assert not bus.con.heard                                # nobody listens on for a session that is over


def test_keys_work_again_after_the_portal_was_started_anew(hands):
    con = portal.Bus.get().con
    hands.key("enter")
    first = hands.session
    con.keys.clear()
    con.restart()
    hands.key("enter")
    assert hands.session and hands.session != first and con.keys
    con.keys.clear()
    hands.key("enter")                                      # and the new one stays
    assert len(con.keys) == 2
