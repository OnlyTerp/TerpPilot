"""A request for a file on disk is not satisfied by clipboard contents or a label in Explorer."""
import os
from pathlib import Path
import re
import time
from typing import NamedTuple

from pc import Trouble, Unmatched
import tongue
import words


USUAL = r'desktop|downloads|documents|pictures|videos|music|screenshots|recordings'
START = r'(?:hey,? )?(?:(?:can|could|would|will) you )?(?:please )?'
PLACE = r'(?:over )?(?:to|into|onto|on|in) (?:the |my )?'
TRANSFER_START = rf'(?i){START}(copy|move|shift|put a copy of) (?:(?:the )?files? )?'
TRANSFER = re.compile(rf'{TRANSFER_START}(.{{1,500}}) {PLACE}("[^"]+"|[^"]{{1,300}})')
# The extension and "folder" delimit both names, even in "to the Back to School folder".
NAMED_FOLDER = re.compile(rf'{TRANSFER_START}("[^"]+"|[^",;]{{1,500}}?\.\w{{1,12}}) {PLACE}("[^"]+"|[^",;.]{{1,300}}?) folder\b')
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
        what = re.split(r'(?i)\s+(?:instead of|statt|anstatt|anstelle von)\s+', what, maxsplit=1)[0]      # "agenda.pdf instead of brief.pdf" is agenda.pdf
        what = re.sub(r'(?i)^(?:the |my )?(?:file )?', '', what).strip('"')
        if NAME.fullmatch(what):
            return what
        # "VendorTerms.docx and mark the renewal clause": the name ends at its ending, and what follows is another deed.
        # "fish and chips.txt" itself has no ending before the last word, so a name of several words still comes out whole.
        for m in re.finditer(r'(?i)\.\w{1,12}(?!\w)', what):
            head, rest = what[:m.end()], what[m.end():]
            if (clause := re.match(r'(?i)\s+(?:and then|and|then|und dann|und|dann|danach)\s+(\S+)', rest)) and '.' not in clause[1] and NAME.fullmatch(head):
                return head
        return ''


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


def spoken_path(text):
    """The same separators for inferring a destination and checking a supplied one."""
    if re.match(rf'(?i)(?:{USUAL}) *[/\\]', text):
        return re.sub(r' *[/\\] *', '/', text)
    if re.match(rf'(?i)(?:{USUAL}) (?:forward |back ?)?slash ', text):
        return re.sub(r'(?i) (?:forward |back ?)?slash ', '/', text)
    return text


def literal(raw):
    if (m := re.fullmatch(rf'(?i)(.+? (?:to|into|onto|in|on)) ({WITHIN.pattern[4:]})', raw)) and not re.match(rf'(?i){START}rename\b', raw):
        raw = f'{m[1]} my {path_of(m[2])}'
    if m := FIND.fullmatch(raw):
        return Order('move' if m[3].casefold() == 'move it' else 'copy', m[1], m[4].strip(' "'), m[2])
    if m := SELECTED.fullmatch(raw):
        return Order('copy', 'the two selected files' if m[1] else 'the selected files', m[2].strip(' "'))
    if m := NAMED_FOLDER.fullmatch(raw) or TRANSFER.fullmatch(raw):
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
                if re.fullmatch(r'(?i)(?:the |my )?(?:\w+ )?(?:file ?)?namen?', to.strip().strip('"').strip()):      # "go back to the original name" speaks of the name, never of a place
                    to = ''  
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
        to = spoken_path(to)
    return Order(how, what, to.strip(' "'))


def split(raw):
    """Where a whole file order ends and another request begins. "Move a.txt and b.txt to Salt and Pepper" is one."""
    from reflex import TAKEN
    if TAKEN.search(raw):
        return [raw]                            # he takes something back: all of it has to be understood first
    out, at = [], 0
    named = NAMED_FOLDER.match(raw)
    for m in JOINS.finditer(raw):
        one, rest = raw[at:m.start()], raw[m.end():]
        if named and m.start() < named.end() or raw[:m.start()].count('"') % 2:
            continue
        order = request(one)
        if order and order.to and (FILES.match(rest) or words.has_order(rest)) or (
                FILES.match(rest) and not FILES.match(one) and (words.has_order(one) or m[0].strip().casefold() == ', then')):
            out.append(one)
            at = m.end()
            named = NAMED_FOLDER.match(raw, at)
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


# Compare *paths* with the original request. Neither the search terms nor the
# number, path or destination written by the planner is evidence of his choice.
ENDING = re.compile(r'(?i)[\w-]\.[a-z][\w]{0,10}(?![\w.])')
RECENT = re.compile(r'\b(?:newest|latest|most recent|last download)\b')
MANY = re.compile(r'\b(?:both|all|every|each|these|those|selected|highlighted)\b')
REFERENCE = re.compile(r'\b(?:it|them|that one|this one|the other one|the selected files?)\b')
NUMBER = re.compile(r'\b(?:the )?(?:first|second|third|fourth|fifth|sixth|seventh|eighth|last|number \d+)(?: (?:one|file|item)|(?= to |$))')
ACTION = re.compile(r'\b(copy|move|rename|open|show|delete|remove|attach|upload|zip|unzip|change|edit|overwrite|replace) (?:of )?(?:the |my )?(?:files? )?["\u201c]?')
GENERIC = set('the this that these those file files my your one ones all both newest latest most recent selected highlighted folder downloads download desktop documents pictures from into onto and then for with copy move open delete rename save zip attach upload please'.split())


