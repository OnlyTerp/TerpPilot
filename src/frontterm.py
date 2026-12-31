"""Execute a termflow plan for the foreground terminal alone, without evaluating shell text."""
import hashlib
import json
import subprocess
import stat
from outcome import Outcome
from pathlib import Path
import re
import tempfile
import time
import winreg

import psutil

import gaming
import handover
import native
import privacy
import terminal
from terminal import EDITORS
from termflow import DANGER, addressed, contents, lent, local, plan, private, proposed


SHELLS = {'pwsh', 'powershell', 'cmd', 'bash'}
CHANGED = 'The foreground terminal or its input changed, so I stopped.'


def addressed_here(goal, origin, desktop):
    """A named CLI in front takes precedence over its namesake desktop app."""
    if not (target := addressed(goal)):
        return False
    hwnd = native.u.GetForegroundWindow()
    if not hwnd or origin and origin[0] != hwnd or gaming.closed(hwnd):
        return False
    if terminal.WINDOW.match(native.kind(hwnd)):
        term = terminal.read(hwnd)
    else:
        from pilot import Stop
        try:
            if psutil.Process(terminal.owner(hwnd)).name().casefold() not in EDITORS:
                return False
            window = desktop.known(hwnd)
            if not window or not session(window):
                return False
            term = shown(window)
        except (OSError, ValueError, psutil.Error, Stop):
            return False
    seen = term and lent('pair', 'screens').look(term.lines, native.title(hwnd), term.at, term.before)
    return bool(seen and seen.who == target[0])


def editor(window):
    if window.app.casefold() in EDITORS:
        return next((r for r in window.rows.values() if r.get('focused') and re.search(r'(?i)\b(?:terminal|command prompt|pwsh|powershell)\b', r.get('label') or '')), None)


def processes(window):
    """Use the attached console, never a shell found by title or by most recent use."""
    hwnd = window.at['window_id']
    if window.app.casefold() in EDITORS:
        window.integrated = None
        if not editor(window.read()) or lent('build', 'project').REMOTE.search(window.title):
            return []
        owner = psutil.Process(terminal.owner(hwnd))
        while (parent := owner.parent()) and parent.name().casefold() == owner.name().casefold():
            owner = parent
        shells = [p for p in owner.children(recursive=True) if terminal.plain(p.name()) in SHELLS]
        if len(shells) != 1:
            return []
        found = terminal.ask(pids=[shells[0].pid], cursor=True)['found']
        if len(found) != 1 or not found[0].get('cursor') or found[0]['mode'] & 6 == 2:
            return []
        window.integrated = found[0]
        return [psutil.Process(pid) for pid in found[0]['pids']]
    inside = terminal.inside(hwnd)
    if not inside or inside['why'] or inside['mute']:
        return []
    return [psutil.Process(pid) for pid in inside.get('pids', ())]


def session(window):
    procs = processes(window)
    if not procs or any(not (level := handover.level(p.pid)) or level >= 12288 for p in procs):
        return ()
    return tuple(sorted((p.pid, p.create_time(), terminal.plain(p.name())) for p in procs))


def shown(window):
    if window.app.casefold() in EDITORS:
        attached = getattr(window, 'integrated', None)
        return attached and terminal.Shown(*attached['cursor'])
    return terminal.read(window.at['window_id'])


def prompt(term):
    if not term or term.selected or term.lines[term.at] != term.before.rstrip():
        return ''
    return term.before


