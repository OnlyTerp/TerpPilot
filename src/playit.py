"""Playing what is there: "play it", "yeah, play that", "the second one", "put on the one by Miles Davis", without a model.

What can be played is read from the page or the app in front. Which one he means: what he names, then what TerpPilot itself has just named, then its place on the page, then the
first one that is no advert, no channel and no short. A name that is nowhere to be seen is looked for on the site he uses. Then it is seen to play, or he hears why not.
"""
import difflib
import re
import time
from collections import namedtuple
from urllib.parse import parse_qsl, quote

import deck
import disguise
import door
import onhand
import page as pages
import pagelist
import pointing
import phrasing
import reflex
import sent
import tongue
import tunes
import undo
import words
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble
from pilot import KNOWN, Halt, No, Stop, Unsure, wording

# ---- his words ----------------------------------------------------------------
FRONT = re.compile(r"^(?:(?:yeah|yea|yes|yep|yup|ya|sure|okay|ok|k|bet|alright|all right|cool|nice|great|perfect|dope|sick|word|fine|no|nah|well|so|and|then|now|just|please|also|oh|ooh|uh|um|uhm|hmm|hey|yo|hell yeah|fuck yeah|hell yes|fuck it|screw it|man|bro|bruh|dude|"
                   r"terp ?pilot|terp|can you|could you|would you|will you|can we|could we|i want you to|i need you to|i want to|i wanna|let's|lets|go ahead and|go on and|go on|do me a favor and|for me|actually|maybe|like|sounds good|that works|that one's good|good one|for the love of god) )+")
BACK = re.compile(r"(?: (?:please|thanks|thank you|right now|already|then|man|bro|bruh|dude|buddy|mate|my guy|yo|for me|for us|real quick|quickly|terp ?pilot|terp|will you|would you|can you|okay|ok|yeah|instead|there|right there|over there|up there|down there|on (?:the|this|that) (?:page|screen|list|site|website|tab)|from the list|in the list|"
                  r"on there|on here|lol|haha))+$")
CURSE = r"(?:shit|crap|bitch|mother ?fucker|fucker|sucker|joint|banger|jawn|mf|bad boy|bastard|thing|stuff)"
KIND = r"(?:one|ones|song|track|tune|music video|video|vid|clip|music|record|cut|jam|episode|movie|film|show|stream|live ?stream|trailer|result|mix|performance)"
PLAY = r"(?:play|put on|throw on|watch|bump|blast|spin|listen to|(?:hit|press|click|smash|tap|push) play(?: on)?|hear|see|start playing|begin playing)"
WEAK = r"(?:start(?: up)?|run|turn on|fire up|go with|do|open|show me)"          # as much about other things: they count where something to play is all there is
PRESSED = re.compile(r"(?:hit|press|click|smash|tap|push) play on (?:it|this|that)(?: .+)?")
SAID = r"(?: (?:that |which )?(?:you|u) (?:(?:just|already) )?(?:said|found|mentioned|suggested|picked|named|recommended|showed me|pulled up|told me(?: about)?|were talking about|like|have there))?"
IT = re.compile(rf"(?:it|this|that|dat|these|those|them|that there|(?:(?:the|this|that|dat|dis) )?(?:same )?(?:{KIND}|{CURSE})|(?:this|that) (?:here )?(?:one|{CURSE})){SAID}|what you (?:just )?(?:said|found|suggested|mentioned|picked|named)|(?:this|that) (?:{KIND}|{CURSE}) (?:here|there)")
# "Play that shit", as the ears write it: "play that should", "play that ship". It is a name only where a title has that word
HEARD = re.compile(rf"(?:that|this|dat)(?:'s)? (?P<word>s+h+(?:[iea]+t?)?|sh(?:ould|oulda|ip|ips|eet|eets|ed|irt|e'?s|ut|ot|ift|eep|oot|all|ell|tick|ite)|ch(?:it|ip|eat|ick)|s(?:it|et|eat|ith|chitt)|{CURSE})")
MISSPOKEN = re.compile(rf"(?:played|plays|plate|place|placed) (?={HEARD.pattern.replace('?P<word>', '?:')}$)")          # and its verb
PLACE = {**reflex.FIRSTS, "top": 0, "4th": 3, "5th": 4, "sixth": 5, "seventh": 6, "eighth": 7}
PLACED = re.compile(rf"(?:the |that |this )?(?:very )?(?P<n>{'|'.join(sorted(PLACE, key=len, reverse=True))})(?: (?:(?:youtube|yt) )?(?P<of>shorts?|{KIND}|{CURSE}))?(?: (?:from the top|down)| (?:down|in|on) the (?:list|page))?|(?:the )?(?:{KIND} )?(?:number|no) (?P<figure>\d|one|two|three|four|five|six|seven|eight)(?: {KIND})?|(?:the )?{KIND} (?P<behind>one|two|three|four|five)")
# Where it is on the page, and no title: "the second one from the bottom". Nobody looks for these words
WHERE = re.compile(rf"(?=.*\b(?:{KIND}|{CURSE})\b)(?=.*\b(?:{'|'.join(PLACE)}|last|bottom|left|right|middle)\b)(?:(?:the|that|this|that's|is|very|number|no|in|on|at|from|of|to|down|up|side|list|page|row|youtube|yt|bottom|left|right|middle|last|\d|{'|'.join(PLACE)}|{KIND}|{CURSE})(?: |$))+")
NEXT = re.compile(rf"(?:the )?(?:next|following|other) one|(?:the )?following {KIND}|(?:some|any)thing (?:else|different)|(?:another|a different|some other) {KIND}|the one (?:after(?: (?:that|this|it))?|below(?: (?:that|this|it))?|under (?:that|this|it))|another one")
NAMED = re.compile(rf"(?:the|that|this) one (?:(?:that's|that is|which is) )?(?:by|from|with|about|of|called|named|where it says|that says) (?P<a>.+)|(?:the|that|this) (?P<b>.+?) (?:{KIND}|{CURSE})(?: (?:from|by) (?P<by>.+))?|(?:the )?(?:official )?(?:{KIND}) (?:called|named|by|from|about|with|of|for) (?P<c>.+)")
AT = r" (?:on|in|from|over on|using|with|en|auf|sur|em|no|su) (?:the |my )?(?P<on>youtube music|yt music|you ?tube|yt|spotify|twitch|sound ?cloud|vimeo)(?: app| com)?(?: (?:honey|babe|baby|sweetie|dear))?"
SITE = {"yt": "youtube", "you tube": "youtube", "yt music": "youtube music", "sound cloud": "soundcloud"}
SOME = re.compile(r"^(?:(?:me|us) (?=(?:some|something|a|an|any|another)\b))?(?:(?:some|something|a|an|any|another|a little|a bit of) )?(?:(?:really |very |super )?(?:good|nice|fire|dope|sick|cool|great|hard|random|decent|solid|banging|catchy|lit|badass|hot)(?: ass)? )*(?=\w)")
SONG_BY = re.compile(rf"^(?:{KIND}|songs|tracks|tunes|videos|clips|something|anything|stuff) (?:by|from|of) ")
HUNT = re.compile(rf"(?:find|search(?: up)?(?: for)?|look(?: up| for)|look for|pull up|get|bring up|show)(?: me| us)? (?P<what>.+?)(?:,)? (?:and|then|and then) (?:then |just )?(?:{PLAY}|{WEAK}) (?:it|that|this|one|one of them|(?:the )?first(?: (?:one|{KIND}))?|the best one|the top one|that {CURSE})")
# "Find me a good song by them": he wants to have it before him, and says nothing of playing it
TUNE = r"(?:song|songs|track|tracks|tune|tunes|music|music videos?|banger|bangers)"
SEEKS = re.compile(rf"(?:find|search(?: up)?(?: for)?|look(?: up| for)|look for|get|pull up|bring up|show|give|recommend|suggest|pick)(?: me| us)? (?P<what>.*\b(?:{TUNE}\b.*|(?:something|anything)\b.* (?:by|from) .+))")
MAKER = re.compile(rf"(?:(?:{TUNE}|(?:something|anything)(?: \w+){{0,2}}|stuff) )?(?:by|from) (?P<by>[^\W_][^ ]*(?: (?!about\b|that\b|with\b|where\b|which\b|for\b|the \w+$)[^ ]+){{0,4}})")
NO_TUNE = re.compile(r"\b(?:names?|titles?|lyrics?|chords?|tabs|sheet|what|who|which|whose|this|playing|played|my|our|your|his|her|their|playlists?|files?|folders?|mails?|emails?|documents?|computer|pc|laptop|disk|drive|downloads?|spotify|rid)\b| and \w+ (?:it|that|this|them|me|one)\b| then ")
# What makes it something else than a thing to play: his own files and lists, a game, a time, a condition, a no. It still counts if a thing with that very name is in front of him.
NOT = re.compile(r"\b(?:with me|against|role|louder|quieter|softly|shuffle|speed|files?|folders?|downloads?|usb|slides?|slideshow|presentation|voice ?mails?|messages?|recordings?|latest|newest|chess|by ear|tv|kitchen|speakers?|headphones|full ?screen|on (?:repeat|loop)|"
                 r"(?:my|your|our|his|her|their) (?:\w+ )?(?:playlists?|music|songs?|videos?|clips?|last|mix(?:es)?|library|favou?rites?|likes?|liked|queue|podcasts?|shows?|games?)|(?<=\w )(?:when|while|if|until|till|before|after|because|so) (?:i|i'm|i've|you|he|she|we|they|it|the)|in (?:a|an|one|two|three|five|ten|\d+) (?:\w+ )?(?:seconds?|minutes?|hours?)|"
                 r"every (?:day|night|morning|evening|hour|time)|the (?:games?|playlist|podcast|audiobook|radio|last|piano|guitar|drums|lottery))\b|\b(?:back|along|again|dead|dumb|tonight|tomorrow|last|playlist|outside)$|^(?:around with|it|that|this|them) ")
# "Whoever's got the most viewers", "the newest one": that has to be compared on the page, and is no title to look for
_BEST = r"(?:newest|oldest|latest|longest|shortest|biggest|largest|smallest|highest|lowest|best|worst|loudest|(?:most|least)(?: [\w-]+)?)"
RANKED = re.compile(rf"(?:.* )?(?:most|fewest|least|highest|lowest|biggest|largest) (?:\w+ )?(?:views?|viewers?|viewed|watched|watching|watchers|people|popular|likes?|liked|plays?|played|streamed|streams|listeners|listened|followers|followed|subs|subscribers|comments|audience|crowd|numbers?|counts?)(?: \w+)?(?: (?:right )?now)?|(?:the )?{_BEST}(?: (?:{KIND}|streamer|channel|stream))?")
# Not now, or not here: "play the second video later", "play that on my phone". A title may end like that as well: "See You Later"
_WHO = r"(?:i|i'm|i've|you|he|she|we|they|it|the|my|this|that)"
AWAY = re.compile(r"(?P<rest>.+?) (?:later(?: on| today)?|tonight|tomorrow(?: \w+)?|this (?:evening|afternoon|weekend)|(?:next|on) (?:week|(?:mon|tues|wednes|thurs|fri|satur|sun)day)|(?:before|after) (?:this|that|lunch|dinner|breakfast|work|school|bed|the \w+)|(?:in|after) (?:a|an|half an|a few|one|two|three|five|ten|\w+teen|\w+ty|\d+)(?: \w+)? (?:seconds?|minutes?|mins?|hours?|while|bit)|"
                  rf"at (?:\d[\d:]*(?: ?[ap] ?m)?|noon|midnight|\w+ (?:o'?clock|thirty|fifteen))|(?:when|once|if|whenever|as soon as|while|until|till|every ?time) {_WHO}\b.*|every (?:day|night|morning|evening|hour)|"
                  r"on (?:my|the|his|her|our|their) (?:\w+ )?(?:phone|iphone|ipad|tablet|laptop|tv|telly|television|chromecast|xbox|playstation|fire ?stick|watch))")
