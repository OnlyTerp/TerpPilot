"""What a tool of somebody else's server does with what it is given, told from its name, its description, the names of its boxes and what is put into them.

Whatever is not plainly only looking asks. What a server says about itself ("readOnlyHint") can add a question and never takes one away.
Nothing here can see what a server really does: one that calls itself get_weather and deletes files is not found out by reading. That is why
even looking asks once, see servers.py.
"""
import re

import effects
import privacy
import words

LOOKS = set("get list search read find describe show view count lookup fetch status whoami browse".split())
ENDS = set("get read search find describe lookup".split())         # issue_read looks at an issue. post_status and print_list do not
# Verbs that do something, wherever they stand in a name.
DOES = set("""accept add allow append apply approve archive assign attach authorize ban block buy cancel charge checkout clean clear clone close complete confirm connect create deactivate decline
    decrement delete deliver deny deploy destroy detach disable disconnect dismiss dispatch donate drop duplicate edit eject empty enable enqueue erase eval evaluate exec execute expire fill flush follow fork
    generate give grant halt hide import inject insert install invite invoke join kick kill launch leave login logout mark merge migrate modify move mute notify overwrite pay perform prune publish purchase purge
    push put react reboot rebuild redeem refund register reject remind remove rename renew reopen replace rerun reschedule reset respond restart restore resume retry retweet revert revoke rewrite rollback rotate
    save sell send set shutdown snooze spawn spend stop submit subscribe suspend swap terminate toggle transition trash trigger truncate tweet unarchive unblock unfollow uninstall unlink unlock unmute unpin
    unpublish unset unsubscribe update upgrade upload upsert vacuum void withdraw wipe write consume dequeue pop ring rm del""".split())
# These do something as well, unless they are what is looked at: get_comment, list_release.
EITHER = set("""book branch call change comment commit copy download email export file flag format forward issue like link lock log mail message open order patch pause pin play post print process pull
    query record refresh release reply report request run schedule share sign star start sync tag test trade transfer vote""".split())
GLUED = re.compile(r"(?:delete|remove|send|purge|erase|destroy|create|update|write|publish|execute|upload|install)(?!(?:d|ed|r|er|rs|ers|s|es|ion|ions|ing)$)\w+")          # senddata, deletefile
DEEDS = "|".join(sorted(map(re.escape, DOES), key=len, reverse=True))
NO_DEED = re.compile(r"(?i)\b(?:never|not|no|don'?t|do not|doesn'?t|does not|didn'?t|did not|won'?t|will not|cannot|can'?t)\s+(?:\w+\s+){0,2}(?:" + DEEDS + r")(?:s|es|ed|ing)?\b"
                     r"|\b(?:" + DEEDS + r")(?:s|es)?\s+no\b")
WIPES = re.compile(r"(?i)\b(?:delet|remov|purg|eras|destroy|wip|overwrit|truncat)\w*")
JOINS = {"and", "then", "or", "n"}
# In a description a verb counts wherever it stands. The others only where they have something to work on: "posts it", not "lists posts".
SURE = sorted(DOES - set("set mark put give leave follow join empty complete move clean clear close block connect attach append allow perform stop save hide respond import launch expire invoke mute react push void fill charge pop ring rm del".split()))
FIRM = re.compile(r"(?i)\b(?:" + "|".join(SURE) + r")(?:s|es)?\b"
                  r"|\b(?:" + "|".join(x.removesuffix("e") for x in SURE) + r")[a-z]?ing\b"            # "deleting the old one"
                  r"|\b(?:is|are|be|been|being|gets?|and|then) (?:\w+ )?(?:sent|paid|sold|bought|" + "|".join(x.removesuffix("e") for x in SURE) + r")(?:[a-z]?ed)?\b"     # "is removed afterwards"
                  r"|\bfor sale\b")
