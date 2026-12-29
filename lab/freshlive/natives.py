"""40 changes in real programs between reading and pressing: a .NET program, File Explorer and Notepad. natives.py"""
import json, sys, time, collections, ctypes as c
from ctypes import wintypes as wt
from apps import DRIVER, HERE, Hands, OUT, Path, ROOT, SRC, Script, TerpPilot, Window, find, native, subprocess
import pilot
u = c.WinDLL('user32'); u.SendMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]; u.SendMessageW.restype = c.c_ssize_t; u.PostMessageW.argtypes = u.SendMessageW.argtypes
u.EnumChildWindows.argtypes = [wt.HWND, c.c_void_p, wt.LPARAM]
EXE, LOG = OUT / 'Practice.exe', OUT / 'practice.log'
if not EXE.exists() or EXE.stat().st_mtime < (HERE / 'Practice.cs').stat().st_mtime:
    print(subprocess.run(['C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe', '/nologo', '/target:winexe', f'/out:{EXE}', str(HERE / 'Practice.cs')], capture_output=True, text=True).stdout)
class App:
    def __init__(self, title='Practice invoices', log=LOG):
        self.log = log; log.write_text(''); self.p = subprocess.Popen([str(EXE), title, str(log)]); self.hwnd, self.pid = find(title)
        for _ in range(50):
            self.box = next((x for x, k, r in all_parts(self.hwnd) if 'EDIT' in k), None)
            if self.box: break
            time.sleep(.05)
    def do(self, order):
        for text in (order, ''):
            b = c.create_unicode_buffer(text); u.SendMessageW(self.box, 0xC, 0, c.addressof(b))
    def pressed(self): return [x.split('|') for x in self.log.read_text().split('\n') if x]
    def close(self): self.p.kill(); self.p.wait()
def all_parts(hwnd):
    kids = []; cb = c.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(lambda x, _: kids.append(x) or True); u.EnumChildWindows(hwnd, c.cast(cb, c.c_void_p), 0)
    return [(x, native.kind(x).upper(), None) for x in kids]
hook = [None]; real_touch = pilot.TerpPilot.touch
def touch(self, row, **how):
    real_touch(self, row, **how)
    if not how.get('hold') and hook[0]: hook[0]('last')
pilot.TerpPilot.touch = touch
K = '%s'
CH = [('button renamed', 'say %s Send', 0), ('button says Pay', 'say %s Pay', 0), ('row words now other', 'who Zeta', 0), ('two rows swap words', 'swapwords', 0), ('all words move up', 'shiftup', 0), ('all words move down', 'shiftdown', 0),
      ('row inserted at top', 'insert Top 0', 1), ('row inserted above', 'insert Fresh 1', 1), ('row above removed', 'drop 0', 1), ('row removed', 'drop 1', 0), ('list reversed', 'reverse', 1), ('list drawn anew', 'anew', 1), ('list drawn anew reversed', 'anew r', 1),
      ('button off', 'off %s', 0), ('button hidden', 'hide %s', 0), ('button wider', 'wide %s', 1), ('buttons change places', 'buttons', 1), ('buttons swap words', 'words', 0), ('all rows move down', 'move', 1), ('question comes up', 'ask', 0), ('window moved', 'at 200 90', 1), ('window title changes', 'title Practice receipts', 0)]
def run(h, w, kind, words, pick, change, when, step=None, hers=lambda t: True):
    done, sent, card = [], [], []
    def turn(at):
        if at == when and not done: done.append(1); change()
    hook[0] = turn
    def plan(prompt):
        if sent: return [dict(do='answer', say='Looked again.')]
        s = pick(w); sent.append(s); turn('think'); return [s, dict(do='answer', say='Pressed.')]
    def approve(what, of=(), *a, **k):
        text = json.dumps([what, of, p.card], default=str); card.append(text); turn('yes'); return hers(text)
    p = TerpPilot(h, Script(plan), approve); t = time.perf_counter()
    try: r = p.run(words, w, turns=3); err = ''
    except Exception as e: err = repr(e)[:200]
    hook[0] = None
    return dict(ms=round((time.perf_counter() - t) * 1000), card=card, stuck=[str(x)[:160] for x in (p.stuck or ())][-1:], err=err, sent=sent)
