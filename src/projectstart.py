"""The first coding request and its local preview, bound to the same new folder."""
import contextlib
import os
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from agent_connect.core import ConnectError, DONE, IDLE

import gameseat
import native
import ownpage
import parts
import pc
import privacy
import projectcheck
import projectrun
from outcome import Outcome
import tongue
import undo


PRODUCT = r"(?:landing page|web ?site|web ?page|web ?app|portfolio site|app|game|platformer|web dashboard|tool (?:that|to)|(?:godot|python|flask|react|node|vite|fastapi|javascript) (?:project|server|api|tool|script))"
BUILD = re.compile(r"(?:(?:lets |please |can you |could you )*(?:make|build|create|code|write|put together|set up|spin up|scaffold|start|begin)(?: me)? |i (?:want|need)(?: to (?:make|build|start))? )"
                   rf"(?:a |an |my )?(?:(?!(?:on|in|with|for|to|from|the|this|that) )[\w-]+ ){{0,6}}?{PRODUCT}\b.*|"
                   rf"(?:a|an) (?:little |simple )?(?:{PRODUCT}|tool) (?:that|to|for) .+")
UNSAFE = re.compile(r"\b(?:publish|upload|post|push|deploy|send|delete|wipe|buy|pay|install|approve|permission|password|token|secret|cancel|instead|dont|don['’]t|never|not|replace|overwrite|existing|yesterday|last project|this project|current project|claude|tern|hermes|t3|antigravity)\b", re.I)
# Only an explicit reference can reach back across other apps and projects.
LAST = r"(?:(?:my|the|our) )?(?:(?:last|latest|previous) (?:coding |code |software )?project|(?:coding )?project from yesterday)"
RUN = re.compile(rf"(?:open|launch|start|run|preview|bring up|pull up|reopen|fire up) {LAST}(?: and (?:get it running|run it|start it|show me the preview)| in (?:my |the )?browser)?|get {LAST} (?:up and )?running")
STATE = r"(?:where (?:was i|were we|did (?:we|i) (?:leave off|stop))|what (?:was i|were we) (?:working on|building|making)|catch me up|whats the (?:status|state))"
WHY = r"why (?:wont|will|doesnt|isnt|cant|didnt|is) {} (?:not )?(?:start|run|load|open|work|running|starting|working|loading)"
LAST_STATE = re.compile(rf"{STATE} (?:on|of|with|in) {LAST}")
LAST_WHY = re.compile(WHY.format(LAST) + rf"|whats missing from {LAST}")
RECENT_RUN = re.compile(r"(?:show me (?:the preview|what we built|what we made)|get (?:it|my project) (?:up and )?running|run (?:the |my )?project in (?:my |the )?browser|start the dev server|launch the app again)(?: again)?")
RECENT_STATE = re.compile(rf"{STATE}(?: (?:on|of|with|in) (?:my |the |our )?project| yesterday)?")
RECENT_WHY = re.compile(WHY.format(r"(?:it|(?:the |my |our |this )?(?:project|app|website|game|dev server|server|preview))") +
                        r"|whats (?:stopping (?:the|my) (?:app|project|server) from (?:starting|running)|missing from (?:my|the) project)")
OTHER = re.compile(r'\b(?:spreadsheet|excel|powerpoint|sheets|presentation|lyrics|video|intro|podcast|movie|speech|story|logo|copy|outline|ideas?|mockup|mock up|instructions|tutorial|explain|describe|draft|rather|instead|change|update|edit|fix)\b')
NAMES = {'codex': 'Codex', 'omp': 'OMP'}
LEFT = 'Okay, I left it as it was.'
SELF = 'terppilot'              # it wrote that project itself, see ownpage.py
WRITERS = NAMES | {SELF: 'TerpPilot', 'newapp': 'TerpPilot'}
RESERVED = re.compile('con|prn|aux|nul|com[0-9]|lpt[0-9]')
LOOP = ('It builds, I run it, look at it and send faults back, up to 3 rounds, in this project.\n'
        'Only this chat, this session and a local browser preview. Say “stop” to end it.\n'
        'For the build alone, decline and say “just build” with your request.')
