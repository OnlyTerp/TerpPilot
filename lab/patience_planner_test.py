"""Scripted planner, public practice pages, synthetic clock. No accounts or audio.
--record FILE records outcomes on an isolated baseline copy instead of asserting the fix.
--against FILE compares ten real action loops with that baseline.
--browser reads and clicks a headless Chromium practice page (guest only).
"""
from here import ROOT
import contextlib
import json
from pathlib import Path
import sys
import time
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path.insert(0, ROOT)
import page as pages
import horizon
import outside
import pilot
import sent
from horizon_script import Script


def option(name):
    if name not in sys.argv: return None
    at = sys.argv.index(name)
    return sys.argv.pop(at) and sys.argv.pop(at)


RECORD, AGAINST = option("--record"), option("--against")
REAL_DELAY = int(option("--real-delay") or 0)
BROWSER = "--browser" in sys.argv
if BROWSER: sys.argv.remove("--browser")
RESULTS = {}
BASE = json.loads(Path(AGAINST).read_text()) if AGAINST else {}


class Clock:
    def __init__(self, web=None):
        self._now, self.web, self.sent = 0.0, web, 0
        self.origin = time.monotonic() if REAL_DELAY else None
    @property
    def now(self): return time.monotonic() - self.origin if self.origin is not None else self._now
    def monotonic(self): return self.now
    perf_counter = monotonic
    def time(self): return 2000000000 + self.now
    def sleep(self, seconds):
        if self.origin is not None: time.sleep(seconds)
        else: self._now += seconds
    def flush(self):
        now = round(self.now * 1000)
        if self.web and not REAL_DELAY and now > self.sent:
            self.web.clock.run_for(now - self.sent)
            self.sent = now


class Page:
    tabs, options, snapshot, menus, old, painted, sight, labels = [], {}, 1, [], False, {}, None, []
    blind = False
    eyes = Fake(find=lambda what: (5, 5))
    def __init__(self, clock, delay=90, status="Loading...", web=None):
        self.clock, self.delay, self.status, self.web = clock, delay, status, web
        self.title, self.url, self.app = "Practice", "https://practice.invalid/job", "chrome.exe"
        self.at, self.did, self.words = dict(pid=1, window_id=7), [], ""
        self.rows = {1: self.row(1, "Button", "Continue"), 2: self.row(2, "Text", status), 3: self.row(3, "Edit", "Name")}
        self.read()
    @staticmethod
    def row(i, role, label):
        return dict(id=i, role=role, label=label, value="", enabled=True, focused=False, selected=None,
                    hint="", is_password=False, el=1, at=(0, 40*i, 200, 40*i+30))
    body = property(lambda s: list(s.rows.values()))
    text = property(lambda s: "\n".join([s.words] + [f"{r['label']}\n{r['value']}" for r in s.body]))
    def read(self):
        # Real accessibility reads replace the snapshot; earlier proof keeps
        # the old values instead of sharing this fixture's mutable rows.
        self.rows = {i: dict(row) for i, row in self.rows.items()}
        if self.web:
            self.clock.flush()
            self.rows[2]["label"] = self.web.locator("#status").inner_text()
            self.rows[1]["enabled"] = self.web.locator("button").is_enabled()
        else:
            self.rows[2]["label"] = "Completed" if self.did else "Ready" if self.clock.now >= self.delay else self.status
            self.rows[1]["enabled"] = self.clock.now >= self.delay
        return self
    steady = filled = glance = settle = read
    def describe(self):
        return f"Window: {self.title}\nAddress: {self.url}\n" + "\n".join(
            f"[{i}] {r['role'].lower()} {json.dumps(r['label'])} = {json.dumps(r['value'])}" + (" (disabled)" if not r['enabled'] else "")
            for i, r in self.rows.items())
    def cursor(self): return next((r for r in self.body if r["focused"]), None)
    typing = cursor
    def value_of(self, r): return str(r["value"])
    def landed(self, *a): return True
    def lines(self, r): return False
    def see(self): return None
    def pictures(self, r): return 0
    def says(self, r, text): return pages.Page.says(self, r, text)
    def took(self, *a, **k): return pages.Page.took(self, *a, **k)
    def picking(self): return []
    def signature(self, step): return ""
    def awake(self, r): return True
    def holds(self, x): return pilot.Window.holds(self, x)
    def tap(self, *a): self.did.append("tap")
    def click(self, row):
        if self.web: self.web.locator("button").click()
        self.did.append(row["label"])
        self.read()
    def set(self, row, value):
        self.rows = {i: dict(r, value=value) if i == row["id"] else r for i, r in self.rows.items()}
    def key(self, keys): pass
    chord = key
    def scroll(self, way): pass
    def point(self, r): return 5, 5
    reach = point


