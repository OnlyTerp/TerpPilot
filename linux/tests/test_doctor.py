import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from terp import doctor as d  # noqa: E402


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path / "ada-lovelace"))
    monkeypatch.setenv("USER", "ada-lovelace")
    (tmp_path / "ada-lovelace").mkdir()
    for x in ("DISPLAY", "WAYLAND_DISPLAY", "XDG_CURRENT_DESKTOP", "DBUS_SESSION_BUS_ADDRESS"):
        monkeypatch.delenv(x, raising=False)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/nonexistent")


@pytest.fixture
def server():
    class H(BaseHTTPRequestHandler):
        seen = []

        def do_GET(self):
            H.seen.append(self.headers.get("Authorization"))
            body = json.dumps(dict(data=[dict(id="nomic-embed"), dict(id="qwen:8b")])).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}/v1", H.seen
    s.shutdown()


def test_every_row_has_the_same_shape():
    rows = d.check()
    assert len(rows) > 5
    for r in rows:
        assert set(r) == {"name", "ok", "needed", "detail", "fix"}
        assert isinstance(r["ok"], bool) and r["name"] and bool(r["fix"]) != r["ok"]


def test_one_that_breaks_stops_nothing(monkeypatch):
    def broken():
        raise RuntimeError("no")
    monkeypatch.setattr(d, "CHECKS", (broken, d.system))
    rows = d.check()
    assert not rows[0]["ok"] and not rows[0]["needed"] and any(r["name"] == "Python" for r in rows)


def test_nothing_hangs():
    t = time.monotonic()
    with pytest.raises(TimeoutError):
        d.within(.1, lambda: time.sleep(5))
    assert time.monotonic() - t < 1


def test_json_and_exit_code(capsys, monkeypatch):
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Signed in to Claude", False, "", "sign in"), d.row("Tray", False, needed=False, fix="x")],))
    assert d.main(["--json"]) == 2
    got = json.loads(capsys.readouterr().out)
    assert got["ok"] is False and got["checks"][0]["name"] == "Signed in to Claude"
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Python", False, "", "x")],))
    assert d.main([]) == 1
    monkeypatch.setattr(d, "CHECKS", (lambda: [d.row("Python", True), d.row("Tray", False, needed=False, fix="x")],))
    assert d.main([]) == 0


@pytest.mark.parametrize("text", [
    "/home" "/ada-lovelace/.config/terppilot", "ada-lovelace said", "nothing answers at http://nas.fritz.box:11434/v1/x", "http://192.168.1.20:8080/v1", "https://models.secret-company.com/v1",
    "10.0.0.7 is down", "mail ada" "@lovelace.org", "Bearer abcdefg", "sk-" "ant-api03-abcdefghijklmnop", "fe80:0:0:0:1:2:3:4", "~/projects/terp", "/mnt" "/work/things", "workstation.local"])
def test_the_report_has_nothing_private(text):
    got = d.clean(text)
    assert not re.search(r"(?i)lovelace|192\.168|10\.0\.0|secret|nas\b|abcdefg|fe80|projects|/mnt|workstation", got), got


def test_the_report_keeps_what_helps(monkeypatch):
    monkeypatch.setenv("MY_API_KEY", "hunter2hunter2")
    for text in ("http://127.0.0.1:11434/v1", "Ubuntu 24.04.5 LTS, kernel 6.8.0-45-generic, x86_64", "RemoteDesktop 2, GlobalShortcuts 1", "https://code.claude.com/docs/en/setup", "Python 3.12.3"):
        assert d.clean(text) == text
    assert "hunter2" not in d.clean("it said hunter2hunter2")
    assert "/home" not in d.report([d.row("x", False, "/home" "/someone/x is broken", "")])


def test_setup_keeps_the_server_address_out_of_messages(monkeypatch, capsys):
    monkeypatch.setattr(d, "models_at", lambda *_: None)
    assert d.choose(["brain=local", "address=https://private.example/v1?token=hidden", "model=demo"]) == 0
    out = capsys.readouterr()
    text = out.out + out.err + str(d.brain())
    assert "private.example" not in text and "hidden" not in text


