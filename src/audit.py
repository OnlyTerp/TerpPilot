"""One final audit before done, for multi-part jobs and for every brain.

Extends Job.left() (ledger.py) and REVIEW (pilot.py): parses every part the user
asked for — including mid-job corrections (replacing only what they correct) and
take-backs (dropping what the user cancelled) — and verifies each active part
against durable host state:
  1. a saved file's content or modified time (exact paths only, never a disk walk)
  2. a window's real state (live controls, earlier seen pages, checked pre-commit steps)
  3. a receipt of a send (add-on receipt / confirmed commit, never sending twice)
  4. git state (HEAD commit, branch, upstream ref, or verified git step receipt)

Single-part uncorrected requests skip this in microseconds (zero extra brain calls).
"""
from dataclasses import dataclass, field
import json
import os
import re
import subprocess

import privacy
import proof
import tongue
import truth
import words

# Fast gate: if a single-turn English goal has none of these cues, it has at most one part.
MULTI_HINT = re.compile(
    r"(?i)(?:[,;]\s|[.!?]\s|\n|\b(?:and|then|also|plus|finally|afterwards?|actually|wait|sorry|"
    r"instead|rather|scratch|never\s*mind|forget|skip|without|except|cancel|leave\s+out|"
    r"don['\u2019]?t|do\s+not|no(?:pe)?\s*,|not\s+\w+|make\s+that|change\s+.+?\s+to|replace\s+.+?\s+with|i\s+meant?)\b)"
)

QUOTED = re.compile(r'"[^"]*"|\'[^\']*\'|\u201c[^\u201d]*\u201d')
ACTION_LEAD = (
    r"(?:set|fill(?:\s+in|\s+out)?|enter|put|type|write|create|make|update|edit|change|replace|rename|copy|move|"
    r"delete|remove|save|export|print|send|email|mail|message|reply|submit|post|publish|share|schedule|book|invite|"
    r"enable|disable|turn\s+(?:on|off)|(?:un)?(?:tick|check|select|mark|mute)|choose|pick|press|click|hit|"
    r"open|launch|start|switch\s+to|go\s+to|close|commit|push|pull|stage|stash|merge|checkout|add|insert|append|"
    r"sort|filter|run|build|test|apply|refresh|scroll|find|look\s+up|tell|ask)"
)
CORR_LEAD = (
    r"(?:actually|wait|sorry|oops|whoops|correction|scratch\s+that|no(?:pe)?\s*,|i\s+meant?|"
    r"make\s+that|change\s+that|use\s+.+?\s+instead|never\s*mind|don['\u2019]?t|do\s+not|skip|leave\s+out|forget|without|cancel)"
)
FIELD_PAIR = r"[A-Za-z][\w ]{0,24}\s+(?:to|with|as)\s+\S+"

SPLIT_SEP = re.compile(
    rf"(?i)(?:(?<!\bMr)(?<!\bMrs)(?<!\bMs)(?<!\bDr)(?<!\bSt)[.!?]\s+|;\s+|\n+|"
    rf",?\s+(?:and\s+then|then|and\s+also|and\s+finally|after\s+that|afterwards|finally)\s+|"
    rf",?\s+\band\s+(?=(?:{ACTION_LEAD}|{CORR_LEAD}|{FIELD_PAIR})\b)|"
    rf",\s+(?=(?:{ACTION_LEAD}|{CORR_LEAD}|{FIELD_PAIR})\b))"
)

TAKEBACK = re.compile(
    r"(?i)^\W*(?:(?:actually|wait|sorry|no(?:pe)?|oh|ok(?:ay)?)\b[\s,]*)*"
    r"(?:don['\u2019]?t|do\s+not|never\s*mind(?:\s+about)?|skip|leave\s+out|forget(?:\s+about)?|"
    r"cancel|without|scratch)\s+(.+?)\W*$"
)
CORRECTION = re.compile(
    r"(?i)(?:^\W*(?:actually|wait|sorry|oops|whoops|correction|no(?:pe)?\s*,|i\s+meant?|"
    r"make\s+that|change\s+that|instead)\b|\binstead(?:\s+of\s+.+)?\W*$|^\W*not\s+[^,]+,\s*)"
)

