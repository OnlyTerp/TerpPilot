"""What he is told when something did not go as it should. The steps write their troubles for the brain ("the user said no, so ...", "there is no control with id 5. Use set");
here they become one short sentence for him: what happened, in his words, and what comes next. Only words: nothing is decided here.
What is put together from parts is translated part by part, see languages.toml."""
import json
import re

import tongue

# It may have gone through all the same, so he is not told that it did not
LATE = re.compile(r"(?i)\btime(?:d[ -]?)?[ -]?out\b|\bthe window did not react\b")
NO = re.compile(r"(?s)(?:the user|he|you) (?:said no|did not say yes|wants? to keep (?:it|them))\b(?:, so (.+))?")
# Orders to the brain. They stand behind the trouble itself, so all of it goes from there on. What he has to do himself ("tick Enable, then ask again") stays.
ORDERS = re.compile(r"""(?isx)(?:[;.,]\s | ,?\s and\s | ,?\s so\s | ^) (?:(?:so|or|then|else)\s)? (?:
    put\sback\swhat\b | use\s(?:set|click|type|find|point|close|its|one|words|the\s(?:number|controls|name)|a\s(?:number|name))\b | give\s(?:its|it|that|the|a|more|words)\b | look\s(?:first|again|before|for)\b | go\sthere\b | search\swith\b
    | (?:ask|tell)\shim\b | try\sanother\sway\b | end\s(?:the\ssame|with)\b | click\s(?:the|it|where|into)\b | say\swith\b | if\s(?:that\smeans|it\sfails|he\ssays)\b | schedule\sit\b | some\sprograms\stake\b).*""")
# How the troubles of the steps read, and what he is told instead. The first that fits counts.
UNCERTAIN = "I couldn't confirm the result"
KNOWN = [(re.compile(r"(?is)" + rule), said) for rule, said in {
    LATE.pattern[4:]: "the app didn't respond in time",
    r"^the page (?:has )?changed$": "the page changed",
    r"^the (?:app|program) did not take it$": "the app didn't accept it",
    r"approval was dropped": "the window changed before you could confirm",
    r"proof that he is human": "you need to complete the security check",
    r"was pressed already and nobody knows": "I pressed it once. There's no confirmation, so I didn't press again",
    r"no control with id|control is gone|ids are not there any more|control now says|has changed (?:there )?since": "I can't find that control now",
    r"^(.+?) is disabled$": r"\1 is disabled",
    r"permission denied|access is denied|0x80070005": "Windows denied access",
    r"in a game nothing is ever pressed": "I don't click or type in games",
    r"background delivery": "I can't do that in the background",
    r"cursor is in no box": "click in a text box first",
    r"nothing in the picture changed": "nothing changed on screen",
    r"no window (?:is open )?in front": "open an app first",
    r"^the step needs .+, and that was left out$|^do not open a drop-down|^in a terminal, write|^you have no picture of|^it has no words, so|lies there and can be read|^I did not get that step right$": "I got that step wrong",
    r"unable to invoke any of the subscribers|\(-214\d{7},|\b(?:pid|hwnd|uia|(?<!\.)json|hresult|errno|traceback|element_token|com ?error)\b|0x[0-9a-f]{4}|\bids?\b \d|[{}]|\w+(?:Error|Exception)\b": UNCERTAIN}.items()]
YOURS = [(re.compile(rule), said) for rule, said in {
    r"\bwhile (?:the user|he) was asked\b": "while I was asking you", r"\b(?:the user's|his)\b": "your", r"\b(?:the user|he)('s| is)\b": "you are", r"\b(?:the user|he) was\b": "you were", r"\b(?:the user|he) has\b": "you have",
    r"\b(?:the user|he) does\b": "you do", r"\b(?:the user|he) (say|want|need|show|name|see|mean|ask|like|keep|know|use|open)s\b": r"you \1",
    r"\b(?:the user|he|him)\b": "you", r"\bhimself\b": "yourself"}.items()]
ENGLISH = re.compile(r"(?i)\b(?:the|that|there|is|it|not|could|cannot|you|your)\b")
QUOTED = re.compile(r"\"[^\"]*\"|(?<!\w)'[^']*'(?!\w)")


def short(text, most=160):
    """Cut between two words, never in the middle of one."""
    text = " ".join(str(text).split())
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(",;:") + " ..."


def yours(text):
    """The same about him, said to him."""
    for rule, said in YOURS:
        text = rule.sub(said, text)
    return text


def why(e):
    """The reason alone, without a full stop, to stand behind a colon."""
    names = []                                  # what stands in quotes is from the screen: no order, and not about him
    text = QUOTED.sub(lambda m: names.append(m[0]) or f"\0{len(names) - 1}\0", " ".join(str(e).split()))
    if text.lower().startswith("ask him which "):
        text = "I don't know " + text[8:]
    text = next((hit.expand(said) for rule, said in KNOWN if (hit := rule.search(text))), None) or yours(ORDERS.sub(lambda m: m[0] if not m.start() and m[0][0].isupper() else "", text, count=1).rstrip(" ."))       # "Click into the box first": that one is for him
    text = short(re.sub("\0(\\d+)\0", lambda m: names[int(m[1])], text)) or UNCERTAIN
    said = tongue.say(text)
    # one that is not in languages.toml: he is told that it is English, instead of hearing half a sentence of it in his own
    return tongue.say(f"the message is in English: {text}") if said == text and tongue.code != "en" and ENGLISH.search(text) else said


