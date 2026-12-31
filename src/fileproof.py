"""A request for a file on disk is not satisfied by clipboard contents or a label in Explorer."""
import os
from pathlib import Path
import re
import time
from typing import NamedTuple

from pc import Trouble
import tongue
import words


USUAL = r'desktop|downloads|documents|pictures|videos|music|screenshots|recordings'
START = r'(?:hey,? )?(?:(?:can|could|would|will) you )?(?:please )?'
PLACE = r'(?:over )?(?:to|into|onto|on|in) (?:the |my )?'
TRANSFER = re.compile(rf'(?i){START}(copy|move|shift|put a copy of) (?:(?:the )?files? )?(.{{1,500}}) {PLACE}("[^"]+"|[^"]{{1,300}})')
FIND = re.compile(rf'(?i){START}(?:find|look for) ("?[^"\\/]+?\.\w{{1,12}}"?) (?:in|inside|under) (?:my |the )?({USUAL})(?: first)?,? (?:and |then )+(copy it|put a copy|move it) {PLACE}(.+)')
SELECTED = re.compile(rf"(?i){START}(?:grab|take) (?:the |these )?(two )?(?:files|items) (?:i (?:have|had)|i['’]ve got) selected and (?:drop|put|make) copies {PLACE}(.+)")
OTHER = re.compile(rf'(?i){START}(paste|unzip|unpack|extract|download|save|rename) (.+)')
DEST = re.compile(rf'(?i)(?:(.+) )?{PLACE}("[^"]+"|[^"]+)')
INNER = r'(?:(?!\b(?:to|into|onto|in|inside|on|from)\b)[^"\\/])+?'
WITHIN = re.compile(rf'(?i)(?:the |my |a |an )?(?:new )?(?:({INNER}) folder|folder (?:called |named )?("[^"]+"|{INNER})) (?:in|inside|on|under) (?:my |the )?({USUAL})(?: folder)?')
JOINS = re.compile(r'(?i)\s*[,;]\s*(?:(?:and|then) )*|\s+(?:and then|and|then)\s+')
FILES = re.compile(rf'(?i){START}(?:also )?(?:copy|move|shift|put a copy|rename|paste|unzip|unpack|extract|download|save)\b')
NAME = re.compile(r'(?i)[^"\\/]+\.\w{1,12}')
CLAIM = re.compile(r"(?i)\b(?:copied|moved|pasted|renamed|unpacked|unzipped|extracted|saved|downloaded|done|finished|completed|it's (?:in|on)|is (?:in|on))\b")


class Order(NamedTuple):
    how: str
    what: str
    to: str
    within: str = ''

    def filename(self):
        """An explicit file name, not just the last word of 'April report.txt'."""
        what = re.split(r'(?i)(?:^| )as ', self.what, maxsplit=1)[-1] if self.how in ('save', 'download') else self.what
        what = re.split(r'(?i) from ', what, maxsplit=1)[0]
        what = re.sub(r'(?i)^(?:the |my )?(?:file )?', '', what).strip('"')
        return what if NAME.fullmatch(what) else ''


def request(raw):
    """Only his words. Never turn the target of 'copy the link to the clipboard' into a folder."""
    raw = (raw or '').strip().rstrip('.!?').strip()
    if not raw or len(raw) > 1000:
        return None
    raw = re.sub(r"(?i)(?:,? please| for me|, whatever it['’]s called|, (?:can|could|would) you)$", '', raw)
    raw = re.sub(r"(?i)^in (?:my |the )?(?:open )?notepad(?: doc(?:ument)?| file)?(?: that['’]s open)?, (?=save )", '', raw)
    # Keep the original verb and source. Only a clear replacement, never
    # another command or a negation, can supersede a literal destination.
    change = re.fullmatch(r'(?i)([^"]+?)(?:\.{2,}|…|,)\s*(?:(?:hmm+|actually|no|wait|never mind|on second thought),? )+(.+)', raw)
    if change:
        tail = re.sub(r"(?i)^(?:(?:put|send) (?:it|them) (?:in|into|on|to) |make (?:it|that) |let['’]s name it |i mean )?(?:my |the )?", '', change[2])
        tail = re.sub(r'(?i) (?:instead|is better|is the right spot)$', '', tail)
        if re.fullmatch(rf'(?i)(?:{USUAL})(?:[/\\][\w.-]+)*', tail) or NAME.fullmatch(tail):
            original = literal(change[1])
            if original and original.how == 'download' and NAME.fullmatch(tail):
                return Order('download', tail, original.to)
            if original and original.to and (original.how == 'rename') == bool(NAME.fullmatch(tail)):
                return original._replace(to=tail)
    return literal(raw)