FILE_RE = re.compile(
    r"(?<![\w@])((?:[A-Za-z]:[\\/]|[.~]?[\\/])?[\w./\\-]*[\w-]+\."
    r"(?:txt|md|json|ya?ml|toml|py|js|ts|tsx|jsx|html|css|csv|xml|ini|cfg|log|pdf|docx|xlsx|pptx|sh|bat|ps1|gd|cs|rs|go))\b",
    re.I,
)
GIT_OPS = re.compile(
    r"(?i)\b(?:(commit)\w*|(push)\w*|(pull)\w*|(stash)\w*|(merge)\w*|(stage)\w*|"
    r"(?:(switch|checkout|create|new)\s+(?:to\s+)?(?:the\s+)?branch|branch\s+(?:to\s+)?))\b"
)
SEND_VERB = re.compile(
    r"(?i)\b(?:send|email|e-mail|mail|message|text|dm|reply|submit|post|publish|share|forward|invite|schedule|book)\b"
)
SAVE_ONLY = re.compile(
    r"(?i)^\W*(?:(?:please|now|just|then|and|click|press|hit|use)\s+)*(?:save(?:\s+(?:it|this|that|the\s+(?:file|changes|form|document|page|list)|changes))?|(?:ctrl|control)\s*\+\s*s)\W*$"
)
TOGGLE_ON = re.compile(
    r"(?i)^\W*(?:please\s+)?(?:enable|turn\s+on|switch\s+on|tick|check|select|unmute)\s+(?:the\s+)?(.+?)\W*$"
)
TOGGLE_OFF = re.compile(
    r"(?i)^\W*(?:please\s+)?(?:disable|turn\s+off|switch\s+off|untick|uncheck|unselect|deselect|mute)\s+(?:the\s+)?(.+?)\W*$"
)
FIELD_SET = re.compile(
    r"(?i)^\W*(?:please\s+)?(?:set|fill(?:\s+in|\s+out)?|change|update|make)\s+(?:the\s+)?([A-Za-z][\w ]{0,30}?)\s+(?:to|with|as)\s+(.+?)\W*$"
)
FIELD_PUT = re.compile(
    r"(?i)^\W*(?:please\s+)?(?:put|enter|type|write)\s+(.+?)\s+in(?:to)?\s+(?:the\s+)?([A-Za-z][\w ]{0,30}?)\W*$"
)
OPEN_RE = re.compile(
    r"(?i)^\W*(?:please\s+)?(?:open|launch|start|switch\s+to|go\s+to|bring\s+up)\s+(?:the\s+)?(.+?)\W*$"
)
FILE_WRITE = re.compile(
    r"(?i)\b(?:write|put|save|set|add|append|insert|update|edit|change)\s+(.+?)\s+(?:to|in|into)\s+(\S+)|"
    r"\b(?:update|edit|write|create|save|fill)\s+(\S+)\s+(?:with|to|containing)\s+(.+)"
)
GIT_BRANCH = re.compile(
    r"(?i)\b(?:branch|checkout|switch\s+to(?:\s+branch)?)\s+([A-Za-z0-9._/-]+)\b"
)
SEND_TO = re.compile(
    r"(?i:\b(?:email|e-mail|mail|message|text|dm|reply\s+to|send(?:\s+(?:it|this|that|the\s+\w+))?\s+to|tell)\s+(?:to\s+)?)"
    r"([A-Z][\w'-]*(?:\s+[A-Z][\w'-]*)?)\b"
)
CUE_ONLY = re.compile(r"(?i)^\W*(?:actually|wait|sorry|oops|whoops|no(?:pe)?|correction|instead)\W*$")
TRAILING_CUE = re.compile(r"(?i),?\s+\b(?:no(?:pe)?|wait|actually|sorry)\W*$")
GENERIC_VAL = re.compile(r"(?i)^(?:their\s+values?|the\s+values?|them|it|everything|all(?:\s+of\s+them)?)$")
NOT_RECIPIENT = {"it", "this", "that", "them", "the", "my", "me", "us", "a", "an", "file", "form", "page", "changes", "summary", "link", "update", "report", "notes"}
NON_ACTION = re.compile(r"(?i)^\W*(?:please|thanks|thank\s+you|ok(?:ay)?|yes|yeah|sure|alright)\W*$")
PREAMBLE_COLON = re.compile(r"^[^:\n]{2,60}:\s+")
FILE_DOS = {"filework", "openfile", "doc", "cells", "sys", "pick", "editor", "exactfile", "gdoc", "gsheet", "pdf"}
SEND_DOS = {"mail", "chat", "event", "agent", "tool"}
READ_ACTS = {"", "status", "waiting", "read", "more", "find", "list", "open", "show", "check", "where", "timers", "tell", "missed", "branch", "branches", "log", "who", "stashes", "conflicts", "projects", "diff"}


@dataclass
class Part:
    text: str
    kind: str
    target: str = ""
    value: object = ""
    old_values: list = field(default_factory=list)
    revised: bool = False
    dropped: bool = False
    way: bool = False


@dataclass
class Plan:
    parts: list
    revised: bool = False

    @property
    def active(self):
        return [p for p in self.parts if not p.dropped]

    @property
    def multi(self):
        real = [p for p in self.active if not p.way]
        return len(real) > 1 or self.revised


def _strip_quotes(s):
    s = str(s or "").strip()
    if len(s) >= 2 and ((s[0] == s[-1] and s[0] in "\"'") or (s[0] == "\u201c" and s[-1] == "\u201d")):
        return s[1:-1].strip()
    return s


def _split_clauses(text):
    """Split English instructions into clauses without breaking quoted strings or filenames."""
    text = " ".join(str(text or "").split())
    if not text:
        return []
    held = []
    masked = QUOTED.sub(lambda m: held.append(m[0]) or f"\x00Q{len(held) - 1}\x00", text)
    # Strip leading title header like "Order the cloud server: set Name to ..."
    if m := PREAMBLE_COLON.match(masked):
        rest = masked[m.end():]
        if re.match(rf"(?i)(?:{ACTION_LEAD}|{FIELD_PAIR})\b", rest):
            masked = rest
    raw = [c.strip(" ,;.") for c in SPLIT_SEP.split(masked) if c and c.strip(" ,;.")]
    restore = lambda s: re.sub(r"\x00Q(\d+)\x00", lambda m: held[int(m[1])], s)
    out = []
    lead_verb = ""
    carry = ""
    for chunk in raw:
        c = restore(chunk).strip()
        if not c or NON_ACTION.match(c):
            continue
        if CUE_ONLY.match(c):
            carry = f"{carry} {c}".strip() if carry else c
            continue
        if carry:
            c = f"{carry}, {c}"
            carry = ""
        # Strip a trailing ", no" / ", wait" that belongs to a following correction clause
        if out and CORRECTION.search(c) and TRAILING_CUE.search(out[-1]):
            out[-1] = TRAILING_CUE.sub("", out[-1]).strip(" ,;")
        # Inherit leading verb for comma-separated field lists ("set Name to a, Email to b")
        if (lead_verb in ("set", "fill", "change", "update") and re.match(rf"(?i)^{FIELD_PAIR}$", c)
                and not re.match(r"(?i)^(?:set|fill|change|update|make|put|enter|type|send|save|submit|click|press|open|switch|go|enable|disable|turn|commit|push|write|copy|move|rename|delete|remove)\b", c)):
            c = f"{lead_verb} {c}"
        elif m := re.match(r"(?i)^(set|fill|change|update|enable|disable|write)\b", c):
            lead_verb = m[1].casefold()
        elif re.match(rf"(?i)^{ACTION_LEAD}\b", c):
            lead_verb = ""
        out.append(c)
    return out


