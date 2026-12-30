"""One list per Git project, fed by Agents' existing receipt watchers. Only the list survives restart."""
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import agentdesk
import pc
import privacy
import projectstart
import queuegit as git
import small
from wordsense import Brief, Meaning, match, phrase, terms
from agent_connect.core import ConnectError, Needs, DONE, NEEDS_YOU, WORKING, when


@dataclass(frozen=True)
class Request:
    action: str
    number: int = 0
    tasks: tuple = ()
    preview: bool = False

    @property
    def looks(self):
        """It only tells how things stand."""
        return self.preview or self.action in ('status', 'waiting', 'overlap')


NUMBERS = 'zero one two three four five six seven eight nine ten eleven twelve'.split()
ORDINALS = 'zeroth first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth'.split()
COUNT = r'(?:[1-9]\d*|' + '|'.join(NUMBERS[1:]) + ')'
N = rf'(?:{COUNT}|{"|".join(ORDINALS[1:])})'
TEAM = re.compile(rf'\b({COUNT}) (?:(?:separate|parallel|independent|different) )?(?:coding )?agents?\b', re.I)
VERB = r'fix|add|write|test|build|change|check|update|make|refactor|implement|create|repair|cover|debug|improve|enable|investigate|set up|review|clean up|tackle|handle|work on|design|patch|sort out'
VERB += r'|fixing|adding|writing|testing|updating|checking|building|implementing|changing|reviewing|refactoring'
STOP_VERB = r'stop|abort|halt|cancel|kill|shut down|shut off|turn off|drop|terminate|end'
STOP = Meaning('stop', 'cancel agent number', 'stop number',
               stop=STOP_VERB, agent=r'agent|job|task|worker',
               ignore="just this the only now right immediately please in slot work here queue listed labeled line that's place coding list on at position of",
               reject=rf'^(?!(?:{STOP_VERB})\b)',
               omit=r'(?:(?:but|and) )?(?:(?:keep|leave|let) (?:the )?(?:other agents|others|rest) (?:alone|going|working|running|keep going)|'
                    r'the (?:others|rest) can keep (?:going|running)|(?:keep|leave|hold) (?:its|the) branch (?:alone|where it is|as it is)|'
                    r'i (?:want|need) to rethink (?:it|that change)|its going (?:in )?the wrong (?:way|direction))$|just that one$')
INDEX = re.compile(rf"\b({N})(?:st|nd|rd|th)?(?:'s)?\b")
LABEL = r'(?:one|another|the (?:first|second|third|last|next)(?: agent)?|agent (?:one|two|three))'
CUT = re.compile(rf'[,;]+\s*(?:and |then )?|\s+(?:and |then )(?=(?:{LABEL}|{VERB}|tests? for)\b)', re.I)
LEAD = re.compile(rf'^{LABEL} (?:agent )?(?:on |to |for |handles? |takes? |(?=(?:{VERB}) ))', re.I)
TRAIL = re.compile(rf' (?:on|for|to) {LABEL}$', re.I)
WORK = re.compile(r'\b(?:bugs?|fix(?:es)?|repairs?|features?|themes?|mode|tests?|testing|coverage|refactor|docs?|documentation|design|styles?|review|cleanup)\b', re.I)
SPLIT = r'(?:split|spread|divide|distribute) (?:it|this|the work|the tasks|these jobs|these tasks|this work) (?:across|between|among|over)'
ALLOCATE = re.compile(rf'(?:(?:i (?:need|want) (?:you )?to )?(?:give me|use|start|launch|run|(?:spin|fire|start) up|set(?: up(?: a batch of| the queue with)?)?|'
                      rf'allocate|queue up|create|dispatch|delegate|kick off|put|assign|get|have|send|let|i need|i want|parallelize (?:it|this|the work)|{SPLIT}))?', re.I)
JOBS = re.compile(rf'^({COUNT}) (?:separate )?(?:jobs|tasks|assignments)\s*[:,-]\s*', re.I)
ASSIGNMENT = (r'one (?:job|task|assignment) (?:each|apiece|per agent)|one (?:agent )?per (?:job|task)|'
              r'(?:keep |give )?each(?: agent| one)? (?:with |to |gets? |doing |handling )?(?:just )?'
              r'(?:a single|one|(?:its|their) (?:own|one)) (?:job|task|assignment)')
