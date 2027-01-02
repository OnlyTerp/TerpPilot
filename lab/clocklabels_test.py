"""Windows reminder dates and noon qualifiers, using only the parser and a fixed clock."""
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import reflex, when


def examples():
    for label in ("2/29", "29/2", "03/04/27", "2/29 in the evening"):
        yield f"remind me to water plants {label} at 6 pm", None
        yield f"remind me at 6 pm to water plants {label}", None
        yield f"at 6 pm remind me to water plants {label}", None
    for task in ("read chapter 3/4", "install version 2.2", "call 555-02-29", "pay 2/3 of the rent", "buy tickets for 2/29"):
        yield f"remind me at 5 pm to {task}", ("2026-12-25", "17:00", "to " + reflex.plain(task))
    for label in ("on Weds", "on Weds evening", "on the 2nd Tue of March", "on the last Tue of March",
                  "on Australia Day", "on Christmas Day 2027", "in March 2027"):
        yield f"remind me to call Ana {label} at 06:30 PM", None
        yield f"at 06:30 PM remind me to call Ana {label}", None
    for phrase in ("at 12 noon tonight", "tonight at 12 noon", "tomorrow evening at 12 noon", "at half past midnight pm"):
        yield "wake me " + phrase, None
    yield "remind me to call Ana on Sunday quarter past noon", ("2026-12-27", "12:15", "to call ana")
    yield "remind me to call Ana on February 29 half past noon", ("2028-02-29", "12:30", "to call ana")
    yield "remind me to call Ana on February 29 at 06:30 PM", ("2028-02-29", "18:30", "to call ana")
    yield "remind me to call Ana on Feb 29 at 6 pm", None
    yield "wake me at 12 midnight tonight", ("2026-12-26", "00:00", None)
    yield "remind me at 6 pm to buy tickets for New Year's Day 2027", ("2026-12-25", "18:00", "to buy tickets for new year's day 2027")
    yield "remind me to buy the second sun cream at 5", ("2026-12-25", "17:00", "to buy the second sun cream")
    yield "remind me to look at the 2027 budget at 5", ("2026-12-25", "17:00", "to look at the 2027 budget")


def check():
    now = dt.datetime(2026, 12, 25, 9).timestamp()
    errors = []
    for count, (phrase, want) in enumerate(examples(), 1):
        step = when.asked(reflex.plain(phrase), now)
        got = step and (step.get("on"), step.get("at"), step.get("for"))
        if got != want:
            errors.append((phrase, want, got))
    print(f"{count-len(errors)} of {count} clock labels")
    assert not errors, errors


def repeated_hour():
    first = dt.datetime(2027, 11, 7, 1, 30)
    second = first.replace(fold=1)
    if second.timestamp() <= first.timestamp():
        print("Local clock has no repeated hour at the fixture date")
        return
    for fold in (0, 1):
        now = first.replace(minute=40, fold=fold).timestamp()
        for day, later in (("", 1), (" on Sunday", 7), (" on Monday", 1), (" every Sunday", 7)):
            step = when.asked(reflex.plain(f"remind me{day} at 01:30 am to call"), now)
            want = first + dt.timedelta(days=later) if fold or day == " on Monday" else second
            assert when.row(step, now)["at"] == want.timestamp(), (step, now, want)
    print("8 of 8 repeated-hour checks")