def _classify(clause):
    """Classify one active clause into a Part."""
    c = clause.strip(" .!?")
    # 1. Pure save ("save it", "save the changes", "ctrl+s")
    if SAVE_ONLY.match(c):
        return Part(text=c, kind="save", target="save")

    # 2. Git operations (check before file/action so "commit the changes" is kind="git")
    if gm := GIT_OPS.search(c):
        op = next((g.casefold() for g in gm.groups() if g), "branch")
        if op in ("switch", "checkout", "create", "new"):
            op = "branch"
        val = ""
        if op == "branch":
            if bm := GIT_BRANCH.search(c):
                val = bm[1]
        elif op == "commit":
            if mm := re.search(r"(?i)\b(?:message|with\s+message|-m)\s+(.+)$", c):
                val = _strip_quotes(mm[1])
        return Part(text=c, kind="git", target=op, value=val)

    # 3. File operations (explicit filename/path)
    if fm := FILE_RE.search(c):
        fname = fm[1]
        val = ""
        if wm := FILE_WRITE.search(c):
            if wm[1] and wm[2] and fname.casefold() in wm[2].casefold():
                val = _strip_quotes(wm[1])
            elif wm[3] and wm[4] and fname.casefold() in wm[3].casefold():
                val = _strip_quotes(wm[4])
        # Strip leading articles/phrases like "port " if "to port 8080" -> keep "8080" too via matching
        return Part(text=c, kind="file", target=fname, value=val)

    # 4. Field assignment BEFORE send so "set Email to sam@example.com" is a field, not a send.
    # Reject collective phrases like "Fill in all 24 fields of the form with their values".
    if m := FIELD_SET.match(c):
        tgt, val = m[1].strip(), _strip_quotes(m[2])
        if not truth.MANY.search(tgt) and not GENERIC_VAL.match(val):
            return Part(text=c, kind="field", target=tgt, value=val)
    if m := FIELD_PUT.match(c):
        val, tgt = _strip_quotes(m[1]), m[2].strip()
        if not truth.MANY.search(tgt) and not GENERIC_VAL.match(val):
            return Part(text=c, kind="field", target=tgt, value=val)

    # 5. Send / submit / email / message / schedule
    if SEND_VERB.search(c):
        recipient = ""
        if rm := SEND_TO.search(c):
            cand = rm[1].strip()
            if cand.casefold() not in NOT_RECIPIENT:
                recipient = cand
        return Part(text=c, kind="send", target=recipient or "send")

    # 6. Toggle (enable/disable/turn on/off/tick/untick)
    if m := TOGGLE_ON.match(c):
        return Part(text=c, kind="toggle", target=m[1].strip(), value=True)
    if m := TOGGLE_OFF.match(c):
        return Part(text=c, kind="toggle", target=m[1].strip(), value=False)

    # 7. Open / navigate
    if m := OPEN_RE.match(c):
        return Part(text=c, kind="open", target=m[1].strip())

    # 8. General action
    return Part(text=c, kind="action", target=c)


def _replace_word(text, old, new):
    if not old:
        return text
    pat = re.compile(rf"(?i)(?<!\w){re.escape(old)}(?!\w)")
    return pat.sub(lambda _: new, text, count=1)


def _apply_takeback(parts, target_phrase):
    """Drop active part(s) cancelled by a take-back phrase."""
    low = target_phrase.casefold().strip()
    dropped = False
    kind_hits = set()
    if re.search(r"\b(?:sav(?:e|ing)|ctrl\s*\+\s*s)\b", low):
        kind_hits.add("save")
    if re.search(r"\b(?:send|email|e-mail|mail|message|reply|submit|post|publish)\b", low):
        kind_hits.add("send")
    if re.search(r"\b(?:push|commit|stash|merge|branch)\b", low):
        kind_hits.add("git")
    cores = set(truth.core(low))
    for p in reversed(parts):
        if p.dropped:
            continue
        if p.kind in kind_hits:
            if p.kind == "git":
                if p.target and p.target in low:
                    p.dropped = True
                    dropped = True
                    break
            else:
                p.dropped = True
                dropped = True
                break
        if cores and (cores & set(truth.core(p.target)) or cores & set(truth.core(p.text))):
            p.dropped = True
            dropped = True
            break
    return dropped