def path_of(text):
    """'the Guests folder in my documents' is documents/Guests."""
    m = WITHIN.fullmatch(text)
    return text if not m or words.has_order(m[1] or m[2]) else f"{m[3]}/{(m[1] or m[2]).strip(chr(34))}"


def literal(raw):
    if (m := re.fullmatch(rf'(?i)(.+? (?:to|into|onto|in|on)) ({WITHIN.pattern[4:]})', raw)) and not re.match(rf'(?i){START}rename\b', raw):
        raw = f'{m[1]} my {path_of(m[2])}'
    if m := FIND.fullmatch(raw):
        return Order('move' if m[3].casefold() == 'move it' else 'copy', m[1], m[4].strip(' "'), m[2])
    if m := SELECTED.fullmatch(raw):
        return Order('copy', 'the two selected files' if m[1] else 'the selected files', m[2].strip(' "'))
    if m := TRANSFER.fullmatch(raw):
        how, what, to = m.groups()
        how = {'put a copy of': 'copy', 'shift': 'move'}.get(how.casefold(), how)
        what = re.sub(r'(?i) over$', '', what)
        # Metadata is text, even if the source is a file in Explorer.
        if (re.fullmatch(r'(?i)(?:windows )?clipboard', to)
                or re.search(r'(?i)\b(?:(?:file)?(?:names?|paths?)|sizes?|contents?|links?|URLs?|address|text)(?: of | from | in |$)', what)):
            return None
    elif m := OTHER.fullmatch(raw):
        how, what = m.groups()
        to = ''
        # The final place phrase wins: "Letter to Mom on my desktop".
        if where := DEST.fullmatch(what):
            # A preposition inside an unquoted Save As name isn't enough to infer
            # a folder. "Letter to Mom", with no other place, stays a name.
            if (how.casefold() != 'save' or not re.search(r'(?i)\bas ', what)
                    or re.search(rf'(?i)\b(?:my |the |{USUAL}\b|folder$)', what[len(where[1] or ''):])
                    or Path(where[2].strip('"')).is_absolute() or NAME.search(where[1] or '')):
                what, to = where[1] or '', where[2]
    else:
        return None
    how = how.casefold()
    if how == 'save' and re.match(r'(?i)(?:the |this )?file from (?:the |this )?(?:open )?(?:web)?page as ', what):
        how = 'download'
    if how in ('unzip', 'extract', 'unpack'):
        how = 'unzip'
        what = re.sub(r'(?i)^(?:everything|all(?: the)? files) (?:in|from) ', '', what)
    if how == 'paste' and to.casefold() in ('here', 'there', 'this folder', 'current folder', 'open folder'):
        to = ''
    if how != 'rename' and not Path(to).is_absolute() and not to.startswith('"'):
        to = re.sub(r'(?i) folder$', '', to)
        if re.match(rf'(?i)(?:{USUAL}) (?:forward |back)?slash ', to):
            to = re.sub(r'(?i) (?:forward |back)?slash ', '/', to)
    return Order(how, what, to.strip(' "'))


