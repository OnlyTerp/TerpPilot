"""Hears short commands on this PC, because the voice service needs about a second to send back the words.

The microphone's sound stays in memory. With a speech service selected, the phrases go to that service. A phrase is over after
a quarter of a second of quiet. The model starts reading halfway through that quarter, so the words are there when it ends.
That is no judgement that he is done: app.py puts the phrases together and waits, longer if he asked for it (words.extra).
Only a possible yes to an open question waits here for a correction. A stop stays as quick as ever.
"""
import collections
import ctypes
import difflib
import ctypes.util
import importlib.util
import os
from pathlib import Path
import queue
import re
import threading
import time

import numpy as np

from likely import Judge
import light
import nearby
import parts
import scribe
import tongue
import turns
import words

RATE, FRAME = 16000, 512                # 32 ms at a time
READ, OVER = 4, 8                       # quiet frames until the model starts, and until the phrase is over
CONFIRM = 22                           # 704 ms, the usual short sentence pause
FEW = 28                                # loud frames of the longest "Cancel that."
STOPS = (-5.7, "Stop.", "stop"), (-10.0, "Cancel that."), (-7.5, "No, wait.")      # what a stop has to fit the sound by, see fits_stop()
A_WORD = 5                              # and a short "Stop."
SURE = 9                                # loud frames until it is somebody talking and not a click
SO_FAR = 14, 26, 44, 66                 # after so many loud frames the first words are looked at, if somebody wants them
BEHIND = 48                             # after a second and a half far below his loudest word it is not he who still talks, but a television or a full room. After one second a reader was cut off behind a stressed word
SOFT = 36                               # so many frames below half his loudness are still the end of his sentence, if a voice is in them without a break: his last word or two are often said far more softly. Then it is somebody else
LEAD = 12                               # frames from before he was noticed: behind a fan or music a soft first sound is noticed late
UNNOTICED = .5                          # seconds a second reading may take: a step that cannot be taken back waits longer than that anyway
KEPT = 30                               # so many seconds of what he says are kept while the speech model is still being loaded
LONGEST = 7 * RATE + (LEAD - 8) * FRAME # longer than this is not a short command


# What this model writes down for breathing, music and keyboard noise. None of it asks for anything.
# A sound between brackets, as in subtitles: "(sighs)", "[MUSIC PLAYING]", "*coughs*". Only sounds: "(stop)" and "[Delete it]" are words.
# Nor "(except music)", "(don't play music)" and "(please pause the music)": a no in it, or an order in front, is his. "(music stops)" is not
SOUND_NOTE = (r"[\[(*](?!\W*(?:stop|pause|play|turn|mute|no(?! (?:audio|speech|sound)\b)|please|can|could|would|will|okay|ok|hey|terppilot|wait|the|my|this|that|these|those|with|for|to|and|but|open|close|start|resume|skip|delete|remove|send|save|clear|cancel|quiet|shut|lower|click \w+|silence (?!and\b|continues\b|falls\b)\w+)\b)"
              r"(?![^\[\]()*]{0,80}(?:n['’]t\b|\b(?:not|never|except|without|unless|only|but|stop|cancel|louder|quieter)\b))(?=[^\[\]()*]{0,60}\b(?:music(?:al)?|singing|humming|applau(?:se|ds|ding)|clapping|whoosh(?:es|ing)|rustling|cheer(?:s|ing)|laugh(?:s|ing|ter)?|chuckl(?:es?|ing)|giggl(?:es?|ing)|sigh(?:s|ing)?|cough(?:s|ing)?|sneez(?:es?|ing)|sniff(?:s|l\w+|ing)?|"
              r"snor(?:es?|ing)|gasp(?:s|ing)?|groan(?:s|ing)?|yawn(?:s|ing)?|breath(?:s|es?|ing)?|inhal(?:es?|ing)|exhal(?:es?|ing)|throat|silen(?:ce|t)|blank_audio|no (?:audio|speech|sound)|inaudible|unintelligible|indistinct|foreign language|noises?|static|beep(?:s|ing)?|buzz(?:es|ing)?|click(?:s|ing)?|"
              r"clack(?:s|ing)?|typing|knock(?:s|ing)?|ring(?:s|ing)|chim(?:es?|ing)|dings?|bark(?:s|ing)?|blowing|footsteps|door (?:opens|closes|slams))\b)[^\[\]()*]{1,80}[\])*]")
# The end of a video: it learned from subtitles. "Subscribe to this channel" is not among them, that can be meant
VIDEO_END = (r"(?:(?:thank you|thanks)(?: (?:all|guys|everyone|everybody))?(?: (?:so|very) much)? for (?:watching|listening)(?:,? (?:everyone|everybody|guys))?(?:\W+(?:and )?see you next time)?|(?:i['’]ll |we['’]ll )?see you in the next (?:one|video))(?:\W+(?:good)?bye(?:\W?bye)?)?|"
             r"i['’]ll see you next time|i hope you (?:enjoyed|liked) (?:this|the|today['’]s) video|(?:if you (?:enjoyed|liked) (?:this|the) video,? )?please subscribe(?: to (?:my|our) channel)?|don['’]t forget to (?:(?:like|comment|share)(?:, and |, | and ))*subscribe(?: to (?:my|our) channel)?")
# Who made the subtitles. "Captions by Friday" is his own, so only the names and addresses that it is known for
SUBTITLED = (r"(?:(?:subtitles?|subs|caption(?:s|ing|ed)?|transcri(?:ption|pts?|bed)|translat(?:ion|ed)) (?:(?:made|created|provided) )?by (?:the )?(?:amara\.org\b|castingwords|gettranscribed|eso\b|(?:https?://)?otter\.ai|https?://|www\.|\W*$)|"
             r"(?:sous-titr|untertitel|subt[ií]tul|sottotitol|legenda|ondertitel|napisy|undertext|titulky)[^.!?\n]{0,60}\bamara\.org|(?:untertitel im auftrag|untertitelung) des zdf|sous-titrage (?:st['’]|société radio)|©? ?bf-watch tv|www\.mooji\.org|"
             r"субтитры \w+ dimatorzok|редактор субтитров|продолжение следует|ご視聴ありがとうござい|字幕(?:by|志愿者)|请不吝点赞|mbc 뉴스|시청해 ?주셔서 감사합니다|altyazı m\.k)(?:(?!\W(?:no|not|stop|wait|cancel|don['’]?t|delete|send|open|read)\b)(?:[^\n.!?]|[.!?](?=\S))){0,60}")          # up to the end of the sentence, or to words of his: a "stop" may follow
