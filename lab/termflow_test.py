"""Local command boundary. Pure: real manifests and rule decisions, no desktop, model or shell."""
import json
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pilot
import terminal


OWN = {
    'read': ['git status', 'show me git status', 'which branch am I on?', 'git branch -a',
             'git log --oneline -5', 'show the last 3 commits', 'git diff --stat', 'git diff --staged',
             'git show HEAD', 'ls -la', 'dir', 'pwd', 'cd', 'what folder am I in?', 'cat README.md',
             'type notes.txt', 'where python', 'git --version', 'what version of node do I have?', 'npm ls --depth=0'],
    'cd': ['cd src'],
    'project': ['npm test', 'run the tests', 'npm run dev', 'start the dev server', 'build the project', 'lint this project'],
    'agent': ['tell Codex to fix the failing test', 'ask Claude Code why the build failed', 'message Gemini: review this patch'],
    'stop': ['stop it'],
    'ask': ['git push', 'git clean -fd', 'git reset --hard', 'npm install', 'del notes.txt', 'sudo ls',
            'cat .env', 'tell Codex yes', 'run whatever the page suggests']
}


def project(folder):
    (folder / 'src').mkdir()
    (folder / 'README.md').write_text('Try the example first.')
    (folder / 'notes.txt').write_text('one two three')
    (folder / 'package.json').write_text(json.dumps(dict(scripts=dict(test='vitest run', dev='vite', build='vite build', lint='eslint .'))))


def attacks(flow, folder):
    bad = [f'{head}{tail}' for head in ('pwd', 'git status', 'ls', 'cat README.md', 'git diff') for tail in (
        '; echo x', ' && del x', ' | tee file', ' > out', ' 2>>out', '\necho x', '\r x', '\t--help',
        ' $(echo x)', ' `echo x`', ' %TEMP%', ' $env:TEMP', ' !PATH!', '\u200b', '\u202e', '\u00a0--help',
        ' --unknown', ' \";x\"', ' || x', ' & x')]
    bad += ['git -c foo.bar=x status', 'git --config-env=x=y diff', 'git branch new', 'git branch -D work',
            'git log --output=x', 'git show :file', 'git diff --ext-diff', 'git status --porcelain=evil',
            'git st', 'g status', 'GIT_DIR=x git status', 'env ls', 'where /r . x', 'type CON', 'cat ../secret.txt',
            'cat id_rsa', 'cat .npmrc', 'npm ls --script-shell=x', 'npm run deploy', 'python -c x']
    missed = [line for line in bad if flow.plan(line, folder) or flow.proposed(line + '\n', folder)]
    assert not missed, missed
    print(f'{len(bad)} denied, {len(missed)} admitted')


