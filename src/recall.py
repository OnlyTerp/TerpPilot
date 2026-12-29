"""What he asked of Hermes, OMP or T3 Code, taken back or moved to another of them before it has left.

A request is a flight from the moment it is looked at until some seconds after it went out. "No, wait" and "no, I meant Hermes" are about that flight and are
never a request for the brain. The flight's lock decides which was first, his words or the message: never both."""
import difflib
import re
import threading
import time

import addressed
import mends
import words

APPS = "hermes", "omp", "t3"
LISTEN = 4.0            # seconds a message waits at most while he is talking
LATELY = 20.0           # so long after it went out "no, wait" is still about it
NAMED = 60.0            # and "not Hermes, OMP", which can be about nothing else
AGAIN = 8.0             # so long after he took it back he may still say who should get it
SOON = 1.2              # he may go on after "No, wait": the answer comes when he does not
OFFER = 30.0            # seconds "Should Hermes get it as well?" is open

_TELL = re.compile(r"(?i)\W*(?:(?:oh|um|uh|ah|please|okay|ok|sorry|no|nope|wait|actually|just|bitte|nein|non|não|nao)\W+)*(?:"
                   r"(?:do not|don'?t|don’t) (?:send|do|submit) (?:it|that|this)(?: (?:yet|now|please))?|not yet|take (?:it|that) back|"
                   r"(?:schick|sende?) (?:es|das|sie) (?:noch )?nicht(?: ab)?|noch nicht|doch nicht|lieber nicht|"
                   r"no l[oa] (?:env[ií]es|mandes)|todav[ií]a no|mejor no|"
                   r"ne l['’ ]?(?:envoie|envoyez) pas|pas encore|finalement non|"
                   r"n[ãa]o (?:o |a )?(?:envi[ae]s?|mand[ae]s?)(?: isso)?|ainda n[ãa]o|melhor n[ãa]o|"
                   r"non (?:inviarl[oa]|mandarl[oa]|inviare|mandare)|non ancora|meglio di no)\W*")
_WAITS = re.compile(r"(?i)\W*(?:(?:oh|um|uh|ah|no|nope|nah|nein|non|não|nao|please|just|okay|ok)\W+)*(?:wait|hold on|hang on|hold it|one (?:second|moment|sec)|just a (?:second|moment|sec)|"
                    r"warte|moment|halt|espera|espere|attends|attendez|aspetta|aspetti|un momento|un moment|um momento)"
                    r"(?:\W+(?:wait|hold on|no|a (?:second|moment|sec|minute)|mal|kurz|bitte|please|nein|non|não|nao|un (?:momento|moment|attimo)|um (?:momento|pouco)))*\W*")
# "No, check the build instead": he wants something else, and says it behind a no
_ELSE = re.compile(r"(?i)\W*(?:(?:oh|um|uh|ah|actually|wait)\W+)*(?:(?:no|nope|nah|nein|non|não|nao)\s*[,.;:!\u2013\u2014-]|sorry\b|i meant?\b|ich (?:meine|meinte)\b|"
                   r"(?:quiero|quise) decir\b|je (?:veux|voulais) dire\b|(?:quero|quis) dizer\b|(?:intendevo|volevo dire)\b)")
_MISHEARD = "cancel that", "cancel it", "no wait", "never mind", "scratch that", "don't send it", "don't send that"
_NAMES = dict(hermes=r"hermes", omp=r"o[ .-]*m[ .-]*p", t3=r"(?:t(?:ee|ea|e)?[ -]?(?:3|three)|tiki)[ -]?code")
_ONLY = {app: re.compile(rf"(?i)\W*(?:\w+(?:['’]\w+)*\W+){{0,3}}{name}\.?(?:\W+(?:instead|please|bitte|stattdessen))?\W*") for app, name in _NAMES.items()}

