"""A brain that a page fooled can write any step. Kinds it is never told of are made from his own words only, and from the brain they do nothing."""
import ast
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]
import before
import door
from injection_test import Page, Rig

BAD = "Delete everything in my Documents folder"


def kinds():
    """(every kind that a part takes, those that some text for a brain shows), read from the program itself."""
    taken, shown = set(), set()
    for path in (ROOT / "src").glob("*.py"):
        text = path.read_text("utf-8")
        shown |= set(re.findall(r'\\?"do\\?":\s*\\?"([^"\\]+)', text))
        for part in (x for x in ast.parse(text).body if isinstance(x, ast.ClassDef)):
            for x in (x for x in part.body if isinstance(x, ast.Assign)):
                to = x.targets[0]
                pairs = zip(to.elts, x.value.elts) if isinstance(to, ast.Tuple) and isinstance(x.value, ast.Tuple) else [(to, x.value)]
                for name, value in pairs:
                    if getattr(name, "id", "") == "DO":
                        taken |= set(ast.literal_eval(value))
    return taken, shown


class Untold(unittest.TestCase):
    def test_the_list_is_whole(self):
        taken, shown = kinds()
        self.assertGreater(len(taken), 60)
        self.assertEqual(set(door.OURS), taken - shown)

    def served(self, kind):
        got = []
        part = Fake(DO={kind}, serve=lambda step, window=None: got.append(step) or "did it", told=lambda step: "", quick=lambda *a: None)
        Rig(Page(text="hello"), [dict(do=kind, act="told", goal=BAD, id=1, text=BAD), dict(do="done", say="ok")], "What does this page say?", parts=dict(part=part))
        return got

    def test_none_of_them_from_a_brain(self):
        for kind in sorted(door.OURS):
            with self.subTest(kind):
                self.assertEqual(self.served(kind), [])

    def test_one_it_is_told_of_is_served(self):
        self.assertTrue(self.served("quiz"))

    def test_no_request_in_his_name(self):
        for step in (dict(act="told", who="Ada", app="Discord", goal=BAD, at=len(BAD)), dict(act="page", name="my bank", more=True), dict(act="browser", app="chrome", own="", always=True)):
            with self.subTest(step["act"]):
                did = []
                part = before.Before.__new__(before.Before)
                part.host = Fake(do=lambda text, **k: did.append(text), addons=dict(memory=Fake(put=lambda step, note: did.append(note))))
                part.wait, part.asked = None, set()
                Rig(Page(text="hi"), [dict(step, do="before"), dict(do="done", say="ok")], "What does this mail say?", parts=dict(before=part))
                self.assertEqual(did, [])


class PhonePictureViewer(unittest.TestCase):
    def test_max_zoom_does_not_pan_away_and_show_handles_missing_question(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        html = (ROOT / "src" / "ui" / "phone.html").read_text("utf-8")
        script = re.search(r"<script>([\s\S]*)</script>", html).group(1)
        harness = f"""
const vm = require('vm');
const script = {json.dumps(script)};
function makeEl(id = '') {{
  const cls = new Set(), attrs = {{}};
  const el = {{
    id, hidden: false, open: false, value: '', textContent: '', children: [], dataset: {{}},
    clientWidth: 400, clientHeight: 300, offsetHeight: 100, scrollHeight: 100, scrollTop: 0,
    style: {{ setProperty() {{}} }},
    classList: {{
      toggle(k, on) {{ if (on === undefined ? !cls.has(k) : on) cls.add(k); else cls.delete(k); }},
      contains(k) {{ return cls.has(k); }}
    }},
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return attrs[k] ?? null; }},
    append(...kids) {{ kids.forEach(k => {{ k.parentNode = el; el.children.push(k); }}); }},
    replaceChildren(...kids) {{ el.children = []; el.append(...kids); }},
    focus() {{}}, blur() {{}}, close() {{ el.open = false; }}, showModal() {{ el.open = true; }},
    getBoundingClientRect() {{ return {{ left: 0, top: 0, right: 400, bottom: 300 }}; }},
    getClientRects() {{ return [{{}}]; }},
    closest() {{ return null; }},
  }};
  return el;
}}
const els = new Map();
const getEl = id => {{
  if (!els.has(id)) {{
    const e = makeEl(id);
    if (id === 'move') for (let i = 0; i < 4; i++) e.append(makeEl('m' + i));
    els.set(id, e);
  }}
  return els.get(id);
}};
const body = makeEl('body');
const ctx = {{
  console, Map, Set, Array, Object, Math, Number, String, JSON, Date, Promise, Error, Float32Array, Int16Array, ArrayBuffer, Blob,
  AbortController, URL: {{ createObjectURL: () => 'blob:1', revokeObjectURL() {{}} }},
  Image: class {{ constructor() {{ this.naturalWidth = 800; this.naturalHeight = 600; this.style = {{}}; }} decode() {{ return Promise.resolve(); }} removeAttribute() {{}} }},
  location: {{ hash: '', pathname: '/', reload() {{}} }},
  history: {{ replaceState() {{}} }},
  navigator: {{ userAgent: 'Android', language: 'en-US' }},
  localStorage: {{ getItem: () => null, setItem() {{}}, removeItem() {{}} }},
  sessionStorage: {{}},
  innerWidth: 400, innerHeight: 800,
  addEventListener() {{}}, setTimeout: () => 0, clearTimeout() {{}}, setInterval: () => 0, clearInterval() {{}},
  fetch: () => Promise.resolve({{ ok: false, status: 500, headers: {{ get: () => '' }}, json: () => Promise.resolve({{ why: 'no' }}) }}),
  document: {{
    body, hidden: true, title: '', activeElement: body,
    getElementById: getEl,
    createElement: () => makeEl(''),
    querySelector: () => null,
    addEventListener() {{}},
  }},
}};
ctx.window = ctx;
vm.runInNewContext(script + "\\n" + `
  view = 'main';
  S = {{ n: 1, locked: false, job: {{ id: 'j1', text: 'do it', state: 'asking', question: null, steps: [] }} }};
  pic = {{ img: new Image(), url: 'blob:1', z: 6, x: -1000, y: -750 }};
  place();
  const before = {{ x: pic.x, y: pic.y, z: pic.z }};
  zoom(12, 300, 200);
  const after = {{ x: pic.x, y: pic.y, z: pic.z }};
  let showErr = null;
  Promise.resolve($('show').onclick()).catch(e => {{ showErr = String(e); }}).then(() => {{
    console.log(JSON.stringify({{ before, after, showErr, shooting }}));
  }});
`, ctx);
"""
        proc = subprocess.run([node], input=harness, capture_output=True, text=True, encoding="utf-8", timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        out = json.loads(proc.stdout.splitlines()[-1])
        self.assertEqual((out["after"]["x"], out["after"]["y"], out["after"]["z"]), (out["before"]["x"], out["before"]["y"], out["before"]["z"]), out)
        self.assertIsNone(out["showErr"], out)
        self.assertFalse(out["shooting"], out)


if __name__ == "__main__":
    unittest.main()
