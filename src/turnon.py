"""Discovery without importing, running or asking an off add-on anything.

The catalogue can suggest a question, never grant a permission or propose a step.
Only the local session asks it. The original request then takes the ordinary path.
"""
import datetime
import functools
import json
import os
import re
import threading
import time
import tomllib
from pathlib import Path

import choices
import door
import extras
import gaming
import native
import parts
import pc
import privacy
import reflex
import tongue
import veil
from fresh import owner

DAY = 86400
# These are built into the host, not confined by the add-on loader. They
# normally run already. Do not offer a narrower grant than the built-in has.
BUILTIN = dict(roblox='windows files programs', engine='windows files programs speak',
               office='windows files programs', gdocs='windows programs network', chores='windows files programs')
LABEL = dict(hub='GitHub', git='Git', editor='Editor', blender='Blender', roblox='Roblox Studio',
             engine='Godot', office='Office', gdocs='Google Sheets', chores='Explorer', obsidian='Obsidian')
PROGRAM = {'robloxstudiobeta.exe': 'roblox', 'robloxstudio.exe': 'roblox', 'blender.exe': 'blender',
           'excel.exe': 'office', 'explorer.exe': 'chores', 'obsidian.exe': 'obsidian',
           **dict.fromkeys(('code.exe', 'code - insiders.exe', 'cursor.exe', 'windsurf.exe', 'vscodium.exe',
                            'codium.exe', 'antigravity ide.exe', 'windsurf - next.exe', 'devenv.exe'), 'editor'),
           **{name + bits + '.exe': 'editor' for bits in ('', '64') for name in
              ('idea', 'pycharm', 'webstorm', 'phpstorm', 'clion', 'goland', 'rustrover',
               'datagrip', 'rubymine', 'dataspell', 'studio')}}
FIRST = {'editor', 'blender', 'roblox', 'engine'}
TWINS = dict(home='house', house='home', phone='phonenote', phonenote='phone')         # two for one job: whoever has one on is not asked for the other
GROUPS = ('blender', 'editor', 'roblox', 'engine', 'office', 'chores', 'hub', 'git')


def program(exe, url='', title=''):
    exe = (exe or '').casefold()
    if exe.startswith('godot') and exe.endswith('.exe'):
        return 'engine'
    if exe == 'soffice.bin' and 'calc' in title.casefold():
        return 'office'
    if url.startswith('https://docs.google.com/spreadsheets/'):
        return 'gdocs'
    if url.startswith('https://github.com/'):
        return 'hub'
    return PROGRAM.get(exe, '')


def place(window):
    return program(getattr(window, 'app', ''), getattr(window, 'url', '') or '', getattr(window, 'title', '') or '')


@functools.cache
def languages():
    return tomllib.loads(Path(__file__).with_name('addon_words.toml').read_text('utf-8'))


@functools.cache
def phrases(code):
    data = languages()[code]
    return {name: data[name].split('|') for name in ('rights', 'lines', 'examples', 'also')}


def clean(text):
    return ' '.join(text.casefold().replace('’', "'").strip(' .?!。！？¿؟।').split())


@functools.cache
def translations(code):
    local, english = phrases(code), phrases('en')
    commands = {clean(his): clean(ours) for his, ours in zip(local['examples'], english['examples'], strict=True)}
    commands[clean(local['also'][0])] = clean(english['also'][0])
    start, end = clean(local['also'][1]).split('{port}')
    port = re.compile(re.escape(start) + r'(\d{1,5})' + re.escape(end))
    return commands, port


def command(text):
    """Only the exact examples we offered become commands; never translate an answer."""
    if tongue.code != 'en':
        commands, port = translations(tongue.code)
        said = clean(text)
        if m := port.fullmatch(said):
            return phrases('en')['also'][1].format(port=m[1])
        return commands.get(said, text)
    return text


