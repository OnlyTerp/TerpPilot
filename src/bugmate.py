"""Error questions and one reversible correction.

A stack is evidence, not an instruction. His own words ask for the cause or for a
fix, and a brain can only say which of the two he meant. What is run or changed is
worked out here. Reproducing, changing one token and checking each have a separate card.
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
import openfile
import pc
import playtest
import privacy
import reflex
import terminal
import termflow
import undo
from outcome import READ, Outcome
from playtest import lent
from wordsense import Brief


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
PROJECT_SOURCE = SOURCE | {'.json', '.ini', '.toml', '.css', '.html', '.jsx', '.luau', '.cpp', '.c', '.h', '.rs', '.go', '.java'}
PROJECT_TEXT = PROJECT_SOURCE | {'.txt', '.md', '.yaml', '.yml', '.xml', '.csv', '.sql', '.log'}
CHANGED = 'The window, project, diagnostic or source changed, so I stopped.'


class Uncertain(Exception):
    """Safe, fixed text for the user, never a program's diagnostic."""


@dataclass(frozen=True)
class Seen:
    fault: bugcause.Fault | None
    folder: Path | None
    identity: tuple
    command: tuple = ()
    browser: tuple = ()
    executable: str = ''
    # Explicit project work has no diagnostic. Never manufacture one to run a check.
    file: str = ''
    notes: bool = False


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


def own_file(folder, file, extensions=SOURCE):
    if not local_folder(folder) or not file or file.startswith(('\\\\', '//')):
        return None
    path = Path(file)
    if path.is_absolute():
        if not path.is_relative_to(folder):
            return None
        path = path.relative_to(folder)
    if path.suffix.lower() not in extensions or any(x.casefold() in playtest.SKIP for x in path.parts):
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
    def load(cls, seen, extensions=PROJECT_SOURCE):
        if seen.fault:
            path = own_file(seen.folder, seen.fault.file)
        else:
            path = own_file(seen.folder, seen.file, {'.md'} if seen.notes else extensions)
        if not path:
            return None
        info = path.stat()
        if not 0 < info.st_size <= 512_000:
            return None
        with path.open('rb') as f:
            raw = f.read(info.st_size + 1)
        if len(raw) != info.st_size or b'\0' in raw:
            return None
        text = raw.decode('utf-8')                # retain BOM, whitespace and line endings
        if termflow.private(text) or seen.fault and not 0 < seen.fault.line <= len(text.splitlines()):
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
    # Use the same backup location and expiry as an agent's change. Undo
    # also retains the exact original in memory and requires the same stamp.
    loop = getattr(actor.host, 'playtest', None)
    data = getattr(actor.host, 'data', None)
    if not seen.fault and (loop or data):
        import uuid
        home = loop.home if loop else Path(data) / 'playtest'
        if loop:
            loop.tidy()
        else:
            playtest.expire_copies(home, ())
        own = home / ('job-source-' + uuid.uuid4().hex)
        backup = own / 'was' / source.stamp[-1].hex()
        pc.keep(backup, source.text.encode('utf-8'), before_replace=check)
        if hashlib.sha256(backup.read_bytes()).digest() != source.stamp[-1]:
            raise Uncertain('I could not verify the backup, so I left the file alone.')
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


# A freer description of an observed failure is not an edit order. Still
# require a complete, literal request before presenting the first run card.
CONTEXT = r'(?:(?:the|this|that|my|our|current|last|same|failed|failing|broken|little|small|actual|underlying|terminal|console|build|runtime|compiler|syntax|test|code) )*'
PROBLEM = rf'{CONTEXT}(?:error|issue|problem|bug|failure|crash|exception|traceback|stack trace|message|output|mistake|typo|code|script|program|test|tests|build|command|run)'
EXTRA_ASK = re.compile(
    rf'{LEAD}(?:(?:tell me |explain |figure out |help me understand )?(?:why (?:did |is |does |has |was )?(?:{PROBLEM}|this|it|that) '
    rf'(?:(?:just|keep|is|has|still|not|was|going|gone) )*(?:fail|failed|failing|crash|crashed|crashing|break|broke|broken|work|working|stop|stopped|throw(?:ing)? {PROBLEM})'
    rf'|what(?:s| is| does| did| went| has)? (?:wrong|wrong with|going on with|causing|caused|behind|up with|the cause of|the reason for|happened to) (?:{PROBLEM}|this|that|it)'
    rf'|what(?:s| is| does| did)? (?:{PROBLEM}|this|that) (?:mean|means|mean in plain english|telling me|complaining about|fail on|point to|about))'
    rf'|(?:{EXPLAIN}|read|unpack|clarify) (?:{PROBLEM}|what (?:just )?(?:happened|failed|went wrong|broke))){HERE}(?: in (?:plain|simple) (?:english|terms|words))?')
