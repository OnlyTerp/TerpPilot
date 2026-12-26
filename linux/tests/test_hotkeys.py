"""Which key is chosen, what is taken already, and the lines for a config file. What needs a display starts one of its own."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import hotkeys as h  # noqa: E402
from terp.core import Trouble  # noqa: E402


@pytest.mark.parametrize("said, key", [("<Primary><Alt>l", "ctrl+alt+l"), ("Ctrl + Alt + L", "ctrl+alt+l"), ("Mod1+Control+l", "ctrl+alt+l"), ("<Super>l", "super+l"), ("Meta+L", "super+l"),
                                       ("<Control><Alt>Return", "ctrl+alt+enter"), ("F6", "f6"), ("Mod4+Shift+space", "shift+super+space"), ("", ""), ("banana split", "")])
def test_one_way_to_write_it(said, key):
    assert h.norm(said) == key


class Way:
    """A desktop's way to take keys. `gone`: what other programs hold."""
    releases = True

    def __init__(self, gone=(), broken=False):
        self.gone, self.broken, self.bound, self.esc, self.closed = gone, broken, {}, None, False

    def bind(self, name, combo):
        if self.broken:
            raise RuntimeError("no such interface")
        if combo in self.gone:
            raise Trouble("another program uses that key already")
        self.bound[name] = combo
        return combo

    def escapes(self, fn): self.esc = fn
    def close(self): self.closed = True


def keys(way, busy=None):
    return h.Hotkeys(lambda: None, lambda: None, lambda: None, taken=lambda: busy or {}, way=way)


def test_the_usual_key():
    k = keys(Way())
    assert k.use() == "ctrl+alt+l" and k.note == "" and k.shown == "Ctrl+Alt+L" and k.releases and k.way.esc


def test_where_it_locks_the_screen():
    k = keys(Way(), {"ctrl+alt+l": "locks the screen"})
    assert k.use() == "ctrl+alt+space" and k.note == "Ctrl+Alt+L locks the screen. I use Ctrl+Alt+Space instead."


def test_taken_by_another_program():
    k = keys(Way(gone=("ctrl+alt+l", "ctrl+alt+space")))
    assert k.use("Ctrl+Alt+L") == "alt+super+space" and "taken by another program" in k.note


def test_the_users_own_choice():
    k = keys(Way())
    assert k.use("F9") == "f9" and k.use("nonsense key") == "ctrl+alt+l" and "is no key I know" in k.note


def test_changing_it_keeps_the_way():
    k = keys(Way())
    k.use()
    assert k.use("ctrl+alt+j") == "ctrl+alt+j" and k.way.bound == {"talk": "ctrl+alt+j"}


def test_nothing_works(monkeypatch):
    monkeypatch.setattr(h, "kind", lambda: "niri")
    k = keys(Way(broken=True))
    assert k.use() == "" and "No key could be set up" in k.note and "config.kdl" in k.note


def test_config_of_sway():
    text = "set $mod Mod4\nset $lock swaylock -f\nbindsym $mod+Return exec foot\n  bindsym --to-code Ctrl+Mod1+l exec $lock\nbindsym --release Print exec grim\n# bindsym F6 exec no\n"
    got = h.config_keys(text)
    assert got["super+enter"].startswith("is in use") and got["ctrl+alt+l"] == "locks the screen" or "in use" in got["ctrl+alt+l"]
    assert "print" in got and "f6" not in got


def test_kde(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "kglobalshortcutsrc").write_text("[ksmserver]\n_k_friendly_name=Session Management\nLock Session=Meta+L\\tCtrl+Alt+L\\tScreensaver,Meta+L\\tScreensaver,Lock Session\n[kwin]\nOverview=Meta+W,Meta+W,Toggle Overview\n")
    got = h.used("kde")
    assert got["ctrl+alt+l"] == got["super+l"] == "locks the screen" and "super+w" in got
    (tmp_path / "kglobalshortcutsrc").write_text("[terppilot]\n_k_friendly_name=TerpPilot\ntalk=Ctrl+Alt+L,none,Talk\n[kwin]\nOverview=Meta+W,Meta+W,Toggle Overview\n")
    got = h.used("kde")
    assert "ctrl+alt+l" not in got and "super+w" in got                 # what TerpPilot had last time does not stand in its own way


