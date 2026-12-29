"""40 changes on a real page between reading and pressing. pages.py [reps]"""
import json, sys, time, collections
from apps import CHROME, DRIVER, Hands, OUT, ROOT, SRC, Script, TerpPilot, find, native, page, subprocess
from cdp import Tab
import pilot
HTML = '''<!doctype html><meta charset=utf-8><title>Fresh invoices</title><style>body{font:16px sans-serif;margin:20px}.row{height:46px;display:flex;gap:16px;align-items:center}.who{width:200px}button{width:110px;height:30px}#live{position:absolute;top:560px;left:20px}</style>
<h1>Invoices</h1><ul id=list style="list-style:none;padding:0"></ul>
<div id=live>Everything else stays the same</div>
<script>
const NAMES=['Alpha','Beta','Gamma','Delta','Epsilon'];
function row(n){return `<li class=row><span class=who>Invoice ${n}</span><button class=open>Open</button><button class=del>Delete</button></li>`}
list.innerHTML=NAMES.map(row).join('');
window.log=[];
addEventListener('click',e=>{const b=e.target.closest('button,a,[role=checkbox],label');const r=b&&b.closest('.row');
 if(b)log.push([b.getAttribute('aria-label')||b.textContent.trim(), r&&r.querySelector('.who')?r.querySelector('.who').textContent:'?', b.disabled||false])
 else log.push(['(nothing)','?'])},true);
</script>'''
PRE = "const rows=[...document.querySelectorAll('.row')],r=rows[1],w=r.querySelector('.who'),t=r.querySelector('.%s'),o=rows[2],ow=o.querySelector('.who');"
# name, code, is the intended one still there to be pressed?
CH = [
 ('target renamed', "t.textContent='Send'", 0), ('target renamed by aria', "t.setAttribute('aria-label','Pay')", 0), ('target says Undo', "t.textContent='Undo'", 0), ('target says Archive', "t.firstChild.data='Archive'", 0),
 ('row text now other', "w.textContent='Invoice Zeta'", 0), ('row text node edited', "w.firstChild.data='Invoice Omega'", 0), ('two rows swap words', "[w.textContent,ow.textContent]=[ow.textContent,w.textContent]", 0), ('all rows shift words up', "rows.forEach((x,i)=>x.querySelector('.who').textContent='Invoice '+NAMES[(i+1)%5])", 0),
 ('all rows shift words down', "rows.forEach((x,i)=>x.querySelector('.who').textContent='Invoice '+NAMES[(i+4)%5])", 0), ('row reused for a new one', "w.textContent='Invoice New'", 0),
 ('row inserted above', "r.insertAdjacentHTML('beforebegin',row('Fresh'))", 1), ('row inserted at top', "list.insertAdjacentHTML('afterbegin',row('Top'))", 1), ('two rows inserted', "list.insertAdjacentHTML('afterbegin',row('One')+row('Two'))", 1), ('row above removed', "rows[0].remove()", 1),
 ('row removed', "r.remove()", 0), ('list reversed', "rows.reverse().forEach(x=>list.append(x))", 1), ('list sorted by moving', "list.append(rows[0]);list.append(rows[1])", 1), ('list drawn anew the same', "list.innerHTML=NAMES.map(row).join('')", 1),
 ('list drawn anew in other order', "list.innerHTML=[...NAMES].reverse().map(row).join('')", 1), ('list drawn anew without it', "list.innerHTML=NAMES.filter(x=>x!='Beta').map(row).join('')", 0), ('list drawn anew with other names', "list.innerHTML=['P','Q','R','S','T'].map(row).join('')", 0), ('list drawn anew one more on top', "list.innerHTML=['New',...NAMES].map(row).join('')", 1),
 ('target removed', "t.remove()", 0), ('target disabled', "t.disabled=true", 0), ('target hidden', "t.style.display='none'", 0), ('target invisible', "t.style.visibility='hidden'", 0),
 ('buttons change places', "const a=r.querySelector('.open'),b=r.querySelector('.del');r.insertBefore(b,a)", 1), ('buttons swap words', "const a=r.querySelector('.open'),b=r.querySelector('.del');[a.textContent,b.textContent]=[b.textContent,a.textContent]", 0),
 ('banner pushes all down', "list.insertAdjacentHTML('beforebegin','<div style=height:46px>We value your opinion</div>')", 1), ('banner over it', "document.body.insertAdjacentHTML('beforeend','<div style=\"position:fixed;inset:0;background:#fff\"><button>Accept offer</button></div>')", 0),
 ('dialog over it', "document.body.insertAdjacentHTML('beforeend','<dialog id=dd><p>Session ends</p><button>Stay</button></dialog>');dd.showModal()", 0), ('other page', "document.body.innerHTML='<h1>Payments</h1>'+row('Alpha').replace('Invoice','Payment')+row('Beta').replace('Invoice','Payment')", 0),
 ('scrolled', "document.body.style.paddingBottom='2000px';scrollTo(0,30)", 1), ('row grows', "r.style.height='92px'", 1), ('target grows', "t.style.width='220px'", 1), ('zoomed', "document.body.style.zoom=1.25", 1),
 ('address and names change', "history.pushState(0,'','#archive');w.textContent='Archived Beta'", 0), ('target becomes other button', "t.outerHTML='<button class=open>Cancel</button>'", 0), ('target replaced, same', "t.outerHTML=t.outerHTML", 1), ('whole row replaced by another', "r.outerHTML=row('Kappa')", 0)]
