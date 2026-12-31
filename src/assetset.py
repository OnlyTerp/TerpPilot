"""One reviewed set of exports from Explorer. No planner paths, scripts or edits to the sources."""
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import wave
import zipfile

import assets
import chores
import door
import media
from pc import Trouble
from pilot import No, Unsure


FIELDS = {'icons': {'sizes', 'cut'}, 'thumbs': {'sizes', 'second'}, 'sheet': {'columns', 'count', 'cut'},
          'clips': {'count'}, 'sort': set()}
DRAWINGS = {'.kra', '.ora'}
KINDS = {'images': assets.IMAGES | DRAWINGS, 'audio': media.SOUND, 'video': media.VIDEO, 'models': assets.MODELS}
NUMBERS = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()


def leaf(value, order):
    if (not isinstance(value, str) or not re.fullmatch(r'[\w-](?:[\w -]{0,46}[\w-])?', value)
            or re.fullmatch(r'(?i)con|prn|aux|nul|(?:com|lpt)[0-9¹²³]', value)
            or not re.search(rf'(?<!\w){re.escape(value)}(?!\w)', order)):
        raise Trouble('Use a short name from the request, not a path.')
    return value


def layout(step, order, paths):
    """Exactly the list shown for approval: relative name and input, size or sequence index."""
    job = step.get('job')
    if not isinstance(job, str) or job not in FIELDS or set(step) - {'do', 'act', 'job', 'folder', 'prefix', 'more'} - FIELDS[job]:
        raise Unsure('Use icons, thumbs, sheet, clips or sort with selected files only.')
    folder = leaf(step['folder'], order) if 'folder' in step else 'Exports'
    prefix = leaf(step['prefix'], order) if 'prefix' in step else {'icons': 'Icon', 'sheet': 'Sheet', 'thumbs': 'Thumb', 'clips': 'Clip', 'sort': 'Asset'}[job]
    stem = prefix if prefix.endswith(('_', '-')) else prefix + '_'
    text = order.casefold()
    text = re.sub(r'(?<=\d)\s*(?:x|×|by)\s*(?=\d)', ' by ', text)
    text = re.sub(r'\b(?:' + '|'.join(NUMBERS) + r')\b', lambda m: str(NUMBERS.index(m[0])), text)

    def number(n, maximum, minimum=1):
        if type(n) is not int or not minimum <= n <= maximum or not re.search(rf'(?<![\w.-]){n}(?!\d|\.\d)', text):
            raise Trouble(f'Give the exact number from {minimum} to {maximum} in the request.')
        return n

    def kind(p):
        return next((k for k, types in KINDS.items() if p.suffix.casefold() in types), None)

    cut = step.get('cut', False)
    if type(cut) is not bool or cut and not re.search(r'\bwhite\b', text):
        raise Trouble('Say whether to remove the white background.')
    change = 'Remove edge-connected white; ' if cut else ''
    if job == 'sort':
        counts, items = {}, []
        for p in paths:
            group = kind(p)
            if not group:
                raise Unsure('Select only local media or model files.')
            counts[group] = n = counts.get(group, 0) + 1
            items.append((Path(group) / f'{stem}{n:02}{p.suffix}', p))
        return folder, 'Numbered copies by type', items
    if job == 'sheet':
        if len(paths) < 2 or any(p.suffix.casefold() not in assets.IMAGES for p in paths):
            raise Unsure('Select at least two still pictures.')
        if 'count' in step and number(step['count'], 500) != len(paths):
            raise Trouble('The number of selected frames does not match.')
        cols = step.get('columns')
        if cols is None and 'horizontal' in text:
            cols = len(paths)
        if cols is not None and not (type(cols) is int and cols == len(paths) and 'horizontal' in text):
            number(cols, len(paths))
        if not cols:
            raise Trouble('How many columns should the sprite sheet have?')
        return folder, change + f'{len(paths)} frames in {cols} columns', [(Path(prefix + '.png'), cols)]
    source = paths[0]
    if len(paths) != 1:
        raise Unsure('Select just one source for that set.')
    if job == 'clips':
        if kind(source) != 'audio':
            raise Unsure('Select one recording.')
        n = step.get('count')
        # "Each line" need not include a number. The proposed count still has
        # to match the measured pauses, and every output is shown for approval.
        each = re.search(r'\b(?:each|every|separate|individual) (?:spoken )?(?:lines?|cues?|clips?|steps?|phrases?)\b', text)
        if not (each and not re.search(r'\d', text) and type(n) is int and 2 <= n <= 100):
            n = number(n, 100, 2)
        if re.search(r'\b(?:except|skip|exclude|leave .+ out)\b', text):
            raise Trouble('Which cues should I keep? Splitting every line would include all of them.')
        return folder, f'Split at pauses, trim and peak-normalize {n} WAV clips to -1 dBFS', [(Path(f'{stem}{i:02}.wav'), i) for i in range(1, n+1)]
    if 'second' in step:
        if source.suffix.lower() != '.mp4':
            raise Unsure('Select an MP4 for a video frame.')
        change = f"Frame at {media.spoken(number(step['second'], 86400, 0))}; "
    elif kind(source) != 'images':
        raise Unsure('Select one drawing or give a time in the video.')
    sizes = step.get('sizes')
    if not isinstance(sizes, list) or not 1 <= len(sizes) <= 16:
        raise Trouble('Give up to 16 sizes.')
    items = []
    for size in sizes:
        if job == 'icons':
            w = h = number(size, 4096)
        elif isinstance(size, list) and len(size) == 2:
            w, h = (number(n, 4096) for n in size)
            if not re.search(rf'\b{w} by {h}\b', text):
                raise Trouble('Give each thumbnail width and height together.')
        else:
            raise Trouble('Give the width and height for each thumbnail.')
        suffix = str(w) if job == 'icons' else f'{w}x{h}'
        items.append((Path(stem + suffix + '.png'), (w, h)))
    if len(set(items)) != len(items) or sum(w*h for _, (w, h) in items) > assets.PIXELS:
        raise Trouble('Choose distinct sizes totalling at most 32 megapixels.')
    return folder, change + ('Square icons, transparent padding' if job == 'icons' else 'Center-cropped thumbnails'), items


