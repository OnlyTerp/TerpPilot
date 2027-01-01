"""Final local requests only. No planner or inbound tool calls enter here."""
import re
import threading
import time
import uuid

import reflex
import words

NAMES = {"hermes": "Hermes", "t3": "T3 Code", "omp": "OMP",
         "codex": "Codex", "claude": "Claude", "agy": "Antigravity", "tern": "Tern"}
# What starts a call without a key, beside his own phrase, once he has switched on "Start with a phrase"
WAKES = "Hey Hermes", "Hey OMP", "Hey T3 Code"
_NAME, _GAP, _WAKE = words.AGENT_NAME, words.AGENT_GAP, words.AGENT_HEAD
_BOTH = rf"(?P<first>{_NAME}),? +(?:and|und|et|y|e) +(?P<second>{_NAME})"
# "Hey Hermes and OMP, check the build", and "ask Hermes and OMP to check the build". Between the names and the task stands something that ends the address
TO_BOTH = re.compile(rf"(?i)(?:hey,? +|(?:(?:hey|okay|ok|please|(?:can|could|would|will) you)[,:]? +)*(?:ask|tell|(?P<have>have)) +(?:both +)?)"
                     rf"{_BOTH}(?:[,.:!] +| +(?:both +)?to +| +(?=(?:that|if|whether|what|why|how|when|where|who|which|about)\b)|(?(have) +|(?!)))(?P<task>.+)")
# How the address may be said, for asking the speech model how well each of them fits the sound
HEADS = dict(hermes=("Hey Hermes",), omp=("Hey OMP", "Hey O.M.P."), t3=("Hey, use T3 Code", "Hey T3 Code"))
_MENTION = re.compile(rf"(?i)(?<![\w-]){_NAME}(?![\w-])")
# This spoken name is also ordinary conversation. Require a clear instruction.
OMP_REQUEST = re.compile(r"(?i)(?<![\w-])(?:ask|tell) oh? my (?:pi|pie) to\b")


def named(phrase, last="or"):
    """"Hey Terp", "Hey Hermes" or "Hey OMP": the exact words that the microphone waits for, for him to read or hear."""
    some = [f"\u201c{x}\u201d" for x in (phrase, *WAKES)]
    return f"{', '.join(some[:-1])} {last} {some[-1]}"


# The same, but for a "Hey" that was written down as something else: "A. Use T3 Code and", "Pay Hermes", "OMP, check". Only where the sound says as well that he is calling an app
_LOOSE = re.compile(rf"(?i)^\W*(?:(?!(?:use|ask|tell)\b)[a-z0-9]{{1,5}}{_GAP}+|(?!hermes))(?P<rest>(?:(?:use|ask|tell){_GAP}+)?{_NAME}(?![\w-]))")


def loosely(text):
    """Text that begins with an app's name behind something else than "Hey", with the "Hey" put right. Otherwise nothing."""
    match = _LOOSE.match(text)
    return plain("Hey " + text[match.start("rest"):]) if match else ""


def _app(name):
    return {"h": "hermes", "o": "omp"}.get(name[0].lower(), "t3")


def wake_target(text):
    match = _WAKE.match(text.strip())
    if match:
        return _app(match["app"])
    if (hey := re.match(r"(?i)^hey[ ,]+", text.strip())) and OMP_REQUEST.match(text.strip(), hey.end()):
        return "omp"
    return ""


OPENING_WAIT = 2.5
REPLY_WAIT = 30         # seconds he has to say what the app should do, once he was asked
REPLY = re.compile(r"(?i)yes[, ]+(?:please )?do that(?: please)?[.!? ]*")
HOLD = 1.6              # seconds of quiet behind his last word before a request leaves for an app. Until then what he adds goes with it
RIGHT_BEHIND = 3.0      # what he says so soon after a request is part of it, whatever it is
TALKS_TO = 60          # so long after a request to an app what he says next may well be another one
PERHAPS = 6.0           # and up to here it may be: "and the notes beside it" is. For anything else he is asked, unless it is plainly for this PC
BREAK = .6               # seconds of pause that a command for this PC needs before it. Without one it is part of the task
_JOINS = re.compile(r"(?i)\W*(?:and|then|but|so|or|also|with|of|to|for|from|in|on|because|before|after|until|unless|that|which)\b")
_HOUR = re.compile(r"what(?: i|')?s the (?:time|date)|what (?:time|day|date) is it(?: today)?")
_TIMES = re.compile(r"\b(?:timers?|alarms?|clocks?|times?|dates?|days?|remind\w*|countdowns?|calendar|schedul\w*|minutes?|hours?|seconds?)\b")
_SOUND = re.compile(r"\b(?:play\w*|music|songs?|tracks?|sounds?|audio|volume|videos?|mut\w+|loud\w*|quiet\w*|stream\w*|podcasts?|radio|notifications?|brightness)\b")
_TERP = re.compile(r"(?i)^\W*(?:(?:hey|hi|ok|okay|yo)\W+)?(?:terp(?: ?pilot)?|pilot)\b")
_LOCK = threading.RLock()


