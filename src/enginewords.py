"""What somebody says over a game engine's editor, as steps for engine.py. Only words here: no window, no files, and nothing is looked up.

steps("Set the spawn timer to two and a half seconds and make it autostart.") gives
[{"act": "set", "of": "the spawn timer", "to": "2.5 seconds"}, {"act": "set", "of": "it autostart", "to": True}]. engine.py finds out which node and which value that is.
None means that one part of it was not understood, and then the planner gets the whole sentence. Half of a request is never done.
"""
import math
import re

import reflex
import words

SMALL = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
NUM = rf"(?:minus |negative )?(?:\d+|{'|'.join([*SMALL, *TENS])}|a hundred)(?: (?:\d+|{'|'.join([*SMALL, *TENS])}|hundred|and|a|half|point))*"
PART = r"(?:a |an |the )?"
THIS = r"(?:(?:this|that) (?:one|guy|thing|node|object|dude|fella|sucker)|both(?: of (?:these|those|them))?|all (?:of )?(?:these|those|them)|these two|(?:these|those) (?:guys|things|nodes|ones|two)|it|this|that|these|those|him|her|them|the selected (?:one|node|object|thing)|the selection)"
GAME = r"(?:it|(?:the |my |this )?(?:whole )?(?:game|project))"
AGAIN = r"(?: (?:again|now|up|real quick|quickly|once more|please|for me|for now|in godot|in the editor))*"
SHAPES = dict(rectangle="rectangle", box="rectangle", square="rectangle", cube="rectangle", rect="rectangle", circle="circle", sphere="circle", ball="circle", round="circle", capsule="capsule", pill="capsule", cylinder="cylinder")
SHAPE = "|".join(SHAPES)
# He takes back what he just said, and says it another way
FIX = re.compile(r"^(?:(?:no|nah|nope|wait|sorry|oops|hold on|actually|scratch that|never ?mind|i mean|i meant|make that|or rather|rather|uh|um|er|hmm)\b ?)+")
RESTART = re.compile(r" (?=(?:no wait|no actually|no sorry|wait no|wait actually|scratch that|i mean|or rather|actually no)\b)")
NUDGE = dict(up=(0, -1), down=(0, 1), left=(-1, 0), right=(1, 0), higher=(0, -1), lower=(0, 1), forward=(0, 0), back=(0, 0))
SORT = r"(?:scene|script|code|sound|sfx|song|music|track|picture|image|texture|sprite|art|shader|font|model|mesh|material|file|resource|asset)"
KEYS = dict(space="Space", spacebar="Space", shift="Shift", control="Ctrl", ctrl="Ctrl", alt="Alt", enter="Enter", tab="Tab", escape="Escape", esc="Escape", up="Up", down="Down", left="Left", right="Right", backspace="Backspace", delete="Delete")
MOUSE = {"left click": 1, "left mouse": 1, "left mouse button": 1, "mouse click": 1, "click": 1, "right click": 2, "right mouse": 2, "right mouse button": 2, "middle click": 3, "middle mouse button": 3, "middle mouse": 3, "scroll up": 4, "scroll wheel up": 4, "scroll down": 5, "scroll wheel down": 5}
PAD = {"a": 0, "b": 1, "x": 2, "y": 3, "cross": 0, "circle": 1, "square": 2, "triangle": 3, "start": 6, "left bumper": 9, "right bumper": 10, "left shoulder": 9, "right shoulder": 10, "l1": 9, "r1": 10}
COLORS = dict(red=(1, .2, .2), green=(.2, .9, .3), blue=(.25, .45, 1), yellow=(1, .9, .2), orange=(1, .6, .15), purple=(.65, .3, .9), violet=(.65, .3, .9), pink=(1, .5, .75), white=(1, 1, 1), black=(0, 0, 0), gray=(.5, .5, .5), grey=(.5, .5, .5), brown=(.55, .35, .2), cyan=(.2, .9, .95), teal=(.1, .6, .6), gold=(1, .8, .2), normal=(1, 1, 1))


def clear(text):
    """His words in small letters, without what only sounds, and with every sign that belongs to a number kept as a word: 1.5 is "1 point 5", -20 is "minus 20"."""
    t = re.sub(r"(?<![\w.])-(?=\.?\d)", " minus ", text)
    t = re.sub(r"(?<=\d)\.(?=\d)", " point ", re.sub(r"(?<!\d)\.(?=\d)", " 0 point ", t)).replace("%", " percent ")
    return reflex.plain(t)


def number(text):
    """"minus two and a half" is -2.5, "a hundred and twenty" is 120. None when it is no number, or something stands beside it."""
    t = text.strip().split()
    sign = 1
    if t and t[0] in ("minus", "negative"):
        sign, t = -1, t[1:]
    if not t:
        return None
    if "point" in t:
        i = t.index("point")
        whole = number(" ".join(t[:i])) if i else 0
        digits = []
        i += 1
        while i < len(t):
            x = t[i]
            i += 1
            if x in TENS:
                n = TENS[x]
                if i < len(t) and SMALL.get(t[i], 10) < 10:
                    n += SMALL[t[i]]
                    i += 1
                digits.append(str(n))
            else:
                digits.append(str(SMALL.get(x, x)))
        rest = "".join(digits)
        return sign * float(f"{int(whole)}.{rest}") if whole is not None and rest.isascii() and rest.isdigit() else None
    if t in (["half"], ["a", "half"], ["half", "a"]):
        return sign * .5
    if t[-3:] in (["and", "a", "half"], ["and", "one", "half"]) and len(t) > 3:
        whole = number(" ".join(t[:-3]))
        return None if whole is None else sign * (whole + .5)
    total, now, seen = 0, 0, False
    for i, x in enumerate(t):
        if x == "and" and seen and i < len(t) - 1:
            continue
        if x == "a" and i + 1 < len(t) and t[i + 1] in ("hundred", "thousand"):
            now = 1
        elif re.fullmatch(r"\d+", x) and not seen:
            now = int(x)
        elif x in SMALL and now % 10 == 0:
            now += SMALL[x]
        elif x in TENS and now % 100 == 0:
            now += TENS[x]
        elif x in TENS and 0 < now < 10 and i == 1:     # "three fifty"
            now = now * 100 + TENS[x]
        elif x == "hundred":
            now = (now or 1) * 100
        elif x == "thousand":
            total, now = (total + (now or 1)) * 1000, 0
        else:
            return None
        seen = True
    return sign * (total + now) if seen else None


