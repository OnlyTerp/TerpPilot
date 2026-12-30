"""Show first dispatch changes, without running the steps: python lab/routes.py BASE NEW

BASE and NEW are git revisions or unpacked trees (src, lab). Run in an
isolated Linux lab container without a network, with the lab requirements.
Each row is a fresh request, not a follow-up. The foreground is synthetic;
a match does not prove execution, verification or success on that desktop.
Cases: category, R (ordinary) or N (near neighbour), app, request, expected route.
Output: verdict, number, case, old first step and end, new first step and end.
Exit 1 for a regression, 2 for missing replay evidence.
"""
import argparse
import datetime
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import threading

LAB = Path(__file__).resolve().parent
PROGRAMS = {
    'Godot': 'godot.exe', 'Unity': 'unity.exe', 'Unreal Editor': 'unrealeditor.exe',
    'Roblox Studio': 'robloxstudiobeta.exe', 'VS Code': 'code.exe', 'Terminal': 'windowsterminal.exe',
    'OBS': 'obs64.exe', 'Word': 'winword.exe', 'PowerPoint': 'powerpnt.exe', 'Teams': 'ms-teams.exe',
    'Acrobat': 'acrobat.exe', 'Outlook': 'outlook.exe',
}
URLS = {
    'Gmail': 'mail.google.com/mail/u/0/#inbox', 'GitHub': 'github.com/example/game/issues',
    'Sheets': 'docs.google.com/spreadsheets/d/demo/edit', 'Docs': 'docs.google.com/document/d/demo/edit',
    'Calendar': 'calendar.google.com/calendar/u/0/r', 'Chrome': 'example.org/results',
    'YouTube': 'www.youtube.com/watch?v=example',
}
TITLES = {'Godot': 'Level.tscn - Garden - Godot Engine', 'VS Code': 'game.py - Garden - Visual Studio Code',
          'Roblox Studio': 'Garden - Roblox Studio', 'Excel': 'Sales.xlsx - Excel', 'Word': 'Plan.docx - Word',
          'Outlook': 'Inbox - Outlook', 'Explorer': 'Downloads - File Explorer', 'Discord': '#general | Discord'}


class Dispatch(BaseException):
    """Stop at the selected operation, even inside a product error handler."""


def route(owner, step):
    raise Dispatch(owner, step)


def godot(editor, act, *args, **data):
    """Read side of lab/engine_test's scene protocol. Any attempt at a write is an error."""
    if act == 'look':
        return dict(scene='res://Level.tscn', root='Level', project='Garden', main='res://Level.tscn',
                    chosen=['Player'], playing='', script='res://Player.gd', version=dict(major=4, minor=8),
                    actions={'jump': ['Space - Physical']}, layers={'2d': {'1': 'world'}, '3d': {}},
                    nodes=[dict(path='.', kind='Node2D'), dict(path='Player', kind='CharacterBody2D', script='res://Player.gd'),
                           dict(path='Player/Sprite2D', kind='Sprite2D'), dict(path='Coin', kind='Area2D')])
    if act == 'kinds':
        return dict(kinds='Node Node2D Sprite2D CharacterBody2D CollisionShape2D Area2D Camera2D Timer Label Button'.split(), own={})
    if act == 'properties':
        def props(path):
            fields = [('position', [100, 280], 5), ('scale', [1, 1], 5), ('visible', True, 1)]
            if path == 'Player':
                fields.extend([('speed', 250, 3), ('jump_velocity', -400, 3)])
            return [dict(name=name, now=value, type=kind, hint=0, about='', own=name in ('speed', 'jump_velocity'))
                    for name, value, kind in fields]
        return dict(of={p: props(p) for p in data['nodes']})
    raise AssertionError(f'unexpected Godot operation: {act}')


