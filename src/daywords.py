"""Examples for the quick paths used during an ordinary work day.

Only closed choices belong here. Free text, recipients and destinations stay
with their own parsers. A match is a proposal, never a permission or a result.
"""
import re
from itertools import chain

import deskwork
import morechoices
import quickchoices
import workwords
from wordsense import Meaning, match, phrase


APP = dict(show=r"launch|open|show|start|boot|fire up|load|restore|unhide|unminimi[sz]e|activate|focus|display|"
                r"switch(?: back| over| focus)? to|go(?: back| over)? to|jump to|take me to|pull|bring|pop|raise|reopen|surface|turn on|"
                r"come (?:up )?(?:front|forward)|reveal|let me see|wake up|summon|give me|get me|expose|"
                r"^foreground|(?:come )?to (?:the )?(?:front|top|foreground|forefront)|up front|back on screen|select|switch over to",
           move=r"get|put|make|move|i (?:need|want)|i'd like|i want to see",
           front=r"front|foreground|forward|focus|active|visible|view|(?:come )?up|back|onscreen|on (?:my |the )?screen|running|opened|top|showing|appear",
           omit=r"(?:is|was|it's|it got) (?:minimi[sz]ed|hidden|buried)(?: somewhere| behind everything| behind (?:my )?(?:other )?windows|"
                r" in (?:the )?(?:system )?tray)?(?: and i can't find it)?|(?:minimi[sz]ed|hidden|buried)(?= (?:obs|notepad|chrome|vs|main|window)\b)|"
                r"(?:from|out of) (?:the )?(?:(?:system )?tray|background)|(?:can|could|will|would) you|(?:and )?make it visible|"
                r"(?<=front of )everything(?: else)?|and(?= (?:bring|show|restore|focus|display) it\b)|"
                r"and make it (?:the )?(?:active|foreground|front)(?: window)?|and running|let's(?= get)|"
                r"on (?:my|this|the) (?:computer|pc|desktop)|i was using(?: earlier)?|"
                r"and put it (?:in front|on (?:the )?screen)|i left it running(?: earlier)?|"
                r"so (?:that )?i can (?:start (?:recording|the stream)|record|stream)$|"
                r"^where did(?= .+ go )|^where's(?= .+ (?:bring|show|restore))|go(?= (?:bring|show|restore))|"
                r"find(?= .+ and open it)|and(?= open it)|i mean(?= obs)|no wait(?= obs)",
           ignore="the my a app application program software main window desktop on screen in into to onto out again here for me please now it over just of yourself",
           reject=r"^(?:is|was|do|did|are|how|when|why|what)\b|^(?!(?:i|let's|get|make|keep|put) ).+ open$|"
                  r"\b(?:to|into|in) (?:the )?(?:system )?tray\b(?! .*\b(?:restore|show|bring)\b)")


def application(name, also):
    return Meaning(name, f'launch {name}', f'bring {name} forward', f'make {name} active', f'I need {name} open',
                   app=also, **APP)


OBS = application('obs', r"(?:(?:stream(?:ing)?|broadcast(?:ing)?|(?:video )?recording) (?:app|software) (?:called )?)?"
                         r"(?:obs|o b s|open broadcaster(?: software)?)(?: studio)?(?:'s)?")
APPS = (OBS, application('chrome', r'(?:google )?chrome'), application('notepad', r'(?:windows )?notepad'),
        application('vs code', r'vs ?code|visual studio code'))

