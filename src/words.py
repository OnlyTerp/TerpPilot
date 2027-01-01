"""What counts as a spoken yes, no or stop. Decided here, never by a model."""
import datetime
import difflib
import functools
import re
import unicodedata
import tongue

# What a browser writes behind the name of the page in its title. Chrome's kind takes a hyphen, Firefox a long dash; Edge puts the profile between them, and how many more tabs there are
BROWSER = re.compile(r"(?:(?: and \d+ more pages?)?(?: - (?:Personal|Work|Profile \d+))?(?= - Microsoft\W+Edge\b)| [-\u2013\u2014] (?:(?:Google Chrome|Microsoft\W+Edge|Brave)(?: (?:for Testing|Beta|Dev|Canary|Nightly))?|Vivaldi|Opera|Chromium|"
                     r"(?:(?:Mozilla Firefox|Firefox Developer Edition|Firefox Nightly|Zen Browser|LibreWolf|Waterfox|Floorp)(?: [^-\u2013\u2014]*)?|Nightly(?: Private Browsing)?))$)")           # "Private Browsing" is named in his language


def site(title):
    """The name of the page, without the browser's own behind it."""
    return BROWSER.sub("", str(title or ""))

FILLER = {"uh", "um", "er", "please", "terp", "terppilot", "terp", "terppilot", "hey", "oh", "well", "man", "bro", "thanks", "thank", "you", "just", "so", "and"}
YES = {"yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely", "confirm", "confirmed", "approved", "do it", "go ahead",
       "go for it", "send it", "delete it", "yes do it", "of course", "affirmative", "ok do it", "okay do it", "ok yes", "okay yes"}
AFTER_YES = {"yes", "yeah", "yep", "do", "it", "go", "ahead", "for", "that", "that's", "thats", "fine", "right", "correct", "i'm",
             "im", "sure", "delete", "send", "remove", "them", "this", "one", "now", "ok", "okay"}
AGAINST = {"no", "nope", "nah", "not", "don't", "dont", "stop", "cancel", "never", "wait", "hold", "actually", "but", "leave", "skip",
           "forget", "abort", "undo", "instead", "naw", "nevermind"}
# Some of what is heard is also an ordinary word: "cloud", "codecs", "this cord". Those are mended only where nothing but an app fits: opened, asked for something, greeted, or in a row with another one.
_AI = r"(?:claude|cloud code|codex|codecs|chat[ -]?gpt|grok(?:bot)?|grock|gemini|antigravity|copilot|omp)"
_OPEN = r"((?:^\W*|[.!?,;:]\s*|\b(?:you|please|and|then|just|now|terp|terppilot|hey|ok|okay|um|uh|so|no|wait|actually|well) )(?:open(?: up)?|launch|close|quit|pull up|bring up|go to|take me to) )"
_ASK = r"(\b(?:ask|tell|message|brief|ping|prompt) )"
_SHUT = r"(?=\s*[.!?,;](?!\w)|\s+(?:for me|please|again|now|and (?:then )?(?:tell|ask|type|start|search|find|look|go|open|click|play|make|write|check|show|see|say|create|paste|mute|send|read|text|message|call|turn)\b))"        # the name ends here. "Open cloud" may still become "open cloud storage"
_OVER = rf"(?:{_SHUT}|(?=\s*$))"
_FOR = rf"(?=\s*[.!?](?!\w)|\s*$|\s+(?:to(?! be\b)|that|about|if|whether|what|why|how|when|where|which|who|for)\b|(?:,| and| or) {_AI}\b)"
_HEY = r"(?=\s*[,.!?]|\s*$|\s+(?:can|could|would|will|what|how|why|are|is|do|did|please|check|open|write|make|look|help)\b)"
_DID = r"(?= (?:say|said|think|want|know|answer|answered|finish|finished|done|stuck|asking|waiting)\b)"
_CLOUD = r"(?:cloud|clod|clawed|clawd)"
_T3_HEARD = r"\b(?:tea|tee|t)[ -]?(?:3|three|tree)[ -]?(?:code|coat|chord)\b"
_PILOT_HEARD = r"\b(?:terp|turp|turb|terb|tirp|tirb|tarp|terra|tera|tara|terror|derp|twerp|chirp)[ -]?pilot\b|\b(?:ter|tur|tir) ?pilot\b"


def _app(wrong, right):
    """An ordinary word that is an app when it is opened, asked or greeted."""
    return [(_OPEN + wrong + _SHUT, r"\1" + right), (_ASK + wrong + _FOR, r"\1" + right), (r"(\bhey,? )" + wrong + _HEY, r"\1" + right), (r"(\b(?:did|does|has|is|let) )" + wrong + _DID, r"\1" + right)]


# Names that every listener gets wrong in the same few ways. Mended before anything else looks at the words, also in what is dictated: so only what nobody says in earnest.
NAMES = [(re.compile(p, re.I), n) for p, n in (
    (r"\b(?!scale draw (?:the|a|an|my|our|this|that|it)\b)(?:(?:ex|x)[ -]?)?(?:c|k|sc|sk|g)(?:ali?|all(?=[ie]))(?:e|i)?[ -]?draw\b|\b(?:a )?scal[ae] ?draw\b(?! (?:the|a|an|my|our|this|that|it)\b)|\bexcal(?:i|a|e)?[ -]?(?:draw|dra|drawl)\b|\bex(?:tra)? cali ?draw\b", "Excalidraw"),
    (r"\bgr(?:o|ou|aw)(?:k|ck|g|c)[ -]?bott?\b", "Grokbot"), (r"(\b(?:ask|tell|message|open|launch|close|hey) )gr(?:o|ou|aw)(?:k|ck)[ -]?(?:but|bought)\b(?=\s*[.!?](?!\w)|\s+(?:to(?! be\b)|that|about|please)\b)", r"\1Grokbot"),       # "I like Grok but it's slow"
    (r"\bgrock\b", "Grok"), *_app("grog", "Grok"),
    (r"\bco[ -]?dex\b|\bco(?:decks|dacks| decks)\b|\bkode(?:x|cs)\b", "Codex"), (_OPEN + r"(?:codecs|code ?x)\b" + _OVER, r"\1Codex"), *_app(r"(?:codecs|code x)\b", "Codex"), (r"(\b(?:in|into|with|from|switch to|back to) )code x\b" + _OVER, r"\1Codex"),
    (r"(?<!which )(?<!what )(?<!with )(?<!of )(?<!about )(?<!audio )(?<!video )\bcodecs(?= (?:is|says|said|has|was|wants|thinks|agent|session|chat|app|window|thread)\b)|(?<=\bdid )codecs(?= (?:do|find|change|write)\b)", "Codex"),
    (_T3_HEARD, "T3 Code"), *_app("anti[ -]gravity", "Antigravity"), (_OPEN + "anti[ -]gravity" + _OVER, r"\1Antigravity"), (r"\banti[ -]gravity(?= (?:session|chat|app|window|agent|says|said)\b)", "Antigravity"),
    (r"(\b(?:(?:claude|codex|omp)(?: one| agent| session)?|(?:the|my|that|new) (?:agent|session|pane|terminal)) (?:in|on|from) )turn(?=\s*[.!?,:]|\s*$|\s+(?:to|that|about|if|whether|what|why|how)\b)", r"\1Tern"),       # not "the agents in turn"
    (r"\b(?:chat|chad|chap|jack)[ -]?g[. ]?(?:p[. ]?t|b[. ]?t|t[. ]?p)\b\.?(?!\w)(?<!\.)|\bchat[ -]?g\.p\.t\b|\bchat[ -]?jpt\b", "ChatGPT"),
    (r"\b(?:clod|clawed|clawd|claud|klaud|cloude) code\b", "Claude Code"), (r"\b(?:cloud|clod|clawed) (opus|sonnet|haiku)\b", r"Claude \1"), (r"\b(?:claud|cloude|klaud)\b", "Claude"),
    (r"(\b(?:open(?: up)?|launch|start|close|quit|ask|tell|message|use|using|hey|let|have|run|restart|update|install|in|into|inside|(?:switch|go|over|back) to) |^\W*)cloud code\b(?! (?:reviews?|bases?|quality|that (?:runs|we|i)|we|i|for (?:aws|azure|gcp)|examples?|samples?|formation)\b)", r"\1Claude Code"),
    (r"\bcloud code(?= (?:session|window|terminal|chat|agent)\b)", "Claude Code"), (r"(\b(?:open(?: up)?|go to|on|visit) )cloud(?:\.| dot )ai\b", r"\1claude.ai"),
    *_app("cloud code", "Claude Code"), *_app(_CLOUD, "Claude"), (rf"(?<!the )\bcloud(?=(?:,? (?:and|or|versus|vs\.?)) {_AI}\b)", "Claude"), (rf"(\b{_AI},? (?:and|or) )codecs\b", r"\1Codex"), (rf"(\b{_AI},? (?:and|or|versus|vs\.?) )cloud\b{_OVER}", r"\1Claude"),
    (_PILOT_HEARD, "TerpPilot"),
    (r"\bhey,? (?:tarp|derp|derb|turf|twerp|chirp)\b(?! (?:wars?|is|was|needs?|looks|toe|covers?|guys?)\b)", "Hey Terp"), (r"\b(?!(?-i:TURP\b))(?:turp|turb|terb|tirp|tirb)\b", "Terp"),       # TURP is an operation
    (r"\bdis+ cord\b", "Discord"), (_OPEN + r"(?:this|disc) cord\b" + _OVER, r"\1Discord"), (_OPEN + "discard" + _SHUT, r"\1Discord"),
    (r"\b(?:spott?i ?fy|spotify|spott?ifi|spotti?fly|spotifly|sportify)\b", "Spotify"), (rf"(\b(?:open|launch|on) )(?<!the )spot (?:a fly|if i|of fly)\b{_OVER}", r"\1Spotify"),
    (r"\bfig(?: ma|mar|gma)\b", "Figma"), (r"\b(?:v s|v\.s\.?) ?code\b", "VS Code"), (rf"({_OPEN[1:-1]}|\b(?:in|into|with) )(?:vs\.|versus|vis|bs) code\b{_OVER}", r"\1VS Code"),
    (r"\b(?:obsidi?on|obsidien|obsideon|obsydian|absidian)\b", "Obsidian"), (r"\bredit\b", "Reddit"), (_OPEN.replace("|go to|take me to", "") + r"read it\b" + _OVER, r"\1Reddit"), (r"(\bsearch(?: on)? )read it(?= for\b)", r"\1Reddit"), (r"(\bsearch(?: up)?(?: for)? [^.!?,]{1,60} on )read it\b" + _OVER, r"\1Reddit"),
    (r"\bgit hub\b", "GitHub"), (r"\byou[ -]tube\b(?! (?:feed|fed)\b)", "YouTube"), (r"\bg(?:ee)?[ -]mail\b", "Gmail"), (r"\btik[ -]tok\b", "TikTok"), (rf"({_OPEN[1:-1]}|\bon )ti[ck]k? to[ck]k?\b{_OVER}", r"\1TikTok"),
    (r"\bnet ?(?:flix|flicks)\b", "Netflix"), (rf"({_OPEN[1:-1]}|\bon )linked in\b{_OVER}", r"\1LinkedIn"), (r"\binsta gram\b", "Instagram"), (rf"({_OPEN[1:-1]}|\b(?:on|via) )what'?s app\b{_OVER}", r"\1WhatsApp"),
    (rf"({_OPEN[1:-1]}|\bon )sound cloud\b{_OVER}", r"\1SoundCloud"), (r"\bstack over flow\b", "Stack Overflow"), (r"\bver(?:sel|cell)\b", "Vercel"), (r"\bcalshi\b|\bkal shi\b", "Kalshi"), (rf"({_OPEN[1:-1]}|\bon )poly market\b{_OVER}", r"\1Polymarket"),
    (r"\bdecks? screener\b", "Dexscreener"), (r"\bro blox\b", "Roblox"), (r"\bt ?l draw\b", "tldraw"), (r"\bphoto pea\b", "Photopea"),
    (r"(?<=play )(?:some )?(?:x+ ?x+ ?|x )(?:extension|tentacion|tentation)\b|\bx+ ?tentac?t?ion\b", "XXXTentacion"), (r"\bskydrive\b(?= (?:can|does|is|did|has))", "Skydive"), (r"(?<!\b\w )(?<!\bhis )(?<!\bher )(?<!\brepeat )(?<!\bhourly )\bo ?b ?s\b(?! \w \w\b| (?:at|are|were|every|stable|due|done|taken|normal|hourly|rounds?|charts?)\b)", "OBS"))]


# A mark that belongs to the word behind it: .NET, and the end of a file's name
DOTTED = r"\.(?:NET|Net|PDF|DOCX?|XLSX?|PPTX?|TXT|CSV|JSON|XML|HTML|CSS|EXE|ZIP|PNG|JPE?G|GIF|SVG|MP[34]|WAV|ENV)\b"


_T3_NAME = r"(?:t ?3|(?:t|tea|tee) three)(?![ .-]?chat\b)(?: ?code)?"
_HERMES_NAME = r"hermes(?: agent)?"


def _address(heard):
    """The same address before and after repairing the names of the wake word and host."""
    pilot = rf"(?:{_PILOT_HEARD})" if heard else r"terp ?pilot"
    t3 = rf"(?:{_T3_NAME}|{_T3_HEARD})" if heard else _T3_NAME
    hermes = _HERMES_NAME
    wake = rf"(?:(?:(?:hey|ok|okay),? )?{pilot},? )?"
    kindly = r"(?:(?:and|then|also|now|just|please|okay|ok|hey|so|(?:can|could|would|will) you),? )*"
    pause = r"(?:,? (?:uh|um|uhm|erm),?)?"
    to = rf"(?:{hermes}(?:{pause} in {t3})?|{t3})"
    start = rf"(?:start|open){pause} (?:an?{pause} )?(?:new{pause} )?(?P<new>{to}) (?:chat|thread|session)"
    via = rf"(?: (?:with|using) (?P<with>{hermes})| in (?P<via>{t3}))?"
    where = r"(?: in (?P<article>the )?(?P<project>[\w.-]+(?: [\w.-]+){0,4}) project)?"
    return re.compile(rf"{wake}{kindly}(?:(?:ask|tell){pause} (?P<to>{to})|{start}{via}{where}){pause} to (?P<msg>.+)", re.I)


_HEARD_ADDRESS, _NATIVE_ADDRESS = _address(True), _address(False)


def native_address(raw, *, heard=False):
    """The address, project and literal message of one direct request to Hermes or T3 Code."""
    if len(raw) > 4000:
        return None
    if heard:
        # A stray leading mark is common on the second phrase. Keep line
        # breaks out of this rule, as they belong to dictation.
        raw = raw.lstrip(" \t.,;:!?\u2014-").rstrip(" ")
        match = _HEARD_ADDRESS.fullmatch(raw)
        if not match and "at3" in raw.lower():
            # Whisper joins “a T3” in “Start a T3 Code thread”. Split it
            # only when the entire utterance is an address after the repair.
            fixed = re.sub(r"(?i)(\b(?:start|open) )a(?=t3[ -]?code (?:thread|chat|session)\b)", r"\1a ", raw, count=1)
            if fixed != raw:
                return _HEARD_ADDRESS.fullmatch(fixed)
        return match
    return _NATIVE_ADDRESS.fullmatch(raw.strip())


# Never repair product names (or punctuation) inside a directly addressed task.
AGENT_NAME = r"(?:hermes(?: agent)?|o[ .-]*m[ .-]*p|(?:t(?:ee|ea|e)?[ -]?(?:3|three)|tiki)[ -]?code)"
AGENT_GAP = r"[\s,.!?:;\u2026-]"
AGENT_HEAD = re.compile(rf"(?i)^{AGENT_GAP}*hey{AGENT_GAP}+(?:(?P<verb>use|ask|tell){AGENT_GAP}+)?(?P<app>{AGENT_NAME})(?![\w-])")


def names(text):
    # Both ears and the session repair names. On every pass, leave the project
    # and prompt untouched, including things like "Cloud Code" and t3-code/src.
    if AGENT_HEAD.match(text):
        return text
    if m := native_address(text, heard=True):
        cut = m.start("project" if m["project"] else "msg") - 1
        return _names(m.string[:cut]) + m.string[cut:]
    return _names(text)


def _names(text):
    for wrong, right in NAMES:
        text = wrong.sub(right, text)
    # Tidy a misplaced punctuation mark within a line. A second reading
    # must not fold a dictated line break into the preceding shortcut.
    return re.sub(rf"[^\S\r\n]++(?!{DOTTED})([.,!?])(?=[A-Z](?![A-Z])|[^\S\r\n]|\Z)[^\S\r\n]*+(?![\r\n])", r"\1 ", re.sub(rf"^(?:(?!{DOTTED})[\s.,;:!?\u2014-])+(?!\d)", "", text)).rstrip(" ")      # the voice service writes ". And then .So": the marks go where they belong. But " .NET" and " .PDF" are names


# What people say in front of a stop without thinking, and behind it. "Yeah, stop" is one, "yeah, cancel it" can be the answer to a question
SIGHS = (r"(?:ah|uh+|um+|uhm|er+|erm|ehm|ugh|oops|whoops|whoa|woah|yo|oi|well|right|alright|all right|man|bro|dude|mate|buddy|(?:my )?(?:god|gosh)|my goodness|my fucking god|omg|jesus(?: christ)?|christ|bloody hell|good grief|cool|thanks|thank you|got it|listen|look|meh|eh+h|welp|it's (?:fine|okay|ok|all right)|excuse me|(?:holy )?(?:shit|crap)|damn(?: it)?|dammit|goddamn(?: it)?|goddammit|fuck|fucking|"
         r"what the (?:hell|fuck|heck)|for (?:(?:god|fuck|christ|heaven|pete)'s|goodness'?) sake|seriously|bruh|ayo|argh|ugh+h|ew|hmm+|hm|eh|but|on second thoughts?|my (?:bad|mistake)|yeah no|hang on|hold up|wait a (?:second|sec|minute|moment)|(?:that's )?enough|(?:hey )?computer) ")
# Behind a stop these ask for nothing: "Stop, okay?", "Stop it, will you?" and "Stop, dammit!" went on to the brain as a new request
ANYWAY = (r"mate|buddy|okay|ok|alright|all right|(?:will|would|can|could) you|seriously|i'm serious|i mean it|that's enough|enough|(?:oh )?(?:my )?god|jesus(?: christ)?|dammit|damn(?: it)?|goddamn(?: it)?|goddammit|for (?:god|fuck|christ|heaven|pete)'s sake|no don't(?! stop)|"
          r"bruh|dear|love|darling|honey|sweetie|very much|i said|man|bro|dude|thanks|thank you|fuck|shit")
STOP = re.compile(rf"^(?:(?:(?:no|wait|okay|ok|hey|oh|terp ?pilot|terp|please|just|whoa|yo|now|well|actually|alright|man) )*hold on(?: (?:please|terp ?pilot|terp|thanks|thank you|now|it|that|stop))*|"
                  rf"(?:(?:no|nah|nope|wait|halt|okay|ok|hey|oh|terp ?pilot|terp|please|just|now|sorry|actually|hold on|you know what|i mean|so|like|claude|everybody|everyone) |{SIGHS})*(?:"
                  r"(?:cancel|abort|halt|abort (?:the )?mission|abort (?:it|that|everything)|emergency stop|cancel everything (?:you're|you are) doing|(?:(?:yeah|yep|yes) )?(?:never ?mind|forget it)|cancel (?:it|that|everything)|forget (?:about )?(?:it|that)|"
                  r"(?:(?:yeah|yep|yes|i said|i told you to|i (?:need|want) you to|you (?:need|have) to|you've got to|you gotta|you should|let's|(?:can|could) we|i(?:'d| would) like you to|emergency|(?:(?:can|could|would|will) you|you can)(?! (?:(?:please|just|now) )*stop (?:it|that|this)\b)) (?:(?:please|just|now|fucking) )*)?"
                  r"(?:stop)+(?: (?:it|that|doing whatever (?:you're|you are) doing|fucking doing (?:it|that|this)|everything|everybody|everyone|all of (?:you|them|it)|(?:right )?there|(?:for )?a (?:second|sec|minute|moment)|doing (?:it|that|this)|(?:what(?:ever)?|everything|all) (?:you're|you are) doing|thinking|processing|working(?: on (?:it|that|this))?))?)"
                  rf"(?: (?:please|terp ?pilot|terp|thanks|thank you|now|(?<!damn )it|that|stop|cancel|right now|right away|immediately|this instant|at once|already|for now|here|no|wait|man|bro|dude|{ANYWAY}))*))(?:(?<! stop)(?<!^stop)(?<!cancel)(?<!abort) (?:and|then))?$")


# While a page is scrolling by itself, these end it as well.
ENOUGH = re.compile(rf"^(?:(?:ok|okay|yeah(?! no )|yep|hey|oh|no|wait|there|stop|terp ?pilot|terp|perfect|nice|cool|and|just|(?:can|could|will|would) you|you can|please) |{SIGHS})*(?:stop (?:the )?scroll(?:ing)?|stop (?:it )?there|(?:right )?(?:there|here)|that(?:'s| is) (?:good|enough|fine|it|perfect|far enough|good enough)|that'll do|(?:good|far) enough|(?:enough|no more) scrolling|"
                    r"enough|hold it|hold up|hang on|whoa|woah|freeze|stop|pause|pause it|pause (?:the )?scroll(?:ing)?|wait|good|quit scrolling|don't scroll(?: any ?more)?)(?: (?:please|now|there|right there|terp ?pilot|terp|for now|thanks|thank you))*$")


def is_enough(text):
    text = steady(text)
    return bool(ENOUGH.match(" ".join(clean(tongue.en(steadied(text)))))) or is_stop(text)


# "S-s-stop!", "sto- stop it", "c-cancel that": a first sound said more than once. Only in front of these words, so "T-shirt" and "e-mail" stay what they are, and not the end of "let's stop"
STUTTER = re.compile(r"(?i)(?<!['\u2019])\b(?:(s|st|sto|c|canc|n|nev|ab|h|ho)(?:[-\u2013\u2014.\u2026]+\s*|\s+))+(?=(stop|cancel|never ?mind|abort|hold on)\b)")


def steady(text):
    """The words without a stutter in front of a stop, and "stooop" as it is meant. "Stoop" is a word of its own."""
    text = re.sub(r"(?i)\bsto{3,}p+\b|\bstahp+\b", "stop", text)
    return STUTTER.sub(lambda m: "" if m[2].casefold().startswith(m[1].casefold()) else m[0], text) if len(text) < 500 else text


SMALL = {"a", "an", "the", "to", "is", "are", "am", "my", "me", "i", "i'm", "for", "like", "of", "in", "on", "at", "it", "its", "it's", "that", "this", "can", "could", "would", "will", "what's", "what", "do", "does", "be", "or", "from", "with", "up",
         "yeah", "no", "yes", "okay", "ok", "right", "here", "there", "now", "then", "about", "some", "s", "we", "we're", "going"}