def directory(window, bound):
    shells = [(pid, name) for pid, _, name in bound if name in SHELLS]
    if len(shells) != 1 or any(name not in SHELLS | {'conhost', 'openconsole'} for _, _, name in bound):
        return None
    pid, name = shells[0]
    path = psutil.Process(pid).cwd()
    hwnd = window.at['window_id']
    if native.kind(hwnd) == terminal.MINTTY:
        if name != 'bash':
            return None
    else:
        # PowerShell changes its provider location without changing its OS cwd.
        line = prompt(shown(window))
        if name in ('pwsh', 'powershell'):
            m = re.fullmatch(r'(?:\([\w.-]+\) )?PS ([A-Za-z]:\\[^>\r\n]*)> *', line)
            if not m:
                return None
            path = m[1]
        elif name == 'cmd' and line.rstrip().casefold() != path.casefold() + '>':
            return None
        elif name == 'bash' and not line.rstrip().endswith('$'):
            return None
    if not re.fullmatch(r'[a-zA-Z]:\\[^:<>|]*', path) or '..' in Path(path).parts:
        return None
    folder = Path(path)
    if all(local(p) for p in (*reversed(folder.parents), folder)) and folder.is_dir():
        return folder


def git(folder, args):
    look = lent('repo', 'look')
    repo = next((p for p in (folder, *folder.parents) if (p / '.git').exists()), None)
    if not repo:
        raise RuntimeError('There is no Git repository here.')
    with tempfile.TemporaryDirectory() as scratch:
        g = look.Git(scratch)
        exe = look.find()
        if not exe or Path(exe).resolve().is_relative_to(repo):
            raise RuntimeError('I could not find Git outside the project.')
        g.ready()
        look.guard(str(repo), g.halt)
        off, _ = g.settings(str(repo))
        verb, *flags = args
        if verb in ('log', 'diff', 'show'):
            flags.extend(['--no-ext-diff', '--no-textconv', '--ignore-submodules=all'])
        if verb == 'log' and not any(re.match(r'-(?:n|\d|-max-count)', x) for x in flags):
            flags.append('-10')
        if verb == 'status':
            flags.append('--ignore-submodules=all')
        off['format.pretty'] = 'medium'
        # A revision must never be interpreted as a filename. A shallow or new
        # checkout can legitimately have fewer ancestors than he asked for.
        if verb in ('log', 'diff', 'show'):
            flags.append('--')
        try:
            result, _ = g.ask(str(repo), [verb, *flags], off)
        except look.Cannot:
            ancestor = next((x for x in flags if x.startswith('HEAD~')), None)
            if not ancestor:
                raise
            depth = int(ancestor[5:])
            count, _ = g.ask(str(repo), ['rev-list', '--first-parent', '--count', f'--max-count={depth + 1}', 'HEAD', '--'], off)
            if int(count) <= depth:
                return f'There is no commit at {ancestor} in this checkout.'
            raise
        return result or {'diff':'No differences.', 'branch':'No branches yet.'}.get(verb, 'Git returned no lines.')


def look(folder, args):
    """The rows of a git command that termread.py knows to only look. The same Git as above: no pager, hook, helper or network."""
    if args == ['--version']:
        return inspect(folder, ('version', 'git')).splitlines()
    repo = next((p for p in (folder, *folder.parents) if (p / '.git').exists()), None)
    if not repo:
        raise RuntimeError('There is no Git repository here.')
    look_ = lent('repo', 'look')
    with tempfile.TemporaryDirectory() as scratch:
        g = look_.Git(scratch)
        exe = look_.find()
        if not exe or Path(exe).resolve().is_relative_to(repo):
            raise RuntimeError('I could not find Git outside the project.')
        g.ready()
        look_.guard(str(repo), g.halt)
        off, _ = g.settings(str(repo))
        if args[0] == 'config':
            off = {}
        if '--' in args:                        # Git is asked from the top of the project, and he may stand below it
            at = args.index('--') + 1
            args = [*args[:at], *((folder / x).relative_to(repo).as_posix() for x in args[at:])]
        try:
            text, _ = g.ask(str(repo), args, off)
        except look_.Cannot:
            if args[0] == 'grep':
                g.ask(str(repo), ['rev-parse', 'HEAD'], off)            # Git itself works here, so it ended with 1 because no line has that in it
                return ['No line has that in it.']
            if args[0] != 'config':
                raise
            return [f'{args[-1]} is not set.']
    return text.splitlines() or [{'diff': 'No differences.', 'stash': 'Nothing is stashed.', 'status': 'Nothing is changed.', 'tag': 'There are no tags.',
                                  'remote': 'There is no remote.', 'grep': 'No line has that in it.'}.get(args[0], 'Git returned no lines.')]