# One such word behind the address, and nothing else, is what the speech model makes of a breath, or the first word of what comes after it
_STUB = re.compile(r"(?i)(?:you|thank you|hey|hi|hello|and|to|in|on|a|the|i|it|so|for|of|oh|um|uh|(?:he|she|it|that|where|what|let)'s|(?:we|you|they)'re|i'm|please)\W*")


def parts(text):
    """The address as it is written here, and what stands behind it: "Hey! Use T3 Code. And check it" is "Hey, use T3 Code" and "And check it"."""
    match = _WAKE.match(text)
    if not match:
        return "", text
    verb, app = (match["verb"] or "").lower(), _app(match["app"])
    body = re.sub(rf"^{_GAP}+", "", text[match.end():])
    if wake_target(body) == app:
        return parts(body)                      # he, or the speech model, said it twice
    if app == "omp":
        body = re.sub(r"^[Pp](?:[.,]+\s*|\s+(?=[a-z]))", "", body)         # spelled out it now and then gets the last letter twice
    return f"Hey, {verb} {NAMES[app]}" if verb else f"Hey {NAMES[app]}", body if words.clean(body) and not _STUB.fullmatch(body) else ""


def plain(text):
    """The same request with the address written the usual way. Anything else stays as it is."""
    head, body = parts(text)
    if not head or body and text.endswith(body) and re.fullmatch(r"(?i)hey,? (?:(?:use|ask|tell) )?[^,:.!?]+(?:[,:] | )", text[:len(text) - len(body)]):
        return text
    return f"{head}, {body}" if body else head


def salutation(text):
    """A bare agent name after Hey is an opening, never work on its own."""
    head, body = parts(text)
    return head if head and not body else ""


def greeting(text):
    """Only "Hey": the name may still come."""
    return bool(re.fullmatch(r"(?i)\W*hey\W*", text))


def question(head):
    return f"What should {NAMES[wake_target(head)]} do?"


def opened(session, head):
    """He named an app and then nothing. He is asked, and the next thing he says belongs to it."""
    session.address_open = head, time.monotonic() + REPLY_WAIT
    return question(head)


def belongs(text):
    """Could these words be meant for the app he named just before? Not a stop, an answer, or another address."""
    return bool(words.clean(text)) and not (_TERP.match(text) or mentions(text) or words.is_stop(text) or words.only_answer(text) or words.is_um(text)
                                            or words.is_nod(text) or words.is_goodbye(text) or words.mode(text))


def joined(session, text, may=True):
    """What he says after "What should Hermes do?" is for Hermes. Another request, a stop or a no is not, and ends the wait."""
    if not session.address_open:
        return text
    (head, until), session.address_open = session.address_open, None
    return f"{head}, {text}" if may and time.monotonic() < until and belongs(text) and not mine(session, text) else text


class Sent:
    """A request that he gave to an app. ended: when he had said the last word of it, by the sound and not by when that was read: without a graphics card this is seconds later."""

    def __init__(self, head, body, ended, before=""):
        self.head, self.body, self.ended = head, body, ended
        self.before = before                    # what the app got already, if this is an addition to it
        self.said = words.clean(body)           # what is on its way in the queue
        self.left = False                       # it is with the app, or over: what he says now needs a way of its own
        self.refused = 0.0                      # nothing of it went out, and since then he was asked something
        self.failed = False                     # it could not be sent, or nobody knows, and he was told
        self.rest = ""                          # the words that go after it, as they were passed on
        self.chat = None                        # where it went
        self.missed = False                     # something was said after it that could not be read, and he was asked once
        self.asked = 0.0                        # when he was asked whether it is for that app at all
        self.flight = None                      # what recall.py takes back or moves to another app: all of it
        self.until = 0.0                        # he was asked to say something again: it does not leave before that
        self.after = None                       # the request that this is an addition to. What came of that is only known when it is over

    @property
    def all(self):
        return f"{self.before} {self.body}".strip()