def mentions(text, label):
    """Whole names only. A stem cannot match a name with a different extension."""
    return re.finditer(r'(?<![\w.-])' + re.escape(label.casefold()) + r'(?![\w-]|\.\w)', text)


def choices(paths):
    return ' or '.join(f'{n}. {words.shown(str(p))}' for n, p in enumerate(paths[:8], 1))


def narrow(text, candidates, places):
    """Qualify namesakes by the path or source folder, never by their order in the search."""
    groups = {}
    for path in candidates:
        for label in (path.name, path.stem):
            if not label or not label.strip('.'):
                continue
            for m in mentions(text, label):
                groups.setdefault(m.span(), []).append(path)
            if label == path.stem:
                break
    # Pepper.pdf is not a second request inside Salt and Pepper.pdf.
    end = -1
    for (a, b), paths in sorted(groups.items(), key=lambda x: (x[0][0], -x[0][1])):
        if b <= end:
            continue
        end = b
        before, after = text[:a], text[b:]
        if before.endswith('/'):
            paths = [p for p in paths if any(before.endswith(x.casefold().rstrip('/') + '/') and
                                             not before[:-len(x.rstrip('/'))-1].endswith('/')
                                             for x in folder_names(p.parent, places))]
        elif source := re.match(r'["\']? (?:from|in|under) (?:my |the )?["\']?', after):
            where = after[source.end():]
            hits = [(len(x), p) for p in paths for x in folder_names(p.parent, places)
                    if re.match(re.escape(x.casefold()) + r'(?![\w/-])', where)]
            if hits:
                paths = [p for length, p in hits if length == max(h[0] for h in hits)]
            elif after.lstrip('" ').startswith('from ') and re.match(rf'(?:{USUAL})\b', where):
                paths = []
        yield a, b, list(dict.fromkeys(paths))


def folder_names(folder, places):
    yield folder.as_posix()
    if folder.name and folder.name.casefold() not in places:
        yield folder.name
    for name, roots in places.items():
        if roots and folder.is_relative_to(roots[0]):
            yield (Path(name) / folder.relative_to(roots[0])).as_posix()


ANSWER = re.compile(r'(?i)(?:yes|ok(?:ay)?|both|(?:the )?(?:first|second|third|fourth|fifth|sixth|seventh|eighth|last|other|newest|one|two|three|four|[1-8])(?: one| file| folder)?(?: in .+)?)(?:,? please)?[.! ]*')


def answered(host, answer, group):
    """Apply a reply to the namesakes in the question, not to all search results."""
    import pointing
    label = re.sub(r'^(?:the )?one in ', '', answer)
    label = re.sub(r',? please$', '', label.rstrip('.! '))
    shown = pointing.current(host)
    # An ordinal only means something in the list actually presented. A
    # fresh search can return the same paths in an entirely different order.
    if not shown or shown.kind != 'files' or {Path(p) for p, _ in shown.keys} != set(group[:8]):
        named = [p for p in group if p.parent.name.casefold() == label]
        return named if len(named) == 1 else group
    if any(not was or pointing.stamp(p) != was for p, was in shown.keys):
        raise Unmatched('That file list changed. Find the file again.')
    paths = [Path(p) for p, _ in shown.keys]
    hits = pointing.resolve(shown, label, tuple(range(len(paths))))
    if hits and len(hits) == 1:
        return [paths[hits[0]]]
    return group


def pointed(host, text, found):
    import pointing
    shown = pointing.current(host)
    if not shown or shown.kind != 'files':
        return
    number = NUMBER.search(text)
    ref = number or REFERENCE.search(text)
    if ref and (number or shown.focus is not None):
        indices = pointing.resolve(shown, ref[0], tuple(range(len(shown.keys))))
        if indices is not None and len(indices) == 1:
            path, was = shown.keys[indices[0]]
            if not was or Path(path) not in found or pointing.stamp(path) != was:
                raise Unmatched('That file list changed. Find the file again.')
            return Path(path)


def continuation(text, how, start, end):
    """'Move a to X and [put] b in Y': the second source has its own destination."""
    if how not in ('copy', 'move') or not re.match(r'["\']? (?:to|onto|into|in|on) ', text[end:]):
        return False
    join = re.search(r' and (?:then )?(?:put )?(?:the |my )?["\']?$', text[:start])
    if not join:
        return False
    previous = None
    for previous in ACTION.finditer(text, 0, join.start()):
        pass
    return bool(previous and previous[1] == how and re.search(r' (?:to|onto|into|in|on) ', text[previous.end():join.start()]))


