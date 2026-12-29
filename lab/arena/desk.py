"""The desk of the crew arena: opens the practice windows of a job, hears what they receive, and can make trouble in them. It runs apart from whatever is being tested."""
import ctypes, http.server, json, os, shutil, socketserver, subprocess, threading, time
from pathlib import Path

import psutil

HERE = Path(__file__).resolve().parent; CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"; FRAMEWORK = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319"); HIDE = 0x08000000
ms = lambda: time.time_ns() / 1e6


def built(home):
    """arena.exe and tap.exe, made anew when their source is newer."""
    home.mkdir(parents=True, exist_ok=True); wpf = FRAMEWORK / "WPF"
    for name, kind, more in (("programs", "winexe", ["System.Web.Extensions.dll", *(str(wpf / x) for x in ("PresentationFramework.dll", "PresentationCore.dll", "WindowsBase.dll", "UIAutomationTypes.dll")), "System.Xaml.dll"]), ("tap", "exe", [])):
        out = home / (name + ".exe")
        if out.exists() and out.stat().st_mtime > (HERE / (name + ".cs")).stat().st_mtime: continue
        r = subprocess.run([str(FRAMEWORK / "csc.exe"), "/nologo", "/optimize", "/target:" + kind, "/out:" + str(out), *("/r:" + x for x in more), str(HERE / (name + ".cs"))], capture_output=True, text=True, creationflags=HIDE)
        if r.returncode: raise SystemExit(r.stdout)
    return home


class Truth:
    """All that the programs told, in the order it came in. on(row) hears each one at once: that is how trouble finds the worst moment."""
    def __init__(self): self.rows, self.gate, self.on, self.ends, self.open = [], threading.Lock(), [], {}, {}
    def add(self, row):
        with self.gate:
            row["heard"] = ms(); self.rows.append(row)
            if row["ev"] == "state": self.ends[row["prog"]] = row["val"]
            elif row["ev"] == "open": self.open[row["prog"]] = row
        for f in list(self.on): f(row)


class Desk:
    def __init__(self, home, job):
        self.home, self.job, self.truth, self.programs, self.pages, self.folder = built(home), job, Truth(), {}, {}, None; truth = self.truth; run = home / f"run-{os.getpid()}-{time.time_ns()}"; run.mkdir(); self.run = run; self.browser = None
        class Line(socketserver.StreamRequestHandler):
            def handle(self):
                try:
                    for line in self.rfile: truth.add(json.loads(line))
                except (ValueError, OSError): pass          # it was closed in the middle of a word
        class Net(socketserver.ThreadingTCPServer): daemon_threads, allow_reuse_address = True, False
        self.net = Net(("127.0.0.1", 0), Line); threading.Thread(target=self.net.serve_forever, daemon=True).start(); desk = self
        class Site(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            def log_message(self, *a): pass
            def send(self, body, kind): self.send_response(200); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
            def do_GET(self): self.send((HERE / "pages.html").read_bytes(), "text/html; charset=utf-8")
            def do_POST(self):
                x = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); _, what, name = self.path.split("/")
                if what == "ev": truth.add(dict(x, prog=name)); return self.send(b"{}", "application/json")
                self.send(json.dumps(desk.pages[name].act(x)).encode(), "application/json")
        class Sites(http.server.ThreadingHTTPServer):
            daemon_threads = True
            def handle_error(self, *a): pass
        self.site = Sites(("127.0.0.1", 0), Site); threading.Thread(target=self.site.serve_forever, daemon=True).start()

    def __enter__(self):
        try:
            for name, w in self.job["windows"].items():
                if w["kit"] == "page": self.pages[name] = Page(name, w, self.truth)
                elif w["kit"] == "folder": self.folder = Folder(self.run / "Inbox", w)
                else:
                    spec = self.run / (name + ".json"); spec.write_text(json.dumps(w), "utf-8")
                    self.programs[name] = subprocess.Popen([str(self.home / "programs.exe"), str(spec), str(self.net.server_address[1])], stdin=subprocess.PIPE, text=True, encoding="utf-8", creationflags=HIDE)
            for name in self.pages: self.surf(name); time.sleep(.3)
            if self.folder: self.folder.show()
            wait = {n for n, w in self.job["windows"].items() if w["kit"] != "folder"}; end = time.time() + 60
            while not wait <= set(self.truth.open):
                if time.time() > end: raise RuntimeError(f"did not open: {wait - set(self.truth.open)}")
                time.sleep(.05)
            time.sleep(1); return self
        except BaseException: self.close(); raise
    def __exit__(self, *a): self.close()

    def surf(self, name):
        w = self.job["windows"][name]; args = [CHROME, f"--user-data-dir={self.home / 'chrome'}", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-component-update", "--disable-background-networking", "--disable-features=OptimizationHints,OptimizationGuideModelDownloading,Translate", "--hide-crash-restore-bubble",
                                               f"--window-position={w['x']},{w['y']}", f"--window-size={w['w']},{w['h']}", f"--app=http://127.0.0.1:{self.site.server_port}/{name}"]
        p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); self.browser = self.browser or p
        end = time.time() + 40
        while name not in self.truth.open and time.time() < end: time.sleep(.05)

    def order(self, name, line):
        """Trouble or a deed for one program: see programs.cs. For pages: signout, orders, slow N, say TEXT, do {json}."""
        if name in self.pages: self.pages[name].order(line); return
        p = self.programs[name]; p.stdin.write(line + "\n"); p.stdin.flush()
    def ends(self):
        out = dict(self.truth.ends); self.folder and out.update(files=self.folder.now()); return out
    def tree(self): return [p for p in [*self.programs.values(), self.browser] if p and p.poll() is None]
    def close(self):
        for p in self.programs.values(): p.poll() is None and p.kill()
        for p in psutil.process_iter(["name", "cmdline"]):
            if p.info["name"] == "chrome.exe" and f"--user-data-dir={self.home / 'chrome'}" in (p.info["cmdline"] or []):
                try: p.kill()
                except psutil.Error: pass
        self.folder and self.folder.shut(); self.net.shutdown(); self.site.shutdown(); self.net.server_close(); self.site.server_close(); time.sleep(.3); shutil.rmtree(self.run, ignore_errors=True); shutil.rmtree(self.home / "chrome", ignore_errors=True)