def ideas(window):
    name = place(window)
    group = 'office' if name == 'gdocs' else name
    if group in GROUPS:
        i = GROUPS.index(group) * 3
        return LABEL[name], phrases(tongue.code)['examples'][i:i + 3]


# Whole requests only. A word in a search, a quotation or a message is not a reason to interrupt.
RULES = {
    'hub': (r"why (?:is|was|are|were) (?:my |the |this )?(?:build|ci|pipeline|checks) (?:red|failing|broken)"
            r"|why did (?:the |my )?(?:build|checks?|ci|workflow|deployment) fail(?: on .+)?"
            r"|(?:review|merge|approve|open|close|review changes in) (?:this |that |the |my )?(?:pr|pull request)(?: #?[\w -]+)?"
            r"|(?:make|create|open) a pull request(?: from this branch)?|(?:are there any |show (?:me )?(?:my )?)pull requests(?: waiting for me)?"
            r"|(?:write|draft|generate) (?:the )?release notes|(?:re-?run|retry) (?:the )?failed checks|(?:are|were) the checks green"
            r"|is (?:the |my )?(?:build|ci|pipeline) (?:red|green)|is my site up|what(?:'s| is) new on my repo"
            r"|read (?:me )?the review comments(?: on that pull request)?|open an issue on github called .+"),
    'git': (r"commit (?:everything|these changes|my changes|this|all (?:my )?changes)(?: and push(?: it)?| with (?:a good |the )?message(?: .+)?)?"
            r"|(?:push|stash|stage) (?:my |the |these )?(?:commits|changes)(?: to github)?|(?:what|which) (?:git )?branch am i on"
            r"|(?:discard|throw away) (?:my |the )?changes (?:in|to) [\w. -]+|(?:make|create) (?:a )?(?:new )?(?:git )?branch (?:called|named) [\w/-]+"
            r"|(?:show (?:me )?(?:the )?)?git (?:status|log|diff|push|pull|fetch|branch|stash)|(?:are there|do i have) (?:any )?uncommitted changes"
            r"|what (?:have i changed|did i change)(?: in this project)? since (?:my |the )?last commit|switch to (?:the )?branch [\w /.-]+"
            r"|am i (?:behind|ahead of|up to date with) (?:origin|the remote)(?: on this branch)?|who changed this file last|undo (?:the |my )?last commit"),
    'build': r"(?:run|rerun) (?:only )?(?:the |my |all )?(?:unit )?tests(?: that failed| for (?:the )?[\w.-]+)?|(?:build|lint) (?:my|this|the) project(?: and tell me when it's done)?|run the type checker(?: in .+)?",
    'trace': r'explain (?:this|the) (?:stack trace|traceback)|which line did my script crash on|read (?:me )?the error in the terminal|take me to the line in my code where it crashed|what went wrong when i ran (?:this|that|my) script',
    'ports': r"(?:what(?:'s| is) (?:running|listening)|which (?:app|program|process) is) on port (?:\d{1,5}|three thousand|eighty eighty)|(?:free|release) port \d{1,5}|which dev servers do i have running|open the local site in the browser",
    'review': r'walk me through (?:my|these|the) (?:code )?changes|review (?:this|my) branch(?: against [\w/.-]+)?|go through the last commit with me(?:,? change by change)?|is there anything risky in what i changed here',
    'repo': r'what did i commit (?:yesterday|today)|which of my projects have unsaved work|my projects are in [a-z]:\\.+',
    'codefind': (r"where is (?:the )?(?:function|method|class) [\w. ]{1,50} defined|find (?:the )?(?:function|class|method) (?:called |that is called )[\w. ]+"
                 r"|in my code,? what(?: is|'s) in the [\w.-]+ folder|go to the definition of [\w. ]+|which files use (?!the most |up |my disk)[\w. ]{1,42}"),
    'pair': (r"what is (?:claude code|codex|gemini|aider) doing in the terminal|tell me when the agent in my terminal is finished"
             r"|(?:tell|ask) (?:claude code|codex|aider|gemini cli) in the terminal to .+|read me what aider said|what is the gemini cli asking me"),
    'terminal': (r"in (?:the|my) terminal,? run [\w./ -]+|(?:type|write) .+ (?:in|into) (?:the|my) terminal(?:,? but don't run it yet)?"
                 r"|explain the command (?:that stands )?in (?:my|the) terminal|what would (?:git|npm|pip|cargo) .+ do"),
    'snippets': (r"(?:write|add) a for loop over \w+ in (?:javascript|python|typescript)|(?:write|add) an? (?:async )?arrow function called .+"
                 r"|new function [\w ]+ with .+|in this (?:python|javascript|typescript) file,? (?:make|add|create) a (?:class|function) .+"
                 r"|add a to-?do comment in the code that says .+"),
    'code': (r"(?:(?:screaming )?snake|camel|kebab|pascal) case [\w ]+|type (?:camel|code) [\w ]+ (?:close paren|colon)"
             r"|(?:type|write)(?: in (?:python|javascript|typescript):?)? [\w ]+ (?:open bracket|close bracket|dot [\w ]+ colon|equals [\w ]+ colon)"),
    'obsidian': r"what do my notes say about .+|add this to today'?s note: .+|(?:search|use) my [\w ]{1,24} vault(?: for .+)?|add .+ to my .+ note in obsidian",
    'air': r"(?:how|what)(?:'s| is) (?:the )?(?:air quality|uv index|pollen count)(?: (?:in|for) [\w -]+)?|will i need sunscreen tomorrow",
    'money': r'(?:convert|how much is) [\d,.]+ (?:dollars|pounds|euros|yen|usd|eur|gbp) (?:to|in|into) (?:dollars|pounds|euros|yen|usd|eur|gbp)',
    'rounds': r'start (?:a )?tabata|do box breathing with me(?: for \w+ minutes)?|\w+ rounds of \w+ seconds work and \w+ rest',
    'checklists': r'(?:make|create) a checklist called .+',
    'loans': r'i lent \w+ my .+|who still has something of mine',
    'streaks': r'track [\w ]+ as a habit|how is my [\w ]+ streak going',
    'spending': r'i spent [\d,.]+ (?:dollars |euros )?on .+|how much did i spend on [\w ]+ this month|what was my biggest expense this week',
    'score': r'keep score for \w+ and \w+|what was the score when we last played',
    'seen': r'where did i see that article about .+|find that site i was on last week .+',
    'hours': r'where did my time go today|which program did i use the most this week|start counting my hours',
    'tally': r'add up (?:all )?the prices on this page|what is the average of the ratings',
    'boxes': r'(?:tick|check|uncheck|untick) all (?:the )?(?:check)?boxes(?: on this page)?',
    'bookmark': r'read (?:me )?(?:the file )?.+\.epub(?: from my downloads)?',
    'care': r'keep track of when i water .+',
    'cook': r'walk me through (?:this recipe|the recipe on this page)(?:,? one step at a time)?',
    'turns': r'give \w+,? \w+ and \w+ \w+ minutes each',
    'mate': r'(?:tell|have|ask) my minecraft teammate (?:to )?.+|what does my minecraft teammate have in its bag',
    'steps': r"break this down,? i can'?t start: .+|i'?m overwhelmed by .+,? break it down for me",
    'worldclock': r'is it too late to call \w+ in [\w ]+|find a time that is within 9 to 5 for .+',
    'define': r'what does [a-z]+ mean (?:in english|according to wiktionary)',
    'headlines': r'(?:read|give) me (?:today\'s|the latest) headlines',
    'convert': r'how many (?:ounces|grams|cups|gallons|pints|litres|liters|pounds|inches|kilometres|kilometers|miles) (?:is|are|in|are in) [\d.]+ (?:ounces|grams|cups|gallons|pints|litres|liters|pounds|inches|kilometres|kilometers|miles)',
    'reckon': r'\d+ (?:am|pm) in [\w ]+,? my time|\w+ of us had dinner for \d+ dollars[., ]+what does each pay with \d+ percent tip',
    'phone': r'(?:send|push) (?:this|a note|this address) to my phone(?:[: ]+.+)?|text myself .+',
    'phonenote': r'tell my phone that .+',
    'home': r'set the (?:bedroom|office|living room) to \d+ degrees|lower the blinds in the (?:bedroom|office|living room)',
    'house': r'(?:turn|switch) (?:off|on) (?:the )?(?:kitchen|bedroom|office|living room) lights?|are any lights on',
}
HERE = {
    'blender': (r"(?:blender,? |in blender,? )?(?:bevel (?:this(?: edge)?|these edges|the selected edges?)(?: by [\d.]+ ?(?:mm|cm|m))?(?: with \d+ segments)?|(?:check|unwrap) this(?: mesh)?|what(?:'s| is) wrong with this mesh|export this as (?:glb|fbx)(?: for (?:godot|unity|roblox))?|make (?:this|it) low[ -]poly|extrude (?:this|the top) face .+|move this (?:up|down) \w+ meters|apply scale"
                r"|(?:move|slide|nudge) (?:this|it|the selected (?:mesh|object)) (?:up|down|left|right|forward|back) (?:by )?(?:[\d.]+|[a-z]+) (?:units?|(?:centi|milli)?met(?:er|re)s?)"
                r"|scale (?:this|it|the selected (?:mesh|object)) by [\d.]+(?: (?:on|along) [xyz])?|make (?:it|this) twice as big"
                r"|(?:make|color|give) (?:this|it|the selected (?:mesh|object)) (?:a )?(?:(?:glossy|matte|metallic) )?(?:red|green|blue|orange|purple|black|white|pink|gray|grey|yellow|silver|gold|brown)(?: material)?"
                r"|rename (?:this|the selected (?:mesh|object)) to [\w -]{1,60}|export (?:it|the selection) as (?:an? )?(?:glb|fbx)(?: for (?:godot|unity|roblox))?"
                r"|(?:add|create) (?:a |an )?(?:cube|plane|cone|cylinder|uv sphere|ico sphere|torus)(?: at the 3d cursor)?"
                r"|(?:(?:switch to|show|go to) (?:the )?)?(?:front|back|top|bottom|left|right) view|render a preview)"),
    'editor': (r'(?:in vs code,? )?(?:(?:go|jump|take me) to (?:line [\w -]+|(?:the )?(?:definition|implementation)|where this function is defined)'
               r'|(?:toggle|set|add|remove|clear) (?:a |the )?break ?point(?: (?:here|on this line))?|(?:un)?comment (?:this|the selected) line'
               r'|rename this (?:symbol|variable) to [\w ]+|(?:find|show)(?: me)?(?: all)? (?:references|usages)|where is this used'
               r'|(?:go to )?(?:the )?(?:next|previous) (?:error|warning)|(?:start|stop|continue) debugging|format (?:this|the) (?:code|file|document)'
               r'|search in all files of the project in vs code for .+)(?: in (?:my |the )?(?:code editor|editor|vs code))?'),
    'engine': r'run (?:the game|this scene|the current scene)|add a (?:camera|sprite|timer|node)|why (?:did the game crash|does he walk right through the enemies)|export (?:the game )?for windows|read the error',
}
RULES = {key: re.compile(value) for key, value in RULES.items()}
HERE = {key: re.compile(value) for key, value in HERE.items()}


