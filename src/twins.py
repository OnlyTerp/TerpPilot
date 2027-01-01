"""Short commands that sound like something else: "undo that" is written down as "and do that", "unmute" as "on mute", "restart it" as "we start it".

The model writes what people say most, and nobody says "undo that" as often as "and do that". So the sound is asked once more: how well do the words of the command fit it, beside
those that were written? "Ticket" becomes "tick it" that way. But "undo" and "unmute" are never put in his mouth by the sound: 2 of 168 that were truly said "and mute" came out turned
round, and that could open his microphone. They stay as they were heard, and if something was just done or muted the brain hears that it may have been that: it knows what they talked about, and asks.

What sends, deletes, pays, agrees or stops is never put in his mouth here: none of it is in these lists, and lab/twins_test.py sees to that.
"""
import functools
import re

import likely
import tongue
import words

# Only these two. "And check it", "and star it", "on follow the new artist" were measured as well: 8 of 117 that were truly said came out as their opposite, and that is too many
TURNS = ("do", "mute")
FRONT = r"(?P<front>(?:(?:hey|okay|ok|no|nope|oh|ah|uh|um|ugh|oops|whoops|well|so|sorry|please|terp ?pilot|terp|wait|now|actually|just|can you|could you)[\s,.!]+)*)"
UN = r"(?P<un>and|an|a|on|in|un|on a|i|i'm|i am|um|uhm|am|one|end|en|hon|own|and i|and a)"
LOST = re.compile(rf"(?i){FRONT}(?:{UN}[\s,.-]+(?P<verb>{'|'.join(TURNS)})|(?P<ado>ado|undue))(?P<rest>\b(?!['\u2019-]).*)", re.S)
MORE = re.compile(r"(?i)\b(?:too|also|as well|instead|then|and|but|for (?:me|him|her|us|them)|like|when|if|every|a lot|to|afterwards?|after|next|once|while|until)\b(?! (?:the )?(?:last|first)\b)")         # "and do that for me", "I like it when ...": it goes on, so it was no "undo that"
WHERE = re.compile(r"(?i)\b(?P<what>(?:un)?mute (?:(?:my|the) )?(?:mic|mike|microphone|sound|audio|music|headset)|(?:start|stop|pause|resume) (?:the )?(?:recording|stream(?:ing)?)) and (?P<app>obs|discord|zoom|teams|slack|spotify|chrome|roblox|steam)\b(?=\W*$)")
# These are seldom in there. "Mute the music and Discord" is two things, and the second would be lost: it takes a sound that fits "in" better
APART = re.compile(r"(?i).*\b(?:(?:mic|mike|microphone|recording) and spotify|music and (?:discord|zoom|teams|slack))", re.S)
# Whole commands that change nothing for good, for words that are none of anybody's: "ticket", "cancel the time", "market as unread"
KNOWN = """undo that|undo it|redo that|redo it|unmute|unmute me|unmute it|mute it|mute me|mute my mic|unmute my mic|mute the music|unmute the music|mute the tab|
unmute the tab|mute the video|unmute the video|mute discord|unmute discord|mute spotify|unmute spotify|tick it|check it|pin it|pin this tab|pin this window|star it|archive it|
zip it|restore it|deselect all|deselect it|restart it|restart the timer|cancel the timer|pause the timer|resume the timer|start the timer|mark it as read|mark it as unread|mark as read|mark as unread|
replay it|replay that|minimize it|maximize it|minimize this|maximize this|camera off|captions on|captions off|zoom in|zoom out|scroll up|scroll down|
volume up|volume down|bigger|smaller|louder|quieter|slower|faster|next song|next tab|last tab|skip the ad|skip it|resume|
resume it|unpause|unpause it|bring it back|bring chrome back|bring back chrome|select all|reopen the tab|reopen it|full screen|exit full screen""".replace("\n", "").split("|")
# And what it never gives, only so that it is not taken for one of those: "keep it" is no "skip it", and "delete it" nothing but that
RIVALS = """untick it|uncheck it|unpin it|unpin this tab|unpin this window|unstar it|unarchive it|unzip it|unselect all|
keep it|take it|start it|stop it|stop that|store it|save it|save that|spend it|send it|send that|post it|post that|paste it|paste that|delete it|delete that|remove it|remove that|buy it|try it|pay it|say it|play it|play that|
close it|close that|close the tab|close all tabs|open it|open that|leave it|move it|make it|cut it|cut that|copy it|copy that|cancel it|cancel that|confirm|accept it|decline|submit it|publish it|install it|uninstall it|share it|sort it|
camera on|log in|log out|sign in|sign out|shut down|restart|next one|next time|last one|start|stop|pause|play|reply|repeat|meet me|meet the team|let me|show me|help me|tell me|call me|this window|this tab""".replace("\n", "").split("|")
OURS = {" ".join(words.clean(k)) for k in KNOWN + RIVALS}
SPOKEN = {w for k in OURS for w in k.split()} | {"un" + v for v in TURNS} | set(TURNS)
FITS = 4.5              # "mute my mic and OBS" is "in OBS" up to so much less likely
BARE = re.compile(r"(?:(?:it|that|this|me|(?:(?:my|the) )?(?:mic|mike|microphone|sound|audio|volume|music)|the last (?:one|thing|step|change)|all of (?:it|that)|what you (?:just )?did|(?:that |it )?(?:go back|(?:that|it) (?:was|is) wrong|that's wrong))(?: |$))?(?:(?:now|please|again|(?:in|on|and) (?:obs|discord|zoom|teams|slack|spotify|chrome))(?: |$))*")         # said like that it is an order and no remark: "I mute the TV during ads" is one
SURE = 16.0             # something was just done, or he had it muted. Some voices say "undo that" just as others say "and do that": up to so far apart the brain is told that it may be the other
AMID = 5.0              # he is in the middle of a sentence, or what has just happened speaks against it
SNAP, SNAPS = .34, (7.0, 3.5)        # how far a whole command may sound from what was written, and how much less likely it may be: "ticket" is nothing to say, "start it" may be meant


