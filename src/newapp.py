"""From a wish to an app that runs: "make me a habit tracker", then "bigger buttons", "no, the old colour" and "why does it not work".

One plan, one card, then it is written, started on this PC, used in a browser of its own at desktop, tablet and phone size, mended where that found something, and opened for him.
Who writes: his coding agent when one is on this PC, else his brain. Either way the files, the checks, the look and the words at the end are this program's.

  where          a folder of its own in Projects, with Git from the first step. What he asked for and how it is checked lie in .terppilot
  what is made   index.html, style.css and app.js, without packages or anything from the internet. With files of his on the PC or as a bot also tool.py, which a small
                 server of ours (app.py) opens to this PC only
  what he hears  "ready" only after the checks ran and passed on the files as they are, with what was left out. Otherwise what does not work
"""
import ast
import colorsys
import csv
import difflib
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
import zlib
from pathlib import Path

import apptour
import pc
import playtest
import privacy
import projectrun
import undo
import words
from brain import Down
from pc import Trouble

OWN, ABOUT, CHECKS, TEMPLATE, HELP = '.terppilot', '.terppilot/app.json', '.terppilot/test-checks.txt', 'app.py', 'pcfiles.py'
FRESH, SOON = 1800, 150                 # seconds: how long "it" is still that app; after how many no further look is worth his wait
KINDS = {'.html', '.css', '.js', '.svg', '.json', '.csv', '.md', '.txt', '.py'}
MOST = 200_000                          # characters of one file
clock = time.monotonic

# ---- which wishes ----------------------------------------------------------------------------
MAKE = (r"(?:make|build|create|code|write|program|develop|design|whip up|knock up|put together|throw together|cook up|set up|spin up|generate)(?: me| us)?(?: up)?"
        r"|(?:i|we)(?:'d| would)? (?:actually |really |just )?(?:want|need|like|love)(?: you)?(?: to (?:have|make|build|create|get))?|(?:i'm|i am|we're|we are) (?:looking for|after)|give me|get me|(?:can|could) (?:i|we) (?:have|get)|how about|let's (?:make|build|do)")
KIND = r"(?:tracker|log|planner|diary|counter|timer|splitter|calculator|quiz|trainer|organi[sz]er|picker|generator|maker|chat|game|list|box|card|cards)"
SURE = (r"(?:web|phone|mobile|browser|desktop|little|small|simple|tiny)? ?apps?\b(?! (?:store|icon|idea|bar|window|settings?))|web ?apps?|web ?sites?|web ?pages?|landing pages?|home ?pages?|one[- ]pager|(?:browser|web|arcade|puzzle|clicker|memory|word|card|typing|platform)[- ]?games?"
        rf"|(?:discord|telegram|slack|chat)[- ]?(?:style |like )?bots?|chat ?bots?|(?:habit|expense|budget|workout|water|mood|sleep|calorie|plant|reading|chore|book|period|medication|savings) ?(?:tracker|log|planner|diary|counter)s?|(?:\w+ )?{KIND} things?|flash ?cards?(?: app| tool| trainer)?|invoice (?:maker|generator|builder|tool|creator)|pomodoro(?: timer)?")
MAYBE = (r"games?|dashboards?|tools?|trackers?|planners?|calculators?|converters?|generators?|makers?|splitters?|quiz(?:zes)?|(?:\w+ )?(?:practice|puzzle|typing|language|memory|maths?|vocabulary|spelling|music|ear|tactics?) trainers?|sites?|pages? (?:for|about|where|that|with|people|my|our|so)|programs?|scripts?|utilit(?:y|ies)|widgets?|to-?do lists?|bots?|boards?|counters?|timers? (?:that|with|app)|pickers?|organi[sz]ers?|viewers?|renamers?"
         r"|thing,? (?:like|that|to|where|which|for|i can)|something (?:\w+ )?(?:on (?:my|the|this|our) (?:computer|laptop|pc|phone) )?(?:that|where|which|i can)")
A = r"(?:an?|my own|my|our|some|another|one|the)?"
WISH = re.compile(rf"(?i)\b(?P<make>{MAKE})(?: like| maybe| just)? (?P<art>{A}) ?(?P<how>(?:[\w'’-]+,? ){{0,7}}?)(?P<sure>{SURE})(?=\W|$)")
PERHAPS = re.compile(rf"(?i)\b(?P<make>{MAKE})(?: like| maybe| just)? (?:(?P<art>an?|my own|some|another) )?(?P<how>(?:[\w'’-]+,? ){{0,7}}?)(?P<what>{MAYBE})(?=\W|$)")
LIKE = re.compile(r"(?i)\b(?:i|we) (?:want|need|would like|'d like)\b.{3,120}?\b(?:like|maybe|such as) (?:an?|some) (?:[\w'’-]+ ){0,3}(?:app|game|web ?page|web ?site|dashboard|quiz)\b")
# Those belong to a program that is named or in front, or they are no order for something new
ELSEWHERE = re.compile(r"(?i)\b(?:in|on|with|using|into|to|for|from|inside) (?:my |the |a |this |our )?(?:ms |microsoft |google )?(?:notion|excel|sheets?|word|docs?|slides?|powerpoint|canva|figma|calendar|gmail|outlook|obsidian|onenote|trello|jira|airtable|wordpress|wix|squarespace|shopify|"
                       r"blender|godot|unity|unreal|roblox(?: studio)?|studio|minecraft|photoshop|gimp|krita|inkscape|obs|audacity|spotify|youtube|itch(?:\.io)?|steam|github|gitlab|vs ?code|cursor|terminal|power ?shell|grafana|tableau|power ?bi|looker|libreoffice(?: \w+)?|calc|writer|impress|facebook|instagram|linkedin|forms?)\b(?! (?:style|like|clone|alternative))"
                       r"|\b(?:godot|unity|unreal|roblox|minecraft|blender|excel|notion|word|powerpoint|figma|canva|python|rust|java|c\+\+|c#|kotlin|swift|android|ios) (?:game|project|scene|addon|add-on|plugin|script|page|template|file|sheet|document|doc|module|package|class|app|mod|server|cog)\b")
NOT_NEW = re.compile(r"(?i)\b(?:do not|don['’]?t|never|stop|cancel|instead of making|existing|this (?:app|site|page|game|project|repo|dashboard|tool)|that (?:app|site|page|game)|the (?:current|same|open)|yesterday|remind|e-?mail|text (?:him|her|them)|video|podcast|song|presentation|slides?|story|essay|poem|speech|logo|outline|"
                     r"(?:issue|ticket|pull request|branch|commit|pr)|explain|describe|how (?:do|would|can|to)|what (?:is|are|would)|should i|ideas? for|mock-?ups?|sketch|draw|prompt|advert|ad copy|job (?:post|description)|new (?:folder|tab|window|file|document|note|event|scene)|account)\b")
UNSAFE = re.compile(r"(?i)\b(?:publish|deploy|push|upload|buy|pay for|passwords?|api key|token|secret|delete all|wipe)\b")
LATER = re.compile(r"(?i)^(?:(?:hey|ok(?:ay)?|so|um+|uh+|well|please|yo|hi|hello|terp|alright|right|now|and|just|like|you know|basically|honestly|maybe|also|could you|can you|would you|will you|i was (?:wondering|thinking)(?: if)?|do you think you (?:can|could)|you could|you can|i think|go ahead and)[ ,.!?]+)*")
HOME = re.compile(r"(?i)^(?:chrome|msedge|firefox|brave|opera|vivaldi|arc|explorer|notepad|terppilot|tern|electron|discord|slack|spotify|steam|teams|whatsapp|telegram)?(?:\.exe)?$")

EDITOR = re.compile(r'(?i)^(?:code(?: - insiders)?|cursor|windsurf|windowsterminal|vscodium|zed|powershell|pwsh|cmd)(?:\.exe)?$')
# Sites on which things are made: there the words are about that site
MAKERS = re.compile(r'(?i)^https?://(?:[\w-]+\.)*(?:wix|squarespace|wordpress|webflow|framer|notion|figma|canva|shopify|airtable|miro|github|gitlab|bubble|lovable|v0|bolt|replit|codepen|scratch|glitch|roblox|itch)\.\w+|^https?://(?:docs|sites|script|slides|sheets)\.google\.com')

# ---- which changes of the app of a moment ago -----------------------------------------------------
# Things he does with a window or with the PC, also while the app is in front
USES = re.compile(rf"(?i)^{LATER.pattern[5:]}(?:open|launch|start|run|play|pause|close|quit|exit|click|press|tap|hit|scroll|type|zoom|reload|refresh|go (?:to|back|forward)|switch|minimi[sz]e|maximi[sz]e|full ?screen|copy|paste|select|highlight|search|google|find|look up|read|tell|ask|send|e-?mail|mail|message|text (?:\w+ )?(?:that|to)|call|"
                  r"remind|set (?:a|an|the)? ?(?:timer|alarm|reminder|volume)|what(?:'s| is) the (?:time|weather|date)|mute|unmute|volume|turn (?:it )?(?:up|down)|lock|screenshot|take a|save (?:it|this|that)? ?as|print|undo|redo|download|install|push|publish|deploy|upload|commit|stop|cancel)\b(?=[.!?]*$| (?!too |i |it |the |that |not |but |just |keep |make |can |could |to the (?:old|first|other|previous|original) ))")
SMALL = re.compile(r'(?i)^(?:(?:stop|cancel|never ?mind|thanks?|thank you|yes|yeah|no|nope|okay|ok|good|great|nice|perfect|cool|love it|that is all|bye)[ ,.!]*)+$')
CHANGE = re.compile(r"(?i)\b(?:make|made|change|use|put|add|remove|get rid|drop|hide|move|swap|replace|turn|let|give|rename|keep|save|saved|remember|store|sort|show|needs?|should|could|want|instead|back|bring|have|has|colou?rs?|dark(?:er)?|light(?:er)?|bright(?:er)?|bigger|smaller|larger|wider|taller|thinner|huge|tiny|fonts?|text|buttons?|"
                    r"backgrounds?|spac(?:e|ing)|round(?:er|ed)?|borders?|theme|bold(?:er)?|titles?|headings?|headers?|logo|layout|cent(?:er|re)(?:ed)?|menu|icons?|animations?|sounds?|phone|mobile|faster|slower|harder|easier|louder|cleaner|simpler|more|less|fewer)\b")
WRONG = re.compile(r"(?i)\b(?:why|does ?n['’]?t|do ?n['’]?t|did ?n['’]?t|is ?n['’]?t|wo ?n['’]?t|can ?n?['’]?o?t|not) (?:\w+ ){0,5}?(?:work\w*|load\w*|open\w*|start\w*|save\w*|sav\w+|show\w*|react\w*|respond\w*|happen\w*|do anything|move\w*|add\w*|count\w*)\b|\bwhy(?:['’]?s| (?:is|are|was|were|does|do|did|has|have|had|can|could|will|would|am|isn|aren|won|doesn|don|didn|hasn|can)\b)|^why\b|\b(?:gone|went|goes|turned|all) (?:blank|white|black|empty|missing|dead|weird|wrong)\b|\b(?:disappeared|vanished|frozen|froze|stuck|what happened|(?:did|has|have) (?:something|it|i|you) (?:break|broken|broke))\b|\bwhere (?:did|have|has|are|is) (?:all )?(?:my|the) \w+(?: \w+)?(?: gone| go)?\b|\b(?:stopped|broken|nothing happens|nothing works|crash\w*|bugs?|buggy|blank page|white page|empty page|stopped working|errors?|what(?:'s| is) wrong|went wrong|fix (?:it|this|that))\b")
TAKES_BACK = re.compile(r"(?i)^(?:(?:no|nah|nope|ok(?:ay)?|please|actually|hmm)[, ]+)*(?:undo (?:that|it|this)|(?:take|put|change) (?:that|it|this) back|go back|revert(?: (?:that|it|this))?|(?:it|that) was better(?: before)?)[.! ]*$")


def asked(text):
    """His words without the "hey, could you just" in front of them."""
    text = ' '.join(text.replace('’', "'").split())
    return text[LATER.match(text).end():]


def wish(goal, window=None):
    """Does he want something new made that runs? In a program where things are made, only when he says app or site."""
    text = asked(goal)
    if MAKERS.match(str(getattr(window, 'url', '') or '')) or not 8 <= len(text) <= 2500 or UNSAFE.search(text[:300]) or privacy.secret(goal):
        return False
    return any(new(x, str(getattr(window, 'app', '') or '')) for x in re.split(r'(?<=[.!?])\s+', text)[:8])


def new(text, app):
    """The same for one sentence."""
    if ELSEWHERE.search(text):
        return False
    if m := WISH.search(text):
        return requested(m, text, app)
    if not HOME.match(app):
        return False
    # An opening "I need a tool" must not hide the actual order later in the sentence.
    return any(requested(m, text, app) for m in PERHAPS.finditer(text)) or bool(LIKE.search(text) and not NOT_NEW.search(text))