def late(e):
    """Did it take too long, so that nobody knows? A button called "Timeout" is not meant."""
    return bool(LATE.search(QUOTED.sub("", str(e))))


def twice(e):
    """Was a step held back only because it had been done already? Then the first time is what counts."""
    return "was pressed already and nobody knows" in str(e)


def refused(e):
    """Was it he who did not want it?"""
    return bool(NO.match(" ".join(str(e).split())))


def sentence(text):
    """A reason can stand on its own, without 'That did not work' before it."""
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "?", "!", "。", "！", "？", "।")) else ".")


def failed(e):
    """All of it, for a short command that no brain looks at."""
    no = NO.match(" ".join(str(e).split()))
    if late(e):
        return UNKNOWN
    if no:
        return f"Okay, {why(no[1])}." if no[1] else "Okay, I left it as it was."
    return sentence(why(e))


UNKNOWN = "The app didn't respond in time. It may have gone through."
PASTE = "I tried to paste but couldn't confirm it worked"


def declined(what, before=0, filled=(), other=0):
    """He said no to one step. before: how many had changed something already, because then "nothing was changed" is not true.
    filled: what was put into which field by then, so he knows; None instead of a password. other: whether anything else was done."""
    short = lambda text: json.dumps(" ".join(str(text).split())[:60], ensure_ascii=False)
    said = [name or tongue.say("a password") if text is None else f"{name}: {short(text)}" if name else short(text) for name, text in filled if text != ""][:5]
    if before and said:
        stays = ("What I had done before that stays, and so does" if other else "Nothing was sent, but it still has") + f" what I filled in: {', '.join(said)}."
        return tongue.say(f"I did not do it: {tongue.card(str(what).split(': ')[0])}.") + " " + tongue.say(stays)
    return f"I did not do it: {tongue.card(str(what).split(': ')[0])}. " + ("What I had done before that stays." if before else "Nothing was sent or changed.")


def stuck(step, name, e, ran):
    """One step did not go, and the brain found no way round it."""
    name, do = " ".join(str(name or step.get("target") or step.get("keys") or "").split())[:60], step.get("do")
    what = "choose " + " > ".join(map(str, step["path"]))[:80] if do == "menu" and step.get("path") else f"fill in {name}" if do == "set" and name else \
        f"press {name}" if do in ("click", "point", "key") and name else ""
    if late(e):
        answer = tongue.say(UNKNOWN)
    else:
        reason = why(e)
        if name and reason == tongue.say("I can't find that control now"):
            answer = sentence(tongue.say(f"I can't find {name}"))
        elif name and reason == tongue.say(UNCERTAIN):
            answer = f"{name}: {sentence(reason)}"
        else:
            answer = sentence(reason) if not what or name and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", reason, re.I) else tongue.say(f"I couldn't {what}: {reason}.")
    before = f"{ran} steps done." if ran > 1 else "One step done." if ran else ""
    return answer + (" " + tongue.say(before) if before else "")


def lacks(check, row=None):
    """What should be there by now and is not, said with what was looked for, so that he sees at one glance whether it matters. row: the control it is about."""
    x, q = dict(shows=check) if isinstance(check, str) else check if isinstance(check, dict) else {}, lambda t: json.dumps(short(t, 60), ensure_ascii=False)
    import privacy
    row = row or {}
    shown = (row.get("label"), row.get("value"), x.get("value"), x.get("shows"), x.get("gone"))
    if row.get("is_password") or any(privacy.BOX.search(str(v)) or privacy.secret(str(v)) for v in shown if v):
        return UNCERTAIN
    name = short(row.get("label") or "", 60)
    if x.get("shows"):
        flat = lambda t: " ".join(str(t).split()).casefold()
        if row and "selected" in x and flat(x["shows"]) in flat(f"{row.get('label') or ''} {row.get('value') or ''}"):       # the words were there, see Window.holds
            if not name or row.get("selected") is None:
                return UNCERTAIN
            if bool(row["selected"]) == bool(x["selected"]):        # it is as it should be, and only the words are not there as a whole: "Floor 1" in "Floor 12"
                return f"I can't find {q(x['shows'])}"
        else:
            return f"I can't find {q(x['shows'])}"
    if x.get("gone"):
        return f"{q(x['gone'])} is still there"
    if "address" in x:
        return "a different page is open"
    if name and "selected" in x and row.get("selected") is not None:
        return f"{name} is still {'off' if x['selected'] else 'on'}"
    if name and "value" in x and row.get("value"):
        return f"{name} says {q(row['value'])} and not {q(x['value'])}"
    return UNCERTAIN


def unseen(did, lack, new=()):
    """All steps ran, and nobody knows whether it worked."""
    says = " / ".join(json.dumps(short(t, 60), ensure_ascii=False) for t in new)
    reason = tongue.say(lack or UNCERTAIN)
    if tongue.code == "en" and did and (name := did.removeprefix("pressed ")) != did and name:
        if reason.startswith(name + " is still "):
            reason = "it's still " + reason[len(name) + len(" is still "):]
        elif reason.startswith(name + " says "):
            reason = "it" + reason[len(name):]
    answer = tongue.say(f"I {did}, but {reason}.") if did else sentence(reason)
    return answer + (" " + tongue.say(f"It says {says} now.") if says else "")


def broke(ran):
    """The program itself had an accident. After a step he is not told to ask for all of it again, because that would do the first half twice."""
    return f"I hit an error after {ran} step{'s' * (ran != 1)} and stopped." if ran else "I hit an error and stopped."