def follows(session, text, began):
    """Is this the rest of what he just gave to an app? None if not. False: perhaps. Otherwise the request for that app, or "" if it goes out together with the beginning.
    began: when he began to say it. Whatever its grammar: "run the tests" behind a comma is no order for this PC."""
    with _LOCK:
        last = session.address_sent
        if not last or not 0 <= began - last.ended + .2 < PERHAPS or not belongs(text) or mine(session, text):
            return None
        if last.refused and choosing(session):
            # A quick "second one" can begin before the menu was spoken.
            # Let the choice handler check capture time; never append it to a task.
            if began >= last.refused or session.host.addons["agents"].choice_reply(text):
                return None
        if began - last.ended >= BREAK and for_here(session, text, last.all):
            return None
        if began - last.ended >= RIGHT_BEHIND and not _JOINS.match(text):
            return None if reflex.shaped(reflex.gist(text)) else False
        if last.failed:
            return ""                           # half a request helps nobody
        if not last.left:
            last.body = f"{last.body} {text}"
            if last.flight:
                last.flight.body = f"{last.flight.body} {text}"
            return ""
        last.rest = text
        return f"{last.head}, {text}"


def for_here(session, text, task):
    """Behind a pause: a whole command that this PC knows by itself, the time, a timer or the sound, and that cannot be about the task. "Turn it down" is, when the task is a music player."""
    if _JOINS.match(text):
        return False
    said, task = reflex.plain(text), " ".join(words.clean(task))
    step = reflex.find(text, None)
    if _HOUR.fullmatch(said) or step and step.kind == "timer":
        return not _TIMES.search(task)
    if len(said.split()) < 2 or re.search(r"\b(?:it|this|that)\b", said) and not re.fullmatch(r"turn it (?:up|down)(?: .*)?|turn (?:up|down) .*", said):
        return False
    return bool(getattr(session, "sound_step", lambda text: None)(text)) and not _SOUND.search(task)


def mine(session, text):
    """Does he call this PC: "Hey Terp", or his own phrase?"""
    own = words.clean(getattr(getattr(session, "wake", None), "own_phrase", "") or "")
    return bool(_TERP.match(text)) or bool(own) and words.clean(text)[:len(own)] == own


def reaches(session, ended):
    """He went on, and it is part of the request already: that one waits from here."""
    with _LOCK:
        if last := session.address_sent:
            last.ended = max(last.ended, ended)


def sent(session, text, ended):
    """Remembers what goes to which app. ended: when he had said it."""
    head, body = parts(text)
    with _LOCK:
        last, session.address_sent = session.address_sent, None
        if head and body:
            more = last and last.rest and wake_target(last.head) == wake_target(head) and words.clean(body)[:len(words.clean(last.rest))] == words.clean(last.rest)
            if not more:
                from agents import _addressed
                if (intent := _addressed(text)) and intent[1] in ("cancel", "status", "select", "clarify"):
                    return                      # never extend a control or withdrawal into a prompt
            session.address_sent = Sent(head, f"{last.body} {body}" if more and last.refused else body, ended, last.all if more and not last.refused else "")
            session.address_sent.said = words.clean(body)
            session.address_sent.after = last if more and not last.refused else None


def doubt(session, text):
    """"For Hermes?": he paused, and nobody can tell from the words. They are kept until he says."""
    last = session.address_sent
    session.address_doubt = last, text, time.monotonic() + REPLY_WAIT, text
    return f"For {NAMES[wake_target(last.head)]}?"


def unsure(session, text, perhaps, ended):
    """The same, when it sounded like "Hey Hermes" and that is not what was written. perhaps: the request, if it was one."""
    head, body = parts(perhaps)
    session.address_doubt = Sent(head, "", ended), body, time.monotonic() + REPLY_WAIT, text
    return asked(session)


def asked(session):
    session.address_doubt[0].asked = time.perf_counter()
    return f"For {NAMES[wake_target(session.address_doubt[0].head)]}?"


def written(perhaps, began, whole):
    """What the speech model wrote, now that he has said more. began: as it wrote the beginning; perhaps: what that became; whole: that and the rest."""
    if not began:
        return ""                               # it was too uncertain of these words to count them at all
    first, all_ = parts(perhaps)[1], parts(whole)[1]
    return f"{began} {all_[len(first):] if all_.startswith(first) else all_}".strip()


