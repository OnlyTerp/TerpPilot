"""Between the programs of a run and the model's gateway.

    Gate    one process for all runs on this machine: it alone has the key, and lets so many questions a minute through as the hour allows. A second one ends at once
    Outer   listens on a file in the folder of one run, hands every question on to the gate, asks again when the gateway has no room, and counts
    inner() the same address inside a box, as plain http on 127.0.0.1

What a question had to wait, for its turn or for a gateway that was full, is no program's fault, so play.py takes it off the seconds."""
import hashlib, http.client, http.server, json, os, socket, socketserver, threading, time
from collections import Counter, defaultdict, deque
from pathlib import Path

DAY, NIGHT = 4, 18          # questions a minute; the second only between 23 and 7 o'clock in New York, and only while the file "go" of that night is there


def a_minute(root, now=None):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    at = datetime.fromtimestamp(now or time.time(), ZoneInfo("America/New_York")); go = Path(root) / "go"
    return NIGHT if (at.hour >= 23 or at.hour < 7) and go.exists() and go.read_text().strip() == (at - timedelta(hours=7)).date().isoformat() else DAY


class Gate:
    def __init__(s, root, address, key, pace=a_minute, ends=2700):
        """Serves until nobody has asked for so many seconds."""
        import fcntl
        s.root, s.address, s.key, s.pace, s.ends = Path(root), address, key, pace, ends; s.lines, s.turns, s.cond, s.last = defaultdict(deque), deque(), threading.Condition(), time.monotonic(); s.passed = deque([time.monotonic()] * DAY, maxlen=64)          # the one before it may just have used up its minute
        s.room = threading.Semaphore(4)
        s.lock = open(s.root / "gate.lock", "a+")
        try: fcntl.flock(s.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: raise SystemExit("a gate is there already")
        outer = s

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def address_string(self): return "run"
            def out(self, code, data, kind="application/json", **more):
                self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(data))); [self.send_header(k.replace("_", "-"), str(v)) for k, v in more.items()]; self.end_headers(); self.wfile.write(data)
            def do_GET(self): self.out(200, json.dumps(dict(pid=os.getpid(), a_minute=outer.pace(outer.root), waiting=sum(map(len, outer.lines.values())))).encode())
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0)); outer.turn(self.headers.get("X-Who", "?"))
                with outer.room: t = time.monotonic(); code, data, kind = outer.send(body); took = time.monotonic() - t
                outer.last = time.monotonic()
                with outer.cond, open(outer.root / "gate.jsonl", "a") as f: f.write(json.dumps(dict(t=round(time.time() - took, 2), who=self.headers.get("X-Who", "?"), code=code, took=round(took, 2))) + "\n")
                try: self.out(code, data, kind, X_Took=round(took, 3))
                except OSError: pass
        class S(socketserver.ThreadingUnixStreamServer): daemon_threads, request_queue_size = True, 64
        at = s.root / "gate.sock"; at.unlink(missing_ok=True); s.server = S(str(at), H); threading.Thread(target=s.server.serve_forever, daemon=True).start()

    def stay(s):
        while time.monotonic() - s.last < s.ends or any(s.lines.values()): time.sleep(2)

    def turn(s, who):
        """One after the other, and everybody in turn: nobody waits because another asks a lot. In any 60 seconds no more begin than the hour allows."""
        me = object()
        with s.cond:
            s.lines[who].append(me)
            if who not in s.turns: s.turns.append(who)
            while True:
                now, many = time.monotonic(), s.pace(s.root); free = max(s.passed[-1] + 60 / many if s.passed else 0, s.passed[-many] + 60.05 if len(s.passed) >= many else 0); first = s.turns[0]
                if first == who and s.lines[who][0] is me and now >= free:
                    s.lines[who].popleft(); s.turns.popleft(); s.lines[who] and s.turns.append(who); s.passed.append(now); s.last = now; s.cond.notify_all(); return
                s.cond.wait(max(.01, min(.5, free - now)) if first == who else .5)

    def send(s, body):
        host, _, path = s.address.removeprefix("http://").partition("/")
        try:
            c = http.client.HTTPConnection(host, timeout=150); c.request("POST", f"/{path}/chat/completions", body, {"Content-Type": "application/json", "Authorization": "Bearer " + s.key}); r = c.getresponse(); data = r.read(); c.close(); return r.status, data, r.getheader("Content-Type") or "application/json"
        except (OSError, http.client.HTTPException) as e: return 502, json.dumps(dict(error=dict(message=repr(e)))).encode(), "application/json"


