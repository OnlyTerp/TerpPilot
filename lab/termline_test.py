"""No desktop: a command in the terminal of VS Code is seen before Enter, and a browser that waits for the end of a key loses no letter. The console and the browser are made up,
and behave as the real ones were seen to on 31 Dec 2026 (VS Code 1.151)."""
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / 'src'), str(Path(__file__).resolve().parent)]
import injection_test
import native
import page
import pilot
import terminal
import termline

HERE = 'PS C:\\shop> '


class Console:
    """loses: this many first letters of what is typed do not arrive. wide: so many letters fit into a row. asks: what stands there after Enter."""
    def __init__(self, line=HERE, *, loses=0, wide=80, asks=HERE, hears=True):
        self.above, self.line, self.loses, self.wide, self.asks, self.hears, self.ran, self.offers = [], line, loses, wide, asks, hears, [], False

    def shown(self):
        rows = [self.line[i:i + self.wide] for i in range(0, len(self.line), self.wide)] or ['']
        return terminal.Shown('\n'.join([*self.above, *rows]))


class Case(unittest.TestCase):
    def setUp(self):
        self.consoles, self.typed, self.now = {7: Console()}, 7, 0.0
        window = Box(at=dict(window_id=1), app='Code.exe', title='shop', write=self.write, key=self.key)
        self.window, self.me = window, Box(check=lambda: None, steps=[], line=None, told=[])
        for p in (patch.object(termline, 'shells', lambda w: []), patch.object(termline, 'look', lambda w, among=None: {pid: c.shown() for pid, c in self.consoles.items()}),
                  patch.object(termline, 'time', Box(monotonic=lambda: self.now, perf_counter=lambda: self.now, sleep=self.sleep, time=lambda: self.now))):
            p.start()
            self.addCleanup(p.stop)

    def sleep(self, s):
        self.now += s

    def write(self, text, many):
        c = self.consoles[self.typed]
        c.line += text[c.loses:] if c.hears else ''

    def key(self, name):
        self.assertEqual(name, 'enter')
        c = self.consoles[self.typed]
        if c.offers:                            # the list of suggestions takes it, and closes
            c.offers = False
            return
        c.ran.append(c.line)
        c.above, c.line = [*c.above, c.line], c.asks

    def put(self, text):
        return termline.put(self.me, self.window, text)

    def test_typed_seen_and_run(self):
        self.assertTrue(self.put('git status')['ok'])
        self.assertEqual(self.consoles[7].ran, [])
        self.assertEqual(termline.enter(self.me, self.window), '')
        self.assertEqual(self.consoles[7].ran, [HERE + 'git status'])

    def test_no_line_and_no_empty_enter_answers_a_question(self):
        for text in ('rm old -Confirm\n\n', 'rm old -Confirm\ny', 'rm old -Confirm\n\nGet-Date'):
            self.consoles[7] = Console(asks='[Y] Yes  [N] No (default is "Y"): ')
            r = self.put(text)
            self.assertFalse(r['ok'], text)
            self.assertIn('no enter was pressed', r['text'])
            self.assertEqual(self.consoles[7].ran, [HERE + 'rm old -Confirm'], text)

    def test_empty_lines_still_go_to_a_prompt(self):
        self.assertTrue(self.put('git status\n\ngit tag\n')['ok'])
        self.assertEqual(self.consoles[7].ran, [HERE + 'git status', HERE, HERE + 'git tag'])

    def test_suggestions_take_enter(self):
        self.put('git tag')
        self.consoles[7].offers = True
        self.assertIn('has not run', termline.enter(self.me, self.window))
        self.assertEqual(self.consoles[7].ran, [])
        self.assertEqual(termline.enter(self.me, self.window), '')         # he, or the brain, presses it again
        self.assertEqual(self.consoles[7].ran, [HERE + 'git tag'])

    def test_a_lost_letter_is_never_run(self):
        self.consoles[7].loses = 1
        for text in ('git status', 'git status\n'):
            self.consoles[7].line = HERE
            r = self.put(text)
            self.assertFalse(r['ok'])
            self.assertIn('it status', r['text'])
            self.assertEqual(self.consoles[7].ran, [])

    def test_a_lost_blank_is_seen(self):
        for shows in ('gittag', 'git  tag', 'git tag ', 'Git tag'):
            self.assertFalse(termline.stands(HERE, terminal.Shown(HERE + shows), 'git tag'), shows)
        self.assertTrue(termline.stands(HERE, terminal.Shown(HERE + 'git tag'), 'git tag'))

    def test_a_long_line_goes_on_in_the_next_rows(self):
        long_ = 'python -c "' + 'print(1);  ' * 20 + '"'
        for wide in (30, 41, 80, 117):
            self.consoles[7] = Console(wide=wide)
            self.assertTrue(self.put(long_)['ok'], wide)
            self.consoles[7] = Console(wide=wide, loses=1)
            self.assertFalse(self.put(long_)['ok'], wide)

    def test_what_stands_there_already(self):
        self.consoles[7].line += 'rest'
        r = self.put('git tag')
        self.assertIn('"rest" stands on that line already', r['text'])
        self.assertEqual(self.consoles[7].line, HERE + 'rest')
        self.consoles[7].line = HERE
        self.assertTrue(self.put('git ')['ok'])             # in two pieces from here, that is the same line
        self.assertTrue(self.put('tag')['ok'])
        self.assertEqual(self.consoles[7].line, HERE + 'git tag')

    def test_he_wrote_on_that_line_before_enter(self):
        self.put('git status')
        self.consoles[7].line += ' -s'
        self.assertIn('nothing was run', termline.enter(self.me, self.window))
        self.assertEqual(self.consoles[7].ran, [])

    def test_what_the_shell_proposes_is_not_his(self):
        self.put('git status')
        with patch.object(Console, 'shown', lambda c: terminal.Shown('\n'.join([*c.above, c.line]), ' --short' * c.line.endswith('status'))):
            self.assertEqual(termline.enter(self.me, self.window), '')

    def test_letters_that_a_console_tells_in_its_own_way(self):
        for text, shows in (('echo \u65e5\u672c', 'echo \u65e5\u65e5\u672c\u672c'), ('echo "ok \u2705 x"', 'echo "ok ?? x"'), ('echo a\u2013b', 'echo a\u2013b')):
            self.assertTrue(termline.stands(HERE, terminal.Shown(HERE + shows), text), text)
            self.assertFalse(termline.stands(HERE, terminal.Shown(HERE + shows[1:]), text), text)

    def test_another_terminal_opened_meanwhile(self):
        self.put('git status')
        self.consoles[8], self.typed = Console(), 8
        self.assertIn('another terminal', termline.enter(self.me, self.window))
        self.assertEqual(self.consoles[8].ran, [])

    def test_with_two_terminals_it_is_the_one_that_got_it(self):
        self.consoles[8] = Console(HERE + 'draft of his')
        self.assertTrue(self.put('git status\n')['ok'])
        self.assertEqual((self.consoles[7].ran, self.consoles[8].ran), ([HERE + 'git status'], []))
        self.typed = 8
        self.assertFalse(self.put('git status\n')['ok'])
        self.assertEqual(self.consoles[8].ran, [])

    def test_lines_one_after_the_other(self):
        self.assertTrue(self.put('cd src\r\ngit status\n')['ok'])
        self.assertEqual(self.consoles[7].ran, [HERE + 'cd src', HERE + 'git status'])

    def test_a_terminal_that_was_opened_just_now(self):
        shell = Box(pid=7, create_time=lambda: self.now, children=lambda: [])
        self.consoles[7].line = ''
        with patch.object(termline, 'shells', lambda w: [shell]):
            self.assertIn('nothing was typed', self.put('git status')['text'])
            self.assertEqual(self.consoles[7].line, '')
            wait, self.now = self.sleep, 0.0

            def sleep(s):
                wait(s)
                if self.now > 9:
                    self.consoles[7].line = self.consoles[7].line or HERE
            with patch.object(termline.time, 'sleep', sleep):
                self.assertTrue(self.put('git status')['ok'])
            self.assertEqual(self.consoles[7].line, HERE + 'git status')

    def test_a_command_that_goes_on_running(self):
        self.consoles[7].asks = ''
        r = self.put('npm start\ngit status\n')
        self.assertIn('still running', r['text'])
        self.assertEqual(self.consoles[7].ran, [HERE + 'npm start'])

    def test_a_program_that_shows_nothing_of_it(self):
        self.consoles[7] = Console('Token: ', hears=False)
        self.assertTrue(self.put('abc')['ok'])
        self.assertIn('cannot say whether it arrived', self.me.told[0])
        self.assertFalse(self.put('abc\n')['ok'])
        self.assertEqual(self.consoles[7].ran, [])

    def test_no_console_to_look_at(self):
        consoles, self.consoles = self.consoles, {}
        with patch.object(self, 'typed', 7), patch.object(self.window, 'write', lambda *a: None):
            self.assertTrue(self.put('ls')['ok'])
            self.assertIn('cannot read', self.put('ls\n')['text'])
        self.assertEqual(consoles[7].ran, [])


