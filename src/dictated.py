"""The last few texts he dictated, to have them back: he stopped it, or they went into the wrong window or one that is closed.

    "Bring back what I just dictated"    types it once more, where his cursor is
    "The one before that"                takes that away again and types the one before it

They are in memory only, five at most and for an hour: in no file, no log and no request to a model. What he hears of one is when it was, how long it is and in which
program, never its words. dictate.py hands them over, and leaves out what was for a password box or a private window: see Dictation.guard() there.
Only his own words bring one back. A page, a model or another program cannot ask for it.
"""
import re
import threading
import time
from types import SimpleNamespace

import dictate
import native
import privacy
import reflex
import styles
import undo
from pc import Trouble
from privacy import Sure

MOST, AGE = 5, 3600
NONE = "I have nothing you dictated in the last hour. What is for a password box, a private window or an app you keep private is never kept"

_IT = (r"(?:(?:what|everything|the (?:text|words|thing)(?: that)?|(?:the )?last (?:text|thing|words)(?: that)?) (?:i|i've|i have) (?:just |last )?dictated(?: just now)?|"
       r"(?:my|the) (?:last |latest )?(?:dictation|dictated text))")
_HERE = r"(?: (?:again|back|once more|(?:in |into |right )?here|in this box))*"
GET = re.compile(rf"(?:bring back|bring|get back|get|give me back|give me|type|write|paste|put|put back|insert|restore|recover) {_IT}{_HERE}")
AGAIN = re.compile(r"(?:type|write) (?:that|it|this) again(?: (?:right |in )?here)?")               # what "that" is, only the moment tells
OLDER = re.compile(r"(?:(?:bring back|type|give me|put|i want|i mean|i meant) )?the (?:one|text|dictation) before(?: that| this| it)?(?: one)?")
NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
PICK = re.compile(rf"(?:bring back|type|write|paste|put|insert) (?:my |the )?dictation (?:number )?(?P<n>[1-9]|{'|'.join(NUMBERS)}){_HERE}")
LIST = re.compile(r"what (?:did i|have i) (?:just |last )?dictated?(?: (?:just now|lately|so far))?|(?:list|show(?: me)?) (?:my|the) (?:last )?dictations|what dictations do you (?:have|keep)")
FORGET = re.compile(rf"forget (?:{_IT}|(?:all )?(?:of )?(?:my|the) (?:last )?dictations|(?:all|everything)(?: that)? i(?:'ve| have)? dictated)")


