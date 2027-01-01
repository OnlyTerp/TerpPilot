"""Game files in the front Explorer tab. A chore, never a path or command supplied by the planner."""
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

# Only whole orders, and only in Explorer. No implicit current recording or old search results.
HERE = r"(?:in |from )?(?:(?:this|the|my) )?(?:open |current |selected |whole )?(?:folder|directory)"
THESE = rf"(?:(?:all|any|of|my|the|this|that|these|those|selected|marked|highlighted|animation|audio|sound|image|game) ){{0,6}}(?:these|those|them|it|this|that|selection|files?|textures?|pictures?|images?|sprites?|models?|frames?|animations?|gifs?|screenshots?|pngs?|sounds?|audio|samples?|clips?|wavs?|assets?|ones?)(?: (?:here|in here|{HERE}))?"
TO = r"(?:as|in ?to|over to|to|in)"
EDGE = r"(?:\d{2,4}|[1248] ?k|ten twenty four|one thousand (?:and )?twenty four)"
POWER = r"power(?:s)? of (?:two|2)"
SIZE = re.compile(rf"(?:batch )?(?:make|resize|scale|shrink|convert|set|downsize) {THESE} (?:(?:down |up )?to )?(?P<edge>{EDGE})(?: ?(?:by|x) ?(?P<other>{EDGE}))?(?: ?(?:pixels?|px))?(?: square)?(?: and (?:a |make (?:them |it )?)?{POWER})?(?: each)?")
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
    'ogg': rf"(?:batch )?(?:turn|convert|export|save|encode|make) {THESE}(?: all)? {TO} (?:an? )?o ?g ?g(?: vorbis)?(?: files?| format)?",
    'audit': rf"(?:(?:which|what|are there any|are any of|show me|list|find)(?: of)? {THESE}(?: (?:are|that are|is|exceed))? (?:too (?:big|large|high res) for roblox|(?:over|bigger than|larger than|above) (?:4 ?k|4096)(?: pixels?)?(?: for roblox)?)|(?:check|audit|scan) {THESE} for roblox(?: texture)?(?: size)?(?: limits?)?)",
    'names': rf"(?:(?:re ?name|name|number) {THESE} {MATCH}|match) {PEERS}(?: (?:here|in here|{HERE}))?",
    'zip': rf"compress {HERE}(?: (?:in ?to|as) a zip(?: file)?)?|(?:zip|zip up|archive|pack up) (?:{HERE}|{THESE})(?: up)?|(?:put|pack|compress) (?:{HERE}|{THESE}) in(?:to)? (?:a |one )?zip(?: file)?|(?:make|create)(?: me)? a zip(?: file)? (?:out of|of|from|for) (?:{HERE}|{THESE})",
    'thumb': rf"(?:(?:make|create|generate|design)(?: me)? (?:a |an? game |a roblox )?thumbnail(?: (?:out of|from|of|using|with|for) {THESE})?|(?:turn|make|convert) {THESE} (?:in ?to|to) a thumbnail) {LABEL} .+",
    'uses': rf"(?:where (?:is|are) {THESE} (?:(?:actually|currently|being) ){{0,2}}(?:used|referenced)|where (?:do we use|did i use) {THESE}|(?:find|search|show me|list) (?:all )?(?:references to|usages? of|uses of|where) {THESE}(?: is used)?|(?:what uses|which (?:files|scenes|scripts) use) {THESE})(?: in (?:this|the|my) (?:project|folder|game))?",
}.items()}


def request(text):
    def pixels(s):
        if s.endswith('k'):
            return int(s[0]) * 1024
        return int(s) if s.isdecimal() else 1024

    if match := SIZE.fullmatch(text):
        edge = pixels(match['edge'])
        if not match['other'] or pixels(match['other']) == edge:
            return 'size', edge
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


def view(window):
    raw, marked = carry.shows(window.at['window_id'], '', selection=True)
    top, selected = Path(raw), [Path(p) for p in marked]
    if not top.is_absolute() or top.parent == top or '..' in top.parts or any(p.parent != top for p in selected):
        raise Trouble('Open a local folder in Explorer and select the files there.')
    if os.name == 'nt':
        import native
        if not re.fullmatch('[a-zA-Z]:', top.drive) or native.k.GetDriveTypeW(top.anchor) not in (2, 3):
            raise Trouble('Choose files on a local drive.')
    for parent in (*reversed(top.parents), top):
        local(parent)
    if len(selected) == 1 and stat.S_ISDIR(local(selected[0]).st_mode):
        return selected[0], []
    return top, chores.in_order(selected)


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
    taken = {p.name.casefold() for p in root.iterdir()}
    out = []
    for p in paths:
        last += 1
        while (candidate := f'{prefix}{last:0{width}d}{tail}{p.suffix}').casefold() in taken:
            last += 1
        taken.add(candidate.casefold())
        out.append(root / candidate)
    return out


