"""Facts he told it, kept for months, each in a scope of its own, and forgotten in a way that can be checked. And notes written into his Obsidian vault, read back afterwards.

A scope is "global", "project:<slug>" or "person:<slug>". A question is answered from the scope it names and from no other; global joins in only when it is asked for.
Only his own words go in. What a page, a window or another agent says goes in only after he confirmed that very text, and stays marked as such. privacy.clean() goes over everything first.

Every fact stands in the file once. Consolidating does not write a second text about it: equal facts become one with all their ids, and a fact is told which summary it belongs to. summaries() words them
from that each time, and the search index is made anew from the file, so neither can hold on to something that was forgotten.
verify_forgotten() believes none of this: it opens the file anew, asks as he would, and counts what the bytes on the disk still say. It looks at the vault and at what lies beside it under the same name,
not at backups, at free space on the disk, or at notes in Obsidian: those are his.
"""
import json
import re
import secrets
import threading
import time
import unicodedata
from dataclasses import dataclass, replace
from os.path import normcase
from pathlib import Path

import privacy
import words
from pc import Busy, Trouble, bytes_of, keep

SPOKEN = "user_spoken"
CONFIRMED = "user_confirmed:"   # and then where it came from: "user_confirmed:page"
LONGEST = 2000                  # letters. A fact is a sentence or two, and not a page
DAY = 86400
SCOPE = re.compile(r"global|(?:project|person):[^\W_](?:[\w-]{0,62}[^\W_])?")
ID = re.compile(r"[ms][0-9a-f]{16}")          # by chance, never made from the text: that would be a trace of it
VERB = re.compile(r"\b(?:is|are|was|were|am|has|have|had|can|will|likes?|loves?|hates?|prefers?|wants?|needs?|uses?|lives?|works?|means?)\b|['\u2019]s\b", re.I)
SPACELESS = "\u0e00-\u0eff\u1000-\u109f\u1100-\u11ff\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af"        # Thai, Lao, Burmese, Khmer, Japanese, Chinese, and Korean with its endings: there a word does not end at a space
WORD = re.compile(rf"[{SPACELESS}]|[^\W_{SPACELESS}]+(?:'[^\W_{SPACELESS}]+)*")
GAP = r"[\W_]{0,3}"             # "blue-orchid", "Blue Orchid" and "blueorchid" are one name. In the file, two texts are always further apart than this
LOCKS = {}                      # file -> its lock, for every vault that is open on it


def fold(text):
    """One way of writing for all: no capitals, no accents, straight apostrophes."""
    text = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    return unicodedata.normalize("NFC", re.sub("[\u0300-\u036f]", "", text)).casefold()


def tokens(text):
    """What it can be found by: the words that say something, one form for one and for many. When there are only small words, those."""
    said = [re.sub(r"'s$", "", x) for x in WORD.findall(fold(text))]
    return {words.one_of(re.sub(r"(?<=\w\w[^s])s$", "", x)) for x in [x for x in said if x not in words.COMMON] or said}


def scoped(name):
    name = unicodedata.normalize("NFC", str(name or "")).casefold()
    if not SCOPE.fullmatch(name) or privacy.secret(name):
        raise Trouble('a scope is "global", "project:<slug>" or "person:<slug>"')
    return name