# Add-ons still decide whether they have the right document, connected app,
# timer, etc. Only ask the named owner, never feed paraphrases to other parts.
OWNERS = {
    'agents': ('agents', 'what are my agents doing', dict(do='agent', act='status', aloud=True)),
    'scenes': ('obs', 'list my obs scenes', dict(do='obs', act='status', what='scenes')),
    'timer': ('habits', 'how long is left on the timer', dict(do='habit', act='timers', what='')),
    'desktop': ('system', 'minimize everything', dict(do='sys', act='desktop')),
    'drawing': ('draw', 'close the drawing', dict(do='draw', clear=True)),
    'bold': ('office', 'make the first row bold', dict(do='cells', look={'bold': True}, at='1:1', quiet=True)),
    'windows': ('windowing', 'what windows are open', dict(do='windowing', act='list', aloud=True, more=True)),
    'start': ('windowing', 'open the start menu', dict(do='windowing', act='start', to='open')),
    'jobs': ('jobs', 'what was i doing', dict(do='jobs', act='list', aloud=True)),
    'local diff': ('review', 'summarize my changes', dict(do='review', act='brief', jump=False)),
    'pull diff': ('hub', 'review this pr', dict(do='hub', act='review', more=True)),
    'godot run': ('engine', 'run the game', dict(do='engine', act='run')),
    'godot stop': ('engine', 'stop the game', dict(do='engine', act='stop')),
    'godot error': ('engine', 'explain the error', dict(do='engine', act='error')),
    'godot scene': ('engine', 'run the current scene', dict(do='engine', act='run', current=True)),
    'godot save': ('engine', 'save the scene', dict(do='engine', act='save')),
}
SHORTCUTS = {
    'palette': ('open the command palette', 'ctrl+shift+p'),
    'search': ('search in all files', 'ctrl+shift+f'),
    'definition': ('go to definition', 'f12'),
    'references': ('find all references', 'shift+f12'),
    'problem': ('go to the next problem', 'f8'),
}
COMMON = 'the my this that me for now right please a of to on in'
LIST = workwords.LIST + '|' + workwords.WHAT
ALL = COMMON + " an all any every each your currently current still are have has do i is out available up off about active list"
BROWSER = COMMON + " web browser tab page webpage article site view screen current window here content website"
SCROLL = BROWSER + " bit little touch tad further more slightly just small amount short distance tiny few some notch"
OTHER = (
    Meaning('agents', 'how are my coding agents doing', 'show me my agents status', 'what are my agents working on',
            'show me the status of the running agents',
            'are my coding agents running', 'current agent status', 'show agent progress', 'how are things going with my coding agents',
            status=r"status|progress|activity|updates?|rundown|summary|overview|report|state|status report",
            check=LIST + r"|are|how|report on|see|do", who=r'coding agents?|ai agents?|code agents?|agents?',
            doing=r'doing|up to|working on|busy with|running|working|busy|active|getting on|progressing|going|finished|done|happening',
            omit=r'and report on|and give me|i(?: have|\'ve) started|i manage',
            ignore=ALL + ' quick overall today at moment along together development programming coding latest things with brief across their they point briefly as stand everything and yet'),
    Meaning('scenes', 'list my OBS scenes', 'which OBS scenes are available',
            list=LIST + r'|go through|open up', scenes=r'scenes|scene names|scene list|(?<=every )scene', obs=r'obs|o b s|open broadcaster software',
            omit=r'(?:a )?rundown of|quick question',
            ignore=ALL + " studio names setup can pick choose from got configured set use i've there options that listed loaded exist does you see"),
    Meaning('timer', 'how much time is left on my timer', 'tell me the remaining timer time', 'when does my timer go off',
            'remaining time on my timer', 'how long until the timer ends', 'how much is left on the countdown',
            ask=r'how (?:long|much(?: time)?|many (?:minutes|seconds))|when|remind|any idea|' + LIST,
            left=r'left|remaining|until|before|to go|remain(?:s|ing)?|showing|go off|rings?|finish(?:es)?|ends?|expire[sd]?|runs? out|longer',
            timer=r"(?:timer|countdown)(?:'s)?", ignore=ALL + " time long much minutes seconds longer running does started got it at there i'm going run set until far along"),
    Meaning('desktop', 'minimize all windows', 'minimize everything', 'show me the desktop',
            'minimize everything to show the desktop', 'show my desktop by minimizing windows',
            hide=r'minimi[sz](?:e|ing)|hide|hiding|tuck away|put away|collapse|clear away|go away|(?:put|shrink|push)(?= .+ taskbar)',
            show=r'show|reveal|bring|go to|take me to|let me see|make|see|display|i need|i want|reach|get',
            all=r'all|everything|every', omit=workwords.FRONT + r'|at once|on (?:the |my )?(?:pc|computer|screen)|(?:on|to|into) (?:the )?taskbar',
            ignore=COMMON + " once windows window applications application programs apps app open running down away so can by and visible currently i active after that's up current are showing",
            reject=r'^(?!.*\b(?:windows?|applications?|programs?|apps?|everything|desktop)\b)'),
    Meaning('windows', 'list all open windows', 'what windows are open', 'which applications are running',
            ask=LIST + r'|run through|go through', window=r'windows?|applications?|apps?|programs?|(?:my|this|the) (?:pc|computer|machine)',
            opened=r'open|opened|running|active|up|on screen',
            ignore=ALL + " pc computer system my desktop moment that's that there being showing visible see at know names titles inventory machine off",
            reject=r'^(?:open|launch|start|switch|close)\b'),
    Meaning('start', 'open the Windows Start menu', 'I need the Start menu open', 'press the Windows start button',
            menu=r'start(?: button)?(?: menu| screen| panel)?', open=workwords.OPEN + r'|hit|press|click',
            omit=r'from (?:the )?taskbar|so i can (?:look at|get to|see) my apps|(?:can|could) you (?:do that|open it)',
            ignore=COMMON + ' windows computer pc desktop up screen window it', reject=r'^(?:start|i need start|i want start)$'),
    Meaning('jobs', 'list my open jobs', 'what jobs are in progress', 'which tasks are you running',
            'which jobs are you handling', 'what is on your job list', 'what are you working on',
            ask=LIST + r'|go over|go through|read out|remind|recite|are there', task=r'jobs|tasks|requests|job list|task list|(?<=every )job|(?<=every )task',
            active=r'running|progress|in progress|handling|working|working on|open|ongoing|pending|active|underway|going on|unfinished|doing|juggling|processed|worked on|going',
            ignore=ALL + " you your you're you've been tracking moment at taking care those which what given assigned managing got being side end from names aloud background them today everything",
            reject=r'^(?!.*\b(?:jobs?|tasks?|requests?|in progress|you working on|being worked on|you doing)\b)'
                   r'|^(?=.*\btasks?\b)(?!.*\b(?:you|your|jobs?|in progress|running|processing|working|handling|active|background)\b)'),
    Meaning('drawing', 'clear the drawing', 'close your diagram', 'turn the drawing overlay off',
            remove=r'clear|close|dismiss(?:ed)?|put away|take down|hide|exit|end|turn off|turn|switch off|shut off|remove|get rid of|put|take|stop|gone',
            art=r'drawings?|diagram|sketch|annotation overlay|on screen annotations|drawn', omit=workwords.FRONT + r'|desktop(?= drawing)|(?<=overlay )window',
            ignore=COMMON + " your screen from overlay layer tool mode display off away out way showing assistant's i want",
            reject=r'^(?:put|take|turn)\b(?!.*\b(?:away|down|off)\b)'),
    Meaning('bold', 'make the first row bold', 'bold row one', row=r'(?:first|1st|top|topmost) (?:row|line)|row (?:one|1)',
            bold=r'bold|boldface|bolded', omit=workwords.FRONT + r"|so it stands out|stand out by making it|so it's|that's the only change|" + workwords.WANT,
            ignore=COMMON + ' make set put font type text sheet spreadsheet apply use turn as formatting format workbook worksheet table excel cells headers headings into entire all across style here file open current column change weight give'),
    Meaning('undo', 'undo your last action', 'reverse what you just did',
            verb=r'undo|reverse|revert|roll back|take back', last=r'last|most recent|previous',
            step=r'change|action|step|edit|thing', omit=r'(?:that )?you (?:just )?made', ignore='the your that just please'),
    Meaning('pause', 'pause the video', 'put playback on pause',
            pause=r'pause|temporarily pause', target=r'video|song|playback|music|track|movie', ignore=COMMON + ' current playing'),
    Meaning('quieter', 'lower the volume', 'turn down the audio', 'make the sound quieter',
            lower=r'lower|reduce|decrease|soften|drop|turn down|dial down|quiet|quieter', sound=r'sound|volume|audio',
            ignore=COMMON + ' make slightly touch bit little notch tad'),
    Meaning('mute', 'mute my computer', 'silence system audio', mute=r'mute|silence', pc=r'computer|pc|system|laptop|windows',
            ignore=COMMON + ' sound audio volume master output'),
    Meaning('unmute', 'unmute my computer', 'restore the audio on my computer', unmute=r'unmute|un mute|restore (?:the )?(?:sound|audio) on',
            pc=r'computer|pc|system|laptop|windows', ignore=COMMON + ' sound audio volume master output'),
)