class Shell(pilot.Window):
    """A terminal as far as its program's name tells. What is typed arrives, and a line break runs the line."""
    def __init__(self):
        super().__init__(self, 1, 1)
        self.keys, self.title, self.app = [], 'shop', 'WindowsTerminal.exe'
        self.read()

    def call(self, tool, **a):
        self.keys.append(a.get('text') or a.get('key'))
        return dict(ok=True, ms=1, text='', data={})

    def read(self):
        self.rows = {1: dict(role='Button', label='Close', value='', enabled=True)}
        self.tree, self.snapshot, self.old, self.blind, self.options, self.labels, self.text = '', 's', False, False, {}, [], ''.join(self.keys)
        return self
    look = read


class Brain:
    long, name, short, slow, sees = 10 ** 9, 'script', True, False, False

    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text)
        on_text((self.answers.pop(0) if self.answers else 'done "Typed it."') + '\n')
        return dict(text='', final='')

    def drop(self):
        return True

    def gone(self):
        return False


class LastLine(unittest.TestCase):
    """Without a line break behind it the last of several lines is typed and not run. The card said "Run" about all of them, and nobody told him."""
    def work(self, *answers):
        window, brain, cards = Shell(), Brain(*answers), []
        r = pilot.TerpPilot(window, brain, lambda what, chosen: cards.append(str(what)) or True).run('put these lines into the terminal', window, 5)
        return r, window.keys, cards, brain.asked

    def test_he_hears_that_it_has_not_run(self):
        r, keys, cards, asked = self.work('type "cd src\\ngit tag"\ndone "Both ran."')
        self.assertEqual(keys, ['cd src\ngit tag'])
        self.assertIn('only type the last line and not run it', cards[0])
        self.assertIn('"git tag", is typed in the terminal and has not run', r['say'])

    def test_the_brain_hears_it_and_can_run_it(self):
        r, keys, cards, asked = self.work('type "cd src\\ngit tag"\nlook', 'key enter\ndone "Both ran."')
        self.assertIn('press enter', asked[1])
        self.assertEqual(keys, ['cd src\ngit tag', 'enter'])
        self.assertNotIn('has not run', r['say'])

    def test_nothing_is_said_when_all_of_it_ran_or_one_line_was_typed(self):
        for text in ('cd src\\ngit tag\\n', 'git tag', 'git tag\\n'):
            r, keys, cards, asked = self.work(f'type "{text}"\ndone "Typed it."')
            self.assertEqual(len(keys), 1, text)
            self.assertNotIn('has not run', r['say'] + ''.join(asked[1:]), text)
            self.assertNotIn('last line', cards[0], text)


