"""The part of playtest that follows one element in the user's web preview."""
import html
import json
import os
import re
import time
import urllib.parse
from contextlib import suppress
from pathlib import Path

import pc
import privacy
from outcome import Outcome
from webspot import capture


WIDGET = r'(?:button|link|caption|text|copy|headline|heading|title|label|picture|image|photo|card|list|results|nav(?:bar)?|menu|section|banner|logo|icon|panel|footer|header|sidebar|paragraph|font|border|corners?|padding|margin|spacing|layout|background|colou?r)'
ONE = rf"(?:(?:this|that|these|those|the) )?(?:[a-z]+ )?{WIDGET}s?"
READ = re.compile(rf"(?:why (?:is|are)(?:n[' ]?t)? {ONE} (?:so )?(?:empty|blank|missing|gone|hidden|cut off|small|big|tiny|huge|wide|narrow|tall|dark|light|red|green|blue|gray|grey|broken|crooked|off|there|here|not .+|too .+|on top.*|under.*|over.*|misaligned|centered|invisible|showing.*|shown.*|disabled|loading|moving|flickering)|"
                  rf"why (?:does|do)(?:n[' ]?t)? {ONE} (?:look|wrap|overflow|jump|flicker|move|overlap|not|show|say|disappear|break|scroll|load|work|open|fit)\b.*|(?:show me )?where (?:does|do) {ONE} (?:come|live|get)\b.*|(?:show me )?where (?:is|are) {ONE} (?:defined|made|written|set|coming|rendered|styled|in the (?:code|project|source))\b.*|"
                  rf"(?:which|what) (?:component|file)\b.*\b{WIDGET}s?\b.*)")
PART = rf'(?:(?:this|that|these|those|the|selected|highlighted) )+(?:[a-z]+ )?{WIDGET}s?'
LOOKS = r'(?:(?:a (?:bit|little|lot)|much|slightly|twice as|way) )?(?:bigger|larger|smaller|wider|narrower|taller|shorter|bold|red|green|blue|darker|lighter|rounded|responsive)'
WHERE = rf'(?:(?:to the )?(?:left|right)(?: side)?|(?:below|underneath|above|next to|beside|under|over|inside)\b(?:.*\b{WIDGET}s?| (?:it|that|this|each other))|up|down)'
ON = r'(?: (?:and .+|on (?:a |the )?(?:mobile|phone|small screens?)|too|please|now))*'
# While his own page is in front: a part of a page and what becomes of it, or "this" and nothing but a look. All else can be about his windows, his music or his sofa
CHANGES = re.compile(rf'(?:make|turn|style) (?:{PART}|this|that) {LOOKS}{ON}|(?:move|put|align) (?:{PART}|this|that) {WHERE}{ON}|(?:change|replace) {PART} (?:to|with|into) .+|rename (?:this|that|the) (?:[a-z]+ )?(?:button|link|caption|headline|heading|title|label|menu|section|panel|banner) (?:to|into) .+|(?:make|change|have) {PART} (?:say|read) .+|'
                     rf'(?:fix|round|shrink|increase|decrease|reduce|enlarge|center|centre|bold|align|resize|adjust|style|change) (?:the \w+ of )?{PART}{ON}')
ELSE = re.compile(r'\b(?:text messages?|title to my|(?:left|right|other|second|big) (?:screen|monitor)|windows?|monitors?|my (?:list|profile|phone))\b')
LABEL = re.compile(r'^(?:make|change|move|put|rename|resize|center|style|turn) (?:the )?(.+?)(?: (?:button|link|heading|label|title))? (?:bigger|larger|smaller|wider|narrower|taller|shorter|bold|red|green|blue|darker|lighter|below|underneath|above|to|say)\b')


def port():
    value = os.environ.get('TERPPILOT_PREVIEW_PORT', '')
    return int(value) if re.fullmatch('[0-9]{1,5}', value) and 0 < int(value) < 65536 else None


def preview(url):
    """A hosted preview belongs to a project only by his explicit local pairing, never by a page title."""
    origin = os.environ.get('TERPPILOT_PREVIEW_ORIGIN', '').rstrip('/')
    if not port() or not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::\d+)?', origin) or not url.startswith(origin + '/'):
        return None
    from playtest import rooted
    return rooted(os.environ.get('TERPPILOT_PREVIEW_FOLDER', ''))


def intent(text):
    from playtest import LEAD, plain
    text = re.sub('^' + LEAD, '', plain(text))
    if READ.fullmatch(text):
        return 'inspect'
    aimed = re.search(r'\b(?:this|that|selected|highlighted)\b', text)
    if aimed and re.search(r'\b(?:should (?:say|read)|cut off|overflows?|wraps? wrong)\b', text):
        return 'fix'
    if re.fullmatch(rf"(?:{PART}|this|that) looks? (?:bad|ugly|broken|wrong|weird|off){ON}", text):
        return 'fix'
    if re.fullmatch(rf"i(?: want| need|[' ]?d like) (?:{PART}|this|that)(?: to be| in)? {LOOKS}{ON}", text) or CHANGES.fullmatch(text) and not ELSE.search(text):
        return 'fix'
    return None


