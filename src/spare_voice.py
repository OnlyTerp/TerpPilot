"""When the live voice cannot be had, a call is talked with this PC's own voice and heard by its own ears.

Looked at once, beside the call that is being opened: does nothing answer at chatgpt.com, or does ChatGPT say that the plan's voice is used up? Then this one call runs as every call does with
[voice] use = "local", by the same code, so who may say yes is as strict as there. When it ends everything is put back, and the next call tries the live voice first.
Nothing changes in the middle of a call. Nothing is downloaded: without a speech model on this PC it says so. Less goes out than before, never more: nothing to OpenAI's voice, and the ears are
those he chose. [voice] spare = false in data/setup.toml switches it off.
"""
import threading
import time

import access
import chatgpt
import door
import line
import parts
import speech
import voice
import whynot

AWAY, USED, NEW = "ChatGPT cannot be reached", "Your plan's live voice is used up for now", "You are not signed in to ChatGPT yet"
LOOK, EARS, OFTEN = 1, .5, 1800      # seconds for reachability, local ears and repeating the spoken explanation


def there():
    return line.reaches(*parts.VOICE[1:], LOOK)


SLOW = "The live voice has not answered"


def prepare(live):
    """A warm connection holds the call lock. Let Talk take it back even if the service stalls."""
    if getattr(live, "kind", "") != "chatgpt":
        return live.connect()
    done = threading.Event()
    def limit():
        if not done.wait(LOOK):
            while not done.is_set():
                live.give_up(SLOW)
                done.wait(.05)
    threading.Thread(target=limit, daemon=True).start()
    try:
        live.connect()
    except RuntimeError:
        live.leave()
        raise
    finally:
        done.set()


def why(e, away=False):
    """A refusal and a network failure are different even when the same local voice can help."""
    if str(e) == chatgpt.BILLED:
        return ""
    if chatgpt.signed_out(e):
        return NEW
    if voice.used_up(e):
        back = whynot.when(str(e))
        reason = USED if whynot.kind(str(e)) == "limit" else "ChatGPT is limiting the live voice right now"
        return reason + (f". It resets {back}" if back else "")
    if whynot.kind(str(e)) in ("broken", "busy", "certificate", "late"):
        return voice.plainly(e).rstrip(".")
    if away:
        return AWAY
    if SLOW in str(e) or "did not answer" in str(e) or "no answer" in str(e):
        return SLOW
    return "" if there() else AWAY


def lacks(ears):
    """What this PC has not got to hear a whole call by itself, or nothing."""
    if ears.want["use"] == "off":
        return "this PC's ears are off in the settings"
    if not ears.up.wait(EARS):
        return "this PC's ears are still starting"
    return "" if ears.model else "this PC has no speech model that works"


def whole(s):
    """What makes ears that only wait for short commands into ears that hear everything: the same as in Session.new_ears, without loading the model again."""
    ears = s.ears
    def heard(text, began, ended):
        s.turn_here(text, began, ended, capture=s.voice_capture(ears))
    return dict(heard=heard, whole=True, longest=28 * 16000, begins=s.begins, nothing=s.nothing, watch=lambda: s.speaking and not s.far(), partly=s.partly, waited=lambda: None)


class Look:
    """Whether ChatGPT is there, looked up beside the call that is being opened, so an ordinary one waits for nothing. If nobody is there, that call is given up at once."""

    def __init__(self, s):
        self.s, self.voice, self.away, self.no, self.found, self.over = s, s.voice, False, "", threading.Event(), threading.Event()
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        deadline = time.monotonic() + LOOK
        try:
            self.away = not there()
            if self.away and parts.now()["voice"].get("spare", True) and not self.over.is_set() and (no := lacks(self.s.ears)):
                self.no = no
                if not self.over.is_set():
                    self.s.push(t="note", text=short(AWAY, no))         # the live voice is tried all the same: this look may be wrong, and there is nothing to lose
        finally:
            self.found.set()
        if not self.away and self.over.wait(max(0, deadline - time.monotonic())):
            return
        while not self.over.wait(.05):            # connecting anew is several questions, one after the other
            self.voice.give_up(AWAY if self.away else SLOW)


def start(s, live):
    """Opens the call: with live(), or with this PC's own voice where that one cannot be had."""
    if s.alone or getattr(s.voice, "kind", "") != "chatgpt":
        return live()
    enabled = parts.now()["voice"].get("spare", True)
    if enabled and (short_ := getattr(s, "limited", None)) and short_.fix == "chatgpt" and not lacks(s.ears):
        take(s, NEW)
        try:
            return s.voice.start("here")
        except BaseException:
            over(s)
            raise
    look, reason = Look(s), ""
    try:
        if enabled and getattr(s, "missed", False) and look.found.wait(LOOK + EARS) and look.away and not look.no:
            reason = AWAY
        else:
            answer = live()
            s.missed = False
            return answer
    except RuntimeError as e:
        look.found.wait(LOOK + EARS + 1)
        reason = why(e, look.away)
        if not reason:
            raise
        if look.away or reason == SLOW:
            look.over.set()
            s.voice.leave()                     # a late call must not open in the background
        if not enabled:
            raise RuntimeError(short(reason, "local fallback is off")) from None
        if no := look.no or lacks(s.ears):
            raise RuntimeError(short(reason, no)) from e
        s.log("note", text=f"no live voice: {reason}")
    finally:
        look.over.set()
    s.missed = reason == AWAY
    try:
        take(s, reason)
        return s.voice.start("here")
    except BaseException:
        over(s)                                 # no call, so nobody else would put it back
        raise


def short(reason, no):
    return f"{reason}, and {no}. Type to me instead."


def take(s, reason):
    """This PC's own voice and ears, for one call."""
    want, had = parts.now()["voice"], getattr(s, "understudy", None)
    if not had or had[0] != want:
        had and had[1].close()
        s.understudy = had = want, speech.LocalVoice(s.on_voice, s.push, want)          # kept: a natural voice takes a moment to load
    live, mine, ears = s.voice, had[1], whole(s)
    s.instead = dict(live=live, on_event=live.on_event, ears=s.ears, were={k: getattr(s.ears, k) for k in ears}, why=reason)
    live.on_event = lambda *_: None             # nothing it still says is his, and its goodbye is not the end of this call
    mine.about = getattr(live, "about", "")
    for k, v in ears.items():
        setattr(s.ears, k, v)
    s.voice, s.alone = mine, True
    if p := s.pending:                          # asked in the call that dropped, and asked again in this one: as strict as if it had begun here
        p["full"] = bool(p.get("full") or door.ask(s.host, "narrate", "on") and not access.reads())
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
