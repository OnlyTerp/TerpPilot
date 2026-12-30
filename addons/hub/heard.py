"""What was said, when it can only mean GitHub. It comes from speech recognition: "poll request", "p r", "forty two"."""
import re

ONES = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())} | dict(oh=0)
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}


def number(text):
    """42 for "42", "#42", "forty two", "four two" and "number 42"; "one twenty three" is 123. None when it is not a number and nothing else."""
    words = re.sub(r"[#,-]", " ", str(text).casefold()).split()
    while words and words[0] in ("number", "hash", "no", "nr"):
        words = words[1:]
    if not words:
        return None
    if all(w.isascii() and w.isdigit() for w in words):
        whole = len(words) == 1 or len(words[0]) <= 3 and all(len(w) == 3 for w in words[1:]) or all(len(w) == 1 for w in words)
        n = int("".join(words)) if whole and sum(map(len, words)) <= 9 else 0
        return n or None
    if len(words) > 1 and all(ONES.get(w, 10) < 10 for w in words):            # digit by digit
        return int("".join(str(ONES[w]) for w in words)) or None if len(words) <= 6 else None
    parts, big, last = [], 0, ""                # "one twenty three": the parts stand beside each other; hundred and thousand close one
    for w in words:
        if w == "and" and last in ("hundred", "thousand"):
            pass
        elif w == "a" and not last:
            parts = [1]
        elif w in ONES and ONES[w] and last in TENS and ONES[w] < 10:
            parts[-1] += ONES[w]
        elif (w in ONES and ONES[w] or w in TENS) and (last in ("", "and", "hundred", "thousand") or len(parts) == 1 and not big and parts[0] < 100):
            parts.append(ONES.get(w) or TENS[w])
        elif w == "hundred" and parts and parts[-1] < 100 and last not in ("hundred", "and", "thousand"):
            parts[-1] *= 100
        elif w == "thousand" and parts and not big and last not in ("and", "thousand"):
            big, parts = 1000 * sum(parts), []
        else:
            return None
        last = w
    if last == "and" or last == "a":
        return None
    beside = len(parts) == 2 and parts[0] < 100
    if beside and not 10 <= parts[1] < 100:
        return None
    return big + (parts[0] * 100 + parts[1] if beside else sum(parts)) or None


