"""One Windows app, eight hours on its clock, 600 orders. On a disposable guest:

    TERPPILOT_LAB=streamday python lab/aside.py lab/streamday.py run.jsonl

Optional second argument: number of 25-order blocks (default 24). For a matched
public run copy this file, testpc.py and testfence.py into its lab. Use fresh output names.
The model, microphone, WebRTC peer and Codex are test services. The shell,
voice protocol, driver, practice windows, edits, disk and waits are real.
"""
import testpc; testpc.only()
import collections, http.server, json, os, re, statistics, subprocess, sys, threading, time, traceback
from pathlib import Path
from time import perf_counter as now

import aside
from here import SCRATCH
aside.unseen()
name = os.environ.get("TERPPILOT_LAB", "")
if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
    sys.exit("Set TERPPILOT_LAB to a name for this run")
blocks = int(sys.argv[2]) if len(sys.argv) > 2 else 24
if not 1 <= blocks <= 24:
    sys.exit("Use 1 to 24 blocks")
report = Path(sys.argv[1]).resolve()
report.touch(exist_ok=False)
os.environ.update(TERPPILOT_DATA=str(Path(SCRATCH) / "day" / name / "data"), STREAMDAY_LOCAL="synthetic")
import longday as day
import app, chatgpt, native, parts, psutil

DATA = day.OUT / "data"
assert DATA.resolve() == app.DATA.resolve()


def record(**row):
    with report.open("a", encoding="utf-8") as out:
        print(json.dumps(row), file=out)
    if not row.get("order") or not row["ok"]:
        print({k: v for k, v in row.items() if k not in ("processes", "files", "threads_alive")}, flush=True)


# A request can outlive Stop. Keep its own answer and its own events.
class Turn:
    def __init__(self, answer="Ready.", fault="", step=None):
        self.fault, self.attempts = fault, []
        self.started, self.ended = threading.Event(), threading.Event()
        self.plan = [step, dict(do="done", say="Done.")] if step else [dict(do="answer", say=answer)]


class Model(http.server.BaseHTTPRequestHandler):
    turn = Turn()

    def log_message(self, *_): pass

    def send(self, code, body, kind="application/json"):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        if code == 429:
            self.send_header("Retry-After", "1")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send(200, '{"data":[{"id":"streamday"}]}')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        question = str(body["messages"][-1]["content"])
        turn = Turn() if "Warm up" in question else Model.turn
        fault = turn.fault if not turn.attempts else ""
        turn.attempts.append(fault or "answer")
        turn.started.set()
        if fault == "drop":
            self.close_connection = True
            return
        if fault == "limit":
            return self.send(429, '{"error":{"message":"slow down"}}')
        if fault in ("late", "stop"):
            time.sleep(5 if fault == "late" else 1)
        plan = turn.plan
        if plan[0]["do"] == "set":
            # Target the named edit in the accessibility tree. A hidden desktop
            # has no physical keyboard focus for a blind type_text.
            rows = re.findall(r'(?:"id":\s*|\[)(\d+)[^\n]{0,90}?"Plain"', question)
            if not rows:
                plan = [dict(do="fail", say="The plain box isn't here.")]
            else:
                i = int(rows[-1])
                plan = [dict(plan[0], id=i), dict(do="done", expect=[dict(changed=i)])]
        text = "\n".join(map(json.dumps, plan)) + "\n"
        chunks = [dict(id="day", object="chat.completion.chunk", created=1, model="streamday",
                       choices=[dict(index=0, delta=delta, finish_reason=finish)])
                  for delta, finish in ((dict(content=text), None), ({}, "stop"))]
        try:
            self.send(200, "".join("data: " + json.dumps(c) + "\n\n" for c in chunks) + "data: [DONE]\n\n", "text/event-stream")
        except ConnectionError:
            if fault != "stop": raise
        finally:
            turn.ended.set()


def online(port=0):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


# Use the same test boundary as bar_test: the live voice handshake still has
# to go all the way to the Codex subprocess and return an answer to the bar.
MEDIA = """window.device='A';host.mic=async()=>'granted';const M=navigator.mediaDevices;
M.getUserMedia=async()=>{if(!device)throw new DOMException('missing','NotFoundError');
 ctx??=new AudioContext();return ctx.createMediaStreamDestination().stream};
M.enumerateDevices=async()=>device?[{kind:'audioinput',deviceId:'default',label:device,groupId:''}]:[];
window.RTCPeerConnection=class{
 constructor(){this.iceGatheringState='complete';this.sent=[]}
 addTrack(track){this.sent.push({track,replaceTrack:async t=>{this.sent[0].track=t}})}
 getSenders(){return this.sent}
 createDataChannel(){return this.dc={readyState:'connecting'}}
 async createOffer(){return {sdp:'v=0'}}
 async setLocalDescription(o){this.localDescription=o}
 async setRemoteDescription(r){if(r.sdp!=='v=0')throw Error('unexpected SDP');this.dc.readyState='open';this.dc.onopen()}
 close(){this.dc.readyState='closed'}
};M.dispatchEvent(new Event('devicechange'));true"""