def fits(text, found, how, places, host, chosen):
    """The set of files he named. Distinct references may each authorize a separate step."""
    explicit = list(narrow(text, found, places))
    # Bind a file to its own act when several names occur. In particular
    # a rename's new name, or a copy's output, is not another source.
    acts = list(ACTION.finditer(text))
    verbs = {'delete': ('delete', 'remove'),
             'save': ('overwrite', 'replace'), 'write': ('change', 'edit', 'overwrite', 'replace'),
             'open': ('open', 'show')}.get(how, (how,))
    own = [m for m in acts if m[1] in verbs]
    exact = [(a, b, ps) for a, b, ps in explicit if any(m.end() == a for m in own)]
    if exact:
        # Continue an enumeration, not an unrelated name later in the job.
        for item in explicit:
            if (continuation(text, how, *item[:2]) or
                    any(re.fullmatch(r'["\']?(?:,| and) (?:and )?["\']?', text[end:item[0]]) for _, end, _ in exact)):
                exact.append(item)
        return exact
    if how in ('rename', 'copy', 'zip'):
        explicit = [(a, b, ps) for a, b, ps in explicit if not re.search(r'\b(?:to|as) ["\']?$', text[:a])]
    if explicit:
        for a, b, group in explicit:
            # A planner can also narrow its own search to just Pepper.pdf.
            if any(m.end() < a and re.fullmatch(r'[\w &-]+ ', text[m.end():a]) and
                   not re.search(r'\b(?:from|in|named|called|titled|with|and then)\b', text[m.end():a])
                   for m in own) and ENDING.search(text[a:b]) and len(explicit) == 1:
                return [(a, b, [])]
        return explicit
    named = list(ENDING.finditer(text))
    if named and not (len(named) == 1 and how in ('rename', 'copy', 'zip') and own and re.search(r'\b(?:to|as) [^,;]*$', text[own[0].end():named[0].start()])):
        return [(0, 0, [])]
    if p := pointed(host, text, found):
        return [(0, 0, [p])]
    if NUMBER.fullmatch(text):
        raise Unmatched('I need the file list you chose from. Find the file again.')
    if MANY.search(text) or RECENT.search(text):
        import system
        kind = re.search(r'\b(?:all|both|every|each|latest|newest|most recent) (?:of )?(?:the |my )?(\w+)', text)
        if kind:
            name = kind[1].removesuffix('s')
            endings = system.KINDS.get(system.CALLED.get(name, name))
            if endings:
                found = [p for p in found if p.suffix[1:].casefold() in endings]
        if RECENT.search(text) and not MANY.search(text) and len(found) > 1:
            dates = {p: p.stat().st_mtime_ns for p in found if p.exists()}
            latest = max(dates.values(), default=None)
            found = [p for p in dates if dates[p] == latest]
        return [(0, 0, found)]
    if REFERENCE.search(text):
        return []
    # Plain descriptions use words in the stems, not a guessed search string.
    subject = text
    if own and how not in ('write', 'save'):
        subject = re.split(r'[,;!?]|\s+(?:from|to|onto|into|on|in|as|with|then|and)\s+', text[own[0].end():], maxsplit=1)[0]
    terms = set(re.findall(r'[^\W_]+', subject)) - GENERIC - set(places)
    scores = [(len(terms.intersection(re.findall(r'[^\W_]+', p.stem.casefold()))), p) for p in found
              if not re.search(r'\d', subject) or words.same_numbers(subject, p.stem, filename=True)]
    best = max((score for score, p in scores), default=0)
    if best and (subject != text or not any(score for score, p in scores if p in chosen)):
        same = [p for score, p in scores if score == best]
        if set(chosen) <= set(same) and (len(chosen) > 1 or best < len(terms)):
            return [(0, 0, [p]) for p in chosen]
        return [(0, 0, same)]
    if terms and subject != text and not scores and re.search(r'\d', subject):
        return [(0, 0, [])]       # a different number in every file
    return []


# A document name belongs to the destination of an edit, not to the text
# being entered ("type minutes.txt here") or a new Save As name.
EDIT_AT = re.compile(r'\b(?:in|inside|into|on|onto|to|of|edit|update|change|open|overwrite|replace|^for) '
                     r'(?:the (?:start|end|top|bottom|beginning) of |(?:a |the )(?:new |first |last )?line (?:in|of) )?'
                     r'(?:(?:my |the )(?:(?:open|current|active) )?)?')
KIND = r'document|file|note|tab|worksheet|sheet|workbook'
LABEL = re.compile(rf'(?:(?P<kind>{KIND}) (?:named |called |titled )?["\u201c]?(?P<label>[^,:;!?"\u201d]{{1,100}}?)'
                   rf'(?=$|[,:;!?"\u201d]|\.?$| (?:and|then|to|in|on|with|write|type|put|add|change|append)\b)'
                   rf'|(?P<name>[\w ._-]{{1,100}}?) (?P<after>{KIND})\b|(?P<plain>minutes|notes)\b(?!\.\w))')