PR = r"(?:(?:pull|poll|pool|full) requests?|p ?rs?)"
ONE = rf"{PR} ((?:number |hash )?[a-z0-9 ]{{1,40}})"
THAT = rf"(?:the|this|that|my) {PR}"
ON = rf"(?: (?:on|in|of|for|from) (?:{ONE}|{THAT}))?"
CHECKS = r"(?:checks|c ?i|pipeline|ci checks|github checks|github actions)"
RULES = [(re.compile(p), s) for p, s in (
    (rf"(?:is|does) {ONE} (?:look )?(?:safe|risky|ready|ok|okay)(?: to merge)?|what (?:did|does) {ONE} (?:do|change)|(?:review|explain) {ONE}", dict(act="review")),
    (rf"(?:show me|jump to|open) the (?:risky|riskiest) (?:part|bit|line|section) (?:in|of) {ONE}", dict(act="review", jump=True)),
    (rf"(?:(?:are|is) there |do i have |have i got |what |which )?(?:any |the |my )?(?:open |new )?{PR}(?: are| is)? (?:waiting(?: (?:for|on) (?:me|my review))?|(?:for me )?to review|that need my review|i (?:need|have) to review)", dict(act="waiting")),
    (rf"(?:show me |list |what are |how are |read me )?my (?:own )?open {PR}", dict(act="mine")),
    (rf"(?:what(?:'s| is)|show me what is|is anything|is there anything) assigned to me (?:on|in) (?:github|git hub)", dict(act="assigned")),
    (r"(?:which|what) issues are assigned to me(?: (?:on|in) (?:github|git hub))?", dict(act="assigned", kind="issue")),
    (rf"(?:which|what) {PR} are assigned to me(?: (?:on|in) (?:github|git hub))?", dict(act="assigned", kind="pr")),
    (r"is (?:my|the) (?:build|ci|c i|pipeline) (?:green|red)(?: yet| again)?|(?:did|have) (?:my|the) (?:(?:github |ci |c i )?checks (?:pass|passed)|(?:github |ci |c i )checks gone through)(?: yet)?|is (?:ci|c i) (?:green|red|passing|done)(?: yet)?", dict(act="checks", mine=True)),
    (rf"(?:are|did|have) (?:my |the |all |all the )?(?:(?:ci |github )?checks (?:green|red|pass|passed|passing)(?: yet)?{ON}|(?:ci |github )checks (?:done|through|ok)(?: yet)?{ON}|checks (?:done|through|ok)(?: yet)? (?:on|in|of|for|from) (?:{ONE}|{THAT}))|(?:how are|what about) the checks (?:on|of|for) (?:{ONE}|{THAT})|is (?:{ONE}|{THAT}) green(?: yet)?", dict(act="checks")),
    (rf"why (?:did|do|are|is|have) (?:my |the )?(?:(?:ci |github )?{CHECKS} (?:fail|failed|failing|red|broken){ON}|(?:(?:ci |github )check (?:fail|failed|failing){ON}|check (?:fail|failed|failing) (?:on|in|of|for|from) (?:{ONE}|{THAT})))|why (?:is|did) (?:{ONE}|{THAT}) (?:red|fail|failing)|(?:what|which checks?) failed (?:in ci|in c i|on github|on (?:{ONE}|{THAT}))", dict(act="why")),
    (rf"what(?:'s| is| has) (?:new|happening|going on|happened|changed) (?:in|on|with) (?:{ONE}|{THAT})|(?:tell me about|how is|what is|what's|summari[sz]e|read me|what about) {ONE}", dict(act="show")),
    (rf"(?:read(?: me)?|what are|show me|tell me) (?:the |all the |all )?(?:code review comments{ON}|reviews? comments (?:on|in|of|for|from) (?:{ONE}|{THAT}))|(?:read(?: me)?|what are) the reviews? (?:on|of|for|from) (?:{ONE}|{THAT})|what did (?:the )?reviewers? (?:say|write) (?:on|in|of|for|from|about) (?:{ONE}|{THAT})", dict(act="reviews")),
    (rf"approve (?:{ONE}|{THAT})", dict(act="approve")),
    (rf"merge (?:{ONE}|{THAT})", dict(act="merge")),
    (rf"(?:re ?run|run|restart|retry)(?: all)?(?: the| my)? failed (?:ci |github )?(?:checks?|jobs)(?: again)?{ON}", dict(act="rerun")),
    (rf"open {ONE}(?: (?:in (?:the|my) browser|on github))?", dict(act="open")),
    (r"(?:make|open|create|start) (?:a|the|me a) (?:new )?(?:pull|poll|pool|full) request (?:from|for|out of|with) (?:this|my|the current) branch", dict(act="create")))]
HINT = re.compile(r"request|assigned|\bp ?rs?\b|check|\bbuild\b|\bc ?i\b|pipeline|review|failed")

# The same in the words of somebody at work. Many of them mean something only while GitHub or his code is in front, or right after he heard about it.
# needs: "" always, "code" an editor, a terminal or GitHub in front, "pr" and "issue" one of those in front or just told, "both" either, "red" he just heard why something failed, "draft" a release that he just drafted.
BUILD = r"(?:(?:the|my|our|this) )?(?:github )?(?:build|c ?i|pipeline|actions|main|main branch)(?: here)?"
DEPLOY = r"(?:(?:the|my|our|this|last|latest|newest) )*(?:deploy|deployment|deploys)"
REPO = r"(?:(?:on|in|with|at) )?(?:the|my|this|our) (?:repo|repository|github)(?: here)?"
AWAY = r"(?: (?:while i was (?:gone|away|out|asleep|sleeping)|since (?P<since>yesterday|this morning|last week|i left|last time)|(?P<when>today|this week|overnight|lately)))?"
AGAIN = r"(?: (?:again|now|yet|already|here|right now|this time|all of a sudden))?"
SITE = r"(?:my|our|the) (?:site|website|web ?site|web app|webpage|landing page|homepage)"
VERSION = r"(?:(?:version|release|number|v) )*(?P<version>(?:v ?)?[0-9a-z]+(?:(?: point | dot |\.| )[0-9a-z]+){0,3})"
PRS = r"(?:pull requests|prs|p rs|p r s)"


