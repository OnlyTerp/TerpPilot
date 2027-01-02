"""The local user's words name an operation, or the planner's sentence for them, from the same small set. Blender owns the scene and its undo stack."""
import json
import os
import re
from pathlib import Path
import secrets
import threading
import time

from .spoken import parse

SETUP = "In Blender's Preferences, Add-ons, install kit/blender_pilot.py from disk and enable TerpPilot. Keep Blender in front."


class NoHelper(RuntimeError):
    """Nothing was sent, so the planner does the edit with what is on the screen, as before there was a helper."""
    untouched = True


class Addon:
    WHOLE = True
    DO = {"blender"}
    PROMPT = '''
    {"do":"blender","words":"move this up 2 meters"}  One edit in the Blender window in front, as one of these sentences, word for word: select Barrel; select this (under the mouse); move this up 2 meters (down, left, right, forward, back; mm, cm, meters, units; or: move this 2 meters on x); rotate this 90 degrees around z; scale this by 1.5 (or: on z); extrude the top face 0.5 meters; extrude this face 0.5 meters; bevel this by 5 mm with 3 segments (or these edges); mirror this on x; make this matte red (glossy, metallic; one plain color); make this low poly (half the triangles); unwrap this (smart UV unwrap); apply scale; put the origin at the bottom (or center); fix the origin and scale for unity; rename this to Crate; check this mesh (counts triangles too); point the camera at this; render a preview; export this as fbx for roblox (glb; unity, godot); undo everything.
    Also: add a cube (plane, cone, cylinder, UV sphere, ico sphere, torus; at the 3D cursor only); switch to front view (back, top, bottom, left, right; changes the viewport, not the camera).
    Smaller or bigger means 0.8 or 1.25. One step per requested edit. End with done and no expect. Without the helper or for other jobs, use visible controls, checking each effect. Never run scripts.
    '''

    def __init__(self, host):
        self.host = host
        self.by_hand = False
        self.halt = threading.Event()
        self.back = {}

    def quick(self, text, window):
        if not self.by_hand and window and (getattr(window, 'app', '') or '').casefold() == 'blender.exe' and parse(text):
            return dict(do='blender', more=True)

    def around(self):
        if self.by_hand:
            return 'No Blender helper this session. Use visible controls one step at a time, checking each result. Never run scripts.'

    def serve(self, step, window):
        self.back = {}
        self.halt.clear()
        if self.by_hand:
            raise NoHelper('No Blender helper this session. Use visible controls and check the result.')
        if not window or (window.app or '').casefold() != 'blender.exe':
            raise RuntimeError('Bring the Blender scene to the front first.')
        # Pilot strips mark from all but its own undo records. The planner may only put his words into one of
        # the sentences that parse() knows. No arguments, no Python.
        if set(step) - {'do', 'more', 'mark', 'words'}:
            raise RuntimeError('Say the Blender edit directly. I cannot run scripts or extra instructions.')
        if 'mark' in step:
            command = dict(action='undo', mark=step['mark'])
        else:
            order = self.host.order.partition(' user: ')[0]
            command = parse(order) or order and parse(re.sub(r'\s*\([^()]*\)', '', str(step.get('words') or '')))        # the brackets are ours, see PROMPT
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
            raise NoHelper('No helper in this Blender. Use visible controls and check the result. ' + SETUP)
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
            try:
                stale = pending.read_text('utf-8') == json.dumps(request)
                if stale:
                    pending.unlink(missing_ok=True)
            except (FileNotFoundError, PermissionError):
                stale = False
            if stale:
                raise RuntimeError('Blender did not take this request. ' + SETUP)
            raise RuntimeError('Blender already took the request. Check the scene before trying again.')
        finally:
            out.unlink(missing_ok=True)
            reply.unlink(missing_ok=True)