EXTRA_FIX = re.compile(
    rf'{LEAD}(?:(?:fix|resolve|correct|repair|patch|solve|sort out|take care of|address|handle|clear up|clean up|fix up) '
    rf'(?:{PROBLEM}|it|this|that|what (?:failed|broke|went wrong))|(?:make|apply) (?:the |that |a )?(?:small |necessary )?(?:fix|change|correction)|'
    rf'get (?:{PROBLEM}|it|this) (?:working|running|fixed)){HERE}'
    rf'(?: (?:and |then |and then )?(?:{RETRY}|(?:re ?run|run|try|test|check|verify) (?:{PROBLEM}|it|this|that)(?: again| once more)?))?'
    rf'(?: (?:and |to |then )?(?:make sure|check|see|confirm|verify)(?: that| if)? (?:it|this|that|{PROBLEM}) (?:works|runs|passes|is fixed)(?: now| again| this time)?)?(?: please| for me)?')


# For a diagnostic that is actually present, allow question word order and
# a conversational preamble. No file, command, second task or quoted order.
QUESTION = re.compile(rf'{LEAD}(?:(?:{EXPLAIN}|tell me|show me|let me know|help me understand|give me an idea) )?(?:what|whats|where|wheres|why|whys|how come|which|how do i|how can i)\b')
SYMPTOM = re.compile(r'\b(?:errors?|exceptions?|tracebacks?|stack trace|crash\w*|fail\w*|fault|bug|went wrong|wrong|broke|broken|breaking|problem|blew up|blowing up|complain\w*|going on|trying to tell me|issue|not working|wont run|not running)\b')
OFF_TOPIC = re.compile(r'\b(?:type|write|say|send|email|tell (?!me )|read out|search|open|click|post|push|git|merge|commit|publish|install|delete|run as|codex|claude|agent|website|page|account|payment|login|password|network|internet|game|meeting)\b')
ACTION = re.compile(rf'{LEAD}(?:fix|correct|patch|resolve|repair|solve|address|sort out|take care of|clear up|handle|remedy|put right|make the fix to) '
                    rf'(?:{PROBLEM}|it|this|that|the cause|the root cause|what (?:went wrong|failed|broke))(?: up| for me| here| in (?:my|the|this) (?:code|file|project|script))?')
RECHECK = re.compile(r'(?:(?:and |then |and then |to )?(?:try |try to )?(?:re ?run|run(?:ning)?|try|retest|test|retry|check|verify|confirm|make sure|see|ensure)'
                     r'(?: (?:the|same|last|original|fixed|new|updated|it|this|that|my|our|program|script|command|build|tests?|code|app|thing|again|once|more|another|time|now|one|back|through|works|runs|passes|cleanly|successfully|fix|worked|fixed|is|gone|error|issue|problem|resolved|correctly)){0,12} ?){1,3}')


DIAGNOSTIC = re.compile(r'\b(?:terminal|scripts?|program|compiler|tracebacks?|stack trace|code|console|build|command|tests?|run|app|error|exception|failure|crash|typo|this|that|it)\b')


def conversational(text):
    if len(text) > 180 or OFF_TOPIC.search(text):
        return ''
    if QUESTION.match(text) and SYMPTOM.search(text) and DIAGNOSTIC.search(text):
        return 'explain'
    if m := ACTION.match(text):
        tail = text[m.end():].strip().removesuffix(' please')
        if not tail or RECHECK.fullmatch(tail):
            return 'fix'
    return ''


def plain(goal):
    return ' '.join(re.sub('[^a-z0-9 ]', ' ', goal.lower().replace("'", '').replace('’', '')).split())


def handle(actor, window, goal, start):
    if len(goal) > 500:
        return None
    text = plain(goal)
    free = conversational(text)
    fixing = FIX.fullmatch(text) or EXTRA_FIX.fullmatch(text) or free == 'fix'
    if not fixing and (not (ASK.fullmatch(text) or EXTRA_ASK.fullmatch(text) or free == 'explain') or re.fullmatch(rf'{LEAD}what(?:s| is| was) (?:this|that|it)', text)):
        from selfcode import handle as project
        return project(actor, window, goal, start)
    return work(actor, window, text, bool(fixing), start, goal)


def work(actor, window, text, fixing, start, goal=""):
    """goal: his whole request, where it came here without a brain. Then it can also be about the tests of a whole project."""
    hwnd = window.at['window_id']
    previous = getattr(actor, 'error_seen', None)
    actor.error_seen = None
    changed = False

    def result(status, say):
        return dict(status=status, say=say, calls=0, steps=actor.steps, quick=False, repairs=0,
                    total_ms=round((time.perf_counter() - start) * 1000), proof=['read back'] if status == 'done' else [])

    def front():
        actor.check()
        if not frontterm.in_front(actor, hwnd) or gaming.closed(hwnd, getattr(window, 'url', None)) or actor.said_more():
            raise Uncertain(CHANGED)
        actor.person_working(window)

    try:
        # An editor diagnostic has no command to reproduce. Its selected file and line
        # must still match the open tab; keep any earlier run bound to its own target.
        if (fixing and not previous and re.fullmatch(rf'{LEAD}(?:fix|repair|correct) {IT}(?: please)?', text)
                and not getattr(actor, 'guest', None) and (getattr(window, 'app', '') or '').casefold() in openfile.PROGRAMS
                and (reader := getattr(getattr(actor, 'host', None), 'addons', {}).get('reader'))
                and not getattr(actor.host, 'by_phone', False) and (problem := openfile.problem(window.read()))):
            import small
            try:
                if actor.said_more() or gaming.closed(hwnd, window.url):
                    raise Uncertain(CHANGED)
                say = reader.change_code(window, problem)
                return dict(result('done', say), calls=1, editor=True)
            except small.Which as e:
                return result('ask', str(e))
            except pc.Trouble as e:
                return result('fail', str(e))
        try:
            front()
        except Uncertain:                       # he typed it, or looks at something else by now: the usual way answers, and only a repair of ours stops
            return result('fail', CHANGED) if fixing and previous else None
        if goal and fixing and not previous and re.search(r'\b(?:failing tests?|tests? pass|test failure)\b', text):
            from selfcode import handle as project
            return project(actor, window, goal, start)
        seen = observe(window)
        if not seen:
            # Ordinary code questions belong to the existing routes. Never
            # redirect a repair of our last diagnosis to a different target.
            if fixing and previous:
                return result('fail', CHANGED)
            return None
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