DISK_ACTION = r'(?:rename|move|copy|delete|remove|shift|upload|attach|save|export|put a copy of)'
EDIT_BOUNDARY = re.compile(rf'(?:[.,;] *(?:(?:and|then) )*| (?:and then|then|and) )'
                           rf'(?=(?:please )?(?:{DISK_ACTION}|write|type|put|append|add|change|edit|update|replace|in|on)\b)')


def document(text, visible=''):
    """A named destination, including a tab or a sheet without an extension."""
    # The target of "rename a.txt to b.txt" isn't where the typing goes,
    # regardless of which comes first. Keep joins inside a file name.
    if re.search(rf'\b{DISK_ACTION}\b', text):
        text = ', '.join(part for part in EDIT_BOUNDARY.split(text)
                         if not re.match(rf'{START}{DISK_ACTION}\b', part))
    import files_kept
    targets, indirect, end = [], [], 0
    # A filename can be the heading of the instruction, not its content.
    if (heading := re.match(r'("[^"]+"|[^\s:]+):\s+', text)) and files_kept.NAME.fullmatch(heading[1].strip('"')):
        targets.append(('file', heading[1].strip('"')))
        end = heading.end()
    for at in EDIT_AT.finditer(text):
        if at.start() < end:
            continue
        if at[0].startswith('to ') and re.search(r'\b(?:reply|respond) $', text[:at.start()]):
            continue  # A subject or recipient is not the document being edited.
        tail = text[at.end():].lstrip('"\u201c')
        # A file opened or read as the source is not the destination of
        # "put the first line of a.txt into b.txt".
        group = indirect if at[0].startswith(('open ', 'of ')) else targets
        # Do not turn "change X in a.txt" into a file named "X in a.txt".
        # A preposition *inside* the addressed name ("Back to School.txt")
        # must survive, even if another editor is called "School.txt".
        if match := files_kept.NAME.match(tail):
            # NAME can stop at the first extension in "notes.txt.md".
            stop = match.end()
            if more := re.match(r'(?:\.[\w-]+)+', tail[stop:]):
                stop += more.end()
            name = re.sub(rf'^(?:{KIND}) (?:called |named |titled )?', '', tail[match.start(1):stop])
            if re.search(r'\b(?:in|inside|on|into|onto) ', name):
                if at[0].startswith(('change ', 'replace ', 'update ')):
                    continue
                # In "change X to Y in file" and "I need you to write Y
                # in file", "to" does not introduce the filename.
                if at[0] == 'to ' and (re.match(r'(?:put|type|write|enter|add|insert|append) ', name)
                                       or re.search(r'\b(?:change|replace|update) [^,;:]+$', text[:at.start()])):
                    continue
            if re.search(r'\b(?:then|and) (?:copy|move|open|save|attach|upload) ', name):
                continue
            # "My" and "The" can be part of the literal title as well as
            # introductory words. Do not shorten a visible exact match.
            if visible and at[0].endswith((' my ', ' the ')) and name == text[at.end():at.end() + stop]:
                whole = at[0].split()[-1] + ' ' + name
                if whole == document_title(visible).casefold():
                    name = whole
            if where := re.match(rf'["\u201d]? (?:in|on|from) (?:my |the )?({USUAL})\b', tail[stop:]):
                name = f'{where[1]}/{name}'
            group.append(('file', name))
            end = len(text) - len(tail) + stop
        elif m := LABEL.match(tail):
            name = (m['label'] or m['name'] or m['plain']).strip(' .')
            if not name or name in ('this', 'that', 'a', 'an', 'new', 'a new', 'current', 'active', 'same', 'open', 'first', 'next', 'last'):
                continue
            if EDIT_AT.search(name) or re.search(r'\b(?:and|then) save\b', name):
                continue
            if m['plain'] and re.match(r' (?:app|field|box|section|that)\b', tail[m.end():]):
                continue
            if m['kind'] == 'note' and re.match(r'note (?:for|about|with|to)\b', tail):
                continue
            if m['after'] in ('document', 'file') and name == 'memo':
                continue
            group.append((m['kind'] or m['after'] or 'document', name))
    return targets or indirect


def writing(step):
    do = step['do']
    if do == 'key':
        key = str(step.get('keys', '')).casefold()
        return len(key) == 1 or key in ('ctrl+a', 'ctrl+v', 'ctrl+x', 'ctrl+s', 'ctrl+end', 'ctrl+home', 'shift+insert',
                                        'enter', 'space', 'backspace', 'delete', 'del', 'tab', 'ctrl+z', 'ctrl+y')
    if do == 'menu':
        return bool(re.search(r'\b(?:paste|cut|delete|save|replace|select all)\b', str(step.get('path')), re.I))
    if do in ('doc', 'cells', 'gdoc', 'gsheet'):
        return not any(k in step for k in ('read', 'find', 'count', 'sheet'))
    return do in ('set', 'type') or do == 'openfile' and not step.get('line') or do == 'sys' and step.get('act') == 'paste'


def matches_document(want, actual, places):
    if not actual:
        return False
    path = Path(actual)
    parent, _, name = want.rpartition('/')
    if name != path.name.casefold() and (name != path.stem.casefold() or Path(name).suffix):
        return False
    return not parent or any(parent == label.casefold() for label in folder_names(path.parent, places))


