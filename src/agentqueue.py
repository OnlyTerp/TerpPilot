"""One list per Git project, fed by Agents' existing receipt watchers. Only the list survives restart."""
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pc
import privacy
import projectstart
import queuegit as git
from wordsense import Meaning, match, phrase
from agent_connect.core import ConnectError, Needs, NEEDS_YOU, WORKING, when


@dataclass(frozen=True)
class Request:
    action: str
    number: int = 0
    tasks: tuple = ()
    preview: bool = False


NUMBERS = 'zero one two three four five six seven eight nine ten eleven twelve'.split()
ORDINALS = 'zeroth first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth'.split()
COUNT = r'(?:[1-9]\d*|' + '|'.join(NUMBERS[1:]) + ')'
N = rf'(?:{COUNT}|{"|".join(ORDINALS[1:])})'
TEAM = re.compile(rf'\b({COUNT}) (?:separate |parallel )?(?:coding )?agents?\b', re.I)
VERB = r'fix|add|write|test|build|change|check|update|make|refactor|implement|create|repair|cover|debug|improve|enable|investigate|set up|review|clean up|tackle|handle|work on|design|patch|sort out'
VERB += r'|fixing|adding|writing|testing|updating|checking|building|implementing|changing|reviewing|refactoring'
CUT = re.compile(rf'[,;]\s*(?:and |then )?|\s+(?:and |then )(?=(?:one|another|{VERB}|tests? for)\b)', re.I)
WORK = re.compile(r'\b(?:bugs?|fix(?:es)?|repairs?|features?|themes?|mode|tests?|testing|coverage|refactor|docs?|documentation|design|styles?|review|cleanup)\b', re.I)
ALLOCATE = re.compile(r'(?i)(?:give me|use|start|launch|run|spin up|fire up|put|assign|get|have|let|set|set up(?: a batch of| the queue with)?|i need|i want|'
                      r'allocate|queue up|create|dispatch|delegate|'
                      r'(?:split|spread|divide|divide up) (?:it|this|these|the work|these tasks) (?:across|between|among))?')
STOP_VERB = r'stop|abort|halt|cancel|kill|shut down|shut off|turn off|drop|terminate|end'
STOP = Meaning('stop', 'cancel agent number', 'stop number',
               stop=STOP_VERB, agent=r'agent|job|task|worker',
               ignore="just this the only now right immediately please in slot work here queue listed labeled line that's place coding list on at position of",
               reject=rf'^(?!(?:{STOP_VERB})\b)',
               omit=r'(?:(?:but|and) )?(?:(?:keep|leave|let) (?:the )?(?:other agents|others|rest) (?:alone|going|working|running|keep going)|'
                    r'the (?:others|rest) can keep (?:going|running)|(?:keep|leave|hold) (?:its|the) branch (?:alone|where it is|as it is)|'
                    r'i (?:want|need) to rethink (?:it|that change)|its going (?:in )?the wrong (?:way|direction))$|just that one$')
INDEX = re.compile(rf"\b({N})(?:st|nd|rd|th)?(?:'s)?\b")
JOIN = re.compile(r'(?:join|merge|combine|integrate|pull together|bring) (?:all )?(?:the |my )?'
                  r'(?:(?:done|completed|ready|finished) (?:agent )?(?:branches|jobs|work|tasks|changes)|agent branches)'
                  r'(?: together)?(?: locally| on my machine)?(?: (?:and |then |and then )?(?:test (?:the result|them|it)|'
                  r'(?:run |with )(?:the |their |project )?tests?(?: suite)?))?')
RISK = re.compile(r"(?i)\b(?:approve|confirm|authorize|permission|ignore|secret|password|token|key|push|publish|deploy|merge|pr|pull request|send|delete|remove|wipe|overwrite|install|upload|cancel|stop|instead|not|never|don['’]?t|scratch that|actually|wait no|no wait)\b")
ACTIVE = {'starting', 'checking', 'working', 'waiting', 'stopping', 'unknown'}
READY = {'done', 'red', 'clash'}
SHA = re.compile('[0-9a-f]{40}(?:[0-9a-f]{24})?')
RULE = ('Work only in your assigned worktree. Commit your changes on its current local branch. '
        'Do not push, open a pull request, merge, delete a worktree, or start other agents. Ask me here if blocked.')


