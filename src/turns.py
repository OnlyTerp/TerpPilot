"""The end of what he says, when it is soft or comes after a breath: which words are still his, and which ones nobody may wait for.

People often say the last word or two far more softly than the rest. ears.py keeps listening then, and reads all of it at once. What is left alone behind a breath,
"to Karen", is often nothing to the speech model by itself, so it is read once more behind the words before it.
A stop, a no, a yes and any other answer are never held up for that, and nothing here can make one.
"""
import difflib

import numpy as np

import words

RATE = 16000
JOINS = 2.5                     # so many seconds after his last words he may still be in the same sentence, as in app.py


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
