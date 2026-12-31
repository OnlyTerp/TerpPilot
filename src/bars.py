"""What he said not to do while it works: "don't save it", "don't send it", "don't delete that". The job goes on without it.

Every step that saves, sends or deletes passes let_out() right before its press. His words and that moment share one lock, so each such step was either held or is known to be out,
and then he hears that it was too late.

An order of several parts runs as several requests, one behind the other, or as one that a model leads. All that he said since its first word holds until its end: each part begins with new_order(), which
goes by the time he spoke and not by the time that part began. "Without the mail" and "leave the file" take back one part, see takeback.py: every step of that part is held.
"""
import json
import re
import threading
import time

import effects
import takeback
import words

SENDS = re.compile(r"(?i)^\W*(?:submit|reply|share|forward|tweet|antworten|teilen|weiterleiten|responder|compartir|reenviar|partager|transférer|compartilhar|partilhar|encaminhar|rispondi|condividi|inoltra)\b")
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
    if do == "file" and step.get("act") in ("change", "edit", "replace", "write", "create", "new"):
        out.add("save")
    if step.get("send") is True:
        out.add("send")
    way = " ".join(str(step.get(k) or "") for k in ("do", "act", "how")).replace("_", " ")
    for kind, rule in ORDERS.items():
        if rule.search(way):
            out.add(kind)
    if do == "agent" and not step.get("act") and step.get("text"):
        out.add("send")
    return out


# These change nothing: they only look, or bring something to the front. A habit starts the parts, and each of them passes here itself
LOOKS = {"habit", "look", "scroll", "window", "tab", "answer", "ask", "fail", "done", "peek", "wait", "think", "read"}
READS = {"find", "recent", "read", "list", "show", "status", "search", "folder"}


def about(step, window, what, some):
    """Which of these parts of his order is this step about? By the words that only that part has, or by what it does, if no other part does that."""
    if len(some) < 2:
        return list(some)
    row = (getattr(window, "rows", None) or {}).get(step.get("id")) or {}
    text = json.dumps({k: v for k, v in step.items() if k not in ("ms", "id", "do")}, ensure_ascii=False, default=str)
    said = {takeback.stem(w) for w in takeback.tokens(f"{step['do']} {text} {row.get('label') or ''} {what or ''}")}
    has = {p: takeback.called(p) for p in some}
    own = {p: {w for w in has[p] - set().union(*(has[q] for q in some if q is not p)) if w not in takeback.SMALL and w not in takeback.VERB} for p in some}
    if step["do"] in ("click", "point", "menu", "key"):          # the name of a button is a verb as well
        own = {p: own[p] | ({w for w in has[p] if w in takeback.VERB and "press" in takeback.groups(p)} - set().union(*(has[q] for q in some if q is not p))) for p in some}
    hits = {p: len(own[p] & said) for p in some}
    if most := max(hits.values()):
        return [p for p in some if hits[p] == most]
    does = {takeback.VERB[w] for w in said if w in takeback.VERB} | ({"write"} if step["do"] in ("set", "type") else set())
    mine = [p for p in some if takeback.groups(p) & does]
    return mine if len(mine) == 1 else []


