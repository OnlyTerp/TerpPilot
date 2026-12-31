"""Text at the cursor of a code editor that Windows cannot read into, such as Godot's: in one piece, and read back.

Letter by letter some get lost, brackets close themselves and every new line gets the indent twice, and a script that lacks one letter does not run. So it is
pasted, and what stands in front of the cursor then is copied and compared. If that is not the text, it is undone at once and he hears so.
"""
import collections
import re

import borrow
import deaf
import openfile
import pc

PROGRAMS = re.compile(r"(?i)(?:godot.*|robloxstudio.*|zed|sublime_text|devenv|(?:rider|idea|webstorm|clion|goland|rustrover|studio)(?:64)?)\.exe")           # not PyCharm: it moves the indent, and in Python that is the code
SETS_INDENT = re.compile(r"(?i)(?:devenv|(?:rider|idea|webstorm|clion|goland|rustrover|studio)(?:64)?)\.exe")        # these move what is pasted to the depth of its new place
UNDONE = "the editor did not take the text exactly, so I took it out again. The file is as it was"
LEFT = "the editor did not take the text exactly, and I could not make sure that it is out again. Look at the script before anything else"


def code(window, row):
    """Is this the box of the code in VS Code or an editor made from it?"""
    return bool(row) and openfile.fits(window) and window.monaco(row)


def unseen(window):
    """The cursor is in the code, and VS Code tells no other program so."""
    box = openfile.fits(window) and openfile.box(window)
    return box if box and box.get("unseen") and box["focused"] else None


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


def same(has, text, app):
    """Does what stands in front of the cursor end with exactly this?"""
    if has.endswith(text):
        return True
    if not SETS_INDENT.fullmatch(app):
        return False
    rows, had = ([x.strip() for x in t.split("\n")] for t in (text, has))
    return len(had) >= len(rows) and had[-len(rows):][1:] == rows[1:] and had[-len(rows)].endswith(rows[0])


def put(me, window, text):
    """The driver's own form of answer, or None where the cursor is in no text, and nothing was typed then."""
    text, hwnd = text.replace("\r\n", "\n").replace("\r", "\n"), window.at["window_id"]
    ms = 0

    def key(keys):
        nonlocal ms
        me.check()
        me.person_working(window)
        if hasattr(window, "tap"):              # VS Code
            from pilot import Stop              # it imports this
            try:
                return window.chord(keys)
            except Stop as e:
                raise pc.Trouble(str(e))
        r = me.shortcut(keys, window) if "+" in keys else me.send(window, "press_key", **window.at, key=keys)
        ms += r.get("ms") or 0
        if not r["ok"]:
            raise pc.Trouble(r.get("text") or "the editor did not take the key")
    with borrow.Clip(window) as clip:
        def copy():
            got = clip.copied(lambda: key("ctrl+c"), wait=.6)
            return None if got is None else got.replace("\r\n", "\n")

        def before():
            """All that stands in front of the cursor. The cursor is where it was afterwards."""
            key("ctrl+shift+home")
            try:
                return copy()
            finally:
                key("right")
        try:
            if hasattr(window, "tap") and (marked := copy()) and marked.count("\n") > 4 * text.count("\n") + 4 and (file := openfile.of(window)) and marked.strip() == file.text.strip():
                return dict(ok=False, ms=round(ms, 1), text="all of the file is marked, and this text would have taken its place, so nothing was typed. Press left, and mark only what goes")
            if copy() is None and before() is None:         # a marked text or a line comes with the first one. An empty line, only with the second
                return None
        except pc.Trouble:
            return None
        try:
            clip.put(text)
            key("ctrl+v")
            has = before()
            if has is not None and same(has, text, window.app):
                return dict(ok=True, ms=round(ms, 1), text="")
            key("ctrl+z")
            now = before()
        except pc.Trouble as e:
            return dict(ok=False, ms=round(ms, 1), text=f"{e}. {LEFT}")
        out = now is not None and has is not None and now != has and (has.startswith(now) or not now)
        return dict(ok=False, ms=round(ms, 1), text=UNDONE if out else LEFT)
