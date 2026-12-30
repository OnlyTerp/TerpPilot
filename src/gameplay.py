"""Voice entry and consent for testing a saved local game. No planner-selected project, recording or controls."""
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
import json
import re
import shutil
import time
import uuid

import gamecheck
import gameview
import native
import pc
import privacy
from gamecheck import Unsafe


@dataclass(frozen=True)
class Trial:
    root: Path
    kind: str
    at: float
    folder: Path
    report: dict
    image: bytes | None

def last_input():
    last = (wintypes.DWORD * 2)(8)
    if not native.u.GetLastInputInfo(last):
        raise Unsafe('I cannot tell when you take over.')
    return last[1]


def guard(loop, window):
    host = loop.host
    stamp, end = last_input(), time.monotonic() + 180

    def check():
        if (loop.interrupted.is_set() or loop.off.is_set() or host.terppilot.halted or time.monotonic() >= end
                or last_input() != stamp or native.locked() is not False or privacy.names.shut(window.at['window_id'])):
            raise Unsafe('I stopped the playtest.')
    return check


def approve(host, root, kind=None):
    detail = ('This enters Play mode twice and saves local pictures of the Unity editor on errors.' if kind == 'unity'
              else 'This runs its saved code, tries movement, menus and the pretend shop, and keeps local pictures and inputs.')
    if host.approve(f'Play and replay your own offline game in {root}',
                    'Only say yes for a trusted single-player development project. ' + detail) is not True:
        raise pc.Declined('I did not start the playtest.')


def current(loop, window):
    from playtest import away, lent
    host = loop.host
    front = host.desktop.current()
    if (not front or any(front.at[k] != window.at[k] for k in ('pid', 'window_id'))
            or privacy.names.shut(window.at['window_id']) or native.locked() is not False):
        raise Unsafe('Bring the same non-private game editor to the front.')
    editor = host.addons.get('engine')
    e = editor and editor.at(front)
    if e and e.pid == front.at['pid'] and e.engine in ('godot', 'unity'):
        root, kind, exe = e.folder, e.engine, e.exe
    else:
        loop.seen.clear()
        place = loop.front(front)
        if not place or place.kind != 'code':
            raise Unsafe('Open the saved project in Godot, Unity or your browser game’s code editor.')
        root, kind, exe = Path(place.folder), 'web', None
    if not lent('build', 'project').local(str(root)) or away(root) or root.resolve() != root or root == Path.home() or root.parent == root:
        raise Unsafe('Use a local development folder, not a link, drive or installed game.')
    return root, kind, exe


def studio(loop, window):
    import studiobuild
    host = loop.host
    owner = host.addons.get('roblox')
    server = getattr(host.addons.get('servers'), 'all', {}).get('roblox')
    if not owner or not server or not owner.built or owner.built.plan.kind != 'obby':
        raise Unsafe('In Studio I can test a local obby I built here, through the connected Studio server.')
    conn = owner.connect(server, window, owner.front(window))
    if not conn or owner.built.studio != conn.id:
        raise Unsafe('Open the same local course in Studio.')
    owner.confirm_target(window, conn, f'Play your local solo obby in {conn.title} twice, with timed keys')
    check = guard(loop, window)
    start = time.monotonic()
    results, jumps = [], []
    for _ in range(2):
        check()
        results.append(studiobuild.play(owner, window, conn, owner.built, playing=check, jumps=jumps))
    check()
    return f'Two tries, {time.monotonic() - start:.1f} seconds. ' + (results[0] if results[0] == results[1] else 'The results differed; I cannot confirm a fault.')


