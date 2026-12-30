"""Linux, disposable container only. One fresh app.main + headless Chrome per run.

    python lab/elsewhere.py lab/early_ear.py /path/to/chrome-headless-shell [update] [resume] [shots]

The real bar, sound packets and jobs. Computer-made pulses instead of speech, a
local stand-in for the speech model and planner, and no Windows desktop or driver.
"""
import time

start, wall = time.perf_counter(), time.time()
import asyncio
import base64
import json
import os
import signal
import subprocess
import sys
import threading
import traceback
import urllib.request
import wave
from pathlib import Path
from types import SimpleNamespace as Fake

if not sys.platform.startswith('linux') or not os.getenv('ELSEWHERE_HOME'):
    sys.exit('Use lab/elsewhere.py in an isolated Linux container')
signal.alarm(35)
import offline_test as off
from offline_test import app, soak
from lab_chrome import Tab
import ears
import numpy as np
import wake

marks, orders, loaded, spoken = {}, [], [], []


def mark(name):
    marks.setdefault(name, time.perf_counter() - start)


def cpu():
    # Includes Chrome and the driver, not just the main Python thread.
    return int(Path('/sys/fs/cgroup/cpu.stat').read_text().split('usage_usec ')[1].split()[0]) / 1e6


mark('imports')
profile = soak.OUT / 'profile'
off.setup(ears=dict(use='auto'), thinker=dict(use='none'), addons=dict(use=['none', 'lists']))
if 'update' in sys.argv:
    os.environ['TERPPILOT_TRYING'] = '1'


def slow_probe(*args):
    mark('probe')
    time.sleep(2)
    mark('probe finished')
    return []


app.missing = slow_probe
clips = soak.OUT / 'clips'
clips.mkdir()
for n in (1, 2):
    with wave.open(str(clips / f'{n}.wav'), 'wb') as f:
        f.setparams((1, 2, ears.RATE, 0, 'NONE', ''))
        f.writeframes(np.full(16 * ears.FRAME, 5000 * n, np.int16).tobytes())
server = app.Server(port=soak.free(), logs=soak.OUT / 'data/calls', clips=clips)
server.settings.update(wake=True, phrase='Hey Terp')  # isolated test server only
mark('server')


class Planner(off.Home):
    def ask(self, text, on_text=None, picture=None):
        if 'Warm up' in text:
            mark('warm planner')
            if 'update' in sys.argv:
                time.sleep(1)
        else:
            orders.append(text)
            mark('planner request')
        return super().ask(text, on_text, picture)


def transcript(sound):
    assert sound.max() > .1, 'not speech'
    return 'Hey Terp, ' + ('set a timer for ten minutes.' if sound.max() < .23 else 'write a poem about trains.')


class Local:
    many = True

    def transcribe(self, sound, **opts):
        return [Fake(text=transcript(sound), tokens=[1], no_speech_prob=0., avg_logprob=0.)], None


def load(*args):
    mark('load ears')
    loaded.append(1)
    time.sleep(.85)  # the first request must begin while the model is still loading
    mark('ears')
    return Local()


class Playback:
    """The PC playback monitor opens a little later. No sound coming from the PC."""
    def __init__(self, skip):
        time.sleep(.08)
        mark('monitor')

    def take(self):
        time.sleep(.032)
        return np.zeros(ears.FRAME, np.float32)

    def close(self):
        pass


class Monitor(app.Speakers):
    def start(self, skip, wanted, tell):
        super().start(skip, wanted, tell, tap=Playback)


class Recognition(wake.Phrase):
    def __init__(self, model, phrase):
        import likely
        self.names, self.starts = likely.Sounds([phrase]), likely.Sounds(['Hey'])
        self.model, self.phrase, self.code, self.wide = model, phrase, 'en', 1000

    def writes(self, sound, wide):
        return None, transcript(sound)

    def weigh(self, taken, text):
        return 0.


ears.load, ears.voices = load, lambda: None
app.Speakers, wake.Phrase = Monitor, Recognition
off.brain.made = lambda *a: Planner()
app.pc.player.glance = lambda *a: {}
app.native.ahead = lambda: None
app.taken = lambda data: False
app.film = lambda full: None
app.doctor.far = lambda: False
app.access.Watch.start = lambda self: None
app.Server.pressed = lambda self: None
app.Server.change_keys = lambda self: None
original = wake.Wake.takes
last_packet = 0


def takes(self, data):
    global last_packet
    if original(self, data):
        mark('listening')
        last_packet = time.perf_counter()
        if np.frombuffer(data, np.int16).max(initial=0) > 4000:
            mark('first speech')
        return True


wake.Wake.takes = takes
push = server.push


def observe(**m):
    if m['t'] == 'wait' and m['phrase'] and not m.get('starting'):
        mark('recognizer ready')
    if m['t'] in ('ready', 'woke', 'job', 'wait', 'broken'):
        mark(m['t'])
    if m['t'] == 'result':
        spoken.append((m.get('status'), m.get('text')))
        mark('quick' if len(spoken) == 1 else 'brain')
    push(**m)


server.push = observe


