"""What he sees around his work: the Electron windows (capsule, panel, drawing)."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_DEFAULT_ELECTRON = (
    HERE / "shell/node_modules/electron/dist/electron.exe"
    if sys.platform == "win32"
    else HERE / "shell/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"
)
ELECTRON = Path(os.environ.get("TERPPILOT_ELECTRON") or _DEFAULT_ELECTRON)


def shell(port, key, data, *extra):
    """The windows. The key never goes on the command line (stdin on Windows, 0600 one-shot file on macOS)."""
    if not ELECTRON.is_file() or not (HERE / "shell/main.js").is_file():
        return None
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}
    if sys.platform == "darwin":
        # Launch through LaunchServices (`open -n -W -a Electron.app`) so macOS TCC attributes
        # microphone access to Electron.app instead of the spawning terminal/agent host.
        app_bundle = ELECTRON.parents[2]
        if app_bundle.suffix == ".app" and app_bundle.is_dir():
            fd, key_path = tempfile.mkstemp(prefix="terppilot-k-", suffix=".tmp")
            os.chmod(key_path, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(key + "\n")
            return subprocess.Popen(
                ["open", "-n", "-g", "-W", "-a", str(app_bundle), "--args",
                 str(HERE / "shell"), f"--port={port}", f"--key-file={key_path}", f"--data={data}", *extra],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
            )
    popen_extra = dict(creationflags=0x08000000) if sys.platform == "win32" else {}
    p = subprocess.Popen([str(ELECTRON), str(HERE / "shell"), f"--port={port}", "--key-stdin", f"--data={data}", *extra],
                         stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, **popen_extra)
    p.stdin.write(key.encode() + b"\n")
    p.stdin.flush()
    return p
