"""Noisy cue boundaries and unsaved editor documents, on disposable files only."""
import tempfile
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from assets_test import Host, carry, door, pc, pilot, snapshot, win


def cues(root):
    rate = 16000
    rng = np.random.default_rng(837)
    source = root / 'voice.wav'
    carry.shows = lambda *a, **kw: (str(root), [str(source)])

    def split(folder, count):
        h = Host()
        h.words = (f'Split each line and level it in {folder}' if folder == 'Bed'
                   else f'Split into {count} cues, trim the silence and normalize each one in {folder}')
        step = dict(do='chore', act='set', job='clips', count=count, folder=folder)
        return door.step(h, h.owner('chore'), step, win, lambda: False)

    for name, count in [('Fan', 5), ('Bed', 5), ('Breath', 5), ('Retake', 6)]:
        t = np.arange(rate * count) / rate
        data = rng.normal(0, 22, len(t))
        if name == 'Bed':
            data += 360 * np.sin(2*np.pi*233*t) * (1+.23*np.cos(8*t))
        elif name == 'Fan':
            data += 330 * np.sin(2*np.pi*110*t) + rng.normal(0, 84, len(t))
        elif name == 'Breath':
            data[rate*2:rate*2+1200] += rng.normal(0, 230, 1200)
        for i in range(count):
            start = i*rate + 4000
            data[start:start+8000] += 5500 * np.sin(2*np.pi*(460+80*i)*t[:8000])
        with wave.open(str(source), 'wb') as file:
            file.setparams((1, 2, rate, 0, 'NONE', ''))
            file.writeframes(data.astype('<i2'))
        before = snapshot(root)
        if name == 'Retake':
            try:
                split(name, 5)
            except pc.Trouble as exc:
                assert 'cue' in str(exc).lower() and '6' in str(exc) and '5' in str(exc) and '0.25' in str(exc), exc
            else:
                raise AssertionError('guessed which recording was a retake')
            assert snapshot(root) == before and not (root / name).exists()
            continue
        split(name, 5)
        assert before.items() <= snapshot(root).items()
        for i in range(5):
            with wave.open(str(root / name / f'Clip_{i+1:02}.wav')) as file:
                assert file.getframerate() == rate and file.getnchannels() == 1
                part = np.frombuffer(file.readframes(file.getnframes()), '<i2')
            assert abs(len(part)-8000) <= 480, (name, i, len(part))
            peak = np.argmax(abs(np.fft.rfft(part))) * rate / len(part)
            assert abs(peak-(460+80*i)) < 2 and np.abs(part).max() == 29204
        print('ok', name, 'five cues, duration, tone order, peak, originals')


def unsaved(root):
    picture = root / 'source.png'
    image = Image.new('RGBA', (20, 20))
    image.paste((145, 49, 39, 255), (2, 2, 16, 16))
    image.save(picture)
    sound = root / 'voice.wav'
    with wave.open(str(sound), 'wb') as file:
        file.setparams((1, 2, 8000, 0, 'NONE', ''))
        file.writeframes(np.array([0]*1000+[1000]*2000, '<i2'))
    for app, source, action in [('krita.exe', picture, 'Crop to the content'), ('gimp-3.0.exe', picture, 'Crop to the content'),
                                ('audacity.exe', sound, 'Cut the silence at the start')]:
        title = f'*{source} - {app}'
        window = SimpleNamespace(app=app, title=title, at=dict(window_id=24))
        host, before = Host(), snapshot(root)
        host.words = action
        try:
            door.step(host, host.owner('chore'), dict(do='chore', act='assets'), window, lambda: False)
        except (pc.Trouble, pilot.Unsure) as exc:
            assert 'unsaved' in str(exc).lower(), exc
        else:
            raise AssertionError(f'worked on the saved copy without warning in {app}')
        assert before == snapshot(root) and not host.me.past.done
        host.words = 'Make the picture smaller'
        try:
            door.step(host, host.owner('chore'), dict(do='chore', act='small'), window, lambda: False)
        except (pc.Trouble, pilot.Unsure) as exc:
            assert 'unsaved' in str(exc).lower(), exc
        else:
            raise AssertionError('read a stale image from a title or search')
    window = SimpleNamespace(app='krita.exe', title=f'*{picture} - Krita', at=dict(window_id=24))
    h = Host()
    h.ask('Use the saved copy and crop to the content', window)
    after = snapshot(root)
    assert before.items() <= after.items() and h.me.past.done
    saved, = after.keys() - before.keys()
    with Image.open(saved) as crop:
        assert crop.size == (14, 14) and crop.getpixel((0, 0)) == (145, 49, 39, 255)
    print('ok unsaved foreground project: no silent disk fallback, saved copy by request')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as base:
        unsaved(Path(base))
        cues(Path(base))
