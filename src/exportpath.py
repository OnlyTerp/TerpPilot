"""A new file from an editor's live document. The editor only receives a private, unused name."""
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
import re
import tempfile
from uuid import uuid4

import door
import envelope
import fileproof
import mandate
from pc import Declined, Trouble, Unmatched
import tidy
import undo


GIMP = re.compile(r'gimp(?:-3(?:\.\d+)?)?\.exe', re.I)
IMAGES = ('png', 'jpg', 'jpeg')
SOUND = ('mp3', 'wav')
OBJECT = r'(?:it|this|that|(?:(?:the|this|my) )?(?:(?:open|current|active|whole) )?(?:picture|image|drawing|svg|artwork|canvas|audio|sound|project|mix|recording|document))'
ORDER = re.compile(rf'(?i){fileproof.START}(?:export|save)(?: a copy(?: of)?)?(?: {OBJECT})?'
                   r'(?: as (?:an? )?(png|jpe?g|mp3|wav)(?: file)?)? (?:as|to|named|called) (?:"([^"\r\n]+)"|((?:[a-z]:[\\/])?[\w .()\\/-]+?\.(?:png|jpe?g|mp3|wav)))'
                   rf'(?: {fileproof.PLACE}({fileproof.USUAL}))?'
                   r'(?: at (\d{1,5}) *(?:by|x|×) *(\d{1,5})(?: pixels)?)?(?: (?:at |with )?quality (\d{1,3})%?)?'
                   r'( with (?:transparency|(?:a )?transparent background))?(?:,? please)?[.!?]?')


def kinds(window):
    app = (getattr(window, 'app', '') or '').lower()
    if app == 'inkscape.exe' or GIMP.fullmatch(app):
        return IMAGES
    return SOUND if app == 'audacity.exe' else ()


def how(window):
    if not (allowed := kinds(window)):
        return ''
    example = ('{"do":"write","file":"mix.mp3"} (whole project, MP3 or WAV)' if allowed == SOUND else
               '{"do":"write","file":"logo.png"} (PNG or JPEG; optional "width":320,"height":200, JPEG "quality":85, PNG "transparent":true)')
    return (f'Export the open work including unsaved edits: {example}. Use his exact path or "in":"documents". '
            'A new file only; never Save, overwrite, reopen the original or use Ctrl+E.')


def quick(text, window):
    allowed = kinds(window)
    if not allowed or len(text) > 500 or not (m := ORDER.fullmatch(text.strip())):
        return None
    kind, quoted, plain, folder, width, height, quality, transparent = m.groups()
    if plain and re.search(r'(?i)\b(?:and|then|instead|not|except|without|actually|also|first)\b|\.\w+ ', plain):
        return None
    name = quoted or plain
    suffix = name.rpartition('.')[2].lower()
    if suffix not in allowed or kind and kind.lower().replace('jpeg', 'jpg') != suffix.replace('jpeg', 'jpg'):
        return None
    step = dict(do='write', file=name)
    if folder:
        step['in'] = folder
    if width:
        step.update(width=int(width), height=int(height))
    if quality:
        step['quality'] = int(quality)
    if transparent:
        step['transparent'] = True
    return step


