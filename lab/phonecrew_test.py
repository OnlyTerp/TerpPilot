"""Android and the browser are different pairings. Real TLS; only the agents and PC switches stand in."""
import copy
import shutil
import sys
import threading
import unittest
from types import SimpleNamespace

from here import ROOT
sys.path.insert(0, ROOT)
import phones
import phones_test as wire


class Crew:
    turn = 0
    queue = None

    def __init__(self):
        self.off = threading.Event()
        self.rows = [dict(app=app, title=name, id=name, state=state, status=status, updated=1, **more)
                     for app, name, state, status, more in [
                         ('claude', 'Checkout', 'needs_you', 'idle', dict(_question=True, _pid=3, _binding=['verified'], _stop_source='turn')),
                         ('t3', 'Ship', 'needs_you', 'waiting', dict(_request=['request-one'])),
                         ('omp', 'Build', 'working', 'working', dict(_stop_ref='build1', _stop_source=1)),
                         ('omp', 'Tests', 'working', 'working', dict(_stop_ref='tests1', _stop_source=2)),
                         ('omp', 'Docs', 'done', 'idle', {}), ('codex', 'Search', 'idle', 'systemError', {})]]
        self.question = 'Which color should the $29 button for Ada use?'
        self.hidden = set()
        self.hub = SimpleNamespace(apps={app: self for app in ('omp', 'codex', 'claude', 't3')})
        self.effects = []
        self.hold = None
        self.open = {(r['app'], r['id'], 1): dict(conv=r, receipt=dict(id=r['_stop_ref']), what='answer', gone=threading.Event())
                     for r in self.rows if r.get('_stop_ref')}
        self.lock = threading.RLock()

    def session_rules(self): return tuple(sorted(self.hidden))
    def digest_private(self, row): return row['title'] in self.hidden
    def look(self, **kwargs):
        return [dict(app=app, ok=True, rows=copy.deepcopy([r for r in self.rows if r['app'] == app])) for app in self.hub.apps]

    def still_open(self, row, **kwargs):
        return next((dict(r) for r in self.rows if r['id'] == row['id']), None)

    def asks(self, row): return 'It needs your approval in Codex.'

    def said_in(self, row, **kwargs):
        if row['app'] == 'codex': raise AssertionError('A Codex wait must not read the previous turn')
        if row['app'] == 't3': return [dict(role='tools', text='(wants an OK: Push release to origin?)')]
        return [dict(role='agent', text=self.question)]

    def deliver(self, row, text, answer, **kwargs):
        if self.hold: self.hold()
        row = kwargs['recheck']()
        if kwargs['cancelled'](): raise RuntimeError('dispatch after removal')
        self.effects.append((row['id'], text))
        return 'has it'

    def abort(self, row, *, cancelled):
        if cancelled(): raise RuntimeError('abort after removal')
        self.effects.append((row['id'], 'stop'))


def attach(line, crew):
    desk = line.desk
    desk.s = SimpleNamespace(host=SimpleNamespace(addons={'agents': crew}), hush=False, epoch=1)
    desk.let_agents = desk.let
    desk.agent_words = lambda text: text.replace('synthetic-secret', '[hidden]')
    desk.agent_names = {'claude': 'Claude', 'codex': 'Codex', 'omp': 'OMP', 't3': 'T3 Code'}


