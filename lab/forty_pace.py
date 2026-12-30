"""The one door to the model for every assistant in lab/forty.py, so that all get the same model, the same effort and the same pace. It notes times, and no words.

    python lab/forty_pace.py https://ADDRESS/v1 KEYFILE MODEL [effort=low] [minute=10] [cap=600] [port=8899]

Each assistant is given http://127.0.0.1:8899/v1 as its model server, with any key. GET /stat says how many questions were asked and how long somebody had to wait here
for the pace or for a full plan: that is nobody's fault, and lab/forty.py takes it off. C:/head/pace.jsonl gets a line for each question.
"""
import contextlib, http.client, http.server, json, re, sys, threading, time, urllib.parse
from pathlib import Path

FULL = re.compile(rb"capacity|rate.?limit|too many|overloaded", re.I)


class Waits:
    """How long at least one had to wait. Two who wait together are one wait."""
    def __init__(self): self.lock, self.n, self.since, self.sum = threading.Lock(), 0, 0.0, 0.0
    def __enter__(self):
        with self.lock:
            self.since, self.n = self.since if self.n else time.time(), self.n + 1
    def __exit__(self, *_):
        with self.lock:
            self.n -= 1; self.sum += 0 if self.n else time.time() - self.since
    def total(self):
        with self.lock: return self.sum + (time.time() - self.since if self.n else 0)


class Door(http.server.BaseHTTPRequestHandler):
    protocol_version, waits, turn, starts, asked, busy = "HTTP/1.1", Waits(), threading.Lock(), [], 0, 0
    def log_message(self, *a): pass

    def out(self, code, data, kind="application/json"):
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        if self.path == "/stat": return self.out(200, json.dumps(dict(n=Door.asked, waited=Door.waits.total(), busy=Door.busy, recent=sum(time.time() - s < 60 for s in Door.starts))).encode())
        self.out(200, json.dumps(dict(object="list", data=[dict(id=MODEL, object="model", context_length=131072, max_model_len=131072)])).encode()) if self.path.endswith("/models") else self.out(404, b"{}")

    def do_POST(self):
        body, came = json.loads(self.rfile.read(int(self.headers["Content-Length"]))), time.time()
        if not self.path.endswith("/chat/completions"): return self.out(404, b'{"error":{"message":"only chat completions"}}')
        with Door.waits, Door.turn:
            if Door.asked >= CAP: return self.out(429, b'{"error":{"message":"the test has used all its questions"}}')
            while sum(time.time() - s < 60 for s in Door.starts) >= MINUTE: time.sleep(.05)
            Door.starts[:] = [s for s in Door.starts if time.time() - s < 60] + [time.time()]; Door.asked += 1; Door.busy += 1
        pictures, wanted = json.dumps(body["messages"]).count('"image_url": {'), body.get("reasoning_effort")
        body.update(model=MODEL, reasoning_effort=EFFORT); body.pop("chat_template_kwargs", None); raw = json.dumps(body).encode()
        for again in range(8):
            began = time.time()
            try:
                c = (http.client.HTTPSConnection if UP.scheme == "https" else http.client.HTTPConnection)(UP.netloc, timeout=170)
                c.request("POST", UP.path + "/chat/completions", raw, {"Content-Type": "application/json", "User-Agent": "curl/8", "Authorization": "Bearer " + KEY})
                r = c.getresponse(); code, kind, data = r.status, r.getheader("Content-Type") or "application/json", r.read()
            except OSError as e: code, kind, data = 502, "application/json", json.dumps(dict(error=dict(message=repr(e)[:200]))).encode()
            if code not in (429, 502, 503) and not (len(data) < 900 and FULL.search(data)): break
            with Door.waits: time.sleep(12)          # the plan is full: once more, and it is not counted as a question
            with Door.waits.lock: Door.waits.sum += min(12, time.time() - began - 12)          # and neither is the answer that said so
        Door.busy -= 1
        with open("C:/head/pace.jsonl", "a") as f: f.write(json.dumps(dict(t=round(began, 1), status=code, held=round(began - came, 1), ms=round(1000 * (time.time() - began)), sent=len(raw), got=len(data), pictures=pictures, effort=wanted, tools=len(body.get("tools") or []))) + "\n")
        with contextlib.suppress(OSError): self.out(code, data, kind)


class Server(http.server.ThreadingHTTPServer): daemon_threads = True


if __name__ == "__main__":
    words = [a for a in sys.argv[1:] if not re.match(r"(?:effort|minute|cap|port)=", a)]; more = dict(a.split("=", 1) for a in sys.argv[1:] if a not in words)
    if len(words) != 3: sys.exit(__doc__)
    UP, KEY, MODEL, EFFORT, MINUTE, CAP = urllib.parse.urlparse(words[0]), Path(words[1]).read_text().strip(), words[2], more.get("effort", "low"), int(more.get("minute", 10)), int(more.get("cap", 600))
    Server(("127.0.0.1", int(more.get("port", 8899))), Door).serve_forever()
