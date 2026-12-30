"""Name the Windows suite entries to try first, not a replacement for the release gate.

    python lab/affected.py BASE [HEAD]              JSON, including exact split entries
    python lab/affected.py BASE [HEAD] --windows    the hidden-desktop jobs instead

Compare two commits (not working files). Use a known green BASE: an unrelated or
inherited failure need not be reachable from the diff. An unknown change means all.
No code from either revision is executed. The farm applies select() to the plan
that each guest actually discovered, not to the tool checkout's list.
"""
import argparse
import ast
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple


class Impact(NamedTuple):
    changed: tuple = ()
    reached: frozenset = frozenset()
    reason: str = ''


# These read the whole tree or exercise contracts not expressed as Python imports.
ALWAYS = {'files', 'explorer', 'voice/rules.py', 'check_test.py', 'whole_test.py',
          'handsgate_test.py', 'docs_test.py', 'release_test.py'}
CORE = {'app', 'pilot', 'host', 'effects', 'door', 'privacy', 'parts', 'setup', 'start'}


def scope(paths):
    if not paths:
        return 'no changed files'
    for path in paths:
        if re.fullmatch(r'lab/\w+_test\.py', path):
            continue
        if not re.fullmatch(r'src/\w+\.py', path) or Path(path).stem in CORE:
            return f'shared or unmodelled file: {path}'
    return ''


def references(source):
    """Use stems on purpose: two modules with the same name both count."""
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.update(node.module.split('.'))
            if node.module in ('lab', 'src'):
                names.update(entry.name for entry in node.names)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for entry in node.names:
                names.update(entry.name.split('.'))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith('.py'):
            # Reading a file by name notices edits to it, but does not import its dependencies.
            names.add('@' + Path(node.value.replace('\\', '/')).stem)
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ''
            arg = node.args[0] if node.args else None
            literal = arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else ''
            if name in ('__import__', 'import_module', 'run_module') and literal:
                names.update(literal.split('.'))
            elif name in ('__import__', 'import_module', 'run_module', 'run_path', 'exec', 'spec_from_file_location'):
                names.add('*')
            elif name in ('glob', 'rglob') and (not literal or literal.endswith(('.py', '*'))):
                names.add('@*')
    return names


def trace(paths, tree, *, deps=references):
    """Reverse closure, including local imports, test helpers and dynamic loaders."""
    if reason := scope(paths):
        return Impact(reason=reason)
    if any(p not in tree for p in paths):
        return Impact(reason='missing module')
    users = defaultdict(set)
    for path, content in tree.items():
        try:
            for name in deps(content):
                users[name].add(path)
        except (SyntaxError, ValueError, RecursionError):
            return Impact(reason=f'could not read {path}')
    loaders = users['*'] | users['@*']
    # Application plug-ins can load production modules, not the lab's test scripts.
    # Explicit imports of a test still count, wherever they are.
    if all(p.startswith('lab/') for p in paths):
        loaders = {p for p in loaders if p.startswith('lab/')}
    reached = set(paths) | loaders
    for path in paths:
        reached.update(users['@' + Path(path).stem])
    pending = list(reached)
    while pending:
        for path in users[Path(pending.pop()).stem] - reached:
            reached.add(path)
            pending.append(path)
    return Impact(tuple(paths), frozenset(reached))


def select(impact, plan, windows=None):
    """Keep all arguments, duplicates and ordering. An unmatched diff cannot mean success."""
    if impact.reason or not impact.changed:
        return plan
    if windows is not None and any(p.startswith('src/') for p in impact.changed):
        return plan  # an installed program may be started even without importing it
    files = {t: windows[t] if windows is not None else t.split()[0] for t in plan}
    direct = {p[4:] for p in impact.changed if p.startswith('lab/')}
    if not direct <= set(files.values()):
        return plan
    related = {t for t, file in files.items() if 'lab/' + file in impact.reached}
    if not related - ALWAYS:
        return plan
    return [t for t in plan if t in related or files[t] in ALWAYS]


def compare(repo, base, head, cache=None):
    """Read committed blobs in one batch. Replays can reuse the imports of identical blobs."""
    def git(*args, data=None):
        return subprocess.run(['git', '-C', str(repo), *args], input=data, capture_output=True, check=True, timeout=30).stdout

    try:
        before, after = [git('rev-parse', '--verify', '--end-of-options', rev + '^{commit}').strip().decode() for rev in (base, head)]
        changes = git('diff', '--name-status', '-z', '--no-renames', before, after).decode().split('\0')[:-1]
        if any(status != 'M' for status in changes[::2]):
            return Impact(reason='added, removed, renamed or replaced file')
        paths = changes[1::2]
        if reason := scope(paths):
            return Impact(reason=reason)
        tree = {}
        for row in git('ls-tree', '-rz', after, '--', 'src', 'lab').split(b'\0')[:-1]:
            meta, path = row.split(b'\t', 1)
            if path.endswith(b'.py'):
                mode, kind, oid = meta.split()
                if kind != b'blob' or not mode.startswith(b'100'):
                    return Impact(reason='not a regular Python file')
                tree[path.decode()] = oid
        if cache is None:
            cache = {}
        needed = set(tree.values()) - cache.keys()
        if needed:
            raw = git('cat-file', '--batch', data=b'\n'.join(needed) + b'\n')
            at = 0
            for oid in needed:
                end = raw.index(b'\n', at)
                got, kind, size = raw[at:end].split()
                if got != oid or kind != b'blob':
                    return Impact(reason='missing blob')
                at = end + 1 + int(size)
                cache[oid] = references(raw[end + 1:at])
                at += 1
        return trace(paths, tree, deps=cache.__getitem__)
    except (OSError, subprocess.SubprocessError, SyntaxError, ValueError, RecursionError) as e:
        return Impact(reason=f'could not resolve diff: {type(e).__name__}')


def window_files(hidden):
    files = {t: f'{t}_test.py' for t in hidden.THERE}
    files.update({t: args[0] for t, args in hidden.LOOKS.items() if t in files})
    files.update({t: args[0] for t, (args, _) in hidden.GUEST.items()})
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base')
    parser.add_argument('head', nargs='?', default='HEAD')
    parser.add_argument('--windows', action='store_true')
    args = parser.parse_args()
    import check
    impact = compare(check.TOP, args.base, args.head)
    windows = None
    if args.windows:
        import hidden
        windows = window_files(hidden)
    # A list from one revision cannot safely name all the tests in another.
    manifests = ['lab/check.py', 'lab/hidden.py'] if args.windows else ['lab/check.py']
    if not impact.reason:
        try:
            rev = subprocess.run(['git', '-C', str(check.TOP), 'rev-parse', '--verify', '--end-of-options', args.head + '^{commit}'],
                                 check=True, capture_output=True, timeout=10).stdout.strip().decode()
            subprocess.run(['git', '-C', str(check.TOP), 'diff', '--quiet', rev, '--', *manifests],
                           check=True, capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            print(json.dumps(dict(all=True, reason='target manifest not available in this checkout', tests=None)))
            return
    plan = sorted(windows) if windows is not None else [*check.TESTS, 'files', 'explorer']
    chosen = select(impact, plan, windows)
    print(json.dumps(dict(all=chosen == plan, reason=impact.reason or ('use the full plan' if chosen == plan else ''), tests=chosen)))


if __name__ == '__main__':
    main()
