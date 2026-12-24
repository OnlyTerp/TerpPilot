"""Cua Driver changes its commands now and then. Version 0.86 dropped four that TerpPilot used: the right click, the double click, shortcuts and hiding its own cursor. Here a stand-in answers as the old one and as the new one do. No window, no real driver.

    python lab/driver_test.py
"""
import json, subprocess, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
OLD = {"click", "right_click", "double_click", "press_key", "hotkey", "set_agent_cursor_enabled", "list_windows"}
KINDS = dict(old=OLD, new=OLD - {"right_click", "double_click", "hotkey", "set_agent_cursor_enabled"} | {"set_agent_cursor"}, error=OLD - {"right_click", "hotkey"})
KINDS["busy"] = KINDS["old"]


def stand(kind, book):
    """The other end of the pipe: writes down what was really done."""
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m: continue
        r = dict(jsonrpc="2.0", id=m["id"])
        if m["method"] != "tools/call": r["result"] = dict(serverInfo=dict(name="cua-driver", version="0"))
        else:
            name, a = m["params"]["name"], m["params"]["arguments"]
            if a.get("key") == "end": sys.exit()
            if name not in KINDS[kind]:
                if kind == "error": r["error"] = dict(code=-32602, message=f"Unknown tool: {name}")
                else: r["result"] = dict(isError=True, content=[dict(type="text", text=f"Permission denied: tool '{name}' has no reviewed risk classification")])
            else:
                with open(book, "a", encoding="utf-8") as f: f.write(json.dumps([name, {k: v for k, v in a.items() if k != "session"}]) + "\n")
                r["result"] = dict(isError=True, content=[dict(type="text", text="background_unavailable")]) if kind == "busy" else dict(content=[dict(type="text", text="ok")])
        print(json.dumps(r), flush=True)


if sys.argv[1:2] == ["stand"]: stand(*sys.argv[2:4]); sys.exit()
import tempfile, time
import hands
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}")


real, book = subprocess.Popen, Path(tempfile.mkdtemp()) / "done.txt"; now = ["old"]
class Sub:
    PIPE, DEVNULL = subprocess.PIPE, subprocess.DEVNULL
    Popen = staticmethod(lambda args, **k: real([sys.executable, __file__, "stand", now[0], str(book)], **k))
hands.subprocess = Sub


def run(kind, *calls):
    """What reached the driver, and what came back."""
    book.write_text("", "utf-8"); now[0] = kind; h = hands.Hands("driver-test"); back = []
    try:
        for tool, a in calls: back.append(h.call(tool, **a))
    finally: h.close()
    return [json.loads(x) for x in book.read_text("utf-8").splitlines()], back


at = dict(pid=1, window_id=0)
all_ = [("set_agent_cursor_enabled", dict(enabled=False)), ("right_click", dict(at, element_token="s1:2")), ("double_click", dict(at, x=3, y=4)), ("hotkey", dict(at, keys=["ctrl", "shift", "t"], delivery_mode="foreground")), ("press_key", dict(at, key="return")), ("right_click", dict(at, element_token="s1:9"))]
did, back = run("old", *all_); check("a driver that has them gets them as before", did == [[t, a] for t, a in all_] and all(b["ok"] for b in back), did)
want = [["set_agent_cursor", dict(enabled=False)], ["click", dict(at, element_token="s1:2", button="right")], ["click", dict(at, x=3, y=4, count=2)], ["press_key", dict(at, key="t", modifiers=["ctrl", "shift"], delivery_mode="foreground")], ["press_key", dict(at, key="return")], ["click", dict(at, element_token="s1:9", button="right")]]
did, back = run("new", *all_); check("one that dropped them gets the same things said its own way, each once", did == want and all(b["ok"] for b in back), did)
did, back = run("error", *all_[1:4]); check("also when it says so with an error", did == [want[1], ["double_click", all_[2][1]], want[3]] and all(b["ok"] for b in back), did)
did, back = run("busy", all_[1], all_[3]); check("any other no is passed on, and nothing is done a second time", len(did) == 2 and not any(b["ok"] for b in back) and back[0]["text"] == "background_unavailable", (did, back))
def later():
    """The driver is renewed while TerpPilot runs: the old one ends, a new one takes its place."""
    book.write_text("", "utf-8"); now[0] = "old"; h = hands.Hands("driver-test")
    try:
        h.call("set_agent_cursor_enabled", enabled=False); now[0] = "new"; gone = h.call("press_key", **at, key="end"); time.sleep(.2); r = h.call("right_click", **at, element_token="s1:2")
        return [json.loads(x) for x in book.read_text("utf-8").splitlines()], gone, r
    finally: h.close()
did, gone, r = later(); check("renewed while TerpPilot runs: its cursor stays hidden and the right click works", did == [["set_agent_cursor_enabled", dict(enabled=False)], ["set_agent_cursor", dict(enabled=False)], want[1]] and not gone["ok"] and r["ok"], (did, gone, r))
print("all good" if all(good) else f"{good.count(False)} WRONG"); sys.exit(not all(good))