BROWSING = (
    Meaning('back', 'return to the previous page', 'go back one page', 'back one page', 'hit the back button',
            go=workwords.GO + r'|return|hit|click|tap|press|do|use|revisit|make|invoke',
            previous=r'previous|last|prior|earlier|back|backwards?|backtrack|before|i was just on',
            omit=r'i (?:was|just|last) (?:on|visited|opened|viewing)|i had open|where i was',
            ignore=BROWSER + ' up one once by button navigation step history previously visited viewed only function out action',
            reject=r'^(?:back up|backup)\b(?!.*\bone page\b)|^(?:back|last|previous|prior|earlier|before)$|\b(?:previous|last|prior|earlier) (?:tab|window|site|article)\b|^(?=.*\bstep\b)(?!.*\b(?:history|page|browser)\b)'),
    *(Meaning(key, f'scroll {key} the page', f'{key} a little', move=r'scroll|nudge|move|page(?= (?:up|down))|slide|shift|go|take|roll|pan|bump|' + verb,
              direction=key + r'(?:wards?)?|' + comparative, ignore=SCROLL + ' way by only it hair modestly',
              reject=r'^(?!(?:.*\b(?:scroll|page|webpage|view|browser|little|bit|slightly|touch|nudge|notch)\b))')
      for key, comparative, verb in (('down', 'lower', 'drop'), ('up', 'higher', 'raise'))),
)
GLOBAL = APPS + OTHER + quickchoices.GENERAL
CONTEXT = {'browser': GLOBAL + BROWSING + quickchoices.WEB + (workwords.PULL,) + workwords.TABLE,
           'code.exe': GLOBAL + workwords.EDITOR + (workwords.LOCAL,),
           'studio': GLOBAL + workwords.STUDIO, 'godot': GLOBAL + workwords.GODOT,
           **dict.fromkeys(deskwork.OFFICE, GLOBAL + workwords.TABLE)}