class Android(unittest.TestCase):
    def setUp(self):
        self.line, self.desk = wire.fresh(self._testMethodName)
        self.crew = Crew()
        attach(self.line, self.crew)
        wire.run(self.line.open())
        self.addCleanup(lambda: wire.run(self.line.close()))
        self.phone = self.join()

    def join(self):
        x = wire.Phone(self.line)
        status, got = x('POST', '/pair-agents', dict(code=self.line.pair()['code'], name='Android'))
        self.assertEqual(status, 200, got)
        self.assertEqual(x('POST', '/paired', dict(ticket=got['ticket']))[1]['state'], 'yes')
        return x

    def post(self, action='list', status=200, **kwargs):
        code, result = self.phone('POST', '/crew', dict(action=action, **kwargs))
        self.assertEqual(code, status, result)
        return result

    def row(self, name):
        return next(r for r in self.post()['rows'] if r['name'] == name)

    def draft(self, text='Use  deep green'):
        q = self.post('read', of=self.row('Checkout')['of'])
        self.assertTrue(q['reply'])
        self.assertEqual(q['question'], self.crew.question)
        card = self.post('review', of=q['of'], text=text)
        self.assertEqual(card['text'], text)
        return card['of']

    def test_separate(self):
        browser = wire.join(self.line)
        self.assertEqual(browser('POST', '/crew', dict(action='list'))[0], 403)
        for path in ('/ask', '/no', '/picture', '/yes', '/answer'):
            self.assertNotEqual(self.phone('POST', path, dict(text='yes'))[0], 200)
        self.assertEqual(self.row('Search')['state'], 'failed')
        self.assertEqual(self.row('Docs')['state'], 'done')
        self.crew.hidden.add('Checkout')
        self.assertNotIn('Checkout', str(self.post()))
        self.desk.shut = True
        self.post(status=423)

    def test_glance(self):
        self.crew.rows[0].update(extra=r'D:\private\Storefront', updated='2026-03-07T11:21:00Z')
        self.crew.rows[1].update(updated=1772877600000)
        self.crew.question = 'Which color for synthetic-secret?\nA second line'
        board = self.post()['rows']
        self.assertEqual([r['name'] for r in board], ['Ship', 'Checkout', 'Search', 'Build', 'Tests', 'Docs'])
        self.assertEqual(board[0]['since'], 1772877600)
        self.assertEqual(board[0]['ask'], 'Wants to push the release to origin')
        self.assertTrue(board[0]['permission'])
        self.assertFalse(board[0]['reply'])
        self.assertEqual(board[1]['ask'], 'Which color for [hidden]?')
        self.assertNotIn('private', str(board))
        self.assertEqual(board[1]['place'], 'Storefront')
        self.assertIn('system error', board[2]['note'])
        self.assertEqual(self.post('read', of=board[1]['of'])['place'], 'Storefront')

    def test_free_form_metadata_is_not_a_project(self):
        self.crew.rows[0].update(extra='My private note')
        row = self.row('Checkout')
        self.assertFalse(row['place'])
        self.assertFalse(self.post('read', of=row['of'])['place'])
        self.crew.rows[0].update(extra='/src/Storefront')
        self.assertEqual(self.row('Checkout')['place'], 'Storefront')

    def test_background_count_does_not_open_questions_or_change_a_card(self):
        card = self.draft()
        read = self.crew.said_in
        self.crew.said_in = lambda *_args, **_kw: self.fail('notification read private text')
        self.assertEqual(self.post('count'), dict(waiting=2, partial=False))
        self.crew.said_in = read
        self.post('send', of=card)
        self.assertTrue(self.row('Checkout')['sent'])
        self.assertFalse(self.row('Checkout')['reply'])

    def test_failed_queue_job(self):
        pack = dict(app='omp', root=r'D:\private\Checkout', jobs=[dict(task='Search', state='red', at=1772877600)])
        self.crew.queue = SimpleNamespace(lists=[pack], gate=threading.RLock(), hidden=lambda p: False)
        failed = self.row('Agent 1 Search')
        self.assertEqual(failed['state'], 'failed')
        self.assertIn('tests failed', failed['note'])
        self.assertEqual(failed['place'], 'Checkout')
        self.assertEqual(failed['since'], 1772877600)
        self.assertNotIn('of', failed)

    def test_once(self):
        card = self.draft()
        self.assertFalse(self.crew.effects)
        self.post('send', of=card, text='Do something else', status=400)
        self.post('send', of=card)
        self.post('send', of=card, status=409)
        self.assertEqual(self.crew.effects, [('Checkout', 'Use  deep green')])
        self.assertFalse(self.post('read', of=self.row('Checkout')['of'])['reply'])

    def test_void(self):
        for change in [lambda: setattr(self.crew, 'question', 'Which color should the $92 button for Ada use?'),
                       lambda: self.crew.rows[0].update(updated=3), lambda: self.crew.rows[0].update(state='working')]:
            card = self.draft()
            change()
            self.post('send', of=card, status=409)
        self.assertFalse(self.crew.effects)

    def test_codex_permission_does_not_quote_previous_turn(self):
        self.crew.rows[1].update(app='codex', _request=[('waitingOnApproval', 'one')])
        ship = self.post('read', of=self.row('Ship')['of'])
        self.assertFalse(ship['reply'])
        self.assertEqual(ship['question'], 'It needs your approval in Codex.')
        self.assertTrue(ship['permission'])
        self.crew.rows[1].update(_request=[('waitingOnUserInput', 'two')])
        self.assertFalse(self.row('Ship')['permission'])

    def test_no_permission(self):
        ship = self.post('read', of=self.row('Ship')['of'])
        self.assertFalse(ship['reply'])
        self.assertEqual(ship['question'], 'Wants to push the release to origin')
        self.assertTrue(ship['permission'])
        self.post('review', of=ship['of'], text='Use green', status=409)
        q = self.post('read', of=self.row('Checkout')['of'])
        for text in ('yes', 'OK, push it', 'delete that', 'synthetic-secret', 'Run the build', 'a\u202eb',
                     'Please do', 'Ｇｏ ａｈｅａｄ', 'apply the patch', 'git checkout main', 'go-ahead'):
            self.post('review', of=q['of'], text=text, status=400)
        for question in ('May I run the tests?', 'Push the branch?', 'Which file can I delete?'):
            self.crew.question = question
            self.assertFalse(self.post('read', of=self.row('Checkout')['of'])['reply'])
        self.assertFalse(self.crew.effects)

    def test_permission_keeps_names_and_amounts(self):
        self.crew.said_in = lambda *a, **kw: [dict(role='tools', text='(wants an OK: Pay Ada $92 for Build-23?)')]
        ship = self.post('read', of=self.row('Ship')['of'])
        self.assertEqual(ship['question'], 'Wants to pay Ada $92 for Build-23')
        self.assertTrue(ship['permission'])
        self.assertFalse(ship['reply'])
        self.post('review', of=ship['of'], text='Use green', status=409)
        self.assertFalse(self.crew.effects)

    def test_stop(self):
        for name in ('Build', 'Tests'):
            card = self.post('stop', of=self.row(name)['of'])
            self.assertEqual(card['name'], name)
            self.post('send', of=card['of'])
            self.post('send', of=card['of'], status=409)
        self.assertEqual(self.crew.effects, [('Build', 'stop'), ('Tests', 'stop')])

    def test_stop_changed(self):
        card = self.post('stop', of=self.row('Tests')['of'])
        self.crew.rows[3]['_stop_ref'] = 'new'
        self.post('send', of=card['of'], status=409)
        self.assertFalse(self.crew.effects)

    def test_question_becomes_permission_before_dispatch(self):
        card = self.draft()
        self.crew.hold = lambda: setattr(self.crew, 'said_in', lambda *a, **k: [dict(role='tools', text=self.crew.question)])
        self.post('send', of=card, status=409)
        self.assertFalse(self.crew.effects)

    def test_pc_refusal(self):
        q = self.post('read', of=self.row('Checkout')['of'])
        self.desk.refuses = lambda text: 'Only on the PC'
        self.post('review', of=q['of'], text='Dark green', status=400)

    def test_queue(self):
        job = dict(task='Run tests', id='Tests', state='working', receipt='tests1', turn='')
        pack = dict(app='omp', jobs=[job, dict(task='Readme', state='joined')])
        def current(pack, n, job, group):
            return next(r for r in group['rows'] if r['id'] == job['id'])
        queue = self.crew.queue = SimpleNamespace(lists=[pack], gate=threading.RLock(), current=current, hidden=lambda p: False)
        self.assertEqual(self.row('Agent 2 Readme')['state'], 'done')
        card = self.post('stop', of=self.row('Tests · Agent 1 Run tests')['of'])
        self.assertEqual(card['name'], 'Tests · Agent 1 Run tests')
        job.update(receipt='new')
        self.post('send', of=card['of'], status=409)
        self.assertFalse(self.crew.effects)
        queue.hidden = lambda p: True
        board = str(self.post())
        self.assertNotIn('Readme', board)
        self.assertNotIn('Tests', board)

    def test_pc_answer_while_reviewing(self):
        card = self.draft()
        self.post('check', of=card)
        self.crew.rows[0].update(state='working', updated=2)
        self.post('check', of=card, status=409)
        self.crew.rows[0].update(state='needs_you', updated=1)
        self.post('send', of=card, status=409)
        self.assertFalse(self.crew.effects)

    def test_second_phone_and_restart(self):
        first = self.draft()
        self.phone, other = self.join(), self.phone
        second = self.draft()
        self.post('send', of=second)
        self.phone = other
        self.post('send', of=first, status=409)
        wire.run(self.line.close(leaving=True))
        self.line = phones.Phones(self.line.file.parent, self.desk, port=self.line.port, address=self.line.address)
        wire.run(self.line.open())
        self.assertFalse(self.post('read', of=self.row('Checkout')['of'])['reply'])
        self.assertEqual(self.crew.effects, [('Checkout', 'Use  deep green')])

    def test_restart(self):
        card = self.draft()
        wire.run(self.line.close(leaving=True))
        self.line = phones.Phones(self.line.file.parent, self.desk, port=self.line.port, address=self.line.address)
        wire.run(self.line.open())
        self.post('send', of=card, status=409)
        self.assertFalse(self.crew.effects)
        self.assertEqual(self.row('Checkout')['state'], 'waiting')

    def test_receipts(self):
        card = self.draft()
        self.post('send', of=card)
        ledger = self.line.file.with_name('phonecrew.json')
        raw = ledger.read_text('utf-8')
        for value in ('Checkout', self.crew.question, 'Use  deep green'):
            self.assertNotIn(value, raw)
        self.line.forget()
        self.assertFalse(ledger.exists())
        self.post(status=401)

    def test_revoked(self):
        card = self.draft()
        self.line.remove(self.line.list()[0]['id'])
        self.post('send', of=card, status=401)
        self.assertFalse(self.crew.effects)


