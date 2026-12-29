"""Live checks of src/stepfresh.py. For a DISPOSABLE Windows PC only: they open and close programs, delete practice files and end Chrome.

Needs Cua Driver, Chrome, LibreOffice and `pip install websocket-client`. FRESH_ROOT is the copy of TerpPilot to test, so the version before a change can run the same.

    timing.py 100 paired        what the check adds to an ordinary step, in five programs
    natives.py, pages.py        40 changes between reading and pressing, in programs and on a page: who got the press?
    moving.py 20, sites.py 25   things that move by themselves: is a right press refused?
    odd.py 10                   a busy program, no name, two windows, a second monitor, announcements that never come

Keep the monitor on: while Windows has it off, Chrome shows no page to anybody.
"""
import os, subprocess, sys, time
from pathlib import Path
SRC = os.environ.get('FRESH_ROOT') or Path(__file__).resolve().parents[2].as_posix()
HERE = Path(__file__).resolve().parent; OUT = Path(os.environ.get('FRESH_OUT', 'C:/omp')); OUT.mkdir(exist_ok=True)
sys.path[:0] = [SRC + '/src', SRC + '/lab']
import native, page
from hands import Hands
from pilot import Window, TerpPilot
from horizon_script import Script
__all__ = ["Hands", "Window", "TerpPilot", "Script"]        # the others take these from here
ROOT = OUT / 'practice'; ROOT.mkdir(exist_ok=True)
DRIVER = Path(os.environ['LOCALAPPDATA']) / 'Programs/Cua/cua-driver/bin/cua-driver.exe'
TITLES = dict(Notepad='FreshTransport.txt', Settings='Settings', Explorer='FreshTransportFolder', Calc='FreshTransport.fods', Chrome='FreshTransport Chrome')
CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe'

def sheet_xml(n=500):
    return '<?xml version="1.0"?><office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:mimetype="application/vnd.oasis.opendocument.spreadsheet" office:version="1.3"><office:body><office:spreadsheet><table:table table:name="Practice">' + ''.join(f'<table:table-row><table:table-cell office:value-type="string"><text:p>Row {i}</text:p></table:table-cell><table:table-cell office:value-type="float" office:value="{i}"/></table:table-row>' for i in range(1, n + 1)) + '</table:table></office:spreadsheet></office:body></office:document>'

def find(title, wait=25):
    end = time.time() + wait
    while time.time() < end:
        hit = [(h, p) for h, p, t in native.titles() if title in t]
        if hit: return hit[0]
        time.sleep(.2)
    raise SystemExit(f'no window {title}: {native.titles()}')

ROWS = '<!doctype html><title>FreshTransport Chrome</title><h1>Orders</h1><table>' + ''.join(f'<tr><td>Order for person {i}</td><td><label><input type=checkbox aria-label="Mark person {i}"></label></td><td><button>Details {i}</button></td></tr>' for i in range(1000)) + '</table>'

def launch(name):
    if name == 'Notepad':
        f = ROOT / 'FreshTransport.txt'; f.write_text('Fresh transport practice\n' * 500)
        subprocess.Popen(['notepad.exe', str(f)])
    elif name == 'Settings':
        subprocess.run('taskkill /f /im SystemSettings.exe', shell=True, capture_output=True); time.sleep(1); os.startfile('ms-settings:display')
    elif name == 'Explorer':
        d = ROOT / 'FreshTransportFolder'; d.mkdir(exist_ok=True)
        for i in range(500): (d / f'Row-{i:04}.txt').write_text(str(i))
        subprocess.Popen(['explorer.exe', str(d)])
    elif name == 'Calc':
        f = ROOT / 'FreshTransport.fods'; f.write_text(sheet_xml())
        subprocess.Popen(['C:/Program Files/LibreOffice/program/soffice.exe', '--norestore', '--nofirststartwizard', '--nologo', '--calc', str(f)])
    elif name == 'Chrome':
        f = ROOT / 'orders.html'; f.write_text(ROWS)
        subprocess.Popen([CHROME, f'--user-data-dir={OUT}/chromeprofile', '--no-first-run', '--no-default-browser-check', '--window-size=1100,750', f.as_uri()])

def window(hands, name):
    if name == 'Settings' or not any(TITLES[name] in t for _, _, t in native.titles()): launch(name)
    find(TITLES[name], 90); time.sleep(1.5)
    out = [(page.Page if name == 'Chrome' else Window)(hands, p, x) for x, p, t in native.titles() if TITLES[name] in t]
    for w in out:
        try: w.read()
        except Exception: pass
    return max(out, key=lambda w: len(w.rows))