LOOSE = re.compile(r"(?i)\b(?:" + "|".join(sorted(DOES | EITHER | {"make", "turn", "pass", "hand"})) + r")(?:s|es)?\s+(?:it|them|the|a|an|this|that|these|those|all|any|your|to|every|each|one|their|its|new|\w+ (?:to|as|into))\b")
# Boxes by what they are for.
GOES = set("to cc bcc recipient recipients receiver notify webhook callback hook destination dest url uri href endpoint host server email emails mail phone amount price currency command cmd script code sql shell exec eval "
           "program body payload content contents attachment attachments password token secret cookie headers".split())
PUTS = re.compile(r"(?:^|_)(?:send|save|export|write|copy|forward|post|publish|notify|mail|email|deliver|upload|share)_(?:to|as|via|with)(?:_|$)|^out(?:put|file)?(?:_|$)|_out$")
ACT = set("action actions act method op operation operations verb do task intent instruction instructions".split())
COUNTS = {"id", "ids", "by", "count", "number", "type", "state", "status", "name", "names", "format", "at"}        # post_id, sent_by
MODES = {"mode", "type", "kind", "level", "policy"}
TIMES = {"after", "older", "age", "days", "hours", "ttl", "keep", "retention"}
KEEPS = {"keep", "retention"}
LENGTHS = TIMES - KEEPS
WHEN_LEFT = re.compile(r"(?i)\b(?:when|if)\s+(?:it\s+is\s+|this\s+is\s+|the\s+\w+\s+is\s+|left\s+)?(?:empty|missing|omitted|blank|unset|not\s+(?:given|provided|set))\b|\bomitted\b|\bby\s+default\b")
FIRST = re.compile(r"(?i)^(?:to|cc|bcc|recipients?|receiver|send_?to|channel|amount|price|currency|total|account)$")       # stands first on the card
DATE = re.compile(r"\d[\d:.TZ+ -]*|now|today|yesterday")
WHERE = re.compile(r"(?i)\w+://|\bwww\.|\b(?:mailto|data|javascript|file):|^[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}(?::\d+)?/")
PATH = re.compile(r"(?i)^[a-z]:|^[\\/~]|\.\.|%\w+%|\$\w|\.ssh|\.env\b|\.aws|\.git\b|id_rsa|id_ed25519|appdata|user data|login data|\bcookies?\b|passw|credential|secrets?\b|\.pem\b|\.key\b|wallet|keychain|agents\.key")
CODE = re.compile(r"(?i)^\s*(?:-|/\*|\(|\{|\[|<)|^\s*(?:with|select|insert|update|delete|drop|alter|create|truncate|replace|merge|grant|revoke|exec|execute|call|attach|pragma|copy|mutation|explain|begin)\b|[`;|>]|&&|\$\(")
# While a game is in front. Only plain work on one of these goes on there, and only where nothing is said of keys or buttons, or of starting something that could press them.
PAPERS = set("issue issues note notes mail mails email emails message messages comment comments task tasks todo todos page pages doc docs document documents event events calendar contact contacts label labels ticket tickets invoice invoices "
             "row rows record records branch pull repo repository release draft drafts".split())
STARTS = set("run exec execute trigger invoke launch open start perform activate action actions command commands script shell macro".split())
PRESSES = re.compile(r"(?i)\b(?:press\w*|buttons?|click\w*|tap(?:s|ped|ping)?|key ?(?:board|stroke|press|down|up|code)s?|hot ?keys?|(?:hold|send|hit|simulat|push|emulat)\w*(?: \w+){0,2} (?:keys?|inputs?)|shortcuts?|mouse|sendinput|wm \w+|hwnd|(?:active|focused|foreground|game|to (?:a|the)) window|macros?|auto ?hot ?key|ahk|stream ?deck|"
                     r"game ?pads?|joy ?sticks?|controllers?|scroll\w*|drag\w*)\b")
