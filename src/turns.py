"""The end of what he says, when it is soft or comes after a breath: which words are still his, and which ones nobody may wait for.

People often say the last word or two far more softly than the rest. ears.py keeps listening then, and reads all of it at once. What is left alone behind a breath,
"to Karen", is often nothing to the speech model by itself, so it is read once more behind the words before it.
A stop, a no, a yes and any other answer are never held up for that, and nothing here can make one.
"""
import collections
import difflib
import time

import numpy as np

import words

RATE = 16000
JOINS = 2.5                     # so many seconds after his last words he may still be in the same sentence, as in app.py


DAY = 16 * 3600                 # after so many seconds a pause of his says nothing any more


class Habit:
    """How long he stops to think in the middle of a sentence. Only lengths and when they were, in memory: nothing is written down, and Forget or a new start empties it.
    It can only give him more time than everybody gets, never less, and never more than MOST."""
    LEAST, MOST = words.QUIET, 1.9

    def __init__(self):
        self.kept = collections.deque(maxlen=24)

    def went_on(self, pause):
        """He paused that long and went on with the same request."""
        if .3 < pause < 4:
            self.kept.append((time.time(), pause))

    def whole(self):
        """One request was said in one go."""
        self.kept.append((time.time(), 0.0))

    def rest(self):
        """Seconds of quiet after which he has nearly always been done. One long pause proves nothing, and neither do those of yesterday."""
        now = time.time()
        while self.kept and not 0 <= now - self.kept[0][0] < DAY:
            self.kept.popleft()
        longer = sorted((p for _, p in list(self.kept) if p > self.LEAST - .15), reverse=True)
        return max(self.LEAST, min(self.MOST, longer[len(self.kept) // 8] + .15)) if len(longer) > max(2, len(self.kept) // 8) else self.LEAST

    def forget(self, since=0):
        self.kept = collections.deque((x for x in list(self.kept) if x[0] < since), maxlen=self.kept.maxlen)


def one(glued, said):
    """The same sound read in one piece, if that is the same request: nothing missing at its front or its end, and no stop, yes or no made out of it. Else the pieces, put together."""
    a, b = words.clean(glued), words.clean(said)
    alike = lambda x, y: difflib.SequenceMatcher(None, "".join(x), "".join(y), autojunk=False).ratio()
    n = max(2, len(a) // 3)
    return said if b and .6 * len(a) <= len(b) <= 1.3 * len(a) + 1 and not settled(said) and alike(a, b) > .7 and alike(a[-n:], b[-n:]) > .55 and alike(a[:n], b[:n]) > .55 and not left_out(a, b) else glued


GAP = 4                         # so many words in a row that one reading has and the other does not are no other spelling


def left_out(a, b):
    """Did the long reading skip a part of what he said? Of half a minute of speech the model sometimes writes down all but one sentence in the middle, and nobody would know which wish is gone."""
    lost = 0
    for kind, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        # "sales march dot csv" and "salesmarch.csv" are two spellings of the same: compared by their letters
        lost = max(lost, 0 if kind == "equal" else (j - i) - (m - k) if len("".join(a[i:j])) > 1.6 * len("".join(b[k:m])) + 6 else 0)
    return lost >= GAP


def settled(text):
    """A stop, a no, a yes, or anything else that only answers, and whatever begins with one: a television may have been written down behind it. No wait of these is touched."""
    first = " ".join(words.clean(text)[:1])
    return bool(words.quiets(text) or words.quiets(words.last(text)) or words.is_enough(text) or words.is_goodbye(text) or words.verdict(text) is not None or words.only_answer(text) or words.quiets(first) or words.verdict(first) is not None)



def apart(both, alone):
    """Does the end of a phrase, read by itself, have to stay a phrase of its own? A stop or a no always. A yes or another answer if it is not in what was read of both together."""
    end = words.clean(alone)
    return settled(alone) and (words.quiets(alone) or words.quiets(words.last(alone)) or words.verdict(alone) is False or words.verdict(" ".join(end[:1])) is False or words.clean(both)[-len(end):] != end)

def rest(had, text):
    """What he said after had, if text is both of them read at once. Nothing if that is not sure, and never a stop or an answer."""
    before, all_ = words.clean(had), words.clean(text)
    more = len(all_) - len(before)
    if not before or not 0 < more <= 8 or difflib.SequenceMatcher(None, " ".join(before), " ".join(all_[:len(before)]), autojunk=False).ratio() < .85:
        return ""
    left = words.tail(text, more)
    return "" if settled(left) or words.is_um(left) else left


def joined(last, sound, began):
    """A phrase behind the one before it, if they can be one sentence. last: the sound, the words and the end of that one."""
    gap = began - last[2] if last else JOINS
    return np.concatenate((last[0], np.zeros(int(max(0., gap) * RATE), np.float32), sound)) if gap < JOINS else sound
