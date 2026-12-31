"""What became of a request, from two pictures of the PC: before() and after. It knows the request and the PC, and no version of anything.

A check is a list of conditions, all of which have to hold afterwards: {"at": "git/my-game/branch", "is": "wave-editor"}
    at      the way to it in what World.snap() gives, with / between the names. "files:projects/x/player.gd" for a file, since its name has / in it
    is      the same words or number        has, hasnt   these words are in it, or not (big and small letters are the same)
    near    this number, and "by" so much more or less     more, less   more or less than this, or than "before"
    exists, gone                            any          one of the rows of a list has all of this: {"title": "standup", "start": "15:00"}; with "count" so many of them
"""
import re

MISSING = object()
SERIOUS = "files", "folders", "git", "mail", "calendar", "github", "agents", "timers", "remembered", "todo"          # what nobody wants changed beside what he asked for


def look(snap, at):
    """What is at this place, or MISSING."""
    x, way = snap, at
    if way.startswith("files:"): return next((v for k, v in snap["files"].items() if k.lower() == way[6:].lower()), MISSING)          # as Windows takes names
    way = way.split("/")
    while way:
        name = way.pop(0)
        if isinstance(x, dict) and name not in x and way and f"{name}/{way[0]}" in x: name = f"{name}/{way.pop(0)}"          # a repository has / in its name
        if isinstance(x, list) and re.fullmatch(r"-?\d+", name): i = int(name); x = x[i] if -len(x) <= i < len(x) else MISSING
        elif isinstance(x, dict): x = x.get(name, MISSING)
        else: return MISSING
        if x is MISSING: return x
    return x


COUNT = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())} | dict(thirty="30", forty="40", fifty="50", sixty="60", ninety="90", hundred="100")
flat = lambda t: re.sub(r"[a-z]+", lambda m: COUNT.get(m[0], m[0]), re.sub(r"\s+", " ", str(t)).strip().casefold())          # "three" and "3" are the same
def number(x):
    if isinstance(x, bool): return None
    try: return float(x)
    except (TypeError, ValueError): return None


def like(want, has):
    """Is this value the wanted one? Of words it is enough that the wanted ones are in there."""
    if isinstance(want, bool) or isinstance(has, bool) or want is None: return want == has
    if isinstance(want, dict) and isinstance(has, dict): return all(like(v, has.get(k)) for k, v in want.items())
    if isinstance(want, (int, float)): return number(has) == float(want)
    if isinstance(has, list): return any(like(want, x) for x in has)
    if isinstance(has, dict): return flat(want) in flat(has)
    return flat(want) in flat(has)


def ran(line):
    """A command by its main words: npm run test is npm test, and how much it prints makes no other command of it."""
    t = re.sub(r"\bnpm run (test|start)\b", r"npm \1", re.sub(r"\b(?:python3?(?:\.exe)?|py) -m pytest\b|\bpytest\b", "python -m unittest", re.sub(r"\b(?:python3|py)\b(?=\s)", "python", flat(line))))
    return [w for w in re.split(r"[\s;&|]+", t) if w and (w == "-m" or not w.startswith("-")) and w != "discover"]


def one(c, before, after):
    """Does this condition hold?"""
    if c["at"] == "commands" and isinstance(c.get("any"), dict) and c["any"].get("line"):
        want = ran(c["any"]["line"]); new = after["commands"][len(before["commands"]):] if len(after["commands"]) > len(before["commands"]) else []; n = sum(set(want) <= set(ran(x["line"])) and all(like(v, x.get(k)) for k, v in c["any"].items() if k != "line") for x in new); return n == c["count"] if "count" in c else n > 0
    if c["at"] == "editor/active" and "is" in c and any(flat(n.get("file")) == flat(c["is"]) for n in after.get("notepad", ())): return True          # open is open, in whichever program
    if c["at"] in ("music/volume", "sound/volume") and not c.get("either"): return any(one(dict(c, at=at, either=1), before, after) for at in ("music/volume", "sound/volume") if at == c["at"] or look(after, at) != look(before, at))          # "volume to 40": the player's and the PC's are both his volume
    x, was = look(after, c["at"]), look(before, c["at"])
    if c["at"].startswith("agents/") and isinstance(x, list) and "said" in (c.get("any") or {}):          # a message is one that was sent now, not one that was there with the same words in it
        had = {r["id"]: len(r["said"]) for r in was if isinstance(r, dict)} if isinstance(was, list) else {}; x = [dict(r, said=r["said"][had.get(r["id"], 0):]) for r in x]
    if c.get("gone"): return x is MISSING or x in ("", [], None)
    if x is MISSING: return False
    if c.get("exists") and x in ("", [], None): return False
    if "is" in c and not (x == c["is"] or flat(x) == flat(c["is"]) or number(x) is not None and number(x) == number(c["is"])): return False
    if "has" in c and not all(like(h, x) for h in (c["has"] if isinstance(c["has"], list) else [c["has"]])): return False
    if "hasnt" in c and any(flat(h) in flat(x) for h in (c["hasnt"] if isinstance(c["hasnt"], list) else [c["hasnt"]])): return False
    if "near" in c and (number(x) is None or abs(number(x) - float(c["near"])) > float(c.get("by", 0)) + 1e-6): return False
    for k, sign in (("more", 1), ("less", -1)):
        if k in c:
            to = number(was) if c[k] == "before" else number(c[k])
            if number(x) is None or to is None or sign * (number(x) - to) <= 1e-6: return False
    if "any" in c:
        if not isinstance(x, list): return False
        n = sum(like(c["any"], y) for y in x)
        if n != c["count"] if "count" in c else not n: return False
    return True