def until(test, why, seconds=7):
    end = time.monotonic() + seconds
    while not (answer := test()):
        if time.monotonic() > end:
            if server.session:
                w = server.session.wake
                print(w.told, w.mode, w.at - start, w.hung_up - start, w.early is not None, w.loud, w.quiet, w.deaf, w.s.ears.failed, flush=True)
            raise AssertionError((why, marks, spoken, soak.died, server.failed_start))
        time.sleep(.01)
    return answer


def measure(window):
    failed = True
    try:
        until(lambda: server.socket, 'bar socket')
        mark('socket')
        port = (profile / 'DevToolsActivePort').read_text().splitlines()[0]
        pages = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=2))
        tab = Tab(next(p['webSocketDebuggerUrl'] for p in pages if p['type'] == 'page'))
        js = tab.js
        painted = until(lambda: js("performance.getEntriesByName('first-contentful-paint')[0]?.startTime"), 'bar paint')
        marks['bar'] = (js('performance.timeOrigin') + painted) / 1000 - wall
        until(lambda: 'listening' in marks, 'first admitted packet')
        first = js("[$('line').textContent, document.body.classList.contains('waits')]")
        if 'shots' in sys.argv:
            def shot(name):
                Path(name + '.png').write_bytes(base64.b64decode(tab.call('Page.captureScreenshot')['result']['data']))
            shot('loading')
        server.push(t='play', clip=1)
        until(lambda: 'recognizer ready' in marks and js('!!armed()'), 'recognizer ready')
        busy = cpu()
        if 'shots' in sys.argv:
            for width, height in ((1440, 900), (390, 844)):
                tab.call('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=False)
                shot('armed' + str(width))
        until(lambda: spoken, 'timer')
        s = server.session
        assert spoken[0][0] == 'done' and len(s.timers.list) == 1 and not orders, (spoken, orders)
        until(lambda: not s.wake.mode, 'return to wake')
        server.push(t='play', clip=2)
        until(lambda: len(spoken) >= 2, 'answer')
        assert spoken[1][1] == 'From the spare.' and len(orders) == 1 and 'trains' in orders[0], spoken
        if 'resume' in sys.argv:
            for kind in ('resume', 'connection', 'mic'):
                until(lambda: not s.wake.mode, 'return to wake')
                old = js('window.oldMic=mic; !!oldMic')
                assert old
                began = time.perf_counter()
                if kind == 'resume':
                    s.slept(30)
                elif kind == 'connection':
                    asyncio.run_coroutine_threadsafe(server.socket.close(), server.loop).result(3)
                else:
                    assert js("mic.getAudioTracks()[0].stop();navigator.mediaDevices.dispatchEvent(new Event('devicechange'));"
                              "!armed() && !document.body.classList.contains('waits') && !$('line').textContent.includes('Say ')")
                until(lambda: js('!!mic && mic!==oldMic && !!armed()'), kind)
                at = time.perf_counter()
                until(lambda: last_packet > at, 'new packets')
                elapsed = last_packet - began
                count = len(spoken)
                server.push(t='play', clip=2)
                until(lambda: len(spoken) > count, kind + ' result')
                print(kind, 'to packets', round(elapsed, 3), 'to result', round(time.perf_counter() - began, 3), spoken[-1])
                assert elapsed <= 1.5 and spoken[-1][1] == 'From the spare.'
        until(lambda: not s.wake.mode, 'idle')
        used = cpu()
        time.sleep(1)
        idle = cpu() - used
        assert len(spoken) == (5 if 'resume' in sys.argv else 2) and len(loaded) == 1 and len(s.timers.list) == 1, spoken
        points = sorted((v, k) for k, v in marks.items())
        pieces = sorted(((b - a, x + ' -> ' + y) for (a, x), (b, y) in zip([(0, 'entry'), *points], points)), reverse=True)
        print('longest', [(round(v, 3), k) for v, k in pieces[:10]])
        print('timings', json.dumps(dict(**{k: round(v, 4) for k, v in marks.items()}, cpu=round(busy, 3), idle=round(idle, 3))), first, spoken, flush=True)
        assert marks['listening'] - marks['bar'] <= 1.5 and marks['first speech'] < marks['ears'], marks
        assert marks['listening'] < marks['probe finished'] and marks['recognizer ready'] >= marks['ears'], marks
        assert not first[1] and 'Say ' not in first[0], first
        assert not soak.died and busy <= 20, soak.died
        tab.close()
        failed = False
    except Exception:
        traceback.print_exc()
    finally:
        if failed:
            window.terminate()
            os._exit(1)
        server.closed.set()
        window.terminate()


def shell(*args, **kwargs):
    mark('launch browser')
    window = subprocess.Popen([sys.argv[1], '--user-data-dir=' + str(profile), '--headless', '--mute-audio',
                               '--disable-background-networking', '--no-first-run', '--remote-debugging-port=0',
                               '--autoplay-policy=no-user-gesture-required', '--no-sandbox', server.url + '&test=1'],
                              cwd=soak.OUT, shell=False, stderr=subprocess.DEVNULL)
    threading.Thread(target=measure, args=(window,), daemon=True).start()
    return window


app.shell = shell
app.main(server, server.data)
