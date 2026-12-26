"""Give the generated shortcuts to Hyprland's own Lua validator, without starting a desktop."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import hotkeys  # noqa: E402


def shortcuts() -> str:
    """Only the socket and IPC are replaced. The config uses the app's exact Lua."""
    calls = []

    def record(*args):
        if args[0] != "eval":
            return False
        calls.append(args[1])
        return True

    keys = hotkeys.HyprKeys(lambda *_: None)
    with patch.object(keys, "_listen"), patch.object(keys, "_say", record), patch.object(keys, "_ours", side_effect=(False, True, False, True)):
        for _ in range(2):
            keys.bind("talk", "ctrl+alt+l")
            keys.unbind("talk")
    assert len(calls) == 6 and calls[:3] == calls[3:], calls
    down, up, remove = calls[:3]
    return f"""for i = 1, 2 do
    local down = {down}
    local up = {up}
    assert(down.enabled and up.enabled, "disabled key")
    assert(down.handler == "HL.Dispatcher(event)" and up.handler == down.handler, "event dispatcher")
    assert(down.modmask == 12 and down.key:lower() == "l", "wrong key")
    assert(down.description == "terppilot-talk-down" and up.description == "terppilot-talk-up", "ownership")
    assert(not down.release and up.release and up.transparent, "release flags")
    {remove}
    assert(down.enabled == nil and up.enabled == nil, "shortcut not removed")
end
"""


def verify():
    with tempfile.TemporaryDirectory(prefix="terppilot-hypr-") as name:
        home = Path(name)
        (home / "run").mkdir(mode=0o700)
        (home / ".config").mkdir(mode=0o700)
        env = dict(HOME=name, USER=os.environ.get("USER", "nobody"), PATH="/usr/bin:/bin",
                   XDG_RUNTIME_DIR=str(home / "run"), XDG_CONFIG_HOME=str(home / ".config"))
        cfg = home / "hyprland.lua"
        good = shortcuts()
        for expected, text in [(0, good), (1, good + 'assert(false, "negative control")\n')]:
            cfg.write_text(text, encoding="utf-8")
            result = subprocess.run(["Hyprland", "--verify-config", "--config", str(cfg)], env=env, cwd=home,
                                    stdin=subprocess.DEVNULL, timeout=15, capture_output=True, text=True)
            print(f"Hyprland returned {result.returncode}, expected {expected}")
            if result.returncode != expected:
                raise RuntimeError((result.stdout + result.stderr)[-3000:])


if __name__ == "__main__":
    verify()