def quick(loop, text, window):
    if not port() or not window:
        return None
    job = loop.job
    act = intent(text) if text != 'back' else 'back'
    if not act or act == 'back' and not getattr(job, 'point', None):
        return None
    if not getattr(window, 'url', '') and hasattr(window, 'tap'):
        if getattr(window, 'hasty', False):
            return None
        window.recent()
    if act == 'back':
        if not (job.state == 'done' and job.point_back
                and job is loop.undoable() and time.time() - job.ended < 60
                and job.place.hwnd == window.at.get('window_id') and job.place.url == getattr(window, 'url', '')):
            return None
        return dict(do='loop', act='back', preview=job.own.name)
    place = loop.front(window)
    if place and place.kind == 'web':
        return dict(do='loop', act=act, more=True)
    return None


def label(text):
    from playtest import LEAD, plain
    text = re.sub('^' + LEAD, '', plain(text))
    m = LABEL.match(text)
    if not m or re.match(rf'(?:this|that|selected|highlighted|it|{WIDGET})\b', m[1]):
        return ''
    return m[1]


def source(folder, item):
    """Match only actual project markup. Dev paths, owner names and line numbers are hints, never paths to open."""
    from playtest import SECRET, SKIP, lent
    scan = lent('codefind', 'scan')
    until = time.monotonic() + 4
    def late():
        return time.monotonic() >= until
    got = scan.listed(folder, late)
    rows, complete = got if got and got[0] else scan.walked(folder, late)
    if not complete or late():
        raise pc.Trouble('I could not check all the source files. Open the smaller app folder')
    tag, text = item['tag'], ' '.join(item['text'].split())
    if not re.fullmatch('[a-z][a-z0-9-]*', tag):
        raise pc.Trouble('That is not an HTML element I can place')
    start = re.compile(rf'<{re.escape(tag)}(?=[\s/>])([^<>]{{0,1500}})>', re.I)
    path_hint = item['file'].replace('\\', '/').split('?')[0]
    hits, room = [], 32_000_000
    top = Path(folder).resolve()
    for rel in rows:
        if late():
            raise pc.Trouble('I could not check all the source files. Open the smaller app folder')
        if (scan.ext(rel) not in ('js', 'jsx', 'tsx', 'ts', 'html', 'htm', 'vue') or SECRET.search(rel)
                or SKIP.intersection(Path(rel).parts) or re.search(r'\.(?:min|spec|test)\.', rel)):
            continue
        path = top / rel
        st = scan.real(path)
        if not st or not scan.near(st) or st.st_size > scan.BIG or not Path(scan.lies(path)).is_relative_to(top):
            continue
        room -= st.st_size
        if room < 0:
            raise pc.Trouble('Too much source to identify that element safely. Open the smaller app folder')
        try:
            code = scan.text_of(path)
        except OSError as e:
            raise pc.Trouble('The source changed while I looked. Ask once more') from e
        owner = item['component']
        owned = bool(owner and (owner == path.stem or re.search(r'\b(?:function|class|const)\s+' + re.escape(owner) + r'\b', code)))
        hinted = bool(path_hint and ('/' + path_hint).endswith('/' + rel))
        for match in start.finditer(code):
            attrs = match[1]
            value = html.unescape(code[match.end():match.end()+400].split('<', 1)[0]).strip()
            classes = re.search(r'''\bclass(?:Name)?\s*=\s*["']([^"']+)["']''', attrs)
            same = len(set(classes[1].split()).intersection(item['classes'])) if classes else 0
            ident = item['id'] and re.search(r'''\bid\s*=\s*["']''' + re.escape(item['id']) + r'''["']''', attrs)
            literal = bool(text and text == ' '.join(value.split()))
            score = 8 * bool(ident) + 5 * literal + min(4, 2 * same) + 4 * hinted + 2 * owned
            if score:
                line = code.count('\n', 0, match.start()) + 1
                score += 6 * (hinted and item.get('line') == line)
                hits.append((score, rel, line))
    hits.sort(reverse=True)
    if not hits or len(hits) > 1 and hits[0][0] == hits[1][0]:
        raise pc.Trouble('I could not match that to one source line. Point at a distinct label or select its text')
    return hits[0][1:]