def goes_on(session, text, began, ended):
    """He was asked "For Hermes?" and had not said all of it: that belongs to what is kept, and is no answer."""
    if not session.address_doubt:
        return False
    import turns            # it needs numpy, and setup reads this file before any package is there
    last, body, until, plainly = session.address_doubt
    if last.body or not 0 <= began - last.ended + .2 < RIGHT_BEHIND or not belongs(text) or turns.settled(text) or began > last.asked + .3 and reflex.shaped(reflex.gist(text)):
        return False
    last.ended = ended
    session.address_doubt = last, f"{body} {text}".strip(), time.monotonic() + REPLY_WAIT, plainly and f"{plainly} {text}"
    return True


def told(session, text):
    """His answer to that: the words that were kept, for the app or for this PC. Anything else is a request of its own."""
    kept, session.address_doubt = session.address_doubt, None
    yes = words.verdict(text) if kept and time.monotonic() < kept[2] else None
    if yes is None or not (words.only_answer(text) or affirmative(text)):
        return text
    if not yes:
        session.address_sent = None
        return kept[3] or text
    last = session.address_sent = kept[0]
    last.rest, last.left = kept[1], True
    return f"{last.head}, {kept[1]}" if kept[1] else last.head


def whole(session, goal, gone, joins=lambda last: False):
    """Waits until he has said all of it, and gives the request, or None if it is none that he has just spoken. What he says after that is an addition.
    joins: does the app take what he adds up to the moment when the message is written? Hermes needs ten seconds to start."""
    last, start = session.address_sent, time.perf_counter()
    if not last or last.left or parts(goal)[0] != last.head or words.clean(parts(goal)[1]) != last.said:
        return None
    until = last.ended
    while not gone():
        with _LOCK:
            if last.ended != until:
                until, start = last.ended, time.perf_counter()
            talks, heard = session.hears_now()
            if not talks and heard >= max(last.ended + HOLD + words.extra(), last.until) or time.perf_counter() - start > 15:       # that long only somebody else goes on, or a television
                last.left = not joins(last)
                break
        time.sleep(.02)
    with _LOCK:
        if gone() and session.address_sent is last:
            session.address_sent = None         # he took it back: what he says now begins anew
            last.left = True
    return last


def leaves(last, body):
    """The message is about to be written. Gives what he added since it was body, and all that the app has then. If he is just speaking, leaving.listen() has waited for his words."""
    with _LOCK:
        last.left = True
        return last.body[len(body):].strip(), f"{last.head}, {last.all}"


def handed(session, last):
    """This request has had its turn, whatever came of it."""
    if last:
        last.left = True


def control(opening, text):
    """Only a local activity question or an exact Stop gets the longer pause."""
    from agents import _addressed
    parsed = _addressed(opening + " " + text)
    return bool(parsed and (parsed[1] == "status" or
                parsed[1] == "cancel" and re.fullmatch(r"(?i)(?:please )?stop(?: please)?[.! ]*", text)))


def mentions(text):
    return bool(text and (_MENTION.search(text) or OMP_REQUEST.search(text)))


def affirmative(text):
    """A bare assent answers neither which project nor which chat."""
    reply = " ".join(text.casefold().split()).rstrip(".!?, ").removesuffix(" please").rstrip(",")
    return reply in ("yes", "ok", "okay", "go ahead")


def choosing(session):
    agents = getattr(session.host, "addons", {}).get("agents")
    return bool(agents and getattr(agents, "direct_pending", lambda: False)())


def candidate(session, text):
    agents = getattr(session.host, "addons", {}).get("agents")
    return mentions(text) or bool(agents and (
        getattr(agents, "direct_pending", lambda: False)() or
        getattr(agents, "status_question", lambda _: False)(text)))


def clear(session):
    agents = getattr(session.host, "addons", {}).get("agents")
    if agents and hasattr(agents, "direct_clear"):
        agents.direct_clear()