def destination(host, step):
    name = str(step.get('file') or '').strip('"')
    path = Path(name)
    if not path.stem.strip('. ') or path.suffix[1:].lower() not in (*IMAGES, *SOUND):
        raise Unmatched('Give a new name with its picture or audio extension.')
    if not path.is_absolute():
        if path.drive or path.root or path.name != name:
            raise Trouble('Give a full local path, or a file name and a folder.')
        location = str(step.get('in') or 'documents')
        folder = Path(location)
        if not folder.is_absolute():
            if not re.fullmatch(rf'(?i)(?:{fileproof.USUAL})(?:[\\/][\w .()-]+)*', location):
                raise Trouble('Give a full local folder or a name like Documents.')
            folder = host.system.files.where(location)[0]
        path = folder / name
    elif step.get('in'):
        raise Trouble('Give just one destination for the export.')
    if not path.is_absolute() or any(s.endswith((' ', '.')) or tidy.reserved(s) or re.search(r'[<>:"|?*\x00-\x1f]', s) for s in path.parts[1:]):
        raise Trouble('That is not a local file name.')
    from assets import location as local_folder
    folder = path.parent
    if os.name == 'nt' and not re.fullmatch('[A-Za-z]:', path.drive):
        raise Trouble('Choose a local drive for the export.')
    # Never follow a junction to look up a missing directory or to check the final name.
    local_folder(folder.parent if folder.parent.parent != folder.parent else folder)
    exists = os.path.lexists(folder)
    if exists:
        local_folder(folder)
    if os.path.lexists(path):
        raise Trouble(f'{path.name} already exists. I left it alone. Give a new name for the export.')
    if mandate.steers(path) or mandate.trapdoor(folder, [path.name], envelope.homes(host)):
        raise Trouble('Choose an ordinary folder for the export, not a program or settings folder.')
    parent = undo.mark(folder if exists else folder.parent)
    if not parent or len(parent) != 2:
        raise Trouble('I could not verify the export folder.')
    return path, exists, parent


def picture(path, kind, size, transparent):
    """Read all the pixels, not just the header. Bind that evidence to the bytes we publish."""
    from PIL import Image
    stamp = undo.mark(path)
    with Image.open(path) as image:
        if not stamp or image.format != kind or size and image.size != size or image.width * image.height > 80_000_000:
            raise Trouble('The export is not the requested kind or size.')
        image.load()
        if transparent and not image.has_transparency_data:
            raise Trouble('The exported picture has no transparent background.')
        if transparent and image.convert('RGBA').getextrema()[3][0] == 255:
            raise Trouble('There are no transparent pixels in the export.')
    return stamp


def image_file(source, suffix, size, quality, transparent, new):
    from PIL import Image
    kind = 'PNG' if suffix == '.png' else 'JPEG'
    with Image.open(source, formats=['PNG']) as original:
        if original.width * original.height > 80_000_000:
            raise Trouble('The picture is too large to export safely.')
        if not size:
            size = original.size
        if kind == 'PNG' and original.size == size:
            out = source
        else:
            out = new(suffix)
            im = original.convert('RGBA')
            if im.size != size:
                im = im.resize(size, Image.Resampling.LANCZOS)
            if kind == 'JPEG':
                flat = Image.new('RGB', size, 'white')
                flat.paste(im, mask=im.getchannel('A'))
                flat.save(out, quality=quality)
            else:
                im.save(out)
    return out, picture(out, kind, size, transparent), f'{kind}, {size[0]} by {size[1]}'


def audio_file(source, suffix, check, new):
    """Encode only the editor's full mix. Decode the result and count the samples again."""
    import av
    out = source if suffix == '.wav' else new(suffix)
    with av.open(str(source), format='wav') as wav:
        track = wav.streams.audio[0]
        rate, channels = track.rate, track.channels
        expected = track.duration
        if not expected or channels not in (1, 2) or track.time_base * rate != 1:
            raise Trouble('The mix has no measurable length or is not mono or stereo.')
        if suffix == '.mp3':
            with av.open(str(out), 'w') as encoded:
                stream = encoded.add_stream('libmp3lame', rate=rate)
                stream.layout = 'mono' if channels == 1 else 'stereo'
                for frame in wav.decode(track):
                    check()
                    encoded.mux(stream.encode(frame))
                encoded.mux(stream.encode(None))
    stamp = undo.mark(out)
    with av.open(str(out)) as mix:
        track = mix.streams.audio[0]
        count = 0
        for frame in mix.decode(track):
            check()
            count += frame.samples
        if not stamp or mix.format.name != suffix[1:] or track.rate != rate or track.channels != channels or count != expected:
            raise Trouble('I could not verify the format or length of the new sound file.')
    return out, stamp, f'{suffix[1:].upper()}, {count / rate:g} seconds'


@contextmanager
def work_files():
    """The Save a Copy dialog can hold its last folder open after the files have gone."""
    folder = Path(tempfile.mkdtemp())
    try:
        with ExitStack() as remove:
            def new(suffix):
                # Only remove our private files. The folder itself has been shown to the user.
                path = folder / (uuid4().hex + suffix)
                remove.callback(path.unlink, missing_ok=True)
                return path
            yield new
    finally:
        try:
            folder.rmdir()
        except PermissionError as e:
            if getattr(e, 'winerror', None) != 32 or any(folder.iterdir()):
                raise