BUILD_ONLY = re.compile(r'^(?:please )?just (?:make|build|create|code|write) |\b(?:without (?:checking|testing|running)|build only|no (?:checks?|testing|preview))\b', re.I)


def intent(text, remembered, window, mine=False):
    """mine: the page in front is the preview of one that TerpPilot wrote itself."""
    text = text.replace("'", '').replace('’', '')
    if mine and ownpage.CHANGE.fullmatch(text) and not ownpage.SCREEN.search(text) and not BUILD.fullmatch(text):
        return 'change'
    if remembered:
        if re.fullmatch(r'(?:and )?(?:check|test|try) it yourself(?: please)?', text):
            return 'check'
        for action, pattern in (('run', RUN), ('where', LAST_STATE), ('why', LAST_WHY)):
            if pattern.fullmatch(text):
                return action
        # A window can give "it" quite another meaning. Playtest owns the
        # project in front. Without one, a recap can span the night.
        if window is None:
            age = time.time() - remembered['at']
            if 0 <= age < 36 * 3600 and RECENT_STATE.fullmatch(text):
                return 'where'
            if 0 <= age < 1800:
                if RECENT_WHY.fullmatch(text):
                    return 'why'
                if RECENT_RUN.fullmatch(text):
                    return 'run'
    text = re.sub(r'^(?:please )?just ', '', text)
    if (BUILD.fullmatch(text) and not UNSAFE.search(text) and not OTHER.search(text)
            and not re.match(r'(?:start|begin) (?:the|my|this|that) ', text)
            and not re.fullmatch(r'(?:start|begin) (?:a |an )?(?:new )?(?:game|app|script|site|website|tool)', text)):
        return 'build'


def name(text):
    text = text.lower().replace("'", '').replace('’', '')
    named = re.search(r'\b(?:called|named|call it) (.+)', text)
    subject = re.search(r'\bfor (?:my |our |a |an )?(.+)', text)
    words = re.findall('[a-z0-9]+', named[1] if named else subject[1] if subject else text)
    if not named:
        skip = set('a an my our the i want need me make write build create code start spin up put together set lets can could you please for of to that with in little new tiny simple using codex omp'.split())
        words = [w for w in words if w not in skip]
    slug = '-'.join(words[:8])[:54].strip('-') or 'project'
    return 'project-' + slug if RESERVED.fullmatch(slug) else slug


def prompt(raw):
    if re.search(r'\bgodot\b', raw, re.I):
        start = 'Use Godot with project.godot and a playable main scene with visible controls.'
    elif re.search(r'\b(?:python|flask|fastapi)\b', raw, re.I):
        start = 'Use app.py with a local web interface on 127.0.0.1 and the PORT environment variable.'
    elif re.search(r'\b(?:node|react|vite|next|vue)\b', raw, re.I):
        start = 'Provide an npm dev or start script serving / on 127.0.0.1, respecting PORT.'
    elif re.search(r'\b(?:game|platformer)\b', raw, re.I):
        start = 'Make a playable index.html with visible controls, a goal and a restart, without remote resources.'
    else:
        start = 'Prefer a self-contained index.html with a mobile layout, keyboard access and no remote resources.'
    return (f'{raw}\nBuild a small working first version in this empty folder only. {start}\n'
            'Make the main interaction usable with sample data and preview file changes without applying them. '
            'Use a clearly labeled control and a visible result for the requested interaction. '
            'Do not install, publish, deploy, send, delete, merge, pay, push or run anything. Leave the preview to me. '
            'Report what works and what is missing in one sentence.')


def valid(record):
    return (isinstance(record, dict) and set(record) == {'app', 'name', 'at', 'device', 'inode'}
            and isinstance(record['app'], str) and record['app'] in WRITERS and isinstance(record['name'], str)
            and re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}', record['name']) and not RESERVED.fullmatch(record['name'])
            and type(record['at']) in (int, float) and 0 < record['at'] < float('inf')
            and all(type(record[key]) is int for key in ('device', 'inode')))


def folder_for(slug):
    home = Path.home()
    root = home / 'Projects'
    if not home.is_absolute() or str(home).startswith(('\\\\', '//')) or os.path.lexists(root) and not projectrun.local(root):
        raise pc.Trouble('Choose a local Projects folder without a link.')
    return root / slug


