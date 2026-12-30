"""On an empty emulator only. Run the real TLS listener with a synthetic agent roster."""
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ANDROID = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ANDROID.parent / 'lab'))
from phonecrew_test import Crew, attach, phones, wire

OUT = ANDROID / 'phone-pictures'
OUT.mkdir(exist_ok=True)
APP = 'io.github.gibilator.terppilot.preview.debug'
TEAM = Crew()


def adb(*args):
    return subprocess.check_output(['adb', *map(str, args)], timeout=30)


def shell(*args):
    return adb('shell', *args).decode(errors='replace')


def start():
    print(shell('am', 'start', '-W', '-S', '-n', APP + '/io.github.gibilator.terppilot.MainActivity'))


def capture(name):
    print(name, TEAM.effects)
    (OUT / (name + '.png')).write_bytes(adb('exec-out', 'screencap', '-p'))
    (OUT / (name + '.json')).write_text(json.dumps(dict(pc=TEAM.rows, question=TEAM.question, effects=TEAM.effects), indent=2))


def ui(label, tap=False, shot=None):
    end = time.monotonic() + 17
    while time.monotonic() < end:
        shell('uiautomator', 'dump', '/sdcard/window.xml')
        xml = adb('exec-out', 'cat', '/sdcard/window.xml')
        root = ET.fromstring(xml)
        for node in root.iter('node'):
            if node.get('text', '').casefold().startswith(label.casefold()) and (not tap or node.get('clickable') == 'true'):
                if shot: capture(shot)
                if tap:
                    x, y, r, b = map(int, re.findall(r'\d+', node.get('bounds')))
                    shell('input', 'tap', (x + r) // 2, (y + b) // 2)
                return
    raise AssertionError('Not found: ' + label)


def enter(index, text):
    shell('uiautomator', 'dump', '/sdcard/window.xml')
    tree = ET.fromstring(adb('exec-out', 'cat', '/sdcard/window.xml'))
    node = [n for n in tree.iter('node') if n.get('class') == 'android.widget.EditText'][index]
    x, y, r, b = map(int, re.findall(r'\d+', node.get('bounds')))
    shell('input', 'tap', (x + r) // 2, (y + b) // 2)
    shell('input', 'text', text.replace(' ', '%s'))
    if 'mInputShown=true' in shell('dumpsys', 'input_method'):
        shell('input', 'keyevent', 'BACK')


def draft(prefix):
    ui('Checkout', True)
    ui('Your answer', shot=prefix + '-question')
    enter(0, 'Use green')
    ui('Review reply', True)
    ui('Send reply', shot=prefix + '-review')


def walk():
    adb('install', next((ANDROID / 'app/build/outputs/apk/debug').glob('*.apk')))
    shell('wm', 'size', '800x1800'); shell('wm', 'density', '300')
    shell('settings', 'put', 'secure', 'show_ime_with_hard_keyboard', '0')
    adb('reverse', 'tcp:47625', 'tcp:47625')
    line = phones.Phones(wire.HOME / 'walk', wire.Desk(), address=('127.0.0.1', '255.255.255.255'))
    attach(line, TEAM)
    wire.run(line.open())
    start(); ui('PC agents', True, '01-local')
    ui('Pair with your PC', shot='02-pair')
    enter(0, '127.0.0.1'); enter(1, line.print.replace(':', '')[:32]); enter(2, line.pair()['code'])
    line.desk.answer.clear()
    ui('Compare numbers', True); ui('Match this number', shot='03-compare')
    line.desk.answer.set()
    ui('Checkout', shot='04-home-light')
    shell('cmd', 'uimode', 'night', 'yes'); start()
    ui('Checkout', shot='05-home-dark')
    shell('input', 'keyevent', 'HOME')
    shell('log', '-t', 'PhoneWalk', 'Opening paired app from home')
    print(shell('am', 'start', '-W', '-n', APP + '/io.github.gibilator.terppilot.MainActivity'))
    ui('Checkout', shot='05-resume')
    ui('Build', True); ui('Cancel', True, '05-stop-one'); assert not TEAM.effects
    ui('Ship', True); ui('Waiting for you at the PC', shot='06-permission'); ui('Back to agents', True)
    draft('07'); TEAM.rows[0].update(state='working', status='working', updated=2)
    ui('That changed', shot='08-PC-answered'); assert not TEAM.effects
    TEAM.rows[0].update(state='needs_you', status='idle', updated=3)
    ui('Check again', True); draft('09'); TEAM.question = 'Which color should the $92 button for Ada use?'
    ui('That changed', shot='10-amount-changed'); assert not TEAM.effects
    ui('Check again', True); draft('11'); wire.run(line.close(leaving=True))
    line = phones.Phones(line.file.parent, line.desk, address=line.address); wire.run(line.open())
    ui('That changed', shot='12-restarted'); assert not TEAM.effects
    ui('Check again', True); draft('13'); ui('Send reply', True)
    ui('Reply submitted', shot='14-sent'); assert TEAM.effects == [('Checkout', 'Use green')]
    TEAM.rows[0].update(state='done', updated=4)
    start(); ui('Stop all', True); ui('Request stop', True, '15-stop-first'); ui('Request stop', True, '16-stop-second')
    ui('Stop requested', shot='17-stopped'); assert TEAM.effects == [('Checkout', 'Use green'), ('Build', 'stop'), ('Tests', 'stop')]
    TEAM.rows.append(dict(app='omp', title='Archive', id='Archive', state='working', status='working', updated=8,
                          _stop_ref='archive1', _stop_source=3))
    ui('Archive', True); ui('Request stop', True, '17-single-stop'); ui('Stop requested', shot='17-single-sent')
    assert TEAM.effects == [('Checkout', 'Use green'), ('Build', 'stop'), ('Tests', 'stop'),
                            ('Archive', 'Stop after this step. Do not start another one.')]
    TEAM.rows.pop()
    adb('reverse', '--remove', 'tcp:47625'); start(); ui('PC cannot be reached', shot='18-offline')
    adb('reverse', 'tcp:47625', 'tcp:47625'); ui('Check again', True); ui('Checkout', shot='19-reconnected')
    ui('Connection settings', True); ui('Turn notices on', True, '20-settings')
    TEAM.rows[0].update(state='needs_you', updated=5)
    ui('Allow', True); ui('Back to agents', True); ui('Checkout')
    shell('cmd', 'statusbar', 'expand-notifications'); ui('2 agents need you', shot='21-quiet')
    notification = adb('exec-out', 'cat', '/sdcard/window.xml').decode()
    assert notification.count('2 agents need you') == 1 and not any(x in notification for x in ['Checkout', 'Use green', 'Ada', 'Push release'])
    shell('cmd', 'statusbar', 'collapse')
    TEAM.rows.clear(); start(); ui('Start a chat', shot='22-empty')
    log = shell('logcat', '-d', '-s', 'ActivityTaskManager:I', 'PhoneReady:I', 'PhoneWalk:I')
    times = [s for s in log.splitlines() if ('Fully drawn' in s or 'Displayed' in s) and APP in s
             or 'PhoneReady' in s or 'PhoneWalk' in s]
    print(times); (OUT / 'timing.txt').write_text('\n'.join(times))
    line.desk.shut = True; start(); ui('The PC is locked', shot='23-locked')
    line.remove(line.list()[0]['id']); ui('Check again', True); ui('This phone is not paired', shot='24-revoked')
    wire.run(line.close()); print('PASS: exact reply once, stops once, PC answer, price change and restart void, lock, removal, reconnect')


if __name__ == '__main__':
    try: walk()
    except Exception:
        capture('failed')
        print(shell('logcat', '-d', '-s', 'AndroidRuntime:E')[-3000:])
        raise
