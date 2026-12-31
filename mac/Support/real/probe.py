"""What does a hosted Mac let a program do? Reads only what is there and changes no right."""
import json, os, subprocess, time
from pathlib import Path

out = Path(os.environ['RUNNER_TEMP']) / 'real'
out.mkdir(exist_ok=True)
desk = str(out / 'desk')
history = Path.home() / 'Library/Application Support/TerpPilot/history.json'


def run(*a, t=40):
    try:
        r = subprocess.run([str(x) for x in a], capture_output=True, text=True, timeout=t)
        return (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 'TIMED OUT'


def say(name, text):
    print(f'== {name}\n{text}', flush=True)


say('csrutil', run('csrutil', 'status'))
for db in ('/Library/Application Support/com.apple.TCC/TCC.db', str(Path.home() / 'Library/Application Support/com.apple.TCC/TCC.db')):
    say(db, run('sudo', '-n', 'sqlite3', '-readonly', db, 'select service, client, auth_value, indirect_object_identifier from access order by 1,2'))
say('rights of a program started here', run(desk, 'rights'))
say('apps', run(desk, 'apps'))
say('apps on disk', run('ls', '/Applications', '/System/Applications'))
for app, script in {
    'Finder': 'tell application "Finder" to get name of every disk',
    'System Events': 'tell application "System Events" to get name of first process whose frontmost is true',
    'TextEdit': 'tell application "TextEdit" to make new document with properties {text:"hello"}',
    'Safari': 'tell application "Safari" to get name of every window',
    'Terminal': 'tell application "Terminal" to get name of every window',
    'Notes': 'tell application "Notes" to get name of every folder',
    'Reminders': 'tell application "Reminders" to get name of every list',
}.items():
    t = time.time()
    say(f'AppleScript {app}', run('osascript', '-e', script, t=25) + f' ({time.time() - t:.1f} s)')
    run('screencapture', '-x', out / f'probe-{app.replace(" ", "")}.png')

support = history.parent
support.mkdir(parents=True, exist_ok=True)
(support / 'settings.json').write_text(json.dumps(dict(ready=True, brain='server', serverAddress='http://127.0.0.1:8123/v1', serverModel='test-brain', speaks=False, bar=True)))
app = subprocess.Popen(['/Applications/TerpPilot.app/Contents/MacOS/TerpPilot', '--quiet'], stdin=subprocess.DEVNULL, stdout=(out / 'app.log').open('w'), stderr=subprocess.STDOUT)
time.sleep(6)
say('doctor', run('/Applications/TerpPilot.app/Contents/MacOS/TerpPilot', '--doctor', t=60))
say('own tree', run(desk, 'tree', app.pid)[:3000])
for i, (bundle, name, goal) in enumerate([
    ('com.apple.TextEdit', 'TextEdit', 'write Buy oat milk and two lemons'),
    ('com.apple.TextEdit', 'TextEdit', 'scroll down'),
    ('com.apple.finder', 'Finder', 'make a new folder called Receipts on the desktop'),
    ('com.apple.Safari', 'Safari', 'open a new tab'),
    ('com.apple.Terminal', 'Terminal', 'open a new tab'),
]):
    run('open', '-a', name)
    time.sleep(3)
    run(desk, 'activate', bundle)
    time.sleep(1)
    say(f'{i} front before', run(desk, 'front'))
    run('open', '-g', 'terppilot://ask?text=')
    time.sleep(1.2)
    run(desk, 'type', goal)
    run('screencapture', '-x', out / f'ask-{i}.png')
    run(desk, 'key', 'return')
    time.sleep(7)
    say(f'{i} front after', run(desk, 'front'))
    run('screencapture', '-x', out / f'after-{i}.png')
    say(f'{i} history', history.read_text()[:900] if history.exists() else 'none')
    say(f'{i} bar', '\n'.join(str((r['role'], r['title'], r['value'], r['about'])) for r in json.loads(run(desk, 'tree', app.pid) or '[]'))[:1500])
say('desktop', run('ls', '-la', Path.home() / 'Desktop'))
say('app still there', app.poll() is None)
app.terminate()
