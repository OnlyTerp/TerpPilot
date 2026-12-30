"""What an update asks his model at home before it switches. The new copy's health check has to show that the model can still be asked and read, and that takes a short question: how much the model can read
stays the same, and a slow one takes minutes over the long one. The real renew.Renew.wrong() starts the real doctor.py of two small copies, and a server on this PC counts what it is sent. No model, nothing of his.

    python lab/updatecheck_test.py
"""
from here import ROOT, SCRATCH
import http.server, json, os, subprocess, sys, tempfile, threading
from pathlib import Path
HOME = Path(tempfile.mkdtemp(prefix="updatecheck-", dir=SCRATCH)); os.environ.update(TERPPILOT_SETUP=str(HOME / "setup.toml"), TERPPILOT_DATA=str(HOME / "data"), NO_PROXY="127.0.0.1"); os.environ.pop("TERPPILOT_BRIEF", None)
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32": import native; native.k.GetUserDefaultUILanguage = lambda: 0x409          # for lab/elsewhere.py: the language of Windows
import renew
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Model(http.server.BaseHTTPRequestHandler):
    """Knows "tiny". "odd" gets a page instead of an answer. room: more letters than that are refused, as llama.cpp does."""
    sent, room, cold = [], 200_000, 0          # cold: so many questions get no proper answer, as while a model is being loaded
    def log_message(self, *_): pass
    def answer(self, status, out, kind="application/json"):
        body = out if isinstance(out, bytes) else json.dumps(out).encode()
        self.send_response(status); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.answer(200, dict(data=[dict(id="tiny")])) if self.path == "/v1/models" else self.answer(404, {})
    def do_POST(self):
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); letters = sum(len(m["content"]) for m in asked["messages"])
        self.sent.append((letters, asked["model"], [m["role"] for m in asked["messages"]], sorted(asked)))
        if Model.cold: Model.cold -= 1; return self.answer(200, b"<html>Loading</html>", "text/html")
        if asked["model"] == "odd": return self.answer(200, b"<html>It works!</html>", "text/html")
        if asked["model"] != "tiny": return self.answer(404, dict(error=dict(message="model not found")))
        if letters > self.room: return self.answer(400, dict(error=dict(message="the request exceeds the available context size", type="exceed_context_size_error")))
        self.answer(200, b"data: " + json.dumps(dict(choices=[dict(index=0, delta=dict(content="MANGO"), finish_reason="stop")])).encode() + b"\n\ndata: [DONE]\n\n", "text/event-stream")


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model); threading.Thread(target=server.serve_forever, daemon=True).start()
(HOME / "setup.toml").write_text(f'[brain]\nuse = "local"\naddress = "http://127.0.0.1:{server.server_port}/v1"\nmodel = "tiny"\ncontext = 32768\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n', "utf-8")

# ---- two copies: the real doctor.py without the lines about this PC. All else comes from the program itself ----
WHOLE = Path(ROOT, "doctor.py").read_text("utf-8"); TOP, MAIN = WHOLE.split('if __name__ == "__main__":')
QUIET = f"""sys.path.append({ROOT!r})
for n in "python disk hands rights window room the_way its_parts speech_keys microphone sound".split(): globals()[n] = lambda *a: None
packages, running, ears, usual = lambda: True, lambda: False, lambda s: None, row
def row(name, ok, *a, **k): return usual(name, ok or name == "Windows", *a, **k)
if sys.platform != "win32": import native; native.k.GetUserDefaultUILanguage = lambda: 0x409
"""
LONG_ONLY = QUIET + 'os.environ.pop("TERPPILOT" "_BRIEF", None)\n'          # one that never heard of the short question
OTHER = f"exec(compile(open({str(Path(ROOT, 'brain.py'))!r}, encoding='utf-8').read(), 'brain.py', 'exec'))\nusual = make\ndef make(role, system, setup): return usual(role, system, setup={{role: dict(setup[role], CHANGE)}})\n"


def copy(name, quiet=QUIET, **files):
    src = HOME / name / "src"; src.mkdir(parents=True, exist_ok=True); [f.unlink() for f in src.glob("*.py")]
    top = TOP if quiet is QUIET else TOP.replace("TERPPILOT_BRIEF", "TERPPILOT_NOTHING")
    for f, text in (dict(app="import doctor\n", doctor=top + quiet + 'if __name__ == "__main__":' + MAIN) | files).items(): (src / f"{f}.py").write_text(text, "utf-8")
    return src


def update(quiet=QUIET, **files):
    """What the new copy's check says that the old one's does not, and what the model was sent for it."""
    Model.sent.clear(); return renew.Renew.wrong(object.__new__(renew.Renew), copy("new", quiet, **files), lambda: None), Model.sent[:]


renew.ROOT, renew.python = HOME / "old", lambda name="python": sys.executable
old = copy("old"); LONG, SHORT = 50_000, 1_000
Model.sent.clear(); r = subprocess.run([sys.executable, str(old / "doctor.py"), "--json"], stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=120)
usual = Model.sent[:]; check("the check in the settings, the terminal and setup: the long question, as before", json.loads(r.stdout)["ok"] and len(usual) == 2 and min(x[0] for x in usual) > LONG, (usual, r.stderr[-300:]))
said, sent = update(); check("an update that works goes on", said == "", said)
check("  its model reads a short question", sent and max(x[0] for x in sent) < SHORT, sent)
check("  asked in the same form and just as often, only shorter", [x[1:] for x in sent] == [x[1:] for x in usual], (sent, usual))
check("  and nothing of that stays in this program", "TERPPILOT_BRIEF" not in os.environ)

# ---- what an update still has to notice ----
said, sent = update(app="import doctor\nx = (\n"); check("the new one does not start: refused, and the model is not asked", "SyntaxError" in said and not sent, (said, sent))
said, sent = update(app="import doctor, gone_part\n"); check("a part is missing: refused", said == "ModuleNotFoundError: No module named 'gone_part'" and not sent, (said, sent))
for what, change, seen in (("asks for a model that is not there", 'model="other"', "Brain, tiny, "), ("goes to the wrong place", 'address="http://127.0.0.1:9/v1"', "Brain, tiny, "), ("cannot read the answer", 'model="odd"', "Brain, tiny, ")):
    said, sent = update(brain=OTHER.replace("CHANGE", change)); check(f"the new code {what}: refused", said.startswith(seen) and sent and max(x[0] for x in sent) < SHORT, (said, sent))

Model.cold = 1; said, sent = update(); check("a model that is still being loaded when the new one asks: asked again, and not refused", said == "" and not Model.cold and len(sent) > 4, (said, sent)); Model.cold = 0

# ---- versions that do not know the short question, and a model with little room, which is no fault of an update ----
said, sent = update(LONG_ONLY); check("a version that only has the long question still gets through", said == "" and len(sent) == 2 and min(x[0] for x in sent) > LONG, (said, sent))
Model.room = 20_000
said, sent = update(); check("little room: the update goes on", said == "", said)
said, sent = update(brain=OTHER.replace("CHANGE", 'model="other"')); check("  but not when the new code is at fault: the old one is asked the short question too, and shows that", said.startswith("Brain, tiny, ") and max(x[0] for x in sent) < SHORT, (said, sent))
said, sent = update(LONG_ONLY); check("  also when the new one can only ask the long question: this one is asked the same", said == "" and len(sent) == 2 and min(x[0] for x in sent) > LONG, (said, sent))
print(f"\n{good} of {good + bad}"); server.shutdown()
sys.exit(bool(bad))