def test_server_brain(server):
    address, seen = server
    assert d.choose([f"address={address}", "brain=local", "model=", "voice=none", "key="]) == 0
    s = d.settings()
    assert (s.brain, s.server_model, s.server_address, s.ears) == ("server", "qwen:8b", address, "off")         # one that only makes vectors is not taken
    assert all(r["ok"] for r in d.brain())
    s.set(server_model="other")
    assert [r["ok"] for r in d.brain()] == [True, False]
    s.set(server_address="http://127.0.0.1:9/v1")
    assert "nothing answers" in d.brain()[0]["detail"]


def test_a_key_does_not_follow_to_another_server(server, monkeypatch):
    address, seen = server
    monkeypatch.setenv("SOME_KEY", "geheim-geheim")

    class Elsewhere(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", address + "/models")
            self.end_headers()

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), Elsewhere)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        assert d.models_at(f"http://127.0.0.1:{s.server_port}/v1", "SOME_KEY") is None and not seen
    finally:
        s.shutdown()


def test_a_key_does_not_travel_in_the_open(server, monkeypatch):
    address, seen = server
    monkeypatch.setenv("SOME_KEY", "geheim-geheim")
    d.models_at(address, "SOME_KEY")
    assert seen[-1] == "Bearer geheim-geheim"                           # to this PC itself it may
    asked = []

    class No:
        def open(self, req, timeout):
            asked.append(req)
            raise OSError
    monkeypatch.setattr(d.urllib.request, "build_opener", lambda *a: No())
    d.models_at("http://example.com/v1", "SOME_KEY")
    d.models_at("https://example.com/v1", "SOME_KEY")
    d.models_at("http://localhost.example.com/v1", "SOME_KEY")
    assert [bool(r.headers) for r in asked] == [False, True, False]


def test_a_key_in_the_keyring_counts(server, monkeypatch):
    from terp.brains import keys
    address, seen = server
    monkeypatch.delenv("RING_KEY", raising=False)
    monkeypatch.setattr(keys, "key_get", lambda name: "geheim-geheim" if name == "RING_KEY" else "")
    d.choose([f"address={address}", "brain=local", "model=qwen:8b", "key=RING_KEY"])
    assert all(r["ok"] for r in d.brain()) and seen[-1] == "Bearer geheim-geheim"


@pytest.mark.parametrize("brain,use", [("server", "local"), ("anthropic", "api"), ("claude", "claude")])
def test_the_question_goes_to_the_chosen_brain(monkeypatch, brain, use):
    from terp import brains
    asked = []

    class One:
        def ask(self, text):
            return "mango."

        def close(self): ...
    monkeypatch.setattr(brains, "pick", lambda s: asked.append(s) or One())
    assert d.answer(dict(brain=brain, server_address="http://127.0.0.1:9/v1", server_model="m"))["ok"]
    assert asked[0]["brain"]["use"] == use and (brain != "server" or asked[0]["brain"]["address"] == "http://127.0.0.1:9/v1")


def test_choose_api():
    assert d.choose(["brain=api", "address=https://api.anthropic.com", "model=m", "key=MY_KEY", "maker="]) == 0
    s = d.settings()
    assert (s.brain, s.anthropic_model, s.anthropic_key) == ("anthropic", "m", "MY_KEY")
    row = [r for r in d.brain() if r["name"].startswith("Key")][0]
    assert not row["ok"] and "MY_KEY" in row["name"]
    assert d.choose(["brain=api", "address=https://openrouter.ai/api/v1", "model=v/m", "key=sk-notaname"]) == 1


def test_no_brain_is_no_mistake():
    rows = d.brain()
    assert len(rows) == 1 and not rows[0]["ok"] and not rows[0]["needed"]
    assert d.choose(["brain=", "voice=local"]) == 0 and d.settings().brain == "claude" and "brain" not in d.kept()
    assert d.choose(["brain=none", "voice=local"]) == 0 and d.settings().brain == "none" and not d.brain()[0]["needed"]