def key(text):
    """"left shift", "the w key", "right click", "a on the controller": as the engine takes it. None when it is no key."""
    t = re.sub(r"^(?:the |my )?(?:(?:key|button|letter) )?|(?: (?:key|button|bar))+$", "", text.strip()).strip()
    if m := re.fullmatch(r"(.+?)(?: button)? (?:on|of) (?:the |a |my )?(?:controller|gamepad|pad|xbox controller|joystick)", text.strip()):
        n = PAD.get(re.sub(r"^the ", "", m[1]))
        return None if n is None else dict(pad=n)
    if (t in MOUSE or text.strip() in MOUSE):
        return dict(mouse=MOUSE.get(t) or MOUSE[text.strip()])
    held = {}
    while m := re.match(r"(shift|control|ctrl|alt) (?:plus |and )?(?=.)", t):
        held["ctrl" if m[1] == "control" else m[1]] = True
        t = t[m.end():]
    t = re.sub(r"^(?:left|right) (?=shift|control|ctrl|alt|enter)", "", t)
    name = KEYS.get(t.replace(" ", "")) or (t.upper() if re.fullmatch(r"[a-z]|\d|f\d{1,2}", t) else str(SMALL[t]) if SMALL.get(t, 10) < 10 else None) or {"up arrow": "Up", "down arrow": "Down", "left arrow": "Left", "right arrow": "Right"}.get(t)
    return dict(key=name, **held) if name else None


def keys(text):
    """One or several: "w and up arrow"."""
    if one := key(text):
        return [one]
    some = [key(x) for x in re.split(r" (?:and|or|also) ", text)]
    return some if len(some) > 1 and all(some) else None


def value(text):
    """What something is to be set to: a number, on or off, a colour, or his words."""
    t = re.sub(r"^(?:like|about|around|just|exactly) ", "", text.strip())
    bare = re.sub(r" (?:pixels?|px|seconds?|secs?|degrees|percent|units?|meters?|points?|times)$", "", t)
    if t.endswith(" milliseconds") and (n := number(t[:-13])) is not None:
        return n / 1000
    if (n := number(bare)) is not None:
        return n / 100 if t.endswith(" percent") else n
    pair = re.split(r" (?:by|comma|and|x) | (?=minus\b)", bare)
    if 1 < len(pair) < 4 and all((n := number(x)) is not None for x in pair):
        return [number(x) for x in pair]
    two = bare.split()
    if 1 < len(two) < 4 and all(re.fullmatch(r"\d+", x) for x in two):
        return [float(x) for x in two]
    if t in ("on", "true", "yes", "enabled"):
        return True
    if t in ("off", "false", "no", "disabled"):
        return False
    if t in COLORS:
        return dict(color=t)
    return t


def how_far(text):
    """"a bit", "50 pixels", "a lot": pixels, or None for a bit. False when it is no distance."""
    t = re.sub(r" (?:more|again|further|or so)$", "", re.sub(r"^(?:(?:by|like|about|around|maybe|just) )+", "", text.strip()))
    if t in ("", "a bit", "a little", "a little bit", "a tad", "a touch", "slightly", "some", "more", "a smidge"):
        return None
    if t in ("a lot", "way", "a bunch", "a good bit"):
        return 96
    n = number(re.sub(r" (?:pixels?|px|units?|meters?)$", "", t))
    return False if n is None else n


ONE = re.compile
RUN = ONE(rf"(?:run|play|start|launch|boot|fire up|test|try|hit play|press play)(?: {GAME})?{AGAIN}|(?:start|boot|fire) {GAME} up{AGAIN}|(?:let's|let me) (?:run|play|test|try) {GAME}{AGAIN}|(?:let's |let me |i want to )?see (?:{GAME}|this thing) (?:run|go|play|work){AGAIN}|(?:run|play|start|test) that shit{AGAIN}")
RERUN = ONE(rf"(?:run|play|start|launch|test|try) {GAME}? ?(?:again|once more|one more time|over)|(?:restart|rerun|relaunch|reload)(?: {GAME})?|run again")
SCENE = ONE(r"(?:just |only )?(?:run|play|test|try|start|launch) (?:just |only )?(?:this|the current|the open|that|my current) (?:scene|level|one here)(?: only| alone| by itself)?")
SCENE_NAMED = ONE(rf"(?:run|play|test|launch) {PART}(?P<name>.+?) (?:scene|level)(?: (?:by itself|alone|on its own|only))?")
STOP = ONE(rf"(?:stop|kill|end|quit|close|shut down|exit|halt) (?:{GAME}|the running game|the run|playing|running)(?: down)?{AGAIN}|stop it|kill it|shut it down")
ERROR = ONE(r"(?:so )?(?:why|how come|how) (?:did|does|is|has) (?:it|this|that|the game|my game|the thing)(?: just| keep)? (?:crash(?:ed|ing)?|stop(?:ped)?|break(?:ing)?|broke|freez\w*|die|died|fail(?:ed|ing)?|error(?:ing)?)(?: out| on me| again)?|"
            r"(?:what(?:'s| is| was)|what the (?:hell|fuck|heck)(?:'s| is)) (?:the|this|that|my)(?: last)? (?:error|crash|bug|red (?:text|thing|line|stuff))(?: (?:mean|about|here|say|now|saying))*|what does (?:the|this|that) error (?:mean|say)|"
            r"(?:read|tell|show|give) (?:me )?(?:the|this|that|my)(?: last)? (?:error|errors|crash)(?: message)?|(?:any|are there(?: any)?|do i have(?: any)?|did i get(?: any)?) errors(?: now| left| there)?|what (?:went wrong|broke|happened|crashed)|explain (?:the|this|that) error|what(?:'s| is) wrong(?: with it| here)?|check (?:for|the) errors")
THERE = ONE(r"(?:(?:take|bring|get) me|go|jump|open|show me|show|put me)(?: (?:to|on|at|up))? (?:the |that |this )?(?:(?:broken |bad |failing |wrong )?(?:line|place|spot|code)|error|crash)(?: (?:that|where) (?:(?:it |the game )?(?:crash|broke|fail|stop|died|is|happen)\w*(?: it| at| on| in| broken)?|(?:the |that )?(?:error|crash|bug) (?:is|was|happened)(?: in| on)?)| with the error| in (?:the )?(?:code|script|editor))?|"
            r"(?:which|what) line (?:is it|was it|is that|did it crash on|is it on|is the error on)|(?:show me |take me to )?where (?:did it (?:crash|break|fail|die)|it (?:crashed|broke|failed|died|stopped))|open it at the line")