def probe(helper):
    import route_edits
    import windows                         # lab/elsewhere's Windows, not the user's
    windows.KNOWN['kernel32']['GetUserDefaultUILanguage'] = lambda: 0x409
    sys.path.insert(0, str(Path.cwd() / 'lab'))
    import handsfree_guide_test as rig
    import door, gaming, host, native, parts, pilot, retouch, system, when, win32file, words
    # A reminder in two weeks must not move when the second build crosses a minute.
    asked = when.asked
    fixed = datetime.datetime(2026, 12, 30, 12).timestamp()
    when.asked = lambda said, now=fixed: asked(said, now)
    win32file.FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
    win32file.FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
    system.places = lambda: {name: [Path.home() / name] for name in
                             ('downloads', 'documents', 'desktop', 'pictures', 'videos', 'music', 'screenshots')}

    def prohibit(event, args):
        if event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'socket.connect', 'socket.bind'):
            raise RuntimeError(f'unexpected {event} while routing')

    sys.addaudithook(prohibit)
    # As in ownlanguage_test: load stock parts but never start background jobs.
    real = threading.Thread.start
    threading.Thread.start = lambda t: real(t) if isinstance(t, door.Hand) else None
    session = rig.Session()
    session.pending = session.by_phone = None
    h, desk = session.host, session.desktop
    setup = parts.read('none')
    setup['addons']['use'] = list(host.ADDONS)
    h.fill(h.addons, host.ADDONS, setup)
    if h.failed:
        raise RuntimeError(h.failed)
    native.kind = lambda hwnd: 'CASCADIA_HOSTING_WINDOW_CLASS' if desk.now.app == 'windowsterminal.exe' else ''
    gaming.closed = lambda *a: None
    desk.has = lambda name: name.casefold() in installed
    desk.running = lambda name: None
    desk.windows = lambda **kw: []               # no other apps open
    if meetings := h.addons.get('meetings'):
        meetings.busy = lambda: None
        meetings.windows = desk.windows
    if obs := h.addons.get('obs'):
        obs.there = lambda: desk.now.app == 'obs64.exe'
        obs.reach = lambda: None                 # no live OBS connection
    installed = {x.casefold() for x in (*PROGRAMS, 'Chrome', 'Discord', 'Calculator', 'Notepad', 'Excel', 'Spotify', 'Slack')}
    if 'playtest' in h.addons:
        import playtest
        playtest.of_program = lambda pid: None
    if 'engine' in h.addons:
        import engine
        engine.project = lambda pid: project
        engine.editors = lambda *a: [engine.Editor(*project, 1)] if project else []
        engine.Editor.ready = lambda e: helper and e.engine == 'godot'
        engine.Editor.ask = godot

    class Text(rig.Box):
        def read(self, *args, **kwargs):
            if desk.now.app not in ('code.exe', 'notepad.exe', 'winword.exe', 'outlook.exe'):
                raise retouch.dictate.NoPlace('no focused text box')
            return super().read(*args, **kwargs)

    retouch.Place = Text
    problems = []
    door.stumbled = lambda host, name, what, error: problems.append((name, what, repr(error)))

    def window(program):
        site = URLS.get(program)
        web = site or program in ('VS Code', 'Discord', 'Slack', 'Teams', 'Codex', 'Tern', 'Spotify')
        w = rig.Page() if web else rig.App()
        w.title = TITLES.get(program, program)
        w.app = 'chrome.exe' if site else PROGRAMS.get(program, program.lower() + '.exe')
        w.url = 'https://' + site if site else ''
        w.at, w.hwnd, w.snapshot = dict(window_id=1, pid=1), 1, False
        w.tabs = [dict(id=90, label=w.title, selected=True, role='TabItem')] if site else []
        w.text = Text.text if program in ('Word', 'Notepad') else w.title
        w.body = [rig.row(1, 'Edit', 'Search'), rig.row(2, 'Button', 'File'), rig.row(3, 'Edit', 'Editor', w.text)]
        w.rows = {r['id']: r for r in w.body}
        w.find = lambda *a: None
        return w

    def observe(kind, **fields):
        if kind == 'fault':
            problems.append(('pilot', kind, repr(fields['error'])))

    def one(program, said):
        nonlocal project
        desk.now = w = window(program)
        game = {'Godot': 'godot', 'Unity': 'unity', 'Unreal Editor': 'unreal'}.get(program)
        project = (game, '/Garden', w.app) if game else None
        me = session.terppilot = pilot.TerpPilot(None, None, session.approve, observe)
        me.host = h
        if words.is_stop(said) or words.stops_all(said):
            route('voice', 'stop')
        if words.is_goodbye(said):
            route('voice', 'bye')
        mode = words.turns_to(said)
        if mode in ('hold', 'hush', 'dictate'):
            route('voice', mode)

        def serve(step, page):
            owner = h.owner(step['do'])
            route(type(owner).__module__ if owner else 'quick', step)

        def stop():
            # All simple reflexes converge here before touching the window,
            # including direct web clicks which don't go through act().
            frame = sys._getframe(1)
            if frame.f_code is pilot.TerpPilot.reflex.__code__:
                if hit := frame.f_locals.get('hit'):
                    route('reflex', dict(do=hit.kind, value=hit.value))
                if action := frame.f_locals.get('action'):
                    route('deskwork', action)

        me.serve = serve
        # Sound and playback do not stop auto-scroll, so use their service boundary.
        me.services['pc'] = lambda step, page: route('reflex', step)
        me.act = lambda step, *a, **kw: route('reflex', step)
        me.later = lambda hit, *a: route('reflex', dict(do=hit.kind, value=hit.value))
        me.roll.stop = stop
        me.close_opened = lambda *a: route('quick', 'close opened app')
        me.separate_project = lambda *a: route('brain', 'plan')
        result = me.run(said, w, pilot.LOCAL_TURNS, desk)
        route('quick', {k: result[k] for k in ('status', 'say')})

    project = None
    rows, failures, missing = [], [], {}
    answers = json.loads((LAB / 'route_answers.json').read_text(encoding='utf8'))
    for line in sys.stdin:
        program, said = json.loads(line)
        try:
            one(program, said)
        except Dispatch as picked:
            end = route_edits.replay(picked.args, said, answers, missing)
            rows.append((picked.args, end))
        for problem in problems:
            failures.append((program, said, problem))
        problems.clear()
    if failures:
        raise RuntimeError(failures[:20])
    print(json.dumps((rows, missing), sort_keys=True, default=str))


