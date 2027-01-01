"""A server with several addresses of which some lead nowhere: which ones are tried, in which order, and that everything else about a request is as with one address. Servers on this PC play all of them, and nothing goes out.
The clock in here only moves while somebody waits for an address, so the seconds are exact on every PC.

    python lab/reach_test.py
"""
from here import ROOT, SCRATCH
import contextlib, datetime, http.server, json, os, selectors, socket, ssl, sys, tempfile, threading, time, urllib.request
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT]; sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32": import native; native.k.GetUserDefaultUILanguage = lambda: 0x409          # for lab/elsewhere.py: the language of Windows
for n in "HTTPS_PROXY HTTP_PROXY ALL_PROXY NO_PROXY https_proxy http_proxy all_proxy no_proxy".split(): os.environ.pop(n, None)
import agenda, parts, reach, sites, weather
HOME = Path(tempfile.mkdtemp(prefix="reach-", dir=SCRATCH)); good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


# ---- the world: which address leads where, a clock, and what was tried ----
DEAD, REFUSES, MISSING = "dead", "refuses", "missing"          # says nothing at all, says no at once, and a kind of address that this PC does not have. A number: seconds until it answers
world, names, tried, made, looked, hold = {}, {}, [], [], [], threading.Event()


class Clock:
    now = 1000.0
    monotonic = staticmethod(lambda: Clock.now)


class Wire(socket.socket):
    def __init__(self, family=socket.AF_INET, kind=socket.SOCK_STREAM, proto=0, fileno=None):
        if fileno is None and family == socket.AF_INET6 and world.get("::") == MISSING: raise OSError(10047, "no such kind")
        super().__init__(socket.AF_INET, kind, proto, fileno)          # so that it runs without IPv6 as well
        if fileno is None: made.append(self)
    def connect(self, at):
        tried.append(at[0]); how = world.get(at[0], 0)
        if how == REFUSES: raise ConnectionRefusedError(10061, "no")
        self.there = float("inf") if how == DEAD else Clock.now + how
        if how == DEAD: raise BlockingIOError
        super().connect(("127.0.0.1", at[1]))


class Look(selectors.DefaultSelector):
    def select(self, wait=None):
        """Nobody waits in here: the clock goes on to when the next address answers, or to the end of the wait."""
        if hold.is_set(): time.sleep(.02); return []
        end, soon = Clock.now + wait, min(key.fileobj.there for key in self.get_map().values()); Clock.now = max(Clock.now, min(end, soon))
        return [x for x in super().select(5) if x[0].fileobj.there <= Clock.now] if soon <= Clock.now else []


def look(name, port, *a, **k):
    looked.append(name); ips = names[name]
    return [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, port, 0, 0)) if ":" in ip else (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port)) for ip in ips]


stand = Fake(**{k: getattr(socket, k) for k in dir(socket) if not k.startswith("__")}); stand.socket, stand.getaddrinfo = Wire, look
reach.socket = sites.socket = stand; sites.time = reach.time = Clock          # one clock for both: on a PC that was only just started its own is behind the made-up one
reach.selectors = Fake(DefaultSelector=Look, EVENT_WRITE=selectors.EVENT_WRITE)


def fresh(**ips):
    world.clear(); tried.clear(); made.clear(); looked.clear(); world.update({k.replace("_", "."): v for k, v in ips.items()})


# ---- the addresses alone ----
gate = socket.create_server(("127.0.0.1", 0), backlog=100); PORT = gate.getsockname()[1]
A, B, C, D = "93.184.215.1", "93.184.215.2", "93.184.215.3", "93.184.215.4"
X, Y, Z = "2606:4700::1", "2606:4700::2", "2606:4700::3"


def go(ips, how, wait=5, left=float("inf")):
    """(who answered or what went wrong, which ones were tried, after how many seconds, are all the others closed)"""
    fresh(); world.update(how); names["x"] = ips; start = Clock.now; s = None
    try: s = reach.first(look("x", PORT), wait, start + left); who = tried[made.index(s)]
    except OSError as e: who = type(e).__name__
    out = who, tried[:], round(Clock.now - start, 3), all(m.fileno() == -1 for m in made if m is not s)
    s and s.close(); return out


