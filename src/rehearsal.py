"""The first two minutes: a made-up chat in which somebody new talks to TerpPilot exactly as he will later, and sees it work.

    TEXT      every word of it, what stands there and what is said, in one place
    Lesson    the chat and what he has done in it. Only rules: no window, no model, no clock
    Room      the open window. While it is open, all he says and types goes to the lesson and to nothing else

The words mean here what they mean everywhere: yes, no and stop are judged by the same rules (words.py), the card is made by the same code (effects.py) and stands in the same bar.
Nothing is sent and nothing is kept, not even in the log of the call. After the last step what he says is real again, and the window says so. See ui/practice.html for how it looks.
"""
import re
import secrets
import threading
import time

import effects
import reflex
import silent
import words

NAME = "Sam"
HEARD = [NAME, f"hello {NAME}"]              # as with the names on a real window, the ears know which ones can come
TEXT = dict(
    title="TerpPilot practice", name="Practice", safe="Nothing here is real.",
    friend=NAME, send="Send", empty=f"Message to {NAME}", talk=f"Practice chat with {NAME}, who is made up", sent="Sent", reply="Hey! There you are.",
    type="Type instead", again="Practise once more", heard="You said", real="Practice is over. What you say now is real. Say one of these, or click it:",
    did=["Talked", "Corrected", "Approved", "Stopped"],
    # He scrolls up through these: (is it his own, what it says)
    old=[(0, "Happy new year!"), (1, "You too! Any plans?"), (0, "Learn to cook one good soup."), (1, "Just one?"), (0, "One good one."), (1, "Fair."), (0, "Did you find your keys?"), (1, "In the fridge. Do not ask."), (0, "I have to ask."), (1, "I was carrying milk."),
         (0, "The new bakery is open."), (1, "Is it good?"), (0, "The rolls are."), (1, "I will be there at eight."), (0, "It opens at nine."), (1, "Then nine."), (0, "Can you water my plants next week?"), (1, "Sure. All of them?"), (0, "All four."), (1, "There were six."),
         (0, "There were."), (1, "I will be careful."), (0, "Thank you!"), (1, "The tall one looks happier now."), (0, "It likes you."), (1, "It likes water."), (0, "The soup is getting better."), (1, "Can I try it?"), (0, "Give it one more week."), (1, "That good?"),
         (0, "Not yet."), (0, "Train is late again."), (1, "Mine too."), (0, "Are you there?")],
    # For each step: what stands over the sentence, the sentence, and the same for somebody who types. A sentence in quotes is one to say
    steps=dict(
        talk=dict(lead="The bar down there is TerpPilot.", say="Press Talk", note="Then just talk to it."),
        write=dict(lead="It is listening. Say", say="\u201cwrite hello there\u201d", typed="Type this, then press Enter"),
        fix=dict(lead="Changed your mind? Say", say=f"\u201cno, make that hello {NAME}\u201d", typed="Changed your mind? Type"),
        send=dict(lead="Now say", say="\u201csend it\u201d", typed="Now type"),
        yes=dict(lead="It asks before it sends. Say", say="\u201cyes\u201d", typed="It asks before it sends. Press", press="Alt + Y", typed_note="Or click Send on the card."),
        scroll=dict(lead=f"{NAME} got it. Now say", say="\u201ckeep scrolling up\u201d", typed=f"{NAME} got it. Now type"),
        stop=dict(lead="You can always stop it. Say", say="\u201cstop\u201d", typed="You can always stop it. Type"),
        real=dict(lead="Practice waits.", say="This one is real", note="Read the question on the bar, then click your answer."),
        over=dict(lead="", say="That is how it works")),
    key="Or press {}.", alone="Say",
    # Why nothing happened, or what did
    unknown="Try the words above.", after="That works once practice is over.", more="Go on.", nothing="There is nothing to stop yet.", empty_box="Write something first.", left="Nothing was sent.", told="Say yes or no.", told_typed="Press Alt + Y for yes, or Alt + N for no.",
    how="That one needs your AI. Here, say the new words.", once="Say \u201ckeep\u201d too, and it goes on by itself.", top="That was all of it. Say it again, then stop it.",
    mute="I hear nothing. Is your microphone on?", quiet="I do not hear you yet. Speak a little louder, or type.", mumble="I hear sound, but no words. Come a little closer.", slow="Take your time. You can type it too.",
    # What stands on the bar
    wrote="Wrote \u201c{}\u201d", changed="Changed it to \u201c{}\u201d", went=f"Sent to {NAME}", scrolls="Scrolling up", stopped="Stopped",
    failed="Practice could not open. Try again, or run install.cmd -Keep", busy="Close practice first")

