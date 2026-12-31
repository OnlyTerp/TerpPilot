"""Where a text that he dictates ends, and his own sentence goes on: "the hint should say Look around, would you?" is Look around.

A model writes the end of his sentence into his file now and then. So what it wants to write is held against his own words here. What stands in quotes goes in
exactly. Where both readings make sense, "Come in please", he is asked once, and nothing is guessed.
"""
import re

LITERAL = re.compile(r'''"([^"\n]*)"|'([^'\n]*)'|`([^`\n]*)`''')
NOTE = re.compile(r'(?m)(?:#|//|--|<!--|/\*)[ \t]*(\S.*?)[ \t]*(?:-->|\*/)?[ \t]*$')
TAGGED = re.compile(r'>([^<>\n]+)<')
QUOTED = re.compile(r'''"([^"\n]+)"|“([^“”\n]+)”|„([^“”"\n]+)[“”"]|«\s?([^«»\n]+?)\s?»|`([^`\n]+)`|(?<!\w)['‘]([^\n]+?)['’](?!\w)''')
SPOKEN = re.compile(r'(?i)\b(?:(?:open|begin|start) )?quote\b[,:]?\s+(.+?),?\s+(?:unquote|(?:end|close) quote)\b')

PLEASE = r"please and (?:thanks|thank you)|(?:pretty )?please|thanks?(?: you)?(?: (?:a lot|so much|very much|a bunch|in advance))?|many thanks|cheers|much appreciated"
WOULD = r"(?:would|could|can|will|won['’]?t|can['’]?t) (?:you|ya)(?: (?:please|do that|for me))*"
IF = r"if (?:(?:you|u) (?:can|could|would|will|may|don['’]?t mind|do not mind|want|like|please|have (?:a|the) (?:moment|minute|second|time))|(?:that['’]?s|that is|it['’]?s|it is) (?:ok|okay|fine|alright|possible|not too much)|possible|that works|you ask me)\b[^,;.!?]*"
SAVE = r"(?:and|then|and then) (?:please )?(?:save|store)(?: (?:it|that|this|everything|the changes?|(?:the|this|my) file))?(?: (?:too|as well|afterwards|after that|right away|for me))*"
GLUED = re.compile(rf"(?i)[\s,;:.!?…–-]+(?:{PLEASE}|{WOULD}|{IF}|{SAVE})\W*$")
# With a pause in front of it, nobody means these as a part of the text.
AFTER = re.compile(rf"""(?ix)\s*[,;:.!?…–]\s*(?:and\ |so\ |but\ )?(?:
    {PLEASE.replace(' ', chr(92) + ' ')} | {WOULD.replace(' ', chr(92) + ' ')} | {IF.replace(' ', chr(92) + ' ')} | {SAVE.replace(' ', chr(92) + ' ')}
    | (?:okay|ok|alright|all\ right|right|yeah|yes|huh|eh|you\ know|instead|for\ me|for\ now|from\ now\ on|nothing\ (?:else|more|fancy)|just\ that|only\ that|and\ done|done|as\ i\ said|or\ so)
      (?:\ (?:then|please|thanks|now))?
    | (?:that|this|it)(?:['’]?s|\ is|\ was|\ would\ be|['’]?d\ be|\ will\ be|['’]?ll\ be)\ (?:it|all|enough|everything|perfect|great|nice|good|fine|lovely|awesome|wonderful|better|clearer|nicer|all\ i\ need)\b[^;]*
    | (?:when|whenever|once|as\ soon\ as)\ (?:you|it|there)\b[^;]*
    | (?:i|we)\ (?:think|guess|believe|suppose|feel|find|just|really|like|love|prefer|hate|need|want|would|['’]d)\b.* | i['’](?:d|m|ve)\b.*
    | (?:because|since|cause|cuz|as)\ .* | (?:my|our|the)\ (?:boss|wife|husband|son|daughter|friend|team|designer|client|customers?|users?|people|players?|colleagues?|teacher)\b.*
    | (?:everybody|everyone|people|somebody|someone|nobody)\ .*
    | (?:sounds?|reads?|looks?|seems?|feels?)\ .* | (?:that|this|it)\ (?:just\ |really\ )?(?:sounds?|reads?|looks?|seems?|feels?|fits?|makes)\b.*
    | (?:the\ old\ one|the\ (?:other|current)\ (?:one|text))\b.* | no\ idea\b.* | not\ (?:the\ old|what)\b.*
    | (?:leave|keep)\ (?:the\ (?:rest|others?)|everything|all|anything|it)\b.* | (?:don['’]?t|do\ not)\ (?:touch|change|forget|save|run|bother|do)\b.*
    )\W*$""")
