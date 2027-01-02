"""A model call that hangs or dies must cost seconds, not the episode (ClaudeStreamSession in src/live_reflex.py)."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex as lr

# Plays the CLI: answers each question with what it was asked, after hanging, dying or starting slowly as told.
CLI = """
import json, sys, time
how = sys.argv[1]
for line in sys.stdin:
    q = json.loads(line)["message"]["content"][0]["text"]
    if how == "dies": sys.exit(1)
    if how == "hangs": time.sleep(60)
    print(json.dumps({"type": "system", "subtype": "init"}), flush=True)
    for w in (how + ":", q):
        print(json.dumps({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": w}}}), flush=True)
        if how == "slow_talker": time.sleep(1.2)
    print(json.dumps({"type": "result", "result": how + ":" + q, "total_cost_usd": 0.01, "usage": {"input_tokens": 100, "output_tokens": 5}}), flush=True)
"""


def _session(*kinds: str) -> lr.ClaudeStreamSession:
    order = iter(kinds)

    class Session(lr.ClaudeStreamSession):
        def _spawn(self) -> subprocess.Popen[str]:
            return subprocess.Popen([sys.executable, "-c", CLI, next(order)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)

    return Session(model="anthropic/claude-opus-5.6", system_prompt="", shared_stats=lr.ModelClient())


def _asked(s: lr.ClaudeStreamSession, q: str, **kw: float) -> tuple[str, str, float]:
    heard: list[str] = []
    t = time.monotonic()
    out = s.ask(q, on_delta=heard.append, **kw)  # type: ignore[arg-type]
    return out, "".join(heard), time.monotonic() - t


def main() -> None:
    lr.HEDGE_S = 0.6
    s = _session("fine")
    assert _asked(s, "one")[:2] == ("fine:one", "fine:one")
    assert _asked(s, "two")[0] == "fine:two", "a process that heard it all must not be told again"
    assert s.shared_stats is not None and s.shared_stats.total_input_tokens == 200
    s.close()

    s = _session("hangs", "fine")
    out, heard, took = _asked(s, "one")
    assert out == heard == "fine:one" and took < 5, (out, heard, took)
    assert s.shared_stats is not None and s.shared_stats.total_input_tokens == 200, "the silent call was sent the question too"
    assert _asked(s, "two")[0] == "fine:two"
    s.close()

    s = _session("dies", "fine")
    assert _asked(s, "one")[2] < 5
    s.close()

    s = _session("fine", "fine")
    s.ask("my name is Ada")
    lr._end_process(s._proc)  # type: ignore[arg-type]
    out = s.ask("what is my name?")
    assert "my name is Ada" in out and out.endswith("what is my name?"), "the new process does not know what was said"
    s.close()

    s = _session("slow_talker")  # has started to speak: no second call, however long it takes
    assert _asked(s, "one")[0] == "slow_talker:one"
    s.close()

    s = _session("hangs", "hangs")
    t = time.monotonic()
    try:
        s.ask("one", timeout=2.0)
        raise AssertionError("two hanging calls gave an answer")
    except TimeoutError:
        assert time.monotonic() - t < 4
    s.close()
    print("ALL SECOND ASK TESTS PASSED")


if __name__ == "__main__":
    main()
