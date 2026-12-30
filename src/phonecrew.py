"""Agent-only phone. No PC approvals, commands, terminal input, model or queued retries.

The phone chooses an opaque row, not an app or a destination. A review is for the
literal text and that question only. Re-read both before crossing the connector.
"""
import hashlib
import json
import re
import secrets
import time
from collections import Counter

import agentdesk
from agent_connect.core import ConnectError, DONE, NEEDS_YOU, WORKING, when
from phones import No, Trouble, keep
import words

CHANGED = "That changed or was already answered. Check the list again."
THERE = "This needs you at the PC."
STOP = "Stop after this step. Do not start another one."
ORDER = {'waiting': 0, 'failed': 1, 'working': 2, 'starting': 2, 'lost': 3, 'next': 4, 'done': 5, 'stopped': 6}
QUEUE_STATE = {'question': 'waiting', 'joined': 'done', 'checking': 'working', 'stopping': 'working',
               'unknown': 'lost', 'queued': 'next', 'limited': 'next', 'red': 'failed', 'clash': 'failed'}
NOTES = {'red': 'Its tests failed when I tried to join it', 'clash': 'It clashes with what is joined already',
         'failed': 'It ended with an error', 'limited': 'Held back, the provider reported a limit',
         'unknown': 'I lost track of it', 'stopping': 'Asked to stop'}
# A connector must independently identify an ordinary question. These words
# can only take that option away, never turn a permission into a question.
PERMISSION = re.compile(r"(?i)\b(?:yes|yep|yeah|ok(?:ay)?|sure|go ahead|go for it|do it|proceed|continue|"
                        r"allow\w*|approv\w*|accept\w*|authori[sz]\w*|confirm\w*|permission\w*|"
                        r"execute|run|push|publish|deploy|delete|remove|merge|commit|install|send|"
                        r"grant|pay|buy|order|pass ?(?:word|code)s?|secrets?|api keys?|tokens?|credential\w*|"
                        r"sudo|shell|command|git|apply|upload|erase|withdraw|transfer|overwrite|post|"
                        r"click|press|start|stop|cancel|launch|do that)\b")
QUESTION = re.compile(r"(?i)^(?:what|which|when|where|who|how)\b[^?]*\?$")


def restricted(text):
    plain = re.sub(r"[\W_]+", " ", words.plain(text).casefold()).strip()
    return agentdesk.APPROVAL.match(plain) or PERMISSION.search(plain)


def permission_text(prompt):
    """Unwrap the T3 tool caption, never the agent's own words or a reply."""
    action = prompt.removeprefix('(wants an OK: ').removesuffix(')').strip()
    verb, _, rest = action.partition(' ')
    if verb.lower() not in ('push', 'run', 'delete', 'install', 'merge', 'deploy', 'publish', 'pay', 'send') or not rest:
        return action or THERE
    if verb.lower() == 'push' and rest.startswith('release to '):
        rest = 'the ' + rest
    return f"Wants to {verb.lower()} {rest.removesuffix('?')}"


def destination(row, job):
    return f"{row['title']} · {job['number']}. {job['task']}" if job else row['title']


def place(value):
    return words.shown(re.split(r'[\\/]', str(value or '').rstrip('\\/'))[-1])[:120]


def project(row, job):
    if job.get('place') or row.get('place'):
        return job.get('place') or place(row['place'])
    extra = str(row.get('extra') or '')
    return place(extra) if row.get('app') != 'grok' and re.match(r'^(?:[A-Za-z]:)?[\\/]', extra) else ''


def details(row, job, state):
    at = when(job.get('at')) or when(row.get('updated'))
    if state == 'working' and job.get('began'):
        at = when(job['began']) or at
    note = NOTES.get(job.get('state'), '')
    if state == 'failed' and not note:
        note = 'The app reported a system error.' if row.get('status') == 'systemError' else NOTES['failed']
    return dict(place=project(row, job), since=int(at), note=note)


