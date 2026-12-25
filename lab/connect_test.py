"""The way to other agents (src/agent_connect), with made-up chats and a made-up helper. No app, no model, no window.

    python lab/connect_test.py
"""
import json, os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from agent_connect.adapters import claude, codex
from agent_connect.core import ConnectError, receipt_for

HOME, bad = Path(tempfile.mkdtemp(prefix="terppilot-connect-")), []
os.environ["CLAUDE_CONFIG_DIR"] = str(HOME)                 # never his own


def check(what, ok, more=""):
    print(("  ok    " if ok else "  WRONG ") + what + ("" if ok or more == "" else f"   {more}"), flush=True); ok or bad.append(what)


def chat():
    """What Claude Code writes down of a session, line by line, the way JavaScript writes JSON."""
    file, reg = HOME / "projects/C--work/s1.jsonl", HOME / "sessions/7.json"; file.parent.mkdir(parents=True); reg.parent.mkdir()
    reg.write_text(json.dumps(dict(sessionId="s1", cwd="C:\\work", status="idle")), "utf-8"); conv = dict(app="claude", id="s1", _pid=7, _regfile=str(reg)); ad = claude.ClaudeAdapter()
    def put(role, text, **more):
        with open(file, "a", encoding="utf-8", newline="\n") as f: f.write(json.dumps(dict(type=role, timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), message=dict(content=[dict(type="text", text=text)]), **more), ensure_ascii=False) + "\n")
    put("user", "hello"); put("assistant", "hi")
    for c in "\u2028\u2029\x85":                            # from a web page or a PDF; JSON may hold them as they are
        r = receipt_for(f"what is the price{ord(c)}"); put("user", r["text"]); put("assistant", f"Ten dollars.{c}Two for eighteen."); a = ad.answer(conv, r)
        check(f"an answer with the line break U+{ord(c):04X} in it is found", a["done"] and "Two for eighteen" in a["text"], a)
    r = receipt_for("test it all", id="m1", size=file.stat().st_size); mine = dict(origin=dict(kind="peer", msg_id="m1", body=r["text"])); put("user", r["text"], **mine)
    check("the message is there", ad.landed(conv, r) == "landed")
    for _ in range(4): put("user", "", toolUseResult="x" * 500_000)          # pictures and long outputs of its tools
    put("assistant", "All 212 passed."); a = ad.answer(conv, r)
    check("an answer after two megabytes of work is found", a["done"] and a["text"] == "All 212 passed.", a)


if __name__ == "__main__":
    chat()
    print("\nWRONG: " + "; ".join(bad) if bad else "\nall right"); sys.exit(bool(bad))