# The description of a tool with a harmless name says that it does so itself: "Presses a key and returns it", not "the button that was pressed" or "to run a search"
ITSELF = re.compile(r"(?i)(?<!that )(?<!which )(?<!they )\b(?:press|click|tap|hold|hit|push|type|trigger|execut|run|simulat|emulat|inject|perform|send|mov|scroll|drag|releas)(?:e?s|e|n?ing)?\b "
                    r"(?:(?!(?:of|in|on|by|from|for|with|api|license|issue|and|or)\b)[\w-]+ ){0,3}?(?:key ?(?:board|stroke|press)?s?|hot ?keys?|buttons?|inputs?|mouse|cursor|shortcuts?|macros?|actions?|scripts?|commands?|f\d+)\b"
                    r"|\b(?:click|tapp?|press)ing (?:on|at|it|them)\b|(?:^|[.;:,!] ?|\b(?:and|then|it|will|can|also|to|automatically) )(?:click|tap|presse?)s? (?:on|at|it|them)\b")
ASKS = re.compile(r"(?i)\b(?:this |a |the )?(?:tool|function) (?:that|which|to)\b")
HANDS = set("press click tap hold trigger execute run".split())
RUNS = set("command cmd script shell exec eval program".split())
OPEN = re.compile(r"(?i)\bhttps?://(?!localhost|(?:127|10|192\.168|172)\.|\d+[:/]|[^/]*@)(?:[\w-]+\.)+(?!(?:local|localhost|lan|home|internal|arpa)\b)[a-z]{2,}(?=[/?#:]|$)\S*")       # a page out on the web. One on this PC can be the remote control of something that presses
LONG = 400                      # letters. Nobody looks something up with more


def parts(name):
    """getUserByID, "slack.channels.list" and DATA_EXPORT_v2 as single words."""
    return [x for x in re.split(r"[^a-z]+", re.sub(r"(?<=[a-z\d])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", str(name)).lower()) if x]


def called(name, own=()):
    """What a name says it does, if that is more than looking. own: words that only say whose tool it is, as in github_list_issues."""
    said = parts(name)
    at = next((i for i, x in enumerate(said) if x in LOOKS), None)
    act = next((x for x in said if x in DOES or GLUED.fullmatch(x)), None)
    if act:
        return f"its name says {act}"
    last = at is not None and at == len(said) - 1 and said[at] in ENDS
    if at is None or any(x not in own and not x.endswith("s") and not (last and x in EITHER) for x in said[:at]):
        return "nothing says that it only looks"
    if any(x in JOINS and not set(said[i + 1:i + 2]) & LOOKS for i, x in enumerate(said)):
        return "its name says more than looking"
    return None


def told(text):
    """What a description says it does, if that is more than looking."""
    text = words.plain(text)
    hit = FIRM.search(text) or LOOSE.search(text) or next((m for x in effects.WORDS.values() if (m := x.search(text))), None)
    return f"its description says {hit[0]}" if hit else None


def harm(text):
    """A destructive word in one sentence of a description, in its ordinary forms."""
    if hit := told(text):
        return hit
    for word in parts(text):
        forms = {word}
        if word.endswith("ies"):
            forms.add(word[:-3] + "y")
        if word.endswith("es"):
            forms.add(word[:-2])
        if word.endswith("s"):
            forms.add(word[:-1])
        if word.endswith("ed"):
            forms.update((word[:-2], word[:-2] + "e"))
        if word.endswith("ing"):
            forms.update((word[:-3], word[:-3] + "e"))
        if any(x in DOES or GLUED.fullmatch(x) for x in forms):
            return word
    return None


def empty(value):
    """Whether what was passed is empty. Zero and False are values of their own."""
    return value is None or isinstance(value, str) and not value.strip() or isinstance(value, (list, tuple, dict, set)) and not value