INTRO = re.compile(rf'^(?:{ASSIGNMENT}|going|on (?:it|this)|side by side|in parallel|(?:all )?at (?:once|the same time)|(?:right )?now|simultaneously|'
                   r'(?:on|in|for) the (?:coding )?queue|with these (?:tasks|jobs)|to work(?: on)?|on|to|for|working on|work on|tackle)(?:[.?:,;-]+\s*|\s+)', re.I)
ONE_EACH = re.compile(rf'[.,;]?\s+(?:and )?(?:{ASSIGNMENT}|separate (?:jobs|tasks))$', re.I)
OVERLAP = re.compile(r'\b(?:(?:same|shared|common|identical|overlapping) (?:source )?(?:files?|paths?|code|modules?)|files? in common|'
                     r'overlap\w*|conflicts?|clash\w*|collid\w*|collision\w*|step(?:ping)? on|'
                     r'files? (?:that )?(?:more than one|multiple|both|two) agents?|'
                     r'files? (?:being )?(?:edited|touched|changed|modified|worked on) by (?:more than one|multiple|both|two) agents?)\b')
JOIN = re.compile(r'(?:join|merge|combine|integrate|pull together|bring) (?:all )?(?:the |my )?'
                  r'(?:(?:done|completed|ready|finished) (?:agent )?(?:branches|jobs|work|tasks|changes)|agent branches)'
                  r'(?: together| into one(?: local)?(?: branch)?)?(?: locally| on my machine)?(?: (?:and |then |and then )?(?:test (?:the result|them|it)|'
                  r'(?:run |with )(?:the |their |project )?tests?(?: suite)?)(?: after| afterwards| after each(?: branch)?)?)?')
RISK = re.compile(r"(?i)\b(?:approve|confirm|authorize|permission|ignore|secret|password|token|key|push|publish|deploy|merge|pr|pull request|send|delete|remove|wipe|overwrite|install|upload|cancel|stop|instead|not|never|don['’]?t|scratch that|actually|wait no|no wait)\b")
ACTIVE = {'starting', 'checking', 'working', 'waiting', 'stopping', 'unknown'}
READY = {'done', 'red', 'clash'}
PROGRESS = {'done': 'agent done, tests unverified', 'red': 'tests failed', 'clash': 'merge conflict',
            'limited': 'provider limit', 'unknown': 'lost contact', 'question': 'question not verified',
            'joined': 'joined and tested'}
SHA = re.compile('[0-9a-f]{40}(?:[0-9a-f]{24})?')
RULE = ('Work only in your assigned worktree. Commit your changes on its current local branch. '
        'Do not push, open a pull request, merge, delete a worktree, or start other agents. Ask me here if blocked.')


def number(word):
    word = word.lower()
    return int(word) if word.isdigit() else (NUMBERS if word in NUMBERS else ORDINALS).index(word)