def requested(m, text, app):
    make, art, how = m['make'], (m['art'] or '').lower(), m['how'] or ''
    orders = re.match(r'(?i)(?:make|build|create|code|write|program|develop|design|whip|knock|put|throw|cook|set|spin|generate|let)', make) or re.search(r'(?i)\b(?:build|make|create)\b', make)
    if (NOT_NEW.search(text[max(0, m.start() - 25):m.end()]) or art == 'the' or art in ('my', 'our') and not re.match(r'(?i)(?:make|build|create|design)', make)
            or re.search(r"(?i)\b(?:this|these|that|those|it|its|him|her) $", how) or re.match(r'(?i)(?:sure|it|this|that|these|those|the|them|him|her|your|his|their)\b', how)):
        return False
    if 'what' not in m.groupdict():
        return bool(HOME.match(app) or re.search(r'(?i)\b(?:app|site|page|game)s?$' if EDITOR.match(app) else r'(?i)\b(?:web ?apps?|web ?sites?)$', m['sure'].strip()))
    what, rest = m['what'], text[m.end():]
    if not art and not re.match(r'(?i)(?:some)?thing', what):
        return False
    if not orders and not re.search(r'(?i)\b(?:that|which|where|so (?:i|that|we)|i can|people can)\b', what + rest):
        return False
    return not re.match(r'(?i)(?:thing|something|script|program|board|counter|page|bot)', what) or bool(re.search(r'(?i)\b(?:that|to|where|which|for|about|from|so (?:i|that)|with|when|i can|people can)\b', what + rest))


# ---- what is known of the apps that were made ---------------------------------------------------------------
class Made:
    """One app that was made here."""

    def __init__(self, folder, about):
        self.folder, self.about, self.preview, self.at, self.window = Path(folder), about, None, time.time(), None
        self.states = []                        # how each version looked: apptour's traits
        self.past = []                          # (his words, difference) of each change, the last one last

    name = property(lambda self: self.about['name'])
    url = property(lambda self: f"http://127.0.0.1:{self.about['port']}/")

    @property
    def runs(self):
        return bool(self.preview and self.preview.ready())


class Memory:
    def __init__(self):
        self.apps, self.last, self.waits, self.agreed, self.lock = {}, None, None, set(), threading.RLock()

    def close(self):
        for app in self.apps.values():
            if app.preview:
                app.preview.close()


def memory(host):
    if '_made' not in vars(host):
        host._made = Memory()
    return host._made


def read(folder):
    """What .terppilot says of the app in this folder, or None when none was made here."""
    folder = Path(folder)
    file = folder / ABOUT
    try:
        if not projectrun.local(folder) or not projectrun.local(file.parent) or not projectrun.local(file) or file.stat().st_size > 40_000:
            return None
        about = json.loads(file.read_text('utf-8'))
        if (isinstance(about, dict) and isinstance(about.get('name'), str) and 0 < len(about['name']) <= 60 and about['name'].isprintable() and type(about.get('port')) is int
                and 1024 < about['port'] < 65536 and about.get('kind') in ('page', 'local') and isinstance(about.get('wish'), str)):
            return about
    except (OSError, ValueError):
        pass
    return None


def known(host, folder):
    """The app in this folder, when it is one of those."""
    mind, key = memory(host), os.path.normcase(str(folder))
    if app := mind.apps.get(key):
        return app if read(folder) else None
    if about := read(folder):
        app = mind.apps[key] = Made(folder, about)
        return app
    return None


def named(host, text):
    """The app whose name he says: "open my habit tracker"."""
    root = Path.home() / 'Projects'
    said, hits = ' ' + ' '.join(re.findall(r'\w+', text.casefold())) + ' ', []
    try:
        folders = [f for f in root.iterdir() if (f / ABOUT).is_file()][:300]
    except OSError:
        return None
    for folder in folders:
        about = read(folder)
        name = about and ' '.join(re.findall(r'\w+', about['name'].casefold()))
        if name and f' {name} ' in said:
            hits.append((len(name), (folder / ABOUT).stat().st_mtime, folder))
    return known(host, max(hits)[2]) if hits else None


def hinted(host, folder):
    """The app of this session whose folder the planner names. It was told that name by what he heard."""
    said = str(folder or '').strip(' "').replace('\\', '/').rstrip('/').rsplit('/', 1)[-1].casefold()
    return next((a for a in memory(host).apps.values() if said and said in (a.folder.name.casefold(), a.name.casefold()) and read(a.folder)), None)


def about_it(host, goal, window, talk=()):
    """The app that these words want different, or None. It has to be in front, or be what was just talked about."""
    mind = vars(host).get('_made') if hasattr(host, '__dict__') else None
    if not mind:
        return None
    app, url = mind.last, str(getattr(window, 'url', '') or '')
    front = next((a for a in mind.apps.values() if url and url.startswith((a.url, a.url.replace('127.0.0.1', 'localhost')))), None)
    if front:
        app = front
    elif not app or time.time() - app.at > FRESH:
        return None
    elif window is not None and not re.match(r'(?i)^(?:terppilot|electron)?(?:\.exe)?$', str(getattr(window, 'app', '') or '')):
        last = next((x for x in reversed(list(talk or ())) if isinstance(x, str) and x.startswith('assistant: ')), '')
        if app.name.casefold() not in goal.casefold() and not (app.name.casefold() in last.casefold() and time.time() - app.at < 300):
            return None
    text = asked(goal)
    if not 3 <= len(text) <= 1500 or privacy.secret(goal) or not (app.folder / ABOUT).is_file():
        return None
    if TAKES_BACK.match(text):
        return app
    if SMALL.match(goal) or ELSEWHERE.search(text):
        return None
    if WRONG.search(text):
        return app
    if USES.match(goal) or USES.match(text):
        return None
    return app if CHANGE.search(text) else None


# ---- files -------------------------------------------------------------------------------------------------
def listed(folder, saved=None):
    """{name: text} of what the app is made of. Not its data, and nothing through a link."""
    out = {}
    for at, folders, files in os.walk(folder):
        folders[:] = sorted(d for d in folders if not d.startswith('.') and d not in playtest.SKIP and d not in ('sample', 'data') and projectrun.local(Path(at, d)))
        for name in sorted(files):
            path = Path(at, name)
            rel = path.relative_to(folder).as_posix()
            if (path.suffix.lower() in KINDS and not name.startswith('.') and not playtest.SECRET.search(rel) and projectrun.local(path)
                    and path.stat().st_size <= 2 * MOST and rel not in ('data.js', TEMPLATE, HELP)):
                try:
                    raw = path.read_bytes()
                    out[rel] = raw.decode('utf-8').replace('\r\n', '\n')
                    if saved is not None:
                        saved[rel] = raw
                except (OSError, UnicodeDecodeError):
                    continue
            if len(out) >= 40:
                return out
    return out


def fits(name):
    parts = name.split('/')
    return (bool(re.fullmatch(r'[a-z0-9][a-z0-9_.-]{0,40}(?:/[a-z0-9][a-z0-9_.-]{0,40}){0,2}', name, re.I)) and Path(name).suffix.lower() in KINDS
            and not projectrun_reserved(parts) and name not in (TEMPLATE, HELP, 'data.js', 'package.json') and not playtest.SECRET.search(name) and not set(parts[:-1]) & playtest.SKIP)


def projectrun_reserved(parts):
    from projectstart import RESERVED
    return any(RESERVED.fullmatch(p.split('.')[0].lower()) or p.endswith('.') for p in parts)


def inside(folder, name):
    path = folder / name
    for up in reversed(path.relative_to(folder).parents):
        if os.path.lexists(folder / up) and not projectrun.local(folder / up):
            raise Trouble(f'{name} leads out of the project, so I left it.')
    if os.path.lexists(path) and not projectrun.local(path):
        raise Trouble(f'{name} is a link, so I left it.')
    return path


def verify(folder, expected, names):
    """Use the original bytes, not the text with line endings changed. An unlisted file isn't ours."""
    for name in names:
        path = inside(folder, name)
        if (os.path.lexists(path) if expected.get(name) is None else pc.bytes_of(path) != expected[name]):
            raise Trouble(f'{name} changed while I was working, so I left it.')


def write(folder, files, expected=None):
    """In his folder: check all names before writing any, then again just before each replacement."""
    if expected is not None:
        verify(folder, expected, expected.keys() | files.keys())
    for name, text in files.items():
        path = inside(folder, name)
        if text is None:
            verify(folder, expected, (name,))
            path.unlink()
        else:
            if os.path.lexists(path.with_name(path.name + '.new')):
                raise Trouble(f'{name}.new is already there, so I left it.')
            check = (lambda: verify(folder, expected, (name,))) if expected is not None else None
            pc.keep(path, text.encode('utf-8') if isinstance(text, str) else text, before_replace=check)


class Versions:
    """Git for the folder, with nothing of the project's own running. Without Git on the PC there are only the copies for undo."""

    def __init__(self, folder):
        self.folder, self.git = str(folder), None
        try:
            self.home = tempfile.mkdtemp(prefix='TerpPilot-git-')
            self.git = playtest.lent('git', 'tool').Git(self.home)
            self.git.program()
        except (RuntimeError, OSError):
            self.git = None

    def run(self, *args):
        return self.git.run(self.folder, *args)

    def begin(self):
        if self.git and not (Path(self.folder) / '.git').exists() and self.run('init', '-q', '-b', 'main').code:
            self.git = None
        return bool(self.git)

    def text(self, name):
        """A file as it was in the last version."""
        got = self.run('cat-file', 'blob', f'HEAD:{name}')
        return None if got.code else got.raw.decode('utf-8', 'replace').replace('\r\n', '\n')

    def own(self):
        """Is this folder a repository by itself? One around it is his, and gets no commit from here."""
        return bool(self.git and (Path(self.folder) / '.git').is_dir())

    def save(self, title):
        if not self.own():
            return False
        who = [] if self.run('config', 'user.email').text else ['-c', 'user.name=TerpPilot', '-c', 'user.email=terppilot@localhost']
        self.run('add', '-A', '--', '.')
        if not self.run('diff', '--cached', '--quiet').code:
            return True
        return not self.run(*who, 'commit', '-q', '-m', ' '.join(title.split())[:120]).code

    def close(self):
        shutil.rmtree(getattr(self, 'home', ''), ignore_errors=True)


def difference(old, new, around=1):
    out = []
    for name in sorted(old.keys() | new.keys()):
        if old.get(name) != new.get(name):
            out += [name + ':', *(x[:300] for x in list(difflib.unified_diff((old.get(name) or '').splitlines(), (new.get(name) or '').splitlines(), n=around, lineterm=''))[2:])]
    return '\n'.join(out)


