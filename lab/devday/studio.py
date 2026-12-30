"""Roblox Studio with one place open: its window, and "Studio as MCP server" with the tools that Roblox describes (create.roblox.com/docs/studio/mcp). The place itself lives in studio.luau."""
import json, os, re, socket, subprocess, threading, time
from pathlib import Path
import windows
from devday import little
from devday.little import App, Node as N

HERE = Path(__file__).resolve().parent
TOOLS = {"list_roblox_studios": {}, "get_studio_state": {}, "get_console_output": {}, "start_stop_play": {"is_start": "boolean"}, "execute_luau": {"datamodel_type": "string", "code": "string"}}
part = lambda name, at, size, color, **k: dict(ClassName="Part", Name=name, parent="Workspace", Position=at, Size=size, Color=color, Anchored=True, **k)


def place(w):
    """The place of this person's game: a lobby, some parts, and the scripts of his project."""
    x = next(x for x in w.person["projects"] if x["kind"] == "roblox"); src = w.home / "projects" / x["folder"] / "src"; read = lambda f: (src / f).read_text("utf-8")
    return dict(title=x["title"], instances=[part("Baseplate", [0, -8, 0], [512, 16, 512], [91, 93, 105]), part("LobbyFloor", [0, 1, 0], [60, 1, 60], [120, 160, 200]), part("LobbyDoor", [0, 6, 30], [8, 10, 1], [140, 90, 50]), part("LavaFloor", [100, .5, 0], [80, 1, 80], [255, 89, 40]), part("ShopStand", [-20, 3, 10], [6, 4, 3], [60, 170, 90]), part("Bridge", [55, 4, 0], [30, 1, 6], [150, 150, 150]),
                                             dict(ClassName="SpawnLocation", Name="LobbySpawn", parent="Workspace", Position=[0, 2, -10], Size=[12, 1, 12], Anchored=True), dict(ClassName="PointLight", Name="LavaGlow", parent="Workspace/LavaFloor", Brightness=2, Range=20),
                                             dict(ClassName="ModuleScript", Name="Config", parent="ReplicatedStorage", Source=read("shared/Config.luau")), dict(ClassName="Script", Name="RoundManager", parent="ServerScriptService", Source=read("server/RoundManager.server.luau")), dict(ClassName="Script", Name="Shop", parent="ServerScriptService", Source=read("server/Shop.server.luau"))])