def _apply_correction(parts, clause):
    """Apply a user correction to ONLY the part it corrects; all other parts stay."""
    active = [p for p in parts if not p.dropped]
    if not active:
        return False

    # Pattern 1: "change/replace/update X to/with Y" or "make X Y" or "set X to Y"
    body = re.sub(r"(?i)^\W*(?:(?:actually|wait|sorry|oops|no(?:pe)?|instead)\b[\s,]*)+", "", clause).strip(" .!?")
    body = re.sub(r"(?i)\s+instead\W*$", "", body).strip()

    m = (re.match(r"(?i)^(?:change|replace|update|set)\s+(?:the\s+)?(.+?)\s+(?:to|with)\s+(.+)$", body)
         or re.match(r"(?i)^make\s+(?:the\s+)?(?!that\b|it\b|this\b)([A-Za-z][\w ]{0,24}?)\s+(?:to\s+)?(.+)$", body))
    if m:
        lhs, rhs = _strip_quotes(m[1].strip()), _strip_quotes(m[2].strip())
        lhs_core = set(truth.core(lhs)) or {lhs.casefold()}
        for p in reversed(active):
            t_core = set(truth.core(p.target)) | {p.target.casefold()}
            v_str = str(p.value or "")
            if lhs.casefold() == p.target.casefold() or (lhs_core and lhs_core <= t_core):
                if v_str and v_str.casefold() != rhs.casefold():
                    p.old_values.append(v_str)
                p.text = _replace_word(p.text, v_str, rhs) if v_str else f"{p.text} -> {rhs}"
                p.value = rhs
                p.revised = True
                return True
            if v_str and lhs.casefold() == v_str.casefold():
                p.old_values.append(v_str)
                p.text = _replace_word(p.text, v_str, rhs)
                p.value = rhs
                p.revised = True
                return True
            if lhs.casefold() in p.text.casefold():
                p.old_values.append(lhs)
                p.text = _replace_word(p.text, lhs, rhs)
                if p.target.casefold() == lhs.casefold():
                    p.target = rhs
                elif isinstance(p.value, str) and lhs.casefold() in p.value.casefold():
                    p.value = _replace_word(p.value, lhs, rhs)
                p.revised = True
                return True

    # Pattern 2: "not OLD, NEW" or "NEW instead of OLD"
    m = (re.match(r"(?i)^not\s+(.+?)\s*,\s*(?:make\s+that\s+|use\s+)?(.+)$", body)
         or re.match(r"(?i)^(?:use\s+|make\s+that\s+)?(.+?)\s+instead\s+of\s+(.+)$", body))
    if m:
        old, new = (_strip_quotes(m[1]), _strip_quotes(m[2])) if body.lower().startswith("not ") else (_strip_quotes(m[2]), _strip_quotes(m[1]))
        for p in reversed(active):
            if old.casefold() in p.text.casefold() or old.casefold() == str(p.value or "").casefold() or old.casefold() == p.target.casefold():
                p.old_values.append(old)
                p.text = _replace_word(p.text, old, new)
                if p.target.casefold() == old.casefold():
                    p.target = new
                elif isinstance(p.value, str) and old.casefold() in p.value.casefold():
                    p.value = _replace_word(p.value, old, new)
                p.revised = True
                return True

    # Pattern 3: Reuse mends.replaced(earlier_text, clause)
    import mends
    earlier = ". ".join(p.text for p in active)
    if pair := mends.replaced(earlier, clause):
        old, new = pair
        for p in reversed(active):
            if old.casefold() in p.text.casefold() or old.casefold() == str(p.value or "").casefold() or old.casefold() == p.target.casefold():
                p.old_values.append(old)
                p.text = _replace_word(p.text, old, new)
                if p.target.casefold() == old.casefold():
                    p.target = new
                elif isinstance(p.value, str) and old.casefold() in p.value.casefold():
                    p.value = _replace_word(p.value, old, new)
                else:
                    p.value = new
                p.revised = True
                return True

    # Pattern 4: "make that <new>" / "use <new>" replacing the most recent part's value
    if m := re.match(r"(?i)^(?:make\s+that|make\s+it|use|send\s+it\s+to|email|mail)\s+(.+)$", body):
        new = _strip_quotes(m[1].strip())
        # If it explicitly says "send it to X" or "email X", target the last send part
        if re.match(r"(?i)^(?:send\s+it\s+to|email|mail)\b", body):
            for p in reversed(active):
                if p.kind == "send":
                    if p.target and p.target != "send":
                        p.old_values.append(p.target)
                        p.text = _replace_word(p.text, p.target, new)
                    else:
                        p.text = f"{p.text} ({new})"
                    p.target = new
                    p.revised = True
                    return True
        p = active[-1]
        old = str(p.value or p.target)
        if old and old.casefold() != new.casefold():
            p.old_values.append(old)
            p.text = _replace_word(p.text, old, new)
            if p.value:
                p.value = new
            else:
                p.target = new
            p.revised = True
            return True
    return False


def parse(goal, revisions=(), barred=()):
    """Parse a goal (and mid-job revisions / barred kinds) into an ordered Plan of Parts."""
    goal = str(goal or "").strip()
    revs = [str(r).strip() for r in (revisions or ()) if str(r or "").strip()]
    if not revs:
        revs = [goal] if goal else []
    elif goal and revs[-1] != goal:
        revs.append(goal)

    # Fast path for single-part uncorrected requests (microseconds, zero extra allocations).
    if len(revs) <= 1 and not barred and (tongue.code != "en" or not MULTI_HINT.search(goal)):
        return Plan(parts=[_classify(goal)] if goal else [], revised=False)

    if tongue.code != "en":
        return Plan(parts=[Part(text=goal, kind="action", target=goal)] if goal else [], revised=False)

    parts, revised = [], False

    def feed(chunk, is_delta=False):
        nonlocal revised
        for clause in _split_clauses(chunk):
            if tb := TAKEBACK.match(clause):
                if _apply_takeback(parts, tb[1]):
                    revised = True
                continue
            if CORRECTION.search(clause) or (is_delta and words.corrects(clause)):
                if _apply_correction(parts, clause):
                    revised = True
                    continue
            parts.append(_classify(clause))

    feed(revs[0], is_delta=False)
    prev = revs[0]
    for rev in revs[1:]:
        if rev.startswith(prev):
            delta = rev[len(prev):].strip(" .;,")
            if delta:
                feed(delta, is_delta=True)
        else:
            if not _apply_correction(parts, rev):
                feed(rev, is_delta=True)
            else:
                revised = True
        prev = rev

    # Apply live bars.said ("don't save it", "don't send it", "don't delete it")
    for kind in barred or ():
        if kind == "save":
            for p in parts:
                if p.kind == "save":
                    p.dropped = True
        elif kind == "send":
            for p in parts:
                if p.kind == "send":
                    p.dropped = True
        elif kind == "delete":
            for p in parts:
                if re.search(r"(?i)\b(?:delete|remove|erase|trash)\b", p.text):
                    p.dropped = True

    # Mark preamble navigation ("open Settings and turn on Dark Mode") as way=True
    active = [p for p in parts if not p.dropped]
    for i, p in enumerate(active[:-1]):
        if p.kind == "open" and any(q.kind != "open" for q in active[i + 1:]):
            p.way = True
        elif p.kind == "action" and truth.WAY.match(p.text) and not truth.ACT.search(p.text):
            p.way = True

    return Plan(parts=parts, revised=revised)


