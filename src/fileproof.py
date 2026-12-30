"""A request for a file on disk is not satisfied by clipboard contents or a label in Explorer."""
import os
from pathlib import Path
import re
from typing import NamedTuple

from pc import Trouble


USUAL = r'desktop|downloads|documents|pictures|videos|music|screenshots|recordings'
START = r'(?:(?:can|could|would|will) you )?(?:please )?'
PLACE = r'(?:over )?(?:to|into|onto|on|in) (?:the |my )?'
TRANSFER = re.compile(rf'(?i){START}(copy|move) (?:(?:the )?files? )?(.{{1,500}}) {PLACE}("[^"]+"|[^"]{{1,300}})')
OTHER = re.compile(rf'(?i){START}(paste|unzip|unpack|extract|download|save|rename) (.+)')
DEST = re.compile(rf'(?i)(?:(.+) )?{PLACE}("[^"]+"|[^"]+)')
NAME = re.compile(r'(?i)[^"\\/]+\.\w{1,12}')
CLAIM = re.compile(r"(?i)\b(?:copied|moved|pasted|renamed|unpacked|unzipped|extracted|saved|downloaded|done|finished|completed|it's (?:in|on)|is (?:in|on))\b")


class Order(NamedTuple):
    how: str
    what: str
    to: str

    def filename(self):
        """An explicit file name, not just the last word of 'April report.txt'."""
        what = re.split(r'(?i) from ', self.what, maxsplit=1)[0]
        if self.how == 'save':
            what = re.split(r'(?i)(?:^| )as ', what, maxsplit=1)[-1]
        what = re.sub(r'(?i)^(?:the |my )?(?:file )?', '', what).strip('"')
        return what if NAME.fullmatch(what) else ''


def request(raw):
    """Only his words. Never turn the target of 'copy the link to the clipboard' into a folder."""
    raw = (raw or '').strip().rstrip('.!?').strip()
    if m := TRANSFER.fullmatch(raw):
        how, what, to = m.groups()
        what = re.sub(r'(?i) over$', '', what)
        if re.fullmatch(r'(?i)(?:windows )?clipboard', to):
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
    if how in ('unzip', 'extract', 'unpack'):
        how = 'unzip'
    if how != 'rename' and not Path(to).is_absolute() and not to.startswith('"'):
        to = re.sub(r'(?i) folder$', '', to)
        if re.match(rf'(?i)(?:{USUAL}) (?:forward |back)?slash ', to):
            to = re.sub(r'(?i) (?:forward |back)?slash ', '/', to)
    return Order(how, what, to.strip(' "'))


def ordered(host):
    # The order may include a previous turn. Never derive a destination from it.
    return request((getattr(host, 'order', '') or '').partition(' user: ')[0])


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


def check_folder(host, files, how, folder, source=None):
    order = ordered(host)
    if order and order.how == how and order.to and destination(files, order.to, source) != folder:
        raise Trouble('That is not the folder you named. I left the files alone.')


def check_source(host, files, how, paths):
    """A planner can choose a search result, but not substitute a different named file."""
    order = ordered(host)
    if not order or order.how not in ('copy', 'move', 'rename', 'unzip'):
        return
    if how != order.how:
        raise Trouble('That is not the file operation you asked for.')
    what, *source = re.split(r'(?i) from ', order.what, maxsplit=1)
    path = Path(what.strip('"'))
    if path.is_absolute() and [Path(p) for p in paths] != [path]:
        raise Trouble('That is not the file you named.')
    if source:
        folder = destination(files, re.sub(r'(?i)^(?:the |my )', '', source[0]))
        if any(Path(p).parent != folder for p in paths):
            raise Trouble('That is not the source folder you named.')
    if name := order.filename():
        asked = {n.strip(' "') for n in re.split(r',\s*(?:and )?| and ', name.casefold())}
        chosen = {Path(p).name.casefold() for p in paths}
        if chosen not in (asked, {name.casefold()}):
            raise Trouble('That is not the file you named.')


def stamp(path):
    s = os.stat(path)
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


def record(host, how, paths, gone=(), *, members=None):
    """Private to the current request: neither a model's step fields nor a prior receipt count."""
    me = getattr(host, 'terppilot', None)
    if getattr(me, 'file_results', None) is not None:
        try:
            me.file_results[how] = [(p, stamp(p)) for p in paths], tuple(gone), members
        except OSError:
            raise Trouble('I could not verify the file in the requested location.')


def renamed(host, old, new):
    order = ordered(host)
    if order and order.how == 'rename' and order.to:
        name = order.to.casefold()
        if order.filename() and order.filename().casefold() != Path(old).name.casefold():
            return
        if Path(new).name.casefold() not in (name, name + Path(old).suffix.casefold()):
            return
    record(host, 'rename', [new], [old] if Path(old) != Path(new) else [])


def missing(me, goal, window):
    order = request(goal)
    if not order:
        return ''
    explorer = getattr(window, 'app', '').casefold() == 'explorer.exe'
    named = order.to and (re.fullmatch(rf'(?i)(?:{USUAL})(?:[\\/].*)?', order.to) or Path(order.to).is_absolute())
    if order.how in ('rename', 'unzip') and not (named or explorer or order.filename() or re.search(r'(?i)\b(?:archive|zip|file)\b', order.what)):
        return ''
    if order.how in ('copy', 'move', 'paste', 'save'):
        file = explorer or order.filename() or re.search(r'(?i)\b(?:files?|folder|selection)\b', order.what)
        if not (named or file and order.to or order.how == 'save' and order.filename()):
            return ''
    if result := me.file_results.get(order.how):
        files, gone, members = result
        try:
            if (files and all(stamp(path) == before for path, before in files) and not any(map(os.path.lexists, gone))
                    and (not members or all(os.path.isfile(p) and os.path.getsize(p) == size for p, size in members.items()))):
                return ''
        except OSError:
            pass
    return 'I could not verify the file in the requested location.'