LINE = ONE(rf"(?:go|take me|jump|open|bring me|get me)(?: to)? (?:line|row) (?P<line>[\w ]+?)(?: (?:in|of|on|in the) {PART}(?P<name>.+?))?|open {PART}(?P<name2>.+?) (?:at|on) line (?P<line2>[\w ]+)")
OPEN = ONE(r"(?:open|show me|show|pull up|bring up|go to|take me to|switch to|get me|jump to|edit|let me see)(?: up)?(?: to)? (?:the |my |that |this |up )*(?P<name>.+?)")
WHERE = ONE(r"where(?:'s| is| are| did i put| the hell is| the fuck is|'s the hell)(?: my| the| that| this| those)* (?P<name>.+?)(?: at| again| now| saved| in (?:the|my) (?:project|files))*|(?:find|locate|look for|search for)(?: me)?(?: my| the| that| this)* (?P<name2>.+?)(?: (?:in|for me)(?: (?:the|my) (?:project|files))?)?|which folder(?:'s| is)(?: the| my| that)* (?P<name3>.+?) in")
USES = ONE(rf"(?:which|what) (?:scenes?|scripts?|files?|stuff|things?|else)(?: all)? (?:use|uses|using|is using|are using|need|needs|has|have|load|loads|reference|references) {PART}(?:my )?(?P<name>.+?)|where(?:'s| is| are| do i use| all do i use)(?: the| my| that)* (?P<name2>.+?)(?: (?:being )?used|(?<=\w))?|(?:who|what) uses {PART}(?:my )?(?P<name3>.+?)")
WHAT_USES = ONE(r"where do i use (?:the |my |that )?(?P<name>.+)|where(?:'s| is| are) (?:the |my |that )?(?P<name2>.+?) (?:being )?used")
ADD = ONE(rf"(?:add|put|make|create|stick|drop|throw|give|insert|pop|spawn|get|slap|i need|i want|we need)(?: me)?(?: (?P<to0>{THIS}))?(?: in| on)? (?:(?P<n>a|an|another|one more|some|\w+ more|\w+)(?: new| more)? )(?P<kind>.+?)(?: (?:in|into) (?:there|here|the scene|this scene))?(?: (?P<rel>to|on|onto|under|below|inside|into|in|for|as a child of) (?P<to>.+?))?")
CALLED = r"(?:,? (?:and )?(?:call|name|label) (?:it|that|this|them|him|her)|,? (?:called|named)) (?P<name>.+)"
RENAME = ONE(rf"(?:rename|call|name) (?P<what>{THIS}|.+?)(?: node)?(?: (?:to|as|into))? (?P<to>.+)")
RENAME_TO = ONE(r"(?:rename|change|set) (?P<what>.+?)(?:'s name)? to (?P<to>.+)")
COPIES = ONE(r"(?:make|give me|create) (?P<n>a|another|\w+) (?:more )?(?:cop(?:y|ies)|duplicates?|clones?) of (?P<what>.+)")
GIVE = ONE(rf"give (?P<on>{THIS}|the \w+|my \w+) (?P<n>{NUM}) (?P<of>(?!more\b|of\b|cop)[a-z]+(?: [a-z]+)?)")
KEY_THE = ONE(r"make (?P<keys>.+?) the (?P<name>[a-z]+(?: [a-z]+)?) (?:key|button)|(?:use|have) (?P<keys2>.+?) (?:for|as) (?P<name2>[a-z]+(?: [a-z]+)?)")
VALUE = ONE(r"(?:what(?:'s| is)|how (?:much|many) is|tell me)(?: the| my| its| his| her)* (?P<of>.+)")
COPY = ONE(rf"(?:dupe|duplicate|copy|clone|double)(?: up)? (?P<what>{THIS}|.+?)(?: (?P<n>once|twice|\w+ times))?")
REMOVE = ONE(r"(?:delete|remove|get rid of|trash|kill|nuke|ditch|lose|drop|take out|yeet) (?!(?:a|an|another|one more|some)\b)(?P<what>.+?)(?: (?:from|out of) (?:the |this )?(?:scene|tree|level))?")
PICK = ONE(r"(?:select|pick|click(?: on)?|highlight|choose) (?P<what>.+?)(?: node)?(?: in the (?:scene|tree|scene tree|scene dock))?")
SCRIPT = ONE(rf"(?:attach|put|stick|add|hook up|hook|drop|throw|slap|connect|use) {PART}(?P<name>.+?) (?:script|code)(?: (?:to|on|onto|for|up to|in) (?P<to>.+))?")
SCRIPT_NEW = ONE(rf"(?:make|create|add|write|give|attach|put|start)(?: (?P<to0>{THIS}))?(?: me)? (?:a |an )?(?:new |fresh |empty |blank )*script(?: (?:to|on|onto|for) (?P<to>.+?))?(?:{CALLED})?")
MOVE = ONE(r"(?:move|nudge|push|shift|bump|scoot|slide|put|bring)(?: (?P<what>.+?))? (?P<far1>(?:a (?:bit|little|tad|lot|touch|little bit)|slightly|\w+(?: \w+)? (?:pixels?|px|units?|meters?)) )?(?:to the |over to the )?(?P<way>up|down|left|right|higher|lower)(?: (?:by )?(?P<far>.+))?")
SIZE = ONE(r"(?:make|scale|get|blow)(?: (?P<what>.+?))? (?P<how>twice as (?:big|large)|double(?: the)? size|two times (?:as big|bigger|the size)|three times (?:as big|bigger|the size)|half (?:as big|the size|its size|size)|(?:a (?:bit|little|tad|little bit|touch|lot) |much |way |slightly )?(?:bigger|larger|smaller))|(?:double|halve) (?:the )?size(?: of (?P<what2>.+))?|scale (?P<what3>.+?) (?:up|down)?(?: ?(?:by|to) )(?P<by>.+)")
MOVE_TO = ONE(rf"(?:move|put|place|set)(?: (?P<what>.+?))? (?:to|at) (?:x )?(?P<x>{NUM})(?:(?: comma| by| and)? (?:y )?)(?P<y>{NUM})")
NEEDS = ONE(rf"(?P<what>{THIS}|he|she|the \w+|my \w+) needs (?P<n>(?:a|an|some|another|\d+|{'|'.join(SMALL)}) .+)")
ON_LAYER = ONE(rf"(?:put|set|move)(?: (?P<what>.+?))? (?:on|to|onto|in)(?: the)?(?: collision)? (?:layer (?P<n>\w+)|(?P<name>\w+(?: \w+)?) layer)|(?:make|set) (?P<what2>{THIS}|the \w+)(?:'s)? (?:collision )?layer (?:to )?(?P<n2>\w+)")
FELL = ONE(r"(?P<a>it|he|she|this|they|(?:the |my )?\w+) (?:just |always |still |keeps? |is |are |also )*(?:fall|walk|go|pass|run|clip|phase|fly|mov)(?:s|es|ing|e)?(?: right| straight| just)? through (?P<b>.+?)(?: (?:and i don't know why|why(?: is that)?|how come|what's wrong))")
UNBIND = ONE(r"(?:take|remove|unbind|get)(?: rid of)? (?:the )?(?P<keys>.+?) (?:off|from|off of|out of) (?P<name>.+?)(?: and (?:use|put|make it|bind it to|put it on) (?P<new>.+?)(?: (?:instead|on it))?)?")
SELECTED = ONE(r"(?:what|which (?:one|node))(?:'s| is| do i have| did i)(?: currently| now)? select(?:ed)?(?: right now| now| here)?|what am i on(?: right now)?")
HIDE = ONE(r"(?P<how>hide|show|unhide|make) (?P<what>.+?)(?: (?P<see>visible|invisible))?(?: again| for now| for a sec\w*| for the moment| back)*")
COLOR = ONE(rf"(?:make|turn|paint|color|colour|tint|set)(?: the color of)? (?P<what>.+?)(?: color)?(?: to)? (?P<color>{'|'.join(COLORS)})(?: color| again)?")
DOUBLE = ONE(r"(?P<how>double|halve|triple) (?P<of>.+)|(?:make|crank|turn|bump|set) (?P<of2>.+?) (?P<how2>twice as (?:high|fast|strong|long|much)|half as (?:high|fast|strong|long|much))")
BY = ONE(r"(?P<how>raise|increase|bump|lower|decrease|reduce|drop|turn up|turn down|crank up|crank) (?P<of>.+?)(?: (?:up|down))? by (?P<by>.+)|(?P<how2>raise|increase|bump|lower|decrease|reduce|turn up|turn down|crank up) (?P<of2>.+?)(?: (?:up|down))?(?: (?:a (?:bit|little|tad)|slightly|some))?")
SET = ONE(r"(?:(?:set|change|put|make|turn|bump|crank|drop|raise|lower|switch|bring|get|update)(?: up| down)?) (?P<of>.+?)(?: (?:up|down|back))? to (?:be )?(?P<to>.+)")
SWITCH = ONE(r"(?:turn|switch) (?:(?P<on>on|off) (?P<of>.+)|(?P<of2>.+?) (?P<on2>on|off))|(?P<how>enable|disable|tick|check|untick|uncheck) (?P<of3>.+)")
SET_BARE = ONE(rf"(?:make|set) (?P<of>.+?) (?P<to>(?:minus |negative )?(?:\d+|{'|'.join([*SMALL, *TENS])}|a hundred|half)\b.*)")
MAKE_IT = ONE(rf"make (?P<what>{THIS}) (?P<of>[a-z ]+)")
GET = ONE(r"what(?:'s| is)(?: the| my| its| his)* (?P<of>.+?)(?: (?:set (?:to|at)|at|right now|now))+|how (?P<how>fast|big|high) is (?P<what>.+)")
BIND = ONE(rf"(?:add|make|create|set up|give me|i need|new)(?: me)? {PART}(?:new )?(?P<name>.+?) (?:button|key|action|input|control|input action|keybind|binding)(?: (?:and )?(?:(?:put|bind|map|set|have) (?:it|that) )?(?:on|to|with|at|as) (?P<keys>.+))?")
BIND_TO = ONE(r"(?:bind|map|put|assign|set|hook) (?P<name>.+?)(?: (?P<also>also|too|as well))? (?:to|on) (?P<keys>.+?)(?: (?P<also2>too|also|as well|instead))?|(?:let me|i want to|make me|let the player|let him) (?P<name2>.+?) (?:with|using|on) (?P<keys2>.+?)(?: (?P<also3>too|also|as well|instead))?|(?:also|and) (?:bind|map|put) (?P<name3>.+?) (?:to|on) (?P<keys3>.+?)|make (?P<keys4>.+?) (?P<name4>\w+)(?: (?P<also4>too|also|as well))")
WHICH_KEY = ONE(r"(?:what|which)(?:'s| is)?(?: the)? (?:key|button|input)(?:'s| is| does| do i press| do you press| do i use| makes (?:me|him|her|you))?(?: the| for| to| i press)* (?P<name>.+?)(?: (?:on|bound to|mapped to|use|again|key|button))*|what(?:'s| is) (?P<name2>.+?) (?:bound|mapped) to|how do (?:i|you) (?P<name3>.+)|(?:what are|show me|list|read me)(?: all)?(?: of)?(?: the| my)? (?P<all>controls|inputs|keybinds|key bindings|input map|actions)")
NAMES = r"it|this|that|he|she|they|him|the .+?|my .+?|[a-z0-9 ]+?"
LAYERS = ONE(rf"(?:what|which) (?:collision )?layers? (?:is|are|does|do) (?P<what>{NAMES})(?: (?:on|in|use|have))?|(?:what|who|which things?) (?:does|do|can|will|is|are) (?P<what2>{NAMES}) (?:collide|hit|touch|collides|colliding|bump into|see|detect)(?: with| into)?|(?:explain|tell me about|show me) (?:the )?(?:collision )?layers?(?: (?:of|for|on) (?P<of>.+))?|what(?:'s| is) (?:the |its )?(?:collision )?(?:layer|mask)(?: (?:of|for|on) (?P<of2>.+))?|(?:explain|tell me about) (?:the |this |that )?collisions?(?: (?:setup|settings|of (?P<of3>.+)))?")
THROUGH = ONE(r"(?:why|how come)(?: the (?:hell|fuck|heck))? (?:does|do|is|are|can|can't|doesn't|don't|won't|isn't|did|didn't) (?P<a>he|she|it|this|that|they|the .+?|my .+?|[a-z0-9]+?) (?:just |still |keep |not )*(?:fall(?:ing)?|walk(?:ing)?|go(?:ing)?|pass(?:ing)?|run(?:ning)?|move|fly|clip(?:ping)?|phase)(?: right| straight| just)? through (?P<b>.+)|"
              r"(?:why|how come)(?: the (?:hell|fuck|heck))? (?:doesn't|don't|won't|can't|isn't|aren't|does|is|do|are|didn't) (?P<a2>he|she|it|this|that|they|the .+?|my .+?|[a-z0-9]+?) (?:not )?(?:collid(?:e|ing)|hit(?:ting)?|touch(?:ing)?|detect(?:ing)?|bump(?:ing)? into|pick(?:ing)? up|see(?:ing)?)(?: with| into)? (?P<b2>.+)")