def voice(*extra, planner=False):
    assert not planner
    return subprocess.Popen([sys.executable, str(day.HERE / "standin.py"), "codex", str(day.OUT / "voice.json")],
                            cwd=day.OUT, shell=False, stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=0x08000000)


class Server(day.Server):
    def __init__(self):
        super().__init__(port=45682, only=set(), logs=DATA / "calls", test=False)
        self.events, self.result, self.results = [], threading.Event(), 0

    def push(self, **m):
        if m["t"] in ("step", "note", "result", "ended", "failed", "broken", "thinking", "hold"):
            self.events.append((m["t"], m.get("status"), (m.get("text") or m.get("why") or "")[:240]))
            if m["t"] == "result":
                self.results += 1
                self.result.set()
        return super().push(**m)

    def failed(self, e, begin):
        traceback.print_exception(e)
        self.closed.set()


def resources():
    rows = {}
    for what, p in day.tree():
        try:
            with p.oneshot():
                mem = p.memory_info()
                rows[p.pid] = dict(name=what, private=mem.private, rss=mem.rss, handles=p.num_handles(),
                                   threads=p.num_threads(), cpu=sum(p.cpu_times()[:2]), sockets=0)
        except psutil.NoSuchProcess:
            continue
    assert {"app", "driver", "window main"} <= {x["name"] for x in rows.values()}, rows
    return rows


def sample(n, acts, began, origin):
    time.sleep(2)
    before, t = resources(), now()
    time.sleep(12 if blocks == 24 else 2)
    end, after = now(), resources()
    for pid, p in after.items():
        p["idle"] = 100 * (p["cpu"] - before.get(pid, p)["cpu"]) / (end - t)
    for conn in psutil.net_connections(kind="inet"):
        if conn.pid in after: after[conn.pid]["sockets"] += 1
    files = {}
    for f in DATA.rglob("*"):
        try:
            if f.is_file(): files[f.relative_to(DATA).as_posix()] = f.stat().st_size
        except FileNotFoundError:
            continue
    totals = {k: sum(p[k] for p in after.values()) for k in ("private", "rss", "handles", "threads", "sockets", "idle")}
    record(requests=n, pid=os.getpid(), elapsed=now()-began, simulated=time.time()-origin, seconds=end-t,
           processes=after, changed=sorted(before.keys() ^ after.keys()), children=len(after)-1,
           all_children=len(psutil.Process().children(recursive=True)), **totals,
           threads_alive=collections.Counter(x.name.split("(")[-1].rstrip(")") for x in threading.enumerate()),
           files=files, data=sum(files.values()), logs=sum(v for k, v in files.items() if k.startswith("calls/")),
           act=statistics.median(acts) if acts else None, measured=len(acts))