def prepare(agents, step, cancelled):
    app, act = step["app"], step["act"]
    if (act in ("ask", "new", "status") and not cancelled() and not agents.private(app)
            and app in agents.hub.apps and not getattr(agents.host, "by_phone", False)):
        adapter = agents.hub[app]
        if (app == "hermes" and act == "status" and hasattr(adapter, "local_status")
                and all(r.get("_activity_unknown") for r in adapter.list(limit=500))):
            activity = adapter.local_status(
                lambda title, folder: agents.private(app, title) or agents.private_folder(app, folder), cancelled)
            if activity:
                return dict(status="answer", say=activity)
            getattr(adapter, "ensure_outbound", lambda _: None)(cancelled)       # says so if it is not installed
            # No verified local event. Do not switch to another chat mid-question.
            return dict(status="fail", say="I can't verify Hermes activity right now.")
        prepare = getattr(adapter, "ensure_outbound", None)
        if prepare and not step.selected and (act != "status" or app == "t3"):
            if app != "t3":
                prepare(cancelled)
                return
            from agent_connect.core import ConnectError, Needs, NotOpen
            try:
                prepare(cancelled)
            except (ConnectError, OSError) as error:
                if cancelled():
                    return dict(status="stopped", say="")
                # This hook checks readiness only. A later dispatch failure can be uncertain.
                if isinstance(error, Needs):
                    raise
                if isinstance(error, NotOpen):
                    reason = "T3 Code is installed but isn't running, and I couldn't start it. Open T3 Code, then ask again."
                else:
                    reason = "I couldn't verify the T3 Code connection."
                if act != "status":
                    reason = "Nothing was sent. " + reason
                return dict(status="fail", say=reason)


def run(session, goal, gone, *, entered=None, wake_request=None):
    """The session has already established local origin and settled the transcript."""
    mine = session.address_sent
    try:
        return _run(session, goal, gone, entered, wake_request)
    finally:
        if mine and session.address_sent is not None and parts(plain(goal))[0] == mine.head and words.clean(parts(plain(goal))[1]) == mine.said:
            handed(session, mine)               # nothing can be put into it any more, whatever came of it