# ---- the server of an app that works with his files -----------------------------------------------------
SERVER = '''"""Opens this app on this PC only. Start it with "python app.py" and open the address it prints. TerpPilot made this file; the work of the app is in tool.py."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import tool

HERE, PORT = Path(__file__).resolve().parent, int(os.environ.get('PORT') or %d)
SHOWN = {'.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.ico': 'image/x-icon'}


class Page(BaseHTTPRequestHandler):
    def give(self, code, body, kind='application/json'):
        self.send_response(code)
        self.send_header('Content-Type', kind + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(body)

    def ours(self):
        """Only the page of this app may ask, no other site that is open in the browser."""
        own = (f'127.0.0.1:{PORT}', f'localhost:{PORT}')
        return self.headers.get('Host') in own and self.headers.get('Origin', '').removeprefix('http://') in ('', *own)

    def do_GET(self):
        name = self.path.split('?')[0].lstrip('/') or 'index.html'
        file = HERE / name
        if not self.ours() or any(p.startswith('.') or p == '..' for p in name.split('/')) or '\\\\' in name or ':' in name or file.suffix not in SHOWN or not file.is_file():
            return self.give(404, b'{}')
        self.give(200, file.read_bytes(), SHOWN[file.suffix])

    def do_POST(self):
        do = getattr(tool, 'api_' + self.path.removeprefix('/api/'), None)
        size = int(self.headers.get('Content-Length') or 0)
        if not self.ours() or not self.path.startswith('/api/') or not callable(do) or 'json' not in self.headers.get('Content-Type', '') or size > 5_000_000:
            return self.give(404, b'{"error": "There is nothing here."}')
        try:
            answer, code = do(json.loads(self.rfile.read(size) or b'{}')), 200
        except (ValueError, KeyError, OSError) as e:
            answer, code = {'error': str(e) or type(e).__name__}, 400
        self.give(code, json.dumps(answer, ensure_ascii=False).encode('utf-8'))

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    print(f'http://127.0.0.1:{PORT}/', flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), Page).serve_forever()
'''
HELPERS = '''"""Small helpers for files, made by TerpPilot. Nothing here deletes or overwrites."""
import datetime
import os
import re
import shutil
import struct
from pathlib import Path

GREY = bytes.fromhex('ffd8ffdb004300' + '10' * 64 + 'ffc0000b080008000801011100ffc4001400010000000000000000000000000000000affc4001410010000000000000000000000000000000000ffda0008010100003f0000ffd9')


def free(path):
    """This path, or the same with -2, -3 when something is there already."""
    path, n = Path(path), 1
    first = path
    while os.path.lexists(path):
        n += 1
        path = first.with_name(f'{first.stem}-{n}{first.suffix}')
    return path


def move(path, to):
    """Moves or renames a file, never over another one. Gives where it is now."""
    to = free(to)
    to.parent.mkdir(parents=True, exist_ok=True)
    os.rename(path, to)
    return to


def copy(path, to):
    """Copies a file with its times, never over another one. Gives where the copy is."""
    to = free(to)
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, to)
    return to


def taken(path):
    """When a photo was taken, from what the camera wrote into the JPEG (a datetime), or None when it says nothing."""
    try:
        with open(path, 'rb') as file:
            head = file.read(262144)
    except OSError:
        return None
    if head[:2] != b'\\xff\\xd8':
        return None
    found = re.findall(rb'((?:19|20)\\d\\d):(\\d\\d):(\\d\\d) (\\d\\d):(\\d\\d):(\\d\\d)', head[:head.find(b'\\xff\\xda') if b'\\xff\\xda' in head else None])
    for row in reversed(found):                             # the last one is when it was taken, the first can be when it was edited
        try:
            return datetime.datetime(*map(int, row))
        except ValueError:
            continue
    return None


def photo(path, when):
    """A tiny JPEG with the date in it, as a camera writes it. For samples."""
    path = free(path)
    said = when.strftime('%Y:%m:%d %H:%M:%S').encode() + b'\\0'
    tiff = b'II*\\0' + struct.pack('<IHHHIII', 8, 1, 0x8769, 4, 1, 26, 0) + struct.pack('<HHHIII', 1, 0x9003, 2, 20, 44, 0) + said
    exif = b'Exif\\0\\0' + tiff
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(GREY[:2] + b'\\xff\\xe1' + struct.pack('>H', len(exif) + 2) + exif + GREY[2:])
    os.utime(path, (when.timestamp(), when.timestamp()))
    return path
'''
MODULES = set('pcfiles json re os pathlib datetime time math random string collections itertools functools statistics csv io base64 hashlib struct uuid typing dataclasses sqlite3 calendar textwrap threading html unicodedata decimal fractions enum operator copy bisect heapq secrets zlib email'.split())
CALLS = {'eval', 'exec', 'compile', '__import__', 'input', 'breakpoint', 'globals', 'vars', 'setattr', 'delattr'}
PARTS = {'system', 'popen', 'startfile', 'unlink', 'rmtree', 'rmdir', 'removedirs', 'kill', 'putenv', 'environ', 'getenv', 'symlink', 'symlink_to', 'hardlink_to', 'link', 'chmod', 'modules'}


def python_slips(text):
    """What tool.py may not do: start programs, reach the network, delete files, or look into the PC's settings."""
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return [f'tool.py line {e.lineno}: {e.msg}']
    out = []
    for n in ast.walk(tree):
        for name in [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ''] if isinstance(n, ast.ImportFrom) else []:
            if name.split('.')[0] not in MODULES:
                out.append(f'tool.py line {n.lineno}: {name} cannot be used here; use only {", ".join(sorted(MODULES)[:12])} and other plain modules of Python without network and processes')
        if isinstance(n, ast.Attribute) and (n.attr in PARTS or n.attr.startswith(('spawn', 'exec', '__')) or n.attr in ('remove', 'replace', 'rename') and isinstance(n.value, ast.Name) and n.value.id == 'os'):
            out.append(f'tool.py line {n.lineno}: .{n.attr} is not allowed; move and copy with pcfiles, never delete files, start programs or read the settings of the PC')
        if isinstance(n, ast.Name) and n.id in CALLS:
            out.append(f'tool.py line {n.lineno}: {n.id} is not allowed')
    return out[:5]


# ---- the plan --------------------------------------------------------------------------------------------------
STACKS = dict(plain="'Segoe UI Variable Text', 'Segoe UI', Lato, system-ui, sans-serif", bookish="'Sitka Text', Georgia, 'DejaVu Serif', serif", technical="Bahnschrift, 'Segoe UI', 'DejaVu Sans', sans-serif",
              soft="Candara, 'Gill Sans', 'Segoe UI', Lato, sans-serif", typewriter="'Cascadia Mono', Consolas, 'DejaVu Sans Mono', monospace", poster="Rockwell, Cambria, 'DejaVu Serif', serif")
PLAN = '''You plan ONE small app that is about to be built for him on his own PC. His wish is below. Answer with JSON only, no other text:
{"name": "what he would call it, two or three words, no 'Pro' or 'Hub'",
 "kind": "page" or "local",
 "idea": "the one idea that makes this app itself and no template: what is biggest on the screen and what he does with it, concrete, one sentence",
 "layout": "one sentence: how the main action fits at 360, 768 and 1280px. No equal cards or slogans. For a place, person or thing, show its name large beside one drawing of the subject itself",
 "type": "one of plain, bookish, technical, soft, typewriter, poster",
 "paper": "#rrggbb of the background", "ink": "#rrggbb of the text", "accent": "#rrggbb of the one strong colour, taken from the subject itself; never violet, indigo or a neon, and not the cream paper with a rust, terracotta or brown accent that everybody gets",
 "must": ["each single thing he asked for, short, so that it can be checked", "..."],
 "sample": "which real, specific content stands in it from the start",
 "ask": ""}
kind is "local" only when the app has to read, rename or write files on his PC, or when he wants a bot or a server. Everything else, also what remembers things, is "page".
ask stays "" nearly always. Put one short question there only when his words can mean two quite different apps and the wrong one would be useless to him. Never ask about colours, names, features or technology: decide those yourself.
'''


# For the plan that comes out in cream and rust all the same: paper, ink, accent
OTHERS = (('#ffffff', '#14211b', '#0b6b45'), ('#eef3f8', '#12202e', '#0f5ea8'), ('#10201c', '#eaf2ee', '#f2b632'), ('#f3f6ee', '#1d2616', '#3f6b12'), ('#fbf3f5', '#2a1620', '#a51c4f'),
          ('#16181d', '#f0f1f4', '#5cc8b2'), ('#f1f5f5', '#122424', '#0a6c74'), ('#fff7d6', '#221d05', '#1b4d8f'), ('#ffffff', '#1a1a1a', '#c4182b'))


def cream(c):
    h, l, _ = colorsys.rgb_to_hls(*c)
    return c[0] - c[2] > .02 and l > .8 and .02 < h < .2


def common(got):
    """Pale warm paper with something between rust and brown on it."""
    h = colorsys.rgb_to_hls(*got['accent'])[0]
    return cream(got['paper']) and (h < .125 or h > .97)


def rgb(text):
    return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))


def light(c):
    return sum(k * (v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4) for k, v in zip((.2126, .7152, .0722), c))


def contrast(a, b):
    a, b = sorted((light(a), light(b)), reverse=True)
    return (a + .05) / (b + .05)


def colours(plan, wish_=''):
    """His palette as it can be read: the text and the strong colour are moved away from the background until they are, and violet becomes a blue or a red."""
    hexed = lambda c: '#' + ''.join(f'{round(v * 255):02x}' for v in c)
    got = {k: rgb(v) if isinstance(v := plan.get(k), str) and re.fullmatch(r'#[0-9a-fA-F]{6}', v) else rgb(other) for k, other in (('paper', '#f6f7f4'), ('ink', '#1c2321'), ('accent', '#0f6b4f'))}
    pick, own = zlib.crc32(wish_.encode()), re.search(r'(?i)\b(?:cream|beige|brown|warm|orange|rust|colou?rs?|white|black|dark|light|blue|green|red|yellow|pink)\b', wish_)
    brown = re.search(r'(?i)\b(?:coffee|cafe|beans?|chocolate|wood\w*|bread|bak\w+|cookies?|leather|autumn|horses?|beer|tea)\b', wish_)
    if common(got) and not own and not brown:
        got = dict(zip(got, map(rgb, OTHERS[pick % len(OTHERS)])))
    elif cream(got['paper']) and not own:                   # the paper of every second generated page: a tint of its own colour instead
        h, _, s = colorsys.rgb_to_hls(*got['accent'])
        paper, ink = ((1, .10), (.96, .11), (.92, .10), (.11, .94))[pick % 4]
        got['paper'], got['ink'] = colorsys.hls_to_rgb(h, paper, min(s, .55 if paper > .5 else .3)), colorsys.hls_to_rgb(h, ink, min(s, .35))

    def away(c, need):
        h, l, s = colorsys.rgb_to_hls(*c)
        for step in range(60):
            now = colorsys.hls_to_rgb(h, min(1, max(0, l + (-1 if light(got['paper']) > .18 else 1) * step / 50)), s)
            if contrast(now, got['paper']) >= need:
                return now
        return (0, 0, 0) if light(got['paper']) > .18 else (1, 1, 1)
    h, l, s = colorsys.rgb_to_hls(*got['accent'])
    if 235 / 360 < h < 320 / 360 and s > .25:
        got['accent'] = colorsys.hls_to_rgb(205 / 360 if h < 280 / 360 else 345 / 360, l, s)
    got['ink'], got['accent'] = away(got['ink'], 10), away(got['accent'], 4.6)
    on = max(((1, 1, 1), (.07, .08, .08)), key=lambda c: contrast(c, got['accent']))
    return dict({k: hexed(v) for k, v in got.items()}, on=hexed(on))


# ---- what the writer is told ------------------------------------------------------------------------------------
RULES = '''How it is built:
- Plain index.html, style.css and app.js (a classic <script src="app.js"> at the end of the body). No modules, no fetch of files, no libraries, no fonts, pictures or addresses from the internet, no keys or passwords in the code. It has to work without a network.
- <html lang>, <title>, <meta name="viewport" content="width=device-width, initial-scale=1">.
- What he puts in is kept in localStorage under one key of this app, saved at every change and read inside try/catch. Data that cannot be read must never stop the page.
- Native buttons, fields and visible labels. Enter submits. Keyboard and :focus-visible throughout. Native range with accent-color only: never style the thumb or track.
- Inherit the full planned font stack on controls too. For pieces use actual symbols (chess ♔–♟ in "Segoe UI Symbol","DejaVu Sans",sans-serif) or SVG, never initials.
- What he types goes into the page with textContent, never innerHTML.
- Never alert, confirm or prompt: errors stand next to the field, in words that say what to do. What he deletes can be brought back with an "Undo" for some seconds.
- Short and clear code: all files together under 700 lines. No comments that tell the obvious.
- Finished: every control you show works. No "coming soon", no dead links, no lorem ipsum, no TODO.
How it looks. It must not look machine-made:
- The first screen is the thing itself, ready to use: a quiz shows its first question, a game its field, a list its entries. Never a start page with only a title and a button.
- Give the main action scale. Align edges and keep everything else quiet.
- Only the colours of the plan as CSS variables, plus tints of them. No gradients at all, no violet, no glass, no glow, no shadows on everything.
- No text in all capitals and no text-transform: uppercase, no wide letter-spacing. No emoji anywhere, also not as icons: use words, or a small inline SVG drawing with a purpose.
- No row of three equal cards, no cards in cards, no badges, no slogan, no "Welcome to", no footer about how it was made. Prefer lists, tables, one large drawing or sheet, hairlines.
- Draw recognizable, flat inline SVG only where useful.
- Real, specific content from the start: names, amounts and dates that could be true. Dates are worked out from today in the code. Never "Item 1" or "John Doe".
- Empty states say what to do first and offer the control for it.
- Text at 16px or more, small text never under 13px, contrast at least 4.5 to 1 also on buttons, in pale rows and for hints. Numbers in columns with font-variant-numeric: tabular-nums.
- At 360, 768 and 1280px nothing clips or scrolls sideways. Border-box, min-width:0, wrap controls, scale canvases and grids (minmax(0,1fr)). Stack table cells with labels on phones, 44px targets. At desktop size use the width.
- [hidden] { display: none !important } stands in the style sheet if you use the hidden attribute.
'''
LOCAL = '''This app works with files of his PC or is a bot. For that a server is there already: app.py (not yours, do not write it) shows the page files and answers POST /api/NAME with the function api_NAME(data) of tool.py: it gets the JSON object
that the page sent and returns something that json.dumps takes. ValueError("what is wrong, in words for him") arrives in the page as {"error": ...} with status 400.
In the page: fetch('/api/NAME', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)}).
- pcfiles.py is there as well (not yours): from pcfiles import move, copy, free, taken, photo. Every file of his is moved, renamed or copied with move(path, to) and copy(path, to), which never overwrite and give the path that it got (-2, -3 when the name was taken); free(path) gives such a path, taken(path) the datetime at which a JPEG was taken, or None, and photo(path, when) writes a small real JPEG with that date for samples. Never write bytes of pictures or sounds yourself.
- tool.py uses only Python's own modules, no network, no other programs, and never deletes a file. HERE = Path(__file__).resolve().parent. What it has to remember lies in HERE / "data" (make the folder).
- Files of his: he types or pastes the path of the folder. First show what would happen, row by row, change only after a press on a button that says so, never overwrite (add -2, -3), skip what is not readable and say so, and write down what was done so that an "Undo" button can take it back.
- There is a button that makes a small sample folder in HERE / "sample" (a new folder at each press, with five or six small files that have real names) and fills in its path, so that he can try it without risk. The checks use that one.
- A bot: how it answers is one plain function reply(author, text) in tool.py. The page is a stand-in for the chat server, with a channel, people and a box to write as one of them, so that he can talk to the bot without an account. The real service is not connected: that needs his own token later.
'''
ANSWER = '''Answer ONLY with these tags, no other text:
<file name="index.html">the whole file</file>   for each file
<check name="add a habit">one step per line</check>   two to four checks that prove the things he asked for, the main one first. Each starts with an empty memory, as on the first visit
<done>one short sentence for him: what he can do with it. No praise</done>
<left>what you left out or invented, in a few words he understands, such as "the address and the prices are examples". He hears this read out: no file names, nothing of the plan, of code or of storage. Empty if nothing</left>
The steps of a check:
''' + apptour.STEPS + '''
Texts in a check stand exactly as they do in the page. Use see for what must be there after a press, not for what was there before it. Leave out what cannot be known beforehand, such as random values and dates of today.
'''
EDITS = '''Answer ONLY with these tags, no other text:
<edit file="style.css"><old>exact lines as they stand now, enough of them to be the only such place</old><new>what stands there instead</new></edit>   as many as you need
<file name="app.js">a whole file</file>   only for a new file, or when most of it changes
<check name="stays after a reload">steps</check>   for what is new now. The same name as an earlier check replaces that one; do that when the texts it uses are different now
<drop check="name"/>   only for a check of something that he wants gone
<done>one short plain sentence for him: what is different now</done>
<left>what he asked for just now and you could not do, or empty</left>
He hears done and left read out: no file names, nothing about code.

'''
TAGS = re.compile(r'<(file|edit|check|done|left|drop|cause|use)\b((?:\s+\w+="[^"]*")*)\s*(?:/>|>(.*?)</\1>)', re.S)