def rule_of(text):
    """A rule in which the same part can stand more than once: each gets a number behind its name."""
    count = [0]

    def number_it(m):
        count[0] += 1
        return f"(?P<{m[1]}_{count[0]}>"
    return re.compile(re.sub(r"\(\?P<(\w+)>", number_it, text))


PATCH = rf"(?:{THAT}|it|this|that|this one|that one|these changes|the changes|the diff|this diff|this patch)"
RISK = r"(?:risk(?:s|y|ier|iest)?|dangerous|sketchy|concerning|suspicious|unsafe|critical|problematic|scary)"
SAID = [(rule_of(p), needs, s) for p, needs, s in (
    (rf"(?:show(?: me)?|open|jump(?: me)? to|take me to|go to|point me (?:to|at)|highlight|find) (?:the |any |a |that |those |most |potentially )*{RISK}(?: (?:part|bit|spot|section|area|line|change|edit|code|hunk|stuff|place|block|file|thing)s?)?(?: (?:of|in|from) {PATCH})?(?: in (?:my |the )?(?:editor|code|vs code))?", "pr", dict(act="review", jump=True)),
    (rf"(?:(?:show|tell) me )?what (?:did|does|has|have|would|will) (?:{PATCH}|they|the agent) (?:just |actually |really )?(?:do|change[ds]?|modify|touch|affect|update|edit|break)|what(?:'s| is|s| has)? (?:been )?(?:changed|different|new|modified|edited|in the diff)(?: here| (?:in|on|with) {PATCH})?|(?:summari[sz]e|explain|review|walk me through|tell me about|give me (?:a|the) (?:summary|overview|rundown) of) {PATCH}", "pr", dict(act="review")),
    (rf"(?:is|are|does|would) {PATCH} (?:look |seem |be )?(?:safe|ready|ok|okay|good|{RISK})(?: (?:to|for) (?:merge|merging|ship|a merge))?|is it (?:safe|okay|ok|risky) to merge(?: {PATCH})?|(?:can|should|could|would) (?:i|we|you) (?:safely )?merge {PATCH}(?: safely)?|(?:is there |do you see |are there )?(?:any(?:thing)?|what(?:'s| is| are|s)(?: the)?) (?:potential )?{RISK}(?: (?:here|(?:in|with|about|to|of|before) (?:merging )?{PATCH}))?|how risky (?:is|are) {PATCH}", "pr", dict(act="review")),
    (rf"why(?:'s| is| are| did| does|s) {BUILD} (?:so |still )?(?:red|broken|broke|failing|not green|not passing|dying|breaking){AGAIN}|(?:what|who) (?:just )?(?:broke|breaks) (?:{BUILD}|in c ?i|on github)|what(?:'s| is|s) (?:wrong|broken|up) (?:with|in) (?:{BUILD}|my checks|the checks)|why(?:'s| is|s) c ?i (?:mad|angry|red|failing|unhappy){AGAIN}", "code", dict(act="why", mine=True)),
    (r"why(?:'s| is|s) (?:it|this|this one|that|that one) (?:red|failing|not green)", "pr", dict(act="why")),
    (rf"why(?:'s| is| did| does|s) {DEPLOY} (?:fail|failed|failing|broken|red|not work|not go through|break|die){AGAIN}|what(?:'s| is|s) wrong with {DEPLOY}|what broke {DEPLOY}", "", dict(act="why", only="deploy")),
    (rf"(?:is|are) {BUILD} (?:green|red|passing|ok|okay|done|through|broken|fine|good){AGAIN}|did {BUILD} (?:pass|go through|go green|finish){AGAIN}|how(?:'s| is) {BUILD}(?: doing| looking)?", "code", dict(act="checks", mine=True)),
    (rf"(?:is|did) (?:it|this one|that one|that) (?:(?:go )?green|pass|passing|still red){AGAIN}", "red", dict(act="checks")), (rf"(?:is|did) (?:it|this|this one|that one|that) (?:(?:go )?green|pass|passing|still red){AGAIN}", "pr", dict(act="checks")),
    (r"(?:run|re ?run|retry|restart|try)(?: just| only)? (?:the )?(?:failed|failing|red|broken) (?:ones|one|checks?|jobs?|builds?)(?: again)?|(?:run|try|start) (?:it|them|that) again|re ?run (?:it|them|that)", "red", dict(act="rerun")),
    (rf"(?:did|has|have) {DEPLOY} (?:go|gone|went|get|got|make it|work|worked|finish|finished|succeed|land|landed)(?: through| out| live| up)?{AGAIN}|(?:is|are) {DEPLOY} (?:done|through|live|out|up|green|ok|okay|finished){AGAIN}|how(?:'s| is|'d| did) {DEPLOY}(?: go| doing| going)?|(?:is|did) (?:it|my (?:change|fix|push)) (?:deployed|live|get deployed|go live){AGAIN}|(?:what|how) (?:happened|about) (?:to|with) {DEPLOY}", "code", dict(act="deploy")),
    (rf"is {SITE} (?:up|down|online|offline|live|working|ok|okay|alive|dead|reachable|still up|still online){AGAIN}(?: or (?:is it )?(?:just )?(?:me|on my end))?|(?:can (?:people|anyone|others) (?:reach|see|open)|check(?: if)?) {SITE}(?: is (?:up|online|working))?", "", dict(act="site")),
    (rf"(?:what(?:'s| is| has|s)?|is there|is|was|did|has|have|tell me|show me)?(?: ?(?:anything|something|stuff|what's|whats|what))?(?: ?(?:new|going on|happening|happened|happen|up|changed|i missed|i miss|did i miss))? {REPO}{AWAY}", "", dict(act="news")),
    (rf"(?:(?:are there|is there|do i have|got|have i got|did i get|did anyone (?:open|file|report)|did (?:some|any)(?:one|body) (?:open|file|report)) )?(?:any|an|a|some) (?:new )?issues?{AWAY}(?: {REPO})?|(?:any )?new issues{AWAY}(?: {REPO})?", "code", dict(act="news", kind="issue")),
    (rf"(?:(?:are there|is there|do i have|got|have i got|did i get|did anyone|did (?:some|any)(?:one|body)) (?:(?:open|send|make|sent|opened) )?(?:me )?(?:any|an|a)|any) (?:new )?(?:pull requests?|prs?|p rs?){AWAY}(?: {REPO})?", "code", dict(act="news", kind="pr")),
    (rf"(?:make|open|create|start|send)(?: me)? (?:a|the) (?:new )?(?:draft )?{PR}(?: (?:from|for|out of|with|of) (?:this|it|that|these changes|my changes|(?:this|my|the) (?:branch|work|code)))?(?: on github)?", "work", dict(act="create")),
    (rf"(?:which|what) {PRS} (?:are|do i have) (?:still )?(?:open|left)(?: {REPO})?|(?:list|show me|read me|what are) (?:the|all|all the) open {PRS}(?: {REPO})?|how many {PRS} (?:are|do i have) open", "code", dict(act="list")),
    (rf"(?:which|what) issues (?:are|do i have) (?:still )?(?:open|left)(?: {REPO})?|(?:list|show me|read me|what are) (?:the|my|all|all the) open issues(?: {REPO})?|how many issues (?:are|do i have) open", "code", dict(act="list", kind="issue")),
    (rf"what(?:'s| is|s) (?:the|my|our) (?:latest|newest|last|current) (?:release|version)(?: {REPO})?|(?:is|did) (?:the|my) new (?:version|release) (?:out|go out)(?: yet)?|which version is out", "code", dict(act="releases")),
    (r"what (?:did|have) (?:i|we) (?:ship|shipped|release|released|get done|got done|merge|merged)(?: (?P<when>today|this week|lately|since yesterday|so far this week|yesterday))?", "code", dict(act="shipped")),
    (rf"(?:review|check|look at|look over|go over|read|take a look at|have a look at) (?:{THAT}|this one|that one)(?: for me)?|(?:is|does|do) (?:{THAT}|this|it|this one|that one) (?:look )?(?:safe|legit|sketchy|shady|harmful|malicious|dangerous|ok|okay|fine|good|risky|do (?:any )?harm|do anything (?:bad|weird|sketchy))(?: to (?:merge|take|accept))?|(?:can|should) i (?:merge|trust|take) (?:{THAT}|this|it|this one|that one)|(?:anything|is there anything) (?:bad|risky|sketchy|weird|wrong) (?:in|with|about) (?:{THAT}|this|it|this one|that one)|review (?:this|it)", "pr", dict(act="review")),
    (rf"what (?:does|do|would) (?:{THAT}|this|it|this one|that one) (?:actually |really |even )?(?:do|change|fix)|what(?:'s| is) (?:{THAT}|this one|this) (?:about|for|doing)|(?:explain|summari[sz]e) (?:{THAT}|this one|this|it)(?: to me)?", "pr", dict(act="review")),
    (r"(?:merge|land) (?:it|this|that|this one|that one)|(?:squash|squash and merge|squash merge)(?: (?:it|this|that|this one|that one))?|ship (?:it|this|this one)", "pr", dict(act="merge")),
    (r"(?:(?:don't|do not) merge (?:it|this|that|this one)(?: yet)?(?: but)? )?(?:(?:just|only) )*approve (?:it|this|that|this one|that one)", "pr", dict(act="approve")),
    (rf"(?:what(?:'s| is|s) (?:he|she|the guy|this guy|this person|this|this one) (?:complaining|crying|talking|on) ?(?:about)?|what (?:does|do) (?:he|she|they|this guy) (?:want|need|say)|what(?:'s| is) (?:the|his|her|their|this) (?:issue|problem|bug)(?: about)?|(?:explain|summari[sz]e|read(?: me)?) (?:this|the) issue|what(?:'s| is) (?:this|the) issue about)", "issue", dict(act="show")),
    (r"(?:read(?: me)?|what are|show me|what do) (?:the |all the |all |his |her |their |new )*(?:comments|replies|answers)(?: say)?|what (?:did|do) (?:they|people|others|he|she) (?:say|write|answer|reply)", "both", dict(act="reviews")),
    (rf"close (?:(?:this|that|the) (?:issue|one|ticket)|it)(?: (?:as|because|since|cause|it's|its|it is))*(?: (?:a|as))* (?:duplicate|dupe|copy|same) (?:of|as) (?:(?:issue|number) )*(?P<of>[a-z0-9 ]{{1,30}})", "issue", dict(act="close", reason="duplicate")),
    (rf"close (?:(?:this|that|the) issue)(?: (?:as|because|since|it's|its|it is) (?:done|fixed|completed|solved|resolved))?", "issue", dict(act="close")),
    (rf"close (?:this|that|the) {PR}", "pr", dict(act="close")), (rf"re ?open (?:(?:this|that|the) (?:issue|{PR})|it)", "both", dict(act="reopen")),
    (rf"(?:write|draft|make|do|prepare|give me|generate)(?: me)? (?:the |some |my |our |new )*release notes(?: for {VERSION})?", "code", dict(act="notes")),
    (rf"(?:make|cut|draft|create|do|prepare)(?: me)? (?:a|the|my|our) (?:new )?release(?: and)?(?: (?:call(?:ed)?(?: it)?|for|named|with|as|number))? {VERSION}|(?:make|cut|draft|create|do|prepare)(?: me)? (?:a|the|my|our) (?:new )?(?:draft )?release", "code", dict(act="notes")),
    (r"(?:publish|release) (?:it|that|this|the draft|the release|that release|the notes)|(?:put|push) (?:it|the release) (?:out|live)|make (?:it|the release) public", "draft", dict(act="publish")),
    (r"(?:give|hand|send|pass|forward) (?:that|this|it|the error|the log|the issue|this issue|that issue)(?: (?:over|off))? to (?P<to>[a-z][a-z0-9 .]{1,30}?)(?: (?:to|so (?:he|she|it|they) can|and let (?:him|it|them)|and have (?:him|it|them)) (?:fix|look at|handle|repair|solve|sort out|deal with)(?: (?:it|that|this|out))?)?|(?:let|have|get) (?P<who>claude|codex|gemini|antigravity|hermes|my agent|the agent|omp)(?: code)? (?:to )?(?:fix|look at|handle|repair|solve) (?:it|that|this)", "hand", dict(act="hand")))]
