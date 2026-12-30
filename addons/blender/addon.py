"""Only the local user's words name an operation. Blender owns the scene and its undo stack."""
import json
import os
from pathlib import Path
import secrets
import threading
import time

from .spoken import parse

SETUP = "In Blender's Preferences, Add-ons, install kit/blender_pilot.py from disk and enable TerpPilot. Keep Blender in front."


class Addon:
    WHOLE = True
    DO = {"blender"}
    PROMPT = '''
    {"do":"blender"}  One request in the Blender window: select under the mouse or by name, transform, extrude, bevel, mirror, color, simplify, unwrap, prepare a game mesh, rename, check, aim camera, render preview, export FBX/GLB locally or undo the voice edits.
    Give no arguments. The add-on takes the request from the user's own words. Never type scripts or keys to do these jobs. If it cannot do one, say why and stop.
    '''

    def __init__(self, host):
        self.host = host
        self.halt = threading.Event()
        self.back = {}

    def quick(self, text, window):
        if window and (getattr(window, 'app', '') or '').casefold() == 'blender.exe' and parse(text):
            return dict(do='blender', more=True)

    def serve(self, step, window):
        self.back = {}
        self.halt.clear()
        if not window or (window.app or '').casefold() != 'blender.exe':
            raise RuntimeError('Bring the Blender scene to the front first.')
        # Pilot strips mark from all but its own undo records. No model-written arguments or Python.
        if set(step) - {'do', 'more', 'mark'}:
            raise RuntimeError('Say the Blender edit directly. I cannot run scripts or extra instructions.')
        if 'mark' in step:
            command = dict(action='undo', mark=step['mark'])
        else:
            command = parse(self.host.order.partition(' user: ')[0])
        if not command:
            raise RuntimeError('Say one Blender edit at a time, including its amount and axis.')
        reply = self.exchange(window.at, command)
        if reply.get('error'):
            raise RuntimeError(reply['error'])
        if reply.get('mark'):
            self.back = dict(do='blender', mark=reply['mark'])
        elif command['action'] in ('export', 'render'):
            self.back = None                # a new local file is not part of Blender's undo stack
        return reply['say']

    def way_back(self, step):
        return self.back

    def stop(self):
        self.halt.set()

    def exchange(self, at, command):
        folder = Path(os.environ['LOCALAPPDATA']) / 'TerpPilot' / 'Blender'
        slot = folder / str(int(at['pid']))
        if not slot.is_dir():
            raise RuntimeError(SETUP)
        tag = secrets.token_hex(16)
        out, pending, reply = slot / (tag + '.tmp'), slot / 'request', slot / (tag + '.reply')
        expiry = time.monotonic() + 2
        request = dict(id=tag, hwnd=int(at['window_id']), until=expiry, command=command)
        try:
            # Atomic handoff on Windows. Blender claims by renaming the whole file, never by reading a partial write.
            out.write_text(json.dumps(request), encoding='utf-8')
            if self.halt.is_set():
                raise RuntimeError('Stopped before sending the Blender request.')
            try:
                out.rename(pending)
            except FileExistsError:
                raise RuntimeError('Blender already has a request waiting.') from None
            long = command['action'] in ('render', 'export', 'uv')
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
                raise RuntimeError('Blender did not take this request. ' + SETUP)
            raise RuntimeError('Blender already took the request. Check the scene before trying again.')
        finally:
            out.unlink(missing_ok=True)
            reply.unlink(missing_ok=True)
