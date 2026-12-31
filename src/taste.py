""""Hm, that looks way too big, honestly": what he says right after something was made is about that thing, and it is changed by a sensible step instead of a question.

One place knows what the word means (size, loudness, light, speed, place) and by how much. What "that" is comes from what the last job did, see made.over(). It never reads a name from the screen.
"""
import re
from typing import NamedTuple

LEAD = r"(?:(?:h+m+|u+m+|u+h+|oh|ah|okay|ok|well|so|hey|no|wait|wow|yeah|yikes|honestly|actually|i think|i guess|i feel like|to me|now|but|and|ugh|sorry)\b[ ,.!-]*)*"
TAIL = r"(?:[ ,.!-]+(?:honestly|though|to me|i think|i guess|now|somehow|for me|for my taste|for that|for this|there|here|actually|really|you know|man|sorry|right|if you ask me))*[ .!]*"
THAT = r"(?:that|it|this)(?: one| thing)?"
LOOKS = r"(?:(?: is|'s|s)|(?: (?:looks?|seems?|feels?|sounds?|plays?|runs?|sits?|stands?|goes|moves?|turned out|came out|seems to be|appears)))"
MUCH = r"(?P<much>way|far|much|a lot|a bit|a little|a tad|slightly|a little bit|just a bit|kind of|kinda|a touch|still|just|really|still a bit|still way)"
# the word he uses: which property it is, and whether there is too much of it (-1: less) or too little (1: more)
WORDS = {"big": ("size", -1), "large": ("size", -1), "huge": ("size", -1), "tall": ("size", -1), "wide": ("size", -1), "small": ("size", 1), "tiny": ("size", 1), "little": ("size", 1), "short": ("size", 1),
         "loud": ("loudness", -1), "quiet": ("loudness", 1), "soft": ("loudness", 1), "dark": ("light", 1), "dim": ("light", 1), "bright": ("light", -1), "light": ("light", -1),
         "fast": ("speed", -1), "quick": ("speed", -1), "slow": ("speed", 1),
         "far left": ("place", "right"), "far right": ("place", "left"), "high": ("place", "down"), "high up": ("place", "down"), "far up": ("place", "down"), "low": ("place", "up"), "far down": ("place", "up")}
SAID = re.compile(rf"(?i){LEAD}(?:{THAT}(?: still)?{LOOKS} )?(?:{MUCH} )?too (?P<word>{'|'.join(sorted(WORDS, key=len, reverse=True))}){TAIL}")
LESS = {"bit": .85, "plain": 2 / 3, "way": .5}
DECIBELS = {"bit": 3, "plain": 6, "way": 12}
SHARE = {"bit": .15, "plain": .5, "way": 1}          # of its own width


class Taste(NamedTuple):
    what: str               # size, loudness, light, speed or place
    way: object             # -1 less, 1 more, or where to
    much: str               # bit, plain or way
    word: str               # as he said it

    @property
    def times(self):
        return LESS[self.much] if self.way == -1 else round(1 / LESS[self.much], 4)

    @property
    def decibels(self):
        return DECIBELS[self.much] * self.way


def said(text):
    """What is too much or too little, if that is all he says. "It's too big to read" and "the file is too big" are something else."""
    m = SAID.fullmatch(" ".join(str(text or "").replace("\u2019", "'").split()))
    if not m:
        return None
    word = m["word"].casefold()
    much = (m["much"] or "").casefold()
    return Taste(*WORDS[word], "way" if re.search(r"way|far|much|a lot", much) else "bit" if re.search(r"bit|little|tad|slightly|touch|kind", much) else "plain", word)


def planner(text, last):
    """For the brain, where the program has no short way of its own: what he means, and by how much. last: what the last job did, in its own words."""
    t = said(text)
    if not t or not last:
        return ""
    if t.what == "loudness":
        how = f"{abs(t.decibels)} decibels {'louder' if t.way == 1 else 'quieter'}"
    elif t.what == "place":
        how = f"{t.way} by {round(SHARE[t.much] * 100)} percent of its own size"
    else:
        how = f"{t.what} to {round(t.times * 100)} percent of what it is now"
    return (f"\nHe speaks of the last thing you did, and of nothing else: {last}. It is too {t.word} for him: {how}. Look up its value now, change only that thing and only that value, in one step that can be undone, "
            "and end with one short sentence that says the new value. Do not ask. If that thing is not there any more, say so.")


