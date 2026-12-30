"""The consoles behind the made-up terminal windows: what a program that attaches itself to one of them reads and writes. A console is that of a tab (apps.Shell), and each has a powershell.exe of its own.

served() is in the program that plays the desktop; known() in every small helper that a version starts for this, told where to ask by DEVDAY_CONSOLE."""
import json, os, socket, threading

WIDE = 400


def served(desk, at):
    from devday import apps as A
    import psutil
    def shells(): return [t for a in list(desk.apps) for t in (a.tabs if isinstance(a, A.Terminal) else getattr(a, "terms", ()))]
    def rows(t): return [row[i:i + WIDE] for row in t.shown.split("\n") for i in range(0, max(1, len(row)), WIDE)]
    def one(q):
        t = next((t for t in shells() if q["pid"] in (t.pid, t.p and t.p.pid)), None)
        if not t: return None
        if q["do"] == "attach":
            now = [(t.p.pid, {"npm": "node", "npx": "node"}.get(w := (t.ran[-1]["line"].split() or [""])[0], w) + ".exe")] if t.p and t.ran else []; return dict(who=[*now, (t.pid, "powershell.exe")])
        if q["do"] == "screen": x = rows(t); return dict(rows=x, x=len(x[-1]))
        if q["do"] == "break": t.stop(); return {}
        for vk, char, mods in q["keys"]:
            if char == 13: t.feed("\n")
            elif char == 3: t.stop()
            elif char == 8: A.in_shell(t, "backspace", set())
            elif char >= 32: t.feed(chr(char))
            elif vk in (38, 27): A.in_shell(t, {38: "up", 27: "escape"}[vk], set())
        return {}
    s = socket.socket(socket.AF_UNIX); s.bind(str(at)); s.listen(8); os.environ.update(DEVDAY_CONSOLE=str(at), ELSEWHERE_ALSO=__file__)
    def talk(c):
        with c, c.makefile("rwb", 0) as f:
            for line in f: f.write(json.dumps(one(json.loads(line))).encode() + b"\n")
    def go():
        while True: threading.Thread(target=talk, args=(s.accept()[0],), daemon=True).start()
    threading.Thread(target=go, daemon=True).start()
    children = psutil.Process.children
    def of(p, recursive=False):
        """The programs of a terminal window are its tabs' shells."""
        a = next((a for a in list(desk.apps) if a.pid == p.pid and isinstance(a, A.Terminal)), None); return [psutil.Process(t.pid) for t in a.tabs] if a else children(p, recursive)
    psutil.Process.children = of


def known(windows):
    """The console functions of kernel32, for the console that this program is attached to."""
    n, t = windows.number, windows.thing; s = socket.socket(socket.AF_UNIX); s.connect(os.environ["DEVDAY_CONSOLE"]); f = s.makefile("rwb"); on, names = {}, {}
    def ask(**q): f.write(json.dumps(dict(q, pid=q.get("pid", on.get("pid")))).encode() + b"\n"); f.flush(); return json.loads(f.readline())
    def free(*a): on.clear(); return 1
    def attach(pid):
        r = ask(do="attach", pid=n(pid))
        if not r: windows.LAST.error = 6; return 0
        on.update(pid=n(pid), who=[x[0] for x in r["who"]]); names.update({x[0]: x[1] for x in r["who"]}); return 1
    def who(out, most):
        rows = [os.getpid(), *on["who"]]
        for i, x in enumerate(rows[:n(most)]): t(out)[i] = x
        return len(rows)
    def screen(h, out):
        r, x = ask(do="screen"), t(out); on["rows"] = r["rows"]; x.size.X, x.size.Y, x.at.X, x.at.Y = WIDE, len(r["rows"]), min(r["x"], WIDE - 1), len(r["rows"]) - 1; x.view.Top, x.view.Left, x.view.Bottom, x.view.Right = 0, 0, len(r["rows"]) - 1, WIDE - 1; return 1
    def line(h, out, most, at, got): row = on["rows"][at.Y].ljust(WIDE)[:n(most)]; b = t(out); b.value = row; t(got).value = len(row); return 1
    def write(h, records, many, got):
        some = list(t(records))[:n(many)]; ask(do="keys", keys=[(r.vk, r.char, r.mods) for r in some if r.kind == 1 and r.down]); t(got).value = len(some); return 1
    def path(h, _, out, size): t(out).value = "C:\\Windows\\System32\\" + names.get(on.get("open"), "powershell.exe"); return 1
    windows.KNOWN["kernel32"].update(FreeConsole=free, SetConsoleCtrlHandler=lambda *a: 1, AttachConsole=attach, GetConsoleProcessList=who, GetConsoleScreenBufferInfo=screen, ReadConsoleOutputCharacterW=line, WriteConsoleInputW=write, CreateFileW=lambda *a: 77, CloseHandle=lambda h: 1,
        GetConsoleMode=lambda h, out: (setattr(t(out), "value", 7), 1)[1], GenerateConsoleCtrlEvent=lambda *a: ask(do="break") is not None and 1, OpenProcess=lambda a, i, pid: (on.update(open=n(pid)), n(pid))[1], QueryFullProcessImageNameW=path)