OPEN = re.compile(r"(?:(?:please|can we|can you|i want to|i'd like to|i would like to|hey|ok|okay) )*(?:(?:let me|let us|let's|can i|could i) practi[sc]e|(?:open|start|show me|begin) (?:the )?practi[sc]e(?: window| mode)?|practi[sc]e(?: mode| once more| again))(?: (?:again|once more|please|now))*")
CLOSE = re.compile(r"(?:(?:please|ok|okay|no) )*(?:(?:close|skip|end|quit|leave|exit|stop|finish|cancel)(?: (?:the|this))? (?:practi[sc](?:e|ing)(?: window| mode)?|lesson|window)|(?:i'm|i am) done(?: practi[sc]ing)?|(?:skip|close)(?: (?:it|this))?)(?: (?:please|now|thanks|thank you))*")
AGAIN = re.compile(r"(?:start (?:over|again)|restart|(?:once more |again )?from the (?:start|beginning))(?: please)?")
CALLED = re.compile(r"(?i)^\W*(?:(?:hey|hi|ok|okay)\W+)?(?:terp ?pilot|terp)\b[\s,.!:]*(?=\w)")
WRITE = re.compile(r"(?is)^\W*(?:(?:please|can you|could you|and|now|okay|ok|just|say|then)\W+)*(?:write|type|say)(?: down)?\W+(.+)$")
NO = r"(?:(?:no|nope|nah|oh|wait|sorry|actually|well|um|uh|and|please|okay|ok|yes|instead)\W+)*"
CHANGE = re.compile(rf"(?is)^\W*{NO}(?:(?:make|change|turn|switch) (?:that|it|this)(?:\W+(?:to|into|say))?|i meant?|(?:write|type|say)(?: instead)?|replace (?:it|that) with|rather)\W+(.+)$")
RATHER = re.compile(r"(?is)^\W*(?:(?:no|nope|sorry|wait|actually)\W+)+(?!\W*(?:(?:no|nope|sorry|wait|actually)\W+)*(?:don['\u2019]t|do not|not|never|leave|keep|stop|cancel|thanks|thank|send|write|wait)\b)(.+)$")
HOW = re.compile(r"(?:(?:a (?:bit|little)|much) )?(?:(?:more|less) \w+|shorter|longer|nicer|kinder|friendlier|warmer|politer|funnier|simpler|better|sound .+)")
SEND = re.compile(r"(?:(?:please|ok|okay|now|no|wait|actually|yes|yeah|and|then|good|great|perfect|just|you can) )*(?:send|submit)(?: (?:it|that|this|(?:the|that|this|my) message|message))?(?: (?:off|now|please|to (?:sam|him|her)|terp))*")
AND_SEND = re.compile(r"(?is)^(.+?)\W+(?:and )?(?:then )?send (?:it|that)\W*$")
ONCE = re.compile(r"(?:please )?(?:scroll|go|move)(?: (?:up|down|back|a bit|a little|further|more))*")
# He takes a breath behind these: what comes next belongs to them
BEGUN = re.compile(r"(?:(?:no|nope|wait|um|uh|oh|sorry|actually|well|ok|okay|and|please) ?)+|(?:(?:no|wait|sorry|actually) )*(?:make|change|turn) (?:that|it)(?: to| into)?|(?:please |say )?(?:write|type)(?: down)?")
BREATH = 4              # seconds


def command(text):
    """Does he want to practise?"""
    return "open" if OPEN.fullmatch(reflex.plain(text)) else None


