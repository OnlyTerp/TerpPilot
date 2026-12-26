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


HELPER = r'''
import json, os, sys
n = int(open(sys.argv[1]).read() or 0) if os.path.exists(sys.argv[1]) else 0
open(sys.argv[1], "w").write(str(n + 1)); ready = False
for line in sys.stdin:
    m = json.loads(line)
    if m["method"] == "initialized": ready = True
    elif m["method"] == "initialize":
        if n: print(json.dumps(dict(id=m["id"], result={})), flush=True)
        else: print(json.dumps(dict(id=m["id"], error=dict(message="busy with an update"))), flush=True)
    else: print(json.dumps(dict(id=m["id"], result=dict(data=[])) if ready else dict(id=m["id"], error=dict(message="Not initialized"))), flush=True)
'''


def helper():
    """Codex's helper that did not get ready the first time, as on a busy PC."""
    (HOME / "helper.py").write_text(HELPER, "utf-8"); ad, said = codex.CodexAdapter([sys.executable, str(HOME / "helper.py"), str(HOME / "count")]), []
    for _ in range(3):
        try: said.append(ad.list())
        except ConnectError as e: said.append(str(e))
    ad.close(); check("the first try fails, the next one starts it anew", "update" in said[0] and said[1:] == [[], []], said)


def codex_status():
    """Codex's index and last-turn summaries, with the ordinary hub and watch. No helper or real threads."""
    import horizon
    from agent_connect.hub import Hub
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    now, calls, turns = int(time.time()), [], {}
    rows = [dict(id=f"thread-{i}", updatedAt=now - i, status=dict(type="active")) for i in range(1, 101)]
    def call(method, params, timeout):
        if method == "thread/list":
            assert params["useStateDbOnly"]
            return dict(data=rows[:params["limit"]])
        calls.append((method, params["threadId"], timeout))
        if method == "thread/read":
            assert not params["includeTurns"]
            return dict(thread=dict(status=dict(type="notLoaded")))
        assert method == "thread/turns/list" and params["itemsView"] == "summary" and params["limit"] == 1
        return turns.get(params["threadId"], dict(data=[dict(status="inProgress")]))
    ad = codex.CodexAdapter()
    ad._server = lambda: Fake(call=call)
    hub = Hub({"codex": ad})
    try:
        part = Fake(fresh=0, known=[], look=lambda wait: hub.list(limit=80, wait=wait))
        session = Fake(host=Fake(addons={"agents": part}), terppilot=Fake(steps=[], written=[]))
        watch = horizon.Watch(1, "Watch my sessions until I tell you to stop", "sessions", session)
        check("80 explicitly active threads need no individual reads", len(watch.last["codex"]) == 80
              and all(r[1] == "working" for r in watch.last["codex"]) and not calls)
        rows[12]["status"]["type"] = rows[79]["status"]["type"] = "notLoaded"
        check("the desktop's 13th and 80th turns are still working", watch.seen(session) == watch.last and len(calls) == 2)
        for partial in ({}, dict(data=[]), dict(data=[{}])):
            turns["thread-13"] = partial
            try:
                watch.seen(session)
            except ConnectionError:
                continue
            check("a partial reply cannot replace the busy observation", False, partial)
        turns["thread-13"] = dict(data=[dict(status="completed")])
        got = watch.seen(session)
        check("the 13th thread finishing after partial reads produces one watch alert", watch.notice(got) == "One session finished.")
        watch.last = got
        check("the same finish is not announced twice", not watch.notice(watch.seen(session)))
    finally:
        hub.close()

    calls.clear()
    for row in rows:
        row["status"]["type"] = "notLoaded"
    check("one summary per desktop thread, through the resolve limit", len(ad.list(100)) == 100 and len(calls) == 100)
    calls.clear()
    clock = Fake(time=time.time, monotonic=lambda: len(calls) * .6)
    with patch.object(codex, "time", clock):
        try:
            ad.list(80)
        except ConnectError:
            check("slow summary reads share a single budget", len(calls) == 3 and
                  all(0 < call[2] <= 1.5 - i * .6 for i, call in enumerate(calls)), calls)
        else:
            check("a timed-out scan is not a successful list", False)

    # Only unchanged, verified completions may be skipped when a scan resumes.
    turns.update({r["id"]: dict(data=[dict(status="completed")]) for r in rows[:5]})
    marks = {r["id"]: 1 for r in rows[:5]}
    calls.clear()
    with patch.object(ad, "_stamp", lambda r: marks[r["id"]]), patch.object(codex, "time", clock):
        try:
            ad.list(5)
        except ConnectError:
            pass
        else:
            check("partial completions are not published", False)
        calls.clear()
        got = ad.list(5)
        check("a slow check can resume without rereading unchanged finished turns",
              len(got) == 5 and [c[1] for c in calls] == ["thread-4", "thread-5"], calls)
        calls.clear()
        marks["thread-2"] += 1
        del turns["thread-2"]
        check("a changed rollout invalidates a completion even in the same second",
              ad.list(5)[1]["state"] == "working" and len(calls) == 1, calls)


if __name__ == "__main__":
    chat(); helper(); codex_status()
    print("\nWRONG: " + "; ".join(bad) if bad else "\nall right"); sys.exit(bool(bad))