def beside(host, window, stopped):
    """Codex can be headless. Its chat is visible in the owner's Agents panel."""
    layout = host.addons.get('system')
    if not layout or not window or stopped():
        return False
    import system
    host.shell('open-panel', page='agents')
    until = time.monotonic() + 2
    while not stopped() and time.monotonic() < until:
        for panel, pid, title in native.titles():
            if title != 'TerpPilot' or not host.desktop.mine(pid):
                continue
            x, y, right, bottom, small, hidden = native.shape(panel)
            if hidden or small or right - x < 700 or bottom - y < 460:
                continue
            monitor = pc.screen_of(panel)
            screen = next((s for s in pc.screens() if s[0] == monitor), None)
            if not screen or stopped() or not native.u.IsWindow(window) or privacy.names.shut(window):
                return False
            try:
                layout.keep()
                layout.place(panel, 'left')
                # The panel's minimum width can exceed half a laptop screen.
                edge = system.rect(panel, True)[2]
                area = screen[2]
                if stopped() or area.right - edge < 300:
                    return False
                over = system.put(window, (edge, area.top, area.right, area.bottom), screen)
                system.lift(window)
                return max(over) <= 12
            except pc.Trouble:
                return False
        time.sleep(.1)
    return False


@dataclass
class Round:
    """Only in memory. No saved project, planner step or agent message can start a check."""
    receipt: dict
    chat: dict
    cancelled: Callable[[], bool]
    wish: str
    automatic: bool
    number: int = 1
    answered: bool = False
    approved: projectrun.Start | None = None