def practice_chat_races():
    node = shutil.which("node")
    if not node:
        print("Skipping practice.html check: node not found")
        return
    html = (Path(__file__).resolve().parents[1] / "src" / "ui" / "practice.html").read_text("utf-8")
    script = re.search(r"<script>([\s\S]*)</script>", html).group(1)
    harness = f"""
const vm = require('vm');
const script = {json.dumps(script)};
let now = 0, timers = [], nextId = 1;
const flush = () => new Promise(r => setImmediate(r));
async function advance(ms) {{
  const end = now + ms;
  await flush();
  while (true) {{
    timers.sort((a, b) => a.at - b.at);
    const next = timers.find(t => t.at <= end);
    if (!next) break;
    timers = timers.filter(t => t !== next);
    now = next.at;
    next.fn();
    await flush();
  }}
  now = end;
  await flush();
}}
function makeEl(tag, id = '') {{
  const cls = new Set();
  const el = {{
    tagName: tag, id, children: [], dataset: {{}}, hidden: false, scrollTop: 0,
    style: {{ setProperty(k, v) {{ this[k] = v; }} }},
    classList: {{
      add(...a) {{ a.forEach(x => cls.add(x)); }},
      remove(...a) {{ a.forEach(x => cls.delete(x)); }},
      toggle(k, on) {{ if (on === undefined ? !cls.has(k) : on) cls.add(k); else cls.delete(k); }},
      contains(k) {{ return cls.has(k); }}
    }},
    setAttribute() {{}}, focus() {{}}, animate() {{}},
    append(...kids) {{ kids.forEach(k => {{ el.children.push(typeof k === 'string' ? {{ textContent: k, tagName: '#text' }} : k); }}); }},
    replaceChildren(...kids) {{ el.children = []; el.append(...kids); }},
    querySelectorAll(sel) {{ return el.children.filter(c => c.tagName === sel); }},
    get textContent() {{ return el.children.map(c => c.textContent).join(''); }},
    set textContent(v) {{ el.children = v ? [{{ textContent: String(v), tagName: '#text' }}] : []; }},
    get firstChild() {{ return el.children[0] || null; }},
    get lastChild() {{ return el.children[el.children.length - 1] || null; }},
  }};
  return el;
}}
const ids = Object.fromEntries(['name','safe','who','send','field','talk','type','again','real','did','say','lead','note','tries','aloud','all'].map(k => [k, makeEl('div', k)]));
ids.who.append(makeEl('span'), makeEl('b'));
ids.real.append(makeEl('h2'));
const body = makeEl('body'), docEl = makeEl('html');
const ctx = {{
  URLSearchParams, Promise, Math, Object, Array, String, JSON,
  location: {{ search: '?preview=1', port: '1' }},
  innerWidth: 900, innerHeight: 700,
  matchMedia: () => ({{ matches: false }}),
  addEventListener() {{}},
  requestAnimationFrame: () => 0, cancelAnimationFrame() {{}},
  ResizeObserver: class {{ observe() {{}} }},
  setTimeout(fn, ms = 0) {{ const id = nextId++; timers.push({{ id, at: now + ms, fn }}); return id; }},
  clearTimeout(id) {{ timers = timers.filter(t => t.id !== id); }},
  performance: {{ now: () => now }},
  document: {{
    body, documentElement: docEl, title: '',
    getElementById: id => ids[id],
    createElement: t => makeEl(t),
    createElementNS: (_, t) => makeEl(t),
  }},
}};
ctx.window = ctx;
vm.runInNewContext(script, ctx);
const W = {{ title: 'P', name: 'Practice', safe: 'Safe', friend: 'Sam', send: 'Send', empty: 'Msg', talk: 'Chat', sent: 'Sent', reply: 'Hey!', type: 'Type', again: 'Again', heard: 'You said', real: 'Real', did: ['A'], old: [[0, 'Old']] }};
(async () => {{
  await ctx.preview({{ words: W, n: 1, step: 'write', say: 'write hello', draft: '', sent: [] }});
  // Case 1: state refresh arrives during the 420ms heard-highlight delay for a new draft
  const p1 = ctx.preview({{ n: 2, step: 'fix', say: 'fix it', heard: 'write hello', good: true, draft: 'Hello', sent: [] }});
  await advance(100);
  const p2 = ctx.preview({{ n: 2, step: 'fix', say: 'fix it', heard: 'write hello', good: true, draft: 'Hello', sent: [], type: true }});
  await advance(2000);
  await Promise.all([p1, p2]);
  const draftAfterRefresh = ids.field.textContent;

  // Case 2: restart ("Practise once more") arrives while the 320ms send animation is in flight
  const s1 = ctx.preview({{ n: 3, step: 'scroll', say: 'scroll', draft: '', sent: ['Hello'] }});
  await advance(100);
  const s2 = ctx.preview({{ n: 4, step: 'write', say: 'write hello', draft: 'Fresh', sent: [] }});
  await advance(2000);
  await Promise.all([s1, s2]);
  const talkAfterRestart = ids.talk.children.map(c => c.textContent);
  const draftAfterRestart = ids.field.textContent;
  console.log(JSON.stringify({{ draftAfterRefresh, talkAfterRestart, draftAfterRestart }}));
}})().catch(e => {{ console.error(e); process.exit(1); }});
"""
    proc = subprocess.run([node], input=harness, capture_output=True, text=True, encoding="utf-8", timeout=10)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    out = json.loads(proc.stdout.splitlines()[-1])
    assert out["draftAfterRefresh"] == "Hello", out
    assert out["talkAfterRestart"] == ["Old"], out
    assert out["draftAfterRestart"] == "Fresh", out
    print("2 of 2 practice chat race checks")


if __name__ == "__main__":
    check()
    repeated_hour()
    practice_chat_races()
