"""The small language of local terminal requests. A plan is data, never a command line for a shell.

Only the completed, local utterance may name a task, a message or a folder change.
The planner can suggest a literal read, never a shell invocation or an Enter.
"""
import hashlib
import json
import os
import re
import stat
from typing import NamedTuple

import privacy
from playtest import lent
from terminal import STOP_IT


class Plan(NamedTuple):
    kind: str
    args: tuple = ()
    definition: tuple = ()


WHO = r'(claude(?: code)?|codex|gemini|copilot|aider)(?: cli)?'
AGENT = re.compile(r'(?ai)(?:please )?(?:(?:tell|ask|message|send(?: (?:a message )?to)?|say to) (?:the )?|(?=[a-z]+(?: code)?(?: cli)?[:,]))'
                   + WHO + r'(?: in (?:the |my )?terminal)?(?:[:,] *| (?:to )?)(.+)')
LINE = r'(?:(?:this|the) (?:exact )?(?:line|command|message)|exactly)'
TO_AGENT = re.compile(rf'(?ai)(?:please )?send (?:{LINE} to (?:the )?{WHO}|(?:to )?{WHO} {LINE})[:,] *(.+)')
QUOTED = re.compile(rf'(?ai)(?:please )?send (?:{LINE} )?"([^"]+)" to (?:the )?{WHO}')
ENTER = re.compile(rf'(?ai)(?:(?:run|execute|send)(?: {LINE})?[:,]? (.+?)|type (.+?) and (?:press|hit) enter)(?: (?:to|in) (?:the |my )?(?:terminal|console|shell))?')
PRIVATE = re.compile(r'(?i)secret|passw(?:or)?d|passphrase|credential|token|api[-_ ]?key|private[-_ ]?key|access[-_ ]?key|'
                     r'\.env|\.ssh|\.aws|id_(?:rsa|dsa|ed25519|ecdsa)|\.netrc|\.npmrc|\.pypirc|\.git(?:/|\\|$)|'
                     r'\.(?:pem|key|pfx|p12|kdbx|jks|crt|cer|ovpn|der|keystore|gpg|ppk)\b')
DANGER = re.compile(r'(?ai)\b(?:approv\w*|permission\w*|authorize|allow|overwrite|delete|remove|install|uninstall|push|publish|'
                    r'reset|clean|drop|wipe|kill|sudo|admin\w*|deploy|release|migrat\w*|rollback|download|upload|move|erase|format|rmdir|del|rm|curl|wget|shutdown)\b')
COMMITMENT = re.compile(r'(?ai)\b(?:spend|buy|purchase|pay|charge|reboot|setx|upgrade)\b')
PROGRAMS = 'git node npm python python3 py pip pip3 yarn pnpm cargo rustc go dotnet java javac tsc code'.split()
FLAGS = {
    'status': {'-s', '-b', '-sb', '--short', '--branch', '--porcelain', '--porcelain=v1', '--porcelain=v2', '--untracked-files=no'},
    'branch': {'-a', '-r', '-v', '-vv', '--all', '--remotes', '--list', '--show-current', '--verbose'},
    'diff': {'--stat', '--cached', '--staged', '--name-only', '--name-status', '--shortstat', '--numstat', '--summary', '-w'},
    'log': {'--oneline', '--graph', '--all', '--decorate', '--stat', '--name-only', '--no-merges', '--pretty=oneline'},
    'show': {'--stat', '--oneline', '--name-only', '--name-status', '--summary', '--no-patch', '-s'}
}


def private(text):
    return '\x00' in text or PRIVATE.search(text) or privacy.scrub(text) != text


