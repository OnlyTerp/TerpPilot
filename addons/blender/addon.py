"""The local user's words name an operation, or the planner's sentence for them, from the same small set. Blender owns the scene and its undo stack."""
import hashlib
import json
import os
import re
from pathlib import Path
import secrets
import threading
import time
import tomllib
import zipfile

from .spoken import COLOR, check_copy, copy_request, hued, measured, of_scene, parse, selection_copy, transfer, SAME
from .jobs import job, reserved
from .sculpt import build, wish

PACK = 'TerpPilot for Blender.zip'
SETUP = f"In Blender choose Edit, Preferences, Add-ons, Install from Disk in the drop-down menu, take {PACK} from TerpPilot Exports in your home folder, and switch TerpPilot on. Keep Blender in front."


class NoHelper(RuntimeError):
    """Nothing was sent, so the planner does the edit with what is on the screen, as before there was a helper."""
    untouched = True


class Addon:
    WHOLE = True
    DO = {"blender"}
    PROOF = "Blender answered"
    PROMPT = '''
    {"do":"blender","words":"move this up 2 meters"}  In front, one edit: select Barrel; select this (under mouse); move this 2 meters on x; rotate this 90 degrees around z; scale this by 1.5; extrude the top face 0.5 meters; bevel this by 5 mm with 3 segments; mirror this on x; make this matte red (glossy, metallic); make this low poly; unwrap this; apply scale; put the origin at the bottom; fix the origin and scale for unity; rename this to Crate; check this mesh; point the camera at this; render a preview; export this as fbx for unity; undo everything.
    Also: add a cube (plane, cone, cylinder, UV sphere, ico sphere, torus; at the 3D cursor); switch to front view (back, top, bottom, left, right; not the camera).
    Named object: list the objects; export a dark slate copy of SeaRock 1.5 meters tall as glb (wide, deep, across; 0.5 times its size). Only his colour, size and new folder ("in Props"). Smaller/bigger: 0.8/1.25. No scripts, keys or expect.
    Existing model or kit, even "park the taxi beside the house", "ten trees along the path", "mage walks on W": {"do":"blender","words":"export selection for game"}. It finds a named model, or takes the selection for "this". No select or scale step. Roblox ends at the checked file. For his open Godot level then engine's act "place_model". It finds landmark, size, collision and W, places and saves. Don't ask side or distance.
    One step for each edit.
    '''

    def __init__(self, host):
        self.host = host
        self.by_hand = False
        self.halt = threading.Event()
        self.back = {}
        self.touched = ''
        self.earlier = ''                   # what he had asked for before he answered a question about it, see made.meant

    def quick(self, text, window):
        if (not self.by_hand and window and (getattr(window, 'app', '') or '').casefold() == 'blender.exe'
                and (parse(text) or job(text) or not reserved(text) and not copy_request(text) and not transfer(text) and wish(text))):
            return dict(do='blender', more=True)

    def around(self):
        if self.by_hand:
            return 'No Blender helper this session. Use visible controls one step at a time, checking each result. Never run scripts.'

    def serve(self, step, window):
        self.back = {}
        self.touched = ''                   # the object that this step changed, for a game that has a copy of it
        self.halt.clear()
        if self.by_hand:
            raise NoHelper('No Blender helper this session. Use visible controls and check the result.')
        if not window or (window.app or '').casefold() != 'blender.exe':
            raise RuntimeError('Bring the Blender scene to the front first.')
        # Pilot strips mark from all but its own undo records. The planner may only put his words into one of
        # the sentences that parse() knows. No arguments, no Python.
        if set(step) - {'do', 'more', 'mark', 'words'}:
            raise RuntimeError('Say the Blender edit directly. I cannot run scripts or extra instructions.')
        order = ''
        if 'mark' in step:
            command = dict(action='undo', mark=step['mark'])
        else:
            first, *earlier = self.host.order.split(' user: ')
            order, all_ = first, ' '.join([*earlier, first])           # what he said before counts where he points back to it or answers a question, and then his last word stands last
            words = str(step.get('words') or '')
            tail = re.fullmatch(r'(?i)export (?!.*\b(?:as|copy)\b)[\w .-]{1,60} for (?:the |my )?(?:game|level)(?:[:,;](.*))?', words)
            if words == "export selection for game" or tail and (re.search(r'(?i)\b(?:keep\w*|same|own)\b', tail[1] or '') or not re.search(rf'(?i)\b(?:{COLOR})\b', tail[1] or '')):          # whom it is about and how big stands in his words
                target = transfer(order)
                if not target:
                    raise RuntimeError('His words name no selection for a game. For one object "list the objects", then "export a copy of NAME 1.5 meters tall as glb".')
                words = 'export selection for ' + target
            command = selection_copy(order, order) or selection_copy(order, words)
            if command and not command['expected'] and not re.search(r'(?i)\b(?:this|these|those|select\w*)\b', order):
                # He names a thing that is no word of ours, and what is selected may be something else
                whole, near = of_scene(order, self.exchange(window.at, dict(action='list')).get('say') or '')
                if len(whole) == 1:
                    command.update(expected=whole[0], exact_name=True)
                elif not whole and len(near) == 1:
                    command.update(expected=near[0], exact_name=True)
                elif some := whole or near:
                    raise RuntimeError(f'His words fit {", ".join(some[:6])}. For each one he means: export a copy of {some[0]} as glb, with the size and colour he said.')
            named = parse(re.sub(r'\s*\([^()]*\)', '', words)) if not command else None
            # A copy of an object by its name goes where the hand-off of one selection has no words for it. What walks, comes as a kit or has to block goes by the hand-off
            if named and (named['action'] in ('list', 'inspect') or named['action'] == 'gamecopy' and named.get('name') and (
                    named['color'] or named['times'] or not re.search(r'(?i)\b(?:kit|trees|pines|oaks|solid|collisions?|colliders?|(?:walk|pass|go) through|block(?:s|ing)? (?:me|him|her|us|people|(?:the )?players?)|w)\b', order))):
                command = named
            if not command and not copy_request(order) and (
                    transfer(order) and not (parse(order) or job(order))
                    or re.search(r'(?i)\b(?:godot|roblox)\b', order) and re.search(r'(?i)\b(?:select|selected|selection|pick)\b', order) and re.search(r'(?i)\b(?:export|into|level|project)\b', order)):
                raise RuntimeError('Use {"do":"blender","words":"export selection for game"}. New colour, part of its size or several objects: "export a copy of NAME as glb", with colour and size in it. No edits.')
            command = command or parse(order) or job(order)
            if not command and reserved(order) and not copy_request(order):
                raise RuntimeError('I cannot verify that whole Blender request. I left the scene alone.')
            if not command and not copy_request(order) and (spec := wish(order)):
                say, mark = build(self, window, order, spec)
                self.back = dict(do='blender', mark=mark) if mark else None
                return say
            if not command and order:
                command = parse(re.sub(r'\s*\([^()]*\)', '', str(step.get('words') or '')))
                if command and copy_request(order) and command['action'] != 'gamecopy':
                    raise RuntimeError('Export the sized copy in one step without editing the original.')
                if command and command['action'] == 'material' and not (re.search(rf"\b{command['color']}\b", order, re.I) if 'rgb' not in command else hued(command['color'], all_)):
                    raise RuntimeError('Say the material color directly. I will not substitute a different color.')
        if not command and re.match(r'(?i)\s*export\b.*\bglb\b', str(step.get('words') or '')):
            raise RuntimeError('One object a step, only like this: export a [colour] copy of NAME [1.5 meters tall, or 0.25 times its size] as glb. The colour in his words; leave it out if none is a colour.')
        if not command and 'mark' not in step and order and (m := re.fullmatch(r'(?i)(scale|move|rotate|turn|make|paint|colou?r|bevel|mirror|unwrap) (?:the )?([\w][\w.-]{0,60})( .+)?', str(step.get('words') or '').strip())):
            command = parse(f'{m[1]} this{m[3] or ""}')          # "scale Teddy by 2": the same edit, on the object of that name
            if command and (reply := self.exchange(window.at, dict(action='select', name=m[2]))).get('error'):
                raise RuntimeError(reply['error'])
        if not command:
            raise RuntimeError('Say one Blender edit at a time, including its amount and axis.')
        if command['action'] == 'gamecopy' and not command.get('target'):
            known = measured(order, command['name'], command.get('axis', 'height'), self.exchange(window.at, dict(action='list')).get('say') or '') if command.get('value') and command.get('name') and SAME.search(order) else ()
            check_copy(f'{self.earlier} {all_}'.strip() + ' for godot' * (' for godot' in str(step.get('words') or '').lower()), command, known)          # TerpPilot itself adds that where his words lead into the open scene
        reply = self.exchange(window.at, command)
        if reply.get('error'):
            raise RuntimeError(reply['error'])
        if reply.get('unavailable'):
            return self.host.result("nothing", reply['unavailable'])
        if command['action'] not in ('select', 'point', 'camera', 'undo'):
            self.touched = reply.get('object') or ''
        if reply.get('mark'):
            self.back = dict(do='blender', mark=reply['mark'])
        elif command['action'] in ('export', 'render', 'gamecopy') or command.get('task') == 'versions':
            self.back = None                # a new local file is not part of Blender's undo stack
        say = reply['say']
        if command['action'] == 'gamecopy' and command.get('name') and not command['color'] and (said := [m[0] for m in re.finditer(rf"(?i)\b(?:{COLOR})\b", order) if not re.search(r"(?i)\b(?:keep\w*|same|own|stays?|already)\b", order[max(0, m.start() - 40):m.end() + 20])]):
            say += f" It keeps its own colour. If he wants {command['name']} {said[-1].lower()}, export it again as a {said[-1].lower()} copy."
        return self.host.result("done", say, command['action'])

    def way_back(self, step):
        return self.back

    def stop(self):
        self.halt.set()

    def setup(self):
        """Manual install uses the same extension and the same pinned files as the local offer."""
        here = Path(self.host.here)
        bundle = tomllib.loads((here / 'bundle.toml').read_text('utf-8'))
        files = {'blender_manifest.toml': bundle['manifest'].encode('utf-8')}
        for name, digest in bundle['files'].items():
            data = (here.parents[1] / 'kit' / name).read_bytes().replace(b'\r\n', b'\n')
            if hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError('The Blender helper has changed. I did not package it.')
            files['__init__.py' if name == 'blender_pilot.py' else name] = data
        folder = Path.home() / 'TerpPilot Exports'
        folder.mkdir(exist_ok=True)
        path = folder / PACK
        if path.exists():
            path = folder / f'TerpPilot for Blender-{secrets.token_hex(4)}.zip'
        with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED) as pack:
            for name, data in files.items():
                pack.writestr(name, data)
        return SETUP.replace(PACK, path.name)

    def exchange(self, at, command):
        folder = Path(os.environ['LOCALAPPDATA']) / 'TerpPilot' / 'Blender'
        slot = folder / str(int(at['pid']))
        if not slot.is_dir():
            raise NoHelper('No helper in this Blender. Use visible controls and check the result. ' + self.setup())
        hwnd = int(at['window_id'])
        bar = self.host.bar_bounds() if command['action'] == 'install' else None
        # front remembers his target while he types. Blender checks the
        # actual foreground, so don't post the request until both agree.
        until, desktop = time.monotonic() + 3, getattr(self.host, 'desktop', None)
        while desktop and (desktop.look() != hwnd or desktop.front != hwnd):
            left = until - time.monotonic()
            if left <= 0:
                raise RuntimeError('Keep Blender in front. I did not send the edit.')
            if self.halt.wait(min(.02, left)):
                raise RuntimeError('Stopped before sending the Blender request.')
        tag = secrets.token_hex(16)
        out, pending, reply = slot / (tag + '.tmp'), slot / 'request', slot / (tag + '.reply')
        expiry = time.monotonic() + 2
        request = dict(id=tag, hwnd=hwnd, until=expiry, command=command)
        if bar:
            request['bar'] = bar
        try:
            # Atomic handoff on Windows. Blender claims by renaming the whole file, never by reading a partial write.
            out.write_text(json.dumps(request), encoding='utf-8')
            if self.halt.is_set():
                raise RuntimeError('Stopped before sending the Blender request.')
            try:
                out.rename(pending)
            except FileExistsError:
                raise RuntimeError('Blender already has a request waiting.') from None
            long = command['action'] in ('render', 'export', 'gamecopy', 'uv', 'draft', 'install', 'scene')
            end = expiry + (58 if long else 6)
            while not self.halt.wait(.025):
                try:
                    return json.loads(reply.read_text('utf-8'))
                except (FileNotFoundError, PermissionError):
                    pass                    # Windows may still hold the rename handle
                now = time.monotonic()
                if now > end or now > expiry and pending.exists():
                    break
            if pending.exists() and pending.read_text('utf-8') == json.dumps(request):
                pending.unlink(missing_ok=True)
                raise RuntimeError('Blender did not take this request. ' + self.setup())
            raise RuntimeError('Blender already took the request. Check the scene before trying again.')
        finally:
            out.unlink(missing_ok=True)
            reply.unlink(missing_ok=True)