def test_short_commands_only_even_with_a_saved_provider(monkeypatch):
    from fake import FakeBrain, FakeDesktop, FakeScreen
    from terp import brains, wiring
    from terp.core import Down
    from terp.pilot import Pilot

    picked, fake = [], FakeBrain({"do": "done", "say": "A form."})
    monkeypatch.setattr(brains, "pick", lambda s, role="planner", web=False: picked.append(s[role if role == "thinker" else "brain"]["use"]) or fake)
    monkeypatch.setattr(wiring, "own_log", lambda: None)
    settings = d.settings()
    settings.set(brain="chatgpt", thinker="server", server_key="MY_KEY", chatgpt_model="saved", ears="off")
    parts = wiring.Parts(settings, tests=True)
    try:
        pilot = Pilot(FakeDesktop(FakeScreen()), None, parts.brains.planner, parts.brains.thinker)
        parts.brains.warm()
        assert picked == ["chatgpt"] and fake.warmed == 1
        assert d.choose(["brain=none"]) == 0
        parts.brains.warm()                     # the running app has not polled its settings yet
        assert (settings.brain, settings.thinker, settings.server_key, settings.chatgpt_model, settings.ears) == ("none", "server", "MY_KEY", "saved", "off")
        assert d.brain(ask=True)[0]["ok"]
        goal = "tell me what this window is about"
        for cached in (True, False):
            if not cached:
                parts.brains.reset()
            parts.brains.warm()
            out = pilot.run(goal)
            assert out.status == "error" and "Short commands only" in out.say
            with pytest.raises(Down, match="Short commands only"):
                parts.brains.thinker(web=True)
        assert pilot.run("open calculator").status == "done" and pilot.desktop.did == ["open calculator"]
        assert picked == ["chatgpt"] and fake.warmed == 1 and not fake.asked
        assert d.choose(["brain=chatgpt"]) == 0
        assert pilot.run(goal).say == "A form." and len(fake.asked) == 1
    finally:
        parts.close()


def test_the_list_of_packages():
    rows = d.listed()
    assert all(len(r) == 9 for r in rows)
    assert d.there("cmd:nothing-like-this,sh") and not d.there("cmd:nothing-like-this") and d.there("py:json,re") and not d.there("py:nothing_like_this") and not d.there("gi:Nothing-1.0")


def test_wanted_models_are_ones_everybody_may_use(monkeypatch):
    from terp.voice import models
    for lang in ("en_US.UTF-8", "de_DE.UTF-8", "fr_FR.UTF-8", "ja_JP.UTF-8"):
        monkeypatch.setenv("LANG", lang)
        monkeypatch.delenv("LC_ALL", raising=False)
        names = d.wanted()
        assert names[0] == "vad" and [models.CATALOG[n].use for n in names] == (["vad", "ears", "voice"] if lang[:2] in ("de", "fr") else ["vad", "stop", "ears", "voice"])
        assert not {"lessac", "ryan", "amy"} & set(names)               # their recordings may not be used by everybody for everything


def test_reading_warns_when_a11y_disabled_in_env(monkeypatch):
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-1")
    monkeypatch.setattr(d, "run", lambda *a, **k: "0")
    monkeypatch.setenv("GTK_A11Y", "none")
    monkeypatch.delenv("NO_AT_BRIDGE", raising=False)
    rows = d.reading()
    env_rows = [r for r in rows if r["name"] == "Accessibility in the environment"]
    assert len(env_rows) == 1 and not env_rows[0]["ok"] and not env_rows[0]["needed"]
    assert "GTK_A11Y=none" in env_rows[0]["detail"] and "uwsm/env.d" in env_rows[0]["fix"]
    monkeypatch.delenv("GTK_A11Y", raising=False)
    assert not [r for r in d.reading() if r["name"] == "Accessibility in the environment"]
