"""Bounded replay of one foreground project's failed invocation. No shell."""
import ast
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import bugcause
from bugmate import Source, Uncertain, CHANGED, own_file
import frontterm
from playtest import lent, bare
import termflow


# A command in the terminal is evidence for the question on a card; it never
# authorizes a run. Accept only a finite grammar, not arbitrary arguments.
TYPES = {'python':{'.py'}, 'python3':{'.py'}, 'py':{'.py'}, 'lua':{'.lua'}, 'lua54':{'.lua'}, 'lua55':{'.lua'},
         'node':{'.js', '.mjs', '.cjs', '.ts'}, 'tsc':{'.ts', '.tsx'}, 'csc':{'.cs'}, 'godot':{'.gd'}}
OPTIONS = {'python':{'-u'}, 'python3':{'-u'}, 'py':{'-u'}, 'node':{'--test', '--check'},
           'tsc':{'--noEmit', '--pretty', 'false', '--strict', '--skipLibCheck'},
           'csc':{'/nologo', '-nologo', '/target:library', '-target:library'},
           'godot':{'--headless', '--check-only', '--script', '-s', '--path', '.'}}
RISK = re.compile(r'(?i)\b(?:send|publish|merge|pay|charge|delete|post|request|fetch|socket|download|upload|rmtree|popen|execfile|Start-Process)\b|os\.execute|\bio\.popen|\bsystem\s*\(')
FAILED = re.compile(r'(?im)\b(?:\w*(?:error|exception)s?|fail(?:ed|ure|ures)?|panic|aborted|fatal|fault|not ok)\b|^Traceback \(')


def pytest_run(folder):
    # Use the terminal's existing project checks and pin the exact definition.
    # No shadow module, competing config, addopts or implicit project plugin.
    if (any((folder / n).exists() for n in ('pytest.py', 'pytest', 'conftest.py', 'pytest.ini', 'pytest.toml', '.pytest.toml', 'tox.ini', 'setup.cfg'))
            or os.environ.get('PYTEST_ADDOPTS') or os.environ.get('PYTEST_PLUGINS')):
        return None
    config = folder / 'pyproject.toml'
    if not config.is_file() or not termflow.local(config) or not safe(termflow.contents(config)):
        return None
    plan = termflow.project('python -m pytest', folder)
    if plan and plan.args == ('test', 'python', '-m', 'pytest'):
        return plan


def invocation(seen, source):
    if len(seen.command) < 2:
        return None
    tool, *args = seen.command
    tool = tool.casefold().removesuffix('.exe')
    if tool in ('godot_console', 'godot.console', 'godot4'):
        tool = 'godot'
    if tool not in TYPES or not all(re.fullmatch(r'[a-zA-Z0-9_./\\: -]+', x) for x in args):
        return None
    if source.path.suffix.lower() not in TYPES[tool]:
        return None
    caller = None
    if tool == 'python' and args == ['-m', 'pytest']:
        if not (caller := pytest_run(seen.folder)):
            return None
    else:
        options = args[:-1]
        if any(x not in OPTIONS.get(tool, ()) for x in options) or len(set(options)) != len(options):
            return None
        if tool == 'godot' and ('--headless' not in options or options[-1] not in ('--script', '-s')
                                or ('--path' in options and options[options.index('--path') + 1] != '.')):
            return None
        if tool == 'tsc' and '--noEmit' not in options:
            return None
        name = args[-1].removeprefix('res://') if tool == 'godot' else args[-1]
        target = own_file(seen.folder, name)
        if not target or target.suffix.lower() not in TYPES[tool] or not safe(str(target.name)):
            return None
        if target != source.path:
            text = termflow.contents(target, limit=512_000)
            if not text or not safe(text):
                return None
            caller = termflow.definition(target, text)
    if tool == 'tsc':
        # Never feed a .cmd wrapper to Windows. Resolve the installed TypeScript
        # entry point beside it, just as build.project does for npm.
        shim = lent('build', 'project').which('tsc', str(seen.folder))
        if not shim:
            return None
        entry = Path(shim).parent / 'node_modules/typescript/bin/tsc'
        if not entry.is_file() or entry.resolve().is_relative_to(seen.folder):
            return None
        program = [*frontterm.program('node', seen.folder), str(entry)]
    else:
        program = frontterm.program(seen.command[0], seen.folder)
    if not program or any(termflow.private(x) for x in program):
        return None
    if seen.executable and Path(seen.executable) != Path(program[0]):
        return None
    return tool, caller, (*program, *args), tuple((Path(p), stamp(Path(p))) for p in program)


