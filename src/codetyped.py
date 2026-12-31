"""A literal insertion at one editor caret. Never select, copy, undo or try a second delivery."""
import collections
import re
import time

import borrow
import deaf
import letgo
import openfile
import pc
import small

PROGRAMS = re.compile(r"(?i)(?:godot.*|robloxstudio.*|zed|sublime_text|devenv|(?:rider|idea|webstorm|clion|goland|rustrover|studio)(?:64)?)\.exe")
CHANGED = 'The file, selection or cursor changed. I left it alone.'
UNKNOWN = 'I could not verify that paste. I did not undo it or try again. Check the text at the cursor.'


def fits(window):
    return not hasattr(window, "tap") and bool(PROGRAMS.fullmatch(getattr(window, "app", "") or "")) and not deaf.box(window.at["window_id"])


class Seen:
    """What a yes to such a text covers: the program is only a picture, and two pictures of the same script are never read quite alike. The title and nearly all of the words."""

    def __init__(self, window):
        window.look()
        self.title = window.title
        self.words = collections.Counter(w for r in window.rows.values() for w in str(r.get("label") or "").split() if len(w) > 2 and not w.isdigit())

    def __eq__(self, other):
        most = max(self.words.total(), other.words.total())
        return self.title == other.title and (self.words & other.words).total() >= .9 * most

    __hash__ = None


def prepare(me, window, text, script):
    """Only editor controls we can bind again just before delivery. Other programs keep their ordinary typing path."""
    app = window.app.casefold()
    if not re.search(r'[\r\n\t]', text) and not (app.startswith('godot') and re.search(r'''["'()[\]{}]''', text)):
        return None
    if app.startswith('godot') and not hasattr(window, 'tap'):
        import engine
        pid = window.at['pid']
        project = engine.project(pid)
        if project and (editor := engine.Editor(*project, pid)).ready():
            before = editor.ask('buffer')
            if before.get('focused'):
                if before.get('selection') or openfile.private(before['file']) or '@tool' in text:
                    raise small.Left(CHANGED)
                return Godot(editor, before)
    if app == 'notepad++.exe':
        import chords
        import codecontrol
        import native
        if native.kind(chords.focus(window.at['window_id']) or 0) == 'Scintilla':
            return Notepad(codecontrol.Scintilla(me, window, 'Notepad++'))
    if script and app in ('code.exe', 'cursor.exe') and openfile.fits(window):
        return Monaco(window)


class Godot:
    def __init__(self, editor, before):
        self.editor, self.before = editor, before

    def paste(self, text, check):
        check()
        return self.editor.ask('insert_at_caret', before=self.before, text=text).get('inserted') is True


class Notepad:
    def __init__(self, editor):
        import knobs
        self.editor = editor
        self.send = lambda *args: knobs.send(editor.at, *args)
        self.start, end = editor.offsets()
        self.size = self.send(2006)
        if self.start != end or self.send(2423):  # SCI_GETSELECTIONMODE: no rectangular or line selection
            raise small.Left(CHANGED)

    def paste(self, text, check):
        self.editor.guard()
        if self.editor.offsets() != (self.start, self.start) or self.size != self.send(2006) or self.send(2423):
            raise small.Left(CHANGED)
        data = text.replace('\n', ('\r\n', '\r', '\n')[self.send(2030)]).encode('utf-8')
        check()
        self.send(2179)  # SCI_PASTE is synchronous
        self.editor.guard()
        end = self.start + len(data)
        return (self.editor.offsets() == (end, end) and self.send(2006) == self.size + len(data)
                and all(self.send(2007, self.start + i) & 255 == byte for i, byte in enumerate(data)))


class Monaco:
    """The normal invisible IME is not the document. A changed title or a moved cursor is not proof of the bytes."""
    def __init__(self, window):
        self.window = window
        self.file, self.position = self.current()
        self.tabs = next((int(m[1]) for row in window.body if
                          (m := re.fullmatch(r'(?:Spaces|Tab Size): ([1-9]\d*)', row.get('label') or ''))), None)

    def current(self):
        import page
        window = self.window.read()
        file = openfile.of(window, saved_only=True)
        if (not file or not file.path or file.private or not file.row.get('focused')
                or not openfile.group(file.row['el'], page.client())[0]):
            raise small.Left(CHANGED)
        positions = [r['label'] for r in window.body if openfile.AT.match(r.get('label') or '')]
        if len(positions) != 1 or not re.fullmatch(r"Ln [\d.,\u202f\xa0' ]+, Col [\d.,\u202f\xa0' ]+", positions[0]):
            raise small.Left('I need one cursor in the file, with no selection.')
        marked = window.marked(file.row)
        if not marked or marked[0]:
            raise small.Left(CHANGED)
        return file, positions[0]

    def paste(self, text, check):
        dispatched = False

        def stay():
            nonlocal dispatched
            now, position = self.current()
            if (position != self.position or now.path != self.file.path or now.shown != self.file.shown
                    or now.saved != self.file.saved or now.text != self.file.text):
                raise small.Left(CHANGED)
            check()
            dispatched = True

        try:
            self.window.chord('ctrl+v', stay=stay)
        finally:
            # The editor can still be waiting to read the clipboard even after an error or stop.
            with letgo.through():
                verified = dispatched and self.received(text)
        return verified

    def received(self, text):
        import page
        before = self.file.text if self.file.silent else self.file.shown
        line, col = (int(re.sub(r'\D', '', part)) for part in self.position.split(', Col '))
        end = time.monotonic() + 5
        while time.monotonic() < end:
            time.sleep(.08)
            try:
                if self.file.silent:
                    after = openfile.on_disk(self.file.path) if self.file.saved else None
                    if after is None or len(after) != len(before) + len(text):
                        continue
                now = openfile.of(self.window.read(), saved_only=True)
                if not now or now.path != self.file.path or now.private or not now.row.get('focused'):
                    continue
                if not self.file.silent:
                    after = now.shown if not now.silent else None
                elif not now.saved or now.text != after:
                    continue
            except (page.Deaf, page.Stop, page.comtypes.COMError, pc.Trouble):
                continue
            if after is not None and len(after) == len(before) + len(text):
                start = 0
                for _ in range(line - 1):
                    start = before.find('\n', start) + 1
                    if not start:
                        return False
                # Monaco reports the visual column, not a byte or character offset.
                at, visual = start, 1
                while visual < col:
                    if at == len(before) or before[at] == '\n':
                        return False
                    if before[at] == '\t':
                        if not self.tabs:
                            return False
                        visual += self.tabs - (visual - 1) % self.tabs
                    else:
                        visual += 1
                    at += 1
                if visual != col:
                    return False
                return after.startswith(text, at) and before[:at] == after[:at] and before[at:] == after[at + len(text):]
        return False


def put(me, window, target, text):
    """One clipboard loan. No exception or negative receipt authorizes a fallback to ordinary keystrokes."""
    import page
    start = time.monotonic()
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    with borrow.Clip(window) as clip:
        def check():
            me.person_working(window)
            me.check()
            if not clip.ours():
                raise small.Left('The clipboard changed. I stopped before pasting.')
        check()
        clip.put(text)
        try:
            if not target.paste(text, check):
                raise small.Left(UNKNOWN)
        except (page.Stop, page.comtypes.COMError, pc.Trouble, ValueError, OSError) as e:
            raise small.Left(UNKNOWN) from e
    return dict(ok=True, text='', ms=round(1000 * (time.monotonic() - start), 1))
