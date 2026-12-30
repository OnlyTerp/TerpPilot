"""Guest-only Windows acceptance: real shell, click-through and live UIA anchors.

python lab/ink_native.py ELECTRON OUT
Only synthetic controls created here are touched. Never run on a user's desktop.
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import tkinter as tk
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
import draw
import host
import page
from PIL import ImageGrab
from aiohttp import web, WSMsgType
from playwright.sync_api import sync_playwright


class Room:
    def __init__(self):
        self.loop = asyncio.new_event_loop(); self.sockets = set(); self.draw = None
        self.windows = None; self.messages = []
        self.ready = threading.Event()
        threading.Thread(target=self.run, daemon=True).start(); assert self.ready.wait(5)
    def run(self):
        asyncio.set_event_loop(self.loop); self.loop.run_until_complete(self.serve()); self.loop.run_forever()
    async def serve(self):
        async def live(r):
            ws = web.WebSocketResponse(); await ws.prepare(r); self.sockets.add(ws)
            async for m in ws:
                if m.type == WSMsgType.TEXT:
                    data = json.loads(m.data); self.messages.append(data)
                    if data['t'] == 'shell up': self.windows = data['windows']
                    if self.draw: self.draw.clicked(data)
            self.sockets.discard(ws); return ws
        async def ui(r):
            name = 'overlay.html' if r.path == '/overlay' else 'index.html'
            f = ROOT/'src/ui'/name
            return web.Response(text=f.read_text(encoding='utf-8') if f.exists() else '<!doctype html><title>Fixture</title>', content_type='text/html')
        app = web.Application(); app.router.add_get('/live', live); app.router.add_get('/overlay', ui); app.router.add_get('/', ui)
        runner = web.AppRunner(app); await runner.setup(); site = web.TCPSite(runner, '127.0.0.1', 0); await site.start()
        self.port = site._server.sockets[0].getsockname()[1]; self.ready.set()
    def push(self, **m):
        async def send():
            for s in list(self.sockets): await s.send_json(m)
        asyncio.run_coroutine_threadsafe(send(), self.loop)
    def shell(self, do, **m): self.push(t='shell', do=do, **m)
    screens = staticmethod(host.screens)
    def brain(self, *a): raise RuntimeError('no model used by this fixture')
    def log(self, *a, **k): pass


def main():
    if os.environ.get('TERPPILOT_GUEST_INK') != '1': raise SystemExit('guest only: set TERPPILOT_GUEST_INK=1 on the disposable guest')
    electron, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    root = tk.Tk(); root.title('Ink acceptance fixture'); root.geometry('800x650+70+60')
    root.configure(bg='white')
    canvas = tk.Canvas(root, bg='white', highlightthickness=0); canvas.pack(fill='both', expand=True)
    content = tk.Frame(canvas, bg='white', width=740, height=1500); content.pack_propagate(False)
    canvas.create_window(0, 0, window=content, anchor='nw'); canvas.configure(scrollregion=(0,0,740,1500))
    clicks = []
    button = tk.Button(content, text='Save the practice document', font=('Segoe UI', 20), command=lambda: clicks.append(time.perf_counter()))
    button.place(x=180, y=260, width=390, height=70)
    tk.Label(content, text='Only this synthetic button is used.', bg='white', font=('Segoe UI',16)).place(x=180,y=100)
    root.update()
    hwnd = draw.u.GetAncestor(root.winfo_id(), 2)
    el = page.client().ElementFromHandle(button.winfo_id())
    row = dict(id=7, role='Button', label='Save the practice document', el=el, web=False, at=draw.corners(el.CurrentBoundingRectangle))
    window = N(at=dict(window_id=hwnd), body=[row], rows={7:row}, doc=None)
    room = Room(); d = room.draw = draw.Draw(room)
    log = (out/'shell.log').open('wb')
    proc = subprocess.Popen([str(electron), str(ROOT/'src/shell'), f'--port={room.port}', '--key-stdin', '--test',
                             f'--data={out / "shell-data"}', '--remote-debugging-port=9223'], stdin=subprocess.PIPE,
                            stdout=log, stderr=log, cwd=out, shell=False)
    proc.stdin.write(b'synthetic-fixture\n'); proc.stdin.flush()
    def pump(seconds):
        end = time.perf_counter()+seconds
        while time.perf_counter()<end: root.update(); time.sleep(.01)
    try:
        end = time.perf_counter()+15
        while not room.windows and time.perf_counter()<end: pump(.05)
        assert room.windows, 'shell did not publish its real windows'
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp('http://127.0.0.1:9223')
            overlay = next(p for p in browser.contexts[0].pages if '/overlay' in p.url)
            errors = []; overlay.on('pageerror', lambda e: errors.append(str(e)))
            results = []
            for kind in ('ring', 'underline', 'point'):
                d.clear(); canvas.yview_moveto(0); root.geometry('800x650+70+60'); pump(.15)
                ids, missing = d.show([dict(k=kind,on=7)], window, wait=True)
                assert ids and not missing
                pump(.7)
                original_rect, original_ink = None, None
                for phase in ('initial', 'scroll', 'move'):
                    if phase == 'scroll': canvas.yview_scroll(2, 'units')
                    if phase == 'move': root.geometry('800x650+180+90')
                    pump(.2)
                    rect = draw.corners(el.CurrentBoundingRectangle)
                    item = next(m for m in d.made if m['id']==ids[0])
                    tracked = item['glue'].first[0]
                    error = max(abs(tracked[n]+(item['dx'] if n%2==0 else item['dy'])-rect[n]) for n in range(4))
                    assert item['show'] and error <= 5, (kind,phase,error,item['show'])
                    painted = overlay.evaluate("id => {const r=groups.get(id).getBoundingClientRect(); return [r.left*S,r.top*S,r.right*S,r.bottom*S]}", ids[0])
                    if original_rect is None:
                        original_rect, original_ink = rect, painted
                        # The measurement must reject a real misplaced mark, not merely agree with Python's memory.
                        room.push(t='draw',op='move',screen=item['screen'],moves=[[ids[0],20,0,True]])
                        pump(.08)
                        wrong = overlay.evaluate("id => groups.get(id).getBoundingClientRect().left*S", ids[0])
                        assert abs(wrong-painted[0])>5
                        d.shows(item); pump(.08)
                    paint_error = max(abs((painted[n]-original_ink[n])-(rect[n]-original_rect[n])) for n in range(4))
                    assert paint_error<=5, (kind,phase,'renderer lag',paint_error)
                    x,y = round((rect[0]+rect[2])/2), round((rect[1]+rect[3])/2)
                    hit = draw.u.WindowFromPoint(draw.w.POINT(x,y))
                    assert draw.u.GetAncestor(hit,2)==hwnd, ('overlay takes hit test',hit)
                    for _ in range(5):
                        before = len(clicks)
                        draw.u.SetCursorPos(x,y); draw.u.mouse_event(2,0,0,0,0); draw.u.mouse_event(4,0,0,0,0)
                        pump(.04)
                        assert len(clicks)==before+1, (kind,phase,'lost click')
                    ImageGrab.grab().save(out/f'{kind}-{phase}.png')
                    visible = overlay.evaluate("id => {const g=groups.get(id); return !!g && getComputedStyle(g).visibility !== 'hidden'}", ids[0])
                    assert visible
                    results.append(dict(kind=kind,phase=phase,error_px=error,rendered_error_px=round(paint_error,3),clicks=5))
                button.place_forget(); pump(.2)
                assert not next(m for m in d.made if m['id']==ids[0])['show'], 'hidden control left a mark'
                button.place(x=180,y=260,width=390,height=70); pump(.1)
            assert not errors, errors
            print(json.dumps(dict(checks=results, clicks=len(clicks), monitors=room.screens(), errors=errors)), flush=True)
            (out/'results.json').write_text(json.dumps(dict(checks=results, clicks=len(clicks), monitors=room.screens(), errors=errors),indent=2),encoding='utf-8')
            browser.close()
    finally:
        d.close(); room.shell('quit')
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait(timeout=5)
        log.close(); root.destroy()


if __name__ == '__main__': main()
