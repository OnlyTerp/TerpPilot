"""Codex MCP server discovery must disable all TOML forms of mcp_servers entries."""
import builtins
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.brains import codex


def test_codex_servers_finds_inline_dotted_and_bracket_quoted_entries(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    cfg = tmp_path / "config.toml"

    cfg.write_text(
        "[mcp_servers]\n"
        'inline_srv = { command = "npx" }\n'
        '"spaced inline" = { url = "https://example.invalid/mcp" }\n'
        'sub_dotted.command = "npx"\n'
        '[mcp_servers."name]with]brackets"]\n'
        'command = "npx"\n'
        "[other]\n"
        'ignored = { command = "npx" }\n',
        encoding="utf-8",
    )
    found = codex.servers()
    assert found == ["inline_srv", '"spaced inline"', "sub_dotted", '"name]with]brackets"']
    args = codex.CodexBrain("m", "r").args("codex")
    for name in found:
        assert f"mcp_servers.{name}.enabled=false" in args
    assert "mcp_servers.ignored.enabled=false" not in args

    cfg.write_text(
        'mcp_servers.top_dotted.command = "npx"\n'
        'mcp_servers."top spaced".url = "https://example.invalid/mcp"\n',
        encoding="utf-8",
    )
    assert codex.servers() == ["top_dotted", '"top spaced"']


def test_codex_servers_fallback_without_tomllib(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    cfg = tmp_path / "config.toml"
    cfg.write_text(
        'mcp_servers.top_dotted.command = "npx"\n'
        "[mcp_servers]\n"
        'inline_srv = { command = "npx" }\n'
        '"spaced inline" = { url = "https://example.invalid/mcp" }\n'
        '[mcp_servers."name]with]brackets"]\n'
        'command = "npx"\n'
        "[other]\n"
        'ignored = { command = "npx" }\n',
        encoding="utf-8",
    )

    real_import = builtins.__import__

    def no_tomllib(name, *args, **kwargs):
        if name == "tomllib":
            raise ImportError("simulated Python 3.10")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_tomllib)
    assert codex.servers() == [
        "top_dotted",
        "inline_srv",
        '"spaced inline"',
        '"name]with]brackets"',
    ]