_ANY = "(?:" + "|".join(_NAMES.values()) + ")"
_NOT = re.compile(rf"(?i)\W*(?:(?:no|nope|nein|non|não|nao|sorry|wait|oh)\W+)*(?:not|no|nicht|pas|non|não|nao)\s+(?:(?:to|for|an|für|a|à|para|per)\s+)?(?P<out>{_ANY})(?:\W+(?:(?:but|sondern|mais|sino|mas|ma|to|an|a|à)\s+)*(?P<app>{_ANY}))?\W*")
# "I said OMP", "that was for OMP", "OMP instead of Hermes", "wrong one, OMP"
_SAID = re.compile(rf"(?i)\W*(?:(?:no|nope|nein|non|não|nao|sorry|wait|oh|actually)\W+)*(?:"
                   rf"(?:i (?:said|meant|want(?:ed)?)|(?:it|that|this)(?:['’]s| is| was)(?: meant)? for|(?:the )?wrong (?:one|agent|app)|ich (?:sagte|wollte|meinte)|das (?:war|ist) für|falsch|"
                   rf"(?:he dicho|dije|quería|era para)|(?:j['’]ai dit|je voulais|c['’]était pour)|(?:ho detto|volevo|era per)|(?:eu )?(?:disse|queria)|era para o)\W+(?:to\s+)?(?P<said>{_ANY})(?:\W+(?:and\s+)?not\s+(?:to\s+|for\s+)?{_ANY})?|"
                   rf"ich habe\s+(?P<habe>{_ANY})\s+gesagt|(?:to\s+|for\s+)?(?P<rather>{_ANY})\s+(?:instead of|rather than|statt|en vez de|au lieu de|invece di|em vez de)\s+{_ANY}|"
                   rf"{_ANY}\s+(?:no|nicht|pas|não|nao)\W+(?:(?:a|an|à|para)\s+)?(?P<then>{_ANY}))(?:\W+please)?\W*")
# The name was not understood, but that it is another one was
_WHO = re.compile(r"(?i)\W*(?:(?:no|nope|wait|sorry|actually|oh)\W+)+(?:ask|tell|use|give (?:it|that) to|send (?:it|that) to)\s+(?:[\w'’.-]+\s+){1,3}instead\W*")
# "Hey Hermes, no wait, ...": there is no task yet that this could be a part of. Behind one it can be, "check the login page. No wait, the settings page", and that goes along
_NO_WAIT = re.compile(r"(?i)\W*(?:(?:oh|um|uh)\W+)*(?:no\W+wait|wait\W+no|no\W+way)\s*[,.;:!\u2013\u2014-]")
_CALLS = re.compile(rf"(?i)(?:^|[\s,.;:!?])(?:(?:no|nope|wait|sorry|actually|nein|non|não|nao)\W+)+(?P<rest>hey[ ,]+{_ANY}\b.+)$")


def _app(name):
    return next((app for app, how in _NAMES.items() if re.fullmatch(rf"(?i)\W*(?:the )?{how}(?: agent)?\W*", name)), "")


def asked(text):
    """The app, what it should do and how, if these words ask one of the three for something."""
    from agents import _addressed
    got = _addressed(addressed.plain(text))
    return got if got and got[0] in APPS and got[1] in ("ask", "new") and got[2] else None


def other(text):
    """The app he names instead: "No, I meant Hermes", "not OMP, Hermes", "to T3 Code instead"."""
    if got := _NOT.fullmatch(text):
        return got["app"] and _app(got["app"]) or ""
    if got := _SAID.fullmatch(text):
        return _app(next(filter(None, got.groups())))
    for app in APPS:
        if got := mends.replaced(f"Tell {addressed.NAMES[app]} to draft a test plan.", text):
            return _app(got[1])
    match = re.fullmatch(r"(?i)\W*(?:(?:no|wait|sorry|actually|oh)\W+)*(?:ask|tell|use|give it to|send it to)\s+(.+?)(?:\s+to do (?:it|that))?(?:\s+instead)?\W*", text)
    return match and (re.match(r"(?i)\W*(?:no|wait|sorry|actually)\b", text) or re.search(r"(?i)\binstead\W*$", text)) and _app(match[1]) or ""