FIRST = re.compile(r"^(?:(?:yo|ok|okay|so|hey|and|well|alright|dude|bro|man|um|uh|now|cool|nice|great) )+")
MAY = dict(code=lambda front, it: front, work=lambda front, it: front == "code", both=lambda front, it: front in ("pr", "issue") or it in ("pr", "issue"), red=lambda front, it: it == "red", draft=lambda front, it: it == "draft", hand=lambda front, it: front == "issue" or it in ("red", "issue"),
           pr=lambda front, it: front == "pr" or front != "issue" and it == "pr", issue=lambda front, it: front == "issue" or front != "pr" and it == "issue")
SOME = re.compile(r"new|going on|happen|miss|what's up|what is up")
PEOPLE = re.compile(r"(?:him|her|them|me|you|everyone|everybody|the user|sam)\b")


def version(text):
    """"one point four" is "1.4", "v 2 0" is "2.0"."""
    words = re.sub(r"\bv(?= ?\d)|\b(?:version|release)\b", " ", str(text or "").casefold()).replace(".", " point ").replace(" dot ", " point ").split()
    parts = " ".join(words).split(" point ") if "point" in words else words
    out = [number(p) if p not in ("zero", "oh", "0") else 0 for p in parts]
    return ".".join(map(str, out)) if out and len(out) <= 4 and all(x is not None for x in out) else ""