def unity(loop, window, root, check, files, folder, tape):
    """Use only commands actually offered by the Unity bridge. It has no game-controller input."""
    import editorlink
    from playtest import Place, clean
    engine = loop.host.addons['engine']
    e = engine.at(window)
    if not e or e.pid != window.at['pid'] or e.folder != root or not editorlink.session(e):
        raise Unsafe('Install the Unity editor helper and let the project compile first.')
    engine.halt = False

    def ask(op):
        check()
        return editorlink.ask(engine, e, dict(op=op))

    def mode(op, expected):
        ask(op)
        end = time.monotonic() + 15
        while time.monotonic() < end:
            if ask('status') == expected:
                return
            time.sleep(.1)
        raise Unsafe('I could not verify Play mode in Unity. Check it in the editor.')

    if ask('status') != 'Stopped.':
        raise Unsafe('Stop the other Unity test before asking me to play.')
    errors = []
    start = time.monotonic()
    tape = tape or [dict(action='start', frames=300, keys=[])]
    place = Place(str(e.folder), 'app', window.at['window_id'], e.pid)
    for name in ('first', 'repeat'):
        dest = folder / name
        dest.mkdir(parents=True)
        old = ask('errors')
        mode('play', 'Playing.')
        try:
            end = time.monotonic() + tape[0]['frames'] / 60
            while time.monotonic() < end:
                check()
                time.sleep(.02)
            error = ask('errors')
            check()
            if error not in ('none', old) and loop.picture(place, dest / 'error.png'):
                errors.append(clean(error))
        finally:
            mode('stop', 'Stopped.')
    findings = {}
    if len(errors) == 2 and errors[0] == errors[1]:
        text = errors[0]
        line = 'not located'
        if match := re.match(r'(.+\.cs), line (\d+):', text):
            paths = [p for p in files if Path(p).name == match[1]]
            if len(paths) == 1:
                line = f'{paths[0]}:{match[2]}'
        findings['error'] = dict(observed='Both starts printed ' + text, error=text, likely=line, picture='error.png', through=1)
    else:
        for path in folder.glob('*/error.png'):
            path.unlink()
    report = dict(events=tape, findings=findings, target=None, project=gamecheck.fingerprint(files), wall=time.monotonic() - start)
    (folder / 'report.json').write_text(json.dumps(report, indent=2), 'utf-8')
    return report


def script_fix(loop, window, previous, exe):
    """Give a single saved parse diagnostic to BugMate. A playtest is not permission to edit."""
    import bugcause
    import bugmate
    import bugrun
    actor = loop.host.terppilot
    root, report = previous.root, previous.report
    fault = bugcause.diagnose(report['findings']['error']['error'])
    if not fault or fault.kind != 'Parse Error' or bugmate.loaded_by_agent(actor, root):
        return None
    seen = bugmate.Seen(fault, root, (window.at['window_id'], window.at['pid']),
                        ('godot', '--headless', '--check-only', '--script', fault.file), executable=str(exe))
    source = bugmate.Source.load(seen)
    if not source:
        return None
    change = bugcause.suggest(source.text.removeprefix('\ufeff'), fault, '.gd')
    if not change:
        return None
    try:
        run = bugrun.replay(seen, source)
    except RuntimeError:
        # A portable editor need not have the same executable on PATH.
        return None
    if not run:
        return None

    def front():
        actor.check()
        if (loop.interrupted.is_set() or loop.off.is_set() or actor.said_more() or loop.trial is not previous
                or current(loop, window) != (root, 'godot', exe) or not run.current() or bugmate.loaded_by_agent(actor, root)):
            raise Unsafe(bugmate.CHANGED)
        actor.person_working(window)

    def unchanged():
        front()
        if report['project'] != gamecheck.fingerprint(gamecheck.project(root, 'godot')):
            raise Unsafe(bugmate.CHANGED)
        front()

    after = None
    try:
        unchanged()
        if actor.approve('Reproduce the playtest error with a script check?', run.card) is not True:
            raise pc.Declined('I did not run or change anything.')
        unchanged()
        if not run.reproduces(source, front):
            raise Unsafe('I could not reproduce the same script error, so I changed nothing.')
        unchanged()
        if actor.approve(change.describe() + f' on line {fault.line}?', str(source.path)) is not True:
            raise pc.Declined('I reproduced the error and left the script alone.')
        after = bugmate.edited(actor, seen, source, change, unchanged)
        if actor.approve('Check the changed script with Godot?', run.card) is not True:
            return 'I changed one place but did not check it. Say undo that to put it back.'
        front()
        if not run.proves(after, front):
            return 'The script check did not prove the fix. Say undo that to put it back.'
        front()
        return f'Godot now accepts {source.path.name}. I did not retest gameplay. Say undo that to put it back.'
    except (bugmate.Uncertain, Unsafe, OSError, ValueError, RuntimeError, pc.Trouble) as why:
        if after:
            return 'I changed one place but could not verify it. Say undo that to put it back.'
        if isinstance(why, (Unsafe, pc.Trouble)):
            raise
        raise Unsafe('I could not verify the script or the diagnostic.') from why


