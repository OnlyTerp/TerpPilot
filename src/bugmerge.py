"""A single HEAD file, or one already conflicted local merge. No fetch or model-supplied Git arguments."""
import os
import re
import tempfile
from pathlib import Path

import bugcause
import bugmate
import playtest
import selfcode
import termflow
import undo
from bugmate import CHANGED, Source, Uncertain


class Repository:
    def __init__(self, scratch, folder):
        look = playtest.lent('repo', 'look')
        tool = playtest.lent('git', 'tool')
        look.guard(str(folder))
        self.git = tool.Git(scratch)
        exe = look.find()
        if not exe or Path(exe).resolve().is_relative_to(folder):
            raise Uncertain('I could not verify an installation of Git outside this project.')
        checked = look.Git(scratch)
        checked.ready()
        if checked.exe != exe:
            raise Uncertain(CHANGED)
        self.git.path = checked.exe
        repo = self.repo = self.git.open(str(folder))
        if not repo or Path(repo.top) != folder or Path(repo.dir) != folder / '.git' or not termflow.local(Path(repo.dir)):
            raise Uncertain('I need a local Git project with its own history here.')
        self.dir = Path(repo.dir)
        self.head = self.run('rev-parse', '--verify', 'HEAD').text
        if not re.fullmatch('[0-9a-f]{40,64}', self.head):
            raise Uncertain('I could not identify the last commit.')

    def run(self, *args):
        answer = self.git.run(self.repo, *args)
        if answer.code:
            raise Uncertain('Git could not complete that operation.')
        return answer

    def file(self, ref):
        if self.run('cat-file', '-t', ref).text != 'blob' or not 0 < int(self.run('cat-file', '-s', ref).text) <= 512000:
            raise Uncertain('I cannot verify that file in Git.')
        text = self.run('cat-file', 'blob', ref).raw.decode('utf-8')
        if termflow.private(text):
            raise Uncertain('I cannot use a private file from Git.')
        return text

    def same(self, head):
        if not self.git.alike(self.repo) or self.run('rev-parse', 'HEAD').text != head:
            raise Uncertain(CHANGED)

    def merge_head(self):
        data = termflow.contents(self.dir / 'MERGE_HEAD', 100).strip()
        if not re.fullmatch('[0-9a-f]{40,64}', data):
            raise Uncertain('I need a single merge in progress here.')
        return data

    def status(self):
        return self.run('status', '--porcelain', '-z', '--no-renames', '--untracked-files=no', '--ignore-submodules=all').parts()

    def can_merge(self):
        tool = playtest.lent('git', 'tool')
        if (self.repo.starts or self.repo.hooks or any(self.repo.config.get(k, '').casefold() not in ('', 'false', 'no', '0')
                for k in ('commit.gpgsign', 'rerere.enabled', 'core.sparsecheckout'))
                or any(k.startswith('hook.') or tool.STARTS.fullmatch(k) and not k.startswith(('credential.', 'filter.')) for k in self.repo.config)
                or any((self.dir / n).exists() for n in ('rebase-merge', 'rebase-apply', 'MERGE_AUTOSTASH', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'index.lock'))):
            raise Uncertain('I cannot safely finish this merge with the current Git settings.')
        self.run('var', 'GIT_AUTHOR_IDENT')
        self.run('var', 'GIT_COMMITTER_IDENT')


def create(actor, seen, text):
    folder = seen.folder
    path = folder / seen.file
    if (not selfcode.FILE.fullmatch(seen.file) or not seen.file.isascii() or termflow.private(seen.file)
            or any(part.casefold() in playtest.SKIP for part in Path(seen.file).parts)
            or bugmate.privacy.names.hides(title=str(path)) or not bugmate.local_folder(path.parent) or os.path.lexists(path)):
        raise Uncertain(CHANGED)
    with path.open('xb') as file:
        file.write(text.encode('utf-8'))
    after = Source.load(seen)
    if not after or after.text != text:
        raise Uncertain('I could not verify the recovered file.')

    def back():
        if not actor.approve('Undo my recovery and remove the file I created', str(path)):
            raise PermissionError('undo recovery')
        actor.check()
        if Source.load(seen) != after:
            raise undo.Left('That file changed again, so I left it alone.')
        path.unlink()
    actor.past.add('files', 'the recovery of ' + seen.file, back)
    return after