@functools.cache
def blender():
    """The shipped add-on's own reading of his words: four files of patterns, which import nothing but each other. Not the add-on: that is neither loaded nor asked while it is off."""
    folder = extras.PLACES[0] / 'blender'
    if not folder.is_dir() or extras.linked(folder):
        return ()
    import importlib
    import sys
    import types
    package = types.ModuleType('_blender_words')
    package.__path__ = [os.path.join(folder, '')]        # not the way extras.py writes this folder: once the add-on is on, Python loads what stands under that name with the add-on's fence
    sys.modules.setdefault(package.__name__, package)
    spoken, jobs, sculpt = (importlib.import_module(f'{package.__name__}.{x}') for x in ('spoken', 'jobs', 'sculpt'))
    return lambda text: (spoken.parse(text) or {}).get('action', 'undo') != 'undo', jobs.job, spoken.copy_request, spoken.transfer, lambda text: not jobs.reserved(text) and sculpt.wish(text)


def match(text, window):
    if not text or len(text) > 200 or '\n' in text:
        return ''
    translated = command(text)
    said = clean(translated if translated != text else tongue.en(text))
    said = re.sub(r'^(?:hey terp,? |please |can you |could you )+|,? please$', '', said)
    here = place(window)
    if getattr(window, 'term', None):
        if re.fullmatch(r'(?:type |run )?(?:git (?:status|log|push|pull|branch|diff|stash|fetch)|(?:npm|pnpm|yarn) (?:test|install|run [\w:-]+)|cargo (?:test|build|run)|python [\w.-]+\.py)', said):
            return 'terminal'
        if re.fullmatch(r'what (?:went wrong|failed)|where did it crash', said) and any('Traceback' in row for row in getattr(window.term, 'lines', ())):
            return 'trace'
    if here == 'roblox':
        import roblox
        if (work := roblox.request(said)) and work['act'] not in ('undo', 'stop', 'find'):
            return here
    elif here == 'chores':
        import paperwork
        if paperwork.request(said):
            return here
    elif here in ('office', 'gdocs'):
        import workbook
        if (action := workbook.request(said)) and (here == 'office' or action not in ('slides', 'summary', 'combine')):
            return here
    elif here in HERE:
        if HERE[here].fullmatch(said) or here == 'blender' and any(reads(translated if translated != text else tongue.en(text)) for reads in blender()):
            return here
        if here == 'editor':
            if re.fullmatch(r'what (?:have i changed|did i change)|show me my changes|am i behind', said):
                return 'git'
            if re.fullmatch(r'where is [\w. ]{1,50} defined', said):
                return 'codefind'
    return next((name for name, rule in RULES.items() if rule.fullmatch(said)), '')


