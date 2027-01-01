"""Offer the bundled mesh helper to Blender's own Install from Disk dialog.

No console, preference-file rewrite, reload of other scripts, restart or model input.
Only the foreground window from the local approval can receive the package.
"""
import hashlib
import os
from pathlib import Path
import tempfile
import time
import zipfile

import psutil

import gaming
import native
import pc
import physical
import privacy

HELPER = Path(__file__).resolve().parents[1] / 'kit' / 'blender_pilot.py'
# The script is outside the add-on folder whose contents the approval card seals.
DIGEST = '37fd088f4c830cb68ca7c4ae89847d9abfc483962253dc95e488fb0f5da8fe8c'
MANIFEST = '''schema_version = "1.0.0"
id = "terppilot"
version = "0.2.0"
name = "TerpPilot"
tagline = "Apply spoken edits to a mesh"
maintainer = "TerpPilot"
type = "add-on"
blender_version_min = "4.2.0"
license = ["SPDX:Apache-2.0"]
'''
FAILED = "I couldn't verify the helper in Blender. Check Preferences, Add-ons. I didn't send the edit."


def ready(pid):
    # Blender leaves its mailbox behind on exit. Windows reuses PIDs.
    folder = Path(os.environ['LOCALAPPDATA']) / 'TerpPilot' / 'Blender' / str(pid)
    try:
        return folder.stat().st_mtime >= psutil.Process(pid).create_time()
    except (OSError, psutil.Error):
        return False


def source():
    try:
        code = HELPER.read_bytes().replace(b'\r\n', b'\n')
    except OSError:
        raise pc.Trouble('This installation is missing the Blender helper.') from None
    if hashlib.sha256(code).hexdigest() != DIGEST:
        raise pc.Trouble('The Blender helper has changed. I did not install it.')
    return code


def single(hwnd, pid):
    windows = [(h, p) for h, p, _ in native.titles() if native.kind(h) == 'GHOST_WindowClass']
    if windows != [(hwnd, pid)] or (privacy.program(pid) or '').casefold() != 'blender.exe' or native.u.GetForegroundWindow() != hwnd:
        raise pc.Trouble('Keep just one Blender window open and in front. I did not send the edit.')


def dialog(words):
    lines = {line.strip().casefold() for line in words.splitlines()}
    return {'install from disk', 'user repository', 'user default', 'enable add-on', 'cancel'} <= lines


COVERED = "My own bar lies over Blender there. Move it aside and say it again. Nothing was put in, and I didn't send the edit."


def over(hand, inside):
    """The mouse over Blender, where nothing of our own bar shows: the middle, or a place further up and to the left. Blender takes a package anywhere in its window."""
    left, top, right, bottom = inside
    for across, down in ((.5, .5), (.3, .3), (.12, .45), (.5, .2)):
        point = left + round(across * (right - left)), top + round(down * (bottom - top))
        try:
            hand.move(*point, True)
            return point
        except physical.Covered:
            pass
    raise pc.Trouble(COVERED)


def install(window, code, current):
    import carry
    hwnd, pid = window.at['window_id'], window.at['pid']
    title = native.title(hwnd)

    def check():
        if not current() or native.title(hwnd) != title:
            raise pc.Trouble('The Blender request changed. I did not send the edit.')

    single(hwnd, pid)
    gaming.keys_free()
    check()
    if ready(pid):
        return
    # A click on our own approval card counts as recent input too.
    if native.untouched() < .5:
        time.sleep(.5)
    if native.untouched() < .5 or 'install from disk' in window.look().ocr.casefold():
        raise pc.Trouble('Finish in Blender and pause the mouse and keyboard first. Nothing was installed.')
    try:
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'terppilot.zip'
            with zipfile.ZipFile(package, 'x') as archive:
                archive.writestr('blender_manifest.toml', MANIFEST)
                archive.writestr('__init__.py', code)
            with physical.Session(hwnd, check) as hand:
                if native.untouched() < .5:
                    raise pc.Trouble('Pause the mouse and keyboard first. Nothing was installed.')
                original = hand.where()
                point = over(hand, native.inside(hwnd))
                hand.pause(.15)
                single(hwnd, pid)

                def going():
                    try:
                        hand.guard()
                    except physical.DeliveryError:
                        raise pc.Trouble(FAILED) from None

                trip = carry.Trip(hwnd, going=going, files=[str(package)])
                trip.set()
                if not trip.carry([point]):
                    raise pc.Trouble(FAILED)
                hand.pause(.45)
                # Only accept the new extension dialog, never a legacy overwrite,
                # a project prompt, or a question left open before the drop.
                if not dialog(window.look().ocr) or native.under_mouse(hwnd) != point:
                    raise pc.Trouble(FAILED)
                single(hwnd, pid)
                hand.chord([13])
                end = time.monotonic() + 10
                while not ready(pid):
                    if time.monotonic() >= end:
                        raise pc.Trouble(FAILED)
                    hand.pause(.1)
                hand.move(*original)
            single(hwnd, pid)
            check()
    except (OSError, physical.DeliveryError):
        raise pc.Trouble(FAILED) from None