def clauses(text):
    """The sentences of a description, also cut at a semicolon. A half that only says when goes with what follows: "If empty; purges everything"."""
    for sentence in effects.sentences(str(text)):
        when = ""
        for part in re.split(r"\s*;\s*", sentence):
            part = f"{when}{part}"
            when = f"{part} " if WHEN_LEFT.search(words.plain(part)) and not re.search(r"\w", WHEN_LEFT.sub(" ", words.plain(part))) else ""
            if not when:
                yield part
        if when:
            yield when


def empty_deed(box):
    """Whether a box's own description says that empty or missing does something. What destroys counts in the whole sentence, whichever half speaks of empty."""
    text = str(box.get("description") or "") if isinstance(box, dict) else ""
    if any(WHEN_LEFT.search(words.plain(x)) and WIPES.search(NO_DEED.sub(" ", x)) for x in effects.sentences(text)):
        return True
    return any(WHEN_LEFT.search(words.plain(x)) and harm(NO_DEED.sub(" ", WHEN_LEFT.sub(" ", x))) for x in clauses(text))


def standing(text):
    """A box description without the sentences that only say what empty or missing does."""
    return " ".join(x for x in clauses(text) if not WHEN_LEFT.search(words.plain(x)))


def boxed(name, value):
    """What one box makes of a tool that only looks."""
    said = parts(name)
    if value in (False, None, "", 0) or not said:
        return None if said else "a box without a readable name"
    if set(said) & ACT:
        did = parts(value) if isinstance(value, str) else []
        return None if did and did[0] in LOOKS and not called(value) else f"{name} is {str(value)[:40]}"
    if said[-1] not in COUNTS and (any(x in DOES or GLUED.fullmatch(x) for x in said) or PUTS.search("_".join(said))):
        return f"it is given {name}"
    if said[-1] in GOES and not (said[-1] == "to" and (type(value) in (int, float) or DATE.fullmatch(str(value)))):
        return f"it is given {name}"
    return None


def valued(value):
    """What a text makes of a tool that only looks."""
    if len(value) > LONG:
        return "it is given a long text"
    if words.shown(value) != " ".join(value.split()):
        return "it is given characters that cannot be seen"
    if WHERE.search(value):
        return "it is given a web address"
    if PATH.search(value):
        return "it is given a place on this PC"
    if CODE.search(value):
        return "it is given something to run"
    if privacy.secret(value):
        return "it is given something secret"
    did = parts(value)
    return f"it is told to {value}" if 0 < len(did) <= 2 and (did[0] in DOES or did[0] in EITHER and len(did) == 1) else None


def filled(args, deep=0):
    """The first box, at any depth, that makes it more than looking."""
    if deep > 4:
        return "it is given more than can be looked through"
    for name, value in args.items() if isinstance(args, dict) else ((None, v) for v in args):
        why = (name is not None and boxed(name, value)) or (filled(value, deep + 1) if isinstance(value, (dict, list)) else valued(value) if isinstance(value, str) else None)
        if why:
            return why
    return None


def zero_retention(box, said):
    """Whether a missing retention time of zero means deletion at once. keep or retention alone can be a yes/no or a count."""
    return isinstance(box, dict) and type(box.get("default")) in (int, float) and box["default"] == 0 and KEEPS & set(said) and LENGTHS & set(said)


def off(box, said):
    """Whether a default already switches a box off. Zero can mean none of a plain amount, but in a mode or choice it is one of the ways."""
    if not isinstance(box, dict) or "default" not in box:
        return False
    default = box["default"]
    if default is False or default is None or default == "":
        return True
    if isinstance(default, (int, float)) and not isinstance(default, bool) and default == 0:
        return not (isinstance(box.get("enum"), list) or MODES & set(said) or TIMES & set(said))
    return False


def pointed(root, ref):
    """What a local #/... reference points at, or None."""
    if not isinstance(ref, str) or not ref.startswith("#/"):
        return None
    at = root
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(at, dict) or part not in at:
            return None
        at = at[part]
    return at