def running(s, name):
    active = s.host.addons.get(name)
    return bool(active) and (not isinstance(active, extras.Extra) or active.still())


def answered(s, text, window):
    """Is something that is on certain about these words already? The sums of TerpPilot itself know ounces and grams without `convert`, and `repo` the branch without `git`."""
    said = reflex.smooth(text)
    plainly = reflex.plain(said)
    return any(step for _, step in door.each(s.host, 'quick', own=lambda a: (said if getattr(a, 'WHOLE', False) else plainly, window), enough=bool, wait=.5,
                                             also=lambda name, a: name == 'sums' or isinstance(a, extras.Extra)))


def at_hand(s, name, said, window):
    """Does the built-in part for the project in front do this already? Then there is nothing to switch on. A server is another matter: only the add-on goes there."""
    part = s.host.addons.get('projectwork')
    return (bool(part) and name in ('git', 'repo', 'codefind') and not re.search(r'\b(?:push|pull|fetch|merge|behind|ahead|up to date|projects)\b', said)
            and bool(door.ask(s.host, 'projectwork', 'front', window, other='', broke='', wait=.5)))


def candidate(s, text, window):
    """Leave ordinary turns, including active built-ins, on the original fast path."""
    name = match(text, window)
    if not name:
        return ''
    if running(s, name) and command(text) == text:
        return name if name == 'blender' and not getattr(s, 'blender_declined', False) and needs_helper(window) else ''
    if running(s, TWINS.get(name)) or at_hand(s, name, clean(text), window):
        return ''
    return '' if not running(s, name) and answered(s, text, window) else name


