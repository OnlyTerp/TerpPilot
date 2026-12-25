"""When the live voice cannot be had, a call is talked with this PC's own voice and heard by its own ears.

Looked at once, as a call begins: does nothing answer at chatgpt.com, or does ChatGPT say that the plan's voice is used up? Then this one call runs as every call does with
[voice] use = "local", by the same code, so who may say yes is as strict as there. When it ends everything is put back, and the next call tries the live voice first.
Nothing changes in the middle of a call. Nothing is downloaded: without a speech model on this PC it says so. Less goes out than before, never more: nothing to OpenAI's voice, and the ears are
those he chose. [voice] spare = false in data/setup.toml switches it off.
"""
import threading
import time

import access
import chatgpt
import line
import parts
import speech
import voice

AWAY, USED = "ChatGPT cannot be reached", "Your plan's live voice is used up for now"
LOOK, EARS, OFTEN = 3, 3, 1800      # seconds: to look whether it is there (the window gives up on a call after 8), to wait for ears that are still starting, and in which it says only once out loud why it sounds different


def there():
    return line.reaches(*parts.VOICE[1:], LOOK)


def why(e):
    """Is this error one that the PC's own voice helps against? Signed out is none: that he can put right with a click, and he should know."""
    if chatgpt.signed_out(e) or str(e) == chatgpt.BILLED:
        return ""
    return USED if voice.used_up(e) else "" if there() else AWAY


def lacks(ears):
    """What this PC has not got to hear a whole call by itself, or nothing."""
    if ears.want["use"] == "off":
        return "this PC's ears are off in the settings"
    if not ears.up.wait(EARS):
        return "this PC's ears are still starting"
    return "" if ears.model else "this PC has no speech model that works"


def whole(s):
    """What makes ears that only wait for short commands into ears that hear everything: the same as in Session.new_ears, without loading the model again."""
    return dict(heard=s.turn_here, whole=True, longest=28 * 16000, begins=s.begins, nothing=s.nothing, watch=lambda: s.speaking and not s.far(), partly=s.partly, waited=lambda: None)


def start(s, live):
    """Opens the call: with live(), or with this PC's own voice where that one cannot be had."""
    if s.alone or getattr(s.voice, "kind", "") != "chatgpt" or parts.now()["voice"].get("spare") is False:
        return live()
    no, reason = "", "" if there() else AWAY
    if reason and (no := lacks(s.ears)):
        s.push(t="note", text=short(reason, no))         # the live voice is tried all the same: this look may be wrong, and there is nothing to lose
    if not reason or no:
        try:
            return live()
        except RuntimeError as e:
            reason = why(e)
            if not reason:
                raise
            if no := no or lacks(s.ears):
                raise RuntimeError(short(reason, no)) from e
            s.log("note", text=f"no live voice: {e}"[:300])
    take(s, reason)
    return s.voice.start("here")


def short(reason, no):
    return f"{reason}, and {no}. Type to me instead."


def take(s, reason):
    """This PC's own voice and ears, for one call."""
    want, had = parts.now()["voice"], getattr(s, "understudy", None)
    if not had or had[0] != want:
        s.understudy = had = want, speech.LocalVoice(s.on_voice, s.push, want)          # kept: a natural voice takes a moment to load
    live, mine, ears = s.voice, had[1], whole(s)
    s.instead = dict(live=live, on_event=live.on_event, ears=s.ears, were={k: getattr(s.ears, k) for k in ears}, why=reason)
    live.on_event = lambda *_: None             # nothing it still says is his, and its goodbye is not the end of this call
    mine.about = getattr(live, "about", "")
    for k, v in ears.items():
        setattr(s.ears, k, v)
    s.voice, s.alone = mine, True
    if p := s.pending:                          # asked in the call that dropped, and asked again in this one: as strict as if it had begun here
        p["full"] = bool(p.get("full") or s.narrate and s.narrate.on() and not access.reads())
    s.log("note", text=f"{reason}: this call runs on this PC's own voice and ears")


def over(s):
    """The call has ended: everything as it was. The next one asks for the live voice again."""
    was, s.instead = s.instead, None
    if was:
        was["live"].on_event, was["live"].about = was["on_event"], s.voice.about         # what it knows about itself may have changed meanwhile
        s.voice, s.alone = was["live"], False
        for k, v in was["were"].items():
            setattr(was["ears"], k, v)


def tell(s):
    """Says why it sounds different, once the window has the call. Out loud only now and then: somebody who holds the key for each sentence would hear it every time."""
    now = s.instead
    if not now:
        return

    def say():
        time.sleep(.4)
        if s.instead is not now or s.state != "live":
            return
        if s.ears.talking or time.monotonic() - getattr(s, "told_spare", -OFTEN) < OFTEN:
            return s.push(t="note", text="This PC's own voice, for this call")
        s.told_spare = time.monotonic()
        s.speak(f"{now['why']}, so this call uses this PC's own voice.")
    threading.Thread(target=say, daemon=True).start()