def document_title(title):
    """A dash before the extension belongs to the file, not to the app suffix."""
    import files_kept
    import manyeyes
    title = (title or '').strip(' *\u25cf\u2022')
    for separator in re.finditer(r'\s+[-–—|·:]\s+|$', title):
        if files_kept.NAME.fullmatch(title, 0, separator.start()):
            return title[:separator.start()]
    return manyeyes.document(title)


def other_document(system, files, places, name):
    """Evidence for a plain name: a window, a real search result or a file on disk."""
    if not system or getattr(getattr(system.host, 'terppilot', None), 'guest', None):
        return False
    if any(matches_document(name, document_title(title), places) for _, _, _, title in system.windows()):
        return True
    if any(matches_document(name, p, places) and os.path.isfile(p) for p in system.whole()):
        return True
    if not hasattr(files, 'disk_names'):
        return False
    roots = [p for k in ('documents', 'desktop', 'downloads', 'projects', 'onedrive') for p in places.get(k, ())]
    leaf = name.rsplit('/', 1)[-1]
    rows, _ = files.disk_names(roots, lambda n: n == leaf or n.startswith(leaf + '.'), time.perf_counter() + .4)
    return any(ext != 'folder' and matches_document(name, Path(d, n), places) for d, n, ext, *_ in rows)


def editor(host, window, step, targets, system, files, places):
    """Check what would receive the edit, not the name in the planner's last look."""
    import fresh
    import native
    import openfile
    import small
    import files_kept
    kind, want = targets[0]
    title = native.title(window.at['window_id']) if isinstance(window, fresh.Fresh) else window.title
    actual = document_title(title)
    office = getattr(host, 'office', None)
    paper = office and office.fits(window)
    code = openfile.fits(window)
    if not (code or paper or (getattr(window, 'app', '') or '').casefold() in ('notepad.exe', 'wordpad.exe')):
        if not files_kept.NAME.fullmatch(actual):
            return
        # "In Notes" can address a field. "In notes.txt" names a document,
        # even when the planner picked a form field in the wrong window.
        row = window.rows.get(step.get('id')) if step['do'] == 'set' else next(
            (r for r in window.rows.values() if r.get('focused')), None)
        if row and row.get('role') == 'Edit' and not any(files_kept.NAME.match(name) for _, name in targets):
            label = (row.get('label') or '').strip().casefold()
            if label and label != actual.casefold() and not re.search(r'\b(?:editor|document)\b|^text(?: area)?$', label):
                return
    if kind in ('sheet', 'worksheet') or kind == 'tab' and step['do'] in ('cells', 'gsheet'):
        if paper:
            sheet = office.ask(window, lambda app: (app.title(), app.names()) if hasattr(app, 'sheet') else None, 1.5, True)
            if not sheet:
                return
            actual, names = sheet
        else:
            tabs = [r for r in window.rows.values() if r.get('role') == 'TabItem']
            actual = next((r['label'] for r in tabs if r.get('selected')), '')
            names = [r['label'] for r in tabs]
        if want in map(str.casefold, names) and (actual.casefold() != want or str(step.get('on') or want).casefold() != want):
            raise small.Which(f'Which sheet should I edit? You named {words.shown(want)}.')
        return
    if code:
        import page
        box = openfile.box(window)
        if not box or step['do'] == 'set' and step.get('id') != box['id']:
            actual = ''
        else:
            actual = openfile.its_name(box)
            if any('/' in name for _, name in targets):
                try:
                    client = page.client()
                    actual, _ = openfile.tab(client.ElementFromHandle(window.at['window_id']), box['el'], client, title)
                except (page.comtypes.COMError, ValueError, AttributeError):
                    actual = ''
    elif paper:
        filed = office.filed(window)
        if filed and filed[0]:
            actual = filed[0]
    if any(matches_document(name, actual, places) for _, name in targets):
        return
    here = words.shown(Path(actual).name) if actual else 'the current document'
    if other_document(system, files, places, want):
        raise small.Which(f'I have {here} in front. Please bring {words.shown(want)} to the front. Which {kind} should I edit?')
    if files_kept.NAME.match(want):
        raise small.Which(f"I couldn't find {words.shown(want)}. Should I write in {here} or make a new file?")


