"""Android and the browser are different pairings. Real TLS; only the agents and PC switches stand in."""
import copy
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
                         ('codex', 'Ship', 'needs_you', 'active', dict(_request=[('waitingOnApproval', 'one')])),
                         ('omp', 'Build', 'working', 'working', dict(_stop_ref='build1', _stop_source=1)),
                         ('omp', 'Tests', 'working', 'working', dict(_stop_ref='tests1', _stop_source=2)),
                         ('omp', 'Docs', 'done', 'idle', {}), ('codex', 'Search', 'idle', 'systemError', {})]]
        self.question = 'Which color should the $29 button for Ada use?'
        self.hidden = set()
        self.hub = SimpleNamespace(apps={app: self for app in ('omp', 'codex', 'claude')})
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

    def said_in(self, row, **kwargs):
        if row['app'] == 'codex': return [dict(role='tools', text='Push release to origin?')]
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
    desk.agent_names = {'claude': 'Claude', 'codex': 'Codex', 'omp': 'OMP'}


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

    def test_no_permission(self):
        ship = self.post('read', of=self.row('Ship')['of'])
        self.assertFalse(ship['reply'])
        self.assertIn('Push', ship['question'])
        self.post('review', of=ship['of'], text='Use green', status=409)
        q = self.post('read', of=self.row('Checkout')['of'])
        for text in ('yes', 'OK, push it', 'delete that', 'synthetic-secret', 'Run the build', 'a\u202eb'):
            self.post('review', of=q['of'], text=text, status=400)
        for question in ('May I run the tests?', 'Push the branch?', 'Which file can I delete?'):
            self.crew.question = question
            self.assertFalse(self.post('read', of=self.row('Checkout')['of'])['reply'])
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
        self.assertEqual(self.row('2. Readme')['state'], 'done')
        card = self.post('stop', of=self.row('Tests')['of'])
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

    def test_revoked(self):
        card = self.draft()
        self.line.remove(self.line.list()[0]['id'])
        self.post('send', of=card, status=401)
        self.assertFalse(self.crew.effects)


if __name__ == '__main__':
    unittest.main()