# ---- durable host-state verification ---------------------------------------

def _norm(text):
    return " ".join(words.numbers(proof.flat(text or "")))


def _values_match(actual, expected):
    """Compare live/file value against requested value, handling number words ("40" == "forty")
    and preserving explicit currency symbols ("$12.50" requires "$")."""
    a_raw, e_raw = str(actual or "").strip(), str(expected or "").strip()
    if not e_raw:
        return bool(a_raw)
    if a_raw.casefold() == e_raw.casefold():
        return True
    # Preserve currency symbol requirement ("$12.50" vs "12.50")
    for sym in ("$", "\u20ac", "\u00a3"):
        if sym in e_raw and sym not in a_raw:
            return False
    na, ne = _norm(a_raw), _norm(e_raw)
    if na == ne:
        return True
    # "port 8080" vs '{"port": 8080}' or "version = 3"
    e_tokens = [t for t in re.findall(r"[\w.]+", ne) if t not in ("to", "the", "a", "an", "with", "as")]
    if e_tokens and all(re.search(rf"(?<!\w){re.escape(t)}(?!\w)", na) for t in e_tokens):
        return True
    return False


def _label_matches(label, target):
    if not label or not target:
        return False
    l, t = label.strip().casefold(), target.strip().casefold()
    if l == t:
        return True
    lc, tc = set(truth.core(l)), set(truth.core(t))
    return bool(tc) and (tc <= lc or lc <= tc and len(lc) >= 1 and l in t)


def _resolve_file(target, pilot, saves_list):
    """Resolve an exact file path WITHOUT walking directories (not found is not missing)."""
    if not target:
        return None
    if os.path.isabs(target):
        return target
    # 1. Exact path from executed steps
    base = os.path.basename(target).casefold()
    for step in reversed(pilot.steps):
        for k in ("path", "file", "to", "dest", "target", "name"):
            v = step.get(k)
            if isinstance(v, str) and os.path.basename(v).casefold() == base and os.path.isfile(v):
                return v
    # 2. Exact path from saves.Save
    for s in reversed(saves_list):
        if getattr(s, "file", None) and os.path.basename(s.file).casefold() == base and os.path.isfile(s.file):
            return s.file
    # 3. Direct join against known cwd/window file (O(1), never walks subdirectories)
    win_file = getattr(pilot.window, "file", None) if pilot.window else None
    if win_file and os.path.basename(win_file).casefold() == base:
        return win_file
    for root in (getattr(pilot, "cwd", None), getattr(pilot.window, "cwd", None) if pilot.window else None,
                 getattr(pilot.host, "cwd", None) if pilot.host else None):
        if root:
            cand = os.path.join(str(root), target)
            if os.path.isfile(cand):
                return cand
    return None


def _read_text(path):
    try:
        if os.path.getsize(path) > 4_000_000:
            return None
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        return None
    for enc in ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeError:
            pass
    return None


def _git_info(repo):
    """Read durable git state directly from a known repo directory (fast, no mutations)."""
    if not repo or not (os.path.isdir(os.path.join(repo, ".git")) or os.path.isfile(os.path.join(repo, ".git"))):
        return None
    def run(*args):
        try:
            r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, timeout=2)
            return r.stdout.strip() if r.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None
    head = run("rev-parse", "HEAD")
    branch = run("rev-parse", "--abbrev-ref", "HEAD")
    upstream = run("rev-parse", "@{u}")
    status = run("status", "--porcelain")
    log = run("log", "-1", "--format=%ct%x00%s")
    commit_ts, commit_msg = 0.0, ""
    if log and "\x00" in log:
        ts_s, commit_msg = log.split("\x00", 1)
        try:
            commit_ts = float(ts_s)
        except ValueError:
            commit_ts = 0.0
    return dict(head=head, branch=branch, upstream=upstream, status=status or "", commit_ts=commit_ts, commit_msg=commit_msg)


def _find_repo(pilot):
    for cand in (getattr(pilot, "repo", None),
                 getattr(pilot.window, "repo", None) if pilot.window else None,
                 getattr(pilot, "cwd", None)):
        if cand and (os.path.isdir(os.path.join(str(cand), ".git")) or os.path.isfile(os.path.join(str(cand), ".git"))):
            return str(cand)
    for step in reversed(pilot.steps):
        if step.get("do") == "git":
            for k in ("repo", "path", "cwd"):
                v = step.get(k)
                if isinstance(v, str) and os.path.isdir(os.path.join(v, ".git")):
                    return v
    return None