class Question(str):
    """Marks one ordinary approval card so 'later' closes only this offer."""


def later(text):
    return clean(text) in {'later', 'not now', phrases(tongue.code)['lines'][1]}


def question(name, may, sites=''):
    words = phrases(tongue.code)
    rights = dict(zip('base windows words speak show brain files programs network sites private repo'.split(), words['rights'], strict=True))
    access = [rights['base']]
    if name in ('hub', 'git'):
        access.append(rights['repo'])
        if name == 'git':  # git.exe itself talks to the remote, not via the network API
            access.append('Git: ' + rights['network'])
    access.extend(rights[key] + (': ' + sites if key == 'sites' else '') for key in may)
    return Question(words['lines'][0].format(LABEL.get(name, name), '; '.join(access)))


def offer(s, name):
    """Read only the shipped files, and bind the question to exactly those files."""
    if not name:
        return
    active = s.host.addons.get(name)
    if active and (not isinstance(active, extras.Extra) or active.still()):
        return
    if name in BUILTIN:
        if name in choices.ADDONS and name not in parts.addons(choices.ADDONS):
            return question(name, BUILTIN[name].split()), None
        return
    folder = extras.PLACES[0] / name
    if not folder.is_dir() or extras.linked(folder):
        return
    try:
        files = extras.prints(folder)
        manifest = extras.manifest(folder)
        if files != extras.prints(folder):
            return
    except (extras.Bad, OSError):
        return
    sites = ', '.join(key + (' (' + ', '.join(rule.values()) + ')' if rule else '') for key, rule in manifest.get('sites', {}).items())
    return question(name, manifest['may'], sites), choices.seal(files)


