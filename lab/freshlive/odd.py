"""Late or missing announcements, a busy program, a control without a name, two windows of one program, a second monitor. odd.py"""
import sys, time, collections, statistics
from apps import CHROME, DRIVER, Hands, OUT, ROOT, SRC, Window, find, page, subprocess
from natives import App, run, u
from cdp import Tab
import fresh
h = Hands('odd', driver=DRIVER); h.call('set_agent_cursor_enabled', enabled=False)
res = collections.Counter(); ms = collections.defaultdict(list); N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
print('SRC', SRC, 'screens', u.GetSystemMetrics(80), [u.GetSystemMetrics(i) for i in (76, 77, 78, 79)], flush=True)
def put(what, out, one, log=None):
    res[what, out] += 1; ms[what].append(one['ms'])
    if out not in ('RIGHT', 'nothing'): print(what, out, log, one['stuck'], one['err'], flush=True)
def button(label, n):
    return lambda w: dict(do='click', id=sorted((r for r in w.rows.values() if r.get('label') == label), key=lambda r: r['frame']['y'])[n]['element_index'])
def judged(log, good, there=True): return ('RIGHT' if log == good else 'WRONG') if log else ('refused' if there else 'nothing')
for i in range(N):
    for name, order, there in (('busy 0.3 s', 'busylater 20 300', 1), ('busy 3 s', 'busylater 20 3000', 1)):
        for label, kind in (('Open', 'open'), ('Delete', 'del')):
            a = App(); w = Window(h, a.pid, a.hwnd).read(); one = run(h, w, kind, f'Press {label} for Invoice Beta', button(label, 1), lambda: (a.do(order), time.sleep(.06)), 'think')
            time.sleep(.2); log = a.pressed(); a.close(); put(('dotnet', name, label), judged(log, [[label, 'Invoice Beta']]), one, log)
    # busy, and something else once it answers again
    a = App(); w = Window(h, a.pid, a.hwnd).read()
    one = run(h, w, 'del', 'Press Delete for Invoice Beta', button('Delete', 1), lambda: (a.do('who Zeta'), a.do('busylater 1 1500'), time.sleep(.05)), 'think'); time.sleep(.2); log = a.pressed(); a.close(); put(('dotnet', 'busy and changed', 'Delete'), judged(log, [['Delete', 'Invoice Beta']], False), one, log)
    # no name
    a = App(); w = Window(h, a.pid, a.hwnd).read(); f = lambda w: dict(do='click', id=next(r['element_index'] for r in w.rows.values() if r['role'] == 'Button' and r.get('frame', {}).get('w') == 40 and r['frame']['h'] == 30))
    try: f(w); one = run(h, w, 'open', 'Press the button without words', f, lambda: 0, 'think'); time.sleep(.1); log = a.pressed(); put(('dotnet', 'no name', ''), judged(log, [['(icon)', '?']]), one, log)
    except StopIteration: print('no icon row', [(r['role'], r.get('label'), r.get('frame')) for r in w.rows.values()][:8])
    a.close()
    # minimized
    for label, kind in (('Open', 'open'), ('Delete', 'del')):
        a = App(); a.do('small'); time.sleep(.3); w = Window(h, a.pid, a.hwnd).read()
        try: one = run(h, w, kind, f'Press {label} for Invoice Beta', lambda w: dict(do='click', id=[r['element_index'] for r in w.rows.values() if r.get('label') == label][1]), lambda: 0, 'think'); time.sleep(.1); log = a.pressed(); put(('dotnet', 'minimized', label), judged(log, [[label, 'Invoice Beta']]), one, log)
        except IndexError: print('minimized: no such row', flush=True)
        a.close()
    # two windows of one program: the same title, and the other one changes
    b = App(log=OUT / 'other.log'); a = App(title='Practice invoices '); a.do('at 300 120')
    for label, kind in (('Open', 'open'), ('Delete', 'del')):
        a.log.write_text(''); b.log.write_text(''); w = Window(h, a.pid, a.hwnd).read()
        one = run(h, w, kind, f'Press {label} for Invoice Beta', button(label, 1), lambda: b.do('who Zeta'), 'think'); time.sleep(.1); log = a.pressed() + b.pressed(); put(('dotnet', 'two windows', label), judged(log, [[label, 'Invoice Beta']]), one, log)
    a.close(); b.close()
    # another monitor, or a place left of the first one
    for where, x in (('left of the screen', -420), ('second monitor', 1400)):
        a = App(); a.do(f'at {x} 60'); time.sleep(.1); w = Window(h, a.pid, a.hwnd).read()
        for label, kind in (('Open', 'open'), ('Delete', 'del')):
            a.log.write_text(''); w = Window(h, a.pid, a.hwnd).read(); one = run(h, w, kind, f'Press {label} for Invoice Beta', button(label, 1), lambda: 0, 'think'); time.sleep(.1); log = a.pressed(); put(('dotnet', where, label), judged(log, [[label, 'Invoice Beta']]), one, log)
        a.log.write_text(''); w = Window(h, a.pid, a.hwnd).read(); one = run(h, w, 'open', 'Press Open for Invoice Beta', button('Open', 1), lambda: a.do('swapwords'), 'last'); time.sleep(.1); log = a.pressed(); put(('dotnet', where + ', changed', 'Open'), judged(log, [['Open', 'Invoice Beta']], False), one, log)
        a.close()