def _check_field(part, job, pilot, pages):
    window = pilot.window
    rows = (window.rows if window else {}) or {}
    matches = [r for r in rows.values()
               if r.get("role") in ("Edit", "ComboBox", "Spinner", "Document")
               and not r.get("is_password") and _label_matches(r.get("label"), part.target)]
    if len(matches) == 1:
        r = matches[0]
        live = str(r.get("value") or "")
        if _values_match(live, part.value):
            return True, "", True
        # Form may have cleared itself after a verified commit (Submit/Save)
        commit_at = max((i for i, e in enumerate(job.did) if e.get("go")), default=-1)
        if not live and commit_at > 0 and not part.revised:
            prior = [e for e in job.did[:commit_at] if e.get("box") and _label_matches(e["box"], part.target)]
            if prior and prior[-1]["ok"] and _entry_matches_value(prior[-1], part.value, job):
                return True, "", True
        if live:
            return False, f'{r["label"]} is {privacy.scrub(live)!r}, not {privacy.scrub(str(part.value))!r}', True
        return False, f'{r["label"]} is still empty', True

    # Control not in the current window (e.g. switched windows): check Job.did & pages
    for e in reversed(job.did):
        if e.get("do") in ("set", "type") and _label_matches(e.get("box") or "", part.target):
            if e["ok"]:
                if _entry_matches_value(e, part.value, job):
                    return True, "", True
                quoted = _entry_quoted_value(e)
                if quoted is not None:
                    return False, f'{part.target} was set to {privacy.scrub(quoted)!r}, not {privacy.scrub(str(part.value))!r}', True
    # Check seen pages
    for page in pages.pages.values():
        for name, text in page.items():
            if _label_matches(name.strip('"'), part.target) and _values_match(text.partition(" = ")[2].strip('"'), part.value):
                return True, "", True
    return False, f"no evidence for {part.text}", True


def _entry_quoted_value(entry):
    m = re.search(r' to "(.*)"$', str(entry.get("what") or ""))
    return m[1] if m else None


def _entry_matches_value(entry, expected, job):
    if entry.get("mark") and job.mark(proof.flat(str(expected))) == entry["mark"]:
        return True
    quoted = _entry_quoted_value(entry)
    return quoted is not None and _values_match(quoted, expected)


def _check_toggle(part, job, pilot):
    window = pilot.window
    rows = (window.rows if window else {}) or {}
    matches = [r for r in rows.values()
               if r.get("selected") is not None and r.get("role") in ("CheckBox", "RadioButton", "Button")
               and _label_matches(r.get("label"), part.target)]
    if len(matches) == 1:
        r = matches[0]
        want = bool(part.value)
        if bool(r["selected"]) == want:
            return True, "", True
        return False, f'{r["label"]} is {"on" if r["selected"] else "off"}, expected {"on" if want else "off"}', True

    # Not in current window: check Job.did for checked toggle step
    for e in reversed(job.did):
        if _label_matches(e.get("box") or "", part.target) and "on" in e:
            if bool(e["on"]) == bool(part.value) and e["ok"]:
                return True, "", True
            return False, f'{part.target} is {"on" if e["on"] else "off"}', True
        if e["ok"] and truth.core(part.target) and set(truth.core(part.target)) <= set(truth.roots(e["what"])):
            return True, "", True
    return False, f"no evidence for {part.text}", True


def _check_file(part, job, pilot, saves_list):
    path = _resolve_file(part.target, pilot, saves_list)
    base = os.path.basename(part.target).casefold()
    file_steps = [s for s in pilot.steps if s.get("do") in FILE_DOS and (
        any(isinstance(s.get(k), str) and os.path.basename(s[k]).casefold() == base for k in ("path", "file", "to", "dest", "target", "name"))
        or base in json.dumps(s, ensure_ascii=False).casefold())]

    # Check failed/open Save on this exact file
    for s in saves_list:
        if getattr(s, "file", None) and os.path.basename(s.file).casefold() == base:
            if s.state == "no":
                return False, s.why or f"saving {part.target} failed", True
            if s.state == "open":
                return False, f"could not confirm {part.target} was saved", True

    if path and os.path.isfile(path):
        st = os.stat(path)
        fresh = st.st_mtime >= job.created - 2.0 or bool(file_steps)
        if part.value:
            text = _read_text(path)
            if text is None:
                return False, f"could not read {part.target}", True
            if not _values_match(text, part.value):
                # Also check direct substring match in file text
                if str(part.value).casefold() not in text.casefold():
                    return False, f'{part.target} does not contain {privacy.scrub(str(part.value))!r}', True
            if not fresh and part.revised:
                return False, f"{part.target} was not updated after the correction", True
            return True, "", True
        if fresh:
            return True, "", True
        return False, f"{part.target} was not modified", True

    # No exact path resolved on disk (DoneEach rule: not found is not missing if a file step succeeded)
    if file_steps:
        doubt = getattr(pilot, "doubt", None)
        if doubt and doubt.name[0] in FILE_DOS:
            return False, doubt.say or f"could not confirm {part.target}", True
        if part.value:
            last_text = " ".join(str(file_steps[-1].get(k) or "") for k in ("text", "content", "add", "to", "value"))
            if last_text and not _values_match(last_text, part.value) and str(part.value).casefold() not in last_text.casefold():
                return False, f'{part.target} did not get {privacy.scrub(str(part.value))!r}', True
        return True, "", True

    if any(s.state == "yes" for s in saves_list) and not part.value:
        return True, "", True
    return False, f"no evidence for {part.target}", True