QUOTED = re.compile(r"(?:it|this|that) (?:is|was) (?:what|how|why|where) (?:i|he|she|you|they|we)\b.*(?:said|say|says|told|asked|meant|wrote)")
# A reported command, a question or an explicit deferral is not a title to search for.
ASIDE = re.compile(r" (?:(?:he|she|they|i|we) (?:said|asked|wrote|told (?:me|us|him|her|them))$|or (?:should|could|would|can|do) (?:i|we|you)\b|(?:but )?not(?:$| (?:now|yet|before|right now)\b)|(?:after|once|when|if|until|as soon as) (?:i|i'm|i've|we|we're|you|he|she|they)\b)")
NEAR_IT = re.compile(r" not the (?:\w+)(?: \w+)?$")          # "the second one, not the first"
# What one keeps an eye on, or minds: "watch my sessions", "watch out". And what one bumps up
MINDS = re.compile(r"\b(?:sessions?|agents?|builds?|render(?:ing|s)?|downloads?|uploads?|install\w*|prices?|charts?|portfolio|inbox|logs?|terminal|tests?|deploy\w*|pipeline|progress|timers?|clock|screen|windows?|tabs?|pages?|folders?|kids|until|out|back|step|mouth|language|tone|head)\b")
RAISES = re.compile(r"\b(?:up|down|by|to|volume|brightness|contrast|font|size|text|zoom|price|priority|version|timer|alarm|budget)\b")
HOUSE = re.compile(r"\b(?:lights?|kettle|coffee|tea|shoes|shirt|coat|jacket|hat|glasses|makeup|weight|calendar|hold|list|table|heating|heater|fan|oven|half|volume|sound|alarm|timer|notifications?|dark mode|night mode|wi ?fi|bluetooth|camera|microphone|mic|captions|subtitles|computer|pc|not|don't)\b")          # what else is put on or turned on
PARTS = re.compile(r"(?:the |a |an |its |his |her |their |some |any |all )*(?:live )?(?:lyrics?|words|captions?|cc|subtitles?|subs|comments?|replies|description|details|transcript|chat|channel|menu|settings|quality|speed|queue|history|homepage|home ?page|page|tab|window|shorts|playlists?|library|credits|chapters?)(?: (?:section|settings|menu|on|off|page|tab))?")          # what belongs to a video or its site and is none
STOPPED = re.compile(r"\b(?:don't|dont|do not|never|not|stop|no wait|wait no|never ?mind|cancel|if|when|until|tomorrow|later|tonight)\b")

# ---- what can be played -----------------------------------------------------------
Thing = namedtuple("Thing", "key title by row long short", defaults=(0, False))
VIDEOS = [re.compile(x) for x in (              # a link with one of these behind it plays something, on whatever page it stands
    r"youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/)([\w-]{6,})", r"youtu\.be/([\w-]{6,})", r"vimeo\.com/(?:channels/[\w-]+/|ondemand/[\w-]+/)?(\d{5,})\b", r"dailymotion\.com/video/(\w+)", r"twitch\.tv/videos/(\d+)", r"twitch\.tv/\w+/clip/([\w-]+)", r"clips\.twitch\.tv/([\w-]+)",
    r"netflix\.com/(?:\w\w(?:-\w\w)?/)?(?:watch|title)/(\d+)", r"tiktok\.com/@[\w.]+/video/(\d+)", r"disneyplus\.com/(?:[\w-]+/)?(?:play|video|browse/entity-)/?([\w-]+)", r"(?:primevideo\.com|amazon\.(?:com?\.)?[a-z]{2,3})/(?:.*/)?(?:detail|gp/video/detail)/(\w+)",
    r"open\.spotify\.com/(?:intl-\w+/)?(?:track|episode)/(\w+)", r"bing\.com/videos/riverview/relatedvideo\?(?:.*&)?mid=(\w+)")]
SPELLED = [re.compile(x) for x in (r"(?P<title>.+?) from [\w .]+? \u00b7 Duration: .+", r"(?P<title>.+?)(?: by (?P<by>.+?))? on [\w .]+?\. Play on .+", r"(?P<title>.+?) YouTube \u00b7 (?P<by>.+?) [\d.,]+[KMB]?\+? views.*")]
COUNTS = re.compile(r"(?i)\d|^\W*$|\bago\b|\bviews?\b|\b(?:new|live|verified|playlist|mix)\b")
SOUNDCLOUD = re.compile(r"^(?:https?://)?(?:www\.|m\.)?soundcloud\.com/((?!(?:search|popular|you|discover|stream|upload|charts|pages|tags|people|settings|messages|notifications|terms-of-use|mobile|pro|go|stations|imprint|jobs)\b)[\w-]+/(?!(?:sets|tracks|albums|popular-tracks|reposts|likes|followers|following|comments|recommended)(?:[/?]|$))[\w-]+)/?(?:\?.*)?$")
CHANNEL = re.compile(r"(?:youtube\.com)?/(?:@|channel/|c/|user/)|soundcloud\.com/[\w-]+/?$|vimeo\.com/(?!\d)[\w-]+/?$|/artist/")
TWITCH = re.compile(r"twitch\.tv/((?!(?:directory|videos|search|downloads|jobs|turbo|settings|subscriptions|p|products|prime|wallet|drops|store|legal|privacy)\b)\w{3,25})/?(?:\?.*)?$")
SHOWN_AT = re.compile(r"youtube\.com/(?:watch|live/|shorts/)|vimeo\.com/\d|dailymotion\.com/video/|twitch\.tv/videos/|netflix\.com/(?:\w\w(?:-\w\w)?/)?watch/")
MEDIA = re.compile(r"(?:^|\.)(?:youtube\.com|spotify\.com|twitch\.tv|netflix\.com|primevideo\.com|disneyplus\.com|soundcloud\.com|vimeo\.com|dailymotion\.com)$")
FILMS = re.compile(r"(?:^|\.)(?:youtu\.be|tiktok\.com|amazon\.(?:com?\.)?[a-z]{2,3})$")        # they have films as well, and are not only there for them
FINDER = re.compile(r"(?:^|\.)(?:(?:google|bing)\.(?:com?\.)?[a-z]{2,3}|duckduckgo\.com)$")            # the address of what it found can stand inside its own
TITLED = re.compile(r"(?i)\b(?:youtube(?: music)?|spotify|twitch|netflix|prime video|disney\+|soundcloud|vimeo|dailymotion)\b")
SEARCH = {**{k: v.search for k, v in tunes.PLACES.items()}, "twitch": "https://www.twitch.tv/search?term=", "soundcloud": "https://soundcloud.com/search/sounds?q=", "vimeo": "https://vimeo.com/search?q="}
HOSTS = {"youtube music": "music.youtube.com", "youtube": "youtube.com", "spotify": "open.spotify.com", "twitch": "twitch.tv", "soundcloud": "soundcloud.com", "vimeo": "vimeo.com"}
ASKED_AS = ("search_query", "q", "term", "query", "p")           # how the sites call what was searched for
LASTS = re.compile(r"(?i)(?:,? ?\b\d+ (?:hours?|minutes?|seconds?))+$")
OTHER = re.compile(r"(?i)\b(?:cover|karaoke|reaction|reacts?|reacting|remix|slowed|sped up|reverb|nightcore|8d|instrumental|type beat|tutorial|lesson|how to|loop(?:ed)?|\d+ hours?|extended|mashup|parody|full album|playlist|compilation|bass boosted|clean version|trailer|teaser|interview|snippet|reversed?|unofficial|not offici\w*|fan ?made|guitar|piano|8.?bit|live (?:at|in|from|on|aid|performance|session|version))\b|\(live\)")
KEEPS_OUT = re.compile(r"(?i)^playback error$|confirm you.re not a (?:bot|robot)|sign in to confirm|video (?:is )?(?:unavailable|private|not available)|isn.t available|age.restricted|not available in your (?:country|region)|(?:log|sign) (?:in|up)(?: for free)? to (?:listen|play|watch)|start listening with a free")
OPEN = {"the", "a", "an", "of", "by", "and", "with", "from", "my", "some", "um", "uh"}          # more of the name is coming
SMALL = set("a an the by of and or to in on for from at with my me some it is this that now".split())
ABOUT = set("official video audio music song songs track feat ft featuring one hd hq 4k lyrics lyric".split())          # what a title says besides the name
BUTTON = r"(?i)play(?: video| \(k\))?|abspielen|lire|reproducir|reproduzir|riproduci"
OFFER = "Shall I play it?"
RECENT = 600                                # seconds in which what was named last is still what "it" is


def clean(text):
    for rule, word in phrasing.MASKED:
        text = rule.sub(word, text)
    text = re.sub(r"\byou tube\b", "youtube", " ".join(words.clean(text)))
    while (bare := BACK.sub("", FRONT.sub("", text + " ").strip())) != text:
        text = bare
    return phrasing.SWEARS.sub("", text).strip()


def tokens(text):
    return re.sub(r"[^\w]+|_", " ", reflex.plain_letters(str(text or "").casefold().replace("\u2019", "'").replace("'", "")) if str(text or "").isascii() else "".join(map(reflex.bald, str(text or "").casefold().replace("\u2019", "").replace("'", "")))).split()


def song(window):
    """What the player in front of him shows: the title, and who it is by. Nothing on any other page, on a list of results, or in a private window."""
    if window is None or sent.BOOK.shut(window.at["window_id"]):
        return ""
    title = str(getattr(window, "title", "") or "")
    if str(getattr(window, "app", "") or "").casefold() == tunes.APP:
        return title
    title = named_tab(title)
    url = str(getattr(window, "url", "") or "")
    if not MEDIA.search(host_of(url)) or not film(url):
        return ""
    rows = getattr(window, "body", None) or []
    head = next((r["at"] for r in rows if len(r["label"]) > 2 and r["label"] in title and len(r.get("at") or ()) == 4 and any(r["at"])), None)
    by = head and next((r["label"] for r in rows if r["role"] == "Hyperlink" and CHANNEL.search(str(r["value"])) and 0 <= r["at"][1] - head[3] < 160 and abs(r["at"][0] - head[0]) < 160), "")      # right below the title. Further down are those who wrote a comment
    return f"{title} {by or ''}"


def core(text):
    """The words that tell one thing from another. All of them, where it has no others: of "Take On Me" only one would be left, and many titles have that."""
    every = tokens(text)
    named = [x for x in every if x not in ABOUT] or every
    rest = [x for x in named if x not in SMALL]
    return rest if len(rest) > 1 or rest and len(named) < 3 else named