def ago(seconds):
    n = int(seconds // 60)
    return "just now" if n < 1 else "a minute ago" if n < 2 else f"{n} minutes ago"


class Dictated:
    DO, PROMPT = {"dictated"}, ""               # the planner is not told of it: only his own words count

    def __init__(self, host):
        self.host, self.lock = host, threading.Lock()
        self.list, self.wiped = [], 0.0         # the newest first; what began before he last had something forgotten is not taken any more
        self.came, self.box = None, None       # the one that was brought back last, with its box, until he asks for something else
        self.other = 0.0                        # when he last asked for anything else

    # ---- what is kept
    def keep(self, text, began, hwnd):
        if privacy.secret(text):
            return
        app = next((p for (h, _), p in list(privacy.names.programs.items()) if h == hwnd), "")
        one = SimpleNamespace(text=text, at=time.time(), place=(app, native.title(hwnd) or "", privacy.names.sites.get(hwnd, ("", ""))[1]))
        with self.lock:
            if began > self.wiped:
                self.list = [one, *self.list][:MOST]
                self.came = self.box = None

    def texts(self):
        """Those that may still be here. An app that he had left alone since then takes its texts with it."""
        with self.lock:
            self.list = [x for x in self.list if time.time() - x.at < AGE and not privacy.names.hides(*x.place)]
            return list(self.list)

    def forget(self, since=0):
        with self.lock:
            self.wiped, self.list = time.time(), [x for x in self.list if x.at < since]
        self.came = self.box = None
        if past := undo.past(self.host):        # what takes one back again knows its letters
            past.forget("dictated", True)

    def close(self):
        self.forget()

    def stop(self):
        pass

    # ---- his words
    def quick(self, text, window=None):
        if GET.fullmatch(text):
            return Sure(do="dictated", act="put", n=1)
        if m := PICK.fullmatch(text):
            return Sure(do="dictated", act="put", n=NUMBERS.get(m["n"]) or int(m["n"]))
        if LIST.fullmatch(text):
            return Sure(do="dictated", act="list")
        if FORGET.fullmatch(text):
            return Sure(do="dictated", act="forget")
        if AGAIN.fullmatch(text) and (had := self.texts()) and had[0].at > self.other:          # else it means what somebody else typed
            return Sure(do="dictated", act="put", n=next((i for i, x in enumerate(had, 1) if x is self.came), 1))       # the one he has just had back
        if self.came and OLDER.fullmatch(text):
            return Sure(do="dictated", act="older")
        return None

    def noted(self, goal, r):
        """Another request is over: "that" and "the one before" are about something else now."""
        if not self.quick(reflex.plain(reflex.smooth(goal))):
            self.other, self.came, self.box = time.time(), None, None

    def serve(self, step, window):
        if not isinstance(step, Sure) or getattr(self.host.terppilot, "guest", None):
            raise Trouble("only his own words bring back what was dictated")
        act = step["act"]
        if act == "forget":
            self.forget()
            return "Done, I keep nothing of what you dictated. What is typed already stays where it is."
        had = self.texts()
        if not had:
            raise Trouble(NONE)
        if act == "list":
            return f"{len(had)} text{'s' * (len(had) > 1)} from the last hour. " + ". ".join(f"{n}: {self.called(x)}" for n, x in enumerate(had, 1)) + ". Click where it belongs and say: type dictation 1."
        if act == "older":
            n = next((i + 2 for i, x in enumerate(had) if x is self.came), 0) or next((i for i, x in enumerate(had, 1) if self.came and x.at < self.came.at), len(had) + 1)         # that one's hour may be over by now
            if n > len(had):
                raise Trouble("that was the oldest one I have")
        else:
            n = step["n"]
            if n > len(had):
                raise Trouble(f"there {'is only one' if len(had) == 1 else f'are only {len(had)}'}")
        return self.put(had, n, window, act == "older")

    @staticmethod
    def called(x):
        """Which one it is, without a word of it: this is said aloud and stands in the log."""
        n, app = len(x.text.split()), privacy.flat(x.place[0]).capitalize()
        return f"{n} word{'s' * (n != 1)}, {ago(time.time() - x.at)}" + f", in {app}" * bool(app)

    def put(self, had, n, window, instead):
        """Types it where his cursor is, after the same looks at the box as any dictation."""
        one, stays = had[n - 1], ""
        call = SimpleNamespace(desktop=SimpleNamespace(current=lambda: window, front=None), hands=self.host.hands, terppilot=self.host.terppilot)
        try:
            box = dictate.Box(call)
            box.own = [right for _, right in getattr(getattr(self.host.s, "dictation", None), "own", ())]
            if (what := styles.outward(self.host.terppilot, one.text, window, box.row)) and not self.host.approve(what):
                raise Trouble("it was not typed")
            old, self.box = self.box, None      # it goes only now that nothing keeps the next one from taking its place, and only where he is: he may be in another window by now
            if instead and old and not (old.here(self.host.s) and old.show("")):
                stays = " The other one is still there."
            box.show(box.fit(one.text))
        except dictate.NoBox as e:
            raise Trouble(f"{e}. I still have the text")            # with its capital: "click into" in small letters is an order to the brain, and plain.py takes it out

        def undone():
            if not box.here(self.host.s) or not box.show(""):
                raise undo.Left("The cursor is not behind that text any more, so I left it.")
        undo.note(self.host, "text", "the text you dictated", undone, do="dictated")
        self.came, self.box = one, box
        which = f" It is {'the last' if n == 1 else f'number {n}'} of {len(had)}: {self.called(one)}." if len(had) > 1 else ""
        more = " For an older one say: the one before that." if n < len(had) else ""
        if not (box.reads and box.owns(min(len(box.typed), 300))):
            return "I typed it, but I cannot read that box to make sure it is there." + which + stays + more
        return ("Here it is." + which + stays + more) if which or stays else None

    def told(self, step):
        return "Typed what you dictated" if step.get("act") in ("put", "older") else "What you dictated"