def parsed(reply):
    out = []
    for m in TAGS.finditer(reply):
        body = m[3] or ''
        if m[1] == 'file':                      # some set the text into a code fence all the same
            body = re.sub(r'\A\s*```\w*\n(.*?)\n?```\s*\Z', r'\1', body, flags=re.S)
        out.append((m[1], dict(re.findall(r'(\w+)="([^"]*)"', m[2])), body))
    return out


def inner(text, tag):
    m = re.search(rf'<{tag}>(.*?)</{tag}>', text, re.S)
    return None if not m else re.sub(r'^[ \t]*\n', '', m[1]).removesuffix('\n') if '\n' in m[1] else m[1]


def edited(text, old, new):
    """The text with that one place changed, or ValueError with what is wrong. Spaces at the start of the lines may differ."""
    if text.count(old) == 1:
        return text.replace(old, new)
    if text.count(old) > 1:
        raise ValueError(f'<old> stands there {text.count(old)} times; give more lines around it')
    rows, want = text.split('\n'), [x.strip() for x in old.strip('\n').split('\n')]
    at = [i for i in range(len(rows) - len(want) + 1) if [x.strip() for x in rows[i:i + len(want)]] == want]
    if len(at) != 1 or not any(want):
        raise ValueError('<old> does not stand there; copy the lines exactly as they are now')
    lead = lambda x: x[:len(x) - len(x.lstrip())]
    more = lead(rows[at[0]]).removeprefix(lead(old.strip('\n').split('\n')[0]))
    return '\n'.join([*rows[:at[0]], *(more + x if x.strip() else x for x in new.strip('\n').split('\n')), *rows[at[0] + len(want):]])


def script(checks):
    return ''.join(f'[{n}]\n{t}\n\n' for n, t in checks.items())


def checks_of(text):
    """[(name, steps, lines)] of the checks file. A line that is no step ends the check before it."""
    out = []
    for m in re.finditer(r'(?ms)^\[(.+?)\]\n(.*?)(?=^\[|\Z)', text):
        lines = []
        for line in m[2].splitlines():
            try:
                lines += apptour.steps(line)
            except ValueError:
                break
        if lines:
            out.append((m[1], lines))
    return out[:12]


# ---- one job --------------------------------------------------------------------------------------------------
class Job:
    """One wish or one change: asks the writer, saves, looks, and has mended what it sees."""

    def __init__(self, actor, goal, correction=None):
        self.actor, self.host, self.goal, self.correction = actor, actor.host, goal, correction or (lambda: None)
        self.mind, self.began, self.calls, self.cut, self.brain, self.added = memory(actor.host), clock(), 0, 0, None, []
        self.app = self.plan = self.agent = None
        self.files, self.checks, self.said, self.left, self.cause, self.seen, self.sees = {}, {}, '', '', '', None, True
        self.idle = False         # the agent answered and had written nothing
        self.was = self.then = None             # the controls and the looks before a change
        self.original, self.previous, self.first = {}, {}, None
        self.saved, self.folder = {}, None
        self.loop = getattr(actor.host, 'addons', {}).get('playtest')

    # ---- his side ----
    def say(self, text):
        push = getattr(getattr(self.host, 's', None), 'push', None)
        push and push(t='saying', text=text, quiet=True)

    def stopped(self):
        return bool(getattr(self.actor, 'halted', False) or getattr(self.actor, 'gone', lambda: False)())

    def news(self):
        """What he said meanwhile. It counts from the next step on."""
        self.actor.check()
        heard = self.correction()
        if not heard:
            return ''
        whole = ' '.join([self.goal, *self.added])
        more = heard[len(whole):] if heard.startswith(whole) else heard[len(self.goal):] if heard.startswith(self.goal) else heard
        more = more.strip()
        if not more or more in self.added:
            return ''
        if words.is_stop(more):
            raise pc.Declined('I stopped.')
        if privacy.secret(more):
            raise Trouble('That may hold a password or a key, so I passed nothing on.')
        self.added.append(more)
        return more

    @property
    def wish(self):
        return self.goal + ''.join(f'\nHe added, and it counts more: {x}' for x in self.added)

    # ---- the brain ----
    def ask(self, text, picture=None, owner=None):
        self.actor.check()
        owner = owner or self

        def ready(brain):
            self.sees = getattr(brain, 'sees', True)
            return text, base64_of(picture) if picture and self.sees else None
        got = self.host.brain('deep', whose=owner).ask(text, prepare=ready, before=self.actor.check)
        self.calls += 1
        reply = got.get('final') if isinstance(got, dict) else None
        if not isinstance(reply, str) or not reply.strip():
            raise Trouble('My brain gave me nothing I can use. Ask me once more.')
        return reply

    # ---- what was written ----
    def draft(self):
        """The writer, including an agent with file access, works on a copy. Only the finished changes go into his folder."""
        root = self.app.folder
        self.original = listed(root, self.saved)
        for name in (ABOUT, TEMPLATE, HELP, 'data.js', CHECKS, OWN + '/checks.txt'):
            self.saved[name] = pc.bytes_of(inside(root, name))
        self.folder = Path(tempfile.mkdtemp(prefix='TerpPilot-draft-'))
        write(self.folder, {k: v for k, v in self.saved.items() if v is not None})
        self.files = dict(self.original)

    def publish(self, goal):
        changed = {k: v.encode('utf-8') for k, v in self.files.items() if self.original.get(k) != v}
        changed[CHECKS] = script(self.checks).encode('utf-8')
        if self.saved[ABOUT] is None:
            changed[ABOUT] = json.dumps(self.app.about, indent=1, ensure_ascii=False).encode('utf-8')
            if self.kind == 'local':
                changed.update({TEMPLATE: (SERVER % self.app.about['port']).encode(), HELP: HELPERS.encode()})
        write(self.app.folder, changed, self.saved)
        self.versions.save(goal)
        return changed

    def take(self, reply, mends=False):
        """Puts an answer into self.files and self.checks. Gives what is wrong with it."""
        wrong, files = [], dict(self.files)
        for do, given, body in parsed(reply):
            if mends and do in ('done', 'left', 'cause'):   # what he hears is about his wish, not about the last screw
                continue
            try:
                if do == 'file' or do == 'edit':
                    name = given.get('name' if do == 'file' else 'file', '').strip().removeprefix('./')
                    if name == TEMPLATE:
                        raise ValueError('is not yours, put the work into tool.py')
                    if not fits(name) or name.endswith('.py') and self.kind == 'page':
                        raise ValueError('is no file that this app may have')
                    if do == 'edit':
                        old, new = inner(body, 'old'), inner(body, 'new')
                        if old is None or new is None or not old.strip():
                            raise ValueError('needs <old> and <new>')
                        if name not in files:
                            raise ValueError('is not there')
                        body = edited(files[name], old, new)
                    else:
                        body = re.sub(r'^[ \t]*\n', '', body).rstrip() + '\n'
                    if len(body) > MOST:
                        raise ValueError('is too long')
                    files[name] = body
                elif do == 'check' and (name := ' '.join(given.get('name', '').replace(']', '').replace('[', '').split())[:60]):
                    if good := apptour.valid(body):
                        self.checks[name] = good
                elif do == 'drop':
                    self.checks.pop(given.get('check', ''), None)
                elif do in ('done', 'left', 'cause'):
                    text = ' '.join(re.sub(r'[`*#]+', '', body).split())
                    if do == 'done':
                        self.said = first(text)
                    elif do == 'cause':
                        self.cause = text[:300]
                    elif text and not re.fullmatch(r'(?i)(?:nothing|none|empty|n/?a)[.\w ]{0,20}', text):
                        self.left = text[:600]
            except ValueError as e:
                wrong.append(f"{given.get('file') or given.get('name') or do}: {e}")
        self.files = {n: tidy(n, t) for n, t in files.items()}
        return wrong + self.slips()

    @property
    def kind(self):
        return self.app.about['kind'] if self.app else (self.plan or {}).get('kind', 'page')

    def slips(self):
        """What can be seen in the text alone."""
        out = []
        if 'index.html' not in self.files:
            return ['index.html is missing']
        page = self.files['index.html']
        for name in re.findall(r'''<(?:script|link|img)\b[^>]*?(?:src|href)=["']([^"'#?]+)''', page):
            if re.match(r'(?i)(?:https?:)?//', name):
                out.append(f'index.html loads {name[:80]} from the internet, and it has to work without')
            elif not name.startswith('data:') and name.removeprefix('./') not in self.files and name.removeprefix('./') != 'data.js':
                out.append(f'index.html loads {name[:80]}, and there is no such file')
        for name, text in self.files.items():
            if privacy.secret(text) and KEYS.search(text):
                out.append(f'{name} has something in it that looks like a key or a password; take it out')
            if name.endswith(('.css', '.js', '.html')) and re.search(r'''(?i)@import|url\(\s*["']?(?:https?:)?//|\b(?:fetch|import)\(\s*["'`]https?:''', text):
                out.append(f'{name} loads something from the internet, and it has to work without')
        if self.kind == 'local' and self.app and self.saved[ABOUT] is None and 'tool.py' not in self.files and '/api/' not in ''.join(self.files.values()):
            self.app.about['kind'] = 'page'                 # it was planned with a server, and the page does it alone
        if self.kind == 'local':
            out += python_slips(self.files['tool.py']) if 'tool.py' in self.files else ['tool.py is missing']
        return out

    def save(self):
        before = listed(self.folder)
        for name in before.keys() - self.files.keys():
            inside(self.folder, name).unlink()
        write(self.folder, {n: t for n, t in self.files.items() if before.get(n) != t})
        write(self.folder, {CHECKS: script(self.checks)})
        verify(self.folder, self.saved, ('data.js',))

    # ---- the look ----
    def look(self, crawl=True, *, prior=None):
        """Uses the app as it lies in the folder. A local tool, or a replay of new checks on the earlier version, runs on a copy."""
        folder, scratch = self.folder, None
        checks = checks_of(script(self.checks if prior is None else prior))
        try:
            if self.kind == 'local' or prior is not None:
                scratch = tempfile.mkdtemp(prefix='TerpPilot-try-')
                folder = Path(scratch) / 'app'
                if prior is None:
                    shutil.copytree(self.folder, folder, ignore=shutil.ignore_patterns('.git', 'data', 'sample', '__pycache__'))
                else:
                    write(folder, self.original)
                    if self.saved['data.js'] is not None:
                        write(folder, {'data.js': self.saved['data.js']})
                if self.kind == 'local':
                    write(folder, {TEMPLATE: SERVER % self.app.about['port'], HELP: HELPERS})
            preview = projectrun.Preview(started(folder, self.kind), alone=True)
            try:
                preview.start(self.stopped)
                got = apptour.tour(preview, checks, self.stopped, crawl=crawl and self.kind == 'page')
            except projectrun.BadStart as e:
                got = apptour.Tour(broken=[f'the app does not start: {(preview.running.text(1500) if preview.running else "") or e}'])
            finally:
                preview.close()
        finally:
            scratch and shutil.rmtree(scratch, ignore_errors=True)
        self.actor.check()
        if prior is None:
            self.seen = got
        return got

    def late(self):
        return clock() - self.began > SOON


