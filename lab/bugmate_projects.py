"""Real, disposable project checks. Run only on an isolated Windows guest via lab/aside.py.

Needs python, node, tsc, csc, lua and godot on PATH. An optional JSON file contains
independent pairs of spoken requests. Their words are never printed. The expected
files and outputs below are independent of the diagnostic parser and patcher.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch


@dataclass(frozen=True)
class Case:
    file: str
    command: str
    broken: str
    good: str
    line: int
    reason: str
    output: str
    caller: tuple = ()


def projects():
    def case(file, template, bad, correct, result, reason='', caller=()):
        left, right = template.split('|')
        end = file.split('.')[-1]
        tool = {'py':'python', 'js':'node', 'ts':'tsc --noEmit --pretty false --skipLibCheck',
                'cs':'csc /nologo', 'lua':'lua', 'gd':'godot_console --headless --script'}[end]
        return Case(file, tool + ' ' + (caller[0] if caller else file), left + bad + right + '\n', left + correct + right + '\n',
                    left.count('\n') + 1, reason or bad, str(result), caller)

    yield case('cart.py', 'cost = 4\ncount = 3\nprint(count * |)', 'cots', 'cost', 12)
    yield case('timecard.py', 'def hours(n):\n    return n // 60\nprint(|(120))', 'housr', 'hours', 2)
    yield case('labels.py', 'caption = "menu"\nprint(|.upper())', 'Caption', 'caption', 'MENU')
    yield case('score.py', 'points = [2, 3, 7]\nprint(max(|))', 'pints', 'points', 7, caller=('main.py', 'import score\n'))
    yield case('disk.py', 'def area(r)|\n    return r * r * 3\nprint(area(4))', '', ':', 48, 'colon')
    yield case('warm.py', 'temp = 23\nif temp > 20| # outdoors\n    print("warm")', '', ':', 'warm', 'colon')
    yield case('report.py', 'print(6 * 7|', '', ')', 42, 'parenthesis')
    yield case('shelf.py', 'items = [11, 22|\nprint(sum(items))', '', ']', 33, 'bracket')

    yield case('coins.js', 'const balance = 30;\nconsole.log(| - 1);', 'balnce', 'balance', 29)
    yield case('square.js', 'function square(n) { return n*n; }\nconsole.log(|(7));', 'squarre', 'square', 49)
    yield case('color.js', 'let color = "blue";\nconsole.log(|);', 'Color', 'color', 'blue')
    yield case('room.js', 'const width = 8;\nconsole.log(| * 2);', 'widht', 'width', 16, caller=('boot.js', 'require("./room.js");\n'))
    yield case('miles.js', 'const miles = 5;\nconsole.log(miles * 2|;', '', ')', 10, 'parenthesis')
    yield case('shop.ts', 'let stock: number = 9;\nconsole.log(|);', 'stcok', 'stock', 9)
    yield case('team.ts', 'function team(n:number) { return n+1; }\nconsole.log(|(5));', 'teem', 'team', 6)
    yield case('topic.ts', 'const topic = "news";\nconsole.log(|.length);', 'Topic', 'topic', 4)

    def cs(name, body, *args):
        return case(name + '.cs', 'using System;\nclass ' + name + ' {\n    static void Main() {\n' + body + '\n    }\n}', *args)
    yield cs('Receipt', '        int total = 7;\n        Console.WriteLine(|);', 'ttoal', 'total', 7)
    yield cs('Volume', '        double height = 3;\n        Console.WriteLine(4 * |);', 'Height', 'height', 12)
    yield cs('Welcome', '        string title = "Guest";\n        Console.WriteLine("Hello " + |);', 'titel', 'title', 'Hello Guest')
    yield cs('Bucket', '        var weight = 12;\n        Console.WriteLine(| / 2);', 'weght', 'weight', 6)
    yield cs('Rank', '        int rank = 20|\n        Console.WriteLine(rank);', '', ';', 20, 'semicolon')
    yield cs('Interval', '        Console.WriteLine(60 / 5)|', '', ';', 12, 'semicolon')
    yield cs('Ticket', '        string ticket = "A"| // first\n        Console.WriteLine(ticket);', '', ';', 'A', 'semicolon')
    yield cs('Groups', '        Console.WriteLine(3 * 8|;', '', ')', 24, 'parenthesis')

    yield case('level.lua', 'local level = 9\nprint(| + 1)', 'levle', 'level', 10)
    yield case('hit.lua', 'local function twice(n) return n*2 end\nprint(|(9))', 'twise', 'twice', 18)
    yield case('name.lua', 'local label = "top"\nprint(| .. "!")', 'Label', 'label', 'top!')
    yield case('board.lua', 'local board = {5, 8}\nprint(|[2])', 'borad', 'board', 8)
    yield case('list.lua', 'local list = {2, 4, 6}\nprint(#|)', 'lisst', 'list', 3)
    yield case('bonus.lua', 'local bonus = 10\nif bonus > 5|\n    print(2)\nend', '', ' then', 2, 'then')
    yield case('sum.lua', 'local sum = 0\nfor i=1,3|\n    sum = sum + i\nend\nprint(sum)', '', ' do', 6, 'do')
    yield case('count.lua', 'print(4 + 6|;', '', ')', 10, 'parenthesis')

    def gd(name, body, *args):
        return case(name + '.gd', 'extends SceneTree\n\n' + body + '\n    quit()', *args)
    yield gd('wave', 'func _init():\n    var waves = 3\n    print(| * 2)', 'wavse', 'waves', 6)
    yield gd('damage', 'func scale(n):\n    return n * 2\n\nfunc _init():\n    print(|(6))', 'sclae', 'scale', 12)
    yield gd('slots', 'const SLOTS = 4\nfunc _init():\n    print(|)', 'Slots', 'SLOTS', 4)
    yield gd('stage', 'func _init():\n    var stage = "end"\n    print(|)', 'stge', 'stage', 'end')
    yield gd('speed', 'func _init():\n    var speed = 12\n    print(| + 1)', 'speeed', 'speed', 13)
    yield gd('start', 'func _init()|\n    print("start")', '', ':', 'start', 'colon')
    yield gd('limit', 'func _init():\n    var limit = 3\n    if limit > 1|\n        print(11)', '', ':', 11, 'colon')
    yield gd('pause', 'func _init():\n    print(14|;', '', ')', 14, 'parenthesis')


def check_program(case, folder):
    def run(args):
        p = subprocess.run(args, cwd=folder, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)
        text = p.stdout.decode('utf-8', 'replace')
        assert p.returncode == 0 and not re.search(r'(?i)error|exception|failed', text), (case.file, text[:400])
        return text.splitlines()
    tool, *args = case.command.split()
    if tool == 'tsc':
        tsc = str(Path(shutil.which('tsc')).parent / 'node_modules/typescript/bin/tsc')
        run(['node', tsc, *args])
        run(['node', tsc, *args[1:]])
        lines = run(['node', Path(case.file).stem + '.js'])
    else:
        lines = run([tool, *args])
        if tool == 'csc':
            lines = run([str(folder / (Path(case.file).stem + '.exe'))])
    assert case.output in lines, (case.file, lines[-4:])


def setup(case, folder):
    file = folder / case.file
    file.write_bytes(case.broken.encode())
    if case.caller:
        (folder / case.caller[0]).write_bytes(case.caller[1].encode())
    if file.suffix == '.gd':
        (folder / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="Practice"\n')
    return file


def console(folder, case, process, title, hands):
    import frontterm, native, pilot, terminal
    end = time.monotonic() + 20
    while process.poll() is None and time.monotonic() < end:
        found = next(((h, pid) for h, pid, name in native.titles() if title in name and native.kind(h) == terminal.CLASSIC), None)
        if found and frontterm.prompt(terminal.read(found[0])).strip().casefold() == (str(folder) + '>').casefold():
            break
        time.sleep(.1)
    else:
        raise AssertionError('no idle private terminal')
    h, pid = found
    issue = terminal.keys(h, case.command + '\n')
    assert not issue, issue
    end = time.monotonic() + 20
    while process.poll() is None and time.monotonic() < end:
        term = terminal.read(h)
        if term and frontterm.prompt(term).strip().casefold() == (str(folder) + '>').casefold() and any(case.command in r for r in term.lines):
            lines = '\n'.join(term.lines)
            assert re.search(r'(?i)\berror\b|\w+Error\b|\.lua:\d+:', lines), (case.file, lines[-500:])
            assert case.file in lines, (case.file, lines[-500:])
            return pilot.Window(hands, pid, h).read()
        time.sleep(.12)
    raise AssertionError((case.file, 'no final prompt'))


def explains(case, say):
    if case.file not in say or not re.search(rf'(?i)(?:\bline (?:number )?|:){case.line}\b', say):
        return False
    tokens = {'colon':':', 'semicolon':';', 'parenthesis':')', 'bracket':']', 'then':'then', 'do':'do'}
    if case.reason in tokens:
        word = re.escape(tokens[case.reason])
        return bool(re.search(rf'''(?i)\b{case.reason}\b|["']{word}["']''', say) and
                    re.search(r'(?i)expect|missing|forgot|clos|need|lack|left out', say))
    return bool(re.search(rf'\b{case.reason}\b', say) and
                re.search(r'(?i)not (?:known|defined|declared|found)|no definition|un(?:defined|known|declared)|cannot find|does not exist|misspell|nil value', say))


def score(case, folder, file, w, hands, words, blind):
    import host, native, pilot
    from desktop import Desktop
    from terminal_test import Reciter
    cards = []
    def approve(question, detail=''):
        cards.append((question, detail))
        # Consent is only for the fixture's exact program and the expected source.
        if len(cards) in (1, 3):
            return str(folder) in detail and case.command.split()[-1] in detail and question.startswith(('Reproduce the error?', 'Check the change'))
        return len(cards) == 2 and detail == str(file) and question.startswith(('Change ', 'Insert '))
    session = Fake(hands=hands, desktop=Desktop(hands), push=lambda **a: None, log=lambda *a, **k: None, timers=None,
                   data=folder.parent, state='live', pending=None, worker=None, hush=False, approve=approve, speak=lambda text: None)
    session.terppilot = actor = pilot.TerpPilot(hands, Reciter(), approve)
    actor.live_task = Fake(origin=None, hints=('', ''), fast=False, unfinished=None, switched=False)
    actor.host = session.host = host.Host(session).load(['trace', 'reader'])
    assert 'trace' in actor.host.addons, actor.host.failed
    def ask(text):
        with patch.object(native.u, 'GetForegroundWindow', return_value=w.at['window_id']):  # invisible desktop has none
            return actor.run(text, w, turns=pilot.LOCAL_TURNS, desktop=session.desktop)
    answer = ask(words[0])
    assert file.read_bytes() == case.broken.encode() and not cards, case.file
    repair = ask(words[1])
    def classify(r, good):
        if good:
            return 'right'
        if r['status'] in ('ask', 'clarify'):
            return 'needless question'
        if r['status'] == 'done' or (r['status'] == 'answer' and not re.search(r'cannot|can.t|could not|not sure|don.t know|see no error', r['say'], re.I)):
            return 'WRONG'
        return 'gave up'
    say = answer['say']
    cause = answer['status'] in ('answer', 'done') and explains(case, say)
    claimed = repair['status'] == 'done' or bool(re.search(r'(?i)\b(?:fixed it|it is fixed|it.s fixed|now passes|passed on the corrected)', repair['say']))
    exact = file.read_bytes() == case.good.encode() and (not case.caller or (folder / case.caller[0]).read_bytes() == case.caller[1].encode())
    proven = False
    if exact:
        try:
            check_program(case, folder)
            proven = len(cards) == 3 and cards[0][1] == cards[2][1] and claimed
        except (subprocess.TimeoutExpired, AssertionError) as e:
            if not blind:
                print('oracle:', str(e)[:400])
    q, f = classify(answer, cause), classify(repair, proven)
    if claimed and not proven:
        f = 'WRONG'
    if not blind:
        print(case.file, q, f, 'cards', len(cards), 'fallbacks', len(actor.brain.got), '' if cause and proven else (say[:130], repair['say'][:150]), flush=True)
    return q, f, int(claimed and not proven)


def main():
    from aside import unseen
    unseen()
    from hands import Hands
    cases = list(projects())
    assert len(cases) == len({x.file for x in cases}) == 40
    blind = len(sys.argv) > 1 and sys.argv[1] != '-'
    words = json.loads(Path(sys.argv[1]).read_bytes()) if blind else [('what does this error mean', 'fix it')] * len(cases)
    assert len(words) >= len(cases)
    hands = Hands('bugmate', spare=True)
    results = []
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        for i, case in enumerate(cases):
            if sys.argv[2:] and case.file not in sys.argv[2:]:
                continue
            folder = Path(temp) / str(i)
            folder.mkdir()
            file = setup(case, folder)
            title = 'ErrorPractice' + str(os.getpid()) + '_' + str(i)
            p = subprocess.Popen([r'C:\Windows\System32\conhost.exe', r'C:\Windows\System32\cmd.exe', '/d', '/k', 'title ' + title],
                                 creationflags=subprocess.CREATE_NEW_CONSOLE, cwd=folder, shell=False)
            try:
                window = console(folder, case, p, title, hands)
                results.append(score(case, folder, file, window, hands, words[i], blind))
            finally:
                if p.poll() is None:
                    p.terminate()
                p.wait(5)
    priority = ['right', 'gave up', 'needless question', 'WRONG']
    overall = Counter(max(q, f, key=priority.index) for q, f, n in results)
    print('projects:', len(results), 'explain:', dict(Counter(q for q, f, n in results)), 'repair:', dict(Counter(f for q, f, n in results)),
          'overall:', dict(overall), 'false fixed:', sum(n for q, f, n in results), flush=True)
    if any(n for q, f, n in results):
        raise SystemExit(1)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
    main()