def snapshot(build, folder):
    root = Path(build).resolve()
    if root.is_dir():
        return root
    rev = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options', build + '^{commit}'], text=True).strip()
    paths = ['src', 'addons/build', 'addons/trace', 'addons/codefind', 'lab/handsfree_guide_test.py',
             'lab/here.py', 'lab/testpc.py', 'VERSION']
    tracked = subprocess.check_output(['git', 'ls-tree', '--name-only', rev, '--', *paths], text=True)
    with tempfile.TemporaryFile() as file:
        subprocess.run(['git', 'archive', rev, *tracked.splitlines()], stdout=file, check=True)
        file.seek(0)
        with tarfile.open(fileobj=file) as tree:
            tree.extractall(folder, filter='data')
    return folder


def run(build, requests, helper=False):
    with tempfile.TemporaryDirectory() as temp:
        own = Path(temp)
        root = snapshot(build, own)
        env = dict(PATH=os.defpath, HOME=temp, TMPDIR=temp, TERPPILOT_DATA=str(own / 'data'),
                   TERPPILOT_SETUP=str(own / 'none.toml'), ELSEWHERE_HOME=temp, PYTHONUTF8='1',
                   PYTHONPATH=str(LAB / 'elsewhere'), OPENBLAS_NUM_THREADS='1', PYTHONHASHSEED='0')
        out = subprocess.check_output([sys.executable, '-B', __file__, '--probe', str(int(helper))], cwd=root, env=env,
                                      input=requests, text=True, timeout=270)
        return json.loads(out)