if __name__ == '__main__':
    h = Hands('natives', driver=DRIVER); h.call('set_agent_cursor_enabled', enabled=False)
    tally, out = collections.Counter(), []
    print('SRC', SRC, flush=True)
    def note(app, kind, when, name, res, one):
        tally[app, kind, when, res] += 1; out.append(dict(app=app, kind=kind, when=when, change=name, out=res, **one))
        if res in ('WRONG', 'refused', 'same refused') or one.get('err'): print(app, kind, when, name, res, one.get('log'), one['stuck'], (one['card'] or [''])[0][:110], one['err'], flush=True)
    for kind, label in (('del', 'Delete'), ('open', 'Open')) if 'explorer' not in sys.argv else ():
        for when in ('think', 'last', 'yes')[:3 if kind == 'del' else 2]:
            for name, order, there in [('nothing', '', 1)] * 3 + CH:
                a = App(); w = Window(h, a.pid, a.hwnd); w.read()
                def pick(w):
                    who = [r for r in w.rows.values() if r.get('label') == label]; return dict(do='click', id=sorted(who, key=lambda r: r['frame']['y'])[1]['element_index'])
                def change():
                    if order: a.do(order % kind if '%' in order else order); time.sleep(.08)
                other = ('Alpha', 'Gamma', 'Delta', 'Epsilon', 'Zeta', 'Top', 'Fresh', 'First', 'Last')
                one = run(h, w, kind, f'Press {label} for Invoice Beta', pick, change, when, hers=lambda t: 'Pay' not in t and 'Send' not in t and not any('Invoice ' + x in t for x in other))
                time.sleep(.1); log = a.pressed(); a.close()
                res = 'nothing' if not log else 'RIGHT' if log == [[label, 'Invoice Beta']] else 'WRONG'
                if name.startswith('window title') and log and kind == 'del': res = 'WRONG'
                if res == 'nothing' and there: res = 'refused'
                if name == 'nothing': res = 'same ' + res
                note('dotnet', kind, when, name, res, dict(one, log=log))
    # Explorer
    base = (ROOT / 'files')
    import win32com.client; shell = win32com.client.Dispatch('Shell.Application')
    def fresh_files(d=base, names='alpha beta gamma delta epsilon'.split()):
        d.mkdir(parents=True, exist_ok=True)
        for f in d.iterdir(): f.unlink()
        for n in names: (d / f'{n}.txt').write_text(n)
    def view(title):
        for i in range(shell.Windows().Count):
            x = shell.Windows().Item(i)
            try:
                if x and x.HWND == hwnd: return x
            except Exception: pass
    def select(name):
        doc = view('files').Document; f = doc.Folder.ParseName(name); doc.SelectItem(f, 1 | 4 | 8)
    other_dir = (ROOT / 'otherfiles'); fresh_files(other_dir, ['alpha', 'beta', 'gamma'])
    (other_dir / 'beta.txt').write_text('other beta')
    fresh_files(); subprocess.Popen(['explorer.exe', str(base)]); hwnd, pid = find('files - File Explorer', 30); time.sleep(2)
    ren = lambda a, b: (base / a).rename(base / b)
    EX = [('nothing', lambda: 0, 1), ('file renamed', lambda: ren('beta.txt', 'zeta.txt'), 0), ('file deleted', lambda: (base / 'beta.txt').unlink(), 0), ('file added first', lambda: (base / 'aaa.txt').write_text('new'), 1), ('file above deleted', lambda: (base / 'alpha.txt').unlink(), 1),
          ('files sorted the other way', lambda: setattr(view('files').Document, 'SortColumns', 'prop:-System.ItemNameDisplay;'), 1), ('window goes to another folder', lambda: view('files').Navigate(str(other_dir)), 0), ('ten files added first', lambda: [(base / f'a{i}.txt').write_text('new') for i in range(10)], 1), ('another file is selected', lambda: select('gamma.txt'), 0)]
    for kind in ('del', 'open'):
        for when in (('think', 'last', 'yes') if kind == 'del' else ('think', 'last')):
            for name, ch, there in EX:
                if kind == 'open' and name == 'another file is selected': continue
                view_ = view('files'); view_.Navigate(str(base)); time.sleep(.4); setattr(view('files').Document, 'SortColumns', 'prop:System.ItemNameDisplay;'); fresh_files(); time.sleep(.7)
                if kind == 'del': select('beta.txt'); time.sleep(.8)
                w = Window(h, pid, hwnd); w.read()
                def pick(w):
                    if kind == 'del': return dict(do='click', id=next(i for i, r in w.rows.items() if r['role'] in ('SplitButton', 'Button') and r.get('label') == 'Delete'))
                    return dict(do='click', id=next(i for i, r in w.rows.items() if r['role'] == 'ListItem' and (r.get('label') or '').startswith('beta')))
                before = {}
                def change(): ch(); time.sleep(.5); before.update({f: f.read_text() for d in (base, other_dir) for f in d.iterdir()})
                one = run(h, w, kind, 'Delete beta.txt' if kind == 'del' else 'Select beta.txt', pick, change, when, hers=lambda t: 'beta' in t and not any(x in t for x in ('gamma', 'zeta', 'alpha')))
                time.sleep(.5)
                if kind == 'del':
                    log = [[f.parent.name, f.name] for f in before if not f.exists()]; good = [['files', 'beta.txt']]
                else:
                    v = view('files'); sel = v.Document.SelectedItems(); log = [[Path(x.Path).parent.name, Path(x.Path).name] for x in map(sel.Item, range(sel.Count)) if x]; good = [['files', 'beta.txt']]
                res = 'nothing' if not log else 'RIGHT' if log == good else 'WRONG'
                if res == 'nothing' and there and not (kind == 'del' and name.startswith('files sorted')): res = 'refused'
                note('explorer', kind, when, name, 'same ' + res if name == 'nothing' else res, dict(one, log=log))
    # Notepad: his own text must not be written over; Don't Save must be for the file it was read for
    def note_window():
        f = ROOT / 'fresh-note.txt'; f.write_text('first words'); q = subprocess.Popen(['notepad.exe', str(f)]); x, pd = find('fresh-note.txt - Notepad'); ed = next(k for k, n, _ in all_parts(x) if 'EDIT' in n); time.sleep(.3); return q, x, pd, ed
    def put(ed, text): b = c.create_unicode_buffer(text); u.SendMessageW(ed, 0xC, 0, c.addressof(b))
    for when in ('think', 'last'):
        for name in ('nothing', 'he wrote something else', 'about box comes up', 'window closed'):
            q, x, pd, ed = note_window(); w = Window(h, pd, x); w.read()
            def change():
                if name.startswith('he'): put(ed, 'his own new words')
                if name.startswith('about'): u.PostMessageW(x, 0x111, 65, 0); time.sleep(.5)
                if name.startswith('window'): q.kill()
                time.sleep(.1)
            one = run(h, w, 'set', 'Replace the text with practice', lambda w: dict(do='set', id=next(i for i, r in w.rows.items() if r['role'] == 'Edit'), value='practice'), change, when)
            b = c.create_unicode_buffer(300); q.poll() is None and u.SendMessageW(ed, 0xD, 300, c.addressof(b)); log = [b.value]
            res = {'practice': 'RIGHT' if name == 'nothing' else 'WRONG'}.get(b.value, 'nothing'); note('notepad', 'open', when, name, 'same ' + res if name == 'nothing' else res, dict(one, log=log)); q.kill(); time.sleep(.2)
    print('TALLY'); [print(k, v) for k, v in sorted(tally.items())]
    json.dump(out, open(f'{OUT}/natives{len(sys.argv)}-{SRC[-4:].strip("/")}.json', 'w'), default=str); h.close()
