"""Local game files selected, named or open. Never a path or command supplied by the planner."""
import io
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import wave

import carry
import chores
import door
import media
from pc import Trouble
from pilot import No
import reflex
import tidy
import words


IMAGES = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tif', '.tiff', '.avif', '.tga', '.dds'}
MODELS = {'.obj', '.fbx', '.gltf', '.glb', '.blend', '.dae', '.anim', '.bvh', '.rbxm', '.rbxmx'}
PROJECT = {'.gd', '.tscn', '.tres', '.godot', '.lua', '.luau', '.rbxmx', '.rbxlx', '.cs', '.unity', '.prefab', '.asset', '.anim', '.json', '.js', '.ts', '.xml', '.yaml', '.yml', '.txt', '.html', '.cpp', '.h', '.py', '.ini', '.yy', '.gml'}
FORMATS = (*tidy.OPENS, 'TGA', 'DDS')
PIXELS = 32_000_000

# Only whole orders. No implicit current recording or old search results.
HERE = r"(?:in |from )?(?:(?:this|the|my) )?(?:open |current |selected |whole )?(?:folder|directory)"
THESE = rf"(?:(?:all|every|any|of|my|the|this|that|these|those|selected|marked|highlighted|animation|audio|sound|image|game) ){{0,6}}(?:these|those|them|it|this|that|selection|files?|textures?|pictures?|images?|photos?|sprites?|models?|frames?|animations?|gifs?|screenshots?|pngs?|sounds?|audio|samples?|clips?|wavs?|assets?|ones?)(?: (?:here|in here|{HERE}))?"
TO = r"(?:as|in ?to|over to|to|in)"
EDGE = r"(?:\d{2,4}|[1248] ?k|ten twenty four|one thousand (?:and )?twenty four)"
POWER = r"power(?:s)? of (?:two|2)"
SIZE = re.compile(rf"(?:batch )?(?:make|resize|scale|shrink|convert|set|downsize) {THESE} (?:(?:down |up )?to )?(?:exactly )?(?P<edge>{EDGE})(?: ?(?:by|x) ?(?P<other>{EDGE}))?(?: ?(?:pixels?|px))?(?: square)?(?: and (?:a |make (?:them |it )?)?{POWER})?(?: each)?")
BACKGROUND = r"(?:the |its |a )?(?:(?:solid|plain|white|green|black) )?(?:backgrounds?|backdrop)"
TRIM = rf"(?:cut|remove|trim|strip)(?: off| out| away)? (?:the |any )?(?:leading and trailing )?(?:silence|dead air)(?: (?:off|from|on|in|out of) {THESE})?"
LOOP = rf"(?:make {THESE} (?:a (?:seamless |smooth )?)?loop(?: seamlessly| smoothly)?|loop {THESE}(?: seamlessly)?|make (?:a )?(?:seamless |smooth )?loop (?:out of|from|of) {THESE})"
LABEL = r"(?:(?:with|and (?:put|add|write|use)) (?:(?:the|a) )?(?:title|text|words)(?: of)?|titled|called|that says|saying|and (?:call|title) it)"
MATCH = r"(?:like|to (?:look like|match)|the same (?:way )?as|so (?:they|it) (?:look like|match(?:es)?)|to be like)"
PEERS = r"(?:(?:the )?(?:names?|naming|numbering|naming convention) of )?(?:the )?(?:others|rest|other (?:ones|files|models|textures|file ?names|sounds)|naming (?:style|scheme|convention|pattern))"
PATTERNS = {key: re.compile(pattern) for key, pattern in {
    'cut': rf"(?:cut|take|remove|delete|get rid of)(?: out)? {BACKGROUND}(?: out)?(?: (?:of|on|from|in|for) {THESE})?|make {BACKGROUND}(?: (?:of|on|in) {THESE})? transparent",
    'sheet': rf"(?:combine|put|merge|pack|make|turn|convert|stitch) {THESE}(?: together)? (?:in ?to|to|as|in) (?:a |one |a single )?sprite ?sheet|(?:make|create|build|generate|export|assemble)(?: me)? (?:a |one )?sprite ?sheet (?:out of|of|from|with|for|using) {THESE}|pack {THESE} into a sheet",
    'loop': rf"(?:{TRIM} (?:and |then |and then )?)?{LOOP}|{LOOP} and {TRIM}",
    'trim': TRIM,
    'leading': rf"(?:cut|remove|trim|strip|take)(?: off| out| away)? (?:only |just )?(?:the |any )?(?:(?:leading|initial|starting) (?:silence|dead air)|(?:silence|dead air) (?:only )?(?:at|from|off) (?:the )?(?:start|beginning|front))(?: (?:of|off|from|on|in) {THESE})?",
    'louder': rf"(?:make {THESE} (?:a (?:little|bit) )?louder|(?:boost|increase|raise|turn up) (?:the )?(?:volume|gain) (?:of|on|in) {THESE})",
    'crop': rf"(?:auto ?crop(?: {THESE})?|(?:crop|trim)(?: {THESE})? (?:(?:down )?to|so it only keeps) (?:just )?(?:(?:the |its )?(?:visible )?(?:contents?|part|pixels|subject)|what(?:'s| is) visible)|(?:crop|trim|remove)(?: off| away)? (?:the )?(?:transparent|empty) (?:edges|border|space|padding)(?: around the content)?(?: (?:off|from|around|in) {THESE})?)",
    'ogg': rf"(?:batch )?(?:turn|convert|export|save|encode|make) {THESE}(?: all)? {TO} (?:an? )?o ?g ?g(?: vorbis)?(?: files?| format)?",
    'audit': rf"(?:(?:which|what|are there any|are any of|show me|list|find)(?: of)? {THESE}(?: (?:are|that are|is|exceed))? (?:too (?:big|large|high res) for roblox|(?:over|bigger than|larger than|above) (?:4 ?k|4096)(?: pixels?)?(?: for roblox)?)|(?:check|audit|scan) {THESE} for roblox(?: texture)?(?: size)?(?: limits?)?)",
    'names': rf"(?:(?:re ?name|name|number) {THESE} {MATCH}|match) {PEERS}(?: (?:here|in here|{HERE}))?",
    'zip': rf"compress {HERE}(?: (?:in ?to|as) a zip(?: file)?)?|(?:zip|zip up|archive|pack up) (?:{HERE}|{THESE})(?: up)?|(?:put|pack|compress) (?:{HERE}|{THESE}) in(?:to)? (?:a |one )?zip(?: file)?|(?:make|create)(?: me)? a zip(?: file)? (?:out of|of|from|for) (?:{HERE}|{THESE})",
    'thumb': rf"(?:(?:make|create|generate|design)(?: me)? (?:a |an? game |a roblox )?thumbnail(?: (?:out of|from|of|using|with|for) {THESE})?|(?:turn|make|convert) {THESE} (?:in ?to|to) a thumbnail) {LABEL} .+",
    'uses': rf"(?:where (?:is|are) {THESE} (?:(?:actually|currently|being) ){{0,2}}(?:used|referenced)|where (?:do we use|did i use) {THESE}|(?:find|search|show me|list) (?:all )?(?:references to|usages? of|uses of|where) {THESE}(?: is used)?|(?:what uses|which (?:files|scenes|scripts) use) {THESE})(?: in (?:this|the|my) (?:project|folder|game))?",
}.items()}