def _run(session, goal, gone, entered, wake_request):
    import native
    import recall
    agents = session.host.addons.get("agents")
    if not agents or not candidate(session, goal):
        return
    goal = plain(recall.called_again(goal))
    recalls, asked = recall.of(session), gone
    gone = lambda: asked() or recalls.took(session)
    if (head := salutation(goal)) and not gone():
        return dict(status="ask", say=opened(session, head), calls=0, steps=[], report=True, addressed=True)
    last, before = None, goal
    if agents.asks_only(goal):                  # what an agent is doing, or a stop, waits for nothing
        handed(session, session.address_sent)
    else:
        if last := whole(session, goal, gone, lambda last: getattr(agents.hub.apps.get(wake_target(last.head)), "joins_late", False) is True):
            if (first := last.after) and first.failed:
                last.failed = True
                return dict(status="stopped", say="", calls=0, steps=[], addressed=True)       # the beginning did not get there, and he was told: its end alone helps nobody
            with _LOCK:
                if first and first.refused:
                    if choosing(session) and agents.add_to_choice(last.body):
                        last.left, last.refused = True, first.refused
                        return dict(status="stopped", say="", calls=0, steps=[], addressed=True)       # it goes with the beginning, once he has chosen
                    last.body, last.before = f"{first.all} {last.body}", ""
                body = last.body
            goal = f"{last.head}, {body}"
            if goal != before:
                session.push(t="working", text=goal)
    if back := recall.within(goal):          # he took it back, or gave it to another app, in the same breath
        front, _, what = back
        with agents.lock:
            step = None if gone() else agents.direct_request(front, entered=entered)
        if step is not None and step["act"] in ("ask", "new"):
            flight = recalls.begin(step)
            if flight.take(what):
                recalls.stayed(flight, what)
            flight.done(False)
            agents.direct_clear(step)
            return dict(status="stopped", say="", calls=0, steps=[], addressed=True, **recalls.words(flight))
    # A stale turn must not take a choice that belongs to a newer turn.
    with agents.lock:
        if gone():
            return dict(status="stopped", say="", calls=0, steps=[], addressed=True)
        if last and last.before:
            step = agents.direct_addition(f"{last.head}, {last.before} {body}", body, last.after and last.after.chat, entered=entered)
        else:
            step = agents.direct_request(goal, entered=entered)
        if last and step is not None and not last.left:
            step.late = lambda: leaves(last, body)
    if step is None:
        return dict(status="ask", say="I lost the address when you continued; say the agent’s name before the task.", calls=0, steps=[], report=True, addressed=True) if goal != before else None
    app = step["app"]
    label = NAMES[app]
    if step["act"] == "both":
        label += " and " + NAMES[step.other]
        # No single previous chat can safely own a continuation.
        with _LOCK:
            if session.address_sent is last:
                session.address_sent = None
    event = dict(t="agent", app=label, id=uuid.uuid4().hex)
    answering = bool(REPLY.fullmatch(step["text"]))

    def local_question():
        return session.pending or session.address_doubt or session.address_open

    if answering and local_question():
        return dict(status="ask", say="Please answer my open question first.", calls=0, steps=[], report=True, addressed=True)

    if step["act"] == "clarify":
        recalls.unclear = time.monotonic()      # "not Hermes, OMP" says where it should go
    flight = recalls.begin(step) if step["act"] in ("ask", "new") else None
    if flight and last and not last.left:
        with _LOCK:
            flight.body, last.flight = f"{flight.body} {last.body[len(body):]}".strip(), flight

    def cancelled():
        return (gone() or bool(flight and flight.withdrawn) or answering and local_question() or session.terppilot.halted or session.from_phone()
                or session.host.addons.get("agents") is not agents
                or bool(getattr(session.terppilot, "guest", None)) or native.locked() is not False)

    if flight:
        cancelled.flight = flight

    def stopped():
        agents.direct_clear(step)
        late = flight and recalls.finish(flight, False)
        if late and not (flight.late == "stop" and getattr(agents, "stop_notice", str)()):
            recalls.tell(*late)                 # too late: he is told, and not left to think that it was stopped
        session.push(**event, do="status", state="stopped", step="Stopped", ok=False)
        return dict(status="stopped", say="", calls=0, steps=[], addressed=True, **recalls.words(flight))

    if cancelled():
        return stopped()
    action = step["act"]
    def progress(label):
        if not cancelled():
            session.push(**event, do="progress", step=label, phase=2 if label == "Sending" else 1)

    progress({"status": "Checking status", "cancel": "Stopping"}.get(
        action, "Finding project" if app == "t3" else "Finding chat"))
    result = {}
    try:
        if cancelled():
            return stopped()
        rules = agents.session_rules() if action == "status" else None
        result = agents.direct_run(step, cancelled=cancelled, prepare=prepare, progress=progress)
        if cancelled() or result["status"] == "stopped":
            return stopped()
        say, status = result["say"], result["status"]
        if status == "ask" and step.late and choosing(session):
            with _LOCK:
                last.left, more = True, last.body[len(body):].strip()
            if more:
                agents.add_to_choice(more)
        if last:
            last.refused, last.failed, last.chat = time.perf_counter() if status == "ask" else 0.0, status == "fail", agents.where_to(app)
    except Exception:
        if last:
            last.failed = True
        if cancelled():
            return stopped()
        say, status = f"I couldn't verify the result in {NAMES[app]}. I haven't retried.", "fail"
    if cancelled():
        return stopped()
    if flight and (late := recalls.finish(flight, status == "done")):
        session.push(**event, do="status", state=status, step="Sent" if status == "done" else "Couldn’t verify", ok=status == "done")
        return dict(status=late[1], say=late[0], calls=0, steps=[], report=True, addressed=True)
    handoff = {"landed": "Sent", "queued": "Accepted" if app == "omp" else "Queued"}.get(
        getattr(step, "receipt_state", None), "Checking delivery")
    summary = {"ask": "Which one?", "answer": result.get("activity", "Status checked"),
               "done": "Stop requested" if action == "cancel" else handoff}.get(status, result.get("activity", "Couldn’t verify"))
    if status == "done" and result.get("chat"):
        summary += " · " + result["chat"]
    session.push(**event, do="status", state=status, step=summary, ok=status in ("answer", "done"))
    if wake_request is not None and (row := getattr(step, "status_row", None)):
        # Keep this local. A connection can take long enough for a session
        # to be renamed, replaced or hidden. Never replay the original action.
        def still_visible():
            try:
                return (session.host.addons.get("agents") is agents and agents.hub is step.hub
                        and agents.hub.apps.get(app) is step.adapter and not agents.off.is_set()
                        and bool(agents.still_open(row, allow_closed=True)))
            except Exception:
                return False
        wake_request.still_visible = still_visible
    reply = dict(status=status, say=say, calls=0, steps=[], report=True, addressed=True)
    if action == "status" and status == "answer":
        reply["_status_scope"] = (id(agents), rules)
    return reply
