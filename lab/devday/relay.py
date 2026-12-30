"""Between the programs of a run and the model's gateway: it keeps the key outside the boxes, lets so many questions a minute through, asks again when the gateway has no room, and counts.

What a question had to wait, for its turn or for a gateway that was full, is no program's fault, so play.py takes it off the seconds.

    Outer   listens on a file in the folder of the run; one for all twelve people       inner()   the same address inside a box, as plain http on 127.0.0.1"""
import hashlib, http.client, http.server, json, os, socket, socketserver, threading, time
from collections import Counter, defaultdict, deque
from pathlib import Path


class Outer:
    def __init__(s, at, address, key, a_minute=18, at_once=4, log=None, kept=None):
        """kept: a folder for answers to questions that were asked word for word before, for whoever builds this. A run that counts has none."""
        s.address, s.key, s.gap, s.room, s.lock, s.next, s.log = address, key, 60 / a_minute, threading.Semaphore(at_once), threading.Lock(), 0.0, log
        s.idle, s.old = {}, kept
        s.counts, s.lines, s.turns, s.kept, s.cond = defaultdict(Counter), defaultdict(deque), deque(), {}, threading.Condition()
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

    def turn(s, who):
        """One after the other, and everybody in turn: nobody waits because another asks a lot."""
        me = object()
        with s.cond:
            s.lines[who].append(me)
            if who not in s.turns: s.turns.append(who)
            while True:
                now = time.monotonic(); first = s.turns[0] if s.turns else None
                if first == who and s.lines[who][0] is me and now >= s.next:
                    s.lines[who].popleft(); s.turns.popleft(); s.lines[who] and s.turns.append(who); s.next = max(now, s.next) + s.gap; s.cond.notify_all(); return
                s.cond.wait(max(.01, min(.5, s.next - now)) if first == who else .5)

    def ask(s, who, body, mine):
        if s.old and s.log and not mine: (Path(s.log.name).parent / f"asked-{s.counts[who]['asked']:03}.json").write_bytes(body)          # building this: what the program asked, to see why something failed
        at = s.old and Path(s.old) / hashlib.sha256(body).hexdigest()
        if at and at.exists():
            s.counts[who]["asked"] += not mine; return 200, at.read_bytes(), "text/event-stream" if b'"stream":true' in body.replace(b" ", b"") else "application/json"
        code, data, kind = s.new(who, body, mine)
        if at and code == 200: at.write_bytes(data)
        return code, data, kind

    def new(s, who, body, mine):
        begun, tries, me = time.monotonic(), 0, object()
        while True:
            s.idle[me] = who, time.monotonic() - begun, time.monotonic(); s.turn(who)
            with s.room:
                t = time.monotonic(); s.idle[me] = who, t - begun, None; code, data, kind = s.send(body); took = time.monotonic() - t
            if code == 200 and data and tries < 40: break
            if code in (400, 401, 404, 413) or tries >= 40: break
            tries += 1; time.sleep(min(10, 1 + tries))          # full, or a hiccup on its way: the program never hears of it
        waited = time.monotonic() - begun - took; c = s.counts[who]; into = out = 0
        for line in data.decode("utf-8", "replace").splitlines():
            line = line.removeprefix("data: ")
            if '"usage"' in line:
                try: u = json.loads(line).get("usage") or {}; into, out = u.get("prompt_tokens") or into, u.get("completion_tokens") or out
                except ValueError: pass
        with s.lock:
            s.idle.pop(me, None); c["waited"] += waited + (took if mine else 0); c["again"] += tries
            if not mine: c["asked"] += 1; c["into"] += into; c["out"] += out
            c["harness"] += mine; s.next = max(s.next, time.monotonic() + (8 if tries > 2 else 0) - 8) if tries > 2 else s.next
        if s.log: s.log.write(json.dumps(dict(who=who, mine=mine, t=round(time.time(), 1), waited=round(waited, 2), took=round(took, 2), tries=tries, code=code, into=into, out=out)) + "\n"); s.log.flush()
        return code, data, kind

    def send(s, body):
        host, _, path = s.address.removeprefix("http://").partition("/")
        try:
            c = http.client.HTTPConnection(host, timeout=150); c.request("POST", f"/{path}/chat/completions", body, {"Content-Type": "application/json", "Authorization": "Bearer " + s.key}); r = c.getresponse(); data = r.read(); c.close(); return r.status, data, r.getheader("Content-Type") or "application/json"
        except (OSError, http.client.HTTPException) as e: return 502, json.dumps(dict(error=dict(message=repr(e)))).encode(), "application/json"


class Pipe(http.client.HTTPConnection):
    def __init__(s, at): super().__init__("box", timeout=600); s.at = at
    def connect(s): s.sock = socket.socket(socket.AF_UNIX); s.sock.settimeout(600); s.sock.connect(s.at)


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