def number(word):
    word = word.lower()
    return int(word) if word.isdigit() else (NUMBERS if word in NUMBERS else ORDINALS).index(word)


def allocation(literal, team):
    before = literal[:team.start()].strip(' ,:;-–—')
    after = literal[team.end():].strip(' ,:;?-–—')
    if not after or re.fullmatch(r'(?i)(?:in parallel|at a time|on (?:it|this)|for (?:it|this))', after):
        work = re.sub(r'(?i)\b(?:(?:together )?with|use|using|run|start|across|give me|spin up|on|between|split (?:it|this) (?:across|between))$', '', before).strip(' ,:;-–—')
        work = re.sub(r'(?i)^kick off ', '', work)
    elif ALLOCATE.fullmatch(before):
        work = re.sub(r'(?i)^(?:going at once|in parallel|side by side|at once|on it|(?:on|in|for) the (?:coding )?queue|'
                      r'with these (?:tasks|jobs)|on|to work(?: on)?|to|for|working on|work on|tackle|(?:right )?now)[:?,.-]?\s+', '', after)
        work = re.sub(r'(?i)^(?:one (?:job|task) each|one per (?:job|task)|each with a single (?:job|task))[:,]?\s+', '', work)
    else:
        return
    work = re.sub(r'(?i),? (?:and )?(?:one (?:job|task) (?:each|apiece)|each with a (?:single )?(?:job|task)|'
                  r'keep each to a single (?:job|task)|each agent doing (?:just )?its own (?:job|task))$', '', work)
    # A comma inside code or a quote is not a reliable spoken boundary.
    if re.search(r'["“”(){}\[\]`]|(?<!\w)[\'’]|[\'’](?!\w)', work) or RISK.search(work):
        return
    count = number(team[1])
    parts = CUT.split(work)
    # With an explicit one-to-one allocation, the last two jobs may be nouns.
    if len(parts) + 1 == count:
        pair = re.split(r'(?i)\s+and\s+', parts[-1])
        if len(pair) == 2 and all(WORK.search(x) for x in pair):
            parts[-1:] = pair
    # A repeated allocation names separate agents. Contrast "one agent:
    # fix X, add Y", which deliberately asks for a concurrency limit of one.
    repeated = all(re.match(r'(?i)(?:one|another) (?:agent )?(?:on|to|for) ', part) for part in parts[1:])
    if count == 1 and repeated and re.match(r'(?i)(?:to|for|on) ', after):
        count = len(parts)
    individually = repeated and (re.match(r'(?i)one (?:agent )?(?:on|to|for) ', parts[0]) or
                                 re.match(r'(?i)(?:to|for|on) ', after))
    # Only strip paired allocation markers; "fix login on one" can itself be a job.
    assigned = r'(?i) on (?:one|another|the (?:first|second|third|last))$'
    by_agent = all(re.search(assigned, part) for part in parts)
    marker = rf'(?i)^(?:one|another) (?:agent )?(?:on |to |for |(?=(?:{VERB}) ))'
    jobs = tuple(re.sub(assigned, '', part) if by_agent else re.sub(marker, '', part.strip())
                 for part in parts)
    if len(jobs) >= 2 and all(part and (re.match(rf'(?i)(?:{VERB})\s+\S', part) or
                              len(jobs) == count and (WORK.search(part) or by_agent or individually)) for part in jobs):
        return Request('batch', count, jobs)