def split(raw):
    """Where a whole file order ends and another request begins. "Move a.txt and b.txt to Salt and Pepper" is one."""
    from reflex import TAKEN
    if TAKEN.search(raw):
        return [raw]                            # he takes something back: all of it has to be understood first
    out, at = [], 0
    for m in JOINS.finditer(raw):
        one, rest = raw[at:m.start()], raw[m.end():]
        if raw[:m.start()].count('"') % 2:
            continue
        order = request(one)
        if order and order.to and (FILES.match(rest) or words.has_order(rest)) or FILES.match(rest) and not FILES.match(one) and words.has_order(one):
            out.append(one)
            at = m.end()
    return [*out, raw[at:]]


def said(host):
    """His request, and each part of it: "Move a.pdf to my desktop and then set a timer" is one file order and something else. Never a previous turn."""
    raw = (getattr(host, 'order', '') or '').partition(' user: ')[0]
    if not raw.strip():
        return []
    first, *later = LATER.split(raw)
    some = pieces(first) if later else ()
    for more in later:
        new = some and corrected(some, more)
        if some and not new and not DOUBT.search(more):
            new = [*some, more]                 # "Actually, make the City Paris": about another part of his request, and no word of the folder
        some = new
    return some or pieces(raw)


# What he adds while the job runs stands behind it with only a blank between: "... to my desktop Actually, move it to my pictures"
# Behind a folder or a file name any new sentence can stand: "... to my desktop Leave the Phone empty"
class Later:
    known = re.compile(r'(?<=[\w"])[.!]?\s+(?=(?:Actually|No|Wait|Sorry|Hold on|I mean)\b[,.]? )')
    fresh = re.compile(rf'(?:\b(?i:{USUAL})|\.\w{{1,5}})"?(?P<gap>[.!]?\s+)(?=(?!(?:To|Into|Onto|On|In|From|As|And|Then|Folder|Slash)\b)[A-Z][\w\'\u2019]*,?(?: \S+){{2,}})')

    def split(self, raw):
        gaps = sorted({m.span() for m in self.known.finditer(raw)} | {m.span('gap') for m in self.fresh.finditer(raw) if not raw[:m.start('gap')].count('"') % 2})
        ends = [0, *(b for _, b in gaps)]
        return [raw[a:b] for a, b in zip(ends, [*(a for a, _ in gaps), len(raw)])]


LATER = Later()
# Such words can be about the file, so what he added is not set aside
DOUBT = re.compile(rf"(?i)\b(?:it|its|that|this|them|these|those|there|ones?|others?|files?|folders?|{USUAL}|cop(?:y|ies|ied)|mov(?:e|ed|ing)|renam\w+|past(?:e|ed)|unzip|unpack|extract|downloads?|sav(?:e|ed)|instead|stop|cancel|never ?mind|forget|undo|hold|first|later|yet)\b|\b(?:don['\u2019]?t|do not|no|wait)\W*$")


