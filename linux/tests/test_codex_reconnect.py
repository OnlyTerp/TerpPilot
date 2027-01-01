"""The connection of Codex breaks for a moment, comes back, and the model thinks for a while before it writes."""
import stat
import sys
import textwrap
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import core                               # noqa: E402
from terp.brains import codex, program              # noqa: E402

CODEX = r'''
import json, sys, time
def say(**o): sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()
for line in sys.stdin:
    o = json.loads(line); m, i = o.get("method"), o.get("id")
    if m == "initialize": say(id=i, result={})
    elif m == "account/read": say(id=i, result=dict(account=dict(type="chatgpt")))
    elif m == "mcpServerStatus/list": say(id=i, result=dict(data=[]))
    elif m == "thread/start": say(id=i, result=dict(thread=dict(id="t1")))
    elif m == "turn/start":
        base = dict(threadId="t1", turnId="n1")
        say(id=i, result=dict(turn=dict(id="n1")))
        note = lambda what, **p: say(method=what, params=dict(p, **base))
        broken = lambda: note("error", error=dict(message="Reconnecting... 1/5"), willRetry=True)
        broken()
        if o["params"]["input"][-1]["text"] == "back":
            note("item/started", item=dict(type="reasoning", id="r1"))
            for n in range(12): note("item/reasoning/summaryTextDelta", delta="."); time.sleep(.1)
            note("item/completed", item=dict(type="agentMessage", text="here", phase="final_answer"))
        else:
            note("item/started", item=dict(type="reasoning", id="r1"))
            while True: broken(); time.sleep(.1)
'''


@pytest.fixture
def brain(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("TERPPILOT_HOME", str(tmp_path / "terp"))
    at = tmp_path / "codex"
    at.write_text(f"#!{sys.executable}\n" + textwrap.dedent(CODEX))
    at.chmod(at.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(program, "find", lambda name: str(at))
    b = codex.CodexBrain("gpt-6.2-sol", "THE RULES")
    b.away = .5
    yield b
    b.close()


def test_it_may_think_after_the_connection_came_back(brain):
    assert brain.ask("back") == "here" and brain.ended


def test_a_connection_that_stays_away_is_still_told(brain):
    with pytest.raises(core.Down, match="online"):
        brain.ask("gone")
