"""Short orders that can only mean the editor, once one is in front."""
import re

ONES = {x: n for n, x in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {x: 10 * n for n, x in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
MOST = 9_999_999


def small(parts):
    """Below a hundred: ["forty", "two"], or nothing."""
    if len(parts) == 1:
        return ONES.get(parts[0], TENS.get(parts[0]))
    return TENS[parts[0]] + ONES[parts[1]] if len(parts) == 2 and parts[0] in TENS and 0 < ONES.get(parts[1], 0) < 10 else None


def number(said):
    """"42", "1,204", "forty two", "three hundred and seven", "two thousand forty". Nothing for what can be read two ways, such as "one twenty"."""
    said = " ".join(str(said).casefold().replace("-", " ").split())
    if re.fullmatch(r"\d{1,3}(?:[ ,]\d{3})+|\d{1,7}", said):
        return int(re.sub(r"\D", "", said))
    total, rest = 0, said.split()
    for word, size in (("thousand", 1000), ("hundred", 100)):
        if word in rest:
            at = rest.index(word)
            n = 1 if rest[:at] == ["a"] else small(rest[:at])
            if not n:
                return None
            total, rest = total + n * size, rest[at + 1:]
            rest = rest[1:] if rest[:1] == ["and"] and len(rest) > 1 else rest
            if not rest:
                return total
    n = small(rest)
    return total + n if n is not None and (n or not total) else None


GO = r"(?:go|jump|take me|move|get me) (?:back )?to "
IT = r"(?:this|that|it|these|those|this out|that out|it out|(?:this|that|the) (?:line|code|block|part|function|method|selection)(?: out)?|(?:these|those|the) lines(?: out)?)"
LINE = r"(?:this|that|the|the current) line"
IN = r"(?: (?:in|of) (?:the|my) (?:editor|code|ide))?"
AT = re.compile(rf"(?:{GO}(?:the )?)?line (?:number )?([a-z0-9 -]+?){IN}")
SEARCH = re.compile(r"(?:search|look)(?: in| through)? (?:all|all the|all of the) files for (.+)|(?:search|look) in files for (.+)", re.I)
THIS = r"(?:it|(?:this|that)(?: one| symbol| method| function| variable)?)"
RENAME = re.compile(rf"rename {THIS}(?: everywhere)? to ([^\W\d]\w*(?: \w+){{0,3}}?)(?: everywhere)?", re.I)
NAMED = re.compile(rf"{GO}(?:the )?(function|method|class|symbol|file) (?:called |named )?([\w.][\w./\\-]*(?: \w+){{0,3}})", re.I)
RULES = [(re.compile(f"(?:{p}){IN}"), act) for act, p in dict(
    definition=rf"{GO}(?:(?:the |its )?definition(?: of {THIS})?|(?:this|that) (?:function|method))|(?:show me )?where (?:is {THIS} defined|{THIS} is defined)", implementation=rf"{GO}(?:the |its )?implementations?(?: of (?:this|that|it))?",
    references=rf"(?:find|show)(?: me)?(?: all)?(?: the| its)? (?:references|usages)(?: (?:of|to) {THIS})?|(?:show me )?where (?:is {THIS} (?:used|called)|{THIS} is (?:used|called))|(?:who|what) calls {THIS}", next_error=rf"(?:{GO}|show )?(?:the )?next (?:error|problem|warning)",
    new_terminal=r"(?:(?:open|create|start|give me) )?(?:a new|new|another) (?:integrated )?terminal(?: here)?",
    accept=r"(?:accept|keep) (?:this|that|the current) (?:change|edit|hunk)", reject=r"(?:reject|discard|undo) (?:this|that|the current) (?:change|edit|hunk)",
    previous_error=rf"(?:{GO}|show )?(?:the )?previous (?:error|problem|warning)", breakpoint=r"(?:toggle|set|add|put|remove|clear) (?:a |the |that |this )?break ?point(?: (?:here|on (?:this|that) line))?",
    debug=r"(?:start|begin) (?:debugging|the debugger)", stop=r"(?:stop|end|quit) (?:debugging|the debugger)", go_on=r"(?:continue|resume) (?:debugging|the debugger)", over=r"step over(?: (?:it|this|that))?", into=r"step in(?:to)?(?: (?:it|this|that))?", out=r"step out(?: of (?:it|this|that))?",
    comment=rf"comment(?: out)? {IT}", uncomment=rf"un ?comment {IT}", format=r"(?:format|reformat)(?: (?:the|this|my) (?:file|document|code)| the whole file)?", fold=r"(?:fold|collapse) (?:this|that|(?:this|that|the) (?:function|method|class|block|region))",
    unfold=r"(?:unfold|expand) (?:this|that|the) (?:function|method|class|block|region)|unfold (?:this|that|it)", fold_all=r"fold (?:all|everything)|(?:fold|collapse) all (?:the )?(?:code|functions|regions)", unfold_all=r"unfold (?:all|everything)|(?:unfold|expand) all (?:the )?(?:code|functions|regions)",
    duplicate=rf"(?:duplicate|double) {LINE}", up=rf"move {LINE} up(?: one| by one)?", down=rf"move {LINE} down(?: one| by one)?", delete=rf"(?:delete|remove|kill) {LINE}",
    next_match=r"(?:select|add|add a cursor (?:at|on|to)|(?:multi|multiple) cursors? (?:on|at)) (?:the )?next (?:match|occurrence)", all_matches=r"select (?:all|all the|every) (?:matches|occurrences|match|occurrence)",
    split=r"split(?: (?:the |this |my )?editor)?", next_tab=r"(?:go to |switch to )?(?:the )?next (?:editor(?: tab)?|tab in (?:the|my) editor)", previous_tab=r"(?:go to |switch to )?(?:the )?previous (?:editor(?: tab)?|tab in (?:the|my) editor)",
    terminal=r"(?:open|show|show me|bring up|focus) (?:the )?(?:integrated terminal|terminal panel|terminal in (?:the|my) editor)", palette=r"(?:(?:open|show|show me|bring up) )?(?:the )?command palette", save_all=r"save (?:all|everything|all (?:the |my )?(?:files|open files))",
    back=r"(?:go|navigate|jump) back in (?:the|my) (?:code|editor)", forward=r"(?:go|navigate|jump) forward in (?:the|my) (?:code|editor)", close=r"close (?:the |this |that )?editor tab", rename=r"rename (?:this |that |the )?symbol").items()]
MORE = re.compile(r"\b(?:and|then|but|or|with|in)\b")          # what comes behind may be another request, or a place


def meant(text):
    """The step for these words, or nothing."""
    if len(text) > 120:
        return None
    text = re.sub(r"^(?:(?:can|could|would) you )?(?:please )?|(?: please)?[.!?]*$", "", text.strip(), flags=re.I)
    if m := RENAME.fullmatch(text):
        if MORE.search(m[1].casefold()) or re.search(r"\b(?:no|not|instead|everywhere|except|only|without)\b", m[1], re.I):
            return None
        first, *rest = m[1].split()
        return dict(do="editor", act="rename", to=first + "".join(x[:1].upper() + x[1:] for x in rest), more=True)
    if m := NAMED.fullmatch(text):
        if MORE.search(m[2].casefold()) or ".." in m[2]:
            return None
        return dict(do="editor", act="file" if m[1].casefold() == "file" else "symbol", what=m[2])
    if m := SEARCH.fullmatch(text):
        what = m[1] or m[2]
        return dict(do="editor", act="search", what=what) if len(what.split()) <= 4 and not MORE.search(what.casefold()) else None
    text = text.casefold()
    if m := AT.fullmatch(text.replace(",", "")):
        parts = re.split(r" (?:no|sorry) (?:make that |i mean )?(?:line )?", m[1])
        if len(parts) > 2 or not number(parts[0]):
            return None
        n = number(parts[-1])
        return dict(do="editor", act="line", n=n) if n and n <= MOST else None
    return next((dict(do="editor", act=act) for rule, act in RULES if rule.fullmatch(text)), None)