class Projects:
    def __init__(self, owner, saved):
        self.owner, self.host = owner, owner.host
        self.last = saved[0] if saved else None
        self.pending = self.preview = self.failure = None
        self.front = self.shown = None  # the window with his page, and the browser of its own that it is in
        self.bar, self.told = None, threading.Event()          # where the bar is, as its window last said
        self.was = None                 # where his page stood until a moment ago
        self.starting = threading.Lock()

    def starter(self, raw):
        """(the agents he names, the one that would do it or "")."""
        named = [a for a in NAMES if re.search(rf'\b{a}\b', raw, re.I)]
        recent = sorted(self.owner.contacts, key=lambda a: -self.owner.contacts[a]['at'])
        choices = named or [a for a in dict.fromkeys([*recent, 'omp', 'codex']) if a in NAMES]
        app = next((a for a in choices if a in self.owner.hub.apps and not self.owner.private(a)
                    and self.owner.hub[a].available() and (a != 'omp' or self.owner.hub[a].connection())), '')
        return named, app

    def begin(self, raw, stopped):
        import newapp
        if ownpage.small(raw):
            return self.ready_made(raw, stopped)
        (named, app), actor = self.starter(raw), getattr(self.host, 'terppilot', None)
        if newapp.takes(self.host, raw, app) and hasattr(actor, 'past') and hasattr(self.host, 'brain') and not getattr(actor, 'guest', None):
            import playtest
            if stopped():
                raise pc.Declined('Stopped.')
            status, say, _ = newapp.guarded(self.host, lambda: newapp.make(actor, raw))
            return playtest.LocalResult(status, say)
        if len(named) > 1:
            raise pc.Trouble('Which agent should start this project, Codex or OMP?')
        if not app:
            if named:
                raise pc.Trouble(f'{NAMES[named[0]]} is not connected here. Say it without {NAMES[named[0]]}, and I write it myself.')
            return self.write(raw, stopped)
        folder = self.free(name(raw), app, stopped)
        automatic = not BUILD_ONLY.search(raw)
        text = prompt(raw)
        if automatic:
            text += '\nIf I report a local preview fault, fix only that fault under these same limits.'
        step = dict(app=app, text=text, title=folder.name, folder=str(folder), wish=raw, automatic=automatic)
        return self.owner.new(step, cancelled=stopped, fresh=self)

    def free(self, slug, app, stopped):
        folder = folder_for(slug)
        for suffix in range(2, 1001):
            if not os.path.lexists(folder):
                break
            folder = folder.with_name(f'{slug}-{suffix}')
        else:
            raise pc.Trouble('Please give the project a different name.')
        if stopped() or self.owner.private_folder(app, folder):
            raise pc.Trouble('I can’t use that project folder.')
        return folder

    # ---- without a coding agent -------------------------------------------
    def mind(self):
        """Where a page of his goes when his own model writes it, or trouble that says what is missing."""
        if short := getattr(getattr(self.host, 's', None), 'limited', None):
            raise pc.Trouble(short.text() + ' Or say “make me a small game”: that one is ready-made.')
        return parts.goes(parts.now()['brain'])

    def ready_made(self, raw, stopped):
        """The small game that the bar offers first. Nothing is asked of a model, so it works for everybody and at once."""
        godot = projectrun.godot() if re.search(r'\bgodot\b', raw, re.I) else ''
        if re.search(r'\bgodot\b', raw, re.I) and not godot:
            raise projectrun.missing('Godot')
        folder = self.free('small-game', SELF, stopped)
        what = f'Make a small game in a new folder and start it in {"Godot" if godot else "your browser"}'
        if not self.host.approve(what, folder.name, many=[str(folder), *[godot] * bool(godot), tongue.card('It is ready-made. Nothing leaves this PC.')], literal_lines=True):
            return LEFT
        record = self.put(folder, ownpage.start(raw, bool(godot)), raw, stopped)
        self.show(record, stopped)
        if godot:
            return f'Here is your game. Press Space, then the arrow keys. It is yours, in Projects, {folder.name}.'
        # In English the bar suggests the change itself as soon as this is read. A short answer leaves the game more room.
        return 'Here is your game. Press Space or click to play.' + (' To change it, say for example “make the stars faster”.' if tongue.code != 'en' else '')

    def write(self, raw, stopped):
        """No coding agent is here. One page is what his own model can write in one go."""
        to = self.mind()
        folder = self.free(name(raw), SELF, stopped)
        if not self.host.approve('Write this page and open it in your browser', folder.name, many=[f'“{raw}”', f'Goes into {folder}', f'Your words go to {to}, nothing else' if to else 'Nothing leaves this PC', 'If it does not load, the same model mends it once'], literal_lines=True):
            return LEFT
        text = self.asks(ownpage.new(raw), stopped, 'Writing your page')
        record = self.put(folder, [('index.html', text.encode())], raw, stopped)
        if fault := self.show(record, stopped, raw):
            text = self.asks(ownpage.mend(fault, text), stopped, 'Mending a fault I saw')
            (folder / 'index.html').write_bytes(text.encode())
            if fault := self.show(record, stopped, raw):
                return f'It is open, but not right yet: {fault}. Say what should be different.'
        return f'It is open in your browser. The file is in Projects, {folder.name}. Say what should be different.'

    def asks(self, question, stopped, says):
        def check():
            if stopped():
                raise pc.Declined('Stopped.')
        self.host.push(t='step', text=says)
        owner = object()                # a conversation of its own: the next page has nothing to do with this one
        try:
            answer = self.host.brain('fast', whose=owner).ask(question, before=check)['final']
        finally:
            self.host.forget(owner, finished=True)
        check()
        return ownpage.page(answer)

    def put(self, folder, files, wish, stopped):
        if stopped():
            raise pc.Declined('Stopped.')
        record = dict(self.create(folder), app=SELF)
        for file, data in files:
            (folder / file).write_bytes(data)
        with self.owner.lock:
            self.last, self.pending, self.failure = record, None, None
        self.owner.save()
        return record

    def show(self, record, stopped, wish=''):
        """Runs what was just written, under the yes that named it. With a wish it is loaded in a throwaway browser first. Gives what is wrong with it."""
        folder = self.folder(record)
        plan = projectrun.plan(folder)
        self.close()
        preview = projectrun.Preview(plan, alone=True)
        try:
            preview.start(stopped)
            fault = projectcheck.inspect(preview, wish, stopped).fault if wish else ''
            if not fault or 'line' not in fault and 'blank' not in fault:           # that a button did not answer is a guess, an error on loading is none
                fault = ''
            if stopped():
                raise pc.Declined('Stopped.')
            self.preview = preview
        finally:
            if preview is not self.preview:
                preview.close()
        self.open(preview)
        return fault

    def open(self, preview):
        window, url = preview.window, ''
        if not window:
            url = f'http://127.0.0.1:{preview.port}/'
            window = self.frame(url) or self.tab(preview, url)
            self.front = window
            if self.shown:
                threading.Thread(target=gameseat.follow, args=(window, lambda: self.front == window and gameseat.where(window) is not None, lambda on: self.host.push(t='game', on=on)), daemon=True, name='game').start()
        self.forward(window)
        if loop := self.host.addons.get('playtest'):
            preview.handoff(loop, window, url)

    def forward(self, window):
        """He asked for it to be started, so it is what he works in now: Space plays, and "make it faster" is about it."""
        from pilot import Stop
        desktop = self.host.desktop
        if row := next((x for x in desktop.windows(age=0) if x['window_id'] == window), None):
            with contextlib.suppress(RuntimeError, Stop):          # Windows kept another one in front: it is there all the same
                desktop.front_of(row)

    def frame(self, url):
        """A window of its own for his page. In his browser each change would leave a dead tab, one that was never opened shows its welcome instead,
        and a page that a model wrote has no business near his sign-ins. It reaches nothing but this preview."""
        import playtest
        import workers
        if not (exe := playtest.browser()):
            return None
        box = self.seat()
        home = Path(self.host.data) / 'preview'
        home.mkdir(parents=True, exist_ok=True)
        try:
            self.shown = playtest.Running([exe, f'--app={url}', f'--user-data-dir={home / "browser"}', '--no-first-run', '--no-default-browser-check', '--disable-sync', '--disable-extensions',
                                           '--disable-background-networking', '--disable-component-update', '--window-size=900,680',
                                           '--proxy-server=http://127.0.0.1:9', '--proxy-bypass-list=127.0.0.1'],          # everything else goes to a door that nobody opens
                                          str(home), home / 'browser.log', env=workers.plain_env())
        except (OSError, pc.Trouble):
            return None
        until = time.monotonic() + 15
        while time.monotonic() < until and self.shown.alive:
            pids = self.shown.pids()
            if found := next((h for h, pid, _ in native.titles() if pid in pids), None):
                if box:
                    gameseat.put(found, box)
                return found
            time.sleep(.1)
        self.shown.stop(kindly=0)
        self.shown = None

    def seat(self):
        """The place for his page beside the bar: the one he gave the window himself, if the bar is not in the way there. None if nobody knows where the bar is."""
        self.told.clear()
        self.host.push(t='shell', do='where')
        if not self.told.wait(.6):
            return None
        bar = self.bar
        if self.was and not gameseat.hits(self.was, bar['most']):
            return self.was
        return gameseat.place(bar['work'], bar['most'], bar['scale'])

    def bar_at(self, d):
        """The bar's window answers. It is asked each time: he may have moved it, or made it bigger."""
        box = lambda name: tuple(int(d[name][k]) for k in ('x', 'y', 'width', 'height'))
        self.bar = dict(work=box('work'), most=box('most'), scale=float(d['scale']))
        self.told.set()

    def tab(self, preview, url):
        from pilot import Stop
        try:
            return self.host.desktop.go(url).at['window_id']
        except (RuntimeError, Stop):
            raise pc.Trouble(f'It is ready in {preview.plan.file.parent}, but I couldn’t open the browser.') from None

    def mine(self, window):
        """Is the page in front the one that TerpPilot wrote and is showing?"""
        at = getattr(window, 'at', None) or {}
        return bool(self.last and self.last['app'] == SELF and self.preview and self.preview.server and self.front and at.get('window_id') == self.front
                    and (self.shown or str(getattr(window, 'url', '') or '').startswith(f'http://127.0.0.1:{self.preview.port}/')))

    def untouched(self):
        """Is this still the ready-made game, word for word?"""
        try:
            return (self.folder(self.last) / 'index.html').read_bytes() == ownpage.start('')[0][1]
        except (OSError, pc.Trouble):
            return False

    def change(self, raw, stopped):
        record = self.last
        folder = self.folder(record)
        file = projectrun.plan(folder).file
        was = file.read_bytes()
        text = was.decode('utf-8', 'replace')
        easy = ownpage.faster(raw, text)
        to = '' if easy else self.mind()
        if len(was) > ownpage.MOST or privacy.secret(text):
            raise pc.Trouble('I can’t hand this page to my model. Nothing was changed.')
        if not self.host.approve(f'Change {folder.name}', folder.name, many=[f'“{raw}”', tongue.card(f'The page and your words go to {to}' if to else 'Nothing leaves this PC')], literal_lines=True):
            return LEFT
        new = (easy or self.asks(ownpage.change(raw, text), stopped, 'Changing your page')).encode()
        if self.folder(record) != folder or file.read_bytes() != was:
            raise pc.Trouble('The page was changed meanwhile. I left it alone.')
        if new.split() == was.split():
            raise pc.Trouble('My model gave the page back as it was. Say it another way, for example what should be larger, faster or another colour.')

        def back():
            if self.folder(record) != folder or file.read_bytes() != new:
                raise undo.Gone('The page was changed since. I left it alone.')
            file.write_bytes(was)
            self.show(record, lambda: False)
        file.write_bytes(new)
        if fault := self.show(record, stopped, '' if easy else raw):
            back()
            return f'I tried, but then the page did not load: {fault}. It is as it was before.'
        undo.note(self.host, 'text', f'the change to {folder.name}', back)
        return 'Changed. Not right? Say “undo that”.'

    def create(self, folder):
        if folder_for(folder.name) != folder:
            raise pc.Trouble('The project folder changed. Nothing was sent.')
        try:
            folder.mkdir(parents=True, exist_ok=False)
        except OSError as e:
            raise pc.Trouble('I couldn’t create a new project folder there. Nothing was sent.') from e
        if folder_for(folder.name) != folder or not projectrun.local(folder):
            raise pc.Trouble('The project folder changed. Nothing was sent.')
        info = folder.stat()
        return dict(name=folder.name, device=info.st_dev, inode=info.st_ino, at=time.time())

    def remember(self, created, conv, stopped, wish, automatic):
        with self.owner.lock:
            if not stopped():
                self.last = dict(created, app=conv['app'])
                self.pending = Round(conv['receipt'], dict(conv), stopped, wish, automatic)
                self.failure = None

    def folder(self, record):
        if not record or record is not self.last:
            raise pc.Trouble('The last project changed. Please ask again.')
        folder = folder_for(record['name'])
        if self.owner.private_folder(record['app'], folder) or self.owner.private(record['app']):
            raise pc.Trouble('That project is private.')
        try:
            if projectrun.local(folder) and folder.is_dir():
                info = folder.stat()
                if (info.st_dev, info.st_ino) == (record['device'], record['inode']):
                    return folder
        except OSError:
            pass
        raise pc.Trouble('The last project folder moved or was replaced. I left it alone.')

    def opt_in(self, stopped):
        with self.owner.lock:
            check, record = self.pending, self.last
        if not check or check.cancelled() or stopped():
            return 'There’s no current build to check.'
        if check.automatic:
            return 'I’m already checking this build.'
        folder = self.folder(record)
        if not self.host.approve(f'Check this project with {NAMES[record["app"]]}',
                                 many=[str(folder), *LOOP.splitlines()[:2]], literal_lines=True):
            return 'I left automatic checks off.'
        with self.owner.lock:
            if self.pending is not check or stopped() or check.cancelled() or self.folder(record) != folder:
                raise pc.Trouble('The project changed. I haven’t started checking it.')
            check = replace(check, automatic=True)
            self.pending = None if check.answered else check
        if not check.answered:
            return 'I’ll check it when the agent finishes.'
        return self.round(record, check, lambda: stopped() or check.cancelled() or record is not self.last,
                          threading.Event())

    def destination(self, record, check, stopped):
        current = self.owner.still_open(check.chat, unique=True)
        if (not current or self.owner.pending_input(current) or current['state'] not in (DONE, IDLE)
                or self.owner.digest_identity(current) != self.owner.digest_identity(check.chat)
                or Path(current.get('extra') or '') != self.folder(record) or stopped()):
            raise pc.Trouble('The project chat changed.')
        position, messages = self.owner.hub[record['app']]._mine(current, check.receipt)
        if position < 0 or any(m['role'] in ('user', 'inbox') for m in messages[position + 1:]) or stopped():
            raise pc.Trouble('That request is no longer the latest one.')
        return current

    def finish(self, mine):
        with self.owner.lock:
            check = self.pending
            if (not check or check.answered or check.receipt is not mine['receipt']
                    or self.owner.digest_identity(check.chat) != self.owner.digest_identity(mine['conv'])):
                return False
            self.pending = None
            record = self.last
        def stopped():
            return (check.cancelled() or record is not self.last or mine['gone'].is_set() or mine.get('later')
                    or not self.owner._reply_live(check.chat, mine['gone']))
        until = time.monotonic() + 15
        while getattr(self.host, 'engaged', False) and not stopped() and time.monotonic() < until:
            time.sleep(.2)
        if stopped():
            return True
        if getattr(self.host, 'engaged', False) or pc.others(self.host):
            return False
        if check.automatic:
            message = self.round(record, check, stopped, mine['gone'])
        else:
            try:
                message = self.handle('run', stopped, gone=mine['gone'])
            except pc.Trouble as e:
                message = str(e)
            with self.owner.lock:
                if not stopped() and not self.pending:
                    self.pending = replace(check, answered=True)
        # Following our own repair marks the previous watch as superseded.
        def live():
            return (not check.cancelled() and record is self.last
                    and self.owner._reply_live(check.chat, mine['gone']))
        if message and live():
            pc.news(self.host, message, still=live)
        return True

    def round(self, record, check, stopped, gone):
        try:
            self.destination(record, check, stopped)
            result = self.handle('run', stopped, check, gone)
        except (ConnectError, pc.Trouble):
            return 'I couldn’t verify the project and chat, so I stopped.'
        if not isinstance(result, projectcheck.Result):
            return result
        message = f'Round {check.number}: {result.report()}'
        if not result.fault or check.number >= 3 or stopped() or pc.others(self.host):
            return message

        def follow(receipt):
            with self.owner.lock:
                if not stopped():
                    self.pending = replace(check, receipt=receipt, number=check.number + 1, answered=False)

        try:
            self.owner.deliver(check.chat, f'Local preview: {result.fault}.', True, said=check.wish,
                               keep_closed=False, direct=True, cancelled=stopped,
                               recheck=lambda: self.destination(record, check, stopped), on_receipt=follow)
        except (ConnectError, pc.Trouble):
            return message.rstrip('.') + ' — I couldn’t verify the handoff.'
        # The agent, not the user, has the next move.
        return ''

    def handle(self, action, stopped, check=None, gone=None):
        record = self.last
        folder = self.folder(record)
        if record['app'] == 'newapp':
            import newapp
            import playtest
            app = newapp.known(self.host, folder)
            if not app:
                raise pc.Trouble('What I noted about that app is gone. I left its folder alone.')
            if action == 'where':
                last = app.past[-1][0] if app.past else app.about['wish']
                return f'{app.name}, in Projects, {folder.name}.\n{"Running now" if app.runs else "Not running"}. Last you wanted: {last[:160]}\nSay “open {app.name}”, or what should be different.'
            if action == 'why':
                got = newapp.guarded(self.host, lambda: newapp.change(self.host.terppilot, app, 'Why does it not work?')) or ('answer', f'I see nothing wrong with {app.name}.')
            else:
                got = newapp.guarded(self.host, lambda: newapp.again(self.host, app))
            return playtest.LocalResult(*got[:2])
        try:
            plan = projectrun.plan(folder, lambda child: self.owner.private_folder(record['app'], child))
        except (OSError, pc.Trouble) as e:
            issue = str(e) if isinstance(e, pc.Trouble) else 'I couldn’t read the project folder.'
            if check and isinstance(e, projectrun.BadStart):
                return projectcheck.Result(fault=e.observation)
            if action == 'where':
                return f'{folder.name} with {WRITERS[record["app"]]}.\nNo verified preview.\n{issue}'
            return issue
        if action != 'run':
            running = self.preview and self.preview.plan == plan and self.preview.ready()
            error = self.failure[1] if self.failure and self.failure[0] == plan else ''
            state = 'Running now' if running else 'No verified preview'
            next_step = 'Say “show me the preview”.' if running else error or 'Say “run my last project” to check it.'
            if action == 'why':
                return 'The preview is answering now.' if running else error or f'I found {plan.file.name}. {next_step}'
            return f'{folder.name} with {WRITERS[record["app"]]}.\n{state}: {plan.kind} in {plan.file.relative_to(folder)}.\n{next_step}'
        if not self.starting.acquire(blocking=False):
            return 'I’m already starting a preview.'
        try:
            return self.run(record, plan, stopped, check, gone)
        except (OSError, pc.Trouble) as e:
            message = str(e) if isinstance(e, pc.Trouble) else 'Windows couldn’t open the project.'
            if not stopped():
                self.failure = plan, message
            if check and isinstance(e, projectrun.BadStart):
                return projectcheck.Result(fault=e.observation)
            return message
        finally:
            self.starting.release()

    def run(self, record, plan, stopped, check, gone):
        preview = self.preview
        if check or not preview or preview.plan != plan or not preview.ready():
            what = f'Let TerpPilot run {record["name"]}, a {plan.kind}, on your PC'
            if check and plan.kind != 'Godot game':
                what += ' and test one interaction in a fresh local browser'
            if stopped():
                return 'Stopped.'
            previous = check.approved if check else None
            start = projectrun.pin(plan, previous.port if previous else '') if check and plan.command else None
            # A new folder was empty at build approval. Ask for its actual command
            # once it exists, then carry that answer only in the same repair chain.
            if not check or start and not (start.repeat and start == previous):
                if start:
                    what = f'TerpPilot checks {record["name"]} and starts it with: {start.line(short=True)}'
                    item = start.question(previous)
                else:
                    item = plan.question()
                if gone is None:
                    yes = self.host.approve(what, item)
                else:
                    yes = self.host.wanted(what, item, ask=what + '?', once=True, gone=gone)
                if not yes or stopped():
                    return 'I left the preview closed. Say “run my last project” when you’re ready.'
            if check and preview and preview.plan.file.parent == plan.file.parent:
                self.close()  # A supporting file can change without touching the start file.
            if start:
                self.destination(record, check, stopped)
            current = projectrun.plan(self.folder(record), lambda child: self.owner.private_folder(record['app'], child))
            if current != plan or start and projectrun.pin(current, start.port) != start:
                raise pc.Trouble('The start file changed. Please ask again.')
            if check:
                check.approved = start
            preview = projectrun.Preview(plan, alone=record['app'] == SELF)
            if start and start.port:
                preview.port = int(start.port)
            try:
                preview.start(stopped)
                with self.owner.lock:
                    if stopped():
                        return 'Stopped.'
                    self.folder(record)
                    self.close()
                    self.preview, self.failure = preview, None
            finally:
                if preview is not self.preview:
                    preview.close()
        if stopped() or record is not self.last:
            return 'Stopped.'
        if check and not preview.window:
            folder = self.folder(record)
            def cancelled():
                return stopped() or self.preview is not preview or self.folder(record) != folder
            result = projectcheck.inspect(preview, check.wish, cancelled)
            if not cancelled() and preview.ready():
                return result
            return 'I couldn’t verify the preview was still running.'
        window, url = preview.window, ''
        if not window:
            from pilot import Stop
            url = f'http://127.0.0.1:{preview.port}/'
            try:
                page = self.host.desktop.go(url)
            except (RuntimeError, Stop):
                return Outcome("unsure", f'The project answered on port {preview.port}, but I couldn’t open the browser.')
            if str(getattr(page, 'url', '')).rstrip('/') != url.rstrip('/'):
                return Outcome("unsure", f'The project answered on port {preview.port}, but I couldn’t verify its tab.')
            window = page.at['window_id']
        if loop := self.host.addons.get('playtest'):
            if stopped():
                return 'Stopped.'
            preview.handoff(loop, window, url)
        together = record['app'] != SELF and beside(self.host, window, stopped)
        if record['app'] == SELF:
            return f'{record["name"].replace("-", " ").capitalize()} is running.'
        project = record['name'].replace('-', ' ').capitalize()
        return f'“{project}” is running as a {plan.kind}' + (' beside Agents.' if together else ', but I couldn’t arrange both windows.')

    def close(self):
        self.was = gameseat.where(self.front) if self.shown and self.front else None
        if self.shown:
            self.shown.stop(kindly=.5)
        self.front = self.shown = None
        if self.preview:
            self.preview.close()
            self.preview = None