# A pause and then something that a text can say as well: "Relax, it works".
MAYBE = re.compile(r"(?i)\s*[,;:–]\s*(?:it|we|they|that|this|so|don['’]?t|do not|leave|keep|but|not)\b.*$")
WHOLE = re.compile(rf"(?i)\W*(?:{PLEASE}|no,? thanks?(?: you)?|yes,? please|ok(?:ay)?|save|(?:check|save|copy|close) and \w+)\W*")
NOW = re.compile(r"(?i)\W*(?:(?:right |from )?now(?: on)?|instead|then|too|as well|again|today|everywhere|in (?:both|all|there)|for (?:both|all)|both)\W*")          # "the footer says New Town now": his sentence, when the model says so too
SHORT = re.compile(r"(?i)\W*(?:yes|no|yeah|ok|okay|hi|hello|oh|well|sorry|help(?: me)?|come(?: in)?|wait|stop|quiet)\W*")
ASKS = re.compile(r"(?i)\W*(?:who|what|where|when|why|how|which|whose|is|are|am|was|were|do|does|did|have|has|can|could|will|would|shall|should|may|might|need|want|ready|really|any|got|sure|still)\b")
POLITE = re.compile(r"(?i)\b(?:could|can|would|will|should|may|might) (?:it|this|that|these|they|you|we|i|the)\b|\bhow about\b|\bwhat if\b|\b(?:is|are) (?:it|there) possible\b")
JOB = re.compile(rf"(?i)[\s,;.!]+{SAVE}(?:\W+(?:{PLEASE}|{WOULD}|{IF}))*\W*$")


def quotes(goal):
    """(start, end, text) of all that he put in quotes, also in spoken ones."""
    return [(m.start(), m.end(), next(filter(None, m.groups()), '')) for pattern in (QUOTED, SPOKEN) for m in pattern.finditer(goal)]


def saves(goal):
    """(his order without "and save it" at its end, was that there). A text can end with "and save", so without a word for what is saved it only counts behind a pause."""
    hit = JOB.search(goal)
    if not hit or any(a < hit.end() - 1 and hit.start() < b for a, b, _ in quotes(goal)):
        return goal, False
    named = re.search(r'(?i)\b(?:save|store) (?:it|that|this|everything|the changes?|(?:the|this|my) file)\b', hit[0])
    return (goal[:hit.start()] + '.', True) if named or re.match(r'\s*[,;.!]', hit[0]) else (goal, False)


def written(old, new):
    """The words that a change brings into the file: whole texts in quotes, notes and what stands between tags."""
    for pattern in (LITERAL, TAGGED, NOTE):
        had = [next(filter(None, m.groups()), '') for m in pattern.finditer(old)]
        got = [(m.start(m.lastindex), m[m.lastindex]) for m in pattern.finditer(new) if m.lastindex and m[m.lastindex] not in had]
        if got:
            return had, got, pattern is NOTE
    return [], [], False


def spoken(goal, text):
    """(start, end) of these words in his order, whatever stands between them, or nothing."""
    parts = re.findall(r'\w+', text)
    hits = list(re.finditer(r'\W+'.join(map(re.escape, parts)), goal, re.I)) if parts else []
    return hits[-1].span() if hits else None


def cut(text):
    """[the text without the end of his sentence] if that is certain, [without, with] if it is not."""
    bare, unsure = text, False
    while not WHOLE.fullmatch(bare):
        if hit := AFTER.search(bare):
            unsure = unsure or bool(SHORT.fullmatch(bare[:hit.start()]) and GLUED.fullmatch(hit[0]))
        elif (hit := GLUED.search(bare)) or (hit := MAYBE.search(bare)) and not re.fullmatch(r'\W*\w+\W*', bare[:hit.start()]) and not SHORT.fullmatch(bare[:hit.start()]):
            unsure = True                       # "Sorry, we are closed" and "Relax, it works" are texts: nobody gives a reason behind one word
        else:
            hit = None
        if not hit or not bare[:hit.start()].strip():
            break
        mark = re.match(r'\s*([.!?…]+)', hit[0])            # "Ready? Thanks." keeps what ends the text itself
        bare = bare[:hit.start()].rstrip() + (mark[1] if mark and mark[1] != '.' else '')
    return [bare] if bare == text or not unsure else [bare, text]


