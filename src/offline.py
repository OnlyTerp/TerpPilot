"""Started without its model: on a train, before the model server at home is up, before he has signed in, or with none chosen yet. What needs no model works at once, the rest is answered honestly, and the brain joins by itself.

    Absent    sits where the planner will be. It never reads or asks anything, it only says that nobody is there
    Limited   looks every few seconds whether the model answers, brings the real planner, and says so on the bar

Nothing here goes to another service than the one he chose: it knocks at that one's door, as line.py does.
"""
import threading
import time

import accounts
import brain as brains
import choices
import fallback
import line
import parts
import spare
import whynot

LOOK, MOST = 2, 30                 # seconds before trying again; doubled up to MOST
ANYWAY = 20                        # seconds in which a button lets him try all the same: longer, and Talk would be gone for that
GLANCE = 1.15                      # leave time for the bar and the start of speech
SLOW = "The model has not answered yet. I'll keep checking. Short commands still work."


def problem(e, role="brain", model=None):
    """Use the service's words only for classification. Never quote its response or a credential."""
    m = model or parts.now()[role]
    name = parts.where(m)[0]
    if why := line.reason(e):
        return why, ""
    if isinstance(e, line.Away):
        return ("" if str(e) == str(line.Away(parts.where(m))) else str(e)), ""
    status = getattr(e, "status_code", 0) or 0
    text = whynot.chain(e)
    kind = "out" if status == 401 else whynot.kind(text, status)
    if kind == "certificate":
        return whynot.of_service(kind, name, home=parts.at_home(m)), ""
    if isinstance(e, brains.Down):
        return str(e), m["use"] if kind == "out" and name in whynot.PROGRAM else ""
    if name in whynot.PROGRAM and kind and (why := whynot.of_plan(kind, name, text)):
        return why, m["use"] if kind == "out" else ""
    if status:
        return whynot.from_service(e, name, m.get("model"), m.get("key"))[0], ""
    if line.BROKEN.search(text) or isinstance(e, OSError):
        return "", ""
    return brains.plainly(e), ""


def wants(m, known=None):
    """What only he can put right before this planner answers: (what is wrong, the button that helps), or nothing. known: how the sign-ins are, where that was asked a moment ago."""
    if m["use"] == "none":
        return "Nothing is connected yet that thinks for me.", "connect"
    if m["use"] == "api" and not parts.key(m["key"]):
        return "Your key is missing.", "key"
    if m["use"] in accounts.NAMES and (how := accounts.required(m["use"]) if known is None else known.get(m["use"], "in")) not in ("in", "unknown"):
        head, _, click = accounts.words(m["use"], how)
        return head + ".", m["use"] if click else ""
    return ()


def home(m):
    """What his own model server on this PC is called, or nothing if this model is somewhere else."""
    if m["use"] != "local" or not parts.at_home(m):
        return ""
    _, host, port = parts.where(m)
    return choices.SERVERS.get(f"http://127.0.0.1:{port}/v1") or f"The model server on port {port}"


def start_server(name):
    """The server is unreachable. We have no evidence against the selected model."""
    if name == "Ollama":
        return "Start Ollama from the Windows Start menu"
    if name == "LM Studio":
        return "Start the server in LM Studio's Developer tab"
    return f"Start {'the server' if name.startswith('The ') else name} or check the port in Settings under Brain"


def place(role, s=None):
    """Where this part is asked, as parts.reaches() lists it."""
    s = s or parts.now()
    return (parts.VOICE if s["voice"]["use"] == "chatgpt" else None) if role == "voice" else parts.where(s[role])


def unless(gone, role, build):
    """Builds this part, but not where it is known already that nothing answers: finding that out once more takes seconds."""
    def built():
        if (at := place(role, spare.setup(role))) in gone:
            raise line.Away(at)
        return build()
    return built


def later(who, how, gone):
    """Can this sign-in only be done once the connection is back? Then the start does not wait for it."""
    return how in ("out", "key", "metered", "unverified") and (parts.VOICE if who == "chatgpt" else parts.where(dict(use=who))) in gone


def spares(s, role):
    """Is there a second model, see spare.py, that can stand in for this part now?"""
    if spare.setup(role):
        return True
    return bool(s.spare.could(role, line.Away(place(role)))) and line.reaches(*parts.where(parts.now()["spare"])[1:])


def lacks(s, gone):
    """The planner is there, and another part is not. One line for him."""
    if not gone or getattr(s, "limited", None):
        return ""
    waits = place("thinker") in gone and not spares(s, "thinker")
    out = ["hard questions have to wait"] * waits + ["the live voice does too" if waits else "there is no live voice yet, but you can type"] * (place("voice") in gone)
    return f"{home(parts.now()['thinker']) or place('thinker')[0] if waits else place('voice')[0]} does not answer, so {' and '.join(out)}" if out else ""