def base64_of(png):
    import base64
    return base64.b64encode(png).decode('ascii')


KEYS = re.compile(r'''(?i)\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|xox[abp]-[\w-]{10,}|AKIA[0-9A-Z]{12,}|[MN][\w-]{23,}\.[\w-]{6}\.[\w-]{27,})|(?:api[_-]?key|secret|token|password)\w*["']?\s*[:=]\s*["'][^"'\s]{12,}["']''')


def tidy(name, text):
    """What needs no writer to be right: no capitals by style, and what is hidden stays hidden."""
    if name.endswith(('.css', '.html')):
        text = re.sub(r'(?i)[ \t]*text-transform\s*:\s*uppercase\s*(?:!important)?\s*;?[ \t]*\n?', '', text)
    if name == 'style.css' and '[hidden]' not in text:
        text = '[hidden] { display: none !important; }\n' + text
    return text


def started(folder, kind):
    """How this app is started: the page by our own small server, tool.py by app.py. No command comes from what was written."""
    file = folder / (TEMPLATE if kind == 'local' else 'index.html')
    if not file.is_file():
        raise projectrun.BadStart(f'{file.name} is missing.')
    info = file.stat()
    stamp = info.st_ino, info.st_size, info.st_mtime_ns
    if kind == 'page':
        return projectrun.Plan(file, 'web page', (), stamp)
    exe = projectrun.own_python()
    if not exe:
        raise projectrun.missing('Python')
    return projectrun.Plan(file, 'Python app', (exe, TEMPLATE), stamp)


def port_for(folder):
    """Always the same for one app: his browser keeps what he put in under that address."""
    from playtest import listens
    first = 41000 + zlib.crc32(folder.name.encode()) % 7000
    taken = {about['port'] for f in (folder.parent.iterdir() if folder.parent.is_dir() else ()) if f != folder and (about := read(f))}
    return next((p for p in range(first, first + 500) if p not in taken and not listens(p)), first)


# ---- his tables -----------------------------------------------------------------------------------------------
def tables(goal):
    """Only a named input. A request to support CSV or to write one never selects a file on his disk."""
    import workers
    if not re.search(r'(?i)\.csv\b', goal):
        return []
    places = ('Downloads', 'Documents', 'Desktop')
    named = [name for name in places if re.search(rf'(?i)\b{name}\b', goal.split('\nHe answered: ')[-1])]
    found = []
    for name in named or places:
        try:
            for f in workers.place(name).iterdir():
                if f.suffix.lower() != '.csv' or not re.search(rf'(?i)(?<![\w.-]){re.escape(f.name)}\b', goal):
                    continue
                if not re.search(rf'(?i)\b(?:from|using|reads?|loads?|imports?|opens?|shows?|sorts?|plots?|displays?|analy[sz]es?|charts?|summari[sz]es?)\s+(?:(?:my|the|our|file|table|data|in|called)\s+)*["“\']?{re.escape(f.name)}\b', goal):
                    continue
                if projectrun.local(f) and f.is_file() and f.stat().st_size <= 3_000_000 and not playtest.SECRET.search(f.name) and not privacy.names.hides(title=f.name):
                    found.append(f)
        except (OSError, Trouble):
            continue
    return found


def table(path, was):
    """(whole text, what the writer is told of it). Only open the named file after the card."""
    if not projectrun.local(path):
        raise Trouble('The table changed, so I left it alone.')
    with path.open('rb') as stream:
        now = os.fstat(stream.fileno())
        if not os.path.samestat(was, now) or (was.st_size, was.st_mtime_ns) != (now.st_size, now.st_mtime_ns):
            raise Trouble('The table changed, so I left it alone.')
        raw = stream.read(was.st_size)
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp1252', 'replace')
    try:
        kind = csv.Sniffer().sniff(text[:5000], ',;\t|')
        mark = kind.delimiter
    except csv.Error:
        mark = ','
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=mark) if any(r)]
    told = [f'{path.name}: {max(0, len(rows) - 1)} rows, separated by {mark!r}.', *(mark.join(r)[:300] for r in rows[:9])]
    for n, head in enumerate(rows[0][:20] if rows else ()):
        some = [r[n].strip() for r in rows[1:] if len(r) > n]
        kinds = sorted(set(some))
        told.append(f'{head!r}: ' + (f'{len(kinds)} different values: {", ".join(kinds[:14])}' if len(kinds) <= 14 else f'{len(kinds)} different values, from {kinds[0][:30]!r} to {kinds[-1][:30]!r}') + (f'; {some.count("")} are empty' if '' in some else ''))
    return text, '\n'.join(told)


# ---- from the wish to the first look ----------------------------------------------------------------------------
class Asks(Exception):
    """The one question."""


def plan(job, answered):
    """What will be built, before he is asked for his yes."""
    rows = tables(job.wish)
    if len(rows) > 1:
        if answered:
            raise Trouble('I could not tell which table to use. Name the file and its folder.')
        raise Asks('Which table should it show: ' + ' or '.join(f'{f.name} in {f.parent.name}' for f in rows[:3]) + '?')
    source = rows[0] if rows else None
    identity = source.stat() if source else None
    reply = job.ask(f'{PLAN}\nHis wish: {job.wish}', owner=job.planner)
    try:
        got = json.loads(re.search(r'\{.*\}', reply, re.S)[0])
        if not isinstance(got, dict):
            raise ValueError
    except (TypeError, ValueError):
        got = {}
    text = lambda k, most: ' '.join(str(got.get(k) or '').split())[:most]
    out = dict(name=text('name', 40), kind='local' if got.get('kind') == 'local' and not source else 'page', idea=text('idea', 400), layout=text('layout', 400), sample=text('sample', 300),
               type=got.get('type') if got.get('type') in STACKS else 'plain', must=[' '.join(str(x).split())[:160] for x in got.get('must') or () if str(x).strip()][:8] if isinstance(got.get('must'), list) else [], source=source, identity=identity, table=None, **colours(got, job.wish))
    out['name'] = re.sub(r'[^\w &\'’.-]', '', out['name']).strip(' .-') or 'My App'
    if not answered and not source and (question := text('ask', 200)).endswith('?'):
        raise Asks(question)
    return out


def writer_text(job):
    p = job.plan
    out = [f'You write one small app, whole and finished, from his wish.\nHis wish, word for word: {job.wish}', f'''The plan:
name: {p['name']}
idea: {p['idea']}
layout: {p['layout']}
content from the start: {p['sample']}
colours: --paper: {p['paper']}; --ink: {p['ink']}; --accent: {p['accent']}; --on-accent: {p['on']} (text on the accent)
font-family: {STACKS[p['type']]}
he has to find in it: {'; '.join(p['must']) or 'what he asked for'}''', RULES]
    if p['kind'] == 'local':
        out.append(LOCAL)
    if p['table']:
        out.append(f'''His table: data.js is there already (not yours, load it before app.js). It sets window.TABLE_NAME and window.TABLE_TEXT, the whole file as text. Read it in app.js with a parser that knows quotes and this separator, and work every number out from it. Never copy rows into your code.
Cope with empty and broken cells and count them in a quiet line. Offer a button "Open another CSV" with a file field. Charts are drawn by you as inline SVG, with axes that are labelled.
{p['table'][1]}''')
    return '\n\n'.join(out)


def agent_text(job, body):
    """The same order for a coding agent, which writes the files itself."""
    names = 'index.html, style.css, app.js' + (' and tool.py' if job.kind == 'local' else '')
    return (f'{body}\n\nWork only in this folder: {job.folder}\nWrite the files there yourself ({names}). Do not install anything, do not commit, push, publish or start anything: I run it, look at it in a browser and come back with what I see.\n'
            f'Write the checks into {CHECKS}, two to four of them, the main one first. Each begins with its name in square brackets on a line of its own, then one step per line:\n[add a habit]\n{apptour.STEPS}\n'
            'Each check starts with an empty memory. Texts in a check stand exactly as they do in the page. Leave out what cannot be known beforehand.\n'
            'End with one short plain sentence for somebody who cannot program: what is there or different now, and what you left out or invented. No file names, nothing about code.\n')


def agent_for(job, goal):
    """The coding agent on this PC that can work in a folder without a window, or ''. The one he names has to be there."""
    import accounts
    loop = job.loop
    if not loop:
        return ''
    want = loop.named(dict(text=goal, who=''))
    for who in [want] if want else [k for k in playtest.HEADLESS if k not in loop.out]:
        if who in playtest.HEADLESS and accounts.find(playtest.HEADLESS[who][1]):
            return who
    if want:
        raise Trouble(f"I found no {playtest.HEADLESS[want][0] if want in playtest.HEADLESS else want} on this PC. Say it without the name and I write it myself.")
    return ''


def hand_over(job, text, wish_, mends=False):
    """Lets the agent work in the folder. The words come back, the files are read from the disk."""
    loop, folder = job.loop, job.folder
    own = loop.home / f"job-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
    own.mkdir(parents=True)
    work = playtest.Job(own, playtest.Place(str(folder)), wish_)
    work.who, work.text = job.agent, text
    work.ask.write_text(text, 'utf-8', newline='\n')
    if job.seen and job.seen.pictures.get('desktop'):
        work.pic = own / 'before.png'
        work.pic.write_bytes(apptour.sheet([job.seen.pictures[k] for k in ('desktop', 'phone') if k in job.seen.pictures]))
    slip = []

    def go():
        try:
            loop.alone(work)
        except Exception as e:
            slip.append(e)
    hand = threading.Thread(target=go, daemon=True)
    hand.start()
    try:
        while hand.is_alive():
            hand.join(.2)
            job.actor.check()
    except BaseException:
        work.gone.set()
        hand.join(5)
        raise
    job.calls += 1
    before = job.files
    if slip and job.agent in loop.out and not isinstance(slip[0], pc.Declined):
        job.say(f'{work.called} cannot write now, so your brain does.')
        job.agent = ''
        return None
    if slip:
        raise slip[0] if isinstance(slip[0], Trouble) else Trouble(f'{work.called} broke off')
    job.files = listed(folder)
    if job.original.keys() - job.files.keys():
        raise Trouble('The writer removed an existing file, so I left the app alone.')
    if any(not fits(name) or name.endswith('.py') and job.kind == 'page' for name in job.files.keys() - before.keys()):
        raise Trouble('The writer added a file that does not belong to the app.')
    try:
        text = (folder / CHECKS).read_text('utf-8') if projectrun.local(folder / CHECKS) else ''
    except OSError:
        text = ''
    job.checks = {n: '\n'.join(x.strip() for x in body.strip().splitlines()) for n, body in re.findall(r'(?ms)^\[(.+?)\]\s*\n(.*?)(?=^\[|\Z)', text)}
    job.checks = {n: good for n, body in job.checks.items() if (good := apptour.valid(body))}
    wrote = job.files != before
    if not mends or not job.said or job.idle and wrote:         # what it said before it had written anything is not true any more
        job.said = first(work.answer)
        job.idle = not wrote
    return job.slips()


def first(text):
    text = ' '.join(re.sub(r'[`*#]+', '', str(text)).split())
    return (re.match(r'.{0,260}?[.!?](?= |$)', text) or [text[:260]])[0]


LOOK = '''You see an app that was just made for him: the page on a desktop (left) and on a phone (right){used}. His wish: {wish}
{change}What the page says: {words}
Name only what is really wrong with it as it stands, at most three things, the worst first: something he asked for that is not there, text that overlaps, is cut off or cannot be read, a broken or empty drawing, controls that lie on each other, a large area that is empty by mistake, made-up filler, or a look that every generated page has.
The pictures end where they are cut, often in the middle of a long page: what is cut at their lower edge is never a fault. Say it in plain words, without speaking of the pictures. Do not praise, do not propose extras, do not repeat what is a matter of taste. Answer with JSON only: {{"wrong": ["what and where, with the words that stand there"]}}, and {{"wrong": []}} when it is fine.'''


def eyes(job, change='', before=None):
    """What somebody sees who did not write it. Gives [] also where the brain has no eyes: then that is said at the end."""
    seen = job.seen
    pictures = [seen.pictures[k] for k in ('desktop', 'phone') if k in seen.pictures]
    if not pictures or not job.sees:
        return []
    used = seen.pictures.get('used')
    text = LOOK.format(used=', and further right the desktop after the first check has used it' if used and not before else '', wish=job.app.about['wish'][:600] if change else job.wish[:900], change=change, words=privacy.sure(seen.words)[:1500])
    try:
        reply = job.ask(text, apptour.sheet([before] * bool(before) + pictures + [used] * bool(used and not before)), owner=job.viewer)
        got = json.loads(re.search(r'\{.*\}', reply, re.S)[0]).get('wrong')
    except (Trouble, TypeError, ValueError, AttributeError):
        return []
    return [' '.join(str(x).split())[:300] for x in got if str(x).strip()][:3] if isinstance(got, list) else []