def meant(text):
    """What he wants played: dict(it=True), dict(n=1), dict(next=True) or dict(name="blue in green"), with on= for a site he names. Nothing if this is not about playing."""
    said = clean(text)
    if not said or len(said.split()) > 16:
        return None
    if m := MISSPOKEN.match(said):
        return dict(wanted(said[m.end():]) or {}, weak=True)
    if m := HUNT.fullmatch(said):
        return wanted(m["what"], hunt=True)
    m = re.fullmatch(rf"(?P<how>{PLAY}|{WEAK})(?: (?P<what>.+))?", said) or re.fullmatch(r"(?P<how>put|throw|turn) (?P<what>.+) on", said) or re.fullmatch(r"(?P<how>give) (?P<what>it|that|this) a (?:play|listen|watch)", said)
    if not m:
        return None
    how, what = m["how"], m.groupdict().get("what") or ""
    weak = bool(re.fullmatch(WEAK, how)) or how in ("turn", "see", "hear", "put", "throw")
    if ASIDE.search(what) or how == "watch" and MINDS.search(what) and AWAY.fullmatch(what):
        return None
    if what.endswith(" again"):                 # from its start, or on from here? That is not for here
        return None
    if not what:
        return dict(it=True) if how.endswith("play") and how != "play" else None        # "play" alone goes on with what is there, see reflex.py
    got = wanted(what)
    if got and got.get("heard") and not re.match(r"play|start|begin|bump|blast|(?:hit|press|click|smash|tap|push) play|listen", how):
        return None                             # "put on that shirt", "open that sheet"
    if got and "name" in got and not how.startswith(("play", "watch", "listen", "start playing")) and HOUSE.search(got["name"]) and " by " not in got["name"]:
        got = dict(got, seen=True)
    if got and "name" in got and (how == "watch" and (MINDS.search(got["name"]) or re.match(r"(?:me|us|him|her|them|how|what|while|closely|carefully)\b", what)) or how in ("put on", "throw on") and HOUSE.search(got["name"]) and " by " not in got["name"] or how == "bump" and RAISES.search(got["name"])):
        got, weak = dict(got, seen=True), True
    elif weak and got and "name" in got and how not in ("put", "throw"):      # "open the Miles Davis one", if it is there. "Show me the lyrics" and "turn on subtitles" are about something else
        got = dict(got, seen=True) if got.get("shown") else None
    return dict(got, weak=True) if weak and got else got


def wanted(what, hunt=False):
    on = ""
    if m := re.fullmatch(rf"(?P<what>.+?){AT}", what) or re.fullmatch(rf"{AT.lstrip()} (?P<what>.+)", what):
        what, on = m["what"], SITE.get(m["on"], m["on"])
    elif m := re.fullmatch(r"(?P<what>.+) (?P<on>spotify|youtube music)", what):         # "play Miles Davis Spotify"
        what, on = m["what"], m["on"]
    what = re.sub(r"^(?:me|us) (?=(?:the|that|this) )", "", BACK.sub("", what))
    more = dict(on=on) if on else {}
    if (one := what.removesuffix(" now")) != what and NAMED.fullmatch(one) and " one " in one:
        what = one
    if QUOTED.fullmatch(what):
        return None
    if not hunt:
        if re.fullmatch(rf"(?:{IT.pattern})(?: again)? from the (?:very )?(?:start|beginning|top)", what):
            return None                         # the one that is open, over again: the player's, see reflex.moves()
        if PLACED.fullmatch(one := NEAR_IT.sub("", what)):
            what = one
        if (m := AWAY.fullmatch(what)) and (not (now := wanted(m["rest"])) or "name" not in now or now.get("shown") or now.get("some")):
            return None                         # nothing of it is for now, and the words are no title
        what = what.removesuffix(" now") if IT.fullmatch(what.removesuffix(" now")) or PLACED.fullmatch(what.removesuffix(" now")) else what
        if IT.fullmatch(what):
            return dict(it=True, **more)
        if m := HEARD.fullmatch(what):
            return dict(it=True, heard=m["word"], **more)
        if re.fullmatch(r"(?:the|that|this) short", what):
            return dict(n=0, short=True)
        if NEXT.fullmatch(what):
            return dict(next=True)
        if (by := pagelist.thing(what)) and "by" in by:         # "the most watched one"
            return by
        if m := PLACED.fullmatch(what):
            n = PLACE[m["n"]] if m["n"] else int(reflex.NUMBERS.get(m["figure"] or m["behind"], m["figure"])) - 1
            return dict(n=n, **(dict(short=True) if (m["of"] or "").startswith("short") else {}))
        if WHERE.fullmatch(what):
            return None
    m = None if hunt else NAMED.fullmatch(what)
    name = m and (m["a"] or m["c"] or " ".join(filter(None, (m["b"], m["by"])))) or what
    if name in reflex.PLACED | {"same", "current", "whole", "next few"}:         # "the next song" is the player's, see reflex.py
        return None
    some = SOME.match(name)
    name, some = name[some.end():], bool(some and some[0].strip())
    name = SONG_BY.sub("", name)
    name = name[3:] if some and name.startswith("by ") else name             # "something good by Miles Davis"
    if not name or not core(name) or name.split()[-1] in OPEN or PARTS.fullmatch(name):
        return None
    if re.match(rf"(?:that|this) .*\b{KIND}\b", name) and not re.search(r"\b(?:again|back)\b", name):
        name = name[5:]                         # "that lullaby song the kids like": he describes it, and a search finds it
    title, by, maker = name.rpartition(" by ")
    ranked = not by and RANKED.fullmatch(what if m else name) and not (m is None and not re.match(r"(?:the|that|who|which|what)", what) and len(name.split()) < 3)
    if ranked:
        return dict(name=name, seen=True, ranked=True, **more)
    seen = bool(NOT.search(maker if by else name) or tunes.GAME.search(name) or tunes.CARDS.fullmatch(what) or tunes.LATER.search(name) or tunes.BACK.search(name))
    return dict(name=name, **more, **(dict(some=True) if some else {}), **(dict(seen=True) if seen else {}), **(dict(shown=True) if m else {}), **(dict(hunt=True) if hunt else {}), **(dict(ends=True) if m and m["b"] and not m["by"] else {}))


def seeks(text):
    """The song he wants found: dict(name="miles davis", some=True, clear=True), clear when it is all said and nobody has to think of one. Nothing for any other search."""
    said = clean(text)
    m = None if len(said.split()) > 16 or HUNT.fullmatch(said) else SEEKS.fullmatch(said)
    if not m:
        return None
    what, on = m["what"], ""
    if at := re.fullmatch(rf"(?P<what>.+?){AT}", what):
        what, on = at["what"], SITE.get(at["on"], at["on"])
    what = BACK.sub("", what)
    if NO_TUNE.search(what) or AWAY.fullmatch(what) or ASIDE.search(what) or STOPPED.search(said):
        return None
    name = what[SOME.match(what).end():]
    by = MAKER.fullmatch(name)
    return dict(name=by["by"] if by else name, some=True, **(dict(on=on) if on else {}), **(dict(clear=True) if by else {}), **({} if on or re.search(rf"\b{TUNE}\b", what) else dict(loose=True)))


# ---- which one -------------------------------------------------------------------
def same(a, b):
    """One word as he said it and as it is written: "halleluja" was heard for "Hallelujah"."""
    return a == b or len(a) > 3 and len(b) > 3 and (a[0] == b[0] and difflib.SequenceMatcher(None, a, b).ratio() >= .8 or reflex.sound(a) == reflex.sound(b)) or len(a) > 3 and (a + "s" == b or b + "s" == a)


def share(want, thing):
    """How much of what he said is in its title and its maker's name."""
    has = tokens(f"{thing.title} {thing.by}")
    joined = "".join(has)
    return sum(any(same(x, y) for y in has) or len(x) > 4 and x in joined for x in want) / max(1, len(want))


def best(things, name, some=False, near=()):
    """The one that fits the name best, of what a search for it brought: not a cover, a loop of an hour or a reaction, unless he asked for that. The order of the site decides between equals.
    near: what was on the page he said it on. "One more time", said among songs of one band, is theirs."""
    want = core(name)

    def worth(at):
        n, x = at
        odd = bool(OTHER.search(x.title)) and not OTHER.search(name)
        off = 0 < x.long < 60 or x.long > (4800 if some else 900)
        return -(share(want, x) + .3 * (bool(near) and share(near, x) == 1) - .4 * odd - .3 * off - .3 * x.short - .04 * n)
    return min(enumerate(things), key=worth)[1] if things else None


def seconds(label):
    """How long it is, where its name says so: "3 minutes, 2 seconds" or "3:02" at its end, "Duration: 3 minutes 2 seconds" in it."""
    m = LASTS.search(label) or re.search(r"Duration: (?:\d+ (?:hours?|minutes?|seconds?) ?)+", label)
    if m:
        return sum(int(n) * dict(h=3600, m=60, s=1)[u[0].lower()] for n, u in re.findall(r"(?i)(\d+) (hour|minute|second)", m[0]))
    m = re.search(r"\b(?:(\d+):)?(\d{1,2}):(\d\d)\W*$", label)
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]) if m else 0


def bare(label):
    return " ".join(LASTS.sub("", label).split())


def named_tab(title):
    """The name of the page, without the site's and the browser's behind it."""
    title = re.sub(r"(?: and \d+ more pages?)?(?: - [^-]{1,30})? - Microsoft\W* Edge$", "", title or "")
    return bare(re.sub(r"(?: [-\u2013\u2014|:] (?:YouTube|Google Chrome|Chromium|Brave|Vivaldi|Opera|Mozilla Firefox|Internet Archive))+$", "", title))


def host_of(url):
    """The site that this address really leads to, whatever else is written in it. Nothing for a script, a file or another program."""
    url = str(url or "").strip()
    parts = disguise.split(url if "//" in url.partition("?")[0] else "//" + url)
    return (parts.hostname or "") if parts.scheme in ("", "http", "https") and not parts.username else ""


def film(url):
    """The rule by which this address plays something, matched, or nothing. "evil.example/?next=youtube.com/watch?v=..." only talks of a video, and "notyoutube.com" is somebody else."""
    host = host_of(url)
    if FINDER.search(host) and (inner := re.search(r"[=/](https?://.+)", str(url).partition("//")[2])):
        return film(inner[1])
    if not (MEDIA.search(host) or FILMS.search(host) or FINDER.search(host)):
        return None
    at = re.sub(r"^\s*(?:https?:)?//", "", str(url))
    at = at[:len(host)].casefold() + at[len(host):]
    return next((m for rule in VIDEOS for m in [re.match(rf"(?:[\w-]+\.)*(?:{rule.pattern})", at)] if m), None) or SOUNDCLOUD.search(url)


def plays_at(url):
    """Is this the page of one video, on a site that is there for them?"""
    return bool(MEDIA.search(host_of(url)) and SHOWN_AT.search(url))


def key_of(url):
    return m[1] if (m := film(url)) else ""


def told_by(label):
    """Title, maker and seconds, where a search page puts all of it into the name of its link: "Blue in Green by Miles Davis on YouTube. Play on YouTube. 2:36", "Blue in Green from YouTube \u00b7 Duration: 3 minutes"."""
    m = next((m for rule in SPELLED for m in [rule.match(label)] if m), None)
    return m and (m["title"].strip(), " ".join((m.groupdict().get("by") or "").split()), seconds(m[0]))


LISTS = re.compile(r"[?&]list=(?:PL|OLAK|UU|LL|FL|RDEM|RDCLAK|RDMM)")
MIXED = re.compile(r"(?:My )?Mix(?:$|\s*[-\u2013\u2014]\s)")


