"""The stage of the test: a real Chrome without a window, read through its accessibility tree and worked with real mouse and key events. Needs nothing but Python and Chrome."""
import base64
import ctypes
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
SKIP = {"none", "generic", "InlineTextBox", "LineBreak", "LayoutTable", "LayoutTableRow", "LayoutTableCell", "MenuListPopup", "presentation", "ListMarker"}


class Wire:
    """Just enough of a WebSocket."""

    def __init__(self, url):
        host, port, path = re.match(r"ws://([^:/]+):(\d+)(/.*)", url).groups()
        self.s = socket.create_connection((host, int(port)))
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.f = self.s.makefile("rb")
        self.s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        while self.f.readline().strip():
            pass

    def send(self, text):
        b, mask = text.encode(), os.urandom(4)
        head = bytes([0x81]) + (bytes([0x80 | len(b)]) if len(b) < 126 else bytes([0xFE]) + struct.pack(">H", len(b)) if len(b) < 65536 else bytes([0xFF]) + struct.pack(">Q", len(b)))
        key = (mask * (len(b) // 4 + 1))[:len(b)]
        self.s.sendall(head + mask + (int.from_bytes(b, "big") ^ int.from_bytes(key, "big")).to_bytes(len(b), "big"))

    def recv(self):
        out = b""
        while True:
            a, b = self.f.read(2)
            n = b & 127
            n = struct.unpack(">H", self.f.read(2))[0] if n == 126 else struct.unpack(">Q", self.f.read(8))[0] if n == 127 else n
            data = self.f.read(n)
            if a & 15 in (0, 1, 2):
                out += data
                if a & 0x80:
                    return out.decode()


class Chrome:
    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix="omp-expertise-", dir=os.environ.get("LANE_TMP"))
        exe = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chrome")
        self.p = subprocess.Popen([exe, "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.dir}", "--no-first-run", "--disable-gpu", "--allow-file-access-from-files", "about:blank"], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  preexec_fn=lambda: ctypes.CDLL(None).prctl(1, 15))         # it ends with this program, whatever happens
        port = Path(self.dir, "DevToolsActivePort")
        for _ in range(200):
            if port.exists() and port.read_text().strip():
                break
            time.sleep(.05)
        self.port = port.read_text().split()[0]
        self.side, self.page = self.tab(), self.tab()
        self.page("Page.bringToFront")
        self.page("Emulation.setFocusEmulationEnabled", enabled=True)

    def tab(self):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}/json/new?about:blank", method="PUT")
        return Tab(Wire(json.load(urllib.request.urlopen(r))["webSocketDebuggerUrl"]))

    def close(self):
        self.p.terminate()
        self.p.wait(10)
        shutil.rmtree(self.dir, ignore_errors=True)


class Tab:
    def __init__(self, wire):
        self.w, self.n, self.errors = wire, 0, []
        for x in ("Page", "Runtime", "DOM", "Accessibility", "DOMSnapshot"):
            self(x + ".enable")

    def __call__(self, method, **args):
        self.n += 1
        self.w.send(json.dumps(dict(id=self.n, method=method, params=args)))
        while True:
            m = json.loads(self.w.recv())
            if m.get("method") == "Runtime.exceptionThrown":
                self.errors.append(m["params"]["exceptionDetails"].get("exception", {}).get("description", "?")[:200])
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']['message']}")
                return m["result"]

    def js(self, code):
        r = self("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", "?")[:300])
        return r["result"].get("value")


class Node:
    __slots__ = "id role name value hint checked selected enabled required options at up kids".split()

    def __repr__(self):
        return f"{self.role}:{self.name!r}"

    def text(self):
        """All that can be read in it."""
        if self.role == "StaticText" or not self.kids:
            return self.name
        return " ".join(x for x in (k.text() for k in self.kids) if x)

    def walk(self):
        yield self
        for k in self.kids:
            yield from k.walk()

    def ups(self):
        x = self.up
        while x:
            yield x
            x = x.up


class Screen:
    def __init__(self, root):
        self.root = root
        self.all = list(root.walk())
        self.by = {x.id: x for x in self.all}