APP_NAMES = frozenset(part.key for part in APPS)
TABLE_KEYS = frozenset(part.key for part in workwords.TABLE)
DANGER = re.compile(r"\b(?:send|delete|pay|publish|discard changes|upload|deploy|purchase|buy|post it|without saving)\b")


STATUS = re.compile(r"^(?:(?:can|could|will|would) you |please )*(?:tell me|check|see|find out|verify|confirm|look(?: up| and see)?|let me know|i want to know) (?:if|whether) ", re.I)
CHECKS = frozenset(('chores', 'webstate', 'playtest', 'renew', 'workers', 'programs', 'redpen', 'weather'))
BEFORE_PAYMENT = re.compile(r'(?:^before i (?:pay|buy|check out) | before i (?:hit pay|pay|buy|check out|go through payment|submit payment|complete the purchase)$)')
OPPOSITES = re.compile(r'\b(?:on or off|off or on|enabled or disabled|disabled or enabled|up or down|down or up|online or offline|offline or online)\b')
SELF_QUESTION = re.compile(r'\b(?:do|did|have) i\b', re.I)


def classify(app, goal):
    """One competition, not a sequence of first-match wins."""
    candidate = proposal(app, goal)
    return candidate.key if isinstance(candidate, morechoices.Literal) else candidate