class WindowsConnector(unittest.TestCase):
    """The T3 adapter depends on Windows' file APIs; no process or app is used here."""

    def test_t3_fixed_choice_during_handoff(self):
        from agent_connect.adapters.t3 import T3Adapter
        from agent_connect.core import ConnectError
        adapter = T3Adapter(str(wire.HOME))
        row = dict(id='one', _binding=['target', 'request'])
        request = dict(id='q1', kind='user_input', blocking=True)
        question = dict(id='q', question='Which color?', options=[], allowCustomAnswer=True)
        item = dict(requestId='q1', type='user_input_request', status='waiting', runId='turn', questions=[question])
        adapter._runtime = lambda: {}
        adapter._thread = lambda *a, **kw: dict(pendingRuntimeRequest=request)
        adapter._local_items = lambda _: [item]
        sent = []
        adapter._t3 = lambda *a, **kw: sent.append(kw['text']) or dict(threadId='one', requestId='q1', delivery='answered')
        row['_phone_question'] = adapter.phone_question(row)
        self.assertEqual(row['_phone_question'], 'Which color?')
        question.update(options=[dict(label='Green', value='green')])
        self.assertFalse(adapter.phone_question(row))
        with self.assertRaises(ConnectError):
            adapter.send(row, 'Green')
        question.update(options=[], question='Which server?')
        with self.assertRaises(ConnectError):
            adapter.send(row, 'Green')
        self.assertFalse(sent)
        item.update(type='approval_request')
        with self.assertRaises(ConnectError):
            adapter.phone_question(row)

if __name__ == '__main__':
    try:
        unittest.main()
    finally:
        shutil.rmtree(wire.HOME, ignore_errors=True)
