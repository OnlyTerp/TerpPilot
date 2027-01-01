"""The owner's ChatGPT sign-in, as Codex keeps it, and Codex's `app-server` started so that it can only talk: no tools, no keys, no bill per call."""
import json
import os
import re
import subprocess
import tempfile
import tomllib
from pathlib import Path

import accounts
import line
import parts

KEYS = ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN")     # never bill per call
OFF = ("plugins", "apps", "shell_tool", "unified_exec", "browser_use", "browser_use_external", "computer_use",
       "multi_agent", "in_app_browser")
PLANNER_OFF = ("memories", "skill_search", "skill_mcp_dependency_install", "view_image", "image_generation", "sleep_tool", "goals")
HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
OUT = "ChatGPT is signed out on this PC. Sign in to Codex, then try again."
BILLED = "Codex is signed in with a key, so this would be billed. Sign in with ChatGPT, then try again."


def servers():
    """Names of the tool servers set up in Codex, so each can be switched off for this process only. Notepad and PowerShell may put a mark in front of the file, which Codex skips as well."""
    try:
        return list(tomllib.loads((HOME / "config.toml").read_text("utf-8-sig")).get("mcp_servers", {}))
    except FileNotFoundError:
        return []


ISOLATION = "I couldn't verify that Codex tools are off. I stopped without retrying. Check your Codex setup or choose another brain."


def without(features):
    # --disable rejects a feature unknown to this version. Its equivalent
    # config override is ignored when that feature is not installed.
    return [arg for name in features for arg in ("-c", f"features.{name}=false")]


def planner_overrides(exe, env, cwd):
    """An empty table merges with inherited MCP entries. Ask Codex which entries survive in this exact launch folder."""
    # TerpPilot supplies its own steps and abilities. Keep Codex's environment
    # context: it supplies the time zone, not just the time on the PC.
    common = ["-c", "mcp_servers={}", *without(OFF + PLANNER_OFF),
              "-c", "project_doc_max_bytes=0", "-c", "skills.include_instructions=false",
              "-c", "include_apps_instructions=false",
              "-c", "include_collaboration_mode_instructions=false", "-c", "tools.update_plan.enabled=false",
              "-c", "tools.experimental_request_user_input.enabled=false"]

    def inventory():
        # Never show, log or persist the response. Transport settings can contain private data.
        result = subprocess.run([exe, *flags, "mcp", "list", "--json"], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=0x08000000, timeout=12)
        if result.returncode:
            return None
        rows = json.loads(result.stdout)
        if not isinstance(rows, list):
            raise ValueError
        entries = {}
        for row in rows:
            name = row["name"]
            if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or name in entries:
                raise ValueError
            entries[name] = row
        return entries

    try:
        # Some models offer native agents even with multi_agent off. Older
        # versions reject the new table: negotiate before any server starts,
        # never retry a verification failure or a question.
        flags = [*common, "-c", "features.multi_agent_v2.enabled=false", "-c", "features.multi_agent_v2.disable_native_tools=true"]
        entries = inventory()
        if entries is None:
            flags = [*common, "-c", "features.multi_agent_v2=false"]
            entries = inventory()
            if entries is None:
                raise ValueError
        for name, server in entries.items():
            flags += ["-c", f"mcp_servers.{name}.enabled=false"]
            if server["transport"]["type"] == "stdio":
                # A plugin-only entry needs a transport even when disabled.
                flags += ["-c", f'mcp_servers.{name}.command="__terppilot_disabled_mcp__"']
        if entries:
            verified = inventory()
            if verified is None or verified.keys() != entries.keys() or any(row.get("enabled") is not False for row in verified.values()):
                raise ValueError
        return flags, frozenset(entries)
    except (OSError, subprocess.SubprocessError, LookupError, TypeError, ValueError, RecursionError):
        raise line.NoReplay(ISOLATION) from None


def app_server(*extra, planner=False):
    exe = accounts.program("chatgpt")
    if not exe:
        raise RuntimeError("the codex app is not installed")
    env = {k: v for k, v in os.environ.items() if k.upper() not in KEYS} | parts.way_out("chatgpt.com")
    cwd = tempfile.gettempdir()
    if planner:
        flags, disabled = planner_overrides(exe, env, cwd)
    else:
        flags = without(OFF)
        for name in servers():
            flags += ["-c", f"mcp_servers.{name}.enabled=false"]
    p = subprocess.Popen([exe, "app-server", *flags, *extra],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                         cwd=cwd, creationflags=0x08000000)
    return (p, disabled) if planner else p


def subscription(rpc):
    who = rpc("account/read", {}).get("account") or {}
    if who.get("type") != "chatgpt":
        raise RuntimeError(BILLED if who else OUT)


def checked(rpc):
    """Only a ChatGPT sign-in, and nothing its agent could use. rpc(method, params) asks the running app-server."""
    subscription(rpc)
    left = [s["name"] for s in rpc("mcpServerStatus/list", {}).get("data", []) if s.get("tools")]
    if left:
        raise RuntimeError("Codex still offers tools to its own agent: " + ", ".join(left[:5]))


def check_thread(rpc, thread, disabled):
    """Check the actual thread, including later pages and servers that weren't in config.toml."""
    params, seen = dict(threadId=thread), set()
    try:
        if not isinstance(thread, str) or not thread.strip():
            raise ValueError
        for _ in range(32):
            page = rpc("mcpServerStatus/list", params.copy())
            if not isinstance(page, dict) or not isinstance(page.get("data"), list):
                raise ValueError
            for server in page["data"]:
                if (not isinstance(server, dict) or server.get("name") not in disabled
                        or server.get("enabled", False) is not False or server.get("tools") not in ({}, [])
                        or server.get("resources", []) != [] or server.get("resourceTemplates", []) != []):
                    raise ValueError
            cursor = page.get("nextCursor")
            if cursor is None:
                return
            if not isinstance(cursor, str) or not cursor.strip() or cursor in seen:
                raise ValueError
            seen.add(cursor)
            params["cursor"] = cursor
    except line.NoReplay:
        raise
    except (OSError, RuntimeError, TypeError, ValueError, LookupError):
        pass
    raise line.NoReplay(ISOLATION) from None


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
        data = json.loads((home / "auth.json").read_text("utf-8-sig"))
        tokens = data.get("tokens") if isinstance(data, dict) else None
        if not isinstance(tokens, dict):
            return None
        return (tokens["account_id"], tokens.get("login_owner_id")) if tokens.get("account_id") else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def signed_out(e):
    return bool(re.search(r"(?i)\b401\b|unauthori[sz]ed|token_(?:revoked|expired|invalidated)|invalidated oauth|not signed in|signed out|sign in again|could not be refreshed", str(e)))