class Bars:
    def __init__(self):
        self.said, self.unbarred = {}, {}   # save, send, delete: when he said it, his words, and whether it holds only until the brain knows them; the same of what holds no more
        self.lock, self.leaving, self.gone_out = threading.RLock(), None, []      # the step of such a kind that is on its way, and those that are done
        self.weighed = set()                # what the step is that he is being asked about
        self.heard = []                     # all that he said of this kind since the order began: (when, kinds he forbids, kinds he orders, his words, does a delete hold for good, the part it was said to)
        self.since, self.goal = 0.0, ""     # when the order at work began, and its words then
        self.fresh = lambda: ()             # what he has said this moment and nobody has looked at yet: that takes a few thousandths of a second, and a step can be just as fast
        self.passing = set(), None          # the step that was let out last: its kinds, and whether it is about something that he took back
        self.at_part, self.held = "", set()     # the part whose step passed here last, and those of which something was held

    def hears(self, said, began, kinds=frozenset(), wants=frozenset(), firm=False, bound=None):
        """What he says while an order is under way, by the time he said it. The other listener's version of it stands beside it and says the same."""
        with self.lock:
            self.heard.append((began, set(kinds), set(wants), said, firm, self.at_part if bound is None else bound))

    def its_own(self, said):
        """Are these the words of the order itself? "Skip the ad" takes nothing out of "skip the ad"."""
        return f" {' '.join(words.clean(said))} " in f" {' '.join(words.clean(self.goal))} "

    def reading(self):
        return [x for x in self.fresh() if not self.its_own(x)]

    def took(self, said):
        """Were these words only about what to leave out of the order, and is that seen to?"""
        back = takeback.read(said)
        return bool(back and back.only and any(x[3] == said for x in self.heard))

    def parts(self, goal):
        """The parts of the order at work. What he added while it ran stands behind it, and what he takes back there is no part."""
        goal = str(goal or "")
        if not self.goal or not goal.startswith(self.goal):
            return takeback.split(goal)
        return takeback.split(self.goal) + [x for x in takeback.split(goal[len(self.goal):]) if not takeback.read(x)]

    def meant(self, back, part, bound, step=None, window=None):
        """Is this part taken back, or for a step: this step of it? "Not Carla" holds what writes, copies or presses Carla, and the other names of that part go in."""
        if not back.hits(part, bound):
            return False
        if step is None or not back.one_of(part):
            return True
        text = json.dumps({k: v for k, v in step.items() if k not in ("ms", "id", "do")}, ensure_ascii=False, default=str) + " " + str((getattr(window, "rows", {}).get(step.get("id")) or {}).get("label") or "") * (step["do"] in ("click", "point"))
        said = takeback.tokens(text)
        return back.names <= {takeback.stem(w) for w in said} and not ({"out", "off"} & set(said) or any(takeback.VERB.get(w) == "delete" for w in said))         # taking Carla out again is what he wants

    def off(self, part, step=None, window=None):
        """His words that take this part back, or "". His last word about it counts. step: only if they are about this step of it."""
        out = ""
        with self.lock:
            heard = sorted((x for x in self.heard if x[0] > self.since and not self.its_own(x[3])), key=lambda x: x[0])
        for _, _, _, said, _, bound in heard:
            if (back := takeback.read(said)) and self.meant(back, part, bound, step, window):
                out = said
            elif out and takeback.wants(said, part):
                out = ""
        return out

    def holds(self, step, window, goal, what=""):
        """Is this step about a part that he took back? Gives his words. Costs nothing as long as he said nothing."""
        if step["do"] in LOOKS or str(step.get("act") or "") in READS:
            return ""
        some = self.parts(goal)
        mine = about(step, window, what, some)
        self.at_part = mine[0] if len(mine) == 1 else ""
        for said in self.reading():
            if (back := takeback.read(said)) and any(self.meant(back, p, self.at_part, step, window) for p in mine):
                self.held.update(p for p in mine if back.hits(p, self.at_part) and not back.one_of(p))
                return said
        if not self.heard:
            return ""
        for part in mine:
            if said := self.off(part, step, window):
                if not takeback.read(said).one_of(part):
                    self.held.add(part)
                return said
        return ""

    def forbid(self, kinds, wants, said, began, firm=False):
        """"Don't save it": from now on no step of that kind is let through. Gives those it comes too late for. firm: only one part of the order deletes, so that one is meant for good."""
        with self.lock:
            if kinds or wants:
                self.hears(said, began, kinds, wants, firm)
            for kind in wants - kinds:
                if kind in self.said and began > self.said[kind][0]:
                    del self.said[kind]
                    self.unbarred[kind] = began, ""
            for kind in kinds:
                at, words_then = self.unbarred.get(kind, (-1e9, ""))
                if began <= at or words_then == words.clean(said) and began - at < 5:
                    continue                    # the slower listener writes down what is settled by now
                self.said[kind] = began, said, kind == "delete" and not firm or kind in wants
            late = [d for d in [*self.gone_out, *([self.leaving] if self.leaving else [])] if d.kinds & kinds and not d.told] if kinds else []
            for d in late:
                d.told = True
        return late[-1:]

    def told(self):
        """The brain knows his words now. What it deletes after that, he means: "delete these, but not that one"."""
        with self.lock:
            for kind in [k for k, (_, _, once) in self.said.items() if once]:
                at, said, _ = self.said.pop(kind)
                self.unbarred[kind] = at, words.clean(said)

    def new_order(self, began, goal="", part=False, others=False):
        """A new request. What he said about the one before does not hold for it, only what he said since it began.
        part: it is the next part of an order that began then. others: an order of several parts waits for this one to end, and what he said about that is still needed."""
        with self.lock:
            self.passing = set(), None
            self.since, self.goal, self.at_part = began or time.perf_counter(), str(goal or ""), goal if part else ""
            self.said, self.unbarred = {}, {}
            for at, kinds, wants, said, firm, _ in sorted(self.heard, key=lambda x: x[0]):
                if at > self.since:
                    for kind in wants - kinds:
                        if self.said.pop(kind, None):
                            self.unbarred[kind] = at, ""
                    for kind in kinds:
                        self.said[kind] = at, said, kind == "delete" and not firm or kind in wants
            if not (part or others):
                self.heard = [x for x in self.heard if x[0] > self.since]
                self.held = set()
            if not part:
                self.gone_out = []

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

    def heed(self, kinds, holds=None):
        """holds: gives his words if this step is about a part that he took back, see holds()."""
        bar = self.barred(kinds) or kinds and next(((0, x) for x in self.reading() if words.forbids(x)[0] & set(kinds)), None)
        if said := bar[1] if bar else holds and holds():
            if self.at_part:
                self.held.add(self.at_part)
            raise Said(f"not done: he has just said {json.dumps(said[:80], ensure_ascii=False)}. Leave that out, also by any other way, and go on with the rest of his request")

    def again(self):
        """The same look once more, right before the thing itself, where a step takes a while from being let out to that: see door.before_effect. He may have said it since."""
        kinds, holds = self.passing
        self.heed(kinds, holds)

    def let_out(self, kinds, name, count, save=None, holds=None, slow=False):
        """The last moment to hold it. Whoever says "don't" after that hears that it was too late.
        slow: a part of the program does it, and looks once more right before the thing itself, see again()."""
        with self.lock:
            self.heed(kinds, holds)
            self.passing = (kinds, holds) if slow else (set(), None)
            self.leaving = Leaving(kinds, name, count, save) if kinds else self.leaving
            return self.leaving if kinds else None

    def is_out(self, leaving, before, ok, count):
        self.passing = set(), None
        if leaving:
            with self.lock:
                self.leaving = before
                if ok:
                    self.gone_out.append(leaving)
                leaving.end(ok, count)