def fake(tmp_path, monkeypatch, name, out):
    f = tmp_path / name
    (tmp_path / (name + ".out")).write_text(out)
    f.write_text(f"#!/bin/sh\ncat '{tmp_path}/{name}.out'\n")
    f.chmod(0o700)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")


def test_xfce(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "xfconf-query", "/commands/custom/<Primary><Alt>l    xflock4\n/commands/custom/override  true\n/xfwm4/custom/<Alt>F4  close_window_key\n")
    got = h.used("xfce")
    assert got["ctrl+alt+l"] == "locks the screen" and "alt+f4" in got


def test_gnome_and_cinnamon(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "gsettings", "org.x screensaver ['<Control><Alt>l', 'XF86ScreenSaver']\norg.x switch-input-source ['<Super>space']\norg.x empty @as []\norg.x custom-keybindings ['/org/gnome/x/custom0/']\n")
    for where in ("gnome", "cinnamon"):
        got = h.used(where)
        assert got["ctrl+alt+l"] == "locks the screen" and "super+space" in got and len(got) < 6


def test_omarchy_descriptions(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "hyprctl", json.dumps([
        {"modmask": 64, "key": "SPACE", "dispatcher": "__lua", "arg": "17", "description": "Omarchy   menu"},
        {"modmask": 8, "key": "SPACE", "dispatcher": "exec", "arg": "omarchy-dictation toggle", "description": "Toggle dictation"},
        {"modmask": 12, "key": "L", "dispatcher": "exec", "arg": "hyprlock", "description": "Good night"},
        {"modmask": 64, "key": "Q", "dispatcher": "exec", "arg": "app --private-data"},
    ]))
    got = h.used("hyprland")
    assert got["super+space"].endswith("(Omarchy menu)")
    assert got["alt+space"].endswith("(Toggle dictation)")
    assert got["ctrl+alt+l"] == "locks the screen"
    assert "private" not in got["super+q"]


def test_hyprland_manual_shortcut(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    hypr = tmp_path / "hypr"
    hypr.mkdir()
    for file in ("hyprland.lua", "bindings.lua"):
        (hypr / file).touch()
    fake(tmp_path, monkeypatch, "hyprctl", json.dumps([{"modmask": 12, "key": "L", "dispatcher": "exec", "arg": "hyprlock"}]))
    monkeypatch.setattr(h, "program", lambda: "terppilot")
    hint = h.advice("hyprland")
    assert "bindings.lua" in hint and "CTRL + ALT + space" in hint and "TerpPilot Talk" in hint


def test_hyprland_all_suggestions_taken(monkeypatch):
    busy = [(12, "L"), (12, "space"), (72, "space"), (12, "J"), (5, "F9")]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps([dict(modmask=m, key=k) for m, k in busy]))
    hint = h.advice("hyprland")
    assert "All suggested shortcuts are in use" in hint and "hl.bind" not in hint and "bind =" not in hint


@pytest.mark.parametrize("bad", [None, {"modmask": "invalid", "key": "Q"}, {"modmask": 12, "key": "", "keycode": 46}])
def test_hyprland_partial_inventory(monkeypatch, bad):
    bindings = [
        bad,
        dict(modmask=12, key="L", dispatcher="exec", arg="hyprlock --private-data"),
        dict(modmask="12", key="space", dispatcher="exec", arg="app --private-data", description={"arg": "private"}),
        dict(modmask=64, key="Q", dispatcher="exec", arg="app --private-data", description="app --private-data"),
    ]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    monkeypatch.setattr(h, "hypr_config", lambda name: Path("bindings.lua"))
    monkeypatch.setattr(h, "program", lambda: "terppilot")
    got = h.used("hyprland")
    assert got["ctrl+alt+l"] == "locks the screen" and "ctrl+alt+space" in got
    assert "private" not in str(got)
    hint = h.advice("hyprland", "Alt+Ctrl+L")
    assert "couldn't check every Hyprland shortcut" in hint and "If Alt+Super+Space is free" in hint
    assert 'hl.bind("ALT + SUPER + space"' in hint and "TerpPilot Talk" in hint and "private" not in hint