def local(path):
    """Never follow a junction or a link, including in the middle of a name."""
    reserved = os.path.isreserved(path) if hasattr(os.path, 'isreserved') else path.is_reserved()
    if reserved:
        return False
    return not getattr(path.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


def child(root, name):
    if not re.fullmatch(r'(?:\.[/\\])?[\w.][\w./\\-]*', name, re.ASCII) or PRIVATE.search(name):
        return None
    path = root
    for part in re.split(r'[/\\]', name):
        if part == '.':
            continue
        if not part or part.startswith('.') or part.endswith('.') or not local(path / part):
            return None
        path /= part
    return path


def contents(path, limit=64000):
    if path and local(path) and path.is_file():
        with path.open('rb') as f:
            data = f.read(limit + 1)
        if len(data) <= limit:
            return data.decode('utf-8-sig')
    return ''


def git(args):
    if not args or args[0] not in FLAGS:
        return False
    verb, *rest = args
    count = revision = False
    while rest:
        arg = rest.pop(0)
        if arg in FLAGS[verb]:
            continue
        if verb == 'log' and not count:
            if arg == '-n' and rest and rest[0].isdigit():
                arg = '-' + rest.pop(0)
            if re.fullmatch(r'(?:-n?|--max-count=)[1-9][0-9]?', arg):
                count = True
                continue
        if verb in ('log', 'show', 'diff') and not revision and re.fullmatch(r'HEAD(?:~[1-9][0-9]?)?|[a-fA-F0-9]{7,40}', arg):
            revision = True
            continue
        return False
    return True


def read_plan(line, folder):
    """Literal commands. No shell quoting, abbreviation, expansion or second command."""
    if not re.fullmatch(r'[a-zA-Z0-9_./=~ \\-]{1,240}', line):
        return None
    command, *args = line.split(' ')
    command = command.lower()
    if '' in args:
        return None
    if command == 'git' and git(args):
        return Plan('read', ('git', *args))
    if command in PROGRAMS and (args == ['--version'] or args == ['-V'] and command in ('python', 'python3', 'py')
                                or args == ['-v'] and command in ('npm', 'node', 'pnpm')):
        return Plan('read', ('version', command))
    if command in ('where', 'where.exe', 'which') and len(args) == 1 and re.fullmatch(r'[a-zA-Z][\w-]*(?:\.exe)?', args[0]) and not PRIVATE.search(args[0]):
        return Plan('read', ('where', args[0]))
    if command == 'npm' and args and args[0] in ('ls', 'list') and all(x in ('--depth=0', '--depth=1', '--all', '-g', '--global') for x in args[1:]) and not (folder / '.npmrc').exists():
        return Plan('read', ('npm', *args))
    if command in ('pwd', 'cd', 'get-location') and not args:
        return Plan('read', ('pwd',))
    if command in ('ls', 'dir', 'get-childitem'):
        flags = {'ls': {'-l', '-a', '-la', '-al', '-lh', '-lah', '-alh'}, 'dir': {'/b', '/a', '/w'}, 'get-childitem': {'-Force'}}[command]
        names = [x for x in args if x not in flags]
        if len(names) <= 1 and (path := child(folder, names[0] if names else '.')) and path.is_dir():
            return Plan('read', ('list', path, *args))
    if command == 'cd' and args == ['..'] and local(folder.parent):
        return Plan('cd', ('..', folder.parent))
    if command in ('cd', 'cat', 'type', 'get-content') and len(args) == 1 and (path := child(folder, args[0])):
        if command == 'cd' and path.is_dir():
            return Plan('cd', (args[0], path))
        if command != 'cd' and (path.name.lower() in ('readme', 'license', 'makefile') or path.suffix.lower() in {
                '.md', '.txt', '.py', '.js', '.ts', '.css', '.html', '.json', '.toml', '.rs', '.go', '.c', '.cpp', '.h', '.lua', '.luau', '.log'}):
            text = contents(path)
            if text and not private(text):
                return Plan('read', ('file', path))


# A project task runs project code, not necessarily read-only code. Require the owner's explicit
# request and an ordinary local definition. Compound scripts, lifecycle surprises and wrappers
# we cannot interpret go back to the card, not to an unguarded package manager.
TASK = {'test':'test', 'tests':'test', 'dev':'dev', 'serve':'dev', 'start':'dev', 'build':'build', 'lint':'lint'}
# One call of a known tool is what "run my tests" says by itself. A script of his own can do anything, so node test.js, a chain or a suffix such as start:prod asks.
KNOWN = dict(test=('vitest', 'vitest run', 'jest', 'mocha', 'ava', 'node --test', 'playwright test', 'pytest', 'python -m pytest', 'python3 -m pytest', 'cargo test', 'go test', 'dotnet test'),
             lint=('eslint', 'ruff check', 'flake8', 'mypy', 'tsc', 'cargo clippy', 'go vet'),
             build=('tsc', 'vite build', 'next build', 'nuxt build', 'webpack', 'rollup', 'parcel build', 'cargo build', 'go build', 'dotnet build'),
             dev=('vite', 'vite dev', 'next', 'next dev', 'next start', 'nuxt dev', 'webpack serve', 'parcel'))
KNOWN = {kind: sorted(some, key=len, reverse=True) for kind, some in KNOWN.items()}
# What may stand behind it: files and folders in the project, and switches that only say how much, how fast or what is shown. -u, -w, --fix and --outDir write, so they ask
BEHIND = re.compile(r'(?:\./\.\.\.|(?!\.\.)[\w.][\w./-]*|--(?:run|coverage|ci|silent|verbose|quiet|bail|passWithNoTests|noEmit|strict|watch|open|turbo|release|workspace|all|cache|headed|port[= ]\d{2,5}|max-warnings[= ]\d+|reporter[= ]\w+|ext[= ][\w.,]+|project[= ][\w./-]+|mode[= ](?:test|development))|-(?:q|v|x|b|c|p [\w./-]+|p \d{2,5}))')


# Separators, underscores and camel case in a name must not hide a consequential task.
TASK_RISK = re.compile(r'(?ai)deploy|publish|release|push|clean|reset|migrat|db[:_-]?(?:seed|drop|sync)|rollback|'
                       r'child_process|subprocess|os\.system|shutil\.rmtree|\b(?:exec|spawn|eval|unlink|rmtree)\s*\(')


def definition(path, text):
    info = path.stat()
    return path, info.st_ino, info.st_mtime_ns, hashlib.sha256(text.encode()).digest()


def ordinary(kind, body):
    """Is this exactly one call of a known tool for that job, and nothing else?"""
    if (not isinstance(body, str) or not re.fullmatch(r'[a-zA-Z0-9_./:=, -]{1,200}', body)
            or DANGER.search(body) or TASK_RISK.search(body) or PRIVATE.search(body) or '..' in body.replace(' ./...', '')):
        return False
    tool = next((x for x in KNOWN[kind] if body == x or body.startswith(x + ' ')), None)
    rest = tool and body[len(tool):]
    while rest:
        if not (m := re.match(rf' {BEHIND.pattern}(?= |$)', rest)):
            return False
        rest = rest[m.end():]
    return bool(tool)


def project(line, folder):
    m = re.fullmatch(r'(?:(npm|pnpm|yarn)(?: run)? |(make) )?(test|tests|build|dev|serve|start|lint)(?::([a-z0-9_-]+))?', line)
    python = line in ('pytest', 'python -m pytest', 'ruff check')
    if (not m and not python) or m and m[4] or private(line) or DANGER.search(line) or TASK_RISK.search(line):
        return None
    if line.startswith(('npm ', 'pnpm ')) and not line.startswith(('npm run ', 'pnpm run ')) and line not in ('npm test', 'npm start', 'pnpm test', 'pnpm start', 'pnpm dev', 'pnpm build', 'pnpm lint'):
        return None
    manager, make, name, _ = m.groups() if m else (None, None, 'test' if 'pytest' in line else 'lint', None)
    kind = TASK[name]
    names = [name] if manager or make else [name] + [n for n, k in TASK.items() if k == kind and n != name]
    if not (python or make) and (folder / 'package.json').exists():
        path = folder / 'package.json'
        text = contents(path, 500000)
        package = json.loads(text)
        scripts = package.get('scripts') if isinstance(package, dict) else None
        if isinstance(scripts, dict) and (key := next((k for k in names if k in scripts), None)):
            files = [definition(path, text)]
            if (not ordinary(kind, scripts[key]) or any(pre + key in scripts for pre in ('pre', 'post'))
                    or any((folder / x).exists() for x in ('.npmrc', '.yarnrc', '.yarnrc.yml', '.pnpmfile.cjs'))):
                return None
            manager = manager or ('pnpm' if (folder / 'pnpm-lock.yaml').is_file() else 'yarn' if (folder / 'yarn.lock').is_file() else 'npm')
            return Plan('project', (kind, manager, 'run', key), tuple(files))
    if not (manager or make) and (folder / 'pyproject.toml').exists():
        import tomllib
        path = folder / 'pyproject.toml'
        text = contents(path)
        config = tomllib.loads(text)
        files = (definition(path, text),)
        tools = config.get('tool', {})
        if isinstance(tools, dict):
            pytest = tools.get('pytest')
            if kind == 'test' and isinstance(pytest, dict) and isinstance(options := pytest.get('ini_options', {}), dict) and not options.get('addopts'):
                if not TASK_RISK.search(str(pytest)):
                    return Plan('project', (kind, 'python', '-m', 'pytest'), files)
            if kind == 'lint' and isinstance(tools.get('ruff'), dict) and not TASK_RISK.search(str(tools['ruff'])):
                return Plan('project', (kind, 'python', '-m', 'ruff', 'check'), files)
    if not (python or manager) and (folder / 'Makefile').exists() and not any((folder / x).exists() for x in ('GNUmakefile', 'makefile.inc')):
        recipes, key = {}, ''
        path = folder / 'Makefile'
        text = contents(path)
        for row in text.splitlines():
            if not row.strip() or row.lstrip().startswith('#') or re.fullmatch(r'\.PHONY: [\w -]+', row):
                continue
            if row.startswith('\t') and key:
                recipes[key].append(row.strip().removeprefix('@'))
            elif re.fullmatch(r'[\w-]+: *', row) and (key := row.rstrip()[:-1]) not in recipes:
                recipes[key] = []
            else:
                return None
        for key in names:
            files = [definition(path, text)]
            if len(recipes.get(key) or ()) == 1 and ordinary(kind, recipes[key][0]):
                return Plan('project', (kind, 'make', '-rR', '-f', 'Makefile', key), tuple(files))


def spoken(text):
    """Translate only complete, anchored requests, not a fragment of an instruction."""
    line = re.sub(r'(?ai)^(?:(?:can|could|would) you |please )?(?:please )?(?:(?:in|on) (?:the |my )?(?:terminal|console|powershell|command prompt|git bash),? )?', '', text)
    line = re.sub(r'(?ai) (?:in|on) (?:the |my )?(?:terminal|console|powershell|command prompt|git bash)$', '', line)
    line = re.sub(r'(?ai)^(?:run|execute|do|show me|show|check|print|give me|tell me)(?: the| my)? ', '', line)
    low = line.lower()
    if re.fullmatch(r"(?:what(?:'s| is) (?:the |my )?)?(?:git |repo |repository )?status", low):
        return 'git status'
    if re.fullmatch(r"(?:(?:which|what) (?:git )?branch am i on|(?:the |my )?current (?:git )?branch|what(?:'s| is) (?:the |my )?current (?:git )?branch)", low):
        return 'git branch --show-current'
    if re.fullmatch(r'(?:list )?(?:all )?(?:git )?branches', low):
        return 'git branch -a' if 'all' in low else 'git branch'
    if re.fullmatch(r'(?:git )?(?:diff|changes|what changed|unstaged changes)', low):
        return 'git diff'
    if low in ('staged changes', 'staged diff', 'staged git diff'):
        return 'git diff --staged'
    if m := re.fullmatch(r'(?:list )?(?:last|latest|recent|past) (?:([1-9][0-9]?|three|five|ten) )?(?:git )?commits?', low):
        n = {'three':3, 'five':5, 'ten':10}.get(m[1], m[1] or (5 if low.endswith('s') else 1))
        return f'git log --oneline -{n}'
    if re.fullmatch(r"(?:where am i|(?:what|which) (?:folder|directory) am i in|(?:what(?:'s| is) )?(?:the |my )?current (?:working )?(?:directory|folder|path))", low):
        return 'pwd'
    if re.fullmatch(r"(?:list |show )?(?:the |all )?files(?: and folders)?(?: here| in (?:this|the current) (?:directory|folder))?|(?:list|what's in) (?:the |this |my )?(?:current )?(?:directory|folder)", low):
        return 'ls'
    if m := re.fullmatch(r"(?:(?:what|which) version of (\w+)(?: do i have| is installed| am i running| am i on)?|(?:what(?:'s| is) )?(?:the |my )?(\w+) version)", low):
        return (m[1] or m[2]) + ' --version'
    if m := re.fullmatch(r'where (?:is|can i find) ([\w.-]+)(?: installed)?', low):
        return 'where ' + m[1]
    if m := re.fullmatch(r'(?ai)(?:change (?:directory|folder) to|go (?:to|into)|cd into) ([\w./\\-]+)', line):
        return 'cd ' + m[1]
    if m := re.fullmatch(r'(?ai)(?:read(?: me)? |contents of )([\w./\\-]+)', line):
        return 'cat ' + m[1]
    if low in ('go up a folder', 'go up one directory', 'go up a directory', 'go up one level'):
        return 'cd ..'
    if low in ('list npm packages', 'list installed npm packages', 'npm dependencies', 'list dependencies'):
        return 'npm ls'
    if re.fullmatch(r'(?ai)show (?:me )?(?:the )?[\w./\\-]+\.\w+', text):
        return 'cat ' + line
    if low in ('the tests', 'tests', 'test suite', 'unit tests', 'project tests', 'test this project', 'tests here'):
        return 'test'
    if re.fullmatch(r'(?:start |launch |spin up )?(?:the |my )?(?:local )?(?:dev|development) server(?: here)?', low):
        return 'dev'
    if m := re.fullmatch(r'(build|lint|tests?)(?: (?:in |for )?(?:the|this|my) (?:project|repo|app|code|folder)| here| it| this)', low):
        return m[1]
    return line


# What people say before they begin. Only in front, never inside: there it can belong to the message
FILLERS = re.compile(r'(?ai)^(?:(?:hey|hi|ok(?:ay)?|so|well|uh+|um+|hm+|er|ugh|oh|yeah|yo|alright|right|like|now|just|please|pls|(?:can|could|would) you)[, ]+)+')
HAILED = re.compile(rf'(?ai)^(?:[a-z]+[, ]+){{0,3}}?(?:hey|hi|hello|ok(?:ay)?),? {WHO}[:,]? +(?!(?:code|cli|is|was|has|had|does|keeps|won.?t|just|still)\b)(.+)')


def addressed(text):
    """Bind a literal message and its recipient together, including for foreground selection."""
    if (hail := HAILED.fullmatch(text)) and FILLERS.sub('', text).lower().startswith(hail[1].lower()):
        return hail[1].lower().split()[0], hail[2]
    text = FILLERS.sub('', text)
    if m := TO_AGENT.fullmatch(text):
        who, message = m[1] or m[2], m[3]
    elif m := QUOTED.fullmatch(text):
        who, message = m[2], m[1]
    elif m := AGENT.fullmatch(text):
        return m[1].lower().split()[0], m[2]
    else:
        return None
    if len(message) > 1 and message[0] == message[-1] == '"':
        message = message[1:-1]
    return who.lower().split()[0], message


def explicit_read(text, folder):
    """A dictated line must pass the literal grammar whole. Never unwrap it into a project task or cd."""
    text = re.sub(r'(?ai)^(?:please )?(?:in (?:the |my )?(?:terminal|console|shell),? )?', '', text)
    if m := ENTER.fullmatch(text):
        line = m[1] or m[2]
        if len(line) > 1 and line[0] == line[-1] == '"':
            line = line[1:-1]
        elif line.endswith('.') and line.startswith('git '):
            line = line[:-1]
        action = read_plan(line, folder)
        if action and action.kind == 'read':
            return action


def plan(text, folder):
    if not text or len(text) > 800 or not text.isprintable():
        return None
    if STOP_IT.fullmatch(text):
        return Plan('stop')
    if target := addressed(text):
        who, message = target
        if private(message) or DANGER.search(message) or COMMITMENT.search(message) or message.startswith('/'):
            return None
        try:
            if lent('pair', 'addon').Addon(None).words(message, who) == message:
                return Plan('agent', (who, message))
        except RuntimeError:
            pass
        return None
    if not text.isascii() or not folder:
        return None
    try:
        if action := explicit_read(text, folder):
            return action
        line = spoken(text.removesuffix('?') if re.match(r'(?i)(what|where|which|can|could|would)\b', text) else text)
        asking = re.search(r'(?i)\b(?:show|check|print|give|tell|what|where|which|list|read)\b', text)
        if read := read_plan(line, folder):
            return read if not asking or read.kind == 'read' else None
        if not asking or line == 'ruff check' and text.lower().endswith(line):
            return project(line.lower(), folder)
    except (OSError, ValueError):
        return None


def proposed(line, folder):
    """Reinterpret a planner's single literal line as data; leave every other step to the card."""
    if folder and line.endswith('\n'):
        try:
            action = read_plan(line[:-1], folder)
            if action and action.kind == 'read':
                return action
        except (OSError, ValueError):
            return None