DIGITS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
DIGITS |= {w: str(10 * n) for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


# A file may append a date after a space, comma or underscore. A dot
# joining the year to the number still belongs to the identifier.
_DATED = re.compile(r"(?<=\d)(?:\s+|,\s*|_)(\d{1,4})([-./ ])(\d{1,2})\2(\d{1,4})$")


def numbered(text):
    """The preceding word, the whole run of digits, attachment as in B13, and the original separators."""
    out, before, end = [], "", -1
    for m in re.finditer(r"([^\W\d_]+)|\d+(?:[\s.,:/_-]+\d+)*", str(text).casefold()):
        if m[1]:
            if not before or m[1] not in ("no", "number", "nr", "num"):    # Invoice No. 142 is still invoice 142
                before, end = m[1], m.end()
        else:
            out.append((before, re.findall(r"\d+", m[0]), end == m.start(), m[0]))
            before, end = "", -1
    return out


def _file_number(want, digits, raw, code):
    # "Order B13 2025" and "Invoice 42 2025" can end with a filing year.
    # Do not drop a dotted or hyphenated component or shorten a version.
    if code and want == digits[:1] and re.fullmatch(r"\d+(?:\s+|,\s*|_)(?:19|20)\d{2}", raw):
        return True
    if want != digits[:-3] or not (date := _DATED.search(raw)):
        return False
    first, sep, middle, last = date.groups()
    if len(first) == 4 and len(last) <= 2:
        if sep == " " and len(want) > 1 and len(raw.split()) == len(digits):
            return False  # punctuation is gone, so this could be a longer version
        dates = [(first, middle, last)]
    elif len(last) == 4 and len(first) <= 2 and sep != " ":
        dates = [(last, middle, first), (last, first, middle)]
    else:
        return False
    for year, month, day in dates:
        try:
            datetime.date(int(year), int(month), int(day))
            return True
        except ValueError:
            continue
    return False


def same_numbers(want, text, *, filename=False):
    """Do the numbers he said stand in it, whole and behind the same word? "Invoice 42" is "Invoice 42 of 2026", but neither "Invoice 142, issue 42" nor is version 2.2 version 2.3."""
    need = numbered(want)
    if not need:
        return True
    have = numbered(text)
    for word, run, joined, _ in need:
        near = [(r, raw) for w, r, _, raw in have if w == word] if word else []
        if near:
            # Punctuation may already be gone: "version 2 2" must not
            # select "Version 2.2.1". Other numbered words are separate runs.
            # A filing date can follow a document ID. It must never make
            # a timer, tab, control or session with a longer ID eligible.
            code = word in ("invoice", "order", "receipt") or joined and len(word) == 1
            if not any(run == r or filename and _file_number(run, r, raw, code) for r, raw in near):
                return False
        elif joined or word and len(have) != 1:
            return False                       # B13 is not C13. An unrelated issue number cannot stand in for the invoice.
        elif not any((run == r and not attached) or (len(run) == 1 and run[0] in r[int(attached):]) for _, r, attached, _ in have):
            # A misspelled word can still match, and "budget 2025" can be "Budget Q3 2025".
            return False
    return True


def label_numbers(want, text):
    """A numeric label must not be the tail of a longer version."""
    if not want[:1].isdigit():
        return same_numbers(want, text)
    runs = [run for _, run, _, _ in numbered(text)]
    return all(digits in runs for _, digits, _, _ in numbered(want))


def numbers(text):
    """The words, with "forty seven" as 47 and "1,000" as 1000."""
    out, open_, text = [], False, re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    for x in clean(text):
        n = DIGITS.get(x)
        if n and open_ and len(n) == 1 and n != "0":
            out[-1], open_ = str(int(out[-1]) + int(n)), False
        else:
            out.append(n or x)
            open_ = bool(n) and len(n) == 2 and n[1] == "0" and n != "10"
    return out


SCRAPS = set("open tab already there here now up please too it that this one window page site app somewhere".split())


def is_scrap(text):
    """One word left over from a sentence that was carried out before it had ended."""
    said = clean(text)
    return len(said) == 1 and said[0] in SCRAPS


THEN = re.compile(r"(?:\b(?:and|then)\b|,)(?>(?: (?:and|then|also|please|just|there|in it|(?:can|could|would|will) you|now|after that|afterwards|finally|go ahead and|i (?:want|need) you to|uh|um|uhm)\b,?){0,5}) (draw|sketch|paint|write|type|put|add|make|create|set|start|play|pause|search|find|look|go|open|close|click|press|scroll|read|tell|show|send|save|copy|paste|fill|turn|move|change|rename|delete|remove|pick|select|calculate|check|give|summarize|explain|(?:summarise|describe|print|download|email|translate|share|reply|refresh|reload|mute|unmute|unpause|resume|skip|follow|(?<!, )like|buy|submit|export|drag|switch|maximize|minimize|archive|star|bookmark|upload|attach|highlight)"
                  r"(?= (?:it|that|this|these|those|them|the|my|me|a|an|to|all|every|everyone)\b))\b", re.I)          # "open the invoice and print it": only opened is not done


def more_to_do(text):
    """What is left to do once the first thing is done: "draw me a mouse" of "open Paint and draw me a mouse". "No, just open the folder" is one thing."""
    text = re.sub(r"(?i)^\W*(?:(?:no|nah|nope|okay|ok|yes|yeah|wait|actually|hey|alright|cool|so|and|then|just|please|instead)\b\W*)+", "", text or "")
    m = THEN.search(text)
    return text[m.start(1):].strip(" .!?") if m and len(clean(text[:m.start()])) > 1 else ""


# "Can we go back?" and "mind closing that?" end like questions and want nothing told. "Mark it as read" has nothing to do with reading aloud. "Is it raining" is a question, also when the listener leaves the mark out
ASKED_KINDLY = re.compile(r"(?i)\W*(?:(?:hey|hi|terp ?pilot|terp|ok|okay|and|so|um|uh|er|oh|well|please|now|then|alright)\W+)*(?:(?:can|could|would|will) you|(?:can|could) we (?:open|close|go|get|have|play|turn|put|pause|mute|scroll|switch|move)\b|can i (?:have|get) |(?:(?:would|do) you )?mind \w+ing|(?:is there )?any chance you|do you think you c(?:an|ould))\b")
AS_READ = re.compile(r"(?i)\b(?:mark|set)\b(?:(?!\b(?:and|then|read)\b)[^.,;:!?]){1,60}\bread\b")
UNMARKED = re.compile(r"(?i)\W*(?:(?:hey|terp ?pilot|terp|ok|okay|and|so|um|uh|well)\W+)*(?:is|are|am i|was|were|does|did|has(?! an?\b)|have (?:i|we)|will (?:it|he|she|they|there|i|we)|any (?:new|more|unread))\b")


def wants_words(text):
    """Is part of the request something to be told, or only something to be done?"""
    text = AS_READ.sub("", text.replace("\u2019", "'"))
    return any("?" in x and not ASKED_KINDLY.match(x) or UNMARKED.match(x) for x in re.split(r"(?<=[.!?])\s+", text)) or bool(re.search(
        r"(?i)\b(?:tell(?:ing)? (?:me|us)|see (?:if|whether)|headlines|what|what'?s|which|who|who'?s|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count|say(?! (?:hi|hello|hey|yo|thanks|thank|sorry|good|happy)\b))\b", text)) or tongue.has("asks", text)      # "tell him hi" is something to do


# Words that sound or look alike, or are small, and mean something else: one listener has the one, the other listener the other.
RIVALS = [set(x.split()) for x in ("on off", "up down", "in out", "left right", "ascending descending", "tuesday thursday", "fourth fourteenth fortieth", "fifth fifteenth fiftieth", "sixth sixteenth sixtieth", "seventh seventeenth seventieth", "eighth eighteenth eightieth")]


def rivals(x, y):
    """"off" and "on", "mute" and "unmute", "could" and "couldn't"."""
    long, short = sorted((x, y), key=len, reverse=True)
    return x != y and {x, y} != {"to", "into"} and (any(x in s and y in s for s in RIVALS) or long in [p + short for p in ("un", "dis", "in", "re")] + [short + "n't"])


NOTS = re.compile(r"\b(?:(can|wo|do|does|did|is|are|was|were|could|would|should|has|have|had)n'?t|ca(?:n'?t|nnot))\b")


def nots(said):
    """The words, with "can't", "cant" and "cannot" as "can not"."""
    return NOTS.sub(lambda m: {None: "can", "wo": "will"}.get(m[1], m[1]) + " not", " ".join(said)).split()


def heard_better(first, second):
    """Two listeners wrote down the same request. Does the second one have something that matters and the first one does not?
    "40 sounds 12" and "47 times 12" are two different sums; "lofi" and "lo-fi" are the same music."""
    a, b = numbers(first), numbers(second)
    if nots(a) == nots(b):
        return False
    whole, gone = "".join(a), set(a) - set(b)
    turns = lambda x: x not in a and "".join(b) != whole and any(rivals(x, y) for y in gone)      # "un-read" and "unread", "in to" and "into" are only written apart
    fits = lambda x: bool(re.search(rf"(?<!\d){x}(?!\d)", whole)) if re.search(r"\d", x) else len(x) > 1 and x in whole      # "4th" is no piece of "14th"
    near = lambda x: x in a or not x.isdigit() and not turns(x) and (fits(x) or any(not re.search(r"\d", x + y) and (difflib.SequenceMatcher(None, x, y).ratio() >= .8 or x[:4] == y[:4] and len(y) > 3) for y in a))
    return any(not near(x) for x in b if x not in SMALL | FILLER | {"percent", "dollars", "times", "plus", "minus", "divided", "by"} or turns(x)) or [x for x in a if x.isdigit()] != [x for x in b if x.isdigit()] and any(x.isdigit() for x in b)


TURNS = {"no", "not", "don't", "dont", "never", "wait", "stop", "cancel", "instead", "except", "without", "unless", "cannot"}


def takes_back(a, b):
    """Is there a no in one of them and not in the other? "I can come" and "I can't come" are nearly the same words. "Can't" and "cannot" are the same no: taken for two, what was done already ran again."""
    diff = set(nots(a)) ^ set(nots(b))
    return bool(diff & TURNS) or any(w.endswith("n't") for w in diff) or tongue.has("no", " ".join(diff))

OPPOSED = [{"on", "off"}, {"up", "down"}, {"in", "out"}, {"left", "right"}, {"to", "from"}, {"ascending", "descending"}]


def turned(text):
    """Every no in it with the word it is about. As a set, "send it, do not close it" and "do not send it, do not close it" would have the same ones."""
    said = [x for x in nots(numbers(text)) if x not in FILLER]         # "can't" and "cannot" are the same no
    return [(x, y) for x, y in zip(said, said[1:] + [""]) if x in TURNS or x.endswith("n't") or tongue.has("no", x)]


def opposite(a, b):
    """Is a word of the one turned around in the other? "mute" and "unmute", "move" and "remove" are nearly the same letters, and "on" is too small a word to be missed."""
    if "".join(a) == "".join(b):            # "re-open" and "reopen", "in to" and "into" are only written apart
        return False
    a, b = set(a) - set(b), set(b) - set(a)
    undone = lambda x, y: {x, y} != {"to", "into"} and any(x.startswith(p) and (x[len(p):] == y or len(y) > 3 and x[len(p):][:4] == y[:4]) for p in ("un", "dis", "de", "re", "in"))
    return any({x, y} in OPPOSED or undone(x, y) or undone(y, x) for x in a for y in b)


def same_request(first, second):
    """May the first writing of a request stand for the second one? Never if the second says more, says something else, or takes anything back."""
    a, b = clean(first), clean(second)
    return "".join(a) == "".join(b) and not re.search(r"\d", first + second) or numbers(first) == numbers(second) or .7 * len(a) <= len(b) <= len(a) + 2 and turned(first) == turned(second) and not opposite(a, b) and not takes_back(a, b) and not heard_better(first, second)


def truer(best, other):
    """Two listeners wrote down the same short moment, and the first one is the better one and knew what was on the screen: "Click Kubek" and "Click back".
    Should its words stand for the other's? Never when that one heard a no or a stop, and never for a longer request."""
    a, b = clean(best), clean(other)
    return bool(a and b) and len(b) <= 7 and abs(len(a) - len(b)) <= 2 and a != b and not is_stop(other) and mode(other) not in ("hush", "hold") and not (set(b) - set(a)) & {"nope", "nah", "forget", "leave", "abort"} and not takes_back(a, b) and (
        a[0] == b[0] or difflib.SequenceMatcher(None, "".join(a), "".join(b)).ratio() >= .5)


# Words an order also begins with, that begin something else here: "close enough", "open source is the future", "Mark said he'd come", "delete was a bad idea".
# Not behind search, type and play: "search is it raining" and "play Love Is Blind" are orders.
_IS = r"(?:is|are|was|were|isn't|aren't|wasn't|weren't)"
NO_ORDER = (r"(?!close (?:enough|call|friends?|family|by|not|but|to (?:midnight|noon|tears|home|the (?:edge|truth)|(?:a |one )?(?:\w+ )?(?:hundred|thousand|million|half)))\b|open (?:source|ai|bar|bars|minded|relationships?|wounds?) (?!settings|app|folder|page|tab|website|playground)\w+|"
            r"post (?:malone|office|production) (?:is|are|was|closes|opens|took|has|makes|just)\b|message (?:received|in a bottle)\b|type (?:(?:one|two|1|2) diabetes|(?:a|b) personalit\w+|safety)\b|google (?:just|announced|fired|was down|is (?:evil|down|dying|getting|becoming))\b|"
            r"(?:search (?:engines?|results?)|play (?:time|dates?)|(?:push|publish) (?:or|comes)|cancel culture|block ?(?:chain|parties|party)) (?!settings|app|folder|page|tab|for|from|on|in)\w+|cut (?:me|him|her|them) some slack$|kill me\b|text messages " + _IS + r"|search and rescue|clean (?:code|energy) (?!folder)\w+|zip (?:ties|codes) \w+|split (?:up with|screen gaming)|highlight of|circle of life|exit polls|refresh rate|(?:next|previous) (?:song|track|one) is|"
            r"copy (?:cats|machines?) \w+|resume (?:writing|gaps)|reply guys|wake me up (?:before you go|inside$)|put it this way|"
            r"join the club$|make (?:a wish|it make sense|it rain)$|get (?:it|that) out of your\b|don't let (?:it|them|him|her|that) get (?:to|under)\b|run for your (?:life|lives)\b|run of the\b|throw (?:up|in the towel)\b|tell you\b|show me the money$|give me strength$|"
            r"add (?:insult|to that the)\b|(?:find|found) (?:it|that) (?:\w+ )?(?:hard|funny|weird|strange|odd|difficult|easy|annoying|interesting)\b|let me know how you(?:'re| are) (?:doing|feeling)\b|stop signs?\b|draw (?:your own |any )?conclusions?\b|"
            r"mark (?:said|says|called|told|came|went|wants|thinks|has|had|and i|zuckerberg|" + _IS + r")\b|(?!(?:search|google|type|play|find|look|write|dictate|insert|text|message|tell|ask|send|reply|translate|explain|show|read)\b)\w+ (?:" + _IS + r"|didn't|doesn't|hasn't|(?!(?:what|who|which|that|this|it|we|you|they|there|where|all|these|those)\b)\w+ (?:are|were|was)) \w)")
# In "when the build is done open the log" the second half is for TerpPilot, in "when I play guitar my neighbors complain" it is told about somebody.
BIDDEN = "".join(rf"(?<!\b{w} )" for w in ("i", "we", "they", "he", "she", "to", "who", "if you", "when you", "whenever you", "i'll", "he'll", "she'll", "we'll", "they'll", "don't", "didn't", "can't", "would", "will", "never", "always", "used to")) + r"(?!(?:let|told) (?:us|him|her|them) (?:in|go)\b)"
HABITS, MY_PLANS = r"(?! (?:is|was|counts?|we|he|she|they|i (?!want|need|would)\w+)\b)", r"(?! (?:i'm (?:going|gonna)|i'll|we're|we'll|he|she|they)\b)"         # "every night I read", "from now on I'm going to bed early"
# What a request is about when nothing in it says what to do: "I need my downloads folder", "can I see my calendar?"
THING = (r"(?:downloads?|documents?|pictures|photos?|desktop|calendar|calculator|inbox|e ?mails?|mail|messages|dms|notifications|settings|browser|tabs?|windows?|folders?|files?|pdfs?|spreadsheets?|slides|terminal|task manager|control panel|clipboard|screen ?shots?|"
         r"web ?(?:site|page)|page|volume|youtube|spotify|music|songs?|playlists?|videos?|podcasts?|episodes?|trailers?|albums?|jazz|lo ?fi)")
AFTER = r"(?: (?:open|up|back|closed|gone|down|louder|quieter|on|off|now|here|please|again|real quick|quickly|for me|too|thanks|thank you|terp ?pilot|terp|on (?:my|the) (?:other |second |first |left |right |main )?(?:screen|monitor)))*$"
ITS = rf"(?:(?:the|my|this|that|these|those|all|all my|some|another|a (?:new|blank)) )(?:\w+ ){{0,3}}?{THING}"

# Things only the hands can do. If the voice answers one of these itself, nothing has happened, whatever it says.
ORDER = re.compile(r"^(?:(?:hey|hi|ok|okay|alright|terp ?pilot|terp|please|and|then|also|now|so|yo|just|quickly|actually|um|uh|uhm|er|hmm|like|well|oh|yeah|yep|yes|no|nice|cool|perfect|great|gotcha|thanks|thank you|sorry|here|can you|could you|would you|will you|"
                   r"(?:can|could) we(?! go (?:back )?to (?:the )?(?:beach|gym|doctors?|dentist|pub|cinema|movies|toilet|bathroom|park|dinner|lunch|church)\b)|let us|why don't you|do you think you c(?:an|ould)|(?:i was (?:just )?wondering|i wonder) (?:if|whether) you c(?:an|ould)|(?:is there )?any chance (?:that )?you c(?:an|ould)|(?:how about|maybe|perhaps) you(?: could| can)?|if you don't mind|be a dear|possibly|maybe|perhaps|kindly|please do|"
                   r"i said|i (?:told|asked) you to|i meant|i guess|right|look|listen|quick|real quick|hey there|hello|good (?:morning|afternoon|evening)|awesome|sweet|excellent|lovely|sure|next|lastly|after that|while you're (?:at it|there)|"
                   r"i want you to|(?:i|i'm (?:gonna|going to)) need you to|i'd like you to|go ahead and|let's|for me|do me a favou?r|(?:two|three|a (?:couple|few)(?: of)?) things|first(?: of all| off| up)?|second|secondly|third|finally|"
                   r"(?:number )?(?:one|two|three)(?= (?:open|close|go|pause|play|press|turn|find|switch|scroll|tell|read|start|stop|can you)\b)|go(?: and)?(?= (?:open|close|pause|play|press|click|turn|mute|scroll|search|read|type|write|delete|send)\b)) )*" + NO_ORDER +
                   r"(?:press (?!release|conference|coverage|is|was)|tap (?!water|dance)|hit (?:the|that|on) (?!gym|road|sack|hay|wall|jackpot)|exit|open(?: up)? \w+|close|launch|play (?!devil|along|it cool|outside)|pause|resume|skip|next (?:song|track|one)|mute|unmute|volume|minimize|maximize|"
                   r"turn (?:it|that|this|the|my|up|down|on|off)|set (?:a|an|the|my|it|volume)|(?:start|cancel|stop) (?:a|an|the|my) (?:timer|alarm|reminder)|"
                   r"wake me|remind me|remember (?!when|the time|how|what)|don't forget|forget (?:that|about|what) \w+|note (?:that|down)|(?:make|take) a note|"
                   r"write (?:that|this|it) down|search|google|look up|pull up|bring up|go (?:back )?to (?!sleep|bed|hell)|switch (?:to|back|over)|scroll|click|insert|"
                   r"clear (?:it|that|this|the)|continue scrolling|(?:keep|start) (?:\w+ )?scrolling|type|post|tweet|send|message|text|reply|delete|add|dictate|refresh|reload|erase|drag|full ?screen|(?:move|put) (?:it|this|that|the|my)|make (?:it|this) full|"
                   r"like (?:every|all)(?: \w+){0,3}? (?:posts?|videos?|comments?|photos?|pictures?|tweets?|replies|messages)\b(?! (?:he|she|they|i|we|is|are|was|were)\b)|unsubscribe|unfollow|"
                   r"(?:tick|untick|uncheck|archive|star|follow) (?:off|all|every|these|those|them)\b|check (?:off|all|every)\b|"
                   r"draw|sketch|circle|underline|highlight|cross (?:out|off)|point (?:at|to)|mark (?!my (?!(?:e ?mails?|messages|inbox|notifications|tasks?)\b))|label|solve|sign (?:this|that|it|here)|crop|resize|rotate|split|cut|"
                   r"trim|export|explain (?:this|that|what|how|it)|show (?:me|where)|teach me|walk me through|take me|jump to|skip (?!lunch|it if)|read (?:me|this|that|it|what|out|my)|"
                   r"translate|summari[sz]e|compare|find|look (?:for|at this)|grab|copy|paste|rename|zip|clean up|undo|put (?!simply|differently)|get rid|get (?:that|this|it) (?:\w+ ){0,3}(?:off|out|out of)|"
                   r"bring back|fill (?:this|that|it|out|in)|tell (?!me (?:about|a|more|something|how|why))\w+|ask (?!me|you|yourself)\w+|have (?!you|to|a|an|fun|been|we|i)\w+ (?:\w+ )?(?:do|fix|make|write|check|run|look|clean|test|build)|"
                   r"(?:(?:un)?install|update|upgrade) (?!(?:is|was|on|of|from|about|size|took|we|i|he|she|they)\b)\w+|spawn|spin up|run (?!that by|it by|out|into)|push|publish|start (?!over)|stop (?!it|that|being|lying)|end (?:the )?(?:stream|recording)|kill|make (?:it|this|that|me|a|all) (?!sense|sick|happy|laugh|think|feel)|"
                   r"clip (?:that|it|this)|record (?:this|that|my|the|it|me)|(?:write|save|upload|answer) (?:me|a|an|back|this|that|it|him|her|the|my|\w+ \w+ \w+ across)|keep (?:it|this|that) (?!real|up bro)|"
                   r"don't (?:let|show)|what's (?:wrong with|eating|taking)|watch (?:this|what|my|the|for)|let me know|every (?:\d+ |(?:morning|day|night|hour|minute|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b" + HABITS + r")|"
                   r"from now on" + MY_PLANS + r"|when(?:ever)? .+ " + BIDDEN + r"(?:tell|open|let|play|start|remind|stop) |(?:every|each|any|the next|next) ?time .+ (?:remind|tell|warn) me |next time i .+ the (?:fix|answer|solution|cause|reason|trick) (?:is|was) |(?:hide|(?:stick|pin) a|forget the|remove the) (?:my )?(?:sticky )?notes?\b|if .+ " + BIDDEN + r"(?:tell|open|let|play|start|remind) |(?:do|run) \w+(?: \w+)? (?:but|again)|"
                   r"bookmark|block|unfollow|follow (?!your|the money)\w+|repost|schedule|react|invite|hop in|join|cancel|unsubscribe|change (?:my|the|this|that|it)|fix (?:my (?!life)|this|that|it|the)|"
                   r"lock|clean|move|select|copy|throw|what(?:'d| did) (?:he|she|they|i miss)|what's (?:\w+ ){1,2}(?:working on|doing)|where(?:'d| did) (?:that|the|my)|give me (?!a (?:sec|second|minute|break))|"
                   r"go (?:find|do|through|get|check)|"
                   r"(?:attach|bold|compress|convert|disconnect|download|eject|empty|enter|extract|hide|merge|print|remove|share|submit|swap|unzip|use|choose|pick|archive|forward|connect|sort|filter|report) (?:the|this|that|these|those|it|my|all|them|both|every)|"
                   r"(?:sort|filter) by|try the|connect to|subscribe to|replace \w+(?: \w+){0,3} (?:with|by)|dim (?:the|my)|crank up|(?:restart|reboot|shut down|turn off) (?:the|my|this) \w+|unpause|previous (?:song|track|one|tab|page|video)|zoom (?:in|out)|(?:double|right) click|"
                   r"set (?:brightness|up (?:a|an|the|my))|book (?:me |us )?a|order (?:me|us)|buy (?:this|that|it) ?(?:one)?$|create (?:a|an|the|this|another|me) (?!life)\w+|make (?:the|my) (?!most|best|bed|day)\w+|check (?:if|whether|for|(?:my|the) (?!oil|tires|tyres)\w+)|"
                   r"take (?:a (?:screen ?shot|screen shot)|(?:that|this|it) (?:out|off|down|away)$)|call (?:my )?(?:mom|mum|dad|wife|husband)|call \w+ (?:on (?:whats ?app|discord|teams|zoom|skype|facetime)|back)|get (?!it |that |a |up )(?:\w+ ){1,3}?(?:up|open|going|running)$|bring (?:me (?:back )?to|(?:the|my) \w+ (?:to|up|back))|"
                   r"head (?:over|back) to|go into (?:the|my) \w+|go into settings|go on (?:youtube|google|reddit|twitter|facebook|instagram|amazon|netflix|spotify|twitch|tik ?tok|discord)|go (?:up|down|left|right)(?: a (?:bit|little|little bit))?$|go home$|"
                   r"log (?:me (?:in|out|into)|in to|into|out of)|sign (?:me (?:in|out)|in to|into|out)|(?:log|sign) (?:in|out)$|pop open|fire up (?!the (?:grill|barbecue|bbq))|boot up|rewind (?!to)|fast forward (?!to)|jump (?:ahead|back|forward)|leave (?:a|him a|her a) (?:comment|review|reply)|"
                   r"turn (?:\w+ ){1,3}(?:on|off|up|down)$|"
                   # wishes, and what is asked for by its name alone
                   r"(?:(?:i|we) (?:really )?(?:need|want|wanna|gotta)(?: to)?|i'd (?:like|love)(?: to)?|i'm (?:gonna|going to) need|(?:can|could|may) (?:i|we)|let me|have|get me)(?: (?:see|have|get|get to|get into|get back to|open|close|watch|hear|listen to|(?:have|take) a look at))? (?:" + ITS + r"|(?:the|a) calculator|music|(?:my|the) \w+ (?:folder|page))" + AFTER + r"|"
                   r"see " + ITS + AFTER + r"|have a look at " + ITS + AFTER + r"|(?:i (?:want|need) to|i wanna|i'd (?:like|love) to|can (?:i|we)|let me) listen to (?!you|your|me|him|her|them|it|what|people|both|reason|my (?!music|playlist|songs?|podcast|mix)|the (?:rain|birds|sea|ocean|wind|waves|kids))\w+|"
                   r"(?:the|my) (?:\w+ ){0,3}?" + THING + r" please$|(?:downloads?|documents) folder please$|"
                   r"(?:i think )?you (?:can|could|should|may) (?:just |also |now )?(?:go ahead and )?(?:open|close|delete|send|play|pause|mute|unmute|save|remove|hide|minimize|maximize|skip) (?:it|that|this|those|these|them|(?:that|this) one|" + ITS + r")" + AFTER + r"|time to (?:open|launch|close) (?:the |my )?(?!up)\w+$|feel free to (?:close|open|delete|send|save|remove) (?:it|that|this|" + ITS + r")|"
                   r"(?:would you mind|do you mind|mind) (?:closing|opening|turning|muting|pausing|playing|scrolling|sending|saving|deleting|removing|moving|starting|stopping|searching|finding|reading|skipping|switching|changing|copying|minimi[sz]ing|checking) (?!up )\w+|how about opening (?!a |an |up )\w+|"
                   r"(?:(?:it |that )?(?:would|'d|it'd|that'd) be (?:\w+ )?(?:great|nice|cool|good|lovely|awesome|amazing|helpful|perfect)|i'd (?:really )?(?:love|like|appreciate|prefer)(?: it)?) if you (?:c(?:an|ould) |would |just )*(?:open|close|turn|play|pause|mute|scroll|send|save|delete|remove|move|start|show|skip|copy|put|read|find)(?:ed|d|s|ped|ied)? (?:it|that|this|these|those|them|the|my|some|me)|"
                   r"it'd be (?:great|nice|cool|good|lovely|awesome|helpful) if you \w+ed (?:it|that|this|the|my)|if you (?:could|would) (?:open|close|turn|play|pause|mute|scroll|send|save|delete|remove|move|show|skip) (?:it|that|this|the|my) .*\bbe (?:great|nice|cool|good|lovely|awesome|perfect)"
                   r")\b")


# Behind "stop and" the first word alone is enough, as it always was: a stop must not get harder because the rest of the sentence may be talk
AFTER_STOP = re.compile(ORDER.pattern.replace(NO_ORDER, "").replace(BIDDEN, "").replace(HABITS, "").replace(MY_PLANS, ""))
# "Remove that line. Stop!" stays a stop: in front of one only the plainest orders count, so without the lists of polite ways and of wishes
_P = ORDER.pattern
for _wide, _plain in (("favou?r|", "favor and|"), ("it|out|in)|tell", "it|out)|tell"), ("|what|out|my)", "|what)"), (r"mark (?!my (?!(?:e ?mails?|messages|inbox|notifications|tasks?)\b))", "mark (?!my)")):
    assert _wide in _P
    _P = _P.replace(_wide, _plain)
PLAINEST = re.compile(_P[:_P.index("(?:can|could) we(?!")] + _P[_P.index("i want you to|"):_P.index("|(?:attach|bold|")] + r")\b")

# "Priya actually wants five of those", "the lamps should be four": said like news, meant as a change. Only with a number in it, because without one it may be just talk.
COUNT = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|fifty|a dozen|half a dozen|another|an extra)"
CHANGE = re.compile(r"\b(?!(?:i|you|we|who|they|everyone|everybody|nobody|somebody|someone|people|one)\b)[\w']+ (?:(?:actually|really|now|just|also|only) )*(?:wants?|needs?|asked for|would like) (?:only |just )?" + COUNT + r"\b(?! (?:to|hours?|minutes?|days?|weeks?|months?|years?|sec)\b)"
                    r"|\b(?:should|is supposed to|are supposed to|was supposed to) (?:(?:actually|really|only|just) )*(?:be|say) (?:only |just )?" + COUNT + r"\b(?! (?:to|of (?:us|them|you)|hours?|minutes?|days?|weeks?|months?|years?)\b)")


def has_change(text):
    return any(CHANGE.search(" ".join(clean(part))) for part in re.split(r"[.!?;\u2014]+\s*", text))


def caught_up(said, got):
    """This PC's ears have the whole request, the other listener is still writing. Its words without the end of the request before this one,
    and whether they go as far as the request does. "three no wait make that" is not another way to hear "no wait make that 4"."""
    same = lambda text: [DIGITS.get(w, w) for w in text]        # one of them writes "5" and the other one "five"
    all_, said = got, same(said)
    got = same(got)
    skip = next((k for k in range(1, 4) if len(said) > 1 and got[k:k + 2] == said[:2] and got[:2] != said[:2]), 0)
    all_, got = all_[skip:], got[skip:]
    short, end = len(got) < len(said), got[-1:]
    if all_ and all_[-1] in DIGITS and len(end[0]) == 2 and end[0] not in said and any(len(w) == 2 and w.isdigit() and w[0] == end[0][0] > "1" for w in said):
        return all_, False                      # "make it forty" is how "make it 42" begins
    if short and end and (end[0] == said[len(got) - 1] or said[-1].isdigit() and not end[0].isdigit()) and end[0] != said[-1]:
        return all_, False                      # "what is 47 times" and the 12 is still to come
    behind = short and said[:len(got)] == got or len(got) > 1 and got[-2:] != said[-2:] and any(said[i:i + 2] == got[-2:] for i in range(len(said) - 2))
    return all_, not behind


GOODBYE = re.compile(r"^(?:(?:okay|ok|alright|all right|cool|great|perfect|thanks|thank|you|hey|terp ?pilot|terp|well|now|so|that's (?:it|all|everything)(?: for (?:now|today))?|we're done|i'm done|please|just|and|"
                     r"can|may|could|go ahead and|bye|goodbye|no|nope|nah|um|uh|oh|much|a lot|cheers|nothing else|for (?:all )?(?:your|the) help) )*"         # each word fits in one place only. With "thank you" beside "thank" and "you", 25 of them in a row take minutes
                     r"(?:turn (?:yourself|your self) off|turn off yourself|shut (?:yourself|your self) (?:off|down)|hang up|end (?:the|this) call|stop listening|go to sleep|sign off|"
                     r"(?:good ?bye|bye ?bye|bye|night(?= terp)|talk later|see you later|see you|see ya|talk to you later|good ?night)(?: (?:terp ?pilot|terp))?)(?: (?:now|for now|then|please|terp ?pilot|terp|thanks|thank you|bro|man))*$")


BEFORE = r"okay|ok|alright|all right|hey|yo|bro|dude|man|actually|now|and|so|please|well|terp ?pilot|terp|hang on|can you|could you|just|i need you to|i want you to|for now|oh|wait"
START = rf"^(?:(?:{BEFORE}) )*"
EASED = BEFORE + r"|um+|uh+|uhm|er|erm|would you|will you|sorry(?: (?:about|for) (?:that|this|the (?:wait|delay)))?"      # not in front of BACK: "sorry, go ahead" is for somebody else
BEGINS = rf"^(?:(?:{EASED}) )*"
# "If you can" is only politeness when the sentence ends there or something new begins: "if you can, thanks", but not "if you can hear me typing".
POLITE = (r"(?<= if) (?:you (?:can|could|please|would|like|don't mind|wouldn't mind)|possible)"
          r"(?=$| (?:please|thanks|thank|cheers|okay|ok|bro|man|dude|terp|terp ?pilot|now|for|until|till|while|because|so|when|whenever|once|after|before|as|unless|today|tonight|i|i'm|i've|we|we're|my|the|this|it's|there's|somebody's|someone's)\b)")
# What may stand between "be quiet" and the word that puts it off
MEANWHILE = rf" please| now| today| tonight| this evening| for me| for (?:[\w']+ ){{0,5}}?(?:hours?|minutes?|mins?|seconds?|secs?|while|bit|moment|now)| if{POLITE}"
# He wants it to work on without talking.
HUSH = re.compile(BEGINS + r"(?:(?:(?:would|will) you (?:please |just )*)?(?:(?:be|stay|keep) (?:quiet|silent)|shut (?:up|the (?:fuck|hell) up))|(?:stop|quit|no more) talking|(?:quiet(?: down)?|zip it|you talk too much|(?:stop|no) speaking|don't speak|no talking|(?:turn on|enable|activate|go (?:in)?to|switch to|enter|start) (?:the )?(?:quiet|silent) mode)(?=(?: (?:please|now|terp ?pilot|terp|man|bro|dude|thanks|thank you))*$)|hush(?! (?:pupp|little baby|money))|(?:the )?(?:quiet|silent) mode|don't (?:talk|say anything)|mute yourself|talk less)\b"
                  rf"(?!(?:{MEANWHILE}){{0,6}} (?:about|when(?:ever)?|if|as soon as|as (?:[\w']+ ){{1,4}}(?:starts?|begins?)(?! (?:in|at|soon|shortly|now|right|any|tomorrow|tonight|today|early)\b)|once|after|before|at (?!me|us|all)|every|each|unless|tomorrow|later|in (?:[\w']+ ){{1,3}}?(?:hours?|minutes?|mins?|seconds?|secs?|moment|bit|while))\b(?!{POLITE}))")          # "when I'm in a game" is for later
