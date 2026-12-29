"""Things that keep moving by themselves: how often is a right press refused, wrong or late? moving.py COUNT [pages|dotnet]"""
import json, sys, time, collections, statistics, random
from apps import CHROME, DRIVER, Hands, OUT, ROOT, SRC, Script, TerpPilot, Window, find, page, subprocess
N, which, ONLY = int(sys.argv[1]), [x for x in sys.argv[2:] if x in ('pages', 'dotnet')] or ['pages', 'dotnet'], [x for x in sys.argv[2:] if x not in ('pages', 'dotnet')]
h = Hands('moving', driver=DRIVER); h.call('set_agent_cursor_enabled', enabled=False)
tally, times, out = collections.Counter(), collections.defaultdict(list), []
print('SRC', SRC, flush=True)
def one(w, words, pick):
    sent = []
    def plan(prompt):
        if sent: return [dict(do='answer', say='Looked again.')]
        s = pick(w); sent.append(s); time.sleep(random.uniform(.15, .6)); return [s, dict(do='answer', say='Pressed.')]      # as long as a quick model takes
    p = TerpPilot(h, Script(plan), lambda *a, **k: True); took = []
    real = p.act
    def act(*a, **k):
        t = time.perf_counter()
        try: return real(*a, **k)
        finally: took.append((time.perf_counter() - t) * 1000)
    p.act = act
    try: p.run(words, w, turns=3); err = ''
    except Exception as e: err = repr(e)[:200]
    return took[0] if took else 0, [str(x)[:160] for x in (p.stuck or ())][-1:], err
def note(where, kind, label, log, good, took, stuck, err):
    log = [x for x in log if x[0] != '(nothing)']           # a press that was let go beside everything, because the page moved under it
    res = 'refused' if not log else 'right' if log == good else 'WRONG'
    tally[where, kind, label, res] += 1; times[where, kind, label].append(took); out.append(dict(where=where, kind=kind, label=label, res=res, ms=took, log=log, stuck=stuck, err=err))
    if res != 'right': print(where, kind, label, res, log, stuck, err, flush=True)
