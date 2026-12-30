"""Find and check a local preview. No command or address comes from an agent's reply."""
import http.client
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

import psutil

import native
import pc


ENTRIES = ('project.godot', 'package.json', 'server.js', 'app.py', 'main.py', 'index.html')
HOST = '127.0.0.1'


def tool(name):
    for place in os.get_exec_path():
        if not os.path.isabs(place) or place.startswith(('\\\\', '//')):
            continue
        exe = Path(place) / (name + '.exe')
        if exe.is_file() and not (name == 'python' and exe.parent.name.lower() == 'windowsapps'):
            return str(exe)
    return ''


def godot():
    """His Godot 4: on the PATH, the one that runs, or the single file that he downloaded and never installed."""
    if exe := tool('godot') or tool('godot4'):
        return exe
    for p in psutil.process_iter(['name', 'exe']):
        if re.match(r'(?i)godot(?!.*_v?3\.)', p.info['name'] or '') and p.info['exe']:
            return p.info['exe']
    for place in ('Downloads', 'Desktop', 'Documents'):
        with suppress(OSError):
            found = [f for f in (*(Path.home() / place).glob('Godot_v4*.exe'), *(Path.home() / place).glob('Godot_v4*/Godot_v4*.exe')) if f.is_file() and local(f) and 'console' not in f.name]
            if found:
                return str(max(found, key=lambda f: f.stat().st_mtime))
    return ''


class BadStart(pc.Trouble):
    """A fault in the delivered project, not a refusal or missing tool."""

    def __init__(self, message, observation=''):
        super().__init__(message)
        self.observation = observation or message.split('. ')[0].rstrip('.')


def missing(name):
    return pc.Trouble(f'I couldn’t find {name} on this PC. Say “install {name}” and I’ll show you the installer first.')


def local(path):
    return not getattr(path.lstat(), 'st_file_attributes', 0) & 0x400 and not path.is_symlink()


def find(path, choices=ENTRIES):
    for name in choices:
        file = path / name
        if os.path.lexists(file) and local(file) and file.is_file() and file.stat().st_nlink == 1:
            return file


def entry(folder, private):
    if found := find(folder):
        return found
    # One wrapper directory is common. Never guess between a client and a server.
    hits = []
    for n, child in enumerate(folder.iterdir()):
        if n >= 100:
            raise pc.Trouble('There are too many folders to choose a project here. Put the start file in the project folder.')
        if child.name.startswith('.') or child.name in ('node_modules', 'venv') or not local(child) or not child.is_dir() or private(child):
            continue
        if found := find(child):
            hits.append(found)
    if len(hits) != 1:
        if hits:
            raise pc.Trouble('There are several projects in this folder. Put the one to start at the top.')
        raise BadStart('I found no start file here. Check the folder for index.html, package.json, server.js, app.py, main.py or project.godot.')
    return hits[0]


@dataclass(frozen=True)
class Plan:
    file: Path
    kind: str
    command: tuple
    stamp: tuple

    def question(self):
        line = subprocess.list2cmdline(self.command).replace('{port}', '<free port>') if self.command else 'Open index.html in a local web preview'
        return f'{self.file.parent}\n{line}\nThis runs the project’s own code.'