class Shift:
    def __init__(self, server):
        self.server, self.s = server, server.session
        self.desktop, self.system = self.s.desktop, self.s.host.system
        self.lists = self.s.host.addons["lists"]
        self.downloads, self.documents = day.OUT / "Downloads", day.OUT / "Documents"
        self.downloads.mkdir(); self.documents.mkdir()
        self.system.files.places.update(downloads=[self.downloads], documents=[self.documents])
        self.n, self.bad, self.acts, self.marks = 0, 0, [], []
        self.pad = None
        self.desk = day.Desk("streamday")
        server.only.add(self.desk.pid)
        self.desktop.installed = lambda *a, **kw: {"practice pad": dict(name="Practice pad", launch_path="pad.ps1")}
        self.desktop.start = self.launch
        for obj, method in ((self.s.terppilot, "act"), (self.system, "do_find"), (self.system, "do_file"),
                            (self.s.timers, "add"), (self.s.timers, "drop_many"), (self.s.timers, "swap"),
                            (self.lists, "save"), (self.desktop, "front_of")):
            self.watch(obj, method)

    def launch(self, command):
        assert command == "pad.ps1" and self.pad is None, command
        self.marks.append(("launch", now()))
        self.pad = day.Desk("streamday-pad", command)
        self.server.only.add(self.pad.pid)

    def close_pad(self):
        if self.pad:
            self.server.only.remove(self.pad.pid)
            self.pad.close()
            self.pad = None

    def watch(self, obj, method):
        original = getattr(obj, method)
        def measured(*args, **kwargs):
            self.marks.append((method, now()))
            return original(*args, **kwargs)
        setattr(obj, method, measured)

    def fault(self, kind, ok, evidence):
        self.bad += not ok
        record(fault=kind, after=self.n, ok=bool(ok), evidence=evidence)

    def call(self, b):
        server, s = self.server, self.s
        js = server.js
        server.events.clear()
        server.push(t="toggle")
        assert day.until(lambda: s.state == "live" and js("live()&&mic.getAudioTracks()[0].readyState==='live'")), server.events
        if b in (1, 12, 24):
            js("window.oldMic=mic;device='';mic.getTracks()[0].stop();navigator.mediaDevices.dispatchEvent(new Event('devicechange'));true")
            gone = day.until(lambda: js("text[0].includes('microphone is gone')&&text[0]"), 4)
            js("device='B';navigator.mediaDevices.dispatchEvent(new Event('devicechange'));true")
            back = day.until(lambda: js("live()&&mic!==oldMic&&mic.getAudioTracks()[0].readyState==='live'&&pc.sent[0].track===mic.getAudioTracks()[0]&&text[0]"), 5)
            self.fault("microphone", gone and back and "other microphone" in back, [gone, back])
        if b in (2, 13, 23):
            day.clock.to(time.time()+300, s)
            assert day.until(lambda: s.tick)
            s.tick -= 300            # as if Windows didn't schedule the idle watcher for five minutes
            off = day.until(lambda: s.state == "idle" and js("!mic&&!pc&&ready&&ws.readyState===1"), 8)
            self.fault("wake", off and any(e[2] == app.ASLEEP for e in server.events), server.events)
        elif js("live()"):              # a failed reconnect may already have ended the call
            server.push(t="toggle")
        assert day.until(lambda: s.state == "idle" and js("!pc&&!mic")), server.events
        record(call=b, number=s.call, voice=s.voice.p.pid, state=s.state)

    def ask(self, text, check, *, answer="Ready.", step=None, fault="", once=None):
        self.n += 1
        server, s = self.server, self.s
        back = app.Errand()
        back.here = True
        w = self.desktop.current()
        back.origin = w.at["window_id"], w.at["pid"]
        Model.turn = turn = Turn(answer, fault, step)
        server.events.clear(); server.result.clear(); self.marks.clear()
        if fault == "stop":
            def stop():
                if turn.started.wait(8): s.stop()
            stopper = threading.Thread(target=stop, daemon=True)
            stopper.start()
        start = now()
        result = s.errand(text, 20, back=back)
        end = now()
        if fault == "stop":
            stopper.join(10)
            assert turn.ended.wait(3), "the late answer never came"
        server.result.wait(2)
        assert day.until(lambda: not s.active and s.jobs.empty() and not s.pending, 4), server.events
        replies = [e[1] for e in server.events if e[0] == "result"]
        status, said = result.get("status"), result.get("say", "")
        marks = [method for method, _ in self.marks]
        act = round(1000 * (self.marks[0][1] - start), 3) if marks else None
        if act is not None: self.acts.append(act)
        ok = replies == [status] and status in (("stopped",) if fault == "stop" else ("done", "answer"))
        state = check(said)
        ok = ok and state and (not once or marks.count(once) == 1)
        if fault:
            ok = ok and bool(turn.attempts) and turn.attempts[0] == fault
            steps = [e[2].lower() for e in server.events if e[0] == "step"]
            if fault in ("drop", "limit"):
                word = "connection" if fault == "drop" else "busy"
                ok = ok and turn.attempts == [fault, "answer"] and any(word in line for line in steps)
            elif fault == "offline":
                ok = ok and any("when it is back" in line for line in steps) and any("going on" in line for line in steps)
            elif fault == "late":
                ok = ok and end-start >= 5 and any(e[0] == "thinking" for e in server.events)
            elif fault == "stop":
                ok = ok and not marks and turn.attempts == ["stop"] and any("stopped" in e[2].lower() for e in server.events)
        self.bad += not ok
        record(order=self.n, text=text, status=status, said=said, state=bool(state), ok=bool(ok), events=server.events,
               marks=marks, act=act, ms=round(1000*(end-start), 3), fault=fault, model=turn.attempts)

    def block(self, b):
        ask, timers, items = self.ask, self.s.timers, self.lists.items
        self.acts.clear()
        self.call(b)
        ask("Open Practice pad", lambda _: self.pad and self.front(self.pad), step=dict(do="open", app="Practice pad"), once="launch")
        word = f"Studio{b}"
        ask(f"Type {word} in the Plain box", lambda _: self.pad and day.until(lambda: self.pad.state()["plain"] == word, 2),
            step=dict(do="set", value=word), once="act")
        ask("Switch to Order Desk", lambda _: self.front(self.desk), once="front_of")
        self.close_pad()
        ask("Set a timer for ten minutes for pasta", lambda _: len(timers.list) == 1 and timers.list[0]["long"] == 600, once="add")
        at = timers.list[0]["at"] if timers.list else 0
        ask("Add 30 seconds to the timer", lambda _: len(timers.list) == 1 and timers.list[0]["at"] == at+30, once="swap")
        ask("Take a minute off the timer", lambda _: len(timers.list) == 1 and timers.list[0]["at"] == at-30, once="swap")
        ask("Cancel my timer", lambda _: not timers.all, once="drop_many")
        ask("Add milk to my shopping list", lambda _: items("shopping") == ["milk"], once="save")
        ask("Change milk to oat milk on my shopping list", lambda _: items("shopping") == ["oat milk"], once="save")
        ask("Take oat milk off my shopping list", lambda _: not items("shopping"), once="save")
        for subject in ("Lighting", "Camera"):
            note = f"{subject} for session {b}"
            ask(f"Take a note: {note}", lambda _: items("notes").count(note) == 1, once="save")
        path = self.downloads / f"schedule{b}.pdf"
        contents = f"%PDF-1.4\n{b}\n%%EOF".encode()
        path.write_bytes(contents)
        target = self.documents / path.name
        ask("Find the latest PDF in downloads", lambda _: list(map(Path, self.system.found)) == [path], once="do_find")
        ask("Move that to my documents", lambda _: not path.exists() and target.is_file() and target.read_bytes() == contents,
            step=dict(do="sys", act="file", how="move", n=1, to="documents"), once="do_file")
        for i in range(6):
            x = 11 + (6*b+i) % 18
            ask(f"What is {x} times {x+2}?", lambda said: str(x*(x+2)) in said)
        for country, city, fault in (("France", "Paris", "late"), ("Spain", "Madrid", "drop"), ("Japan", "Tokyo", "limit")):
            ask(f"What is the capital of {country}?", lambda said: city in said, answer=city, fault=fault if b in (1, 8, 16, 24) else "")
        ask("What is the capital of Sweden?", lambda said: "Stockholm" not in said, answer="Stockholm", fault="stop")
        if b == 11:
            self.outage()
        else:
            ask("What is the capital of Italy?", lambda said: "Rome" in said, answer="Rome")
        assert self.n == b*25

    def front(self, desk):
        # Windows can lift a window on a hidden desktop without giving it
        # keyboard focus. Check its actual stacking order, not just our cache.
        def first():
            return next(((hwnd, pid) for hwnd, pid, _ in native.titles() if pid in self.server.only), None)
        return day.until(lambda: first() == (self.desktop.front, desk.pid), 2)

    def outage(self):
        port = model.server_port
        model.shutdown(); model.server_close()
        day.net.off()
        start = now()
        def restore():
            global model
            model = online(port)
            day.net.on()
        timer = threading.Timer(60, restore)
        timer.start()
        self.ask("What is the capital of Italy?", lambda said: "Rome" in said and now()-start >= 60, answer="Rome", fault="offline")
        timer.join(65)


