"""Direct OMP setup in disposable Windows folders. No live OMP, MCP or sessions."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from here import ROOT, SCRATCH

sys.path.insert(0, ROOT)
from agent_connect import link_files, mailbox
from agent_connect.adapters import omp


class Outbound(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.enterContext(patch.object(omp, "agent_dir", return_value=str(home)))
        self.enterContext(patch.object(omp, "program", return_value="fake-omp"))
        self.config = home / "mcp.json"
        self.config.write_bytes(b"unrelated configuration")
        self.ext = home / "extensions" / "terppilot.ts"
        self.adapter = omp.OmpAdapter()
        self.stopped = False

    def tearDown(self):
        self.assertEqual(self.config.read_bytes(), b"unrelated configuration")
        self.assertEqual(list(self.ext.parent.glob("*.tmp")), [])

    def install(self):
        self.adapter.ensure_outbound(lambda: self.stopped)

    def test_partial_write_never_published_and_retry_is_idempotent(self):
        write = link_files.files.WriteFile

        def partial(handle, data):
            return write(handle, data[:17])

        def interrupted(handle, data):
            partial(handle, data)
            raise OSError("interrupted")

        for fault in (partial, interrupted):
            with patch.object(link_files.files, "WriteFile", fault), self.assertRaises(omp.ConnectError):
                self.install()
            self.assertFalse(self.ext.exists())
        self.install()
        key = self.adapter.connection()
        self.assertTrue(key)
        self.install()
        self.assertEqual(self.adapter.connection(), key)

    def test_stop_before_or_during_write(self):
        self.stopped = True
        with self.assertRaisesRegex(omp.ConnectError, "Stopped"):
            self.install()
        self.assertFalse(self.ext.parent.exists())
        self.stopped = False
        flush = link_files.files.FlushFileBuffers

        def stop(handle):
            flush(handle)
            self.stopped = True

        with patch.object(link_files.files, "FlushFileBuffers", stop), self.assertRaises(omp.ConnectError) as error:
            self.install()
        self.assertEqual(str(error.exception), mailbox.STOPPED)
        self.assertFalse(self.ext.exists())
        self.stopped = False
        self.install()
        self.assertTrue(self.adapter.connected())

    def test_never_replace_user_file_even_if_added_just_before_rename(self):
        rename = link_files.files.SetFileInformationByHandle

        def insert(handle, operation, info):
            if operation == link_files.files.FileRenameInfo:
                self.ext.write_bytes(b"mine")
            return rename(handle, operation, info)

        with patch.object(link_files.files, "SetFileInformationByHandle", insert), self.assertRaises(omp.ConnectError):
            self.install()
        self.assertEqual(self.ext.read_bytes(), b"mine")
        with self.assertRaises(omp.ConnectError):
            self.install()
        self.assertEqual(self.ext.read_bytes(), b"mine")


class OverlayMates(unittest.TestCase):
    def run_overlay(self, inner_height, probe):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        html = (Path(ROOT) / "ui" / "overlay.html").read_text("utf-8")
        script = re.search(r"<script>([\s\S]*)</script>", html).group(1)
        harness = f"""
