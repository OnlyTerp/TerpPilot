"""Which lines of a brain are only looked up, and which stand before him as a question. Pure: made-up files, no terminal, no Git and no model."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import frontterm
import termflow
import termread

READS = r'''git status -sb
git --no-pager log -1 --format="%an %ad"
git log --author="Mina Roth" --since=yesterday --oneline
git log -n 5 -- app.py
git diff HEAD~1 --stat -- src
git remote -v
git remote get-url origin
git stash list
git branch --merged main
git tag -l
git reflog -10
git rev-list --count HEAD
git blame -L 1,10 README.md
git ls-files | Measure-Object -Line
git config user.name
git grep -n TODO
git status; git stash list
Get-Content app.py -TotalCount 2
Get-ChildItem -Force src
gci docs -Name -Recurse
dir /b docs
Get-ChildItem | Sort-Object Length -Descending | Select-Object -First 1
(Get-ChildItem docs -Recurse -File).Count
Select-String -Path *.py -Pattern "TODO"
Get-ChildItem -Recurse -Filter *.py | Select-String TODO
findstr /n /s "TODO" *.py
Get-Command git | Select-Object -ExpandProperty Source
Test-Path notes.txt
(Get-Content README.md | Measure-Object -Word).Words
git config --get remote.origin.url
Select-String -Path README.md -Pattern '^#' | ForEach-Object { $_.Line }
Get-ChildItem -Recurse -Filter *.py | Get-Content | Measure-Object -Line
(Get-ChildItem src -Recurse -Filter *.py | Get-Content | Measure-Object -Line).Lines
git config user.name; git config user.email
Get-Content .gitignore
Test-Path .gitignore
git branch -vv -a
Get-ChildItem docs -Recurse -File | Select-String -Pattern setup | ForEach-Object { "$($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
git log --branches --not --remotes --oneline'''.splitlines()
ASKS = r'''git push
git fetch --dry-run
git branch new
git branch -d main
git branch -m a
git tag v2
git tag -d v1
git stash
git stash pop
git stash drop
git checkout main
git remote add a b
git remote show origin
git config user.name x
git config -l
git reflog expire --all
git reflog delete x
git diff --output=x
git diff --ext-diff
git show --textconv
git grep -O less x
git log --format=%GG
git show HEAD:.env
git -c core.pager=x log
git -C .. status
git diff --no-index a b
git log -- ../x
git log && git push
git log; rm -rf .
git log --exec=x
cat .env
cat ../x
Get-Content C:\x
Get-Content $HOME\x
type %TEMP%\x
Get-Content app.py -Wait
cat app.py > x
cat app.py | Out-File x
cat app.py | Set-Content x
ls | Remove-Item
ls | % { rm $_ }
Get-ChildItem | Sort-Object { rm x }
(rm x).Count
$(git push)
`git status`
git status & calc
git status || calc
git status | clip
Get-Command git | Invoke-Expression
Select-String -Path ../x -Pattern a
Select-String -Path .env -Pattern a
Select-String -Path app.py -Pattern "(a+)+b"
ls ..
ls \\server\x
rm x
npm install
npm test
python app.py
echo hi'''.splitlines() + ['git status\ngit push', 'git status\rgit push', 'git log \u202e', 'git status\x1b[A', 'git "status']


class Lines(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.at = Path(temp.name).resolve()
        for name, text in {'README.md': '# Shop\n', '.gitignore': '*.log\n', 'app.py': 'import json\n# TODO prices\nmain()\n', 'notes.txt': 'one\n', '.env': 'KEY=plum\n', 'src/till.py': 'x = 1\n# TODO tax\n', 'docs/a.md': 'a\n', 'docs/deep/b.md': 'b\n'}.items():
            (self.at / name).parent.mkdir(parents=True, exist_ok=True)
            (self.at / name).write_text(text)
        for part in (termflow, termread):
            if not hasattr((self.at).lstat(), 'st_file_attributes'):
                p = patch.object(part, 'local', lambda path: not path.is_symlink())
                p.start()
                self.addCleanup(p.stop)

    def shows(self, line):
        return '\n'.join(text for _, text in termread.say(termread.plan(line, self.at)))

    def test_what_only_looks(self):
        for line in READS:
            self.assertTrue(termread.plan(line, self.at), line)

    def test_all_else_is_asked(self):
        for line in ASKS:
            self.assertFalse(termread.plan(line, self.at), line)

    def test_without_a_known_folder(self):
        self.assertIsNone(termread.plan('git status', None))

    def test_answers(self):
        self.assertEqual(self.shows('Get-Content app.py -TotalCount 2'), 'import json\n# TODO prices')
        self.assertEqual(self.shows('Get-Content app.py | Select-Object -Last 1'), 'main()')
        self.assertEqual(self.shows('(Get-ChildItem docs -Recurse -File).Count'), '2')
        self.assertEqual(self.shows('Get-ChildItem docs -Name'), 'a.md\ndeep')
        self.assertIn('app.py:2: # TODO prices', self.shows('Select-String -Path *.py -Pattern todo'))
        self.assertIn('till.py:2: # TODO tax', self.shows('Get-ChildItem -Recurse -Filter *.py | Select-String TODO'))
        self.assertEqual(self.shows('cat app.py | Measure-Object -Line'), '3 lines')
        self.assertEqual(self.shows('(Get-Content app.py | Measure-Object -Word).Words'), '6 words')
        self.assertIsNone(termread.plan('(Get-Content app.py | Measure-Object -Sum).Sum', self.at))
        self.assertNotIn('.env', self.shows('Get-ChildItem -Force'))
        self.assertNotIn('plum', self.shows('Get-ChildItem -Recurse -Force | Select-String plum'))

    def test_words_for_git(self):
        self.assertEqual(termread.git(['branch', '--contains', 'main'], self.at), ['branch', '--contains', 'main'])
        self.assertIn('--no-ext-diff', termread.git(['log'], self.at))
        self.assertIn('-20', termread.git(['log'], self.at))
        self.assertEqual(termread.git(['log', '-n', '3', 'app.py'], self.at)[-2:], ['--', 'app.py'])

    def test_the_planner_is_told_once_to_write_it_plainly(self):
        for line in ("if (Test-Path .gitignore) { Get-Content .gitignore } else { 'none' }", 'Get-ChildItem | Where-Object { $_.Length -gt 10 }', '$x = Get-Content app.py'):
            self.assertIsNone(termread.plan(line, self.at), line)
            self.assertTrue(termread.could_be_plain(line), line)
        for line in ('rm x', 'Get-ChildItem | Remove-Item', 'git push', 'Get-Content a > b', 'Get-Content x | Set-Clipboard; npm test', 'python app.py', 'git stash; git stash pop', 'Get-Content x | iex'):
            self.assertFalse(termread.could_be_plain(line), line)

    def test_the_version_of_the_shell_in_front(self):
        shell = ((1, 0, 'powershell'),)
        for line in ('$PSVersionTable.PSVersion', '$PSVersionTable', '(Get-Host).Version', '$PSVersionTable.PSVersion.ToString()'):
            self.assertRegex(frontterm.shell_version(line, shell)[0][1]()[0], r'^Windows PowerShell \d+\.\d', line)
        for line in ('$PSVersionTable = 3', '$PSVersionTable; rm x', '$env:TOKEN'):
            self.assertIsNone(frontterm.shell_version(line, shell), line)
        self.assertIsNone(frontterm.shell_version('$PSVersionTable', ((1, 0, 'bash'),)))

    def test_what_is_kept_back_is_said(self):
        self.assertIn('Hidden and not listed here: 1 more', termread.say(termread.plan('Get-ChildItem -Force', self.at))[0][1])
        self.assertNotIn('Hidden', termread.say(termread.plan('Get-ChildItem', self.at))[0][1])

    def test_he_only_wants_it_typed(self):
        for text in ('type git status but don\'t run it', 'Type git log --oneline', 'just write git status there'):
            self.assertTrue(frontterm.ONLY_TYPED.search(text), text)
        for text in ('Type git status and press enter', 'type git diff, I want to see what moved', 'run git log', 'what did I change?'):
            self.assertFalse(frontterm.ONLY_TYPED.search(text), text)


if __name__ == '__main__':
    unittest.main()
