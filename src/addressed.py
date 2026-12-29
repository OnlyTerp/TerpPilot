"""Final local requests only. No planner or inbound tool calls enter here."""
import re
import uuid

NAMES = {"hermes": "Hermes", "t3": "T3 Code", "omp": "OMP",
         "codex": "Codex", "claude": "Claude", "agy": "Antigravity", "tern": "Tern"}
# What starts a call without a key, beside his own phrase, once he has switched on "Start with a phrase"
WAKES = "Hey Hermes", "Hey OMP", "Hey T3 Code"
_NAME = r"(?:hermes|o[ .-]*m[ .-]*p|(?:t(?:ee|ea|e)?[ -]?(?:3|three)|tiki)[ -]?code)"
_WAKE = re.compile(rf"(?i)^hey[ ,]+(?:(?:use|ask|tell) +)?(?P<app>{_NAME})(?![\w-])")
_MENTION = re.compile(rf"(?i)(?<![\w-]){_NAME}(?![\w-])")
# This spoken name is also ordinary conversation. Require a clear instruction.
OMP_REQUEST = re.compile(r"(?i)(?<![\w-])(?:ask|tell) oh? my (?:pi|pie) to\b")


def named(phrase, last="or"):
    """"Hey Terp", "Hey Hermes" or "Hey OMP": the exact words that the microphone waits for, for him to read or hear."""
    some = [f"\u201c{x}\u201d" for x in (phrase, *WAKES)]
    return f"{', '.join(some[:-1])} {last} {some[-1]}"


def wake_target(text):
    match = _WAKE.match(text.strip())
    if match:
        name = match["app"].lower()
        return "hermes" if name == "hermes" else "omp" if name.startswith("o") else "t3"
    if (hey := re.match(r"(?i)^hey[ ,]+", text.strip())) and OMP_REQUEST.match(text.strip(), hey.end()):
        return "omp"
    return ""


OPENING_WAIT = 2.5


def salutation(text):
    """A bare agent name after Hey is an opening, never work on its own."""
    line = text.strip().rstrip(" .,!?:…")
    return line if re.fullmatch(rf"(?i)hey[ ,]+{_NAME}", line) else ""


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
    agents = session.host.addons.get("agents")
    if not agents or not candidate(session, goal):
        return
    # A stale turn must not take a choice that belongs to a newer turn.
    with agents.lock:
        if gone():
            return dict(status="stopped", say="", calls=0, steps=[], addressed=True)
        step = agents.direct_request(goal, entered=entered)
    if step is None:
        return
    app = step["app"]
    event = dict(t="agent", app=NAMES[app], id=uuid.uuid4().hex)

    def cancelled():
        return (gone() or session.terppilot.halted or session.from_phone()
                or session.host.addons.get("agents") is not agents
                or bool(getattr(session.terppilot, "guest", None)) or native.locked() is not False)

    def stopped():
        agents.direct_clear(step)
        session.push(**event, do="status", state="stopped", step="Stopped", ok=False)
        return dict(status="stopped", say="", calls=0, steps=[], addressed=True)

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
