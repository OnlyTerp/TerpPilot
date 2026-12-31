"""A persistent Lune edit session. Only synthetic Studio commands, no user assets."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
from collections import deque
from math import ceil, floor


def place(studio, **fixture):
    class Place(studio):
        def __init__(self):
            super().__init__()
            self.instances.append(dict(id='other', name='Rush (placeId 456)'))
            self.folder = tempfile.TemporaryDirectory()
            self.proc = subprocess.Popen([shutil.which('lune'), 'run', str(Path(__file__).with_suffix('.luau').resolve())],
                                         cwd=self.folder.name, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            self.limit = threading.Timer(600, self.proc.kill)
            self.limit.start()
            self.stats = []
            self.send(fixture)

        def close(self):
            self.limit.cancel()
            self.proc.stdin.close()
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
            self.proc.stdout.close()
            self.folder.cleanup()

        def send(self, data):
            self.proc.stdin.write(json.dumps(data) + '\n')
            self.proc.stdin.flush()
            row = json.loads(self.proc.stdout.readline())
            self.history = row['history'] or []
            if 'stats' in row:
                self.stats.append(row['stats'])
            return row.get('result')

        def state(self):
            return self.send(dict(state=True))

        def ask(self, method, params, wait, check):
            if params['name'] != 'execute_luau':
                return super().ask(method, params, wait, check)
            check()
            args = params['arguments']
            assert args['studio_id'] == 'studio-1' and args['datamodel_type'] == 'Edit'
            self.calls.append('execute_luau')
            text = self.send(dict(code=args['code']))
            if text.startswith('ERROR '):
                raise RuntimeError(text)
            return dict(content=[dict(type='text', text=text)])

    return Place()


def _extent(part, axis):
    x, _, z = part['dir']
    a, b = axis
    return (abs(x*a + z*b)*part['size'][2] + abs(x*b - z*a)*part['size'][0])/2


def _intersects(a, b, margin=0):
    x, y, z = (u-v for u, v in zip(a['at'], b['at']))
    if abs(y) >= (a['size'][1] + b['size'][1])/2 + margin - .001:
        return False
    for part in (a, b):
        dx, _, dz = part['dir']
        for axis in ((dx, dz), (-dz, dx)):
            if abs(x*axis[0] + z*axis[1]) >= _extent(a, axis) + _extent(b, axis) + margin - .001:
                return False
    return True


def _walk(parts):
    """Flood from spawn over this fixture's continuous plate and one-stud road step.

    Inflate obstacles by a four-stud-wide avatar, with five studs of headroom.
    Reach the approach to a solid destination, not the inside of its wall.
    """
    named = {p['path']: p for p in parts if p['path'].count('.') == 1}
    floor_part = named['Workspace.Baseplate']
    sx, _, sz = named['Workspace.Spawn']['at']
    xlim, zlim = (floor(floor_part['size'][i]/2 - 2) for i in (0, 2))
    cx, _, cz = floor_part['at']
    blocked, goals = set(), {}
    for p in parts:
        x, y, z = p['at']
        height = p['size'][1]
        if not p['solid'] or p['kind'] == 'SpawnLocation' or y+height/2 <= 0:
            continue
        w, d = _extent(p, (1, 0)), _extent(p, (0, 1))
        if p['path'].count('.') == 1 and not p['path'].endswith('.Road'):
            goals[p['path']] = (x, z, w, d)
        if y-height/2 >= 5.5:
            continue
        for i in range(floor(x-w-2)+1, ceil(x+w+2)):
            for j in range(floor(z-d-2)+1, ceil(z+d+2)):
                blocked.add((i, j))
    start = round(sx), round(sz)
    if start in blocked:
        return ['spawn obstructed']
    queue, reached = deque([start]), {start}
    while queue and goals:
        x, z = queue.popleft()
        for name, (a, b, w, d) in list(goals.items()):
            if abs(x-a) <= w+3 and abs(z-b) <= d+3:
                del goals[name]
        for cell in ((x-1,z), (x+1,z), (x,z-1), (x,z+1)):
            if abs(cell[0]-cx) <= xlim and abs(cell[1]-cz) <= zlim and cell not in blocked and cell not in reached:
                reached.add(cell)
                queue.append(cell)
    return ['no walk to '+name for name in goals]


def placement_faults(before, after, *, both=False):
    """Independently check saved snapshots, including pre-existing destinations."""
    def geometry(state):
        return {k: p for k, p in state.items() if p['kind'] in ('Part', 'SpawnLocation')
                and p['path'].startswith('Workspace.')}
    old, new = geometry(before), geometry(after)
    faults = set(_walk(old.values()) + _walk(new.values()))
    road = next(p for p in old.values() if p['path'] == 'Workspace.Road')
    narrow = 0 if road['size'][0] < road['size'][2] else 2
    across = (1, 0) if narrow == 0 else (0, 1)
    offsets, rows = [], {}
    for key, p in new.items():
        prior = old.get(key)
        if prior and all(prior[f] == p[f] for f in ('at', 'dir', 'size')):
            continue
        if any(other != key and _intersects(p, q) for other, q in new.items()):
            faults.add('overlap: '+p['path'])
        x, y, z = p['at']
        if not prior and p['path'].endswith(('.Stem', '.Arrow')):
            supports = [q['at'][1]+q['size'][1]/2 for q in old.values()
                        if q['path'] in ('Workspace.Baseplate', 'Workspace.Road')
                        and abs(q['at'][0]-x) <= q['size'][0]/2 and abs(q['at'][2]-z) <= q['size'][2]/2]
            if not supports or abs(y - p['size'][1]/2 - max(supports)) > .001:
                faults.add('ungrounded: '+p['path'])
        if p['path'].endswith('Sign') and y-p['size'][1]/2 < 5:
            if abs(p['at'][narrow]-road['at'][narrow]) < road['size'][narrow]/2 + _extent(p, across):
                faults.add('sign in road headroom')
        if 'StreetLamp.' not in p['path']:
            continue
        side = p['at'][narrow]-road['at'][narrow]
        if abs(side) - _extent(p, across) < road['size'][narrow]/2 + 4 - .001:
            faults.add('lamp footprint on road or shoulder')
        if any(q['path'].lower().endswith(('sign', 'door', 'spawn', 'path')) and _intersects(p, q, 4)
               for q in old.values()):
            faults.add('lamp obstructs an approach')
        if p['path'].endswith('.Stem'):
            offsets.append(abs(side))
            rows.setdefault(side > 0, []).append(p['at'][2-narrow])
    for key, p in after.items():
        if key not in before and p['kind'] == 'Model' and p['path'].endswith('StreetLamp'):
            if p['dir'][narrow]*(1 if p['at'][narrow] > road['at'][narrow] else -1) > -.999:
                faults.add('lamp not facing road')
    if offsets:
        if max(offsets)-min(offsets) > .001 or len(rows) != (2 if both else 1):
            faults.add('wrong verge or varying setback')
        for row in rows.values():
            row.sort()
            if any(b-a < 7-.001 or abs(b-a-(row[1]-row[0])) > .001 for a,b in zip(row,row[1:])):
                faults.add('unequal lamp pitch')
    return sorted(faults)