const vm = require('vm');
const script = {json.dumps(script)};
function makeEl(tag) {{
  const attrs = {{}};
  const cls = new Set();
  const el = {{
    tagName: tag, children: [], dataset: {{}}, offsetWidth: 80,
    style: {{ setProperty(k, v) {{ this[k] = v; }} }},
    classList: {{
      add(...a) {{ a.forEach(x => cls.add(x)); }},
      remove(...a) {{ a.forEach(x => cls.delete(x)); }},
      toggle(k, on) {{ if (on === undefined ? !cls.has(k) : on) cls.add(k); else cls.delete(k); }},
      contains(k) {{ return cls.has(k); }}
    }},
    setAttribute(k, v) {{ attrs[k] = String(v); }},
    getAttribute(k) {{ return attrs[k] ?? null; }},
    removeAttribute(k) {{ delete attrs[k]; }},
    append(...kids) {{ kids.forEach(k => {{ k.parent = el; el.children.push(k); }}); }},
    prepend(k) {{ k.parent = el; el.children.unshift(k); }},
    replaceChildren(...kids) {{ el.children = []; el.append(...kids); }},
    remove() {{ if (el.parent) el.parent.children = el.parent.children.filter(x => x !== el); }},
    animate() {{ return {{ cancel() {{}}, onfinish: null }}; }},
    get childElementCount() {{ return el.children.length; }},
    get firstChild() {{ return el.children[0] || null; }},
    get lastChild() {{ return el.children[el.children.length - 1] || null; }},
    get firstElementChild() {{ return el.children[0] || null; }},
    get lastElementChild() {{ return el.children[el.children.length - 1] || null; }},
  }};
  return el;
}}
const ids = Object.fromEntries(['#ink', '#touch', '#digits', '#dwell', '#holds', '#mates', '#words'].map(id => [id, makeEl('g')]));
const events = [];
const ctx = {{
  URLSearchParams, Map, Set, Float64Array, Math, Object, Array, Number, String, JSON,
  location: {{ search: '?screen=0&scale=1', host: '127.0.0.1:1' }},
  innerWidth: 800, innerHeight: {inner_height}, devicePixelRatio: 1,
  matchMedia: () => ({{ matches: true }}),
  addEventListener() {{}},
  requestAnimationFrame: () => 0,
  setTimeout: () => 0, clearTimeout() {{}},
  performance: {{ now: () => 1000 }},
  shell: {{
    show() {{ events.push('show'); }},
    hide() {{ events.push('hide'); }},
    room(on) {{ events.push('room:' + on); }},
    on() {{}},
  }},
  document: {{
    fonts: {{ load() {{}} }},
    querySelector: s => ids[s],
    createElement: t => makeEl(t),
    createElementNS: (_, t) => makeEl(t),
  }},
  events,
  result: null,
}};
ctx.window = ctx;
vm.runInNewContext(script + "\\n" + {json.dumps(probe)}, ctx, {{ timeout: 1000 }});
console.log(JSON.stringify(ctx.result));
"""
        proc = subprocess.run([node], input=harness, capture_output=True, text=True, encoding="utf-8", timeout=5)
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        return json.loads(proc.stdout.splitlines()[-1])

    def test_dock_terminates_when_edge_slots_are_saturated(self):
        probe = """
take({ t: 'draw', op: 'here', at: { 0: [0, 0, 800, 180] } });
for (let i = 0; i < 6; i++) {
  take({ t: 'draw', k: 'cursor', who: 'm' + i, name: 'Bot' + i, tone: '#5c9dff', x: 10, y: 10 + i * 28, away: 'covered', state: 'working', says: 'hi' });
}
result = { count: mates.size, ys: [...mates.values()].map(m => m.at[1]) };
"""
        out = self.run_overlay(180, probe)
        self.assertEqual(out["count"], 6)
        self.assertEqual(len(out["ys"]), 6)

    def test_film_mate_never_shows_overlay_and_hides_when_fullscreen_starts(self):
        probe = """
take({ t: 'draw', op: 'here', at: { 0: [0, 0, 800, 600] } });
take({ t: 'draw', k: 'cursor', who: 'a', name: 'Blue', tone: '#5c9dff', x: 100, y: 100, away: 'film', state: 'working', says: 'work' });
const afterFreshFilm = [...events];
const freshVis = mates.get('a').el.style.visibility;
take({ t: 'draw', k: 'cursor', who: 'a', name: 'Blue', tone: '#5c9dff', x: 100, y: 100, away: '', state: 'working', says: 'work' });
const afterVisible = [...events];
take({ t: 'draw', k: 'cursor', who: 'a', name: 'Blue', tone: '#5c9dff', x: 100, y: 100, away: 'film', state: 'working', says: 'work' });
result = { afterFreshFilm, freshVis, afterVisible, finalEvents: [...events], finalVis: mates.get('a').el.style.visibility };
"""
        out = self.run_overlay(600, probe)
        self.assertNotIn("show", out["afterFreshFilm"])
        self.assertEqual(out["freshVis"], "hidden")
        self.assertIn("show", out["afterVisible"])
        self.assertEqual(out["finalVis"], "hidden")
        self.assertEqual(out["finalEvents"][-1], "hide")


if __name__ == "__main__":
    unittest.main()
