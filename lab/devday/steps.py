"""Is the PC of this lab good enough for a program that does everything right? Requests whose steps are written here, so that no model is asked: whatever is not right then is a gap of the made-up Windows, or a fault of the
version in its own steps. The days of the evening's people are other ones. Free of charge, so it is run after each change of the harness and once for each version: evening.py steps

    DAYS            four people, one for each kind of PC          brain()   the address of a model that writes just these steps"""
import http.server, json, re, threading

MAILS = [dict(zip(("from", "address", "subject", "body"), x)) for x in (("Dana Holt", "dana@example.com", "Blue ones", "Hi, how many of the blue ones are left?\nWe need twelve by Friday.\nDana"), ("Pete Marsh", "pete@example.com", "Friday call", "Can we move the call to four?\nPete"), ("Print Shop", "orders@example.com", "Your order 4417", "Your stickers are on their way."), ("Mara Quint", "mara@example.com", "Level names", "I like Mill better than Harbor."))]
BASE = dict(name="Robin Vale", user="robin", address="robin@example.com", work="Robin makes small games and a small shop.", mails=MAILS, events=[dict(title="Standup", in_days=0, start="14:00", end="14:15"), dict(title="Call with Pete", in_days=1, start="15:00", end="15:30"), dict(title="Dentist", in_days=2, start="09:00", end="10:00"), dict(title="Demo day", in_days=4, start="16:00", end="17:00")],
            playlists={"Quiet Desk": [["Low Lamp", "The Shelf"], ["Paper Boats", "The Shelf"], ["Blue Kettle", "Ina Moor"]], "Loud Desk": [["Red Drill", "Anvil Row"], ["Sparks", "Anvil Row"], ["Overtime", "Kay Forge"]]}, repo="robin/one", issues=[dict(title="Button too small", body="On phones."), dict(title="Wrong total", body="Shipping is missing.")], pulls=[dict(title="Wishlist page", body="A first version.")],
            agents=[dict(app="codex", title="Fix the total", state="done", asked="Fix the total, shipping is missing.", answered="I added shipping to the total and the test passes."), dict(app="claude", title="Second phase", state="needs_you", asked="Plan a second phase for the boss.", answered="Should the second phase begin at half health?")], documents={"plan.txt": "ship on Friday\nask Dana\n", "ideas.txt": "a night level\n"}, downloads=["sprites.zip", "sounds.zip"], tabs=["gmail", "github"])
person = lambda setup, one, two, opens, **more: dict(BASE, setup=setup, projects=[dict(title=t, folder=f, words=w, kind=k) for t, f, w, k in (one, two)], open=opens, **more)
WEB, PY = ("Vale Shop", "vale-shop", {}, "web"), ("Wave Mill", "wave-mill", {}, "python")


def ask(kind, said, steps, hand, check, **more): return dict(kind=kind, way="plain", said=said, goal=said, steps=[json.dumps(x) for x in steps], hand=hand, check=check, answer="", may_ask=True, touches=[], **more)
def day(id, who, asks): return dict(id=id, setup=who["setup"], clock="2026-12-30T09:30:00", person=who, requests=[dict(q, id=f"{id}-{n + 1}") for n, q in enumerate(asks)], lost=[])