def guard(host, how, paths=(), *, folder=None, step=None, output=None, order=None, window=None):
    """Check the resolved paths before any effect, even if no Order was recognized."""
    if how == 'editor' and (window is None or not writing(step)):
        return
    import pointing
    import small
    job = getattr(host, 'terppilot', None)
    raw = order if order is not None else getattr(job, 'file_order', '') or getattr(host, 'order', '') or getattr(job, 'order', '')
    current, _, previous = raw.partition(' user: ')
    # words.order puts earlier turns in chronological order after the reply.
    # Only the last request can be narrowed by an answer to this question.
    answer = ''
    if previous and not words.has_order(current):
        answer = current.strip().casefold()
        current = next((line for line in reversed(previous.split(' user: ')) if not ANSWER.fullmatch(line.strip())), current)
    text = ' '.join(current.casefold().replace('\\', '/').split())
    if not text:
        return
    system = getattr(host, 'system', None) or (getattr(host, 'addons', None) or {}).get('system')
    files = getattr(system, 'files', None)
    places = getattr(files, 'places', {})
    if how == 'editor':
        if target := document(text, getattr(window, 'title', '')):
            editor(host, window, step, target, system, files, places)
        return
    chosen = list(map(Path, paths))
    if how == 'save':
        # In a Save As only the output can be replaced, not the input.
        if as_ := re.search(r'\b(?:save|export)\b[^,;]*?\bas ', text):
            text = text[as_.end():]
        folder = chosen[0].parent
    if how == 'write' and (targets := [name for kind, name in document(text, chosen[0].name) if kind not in ('sheet', 'worksheet', 'tab')]):
        if any(not any(matches_document(name, p, places) for name in targets) for p in chosen):
            raise Unmatched(f'Find the document he named: {words.shown(targets[0])}.')
    found = system.whole() if hasattr(system, 'whole') else getattr(system, 'found', ())
    first = list(map(Path, came_from(host, chosen))) if getattr(job, 'file_trail', None) else chosen
    original = {old: p for p, old in zip(chosen, first) if p != old}
    possible = dict.fromkeys(map(Path, found))
    possible.update(dict.fromkeys(chosen))
    possible.update(dict.fromkeys(original))
    spans = fits(text, possible, how, places, host, chosen)
    picked = isinstance(step, pointing.Pick) and step.token is not None
    if len(chosen) == 1 and not original and how not in ('paste', 'write', 'save') and not picked:
        for start, end, group in spans:
            if end and chosen[0] in group and text[start:end] != chosen[0].name.casefold():
                check_stem(files, chosen[0], text, start, end)
                break
    if original:
        spans = [(a, b, list(dict.fromkeys(original.get(p, p) for p in ps))) for a, b, ps in spans]
    if spans and not picked:
        for i, (a, b, group) in enumerate(spans):
            if len(group) > 1 and not (MANY.search(text) and set(group) <= set(chosen)):
                if answer:
                    group = answered(host, answer, group)
                    if len(group) == 1:
                        spans[i] = a, b, group
                        continue
                group = [p for p in group if os.path.exists(p)]
                spans[i] = a, b, group
                if len(group) > 1:
                    pointing.files(host, group)
                    raise small.Which('Which file? ' + choices(group) + '?')
        allowed = list(dict.fromkeys(p for _, _, group in spans for p in group))
        if any(p not in allowed and old not in allowed for p, old in zip(chosen, first)):
            raise Unmatched('That is not the file you named. ' + ('Use ' + choices(allowed) if allowed else 'Find it by its full name and folder.'))
    if folder is not None:
        # A later correction can replace the literal destination. Use the
        # existing correction resolver rather than authorizing either name.
        if re.search(r'\b(?:actually|instead|wait|no|sorry|i mean)\b', text):
            amended = [o for o in orders(host) if o.how == how and o.to and not amiss(files, o, chosen)]
            if len(amended) == 1 and amended[0].to.casefold() in places:
                if destination(files, amended[0].to) != folder:
                    raise Unmatched('That is not the corrected destination.')
                return True
        return check_target(text, Path(folder), files, spans, chosen, output, getattr(job, 'file_results', None))


def disk_matches(files, path, matches, *, source=False, roots=False, local=False):
    """Test actual names, not possible endings guessed from his sentence.
    The index may be stale or may not have reached the chosen parent yet."""
    hits = set()
    dirs = getattr(files, 'dirs', ())
    if not local and not source:
        for d in list(dirs):
            if matches(os.path.basename(d).casefold()) and os.path.isdir(d):
                hits.add(Path(d))
    elif not local and isinstance(dirs, dict):
        for d, rows in list(dirs.items()):
            for row in rows or ():
                if row[1] != 'folder' and matches(row[0].casefold()) and (p := Path(d, row[0])).is_file():
                    hits.add(p)
    parents = {path.parent}
    if roots:
        parents.update(p for group in files.places.values() for p in group)
    for parent in parents:
        try:
            with os.scandir(parent) as entries:
                for entry in entries:
                    if matches(entry.name.casefold()) and (entry.is_file() if source else entry.is_dir()):
                        hits.add(Path(entry.path))
        except OSError as e:
            if parent == path.parent:
                raise Unmatched(f'I could not check {parent}. Nothing was changed.') from e
    return sorted(hits)


def check_stem(files, path, text, start, end):
    """A longer stem must cover this occurrence, not one in another instruction."""
    import small
    leaf = text[start:end]

    def longer(name):
        if leaf not in name:
            return False
        stem = os.path.splitext(name)[0]
        if len(stem) <= len(leaf):
            return False
        if any(m.start() <= start and end <= m.end() for m in mentions(text, stem)):
            return True
        # "the final report" also distinguishes report final from report.
        if stem.startswith(leaf + ' '):
            reverse = stem[len(leaf) + 1:] + ' ' + leaf
            return any(m.end() == end for m in mentions(text, reverse))
        return False

    if others := disk_matches(files, path, longer, source=True, local=text[:start].endswith('/')):
        raise small.Which('Which file? ' + choices([path, *others]) + '?')


