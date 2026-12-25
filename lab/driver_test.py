"""Cua Driver changes its commands now and then. Version 0.86 dropped four that TerpPilot used: the right click, the double click, shortcuts and hiding its own cursor. Here a stand-in answers as the old one and as the new one do. No window, no real driver.

    python lab/driver_test.py
"""
import json, subprocess, sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
OLD = {"click", "right_click", "double_click", "press_key", "hotkey", "set_agent_cursor_enabled", "list_windows"}
KINDS = dict(old=OLD, new=OLD - {"right_click", "double_click", "hotkey", "set_agent_cursor_enabled"} | {"set_agent_cursor"}, error=OLD - {"right_click", "hotkey"})
KINDS["busy"] = KINDS["half"] = KINDS["old"]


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
        if kind == "half" and m["method"] == "tools/call": print(json.dumps(r)[:-9], end="", flush=True); sys.exit()
        print(json.dumps(r), flush=True)


if sys.argv[1:2] == ["stand"]: stand(*sys.argv[2:4]); sys.exit()
import tempfile, threading, time, types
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
def missing():
    """He said no to it at setup, or security software took it away. Then it comes."""
    was, hands.subprocess = hands.subprocess, subprocess; h = None; why = []; exe = Path(tempfile.mkdtemp()) / "cua-driver.exe"
    import desktop; t = time.perf_counter()          # loading that part takes seconds on a slow PC, and is not the waiting meant here
    try:
        h = hands.Ready("driver-test", exe)
        for _ in range(5):
            why.append(h.call("click", **at)["text"])
        seen = desktop.Desktop.windows(types.SimpleNamespace(listed=((), [], 0), hands=h, allowed=lambda pid: True, front=None, counting=threading.Lock(), numbers={})); took = time.perf_counter() - t
        hands.subprocess = was; now[0] = "old"; exe.touch(); h.started = -99; return why, seen, took, h.call("click", **at)["ok"]
    except Exception as e: return repr(e), None, 0, None
    finally: hands.subprocess = was; h and h.close()
why, seen, took, after = missing(); check("without a driver TerpPilot still starts, and a press says what is missing", len(why) == 5 and all("install.cmd -Keep" in x for x in why), why)
check("Windows itself says which windows are open then, nobody waits for it, and once it is installed it is used", isinstance(seen, list) and took < 3 and after is True, (seen, took, after))
def half():
    """It ends in the middle of a long answer."""
    book.write_text("", "utf-8"); now[0] = "half"; h = hands.Hands("driver-test"); now[0] = "old"
    try: return h.call("list_windows")
    except Exception as e: return dict(ok=False, text=repr(e))
    finally: h.close()
r = half(); check("ended in the middle of an answer: a look is asked for again", r["ok"], r)
print("all good" if all(good) else f"{good.count(False)} WRONG"); sys.exit(not all(good))