def other_source(piece, more):
    """Replace just the source of an outstanding transfer. An explicit verb,
    destination or reference to the old source has to match that transfer."""
    old = request(piece)
    if not old or old.how not in ("copy", "move") or not old.filename() or not re.fullmatch(USUAL, old.to, re.I):
        return None
    raw = more.strip().rstrip(".!")
    text = re.sub(r"(?i)^(?:(?:no|actually|sorry|wait|hold on|i mean|i meant|correction|change that|scratch that|swap that out|that['’]s the wrong file)[,.:]?\s+)+", "", raw)
    name = old.filename()
    former = rf"(?:the )?(?:{re.escape(name)}|{re.escape(Path(name).stem)})"
    if folder := re.search(rf"(?i) from (?:my |the )?({USUAL})$", old.what):
        place = re.escape(folder[1])
        former = rf"(?:{former}(?: from (?:my |the )?{place})?|the {place} one)"
    without = rf"(?:not|forget) {former}"
    what = re.sub(rf"(?i)^{without}[,;:]? |[,;:]? {without}$", "", text)
    if what == raw:
        return None                             # another command, not a correction
    file = r'(?:the )?("[^"\\/]+\.\w{1,12}"|[\w.-]+\.\w{1,12})'
    source = rf"(?:from|in) (?:my |the )?({USUAL})(?: folder)?"
    dest = rf"{PLACE}{re.escape(old.to)}"
    verb = rf"(?:{old.how}|use|it['’]s|i (?:want|need))"
    if old.how == "move" and re.search(rf" {dest}(?: instead)?$", what, re.I):
        verb = rf"(?:{verb}|grab|take|send)"
    action = rf"(?:{verb} )?{file} {source}(?: (?:and put it )?{dest}| for the {re.escape(old.to)} {old.how})?(?: instead)?"
    passive = rf"(?:i (?:want|need) )?{file} {'moved' if old.how == 'move' else 'copied'} {dest},? (?:the one )?{source}"
    if change := re.fullmatch(action, what, re.I) or re.fullmatch(passive, what, re.I):
        return f"{old.how} {change[1]} from my {change[2]} to my {old.to}"
    if what != text and (change := re.fullmatch(rf"the file to {old.how} is {file}", what, re.I)):
        return f"{old.how} {change[1]} to my {old.to}"    # normal unique-name lookup
    return None


def corrected(some, more):
    """The parts of his request with a later folder for one of them, or nothing where that is not certain."""
    text = more.strip().rstrip('.!?')
    while (short := re.sub(r'(?i)^(?:actually|no|wait|sorry|hold on|i mean|please)\b[,.]?\s+', '', text)) != text:
        text = short
    text = re.sub(r'(?i) instead$', '', text)
    put = re.match(r'(?i)put (?!a copy)', text)
    new = request('move ' + text[4:] if put else text)
    bare = re.sub(rf'(?i)^(?:(?:put|move|copy) (?:it|that) )?(?:{PLACE})?(?:the |my )?', '', text)
    if re.fullmatch(rf'(?i)(?:{USUAL})(?:[/\\][\w.-]+)*', bare):
        to, how, name = bare, '', ''
    elif new and new.how in ('copy', 'move') and new.to and new.filename():
        to, how, name = new.to, '' if put else new.how, new.filename().casefold()
    else:
        return None
    was = [(n, o) for n, p in enumerate(some) if (o := request(p)) and o.how in ('copy', 'move') and o.to and (not name or o.filename().casefold() == name)]
    if len(was) != 1:
        return None
    n, old = was[0]
    what = old.what + (f' from my {old.within}' if old.within else '')
    return [*some[:n], f'{how or old.how} {what} to my {to}' if re.match(rf'(?i)(?:{USUAL})\b', to) else f'{how or old.how} {what} to {to}', *some[n + 1:]]


def pieces(raw):
    some = split(raw)
    if len(some) < 2:
        some = [x for part in tongue.parts(raw) for x in split(part)]        # "In this form put Rome into City, then move a.pdf to my desktop and add milk to my list"
    if len(some) < 2:
        return [raw]
    out = []
    for part in some:
        if out and FIND.fullmatch(f'{out[-1]} and {part}'):
            out[-1] += f' and {part}'           # "find a.pdf in downloads and move it to ..." is one order
        else:
            out.append(part)
    return out if any(map(request, out)) else [raw]


def orders(host):
    return [o for o in map(request, said(host)) if o]


def ordered(host, *how):
    """His file order. how: only one of these kinds, as he may have given several."""
    return next((o for o in orders(host) if not how or o.how in how), None)


def destination(files, name, source=None):
    """The redirected Windows folder wins over both a namesake child and the old profile folder."""
    if not name or '..' in Path(name).parts or name.startswith(('\\', '/')) or Path(name).drive and not Path(name).is_absolute():
        raise Trouble('Please name a local destination folder directly.')
    first, _, rest = name.replace('\\', '/').partition('/')
    first = first.casefold()
    if first in files.places:
        if not files.places[first] or Path(rest).anchor:
            raise Trouble(f'I could not find your {first} folder.')
        return files.places[first][0] / rest
    if source and (source / name).is_dir():
        return source / name
    return files.where(name)[0]