def ready(server):
    global passed
    shift = None
    try:
        assert day.until(lambda: server.socket is not None and server.windows and server.js("ready") is True, 20)
        assert server.js(MEDIA) is True and native.locked() is False
        shift = Shift(server)
        assert day.until(lambda: shift.desktop.windows(0))
        began, origin = now(), time.time()
        for b in range(1, blocks+1):
            day.clock.to(origin+b*1200-(300 if b in (2, 13, 23) else 0), shift.s)
            shift.block(b)
            sample(shift.n, shift.acts, began, origin)
        assert len(shift.lists.items("notes")) == blocks*2
        assert server.results == shift.n, (server.results, shift.n)
        record(finished=shift.n, results=server.results, failures=shift.bad, errors=errors)
        passed = not shift.bad and not errors
    except Exception:
        traceback.print_exc()
    finally:
        if shift:
            shift.close_pad(); shift.desk.close()
        server.push(t="shell", do="quit")
        time.sleep(2)
        server.closed.set()


model = online()
(day.OUT / "voice.json").write_text("{}", encoding="utf-8")
(day.OUT / "setup.toml").write_text(f'''[brain]
use = "api"
maker = "openai"
model = "streamday"
key = "STREAMDAY_LOCAL"
address = "http://127.0.0.1:{model.server_port}/v1"
[voice]
use = "chatgpt"
[ears]
use = "off"
[addons]
leave_out = ["agents", "inbox", "renew"]
''', encoding="utf-8")
parts.NOW = None
chatgpt.app_server = voice
passed, errors = False, []
threading.excepthook = lambda exc: errors.append([exc.thread.name, repr(exc.exc_value)])
day.clock.start()
day.go(Server(), ready)
os._exit(0 if passed else 1)