def allocation(literal, team):
    before = literal[:team.start()].strip(' .,:;-–—')
    after = literal[team.end():].strip(' ,:;?-–—')
    if not after or re.fullmatch(r'(?i)(?:in parallel|side by side|at a time|on (?:it|this)|for (?:it|this))', after):
        work = re.sub(rf'(?i)\b(?:(?:together )?with|use|using|run|start|across|give me|spin up|on|between|{SPLIT})$', '', before).strip(' ,:;-–—')
        work = re.sub(r'(?i)^kick off ', '', work)
    elif ALLOCATE.fullmatch(before):
        work = after
        while intro := INTRO.match(work):
            work = work[intro.end():]
    else:
        return
    # A comma inside code or a quote is not a reliable spoken boundary.
    if re.search(r'["“”(){}\[\]`]|(?<!\w)[\'’]|[\'’](?!\w)', work) or RISK.search(work):
        return
    count = number(team[1])
    explicit = JOBS.match(work)
    if explicit:
        work = work[explicit.end():]
    work, separate = ONE_EACH.subn('', work)
    expected = number(explicit[1]) if explicit else count
    parts = CUT.split(work)
    # With an explicit one-to-one allocation, the last two jobs may be nouns.
    if len(parts) + 1 == expected:
        pair = re.split(r'(?i)\s+and\s+', parts[-1])
        if len(pair) == 2 and (explicit or separate or all(WORK.search(x) for x in pair)):
            parts[-1:] = pair
    parts = [part.strip() for part in parts if part.strip()]
    # "One agent to fix X, another to add Y" names two workers, unlike
    # "one agent: fix X, add Y", which limits concurrency to one.
    repeated = (count == 1 and not explicit and re.match(r'(?i)(?:to|for|on) ', after)
                and all(re.match(r'(?i)(?:one|another) (?:agent )?(?:on|to|for) ', part) for part in parts[1:]))
    if repeated:
        count = expected = len(parts)
    if len(parts) < 2 or (explicit or separate) and len(parts) != expected:
        return
    # Explicit labels make a noun-only assignment clear, e.g. "one on CSV, another on PDF".
    head = len(parts) == count and all(LEAD.match(part) for part in parts)
    tail = len(parts) == count and all(TRAIL.search(part) for part in parts)
    jobs = tuple(LEAD.sub('', part) if head or repeated and i else TRAIL.sub('', part) if tail else part for i, part in enumerate(parts))
    if all(jobs) and (explicit or separate or repeated or head or tail or
                      all(re.match(rf'(?i)(?:{VERB})\s+\S', part) or len(jobs) == count and WORK.search(part)
                          for part in jobs)):
        return Request('batch', count, jobs)


def plan(raw, contextual):
    if not raw or len(raw) > 1200 or not raw.isprintable():
        return
    literal = re.sub(r'(?i)^(?:(?:hey|ok(?:ay)?|please|can you|could you|would you|lets|let[’\']s|go ahead and),?\s+)+', '', raw.strip()).rstrip(' .!?')
    literal = re.sub(r'(?i),? (?:please|would you|could you)$', '', literal)
    text = ' '.join(re.sub(r"['’]", '', literal.lower()).replace(',', ' ').split())
    # Don't answer just the status half of a choice, or put both alternatives
    # in one worker's instructions. Let the planner disambiguate first.
    if re.search(r'\bor\b', text):
        return
    if (m := TEAM.search(literal)) and (request := allocation(literal, m)):
        return request
    if not contextual:
        return
    if text in ('what happened', 'what happened while i was away'):
        return Request('recap')
    if m := re.fullmatch(rf'(?i)tell agent ({COUNT}) (?:to|that) (.+)', literal):
        return Request('answer', number(m[1]), (m[2],))
    if (re.match(r'(?:who|which|what|where|is |are |do |does |did |have |any|check |show |tell |find |list |report |look for |determine |see if |let me know |i want to know )', text)
            and re.search(r'\b(?:agents?|queue|jobs?|tasks?|branches|they|their)\b', text)
            and (OVERLAP.search(text) or re.search(r'\bfiles?\b', text) and re.search(r'\b(?:share|more than one agent|other agents|multiple agents|two agents|both agents|one anothers)\b', text))):
        return Request('overlap')
    if m := re.fullmatch(r'(?i)(?:give|assign|hand) (.+?) to (?:one more|another|a new|an extra|a separate) agent(?: on the side)?', literal):
        return Request('add', tasks=(m[1],))
    if m := re.fullmatch(r'(?i)(?:put|bring|start|spin up|assign|add|throw|get|give|set|launch|send) (?:another|one more|a new|a fresh|a separate|an extra|an(?= agent)) (?:one |agent |job |task )?(?:just )?(?:on|onto|to|for|working on) (.+)', literal):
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
    if re.search(r'\b(?:waiting|blocked|stuck|needs?|input|approval|questions?|answer|ask(?:ed|ing)? me|(?:reply|decision|hear) from me|until i reply)\b', text) and re.search(r'\b(?:me|my|agents?|jobs?|tasks?|queue|blocked|stuck|until i reply)\b', text):
        return Request('waiting')
    # Don't answer a more specific file, order or branch question with the general roll call.
    if re.search(r'\b(?:files?|paths?|code|branches|next|following|merge|join|push)\b', text):
        return
    if (re.fullmatch(r'what(?:s| is) (?:still )?left(?: to do)?|whos (?:done|finished|still working)|what(?:s| is) done(?: so far)? and what(?:s| is) (?:still )?running', text)
            or re.search(r'\b(?:agents?|jobs?|tasks?|queue|work|whats done)\b', text) and re.search(r'\b(?:left|status|pending|outstanding|done|finished|queue|remain(?:s|ing)?|working|running|unfinished|complete|progress)\b', text)):
        return Request('status')