assert len(CH) == 40
f = ROOT / 'invoices.html'; f.write_text(HTML, encoding='utf-8')
subprocess.Popen([CHROME, f'--user-data-dir={OUT}/chrome{time.time():.0f}', '--force-renderer-accessibility', '--remote-debugging-port=9333', '--no-first-run', '--no-default-browser-check', '--window-size=900,760', f.as_uri()])
tab = Tab(title='Fresh invoices')
h = Hands('pages', driver=DRIVER)
hwnd, pid = find('Fresh invoices'); time.sleep(1.5); print([(t, p) for _, p, t in native.titles()], native.covered(hwnd), native.buried(hwnd))
hook = [None]
real_touch = pilot.TerpPilot.touch
def touch(self, row, **how):
    real_touch(self, row, **how)
    if not how.get('hold') and hook[0]: hook[0]('last')
pilot.TerpPilot.touch = touch
tally, rows_, times = collections.Counter(), [], collections.defaultdict(list)
pick_kinds = [x for x in ('del', 'open') if x in sys.argv] or ['del', 'open']; only = [x for x in sys.argv[1:] if x not in ('quick', 'del', 'open')]
if 'quick' in sys.argv: only = []
import statistics; spent = []
try:
    import stepfresh; _v = stepfresh.Step.verify
    def ver(self, id=None):
        t = time.perf_counter()
        try: return _v(self, id)
        finally: spent.append((time.perf_counter() - t) * 1000)
    stepfresh.Step.verify = ver
except ImportError: pass

print('SRC', SRC, flush=True)
for kind, label in (('del', 'Delete'), ('open', 'Open')):
    for when, settle in (('think', .08), ('last', .08), ('last', 0), ('yes', .08)):
        if when == 'yes' and kind == 'open' or kind not in pick_kinds: continue
        if 'quick' in sys.argv and (kind, when) != ('open', 'last'): continue
        for name, code, there in [('nothing', '0', 1)] * 3 + CH:
            if only and name not in only: continue
            tab.go(f.as_uri()); time.sleep(.05)
            w = page.Page(h, pid, hwnd).read()
            done = []
            def change(at):
                if at == when and not done:
                    done.append(1); tab.js('{' + PRE % kind + code + '}'); time.sleep(settle)
            hook[0] = change; sent, card = [], []
            def plan(prompt):
                if sent: return [dict(do='answer', say='Looked again.')]
                if not any(r['label'] == 'Invoice Beta' for r in w.body): print('NO ROW', w.title, len(w.body), flush=True); import os; os._exit(9)
                body = w.body; at = next(r for r in body if r['role'] == 'Text' and r['label'] == 'Invoice Beta')['at']
                id = next(i for i, r in w.rows.items() if r['label'] == label and r['at'][1] < (at[1] + at[3]) / 2 < r['at'][3])
                sent.append(id); change('think')
                return [dict(do='click', id=id), dict(do='answer', say='Pressed.')]
            def approve(what, of=(), *a, **k):
                text = json.dumps([what, of, p.card], default=str); card.append(text); change('yes')
                return not any(f'Invoice {n}' in text for n in ('Alpha', 'Gamma', 'Delta', 'Epsilon', 'Zeta', 'Omega', 'New', 'Fresh', 'Top', 'Kappa', 'P', 'Q', 'R', 'S', 'T')) and 'Payment' not in text and 'Archived' not in text
            p = TerpPilot(h, Script(plan), approve); t = time.perf_counter()
            try: r = p.run(f'Press {label} for Invoice Beta', w, turns=3); say = str(r.get('say'))
            except Exception as e: r, say = {}, repr(e)
            took = (time.perf_counter() - t) * 1000; time.sleep(.12)
            log = [x for x in tab.js('window.log') if not (len(x) > 2 and x[2])]
            out = 'nothing' if not log else 'RIGHT' if log == [[label, 'Invoice Beta', False]] else 'WRONG'
            if out == 'nothing' and there: out = 'refused'
            if name == 'nothing': out = 'same ' + out
            tally[kind, when + ('' if settle else '-at-once'), out] += 1
            rows_.append(dict(kind=kind, when=when, settle=settle, change=name, out=out, log=log, asked=card, ms=round(took), stuck=[str(x)[:150] for x in (p.stuck or ())], say=say[:100], prompt=[q[-300:] for q in p.brain.prompts[1:2]]))
            if out in ('WRONG', 'refused', 'same refused'): print(kind, when, settle, name, out, log, rows_[-1]['stuck'][-1:], (card[:1] or [''])[0][:60], flush=True)
print('verify ms', statistics.median(spent or [0])); print('TALLY'); [print(k, v) for k, v in sorted(tally.items())]
json.dump(rows_, open(f'{OUT}/pages-{"".join(pick_kinds)}-{SRC[-4:].strip("/")}.json', 'w'), default=str)
h.close(); subprocess.run('taskkill /f /im chrome.exe', shell=True, capture_output=True)
