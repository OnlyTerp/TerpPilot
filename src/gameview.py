"""Two isolated game surfaces. Neither sends an OS key, reads the clipboard or attaches to a browser tab."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.parse import unquote

from gamecheck import Unsafe, action


@contextmanager
def godot(files, exe, check, clean, headless=False):
    with tempfile.TemporaryDirectory() as tmp:
        box = Path(tmp)
        game = box / 'game'
        for i, (rel, data) in enumerate(files.items()):
            if i % 16 == 0:
                check()
            path = game / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        script = Path(__file__).with_name('godot') / 'gamecheck.gd'
        cmd = [str(exe), '--path', str(game), '--fixed-fps', '60', '--disable-vsync', '--audio-driver', 'Dummy',
               '--headless' if headless else '--windowed', '--script', str(script), '--', tmp]
        env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'WINDIR', 'PATH', 'LANG', 'TEMP', 'TMP')}
        env.update(APPDATA=tmp, LOCALAPPDATA=tmp, HOME=tmp, USERPROFILE=tmp)
        check()
        with (box / 'engine.log').open('wb') as log, subprocess.Popen(cmd, cwd=game, env=env, stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as process:
            try:
                yield Godot(box, process, check, clean, headless)
            finally:
                if process.poll() is None:
                    process.kill()


class Godot:
    def __init__(self, box, process, check, clean, headless):
        self.box, self.process, self.check, self.clean, self.headless = box, process, check, clean, headless
        self.index = self.offset = 0
        self.keys = {}

    def start(self):
        path = self.box / f'{self.index}.state'
        end = time.monotonic() + 12
        while not path.exists():
            self.check()
            if self.process.poll() is not None or time.monotonic() > end:
                raise Unsafe('Godot stopped answering. Check the saved main scene and Output in the editor.')
            time.sleep(.005)
        data = json.loads(path.read_text('utf-8'))
        if not self.index:
            self.keys = {action(k): v for k, v in data.pop('keys').items() if action(k) and v}
        with (self.box / 'engine.log').open('rb') as out:
            out.seek(self.offset)
            log = out.read(65536).decode('utf-8', 'replace')
            self.offset = out.tell()
        error = re.search(r'(?m)^(?:SCRIPT ERROR|USER ERROR|ERROR): [^\n]+(?:\n\s+[^\n]+){0,3}', log)
        data['error'] = self.clean(error[0]) if error and 'res://' in error[0] else ''
        return data

    def step(self, step):
        path = self.box / f'{self.index}.tmp'
        path.write_text(json.dumps(step), 'utf-8')
        self.check()
        path.replace(path.with_suffix('.input'))
        self.index += 1
        return self.start()

    def picture(self, path, state):
        if not self.headless:
            frame = self.box / 'frame.png'
            if frame.is_file():
                shutil.copyfile(frame, path)
            return
        # Dummy has no framebuffer. Keep an explicitly labelled scene diagram, never call it a screenshot.
        from PIL import Image, ImageDraw
        image = Image.new('RGB', (min(1920, state['width']), min(1080, state['height'] + 24)), '#171923')
        pen = ImageDraw.Draw(image)
        for n in state['nodes']:
            if 'color' in n:
                x, y = n['x'], n['y'] + 24
                pen.rectangle((x, y, x + n['w'], y + n['h']), fill='#' + n['color'])
        pen.text((5, 3), 'Headless scene diagram, not a screenshot', fill='orange')
        pen.text((5, 26), state['text'][:250], fill='white')
        image.save(path)


ORIGIN = 'https://game.invalid/'
CSP = "default-src 'self' data: blob:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'none'; worker-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
SCENE = '''() => {
    const nodes = [];
    for (const el of document.querySelectorAll('[id],button,[role=button],[class]')) {
        if (nodes.length >= 300) break;
        const {x,y,width:w,height:h} = el.getBoundingClientRect();
        if (!w || !h || !el.checkVisibility({visibilityProperty:true,opacityProperty:true})) continue;
        const name = el.id || (typeof el.className === 'string' ? el.className : '');
        const button = el.matches('button:enabled,[role=button]') && el.innerText;
        nodes.push({name,x,y,w,h,button});
    }
    const hero = window.player || window.game?.player || window.state?.player;
    if (Number.isFinite(hero?.x) && Number.isFinite(hero?.y)) nodes.push({name:'player',x:hero.x,y:hero.y});
    return {text:document.body.innerText.slice(0,4000),nodes};
}'''


@contextmanager
def browser(files, exe, check, clean):
    from playwright.sync_api import sync_playwright, Error

    def serve(route):
        req = route.request
        if req.url.startswith(ORIGIN) and req.method == 'GET':
            name = unquote(req.url[len(ORIGIN):].partition('?')[0]) or 'index.html'
            if name in files:
                route.fulfill(body=files[name], content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream',
                              headers={'Content-Security-Policy': CSP, 'Permissions-Policy': 'camera=(), microphone=(), payment=(), geolocation=()'})
                return
        route.abort()

    check()
    try:
        with sync_playwright() as api:
            engine = api.chromium.launch(executable_path=str(exe), headless=True, timeout=10000,
                                         chromium_sandbox=os.name == 'nt', args=['--mute-audio', '--disable-extensions'])
            try:
                ctx = engine.new_context(offline=True, service_workers='block', accept_downloads=False)
                ctx.route('**/*', serve)
                ctx.route_web_socket('**/*', lambda ws: ws.close())
                page = ctx.new_page()
                page.set_default_timeout(3000)
                page.clock.install(time=datetime(2020, 1, 1, tzinfo=timezone.utc))
                page.clock.pause_at(datetime(2020, 1, 1, 0, 0, 2, tzinfo=timezone.utc))
                game = Browser(page, check, clean)
                page.on('pageerror', lambda err: game.errors.append(err.stack or str(err)))
                page.on('console', lambda msg: game.errors.append(msg.text) if msg.type == 'error' else None)
                check()
                page.goto(ORIGIN, wait_until='domcontentloaded')
                yield game
            finally:
                engine.close()
    except Error as exc:
        raise Unsafe('The private browser could not load or play the saved game. Check Edge or Chrome.') from exc


class Browser:
    def __init__(self, page, check, clean):
        self.page, self.check, self.clean = page, check, clean
        self.keys, self.held, self.errors, self.frames = {}, [], [], 0

    def ready(self):
        self.check()
        if self.page.url != ORIGIN or len(self.page.context.pages) != 1:
            raise Unsafe('The game tried to leave its offline page.')

    def start(self):
        self.ready()
        scene = self.page.evaluate(SCENE)
        scene['error'] = self.clean(self.errors[0][:500].replace(ORIGIN + ':', '/index.html:')) if self.errors else ''
        self.errors.clear()
        return scene

    def step(self, step):
        self.ready()
        for key in self.held:
            if key not in step['keys']:
                self.ready()
                self.page.keyboard.up(key)
        for key in step['keys']:
            if key not in self.held:
                self.ready()
                self.page.keyboard.down(key)
        self.held = step['keys']
        if 'click' in step:
            self.ready()
            self.page.mouse.click(*step['click'])
        for frame in range(0, step['frames'], 30):
            self.ready()
            end = self.frames + min(30, step['frames'] - frame)
            self.page.clock.run_for(round(end * 1000 / 60) - round(self.frames * 1000 / 60))
            self.frames = end
        return self.start()

    def picture(self, path, state):
        self.ready()
        self.page.screenshot(path=path)