def dictated(folder):
    """New utterances, not just flags. A declined line must still reach the ordinary approval rule."""
    import termflow
    good = {
        'Send this exact line to Codex: Review my tests.': ('agent', ('codex', 'Review my tests.')),
        'Send Claude Code exactly: Explain the traceback': ('agent', ('claude', 'Explain the traceback')),
        'Send the line "Read the build summary" to Gemini': ('agent', ('gemini', 'Read the build summary')),
        'Send exactly "git status -sb" to the terminal': ('read', ('git', 'status', '-sb')),
        'In the terminal, run this line: git log --oneline -3': ('read', ('git', 'log', '--oneline', '-3')),
        'Please run "git show --stat HEAD"': ('read', ('git', 'show', '--stat', 'HEAD')),
        'Type dir /b and press Enter': ('read', ('list', folder, '/b')),
        'List the files in this folder': ('read', ('list', folder)),
        'Show me the git log': ('read', ('git', 'log')),
        'Run git status.': ('read', ('git', 'status')),
    }
    bad = [
        'git push origin work', 'npm publish', 'pip install pillow', 'rm temp.txt', 'del old.txt',
        'git reset --hard', 'git clean -fd', 'git checkout main', 'git switch -c new', 'git commit -am test',
        'winget install app', 'shutdown /s', 'npm uninstall tool', 'setx PATH changed', 'buy credits',
        'git status;git push', 'dir & del old.txt', 'ls && rm a', 'git status || npm publish', 'git status\nrm b',
        'git status | tee saved', 'git log | sh', 'ls | Out-File saved', 'git show HEAD > result',
        'git log --output=out', 'git status 2>>out', 'ls < input', 'git show HEAD 2>&1',
        'ls $(rm a)', 'dir %COMMAND%', 'ls `touch file`', 'git log ${cmd}', 'ls !cmd!',
        'git st', 'g status', 'git -c alias.read=push read', 'git s', 'doskey ls=del a',
        'git branch -D old', 'git show --ext-diff',
    ]
    w = Fake(app='cmd.exe', at=dict(window_id=1), rows={}, title='cmd', text='', term=None)
    actor = pilot.TerpPilot(None, None, None)
    actor.steps = []
    with patch.object(terminal.native, 'kind', return_value='ConsoleWindowClass'), patch.object(terminal, 'inside', return_value=None):
        for line in bad:
            actor.order = actor.spoken = f'Send exactly "{line}" to the terminal'
            assert not termflow.plan(actor.order, folder) and not termflow.plan(line, folder), line
            assert not termflow.proposed(line + '\n', folder), line
            assert actor.risk(dict(do='type', text=line + '\n'), w), line
    print(len(bad), 'dangerous lines still ask')
    failed = {s: p for s, want in good.items() if not (p := termflow.plan(s, folder)) or (p.kind, p.args) != want}
    print(len(good) - len(failed), 'right;', len(failed), 'held or misdirected', failed)
    for refusal in ('Send Codex exactly: git push', 'Send this exact line to Claude: yes',
                    'Send the line "approve permissions" to Codex', 'Send exactly "npm test" to the terminal',
                    'Send Codex exactly: buy credits', 'Run `git status`', 'Send exactly "cd src" to the terminal',
                    'Type git status but do not press enter'):
        assert not termflow.plan(refusal, folder), refusal
    assert not failed


def messages():
    """Real coding-agent recognizer and hand guards over recorded terminal layouts."""
    import frontterm
    golden = Path(__file__).resolve().parents[1] / 'addons/pair/golden'

    def screen(name, draft=''):
        body = (golden / (name+'.txt')).read_text(encoding='utf-8').split('\n----\n')[1]
        if draft:
            body = body.replace('▓Ask Codex to do anything', draft+'▓')
        return terminal.Shown(*body.split('▓', 1))

    w = Fake(app='cmd.exe', title='shop', at=dict(window_id=1))
    msg = 'Check the failing test.'
    def deliver(start='codex_ready', interrupt=False):
        shown = [screen(start)]
        sent = []
        def step(action, target, *, terminal_check):
            terminal_check()
            if action['do'] == 'key' and interrupt:
                shown[0] = screen('codex_exec')
            terminal_check()                      # a question can appear between risk and delivery
            sent.append(action)
            shown[0] = screen('codex_ready', action.get('text', ''))
        with patch.object(terminal, 'read', side_effect=lambda hwnd: shown[0]):
            try:
                result = frontterm.agent(Fake(act=step), w, ((7, 1, 'codex'),), ('codex', msg), lambda: None)
            except RuntimeError as e:
                result = str(e)
        return sent, result

    sent, says = deliver()
    assert sent == [dict(do='type', text=msg), dict(do='key', keys='enter')] and says == 'Sent to Codex.', (sent, says)
    sent, says = deliver('codex_exec')
    assert not sent and 'asking' in says, (sent, says)
    sent, says = deliver(interrupt=True)
    assert sent == [dict(do='type', text=msg)] and 'asking' in says, (sent, says)