def things(rows, url):
    """What can be played there, in its order: no advert, no channel, and not the one that is open already."""
    here, advert, found, last, bare_link = key_of(url), reflex.paid(rows), {}, None, None
    site = (disguise.split(url or "").hostname or "").removeprefix("www.")
    google = FINDER.search(site) and "google" in site
    for r in rows:
        label = r.get("label") or ""
        if not r.get("web", True) or advert(r) or r["role"] == "Group":
            continue
        if bare_link and r["role"] == "Text" and re.search(r"[^\W\d]{2}", label):         # the link has no name of its own, and what stands in it says what it is
            found[bare_link[0]] = Thing(bare_link[0], bare(label), "", bare_link[1])
            last, bare_link = bare_link[0], None
            continue
        link = r.get("value") or "" if r["role"] == "Hyperlink" else ""
        key = key_of(link)
        if site == "twitch.tv" and not key and host_of(link).endswith("twitch.tv") and (m := TWITCH.search(link)) and not url.rstrip("/").endswith("/" + m[1]) and " " in label.strip():
            key = m[1]                          # a channel that is live, by the card with its title
        if spelled := link and (google or FINDER.search(host_of(link)) and "bing.com/videos/" in link) and told_by(label):
            key = key or "?" + spelled[0]       # its address says nothing about where it leads
            found.setdefault(key, Thing(key, *spelled[:2], r, spelled[2]))
            continue
        if key and key != here:
            if not label.strip():
                bare_link = (key, r) if key not in found else None
                continue
            m = tunes.PLAYS.fullmatch(label)
            title = bare(m and (m["a"] or m["b"]) or label)
            if len(title) < 2 or re.fullmatch(r"(?i)[\d:.,\s]+|[\d.,]+[KMB]? views|video card|watch(?: now| video)?|thumbnail", label):           # its picture with the length on it
                continue
            if "youtube.com/results" in (url or "") and (LISTS.search(link) or MIXED.match(label)):
                last = None                     # a whole list, or a mix, is not one of the videos
                continue
            old = found.get(key)
            if not old or len(label) > len(old.row["label"]):
                found[key] = Thing(key, title, old.by if old else "", r, seconds(label), "/shorts/" in link)
            last = key
        elif last and (link and CHANNEL.search(link) and not label.endswith("avatar") or r["role"] == "Text" and not found[last].by and len(label) < 40 and not COUNTS.search(label) and label not in found[last].title and core(label)):
            name = re.sub(r"(?i)^go to channel ", "", label)
            if name and name not in found[last].by:
                found[last] = found[last]._replace(by=f"{found[last].by} {name}".strip())
    if site.endswith("soundcloud.com"):         # a track says whose it is. Its own pages about the site have addresses of the same form
        found = {k: x for k, x in found.items() if x.by or not SOUNDCLOUD.search(x.row.get("value") or "")}
    if site == "twitch.tv":                     # the channels at its left edge are on every page
        left = min((r["at"][0] for r in rows if r.get("web", True) and r["at"][2] > r["at"][0]), default=0)       # the window can stand anywhere
        found = {k: x for k, x in found.items() if x.row["at"][0] >= left + 60 or x.row["at"][2] - x.row["at"][0] >= 300}
        if found:
            line, order = None, {}                  # what the page writes first is not what stands first on it
            for x in sorted(found.values(), key=lambda x: x.row["at"][1]):
                line = x.row["at"][1] if line is None or x.row["at"][1] > line + 60 else line
                order[x.key] = line, x.row["at"][0]
            found = dict(sorted(found.items(), key=lambda kx: order[kx[0]]))
    if not found:                               # a player that has a button for each song
        left = max((r["at"][0] for r in rows if r["role"] == "Hyperlink" and re.search(r"/search/", r.get("value") or "") and r["label"] == "All"), default=60) - 60
        for r in rows:
            m = tunes.PLAYS.fullmatch(r["label"] or "") if r["role"] == "Button" and r.get("enabled", True) and r["at"][0] > left and not advert(r) else None
            if m and not re.fullmatch(r"(?i)(?:video|music|all|\(k\)|on .*|with .*)", name := m["a"] or m["b"]):
                found.setdefault(name, Thing(name, " ".join(name.split()), "", r))
    return list(found.values())


NAME = r"(?:[^\W\da-z_][\w'\u2019.$]*|\d+)(?:,? (?:(?:and|the|of|&|x|a|in|on|to) )?(?:[^\W\da-z_][\w'\u2019.$]*|\d+)){0,5}"
LEADS = re.compile(r"^(?:(?:try|play|maybe|how about|what about|you|could|i|i'd|go with|go|check out|listen to|here's|here is|found|playing|looking|sure|okay|yes|yeah|got it|then|this is|it's|that's) )+", re.I)


def quoted(text):
    """The names in a sentence of TerpPilot's: what stands in quotes, and "Blue in Green by Miles Davis"."""
    out = [m for m in re.findall(r"[\u201c\u201d\"]([^\u201c\u201d\"]{2,80})[\u201c\u201d\"]|(?<!\w)[\u2018'\u201a]((?:[^\u2018\u2019']|(?<=\w)['\u2019](?=\w)){2,80})[\u2019'](?!\w)", text)]
    out = [a or b for a, b in out]
    out = [x for x in out if not words.has_order(x) or re.search(re.escape(x) + r"\W? by [^\W\da-z_]", text)]          # "An easy one to begin with: \u201cset a timer for ten minutes\u201d" names no song
    flat = re.sub(r"[\u201c\u201d\u2018\"]|\u2019(?!\w)|(?<!\w)'|'(?!\w)", "", text)
    for name in map(re.escape, reversed(out)):  # what stands in quotes begins where the quotes do
        if m := re.search(rf"({name}) by ({NAME})", flat):
            return out, " by ".join(m.groups()).strip(" .,!?")
    m = re.search(rf"((?:{NAME})) ?by ({NAME})", flat)
    first = m and LEADS.sub("", m[1]).strip()
    return out, f"{first} by {m[2]}".strip(" .,!?") if first else ""


def title_in(text):
    """The title in a sentence such as "I can't play Miles Davis's 'Blue in Green' from YouTube", with whose it is."""
    names, by = quoted(text)
    if by:
        return by
    if names:
        name = names[0].strip(" .,!?")
        m = re.search(rf"({NAME})['\u2019]s (?:[\w-]+ ){{0,3}}[\u201c\u201d\"\u2018']{re.escape(names[0])}", text)
        return f"{name} by {LEADS.sub('', m[1])}" if m else name
    m = re.search(rf"\b(?:play|stream|start) ({NAME})(?=[ .,;:!?]|$)", text)
    return "" if not m or TITLED.search(m[1]) or re.search(r"['\u2019]s$", m[1]) else m[1].strip(" .,!?")


def told(things, text):
    """Which of these did that sentence name? Nothing if it named none of them, or something else."""
    names, _ = quoted(text)
    names = [n for n in map(core, names) if n]
    said = core(text)

    def worth(x):
        title = core(x.title)
        if names:
            return max(share(n, x) for n in names) if any(share(n, x) >= (1 if len(n) < 3 else .66) for n in names) else 0
        hits = sum(any(same(t, s) for s in said) for t in title)
        return hits if hits > 1 or hits and len(title) == 1 else 0
    ranked = [(worth(x), n) for n, x in enumerate(things)]
    most = max((w for w, _ in ranked), default=0)
    fits = [things[n] for w, n in ranked if w == most] if most else []
    rest = core(text)                           # two of that name: the one whose maker he heard as well, else the first of them
    return max(fits, key=lambda x: (share([t for t in core(f"{x.title} {x.by}")][:8] or [""], Thing("", " ".join(rest), "", None)) > .5, -things.index(x)), default=None)


LOOP = rf"(?:{IT.pattern}|(?:the|this|that) (?:whole )?(?:{KIND}|thing))"
LOOPS = re.compile(rf"(?P<on>(?:loop {LOOP}|repeat (?:the|this|that) (?:whole )?{KIND})(?: (?:forever|over and over|for me|non ?stop|again and again|on repeat))?|(?:put|play|keep|set|have|leave) {LOOP} (?:on (?:a )?(?:loop|repeat)|over and over(?: again)?|again and again|looping|looped|repeating|playing over and over)|keep (?:playing|looping|repeating) {LOOP} (?:over and over(?: again)?|again and again|on (?:loop|repeat)|forever)|keep (?:looping|repeating) {LOOP}|turn (?:on )?(?:the )?(?:loop|repeat)(?: on)?|(?:make|set) {LOOP} (?:to )?loop|enable (?:the )?loop|play {LOOP} on (?:loop|repeat) forever|loop)"
                   rf"|(?P<off>(?:stop|quit) (?:looping|repeating)(?: {LOOP})?|(?:turn|switch) (?:off (?:the )?(?:loop|loop mode|repeat|looping)|(?:the )?(?:loop|repeat|looping) off)|(?:loop|repeat) off|(?:stop|cancel|end|kill) the loop|turn (?:loop mode|the loop mode) off|(?:don't|do not) (?:loop|repeat) {LOOP}(?: any ?more)?|un ?loop {LOOP}|take {LOOP} off (?:loop|repeat))")
FETCH = re.compile(rf"(?:download (?:me )?{LOOP}|save (?:the|this|that) {KIND})(?: (?:to|on) (?:my|the|this) (?:pc|computer|laptop|disk|drive|desktop|downloads(?: folder)?))?(?: as (?:an? )?(?:mp3|mp4|video|file))?")
LYRICS = re.compile(rf"(?:show|get|give|find|open|bring up|pull up|look up|search(?: up)?(?: for)?|google)(?: me| us)? (?:the |its |his |her |their )?lyrics(?: (?:to|of|for|from) {LOOP})?|(?:i )?(?:want|need|wanna see|want to see|see) the (?:song )?lyrics|(?:show|give) me the song lyrics(?: (?:to|of|for) {LOOP})?")
SUBS = r"(?:the |some |any )?(?:subtitles?|subs|closed captions?|cc)"
WRITTEN = re.compile(rf"(?P<on>(?:turn|switch|put) (?:on {SUBS}|{SUBS} on)|(?:enable|show|add|give|display|gimme|put) (?:me |us )?{SUBS}|(?:i )?(?:want|need) {SUBS})(?: (?:for|on|to|in) {LOOP})?|(?P<off>(?:turn|switch|take) (?:off {SUBS}|{SUBS} off)|(?:disable|hide|remove|get rid of|kill) {SUBS}|{SUBS} off)(?: (?:(?:for|on|to|in|from) )?{LOOP})?")
SUBTITLED = re.compile(r"(?i)(?:subtitles/)?closed captions\b.*|subtitles\b.*|untertitel\b.*|sous-titres\b.*|subt[i\u00ed]tulos\b.*|sottotitoli\b.*|legendas\b.*")
TRIMMED = re.compile(r"(?i)^\(\d+\) |\s*[\[(][^\])]*\b(?:official|video|audio|visuali[sz]er|remaster(?:ed)?|lyrics?|hd|4k)\b[^\])]*[\])]|\s*[|\u2013-] (?:youtube(?: music)?|vimeo|dailymotion|twitch|spotify)$")
REPEATS = re.compile(r"(?i)(?:(?:enable|disable|turn (?:on|off)) )?(?:repeat|loop|wiederholen|r\u00e9p\u00e9ter|repetir|ripeti)\b(?!.*\b(?:orders?|purchases?|payments?|bookings?|donations?|bestellung|kauf|zahlung|pedido|compra|pago|commande|achat|paiement|ordine|acquisto|pagamento|encomenda)\b).*")          # "Repeat last order" is no loop


