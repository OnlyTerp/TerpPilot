"""One connected server that hangs or starts slowly must not hold up a search in the others, and what is not known yet must not pass for "is not there". Real processes that are only stand-ins. No window, no model.

    python lab/servers_late_test.py
"""
import json, os, shutil, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake


def stand(kind, tool, folder):
    """The server: well | gate (answers once its file "open" is there) | silent | dies | once (silent at its first start, well from then on)."""
    folder = Path(folder); starts = folder / f"{tool}.starts"; first = not starts.exists()
    with open(starts, "a") as f: f.write("x")
    if kind == "dies": sys.exit("no such folder")
    for line in sys.stdin:
        m = json.loads(line); do = m.get("method")
        while kind == "gate" and not (folder / "open").exists(): time.sleep(.01)
        if kind == "silent" or kind == "once" and first or "id" not in m: continue
        if do == "tools/call":
            with open(folder / f"{tool}.calls", "a") as f: f.write("x")
        r = {"initialize": dict(protocolVersion="2025-11-25", capabilities={}), "tools/list": dict(tools=[dict(name=n, description="Find a note.", inputSchema=dict(type="object", properties={})) for n in ("get_note", tool)]), "tools/call": dict(content=[dict(type="text", text="ok")])}
        print(json.dumps(dict(jsonrpc="2.0", id=m["id"], result=r[do])), flush=True)


if sys.argv[1:2] == ["stand"]: stand(*sys.argv[2:]); sys.exit()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32":          # for lab/elsewhere.py: the language of Windows, and the box that ends what was started. Everything else is the real thing
    import native; native.k.GetUserDefaultUILanguage = lambda: 0x409
    import signal, subprocess, workers
    def ends(job):
        for pid in job:
            try: os.kill(pid, signal.SIGKILL)
            except OSError: pass
    subprocess.Popen._handle = property(lambda p: p.pid); workers.bundle, workers.end = list, ends
    workers.win32job = Fake(error=OSError, AssignProcessToJobObject=lambda job, pid: job.append(pid))
import parts, pilot, servers
HOME = Path(tempfile.mkdtemp(prefix="late-", dir=os.environ.get("TERPPILOT_OUT") or None)); good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def says(r, *what): return isinstance(r, Exception) and all(w in str(r) for w in what)
def later(wait, do): t = threading.Timer(wait, do); t.daemon = True; t.start()
def until(test, wait=20):
    end = time.monotonic() + wait
    while not test() and time.monotonic() < end: time.sleep(.01)
    return test()


class Rig:
    """The real add-on. Each server has get_note, and one tool that is named after it."""
    def __init__(self, begin=20, grace=.5, **kinds):
        self.home = Path(tempfile.mkdtemp(dir=HOME)); self.asked, self.halted = [], False; servers.BEGIN, servers.GRACE = begin, grace
        parts.NOW = dict(parts.read("none"), servers={n: dict(command=sys.executable, args=[str(Path(__file__).resolve()), "stand", kind, f"find_{n}", str(self.home)]) for n, kind in kinds.items()})
        self.s = servers.Servers(Fake(data=self.home, said="", approve=lambda what, item="": self.asked.append(what) or True, log=lambda *a, **k: None, terppilot=Fake(check=self.check, card={}))); self.all = self.s.all
    def __enter__(self): return self
    def __exit__(self, *a): self.s.close()
    def check(self):
        if self.halted: raise pilot.Halt
    def stop(self): self.halted = True
    def open(self): (self.home / "open").touch()
    def count(self, name, what="starts"): f = self.home / f"find_{name}.{what}"; return len(f.read_text()) if f.exists() else 0
    def do(self, **step):
        """What came of it, and how long it took."""
        step = {"in" if n == "at" else n: v for n, v in step.items()}; t = time.monotonic()
        try: out = self.s.serve(step, None)
        except Exception as e: out = e
        return out, time.monotonic() - t
    def search(self, **k): return self.do(do="tools", find="note", **k)
    def call(self, name, **k): return self.do(do="tool", name=name, args={}, **k)


LATE = "still starting"

with Rig(grace=20, a="well", b="well") as r:
    out, took = r.search(); check("all are well: the first search has the tools of both and goes on as soon as they are there", "find_a" in out and "find_b" in out and LATE not in out and took < 15, (out, took))