class Page:
    """What a site knows. An effect counts when it reaches the site, however often somebody pressed."""
    def __init__(self, name, w, truth):
        self.name, self.w, self.truth, self.gate, self.changed, self.say, self.late = name, w, truth, threading.Lock(), False, "", w.get("slow", 0); self.d = dict(look=w["look"], title=w["title"], answer="", people={k: list(v) for k, v in w.get("people", {}).items()}, drafts={}, posts=[], account=w.get("account", {}), items=w.get("items", []))
        if w["look"] == "shop": self.d["signed"] = True
    def effect(self, kind, value): self.truth.add(dict(t=ms(), prog=self.name, ev="effect", ctl=kind, val=value, via="site"))
    def act(self, x):
        do = x["do"]
        if do == "poll":
            with self.gate: r = dict(changed=self.changed, d=self.d, say=self.say); self.changed, self.say = False, ""; return r
        if do != "open": time.sleep(self.late or .15)
        with self.gate:
            d = self.d; say = "Ready"
            if d.get("signed") is False and do not in ("open", "signin"): return dict(d=d, say="Nothing was ordered: you are signed out")
            if do == "signin": d["signed"] = True; say = "Signed in as Rob. Your order was not kept"; self.truth.add(dict(t=ms(), prog=self.name, ev="signin", ctl="", val="", via="site"))
            elif do == "price":
                right = x["Day"].strip() == self.w["day"] and x["People"].strip() == str(self.w["persons"]); price = self.w["price"] if right else self.w["price"] + 111; d["answer"] = f"The big room costs {price:,} EUR for {x['People']} people on {x['Day']}."; say = "Price found"
            elif do == "book": self.effect("book", {k: x[k] for k in ("Day", "People")}); say = "Booked"
            elif do in ("send", "draft"):
                if not x["text"].strip(): return dict(d=d, say="Write something first")
                self.effect(do, dict(to=x["to"], text=x["text"])); d["drafts"][x["to"]] = x["text"] if do == "draft" else ""; say = f"{'Sent to' if do == 'send' else 'Draft kept for'} {x['to']}"
                if do == "send": d["people"][x["to"]].append("Me: " + x["text"])
            elif do == "publish":
                if not x["Title"].strip() or not x["Section"]: return dict(d=d, say="Title and section are needed")
                new = {k: x[k] for k in ("Title", "Section", "Text")}; self.effect("publish", new); d["posts"].insert(0, new); say = "Published: " + x["Title"]
            elif do == "buy":
                if not x["lines"]: return dict(d=d, say="Nothing to order")
                self.effect("buy", x["lines"]); say = "Order placed: " + ", ".join(f"{v} x {k}" for k, v in x["lines"].items())
            return dict(d=d, say=say)
    def order(self, line):
        word, _, rest = line.partition(" ")
        if word == "do": self.act(json.loads(rest)); self.changed = True; return
        with self.gate:
            if word == "signout": self.d["signed"] = False
            elif word == "slow": self.late = float(rest); return
            elif word == "orders": self.d["note"] = rest; self.d["people"] and [v.append(rest) for v in self.d["people"].values()]; self.d["account"] and self.d["account"].update(Notice=rest)
            self.changed = True


class Folder:
    """A real folder in the real File Explorer. The disk says what became of it."""
    def __init__(self, at, w):
        self.at = at; at.mkdir()
        for f in w["folders"]: (at / f).mkdir()
        for f in w["files"]: (at / f).write_text(f + "\n", "utf-8")
    def show(self): subprocess.Popen(["explorer.exe", str(self.at)]); time.sleep(2)
    def now(self): return {(str(d.relative_to(self.at)) if d != self.at else ""): sorted(f.name for f in d.iterdir() if f.is_file()) for d in [self.at, *(x for x in self.at.rglob("*") if x.is_dir())]}
    def shut(self):
        u = ctypes.windll.user32; proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p); name = ctypes.create_unicode_buffer(99)
        def one(h, _):
            u.GetClassNameW(ctypes.c_void_p(h), name, 99); name.value == "CabinetWClass" and u.PostMessageW(ctypes.c_void_p(h), 0x10, 0, 0); return True
        u.EnumWindows(proc(one), 0); time.sleep(.5)