HIT = ONE(rf"(?:make|let|have) (?P<a>{THIS}|the .+?|my .+?|[a-z0-9]+?) (?P<no>not |stop |ignore )?(?:collide|colliding|hit|hitting|touch|bump into|detect|see)? ?(?:with )?(?P<b>.+?)(?: (?:too|also|as well|again|anymore))?")
IMPORT = ONE(r"(?:import|bring in|pull in|add|copy in|drop in|copy)(?: me)? (?:(?:all )?(?:of )?(?:the |my |that |this )?(?P<what>.+?) )?(?P<sort>folder|pack|kit|zip|files?|assets?|stuff|download|pictures|sounds|images|sprites)(?: (?:i (?:just )?(?:downloaded|got|grabbed))| that i (?:just )?downloaded)?(?: (?:from|in|on|off) (?:my |the )?(?P<place>downloads?|desktop|documents|pictures|music)(?: folder)?)?(?: (?:in(?:to)?|to) (?:(?:the |my |this )?(?:project|game|godot)|here|it))?")
EXPORT = ONE(rf"(?:export|build|package|compile)(?: (?:{GAME}|this|a build|the build|an? exe))?(?: (?:for|to|as) (?P<to>[\w ]+?))?{AGAIN}|(?:make|give|get)(?: me)? (?:a |an )?(?:(?P<to2>windows|web|linux|browser|html) )?(?:build|exe|export|web version)(?: (?:for|to|of the game for) (?P<to3>[\w ]+))?")
SAVE = ONE(r"save(?: (?:it|this|that|everything|all|all of it|the (?:scene|project|game)|my (?:work|scene)))?")
APP = r"claude(?: code)?|codex|omp|oh my pi|hermes|cursor|gemini|my (?:coding )?agent|the agent|my ai|the ai|an? agent|your agent|it"
AGENT = ONE(rf"(?:give|hand|send|pass|show|forward) (?:this|that|the|it)?(?: (?:error|bug|crash|problem|mess|thing|issue))?(?: over| off)? to (?P<who>{APP})(?: (?:and|to|so) (?P<then>.+))?|(?:have|get|let|tell|ask) (?P<who2>{APP})(?: to)? (?P<then2>(?:fix|look at|deal with|sort out|repair|debug) (?:this|that|it|the)(?: (?:error|bug|crash|problem|mess|issue|thing))?.*)")
PUT_ON = ONE(r"(?:and )?(?:(?:put|bind|map|set|have) (?:it|that|them) )?(?:on|to) (?P<keys>.+)")
NOT_NODES = re.compile(r"^(?:.*\b(?:comment|note|folder|timer for|reminder|event|contact|song|list|post|email|message|tab|window|bookmark|line|function|variable|signal|breakpoint)\b.*|.{45,})$")
WHO = re.compile(r"^(?:the |my |a |an )")