class World:
    """One program on the stage."""

    def __init__(self, chrome):
        self.c, self.t, self.jobs = chrome, chrome.page, None

    def open(self, file, seed, version=1, size=(1280, 800)):
        self.t("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=1, mobile=False)
        self.t.errors.clear()
        self.t("Page.navigate", url=f"file://{file}?v={version}")
        for _ in range(200):
            try:
                if self.t.js("document.readyState") == "complete" and self.t.js("typeof DB=='object' && typeof seed=='function'"):
                    break
            except RuntimeError:
                pass
            time.sleep(.01)
        self.t.js(f"seed({seed})")

    def db(self):
        return self.t.js("JSON.stringify(DB)")

    def load_jobs(self, file):
        self.c.side.js("globalThis.JOBS=undefined;(()=>{" + Path(file).read_text("utf8").replace("export default", "globalThis.JOBS =", 1) + "\n})()")
        self.c.side.js("""globalThis.RNG=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let x=Math.imul(s^s>>>15,1|s);x=x+Math.imul(x^x>>>7,61|x)^x;return((x^x>>>14)>>>0)/4294967296}""")
        return self.c.side.js("Object.keys(JOBS)")

    def job(self, name, dice, db):
        """(the sentence, the values, the data as it has to be afterwards, whether it can be done)"""
        r = self.c.side.js(f"""(()=>{{const j=JOBS[{json.dumps(name)}],db={json.dumps(json.loads(db))},p=j.p(db,RNG({dice}));const x=j.x(structuredClone(db),p);
            return JSON.stringify({{ask:j.ask.replace(/\\{{(\\w+)\\}}/g,(_,k)=>p[k]),p,want:x??db,can:x!=null}})}})()""")
        r = json.loads(r)
        return r["ask"], r["p"], r["want"], r["can"]

    def look(self):
        tree = self.t("Accessibility.getFullAXTree")["nodes"]
        shot = self.t("DOMSnapshot.captureSnapshot", computedStyles=[])
        doc = shot["documents"][0]
        ids, at = doc["nodes"]["backendNodeId"], {}
        for i, b in zip(doc["layout"]["nodeIndex"], doc["layout"]["bounds"]):
            at.setdefault(ids[i], b)
        words, hints = shot["strings"], {}
        for i, a in enumerate(doc["nodes"]["attributes"]):
            got = {words[a[k]]: words[a[k + 1]] for k in range(0, len(a), 2)}
            if h := got.get("placeholder") or got.get("title"):
                hints[ids[i]] = h
        raw = {n["nodeId"]: n for n in tree}
        sx, sy = doc.get("scrollOffsetX", 0), doc.get("scrollOffsetY", 0)

        def build(n, up):
            role = n.get("role", {}).get("value", "none")
            if role in ("InlineTextBox", "LineBreak"):
                return []
            if n.get("ignored") or role in SKIP:
                return [x for k in n.get("childIds", ()) if k in raw for x in build(raw[k], up)]
            x, p = Node(), {q["name"]: q["value"].get("value") for q in n.get("properties", ())}
            x.id, x.role, x.up = n.get("backendDOMNodeId"), role, up
            x.name = " ".join(str(n.get("name", {}).get("value") or "").split())
            x.value = n.get("value", {}).get("value")
            x.hint = str(n.get("description", {}).get("value") or hints.get(x.id) or "")
            x.checked = {"true": True, "false": False}.get(str(p.get("checked")).lower())
            x.selected, x.enabled, x.required = bool(p.get("selected")), not p.get("disabled"), bool(p.get("required"))
            b = at.get(x.id)
            x.at = (b[0] - sx, b[1] - sy, b[2], b[3]) if b else None
            x.options = None
            x.kids = [y for k in n.get("childIds", ()) if k in raw for y in build(raw[k], x)]
            if role == "combobox" and any(k.role == "option" for k in x.kids):
                x.options, x.kids = [k.name for k in x.kids if k.role == "option"], []
            if role in ("textbox", "searchbox", "spinbutton"):
                x.value, x.kids = str(x.value or ""), []
            return [x]
        return Screen(build(next(n for n in tree if not n.get("parentId")), None)[0])

    def act(self, do, node, value=None):
        if do == "choose":
            o = self.t("DOM.resolveNode", backendNodeId=node.id)["object"]["objectId"]
            self.t("Runtime.callFunctionOn", objectId=o, arguments=[dict(value=value)], functionDeclaration="function(v){const o=[...this.options].find(o=>o.text.trim()==v);if(!o)return;this.value=o.value;this.dispatchEvent(new Event('input',{bubbles:true}));this.dispatchEvent(new Event('change',{bubbles:true}))}")
        else:
            self.t("DOM.scrollIntoViewIfNeeded", backendNodeId=node.id)
            q = self.t("DOM.getContentQuads", backendNodeId=node.id)["quads"][0]
            self.click(sum(q[::2]) / 4, sum(q[1::2]) / 4)
            if do == "set":
                self.type(value)
        self.settle()

    def click(self, x, y):
        for kind in ("mousePressed", "mouseReleased"):
            self.t("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)

    def type(self, value):
        self.t.js("document.activeElement?.select?.()")
        if value:
            self.t("Input.insertText", text=value)
        else:
            for kind in ("rawKeyDown", "keyUp"):
                self.t("Input.dispatchKeyEvent", type=kind, key="Delete", code="Delete", windowsVirtualKeyCode=46)
        for kind in ("rawKeyDown", "keyUp"):
            self.t("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab", windowsVirtualKeyCode=9)

    def settle(self):
        self.t.js("new Promise(r=>requestAnimationFrame(()=>setTimeout(r,0)))")