def current(loop, window, place):
    if (not window or not place or place.kind != 'web' or window.at.get('window_id') != place.hwnd
            or loop.host.desktop.shy(place.hwnd) or window.read().url != place.url
            or privacy.secret(str(getattr(window, 'text', '') or ''))):
        raise pc.Trouble('I cannot use that private or changed preview')


def check_back(loop, window, job):
    from playtest import plain
    if plain(loop.host.order) != 'back':
        raise pc.Trouble('Say back yourself to undo this change')
    current(loop, window, job.place)
    capture(port(), job.place.url, tab=job.point['tab'])


LAYOUT = re.compile(r'\b(?:move|put|shift|align|below|above|underneath|beside|next to|spacing|gap|margin)\b', re.I)


def target(loop, window, place, words, picture=None):
    current(loop, window, place)
    item = capture(port(), place.url, label(words), bool(re.search(r'\bbutton\b', words, re.I)),
                   picture=picture, layout=bool(LAYOUT.search(words)))
    item['rel'], item['line'] = source(place.folder, item)
    return item


def inspect(loop, step, window):
    from playtest import clean
    words = loop.host.order or ''
    if not port() or intent(words) != 'inspect':
        raise pc.Trouble('Ask about an item in your connected preview')
    item = target(loop, window, loop.front(window), words)
    errors = ' The page reports: ' + '; '.join(item['errors'][:3]) if item['errors'] else ' I saw no console or network error.'
    return clean(f"{item['component'] or item['tag']} in {item['rel']}:{item['line']}." + (errors if 'why' in words.lower() else ''))


def prepare(loop, job, window):
    from playtest import clean
    if not port():
        return False
    own = getattr(loop.host, 'order', '')
    act = intent(own)
    if act == 'inspect':
        raise pc.Trouble('That is a question about the preview, not an order to change files')
    if not act and intent(job.words) != 'fix':
        return False
    if not own or act != 'fix':
        raise pc.Trouble('Ask about the item in the preview in your own words')
    job.words = own
    picture = job.own / 'before.png'
    job.point = item = target(loop, window, job.place, job.words, picture)
    job.pic = picture if picture.is_file() else None
    page = urllib.parse.urlsplit(job.place.url)
    job.facts += [clean(f"The page: {page.hostname}{page.path}"),
                  clean(f"{item['component'] or item['tag']} at {item['rel']}:{item['line']}"),
                  clean(json.dumps({k: item[k] for k in ('tag', 'id', 'classes', 'text', 'viewport', 'rect', 'styles', 'errors')}, ensure_ascii=False))]
    return True


def difference(old, fresh):
    if old['text'] != fresh['text']:
        return f"{old['text']} → {fresh['text']}"
    for key in ('fontSize', 'color', 'backgroundColor', 'fontWeight', 'padding', 'borderRadius', 'textAlign',
                'border', 'whiteSpace', 'width', 'height'):
        if old['styles'][key] != fresh['styles'][key]:
            name = re.sub('[A-Z]', lambda m: ' ' + m[0].lower(), key)
            return f"{name}: {old['styles'][key]} → {fresh['styles'][key]}"
    if fresh['rect'] != old['rect']:
        return f"Position and size: {old['rect']} → {fresh['rect']}"
    return 'The element changed on the page'


class _Picture:
    """A single poll can give us the element without permission to take a picture."""
    png = None

    def write_bytes(self, png):
        self.png = png
        return len(png)

    def save(self, path, stopped):
        if not self.png:
            return None
        with suppress(OSError):
            path.write_bytes(self.png)
            if not stopped():
                return path
        with suppress(OSError):
            path.unlink()
        return None


def changed(loop, job):
    """A receipt needs a fresh view of the same element; a file timestamp proves no visual change."""
    from playtest import clean
    job.after = None
    place, old = job.place, job.point
    previous = {k: old[k] for k in ('tab', 'tag', 'id', 'classes', 'text')}
    try:
        window = loop.host.desktop.known(place.hwnd)
        current(loop, window, place)
        end = time.monotonic() + 5
        def stopped():
            return job.gone.is_set() or loop.off.is_set() or time.monotonic() >= end
        while not stopped():
            picture = _Picture()
            fresh = capture(port(), place.url, previous=previous, picture=picture, layout=bool(LAYOUT.search(job.words)))
            if stopped():
                break
            if any(fresh[k] != old[k] for k in ('text', 'styles', 'rect')):
                diff = difference(old, fresh)
                job.after = picture.save(job.own / 'after.png', stopped)
                if job.pic and job.after:
                    return clean(f'{diff}. Say show me before and after, or back.')
                return clean(f'{diff}. Say back to undo.')
            if job.gone.wait(.3):
                break
    except pc.Trouble as e:
        return Outcome("unsure", f'I could not verify the change: {e}.')
    return Outcome("unsure", 'The files changed, but I could not see a change to that element.')