class Lune:
    def __init__(s): s.p = windows.subprocess.Popen.__mro__[1]([os.environ["DEVDAY_LUNE"], "run", str(HERE / "studio.luau")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open("/tmp/studio.log", "w")); s.lock = threading.Lock()
    def ask(s, do, **q):
        with s.lock:
            s.p.stdin.write((json.dumps(dict(q, do_=do)) + "\n").encode()); s.p.stdin.flush(); r = json.loads(s.p.stdout.readline())
        if not r["ok"]: raise ValueError(r["text"])
        return r["text"]


class Studio(App):
    exe, cls, name = "RobloxStudioBeta.exe", "Qt662QWindowIcon", "studio"
    def __init__(s, desk, world): super().__init__(desk); s.world, s.playing, s.output, s.past = world, False, "", []; s.begin()
    def begin(s):
        s.lune = s.world.real["studio"].lune if "studio" in s.world.real else Lune(); s.lune.ask("begin", place=place(s.world)); s.world.real["studio"] = s
        for q in s.past: s.lune.ask("hand", **q)          # a place that is put back is made again by the same hands
    title_ = property(lambda s: next(x["title"] for x in s.world.person["projects"] if x["kind"] == "roblox"))
    def say_title(s): return f"{s.title_} - Roblox Studio"
    def state(s): d = json.loads(s.lune.ask("state")); d["parts"] = d["parts"] or {}; d["selected"] = d["selected"] or []; d.pop("undo", None); return dict(d, playing=s.playing, output=s.output)
    def hand(s, q):
        if q["act"] in ("play", "stop"): s.play(q["act"] == "play"); return
        s.lune.ask("hand", **q); s.past.append(q); s.moved()
    def play(s, on):
        s.playing = on
        if on: s.output = "ServerScriptService.RoundManager:20: attempt to index nil with 'Coins'\nStack Begin\nScript 'ServerScriptService.RoundManager', Line 20\nStack End"
        s.moved()
    def keep(s): return None
    def after_restore(s, more): s.pid = s.desk.program(s.exe); s.begin()

    def frame(s): yield N("ToolBar", "Home", kids=[N("Button", x, do=d) for x, d in (("Select", lambda: None), ("Move", lambda: None), ("Scale", lambda: None), ("Rotate", lambda: None), ("Part", lambda: s.hand(dict(act="add", kind="Part"))), ("Play", lambda: s.play(True)), ("Stop", lambda: s.play(False)), ("Publish", lambda: s.world.state["recorded"].append("publish")))])
    def body(s):
        d = s.state(); names = d["parts"]
        yield N("Tree", "Explorer", kids=[N("TreeItem", n, chosen=n in d["selected"], key=f"tree:{n}", do=lambda n=n: s.lune.ask("hand", act="select", part=re.sub(r" \d+$", "", n))) for n in names])
        for n in d["selected"][:1]:
            def put(k, was): return lambda v: s.hand(dict(act="set", part=n, property=k, to=(v.strip().lower() == "true") if isinstance(was, bool) else float(v) if isinstance(was, (int, float)) else [float(x) for x in re.findall(r"-?[\d.]+", v)] if isinstance(was, list) else v))
            yield N("Group", f"Properties - {names[n]['ClassName']} \"{n}\"", kids=[N("Edit", "Name", n, put=lambda v: s.hand(dict(act="rename", part=n, to=v)), key="prop:Name"), *(N("Edit", k, ", ".join(map(str, v)) if isinstance(v, list) else v, put=put(k, v), key=f"prop:{k}") for k, v in names[n].items() if k not in ("ClassName", "parent", "Source"))])
        if d.get("open"): o = d["open"]; yield N("Edit", f"{o} script", names.get(o, {}).get("Source", ""), put=lambda v: s.hand(dict(act="source", script=o, old=names[o]["Source"], new=v)), key="script", lines=True, high=360)
        yield N("Group", "Output", kids=[N("Text", x) for x in s.output.splitlines()])
    def combo(s, combo):
        do = {"f5": lambda: s.play(True), "shift+f5": lambda: s.play(False), "ctrl+z": lambda: (s.lune.ask("hand", act="undo"), s.past and s.past.pop()), "alt+p": lambda: s.world.state["recorded"].append("publish"), "alt+f4": s.close}.get(combo); return do() if do else False
    def close(s): s.world.real.pop("studio", None); s.lune.p.kill(); s.desk.shut(s)
    def __getstate__(s): return {}


def server(w, at):
    """Studio's own MCP server, on a socket: a small program at the place of mcp.bat passes the lines on."""
    def tool(name, a):
        st = w.real.get("studio")
        if name == "list_roblox_studios": return json.dumps([dict(id="studio-1", name=f"{st.title_} (placeId 0)")] if st else [])
        if not st: raise ValueError("Studio is not running")
        if name == "get_studio_state": return json.dumps(dict(playState="Playing" if st.playing else "Edit", availableDataModels=["Client", "Server", "Edit"] if st.playing else ["Edit"]))
        if name == "start_stop_play": st.play(a["is_start"]); return "Requested"
        if name == "get_console_output": return st.output
        if name == "execute_luau": r = st.lune.ask("luau", code=a["code"]); st.moved(); return r
        raise ValueError(f"Unknown tool: {name}")
    listed = [dict(name=n, description=n.replace("_", " "), inputSchema=dict(type="object", properties={k: dict(type=v) for k, v in {**a, **({} if n == "list_roblox_studios" else {"studio_id": "string"})}.items()}, required=[*a, *([] if n == "list_roblox_studios" else ["studio_id"])])) for n, a in TOOLS.items()]
    def one(c_):
        with c_, c_.makefile("rwb", 0) as f:
            for line in f:
                m = json.loads(line)
                if "id" not in m: continue
                p = m.get("params") or {}
                if m["method"] == "initialize": r = dict(protocolVersion=p.get("protocolVersion", "2025-11-25"), serverInfo=dict(name="Roblox Studio", version="1"), capabilities=dict(tools={}))
                elif m["method"] == "tools/list": r = dict(tools=listed)
                elif m["method"] == "tools/call":
                    try: r = dict(content=[dict(type="text", text=tool(p["name"], p.get("arguments") or {}))])
                    except Exception as e: r = dict(content=[dict(type="text", text=str(e))], isError=True)
                else: r = {}
                f.write(json.dumps(dict(jsonrpc="2.0", id=m["id"], result=r)).encode() + b"\n")
    s = socket.socket(socket.AF_UNIX); s.bind(str(at)); s.listen(8)
    def serve():
        while True: threading.Thread(target=one, args=(s.accept()[0],), daemon=True).start()
    threading.Thread(target=serve, daemon=True).start()