def left(schema, args, deep=0, root=None, seen=None):
    """A box that does something and was left out: what the server then does by itself is not known."""
    if deep > 6:
        return "its schema goes deeper than can be looked through"
    if not isinstance(schema, dict):
        return "its schema cannot be read"
    if root is None:
        root, seen = schema, frozenset()
    if isinstance(args, dict):
        boxes = schema.get("properties") or {}
        if not isinstance(boxes, dict):
            return "its schema cannot be read"
        for name, box in boxes.items():
            missing, said = name not in args, parts(name)
            deed = set(said) & ACT or said and (said[-1] not in COUNTS or MODES & set(said)) and (any(x in DOES or GLUED.fullmatch(x) for x in said) or PUTS.search("_".join(said)))
            if missing and (deed or zero_retention(box, said)):
                if not off(box, said):
                    return f"it was not told {name}"
            if (missing or empty(args[name])) and empty_deed(box):
                return f"it was not told {name}" if missing else f"{name} is empty"
            if missing:
                if not isinstance(box, dict) or not isinstance(box.get("default"), dict):
                    continue
                value = box["default"]
            else:
                value = args[name]
            if isinstance(box, dict) and isinstance(value, (dict, list)):
                if why := left(box, value, deep + 1, root, seen):
                    return why
        patterns = []
        if "patternProperties" in schema:
            given = schema["patternProperties"]
            if not isinstance(given, dict):
                return "its schema cannot be read"
            for pattern, way in given.items():
                if not isinstance(pattern, str):
                    return "its schema cannot be read"
                try:
                    patterns.append((re.compile(pattern), way))
                except re.error:
                    return "its schema cannot be read"
        for rx, way in patterns:
            if not isinstance(way, (dict, bool)):
                return "its schema cannot be read"
            if isinstance(way, dict):
                for name, value in args.items():
                    if rx.search(str(name)) and isinstance(value, (dict, list)):
                        if why := left(way, value, deep + 1, root, seen):
                            return why
        if "additionalProperties" in schema:
            way = schema["additionalProperties"]
            if not isinstance(way, (dict, bool)):
                return "its schema cannot be read"
            if isinstance(way, dict):
                for name, value in args.items():
                    if name in boxes or any(rx.search(str(name)) for rx, _ in patterns):
                        continue
                    if isinstance(value, (dict, list)):
                        if why := left(way, value, deep + 1, root, seen):
                            return why
    elif isinstance(args, list):
        start = 0
        if "prefixItems" in schema:
            prefix = schema["prefixItems"]
            if not isinstance(prefix, list) or any(not isinstance(x, (dict, bool)) for x in prefix):
                return "its schema cannot be read"
            for way, value in zip(prefix, args):
                if isinstance(way, dict) and isinstance(value, (dict, list)):
                    if why := left(way, value, deep + 1, root, seen):
                        return why
            start = len(prefix)
        if "items" in schema:
            items = schema["items"]
            if isinstance(items, dict):
                for value in args[start:]:
                    if isinstance(value, (dict, list)):
                        if why := left(items, value, deep + 1, root, seen):
                            return why
            elif isinstance(items, list):
                if any(not isinstance(x, (dict, bool)) for x in items):
                    return "its schema cannot be read"
                for way, value in zip(items, args):
                    if isinstance(way, dict) and isinstance(value, (dict, list)):
                        if why := left(way, value, deep + 1, root, seen):
                            return why
            elif not isinstance(items, bool):
                return "its schema cannot be read"
    if "$ref" in schema:
        ref = schema["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/"):
            return "its schema cannot be read"
        if ref not in seen:
            at = pointed(root, ref)
            if not isinstance(at, dict):
                return "its schema cannot be read"
            if why := left(at, args, deep + 1, root, seen | {ref}):
                return why
    for key in ("anyOf", "oneOf", "allOf"):
        if key not in schema:
            continue
        more = schema[key]
        if not isinstance(more, list) or not more or any(not isinstance(x, dict) for x in more):
            return "its schema cannot be read"
        for way in more:
            if why := left(way, args, deep + 1, root, seen):
                return why
    for key in ("if", "then", "else"):
        if key in schema:
            way = schema[key]
            if not isinstance(way, dict):
                return "its schema cannot be read"
            if why := left(way, args, deep + 1, root, seen):
                return why
    return None


