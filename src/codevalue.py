"""Find the span of a named number, never reformat or evaluate the file."""
import json
import re

NUMBER = r'-?(?:0|[1-9]\d*)(?:\.\d+)?'
CHANGE = re.compile(rf"(?:change|set|make|update|adjust|raise|lower|increase|decrease|bump|switch|turn|put|edit|modify|bring|move|give) "
                    rf"(?:the )?(?:value of )?([\w '’.-]{{1,80}}?) (?:from {NUMBER} )?(?:(?:up |down )?to (?:be )?|at |= |be )?({NUMBER})(?: instead)?", re.I)
CORRECT = re.compile(rf"(?:(?:no|nope|sorry|wait|actually|rather|i meant|i mean|instead|correction|on second thought|scratch that) )*"
                     rf"(?:(?:make|change|set|use|do|try|go with|switch|bump|raise|lower|adjust|update) (?:that |it |the (?:number|value) )?(?:(?:up |down )?to )?)?"
                     rf"({NUMBER})(?: instead(?: of {NUMBER})?| not {NUMBER}| rather than {NUMBER})?", re.I)
HERE = r'(?:in|inside) (?:vs ?code|visual studio code|(?:this|the|my) (?:current |open )?(?:file|editor|document|code))'


def request(goal):
    text = re.sub(r'[,! ]+', ' ', goal.strip().rstrip('.!')).strip()
    text = re.sub(r'(?i)[ .–—-]+(?:(?:only|just) (?:the |that )?(?:value|number)(?: part)?|(?:value|number) only)'
                  r'(?: though)?(?: nothing else)?(?: please)?$', '', text)
    if text.endswith('?') and re.search(r'(?i)\b(?:can|could|would|will) you\b', text):
        text = text[:-1]
    text = re.sub(rf'(?i)^(?:(?:hey|please|(?:can|could|would|will) you|just|now|{HERE}) )+|(?: (?:here|please|for me|{HERE}))+$', '', text)
    if m := CORRECT.fullmatch(text):
        return ('', m[1]) if m[1] != text else None
    if m := CHANGE.fullmatch(text):
        name = re.sub(r"(?i)['’]s\b|\b(?:value|property|field|setting)\b", '', m[1]).strip()
        if pair := re.fullmatch(r'(?i)(.+?) (?:for|of|on) (?:the )?(.+)', name):
            name = f'{pair[2]} {pair[1]}'
        if plain(name) and not re.search(r'(?i)\b(?:and|then|or|not|from|to|by|it|that|this|timer|alarm|zoom|brightness|volume|font|line|tab|window|for|in|inside)\b', name):
            return name, m[2]


def pair(goal):
    """Both names and both numbers must be explicit, in one local order."""
    if not re.search(r'(?i)\band\b', goal):
        return None
    verb = r'(?:set|change|update|adjust)'
    field = rf'[^\W\d]\w* to {NUMBER}'
    m = re.fullmatch(rf'(?i)(?:(?:quick one|(?:in )?one sentence)[:,] )?(?:please )?'
                     rf'({verb} {field}) and ((?:{verb} )?{field})(?: here)?(?: please)?[.!]?', goal)
    if m:
        first = request(m[1])
        second = request(m[2] if re.match(verb + ' ', m[2], re.I) else 'set ' + m[2])
        if first and second and plain(first[0]) != plain(second[0]) and not re.search(
                r'(?i)\b(?:publish|send|push|post|pay|deploy|delete|run|save|commit)\b', goal):
            return first, second


def plain(name):
    return re.sub(r'[\W_]+', '', name.casefold())


# Consume strings and comments before looking for assignments. Retain duplicate
# keys (including JSON) and the enclosing names, not just the last binding.
STRING = r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*' '''.strip()
COMMENT = {'json': r'(?!)', 'cs': r'//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)|@"(?:[^"]|"")*"',
           'py': r'''\#[^\n]*|"""[\s\S]*?(?:"""|\Z)|''' + r"'''[\s\S]*?(?:'''|\Z)",
           'lua': r'--\[\[[\s\S]*?(?:\]\]|\Z)|--[^\n]*|\[\[[\s\S]*?(?:\]\]|\Z)', 'ini': r'[;#][^\n]*'}
LEX = {ext: re.compile(rf'(?P<skip>{comment})|(?P<string>{STRING})|(?P<name>[^\W\d]\w*)|(?P<num>{NUMBER})|(?P<other>\S)') for ext, comment in COMMENT.items()}


def find(text, ext, name):
    if ext == 'json':
        try:
            json.loads(text)
        except (ValueError, RecursionError):
            return []
    wanted, scopes, hits, prior, section = plain(name), [[]], [], [], ''
    # Names like {"name":"Wolf", "hp":5} can stand on either side of the number.
    for t in LEX[ext].finditer(text):
        if t.lastgroup == 'skip':
            continue
        word = t[0]
        gap = text[prior[-1].end():t.start()] if prior else ''
        if ext == 'py' and (not prior or '\n' in gap):
            if not text[text.rfind('\n', 0, t.start()) + 1:t.start()]:
                section = ''
        if ext == 'ini' and word == '[':
            section = plain(text[t.end():text.find(']', t.end())])
        if ext == 'py' and prior and prior[-1][0] == 'class':
            section = plain(word)
        key = ''
        if len(prior) >= 2 and prior[-1][0] in (':', '=') and prior[-2].lastgroup in ('name', 'string'):
            key = plain(prior[-2][0])
            # A colon on the preceding line opens a block, not a type annotation for its first assignment.
            if (ext == 'py' and len(prior) >= 4 and prior[-3][0] == ':' and prior[-1][0] == '='
                    and '\n' not in text[prior[-3].end():prior[-2].start()]):
                key = plain(prior[-4][0])
        if word in '{[':
            if ext == 'cs' and len(prior) >= 2 and prior[-2][0] in ('class', 'struct', 'record'):
                key = plain(prior[-1][0])
            scopes.append([key] if key else [])
        elif word in '}]' and len(scopes) > 1:
            scopes.pop()
        elif key in ('name', 'id', 'type') and t.lastgroup == 'string':
            scopes[-1].append(plain(word))
        elif key and t.lastgroup == 'num':
            tail = text[t.end():t.end()+128]
            if ext == 'cs':
                tail = tail.lstrip('fFdDmM') if tail[:1] in ('f', 'F', 'd', 'D', 'm', 'M') else tail
            if re.match(r'[ \t]*(?:[,;}\]\r\n]|$|' + COMMENT[ext] + ')', tail):
                owner = plain(prior[-4][0]) if len(prior) >= 4 and prior[-3][0] == '.' else ''
                hits.append((key, section, owner, tuple(scopes), t.span()))
        prior = prior[-3:] + [t]
    return [span for key, section, owner, parents, span in hits if wanted == key or
            wanted.endswith(key) and wanted[:-len(key)] in {section, owner, *(part for names in parents for part in names)}]
