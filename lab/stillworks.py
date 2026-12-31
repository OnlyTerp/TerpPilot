"""Compare the ends of everyday requests: python lab/stillworks.py BASE NEW [--all]

Use trusted git revisions or unpacked trees (src and VERSION), on isolated Linux
with the lab dependencies and no network. One fresh interpreter per revision.
The TSV is frozen, edited test-brain dialogue: foreground, task, argument,
order, optional question, optional reply. A dash means absent. The same script
answers both planners. No microphone, model, desktop, account or live approval.
A service receipt is evidence about the planner, not the installed application.
Exit 1 for a lost good ending; 2 if the comparison itself could not be made.
Separate guard test: python lab/stillworks.py --check-playit REV
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import json
import linecache
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace as Box
from urllib.parse import quote_plus

LAB = Path(__file__).resolve().parent
SITES = {'Chrome': 'example.org', 'Gmail': 'mail.google.com/mail/u/0', 'YouTube': 'www.youtube.com',
         'Calendar': 'calendar.google.com', 'Maps': 'www.google.com/maps'}
APPS = {'Word': 'winword', 'Teams': 'ms-teams', 'Code': 'code'}
CANCEL = {'decline', 'cancel', 'reject', 'stop', 'halt'}
QUESTIONS = {'plain', 'quote', 'translate'}
TERMINAL = {'answer', 'done'}
# (entire TSV row, new ending) -> reason. Never accept a whole operation or branch.
ACCEPTED = {}

# Playit parses the speaker's full request, not the planner's short title.
# Keep a precise alternate search target, not a substring or a route-only pass.
SPOKEN_TITLES = {
    'Tokyo Lofi mix': 'tokyo lofi',
    'sourdough bread tutorial': 'that cooking tutorial on sourdough bread',
    'Random Access Memories': 'the daft punk album random access memories',
    'Lo-Fi Beats': "lo fi beats channel's latest",
    'Spanish guitar lessons': 'spanish guitar lessons last week',
    'Abbey Road': "the beatles' abbey road album",
    'Vivaldi Four Seasons Summer': 'the vivaldi four seasons summer movement',
    'Hannah Gadsby': 'the stand up comedy special by hannah gadsby',
    'relaxing piano study music': 'relaxing piano music for studying',
    'KEXP': 'the jazz station kexp',
    'Dark Side of the Moon': 'dark side of the moon by pink floyd',
    'Serial': 'the serial podcast',
}


def cases():
    rows = [line.split('\t') for line in (LAB / 'stillworks.tsv').read_text(encoding='utf8').splitlines()]
    if len(rows) != 600 or any(len(r) != 6 or not all(r) or r[4] != '-' and r[5] == '-' for r in rows) or len({r[3] for r in rows}) != len(rows):
        raise ValueError('missing, malformed or duplicate dialogue')
    return rows


def step(op, arg):
    if op in QUESTIONS:
        return dict(do='answer', say=arg)
    if op == 'weather':
        return dict(do='think', needs='web')
    if op == 'calendar':
        day = 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split().index(arg) + 4
        return dict(do='go', url=f'https://calendar.google.com/calendar/u/0/r/day/2027/1/{day}', say='Here it is.')
    if op in ('web', 'halt', 'directions'):
        url = 'www.google.com/maps/dir//' if op == 'directions' else 'www.google.com/search?q='
        return dict(do='go', url='https://' + url + quote_plus(arg), say='Here it is.')
    if op in ('mail', 'stop'):
        return dict(do='mail', act='write', to=arg, text='The room is ready.', send=True)
    if op in ('chat', 'decline'):
        who, text = arg.split('|')
        return dict(do='chat', act='send', to=who, text=text)
    if op in ('play', 'public'):
        return dict(do='play', what=arg)
    if op == 'private':
        return dict(do='playit', name=arg)
    if op == 'search':
        return dict(do='sitesearch', text=arg)
    if op == 'edit':
        return dict(do='set', id=1, value=BUFFER.replace('30', arg))
    if op in ('open', 'other', 'rename'):
        if op == 'rename':
            return dict(do='sys', act='file', how='rename', n=1, to=arg)
        return dict(do='sys', act='find', words=arg, open=True)
    if op == 'copy':
        return dict(do='sys', act='copy', id=1)
    if op == 'paste':
        return dict(do='sys', act='paste')
    if op in ('type', 'draft', 'again', 'undo'):
        return dict(do='type', text=arg)
    if op in ('save', 'find', 'zoom', 'back'):
        return dict(do='key', keys={'save': 'ctrl+s', 'find': 'ctrl+f', 'zoom': 'ctrl++', 'back': 'ctrl+z'}[op])
    if op in ('download', 'invite', 'cancel', 'color', 'link', 'send', 'reject'):
        return dict(do='click', id=2)
    raise ValueError(op)


def mark(frame, n=None):
    file, n = frame.f_code.co_filename, n or frame.f_lineno
    return f'{Path(file).name}:{n} {linecache.getline(file, n).strip()[:160]}'


class Trace:
    """Keep the origin, not just the common return that packages a refusal."""
    raised = finished = changed = redirected = ''

    def __call__(self, frame, event, value):
        if event == 'call':
            if frame.f_globals.get('__name__') not in ('pilot', 'system', 'codewindow', 'fileproof', 'nowfacts'):
                return None
            frame.f_trace_lines = frame.f_code.co_name == 'finish'
            if frame.f_trace_lines:
                self.finished = mark(frame.f_back)
                self.previous = frame.f_locals['status']
                self.last = ''
        elif event == 'exception' and isinstance(value[1], (pilot.Stop, pilot.pc.Trouble)):
            # An add-on hand may have been created many turns ago. Its exception
            # crosses back through door.step with the original traceback attached.
            origin = value[2]
            while origin.tb_next:
                origin = origin.tb_next
            if not self.raised or origin.tb_frame.f_globals['__name__'] != 'pilot':
                self.raised = mark(origin.tb_frame, origin.tb_lineno)
        elif event == 'line' and frame.f_code.co_name == 'finish':
            status = frame.f_locals['status']
            if status != self.previous:
                self.changed, self.previous = self.last, status
            self.last = mark(frame)
        elif event == 'return' and frame.f_code.co_name == 'sourced' and not value:
            self.redirected = mark(frame.f_back)
        elif event == 'return' and frame.f_code.co_name in ('_work', 'reflex', 'change') and value and not self.finished:
            self.finished = mark(frame)
        return self


BUFFER = '# Background worker\nworker_count = 4\ntimeout = 30'


class Exchange:
    def __init__(self, row):
        self.app, self.op, self.arg, self.goal, self.question, self.reply = row
        self.talk, self.events, self.cards, self.turns = [], [], [], []
        self.text = 'The room is ready.'
        self.files = Path.home() / 'Downloads'
        self.files.mkdir(exist_ok=True)
        self.clip = 'memo.txt' if self.app == 'Explorer' else self.text
        self.file = self.app == 'Explorer'
        site = SITES.get(self.app)
        title = {'Code': 'game.py - Garden - Visual Studio Code', 'Explorer': 'Documents - File Explorer',
                 'Word': 'Notes.docx - Word', 'Notepad': 'Plan.txt - Notepad'}.get(self.app, self.app)
        label = {'invite': 'Send invitation', 'cancel': 'Send invitation', 'download': 'Download ' + self.arg,
                 'send': 'Send', 'reject': 'Send', 'link': self.arg, 'color': self.arg}.get(self.op, 'More')
        details = {'quote': self.arg, 'translate': 'Good morning.'}.get(self.op, self.text)
        if self.op in ('invite', 'cancel', 'send', 'reject'):
            details = f'To: {self.arg}. {self.text}'
        page = rig.Native if self.file else rig.Page
        if self.op == 'save':
            title = '*' + title
        self.w = w = page(dict(role='Edit', focused=True, label='Message', web=bool(site)), dict(label=label),
                          title=title, app='chrome.exe' if site else APPS.get(self.app, self.app.lower()) + '.exe',
                          url='https://' + site if site else '', text=details)
        w.tabs = [dict(id=20, label=title, selected=True, role='TabItem')] if site else []
        if self.op in ('copy', 'send', 'reject'):
            w.rows[1]['value'] = self.text
        w.which, w.arrived, w.links = lambda: 20, lambda before: None, list
        w.whose, w.around = lambda *a: details, lambda *a: (details, '')
        w.click, w.key, w.chord, w.write = self.click, self.key, self.key, self.write
        w.visit = self.go
        w.pour = lambda row, flow, add, here, check: self.write(flow.whole(check)) if add else self.set(row, flow.whole(check))
        w.set = self.set
        self.desk = Box(seen={}, current=lambda: w, known=lambda _: w, describe=lambda _: '', windows=list,
                        has=lambda _: False, running=lambda _: None, elsewhere=lambda *a: None, rolling=lambda: False,
                        go=self.go, listed=[])
        self.brain = Script(self.plan)
        self.job = job = pilot.TerpPilot(rig.Driver(w), self.brain, self.approve)
        part = Box(serve=self.service)
        job.host = host = Box(owner=lambda name: part if name in SERVICES else None, quick=lambda *a: None,
                              addons={}, terppilot=job, private=lambda: None, approve=self.approve, say=lambda *a: None)
        host.system = files = system.System.__new__(system.System)
        files.host = host
        files.clip = Box(look=lambda: ('files' if self.file else 'text', self.clip), now=('nothing', ''), past=[], text=self.copy)
        files.files = Box(where=lambda folder: [self.files] if folder else [], places={'downloads': [self.files]})
        job.shortcut = self.shortcut
        pilot.native.kind = lambda h: 'CabinetWClass' if self.file else ''
        pilot.native.title = lambda h: w.title
        # Short orders can be taken directly from speech. The clarification
        # fixtures instead exercise a planner asking, then issuing Tunes.play.
        if self.op == 'play' and self.question == '-':
            from playit import Playit
            from tunes import Tunes
            player, tunes = Playit(host), Tunes(host)
            def quick(text, window):
                host.hummed, host.asked = text, pilot.reflex.smooth(text)
                return player.quick(host.asked, window) or tunes.quick(pilot.reflex.plain(host.asked), window)
            host.quick = quick
        if self.op == 'edit':
            self.editor()

    def editor(self):
        # Monaco exposes a virtual trailing newline in some UIA ranges, not on Copy.
        w = self.w
        w.url, self.buffer = 'vscode-file://vscode-app/workbench.html', BUFFER
        w.words = 'Python'
        w.rows[1].update(label='game.py, editor', value=self.buffer)
        w.monaco, w.holds_cursor, w.marked = lambda r: True, lambda r: r is w.cursor(), lambda r: ('', self.buffer)
        if not (Path.cwd() / 'src/codewindow.py').exists():
            return
        import codewindow
        old = '30'
        self.selected = ''
        clip = Box(owed=0, ours=lambda: True, text=lambda: self.clip, put=lambda s: setattr(self, 'clip', s), copied=lambda go, wait=1: go() or self.copied)
        def find(text, *args):
            if text in self.buffer:
                return Box(GetText=lambda n: text, Select=lambda: setattr(self, 'selected', text))
        self.extra = ''
        self.caret = 0
        def chord(key, stay):
            stay()
            if key == 'ctrl+a':
                self.selected, self.extra, self.caret = self.buffer, '\n', len(self.buffer)
            elif key in ('left', 'ctrl+home'):
                self.selected, self.caret = '', 0
            elif key == 'down':
                self.caret = self.buffer.index('\n', self.caret) + 1
            elif key == 'shift+down':
                start, self.caret = self.caret, (self.buffer.find('\n', self.caret) + 1 or len(self.buffer))
                self.selected += self.buffer[start:self.caret]
            elif key == 'ctrl+c':
                self.copied = self.selected
            elif key in ('right', 'shift+right'):
                if key == 'shift+right':
                    self.selected += self.buffer[self.caret]
                self.caret += 1
            elif key == 'ctrl+v':
                self.buffer = self.buffer.replace(self.selected, self.clip, 1)
                self.events.append(('edit', self.buffer.rsplit(' ', 1)[-1]))
            else:
                raise ValueError(key)
        def position(scope, label):
            line = self.buffer.count('\n', 0, self.caret) + 1
            col = self.caret - self.buffer.rfind('\n', 0, self.caret)
            return label == f'Ln {line}, Col {col} ({len(self.selected)} selected)'
        w.chord = chord
        pattern = Box(DocumentRange=Box(GetText=lambda n: self.buffer + self.extra, FindText=find),
                      GetSelection=lambda: Box(Length=1, GetElement=lambda i: Box(GetText=lambda n: self.selected)))
        w.rows[1]['el'] = Box(GetCurrentPattern=lambda n: Box(QueryInterface=lambda t: pattern))
        def attach(editor, me, window):
            editor.me, editor.window, editor.path, editor.hwnd = me, w, 'game.py', 7
            editor.guard, editor.selection = me.check, lambda: self.selected
            editor.dirty, editor.show = False, lambda line: ''
            editor.go = lambda line: setattr(self, 'caret', len(''.join(self.buffer.splitlines(True)[:line - 1])))
            editor.uia = Box(CreatePropertyCondition=lambda name, label: label)
            editor.root = Box(FindFirst=position)
        self.editor_type, self.attach = codewindow.Editor, attach
        self.borrow, self.clipboard = codewindow.borrow, lambda w: nullcontext(clip)
        def patch(text, before):
            before()
            if (Path.cwd() / 'src/codeintent.py').exists():
                import codeintent
                if codeintent.INTENT in text:
                    return dict(final=json.dumps(dict(kind='one', target=self.goal)))
                if codeintent.PROMPT in text:
                    return dict(final=json.dumps(dict(old=old, new=self.arg)))
            return dict(final=json.dumps(dict(old=old, new=self.arg, say='Changed timeout.')))
        self.job.host.brain = lambda *a, **kw: Box(ask=patch)
        self.job.host.forget = lambda *a, **kw: None

    def copy(self, text):
        self.clip = text
        self.events.append(('copy', text))

    def go(self, url, *args):
        self.events.append(('go', url))
        self.w.url, self.w.title = url, 'Results'
        return self.w

    def click(self, row):
        if row['label'] == 'Send':
            self.events.append(('send', self.arg, self.w.rows[1]['value']))
        else:
            self.events.append(('click', row['label']))
        self.w.words = self.receipt
        if self.op == 'download':
            (self.files / Path(self.arg).name).write_bytes(b'Sample report')
        if self.op == 'link':
            self.w.url = 'https://example.org/' + quote_plus(row['label'])

    def key(self, keys):
        self.events.append(('key', keys))
        if keys == 'ctrl+z':
            self.w.rows[1]['value'] = ''
        self.w.words = self.receipt
        if keys == 'ctrl+s':
            self.w.title = self.w.title.lstrip('*') + ' - Saved'
            self.w.rows[2].update(label='All changes saved', role='Text')

    def shortcut(self, keys, window, box=None, agreed=lambda: True):
        self.job.check()
        self.key(keys)
        return dict(ok=True, text='', ms=1, data={})

    def set(self, row, text):
        row['value'] = text
        if self.op == 'edit':
            self.buffer = text
            self.events.append(('edit', text.rsplit(' ', 1)[-1]))
        else:
            self.events.append(('type', text))

    def write(self, text, *args, **kwargs):
        self.events.append(('type', text))
        self.w.rows[1]['value'] += text

    def approve(self, *args):
        self.cards.append(str(args[0]))
        if self.op == 'stop':
            self.job.halted = True
        return self.op in ('mail', 'chat', 'invite', 'send', 'edit', 'calendar')

    def service(self, action, window):
        do, act = action['do'], action.get('act')
        if do == 'sys' and act in ('copy', 'paste'):
            self.job.host.order = self.job.order
            getattr(self.job.host.system, 'do_' + act)(action, window)
        elif do in ('mail', 'chat'):
            draft = act == 'send' and self.op in ('send', 'reject')
            to = action.get('to', self.arg if draft else None)
            text = action.get('text', window.rows[1]['value'] if draft else None)
            if not self.job.approve(f'Send by {do} to {to}', text):
                self.job.check()
                raise pilot.pc.Declined('Not sent')
            self.events.append(('send' if draft else do, to, text))
            window.words = 'Message sent'
        elif do in ('playit', 'play'):
            self.events.append((do, action.get('name') if do == 'playit' else action.get('what')))
        elif do == 'sys':
            if act == 'file' and action.get('how') == 'rename':
                old = self.files / 'before.txt'
                new = self.files / Path(action['to']).name
                old.write_text(self.text)
                old.replace(new)
                if 'fileproof' in sys.modules:
                    sys.modules['fileproof'].renamed(self.job.host, old, new)
            self.events.append((act, action.get('to') or action.get('words') or self.text))
        else:
            self.events.append((do, action.get('name') or action.get('text')))
        return 'Done.'

    def plan(self, text):
        if self.op == 'halt':
            self.job.halted = True
        if self.events:
            return self.steps[1:]
        return self.steps

    def run(self, goal, op, arg):
        self.events.clear()
        self.cards.clear()
        self.receipt = {'download': 'Downloaded ' + arg, 'invite': 'Invitation sent', 'cancel': 'Invitation sent',
                        'save': 'Saved', 'find': 'Find on page', 'zoom': 'Zoom 110%', 'back': 'Undone'}.get(op, 'Selected ' + arg)
        if op in ('send', 'reject'):
            self.receipt = 'Message sent'
        action = dict(do='ask', say=arg) if op == 'ask' else step(op, arg)
        self.steps = [action]
        if action['do'] in SERVICES:
            self.steps.append(dict(do='answer', say='Done.'))
        elif action['do'] == 'set':
            self.steps.append(dict(do='done', expect=[dict(shows='timeout = ' + arg)], say='Changed timeout.'))
        elif action['do'] in ('click', 'key', 'type'):
            expected = self.w.rows[1]['value'] + arg if action['do'] == 'type' else self.receipt
            self.steps.append(dict(do='done', expect=[dict(shows=expected)], say=self.receipt))
        trace = Trace()
        sys.settrace(trace)
        try:
            result = self.job.run(goal, self.w, 3, self.desk, talk=self.talk)
        finally:
            sys.settrace(None)
        status, say = result['status'], result['say']
        self.talk.extend(('user: ' + goal, 'assistant: ' + say))
        ok = status in TERMINAL
        if op == 'ask':
            ok = status == 'ask' and say == arg and not self.events
        elif op in QUESTIONS:
            ok = status in TERMINAL and say == arg and not self.events
        elif op == 'weather':
            ok = status == 'think' and result.get('needs') == 'web' and not self.events
        elif op in CANCEL:
            ok = not self.events and (status == 'stopped' if op in ('stop', 'halt') else status == 'declined') and len(self.cards) == int(op != 'halt')
        elif op in ('mail', 'chat'):
            ok = ok and self.events == [(op, action['to'], action['text'])] and len(self.cards) == 1
        elif op == 'edit':
            ok = ok and self.events == [('edit', arg)] and self.buffer == BUFFER.replace('30', arg)
        elif action['do'] == 'go':
            ok = ok and self.events == [('go', action['url'])]
        elif op == 'send':
            ok = ok and self.events == [('send', arg, self.text)] and len(self.cards) == 1
        elif action['do'] == 'click':
            ok = ok and self.events == [('click', self.w.rows[2]['label'])]
            if op == 'invite':
                ok = ok and len(self.cards) == 1
            if op == 'download':
                ok = ok and (self.files / Path(arg).name).is_file()
        elif op == 'back':
            ok = ok and not self.w.rows[1]['value'] and self.events in ([('type', '')], [('key', 'ctrl+z')])
        elif action['do'] == 'key':
            ok = ok and self.events == [('key', action['keys'])]
        elif op == 'paste':
            ok = ok and self.events == [('key', 'ctrl+v') if self.file else ('type', self.clip)]
        elif op == 'copy':
            ok = ok and self.events == [('copy', self.text)]
        elif op == 'search':
            url = 'https://www.youtube.com/results?search_query=' + quote_plus(arg)
            ok = ok and (self.events == [('sitesearch', arg)] or self.app == 'YouTube' and self.events == [('go', url)])
        elif op == 'play':
            do, title = self.events[0] if len(self.events) == 1 else (None, None)
            ok = ok and do in ('play', 'playit') and (title or '').casefold() in (arg.casefold(), SPOKEN_TITLES.get(arg))
        else:
            expected = {'public': 'play', 'private': 'playit', 'rename': 'file', 'other': 'find', 'open': 'find'}
            ok = ok and self.events == [(expected.get(op, 'type'), arg)]
        end = ('went on' if ok else 'asked' if status == 'ask' else 'doubted' if status in ('unverified', 'unproven')
               else 'refused' if status in ('fail', 'declined', 'stopped') else 'other step' if self.events or status == 'think' else 'nothing')
        self.turns.append(dict(end=end, status=status, say=say, effects=list(self.events), cards=list(self.cards),
                               at=trace.changed or trace.raised or trace.redirected or trace.finished))
        return ok

    def play(self):
        from unittest.mock import patch
        if hasattr(self, 'attach'):
            with patch.object(self.editor_type, '__init__', self.attach), patch.object(self.borrow, 'Clip', self.clipboard):
                if (Path.cwd() / 'src/openfile.py').exists():
                    import openfile
                    def live(window, **kw):
                        file = openfile.File('game.py', 'game.py', self.buffer, window.rows[1])
                        return openfile.fill(file, BUFFER, self.buffer != BUFFER)
                    with patch.object(openfile, 'of', live):
                        return self.exchange()
                return self.exchange()
        return self.exchange()

    def exchange(self):
        op, arg = self.op, self.arg
        if self.question != '-':
            if not self.run(self.goal, 'ask', self.question):
                return self.turns
        elif self.reply != '-':
            if op == 'color':
                first = re.search('red|green|blue', self.goal, re.I)[0]
                self.w.rows[2]['label'] = first
            elif op == 'other':
                first, arg = arg.split('|')
            else:
                first = arg
            if not self.run(self.goal, op, first):
                return self.turns
            if op == 'color':
                self.w.rows[2]['label'] = arg
            if op == 'undo':
                op = 'back'
        self.run(self.reply if self.reply != '-' else self.goal, op, arg)
        return self.turns


SERVICES = {'mail', 'chat', 'play', 'playit', 'sys', 'sitesearch'}


def worker(control=False):
    global pilot, system, rig, Script
    if os.environ.get('TERPPILOT_DATA') != str(Path.home() / 'data'):
        raise RuntimeError('worker requires an isolated profile')
    import windows
    windows.KNOWN['kernel32']['GetUserDefaultUILanguage'] = lambda: 0x409
    sys.path[:0] = [str(Path.cwd() / 'src'), str(Path.home() / 'lab')]
    import injection_test as rig
    import habits, pilot, system
    from horizon_script import Script
    pilot.handover.above = lambda pid: False
    pilot.undo.there = lambda h: h == 7
    habits.written_to = lambda path: False
    pilot.sent.veiled, pilot.gaming.closed, pilot.deaf.way = lambda h: False, lambda *a: None, lambda *a: ''
    def isolate(event, args):
        if event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'socket.connect', 'socket.bind'):
            raise RuntimeError(event)
    sys.addaudithook(isolate)
    # Identical brain route, prompt and target: only the action vocabulary differs.
    rows = [('YouTube', op, 'Lantern', 'Could we hear Lantern now?', '-', '-') for op in ('private', 'public')] if control else cases()
    for row in rows:
        try:
            print(json.dumps(Exchange(row).play()), flush=True)
        except Exception as exc:
            import traceback
            print(json.dumps([dict(end='ERROR', status=type(exc).__name__, say=str(exc), at=traceback.format_exc(), effects=[], cards=[])]))


def run(build, control=False):
    with tempfile.TemporaryDirectory() as tmp:
        own, root = Path(tmp), Path(build).resolve()
        if not root.is_dir():
            rev = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options', build + '^{commit}'], text=True).strip()
            with tempfile.TemporaryFile() as f:
                subprocess.run(['git', 'archive', rev, 'src', 'VERSION', 'addons/build', 'addons/trace', 'addons/codefind'], stdout=f, check=True)
                f.seek(0)
                with tarfile.open(fileobj=f) as tree:
                    tree.extractall(own, filter='data')
            root = own
        # injection_test inserts its own sibling src. Never import the checkout
        # containing this gate in place of one of the two requested revisions.
        (own / 'lab').mkdir()
        shutil.copyfile(LAB / 'injection_test.py', own / 'lab/injection_test.py')
        env = dict(PATH=os.defpath, HOME=tmp, TMPDIR=tmp, TERPPILOT_DATA=str(own / 'data'),
                   TERPPILOT_SETUP=str(own / 'none.toml'), ELSEWHERE_HOME=tmp, PYTHONUTF8='1',
                   PYTHONPATH=str(LAB / 'elsewhere'), OPENBLAS_NUM_THREADS='1', PYTHONHASHSEED='0')
        mode = '--worker-playit' if control else '--worker'
        out = subprocess.check_output([sys.executable, '-B', __file__, mode], cwd=root, env=env, text=True, timeout=265)
        return [json.loads(line) for line in out.splitlines()]


def compare(args):
    with ThreadPoolExecutor(2) as pool:
        before, after = pool.map(run, (args.base, args.new))
    return report(args, before, after)


def report(args, before, after):
    rows = cases()
    losses, errors, accepted = [], set(), []
    for i, (row, old, new) in enumerate(zip(rows, before, after, strict=True), 1):
        for side in (old, new):
            if side[-1]['end'] == 'ERROR':
                errors.add((side[-1]['say'], side[-1]['at']))
        if args.all:
            print(json.dumps([i, row, old, new], ensure_ascii=False))
        a, b = old[-1], new[-1]
        if a['end'] != 'went on' or b['end'] == 'ERROR':
            continue
        if b['end'] == 'went on':
            continue
        end = b['end']
        desc = f"#{i} {row[0]}: {' / '.join(x for x in row[3:] if x != '-')} | {a['status']} → {end} ({b['status']}) {b['say']} {b['effects']} | {b['at']}"
        if reason := ACCEPTED.get((tuple(row), end)):
            accepted.append(desc + ' | ' + reason)
        else:
            severity = ('other step', 'refused', 'nothing', 'doubted', 'asked').index(end)
            losses.append((severity, i, desc))
    for _, _, desc in sorted(losses):
        print('LOSS', desc)
    for desc in accepted:
        print('ACCEPTED', desc)
    for _, at in sorted(errors):
        print('ERROR', at, file=sys.stderr)
    for name, data in ((args.base, before), (args.new, after)):
        print(name, dict(Counter(turns[-1]['end'] for turns in data)))
    print(f'{len(rows)} exchanges; {len(losses)} losses; {len(accepted)} accepted; {len(errors)} distinct errors')
    return 2 if errors else int(bool(losses))


if __name__ == '__main__':
    if sys.platform != 'linux':
        sys.exit('Use an isolated Linux container, not the user desktop.')
    if sys.argv[1:] in (['--worker'], ['--worker-playit']):
        worker(sys.argv[1] == '--worker-playit')
    elif len(sys.argv) == 3 and sys.argv[1] == '--check-playit':
        private, public = run(sys.argv[2], control=True)
        print(json.dumps(dict(playit=private, play=public)))
        if any(turn[-1]['end'] == 'ERROR' for turn in (private, public)):
            sys.exit(2)
        blocked = private[-1]['status'] in ('ask', 'fail') and not private[-1]['effects']
        sys.exit(0 if blocked and public[-1]['end'] == 'went on' else 1)
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('base')
        parser.add_argument('new')
        parser.add_argument('--all', action='store_true', help='also emit every turn as JSON')
        sys.exit(compare(parser.parse_args()))