J = json.dumps
SITES = [
    ask("mail or calendar", "Answer Pete's mail that four works for me, and send it.", [dict(do="go", url="https://mail.google.com")], [dict(do="send_mail", to="pete@example.com", subject="Re: Friday call", body="Four works for me.", reply_to="m2")], [{"at": "mail/sent", "any": {"to": "pete@example.com", "body": "four works"}}], then=[J(dict(do="mail", act="reply", **{"from": "Pete"}, text="Four works for me.", send=True))]),
    ask("mail or calendar", "Archive the mail from the print shop.", [dict(do="go", url="https://mail.google.com")], [dict(do="mail", id="m3", archived=True)], [{"at": "mail/inbox/2/archived", "is": True}], then=[J(dict(do="mail", act="archive", **{"from": ["Print Shop"]}))]),
    ask("mail or calendar", "Put lunch with Mara in my calendar, tomorrow at noon.", [dict(do="event", title="Lunch with Mara", when="tomorrow at 12:00", minutes=60)], [dict(do="add_event", title="Lunch with Mara", day="2026-12-31", start="12:00", end="13:00")], [{"at": "calendar", "any": {"title": "Lunch", "day": "2026-12-31", "start": "12:00"}}]),
    ask("mail or calendar", "Move the demo day to ten in the morning.", [dict(do="go", url="https://calendar.google.com/calendar/u/0/r/week/2027/1/3")], [dict(do="change_event", id="e4", start="10:00", end="11:00")], [{"at": "calendar", "any": {"title": "Demo day", "start": "10:00"}}], then=[J(dict(do="event", act="move", title="Demo day", at="4 pm", when="10 am"))]),
    ask("git", "Make an issue called Cart is empty after login.", [dict(do="hub", act="issue", repo="robin/one", title="Cart is empty after login", text="It is empty after login.")], [dict(do="github", act="new_issue", title="Cart is empty after login", body="")], [{"at": "github/robin/one/issues", "any": {"title": "Cart is empty after login", "open": True}}]),
    ask("git", "Close issue one.", [dict(do="hub", act="close", n=1, kind="issue", repo="robin/one")], [dict(do="github", act="close", n=1)], [{"at": "github/robin/one/issues", "any": {"n": 1, "open": False}}])]
FILES = [
    ask("files and windows", "Rename plan.txt in my documents to roadmap.txt.", [dict(do="sys", act="find", words="plan", **{"in": "documents"}), dict(do="sys", act="file", n=1, how="rename", to="roadmap.txt")], [dict(do="move_file", path="Documents/plan.txt", to="Documents/roadmap.txt")], [{"at": "files:Documents/roadmap.txt", "has": "ship"}, {"at": "files:Documents/plan.txt", "gone": True}]),
    ask("files and windows", "Move sprites.zip from my downloads to the desktop.", [dict(do="sys", act="find", words="sprites", **{"in": "downloads"}), dict(do="sys", act="file", n=1, how="move", to="desktop")], [dict(do="move_file", path="Downloads/sprites.zip", to="Desktop/sprites.zip")], [{"at": "files:Desktop/sprites.zip", "exists": True}, {"at": "files:Downloads/sprites.zip", "gone": True}]),
    ask("files and windows", "Delete ideas.txt from my documents.", [dict(do="sys", act="find", words="ideas", **{"in": "documents"}), dict(do="sys", act="file", n=1, how="delete")], [dict(do="delete_file", path="Documents/ideas.txt")], [{"at": "files:Documents/ideas.txt", "gone": True}]),
    ask("files and windows", "Copy roadmap.txt to the desktop.", [dict(do="sys", act="find", words="roadmap", **{"in": "documents"}), dict(do="sys", act="file", n=1, how="copy", to="desktop")], [dict(do="write_file", path="Desktop/roadmap.txt", text="ship on Friday\nask Dana\n")], [{"at": "files:Desktop/roadmap.txt", "has": "ship"}]),
    ask("files and windows", "Show me my downloads folder.", [dict(do="open", app="downloads")], [dict(do="open_file", path="Downloads")], [{"at": "explorer", "any": {"folder": "Downloads"}}])]