def fingerprint(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()


def binding(row):
    return fingerprint(*(row.get(k) for k in ('app', 'id', 'title', 'by', 'extra', 'place', '_path', '_project',
        '_binding', '_connection', '_pid', '_file', '_uri', 'status', 'state', 'steps', 'updated', '_request', '_live_turn',
        '_question', '_stop_source', '_stop_ref', '_stopping', '_activity_unknown')))


def queued(team, groups, only=None):
    """Join only through AgentQueue's own privacy and worktree checks. Never start or resume a list."""
    queue = getattr(team, 'queue', None)
    if not queue:
        return
    if not queue.gate.acquire(timeout=.05):
        raise No(503, 'The agent list is changing. Try again.')
    try:
        for pack in queue.lists:
            app = pack['app']
            if only and app != only[0]:
                continue
            hidden = queue.hidden(pack)
            group = groups.get(app)
            for n, job in enumerate(pack['jobs'], 1):
                if only and job.get('id') != only[1]:
                    continue
                if hidden:
                    yield None, app, None, {'id': job.get('id')}
                    continue
                row = queue.current(pack, n, job, group) if group and job.get('id') else None
                yield row, app, n, dict(job, list_key=pack.get('key'), number=n, place=place(pack.get('root')))
    finally:
        queue.gate.release()


class Board:
    def __init__(self, line):
        self.line, self.desk = line, line.desk
        self.path = line.file.with_name('phonecrew.json')
        self.used = None

    def claims(self):
        # No text, titles or connection details on disk. On an uncertain
        # handoff keep the claim even across a restart; never auto-retry.
        with self.line.lock:
            if self.used is None:
                try:
                    entries = json.loads(self.path.read_text('utf-8'))
                except FileNotFoundError:
                    entries = []
                except (OSError, ValueError):
                    raise No(503, 'Check the saved phone receipts on the PC.') from None
                if not isinstance(entries, list) or not all(isinstance(k, str) and len(k) == 64 for k in entries):
                    raise No(503, 'Check the saved phone receipts on the PC.')
                self.used = set(entries)
            return self.used

    def handle(self, phone, data):
        action = data.get('action')
        listing = action in ('list', 'count')
        if action not in ('list', 'count', 'read', 'review', 'stop', 'check', 'send') or set(data) != (
                {'action'} if listing else {'action', 'of', 'text'} if action == 'review' else {'action', 'of'}):
            raise No(400, 'Choose an agent on the list.')
        session = self.desk.s
        team = session and session.host.addons.get('agents')
        if not team:
            raise No(503, 'Switch on Agents on the PC first.')
        rules = team.session_rules()
        epoch = session.epoch, team.turn

        def gone():
            return (self.line.over or self.line.phones.get(phone.id) is not phone or self.desk.s is not session
                    or session.host.addons.get('agents') is not team or team.off.is_set() or session.hush
                    or epoch != (session.epoch, team.turn) or team.session_rules() != rules or self.desk.locked() is not False)

        if gone():
            raise No(409, CHANGED)
        if listing:
            result = self.list(phone, team, (id(session), id(team), rules, epoch), action == 'count')
        else:
            of = data['of']
            if not isinstance(of, str):
                raise No(400, CHANGED)
            result = self.act(phone, team, (id(session), id(team), rules, epoch), data, gone)
        if gone():
            raise No(409, CHANGED)
        return result

    def list(self, phone, team, stamp, count_only):
        groups = {g['app']: g for g in team.look(wait=.45, exhaustive=True)}
        tasks, withheld, items, incomplete = {}, set(), [], False
        names, scrub = self.desk.agent_names, self.desk.agent_words
        waiting = 0

        def add(row, job, state, app, name):
            item = dict(app=names[app], name=name, state=state, **details(row, job, state))
            item['place'] = scrub(item['place'])
            items.append(item)
            return item

        for row, app, n, job in queued(team, groups):
            identity = app, job.get('id')
            if row and identity not in tasks:
                tasks[identity] = job
                continue
            if job.get('id'):
                withheld.add(identity)
            if n:
                state = QUEUE_STATE.get(job['state'], job['state'])
                waiting += state == 'waiting'
                if not count_only:
                    add({}, job, state, app, scrub(words.shown(f"{n}. {job['task']}")))
        previous = getattr(phone, 'targets', {})
        seen = {target[0]: key for key, target in previous.items()}
        targets = {}
        for app, group in groups.items():
            if not group['ok']:
                if team.missing_lists([group]):
                    incomplete = True
                continue
            incomplete |= bool(group.get('partial'))
            counts = Counter(r['id'] for r in group['rows'])
            for row in group['rows']:
                if (app, row['id']) in withheld or team.digest_private(row):
                    continue
                job = tasks.get((app, row['id']), {})
                state = {NEEDS_YOU: 'waiting', WORKING: 'working', DONE: 'done'}.get(row['state'])
                if state not in ('working', 'waiting'):
                    if row['status'] in ('failed', 'systemError', 'error') or job.get('state') == 'failed':
                        state = 'failed'
                    elif job:
                        state = QUEUE_STATE.get(job['state'], job['state'])
                if not state:
                    continue
                sent = state == 'waiting' and self.claim_key(row, '') in self.claims()
                waiting += state == 'waiting' and not sent
                if count_only:
                    continue
                title = destination(row, job)
                name = scrub(words.shown(title))
                item = add(row, job, state, app, name)
                if (state not in ('working', 'waiting') or not row['title'] or name != title or len(row['title']) > 160
                        or group.get('partial') or not row['id'] or counts[row['id']] != 1 or row.get('_tern')
                        or row.get('_activity_unknown') or row.get('_stopping') or row['status'] in ('closed', 'not connected')):
                    continue
                stop = self.stop_kind(team, row, job) if state == 'working' else ''
                revision = fingerprint(stamp, binding(row), job, state, stop)
                key = seen.get(revision) or secrets.token_urlsafe(18)
                targets[key] = revision, stamp, row, stop, job, time.monotonic()
                item.update(of=key, stop=bool(stop and self.claim_key(row, stop) not in self.claims()))
                if state == 'waiting':
                    question, reply, permission = self.question(team, row, job)
                    item.update(ask=words.shown(question.splitlines()[0])[:240], reply=reply and not sent, sent=sent, permission=permission)
        if count_only:
            return dict(waiting=waiting, partial=incomplete)
        phone.targets = targets
        if getattr(phone, 'reading', None) and phone.reading[0] not in targets:
            phone.reading = None
        if getattr(phone, 'review', None) and phone.review[1] not in targets:
            phone.review = None
        items.sort(key=lambda x: (ORDER.get(x['state'], 3),
                                  x['since'] or float('inf') if x['state'] == 'waiting' else 0))
        return dict(rows=items, partial=incomplete)

    @staticmethod
    def stop_kind(team, row, job):
        if row.get('_request') or row['app'] == 'tern':
            return ''
        app, ref = row['app'], row.get('_stop_ref')
        if app == 'hermes':
            return 'cancel' if row.get('_live_turn') else ''
        if app == 'omp' and ref:
            with team.lock:
                owned = any(k[:2] == (app, row['id']) and x['what'] == 'answer' and not x['gone'].is_set()
                            and x['receipt'].get('id') == ref and x['conv'].get('_binding') == row.get('_binding')
                            for k, x in team.open.items())
            if owned or job.get('receipt') == ref:
                return 'interrupt'
        if app == 'codex' and job.get('turn') and hasattr(team.hub.apps[app], 'abort'):
            return 'interrupt'
        return 'request' if app in ('claude', 'omp', 'codex', 't3') else ''

    @staticmethod
    def claim_key(row, stop):
        ref = row.get('_stop_ref') or row.get('_live_turn') if stop else row.get('_request')
        return fingerprint(row['app'], row['id'], bool(stop), ref or row.get('updated') or binding(row))

    def question(self, team, row, job):
        app = row['app']
        if app == 'codex' and row.get('_request'):
            # Codex signals the kind, not the prompt. Its transcript can still be on the previous turn.
            permission = any(kind == 'waitingOnApproval' for kind, _ in row['_request'])
            return team.asks(row) or THERE, False, permission
        try:
            messages = team.said_in(row, last=1, full=True)
            last = messages[-1] if messages else {}
            text = last.get('text', '') if last.get('role') in ('agent', 'tools', 'command') else ''
            verified = False
            if last.get('role') == 'agent' and row.get('updated'):
                if app == 't3' and len(row.get('_request') or ()) == 1:
                    verified = team.hub.apps[app].phone_question(row) == text
                elif app == 'claude' and row['status'] == 'idle' and not row.get('_request'):
                    verified = bool(row.get('_question') and row.get('_stop_source') and row.get('_binding') and row.get('_pid'))
                elif app in ('codex', 'omp') and job.get('state') == 'question':
                    verified = row['state'] == DONE and not row.get('_request') and bool(job.get('receipt'))
        except ConnectError:
            return THERE, False, False
        shown = self.desk.agent_words(text)
        if app == 't3' and last.get('role') == 'tools' and shown.startswith('(wants an OK: '):
            return permission_text(shown), False, True
        allowed = (verified and shown == text and len(text) <= 4000 and text.isprintable() and QUESTION.fullmatch(text)
                   and not restricted(text))
        return shown[:4000] or THERE, bool(allowed), False

    def act(self, phone, team, stamp, data, gone):
        action, key = data['action'], data['of']
        now = time.monotonic()
        if action in ('send', 'check'):
            card, phone.review = getattr(phone, 'review', None), None
            if not card or key != card[0] or now >= card[2]:
                raise No(409, CHANGED)
            _, key, _, question, text, stop = card
        else:
            phone.review = None
        target = getattr(phone, 'targets', {}).get(key)
        if not target or target[1] != stamp or now - target[-1] >= 90:
            raise No(409, CHANGED)
        _, _, row, kind, job, _ = target
        app = row['app']
        adapter = team.hub.apps[app]

        def cancelled():
            return gone() or team.hub.apps.get(app) is not adapter or team.digest_private(row)

        def current():
            if cancelled():
                raise No(409, CHANGED)
            fresh = team.still_open(row, unique=True)
            if not fresh or binding(fresh) != binding(row) or team.digest_private(fresh) or cancelled():
                raise No(409, CHANGED)
            groups = {app: dict(ok=True, app=app, rows=[fresh])}
            jobs = [task if match else None for match, _, _, task in queued(team, groups, (app, row['id']))]
            if jobs != ([job] if job else []):
                raise No(409, CHANGED)
            if app == 'claude' and fresh.get('_stop_source'):
                fresh['_in_project'] = True
            return fresh

        fresh = current()
        where = dict(name=destination(row, job), app=self.desk.agent_names[app],
                     place=self.desk.agent_words(project(row, job)))
        if action == 'read':
            if row['state'] != NEEDS_YOU and job.get('state') != 'question':
                raise No(409, CHANGED)
            question, reply, permission = self.question(team, fresh, job)
            reply = reply and self.claim_key(row, '') not in self.claims()
            phone.reading = (key, question) if reply else None
            return dict(where, of=key, question=question, reply=reply, permission=permission)
        if action == 'review':
            reading = getattr(phone, 'reading', None)
            if not reading or reading[0] != key or self.claim_key(row, '') in self.claims():
                raise No(409, CHANGED)
            question, reply, _ = self.question(team, fresh, job)
            if not reply or reading[1] != question:
                raise No(409, CHANGED)
            text, stop = data['text'], ''
            if (not isinstance(text, str) or not text.strip() or not text.isprintable() or len(text) > 2000
                    or self.desk.agent_words(text) != text or self.desk.refuses(text) or restricted(text)):
                raise No(400, 'Only a plain answer, not a permission or private text. Check it on the PC.')
        elif action == 'stop':
            if not kind or self.stop_kind(team, fresh, job) != kind or self.claim_key(row, kind) in self.claims():
                raise No(409, CHANGED)
            question, text, stop = '', STOP if kind == 'request' else 'Interrupt this running turn.', kind
        if action in ('review', 'stop'):
            token = secrets.token_urlsafe(24)
            phone.review = token, key, now + 90, question, text, stop
            return dict(where, of=token, text=text, question=question, stop=bool(stop))

        def verify(live):
            if stop:
                if self.stop_kind(team, live, job) != stop:
                    raise No(409, CHANGED)
            elif self.desk.refuses(text) or self.question(team, live, job) != (question, True, False):
                raise No(409, CHANGED)
            return live

        def recheck():
            live = verify(current())
            if not stop and app == 't3':
                live['_phone_question'] = question
            return live

        verify(fresh)
        claim = self.claim_key(row, stop)
        if action == 'check':
            if claim in self.claims():
                raise No(409, CHANGED)
            phone.review = card
            return dict(current=True)
        with self.line.lock:
            used = self.claims()
            if claim in used or cancelled():
                raise No(409, CHANGED)
            try:
                keep(self.path, json.dumps([*used, claim]))
            except Trouble:
                raise No(503, 'The PC could not save a receipt. Nothing sent.') from None
            used.add(claim)
        try:
            if stop == 'interrupt':
                live = recheck()
                if app == 'codex':
                    live = dict(live, _stop_ref=job['turn'])
                adapter.abort(live, cancelled=cancelled)
            elif stop == 'cancel':
                team.cancel_hermes(recheck(), cancelled=cancelled)
            else:
                team.deliver(fresh, text, False, wait=.25, said=text, keep_closed=False, targeted_stop=bool(stop),
                             dispatch_turn=team.turn, cancelled=cancelled, recheck=recheck)
        except ConnectError:
            raise No(409, 'No confirmation. Check the agent on the PC before trying again.') from None
        return dict(message='Stop requested. Check the agent to see when it stops.' if stop else 'Reply submitted. Check the agent for delivery.')