class Outer:
    def __init__(s, at, gate, log=None, kept=None):
        """kept: a folder for answers to questions that were asked word for word before, for whoever builds this. A run that counts has none."""
        s.gate, s.name, s.lock, s.log, s.idle, s.old, s.counts = str(gate), Path(at).parent.name, threading.Lock(), log, {}, kept, defaultdict(Counter)
        outer = s

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def address_string(self): return "box"
            def out(self, code, data, kind="application/json"):
                self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
            def do_GET(self):
                who = self.headers.get("X-Who", "?")
                if self.path.endswith("/counted"): return self.out(200, json.dumps(dict({k: outer.counts[who][k] for k in ("asked", "into", "out", "again")}, waited=outer.counts[who]["waited"] + sum(gone + (time.monotonic() - at if at else 0) for w, gone, at in list(outer.idle.values()) if w == who))).encode())
                self.out(200, json.dumps(dict(object="list", data=[dict(id="test-brain", object="model", context_length=131072)])).encode())
            def do_POST(self):
                who, body = self.headers.get("X-Who", "?"), self.rfile.read(int(self.headers.get("Content-Length") or 0)); mine = self.headers.get("X-Devday") == "harness"
                code, data, kind = outer.ask(who, body, mine)
                try: self.out(code, data, kind)
                except OSError: pass
        class S(socketserver.ThreadingUnixStreamServer): daemon_threads, request_queue_size = True, 64
        s.server = S(str(at), H); threading.Thread(target=s.server.serve_forever, daemon=True).start()

    def ask(s, who, body, mine):
        if s.old and s.log and not mine: (Path(s.log.name).parent / f"asked-{s.counts[who]['asked']:03}.json").write_bytes(body)          # building this: what the program asked, to see why something failed
        at = s.old and Path(s.old) / hashlib.sha256(body).hexdigest()
        if at and at.exists():
            s.counts[who]["asked"] += not mine; return 200, at.read_bytes(), "text/event-stream" if b'"stream":true' in body.replace(b" ", b"") else "application/json"
        code, data, kind = s.new(who, body, mine)
        if at and code == 200: at.write_bytes(data)
        return code, data, kind

    def new(s, who, body, mine):
        begun, tries, me = time.monotonic(), 0, object(); s.idle[me] = who, 0, begun
        while True:
            code, data, kind, took = s.send(who, body)
            if code == 0: time.sleep(5); continue          # the gate is gone: the run stands still until there is one again
            if code == 200 and data or code in (400, 401, 404, 413) or tries >= 40: break
            tries += 1; time.sleep(min(10, 1 + tries) + 8 * (tries > 2))          # full, or a hiccup on its way: the program never hears of it
        waited = max(0, time.monotonic() - begun - took); c = s.counts[who]; into = out = 0
        for line in data.decode("utf-8", "replace").splitlines():
            line = line.removeprefix("data: ")
            if '"usage"' in line:
                try: u = json.loads(line).get("usage") or {}; into, out = u.get("prompt_tokens") or into, u.get("completion_tokens") or out
                except ValueError: pass
        with s.lock:
            s.idle.pop(me, None); c["waited"] += waited + (took if mine else 0); c["again"] += tries
            if not mine: c["asked"] += 1; c["into"] += into; c["out"] += out
            c["harness"] += mine
            if s.log: s.log.write(json.dumps(dict(who=who, mine=mine, t=round(time.time(), 1), waited=round(waited, 2), took=round(took, 2), tries=tries, code=code, into=into, out=out)) + "\n"); s.log.flush()
        return code, data, kind

    def send(s, who, body):
        """(code, answer, its kind, seconds that the model itself took). 0: there is no gate."""
        try: c = Pipe(s.gate, 1800); c.request("POST", "/", body, {"X-Who": f"{s.name}:{who}"}); r = c.getresponse(); data = r.read(); c.close(); return r.status, data, r.getheader("Content-Type") or "application/json", float(r.getheader("X-Took") or 0)
        except (OSError, http.client.HTTPException): return 0, b"", "", 0.0


class Pipe(http.client.HTTPConnection):
    def __init__(s, at, wait=1800): super().__init__("box", timeout=wait); s.at = at
    def connect(s): s.sock = socket.socket(socket.AF_UNIX); s.sock.settimeout(s.timeout); s.sock.connect(s.at)


def there(gate):
    """What the gate says of itself, or None."""
    try: c = Pipe(str(gate), 5); c.request("GET", "/"); return json.loads(c.getresponse().read())
    except (OSError, ValueError, http.client.HTTPException): return None


def inner(at, who):
    """The address of the model inside a box."""
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self, *a): pass
        def go(self, how):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if how == "POST" else None; c = Pipe(at)
            c.request(how, self.path, body, {"X-Who": who, "Content-Type": "application/json", **({"X-Devday": self.headers["X-Devday"]} if self.headers.get("X-Devday") else {})}); r = c.getresponse(); data = r.read(); c.close()
            self.send_response(r.status); self.send_header("Content-Type", r.getheader("Content-Type") or "application/json"); self.send_header("Content-Length", str(len(data))); self.end_headers()
            try: self.wfile.write(data)
            except OSError: pass
        def do_GET(self): self.go("GET")
        def do_POST(self): self.go("POST")
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start(); return f"http://127.0.0.1:{s.server_address[1]}/v1"