def begins(rest, name):
    return bool(name) and rest.startswith(name) and not re.match(r'[\w/-]|\.\w', rest[len(name):])


def check_target(text, folder, files, spans, chosen, output, results):
    """A real directory can itself be a prefix of another real directory."""
    import small
    places = getattr(files, 'places', {})
    aliases = tuple(x.casefold() for x in folder_names(folder, places))
    starts = [b for a, b, group in spans if b and any(p in group for p in chosen)]
    # Only consider places *after* this name. A folder from an earlier
    # part (or a 'to' inside a filename) is not evidence for the target.
    tail = text[min(starts):] if starts else text
    for m in re.finditer(r'\b(to|onto|into|on|in|under|as) (?:the |my )?(?:a )?(?:new )?(?:folder (?:called |named )?|den ordner )?["\']?', tail):
        rest = tail[m.end():]
        if not m[0].endswith(('"', "'")):
            rest = spoken_path(rest)
        if output and m[1] in ('to', 'as'):
            names = [f'{a}/{output.name.casefold()}' for a in aliases]
            if folder == chosen[0].parent:
                names.append(output.name.casefold())
            if any(rest.startswith(x) and not re.match(r'[\w/-]|\.\w', rest[len(x):]) for x in names):
                return True
            if ENDING.search(re.split(r'[,;!?]|\s+(?:and|then)\s+', rest, maxsplit=1)[0]):
                raise Unmatched('That is not the name and folder you asked for the copy.')
        if m[1] == 'as':
            continue
        if m[1] in ('in', 'on') and re.search(r'\b(?:to|into|onto) ', re.split(r'[,;!?]|\s+(?:and|then)\s+(?!copy it|move it|put a copy)', rest, maxsplit=1)[0]):
            continue
        if m[1] in ('in', 'on') and re.search(r'(?:,|\b(?:and|then)) (?:please )?(?:(?:move|copy|put|send|drop) (?:it|them)|(?:put|make|drop) a copy)\b', rest):
            continue
        several = re.match(rf'(?:{USUAL})(?:(?:, and |, | and )(?:my |the )?(?:{USUAL}))+(?![\w/-])', rest)
        if several and set(aliases).intersection(re.findall(USUAL, several[0])):
            return True
        known = re.match(rf'({USUAL})(?=$|[ /.,!"?])', rest)
        match = next((a for a in aliases if begins(rest, a)), '')
        if not match and folder.parent.name:
            nested = f'{folder.parent.name} {folder.name}'.casefold()
            if begins(rest, nested):
                if there(files, nested) != folder:
                    raise Unmatched('That is not the folder you named. Use the complete folder name and path.')
                return True
        if match:
            suffix = rest[len(match):]
            parent = re.match(rf' folder (?:in|on|inside|under) (?:my |the )?({USUAL})\b', suffix)
            if parent and folder.parent not in places.get(parent[1], ()):
                raise Unmatched('That is not the folder you named. Use the complete folder name and path.')
            if suffix and not re.match(r'^[,;!?"\u201d\']|^\.(?: |$)', suffix):
                leaf = match.rsplit('/', 1)[-1]
                here = rest[len(match) - len(leaf):]
                longer = disk_matches(files, folder, lambda name: len(name) > len(leaf) and begins(here, name),
                                      roots=match in places, local='/' in match)
                if longer:
                    # A prefix is not a second choice. Give the planner the
                    # complete name to retry, without redirecting its step.
                    length = max(len(d.name.casefold()) for d in longer)
                    whole = [d for d in longer if len(d.name.casefold()) == length]
                    if len(whole) > 1:
                        raise small.Which('Which folder? ' + choices(whole) + '?')
                    name = words.shown(str(whole[0]))
                    if results is not None:
                        if (retry := results.get('folder_retry')) and retry[0] == text:
                            raise small.Which(retry[1])
                        results['folder_retry'] = text, f'Did you mean the folder {name}?'
                    raise Unmatched('Use the whole folder name: ' + name)
                if JOINS.match(suffix) and not folder.exists():
                    raise small.Which('What is the full name of the folder to create?')
            if not parent and match not in places and '/' not in match:
                same = [Path(d) for d in list(getattr(files, 'dirs', ())) if os.path.basename(d).casefold() == match and os.path.isdir(d)]
                if len(same) > 1:
                    raise small.Which('Which folder? ' + choices(same))
            return True
        if known and folder.parent in places.get(known[1], ()):
            if any(begins(rest, known[1] + sep + folder.name.casefold()) for sep in (', ', ' folder, ', ' folder ')):
                return True
        if not known and m[1] in ('in', 'on'):
            continue
        named = disk_matches(files, folder, lambda name: begins(rest, name), roots=True) if not known else []
        if known or named:
            # A second destination of this same source is joined directly to
            # the first, not through another file or another verb.
            length = len(known[1]) if known else max(len(d.name) for d in named)
            if re.match(r'["\']?(?: folder)? and (?:then )?(?:to|into|onto|in|on) ', rest[length:]):
                continue
            hint = choices([d for d in named if len(d.name) == length]) or 'the complete folder name and path.'
            raise Unmatched('That is not the folder you named. Use ' + hint)


