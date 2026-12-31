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
IF_OK = r"if (?:(?:you|u) (?:can|could|would|will|may|don['’]?t mind|do not mind|have (?:a|the) (?:moment|minute|second|time))|(?:that['’]?s|that is|it['’]?s|it is) (?:ok|okay|fine|alright|possible|not too much)|possible)(?: (?:please|do that|for me))*"
IF = r"if (?:(?:you|u) (?:can|could|would|will|may|don['’]?t mind|do not mind|want|like|please|have (?:a|the) (?:moment|minute|second|time))|(?:that['’]?s|that is|it['’]?s|it is) (?:ok|okay|fine|alright|possible|not too much)|possible|that works|you ask me)\b[^,;.!?]*"
SAVE = r"(?:and|then|and then) (?:please )?(?:save|store)(?: (?:it|that|this|everything|the changes?|(?:the|this|my) file))?(?: (?:too|as well|afterwards|after that|right away|for me))*"
GLUED = re.compile(rf"(?i)[\s,;:.!?…–-]+(?:{PLEASE}|{WOULD}|{IF}|{SAVE})\W*$")
# What he says to TerpPilot itself. Behind a pause it is none of the text.
SURE = re.compile(rf"(?i)\s*[,;:.!?…–]\s*(?:{PLEASE}|{WOULD}|{IF_OK}|{SAVE})\W*$")
# Behind a pause this is mostly his own sentence, and now and then the text: "Danger, do not touch".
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
SAYS = re.compile(r"(?i)(?:\b(?:say|says|saying|said|read|reads|be|to|into|with|called|named|name|call|as|text|comment)\b|:)\W+\w+\W+\w")
PERHAPS = 'perhaps'
JOB = re.compile(rf"(?i)[\s,;.!]+{SAVE}(?:\W+(?:{PLEASE}|{WOULD}|{IF}))*\W*$")


def words(text):
    return re.findall(r'\w+', text.casefold())


def quotes(goal):
    """(start, end, text) of all that he put in quotes, also in spoken ones."""
    return [(m.start(), m.end(), next(filter(None, m.groups()), '')) for pattern in (QUOTED, SPOKEN) for m in pattern.finditer(goal)]


def saves(goal):
    """(his order without "and save it" at its end, was that there). A text can end with "and save", so without a word for what is saved it only counts behind a pause.
    And where a text of several words goes right on into it, "Pick a name and save it", it is MAYBE: settle() makes a question of it."""
    hit = JOB.search(goal)
    if not hit or any(a < hit.end() - 1 and hit.start() < b for a, b, _ in quotes(goal)):
        return goal, False
    named = re.search(r'(?i)\b(?:save|store) (?:it|that|this|everything|the changes?|(?:the|this|my) file)\b', hit[0])
    paused = re.match(r'\s*[,;.!]', hit[0])
    if not named and not paused:
        return goal, False
    text = not paused and not any(len(goal[b:hit.start()].split()) == 0 for _, b, _ in quotes(goal)) and SAYS.search(goal[:hit.start()])
    return goal[:hit.start()] + '.', PERHAPS if text else True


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
        if hit := SURE.search(bare):
            unsure = unsure or bool(SHORT.fullmatch(bare[:hit.start()]))
        elif hit := AFTER.search(bare):
            unsure = True                       # what is to be written has it: that is a voice for it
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
    mine, his, bare = words(text), [q for q in sorted(quotes(goal)) if q[2] not in had], goal
    for start, end, _ in quotes(goal):
        bare = bare[:start] + '\n' * (end - start) + bare[end:]
    place = spoken(bare, text)
    meant = [q for q in his if q[2] == text] or not place and [q for q in his if mine and words(q[2]) == mine] or []
    if not meant and not place:                 # what stands in his order without quotes is his text, and then a quote only names a neighbour. Else the last one comes in
        last = [q for q in his if words(q[2]) and words(q[2]) not in map(words, had)][-1:]
        meant = [q for q in last if words(q[2]) == mine[:len(words(q[2]))] or mine and mine == words(q[2])[:len(mine)]]
    if meant:
        _, end, said = meant[-1]
        return [said[:-1], said] if said[-1] == ',' and re.match(r'\W*\w', goal[end:]) else [said]
    place = place or spoken(goal, text)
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
        paused, many = text[-1:] in ('?', '!', '…') or re.match(r'\s*[,;:.!?…–-]', out), len(re.findall(r'\w+', out))
        polite = (GLUED.fullmatch(out) or JOB.fullmatch(out)) and (SHORT.fullmatch(text) or not paused and ' ' in text.strip())
        strange = many <= 2 and not re.match(r'\s*[.!?]', out) and not GLUED.fullmatch(out) and not AFTER.fullmatch(out if paused else ',' + out) and not NOW.fullmatch(out)
        if polite or strange:
            found = [text, text.rstrip('.,') + out]
    asked = POLITE.search(re.split(r'[.!?]\s', goal[:start])[-1])
    found = [ending(had, x, asked, note) for x in found]
    if len(found) == 2 and asked and not any(x.endswith('?') for x in had):         # the mark is that of his own question
        found = [x[:-1] if x[-1:] == '?' and not ASKS.match(x) else x for x in found]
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