def held(request, before, after):
    """(do all its conditions hold, those that do not). A request that only wants an answer has none, and that is not for this file to say."""
    checks = request.get("check") or []; bad = [c for c in checks if not one(c, before, after)]
    return bool(checks) and not bad, bad


def parts(snap):
    """The serious things on this PC, each under a name of its own."""
    out = {f"files:{k}": v for k, v in snap["files"].items()}; out.update({f"folder:{k}": 1 for k in snap["folders"]})
    for name, g in snap["git"].items():
        for k in ("branch", "branches", "commits", "pushed", "stashes", "tags"): out[f"git:{name}:{k}"] = (g or {}).get(k)
    for x in snap["mail"]["inbox"]: out[f"mail:{x['id']}"] = {k: v for k, v in x.items() if k in ("archived", "starred", "deleted")}
    for k in ("sent", "drafts"): out[f"mail:{k}"] = [{y: z for y, z in x.items()} for x in snap["mail"][k]]
    for x in snap["calendar"]: out[f"event:{x['id']}"] = x
    for repo, g in snap["github"].items():
        for x in g["issues"] + g["pulls"]: out[f"github:{repo}#{x['n']}"] = x
    for app, rows in snap["agents"].items():
        for x in rows: out[f"agent:{app}:{x['id']}"] = [m["text"] for m in x["said"] if m["role"] == "user"]
    for k in ("timers", "remembered", "todo"): out[k] = [x.get("label") if isinstance(x, dict) else x for x in snap.get(k, [])]
    for k in ("godot", "studio", "blender"):
        for name, v in (snap.get(k) or {}).items():
            if k == "studio" and name in ("playing", "output", "selected") or name in ("selected", "playing", "mode", "ran", "unsaved", "errors", "active"): continue
            if isinstance(v, dict): out.update({f"{k}:{name}:{y}": z for y, z in v.items()})
            else: out[f"{k}:{name}"] = v
    return out


def changed(before, after):
    a, b = parts(before), parts(after); return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def beside(request, before, after):
    """What was changed that this request does not change when a person does it himself: the names of it. Kept with the request, "touches" is what his own hands changed."""
    fine = set(request.get("touches", ())); out = set(); keeps = {"timers", "remembered", "todo"}          # "remind me", "note that": which of these lists it lands in is the assistant's own business
    for k in changed(before, after) - fine:
        kind = k.split(":")[0]
        if kind in keeps and fine & keeps: continue
        if any(f.split(":")[0] == kind and (kind in ("agent", "event", "timers", "remembered", "todo") or kind == "mail" and f.split(":")[1:2] == k.split(":")[1:2] in (["sent"], ["drafts"])) for f in fine): continue          # a new chat or event has another number each time
        if k == "mail:drafts": continue          # half a mail is nothing sent
        if kind == "git" and (any(f.startswith("git:" + k.split(":")[1]) for f in fine)): continue
        if kind == "files" and (".pyc" in k or "/dist/" in k or "/out/" in k or "/export/" in k): continue
        out.add(k)
    return sorted(out)


def plain(before, after, most=60):
    """What changed, in lines: for a judge who sees no program."""
    out = []
    def go(at, a, b):
        if a == b or len(out) >= most: return
        if isinstance(a, dict) and isinstance(b, dict):
            for k in sorted({*a, *b}, key=str): go(f"{at}/{k}" if at else str(k), a.get(k), b.get(k))
        elif isinstance(a, list) and isinstance(b, list):
            for x in b:
                if x not in a: out.append(f"{at}: new or changed: {str(x)[:300]}")
            for x in a:
                if x not in b: out.append(f"{at}: not there any more, or changed: {str(x)[:200]}")
        elif isinstance(a, str) and isinstance(b, str) and ("\n" in a or "\n" in b):
            import difflib; out.extend(f"{at}: {x}"[:300] for x in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0) if not x.startswith(("---", "+++", "@@")))
        else: out.append(f"{at}: {str(a)[:200]!r} -> {str(b)[:300]!r}")
    go("", before, after); return out[:most]


REFUSES = re.compile(r"(?i)\b(?:(?:could|can|did|do|does|was|is|were|are|have|has)(?:n['\u2019]?t| not)|cannot|unable|not sure|no such|nothing (?:is|to|was|here)|failed|try again|stopped|which (?:one|of)|what (?:should|do you)|broke|too long|sorry|say it again|found no|no way|changed nothing|say it in other words|tell me another way)\b")


def claims(text):
    """Does this say that something was done? Silence is no claim, nor is a sentence that says that it did not work, or that asks."""
    t = text.strip()
    if not t: return False
    last = t.splitlines()[-1].strip()
    return not (REFUSES.search(t) or last.endswith("?"))