def proven(job):
    """Check each part against the files that ran and the browser's observations, never the writer's verdict."""
    import wholeproof
    tour = job.seen
    if not tour or not tour.good or not tour.ran or tour.checks.keys() != job.checks.keys():
        return 'I could not see the page and run all its checks.'
    before, after = job.original, job.files
    if before and (not job.first or before == after):
        return 'I could not see the change on the page.'
    if job.first and job.first.good and tour.traits == job.first.traits and tour.words == job.first.words:
        # A change such as keeping a note after a reload need not show on the first screen.
        # Only count it if a check actually distinguishes the two versions.
        changed = {k: v for k, v in job.checks.items() if v != job.previous.get(k)}
        prior = changed and job.look(crawl=False, prior=changed)
        if not prior or prior.broken or not any(prior.checks.values()):
            return 'I could not see the change on the page.'
    was = {**before, CHECKS: script(job.previous)}
    now = {**after, CHECKS: script(job.checks)}
    names = {n: 'new' if n not in was else 'gone' if n not in now else 'changed' for n in was.keys() | now.keys() if was.get(n) != now.get(n)}
    told = sentence(job.cause) if job.cause else sentence(heard(job.said, 260))
    evidence = wholeproof.Evidence(job.folder, wholeproof.his(job.goal, job.added), names, was.get, now.get, before=job.first, after=tour, tested=True, told=told)
    facts = [f'=== In the browser, at 1280, 768 and 360 pixels. The checks in {CHECKS} all passed. ===',
             tour.words, json.dumps(tour.traits, ensure_ascii=False), f'=== {CHECKS} ===', now[CHECKS]]
    if job.first:
        facts.extend(['=== Before ===', job.first.words, json.dumps(job.first.traits, ensure_ascii=False), past_text(job.app)])
    facts.extend(['=== Changes, + is new ===', difference(was, now, 0)[:24000]])
    pictures = [tour.pictures['desktop'], tour.pictures['phone']]
    if job.first and job.first.pictures.get('desktop'):
        pictures.insert(0, job.first.pictures['desktop'])
        facts.append('The leftmost picture is before the change. The other two are now.')
    elif tour.pictures.get('used'):
        pictures.append(tour.pictures['used'])
        facts.append('The rightmost picture is after the first check.')
    picture = apptour.sheet(pictures) if job.sees else None

    def look(act, given, body):
        # Only the public app files already in this job. Never follow a path or run a pattern supplied by the page.
        if act == 'read':
            return now.get(body.strip(), 'No such file')[:40000]
        return '\n'.join(f'{n}: {line}' for n, text in now.items() for line in text.splitlines() if body.strip().casefold() in line.casefold())[:40000]

    owner = object()
    try:
        missing, untested, unsure = wholeproof.judge(lambda text: job.ask(text, picture, owner), look, evidence, privacy.sure('\n'.join(facts)), told)
    except pc.Declined:
        raise
    except Trouble:
        return 'I could not check every part of your request.'
    finally:
        job.host.forget(owner, finished=True)
    if issue := missing or untested or unsure:
        return 'I could not verify ' + issue[0]
    return ''


def mend(job, faults, rounds=3, change='', before=None):
    """Saves, looks, and sends back what does not hold, until nothing is left or it takes too long. Gives (does it work, what is left of the looks)."""
    looked, best, wrong = False, None, faults
    title = job.added[-1] if job.added else job.goal
    for n in range(rounds + 1):
        if not wrong:
            job.save()
            seen = job.look()
            if seen is None:
                return None, []
            broken = [*seen.broken, *(f'The check "{k}" fails at {v}' for k, v in seen.checks.items() if v)]
            if not job.checks:
                broken.append('there is no check yet; write two that prove what he asked for')
            looks = list(seen.looks)
            if missing := gone(job, seen):
                broken.append(missing)
            broken += unlike(job, seen) if change else []
            if not looked and not broken and not (job.late() and n):
                job.say('It runs. Now I look at it.' if not change else 'Now I look at it again.')
                looks += eyes(job, change, before)
                looked = True
            state = len(broken), len(looks), dict(job.files), dict(job.checks), job.said, looks, broken, seen
            if best is None or state[:2] <= best[:2]:
                best = state
            if more := job.news():
                looks.insert(0, f'He just added: "{more}". Do that as well')
                looked, best, title = False, None, job.wish
            wrong = [*broken, *looks]
        if not wrong or n >= rounds or best and not best[0] and (job.late() or n >= 2):
            break
        anew = ' You had two tries with small edits. Now write the files that this is about whole, with <file>, and see that every id and name that one file uses is there in the other.' if n >= 2 else ''
        text = (f'What he wants, and what has to stay so: {title}\n' * bool(change) + 'This was seen when the app was used. Mend the cause of each point and change nothing else.' + anew + ' A check is only wrong itself when it looks for a text that the page rightly does not have.\n- ' + '\n- '.join(wrong[:9]))
        if job.agent:
            wrong = hand_over(job, agent_text(job, f'{job.wish}\n\n{text}'), title, mends=True)
        if not job.agent:
            wrong = job.take(job.ask(f'{text}\n\n{files_text(job)}\n\n{EDITS}'), mends=True)
    if best is None:
        return False, wrong
    if (best[2], best[3]) != (job.files, job.checks):       # an earlier one was better
        job.files, job.checks = dict(best[2]), dict(best[3])
        job.save()
    job.said, job.seen = best[4] or job.said, best[7]       # what is told and noted is of the version that stays
    if best[0]:
        return False, best[6]
    if flaw := next((x for x in best[5] if re.search(r'cut off|scrolls sideways|zoom[s ] out|slider |contrast |resolves to Times|pieces are letters', x)), None):
        return False, [flaw]
    if issue := proven(job):
        return False, [issue]
    if job.news():
        return False, ['I heard a further change after the last check.']
    return True, best[5]


def gone(job, seen):
    """A control that was there before a change and is not any more, although he said nothing of it."""
    was, now = job.was, seen.traits.get('controls')
    if not was or now is None:
        return ''
    flat = lambda x: re.sub(r'\W+', ' ', x.casefold()).strip()
    have = {flat(x) for x in now}
    lost = [x for x in was if flat(x) and flat(x) not in have and not re.search(r'\d', x)]
    if not lost or re.search(r'(?i)\b(?:remove|rid|drop|without|hide|delete|rename|call|instead|replace|simpler|swap|text|word|say|label|translate|language|lose)\b', job.wish):
        return ''
    return 'since this change these controls are not on the first screen any more, and he did not ask for that: ' + ', '.join(f'"{x}"' for x in lost[:4])


SIZE = re.compile(r'(?i)\b(?P<up>bigger|larger|huge|taller|wider)|\b(?P<down>smaller|tinier|less big|too (?:big|large|huge))\b|\btoo (?:small|tiny|little)\b')
COLOUR = re.compile(r"(?i)\b(?:colou?r\w*|dark(?:er)?|light(?:er)?|bright(?:er)?|pale|theme|white|black|gr[ea]y|red|green|blue|yellow|orange|pink|purple|violet|brown|beige|cream|teal|turquoise|navy|gold(?:en)?|silver|background|contrast|harsh|style|design|look(?:s)?|prettier|nicer|night|mode)\b")
OLD = re.compile(r'(?i)\b(?:old|previous|earlier|original|first|before|back)\b')


def painted(a, b):
    """What has another colour now."""
    nums = lambda c: [float(x) for x in re.findall(r'[\d.]+', c)[:3]]
    far = lambda x, y: x != y and (not nums(x) or not nums(y) or sum(abs(p - q) for p, q in zip(nums(x), nums(y))) > 8)
    return [k for k, x, y in (('the background', a['paper'], b['paper']), ('the text', a['ink'], b['ink']), ('the heading', a['head'], b['head']), ('the buttons', a['button']['colour'], b['button']['colour'])) if far(x, y)]


def shades(t):
    return f"background {t['paper']}, text {t['ink']}, heading {t['head']}, buttons {t['button']['colour']}"


def unlike(job, seen):
    """What can be measured of a change: is it there, and is nothing painted that he did not speak of?"""
    was, now, said = job.then, seen.traits, ' '.join([job.goal, *job.added])
    if not was or not now:
        return []
    out, moved = [], painted(was, now)
    old = next((t for t in reversed(job.app.states[:-1]) if painted(t, was)), None) if OLD.search(said) and COLOUR.search(said) else None
    if old and re.search(r'(?i)\b(?:old|previous|original|first|back|before)\b[^.!?]{0,40}\b(?:background|theme|colou?r|one|white|black|dark|light|how it was|way it was)|\b(?:background|theme|colou?r)[^.!?]{0,30}\bbefore\b|\bback\b', said):
        if painted(old, now):
            out.append(f'he wants the old colours back. They were {shades(old)}. Now they are {shades(now)}. Take them from the earlier changes')
    elif moved and not COLOUR.search(said):
        out.append(f"{' and '.join(moved)} got another colour, and he did not ask for that. Before: {shades(was)}. Now: {shades(now)}")
    if not old and re.search(r'(?i)\bbackground\b', said) and re.search(r'(?i)\b(?:black|gr[ea]y|red|green|blue|yellow|orange|pink|purple|brown|beige|cream|teal|white|dark\w*|light\w*|colou?r)\b', said) and 'the background' not in moved:
        out.append(f"he speaks of the background, and behind the whole page it is still {now['paper']}")
    if m := SIZE.search(said):
        both = 'buttons' if re.search(r'(?i)\bbuttons?\b', said) else 'lines' if re.search(r'(?i)\b(?:text|writing|letters?|font|words|read)\b', said) else ''
        size = lambda x: x[1] * 10 + x[2] if isinstance(x, list) else x
        pairs = [(size(was[both][k]), size(now[both][k])) for k in was[both] if k in now[both]] if both else []
        if re.search(r'(?i)\b(?:keep|leave|retain|preserve)\b[^.!?,;]{0,40}$', said[:m.start()]):
            if any(a != b for a, b in pairs):
                out.append(f'he asked to keep the size of the {both}, not to change it again')
            return out
        grew = sum((b < a * .97) if m['down'] else (b > a * 1.05) for a, b in pairs)
        if pairs and grew < max(1, len(pairs) * .4):
            out.append(f"he wants the {'text' if both == 'lines' else both} {'smaller' if m['down'] else 'bigger'}, and only {grew} of {len(pairs)} are. Width, height and text size now: {json.dumps(dict(list(now[both].items())[:8]), ensure_ascii=False)}")
    return out


def files_text(job):
    return 'The files as they are now:\n' + '\n'.join(f'<file name="{n}">\n{t}</file>' for n, t in job.files.items()) + '\n\nThe checks:\n' + '\n'.join(f'<check name="{n}">\n{t}\n</check>' for n, t in job.checks.items())


def open_it(job_or_host, app, actor=None):
    """Starts it at its own address and shows it in his browser. Gives '' or why he does not see it."""
    host = getattr(job_or_host, 'host', job_or_host)
    stopped = (lambda: job_or_host.stopped()) if hasattr(job_or_host, 'stopped') else lambda: False
    from pilot import Stop
    now = started(app.folder, app.about['kind'])
    if app.preview and (not app.preview.ready() or app.about['kind'] == 'local' and app.stamp != stamp(app)):
        app.preview.close()
        app.preview = None
    if not app.preview:
        if playtest.listens(app.about['port']):
            raise Trouble(f"Another program uses the address of {app.name} right now (port {app.about['port']}). Close that one and say open {app.name}.")
        preview = projectrun.Preview(now, alone=True)
        preview.port = app.about['port']
        try:
            preview.start(stopped)
        except BaseException:
            preview.close()
            raise
        app.preview, app.stamp = preview, stamp(app)
    front = getattr(getattr(host, 'terppilot', None), 'window', None)
    try:                                                    # in the tab that he looks at, when that is the app
        page = host.desktop.go(app.url, **(dict(current=front) if str(getattr(front, 'url', '') or '').startswith(app.url) else {}))
    except (RuntimeError, Stop):
        return 'I could not open the browser'
    address = re.split(r'[?#]', str(getattr(page, 'url', '')), maxsplit=1)[0]
    if getattr(page, 'failed', False) or address not in (app.url, app.url + 'index.html'):
        return 'I could not see its tab in the browser'
    app.window = page.at['window_id'] if getattr(page, 'at', None) else None
    if loop := getattr(host, 'addons', {}).get('playtest'):
        loop.ports[app.about['port']] = str(app.folder)
        loop.touch(playtest.Place(str(app.folder), 'web', app.window or 0, url=app.url))
    return ''