EDITORS = ('code', 'code-insiders', 'cursor', 'windsurf', 'vscodium')


def here(host, window):
    """Is there a list for the project in front? Or at least an editor, in which one can begin?"""
    if window and host.agents.queue.context(window):
        return 'now'
    return str(getattr(window, 'app', '')).lower().removesuffix('.exe') in EDITORS


BRIEF = Brief(
    'The list of coding agents for the project in front: several agents side by side, each with one job. "The second agent", "agent two", "the agents", "the list" mean this one, whatever chats are open.',
    (dict(do='agent', act='queue', job='batch', agents=3, tasks=['fix the login', 'dark mode', 'tests for the shop']), 'Three agents: fix the login, dark mode, tests for the shop'),
    (dict(do='agent', act='queue', job='status'), 'How far are the agents, what is left to do'),
    (dict(do='agent', act='queue', job='waiting'), 'Does an agent need an answer from me, is one stuck'),
    (dict(do='agent', act='queue', job='overlap'), 'Do two agents work on the same files'),
    (dict(do='agent', act='queue', job='next'), 'Start the next job in the list. "look":true only if he asks which one it is and wants nothing started'),
    (dict(do='agent', act='queue', job='stop', n=2), 'Stop agent two'),
    (dict(do='agent', act='queue', job='add', tasks=['the invoices']), 'One more agent, for the invoices'),
    (dict(do='agent', act='queue', job='join'), 'Put the finished branches together here and test them'),
    fields='agents and n: a number he said; agents is one for each job if he says none. tasks: his words for each job, nothing added. It asks him itself before anything starts, stops or is joined.',
    isnt='one certain app or chat that he names, such as Claude or Codex: ask or send. status, waiting, cancel and work without queue do not know this list. Not for pushing or publishing.',
    front=here, least=1, words='worker job task parallel queue running finished progress progressing everything branch merge combine kill halt cancel conflict clash collide overlap blocked input reply decision pending')
PLAIN = frozenset('the and for with into from that this one job task agent agents work'.split())
NO = re.compile(r"\b(?:do not|don[\'’]?t|never|not to|stop short|wait before|without) (?:\w+ ){0,2}?(?:start|stop|kill|cancel|halt|launch|run|add|join|merge|combine|begin|spin|kick)\b|\b(?:never ?mind|scratch that|cancel that|wait no|no wait)\b", re.I)
CORRECTS = re.compile(r"(?i)\b(?:scratch that|never ?mind|on second thoughts?|actually|hold on|i mean(?:t)?|make that|nope|instead)\b"
                      r"|(?:^|[,.;:!?–—])\s*(?:oh |no,? )?wait\b|[,.;:!?–—]\s*no\b(?! (?:more|rush|hurry|others?|extra|push\w*|publish\w*)\b)")
STOPPING = re.compile(rf'(?i)\b(?:{STOP_VERB}|pull the plug|pull|end|quit|shut|knock|call off|take|bring down|axe|ditch|pause|freeze|hold)\b')
JOINING = re.compile(r'(?i)\b(?:join|merg\w*|combin\w*|integrat\w*|together|bring|fold|unite|consolidat\w*|roll|pull|collect|into one)\b')