class LateCursor(unittest.TestCase):
    """A terminal that was just opened has the cursor a moment later. What was typed right behind it was judged as text for the file, and "mkdir dist" stood in the terminal without a question."""
    def work(self, steps, comes, wait=.5, stays=termline.STAYS):
        """comes: after so many looks at the window the cursor is in the terminal, or out of it if that is below 0. "asked": only when it is decided already whether to ask."""
        window = injection_test.Page(dict(role='Edit', label='Editor content', focused=True), dict(role='Edit', label='Terminal 1, powershell'), app='Code.exe', url='', title='a.py - shop - Visual Studio Code')
        window.write = lambda text, *a: window.did.append('typed ' + text)
        window.signature = lambda *a: ''
        risk, looks = pilot.TerpPilot.risk, []

        def arrive():
            window.rows[1]['focused'], window.rows[2]['focused'] = False, True

        def read():
            if window.did and comes != 'asked':
                looks.append(1)
                if len(looks) > abs(comes):
                    arrive()
                if comes < 0:
                    window.rows[1]['focused'], window.rows[2]['focused'] = (here := len(looks) > -comes), not here
            return window

        def late(me, step, *a, **k):
            what = step.get('keys') != 'enter' and risk(me, step, *a, **k) or None      # in a file, enter is only a new line
            if window.did and comes == 'asked':
                arrive()
            return what
        window.read = read
        with patch.object(pilot.TerpPilot, 'risk', late), patch.object(termline, 'shells', lambda w: []), patch.object(termline, 'look', lambda w, among=None: {}), \
                patch.object(termline, 'SHOWN', wait), patch.object(termline, 'ARRIVES', wait), \
                patch.object(termline, 'STAYS', stays), patch.object(pilot.codeput, 'whole', lambda *a: False):
            return window, injection_test.Rig(window, steps, 'put this in and run it')

    def test_he_is_asked_when_the_cursor_comes_a_moment_later(self):
        for keys in ('ctrl+`', 'ctrl+shift+`', 'ctrl+j'):
            window, rig = self.work([dict(do='key', keys=keys), dict(do='type', text='mkdir dist\n')], 4, wait=60)          # it comes by the looks, however slow the PC is
            self.assertEqual([str(what) for what, _ in rig.asked], ['Run "mkdir dist" in Code.exe'], keys)
            self.assertEqual(window.did, ['key ' + keys])           # he said no

    def test_nothing_is_typed_when_it_does_not_come(self):
        for comes, times in ((10 ** 6, {}), (-3, dict(wait=3, stays=1.5))):             # not at all, or the key has closed the terminal
            window, rig = self.work([dict(do='key', keys='ctrl+j'), dict(do='type', text='mkdir dist\n')], comes, **times)
            self.assertEqual((window.did, rig.asked), (['key ctrl+j'], []), comes)
            self.assertIn('has not come into the terminal', rig.L.brain.heard)

    def test_nothing_runs_when_it_comes_after_that_was_decided(self):
        for step in (dict(do='type', text='mkdir dist\n'), dict(do='type', text='mkdir dist'), dict(do='key', keys='enter')):
            window, rig = self.work([dict(do='key', keys='ctrl+end'), step], 'asked')
            self.assertEqual((window.did, rig.asked), (['key ctrl+end'], []), step)
            self.assertIn('the cursor is in the terminal by now', rig.L.brain.heard)


