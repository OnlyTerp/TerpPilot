"""First complete parsed step, not first token. Guest-only fake/local benchmark.

python lab/elsewhere.py lab/fasttask_bench.py fake [before|after]
python lab/elsewhere.py lab/fasttask_bench.py local [before|after]
Local uses an already running Ollama with qwen3:0.6b. No windows or actions.
"""
import json
import os
from pathlib import Path
import statistics
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import brain
import meter
import parts
import sent
from steps import Steps

MODE = sys.argv[1] if len(sys.argv) > 1 else "fake"
PHASE = sys.argv[2] if len(sys.argv) > 2 else "after"
WIRE = []


class Endpoint(BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        WIRE.append(request)
        fast = request.get("reasoning_effort") == "none"
        time.sleep(.12 if fast else .9)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for text in ('{"do":"scroll",', '"direction":"down"}\n'):
            self.wfile.write(("data: " + json.dumps(dict(choices=[dict(index=0, delta=dict(content=text), finish_reason=None)])) + "\n\n").encode())
            self.wfile.flush()
            time.sleep(.04)
        self.wfile.write(("data: " + json.dumps(dict(choices=[], usage=dict(prompt_tokens=120, completion_tokens=12))) + "\n\ndata: [DONE]\n\n").encode())


server = None
if MODE == "fake":
    server = ThreadingHTTPServer(("127.0.0.1", 0), Endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address, model, count = f"http://127.0.0.1:{server.server_port}/v1", "synthetic", 5
else:
    address, model, count = "http://127.0.0.1:11434/v1", "qwen3:0.6b", 3

said = dict(brain=dict(use="local", model=model, address=address), helper=dict(use="local", model=model, address=address))
if PHASE == "after": said["brain"]["fast"] = True
setup = parts.read(said=said)
# Full planner/tool benchmark is separate; this isolates first-step transport and reasoning.
system = 'You plan one step. Return only {"do":"scroll","direction":"down"} followed by a newline. No explanations.'
goal = "scroll down a little"
raw, steps_out = [], []
try:
    # Load the model before timed trials. Identical warmup in both phases.
    warm = brain.make("helper", system, setup=setup)
    warm.ask('Reply with the word ready.')
    warm.close()
    for n in range(count):
        b = brain.make("brain", system, setup=setup)
        sent.BOOK.begin(goal)
        parser, first, parsed = Steps(), [], []
        started = time.perf_counter()
        def feed(text):
            found = parser.add(text)
            parsed.extend(found)
            if found and not first: first.append(1000 * (time.perf_counter() - started))
        try:
            b.ask('Goal: ' + json.dumps(goal) + '\nWindow: synthetic document, vertical scrollbar.', feed)
            found = parser.end()
            parsed.extend(found)
            if found and not first: first.append(1000 * (time.perf_counter() - started))
            if not first or parsed[0].get("do") != "scroll":
                raise AssertionError(f"No valid first scroll step: {parsed!r}")
            raw.append(round(first[0], 2))
            steps_out.append(parsed[0])
            sent.BOOK.over(goal, "done", "synthetic only", first[0])
        finally:
            b.close()
    print(json.dumps(dict(mode=MODE, phase=PHASE, model=model, n=count, first_step_ms=raw,
                          median_ms=round(statistics.median(raw), 2), max_ms=max(raw), steps=steps_out,
                          wire_effort=[r.get("reasoning_effort") for r in WIRE],
                          task=meter.book.task() if hasattr(meter.book, "task") else None), indent=2))
finally:
    if server: server.shutdown()