LOCK = threading.Lock()


def history(s, name, *, first=False, reserve=False, delay=0):
    """Only names and times. One day across apps; a refusal survives restarts."""
    file = s.data / 'addons-data' / 'offers.json'
    now = time.time()
    with LOCK:
        try:
            saved = json.loads(file.read_text('utf-8')) if file.exists() else {}
            if not isinstance(saved, dict) or not isinstance(saved.get(name, 0), (int, float)):
                return False
            if delay:
                saved[name] = now + delay
            elif saved.get(name, 0) > now:
                return False
            elif first:
                day = datetime.date.today().isoformat()
                if saved.get('day') == day or saved.get('seen:' + name):
                    return False
                if not reserve:
                    return True
                saved.update(day=day)
                saved['seen:' + name] = True
            else:
                return True
            pc.keep(file, json.dumps(saved))
            return True
        except (ValueError, OSError, pc.Trouble):
            return False


def quiet(s, hwnd):
    return (not s.active and s.jobs.empty() and not s.standing and not s.dictation.on and not s.mode
            and not any(map(choices.working, s.host.addons.values())) and not veil.why(s.host)
            and not getattr(s.host.addons.get('gaming'), 'on_air', False)
            and not getattr(s.host.addons.get('veil'), 'live', False)
            and not gaming.games.at(hwnd) and not gaming.playing_now())


def offer_ahead(s, epoch):
    """One private, desktop-only invitation after a slow spoken request."""
    def current():
        return (not s.gone and s.epoch == epoch and s.state == "live" and not s.practising
                and not s.from_phone() and not s.terppilot.guest and not s.ears.talking
                and s.think_ahead() is None and native.locked() is False
                and not pc.others(s.host) and quiet(s, s.desktop.front))

    if s.pending or not current():
        return
    # Reserve before showing it: closing the card or the app also means don't ask again.
    s.ahead_offered = True
    try:
        (s.data / "think-ahead-asked").touch(exist_ok=False)
    except OSError:
        return

    class Left:
        def is_set(self):
            return not current()

    line = Question(tongue.say("Let the AI read even short requests while you speak, including words you take back?"))
    if s.wanted(line, "", ask=line, once=True, press=True, gone=Left()) is True and current():
        s.switches.change("use", dict(what="privacy", id="think_ahead", on=True), current=current)