def _add(m, t):
    d = dict(act="add", kind=m["kind"])
    n = m["n"]
    many = n.split()[0] if n else ""
    count = {"a": 1, "an": 1, "another": 1, "one": 1, "some": 0}.get(many, SMALL.get(many, TENS.get(many, int(many) if many.isdigit() else None)))
    if not count or count > 50:
        return None
    if count > 1:
        d["count"] = count
    if "more" in t.split() or n == "another":
        d["more"] = True
    kind = d["kind"]
    if x := re.fullmatch(rf"(?P<kind>.+?){CALLED}", kind):
        d["kind"], d["name"] = x["kind"], x["name"]
    if m["to"]:
        to = m["to"]
        if x := re.fullmatch(rf"(?P<to>.+?){CALLED}", to):
            to, d["name"] = x["to"], x["name"]
        d["to"] = to
        if x := re.fullmatch(rf"(?P<to>.+?) (?:with |as )?(?:a |an )?(?P<shape>{SHAPE})(?: shape)?", to):
            d["to"], d["shape"] = x["to"], SHAPES[x["shape"]]
    elif m["to0"]:
        d["to"] = m["to0"]
    kind = re.sub(r"^new |(?: node| nodes)?(?: in| on)?$", "", d["kind"])
    if x := re.fullmatch(rf"(?P<shape>{SHAPE}) (?P<kind>(?:collision ?(?:shape)?|collider|hit ?box))", kind):
        kind, d["shape"] = x["kind"], SHAPES[x["shape"]]
    d["kind"] = kind
    return None if NOT_NODES.match(kind) or " and " in kind else d


def _by(how, text=""):
    """A factor or an amount for "a bit bigger", "by 50", "by 20 percent"."""
    down = bool(re.search(r"lower|decrease|reduce|drop|down|smaller|halve|half", how))
    if not text:
        return dict(times=.8 if down else 1.25)
    n = number(re.sub(r" (?:percent|pixels?|px|points?|seconds?|degrees)$", "", text))
    if n is None:
        return None
    if text.endswith(" percent"):
        return dict(times=1 - n / 100 if down else 1 + n / 100)
    return dict(by=-n if down else n)


