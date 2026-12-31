"""What he said not to do while it works: "don't save it", "don't send it", "don't delete that". The job goes on without it.

Every step that saves, sends or deletes passes let_out() right before its press. His words and that moment share one lock, so each such step was either held or is known to be out,
and then he hears that it was too late.
"""
import json
import re
import threading
import time

import effects
import words

SENDS = re.compile(r"(?i)^\W*(?:submit|reply|share|forward|tweet|antworten|teilen|weiterleiten|responder|compartir|reenviar|partager|transférer|compartilhar|partilhar|encaminhar|rispondi|condividi|inoltra)\b")
KINDS = "save", "send", "delete"
ORDERS = dict(save=re.compile(r"\b(?:save|remember|export)\b"), send=re.compile(r"\b(?:send|ask|reply|post|submit|publish|share|forward)\b"), delete=re.compile(r"\b(?:delete|remove|erase|trash|forget|wipe|empty)\b"))


class Said(Exception):
    """He has just said not to do that. The text is for the brain."""


class Leaving:
    """A step that saves, sends or deletes, from the moment it is let through. It can no longer be held then, only be taken back."""

    def __init__(self, kinds, name, count, save=None):
        self.kinds, self.name, self.count, self.save = kinds, name, count, save
        self.over, self.ok, self.told, self.last = threading.Event(), False, False, count

    def end(self, ok, count):
        self.ok, self.last = ok, count
        self.over.set()

    def settled(self, wait):
        """Is it really done? A save that only brought up a question is not."""
        return self.over.wait(wait) and self.ok and not (self.save and self.save.state in ("asks", "no"))

    def back(self, past):
        """Would "undo that" bring back what this step did, and not only what was typed before it?"""
        return bool(past and past.offer(past.job) and any(
            self.count < d.n <= self.last and d.job == past.job and d.back and d.kind != "page" and not getattr(d.back, "nothing", False) for d in past.done))


def kinds(step, window, keeps="", what=""):
    """Does this step save, send or delete?"""
    do, out, what = step["do"], {"save"} if keeps else set(), str(what or "")
    if do in ("click", "point", "menu", "key", "set", "type"):
        labels = [what] if do in ("point", "key") else []
        if do in ("click", "point"):
            labels += [(window.rows.get(step.get("id")) or {}).get("label"), step.get("target")]
        elif do == "menu" and step.get("path"):
            labels.append(step["path"] if isinstance(step["path"], str) else step["path"][-1])
        elif do == "set":
            labels.append(step.get("value") if (window.rows.get(step.get("id")) or {}).get("role") in ("ComboBox", "TreeItem") else "")
        for label in filter(None, labels):
            kind = effects.effect(label)
            out |= {dict(post="send", hand="send").get(kind, kind)} & {"send", "delete"}
            if do != "key" and SENDS.search(str(label)[:80]):
                out.add("send")
        if do in ("key", "type") and re.match(r"Send |Press enter in |Type .*new line (?:may|can) send it$", what, re.S):
            out.add("send")
        if do == "key" and re.fullmatch(r"(?i)(?:\w+\+)*(?:delete|backspace|d)", step["keys"]) and what:
            out.add("delete")
        return out
    way = " ".join(str(step.get(k) or "") for k in ("do", "act", "how")).replace("_", " ")
    for kind, rule in ORDERS.items():
        if rule.search(way):
            out.add(kind)
    if do == "agent" and not step.get("act") and step.get("text"):
        out.add("send")
    return out


class Bars:
    def __init__(self):
        self.said, self.unbarred = {}, {}   # save, send, delete: when he said it, his words, and whether it holds only until the brain knows them; the same of what holds no more
        self.lock, self.leaving, self.gone_out = threading.RLock(), None, []      # the step of such a kind that is on its way, and those that are done
        self.held, self.tell = {}, None     # those that hold until HE says surely that it may go on, see Session.bar: kind and whether he knows that it was left out; and who tells him
        self.weighed = set()                # what the step is that he is being asked about

    def forbid(self, kinds, wants, said, began, held=False):
        """"Don't save it": from now on no step of that kind is let through. Gives those it comes too late for. held: nobody knows for certain who said it, so only he can lift it, and silence does not."""
        with self.lock:
            for kind in wants - kinds:
                if kind in self.said and began > self.said[kind][0]:
                    del self.said[kind]
                    self.held.pop(kind, None)
                    self.unbarred[kind] = began, ""
            for kind in kinds:
                at, words_then = self.unbarred.get(kind, (-1e9, ""))
                if began <= at or words_then == words.clean(said) and began - at < 5:
                    continue                    # the slower listener writes down what is settled by now
                self.said[kind] = began, said, kind == "delete" or kind in wants
                if held:
                    self.held.setdefault(kind, False)
            late = [d for d in [*self.gone_out, *([self.leaving] if self.leaving else [])] if d.kinds & kinds and not d.told] if kinds else []
            for d in late:
                d.told = True
        return late[-1:]

    def told(self):
        """The brain knows his words now. What it deletes after that, he means: "delete these, but not that one"."""
        with self.lock:
            for kind in [k for k, (_, _, once) in self.said.items() if once and k not in self.held]:
                at, said, _ = self.said.pop(kind)
                self.unbarred[kind] = at, words.clean(said)

    def new_order(self, began):
        """A new request. What he said about the one before does not hold for it, only what he said since it began."""
        with self.lock:
            since = began or time.perf_counter()
            self.said = {k: b for k, b in self.said.items() if b[0] > since}
            self.held = {k: h for k, h in self.held.items() if k in self.said}
            self.gone_out = []

    def free(self):
        """He said surely that it may go on, or clicked."""
        with self.lock:
            for kind in self.held:
                self.unbarred[kind] = time.perf_counter(), ""
                self.said.pop(kind, None)
            self.held = {}

    def barred(self, kinds):
        return next((self.said[k] for k in kinds if k in self.said), None)

    def asking(self, kinds):
        """Is the question that is open now about a step of these kinds?"""
        return bool(self.weighed & set(kinds))

    def went_out(self, kinds):
        with self.lock:
            late = [d for d in self.gone_out if d.kinds & kinds and not d.told]
            for d in late:
                d.told = True
        return late

    def heed(self, kinds):
        if bar := self.barred(kinds):
            for kind in [k for k in kinds if self.held.get(k) is False]:
                self.held[kind] = True
                self.tell and self.tell(kind)
            raise Said(f"not done: he has just said {json.dumps(bar[1][:80], ensure_ascii=False)}. Leave that out, also by any other way, and go on with the rest of his request")

    def let_out(self, kinds, name, count, save=None):
        """The last moment to hold it. Whoever says "don't" after that hears that it was too late."""
        with self.lock:
            self.heed(kinds)
            self.leaving = Leaving(kinds, name, count, save) if kinds else self.leaving
            return self.leaving if kinds else None

    def is_out(self, leaving, before, ok, count):
        if leaving:
            with self.lock:
                self.leaving = before
                if ok:
                    self.gone_out.append(leaving)
                leaving.end(ok, count)
