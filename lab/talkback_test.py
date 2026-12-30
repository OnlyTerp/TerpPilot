"""Ordinary talk: laughing, two people in the room, a word left over from the request before. Pure words and made-up voices, no window, no sound."""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent / "elsewhere"), str(Path(__file__).resolve().parents[1] / "src")]
import whose  # noqa: E402
import words  # noqa: E402

bad = 0


def check(what, ok, more=""):
    global bad
    bad += not ok
    print("ok  " if ok else "BAD ", what, "" if ok else more)


for text in "Hahaha.|Ha ha ha.|hahahahahaha|Hehe|LOL|Ah ha ha.".split("|"):
    check(f"laughing asks for nothing: {text}", words.is_nod(text) and words.is_um(text))
for text in "Haha, stop.|Ha, open it.|He|Hey|Hi|Haha yes.|Hawaii".split("|"):
    check(f"  that is more than laughing: {text}", not words.is_nod(text) and not words.is_um(text))

for first, second in (("Click in that post", "The mic's on."), ("Open Chrome", "I'll be right there."), ("Play the first one", "My mom is calling."), ("Click that", "Yeah, she's here."), ("Scroll down", "He said hello.")):
    check(f"for somebody else in the room: {first} | {second}", words.by_the_way(first, second) and not words.goes_on(first, second))
for first, second in (("Click that", "the blue one"), ("Click that", "and close it"), ("Click the post", "The post is from Ansem."), ("Click it", "The button is at the top."), ("Write to Nora", "The meeting is at nine."), ("Take a note", "The mic is broken."),
                      ("Open the folder", "The name is budget."), ("Play that", "He's the third."), ("Open the chat", "I meant the other one."), ("Search for lamps", "They're for the kitchen.")):
    check(f"more of the same request: {first} | {second}", not words.by_the_way(first, second) and words.goes_on(first, second))

for before, text, left in (("go to the next page", "page. Click in that post", "Click in that post"), ("go to the next", "page. Click in that post", "Click in that post"), ("delete it", "No. Open it", None), ("click stop", "Stop. Open the door", None),
                           ("open the first one", "One, two, three", None), ("", "page. Click in that post", None), ("go to the next page", "Page two, click it", None)):
    check(f"the word left over from the request before: {text}", words.without_tail(text, words.clean(before)) == (left or text), words.without_tail(text, words.clean(before)))


def voice(pitch, tops, seed, seconds=1.6):
    """A hummed voice: its height, and where it is bright."""
    g, t = np.random.default_rng(seed), np.arange(int(seconds * whose.RATE)) / whose.RATE
    f = 2 * np.pi * np.cumsum(pitch * (1 + .08 * np.sin(2 * np.pi * 2 * t + seed))) / whose.RATE
    x = sum(np.sin(k * f) * (.03 + sum(np.exp(-((k * pitch - top) / 200) ** 2) for top in tops)) for k in range(1, int(6000 / pitch)))
    return [(.05 * x / x.std() + .0005 * g.standard_normal(len(t))).astype(np.float32)]


his, hers = (110, (500, 1500, 2500)), (215, (800, 1200, 3400))
w = whose.Whose()
check("nobody is a stranger before he is known", not w.another(voice(*hers, 1)))
for n in range(3):
    w.heard(voice(*his, n), "open the calculator", 0, 1, .08)
    w.learn()
check("a clearly other voice is noticed, however loud", w.another(voice(*hers, 9)) and w.another([.2 * voice(*hers, 9)[0]]))
check("  his is not", not w.another(voice(*his, 9)) and not w.another([.2 * voice(*his, 8)[0]]))
w.forget()
check("the next call begins with what is known of him", w.another(voice(*hers, 9)) and not w.another(voice(*his, 9)))
w = whose.Whose()
w.called(voice(*his, 4))
check("who said the start phrase is known at once", w.another(voice(*hers, 9)) and not w.another(voice(*his, 9)))
for n in range(3):
    w.heard(voice(*hers, n), "did you feed the cat", 0, 1, .08)
    w.learn()
check("  and somebody who talks a lot beside him does not become him", w.another(voice(*hers, 9)) and not w.another(voice(*his, 9)))
w.called(voice(*hers, 4))
check("  until she says it herself", not w.another(voice(*hers, 9)))
w.forget()
check("  but no yes is judged by that", len(w.loud) == len(w.high) == len(w.rings) == 0)
sys.exit(bool(bad))