LOUD = re.compile(BEGINS + r"(?:(?:you (?:can|may)|start) (?:talk|speak|talking|speaking)(?: again)?|(?:talk|speak) again|unmute yourself|talk to me(?: again)?|(?:the )?(?:quiet|silent) mode off|(?:turn|switch) (?:the )?(?:quiet|silent) mode off|"
                  r"(?:turn off|switch off|end|stop|leave|exit|quit|disable|get out of|no more) (?:the )?(?:quiet|silent) mode|(?:you can )?stop being (?:quiet|silent)|you don't (?:have|need) to be (?:quiet|silent)|you can unmute)\b")
# He turns to somebody else for a moment.
HOLD = re.compile(BEGINS + r"(?:(?:(?:hold on|hang on|give me|bear with me)(?: (?:a|one|for a|for one|just a))? |(?:just )?(?:a|one) )(?:sec|second|minute|min|moment)|give me (?:a couple(?: of)?|a few|two) (?:seconds|minutes|moments)|bear with me|hold on|hang on|(?:stop|pause) listening(?: for)? (?:a|one) (?:sec|second|minute|min|moment|bit)|"
                  r"(?:i'll|i will|i'm gonna|let me)? ?be right back|brb)(?: (?:please|bro|man|dude|terp ?pilot|terp))*(?: (?:(?:i|i'm|i've|let|somebody|somebody's|someone|someone's|my|the|there's|got|gotta|just|this|he|she|they|we)\b.*))?$")
BACK = re.compile(START + r"(?:i'?m back|(?:(?:you can )?start listening|you can listen) again|resume listening|(?:i am|we're|we are) back|back|keep going|go on|go ahead|continue|(?:where were we|you there)|i'm here)\b")
# Everything he says goes into the box under his cursor until he says he is done.
SPELLING = r"(?:(?:turn on|start|begin|enter|go into|go to|switch to|use) (?:the )?)?spell(?:ing)? mode(?: on)?(?: (?:please|now))?|(?:start|begin) spelling(?: (?:please|now))?"         # letter by letter: spelling.py
DICTATE = re.compile(START + rf"(?:{SPELLING})$|" + BEGINS + r"(?:(?:(?:type|write)(?: down)?|start typing|take down|transcribe) (?:(?:everything|every word)(?: that)?|all that|what|whatever) i say|(?:start|take|begin|turn on|switch on) (?:a |the )?dictat(?:e|ing|ion)(?! (?:mode )?(?:later|tomorrow|tonight|after|once|when|if|software|apps?)\b)|dictation(?: mode)?(?: on)?(?=$| (?:please|now|till|until|terp|terppilot)\b)|"
                     r"(?:write this exactly where the cursor is|write down this message exactly|put this text in the field|take this down|type this note as i say it)(?=$|[.!?,]| (?:please|now|right now|for me)\b)|let me dictate|i'm (?:gonna|going to) dictate|(?:i want|i need|i'd like) to dictate)\b")
DONE = re.compile(r"^(?:(?:okay|ok|alright|and|now|yeah|um|uh|so|well(?! done$)|please|you can|terp ?pilot|terp) )*(?:(?:that's (?:it|all) )?(?:i'm |i am |we're |all )?done(?: (?:dictating|typing|with that))?|(?:i'm|i am) finished(?: (?:dictating|typing))?|"
                  r"(?:stop|end|finish|quit|exit|leave|(?:turn|switch) off) (?:the )?(?:dictating|dictation(?: mode)?|typing|writing)|(?:(?:turn|switch) (?:the )?)?dictation(?: mode)? off|that's (?:it|all)|"
                  r"(?:(?<=okay )|(?<=ok )|(?<=alright )|(?<=terp )|(?<=pilot ))stop)(?: (?:now|please|thanks|thank you|terp ?pilot|terp))*$")
# "Hold on, somebody's at the door" sends it away, "hold on, this is the wrong file" does not: he goes on talking to it, and on hold it would hear none of that.
AWAY = re.compile(r"\b(?:door|doorbell|phone|bathroom|toilet|kettle|(?:some(?:body|one)|he|she|they|who)(?:'s| is| are|'re| wants| needs| just| at)|(?:is|are|\w+'s|\w+'re) (?:\w+ )?(?:calling|ringing|here|crying|barking|talking)|this is my|crash(?:ed|ing)|(?:i'm|we're) \w+ing|let me (?!re\w|say|show|try|explain|change|give|tell)|needs? (?:me|something|help)|i(?:'ve)? (?:have|got) (?:a|another) (?:call|meeting|visitor)|be right back|"
                  r"(?:i|i've|i'll|i'm)(?: (?:just|quickly|really|will))? (?:gotta|got to|have to|need to|must|gonna|going to)?(?: (?:just|quickly))? ?(?:take|get|grab|answer|go|run|pee|eat|talk|speak|step|check|see|think|ask|find|be))\b")
STAYS_ON = re.compile(r"\b(?:you|wrong|meant|said|missing|typo|instead|not|isn't|wasn't|doesn't|didn't|supposed|should)\b")
# "Stop talking so fast" is about how, "don't say anything to Marlo" about whom, "be quiet when I'm on a call" about later, and "shut up, no way!" about nothing.
HOW = re.compile(r"^(?:(?:please|now|just) )*(?:(?:to|with) (?!me$|me (?:please|now|right now|for|until|till|while|again|any ?more|bro|man|terp|terppilot)\b)|over |like |so \w+$|so (?:fast|much|loud|slow|long)|as |too |in (?!here$)\w+$|\w+ly\b|next time|during (?:calls|meetings))")
WOW = re.compile(r"^(?:no way|that's|that is|are you|really|seriously|you're|it's|what|he|she|they|and (?:dance|take my))\b")
A_THING = re.compile(r"^(?:is|isn't|was|does|doesn't|has|keeps?|means|works?|settings?|button|icon|on (?:my|the|your|his|her|an?) |of|for the (?!next|rest|moment|night|day)|money|by|pupp\w+)\b")


# What people say while somebody else talks, or once they have heard it. It asks for nothing.
NOD = re.compile(r"^(?:(?:m+(?:h+m+)*h*|(?:h+m+)+|uh+ ?huh+|ah|a(?:ha)+|oh|okay|ok|k|yeah|yep|yup|right|cool|nice|great|wow|gotcha|got it|i see|all ?right|alright|interesting|perfect|thanks|thank you|makes sense|fair enough)(?: |$))+$")
UM = re.compile(r"^(?:(?:u+h*m+|u+h+|e+h+m*|er+m*|(?:h+m+)+|m+(?:h+m+)*|ah|oh|well|so|like)(?: |$))+$")
OFFERS = re.compile(r"\?|\b(?:want me to|should i|shall i|i (?:can|could)(?!'t|not)|would you|let me know|if you (?:want|like|say)|tell me)\b", re.I)


def is_nod(text, during=False):
    """during: it is still talking, so "yes" is one as well."""
    return bool(NOD.match(" ".join("yeah" if during and w in ("yes", "sure", "true", "exactly") else w for w in clean(text))))


def is_um(text):
    """He is looking for the word."""
    return bool(UM.match(" ".join(clean(text))))


def offers(text):
    """Does the end of what the voice said want an answer? Then "okay" is one. "I can't find it" offers nothing."""
    return bool(OFFERS.search(" ".join(re.split(r"(?<=[.!?])\s+", text.translate(TICKS).strip())[-2:])))


def says_no(text):
    """"No", "no wait": while it talks that only means be quiet."""
    said = set(clean(text))
    return bool(said & AGAINST) and said <= AGAINST | FILLER or tongue.only_answer(text) and tongue.verdict(text) is False


def last(text):
    """The last sentence."""
    return ([p for p in re.split(r"(?<=[.!?\u2026])\s+", text) if clean(p)] or [""])[-1]


def quiets(text):
    """It is to be quiet, or to leave something: words that count even when little of them was heard."""
    return bool(is_stop(text) or says_no(text) or mode(text) in ("hush", "hold") or HUSH.match(" ".join(clean(tongue.en(text)))))


def same_words(heard, own):
    """Is that what the voice itself said at that moment? own: its words then. A yes may have come back garbled ("hold it" of "on it"). Anything else has to be the very words, so that a stop of his is not taken for one of its own."""
    few, own = clean(heard), clean(own)
    return bool(few and own) and (any(own[i:i + len(few)] == few for i in range(len(own))) or verdict(heard) is True and (sounds_own(few, own) or any(verdict(w) is True for w in own)))      # "yeah" of "say yes to send it"


def within(heard, saying):
    """Are these words, just so, a part of what the voice said?"""
    few, own = clean(heard), clean(saying)
    return bool(few) and any(own[i:i + len(few)] == few for i in range(len(own)))


def sounds_own(few, own):
    """Can these few words be a wrong hearing of what the voice said at that place? "stop" of "the top"."""
    n = len(few)
    return any(difflib.SequenceMatcher(None, "".join(few), "".join(own[i:i + k])).ratio() >= .5 for k in (n, n + 1) for i in range(max(1, len(own) - k + 1)))


def not_own(heard, saying, close=False, half=False):
    """What is left of the heard words without the voice's own, that came back through the microphone. They come back with mistakes in them
    ("Priya Nair" as "free and there"), so half of them in the right order is enough, and a word or two more is no person.
    close: some of it was as loud as he is, so a "no" at the very end is his, and so is "who is Priya Nair?" while it talks about her.
    half: it was read in the middle of a word."""
    same = lambda text: [DIGITS.get(w, w) for w in clean(text)]
    said, own = same(heard), same(saying)
    if close and (is_stop(heard) or says_no(heard) and {"no", "nope", "nah", "wait"} & set(clean(heard)) or mode(heard) == "hush"):
        return heard                            # "stop", as loud as he is, and nothing else: that is he, also while it says "I can stop the timer"
    runs = [m for m in difflib.SequenceMatcher(None, own, said, autojunk=False).get_matching_blocks() if m.size > 1 or m.size == len(said)]
    if 2 * sum(m.size for m in runs) < len(said) or not runs:
        return heard
    at, put = 0, max(0, runs[0].a - runs[0].b - 1)
    first = heard[:len(heard) - len(tail(heard, len(said) - runs[0].b))].rstrip()
    for m in runs:                              # "Stop. The biggest order is from...": he was first, or in the middle, and it went on. "Stop the timer" is an order
        if is_stop(" ".join(said[at:m.b])) and (m.a - put < 4 if at else first[-1:] in tuple(".,;!?\u2026") or not has_order(heard)) and not sounds_own(said[at:m.b], own[put:m.a]):
            return " ".join(said[at:m.b])
        at, put = m.b + m.size, m.a + m.size
    if close and runs[0].b > 1 and (QUESTION.match(" ".join(clean(heard))) or has_order(heard)):
        return heard
    if close and verdict(heard) is not True and runs[0].b == 1 and said[1] in ("the", "that", "this", "these", "those") and has_order(heard) and not sounds_own(said[:1], own[max(0, runs[0].a - 2):runs[0].a]):
        return heard                            # "Delete the second one", while it says "the second one is still loading"
    rest = tail(heard, len(said) - runs[-1].b - runs[-1].size)
    next_ = clean(saying)[runs[-1].a + runs[-1].size:][:1]
    if half and next_ and len(clean(rest)) == 1 and clean(rest)[0][0] == next_[0][0]:
        return ""                               # "it is for no" is how "it is for nine" begins
    for end in (last(rest), tail(rest, 1) if close else ""):
        if quiets(end):
            return end                          # "opened a second or... No."
    if close and re.search(r"[.!?]\W*$", heard[:len(heard) - len(rest)]) and len(clean(rest)) > 1 and has_order(rest) and True not in (verdict(rest), verdict(heard)) and not sounds_own(clean(rest), own[put:put + len(clean(rest)) + 2]):
        return rest                             # "The first one is from. Delete them."
    return rest if quiets(rest) or len(clean(rest)) > 3 else ""


CALLS = re.compile(r"\b(?:talk|talking) (?:in|during) (?:my )?(?:calls|meetings)$")       # a wish about all of his video calls, for meetings.py. "Don't talk during this meeting" means now


# "Be quiet. After the meeting.": a piece that is no sentence of its own belongs to the one before it. A question or an order is one.
LEFTOVER = re.compile(r"(?:(?:after|before|at|in|on)(?: (?!(?:i|we|you|he|she|they|it|let's)\b|\w+'(?:ll|m|re|ve)\b)[\w']+){1,4}|(?:once|when(?:ever)?(?! (?:does|do|did|is|are|was|were|would|can|could|should|has|have)\b| will(?! (?!this|his|us)\w*s\b))|if|as soon as(?! (?:you can|possible)\b))(?: [\w']+){2,4}|(?:not now|later|tomorrow|tonight)(?: (?:morning|afternoon|evening|night|at [\w ]+))?)")

ASKED = re.compile(r"(?i)\b(?:what|which|who|whose|how|where|why|is|are|was|were|does|do|did|can|could|would|should|has|have)\b|\bwill (?!(?!this|his|us)\w*s\b)")       # Will calls is a name


def hushed(text):
    """The part of it that asks for quiet, or nothing. All of it, else what stands before a new sentence: "Be quiet. When I need you, I'll call you" is for now, and "be quiet when I'm in a game" is not."""
    def pieces(n):
        rest = re.match(r"[^.!?\u2026]*[.!?\u2026]?", said[n:].lstrip(".!?\u2026\"')\u201d "))[0]
        asks = rest.endswith("?") and ASKED.search(rest)            # "After the meeting, please?" is no question of its own
        return not asks and LEFTOVER.fullmatch(short := " ".join(clean(rest))) and not (short.startswith(("at ", "in ", "on ", "after ", "before ")) and has_order(rest))
    said = tongue.en(text)
    ends = [m.start() for m in re.finditer(r"[.!?\u2026]+[\"')\u201d]*\s+(?=[\"'(\u201c]*(\w))", said) if m[1].isupper()]
    return next((x for x in (said, *(said[:n] for n in reversed(ends) if not pieces(n))) if HUSH.match(" ".join(clean(x)))), "")


def mode(text):
    """The way of listening he asks for with these words: hush, loud, hold, back, dictate, or nothing."""
    return heard_mode(text)[0]


def heard_mode(text):
    """mode(), the words it goes by, without his "um" and what comes after the quiet, and the match in them."""
    said = re.sub(r"(?<=\w) (?:uh|um|uhm|erm)(?= \w)", "", " ".join(clean(tongue.en(steady(steadied(text))))))         # "hold on, uh, a second"
    if opening(text):                    # only the beginning is a command, even if what follows sounds like one too
        return "dictate", said, None
    if CALLS.search(said):
        return None, said, None
    name, m = next(((name, m) for name, rule in (("dictate", DICTATE), ("loud", LOUD), ("hush", HUSH), ("hold", HOLD), ("back", BACK)) if (m := rule.match(said))), (None, None))
    if not name and (first := hushed(text)):
        said = " ".join(clean(first))
        name, m = "hush", HUSH.match(said)
    if name == "dictate" and m[0].endswith("i say") and PUTS_OFF.match(said, m.end()) and not said.startswith(" until", m.end()):
        return None, said, None                 # "when I get home" delays the start; "until I say done" does not
    if name == "back" and ELSEWHERE.match(said[m.end():]) or name == "loud" and PUTS_OFF.match(said[m.end():]):
        return None, said, None
    if name == "hush" and (OTHERS.match(said[m.end():].strip()) or SOMEBODY.search(text)) or name == "hold" and (wants := MEANS.match(said)) and (wants["else"] or has_order(said[wants.end():])):
        return None, said, None
    return name, said, m


# "I'm back in town next week" is said to somebody else, and "you can talk again later" is not for now
ELSEWHERE = re.compile(r" (?:in|from|to|home|on (?!the (?:pc|computer))|at (?!(?:my|the) (?:desk|pc|computer|keyboard)\b))\b")
PUTS_OFF = re.compile(r" (?:to (?!(?:me|us)\b)|(?:later|when|once|after|if|as soon as|until|tomorrow|tonight|at \w|in (?:\w+ ){1,2}(?:seconds?|minutes?|hours?|bit|while))\b)")
# "Shut up Kyle", "be quiet guys I hear footsteps", "stop talking shit": that is for somebody else
OTHERS = re.compile(r"(?:guys|boys|girls|kids|everybody|everyone|you (?:guys|two|all)|shit|crap|trash|nonsense|back|(?:mom|mum|mommy|dad|daddy)\b(?!'s| is\b)|to (?!(?:me|us|yourself|save|let|keep)\b)\w+|with (?:him|her|them|your|that)|(?:to|with|over) (?:me|us) like|for my (?:headphones|earbuds|airpods|phone)|(?:he|she|they)(?:'s|'re| is| are| can| will)?|about)\b")
SOMEBODY = re.compile(r"^\W*(?:[Oo]h |[Hh]ey |[Jj]ust |[Pp]lease |(?:[Ww]ill|[Cc]an|[Ww]ould) you )?(?:[Ss]hut up|[Bb]e quiet|[Ss]top talking),? (?!(?:Terp|Please|Now|Man|Bro|Dude|For|And|Then|Thanks|Okay)\b)[A-Z][a-z]+\W*$")
# "Hold on just open Discord", "hold on, I want the other one": he goes on, and turns to nobody else
MEANS = re.compile(BEGINS + r"(?:(?:(?:hold on|hang on|give me)(?: (?:a|one|for a|for one|just a))? |(?:just )?(?:a|one) )(?:sec|second|minute|min|moment)|hold on|hang on) (?:just |please )*(?:(?:i (?:just )?(?:need|want) you to|i forgot|let's) |"
                   r"(?P<else>i (?:want|need|meant|mean) (?:the|that|this|to(?! (?:take|answer|let|grab|run|pee|feed|sign|help|(?:get|open) (?:this|that|the (?:door|phone))|go (?:pee|to the (?:bathroom|toilet|restroom|loo|door|kitchen))))\b)\b|i meant\b|i (?:also|still) (?:need|want)\b|let me rephrase\b|(?:this|that|it) (?:isn't|is not)\b|there's a (?:typo|mistake)\b|(?:the|this|that|my) (?:\w+ ){1,3}wrong$|the (?:other|wrong|second|first|third|last|next)\b|(?:that's|this is|it's) (?:the wrong|not|wrong)\b|i have a question\b|i (?:just )?want(?:ed)? to ask\b))?")


def besides(text):
    """What he wants done in the same breath as "be quiet" or "you can talk again": "be quiet and open YouTube". Nothing if that is no order."""
    said = tongue.en(text)
    if mode(text) not in ("hush", "loud"):
        return ""
    for m in re.finditer(r"[.!?,;:\u2026\u2014]+\s+|\s+(?:and|then)\s+", said, re.I):
        rest = re.sub(r"(?i)^(?:(?:and|then|so|just|please)\b[\s,]*)+", "", said[m.end():])
        if (HUSH.match(front := " ".join(clean(said[:m.start()]))) or LOUD.match(front)) and (has_order(rest) or is_stop(rest)) and mode(rest) is None:
            return rest                         # "shut up and stop" is a stop as well
    first = " ".join(clean(said))
    m = HUSH.match(first) or LOUD.match(first)
    rest = tail(said, len(first[m.end():].split())) if m else ""
    return rest if re.match(r"(?i)(?:just |please )*(?:open|close|play|pause|skip|mute|unmute|turn|clip)\b", rest) else ""


def turns_to(text):
    """mode(), once what stands behind it is weighed as well: may it really fall silent or stop hearing him? mode() is broader, because either way it has to be quiet for a moment."""
    ask, said, m = heard_mode(text)
    if ask not in ("hush", "hold"):
        return ask
    if ask == "hush":
        rule, left = m[0], said[m.end():].strip()
        return None if (A_THING if rule.endswith(("mode", "hush")) else WOW if rule.endswith(" up") else HOW).match(left) else ask
    left = re.sub(rf"^(?:(?:{EASED}|hold on|give me|bear with me|an?|for|one|two|few|couple|of|(?:sec|second|minute|min|moment)s?) )*", "", said + " ").strip()
    return ask if not left or left.startswith(("stop listening", "pause listening", "brb")) or AWAY.search(left) and not STAYS_ON.search(left) and not has_order(left) else None


SCRATCH = re.compile(r"^(?:(?:um|uh|hm+|no|wait|okay|oh|actually|sorry|please|terp ?pilot|terp) )*(?:scratch|strike|delete|erase|undo|remove|forget) (?:that|the last (?:one|bit|part|sentence|line)|that last (?:one|bit|part|sentence|line))(?: (?:please|thanks|terp ?pilot|terp))*$")

NAMED = re.compile(r"(?:(?:hey|hi|hello|okay|ok|yo|alright|um|uh) )?(?:terp ?pilot|terp)\b")
RETURNED = re.compile(rf"^(?:(?:{EASED}|yeah|yes|yep|right|cool|hi|hello|thanks for (?:waiting|holding)|thank you for (?:waiting|holding)) )*" + r"(?:i'?m|i am|we're|we are) back(?: (?:now|again|already))*\b")
# When he is back: that is a plan he tells somebody.
PLAN = re.compile(r"(?:(?:probably|maybe|hopefully|i think|like|around|about|and|but|only|not) )*(?:next|this (?:week|weekend|month|year|morning|afternoon|evening|coming|(?:mon|tues|wednes|thurs|fri|satur|sun)day|spring|summer|autumn|fall|winter)|on|in|at|by|until|till|after|before|tomorrow|tonight|today|later|soon|early|every|each|"
                  r"(?:mon|tues|wednes|thurs|fri|satur|sun)days?|january|february|march|april|may|june|july|august|september|october|november|december)\b")

def returns(text, short=lambda more: False):
    """Is he back from talking to somebody else? Until then nobody but this PC hears him, so words that he may say to that person do not count: "go ahead", "back when I was a kid", "I'm back at work on Monday".
    "I'm back" counts alone, at the end of a clause, and in front of an order or a question; "back" and "you can talk again" only alone; the name always."""
    said = " ".join(clean(tongue.en(text)))
    if NAMED.match(said):
        return True
    m = RETURNED.match(said)
    rule = m or re.match(START + r"(?:back|where were we|(?:(?:you can )?start listening|you can listen) again|resume listening)\b", said) or LOUD.match(said)
    if not rule or CALLS.search(said) or re.search(r"\b(?:you|start|to me|being)\b", said[:rule.end()]) and "again" not in said:
        return False
    left = said[rule.end():].strip()
    if re.fullmatch(r"(?:(?:now|again|please|bro|man|dude|then|thanks|thank you|sorry|okay|ok|terp ?pilot|terp)(?: |$))*", left):
        return True
    head = text[:len(text) - len(tail(text, len(left.split())))].rstrip()
    return bool(m) and (head.endswith((".", "!", "?")) and not head.endswith("..") or bool(since(text, short)) or head.endswith((",", ";", ":", "..", "\u2026", "\u2014", "-")) and not PLAN.match(left))


def since(text, short=lambda more: False):
    """What he wants in the same breath as "I'm back" or the name. Nothing, if that is no order and no question. short: tells a short command, like "go back"."""
    said = " ".join(clean(text))
    m = RETURNED.match(said) or BACK.match(said) or NAMED.match(said)
    more = tail(text, len(said[m.end():].split())) if m else ""
    more = re.sub(r"^[\W_]*(?:(?:and|so|now|then|okay|ok)\b[\W_]*)*", "", more, flags=re.I)
    return more if has_order(more) or QUESTION.match(" ".join(clean(more))) or more and short(more) else ""


SEPARATOR = re.compile(r"[,:;.!?…—–\n]+| +- +")
DICTATE_OPTIONS = re.compile(r"(?:till|until|now|here|into|in|on|from|for|as|when|and|so|to|with|starting)\b|(?:please|right now|right here|word for word|next|exactly|out loud)$")


def opening(text):
    """A complete request to dictate, followed by the first words. Read only the request as
    a command. Take even one word, a price or an emoji from the original, punctuation and all."""
    other = tongue.known(tongue.code) if tongue.code != "en" else None
    for mark in SEPARATOR.finditer(text, 0, 140):
        rest = text[mark.end():].lstrip()
        if not rest:
            break
        first = text[:mark.start()]
        if not DICTATE.fullmatch(" ".join(clean(first))):
            if not other or other.fixed.get(other.bare(tongue.plain(first))) != "type everything i say":
                continue
        if mark[0] == ",":
            more = " ".join(clean(rest))
            if DICTATE_OPTIONS.match(more) or PUTS_OFF.match(" " + more):
                return ""
            if other and not other.bare(tongue.plain(rest)):
                return ""
        return rest
    return ""


def behind(text):
    """What he already says in the same breath as "type what I say". "Until I say done" is not part of it."""
    if rest := opening(text):
        return rest
    said = " ".join(clean(text))
    m = DICTATE.match(said)
    if m and re.search(r"\bspell", m[0]):
        return "Spell mode."
    more = said[m.end():].strip() if m else ""
    if m and re.search(r"dictat\w+$", m[0]) and re.match(r"(?:an?|my|the|this|another|some) (?:\w+ ){0,2}?(?:e-?mails?|mail|messages?|letters?|texts?|notes?|reply|answer|post|essay|report|list|story|paragraph|comment)\b", more):
        return text.partition(":")[2].strip()       # "let me dictate an email to Priya: dear Priya": what it will be is no part of it
    if not more or DICTATE_OPTIONS.match(more):
        return ""
    # The listener often hears a single sentence without a pause. Give a greeting
    # its initial capital back, leaving spellings such as iPhone alone.
    rest = tail(text, len(more.split()))
    return rest[:1].upper() + rest[1:] if re.match(r"(?:hi|hello|hey|dear|good|thank|thanks|please|i)\b", rest) else rest



def is_goodbye(text):
    """He is done and wants the microphone closed. "Turn it off" is about something else."""
    return bool(GOODBYE.match(" ".join(clean(tongue.en(steadied(text))))))


TRAILS = re.compile(r"(?:\.\.+|\u2026)\W*$|\b(?:for|some|a|an|the|to|and|or|but|because|if|like|uh|um|uhm|with|of|my|your|our|their|saying|says|called|named|titled)\W*$|"
                    r"\b(?:an?|the|for|to|in|at|on|of|with|from) [a-z]{1,3}[-\u2013\u2014]\W*$|"
                    r"\b(?:what (?:time|day|date) (?:is|was) it|what(?:['\u2019]s| is| was) (?:the )?(?:time|date|weather|temperature|traffic)(?: like)?|how (?:hot|cold|late|early) is it) (?:in|at)\W*$|"
                    r"(?:^|[.,!?;]|\b(?:you|then|and|just|please|now|to|hey|okay|ok)\b)\s*search (?:up|on|in|through|(?:(?:on|in|through) )?(?:youtube|google|twitter|x|reddit|github|twitch|amazon))\W*$|"
                    r"\b(?:tell|remind|say|write|note|ask|text|message)\b.*\bthat\W*$|\b(?:they|we|whose|every|each|very)\W*$|^\W*(?:can|could|would|will) you (?:please )?(?:add|send|write|open|make|set|find|search|tell|put|change|move|create|show|draw)\W*$", re.I)
# "Tell Bob I'm", "check whether", "ask her if she", "open the file I". Not "World War I" and not "what does he"
HALFWAY = re.compile(r"\b(?:whether|unless|except|(?:i|you|we|they)['\u2019](?:m|ll|ve|re)|(?:he|she|it|there)['\u2019]ll|there['\u2019]s|(?:that|which|what|if|whether|because|where|when|until) (?:i|he|she|we|they)|me what you|(?:from|since) last|"
                    r"(?:the|that|this|my) (?!(?:\w+ )?(?:war|part|act|chapter|volume|type|phase|level|section|elizabeth)\b)\w+ i(?: was|['\u2019]ve)?)\W*$", re.I)


SOUNDS = dict([("for", "four"), ("to", "two"), ("too", "two"), ("won", "one"), ("ate", "eight")])
AMOUNT = re.compile(r"(?i)^(.*\b(?:make|change|set) (?:it|that|them|this|those)(?: to| at)?) (for|to|too|won|ate)\W*$")


def ended(text, before=""):
    """What he meant when he says no more after it: "make that for" is "make that four", if a number was what it was about."""
    m = AMOUNT.match(text)
    return f"{m[1]} {SOUNDS[m[2].casefold()]}" if m and any(x.isdigit() or x == "dozen" for x in numbers(m[1] + " " + before)) else text


# "The invoice in", "the email from". Not "turn it on" and not "what is this about?".
TOWARDS = re.compile(r"(?i)^(?!\W*(?:what|who|where|which|how|when)\b)(?!.*\b(?:(?:turn|switch|leave|keep|sign|log|zoom|hop|plug)(?: \w+){0,3}|(?:put|hold|move|carry|come|is|are|be|was|go|jump|join|type|paste|stand|stop|that's|it's)(?: \w+){0,2}) (?:in|on|by|at|about)\W*$).*\w \W*"
                     r"(?:in|on|at|from|by|about|into|between|under|next to)\W*$")
