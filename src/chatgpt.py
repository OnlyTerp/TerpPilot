"""The owner's ChatGPT sign-in, as Codex keeps it, and Codex's `app-server` started so that it can only talk: no tools, no keys, no bill per call."""
import json
import os
import re
import subprocess
import tempfile
import tomllib
from pathlib import Path

import accounts
import parts

KEYS = ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN")     # never bill per call
OFF = ("plugins", "apps", "shell_tool", "unified_exec", "browser_use", "browser_use_external", "computer_use",
       "multi_agent", "in_app_browser")
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
OUT = "ChatGPT is signed out on this PC. Sign in to Codex, then try again."
BILLED = "Codex is signed in with a key, so this would be billed. Sign in with ChatGPT, then try again."


def servers():
    """Names of the tool servers set up in Codex, so each can be switched off for this process only. Notepad and PowerShell may put a mark in front of the file, which Codex skips as well."""
    try:
        return list(tomllib.loads((HOME / "config.toml").read_text("utf-8-sig")).get("mcp_servers", {}))
    except FileNotFoundError:
        return []


def app_server(*extra):
    exe = accounts.program("chatgpt")
    if not exe:
        raise RuntimeError("the codex app is not installed")
    env = {k: v for k, v in os.environ.items() if k.upper() not in KEYS} | parts.way_out("chatgpt.com")
    return subprocess.Popen([exe, "app-server", *sum((["-c", f"mcp_servers.{n}.enabled=false"] for n in servers()), []),
                             *sum((["--disable", f] for f in OFF), []), *extra],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env | parts.way_out("chatgpt.com"),
                            cwd=tempfile.gettempdir(), creationflags=0x08000000)


def checked(rpc):
    """Only a ChatGPT sign-in, and nothing its agent could use. rpc(method, params) asks the running app-server."""
    who = rpc("account/read", {}).get("account") or {}
    if who.get("type") != "chatgpt":
        raise RuntimeError(BILLED if who else OUT)
    left = [s["name"] for s in rpc("mcpServerStatus/list", {}).get("data", []) if s.get("tools")]
    if left:
        raise RuntimeError("Codex still offers tools to its own agent: " + ", ".join(left[:5]))


def hooked(rpc, thread):
    """Does he have programs of his own that Codex runs at some point of an answer? If that cannot be found out: yes. One he has not trusted yet, or that changed since, never runs."""
    try:
        config, found = HOME / "config.toml", rpc("hooks/list", dict(threadId=thread))["data"]
        return any(d.get("errors") or any(h.get("enabled", True) and h.get("trustStatus") not in ("untrusted", "modified") for h in d["hooks"]) for d in found) or config.exists() and "notify" in tomllib.loads(config.read_text("utf-8-sig"))
    except (RuntimeError, LookupError, TypeError, OSError, ValueError):
        return True


def account():
    """Which sign-in this PC has now, or None while there is none to see. Only the account's number is looked at, never a key."""
    return account_of(HOME)


def account_of(home):
    try:
        tokens = json.loads((home / "auth.json").read_text("utf-8"))["tokens"]
        return (tokens["account_id"], tokens.get("login_owner_id")) if tokens.get("account_id") else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def signed_out(e):
    return bool(re.search(r"(?i)\b401\b|unauthori[sz]ed|token_(?:revoked|expired|invalidated)|invalidated oauth|not signed in|signed out|sign in again|could not be refreshed", str(e)))