def meant(text):
    """What he said, where the ears wrote down another word that sounds just the same: "Right hello there", "make the hello Sam", "high Sam". It is shown to him, and "right" would look as if nobody had listened."""
    text = text.strip(" \"\u201c\u201d")          # whoever types may take the quotation marks along
    text = re.sub(r"(?i)^(\W*(?:say\W+)?)(r)i(?:ght|te)\b(?=\W+\w)", lambda m: m[1] + ("W" if m[2] == "R" else "w") + "rite", words.names(text).strip())
    text = re.sub(r"(?i)\b(make) (?:the|them|at|dad)(?=\W+(?:hello|hi|hey)\b)", r"\1 that", text)
    return re.sub(rf"(?i)\b(h)igh(?=\W+{NAME}\b)", r"\1i", text)


def tidy(text):
    """As he would have written it: "hi Sam." is "Hi Sam"."""
    text = " ".join(text.split()).strip(" \"\u201c\u201d,;:-")[:200]
    if text.endswith(".") and not re.search(r"[.!?].", text):
        text = text[:-1]
    return text[:1].upper() + text[1:]


class Lesson:
    """hear() gives what came of his words: wrote, changed, asks, sent, left, scrolls, stopped, again, close, more if he is not done yet, or nothing. `note` says why, if it was nothing."""

    def __init__(self):
        self.draft, self.sent, self.note = "", [], ""
        self.card = self.rolling = False
        self.did = set()

    @property
    def step(self):
        """The first thing that he has not done yet. In whatever order he does them, all four are asked for once."""
        if self.card or self.rolling:
            return "yes" if self.card else "stop"
        if "corrected" not in self.did:
            return "fix" if self.draft else "write"
        if "approved" not in self.did:
            return "send" if self.draft else "write"
        return "over" if "stopped" in self.did else "scroll"

    def ask(self):
        self.card = True
        return "asks"

    def put(self, text, act):
        act = "wrote" if tidy(text) == self.draft else act          # heard twice, or said again: nothing is corrected by that
        self.draft, self.card = tidy(text), False
        self.did |= {"talked", "corrected"} if act == "changed" else {"talked"}
        return act

    def hear(self, text, typed=False, late=False):
        """typed: then a yes is none, as everywhere: for that the card has its keys. late: he had begun to say it before the card was there, so it cannot be the answer to it."""
        self.note = ""
        text = CALLED.sub("", meant(text)).strip()
        said = reflex.plain(text)
        if CLOSE.fullmatch(said) or words.is_goodbye(text):
            return "close"
        if AGAIN.fullmatch(said):
            self.__init__()
            return "again"
        if words.is_stop(text) or words.called_off(text) == "":
            return self.stop()
        if self.rolling:                        # it goes on until he stops it, as it does for real
            self.note = TEXT["unknown"]
            return ""
        if not self.card and BEGUN.fullmatch(" ".join(words.clean(text))):
            self.note = TEXT["more"]
            return "more"
        new = CHANGE.match(text) or RATHER.match(text) if self.draft else None
        if new and HOW.fullmatch(reflex.plain(new[1])):
            self.note = TEXT["how"]
            return ""
        if new and tidy(new[1]):
            return self.put(new[1], "changed")
        if self.card:
            yes = words.verdict(text)
            if yes is False:
                return self.answer(False)
            if yes and not typed and not late:
                return self.answer(True)
            self.note = TEXT["told_typed" if typed else "told"]
            return ""
        if SEND.fullmatch(said):
            if self.draft:
                return self.ask()
            self.note = TEXT["empty_box"]
            return ""
        if reflex.rolls(said):
            self.rolling = True
            return "scrolls"
        if ONCE.fullmatch(said):
            self.note = TEXT["once"]
            return ""
        if m := WRITE.match(text):
            if both := AND_SEND.match(m[1]):
                self.put(both[1], "wrote")
                return self.ask()
            if tidy(m[1]):
                return self.put(m[1], "wrote")
        self.note = TEXT["after" if words.has_order(text) or reflex.shaped(said) else "unknown"]
        return ""

    def answer(self, yes):
        if not self.card:
            return ""
        self.card = False
        if not yes:
            self.note = TEXT["left"]
            return "left"
        self.did.add("approved")
        self.sent, self.draft = [*self.sent, self.draft], ""
        return "sent"

    def stop(self):
        if self.card:
            return self.answer(False)
        if not self.rolling:
            self.note = TEXT["nothing"]
            return ""
        self.rolling = False
        self.did.add("stopped")
        return "stopped"