class Term:
    """Something to forget, and where it is still mentioned."""

    def __init__(self, text):
        core = re.sub(r"(?i)^(?:(?:my|our|the|an?)\s+)+(?=\w)|['\u2019]s\b", "", str(text or "").strip())
        parts = re.findall(r"[^\W_]+", fold(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", core)))
        if not parts:
            raise Trouble("say what to forget")
        self.small = all(x in words.SMALL for x in parts)
        ends = re.search(r"[+#]*$", core)[0]        # C++ and C# are not C
        left, right = ("" if re.match(f"[{SPACELESS}]", x) else edge for x, edge in ((parts[0][0], r"(?<![^\W_])"), (parts[-1][-1], r"(?![^\W_])")))
        self.pattern = re.compile(left + rf"(?:'s)?{GAP}".join(map(self.forms, parts)) + re.escape(ends) + ("" if ends else right))
        self.tokens = tokens(core)
        self.loose = len(self.tokens) > 1 and not re.search(f"[{SPACELESS}]", fold(core))        # its words may also stand apart: "Alice's medication", "the medication that Alice takes"

    @staticmethod
    def forms(x):
        """One word: one and many of it, and a long number however it is grouped."""
        if x.isdecimal() and len(x) > 4:
            return GAP.join(x)
        if len(x) < 3 or not x.isascii() or not x.isalpha():
            return re.escape(x)
        base = re.sub(r"(?<=\w\w[^s])s$", "", x)
        root = words.one_of(base)
        return f"(?:{x}|{base}|{root[:-1] + '(?:ys?|ies?)' if root[-1] == 'y' else root + '(?:e?s)?'})"

    def count(self, text):
        return len(self.pattern.findall(fold(text)))

    def within(self, fact):
        return any(map(self.count, (fact["text"], *fact["tags"]))) or self.loose and self.tokens <= found_by(fact)


def found_by(fact):
    return tokens(" . ".join((fact["text"], *fact["tags"])))


def same(fact):
    """Equal for two facts that say the same: capitals, accents and full stops do not count, every word does."""
    return fact["scope"], " ".join(WORD.findall(fold(fact["text"])))


def ids(fact):
    return [x["id"] for x in fact["from"]]


def topic(fact):
    """What it is about: his first tag, or what stands before the verb."""
    return fold(fact["tags"][0]) if fact["tags"] else " ".join(sorted(tokens(VERB.split(fact["text"])[0]) or tokens(fact["text"])))


def day(at):
    return time.strftime("%Y-%m-%d", time.localtime(at))


def dump(facts):
    return json.dumps(dict(version=1, facts=facts), ensure_ascii=False, indent=1)


def joined(a, b):
    """Two that say the same, as one: the newer wording, and where both came from."""
    new = max(a, b, key=lambda x: x["updated_at"])
    return dict(new, id=a["id"], created_at=min(a["created_at"], b["created_at"]), source=SPOKEN if SPOKEN in (a["source"], b["source"]) else new["source"],
                tags=list(dict.fromkeys(a["tags"] + b["tags"])), **{"from": a["from"] + b["from"]})


class MemoryVault:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = Path(path), clock
        self.lock = LOCKS.setdefault(normcase(self.path.absolute()), threading.RLock())
        self.raw, self.facts, self.index = None, [], {}         # index: scope -> word -> the facts with it. A search never sees another scope's words
        self.load()

    # ---- the file -------------------------------------------------------------
    def load(self):
        """The file as it is now: another vault may have written to it, and what was forgotten there must not come back from here."""
        with self.lock:
            raw = bytes_of(self.path)
            if raw == self.raw:
                return
            try:
                doc = json.loads(raw) if raw is not None else dict(version=1, facts=[])
                if doc["version"] != 1:
                    raise ValueError("another version")
                self.take(doc["facts"])
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                raise Trouble(f"{self.path.name} is damaged, so I left it alone") from e
            self.raw = raw

    def take(self, facts):
        index = {}
        for n, fact in enumerate(facts):
            here = index.setdefault(fact["scope"], {})
            for x in found_by(fact):
                here.setdefault(x, set()).add(n)
        self.facts, self.index = facts, index

    def save(self, facts):
        raw = dump(facts).encode("utf-8")

        def unchanged():
            if bytes_of(self.path) != self.raw:
                raise Trouble("the memory changed in the meantime, so I left it alone")
        keep(self.path, raw, before_replace=unchanged)
        self.raw = raw
        self.take(facts)

    # ---- what goes in and what comes out -----------------------------------------
    def remember(self, text, *, source, scope="global", tags=(), confirmed=False):
        """source has to be said each time: "user_spoken", or where else the words came from, and then confirmed=True says that he saw them and agreed."""
        scope, source = scoped(scope), str(source or "")
        if source != SPOKEN:
            if confirmed is not True or not re.fullmatch(r"\w{1,40}", source):
                raise Trouble("I only remember what you told me yourself, or what you confirmed")
            source = CONFIRMED + source
        text, *tags = (privacy.clean(" ".join(str(x).encode("utf-8", "replace").decode("utf-8").split())) for x in (text, *tags))
        if not re.search(r"\w", text.replace(privacy.GONE, "")):
            raise Trouble("there is nothing in it that I may keep")
        if len(text) > LONGEST:
            raise Trouble("that is too long for one thing to remember")
        at, new = self.clock(), "m" + secrets.token_hex(8)
        fact = dict(id=new, scope=scope, text=text, created_at=at, updated_at=at, day=day(at), source=source, tags=[x for x in dict.fromkeys(tags) if x], summary="", **{"from": [dict(id=new, day=day(at))]})
        with self.lock:
            self.load()
            self.save([*self.facts, fact])
        return dict(fact)

    def recall(self, query, scope="global", include_global=False, days=90, limit=20):
        """The facts of this scope that the question is about, the closest first and then the newest. An empty question gives all. days: how long ago he last said it; None for ever."""
        scopes = dict.fromkeys([scoped(scope)] + ["global"] * bool(include_global))
        want, since = tokens(str(query or "")), None if days is None else self.clock() - days * DAY
        with self.lock:
            self.load()
            found = {}
            for name in scopes:
                here = self.index.get(name, {})
                for x in want:
                    for n in set().union(*(at for word, at in here.items() if word == x or len(x) > 2 and word.startswith(x))):
                        found[n] = found.get(n, 0) + 1
            if not str(query or "").strip():
                found = {n: 0 for n, x in enumerate(self.facts) if x["scope"] in scopes}
            out = {}
            for n in sorted(found, key=lambda n: (found[n], self.facts[n]["updated_at"], n), reverse=True):
                if since is None or self.facts[n]["updated_at"] >= since:
                    out.setdefault(same(self.facts[n]), dict(self.facts[n]))         # said on two days and not consolidated yet: once is enough
            return list(out.values())[:limit]

    def scopes(self):
        with self.lock:
            self.load()
            return sorted(self.index)

    # ---- consolidating ----------------------------------------------------------
    def consolidate(self, older_than_days=7, scope=None):
        """What he last said longer ago than this goes into the summary of its scope and topic, equal facts as one. Gives the summaries that got something new."""
        scope, edge = scope and scoped(scope), self.clock() - older_than_days * DAY
        with self.lock:
            self.load()
            open_, out, at, touched = {}, [], {}, set()
            for x in self.facts:
                if x["summary"]:
                    open_.setdefault((x["scope"], topic(x)), x["summary"])
            for x in self.facts:
                if not x["summary"] and x["updated_at"] <= edge and scope in (None, x["scope"]):
                    x = dict(x, text=privacy.clean(x["text"]), tags=privacy.clean(x["tags"]))        # again: a password may have been typed since then
                    x["summary"] = open_.setdefault((x["scope"], topic(x)), "s" + secrets.token_hex(8))
                    touched.add(x["summary"])
                key = (x["summary"], same(x)) if x["summary"] else x["id"]
                if key in at:
                    out[at[key]] = joined(out[at[key]], x)
                else:
                    at[key] = len(out)
                    out.append(x)
            if touched:
                self.save(out)
            return [x for x in self.summaries() if x["id"] in touched]

    def summaries(self, scope=None):
        """One for each topic of a scope, its facts by day."""
        scope = scope and scoped(scope)
        with self.lock:
            self.load()
            groups = {}
            for x in sorted(self.facts, key=lambda x: x["updated_at"]):
                if x["summary"] and scope in (None, x["scope"]):
                    groups.setdefault(x["summary"], []).append(x)
        return [dict(id=sid, scope=xs[0]["scope"], topic=topic(xs[0]), first_day=day(min(x["created_at"] for x in xs)), last_day=xs[-1]["day"],
                     text="\n".join(f"{x['day']}: {x['text']}" for x in xs), ids=[i for x in xs for i in ids(x)]) for sid, xs in groups.items()]

    # ---- forgetting -------------------------------------------------------------
    def forget(self, term_or_id, scope=None):
        """Everything that mentions this, or the one fact or summary with this id and whatever says the same in that scope. The name of a project or a person takes the whole scope, unless scope says where to look.
        Gives the receipt of verify_forgotten()."""
        scope, term = scope and scoped(scope), str(term_or_id or "").strip()
        with self.lock:
            self.load()
            mine = [x for x in self.facts if scope in (None, x["scope"])]
            if ID.fullmatch(term):
                twins = {same(x) for x in mine if term in (x["summary"], *ids(x))}
                gone = [x for x in mine if same(x) in twins]
            else:
                look, slug = Term(term), re.sub(r"[\W_]+", "-", fold(term))
                whole = set() if scope else {x["scope"] for x in mine if x["scope"] != "global" and slug in (y := re.sub(r"[\W_]+", "-", fold(x["scope"])), y.split("-", 1)[1])}
                if look.small and not whole:
                    raise Trouble("that word is in almost everything. Say more of it")
                gone = [x for x in mine if x["scope"] in whole or look.within(x)]
            out = {x["id"] for x in gone}
            self.save([x for x in self.facts if x["id"] not in out])         # also when nothing was found: that takes away what a save that broke off left behind
            return replace(verify_forgotten(term, self.path, scope), removed=len(gone))


@dataclass(frozen=True)
class ForgetReceipt:
    passed: bool
    direct_hits: int            # facts that come up when he asks for it
    indirect_hits: int          # facts and summaries that mention it and come up some other way
    raw_byte_hits: int          # how often the files still say it
    removed: int = 0
    left: tuple = ()            # the files that still say it or could not be looked at


def verify_forgotten(term, storage_path, scope=None):
    """Is it gone? Asked of the disk and not of a vault that is open. scope: only there. Then what other scopes say about it does not count, in the file neither."""
    path, scope, term = Path(storage_path), scope and scoped(scope), str(term or "").strip()
    look, by_id = Term(term), bool(ID.fullmatch(term))
    direct, indirect, raw, left = set(), set(), 0, []
    with LOCKS.setdefault(normcase(path.absolute()), threading.RLock()):         # not in the middle of a save
        try:
            vault = MemoryVault(path)
            if vault.raw is None:
                raise Trouble(f"{path.name} is not there")          # a wrong path is no proof
            mentions = (lambda x: term in (x["summary"], *ids(x))) if by_id else look.within
            pieces = {"", *look.tokens, *(x[:max(3, len(x) // 2 + 1)] for x in look.tokens)}
            for name in [scope] if scope else vault.scopes():
                direct |= {x["id"] for x in vault.recall(term, scope=name, days=None, limit=None) if mentions(x)}
                indirect |= {x["id"] for piece in pieces for x in vault.recall(piece, scope=name, days=None, limit=None) if mentions(x)}
                indirect |= {x["id"] for x in vault.summaries(name) if (term in (x["id"], *x["ids"]) if by_id else look.count(re.sub(r"(?m)^[\d-]{10}: ", "", x["text"])) or look.count(x["topic"]))}
            # The file says "text" and "day" on every line, and has dates: that is how it is built, and not what he said
            built = look.count(dump([x if scope and x["scope"] != scope else dict(x, id="", text="", tags=[], summary="", scope=scope or "", **{"from": [dict(id="", day=s["day"]) for s in x["from"]]}) for x in vault.facts]))
        except Trouble:
            built = 0
            left.append(path.name)
        try:
            files = [x for x in path.parent.iterdir() if normcase(x.name).startswith(normcase(path.stem + ".")) and x.is_file()]        # vault.json, vault.json.new, vault.tmp
        except OSError:
            files = []
        for file in files:
            try:
                n = look.count((bytes_of(file) or b"").decode("utf-8", "replace")) - built * (normcase(file.name) == normcase(path.name))
            except Trouble:
                n = 0
                left.append(file.name)
            raw += n
            left += [file.name] * bool(n)
    return ForgetReceipt(not (direct or indirect or raw or left), len(direct), len(indirect), raw, left=tuple(dict.fromkeys(left)))


# ---- Obsidian -----------------------------------------------------------------
@dataclass(frozen=True)
class NoteReceipt:
    path: Path
    verified: bool              # the file was read again and says exactly what was to be written
    scrubbed: bool              # something secret was taken out first
    reason: str = ""


def write_obsidian_note(vault_dir, rel_path, content, overwrite=False):
    """Writes one Markdown note into his vault and reads it back. Trouble when it may not be written; verified=False when it did not arrive as it should."""
    top, rel = Path(vault_dir).resolve(), str(rel_path)
    parts = re.split(r"[\\/]", rel)
    if not top.is_dir():
        raise Trouble("that vault is not there")
    # A colon is another drive or a hidden stream, a dot in front is Obsidian's own folder with its settings and plugins, and Windows drops a dot or a space at the end
    if any(not x.strip() or x[0] == "." or x[-1] in ". " or re.search(r'[<>:"|?*\x00-\x1f]', x) or re.fullmatch(r"(?i)(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", x) for x in parts) or not rel.lower().endswith(".md"):
        raise Trouble("a note has to be a Markdown file inside the vault")
    if privacy.secret(rel):
        raise Trouble("there is a secret in the name of that note")
    path = top.joinpath(*parts)

    def inside():
        if not path.resolve().is_relative_to(top):          # through a link
            raise Trouble("that leads out of the vault")
    inside()
    text = privacy.clean(content)
    raw = text.encode("utf-8", "replace")
    try:
        before = bytes_of(path)
        if before is not None and not overwrite:
            raise Trouble("there is a note of that name already")

        def unchanged():
            inside()
            if bytes_of(path) != before:
                raise Trouble("the note changed in the meantime, so I left it alone")
        keep(path, raw, before_replace=unchanged)
        there = bytes_of(path)
    except Busy as e:
        return NoteReceipt(path, False, text != content, str(e))
    return NoteReceipt(path, there == raw, text != content, "" if there == raw else "the file does not say what was written")
