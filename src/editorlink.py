"""Project-local helpers, activated only by a direct request to the foreground editor.

A fresh file slot per editor session under the user's local app data, not in a project
that could carry requests with it. The editor claims a request by renaming it; a late
answer cannot satisfy another request. No listener and no arbitrary script interface.
"""
import json
import os
import re
import secrets
import time
from pathlib import Path

import editorwords
from pc import Declined, Trouble


HELPERS = {'unity': 'Assets/Editor/TerpPilotBridge.cs', 'unreal': 'Content/Python/init_unreal.py'}


def step(e, text):
    op = editorwords.parse(text, e.engine)
    if op:
        return dict(do='engine', act='editor', pid=e.pid, project=e.folder.name, engine=e.engine, operation=op)


def checked(game, e):
    front = game.at(game.host.desktop.current())
    if game.halt or not front or (front.engine, front.pid, front.folder) != (e.engine, e.pid, e.folder):
        raise Trouble('The editor or project changed, or you stopped me. I left it alone')


def install(game, e, op):
    path = e.folder / HELPERS[e.engine]
    source = Path(__file__).with_name('editors') / path.name
    data = source.read_bytes()
    remove = op == 'remove'

    def present():
        if path.resolve() != e.folder.resolve() / HELPERS[e.engine] or path.is_symlink():
            raise Trouble('The helper path is redirected. I left it alone')
        if not path.exists():
            return False
        if not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data:
            raise Trouble(f'{path.name} is not my unchanged helper. I left it alone')
        return True

    had = present()
    if had != remove:
        return 'My helper is already in this project.' if had else 'There is no helper here.'
    if remove:
        title, why = f'Remove my editor helper from {e.folder.name}', 'I delete only this script. Restart the editor to finish removing it.'
    else:
        title = f'Install my editor helper in {e.folder.name}'
        why = 'It runs in this editor for this project, can edit and save your work and run project code during play or a build. Use only in a trusted project.'
    if not game.host.approve(title, f'{path}. {why}'):
        raise Declined('I left the project as it is')
    checked(game, e)
    if had != present():
        raise Trouble('The project changed while I waited')
    if remove:
        path.unlink()
        return 'Removed the helper script. Restart the editor to unload it.'
    path.parent.mkdir(exist_ok=True)
    with path.open('xb') as f:
        f.write(data)
    if not present():
        raise Trouble('I could not check that the script was installed')
    return ('Installed the helper. Give Unity focus and let it compile.' if e.engine == 'unity' else
            'Installed the helper. Enable Python Editor Script Plugin and restart Unreal to load it.')


def session(e):
    parent = Path(os.environ['LOCALAPPDATA']) / 'TerpPilot/Editors' / str(e.pid)
    try:
        key = (parent / 'ready').read_text('utf-8-sig')
    except FileNotFoundError:
        return None
    if re.fullmatch('[a-f0-9]{32}', key):
        return parent / key


def ask(game, e, op, seconds=10):
    box = session(e)
    if not box:
        raise Trouble('The helper has not loaded. Let Unity compile, or restart Unreal with Python enabled')
    key = secrets.token_hex(16)
    pending, outgoing, reply = box / (key + '.tmp'), box / 'ask', box / (key + '.say')
    payload = dict(op, id=key, until=int(time.time()) + 10, root=str(e.folder))
    try:
        with pending.open('x', encoding='utf-8') as f:
            json.dump(payload, f, allow_nan=False)
        checked(game, e)
        # Local NTFS: publish a complete file without replacing a request still waiting.
        try:
            os.link(pending, outgoing)
        except FileExistsError:
            raise Trouble('The editor is still taking the last request')
        end = time.monotonic() + seconds
        while time.monotonic() < end and not game.halt:
            if reply.is_file():
                answer = json.loads(reply.read_text('utf-8-sig'))
                if answer.get('wrong'):
                    raise Trouble(answer['wrong'])
                if not answer.get('said'):
                    raise Trouble('The editor did not confirm the change')
                return answer['said']
            time.sleep(.025)
        raise Trouble('I stopped waiting for the editor. It may already have started; check there before repeating')
    finally:
        if outgoing.exists() and os.path.samefile(pending, outgoing):
            outgoing.unlink(missing_ok=True)
        pending.unlink(missing_ok=True)
        reply.unlink(missing_ok=True)


def serve(game, e, request):
    host = game.host
    text = getattr(host, 'order', '') or getattr(host, 'goal', '') or host.asked
    wanted = step(e, text)
    if (not wanted or any(request.get(k) != v for k, v in wanted.items()) or getattr(host, 'by_phone', False)
            or getattr(getattr(host, 'terppilot', None), 'guest', False)):
        raise Trouble('Ask me directly with that editor in front')
    checked(game, e)
    action = wanted['operation']
    op = action['op']
    try:
        if op in ('install', 'remove'):
            return install(game, e, op)
        if not (e.folder / HELPERS[e.engine]).is_file():
            if op == 'errors':
                return game.do_error(e, {})
            return install(game, e, op) + ' Then repeat your request.'
        if op == 'errors' and (e.engine == 'unreal' or not session(e)):
            return game.do_error(e, {})
        if op in ('build', 'lighting'):
            what = f'Build the saved scene for Windows in a fresh Builds folder in {e.folder.name}' if op == 'build' else f'Build the light maps for this level in {e.folder.name}'
            if not host.approve(what, 'This can run project code and take a while. Nothing is published'):
                raise Declined('I did not start a build')
        said = ask(game, e, action, 1800 if op in ('build', 'lighting') else 10)
        if op == 'errors' and said == 'none':
            return game.do_error(e, {})
        if op in ('play', 'stop'):
            goal = 'Playing.' if op == 'play' else 'Stopped.'
            end = time.monotonic() + 15
            while not game.halt and time.monotonic() < end:
                if ask(game, e, dict(op='status')) == goal:
                    return goal
                time.sleep(.15)
            raise Trouble('The editor took the request but I could not verify play mode')
        return said
    except (OSError, ValueError) as why:
        raise Trouble(f'I could not finish with the editor helper: {why}') from why