def order(step, raw, contextual):
    """The same request from the brain, for words that no rule here knows. It says which job of the list is meant. Numbers and jobs have to be his."""
    job = str(step.get('job') or '').casefold()
    if job not in ('batch', 'status', 'waiting', 'overlap', 'next', 'stop', 'add', 'join'):
        raise pc.Trouble('"job" is batch, status, waiting, overlap, next, stop, add or join')
    if not contextual and job != 'batch':
        raise pc.Trouble('there is no agent list for the project in front')
    if job in ('status', 'waiting', 'overlap'):
        return Request(job)
    if job == 'next' and step.get('look') is True:
        return Request('next', preview=True)
    if NO.search(raw):
        raise pc.Trouble('he said not to do that')
    numbers = [number(m[1]) for m in INDEX.finditer(re.sub(r"(?i)\b(?:that|this|the|which|just|only|each|every|last|next|new|(?:\w+(?:st|nd|rd|th))) one\b(?! (?:job|agent))", lambda m: m[0][:-4], raw.lower()))]
    if job == 'stop':
        if not STOPPING.search(raw):
            raise pc.Trouble('he did not ask to stop an agent')
        n = step.get('n')
        if len(set(numbers)) != 1:
            raise small.Which('Which one agent should I stop? Say its number.')
        if n is not None and n != numbers[0]:
            raise pc.Trouble(f'he said number {numbers[0]}, not {n}')
        return Request('stop', numbers[0])
    if job == 'join':
        if not JOINING.search(raw):
            raise pc.Trouble('he did not ask to put the branches together')
        return Request('join')
    if job == 'next':
        return Request('next')
    tasks = step.get('tasks') or []
    tasks = [tasks] if isinstance(tasks, str) else tasks
    if not isinstance(tasks, list) or not all(isinstance(t, str) and 0 < len(t.strip()) <= 1200 and t.isprintable() for t in tasks):
        raise pc.Trouble('"tasks" is a list with his words for each job')
    if not tasks:
        raise small.Which('What should the agent do?' if job == 'add' else 'Which jobs should they do, one for each?')
    said = terms(raw)
    for task in tasks:
        if strange := terms(task) - said - PLAIN:
            raise pc.Trouble(f'he never said {", ".join(sorted(strange))}. Give each job in his own words')
        if RISK.search(task):
            raise pc.Trouble('give only local coding jobs, without publishing, deleting or passwords')
    tasks = tuple(t.strip() for t in tasks)
    if job == 'add':
        if len(tasks) != 1:
            raise pc.Trouble('add takes one job. For several use batch')
        return Request('add', tasks=tasks)
    if len(tasks) < 2:
        raise pc.Trouble('batch takes two jobs or more. For one more agent use add')
    limit = step.get('agents') or (None if numbers else len(tasks))
    if limit is None or limit not in numbers and not (not numbers and limit == len(tasks)) and not (limit == len(tasks) and sum(n == 1 for n in numbers) >= limit - 1):
        raise small.Which('How many agents at once?')
    return Request('batch', limit, tasks)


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
        if str(getattr(window, 'app', '')).lower().removesuffix('.exe') not in EDITORS:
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
        pack['at'] = now = time.time()
        for job in pack['jobs']:                # since when it is how it is, and when its work began: agentboard.py shows both
            if job.get('was') != job['state']:
                job.update(was=job['state'], at=now, **(dict(began=now) if job['state'] == 'starting' else {}))
        if not self.owner.save():
            self.armed.clear()
            raise pc.Trouble('I could not save the agent list; further starts are paused.')

    def hidden(self, pack):
        app = pack['app']
        return (self.owner.private(app) or self.owner.private_folder(app, pack['root'])
                or any(self.owner.private(app, j['task']) for j in pack['jobs']))

    def handle(self, request, window, stopped, pack=None):
        """pack: the very list that a button belongs to. Without it, that of the project in front."""
        with self.gate:
            try:
                return self.act(request, window, stopped, pack)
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

    def act(self, request, window, stopped, pack=None):
        owner, action = self.owner, request.action
        generation = self.generation
        choices = [p for p in self.lists if p is pack] if pack else self.context(window)
        if action in ('recap', 'answer') and not window:
            raise pc.Trouble('Open this project in your editor first.')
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
        if action == 'recap':
            return self.report(pack, 'status')
        if action == 'answer':
            n, body = request.number, request.tasks[0]
            if not 1 <= n <= len(jobs) or jobs[n - 1]['state'] != 'question':
                return 'I can’t verify an open question for that job. Nothing was sent.'
            job = jobs[n - 1]
            row = self.current(pack, n, job)
            if (not row or not job.get('receipt') or row['title'] != agentdesk.job_name(n, job)[:60]
                    or row['state'] != DONE or not row.get('updated') or owner.pending_input(row)
                    or row.get('_activity_unknown') or agentdesk.restricted(body) or RISK.search(body)):
                return 'Please check that agent in its own app. Nothing was sent.'
            receipt = job['receipt']

            def verify_job():
                if (owner.connected_project(window, gone)[0] != root or job['state'] != 'question'
                        or job['receipt'] != receipt):
                    raise pc.Trouble('The project or question changed. Nothing was sent.')
                git.check(pack, n, job)

            return owner.team_send(row, body, gone, working=False, verify_job=verify_job)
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
        if not reason and extra:
            if action == 'add':
                return f"{agentdesk.job_name(len(jobs), jobs[-1])}: {jobs[-1]['state']}."
            if len(extra) > 1 and all(j['state'] == 'working' for j in extra):
                return f'{len(extra)} agents are working.'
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
                step = dict(app=app, title=agentdesk.job_name(n, j)[:60], text=j['task'] + '\n' + RULE, folder=str(path))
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
                return f'{agentdesk.job_name(n, j)} stays on the list: {reason}; further starts are paused.'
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

    def replying(self, conv):
        """Remember exactly which queue turn the board, voice or phone is answering."""
        for pack in self.lists:
            if conv['app'] == pack['app']:
                for n, job in enumerate(pack['jobs'], 1):
                    # The board can see the question before our first poll.
                    if (job.get('id') == conv['id'] and job.get('receipt')
                            and (job['state'] in ('question', 'waiting') or
                                 conv['state'] == NEEDS_YOU and job['state'] in ('working', 'checking'))
                            and Path(conv.get('extra') or '') == git.tree(pack, n) and not self.hidden(pack)):
                        return pack, job, job['receipt']

    def answered(self, target, receipt, seen):
        pack, job, previous = target
        with self.gate:
            if (pack in self.lists and job['state'] in ('question', 'waiting', 'working', 'checking')
                    and job['receipt'] == previous and not self.hidden(pack)):
                self.accepted(job, dict(id=job['id'], receipt=receipt), seen)
                self.save(pack)
                return True
        return False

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
            live = result is None and not failed
            if live:
                if job['state'] == 'checking':
                    job['state'] = 'working'
                    self.save(pack)
                self.observe(pack, n, job)
            else:
                self.finish(pack, n, job, mine['conv'].get('status'), result, failed)
                if job['state'] not in READY:
                    return
            key = pack['key']
            now = time.monotonic()
            if (self.owner.off.is_set() or self.hidden(pack) or not self.owner._unlocked_for_reply()
                    or live and now - self.checked.get((key, n), -1e9) < 30):
                return
            self.checked[key, n] = now
            files = self.files.setdefault(key, {})
            generation = self.generation

        # A worktree read can take seconds. Do not hold up another receipt, question or stop.
        try:
            touched = git.touched(pack, n, job)
        except (OSError, pc.Trouble):
            touched = None
        with self.gate:
            # Forget, Stop, a full overlap refresh or a later observation supersedes this read.
            if (generation != self.generation or self.files.get(key) is not files or self.checked.get((key, n)) != now
                    or mine['gone'].is_set() or self.owner.off.is_set() or self.hidden(pack) or not self.owner._unlocked_for_reply()):
                return
            if touched is None:
                self.tell(pack, f'I could not check agent {n} for shared files.')
                return
            files[n] = touched
            warning = self.collision(files)
            if warning and warning != self.warned.get(key):
                self.tell(pack, warning)
                self.warned[key] = warning

    def finish(self, pack, n, job, status, result, failed):
        if failed and status not in ('failed', 'interrupted'):
            # A broken transport is not evidence of an empty slot.
            if self.hidden(pack) or not self.owner._unlocked_for_reply():
                job['state'] = 'unknown'
                self.save(pack)
                return
            live = self.current(pack, n, job)
            if not live or live['state'] in (WORKING, NEEDS_YOU) or live.get('_activity_unknown'):
                job['state'] = 'unknown'
                self.armed.pop(pack['key'], None)
                self.save(pack)
                self.tell(pack, f'I lost track of agent {n}; starts are paused.')
                return
        waiting = job['state'] == 'waiting'
        if status == 'interrupted' or job['state'] == 'stopping' and status != 'completed':
            job['state'] = 'stopped'
        elif failed or status == 'failed':
            job['state'] = 'failed'
        else:
            job['state'] = 'question' if result.rstrip().endswith('?') else 'done'
        self.save(pack)
        label = agentdesk.job_name(n, job)
        if job['state'] == 'failed':
            self.tell(pack, f'{label}: the agent failed.')
        elif job['state'] == 'question' and not waiting and not self.hidden(pack) and self.owner._unlocked_for_reply():
            row = self.current(pack, n, job)
            question = self.owner.asks(row) if row else ''
            self.tell(pack, f"{label}: {question or 'needs an answer.'}")
        if note := self.fill(pack):
            self.tell(pack, note)

    def tell(self, pack, text):
        pc.news(self.owner.host, text, still=lambda: getattr(self.owner.host, 'live', True)
                and not self.owner.off.is_set() and pack in self.lists and not self.hidden(pack) and self.owner._unlocked_for_reply())

    def current(self, pack, n, job, group=None):
        if group is None:
            group = self.owner.look(only=[pack['app']], exhaustive=True)[0]
        rows = [r for r in group['rows'] if r['id'] == job.get('id')]
        if (group['ok'] and not group.get('partial') and len(rows) == 1 and not self.owner.veiled(rows[0])
                and Path(rows[0].get('extra') or '') == git.tree(pack, n)):
            return rows[0]

    def observe(self, pack, n, job, group=None):
        if job['state'] not in ('checking', 'working', 'waiting', 'question'):
            return ''
        row = self.current(pack, n, job, group)
        if not row:
            return ''
        label = agentdesk.job_name(n, job)
        if job['state'] == 'question':
            if row['state'] == WORKING:
                return f'{label}: working in the app.'
            question = self.owner.asks(row)
            return f'{label}: {question}' if question.endswith('?') or row.get('_request') else ''
        if row['state'] == NEEDS_YOU:
            note = f"{label}: {self.owner.asks(row) or 'needs you.'}"
            if job['state'] != 'waiting':
                job['state'] = 'waiting'
                self.save(pack)
                key = row['app'], row['id']
                self.owner.nudge.knows(key, shown=True)
                self.owner.missing.discard(key)
                self.owner.push('needs', row)
                if group is None:  # A foreground report is already the announcement.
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
        if action == 'status' and len(pack['jobs']) > 1 and all(j['state'] == 'done' for j in pack['jobs']):
            return f"All {len(pack['jobs'])} agents reported back; I haven’t tested the combined changes."
        notes = []
        group = None
        if refresh and any(job['state'] in ('checking', 'working', 'waiting', 'question') for job in pack['jobs']):
            group = self.owner.look(only=[pack['app']], exhaustive=True)[0]
        for n, job in enumerate(pack['jobs'], 1):
            question = self.observe(pack, n, job, group) if group else ''
            if action == 'waiting' and job['state'] not in ('waiting', 'question'):
                continue
            state = PROGRESS.get(job['state'], job['state'])
            notes.append(question or f"{agentdesk.job_name(n, job)}: {state}.")
        if pack['key'] not in self.armed and action == 'status' and any(j['state'] in ('queued', 'limited') for j in pack['jobs']):
            notes.append('Starts paused; say next one to resume.')
        return ' '.join(notes) or 'No agent on this list is waiting for you.'
