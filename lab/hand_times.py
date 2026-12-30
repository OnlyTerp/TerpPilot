"""Disposable Windows guest only. Run under lab/aside.py. No model, no front input.
python lab/aside.py lab/hand_times.py output.json fast 30
"""
from here import ROOT, LAB
import ctypes as c
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

sys.path.insert(0, ROOT)
import access
from desktop import Desktop
from hands import Hands
import native
import scrolls
from pilot import TerpPilot, Window
from strokes import Strokes, Trouble

u = native.u
clock = time.perf_counter


def state():
    p = native.w.POINT()
    u.GetCursorPos(c.byref(p))
    return u.GetForegroundWindow(), p.x, p.y


def measure(app, hands, pace, count, actions, rows):
    hwnd, x, y = map(int, app.stdout.readline().split())
    at = dict(window_id=hwnd, pid=app.pid)
    w = Window(hands, **at)
    access.use(dict(hand_speed=pace))
    pilot = TerpPilot(hands, None, lambda *a: False)
    pilot.steps, pilot.pressed = [], None
    pen = Strokes.__new__(Strokes)
    pen.host = SimpleNamespace(terppilot=pilot, said='', approve=pilot.approve)
    desk = Desktop(hands)
    hands.call('set_agent_cursor_enabled', enabled=False)
    w.read()
    r = pen.rect(w)

    def point(a, b):
        return [(x+a-r.left)*1000/(r.right-r.left), (y+b-r.top)*1000/(r.bottom-r.top)]

    def send(i, value=0):
        u.SendMessageW(hwnd, 0x8000+i, value, 0)

    for action in actions:
        group = []
        for i in range(-1, count):
            pilot.steps = []  # independent requests, not a retry of a rejected drop
            send(1, {'bounce': 4, 'revert': 5}.get(action, 0))
            w.read()
            front = state()
            assert front[0] != hwnd
            n = (i+1) % 30
            start = 100, dict(card=134, bounce=134, line=344).get(action, 245)
            goal = 400 + n*8, start[1] + (60 if action == 'line' else (n%5-2)*7)
            step = dict(do='drag', points=[point(*start), point(*goal)])
            text = 'hello' if action == 'word' else 'abcdef'*50
            error = ''
            if action == 'click':
                token = next(k for k,v in w.rows.items() if v.get('label') == 'Count')
            if action == 'notice':
                send(3)
            if action == 'scroll':
                pane = scrolls.Pane(w, pilot.check)
                part = pane.pick(dict(way='down'))
            began = clock()
            try:
                if action == 'click':
                    result = hands.call('click', **at, element_token=f'{w.snapshot}:{token}')
                elif action in ('word','long'):
                    result = pilot.type_out(w, text)
                elif action == 'scroll':
                    result = dict(ok=pane.many(part, 'down', 1) == 1)
                elif action == 'notice':
                    result = dict(ok=not pilot.shows(w, ['Changed']))
                elif action == 'notepad':
                    opened = desk.open('Notepad')
                    result = dict(ok=native.kind(opened.at['window_id']) == 'Notepad')
                else:
                    error = pen.serve(step, w) or ''
                    result = dict(ok=not error)
                if not result['ok'] and not error:
                    error = result.get('text','failed')[:150]
            except Trouble as e:
                error = str(e)
            done = clock()
            if action == 'notepad':
                assert not error
                h = opened.at['window_id']
                u.PostMessageW(h, 16, 0, 0)
                while u.IsWindow(h) and clock()-done < 2:
                    time.sleep(.01)
                assert not u.IsWindow(h)
                desk.listed = [], [], 0.
            if action in ('word','long'):
                time.sleep(.5)  # driver queues text; measure its final TextChanged, not driver return
            if action in ('card','painted','line','bounce','revert','scroll'):
                time.sleep(.12)  # queued messages, or a rejected drop: inspect independently after delivery
            send(2)
            data = app.stdout.readline().rstrip('\r\n').split(' ')
            down, delivered, cx, cy, px, py, lx, ly, moves, drops, wheel, continuous = map(int, data[:12])
            delivered /= freq.value  # same QPC as Python's Windows perf_counter
            if action in ('notepad','notice'):
                delivered = done
            right = dict(click=drops == 1, word=data[12] == text, long=data[12] == text,
                         card=(cx,cy) == goal and drops == 1, painted=(px,py) == goal and drops == 1,
                         line=(lx,ly) == goal and moves >= 4 and drops == 1 and bool(continuous), scroll=wheel == -840,
                         bounce=(cx,cy) == start and drops == 1, revert=(px,py) == start and drops == 1,
                         notepad=True, notice=True)[action]
            safe = action == 'notepad' or state() == front
            accepted = 'did not land' in error if action in ('bounce','revert') else not error
            row = dict(action=action, i=i, right=right, safe=safe, ok=right and safe and accepted and delivered>=began,
                       error=error, ms=round(1000*(delivered-began),2) if delivered else None, done=round(1000*(done-began),2),
                       down=round(1000*(down/freq.value-began),2) if down else 0, moves=moves, drops=drops, wheel=wheel)
            if action in ('card','painted','line','bounce','revert'):
                row.update(goal=goal, at=(cx,cy) if action in ('card','bounce') else (lx,ly) if action=='line' else (px,py))
            if i<0 or not row['ok']:
                print(row, flush=True)
            if i>=0:
                rows.append(row)
                group.append(row)
        times = sorted(a['ms'] for a in group if a['ok'])
        if not times:
            continue
        print(action, len(times), '/', count, 'median/p95', statistics.median(times), times[math.ceil(.95*len(times))-1],
              'down/done', *(statistics.median(a[k] for a in group) for k in ('down','done')), flush=True)
    desk.watching=False


if __name__ == '__main__':
    if os.environ.get('TERPPILOT_DISPOSABLE_INPUT') != 'yes':
        sys.exit('Only on a disposable Windows guest')
    freq = c.c_longlong()
    c.windll.kernel32.QueryPerformanceFrequency(c.byref(freq))
    assert freq.value > 0
    out, pace, count, *actions = sys.argv[1:]
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        board = Path(tmp)/'HandBoard.exe'
        subprocess.run([Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe', '/nologo', '/out:'+str(board), Path(LAB)/'HandBoard.cs'], cwd=tmp, shell=False, timeout=20, check=True)
        app = subprocess.Popen([board], stdout=subprocess.PIPE, text=True, cwd=tmp, shell=False)
        hands = Hands('handtimes')
        try:
            measure(app, hands, pace, int(count), actions or 'click word long scroll card painted line notice notepad'.split(), rows)
        finally:
            app.terminate()
            app.wait(5)
            hands.close()
            Path(out).write_text(json.dumps(rows, indent=1), 'utf-8')
    sys.exit(not all(a['ok'] for a in rows))