ONLY_TYPED = re.compile(r"(?i)\b(?:don'?t|do not|without) (?:run|press|enter|execut|send|hit)|\b(?:just|only) (?:type|write|put)\b|^(?:please )?(?:type|write|put)\b(?!.*\b(?:enter|return|run|execute|send|go|show|see|tell|read)\b)")


def stands(window, wait=1.2):
    """(the shell in front, the folder of its empty prompt), or nothing. A shell that has only just come up, or whose last command is still going away, is looked at again for a moment."""
    until = time.monotonic() + wait
    while True:
        try:
            bound = session(window) or twins(window)
            if bound and (folder := directory(window, bound)):
                return bound, folder
        except (OSError, ValueError, psutil.Error):
            pass
        if time.monotonic() > until:
            return (), None
        time.sleep(.15)


def folder_of(window):
    """The folder of the empty prompt in front, or nothing."""
    return stands(window, 0)[1]


def twins(window):
    """Two terminals can show exactly the same, as with two new ones in one folder, and then nobody can tell which console this window has. For a look that does not matter
    when each of them is one shell that waits in the folder of that prompt. Gives one of them, or nothing. Never for anything that is typed."""
    hwnd = window.at['window_id']
    if native.kind(hwnd) != 'CASCADIA_HOSTING_WINDOW_CLASS':
        return ()
    found = terminal.tab(hwnd)['found']
    if len(found) < 2 or any(x['mode'] & 6 == 2 or len(x['pids']) != 1 for x in found):
        return ()
    procs = sorted((psutil.Process(x['pids'][0]) for x in found), key=lambda p: p.pid)
    names = {terminal.plain(p.name()) for p in procs}
    if len(names) != 1 or not names <= SHELLS or any(not (level := handover.level(p.pid)) or level >= 12288 for p in procs):
        return ()
    return (procs[0].pid, procs[0].create_time(), names.pop()),


SHELL_VERSION = re.compile(r"(?i)\(?\s*(?:\$PSVersionTable(?:\.PSVersion(?:\.ToString\(\))?)?|\$host\.version(?:\.ToString\(\))?|\(?get-host\)?(?:\.version| \| select(?:-object)? version))\s*\)?")


def shell_version(line, bound):
    """Windows PowerShell writes down its own version. The other one is asked like git and node are."""
    shell = next((name for _, _, name in bound if name in SHELLS), '')
    if shell != 'powershell' or not SHELL_VERSION.fullmatch(line.strip()):
        return None
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\PowerShell\3\PowerShellEngine') as at:
        version = winreg.QueryValueEx(at, 'PowerShellVersion')[0]
    return [(line, lambda: [f'Windows PowerShell {version}'])]


def reads(pilot, window, line):
    """What a line that a brain wants to type would show, when all of it only looks: [(command, text)], or nothing, and then the terminal's own question stands.
    It is worked out beside the terminal, for the folder its empty prompt stands in, so nothing is typed, run or left behind there."""
    import termread
    hwnd = window.at['window_id']
    if hwnd != native.u.GetForegroundWindow() or gaming.closed(hwnd) or window.app.casefold() in EDITORS and not editor(window.read()):
        return None
    try:
        bound, folder = stands(window)
        got = (shell_version(line, bound) or termread.plan(line, folder)) if folder else None
        if not got:
            return None
        said = termread.say(got)
        pilot.check()
        if native.u.GetForegroundWindow() != hwnd or (session(window) or twins(window)) != bound or directory(window, bound) != folder:
            return None
        return None if any(private(re.sub(r'(?<=\w)\.git(?!\S)', '', text)) for _, text in said) else said          # shop.git at the end of an address is no folder of Git's own
    except (OSError, ValueError, psutil.Error, RuntimeError):
        return None                             # it could not be worked out, so he is asked and the terminal does it