def _check_save(part, job, pilot, saves_list):
    for s in saves_list:
        if s.state == "open":
            try:
                s.look(pilot.check, 0)
            except Exception:
                pass
        if s.state == "no":
            return False, s.why or "save failed", True
        if s.state == "yes":
            return True, "", True
        if s.state == "open":
            return False, "save was pressed, but nothing confirmed it was saved", True

    # Check if a save button/shortcut or file-writing step ran cleanly
    for e in reversed(job.did):
        if e["do"] in FILE_DOS and e["ok"]:
            return True, "", True
        if re.search(r"(?i)\b(?:save|ctrl\s*\+\s*s)\b", e["what"]):
            if e["ok"] and not (pilot.pressed and pilot.pressed.no):
                return True, "", True
            return False, "nothing confirmed the save worked", True

    # Check if a known window file was freshly modified on disk
    win_file = getattr(pilot.window, "file", None) if pilot.window else None
    if win_file and os.path.isfile(win_file) and os.stat(win_file).st_mtime >= job.created - 2.0:
        return True, "", True

    return False, "not saved yet", True


def _check_send(part, job, pilot, told):
    # 1. Check add-on send steps (mail, chat, event, agent, tool)
    send_steps = [s for s in pilot.steps if s.get("do") in SEND_DOS and str(s.get("act") or "").casefold() not in READ_ACTS]
    if send_steps:
        doubt = getattr(pilot, "doubt", None)
        if doubt and doubt.name[0] in SEND_DOS:
            return False, doubt.say or f"could not confirm {part.text}", False
        want_who = part.target if part.target and part.target != "send" else ""
        for s in reversed(send_steps):
            fields = " ".join(str(s.get(k) or "") for k in ("to", "for", "recipient", "person", "channel", "chat", "title", "name", "text"))
            if want_who:
                if want_who.casefold() in fields.casefold():
                    return True, "", True
            else:
                return True, "", True
        if want_who:
            # Sent to someone else (e.g. old recipient before correction, or wrong person):
            # safe_to_retry=True for the NEW recipient; the old recipient is locked in job.sent!
            return False, f"no send receipt for {want_who}", True

    # 2. Check UI Send / Submit / Post / Reply / Confirm button
    press = pilot.pressed
    if press and press.no and SEND_VERB.search(press.name or ""):
        return False, f"{press.name} failed: {press.no}", False

    # Look in job.sent and job.did for a UI commit step
    ui_sends = [e for e in job.did if e.get("go") and e["do"] not in SEND_DOS and not re.search(r"(?i)\bsave\b", e["what"])]
    if ui_sends:
        # If the send button is the latest press in this window and nothing changed after it (or form stayed unchanged), there is no receipt
        same_win = bool(press and pilot.window and press.window == pilot.window.at.get("window_id"))
        no_receipt = same_win and SEND_VERB.search(press.name or "") and (
            press.idle or press.nothing(pilot.window) or (press.old and not press.right and press.stays(pilot.window))
        )
        sent_ok = any(x.get("sure") is True for x in job.sent)
        if sent_ok and not no_receipt and not (press and press.no):
            return True, "", True
        # Already clicked/dispatched without confirmation: NEVER send twice!
        return False, f"pressed {ui_sends[-1]['what'].removeprefix('pressed ')}, but got no receipt", False

    return False, f"no receipt for {part.text}", True


def _check_git(part, job, pilot, repo_info):
    op = part.target or "commit"
    runs = getattr(pilot, "runs", ()) or ()
    git_runs = [r for r, _ in runs if r[0] == "git"]
    if git_runs and git_runs[-1][1] != "good":
        return False, f"git {op} did not succeed ({git_runs[-1][1]})", op != "push"

    git_steps = [s for s in pilot.steps if s.get("do") == "git" and str(s.get("act") or "").casefold() not in READ_ACTS]

    if repo_info is not None:
        if op == "branch":
            if part.value and repo_info["branch"] and repo_info["branch"].casefold() == str(part.value).casefold():
                return True, "", True
            if part.value:
                return False, f'git branch is {repo_info["branch"]!r}, not {part.value!r}', True
            return bool(git_steps), "" if git_steps else "no git branch change", True
        if op == "commit":
            head_moved = bool(job.git_head and repo_info["head"] and repo_info["head"] != job.git_head)
            fresh_commit = repo_info["commit_ts"] >= job.created - 2.0 and any(str(s.get("act") or "").casefold() == "commit" for s in git_steps)
            if head_moved or fresh_commit:
                if part.value and part.value.casefold() not in repo_info["commit_msg"].casefold():
                    return False, f'commit message is {repo_info["commit_msg"]!r}, not {part.value!r}', True
                return True, "", True
            return False, "changes are not committed in git", True
        if op == "push":
            pushed_step = any(str(s.get("act") or "").casefold() == "push" for s in git_steps)
            synced = bool(repo_info["head"] and repo_info["upstream"] and repo_info["head"] == repo_info["upstream"])
            if pushed_step and synced:
                return True, "", True
            if not pushed_step:
                return False, "not pushed to remote", True
            return False, "local branch is still ahead of remote", False

    # Fallback when no local repo path is attached: rely on verified git add-on step
    if any(str(s.get("act") or "").casefold() in (op, "switch", "new") if op == "branch" else str(s.get("act") or "").casefold() == op for s in git_steps):
        return True, "", True
    return False, f"no git {op} recorded", True


