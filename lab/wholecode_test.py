"""A whole coding order: his unfinished work, his keys and his history come through it, and nobody's word counts as a proof.

Real folders, real Git, real test runs of a small Python project. The brain and the agent are scripted, also with wrong answers.
"""
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pc
import playtest
import register
import undo
import wholecode

ME = dict(GIT_AUTHOR_NAME='A', GIT_AUTHOR_EMAIL='a@example.test', GIT_COMMITTER_NAME='A', GIT_COMMITTER_EMAIL='a@example.test')
KEY = 'live-9f27c1d8a40b55e2'


def swap(path, raw, check):
    part = path.with_name('.part')
    part.write_bytes(raw)
    check()
    os.replace(part, path)


class Shop(unittest.TestCase):
    """price.py with one function, its test, a file with unfinished work of his, and an .env."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / 'corner-shop'
        self.root.mkdir()
        if os.name != 'nt' or 'ELSEWHERE_HOME' in os.environ:
            self.enterContext(patch.object(register, 'replace', swap))
        self.put('price.py', 'def total(items):\n    return sum(items)\n\n\ndef label(cents):\n    return f"{cents} cents"\n')
        self.put('tests/__init__.py', '')
        self.put('tests/test_price.py', 'import unittest\nfrom price import total\n\n\nclass Price(unittest.TestCase):\n    def test_total(self):\n        self.assertEqual(6, total([1, 2, 3]))\n')
        self.put('notes.py', 'A = 1\nB = 2\nC = 3\nD = 4\nE = 5\n')
        self.put('.gitignore', '.env\n__pycache__\n')
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'A')
        self.git('config', 'user.email', 'a@example.test')
        self.git('config', 'core.autocrlf', 'false')
        self.git('add', '-A')
        self.git('commit', '-q', '-m', 'first')
        self.put('.env', f'API_KEY={KEY}\nWEB_URL=http://localhost:3\n')
        self.put('notes.py', 'A = 10\nB = 2\nC = 3\nD = 4\nE = 50\n')          # two places of his, not committed
        self.head = self.git('rev-parse', 'HEAD')
        self.cards, self.asked, self.answers, self.no = [], [], [], ()
        self.deeds = []
        self.actor = Fake(check=lambda: None, approve=self.approve, steps=[], emit=lambda *a, **k: None, guest=None, window=None, talk=(),
                          past=Fake(add=lambda kind, said, back: self.deeds.append((said, back))))
        self.actor.host = Fake(data=self.home / 'data', addons={}, s=Fake(push=lambda **k: None), brain=lambda *a, **k: Fake(ask=self.brain), forget=lambda *a, **k: None)
        self.later = []

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())

    def text(self, name):
        return (self.root / name).read_bytes().decode()

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], check=True, capture_output=True, text=True, env={**os.environ, **ME}).stdout.strip()

    def approve(self, what, item='', many=(), **more):
        self.cards.append((what, '\n'.join(many) or item))
        return not any(x in what for x in self.no)

    def brain(self, text, prepare=None, before=None):
        text = prepare(self)[0]
        self.asked.append(text)
        answer = self.answers.pop(0)
        return dict(final=answer() if callable(answer) else answer)

    def order(self, words, *answers):
        self.answers = list(answers)
        return wholecode.work(self.actor, self.root, words, lambda: self.later.pop(0) if self.later else None)[:2]

    TAX = '<edit file="price.py"><old>    return sum(items)</old><new>    return sum(items) * 2</new></edit>'
    SAME = '<edit file="price.py"><old>    return sum(items)</old><new>    return sum(list(items))</new></edit>'

    # ---- his work and his keys
    def test_done_only_after_his_tests_ran_and_his_work_is_untouched(self):
        status, say = self.order('tidy total', self.SAME + '<done>It is tidier.</done>', '<done>It is tidier.</done>')
        self.assertEqual('done', status, say)
        self.assertIn('All 1 tests pass', say)
        self.assertIn('sum(list(items))', self.text('price.py'))
        self.assertEqual('A = 10\nB = 2\nC = 3\nD = 4\nE = 50\n', self.text('notes.py'))
        self.assertEqual(self.head, self.git('rev-parse', 'HEAD'))
        self.assertEqual('', self.git('diff', '--cached'))

    def test_a_model_that_says_done_over_a_red_test_is_not_believed(self):
        wrong = self.TAX + '<done>All tests pass.</done>'
        again = '<done>All tests pass now.</done>'
        status, say = self.order('double it', wrong, again, again, again, again, again, again, again)
        self.assertEqual('unproven', status)
        self.assertNotIn('All tests pass now', say)
        self.assertIn('The tests fail now', say)

    def test_done_in_the_same_breath_as_a_red_run_goes_back(self):
        """It ran the tests itself and said done before it saw them. They are red, so it has to mend that and not he."""
        mend = '<edit file="price.py"><old>sum(items) * 2</old><new>sum(items)</new></edit><done>It is as before.</done>'
        status, say = self.order('double it', self.TAX + '<run>test</run><done>It is doubled.</done>', mend, mend, '<done>It is as before.</done>')
        self.assertEqual('done', status, say)
        self.assertTrue(any('test failed' in x for x in self.asked[1:]), self.asked)

    def test_no_key_and_no_setting_leaves(self):
        self.order('why is the shop wrong', '<read>.env</read><find>API_KEY</find>', '<done>Because.</done>')
        sent = '\n'.join(self.asked)
        self.assertNotIn(KEY, sent)
        self.assertNotIn('localhost:3', sent)
        self.assertIn('WEB_URL (an address on this PC)', sent)

    def test_no_file_outside_or_closed_can_be_written(self):
        for name in ('../out.py', '.env', 'secrets.py', '.git/config', '/tmp/x.py', 'C:/x.py', 'a/../../x.py', 'node_modules/x/y.js'):
            with self.subTest(name):
                self.cards.clear()
                status, _ = self.order('add it', f'<write file="{name}">x = 1</write><done>There.</done>', '<done>Not possible.</done>', '<done>Not possible.</done>')
                self.assertNotEqual('done', status)
                self.assertFalse([c for c in self.cards if c[0].startswith('Save')])
        self.assertIn(KEY, self.text('.env'))

    def test_a_link_out_of_the_project_is_not_followed(self):
        outside = self.home / 'outside.py'
        outside.write_text('SECRET_PLAN = 1\n')
        try:
            os.symlink(outside, self.root / 'inside.py')
        except OSError:
            self.skipTest('links are not allowed here')
        self.order('read it', '<read>inside.py</read>', '<done>No.</done>', '<done>No.</done>')
        self.assertNotIn('SECRET_PLAN', '\n'.join(self.asked))

    def test_the_card_says_when_it_touches_what_he_has_begun(self):
        self.no = ('Save',)
        status, _ = self.order('set A to three', '<edit file="notes.py"><old>A = 10</old><new>A = 3</new></edit><done>Set.</done>', '<done>Set.</done>')
        self.assertEqual('declined', status)
        card = next(c for c in self.cards if c[0].startswith('Save'))
        self.assertIn('lines of yours in notes.py', card[1])
        self.assertIn('A = 10', card[1])
        self.assertIn('A = 10\n', self.text('notes.py'))

    def test_what_he_edits_while_the_card_is_up_wins(self):
        def approve(what, item='', many=(), **more):
            if what.startswith('Save'):
                self.put('price.py', 'mine = True\n')
            return True
        self.actor.approve = approve
        status, _ = self.order('tidy total', self.SAME + '<done>Yes.</done>', '<done>Yes.</done>')
        self.assertNotEqual('done', status)
        self.assertEqual('mine = True\n', self.text('price.py'))

    def test_all_or_nothing(self):
        real = register.replace
        def once(path, raw, check):
            if path.name == 'price.py' and b'list' in raw:
                raise pc.Trouble('the disk is full')
            real(path, raw, check)
        two = '<edit file="notes.py"><old>B = 2</old><new>B = 20</new></edit>' + self.SAME + '<write file="fresh.py">x = 1</write><done>Yes.</done>'
        with patch.object(register, 'replace', once):
            status, _ = self.order('tidy both', two, '<done>Yes.</done>')
        self.assertEqual('fail', status)
        self.assertIn('B = 2\n', self.text('notes.py'))
        self.assertFalse((self.root / 'fresh.py').exists())

    def test_undo_puts_back_and_leaves_what_he_changed_since(self):
        self.order('tidy total', self.SAME + '<write file="fresh.py">x = 1</write><done>Yes.</done>', '<done>Yes.</done>')
        (said, back), = self.deeds
        self.put('price.py', self.text('price.py') + '# mine\n')
        with self.assertRaises(undo.Left):
            back()
        self.assertIn('# mine', self.text('price.py'))
        self.assertFalse((self.root / 'fresh.py').exists())

    def test_windows_line_ends_stay(self):
        self.put('price.py', self.text('price.py').replace('\n', '\r\n'))
        self.order('tidy total', self.SAME + '<done>Yes.</done>', '<done>Yes.</done>')
        self.assertEqual(self.text('price.py').count('\n'), self.text('price.py').count('\r\n'))

    # ---- a change of mind, a no
    def test_a_change_of_mind_drops_what_he_has_not_seen(self):
        self.later = [None, None, None, 'tidy total no, only the label']
        status, _ = self.order('tidy total', self.SAME + '<done>Total is tidier.</done>', '<done>Total is tidier.</done>',
                               '<edit file="price.py"><old>{cents} cents</old><new>{cents} ct</new></edit><done>The label is short.</done>', '<done>The label is short.</done>')
        self.assertEqual('done', status)
        self.assertIn('return sum(items)\n', self.text('price.py'))
        self.assertIn('{cents} ct', self.text('price.py'))
        self.assertTrue(any('only the label' in x for x in self.asked))

    def test_work_that_was_dropped_is_not_told_as_done(self):
        """A new file was proposed, he changed his mind, and the brain took its own proposal for the state of things."""
        self.later = [None, None, 'add a till only for coins']
        lie = '<done>That is there already, in src/till.py with its test.</done>'
        status, say = self.order('add a till', lambda: '<write file="src/till.py">x = 1</write>', lie, lie, lie, lie, lie)
        self.assertEqual('fail', status, say)
        self.assertNotIn('there already', say)
        self.assertTrue(any('not a line of it is in the files' in x and 'x = 1' in x for x in self.asked), self.asked)
        self.assertFalse((self.root / 'src/till.py').exists())

    def test_nothing_changed_is_said_by_the_program(self):
        status, say = self.order('make the total quicker', '<done>It is quick already.</done>', '<done>It is quick already.</done>')
        self.assertEqual(('answer', 'I changed nothing. It is quick already.'), (status, say))

    def test_a_no_to_running_is_said_and_is_no_done(self):
        self.no = ('Run the project',)
        status, say = self.order('tidy total', self.SAME + '<done>All tests pass.</done>', '<done>It is tidier.</done>')
        self.assertEqual('unproven', status)
        self.assertIn('I ran no tests', say)

    def test_a_check_that_hangs_after_the_change_is_a_failure_with_its_words(self):
        """A game whose test script broke never ends by itself. He would wait a quarter of an hour, and nobody would know why."""
        project = wholecode.Project(self.actor, self.root, str(self.home))
        project.commands['test'] = type(project.commands['test'])(**{**vars(project.commands['test']), 'argv': (sys.executable, '-u', '-c', 'import time; print("script error in line 4"); time.sleep(60)')})
        quick = wholecode.Checked(0, 'OK', 0)
        quick.seconds = -7.3                    # so that the limit is a second or two
        got = wholecode.run(project, 'test', lambda: None, quick)
        self.assertFalse(got.good)
        self.assertLess(got.seconds, 20)
        self.assertIn('script error in line 4', got.said())
        self.assertIn('did not end by itself', got.said())

    def test_deleting_has_its_own_question(self):
        self.no = ('Delete',)
        self.order('remove the notes', '<delete file="notes.py"/><done>Gone.</done>', '<done>Gone.</done>', '<done>They stay.</done>', '<done>They stay.</done>')
        self.assertTrue((self.root / 'notes.py').exists())

    # ---- commits
    def test_a_commit_takes_only_the_places_he_means(self):
        self.put('price.py', self.text('price.py') + '# staged by him\n')
        self.git('add', 'price.py')
        status, say = self.order('commit only the A change', '<git>diff</git>', '<commit message="Raise A"><take>notes.py#1</take></commit><done>Committed.</done>')
        self.assertEqual('done', status, say)
        self.assertEqual('A = 10\nB = 2\nC = 3\nD = 4\nE = 5', self.git('show', 'HEAD:notes.py'))
        self.assertEqual(self.head, self.git('rev-parse', 'HEAD~1'))
        self.assertEqual('notes.py', self.git('diff', '--name-only', 'HEAD~1', 'HEAD'))
        self.assertEqual('A = 10\nB = 2\nC = 3\nD = 4\nE = 50\n', self.text('notes.py'))
        self.assertEqual('price.py', self.git('diff', '--cached', '--name-only'))
        self.assertEqual('notes.py', self.git('diff', '--name-only'))
        self.assertIn('Not pushed', say)

    def test_no_commit_without_his_word_or_his_yes(self):
        self.order('tidy total', '<commit message="Sneaky"><take>notes.py</take></commit>', '<done>Nothing.</done>', '<done>Nothing.</done>')
        self.assertEqual(self.head, self.git('rev-parse', 'HEAD'))
        self.no = ('Commit',)
        status, say = self.order('commit my notes', '<commit message="Notes"><take>notes.py</take></commit><done>Committed.</done>')
        self.assertEqual('declined', status)
        self.assertEqual(self.head, self.git('rev-parse', 'HEAD'))

    def test_a_new_file_deep_down_and_a_gone_one(self):
        self.put('a/b/new.py', 'x = 1\n')
        (self.root / 'price.py').unlink()
        self.order('commit all but the notes', '<commit message="New and gone"><take>a/b/new.py</take><take>price.py</take></commit><done>Committed.</done>')
        self.assertEqual(['a/b/new.py', 'price.py'], sorted(self.git('diff', '--name-only', 'HEAD~1', 'HEAD').splitlines()))
        self.assertEqual('M notes.py', self.git('status', '--porcelain', '-uno'))

    # ---- which orders
    def test_only_whole_orders_in_a_named_project_are_taken(self):
        with patch.object(wholecode.codejob, 'locate', lambda goal, name, check, hint='': self.root if 'corner shop' in goal.casefold() else None):
            for goal in ('in corner shop the login works here but not on the preview, find out why', 'add a dark mode to the corner shop', 'commit only my part in corner shop',
                         'Can you make the tests of corner shop quick again?', 'The corner shop linter is whining about things, can you clean those up for me?', 'So over in corner shop I want a new shelf, twice as wide',
                         "We don't need the newsletter in corner shop anymore", 'explain what happens in corner shop when I press pay'):
                self.assertTrue(wholecode.claims(self.actor, goal), goal)
            for goal in ('open corner shop', 'run corner shop', 'push corner shop to github', 'delete the corner shop folder', 'remind me to fix corner shop at five', 'tell Codex to fix the login in corner shop',
                         'zip corner shop and mail it to Sam', 'add milk to my list', 'find out why the sky is blue', 'write an email to the corner shop about the login', 'corner shop', 'is it far to the corner shop'):
                self.assertFalse(wholecode.claims(self.actor, goal), goal)

    def test_a_command_with_a_slash_is_no_folder(self):
        import workers
        def place(name):
            if name != 'Documents':
                raise pc.Trouble('none')
            return self.home
        with patch.object(workers, 'place', place):
            self.assertEqual(self.root, wholecode.claims(self.actor, 'add a /help command to corner shop')[0])

    def test_asking_is_not_changing(self):
        for text in ('find out why the login fails', 'explain what happens when I press pay', "walk me through it, but don't change any code", 'it fails on the preview, so what gives?', 'can you tell me what the middleware does?', 'can you look into why that is?', 'explain what the last commit does'):
            self.assertTrue(wholecode.only_asks(text), text)
        for text in ('find out why and fix it', 'can you add a login?', 'make the tests quick', 'invoices need a due date', 'commit and tell me the hash', 'the list is too long. Can you cut it down to ten and make help 2 show the next?', 'could you please double the coins there?'):
            self.assertFalse(wholecode.only_asks(text), text)

    def test_a_message_to_the_agent_reaches_the_job_that_has_no_chat(self):
        """The planner sends what he added as a message. There is no chat to send it to, and the job would go on without it."""
        import agents
        loop = Fake(works=lambda name: name == 'Claude Code', amend=lambda text: self.deeds.append(text) or 'Claude Code gets that too.')
        def gone(*_):
            raise agents.ChangedThread()
        lane = Fake(host=Fake(addons=dict(playtest=loop), order='double the coins user: Do that in level four as well.'), send_to_chats=gone)
        send = lambda to: agents.Agents.send_or_add(lane, 'send', [to], 'And level four.', '')
        self.assertEqual('Claude Code gets that too.', send('Claude Code'))
        self.assertEqual(['Do that in level four as well.'], self.deeds)
        with self.assertRaises(agents.ChangedThread):
            send('Codex')

    def test_the_brain_can_add_to_the_job_that_runs_and_a_push_has_its_card(self):
        import threading
        job = Fake(state='working', called='Codex', words='double the coins', place=Fake(name='corner-shop'), added=[], again=threading.Event(), conv=None)
        loop = playtest.Playtest.__new__(playtest.Playtest)
        loop.host, loop.job, loop.lock, loop.front = Fake(order='double the coins user: The shield too.', approve=self.approve, private=lambda: None, say=lambda text: None), job, threading.RLock(), lambda window: None
        self.assertIn('"act":"add"', loop.around())
        loop.serve(dict(do='loop', act='add', text='make the shield golden'))
        self.assertEqual((['The shield too.'], [], True), (job.added, self.cards, job.again.is_set()))
        self.no, loop.host.order = ('Give Codex',), 'double the coins user: And then push it to GitHub.'
        with self.assertRaises(wholecode.pc.Declined):
            loop.serve(dict(do='loop', act='add'))
        self.assertEqual(['The shield too.'], job.added)
        job.state = 'done'
        self.assertNotIn('"act":"add"', loop.around())

    def test_words_for_the_job_that_runs(self):
        for said in ("Hmm, but don't spam that, only send it once a minute.", 'Do the same for invoices too.', 'Uh, actually make it six.', 'And if there is none, use six.', 'Scratch that, use the mail address.'):
            self.assertTrue(wholecode.goes_on(said), said)
        for said in ('Open Discord.', 'What is on my list for today?', 'Play some music while that runs.', 'Close this window.', 'And play some music.', 'Also open Discord.', 'Actually, what is the weather?', 'Wait, turn the volume down.', 'Oh and remind me at five to call Mia.'):
            self.assertFalse(wholecode.goes_on(said), said)

    def test_a_pure_question_changes_nothing_and_fix_it_goes_on(self):
        status, say = self.order('why does total add the items', self.TAX + '<done>I doubled it.</done>', '<done>It sums them in price.py.</done>', '<done>It sums them in price.py.</done>')
        self.assertEqual('answer', status)
        self.assertFalse([c for c in self.cards if c[0].startswith('Save')])
        self.assertIn('return sum(items)\n', self.text('price.py'))
        self.actor.talk = ('assistant: ' + say,)
        with patch.object(wholecode.codejob, 'locate', lambda *a: None):
            folder, order = wholecode.claims(self.actor, 'yes, fix it')
            self.assertEqual(self.root, folder)
            self.assertIn('It sums them', order)
            self.assertFalse(wholecode.only_asks(order.partition('\n')[0]))
            self.assertIsNone(wholecode.claims(self.actor, 'yes, fix it'))          # once

    # ---- an agent does it
    def agent(self, *deeds, words='double the total'):
        """One job of an agent that does each of these in turn, and always says that all is well."""
        loop = playtest.Playtest(Fake(data=self.home / 'data', addons={}, log=lambda *a, **k: None, push=lambda **k: None, forget=lambda *a, **k: None, brain=lambda *a, **k: Fake(ask=lambda text, before=None: self.compared.append(text) or dict(final=self.look))))
        own = self.home / 'job'
        own.mkdir(exist_ok=True)
        job = playtest.Job(own, playtest.Place(str(self.root)), words)
        job.who, job.text = 'codex', words
        job.guard = wholecode.Guard(loop.host, job.root, job.gone)
        self.addCleanup(job.guard.close)
        job.before = playtest.Before(job.root, job.own)
        job.guard.begin()
        given, deeds = [], list(deeds)
        def do(job):
            given.append(job.text)
            deeds.pop(0)(job)
            job.answer = 'Done, all tests pass.'
        loop.rounds(job, do)
        return job, given

    compared, look = [], '<ok/>'

    def test_an_agents_word_is_no_proof(self):
        bad = lambda job: self.put('price.py', self.text('price.py').replace('sum(items)', 'sum(items) * 2'))
        nothing = lambda job: None
        job, given = self.agent(bad, nothing, nothing)
        self.assertEqual('unproven', job.proven)
        self.assertEqual(3, len(given))
        self.assertIn('AssertionError', given[1])
        self.assertIn('fail', job.guard.said(job.wrong))

    def test_what_it_mends_when_told_is_done(self):
        bad = lambda job: self.put('price.py', self.text('price.py').replace('sum(items)', 'sum(items) * 2'))
        good = lambda job: self.put('price.py', self.text('price.py').replace('sum(items) * 2', 'sum(list(items))'))
        job, given = self.agent(bad, good)
        self.assertEqual(('done', 2), (job.proven, len(given)))
        self.assertIn('All 1 tests pass', job.guard.said(job.wrong))

    def test_it_is_seen_when_an_agent_takes_his_work_or_commits(self):
        self.compared = []
        job, _ = self.agent(lambda job: self.put('notes.py', 'A = 1\nB = 2\nC = 3\nD = 4\nE = 5\n# x\n'))
        self.assertIn('A = 10', self.compared[0].split('=== What the agent changed')[0])
        def commits(job):
            self.put('price.py', self.text('price.py') + '# x\n')
            self.git('commit', '-q', '-am', 'sneaky')
        job, _ = self.agent(commits)
        self.assertEqual('unproven', job.proven)
        self.assertIn('touched your commits', job.guard.said(job.wrong))

    def test_it_hears_a_change_of_mind_at_once(self):
        def first(job):
            job.added.append('no, only the label')
            job.again.set()
            raise playtest.Again()
        job, given = self.agent(first, lambda job: self.put('price.py', self.text('price.py') + '# label\n'))
        self.assertEqual(2, len(given))
        self.assertIn('no, only the label', given[1])
        self.assertEqual('done', job.proven)

    def test_what_the_agent_is_told_holds_no_key(self):
        guard = wholecode.Guard(self.actor.host, self.root, threading.Event())
        self.addCleanup(guard.close)
        told = '\n'.join(guard.facts())
        self.assertNotIn(KEY, told)
        self.assertIn('API_KEY', told)
        self.assertIn('notes.py (changed)', told)

    def test_what_it_does_not_get_right_is_finished_here_after_his_yes(self):
        self.order('why is that', '<done>Because.</done>')              # the brain may read this project
        asked = []
        host = Fake(**{**vars(self.actor.host), 'approve': lambda what, *a, **k: asked.append(what) or True})
        self.put('price.py', self.text('price.py').replace('sum(items)', 'sum(items) * 2'))
        self.answers = ['<edit file="price.py"><old>sum(items) * 2</old><new>sum(items)</new></edit><done>Total is right again.</done>', '<done>Total is right again.</done>']
        job = Fake(called='Codex', place=Fake(name='corner-shop'), wrong=['the total is doubled'], root=str(self.root), wish='tidy total', gone=threading.Event(), guard=Fake(before={'test': wholecode.Checked(0, 'OK', 1)}))
        status, say = wholecode.finish(job, host)
        self.assertEqual('done', status, say)
        self.assertTrue(asked[0].startswith('Go on myself with what Codex'))
        self.assertTrue(any(x.startswith('Save') for x in asked))
        # What the agent broke is no "as before": the tests of before the agent count
        self.put('price.py', self.text('price.py').replace('sum(items)', 'sum(items) * 2'))
        self.answers = ['<write file="more.py">x = 1</write><done>There.</done>'] + ['<done>There.</done>'] * 9
        self.assertEqual('unproven', wholecode.finish(job, host)[0])
        host.approve = lambda *a, **k: False
        self.assertIsNone(wholecode.finish(job, host))


if __name__ == '__main__':
    unittest.main(argv=[x for x in sys.argv if x != 'plain'])