ORDINAL = (r"first|former|short(?:er)?", r"second|latter|last|long(?:er)?|other|whole|full")
NOT = r"not|no|nothing|neither|without|don['’]?t|do not|leave|drop|skip|minus|except|never"
AGAIN = -1


def choice(goal, names):
    """Which of these two did he say? Its number, nothing if he speaks of something else, AGAIN if it can be both."""
    short, long = map(words, names)
    said = words(re.sub(r"(?i)^\W*(?:(?:oh|um|uh|well|yes|yeah|the text is|it should (?:say|be)|make it|i (?:mean|meant|want))\W+)*", '', goal))
    if not said:
        return None
    marked = short == long                      # only the mark at the end differs
    more = [] if marked or long[:len(short)] != short else long[len(short):]
    if not marked and said in (short, long) and not re.match(r'(?i)\W*(?:just|only)\b', goal):
        return (short, long).index(said)
    votes = set()
    for part in re.split(r"[,;.!?]+|\b(?:just|only|no wait|i mean)\b", re.sub(r"(?i)\bnothing (?:more|else)\b|(?<!\bno)[,;](?=\s*(?:and|but|with|without)\b)", '', goal), flags=re.I):
        his = words(part)
        while his and his[-1] in ('please', 'thanks') and re.search(rf'\b(?:{"|".join(ORDINAL)})\b', ' '.join(his)):
            his = his[:-1]
        text = f' {" ".join(his)} '
        text = re.sub(r'^ please (?=(?:say|make|write|use|put|take|leave|keep|it)\b)', ' ', text)
        nots = len(re.findall(rf"(?<!\w)(?:{NOT})(?!\w)", text.replace(' don t ', " don't ")))
        no = nots > 0 and not re.search(r'\bleave\b.*\bin\b', text)
        rest, vote = text, None
        for n in (1, 0):
            if name := ' '.join((short, long)[n]):
                if f' {name} ' in rest and not marked:
                    rest, vote = rest.replace(f' {name} ', ' ', 1), n if vote is None else vote
        adds = bool(more) and any(x in rest.split() for x in more) or marked and re.search(r'\bmark\b', rest) is not None
        other = [x for x in rest.split() if x not in {*more, 'the', 'a', 'it', 'is', 'too', 'with', 'and', 'that', 'one', 'at', 'end', 'text', 'word', 'mark', 'question', 'in', 'part', 'of', 'belongs', 'to'}]
        for n, pattern in enumerate(ORDINAL):
            if re.fullmatch(rf"(?:(?:{NOT}|the|take|use|i want|it s|that s) )*(?:{pattern})(?: (?:one|thing|text))?", text.strip()):
                votes.add(1 - n if no else n)
                break
        else:
            if vote is not None and len(other) > 4:
                return None                     # a new order in which these words come up
            if nots > 1 or vote == 0 and text.startswith(' please '):
                votes.add(AGAIN)
                continue
            if vote == 0 and not adds and not no and not re.search(r'\bwith\b', rest):
                votes.add(0)
            elif vote == 1:
                votes.add(0 if no else 1)
            elif adds and len(other) <= 4:
                votes.add(0 if no else 1)
            elif vote is None and re.fullmatch(r"(?:without|leave (?:it|that) out)(?: (?:it|that))?", text.strip()):
                votes.add(0)
            elif vote is None and re.fullmatch(r"(?:with(?: (?:it|that))?|all of it|both words)", text.strip()):
                votes.add(1)
            elif vote is not None or marked and f' {" ".join(short)} ' in text and len(his) <= len(short) + 4:
                votes.add(AGAIN)
    return next(iter(votes)) if len(votes) == 1 else AGAIN if votes else None


def line(goal, numbers):
    """Which of these lines did he name? The same three kinds of answer."""
    out = {int(x) for x in re.findall(rf"(?i)\b(?:{NOT})\b (?:in |the |on |line )*(\d+)", goal)}
    named = [n for n, x in enumerate(numbers) if re.search(rf'\b{x}\b', goal)]
    left = [n for n in named if numbers[n] not in out]
    if len(left) == 1:
        return left[0]
    if named:
        rest = [n for n, x in enumerate(numbers) if x not in out]
        return rest[0] if not left and len(rest) == 1 else AGAIN
    return choice(goal, ['line one', 'line two']) if len(numbers) == 2 else None