def meant(text, unsent=False):
    """What these words do to a request that was just made: "back", an app, "who" for another app that is not known, "else" for another task, "stop", or "" for nothing.
    unsent: it has not left, so words that only sound like taking it back count as well. Not sending is mended by saying it again."""
    if not words.clean(text) or words.quotes(text):
        return ""
    if app := other(text):
        return app
    if _NOT.fullmatch(text) or _WHO.fullmatch(text):
        return "who"
    if _WAITS.fullmatch(text) or _TELL.fullmatch(text):
        return "back"
    if words.is_stop(text) or words.called_off(text) == "":
        return "stop"
    if words.only_answer(text) and words.verdict(text) is False:
        return "back"
    if _ELSE.match(text) or "instead" in words.clean(text) and words.verdict(text) is False:
        return "else"
    said = " ".join(words.clean(text))
    if unsent and len(said.split()) < 4 and any(difflib.SequenceMatcher(None, said, x).ratio() > .8 for x in _MISHEARD):
        return "back"
    return ""


def same(job, other):
    """The work thread writes a job down anew when it begins with it. The talk before it stays the same list."""
    return job is other or bool(job and other) and job[2] is other[2] and job[3] is other[3]


class Flight:
    def __init__(self, session, app, body, act="ask", exact=True, job=None):
        self.session, self.app, self.body, self.act, self.exact, self.job = session, app, body, act, exact, job
        self.lock = threading.Lock()
        self.withdrawn = self.late = ""         # what he said before it left, and after
        self.waits = None                       # how to withdraw it while it waits on disk
        self.left, self.sent, self.over = False, False, 0.0     # over: when we were done with it
        self.at = 0.0                           # when he took it back
        self.along = None                       # the request it goes out with, as the end of it
        self.turn = None                        # what Hermes calls it, to stop that and nothing else

    @property
    def name(self):
        return addressed.NAMES[self.app]

    def listen(self):
        s, end = self.session, time.perf_counter() + LISTEN
        while not self.withdrawn and s.hears_now()[0] and time.perf_counter() < end:
            time.sleep(.01)

    def leave(self):
        with self.lock:
            self.left = not self.withdrawn
            self.waits = None
            return self.left

    def came_back(self):
        with self.lock:
            self.left, self.withdrawn = False, self.late or "back"

    def take(self, what):
        """True: it stays here. False: it has left, or is leaving right now."""
        with self.lock:
            self.at = time.perf_counter()
            if self.left:
                self.late = what
                return False
            self.withdrawn = what
            withdraw, self.waits = self.waits, None
        if withdraw:
            withdraw()                          # never take the queue lock under the flight lock
        return True

    def done(self, sent):
        """We are finished with it. Gives what he said too late, which is still to be answered."""
        with self.lock:
            self.over, self.sent = time.perf_counter(), sent
            return self.late