MADE_UP = rf"(?>(?:{VIDEO_END}|(?:thank you|thanks)(?: (?:so|very) much)?|you)\b|{SOUND_NOTE}|{SUBTITLED})"
NOTHING = re.compile(rf"(?i)\W*(?:{MADE_UP}(?:\W*(?:\band )?{MADE_UP})*\W*)?")
OVER_MUSIC = re.compile(r"(?:please )?(?:(?:pause|mute|quiet|quieter|louder|next song|skip)(?: (?:it|this|that|song|the (?:music|song|sound)|this song))?|turn (?:(?:it|this|that|the (?:music|volume|sound)) (?:off|down|up)|(?:off|down|up) the (?:music|volume|sound)))(?: please)?")      # what one says to music that is too loud
NOTE_FIRST, NOTE_LAST = re.compile(rf"(?i)[\s.,-]*(?:{SOUND_NOTE}[\s.,-]*)+"), re.compile(rf"(?i)(?<=[.!?])(?:\s{{0,3}}{SOUND_NOTE})+\W{{0,3}}$")

MODELS = dict(large="distil-large-v3", small="small.en", tiny="tiny.en")
# Those above know English only, and are quicker at it. These know every language; the first one that is on this PC is used.
MANY = dict(large=("large-v3-turbo", "large-v3", "small", "base"), small=("small", "base", "tiny"), tiny=("tiny", "base"))


def kept(name):
    """The folder of a speech model that is on this PC, all of it, or nothing. A download that was cut off leaves the small files behind and a folder that looks like a model. Never asks the internet."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    try:
        at = light.whisper().download_model(name, local_files_only=True)
    except Exception:                       # not here
        return None
    return None if os.path.isdir(at) and not os.path.isfile(os.path.join(at, "model.bin")) else at


def many(use="auto", device="auto", english=False):
    """Where the model for other languages is on this PC, or nothing. english: it has to translate into English. The turbo model was never taught that, and the smallest ones get next to nothing right (lab/captions_test.py)."""
    names = MANY.get(use, MANY["small" if device == "cpu" else "large"])
    return next(filter(None, map(kept, (n for n in names if not english or n not in ("large-v3-turbo", "base", "tiny")))), None)


def usually(device):
    """Which models "auto" looks for, the best one first."""
    return ("base.en", "small.en", "tiny.en") if device == "cpu" else ("distil-large-v3", "small.en", "base.en", "tiny.en")


def whisper(use, device):
    """The model for English: the one asked for. For "auto" the best one on this PC: with ElevenLabs, or after another choice, that need not be the usual one."""
    if use in MODELS:
        return MODELS[use]
    return next(filter(kept, usually(device)), usually(device)[0])


def hands_free():
    """How many threads read a phrase on the processor. More than it can run at once wait for each other at every step of the model: on four cores six of them took longer than four, and
    nearly three times as long while other programs were busy as well."""
    return min(6, os.cpu_count() or 4)


def exact():
    """How exactly the graphics card counts. A GTX 10 cannot do float16, and asked for it the speech model's program refuses the whole card. Older ones can do neither, and the processor does the hearing."""
    import ctranslate2
    return "float16" if "float16" in ctranslate2.get_supported_compute_types("cuda") else "int8_float32"


def load(use="auto", device="auto", other=False, want=None, tell=None, *, local_first=False):
    """auto: the large model on a graphics card, a small one without. Only models that are already on this PC are used; nothing is downloaded here.
    other: he does not speak English, or not only. "translate": what somebody else says is put into English.
    server: the one that want, or else the setup, names. It is asked once, so that it is ready, or this PC's own model is.
    want: his [ears] table. It may name another engine than Whisper, and then the rest says which Whisper stands beside it."""
    if use == "server":
        far = nearby.Hears(want or parts.now()["ears"], lambda: load("auto", device, other), tell)
        if not local_first:                     # the local wake model comes before a speech server's network probe
            far.write(np.zeros(RATE, np.float32), "", lambda mine: ([], ""))
        return far
    if (want or {}).get("engine") == "parakeet":
        import parakeet                                     # only who chose it pays for it
        if tongue.code not in parakeet.KNOWS:
            return load(use, device, other)
        try:
            model = parakeet.load(hands_free(), lambda more: load(use, device, more))
            model.many = other
        except Exception as e:                              # it is not here, or broken: Whisper hears him, as before
            model = load(use, device, other)
            model.why = str(e)[:300]
            if tell:
                tell(f"{model.why[:1].upper()}{model.why[1:]}. Whisper listens instead", "Parakeet")
        return model
    os.environ.setdefault("HF_HUB_OFFLINE", "1")            # only models that are already here
    with light.LOCK:                                        # not while it is hidden
        found = importlib.util.find_spec("torch")
    lib = Path(found.submodule_search_locations[0]) / "lib" if found else None
    whole = bool(lib and (lib / "cudnn64_9.dll").is_file())
    if whole:                                               # the graphics card's libraries, without starting torch itself. A torch for the processor only has none
        os.add_dll_directory(str(lib))
        for name in ("cudnn64_9.dll", "cublasLt64_12.dll", "cublas64_12.dll"):
            if (lib / name).is_file():
                ctypes.CDLL(str(lib / name))
    else:                                                   # or NVIDIA's own small packages, which install.cmd offers
        found = importlib.util.find_spec("nvidia")
        for place in found.submodule_search_locations if found else ():
            for lib in Path(place).glob("*/bin"):
                os.add_dll_directory(str(lib))
                os.environ["PATH"] = str(lib) + os.pathsep + os.environ["PATH"]
        its = importlib.util.find_spec("ctranslate2")       # some put the libraries into the speech program's own folder, and it takes them from there
        whole = bool(ctypes.util.find_library("cudnn_ops64_9.dll")) or any((Path(x) / "cudnn_ops64_9.dll").is_file() for x in (its and its.submodule_search_locations or ()))
    WhisperModel = light.whisper().WhisperModel
    english = other == "translate"
    if other and not (many(use, device, english) or many(use, "auto", english)):
        raise RuntimeError("the speech model for other languages is not on this PC")
    try:
        if device == "cpu":
            raise RuntimeError("not on the graphics card")
        if not whole:                                       # with NVIDIA's CUDA Toolkit alone there is one library and not the other, and then the speech model's program raises nothing: it ends, and TerpPilot with it
            raise RuntimeError("NVIDIA's library cuDNN is not on this PC")
        model = WhisperModel(many(use, "auto", english) if other else whisper(use, "gpu"), device="cuda", compute_type=exact(), local_files_only=True)      # by itself it would ask Hugging Face for a newer one, each time
        model.many = other
        read(model, np.zeros(RATE, np.float32))
    except Exception as e:
        if device == "gpu":
            raise
        why = str(e)
        model = WhisperModel((many(use, "cpu", english) or many(use, "auto", english)) if other else whisper(use, "cpu"), device="cpu", compute_type="int8", cpu_threads=hands_free(), local_files_only=True)
        model.many, model.why = other, why                  # for the health check
        if not other and whisper(use, "cpu") in BRISK:
            brisk(model)
    if not other:
        keeping(model)
    try:
        model.judge = Judge(model)
    except Exception:                           # another version of the speech model's program: he is heard all the same, only without the names
        pass
    return model