def proposal(app, goal):
    import reflex
    app = app.casefold()
    if app in reflex.BROWSERS:
        app = 'browser'
    elif app.startswith('godot'):
        app = 'godot'
    elif app in ('robloxstudio.exe', 'robloxstudiobeta.exe'):
        app = 'studio'
    speech = reflex.smooth(goal)
    if reflex.withdrawn(goal):
        return None
    status = STATUS.match(speech)
    said = phrase('check ' + speech[status.end():] if status else speech)
    # A question may contain two states of one object, never two actions.
    # Keep these relaxations local to read-only replies.
    allowed = CHECKS if status else None
    if ' or ' in said and OPPOSITES.search(said):
        said = OPPOSITES.sub('status', said)
        allowed = ('chores', 'webstate')
    if not said and SELF_QUESTION.search(speech):
        said = phrase(SELF_QUESTION.sub('i', speech))
        allowed = ('notices', 'teamchat', 'memory', 'tabkeeper')
    if allowed:
        if not said or ' or ' in said or DANGER.search(said):
            return None
        result = match(said, chain(CONTEXT.get(app, GLOBAL), morechoices.candidates(said, app == 'browser')))
        return result if result in allowed else None
    if app == 'browser' and BEFORE_PAYMENT.search(said):
        # The speaker is holding off, not asking us to place an order.
        check = BEFORE_PAYMENT.sub('', said)
        return 'checkout' if match(check, quickchoices.WEB) == 'checkout' else None
    if ' or ' in said or DANGER.search(said):
        return None
    primary = deskwork.intent(app, goal)
    slot = morechoices.literal(said, goal, app == 'browser')
    if slot and primary is not None:
        return None
    return match(said, chain(CONTEXT.get(app, GLOBAL), morechoices.candidates(said, app == 'browser')), initial=slot or primary)


class Pick(dict):
    """Private result of Host.quick, not a step the planner can supply.
    Listening probes must wait for the whole request, even for 'save ...'."""
    def __init__(self, *, desk=None, hit=None, back=None):
        super().__init__(do='deskwork' if desk else 'undo' if back else hit.kind, more=True)
        self.desk, self.hit, self.back = desk, hit, back


def whole(window, goal):
    """Some single requests contain 'and' or two sentences. Check before splitting."""
    return classify(getattr(window, 'app', '') or '', goal)


def pointed(host, text, window):
    """Interpret only the verb around a live reference; ThatOne owns every target."""
    import pointing
    shown = pointing.current(host)
    if not shown or shown.kind not in ('jobs', 'windows') or shown.asking:
        return
    said = phrase(text)
    if (not said or DANGER.search(said) or pointing.UNSAFE.search(said)
            or '?' in text and not re.search(r'\b(?:can|could|would|will) you\b', text, re.I)):
        return
    if shown.kind == 'windows':
        if m := re.fullmatch(r'(?:put|move|pull|bring|get|make) (.+) (?:up front|(?:to |in )?(?:the )?(?:front|foreground|focus)|active)', said):
            return pointing.quick(host, 'switch to ' + m[1], window)
        return
    if m := re.fullmatch(r'(?:get|keep) (.+) (?:going|moving|running)(?: again)?|pick (.+) back up|pick up where (.+) left off', said):
        target = next(x for x in m.groups() if x)
    elif (verb := pointing.VERB.match(said)) and verb.lastgroup == 'go':
        target = said[verb.end():]
    else:
        return
    target = re.sub(r'^(?:whatever was|(?:the )?(?:job|item|task) numbered) | (?:that was listed|starting now|the one you read|again)$', '', target)
    target = re.sub(r' (?:in|from|on) (?:that|this|the|your) (?:(?:paused|unfinished) )?(?:jobs|tasks|list|job list|task list)(?: you (?:just )?(?:read|listed)(?: out| aloud)?)?$', '', target)
    target = re.sub(r'(?<=of those) paused (?:jobs|tasks)$|\bpaused (?=(?:job|task|item)\b)', '', target)
    if target and target != said:
        return pointing.quick(host, 'resume ' + target, window, jobs_only=True)


