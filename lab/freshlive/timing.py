"""100 ordinary steps per app through TerpPilot.run and act, a different control each time. timing.py COUNT [APP...]"""
import json, statistics, sys, time
from apps import DRIVER, Hands, OUT, SRC, Script, TITLES, TerpPilot, window
import pilot
try: import stepfresh
except ImportError: stepfresh = None
PAIRED = 'paired' in sys.argv; N, names = int(sys.argv[1]), [x for x in sys.argv[2:] if x != 'paired'] or list(TITLES)
gate, acts, late = [0.], [], []
def timed(holder, name, static=False):
    old = getattr(holder, name)
    def new(*a, **k):
        t = time.perf_counter()
        try: return old(*a, **k)
        finally: gate[0] += time.perf_counter() - t
    setattr(holder, name, staticmethod(new) if static else new)
if stepfresh:
    for n in ('__init__', 'early', 'verify'):
        if hasattr(stepfresh.Step, n): timed(stepfresh.Step, n)
    if hasattr(stepfresh, 'front'): timed(stepfresh, 'front')
    if hasattr(stepfresh, 'Background'): timed(stepfresh.Background, 'sample', True)
class Off:
    def __init__(self, window, step, *a, **k): self.full, self.step = False, step
    def begin(self, window, step): self.step = step
    def follows(self, *a): return True
    def early(self, *a): pass
    def stands(self, row): return False
    def verify(self, id=None): return id
On = stepfresh and stepfresh.Step
real = pilot.TerpPilot.act
def act(self, step, window, *a, **k):
    reads = [0]; read = window.read
    def counted(*x, **y): reads[0] += 1; return read(*x, **y)
    window.read = counted
    t, gate[0] = time.perf_counter(), 0.
    try: return real(self, step, window, *a, **k)
    finally:
        del window.read
        acts.append(((time.perf_counter() - t) * 1000, gate[0] * 1000, reads[0], step['do']))
pilot.TerpPilot.act = act
def m(x): x = sorted(x); return dict(n=len(x), median=round(statistics.median(x), 2), p95=round(x[int(.95 * (len(x) - 1))], 2), max=round(x[-1], 2)) if x else None

def chooser(name, w):
    def rows(role, ok=lambda r: True): return [(i, r) for i, r in w.rows.items() if r['role'] == role and r.get('label') and r.get('enabled') is not False and ok(r)]
    def pick(i):
        if name == 'Notepad':
            ed = rows('Edit')[0][0]
            return [dict(do='click', id=ed), dict(do='set', id=ed, value=f'Practice text {i}'), dict(do='type', text=f' more {i}'), dict(do='key', keys='ctrl+home'), dict(do='key', keys='right')][i % 5]
        if name == 'Settings':
            nav = [x for x in rows('ListItem') if x[1]['label'] in ('System', 'Bluetooth & devices', 'Network & internet', 'Personalization', 'Apps', 'Accounts', 'Time & language', 'Gaming', 'Accessibility', 'Privacy & security')]
            return dict(do='click', id=nav[i % len(nav)][0])
        if name == 'Explorer':
            f = rows('ListItem', lambda r: r['label'].startswith('Row-')); return dict(do='click', id=f[i % len(f)][0])
        if name == 'Calc':
            b = [x for x in rows('Button') + rows('CheckBox') if x[1]['label'].split(' (')[0] in ('Bold', 'Italic', 'Align Left', 'Align Center', 'Align Right', 'Wrap Text', 'Align Top', 'Align Bottom', 'Center Vertically', 'Percent', 'Currency', 'Number', 'Date')]
            return [dict(do='click', id=b[i % len(b)][0]), dict(do='type', text=str(i)), dict(do='key', keys='down'), dict(do='key', keys='up'), dict(do='click', id=b[(i * 3 + 1) % len(b)][0])][i % 5]
        if i % 10 == 9: return dict(do='scroll', way='down')
        b = rows('CheckBox') + rows('Button', lambda r: r['label'].startswith('Details')); return dict(do='click', id=b[(i * 7) % len(b)][0])
    return pick

h = Hands('timing', driver=DRIVER); h.call('set_agent_cursor_enabled', enabled=False)
out = []
print('SRC', SRC, 'driver', h.version, sys.version.split()[0], flush=True)
for name in names:
    w = window(h, name); w.read(); reads = []
    for _ in range(5): t = time.perf_counter(); w.read(); reads.append((time.perf_counter() - t) * 1000)
    pick, rows_, fails = chooser(name, w), [], []
    for j in range(N * (1 + PAIRED)):
        i = j // 2 if PAIRED else j; off = PAIRED and (j + i) % 2
        if PAIRED: stepfresh.Step = Off if off else On
        sent = []
        def plan(prompt):
            if sent: return [dict(do='answer', say='Practice step returned.')]
            sent.append(pick(i)); label = (w.rows.get(sent[0].get('id')) or {}).get('label'); sent.append(label)
            return [sent[0], dict(do='answer', say='Practice step returned.')]
        p = TerpPilot(h, Script(plan), lambda *a: True); del acts[:]
        try: r = p.run('Perform the practice control step.', w, turns=3)
        except Exception as e: r = dict(steps=[], say=repr(e))
        one = dict(i=i, off=off, step=sent[0] if sent else None, label=sent[1] if sent else None, done=len(r.get('steps', [])), acts=[[round(x, 2) if isinstance(x, float) else x for x in a] for a in acts], say=str(r.get('say'))[:160], told=p.told[:2], stuck=[str(x)[:200] for x in (p.stuck or ())])
        rows_.append(one)
        if one['done'] != 1: fails.append(one)
    if PAIRED:
        A, B = ([x['acts'][0][0] for x in rows_ if x['done'] == 1 and x['acts'] and bool(x['off']) == o] for o in (False, True)); by = {}
        for x in rows_:
            if x['done'] == 1 and x['acts']: by.setdefault(x['i'], {})[bool(x['off'])] = x['acts'][0][0]
        print('PAIRED', name, 'with', m(A), 'without', m(B), 'difference', m([v[False] - v[True] for v in by.values() if len(v) == 2]), flush=True)
    ok = [x['acts'][0] for x in rows_ if x['done'] == 1 and x['acts'] and not x['off']]
    res = dict(app=name, src=SRC, asked=N, done=len(ok), read=m(reads), act=m([a[0] for a in ok]), added=m([a[1] for a in ok]), reads=round(sum(a[2] for a in ok) / max(1, len(ok)), 2), bydo={d: m([a[1] for a in ok if a[3] == d]) for d in {a[3] for a in ok}}, fails=fails[:4], nfails=len(fails))
    print('RESULT', json.dumps(res, default=str), flush=True); out.append(dict(res, rows=rows_))
    json.dump(out, open(f'{OUT}/timing{"-paired" * PAIRED}-{SRC[-4:].strip("/")}.json', 'w'), default=str)
h.close()