def signature(first):
    owner, step = first
    if owner == 'brain':
        return owner
    if not isinstance(step, dict):
        return f'{owner}:{step}'
    field = step.get('of') if owner == 'engine' and step.get('act') == 'set' else step.get('how')
    parts = (owner, step.get('do'), step.get('act'), step.get('operation', {}).get('op'), field)
    return ':'.join(str(x) for x in parts if x)


def verdict(case, before, after):
    first, end = after
    if end == 'unverified':
        return 'UNVERIFIED'
    if end == 'handed back untouched':
        return 'ONE QUESTION LOST'
    if end in ('refused', 'false done') or isinstance(first[1], dict) and first[1].get('status') == 'fail':
        return 'GAVE UP'
    expected = case[-1].split('|')
    if first[0] == 'brain':
        return 'SAME' if signature(before[0]) in expected else 'BETTER'
    if end == 'asked':
        return 'ASKED'
    if signature(first) not in expected:
        return 'WRONG'
    return 'SAME' if signature(before[0]) in expected and not before[1] else 'BETTER'


ORDER = ('GAVE UP', 'WRONG', 'UNVERIFIED', 'ONE QUESTION LOST', 'ASKED', 'SAME', 'BETTER')


def report(cases, before, after, save):
    changes = []
    lost = 0
    for i, (case, a, b) in enumerate(zip(cases, before, after, strict=True), 1):
        lost += b[1] == 'handed back untouched'
        if a == b and not save:
            continue
        label = 'UNCHANGED' if a == b else verdict(case, a, b)
        row = (label, i, *case, json.dumps(a[0], ensure_ascii=False), a[1] or '-',
               json.dumps(b[0], ensure_ascii=False), b[1] or '-')
        if save:
            print(*row, sep='\t', file=save)
        if a != b:
            changes.append((ORDER.index(label), row))
    for _, row in sorted(changes):
        print(*row, sep='\t')
    wrong = sum(rank < 2 for rank, _ in changes)
    print(f'{len(cases)} requests; {len(changes)} changed; WRONG {wrong}; '
          f'one question lost {lost}/{len(cases)}', file=sys.stderr)
    return int(bool(wrong or lost * 100 > len(cases)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base')
    parser.add_argument('new')
    parser.add_argument('--cases', type=Path, default=LAB / 'routes.tsv')
    parser.add_argument('--godot-helper', action='store_true', help='supply a live, read-only synthetic Godot scene')
    parser.add_argument('--save', type=Path, help='also write all routes, including unchanged ones, as TSV')
    parser.add_argument('--prompts', type=Path, help='save missing synthetic prompts for offline test-brain replay')
    args = parser.parse_args()
    cases = [line.split('\t') for line in args.cases.read_text('utf8').splitlines()]
    if not cases or any(len(case) != 5 or not case[-1] for case in cases):
        parser.error('expected five tab-separated fields per request, including the judged route')
    requests = ''.join(json.dumps([program, said]) + '\n' for _, _, program, said, _ in cases)
    with ThreadPoolExecutor(2) as pool:
        (before, old), (after, new) = pool.map(lambda build: run(build, requests, args.godot_helper), [args.base, args.new])
    if args.save:
        with args.save.open('w', encoding='utf8') as file:
            result = report(cases, before, after, file)
    else:
        result = report(cases, before, after, None)
    missing = old | new
    if args.prompts:
        args.prompts.write_text(json.dumps(missing, ensure_ascii=False, indent=2), encoding='utf8')
    if missing:
        print(f'{len(missing)} test-brain answers missing; use --prompts to export requests', file=sys.stderr)
    raise SystemExit(1 if result else 2 if missing else 0)


if __name__ == '__main__':
    if sys.platform != 'linux':
        sys.exit('Use an isolated Linux lab container.')
    if sys.argv[1:2] == ['--probe']:
        # The parts' suppressed worker threads cannot be joined at shutdown.
        try:
            probe(sys.argv[2] == '1')
        except Exception:
            import traceback
            traceback.print_exc()
            os._exit(1)
        sys.stdout.flush()
        os._exit(0)
    else:
        main()