def serve(loop, step, window):
    from playtest import clean, plain, Place, browser_exe
    host = loop.host
    words = plain(getattr(host, 'order', ''))
    act = gamecheck.request(words)
    if (not act or act != step.get('act') or not window or getattr(host, 'by_phone', False)
            or getattr(getattr(host, 'terppilot', None), 'guest', None)):
        raise pc.Trouble('Ask directly with your own game in its editor.')
    if loop.job and loop.job.state == 'working':
        raise pc.Trouble('Wait for the current fix to finish first.')
    loop.interrupted.clear()
    try:
        if getattr(window, 'app', '').lower() in ('robloxstudiobeta.exe', 'robloxstudio.exe'):
            if act != 'play':
                raise Unsafe('In Studio, ask me to test the local obby again.')
            return studio(loop, window)
        root, kind, exe = current(loop, window)
        previous = loop.trial
        if act != 'play' and (not previous or root != previous.root or kind != previous.kind or time.time() - previous.at > 1800):
            raise Unsafe('Ask for a playtest of this project first.')
        if act == 'report':
            loop.show(str(previous.folder))
            return 'I opened the playtest folder, with the recording and any pictures.'
        if act == 'repair':
            report = previous.report
            if not report['findings'] or report['project'] != gamecheck.fingerprint(gamecheck.project(root, kind)):
                raise Unsafe('I need a repeatable fault on the current project first.')
            if kind == 'godot' and set(report['findings']) == {'error'}:
                if result := script_fix(loop, window, previous, exe):
                    return result
            facts, files = [], []
            for hit in report['findings'].values():
                files.append(hit['likely'].rsplit(':', 1)[0])
                facts.append(f"Seen twice: {hit['observed']} Likely: {hit['likely']}. Error: {hit['error']}")
            facts.append('Enter Play mode, wait five seconds, then stop.' if kind == 'unity'
                         else 'Replay from launch (60 ticks/sec): ' + describe(report['events']))
            return loop.mend({}, window, Place(str(root)), facts, files, 'Fix only the repeated playtest findings below.',
                             play_picture=previous.image)
        approve(host, root, kind)
        check = guard(loop, window)
        if current(loop, window) != (root, kind, exe):
            raise Unsafe('The open game changed. I did not start it.')
        check()
        files = gamecheck.project(root, kind, check)
        check()
        if kind == 'web':
            exe = browser_exe()
            if not exe:
                raise Unsafe('I need Edge or Chrome for an offline browser playtest.')
        adapter = gameview.godot if kind == 'godot' else gameview.browser
        target = None
        if match := re.search(r'level (\d+|one|two|three)$', words):
            target = int({'one': '1', 'two': '2', 'three': '3'}.get(match[1], match[1]))
        tape = compare = None
        if act == 'replay':
            if words == 'compare with the last playtest' and kind != 'unity':
                compare = previous.report
            elif gamecheck.fingerprint(files) != previous.report['project']:
                raise Unsafe('The saved game changed. Ask for a new playtest.')
            target, tape = previous.report['target'], previous.report['events']
        folder = loop.home / ('trial-' + uuid.uuid4().hex)
        loop.tidy()
        loop.trial = None
        try:
            if kind == 'unity':
                report = unity(loop, window, root, check, files, folder, tape)
            else:
                report = gamecheck.run(lambda: adapter(files, exe, check, clean), files, folder, check, target, tape, compare)
            check()
            hit = next(iter(report['findings'].values()), None)
            # Use only our own snapshot, not a file replaced after we told him the result.
            image = (folder / 'first' / hit['picture']).read_bytes() if hit else None
            loop.trial = Trial(root, kind, time.time(), folder, report, image)
        finally:
            if loop.trial is None:
                shutil.rmtree(folder, ignore_errors=True)
        loop.touch(Place(str(root)))
        if kind == 'unity':
            error = report['findings'].get('error')
            result = error['observed'] + '. Say “fix what you found” to review a fix.' if error else 'I could not confirm any new error.'
            return f"Two Unity starts in {report['wall']:.1f} seconds. The helper cannot send game controls. {result}"
        return gamecheck.summary(report)
    except Unsafe as why:
        raise pc.Trouble(str(why)) from None
    except (OSError, ValueError) as why:
        raise pc.Trouble('I could not test the saved copy. Check the game files in the editor.') from why


def describe(events):
    parts = []
    for step in events:
        pointer = 'click ' + str(step['click']) if 'click' in step else 'aim ' + str(step['pointer']) if 'pointer' in step else ''
        action = '+'.join(step['keys'] + ([pointer] if pointer else [])) or 'idle'
        if parts and parts[-1][0] == action:
            parts[-1][1] += step['frames']
        else:
            parts.append([action, step['frames']])
    return ', '.join(f'{action} for {ticks}' for action, ticks in parts)
