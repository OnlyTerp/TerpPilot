"""Guest-only moving-frame ink acceptance. Scripted replies, real Lesson/Draw/renderer.

python lab/ink_page.py OUT [before]
160 characters/s in four-character chunks (about 40 tokens/s). No model or sound.
"""
import json
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'src'), str(Path(__file__).resolve().parent)]
import draw
from draw_test import Stand
from playwright.sync_api import sync_playwright

TOPICS = [('Water cycle', 'Ocean', 'Cloud'), ('Web request', 'Browser', 'Server'), ('Electric current', 'Battery', 'Lamp'),
          ('Plant growth', 'Seed', 'Leaf'), ('File backup', 'Original', 'Copy'), ('Mail delivery', 'Draft', 'Inbox'),
          ('Save a document', 'Edit', 'Save'), ('Calendar invite', 'Time', 'Guest'), ('Recipe steps', 'Mix', 'Bake'),
          ('Heat transfer', 'Hot', 'Cold'), ('Train journey', 'Station', 'Arrival'), ('Search a library', 'Query', 'Book'),
          ('Photosynthesis', 'Light', 'Sugar'), ('Water filter', 'Inlet', 'Outlet'), ('Compile code', 'Source', 'Program'),
          ('Camera exposure', 'Shutter', 'Sensor'), ('Check a budget', 'Income', 'Savings'), ('Package delivery', 'Depot', 'Home'),
          ('Sort a list', 'Compare', 'Order'), ('Feedback loop', 'Measure', 'Adjust')]


class Replay:
    def __init__(self, before=False): self.before, self.text, self.ended = before, '', 0
    def ask(self, prompt, feed, picture=None, **kwargs):
        for i in range(0, len(self.text), 4):
            feed(self.text[i:i+4]); time.sleep(.025)
        self.ended = time.perf_counter()
    def warm(self): return self
    def close(self): pass
    def drop(self): pass


class Render(Stand):
    def __init__(self, scale, tone, out, before):
        self.model = Replay(before)
        super().__init__(dict(x=0, y=0, w=1920, h=1080, scale=scale))
        self.draw = draw.Draw(self)
        self.p = sync_playwright().start()
        self.b = self.p.chromium.launch(headless=True)
        self.context = self.b.new_context(viewport=dict(width=round(1920/scale), height=round(1080/scale)), device_scale_factor=scale,
                                          record_video_dir=str(out), record_video_size=dict(width=1280, height=720))
        self.page = self.context.new_page()
        self.errors = []
        self.page.on('pageerror', lambda e: self.errors.append(str(e)))
        self.page.goto(f'http://127.0.0.1:{self.port}/overlay?k=test&screen=0&scale={scale}')
        self.page.evaluate("tone => document.body.style.background = tone === 'light' ? '#ffffff' : '#12151b'", tone)
        self.page.wait_for_timeout(100)
    def brain(self, kind): return self.model
    def close(self):
        self.draw.close(); self.context.close(); self.b.close(); self.p.stop()


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    before = 'before' in sys.argv[2:]
    results = []
    for i, (title, a, b) in enumerate(TOPICS[:1] if before else TOPICS):
        scale, tone = (1, 1.25, 1.5, 1.75, 2)[i % 5], 'dark' if i % 2 else 'light'
        folder = out / f'{i+1:02}-{tone}-{scale}'; folder.mkdir(exist_ok=True)
        h = Render(scale, tone, folder, before)
        shape = dict(k='box', id='source', x=80, y=140, w=300, h=150, text=a)
        words = f'{a} starts the process. Follow the arrow to see where it goes next.'
        first = dict(say=words, draw=[shape]) if before else dict(draw=[shape], say=words)
        second = dict(draw=[dict(k='ellipse', id='dest', x=620, y=140, w=290, h=150, text=b, tone='blue'),
                            {'k':'arrow', 'from':'source', 'to':'dest', 'when': b},
                            dict(k='free', points=[[120,420],[140,370],[160,420],[150,397],[130,397],[185,420],[185,380],[210,385],[185,400],[212,420]])],
                      say=f'{b} completes this part. The path connects them.')
        h.model.text = '\n'.join(map(json.dumps, (first, second)))+'\n'
        h.draw.batch += 1
        l = draw.Lesson(h.draw, title, None, h.all[0], title=title)
        h.draw.lesson = l
        started = time.perf_counter()
        l.start()
        first_visible = None
        end = started + 18
        while not l.over.is_set() and time.perf_counter() < end:
            h.page.wait_for_timeout(16)
            content = [m for m in h.draw.made if m['name'] not in ('board','title','looking')]
            if first_visible is None and content:
                ids = [m['id'] for m in content]
                if h.page.evaluate("ids => ids.some(id => {const g=groups.get(id); return g && [...g.querySelectorAll('path')].some(p => p.getAttribute('d'))})", ids):
                    first_visible = (time.perf_counter()-started)*1000
                    h.page.screenshot(path=str(folder/'first.png'))
        h.page.wait_for_timeout(300)
        h.page.screenshot(path=str(folder/'finished.png'))
        result = dict(title=title, scale=scale, tone=tone, first_visible_ms=round(first_visible or 0,1),
                      answer_end_ms=round((h.model.ended-started)*1000,1), beats=len(l.beats), complete=l.over.is_set(), errors=h.errors)
        print(json.dumps(result), flush=True); results.append(result)
        h.close()
        assert first_visible and result['complete'] and not result['errors'], result
        assert first_visible < result['answer_end_ms'], result
    (out/'results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')


if __name__ == '__main__': main()
