"""Exercise the installed release build on a fresh GitHub Mac, never a user's desktop."""
import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile


# Use the process ID, not a window title: a screen recording grant isn't needed
# to count windows, and another application's pixels must not be published.
window = r'''
import AppKit
let pid = Int32(CommandLine.arguments[1])!
let deadline = Date().addingTimeInterval(25)
while Date() < deadline {
    let windows = CGWindowListCopyWindowInfo(.optionOnScreenOnly, kCGNullWindowID) as? [[String: Any]] ?? []
    for w in windows where w[kCGWindowOwnerPID as String] as? Int32 == pid {
        guard let id = w[kCGWindowNumber as String] as? Int,
              let bounds = w[kCGWindowBounds as String] as? NSDictionary,
              let rect = CGRect(dictionaryRepresentation: bounds), rect.width >= 800, rect.height >= 600 else { continue }
        print(id)
        exit(0)
    }
    Thread.sleep(forTimeInterval: 0.2)
}
exit(1)
'''


def launch(cwd):
    contents = Path('/Applications/TerpPilot.app/Contents')
    with (contents / 'Info.plist').open('rb') as info:
        revision = plistlib.load(info)['TerpPilotRevision']
    if revision != os.environ['GITHUB_SHA'][:12]:
        raise RuntimeError('Installed app does not match the checked-out revision: ' + revision)
    app = contents / 'MacOS' / 'TerpPilot'
    env = {k: os.environ[k] for k in ('HOME', 'TMPDIR', 'USER', 'LOGNAME', 'PATH', 'LANG') if k in os.environ}
    options = dict(cwd=cwd, env=env, shell=False, stdin=subprocess.DEVNULL)
    script = Path(cwd) / 'window.swift'
    script.write_text(window)
    process = subprocess.Popen([app], **options)
    try:
        def visible():
            result = subprocess.run(['swift', script, str(process.pid)], timeout=60, check=True,
                                    stdout=subprocess.PIPE, **options)
            return int(result.stdout)

        number = visible()
        doctor = subprocess.run([app, '--doctor', '--json'], stdout=subprocess.PIPE, timeout=50, **options)
        report = json.loads(doctor.stdout)
        checks = {c['name']: c for c in report['checks']}
        missing = [name for name, c in checks.items() if c['needed'] and not c['ok']]
        expected = 0 if not missing else 2 if missing == ['Signed in'] else 1
        if doctor.returncode != expected or report['ok'] != (not missing):
            raise RuntimeError('Doctor status and checks disagree')
        for name in ('macOS', 'Apple silicon', 'Where it is', 'Signature', 'Its own folder'):
            if not checks[name]['ok']:
                raise RuntimeError('Installed app failed: ' + name)
        print('Doctor answered:', len(checks), 'checks; needed fixes:', missing, flush=True)
        if visible() != number or process.poll() is not None:
            raise RuntimeError('TerpPilot did not keep its window open')
        picture = Path(os.environ['RUNNER_TEMP']) / 'TerpPilot.png'
        try:
            subprocess.run(['/usr/sbin/screencapture', '-x', '-l', str(number), picture],
                           check=True, timeout=15, **options)
            subprocess.run(['sips', '-g', 'pixelWidth', '-g', 'pixelHeight', picture],
                           check=True, timeout=10, **options)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            picture.unlink(missing_ok=True)
            print('This runner did not provide a window picture')
        if process.poll() is not None:
            raise RuntimeError('TerpPilot exited during capture')
        print('Installed app still running:', process.pid, 'window:', number, 'revision:', revision)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted':
        raise SystemExit('Use only on a fresh GitHub-hosted Mac')
    with tempfile.TemporaryDirectory() as folder:
        launch(folder)