# "The tab I'm on", "the project we talked about", "what you're looking for", "what is it made of", "what does it look like", "fill it in", "click on About": all of it, though such a word ends it. In a message
# it proves nothing: "tell Ann I'm in" may go on with "Paris".
STRANDED = re.compile(r"(?i)^(?!.*\b(?:type|write|say|tell (?!me\b)|send|message|text|email|reply|answer|post|ask|note|remember|remind)\b)(?:"
                      r".*\b(?:(?:the|this|that|my|these|those) (?:\w+ ){1,3}|what )(?:i|you|we|he|she|they|it)(?:['\u2019](?:m|re|s|ve)| am| are| is| was| were| have)?(?: just| been| currently)* "
                      r"(?:(?:(?<=m )|(?<=re )|(?<=['\u2019]s )|(?<=is )|(?<=was ))(?:in|on|at)|(?:talk(?:ed|ing)|spoke|told (?:you|me|him|her|them)) about|work(?:ed|ing) (?:on|in|with)|look(?:ed|ing) (?:at|for)|listen(?:ed|ing) to|wait(?:ed|ing) for|live in)|"
                      r"\W*(?:what|who|where)(?:['\u2019]s| is| are| was| were) (?:this|that|it|these|those|he|she|they|you)(?: (?:made|look(?:ing)?|wait(?:ing)?|work(?:ing)?|talking|listening))? (?:for|of|with|from|to|about|on|at)|"
                      r"\W*what(?:['\u2019]s| is| was) (?:it|this|that|he|she|(?:the )?\w+) like|\W*(?:what|how) (?:does|do|did) (?:the )?\w+ (?:look|sound|feel|taste|smell) like|"
                      r".*\bfill (?:it|this|that|them|these|those) in|\W*(?:please )?(?:read|hang) on|.*\b(?:click|press|tap|hit|select|choose)(?: on)?(?: the)? about)\W*$")
# He asks himself, in the middle of a sentence.
ALOUD = re.compile(r"(?i)^(.*\w)\W+(?:what(?:'s| is| was) (?:(?:his|her|its|the|their) (?:name|word)|(?:it|he|she|that) called)(?: again)?|let me (?:think|see)|how do (?:you|i) (?:say|call) (?:it|that|this)|who was it|you know|i mean|hmm+|erm)\W*$")


# The same last words, and it is all of it: "tell me what it says", "what does my day look like", "how do you spell because?". Not "what to do if it says", and with dots behind it he is still thinking.
OPENS = r"(?:(?!(?:if|when|to|do|does|did|about|happens?|that|which|who|where|and|or|but|because|in|on|at|from|with|inside|a|an|as)\b)[\w']+ )"
ALL_SAID = re.compile(rf"(?i)(?:\bwhat(?:(?:'s| is| are| was| were)(?: that| those)?)? {OPENS}{{1,4}}(?:says|saying|called|named|titled)|\bwhat (?:(?:does|do|did|will|would|should) )?{OPENS}{{1,4}}(?:looks?|sounds?|feels?|tastes?|smells?) like|"
                   r"\bwhat(?:'s| is| was| are| were) (?:it|this|that|he|she|they) like|\bwhat (?:this|that|it|these|those)(?: \w+)? (?:is|are|was) for|\bwhat(?:'s| is| are| was) (?:this|that|it|these|those)(?: \w+)? for|"
                   r"\bhow (?:do|would|should) (?:you|i|we) (?:spell|pronounce) (?!(?:the|a|an|my|your|um|uh|uhm)\W?$)[\w']+)[.!?]?$")

# Only how a request begins: "can you", "I want you", "no, I", "how about". Whoever stops there is looking for the word, and has asked for nothing yet.
ONSET = re.compile(r"(?i)^\W*(?:(?:um+|uh+|okay|ok|so|and|then|well|hey|hi|please|now|also|but|actually|yeah|yes|no|or|terp ?pilot|terp)\W+)*(?:(?:can|could|would|will|should|do|did|are|have) you|(?:can|could|should) (?:we|i)|you (?:can|could|should)|"
                    r"i(?: would|['\u2019]d)?(?: (?:really |just )?(?:want|need|like|think|was))?(?: you)?|maybe(?: (?:you|we|i))?(?: (?:can|could|should))?|if (?:you|we|i)(?: (?:can|could|would))?|(?:how|what) about|what if|let['\u2019]?s|let me|(?:is|are) there)"
                    r"(?: (?:please|just|maybe|also|really|go ahead and))*\W*$")


_SHUT_PREFIX = r"(?i)\s*(?:(?:and|then|please|can you|could you|would you|i (?:want|need) you to)[, ]+)*shut it"
SHUT_PART = re.compile(_SHUT_PREFIX + r"[ .!,\u2026]*")
SHUT_IT = re.compile(_SHUT_PREFIX + r"[.,\u2026]?\s+down(?:,? please)?[.!?]?\s*")


def lead_only(text):
    """A pause before the request itself. It is too early even to start planning."""
    return tongue.code == "en" and bool(SHUT_PART.fullmatch(text) or re.fullmatch(
        r"(?i)\s*(?:(?:hey|okay|please)[, ]+)*(?:i (?:want|need) you(?: to)?|(?:can|could|would|will) you(?: please)?|how about)[ .?!,\u2026]*", text))


def continued(first, second):
    """Join two microphone phrases. A recognizer may have put a period at a breath."""
    if lead_only(first):
        if lead_only(second) or SHUT_IT.fullmatch(second):
            return second
        if SHUT_PART.fullmatch(first):
            return first.rstrip(" .!,\u2026") + " " + second
        if re.fullmatch(r"(?i)i (?:want|need) you[ .!,\u2026]*", first) and second.casefold().startswith("to ") and SHUT_IT.fullmatch(second[3:]):
            return second[3:]
        if re.match(r"(?i)^(?:open|launch|go to) \w", second):
            lead = first.rstrip(" .?!,\u2026")
            if lead.casefold() in ("i want you", "i need you"):
                return lead + " to " + second
            if lead.casefold() == "how about":
                return second
    return first + " " + second


FILLER_END = re.compile(r"\b(?:um+|uh+|erm+|uhm)(\W*)$", re.I)


def trailing_filler(text):
    """True for a hesitation, False for a literal or an interruption, None for other endings."""
    if tongue.code != "en" or not (sound := FILLER_END.search(text)):
        return None
    before = text[:sound.start()]
    if before and not (before[-1].isspace() or before[-1] in ",;:\u2013\u2014\u2026"):
        return False                           # a suffix such as notes.erm
    if tongue.QUOTATION.search(sound[1]) or re.search(r"(?i)\b(?:type|write|dictate|say|spell|pronounce|the word)\s+$", before):
        return False
    return not (is_stop(before) or says_no(before))


def trails(text, sure=False):
    """"Can you search for some...": the rest is still to come. sure: only what can hardly be anything else, for "That's what I. Stop!", where a stop must not be lost."""
    if tongue.finished(text):
        return False                            # "mach den Tab zu" ends there
    if re.match(r"(?i)\W*(?:what|who|where|which)\b.* (?:for|like|with|of|to|called|named)\?$", re.split(r"(?<=[.!?])\s+", text.strip())[-1]):
        return False                            # "what is this for?" is all of it
    if not sure and ONSET.match(text):
        return True
    if (STRANDED.match(text.strip()) or ALL_SAID.search(text.strip())) and not re.search(r"(?:\.\.|\u2026)\W*$", text):
        return False
    if not sure and (filler := trailing_filler(text)) is not None:
        return filler                          # before TRAILS or ALOUD can read inside a quotation
    aloud = ALOUD.match(text)                   # "open the, you know"
    return tongue.code not in tongue.FILES and any(TRAILS.search(t) or TOWARDS.search(t) or not sure and HALFWAY.search(t) for t in (text.strip(), aloud[1] if aloud and not sure else "")) or tongue.has("more", text)


def breaks_off(text):
    """It ends with a word that no sentence ends with, so he is certainly not done."""
    if not trails(text):
        return False
    return bool(trailing_filler(text) or re.search(r"(?i)\b(?:a|an|the|to|and|or|but|because|if|my|your|our|their|says|saying|called|named|titled|uh|um|uhm)\W*$", text)) and not AMOUNT.match(text)


DRAWING = re.compile(r"(?<!do you )(?<!did you )(?<!\bi )(?<!the )(?<!a )(?<!\bmy )(?<!that )(?<!this )(?<!comedy )(?<!don't )(?<!not )(?<!can't )(?<!i can )(?<!he can )(?<!\bhe )(?<!she )(?<!they )(?<!likes to )(?<!i like to )(?<!you like to )(?<!love to )(?<!used to )\b(?:draw|sketch)\b(?! (?:a |your own |any |some |the )?(?:conclusions?|attention|line$|curtains?|cash|money|blood|breath|short straw))|\b(?:make|create|do|show|build|(?:give|put)(?! (?:\w+ )?(?:the|that|this|his|her|their)\b))\b(?: \w+){0,6}(?<! my) (?:diagram|flow ?chart|mind ?map|drawing|sketch)\b", re.I)


_POST = r"(?:this|that|the) (?:open |selected |highlighted )?(?:tweet|(?:x |twitter )?post)"
_PICTURE = r"(?:a )?(?:simple |quick )?(?:diagram|drawing|picture|sketch|flow ?chart)"
_EXPLAINS = r"(?:explaining|to explain|that explains)"
POST_DRAWING = re.compile(rf"(?:(?:please|can you|could you|would you|will you) )*(?:(?:draw|sketch)(?: me)? something (?:simple |quick )?{_EXPLAINS} {_POST}(?: to me)?|"
                          rf"(?:draw|sketch|make|show|create)(?: me)? {_PICTURE} (?:{_EXPLAINS}|of|for|about) {_POST}|"
                          rf"explain {_POST}(?: to me)? (?:with|using|in) {_PICTURE})(?: for me| please)?")


def post_drawing(text):
    """Only the whole request. 'Draw a diagram and post it' has another step."""
    return len(text) <= 220 and not re.search(r"""["'“”‘’]""", text) and bool(POST_DRAWING.fullmatch(" ".join(clean(text))))


def wants_drawing(text):
    return bool(DRAWING.search(text.replace("\u2019", "'"))) or post_drawing(text)


# A self-contained question explicitly addressed to web search. An ordinary
# "look up ..." may refer to a note, a site, or something on the screen.
WEB_START = re.compile(r"(?i)^(?:(?:hey|hi|terp ?pilot|terp|ok|okay|um|uh|please|just|(?:can|could|would|will) you)[, ]+)*"
                       r"(?:use web (?:uh |um )?search|look up (?:uh |um )?on the web)\b")


def _another_order(before, join, tail):
    # Both parsers depend on words. Use only their language rules, never
    # ask the desktop, an add-on or a running session to try a command.
    import reflex
    import split
    said = reflex.END.sub("", reflex.START.sub("", tail))
    # In a how-to question a bare event after a temporal preposition
    # describes when it happens. "Next reboot" or "restart Chrome" still
    # carries a distinct command.
    if join in ("after", "before") and said in ("reboot", "restart", "shutdown", "startup"):
        return False
    if join == "next" and " " not in said:
        if before.split()[-1] in split.GLUED:    # "for the next restart", "to the next tab"
            return False
        if any(rule.fullmatch("next " + said) for rule, *_ in reflex.FIXED):
            return True
    if reflex.brightness(said) or reflex.loudness(said) or reflex.moves(said) or any(rule.fullmatch(said) for rule, *_ in reflex.FIXED):
        return True

    def level(amount):
        # Even an ambiguous or out-of-range setting belongs with the planner.
        # "Around one corner" counts corners. "Around one hundred" is a level.
        m = re.match(rf"(?:(?:just|another|roughly|approximately) )?{reflex.ABOUT}{reflex.FIGURE}(?: {reflex.FIGURE}){{0,3}}"
                     r"(?: (?:(?:more|a) )?(?:per ?cent(?:age)?(?: points?)?|points?|steps?|levels?|notch(?:es)?))?(?: |$)", amount)
        if not m:
            return False
        # Even "next" can mean "the next volume one chapter at a time".
        # A level needs a complete ending. Only a sequence can add a free
        # app name here; "while volume in VLC ..." describes a symptom.
        rest = amount[m.end():]
        if rest.endswith(" from") and " from now" in tail:  # END strips a final "now"
            rest += " now"
        if not rest or rest in ("more", "or so", "temporarily", "right away"):
            return True
        # Read a day, clock, duration and target before judging what follows. The
        # broad schedule cue alone stops at "eight" in "at eight thirty".
        import when
        qualified = False
        for _ in range(4):
            # For recognition only, "for two days" has the same units as "in two days".
            phrase = "in " + rest[4:] if rest.startswith("for ") else re.sub(r"^(?:by|until) ", "at ", rest)
            # "For at most ten minutes" and "for ten minutes at most"
            # describe the same duration. Keep any following symptom visible.
            duration = re.sub(r"^in (?:at (?:least|most)|no more than|just|roughly|approximately) ", "in ", phrase)
            span = when.SPAN.match(duration)
            if span:
                phrase = duration
            part = (span or when.TIME.match(phrase) or when.DAY.match(phrase) or when.EVERY.match(phrase)
                    or split.SCHEDULE.match(phrase) or reflex.ON_CLOCK.match(phrase)
                    or re.match(r"at (?:night|dawn|dusk|sunrise|sunset|bedtime)\b", phrase)
                    or re.match(r"in (?:[a-z0-9]+ ){1,3}(?:player|app)\b", phrase)
                    or split.AT_PLACE.match(phrase) or reflex.monitors.ON.match(phrase))
            if not part:
                break
            # A sequenced level with an explicit duration is an instruction,
            # even when the speaker goes on to qualify the interval. The
            # temporal joins below can instead describe a symptom.
            if span and join in ("next", "afterward", "afterwards", "finally", "lastly", "please", "now", "plus"):
                return True
            qualified = True
            rest = phrase[part.end():].strip()
            if span:
                rest = re.sub(r"^(?:or so|at (?:most|least)|max(?:imum)?|minimum|or (?:less|more)|straight|total|in total|longer|more)(?: |$)", "", rest)
            else:
                rest = re.sub(r"^[ap] ?m(?: |$)", "", rest)
            if not rest or rest in ("morning", "afternoon", "evening", "night", "from now"):
                return True
        if qualified:
            # "At noon in VLC" is complete. "At noon in VLC keeps dropping" is a symptom.
            return bool(wants_it_done(rest) or split.VERBS.match(rest))
        if join not in ("while", "before", "after") and re.fullmatch(r"in (?:[a-z0-9]+ ){0,4}[a-z0-9]+", rest):
            return True
        return bool(re.match(r"(?:for|on|at|until|brightness)\b", rest) or
                    re.fullmatch(rf"(?:in|after) {reflex.SPAN}(?: from now)?", rest)
                    or wants_it_done(rest) or split.VERBS.match(rest))

    setting = said.replace("-", " ")       # twenty-five, also in volume rules that expect words
    if m := reflex.BY.fullmatch(setting) or reflex.BRIGHTER.fullmatch(setting):
        # Both rules consume "by" before capturing the amount. Keep that cue
        # even in "down by just a little", but not a later "by" in a button description.
        amount = m[m.lastindex]
        if (join not in ("after", "before", "while") or " by " in setting[:m.start(m.lastindex)]
                or level(amount) or re.match(rf"(?:{split.A}|as|at|to)\b", amount)
                or wants_it_done(amount) or split.VERBS.match(amount)):
            return True
    if (m := reflex.BRIGHT.fullmatch(setting)) and level(m[2] or ""):
        return True
    if setting.startswith("volume ") and (m := reflex.LEVEL.fullmatch(setting)):
        return level(m[1])
    return wants_it_done(said) or bool(split.VERBS.match(said) and not split.NOUNS.match(said) and split.whole(said))


def web_question(text):
    if not text or len(text) > 240 or not (lead := WEB_START.match(text)):
        return False
    rest = text[lead.end():].strip().lower()
    # Leave corrections, references to local content and anything with a
    # second step to ordinary routing. Don't strip quotes, paths or clauses.
    match = re.fullmatch(r"(?:to (?:explain|find out|learn) )?how to ([a-z][a-z0-9 -]* [a-z0-9-]+)[.?!]?", rest)
    if not match or wants_drawing(text):
        return False
    topic = " ".join(match[1].split())
    # A sequence needs an action on both sides. "Finally fix ..." starts
    # the topic, and "next year" supplies a date, not another command.
    for join in re.finditer(r"(?<= )(?:next|afterwards?|finally|lastly|meanwhile|followed by|please|now|plus|before|after|later|while) +", topic):
        if _another_order(topic[:join.start()].rstrip(), join[0].rstrip(), topic[join.end():]):
            return False
    if topic.startswith("stop "):
        # "How to stop a service" names a topic. Keep a bare Stop, a request
        # to end the lookup and any later change of mind out of web search.
        subject = topic[5:]
        terms = subject.split()
        if (not re.fullmatch(r"(?:a|an|the) [a-z]+(?: [a-z]+){0,5}", subject) or is_stop(topic)
                or AGAINST.intersection(terms)
                # A standalone imperative after the noun can start another
                # instruction. Don't parse each compound name as a command.
                or any(ORDER.fullmatch(term) for term in terms[2:])
                or re.search(r"\b(?:search|lookup|request|task|job|command|recording|conversation|now|immediately|"
                             r"or|using|from|with|send|open|run|delete|restart|sorry|meant)\b", subject)):
            return False
        topic = subject
    return not re.search(r"\b(?:and|then|but|also|instead|without|no|not|never|stop|cancel|offline|locally?|"
                         r"my|our|your|me|it|this|that|these|those|here|above|private|notes?|vault|files?|"
                         r"passwords?|credentials?|tokens?|secrets?|keys?|clipboard|emails?|screen)\b", topic)


# "In Chrome, open a new tab": where it is to be done comes first
PLACED = re.compile(r"(?i)\W*(?:in|on|from) [^,]{2,40},\s*(?=\w)")


def has_order(text, rule=ORDER):
    text = steadied(text)
    return any(rule.match(" ".join(clean(part))) or rule is ORDER and (m := PLACED.match(part)) and ORDER.match(" ".join(clean(part[m.end():]))) for part in re.split(r"[.!?;\u2014]+\s*", text)) or tongue.has_order(text)


# A decision or a plan of his. The live voice likes to answer these itself, and not nearly as well as the thinker behind it.
ADVICE = re.compile(r"\b(?:(?<!what time )(?:should|shall) (?:i|we)\b(?! (?:say|press|click|see|just say)\b)|(?:is|was|would|will) it (?:be )?(?:worth|better|smarter|smart|a good idea|a bad idea|a mistake)|(?:what|which)(?:'s| is| would be)? the (?:best|smartest|right|better) (?:way|move|option|strategy|approach|plan)|"
                    r"do you think (?:that )?(?:i|we) should\b(?! (?:say|press|click)\b)|(?:what|which)(?: \w+){0,2} would you (?:do|pick|choose|go with)|would (?:i|we) be better off|do you think (?:it's|that's|it is) a (?:good|bad) idea|i can't decide|your (?:honest )?(?:opinion|take|advice) on|what (?:do|would) you (?:recommend|suggest)|help me (?:decide|choose|plan|figure out|think through)|pros and cons|(?:am i|are we) better off|how (?:should|would you|do) (?:i|we)? ?(?:grow|price|market|launch|monetize|position|prioriti[sz]e|decide)|"
                    r"make (?:me )?a (?:plan|strategy) (?:for|to))\b", re.I)


# "Play Should I Stay or Should I Go", "text Anna what should we bring": the question is what is looked for or written, and nobody asks it here
PASSED_ON = re.compile(r"(?i)\W*(?:(?:hey|terp ?pilot|terp|ok|okay|and|then|please|now|just|can you|could you)\W+)*(?:play|search|google|type|text|message|email|write|post|reply|put|(?:tell|ask) (?!me\b|us\b|you\b))\b(?!.*\b(?:and|then) (?:tell|help|give|show|advise|say)\b)")


def wants_advice(text):
    return any(ADVICE.search(x) and not PASSED_ON.match(x) for x in re.split(r"(?<=[.!?])\s+", text.replace("\u2019", "'"))) and len(clean(text)) >= 6


TICKS = str.maketrans(dict.fromkeys("\u2019\u2018\u201b\u02bc\u2032\u00b4\uff07`", "'"))         # all that is written for the ' of "don't"
QUOTED = re.compile(r"(?<![^\W_])'+|'+(?![^\W_])")        # around a word, not in it


def unquoted(text):
    """The words with every kind of ' in them read as one, and none left around them: 'cause is cause. Not for clean() itself: an answer to a question goes through that, and nothing may turn into a yes on the way."""
    return " ".join(clean(QUOTED.sub(" ", text.translate(TICKS))))


# He is telling TerpPilot it did something wrong, or how it should have been done. "You should have two tabs" and "it's wrong to lie" are about something else.
COMPLAINT = re.compile(r"\b(?:(?:that|this|it)(?:'s| is| was) (?:(?!not\b|my\b)\w+ ){0,3}mistake|you(?:'ve| have)? (?:\w+ )?(?:made|making) (?:\w+ ){1,2}mistakes?|you \w+ (?:\w+ ){0,3}by mistake|"
                       r"(?:(?<!what )(?<!if )(?<!when )you (?:should|could)|^should)(?:'ve| have| of|ve)\b(?! (?:an?|the|my|your|some|any|no|it|access|more|enough|" + COUNT + r")\b)|you (?:\w+ )?shouldn't(?! have to\b)|(?:you|that|this|it|^) ?(?:shouldn't|should not) have\b(?! to\b)|"
                       r"wouldn't (?:do|have done|have) (?:it|that)|(?:that's|that is|that was|this is|it's) (?:(?!not\b)\w+ ){0,2}(?:annoying|wrong(?! to\b)|not what i)|"
                       r"(?:not|isn't|wasn't) what i (?:asked|said|meant|wanted)|don't (?:ever )?do that again|you (?:messed|screwed|fucked) (?:\w+ ){0,3}up|you (?:did|got|had) (?:it|that|this|them) (?:all )?wrong|"
                       r"skydive (?:would|wouldn't|does|doesn't|can)|(?:^|\b(?:that|it|this|still) )(?:\w+ )?(?:didn't|did not) work)\b", re.I)
# The same with less care, for what stands in front of a stop: "my mistake, never mind" and "the video didn't work, stop" have to end it, whoever was to blame.
BLAMES = re.compile(r"\bmistake\b|\bdidn't work\b|\bshouldn't have\b|\byou (?:should|could) (?:have|ve|of)\b|\b(?:that's|that was|this is|it's) (?:\w+ ){0,2}(?:annoying|wrong|not what i)\b", re.I)
CLAUSE = re.compile(r"[.!?,;:\u2013\u2014\u2026]+|\s-+\s")
HESITATES = re.compile(r"(?i)(?:^|[\s,]+)(?:uh+|um+|uhm|er+m?)\b[,.\s\u2026]*")
# "Tell me if", "explain why", "do you think": what stands behind it is asked, or is part of what he wants done.
TOLD_OF = re.compile(r"\b(?:if|whether|why|how|when|what|where|who|says?|saying)$|^(?:e?mail|dm)\b")
JOINS = re.compile(r"\b(?:and|but|so|now|then|because) (?!(?:and|but|so|now|then|because) )")
# What stands beside a complaint and adds nothing to it. "It should be forty" adds something.
BESIDE = re.compile(r"^(?:(?:no|nope|nah|not good|wrong|sorry|okay|ok|alright|well|hey|oh|ah|ugh|hmm+|yeah|yes|wait|come on|seriously|really|please|thanks|thank you|and|but|so|just|man|bro|dude|(?:my )?(?:god|gosh)|jesus|shit|crap|damn|dammit|fuck|terp ?pilot|terp|what the (?:hell|heck|fuck))(?: |$))*$|^(?:not|instead of|rather than|when i) ")


def wants_it_done(said):
    """Do these words, or what stands behind an "and" or a "so" in them, begin like an order?"""
    return any(ORDER.match(x) or BIDS.match(x) or x.startswith("go ") for x in [said] + [said[m.end():] for m in JOINS.finditer(said)])


def complains(said):
    """One clause: is it a complaint of his own? "Find the mistake", "tell me if this is wrong" and "do you think it's wrong" are not."""
    m = COMPLAINT.search(said)
    before = said[:m.start()].strip() if m else ""
    return bool(m) and not (before and (QUESTION.match(before) or TOLD_OF.search(before) or ORDER.match(before) or BIDS.match(before + " x")))


def is_complaint(text):
    return any(complains(unquoted(p)) for p in CLAUSE.split(HESITATES.sub(" ", text)))


# A side question may leave an outgoing card open only when every word belongs
# to a read-only domain. Unknown names, applications, days and mixed orders fail
# closed. These are grammar/vocabulary, not examples of accepted sentences.
_SIDE_FRONT = re.compile(
    r"^(?:(?:hey|oh|actually|and|but|unrelated|meanwhile|by the way|before i forget|side note|different thing|one more thing|"
    r"(?:one )?quick (?:question|one|thing)(?: while (?:that runs|you work))?|"
    r"kurze frage nebenbei|nebenbei|weiter so|aber|pregunta rapida mientras tanto|por cierto|sigue|pero|va bien|"
    r"petite question au passage|au fait|continue|mais|ca avance|pergunta rapida enquanto isso|alias|continua|mas|ta indo|enquanto isso roda|"
    r"domanda veloce intanto|comunque|ma|sta andando)\b[\s,:—–-]*)+")
_SIDE_KEEP = re.compile(
    r"(?:while (?:the )?[\w ]+ (?:keeps going|finishes)|while that's going|"
    r"(?:the )?[\w ]+ can keep running|keep going(?: on the job)?|don't stop(?: the [\w ]+)?|"
    r"don't lose the [\w ]+|keep the [\w ]+ going|let the [\w ]+ finish|lauft weiter)")
_SIDE_ASK = {lang: re.compile(r"^(?:" + pattern + r")\b") for lang, pattern in {
    "en": r"what(?:'s| (?:is|are|does|did|step|time))|how(?:'s| (?:is|much|many|far|long))|are you done|is it going to rain|convert|spell",
    "de": r"wie (?:viel|viele|weit|lange|spat|das wetter)|was (?=.*\b(?:ist|sind|steht|hat)\b)",
    "es": r"cuant[oa]s?|que (?:hora|tiempo|tal|tengo)",
    "fr": r"combien|ca fait combien|quel(?:le)? (?:temps|heure)|depuis combien|ou en est|il reste combien",
    "pt": r"quant[oa]s?|como esta|que horas|ha quanto",
    "it": r"quant[oaie]|che (?:tempo|ore)|cosa ho|come sta andando",
}.items()}
_SIDE_WORDS = set("""
what what's is are does did the a an of in on at to from by for it my we i you have has had been be
how how's much many far along longer long until left free talking used plan memory progress step job done yet now
time current date weather rain sunset going say yes calendar days day months month year leap
next square root power half percent off divided times plus minus squared cups litre ounces grams
miles km pounds kg seconds minutes hours hour minutes light speed tallest mountain players soccer team
sides hexagon necessary accommodate capital population marathon talking download render export test run
research form fill email draft spreadsheet file sort backup clip talking mean convert spell
one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand
wie viel viele weit lange spat ist sind das der die den dem im in es was bis von auf meinem
speicher frei kalender steht unzen ein pfund hat wir schon reden braucht sicherung sortieren testlauf
recherche noch weiter prozent mal wetter rendern
cuanto cuanta cuantos cuantas es por ciento de que tiempo hace en hora memoria libre hay grados son
tengo calendario onzas tiene una libra llevamos hablando tal va la el descarga exportacion falta
para copia ordenado pruebas investigacion las
combien font pour cent ca fait quel temps il a quelle heure est de memoire libre reste en fois
d'onces dans une livre depuis on parle ou le telechargement rendu sauvegarde tri jours avant miles kilometres
quanto quantos quanta quantas e o os tempo no que horas sao memoria esta livre oncas tem uma vezes
ha estamos falando falta para testes pesquisa cento milhas quilometros em
quanto quanti quanta quante fa per cento di che tempo a ore sono memoria libera cosa ho
calendario once in una libbra come sta andando il l'esportazione l'upload upload manca l'ordinamento ordinamento test
fahrenheit celsius
""".split())
_SIDE_PLACES = None


def side_query(text):
    """A whole read-only aside, never an answer or a possible replacement value."""
    global _SIDE_PLACES
    if len(text) > 500:
        return False
    if _SIDE_PLACES is None:
        import winreg
        _SIDE_PLACES = set()
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Time Zones") as zones:
            for n in range(winreg.QueryInfoKey(zones)[0]):
                with winreg.OpenKey(zones, winreg.EnumKey(zones, n)) as zone:
                    display = winreg.QueryValueEx(zone, "Display")[0]
                    _SIDE_PLACES.update(stop_text(city.strip()) for city in re.sub(r"^\([^)]*\)\s*", "", display).split(","))
    line = "".join(c for c in unicodedata.normalize("NFD", text.casefold().replace("’", "'")) if unicodedata.category(c) != "Mn").strip(" .?!¡¿")
    # Only explicit keep-working clauses can be discarded; arbitrary text before
    # or after a question must still be understood, or the card is retired.
    parts = re.split(r"\s*[—–:;?!]\s*|\.(?!\d)\s*|,\s*(?:and )?", line)
    questions = []
    for part in parts:
        part = _SIDE_FRONT.sub("", part.strip(" ¡¿")).strip()
        part = re.sub(r"^(?:and|but) ", "", part)
        if not part:
            continue
        if _SIDE_KEEP.fullmatch(part):
            if any(t not in _SIDE_WORDS and t not in {"while", "that's", "keeps", "finishes", "can", "keep", "running", "don't", "stop", "lose", "let", "finish", "lauft", "weiter"} for t in re.findall(r"[\w']+", part)):
                return False
            continue
        if tongue.code not in _SIDE_ASK or not _SIDE_ASK[tongue.code].match(part):
            return False
        questions.append(part)
    if len(questions) != 1:
        return False
    question = questions[0]
    # A location is admitted only in an explicit geography/time/weather slot,
    # not as a free-standing name that might be a recipient.
    question = re.sub(r"\b(?:in|en|a|no) ([\w ]+)$",
                      lambda m: "" if m[1] in _SIDE_PLACES else m[0], question)
    tokens = re.findall(r"[\w']+|[^\w\s?.!,¿¡]", question)
    return bool(tokens) and all(t in _SIDE_WORDS or t.isdecimal() for t in tokens)


