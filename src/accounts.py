"""The sign-ins this program borrows, Claude Code's and Codex's. They sign people in themselves, in a window of their own and in the browser.

Here they are only asked whether somebody is signed in, and started when he clicks "Sign in". No password, code or key ever passes through here.
"""
import os
import shlex
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import parts

NAMES = dict(claude="Claude", chatgpt="ChatGPT")
PROGRAMS = dict(claude="Claude Code", chatgpt="Codex")
_NO_WINDOW = dict(creationflags=0x08000000) if sys.platform == "win32" else {}


def program(who):
    """The program itself, or None. Claude Code: never claude.cmd on Windows."""
    if who == "claude":
        if sys.platform == "win32":
            npm = Path(os.environ.get("APPDATA", "")) / "npm/node_modules/@anthropic-ai/claude-code/bin/claude.exe"
            return next((str(p) for p in (npm, Path.home() / ".local/bin/claude.exe", Path(shutil.which("claude.exe") or "-")) if p.is_file()), None)
        return next(
            (str(p) for p in (
                Path(shutil.which("claude") or "-"),
                Path.home() / ".local/bin/claude",
                Path("/opt/homebrew/bin/claude"),
                Path("/usr/local/bin/claude"),
            ) if p.is_file()),
            None,
        )
    return shutil.which("codex.exe") or shutil.which("codex")


def state(who):
    """in, out, key (Codex with an API key, which would be billed), missing, or unknown when the program itself does not say."""
    exe = program(who)
    if not exe:
        return "missing"
    try:
        r = subprocess.run([exe, *(("auth", "status") if who == "claude" else ("login", "status"))], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=20, **_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    if who == "claude":
        return "in" if r.returncode == 0 else "out"
    said = (r.stdout + r.stderr).lower()
    return "in" if "chatgpt" in said else "out" if "not logged in" in said else "key" if "api key" in said else "unknown"


def used(s=None):
    s = s or parts.now()
    out = [s[role]["use"] for role in ("brain", "thinker") if s[role]["use"] in NAMES]
    return sorted(set(out + (["chatgpt"] if s["voice"]["use"] == "chatgpt" else [])))


def wanting():
    """[(who, state)] for every sign-in that is needed and not there. Both are asked at once: about a third of a second."""
    found = {}
    threads = [threading.Thread(target=lambda w=w: found.update({w: state(w)}), daemon=True) for w in used()]
    [t.start() for t in threads]
    [t.join(25) for t in threads]
    return [(w, found[w]) for w in sorted(found) if found[w] not in ("in", "unknown")]


def words(who, how):
    """(what the bar says, the line under it, is there something to click)."""
    if how == "missing":
        return f"{PROGRAMS[who]} is missing", "Run install again, then start me", False
    if how == "key":
        return f"Sign in with {NAMES[who]}", "Codex has an API key now, which costs per use", True
    return f"Sign in to {NAMES[who]}", "Once, in its own window. Then I start", True


def login(who):
    return [program(who), *(("auth", "login") if who == "claude" else ("login",))]


def start(who):
    """Its own sign-in, in a window he can see. It opens his browser."""
    if not program(who):
        return False
    if sys.platform == "win32":
        subprocess.Popen(login(who), cwd=Path.home(), creationflags=0x10)
    else:
        cmd = " ".join(shlex.quote(str(x)) for x in login(who))
        subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{cmd}"', "-e", 'tell application "Terminal" to activate'])
    return True


if __name__ == "__main__":              # for the installer: accounts.py claude [--sign-in]
    if "--sign-in" in sys.argv and program(sys.argv[1]):
        subprocess.run(login(sys.argv[1]))
    print(state(sys.argv[1]))