def check_folder(host, files, how, folder, source=None, paths=None):
    """paths: with several orders of this kind, each file goes only where he sent that one."""
    some = [o for o in orders(host) if o.how == how]
    if paths is not None and len(some) > 1:
        some = [o for o in some if not amiss(files, o, paths)]
    if some and all(o.to and destination(files, o.to, source) != folder for o in some):
        raise Trouble('That is not the folder you named. I left the files alone.')


def check_source(host, files, how, paths):
    """A planner can choose a search result, but not substitute a different named file."""
    some = [o for o in orders(host) if o.how in ('copy', 'move', 'rename', 'unzip')]
    if not some:
        return
    same = [o for o in some if o.how == how]
    if not same:
        if any(not request(p) and re.search(VERBS[how], p) for p in said(host)):
            return                              # "... and then make a copy of the other one": his words order it, though not in a form that is read here
        raise Trouble('That is not the file operation you asked for.')
    paths = [str(p) for p in paths]
    first = came_from(host, paths)              # what this job moved or renamed itself is still the file he named, wherever it lies now
    wrong = [amiss(files, o, paths) and (first == paths or amiss(files, o, first)) for o in same]
    if all(wrong):
        raise Trouble(amiss(files, same[0], paths))


VERBS = dict(copy=r'(?i)\bcop(?:y|ies)\b', move=r'(?i)\bmov(?:e|ing)\b', rename=r'(?i)\brenam(?:e|ing)\b', unzip=r'(?i)\b(?:unzip|unpack|extract)\b')


def amiss(files, order, paths):
    """Why these files are not the ones of this order, or nothing."""
    what, *source = re.split(r'(?i) from ', order.what, maxsplit=1)
    path = Path(what.strip('"'))
    if path.is_absolute() and [Path(p) for p in paths] != [path]:
        return 'That is not the file you named.'
    if order.within:
        root = destination(files, order.within).resolve()
        if any(root not in Path(p).resolve().parents for p in paths):
            return 'That is not in the folder you asked me to search.'
    if source:
        folder = destination(files, re.sub(r'(?i)^(?:the |my )', '', path_of(source[0])))
        if any(Path(p).parent != folder for p in paths):
            return 'That is not the source folder you named.'
    if name := order.filename():
        asked = {n.strip(' "') for n in re.split(r',\s*(?:and )?| and ', name.casefold())}
        chosen = {Path(p).name.casefold() for p in paths}
        if chosen not in (asked, {name.casefold()}):
            return 'That is not the file you named.'
    return ''


def came_from(host, paths):
    """Where these files lay before this job moved or renamed them. A path that has another file by now counts as it is."""
    trail, out = getattr(getattr(host, 'terppilot', None), 'file_trail', {}), []
    for p in map(str, paths):
        try:
            old, ident = trail.get(os.path.normcase(p)) or (p, None)
            out.append(old if ident and stamp(p)[:2] == ident else p)
        except OSError:
            out.append(p)
    return out


def stamp(path):
    s = os.stat(path)
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


def record(host, how, paths, gone=(), *, members=None):
    """Private to the current request: neither a model's step fields nor a prior receipt count."""
    me = getattr(host, 'terppilot', None)
    if getattr(me, 'file_results', None) is not None:
        try:
            paths, gone, trail = list(paths), list(gone), getattr(me, 'file_trail', {})
            if how in ('move', 'rename') and len(gone) == len(paths):
                for new, old in zip(paths, map(str, gone)):
                    had, ident = trail.pop(os.path.normcase(old), (old, None))
                    now = stamp(new)[:2]
                    trail[os.path.normcase(str(new))] = had if ident == now else old, now
            me.file_results[how] = [(p, stamp(p)) for p in paths], tuple(gone), members
        except OSError:
            raise Trouble('I could not verify the file in the requested location.')