def step(text, front="", it=""):
    """front: "pr", "issue", "github" or "code", what is in front. it: "pr", "issue", "red" or "draft", what he was just told about."""
    if len(text) > 120:
        return None
    if HINT.search(text):
        for rule, does in RULES:
            if m := rule.fullmatch(text):
                said = next(filter(None, m.groups()), None)
                n = number(re.sub(r" (?:in (?:the|my) browser|on github)$", "", said)) if said else None
                return None if said and n is None else dict(do="hub", **does, **(dict(n=n) if n else {}))
    text = FIRST.sub("", text)
    for rule, needs, does in SAID:
        if needs and not MAY[needs](front, it) or not (m := rule.fullmatch(text)):
            continue
        more = {k.rpartition("_")[0]: v for k, v in m.groupdict().items() if v}
        if does["act"] == "news" and "kind" not in does and not SOME.search(text):
            return None                         # "is my repo" is no question
        if "of" in more and not (more.update(of=number(more["of"])) or more["of"]) or "version" in more and not (more.update(version=version(more["version"])) or more["version"]):
            return None
        if "when" in more:
            more["since"] = more.pop("when")
        if who := more.pop("who", more.pop("to", "")):
            if PEOPLE.match(who):
                return None
            more["to"] = who
        if does["act"] == "create" and "draft" in text:
            more["draft"] = True
        if does["act"] == "merge" and "squash" in text:
            more["how"] = "squash"
        return dict(do="hub", **does, **more, **(dict(more=True) if "version" in more or does["act"] in ("news", "notes", "merge", "close", "hand", "review") else {}))
    return None