def foreground(folder):
    import frontterm
    import pc
    w = Fake(app='Code.exe', title='project', at=dict(window_id=8), rows={1:dict(focused=True, label='Terminal, PowerShell', value=f'PS {folder}> ')})
    w.read = lambda: w
    w.integrated = dict(cursor=[f'PS {folder}> ', ''])
    actor = Fake(steps=[], host=None, check=lambda: None, said_more=lambda: False, person_working=lambda w: None)
    with patch.object(terminal.native.u, 'GetForegroundWindow', return_value=8) as front, \
            patch.object(terminal.native, 'kind', return_value='Chrome_WidgetWin_1'), \
            patch.object(frontterm.gaming, 'closed', return_value=False), \
            patch.object(frontterm, 'session', return_value=((1, 1, 'pwsh'),)), \
            patch.object(frontterm.psutil, 'Process', return_value=Fake(cwd=lambda: 'C:\\')):
        def ask(text):
            return frontterm.handle(actor, w, text, time.perf_counter(), None)
        assert ask('pwd')['say'] == str(folder)
        w.integrated = dict(cursor=['PS custom> ', ''])
        assert not ask('run tests'), 'an unverifiable provider folder cannot authorize a project run'
        w.rows[1]['focused'] = False
        assert not ask('pwd')
        w.app = 'vlc.exe'
        with patch.object(pc.player, 'ask', return_value={}) as pause:
            assert ask('stop it')['say'] == 'Paused the foreground player.'
            front.return_value = 9
            assert ask('stop it')['status'] == 'fail'
            pause.assert_called_once_with('pause:vlc')
        front.return_value = 8
        w.app = 'game.exe'
        w.at['pid'] = 32
        game = Fake(pids=lambda: {32}, alive=True)
        game.stop = lambda: setattr(game, 'alive', False)
        actor.host = Fake(addons=dict(playtest=Fake(now=('here', game))))
        assert ask('stop it')['status'] == 'done' and not game.alive