def publish(staged, path, proof, check, stopped):
    import system
    check()
    if not proof or undo.mark(staged) != proof:
        raise Trouble('The export changed while I checked it.')
    try:
        check()
        system.poured(str(staged), str(path), stopped)  # CopyFileEx: fail if taken, cancel on Stop
    except FileExistsError:
        raise Trouble(f'{path.name} already exists. I left it alone.') from None
    if not (actual := undo.mark(path)) or actual[-1] != proof[-1]:
        raise Trouble('The file on disk is not the export I checked.')


def save(host, window, step):
    from exportwindow import Editor
    import system
    pilot = host.terppilot
    said = pilot.order or ''
    if set(step) - {'do', 'file', 'in', 'width', 'height', 'quality', 'transparent', 'say', 'copy', 'ms'}:
        raise Unmatched('Use write with just a new file name, size, JPEG quality or PNG transparency.')
    path, exists, parent = destination(host, step)
    suffix = path.suffix.lower()
    audio = suffix[1:] in SOUND
    size = (step.get('width'), step.get('height')) if 'width' in step or 'height' in step else None
    quality, transparent = step.get('quality', 90), step.get('transparent', False)
    if (size and (audio or any(type(n) is not int or not 1 <= n <= 32768 for n in size) or size[0] * size[1] > 80_000_000)
            or 'quality' in step and (suffix not in ('.jpg', '.jpeg') or type(quality) is not int or not 1 <= quality <= 100)
            or type(transparent) is not bool or transparent and suffix != '.png'):
        raise Trouble('Give both pixel dimensions, quality 1 to 100 only for JPEG, and transparency only for PNG.')
    editor = Editor(window, pilot)
    direct = quick(said, window)
    if direct and any(step.get(k) != direct.get(k) for k in ('file', 'in', 'width', 'height', 'quality', 'transparent')):
        raise Trouble('That is not the export you asked for.')
    origin = getattr(getattr(pilot, 'live_task', None), 'origin', None)
    if origin and tuple(origin) != (editor.front, editor.pid):
        raise Unmatched('Bring the document you want to export to the front.')
    if not direct or envelope.shared(path.parent, said, envelope.homes(host)):
        settings = f'{size[0]} by {size[1]}' if size else 'whole project' if audio else 'original size'
        if suffix in ('.jpg', '.jpeg'):
            settings += f', JPEG quality {quality}'
        if not host.approve(f'Export {editor.title} to {path}', settings + ('' if exists else f'; create {path.parent}')):
            raise Declined('I left the open document alone.')
    def check():
        pilot.check()
        door.before_effect(pilot)
    def stopped():
        return pilot.halted or pilot.gone()
    try:
        with work_files() as new, ExitStack() as pins:
            source = editor.capture(new, size)
            if not audio and not editor.ink and (m := re.search(r'(\d+)[x×](\d+) . GIMP$', editor.title)):
                from PIL import Image
                with Image.open(source, formats=['PNG']) as image:
                    if image.size != (int(m[1]), int(m[2])):
                        raise Trouble('The export does not match the size of the open picture.')
            staged, proof, info = audio_file(source, suffix, check, new) if audio else image_file(source, suffix, size, quality, transparent, new)
            pins.enter_context(system.drag_parents(str(path if exists else path.parent), None, stopped))
            if destination(host, step) != (path, exists, parent):
                raise Trouble('The export folder changed.')
            if not exists:
                check()
                path.parent.mkdir()
                pins.enter_context(system.drag_parents(str(path), None, stopped))
            publish(staged, path, proof, check, stopped)
    except (OSError, ValueError) as e:
        raise Trouble(f'I could not verify the export of {path.name}: {e}') from e
    undo.written(host, path, None, path.name, digest=proof[-1])
    fileproof.record(host, 'save', [path])
    return path, f'Exported {path.name} in {path.parent.name}: {info}.'
