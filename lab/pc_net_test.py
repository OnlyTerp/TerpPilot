"""PCs whose way out is not like the one this was made on: "localhost" that is ::1 first, a company's proxy that stands in a script, a filter that signs the
connections itself, a clock that is wrong, a hotel's Wi-Fi before its sign-in. Everything answers on this PC. Nothing goes out, no model, no window, and nothing is changed.

    python lab/pc_net_test.py"""
from here import SCRATCH                        # noqa: F401  its own folders
import os, socket, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.gettempdir()) / "pc-net-none.toml")
for n in "HTTPS_PROXY HTTP_PROXY ALL_PROXY NO_PROXY https_proxy http_proxy all_proxy no_proxy SSL_CERT_FILE SSL_CERT_DIR".split(): os.environ.pop(n, None)
import brain, choices, line, parts
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class swapped:
    """One thing replaced for a moment."""
    def __init__(self, at, **new): self.at, self.new = at, new
    def __enter__(self): self.old = {k: getattr(self.at, k) for k in self.new}; [setattr(self.at, k, v) for k, v in self.new.items()]
    def __exit__(self, *_): [setattr(self.at, k, v) for k, v in self.old.items()]


def windows(open_at, tried):
    """socket.create_connection as Windows has it for a model server that is only at these addresses: "localhost" is ::1 and then 127.0.0.1, and a closed port takes two seconds."""
    def connect(way, timeout=9, *a, **k):
        for at in ("::1", "127.0.0.1") if way[0] == "localhost" else (way[0],):
            tried.append(at)
            if at in open_at: return Fake(close=lambda: None)
            time.sleep(min(2, timeout))
        raise TimeoutError if timeout < 2 else ConnectionRefusedError
    return connect


def localhost():
    tried = []
    with swapped(socket, create_connection=windows(["127.0.0.1"], tried)):
        t = time.time(); got = parts.nearest("http://localhost:11434/v1"); check("localhost: the address where Ollama is, at once", got == "http://127.0.0.1:11434/v1" and time.time() - t < .4, (got, time.time() - t))
        b = brain.made(dict(use="local", model="x:70b", address="http://localhost:11434/v1", effort="", sees=False, rules="full"), "You plan.", False)
        check("  and the brain is asked there, so no question waits two seconds for ::1", b.client.base_url.host == "127.0.0.1", b.client.base_url); b.kill()
        with swapped(choices, get=lambda *a, **k: dict(data=[dict(id="qwen")])): got = choices.models("http://localhost:11434/v1")
        check("typed on the settings page: the server is found, though ::1 takes its time", got == ["qwen"], got)
    with swapped(socket, create_connection=windows(["::1"], tried)): got = parts.nearest("http://localhost:1234/v1")
    check("a server that is only at ::1 is asked there", got == "http://[::1]:1234/v1" and parts.at_home(dict(address=got)), got)
    with swapped(socket, create_connection=windows([], tried)): got = parts.nearest("http://localhost:1234/v1")
    check("nobody there yet: the usual address", got == "http://127.0.0.1:1234/v1", got); tried.clear()
    with swapped(socket, create_connection=windows([], tried)): got = [parts.nearest(a) for a in ("http://nas:8080/v1", "https://localhost:8443/v1", "http://127.0.0.1:1/v1")]
    check("every other address stays as it is, and nobody knocks there", got == ["http://nas:8080/v1", "https://localhost:8443/v1", "http://127.0.0.1:1/v1"] and not tried, (got, tried))


if __name__ == "__main__":
    for part in (localhost,): part()
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)