def picture(path):
    from PIL import Image, ImageOps
    with Image.open(path, formats=FORMATS) as im:
        if getattr(im, 'n_frames', 1) > 1:
            raise Trouble(f'{path.name} moves. Make a sprite sheet to keep all its frames.')
        if im.width * im.height > PIXELS:
            raise Trouble(f'{path.name} is too large to edit here.')
        return ImageOps.exif_transpose(im).convert('RGBA')


def cut(im):
    """Flood only from the edges, preserving interior colours. On a scene estimate a centred foreground instead."""
    import cv2
    import numpy as np
    from PIL import Image
    rgb = np.asarray(im.convert('RGB'))
    corners = rgb[::max(1, im.height-1), ::max(1, im.width-1)].reshape(-1, 3).astype(int)
    key = np.median(corners, axis=0).astype(int)
    alpha = np.array(im.getchannel('A'))
    if (abs(corners-key).max(axis=1) <= 24).sum() >= 3:
        mask = np.pad(cv2.inRange(rgb, tuple((key-24).tolist()), tuple((key+24).tolist())), 1, constant_values=255)
        cv2.floodFill(mask, None, (0, 0), 128)
        alpha[mask[1:-1, 1:-1] == 128] = 0
        method = 'edge background removed'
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


def sheet(paths, check):
    from PIL import Image, ImageOps
    count = width = height = 0
    for p in paths:
        check()
        with Image.open(p, formats=FORMATS) as im:
            count += getattr(im, 'n_frames', 1)
            w, h = im.size
            if im.getexif().get(274, 1) >= 5:
                w, h = h, w
            width, height = max(width, w), max(height, h)
    columns = math.ceil(math.sqrt(count))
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