class Room:
    """The window, and the door in front of everything else. app.py asks takes() before it does anything with his words."""
    COMES, GRACE, MUTE, QUIET, MUMBLE, SLOW = 12, .5, 6, 15, 6, 25           # seconds: until the window has to be there; what he says right behind his last word here is still for here; not one bit of sound, as from a microphone that is off; nothing as loud as a voice; with sound and no words; without a word

    def __init__(self, host, three=lambda: [], over=lambda: None):
        """three: what he could try for real. over: is told when practice is closed."""
        self.host, self.s, self.three, self.over = host, host.s, three, over
        self.lock = threading.RLock()
        self.on, self.shown = False, False      # on: his words belong here. shown: is the window there, also once practice is over
        self.lesson, self.until, self.tries = Lesson(), -1.0, []
        self.hand = self.real = self.live = False
        self.trouble, self.key, self.of, self.asked = "", "", "", 0.0
        self.last, self.heard, self.good, self.n = 0.0, "", False, 0
        self.began, self.gone, self.came = 0.0, 0.0, False          # when the voice service began to write; when the window is given up; was it ever there
        self.cards, self.line, self.was, self.thread, self.ended, self.piece = set(), "", "", None, 0.0, ("", 0.0)

    # ---- the door ---------------------------------------------------------
    def takes(self, text, began=None, ended=None, typed=False):
        """Are these words for practice? Whatever goes wrong in here, they are for nobody else."""
        with self.lock:
            if not self.on:
                return began is not None and began <= self.until
            self.s.moved = time.time()
            try:
                if command(text):
                    self.s.push(t="shell", do="open-practice")
                else:
                    self.hear(text, began, ended, typed)
            except Exception as e:
                self.s.survive("practice", e)
            return True

    def hearing(self, text, final):
        """What the voice service writes down, where this PC has no ears of its own."""
        now = time.perf_counter()
        if self.began >= 0:
            self.began = self.began or now
        if final:
            began, self.began = self.began, 0.0
            if began > 0:
                self.takes(text, began, now)

    def answers(self, yes, of):
        """A click on a card. Only the one that stands there now counts, and ours says nothing about any other question."""
        with self.lock:
            if not of or of not in self.cards:
                return False
            if self.on and of == self.of and self.lesson.card:
                self.did(self.lesson.answer(yes))
            return True

    busy = property(lambda self: self.on and (self.lesson.card or self.lesson.rolling))

    # ---- open and close ---------------------------------------------------
    def open(self):
        with self.lock:
            s = self.s
            if not self.on:
                self.on, s.room, self.lesson, self.until = True, self, Lesson(), -1.0
                self.cards, self.of, self.tries, self.line = set(), "", [], ""
                self.heard, self.good, self.trouble, self.real = "", False, "", False
                self.came, self.was = self.shown, "hush" if s.mode == "hush" else ""
                self.last, self.gone = time.perf_counter(), 0.0 if self.shown else time.perf_counter() + self.COMES
                self.hand, self.live = s.voice.kind == "none" or silent.on, s.state == "live"
                self.began = -1.0 if s.turn else 0.0        # what the voice service is still writing down is how he asked for this
                s.no_head()
                s.discard_piece()
                self.quiet(True)
                self.show()
                self.hint()
                if not self.thread or not self.thread.is_alive():
                    self.thread = threading.Thread(target=self.watch, daemon=True)
                    self.thread.start()
                if self.shown and self.hand:
                    self.box()
            s.push(t="shell", do="open-practice")

    def quiet(self, on):
        """The voice hears nothing of practice, and says nothing in it."""
        if on != (self.s.mode == "practice"):
            self.s.set_mode("practice" if on else self.was)

    def finish(self):
        """All done: from here on his words are real. The window stays with three of them, until he uses one."""
        self.on, self.until, self.ended = False, time.perf_counter() + self.GRACE, time.time()
        self.quiet(False)
        self.over()

    def close(self, window=True):
        with self.lock:
            was, self.on = self.on, False
            if was:
                self.until = time.perf_counter() + self.GRACE
                if self.lesson.card:
                    self.bar(t="held", yes=False, gone=False)
                self.lesson = Lesson()
                self.piece = ("", 0.0)
                self.quiet(False)
                self.over()
            self.shown = False
            if window:
                self.s.push(t="shell", do="close-practice")

    def there(self, on, key=""):
        """The window has come, or has gone. A page that starts anew is back within a moment."""
        with self.lock:
            self.shown, self.key, self.gone = on, key or self.key, 0.0 if on else time.perf_counter() + 2
            if on:
                self.came = True
                self.show()
                if self.on and self.hand:
                    self.box()

    def stop(self):
        """Stop on the bar, or Escape twice."""
        with self.lock:
            if self.busy:
                self.did(self.lesson.stop())

    # ---- what he says -----------------------------------------------------
    def hear(self, text, began, ended, typed):
        now = time.perf_counter()
        self.last, self.trouble, self.hand = now, "", typed
        if self.real and not (self.busy and words.is_stop(text) or CLOSE.fullmatch(reflex.plain(text))):          # he may take it for one of ours. No word of his answers it
            return
        text, began_, (earlier, until) = meant(text), began or now, self.piece
        if earlier and began_ - until < BREATH and not self.lesson.card:
            text = f"{earlier.rstrip(' .,;:')}{',' if earlier.casefold().startswith(('no', 'wait', 'sorry')) and len(earlier.split()) == 1 else ''} {text[:1].lower() + text[1:]}"
        self.bar(t="heard", text=text, final=True)
        act = self.lesson.hear(text, typed, late=not typed and (began is None or began <= self.asked))
        self.piece = (text, ended or now) if act == "more" else ("", 0.0)
        self.did(act, text, round(1000 * max(0, now - (ended or now))))

    def did(self, act, text="", ms=None):
        """What came of it, on the real bar and in the window. Without words it was a click or a key."""
        now = time.perf_counter()
        ms = round(1000 * (now - self.last)) if ms is None else ms
        one, wrote = self.lesson, act in ("wrote", "changed")
        if act == "close":
            return self.close()
        if act == "stopped":                    # that waits for nothing else
            self.s.push(t="practice", halt=True)
        if self.of and not one.card:
            self.of = ""
            self.bar(t="held", yes=act == "sent")
        self.line = line = TEXT[act].format(one.draft) if wrote else dict(sent=TEXT["went"], stopped=TEXT["stopped"], scrolls=TEXT["scrolls"]).get(act, "")
        self.last = now
        if one.step == "over":                  # before the bar says how it ended, or it would clear that away
            self.finish()
        if act == "scrolls":
            self.bar(t="working", text=text)
            self.bar(t="step", text=line)
        elif line:
            self.bar(t="result", practice=True, status="stopped" if act == "stopped" else "done", text=line if act == "stopped" else "Done: " + line, ms=ms)
        if act == "sent":                       # looking at the window in front can take a moment, and nobody waits for it
            threading.Thread(target=self.ahead, daemon=True).start()
        self.show(text.rstrip("."), bool(act) and act not in ("left", "more"))
        if act == "asks":
            self.card()
        self.hint()
        if self.on and self.hand:
            self.box()

    def ahead(self):
        some = self.three()
        with self.lock:
            self.tries = some
            if not self.on and self.shown:
                self.show()

    def card(self):
        """The same card that stands there for a real message, made by the same code. Not while a real question is open: that one comes first."""
        with self.s.showing:
            if self.s.pending:
                return
            what, row = f'{TEXT["send"]}: "{self.lesson.draft}"', dict(id=1, role="Button", label=TEXT["send"], enabled=True)
            to = dict(id=2, role="Edit", label="To", value=NAME)
            card = effects.card(what, row, [to, row], TEXT["name"], self.lesson.draft, label=TEXT["send"])
            self.of = secrets.token_hex(8)
            self.cards.add(self.of)
            self.bar(**{k: v for k, v in card.items() if v}, t="hold", item="", of=self.of)
            self.asked = time.perf_counter()

    # ---- the bar and the window -------------------------------------------
    def bar(self, **m):
        self.s.push(t="practice bar", m=m)

    def box(self):
        """He types, so the box on the bar opens again once what he wrote is done, or the card gets the keyboard."""
        def again(n=self.n):
            with self.lock:
                if self.on and self.hand and n == self.n:
                    self.bar(t="write", on=True)
        t = threading.Timer(.7, again)
        t.daemon = True
        t.start()

    def hint(self):
        if self.on:
            self.bar(t="tip", text=self.words()["say"].strip("\u201c\u201d"))

    def words(self):
        """What stands in the window now."""
        step = "real" if self.real else self.lesson.step
        if step != "real" and not self.live and not self.hand and self.on:
            step = "talk"
        text = TEXT["steps"][step]
        typed = self.hand and "typed" in text
        note = step != "real" and (self.lesson.note or TEXT.get(self.trouble, "")) or text.get("typed_note" if typed else "note", "")
        if step == "talk" and self.key and not self.lesson.note:
            note = TEXT["key"].format(self.key)
        return dict(step=step, lead=text["typed"] if typed else text["lead"] if self.trouble != "mute" else TEXT["alone"], say=text.get("press", text["say"]) if typed else text["say"], note=note)

    def show(self, heard="", good=False):
        import access          # only the window needs the display settings
        if heard:
            self.n, self.heard, self.good = self.n + 1, heard, good
        one, now = self.lesson, self.words()
        self.s.push(t="practice", words=TEXT, **now, n=self.n, heard=self.heard, good=self.good, did=self.line, draft=one.draft, sent=one.sent, rolling=one.rolling,
                    type=self.on and not self.hand and not self.real, deaf=self.trouble in ("mute", "quiet", "mumble"), three=self.tries, size=access.wants["size"], contrast=access.wants["contrast"])

    def clicked(self, d):
        """What the window itself asks for."""
        with self.lock:
            kind, s = d.get("t"), self.s
            if kind == "hand" and self.on:
                self.hand, self.trouble, self.last = True, "", time.perf_counter()
                self.show()
                self.hint()
                self.bar(t="write", on=True)
            elif kind == "esc":
                self.did(self.lesson.stop()) if self.busy else self.close()
            elif kind == "top" and self.on and self.lesson.rolling:
                self.lesson.rolling, self.lesson.note = False, TEXT["top"]
                self.bar(t="result", practice=True, status="done", text="Done: " + TEXT["scrolls"], ms=round(1000 * (time.perf_counter() - self.last)))
                self.show()
            elif kind == "bye":
                self.close(False)
            elif kind == "again" and not self.on:
                self.open()
            elif kind == "try" and not self.on and type(n := d.get("n")) is int and 0 <= n < len(self.tries):
                text = self.tries[n]
                self.close()
                threading.Thread(target=s.written, args=(text,), daemon=True).start()

    # ---- while it is open -------------------------------------------------
    def watch(self):
        while True:
            time.sleep(.1)
            with self.lock:
                try:
                    if not self.look():
                        return
                except Exception as e:
                    self.s.survive("practice", e)

    def look(self):
        """Ten times a second. False once there is no window any more."""
        s, now = self.s, time.perf_counter()
        if self.gone and now > self.gone:
            self.close()
            if not self.came:
                s.push(t="note", text=TEXT["failed"])
            return False
        if not self.on:
            if self.shown and (s.active or s.outcome and s.outcome[0] > self.ended):        # it does something real, and the window would stand before it
                self.close()
            return self.shown or bool(self.gone)
        live, real, was = s.state == "live", bool(s.pending), (self.live, self.real, self.hand, self.trouble)
        if live and not self.live:
            self.last = now
        self.live, self.real = live, real
        if live and s.mode != "practice":       # a call that has just begun knows nothing of it yet
            self.quiet(True)
        self.hand = self.hand or s.drafting
        self.trouble = self.wrong(now) if live and not (self.hand or real) else ""
        if was != (self.live, self.real, self.hand, self.trouble):
            self.lesson.note = "" if self.trouble else self.lesson.note
            self.show()
            self.hint()
            if was[1] and not real and self.lesson.card:        # the real one is answered, so ours stands there again
                self.card()
        return True

    def wrong(self, now):
        """Why nothing comes of what he says, if that is so."""
        heard, since = self.s.heard_from, now - self.last
        if self.lesson.rolling:
            return ""
        health = getattr(self.s.listening, "health", None)         # a quiet room is never that quiet, and whoever still reads is not told that his microphone is off
        if health and time.monotonic() - max(health.nonzero, self.s.opened) > self.MUTE:
            return "mute"
        if not heard and since > self.QUIET:
            return "quiet"
        if heard > self.last and now - heard > self.MUMBLE:
            return "mumble"
        return "slow" if since > self.SLOW else ""
