"""Capture a live document, never by opening the file named in its title."""
import io
from pathlib import Path
import re
import subprocess
import time
from types import SimpleNamespace

import borrow
import chords
import deaf
import door
import eyes
import fresh
import native
from pc import Trouble, Unmatched
import physical
import pickers
import privacy


GIMP = 'Export Image'
PNG = 'Export Image as PNG'
COPY = 'Select file to save a copy to'
MIX = 'Export Audio'
CHANGED = 'The editor or its export window changed. I stopped.'


def press(hand, *keys):
    """The last down can change the foreground immediately. Only release after that."""
    try:
        for key in keys:
            hand.key(key)
    finally:
        for key in reversed(keys):
            hand.key(key, False)


def control(hwnd, kind, label='', number=None):
    matches = [h for h, k, _ in native.parts(hwnd) if k == kind and (number is None or native.u.GetDlgCtrlID(h) == number)
               and (not label or native.words(h).replace('&', '') == label)]
    if len(matches) != 1 or not native.u.IsWindowEnabled(matches[0]):
        raise Trouble(f'I could not identify {label or kind} in the export window.')
    return matches[0]


class Editor:
    def __init__(self, window, pilot):
        self.pilot, self.window = pilot, window
        self.front = window.at['window_id']
        self.pid = window.at['pid']
        self.exe = Path(privacy.file(self.pid))
        self.app = window.app.lower()
        self.ink = self.app == 'inkscape.exe'
        self.audio = self.app == 'audacity.exe'
        self.dialog = COPY if self.ink else MIX if self.audio else GIMP
        self.initial = native.title(self.front)
        self.root = native.home(self.front) if self.initial == self.dialog else self.front
        self.title = native.title(self.root) if self.root else ''
        if (not self.title or self.exe.name.lower() != self.app or fresh.owner(self.root) != self.pid
                or native.kind(self.root) != ('wxWindowNR' if self.audio else 'gdkWindowToplevel')
                or not self.audio and not self.title.endswith('Inkscape' if self.ink else 'GIMP')
                or window.title and window.title.strip() != self.initial.strip()):
            raise Unmatched('Bring the open document or its Export dialog to the front.')
        self.guard(self.front, self.initial)

    def check(self):
        self.pilot.check()
        door.before_effect(self.pilot)
        if (fresh.owner(self.root) != self.pid or privacy.names.shut(self.root) or native.locked()):
            raise Trouble(CHANGED)

    def guard(self, hwnd, title, pid=None):
        self.check()
        if (native.u.GetForegroundWindow() != hwnd or fresh.owner(hwnd) != (pid or self.pid)
                or native.title(hwnd) != title or native.title(self.root) != self.title or not deaf.available(hwnd)):
            raise Trouble(CHANGED)

    def see(self, hwnd, title, *labels, pid=None):
        """Windows OCR stays on this PC. The picture is evidence, never an instruction."""
        from PIL import ImageGrab
        self.guard(hwnd, title, pid)
        buf = io.BytesIO()
        ImageGrab.grab(window=hwnd).save(buf, 'PNG')
        seen = {t.casefold().strip(':') for line in eyes.Reader().words(buf.getvalue()) for t, *_ in line}
        self.guard(hwnd, title, pid)
        if not set(labels) <= seen:
            raise Trouble('I could not recognize the export controls in the window in front.')

    def wait(self, test, seconds=10):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.check()
            if value := test():
                return value
            time.sleep(.06)
        raise Trouble('The editor did not finish the export. Check its window before trying again.')

    def opened(self, *titles):
        def ready():
            h = native.u.GetForegroundWindow()
            return h if h and native.title(h) in titles and native.u.IsWindowVisible(h) and native.u.IsWindowEnabled(h) else None
        h = self.wait(ready)
        time.sleep(.25)                         # let the dialog paint and focus its first field
        return h

    def capture(self, new, size):
        deaf.idle(self.check)
        dialog = self.front
        if self.front == self.root:
            with physical.Session(self.root, self.check) as hand:
                if self.audio:
                    menu = chords.meant(self.root, 'Ctrl+Shift+E')
                    if not menu or menu[0][-1] != 'Export Audio':
                        raise Trouble('I could not verify the Export Audio shortcut in Audacity.')
                else:
                    self.see(self.root, self.title, 'file', 'edit')
                self.guard(self.root, self.title)
                if self.ink:
                    press(hand, 17, 16, 18, 83)
                else:
                    press(hand, 17, 16, 69)
            dialog = self.opened(self.dialog, 'Audacity') if self.audio else self.opened(self.dialog)
        if self.audio and native.title(dialog) == 'Audacity':
            self.owned(dialog, 'Audacity')
            self.button(dialog, 'Audacity', 'Export to computer')
            dialog = self.opened(MIX)
        self.owned(dialog, self.dialog)
        if self.ink:
            return self.inkscape(dialog, new('.svg'), new('.png'), size)
        if self.audio:
            return self.audacity(dialog, new('.wav'))
        return self.gimp(dialog, new('.png'))

    def owned(self, hwnd, title):
        self.guard(hwnd, title)
        if native.home(hwnd) != self.root or native.kind(hwnd) != ('gdkWindowToplevel' if title == GIMP else '#32770'):
            raise Trouble(CHANGED)

    def button(self, hwnd, title, label):
        button = control(hwnd, 'BUTTON', label)
        self.owned(hwnd, title)
        if not native.u.PostMessageW(button, 0xf5, 0, 0):       # BM_CLICK on that button, never the default on the next dialog
            raise Trouble(CHANGED)

    def finished(self, path):
        self.wait(lambda: native.u.GetForegroundWindow() == self.root and deaf.available(self.root)
                  and path.is_file() and path.stat().st_size, 30)
        return path

    def gimp(self, hwnd, path):
        # GIMP on Windows cannot run a batch command in an existing instance.
        # The PNG plug-in receives a private path, not the original or the final name.
        with physical.Session(hwnd, self.check) as hand, borrow.Clip(self.window) as clip:
            self.see(hwnd, GIMP, 'name', 'home')
            def selected():
                hand.chord([17, 65])
                text = clip.copied(lambda: hand.chord([17, 67]))
                self.owned(hwnd, GIMP)
                if not text or clip.owed:
                    raise Trouble('I could not read the export name back from GIMP.')
                return text
            if not re.fullmatch(r'[^\\/:\r\n]+\.\w+', selected()):
                raise Trouble('The file name box does not have focus.')
            clip.put(str(path))
            hand.chord([17, 86])
            hand.pause(.12)
            if selected() != str(path):
                raise Trouble('GIMP did not take the full export path.')
            press(hand, 13)
        options = self.opened(PNG)
        pid = fresh.owner(options)
        plugin = Path(privacy.file(pid))
        import psutil
        try:
            worker = psutil.Process(pid)
            if (plugin.name.lower() != 'file-png.exe' or not plugin.is_relative_to(self.exe.parent.parent / 'lib' / 'gimp')
                    or worker.ppid() != self.pid):
                raise Trouble(CHANGED)
            with physical.Session(options, self.check) as hand:
                self.see(options, PNG, 'export', 'interlacing', 'metadata', pid=pid)
                press(hand, 13)
            self.wait(lambda: not worker.is_running(), 30)
        except psutil.Error as e:
            raise Trouble(CHANGED) from e
        # The file appears before GIMP has accepted the plug-in's result. An imported
        # picture then takes the export's name; an XCF keeps its own title.
        if re.search(r'\] \((?:imported|exported)\)-', self.title):
            self.wait(lambda: f'[{path.stem}] (exported)' in native.title(self.root))
        return self.finished(path)

    def inkscape(self, hwnd, svg, png, size):
        box = pickers.file_window(hwnd)
        if not box or box.kind != 'save' or not box.type or not native.words(box.type).endswith('(*.svg)'):
            raise Trouble('Choose Inkscape SVG in Save a Copy.')
        self.owned(hwnd, COPY)
        pickers.Pickers(self.pilot.host).fill(box, str(svg))
        if pickers.text(box.box) != str(svg) or not native.words(box.type).endswith('(*.svg)'):
            raise Trouble(CHANGED)
        self.button(hwnd, COPY, 'Save')
        self.finished(svg)
        self.guard(self.root, self.title)
        if Path(privacy.file(self.pid)) != self.exe or not self.exe.with_name('libinkscape_base.dll').is_file():
            raise Trouble(CHANGED)
        # Use the executable of this editor, not a name from PATH or a command from the planner.
        command = [str(self.exe), str(svg), '--export-area-page', f'--export-filename={png}']
        if size:
            command.extend([f'--export-width={size[0]}', f'--export-height={size[1]}'])
        try:
            subprocess.run(command, cwd=svg.parent, shell=False, check=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except subprocess.SubprocessError as e:
            raise Trouble('Inkscape could not render the copy of the open drawing.') from e
        return png

    def audacity(self, hwnd, path):
        # Export to computer, not Share. A PCM mix gives us the precise length to check after encoding.
        name = control(hwnd, 'EDIT', number=3000)
        place = control(hwnd, 'EDIT', number=3001)
        folder = path.parent
        def options():
            self.owned(hwnd, MIX)
            control(hwnd, 'COMBOBOX', 'WAV (Microsoft)')
            if (native.send(control(hwnd, 'BUTTON', 'Entire Project'), 0xf0) != 1
                    or native.send(control(hwnd, 'BUTTON', 'Trim blank space before first clip'), 0xf0) != 0):
                raise Trouble('Choose Entire Project without trimming in Export Audio.')
        options()
        picker = pickers.Pickers(self.pilot.host)
        for box, value in ((name, path.name), (place, str(folder))):
            self.owned(hwnd, MIX)
            picker.fill(SimpleNamespace(box=box), value)
        options()
        if pickers.text(name) != path.name or pickers.text(place) != str(folder):
            raise Trouble('Audacity did not take the file name and folder.')
        self.button(hwnd, MIX, 'Export')
        return self.finished(path)