if 'pages' in which:
    from cdp import Tab
    HTML = '''<!doctype html><meta charset=utf-8><title>Moving invoices</title><style>body{font:16px sans-serif;margin:20px;height:1500px}.row{height:46px;display:flex;gap:16px;align-items:center}.who{width:200px}button{width:110px;height:30px}#side{position:absolute;left:600px;top:20px;width:240px}#low{position:absolute;top:420px}ul{list-style:none;padding:0}#toast{position:fixed;right:10px;bottom:10px}#menu{position:absolute;left:20px;top:330px}</style>
<h1>Invoices</h1><ul id=list></ul><div id=side></div><div id=low></div><div id=toast></div><div id=menu hidden role=menu><div role=menuitem tabindex=0 class=mi>Export</div><div role=menuitem tabindex=0 class=mi>Print view</div></div>
<script>const NAMES=['Alpha','Beta','Gamma','Delta','Epsilon'];
function row(n){return `<li class=row><span class=who>Invoice ${n}</span><button class=open>Open</button><button class=del>Delete</button><span class=n></span></li>`}
list.innerHTML=NAMES.map(row).join('');window.log=[];let n=0,T=[];
addEventListener('click',e=>{const b=e.target.closest('button,[role=menuitem]');const r=b&&b.closest('.row');log.push(b?[b.textContent.trim(),r?r.querySelector('.who').textContent:'']:['(nothing)','?'])},true);
const every=(ms,f)=>T.push(setInterval(()=>{n++;f()},ms));
const M={still(){},clock(){every(100,()=>side.textContent=new Date().toLocaleTimeString()+'.'+n%10)},
prices(){side.innerHTML='<table>'+['Gold','Oil','Tin'].map(x=>`<tr><td>${x}</td><td class=p></td></tr>`).join('')+'</table>';every(80,()=>document.querySelectorAll('.p').forEach(x=>x.textContent=(100+Math.random()*9).toFixed(2)))},
chat(){every(200,()=>{side.insertAdjacentHTML('beforeend','<p>Person '+n+' says hello</p>');if(side.children.length>12)side.children[0].remove()})},
more(){every(250,()=>{low.insertAdjacentHTML('beforeend','<p>Older invoice '+n+' <button>Show '+n+'</button></p>')})},
likes(){every(300,()=>document.querySelectorAll('.n').forEach((x,i)=>x.textContent=(n+i)+' views'))},
toast(){every(400,()=>{toast.innerHTML=n%2?'<div role=alert style="background:#eee;padding:20px">New message '+n+' <button>Dismiss</button></div>':''})},
tooltip(){every(300,()=>{side.innerHTML=n%2?'<div role=tooltip style="background:#ffd;padding:6px">Tip '+n+'</div>':''})},
carousel(){every(150,()=>{side.innerHTML='<img alt="Offer '+n%5+'" width=200 height=90 style="background:hsl('+n*9%360+' 80% 50%)"><a href="#o'+n%5+'">Offer '+n%5+'</a>'})},
progress(){every(120,()=>{side.innerHTML='<progress max=100 value='+n%100+'></progress> Loading '+n%100+' %'})},
advert(){const a=document.createElement('div');list.before(a);every(900,()=>a.style.height=(n%2?46:0)+'px')},
redraw(){every(500,()=>{side.innerHTML='<ul>'+NAMES.map(x=>'<li>Seen '+x+'</li>').join('')+'</ul>'})},
title(){every(300,()=>document.title='('+n+') Moving invoices')}};
function go(m){T.forEach(clearInterval);T=[];log=[];side.innerHTML=low.innerHTML='';menu.hidden=true;M[m]()}</script>'''
    f = ROOT / 'moving.html'; f.write_text(HTML, encoding='utf-8')
    subprocess.Popen([CHROME, f'--user-data-dir={OUT}/chrome{time.time():.0f}', '--force-renderer-accessibility', '--remote-debugging-port=9333', '--no-first-run', '--no-default-browser-check', '--window-size=950,760', f.as_uri()])
    tab = Tab(title='Moving invoices'); hwnd, pid = find('Moving invoices'); time.sleep(1.5)
    for kind in [k for k in 'still clock prices chat more likes toast tooltip carousel progress advert redraw title menu'.split() if not ONLY or k in ONLY]:
        for label in ('Open', 'Delete') if kind != 'menu' else ('Export',):
            for i in range(N):
                if i % 10 == 0: tab.go(f.as_uri())
                tab.js(f"go('{'clock' if kind == 'menu' else kind}')" + (';menu.hidden=false' if kind == 'menu' else '')); time.sleep(.25)
                who = ('Alpha', 'Beta', 'Gamma', 'Delta', 'Epsilon')[i % 5]
                w = page.Page(h, pid, hwnd).read()
                def pick(w):
                    if kind == 'menu': return dict(do='click', id=next(i for i, r in w.rows.items() if r['label'] == 'Export'))
                    at = next((r for r in w.body if r['role'] == 'Text' and r['label'].startswith('Invoice ' + who)), None)
                    if not at: print('NO ROW', len(w.body), [(r['role'], r['label']) for r in w.body][15:30], flush=True)
                    at = at['at']
                    return dict(do='click', id=next(i for i, r in w.rows.items() if r['label'] == label and r['at'][1] < (at[1] + at[3]) / 2 < r['at'][3]))
                r = one(w, f'Press {label}' + (f' for Invoice {who}' if kind != 'menu' else ''), pick); time.sleep(.08)
                note('page', kind, label, tab.js('log'), [[label, 'Invoice ' + who if kind != 'menu' else '']], *r)
    subprocess.run('taskkill /f /im chrome.exe', shell=True, capture_output=True)
if 'dotnet' in which:
    from natives import App
    for kind in [k for k in 'still clock status feed title more tips'.split() if not ONLY or k in ONLY]:
        a = App(); w = Window(h, a.pid, a.hwnd)
        if kind != 'still': a.do('on ' + kind)
        for label in ('Open', 'Delete'):
            for i in range(N):
                time.sleep(.15); a.log.write_text(''); who = i % 5; w = Window(h, a.pid, a.hwnd).read()
                pick = lambda w: dict(do='click', id=sorted((r for r in w.rows.values() if r.get('label') == label), key=lambda r: r['frame']['y'])[who]['element_index'])
                name = 'Alpha Beta Gamma Delta Epsilon'.split()[who]
                r = one(w, f'Press {label} for Invoice {name}', pick); time.sleep(.08)
                note('dotnet', kind, label, a.pressed(), [[label, 'Invoice ' + name]], *r)
        a.close()
print('TALLY'); [print(k, v) for k, v in sorted(tally.items())]
for k, v in sorted(times.items()): print('TIME', k, 'median', round(statistics.median(v), 1), 'p95', round(sorted(v)[int(.95 * (len(v) - 1))], 1))
json.dump(out, open(f'{OUT}/moving-{SRC[-4:].strip("/")}.json', 'w'), default=str); h.close()