def plan(folder, private=lambda folder: False):
    file = entry(folder, private)
    root = file.parent
    info = file.stat()
    def run(kind, *command):
        return Plan(file, kind, command, (info.st_ino, info.st_size, info.st_mtime_ns))
    if file.name == 'project.godot':
        exe = godot()
        if not exe:
            raise missing('Godot')
        return run('Godot game', exe, '--path', str(root))
    if file.suffix == '.py':
        python = root / '.venv' / 'Scripts' / 'python.exe'
        exe = str(python) if python.is_file() and python.resolve().is_relative_to(root) else tool('python')
        if not exe:
            raise missing('Python')
        with file.open(encoding='utf-8', errors='replace') as stream:
            start = stream.read(32000)
        if re.search(r'(?m)^(?:from flask import|import flask\b)', start):
            return run('Flask app', exe, '-m', 'flask', '--app', file.stem, 'run', '--no-reload', '--host', HOST, '--port', '{port}')
        if re.search(r'(?m)^(?:from fastapi import|import fastapi\b)', start):
            return run('FastAPI app', exe, '-m', 'uvicorn', file.stem + ':app', '--host', HOST, '--port', '{port}')
        return run('Python app', exe, file.name)
    if file.suffix == '.html':
        return run('web page')
    if file.name == 'server.js':
        if not (node := tool('node')):
            raise missing('Node.js')
        return run('Node app', node, file.name)
    try:
        if info.st_size > 512000:
            raise ValueError
        package = json.loads(file.read_text('utf-8-sig'))
        scripts = package.get('scripts', {})
        deps = {**package.get('dependencies', {}), **package.get('devDependencies', {})}
        if not isinstance(scripts, dict):
            raise ValueError
    except (ValueError, TypeError, AttributeError, RecursionError):
        raise BadStart('I couldn’t read package.json. Check its size and JSON syntax.') from None
    if any(isinstance(d, str) and d.startswith(('git+', 'git://', 'github:')) for d in deps.values()) and not tool('git'):
        raise missing('Git')
    script = next((s for s in ('dev', 'start') if isinstance(scripts.get(s), str) and scripts[s].strip()), '')
    if not script:
        file = find(root, ('server.js', 'index.html'))
        if not file:
            raise BadStart('There’s no dev or start script in package.json. Ask your agent to add one.')
        info = file.stat()
        if file.suffix == '.html':
            return run('web page')
    if not (node := tool('node')):
        raise missing('Node.js')
    if not script:
        return run('Node app', node, file.name)
    vite = scripts[script].strip() == 'vite'
    if (deps and not (root / 'node_modules').is_dir()) or (vite and not (root / 'node_modules/vite').is_dir()):
        raise pc.Trouble('Project packages are missing. Review package.json before running npm install in this folder.')
    npm = Path(node).parent / 'node_modules/npm/bin/npm-cli.js'
    if not npm.is_file():
        raise missing('npm')
    flags = ('--', '--host', HOST, '--port', '{port}', '--strictPort') if vite else ()
    return run('Vite app' if vite else 'Node app', node, str(npm), 'run', script, *flags)


def problem(log):
    if re.search('EADDRINUSE|address already in use|WinError 10048|port .*already in use', log, re.I):
        return 'The port is already taken. Set the server to use PORT or choose another port.'
    if m := re.search(r'''(?:No module named|Cannot find (?:package|module)) ['"]?([\w@.-]{1,50})''', log):
        return f'The project can’t find the dependency {m[1]}. Check its packages in this folder.'
    if re.search('not recognized|not found|ENOENT', log, re.I):
        return 'A command or file is missing. Check the project folder and its dependencies.'
    return 'The project stopped before I could verify a preview. Check its start file and dependencies.'


def home_page(port):
    """None while unavailable, an empty string on success, otherwise a specific fault."""
    connection = http.client.HTTPConnection(HOST, port, timeout=.6)
    try:
        connection.request('GET', '/')
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            return f'the local server returned HTTP {response.status} at /'
        return '' if response.read(1) else 'the local server returned an empty page at /'
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def static(root, alone=False):
    """Only public web assets, no folder listings, config files or links out of the project. alone: the page may not reach the internet either."""
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import unquote, urlsplit

    class Page(SimpleHTTPRequestHandler):
        def send_head(self):
            path = unquote(urlsplit(self.path).path).lstrip('/') or 'index.html'
            parts = path.split('/')
            if (self.headers.get('Host') != f'{HOST}:{self.server.server_port}' or '\\' in path or ':' in path
                    or '\0' in path or any(not p or p.startswith('.') for p in parts)
                    or not re.search(r'\.(?:html?|css|m?js|png|jpe?g|svg|gif|webp|ico|woff2?|ttf|wasm|mp3|ogg|wav)$', path, re.I)):
                return self.send_error(404)
            try:
                file = root.joinpath(*parts)
                if not file.is_file() or file.resolve() != file or file.stat().st_nlink != 1:
                    return self.send_error(404)
            except (OSError, ValueError):
                return self.send_error(404)
            return super().send_head()

        def end_headers(self):
            self.send_header('Cache-Control', 'no-store')
            if alone:
                self.send_header('Content-Security-Policy', "default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; form-action 'none'")
            super().end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer((HOST, 0), lambda *args: Page(*args, directory=str(root)))
    threading.Thread(target=server.serve_forever, args=(.1,), daemon=True).start()
    return server