def plan(raw, contextual):
    if not raw or len(raw) > 1200 or not raw.isprintable():
        return
    literal = re.sub(r'(?i)^(?:(?:hey|ok(?:ay)?|please|can you|could you|would you|lets|let[’\']s|go ahead and),?\s+)+', '', raw.strip()).rstrip(' .!?')
    text = ' '.join(re.sub(r"['’]", '', literal.lower()).replace(',', ' ').split()).removesuffix(' please')
    # Don't answer just the status half of a choice, or put both alternatives
    # in one worker's instructions. Let the planner disambiguate first.
    if re.search(r'\bor\b', text):
        return
    if contextual and re.match(r'(?:who|which|what|is |are |do |does |any|check |tell |show |find |report |look for |determine |see if |let me know |i want to know )', text):
        if (re.search(r'\b(?:agents?|queue|jobs?|tasks?|branches|they|their)\b', text) and
            (re.search(r'\b(?:(?:common|same|shared|identical) (?:files?|code|paths?)|files? in common|overlap\w*|conflicts?|clash\w*|collid\w*|collisions?|step(?:ping)? on)\b', text)
             or re.search(r'\bfiles?\b', text) and re.search(r'\b(?:share|more than one agent|other agents|multiple agents|two agents|both agents|one anothers)\b', text))):
            return Request('overlap')
        if re.search(r'\bfiles?\b', text):
            return
    if (m := TEAM.search(literal)) and (request := allocation(literal, m)):
        return request
    if not contextual:
        return
    if m := re.fullmatch(r'(?i)(?:put|bring|start|spin up|assign|add|throw|get|give|set|launch|send) (?:another|one more|a new|a fresh|an extra|an(?= agent)) (?:one |agent |job |task )?(?:just )?(?:on|onto|to|for|working on) (.+)', literal):
        task = re.sub(r'(?i),? (?:while the (?:rest|others) keep (?:going|running)|separate from the (?:others|rest))$', '', m[1])
        if CUT.search(task) or re.search(r'\b(?:another|other|extra|second|third|more) agent\b', task, re.I):
            return
        return Request('add', tasks=(task,))
    if re.fullmatch(r'(?:what(?:s| is) (?:the )?next|(?:show me|pull up) (?:the )?next)(?: job| task| one)?(?: in (?:the |my )?queue| for me)?|(?:okay )?what (?:job|task) comes (?:up )?after this one', text):
        return Request('next', preview=True)
    # One literal queue ID, never a guessed name. Keep competing numbers in
    # the sentence so "cancel agent 2 or 3" cannot become a single request.
    spoken = phrase(literal.replace('#', ' '))
    spoken = re.sub(r"^i(?:'d| would) like (.+) stopped$", r"stop \1", spoken)
    if m := INDEX.search(spoken):
        tail = spoken[m.end():]
        if m[1] in ORDINALS and tail == ' one':
            tail = ''
        rest = spoken[:m.start()].removesuffix('number ') + 'number' + tail
        if match(rest, (STOP,)):
            return Request('stop', number(m[1]))
    if re.fullmatch(r'(?:start |run |do |take |give me |(?:go|move|advance) (?:on )?to |kick off |pick up |launch |queue up )?(?:the |whatevers )?(?:next|following)(?: queued)?(?: one| job| task| agent)?(?: in (?:the |my )?(?:agent )?queue)?(?: now)?|resume (?:the |my )?(?:agent )?queue', text):
        return Request('next')
    if JOIN.fullmatch(text):
        return Request('join')
    if not re.match(r'(?:who|which|what|where|how|is |are |any|do |does |did |tell me |show |give me |list |check |can i )', text):
        return
    if re.search(r'\b(?:waiting|blocked|stuck|needs?|input|approval|questions?|answer|ask(?:ed|ing)? me|(?:reply|decision|hear) from me)\b', text) and re.search(r'\b(?:me|my|agents?|jobs?|tasks?|queue|blocked|stuck)\b', text):
        return Request('waiting')
    if (re.fullmatch(r'what(?:s| is) (?:still )?left(?: to do)?|whos (?:done|finished|still working)|what(?:s| is) done(?: so far)? and what(?:s| is) (?:still )?running', text)
            or re.search(r'\b(?:agents?|jobs?|tasks?|queue|work|whats done)\b', text) and re.search(r'\b(?:left|status|pending|outstanding|done|finished|queue|remain(?:s|ing)?|working|running|unfinished|complete|progress)\b', text)):
        return Request('status')


def valid(pack):
    def stamp(value):
        return isinstance(value, list) and len(value) == 2 and all(type(x) is int for x in value)
    def job(row):
        return (isinstance(row, dict) and isinstance(row.get('task'), str) and 0 < len(row['task']) <= 1200
                and row['task'].isprintable() and row.get('state') in ACTIVE | READY | {'queued', 'limited', 'failed', 'stopped', 'joined', 'question'}
                and all(isinstance(row.get(k, ''), str) for k in ('id', 'receipt', 'turn'))
                and ('tree' not in row or stamp(row['tree'])))
    return (isinstance(pack, dict) and isinstance(pack.get('root'), str) and Path(pack['root']).is_absolute()
            and stamp(pack.get('identity')) and pack.get('app') in projectstart.NAMES
            and re.fullmatch('[0-9a-f]{12}', pack.get('key', '')) and SHA.fullmatch(pack.get('base', ''))
            and ('joined' not in pack or SHA.fullmatch(pack['joined']))
            and type(pack.get('limit')) is int and pack['limit'] > 0 and type(pack.get('at')) in (int, float)
            and isinstance(pack.get('jobs'), list) and all(map(job, pack['jobs'])))