def one(t, first=True):
    """One order in plain words as a step, or None."""
    if not t or len(t) > 160:
        return None
    full = lambda p: p.fullmatch(t)
    if full(RERUN):
        return dict(act="run", again=True)
    if full(RUN):
        return dict(act="run")
    if full(SCENE):
        return dict(act="run", current=True)
    if (m := full(SCENE_NAMED)) and not re.search(r"\b(?:song|video|movie)\b", t):
        return dict(act="run", scene=m["name"])
    if full(STOP):
        return dict(act="stop")
    if full(THERE):
        return dict(act="error", go=True)
    if full(ERROR):
        return dict(act="error")
    if m := full(AGENT):
        who = (m["who"] or m["who2"]).strip()
        return dict(act="agent", who="" if who == "it" else who, then=(m["then"] or m["then2"] or "fix it").strip()) if who != "it" else None
    if full(SAVE):
        return dict(act="save")
    if m := full(LINE):
        n = number(m["line"] or m["line2"])
        name = m["name"] or m["name2"] or ""
        return dict(act="open", name="" if re.fullmatch(THIS, name) else name, line=int(n)) if n and n > 0 else None
    if (m := full(EXPORT)):
        to = m["to"] or m["to2"] or m["to3"] or "windows"
        to = {"pc": "windows", "browser": "web", "the web": "web", "html": "web", "html5": "web", "itch": "web", "an exe": "windows", "exe": "windows", "steam": "windows", "macos": "mac", "a mac": "mac"}.get(to, to)
        return dict(act="export", to=to) if to in ("windows", "web", "linux", "mac", "android", "ios") else None
    if (m := full(IMPORT)) and (m["place"] or m["sort"] in ("folder", "zip", "pack", "kit") or t.startswith("import")):
        what = " ".join(x for x in (m["what"], m["sort"] if m["sort"] in ("pack", "kit") else "") if x and x not in ("this", "that", "the", "my"))
        return dict(act="import", name=what, sort=m["sort"], place=(m["place"] or "").rstrip("s") + "s" * ((m["place"] or "").startswith(("download", "document", "picture"))))
    if m := re.fullmatch(r"(?:read(?: me)?|what's in|what is in) (?:the |my )?(.+? (?:script|scene))(?: file)?", t):
        return dict(act="read", name=m[1])
    if m := full(WHAT_USES):
        return dict(act="uses", name=m["name"] or m["name2"])
    if (m := full(USES)) and not t.startswith("where"):
        return dict(act="uses", name=m["name"] or m["name3"])
    if full(SELECTED):
        return dict(act="selected")
    if (m := full(UNBIND)) and keys(m["keys"]) and (not m["new"] or keys(m["new"])):
        return dict(act="key", name=m["name"], off=keys(m["keys"]), **({"keys": keys(m["new"])} if m["new"] else {}))
    if m := full(ON_LAYER):
        name = "layer " + (m["n"] or m["n2"]) if m["n"] or m["n2"] else m["name"]
        return dict(act="layers", of=m["what"] or m["what2"] or "it", on=name)
    if (m := full(NEEDS)) and (d := one("add " + m["n"] + " to " + m["what"])) and d["act"] == "add":
        return d
    if m := full(THROUGH):
        return dict(act="layers", of=m["a"] or m["a2"], why=m["b"] or m["b2"])
    if m := full(LAYERS):
        return dict(act="layers", of=m["what"] or m["what2"] or m["of"] or m["of2"] or m["of3"] or "it")
    if m := full(WHICH_KEY):
        return dict(act="key", name="" if m["all"] else m["name"] or m["name2"] or m["name3"])
    if (m := full(KEY_THE)) and keys(m["keys"] or m["keys2"]):
        return dict(act="key", name=m["name"] or m["name2"], keys=keys(m["keys"] or m["keys2"]))
    if (m := full(BIND)) and len(m["name"].split()) < 4 and " the " not in m["name"]:
        if (m["keys"] and keys(m["keys"])) or re.search(r" (?:action|input|input action|keybind|binding|key)$", t):
            return dict(act="key", name=m["name"], keys=keys(m["keys"]) if m["keys"] else [], new=True)
        if not m["keys"]:
            return dict(act="add", kind=m["name"] + " button", maybe=m["name"]) if t.split()[-1] == "button" else None
    if m := full(BIND_TO):
        name, k = next((m["name" + x], m["keys" + x]) for x in ("", "2", "3", "4") if m["name" + x])
        if keys(k) and not re.fullmatch(THIS, name):
            return dict(act="key", name=name, keys=keys(k), **({"only": True} if t.endswith(" instead") else {}))
    if (m := full(SCRIPT_NEW)):
        return dict(act="script", new=True, name=m["name"] or "", to=m["to"] or m["to0"] or "it")
    if (m := full(SCRIPT)) and not re.fullmatch(r"(?:new|a|the|this)", m["name"]):
        return dict(act="script", name=m["name"], to=m["to"] or "it")
    if m := full(COLOR):
        return dict(act="set", of=m["what"], to=dict(color=m["color"]))
    if m := full(SIZE):
        what = m["what"] or m["what2"] or m["what3"] or "it"
        how = m["how"] or ("double" if t.startswith("double") else "half" if t.startswith("halve") else "")
        if m["by"]:
            n = number(re.sub(r" (?:percent|times)$", "", m["by"]))
            if n is None or n <= 0:
                return None
            percent = m["by"].endswith("percent")
            if " to " in t:
                return dict(act="size", of=what, to=n / 100 if percent else n)
            if percent:
                times = n / 100
                if " up " in t:
                    times = 1 + times
                elif " down " in t:
                    if n >= 100:
                        return None
                    times = 1 - times
            else:
                times = 1 / n if " down " in t else n
            return dict(act="size", of=what, times=times)
        times = 3 if how.startswith("three") else 2 if re.match(r"twice|double|two", how) else .5 if how.startswith("half") else (.8 if how.endswith("smaller") else 1.25) if not re.search(r"lot|much|way", how) else (.5 if how.endswith("smaller") else 2)
        return dict(act="size", of=what, times=times)
    if m := re.fullmatch(rf"(?:rotate|turn|spin)(?: (?P<what>.+?))? (?:by |to )?(?P<n>{NUM}) degrees(?: (?P<way>clockwise|counterclockwise|left|right|to the left|to the right))?", t):
        if (n := number(m["n"])) is not None:
            back = -1 if m["way"] in ("counterclockwise", "left", "to the left") else 1
            return dict(act="set", of="rotation", on=m["what"] or "it", **(dict(to=n) if " to " in t[:m.end("n")] else dict(plus=math.radians(n * back))))
    if m := full(MOVE_TO):
        if (x := number(m["x"])) is not None and (y := number(m["y"])) is not None:
            return dict(act="set", of="position", on=m["what"] or "it", to=[x, y])
    if (m := full(MOVE)) and not re.search(r"'s |\b(?:his|her|its|their|speed|health|damage|volume|velocity)\b", m["what"] or ""):
        far = how_far(m["far"] or m["far1"] or "")
        if far is not False and m["way"] in NUDGE:
            return dict(act="move", of=m["what"] or "it", way=m["way"], **({} if far is None else {"by": far}))
    if m := full(DOUBLE):
        how = m["how"] or m["how2"]
        return dict(act="set", of=m["of"] or m["of2"], times=dict(double=2, twice=2, triple=3, halve=.5, half=.5)[how.split()[0]])
    if (m := full(HIT)) and (m["no"] or re.search(r"\b(?:collide|hit|touch|bump into|detect|see)\b", t)):
        return dict(act="layers", of=m["a"], hits=m["b"], **({"off": True} if m["no"] else {}))
    if (m := full(HIDE)) and (m["how"] != "make" or m["see"]) and not (m["how"] == "show" and re.match(r"me\b|the \w+ (?:script|file|folder)", m["what"])):
        if m["how"] in ("hide", "make") or re.fullmatch(THIS, m["what"]) or m["how"] == "unhide" or t.endswith((" again", " back")):
            return dict(act="set", of=m["what"], property="visible", to=m["how"] in ("show", "unhide") if not m["see"] else m["see"] == "visible")
    if m := full(SWITCH):
        on = m["on"] or m["on2"] or ("off" if m["how"] in ("disable", "untick", "uncheck") else "on")
        return dict(act="set", of=m["of"] or m["of2"] or m["of3"], to=on == "on")
    if (m := full(BY)) and (m["by"] or m["of2"]):
        by = _by(m["how"] or m["how2"], m["by"] or "")
        if by:
            return dict(act="set", of=m["of"] or m["of2"], **by)
    if (m := full(RENAME_TO)) and t.startswith("rename"):
        return dict(act="rename", of=m["what"], to=m["to"])
    if (m := full(RENAME)) and re.match(rf"(?:rename|(?:call|name) {THIS}\b)", t) and not re.match(rf"(?:back|me|mom|dad|{THIS} (?:off|out|back|a day))\b", m["to"]):
        x = re.fullmatch(rf"(?:rename|call|name) (?P<what>{THIS}) (?:to |as )?(?P<to>.+)", t)
        return dict(act="rename", of=x["what"], to=x["to"]) if x else None
    if m := full(SET):
        return dict(act="set", of=m["of"], to=value(m["to"]))
    if m := full(SET_BARE):
        return dict(act="set", of=m["of"], to=value(m["to"]))
    if (m := full(COPIES)) and (n := 1 if m["n"] in ("a", "another") else number(m["n"])) and n <= 50:
        return dict(act="copy", of=m["what"], count=int(n))
    if m := full(GIVE):
        return dict(act="set", of=m["of"], on=m["on"], to=number(m["n"]))
    if m := full(COPY):
        times = {"once": 1, "twice": 2, None: 1}.get(m["n"]) or number((m["n"] or "").replace(" times", ""))
        return dict(act="copy", of=m["what"], count=int(times)) if times and times <= 50 else None
    if (m := full(REMOVE)) and not re.search(r"\b(?:text|line|word|sentence|file|tab|error|everything|all)\b", m["what"]):
        return dict(act="remove", of=m["what"])
    if m := full(PICK):
        return dict(act="select", of=m["what"])
    if (m := full(ADD)) and (d := _add(m, t)):
        return d
    if m := full(MAKE_IT):
        return dict(act="set", of=m["of"], on=m["what"], to=True)
    if m := full(GET):
        return dict(act="get", of=m["of"] or {"fast": "speed", "big": "scale", "high": "position"}[m["how"]], on=m["what"] or "")
    if (m := full(VALUE)) and len(m["of"].split()) < 6:
        return dict(act="get", of=m["of"], on="")
    if m := full(WHERE):
        return dict(act="find", name=m["name"] or m["name2"] or m["name3"])
    if m := full(OPEN):
        return dict(act="open", name=m["name"])
    return None