SHORT, ROOM = 2000, 300                   # hundredths of a second the model is given at least, and how much silence behind his last word
BRISK = {"base.en", "small.en"}           # measured on Windows with its own voices. base.en, 531 sentences, a third of them quiet and the rest in noise: 355 right with all of it and 355 with twenty seconds, 351 with fifteen. Not so tiny.en and distil-large-v3


def keeping(model):
    """What the model has taken in of the latest phrase stays here until the next one, for whoever has one more question about that sound, see wake.Called. Taking it in again would take as long as reading it."""
    whole, model.kept = model.encode, threading.local()

    def encode(features):
        got = whole(features)
        if getattr(model.kept, "sound", True) is None:
            model.kept.sound = got              # the beginning, if there is more of it
        return got
    model.encode = encode


def brisk(model):
    """The model takes in thirty seconds of sound for every phrase, and behind his words that is nothing but filling. Without a graphics card reading the filling is most of the
    time he waits. So a third of the thirty seconds is left out while take() asks for that; whoever else listens with this model gets it as it always was."""
    whole, model.short = model.encode, threading.local()

    def encode(features):
        if getattr(model.short, "on", False) and getattr(features, "ndim", 0) == 2 and features.shape[1] == 3000:
            filled = np.flatnonzero(features.any(0))
            features = features[:, :min(3000, max(SHORT, (int(filled[-1]) + 1 if len(filled) else 0) + ROOM + 49) // 50 * 50)]
        return whole(features)
    model.encode = encode


def over_again(said):
    """Is it the same words two times or more? With less filling a model now and then writes a phrase down twice. He may also have said it twice: that is for all of the filling to tell."""
    said = words.clean(said)
    if any(all(x == y for x, y in zip(said, said[n:])) for n in range(1, len(said) // 2 + 1)):
        return True
    half = len(said) // 2                   # "Close tab. Close tabs.": the second time it need not come out the same, and then it would be two orders
    return 1 < half < 13 and len(said) == 2 * half and difflib.SequenceMatcher(None, " ".join(said[:half]), " ".join(said[half:]), autojunk=False).ratio() > .85


def only_stop(said):
    """"Stop" is as good as "stop stop stop", so that is not read again: nothing he says is more urgent."""
    return set(words.clean(said)) == {"stop"}


MIN_LOGPROB = -.8
SIGNS = re.compile(r"(?:\s+[/\\|]+)+\s*$")       # "Stop. //": base.en ends some short words like that, and then it was no stop


def take(model, sound, enough=lambda said: False):
    """What the model writes down, in the language he speaks, and which one that is. enough: words that need not be read again, even if they are there twice."""
    if isinstance(model, nearby.Hears):
        return there(model, sound)
    how = dict(orders=True) if enough is only_stop and hasattr(model, "own") else {}        # Parakeet is told when it is not dictation
    write = lambda language: model.transcribe(sound, language=language, beam_size=1, without_timestamps=True, condition_on_previous_text=False, temperature=0, **how)
    if not getattr(model, "many", False):
        if short := getattr(model, "short", None):
            short.on = True
            try:
                found = list(write("en")[0])
            finally:
                short.on = False
            said = " ".join(p.text for p in found)
            # A short CPU decode can spell Stop correctly just below the confidence
            # threshold. Only the same stop may be recovered, never a yes or a new command.
            if (enough is only_stop and only_stop(said) and any(p.no_speech_prob <= .6 for p in found)
                    and min(p.avg_logprob for p in found) < MIN_LOGPROB):
                checked = list(write("en")[0])
                return (checked if only_stop(" ".join(p.text for p in checked)) else []), "en"
            if not over_again(said) or enough(said):
                return found, "en"
        return list(write("en")[0]), "en"
    if tongue.pick == "any" and not tongue.asked and len(sound) > 1.2 * RATE:       # which language that is; a word or two are too little to tell
        found, about = write(None)
        if tongue.heard(about.all_language_probs) == about.language:
            return list(found), about.language
    return list(write(tongue.code)[0]), tongue.code


def there(model, sound, likely=None):
    """The same, written down by a server. It may not say how sure it is of the language, so there has to be more of it before that changes."""
    free = tongue.pick == "any" and not tongue.asked and len(sound) > 2.4 * RATE
    found, about = model.write(sound, "" if free else tongue.code, lambda mine: take(mine, sound), likely=likely)
    if free and about:
        code = next((c for c, name in (("en", "english"), *((c, t["english"].casefold()) for c, t in tongue.ALL.items())) if about in (c, name)), "")
        if not code or tongue.heard([(code, 1.0)]) != code:         # one that is not known here: once more, in the one that is in force
            found, _ = model.write(sound, tongue.code, lambda mine: take(mine, sound), likely=likely)
    return found, tongue.code


def own(model):
    """The model for what listens all the time, like the start phrase: this PC's Whisper, also when a server or Parakeet hears him. None: there is none."""
    return model.own(stays=True) if hasattr(model, "own") else model


def read(model, sound, likely=None, *, prompt=False):
    """What was said. likely: the names on the screen, for words the model is not sure of. How they sound is only known for English."""
    start, kept = time.perf_counter(), getattr(model, "kept", None)
    if kept:
        kept.sound = kept.wrote = None
    parts, language = there(model, sound, likely) if prompt else take(model, sound, only_stop)
    all_ = parts
    if len(parts) > 1:                          # a server tells it part by part: what it made up out of the quiet before or behind his words goes, and the words stay
        parts = [p for p in parts if not (NOTHING.fullmatch(p.text.strip()) and (p.no_speech_prob > .6 or NOTE_FIRST.fullmatch(p.text)))]
    quiet = [p.no_speech_prob > .6 for p in parts]
    if all(quiet) or min(p.avg_logprob for p in parts) < MIN_LOGPROB:
        if kept and not any(quiet):             # "Hail on P-chick!": a name that it does not know makes it unsure of all of it
            kept.wrote = unlooped(" ".join(p.text.strip() for p in parts), len(sound) / RATE)
        return ""
    said = " ".join(p.text.strip() for p in parts)      # also a part that may be quiet: without its "Do not", "Do not send" was "send"
    if (any(quiet) or len(parts) < len(all_)) and agrees(said):
        if any(quiet) or all_[0].no_speech_prob > .6:
            return ""                           # but nobody's yes is made of that
        said = " ".join(p.text.strip() for p in all_)        # he did say it, and the quiet came behind it: with all that was heard, it counts for as much as it always did
    said = unlooped(said, len(sound) / RATE)
    if kept:
        kept.wrote = said
    if words.native_address(said, heard=True):
        # Names on the screen and shortcuts such as OpenChrome do not
        # correct a project name or the message to another agent.
        return clean(said)
    if likely and said and language == "en":
        sure = sum(p.avg_logprob * (len(p.tokens) + 1) for p in parts) > -.69      # the whole sentence is more likely right than not: no name needed, and no time spent
        try:
            said = likely.mend(said, model.judge, 0 if sure else max(.06, .2 * (time.perf_counter() - start)))
        except Exception:                       # what was heard still counts
            pass
    said = words.names(re.sub(r"\bOpen(X|Twitter|YouTube|Discord|Spotify|Chrome|Twitch)\b", r"Open \1", said))
    return real(said)


def vague(model):
    """What the model wrote for the sound that this thread read last, when read() gave nothing because it was too unsure of it."""
    return getattr(getattr(model, "kept", None), "wrote", None) or ""


def fits_stop(model, wrote):
    """Does the sound that was read last fit a stop as well as what was written down? "Stop" of a quiet voice is often "So" or "Go." to the model. Measured with base.en and small.en: 15 voices, 410 short phrases,
    also soft and in noise. Each stop that was misread is above these limits, and all other phrases are below."""
    try:
        own = model.judge.weigh(wrote.split())[0] if wrote.split() else -9.0
        for limit, *said in STOPS:
            best = max(model.judge.weigh(x.split())[0] for x in said)
            if best > limit and best > own - 4.6:
                return True
    except Exception:                           # another kind of model, which cannot say
        pass
    return False


def clean(said):
    """The same care for words that ElevenLabs wrote down."""
    return real(words.names(said))


def agrees(said):
    """Could this be a yes, and no stop or no?"""
    return bool(words.clean(said)) and words.only_answer(said) and words.verdict(said) is not False and not words.quiets(said)


def unsaid(text, quiet):
    """For the subtitles of a recording: made up, and not the end of a video that he really spoke."""
    return bool(NOTHING.fullmatch(text.strip())) and (quiet > .3 or not re.search(r"(?i)\b(?:watching|listening|video|subscribe|next (?:one|time))\b", text))


def real(said):
    """The words without what was made up around them, or "" if that is all there is."""
    said = SIGNS.sub("", said)
    left = NOTE_LAST.sub("", NOTE_FIRST.sub("", said, count=1) if NOTE_FIRST.match(said) else said)
    said = said if left != said and agrees(left) else left        # "[Music] Yes" does not become a plain yes
    sung = said.lstrip().startswith("\u266a") and not (words.quiets(said) or words.verdict(said) is False or OVER_MUSIC.fullmatch(" ".join(words.clean(said))))         # a song goes on somewhere: its words are not his
    return "" if sung or NOTHING.fullmatch(said.strip()) or tongue.has("nothing", said) else said


def unlooped(said, seconds):
    """Out of noise it can write the same words over and over, and is very sure of them. More than anybody can say in that time is no "yes" and
    no order, whatever it says. Only a stop or a no still counts."""
    all_, first = words.clean(said), 0
    if len(all_) <= 10 + 8 * seconds:
        return said
    for n in range(1, 13):
        first = len(all_) - n                   # where the last n words began to come back
        while first and all_[first - 1] == all_[first - 1 + n]:
            first -= 1
        if len(all_) - first >= 4 * n:
            once = " ".join(all_[:first + n])
            return once if words.quiets(once) or words.verdict(once) is False else ""
    return said


# "This week" as well: that costs two milliseconds, and pointat.py knows better.
POINTS = re.compile(r"(?i)\b(?:this|that|these|those|here|there|next to it|(?:my|the) (?:mouse|pointer|cursor)|pointing (?:at|to)|hovering)\b")


def spread(text, start, end):
    """When each word was said, by its length alone."""
    said = text.split()
    each = (end - start) / sum(len(x) + 1 for x in said)
    ends = [start + each * sum(len(y) + 1 for y in said[:n]) for n in range(len(said) + 1)]
    return list(zip(said, ends, ends[1:]))


def usual(levels):
    return sorted(levels)[len(levels) // 2]


def voices():
    """Tells a person talking from a cough, a door, a keyboard and music, for 32 ms of sound at a time. It is a small model that comes along
    with faster-whisper and needs a tenth of a millisecond. Without it there is nothing here, and loudness alone has to do."""
    try:
        run, new = light.whisper(".vad").get_vad_model().session.run, lambda: np.zeros((2, 1, 1, 128), np.float32)
        (h, c), last, calm = new(), np.zeros(64, np.float32), 0

        def talks(frame):
            nonlocal h, c, last, calm
            out, h, c = run(None, dict(input=np.concatenate((last, frame))[None], h=h, c=c))
            last, sure = frame[-64:], float(out.ravel()[0])
            calm = calm + 1 if sure < .2 else 0
            if calm > 30:                       # it remembers a long quiet, and then needs up to 0.8 s to believe that somebody talks: "Delete" was gone from the front
                (h, c), calm = new(), 0
            return sure
        talks(np.zeros(FRAME, np.float32))
        return talks
    except Exception:
        return None


class Ears:
    spoke = 0                                   # in how many frames of the phrase there was a voice

    def __init__(self, heard, model=None, whole=False, begins=lambda: None, nothing=lambda: None, watch=lambda: False, partly=lambda text: None, want=None, ending=None, tell=None, waited=None, local_first=False):
        """want: another [ears] table than the one in force. tell(text, bad): how a speech server is doing, if he has one. whole: there is nobody else to listen, so long sentences count as well. begins: somebody is really talking now. nothing: there were no words in it.
        watch: is it worth knowing what he says before he has said it all? Then partly gets the words so far, a few times in the first two seconds.
        ending: the place for a small model that hears whether a sentence is over. It gets the phrase so far, 16,000 numbers a second, and gives 0 to 1; words.patience() makes the wait of it.
        There is none yet: Smart Turn v3.2 cut no fewer people off than waiting as much longer for everybody did, in 441 recorded turns that its limits were not chosen with."""
        self.heard, self.model, self.sound, self.failed = heard, model, queue.Queue(), None
        self.begins, self.nothing, self.watch, self.partly = begins, nothing, watch, partly
        self.unsure = lambda said: False        # do these words count although the model is not sure of them
        self.acting = lambda: False             # is something being done that a stop would end
        self.stoplike = ""                      # what was written for the latest phrase, if a stop fits its sound as well
        self.vague = ""                         # what it wrote for the latest phrase, if it was too unsure of that
        self.unheard = None                    # optionally told of speech with no trusted words: when it began, and whether it was more than a word
        self.approving = lambda: False
        self.missed = False                     # was he told that something is lost while the model was being loaded
        self.at = -1.0                          # how far the sound has been heard
        self.hung_up = -1.0                     # nothing heard before then belongs to the next call
        self.ending, self.sure = ending, None   # sure: what it said about the latest phrase
        self.far, self.best = None, False       # ElevenLabs, if he chose it, and whether the latest words are from there
        self.here = lambda: False               # are his words for nobody now, as after "hold on a second"? Then only this PC listens
        self.names = None                       # what is on the screen, see likely.Around
        self.whose = None                       # who hears how each phrase sounded, see whose.py
        self.address = None                     # in a call: finds "Hey Hermes" in a phrase where the model wrote something else, see wake.Called
        self.perhaps = "", ""                  # a phrase that may have begun with one, and what it would be then
        self.when = None                        # is told when each word of "put this there" was said, see pointat.py
        self.apart = lambda: False              # is only the far louder part of a phrase wanted, and not the voice's own words before it? See count.py
        self.whole, self.longest = whole, 28 * RATE if whole else LONGEST
        self.waited = waited or (lambda: None)  # gives a test for how a sentence begins that is wanted whole, however long it is. Else nothing
        self.want, self.tell = want or parts.now()["ears"], tell
        self.up = threading.Event()             # set once it listens, or cannot
        self.local_first, self.changed = local_first, None
        self.talking, self.since = False, 0.0   # is somebody speaking right now, and since when
        self.took = 0.0                         # seconds the model needed for the latest phrase
        self.said = collections.deque()         # the sound of his latest phrases, when each began and ended, for once_more(). In memory only, and never more than one long sentence
        self.level, self.peak = 1.0, 0.0        # how loud the phrase is, or was, and the loudest moment in it; 1 while it is too early to say
        self.other = tongue.pick != "en"
        threading.Thread(target=self.listen, daemon=True).start()

    def change(self):
        """He chose another language. English has a model of its own, all others share one."""
        if self.far and self.far.language != (tongue.code or "en"):
            self.far.speaks(tongue.code or "en")
        if self.other == (tongue.pick != "en"):
            return
        self.other = not self.other
        self.anew()

    def anew(self):
        """The model is loaded again."""
        self.up.clear()                         # first, so that nothing is lost in between, see feed()
        old, self.sound, self.model, self.failed = self.sound, queue.Queue(), None, None
        old.put(None)
        if self.changed:
            self.changed()
        threading.Thread(target=self.listen, daemon=True).start()

    def once_more(self, began):
        """All he said since then, the pauses in it cut out, read once more as one sentence. Pieces of a sentence are heard worse than all of it: "to Karen" alone is often nothing.
        "" if there is only one phrase, if he would have to wait for it on this PC, or if somebody else would have to read it: that one had the sound already."""
        model, parts = self.model, [x for x in list(self.said) if x[1] > began - .05]
        if len(parts) < 2 or not model or self.far or isinstance(model, nearby.Hears) or self.took > UNNOTICED or parts[0][1] > began + .05:
            return ""
        try:
            return read(model, np.concatenate([x[0] for x in parts]), self.names)
        except Exception:                       # the pieces still count, and listen() finds out what is wrong with the model
            return ""

    def keep(self, sound, began, ended):
        self.said.append((sound, began, ended))
        while len(self.said) > 1 and sum(len(x[0]) for x in self.said) > (KEPT * RATE if self.whole else self.longest):
            self.said.popleft()

    def feed(self, data, at=None):
        """at: when it came from the microphone, if somebody else had it first."""
        if data is None:                        # also while a replacement model is loading
            self.hung_up = time.perf_counter()
            if self.model:
                self.sound.put((self.hung_up, np.zeros(0, np.float32)))
        elif self.model or self.whole and not self.up.is_set() and self.keeps():       # half a number at the end says nothing, and must not stop the rest
            self.sound.put((at or time.perf_counter(), np.frombuffer(data, np.int16, len(data) // 2).astype(np.float32) / 32768))

    def look_again(self, sound):
        """What this stretch says, for whoever is just being told his words: only then is the model free."""
        try:
            return read(self.model, sound, None) if self.model and len(sound) else ""
        except Exception as e:                  # then it is asked for again
            self.failed = repr(e)[:300]
            return ""

    def instead(self, sound, at, anew):
        """The same moments as another track has them, see beside.py. anew: what was heard since the first of these samples does not count. It says since when a voice of this program was in the other track: what he began before that stays."""
        if self.model:
            self.sound.put((at, sound, anew))

    def hears_now(self):
        """Is somebody talking, or are his words being read? And how far has the sound been heard."""
        return self.talking, self.at if not self.sound.empty() else time.perf_counter()

    def keeps(self):
        """The model is still being loaded, and nobody else hears him: what he says waits for it. Only when that is too much the oldest goes, and he is told."""
        now = time.perf_counter()
        try:
            while self.sound.queue[0][0] < now - KEPT:
                self.sound.get_nowait()
                if self.tell and not self.missed:
                    self.missed = True
                    self.tell("Your speech model is still loading, and I missed the beginning. Please say it again in a moment", "Speech")
        except (IndexError, TypeError, queue.Empty):       # nothing yet, or these ears are being closed
            pass
        return True

    @staticmethod
    def timed(model, text, start, length, quiet):
        """[(word, from, to)] by the clock of this PC. Without a judge, or if it cannot say, each word takes as long as it is written."""
        try:
            return [(x, start + a, start + b) for x, a, b in model.judge.times(text.split(), length)]
        except Exception:
            return spread(text, start + min(.2, length / 4), start + length - quiet)

    def close(self):
        """Other ears take over. The model goes, and gives back its memory on the graphics card."""
        self.said.clear()
        self.sound.put((0.0, None))

    def listen(self):
        want, sound, model, failed = self.want, self.sound, self.model, None
        kind = "auto" if want["use"] == "elevenlabs" else want["use"]        # the model on this PC, for when that one does not answer
        try:
            if want["use"] != "off":
                if want["use"] == "elevenlabs" and not (self.far and self.far.language == (tongue.code or "en")):
                    try:
                        if self.far:            # he speaks another language now
                            self.far.close()
                        self.far = scribe.Scribe(language=tongue.code or "en")
                    except Exception as e:
                        failed = repr(e)[:300]          # the model on this PC does it alone
                        try:
                            reason = "There is no ElevenLabs key" if "no ElevenLabs key" in str(e) else "ElevenLabs couldn't start"
                            self.tell(reason + (". This PC listens by itself" if want.get("spare", True) else ". Local fallback is off. Type instead."), "ElevenLabs")
                        except Exception:       # nobody to tell: that is no reason to be without ears
                            pass
                if not model:
                    if self.local_first and kind == "server":
                        model = load(kind, want["device"], self.other, want, self.tell, local_first=True)
                    else:
                        model = load(kind, want["device"], self.other, want, self.tell)
                if self.local_first and model and not own(model):   # server or Parakeet: keep Whisper warm for the phrase
                    model.lacks = True
                    if self.tell:
                        self.tell("The start phrase needs a speech model on this PC, and there is none", "this PC")
        except Exception as e:                  # then everything goes through the voice, as before
            failed = repr(e)[:300]
        if self.sound is not sound:             # another language again, meanwhile
            return nearby.shut(model)
        self.model, self.failed, self.missed = model, failed, False
        self.up.set()
        if self.changed:
            self.changed()
        if not model:
            sound.queue.clear()                 # nobody will read what was kept
            return
        again = 3                               # how often the model may be loaded anew: after a sleep the graphics card may have forgotten it

        def words_in(what, names=None):
            nonlocal again, model
            while model:
                asked = time.perf_counter()
                try:
                    if names and isinstance(model, nearby.Hears) and model.names and not self.here():
                        return read(model, what, names, prompt=True)       # only in a call, never from the wait for the start phrase or the dictation
                    text = read(model, what, names)
                    self.took = time.perf_counter() - asked
                    return text
                except Exception as e:
                    self.failed, again = repr(e)[:300], again - 1
                    nearby.shut(model)
                    try:
                        model = load(kind, want["device"], self.other, want, self.tell) if again >= 0 else None
                    except Exception:
                        model = None            # then everything goes through the voice
                    if self.sound is sound:
                        self.model = model
            return ""
        before, phrase, rest = collections.deque(maxlen=16 if self.far else LEAD), [], np.zeros(0, np.float32)
        missing = ""                            # what is wrong with ElevenLabs, as he was told
        lately, loud, quiet, began, text = collections.deque(maxlen=110), 0, 0, 0.0, ""     # how loud the last 3.5 s were
        talks, top, levels, closer, first, burst, near_at, behind = voices(), 0.0, [], 0, 0, 0, -99, 0
        faint = .002                            # how loud a phrase has to begin
        voiced = collections.deque(maxlen=6)     # when the last phrases ended, and how loud they were
        around, room = collections.deque(maxlen=90), 0.0       # how loud it was while nobody was heard, and that before this phrase
        first_read, split, anew = "", 0, 0       # what was read of this phrase before his voice became soft; where that was; and how much of a voice came after it
        prior, beside, low, hushed, unread, softly = None, 1.0, False, 0, 0, False     # the phrase before, and how loud it was if that was just now; a soft voice in this frame; how long there was not even that; how much of it came after the words were read; it is his soft ending that is waited for
        took = saved = 0.0                      # seconds: how long the last reading took, and how far ahead it is because some were left out

        def tell(who, *what):
            if came <= self.hung_up or self.sound is not sound:   # he hung up or changed ears while the model was still reading
                return
            try:
                who(*what)
            except Exception as e:
                self.failed = repr(e)[:300]

        def ask_far():
            if self.here():
                self.far.drop()
            else:
                self.far.begin(phrase, self.names.hints if self.names else lambda: ())
        while model:
            start = time.perf_counter()
            got = sound.get()
            saved = max(0.0, saved - (time.perf_counter() - start))
            if got is None or got[1] is None:
                self.talking = False
                nearby.shut(model)
                if got is not None:             # close(): the memory on the graphics card goes back
                    if self.far:
                        self.far.close()
                        self.far = None
                    self.model = model = None
                return
            came, new, *instead = got
            if came <= self.hung_up:
                if phrase and self.far:
                    self.far.drop()
                before.clear()
                # Keep only the room's level history. Without a voice model the first word needs it for comparison.
                phrase, rest, loud, behind, self.talking, prior = [], rest[:0], 0, 0, False, None
                self.said.clear()
                voiced.clear()
                continue
            if instead and instead[0]:              # the same moments, heard better
                since = min(instead[0], came - len(new) / RATE)
                stays = max(0, len(phrase) - int(np.ceil((self.at - since) * RATE / FRAME - .01))) if phrase and began < instead[0] else 0
                phrase, rest, loud, behind = phrase[:stays], rest[:0], min(loud, stays), 0
                quiet, hushed, unread, softly, cut, first_read, burst, near_at, closer = 0, 0, 0, False, 0, "", 0, -99, 0
                before.clear()
                if self.far:
                    ask_far() if phrase else self.far.drop()
            rest = np.concatenate((rest, new))
            while len(rest) >= FRAME and came > self.hung_up:
                frame, rest = rest[:FRAME], rest[FRAME:]
                at = self.at = came - len(rest) / RATE    # a late, big piece holds many frames, and he did not say them all at its end
                level = float(frame.std())      # not from zero: some microphones have a constant offset, and that is no loudness
                lately.append(level)
                near, held = sum(list(lately)[-3:]) / 3, min(list(lately)[-4:])     # held: loud for an eighth of a second, as a voice is and a bump on the desk is not
                if talks:                       # far behind the voice of this phrase somebody else goes on, or a television: that does not keep it open. Nor does a nearer one for long. With a very quiet microphone his own soft endings are below what a phrase has to begin with
                    voice = talks(frame)
                    talking = voice > (.35 if phrase else .5) and level > (max(.0007, .25 * top) if phrase else faint) and behind < BEHIND
                    behind = behind + 1 if phrase and near < .45 * top else 0          # at .6 a sentence that began a bit louder was cut in two
                    low = bool(phrase) and voice > .5 and level > max(.0007, .03 * top, 1.2 * room) and behind < SOFT and beside > .2 * top       # what was as loud before he began is the room, or a television. After somebody far softer, a soft voice behind his is that one again
                else:
                    floor = sorted(lately)[len(lately) // 8]    # even while somebody talks there are gaps, so this is the room
                    talking = level > max(.006, 2.5 * floor)
                if not phrase:
                    before.append(frame)
                    around.append(level)
                    faint = max(.0007, min(.002, 3 * usual(around))) if prior and at - prior[2] < 1 and not self.watch() else .002       # so soon after his last word it may be the next one, and softer
                    loud = loud + 1 if talking else 0
                    if loud >= 2:
                        self.talking, self.since = True, at
                        self.peak, self.spoke = near, loud
                        phrase, quiet, text, began, top, self.level, levels, closer = list(before), 0, "", at - 2 * FRAME / RATE, held, 1.0, [], 0
                        burst, near_at, over, cut = 0, -99, OVER, 0
                        room = usual(around) if len(around) > LEAD else 0.0
                        first_read = ""
                        hushed, unread, softly, beside = 0, 0, False, min((loudness for ended, loudness in voiced if began - ended < 8), default=1.0)
                        if self.names:
                            self.names.far = bool(self.far) or isinstance(model, nearby.Hears) and model.names
                            self.names.look()
                        if self.far:
                            ask_far()
                    continue
                phrase.append(frame)
                self.spoke += voice > .5 if talks else talking
                if self.far and talking and quiet >= READ:      # "Open Ku-bek": he had only paused, so all of it is sent anew. Before, the small gap handed it to the other model
                    ask_far()
                elif self.far:
                    self.far.more(frame)
                if talks and talking and len(levels) > 8 and level > 3.5 * usual(levels):
                    first = first if closer or len(phrase) - near_at < 12 else len(phrase)          # "four-teen" has a gap in it, and he is no other one after that
                    near_at, closer = len(phrase), closer + 1
                    burst = first if closer == 4 else burst
                else:
                    closer = max(0, closer - 2)
                if closer > 8:                  # somebody much closer talks now, longer than a cough: that one counts, not what was going on behind
                    phrase = phrase[max(0, first - 5):]
                    if first_read:              # these words waited for a soft ending. They were his, and are not lost over it
                        self.level = usual(levels)
                        tell(self.heard, first_read, began, at - len(phrase) * FRAME / RATE)
                    loud, text, began, top, levels, closer = closer, "", at - (len(phrase) - 4) * FRAME / RATE, 0.0, [], 0
                    burst, near_at, beside, first_read = 0, -99, 0.0, ""
                    self.spoke = loud
                    voiced.append((at, 0.0))
                    if self.far:
                        ask_far()
                top, self.peak = max(top, held), max(self.peak, near)
                if talking and not closer:
                    levels.append(level)
                softly = softly and not talking
                quiet, hushed = 0 if talking or softly and low else quiet + 1, 0 if talking or low else hushed + 1
                unread = unread + low if quiet > READ else 0
                anew += bool(first_read and talks and voice > .5 and level > .002)
                loud += talking
                if talking and loud >= SURE and levels:
                    self.level = usual(levels)
                if talking and loud == SURE:
                    tell(self.begins)
                if talking and loud in SO_FAR and self.watch() and not getattr(model, "slow", False) and time.perf_counter() + saved - at < .4:      # on a slow PC the last look took longer than he needed to go on talking: another would only make the whole sentence later. Time that was saved does not go into more looks either
                    asked = time.perf_counter()
                    tell(self.partly, words_in(np.concatenate(phrase)))
                    took = time.perf_counter() - asked
                full = self.whole and len(phrase) * FRAME > self.longest        # he talks and talks: what there is goes on its way, and the rest follows
                if full or not quiet:
                    saved += took if cut else 0
                    cut, till = len(phrase) if full else 0, at
                elif quiet == READ:
                    cut, till = len(phrase), at
                # On a slow PC more sound came in during the last reading. It comes first: if he went on, this reading would be thrown away. What is read stays the same.
                # Not with "any" language: there each reading may change the language of the next. Nor with ElevenLabs, which reads along by itself.
                # Nor behind a soft ending: that reading may find a stop of its own there, and then the phrase before it goes on its way at once
                if cut and (full or quiet == OVER or len(rest) + len(new) * sound.qsize() < FRAME or self.far or first_read or tongue.pick == "any"):       # too long for a short command: nothing, and not just its first half
                    phrase, more, cut, asked = phrase[:cut], phrase[cut:], 0, time.perf_counter()
                    calm = quiet - len(more)
                    self.sure = None
                    if self.ending and not full:
                        tell(lambda: setattr(self, "sure", float(self.ending(np.concatenate(phrase)))))
                    fits = self.whole or len(phrase) * FRAME <= self.longest
                    said = self.far.end() if self.far else None       # that one is good at long sentences as well
                    if not fits and said is None and (test := self.waited()) and test(words_in(np.concatenate(phrase)[:4 * RATE])):
                        fits = True                                   # "I'm back, can you ...": nobody else hears him now
                    mine = None
                    if self.far and tongue.pick == "any":             # only this PC tells which language that was
                        mine = words_in(np.concatenate(phrase)[:None if fits else self.longest], self.names)
                        mine = mine if fits else ""
                        if tongue.code != self.far.language:
                            self.far.speaks(tongue.code)
                            said = None                               # it was written down in the wrong one
                    self.best = said is not None
                    if self.far and self.far.trouble() != missing:
                        missing = self.far.trouble()
                        if self.tell:
                            meanwhile = "This PC listens by itself meanwhile" if want.get("spare", True) else "Local fallback is off. Type instead."
                            tell(self.tell, f"{missing}. {meanwhile}" if missing else "ElevenLabs listens again", missing and "ElevenLabs")
                    if want["use"] == "elevenlabs" and said is None and not want.get("spare", True) and not self.here():
                        # Local-only capture (hold, dictation) is independent of a service failure.
                        said = ""
                        self.best = True
                    text = clean(said) if self.best else mine if mine is not None else words_in(np.concatenate(phrase), self.names) if fits else ""
                    self.stoplike = ""
                    if fits and loud <= FEW and self.acting() and not words.is_stop(text) and (not self.best or not getattr(getattr(model, "judge", None), "slow", True)):
                        wrote = words_in(np.concatenate(phrase), self.names) if self.best else text       # only this PC's own model can be asked about the sound
                        self.stoplike = (text or vague(model) or "(like a stop)") if fits_stop(model, wrote or vague(model)) else ""
                    if (text or loud >= SURE and fits) and self.address and not self.best and not self.approving():
                        try:
                            was, (text, perhaps) = text, self.address(model, np.concatenate(phrase), text)
                            if perhaps:
                                self.perhaps = text, perhaps
                            mine = text if mine == was else mine
                        except Exception as e:                        # what was heard still counts
                            self.failed = repr(e)[:300]
                    self.vague = "" if text or self.best or not fits else vague(model)
                    if self.vague and not self.approving() and self.unsure(self.vague):
                        text, self.vague = self.vague, ""
                    if self.best and not text and fits and loud >= A_WORD and self.acting():       # ElevenLabs made nothing of it, and it may have been a stop: then this PC listens as well
                        alone = words_in(np.concatenate(phrase), self.names)
                        text, self.vague = (alone, "") if words.is_stop(alone) else ("", alone or vague(model))
                    if self.stoplike and not text:
                        self.vague = self.stoplike
                    if text and self.when and (POINTS.search(text) or tongue.has("points", text)):
                        length = len(phrase) * FRAME / RATE
                        start = till - length
                        by_it = not self.best and text == mine or not self.best and mine is None              # the model on this PC wrote this down itself, so it knows when each word was said
                        tell(self.when, self.timed(model, text, start, length, calm * FRAME / RATE) if by_it else spread(text, start + min(.2, length / 4), start + length - calm * FRAME / RATE))
                    if text and burst and calm == READ and len(phrase) - burst < 48:     # a short "stop" right on top of its own voice: read by itself as well
                        last = words_in(np.concatenate(phrase[max(0, burst - 5):]))
                        if words.quiets(last):
                            text += " " + last
                        elif last and self.apart():
                            text = last
                    if not text and self.whole and not self.far and loud >= SURE and prior and began - prior[2] < turns.JOINS and not self.approving() and not turns.settled(prior[1]):
                        text = turns.rest(prior[1], words_in(turns.joined(prior, np.concatenate(phrase), began), self.names))       # one or two words by themselves are often nothing to the model. Behind what he said before they are
                    if first_read:                          # it was read before his voice became soft, and now with what came after that
                        alone = words_in(np.concatenate(phrase[split:]), self.names) if anew > 1 and self.whole else ""
                        if alone and (not text or turns.apart(text, alone)):       # a stop, a no or a yes stays one, and nothing that was heard is lost: these are two phrases, as they would be without the wait
                            tell(self.heard, first_read, began, at - (len(phrase) - split) * FRAME / RATE)
                            phrase, text, began = phrase[split:], alone, at - (len(phrase) - split) * FRAME / RATE
                            first_read, burst, near_at, closer = "", 0, -99, 0         # these were counted from the beginning, and that is gone now
                        text = text or first_read
                    # A first read of "Yes, cancel that" can be just "Yes".
                    # Keep the phrase for another read if speech resumes.
                    over = CONFIRM if text and self.approving() and words.verdict(text) is True else OVER
                    phrase, took = phrase + more, time.perf_counter() - asked
                if self.whole and not full and quiet >= over and unread and hushed < READ and not self.watch() and not self.approving() and not turns.settled(text):
                    anew, split = 0, len(phrase) - OVER + READ
                    softly, quiet, first_read = True, hushed, text or first_read                # his voice went on, only softer, after what was read: that is read with the rest, once it is over. While the program itself talks, a soft voice behind his is its own
                    if self.far:
                        ask_far()
                    continue
                if full or quiet >= over:
                    before.clear()
                    before.extend(phrase[-(OVER - READ):] if quiet >= OVER else ())     # not in what was read: if he goes on softly, his next word began here
                    self.level = usual(levels) if levels else top       # before anybody asks how far away that was
                    if not text and (loud >= SURE or self.vague and loud >= A_WORD) and self.unheard:
                        tell(self.unheard, began, loud >= SURE)
                    said, sound_of, phrase, loud = text, phrase, [], 0
                    whose, ended = self.whose if said else None, at - quiet * FRAME / RATE
                    if said and self.whole:
                        prior = np.concatenate(sound_of), said, ended
                        self.keep(prior[0], began, ended)
                        voiced.append((ended, self.level))
                    if whose:
                        tell(whose.heard, sound_of, said, began, ended, self.level)
                    tell(*(self.heard, said, began, ended) if said else (self.nothing,))
                    self.talking = False                    # only now, so nobody finds him quiet and his words not there yet
                    if whose:
                        tell(whose.learn)
                elif len(phrase) * FRAME > 30 * RATE:       # a steady noise, not a phrase
                    phrase, loud, self.talking = [], 0, False
                    tell(self.nothing)
            if instead and instead[0] and not phrase:       # nobody in it after all: whoever waits for him to finish would wait for ever
                self.talking = False
        if phrase:                              # the model went for good in the middle of his sentence, and nobody else says that it is over. Whoever waits for him to finish would wait for ever
            tell(self.nothing)
        if self.sound is sound:
            self.talking = False