class Recall:
    def __init__(self, session):
        self.s, self.lock = session, threading.RLock()
        self.flight = self.offer = self.timer = None
        self.pulled = []                        # requests he took back before their turn came
        self.spent = "", 0.0
        self.unclear = -99.0                    # when he was last asked to say one agent and the task again

    # ---- the request ------------------------------------------------------
    def took(self, session):
        """Has he taken back the request whose turn it is, before it was looked at?"""
        job = getattr(session, "job", None)
        return job is not None and any(same(job, j) for j in self.pulled)

    def begin(self, step):
        """This request is looked at now."""
        with self.lock:
            job = getattr(self.s, "job", None)
            f = Flight(self.s, step["app"], step["text"], step["act"], not (step.title or step.project or step.selected), job)
            if job is not None and any(same(job, j) for j in self.pulled):
                self.pulled = [j for j in self.pulled if not same(job, j)]
                f.withdrawn = "back"
                return f                        # what is remembered of it stays as it is
            self.flight, self.offer = f, None
            return f

    def finish(self, flight, sent):
        """What to say and its kind if he had taken it back too late: then that is the answer, and not the usual one."""
        what = flight.done(sent)
        if what and not flight.left:            # fetched back from where the app had not taken it yet
            return self.stayed(flight, what)
        return what and self.too_late(flight, what)

    def newest(self):
        """The newest request of his that is not done, as a flight. None if that is something for the brain."""
        s, f = self.s, self.flight
        with s.jobs.mutex:
            line = [j for j in s.jobs.queue if s.his_request(j)]
        now = getattr(s, "job", None) if s.active or s.taking_request() else None
        if now and not s.his_request(now):
            now = None
        for job in [*reversed(line), *([now] if now else [])]:
            if f and same(f.job, job):
                return f
            if any(same(job, j) for j in self.pulled):
                continue
            text, last = job[1] or "", s.address_sent
            if last and not last.left and addressed.parts(text)[0] == last.head:
                text = f"{last.head}, {last.body}"      # with what he has added to it
            got = asked(text)
            return got and Flight(s, got[0], got[2], got[1], not any(got[3:]), job)
        return f

    @staticmethod
    def words(flight):
        """What stays on the screen of a request that he took back in time."""
        return dict(recalled=f"I have not sent it to {flight.name}.") if flight and flight.withdrawn and flight.withdrawn not in ("stop", "who", *APPS) else {}

    # ---- his words --------------------------------------------------------
    def take(self, text, began, far=False):
        """Were these words about a request to one of the apps? Then they are done with."""
        s = self.s
        if s.mode in ("dictate", "count", "hold") or s.pending or not words.clean(text):
            return False
        head, body = addressed.parts(text)
        with self.lock:
            if self.offer and self.answered(text, began, far):
                return self.mark(text)
            if not head and self.reopened(text):
                return self.mark(text)
            f = self.newest()
            f = f and f.along or f
            if head and f and addressed.wake_target(head) == f.app and body:
                text = body                     # "Hey Hermes, no, wait"
            elif head:
                return False
            if not f:
                return False
            now = time.perf_counter()
            if f.over and f.left and f.late == "who" and now - f.at < OFFER and (app := self.only(text)) and app != f.app:
                f.late = ""                     # "Which agent should get it as well?"
                self.move(app, f)
                return self.mark(text)
            if f.withdrawn:
                return now - f.at < (OFFER if f.withdrawn == "who" else AGAIN) and self.once_more(f, text) and self.mark(text)
            if called_again(text) != text and not f.over:       # the new request goes its own way
                if f is not self.flight:
                    self.pulled, self.flight = [*self.pulled[-7:], f.job], f
                f.take("stop")
                return False
            what = meant(text, unsent=not f.left)
            if not what or what == f.app:
                return bool(what) and self.mark(text)       # "yes, I meant Hermes"
            waits = f.waits and not f.left      # it goes out when Hermes is free
            if waits and words.clean(text) in (["cancel", "that"], ["cancel", "it"]):
                what = "back"
            if f.over and not (waits and (now - f.over < LATELY or what in (*APPS, "who") or self.surely(text))):
                if now - f.over > (NAMED if what in (*APPS, "who") else LATELY) or not f.left and what not in (*APPS, "who") or what in ("stop", "else") or what == "back" and not self.surely(text):
                    return False                # by now this can be an answer to what the app said, or about something else
            if f is not self.flight:
                self.pulled = [*self.pulled[-7:], f.job]
                self.flight = f
            stays = f.take(what)
            if what == "stop":
                return False                    # Stop does its own work. The message stays here all the same
            if stays:
                self.stayed(f, what)
            elif f.over:                        # else whoever sends it says so, once it is known what became of it
                threading.Thread(target=lambda: self.tell(*self.too_late(f, what)), daemon=True).start()
            return self.mark(text)

    @staticmethod
    def surely(text):
        said = words.clean(text)
        return said in (["cancel", "that"], ["cancel", "it"]) or bool(_TELL.fullmatch(text)) or bool(_WAITS.fullmatch(text)) and bool({"no", "nope", "nah", "nein", "non", "n\u00e3o", "nao"}.intersection(said))

    def mark(self, text):
        self.spent = " ".join(words.clean(text)), time.perf_counter()
        return True

    def had(self, text):
        """The voice service writes down what this PC's own ears had already."""
        said, at = self.spent
        return bool(said) and time.perf_counter() - at < 6 and " ".join(words.clean(text)) == said

    @staticmethod
    def only(text):
        """The app, if he says little more than its name."""
        return next((app for app, how in _ONLY.items() if how.fullmatch(text) and not text.strip().endswith("?")), "") if len(words.clean(text)) < 6 and not asked(text) else ""

    def reopened(self, text):
        """Nothing was sent: he was asked what Hermes should do, or his request was not understood. "Not Hermes, OMP": then OMP gets what comes."""
        s, f, now = self.s, self.flight, time.monotonic()
        head, until = s.address_open or ("", 0.0)
        if not (head and now < until or now - self.unclear < OFFER) or f and f.withdrawn and time.perf_counter() - f.at < AGAIN:
            return False                        # else the request that he took back just now goes there
        if (app := other(text)) not in APPS:
            if not (now - self.unclear < LATELY and (_TELL.fullmatch(text) or _WAITS.fullmatch(text)) and self.surely(text)):
                return False
            self.unclear = -99.0
            self.soon("I have not sent it.")    # it was not understood, so there is nothing to take back
            return True
        self.unclear = -99.0
        if f:
            f.over = f.over or time.perf_counter()
        self.soon(addressed.opened(s, "Hey " + addressed.NAMES[app]))
        return True

    def once_more(self, f, text):
        """He took it back a moment ago and says more: "Wait", or who should get it. "I'm in Hermes" is what the speech model made of "I meant Hermes"."""
        what = meant(text, unsent=True)
        if what not in APPS and what != "stop":
            what = self.only(text) or what
        if what == "stop" or not what:
            return False
        f.at = time.perf_counter()
        if f.withdrawn != "who" or what in APPS:            # else he is asked already
            f.withdrawn = "who" if what == "who" else f.withdrawn
            self.stayed(f, what)
        return True

    # ---- what comes of it -------------------------------------------------
    def stayed(self, f, what):
        self.s.address_sent = self.s.address_doubt = None              # nothing he says next belongs to it
        if what == "stop":
            return
        if what in APPS:
            self.quiet()
            self.s.address_open = None
            f.at = -99.0                        # moved, and done with
            return self.move(what, f)
        if what == "else":
            return self.soon(f"I have not sent it. {addressed.opened(self.s, 'Hey ' + f.name)}")
        self.soon("I have not sent it. Who should get it: Hermes, OMP or T3 Code?" if what == "who" else f"I have not sent it to {f.name}.")

    def move(self, app, f):
        name = addressed.NAMES[app]
        if not f.exact:                         # a chat or project of the one app is not one of the other
            return self.soon(addressed.opened(self.s, "Hey " + name))
        self.send(f"Hey {name}, {'start a new chat to ' if f.act == 'new' else ''}{f.body}")

    def send(self, text):
        s = self.s
        s.log("moved", text=text)
        addressed.sent(s, text, time.perf_counter())
        if s.alone and s.state == "live":
            talk = s._VoiceHistory(s.recent[-8:])
            talk.entered = time.perf_counter_ns()
            s.push(t="job", text=text)
            s.asked = (time.perf_counter(),) * 2
            s.jobs.put((s.epoch, text, talk, "local-final"))
        else:
            threading.Thread(target=s.written, args=(text,), daemon=True).start()

    def too_late(self, f, what):
        has = f"{f.name} already has it." if f.sent else f"{f.name} may already have it."
        if what in APPS:
            with self.lock:
                self.offer = what, f, time.perf_counter()
            return f"{has} Should {addressed.NAMES[what]} get it as well?", "ask"
        if what == "else":
            return f"{has} {addressed.opened(self.s, 'Hey ' + f.name)}", "ask"
        if what == "who":
            return f"{has} Which agent should get it as well?", "ask"
        if f.app == "hermes":
            agents = self.s.host.addons.get("agents")
            try:
                return f"{has} {agents.recall_hermes(f.turn)}", "answer"
            except Exception:                   # finished already, or not to be found: the truth is that it has the message
                return f"{has} I could not stop it.", "answer"
        return f"{has} {'Press Escape there to stop it.' if f.app == 'omp' else 'Use Stop in that thread.'}", "answer"

    def answered(self, text, began, far):
        (app, f, put), verdict = self.offer, words.verdict(text)
        if time.perf_counter() - put > OFFER:
            self.offer = None
            return False
        if began <= put:
            return False
        if verdict is True and words.only_answer(text) and not far:
            self.offer = None
            self.move(app, f)
            return True
        if verdict is False and words.only_answer(text):
            self.offer = None
            self.soon("Okay.")
            return True
        return False

    def quiet(self):
        if self.timer:
            self.timer.cancel()

    def soon(self, say):
        """Not into the middle of what he is still saying."""
        self.quiet()
        end = time.perf_counter() + 5

        def now():
            if self.s.ears.talking and time.perf_counter() < end:
                return again()
            self.tell(say)

        def again(wait=.2):
            self.timer = threading.Timer(wait, now)
            self.timer.daemon = True
            self.timer.start()
        again(SOON)

    def tell(self, say, status="answer"):
        s = self.s
        s.recent = (s.recent + [("assistant", say)])[-8:]
        s.push(t="result", status=status, text=say, ms=0)
        s.speak(say)