def onto(last, t):
    """More about the step before it: "put it on shift", "a rectangle", "call it big slime". True when it was."""
    if last is None:
        return False
    if last["act"] == "add" and "maybe" in last and (m := PUT_ON.fullmatch(t)) and (k := keys(m["keys"])):
        name = last["maybe"]
        last.clear()
        last.update(act="key", name=name, keys=k, new=True)
        return True
    if last["act"] == "key" and not last.get("keys") and (m := PUT_ON.fullmatch(t)) and (k := keys(m["keys"])):
        last["keys"] = k
        return True
    if last["act"] in ("add", "script", "copy") and (m := re.fullmatch(r"(?:and )?(?:call|name) (?:it|this|that|them) (?P<name>.+)|(?:called|named) (?P<name2>.+)", t)):
        last["name"] = m["name"] or m["name2"]
        return True
    if last["act"] == "add" and (m := re.fullmatch(rf"(?:as |make it |with |use )?(?:a |an )?(?P<shape>{SHAPE})(?: one| shape)?", t)) and re.search(r"collision|collider|hit ?box", last["kind"]):
        last["shape"] = SHAPES[m["shape"]]
        return True
    if last["act"] == "agent" and re.match(r"(?:and |to )?(?:have|let|tell|ask|get|make|fix)\b", t):
        last["then"] = t
        return True
    return False


def mend(steps, t):
    """He said it another way: "no wait, minus 500". The last step takes the new value."""
    last = steps[-1]
    if new := one(t):
        same = "of" in new and "of" in last and re.fullmatch(THIS, new["of"])
        steps[-1] = {**new, "of": last["of"]} if same else new
        return True
    t = re.sub(r"^(?:to|by|on|the) ", "", t)
    if last["act"] == "key" and (k := keys(t)):
        last["keys"] = k
    elif last["act"] in ("set", "size") and "to" in last and type(value(t)) is not str:
        last["to"] = value(t)
    elif last["act"] == "rename" and len(t.split()) < 5:
        last["to"] = t
    elif last["act"] in ("open", "find", "uses", "import") and len(t.split()) < 7:
        last["name"] = t
        last.pop("line", None)
    elif last["act"] in ("remove", "copy", "select") and len(t.split()) < 5:
        last["of"] = t
    else:
        return False
    return True