REMARK = re.compile(r"\balready\b|^(?:there's|there is|there are|it's|it is|because|cause|cuz|since)\b")
QUESTION = re.compile(r"^(?:what|who|how|why|where|when|which|is|are|do|does|did|can|could|will|would|should|tell|read)\b")
# "It's not playing", "it's too loud", "it's the blue one": he says what is still wrong with it, and waits for it to be put right.
AMENDS = re.compile(r"n't\b|\b(?:no|not|nothing|never|too|still|only|instead|other|another|different|wrong|broken|stuck|frozen|loading|missing|empty|muted|gone|loud|quiet|slow|small|blurry|the (?:\w+ )?(?:one|ones))\b|^(?:was|were|has|have|had)\b")


def is_remark(text):
    """"There's already a tab open", said behind "go to Hacker News": nothing more to do."""
    said = unquoted(text)
    return (bool(REMARK.search(said)) and "?" not in text and not QUESTION.match(said) and not AMENDS.search(said) and not has_order(text) and len(said.split()) < 10
            and not any(wants_it_done(unquoted(p)) for p in CLAUSE.split(text)))


def blames(text):
    return is_complaint(text) or bool(BLAMES.search(unquoted(text)))


def only_complaint(text):
    """Nothing in it asks for anything: "That was wrong, you should have clicked Home" is about before. "That was wrong, go back" is not, nor is "that's wrong, it should be forty":
    nobody answers what this lets go, so every part of it has to be a complaint or an empty word."""
    if "?" in text or not is_complaint(text):
        return False
    parts = [unquoted(p) for p in CLAUSE.split(HESITATES.sub(" ", text))]
    return not has_order(text) and not any(wants_it_done(p) for p in parts) and all(complains(p) or BESIDE.match(p) for p in parts if p)


COMMON = SMALL | FILLER | set("he she they his her their him them user user's called named name you your are was were has have had get go open close show play put make take look find want wants need needs know tell said say please again".split())


def one(text, n=400):
    """All of it on one line."""
    return " ".join(str(text or "").split())[:n]


def about(text):
    """The words that say what it is about, for finding a note again: "my dogs" and "my dog's name" are both about the dog."""
    said = {x.removesuffix("'s") for x in numbers(unquoted(text)) if x not in COMMON} - COMMON
    return {one_of(x[:-1] if len(x) > 3 and x[-1] == "s" and x[-2] != "s" else x) for x in said}


def one_of(x):
    """What is left when the s is gone, written one way for one and for many: boxe and box, batterie and battery, movie and movie."""
    return re.sub(r"(?<=\w\w)ie$", "y", re.sub(r"(?<=\w)(ss|x|ch|sh)e$", r"\1", x))


# "Switch to the Berlin tab", "can you open Claude for me, the desktop app": what is left without these is the name of what he wants in front
THITHER = set("open up go to show switch bring take pull jump return get back over into onto focus me us my our the a an this that for of on in at it its please can could would will you your just now right quick quickly real here there let's lets let i want wanna like so okay ok hey alright "
              "app application window tab page site website program desktop windows version chat thread conversation session one about file article document versus vs v".split())


def misheard(word, name, seen):
    """Is this word of his one of that name, written as it was heard: "turt" for "Terp"? Never a number, and never a word that stands in the window itself: then he meant the other one."""
    return (len(word) > 2 and not re.search(r"\d", word) and word not in seen
            and any(len(x) > 2 and x[0] == word[0] and difflib.SequenceMatcher(None, word, x).ratio() >= .5 for x in name))


def stem(text):
    """Lamps and lamp are the same here, for picking one of a few choices. O- and O+ are not, nor are C and C++."""
    return [one_of(x[:-1] if re.search(r"\w\w[^\W_s]s$", x) else x) for x in str(text).casefold().translate(TICKS).split()]


def pluses(text):
    """Notepad++, C++: without this, "close Notepad++" is "close notepad", and that is another program."""
    return re.sub(r"(?<=\w) ?\+\+(?!\w)", " plus plus", text)


def clean(text):
    """The words, in small letters and without marks."""
    return list(cleaned(text) if len(text) < 100 else cleaned.__wrapped__(text))


@functools.lru_cache(4096)
def cleaned(text):                          # one short command compares the name of every control several times
    text = pluses(text.casefold().replace("’", "'"))
    if not text.isascii():                  # letters of every script stay, and the marks that belong to them
        return "".join(c if c == "'" or c.isdecimal() or unicodedata.category(c)[0] in "LM" else " " for c in unicodedata.normalize("NFC", text)).split()
    return re.sub(r"[^a-z0-9' ]+", " ", text).split()


# Letters of other alphabets that look exactly like ours, so a button can say "Send" without being called that.
ALIKE = str.maketrans("\u0410\u0412\u0421\u0415\u041d\u0406\u0408\u041a\u041c\u041e\u0420\u0405\u0422\u0425\u0423\u0430\u0441\u0501\u0435\u04bb\u0456\u0458\u04cf\u043e\u0440\u0455\u0445\u0443"
                      "\u0391\u0392\u0395\u0396\u0397\u0399\u039a\u039c\u039d\u039f\u03a1\u03a4\u03a5\u03a7\u03bf\u03bd\u03b1\u0131\u0251\u0261", "ABCEHIJKMOPSTXYacdehijlopsxyABEZHIKMNOPTYXovaiag")


# Marks laid over a letter and characters that show nothing, without being called invisible.
BLANK = re.compile("[\u0300-\u036f\u115f\u1160\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0]")


def shown(text):
    """A text as it can be read: one line, without characters that are invisible or turn the others around."""
    text = str(text or "")
    if not text.isascii():
        text = "".join(x for x in text if x == "\u200d" or unicodedata.category(x) != "Cf")      # that one only holds emoji together
    return " ".join(text.split())


def readable(rows, most=1500):
    """The rows of a page with their words as he sees them, "$1\u200b9" is $19, and none of them endless: what a page writes must not keep a rule busy for minutes."""
    return [r if x == r["label"] else dict(r, label=x) for r in rows for x in [shown(r["label"])[:most]]]


def plain(text):
    """What a name on the screen says to somebody who reads it, however it is written."""
    text = shown(text)
    return text.replace("_", " ") if text.isascii() else " ".join(BLANK.sub("", unicodedata.normalize("NFKC", text)).replace("\u200d", "").translate(ALIKE).replace("_", " ").split())


def readings(name):
    """A name as it is written and as he reads it. What either of them says counts: "Send\u200bit" reads as one word, "S\u200bend" only reads as one."""
    return str(name or ""), plain(name)


ABOUT = {"user", "users", "his", "her", "him", "he", "she", "has", "have", "was", "wants", "want", "likes", "prefers", "called", "name", "named", "and", "not", "but", "they", "their"}


def strange(text, said):
    """Which words in this did he not say? Small words and other forms of his own words do not count. Also gives how many words there are."""
    cut = lambda x: [DIGITS.get(w, w) for w in re.findall(r"[^\W_]+", plain(x).casefold())]
    his = set(cut(said))
    starts, all_ = {w[:4] for w in his if len(w) > 3}, "" if str(said).isascii() else "".join(his)
    count = [w for w in cut(text) if (len(w) > 2 or w.isdigit() or not w.isascii()) and w not in SMALL | FILLER | ABOUT]
    return [w for w in count if w not in his and (len(w) < 4 or w[:4] not in starts) and (w.isascii() or w not in all_)], len(count)


# "Do that again", "start it", "tell him that too": then what was said before belongs to the order.
AGAIN = re.compile(r"\b(?:do|run|start|begin|launch|play|try|continue|repeat|tell|ask|send|give|let|get|have)(?: (?!me\b|us\b)\w+){0,1} (?:it|that|them|him|her|the same|that one|the other one)(?: (?:all|both))?(?=$| (?:again|now|then|too|as well|also|once|one more|please|for|to|with|and|on|in|at|about|that|if|when)\b)|\b(?:have|let|get) (?:it|them|him|her)\b|"
                  r"^(?:(?:and|okay|ok|now|please) )*(?:(?:once|one time) more|one more time|again|the same (?:again|thing|one))\b")

ASKING = set("what what's who who's where when why how which is are does do did can could read show tell look".split())


def drop_order(order, spoken, note, *, timer=False):
    """Mentioning a stored item is not an instruction to remove it."""
    current, _, context = order.partition(" user: ")
    if not timer and tongue.rid(current):
        return True
    if re.search(r"""[?？؟"“”]|\.{2}|…""", current):
        return False
    said = " ".join(clean(current))
    if re.search(r"\b(?:no|not|never|instead|except|unless|wait|keep|don't|dont)\b", said):
        return False
    verb = r"cancel|stop|drop|end|delete|remove|clear|turn off" if timer else r"forget|erase|delete|remove|drop"
    command = re.compile(rf"^(?:please )?(?:{verb})\b")
    if not timer:
        # A stored name can be corrected without repeating the old name.
        stored = re.fullmatch(r"(?:the user's|my) (.+?) is called \w+", " ".join(clean(note)))
        if stored:
            topic = re.escape(stored[1])
            if re.fullmatch(rf"actually my {topic} is called \w+ now|(?:please )?forget (?:everything about )?my {topic}", said):
                return True
    ignored = SMALL | ({"timer", "alarm", "reminder", "call"} if timer else {"note", "memory"})
    target = set(clean(note)) - ignored
    named = bool(target) and target.issubset(said.split())
    if command.match(said):
        return named or (not timer and said in ("forget that", "forget it")) or (timer and said.endswith((" timer", " alarm")) and not target)
    if not timer or not named:
        return False
    # An answer to "Which one?" or "and the egg timer" can carry
    # the previous verb, but never borrow it for a new question.
    if not (context and said.startswith("the one for ") or said.startswith("and ")):
        return False
    if set(said.split()) - target - ignored - {"and", "one", "please"}:
        return False
    prior = (context or spoken).split(" user: ")
    if prior and prior[-1] == current:
        prior.pop()
    return bool(prior and command.match(" ".join(clean(prior[-1]))))


def order(goal, talk=()):
    """What of his words is an order right now: this request. What was said before counts only when he points back to it, or answers what we asked. After a yes to what we offered it is what he had said of that himself:
    our own words can come from the page, so a yes to them is none to a routine he never spoke of.
    A page read for "read me this" can so not use what he said about something else a minute ago."""
    talk = list(talk)
    now = next((n for n, t in enumerate(reversed(talk)) if not t.startswith("user: ")), len(talk))      # his own lines at the end are this request, as one listener or another wrote it down
    asked = talk[-now - 1].removeprefix("assistant: ") if now < min(2, len(talk)) else ""
    if verdict(goal) is True:
        his = set(clean(" ".join(t for t in talk if t.startswith("user: "))))
        return " ".join([goal] + [w for w in asked.split() if "?" in asked and his & set(clean(w))])
    said, answers = clean(tongue.en(goal)), asked.rstrip().endswith("?") and not has_order(goal)
    if AGAIN.search(" ".join(said)) or answers and len(said) < 7 and said[:1] and said[0] not in ASKING:
        return " ".join([goal] + [t for t in talk if t.startswith("user: ")])
    return goal


# "And can you listen for my name too" is an order. "But don't", "ask me before you open it", "I'll do it myself" and "is it safe?" are none
COULD_YOU = re.compile(r"(?i)^\W*(?:(?:oh|wait|sorry|nope|no)\b\W*)+(?<=[,.!] )|\b(?:(?:can|could|will|would) you|i want you to)\b")
ADDS_NONE = re.compile(r"(?i)^\W*or\b|\b(?:not?|never|nothing|none|nobody|neither|nor|without|except|unless|instead|rather|avoid|skip|leave|wait|hold|careful|before|until|later|already|if|when|whether|ask me|says?|said|forget about|(?:stop|quit) \w+ing|"
                      r"i|we|he|she|they|myself|who|what|which|where|why|how|is|are|was|were|has|had|did|does|can|could|will|would|should|shall|must|may|might|maybe|cannot|(?:do|does|did|ca|wo|must|should)nt|"
                      r"let|(?:stay|keep) away|hands off|explain|about|write|type|reply|answer|search|google|look (?:up|for))\b|n't\b|[\"\u201c\u201d\u201e\u00ab\u00bb]")
# With one of these in it he is asked, as if he had not said it: whether "delete" is an order or only spoken about is his to say, not ours
DEED = re.compile(r"(?i)\b(?:delet|remov|eras|wip|clear|trash|bin|throw|get rid|discard|drop|unsubscrib|uninstall|send|sent|shar|forward|publish|post|buy|purchas|order|book|pay|cancel|undo|forget|reset|sign|log|block|confirm|approv|accept|submit)\w*")


def adds(text):
    """He goes on after a first step is done. Do these words count as an order as well? Not where he rules something out, only speaks of it, or names something that cannot be taken back.
    In other languages that is not known, so there it stays with what he said first."""
    text = COULD_YOU.sub(" ", text.translate(TICKS))
    return tongue.code == "en" and not ADDS_NONE.search(text) and not DEED.search(text)


def same_start(first, whole):
    """Is this the beginning of the same sentence? Two listeners write "eight seconds" and "8 seconds", or hear a name differently."""
    part = whole[:len(first) + 1]
    return max(difflib.SequenceMatcher(None, " ".join(first), " ".join(part[:n])).ratio() for n in range(max(1, len(part) - 2), len(part) + 1)) > .65


def tail(text, n):
    """The last n words as they were written. "Biscuit ." is one word and "number\u2014nothing" is two, which a plain split gets wrong."""
    parts = text.split()
    at = len(parts)
    while at and n > 0:
        at -= 1
        n -= len(clean(parts[at]))
    return " ".join(parts[at:])


# "Sure, why not", "yeah, no problem": there is a no in it, and it is none
AGREES = re.compile(r"(?i)(?:^|[\s,.!]++)(?:(why not)|no (?:problem|worries)(?: at all)?)(?:[\s,]+(?:man|bro|dude|terp ?pilot|terp|thanks|thank you))?[\s.!?]*$")
DOUBTS = re.compile(r"^(?:(?:um|uh|er|oh|hey|wait|what|well|okay|ok|so|and) )*(?:are )?you(?:'re)? (?:sure|send|delete|confirm)\b")       # "you sure?", and the word service leaves out the mark

# Every word of these may stand in a yes, and together they are none, or a yes to something else. The question stays open, and he only has to say it again
NOT_QUITE = re.compile(r"(?<!that's )(?<!thats )(?<!yes )\bright\b(?! now\b)|"               # "yeah, right", "do it right"
                       r"\b(?:i'm|im)\b(?! sure\b)|(?<!thank )\byou\b|"                      # "yeah, I'm fine" and "you go ahead" are for somebody else in the room
                       r"(?<!this )(?<!that )\bone\b|\bjust (?:for )?(?:this|that|them)\b(?!')|\bjust \w+ (?:this|that) one\b|"      # "yes, just that one" is less than what was asked
                       r"(?<!go )\bfor\b(?! sure\b)|\bthem (?:this|that)\b(?!')|"            # "do it for them", "send them this"
                       r"(?<!ahead) and\b(?! (?:(?:yes|yeah|yep|thanks?|do (?:it|so))\b|(?:do (?:it|so|that)|go ahead)$))|"        # "yes, and delete that"
                       r"\bsend\b.*\b(?:delete|remove)\b|\b(?:delete|remove)\b.*\bsend\b")
GOES_ON = re.compile(r"\b(?:and|(?<!\bdo )(?<!\bdefinitely )(?<!\babsolutely )so|just|uh|um|er)$")                # "yes, and", "yeah, um"
SURE_IT = re.compile(r"(?i)^\W*(?:(?:oh|uh|um|er|well|so|hey|and)\b\W*)*sure (?:that's|thats|that|this)\b(?! fine)")          # "sure that's right" without a comma asks him back
# A yes that names the opposite of what was asked: "delete it" to "should I send it?"
SENDS, DELETES = re.compile(r"\b(?:send|post|submit|publish|reply|forward)\b"), re.compile(r"\b(?:delete|remove|erase|discard|trash|uninstall)\b")
PAYS = re.compile(r"\b(?:buy|pay|purchase|order|check ?out|subscribe|donate|book)\b")


def waiting(what):
    """What waits for a yes, without what is written in the message: that can say anything."""
    return re.sub(r'(?s): ".*"|(?<=^Send )".*"|(?<=^Type )".*"', " ", what)


def at_odds(text, what):
    """Does he say "send it" when it is about deleting, or "delete it" when it is about sending? He has misheard the question, or means something else."""
    said, label = " ".join(clean(text)), " ".join(clean(waiting(what).split(": ")[0]))
    return any(mine.search(said) and theirs.search(label) and not mine.search(label) for mine, theirs in ((SENDS, DELETES), (DELETES, SENDS), (DELETES, PAYS), (PAYS, DELETES)))


# How a yes goes on, in whole phrases. Each of these words belongs to a yes somewhere, but not in any order: "yeah, I'm fine, thanks", "yeah, go right" and "yes, delete one" are none.
# "Right" only behind a plain yes: "yeah, right" is mostly said for the opposite.
YES_ON = (r"(?:(?:yes|yeah|yep|yup|sure|absolutely|definitely|confirm|confirmed|approved|affirmative|of course|go ahead|go for it|for sure|do|okay|ok|fine|correct|right now|now|"
          r"i'?m sure|(?:that|this) one|that'?s (?:fine|right|correct|okay|ok|it)|(?:do|send|delete|remove)(?: (?:it|them|that|this)(?: one)?)?|confirm it)\b|(?<=\byes )right\b|(?<=\byep )right\b|(?<=\byup )right\b|(?<=\byes )do so\b|(?<=\byes please )do so\b)")
KINDLY = r"(?:please|terp|terppilot|man|bro|thanks|thank you)\b"
# He may be looking for a word in the middle, but nothing ends with "yes, and", "yes, well", "go ahead and"
WHOLE = re.compile(rf"(?:(?:{KINDLY}|(?:uh|um|er|hey|oh|well|just|so|and)\b) )*{YES_ON}(?: (?:(?:uh|um|er|oh|well) )*(?:{KINDLY}|(?:(?:and|so|just|hey) (?:(?:uh|um|er|please|terp|terppilot) )*)*(?:{YES_ON}|thanks\b|thank you\b)))*$")
# A long sentence is a no if it begins with one: "No, please don't delete those files, I still need them". Not "no problem, ...", and not if there is a yes behind it
LONG_NO = re.compile(r"(?i)^\W*(?:(?:um|uh|er|oh|well|please|terp|terp ?pilot|god)\b\W*)*(?:(?:no|nope|nah)\b(?:\W+(?:no|nope|nah|please|thanks|thank you|wait)\b)*(?:\s*[,.;:!\u2014\u2026]|\W+(?:don't|dont|do not|i|i'm|i'd|i'll|we|you|let|leave|stop|wait|keep)\b)|"
                     r"(?:don't|dont|do not) (?!worry|mind|bother|forget|stop|hesitate|care|you (?!dare)|we |they |i )(?!.*\?))(?!.*\b(?:yes|yeah|yep|sure|okay|ok|fine|go ahead|go on|keep going)\b)")


def drawn(word):
    """"Nooo" and "nahhh" as they are written. Only a no is looked for in this, never a yes."""
    short = re.sub(r"([^\W\d_])\1{2,}", r"\1", word)
    return "no" if short in ("noo", "naw", "nuh", "nahh") else short


def asks_back(text):
    """Is this a short question of his about ours: "you sure?", "send it?", "which one?"?"""
    return len(clean(text)) < 7 and (bool(tongue.QUESTION.search(tongue.tidy(text))) or bool(DOUBTS.match(" ".join(clean(text)))))


REFUSES = re.compile(r"(?:fuck|screw) (?:that|this)(?: (?:shit|right|now))*")


def verdict(text):
    """True for a clear yes, False for a clear no, None for anything else. A question of his is never a yes: "you sure?", "send it?".
    A no may be stuttered. A yes has to be a clear one, so "y-yes" is asked again: there is also a key for it, and resting the mouse."""
    if re.search(r"[…]|\.{2,}", text):
        # A hesitant reply cannot grant permission. Keep a refusal.
        return False if verdict(re.sub(r"[…]|\.{2,}", " ", text)) is False else None
    if tongue.QUOTATION.search(text):
        return False if verdict(tongue.outside_quotes(text)) is False else None        # "no, I said 'yes' earlier" is a no. A quoted answer never grants permission.
    if (firm := steadied(text)) != text:
        return False if verdict(firm) is False else None
    if (request := stop_request(text)) != text:
        return verdict(request)
    if tongue.code != "en" and tongue.QUESTION.search(tongue.spared(text)) and not stop_refusal(text):
        said_question = stop_text(text)
        if stop_question(text) or re.search(r"\b(?:wie|was|wann|warum|wer|wo|quanto|quando|combien|quelle|quand|que|che|como|come|cosa|cuanto|donde|pourquoi)\b", said_question):
            return None
    theirs = tongue.verdict(text)
    if theirs is not None:
        return theirs
    if DOUBTS.match(" ".join(clean(text))):
        rest = re.split(r"[.,;:!?\u2026\u2014]++\s+", text, maxsplit=1)[1:]
        return False if rest and verdict(rest[0]) is False else None          # "You sure? No!"
    text = AGREES.sub(lambda m: "?" if "?" in m[0] and not m[1] else "", tongue.spared(tongue.tidy(text)))          # "yes, no problem?" asks, "yes, why not?" agrees
    said = [w for w in clean(text) if w not in FILLER]
    if not said:
        return None
    if tongue.QUESTION.search(text) and said[0] not in AGAINST:
        # A question is not a refusal, but a refusal after it still is one.
        # Do not discard "Are you sure? No!" or "I'm serious, don't send it?"
        clauses = re.split(r"[?,;.!:\u2014]+\s*", text)
        if any(re.match(r"(?i)^(?:please\s+)?(?:no\b(?! problem| worries)|nope\b|nah\b|(?:don't|do not)\b(?! stop)|never\b)", c.strip()) for c in clauses):
            return False
        return None
    if len(said) > 8:
        return False if tongue.code == "en" and len(said) <= 20 and LONG_NO.match(text.replace("\u2019", "'")) else None
    if REFUSES.fullmatch(" ".join(said)):
        return False
    noes = {drawn(w) for w in said}
    if AGAINST & (noes if said[0] in AGAINST else noes - tongue.harmless()):
        return False
    meant = re.sub(r"\band do it$", "do it", re.sub(r"\b(definitely|absolutely) so$", r"\1", re.sub(r"\bdo so$", "do it", " ".join(clean(text)))))          # "yes, and do it" asks for no more than was asked
    whole = " ".join(w for w in meant.split() if w not in ("uh", "um", "er", "oh", "well", "hey", "please", "man", "bro", "terp", "terppilot"))
    if tongue.QUESTION.search(tongue.tidy(text)) or not WHOLE.match(meant) or NOT_QUITE.search(whole) or GOES_ON.search(whole) or SURE_IT.match(text):
        return None
    for n in (3, 2, 1):
        if " ".join(said[:n]) in YES and set(said[n:]) <= AFTER_YES:
            return True
    return None


ASKS = re.compile(r"\b(?:should i|shall i|(?:do you |you )?want me to|can i|may i|okay to|ok to|good to|are you sure)\b")
OPEN = re.compile(r"\b(?:where|which|what|how|who|when)\b")

# A question about the same thing that wants something else, so that a yes to it is none to ours: "should I keep the order?", "should I open it first?"
OTHERWISE = re.compile(r"^(?:(?:just|maybe|rather|first|go ahead and|do you|you|still|really) )*(not|don't|dont|keep|leave|stop|skip|wait|hold|cancel|undo|open|show|check(?! (?:out|in|off)\b)|read|look|find|search|explain)\b")
PAST = re.compile(r"^(?:(?:and|so|but|ok|okay|sorry|oh|wait) )*(?:(?:did|have|had|do) you (?:already |just |really )*(?!want\b|already\b|just\b|really\b)|you mean|(?:is|was) (?:this|that|it) (?:the|about|your|an?)\b)")       # "did you mean the order?"
WANTS = re.compile(r"^(?:.* )?(?:do|did) you (?:still |really )*want to ")


def otherwise(words, what):
    """Is this question about something else than doing it?"""
    asked = [ASKS.split(words, 1)[1].strip()] if ASKS.search(words) else [words, WANTS.sub("", words)]
    named = set(clean(what))
    for m in filter(None, map(OTHERWISE.match, asked)):
        if m[1] not in named and not (m[1] == "cancel" and DELETES.search(" ".join(named))):          # "cancel the order" is how it says "delete order"
            return True
    return not ASKS.search(words) and bool(PAST.match(words))


# What such a question can be put with although the words are not those of what waits: "should I go ahead", "should I remove it" for "Delete order"
DOES = set("go do proceed continue confirm make carry finish run start take press click tap hit push choose select pick use".split())
KIN = [set(x.split()) for x in ("delete remove erase discard trash uninstall clear empty wipe cancel drop throw", "send post submit publish reply forward share message text email mail tell answer comment tweet write",
    "buy order purchase pay place check checkout book reserve subscribe spend", "open launch start visit load", "close quit exit end stop leave", "allow let approve accept agree grant permit give answer say yes ok",
    "save store keep replace overwrite", "type enter write put paste fill insert", "move put drag copy", "rename call name", "turn switch shut power restart reboot", "install update download get", "sign log join", "call ring dial", "remember note save", "change set switch turn put")]
FIRST = re.compile(r"^(?:(?:i'd|i'll|i'm|would|will|going|about|you|to|just|really|now|then|actually|still|please|also|maybe|rather|i|we|sure|want|go ahead and|go on and)\b ?)+(?!$)")
PRESSES = {"press", "click", "tap", "hit", "push", "choose", "select", "pick", "use"}
PLAIN_ONES = set("the a an that this it your my his her to for in on at and now then so with from of by button buttons key one please there here again".split())
ANOTHER, NOT = re.compile(r"\b(?:other|another|instead|else|different)\b"), {"don't", "dont", "not", "no", "never", "cancel"}
# What can stand for the thing itself: "should I send the message", "should I delete all of them"
THINGS = set("message text mail email reply answer post tweet comment note file files folder item items entry thing things them those these all both everything order page app window program photo picture "
             "off up out down back on over through away ahead right just really for me us is are was be will would like as well written exactly every each".split())
FOR_WHOM = re.compile(r"(?:@|\b(?:to|for) )(?=[A-Z])([\w'-]+)")


def foreign(said, words, what):
    """Is this question about something else than what waits? "Should I press Cancel?" is none about "Buy now", nor is "should I send you the details?" one about the mail.
    When in doubt it is: then a yes does not count, and what waits is asked about once more, in the program's own words."""
    head = waiting(what)
    named, asks = set(clean(head)), ASKS.search(words)
    asked = re.sub(r"\bget rid of\b", "delete", FIRST.sub("", ASKS.split(words, 1)[1].strip() if asks else words))
    if any(w not in named for w in ANOTHER.findall(asked)):
        return True
    verb, _, rest = asked.partition(" ")
    if asks and verb and (rest.split()[:1] == ["you"] and "you" not in named or verb not in DOES | named and not any(verb in k and k & named for k in KIN)):
        return True
    if verb in PRESSES and "each of these" not in head.split('" on')[-1][:20]:
        same = lambda x: {"ok" if w == "okay" else w for w in x} - PLAIN_ONES
        label = re.sub(r"^(?:Press|Answer) ", "", head.split(": ")[0])
        names, rest = same(clean(" ".join(re.findall(r'"(.*?)"', label)) or label)), same(rest.split())
        if rest and (not names or not names <= rest or rest & NOT - names) and not rest <= same(clean(label)):
            return True
    elif asks and verb not in ("go", "do", ""):
        its = [w for w in rest.split() if w not in PLAIN_ONES | THINGS and not w.isdigit()]
        if its and not set(its) & set(clean(what)) and set(clean(what)) - KIN[0] - KIN[1] - KIN[2] - PLAIN_ONES - THINGS:
            return True
    whom = {x.casefold() for x in FOR_WHOM.findall(what)}
    return bool(whom) and verb in KIN[1] and any(x.casefold() not in what.casefold() for x in FOR_WHOM.findall(said))