def program(name, folder):
    argv = lent('build', 'project').program(name, str(folder))
    if (not argv[0].lower().endswith('.exe') or any(Path(x).resolve().is_relative_to(folder) for x in argv)
            or any('corepack' in Path(x).parts for x in argv[1:])):
        raise RuntimeError(f'I cannot resolve {name} to an installed program outside that folder.')
    return argv


def inspect(folder, args):
    verb, *rest = args
    if verb == 'pwd':
        return str(folder)
    if verb == 'file':
        return contents(rest[0])
    if verb == 'list':
        path, *flags = rest
        hidden = any('a' in x or x == '-Force' for x in flags if x.startswith(('-', '/')))
        long = any('l' in x for x in flags if x.startswith('-'))
        names = []
        for p in path.iterdir():
            if not hidden and (p.name.startswith('.') or p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN):
                continue
            if long:
                info = p.lstat()
                size = 'dir' if stat.S_ISDIR(info.st_mode) else f'{info.st_size} B'
                names.append(f'{p.name}  {size}  {time.strftime("%Y-%m-%d %H:%M", time.localtime(info.st_mtime))}')
            else:
                names.append(p.name)
            if len(names) == 100:
                break
        return ('\n' if long else ', ').join(sorted(names, key=str.casefold)) or 'No files here.'
    if verb == 'where':
        return lent('build', 'project').which(rest[0], str(folder)) or f'I could not find {rest[0]} on the path.'
    if verb == 'git':
        return git(folder, rest)
    # No startup files, aliases, interactive shells or scripts selected by a package.
    if verb == 'npm' and not lent('build', 'project').which('npm', str(folder)):
        return 'npm is not installed, or Windows does not find it.'
    if verb == 'npm':
        argv = program('npm', folder) + [*rest, '--ignore-scripts', '--offline', '--no-audit', '--no-fund']
        cwd = folder
    else:
        if not lent('build', 'project').which(rest[0], str(folder)):
            return f'{rest[0]} is not installed, or Windows does not find it.'
        argv = program(rest[0], folder) + (['version'] if rest[0] == 'go' else ['--version'])
        cwd = Path(argv[0]).parent
    work = lent('build', 'runner').Work(argv, str(cwd), 'read', 12, lambda job: None)
    work.known.set()
    if not work.over.wait(14) or work.how != 'ended' or work.code:
        raise RuntimeError('I could not verify that answer.')
    return work.text()


def report(text):
    if not text or private(text):
        raise RuntimeError('That output was empty or may include private information, so I did not read it out.')
    return text.strip()[:1600] + (' …' if len(text) > 1600 else '')


DAY = 24 * 60 * 60


def recent(folder, manifest):
    """Use creation time, not the modification date preserved by an archive or the last edit.
    Windows doesn't label every extraction. Treat an indistinguishable new folder as new too.
    """
    def identity(path):
        info = path.lstat()
        return info.st_dev, info.st_ino, getattr(info, 'st_birthtime_ns', info.st_ctime_ns)

    repo = next((p / '.git' for p in (folder, *folder.parents) if (p / '.git').exists()), None)
    root = identity(folder)
    git = identity(repo) if repo else ()
    born = max(root[-1], git[-1] if git else 0)
    # Unpacking into an existing directory can leave the directory's own age unchanged.
    created = identity(manifest)[-1]
    if manifest.stat().st_mtime_ns < created:
        born = max(born, created)
    until = born / 1e9 + DAY
    if until > time.time():
        token = hashlib.sha256(repr((str(folder).casefold(), root, git)).encode()).hexdigest()
        return token, until