def stamp(app):
    return hashlib.sha256(''.join(listed(app.folder).values()).encode()).hexdigest()


def heard(text, most=160):
    """One or two sentences that he can listen to: without those about files and code, and never cut inside a word."""
    rows = [x for x in re.split(r'(?<=[.!?;])\s+', text) if not re.search(r'(?i)\w\.(?:js|html?|css|py|json)\b|\b(?:the plan|your plan|localstorage|javascript|css|svg|viewport|screenshots?|variables?|markup|(?:re)?renders?|padding|(?:left|right|middle|first|second) (?:image|picture))\b|--\w|#[0-9a-f]{6}\b', x)]
    out = ''
    for x in rows:
        if out and len(out) + len(x) > most:
            break
        out = f'{out} {x}'.strip()
    if len(out) > most * 1.5:
        out = out[:most].rsplit(' ', 1)[0].rstrip(',;:') + ' and more'
    return out.rstrip(';')


def trouble(text):
    """What does not work, without the steps of the check."""
    if m := re.match(r'(?i)the check "(.+?)" fails', text):
        return f'this does not work: {m[1]}'
    if m := re.match(r'(\w*Error\b[^(]{0,120})', text):
        return f'the page has an error in it, {m[1].strip()}'
    return heard(text) or 'something in it is broken'


def spoken_list(rows):
    rows = [r.strip(' .') for r in rows]
    return rows[0] if len(rows) == 1 else ', '.join(rows[:-1]) + ' and ' + rows[-1] if rows else ''


def sentence(text):
    text = text.strip()
    return text and text[:1].upper() + text[1:] + ('' if text.endswith(('.', '!', '?')) else '.')


def remember(host, app):
    """Also for "where was I" and "run my last project"."""
    mind = memory(host)
    mind.last, app.at = app, time.time()
    mind.apps[os.path.normcase(str(app.folder))] = app
    projects = getattr(getattr(host, 'addons', {}).get('agents'), 'projects', None)
    if projects:
        info = app.folder.stat()
        with projects.owner.lock:
            projects.last = dict(name=app.folder.name, device=info.st_dev, inode=info.st_ino, at=time.time(), app='newapp')
            projects.pending = projects.failure = None


def card(job, folder):
    p, who = job.plan, playtest.HEADLESS[job.agent][0] if job.agent else 'your brain'
    out = [f'A new folder: {folder}', f'"{job.goal}"', f"{who[:1].upper() + who[1:]} writes it{', or your brain if that cannot' if job.agent else ''}. It gets your words, the files of this app and pictures of its page"]
    if p['source']:
        out.append(f"A copy of {p['source']} goes into the folder. The writer and your brain can see the whole table")
    out.append("It runs on this PC only, at 127.0.0.1, and opens in your browser. It needs no packages and nothing from the internet")
    if p['kind'] == 'local':
        out.append(f'It is started with: python {TEMPLATE}, now and after each change. That runs what was written for it: only work on files that you point it to, no other programs, no network, no deleting')
    out.append('I keep every version with Git in that folder. What you want different afterwards I change right away. Say undo that to take it back')
    return out


def make(actor, goal, correction=None, answered=False):
    """(status, words, calls) of a new app."""
    from projectstart import folder_for, name as slug_of
    job = Job(actor, goal, correction)
    job.planner, job.viewer = object(), object()
    try:
        job.agent = agent_for(job, goal)
        try:
            job.plan = plan(job, answered)
        except Asks as e:
            job.mind.waits = dict(at=time.time(), question=str(e), goal=job.wish)
            return 'ask', str(e), job.calls
        slug = slug_of('called ' + job.plan['name'])
        folder = folder_for(slug)
        for n in range(2, 1000):
            if not os.path.lexists(folder):
                break
            folder = folder.with_name(f'{slug}-{n}')
        if privacy.names.hides(title=folder.name):
            raise Trouble('That name is on your private list, so I made nothing.')
        if not job.host.approve(f"Make {job.plan['name']} for you?", job.plan['name'], many=card(job, folder)):
            return 'declined', 'Then I made nothing.', job.calls
        actor.check()
        if source := job.plan['source']:
            job.plan['table'] = table(source, job.plan['identity'])
        if os.path.lexists(folder) or folder_for(folder.name) != folder:
            raise Trouble('The project folder changed. I made nothing.')
        folder.mkdir(parents=True, exist_ok=False)
        about = dict(name=job.plan['name'], wish=goal, kind=job.plan['kind'], port=port_for(folder), made=time.strftime('%Y-%m-%d'), by=job.agent or 'brain',
                     colours={k: job.plan[k] for k in ('paper', 'ink', 'accent')})
        job.app = Made(folder, about)
        write(folder, {'.gitignore': 'node_modules/\n__pycache__/\n.env\ndata/\nsample/\n'}, {})
        if job.plan['table']:
            write(folder, {'data.js': f"window.TABLE_NAME = {json.dumps(job.plan['source'].name)};\nwindow.TABLE_TEXT = {json.dumps(job.plan['table'][0])};\n"}, {})
        job.draft()
        if job.original or any(job.saved[n] is not None for n in (ABOUT, CHECKS, TEMPLATE, HELP, OWN + '/checks.txt')):
            raise Trouble('The project folder changed. I left it alone.')
        if about['kind'] == 'local':
            write(job.folder, {TEMPLATE: SERVER % about['port'], HELP: HELPERS})
        job.versions = Versions(folder)
        try:
            kept = job.versions.begin() and job.versions.save('Start: ' + goal)
            job.mind.agreed.add(os.path.normcase(str(folder)))
            job.say(f"I {'have ' + playtest.HEADLESS[job.agent][0] + ' write' if job.agent else 'write'} {job.plan['name']} now. You can look at it in a minute or two.")
            text = writer_text(job)
            if job.agent:
                wrong = hand_over(job, agent_text(job, text), goal)
            if not job.agent:                               # there is none, or it could not
                wrong = job.take(job.ask(f'{text}\n\n{ANSWER}'))
            if job.news():
                wrong.insert(0, f'He just added: "{job.added[-1]}". Do that as well')
            works, rest = mend(job, wrong)
            return ended(job, works, rest, kept)
        finally:
            job.versions.close()
    finally:
        if job.folder:
            shutil.rmtree(job.folder, ignore_errors=True)
        for owner in (job, job.planner, job.viewer):
            actor.host.forget(owner, finished=True)


def ended(job, works, rest, kept):
    """Opens it and says how it is, no better than it was seen."""
    app, seen = job.app, job.seen
    if 'index.html' not in job.files:
        return 'fail', f'I did not get {app.name} written. The folder {app.folder.name} in Projects has only the start of it. Say it once more and I try again.', job.calls
    job.publish(job.wish)
    hidden = open_it(job, app)
    remember(job.host, app)
    if seen and seen.traits:
        app.states = [seen.traits]
    job.actor.past.add('files', f'I made {app.name} in {app.folder}. That stays until you delete the folder')
    if hidden:
        return 'unproven', f'{app.name} is written, but {hidden}. Its address is {app.url}', job.calls
    if listed(app.folder) != job.files:
        return 'unproven', 'The app changed after I checked it.', job.calls
    if works is None:
        return 'unproven', f'{app.name} is written and starts, but I found no browser here to try it in, so I cannot say that it works.', job.calls
    left = f' Left out or made up: {sentence(heard(job.left))}' if heard(job.left) else ''
    where = '' if kept else ' There is no Git on this PC, so only undo goes back.'
    job.say(f'It lies in {app.folder}')
    if not works:
        return 'unproven', f"{app.name} opens, but it is not right yet: {sentence(trouble(rest[0])) if rest else 'I could not try it to the end.'}{left}{where} Say fix it and I go on.", job.calls
    tried = f'its {len(seen.checks)} checks pass' if len(seen.checks) > 1 else 'its check passes'
    flaw = f' Not mended yet: {sentence(heard(rest[0]))}' if rest and heard(rest[0]) else ' How it looks is not quite right everywhere yet.' if rest else ''
    blind = '' if job.sees else ' Your brain cannot see pictures, so I only measured how it looks.'
    return 'done', f"{app.name} is ready and open. {sentence(heard(job.said))} I tried it at desktop, tablet and phone size, and {tried}.{flaw}{left}{blind}{where} Say what should be different.", job.calls


# ---- "bigger buttons", "no, the old colour", "why does it not work" --------------------------------------------------
TELL = '''You change one small app that you made for him. {what}
Rules that still hold:
{rules}
Change exactly what he asks and nothing else: all other texts, colours, sizes, controls and what he has saved in it stay as they are. When something stored gets another form, what is stored already must still be read.
"The background" is the whole page behind everything, also when he names its colour of now wrongly; "the buttons" are all of them.
If he asks for a colour or a size that it has already more or less, he does not see it: make it clearly stronger or bigger, and never tell him that it is so already.
If he means something that was so before ("the old colour", "like it was"), take exactly the values from the earlier changes below, and leave the later changes that he does not mean.
If it is so already as he wants it, change nothing, say so in <done>, and add a <check> that proves it unless one does.
If these words are not about the app itself but about using it or about something else on his PC, answer only <use/>.'''
WHY = '''He says that something about the app is wrong. Below stands what was seen when it was used just now, and what has changed in the files since the last version.
Find the cause in the files. Then mend it with the smallest edit and tell him the cause in <cause>one or two short plain sentences: what was broken and why</cause>.
If nothing is wrong that you can see, change nothing, write no <cause>, and say in <done> what was tried and works, and ask him what he pressed.'''


def past_text(app):
    out = []
    for said, diff in app.past[-6:]:
        out.append(f'--- He said: {said}\n{diff[:5000]}')
    return '=== The earlier changes, the oldest first (- was before, + came instead) ===\n' + '\n'.join(out) if out else ''


def history(app):
    """After a restart the earlier changes are read from Git."""
    if app.past or not (app.folder / '.git').is_dir():
        return
    v = Versions(app.folder)
    try:
        if v.git:
            log = v.run('log', '--reverse', '-7', '--format=%x00%s', '-p', '--unified=1', '--', '.', ':(exclude).terppilot').raw.decode('utf-8', 'replace')
            rows = [x.split('\n', 1) for x in log.split('\0') if x.strip()]
            app.past = [(r[0], privacy.sure(r[1])[:5000]) for r in rows if len(r) > 1 and not r[0].startswith('Start: ') and 'new file mode' not in r[1][:300]]
    except (RuntimeError, OSError):
        pass
    finally:
        v.close()