def here(host, window):
    """Does it show a failed run? In an editor nobody has looked yet, and there his words decide."""
    shown = getattr(getattr(window, 'term', None), 'lines', None)
    if shown is not None:
        return 'now' if bugcause.diagnose('\n'.join(shown)) else False
    return bool(playtest.EDITORS.fullmatch(str(getattr(window, 'app', '') or '')))


WANTS = re.compile(r'\b(?:fix\w*|repair\w*|correct\w*|patch\w*|resolv\w+|solv\w+|mend|debug|sort(?:ed)? (?:\w+ ){0,3}out|clear(?:ed)? (?:\w+ ){0,3}up|clean(?:ed)? (?:\w+ ){0,3}up|'
                   r'take care|deal with|handle|address|change|edit|update|adjust|amend|undo the mistake|get rid|make (?:\w+ ){1,4}(?:work|run|pass|compile|build|go away|stop)|'
                   r'(?:get|have) (?:\w+ ){1,4}(?:working|running|fixed|passing|compiling|building)|put (?:\w+ ){1,3}right|straighten|tidy|remedy|goes? away)\b')
LEAVES = re.compile(r'\b(?:do not|dont|never|without|not|before you|no need to) (?:\w+ ){0,2}?(?:fix|chang|edit|touch|repair|correct|patch)\w*')


class Bugmate:
    """The step for the brain. The pilot asks handle() first, and what that does not understand comes here."""
    DO, PROMPT, unproven = {'fault'}, '', ''
    PROOF = dict(cause=READ, fix='the same thing ran again without the error')
    BRIEF = Brief(
        'The error in this window, from the failed run in a terminal, an editor or a message box. It reads the whole output and the source file itself.',
        (dict(do='fault', act='cause'), 'What went wrong here, why does it say that. Tells him file, line and cause'),
        (dict(do='fault', act='fix'), 'Fix that, get it working again, and run it once more'),
        fields='If he wants it repaired, whatever else he asks, it is fix: that tells him the cause as well. It finds one proven correction, asks him before each run and before the change, and runs the same command again. Take these before loop, page and think; never type a command or edit the file for it.',
        isnt='an error on a web page or of a program he only uses (page), or work on something new in the code.',
        front=here, least=1, words='bug crash exception failure failed failing broke broken trace traceback compile build run script message complaint complaining wrong cause reason happened diagnose repair patch correct solve resolve sort blow blew died dead junk red decode mean english diagnostic code crashed works working')

    def __init__(self, host):
        self.host, self.outcome = host, ''

    def quick(self, text, window):
        return None

    def serve(self, step, window):
        act, pilot, self.unproven = str(step.get('act') or ''), self.host.terppilot, ''
        text = plain(pilot.request())
        if act not in ('cause', 'fix'):
            raise pc.Trouble('fault has act cause or fix')
        if window is None:
            raise pc.Trouble('no window is open in front')
        if getattr(pilot, 'guest', None) or getattr(self.host, 'by_phone', False) and act == 'fix':
            raise pc.Trouble('he starts that himself, at the PC')
        if act == 'fix' and (not WANTS.search(text) or LEAVES.search(text)):
            raise pc.Trouble('he did not ask to change the code. Use act cause')
        got = work(pilot, window, text, act == 'fix', time.perf_counter())
        if not got:
            raise pc.Trouble('I see no error of a program in this window')
        if got['status'] == 'ask':
            import small
            raise small.Which(got['say'])
        if got['status'] == 'declined':
            raise pc.Declined(got['say'])
        if got['status'] == 'fail':
            raise pc.Trouble(got['say'])
        self.outcome = pilot.report = got['say']
        if got['status'] == 'unproven':
            self.unproven = got['say']
            return Outcome('unsure', got['say'])
        return Outcome('done', got['say'], 'read the changed editor buffer back' if got.get('editor') else self.PROOF[act])

    def told(self, step):
        return 'Checked and fixed the error' if step.get('act') == 'fix' else 'Read the error'
