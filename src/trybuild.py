"""Start a fresh Godot export, not the editor. No account, normal browser profile or old game saves."""
import http.server
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
from types import SimpleNamespace

from pc import Trouble


def environment(home):
    # Never inherit provider credentials or a project that a tool might discover in its working directory.
    env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'WINDIR', 'PATH', 'TEMP', 'TMP', 'LANG', 'DISPLAY')}
    env.update(dict.fromkeys(('HOME', 'APPDATA', 'LOCALAPPDATA', 'USERPROFILE', 'XDG_DATA_HOME', 'XDG_CONFIG_HOME'), str(home)))
    return env


def launch(argv, home):
    run = subprocess.run(argv, cwd=home, shell=False, env=environment(home), timeout=35, capture_output=True, text=True, encoding='utf-8', errors='replace',
                         stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    log = run.stdout + '\n' + run.stderr
    error = re.search(r'(?im)(?:^\s*|CONSOLE.*?")(?:SCRIPT ERROR|ERROR|FATAL|Uncaught):?\s+([^\r\n]+)', log)
    if error:
        resource = re.search(r'res://[\w./ -]+', error[1])
        raise Trouble('Startup reported an error' + (' involving ' + resource[0][:160] if resource else '') + '. Check the export log')
    if run.returncode:
        raise Trouble(f'The build check exited with code {run.returncode}')
    return log


def copy_project(e, home, skip):
    def ignore(folder, names):
        missing = []
        for name in names:
            path = Path(folder) / name
            if name.casefold() in skip or re.search(r'(?i)(?:^|[._-])(?:env|credentials|tokens?|passwords?|keys?|keystore|saves?|private|signing|id_rsa|pem|pfx|p12|jks|sav)(?:[._-]|$)', name):
                missing.append(name)
            elif path.is_symlink() or getattr(path.lstat(), 'st_file_attributes', 0) & 0x400:
                raise Trouble('Use a project without linked files for startup diagnosis')
        return missing

    folder = shutil.copytree(e.folder, home / 'source', ignore=ignore)
    return SimpleNamespace(folder=folder, exe=e.exe)


def editor(project, home):
    log = launch([str(project.exe), '--headless', '--verbose', '--path', str(project.folder), '--quit-after', '90'], home)
    if not scene(log):
        raise Trouble('Could not confirm a scene started in the editor copy')


def scene(log):
    return 'Godot Engine v4' in log and re.search(r'Loading resource: res://.*\.(?:tscn|scn)', log)


def browser():
    for root in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'):
        for path in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe'):
            exe = Path(os.environ.get(root, '')) / path
            if exe.is_absolute() and exe.is_file():
                return exe
    raise Trouble('I need Edge or Chrome for an isolated web startup check')


def web(out, home):
    # Serve only this set of generated files, never a directory listing or the project.
    types = {'.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm', '.pck': 'application/octet-stream', '.png': 'image/png'}
    prefix = '/' + secrets.token_hex(16) + '/'
    paths = {prefix + p.name: p for p in out.parent.glob(out.stem + '.*') if p.suffix in types and p.is_file() and not p.is_symlink()}
    got, started = set(), threading.Event()
    # Observe the stock Godot shell without changing the build or clicking anything.
    observer = b"""<script>
    const watch = setInterval(() => {
        const c = document.getElementById("canvas"), s = document.getElementById("status");
        if (c && c.width && c.height && !s) {
            clearInterval(watch);
            requestAnimationFrame(() => requestAnimationFrame(() => fetch("opened")));
        }
    }, 100);
    </script>"""

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path == prefix + 'opened':
                started.set()
                self.send_response(204)
                self.end_headers()
                return
            path = paths.get(self.path)
            if not path:
                return self.send_error(404)
            with path.open('rb') as source:
                self.send_response(200)
                self.send_header('Content-type', types[path.suffix])
                self.send_header('Content-length', str(path.stat().st_size + (len(observer) if path == out else 0)))
                self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
                self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
                self.end_headers()
                shutil.copyfileobj(source, self.wfile)
                if path == out:
                    self.wfile.write(observer)
                got.add(path.suffix)

    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f'http://127.0.0.1:{server.server_port}{prefix}{out.name}'
            argv = [str(browser()), '--headless', '--no-first-run', '--disable-background-networking', '--disable-sync', '--mute-audio',
                    f'--user-data-dir={home / "browser"}', '--enable-logging=stderr', url]
            with tempfile.TemporaryFile() as output, subprocess.Popen(argv, shell=False, cwd=home, env=environment(home), stdin=subprocess.DEVNULL,
                    stdout=output, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as process:
                try:
                    started.wait(25)
                finally:
                    process.terminate()
                    try:
                        process.wait(3)
                    except subprocess.TimeoutExpired:
                        process.kill()
                output.seek(0)
                log = output.read().decode('utf-8', 'replace')
        finally:
            server.shutdown()
            thread.join()
    if not started.is_set() or not {'.wasm', '.pck', '.html'} <= got or not re.search(r'CONSOLE.*Godot Engine v4', log) or re.search(r'CONSOLE.*(?:ERROR:|Uncaught)', log):
        raise Trouble('I could not confirm the game got past the web loading screen')
    return 'The web build loaded its game data and opened the game canvas in a fresh browser.'


def start(out, platform):
    with tempfile.TemporaryDirectory(prefix='game-check-') as folder:
        home = Path(folder)
        if platform == 'web':
            return web(out, home)
        if platform != ('windows' if os.name == 'nt' else 'linux'):
            raise Trouble(f'This PC cannot start the {platform} build')
        # The shipped copy stays untouched. Godot on Windows may use Known Folders instead of APPDATA.
        exe = home / out.name
        shutil.copy2(out, exe)
        pck = out.with_suffix('.pck')
        if pck.is_file():
            shutil.copyfile(pck, home / pck.name)
        (home / 'override.cfg').write_text('[application]\nconfig/use_custom_user_dir=true\nconfig/custom_user_dir_name="TerpPilot-' + secrets.token_hex(16) + '"\n', encoding='utf-8')
        log = launch([str(exe), '--headless', '--verbose', '--quit-after', '90', '--log-file', str(home / 'game.log')], home)
        if not scene(log):
            raise Trouble('I could not confirm the exported game loaded a scene')
        return 'The export started headless and loaded a scene without reporting a startup error.'