AUDIO = {'trim', 'leading', 'louder', 'ogg', 'loop'}
PROPERTIES = {
    'dimensions': r'(?:pixel )?(?:dimensions|resolution|size|width|height)',
    'alpha': r'transparency|alpha(?: channel)?',
    'colors': r'(?:colou?r )?palette|colou?rs',
    'duration': r'duration|length',
    'channels': r'channels|channel count',
    'clip': r'clipping',
}
INFO = set(PROPERTIES)
EXT = '|'.join(sorted(x[1:] for x in IMAGES | media.SOUND))
VIEWERS = {'mspaint.exe', 'photos.exe', 'microsoft.photos.exe', 'photosapp.exe', 'aseprite.exe',
           'paintdotnet.exe', 'krita.exe', 'photoshop.exe', 'vlc.exe', 'audacity.exe', 'wmplayer.exe',
           'microsoft.media.player.exe', 'music.ui.exe', 'mediaplayer.exe', 'irfanview.exe', 'i_view64.exe'}
FILE = re.compile(rf'(?i)(?:["“]([^"”\n]+?\.(?:{EXT}))["”]|(?<![\w./\\:])((?:[a-z]:[\\/][^:*?<>|"\n]*?|/?[\w.\\/()-]+)\.(?:{EXT}))(?=$|[\s?!.,]))')
NOUN = r"(?:file|sprite|texture|image|photo|picture|png|sound|audio|sample|clip|wav|track)"
ONE = rf"(?:it|this|that|(?:(?:this|that|the|my) )?(?:(?:selected|open|current|marked) )?{NOUN}(?: file| clip| sample)?)"
# Short, noun-only questions in either order: "sample duration", "dimensions of this".
SHORT = {op: re.compile(rf"(?:{ONE}(?:'s)? (?:{prop})|(?:{prop}) (?:of |for )?{ONE})") for op, prop in PROPERTIES.items()}
COMPOUND = re.compile(r"\b(sprite|texture) image\b")
CONTEXT = re.compile(rf"\b({NOUN}) (?:on (?:the )?screen|in (?:the |my )?viewer|i(?:'m| am) (?:viewing|looking at|playing)|i(?:'ve| have)? (?:got )?(?:picked|selected|open|opened|marked))\b")
COUNTED = re.compile(r'\b(these|those|the selected) (\d{1,3}|eight)(?: selected)?\b')
WHAT = r"(?:what(?:'s|s| is| are)?|which|tell me|give me|show me|check|get|list)"
DETAIL = r"(?:the |its )?(?:pixel )?(?:dimensions|resolution|size|width|height|width and height)"
PALETTE = r"(?:the |its )?(?:main |dominant |(?:most )?common )?(?:colou?rs|(?:colou?r )?palette)"
TRANSPARENCY = r"(?:(?:transparent|see through)(?: background| pixels)?|transparency|alpha(?: channel)?)"
STEREO = r"(?:mono|stereo)(?: or (?:stereo|mono))?"
QUESTIONS = {key: re.compile(pattern) for key, pattern in {
    'dimensions': (rf"how (?:big|large|wide|tall|many pixels (?:wide|tall|wide and tall)) is {ONE}(?: in pixels)?"
                   rf"|{WHAT} {DETAIL}(?: in pixels)?(?: (?:of |for |is |are )?{ONE})?(?: in pixels)?|{WHAT} {DETAIL} does {ONE} have"),
    'alpha': (rf"is (?:the |its )?background(?: (?:of|on|in) {ONE})? (?:transparent|opaque)(?: (?:on|in) {ONE}| here)?"
              rf"|(?:is )?{ONE}(?:'s background)? (?:is )?(?:transparent|opaque)(?: or (?:opaque|does it have a solid background))?"
              rf"|(?:does )?(?:the background of )?{ONE} (?:have|has|use) (?:an? |any )?{TRANSPARENCY}(?: in (?:its|the) background)?"
              rf"|is there (?:any |a )?{TRANSPARENCY}(?: in {ONE})?"),
    'colors': (rf"(?:{WHAT} )?{PALETTE}(?: (?:are |are used (?:most )?|used |show up most |make up )?"
               rf"(?:(?:in|of|on|for|from) )?(?:the palette of )?{ONE}(?:'s (?:colou?r )?palette)?"
               rf"| does {ONE} (?:use|have)| is {ONE} using| are used)?(?: the main colou?rs)?"),
    'duration': rf"how long (?:is {ONE}|does {ONE} (?:last|run)|{ONE} (?:lasts|runs))|how many seconds (?:long )?(?:is|are in) {ONE}|{WHAT} (?:the |its )?(?:length|duration)(?: (?:of |for |is )?{ONE})?",
    'channels': (rf"(?:is {ONE}|{ONE} is) (?:in )?{STEREO}|how many (?:audio )?channels (?:does {ONE} have|are (?:there )?in {ONE})"
                 rf"|mono or stereo|stereo or mono|does {ONE} have (?:one|1) channel or (?:two|2)|are there {STEREO} channels in {ONE}"
                 rf"|are (?:the channels (?:on|in) {ONE}|{ONE}'s channels) {STEREO}|{WHAT} (?:the )?channels (?:on|in|of) {ONE}"
                 rf"|{WHAT} channels does {ONE} (?:use|have)"),
    'clip': (rf"(?:(?:does|did) {ONE} (?:clip|distort from clipping)|{ONE} clips)(?: anywhere| when it plays)?"
             rf"|(?:is {ONE}|{ONE} is) (?:clipping|clipped|going to clip)(?: anywhere)?|(?:is there|check for) (?:any )?clipping(?: (?:on|in) {ONE}| here)?"
             rf"|check {ONE} for clipping|does {ONE} have (?:any )?clipping"),
}.items()}


