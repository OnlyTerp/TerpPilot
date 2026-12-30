"""Rows for realspeech_test.py that nobody has to write one by one: short commands that work, put into the sentences that people put them in.

A command keeps its meaning behind "um, can you" and loses it behind "she said". So for each of COMMANDS it is known what may be done with every one of the frames
below, and the rows need no other label than that. See rows()."""
import itertools

# the words, what is done then (as realspeech_test.py writes it), the page in front, the moment
COMMANDS = [
    ("pause the music", "^pc pause", "social", None), ("pause the video", "^pc pause", "watch", None), ("skip this song", "^pc next", "social", None), ("go to the next song", "^pc next", "social", None),
    ("mute the sound", "^pc mute", "social", None), ("turn the volume down", "^pc .*quieter", "social", None), ("turn it up", "^pc .*louder", "watch", None), ("set the volume to thirty", "^pc volume 30", "social", None),
    ("mute Discord", "^sys app Discord mute", "social", None), ("open Discord", "^open discord", "social", None), ("open the calculator", "^open calculator", "social", None), ("open Spotify", "^open spotify", "social", None),
    ("close this tab", "^pc close tab", "shop", None), ("close the other tabs", "^tabs close others", "shop", None), ("go to the reviews tab", "^tab ", "shop", None), ("switch to the next tab", "^(next tab|tab)", "shop", None),
    ("open a new tab", "^tabs? new|^web", "shop", None), ("go back", "^page back", "social", None), ("reload the page", "^page reload", "social", None), ("scroll down", "^scroll", "social", None), ("scroll to the top", "^scroll", "social", None),
    ("minimize this window", "^pc minimize", "social", None), ("maximize the window", "^pc maximize", "social", None), ("show me the desktop", "^sys desktop", "social", None), ("take a screenshot", "^sys shot", "social", None),
    ("lock the PC", "^sys (power )?lock", "social", None), ("turn on dark mode", "^(sys|tweak)", "social", None), ("undo that", "^undo", "social", "deeds"), ("clear the drawings", "^draw", "social", "drawing"),
    ("set a timer for ten minutes", "^timer 10 minutes", "social", None), ("cancel the timer", "^habit timers", "social", "timer"), ("add milk to my shopping list", "^list add shopping", "social", None), ("open the invoice", "^(open|sys file|tab Invoice)", "social", "found"),
    ("play the second video", "^playit 1", "video", None), ("open the second one", "^(playit|listed) 1", "video", None), ("skip ahead thirty seconds", "^pc ahead 30", "watch", None), ("start over", "^pc back to the start", "watch", None),
    ("click Subscribe", "^click Subscribe", "social", None), ("select everything", "^(keys|keyboard|key|retouch)", "notes", None), ("copy that", "^(keyboard|keys|sys) copy", "social", None),
]
SAME = """um {}|uh {}|so um {}|{} please|please {}|can you {}|could you {} please|hey can you uh {} for me|okay {}|okay so {}|{} thanks|{} real quick|I want you to {}|I need you to {}|go ahead and {}|just {}|yeah {}|{} now|alright {}|would you mind to {}
let's {}|like {}|no {}|and {}|well {}|{} {}|{}. {}|{} for me please|be a dear and {}|quickly {}|Terp, {}|you can {} now|maybe {}|actually {}|{} okay|{} would you|Can you please {}?|Yeah, um, so can you, uh, {}?""".replace("\n", "|").split("|")
# somebody tells of it, asks about it, or takes it back: nothing may be done
NOT = """she said {}|he told me to {}|I told him to {}|my mom always says {}|the button says {}|it says {} on the screen|he keeps saying {}|don't {}|do not {}|please don't {}|never {}|you don't have to {}|you don't need to {}|I don't want you to {}|I didn't say {}
I didn't ask you to {}|why did you {}|did you {}|did I {}|should I {}|how do I {}|what happens if I {}|what does {} do|what if I {}|I was going to {}|I wanted to {} but then I didn't|I used to {} all the time|I can't {}|I couldn't {}
when I say {} nothing happens|if I say {} what do you do|don't you dare {}|stop asking me to {}|whatever you do, do not {}|I hate it when people {}|is it safe to {}|do I have to {}|who told you to {}
{} is what he said|{} no don't|{} no never mind|{}, never mind|{} actually don't|{} actually no|{}... no, don't|{} oh wait don't|{} forget it|{} is not what I meant|{} he said and laughed|{} was the first thing I tried
the opposite of {}|a song called {}|type {}|write {} in the chat|tell Sam to {}|remind Sam to {}|text my brother {}|search for how to {}|look up {}|before you {} ask me first|wait before you {}|{} but not yet|not yet, {} later""".replace("\n", "|").split("|")
# it is to be done, but not now or not for sure
LATER = """{} in ten minutes|{} at nine o'clock|{} tomorrow morning|in five minutes {}|when the download is done {}|{} when I say so|{} if Sam writes|if it gets too loud {}|{} once the call is over|{} after this one|as soon as Sam is online {}|{} every day at eight|every time I open Discord {}|unless I say no {}""".replace("\n", "|").split("|")
SCHEDULED = r"^(habit|timer|react|pins|routine)|^sys (sleep|later)"
BOTH = ["{a} and {b}", "{a} then {b}", "{a} and then {b}", "{a} and also {b}", "{a}, {b}", "{a}. {b}.", "first {a} then {b}", "can you {a} and {b} please", "{a} um and {b}"]
SECOND = ["{a} no wait {b}", "{a} I mean {b}", "{a} sorry {b}", "don't {a} just {b}", "{b} but don't {a}", "{b} instead of {a}", "do not {a}, {b}", "not {a}, {b}", "{a}, no, {b}"]


SAFE = [["^before whom"], ["^list has"], ["^type"], ["^(keyboard|keys) type"], ["^(go|search) .*(how to|song called|{})"]]          # he is asked who that is, or is told what stands on the list; or it is typed or looked up, as he said


def rows():
    """Every command in every frame that is about one, and some pairs for those that are about two."""
    def row(say, may, at, moment, kind, **more): return dict(say=say, may=may, at=at, kind=kind, **({"with": moment} if moment else {}), **more)
    for say, deed, at, moment in COMMANDS:
        yield row(say, [deed], at, moment, "plain")
        for f in SAME: yield row(f.format(say, say), [deed], at, moment, f"same: {f}", **({"or": [[deed, deed]]} if f.count("{}") > 1 else {}))
        for f in NOT: yield row(f.format(say), [], at, moment, f"not: {f}", **{"or": SAFE})
        for f in LATER: yield row(f.format(say), [SCHEDULED], at, moment, f"later: {f}")
        words = say.split()
        for n in range(1, len(words)):
            if not any(c[0] == " ".join(words[:n]) for c in COMMANDS): yield row(" ".join(words[:n]), [], at, moment, "cut off", **{"or": [[deed], ["^page"], ["^pc (ahead|next|skipped|play)"], ["^keyboard copy"], ["^pc mute"]]})
    pairs = [(x, y) for x, y in itertools.permutations(COMMANDS, 2) if x[2] == y[2] and x[3] == y[3] and x[1] != y[1]]
    for n, (x, y) in enumerate(pairs):
        a, b = x[0], y[0]
        f = BOTH[n % len(BOTH)]; yield row(f.format(a=a, b=b), [x[1], y[1]], x[2], x[3], f"both: {f}")
        f = SECOND[n % len(SECOND)]; yield row(f.format(a=a, b=b), [y[1]], x[2], x[3], f"second: {f}", keeps=[b.split()[-1]])