class Preview:
    def __init__(self, plan, alone=False):
        self.plan, self.alone = plan, alone
        self.window = self.server = self.running = self.output = None
        self.loop = self.place = None
        self.port = 0
        self.issue = None

    def close(self):
        if self.loop:
            if self.loop.at is self.place:
                self.loop.at = None
            if self.loop.now and self.loop.now[1] is self.running:
                self.loop.now = None
            self.loop = self.place = None
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        if self.running:
            if self.running.alive:
                # npm can exit before its server releases the inherited log.
                # Wait for every member of our job, not just the launcher.
                members = []
                for pid in self.running.pids():
                    with suppress(psutil.NoSuchProcess):
                        members.append(psutil.Process(pid))
                self.running.stop(kindly=0)
                psutil.wait_procs(members, timeout=2)
            self.running = None
        if self.output:
            self.output.cleanup()
            self.output = None

    def launch(self):
        if not self.plan.command:
            self.server = static(self.plan.file.parent, self.alone)
            self.port = self.server.server_port
            return
        import playtest
        import win32job
        import workers
        port = str(playtest.free_port())
        cmd = [port if arg == '{port}' else arg for arg in self.plan.command]
        env = workers.plain_env()
        for key in ('PYTHONHOME', 'PYTHONPATH', 'VIRTUAL_ENV', 'NODE_OPTIONS'):
            env.pop(key, None)
        env.update(PORT=port, HOST=HOST, BROWSER='none', NO_COLOR='1', PYTHONUNBUFFERED='1')
        self.output = tempfile.TemporaryDirectory(prefix='TerpPilot-preview-')
        try:
            self.running = playtest.Running(cmd, str(self.plan.file.parent), Path(self.output.name) / 'run.log', env=env)
        except win32job.error as e:
            raise pc.Trouble('Windows couldn’t contain the preview. Nothing was started.') from e

    def handoff(self, loop, window, url):
        """Use the same foreground project for the next run, crash or fix."""
        from playtest import Place, Way
        folder = str(self.plan.file.parent)
        pid = self.running.pid if self.running else 0
        argv = self.running.p.args if self.running else ()
        place = Place(folder, 'web' if url else 'app', window, pid, argv, url)
        if self.running:
            way = Way(argv, subprocess.list2cmdline(argv), web=bool(url), url=url)
            loop.now = [os.path.normcase(folder), self.running, way, url, place.name]
        self.loop, self.place = loop, place
        loop.touch(place)

    def listeners(self):
        if self.server:
            return [self.port]
        if not self.running or not self.running.alive:
            return []
        if self.plan.kind == 'Godot game':
            return [h for h, pid, title in native.titles() if pid == self.running.pid and title
                    and not native.u.IsHungAppWindow(h) and not re.search(r'\b(?:alert|warning|error)\b', title, re.I)]
        try:
            pids = self.running.pids()
            return [c.laddr.port for c in psutil.net_connections('tcp4') if c.pid in pids and c.status == psutil.CONN_LISTEN
                    and c.laddr.ip in (HOST, '0.0.0.0')]
        except psutil.Error:
            return []

    def ready(self):
        sockets = self.listeners()
        if self.plan.kind == 'Godot game':
            self.window = next(iter(sockets), None)
            return bool(self.window)
        self.issue = None
        if len(sockets) == 1:
            issue = home_page(sockets[0])
            if issue is not None and self.listeners() == sockets:
                self.issue = issue
                if not issue:
                    self.port = sockets[0]
                    return True
        return False

    def start(self, stopped):
        if stopped():
            raise pc.Declined('Stopped before starting the preview.')
        try:
            self.launch()
            end = time.monotonic() + 20
            while not stopped():
                if self.ready():
                    if not self.window:
                        return
                    # Ignore the temporary window shown while Godot loads the project.
                    time.sleep(.4)
                    if not stopped() and self.ready():
                        return
                if self.running and not self.running.alive:
                    raise BadStart(problem(self.running.text(8192)), 'the project exited before its local preview was ready')
                if time.monotonic() >= end:
                    if self.issue:
                        raise BadStart(self.issue.capitalize() + '.', self.issue)
                    raise pc.Trouble('No game window opened.' if self.plan.kind == 'Godot game' else
                                     'I couldn’t verify one local web server answering at / within 20 seconds.')
                time.sleep(.2)
            raise pc.Trouble('Stopped before the preview was ready.')
        except (OSError, psutil.Error) as e:
            raise pc.Trouble('Windows couldn’t start or check this preview.') from e