def idle(s):
    """Called by the existing idle clock; do no window reads or polling of our own."""
    hwnd = s.desktop.front
    if not hwnd or s.pending or s.active or s.gone or s.asking.locked():
        return
    if (last := getattr(s, 'asked', (0, 0))[1]) and time.perf_counter() - last < 900:       # right behind a job of his an offer would look like a part of it
        return
    pid = owner(hwnd)
    name = program(privacy.program(pid)) if pid else ''
    if name not in FIRST or name in s.host.addons or not history(s, name, first=True):
        return
    if (s.ears.talking or s.speaking or s.playing or s.practising or not quiet(s, hwnd)
            or native.locked() is not False or privacy.names.shut(hwnd) or s.at_work() or pc.others(s.host)):
        return
    if info := offer(s, name):
        threading.Thread(target=ask, args=(s, name, info, hwnd, pid, s.epoch), daemon=True).start()


def needs_helper(window):
    import blender_setup
    return native.kind(window.at['window_id']) == 'GHOST_WindowClass' and not blender_setup.ready(window.at['pid'])


def ask(s, name, info, hwnd, pid, epoch, direct=False, blender=None):
    line, stamp = info
    scene = native.title(hwnd) if blender else None

    def current():
        return (not getattr(s, 'gone', False) and s.epoch == epoch and not s.practising
                and native.locked() is False and not s.from_phone() and not s.terppilot.guest
                and (not hwnd or s.desktop.front == hwnd and owner(hwnd) == pid and not privacy.names.shut(hwnd))
                and (not blender or native.title(hwnd) == scene)
                and (not (s.terppilot.gone() or s.terppilot.halted) if direct else quiet(s, hwnd)))
    if not current():
        return False
    if not direct:
        if s.pending or s.at_work() or s.ears.talking or s.speaking or not history(s, name, first=True, reserve=True):
            return False
        example = phrases(tongue.code)['examples'][3 * GROUPS.index(name)]
        line = Question(f'{LABEL[name]}: “{example}”. {line}')

    class Left:
        def is_set(self):
            return not current()

    details = ''
    if blender:
        import blender_setup
        try:
            blender_setup.single(hwnd, pid)
        except pc.Trouble:
            return current()                    # two Blender windows: no offer now, and his request goes the old way
        code = blender_setup.source()
        details = 'Install the bundled TerpPilot mesh extension for this user.' + (' ' + line if stamp else '')
        line = Question((line + ' ' if stamp else '') + 'Blender needs my small helper for that. Shall I put it in?')
    yes = s.wanted(line, details, ask=line, once=True, gone=Left())
    if yes is False:
        history(s, name, delay=30 * DAY)
        if blender:
            s.blender_declined = True
            active = s.host.addons.get('blender')
            if isinstance(active, extras.Extra) and active.still() and active.folder == extras.PLACES[0] / 'blender':
                active.real.by_hand = True
    if not current():
        return False
    if yes is True:
        try:
            if not blender or stamp:
                s.switches.accepted(s, name, stamp, current)
        except (RuntimeError, OSError):
            if blender:
                raise pc.Trouble('I could not turn on the Blender add-on. Nothing was installed.') from None
            if current():
                s.push(t='note', text=phrases(tongue.code)['lines'][2])
        if blender and current():
            active = s.host.addons.get('blender')
            if not isinstance(active, extras.Extra) or not active.still() or active.folder != extras.PLACES[0] / 'blender':
                raise pc.Trouble('The Blender add-on changed. Nothing was installed.')
            blender_setup.install(blender, code, current)
        return current()
    return True


def before(s, name, window, epoch):
    if not history(s, name):
        return True
    info = offer(s, name)
    blender = window if name == 'blender' and needs_helper(window) else None
    if blender and not info:
        active = s.host.addons.get(name)
        if isinstance(active, extras.Extra) and active.still() and active.folder == extras.PLACES[0] / name:
            info = ('', None)
    if not info:
        return True
    at = window.at if window else {}
    return ask(s, name, info, at.get('window_id'), at.get('pid'), epoch, direct=True, blender=blender)