for name, ips, how, want in [
    ("all is well: one connection", [A, B], {}, (A, [A], 0)),
    ("it answers after 0.2 seconds: still only one", [A, B], {A: .2}, (A, [A], .2)),
    ("the first one is dead: the second a moment later", [A, B], {A: DEAD}, (B, [A, B], .25)),
    ("two of three are dead", [A, B, C], {A: DEAD, B: DEAD}, (C, [A, B, C], .5)),
    ("all are dead: over long before one after the other would be", [A, B, C], {A: DEAD, B: DEAD, C: DEAD}, ("TimeoutError", [A, B, C], 5.5)),
    ("the only one is dead: after its own time, as ever", [A], {A: DEAD}, ("TimeoutError", [A], 5)),
    ("the first one is slow, the second dead: the first is still used", [A, B], {A: 3, B: DEAD}, (A, [A, B], 3)),
    ("the first one is slow, the second quick: the second", [A, B], {A: 3}, (B, [A, B], .25)),
    ("the first one refuses: the second at once", [A, B], {A: REFUSES}, (B, [A, B], 0)),
    ("one is dead, the next refuses: no wait for the third", [A, B, C], {A: DEAD, B: REFUSES}, (C, [A, B, C], .25)),
    ("all refuse", [A, B], {A: REFUSES, B: REFUSES}, ("ConnectionRefusedError", [A, B], 0)),
    ("it says what the last one said: nothing", [A, B], {A: REFUSES, B: DEAD}, ("TimeoutError", [A, B], 5)),
    ("  or no", [A, B], {A: DEAD, B: REFUSES}, ("ConnectionRefusedError", [A, B], 5)),
    ("only addresses of the new kind", [X, Y], {X: DEAD}, (Y, [X, Y], .25)),
    ("only old ones", [A], {}, (A, [A], 0)),
    ("the whole new kind leads nowhere: the old one is second", [X, Y, Z, A], {X: DEAD, Y: DEAD, Z: DEAD}, (A, [X, A], .25)),
    ("a PC without the new kind", [X, A], {"::": MISSING}, (A, [A], 0)),
]: got = go(ips, how); check(name, got == (*want, True), got)
got = go([A, B, C, D], dict.fromkeys((A, B, C, D), DEAD), left=.6); check("the time for all of it runs out: it ends then, and no further one is tried", got == ("TimeoutError", [A, B, C], .6, True), got)
got = go([A, B], {A: DEAD, B: DEAD}, left=2); check("  and no address gets longer than that", got == ("TimeoutError", [A, B], 2, True), got)


class Halt(BaseException): pass
def halt(self, wait=None): raise Halt
fresh(); world.update({A: DEAD}); names["x"] = [A, B]; Look.select, was = halt, Look.select
try: reach.first(look("x", PORT), 5); got = "went on"
except Halt: got = "ended"
Look.select = was; check("ended from outside while it tries: nothing stays open", got == "ended" and made and all(m.fileno() == -1 for m in made), (got, made)); gate.close()

reach.selectors, reach.time = selectors, time          # and once with the real ones, on this PC
class Real(socket.socket):
    def connect(self, at): tried.append(at[1]); super().connect(("127.0.0.1", at[1]))
stand.socket = Real; tried.clear(); gate = socket.create_server(("127.0.0.1", 0)); shut = socket.create_server(("127.0.0.1", 0)); no, yes = shut.getsockname()[1], gate.getsockname()[1]; shut.close()
row = lambda port: (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port)); s = reach.first([row(no), row(yes)], 5); s.settimeout(5); other = gate.accept()[0]; s.sendall(b"hello"); check("a real port that is closed and one that is open", other.recv(9) == b"hello" and tried == [no, yes], tried); s.close(); other.close()
try: reach.first([row(no)], 5); got = None
except OSError as e: got = e
check("  a closed one alone is refused, by that name", isinstance(got, ConnectionRefusedError), got); gate.close(); stand.socket, reach.selectors, reach.time = Wire, Fake(DefaultSelector=Look, EVENT_WRITE=selectors.EVENT_WRITE), Clock