def step(before, text, window):
    """The one step for it, where Godot or Blender has it, or nothing. before: see made.over()."""
    t = said(text)
    if not t or not before or window is None:
        return None
    app = str(getattr(window, "app", "") or "").casefold()
    if app.startswith(("godot", "blender", "explorer")) and before.do == "engine" and before.node:          # he may still have the program in front that it came from
        if t.what == "size":
            return dict(do="engine", act="size", of=before.node, times=t.times, stands=True)
        if t.what == "loudness" and before.kind.startswith("AudioStreamPlayer"):
            return dict(do="engine", act="set", on=before.node, of="volume_db", plus=t.decibels)
        if t.what == "speed" and before.kind == "AnimatedSprite2D":
            return dict(do="engine", act="set", on=before.node, of="speed_scale", times=t.times)
        if t.what == "light" and "Light" in before.kind:
            return dict(do="engine", act="set", on=before.node, of="energy" if before.kind.endswith("2D") else "light_energy", times=t.times)
    if app.startswith("blender") and before.do == "blender" and t.what == "size" and re.match(r"(?i)(?:scale|make|move|rotate|turn|put|bevel|mirror|add|build|select|rename|apply)\b", before.words):
        return dict(do="blender", words=f"scale this by {t.times:g}")
    return None


# ---- wishes about the answer ----------------------------------------------------------------
NAMELESS = re.compile(r"(?i)\b(?:do not|don['\u2019]?t|no need to|never|without)\s+(?:(?:even|have to|need to)\s+)?(?:name|nam(?:e|ing)|mention(?:ing)?|say(?:ing)?|read(?:ing)?(?: out| me)?|tell(?:ing)? me|give me|giving me)\s+(?:me\s+)?(?:the |any |all the |those |that )?(?:file ?names?|files?|names? of (?:the |any )?files?)\b|\bno file ?names?\b")
SHORT = re.compile(r"(?i)\bkeep (?:it|your answer|the answer|your reply|the reply|that) (?:short|brief)\b(?! (?:sleeve|and sweet for|for (?:him|her|them)))|\bjust (?:say|tell me) (?:done|when (?:it is|it's|you're|you are) done)\b|\bshort answer\b")
WRITES = re.compile(r"(?i)\b(?:write|draft|reply|respond|answer (?:him|her|them)|text|mail|email|message|post|summar\w+|describe|comment|letter|essay|speech|caption|title|description)\b")
FILE = re.compile(r"(?i)(?P<lead>\b(?:as|called|named|to|into|in|from|of|file|copy of)\s+)?(?P<quote>[\"'\u201c`]?)(?:[\w.-]+[\\/])*[\w-]+(?:\.[\w-]+)*\.(?:png|jpe?g|webp|gif|wav|ogg|mp3|flac|glb|gltf|fbx|obj|blend1?|tscn|tres|gd|cs|py|js|ts|json|txt|md|docx?|xlsx?|pptx?|pdf|csv|svg|psd|xcf|kra|aup3|mp4|mkv|mov|zip|rbxlx?|rbxmx?|lua[u]?)\b[\"'\u201d`]?")


def answered(goal, say):
    """What is said at the end, the way he wants to hear it: without the names of files, or in one sentence. A question of ours keeps its words."""
    goal, say = str(goal or ""), str(say or "")
    if NAMELESS.search(goal):
        say = re.sub(r"\bthe the\b", "the", re.sub(r"(?i)\b(the|a|your|an|my|this|that) +it\b", r"\1 file", FILE.sub(lambda m: {"as": "", "called": "", "named": "", "file": "file"}.get((m["lead"] or "").strip().casefold(), (m["lead"] or "") + "it"), say)))
        say = re.sub(r" +([,.;!?])", r"\1", re.sub(r"  +", " ", say)).strip()
        say = say[:1].upper() + say[1:]
    if SHORT.search(goal) and not WRITES.search(goal):
        first, *rest = re.split(r"(?<=[^\d][.!])\s+(?=[A-Z\"'])", say)
        say = " ".join([first, *(x for x in rest if re.search(r"(?i)n['\u2019]t\b|\b(?:not|no|never|only|but|cannot|still|except|failed)\b", x))])          # what went wrong is never left out
    return say