def quick(host, text, window):
    import door
    import reflex
    me = getattr(getattr(host, 's', None), 'terppilot', None)
    if (not me or getattr(host, 'by_phone', False) or getattr(host.s, 'pending', None) is not None or getattr(me, 'goal', None) != text
            or any(getattr(me, key, False) for key in ('guest', 'shy', 'open', 'session_scope'))
            or getattr(getattr(host, 'teach', None), 'armed', None)):
        return None
    key = proposal(getattr(window, 'app', '') or '', text)
    if not key:
        return pointed(host, text, window)
    if isinstance(key, morechoices.Literal):
        if key.key not in host.addons:
            return None
        step = door.ask(host, key.key, 'quick', key.example, window)
        return step if step == key.step else None
    if key in APP_NAMES:
        if host.desktop and host.desktop.has(key):
            return Pick(hit=reflex.Reflex('app', key, key))
        return None
    if key in OWNERS:
        owner, example, expected = OWNERS[key]
        if owner not in host.addons:
            return None
        step = door.ask(host, owner, 'quick', example, window)
        return step if step == expected else None
    if item := quickchoices.BY_OWNER.get(key) or morechoices.BY_OWNER.get(key):
        if key not in host.addons:
            return None
        if key == 'teamchat' and 'slack' in text.casefold():
            import page
            import teamchat
            if not hasattr(window, 'tap') or teamchat.app_of(page.address(window.at['window_id']) or '') != 'slack':
                return None
        step = door.ask(host, key, 'quick', item.example, window)
        if key == 'quiz':
            # The owner can still be listening for a topic after "quiz me".
            return step if step in (item.step, dict(do='quiz', more=False)) else None
        if key == 'before':
            return step if isinstance(step, reflex.Reflex) and step.kind == 'go' else None
        if key == 'gamefeed' and step and step.get('game'):
            return step if step == dict(item.step, game=step['game']) else None
        if key == 'retouch' and getattr(window, 'hasty', False):
            return step if step == dict(item.step, more=True) else None
        if key == 'unhurried':
            # The next delay depends on the currently selected preference.
            return step if step and step.get('do') == 'patience' and step.get('to') in ('longer', 'longest') else None
        return step if step == item.step else None
    if key in SHORTCUTS:
        example, keys = SHORTCUTS[key]
        step = door.ask(host, 'appbook', 'quick', example, window)
        return step if step and step.get('do') == 'appbook' and step.get('keys') == keys else None
    if key in TABLE_KEYS:
        owner, do = ('gdocs', 'gsheet') if hasattr(window, 'tap') else ('office', 'cells')
        step = door.ask(host, owner, 'quick', phrase(text), window)
        return step if step and step.get('do') == do and step.get('table') == key else None
    if key in workwords.STUDIO_KEYS:
        step = door.ask(host, 'roblox', 'quick', text, window)
        return step if step and step.get('do') == 'roblox' and step.get('act') == workwords.STUDIO_KEYS[key] else None
    if isinstance(key, (int, tuple)) or key in ('example', 'office save', 'office close', 'folder', 'save', 'terminal'):
        if action := deskwork.bind(me, window, key, text):
            return Pick(desk=action)
        return None
    if key == 'undo':
        return Pick(back=dict(do='undo'))
    if key in ('up', 'down', 'back'):
        if not hasattr(window, 'tap') or not getattr(window, 'tabs', None):
            return None
        kind = 'page' if key == 'back' else 'scroll'
        return Pick(hit=reflex.Reflex(kind, key, key if key == 'back' else f'scrolled {key}'))
    if key not in ('mute', 'unmute', 'pause', 'quieter'):
        return None
    value = dict(act=key, of='pc') if key in ('mute', 'unmute') or reflex.ALL_SOUND.search(phrase(text)) else key
    return Pick(hit=reflex.Reflex('pc', value, key))
