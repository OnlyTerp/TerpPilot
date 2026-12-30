"""python lab/bothhalves.py v0.5.3.1 [TREE]

In the isolated Linux lab, compare both ends of a request. The planner,
shortcut grammars and add-ons are the build's. The desktop and brain are
scripted. Compare the operations (including arguments) at the service
boundary, not just the name of the first route. Also run real file orders
on disposable files: the right plan can still be refused at execution.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from types import SimpleNamespace as Box

LAB = Path(__file__).resolve().parent
# One line per stock part. A second example lets the same part run twice
# with different targets. Even a part with no shortcut needs a line.
ORDERS = '''
across copy this table
agenda what's on my calendar today
agents who finished and what changed
appbook open the command palette
backup show my backups
barsize make the bar bigger
before open the same thing as yesterday
bugmate explain this error
bulk go through this list
callnotes start taking meeting notes
captions turn on live captions
checkout check the checkout
chores turn on bluetooth
count count aloud
digits show numbers
draw draw a diagram of a bicycle
dwell turn on dwell clicking
ease make the mouse pointer bigger
engine rename this node to Spawner|rename this node to Floor
exactfile make a file called tea.txt
filework read report.pdf
fixit fix my sound
follow follow this tutorial
formcheck go to the first missing field
formfill next field|previous field
gamefeed connect counter strike
gaming turn on game mode
gather collect the first three pages
gdocs put 45 in C7|put 36 in B4
guide show me how to add a breakpoint
habits show my routines
handover I'm done
headings next heading|previous heading
hearsay replay the last part
hello good morning
inbox read my notifications
java turn on the java access bridge
jobs what was I doing
keys press control b|press control i
lesson list my lessons
listen read this aloud
lists add eggs to my shopping list|add milk to my shopping list
mailweb open the last one from the calendar team
media trim this video
meetings mute my microphone
memory remember that my dog is called Rex
menuing open the file menu
meter how much have I spent
narrate turn on narration
notices what have you noticed
obs stop streaming
office put 25 in B3|put 30 in A7
onair change my stream title to Frogs
pagelist open the third result in a new tab
papers what do my documents say about taxes
pdfform fill in this pdf
pickers save as report.txt on my desktop
pins show my sticky notes
playit play this video
playtest start a playtest
pointat click this
pointer move the mouse left
privacy go private
programs install Firefox|install Notepad++
quiz quiz me on this page
react click when it turns green
reader summarize this page
redpen check my spelling
renew update yourself
rest do the rest of the rows
results read the search results
retouch move the cursor to the start of the document
roblox rename the selected model to Spawner|rename the selected model to Goal
scrolls scroll the list down
servers list my servers
sift sort by price low to high
sitesearch search this site for apples|search this site for pears
skills list my skills
space find duplicate photos in the pictures folder
spelling spell that
strokes drag the mouse
styles show my styles
sums what is twelve plus seven|what is fifteen minus two
surf search this page for invoice|search this page for receipt
system show the desktop
tabkeeper new tab
teach watch what I do
teamchat who is waiting for me
trail go to the next page of results
tunes play some jazz
tweaks turn on dark mode
unhurried set hand speed to fast
veil hide this window
weather what's the weather in Paris|what's the weather in Berlin
webstate is this page still loading
windowing list the windows
workers how are the workers doing
'''
SAMPLES = dict(line.split(' ', 1) for line in ORDERS.strip().splitlines())
SAMPLES.update(timer='set a timer for ten minutes|set a timer for nine minutes',
               search='search for blue hats|search for red socks', sound='mute the sound|unmute the sound',
               files='move report.pdf from my downloads to my desktop|move photo.jpg from my downloads to my pictures',
               editor='add a comment above the damage function')
LANG = {
    'en': ('and', 'then', 'mute the sound', 'unmute the sound', 'if it is there', 'at five', 'but not Friday', 'what time is it?', 'because I need it', 'no, the other one'),
    'de': ('und', 'dann', 'Ton aus', 'Ton an', 'wenn es da ist', 'um fünf', 'aber nicht Freitag', 'wie spät ist es?', 'weil ich es brauche', 'nein, das andere'),
    'es': ('y', 'luego', 'silencia el sonido', 'activa el sonido', 'si está ahí', 'a las cinco', 'pero no el viernes', '¿qué hora es?', 'porque lo necesito', 'no, el otro'),
    'fr': ('et', 'puis', 'coupe le son', 'remets le son', 'si c’est là', 'à cinq heures', 'mais pas vendredi', 'quelle heure est-il ?', 'parce que j’en ai besoin', 'non, l’autre'),
    'pt': ('e', 'depois', 'silenciar o som', 'ativar o som', 'se estiver lá', 'às cinco', 'mas não sexta-feira', 'que horas são?', 'porque preciso disso', 'não, o outro'),
}
APPS = dict(engine='godot', roblox='robloxstudiobeta', editor='code', appbook='code', office='excel',
            obs='obs64', pickers='notepad', teamchat='discord', retouch='notepad')


def cases():
    for lang, (both, then, other, again, *tails) in LANG.items():
        for name, example in SAMPLES.items():
            a, _, b = example.partition('|')
            if lang != 'en':
                if name != 'sound':
                    continue
                a, b, other = other, again, {'de': 'öffne den Rechner', 'es': 'abre la calculadora', 'fr': 'ouvre la calculatrice', 'pt': 'abre a calculadora'}[lang]
            elif name == 'sound':
                other = 'set a timer for nine minutes'
            for (kind, tail), reverse, join in product(enumerate([other, b or a, *tails]), (False, True), (' '+both+' ', ' '+then+' ', ', ', '. ')):
                left, right = (tail, a) if reverse else (a, tail)
                yield lang, name, kind, left, right, left + join + right


class Asked(BaseException):
    pass


def worker():
    if os.environ.get('TERPPILOT_DATA') != str(Path.home() / 'data'):
        raise RuntimeError('needs a disposable profile')
    import windows
    windows.KNOWN['kernel32']['GetUserDefaultUILanguage'] = lambda: 0x409
    windows.KNOWN['user32']['GetMenuItemCount'] = lambda h: 0
    sys.path[:0] = [str(Path.cwd() / 'lab'), str(Path.cwd() / 'src')]
    import handsfree_guide_test as rig
    import injection_test as ui
    import door, gaming, host, parts, pilot, retouch, system, tongue, win32file

    def isolate(event, args):
        if event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'socket.connect', 'socket.bind'):
            raise RuntimeError(event)
    sys.addaudithook(isolate)
    missing = host.ADDONS.keys() - SAMPLES.keys()
    if missing:
        raise RuntimeError(f'No two-part example for {sorted(missing)}')
    win32file.FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
    win32file.FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
    places = {name: [Path.home() / name] for name in ('downloads', 'desktop', 'pictures', 'documents', 'music', 'videos', 'screenshots')}
    for (path,) in places.values():
        path.mkdir(exist_ok=True)
    system.places = lambda: places.copy()
    gaming.closed = lambda *a: None
    pilot.handover.above = lambda pid: False
    pilot.pc.covers = lambda hwnd: False
    retouch.Place = rig.Box
    start = threading.Thread.start
    def background(t):
        if isinstance(t, door.Hand) or getattr(t._target, '__module__', '') == 'concurrent.futures.thread':
            start(t)
    threading.Thread.start = background
    s = rig.Session()
    s.pending = s.by_phone = None
    h, desk = s.host, s.desktop
    setup = parts.read('none')
    setup['addons']['use'] = list(host.ADDONS)
    h.fill(h.addons, host.ADDONS, setup)
    if h.failed or set(parts.addons(host.ADDONS, setup)) != h.addons.keys():
        raise RuntimeError(h.failed or host.ADDONS.keys() - h.addons.keys())
    all_parts = h.addons
    desk.has = lambda name: name.lower() in ('calculator', 'notepad', 'discord')
    desk.running = lambda name: None
    desk.windows = lambda **kw: []
    desk.known = lambda hwnd: desk.now
    if 'meetings' in all_parts:
        all_parts['meetings'].busy = lambda: None
        all_parts['meetings'].windows = desk.windows
    if 'obs' in all_parts:
        all_parts['obs'].there = lambda: desk.now.app == 'obs64.exe'
        all_parts['obs'].reach = lambda: None
    if 'engine' in all_parts:
        import engine
        engine.project = lambda pid: ('godot', '/Garden', 'godot.exe') if desk.now.app == 'godot.exe' else None
        engine.editors = lambda *a: []
    if 'playtest' in all_parts:
        import playtest
        playtest.of_program = lambda pid: None

    # Stop at the first actual prompt. No round trip, no guessed 'brain'
    # just because a shortcut returned None. File checks below run the reply.
    def run_thread(t):
        if getattr(t._target, '__func__', None) is pilot.TerpPilot.think:
            raise Asked(t._args[0])
        background(t)
    threading.Thread.start = run_thread
    faults = []
    door.stumbled = lambda host, name, what, error: faults.append((name, what, repr(error)))

    def one(name, said):
        app = APPS.get(name)
        w = desk.now = (ui.Native if app else ui.Page)(ui.box('Search'), ui.button('File'), ui.box('Editor'),
                     title='Level - Garden - Godot Engine' if app == 'godot' else 'Shop', app=(app or 'chrome')+'.exe')
        w.hwnd, w.canvas, w.hasty, w.snapshot, w.doc = 7, False, False, False, None
        w.tabs = [] if app else rig.Page.tabs
        if name == 'mailweb':
            w.url = 'https://mail.google.com/mail/u/0/#inbox'
        w.which = lambda: 7
        w.find = lambda *a: None
        w.recent = w.read
        w.stir = lambda: None
        w.tree = w.describe()
        p = s.terppilot = pilot.TerpPilot(ui.Driver(w), ui.Brain([]), s.approve)
        p.host = h
        operations = []

        def serve(step, page):
            operations.append(step)
            p.steps.append(step)
            p.told = ['Recorded ' + step['do']]
            return Box(done=True, proof='read back')
        p.serve = serve
        p.services['timer'] = p.services['pc'] = lambda step, page: operations.append(step)
        p.act = lambda step, *a, **kw: operations.append(step)
        def later(hit, page, desktop, end, *a):
            operations.append([hit.kind, hit.value])
            return end('done', 'Recorded '+hit.kind, quick=True, proof=['seen'])
        p.later = later
        try:
            result = p.run(said, w, pilot.LOCAL_TURNS, desk)
            return result['status'], operations, result.get('say', '')
        except Asked as e:
            return 'brain' if json.dumps(said, ensure_ascii=False) in e.args[0] else 'partial', operations, ''

    rows, singles = [], {}
    for lang, name, kind, left, right, said in cases():
        if tongue.code != lang:
            tongue.use(lang)
            if tongue.code != lang:
                raise RuntimeError(tongue.WRONG)
        h.addons = {k: part for k, part in all_parts.items() if k == name or k == 'system' and name in ('files', 'papers')}
        for piece in (left, right):
            key = lang, name, piece
            if key not in singles:
                singles[key] = one(name, piece)
        status, ops, report = one(name, said)
        a, b = (singles[lang, name, piece][1] for piece in (left, right))
        complete = status == 'brain' and (not ops or a and ops == a and kind < 2) or status == 'done' and a and b and ops == a+b and kind < 2
        rows.append([bool(complete), status, ops, report])
    threading.Thread.start = start
    tongue.use('en')
    missed = [name for name, example in SAMPLES.items() if not singles['en', name, example.partition('|')[0]][1]]
    print(json.dumps(dict(rows=rows, parts=len(all_parts), faults=sorted(set(faults)), missed=missed, files=files(ui, places)), default=str))


def files(ui, places):
    """Use the real planner, proof and approval path, with disposable files."""
    src = places['downloads'][0] / 'report.pdf'
    dst = places['desktop'][0] / src.name
    order = 'Move report.pdf from my downloads to my desktop'
    results = {}
    for join in (' and ', ' and then ', ', then '):
        said = order + join + 'set a timer for 50 minutes'
        dst.unlink(missing_ok=True)
        src.write_bytes(b'report')
        steps = [dict(do='sys', act='file', n=1, how='move', to='desktop'), dict(do='timer', minutes=50)]
        class Plan(ui.Brain):
            def ask(self, *args, **kw):
                api = job.host.system
                api.files = Box(places=places, where=lambda name: places[name])
                api.noting = lambda *a, **kw: nullcontext([])
                api.carry = lambda a, b, *args, **kw: Path(a).rename(b)
                super().ask(*args, **kw)
        job = ui.Rig.__new__(ui.Rig)
        job.__init__(ui.Page(), steps, said, files=[str(src)], brain=Plan(steps))
        results[said] = [not src.exists() and dst.is_file() and dst.read_bytes() == b'report', job.did, job.asked, job.reply.get('say')]
    return results


def run(build):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(build).resolve()
        if not root.is_dir():
            ref = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options', build+'^{commit}'], text=True).strip()
            paths = ['src', 'VERSION', 'addons/build', 'addons/trace', 'addons/codefind', 'lab/here.py', 'lab/testpc.py', 'lab/injection_test.py', 'lab/handsfree_guide_test.py']
            tracked = subprocess.check_output(['git', 'ls-tree', '--name-only', ref, '--', *paths], text=True)
            with tempfile.TemporaryFile() as f:
                subprocess.run(['git', 'archive', ref, *tracked.splitlines()], stdout=f, check=True)
                f.seek(0)
                with tarfile.open(fileobj=f) as tree:
                    tree.extractall(tmp, filter='data')
            root = Path(tmp)
        env = dict(PATH=os.defpath, HOME=tmp, TMPDIR=tmp, TERPPILOT_DATA=str(Path(tmp)/'data'),
                   TERPPILOT_SETUP=str(Path(tmp)/'none.toml'), ELSEWHERE_HOME=tmp, PYTHONUTF8='1',
                   PYTHONPATH=str(LAB/'elsewhere'), OPENBLAS_NUM_THREADS='1', PYTHONHASHSEED='0')
        out = subprocess.check_output([sys.executable, '-B', __file__, '--worker'], cwd=root, env=env, text=True, timeout=115)
        return json.loads(out)


def main():
    now = time.monotonic()
    with ThreadPoolExecutor(2) as pool:
        old, new = pool.map(run, (sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else LAB.parent))
    loss = 0
    print('No single service step:', new['missed'])
    if old['faults'] or new['faults']:
        print('ERROR', old['faults'], new['faults'])
        loss += 1
    for case, was, got in zip(cases(), old['rows'], new['rows'], strict=True):
        if was[0] and not got[0]:
            print('LOSS', *case[:3], case[-1], was[1:], got[1:])
            loss += 1
    for said, was in old['files'].items():
        got = new['files'][said]
        print('FILE', said, was, got)
        if not was[0]:
            raise RuntimeError('Missing reference move')
        if not got[0]:
            loss += 1
    print(f"{new['parts']} parts, {len(new['rows'])} pairs, {sum(r[0] for r in old['rows'])} intact before, {sum(r[0] for r in new['rows'])} now; LOSS {loss}; {time.monotonic()-now:.1f}s")
    return int(bool(loss))


if __name__ == '__main__':
    if sys.argv[1:] == ['--worker']:
        worker()
    elif len(sys.argv) in (2, 3):
        sys.exit(main())
    else:
        sys.exit(__doc__)
