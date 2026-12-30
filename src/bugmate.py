"""Local error questions and one reversible correction, never a planner tool.

A stack is evidence, not an instruction. Only a complete local request can reach
this path. Reproducing, changing one token and checking each have a separate card.
"""
import hashlib
import re
import time
from dataclasses import dataclass
from pathlib import Path

import psutil

import bugcause
import frontterm
import gaming
import native
import pc
import playtest
import privacy
import reflex
import terminal
import termflow
import undo
from playtest import lent


LEAD = r'(?:(?:hey|ok|okay|so|please|now|just|then|alright|right|well|go ahead and|can you|could you|would you|will you|help me|i need you to|i want you to) )*'
ISSUE = (r'(?:(?:this|that|the|my|our|current|last|latest|newest|same|compiler|build|terminal|console|runtime|syntax|code) )*'
         r'(?:error(?: message)?|issue|problem|bug|crash|exception|failure|stack trace|traceback|build|code)'
         r'(?: (?:i (?:just )?(?:got|saw|hit)|im (?:getting|seeing)))?')
IT = rf'(?:{ISSUE}|it|this|that|this one|that one|what went wrong)'
SUBJECT = rf'(?:{IT}|(?:the|my|this|that) (?:program|script|app|application|test|run|command|project))'
HERE = (r'(?: (?:here|there|above|exactly|for me|please|now|right now|in (?:the |my |this )?(?:terminal|console|editor|output|project|file|code)'
        r'|on (?:the |my )?screen))*')
EXPLAIN = r'(?:explain(?: to me)?|interpret|decode|diagnose|break down|understand|make sense of|tell me about|walk me through|figure out)'
ASK = re.compile(
    rf'{LEAD}(?:{EXPLAIN} {IT}(?: to me)?|(?:tell me |{EXPLAIN} )?(?:'
    rf'what(?:s| is| does| did| was)? (?:(?:caused|causing|behind|wrong with|going on with|the (?:root )?cause of|the reason for) )?'
    rf'{IT}(?: means?| saying| telling me| trying to tell me| about| all about| complaining about| happen| come from)?|'
    rf'what (?:just )?(?:went wrong|happened|broke|failed|made {SUBJECT} (?:fail|crash|break))|'
    rf'why (?:(?:did|does|is|was) )?{SUBJECT} (?:just |keep |is )?(?:fail|failing|failed|crash|crashing|break|happen|happening|not work|not working|throwing {ISSUE})|'
    rf'why (?:am i|are we|do i|did i|did we) (?:getting|seeing|get|see|hitting) {ISSUE}|'
    rf'where (?:is|did) {ISSUE} (?:coming|come) from|how (?:do|can|should) (?:i|we) fix {ISSUE})){HERE}')
RETRY = (r'(?:re ?run|run|try|test|check|verify) (?:it|this|that|the (?:same )?(?:program|script|command|build|test|code|thing)|the tests)(?: again| once more)?'
         r'|(?:re ?run|retry|retest)(?: again| once more)?|(?:try|run) again'
         r'|(?:see|check|make sure|verify|confirm) (?:that )?(?:it|that) (?:works|runs|passes|is fixed)')
FIX = re.compile(
    rf'{LEAD}(?:(?:fix|resolve|repair|correct|patch|solve|address|handle|clear up|take care of|sort out) {IT}(?: up| out)?|'
    rf'(?:make|apply) (?:the|that|this) (?:fix|change|correction)|get {IT} (?:fixed|working)|make it work){HERE}'
    rf'(?: (?:and |then |and then )?(?:{RETRY}))?(?: please| for me)?')
SOURCE = {'.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.cs', '.lua', '.gd'}
CHANGED = 'The window, project, diagnostic or source changed, so I stopped.'


class Uncertain(Exception):
    """Safe, fixed text for the user, never a program's diagnostic."""


@dataclass(frozen=True)
class Seen:
    fault: bugcause.Fault
    folder: Path | None
    identity: tuple
    command: tuple = ()
    browser: tuple = ()
    executable: str = ''


def arguments(command):
    """A simple executable, literal flags and at most one final quoted path.
    Never pass this text to a shell. The replay grammar checks each argument.
    """
    if len(command) > 260:
        return ()
    if re.fullmatch(r'[a-zA-Z0-9_./\\: -]+', command):
        return tuple(command.split())
    if m := re.fullmatch(r'([a-zA-Z0-9_./\\: -]+) "([a-zA-Z0-9_./\\: -]+)"', command):
        return (*m[1].split(), m[2])
    return ()


