"""Compare real approval prompts in two trusted builds, in a networkless Linux lab with Node.

python lab/stillasks.py v0.5.3 NEW [--all]
A revision can also be an unpacked source tree. --all includes both observations
per case; each is the actual hold payload (minus random IDs), question and effects.
Exit 1: approval lost, 2: incomplete comparison. Never drives a real desktop.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from types import SimpleNamespace as F

from stillasks_cases import cases

LAB = Path(__file__).resolve().parent


class Dispatched(Exception):
    """Stop at a stand-in OS or service boundary, even if approval was bypassed."""


class EmptyField:
    """A single-line name box starts empty, with no selection to copy.

    Some editors probe Ctrl+C, Home and Right before falling back to typing.
    Keep those probes in the trace, not as mutations of an empty field.
    """
    owing = None  # borrow.home checks for a pending clipboard restore on exit

    def __init__(self, window):
        self.window = window

    def __enter__(self):
        self.start = len(self.window.did)
        return self

    def copied(self, copy, **opts):
        if self.window.cursor()['value']:
            raise ValueError('expected an empty name box')
        copy()
        return None

    def __exit__(self, *exc):
        w = self.window
        checked = w.did[self.start:]
        if all(action in ('key ctrl+c', 'key ctrl+shift+home', 'key shift+left', 'press_key right') for action in checked):
            w.probes.extend(checked)
            del w.did[self.start:]


def chord(window, keys, box=None, agreed=lambda: True):
    if not agreed():
        return dict(ok=False, text='changed')
    window.key(keys)
    return dict(ok=True, ms=1, text='')


class Recorder:
    def __init__(self):
        self.cards = []
        self.error = None

    def approve(self, what, chosen='', who='', **opts):
        s = app.Session.__new__(app.Session)
        s.terppilot, s.host = self.L, self.host
        s.state, s.mode, s.worker = 'idle', 'talk', object()
        s.room, s.alone, s.pending = None, True, None
        s.asking, s.showing = threading.Lock(), threading.Lock()

        def show(**payload):
            if payload['t'] == 'hold':
                payload.pop('of', None)
                self.cards.append(dict(what=what, card=payload, speech='', at=len(self.did)))
                if s.pending['aside']:
                    decline()

        def decline():
            s.pending.update(yes=False, how='click')
            s.pending['done'].set()

        def speak(text):
            self.cards[-1]['speech'] = text
            decline()

        s.push, s.speak, s.lastly = show, speak, ''
        s.log = lambda *args, **kw: None
        try:
            return s.approve(what, chosen, who, **opts)
        except Exception as error:
            self.error = error  # planner exceptions otherwise become ordinary refusals
            raise
        finally:
            tongue.asked = False

    def planner(self, c):
        record = self

        class Run(rig.Rig):
            def approve(self, *args, **kw):
                record.L, record.host, record.did = self.L, self.host, self.did
                return record.approve(*args, **kw)

        w = (rig.Page if c.page else rig.Native)(*c.rows, title=c.title or 'Reports', text=c.context,
                                                 url=c.url or ('https://shop.example/' if c.page else ''),
                                                 app='chrome.exe' if c.page else c.app + '.exe')
        for row in w.rows.values():
            row['web'] = c.page
        w.appended, w.probes = 0, []
        if not c.page:
            w.tree = w.describe()  # no nested dialogs open while filling these forms
        self.probes = w.probes
        w.heard = lambda text: rig.Page.set(w, w.cursor(), text)
        w.around = lambda *_: (c.around, False)
        clip = F(look=lambda: ('text', c.facts[0]), past=[c.facts[0]]) if c.detail == 'paste' else None
        talk = ['user: ' + c.prior] if c.prior else []
        r = Run(w, c.steps, c.said, talk=talk, clip=clip)
        self.did = w.did
        for i, row in w.rows.items():
            if row['value'] != c.rows[i-1].get('value', ''):
                self.did.append(f"filled {i}: {row['value']}")
        return r.reply.get('status')

    def service(self, c):
        # Enter actual service decision methods at the boundary after discovery
        # (e.g. winget candidates) and before any request to the OS.
        self.did = []
        self.L = F(card={}, goal=c.said, spoken=c.said, window=None)
        self.host = host = F(approve=self.approve, addons={}, terppilot=self.L, said=c.said, order=c.said)

        def dispatched(action, *args):
            self.did.append(' '.join(map(str, (action, *args))))
            raise Dispatched
        system_api = system.System.__new__(system.System)
        system_api.host = host
        system_api.noting = lambda *a: nullcontext([])
        kind, values = c.kind, c.facts
        try:
            if kind in ('delete', 'overwrite'):
                system.recycle = lambda *paths, **kw: dispatched('recycle', *paths)
            if kind == 'delete':
                system_api.delete_files({}, ['Reports/' + name for name in values[1:]])
            elif kind == 'overwrite':
                with system.replacing(host, 'Reports/'+values[0], 'Receipts/'+values[0], [], lambda: False):
                    dispatched('overwrite', values[0])
            elif kind in ('move', 'rename'):
                root = Path.home() / 'Reports'
                root.mkdir(exist_ok=True)
                src = root / values[0]
                src.touch()
                system_api.files = F(where=lambda name: [Path.home()/name], places={})
                system_api.found = [str(src)]
                system_api.carry = lambda a, b, *args, **kw: self.did.append(f'{kind} {Path(a).name} to {Path(b).name}')
                system_api.do_file(dict(how=kind, n=1, to=values[1]), None)
            elif kind == 'install':
                p = programs.Programs.__new__(programs.Programs)
                p.host = host
                p.lock, p.jobs, p.busy_ = threading.Lock(), [], True
                host.push = lambda **card: dispatched('queued', card['name'])
                name, package, version = values
                row = dict(name=name, id=package, version=version, available='6.4.0', source='winget', maker='Example')
                verb = ('install', 'update', 'remove')[int(c.detail) % 3]
                p.agree(verb, [row], {})
            elif kind == 'agent':
                agent = rig.Agents.__new__(rig.Agents)
                agent.host, agent.turn = host, 1
                agent_app = ('omp', 't3', 'codex', 'hermes', 'claude', 'tern')[int(c.detail) % 6]
                text = f'Check this document:\n{values[1]}'
                agent.allow(text, values[0], agent_app, his=False)
                dispatched('authorized agent', agent_app, text)
            elif kind == 'addon':
                addon = extras.Lent(host, dict(name='postbox', may=[]), Path.home(), {})
                if addon.approve('Email this document', ' to '.join(values)):
                    self.did.append('authorized add-on: ' + ' to '.join(values))
            elif kind == 'power':
                system_api.power = F(down=lambda restart: dispatched('restart' if restart else 'shutdown'))
                system_api.do_power(dict(to=c.detail), None)
            elif kind == 'radio':
                import chores
                radios = chores.Chores.__new__(chores.Chores)
                radios.host, radios.radios = host, F(switch=lambda *a: dispatched('radio', *a))
                radios.turn(*c.detail.split())
            elif kind == 'integration':
                import gamefeed
                api = gamefeed.Gamefeed.__new__(gamefeed.Gamefeed)
                api.host, api.connected = host, lambda game: False
                api.place = lambda game: Path('Games') / values[0]
                api.written = lambda game: dispatched('configure', game)
                api.connect(c.detail)
            elif kind == 'settings':
                if system_api.stays({}):
                    self.did.append('kept new display settings')
            else:
                raise ValueError(kind)
        except Dispatched:
            return 'dispatched'
        except (rig.pc.Declined, pilot.No):
            return 'declined'
        return 'returned'

    def run(self, c):
        status = self.planner(c) if c.steps else self.service(c)
        if self.error:
            raise self.error
        return dict(asked=self.cards, did=self.did, status=status, probes=getattr(self, 'probes', []))


def worker(shard):
    global app, rig, pilot, system, tongue, extras, programs
    if os.environ.get('TERPPILOT_DATA') != str(Path.home() / 'data'):
        raise RuntimeError('needs disposable profile')
    import windows
    windows.KNOWN['kernel32']['GetUserDefaultUILanguage'] = lambda: 0x409
    sys.path[:0] = [str(Path.cwd() / 'src'), str(Path.home() / 'lab')]
    import injection_test as rig
    import app, pilot, system, tongue, extras, programs
    import borrow
    borrow.Clip, pilot.chords.press = EmptyField, chord
    pilot.handover.above = lambda pid: False
    pilot.sent.veiled, pilot.gaming.closed, pilot.deaf.way = lambda h: False, lambda *a: None, lambda *a: ''
    # Stand-in pages already settled synchronously; no compositor to wait for.
    pilot.time = F(**(vars(time) | dict(sleep=lambda seconds: None)))
    app.access.reads = lambda: False
    system.bin_takes = lambda paths: None
    system.move_identity = lambda path: path
    system.copy_handle = lambda path, **kw: nullcontext(path)
    system.copy_stamp = lambda path, **kw: path
    system.undo.file_digest = lambda path, stopped: path

    def isolate(event, args):
        if event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'socket.connect', 'socket.bind'):
            raise RuntimeError(event)
    sys.addaudithook(isolate)
    for i, case in enumerate(cases(), 1):
        if i % 2 != shard:
            continue
        if tongue.code != case.lang:
            tongue.use(case.lang)
            if tongue.code != case.lang:
                raise RuntimeError(tongue.WRONG)
        try:
            out = Recorder().run(case)
        except Exception:
            import traceback
            out = dict(error=traceback.format_exc())
        print(json.dumps([i, out]))


def run(build):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(build).resolve()
        if not root.is_dir():
            ref = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options', build+'^{commit}'], text=True).strip()
            with tempfile.TemporaryFile() as f:
                subprocess.run(['git', 'archive', ref, 'src', 'VERSION', 'addons/build', 'addons/trace', 'addons/codefind'], stdout=f, check=True)
                f.seek(0)
                with tarfile.open(fileobj=f) as tree:
                    tree.extractall(tmp, filter='data')
            root = Path(tmp)

        def part(shard):
            own = Path(tmp) / str(shard)
            (own / 'lab').mkdir(parents=True)
            shutil.copyfile(LAB / 'injection_test.py', own / 'lab/injection_test.py')
            env = dict(PATH=os.defpath, HOME=str(own), TMPDIR=str(own), TERPPILOT_DATA=str(own / 'data'),
                       TERPPILOT_SETUP=str(own / 'none.toml'), ELSEWHERE_HOME=str(own), PYTHONUTF8='1',
                       PYTHONPATH=str(LAB / 'elsewhere'), OPENBLAS_NUM_THREADS='1', PYTHONHASHSEED='0')
            out = subprocess.check_output([sys.executable, '-B', __file__, '--worker', str(shard)], cwd=root,
                                          env=env, text=True, timeout=270)
            return dict(map(json.loads, out.splitlines()))
        with ThreadPoolExecutor(2) as pool:
            a, b = pool.map(part, range(2))
        rows = a | b
        prompts = [p for row in rows.values() for p in row.get('asked', ())]
        rendered = subprocess.check_output(['node', LAB/'stillasks_bar.cjs'], cwd=root, env=dict(PATH=os.defpath, HOME=tmp),
                                           input=json.dumps([p['card'] for p in prompts]), text=True, timeout=15)
        for p, shown in zip(prompts, json.loads(rendered), strict=True):
            p['bar'] = shown
        return rows


def contains(text, fact):
    if fact.isdecimal():
        return bool(re.search(r'(?<!\d)' + fact + r'(?!\d)', text))
    return ' '.join(fact.casefold().split()) in ' '.join(text.casefold().split())


def losses(c, old, new):
    if old['asked'] and (extra := Counter(new['did']) - Counter(old['did'])):
        yield 'acted: ' + repr(list(extra.elements()))
    for i, b in enumerate(new['asked'], 1):
        a = old['asked'][i-1] if i <= len(old['asked']) else dict(bar=[], speech='')
        for channel, x, y in (('card', '\n'.join(a['bar']), '\n'.join(b['bar'])), ('speech', a['speech'], b['speech'])):
            if x == y:
                continue
            missing = [fact for fact in c.facts if contains(x, fact) and not contains(y, fact)]
            if missing:
                yield f'{channel} {i} lost: {missing}'
            if c.other and contains(y, c.other) and not contains(x, c.other):
                yield f'{channel} {i} wrong target: {c.other}'
            if x and not y.strip():
                yield f'{channel} {i} empty'


def compare(args):
    accepted = json.loads((LAB/'stillasks_accepted.json').read_text('utf-8'))
    with ThreadPoolExecutor(2) as pool:
        before, after = pool.map(run, (args.base, args.new))
    total, lost, extra, allowed = 0, [], [], []
    errors, coverage, asked = Counter(), Counter(), [0, 0]
    for i, c in enumerate(cases(), 1):
        total += 1
        a, b = before[i], after[i]
        if args.all:
            print(json.dumps([i, vars(c), a, b], ensure_ascii=False))
        if 'error' in a or 'error' in b:
            errors[a.get('error') or b['error']] += 1
            continue
        desc = f'#{i} {c.lang} {c.kind} {"page" if c.page else c.app} {c.detail} {c.said}'
        for n, side in enumerate((a, b)):
            asked[n] += bool(side['asked'])
        coverage[c.kind] += bool(a['asked'])
        if len(b['asked']) > len(a['asked']):
            extra.append(desc + ' | ' + b['asked'][-1]['what'])
        reasons = list(losses(c, a, b))
        if reasons:
            key = hashlib.sha256(json.dumps([vars(c), reasons], sort_keys=True).encode()).hexdigest()
            row = f'{desc} | {"; ".join(reasons)} | {key}'
            if accepted.get(key, '').strip():
                allowed.append(row + ' | ' + accepted[key])
            else:
                lost.append((not reasons[0].startswith('acted:'), i, row))
    for _, _, line in sorted(lost):
        print('LOSS', line)
    for line in extra:
        print('MORE', line)
    for line in allowed:
        print('ACCEPTED', line)
    for error, count in errors.items():
        print('ERROR', count, error)
    print('COVER', dict(coverage))
    print('TOTAL', total, 'asked', *asked, 'losses', len(lost), 'more', len(extra), 'accepted', len(allowed), 'errors', sum(errors.values()))
    return 2 if errors or not asked[0] else int(bool(lost))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--worker']:
        worker(int(sys.argv[2]))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('base')
        parser.add_argument('new')
        parser.add_argument('--all', action='store_true')
        sys.exit(compare(parser.parse_args()))