def check_folder(host, files, how, folder, source=None, paths=None):
    """paths: with several orders of this kind, each file goes only where he sent that one."""
    some = [o for o in orders(host) if o.how == how]
    if paths is not None and len(some) > 1:
        some = [o for o in some if not amiss(files, o, paths)]
    if some and all(o.to and (named := there(files, o.to, source)) and named != folder for o in some):
        raise Trouble('That is not the folder you named. I left the files alone.')


def there(files, name, source=None):
    """Words that do not resolve to a real directory are not evidence against a choice."""
    try:
        folder = destination(files, name, source)
    except Trouble:
        return None
    return folder if name.casefold() in files.places or folder.is_dir() else None


def check_source(host, files, how, paths, *, named=False):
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
        # The literal parser sees only the first order when the verb is
        # implicit. Require both the actual second name and its checked target.
        if named and len(paths) == 1:
            text = ' '.join(host.order.partition(' user: ')[0].casefold().split())
            p = Path(paths[0])
            if any(continuation(text, how, *m.span()) for label in (p.name, p.stem) for m in mentions(text, label)):
                return
        raise Trouble(amiss(files, same[0], paths))


VERBS = dict(copy=r'(?i)\bcop(?:y|ies)\b', move=r'(?i)\bmov(?:e|ing)\b', rename=r'(?i)\brenam(?:e|ing)\b', unzip=r'(?i)\b(?:unzip|unpack|extract)\b')


def amiss(files, order, paths):
    """Why these files are not the ones of this order, or nothing."""
    whole = len(paths) == 1 and order.what.strip('"').casefold() == Path(paths[0]).stem.casefold()
    what, *source = [order.what] if whole else re.split(r'(?i) from ', order.what, maxsplit=1)
    path = Path(what.strip('"'))
    if path.is_absolute() and [Path(p) for p in paths] != [path]:
        return 'That is not the file you named.'
    if order.within:
        root = destination(files, order.within).resolve()
        if any(root not in Path(p).resolve().parents for p in paths):
            return 'That is not in the folder you asked me to search.'
    if source:
        folder = there(files, re.sub(r'(?i)^(?:the |my )', '', path_of(source[0])))
        if folder and any(Path(p).parent != folder for p in paths):
            return 'That is not the source folder you named.'
    if not whole and (name := order.filename()):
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


def record(host, how, paths, gone=(), *, members=None, sizes=None):
    """Private to the current request: neither a model's step fields nor a prior receipt count."""
    me = getattr(host, 'terppilot', None)
    if getattr(me, 'file_results', None) is not None:
        files, missed = [], []
        for i, path in enumerate(paths):
            try:
                now = stamp(path)
                if sizes is not None and (sizes[i] is None and not os.path.isdir(path) or
                                          sizes[i] is not None and (now[2] != sizes[i] or not os.path.isfile(path))):
                    missed.append(path)
                files.append((path, now))
            except OSError:
                missed.append(path)
        if missed or sizes is not None and len(files) != len(sizes):
            raise Trouble(unverified(missed))
        trail = getattr(me, 'file_trail', {})
        if how in ('move', 'rename') and len(gone) == len(files):
            for (new, now), old in zip(files, map(str, gone)):
                had, ident = trail.pop(os.path.normcase(old), (old, None))
                trail[os.path.normcase(str(new))] = had if ident == now[:2] else old, now[:2]
        me.file_results.pop('folder_retry', None)
        me.file_results[how] = files, tuple(gone), members
        # A later step may legitimately move or rename a previous arrival.
        # Every other destination must still be there at the end of the order.
        if sizes is not None or 'transfers' in me.file_results:
            transfers = me.file_results.setdefault('transfers', {})
            for old in gone:
                transfers[Path(old)] = None
            for path, now in files:
                transfers[Path(path)] = now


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


def unverified(paths):
    names = ', '.join(words.shown(Path(p).name) for p in paths)
    return f'I could not verify {names or "the file"} in the requested location.'


def missing(me, goal, window):
    if errors := me.file_results.get('file_errors'):
        return ' '.join(dict.fromkeys(errors.values()))
    order = request(goal)
    result = me.file_results.get(order.how) if order else None
    transfers = me.file_results.get('transfers')
    if result or transfers:
        files, gone, members = result or ((), (), None)
        receipts = transfers or dict(files)
        missed = []
        for path, before in receipts.items():
            if before is None:
                if os.path.lexists(path):
                    missed.append(path)
                continue
            try:
                if stamp(path) != before:
                    missed.append(path)
            except OSError:
                missed.append(path)
        if not transfers:
            missed.extend(p for p in gone if os.path.lexists(p))
        if missed:
            return unverified(missed)
    if not order:
        return ''
    if result:
        try:
            if files and (not members or all(os.path.isfile(p) and os.path.getsize(p) == size for p, size in members.items())):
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
