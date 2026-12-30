"""Local worktrees for the agent list. No checkout in the user's folder, no remote operations."""
import os
import re
import sys
import tempfile
import time
from pathlib import Path

from agentdesk import job_name
import deeds
import pc
import projectrun


def read(folder, *args):
    out = deeds.git(folder, *args)
    if out is None:
        raise pc.Trouble(f'Git could not {args[0]} in {folder.name}. I stopped there.')
    return out.rstrip('\n')


def identity(folder):
    import workers
    if (not folder.is_absolute() or str(folder).startswith(('\\\\', '//')) or workers.place(folder) != folder
            or not projectrun.local(folder) or not (folder / '.git').exists() or not projectrun.local(folder / '.git')):
        raise pc.Trouble('I need a local Git project, not a link.')
    mark = (folder / '.git').stat()
    return [mark.st_dev, mark.st_ino]


def base(root):
    top, sha = read(root, 'rev-parse', '--show-toplevel', 'HEAD').splitlines()
    if Path(top) != root or not re.fullmatch('[0-9a-f]{40,64}', sha):
        raise pc.Trouble('Open the top folder of a project with a Git commit first.')
    return sha


def branch(pack, n):
    return f"terppilot/{pack['key']}/{n}"


def tree(pack, n):
    root = Path(pack['root'])
    return root.with_name(f"{root.name}-tp-{pack['key']}-{n}")


def create(pack, n):
    root, path = Path(pack['root']), tree(pack, n)
    if os.path.lexists(path):
        raise pc.Trouble('The new worktree name is already taken.')
    read(root, 'worktree', 'add', '--no-track', '-b', branch(pack, n), str(path), pack['base'])
    return identity(path)


def check(pack, n, job):
    path = tree(pack, n)
    if (identity(path) != job['tree'] or read(path, 'symbolic-ref', 'HEAD') != 'refs/heads/' + branch(pack, n)):
        raise pc.Trouble(f'Agent {n} changed worktree or branch; I stopped there.')
    return path


def touched(pack, n, job):
    path = check(pack, n, job)
    changed = read(path, 'diff', '--no-ext-diff', '--no-textconv', '--no-renames', '--name-only', '-z', pack['base'], '--')
    added = read(path, 'ls-files', '--others', '--exclude-standard', '-z')
    return set((changed + added).split('\0')) - {''}


def candidate(pack, n, job):
    path = tree(pack, n)
    if identity(path) != job['tree']:
        raise pc.Trouble(f'Agent {n} changed worktree; I stopped there.')
    rows = read(path, 'status', '--porcelain=v2', '--branch', '--untracked-files=normal', '--ignore-submodules=all').splitlines()
    head = next((s.removeprefix('# branch.oid ') for s in rows if s.startswith('# branch.oid ')), '')
    if not re.fullmatch('[0-9a-f]{40,64}', head) or '# branch.head ' + branch(pack, n) not in rows:
        raise pc.Trouble(f'Agent {n} changed branch; I stopped there.')
    if any(not line.startswith('# ') for line in rows):
        raise pc.Trouble(f'Agent {n} has uncommitted files; commit them there before joining.')
    if head == pack['base'] or deeds.git(path, 'merge-base', '--is-ancestor', pack['base'], head) is None:
        raise pc.Trouble(f'Agent {n} has no new commit based on this list.')
    return head


def python(*args):
    exe = sys.executable if Path(sys.executable).name.lower() in ('python.exe', 'python3.exe') else projectrun.tool('python')
    if not exe:
        raise projectrun.missing('python')
    return [exe, '-B', *args]


def tests(folder):
    """Use the terminal's safe task resolver, never an instruction from the agent's reply."""
    import termflow
    if (folder / 'package.json').is_file() or (folder / 'pyproject.toml').is_file():
        try:
            plan = termflow.project('test', folder)
        except (OSError, ValueError, TypeError):
            plan = None
        if plan:
            _, tool, *args = plan.args
            if tool == 'python':
                return python(*args)
            if tool == 'npm' and (node := projectrun.tool('node')):
                cli = Path(node).parent / 'node_modules/npm/bin/npm-cli.js'
                if cli.is_file():
                    return [node, str(cli), *args]
            if exe := projectrun.tool(tool):
                return [exe, *args]
    if (folder / 'pytest.ini').is_file():
        return python('-m', 'pytest')
    for sub in ('tests', '.'):
        place = folder / sub
        if place.is_dir() and projectrun.local(place) and any(place.glob('test*.py')):
            return python('-m', 'unittest', 'discover', '-s', sub)
    raise pc.Trouble('I could not identify a project test command; nothing was joined.')


def passed(folder, command, stopped):
    import playtest
    import workers
    env = {k: v for k, v in workers.plain_env().items() if not k.startswith(('GIT_', 'PYTHON', 'NODE_OPTIONS'))}
    env.update(GIT_ALLOW_PROTOCOL='none', GIT_TERMINAL_PROMPT='0', CI='1')
    with tempfile.TemporaryDirectory() as temp:
        run = playtest.Running(command, str(folder), Path(temp) / 'tests.log', env=env)
        end = time.monotonic() + 120
        while run.alive:
            if stopped() or time.monotonic() >= end:
                run.stop()
                run.p.wait(timeout=5)
                raise pc.Trouble('The tests stopped before finishing; I did not join that branch.')
            time.sleep(.1)
        return run.p.returncode == 0 and ('unittest' not in command or re.search(r'Ran [1-9]\d* tests? in ', run.text()))


def join(pack, ready, approve, stopped, record):
    """List order. Only a tested commit can advance the dedicated ref, by compare-and-swap."""
    root = Path(pack['root'])
    name = branch(pack, 'joined')
    ref = 'refs/heads/' + name
    previous = pack.get('joined', '')
    command = tests(root)
    approve('Join locally and run project code after each branch', [str(root), name, ' '.join(command),
            'These tests are not sandboxed.', *(f'Agent {n}: {job["task"]} ({head})' for n, job, head in ready)])
    for n, job, head in ready:
        if stopped() or candidate(pack, n, job) != head or stopped():
            raise pc.Trouble(f'Agent {n} changed or you stopped me; I left that branch out.')
        parent = previous or pack['base']
        try:
            merged = read(root, 'merge-tree', '--write-tree', parent, head)
        except deeds.Clash:
            record(job, 'clash', '')
            return f'{job_name(n, job)}: its branch clashes with the changes already joined.'
        sha = read(root, 'commit-tree', merged.splitlines()[0], '-p', parent, '-p', head, '-m', f'Join agent {n}')
        trial = tree(pack, 'test-' + sha[:12])
        if stopped() or os.path.lexists(trial):
            raise pc.Trouble('I stopped before starting the tests.')
        read(root, 'worktree', 'add', '--detach', str(trial), sha)
        if stopped() or tests(trial) != command or stopped():
            raise pc.Trouble('The test command changed or you stopped me; I did not run it.')
        if not passed(trial, command, stopped):
            record(job, 'red', '')
            return f'{job_name(n, job)}: its tests failed, so I left its changes out.'
        if (stopped() or read(trial, 'rev-parse', 'HEAD') != sha or read(trial, 'diff', '--name-only', 'HEAD', '--')
                or f'branch {ref}' in read(root, 'worktree', 'list', '--porcelain').splitlines() or stopped()):
            raise pc.Trouble(f'I stopped before joining agent {n}; the test copy or target changed.')
        read(root, 'update-ref', '--no-deref', ref, sha, previous or '0' * len(sha))
        record(job, 'joined', sha)
        previous = sha
    return f'Joined {len(ready)} locally on {name}; the tests passed after each branch.'