def _check_open(part, job, pilot, pages):
    if part.way:
        return True, "", True
    want = set(truth.core(part.target)) or {part.target.casefold()}
    w = pilot.window
    if w:
        hay = f"{getattr(w, 'title', '')} {getattr(w, 'app', '')} {getattr(w, 'url', '')}".casefold()
        if want <= set(truth.roots(hay)) or part.target.casefold() in hay:
            return True, "", True
    for _, place in pages.pages:
        if want <= set(truth.roots(place)) or part.target.casefold() in place.casefold():
            return True, "", True
    for e in job.did:
        if e["do"] in ("open", "window", "tab", "go") and e["ok"] and (want & set(truth.roots(e["what"]))):
            return True, "", True
    return False, f"did not open {part.target}", True


def _check_action(part, job, pilot, told):
    """General action (timer, list, silent button like Apply, copy, etc.):
    confirm when a matching step ran cleanly without error or contradiction."""
    if part.way:
        return True, "", True
    cores = set(truth.core(part.text))
    if not cores:
        return True, "", True
    # Check if any executed step matches by words, args, or add-on kind
    for idx, e in enumerate(job.did):
        step_roots = set(truth.roots(e["what"]))
        if idx < len(pilot.steps):
            s = pilot.steps[idx]
            step_roots |= set(truth.roots(s.get("do", "")))
            for k in ("act", "name", "list", "target", "called", "value", "text"):
                if isinstance(s.get(k), str):
                    step_roots |= set(truth.roots(s[k]))
                elif isinstance(s.get(k), list):
                    step_roots |= set(truth.roots(" ".join(map(str, s[k]))))
        if cores & step_roots:
            if pilot.pressed and pilot.pressed.no and (cores & set(truth.roots(pilot.pressed.name or ""))):
                return False, pilot.pressed.no, True
            doubt = getattr(pilot, "doubt", None)
            if doubt and doubt.name[0] == e["do"]:
                return False, doubt.say or f"could not confirm {part.text}", True
            # If this part was revised, ensure the old superseded value wasn't the only thing applied
            if part.revised and part.value and not _values_match(e["what"], part.value):
                continue
            return True, "", True
    # Also check add-on receipts in told
    # Collective form-fill action ("Fill in all 24 fields of the form with their values")
    if re.search(r"(?i)\b(?:fill|enter|type|write|copy|populate|complete)\b", part.text) and any(e["do"] in ("set", "type") and e["ok"] for e in job.did):
        return True, "", True
    if told:
        joined = " ".join(map(str, told))
        if cores & set(truth.roots(joined)):
            return True, "", True
    return False, f"no step ran for {part.text}", True


def verify(plan, job, pilot, pages, ending=None):
    """Verify every active part of plan against durable host state.
    Returns (confirmed_parts, open_items) where each open_item is (part, detail, safe_to_retry)."""
    saves_list = list((getattr(pilot, "saves", None) or {}).values())
    told = [*(getattr(pilot, "came", None) or ()), *(getattr(pilot, "told", None) or ())]
    repo = _find_repo(pilot) if any(p.kind == "git" for p in plan.active) else None
    repo_info = _git_info(repo) if repo else None

    confirmed, open_items = [], []
    for part in plan.active:
        if part.kind == "field":
            ok, detail, safe = _check_field(part, job, pilot, pages)
        elif part.kind == "toggle":
            ok, detail, safe = _check_toggle(part, job, pilot)
        elif part.kind == "file":
            ok, detail, safe = _check_file(part, job, pilot, saves_list)
        elif part.kind == "save":
            ok, detail, safe = _check_save(part, job, pilot, saves_list)
        elif part.kind == "send":
            ok, detail, safe = _check_send(part, job, pilot, told)
        elif part.kind == "git":
            ok, detail, safe = _check_git(part, job, pilot, repo_info)
        elif part.kind == "open":
            ok, detail, safe = _check_open(part, job, pilot, pages)
        else:
            ok, detail, safe = _check_action(part, job, pilot, told)

        if ok:
            confirmed.append(part)
        else:
            open_items.append((part, detail, safe))

    return confirmed, open_items


def _short_part(part):
    return privacy.scrub(part.text[:80].strip(" .!?"))


def build_prompt(review_text, confirmed, open_items, *, doubtful=(), left_open=(), window_text="", record_text=""):
    """Build ONE unified audit retry prompt extending REVIEW."""
    pieces = [review_text]
    if confirmed:
        done_names = [_short_part(p) for p in confirmed if not p.way]
        if done_names:
            pieces.append("Already confirmed (do not repeat or send again): " + json.dumps(done_names, ensure_ascii=False))
    if open_items:
        missing_desc = [f"{_short_part(p)} ({detail})" if detail else _short_part(p) for p, detail, _ in open_items]
        pieces.append("Still missing or unconfirmed — do ONLY this: " + json.dumps(missing_desc, ensure_ascii=False))
    if doubtful:
        pieces.append("The amounts of these rows were on no page of that place that this program has read, so look each of them up there: " + json.dumps(doubtful, ensure_ascii=False))
    if left_open:
        pieces.append("In your last comparison this was still open: " + " ".join(left_open))
    out = ". ".join(pieces)
    if window_text:
        out += window_text
    if record_text:
        out += record_text
    return out


def report(confirmed, open_items):
    """Format an honest non-done answer naming what was done and what could not be confirmed."""
    done_names = [_short_part(p) for p in confirmed if not p.way]
    open_names = [f"{_short_part(p)} ({detail})" if detail and not detail.startswith("no ") else _short_part(p) for p, detail, _ in open_items]

    def join_list(items):
        if not items:
            return ""
        if len(items) == 1:
            return items[0]
        return ", ".join(items[:-1]) + " and " + items[-1]

    front = f"I did {join_list(done_names)}. " if done_names else ""
    back = f"I could not confirm {join_list(open_names)}." if open_names else "I could not confirm all parts of the request."
    return privacy.scrub((front + back).strip())
