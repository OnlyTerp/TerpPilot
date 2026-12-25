"""Ports and files with a pretend PC: no real program is asked, closed or ended. Only Restart Manager's own structures are filled for real, by a stand-in for its DLL."""
import ctypes
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
real, mod, ROOT = a.real, a.module, os.environ.get("SystemRoot", r"C:\Windows")
mod.WAIT, mod.SETTLE = .4, .05
low = sys.modules[mod.PC.__module__]
top = tempfile.TemporaryDirectory(prefix="ports-")
HOME = Path(top.name)
for f in ("Documents/report.docx", "Documents/old/plan.txt", "Downloads/plan.txt", "Downloads/My-Notes v2.txt", "Downloads/same.txt", "Documents/same.txt"):
    (HOME / f).parent.mkdir(parents=True, exist_ok=True)
    (HOME / f).write_text("x")


class PC:
    """Programs as {pid: dict(exe, script, windows, port, file)}. polite: does closing its window end it?"""

    def __init__(self, **more):
        self.all, self.did, self.mine, self.services, self.code, self.after = {}, [], {1000}, set(), 0, lambda: None
        self.add(1000, r"C:\TerpPilot\python.exe", **more)

    def add(self, pid, exe, script="", windows=(), port=0, file="", polite=True, began=1.0):
        self.all[pid] = dict(exe=exe, script=script, windows=[(pid * 10 + i, t) for i, t in enumerate(windows)], port=port, file=file, polite=polite, began=began)
        return self

    on_port = lambda self, port: {p for p, x in self.all.items() if port and x["port"] == port}
    on_file = lambda self, path: {p: False for p, x in self.all.items() if x["file"] and os.path.normpath(HOME / x["file"]) == path}
    deletable = lambda self, path: self.code
    who = lambda self, pid: (x["exe"], x["began"], x["script"]) if (x := self.all.get(pid)) else None
    service = lambda self, pid: pid in self.services
    ours = lambda self: self.mine
    windows = lambda self, pid: list(self.all[pid]["windows"]) if pid in self.all else []
    places = lambda self: [str(HOME / "Documents"), str(HOME / "Downloads")]

    def close(self, h):
        self.did.append(("close", h))
        if self.all[h // 10]["polite"]:
            del self.all[h // 10]
            self.after()
        return True

    def end(self, pid, began):
        self.did.append(("end", pid))
        del self.all[pid]
        self.after()


def pc(**more):
    real.pc, real.tried, host.asked[:], host.yes = PC(**more), {}, [], False
    return real.pc


def do(**step):
    return a.serve(dict(step, do="ports"), None)


def fails(says, **step):
    try:
        got = do(**step)
    except RuntimeError as e:
        assert says in str(e), e
    else:
        raise SystemExit(f"{step} should not have worked: {got}")


def answers(*each):
    """One answer for each question, and no after that."""
    left = list(each)
    ask = lambda what, item="", who="": host.asked.append(f"{what} | {item}") or bool(left and left.pop(0))
    host.approve = ask


def always():
    host.__dict__.pop("approve", None)


# ---- only looking -------------------------------------------------------------
p = pc().add(50, r"C:\Program Files\nodejs\node.exe", "server.js", port=3000)
said = do(act="look", port=3000)
assert said == 'Node.js (server.js) uses port 3000. To close it, say "free port 3000".', said
assert do(port="3000") == said and not host.asked and not p.did, "a question closed or asked something"
assert do(port=3001) == "No program is using port 3001 on this PC."
for bad in (70000, -1, "abc", "3000; x"):
    fails("from 1 to 65535", port=bad)
fails("cannot dance", act="dance", port=3000)
fails("number of the port", act="look")

p = pc().add(60, r"C:\Office\WINWORD.EXE", windows=["report - Word", "Letter to Ada - Word"], file="Documents/report.docx")
said = do(file="report.docx")
assert said == 'Word has report.docx open. To close it, say "close whatever is holding report.docx".' and a.quick("close whatever is holding report.docx", None)["act"] == "close", said
assert do(file="Report dot docx") == said and do(file=str(HOME / "Documents" / "report.docx")) == said
assert not host.asked and not p.did
assert "My-Notes v2.txt" in do(file="my notes v2.txt")
fails("did not find nothing.pdf", file="nothing.pdf")
fails("only look at files on this PC", file=r"\\elsewhere\share\report.docx")
fails("only look at files on this PC", file="//elsewhere/share/report.docx")
fails("is a folder", file=str(HOME / "Documents"))
fails("2 files called plan.txt", file="plan.txt")
p.add(61, r"C:\Apps\Editor.exe", file="Downloads/plan.txt")
assert do(file="plan.txt").startswith("Editor has plan.txt open")

pc()                                            # nobody has it: what Windows says about deleting it is told, and no more
for code, words in ((0, "nothing stops you"), (32, "does not say which"), (5, "may not delete"), (2, "not there any more"), (123, "error 123")):
    real.pc.code = code
    assert words in do(file="report.docx"), do(file="report.docx")

# ---- closing ------------------------------------------------------------------
p = pc().add(60, r"C:\Office\WINWORD.EXE", windows=["report - Word", "Letter to Ada - Word", "Reporting - Word"], file="Documents/report.docx")
assert do(act="close", file="report.docx") == "Word was left open." and host.asked == ["Close Word, which has report.docx open"] and not p.did, host.asked
host.yes = True
assert do(act="close", file="report.docx") == "Word let go of it. report.docx is not in use any more."
assert p.did == [("close", 600)], "it closed the user's other documents too"

p = pc().add(60, r"C:\Office\WINWORD.EXE", windows=["report - Word"], file="Documents/report.docx")
host.yes, p.code = True, 32
assert "not in use" not in do(act="close", file="report.docx"), "it said free while Windows still says it is open"

# it asks about saving: that is not ended, and no question about force stands beside it
p = pc().add(60, r"C:\Office\WINWORD.EXE", windows=["report - Word"], file="Documents/report.docx", polite=False)
host.yes = True
fails("asks you about saving", act="close", file="report.docx")
assert p.did == [("close", 600)] and len(host.asked) == 1, (p.did, host.asked)
host.yes = False
assert "was not forced" in do(act="close", file="report.docx", force=True) and "Force Word" in host.asked[-1] and p.did == [("close", 600)]
host.yes = True
assert "not in use any more" in do(act="close", file="report.docx", force=True) and p.did[-1] == ("end", 60)

# force that nobody tried politely before is a polite try
p = pc().add(60, r"C:\Office\WINWORD.EXE", windows=["report - Word"], file="Documents/report.docx", polite=False)
host.yes = True
fails("asks you about saving", act="close", file="report.docx", force=True)
assert p.did == [("close", 600)] and not any("Force" in x for x in host.asked)

# a program without a window: two questions, two answers
p = pc().add(50, r"C:\nodejs\node.exe", port=3000)
answers(True, False)
assert do(act="close", port=3000) == "Node.js was not forced, so it still uses port 3000." and not p.did and len(host.asked) == 2, host.asked
assert host.asked[0].startswith("Close Node.js, which uses port 3000") and host.asked[1].startswith("Force Node.js to end | It has no window")
answers(True, True)
assert do(act="close", port=3000) == "Node.js let go of it. Port 3000 is free now." and p.did == [("end", 50)]

# started again at once by something else: not free
p = pc().add(50, r"C:\nodejs\node.exe", port=3000)
p.after = lambda: p.add(51, r"C:\nodejs\node.exe", port=3000, began=2.0)
answers(True, True)
fails("started it again", act="close", port=3000)

# while the question stood there another program took its place, or its number
for began, pid in ((9.0, 50), (1.0, 52)):
    p = pc().add(50, r"C:\nodejs\node.exe", port=3000, windows=["x"])
    host.approve = lambda *_, **__: (p.all.pop(50, None), p.add(pid, r"C:\Apps\Other.exe", port=3000, windows=["y"], began=began))[1]
    fails("closed nothing", act="close", port=3000)
    assert not p.did, "the yes was used for another program"
always()

# the user said stop at the question
p = pc().add(50, r"C:\nodejs\node.exe", port=3000, windows=["x"])
host.approve = lambda *_, **__: a.stop() or True
fails("stopped", act="close", port=3000)
assert not p.did
always()

# ---- never these, whatever the answer is ----------------------------------------
W = ROOT + "\\System32\\"
for pid, exe, words in ((4, "", "Windows"), (70, W + "svchost.exe", "Windows needs it"), (71, W + "something.exe", "Windows needs it"), (72, r"C:\odd\lsass.exe", "Windows needs it"),
                        (73, ROOT + r"\explorer.exe", "File Explorer"), (0, "", "cannot see"), (74, "", "cannot see"), (75, r"C:\db\postgres.exe", "Services"), (76, r"C:\TerpPilot\electron.exe", "TerpPilot")):
    for force in (False, True):
        p = pc().add(pid, exe, port=80, windows=["x"]).add(90, r"C:\Apps\Fine.exe", port=80, windows=["z"])
        p.services, p.mine, host.yes = {75}, {1000, 76}, True
        assert "I do not close it" in do(port=80)
        fails(words if pid else "I do not close that", act="close", port=80, force=force)
        assert not p.did and not host.asked, f"{exe or pid} was asked about or closed"
p = pc(port=8765)
host.yes = True
fails("TerpPilot", act="close", port=8765)
assert not p.did and not host.asked
p = pc().add(77, W + "notepad.exe", port=80, windows=["x"])         # lies in Windows' folder, and is the user's
assert "free port 80" in do(port=80)

# ---- his words ------------------------------------------------------------------
for said, want in {
        "What's on port 3000?": dict(act="look", port=3000), "what is running on port 8080": dict(act="look", port=8080), "Hey, can you tell me what's using port 5173 please?": dict(act="look", port=5173),
        "Is anything on port 80?": dict(act="look", port=80), "Which program is using port 3000?": dict(act="look", port=3000), "who's holding report.docx": dict(act="look", file="report.docx"),
        "Why can't I delete report.docx?": dict(act="look", file="report.docx"), "Why can\u2019t I delete my file My Notes v2.txt?": dict(act="look", file="My Notes v2.txt"),
        "why can't I rename budget dot xlsx": dict(act="look", file="budget dot xlsx"), r"why can't I delete C:\work\a b.docx": dict(act="look", file=r"C:\work\a b.docx"),
        "What has report.docx open?": dict(act="look", file="report.docx"), "Free port 3000.": dict(act="close", port=3000), "kill whatever is on port 3000": dict(act="close", port=3000),
        "close whatever is holding report.docx": dict(act="close", file="report.docx"), "force port 3000 free": dict(act="close", port=3000, force=True), "force report.docx free": dict(act="close", file="report.docx", force=True)}.items():
    want = dict(want, do="ports", **({"more": True} if "port" in want and not want.get("force") else {}))         # "port 80" may still become "port 8080": it waits
    assert a.quick(said, None) == want, (said, a.quick(said, None))
for said in ("why can't I delete this message", "why can't I delete it", "delete report.docx", "open report.docx", "close report.docx", "close it", "open localhost port 3000", "what's on", "what's on TV", "what is report.docx about",
             "what's in report.docx", "what is example.com", "who is using my account", "what's on port 3000 and why", "don't free port 3000", "free the port", "why can't I delete the second row", "what's report.docx", "who's report.docx", "stop",
             "how do I find out what's on port 3000", "write: what's on port 3000", "force close Word", "why can't I delete my post on example.com", "why can't I delete my comment about node.js",
             "what's blocking example.de", "who is using claude.ai", "what's using node.js", "what's blocking port 3000 and report.docx", "why can't I remove the row with report.docx"):
    assert a.quick(said, None) is None, (said, a.quick(said, None))
long = "why can't I delete " + "a. " * 70
t = time.perf_counter(); a.quick(long, None); a.quick("what " + "x" * 200, None)
assert time.perf_counter() - t < .01


# ---- Restart Manager, with a stand-in for its DLL ---------------------------------
class RM:
    """More programs than there is room for at first, as Windows says it: error 234 and how many there are."""
    ended, broken = 0, 0

    def RmStartSession(self, handle, _, key):
        handle._obj.value = 7
        return self.broken

    def RmRegisterResources(self, handle, n, names, *_):
        self.file = names[0]
        return 0

    def RmGetList(self, handle, need, have, rows, why):
        need._obj.value = 12
        if have._obj.value < 12:
            return 234
        for i in range(12):
            rows[i].pid, rows[i].app, rows[i].kind = 100 + i, f"App {i}", 3 if i == 0 else 1000 if i == 1 else 1
        have._obj.value = 12
        return 0

    def RmEndSession(self, handle):
        self.ended += 1


assert ctypes.sizeof(low.One) == 28 + 320 * ctypes.sizeof(ctypes.c_wchar), "that is no RM_PROCESS_INFO"
windows = low.PC()
windows.rm = RM()
got = windows.on_file(r"C:\x\report.docx")
assert got == {100 + i: i < 2 for i in range(12)} and windows.rm.file == r"C:\x\report.docx" and windows.rm.ended == 1, got
windows.rm.broken = 5
try:
    windows.on_file("x")
except RuntimeError as e:
    assert "did not say" in str(e)
else:
    raise SystemExit("an error of Windows was told as nobody")
assert low.RUNS.fullmatch(r"C:\my site\server.js")[1] == "server.js" and not low.RUNS.fullmatch("--password=hunter2")

# and a real port of this very test: the part that asks psutil
import socket
with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    s.listen()
    n = s.getsockname()[1]
    assert os.getpid() in low.PC.on_port(n) and os.getpid() in low.PC.ours()
assert os.getpid() not in low.PC.on_port(n)
print("ok")