class Absent(brains.Warm):
    """Nobody is there. Session.mend hears of it at once and asks Limited what to do."""
    long, cut = brains.LONG, 0

    def __init__(self, limited):
        self.limited = limited

    def ask(self, text, on_text=None, picture=None):
        error = brains.Down("There is no model yet.")
        error.waiting = self.limited
        raise error

    def gone(self):
        return False

    def kill(self):
        """There is no program behind it that could be ended."""

    close = kill


class Limited:
    """The time until the planner is there."""

    def __init__(self, session, why="", fix=""):
        self.s, self.brain, self.mine = session, Absent(self), None         # mine: his own TerpPilot. Another program's can stand in its place for a while
        self.over, self.nudge, self.back, self.news = threading.Event(), threading.Event(), threading.Event(), threading.Condition()
        self.coming, self.looks, self.failed = False, 0, 0      # is the planner starting; how often it was looked; how often something answered and it was still no use
        self.asked = False              # offer a fresh request; never queue his words or a previous approval
        self.shown = bool(why)
        self.offered = None             # the button to try anyway, while it is on the bar
        self.why, self.fix = why, fix   # what is wrong besides the connection, and whose sign-in would help
        self.failed = bool(why)         # it was asked at the start already

    def begin(self):
        self.mine = self.s.terppilot
        threading.Thread(target=self.watch, daemon=True, name="offline").start()

    # ---- what he is told --------------------------------------------------
    def text(self):
        """The answer to a request that needs the model."""
        text = self.explain()
        if parts.now().get("spare") and not spare.setup("brain") and self.s.spare.could("brain", brains.Down(text), asked=True):
            return text + " To use your spare model instead, say “use my spare brain”."
        now = parts.now()
        if now["brain"]["use"] != "none":
            other = next((m for m in fallback.known(now, plans=False) if parts.where(m) != parts.where(now["brain"])), None)
            if other:
                return text + f" You can switch to {fallback.name(other)} in Settings under Brain."
        return text

    def explain(self):
        m = parts.now()["brain"]
        if m["use"] == "none":
            return "That needs something that thinks for me: your ChatGPT or Claude plan, a key, or a model of your own. Click Connect. Short commands work without it."
        if not self.shown and self.asked and not self.looks:
            return SLOW
        if (busy := whynot.soon(self.why)) and "Ask me again in about" not in self.why and "seconds." not in self.why:
            return f"{busy}, so only short commands work now. I keep trying, and the rest works again by itself."
        if self.fix in accounts.NAMES:
            return f"That needs your {accounts.NAMES[self.fix]} plan. {self.why} {'Click Sign in: it gets that first. ' if 'missing' in self.why else ''}Short commands work without it."
        if self.fix == "key":
            return f"That needs your key. Click Set key, then New, and name it {m['key']}. Short commands work without it."
        if self.why:
            return f"{self.why} Short commands still work."
        if name := home(m):
            return f"{name} does not answer, so only short commands work now. {start_server(name)}. I reconnect automatically."
        if m["use"] == "local":
            return f"I cannot reach {parts.where(m)[0]}, so only short commands work now. Start the server on that PC and check its address in Settings under Brain."
        return f"I cannot reach {parts.where(m)[0]}, so only short commands work now. The rest works again by itself once it is back."

    def card(self):
        """What the bar shows meanwhile."""
        m = parts.now()["brain"]
        own, busy = home(m), whynot.soon(self.why)
        if m["use"] == "none":          # that is what he chose, so nothing is wrong and he is not told of it before he needs it
            return dict(t="limited", on=True, text="Connect ChatGPT or Claude", sub="For longer tasks, now or later", fix="connect", owed=True)
        if busy:
            sub = "Short commands work. I keep trying"
        elif self.fix == "key":
            sub = f"Click New there, name it {m['key']}"
        elif self.fix:
            sub = "For longer tasks, now or later"
        elif self.why:
            sub = "Only short commands work until then"
        elif own:
            sub = "Short commands work. " + start_server(own)
        elif m["use"] == "local":
            sub = "Short commands work. Check the server on the other PC"
        else:
            sub = "Short commands work. Hotel Wi-Fi? Sign in to it" if self.offered else "Short commands work, the rest when it is back"
        return dict(t="limited", on=True, text=busy or self.why.rstrip(".") or (f"{own} does not answer" if own else f"No connection to {parts.where(m)[0]}"), sub=sub, fix=self.fix or ("anyway" if self.offered else ""), owed=bool(self.fix))

    def offer(self):
        """He asked, and nothing answers for a while now. What is looked at from here is not all there is, such as a way out of a company's network: he may know better."""
        def over():
            self.offered = None
            if not self.over.is_set() and self.absent():
                self.s.push(**self.card())
        if self.offered or self.why or self.looks < 3 or line.blind or home(parts.now()["brain"]):
            return
        self.offered = threading.Timer(ANYWAY, over)
        self.offered.daemon = True
        self.offered.start()
        self.s.push(**self.card())

    # ---- bringing it back -------------------------------------------------
    def absent(self):
        return self.mine.brain is self.brain

    def set(self, **now):
        with self.news:
            self.__dict__.update(now)
            self.news.notify_all()

    def watch(self):
        with line.changes(self.nudge):
            if self.failed:
                self.nudge.wait(LOOK)
            delay = LOOK
            while not self.over.is_set() and self.absent():
                self.nudge.clear()
                if parts.now()["brain"]["use"] == "none":
                    self.nudge.wait(MOST)
                    continue
                self.set(coming=True)
                try:
                    joined = self.join()
                except Exception as e:
                    joined = self.trouble(*problem(e), e)
                self.set(coming=False, looks=self.looks + 1, failed=0 if joined else self.failed + 1)
                if joined:
                    break
                if not self.nudge.wait(delay):
                    delay = min(MOST, delay * 2)
                else:
                    delay = LOOK
        if not self.over.is_set():
            self.done()

    def join(self):
        """One probe, with no request of his attached. A late answer cannot replace a new choice."""
        s, setup, addons = self.s, parts.now(), self.s.host.addons
        seat = spare.setup("brain")
        model = (seat or setup)["brain"]
        def failed(why, fix, e=None):
            if self.nudge.is_set() or self.over.is_set() or parts.now() is not setup or spare.setup("brain") != seat:
                return False
            if seat:
                s.spare.fails("brain", brains.Down(why or "It isn't answering."))
                return False                    # keep checking the primary, not the failed spare
            return self.trouble(why, fix, e)
        errors = []
        if model["use"] == "api" and (lacking := wants(model)):
            return failed(*lacking)
        if not line.reaches(*parts.where(model)[1:], wait=GLANCE, errors=errors):
            reasons = {line.reason(e) for e in errors}
            return failed(reasons.pop() if len(reasons) == 1 else "", "")
        if model["use"] != "api" and (lacking := wants(model)):
            return failed(*lacking)
        if self.over.is_set() or not self.absent():
            return False
        try:
            fresh = s.new_brain()
        except Exception as e:
            return failed(*problem(e, model=model), e)
        with self.mine.busy:
            late = parts.now() is not setup or s.host.addons is not addons or spare.setup("brain") != seat
            mine = not self.over.is_set() and not late and self.absent()
            if mine:
                self.mine.brain, s.goals, self.mine.sent = fresh, 0, 0
        if not mine:
            fresh.close()
        return mine or not self.absent()

    def trouble(self, why, fix, e=None):
        """It answers, and still does not work. He is told once what it is."""
        if self.over.is_set() or not self.absent():
            return False
        if e:
            self.s.log("note", text=f"no brain yet: {whynot.note(e)}")
        new = not self.shown or (why, fix) != (self.why, self.fix)
        self.why, self.fix, self.shown = why, fix, True
        if new:
            self.s.push(**self.card())
        return False

    def done(self):
        """The planner is there, or he picked another one. What else could not start is tried now."""
        s, mine, stands = self.s, parts.now()["brain"], spare.setup("brain")
        name = parts.where(stands["brain"] if stands else mine)[0]
        if s.limited is not self:
            return
        s.limited = None
        if self.shown or self.asked:
            text = "Your spare model is ready" if stands else "The model is ready again"
            if self.asked:
                text += ". Ask me again if you still want that."
            s.push(t="limited", on=False, text=text, sub=f"Until {parts.called(mine['model'])} works again" if stands else "", fix="")
            if self.asked and not s.active:
                s.speak(text)
        s.log("note", text=f"the brain is there: {name}")
        self.back.set()
        for what, do in (("searcher", lambda: s.searcher or s.warm_search()), ("thinker", self.thinker), ("voice", self.voice)):
            try:
                do()
            except Exception as e:              # each of them is tried again when it is needed
                s.log("note", text=f"no {what} yet: {whynot.note(e)}")

    def thinker(self):
        s, setup = self.s, parts.now()
        if getattr(s, "background", False):
            if not s.thinker and not (s.waking and s.waking.is_alive()):
                s.warm_thinker()
            return
        new = None if s.thinker else s.new_thinker()
        if new and (s.thinker or parts.now() is not setup or self.over.is_set() or s.spare.closed.is_set()):       # a request was faster, he chose another one, or the program was closed: close() does not know this one any more
            new.close()
        elif new:
            s.thinker = new

    def voice(self):
        """The live voice, so that his first call need not wait for it."""
        s = self.s
        with s.door:
            if place("voice") and s.state != "live" and getattr(s.voice, "p", 1) is None:
                s.voiced()

    # ---- a request that needs it ------------------------------------------
    def follow(self, stopped):
        """The planner that can go on with a request, if it is there by now. Else what he is told, at once: his next short command must not stand in line behind this one."""
        end = time.monotonic() + GLANCE
        with self.news:
            while not self.failed and self.absent() and not stopped() and not self.over.is_set() and time.monotonic() < end:
                self.news.wait(.04)
            if stopped():
                return None
            if not self.absent():
                return self.mine.brain
            self.asked = True
        self.offer()
        raise brains.Down(self.text())

    def close(self):
        self.over.set()
        self.nudge.set()
        self.back.set()
