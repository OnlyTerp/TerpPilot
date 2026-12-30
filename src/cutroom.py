"""Local recording projects. Only material on the final timeline goes into any deliverable."""
import re
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, replace
from pathlib import Path

import media
from media import trouble

FPS = 30                       # one frame = exactly 1600 samples at 48 kHz
PASSWORD = re.compile(r"\b(?:pass\s*(?:word|code)s?|secret key|access code)\b", re.I)


@dataclass
class Take:
    start: int
    end: int
    words: list
    level: float

    @property
    def text(self):
        return ' '.join(w[2] for w in self.words)

    @property
    def frames(self):
        return self.end - self.start


def takes(sound, rate):
    """In the local ears process. Measure edges on the waveform, not Whisper's approximate word times."""
    import numpy as np
    block = rate // 100
    samples = sound[:len(sound) // block * block].reshape(-1, block)
    db = 10 * np.log10(np.mean(samples ** 2, axis=1) + 1e-12)
    threshold = min(-43, max(-61, np.percentile(db, 10) + 10))
    active = np.flatnonzero(db > threshold)
    if not len(active):
        return []
    result = []
    for group in np.split(active, np.flatnonzero(np.diff(active) > 75) + 1):
        if len(group) < 4:
            continue
        first, last = int(group[0]), int(group[-1]) + 1
        level = float(10 * np.log10(np.mean(10 ** (db[group] / 10))))
        result.append((max(0, round(first * FPS / 100) - 3), round(last * FPS / 100) + 3, level))
    return result


def align(heard, total):
    parts = [Take(a, min(b, total), [], level) for a, b, level in heard['takes'] if a < total]
    if not parts or not heard['words']:
        raise trouble('I could not hear enough speech to choose safe cuts')
    at = 0
    for a, b, word in heard['words']:
        while at + 1 < len(parts) and (a + b) * FPS > parts[at].end + parts[at + 1].start:
            at += 1
        part = parts[at]
        if a >= part.end / FPS and at + 1 < len(parts):
            part = parts[at + 1]
        # Whisper can put a sentence's first word in the preceding gap. Keep it
        # with that sentence and do not put a negative interval in its subtitles.
        start = min((part.end - 1) / FPS, max(part.start / FPS, a))
        part.words.append((start, min(part.end / FPS, max(b, start + .02)), word))
    return parts


def key(part):
    return re.findall(r"\w+", part.text.casefold())


def highlights(parts, count):
    """Prefer distinct, self-contained tips to intros and calls to action. No transcript to a planner."""
    def score(p):
        words = set(key(p))
        return (len(words & {'how', 'why', 'best', 'secret', 'trick', 'tip', 'try', 'avoid', 'important'}) * 5
                - len(words & {'subscribe', 'welcome', 'watching', 'password', 'thanks'}) * 12
                + min(25, len(words)) / 5 + min(15, p.frames / FPS) / 5)
    chosen, seen = [], set()
    for p in sorted(parts, key=score, reverse=True):
        signature = tuple(key(p))
        if len(signature) >= 4 and signature not in seen and 2 * FPS <= p.frames <= 59 * FPS and not PASSWORD.search(p.text):
            chosen.append(p)
            seen.add(signature)
            if len(chosen) == count:
                return sorted(chosen, key=lambda x: x.start)
    raise trouble('I could not find that many distinct short passages')


def select(parts, total, options):
    private = {i for i, p in enumerate(parts) if PASSWORD.search(p.text)} if options.get('private') else set()
    if options.get('private'):
        if not private or any(not p.words for p in parts):
            raise trouble('I could not isolate the password confidently; give me the start and end times instead')
        for i in private:
            # A pause after “my password is ...” does not mean that the following words are safe.
            tail = PASSWORD.split(parts[i].text)[-1]
            if not re.sub(r'\b(?:is|was|the|my|it|s)\b|\W', '', tail, flags=re.I):
                raise trouble('The password may continue across a pause; give me the start and end times instead')
    remove = set(private)
    if options.get('repeats'):
        for i in range(len(parts) - 1):
            words = key(parts[i])
            if len(words) >= 4 and words == key(parts[i + 1]):
                remove.add(i)
        if remove == private:
            raise trouble('I could not identify an exact repeated take; which times should I cut?')
    kept = [p for i, p in enumerate(parts) if i not in remove]
    if not kept:
        raise trouble('That would leave no video')
    if options.get('shorts'):
        return highlights(kept, options['shorts'])
    if options.get('pauses'):
        return kept
    # No pause removal: keep even the silence surrounding a rejected take, not its samples.
    result, start = [], 0
    for i, part in enumerate(parts):
        if i in remove:
            if start < part.start:
                result.append(Take(start, part.start, [], -20))
        else:
            result.append(replace(part, start=start))
        start = part.end
    if start < total:
        if len(parts) - 1 in remove:
            result.append(Take(start, total, [], -20))
        else:
            result[-1] = replace(result[-1], end=total)
    return result


def swap(parts, pair):
    if (not isinstance(pair, list) or len(pair) != 2 or pair[0] == pair[1]
            or not all(type(k) is int and 1 <= k <= len(parts) for k in pair)):
        raise trouble('Which two different clip numbers?')
    a, b = (n - 1 for n in pair)
    revised = parts.copy()
    revised[a], revised[b] = revised[b], revised[a]
    return revised


def draft(parts):
    chapters, sentences, at = [], [], 0
    for part in parts:
        if part.words:
            sentence = re.split(r'(?<=[.!?])\s', part.text)[0]
            chapters.append(f'{media.stamp(at / FPS)}  {sentence[:84]}')
            if sentence not in sentences:
                sentences.append(sentence)
        elif at == 0:
            chapters.append('0:00  Opening')
        at += part.frames
    if not sentences:
        raise trouble('I could not find words for the drafts')
    title = next((s for s in sentences if not re.search(r'(?i)\b(?:welcome|hello|thanks|subscribe)\b', s)), sentences[0])
    return f'Title: {title[:90]}\n\nDescription: {" ".join(sentences[:4])}\n\nChapters:\n' + '\n'.join(chapters) + '\n'


def shotcut(path, video, parts, w, h):
    """Each shot is a separate timeline entry into the safe export, never a handle into discarded footage."""
    root = ET.Element('mlt', LC_NUMERIC='C', title='Shotcut project', producer='main_bin')
    ET.SubElement(root, 'profile', width=str(w), height=str(h), progressive='1', sample_aspect_num='1',
                  sample_aspect_den='1', display_aspect_num=str(w), display_aspect_den=str(h),
                  frame_rate_num=str(FPS), frame_rate_den='1', colorspace='709')

    def prop(element, name, value):
        ET.SubElement(element, 'property', name=name).text = value

    producer = ET.SubElement(root, 'producer', id='video')
    prop(producer, 'resource', video.name)
    prop(producer, 'mlt_service', 'avformat')
    library = ET.SubElement(root, 'playlist', id='main_bin')
    prop(library, 'xml_retain', '1')
    ET.SubElement(library, 'entry', producer='video')
    background = ET.SubElement(root, 'producer', id='black')
    prop(background, 'resource', 'black')
    prop(background, 'mlt_service', 'color')
    track = ET.SubElement(root, 'playlist', id='playlist0')
    prop(track, 'shotcut:video', '1')
    at = 0
    for part in parts:
        ET.SubElement(track, 'entry', producer='video', **{'in': str(at), 'out': str(at + part.frames - 1)})
        at += part.frames
    sequence = ET.SubElement(root, 'tractor', id='tractor0', out=str(at - 1))
    prop(sequence, 'shotcut', '1')
    prop(sequence, 'shotcut:projectAudioChannels', '2')
    ET.SubElement(sequence, 'track', producer='black', out=str(at - 1))
    ET.SubElement(sequence, 'track', producer='playlist0')
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)
    if len(ET.parse(path).findall("./playlist[@id='playlist0']/entry")) != len(parts):
        raise trouble('I could not check the Shotcut timeline')