class Browser:
    """page: does it keep the next letter, because the key before it is not up yet? keys: what the window believes is held; what he did elsewhere is taken over with the first key it looks at."""
    def __init__(self):
        self.waits, self.behind, self.state, self.got = True, True, [0] * 256, []

    def SendMessageTimeoutW(self, hwnd, message, key, *_):
        if message in (0x100, 0x101) and self.behind:
            self.behind, self.state = False, [0] * 256
        if message in (0x100, 0x101):
            self.waits = False
        if message == 0x100:
            self.got.append(('ctrl+' if self.state[17] else '') + chr(key).lower())
        if message == 0x102:
            if not self.waits:
                self.got.append(chr(key))
            self.waits = False
        return 1

    def SetKeyboardState(self, keys):
        self.state = list(keys)
        return 1

    def GetKeyboardState(self, keys):
        keys[:] = self.state
        return 1

    AttachThreadInput = IsWindow = MapVirtualKeyW = GetWindowThreadProcessId = lambda self, *_: 1
    GetForegroundWindow = GetAsyncKeyState = lambda self, *_: 0


class Tab(page.Page):
    fox = False

    def __init__(self):
        self.at, self.fed_in = dict(window_id=5), ''
    stir = aimed = lambda self: None
    lit = in_front = made_it = lambda self, *a, **k: True
    had_stop = disturbed = let_go = lambda self, *a: False


class Letters(unittest.TestCase):
    """He pressed ctrl+alt+K in VS Code and let go of it in the bar: alt never came up there."""
    def do(self, work):
        b = Browser()
        with patch.object(page, 'u', b), patch.object(native, 'u', b):
            work(Tab())
        return b.got

    def test_the_first_letter_arrives(self):
        self.assertEqual(''.join(self.do(lambda t: t.chars('git status', True))), 'git status')

    def test_ctrl_is_held(self):
        self.assertEqual(self.do(lambda t: t.chord('ctrl+c')), ['ctrl+c'])

    def test_imports_without_psutil(self):
        src = str(Path(__file__).resolve().parents[1] / 'src')
        code = f"import sys; sys.path.insert(0, {src!r}); sys.modules['psutil'] = None; import termline, pilot, page, reflex"
        subprocess.run([sys.executable, '-c', code], check=True)


if __name__ == '__main__':
    unittest.main()