def audio(path, out, op):
    """FFmpeg gets only a stream, no network or playlist access. Keep channels and rate; never treat a pause inside a sample as silence to cut."""
    import numpy as np
    ff = shutil.which('ffmpeg.exe' if os.name == 'nt' else 'ffmpeg')
    if not ff:
        raise Trouble('That needs FFmpeg. Say "install ffmpeg", then start me again.')
    ogg = op == 'ogg'
    limit = 64 << 20
    encode = ['-c:a', 'libvorbis', '-q:a', '5', '-f', 'ogg'] if ogg else ['-c:a', 'pcm_s16le', '-fs', str(limit), '-f', 'wav']
    cmd = [ff, '-nostdin', '-loglevel', 'error', '-xerror', '-protocol_whitelist', 'pipe', '-i', 'pipe:0', '-map', '0:a:0', '-map_metadata', '-1', *encode, 'pipe:1']
    try:
        with path.open('rb') as source:
            r = subprocess.run(cmd, stdin=source, stdout=out if ogg else subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        raise Trouble(f'FFmpeg took too long reading {path.name}.')
    if r.returncode:
        raise Trouble(f'FFmpeg could not convert {path.name}.')
    if ogg:
        out.seek(0)
        header = out.read(128)
        if not header.startswith(b'OggS') or b'vorbis' not in header:
            raise Trouble('FFmpeg did not make an Ogg Vorbis file.')
        return 'Ogg Vorbis'
    if len(r.stdout) >= limit:
        raise Trouble('That sound is too long to trim as a game sample.')
    with wave.open(io.BytesIO(r.stdout)) as f:
        rate, channels = f.getframerate(), f.getnchannels()
        data = np.frombuffer(f.readframes(f.getnframes()), '<i2').reshape(-1, channels)
    active = ((data > 100) | (data < -100)).any(axis=1)
    if not active.any():
        raise Trouble(f'{path.name} has only silence.')
    data = data[active.argmax():len(data)-active[::-1].argmax()]
    n = min(rate//40, len(data)//4) if op == 'loop' else 0
    if op == 'loop' and n < 2:
        raise Trouble(f'{path.name} is too short to loop.')
    with wave.open(out, 'wb') as f:
        f.setparams((channels, 2, rate, 0, 'NONE', ''))
        f.writeframesraw(data[n:len(data)-n])
        if n:
            # Move the seam inside the clip. The last mixed frame now leads into the first untouched frame.
            mix = np.linspace(0, 1, n)[:, None]
            f.writeframes(((1-mix)*data[-n:] + mix*data[:n]).astype('<i2'))
    return f'{(len(data)-n)/rate:.2f} seconds'


def run(owner, window):
    from PIL import Image, PngImagePlugin

    def check():
        if owner.halt or door.left() or getattr(owner.host.terppilot, 'halted', False):
            raise Trouble('Stopped working on game files.')

    said = (owner.host.order or '').split(' user: ')[0]
    text = reflex.plain(said)
    job = request(text) if len(text) <= 220 else None
    if not job:
        raise Trouble('Tell me what to do with the files selected in Explorer.')
    op, edge = job
    if edge is not None and (edge > 4096 or edge < 16 or edge & (edge-1)):
        raise Trouble('Choose a power of two from 16 to 4096, for example 1024.')
    title = ''
    if op == 'thumb':
        match = re.search(rf'\b{LABEL}\b[: ,]*(.+)', said, re.I)
        title = words.shown(match[1]).rstrip('.') if match else ''
        if match and re.match(r'and (?:put|add|write)', match[0], re.I):
            title = re.sub(r' (?:on|to|over) (?:it|that|the thumbnail|the image)$', '', title, flags=re.I)
        title = title.strip(' “”"')
        if not title:
            raise Trouble('What title should I put on the thumbnail?')

    root, marked = view(window)
    folder = not marked or (op not in ('names', 'thumb') and re.search(r'\b(?:folder|directory)\b', text))
    if not marked and re.search(r'\b(?:selected|marked|highlighted|selection)\b', text):
        raise Trouble('Select the files in Explorer first.')
    if op == 'zip' and folder:
        paths = chores.in_order(walk(root, check))
    else:
        allowed = media.SOUND if op in ('ogg', 'loop', 'trim', 'uses') else IMAGES
        if op == 'names':
            allowed = IMAGES | media.SOUND | MODELS
        if op == 'names' and not marked:
            raise Trouble('Select only the files that need new names.')
        if folder:
            paths = chores.in_order(p for p in root.iterdir() if p.suffix.lower() in allowed and stat.S_ISREG(local(p).st_mode))
        else:
            paths = marked
            if op != 'zip' and any(p.suffix.lower() not in allowed for p in paths):
                raise Trouble('The selection includes files of the wrong type. Select only the ones to work on.')
    if not paths:
        raise Trouble('No matching files here. Select the files to work on in Explorer.')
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

    label = dict(thumb=f'Thumbnail: {title}', sheet='Sprite sheet', size=f'{edge} by {edge}', cut='Cutout', names='Numbered copies', zip='ZIP', ogg='Ogg Vorbis', trim='Trimmed', loop='Trimmed loop')[op]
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
        ending = dict(ogg='.ogg', loop='.wav', trim='.wav').get(op, '.png')
        tag = '' if op == 'ogg' else ' - ' + ('Thumbnail' if op == 'thumb' else label)
        dest = [free(root / (p.stem + tag + ending)) for p in paths]

    together = op in ('sheet', 'zip')
    if len(paths) > 1 or op in ('names', 'zip') or folder:
        rows = [f'{p.relative_to(root)} → {dest[0 if together else i].name}' for i, p in enumerate(paths)]
        if len('\n'.join(rows)) > 29000:
            raise Trouble('The whole list will not fit on the approval card. Choose fewer files.')
        if not owner.host.approve(f'{label} from {len(paths)} files in {root.name}, keeping originals', many=rows):
            raise No('you said no')
        if view(window) != (root, marked) or any(identity(p) != old for p, old in before.items()):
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
        elif op in ('loop', 'ogg', 'trim'):
            details = audio(source, out, op)
        else:
            if op == 'sheet':
                im, details = sheet(paths, check)
            else:
                im = picture(source)
                if op == 'size':
                    im = im.resize((edge, edge), Image.Resampling.LANCZOS)
                elif op == 'cut':
                    im, details = cut(im)
                else:
                    im = thumbnail(im, title)
            info = PngImagePlugin.PngInfo()
            if title:
                info.add_text('Title', title)
            im.save(out, 'PNG', pnginfo=info)
            out.seek(0)
            with Image.open(out, formats=['PNG']) as saved:
                if saved.size != im.size:
                    raise Trouble('The picture came out the wrong size.')
                saved.verify()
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
    except (OSError, ValueError, EOFError, SyntaxError, RuntimeError, Trouble, Image.DecompressionBombError) as exc:
        kept = f' {len(new)} copies made before that can be undone.' if new else ''
        raise Trouble(f"Could not finish {source.name}: {str(exc).rstrip('.')}.{kept}") from exc
    finally:
        if new:
            owner.ready(new, label)
    result = f'{dest[0].name} ({details})' if len(new) == 1 else f'{len(new)} copies: {label}'
    return f'Made {result} in {dest[0].parent.name}. Kept the originals.'
