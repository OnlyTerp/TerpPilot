"""Forty harmless targets on ten synthetic, single-bitmap Windows canvases.

    python lab/aside.py lab/painted_bench.py RESULTS [ANSWERS.json]

RESULTS is a new directory. With no answers, scores local voice matching and writes
one picture and prompt per surface for optional vision evaluation. No network.
ANSWERS is a list per surface of four numbered IDs, [x,y] pairs or nulls, in order.
Score a point by the canvas event handler, not by TerpPilot's own idea of success.
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
from here import ROOT, LAB
import json, statistics, sys, time, tkinter as tk
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageTk
import numpy as np
import aside
sys.path.insert(0, ROOT)
import eyes, pilot, reflex, sight

# Name, primary command, small control, list operation, three items, glyph, spoken name.
SCENES = [
    ('Game library', 'Practice', 'Patch notes', 'View', 'Orbit|Pioneer|Galaxy', 'cog-6-tooth', 'gear'),
    ('Vector editor', 'Fit selection', 'Outlines', 'Focus', 'Shapes|Text|Photos', 'magnifying-glass', 'search'),
    ('Remote desktop', 'Full screen', 'Monitors', 'Open', 'Accounts|Console|Reports', 'folder', 'folder'),
    ('Market depth', 'Watchlist', 'Candles', 'Chart', 'Copper|Nickel|Silver', 'star', 'star'),
    ('Broadcast mixer', 'Studio mode', 'Meters', 'Preview', 'Camera|Lobby|Game', 'eye', 'eye'),
    ('Dispatch map', 'Center map', 'Traffic', 'Locate', 'Station|Harbor|Garden', 'heart', 'heart'),
    ('Audio rack', 'Monitor', 'Levels', 'Inspect', 'Strings|Drums|Vocals', 'speaker-wave', 'speaker'),
    ('Canvas notebook', 'Page width', 'Margins', 'Read', 'Draft|Ideas|Outline', 'calendar', 'calendar'),
    ('Film timeline', 'Storyboard', 'Keyframes', 'Select', 'Intro|Opening|Finale', 'camera', 'camera'),
    ('Cloud workstation', 'Dashboard', 'Details', 'Browse', 'Storage|Backups|Projects', 'bell', 'bell')]


def paint(n, glyphs):
    title, primary, small, action, names, shape, icon = SCENES[n]
    dark = n in (0, 3, 4, 6, 8)
    bg, fg, panel = ('#101820', '#f1f6ff', '#263542') if dark else ('#f1f4f8', '#181e32', '#ffffff')
    accent = ['#2257ac', '#ac4454', '#246b60', '#7956a3'][n % 4]
    width, height = (1000 + n * 29, 560 + n * 13)
    page = Image.new('RGB', (width, height), bg)
    draw, goals = ImageDraw.Draw(page), {}

    def words(x, y, text, size=18, color=fg, anchor='lm'):
        draw.text((x, y), text, color, font=ImageFont.truetype('segoeui.ttf', size), anchor=anchor)

    def button(box, name, size=17):
        draw.rounded_rectangle(box, 3 + n % 5, accent)
        words(*sight.middle(box), name, size, 'white', 'mm')

    words(30, 40, title, 25)
    x, y = (width - 240 if n % 2 else 25), (height - 76 if n % 3 else 100)
    button((x, y, x + 185, y + 48), primary)
    goals[primary] = (x, y, x + 185, y + 48)
    x, y = (300 if n % 2 else width - 365), (24 if n % 3 else height - 60)
    button((x, y, x + 106, y + 30), small, 9 + n % 4)
    goals[small] = (x, y, x + 106, y + 30)
    button((x + 120, y, x + 218, y + 30), 'History', 13)
    left = 28 if n % 2 else width - 416
    for j, name in enumerate(names.split('|')):
        y = 170 + (52 + 6 * (n % 5)) * j
        draw.rounded_rectangle((left, y, left + 390, y + 48), 4, panel)
        words(left + 15, y + 24, name)
        box = left + 255, y + 6, left + 378, y + 42
        button(box, action, 16)
        if j == (n + 1) % 3:
            goals[f'{action} button next to {name}'] = box
    x, y = width - 74, 17
    if n != 2:
        draw.rounded_rectangle((x, y, x + 46, y + 46), radius=4 + n, fill=accent)
    page.paste('white' if n != 2 else fg, (x + 11, y + 11, x + 35, y + 35), glyphs[shape])
    goals[f'{icon} icon'] = (x, y, x + 46, y + 46)
    x, y = (460 if n % 2 else 30), 180
    end = width - 50 if n % 2 else width - 460
    draw.rectangle((x, y, end, y + 230), panel)
    rng = np.random.default_rng(n)
    if n in (3, 4, 6, 8):
        for t in range(x + 12, end - 20, 15):
            top = rng.integers(y + 15, y + 180)
            draw.rectangle((t, top, t + 9, y + 219), '#329a82' if t % 2 else '#ec8460')
    elif n in (1, 5, 7):
        for j in range(12):
            t, h = rng.integers(x, end - 90), rng.integers(y, y + 160)
            draw.ellipse((t, h, t + 85, h + 63), outline=accent, width=j + 1)
    else:
        words(x + 25, y + 45, 'Recent activity', 19)
        for j in range(4):
            draw.line((x + 24, y + 90 + j * 27, end - 36 - 25 * j, y + 90 + j * 27), accent, 5)
    return page, goals


def main(folder, answers):
    aside.unseen()
    folder.mkdir(parents=True)
    with np.load(Path(LAB) / 'glyphs_test.npz') as z:
        icons = {name.split()[1]: Image.fromarray(np.stack([p >> 4, p & 15], -1).reshape(24, 24) * 17)
                 for name, p in zip(str(z['icons']).splitlines(), z['pictures']) if name.startswith('heroicons ')}
    root, reader = tk.Tk(), eyes.Eyes(eyes.Reader())
    root.overrideredirect(True)
    canvas = tk.Canvas(root, highlightthickness=0, bd=0)
    canvas.pack()
    counts = []
    for n, scene in enumerate(SCENES):
        bitmap, goals = paint(n, icons)
        photo = ImageTk.PhotoImage(bitmap)
        root.geometry(f'{bitmap.width}x{bitmap.height}+0+0')
        canvas.config(width=bitmap.width, height=bitmap.height)
        canvas.delete('all')
        canvas.create_image(0, 0, image=photo, anchor='nw')
        root.update()
        x, y = canvas.winfo_rootx(), canvas.winfo_rooty()
        visited = []

        def pressed(event):
            for name, box in goals.items():
                if sight.holds(box, (event.x, event.y)):
                    visited.append(name)
                    canvas.create_rectangle(*box, outline='#ffbb00', width=4, tags='response')

        def tap(a, b):
            canvas.event_generate('<Button-1>', x=a - x, y=b - y)
            root.update()

        canvas.bind('<Button-1>', pressed)
        w = pilot.Window(None, 0, 0)
        w.at, w.canvas, w.tap = dict(window_id=canvas.winfo_id()), (x, y, x + bitmap.width, y + bitmap.height), tap
        w.eyes, w.sees, w.shown, w.short, w.blind = reader, True, 'now', False, True
        w.number, w.tabs, w.body, w.app, w.title, w.labels = int, [], [], 'canvas', scene[0], []
        w.options = {}
        w.sight = s = sight.Sight()
        # PrintWindow can catch Tk before a resized canvas has been repainted.
        original = np.asarray(bitmap)[:, :, ::-1]
        for _ in range(20):
            root.update()
            captured = s.shot(w)
            if np.array_equal(captured, original):
                break
            time.sleep(.03)
        else:
            raise ValueError((scene[0], captured.shape, original.shape, np.mean(captured != original)))
        start = time.perf_counter()
        s.look(w, reader)
        w.painted = w.rows = s.rows
        w.ocr = s.words
        look = time.perf_counter() - start
        start = time.perf_counter()
        picture = s.drawn(w.rows)
        draw = time.perf_counter() - start
        prompt = w.describe() + '\nLocate these four independent controls: ' + json.dumps(list(goals)) + '. Reply only with a JSON array of four results in that order. For each use its integer ID if listed, else [x,y] at its center in the attached image in pixels, else null. Do not perform any action.'
        (folder / f'{n}.json').write_text(json.dumps(dict(picture=picture, prompt=prompt, look=look, draw=draw)), 'utf8')
        print(scene[0], round(look, 3), round(draw, 3), [(r['id'], r['role'], r['label'] or r['guess'], r['box']) for r in w.rows.values() if r['label'] or r['guess'] or r['role'] != 'Icon'], flush=True)
        for j, goal in enumerate(goals):
            visited.clear()
            canvas.delete('response')
            root.update()
            if not np.array_equal(s.shot(w), original):
                raise ValueError('canvas did not reset')
            s.image, s.late = s.read, None
            start = time.perf_counter()
            if answers is None:
                text = 'click the ' + goal
                hit = reflex.find(text, w, lambda: list(w.rows.values()))
                row = hit.value if hit and hit.kind == 'click' else reflex.pictured(text, w.rows.values(), True)
            else:
                value = answers[n][j]
                step = dict(do='point', target=goal, **({'id': value} if isinstance(value, int) else {'at': value}))
                try:
                    row = pilot.TerpPilot(None, None, None).spot(step, w, None)[1] if value is not None else None
                except pilot.Stop:
                    row = None
            seconds = look + time.perf_counter() - start + (draw if answers is not None else 0)
            proof = ''
            if row:
                row, before = s.ready(w, row)
                if s.same_target(w, row):
                    s.press(w, row)
                    proof = s.after(w, before, row['box'], .25)
            result = dict(surface=scene[0], goal=goal, found=bool(row), right=visited == [goal], proof=proof, seconds=round(seconds, 4))
            counts.append(result)
            print(' ', result, flush=True)
    root.destroy()
    (folder / 'score.json').write_text(json.dumps(counts, indent=2), 'utf8')
    print('found, right, changed, median seconds:', *(sum(bool(c[k]) for c in counts) for k in ('found', 'right', 'proof')), statistics.median(c['seconds'] for c in counts))


if __name__ == '__main__':
    main(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text('utf8')) if len(sys.argv) > 2 else None)