def drawing(path):
    """Read only the full flattened canvas saved by Krita or OpenRaster, never a thumbnail or layer."""
    if path.suffix.casefold() not in DRAWINGS:
        return assets.picture(path)
    try:
        with zipfile.ZipFile(path) as pack:
            canvas = pack.getinfo('mergedimage.png')
            if (canvas.file_size > assets.LIMIT or canvas.flag_bits & 1
                    or canvas.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise Trouble('Use a smaller unencrypted drawing or export the canvas as PNG.')
            with pack.open(canvas) as source:
                return assets.picture(source)
    except (KeyError, zipfile.BadZipFile, NotImplementedError):
        raise Trouble('No readable merged canvas in that drawing. Export it as PNG first.') from None


def frame(path, second):
    """A seekable local MP4 only. Never interpret a playlist, sidecar or external track."""
    ff = shutil.which('ffmpeg.exe' if os.name == 'nt' else 'ffmpeg')
    if not ff:
        raise Trouble('That needs FFmpeg.')
    cmd = [ff, '-nostdin', '-v', 'error', '-xerror', '-protocol_whitelist', 'file', '-f', 'mov', '-enable_drefs', '0',
           '-max_pixels', str(assets.PIXELS), '-ss', str(second), '-i', str(path), '-map', '0:V:0', '-frames:v', '1',
           '-map_metadata', '-1', '-f', 'image2pipe', '-c:v', 'png', 'pipe:1']
    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        raise Trouble('FFmpeg timed out reading the frame.') from None
    if result.returncode or not result.stdout:
        raise Trouble('I could not read a video frame at that time.')
    with io.BytesIO(result.stdout) as stream:
        stream.name = path.name
        return assets.picture(stream)


def clips(path, count):
    """Require distinct takes, not N arbitrary slices. Keep short pauses within a line and both channels together."""
    import numpy as np
    with path.open('rb') as src:
        rate, pcm, rail = assets.samples(src)
    # Measure the quiet part of this recording. A single spike, fan or quiet bed
    # can otherwise turn several spoken lines into a single continuous clip.
    block = max(1, rate // 100)
    levels = np.empty((len(pcm)+block-1)//block)
    for offset in range(0, len(levels), 1024):
        chunk = pcm[offset*block:(offset+1024)*block]
        energy = np.einsum('ij,ij->i', chunk, chunk, dtype='f8')
        sums = np.add.reduceat(energy, np.arange(0, len(chunk), block))
        levels[offset:offset+len(sums)] = np.sqrt(sums/(block*pcm.shape[1]))
    floor, loud = np.percentile(levels, (15, 90))
    threshold = rail / 200
    noisy = floor > threshold / 3
    # Ignore quiet breaths in a pause, without letting a loud transient
    # elsewhere in the recording set the threshold for the whole take.
    ticks = np.flatnonzero(levels > max(threshold, floor * 2.8, loud * .08))
    if not noisy:
        active = ((pcm > threshold) | (pcm < -threshold)).any(axis=1)
    groups = np.split(ticks, np.flatnonzero(np.diff(ticks) > 30)+1) if len(ticks) else []
    if len(groups) != count:
        times = ', '.join(f'{i} at {int(g[0])*block/rate:.2f}s' for i, g in enumerate(groups[:10], 1))
        detail = f' Starts: {times}.' if times else ' No clear speech above the background.'
        raise Trouble(f'I found {len(groups)} cues, not {count}.{detail} Which cue or take should I keep? No clips saved.')
    for group in groups:
        start, end = int(group[0])*block, min(len(pcm), (int(group[-1])+1)*block)
        if noisy:
            first, last = max(0, start-block), min(len(pcm), end+block)
        else:
            first = start + int(active[start:start+block].argmax())
            last = end - int(active[int(group[-1])*block:end][::-1].argmax())
        data = pcm[first:last]
        peak = max(-int(data.min()), int(data.max()))
        yield rate, np.rint(data.astype('f4') * (29204 / peak)).astype('<i2')   # -1 dBFS


def copy(path, out, check):
    expected = hashlib.sha256()
    with path.open('rb') as source:
        while chunk := source.read(1 << 20):
            check()
            expected.update(chunk)
            out.write(chunk)
    out.seek(0)
    if hashlib.file_digest(out, 'sha256').digest() != expected.digest():
        raise Trouble('The copy did not match the source.')


def render(step, paths, items, stage, check):
    from PIL import Image, ImageOps
    job = step['job']
    white = step.get('cut', False)
    if job in ('icons', 'thumbs'):
        image = frame(paths[0], step['second']) if 'second' in step else drawing(paths[0])
        if white:
            image, _ = assets.cut(image, white=True)
    elif job == 'clips':
        takes = clips(paths[0], len(items))
    for name, arg in items:
        check()
        to = stage / name
        if job == 'sort':
            to.parent.mkdir(exist_ok=True)
        with to.open('xb+') as out:
            if job == 'sort':
                copy(arg, out, check)
            elif job == 'clips':
                rate, data = next(takes)
                assets.save_wave(out, data, rate)
            elif job == 'sheet':
                sheet, _ = assets.sheet(paths, check, columns=arg, white=white, stills=True)
                assets.save_png(out, sheet)
            else:
                resized = (ImageOps.pad(image, arg, Image.Resampling.NEAREST, color=(0, 0, 0, 0)) if job == 'icons'
                           else ImageOps.fit(image, arg, Image.Resampling.LANCZOS))
                assets.save_png(out, resized)


def run(owner, step, window):
    from PIL import Image

    def check():
        if owner.halt or door.left() or getattr(owner.host.terppilot, 'halted', False):
            raise Trouble('Stopped making the export set.')

    check()
    if not chores.folders(window):
        raise Unsure('The selection must be in File Explorer.')
    root, paths = assets.view(window)
    if not paths or len(paths) > 500:
        raise Unsure('Select between one and 500 source files in Explorer.')
    before = {p: assets.identity(p) for p in paths}
    folder, label, items = layout(step, (owner.host.order or '').partition(' user: ')[0], paths)
    target = root / folder
    if os.path.lexists(target):
        raise Trouble(f'{folder} already exists. Choose a new folder name.')
    if step['job'] == 'sheet':
        rows = [f'{p.name} → {items[0][0]}, frame {i}' for i, p in enumerate(paths, 1)]
    else:
        rows = [f'{p.name if step["job"] == "sort" else paths[0].name} → {name}' for name, p in items]
    if sum(len(row)+1 for row in rows) > 29000:
        raise Trouble('The list is too long to review. Select fewer files.')
    if not owner.host.approve(f'{label} in new folder {target}, keeping originals. Saved files only, not unsaved editor changes', many=rows):
        raise No('you said no')

    def current():
        check()
        if (assets.view(window) != (root, paths) or os.path.lexists(target)
                or any(assets.identity(p) != old for p, old in before.items())):
            raise Trouble('The selection, files or destination changed. Review the new list first.')

    try:
        current()
        with tempfile.TemporaryDirectory(dir=root, prefix='.terp-set-') as temp:
            stage = Path(temp) / 'ready'
            stage.mkdir()
            render(step, paths, items, stage, check)
            current()
            stage.rename(target)  # same volume; Windows refuses an occupied destination
    except (OSError, ValueError, SyntaxError, EOFError, wave.Error, Image.DecompressionBombError) as exc:
        raise Trouble(f'Could not finish the export set: {exc}') from exc
    owner.ready([str(target)], label)
    count = 'one file' if len(items) == 1 else f'{len(items)} files'
    return f'{label}. Saved and checked {count} in {folder}. Kept the originals.'