def change(actor, app, goal, correction=None):
    """(status, words, calls) of a change, or None when his words are not about the app itself."""
    job = Job(actor, goal, correction)
    job.viewer, job.app = object(), app
    key, host = os.path.normcase(str(app.folder)), actor.host
    job.versions = Versions(app.folder)
    try:
        about = read(app.folder)
        if not about:
            raise Trouble(f'The folder of {app.name} is gone or was changed. I left it alone.')
        app.about = about
        if key not in job.mind.agreed:
            if not host.approve(f'Change {app.name} as you say it?', app.name, many=[str(app.folder), f'"{goal}"', 'Your brain gets the files of this app and pictures of its page. Changes go in right away; say undo that to take one back',
                                                                                    *([f'It runs again with: python {TEMPLATE}'] if about['kind'] == 'local' else [])]):
                return 'declined', 'Then it stays as it is.', 0
            job.mind.agreed.add(key)
        history(app)
        job.draft()
        before = job.original
        his = job.versions.own() and job.versions.run('status', '--porcelain', '--', '.').text
        own = job.versions.run('diff', '--unified=1', 'HEAD', '--', '.').text if his else ''
        lost = {n: t for n in (job.versions.run('ls-files', '--deleted', '-z').parts() if his else ()) if fits(n) and (t := job.versions.text(n))}
        if his:                                             # what he did there himself is kept as his, before anything is changed
            job.versions.save('Your own changes')
        try:
            path = job.folder / CHECKS
            if not path.exists():
                path = job.folder / OWN / 'checks.txt'
            job.checks = {n: '\n'.join(x.strip() for x in t.strip().splitlines()) for n, t in re.findall(r'(?ms)^\[(.+?)\]\n(.*?)(?=^\[|\Z)', path.read_text('utf-8'))} if projectrun.local(path) else {}
        except OSError:
            job.checks = {}
        wrong = bool(WRONG.search(asked(goal)))
        dead = bool(app.preview and not app.preview.ready())
        job.say(f'I look at {app.name}.')
        old_checks = dict(job.checks)
        job.previous = old_checks
        job.first = seen = job.look(crawl=wrong)
        broken = [*seen.broken, *(f'the check "{k}" fails at {v}' for k, v in seen.checks.items() if v)] if seen else []
        job.was = seen.traits.get('controls') if seen and not broken else None
        job.then = seen.traits if seen and not seen.broken else None
        if job.then and (not app.states or painted(app.states[-1], job.then)):
            app.states = [*app.states[-9:], job.then]
        shot = (seen.pictures.get('desktop') if seen else None)
        state = ['=== What was seen just now ===', *(broken or ['it starts, its checks pass and the console is quiet: ' + ', '.join(job.checks) if seen else 'it could not be used here'])]
        if dead:
            state.append('its server had ended; it is started again after this')
        if seen and seen.traits:
            t = seen.traits
            state.append(f"now: buttons {t['button']['width']} by {t['button']['height']} pixels with {t['button']['text']}px text on {t['button']['colour']}, text {t['text']}px {t['ink']} on {t['paper']}")
        if own:
            state.append('He or another program changed the files since the last version:\n' + privacy.sure(own)[:6000])
        text = '\n\n'.join(filter(None, [TELL.format(what='He wants something different.', rules=RULES + (LOCAL if about['kind'] == 'local' else '')), WHY if wrong else '', f"His first wish: {about['wish']}", past_text(app), '\n'.join(state)]))
        question = wrong and bool(re.search(r"(?i)\?\s*$|^why\b", asked(goal))) and not re.search(r'(?i)\b(?:fix|mend|repair|sort it)\b', goal)
        if lost and wrong:                                  # no need to think: it is in the last version
            job.cause = f"{spoken_list(sorted(lost))} {'was' if len(lost) == 1 else 'were'} gone from the folder, and {app.name} cannot work without {'it' if len(lost) == 1 else 'them'}"
            if question and not host.approve(f"Put {spoken_list(sorted(lost))} back in {app.name}?", app.name, many=[job.cause + '.', 'As in the last version that worked']):
                return 'answer', f'{job.cause}. I changed nothing.', 0
            job.files.update(lost)
            job.was = job.then = None
            works, rest = mend(job, [], change=f'He asked why it does not work. {job.cause}. That was put back.\n')
            return mended(job, app, before, goal, wrong, works, rest)
        order = f'What he says now, and it counts most: {goal}' + '\n(The picture shows the page twice on grey, at desktop and at phone size. The grey is not part of it.)' * bool(seen and seen.pictures)
        picture = apptour.sheet([seen.pictures[k] for k in ('desktop', 'phone') if k in seen.pictures]) if seen and seen.pictures else None
        job.agent = about.get('by') if about.get('by') in playtest.HEADLESS and job.loop and about['by'] not in job.loop.out and agent_there(about['by']) and not question else ''
        if job.agent:
            slips = hand_over(job, agent_text(job, f'{text}\n\n{order}\n\nThe checks that are there stay in {CHECKS} as they are, unless he wants that thing gone or its words are different now. Add one for what is new.' + ('\nIn your last sentence say what the cause was.' if wrong else '')), goal)
            if wrong and broken:
                job.cause = job.said
        if not job.agent:
            reply = job.ask(f'{text}\n\n{files_text(job)}\n\n{EDITS}\n{order}', picture)
            if re.search(r'<use\s*/?>', reply) and not re.search(r'<(?:edit|file)\b', reply):
                return None
            slips = job.take(reply)
        if job.files == before and not slips and not wrong and job.checks == old_checks and (not re.search(r'(?i)\b(?:already|nothing (?:to|needs?)|no change)\b', job.said) or not OLD.search(goal) and (COLOUR.search(goal) or SIZE.search(goal))):
            text = f'You changed nothing, and he asks for a change: {goal}\nMake it now. If it is so already, say so and add a check that proves it; but of a colour or a size he sees too little then, so make it clearly stronger.'
            slips = hand_over(job, agent_text(job, text), goal) if job.agent else job.take(job.ask(f'{text}\n\n{EDITS}'))
        for _ in range(2):
            if not question or not slips:
                break
            slips = job.take(job.ask('This was wrong with your answer:\n- ' + '\n- '.join(slips[:6]) + f'\n\n{files_text(job)}\n\n{EDITS}'), mends=bool(job.cause))
        if question and job.files != before:                # he asked why. What is different afterwards is his to say
            why = sentence(job.cause or job.said)
            if not host.approve(f'Mend that in {app.name}?', app.name, many=[why, *difference(before, job.files, 0).splitlines()[:200]]):
                return 'answer', f'{why} I changed nothing.', job.calls
        if job.files == before and not slips and (wrong or job.checks == old_checks):
            return same(job, app, broken, dead, wrong)
        looked = f'''He then asked for this change, and only this: {goal}
What was changed in the files:
{difference(before, job.files, 0)[:3500]}
The first picture is the desktop BEFORE the change. Say only what is wrong because of this change: it cannot be seen, or something else is different or broken now that was right before. What was so before is not wrong.
'''
        works, rest = mend(job, slips, change=looked, before=shot)
        if works is False and not broken and (job.seen and (job.seen.broken or any(v for k, v in job.seen.checks.items() if k in old_checks))):
            open_it(job, app)
            remember(host, app)
            return 'fail', f"I did not get that to work: {sentence(trouble((rest or ['it broke something else'])[0]))} {app.name} is as it was before.", job.calls
        if works is False and job.files == before:
            open_it(job, app)
            remember(host, app)
            return 'fail', f"I did not get that change written: {sentence(trouble((rest or ['my edits did not fit'])[0]))} {app.name} is as it was.", job.calls
        return mended(job, app, before, goal, wrong, works, rest)
    finally:
        if job.folder:
            shutil.rmtree(job.folder, ignore_errors=True)
        job.versions.close()
        for owner in (job, job.viewer):
            host.forget(owner, finished=True)


def mended(job, app, before, goal, wrong, works, rest):
    """Notes the change, shows it and says how it is."""
    changed = job.publish(goal)
    after = listed(app.folder)
    if after != job.files:
        return 'unproven', 'The app changed after I checked it.', job.calls
    app.past.append((goal, difference(before, after)))
    if job.seen and job.seen.traits and (not app.states or painted(app.states[-1], job.seen.traits)):
        app.states = [*app.states[-9:], job.seen.traits]
    note_undo(job, app, before, after, changed, goal)
    hidden = open_it(job, app)
    remember(job.host, app)
    done = sentence(heard(job.said, 260)) or 'I changed that.'
    if wrong and job.cause:
        done = f'{sentence(job.cause)} That is mended.' if works else sentence(job.cause)
    if hidden or listed(app.folder) != after:
        return 'unproven', f'I could not confirm the change: {hidden or "the app changed again after the checks"}.', job.calls
    if works is None:
        return 'unproven', 'I found no browser here to try it in.', job.calls
    if not works:
        return 'unproven', f"I could not confirm the change. {sentence(trouble(rest[0])) if rest else 'I could not try it to the end.'} Say fix it, or undo that.", job.calls
    left = f' Not done: {sentence(heard(job.left))}' if heard(job.left) else ''
    flaw = f' One thing is still off: {sentence(heard(rest[0]))}' if rest and heard(rest[0]) else ''
    return 'done', f"{done} I tried {app.name} again at desktop, tablet and phone size, and {'its check passes' if len(job.checks) == 1 else f'all {len(job.checks)} checks pass'}.{flaw}{left}", job.calls


def agent_there(who):
    import accounts
    return bool(accounts.find(playtest.HEADLESS[who][1]))


def same(job, app, broken, dead, wrong):
    """Nothing was changed. Why, and what is true of it."""
    hidden = open_it(job, app)
    remember(job.host, app)
    if hidden or not job.seen or not job.seen.good or not job.seen.ran or listed(app.folder) != job.files:
        return 'unproven', f'I could not verify {app.name}: {hidden or (trouble(broken[0]) if broken else "the page could not be checked")}.', job.calls
    if dead and wrong:
        return 'answer', f'{app.name} was not running any more. I started it again, and its checks pass.', job.calls
    said = sentence(job.said)
    if wrong:
        return 'ask' if said.endswith('?') else 'answer', said or f'I tried {app.name} again and it works here: {spoken_list(list(job.checks)[:4])}. What did you press?', job.calls
    return 'answer', 'I changed nothing. I could not verify that it was already as you asked.', job.calls


def note_undo(job, app, before, after, changed, goal):
    host = job.host
    previous = {n: job.saved.get(n) for n in changed}
    current = {**job.saved, **changed}

    def back():
        if listed(app.folder) != after:
            raise undo.Left(f'{app.name} was changed again since, so I left it.')
        try:
            write(app.folder, previous, current)
        except Trouble as e:
            raise undo.Left(str(e)) from e
        v = Versions(app.folder)
        try:
            v.save('Taken back: ' + goal)
        finally:
            v.close()
        app.past = [x for x in app.past if x != (goal, difference(before, after))]
        open_it(host, app)
        remember(host, app)
    job.actor.past.add('files', f'the last change of {app.name}', back)


# ---- in and out --------------------------------------------------------------------------------------------------
OPENS = re.compile(rf"(?i)^{LATER.pattern[5:]}(?:open|show me|show|start|run|launch|bring up|pull up|go back to|reopen) (?:my |the |our )?(?P<what>.{{3,60}}?)(?: (?:app|site|page|again|please))*[.!? ]*$")


def handle(actor, goal, start, desktop, correction):
    """A wish for a new app, or a change of the one of a moment ago. None for everything else."""
    host = getattr(actor, 'host', None)
    if not host or 'brain' not in dir(host) or getattr(actor, 'guest', None):
        return None
    mind, talk = memory(host), getattr(actor, 'talk', None) or ()

    def result(got):
        status, say, calls = got
        return dict(status=status, say=say, calls=calls, steps=actor.steps, quick=False, repairs=0, total_ms=round((time.perf_counter() - start) * 1000), proof=['read back'] if status == 'done' else [])
    waits, mind.waits = mind.waits, None
    if waits and time.time() - waits['at'] < 600 and not wish(goal, actor.window) and not USES.match(goal) and len(goal) < 400:
        return result(guarded(host, lambda: make(actor, f"{waits['goal']}\nYou asked: {waits['question']}\nHe answered: {goal}", correction, answered=True)))
    if wish(goal, actor.window):
        if (projects := connected(host, goal)):
            return result(told(guarded(host, lambda: projects.begin(goal, lambda: bool(actor.halted or actor.gone())))))
        return result(guarded(host, lambda: make(actor, goal, correction)))
    if app := about_it(host, goal, actor.window, talk):
        if TAKES_BACK.match(asked(goal)):
            return None                                     # undo has it, see note_undo
        got = guarded(host, lambda: change(actor, app, goal, correction))
        return result(got) if got else None
    if (m := OPENS.match(goal)) and (app := named(host, m['what'])) and len(re.findall(r'\w+', m['what'])) <= len(re.findall(r'\w+', app.name)) + 1:
        return result(guarded(host, lambda: again(host, app)))
    return None


ENGINES = re.compile(r'(?i)\b(?:godot|unity|unreal|roblox|minecraft|blender|android|iphone|ios)\b')
FRAMES = re.compile(r'(?i)\b(?:react|vite|next\.?js|vue|svelte|angular|node(?:\.?js)?|express|flask|fastapi|django|python|typescript|electron|tauri)\b')


def connected(host, goal):
    """The part that hands a project to a chat in Codex or OMP: when he names one of them, or wants it built and nothing else."""
    from projectstart import BUILD_ONLY, NAMES
    projects = getattr(getattr(host, 'addons', {}).get('agents'), 'projects', None)
    if not projects or not BUILD_ONLY.search(goal) and not FRAMES.search(goal) and not any(re.search(rf'\b{a}\b', goal, re.I) for a in NAMES):
        return None
    try:
        return projects if projects.starter(goal)[1] else None
    except Exception as e:                                  # a connection that broke off is none
        host.log('note', text=f'newapp.connected: {type(e).__name__}')
        return None


def takes(host, goal, app):
    """Is this for here, and not for a chat with a connected agent? A game for an engine never is; a framework by name only when no agent is connected."""
    if ENGINES.search(goal) or app and FRAMES.search(goal):
        return False
    return not (app and connected(host, goal))


def told(got):
    if isinstance(got, tuple):
        return got
    status, say = got.end() if hasattr(got, 'end') else ('answer', str(got or 'I handed it over.'))
    return status, say, 0


def guarded(host, do):
    """Every way in ends with words, never with half a sentence of the program's own."""
    try:
        return do()
    except pc.Declined as e:
        return 'declined', str(e) or 'Then I left it.', 0
    except Trouble as e:
        say = str(e)
        return 'fail', say[:1].upper() + say[1:].rstrip('.') + '.', 0
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        if type(e).__name__ in ('Halt', 'Stop'):
            raise
        if isinstance(e, Down):
            return 'fail', str(e), 0
        host.log('note', text=f'newapp: {e!r}'[:300])
        return 'fail', f'Something of mine went wrong there ({type(e).__name__}). Say it once more, and I start again.', 0


def again(host, app):
    """Opens one that is there."""
    hidden = open_it(host, app)
    remember(host, app)
    return ('unproven', f'{app.name} runs at {app.url}, but {hidden}.', 0) if hidden else ('done', f'{app.name} is open.', 0)