def shown(window):
    """Only a filename in a viewer's title, not the title of a web page or an email."""
    if (getattr(window, 'app', '') or '').lower() not in VIEWERS:
        return ''
    title = (getattr(window, 'title', '') or '').strip().removeprefix('• ').lstrip('*')
    m = re.fullmatch(rf'(?i)([^|<>?"*]+?\.(?:{EXT}))(?:\s+(?:[-–—|]|@)\s+.*)?', title)
    return m[1] if m else ''


def parse(said, window):
    """Protect the filename from punctuation cleanup and parse the order around it."""
    if not said or len(said) > 320:
        return
    name = ''
    said = re.sub(rf'(?i)(?<=\w) dot (?=(?:{EXT})\b)', '.', said)
    if m := FILE.search(said):
        name = m[1] or m[2]
        said = said[:m.start()] + 'this file' + said[m.end():]
    text = reflex.plain(said)
    if media.editor(window):
        text = re.sub(r'^use (?:the |my )?(?:last )?saved (?:copy|file|version) (?:and )?', '', text)
    if not chores.folders(window) and not name:
        name = shown(window)
        if not name:
            return
    text = re.sub(r'\bartwork\b', 'image', text)
    text = re.sub(r'\b(this|that) one\b', r'\1', text).replace('visible area', 'visible content')
    # Keep the kind of file when dropping a redundant noun or the viewer qualifier.
    text = CONTEXT.sub(r'\1', COMPOUND.sub(r'\1', text)).removesuffix(' nothing else')
    if name:
        text = re.sub(rf'(?<= )(?:open|viewer) (?={NOUN}\b)', '', text)
    count = None
    if 'sheet' in text and (m := COUNTED.search(text)):
        count = 8 if m[2] == 'eight' else int(m[2])
        text = text[:m.start()] + m[1] + text[m.end():]
    job = request(text)
    if not job:
        return
    op, edge = job
    if name:
        if op not in INFO | AUDIO | {'size', 'crop', 'cut', 'sheet'} or re.search(r'\b(?:folder|directory)\b', text):
            return
        sound = op in AUDIO or op in ('duration', 'channels', 'clip')
        if Path(name).suffix.lower() not in (media.SOUND if sound else IMAGES):
            return
    return text, op, edge, name, count


def quick(said, window):
    job = parse(said, window)
    if not job:
        return False
    text, op, _, name, _ = job
    if not name and (op in INFO or op == 'louder'):
        sounds = op in ('duration', 'channels', 'clip', 'louder')
        kinds = media.SOUND if sounds else IMAGES
        if not re.search(r'\b(?:sprite|texture|image|photo|picture|png|sounds?|audio|samples?|wavs?|files?|folder)\b', text):
            # "Make it louder" normally controls playback; "how long is it" could mean anything.
            if not getattr(window, 'at', None):
                return False
            try:
                _, marked = view(window)
            except (OSError, Trouble):
                return False
            return bool(marked) and all(p.suffix.lower() in kinds for p in marked)
    return True


def request(text):
    def pixels(s):
        if s.endswith('k'):
            return int(s[0]) * 1024
        return int(s) if s.isdecimal() else 1024

    question = re.sub(r'^(?:tell me|check|see|find out) (?:(?:if|whether) |(?=how |what ))', '', text)
    for op, pattern in QUESTIONS.items():
        if pattern.fullmatch(question) or SHORT[op].fullmatch(question):
            return op, None
    if text in ('to ogg', 'to o g g', 'convert to ogg', 'export to ogg'):
        return 'ogg', None
    if match := SIZE.fullmatch(text):
        edge = pixels(match['edge'])
        if not match['other'] or pixels(match['other']) == edge:
            return 'size', edge
    if re.fullmatch(rf'sprite ?sheet (?:from|of) {THESE}', text):
        return 'sheet', None
    for op, pattern in PATTERNS.items():
        if pattern.fullmatch(text):
            return op, None
    return None