@pytest.mark.parametrize("reply", ["", "private error", "null", "{}"])
def test_hyprland_unavailable_inventory(monkeypatch, reply):
    monkeypatch.setattr(h, "_out", lambda args: reply)
    monkeypatch.setattr(h, "hypr_config", lambda name: Path("hyprland.conf"))
    monkeypatch.setattr(h, "program", lambda: "terppilot")
    hint = h.advice("hyprland")
    assert "couldn't check Hyprland's shortcuts" in hint and "If Ctrl+Alt+L is free" in hint and "private" not in hint
    line = "bind = CTRL ALT, l, exec, terppilot talk"
    assert hint.endswith(line)
    monkeypatch.setattr(h, "_out", lambda args: "[]")
    assert h.advice("hyprland") == f"Add this line to hyprland.conf: {line}"


def test_hyprland_launcher_path(tmp_path, monkeypatch):
    import shlex
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    (tmp_path / "hypr").mkdir()
    (tmp_path / "hypr/hyprland.lua").touch()
    exe = "/opt/Terp's café/$user/terppilot"
    monkeypatch.setattr(h.shutil, "which", lambda name: exe)
    line, = h.lines("hyprland")
    assert json.dumps(shlex.quote(exe) + " talk", ensure_ascii=False) in line


def test_hyprland(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, "hyprctl", json.dumps([
        dict(modmask=12, key="L", dispatcher="exec", arg="hyprlock"),
        dict(modmask=64, key="Q", dispatcher="killactive", arg=""),
        dict(modmask=12, key="space", dispatcher="HL.Dispatcher(event)", arg="42", description="terppilot-talk-down"),
    ]))
    got = h.used("hyprland")
    assert got["ctrl+alt+l"] == "locks the screen" and "super+q" in got and "ctrl+alt+space" not in got


@pytest.mark.parametrize("lua", (False, True))
def test_hyprkeys_bind_and_unbind(monkeypatch, lua):
    said, bindings = [], []
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))

    def say(self, *args):
        said.append(args)
        if lua:
            return args[0] == "eval"
        return args[0] == "keyword"

    monkeypatch.setattr(h.HyprKeys, "_listen", lambda self: setattr(self, "sock", object()))
    monkeypatch.setattr(h.HyprKeys, "_say", say)
    k = h.HyprKeys(lambda name, down: None)
    assert k.bind("talk", "ctrl+alt+l") == "ctrl+alt+l"
    assert k.lua is lua
    if lua:
        assert any(a[0] == "eval" and 'hl.bind("CTRL + ALT + l", hl.dsp.event("terppilot-talk-down")' in a[1] and 'description = "terppilot-talk-down"' in a[1] for a in said)
        assert any(a[0] == "eval" and "release = true, transparent = true" in a[1] and 'description = "terppilot-talk-up"' in a[1] for a in said)
    else:
        assert ("keyword", "bind", "CTRL ALT, l, event, terppilot-talk-down") in said
    bindings.append(dict(key="l", modmask=12, dispatcher="HL.Dispatcher(event)", description="terppilot-talk-down") if lua else
                    dict(key="l", modmask=12, dispatcher="event", arg="terppilot-talk-down"))
    k.unbind("talk")
    if lua:
        assert said[-1] == ("eval", 'hl.unbind("CTRL + ALT + l")')
    else:
        assert said[-1] == ("keyword", "unbind", "CTRL ALT, l")


