"""The first minute on a PC that has never seen TerpPilot: the app opens, sees a window, types into it and reads it back. No model is needed.

    python lab/first_run.py                  for a throwaway PC. It switches "let other agents use this PC" on, and opens Notepad
    python lab/first_run.py --signed-out     set up for Claude and ChatGPT, but nobody has signed in yet: what needs no model works, and the rest says which sign-in is missing
"""
import contextlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEEN, DATA = ROOT / "seen", ROOT / "data"
sys.path.insert(0, str(ROOT / "src"))
good = []


def check(name, ok, note=""):
    good.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {str(note)[:600]}", flush=True)


def ask(*words):
    r = subprocess.run([sys.executable, str(ROOT / "src/terppilot.py"), *words], capture_output=True, text=True, encoding="utf-8", timeout=90)
    return (r.stdout + r.stderr).strip()


def picture(name):
    from PIL import ImageGrab
    SEEN.mkdir(exist_ok=True)
    try:
        ImageGrab.grab(all_screens=True).save(SEEN / f"{name}.png")
    except OSError as e:
        print("no picture:", e)


class Nobody(BaseHTTPRequestHandler):
    """Stands in for a model. It says ok to everything, which is enough for an app that is only used from outside."""

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for d in (dict(delta=dict(content="ok"), finish_reason=None), dict(delta={}, finish_reason="stop")):
            self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, **d)])).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *_):
        pass


@contextlib.contextmanager
def running(name, **env):
    """The real app, from start to closed. Gives what it answered first."""
    out, t, said = SEEN / f"{name}.txt", time.perf_counter(), ""
    app = subprocess.Popen([sys.executable, str(ROOT / "src/app.py")], stdout=open(out, "w"), stderr=subprocess.STDOUT, env=dict(os.environ, **env))
    try:
        while time.perf_counter() - t < 90 and app.poll() is None:
            said = ask("look")
            if not said.startswith("off.") and not said.endswith("still starting."):
                break
            time.sleep(1)
        print(f"{name}: {time.perf_counter() - t:.1f} s until {said[:120]!r}", flush=True)
        time.sleep(3)
        yield said
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(app.pid)], capture_output=True)
        print(out.read_text("utf-8", "replace")[-2000:], flush=True)


def main():
    DATA.mkdir(exist_ok=True)
    import outside
    (DATA / "settings.json").write_text(json.dumps(dict(agents=True)), "utf-8")
    outside.key(DATA, True)
    import callers
    outside.trust(DATA, callers.of(os.getpid()))            # this test starts terppilot.py, so it is the program that somebody would have to let in
    if "--signed-out" in sys.argv:
        with running("signed-out") as said:
            picture("signed-out")
            check("it opens before anybody has signed in", said.startswith("done."), said)
            said = ask("task", "Write a limerick about a river")
            check("and asks for the sign-in when something needs a model", "Sign in to" in said, said)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Nobody)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    setup = SEEN / "setup.toml"
    setup.write_text(f'[brain]\nuse = "local"\naddress = "http://127.0.0.1:{server.server_port}/v1"\nmodel = "nobody"\n[voice]\nuse = "none"\n', "utf-8")
    with running("app", TERPPILOT_SETUP=str(setup)) as said:
        check("it opens and answers", said and not said.startswith(("off.", "busy")), said)
        picture("open")
        import comtypes.client
        comtypes.client.CreateObject("Shell.Application").MinimizeAll()         # an empty desktop, on this throwaway PC
        time.sleep(2)
        before, still = re.search('Window: "(.*?)"', said), re.search('Window: "(.*?)"', ask("look"))
        if before and not still:                # a program goes on in the window that it looked at last
            print("SKIP  a press on an empty desktop:", before[1], "was looked at before, so the press would go there")
        elif still:
            print("SKIP  a press on an empty desktop:", still[1], "cannot be minimized")
        else:
            said = ask("act", "click", "Save")
            check("a press on an empty desktop: there is no window", "no window is open in front" in said, said)
        said = ask("act", "open", "Notepad")
        check("another program can open one there", "notepad" in said.lower() and "ran" in said, said)
        time.sleep(4)
        said = ask("look", "--window", "Notepad")
        check("it sees Notepad", "notepad" in said.lower(), said)
        said = ask("act", json.dumps([dict(do="type", text="Hello from a clean PC")]), "--window", "Notepad")
        check("it types", "Hello from a clean PC" in said, said)
        said = ask("look", "--window", "Notepad")
        check("it reads that back", "Hello from a clean PC" in said, said)
        picture("typed")
        subprocess.run(["taskkill", "/F", "/IM", "notepad.exe"], capture_output=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    (ROOT / "seen").mkdir(exist_ok=True)
    main()
    print(f"{sum(good)}/{len(good)}")
    sys.exit(0 if good and all(good) else 1)
