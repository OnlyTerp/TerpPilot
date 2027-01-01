"""When the brain refuses an ordinary press without having tried it: "click the pricing link", "open the second story", "go to settings". If exactly one thing that shows has the name he said, code presses it.

Never what sends, buys, deletes, publishes, signs in or needs a yes for any other reason, and never what does not show."""
import re
from urllib.parse import unquote

import disguise
import effects
import proof
import reflex
import signals
import tongue

ORDER = re.compile(r"(?:click|press|tap|hit|push|select|choose|pick|open(?: up)?|go(?: over| back)? to|take me to|bring me to|get me to|bring up|pull up|show me|switch to|check)(?: on)? (?:the |my |that |this )?(?P<what>.+)")
PLAYS = re.compile(r"\b(?:play|put on|throw on|watch|listen to|bump|blast)\b", re.I)            # that is for playit.py
KIND = re.compile(r" (?:button|link|icon|page|section|option|menu|feed|tab|one|post|story|article|video|result|item|entry|picture|thumbnail|chat|thread|conversation)$")
CARE = re.compile(r"\b(?:(?:sign|log)(?:in|on|up)?|register|account|password|passkey|join|follow|unfollow|like|unlike|save|block|report|call|download|upload|enable|disable|turn|switch off|permission|accept|agree|allow|cookies?|invite|book|bid|vote|add|cart|basket|subscribe|unsubscribe|donate)\b", re.I)
PROGRAM = re.compile(r"(?i)\.(?:exe|msi\w*|appx\w*|bat|cmd|ps1|vbs|jar|scr|reg|iso|img|dmg|pkg|apk|zip|rar|7z)$")
CALLS = re.compile(r"(?i)(?:tel|callto|sms|mms|facetime(?:-audio)?|sips?):")          # a number stands right behind it, as a port does behind the name of a site
AD = re.compile(r"(?im)^\W*(?:sponsored|advertisement|promoted|ads?|anzeige|gesponsert|werbung|publicidad|patrocinado|annonce|sponsoris\u00e9|publicit\u00e9|publicidade|sponsorizzato|pubblicit\u00e0)\W*$")
SMALL = {"the", "a", "an", "of", "on", "in", "at", "to", "for", "and", "my", "by", "about", "with", "from", "says", "called", "named"}


def leads(url, said):
    """Does this address do more than show a page: start a program or fetch one, run a script, change something?"""
    url = str(url or "").strip()
    if not url or url == "#" or re.fullmatch(r"(?i)javascript:\s*(?:void\s*\(?0?\)?)?;?", url):
        return False
    way = re.match(r"([A-Za-z][\w+.-]*):(?!\d)", url)
    return bool(way and way[1].casefold() not in ("http", "https") or CALLS.match(url) or PROGRAM.search(unquote(disguise.split(url).path)) or disguise.acts(url, said))


def advert(window, row):
    """Does it stand in an advert, by the words right around it?"""
    return bool(hasattr(window, "around") and AD.search(window.around(row["id"])[0] or ""))


def order(goal):
    """The name in his order, or nothing: more than one thing, a question or a no is not for here."""
    if "?" in goal and not re.match(r"(?i)\W*(?:(?:hey|ok|okay|yo|terp)\W+)*(?:can|could|would|will) you\b", goal):
        return ""
    said = reflex.plain(tongue.en(goal))
    m = ORDER.fullmatch(said)
    if not m or len(said.split()) > 12 or reflex.JOINED.search(said) or reflex.NOT_NOW.match(said) or re.search(r"\b(?:not|don't|dont|never|if|when|until|unless)\b", said):
        return ""
    return KIND.sub("", re.sub(r"^one (?=(?:about|with|called|named|from|on) )", "", m["what"]))         # "the one about lunch"


def hit(goal, window):
    """The one control he can only mean, as a row. Nothing if there is none, or two."""
    from pilot import acts                      # not at the top: pilot asks here
    name = order(goal)
    want = [w for w in reflex.written_words(name) if w not in SMALL]
    if not want or CARE.search(goal) or acts(goal) or not hasattr(window, "body"):          # only pages: a program's own window keeps no such list, and a press there only selects a file
        return None
    rows = [r for r in window.body if r["role"] in reflex.PRESSABLE and r.get("label") and reflex.usable(r)]
    fits = []
    for r in rows:
        has = reflex.written_words(r["label"])
        if all(any(w == h or len(w) > 4 and reflex.alike(w, h) for h in has) for w in want):
            fits.append((len(want) / max(1, len(has)), r))
    if not fits:
        return None
    exact = [x for x in fits if x[0] == 1]
    pile = [r for _, r in exact or fits]
    places = {r.get("value") or r["id"] for r in pile}
    r = pile[0]
    if len(places) > 1 or acts(r["label"]) or CARE.search(r["label"]) or proof.COMMITS.search(r["label"]) or signals.CHARGED.search(r["label"]):
        return None
    if r["role"] == "Hyperlink" and leads(r.get("value"), goal) or effects.means(r.get("hint")) or advert(window, r):
        return None                             # it says one thing, and its address or the page's own code another
    return r