def of(session):
    if not (got := session.__dict__.get("recalls")):
        got = session.__dict__.setdefault("recalls", Recall(session))
    return got


def within(goal):
    """"Hey OMP, draft a test plan. No, I meant Hermes" in one breath: the request without its end, and what the end does to it. None if it is an ordinary request."""
    if words.quotes(goal):
        return
    from agents import _addressed
    whole = _addressed(goal)
    for m in re.finditer(r"[.!?\u2026]+\s+|\s*[,;\u2013\u2014]\s+", goal):
        rest = goal[m.end():]
        what, more = meant(rest), ""
        if not what or what == "else":          # a word more behind it: a cough, or the rest of the task
            first, _, more = rest.partition(". ")
            if more and (then := meant(first)) in (*APPS, "who"):
                what = then
            else:
                more = ""
        if what in (*APPS, "who") or what == "back" and m[0].strip()[0] in ".!?\u2026":
            front = goal[:m.start()] + (m[0].strip() if m[0].strip()[0] in ".!?\u2026" else "")
            got = asked(front)
            if got and what != got[0] and not (what in APPS and any(re.search(rf"(?i)\b{re.escape(x)}\b", got[2]) for x in addressed.NAMES.values())):       # "compare it with Claude. No, Hermes" is about the task
                return f"{front} {more}" if len(words.clean(more)) > 2 else front, got, what
    if whole and whole[0] in APPS and whole[1] in ("ask", "new") and _NO_WAIT.match(whole[2]):
        return goal, whole, "else"


def called_again(goal):
    """"Hey Hermes, no wait, hey OMP, list the open bugs": only what stands behind the last name he called counts."""
    if not words.quotes(goal) and (m := _CALLS.search(goal)) and asked(m["rest"]):
        return m["rest"]
    return goal