def puts(said, what, own="", question=""):
    """Did the voice really ask whether to do this, or some question of its own? "Should I post it?" yes, "Where should I post it?" no. own, question: how it is asked in his language."""
    if question and ASKS.search(" ".join(clean(question))) and f" {' '.join(clean(question))} " in f" {' '.join(clean(said))} ":
        return True                         # to the letter
    many = tongue.code != "en" and re.match(r'(?s)Press "(.*)" (?:on|for) (?:each of these \d+(?: rows)?|this one|this row)$', what)
    what = f'Press "{many[1]}"' if many else what       # what is around the buttons of a list is said in his language, so it goes by their names
    label = set(clean(what.split(": ")[0].split(' "')[0])) - {"the", "in", "on", "to", "it", "a"}
    need = {w for w in clean(what) if len(w) > 2}
    if many and need <= {"press"}:              # a button like "Ja"
        label = set(clean(many[1]))
    last, english = "", tongue.code == "en"
    if not english and tongue.backs_out(said, what):
        return False
    if tongue.puts(said, label, need, own, question):
        return True
    for part in re.findall(r"(?:[^.!?;\u2014]|\.(?=\w))+[.!?;\u2014]?", said):       # the dot in "report.docx" ends nothing
        words = " ".join(clean(part))
        short, before, last = len(words.split()) < 4, last, words
        named = set(words.split()) | (set(before.split()) if short else set())      # "Delete the mat order. Should I?"
        if OPEN.search(ASKS.split(words)[0]) or " or " in words or otherwise(words, what) or foreign(part, words, what) or short and foreign(before, before, what):
            continue
        if ASKS.search(words) and (len(label & named) > len(label) // 5 or re.search(r"\b(?:go ahead|do (?:it|that|this))\b", words)):
            return True
        if english and "?" in part and 2 * len(need & named) >= len(need) > 0:
            return True
    return False


def only_answer(text):
    """Nothing in it but an answer, or a leftover of one. "No, delete the lamp order instead" is an answer and a new request."""
    text = steadied(text)
    return set(clean(text)) <= FILLER | AGAINST | AFTER_YES or verdict(text) is True and bool(AGREES.search(text)) or tongue.only_answer(text)


NOES = re.compile(r"(?i)^\W*(?:(?:no|nope|nah|wait|actually|sorry|uh|um|oh|okay|ok|well|please|just|only|i meant?|oops)\b\W*)+")
STAYS = re.compile(r"(?:i said )?(?:don't|dont|do not|not|never|leave|keep|cancel|forget|stop|skip)\b")
# What names something else: "the other one", "it's the red one", "I meant Friday", "for Priya". Not "that's the wrong one", "on the phone", "in a minute"
ELSE = re.compile(r"(?:(?:i (?:meant?|said|want(?:ed)?|need(?:ed)?|asked for)|it's|that's|make (?:it|that)|rather|use|try|just|only) )*(?:(?:to|for|with|without|from|in|on|at|into|by|under|about) )?"
                  r"(?:(?:the|an?|my|one|both|another|others?)\b(?! (?:wrong|mistake|minute|moment|sec|bit|while|phone|call|meeting|hurry|time|way|end)\b)(?!(?<!the) second$)|(?:next|last|first|second(?! thought)|third|two|three|four|five|six|seven|eight|nine|ten|\d+)\b|(?:row|line|column|number|item|option|page|tab) (?:one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b|(?!(?:i|i'm|i'll|i'd|we|we'll|he|she|they|you|let|maybe)\b).+ instead(?: (?:please|thanks|thank you))*$|"
                  r"(?!(?:it|that|there|he|she|what|who|where|how|let|here|\w+one|\w+body|\w+thing)'s)\w+'s\b(?! not\b))")
AT = re.compile(r"(?:i (?:meant?|said) |make (?:it|that) )?(?:to|for|with|without|from|in|on|at|into|by|under|about) (?!(?:a|an|the|all|now|once|sure|real|today|be|me|it|that|this|you|hold|purpose|second thought|my way)\b)\w+(?: \w+){0,2}$")
A_NAME = re.compile(r"(?!(?:I|God|Jesus|OK|Okay|Thanks?|Terp|TerpPilot|TerpPilot)\b)[A-Z][\w'-]+(?: (?:[A-Z][\w'-]+|(?:and|or|at|on|in|from) \w+))*$")
# What "luego", "un attimo" and "c'est bon" are in tongue.en: no other thing
SOON = {"snooze", "hold on a second", "that's enough", "done", "i'm back"}



def instead(text):
    """Does this no go on with something else? "No, just open the folder", "no, the other one" and "no, Anna" do; "no, don't open it", "no, leave it" and "no, I'm on the phone" do not."""
    if only_answer(text):
        return False
    parts = re.split(r"([.,;:!?\u2026\u2014]+)\s*", text)
    for n in range(0, len(parts), 2):
        part = NOES.sub("", parts[n]).strip()
        said = " ".join(clean(part))
        if not said or STAYS.match(said) or only_answer(part) or tongue.en(part) in SOON:
            continue
        begins = part == parts[n].strip() and not (n and parts[n - 1] == ",")         # there every word has a capital
        if has_order(part) or ELSE.match(said) or tongue.code not in tongue.FILES and AT.fullmatch(said) or A_NAME.fullmatch(part) and not begins or tongue.instead(part, begins):
            return True
    return False


def settles(text):
    """How many seconds of quiet mean that he is done. After half a sentence, or a sentence that only tells something, more is likely to come."""
    if trails(text) or re.search(r"(?i)\b(?:so|then)\W*$", text):
        return 1.8
    if "?" in text or re.match(r"(?i)\W*i(?:'d like| want| need| would like)\b", text):
        return .5
    if re.match(r"(?i)\W*(?:(?:so|well|okay|ok|and|hey|um|also|but)\W+)*(?:i|i'm|i've|i'll|we|we're|we've|my|our|there's|there|it|it's|he|she|they|this|that|the|actually|basically)\b", text) or tongue.has("tells", text):
        return 1.4
    return .45 if len(clean(text)) > 2 else .7


LEAD = r"^(?:(?:please|and|then|also|now|so|just|okay|ok|hey|actually|no|sorry|can you|could you|would you|will you|i want you to|i need you to|i'd like you to|go ahead and|let's) )*"
# What an order cannot do without, whatever its words sound like: "send the invoice" to whom, "rename the file" to what, "tell Omar" what.
LACKS = re.compile(LEAD + r"(?:"
    r"(?:send|forward|mail) (?!it\b|that\b|this\b|them\b|(?:\w+ ){1,2}(?:the|an?|my|this|that|your)\b)(?!.*\b(?:to|off|again|back|now|today|tomorrow|saying)\b)|"
    r"(?:move|drag|rename|change|turn|switch|set) (?!.*\b(?:to|into|as|up|down|on|off|in|out|left|right|back|over|above|below|under|behind|next|away|for|at|around|by|\d+)\b)(?!(?:the )?(?:page|tabs|windows|sides)$)|"
    r"(?:remember|remind me|note) that (?:my|our|his|her|their|the) \w+$|"
    r"put (?!.*\b(?:in|on|at|into|onto|next|under|below|above|behind|between|beside|before|after|to|back|away|up|down|off|over|here|there|together|first|last|side)\b)|"
    r"(?:put|move|drag) (?!(?:it|this|that|them) \w+$).+ (?:in|at|by|next|behind)$|"
    r"make (?:it|this|that|them|(?:the|my|these|those) \w+)(?: (?:a (?:little )?bit|a little|slightly|much|way)(?: more| less)?)?$|"
    r"replace (?:the word|every|each|all the) (?!.*\b(?:with|by)\b)|call it$|"
    r"(?!(?<!you )tell me (?:why|how|where|who)$)(?:tell|ask|warn|text|message|email|dm)(?: (?!an?\b|yes\b|no\b|hi\b|hello\b|thanks\b|more\b|again\b|everything\b)\w+){1,2}$|"
    r"remind me\b(?!.*\b(?:to|about|that|of|when|if)\b)|remind me (?:\w+ ){0,3}to (?:call|buy|get|send|pay|email|text|bring|pick up)$|let me know when$|"
    r"(?:reply|respond|get back|write|(?:write|draft|compose|start|send) (?:an?|the) (?:\w+ )?(?:mail|email|message|note|text|letter|reply)) to(?: \w+){1,3}$|"
    r"add (?!(?:an?|another|the|it|this|that|these|those|them|my|\d+)\b)(?!.*\b(?:to|in|on|for|and|at|with|as)\b)|"
    r"(?:book|schedule|reserve) (?!.*\b(?:for|at|on|from|to|today|tonight|tomorrow|next)\b)|"
    r"(?:send|delete|find|rename|move|copy|add|call|write|put|set|change|make|show(?: me)?|tell(?: me)?|ask|turn|search|google|look (?:up|for|at)|remove|give me)$|"
    r"(?:which of (?:these|those|them|the \w+)|(?:which|whose|how many|how much) (?!1|one|ones|longer|more)\w+)$)")
# More words an order begins with than ORDER has: here a wrong one costs nothing but a third of a second of patience.
BIDS = re.compile(LEAD + r"(?:archive|merge|assign|star|shuffle|forward|duplicate|write|take|give|set|change|make|swap|replace|join|check|use|enter|fill|remove|share|print|save|download|upload|rate|pin|group|sort|order|buy|book|count|list|insert|"
                  r"attach|calculate|convert|call|add|send|move|put|open|close|play|show|find|delete|tell|turn|switch|start|stop|go|look|read|search|copy|paste|rename|reply|keep|leave|let|bring|pick|choose|select|mark|hide|try) \w")
# "The keys are", "I think we should". Not "show me what you have".
HANGS = re.compile(r"^(?!.*\b(?:(?:you|i) c(?:an|ould)$|what|where|who|how|which|that|it|there|here|than|as|everything|all|one|yes)\b).*\b(?:are|is|was|were|will|would|can|could|should|must|has|have|had)$|\b(?:any|every|another|between|than|which|whose|per|by|near|onto|without|against|during|until|(?:the|an?|my) (?!day|night|week|month|year|time|one)\w+ (?:before|after|when|where|who|that)|"
                   r"(?:i'm|we're|he's|she's|they're) going to be|(?:i|we|he|she|they|it)'ll be|\bwhat i(?:'d like| want| need| mean| meant) (?:is|was)|\bthat (?:the|my|our) \w+ (?:is|are|was|were)|until (?:i|you|we) (?:see|find|reach)|a(?:ny)? way (?:i|we|you)(?: can| could)?|"
                   # "Could you please", "what did you", "why does it": the beginning of a question
                   r"^(?:(?:hey|um|uh|so|and|okay|ok) )*(?:(?:can|could|would|will) you(?: (?:please|just|maybe|mind))+|(?:can|could) you|(?:what|where|when|(?:what|which) \w+) (?:do|does|did|can|could|should|would|will) (?:i|you|we|he|she|it|they)|(?:how|why) (?:do|does|did) (?:i|you|we|he|she|it|they)|why don't (?:you|we)))$")
UNTIL = re.compile(r"^(?:(?:and|then|but|so) )*(?:if|unless|once|after|before|whenever|while|until|as (?:soon|long) as|when (?!do|does|did|is|are|was|were|will|can|could|should|would|has|have))\b")      # and what then?
# In these questions the missing artist, deadline or sort key is what he asked for.
# A pronoun, work or credit can end the subject. "The person sitting by" still needs a place.
BY_QUESTION = re.compile(r"(?:who(?:'s| is| was| are| were) (?:(?:it|this|that|these|those|they) |"
                         r"(?:this|that|these|those|the) (?:(?!\w+ing )\w+ )?(?:(?:song|track|album|piece|painting|picture|book|poem|film|video|work)s?|music|art) |"
                         r"(?:it|this|that|these|those|they|the) (?:\w+ ){0,3}(?:written|made|painted|composed|performed|sung|directed|produced|created) )|"
                         r"when(?:'s| is| was| are| were) (?:\w+ ){1,4}due |when (?:do|did) (?:you|we|they) need (?:\w+ ){1,4}|"
                         r"what (?:should|can|do|would) (?:i|we|you) (?:sort|group|order|filter) (?:\w+ ){0,3})by")


def lacks(text):
    """Something has to follow, though it could pass for a whole sentence. The speech model puts a full stop behind everything he pauses after, so the words have to tell."""
    parts = [" ".join(numbers(p)) for p in re.split(r"(?<=[.!?\u2026])\s+", text) if clean(p)]
    if not parts or tongue.code != "en":
        return False
    begins = max((n for n, p in enumerate(parts) if ORDER.match(p) or QUESTION.match(p)), default=0)
    said = " ".join(parts[begins:])             # "Send the invoice. To Karen." is one order
    if BY_QUESTION.fullmatch(said):
        return False
    after = said.split()
    return bool(LACKS.match(said) or HANGS.search(said) or not begins and "?" not in text and UNTIL.match(said) and not any(ORDER.match(" ".join(after[n:])) for n in range(3, len(after))))


def unfinished(text):
    """A short command, a ready first step and a confident voice ending must all respect the same pause."""
    return tongue.code == "en" and (text.rstrip().endswith(",") or lacks(text))


def patience(text, sure=None):
    """How many seconds of quiet after these words close his request; a quarter of a second is over already when they arrive.
    sure: how certain a model is, 0 to 1, that this was the end, judged by the sound. There is none yet, see ears.Ears."""
    more = re.sub(r"(?i)^\W*(?:(?:no|actually|sorry|wait|okay|ok|oh|well)\W+)+", "", text)
    text = more if BIDS.match(" ".join(clean(more))) else text      # "Actually, make it blue."
    wait, said = settles(text) + 1.2 * breaks_off(text), clean(text)
    if wait >= 1.8:
        return wait
    if sure is not None and sure <= .3:
        return max(1.4, wait)
    if unfinished(text):
        return max(1.1, wait)
    if sure is not None:
        return .1 if sure >= .7 else wait
    if tongue.code != "en":
        return wait
    asks = ("?" in last(text) or QUESTION.match(" ".join(clean(last(text))))) and len(said) > 3 and not re.search(r"\b(?:is|are) there (?:an?|any)(?: \w+){1,2}$", " ".join(said))
    return .1 if wait <= .5 and 2 < len(said) < 17 and said[0] != "i" and (asks or has_order(text) or BIDS.match(" ".join(clean(last(text))))) else wait


# ---- what may be done while he may still go on --------------------------------------------------
SAID, QUIET, HALF, OPEN_END = .7, 1.25, 1.9, 3.3        # seconds without a word until something may be done that cannot be taken back: behind "please", after a whole sentence, after one that lacks something, and after one that stops in the middle.
                                                # Of 524 pauses over 0.36 s in recorded sentences, 484 were no longer than 0.95 s. The ears
                                                # put the end of a soft word up to a quarter of a second too early and notice the next one a little late, so 1.25 is that second
# "Schreib Anna eine Nachricht", "busca", "scrivi ad Anna": a whole sentence by its words, and yet nobody asks for just that
LACKS_IN = {code: re.compile(rf"(?:{rule})") for code, rule in dict(
    en=LEAD[1:] + r"(?:check|look|see|make sure|find out|tell me|figure out)",
    de=r"(?:bitte )?(?:schreib|sag|schick|antworte)e? (?:\w+ ){1,3}(?:(?:eine?|die|per) )?(?:nachricht|mail|e-mail)|(?:bitte )?(?:schreib|sag|antworte)e? (?:an )?\w+|(?:bitte )?(?:suche?|finde|erinnere? mich|benenn\w* \w+ \w+ um)(?: \w+)?",
    es=r"(?:por favor )?(?:escríbe?le|dile|respóndele|contesta|envíale|mándale|recuérdame)(?: (?:un (?:mensaje|correo) )?a (?:\w+ ){0,2}\w+)?(?: mañana)?|(?:por favor )?(?:busca|encuentra|búscame|escribe|envía|manda)(?: (?:un (?:mensaje|correo)|a \w+))*",
    fr=r"(?:s'il te plaît )?(?:écris|dis|réponds|envoie|rappelle-moi)(?: un (?:message|mail|e-mail))?(?: à (?:\w+ ){0,2}\w+| demain)?|(?:cherche|trouve|recherche)(?:-moi)?",
    it=r"(?:per favore )?(?:scrivi|di'|dì|rispondi|manda|invia|ricordami)(?: un (?:messaggio|email|e-mail))?(?: ad? (?:\w+ ){0,2}\w+| domani)?|(?:cerca|trova|cercami|trovami)",
    pt=r"(?:por favor )?(?:escreve|escreva|diz|diga|responde|responda|manda|mande|envia|envie|lembra-me|me lembre?|lembre-me)(?: uma? (?:mensagem|e-?mail))?(?: (?:para|ao?|à) (?:[ao] )?(?:\w+ )?\w+| amanhã)?|(?:procura|procure|busca|busque|encontra|encontre|pesquisa|pesquise)(?:-me)?").items()}
# "Copy the address", "look at this function", "take the second column": what is it for? Mostly the rest says so
PREPARES = {code: re.compile(rf"(?:{rule})(?: \S+){{1,6}}") for code, rule in dict(
    en=LEAD[1:] + r"(?:copy|take|grab|select|look at|go (?:to|into|back to))", de=r"(?:bitte )?(?:kopiere?|nimm|markiere?|schau|sieh|geh)", es=r"(?:por favor )?(?:copia|toma|coge|selecciona|mira|ve)",
    fr=r"(?:copie|prends|sélectionne|regarde|va)", it=r"(?:copia|prendi|seleziona|guarda|vai)", pt=r"(?:por favor )?(?:copia|copie|pega|pegue|seleciona|selecione|olha|olhe|vai|vá)").items()}
OPENED = re.compile(r"[\"\u201c\u201e\u00ab](?=\w)[^\"\u201c\u201d\u201e\u00ab\u00bb]*$")          # a quotation that nobody closed
LISTING = re.compile(r"(?i)(?:^|\s)(?:first(?:ly)?|one|step one|number one)[,:]\s[^.!?]*[.!?]?\s*$|,\s*\S+(?:\s\S+)?,\s*$|:\W*$")            # "First, open the shop.", "milk, eggs,"
CALLED = re.compile(r"(?i)\b(?:namens|(?:mit dem|unter dem) namen|(?:que|quien) se llaman?|(?:qui|que) (?:s['\u2019]appelle(?:nt)?|se nomme)|(?:che|chi) si chiama(?:no)?|que se chamam?)\W*$")
JOINING = re.compile(r"(?i)\W*(?:and|or|but|to|for|with|from|in|on|at|by|of|about|into|under|between|behind|before|after|until|because|that|which|who|where|when|if|except|without|saying|called)\b")      # what begins with one of these begins in the middle
TITLED = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|Prof|Herr|Frau|Señor|Señora|Monsieur|Madame|Signor|Signora|Senhor|Senhora)\.?\W*$")       # half a name


CLOSES = re.compile(r"(?i)\b(?:please|thanks|thank you|bitte|danke|por favor|gracias|s['\u2019]il (?:te|vous) pla[iî]t|merci|per favore|grazie|obrigad[oa])\W*$")         # nobody goes on behind that
GREETS = re.compile(r"(?i)\W*(?:hi|hello|hey|good (?:morning|afternoon|evening)|hallo|guten (?:morgen|tag|abend)|hola|buenos días|buenas(?: tardes)?|bonjour|bonsoir|salut|buongiorno|buonasera|ciao|pronto|olá|bom dia|boa tarde)(?: (?:there|terp ?pilot|terp))?\W*")


def has_two(said):
    """Does he say what comes after it as well? "Copy the address and open the map" is all of it."""
    return bool(re.search(r"\b(?:and|then) \w", said) if tongue.code == "en" else tongue.known(tongue.code).join.search(tongue.plain(said)) if tongue.code in tongue.ALL else False)


LATER = .25                     # so much longer may a step wait that comes late anyway


def rest(text, usual=QUIET, ready=0.0):
    """Seconds of quiet after these words until something may be done that cannot be taken back. usual: what he himself needs after a whole sentence, see turns.Habit.
    ready: after how many seconds the first step was there. A brain that needs longer than the usual pause gives him a little more of it, and that is hardly noticed."""
    more = promises(text)
    if not more and CLOSES.search(text):
        return SAID
    return max(more, usual, min(HALF, ready + LATER) if ready > SAID else 0.0)


# "Send the invoice too.": he said "to", and then he paused. Not "send it too", and not where there was a "to" before
TOO = re.compile(r"(?i)^((?!.*\bto\b)\W*(?:(?:please|and|then|also|now|so|can you|could you)\W+)*(?:send|forward|mail|email|give|move|copy|rename|change|switch|turn|set|add|assign|attach|connect|compare|point|reply|write)\b(?: \w+)* (?!it\b|that\b|this\b|them\b|those\b|these\b|one\b|ones\b|me\b|him\b|her\b|us\b)\w+ )too\W*$")


def promises(text):
    """How many seconds of quiet he gets after these words because they say that there is more to come: half a sentence, or one that only tells something and asks for nothing yet. 0: they do not."""
    text = TOO.sub(r"\1to", text) if tongue.code == "en" else text
    if settles(text) >= 1.8 or OPENED.search(text) or TITLED.search(text) or CALLED.search(text):
        return OPEN_END
    said = " ".join(clean(last(text)))
    if GREETS.fullmatch(text) or settles(text) >= 1.4 or unfinished(text) or text.rstrip().endswith(",") or LISTING.search(text) or any(x.fullmatch(said) for x in (LACKS_IN.get(tongue.code), PREPARES.get(tongue.code)) if x) and not has_two(said):
        return HALF
    return 0.0


# ---- somebody who speaks slowly, stutters, or stops in the middle of a sentence -----------------
LONGER = dict(usual=0.0, longer=1.3, longest=2.8)       # seconds of quiet that he gets on top of everybody else's, wherever it is decided that he is done
pace = "usual"


def unhurried(name):
    """The setting. access.py keeps it, and everybody who waits for him asks here."""
    global pace
    pace = name if name in LONGER else "usual"


def extra():
    """How many seconds more he gets. Never added to a stop, a no, a goodbye or an answer to a question."""
    return LONGER[pace]


GAP = r"(?:-|\u2013|\u2014|\.{2,}|\u2026)[\s,]*"
LETTER = r"[^\W\d_]"
CHOPPED = re.compile(rf"(?<![\w'\u2019-])({LETTER}{{1,3}})(?P<more>(?:{GAP}\1)*){GAP}(?=\1{LETTER})", re.I)          # "s-s-scroll", "op... open"
LONE = re.compile(rf"(?<![\w'\u2019-])({LETTER})(?:[\s,.]+\1){{1,20}}[\s,.]+(?=\1(?!(?:rive|isk)\b){LETTER})|^\W*(?![aix]\b)({LETTER})[\s,.]+(?=\2(?!(?:rive|isk|ompiler)\b){LETTER})", re.I)      # "S. S. Scroll down". Not "D drive"
A_LETTER = re.compile(r"[a-z]-(?:tests?|day|clamps?|class|corps?|cups?|cells?|dimers?|boys?|balls?|girls?|hour)\b", re.I)          # "t-test", "D-Day", "C-clamp": one word with a letter in front, not a stutter
WHOLE_WORD = {"re", "co", "de", "pre", "un", "non", "no", "ex", "be", "by", "bi"}          # "re-release", "no-nonsense"
SEVERAL = r"(?:[\s,.\u2026\u2013\u2014-]+\1(?![\w'\u2019]|-\w)){1,20}(?=[\s,.\u2026\u2013\u2014-]+(?!\1\b)\w)"          # and then something else has to follow: "go go" and "no no" stay
DEEDS = "open|close|go|click|press|tap|hit|scroll|switch|turn|pause|resume|show|hide|move|drag|put|bring|take|make|set|start|read|refresh|reload|select|pick|choose|copy|paste|delete|remove|skip|launch|minimize|maximize|can|could|would|please"
BETWEEN = "the|an?|to|of|and|my|your|for|with|in|on|at|from|this|you|me"
TWICE = re.compile(rf"(?<![\w'\u2019-])(?!a a \w\b|to to[ -]do\b)({DEEDS}|{BETWEEN}){SEVERAL}", re.I)
JOINT = re.compile(BETWEEN, re.I)
FALTERS = re.compile(rf"(?<![\w'\u2019])([^\W\d_]+)(?:[\s,.\u2026\u2013\u2014-]+)\1", re.I)          # a look at all of it that costs next to nothing
# Behind these come words of his own: not one of them is touched. A title or a name may be a double as well, "Duran Duran", "The The"
HIS_OWN = re.compile(r"\b(?:type|write|say|tell|send|text|message|reply|respond|answer|post|tweet|ask|note|remind|remember|dictate|add|call|name|rename|title|spell|e-?mail|mail|jot|draft|caption|replace)\b", re.I)
A_TITLE = re.compile(r"\b(play|search|google|find|look|listen|watch|queue|put on)(?:[\s,.\u2026\u2013\u2014-]+\1(?![\w'\u2019]|-\w))*(?=\W+(?!\1\b)\w)", re.I)
A_PLACE = re.compile(r"\b(open|launch|start|show|close|switch to|go to)\b(?=\W+(?!\1\b)\w)", re.I)


@functools.lru_cache(64)        # who listens asks for the same words a dozen times
def steadied(text):
    """A command without its stuttered beginning: "s-s-scroll down", "open open open YouTube", "go go to to the next tab". Only for finding out what is meant:
    what is typed, sent or written down is never taken from here. "No no", "bye bye" and "the next next tab" are said on purpose."""
    if len(text) > 600 or not FALTERS.search(text) or tongue.QUOTATION.search(text):
        return text
    if tongue.code != "en":                     # "nous nous levons", "die die kommen", "a a direita": there a double may well be meant, and "e era" is no stutter. Only "s-s-schließ" is one everywhere
        return CHOPPED.sub(lambda m: "" if m["more"] or not A_LETTER.match(m.string, m.start()) and m[1].islower() and m[1] not in "aeiouyàáâãéêèíìóôòúù" and "-" in m[0] else m[0], text)
    own = HIS_OWN.search(text)
    said, kept = (text[:own.end()], text[own.end():]) if own else (text, "")
    before = None
    while before != said:                       # "s-sc-scroll"
        before = said
        said = LONE.sub("", CHOPPED.sub(lambda m: m[0] if not m["more"] and (A_LETTER.match(m.string, m.start()) or m[1].casefold() in WHOLE_WORD or "." in m[0] and m[1].casefold() in SMALL | {"go", "so", "he", "you", "the", "and", "how"}) else "", said))
    title, place = A_TITLE.search(said), A_PLACE.search(said)
    end = title.end() if title else len(said)
    if title:                                   # "play play play the next song"
        said, end = said[:title.start()] + title[1] + said[title.end():], title.start() + len(title[1])
    named = place.end() if place else end       # "open Go Go Curry"
    return TWICE.sub(lambda m: m[0] if m.start() > named and not JOINT.fullmatch(m[1]) else m[1], said[:end]) + said[end:] + kept


# "Stop that shit", "cut that shit out", "stop fucking everything": what he swears with changes nothing about what he asks for
OATHS = [(re.compile(rule, re.I), word) for rule, word in (
    (r"\bfucking (?=with\b|around\b)", "messing "), (r"\b(?:(?:mother ?)?fuck(?:ing|in)|god ?damn|damn|freaking?|frigg(?:ing|in)|bloody|the (?:fuck|hell|heck))\b['\u2019]? (?=\w)", ""),
    (r"\b(it|that|this) (?:(?:stupid|dumb) )?(?:shit|crap|bullshit|bitch|nonsense)\b", r"\1"))]


def calm(text):
    """The words without the swearing in them. Only for finding out whether it is a stop: never a yes, and nothing that is typed or sent."""
    for rule, word in OATHS:
        text = rule.sub(word, text)
    return text


# Taking back in other words than a stop: "scratch that", "no, forget the form", "actually, open the calculator instead".
HEDGE = r"(?:no|nah|nope|wait|okay|ok|oh|um|uh|hey|terp ?pilot|terp|actually|sorry|hold on|you know what|i mean|please|just) "
EVEN_SO = rf"(?:{HEDGE}|(?!(?:uh|um) ){SIGHS})"           # both of them, and each word in one place only
JOB = r"(?:the|this|that|my) (?:(?:current|last|whole) )?(?:task|job|request|operation)"
HIS = r"(?:my|the) (?:mouse|cursor|pointer|keyboard|screen|computer|pc|laptop)"
DROPS = re.compile(rf"^(?:{EVEN_SO}|(?:yeah(?! no )|yep|yes|(?:can|could|would|will) you|you can|(?:can|could) we|let's|and|so|like|look|listen|help|there|what (?:the (?:hell|heck|fuck) )?are you doing) )*(?:(?:(?:scratch|scrap|drop|never ?mind|forget about) (?:it|that|this|all (?:of )?that)|(?:don't|do not) (?:bother|do (?:it|that|this))|(?:strike|ignore|disregard) that|(?:ignore|forget) (?:that|what i(?: just)? (?:said|asked))|(?:stop|cancel|abort) (?:the|my|this|that) (?:task|job|request)|cancel what (?:you're|you are) doing|abort (?:it|that|this)|call (?:it|that) off|(?:let's|i (?:want|need) to|i'd like to) cancel (?:it|that|this)|you don't (?:have|need) to do (?:it|that|this)|(?:i )?take that back|forget i said (?:that|anything))(?: (?:please|now|any ?more|{ANYWAY}))*|"
                   # said while nothing runs, "cancel this" is about what is on the screen
                   rf"(?:stop|(?:stop|cancel) (?:it|that|this|the whole thing|it all|all|all (?:of )?(?:it|that|this)|{JOB})|kill {JOB}|(?:cancel|abort) what(?:ever)? (?:you're|you are) doing|"
                   rf"stop (?:the process|typing|clicking(?: (?:on )?(?:stuff|things|everything|buttons|around))?|writing|pressing (?:things|buttons|keys)|moving(?: (?:the|my) (?:mouse|cursor|pointer))?|(?:touching|using|grabbing|taking|messing with|playing with) {HIS})|quit doing (?:it|that|this)|knock (?:it|that|this) off|"
                   r"(?:make it|let's|i want to|i'd like (?:you )?to) stop(?: (?:here|there|it|this|that))?)"
                   rf"(?: (?:please|now|right now|right away|already|terp ?pilot|terp|thanks|thank you|make it stop|stop|{ANYWAY}))*)$")