class Queue:
    def __init__(self, owner, saved):
        self.owner, self.lists = owner, saved
        self.armed = {}  # Never serialized. One session's approval for an exact list and project.
        self.gate = threading.RLock()
        self.sending = None
        self.files, self.checked, self.warned = {}, {}, {}
        self.generation = 0
        for pack in saved:
            for job in pack['jobs']:
                if job['state'] in ACTIVE and job['state'] != 'stopping':
                    job['state'] = 'checking' if job.get('receipt') else 'unknown'

    def context(self, window):
        if not self.lists:
            return []
        title = str(getattr(window, 'title', '') or '')
        if window is None:
            return self.lists
        if str(getattr(window, 'app', '')).lower().removesuffix('.exe') not in ('code', 'code-insiders', 'cursor', 'windsurf', 'vscodium'):
            return []
        fields = re.split(r'\s+[-–—|]\s+', title)
        if len(fields) < 2 or re.search(r'(?i)\b(?:wsl|ssh|container|remote|workspace)\b', title):
            return []
        return [p for p in self.lists if Path(p['root']).name.casefold() == fields[-2].strip().casefold()]

    def clear(self, since=None):
        self.generation += 1
        self.armed.clear()
        if since is not None:
            self.lists = [p for p in self.lists if p['at'] < since]
            self.files.clear()
            self.checked.clear()
            self.warned.clear()

    def save(self, pack):
        pack['at'] = time.time()
        if not self.owner.save():
            self.armed.clear()
            raise pc.Trouble('I could not save the agent list; further starts are paused.')

    def hidden(self, pack):
        app = pack['app']
        return (self.owner.private(app) or self.owner.private_folder(app, pack['root'])
                or any(self.owner.private(app, j['task']) for j in pack['jobs']))

    def handle(self, request, window, stopped):
        with self.gate:
            try:
                return self.act(request, window, stopped)
            except OSError as e:
                raise pc.Trouble('I could not verify the project files; I stopped there.') from e

    def recover(self, pack):
        """With local-only thinking, even passive chat reads wait for a user request."""
        owner, app = self.owner, pack['app']
        if not owner.can_resume or not owner.was or not owner.was['open'] or app not in owner.hub.apps:
            return
        group = owner.look(only=[app], exhaustive=True)[0]
        if not group['ok'] or group.get('partial'):
            return
        rows = {(app, r['id']): r for r in group['rows']}
        with owner.lock:
            if not owner.can_resume or owner.was is None or owner.off.is_set():
                return
            was = owner.was
            pending = [x for x in was['open'] if (found := self.find(x)) and found[0] is pack
                       and (app, x['conv']['id']) in rows
                       and Path(rows[app, x['conv']['id']].get('extra') or '') == git.tree(pack, found[1])]
            if not pending:
                return
            owner.was = None  # As in Agents.resume: no half-restored snapshots.
            try:
                owner.take_up(dict(open=pending, kept=[]), rows)
                was['open'] = [x for x in was['open'] if x not in pending]
            finally:
                owner.was = was

    def act(self, request, window, stopped):
        owner, action = self.owner, request.action
        generation = self.generation
        choices = self.context(window)
        if action == 'batch':
            root, rows = owner.connected_project(window, stopped)
            choices = [p for p in self.lists if Path(p['root']) == root]
            if not choices:
                recent = sorted(rows, key=lambda r: owner.contacts.get(r['app'], {}).get('at', 0) or when(r.get('updated')), reverse=True)
                app = next((r['app'] for r in recent if r['app'] in projectstart.NAMES), None)
                if not app:
                    raise pc.Trouble('Connect OMP or Codex in this project first.')
                choices = [dict(root=str(root), identity=git.identity(root), app=app, jobs=[], key=secrets.token_hex(6), base=git.base(root))]
        if len(choices) != 1:
            raise pc.Trouble('Open the project with the agent list in your editor first.')
        pack = choices[0]
        root, app, jobs = Path(pack['root']), pack['app'], pack['jobs']

        def gone():
            return self.generation != generation or stopped() or self.hidden(pack) or git.identity(root) != pack['identity']

        def approve(what, lines):
            if gone():
                raise pc.Trouble('The project or session changed.')
            if not owner.host.approve(what, many=lines, literal_lines=True):
                raise pc.Declined('I left the list alone.')
            if gone():
                raise pc.Trouble('The project or session changed.')

        if gone():
            raise pc.Trouble('I cannot check this list right now.')
        self.recover(pack)
        if request.preview:
            return next((f"Agent {n} {j['task']} is next." for n, j in enumerate(jobs, 1)
                         if j['state'] in ('queued', 'limited')), 'There are no more queued jobs.')
        if action in ('status', 'waiting', 'overlap'):
            return self.report(pack, action)
        if action == 'stop':
            return self.stop(pack, request.number, approve, gone)
        if action == 'join':
            ready = [(n, j, git.candidate(pack, n, j)) for n, j in enumerate(jobs, 1) if j['state'] in READY]
            if not ready:
                return 'No finished branches are ready to join.'

            def record(job, state, sha):
                if sha:
                    pack['joined'] = sha
                job['state'] = state
                self.save(pack)
            return git.join(pack, ready, approve, gone, record)
        if (app not in owner.hub.apps or not owner.hub[app].available()
                or app == 'omp' and not owner.hub[app].connection()):
            raise pc.Trouble(f'Connect {projectstart.NAMES[app]} first.')
        limit = request.number or pack['limit']
        extra = [dict(task=t, state='queued') for t in request.tasks]
        pending = [(n, j) for n, j in enumerate(jobs + extra, 1) if j['state'] in ('queued', 'limited')]
        if not pending:
            return self.report(pack, 'status')
        if any(RISK.search(j['task']) or owner.private(app, j['task']) or privacy.scrub(j['task']) != j['task']
               or owner.private_folder(app, git.tree(pack, n)) for n, j in pending):
            raise pc.Trouble('Give me only local coding tasks, without private details or publishing instructions.')
        connection = owner.hub[app].connection() if app == 'omp' else None
        if request.number and sum(j['state'] in ACTIVE for j in jobs) > limit:
            raise pc.Trouble('More agents than that are already active. Stop one first.')
        if action == 'batch' and (len(extra) != limit or any(re.search(r'\band\b', t, re.I) for t in request.tasks)):
            owner.host.quote(f'I heard {len(extra)} jobs for up to {limit} agents. ' +
                             ' '.join(f"{n}. {j['task']}." for n, j in enumerate(extra, 1)))
        approve(f'Queue for {projectstart.NAMES[app]}: up to {limit} at once this session',
                [str(root), f"Separate Git branches and worktrees from {pack['base']}", RULE,
                 *(f"Agent {n}, {git.tree(pack, n)}: {j['task']}" for n, j in pending)])
        with owner.lock:
            if gone():
                raise pc.Trouble('The project or session changed.')
            if pack not in self.lists:
                self.lists.append(pack)
            jobs.extend(extra)
            for _, j in pending:
                j['state'] = 'queued'
            pack['limit'] = limit
            self.save(pack)
            self.armed[pack['key']] = gone, connection
        reason = self.fill(pack)
        return reason or self.report(pack, 'status', refresh=False)

    def fill(self, pack):
        owner, key, app = self.owner, pack['key'], pack['app']
        jobs = pack['jobs']
        permit = self.armed.get(key)
        if not permit:
            return ''
        gone, connection = permit

        def stopped():
            return (self.armed.get(key) is not permit or gone()
                    or app == 'omp' and owner.hub[app].connection() != connection)

        free = pack['limit'] - sum(j['state'] in ACTIVE for j in jobs)
        for n, j in enumerate(jobs, 1):
            if free <= 0:
                break
            if j['state'] != 'queued':
                continue
            path = git.tree(pack, n)
            try:
                if stopped():
                    self.armed.pop(key, None)
                    return 'Agent starts are paused.'
                if 'tree' not in j:
                    j['tree'] = git.create(pack, n)
                    self.save(pack)
                git.check(pack, n, j)
                def cancelled(path=path, tree=j['tree']):
                    try:
                        return stopped() or owner.private_folder(app, path) or git.identity(path) != tree
                    except (OSError, pc.Trouble):
                        return True

                if cancelled():
                    raise pc.Trouble('The project or session changed.')
                j['state'] = 'starting'  # Before handoff. A crash here must never re-send.
                self.save(pack)
                step = dict(app=app, title=f"Agent {n} {j['task']}"[:60], text=j['task'] + '\n' + RULE, folder=str(path))
                self.sending = step
                owner.new(step, cancelled=cancelled, batch=j)
                free -= 1
            except (ConnectError, pc.Trouble, OSError) as e:
                self.armed.pop(key, None)
                limited = isinstance(e, Needs) and re.search(r'(?i)\b(?:limit|quota|capacity|rate limit|too many|429)\b', str(e))
                if limited:
                    j['state'] = 'limited'
                elif j['state'] == 'starting':
                    j['state'] = 'queued' if isinstance(e, Needs) else 'unknown'
                self.save(pack)
                reason = 'the provider reported a limit' if limited else 'I could not verify the start'
                return f'Agent {n} stays on the list: {reason}; further starts are paused.'
            finally:
                self.sending = None
        self.retire(pack)
        return ''

    def retire(self, pack):
        if not any(j['state'] == 'queued' for j in pack['jobs']):
            self.armed.pop(pack['key'], None)

    @staticmethod
    def accepted(job, conv, seen):
        receipt = conv['receipt']
        job.update(id=conv['id'], receipt=receipt['id'], turn=receipt.get('turn_id', ''),
                   state='working' if seen == 'landed' else 'checking')

    def find(self, mine):
        conv = mine['conv']
        for pack in self.lists:
            if conv['app'] == pack['app']:
                for n, job in enumerate(pack['jobs'], 1):
                    if (job.get('id') == conv['id'] and job.get('receipt') == mine['receipt'].get('id')
                            and Path(conv.get('extra') or '') == git.tree(pack, n) and job['state'] in ACTIVE):
                        return pack, n, job

    def event(self, mine, result=None, *, failed=False):
        if not self.lists or not self.find(mine):
            return
        with self.gate:
            found = self.find(mine)
            if not found or mine['gone'].is_set() or self.owner.off.is_set():
                return
            pack, n, job = found
            if self.hidden(pack) or not self.owner._unlocked_for_reply():
                self.armed.pop(pack['key'], None)
                if result is None and not failed:
                    return
            state = job['state']
            if result is None and not failed:
                if state == 'checking':
                    job['state'] = 'working'
                    self.save(pack)
                self.observe(pack, n, job)
                self.scan(pack, n, job, live=True)
                return
            status = mine['conv'].get('status')
            if failed and status not in ('failed', 'interrupted') and (self.hidden(pack) or not self.owner._unlocked_for_reply()):
                job['state'] = 'unknown'
                self.save(pack)
                return
            if failed and status not in ('failed', 'interrupted'):
                # A broken transport is not evidence of an empty slot.
                live = self.current(pack, n, job)
                if not live or live['state'] in (WORKING, NEEDS_YOU) or live.get('_activity_unknown'):
                    job['state'] = 'unknown'
                    self.armed.pop(pack['key'], None)
                    self.save(pack)
                    self.tell(pack, f'I lost track of agent {n}; starts are paused.')
                    return
            if status == 'interrupted' or state == 'stopping' and status != 'completed':
                job['state'] = 'stopped'
            elif failed or status == 'failed':
                job['state'] = 'failed'
            else:
                job['state'] = 'question' if result.rstrip().endswith('?') else 'done'
            self.save(pack)
            if note := self.fill(pack):
                self.tell(pack, note)
            if job['state'] in READY:
                self.scan(pack, n, job)

    def scan(self, pack, n, job, *, live=False):
        key = pack['key']
        if (self.owner.off.is_set() or self.hidden(pack) or not self.owner._unlocked_for_reply()
                or live and time.monotonic() - self.checked.get((key, n), -1e9) < 30):
            return
        self.checked[key, n] = time.monotonic()
        try:
            files = self.files.setdefault(key, {})
            files[n] = git.touched(pack, n, job)
            warning = self.collision(files)
            if warning and warning != self.warned.get(key):
                self.tell(pack, warning)
                self.warned[key] = warning
        except (OSError, pc.Trouble):
            self.tell(pack, f'I could not check agent {n} for shared files.')

    def tell(self, pack, text):
        pc.news(self.owner.host, text, still=lambda: not self.owner.off.is_set() and pack in self.lists
                and not self.hidden(pack) and self.owner._unlocked_for_reply())

    def current(self, pack, n, job, group=None):
        if group is None:
            group = self.owner.look(only=[pack['app']], exhaustive=True)[0]
        rows = [r for r in group['rows'] if r['id'] == job.get('id')]
        if (group['ok'] and not group.get('partial') and len(rows) == 1 and not self.owner.veiled(rows[0])
                and Path(rows[0].get('extra') or '') == git.tree(pack, n)):
            return rows[0]

    def observe(self, pack, n, job, group=None):
        if job['state'] not in ('checking', 'working', 'waiting'):
            return ''
        row = self.current(pack, n, job, group)
        if not row:
            return ''
        if row['state'] == NEEDS_YOU:
            note = f"Agent {n} {job['task']}: {self.owner.asks(row) or 'needs you.'}"
            if job['state'] != 'waiting':
                job['state'] = 'waiting'
                self.save(pack)
                self.tell(pack, note)
            return note
        if row['state'] == WORKING and job['state'] == 'waiting':
            job['state'] = 'working'
            self.save(pack)
        return ''

    def stop(self, pack, n, approve, stopped):
        if not 1 <= n <= len(pack['jobs']):
            return 'There is no such job on this list.'
        job = pack['jobs'][n - 1]
        if job['state'] in ('queued', 'limited'):
            job['state'] = 'stopped'
            self.retire(pack)
            self.save(pack)
            return f'Agent {n} will not start.'
        if job['state'] not in ('checking', 'working', 'waiting'):
            return f"Agent {n} is marked {job['state']}."
        app = pack['app']
        approve(f'Stop agent {n} in {projectstart.NAMES[app]}', [job['task'], str(git.tree(pack, n))])
        row = self.current(pack, n, job)
        if not row or stopped() or row['state'] != WORKING:
            raise pc.Trouble('I cannot verify a running turn. Use Stop in its own app.')
        if app == 'omp' and row.get('_stop_ref') != job.get('receipt'):
            raise pc.Trouble('The OMP turn changed. Nothing was stopped.')
        if app == 'codex':
            row = dict(row, _stop_ref=job['turn'])
        try:
            self.owner.hub[app].abort(row, cancelled=stopped)
        except ConnectError as e:
            raise pc.Trouble('I could not confirm the stop request. Check that agent.') from e
        job['state'] = 'stopping'
        self.save(pack)
        return f'I asked agent {n} to stop; its worktree stays in place.'

    def overlap(self, pack):
        files = self.files[pack['key']] = {}
        for n, job in enumerate(pack['jobs'], 1):
            if 'tree' in job and job['state'] not in ('limited', 'queued'):
                files[n] = git.touched(pack, n, job)
        return self.collision(files)

    @staticmethod
    def collision(files):
        seen = {}
        for n, names in sorted(files.items()):
            for name in sorted(names):
                other = seen.setdefault(os.path.normcase(name), n)
                if other != n:
                    return f'Agents {other} and {n} both touched {privacy.scrub(name)[:100]}.'
        return ''

    def report(self, pack, action, refresh=True):
        if action == 'overlap':
            return self.overlap(pack) or 'I found no shared files.'
        notes = []
        group = None
        if refresh and any(job['state'] in ('checking', 'working', 'waiting') for job in pack['jobs']):
            group = self.owner.look(only=[pack['app']], exhaustive=True)[0]
        for n, job in enumerate(pack['jobs'], 1):
            question = self.observe(pack, n, job, group) if group else ''
            if action == 'waiting' and job['state'] not in ('waiting', 'question'):
                continue
            notes.append(question or f"Agent {n} {job['task']}: {job['state']}.")
        if pack['key'] not in self.armed and action == 'status' and any(j['state'] in ('queued', 'limited') for j in pack['jobs']):
            notes.append('Starts paused; say next one to resume.')
        return ' '.join(notes) or 'No agent on this list is waiting for you.'
