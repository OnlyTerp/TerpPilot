"""Examples for the quick paths used during an ordinary work day.

Only closed choices belong here. Free text, recipients and destinations stay
with their own parsers. A match is a proposal, never a permission or a result.
"""
import deskwork
from wordsense import Meaning, match, phrase


APP = dict(show=r"launch|open|show|start|boot|fire up|load|restore|unhide|unminimi[sz]e|activate|focus|display|"
                r"switch(?: back| over| focus)? to|go(?: back| over)? to|jump to|take me to|pull|bring|pop|raise|reopen|surface|turn on|"
                r"come (?:up )?(?:front|forward)|reveal|let me see|wake up|summon|give me|get me|expose|"
                r"^foreground|(?:come )?to (?:the )?(?:front|top|foreground|forefront)|up front|back on screen",
           move=r"get|put|make|move|i (?:need|want)|i'd like",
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
}
COMMON = 'the my this that me for now right please a of to on in'
OTHER = (
    Meaning('agents', 'how are my coding agents doing', 'show me my agents status', 'what are my agents working on',
            status=r"status|progress|activity|update|rundown|summary|overview|report",
            check=r"show|tell|check|give|report on|read out|get|what's|what is|whats|how's",
            who=r'coding agents?|ai agents?|agents', doing=r'doing|up to|working on|busy with', ignore=COMMON + ' all currently'),
    Meaning('scenes', 'list my OBS scenes', 'which OBS scenes are available',
            list=r'list|show|read|name|give|tell|read out|display', which=r'what|which',
            ignore=COMMON + ' studio all currently out names'),
    Meaning('timer', 'how much time is left on my timer', 'tell me the remaining timer time', 'when does my timer go off',
            how=r'how long|how much time|how much longer|how many minutes', left=r'left|remaining|until it rings|to go|remain',
            check=r'show|tell|check|read|give', timer=r'timer|countdown', end=r'go off|ring|finish|end|expire',
            ignore=COMMON + ' is still current running'),
    Meaning('desktop', 'minimize all windows', 'minimize everything', 'show me the desktop',
            hide=r'minimi[sz]e|hide|tuck away|put away', show=r'show|reveal|bring up|go to|take me to|let me see',
            all=r'all windows|all (?:of )?(?:the |my )?(?:open )?(?:windows|apps)|everything|every (?:open )?window',
            ignore=COMMON),
    Meaning('drawing', 'clear the drawing', 'close your diagram', remove=r'clear|close|dismiss|put away|take down',
            art=r'drawing|diagram|sketch|annotation overlay', ignore=COMMON + ' your screen from overlay'),
    Meaning('bold', 'make the first row bold', 'bold row one', row=r'(?:first|1st|top) row|row (?:one|1)',
            bold=r'bold|boldface', ignore=COMMON + ' make set put font type text sheet spreadsheet apply use'),
    Meaning('undo', 'undo your last action', 'reverse what you just did',
            verb=r'undo|reverse|revert|roll back|take back', last=r'last|most recent|previous',
            step=r'change|action|step|edit|thing', omit=r'(?:that )?you (?:just )?made', ignore='the your that just please'),
    Meaning('back', 'return to the previous page', 'go back one page',
            go=r'go|take me|navigate|return|jump|move|bring me', previous=r'previous|last|prior',
            ignore=COMMON + ' browser web'),
    Meaning('down', 'scroll down the page', move=r'scroll|nudge|page(?= down)', direction=r'down|downwards?',
            ignore=COMMON + ' bit little touch tad further more page webpage slightly'),
    Meaning('up', 'scroll up the page', move=r'scroll|nudge|page(?= up)', direction=r'up|upwards?',
            ignore=COMMON + ' bit little touch tad further more page webpage slightly'),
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


class Pick(dict):
    """Private result of Host.quick, not a step the planner can supply.
    Listening probes must wait for the whole request, even for 'save ...'."""
    def __init__(self, *, desk=None, hit=None, back=None):
        super().__init__(do='deskwork' if desk else 'undo' if back else hit.kind, more=True)
        self.desk, self.hit, self.back = desk, hit, back


def whole(window, goal):
    """Some single requests contain 'and' or two sentences. Check before splitting."""
    import reflex
    app = (getattr(window, 'app', '') or '').casefold()
    if app in reflex.BROWSERS:
        app = 'browser'
    return deskwork.intent(app, goal) or match(phrase(goal), APPS)


def quick(host, text, window):
    import door
    import reflex
    me = getattr(getattr(host, 's', None), 'terppilot', None)
    if (not me or getattr(host.s, 'pending', None) is not None or getattr(me, 'goal', None) != text
            or any(getattr(me, key, False) for key in ('guest', 'shy', 'open', 'session_scope'))
            or getattr(getattr(host, 'teach', None), 'armed', None)):
        return None
    if window and (action := deskwork.match(me, window, text)):
        return Pick(desk=action)
    said = phrase(text)
    if not said:
        return None
    if app := match(said, APPS):
        if host.desktop and host.desktop.has(app):
            return Pick(hit=reflex.Reflex('app', app, app))
        return None
    key = match(said, OTHER)
    if not key:
        return None
    if key in OWNERS:
        owner, example, expected = OWNERS[key]
        if owner not in host.addons:
            return None
        step = door.ask(host, owner, 'quick', example, window)
        return step if step == expected else None
    if key == 'undo':
        return Pick(back=dict(do='undo'))
    if key in ('up', 'down', 'back'):
        if not hasattr(window, 'tap') or not getattr(window, 'tabs', None):
            return None
        kind = 'page' if key == 'back' else 'scroll'
        return Pick(hit=reflex.Reflex(kind, key, key if key == 'back' else f'scrolled {key}'))
    value = dict(act=key, of='pc') if key in ('mute', 'unmute') or reflex.ALL_SOUND.search(said) else key
    return Pick(hit=reflex.Reflex('pc', value, key))