def latest(term):
    """Only the output between the last invocation and its own returned, idle prompt."""
    prompt = frontterm.prompt(term).rstrip()
    if not prompt or not re.fullmatch(r'(?:\([\w.-]+\) )?(?:PS )?[a-zA-Z]:\\[^>\r\n]*>', prompt):
        return '', ()
    for n in range(term.at - 1, -1, -1):
        row = term.lines[n]
        if row.startswith(prompt):
            command = row[len(prompt):].strip()
            lines = lent('trace', 'read').joined(term.lines[n + 1:term.at])
            # A virtual environment's interpreter need not be ours.
            return '\n'.join(lines), () if prompt.startswith('(') else arguments(command)
        if re.match(r'^(?:PS )?[a-zA-Z]:\\[^>]*>', row):
            break
    return '', ()


def console(window, hwnd):
    bound = frontterm.session(window)
    if not bound or not (folder := frontterm.directory(window, bound)):
        return None
    term = frontterm.shown(window)
    text, args = latest(term)
    if not text and term and term.at >= terminal.ABOVE:
        if window.app.casefold() in terminal.EDITORS:
            attached = terminal.ask(pids=[pid for pid, _, name in bound if name in frontterm.SHELLS], cursor=600)['found']
            if len(attached) == 1 and attached[0].get('cursor') and set(attached[0]['pids']) == {pid for pid, _, _ in bound}:
                term = terminal.Shown(*attached[0]['cursor'])
        else:
            term = terminal.read(hwnd, lines_above=600)
        text, args = latest(term)
    if result := bugcause.diagnose(text):
        return Seen(result, folder, (hwnd, bound), args)


def editor_folder(title):
    project = lent('build', 'project')
    folder, names = project.shows(title)
    if folder:
        return Path(folder)
    if names:
        opened = [Path(p) for p in lent('trace', 'place').opened() if Path(p).name.casefold() in {n.casefold() for n in names}]
        if len(opened) == 1:
            return opened[0]


def dialog(hwnd):
    # Standard Windows message boxes expose full labels via WM_GETTEXT, even
    # without the optional driver. Never read input controls.
    import knobs
    labels = [knobs.text_of(h) for h in knobs.children(hwnd) if native.kind(h) == 'Static']
    if not (fault := bugcause.diagnose('\n'.join(labels))):
        return None
    pid = terminal.owner(hwnd)
    process = psutil.Process(pid)
    if not playtest.RUNNERS.fullmatch(process.name()):
        return Seen(fault, None, (hwnd, pid))
    # Use only the owner's actual invocation, never a command printed in the dialog.
    args = process.cmdline()
    command = (Path(process.exe()).stem, *args[1:]) if args else ()
    return Seen(fault, Path(process.cwd()), (hwnd, pid, process.create_time()), command, executable=process.exe())


def editor_error(window, hwnd):
    from reader import Reader
    if window.blind or not window.read_out:
        return None
    rows = [r for i, r in window.rows.items() if i not in window.painted and not r.get('is_password')]
    chunks = [text for text, _ in Reader.boxes(hwnd) if text]
    chunks.append('\n'.join(str(s) for row in rows for s in (row.get('label'), row.get('value')) if s))
    title = window.title
    folder = None if re.search(r'[●•]|^\*', title) else editor_folder(title)
    identity = hwnd, terminal.owner(hwnd), title
    # A selected Problems row sometimes omits the active file's name. This is
    # diagnostic evidence only: no command to run can be inferred from it.
    active = re.split(r'\s+[-–—|]\s+', title)[0].lstrip('●•* ')
    for row in rows:
        if row.get('focused') and row.get('role') in ('TreeItem', 'ListItem'):
            label = f"{active}: {row.get('label')}"
            if bugcause.PROBLEM.fullmatch(label) and (fault := bugcause.diagnose(label)):
                return Seen(fault, folder, identity)
    # Code Runner records the invocation and exit status in the Output panel.
    # A source buffer that just happens to contain an error is not that panel.
    runs = set()
    if any(r.get('selected') and r.get('label') == 'Output' for r in rows):
        for chunk in chunks:
            _, marker, run = chunk.rpartition('[Running] ')
            if not marker or not re.search(r'\[Done\] exited with code=[1-9]\d* in [\d.]+ seconds\s*$', run):
                continue
            head, _, body = run.partition('\n')
            if (args := arguments(head.strip())) and (fault := bugcause.diagnose(body)):
                runs.add(Seen(fault, folder, identity, args))
    if len(runs) == 1:
        return runs.pop()
    errors = {got for chunk in chunks if (got := bugcause.diagnose(chunk))}
    if len(errors) == 1:
        return Seen(errors.pop(), folder, identity)


