"""Setting up with a model on his own PC: the card, and what is said and offered while no server has a model yet. The servers are pretend ones on this PC. Nothing is installed,
started or downloaded, and no real setup file is touched.

    python lab/homemodel_test.py [part ...]      parts: graphics
"""
import builtins, json, os, sys, tempfile, threading, types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
HOME = Path(tempfile.mkdtemp()); os.environ["TERPPILOT_SETUP"] = str(HOME / "setup.toml")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import configure
good = []; said = []; asked = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Pretend(BaseHTTPRequestHandler):
    """A model server. `plan` holds what it says at each path (a function is given what was sent), `got` what came in."""
    protocol_version = "HTTP/1.1"
    def log_message(self, *_): pass
    def do_GET(self, sent=None):
        self.got.append((self.path, sent)); out = self.plan.get(self.path)
        if callable(out): out = out(sent)
        if isinstance(out, bytes): self.wfile.write(out); self.close_connection = True; return            # raw, also what is no HTTP at all
        body = json.dumps(out if out is not None else dict(error="not found")).encode(); self.send_response(200 if out is not None else 404); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self): self.do_GET(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))


def serve(plan):
    kind = type("P", (Pretend,), dict(plan=plan, got=[])); s = ThreadingHTTPServer(("127.0.0.1", 0), kind); s.got, s.port = kind.got, s.server_port; s.at = f"http://127.0.0.1:{s.port}/v1"
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s


def go(*answer, address="", model="", yes=False):
    """What local() makes of it, with these answers. The exit, if it stops."""
    answer = list(answer); said.clear(), asked.clear()
    def ask(question=""):
        asked.append(question)
        if not answer: raise EOFError
        return answer.pop(0)
    real, builtins.input = builtins.input, ask; configure.print = lambda *a, **k: said.append(" ".join(map(str, a)))
    try: return configure.local(types.SimpleNamespace(address=address, model=model, yes=yes))
    except (SystemExit, EOFError) as e: return e
    finally: builtins.input = real


def heard(*words): return all(any(w in x for x in said) for w in words)


CARDS = configure.cards, configure.card, configure.others
def machine(cards=(), others=()): configure.cards, configure.others = lambda: list(cards), lambda: list(others)


def ollama(have, more=None):
    """An Ollama with these models: name to GB."""
    plan = {"/v1/models": lambda _: dict(data=[dict(id=m) for m in have]), "/api/version": dict(version="0.30.0"), "/api/tags": lambda _: dict(models=[dict(name=m, size=gb * 1e9) for m, gb in have.items()]),
            "/api/show": dict(capabilities=["completion"]), "/api/create": dict(status="success"), **(more or {})}
    s = serve(plan); configure.SERVERS = (("Ollama", s.port),); return s


def graphics():
    def smi(out):
        def run(*a, **k):
            if out is None: raise FileNotFoundError
            return types.SimpleNamespace(stdout=out)
        return run
    real = configure.subprocess; configure.cards, configure.card, configure.others = CARDS
    try:
        for name, out, each, one in (("no NVIDIA card", None, [], 0), ("one", "24564\n", [24], 24), ("two, the small one first", "8188\n24564\n", [8, 24], 24), ("one that does not say", "[N/A]\n", [], 0), ("the driver is broken", "NVIDIA-SMI has failed\n", [], 0)):
            configure.subprocess = types.SimpleNamespace(run=smi(out), TimeoutExpired=real.TimeoutExpired); check(f"cards: {name}", (configure.cards(), configure.card()) == (each, one), (configure.cards(), configure.card()))
    finally: configure.subprocess = real
    G = 2 ** 30; rows = [dict(DriverDesc="Intel(R) UHD Graphics 770", **{"HardwareInformation.qwMemorySize": G // 8}), dict(DriverDesc="NVIDIA GeForce RTX 4090", **{"HardwareInformation.qwMemorySize": 24 * G}), None,
                         dict(DriverDesc="AMD Radeon RX 7900 XTX", **{"HardwareInformation.qwMemorySize": (24 * G - 2 ** 24).to_bytes(8, "little")}), dict(DriverDesc="Intel(R) Arc(TM) A770 Graphics"), dict(DriverDesc="Microsoft Remote Display Adapter")]
    class Key:
        def __init__(s, row): s.row = row
        def __enter__(s): return s.row
        def __exit__(s, *_): pass
    def opened(_, path):
        row = dict(enumerate(rows)).get(int(path[-4:]))
        if row is None: raise FileNotFoundError
        return Key(row)
    def value(row, name):
        if name not in row: raise FileNotFoundError
        return row[name], 11
    was = sys.modules.get("winreg"); sys.modules["winreg"] = types.SimpleNamespace(HKEY_LOCAL_MACHINE=0, OpenKey=opened, QueryValueEx=value)
    try: got = configure.others()
    finally: sys.modules.pop("winreg"); sys.modules.update({"winreg": was} if was else {})
    check("AMD's and Intel's cards, the biggest first, and no memory where Windows does not say", got == [("AMD Radeon RX 7900 XTX", 24), ("Intel(R) UHD Graphics 770", 0), ("Intel(R) Arc(TM) A770 Graphics", None)], got)
    s = ollama({"big:27b": 18, "small:4b": 3}); machine([12, 12]); r = go("1")
    check("two cards of 12 GB hold what one does not", isinstance(r, dict) and not heard("Too big") and not heard("does not fit"), (r, said)); machine([8, 8]); go("1")
    check("  and what is too big for both is called that", heard("Too big for your 2 cards with 16 GB together", "does not fit into your 2 cards"), said); s.shutdown()


if __name__ == "__main__":
    for part in [globals()[n] for n in sys.argv[1:] if n in globals()] or (graphics,): part()
    print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