@pytest.mark.parametrize("lua", (False, True))
def test_hyprkeys_clears_stale_binds(monkeypatch, lua):
    said = []

    def say(self, *args):
        said.append(args)
        return args[0] == ("eval" if lua else "keyword")

    monkeypatch.setattr(h.HyprKeys, "_listen", lambda self: setattr(self, "sock", object()))
    monkeypatch.setattr(h.HyprKeys, "_say", say)
    old = dict(key="l", modmask=12, dispatcher="HL.Dispatcher(event)", description="terppilot-talk-up") if lua else dict(key="l", modmask=12, dispatcher="event", arg="terppilot-talk-down")
    monkeypatch.setattr(h, "_out", lambda args: json.dumps([old, old]))
    k = h.HyprKeys(lambda name, down: None)
    assert k.bind("talk", "ctrl+alt+l") == "ctrl+alt+l"
    if lua:
        unbind_idx = said.index(("eval", 'hl.unbind("CTRL + ALT + l")'))
        bind_idx = next(i for i, a in enumerate(said) if a[0] == "eval" and "hl.bind(" in a[1])
        assert unbind_idx < bind_idx
    else:
        unbind_idx = said.index(("keyword", "unbind", "CTRL ALT, l"))
        bind_idx = said.index(("keyword", "bind", "CTRL ALT, l, event, terppilot-talk-down"))
        assert unbind_idx < bind_idx


def test_hyprkeys_does_not_clear_another_shortcut(monkeypatch):
    calls = []
    old = dict(key="l", modmask=12, dispatcher="event", arg="terppilot-talk-down")
    bindings = [old]
    monkeypatch.setattr(h, "_out", lambda args: json.dumps(bindings))
    k = h.HyprKeys(lambda *args: None)
    k.sock = object()
    monkeypatch.setattr(k, "_say", lambda *args: calls.append(args) or True)
    k.bind("talk", "ctrl+alt+space")
    assert [c[1] for c in calls] == ["bind", "bindrt"]
    bindings.append(dict(key="space", modmask=12, dispatcher="exec", arg="hyprlock", description="terppilot-talk-down"))
    k.unbind("talk")                          # the user reloaded their own config
    bindings.append(dict(old, key="space"))
    with pytest.raises(Trouble, match="another program"):
        k.bind("talk", "ctrl+alt+space")
    assert len(calls) == 2


@pytest.mark.parametrize("lua", (False, True))
def test_hyprkeys_release_failure_rolls_back(monkeypatch, lua):
    monkeypatch.setattr(h, "_out", lambda args: "[]")
    k = h.HyprKeys(lambda *args: None)
    k.sock, k.lua = object(), lua
    calls = []
    monkeypatch.setattr(k, "_say", lambda *args: calls.append(args) or len(calls) != 2)
    with pytest.raises(Trouble, match="release"):
        k.bind("talk", "ctrl+alt+l")
    assert not k.bound and len(calls) == 3
    assert calls[-1] == (("eval", 'hl.unbind("CTRL + ALT + l")') if lua else ("keyword", "unbind", "CTRL ALT, l"))


def test_lines_for_a_config_file(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "_out", lambda args: "[]")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert h.lines("sway", "ctrl+alt+l", "terppilot") == ["bindsym Ctrl+Mod1+l exec terppilot talk"]
    assert h.lines("i3", "ctrl+alt+space", "terppilot") == ["bindsym Ctrl+Mod1+space exec --no-startup-id terppilot talk"]
    assert h.lines("hyprland", "super+alt+space", "terppilot") == ["bind = SUPER ALT, space, exec, terppilot talk"]
    assert "hyprland.conf" in h.advice("hyprland")
    assert "Custom Shortcuts" in h.advice("gnome")
    hypr = tmp_path / "hypr"
    hypr.mkdir()
    (hypr / "hyprland.lua").write_text("")
    assert h.lines("hyprland", "super+alt+space", "terppilot") == ['hl.bind("SUPER + ALT + space", hl.dsp.exec_cmd("terppilot talk"), { description = "TerpPilot Talk" })']
    assert str(hypr / "hyprland.lua") in h.advice("hyprland")
    (hypr / "bindings.lua").write_text("")
    (hypr / "hyprland.conf").write_text("")             # left over after migration
    assert str(hypr / "bindings.lua") in h.advice("hyprland")