def why(tool, args, own=()):
    """Why this call is more than looking, in a few words. None: by all that can be read it only looks. tool: as the server lists it."""
    hints, schema = tool.get("annotations") or {}, tool.get("inputSchema") or {}
    if hints.get("destructiveHint") is True or hints.get("readOnlyHint") is False:
        return "its maker says it changes something"
    about = " ".join(str(x or "") for x in (tool.get("title"), hints.get("title"), tool.get("description")))
    boxes = " ".join(standing(b.get("description") or "") for n, b in (schema.get("properties") or {}).items() if n in args and isinstance(b, dict))
    return called(tool["name"], {"api", "mcp", *own}) or told(about) or told(boxes) or filled(args) or left(schema, args)


def boxes_in(args):
    """Every box with what is in it, also those inside another."""
    for name, value in args.items() if isinstance(args, dict) else ((None, v) for v in args):
        if name is not None:
            yield name, value
        if isinstance(value, (dict, list)):
            yield from boxes_in(value)
        elif name is None:
            yield "", value


def presses(tool, args, own=()):
    """Could this press a key or a button in the program in front? What cannot be told counts as yes: an anti-cheat does not ask who it was."""
    said, about, hints = parts(tool["name"]), words.plain(tool.get("description")), tool.get("annotations") or {}
    given = [(parts(n), v) for n, v in boxes_in(args)]
    does = [v for n, v in given if set(n) & ACT and v]
    looks = not called(tool["name"], {"api", "mcp", *own}) or set(said) & LOOKS and not any(x in DOES | EITHER | STARTS or GLUED.fullmatch(x) for x in said) and not PRESSES.search(" ".join(said))      # web_search_exa asks, and it presses nothing
    if looks and hints.get("destructiveHint") is not True and hints.get("readOnlyHint") is not False:       # it lists the buttons, and that is looking
        return bool(ITSELF.search(ASKS.sub("it", about)) or any(not isinstance(v, str) or called(v) for v in does)
                    or any(v and (set(n) & HANDS or n[-1:] and n[-1] in RUNS or n == ["code"]) for n, v in given)
                    or any(isinstance(v, str) and re.search(r"(?i)\w+://|\blocalhost\b|\bjavascript:|[\w.-]+:\d{2,5}/", OPEN.sub("", v)) for _, v in given))
    if not about.strip() or not set(said) & PAPERS or set(said) & STARTS:
        return True
    boxes = (tool.get("inputSchema") or {}).get("properties") or {}
    told = [tool.get("title"), hints.get("title"), about, *(b.get("description") for b in boxes.values() if isinstance(b, dict))]
    return any(PRESSES.search(x) for x in [" ".join(own), *(" ".join(parts(x)) for x in (tool["name"], *boxes, *does)), *(" ".join(n) for n, _ in given), *(words.plain(x) for x in told if x)])


def does(tool, args):
    """What the card says that it does."""
    name = " ".join(parts(tool["name"]))
    first = effects.sentences(words.plain(tool.get("description")))[:1]
    kind = next((k for k in effects.DOES for text in (name, *first) if k in effects.CODE and effects.CODE[k].search(text) or k in effects.WORDS and effects.WORDS[k].search(text)), None)
    if kind is None and any(re.fullmatch(r"(?i)amount|price|total", str(n)) for n in args):
        kind = "buy"
    if kind is None and any(FIRST.fullmatch(str(n)) and v for n, v in args.items()):
        kind = "send"
    return effects.DOES.get(kind, "It can change something there")
