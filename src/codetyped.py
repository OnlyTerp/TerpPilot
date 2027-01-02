"""Which native editors need the whole text before typing, and what a yes covers. And is this the code of VS Code? What is typed into that goes through codeput.py."""
import collections
import re

import deaf
import openfile

PROGRAMS = re.compile(r"(?i)(?:godot.*|robloxstudio.*|zed|sublime_text|devenv|(?:rider|idea|webstorm|clion|goland|rustrover|studio)(?:64)?)\.exe")           # not PyCharm: it moves the indent, and in Python that is the code


def code(window, row):
    """Is this the box of the code in VS Code or an editor made from it?"""
    return bool(row) and openfile.fits(window) and window.monaco(row)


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