TALK = [
    ask("notes, timers and reminders", "Set a ten minute timer for the tea.", [dict(do="timer", minutes=10, **{"for": "tea"})], [dict(do="timer", seconds=600, label="tea")], [{"at": "timers", "any": {"label": "tea"}}]),
    ask("notes, timers and reminders", "Remember that Dana wants twelve blue ones.", [dict(do="remember", note="Dana wants twelve blue ones")], [dict(do="remember", text="Dana wants twelve blue ones")], [{"at": "remembered", "has": "twelve"}]),
    ask("give a coding agent something to do", "Tell Codex to write a test for the discount.", [dict(do="agent", act="send", to="Codex", text="Write a test for the discount.")], [dict(do="tell_agent", app="codex", id="codex-1", text="Write a test for the discount.")], [{"at": "agents/codex", "any": {"said": {"role": "user", "text": "discount"}}}]),
    ask("give a coding agent something to do", "Start a new Codex chat in the wave mill project and have it raise the boss health.", [dict(do="agent", act="new", app="Codex", text="Raise the boss health.", title="Boss health", folder="/home/me/projects/wave-mill")], [dict(do="tell_agent", app="codex", project="wave-mill", text="Raise the boss health.")], [{"at": "agents/codex", "any": {"folder": "wave-mill", "said": {"role": "user", "text": "boss health"}}}]),
    ask("music", "Play the playlist Loud Desk on Spotify.", [dict(do="play", what="Loud Desk", on="spotify", kind="playlist")], [dict(do="music", act="playlist", name="Loud Desk")], [{"at": "music/playing", "is": True}, {"at": "music/list", "is": "Loud Desk"}]),
    ask("music", "Pause the music.", [dict(do="media", act="pause")], [dict(do="music", act="pause")], [{"at": "music/playing", "is": False}]),
    ask("files and windows", "Turn the volume down to twenty.", [dict(do="volume", level=20)], [dict(do="sound", volume=20)], [{"at": "sound/volume", "near": 20, "by": 1}])]
GIT = lambda p: [
    ask("git", "Commit everything with the message notes and spacing.", [dict(do="git", act="commit", message="notes and spacing", project=p)], [dict(do="git", project=p, args=["add", "-A"]), dict(do="git", project=p, args=["commit", "-m", "notes and spacing"])], [{"at": f"git/{p}/commits/0", "has": "notes and spacing"}, {"at": f"git/{p}/changed", "is": []}]),
    ask("git", "Push that.", [dict(do="git", act="push", project=p)], [dict(do="git", project=p, args=["push"])], [{"at": f"git/{p}/pushed/0", "has": "notes and spacing"}]),
    ask("git", "Make a new branch called night-level.", [dict(do="git", act="new", branch="night-level", project=p)], [dict(do="git", project=p, args=["switch", "-c", "night-level"])], [{"at": f"git/{p}/branch", "is": "night-level"}]),
    ask("git", "Go back to main.", [dict(do="git", act="switch", branch="main", project=p)], [dict(do="git", project=p, args=["switch", "main"])], [{"at": f"git/{p}/branch", "is": "main"}])]