# ---- whole requests, with real encryption ----
def certificates(at, host):
    """A made-up authority, and what it signed for this one name."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as form
    from cryptography.hazmat.primitives.asymmetric import ec
    now, day, keys = datetime.datetime.now(datetime.timezone.utc), datetime.timedelta(days=1), [ec.generate_private_key(ec.SECP256R1()) for _ in range(2)]; name = lambda x: x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, x)])
    new = lambda who, key: x509.CertificateBuilder().subject_name(name(who)).issuer_name(name("reach test")).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now - day).not_valid_after(now + day)
    use = dict.fromkeys("digital_signature content_commitment key_encipherment data_encipherment key_agreement encipher_only decipher_only".split(), False)
    ca = new("reach test", keys[0]).add_extension(x509.BasicConstraints(True, None), True).add_extension(x509.SubjectKeyIdentifier.from_public_key(keys[0].public_key()), False).add_extension(x509.KeyUsage(key_cert_sign=True, crl_sign=True, **use), True).sign(keys[0], hashes.SHA256())
    own = new(host, keys[1]).add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), False).add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(keys[0].public_key()), False).sign(keys[0], hashes.SHA256())
    (at / "ca.pem").write_bytes(ca.public_bytes(form.Encoding.PEM)); (at / "own.pem").write_bytes(keys[1].private_bytes(form.Encoding.PEM, form.PrivateFormat.PKCS8, form.NoEncryption()) + own.public_bytes(form.Encoding.PEM))


hits, lines, NAME = [], [], "service.example"
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def any(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)); hits.append((self.command, self.path, self.headers["Host"], body))
        if self.path == "/breaks": self.connection.close(); return
        out = b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR\r\n" if self.path.endswith(".ics") else b'{"n": 1}'
        self.send_response(502 if self.command == "CONNECT" else 200); self.send_header("Content-Length", str(len(out))); self.end_headers()
        with contextlib.suppress(OSError): self.wfile.write(out)
    do_GET = do_POST = do_CONNECT = any
class Web(http.server.ThreadingHTTPServer):
    daemon_threads = True
    def get_request(self): got = super().get_request(); lines.append(1); return got
    def handle_error(self, *a): pass
certificates(HOME, NAME); os.environ["SSL_CERT_FILE"] = str(HOME / "ca.pem"); safe, plain = Web(("127.0.0.1", 0), Site), Web(("127.0.0.1", 0), Site)
tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(HOME / "own.pem"); safe.socket = tls.wrap_socket(safe.socket, server_side=True, do_handshake_on_connect=False)
for w in safe, plain: threading.Thread(target=w.serve_forever, daemon=True).start()
S, P = safe.server_port, plain.server_port


def ask(do, **how):
    hits.clear(); lines.clear(); fresh(); world.update(how.pop("world", {})); names.update(how)
    try: return do()
    except Exception as e: return e


ADDON, HOUSE = {NAME: {}}, {"home": dict(address="REACH_HOME_URL")}
sky, note = (lambda: weather.ask(f"https://{NAME}:{S}/sky", q=1)), {"text": "once"}
def fetch(path, **k):
    real, sites.http.client.HTTPSConnection.default_port = sites.once, 443
    sites.once = lambda site, name, port, *a: real(site, name, S, *a)          # the server of this test is not at port 443
    try: return sites.fetch(ADDON, f"https://{NAME}{path}", None, k.get("send"), "", lambda *a: True)
    finally: sites.once = real
def feed():
    f = agenda.Feed(f"https://{NAME}:{S}/mine.ics", NAME, ""); f.read()
    if f.wrong: raise OSError(f.wrong)
    return f.cal


parts.scripted = lambda host, port=443: ""
for name, do, path, each in ("the weather", sky, "/sky?q=1", weather.WAIT), ("a calendar", feed, "/mine.ics", 8), ("an add-on's site", lambda: fetch("/x"), "/x", sites.REACH):
    r = ask(do, **{NAME: [A, B]}); check(f"{name}, all is well: one address, one connection, one request", not isinstance(r, Exception) and tried == [A] and len(lines) == len(hits) == 1, (r, tried, lines, hits))
    r = ask(do, **{NAME: [X, A]}, world={X: DEAD}); check("  the first address is dead: it comes through the second, and the request goes out once", not isinstance(r, Exception) and tried == [X, A] and len(lines) == 1 and [h[:2] for h in hits] == [("GET", path)] and hits[0][2].split(":")[0] == NAME, (r, tried, lines, hits))
    check("  the name is looked up once, and the dead line is closed", looked == [NAME] and made[0].fileno() == -1, (looked, made))
    start = Clock.now; r = ask(do, **{NAME: [X, A]}, world={X: DEAD, A: DEAD}); check("  both are dead: it fails, and no later than one after the other", isinstance(r, Exception) and tried == [X, A] and not hits and Clock.now - start < 2 * each, (r, tried, Clock.now - start))
    was, names["wrong.example"] = NAME, [A, B]; NAME = "wrong.example"; ADDON[NAME] = {}; r = ask(do, **{NAME: [X, A, B]}, world={X: DEAD}); NAME = was
    check("  a certificate for another name: refused, nothing is asked, and no further address is tried with it", isinstance(r, Exception) and not hits and len(lines) == 1 and tried == [X, A], (r, tried, lines, hits))

# ---- a proxy ----
for name, do, first in ("https", sky, "CONNECT"), ("http", lambda: weather.ask("http://far.example/sky"), "GET"):
    parts.scripted = lambda host, port=443: f"http://proxy.example:{P}"
    r = ask(do, **{"proxy.example": [C, D], NAME: [A], "far.example": [A]}, world={C: DEAD}); check(f"through a proxy, {name}: its own addresses are tried, it is asked once, and the site itself never", tried == [C, D] and looked == ["proxy.example"] and [h[0] for h in hits] == [first], (r, tried, looked, hits))
    r = ask(do, **{"proxy.example": [C, D], NAME: [A], "far.example": [A]}, world={C: DEAD, D: DEAD}); check("  it does not answer: nothing goes there past it", isinstance(r, OSError) and tried == [C, D] and looked == ["proxy.example"] and not hits, (r, tried, looked, hits))
parts.scripted = lambda host, port=443: ""

# ---- what an add-on sends, and where it may go ----
r = ask(lambda: fetch("/x", send=note), **{NAME: [X, A]}, world={X: DEAD}); check("what an add-on sends goes out once, on the line that was there first", r.status == 200 and len(lines) == 1 and [(h[0], json.loads(h[3])) for h in hits] == [("POST", note)], (r, lines, hits))
r = ask(lambda: fetch("/x", send=note), **{NAME: [A, B]}, world={A: 3, B: .5}); check("  also when two answer", tried == [A, B] and [h[0] for h in hits] == ["POST"] and len([m for m in made if m.fileno() != -1]) == 0, (r, tried, hits))
r = ask(lambda: fetch("/breaks", send=note), **{NAME: [A, B]}); check("  it breaks off after that: not sent again, and he hears that nobody knows", isinstance(r, sites.Failed) and "not known whether" in str(r) and len(hits) == 1 and tried == [A], (r, tried, hits))
for name, ips in ("beside a good one", [A, "192.168.1.1"]), ("  before it", ["192.168.1.1", A]), ("  beside a dead one", [X, "10.0.0.5"]), ("  of the new kind", [A, "fd00::1"]):
    r = ask(lambda: fetch("/x"), **{NAME: ips}, world={X: DEAD}); check(f"an address in the home network {name.strip()}: none of them is tried", isinstance(r, sites.Failed) and "not asked" in str(r) and not made and not tried, (r, tried))
def turns(name, port, *a, **k): rows = look(name, port); names[name] = ["127.0.0.1"]; return rows          # it leads to this PC as soon as it was looked up
stand.getaddrinfo = turns; r = ask(lambda: fetch("/x"), **{NAME: [X, A]}, world={X: DEAD}); stand.getaddrinfo = look; check("a name that changes after the look: only the addresses that were looked at", r.status == 200 and looked == [NAME] and tried == [X, A], (r, looked, tried))
os.environ["REACH_HOME_URL"] = f"http://house.example:{P}"; r = ask(lambda: sites.fetch(HOUSE, "home:/x", None, None, "", lambda *a: True), **{"house.example": ["fd00::5", "192.168.1.20"]}, world={"fd00::5": DEAD}); check("his own server at home, with a dead address", getattr(r, "status", r) == 200 and tried == ["fd00::5", "192.168.1.20"] and len(hits) == 1, (r, tried))
r = ask(lambda: sites.fetch(HOUSE, "home:/x", None, None, "", lambda *a: True), **{"house.example": ["fd00::5", "8.8.8.8"]}, world={"fd00::5": DEAD}); check("  one that is elsewhere too is not asked without encryption", isinstance(r, sites.Failed) and not tried, (r, tried))
sites.WAIT, was = 3, sites.WAIT; Clock.now = start = time.monotonic(); r = ask(lambda: fetch("/x"), **{NAME: [A, B, C]}, world=dict.fromkeys((A, B, C), DEAD)); sites.WAIT = was; check("the time for the whole request counts for all addresses together", getattr(r, "why", "") == "late" and 2.5 < Clock.now - start <= 3.5, (r, Clock.now - start))

# ---- stop ----
class Stop(Exception): pass
asks = []
def stopped():
    asks.append(len(tried))
    if len(tried) > 0: raise Stop          # he says it while the first address is being tried
hold.set(); w = weather.Weather(Fake(data=HOME, terppilot=Fake(check=stopped), log=lambda *a, **k: None)); r = ask(lambda: w.get(f"https://{NAME}:{S}/sky"), **{NAME: [X, A]}, world={X: DEAD, A: DEAD}); check("stop while it tries: he does not wait for it", isinstance(r, Stop) and not hits, (r, asks))
hold.clear()

# ---- default/None timeout and empty address list ----
reach.socket, reach.selectors, reach.time = socket, selectors, time
listener = socket.create_server(("127.0.0.1", 0)); listener.settimeout(5); lport = listener.getsockname()[1]
try:
    s = reach.connect(("127.0.0.1", lport), socket._GLOBAL_DEFAULT_TIMEOUT)
    peer = listener.accept()[0]
    check("connect() accepts socket._GLOBAL_DEFAULT_TIMEOUT", s.gettimeout() == socket.getdefaulttimeout(), s.gettimeout())
    s.close(); peer.close()

    s = reach.connect(("127.0.0.1", lport), None)
    peer = listener.accept()[0]
    check("connect() accepts timeout=None and leaves socket timeout None", s.gettimeout() is None, s.gettimeout())
    s.close(); peer.close()
finally:
    listener.close()

with urllib.request.build_opener(*reach.BOTH).open(f"http://127.0.0.1:{P}/x") as resp:
    body = resp.read()
check("urllib build_opener(*reach.BOTH).open(url) without timeout succeeds", resp.status == 200 and body == b'{"n": 1}', (resp.status, body))

try:
    reach.first([], 1)
    got = None
except Exception as e:
    got = e
check("first([], 1) raises OSError", isinstance(got, OSError), repr(got))

closed = socket.create_server(("127.0.0.1", 0)); cport = closed.getsockname()[1]; closed.close()
try:
    reach.first([(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", cport))], 0.05)
    got = None
except Exception as e:
    got = e
check("first(found, 0.05) raises TimeoutError or OSError when unreachable", isinstance(got, OSError), repr(got))

print(f"{good}/{good + bad}", flush=True); __import__("shutil").rmtree(HOME, True); os._exit(bad > 0)