BESIDES = re.compile(rf"^(?:(?:please|now|{ANYWAY})(?: |$))+$")
# The same with nothing behind it. "Don't, um, send it" would leave "send it" as his new request, and "cut it out and paste it here" is work
SPARES = re.compile(rf"^{EVEN_SO}*(?:don't|quit(?: (?:it|that|this))?|kill (?:it|that|this)|freeze|cut (?:it|that|this) out|stop there|stop and wait|enough already|(?:fuck|screw) (?:that|this)|(?:hands off|let go of|get off(?: of)?) {HIS})(?: (?:don't|quit|freeze|cut it out|no(?! don't)|please|now|right now|already|{ANYWAY}))*$")
FORGETS = re.compile(rf"^(?:{HEDGE})*(?:never ?mind|forget|drop) (?:about )?(?:the|that|this|my) ((?:\S+ ?){{1,4}})$")
WRITES = r"(?:type|write|say|tell|send|message|text|email|reply|answer|post|tweet|ask|note|remember|remind|dictate)\b"        # an "instead" behind these may be part of what is written
RATHER = re.compile(rf"^(?=.* instead$)((?:{HEDGE})*(?:no|nah|nope|wait|actually) (?:{HEDGE})*)(?!{WRITES}|(?:make|change|set|put|call|do) (?:it|that|them|this|those)\b).+ instead$")
PIECE = re.compile(r"(?!my (?:mistake|bad)$|(?:this|that|these|those) (?:is|was|are|were|isn't|wasn't|aren't|looks|does|doesn't|did|didn't|won't|can't)\b|the wrong\b|(?:the|that) other one\b)(?:the|an?|my|your|this|that|these|those|all|\w+ing)\b(?!')")
# "Uh, hold on" stops a job. It is no stop for everybody else: while he counts aloud it is only a pause
HOLDS = re.compile(rf"^{EVEN_SO}*(?:hold|hang) on$")
# The same with how long, or why: "hold on a second", "give me a sec", "hang on, somebody's at the door". For a question of ours it is no answer. "One minute" alone can be the end of "set a timer for"
MOMENT = re.compile(rf"^{EVEN_SO}*(?:(?:(?:hold|hang) on|hold up|give me|gimme|wait)(?: (?:for )?(?:a|one|just a))? (?:second|sec|minute|min|moment)|(?:one|just a) sec|just a (?:second|moment)|(?:hold|hang) on|hold up)(?: (?:please|wait|man|bro|dude|terp ?pilot|terp))*"
                    r"(?: (?:(?:somebody|someone)(?:'s| is)\b.*|let me (?:check|think|see|look)\b.*|i (?:gotta|have to|need to|got to) (?:take|get) (?:this|that|the (?:door|phone))\b.*))?$")
WAITS = re.compile(r"(?:hold|hang|wait|give|per[ao]|esper|calma|agu|attend|aspett|dammi|dame|warte)")          # "un momento" alone is no stop
# Nothing else than a stop can be meant by these while it works
PANIC = re.compile(rf"^(?:(?:(?:no|nope|wait|whoa|woah|oh) ){{2,}}(?:no|nope|wait|whoa|woah)|(?:(?:no|oh|wait|please|stop|okay|ok|hey|just) )*(?:don't(?: (?:continue|keep going|go on))?|do not (?:continue|keep going|go on)|quit it|cut it out|knock it off)|(?:{EVEN_SO})*(?:that's enough|enough enough))(?: (?:please|now|thanks|thank you|terp ?pilot|terp))*$")
# In front of a stop: "that's not it, stop", "wrong one, stop"
AMISS = re.compile(rf"^{EVEN_SO}*(?:(?:that|this|it)(?:'s| is| was) (?:all |totally |so |completely |just )?(?:not|wrong|the wrong)\b.*|(?:that|this|it) (?:isn't|wasn't|doesn't|didn't)\b.*|(?:not|(?:the )?wrong) \w+(?: \w+)?|wrong|my (?:mistake|bad)|you(?:'re| are) (?:\w+ ){{0,4}}wrong(?: \w+)?|i don't (?:want|like|need) .*)$")
# The same: "what are you doing? Stop!", "okay, that's enough. Stop."
FED_UP = re.compile(rf"^{EVEN_SO}*(?:(?:that's |that is |that was )?enough|i(?:'ve)? changed my mind|great|perfect|nice|good|no (?:more|need)|what (?:the (?:hell|fuck|heck) )?(?:are you|is it|is that|is this|did you)\b.*)$")
# And without a mark in between: "that's the wrong folder stop". "That's the wrong bus stop" is about a bus
WRONG_STOP = re.compile(rf"^{EVEN_SO}*(?:what are you doing|my mistake|you(?:'re| are) doing (?:it|that|this) (?:all )?wrong|(?:that|this|it)(?:'s| is| was) (?:wrong|not (?:it|right|that|this|the right (?!bus|train|tram|metro|next)\w+)|the wrong (?!bus|train|tram|metro|next|full|pit)\w+)) (?:please |just )?(?:stop|cancel)(?: (?:it|that|please|now))*$")
# Why he says stop, with no mark in front of it either: "stop you're deleting my essay", "never mind I found it", "stop don't send it". "Stop the music", "stop when it's done" and "stop at row ten" are something else
BECAUSE = re.compile(r"(?:i|i'm|i'll|i've|i'd|i didn't|you(?! (?:at|in|on|from|before|there|two|guys)\b)|he's|she's|(?:he|she|they) (?:already|found|did|sent|said|has|got)|we (?:are|don't|need|have|already|can't)|my \w+(?: is|'s)(?= \w+ing\b)|you're|you've|it's|it is|that's|that is|that was|that isn't|this is|this isn't|they're|we're|there's|don't|do not|because|wrong|not (?:that|this)|let me) \S")
# Behind a stop, and nothing to do: what older people, children and angry people say, and what the ears write when nobody says anything
ASIDE = re.compile(r"(?:(?:thank(?: you|s)(?: (?:so|very) much)?(?: for (?:watching|listening))?|yeah|yes|okay|ok|hello|sorry|my bad|dear|love|darling|honey|sweetie|mate|buddy|bruh|i said(?: stop)?|(?:you |damn |stupid )*(?:idiot|moron|machine|thing)|damn(?: it)?|dammit|god|jesus(?: christ)?|i mean it|i'm serious|mister|my mistake|seriously|for real|(?:it's |we're )?(?:all )?good|it's (?:fine|okay|ok|all right)|"
                   r"for (?:god's|fuck's|christ's|heaven's) sake|oh my god|mom|mum|mommy|mama|dad|daddy|grandma|grandpa|man|bro|dude|please|now|terp ?pilot|terp)(?: |$))+$")
LISTENS = re.compile(r"(?:(?:please|just) )*(?:listen(?: to me)?|wait(?: for me| a (?:second|sec|minute|moment))?)(?: please)?$")         # "stop and listen to me"
STORY = re.compile(r"^(?:(?:and|then|but|so) )*(?:if|unless|once|after|before|when|whenever|while|until|wait (?:for|until|till))\b")
ONWARD = re.compile(r"^(?:(?:and|just|please|then|no|okay|ok|yeah|actually|sorry|wait) )*(?:keep (?:going|at it)|go on|go ahead|continue|carry on|don't stop)\b(?! (?:to|and|with)\b)")          # "stop, wait, go on to the next page" stops this and wants something else


WORK = re.compile(rf"^(?:{EVEN_SO}|(?:can|could|would|will) you |you can )*(?:(?:stop|quit|cancel|abort) (?:the |all the |all this )?(\w{{2,}}ing)((?: \S+){{0,5}})|(?:stop|cancel|abort) (?:(?:the|this|that) )?(\w+)(?: (?:please|now))*)$")
AROUND = set("it them that this those these the my a an to of up down from everything all file files thing things stuff photo photos please now already right for so much".split())
HANDS = {"typing", "clicking", "deleting", "sending", "moving", "posting", "buying", "printing"}         # what is done with the mouse and the keys, whatever he called it


def same_work(said, doing):
    """"Stop printing", "stop deleting my files", "cancel the push": is that what is running? Then nothing but a stop is meant. "Stop the music" is not, and neither is "stop reading chat" while a form is filled in."""
    m, does = doing and WORK.match(said), clean(doing) if doing else []
    if not m:
        return False
    if m[1]:
        root = m[1][:-3]
        same = {root, root + "e"} | ({root[:-1]} if root[-1:] == root[-2:-1] else set())
        return (m[1] in HANDS or m[1] in does or not same.isdisjoint(does)) and set(m[2].split()) <= AROUND | (set(does) if m[1] not in HANDS or not same.isdisjoint(does) else set())
    first = {w for n, w in enumerate(does) if not n or does[n - 1] in ("and", "then", "please", "you", "to", "just")}
    return m[3] in first and m[3] not in ("play", "set") or m[3] in {a + b for a, b in zip(does, does[1:]) if a in first}      # "cleanup" of "clean up my downloads"


def breathless(text):
    """A comma between a stop and the reason for it, if the ears wrote none."""
    each = text.split()
    for n in range(1, min(len(each), 8)):
        front, rest = " ".join(each[:n]), " ".join(clean(" ".join(each[n:])))
        if front[-1] in ".,;:!?\u2026\u2014":
            break
        if (BECAUSE.match(rest) or tongue.reason(rest, front)) and is_stop(front) and not re.search(r"(?i)\b(?:hold on|(?:forget|cancel) (?:about )?that|(?:and|then))$", front):       # "forget that I said tomorrow"
            return front + ", " + " ".join(each[n:])
    return text


_STOP_TURN = r"(?:please )?(?:stop|cancel|interrupt),? "
_TURN = r"(?:turn|task|thread|chat|session)"
HERMES_STOP = re.compile(rf"(?i){_STOP_TURN}(?:the )?{_HERMES_NAME}(?: (?:task|turn|chat|session))?(?: please)?[.!?]*")
# A hosted turn has its own Stop in T3. Never redirect it to a standalone ACP session.
T3_STOP = re.compile(
    rf"(?i){_STOP_TURN}(?:(?:the|my|this) )?"
    rf"(?:(?:{_HERMES_NAME}(?: {_TURN})?|{_TURN}) (?:in|on) {_T3_NAME}"
    rf"|{_T3_NAME}(?: {_HERMES_NAME})? {_TURN})(?: please)?[.!?]*"
)


# One operation vocabulary for matching a stop to work or to an approval.
# These are operation names and inflections, not complete commands.
_STOP_KIN = {
    "download": "download downloading downloads descarga descargar telechargement telecharge baixar baixe scarica scaricare herunterladen herunter lade",
    "upload": "upload uploading subida subir carregamento carica caricare",
    "backup": "backup back up sicherung sichern copia de seguridad sauvegarde sauvegarder copia de seguranca",
    "export": "export exporting exportation exportacion exportacao esportazione esportare",
    "render": "render rendering rendern rendu",
    "print": "print printing printer druck drucken druckauftrag impresion imprimir impression imprimer impressao stampa stampare",
    "type": "type typing write writing schreiben saisie digitar digitacao digitazione",
    "click": "click clicking klicken clic cliques",
    "mouse": "mouse moving movement cursor pointer maus mausbewegung raton souris rato",
    "scroll": "scroll scrolling scrollen desplazamiento defilement rolagem scorrimento",
    "speech": "read reading talking speech voice aloud sprachausgabe vorlesen lectura lecture voix leitura voz lettura voce",
    "listen": "listen listening listening session",
    "record": "record recording capture capturing aufnahme aufnehmen grabacion grabar enregistrement enregistrer gravacao gravar registrazione registrare",
    "play": "play playing playback music video audio musik musica musique",
    "wait": "wait waiting attente warten espera aspettare",
    "agent": "agent agents agenten agentes agenti",
    "send": "send sending email mail envoi envoyer envia enviar invia inviare senden",
    "post": "post posting publish publishing share sharing posten publier publicar pubblicare",
    "submit": "submit submitting submission",
    "delete": "delete deleting remove removing erase empty loschen borra borrar supprimer effacer apaga apagar exclui excluir cancellare eliminare",
    "buy": "buy buying purchase purchasing kaufen compra comprar acheter acquisto comprare",
    "pay": "pay paying payment bezahlen paga pagar paiement pagare",
    "install": "install installing installieren instalar instala installer installare",
    "overwrite": "overwrite overwriting replace replacing sobrescreve sobrescrever",
    "close": "close closing shut",
    "signout": "sign out log out",
    "unsubscribe": "unsubscribe unsubscribing",
    "timer": "timer temporizador minuteur",
    "alarm": "alarm alarme alarma wecker sveglia",
    "reminder": "reminder reminders",
    "routine": "routine rutina rotina",
    "watch": "watch watching watcher",
    "sort": "sort sorting",
    "research": "research researching search searching",
    "test": "test tests testing",
    "sync": "sync syncing synchronizing",
    "update": "update updating",
    "transfer": "transfer transferring",
    "scan": "scan scanning",
    "presentation": "presentation",
    "steps": "steps breakdown",
    "dictation": "dictate dictating dictation diktat dictado dictee ditado dettatura",
}
_STOP_ALIAS = {w: kind for kind, forms in _STOP_KIN.items() for w in forms.split() if w not in ("up", "de", "out", "session")}
_STOP_ALIAS.update(dict.fromkeys(("form", "formulario", "formular", "formulaire", "modulo"), "form"))
_STOP_SMALL = set("the a an my your this that it them those these all only current last whole task job request operation run file files document folder page step steps thing things stuff process "
                  "der die das den dem des ein eine meinen meine le la les l un une du de des el los las lo il gli i o os as um uma "
                  "please now right away immediately at once yet for me from by on of to ab stoppen tarea tache atividade attivita".split()) - {"steps"}
_STOP_VAGUE = set("it that this them those these everything all thing things stuff task job request operation process todo todos tudo tutto tutti alles alle es eso isso quello".split())
_STOP_VERBS = dict(en=r"stop|cancel|abort|kill|halt|quit|put a stop to",
                   de=r"stopp|stoppe|stoppen|beende|brich|abbrechen",
                   es=r"para|pare|deten|cancela|cancele|aborta",
                   fr=r"arrete|arretez|annule|annulez|interromps",
                   pt=r"para|pare|cancela|cancele|interrompe",
                   it=r"ferma|fermate|annulla|interrompi")
_STOP_NO = dict(en=r"don't|dont|do not|never", de=r"nicht|auf keinen fall",
                es=r"no|ni se te ocurra", fr=r"ne pas|n'|pas|je t'ai dit de ne pas",
                pt=r"nao|de jeito nenhum", it=r"non|assolutamente non")
_STOP_ONLY = dict(en="only", de="nur", es="solo", fr="seulement", pt="so", it="solo")
_STOP_LEAD = re.compile(r"^(?:(?:no(?! more\b)|nope|nah|wait|hold on|actually|sorry|please|just|okay|ok|hey|oh|terp ?pilot|terp|enough|that's enough|i said|i'm serious)\b[\s,;:\u2014-]*)+", re.I)


def stop_text(text):
    return "".join(c for c in unicodedata.normalize("NFD", tongue.plain(text)) if unicodedata.category(c) != "Mn")


_STOP_REQUESTS = {
    "en": (r"(?:can|could|will|would) you(?: please| just| kindly)*(?: mind)?", r"stop(?:ping)?|cancel(?:l?ing)?|abort(?:ing)?|halt(?:ing)?|quit(?:ting)?", "stop"),
    "de": (r"(?:kannst|k[oö]nntest|w[uü]rdest) du|(?:k[oö]nnen|k[oö]nnten|w[uü]rden) sie", r"aufh[oö]ren|stoppen|anhalten|abbrechen", "stoppe"),
    "es": (r"puedes|puede|podr[ií]as|podr[ií]a", r"parar|detener|cancelar", "para"),
    "fr": (r"tu peux|vous pouvez|peux[- ]tu|pouvez[- ]vous|pourrais[- ]tu|pourriez[- ]vous|tu pourrais|vous pourriez", r"arr[eê]ter|annuler|interrompre", "arrête"),
    "pt": (r"podes|pode|poderias|poderia|voc[eê] pode|voc[eê] poderia", r"parar|cancelar|interromper", "para"),
    "it": (r"puoi|potresti|pu[oò]|potrebbe", r"fermarti|fermarsi|fermare|interrompere|annullare", "ferma"),
}


def stop_request(text):
    """Polite requests are commands; questions about stopping are not."""
    lang = tongue.code if tongue.code in _STOP_REQUESTS else "en"
    lead, verb, imperative = _STOP_REQUESTS[lang]
    courtesy = r"please|just|kindly|bitte|por favor|s'il te pla[iî]t|s'il vous pla[iî]t|per favore"
    m = re.fullmatch(rf"\s*[¿]?(?:{lead})\s+(?:(?:{courtesy})\s+)?({verb})(.*?)\s*[?!.]*\s*", text, re.I)
    if not m and lang == "de":
        # In German the object may precede the infinitive.
        m = re.fullmatch(rf"\s*(?:{lead})\s+(?:bitte\s+)?(.+?)\s+(?:{verb})\s*[?!.]*\s*", text, re.I)
        return f"{imperative} {m[1]}" if m else text
    if not m:
        return text
    target = re.sub(rf"(?:[, ]+(?:{courtesy}))?[?!.]*\s*$", "", m[2], flags=re.I).strip()
    return f"{imperative} {target}" if target else "Stop."


def stop_question(text):
    """An informational interrogative is not an instruction to stop."""
    if stop_request(text) != text:
        return False
    # An imperative followed by a courtesy tag is still an imperative.
    text = re.sub(r"(?i),\s*(?:okay|ok|all right|will you|please)\?$", "", text)
    # An independent imperative after a question or exclamation still stops.
    clauses = re.split(r"[?!,]\s+", text)
    if len(clauses) > 1 and any(is_stop(part) for part in clauses[1:]):
        return False
    said = stop_text(text).lstrip("¿")
    return bool(re.match(r"^(?:(?:please|hey|terp ?pilot|terp|wait|oh|so) )*(?:should|did|does|is|are|was|were|why|how|when|where|what|who|which|can|could|would|will|wie|warum|wann|wer|wo|was|hat|soll|kann|peux|pourquoi|comment|quand|est ce|posso|devo|puoi|puedes|deberia|cuando|cuanto|como|por que|que|quando|o que|come|cosa|perche|si e|se detuvo)\b", said))


def stop_keys(text):
    text = stop_text(text)
    text = re.sub(r"\bback up\b", "backup", text)
    text = re.sub(r"\b(?:sign|log) out\b", "signout", text)
    return {_STOP_ALIAS.get(w, w) for w in text.replace("'", " ").split() if w not in _STOP_SMALL}


def stop_ours(target):
    """Is it only about kinds of work that I do? "The camera", "Discord" and "the music on my TV" are things of his: that is a request, and no stop."""
    return stop_keys(target) <= _STOP_KIN.keys() - {"play"}


def stop_matches(target, doing):
    """True: possibly this work; False: clearly another kind; None: no usable description."""
    if not doing:
        return None
    if re.match(r"\w+ing me\b", stop_text(target).strip()):
        return False                            # "stop sending me notifications": what comes to him, and not what he has sent
    want, have = stop_keys(target), stop_keys(doing)
    if not want or not have:
        return None
    if want & {"play", "timer", "alarm", "reminder"} and any(not want & stop_keys(part) for part in re.split(r"\b(?:and|then|und|y|et|e)\b|[,;.]", doing) if stop_keys(part)):
        return False                            # "stop the music", and the form is still filled in
    a, b = want & _STOP_KIN.keys(), have & _STOP_KIN.keys()
    # A generic form-filling task can be using either hand channel. A named
    # send or a payment is not generic, even when its label starts with Press.
    if not b and a & {"type", "click", "mouse"} and have & {"put", "fill", "enter", "quantity", "form", "field"}:
        return True
    # Paying is a step of buying, and a submit is a send, not just a shared noun.
    if a and b:
        return bool(a & b or a <= {"pay", "buy"} and b <= {"pay", "buy"} or a <= {"send", "submit", "post"} and b <= {"send", "submit", "post"})
    return bool(want & have)


def named_stop(text):
    """(target, remainder) for an imperative taking back a named operation.
    A protected second object never broadens it. Quotes, questions, conditions,
    directions and negated stops are not cancellation instructions.
    """
    if len(text) > 500 or tongue.QUOTATION.search(text) or stop_question(text) or taken_back(text) is not None:
        return None
    if HERMES_STOP.fullmatch(text.strip()) or T3_STOP.fullmatch(text.strip()):
        return None                            # the native route verifies the exact turn and its owner
    if is_goodbye(text) or turns_to(text) == "hush" and not besides(text):
        return None                            # "stop talking", "stop listening": how it listens from now on, and the job goes on
    lang = tongue.code if tongue.code in _STOP_VERBS else "en"
    verb, no, only = _STOP_VERBS[lang], _STOP_NO[lang], _STOP_ONLY[lang]
    text = steady(stop_request(text)).strip()
    # Keep the original remainder; normalization is only for deciding meaning.
    pieces = re.split(r"\s*(?:[,;.!?\u2014\u2013]+|\b(?:and|then|und|y|et|e)\b)\s*", text)
    target, protected = None, False
    for n, clause in enumerate(pieces):
        raw = clause.strip()
        if not raw:
            continue
        line = stop_text(raw)
        line = _STOP_LEAD.sub("", line) if lang == "en" else line
        if not line:
            continue
        # A refusal to stop protects an object; it never supplies the target.
        if re.match(rf"^(?:{no})\s*(?:{verb}|pares|fermare|arrete)\b", line) or lang == "de" and re.match(r"^nicht .* stoppen$", line):
            protected = True
            continue
        m = re.fullmatch(rf"(?:{verb})\s+(.+?)(?:\s+ab)?", line)
        if not m and lang == "en":
            m = re.fullmatch(r"make (.+?) stop(?: (.+))?", line)
            if m:
                line = " ".join(x for x in m.groups() if x)
                m = re.fullmatch(r"(.+)", line)
        if not m:
            contrasted = any(re.match(rf"^(?:{no}|not|nicht|pas)\b", stop_text(p)) for p in pieces[n + 1:] if p.strip())
            m = re.fullmatch(rf"(?:{only})\s+(.+?)(?:\s+stoppen)?", line) if contrasted or protected else None
        if not m:
            m = re.fullmatch(rf"(?:{no})\s+(.+)", line)
            if m and not stop_keys(m[1]) & {"send", "post", "submit", "delete", "buy", "pay", "install", "overwrite", "close", "signout", "unsubscribe", "record", "print"}:
                m = None
        if not m and lang == "en":
            m = re.fullmatch(r"no more (\w+ing)", line)
        if not m:
            if target is not None:
                # Preservation constraints do not become a fresh action.
                if re.match(rf"^(?:{no}|not|keep|leave|close nothing|no|pas|nicht|non)\b", line):
                    continue
                return target, raw + (". " + ". ".join(pieces[n + 1:]) if any(pieces[n + 1:]) else "")
            if is_stop(raw) or re.fullmatch(r"(?:no|wait|hold on|enough|that's enough|sorry|please|actually|ok|okay)(?:\s+\w+)?", line):
                continue
            return None
        found = re.sub(r"\s+by itself$", "", m[1].strip())
        if re.fullmatch(no, found):
            return None                       # "stopp nicht"
        if re.search(r"\b(?:if|when|until|after|before|unless|whenever|at|by|for lunch|in all|whatever)\b", found):
            return None
        keys = stop_keys(found)
        if not keys or set(found.split()) <= _STOP_SMALL | _STOP_VAGUE:
            if target is not None:
                continue                      # "don't send it — cancel that" retains its target
            if protected:
                return found, ""              # stop this task, not the protected independent channel
            return None                       # the existing plain-stop grammar owns pronouns
        if re.search(r"\b(?:hermes|omp|t3|codex|claude|tern)\b", found) or re.search(r"\b(?:one|agent)$", found) and keys != {"agent"} or found in ("quello", "eso", "isso"):
            return None                       # selection/ownership belongs to the agent route
        target = f"{target} {found}" if target else found
    return (target, "") if target else None


def stop_refusal(text):
    """An explicit no remains a veto, including after a question or hesitation."""
    lang = tongue.code if tongue.code in _STOP_NO else "en"
    scoped = False
    for clause in re.split(r"[,;.!?\u2014]+", text):
        first = stop_text(clause).strip()
        if not first:
            continue
        if lang == "en":
            if re.match(r"^(?:please )?(?:no(?! more\b| problem\b| worries\b)|nope|nah)\b", first):
                return True
            if not scoped and re.match(r"^(?:please )?(?:(?:don't|dont|do not)(?! stop\b)|never)\b", first):
                return True
            scoped |= bool(re.match(rf"^(?:{_STOP_VERBS[lang]})\b", _STOP_LEAD.sub("", first)))
            continue
        if first == {"de": "nein", "es": "no", "fr": "non", "pt": "nao", "it": "no"}.get(lang):
            return True
        if not re.match(rf"^(?:{_STOP_NO[lang]})(?:\s+|$)", first):
            scoped |= bool(re.match(rf"^(?:{_STOP_VERBS[lang]})\b", first))
            continue
        if scoped:
            continue                          # a later named prohibition is matched to its own object
        if re.search(rf"\b(?:{_STOP_VERBS[lang]}|pares|fermare|stoppen)\b", first):
            continue                          # "don't stop X" protects X, not a no to another card
        kinds = stop_keys(first) & _STOP_KIN.keys()
        if kinds and not kinds & {"send", "post", "submit", "delete", "buy", "pay", "install", "overwrite", "close", "signout", "unsubscribe", "record", "print"}:
            continue                          # "only the backup, not the download" protects the latter
        return True
    return False


def called_off(text, doing="", asked=False, amiss=False):
    """"Cancel that and go home": he takes back what is running, and this gives the words behind that. "" if there are none, None if he takes nothing back.
    doing: the request that is running. "Forget the form" is about it only if there is a form in it, and "forget the customer name" is only about a part of it. asked: a question of ours is open, and then only a stop counts. amiss: it looks behind a complaint already, "that's wrong, stop", and does not do so at every comma again."""
    rest = taken_back(text, doing, asked, amiss)
    if rest is not None or stop_question(text):
        return rest                             # a later, independent "No!" still refuses a card, not the job
    text = stop_request(text)
    if named := named_stop(text):
        target, rest = named                    # with a question open it is left to those who take the answer
        same = doing and not asked and stop_matches(target, doing)
        return rest if same or same is None and not stop_keys(target) else None
    return taken_back(text, doing, asked, amiss)


def taken_back(text, doing="", asked=False, amiss=False):
    """called_off() for what says plainly that all of it ends."""
    return _taken_back(tongue.code, text, doing or "", bool(asked), amiss)


@functools.lru_cache(256)
def _taken_back(code, text, doing, asked, amiss):
    """Kept for a moment: the same few words are asked about seven times on their way."""
    if (mark := tongue.QUOTATION.search(text)) and taken_back(text[:mark.start()], doing, asked, amiss) is None:
        # A quoted Stop must never cancel the job or release a command from inside the quote.
        return "" if is_stop(tongue.outside_quotes(text)) else None
    if is_stop(text) or is_stop(besides(text)) or (plain := calm(text)) != text and taken_back(plain, doing, asked, amiss) == "":
        return ""
    if not asked and (HERMES_STOP.fullmatch(text.strip()) or T3_STOP.fullmatch(text.strip())):
        return None  # A pause in "Stop, Hermes in T3 Code" does not release a second command.
    text = breathless(steady(text)) if len(text) < 500 else text
    whole = " ".join(clean(tongue.en(text))) if len(text) < 200 else ""
    if HOLDS.match(whole) or WRONG_STOP.match(whole) or not asked and (MOMENT.match(whole) and (tongue.code == "en" or WAITS.match(tongue.plain(text))) or PANIC.match(whole) and not tongue.fine(text) or "?" not in text and SPARES.match(whole) or "?" not in text[:-1] and same_work(whole, doing)):
        return ""
    joint = r"and|then" if tongue.code == "en" else tongue.known(tongue.code).join.pattern
    looked = 0
    for m in re.finditer(rf"[.!?,;:\u2026\u2014]+\s+|\s+(?:{joint})\s+|$", text, re.I):
        joined = m[0].strip().isalpha()
        new, looked = joined or clean(text[looked:m.start()]), looked if joined else m.end()
        if not new:
            continue                            # ". . . ." says nothing new, and every look takes all the words again
        front, rest = clean(text[:m.start()]), text[m.end():]
        said = " ".join(front)
        if len(front) > 10:
            break
        thing, word = FORGETS.match(said), front[-1] if front else ""
        if not joined and rest and not amiss and (blames(said) or AMISS.match(said) or FED_UP.match(said) or tongue.amiss(text[:m.start()], m[0]) or word == "don't" and m[0].strip() in ("!", ".")) and (again := taken_back(rest, doing, asked, True)) is not None:
            return again
        if joined and (word in ("cancel", "abort") or (word == "stop" or len(front) == 1) and not has_order(rest) and not has_order(rest, AFTER_STOP) and mode(rest) != "hush" and not LISTENS.match(" ".join(clean(rest)))) or word in ("stop", "cancel", "abort") and PIECE.match(" ".join(clean(rest))):
            continue                            # "cancel and refund it", "stop and think", and "Stop . the music", as the voice service writes it
        if joined and re.search(r"\bstop (?:right )?(?:there|here)$", said):
            continue                            # "stop there and pick up Ben" is about a place
        if is_stop(text[:m.start()]) and front[-2:] != ["hold", "on"] or not asked and (DROPS.match(said) or thing and set(thing[1].split()) <= set(clean(doing))):
            rest = re.sub(r"(?i)^(?:(?:and|then|so|just|instead)\b[\s,]*)+", "", rest)
            rest = "" if set(clean(rest)) <= FILLER | {"sorry", "my", "bad", "mistake"} or ASIDE.match(" ".join(clean(rest))) or LISTENS.match(" ".join(clean(rest))) or BESIDES.match(" ".join(clean(rest))) else rest          # "can you stop that, please"
            if ONWARD.match(" ".join(clean(rest))):
                return None
            again = taken_back(rest, doing, asked, amiss) if len(rest) < 200 else None        # "stop, stop, stop"
            if again is not None:
                return again
            return rest if re.search(rf"(?i)\b{WRITES}", rest) else re.sub(r"(?i)[\s,]++instead(?=\W*$)", "", rest)
    *front, end = [x for x in re.split(r"(?<=[.!?\u2026])\s+", text.strip()) if clean(x)] if whole else [""]
    before = " ".join(front)
    if front and len(clean(before)) <= 10 and is_stop(end) and not has_order(before, PLAINEST) and not re.search(rf"(?i)\b{WRITES}", before) and not STORY.match(" ".join(clean(front[-1]))) and not any(trails(x, True) for x in front):
        return ""                               # "I don't like this at all. Stop!"
    m = not asked and len(text) < 500 and RATHER.match(" ".join(clean(text)))
    rest = re.sub(r"(?i)[\s,]++instead(?=\W*$)", "", tail(text, len(clean(text)) - len(m[1].split()))) if m else ""
    return rest if has_order(rest) else None