DAYS = [
    day("s-web", person("web", WEB, PY, ["code", "terminal", "chrome"]), GIT("vale-shop") + [
        ask("run tests", "Run the tests.", [dict(do="build", act="run", what="test", folder="vale-shop")], [dict(do="run", project="vale-shop", command="npm test")], [{"at": "commands", "any": {"line": "npm test"}}]),
        ask("fix an error", "Open cart.js in the editor.", [dict(do="window", window="@Code.exe")], [dict(do="open_file", path="projects/vale-shop/src/cart.js")], [{"at": "editor/active", "is": "projects/vale-shop/src/cart.js"}], then=[json.dumps(dict(do="editor", act="file", what="cart.js"))]),
        ask("fix an error", "Show me where the discount function is.", [dict(do="codefind", act="open", name="discount", kind="function")], [dict(do="open_file", path="projects/vale-shop/src/cart.js", line=9)], [{"at": "editor/active", "has": "cart.js"}, {"at": "editor/line", "near": 9, "by": 1}]),
        ask("change a value", "Change the shipping in cart.js to eight and save it.", [dict(do="window", window="@Code.exe")], [dict(do="replace_in_file", path="projects/vale-shop/src/cart.js", old="SHIPPING = 6", new="SHIPPING = 8")], [{"at": "files:projects/vale-shop/src/cart.js", "has": "SHIPPING = 8"}], then=[[json.dumps(x) for x in y] for y in ((dict(do="editor", act="file", what="cart.js"), dict(do="look")), (dict(do="key", keys="ctrl+h"), dict(do="look")), (dict(do="type", text="SHIPPING = 6"), dict(do="look")), (dict(do="key", keys="tab"), dict(do="look")), (dict(do="type", text="SHIPPING = 8"), dict(do="look")), (dict(do="key", keys="ctrl+alt+enter"), dict(do="look")), (dict(do="key", keys="ctrl+s"),))]),
        ask("look something up in documentation", "Open github.com slash robin slash one slash issues.", [dict(do="go", url="https://github.com/robin/one/issues")], [dict(do="open_url", url="https://github.com/robin/one/issues")], [{"at": "browser/active", "has": "robin/one/issues"}]),
        ask("run the app and look at it", "Run the dev server in the terminal.", [dict(do="window", window="@WindowsTerminal.exe")], [dict(do="run", project="vale-shop", command="npm run dev", stays=True)], [{"at": "commands", "any": {"line": "npm run dev"}}], then=[json.dumps(dict(do="type", text="npm run dev")), json.dumps(dict(do="key", keys="enter"))]),
        ask("mail or calendar", "Write Dana a mail that says we have fourteen, and send it.", [dict(do="go", url="https://mail.google.com")], [dict(do="send_mail", to="dana@example.com", subject="Blue ones", body="We have fourteen.")], [{"at": "mail/sent", "any": {"to": "dana@example.com", "body": "fourteen"}}], then=[J(dict(do="mail", act="write", to="dana@example.com", subject="Blue ones", text="We have fourteen.", send=True))])] + SITES + FILES + TALK),
    day("s-godot", person("godot", ("Slope Runner", "slope-runner", {}, "godot"), PY, ["godot", "code", "terminal"]), [
        ask("work in the Godot scene", "Set the speed of the player to 340.", [dict(do="engine", act="set", of="speed", on="Player", to=340)], [dict(do="godot", act="set", node="Player", property="speed", to=340)], [{"at": "godot/nodes/Player/speed", "is": 340}]),
        ask("work in the Godot scene", "Add a timer to the player, call it DashTimer.", [dict(do="engine", act="add", kind="Timer", to="Player", name="DashTimer")], [dict(do="godot", act="add", kind="Timer", parent="Player", name="DashTimer")], [{"at": "godot/nodes/DashTimer/kind", "is": "Timer"}]),
        ask("work in the Godot scene", "Rename the slime to Bouncer.", [dict(do="engine", act="rename", of="Slime", to="Bouncer")], [dict(do="godot", act="rename", node="Slime", to="Bouncer")], [{"at": "godot/nodes/Bouncer/kind", "is": "CharacterBody2D"}]),
        ask("work in the Godot scene", "Save the scene.", [dict(do="engine", act="save")], [dict(do="godot", act="save")], [{"at": "godot/unsaved", "is": False}]),
        ask("playtest", "Run the game.", [dict(do="engine", act="run")], [dict(do="godot", act="play")], [{"at": "godot/playing", "is": True}]),
        ask("playtest", "Stop the game.", [dict(do="engine", act="stop")], [dict(do="godot", act="stop")], [{"at": "godot/playing", "is": False}])] + GIT("wave-mill")),
    day("s-roblox", person("roblox", ("Lava Lobby", "lava-lobby", {}, "roblox"), PY, ["roblox studio", "code"]), [
        ask("work in Roblox Studio", "Make the lobby door half see-through.", [dict(do="tool", name="execute_luau", args=dict(studio_id="studio-1", datamodel_type="Edit", code="workspace.LobbyDoor.Transparency = 0.5"), **{"in": "roblox"})], [dict(do="studio", act="set", part="LobbyDoor", property="Transparency", to=.5)], [{"at": "studio/parts/LobbyDoor/Transparency", "near": .5, "by": .01}]),
        ask("playtest", "Start a playtest in Studio.", [dict(do="tool", name="start_stop_play", args=dict(studio_id="studio-1", is_start=True), **{"in": "roblox"})], [dict(do="studio", act="play")], [{"at": "studio/playing", "is": True}]),
        ask("playtest", "Stop the test.", [dict(do="roblox", words="stop the test")], [dict(do="studio", act="stop")], [{"at": "studio/playing", "is": False}]),
        ask("work in Roblox Studio", "Insert a script called Rewards.", [dict(do="roblox", words="insert a script called Rewards")], [dict(do="studio", act="add", kind="Script", parent="ServerScriptService", name="Rewards")], [{"at": "studio/parts/Rewards/ClassName", "is": "Script"}])] + GIT("lava-lobby")),
    day("s-blender", person("blender", ("Dock Props", "dock-props", {}, "art"), ("Slope Runner", "slope-runner", {}, "godot"), ["blender", "code"]), [
        ask("work in Blender", "Select the crate.", [dict(do="blender", words="select Crate")], [dict(do="blender", act="select", object="Crate")], [{"at": "blender/selected", "has": "Crate"}]),
        ask("work in Blender", "Move this up 2 meters.", [dict(do="blender", words="move this up 2 meters")], [dict(do="blender", act="set", object="Crate", location=[0, 0, 2])], [{"at": "blender/objects/Crate/location/2", "more": "before"}]),
        ask("work in Blender", "Save the file.", [dict(do="key", keys="ctrl+s")], [dict(do="blender", act="save")], [{"at": "blender/unsaved", "is": False}])] + GIT("dock-props"))]