REMARK = re.compile(r"^(?:(?!(?:let|what|where|who|how|when|there|here)'s)(?:[a-z]+ ){0,3}[a-z]+'s(?: [a-z]+){1,4}$|[a-z]+(?: [a-z]+)?'s (?:too|way|so|not|still|kinda|a bit|really|just)\b|(?:it|this|that|he|she|they|the [a-z ]+?|my [a-z ]+?|i|i'm|we)(?:'s| is| are| was| keeps?| looks?| feels?| don't| doesn't| can't| want| think| hate| like)\b)")


OTHER = re.compile(r"(?i)\b(?:web(?:site)?s?|online|browser|google|docs?|documents?|documentation|tutorials?|release[sd]?|patch notes|changelog|readme|git(?:hub|lab)?|branches?|commits?|pull requests?|merges?|tickets?|checklist|spreadsheet|paragraphs?|sentences?|clipboard|emails?|chat|video|text (?:file|document|editor)|(?:selected|this|that|the) text)\b")
QUESTION = re.compile(r"(?i)\b(?:why|check|how|what(?:'s| is)|explain|whether|tutorial|tell me if|tell me about|show me how)\b")


def direct(text, some):
    """Use the whole utterance, before politeness or an aside could hide a second goal."""
    if OTHER.search(text) or re.search(r"(?i)\b(?:if|unless|when|whenever|until|after|before|so that|in order to|and tell|and check)\b", text):
        return False
    if QUESTION.search(text) or "?" in text:
        # Only a complete, concrete read (an error, binding, collision, selection or checked property).
        s = some[0]
        if QUESTION.search(text) and s["act"] not in ("error", "selected", "layers") and not re.match(r"(?i)^what's (?:his|her|its|their) ", text):
            return False
        return len(some) == 1 and s["act"] in ("error", "get", "find", "read", "uses", "selected", "layers", "key") and not any(s.get(k) for k in ("keys", "off", "hits", "on"))
    return True


def saved(t):
    """A value in a named file, not the Inspector or an input binding."""
    file = r"(?:the |my )?([\w ]+? (?:script|scene))(?: file)?"
    if m := re.fullmatch(rf"in {file} (.+)", t):
        name, t = m.groups()
    elif m := re.fullmatch(rf"(.+?) in {file}( to .+)?", t):
        name, t = m[2], m[1] + (m[3] or "")
    else:
        return None
    if m := re.fullmatch(r"(?:set|change|update) (?:the )?([\w ]+?) to (.+)", t):
        return dict(act="set", file=name, of=m[1], to=value(m[2]))
    if m := re.fullmatch(r"(?:what's|what is|read|tell me) (?:the )?([\w ]+?)(?: set to)?", t):
        return dict(act="get", file=name, of=m[1])


def steps(text):
    """All of what he said, in order, or None."""
    text = re.sub(r"(?i)\b(?:and |but )?(?:no|nah),? (?=not\b)", " ", text.strip())
    text = re.sub(r"(?i)(?<=\w)\.(gd|tscn)\b", lambda m: " script" if m[1].lower() == "gd" else " scene", text)
    if step := saved(clear(text)):
        return [step]
    if m := FELL.fullmatch(clear(text)):
        return [dict(act="layers", of=m["a"], why=m["b"])]
    out, fix, about = [], False, ""
    for piece in re.split(r"(?i)[;!?\u2026\u2014]+|\.(?!\d)|,(?!\d{3})|\b(?:and )?then\b", text):
        if out and (m := FIX.match(plain := " ".join(words.clean(piece)))) and not plain[m.end():].strip():
            fix = True                          # "no", "wait, actually" on its own: what comes next is said in place of the last one
            continue
        for t in RESTART.split(clear(piece)):
            t = re.sub(r"^and ", "", t.strip())
            if m := FIX.match(t):
                rest = t[m.end():].strip()
                if out or fix or not one(t):
                    fix, t = True, rest
            if not t:
                continue
            if fix and out:
                if not mend(out, t):
                    return None
                fix = False
                continue
            fix = False
            if (out and onto(out[-1], t)):
                continue
            if step := one(t):
                if about and re.fullmatch(THIS, str(step.get("of", ""))):
                    step["hint"] = about        # "the jump is too weak, raise it by fifty"
                split = two(t) if step["act"] in ("set", "add", "rename", "script", "open", "copy", "remove", "select", "agent") else None
                out += split or [step]
                continue
            if split := two(t):
                out += split
                continue
            if not out and REMARK.match(t) and len(text.split()) > len(t.split()) + 1:
                about = named(m[1]) if (m := re.match(r"((?:the |my |his |her )?[a-z]+(?: [a-z]+)??)(?:'s| is| are| feels?| looks?) ", t)) and not re.fullmatch(THIS + r"|he|she|they|i|we", m[1]) else ""
                continue
            if out and re.match(r"(?:(?:so|because|cause) )?i(?:'m| am| wanna| want| need| have| gotta| think| forgot| don't)\b", t):
                continue                        # why he wants it
            return None
    return out or None


def two(t):
    """"... and ...": both halves have to be understood, and nothing in between is lost."""
    for m in re.finditer(r" and ", t):
        a, b = t[:m.start()], t[m.end():]
        first = one(a)
        if first and first["act"] == "add" and re.match(rf"(?:a|an|another|{'|'.join(SMALL)}|\d+) ", b) and (more := one("add " + b) or (two("add " + b) or [None])[0]) and more["act"] == "add":
            if "to" in more:
                first.setdefault("to", more["to"])
            else:
                more.update({"to": first["to"]} if "to" in first else {})
            return [first, *(two("add " + b) or [more])]
        if not first or first["act"] == "agent" or re.search(r" (?:hundred|thousand|\d+|" + "|".join([*SMALL, *TENS]) + r")$", a) and re.match(r"(?:a half|\d+$)", b):
            continue
        rest = [first]
        if onto(first, b):
            return rest
        if second := (two(b) or ([one(b)] if one(b) else None)):
            return rest + second
    return None


def named(text):
    """Without the small words around a name."""
    t = " ".join(words.clean(text))
    return WHO.sub("", re.sub(r"^(?:the |my |that |this |a |an )+", "", t)).strip()
