"""T3 Code ended the hard way and its file is still there: nobody is asked at its old port, which takes Windows two seconds each time. While there is any doubt, the port is asked.
A folder like the one of T3 Code and a server that answers like its own. The real T3 Code is neither started nor asked.

    python lab/t3_gone_test.py
"""
import json, os, shutil, subprocess, sys, tempfile, threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType, SimpleNamespace as Fake
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32":          # for lab/elsewhere.py: how it reads the settings of T3 Code, of which there are none here
    import agent_connect
    agent_connect.link_files = sys.modules["agent_connect.link_files"] = ModuleType("agent_connect.link_files")
    agent_connect.link_files.read, agent_connect.link_files.FileError = lambda path: None, type("FileError", (Exception,), {})
import agent_connect.adapters.t3 as T
from agent_connect.core import ConnectError
from agent_connect.hub import Hub
HOME = Path(tempfile.mkdtemp(prefix="t3gone-")); FILE = HOME / "userdata" / "server-runtime.json"; FILE.parent.mkdir(); good = bad = 0; N = Counter()
CLOSED = "NotOpen: t3: T3 Code is not open"; THREAD = dict(id="a1", _binding=["a1"])


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class Server(BaseHTTPRequestHandler):
    def do_GET(self): b = json.dumps(dict(projects=[], threads=[dict(id="a1", title="Login")])).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *_): pass


class Asked(T.http.client.HTTPConnection):
    def connect(self): N["port"] += 1; super().connect()


def command(self, *args, **_): N["command"] += 1; return dict(token="made up", sessionId="s1")


def says(what):
    N.clear()
    try: got = what()
    except ConnectError as e: return f"{type(e).__name__}: {e}"
    return [r["id"] for r in got] if isinstance(got, list) else got


def written(**more): FILE.write_text(json.dumps(dict(version=1, port=PORT, serverVersion="0.1.18", **more)), "utf-8")


def gone():
    written(pid=DEAD.pid); ad = T.T3Adapter(str(HOME))
    for name, what in dict(list=ad.list, send=lambda: ad.send(THREAD, "hi"), read=lambda: ad.read(THREAD), projects=ad.projects, show=lambda: ad.show(THREAD), new=lambda: ad.new("hi", cwd="p1"), runtime_key=ad.runtime_key).items():
        said = says(what); check(f"it is gone, {name}: said at once, no port asked and no command started", said == CLOSED and not N, (said, N))
    other = Fake(list=lambda limit: [dict(id="c1")]); N.clear(); got = {a["app"]: a for a in Hub(dict(t3=ad, claude=other)).list()}
    check("all apps are asked: the others answer, and T3 Code counts as closed, not as one that could not be reached", got["claude"]["ok"] and (got["t3"]["ok"], got["t3"]["why"]) == (False, "T3 Code is not open") and not N, (got, N))


def ends_while_in_use():
    p = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE); written(pid=p.pid); ad = T.T3Adapter(str(HOME))
    first = says(ad.list), dict(N); p.kill(); p.wait(); then = says(ad.list), dict(N); p.stdin.close()
    check("it ends while TerpPilot is connected: the next request knows", first == (["a1"], dict(port=1, command=1)) and then == (CLOSED, {}), (first, then))
    FILE.write_text('{"version":1,"pid":', "utf-8"); half = says(ad.list); written(pid=os.getpid())
    check("it starts again: a file that is not finished yet counts as closed, and then it is there, with a new sign-in", half == CLOSED and says(ad.list) == ["a1"] and N == dict(port=1, command=1), (half, N))


def in_doubt():
    listed = lambda: (says(T.T3Adapter(str(HOME)).list), N["port"])
    for name, more in {"no process id": {}, "process id 0": dict(pid=0), "an empty one": dict(pid=None), "a negative one": dict(pid=-4), "one that no PC has": dict(pid=1 << 40)}.items():
        written(**more); got = listed(); check(f"{name} in the file: its port is asked", got == (["a1"], 1), got)
    written(pid=DEAD.pid)
    with patch("psutil.pid_exists", side_effect=PermissionError(13, "Access is denied")): got = listed(); check("Windows does not say whether it runs: its port is asked", got == (["a1"], 1), got)
    (FILE.parent / "server-owner-machines").mkdir(); got = listed(); (FILE.parent / "server-owner-machines").rmdir()
    check("its server runs in WSL, where numbers of processes are others: its port is asked", got == (["a1"], 1), got)
    server.shutdown(); server.server_close(); written(pid=os.getpid()); got = listed()
    check("its number belongs to another program now: its port is asked, and it is closed", got == (CLOSED, 1), got)


def starts_again():
    """The server that TerpPilot starts itself leaves its file at every exit. That must not keep the next one from starting."""
    class Begun(Exception): pass
    def begun(*_): raise Begun
    exe = HOME / "bin" / "t3.exe"; exe.parent.mkdir(); exe.write_bytes(b"MZ")
    def start(pid):
        written(pid=pid); ad = T.T3Adapter(str(HOME))
        with patch.object(ad, "_command", lambda: str(exe)), patch.dict(sys.modules, win32job=Fake(CreateJobObject=begun)):
            try: ad._standalone(lambda: None)
            except Begun: return "begins"
            except ConnectError as e: return str(e)
    got = start(DEAD.pid); check("the one before it is gone and left its file: a new server is started", got == "begins", got)
    got = start(os.getpid()); check("  but not beside one that runs", got == "A T3 Code server may already be starting.", got)
    shutil.rmtree(exe.parent)


DEAD = subprocess.Popen([sys.executable, "-c", ""]); DEAD.wait()          # kept, so that Windows gives its number to nobody else
server = ThreadingHTTPServer(("127.0.0.1", 0), Server); PORT = server.server_address[1]; threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    with patch.object(T.http.client, "HTTPConnection", Asked), patch.object(T.T3Adapter, "_t3", command): gone(); ends_while_in_use(); starts_again(); in_doubt()
finally: shutil.rmtree(HOME, ignore_errors=True)
print(f"{good} good, {bad} bad"); sys.exit(bool(bad))