def first_run(pilot, folder, action, argv, check):
    """Remember an explicit yes only for this physical folder, outside the project."""
    import pc
    manifest, *_ = action.definition[0]
    stamp = recent(folder, manifest)
    if not stamp:
        return True
    token, until = stamp
    host = pilot.host
    path = Path(host.data) / 'terminal-projects.json' if host else None
    trusted = {} if path else pilot.__dict__.setdefault('terminal_trusted', {})
    if path and path.exists():
        try:
            saved = json.loads(path.read_text('utf-8'))
        except ValueError:
            saved = {}
        if isinstance(saved, dict):
            trusted = {k:v for k,v in saved.items() if isinstance(v, (float, int)) and v > time.time()}
    if trusted.get(token, 0) > time.time():
        return True
    question = f'Run {subprocess.list2cmdline(argv)} in {folder}? This project is new here. Only run code you trust.'
    if not pilot.approve(question, []):
        return False
    check()
    _, name, *rest = action.args
    if recent(folder, manifest) != stamp or [*program(name, folder), *rest] != argv:
        raise RuntimeError(CHANGED)
    trusted[token] = until
    if path:
        pc.keep(path, json.dumps(trusted))
        check()
    return True


def run_task(pilot, key, folder, action, check, *, from_editor=False):
    kind, name, *rest = action.args
    argv = [*program(name, folder), *rest]
    jobs = pilot.__dict__.setdefault('terminal_jobs', {})
    for old in list(jobs):
        if jobs[old].over.is_set():
            del jobs[old]
    if key in jobs:
        raise RuntimeError('I already have a task running here. Say stop it first.')
    check()
    if from_editor:
        # A file is not a trusted terminal session. Ask every time and do not remember this yes.
        if pilot.approve(f'Run {subprocess.list2cmdline(argv)} in {folder}? Only run code you trust.', []) is not True:
            return None
        check()
        if [*program(name, folder), *rest] != argv:
            raise RuntimeError(CHANGED)
    elif not first_run(pilot, folder, action, argv, check):
        return None
    work = jobs[key] = lent('build', 'runner').Work(argv, str(folder), kind, 14400 if kind == 'dev' else 900, lambda job: None)
    work.known.set()
    try:
        end = time.monotonic() + (1 if kind == 'dev' else 6)
        while not work.over.wait(.1):
            pilot.check()
            if time.monotonic() >= end:
                return 'done' if kind == 'dev' else 'unproven', f'{name} {" ".join(rest)} is running in {folder}. Say stop it to end it.'
    except BaseException:
        work.stop()
        raise
    if work.how != 'ended' or work.code != 0:
        raise RuntimeError(f'The {kind} did not finish successfully. ' + report(work.text()[-500:] or 'No output.'))
    output = work.text().strip()
    return 'done', f'{kind.capitalize()} finished successfully.' + (' ' + report(output[-350:]) if output else '')


def runs_here(who, bound):
    """Is it surely this agent that runs in the terminal in front?"""
    return any(name == who or name in ('node', 'python') and any(re.search(rf'(?i)(?:^|[\\/])(?:{who}|{who}-code|{who}-cli)(?:[\\/.]|$)', x)
               for x in psutil.Process(pid).cmdline()[1:3]) for pid, _, name in bound)


def agent(pilot, window, bound, args, check):
    pair = lent('pair', 'addon')
    who, message = args
    if not runs_here(who, bound):
        raise RuntimeError('I cannot verify that agent in the foreground terminal.')
    # Reuse the agent-specific cursor, draft, permission, echo and send checks. The two
    # hand actions have separate guards and no continuation can reuse either one.
    class Front(pair.Addon):
        result = Outcome

        def read(self, x, known=None):
            check()
            term = shown(window)
            if term and not term.selected:
                seen = pair.look(term.lines, window.title, term.at, term.before, known)
                if seen and seen.who == who:
                    return window, term, seen

        def one(self, step):
            if not (got := self.read(None)):
                raise RuntimeError('I cannot verify that agent and its message box.')
            return dict(x=None, app=window.app.casefold(), window=window, title=window.title, seen=got[2], term=got[1], front=True)

        def step(self, step, target):
            expected = '' if step == dict(do='type', text=message) else message
            if expected and step != dict(do='key', keys='enter'):
                raise RuntimeError(CHANGED)

            def ready():
                f = self.one(None)
                if why := self.shut(f):
                    raise RuntimeError(why)
                if self.typed(f) != pair.squash(expected) or pair.squash(f['seen'].draft) != pair.squash(expected):
                    raise RuntimeError(CHANGED)
                if self.words(message, who, self.asked(f['seen'])) != message:
                    raise RuntimeError(CHANGED)
            pilot.act(step, target, terminal_check=ready)

    front = Front(None)
    front.host = front
    return front.tell(dict(text=message))