def resolution(goal, source, repo, name, propose):
    ours = re.search(r'(?i)\b(?:ours|our(?: version| side| changes)|current(?: version| side| changes)|head)\b', goal)
    theirs = re.search(r'(?i)\b(?:theirs|their(?: version| side| changes)|incoming|other branch)\b', goal)
    if ours and theirs:
        raise Uncertain('Which side should I keep in the conflict, ours or incoming?')
    pattern = re.compile(r'(?ms)^<<<<<<< [^\n]+\n(.*?)^=======\r?\n(.*?)^>>>>>>> [^\n]+(?:\n|\Z)')
    text, count = pattern.subn(lambda m: m[1 if ours else 2], source.text)
    if not count or re.search(r'(?m)^(?:<<<<<<<|=======|>>>>>>>|\|{7})', text):
        raise Uncertain('I could not verify all the conflict markers.')
    # Do not silently discard manual resolutions on failure. Both possible
    # versions must match the original stages, not just the conflict markers.
    for stage in (2, 3):
        side = pattern.sub(lambda m: m[stage - 1], source.text)
        if side.replace('\r\n', '\n') != repo.file(f':{stage}:{name}').replace('\r\n', '\n'):
            raise Uncertain('There are edits outside the conflict; I left the merge alone.')
    if not ours and not theirs:
        if count != 1:
            raise Uncertain('Which side should I keep in these conflicts, ours or incoming?')
        text = propose()
        if text and '\r\n' in source.text:
            text = text.replace('\n', '\r\n')
    return text


def message(goal):
    hit = re.search(r"""(?i)\b(?:message|commit (?:called|named|as))\s*[:=]?\s*['"“‘]([^'"”’\r\n]{1,140})['"”’]""", goal)
    if hit and not termflow.private(hit[1]) and hit[1].isprintable() and hit[1].strip() == hit[1]:
        return hit[1]
    # Said aloud there are no quotes: "finish the merge with a commit, message, merge reverse charge for B2B."
    hit = re.search(r"(?i)\bcommit\b(?! the\b)[^.!?\r\n]{0,40}\bmessage\b\s*[,:.]?\s*(?=\S)(?!(?:that|which|is|should|must|can|for|to|about|of|as|in|and|you|i)\b)([^.!?\"'“”‘’\r\n]{3,100})(?:[.!?]|$)", goal)
    if not hit or termflow.private(hit[1]) or not hit[1].isprintable():
        return ''
    said = hit[1].strip(' ,;:')
    if ' ' not in said:
        return ''
    return said[:1].upper() + said[1:]


def commit_files(actor, folder, changes, title, check, original, tag=''):
    """Only named, already tracked files. Never stage unrelated files, advance a tag or publish."""
    with tempfile.TemporaryDirectory() as scratch:
        repo = Repository(scratch, folder)
        repo.can_merge()
        branch = repo.run('symbolic-ref', '--short', 'HEAD').text
        names = sorted(changes)
        if (repo.head, branch) != original:
            raise Uncertain(CHANGED)

        def ready():
            check()
            repo.same(repo.head)
            if (not title or termflow.private(title) or not title.isprintable() or (repo.dir / 'MERGE_HEAD').exists()
                    or repo.run('symbolic-ref', '--short', 'HEAD').text != branch
                    or sorted(repo.status()) != [' M ' + name for name in names]
                    or any(Source.load(bugmate.Seen(None, folder, (), file=n), bugmate.PROJECT_TEXT) != changes[n] for n in names)):
                raise Uncertain('I cannot verify that only the intended files would be committed.')
            if tag and (not re.fullmatch(r'v?\d+\.\d+\.\d+', tag) or repo.run('tag', '--list', tag).text):
                raise Uncertain('I cannot create that tag without replacing an existing one.')

        ready()
        detail = f'{folder} on {branch}\n{title}\n' + '\n'.join(names)
        if not actor.approve('Commit only these changes locally' + (f' and create local tag {tag}' if tag else '') + '. No push', detail):
            return 'unproven', 'I saved the changes but did not commit them.'
        ready()
        repo.run('commit', '--only', '-m', title, '--', *names)
        now = repo.run('rev-parse', 'HEAD').text
        if (repo.run('show', '-s', '--format=%P', now).text != repo.head or repo.run('show', '-s', '--format=%s', now).text != title
                or sorted(repo.run('diff', '--name-only', '-z', '--no-ext-diff', repo.head, now).parts()) != names or repo.status()
                or any(repo.file(now + ':' + n).replace('\r\n', '\n') != changes[n].text.replace('\r\n', '\n') for n in names)):
            return 'unproven', 'Git made a commit but I could not verify its contents.'
        check()
        if tag:
            repo.same(now)
            repo.run('tag', '--no-sign', tag, now)
            if repo.run('rev-parse', 'refs/tags/' + tag).text != now:
                return 'unproven', 'I could not verify the tag on the new commit.'
        repo.same(now)
        check()
        return 'done', f'committed locally on {branch}' + (f' and tagged it {tag}.' if tag else '.')