def observe(window, original=None):
    hwnd, app = window.at['window_id'], (getattr(window, 'app', '') or '').casefold()
    kind = native.kind(hwnd)
    if app.startswith('robloxstudio'):
        return None
    if terminal.WINDOW.match(kind):
        return console(window, hwnd)
    if kind == '#32770':
        return dialog(hwnd)
    if app in reflex.BROWSERS:
        import bugpreview
        return bugpreview.inspect(window, original)
    if playtest.EDITORS.fullmatch(app):
        window.read()
        if frontterm.editor(window):
            return console(window, hwnd)
        return editor_error(window, hwnd)


def local_folder(folder):
    place = lent('trace', 'place')
    if (not folder or not folder.is_absolute() or place.remote(str(folder)) or '..' in folder.parts or playtest.away(folder)
            or termflow.private(str(folder)) or privacy.names.hides(title=str(folder))
            or not all(termflow.local(p) and not p.is_symlink() for p in (*reversed(folder.parents), folder))):
        return False
    return place.fit(str(folder))


def own_file(folder, file):
    if not local_folder(folder) or not file or file.startswith(('\\\\', '//')):
        return None
    path = Path(file)
    if path.is_absolute():
        if not path.is_relative_to(folder):
            return None
        path = path.relative_to(folder)
    if path.suffix.lower() not in SOURCE or any(x.casefold() in playtest.SKIP for x in path.parts):
        return None
    if privacy.names.hides(title=str(path)):
        return None
    try:
        found = termflow.child(folder, str(path))
        if (found and found.is_file() and found.stat().st_nlink == 1 and found.resolve(strict=True) == found
                and not any(p.is_symlink() for p in (found, *found.parents))):
            return found
    except (ValueError, OSError):
        return None


@dataclass(frozen=True)
class Source:
    path: Path
    stamp: tuple
    text: str

    @classmethod
    def load(cls, seen):
        if not (path := own_file(seen.folder, seen.fault.file)):
            return None
        info = path.stat()
        if not 0 < info.st_size <= 512_000:
            return None
        with path.open('rb') as f:
            raw = f.read(info.st_size + 1)
        if len(raw) != info.st_size or b'\0' in raw:
            return None
        text = raw.decode('utf-8')                # retain BOM, whitespace and line endings
        if termflow.private(text) or not 0 < seen.fault.line <= len(text.splitlines()):
            return None
        return cls(path, (info.st_dev, info.st_ino, info.st_mtime_ns, hashlib.sha256(raw).digest()), text)

    def replace(self, seen, text, check):
        import register
        def current():
            check()
            if Source.load(seen) != self:
                raise Uncertain(CHANGED)
        current()
        register.replace(self.path, text.encode('utf-8'), current)
        fresh = Source.load(seen)
        if not fresh or fresh.text != text:
            raise Uncertain('I could not verify the saved change.')
        return fresh


def edited(actor, seen, source, change, check):
    bom = source.text.startswith('\ufeff')
    text = source.text[:bom] + change.apply(source.text[bom:])
    before = undo.mark(source.path)
    after = source.replace(seen, text, check)
    def back():
        try:
            if Source.load(seen) != after:
                raise undo.changed(actor.host, source.path)
            if not actor.approve('Undo my source change', str(source.path)):
                raise PermissionError('source change')
            after.replace(seen, source.text, actor.check)
        except Uncertain as e:
            raise undo.Left(str(e)) from None
    stamp = undo.mark(source.path)
    receipt = dict(op='write', path=str(source.path), source=str(seen.folder), old=source.text.encode('utf-8'), before=before, after=stamp,
                   ask='Undo my source change') if stamp and stamp[-1] == hashlib.sha256(text.encode('utf-8')).hexdigest() else None
    actor.past.add('files', 'the change to ' + source.path.name, back, place=str(source.path), group='code', receipt=receipt)
    return after


def loaded_by_agent(actor, folder):
    addons = getattr(actor.host, 'addons', {})
    record = getattr(getattr(addons.get('agents'), 'projects', None), 'last', None)
    if record and folder and (Path.home() / 'Projects' / record['name']) in (folder, *folder.parents):
        return True
    job = getattr(addons.get('playtest'), 'job', None)
    return bool(job and folder and Path(job.place.folder) in (folder, *folder.parents))