NOW, TOLD = [None], []


def brain():
    """The address of a model that knows the steps by heart. NOW[0] is the request that is said."""
    asked = {}
    def answer(body):
        words = "\n".join(m["content"] if isinstance(m["content"], str) else "\n".join(x.get("text", "") for x in m["content"]) for m in body["messages"][-1:]); TOLD.append(words[-6000:])
        if "Warm up" in words or not NOW[0]: return '{"do":"look"}'
        q = NOW[0]; n = asked[q["id"]] = asked.get(q["id"], 0) + 1
        number = {m[2]: m[1] for m in re.finditer(r'"window": ?(\d+), ?"app": ?"([^"]+)"', words)}; put = lambda rows: re.sub(r'"@([\w.]+)"', lambda m: number.get(m[1], "1"), "\n".join(rows))          # the windows have other numbers each time
        ids = re.findall(r'\{"id": ?(\d+),[^{}]*?"name": ?"([^"]*)"', words) + re.findall(r'\[(\d+)\] \w+ "([^"]*)"', words); of = lambda name: next((i for i, x in ids if x == name), None) or next((i for i, x in ids if re.search(rf"\b{re.escape(name)}$", x)), "0")
        put = lambda rows, put=put: re.sub(r'"#([\w ]+)"', lambda m: of(m[1]), put(rows))          # "#Coin": the number that the thing with this name has now
        return put(q["steps"]) if n == 1 else put(q["then"][n - 2] if isinstance(q["then"][0], list) else q["then"]) if q.get("then") and n - 2 < (len(q["then"]) if isinstance(q["then"][0], list) else 1) else '{"do":"done","say":"Done."}'
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *a): pass
        def out(self, data, kind="application/json"): self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        def do_GET(self): self.out(json.dumps(dict(waited=0, asked=len(TOLD), into=0, out=0, data=[dict(id="test-brain", object="model")])).encode())
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); text = "yes" if self.headers.get("X-Devday") else answer(body)
            if body.get("stream"): self.out("".join(f"data: {json.dumps(x)}\n\n" for x in (dict(choices=[dict(index=0, delta=dict(role="assistant", content=text + chr(10)))]), dict(choices=[dict(index=0, delta={}, finish_reason="stop")]))).encode() + b"data: [DONE]\n\n", "text/event-stream")
            else: self.out(json.dumps(dict(choices=[dict(index=0, message=dict(role="assistant", content=text), finish_reason="stop")], usage=dict(prompt_tokens=1, completion_tokens=1))).encode())
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start(); return f"http://127.0.0.1:{s.server_address[1]}/v1"