def change(pilot, window, folder, bound, args, check):
    name, target = args
    shell = next(n for _, _, n in bound if n in SHELLS)
    if shell == 'cmd':
        line = ' cd /d ' + name
    elif shell == 'bash':
        line = r'\builtin cd -- ' + name.replace('\\', '/')
    else:
        line = r'Microsoft.PowerShell.Management\Set-Location -LiteralPath ' + name
    before = prompt(shown(window))
    if not before:
        raise RuntimeError('I cannot verify the cursor at an empty prompt.')

    def ready():
        check()
        term = shown(window)
        at = prompt(term)
        if at != expected and not (at and term.at and term.lines[term.at - 1] + at == expected):
            raise RuntimeError(CHANGED)
    expected = before
    pilot.act(dict(do='type', text=line), window, terminal_check=ready)
    expected += line
    pilot.act(dict(do='key', keys='enter'), window, terminal_check=ready)
    check()
    if directory(window, bound) != target:
        raise RuntimeError('I could not verify the folder change.')
    return f'Now in {target}.'


def interrupt(pilot, window, key, bound, check):
    check()
    job = getattr(pilot, 'terminal_jobs', {}).get(key)
    if job and not job.over.is_set():
        if job.stop(3):
            return 'Stopped the task I started for this terminal.'
        raise RuntimeError('The task did not stop.')
    if not any(name not in SHELLS | {'conhost', 'openconsole'} for _, _, name in bound):
        raise RuntimeError('There is no running command I can identify here.')
    # Interrupt the foreground program; never taskkill a process named by a model.
    def interruptible():
        check()
        if terminal.WINDOW.match(native.kind(key[0])) or window.app.casefold() in EDITORS:
            term = shown(window)
            if not term or term.selected:
                raise RuntimeError(CHANGED)
            seen = lent('pair', 'screens').look(term.lines, window.title, term.at, term.before)
            if seen and (seen.state == 'asking' or seen.near):
                raise RuntimeError('The agent is asking you a question. Answer it yourself in its window.')
    pilot.act(dict(do='key', keys='ctrl+c'), window, terminal_check=interruptible)
    end = time.monotonic() + 2
    while time.monotonic() < end:
        pilot.check()
        if native.u.GetForegroundWindow() != key[0]:
            break
        if (now := session(window)) and set(now) < set(bound) and directory(window, now):
            return 'Stopped the foreground command. The prompt is back.'
        time.sleep(.08)
    raise RuntimeError('I sent Ctrl+C, but I could not verify that it stopped.')


def playback(pilot, window, goal, start, desktop):
    import deck
    import pc
    app = window.app.casefold()
    if app in ('robloxstudio.exe', 'robloxstudiobeta.exe'):
        return pilot.reflex(goal, start, desktop, sure=dict(do='roblox', words='stop the test'))
    if app.startswith('godot'):
        engine = getattr(pilot.host, 'addons', {}).get('engine')
        if not engine or not engine.at(window):
            raise RuntimeError('I cannot match this game to its editor.')
        return pilot.reflex(goal, start, desktop, sure=dict(do='engine', act='stop'))
    play = getattr(pilot.host, 'addons', {}).get('playtest')
    if play and play.now and play.now[1].alive and window.at.get('pid') in play.now[1].pids():
        game = play.now[1]
        game.stop()
        if not game.alive:
            return 'Stopped the game I started.'
        raise RuntimeError('The game is still running.')
    if app in ('spotify.exe', 'vlc.exe', 'wmplayer.exe', 'music.ui.exe', 'video.ui.exe', 'mediaplayer.exe'):
        try:
            result = pc.player.ask('pause:' + app[:-4])
        except pc.Trouble:
            raise RuntimeError('I could not verify a playing session for this window.') from None
        return 'This player is already paused.' if result.get('idle') else 'Paused the foreground player.'
    if (d := deck.deck(window)) and d.playing and native.u.GetForegroundWindow() == window.at['window_id'] and deck.press([d], False):
        return 'Paused the video in front.'
    raise RuntimeError('I found nothing playing in the foreground window.')