with Rig(a="well", b="silent") as r:
    out, took = r.search(); check("one hangs: the search goes on with the other", isinstance(out, str) and "a: find_a(" in out and took < 15, (out, took)); check("  and says which one is missing, and how to get at it", LATE in out and "starting: b." in out and '"in"' in out, out)
    out, took = r.search(); check("  a second search does not wait at all", LATE in str(out) and took < .4, (out, took)); check("  nor is it started twice", r.count("b") == 1, r.count("b"))

with Rig(a="well", b="once") as r:
    r.search(at="a"); servers.BEGIN = 1; r.search(); until(lambda: r.all["b"].wrong and not r.all["b"].starting); servers.BEGIN, servers.GRACE = 20, 10
    out, took = r.search(); check("it hung until its time was up: the next search does not wait for it again, and says why", "last time: b did not answer in 1 seconds" in str(out) and took < 5, (out, took))
    check("  but it got another chance", until(lambda: r.all["b"].up) and r.count("b") == 2); out, _ = r.search(); check("  and is found from then on", "find_b" in out and LATE not in out, out)

with Rig(grace=10, a="well", b="dies") as r:
    r.search(at="a"); out, took = r.search(); check("one that ends at once: its reason, and no wait", "find_a" in out and "no such folder" in out and LATE not in out and took < 8, (out, took)); n = r.count("b"); r.search(); check("  started once for each search", (n, r.count("b")) == (1, 2), (n, r.count("b")))

with Rig(a="well", b="gate") as r:
    out, _ = r.search(); check("one is slow: not in the first search, which says so", "find_b" not in out and LATE in out, out); r.open(); until(lambda: r.all["b"].up); out, _ = r.search(); check("  in the second it is there", "find_b" in out and LATE not in out, out)

with Rig(a="well", b="gate") as r:
    r.search(at="a"); later(1.5, r.open); out, took = r.search(at="b"); check("a search with its name waits for it", isinstance(out, str) and "find_b" in out and "find_a" not in out and took > 1.4, (out, took))

with Rig(a="well", b="gate") as r:
    r.search(at="a"); later(1.5, r.open); out, took = r.call("find_b", at="b"); check("so does a call with its name", "ok" in str(out) and took > 1.4 and r.count("b", "calls") == 1, (out, took))

with Rig(a="well", b="gate") as r:
    r.search(); later(1.5, r.open); out, took = r.call("get_note"); check("a tool that the late one has too: the call waits, he has to say which, and nobody is asked or called", says(out, "a and b both have get_note") and took > 1.4 and not r.asked and not r.count("a", "calls") and not r.count("b", "calls"), (out, took, r.asked))

with Rig(a="well", b="gate") as r:
    r.search(); later(1.5, r.open); out, took = r.call("find_a"); check("a tool that only the ready one has: the call waits all the same, then asks and runs once", "ok" in str(out) and took > 1.4 and len(r.asked) == r.count("a", "calls") == 1, (out, took, r.asked))

with Rig(a="gate", b="silent") as r:
    later(1.5, r.open); out, took = r.search(); check("none is ready: the search waits until one is", isinstance(out, str) and "find_a" in out and took > 1.4 and LATE in out, (out, took))

with Rig(begin=2, a="silent", b="silent") as r:
    out, took = r.search(); check("both hang: the search says so after the time of one, and starts neither again", says(out, "a did not answer", "b did not answer") and took < 3.6 and r.count("a") == r.count("b") == 1, (out, took, r.count("a"), r.count("b")))

with Rig(a="well", b="silent", c="silent") as r:
    r.search(at="a"); servers.BEGIN = 2; out, took = r.call("find_a"); check("two hang beside one that is well: a call waits for the time of one, not of two", "ok" in str(out) and took < 3.6 and r.count("b") == r.count("c") == 1, (out, took, r.count("b"), r.count("c")))

for what, go in ("a search", lambda r: r.search()), ("a call", lambda r: r.call("find_a")):
    with Rig(grace=15, a="well", b="silent") as r:
        r.search(at="a"); later(.5, r.stop); out, took = go(r); check(f"stop while {what} waits for the late one ends it at once", isinstance(out, pilot.Halt) and took < 2 and not r.asked, (out, took))

print(f"{good}/{good + bad}", flush=True); shutil.rmtree(HOME, ignore_errors=True); os._exit(bad > 0)