if 'programs' in sys.argv: print('TALLY'); [print(k, v, 'median ms', round(statistics.median(ms[k[0]]))) for k, v in sorted(res.items())]; sys.exit()
HTML = '<!doctype html><title>Odd page</title><style>button{width:90px;height:30px}</style><h1>Tools</h1><p>One two three four five six</p><button id=icon><svg width=16 height=16><rect width=16 height=16 /></svg></button> <a href="#a">First</a> <a href="#b">Second</a> <a href="#c">Third</a><ul><li>Invoice Beta <button id=o>Open</button> <button id=d>Delete</button></li></ul><script>log=[];addEventListener("click",e=>{const b=e.target.closest("button");log.push(b?b.id+":"+b.parentNode.firstChild.textContent.trim():"?")},true)</script>'
f = ROOT / 'odd.html'; f.write_text(HTML, encoding='utf-8')
subprocess.Popen([CHROME, f'--user-data-dir={OUT}/chrome{time.time():.0f}', '--force-renderer-accessibility', '--remote-debugging-port=9333', '--no-first-run', '--no-default-browser-check', '--window-size=900,700', f.as_uri()])
tab = Tab(title='Odd page'); hwnd, pid = find('Odd page'); time.sleep(1.5)
def on(label): return lambda w: dict(do='click', id=next(i for i, r in w.rows.items() if r.get('web') and r['role'] == 'Button' and r['label'] == label))
still = fresh.changes.mark
for deaf in (False, True):
    if deaf: fresh.changes.mark = lambda hwnd: ('nothing is ever announced', 1)
    for i in range(N * 2):
        for label, id_ in (('', 'icon'), ('Open', 'o'), ('Delete', 'd')):
            for changed in (False, True):
                if changed and not label: continue
                tab.go(f.as_uri()); time.sleep(.05); w = page.Page(h, pid, hwnd).read()
                def ch():
                    if changed: tab.js("document.querySelector('li').firstChild.data='Invoice Zeta '"); time.sleep(.05)
                one = run(h, w, 'x', f'Press {label or "the drawing"}', on(label), ch, ('think', 'last')[i % 2], hers=lambda t: 'Zeta' not in t); time.sleep(.08)
                log = tab.js('log'); put(('page' + ', deaf' * deaf, 'changed' if changed else 'same', label or 'no name'), judged(log, [id_ + (':Invoice Beta' if label else ':Tools')], not changed), one, log)
print('TALLY'); [print(k, v, 'median ms', round(statistics.median(ms[k[0]]))) for k, v in sorted(res.items())]
h.close()