def merge(actor, seen, source, test, goal, unchanged, current, files, repo, propose):
    name = seen.file
    if not test or not source or repo.status() != ['UU ' + name]:
        raise Uncertain('I need one conflicted file, a matching test and no other pending tracked changes.')
    incoming = repo.merge_head()
    repo.can_merge()
    branch = repo.run('symbolic-ref', '--short', 'HEAD').text
    if (wanted := re.search(r'(?i)\bmerge into ([\w.-]+)', goal)) and wanted[1] != branch:
        raise Uncertain('The merge is on a different branch.')
    new = resolution(goal, source, repo, name, propose)
    if new is None:
        return 'declined', 'I left the existing merge alone.'
    patch, _ = selfcode.review(name, source.text, new)
    index = (repo.dir / 'index').stat().st_mtime_ns

    def pending():
        repo.same(repo.head)
        if (incoming != repo.merge_head() or index != (repo.dir / 'index').stat().st_mtime_ns
                or repo.run('symbolic-ref', '--short', 'HEAD').text != branch):
            raise Uncertain(CHANGED)

    title = message(goal) or 'Resolve merge in ' + name
    if not actor.approve('Resolve this file and commit the merge locally if tests pass. On failure I will abort the entire merge',
                         f'{source.path} on {branch}\n{repo.head[:10]} + {incoming[:10]}\n{title}\n{patch}'):
        return 'declined', 'I left the existing merge alone.'
    if not actor.approve('Run this project code. Only run code you trust', test.card):
        return 'declined', 'I did not start the resolution.'
    unchanged()
    pending()
    after = source
    try:
        after = source.replace(seen, new, current)
        files[name] = after.stamp[-1]
        code, output = test.execute(after, current)
        if not test.passed(code, output):
            raise Uncertain('The test did not pass.')
        pending()
        current()
        if Source.load(seen) != after or selfcode.inventory(seen.folder, actor.check) != files:
            raise Uncertain('The project changed outside the resolution.')
        repo.run('add', '--', name)
        current()
        repo.same(repo.head)
        if (repo.merge_head() != incoming or repo.run('diff', '--cached', '--no-ext-diff', '--name-only', '-z').parts() not in ([], [name])
                or repo.file(':' + name).replace('\r\n', '\n') != new.replace('\r\n', '\n')):
            raise Uncertain(CHANGED)
        repo.run('commit', '--no-edit', '-m', title)
    except BaseException as error:
        # Stop is not permission to strand a half-staged merge. Cleanup uses
        # only the transaction he approved, never a changed HEAD or a new merge.
        try:
            repo.same(repo.head)
            others = [row for row in repo.status() if row[3:] != name]
            # Git's merge --abort preserves unrelated unstaged edits. Never reset
            # a new staged change or overwrite a user's newer resolution.
            if (repo.merge_head() != incoming or repo.run('symbolic-ref', '--short', 'HEAD').text != branch or Source.load(seen) != after
                    or any(not row.startswith(' ') for row in others)):
                raise Uncertain(CHANGED)
            repo.run('merge', '--abort')
            if (repo.dir / 'MERGE_HEAD').exists() or repo.status() != others:
                raise Uncertain(CHANGED)
            if others:
                return 'fail', 'I aborted the whole merge. Other unstaged changes remain; review them before continuing.'
        except (OSError, ValueError, RuntimeError, Uncertain):
            raise Uncertain('I could not verify a safe merge rollback. Inspect the repository before continuing.') from error
        if isinstance(error, (OSError, RuntimeError, ValueError, Uncertain)):
            return 'fail', 'I could not prove the resolution; I aborted the whole merge.'
        raise
    parents = repo.run('show', '-s', '--format=%H %P', 'HEAD').text.split()
    if (parents[1:] != [repo.head, incoming] or repo.run('show', '-s', '--format=%s', 'HEAD').text != title
            or (repo.dir / 'MERGE_HEAD').exists() or repo.status()
            or selfcode.inventory(seen.folder, actor.check) != files):
        return 'unproven', 'Git committed, but I could not verify the final merge and its diff.'
    def back():
        if not actor.approve('Undo this merge with a new local revert commit', str(seen.folder) + '\n' + parents[0]):
            raise PermissionError('undo merge')
        actor.check()
        with tempfile.TemporaryDirectory() as scratch:
            again = Repository(scratch, seen.folder)
            again.can_merge()
            if again.head != parents[0] or again.status() or (again.dir / 'MERGE_HEAD').exists():
                raise undo.Left('Git changed again, so I left it alone.')
            again.run('revert', '--no-edit', '-m', '1', parents[0])
            if again.status() or again.run('rev-parse', 'HEAD^{tree}').text != again.run('rev-parse', repo.head + '^{tree}').text:
                raise undo.Left('I could not verify the revert.')
    # An ours-only resolution can have the exact pre-merge tree. Reverting
    # that empty diff cannot restore anything and can leave REVERT_HEAD set.
    if repo.run('rev-parse', 'HEAD^{tree}').text != repo.run('rev-parse', repo.head + '^{tree}').text:
        actor.past.add('files', 'the merge in ' + name, back)
    return 'done', f'Resolved {name}, passed the test and finished the local merge.'


