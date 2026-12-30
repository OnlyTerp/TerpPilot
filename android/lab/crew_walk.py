"""On an empty emulator only. Run the real TLS listener with a synthetic agent roster."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile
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


def ui(label, tap=False, shot=None, scroll=False):
    end = time.monotonic() + 17
    while time.monotonic() < end:
        shell('uiautomator', 'dump', '/sdcard/window.xml')
        xml = adb('exec-out', 'cat', '/sdcard/window.xml')
        root = ET.fromstring(xml)
        for node in root.iter('node'):
            caption = node.get('text') or node.get('content-desc', '')
            if caption.casefold().startswith(label.casefold()) and (not tap or node.get('clickable') == 'true'):
                if shot: capture(shot)
                if tap:
                    x, y, r, b = map(int, re.findall(r'\d+', node.get('bounds')))
                    shell('input', 'tap', (x + r) // 2, (y + b) // 2)
                return xml.decode()
        if scroll:
            shell('input', 'swipe', '450', '1440', '450', '820', '350')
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
    question = ui('Your answer', shot=prefix + '-question')
    assert 'Dictate answer' in question and 'Storefront' in question
    assert 'mInputShown=true' in shell('dumpsys', 'input_method')
    enter(0, 'Use green')
    ui('Review reply', True)
    ui('Send reply', shot=prefix + '-review')


def speech_fixture():
    """Build a permissionless speech stand-in outside of the app, never into either APK."""
    sdk = Path(os.environ['ANDROID_HOME'])
    platform = sdk / 'platforms/android-36/android.jar'
    tools = max((p for p in (sdk / 'build-tools').iterdir() if re.fullmatch(r'\d+\.\d+\.\d+', p.name)),
                key=lambda p: tuple(map(int, p.name.split('.'))))
    source = ANDROID / 'lab/speech'
    with tempfile.TemporaryDirectory() as work:
        def run(*args):
            subprocess.run(args, cwd=work, check=True, timeout=30)
        run('javac', '--release', '11', '-classpath', platform, '-d', '.', source / 'Words.java')
        run(tools / 'd8', '--lib', platform, '--min-api', '30', 'test/crew/speech/Words.class')
        run(tools / 'aapt2', 'link', '--manifest', source / 'AndroidManifest.xml', '-I', platform, '-o', 'words.apk')
        apk = Path(work) / 'words.apk'
        with zipfile.ZipFile(apk, 'a', zipfile.ZIP_DEFLATED) as bundle:
            bundle.write(Path(work) / 'classes.dex', 'classes.dex')
        run('keytool', '-genkeypair', '-keyalg', 'RSA', '-keystore', 'test.jks', '-storepass', 'android',
            '-keypass', 'android', '-dname', 'CN=Test', '-alias', 'test')
        run(tools / 'apksigner', 'sign', '--ks', 'test.jks', '--ks-pass', 'pass:android', apk)
        adb('install', '-r', apk)


def walk():
    if shell('getprop', 'ro.kernel.qemu').strip() != '1':
        raise RuntimeError('Use an empty Android emulator')
    speech_fixture()
    adb('install', next((ANDROID / 'app/build/outputs/apk/debug').glob('*.apk')))
    shell('wm', 'size', '800x1800'); shell('wm', 'density', '300')
    shell('settings', 'put', 'secure', 'show_ime_with_hard_keyboard', '0')
    adb('reverse', 'tcp:47625', 'tcp:47625')
    line = phones.Phones(wire.HOME / 'walk', wire.Desk(), address=('127.0.0.1', '255.255.255.255'))
    now = int(time.time())
    for row, minutes in zip(TEAM.rows, [18, 6, 13, 3, 2, 3]):
        row.update(updated=now - minutes * 60, place='Storefront')
    attach(line, TEAM)
    wire.run(line.open())
    start(); ui('PC agents', True, '01-local')
    ui('Pair with your PC', shot='02-pair')
    enter(0, '127.0.0.1'); enter(1, line.print.replace(':', '')[:32]); enter(2, line.pair()['code'])
    line.desk.answer.clear()
    ui('Compare numbers', True); ui('Match this number', shot='03-compare')
    line.desk.answer.set()
    board = ui('Checkout', shot='04-home-light')
    assert 'Which color' in board and 'system error' in board and 'Stop this agent' not in board and 'Stop all' not in board
    assert 'Wants to push the release to origin' in board and 'Allow it at the PC' in board and 'wants an OK' not in board
    shell('settings', 'put', 'secure', 'show_ime_with_hard_keyboard', '1')
    shell('settings', 'put', 'system', 'font_scale', '1.5'); start()
    ui('Checkout', True, '04-large-light'); ui('Your answer')
    ui('Dictate answer', shot='04-large-question')
    shell('settings', 'put', 'system', 'font_scale', '1')
    shell('cmd', 'uimode', 'night', 'yes'); start()
    ui('Checkout', shot='05-home-dark')
    shell('input', 'keyevent', 'HOME')
    shell('log', '-t', 'PhoneWalk', 'Opening paired app from home')
    print(shell('am', 'start', '-W', '-n', APP + '/io.github.gibilator.terppilot.MainActivity'))
    ui('Checkout', shot='05-resume')
    ui('Search', True); ui('Back to agents', True, '05-failure')
    ui('1 done', True); ui('Docs', True, '05-done', scroll=True); ui('Back to agents', True, '05-done-detail')
    ui('1 done', True); ui('2 at work', True)
    work = ui('Build', True, '05-expanded', scroll=True)
    assert 'Stop this agent' not in work
    assert 'Stop all' not in ui('Stop this agent', True, '05-working-agent')
    ui('Cancel', True, '05-stop-one'); assert not TEAM.effects
    ui('Ship', True); permission = ui('Allow it at the PC', shot='06-permission')
    assert 'Wants to push the release to origin' in permission and 'wants an OK' not in permission
    assert 'Dictate answer' not in permission and 'EditText' not in permission
    ui('Back to agents', True)
    ui('Checkout', True); ui('Dictate answer', True); ui('Return test words', True)
    ui('Use green', shot='06-dictated')
    assert not TEAM.effects
    shell('input', 'keyevent', 'BACK')
    ui('Review reply', True); ui('Cancel', True, '06-voice-review')
    assert not TEAM.effects
    ui('Checkout', True); ui('Dictate answer', True); ui('Return test words')
    original = TEAM.question
    TEAM.question = 'Which color for a different button?'
    ui('Return test words', True); ui('That question changed', shot='06-voice-void')
    assert not TEAM.effects
    TEAM.question = original
    ui('Check again', True)
    draft('07'); TEAM.rows[0].update(state='working', status='working', updated=now - 120)
    ui('That changed', shot='08-PC-answered'); assert not TEAM.effects
    TEAM.rows[0].update(state='needs_you', status='idle', updated=now - 60)
    ui('Check again', True); draft('09'); TEAM.question = 'Which color should the $92 button for Ada use?'
    ui('That changed', shot='10-amount-changed'); assert not TEAM.effects
    ui('Check again', True); draft('11'); wire.run(line.close(leaving=True))
    line = phones.Phones(line.file.parent, line.desk, address=line.address); wire.run(line.open())
    ui('That changed', shot='12-restarted'); assert not TEAM.effects
    ui('Check again', True); draft('13')
    TEAM.rows.append(dict(TEAM.rows[0], title='Catalog', id='Catalog', updated=now - 1500))
    ui('Send reply', True)
    next_question = ui('Reply submitted', shot='14-sent')
    assert 'Catalog' in next_question and 'Use green' not in next_question and 'Dictate answer' in next_question
    assert TEAM.effects == [('Checkout', 'Use green')]
    TEAM.rows.pop()
    TEAM.rows[0].update(state='done', updated=now)
    start(); ui('2 at work', True); ui('Stop all', True, '15-at-work', scroll=True)
    ui('Request stop', True, '15-stop-first'); ui('Request stop', True, '16-stop-second')
    ui('Stop requested', shot='17-stopped'); assert TEAM.effects == [('Checkout', 'Use green'), ('Build', 'stop'), ('Tests', 'stop')]
    TEAM.rows.append(dict(app='omp', title='Archive', id='Archive', state='working', status='working', updated=now,
                          _stop_ref='archive1', _stop_source=3))
    ui('Archive', True, scroll=True); ui('Stop this agent', True)
    ui('Request stop', True, '17-single-stop'); ui('Stop requested', shot='17-single-sent')
    assert TEAM.effects == [('Checkout', 'Use green'), ('Build', 'stop'), ('Tests', 'stop'),
                            ('Archive', 'Stop after this step. Do not start another one.')]
    TEAM.rows.pop()
    adb('reverse', '--remove', 'tcp:47625'); start(); ui('PC cannot be reached', shot='18-offline')
    adb('reverse', 'tcp:47625', 'tcp:47625'); ui('Check again', True); ui('Ship', shot='19-reconnected')
    ui('Connection settings', True, scroll=True); ui('Turn notices on', True, '20-settings')
    TEAM.rows[0].update(state='needs_you', updated=int(time.time()))
    ui('Allow', True); ui('Back to agents', True); ui('Checkout')
    shell('cmd', 'statusbar', 'expand-notifications'); ui('2 agents need you', shot='21-quiet')
    notification = adb('exec-out', 'cat', '/sdcard/window.xml').decode()
    assert notification.count('2 agents need you') == 1 and not any(x in notification for x in ['Checkout', 'Use green', 'Ada', 'release to origin'])
    shell('cmd', 'statusbar', 'collapse')
    TEAM.rows.clear(); start(); ui('Start a chat', shot='22-empty')
    log = shell('logcat', '-d', '-s', 'ActivityTaskManager:I', 'PhoneReady:I', 'PhoneWalk:I', 'PhoneStart:I')
    times = [s for s in log.splitlines() if ('Fully drawn' in s or 'Displayed' in s) and APP in s
             or 'PhoneReady' in s or 'PhoneWalk' in s or 'PhoneStart' in s]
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