def handle(pilot, window, text, start, desktop, *, suggestion=None):
    if suggestion is not None:
        if (not re.match(r"(?ai)^(?:what|where|which|how|show|list|check|read|tell me)\b", text)
                or private(text) or DANGER.search(text) or addressed(text)):
            return None
        resolve = proposed
    else:
        resolve = plan
    stop = suggestion is None and terminal.STOP_IT.fullmatch(text)
    hwnd = window.at['window_id']
    def result(status, say):
        if isinstance(say, Outcome):
            status, say = say.end()
        return dict(status=status, say=say, calls=0, steps=pilot.steps, quick=False, repairs=0,
                    total_ms=round((time.perf_counter() - start) * 1000), proof=['seen'] if status == 'done' else [])

    def front():
        pilot.check()
        if hwnd != native.u.GetForegroundWindow() or gaming.closed(hwnd) or pilot.said_more():
            raise RuntimeError(CHANGED)
        pilot.person_working(window)
    try:
        if stop:
            task = getattr(pilot, 'terminal_jobs', {}).get((hwnd, 'editor', window.at.get('pid')))
            if task and not task.over.is_set():
                front()
                if task.stop(3):
                    return result('done', 'Stopped the task I started from this editor.')
                return result('unproven', 'I could not verify that the task stopped.')
        if window.app.casefold() in EDITORS and not editor(window.read()):
            return result('fail', 'Focus the terminal first.') if stop else None
        if hwnd != native.u.GetForegroundWindow() or gaming.closed(hwnd):
            return result('fail', 'I cannot control that window.') if stop else None
        if stop and not (editor(window) or terminal.WINDOW.match(native.kind(hwnd)) or native.kind(hwnd) == terminal.MINTTY):
            front()
            answer = playback(pilot, window, text, start, desktop)
            return answer if isinstance(answer, dict) else result('done', answer) if answer else result('fail', 'I could not stop playback.')
        if not (bound := session(window)):
            return result('fail', 'I cannot identify this foreground session.') if stop else None
        key = hwnd, bound

        def check():
            front()
            if session(window) != bound:
                raise RuntimeError(CHANGED)
            pilot.check()
        if stop:
            if terminal.WINDOW.match(native.kind(hwnd)):
                window.read()
            return result('done', interrupt(pilot, window, key, bound, check))
        folder = None if addressed(text) else directory(window, bound)
        line = text if suggestion is None else suggestion
        action = resolve(line, folder)
        if not action:
            return None
        if action.kind == 'agent' and not runs_here(action.args[0], bound):
            return None                         # started through something else, or not the one he named: nothing was typed, so the planner goes on and the card asks
        if action.kind in ('agent', 'cd'):
            if not terminal.WINDOW.match(native.kind(hwnd)) and window.app.casefold() not in EDITORS:
                return None                     # no trustworthy cursor: keep the terminal card
            window.read()
        if action.kind == 'agent':
            return result('done', agent(pilot, window, bound, action.args, check))
        if action.kind == 'cd':
            return result('done', change(pilot, window, folder, bound, action.args, check))

        def same():
            check()
            if directory(window, bound) != folder or resolve(line, folder) != action:
                raise RuntimeError(CHANGED)
            pilot.check()
        if action.kind == 'project':
            outcome = run_task(pilot, key, folder, action, same)
            return result(*outcome) if outcome else result('declined', 'I did not run the project.')
        same()
        answer = report(inspect(folder, action.args))
        pilot.check()
        return result('answer', answer)
    except RuntimeError as e:
        return result('fail', privacy.scrub(str(e))[:400])
    except (OSError, ValueError, psutil.Error):
        return result('fail', 'I could not verify this terminal or its folder.')
