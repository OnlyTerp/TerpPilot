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


def script():
    """A company's PC: Windows has no proxy of its own, only the address of a script that names one. Windows itself fetches and runs it here."""
    import http.server, winreg
    slow, asked = [0], []
    class Pac(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            asked.append(self.path); time.sleep(slow[0])
            d = ('function FindProxyForURL(url, host) { return host == "straight.example" ? "DIRECT" : "PROXY 127.0.0.1:%d; PROXY second.example:81; DIRECT"; }' % at).encode()
            self.send_response(200); self.send_header("Content-Type", "application/x-ns-proxy-autoconfig"); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
    gate = socket.create_server(("127.0.0.1", 0)); at = gate.getsockname()[1]
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pac); threading.Thread(target=web.serve_forever, daemon=True).start()
    says = dict(ProxyEnable=0, AutoConfigURL=f"http://127.0.0.1:{web.server_port}/proxy.pac")
    def value(key, name):
        if name not in says: raise FileNotFoundError(name)
        return says[name], 1
    os.environ["PC_NET_KEY"] = "none"
    with swapped(winreg, OpenKey=lambda *a, **k: Fake(Close=lambda: None), QueryValueEx=value):
        way = f"http://127.0.0.1:{at}"
        check("the script names a proxy: Claude Code is told that one", parts.way_out().get("HTTPS_PROXY") == way, parts.way_out())
        check("  whether Claude is there is asked at that proxy, so the start goes on", parts.door("api.anthropic.com", 443) == ("127.0.0.1", at) and line.reaches("api.anthropic.com", 443, 1), parts.door("api.anthropic.com", 443))
        for b in (brain.AnthropicBrain("claude-x", "You plan.", "PC_NET_KEY"), brain.OpenBrain("x", "You plan.", "https://openrouter.ai/api/v1", "PC_NET_KEY")):
            got = [t._pool._proxy_url for t in b.client._client._mounts.values() if t]; check(f"  and {b.where if hasattr(b, 'where') else 'Anthropic'} with a key goes through it", got and got[0].port == at, got); b.kill()
        n = len(asked); parts.door("api.anthropic.com", 443); check("  the script is not run for every look", len(asked) == n, asked)
        check("a host it lets through goes straight there, and so does this PC", parts.door("straight.example", 443) == ("straight.example", 443) and parts.proxy("127.0.0.1", 80) == "", parts.door("straight.example", 443))
        parts.KEPT.clear(); slow[0] = 5; says["AutoConfigURL"] += "?home"
        with swapped(parts, RUN=.5): t = time.time(); got = parts.door("api.anthropic.com", 443); check("the script cannot be reached: straight there, and nobody waits long", got == ("api.anthropic.com", 443) and time.time() - t < 2, (got, time.time() - t))
        parts.KEPT.clear(); slow[0] = 0; gate.close(); check("the proxy it names is gone: Claude Code is not told", parts.way_out() == {}, parts.way_out())
        says.clear(); parts.KEPT.clear(); check("no script: nothing of all this", parts.way_out() == {} and parts.door("x.example", 443) == ("x.example", 443))
    web.shutdown()


def signed():
    """A virus scanner or a company that looks into connections and signs them itself. Its certificate is in Windows, and in no list that came with a library."""
    import ssl
    read = []
    class Trust(ssl.SSLContext):
        def load_default_certs(self, *a): read.append(self); return ssl.SSLContext.load_default_certs(self, *a)
        def broken(self, *a): raise ssl.SSLError("nested asn1 error")
    import httpx
    os.environ["PC_NET_KEY"], real = "none", httpx.create_ssl_context
    def context(*a, **k): c = real(*a, **k); c.__class__ = Trust; return c
    makes = lambda: (brain.AnthropicBrain("claude-x", "You plan.", "PC_NET_KEY"), brain.OpenBrain("x", "You plan.", "https://openrouter.ai/api/v1", "PC_NET_KEY"))
    with swapped(httpx, create_ssl_context=context):
        for name, b in zip(("Anthropic", "OpenRouter"), makes()):
            its = b.client._client._transport._pool._ssl_context
            check(f"{name} with a key: what Windows trusts counts, beside the library's own list, and it is checked as strictly", its in read and its.verify_mode == ssl.CERT_REQUIRED and its.check_hostname and its.cert_store_stats()["x509_ca"] > 50, (read, its)); b.kill()
    with swapped(Trust, load_default_certs=Trust.broken), swapped(httpx, create_ssl_context=context):
        got = [b.client._client._transport._pool._ssl_context.cert_store_stats()["x509_ca"] > 50 for b in makes()]
    check("a broken certificate in Windows: their own list, as before", got == [True, True], got)


if __name__ == "__main__":
    for part in (localhost, script, signed): part()
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)