def rename_matches(host, old, new):
    some = [o for o in orders(host) if o.how == 'rename' and o.to]
    return not some or any((not o.filename() or o.filename().casefold() == Path(old).name.casefold())
                           and Path(new).name.casefold() in (o.to.casefold(), (o.to + Path(old).suffix).casefold()) for o in some)


def renamed(host, old, new):
    if rename_matches(host, old, new):
        record(host, 'rename', [new], [old] if Path(old) != Path(new) else [])


def numbered_download(folder, name):
    """A number may be part of the real name. Only a sibling suggests a collision."""
    if match := re.fullmatch(r'(.+) \(\d+\)(\..*)?', name):
        original = match[1] + (match[2] or '')
        if (folder / original).exists():
            return original


def browser_download(me, order):
    """A browser can write the file itself. Do not credit a previous download or an unfinished one."""
    from habits import PARTIAL, written_to
    files = getattr(getattr(me.host, 'system', None), 'files', None)
    if not files or not files.places.get('downloads'):
        return None
    name = order.filename().casefold()
    since = time.time() - (time.perf_counter() - me.began)
    found = None
    try:
        folder = destination(files, order.to or 'downloads')
        with os.scandir(folder) as entries:
            for entry in entries:
                low = entry.name.casefold()
                if name and low != name or low == 'desktop.ini' or not entry.is_file():
                    continue
                stat = entry.stat()
                if max(stat.st_mtime, stat.st_ctime) < since:
                    continue
                if (found or not stat.st_size or low.endswith(PARTIAL + ('.tmp',))
                        or not name and numbered_download(folder, entry.name)):
                    return False
                found = entry.path
                if name:
                    break
        if found:
            # Windows directory listings do not supply the file ID. Open just
            # the candidate for its identity and check it through writer close.
            before = stamp(found)
            return bool(before[2]) and not written_to(found) and stamp(found) == before
    except (OSError, Trouble):
        return False
    # A command like 'download this video' can also mean saving offline inside
    # the app. Without a local target, leave that app's own evidence alone.
    return False if name or order.to else None


def downloaded(me, goal, window):
    """A page need not change when the browser writes the exact file he asked for."""
    if (not hasattr(window, 'tap') or len(me.steps) != 1 or me.steps[0]['do'] != 'click'
            or not (order := request(goal)) or order.how != 'download' or not (name := order.filename())
            or re.search(r'(?i)\b(?:and|then|after|also)\b', goal)):
        return ''
    if browser_download(me, order):
        return f"Downloaded {name} to {order.to or 'Downloads'}."
    return ''


def missing(me, goal, window):
    order = request(goal)
    if not order:
        return ''
    if result := me.file_results.get(order.how):
        files, gone, members = result
        try:
            if (files and all(stamp(path) == before for path, before in files) and not any(map(os.path.lexists, gone))
                    and (not members or all(os.path.isfile(p) and os.path.getsize(p) == size for p, size in members.items()))):
                return ''
        except OSError:
            pass
    else:
        # The same verbs act on mail, tabs, spreadsheet cells and cloud objects.
        # Only demand a disk receipt for work that actually used file controls.
        if order.how in ('copy', 'move', 'paste') and not order.to:
            return ''
        if order.how == 'download' and hasattr(window, 'tap') and any(
                s['do'] in ('click', 'point', 'key', 'menu', 'go') for s in me.steps):
            if browser_download(me, order) is False:
                return 'I could not verify the new download in the requested folder.'
            return ''
        file_step = any(s['do'] == 'sys' and s.get('act') == 'file' and s.get('how') == order.how
                        or s['do'] == 'pick' and s.get('act') == order.how for s in me.steps)
        explorer = getattr(window, 'app', '').casefold() == 'explorer.exe'
        if not file_step and not (explorer and order.how in ('copy', 'move', 'paste', 'rename', 'unzip')):
            return ''
    return 'I could not verify the file in the requested location.'