def test_login_hint_hyprland(tmp_path, monkeypatch):
    from terp import login
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("SWAYSOCK", raising=False)
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "sig")
    assert "hyprland.conf: exec-once = terppilot --quiet" in login.hint()
    hypr = tmp_path / "hypr"
    hypr.mkdir()
    (hypr / "hyprland.lua").write_text("")
    once = 'hl.on("hyprland.start", function() hl.exec_cmd("terppilot --quiet") end)'
    assert str(hypr / "hyprland.lua") + ": " + once in login.hint()
    (hypr / "autostart.lua").write_text("")
    assert str(hypr / "autostart.lua") + ": " + once in login.hint()


# ---- real desktops ----

@pytest.mark.skipif(not shutil.which("Xvfb"), reason="needs Xvfb")
def test_x11(tmp_path, monkeypatch):
    xtest = pytest.importorskip("Xlib.ext.xtest")
    from Xlib import X, display
    r, w = os.pipe()
    p = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "640x480x24", "-nolisten", "tcp"], pass_fds=(w,), stderr=subprocess.DEVNULL)
    try:
        monkeypatch.setenv("DISPLAY", ":" + os.read(r, 20).decode().strip())
        monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
        got = []
        k = h.Hotkeys(lambda: got.append("down"), lambda: got.append("up"), lambda: got.append("escape"), taken=lambda: {})
        assert k.use() == "ctrl+alt+l" and k.name == "XKeys", k.why
        d = display.Display()

        def press(*names):
            codes = [d.keysym_to_keycode(n) for n in names]
            for c in codes:
                xtest.fake_input(d, X.KeyPress, c)
            for c in reversed(codes):
                xtest.fake_input(d, X.KeyRelease, c)
            d.sync()
            time.sleep(.15)
        press(0xffe3, 0xffe9, ord("l"))
        assert got == ["down", "up"]
        press(0xff1b), press(0xff1b)
        assert got.count("escape") == 2
        assert k.use("f9") == "f9"
        got.clear()
        press(0xffe3, 0xffe9, ord("l"))
        assert got == []
        press(0xffc6)
        assert got == ["down", "up"]
        other = h.Hotkeys(lambda: None, lambda: None, taken=lambda: {})
        assert other.use("f9") == "ctrl+alt+l" and "taken by another program" in other.note
        other.close(), k.close(), d.close()
    finally:
        p.terminate()
        p.wait(5)


@pytest.mark.skipif(not (shutil.which("sway") and shutil.which("wtype")), reason="needs sway and wtype")
def test_sway(tmp_path, monkeypatch):
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    (tmp_path / "config").write_text("bindsym Ctrl+Mod1+l exec swaylock\n")
    env = dict(os.environ, XDG_RUNTIME_DIR=str(run), WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1")
    env.pop("WAYLAND_DISPLAY", None), env.pop("DISPLAY", None)
    p = subprocess.Popen(["sway", "-c", str(tmp_path / "config"), "--unsupported-gpu"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            socks, ways = list(run.glob("sway-ipc.*.sock")), [f for f in run.glob("wayland-*") if f.suffix != ".lock"]
            if socks and ways:
                break
            time.sleep(.1)
        else:
            pytest.skip("sway does not start here")
        for n, v in dict(XDG_RUNTIME_DIR=str(run), SWAYSOCK=str(socks[0]), WAYLAND_DISPLAY=ways[0].name).items():
            monkeypatch.setenv(n, v)
        got = []
        k = h.Hotkeys(lambda: got.append("down"), lambda: got.append("up"))
        assert k.use() == "ctrl+alt+space" and k.name == "SwayKeys" and "locks the screen" in k.note, (k.note, k.why)
        time.sleep(.3)
        subprocess.run(["wtype", "-M", "ctrl", "-M", "alt", "-P", "space", "-s", "300", "-p", "space", "-m", "alt", "-m", "ctrl"], timeout=10, check=True)
        time.sleep(.4)
        assert got == ["down", "up"]
        k.close()
        got.clear()
        subprocess.run(["wtype", "-M", "ctrl", "-M", "alt", "-k", "space", "-m", "alt", "-m", "ctrl"], timeout=10, check=True)
        time.sleep(.3)
        assert got == []
    finally:
        p.terminate()
        p.wait(5)