def local(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x441400:
        raise Trouble(f"{path.name} is a link or online only. Use local files instead.")
    return info


def identity(path):
    info = local(path)
    if not stat.S_ISREG(info.st_mode):
        raise Trouble(f"{path.name} is not a regular file.")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def location(top):
    if not top.is_absolute() or top.parent == top or '..' in top.parts:
        raise Trouble('Open a local folder in Explorer and select the files there.')
    if os.name == 'nt':
        import native
        if not re.fullmatch('[a-zA-Z]:', top.drive) or native.k.GetDriveTypeW(top.anchor) not in (2, 3):
            raise Trouble('Choose files on a local drive.')
    for parent in (*reversed(top.parents), top):
        local(parent)


def view(window):
    raw, marked = carry.shows(window.at['window_id'], '', selection=True)
    top, selected = Path(raw), [Path(p) for p in marked]
    location(top)
    if any(p.parent != top for p in selected):
        raise Trouble('Select files from just one local folder.')
    if len(selected) == 1 and stat.S_ISDIR(local(selected[0]).st_mode):
        return selected[0], []
    return top, chores.in_order(selected)


def named(owner, window, name):
    """One exact local name: the open folder, otherwise the existing in-memory file list."""
    path = Path(name)
    if path.is_absolute():
        if ':' in str(path)[len(path.drive):] or any(p.endswith((' ', '.')) for p in path.parts):
            raise Trouble('Use a regular local filename.')
        location(path.parent)
        return path
    if path.name != name or ':' in name:
        raise Trouble('Give the full local path or select the file in Explorer.')
    if chores.folders(window):
        root, _ = view(window)
        hits = [p for p in root.iterdir() if p.name.casefold() == name.casefold()]
        if len(hits) == 1:
            return hits[0]
    system = owner.host.addons.get('system')
    if system:
        files = system.files
        files.hurry.set()
        files.fresh()
        if not files.waited(0) and all(e.is_set() for e in files.ready.values()):
            with files.lock:
                hits = [] if files.rest or files.dirty else [
                    Path(d) / row[0] for d, rows in files.dirs.items() for row in rows if row[0].casefold() == name.casefold()]
            if len(hits) == 1:
                location(hits[0].parent)
                return hits[0]
    raise Trouble(f'I need the exact location of {name}. Select it in Explorer or give its full path.')


def walk(root, check, *, search=False):
    """Never follow a link out of the reviewed folder. A ZIP must be complete or fail."""
    todo, seen = [root], 0
    while todo:
        d = todo.pop()
        local(d)
        for path in d.iterdir():
            check()
            seen += 1
            if seen > 20000:
                raise Trouble('Too many files to check. Choose a smaller folder.')
            if search and (path.name.startswith('.') or path.name in ('node_modules', 'Library', 'Temp')):
                continue
            info = local(path)
            if stat.S_ISDIR(info.st_mode):
                todo.append(path)
            elif stat.S_ISREG(info.st_mode):
                yield path
            else:
                raise Trouble(f'I cannot read {path.name} as a local file.')


def uses(root, sound, check):
    """Report matching filenames and line numbers, not code. Unity scenes usually use the sidecar GUID."""
    tests = [rf'(?<![\w.-]){re.escape(sound.name)}(?![\w.-])']
    meta = sound.with_name(sound.name + '.meta')
    if os.path.lexists(meta) and identity(meta)[2] < 100000:
        if m := re.search(r'(?m)^guid: ([0-9a-f]{32})\b', meta.read_text('utf-8', errors='replace')):
            tests.append(rf'\b{m[1]}\b')
    pattern = re.compile('|'.join(tests), re.I)
    hits, budget, skipped = [], 64 << 20, 0
    for p in walk(root, check, search=True):
        if p.suffix.lower() not in PROJECT:
            continue
        n = identity(p)[2]
        if n > min(4 << 20, budget):
            skipped += 1
            continue
        budget -= n
        with p.open(encoding='utf-8-sig', errors='replace') as f:
            for i, line in enumerate(f, 1):
                if pattern.search(line):
                    hits.append(f'{p.relative_to(root)}, line {i}')
                    break
    found = '; '.join(hits[:12]) or 'none found'
    extra = f' and {len(hits)-12} more' if len(hits) > 12 else ''
    left = f' Skipped {skipped} large files.' if skipped else ''
    return f'Text references to {sound.name} under {root.name}: {found}{extra}. Binary and dynamic references may not show up.{left}'


def names(root, paths):
    """Continue one clear numbered sequence, retaining its separators, padding and suffix."""
    suffix = paths[0].suffix.lower()
    if any(p.suffix.lower() != suffix for p in paths):
        raise Trouble('Select files of just one kind to match their names.')
    peers = set(paths)
    groups = {}
    for p in root.iterdir():
        if p not in peers and p.suffix.lower() == suffix and (m := re.fullmatch(r'(.*?)([0-9]{1,9})([^0-9]*)', p.stem)) and stat.S_ISREG(local(p).st_mode):
            groups.setdefault((m[1], m[3]), []).append(m[2])
    choices = [key for key, ns in groups.items() if len(ns) >= 2]
    if len(choices) != 1:
        raise Trouble('I need one clear naming pattern, like Rock_01 and Rock_02, beside the selected files.')
    prefix, tail = choices[0]
    nums = groups[choices[0]]
    last, width = max(map(int, nums)), min(map(len, nums))
    return [root / f'{prefix}{last+i:0{width}d}{tail}{p.suffix}' for i, p in enumerate(paths, 1)]


def picture(path):
    from PIL import Image, ImageOps
    with Image.open(path, formats=FORMATS) as im:
        if getattr(im, 'n_frames', 1) > 1:
            raise Trouble(f'{path.name} moves. Make a sprite sheet to keep all its frames.')
        if im.width * im.height > PIXELS:
            raise Trouble(f'{path.name} is too large to edit here.')
        return ImageOps.exif_transpose(im).convert('RGBA')


def cut(im, *, white=False):
    """Flood only from the edges, preserving interior colours. On a scene estimate a centred foreground instead."""
    import cv2
    import numpy as np
    from PIL import Image
    rgb = np.asarray(im.convert('RGB'))
    corners = rgb[::max(1, im.height-1), ::max(1, im.width-1)].reshape(-1, 3).astype(int)
    key = np.full(3, 255) if white else np.median(corners, axis=0).astype(int)
    alpha = np.array(im.getchannel('A'))
    if (abs(corners-key).max(axis=1) <= 24).sum() >= 3:
        mask = np.pad(cv2.inRange(rgb, tuple((key-24).tolist()), tuple((key+24).tolist())), 1, constant_values=255)
        cv2.floodFill(mask, None, (0, 0), 128)
        alpha[mask[1:-1, 1:-1] == 128] = 0
        method = 'edge background removed'
    elif white:
        raise Trouble('I could not confirm a white background at the corners.')
    else:
        scale = min(1, 640 / max(im.size))
        w, h = round(im.width*scale), round(im.height*scale)
        if min(w, h) < 8:
            raise Trouble('I need a larger subject or a plain background.')
        small = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA) if scale < 1 else rgb
        x, y = max(1, w//32), max(1, h//32)
        mask = np.zeros((h, w), dtype=np.uint8)
        cv2.grabCut(small, mask, (x, y, w-2*x, h-2*y), None, None, 4, cv2.GC_INIT_WITH_RECT)
        keep = cv2.resize((mask & 1) * 255, im.size, interpolation=cv2.INTER_LINEAR)
        np.minimum(alpha, keep, out=alpha)
        method = 'estimated the centre subject; check the edges'
    if not alpha.any():
        raise Trouble('I found no subject to keep against this background.')
    im.putalpha(Image.fromarray(alpha))
    return im, method


def sheet(paths, check, *, columns=None, white=False, stills=False):
    from PIL import Image, ImageOps
    count = width = height = 0
    for p in paths:
        check()
        with Image.open(p, formats=FORMATS) as im:
            frames = getattr(im, 'n_frames', 1)
            if stills and frames != 1:
                raise Trouble('Select one still image per frame.')
            count += frames
            w, h = im.size
            if im.getexif().get(274, 1) >= 5:
                w, h = h, w
            width, height = max(width, w), max(height, h)
    columns = columns or math.ceil(math.sqrt(count))
    size = width * columns, height * math.ceil(count / columns)
    if count < 2 or math.prod(size) > PIXELS:
        raise Trouble('Choose at least two frames that together fit in a 32 megapixel sheet.')
    result, i = Image.new('RGBA', size), 0
    for p in paths:
        with Image.open(p, formats=FORMATS) as im:
            for frame in range(getattr(im, 'n_frames', 1)):
                check()
                im.seek(frame)
                one = ImageOps.exif_transpose(im).convert('RGBA')
                if white:
                    one, _ = cut(one, white=True)
                result.paste(one, (width * (i % columns) + (width-one.width)//2, height * (i//columns) + (height-one.height)//2))
                i += 1
    return result, f'{count} frames in {columns} columns, {width} by {height} per cell'


def thumbnail(im, title):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    result = ImageOps.fit(im.convert('RGB'), (1920, 1080), Image.Resampling.LANCZOS)
    pen = ImageDraw.Draw(result)
    font = ImageFont.truetype('arialbd.ttf' if os.name == 'nt' else 'DejaVuSans-Bold.ttf', 156)
    size = min(156, int(156 * 1740 / max(1, font.getlength(title))))
    if size < 52:
        raise Trouble('That title would be too small to read. Give me a shorter one.')
    pen.text((960, 62), title, font=font.font_variant(size=size), anchor='mt', fill='white', stroke_width=max(3, size//18), stroke_fill='black')
    return result


def picture_info(path, op):
    from PIL import Image
    with Image.open(path, formats=FORMATS) as src:
        if src.width * src.height > PIXELS:
            raise Trouble('That picture is too large to check here.')
        frames = getattr(src, 'n_frames', 1)
        src.load()
        w, h = src.size
        if src.getexif().get(274, 1) >= 5:
            w, h = h, w
        if op == 'dimensions':
            return f'{w} by {h} pixels, {path.stat().st_size:,} bytes' + (f', {frames} frames' if frames > 1 else '')
        im = src.convert('RGBA')
        first = 'First frame: ' if frames > 1 else ''
        alpha = im.getchannel('A')
        low, high = alpha.getextrema()
        if op == 'alpha':
            channel = 'A' in src.getbands() or 'transparency' in src.info
            if low == 255:
                return first + ('Fully opaque despite the alpha channel' if channel else 'Fully opaque, no alpha channel')
            if not high:
                return first + 'Entirely transparent'
            corners = [alpha.getpixel((x, y)) for x in (0, im.width - 1) for y in (0, im.height - 1)]
            where = 'All four corners are transparent' if not any(corners) else f'{corners.count(0)} of 4 corners are transparent'
            return first + where + (', with fully transparent pixels' if low == 0 else '; partial transparency only')
        if not high:
            return first + 'No visible colours'
        rgb = im.convert('RGB')
        # Exact counts on pixel art. Bound both work and memory on photographs.
        if low == 0:
            rgb.paste((0, 0, 0), mask=alpha.point(lambda a: 255 if a == 0 else 0))
        pairs = rgb.getcolors(4096)
        if pairs is None:
            # Keep transparent RGB out of the palette even on a full-colour sprite.
            im.thumbnail((256, 256), Image.Resampling.NEAREST)
            visible = [p[:3] for p in im.get_flattened_data() if p[3]]
            if not visible:
                raise Trouble('Too few visible pixels for a palette.')
            strip = Image.new('RGB', (len(visible), 1))
            strip.putdata(visible)
            pairs = strip.quantize(8).convert('RGB').getcolors()
            first += 'Approximate palette: '
        else:
            hidden = alpha.histogram()[0] if low == 0 else 0
            pairs = [(n - hidden if c == (0, 0, 0) else n, c) for n, c in pairs]
            first += 'Most common colours: '
        return first + ', '.join('#%02X%02X%02X' % c for n, c in sorted(pairs, reverse=True)[:8] if n)


def cropped(im):
    from PIL import Image, ImageChops
    alpha = im.getchannel('A')
    if alpha.getextrema()[0] < 255:
        box = alpha.getbbox()
    else:
        # Never guess at the subject of a photograph. Only trim a uniform margin.
        rgb = im.convert('RGB')
        box = ImageChops.difference(rgb, Image.new('RGB', rgb.size, rgb.getpixel((0, 0)))).getbbox()
        if box and (0 in box[:2] or box[2] == im.width or box[3] == im.height):
            raise Trouble('No clear margin. I cannot tell background from content at the edges.')
    if not box:
        raise Trouble('I found no content to keep.')
    if box == (0, 0, im.width, im.height):
        raise Trouble('The content already reaches the edges.')
    return im.crop(box)


LIMIT = 64 << 20


def ffmpeg(source, out=None):
    """Only streams: never let an input file name a URL or another local file."""
    ff = shutil.which('ffmpeg.exe' if os.name == 'nt' else 'ffmpeg')
    if not ff:
        raise Trouble('That needs FFmpeg. Say "install ffmpeg", then start me again.')
    encode = ['-c:a', 'libvorbis', '-q:a', '5', '-f', 'ogg'] if out else ['-c:a', 'pcm_s16le', '-fs', str(LIMIT), '-f', 'wav']
    cmd = [ff, '-nostdin', '-loglevel', 'error', '-xerror', '-protocol_whitelist', 'pipe', '-i', 'pipe:0', '-map', '0:a:0', '-map_metadata', '-1', *encode, 'pipe:1']
    # Reading a header can leave the OS descriptor ahead of Python's buffer.
    # Seek outside that buffer before handing the descriptor to the child.
    source.seek(0, os.SEEK_END)
    source.seek(0)
    try:
        r = subprocess.run(cmd, stdin=source, stdout=out or subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        raise Trouble('FFmpeg took too long reading that sound.')
    if r.returncode:
        raise Trouble('FFmpeg could not read or convert that sound.')
    return r.stdout


def samples(source):
    """Read integer WAVs directly, keeping the original rails for the clipping check."""
    import numpy as np
    try:
        f = wave.open(source, 'rb')
    except (wave.Error, EOFError):
        raw = ffmpeg(source)
        if len(raw) >= LIMIT:
            raise Trouble('That sound is too long to check as a game sample.')
        # A WAV written to a pipe has no length until the pipe closes.
        f = wave.open(io.BytesIO(raw), 'rb')
        streamed = True
    else:
        streamed = False
    with f:
        rate, channels, width = f.getframerate(), f.getnchannels(), f.getsampwidth()
        stride = channels * width
        if not 1 <= channels <= 8 or width not in (1, 2, 3, 4):
            raise Trouble('Choose a sound with at most eight channels.')
        data = f.readframes(LIMIT // stride + 1)
        if len(data) > LIMIT:
            raise Trouble('That sound is too long to check as a game sample.')
        if not rate or not data or len(data) % stride or not streamed and len(data) != f.getnframes() * stride:
            raise Trouble('The sound is empty or cut short.')
        if width == 1:
            pcm = np.frombuffer(data, 'u1').astype('<i2') - 128
        elif width == 3:
            b = np.frombuffer(data, 'u1').reshape(-1, 3)
            pcm = (b[:, 2].view('i1').astype('i4') << 16) | (b[:, 1].astype('i4') << 8) | b[:, 0]
        else:
            pcm = np.frombuffer(data, f'<i{width}')
        return rate, pcm.reshape(-1, channels), 1 << (8 * width - 1)


def duration(frames, rate):
    return '1 second' if frames == rate else f'{frames/rate:.6g} seconds'


def sound_info(path):
    with path.open('rb') as f:
        rate, data, rail = samples(f)
    channels = {1: 'mono', 2: 'stereo'}.get(data.shape[1], f'{data.shape[1]} channels')
    clipped = int(data.min()) <= -rail or int(data.max()) >= rail - 1
    level = 'Full-scale samples: possible clipping' if clipped else 'No full-scale samples detected'
    return f'{duration(len(data), rate)}, {channels}, {rate} Hz. {level}'


def audio(path, out, op):
    import numpy as np
    with path.open('rb') as source:
        rate, data, rail = samples(source)
        if op == 'ogg':
            ffmpeg(source, out)
            out.seek(0)
            header = out.read(128)
            if not header.startswith(b'OggS') or b'vorbis' not in header:
                raise Trouble('FFmpeg did not make an Ogg Vorbis file.')
            out.seek(0)
            actual, read, _ = samples(out)
            if (actual != rate or read.shape[1] != data.shape[1] or abs(len(read) - len(data)) > 1024
                    or not read.any() and data.any()):
                raise Trouble('The decoded Ogg did not match the original sound.')
            return f'Ogg Vorbis, {duration(len(read), actual)}'
    if op == 'louder':
        peak = max(-int(data.min()), int(data.max()))
        if not peak or peak >= rail * .98:
            raise Trouble('That sound is silent or has no headroom for more gain.')
        data = np.rint(data.astype('f4') * min(2 * 32768 / rail, 32112 / peak)).astype('<i2')
    else:
        if rail != 32768:
            data = (data.astype('f4') * (32768 / rail)).clip(-32768, 32767).astype('<i2')
        active = data.any(axis=1) if op == 'leading' else ((data > 100) | (data < -100)).any(axis=1)
        if not active.any():
            raise Trouble(f'{path.name} has only silence.')
        first = int(active.argmax())
        if op == 'leading' and not first:
            raise Trouble('There is no silence at the start.')
        data = data[first:None if op == 'leading' else len(data)-active[::-1].argmax()]
    if op == 'loop':
        n = min(rate//40, len(data)//4)
        if n < 2:
            raise Trouble(f'{path.name} is too short to loop.')
        mix = np.linspace(0, 1, n)[:, None]
        seam = ((1-mix)*data[-n:] + mix*data[:n]).astype('<i2')
        data = np.concatenate((data[n:-n], seam))
    return save_wave(out, data, rate)


def save_wave(out, data, rate):
    import numpy as np
    with wave.open(out, 'wb') as f:
        f.setparams((data.shape[1], 2, rate, 0, 'NONE', ''))
        f.writeframes(data)
    out.seek(0)
    actual, read, _ = samples(out)
    if actual != rate or not np.array_equal(read, data):
        raise Trouble('The saved samples did not match the edit.')
    return duration(len(read), actual)


def save_png(out, im, title=''):
    from PIL import Image, ImageChops, PngImagePlugin
    info = PngImagePlugin.PngInfo()
    if title:
        info.add_text('Title', title)
    im.save(out, 'PNG', pnginfo=info)
    out.seek(0)
    with Image.open(out, formats=['PNG']) as saved:
        saved.load()
        if saved.size != im.size or saved.mode != im.mode or ImageChops.difference(saved, im).getbbox(alpha_only=False):
            raise Trouble('The saved pixels did not match the picture.')


def run(owner, window):
    from PIL import Image

    def check():
        if owner.halt or door.left() or getattr(owner.host.terppilot, 'halted', False):
            raise Trouble('Stopped working on game files.')

    said = (owner.host.order or '').split(' user: ')[0]
    job = parse(said, window)
    if not job:
        raise Trouble('Tell me what to do with the files selected in Explorer.')
    text, op, edge, name, count = job
    check()
    if edge is not None:
        if not 1 <= edge <= 4096:
            raise Trouble('Choose a size up to 4096 pixels per side.')
        if edge & (edge-1) and re.search(POWER, text):
            raise Trouble('Choose a power of two, for example 1024.')
    title = ''
    if op == 'thumb':
        match = re.search(rf'\b{LABEL}\b[: ,]*(.+)', said, re.I)
        title = words.shown(match[1]).rstrip('.') if match else ''
        if match and re.match(r'and (?:put|add|write)', match[0], re.I):
            title = re.sub(r' (?:on|to|over) (?:it|that|the thumbnail|the image)$', '', title, flags=re.I)
        title = title.strip(' “”"')
        if not title:
            raise Trouble('What title should I put on the thumbnail?')

    if name:
        path = named(owner, window, name)
        root, marked = path.parent, [path]
    else:
        root, marked = view(window)
    folder = not marked or (not name and op not in ('names', 'thumb') and re.search(r'\b(?:folder|directory)\b', text))
    if op in INFO:
        if len(marked) != 1:
            raise Trouble('Select one file or tell me its name.')
        path = marked[0]
        before = identity(path)
        try:
            if path.suffix.lower() in IMAGES and op in ('dimensions', 'alpha', 'colors'):
                answer = picture_info(path, op)
            elif path.suffix.lower() in media.SOUND and op in ('duration', 'channels', 'clip'):
                answer = sound_info(path)
            else:
                raise Trouble('That is not the right kind of file for this question.')
        except (OSError, ValueError, EOFError, SyntaxError, wave.Error, Image.DecompressionBombError) as exc:
            raise Trouble(f'I could not read {path.name}. The file may be damaged.') from exc
        check()
        if identity(path) != before:
            raise Trouble('The file changed while I was reading it.')
        return f'On disk, {path.name}: {answer}.'
    if not marked and op in AUDIO | {'crop', 'size', 'sheet'} and not re.search(r'\b(?:folder|directory|all|every)\b', text):
        raise Trouble('Select the files or ask for the whole folder.')
    if not marked and re.search(r'\b(?:selected|marked|highlighted|selection)\b', text):
        raise Trouble('Select the files in Explorer first.')
    if op == 'zip' and folder:
        paths = chores.in_order(walk(root, check))
    else:
        allowed = media.SOUND if op in AUDIO or op == 'uses' else IMAGES
        if op == 'names':
            allowed = IMAGES | media.SOUND | MODELS
        if op in AUDIO | {'size', 'sheet', 'crop', 'cut'} and not name:
            if re.search(r'\bpngs?\b', text):
                allowed = allowed & {'.png'}
            if re.search(r'\bwavs?\b', text):
                allowed = allowed & {'.wav'}
        if op == 'names' and not marked:
            raise Trouble('Select only the files that need new names.')

        def listed():
            return chores.in_order(p for p in root.iterdir() if p.suffix.lower() in allowed and stat.S_ISREG(local(p).st_mode))

        if folder:
            paths = listed()
        else:
            paths = marked
            if op != 'zip' and any(p.suffix.lower() not in allowed for p in paths):
                raise Trouble('The selection includes files of the wrong type. Select only the ones to work on.')
    if not paths:
        raise Trouble('No matching files here. Select the files to work on in Explorer.')
    if count is not None and count != len(paths):
        raise Trouble(f'You asked for {count} files but I see {len(paths)}. Select the right frames first.')
    if len(paths) > 1 and not folder and op in AUDIO | {'size', 'crop'} and re.search(r'\b(?:it|this|that)\b', text):
        raise Trouble('More than one file is selected. Select just the one you mean.')
    if len(paths) > 500:
        raise Trouble('Select at most 500 files so you can review them all.')
    if op in ('thumb', 'uses') and len(paths) != 1:
        raise Trouble('Select just one screenshot.' if op == 'thumb' else 'Select just one sound.')
    before = {p: identity(p) for p in paths}
    if op == 'uses':
        return uses(root, paths[0], check)
    if op == 'audit':
        # https://devforum.roblox.com/t/4k-texture-rendering/4316229
        large = []
        for p in paths:
            check()
            with Image.open(p, formats=FORMATS) as im:
                if max(im.size) > 4096:
                    large.append(f'{p.name} ({im.width} by {im.height})')
        return f'Over the Roblox 4096 per side streaming limit, out of {len(paths)}: ' + (', '.join(large) or 'none') + '. Other uses and devices may render smaller.'

    label = dict(thumb=f'Thumbnail: {title}', sheet='Sprite sheet', size=f'{edge} by {edge}', cut='Cutout',
                 crop='Cropped', names='Numbered copies', zip='ZIP', ogg='Ogg Vorbis', trim='Trimmed',
                 leading='Start trimmed', louder='Louder', loop='Trimmed loop')[op]
    taken = set()

    def free(path):
        return Path(tidy.free(str(path), taken))

    if op == 'zip':
        dest = [free(root.with_name(root.name + '.zip') if folder else root / (root.name + '.zip'))]
    elif op == 'names':
        dest = names(root, paths)
    elif op == 'sheet':
        dest = [free(root / 'Sprite sheet.png')]
    else:
        ending = '.ogg' if op == 'ogg' else '.wav' if op in AUDIO else '.png'
        tag = '' if op == 'ogg' else ' - ' + ('Thumbnail' if op == 'thumb' else label)
        dest = [free(root / (p.stem + tag + ending)) for p in paths]

    together = op in ('sheet', 'zip')
    if len(paths) > 1 or op in ('names', 'zip') or folder:
        rows = [f'{p.relative_to(root)} → {dest[0 if together else i].name}' for i, p in enumerate(paths)]
        if len('\n'.join(rows)) > 29000:
            raise Trouble('The whole list will not fit on the approval card. Choose fewer files.')
        if not owner.host.approve(f'{label} from {len(paths)} files in {root.name}, keeping originals', many=rows):
            raise No('you said no')
        check()
        if (view(window) != (root, marked) or folder and op != 'zip' and paths != listed()
                or any(identity(p) != old for p, old in before.items())):
            raise Trouble('The folder, selection or files changed. Ask again to review the current list.')

    def pour(source, output, count):
        while chunk := source.read(1 << 20):
            check()
            output.write(chunk)
            count += len(chunk)
        return count

    def fill(out):
        details = label
        if op == 'zip':
            items = [(p, str(p.relative_to(root.parent if folder else root))) for p in paths]
            media.archive(out, items, pour)
        elif op == 'names':
            with source.open('rb') as f:
                if pour(f, out, 0) != before[source][2]:
                    raise Trouble('The original changed while I copied it.')
        elif op in AUDIO:
            details = audio(source, out, op)
        else:
            if op == 'sheet':
                im, details = sheet(paths, check)
            else:
                im = picture(source)
                if op == 'size':
                    im = im.resize((edge, edge), Image.Resampling.NEAREST)
                elif op == 'crop':
                    im = cropped(im)
                    details = f'{im.width} by {im.height} pixels'
                elif op == 'cut':
                    im, details = cut(im)
                else:
                    im = thumbnail(im, title)
            save_png(out, im, title)
        check()
        if any(identity(p) != before[p] for p in (paths if together else [source])):
            raise Trouble('An original changed while I worked.')
        if os.path.lexists(to):
            raise Trouble(f'{to.name} was taken. I did not replace it.')
        return details

    new = []
    try:
        for source, to in zip(paths, dest):
            check()
            if identity(source) != before[source] or os.path.lexists(to):
                raise Trouble('The files changed; I stopped before writing over anything.')
            details = chores.write(str(to), fill)
            new.append(str(to))
    except (OSError, ValueError, EOFError, SyntaxError, RuntimeError, Trouble, wave.Error, Image.DecompressionBombError) as exc:
        kept = f' {len(new)} copies made before that can be undone.' if new else ''
        raise Trouble(f"Could not finish {source.name}: {str(exc).rstrip('.')}.{kept}") from exc
    finally:
        if new:
            owner.ready(new, label)
    result = f'{dest[0].name} ({details})' if len(new) == 1 else f'{len(new)} copies: {label}'
    return f'Made {result} in {dest[0].parent.name}. Kept the originals.'