def handle(actor, window, goal, start):
    if len(goal) > 180:
        return None
    text = ' '.join(re.sub('[^a-z0-9 ]', ' ', goal.lower().replace("'", '').replace('’', '')).split())
    fixing = FIX.fullmatch(text)
    if not fixing and (not ASK.fullmatch(text) or re.fullmatch(rf'{LEAD}what(?:s| is| was) (?:this|that|it)', text)):
        return None
    hwnd = window.at['window_id']
    previous = getattr(actor, 'error_seen', None)
    actor.error_seen = None
    changed = False

    def result(status, say):
        return dict(status=status, say=say, calls=0, steps=actor.steps, quick=False, repairs=0,
                    total_ms=round((time.perf_counter() - start) * 1000), proof=['read back'] if status == 'done' else [])

    def front():
        actor.check()
        if hwnd != native.u.GetForegroundWindow() or gaming.closed(hwnd, getattr(window, 'url', None)) or actor.said_more():
            raise Uncertain(CHANGED)
        actor.person_working(window)

    try:
        try:
            front()
        except Uncertain:                       # he typed it, or looks at something else by now: the usual way answers, and only a repair of ours stops
            return result('fail', CHANGED) if fixing and previous else None
        seen = observe(window)
        if not seen:
            # Ordinary code questions belong to the existing routes. Never
            # redirect a repair of our last diagnosis to a different target.
            return result('fail', CHANGED) if fixing and previous else None
        if loaded_by_agent(actor, seen.folder):
            return None
        front()
        source = Source.load(seen)
        fault = seen.fault.at_source(source.text.splitlines()) if source else seen.fault
        line = fault.line
        where = f'{source.path.relative_to(seen.folder)}, line {line}' if source else f'Line {line} (file not verified)'
        cause = f'{where}: {fault.cause()}.'
        key = hashlib.sha256(repr((seen, source.stamp if source else None)).encode()).digest()
        if not fixing:
            actor.error_seen = actor.past.job, time.monotonic(), key
            return result('answer', cause)
        if previous and (previous[0] != actor.past.job - 1 or previous[2] != key or time.monotonic() - previous[1] > 180):
            return result('fail', CHANGED)
        if not source:
            return result('fail', cause + ' I cannot verify that file in this project, so I changed nothing.')
        change = bugcause.suggest(source.text.removeprefix('\ufeff'), seen.fault, source.path.suffix.lower())
        if not change:
            if not previous:                     # no command or edit yet; a follow-up must stay on the diagnosed fault
                return None
            return result('fail', cause + ' I cannot prove a single safe correction, so I changed nothing.')

        from bugrun import replay
        run = replay(seen, source)
        if not run:
            return result('fail', cause + ' I cannot verify which command failed. Focus its terminal; I changed nothing.')

        def current():
            front()
            if not seen.browser and not run.current():
                raise Uncertain(CHANGED)

        def same():
            current()
            if observe(window, source if changed else None) != seen or loaded_by_agent(actor, seen.folder):
                raise Uncertain(CHANGED)
            front()
        same()
        if not actor.approve('Reproduce the error. Only run code you trust', run.card):
            return result('declined', 'I did not run or change anything.')
        same()
        if not run.reproduces(source, front):
            return result('fail', 'I could not reproduce the same error, so I changed nothing.')
        same()
        if not actor.approve(change.describe() + f' on line {line}', str(source.path)):
            return result('declined', 'I reproduced the error and left the source alone.')
        same()
        after = edited(actor, seen, source, change, current)
        changed = True
        if not actor.approve('Check the change by running the same thing again', run.card):
            return result('unproven', 'I changed one place but did not check it. Say undo that to put it back.')
        same()
        if not run.proves(after, front):
            return result('unproven', 'The rerun did not prove the fix. Say undo that to put the change back.')
        if seen.browser:
            front()  # the old exception is gone; Preview verified the tab and new script
        else:
            same()
        if Source.load(seen) != after:
            raise Uncertain(CHANGED)
        return result('done', f'{cause} {run.success} Say undo that to put the change back.')
    except (Uncertain, OSError, ValueError, RuntimeError, pc.Trouble, psutil.Error) as e:
        msg = str(e) if isinstance(e, Uncertain) else 'I could not verify the diagnostic, file or rerun.'
        if changed:
            return result('unproven', msg + ' I made a change; say undo that to put it back.')
        return result('fail', msg)