@functools.lru_cache(1)
def sounds():
    return likely.Sounds(KNOWN + RIVALS)


def like(new, old):
    """With the big letter and the mark at the end that the other had."""
    new = new[:1].upper() + new[1:] if old[:1].isupper() else new
    return new + re.search(r"[.!?]?\s*$", old)[0].strip() if new[-1:] not in ".!?" else new


def undone(text):
    """(the words with the "un" that was lost, its verb, what it is about), or None. "And do that" may be "undo that"."""
    before, last = "", text
    if (cut := re.match(r"(?s)(.*[.!?]\s+)(\S.*)", text)) and not words.has_order(cut[1]) and "?" not in cut[1]:
        before, last = cut[1], cut[2]           # "That's not right. And do it." But "Open the settings. And check it." is what it says
    m = LOST.fullmatch(last)
    if not m or len(words.clean(m["rest"])) > 6 or m["rest"].startswith(","):
        return None
    un, verb = (m["un"] or "ado").lower(), (m["verb"] or "do").lower()
    odd = un not in ("and", "i", "i'm", "i am", "in", "one", "um", "uhm")
    if MORE.search(m["rest"]) and not odd:
        return None
    if not odd and verb == "mute" and not BARE.fullmatch(" ".join(words.clean(m["rest"]))):
        return None
    said = "un" + verb
    return f"{before}{m['front']}{said if m['front'] else said.capitalize()}{m['rest']}", verb, " ".join(words.clean(m["rest"]))


def known(text):
    """The commands that sound like these words, when they are no command themselves, the nearest first."""
    import reflex
    said = " ".join(words.clean(text))
    if not 0 < len(said.split()) < 6 or said in OURS or re.sub(r" (?:that|this)$", " it", said) in OURS or re.match(r"(?:i|i'm|we|we're|you|you're|he|she|they)\b", said) or words.QUESTION.match(said) or words.only_answer(text) or words.is_stop(text) or words.says_no(text) or words.mode(text) or reflex.shaped(text):
        return []
    far, every = sounds().near(likely.sound(said)), KNOWN + RIVALS
    near = [every[i] for i in far.argsort()[:5] if far[i] < SNAP and not (said.split()[0] in ("and", "an", "a", "on", "i") and "un" + every[i] in OURS)]        # something was said before it: "and pen this tab" is no "pin this tab"
    return near if any(k in KNOWN and not turned(k, said) for k in near) else []


def turned(command, said):
    """Is it the opposite of what was plainly written? "Select all" is no better hearing of "deselect all"."""
    return set(said.split()) <= SPOKEN and words.opposite(words.clean(command), said.split())


def mend(text, judge=None, state=lambda verb, what: None, doubt=lambda text, new: None):
    """The command he said, or the words as they are. judge: the speech model that has just heard them, see likely.Judge.
    state("mute", "my mic"): SURE or AMID, by what has just happened, or None. doubt: is told the words that stay as they are, and what they may have been."""
    if not text or tongue.code != "en" or len(text) > 90:
        return text
    weigh = (lambda said: judge.weigh(said.split())[0]) if judge else None
    if place := WHERE.search(text):
        inside = f"{text[:place.start('app')].rstrip()[:-3]}in {text[place.start('app'):]}"
        apart = APART.fullmatch(place[0])
        text = inside if not weigh and not apart or weigh and weigh(inside) > weigh(text) - (0 if apart else FITS) else text
    if found := undone(text):
        new, verb, what = found
        if state(verb, what) == SURE and not (verb == "do" and "again" in what) and (not weigh or weigh(text) - weigh(new) < SURE):
            doubt(text, new)                    # never turned here: a few in a hundred that were truly said sound like it, and the brain knows what they talked about
        return text
    if weigh and not LOST.fullmatch(text) and (near := known(text)):
        own, tries = weigh(text), sorted(((weigh(like(k, text)), k) for k in near), reverse=True)
        best, new = tries[0]
        close = [k for w, k in tries[1:] if best - w < (3 if words.opposite(words.clean(k), words.clean(new)) else 1 if k in RIVALS else 0)]
        if new in KNOWN and best > own - SNAPS[words.has_order(text)] and not close and not turned(new, " ".join(words.clean(text))):
            if m := re.fullmatch(r"un(do|mute)\b ?(.*)", new):
                if state(m[1], m[2]) == SURE:
                    doubt(text, like(new, text))
                return text
            return like(new, text)
    return text
