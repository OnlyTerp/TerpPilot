"""Final local requests only. No planner or inbound tool calls enter here."""
import re
import time
import uuid

import words

NAMES = {"hermes": "Hermes", "t3": "T3 Code", "omp": "OMP",
         "codex": "Codex", "claude": "Claude", "agy": "Antigravity", "tern": "Tern"}
# What starts a call without a key, beside his own phrase, once he has switched on "Start with a phrase"
WAKES = "Hey Hermes", "Hey OMP", "Hey T3 Code"
_NAME = r"(?:hermes|o[ .-]*m[ .-]*p|(?:t(?:ee|ea|e)?[ -]?(?:3|three)|tiki)[ -]?code)"
_GAP = r"[\s,.!?:;\u2026-]"           # what the speech model writes for a breath: "Hey! Use T3 Code", "Hey Hermes. Draft a test plan"
_WAKE = re.compile(rf"(?i)^\W*hey{_GAP}+(?:(?P<verb>use|ask|tell){_GAP}+)?(?P<app>{_NAME})(?![\w-])")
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
WENT_ON = 2.0           # so soon after a request the rest of it may still come


# One such word behind the address, and nothing else, is what the speech model makes of a breath, or the first word of what comes after it
_STUB = re.compile(r"(?i)(?:you|thank you|hey|hi|hello|and|to|in|on|a|the|i|it|so|for|of|oh|um|uh|we're|where's|let's|it's|please)\W*")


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
    return bool(words.clean(text)) and not (mentions(text) or words.is_stop(text) or words.only_answer(text) or words.is_um(text)
                                            or words.is_nod(text) or words.is_goodbye(text) or words.mode(text))


def joined(session, text, may=True):
    """What he says after "What should Hermes do?" is for Hermes. Another request, a stop or a no is not, and ends the wait."""
    if not session.address_open:
        return text
    (head, until), session.address_open = session.address_open, None
    return f"{head}, {text}" if may and time.monotonic() < until and belongs(text) else text


def followed(session, text, began):
    """The end of a request that is on its way already goes to the same app, and not to somebody who knows nothing of it. began: when he began to say it."""
    head, body, ended = session.address_sent or ("", "", 0.0)
    return f"{head}, {text}" if head and 0 <= began - ended < WENT_ON and belongs(text) and words.goes_on(body, text) else text


def sent(session, text, ended):
    """Remembers for a moment what goes to which app. ended: when he had said it."""
    head, body = parts(text)
    session.address_sent = (head, body, ended) if head and body else None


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
    import native
    import recall
    agents = session.host.addons.get("agents")
    if not agents or not candidate(session, goal):
        return
    goal = plain(goal)
    recalls, back = recall.of(session), recall.within(goal)
    if back:                                    # he took it back, or gave it to another app, in the same breath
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
    if (head := salutation(goal)) and not gone():
        return dict(status="ask", say=opened(session, head), calls=0, steps=[], report=True, addressed=True)
    # A stale turn must not take a choice that belongs to a newer turn.
    with agents.lock:
        if gone():
            return dict(status="stopped", say="", calls=0, steps=[], addressed=True)
        step = agents.direct_request(goal, entered=entered)
    if step is None:
        return
    app = step["app"]
    event = dict(t="agent", app=NAMES[app], id=uuid.uuid4().hex)

    flight = recalls.begin(step) if step["act"] in ("ask", "new") else None

    def cancelled():
        return (gone() or bool(flight and flight.withdrawn) or session.terppilot.halted or session.from_phone()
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
    except Exception:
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