def stamp(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size


def safe(text):
    return not (termflow.private(text) or termflow.DANGER.search(text) or termflow.TASK_RISK.search(text) or RISK.search(text))


class Program:
    success = 'The same command passed on the corrected file.'

    def __init__(self, seen, invocation):
        self.seen = seen
        self.tool, self.caller, self.argv, self.program = invocation
        self.card = f'{subprocess.list2cmdline(self.argv)}\nIn {seen.folder}'
        self.before = ''
        self.output = None
        if self.tool == 'csc':
            suffix = '.dll' if any(x.endswith('target:library') for x in self.argv) else '.exe'
            self.output = seen.folder / (Path(self.argv[-1]).stem + suffix)
            self.original = self.assembly()
            self.card += f'\nBuild output: {self.output}'

    def assembly(self):
        try:
            info = self.output.lstat()
        except FileNotFoundError:
            return None
        if info.st_nlink != 1 or not termflow.local(self.output) or not self.output.is_file():
            raise Uncertain('I cannot verify the compiler output path.')
        return stamp(self.output)

    def current(self):
        # The card names absolute executables. Never resolve a different copy
        # through PATH after approval; verify the approved files themselves.
        if any(stamp(path) != before for path, before in self.program):
            return False
        if isinstance(self.caller, termflow.Plan):
            return pytest_run(self.seen.folder) == self.caller
        if self.caller:
            path = self.caller[0]
            if own_file(self.seen.folder, str(path)) != path:
                return False
            return termflow.definition(path, termflow.contents(path, 512_000)) == self.caller
        return True

    def execute(self, source, check):
        check()
        if (not self.current() or Source.load(self.seen) != source or not safe(source.text)
                or self.output and self.assembly() != self.original):
            raise Uncertain(CHANGED)
        check()
        runner = lent('build', 'runner')
        work = runner.Work(self.argv, str(self.seen.folder), 'diagnostic', 25, lambda _: None)
        work.known.set()
        try:
            while not work.over.wait(.08):
                check()
        finally:
            if not work.over.is_set():
                work.stop(3)
        check()
        if (work.how != 'ended' or work.reader.is_alive() or len(work.tail) >= runner.TAIL
                or Source.load(self.seen) != source or not self.current()):
            raise Uncertain('The check was incomplete or the file changed.')
        return work.code, bare(work.text())

    def reproduces(self, source, check):
        code, self.before = self.execute(source, check)
        actual = bugcause.diagnose(self.before)
        expected = self.seen.fault
        return bool(actual and (code != 0 or self.tool == 'godot')
                    and (actual.line, actual.kind, actual.message) == (expected.line, expected.kind, expected.message)
                    and own_file(self.seen.folder, actual.file) == source.path)

    def proves(self, source, check):
        code, output = self.execute(source, check)
        if code != 0 or not self.before or output == self.before or FAILED.search(output) or bugcause.diagnose(output):
            return False
        # Compilation has a defined success code. For a script, silence or only
        # the old pre-crash output is not proof it got past the original fault.
        if self.output:
            result = self.assembly()
            if not result or result == self.original:
                return False
            with self.output.open('rb') as f:
                return f.read(2) == b'MZ'
        if self.tool == 'tsc' or '--check-only' in self.argv or '--check' in self.argv:
            return True
        if self.argv[-2:] == ('-m', 'pytest'):
            return bool(re.search(r'(?m)^=*\s*[1-9]\d* passed in [\d.]+s\s*=*\s*$', output))
        previous = set(self.before.splitlines())
        return any(line.strip() and line not in previous for line in output.splitlines())


class Tests(Program):
    """The same pinned runner and stop path for a project test, not a shell line from a model."""

    def __init__(self, seen, test):
        path = own_file(seen.folder, test)
        text = path and termflow.contents(path)
        if not text or not safe(text):
            raise Uncertain('I could not verify that test file.')
        if path.suffix == '.py':
            tool = 'python'
            if re.search(r'\bunittest\b|\bTestCase\b', text):
                args = ('-B', '-m', 'unittest', '-v', test)
            elif re.search(r'(?m)^\s*def test_', text):
                args = ('-B', '-m', 'pytest', '-p', 'no:cacheprovider', '-q', test)
            else:
                args = ('-B', test)
            module = args[2] if '-m' in args else ''
            if module and (any((seen.folder / (module + suffix)).exists() for suffix in ('', '.py'))
                           or module == 'pytest' and (os.environ.get('PYTEST_ADDOPTS') or os.environ.get('PYTEST_PLUGINS')
                                                    or any((seen.folder / n).exists() for n in ('conftest.py', 'pytest.ini', 'pytest.toml', '.pytest.toml', 'tox.ini', 'setup.cfg'))
                                                    or (seen.folder / 'pyproject.toml').exists() and not pytest_run(seen.folder))):
                raise Uncertain('I could not verify the test configuration.')
        elif path.suffix in TYPES['node']:
            tool, args = 'node', ('--test', test)
        else:
            raise Uncertain('I could not verify how to run those tests.')
        program = frontterm.program(tool, seen.folder)
        super().__init__(seen, (tool, termflow.definition(path, text), (*program, *args),
                                tuple((Path(p), stamp(Path(p))) for p in program)))
        self.text = text

    def passed(self, code, output):
        if code or not output:
            return False
        if self.tool == 'node':
            return bool(re.search(r'(?m)^[#ℹ ]*pass [1-9]\d*\s*$', output)
                        and re.search(r'(?m)^[#ℹ ]*fail 0\s*$', output))
        if FAILED.search(output):
            return False
        if 'unittest' in self.argv:
            return bool(re.search(r'Ran [1-9]\d* tests? in [\d.]+s\s+OK\s*\Z', output))
        if 'pytest' in self.argv:
            return bool(re.search(r'(?m)^=*\s*[1-9]\d* passed in [\d.]+s\s*=*\s*$', output))
        return bool(re.search(r'(?im)^(?:ok|pass(?:ed)?)(?:\b|$)', output))


def local_build(text, folder):
    """Recognize Python builders which run their own interpreter on local
    sources. No shell, command variables, startup options or arbitrary modules.
    Like any project code, still subject to a separate run approval.
    """
    if not safe(text.replace('subprocess', '')) or any((folder / (module + suffix)).exists()
            for module in ('subprocess', 'py_compile', 'pathlib', 'shutil') for suffix in ('.py', '')):
        return False
    tree = ast.parse(text)
    modules = {'pathlib', 'shutil', 'subprocess', 'sys'}
    names, roots = {}, set()
    launches = 0
    for statement in tree.body:
        if isinstance(statement, ast.Import):
            if any(alias.asname or alias.name not in modules for alias in statement.names):
                return False
            continue
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
            name = statement.targets[0].id
            if name in modules | roots or name in names:
                return False
            if ast.unparse(statement.value) == 'pathlib.Path(__file__).parent':
                roots.add(name)
                continue
            if not isinstance(statement.value, (ast.Tuple, ast.List)):
                return False
            files = statement.value.elts
            if not files or not all(isinstance(f, ast.Constant) and isinstance(f.value, str)
                                    and re.fullmatch(r'\w[\w.-]*\.py', f.value)
                                    and (p := own_file(folder, f.value)) and safe(termflow.contents(p)) for f in files):
                return False
            names[name] = [f.value for f in files]
            continue
        if (isinstance(statement, ast.For) and isinstance(statement.target, ast.Name)
                and isinstance(statement.iter, ast.Name) and statement.iter.id in names
                and len(statement.body) == 1 and not statement.orelse):
            item = statement.target.id
            if item in modules | roots or item in names:
                return False
            if not any(ast.unparse(statement.body[0]) == f"shutil.{copy}({root} / {item}, {root} / 'dist' / {item})"
                       for root in roots for copy in ('copy', 'copyfile')):
                return False
            continue
        if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
            return False
        node = statement.value
        fn = ast.unparse(node.func)
        if fn == 'print' and not node.keywords and all(isinstance(arg, ast.Constant)
                or isinstance(arg, ast.Starred) and isinstance(arg.value, ast.Name) and arg.value.id in names for arg in node.args):
            continue
        if any(ast.unparse(node) == f"({root} / 'dist').mkdir(exist_ok=True)" for root in roots):
            continue
        if (fn != 'subprocess.run' or len(node.args) != 1 or not isinstance(node.args[0], (ast.List, ast.Tuple))
                or any(k.arg == 'cwd' and ast.unparse(k.value) not in roots or k.arg == 'check' and ast.unparse(k.value) != 'True'
                       or k.arg not in ('cwd', 'check') for k in node.keywords)):
            return False
        args = node.args[0].elts
        if len(args) < 2 or ast.unparse(args[0]) != 'sys.executable':
            return False
        argv = []
        for arg in args[1:]:
            if isinstance(arg, ast.Starred) and isinstance(arg.value, ast.Name) and arg.value.id in names:
                argv.extend(names[arg.value.id])
            elif isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                argv.append(arg.value)
            else:
                return False
        files = argv[2:] if argv[:2] == ['-m', 'py_compile'] else argv if len(argv) == 1 else []
        if not files or not all(re.fullmatch(r'\w[\w.-]*\.py', n) and (p := own_file(folder, n))
                                and safe(termflow.contents(p)) for n in files):
            return False
        launches += 1
    return launches > 0


def entry(seen, name, *, build=False):
    path = own_file(seen.folder, name)
    tool = next((t for t in ('python', 'node') if path and path.suffix in TYPES[t]), '')
    text = tool and termflow.contents(path)
    if not text or not (safe(text) or build and tool == 'python' and local_build(text, seen.folder)):
        raise Uncertain('I could not verify the local script or what it starts.')
    program = frontterm.program(tool, seen.folder)
    argv = (*program, '-B', name) if tool == 'python' else (*program, name)
    runner = Program(seen, (tool, termflow.definition(path, text), argv, tuple((Path(p), stamp(Path(p))) for p in program)))
    runner.text = text
    return runner


# Display the captured check, never paste project output into an interactive
# shell. The child reads data from a pipe and acknowledges a console write.
SHOW = """import sys,time
with open('CONOUT$', 'w', encoding='utf-8') as con:
    con.write(sys.stdin.buffer.read().decode('utf-8'))
    con.flush()
print('shown', flush=True)
time.sleep(90)
"""


def display(test, output, check):
    check()
    text = frontterm.report(output)
    if any(not c.isprintable() and c not in '\r\n\t' for c in text):
        raise Uncertain('I could not safely show that output in a terminal.')
    data = (subprocess.list2cmdline(test.argv) + '\n\n' + text + '\n').encode()
    python = Path(sys.executable).with_name('python.exe')
    child = subprocess.Popen([str(python), '-I', '-S', '-c', SHOW], cwd=python.parent, creationflags=subprocess.CREATE_NEW_CONSOLE,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    shown = threading.Event()

    def send():
        try:
            with child.stdout:
                with child.stdin:
                    child.stdin.write(data)
                if child.stdout.readline().strip() == b'shown':
                    shown.set()
        except OSError:
            pass  # The waiting caller reports the failed display.

    writer = threading.Thread(target=send, daemon=True)
    writer.start()
    writer.join(5)
    if not shown.is_set():
        child.kill()
        child.wait(timeout=3)
        raise Uncertain('I ran the check but could not display the output in a terminal.')


def replay(seen, source):
    if not safe(source.text):
        return None
    if seen.browser:
        import bugpreview
        return bugpreview.Preview(seen)
    if bound := invocation(seen, source):
        return Program(seen, bound)