def captions(part, width):
    words = [(max(0, a - part.start / FPS), b - part.start / FPS, t) for a, b, t in part.words if b > a]
    return [(a, min(b, part.frames / FPS), text) for a, b, text in media.lines(words, width)
            if a < b and a < part.frames / FPS and text]


def srt(rows):
    def time(t):
        milliseconds = round(t * 1000)
        seconds, ms = divmod(milliseconds, 1000)
        return f'{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02},{ms:03}'
    return ''.join(f'{n}\n{time(a)} --> {time(b)}\n{text}\n\n' for n, (a, b, text) in enumerate(rows, 1))


def stamp(path):
    s = path.stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


class Project:
    """Keep the plan and completed shots in this session so Stop can interrupt ffmpeg."""
    def __init__(self, src, options):
        self.src, self.options = src, options
        self.logo = src.with_name('logo.png') if options.get('logo') else None
        if self.logo and (not self.logo.is_file() or self.logo.is_symlink()):
            raise trouble('Put logo.png beside the recording first')
        self.inputs = {path: stamp(path) for path in (src, self.logo) if path}
        self.outputs, self.parts, self.versions = [], [], []
        self.job = self.room = None
        self.finished = {}
        self.revision = None

    def unchanged(self):
        if any(not path.is_file() or stamp(path) != signature for path, signature in self.inputs.items()):
            raise trouble('The recording or logo changed; start a new project')

    def prepare(self, job):
        info = media.probe(self.src)
        if not info['video'] or not info['sound']:
            raise trouble('I need a video with a voice track')
        self.size = (media.WIDE, media.TALL) if self.options.get('shorts') else (info['w'] // 2 * 2, info['h'] // 2 * 2)
        heard = job.helper('hear', dict(src=str(self.src), keep=[[0, info['seconds']]], words=True, project=True), 'Listening on this PC')
        total = round(info['seconds'] * FPS)
        original = align(heard, total)
        chosen = select(original, total, self.options)
        self.removed = max(0, total - sum(p.frames for p in chosen))
        self.parts = chosen
        if self.options.get('shorts'):
            self.versions = [[part] for part in chosen]
        else:
            self.versions = [chosen]
            if 'swap' in self.options:
                self.parts = swap(chosen, self.options['swap'])
                self.versions.append(self.parts)

    def render(self, job, part, folder, name):
        """Decode past the source key frame, render exactly N video frames and N * 1600 audio samples."""
        w, h = self.size
        seconds = part.frames / FPS
        logo = part.start < 0
        if logo:
            inputs = ['-loop', '1', '-framerate', str(FPS), '-protocol_whitelist', 'file', '-i', str(self.logo), '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
            video = f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2'
        else:
            inputs = ['-ss', f'{part.start / FPS:.7f}', '-protocol_whitelist', 'file', '-i', str(self.src)]
            # A seek between pictures may leave the first PTS almost one frame late.
            # Fill slot zero with the first retained picture, never the preceding one.
            video = f'fps={FPS}:start_time=0,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}'
        audio = 'aresample=48000:async=1:first_pts=0,aformat=channel_layouts=stereo'
        if self.options.get('clean') and not logo:
            gain = max(-20, min(24, -20 - part.level))
            audio += (f',bandreject=f=50:w=5,bandreject=f=60:w=5,highpass=f=85,volume={gain:.2f}dB,'
                      'alimiter=limit=0.93:level=false:latency=true')
        rows = captions(part, 30 if h > w else 44) if self.options.get('subtitles') else []
        if rows:
            video += ',' + media.Media.burn(folder, rows, w, h)
        video += f',setsar=1,format=yuv420p,trim=end_frame={part.frames}'
        samples = part.frames * (48000 // FPS)
        audio += f',apad=whole_len={samples},atrim=end_sample={samples}'
        out = folder / name
        job.ffmpeg([*inputs, '-map', '0:v:0', '-map', '1:a:0' if logo else '0:a:0', '-map_metadata', '-1', '-map_chapters', '-1',
                    '-vf', video, '-af', audio, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-threads', '4',
                    '-c:a', 'pcm_s16le', '-t', f'{seconds:.7f}', str(out)], seconds, 'Making the cut', folder)
        media.Media.right(out, seconds, sound=True, size=self.size)
        return out, rows, stamp(out)

    def export(self, job, folder, parts, name):
        """Concatenate only generated, verified pieces; one AAC encode avoids priming delays at joins."""
        at, rows, files = 0, [], []
        for n, part in enumerate(parts, 1):
            job.check()
            job.lead = f'{name}, clip {n} of {len(parts)}: '
            key = part.start, part.end
            if key not in self.finished:
                self.finished[key] = self.render(job, part, folder, f'piece{len(self.finished)}.mkv')
            file, lines, signature = self.finished[key]
            if stamp(file) != signature:
                raise trouble('A temporary clip changed; start a new project')
            files.append(f'file {file.name}\nduration {part.frames / FPS:.9f}\n')
            rows.extend((a + at / FPS, b + at / FPS, text) for a, b, text in lines)
            at += part.frames
        job.lead = name + ': '
        (folder / 'list.txt').write_text(''.join(files), 'ascii')
        out = folder / 'result' / (name + '.mp4')
        job.ffmpeg(['-f', 'concat', '-i', 'list.txt', '-map', '0:v', '-map', '0:a', '-map_metadata', '-1', '-map_chapters', '-1',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(out)], at / FPS, 'Exporting', folder)
        info = media.Media.right(out, at / FPS, sound=True, size=self.size)
        if abs(info['seconds'] - at / FPS) > .04:
            raise trouble('The video and its expected length differ by more than a frame')
        shotcut(out.with_suffix('.mlt'), out, parts, *self.size)
        if self.options.get('subtitles'):
            if not rows:
                raise trouble('I could not check the subtitles')
            out.with_suffix('.srt').write_text(srt(rows), 'utf-8')
        if self.options.get('drafts'):
            out.with_suffix('.txt').write_text(draft(parts), 'utf-8')
        cover = out.with_suffix('.png')
        job.ffmpeg(['-ss', f'{at / FPS / 2:.5f}', '-i', str(out), '-frames:v', '1', '-update', '1', str(cover)], 1, 'Taking a thumbnail', folder)
        if not cover.stat().st_size:
            raise trouble('There is no thumbnail')
        return out.name

    def run(self, job):
        self.unchanged()
        if self.revision:
            previous, pair = self.revision
            if previous.job.state != 'done' or not previous.outputs:
                raise trouble('The previous export did not finish')
            self.parts = swap(previous.parts, pair)
            self.versions = [self.parts]
            self.size, self.removed = previous.size, previous.removed
            self.revision = None
        if not self.versions:
            self.prepare(job)
        if self.options.get('shorts'):
            times = ', '.join(media.stamp(p.start / FPS) for p in self.parts)
            if not job.ask(f'Make {len(self.parts)} vertical shorts', f'From {times}, as new local files with Shotcut projects'):
                return 'I made no clips.', []
        if self.room is None:
            self.room = tempfile.TemporaryDirectory(prefix='.terp-cut-', dir=self.src.parent)
        folder = Path(self.room.name)
        result = folder / 'result'
        result.mkdir(exist_ok=True)
        opening = [Take(-2 * FPS, 0, [], -20)] if self.logo else []
        names = []
        for index, parts in enumerate(self.versions, 1):
            name = ('Short' if self.options.get('shorts') else 'Version') + f' {index}'
            names.append(self.export(job, folder, opening + parts, name))
        self.unchanged()
        job.check()
        with job.media.lock:
            job.check()
            destination = media.free(self.src.parent / 'Video project')
            result.rename(destination)
        self.room.cleanup()
        self.room, self.finished = None, {}
        videos = [destination / name for name in reversed(names)]
        self.outputs = [(file, stamp(file)) for v in videos for file in (v, v.with_suffix('.png'))]
        changes = 'kept the full recording' if not self.removed else 'cut ' + media.spoken(self.removed / FPS)
        if self.options.get('private'):
            changes += ' including the password passage'
        if self.options.get('swap'):
            changes += ' and swapped clips ' + ' and '.join(map(str, self.options['swap']))
        review = 'check my highlight choices' if self.options.get('shorts') else 'check the words and cut points I heard'
        return f'I {changes} in {len(videos)} new video{"s" if len(videos) != 1 else ""}; {review} before sharing.', videos


FLAGS = {'pauses', 'repeats', 'subtitles', 'private', 'clean', 'logo', 'drafts'}


def start(app, step, resume=False):
    options = {k: v for k, v in step.items() if k not in ('do', 'act', 'say', 'file')}
    if options.keys() - (FLAGS | {'swap', 'shorts'}) or resume and (options or step.get('file')):
        raise trouble('That project option is not available')
    if options.get('logo') == 'logo.png':
        options['logo'] = True
    for k in FLAGS & options.keys():
        if type(options[k]) is not bool:
            raise trouble(f'The {k} option must be yes or no')
    if 'shorts' in options and (type(options['shorts']) is not int or not 1 <= options['shorts'] <= 8 or 'swap' in options):
        raise trouble('Choose one to eight shorts or a single timeline to rearrange')
    if 'swap' in options and (not isinstance(options['swap'], list) or len(options['swap']) != 2
                              or not all(type(n) is int and n > 0 for n in options['swap'])):
        raise trouble('Which two clip numbers?')
    with app.lock:
        previous = app.project
        active = previous and previous.job.state in media.OPEN
        if resume:
            if not previous or previous.job.state != 'stopped':
                raise trouble('There is no stopped video project to resume')
            previous.unchanged()
            project = previous
        elif options.keys() == {'swap'}:
            if not previous or previous.options.get('shorts') or step.get('file') and app.named(step['file']) != previous.src:
                raise trouble('Which previous video project should I rearrange?')
            previous.unchanged()
            project = Project(previous.src, dict(previous.options, swap=options['swap']))
            project.revision = previous, options['swap']
            project.job = app.job('Rearranging clips', project.run, previous.job if active else None, True)
            app.project = project
            return 'On it, exporting another version'
        else:
            if active:
                raise trouble('A video project is still running; finish or stop it first')
            files = app.pick(step)
            if len(files) != 1 or not isinstance(files[0], Path) or files[0].suffix.lower() not in media.VIDEO:
                raise trouble('Which single saved recording should I edit?')
            src = files[0].resolve(strict=True)
            if str(src).startswith('\\\\') or not src.is_file():
                raise trouble('Choose a recording on this PC')
            app.closed([src])
            project = Project(src, options)
        project.job = app.job('Video project', project.run, edits=True)
        app.project = project
    return 'On it, making a local video and editable project'


def upload(app, step):
    """Hand only our checked exports to Studio's draft form. It asks before attaching anything."""
    project = app.project
    if not project or project.job.state != 'done' or not project.outputs:
        raise trouble('Finish a video project before uploading')
    if step.keys() - {'do', 'act', 'say'} or not re.search(r'\bupload\b.*\bdrafts?\b', str(app.host.said), re.I):
        raise trouble('Ask to upload the finished project as drafts only')
    if not project.options.get('shorts') and len(project.outputs) > 2:
        raise trouble('There are two versions; export just the one you want to upload')
    if any(PASSWORD.search(p.text) for p in project.parts):
        raise trouble('I heard a possible password; cut that passage before uploading')
    studio = getattr(app.host, 'onair', None)
    if not callable(getattr(studio, 'drafts', None)):
        raise trouble('The Studio draft form is not available; nothing was uploaded')
    if any(not path.is_file() or stamp(path) != signature for path, signature in project.outputs):
        raise trouble('A project file changed; nothing was uploaded')
    files = [path for path, _ in project.outputs]
    # Studio attaches by number from the file picker. Bind the generated pairs,
    # not a title search or an unrelated newer set of files.
    system = app.system
    if not system or not all(str(v) in system.found for v in files[::2]):
        raise trouble('The list of videos changed; nothing was uploaded')
    app.host.terppilot.check()
    system.every = system.found = [str(path) for path in files]
    return studio.drafts([v.stem for v in files[::2]], files)