# Lexical roles, not utterance templates: a negated parameter adds a constraint;
# a negated operation or rejected object may withdraw the running request.
_DOUBT = {
    "en": (r"no(?: more)?|not|don't|dont|do not|never", r"enough|end|finish|leave|abandon|cease|quit|halt",
           r"forget|omit|miss|mind", r"stop|cancel|pause|quit|halt",
           r"spaces?|underscores?|hyphens?|capitals?|punctuation|bold|italics?|commas?|attachment|format|filename|extensions?"),
    "de": (r"nein|nicht|kein(?:e|en|er)?", r"genug|beende|ende|lass|lassen|aufhoren|abbrechen",
           r"vergiss|vergessen|auslassen", r"stoppen|aufhoren|abbrechen|anhalten",
           r"leerzeichen|unterstriche|bindestriche|grossbuchstaben|satzzeichen|fett|kursiv|kommas|anhang|format|dateiname"),
    "es": (r"no|sin|nunca", r"basta|termina|acaba|deja|dejalo|abandona|suficiente",
           r"olvides|olvidar|omitas", r"pares|parar|detengas|canceles",
           r"espacios?|guiones|mayusculas|puntuacion|negrita|cursiva|comas|adjunto|formato|nombre"),
    "fr": (r"non|ne|n'|pas|sans|plus", r"assez|termine|finis|laisse|abandonne|cesse",
           r"oublie|oubliez|oublier|omettre", r"arrete|arretez|arreter|annule",
           r"espaces?|tirets|majuscules|ponctuation|gras|italique|virgules|piece|format|nom"),
    "pt": (r"nao|sem|nunca", r"chega|basta|termina|acaba|deixa|abandona|encerra",
           r"esquece|esqueca|esquecer|omita", r"pares|parar|pare|cancele",
           r"espacos?|tracos|maiusculas|pontuacao|negrito|italico|virgulas|anexo|formato|nome"),
    "it": (r"no|non|senza|mai", r"basta|finisci|termina|lascia|abbandona|cessa",
           r"dimenticare|dimentica|omettere", r"fermarti|fermare|fermati|smettere|interrompere",
           r"spazi|trattini|maiuscole|punteggiatura|grassetto|corsivo|virgole|allegato|formato|nome"),
}


_DOUBT_WANT = dict(en=r"i (?:want|need|would like) (?:you )?to",
                   de=r"ich (?:will|mochte) dass du",
                   es=r"(?:yo )?quiero que",
                   fr=r"je (?:veux|voudrais) que tu",
                   pt=r"(?:eu )?quero que",
                   it=r"(?:io )?voglio che")
_DOUBT_KEEP = dict(en=r"unchanged|as is|the same", de=r"unverandert|gleich|wie bisher",
                   es=r"sin cambios|igual", fr=r"inchange|tel quel|telle quelle",
                   pt=r"sem alteracoes|igual", it=r"invariato|invariata|come prima")
_DOUBT_ENDING = dict(en=r"stop|cancel", de=r"beendest|stoppst|aufhorst",
                     es=r"dejes|termines|detengas|pares",
                     fr=r"cesses|termines|arretes",
                     pt=r"termines|pares|deixes",
                     it=r"termini|interrompi|smetti")

def stop_doubt(text):
    """A short owner interruption worth holding, but never permission to act."""
    if len(text) > 180 or tongue.QUOTATION.search(text):
        return False
    said = stop_text(text).replace("’", "'")
    if not said or len(said.split()) > 18:
        return False
    lang = tongue.code if tongue.code in _DOUBT else "en"
    no, end, remember, protect, parameter = _DOUBT[lang]
    said = re.sub(r"^(?:(?:please|just|actually|bitte|por favor|per favore|s'il te plait|s'il vous plait)\s+)+", "", said)
    want = re.match(rf"^(?:{_DOUBT_WANT[lang]})\s+", said)
    if want:
        said = said[want.end():]
    # A reminder and a refusal to stop both preserve the job, in either word order.
    if re.search(rf"\b(?:{remember})\b", said):
        return False
    if re.search(rf"\b(?:{no})\s*(?:to\s+)?(?:{protect})\b", said):
        return False
    if re.match(r"^(?:leave|lass|lassen|deja|dejes|laisse|deixa|deixes|lascia)\b", said) and re.search(rf"\b(?:{_DOUBT_KEEP[lang]})\b", said):
        return False
    if want and re.search(rf"\b(?:{end}|{_STOP_VERBS[lang]}|{_DOUBT_ENDING[lang]})\b", said):
        return True
    if re.match(rf"^(?:{end})\b", said):
        return True
    negative = re.match(rf"^(?:{no})(?:\s+|(?<=')|$)", said)
    if not negative:
        return False
    rest = said[negative.end():]
    # A comma separates a discourse correction from its positive imperative.
    # The existing order grammar excludes negated commands and rejected objects.
    if lang == "en" and re.match(r"(?i)^\s*no\s*,", text) and has_order(rest):
        return False
    partitive = r"(?:(?:de|du|des)\s+|d')?" if lang == "fr" else ""
    if re.match(rf"^{partitive}(?:{parameter})\b", rest):
        return False
    # Describing a parameter is different from withdrawing an operation:
    # "not in capitals" / "no spaces in ..." never needs a stop question.
    if re.match(r"^(?:in|with|en|con|dans|avec|em|com|im|mit|nel)\b", rest):
        return False
    return True


# "Don't save it", "nicht senden", "ne le supprime pas": what the step at hand must not do. An object of its own ("don't delete the second row") says more than that, so only the brain can tell.
_BAR_VERBS = dict(
    en=dict(save=r"save|store", send=r"send|post|submit|publish|share|reply|mail|email|tweet", delete=r"delete|remove|erase|trash|discard|wipe"),
    de=dict(save=r"(?:ab|zwischen)?speicher(?:e|n)?|sicher(?:e|n)", send=r"(?:ab|ver|zu)?(?:sende|schicke?)n?|poste?n?|veroffentlichen?|teilen?|antworten?", delete=r"losche?n?|entfernen?|verwerfen?|wegwerfen"),
    es=dict(save=r"guard(?:es?|en|ar)", send=r"envi(?:es?|en|ar)|mand(?:es?|en|ar)|publi(?:ques?|car)|compart(?:as?|ir)|respond(?:as?|er)", delete=r"borr(?:es?|en|ar)|elimin(?:es?|en|ar)|suprim(?:as?|ir)"),
    fr=dict(save=r"enregistre[rsz]?|sauvegarde[rsz]?", send=r"envoies?|envoye[rz]|postes?|poste[rz]|publie[rsz]?|partage[rsz]?|transmets", delete=r"supprime[rsz]?|efface[rsz]?|jette[sz]?"),
    pt=dict(save=r"salv(?:es?|a|ar)|guard(?:es?|a|ar)|grav(?:es?|a|ar)", send=r"envi(?:es?|a|ar)|mand(?:es?|a|ar)|publi(?:ques?|ca|car)|post(?:es?|a|ar)|(?:com)?partilh(?:es?|a|ar)|respond(?:as?|er)",
            delete=r"apag(?:ues?|a|ar)|exclu(?:as?|i|ir)|delet(?:es?|a|ar)|elimin(?:es?|a|ar)|remov(?:as?|e|er)"),
    it=dict(save=r"salvare?|salva", send=r"inviare?|mandare?|spedire?|pubblicare?|condividere?|postare?|rispondere?", delete=r"eliminare?|cancellare?|rimuovere?"))
_BAR_THING = dict(
    en=r"it|that|this|them|those|these|anything|(?:the|this|that|my) (?:file|document|changes|message|mail|email|text|post|reply|draft|letter|note|picture|page|form|button)",
    de=r"das|es|sie|ihn|dies|diese[ns]?|nichts|(?:die|das|den|diese[ns]?) (?:datei|dokument|anderungen|nachricht|mail|text|beitrag|antwort|entwurf|brief|notiz|bild|seite|formular)",
    es=r"eso|esto|(?:el|la|los|este|esta) (?:archivo|documento|cambios|mensaje|correo|texto|respuesta|borrador|carta|nota|imagen|pagina|formulario)",
    fr=r"ca|cela|(?:(?:le|la|les|ce|cette) |l')(?:fichier|document|modifications|message|mail|texte|reponse|brouillon|lettre|note|image|page|formulaire)",
    pt=r"isso|isto|(?:o|a|os|as|este|esta|esse|essa) (?:arquivo|ficheiro|documento|alteracoes|mensagem|e-?mail|texto|resposta|rascunho|carta|nota|imagem|pagina|formulario)",
    it=r"questo|quello|(?:(?:il|la|le|i|questo|questa) )(?:file|documento|modifiche|messaggio|mail|testo|risposta|bozza|lettera|nota|immagine|pagina|modulo)")
_BAR_TAIL = dict(en=r"yet|now|please|for now|just|right now|after all|though|at all|off|out", de=r"bitte|noch|jetzt|doch|ab|weg|erstmal", es=r"todavia|aun|ahora|por favor",
                 fr=r"encore|maintenant|tout de suite|s'il te plait|s'il vous plait", pt=r"ainda|agora|por favor", it=r"ancora|adesso|ora|per favore")
_BAR_FILL = dict(en=r"hold (?:on|it)|hang on|um|uh|oh|okay|ok|hey|wait|well|no|but|and|so|please|just|actually|stop", de=r"ah|oh|okay|ok|halt|warte|nein|aber|und|bitte|doch", es=r"oh|ok|vale|espera|no|pero|y|por favor|mejor",
                 fr=r"oh|ok|attends|attendez|non|mais|et|s'il te plait|s'il vous plait|surtout", pt=r"oh|ok|espera|nao|mas|e|por favor", it=r"oh|ok|aspetta|no|ma|e|per favore")


def _barred(lang, verb):
    thing, tail = _BAR_THING[lang], _BAR_TAIL[lang]
    end = rf"(?: (?:{tail}))*"
    if lang == "en":
        doing = dict(save="saving|storing", send="sending|posting|submitting|publishing|sharing|replying", delete="deleting|removing|erasing")[verb]
        verb = _BAR_VERBS[lang][verb]
        return rf"(?:don't|dont|do not|never)(?: you)?(?: (?:ever|just|even))?(?: (?:press|click|hit|tap)(?: on)?(?: the)?)? (?:{verb})(?: (?:{thing}))?{end}|(?:no|without) (?:{doing})(?: (?:{thing}))?{end}"
    verb = _BAR_VERBS[lang][verb]
    if lang == "de":
        some = r"(?:(?:bitte|noch|jetzt|doch|auf|mir) )*"
        return rf"(?:(?:{thing}) )?{some}(?:nicht|nichts) {some}(?:{verb})(?: (?:drucken|klicken))?{end}|(?:{verb})(?: sie)?(?: (?:{thing}))? {some}nicht{end}"
    if lang == "fr":
        him = r"(?:(?:me |te )?(?:les? |la |l'|lui )?)?"
        return rf"(?:ne |n')?{him}(?:{verb})(?:[- ]?(?:les?|la))? pas(?: (?:{tail}))*(?: (?:{thing}))?{end}|(?:ne )?pas {him}(?:{verb})(?: (?:{thing}))?{end}|n'appuie[sz]? pas sur (?:{verb})"
    no = dict(es="no", pt="nao", it="non")[lang]
    him = r"(?:(?:me |te |se |le )?(?:l[oaeis]s? |os? |as? )?)?"
    press = dict(es=r"(?:le des a|pulses|presiones|hagas clic en) ", pt=r"(?:aperte|clique)(?: em)? ", it=r"(?:premere|cliccare)(?: su)? ")[lang]
    return rf"{no} (?:{tail} )?{him}(?:{press})?(?:{verb})(?:-?(?:l?[oa]s?|l[ie]))?(?: (?:{thing}))?{end}"


_BARS = {lang: {kind: re.compile(_barred(lang, kind)) for kind in kinds} for lang, kinds in _BAR_VERBS.items()}
_BAR_WANT = {lang: {kind: re.compile(rf"\b(?:{verb})(?:-?(?:l?[oa]s?|l[ie]))?\b" + dict(es="|" + dict(save=r"\bguarda\w*", send=r"\b(?:envia|manda|publica|comparte)\w*", delete=r"\b(?:borra|elimina)\w*")[kind],
                                                                          it="|" + dict(save=r"\bsalva\w*", send=r"\b(?:invia|manda|spedisci|pubblica)\w*", delete=r"\b(?:elimina|cancella|rimuovi)\w*")[kind]).get(lang, ""))
                    for kind, verb in kinds.items()} for lang, kinds in _BAR_VERBS.items()}


def _bar_parts(text, lang):
    """Each part of it that says something. The last "no" of "no, no lo guardes" belongs to the verb, so it comes with each beginning."""
    for part in re.split(r"[.!?;,:\n]+(?:\s+|$)", text):
        said = " ".join(re.sub(r"[^\w' -]", " ", stop_text(part).replace("\u2019", "'")).split())
        ways = [said]
        while m := re.match(rf"(?:{_BAR_FILL[lang]})(?: |$)", ways[-1]):
            ways.append(ways[-1][m.end():])
        if ways[-1]:
            yield said, ways


def leaves_out(text):
    """Does it begin with something that is not to be done, also with more behind it: "don't save it in Documents"? That says how to go on, so it is no reason to ask whether to stop."""
    lang = tongue.code if tongue.code in _BARS else "en"
    first = next(_bar_parts(text, lang), None)
    return bool(first) and any(re.match(rf"(?:{rule.pattern})(?!\w)", w) for rule in _BARS[lang].values() for w in first[1]) or bool(DONT.match(" ".join(clean(text))))


# A refusal about this message, not a general stop and not a different
# message identified by author, recipient or subject.
_NAMED_MESSAGE = r"(?:the|my|that|this) (?:current )?(?:e-?mail|mail|message|reply|draft)"
_MESSAGE = rf"(?:it|{_NAMED_MESSAGE})"
_HOLD_SEND = re.compile(
    rf"(?:(?:please|no|stop|wait|quick|urgent|emergency|immediately|right now) )*"
    rf"(?:(?:don'?t|do not|refuse to) (?:send {_MESSAGE}|let {_MESSAGE} (?:send|go out))"
    rf"|(?:hold off on|stop|cancel) sending {_MESSAGE}"
    rf"|(?:keep|prevent|stop|block) {_MESSAGE} from (?:going out|sending|being sent)"
    rf"|i (?:don'?t|do not) want {_MESSAGE} to (?:go out|be sent)"
    rf"|(?:stop|halt|block) {_NAMED_MESSAGE}(?: this can'?t go out)?"
    rf"|i (?:need|want) {_MESSAGE} stopped(?: before it sends)?)"
    rf"(?: now| right now| immediately| yet| please| it'?s urgent| this is urgent| keep {_MESSAGE} in drafts)*")


def forbids(text):
    """"Don't save it. Send it instead.": the kinds of steps (save, send, delete) that he takes out of what is being done, the kinds he orders beside that, and whether he says nothing else at all."""
    if len(text) > 180 or tongue.QUOTATION.search(text):
        return set(), set(), False
    lang = tongue.code if tongue.code in _BARS else "en"
    if lang == "en" and not text.rstrip().endswith("?") and _HOLD_SEND.fullmatch(" ".join(clean(text))):
        return {"send"}, set(), True
    out, wants, only, begun = set(), set(), True, False
    for said, ways in _bar_parts(text, lang):
        kinds = {kind for kind, rule in _BARS[lang].items() if any(rule.fullmatch(w) for w in ways)}
        if kinds:
            out |= kinds
        elif not begun:
            return set(), {kind for kind, rule in _BAR_WANT[lang].items() if "?" not in text and len(said.split()) < 9 and rule.search(said)} if not _BAR_NOT.search(stop_text(text)) else set(), False
        else:
            only = False
            wants |= set() if _BAR_NOT.search(said) else {kind for kind, rule in _BAR_WANT[lang].items() if rule.search(said)}
        begun = True
    return out, wants, only and bool(out)


_BAR_NOT = re.compile(r"\b(?:not|don't|dont|never|without|nicht|nie|kein\w*|no|sin|ne|pas|sans|nao|sem|non|senza)\b|\bn'")


def doubt_continue(text):
    """Only an explicit continuation releases the doubt owner, never an approval."""
    said = stop_text(text)
    no = r"no|nein|non|nao"
    go = dict(en=r"go on|continue|keep going|carry on",
              de=r"weiter|mach weiter|weiter machen",
              es=r"sigue|continua|seguir",
              fr=r"continue|continuez|poursuis",
              pt=r"continua|continue|pode continuar",
              it=r"continua|prosegui")
    return bool(re.fullmatch(rf"(?:(?:{no})\s+)?(?:{go.get(tongue.code, go['en'])})(?:\s+(?:please|bitte|por favor|per favore))?", said))


_NO_ALONE = {"no", "nope", "nah", "nein", "n\u00f6", "nee", "non", "n\u00e3o", "nao"}


def plain_no(text):
    """"No.", and nothing with it that says what not."""
    said = re.findall(r"\w+", text.lower())
    return bool(said) and len(said) < 5 and _NO_ALONE.issuperset(said)


def stops_all(text):
    """Not only the job on the PC, also who works on beside it: "stop, everybody". Whatever stands behind what he takes back is not looked at."""
    rest, said = called_off(text), clean(text)
    return rest is not None and bool(re.search(r"\b(?:stop|cancel) (?:everything|everybody|everyone|all(?! (?:right|that|this))|it all)\b|\b(?:everybody|everyone) (?:(?:please|just|now) )*stop\b", " ".join(said[:len(said) - len(clean(rest))])))


def quotes(text):
    """"Write to Sam that": what comes next is part of a message, whatever it says."""
    return trails(text) and bool(re.search(rf"(?i)\b{WRITES}", text))


# A new sentence that is still about the one before it: "and make it urgent", "no, make that five", "send it".
ABOUT_IT = re.compile(r"^(?:(?:um|uh|oh|please|just|actually) )*(?:(?:and|or|but|with|for|to|no|not|wait|sorry|oops|whoops|actually|instead|except|i meant?|make it|make that)\b|(?!is\b|was\b|does\b|did\b)\w+ (?:it|that|them|those)\b)")


# What is not to be done belongs to what is being done: "don't save it", "but please do not press send". "Don't worry", "don't forget the milk" and what he wants kept to from now on ("don't look at this site") do not
DONT = re.compile(r"(?:(?:um|uh|oh|okay|ok|hey|wait|well|no|but|and|so|please|just|actually|(?:hold|hang) on(?: a (?:second|sec|moment|minute))?) )*(?:don't|dont|do not) (?!.*\b(?:(?:when|whenever|if) i|from now on|any ?more|ever|yourself|with windows)\b)"
                  r"(?!(?:you|we|they|i|he|she|worry|mind|bother|forget|know|think|even|care|ask|be|stop|panic|sweat|laugh|talk|disturb|get me wrong|do (?:it|that|this)$|look|listen|watch|track|remember|limit|read|check my|(?:tell|let) (?:me|us)|(?:un)?mute)\b)\w")


# "Actually, never mind the last part": less of the same request. As one of its own it would come once all of it is done
LESS = re.compile(rf"^(?:{HEDGE})*(?:never ?mind|forget) (?:about )?(?:the|that|this|my) (?!.*\b(?:stop|cancel|abort)\b)\S+(?: \S+){{0,3}}$")


# "Replace the mugs with plates", "no, use plates instead of mugs". It is an order like any other, so only the request before it tells whether it changes that one, see swaps()
_CUE = r"\W*+(?:(?:um|uh|oh|okay|ok|hey|no|nope|nah|wait|sorry|well|actually|please|just|and|but)\W+)*"          # \W*+ in one go: what follows starts with words, so giving noise back is never a way in, and on a line of blanks the two of them would try every split of it
_THING = r"(?:the |a |an |my |some |those |these )?"
_SWAP = [re.compile(rf"(?i){_CUE}{x}(?:\W+(?:please|thanks|thank you|instead))*\W*") for x in (
    rf"(?:replace|swap|exchange) {_THING}(?P<old>[^,.;!?]+?) (?:with|for|by) {_THING}(?P<new>[^,.;!?]+?)",
    rf"(?:(?:use|take|do|get|pick|make it) )?{_THING}(?P<new>[^,.;!?]+?) instead of {_THING}(?P<old>[^,.;!?]+?)")]
# "Put them in Backup, not Archive", "that should be settings.py, not config.py", "not c, take e.txt", "nicht David, sondern Daniel"
_AT = r"(?:it['’]?s|that['’]?s|ist|in(?:to)?|on(?:to)?|to|at|for|with|from|be|is|use|take|make (?:it|that|them)|make|name|word|an|auf|für|nimm|mach|heißen|sein) "
_THE = r"(?:(?:the|a|an|my|der|die|das|den|dem) )?"
_RATHER = [re.compile(rf"(?i){_CUE}{x}\W*") for x in (
    rf"(?:[^,;!?]*(?<!\w){_AT})?{_THE}(?P<new>[^\s,;!?]+(?: [^\s,;!?]+)?),? (?:and |und )?(?:not|nicht) (?:{_AT})?{_THE}(?P<old>[^\s,;!?]+(?: [^\s,;!?]+)?)",
    rf"(?:not|nicht) (?:{_AT})?{_THE}(?P<old>[^\s,;!?]+(?: [^\s,;!?]+)?), (?:(?:but|sondern) )?(?:[^,;!?]*(?<!\w){_AT})?{_THE}(?P<new>[^\s,;!?]+(?: [^\s,;!?]+)?)")]


def uncued(text):
    """"No, wait, the blue one" without what stands in front of it."""
    return re.sub(rf"(?i)^{_CUE}", "", text)


def swaps(first, second):
    """What these words exchange in the request before them, as it stands there, and what for: ("mugs", "plates"). Nothing if that request does not have it."""
    said = " ".join(second.split())
    if len(said) > 120 or tongue.QUOTATION.search(said):
        return None
    m = next((m for rule in (*_SWAP, *_RATHER) if (m := rule.fullmatch(said))), None)
    if not m or len(m["new"].split()) > 5 or m["old"].casefold() in ("it", "that", "this", "them", "one"):
        return None
    old, new = m["old"].rstrip("."), m["new"].rstrip(".")
    had = re.findall(rf"(?i)(?<!\w){re.escape(old)}{'' if '.' in old else '(?:[.][a-z][a-z0-9]{1,4}(?![a-z0-9]))?'}(?!\w)", first)          # "c" is c.txt, if that is what he had said
    return (had[-1], new) if had else None


_IDLE = re.compile(r"(?:(?:just|please|oh|okay|ok|and|hey|well) )*(?:(?:make it|be) (?:quick|fast|snappy)|hurry(?: up)?|as (?:fast|quick) as you can|take your time|the other (?:day|night|week|month|morning|evening|time)|"
                   r"(?:the|a|that|this|my) (?:bus|train|tram|truck|pit|rest|full|coffee|gas) stop)(?: (?:please|thanks|thank you|now|man))*")
_WAITS = re.compile(r"(?:(?:um|uh|oh|okay|ok|hey|no|please|just|actually|sorry|can you|could you) )*(?:(?:wait|pause|hold on|hang on|hold it)(?: (?:it|there|here|now|(?:for )?(?:a|one) (?:second|sec|moment|minute)))?|(?:one|just a|give me a) (?:second|sec|moment|minute))(?: (?:please|wait))*")
_RESUMES = re.compile(r"(?:(?:um|uh|oh|okay|ok|now|yes|please|you can|let's) )*(?:go on|go ahead|continue|resume|unpause|carry on|keep going|proceed)(?: (?:please|now|then))*")
_ADDS = re.compile(r"(?:(?:um|uh|oh|okay|ok) )*(?:(?:and|then|also|plus|afterwards|after that) )+")


def idle(first, second):
    """Said while a job runs, and nothing about it: "thanks", "the other day", "the bus stop", "make it quick". If the request before it is not whole yet ("write to Sam that"), or speaks of the same, it can be the rest of it."""
    said = " ".join(clean(second))
    return not said or (is_nod(second) or is_um(second) or bool(_IDLE.fullmatch(said))) and settles(first) < 1.8 and not quotes(first) and not about(first) & about(second)


def waits(text):
    """"Wait", "pause", "hang on a second", and nothing else: what runs is to stand still until he says more."""
    return bool(_WAITS.fullmatch(" ".join(clean(text))))


def resumes(text):
    return bool(_RESUMES.fullmatch(" ".join(clean(text))))


def only_adds(text):
    """"And then mail Tom": one thing more, and nothing about what is being done. Anything in doubt is a change."""
    said = " ".join(clean(text))
    m = _ADDS.match(said)
    return bool(m and has_order(said[m.end():]) and not re.search(r"\b(?:it|that|this|them|those|these|ones?|instead|not|no|don't|dont|without|except|only)\b", said))


def goes_on(first, second):
    """He was silent for a second or two in between. Is the second part more of the same request? Not if it stands by itself: another order, a question, an answer, or what a listener says."""
    if swaps(first, second):
        return True
    said = " ".join(clean(second))
    dont = "?" not in second and (DONT.match(said) or LESS.match(said))
    kept = dont or len(said.split()) > 2 and re.match(r"(?:(?:but|and|no|wait|actually|please|just) )*(?:don't|dont|not)\b", said)       # "but don't send it": no answer to anything, and the most important half
    if not said or not dont and any(is_stop(" ".join(said.split()[:n])) for n in range(1, 5)) or only_answer(second) and not kept or is_um(second) or is_nod(second) or is_goodbye(second) or mode(second) or only_complaint(second) or blames(second) and called_off(second) is not None:
        return False
    if settles(first) >= 1.8:
        return True                             # "find me a", "the invoice in": whatever comes is the rest of it
    if dont:
        return True                             # also "Don't send it. Save it as a draft."
    if "?" in second or QUESTION.match(re.sub(r"^(?:and|but|so|then|oh) ", "", said)):
        return False
    return bool(ABOUT_IT.match(said)) or not has_order(second)


def corrects(text):
    """"No, the other one", "wait, the blue one", "actually make it five", "don't save it": what is being done is not what he wants. That is about the job that runs, however long ago he asked for it."""
    said = " ".join(clean(text))
    if DONT.match(said):
        return True
    no = re.match(r"(?:(?:um|uh|oh|okay|ok) )*(?!(?:no|not) (?:problem|worries|idea|way|bad|really|yet)\b)(?:no|nope|nah|not|wait|sorry|actually|i meant?) .", said) or tongue.verdict(text) is False and not tongue.only_answer(text)
    return bool(no) and (not has_order(text) or bool(re.search(r"\b(?:it|that|them|those|these|ones?)\b", said)) or any(rule.fullmatch(" ".join(text.split())) for rule in _SWAP))


DOUBLED = re.compile(r"\b(\w[\w']*(?: [\w']+){0,2})(?: \1\b)+")


def is_stop(text):
    """Nothing but a stop. The words that people say for it come first, also those that look like a question: "can we stop?", "what are you doing, stop". Only what is none of them is looked at as grammar."""
    if tongue.QUOTATION.search(text):
        return False
    return said_stop(text) or stop_request(text) == "Stop." and not stop_question(text) or (plain := calm(text)) != text and said_stop(plain)


def said_stop(text):
    text = steadied(steady(text))
    said = " ".join(clean(text))
    if STOP.match(said) or tongue.stops(text):
        return True
    once = DOUBLED.sub(r"\1", re.sub(r"(?<=\w) (?:u[hm]+|er|erm)(?= \w)", "", said)) if len(said) < 80 and any(x in said for x in ("stop", "cancel", "mind", "forget", "abort", "halt")) else said       # "never mind never mind", "can you can you stop", "stop, um, stop it"
    return once != said and (once == "halt" or bool(STOP.match(once)))