class Practice(unittest.TestCase):
    def exercise(self, delay=90, status="Loading...", route="local", loop=None, stop=None, edits=0):
        browser = None
        with contextlib.ExitStack() as stack:
            web = None
            if BROWSER:
                from playwright.sync_api import sync_playwright
                pw = stack.enter_context(sync_playwright())
                browser = pw.chromium.launch(headless=True)
                stack.callback(browser.close)
                web = browser.new_page()
                if not REAL_DELAY:
                    web.clock.install()
                    web.clock.pause_at(int(time.time() * 1000))
                web.set_content('<p id="status"></p><button disabled>Continue</button><script>'
                                'document.querySelector("button").onclick = () => document.querySelector("#status").textContent = "Completed";'
                                '</script>')
                web.evaluate("([status, delay]) => {document.querySelector('#status').textContent = status; setTimeout(() => {document.querySelector('#status').textContent = 'Ready'; document.querySelector('button').disabled = false}, delay * 1000)}", [status, delay])
            clock = Clock(web)
            w = Page(clock, delay, status, web)
            notices = []
            for i in range(4, 4 + edits):
                w.rows[i] = Page.row(i, "Edit", f"Field {i}")
            def plan(_):
                clock.sleep(1.5)
                if stop == "brain": p.halted = True
                if edits:
                    n = len(brain.prompts) - 1
                    if n >= edits:
                        return [dict(do="done", expect=[dict(id=i, value="filled") for i in range(4, 4 + edits)])]
                    return [dict(do="set", id=n + 4, value="filled"), dict(do="look")]
                if loop:
                    n = len(brain.prompts)
                    w.rows[1]["enabled"] = True
                    if loop == "clock": w.rows[2]["label"] = f"Clock 0:{n:02}"
                    elif loop == "toggle": w.rows[2]["label"] = str(n % 2)
                    elif loop == "renumber": w.rows[2]["id"] += 1
                    elif loop == "selection": w.rows[1]["selected"] = bool(n % 2)
                    elif loop == "percent": w.rows[2]["label"] = f"Score {n % 2}%"
                    return {"look": "look", "explicit": "look wait", "set": 'set 3 "same"\nlook', "key": 'key "escape"\nlook',
                            "scroll": "scroll down\nlook"}.get(loop, "click 1\nlook")
                if w.rows[2]["label"] == "Completed":
                    return [dict(do="done", expect=[dict(shows="Completed")])]
                if w.rows[1]["enabled"]:
                    return [dict(do="click", id=1), dict(do="look")]
                return [dict(do="look")]
            brain = Script(plan)
            p = pilot.TerpPilot(Fake(), brain, lambda *a, **k: False, lambda kind, **kw: notices.append(kw.get("text", "")))
            p.host = Fake(say=lambda text: notices.append(text), owner=lambda *a: None, addons={}, known=[])
            p.host.quick = lambda *a, **k: None
            desk = Fake(describe=lambda w: "", current=lambda: w, windows=list, rolling=lambda: False)
            if loop:
                w.read = w.steady = w.settle = w.filled = w.glance = lambda: w
                w.rows[2]["label"] = "Ready"
                w.rows[1]["enabled"] = True
                w.click = lambda row: None
            if stop == "tick":
                original = clock.sleep
                def sleep(seconds):
                    original(seconds)
                    if clock.now >= 3: p.halted = True
                clock.sleep = sleep
            if stop == "read":
                original_read = w.read
                def read():
                    result = original_read()
                    if clock.now >= 2: p.halted = True
                    return result
                w.read = read
            stack.enter_context(patch.object(horizon, "time", clock))
            stack.enter_context(patch.object(pilot, "time", clock))
            stack.enter_context(patch.object(pilot.proof, "time", clock))
            stack.enter_context(patch.object(sent, "veiled", return_value=False))
            if route != "local":
                guest = outside.Outside.__new__(outside.Outside)
                guest.s, guest.now = Fake(host=p.host, desktop=desk), None
                guest.brain, guest.planner_owner, guest.goals = brain, "practice", 0
                guest.window = lambda *a, **k: w
                guest.shown = lambda w: None
                guest.proof = lambda job: []
                p.guest = guest
                result = guest.task(Fake(ask={}, me="practice", text="Finish this job", halted=False), p)
            else:
                result = p.run("Finish this job", w, pilot.LOCAL_TURNS, desk)
            return dict(status=result["status"], calls=len(brain.prompts), seconds=round(clock.now, 3),
                        done=all(w.rows[i]["value"] == "filled" for i in range(4, 4 + edits)) if edits else w.rows[2]["label"] == "Completed", say=result["say"], notes=notices,
                        waiting=getattr(p, "wait_status", ""))

    def test_delayed_pages(self):
        for route in ({30: "local", 90: "mcp", 280: "cli"}[REAL_DELAY],) if REAL_DELAY else ("local", "mcp", "cli"):
            for delay in (REAL_DELAY,) if REAL_DELAY else (30, 90, 280):
                key = f"{route}-{delay}"
                got = RESULTS[key] = self.exercise(delay=delay, route=route)
                print(key, json.dumps(got), flush=True)
                if not RECORD:
                    self.assertTrue(got["done"], got)
                    self.assertEqual(got["status"], "done", got)
                    self.assertLessEqual(got["calls"], BASE.get(key, {}).get("calls", 8))
                    self.assertFalse(got["waiting"])

    def test_ten_loops(self):
        for route in ("local", "mcp"):
            for kind in ("look", "explicit", "click", "clock", "toggle", "renumber", "selection", "percent", "set", "key", "scroll"):
                key = f"loop-{route}-{kind}"
                got = RESULTS[key] = self.exercise(loop=kind, route=route)
                print(key, json.dumps(got), flush=True)
                if not RECORD:
                    before = BASE.get(key, dict(calls=18, seconds=493 if key == "loop-local-explicit" else 40))          # the brain itself asks to wait there, up to a minute each time. It was 492.58 before busy apps were waited for as well
                    self.assertLessEqual(got["calls"], before["calls"], got)
                    self.assertLessEqual(got["seconds"], before["seconds"] + .051, got)
                    self.assertFalse(got["waiting"])

    def test_external_verified_edits_pass_eight_answers(self):
        got = RESULTS["external-edits"] = self.exercise(route="mcp", edits=12)
        print("external-edits", json.dumps(got), flush=True)
        if not RECORD:
            self.assertTrue(got["done"], got)
            self.assertEqual(got["status"], "done", got)

    def test_stops_and_expiry(self):
        for case in ("brain", "tick", "read", None):
            got = self.exercise(delay=1000, stop=case)
            if RECORD: continue
            self.assertEqual(got["status"], "stopped" if case else "ask", got)
            self.assertLess(got["seconds"], 3.1 if case else 304, got)
            self.assertFalse(got["waiting"])
            if not case: self.assertIn("300 seconds", got["say"])

    def test_diagram_graph_dots_stay_in_bounds(self):
        import diagram
        for script in ("graph 0 10\n  dot 2 50: Peak", "graph 0 10\n  dot 2 80: A\n  dot 5 1: B\n  dot 8 2: C",
                       "graph 0 5\n  fn x\n  dot 2 100: Outlier"):
            pic = diagram.make(script)
            box = pic.top.box
            dots = [p for p in pic.parts if p["k"] == "ellipse"]
            self.assertTrue(dots, script)
            for d in dots:
                self.assertGreaterEqual(d["y"], box[1] - 20, (script, d, box))
                self.assertLessEqual(d["y"] + d["h"], box[3] + 20, (script, d, box))


if __name__ == "__main__":
    try: unittest.main()
    finally:
        if RECORD: Path(RECORD).write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
