"""Text at the cursor in the code of VS Code or an editor made from it: in one piece, and read back.

Letter by letter it puts brackets, quotes and indents of its own in between, and the lines become one. So the text is pasted. What stands in front of the cursor then is copied and compared, and if that
is not the text, it is taken out again and he hears so. His own clipboard comes back, and what he types meanwhile stays.
"""
import contextlib
import re
import time

import activity
import borrow
import letgo
import openfile
import pc
import small

NUMBER = r"(\d(?:[\d.,\u202f\xa0' ]*\d)?)"
PLACE = re.compile(rf"(?:[^\W\d]+\.? {NUMBER}(?:, |[\uff0c\u3001] ?)[^\W\d]+\.? {NUMBER}|{NUMBER}\. [^\W\d]+, {NUMBER}\. [^\W\d]+|\u7b2c {NUMBER} \u884c\uff0c ?\u7b2c {NUMBER} \u6b04)(?: ?\([^()]*\))?")         # "Ln 14, Col 7 (3 selected)", in his language. Turkish and Chinese put the number first or in the middle
UNDONE = "the editor did not take the text exactly, so I took it out again. The file is as it was"
LEFT = "the editor did not take the text exactly, and I could not make sure that it is out again. Look at the script before anything else"
SLOW = 8                                # seconds that a busy VS Code may need to paste
TYPED = "You typed while I was writing. My text is in, and what you typed is not: type that again."
INEXACT = "You used the window while I was writing, and my text may not be in exactly. Look at that place: Ctrl+Z takes it back. If yours is gone, type that again."
AT_ONE = "You used the window while I looked where the cursor is. Look at that line: if its line break is gone, Ctrl+Z brings it back."
TYPED_OUT = "Your script is NOT as it was: you typed while I was writing. Press Ctrl+Z until it is right, before you save, and type that again if it is gone."


def whole(window, text):
    """Does this have to go into the code at the cursor in one piece? Letter by letter, the editor puts brackets, quotes and indents of its own in between."""
    return bool(re.search(r"[\n(\[{<\"'`]", text)) and bool((box := openfile.box(window)) and box["focused"])


def line(window):
    """A function that gives what VS Code says at the bottom right, "Ln 14, Col 7 (3 selected)", or None where it says nothing."""
    row = next((r for r in window.body if r.get("role") == "Button" and PLACE.fullmatch(r.get("label") or "")), None)
    return row and (lambda: row["el"].CurrentName or "")


def moved(was, now, text, closely=True):
    """Is the cursor behind this text, by what the editor says of its place before and after? closely: to the letter, and not only in the right line."""
    if not (was_at := PLACE.fullmatch(was)) or not (now_at := PLACE.fullmatch(now)):
        return False
    (a, b), (c, d) = ([int(re.sub(r"\D", "", x)) for x in m.groups() if x] for m in (was_at, now_at))
    rows, exact = text.split("\n"), closely and text.isascii() and "\t" not in text
    if "(" in now:
        return False
    if len(rows) > 1:
        return (c <= a + len(rows) - 1 if "(" in was else c == a + len(rows) - 1) and (not exact or d == len(rows[-1]) + 1)
    return c <= a if "(" in was else c == a and (d == b + len(text) if exact else d > b)


def landed(says, stood, text):
    """VS Code fetches what is pasted by itself. That can take a while, and whatever is marked by then would be gone. So nothing is marked before the text is there.
    The place it tells can be from before the last key, so each one that was seen meanwhile counts as the place before. Gives whether it is in, as far as that tells."""
    if not says or not stood:
        letgo.pause(1)
        return False
    seen, since, end = [stood], time.monotonic(), time.monotonic() + SLOW
    while True:
        now = says()
        if now and now != seen[-1]:
            if any(moved(x, now, text) for x in seen):
                return True
            seen.append(now)
            since = time.monotonic()
        elif len(seen) > 1 and time.monotonic() - since > 1:
            return any(moved(x, seen[-1], text, False) for x in seen[:-1])
        if time.monotonic() > end:
            raise pc.Trouble("the editor shows nothing of the text")
        letgo.pause(.005)