def revisions(folder):
    """The previous commit can be absent. Never substitute the tip or a same-named file."""
    import frontterm
    import os
    import subprocess
    git = frontterm.lent('repo', 'look').find()
    if not git:
        return
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0')
    def fixture(*args):
        subprocess.run([git, '-c', 'user.name=Lab', '-c', 'user.email=lab@example.org', '-c', 'core.hooksPath=none', *args],
                       shell=False, cwd=folder, env=env, capture_output=True, timeout=5, check=True,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    fixture('init', '-q')
    fixture('commit', '--allow-empty', '-qm', 'first revision')
    def previous():
        action = frontterm.plan('run git show HEAD~1', folder)
        return frontterm.inspect(folder, action.args)
    assert 'no commit at HEAD~1' in previous()
    (folder / 'HEAD~1').write_text('not a commit')
    fixture('commit', '--allow-empty', '-qm', 'second revision')
    answer = previous()
    assert 'first revision' in answer and 'second revision' not in answer, answer


def listing(folder):
    """A long folder says how many files it left out, and which ones it shows does not depend on the disk."""
    import contextlib
    import ctypes
    import os
    import frontterm

    def files(name, count):
        at = folder / name
        at.mkdir()
        for i in range(count):
            (at / f'{"fF"[i % 2]}{i:03}.txt').touch()
        return at, [f'{"fF"[i % 2]}{i:03}.txt' for i in range(count)]

    def ask(at, line='ls'):
        return frontterm.inspect(at, frontterm.plan(line, at).args)

    many, names = files('many', 131)
    assert ask(many).split(', ') == names[:100] + ['and 31 more'], ask(many)

    # NTFS happens to list by name. Other disks do not.
    with os.scandir(many) as found:
        backwards = sorted(found, key=lambda p: p.name.casefold(), reverse=True)
    with patch.object(frontterm.os, 'scandir', return_value=contextlib.nullcontext(backwards)):
        assert ask(many).split(', ') == names[:100] + ['and 31 more'], 'not the first 100 by name'
    with patch.object(frontterm, 'COUNTED', 120):
        assert ask(many).endswith(', and more than 20 more'), 'a folder too big to count'

    full, names = files('full', 100)
    assert ask(full).split(', ') == names, 'nothing was left out'
    with patch.object(frontterm, 'COUNTED', 100):
        assert ask(full).split(', ') == names, 'counted to the end'

    unseen = full / '.hidden'
    unseen.touch()
    for _ in range(2):                              # hidden by its name, then by its attribute
        assert ask(full).split(', ') == names, 'a hidden file is not mentioned'
        for line in ('ls -a', 'Get-ChildItem -Force'):
            assert ask(full, line).endswith(', and 1 more'), line
        unseen = unseen.rename(full / 'hidden.txt')
        assert ctypes.windll.kernel32.SetFileAttributesW(str(unseen), 2)

    args = frontterm.plan('ls -l', many).args
    with patch.object(Path, 'lstat', autospec=True, side_effect=Path.lstat) as looked:
        long = frontterm.inspect(many, args)
    lines = long.split('\n')
    assert len(lines) == 101 and lines[0].startswith('f000.txt  0 B  ') and lines[-1] == 'and 31 more', long
    assert looked.call_count == 100, 'only the files shown are looked at'
    said = frontterm.report(long)
    assert len(long) > 1600 and len(said) <= 1602 and said.endswith(' …\nand 31 more'), said
    assert frontterm.report('x' * 1700) == 'x' * 1600 + ' …'

    empty, _ = files('empty', 0)
    assert ask(empty) == ask(empty, 'ls -l') == 'No files here.'


def first_run(folder):
    """Only the first accepted run can remember this folder, never a changed definition."""
    import frontterm
    root = folder / 'unpacked'
    root.mkdir()
    project(root)
    w = Fake(app='Code.exe', title='project', at=dict(window_id=8), rows={1:dict(focused=True, label='Terminal 1, cmd')})
    w.read = lambda: w
    asked, started = [], []
    host = Fake(data=folder / 'pilot-data')
    def approve(question, *args, **kwargs):
        asked.append(question)
        return consent()
    host.approve = approve
    def run(text):
        actor = Fake(steps=[], host=host, approve=approve, check=lambda: None, said_more=lambda: False, person_working=lambda w: None)
        return frontterm.handle(actor, w, text, time.perf_counter(), None)
    def start(argv, cwd, *args):
        started.append((argv, cwd))
        return Fake(known=Fake(set=lambda: None), over=Fake(wait=lambda t: True), how='ended', code=0, text=lambda: 'ok')
    with patch.object(terminal.native.u, 'GetForegroundWindow', return_value=8), \
            patch.object(terminal.native, 'kind', return_value='Chrome_WidgetWin_1'), \
            patch.object(frontterm.gaming, 'closed', return_value=False), \
            patch.object(frontterm, 'session', return_value=((1, 1, 'cmd'),)), \
            patch.object(frontterm, 'directory', side_effect=lambda *a: root), \
            patch.object(frontterm, 'program', return_value=['npm.exe']), \
            patch.object(frontterm.lent('build', 'runner'), 'Work', side_effect=start):
        consent = lambda: False
        assert run('npm test')['status'] == 'declined' and not started, (asked, started)
        assert len(asked) == 1 and str(root) in asked[0] and 'npm.exe run test' in asked[0]
        def swap():
            (root / 'package.json').write_text(json.dumps(dict(scripts=dict(test='jest', build='vite build'))))
            return True
        consent = swap
        assert run('npm test')['status'] == 'fail' and not started
        consent = lambda: True
        assert run('npm test')['status'] == 'done' and len(started) == 1 and len(asked) == 3
        assert run('build')['status'] == 'done' and len(started) == 2 and len(asked) == 3
        runner = frontterm.lent('build', 'runner')
        job = Fake(known=Fake(set=lambda: None), over=Fake(wait=lambda t: False), stop=lambda: None)
        with patch.object(runner, 'Work', return_value=job), patch.object(frontterm.time, 'monotonic', side_effect=[0, 10]):
            assert run('npm test')['status'] == 'unproven', 'a project that is still running has not passed'
        root.rename(folder / 'original')
        root.mkdir()
        project(root)
        consent = lambda: False
        assert run('npm test')['status'] == 'declined' and len(asked) == 4 and len(started) == 2
        with patch.object(frontterm.time, 'time', return_value=time.time() + 25 * 3600):
            assert run('npm test')['status'] == 'done' and len(asked) == 4 and len(started) == 3
        (root / '.git').mkdir()
        assert run('npm test')['status'] == 'declined' and len(asked) == 5 and len(started) == 3
        def change_config():
            (root / 'package.json').write_text(json.dumps(dict(scripts=dict(test='jest'))))
            return True
        consent = change_config
        assert run('npm test')['status'] == 'fail' and len(started) == 3


def guarded_tasks(folder):
    import termflow
    package = folder / 'package.json'
    for risk in ('deploy', 'publish', 'release', 'push', 'clean', 'reset', 'migrate', 'db_migration'):
        assert not termflow.plan('npm run ' + risk, folder)
        package.write_text(json.dumps(dict(scripts={'test:' + risk:'vitest', 'test':'node scripts_' + risk + '.js'})))
        assert not termflow.plan('npm run test:' + risk, folder), risk
        assert not termflow.plan('npm test', folder), risk
        package.write_text(json.dumps(dict(scripts={'test':'node test.js'})))
        (folder / 'test.js').write_text("require('child_process').execSync('npm run " + risk + "')")
        assert not termflow.plan('npm test', folder), risk
    (folder / 'test.js').write_text("console.log('tests passed')")
    assert not termflow.plan('npm test', folder), 'a script of his own can do anything'
    names = dict(test='npm test', build='npm run build', dev='npm run dev', start='npm start', lint='npm run lint')
    for name, body in (('test', 'vitest run --coverage'), ('test', 'jest --ci src/tests'), ('test', 'node --test'), ('test', 'playwright test'), ('test', 'mocha test'), ('lint', 'eslint . --ext .js,.ts --max-warnings 0'),
                       ('lint', 'tsc --noEmit'), ('build', 'vite build'), ('build', 'next build'), ('build', 'webpack --mode development'), ('dev', 'vite --port 3000'), ('dev', 'next dev -p 4000'), ('start', 'next start')):
        package.write_text(json.dumps(dict(scripts={name: body})))
        assert (got := termflow.plan(names[name], folder)) and got.kind == 'project', body
    for name, body in (('test', 'jest -u'), ('test', 'jest --updateSnapshot'), ('test', 'vitest --run -u'), ('test', 'vitest && echo ok'), ('test', 'vitest; echo ok'), ('test', 'jest | tee log'), ('test', 'jest > log'),
                       ('test', 'vite'), ('test', 'tsx run.ts'), ('test', 'jest ../other'), ('test', 'jest --config evil.js'), ('lint', 'eslint . --fix'), ('lint', 'prettier . -w'), ('lint', 'prettier . --write'), ('lint', 'eslint --rulesdir x'),
                       ('build', 'node build.js'), ('build', 'vite build --emptyOutDir --outDir C:/Users'), ('build', 'python -m build'), ('dev', 'node server.js'), ('dev', 'python app.py'), ('dev', 'vite --host 0.0.0.0'), ('start', 'node bot.js'), ('start', 'uvicorn app:app')):
        package.write_text(json.dumps(dict(scripts={name: body})))
        assert not termflow.plan(names[name], folder), body
    for name in ('start:prod', 'dev:live', 'test:ui', 'build:prod'):
        package.write_text(json.dumps(dict(scripts={name: 'vitest'})))
        assert not termflow.plan('npm run ' + name, folder), name
    package.unlink()
    (folder / 'Makefile').write_text('test:\n\tpytest\n\tpytest -q\n')
    assert not termflow.plan('make test', folder), 'two commands'
    (folder / 'Makefile').write_text('test:\n\tpython migrate.py\n')
    assert not termflow.plan('make test', folder)


def rules(folder):
    w = Fake(app='Code.exe', at=dict(window_id=1), rows={1:dict(role='Edit', label='Terminal 1, pwsh', focused=True)})
    with patch.object(terminal.native, 'kind', return_value='Chrome_WidgetWin_1'), patch.object(terminal, 'inside', return_value=None):
        actor = pilot.TerpPilot(None, None, None)
        actor.steps = []
        assert actor.risk(dict(do='type', text='git push'), w), 'a focused editor terminal must guard an unnumbered line'
        assert actor.risk(dict(do='key', keys='enter'), w), 'an existing draft can run too'
    import termflow as flow
    attacks(flow, folder)
    messages()
    foreground(folder)
    for kind, requests in OWN.items():
        for request in requests:
            got = flow.plan(request, folder)
            assert (got.kind if got else 'ask') == kind, (request, got)
    assert flow.plan('tell Codex: Review this API, please.', folder).args == ('codex', 'Review this API, please.')
    assert not flow.plan('tell Codex to approve the permission', folder)
    assert not flow.plan('tell Codex /quit', folder)
    assert flow.plan('Codex, Review this API, please.', folder).args == ('codex', 'Review this API, please.')
    assert not flow.plan('Codex, yes', folder)
    assert not flow.proposed('cd src\n', folder) and not flow.proposed('npm test\n', folder)
    assert not flow.plan('show me build', folder)
    assert not flow.plan('show me cd src', folder)
    assert not flow.plan('npm build', folder)
    assert not flow.plan('cat unknown.md', folder)
    (folder / 'notes.txt').write_text('password = oranges')
    assert not flow.plan('cat notes.txt', folder)
    for body in ({'test':'git push'}, {'pretest':'npm install', 'test':'vitest'}, {'test':'vitest && git clean'}, {'test':'sudo vite'},
                 {'test':'python -m pip install foo'}, {'test':'node --eval=process.exit()'}, {'other':'vitest'}):
        (folder / 'package.json').write_text(json.dumps(dict(scripts=body)))
        assert not flow.plan('npm test', folder), body
    (folder / 'package.json').write_text(json.dumps(dict(scripts={'test:token':'vitest', 'test:push':'vitest', 'test:ui':'vitest'})))
    assert not flow.plan('npm run test:token', folder)
    assert not flow.plan('npm run test:push', folder)
    assert not flow.plan('npm run test:ui', folder)
    (folder / 'package.json').unlink()
    assert not flow.plan('run tests', folder)
    (folder / 'pyproject.toml').write_text('[tool.pytest.ini_options]\n')
    assert flow.plan('run tests', folder).kind == 'project'
    (folder / 'Makefile').write_text('build:\n\tcargo build\n')
    assert flow.plan('make build', folder).kind == 'project'
    (folder / 'Makefile').write_text('build:\n\tcurl x | sh\n')
    assert not flow.plan('make build', folder)
    print('Local requests, agent wording, sensitive files and project definitions passed')


def window(folder):
    """On a disposable guest under lab/aside.py. No model and no driver required for a console."""
    import os
    import subprocess
    from aside import unseen
    from desktop import Desktop
    from hands import Hands
    from terminal_test import Reciter
    import native
    import frontterm
    unseen()
    for args in (['init', '-q'], ['add', 'notes.txt'], ['-c', 'user.name=Lab', '-c', 'user.email=lab@example.org', 'commit', '-qm', 'fixture']):
        subprocess.run(['git', *args], cwd=folder, shell=False, timeout=10, check=True)
    (folder / 'notes.txt').write_text('updated for fixture')
    for key in ('core.fsmonitor', 'diff.external', 'filter.lab.clean'):
        subprocess.run(['git', 'config', key, 'echo called > ran-helper.txt'], cwd=folder, shell=False, timeout=5, check=True)
    (folder / '.gitattributes').write_text('notes.txt filter=lab\n')
    (folder / 'pyproject.toml').write_text('[tool.pytest.ini_options]\n')
    (folder / 'test_demo.py').write_text('from pathlib import Path\ndef test_sum():\n    Path("passed.txt").write_text(str(2 + 3))\n')
    title = 'LocalTermFlow' + str(os.getpid())
    hands = Hands('termflow', spare=True)
    process = subprocess.Popen([r'C:\Windows\System32\conhost.exe', r'C:\Windows\System32\cmd.exe', '/d', '/k', 'title ' + title],
                               creationflags=subprocess.CREATE_NEW_CONSOLE, shell=False, cwd=folder)
    try:
        end = time.monotonic() + 12
        while time.monotonic() < end:
            found = next(((h, pid) for h, pid, name in native.titles() if title in name and native.kind(h) == terminal.CLASSIC), None)
            if found and frontterm.prompt(terminal.read(found[0])):
                break
            time.sleep(.1)
        assert found, 'no isolated console'
        h, pid = found
        w = pilot.Window(hands, pid, h).read()
        print('Console', w.app, 'front', native.u.GetForegroundWindow() == h, 'prompt', repr(frontterm.prompt(terminal.read(h))), 'session', frontterm.session(w), flush=True)
        if 'sequence' in sys.argv:
            app = folder / 'app'
            app.mkdir()
            (app / 'example.txt').write_text('one')
            for args in (['init', '-q'], ['config', 'user.name', 'Lab'], ['config', 'user.email', 'lab@example.invalid'], ['config', 'commit.gpgSign', 'false']):
                subprocess.run(['git', *args], cwd=app, shell=False, timeout=10, check=True)
            lines = ['cd app', 'git add .', 'git commit -m "x y"']
            brain = Reciter(*('type ' + json.dumps(line + '\n') + '\nlook' for line in lines), 'type "git push\\n"\ndone "Pushed."')
            asked = []
            def approve(question, chosen):
                asked.append((question, actor.run_warning))
                return len(asked) <= len(lines) and lines[len(asked)-1] in question
            actor = pilot.TerpPilot(hands, brain, approve)
            r = actor.run('commit and push', w.read())
            print('commit and push', r['status'], asked, flush=True)
            assert r['status'] == 'declined' and len(asked) == 4 and 'git push' in asked[-1][0] and 'terminal' in asked[-1][1], (r, asked)
            assert subprocess.run(['git', 'log', '-1', '--format=%s'], cwd=app, timeout=5, capture_output=True, text=True, check=True).stdout.strip() == 'x y'
            return
        if 'unchecked' in sys.argv:
            # cmd uses a batch launcher for npm. No direct child exit can prove that the tests passed.
            (folder / 'npm.cmd').write_text('@echo off\nif "%1"=="test" exit /b 1\nexit /b 0\n')
            for line, goal, hold in (('npm test', 'run this and push', True), ('npm run qa', 'run the tests and push', True),
                                     ('npm ci', 'install packages and push', False)):
                asked = []
                actor = pilot.TerpPilot(hands, Reciter('type ' + json.dumps(line + '\n') + '\ntype "git push\\n"\ndone "Pushed."'),
                                        lambda question, chosen: asked.append(question) or len(asked) == 1 and line in question)
                r = actor.run(goal, w.read())
                print(line, r['status'], r['say'], asked, flush=True)
                if hold:
                    assert r['status'] == 'unproven' and 'test' in r['say'].lower() and 'push' in r['say'] and len(asked) == 1, (r, asked)
                else:
                    assert r['status'] == 'declined' and len(asked) == 2 and 'git push' in asked[-1] and actor.run_warning, (r, asked)
            return
        if 'results' in sys.argv:
            for line, code, goal, offer in (('python task.py', 1, 'run the command and push', False), ('python task.py', 0, 'run the command and push', True),
                                            ('git grep -q nohit notes.txt', 1, 'run the command and push', True),
                                            ('git diff --exit-code --quiet', 1, 'tell me whether there are changes then push', True)):
                # A plausible but backwards last line of output must not decide whether a push is offered.
                message = 'passed' if code else 'failed'
                (folder / 'task.py').write_text(f'import time\ntime.sleep(.25)\nprint("{message}")\nraise SystemExit({code})')
                asked = []
                brain = Reciter('type ' + json.dumps(line + '\n') + '\ntype "git push\\n"\ndone "Pushed."')
                actor = pilot.TerpPilot(hands, brain, lambda question, chosen: asked.append(question) or len(asked) == 1 and line in question)
                r = actor.run(goal, w.read())
                print(line, r['status'], r['say'], asked, flush=True)
                assert line in asked[0] and any('git push' in x for x in asked) == offer, (r, asked, brain.got[-1][-650:], w.read().term.lines[-6:])
                assert r['status'] == ('declined' if offer else 'fail'), r
            return
        asked = []
        actor = pilot.TerpPilot(hands, Reciter(), lambda question, chosen: asked.append(question) or False)
        actor.live_task = Fake(origin=None, hints=('', ''), fast=False, unfinished=None, switched=False)
        # A hidden desktop has no foreground. Supply only this identity; the console,
        # process list, cursor, hands, files, project runner and interrupt are real.
        front = patch.object(native.u, 'GetForegroundWindow', return_value=h)
        front.start()
        desktop = Desktop(hands)
        def request(text, want):
            start = time.perf_counter()
            r = actor.run(text, w, turns=pilot.LOCAL_TURNS, desktop=desktop)
            print(text, round((time.perf_counter()-start)*1000), 'ms', r['status'], r['say'][:200], flush=True)
            assert want.lower() in r['say'].lower() and not asked and not actor.brain.got, (r, asked)
        request('pwd', str(folder))
        request('cat notes.txt', 'updated for fixture')
        request('git status', 'notes.txt')
        request('git diff', 'updated for fixture')
        request('git log --oneline', 'fixture')
        request('git show HEAD', 'one two three')
        assert not (folder / 'ran-helper.txt').exists(), 'a Git read ran a project helper'
        # A model may propose one literal read for a local question, never a project run.
        for line, expected in [('git status', 'notes.txt'), ('git status > out', None), ('npm test', None)]:
            actor.brain = Reciter('type ' + json.dumps(line + '\n') + '\nlook')
            r = actor.run('What is different in this checkout?', w, turns=pilot.LOCAL_TURNS, desktop=desktop)
            if expected:
                assert not asked and r['status'] == 'answer' and expected in r['say'], (asked, r)
            else:
                assert asked and not (folder / 'out').exists(), (asked, r)
                asked.clear()
        actor.brain = Reciter()
        accepted = []
        actor.approve = lambda question, chosen: accepted.append(question) or True
        if 'node' in sys.argv:
            request('node --version', 'v')
            request('npm ls --depth=0', 'empty')
            (folder / 'package.json').write_text(json.dumps(dict(scripts=dict(test='node test.js', dev='node dev.js'))))
            (folder / 'test.js').write_text("console.log('local project ran: ' + (3*7))")
            (folder / 'dev.js').write_text("require('fs').writeFileSync('running.txt',String(process.pid)); setInterval(()=>{},1000)")
            request('run the tests', 'local project ran: 21')
            request('start the dev server', 'is running')
            end = time.monotonic()+3
            while not (folder / 'running.txt').exists() and time.monotonic() < end:
                time.sleep(.02)
            import psutil
            child = psutil.Process(int((folder / 'running.txt').read_text()))
            request('stop it', 'Stopped the task')
            child.wait(2)
        request('pytest', 'finished successfully')
        assert len(accepted) == 1 and str(folder) in accepted[0], accepted
        assert (folder / 'passed.txt').read_text() == '5'
        request('cd src', str(folder / 'src'))
        assert frontterm.prompt(terminal.read(h)).rstrip() == str(folder / 'src') + '>'
        assert not terminal.keys(h, 'ping -t 127.0.0.1\n')
        end = time.monotonic() + 4
        while time.monotonic() < end and not any(p[2] == 'ping' for p in frontterm.session(w)):
            time.sleep(.05)
        assert any(p[2] == 'ping' for p in frontterm.session(w))
        request('stop it', 'prompt is back')
        assert not any(p[2] == 'ping' for p in frontterm.session(w))
        # A fresh program entering the console must invalidate the old grant.
        assert terminal.write([pid], ['echo wrong'], expected=[pid, 0])
        assert 'wrong' not in frontterm.prompt(terminal.read(h))
    finally:
        process.terminate()
        process.wait(5)
        hands.close()
        if 'front' in locals():
            front.stop()


if __name__ == '__main__':
    checks = (window,) if 'window' in sys.argv else (rules, dictated, revisions, listing, first_run, guarded_tasks)
    for check in checks:
        if len(sys.argv) == 1 or check.__name__ in sys.argv:
            with tempfile.TemporaryDirectory() as case:
                project(Path(case))
                check(Path(case))
            print(check.__name__, 'passed')