class Playit:
    DO, WHOLE = {"playit"}, True
    PROOF, unproven = "the player says how it is", ""          # a silent end: it has looked, and says in unproven where the player told nothing
    PROMPT = ""                                 # it is for his words, and the brain has the play step of tunes.py

    def __init__(self, host):
        self.host, self.where, self.outcome, self.said, self.last, self.choice, self.window = host, "", "", [], None, None, None
        self.put = None                         # the choice he had at the end of the last request

    # ---- his words --------------------------------------------------------------
    @staticmethod
    def media(window):
        """Is a site or an app in front that is there for playing? By its address or its name, without reading it."""
        url = str(getattr(window, "url", "") or "")
        return bool(url and MEDIA.search(disguise.split(url).hostname or "") or TITLED.search(str(getattr(window, "title", "") or "") or pages.native.title(window.at["window_id"])) or str(getattr(window, "app", "")).casefold() == tunes.APP)

    def quick(self, said, window):
        text = tongue.en(said)
        if re.fullmatch(r"(?:blender|godot(?:[_-]v?\d[\w.-]*)?|robloxstudio(?:beta)?|unity|gimp(?:-\d[\d.]*)?)\.exe", str(getattr(window, "app", "")), re.I):
            # A selection, scene or rotation in an editor isn't a title. "By" can
            # introduce an artist, but also the amount to move a named object.
            if move := re.fullmatch(rf"({PLAY}|roll) (.+)", clean(text)):
                what, turns = move[2], "" if move[1] in ("spin", "roll") else r"(?!)"          # Right Now is a song, "spin it right" is not
                amount = r"(?:\d+(?:deg)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|half|quarter)"
                music = re.search(rf"\b(?:{TUNE}|albums?|playlists?|videos?|spotify|youtube|soundcloud|twitch|vimeo)\b", what)
                artist = re.search(rf"\bby (?!(?:(?:a|an|minus|negative) )?{amount}\b)\w", what)
                if not music and not artist and re.search(
                    rf"\b(?:it|this|that|them|selected|selection|active|objects?|meshes|mesh|cubes?|spheres?|parts?|nodes?|models?|layers?|images?|canvas|scenes?|animations?|timeline|"
                    rf"{turns}(?:degrees?|radians?|turns?|axis|[xyz]|(?:counter)?clockwise|left|right|up|down|{amount}))\b", what
                ):
                    return None
        if self.choice and pointing.active(self.host, "play") and time.time() - self.choice[0] < 90 and (step := self.chosen(said)):
            return step
        web = window is not None and hasattr(window, "tap")
        front = web and self.media(window)
        if front and (deed := self.other(text)):
            return deed
        plain = reflex.plain(text)
        if tunes.ELSE.fullmatch(plain) and not front:
            return None                         # the next of the music behind what he does: tunes.py
        if any(rule.fullmatch(plain) for rule, *_ in reflex.FIXED) and not (front and PRESSED.fullmatch(clean(text)) and not SHOWN_AT.search(str(window.url or ""))):
            return None                         # "play the next song", "resume": the player's own keys, see reflex.py
        if (sought := self.tune(said, window)) and sought.pop("clear", False):
            return dict(sought, do="playit", seek=True, more=True)
        got = self.abroad(said) or meant(text)
        if not got:
            return None
        name = "name" in got
        if got.pop("weak", False) and not front:
            return None
        if not front and got.get("it") and re.fullmatch(r"(?:hit|press|click|smash|tap|push) play", clean(text)):
            return None                         # a button or a media key, not a search
        if name and plain.startswith("play "):
            # Leave a game or a replay of the PC's last seconds to the part that knows it.
            parts = getattr(self.host, "addons", {})
            if "hearsay" in parts and parts["hearsay"].replay(plain) or "2048" in plain and "react" in parts and parts["react"].quick(said, window):
                return None
        if name and not front and got.get("seen"):
            return None
        if name and not front:
            if got.get("on") not in (None, *tunes.PLACES) or got.get("shown"):
                return dict(got, do="playit", more=True)
            if tunes.wish(reflex.plain(said)):
                return None                     # music behind what he does: tunes.py
        if not web and (not name and not (got.get("it") and self.named()) or "by" in got):
            return None
        ends = got.pop("ends", False)
        return dict(got, do="playit", **(dict(more=True) if name and not ends or got.get("heard") else {}))      # more: "Blue in Green" may go on, "by Miles Davis". "The Miles Davis one" does not

    @staticmethod
    def other(said):
        """"Loop this shit", "stop looping", "download this video": what else is done with the one that is open."""
        text = clean(said)
        if m := LOOPS.fullmatch(text):
            return dict(do="playit", loop=not m["off"])
        return dict(do="playit", fetch=True) if FETCH.fullmatch(text) else dict(do="playit", lyrics=True) if LYRICS.fullmatch(text) else dict(do="playit", subs=not m["off"]) if (m := WRITTEN.fullmatch(text)) else None

    @staticmethod
    def whole(said):
        """One request in two halves: "find me a good song by Miles Davis and play it"."""
        return bool(HUNT.fullmatch(clean(tongue.en(said))))

    def abroad(self, said):
        """"Spiel das", "pon eso", "mets \u00e7a": the verb is one that plays {x} in his language, and what stands there for "it" is known."""
        if tongue.code == "en":
            return None
        its, flat = THAT.get(tongue.code), "".join(map(reflex.bald, words.clean(said)))
        return dict(it=True) if its and its.fullmatch(flat) else None

    def chosen(self, said):
        """His answer to "This one or that one?"."""
        _, pile = self.choice
        text = clean(tongue.en(said))
        if len(pile) == 1 and not text and self.said and self.said[-1][1].endswith(OFFER) and words.verdict(said) is True:
            return dict(do="playit", key=pile[0].key)
        m = PLACED.fullmatch(text)
        if m and m["n"] and PLACE[m["n"]] < len(pile):
            return dict(do="playit", key=pile[PLACE[m["n"]]].key)
        want = core(re.sub(r"^(?:the|that) | one$", "", text))
        fits = [x for x in pile if share(want, x) == 1] if want and len(want) < 9 else []
        return dict(do="playit", key=fits[0].key) if len(fits) == 1 else None

    def tune(self, goal, window):
        """The song to be found for him, if he is in a browser or names the site. "Something by Sam" is one only where music is."""
        sought = seeks(tongue.en(goal))
        if not sought or not (sought.get("on") or window is not None and hasattr(window, "tap")) or sought.pop("loose", False) and not self.media(window):
            return None
        return sought

    def rescue(self, goal, say, window):
        """The brain gave up on playing something without having tried: the step for what he meant, here or by a search. Nothing if he wanted anything else."""
        text = tongue.en(goal)
        said, polite = clean(text), re.match(r"\W*(?:\w+\W+){0,2}?(?:can|could|would|will) you\b", text, re.I)
        if re.search(r"\?\s*$", goal) and not polite or STOPPED.search(said) or window is None:
            return None
        web = hasattr(window, "tap")
        if sought := self.tune(goal, window):
            title = title_in(say)
            if not title and re.fullmatch(rf"(?:{TUNE}| )*", sought["name"]):
                return None                     # "find me a good song": what kind, it has to ask
            sought.pop("clear", None)
            return dict(sought, do="playit", seek=True, **(dict(name=title, some=False, ours=True) if title else {}))
        if not (verb := re.search(rf"\b{PLAY}\b", said) or MISSPOKEN.match(said)):
            return None
        found = [x for x in things(window.body, window.url) if not x.short] if web else []
        got = meant(said) or (meant(said[verb.start():]) if polite else None) or {}
        if got.get("it"):
            if self.here(window) or not found and self.named():
                return dict(got, do="playit")
            if (title := title_in(say)) and not told(found, say):
                return dict(do="playit", name=title, on=got.get("on") or "", ours=True, carries=True)
        name = re.split(rf"\b{PLAY}\b", said, maxsplit=1)[-1].strip()
        hit = (self.fits(name, found) if name and core(name) and not got.get("it") else []) or [x for x in [told(found, say)] if x] or found[:1] * bool(got.get("it"))
        if hit:
            self.choice = time.time(), hit[:1]
            return dict(do="playit", key=hit[0].key)
        if got.get("name") and not got.get("seen") and (web and self.media(window) or not got.get("weak")):
            return dict(got, do="playit")
        return None

    # ---- what was named last ------------------------------------------------------
    def noted(self, goal, r):
        if self.choice is self.put:             # he asked for something else since, so "the second one" is none of these
            self.choice = None
        self.put = self.choice
        if (say := str((r or {}).get("say") or "").strip()) and r.get("status") in ("done", "answer", "ask"):
            self.said = [*self.said[-3:], (time.time(), say, self.place(getattr(self.host.terppilot, "window", None)))]

    def place(self, window):
        """Which page that is: its site, its path and what was searched for there."""
        url = str(getattr(window, "url", "") or "")
        return url and (*disguise.split(url)[1:3], self.sought(window).casefold())

    def sentences(self):
        """What TerpPilot said last, the newest first: what came of requests, and what its voice said by itself."""
        talk = [t.partition(":")[2].strip() for t in getattr(self.host.terppilot, "talk", ()) if not re.match(r"(?i)(?:user|him|you):", str(t))][-3:]
        return [x[1] for x in reversed(self.said) if time.time() - x[0] < RECENT] + [t for t in reversed(talk) if t]

    def here(self, page):
        """The name it gave him last, if that was on this very page. He went on to another one since? Then "it" is what stands there."""
        at, say, place = (*self.said[-1], None)[:3] if self.said else (0, "", None)
        if not self.said:
            say, at = next(iter(self.sentences()), ""), time.time()
        return quoted(say)[0] if time.time() - at < RECENT and place in (None, "", self.place(page)) else []

    def named(self):
        """The last name TerpPilot gave him, as something to search for."""
        for s in self.sentences():
            names, by = quoted(s)
            if by or names:
                return by or names[-1]
        return ""

    # ---- doing it -----------------------------------------------------------------
    check = property(lambda self: self.host.terppilot.check)

    def serve(self, step, window):
        self.outcome, self.unproven, self.where, choice, self.choice = "", "", "", self.choice, None
        page, self.window = window if window is not None and hasattr(window, "tap") else None, window
        name, on = " ".join(str(step.get("name") or "").split())[:120], str(step.get("on") or "").casefold()
        try:
            if page is not None:
                page.steady()
                if not page.doc:
                    page.read()
                self.check()
            if page is not None and page.doc:
                if ("loop" in step or step.get("fetch") or "subs" in step) and page.url and not MEDIA.search(host_of(page.url)):
                    raise Unsure("this page is not a player")         # only its title says YouTube
                if "loop" in step:
                    return self.loop(page, step["loop"] is not False)
                if step.get("fetch"):
                    return self.fetch(page)
                if step.get("lyrics"):
                    return self.lyrics(page)
                if "subs" in step:
                    return self.subs(page, step["subs"] is not False)
                here = not step.get("hunt") and not step.get("seek") and (not on or HOSTS.get(on, "") == (disguise.split(page.url).hostname or "").removeprefix("www."))
                if here and (hit := self.which(step, name, page, choice)):
                    if isinstance(hit, str):
                        self.outcome = hit
                        return None if hit != "ask" else self.ask()
                    return self.start(page, hit)
            if step.get("seen") or step.get("key") or "loop" in step or step.get("fetch") or step.get("lyrics") or "subs" in step:
                raise Unsure("nothing here is called that")
            ours = step.get("ours") or not name and step.get("it") and self.named()
            if not name and not ours:
                raise Unsure("there is nothing to play here")
            return self.find(page if page is not None and page.doc else None, name or ours, on, bool(step.get("some")), bool(step.get("shown")), bool(ours), bool(step.get("carries")), bool(step.get("seek")))
        except (comtypes.COMError, ValueError):     # nobody knows how far it got
            raise Trouble("the page went away in the middle") from None

    def which(self, step, name, page, choice):
        """The thing he means on this page. Words instead: it is done already, or "ask"."""
        found, end = things(page.body, page.url), time.perf_counter() + 3
        while time.perf_counter() < end:        # the results are on their way. A site that changes its page in place has the new address first, and what was there before still stands on it
            asked = core(self.sought(page)) if self.sought(page) else ()
            if found and (not asked or any(share(asked, x) for x in found)) or not found and not getattr(page, "coming", bool)() and not getattr(page, "loading", bool)():
                break
            time.sleep(.1)
            self.check()
            found = things(page.steady().body, page.url)
        shorts, watching = bool(step.get("short")), plays_at(page.url) or SOUNDCLOUD.search(page.url or "")
        if not found and not name:              # they begin further down, below the head of a channel
            found = things(self.all(page), page.url)
        full = [x for x in found if x.short == shorts] or ([] if shorts else found)
        if isinstance(step, pointing.Pick):
            key = pointing.check(self.host, step, page)
            hits = [x for x in found if x.key == key and x.title == pointing.current(self.host).names[step.index]]
            if len(hits) != 1:
                raise Trouble("That one changed or is no longer on the page.")
            return hits[0]
        if step.get("key"):
            return next((x for x in found if x.key == step["key"]), None) if choice else None
        if name:
            def named(pile):
                fits = self.fits(name, pile)
                if step.get("seen") and not step.get("shown"):      # "... later": only if that is a word of its title. "The shortest" is none of the #shorts
                    fits = [x for x in fits if share(core(name), x) == 1 and (not step.get("ranked") or set(core(name)) <= set(tokens(x.title)))]
                return fits
            fits = named(full) or named(found)
            if not fits and watching and share(core(name), Thing("", page.title, "", None)) == 1:
                return self.go_on(page)         # it is the one that is open
            if not fits and not watching:
                every = things(self.all(page), page.url)         # further down
                fits = named(every)
            if len(fits) > 1 and not self.searched(name, page) and not self.alike(fits, name) and any(share(core(name), x._replace(by="")) == 1 for x in fits):        # "the one by them", and several are: the first
                self.choice = time.time(), sorted(fits[:2], key=lambda x: x.row["id"])
                return "ask"
            return fits[0] if fits else None
        if step.get("next"):
            if watching:
                return self.media_key("next", page)
            at = next((n for n, x in enumerate(full) if self.last and x.key == self.last.key), None)
            return full[at + 1] if at is not None and at + 1 < len(full) else full[1] if at is None and len(full) > 1 else None
        every = self.all(page) if step.get("by") or "n" in step and not shorts else []
        theirs = pagelist.own(every, page.url) if every and "n" in step else None
        # what is written on them decides, or the page's own list holds none of what can be played: the live ones at its edge are not "the first one"
        if step.get("by") or "n" in step and (not full and not MEDIA.search(host_of(page.url)) or theirs and not {x.row["id"] for x in full} & {r["id"] for t in theirs.things for r in t.rows}):
            hit, g = pagelist.choose(every, page.url, step.get("n"), step.get("by"))
            if step.get("by") and not {t.row["id"] for t in g.things} & set(page.rows):
                raise Unsure("nothing of that list shows yet")
            if not pagelist.harmless(hit.row, not g.alike):
                raise Unsure("that does more than play something")
            return next((x for x in found if x.key == key_of(hit.to)), None) or Thing(key_of(hit.to) or hit.to or hit.title, hit.title, "", hit.row)
        if "n" in step:
            n = int(step["n"])
            if n >= len(full):                  # further down than what shows
                full = [x for x in things(self.all(page), page.url) if x.short == shorts]
            return full[n] if 0 <= n < len(full) else None
        if (word := step.get("heard")) and not re.fullmatch(CURSE, word) and (hit := next((x for x in full if word in tokens(x.title)), None)):
            return hit                          # a title has that word: he said it
        spoken = self.sentences()
        if watching:                            # another one was named meanwhile, or it goes on with this one
            other = next((x for s in spoken[:1] for x in [told(full, s)] if x and share(core(x.title), Thing("", page.title, "", None)) < .7), None)
            return other or self.go_on(page)
        if hit := next((x for s in spoken for x in [told(full, s)] if x), None):
            return hit
        if full and (names := self.here(page)) and not any(self.searched(x, page) for x in names):
            return None                         # it named something, and that is not here: it is looked for
        if full:
            return full[0]
        plays = [r for r in page.body if r["role"] == "Button" and re.match(r"(?i)(?:play|abspielen|wiedergeben|lire|reproducir|reproduzir|riproduci)\b", r["label"] or "") and r.get("enabled", True) and not onhand.advert(page, r)]
        return Thing("", named_tab(page.title), "", plays[0]) if len(plays) == 1 else None

    def fits(self, name, pile):
        want = core(name)
        whole = [x for x in pile if share(want, x) >= (1 if len(want) < 4 else .75)]
        return sorted(whole, key=lambda x: (bool(OTHER.search(x.title)) and not OTHER.search(name), core(x.title) != want, pile.index(x)))

    def alike(self, fits, name):
        """Is the first of them the one, whatever the others are? When only its title has the name in it, or when the others are the same song again."""
        in_title = [x for x in fits if share(core(name), x._replace(by="")) == 1]
        first = {x for x in core(fits[0].title) if not any(same(w, x) for w in core(name))}
        return len(in_title) == 1 and in_title[0] is fits[0] or not first or all(2 * len(first & set(core(x.title))) >= len(first) for x in fits[1:])

    @staticmethod
    def sought(page):
        """What this page is a search for, if it is one."""
        return next((v for k, v in parse_qsl(disguise.split(page.url or "").query) if k in ASKED_AS), "")

    def searched(self, name, page):
        """Is this page a search for that?"""
        asked = self.sought(page)
        return bool(asked) and any(same(x, y) for x in core(name) for y in tokens(asked))

    @staticmethod
    def all(page):
        try:
            a = pages.client()
            return pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), pages.Known.of(page.at["window_id"]), True) if page.doc else []
        except (comtypes.COMError, ValueError, AttributeError):
            return []

    def ask(self):
        pointing.show(self.host, "play", ((x.key, x.title) for x in self.choice[1]), window=self.window)
        a, b = (x.title[:60] for x in self.choice[1])
        return f"Which one: \u201c{a}\u201d or \u201c{b}\u201d?"

    def media_key(self, act, page):
        me, step = self.host.terppilot, dict(do="pc", act=act)
        known = undo.before(me, step, page)
        me.services["pc"](step, page)
        undo.after(me, step, page, known)
        return "Next one." if act == "next" else "It plays."

    def go_on(self, page):
        """What is open plays, or goes on."""
        if deck.Deck(page).look():
            return self.media_key("play", page)
        self.where = named_tab(page.title)[:90]
        if self.runs(page, Thing(key_of(page.url), self.where, "", None)):
            self.stoppable(page)
        return self.outcome or f"Playing {self.where}."

    def stoppable(self, page):
        """It was started where it stands, so "undo that" stops it."""
        undo.note(self.host, "sound", "Stopped it.", lambda: self.host.terppilot.services["pc"](dict(do="pc", act="pause"), page))

    def free(self, page, row):
        """May this be pressed without a question? Asked about one further down as well, which the page has not listed, and never yes for a button in an advert or one that says something else by now."""
        if row["id"] not in page.rows:
            page.rows = {**page.rows, row["id"]: row}
        if row["role"] != "Hyperlink" and (hasattr(page, "named") and wording(dict(row, label=page.named(row))) != wording(row) or onhand.advert(page, row)):
            return False
        return not self.host.terppilot.risk(dict(do="click", id=row["id"]), page)

    def start(self, page, thing):
        """Presses it, and sees that it plays."""
        me, row, was = self.host.terppilot, thing.row, undo.spot(page)
        if not self.free(page, row):
            raise Unsure("that has to be asked about first")
        self.check()
        before, link = page.url, row.get("value") if row["role"] == "Hyperlink" else ""
        door.before_effect(me)
        self.where, self.last = thing.title[:90], thing
        page.click(row)
        me.window = page
        if link:
            there = lambda: page.steady().url != before and (thing.key[:1] in ("", "?") or thing.key in page.url)
            if not self.until(there, 2.5 if thing.key[:1] != "?" else 5):
                door.before_effect(me)
                page.visit(link)                # the press went astray, and the link says where it leads
                if not self.until(there, 5):
                    raise Trouble(f"{thing.title[:60]!r} did not open")
            undo.went(me, self.host.desktop, was)
        else:
            self.stoppable(page)
        self.runs(page, thing)

    def loop(self, page, on):
        """Over and over, by what the player itself has for it: a Repeat button, or on YouTube the Loop in the menu that a right click on the video opens."""
        for r in page.body:
            if r["role"] in ("Button", "CheckBox") and REPEATS.fullmatch(r["label"] or "") and "ytp-" not in str(r.get("hint")):
                return self.repeat(page, r, on)
        if not re.search(r"(?:^|\.)youtube\.com$", disguise.split(page.url).hostname or "") or not plays_at(page.url):
            raise Unsure("nothing here repeats what plays")
        item = self.menu(page)
        if not item:
            raise Trouble("the player does not show its Loop just now")
        if changed := self.ticked(item) != on:
            item.GetCurrentPattern(10015).QueryInterface(pages.U.IUIAutomationTogglePattern).Toggle()
            self.until(lambda: self.ticked(item) == on or not self.shown_now(item), 1)
            item = self.menu(page) if not self.shown_now(item) else item       # the menu closes with the press, so it is asked once more
            if not item or self.ticked(item) != on:
                raise Trouble("the player did not take that")
        if self.shown_now(item):
            page.key("escape")
        if changed:
            self.looped(page, on)
        self.outcome = "It loops now." if on else "It no longer loops."

    def looped(self, page, on):
        undo.note(self.host, "sound", "It no longer loops." if on else "It loops again.", lambda: self.loop(page.steady(), not on))

    def repeat(self, page, row, on):
        """A button that goes through off, all and one. How it is set, it says itself."""
        def state(r):
            label = (r["label"] or "").casefold()
            word = "all" if "repeat one" in label and label.startswith("enable") else "off" if re.search(r"^enable|\boff\b|^turn on", label) else "one" if re.search(r"\bone\b|^disable|^turn off", label) else "all" if re.search(r"\ball\b", label) else ""
            return word or {True: "one", False: "off"}.get(self.ticked(r["el"]), "")
        for n in range(4):
            now = next((r for r in page.steady().body if r["role"] == row["role"] and REPEATS.fullmatch(r["label"] or "")), None)
            if not now:
                break
            if state(now) == ("one" if on else "off"):
                if n:
                    self.looped(page, on)
                self.outcome = "It loops now." if on else "It no longer loops."
                return
            was = now["label"], self.ticked(now["el"])
            if not self.free(page, now):
                raise Unsure("that has to be asked about first")
            page.click(now)
            self.until(lambda: any(r["role"] == row["role"] and REPEATS.fullmatch(r["label"] or "") and (r["label"], self.ticked(r["el"])) != was for r in page.steady().body), 1)
        raise Trouble("I pressed Repeat, and it does not say what it is set to")

    @staticmethod
    def ticked(el):
        try:
            return el.GetCurrentPropertyValue(30086) == 1 if el.GetCurrentPropertyValue(30041) else None        # a switch, and whether it is on
        except (comtypes.COMError, AttributeError):
            return None

    @staticmethod
    def shown_now(el):
        try:
            return not el.CurrentIsOffscreen and bool(el.CurrentName)
        except comtypes.COMError:
            return False

    def menu(self, page):
        """The Loop in the player's own menu, opened if it is not."""
        a = pages.client()

        def find():
            found = page.doc.FindAll(4, a.CreatePropertyCondition(pages.CLASS, "ytp-menuitem"))
            rows = [found.GetElement(i) for i in range(found.Length)]
            return next((e for e in rows if e.GetCurrentPropertyValue(30041) and self.shown_now(e)), None)       # of all its lines only this one is a switch
        if item := find():
            return item
        film = page.doc.FindFirst(4, a.CreatePropertyCondition(pages.AUTO, "movie_player"))
        if not film:
            return None
        film.QueryInterface(pages.U.IUIAutomationElement3).ShowContextMenu()
        got = []
        self.until(lambda: got.append(find()) or got[-1], 2.5)
        return got[-1]

    def fetch(self, page):
        """The page's own Download, where it has one."""
        row = next((r for r in page.body if r["role"] in ("Button", "Hyperlink") and re.fullmatch(r"(?i)download(?: video| track| file)?", r["label"] or "") and not onhand.advert(page, r)), None)
        site = next((k.title().replace("tube", "Tube").replace("cloud", "Cloud") for k, h in HOSTS.items() if (disguise.split(page.url).hostname or "").removeprefix("www.") == h), "This page")
        if not row:
            self.outcome = f"{site} has no download button here."
            return
        if row["role"] == "Hyperlink" and onhand.leads(row.get("value"), "download"):
            self.outcome = "What this page offers as a download is a program, or no video at all, so I left it alone."
            return
        me = self.host.terppilot
        if (what := me.risk(dict(do="click", id=row["id"]), page)) and not self.host.approve(what):
            raise No(what)
        page.click(row)
        undo.note(self.host, "other", "That download was started. Delete the file if you do not want it.")
        self.outcome = self.unproven = f"I pressed {row['label']}."

    def subs(self, page, on):
        """The player's own button for them. One that is not there, or does not say how it is set, is for the brain."""
        row = next((r for r in page.body if r["role"] in ("Button", "CheckBox") and SUBTITLED.fullmatch(r["label"] or "")), None)
        if not plays_at(page.url) or not row or not row.get("el"):
            raise Unsure("the player shows no button for subtitles")
        was = self.ticked(row["el"])
        if was is None:
            raise Unsure("the player does not say whether they are on")
        if was == on:
            self.outcome = f"The subtitles are {'on' if on else 'off'} already."
            return
        me = self.host.terppilot
        count = me.past.count
        me.act(dict(do="click", id=row["id"]), page)
        for d in [d for d in me.past.done if d.n > count]:      # noted below, with a way back that looks how it is set by then
            me.past.drop(d)
        if not self.until(lambda: self.ticked(row["el"]) == on, 1.5):
            raise Trouble("the player offers no subtitles for this right now" if re.search(r"(?i)unavailable", row["label"]) else "the player did not take that")        # only then: YouTube can call them unavailable while they show
        self.outcome = f"The subtitles are {'on' if on else 'off'}."
        undo.note(self.host, "sound", f"The subtitles are {'off' if on else 'on'} again.", lambda: self.subs(page.steady(), not on))

    def lyrics(self, page):
        """A search for the words of the song that plays. Only what the player shows goes into it: its title, and who it is by."""
        if not song(page):
            raise Unsure("no song is open here")
        shown = title = named_tab(page.title)
        while (bare := TRIMMED.sub("", shown).strip()) != shown:
            shown = bare
        by = song(page).removeprefix(title).strip()
        name = f"{by} {shown}" if by and not set(core(by)) <= set(core(shown)) else shown
        self.where = f"the lyrics of {name[:80]}"
        self.check()
        self.host.terppilot.window = self.host.desktop.go(reflex.ENGINES["google"] + quote(f"{name} lyrics", safe=""), False, page)
        self.outcome = f"Here are the lyrics of {name[:80]}."

    def runs(self, page, thing):
        """Does it run? An advert in front of it counts. One that stands still is started, and what the page says instead he hears. Gives whether a Play button had to be pressed."""
        begun, pressed = time.perf_counter(), False
        rows = lambda pattern: [r for r in page.body if r["role"] == "Button" and re.match(pattern, r["label"] or "")]
        while (spent := time.perf_counter() - begun) < 6:
            self.check()
            try:
                if why := next((r["label"] for r in page.steady().body if r["role"] == "Text" and KEEPS_OUT.search(r["label"])), ""):
                    raise Trouble(f"{thing.title[:70]} is open, but the page does not play it. It says: {why[:120]}")
                if len(rows(r"(?i)(?:continue|sign in|log in) with \w+$")) > 1:
                    raise Trouble(f"{thing.title[:70]} is open, but this site wants you to sign in before it plays")
                d = deck.Deck(page).look() if page.doc else None
                if d and d.playing or not d and (page.sounding() or rows(tunes.STOPS.pattern) or pressed and spent > pressed + 1 and not rows(BUTTON + "$")):       # the button that was pressed is gone, or says Pause now
                    deck.begun(page)
                    return bool(pressed)
                if not pressed and spent > (1.5 if d else 2):
                    play = [r for r in rows(BUTTON + "$") if self.free(page, r)]
                    door.before_effect(self.host.terppilot)
                    if d and d.press(True) or play and (len(play) == 1 or thing.key in page.url) and not page.click(play[0]):
                        pressed = spent
            except Halt:
                raise
            except (Stop, comtypes.COMError):           # the page is being built
                pass
            time.sleep(.08)
        self.outcome = self.unproven = f"{thing.title[:70]} is open. I cannot tell from here whether it plays."
        return bool(pressed)

    def read_out(self, name, page):
        """Is this name one that TerpPilot read out to him from a mail, a document or another page that is no player? A code or an address is never a song."""
        if re.search(r"@|\d{4,}", re.sub(r"\b(?:19|20)\d\d\b", "", name)):
            return True
        public = lambda site: bool(site) and bool(MEDIA.search(site) or KNOWN.search(site))
        texts = [t for _, site, t in self.host.terppilot.lately if not public(site)]
        if page is not None and not public(host_of(page.url)):
            texts.append(page.text)
        want = " ".join(tokens(name.rpartition(" by ")[0] or name))
        if any(f" {want} " in f" {' '.join(tokens(t))} " for t in texts):
            return True
        at = self.said[-1][2] if self.said else None
        return " by " not in name and len(core(name)) > 3 and bool(at) and not public(at[0])

    def find(self, page, name, on, some, shown=False, ours=False, carries=False, seek=False):
        """Looks for it on the site he uses, and plays the best of what comes. ours: TerpPilot had named this, not he. carries: only what has that title. seek: he said nothing of playing, so it is shown to him and offered."""
        me, desk = self.host.terppilot, self.host.desktop
        site = (disguise.split(page.url).hostname or "").removeprefix("www.") if page is not None else ""
        app = str(getattr(self.window, "app", "")).casefold() == tunes.APP
        on = on or ("spotify" if app else next((k for k, h in HOSTS.items() if site == h), "youtube"))
        if on == "spotify" and not seek and (music := getattr(self.host, "addons", {}).get("tunes")):        # in the app there is no address to go to, only its search box
            return music.serve(dict(do="play", what=name, on=on, **(dict(some=True) if some else {})), self.window)
        among = self.sought(page) if shown and page is not None else ""           # "the one by them", among what he has just searched for
        address = SEARCH[on] + quote(f"{among} {name}".strip(), safe="")
        if (me.lifted(name, me.spoken + " " + " ".join(self.sentences()), getattr(page, "text", "") or "", 6) or ours and self.read_out(name, page)) and not self.host.approve(f'Look for "{words.shown(name)}" on {on.title()}'):
            raise No(f"look for it on {on.title()}")
        was, near = undo.spot(page) if page is not None else None, core(self.sought(page)) if page is not None and self.sought(page) and " by " not in name else ()
        there = desk.go(address, False, page)
        me.window, found = there, []
        if not hasattr(there, "tap"):
            raise Trouble("I cannot read that page")

        def look():
            found[:] = [x for x in things(there.steady().body, there.url) or things(self.all(there), there.url) if not x.short]          # a search for a band: its picture fills the screen, and the songs begin below
            return (self.searched(name, there) or not plays_at(there.url)) and any(share(core(name), x) >= .5 for x in found)
        self.until(look, 5)
        if shown:                               # not just the next best: he saw one, or thinks so
            found[:] = [x for x in found if share(core(name), x) == 1 and (not among or share(core(among), x))]
        if carries:
            title = core(name.rpartition(" by ")[0] or name)
            found[:] = [x for x in found if share(title, x) >= (1 if len(title) < 4 else .75)]
        hit = best(found, name, some, near)
        if not hit or not share(core(name), hit) and not self.searched(name, there):
            if shown and among:
                raise Trouble(f"I see none like that for {among[:60]!r}")
            raise Trouble(f"{on.title()} shows nothing for {name!r}")
        undo.went(me, desk, was)
        if seek:
            self.choice, self.last = (time.time(), [hit]), hit
            pointing.show(self.host, "play", [(hit.key, hit.title)], window=there, focus=0, verb="play")
            return f"Here is \u201c{hit.title[:90]}\u201d. {OFFER}"
        return self.start(there, hit)

    def until(self, test, wait):
        end = time.perf_counter() + wait
        while True:
            self.check()
            try:
                if test():
                    return True
            except Halt:
                raise
            except Stop:                        # the page is just being built
                pass
            if time.perf_counter() > end:
                return False
            time.sleep(.03)

    # ---- the rest of what an add-on has ---------------------------------------------
    def around(self):
        return ""

    def told(self, step):
        return ("" if self.where.startswith("the lyrics of ") else "Playing ") + self.where if self.where else "Looking for something to play"

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass


# "Yes, play that" in the other languages: what may stand in front, the verbs, what stands for "that", and what may stand behind. Compared without spaces and accents.
def either(phrases):
    """These phrases as a pattern, the longest first, as abroad() writes what he said."""
    return "|".join(sorted({re.escape("".join(map(reflex.bald, words.clean(x)))) for x in phrases} - {""}, key=len, reverse=True))


THAT = {of: re.compile(f"(?:{either(front.split('|'))})*(?:{either(f'{v} {x}' for v in verbs.split('|') for x in its.split('|'))})(?:{either(behind.split('|'))})*")
        for of, front, verbs, its, behind in (
    ("de", "ja|jo|ok|okay|gut|komm|los|dann|bitte|kannst du|na", "spiel|spiele|spiel mal|spiel doch|starte|start|mach|lass|hau", "das|es|den|die|das da|das ding|den schei\u00df|den scheiss|das lied|den song|das video|dieses lied|diesen song|dieses video|das ab|es ab|das an|den an|das laufen|den laufen", "bitte|mal|jetzt|ab|an|alter|doch"),
    ("es", "si|s\u00ed|vale|ok|okay|bueno|dale|venga|puedes|por favor|ya", "pon|ponme|reproduce|toca|dale play a|dale a|poner", "lo|la|eso|esa|ese|esto|esta|este|esa mierda|esa vaina|esa canci\u00f3n|esta canci\u00f3n|la canci\u00f3n|ese video|este video|el video|esa cosa", "por favor|ya|ahora|t\u00edo|wey|g\u00fcey"),
    ("fr", "oui|ouais|ok|okay|vas y|allez|d'accord|bon|tu peux|s'il te pla\u00eet", "mets|joue|lance|mettre|balance|\u00e9coute", "le|la|\u00e7a|cela|celle l\u00e0|celui l\u00e0|cette merde|cette chanson|la chanson|ce morceau|le morceau|cette vid\u00e9o|la vid\u00e9o|ce truc|ce son", "s'il te pla\u00eet|maintenant|stp"),
    ("pt", "sim|ok|okay|t\u00e1|beleza|bora|a\u00ed|pode|por favor|ent\u00e3o", "toca|p\u00f5e|coloca|bota|d\u00e1 play em|d\u00e1 play n|toque|coloque|solta", "isso|isto|essa|esse|ela|ele|essa merda|essa porra|essa m\u00fasica|esta m\u00fasica|a m\u00fasica|esse v\u00eddeo|este v\u00eddeo|o v\u00eddeo|esse som|a\u00ed", "por favor|agora|a\u00ed|cara|mano"),
    ("it", "s\u00ec|si|ok|okay|va bene|dai|allora|puoi|per favore", "metti|suona|riproduci|fai partire|avvia|manda", "lo|la|quello|quella|questo|questa|sta roba|quella merda|questa roba|quella canzone|questa canzone|la canzone|quel video|questo video|il video", "per favore|adesso|ora|dai"),
    ("nl", "ja|ok|oke|ok\u00e9|goed|kom|kun je|graag", "speel|draai|zet|start|doe", "dat|die|het|dit|deze|die shit|dat nummer|dit nummer|het nummer|die video|deze video|de video|die af|dat af|het af|die op|dat op|het op|die maar", "maar|even|alsjeblieft|nu|af|op|aan"),
    ("sv", "ja|jo|ok|okej|visst|d\u00e5|kan du", "spela|k\u00f6r|s\u00e4tt p\u00e5|starta", "den|det|den d\u00e4r|det d\u00e4r|skiten|den skiten|den l\u00e5ten|l\u00e5ten|den videon|videon|upp den|upp det", "tack|nu|d\u00e5"),
    ("no", "ja|jo|ok|okei|greit|da|kan du", "spill|spill av|sett p\u00e5|start|kj\u00f8r", "den|det|den der|det der|den dritten|den l\u00e5ta|den l\u00e5ten|l\u00e5ta|l\u00e5ten|den sangen|sangen|den videoen|videoen", "takk|n\u00e5|da|v\u00e6r s\u00e5 snill"),
    ("da", "ja|jo|ok|okay|fint|s\u00e5|kan du", "spil|afspil|s\u00e6t|start|k\u00f8r", "den|det|den der|det der|det lort|den sang|sangen|det nummer|den video|videoen|den p\u00e5|det p\u00e5|den sang p\u00e5", "tak|nu|p\u00e5"),
    ("fi", "joo|kyll\u00e4|ok|okei|no|voitko", "soita|toista|laita|pist\u00e4", "se|toi|tuo|t\u00e4m\u00e4|t\u00e4\u00e4|sit\u00e4|se biisi|toi biisi|tuo biisi|se video|toi video|se paska|se soimaan|toi soimaan", "nyt|kiitos|soimaan|py\u00f6rim\u00e4\u00e4n"),
    ("pl", "tak|no|ok|okej|dobra|dobrze|to|prosz\u0119", "pu\u015b\u0107|odtw\u00f3rz|zagraj|w\u0142\u0105cz|daj", "to|ten|t\u0119|tego|to g\u00f3wno|t\u0119 piosenk\u0119|ten kawa\u0142ek|ten utw\u00f3r|ten film|to wideo|ten filmik", "prosz\u0119|teraz|ju\u017c"),
    ("cs", "jo|ano|ok|dobře|tak|prosím", "pusť|přehraj|zahraj|spusť|dej", "to|ten|tu|tohle|tamto|to video|tu písničku|tu píseň|ten song|ten klip|tu věc", "prosím|teď|už"),
    ("sk", "hej|áno|ok|dobre|tak|prosím", "pusti|prehraj|zahraj|spusti|daj", "to|ten|tú|toto|tamto|to video|tú pesničku|tú pieseň|ten song|ten klip", "prosím|teraz|už"),
    ("hr", "da|ok|može|dobro|ajde|molim te", "pusti|sviraj|reproduciraj|stavi", "to|ovo|ono|tu|taj|tu pjesmu|tu stvar|ovu pjesmu|taj video|ovaj video", "molim|sad|sada"),
    ("hu", "igen|ja|ok|oké|jó|légy szíves|kérlek", "játszd le|játszd|indítsd el|indítsd|tedd be|rakd be|nyomd be", "azt|ezt|azt a számot|ezt a számot|azt a dalt|azt a videót|ezt a videót|azt a szart", "légy szíves|kérlek|most|már"),
    ("ro", "da|ok|bine|hai|te rog", "pune|redă|cântă|dă drumul la|porneşte|pornește", "o|asta|aia|ăla|ăsta|piesa asta|piesa aia|melodia asta|melodia|videoclipul ăsta|videoclipul|chestia aia", "te rog|acum"),
    ("tr", "evet|tamam|ok|olur|hadi|lütfen", "", "onu çal|bunu çal|şunu çal|onu aç|bunu aç|şunu aç|onu oynat|bunu oynat|şunu oynat|o şarkıyı çal|bu şarkıyı çal|şu şarkıyı çal|o videoyu aç|bu videoyu aç|o videoyu oynat|bu videoyu oynat|çal onu|çal bunu|aç onu", "lütfen|hadi|şimdi"),
    ("ru", "да|ага|ок|окей|давай|хорошо|ну|пожалуйста", "включи|включай|поставь|запусти|врубай|вруби|играй|сыграй|воспроизведи", "это|этот|эту|его|её|ее|то|вот это|эту песню|этот трек|это видео|эту хрень|это дерьмо|ту песню|тот трек", "пожалуйста|сейчас|уже"),
    ("uk", "так|ага|ок|окей|давай|добре|ну|будь ласка", "увімкни|вмикай|постав|запусти|врубай|грай|відтвори", "це|цей|цю|його|її|те|оце|цю пісню|цей трек|це відео|цю хрінь|ту пісню", "будь ласка|зараз|вже"),
    ("bg", "да|ок|окей|добре|хайде|моля", "пусни|пускай|възпроизведи", "го|я|това|тази|този|тая|това нещо|тази песен|тая песен|песента|това видео|видеото", "моля|сега|де"),
    ("el", "ναι|οκ|εντάξει|άντε|έλα|παρακαλώ", "βάλε|παίξε|βάλτο|παίξτο|ξεκίνα", "το|αυτό|τη|αυτή|αυτό το τραγούδι|το τραγούδι|αυτό το βίντεο|το βίντεο|αυτό το πράγμα|", "παρακαλώ|τώρα"),
    ("ar", "نعم|ايوه|أيوه|اي|أوكي|اوكي|طيب|يلا|تمام|من فضلك", "شغل|شغلي|شغللي|حط|شغلها|شغله", "ها|ه|هذا|هذه|هذي|هاي|ده|دي|هذه الأغنية|هذا الفيديو|الأغنية دي|الفيديو ده|", "من فضلك|الآن|دلوقتي|هلأ"),
    ("he", "כן|אוקיי|אוקי|טוב|יאללה|סבבה|בבקשה", "תנגן|נגן|תפעיל|שים|תשים|הפעל", "את זה|אותו|אותה|את השיר הזה|את השיר|את הסרטון|את הסרטון הזה|זה", "בבקשה|עכשיו"),
    ("hi", "हाँ|हां|ठीक है|ओके|अच्छा|चलो|प्लीज", "", "इसे चलाओ|उसे चलाओ|ये चलाओ|यह चलाओ|वो चलाओ|वह चलाओ|इसे बजाओ|उसे बजाओ|ये बजाओ|वो बजाओ|वही चलाओ|यही चलाओ|वो गाना चलाओ|ये गाना चलाओ|वो गाना बजाओ|ये गाना बजाओ|वो वीडियो चलाओ|ये वीडियो चलाओ|चला दो|बजा दो|इसे चला दो|वो चला दो", "प्लीज|अभी|यार"),
    ("id", "ya|iya|ok|oke|baik|ayo|tolong", "putar|putarkan|mainkan|setel|play|puter", "itu|ini|yang itu|yang ini|lagu itu|lagu ini|video itu|video ini|lagunya|videonya|", "dong|ya|sekarang|tolong"),
    ("vi", "ừ|vâng|ok|được|rồi|đi", "phát|mở|bật|chơi", "đi|nó|cái đó|cái này|cái kia|bài đó|bài này|bài hát đó|bài hát này|video đó|video này", "đi|nhé|luôn|giùm|cho tôi"),
    ("th", "ใช่|โอเค|ได้|เออ|เอา", "เล่น|เปิด", "เลย|อันนั้น|อันนี้|เพลงนั้น|เพลงนี้|คลิปนั้น|คลิปนี้|วิดีโอนั้น|วิดีโอนี้|มัน", "เลย|หน่อย|ที|ครับ|ค่ะ|สิ"),
    ("ja", "はい|うん|ええ|じゃあ|よし|オーケー|ok|いいね", "", "それ再生して|それを再生して|これ再生して|これを再生して|それかけて|それをかけて|これかけて|これをかけて|それ流して|それを流して|これ流して|これを流して|その曲かけて|その曲をかけて|その曲再生して|その曲を再生して|この曲をかけて|その動画再生して|その動画を再生して|この動画を再生して|それ再生|再生して", "よ|ください|お願い"),
    ("ko", "응|어|네|예|그래|좋아|오케이|ok", "", "그거 틀어줘|그거 틀어|이거 틀어줘|이거 틀어|저거 틀어줘|그거 재생해줘|그거 재생해|이거 재생해줘|이거 재생해|그 노래 틀어줘|이 노래 틀어줘|그 노래 재생해줘|그 영상 틀어줘|이 영상 틀어줘|그걸 틀어줘|그걸로 틀어줘|틀어줘|재생해줘", "요|좀|지금"),
    ("zh", "对|對|好|好的|行|可以|嗯|那就|就|请|請|帮我|幫我", "播放|播|放|打开|打開|来|來", "这个|那个|這個|那個|它|这首|那首|這首|那首歌|这首歌|這首歌|这个视频|那个视频|這個影片|那個影片|这个玩意", "吧|一下|谢谢|謝謝|啊"))}