def apply(actor, seen, source, test, goal, action, unchanged, current, files, propose):
    with tempfile.TemporaryDirectory() as scratch:
        repo = Repository(scratch, seen.folder)
        if action == 'merge':
            return merge(actor, seen, source, test, goal, unchanged, current, files, repo, propose)
        name = seen.file
        if (repo.dir / 'MERGE_HEAD').exists() or not selfcode.FILE.fullmatch(name):
            raise Uncertain('I cannot restore a file during a merge.')
        if not repo.run('ls-tree', 'HEAD', '--', name).text.startswith(('100644 blob ', '100755 blob ')):
            raise Uncertain('I cannot find that regular file in the last commit.')
        text = repo.file(repo.head + ':' + name)
        if source and source.text == text:
            return 'answer', 'That file already matches the last commit.'
        patch, _ = selfcode.review(name, source.text if source else '', text)
        question = 'Restore this file from Git and keep a local backup for undo' if source else 'Recover this missing file from the last Git commit'
        if not actor.approve(question, f'{seen.folder / name}\n{repo.head[:10]}\n{patch}'):
            return 'declined', 'I did not restore it.'
        unchanged()
        repo.same(repo.head)
        if source:
            if source.text.startswith('\ufeff') != text.startswith('\ufeff'):
                raise Uncertain('The file encoding changed; I left it alone.')
            change = bugcause.Change(0, source.text.removeprefix('\ufeff'), text.removeprefix('\ufeff'))
            after = bugmate.edited(actor, seen, source, change, current)
        else:
            after = create(actor, seen, text)
        files[name] = after.stamp[-1]
        try:
            checked = False
            if test and actor.approve('Run this project code. Only run code you trust', test.card):
                current()
                checked = test.passed(*test.execute(after, current))
            current()
            repo.same(repo.head)
            if selfcode.inventory(seen.folder, actor.check) != files or Source.load(seen) != after:
                raise Uncertain(CHANGED)
        except (OSError, RuntimeError, ValueError, Uncertain):
            return 'unproven', 'I restored the file but could not verify the final project diff; say undo that to put it back.'
        if checked:
            return 'done', f'Restored only {name} from Git; the test passed.'
        return 'unproven', f'Restored {name} from Git but did not prove the test passed; say undo that to put it back.'