def put(me, window, text):
    """The driver's own form of answer, or None where the cursor is in no text, and nothing was typed then."""
    text, hwnd = text.replace("\r\n", "\n").replace("\r", "\n"), window.at["window_id"]
    watch = getattr(me, "activity", None)
    inputs = lambda: watch.mark(hwnd)[0] if watch else 0
    stood = ""                                  # what the last look saw in front of the cursor
    says, start = line(window), time.perf_counter()
    began, in_, loose, sure = inputs(), False, False, False         # in_: our text was pasted. sure: and the editor says so. loose: the text in front of the cursor is or was marked, and it is not known yet whether his next letter took its place

    @contextlib.contextmanager
    def to_the_end():
        """What is marked is unmarked again, also after his stop and while he types."""
        halted = getattr(me, "halted", False)
        with letgo.through():
            try:
                me.halted = False
                yield
            finally:
                me.halted = halted or me.halted

    def answer(why=""):
        return dict(ok=not why, ms=round(1000 * (time.perf_counter() - start), 1), text=why)

    def key(keys, bare=False):
        from pilot import Stop                  # it imports this
        if not bare:
            me.check()
            me.person_working(window)
        try:
            window.chord(keys)
        except Stop as e:
            raise pc.Trouble(str(e))
    with borrow.Clip(window) as clip:
        def copy(bare=False):
            got = clip.copied(lambda: key("ctrl+c", bare), wait=.6)
            return None if got is None else got.replace("\r\n", "\n")

        def look(first="ctrl+shift+home", bare=False, back="right"):
            """(all that stands in front of the cursor, did he leave the window alone meanwhile). The cursor is where it was afterwards."""
            nonlocal loose
            seen = inputs()
            if not bare:
                me.check()
                me.person_working(window)
            with to_the_end():
                loose = True
                try:
                    key(first, True)
                    got = copy(True)
                finally:
                    key(back, True)
            return got, inputs() == seen

        def before():
            nonlocal loose, stood
            got, clean = look()
            if not clean:
                me.person_working(window)       # it waits until he is done, and raises
            loose, stood = False, got or ""
            return got

        def mend():
            """He used the window, or an error came, while it was marked or before anybody had looked at our text. "in": that stands there, and nothing is gone. "again": it does once more, after what
            he typed in its place was taken back. "other": nothing is gone, and ours is not there exactly. Nothing: it cannot be told. Only what he typed just now is ever taken back, never an older change of his."""
            nonlocal loose
            undone, end = 0, time.monotonic() + 60
            with to_the_end():
                while time.monotonic() < end:
                    if watch and time.perf_counter() - watch.mark(hwnd)[1] < activity.QUIET:
                        letgo.pause(.03)
                        continue
                    typed = inputs() - began
                    marked = copy(True) if undone else None
                    has, clean = look(bare=True)
                    rest, still = look("ctrl+shift+end", True, "left")
                    if not clean or not still:
                        continue
                    has, rest = has or "", rest or ""
                    ours = text in has + rest
                    # Taking back marks again what his letter replaced: all that was in front of the cursor. With nothing marked, copying takes the line, and that proves nothing.
                    if not undone and len(has) > 3 * typed and (ours if in_ else has.split("\n")[0] == stood.split("\n")[0]) or undone and marked == has and "\n" in has.strip("\n"):
                        loose = False
                        return "other" if not in_ or not ours else "again" if undone else "in"
                    if undone >= typed:         # a step back for each of his keys at most
                        break
                    key("ctrl+z", True)
                    undone += 1
                for _ in range(undone):
                    key("ctrl+y", True)
            return None

        def put_in():
            nonlocal in_, sure
            clip.put(text)
            stands = says and says()
            key("ctrl+v")
            in_ = True
            sure = landed(says, stands, text)
            return before()

        def take_out():
            nonlocal in_, loose
            key("ctrl+z")
            in_, loose = False, True            # it can have taken back a letter of his instead
            return before()

        def checked(work):
            try:
                return work()
            except BaseException as e:
                if not (loose or in_ and inputs() != began):
                    raise
                how = mend()
                if isinstance(e, letgo.Halt) or getattr(me, "halted", False) or not isinstance(e, Exception):
                    raise
                if how == "in":
                    return text                 # it stands there, and his letters with it
                raise small.Which({"again": TYPED, "other": INEXACT}.get(how, TYPED_OUT)) from e
        try:
            if "\n" in text and (marked := copy()) and marked.count("\n") > 4 * text.count("\n") + 4 and (file := openfile.of(window)) and marked.strip() == file.text.strip():
                return answer("all of the file is marked, and this text would have taken its place, so nothing was typed. Press left, and mark only what goes")
            if copy() is None:                  # a marked text or a line comes with this. An empty line, only with the next one, and that marks no more than its line break
                got, clean = look("shift+left")
                if not clean:
                    raise small.Which(AT_ONE)
                if got is None:
                    return None
            loose = False
        except pc.Trouble as e:
            return answer(f"nothing was typed, because {str(e).removeprefix('nothing was typed, because ')}")       # a key that he holds, say. Not: no cursor
        try:
            has = checked(put_in)
            if has is not None and has.endswith(text):
                return answer()
            if not sure:                        # perhaps it is not in at all, and going back would take his own last change
                return answer(LEFT)
            now = checked(take_out)
        except pc.Trouble as e:
            return answer(f"{e}. {LEFT}")
        out = now is not None and has is not None and now != has and (has.startswith(now) or not now)
        return answer(UNDONE if out else LEFT)