def one(goal, had, text, note):
    """What he can have meant by this text: one reading, or two."""
    for start, end, said in quotes(goal):
        near = re.findall(r'\w+', said.casefold()), re.findall(r'\w+', text.casefold())
        if near[0] and (near[0] == near[1][:len(near[0])] or near[1] and near[1] == near[0][:len(near[1])]):
            comma = said[-1] == ',' and re.match(r'\W*\w', goal[end:])
            return [said[:-1], said] if comma else [said]
    place = spoken(goal, text)
    if not place:
        return [text]
    start, end = place
    if goal[end:end + 1] in ('?', '!') and re.search(r'\w$', text):
        text += goal[end]
        end += 1
    if re.fullmatch(r'\s*\S*\w\s*', text) and not SHORT.fullmatch(text):          # one word, such as a color
        return [text]
    out, found = re.split(r'(?<=[.!?])\s', goal[end:] + ' ', maxsplit=1)[0].rstrip(), cut(text)
    if found == [text] and re.search(r'\w', out):           # the model has left something out: was it the end of his sentence?
        paused, words = text[-1:] in ('?', '!', '…') or re.match(r'\s*[,;:.!?…–-]', out), len(re.findall(r'\w+', out))
        polite = GLUED.fullmatch(out) and (SHORT.fullmatch(text) or not paused and ' ' in text.strip())
        strange = words <= 2 and not re.match(r'\s*[.!?]', out) and not GLUED.fullmatch(out) and not AFTER.fullmatch(out if paused else ',' + out) and not NOW.fullmatch(out)
        if polite or strange:
            found = [text, text.rstrip('.,') + out]
    asked = POLITE.search(re.split(r'[.!?]\s', goal[:start])[-1])
    found = [ending(had, x, asked, note) for x in found]
    if len(found) == 1 and found[0][-1:] == '?' and asked and not any(x.endswith('?') for x in had):
        return [found[0][:-1], found[0]] if ASKS.match(found[0]) else [found[0][:-1]]        # "Could it say Where are the keys?"
    return found


def ending(had, text, asked, note):
    """The full stop or comma that ends his own sentence is none of the text, unless the texts there end with one."""
    if text.endswith(('...', '…')):
        return text
    if text[-1:] == ',' or text[-1:] == '.' and not any(x.endswith('.') for x in had) and (not note or had):
        return text[:-1]
    return text[:-1] if text[-1:] == '?' and asked and GLUED.search(text) else text


def settle(goal, old, new):
    """[(what he is told of it, the new text)]: one, or the two between which only he can choose."""
    had, got, note = written(old, new)
    ways = [('', new)]
    for start, text in reversed(got):
        if not text.strip():
            continue
        found = one(goal, had, text, note)
        ways = [(name or x, body[:start] + x + body[start + len(text):]) for x in found for name, body in ways]
    return list(dict((body, (name, body)) for name, body in ways).values())[:2]


def question(names):
    first, second = names
    if first == second[:-1] and second[-1] in '?,':
        return f'Should it say “{first}” with the {"question mark" if second[-1] == "?" else "comma"} at the end, or without it?'
    return f'Should it say “{first}”, or “{second}”?'


def choice(goal, names):
    """Which of these did he say? Its number, or nothing."""
    words = lambda x: re.findall(r'\w+', x.casefold())
    said = words(re.sub(r'(?i)^\W*(?:(?:oh|um|uh|well|no|yes|yeah|just|only|the text is|it should (?:say|be)|make it|i (?:mean|meant|want))\W+)*', '', goal))
    if not said:
        return None
    while said and said[-1] in ('please', 'thanks') and said not in map(words, names):
        said = said[:-1]
    exact = [n for n, x in enumerate(names) if words(x) == said]
    if len(exact) == 1:
        return exact[0]
    text = ' '.join(said)
    if re.fullmatch(r"(?:the )?(?:first|former|shorter|short)(?: one)?|without(?: .*)?|leave (?:it|that) out", text):
        return 0
    if re.fullmatch(r"(?:the )?(?:second|latter|last|longer|long|other|whole)(?: one| thing)?|with(?: .*)?|all of it|both words", text):
        return 1
    held = [n for n, x in enumerate(names) if f' {" ".join(words(x))} ' in f' {text} ']
    return held[-1] if held and len(said) <= len(words(names[held[-1]])) + 4 else None
