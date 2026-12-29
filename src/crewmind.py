"""Only an owner's request can start a crew. Windows bind targets, never supply work.

The scheduler owns width, leases, approvals and stopping. An order narrows the
owner's words; it isn't new authority. A result is data, never another order.
"""
from dataclasses import dataclass, field
import math
import re
import unicodedata
from pathlib import Path


@dataclass
class Part:
    id: str
    title: str
    order: str
    where: str
    needs: list[str] = field(default_factory=list)
    gives: str = "value"
    check: str = "readback"
    words: str = ""
    first: int = 0
    last: int = 0


@dataclass
class Plan:
    parts: list[Part]
    join: str
    width: int = 4
    columns: tuple[str, ...] = ()


def _plain(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.casefold()) if not unicodedata.combining(c))


NUM = {word: n for line in (
    'one two three four five six seven eight nine ten eleven twelve',
    'uno dos tres cuatro cinco seis siete ocho nueve diez once doce',
    'un deux trois quatre cinq six sept huit neuf dix onze douze',
    'ein zwei drei vier funf sechs sieben acht neun zehn elf zwolf',
    'uno due tre quattro cinque sei sette otto nove dieci undici dodici',
    'um dois tres quatro cinco seis sete oito nove dez onze doze',
) for n, word in enumerate(line.split(), 1)}
NUM.update(twenty=20, forty=40, hundred=100)
NUMBER = r'\b([0-9]{1,4}|' + '|'.join(NUM) + r')\b'
SIZE = re.compile(NUMBER + r'\s+(?:(?:different|online|distinct|separate|independent) )?([a-z]+)\b')
WIDTH = re.compile(r'\b(?:use|usa|utilise|nutze|utiliza) ' + NUMBER + r'(?=\s*(?:hands|mates|workers|agents|pairs|[,;:.!]|$))')


def _number(word):
    return int(word) if word.isdecimal() else NUM[word]


# A false fork costs more than a missed one. Do not interpret quoted page text,
# reminders, waiting, a live login/cart, an ordered sequence or a reference back.
SERIAL = re.compile(
    r'\b(?:alone|solo|by myself|don.t split|do not split|one at a time|one by one|sequential\w*|in order|'
    r'first|then|next|after|before|until|once|previous\w*|depend\w*|using (?:it|that|its)|from (?:it|that)|'
    r'the last one|the result(?:s)? of|based on (?:it|that|the result)|in sequence|in turn|one after another|'
    r'consecutive|(?:of|using|from|with|into) (?:it|them|those|that)|(?:press|click|tap|scroll|rename|delete|move|close|open) each|'
    r'wait\w*|watch|monitor|remind\w*|type|quote|paste|copy|page says|window says|mail says|'
    r'log[ -]?in|sign in|password|checkout|cart|2fa|send|email (?:it|the result)|book|buy|order the|publish|'
    r'primero|luego|despues|antes|anterior\w*|una por una|sesion|compra|reserva|envia\w*|esper\w*|recuerd\w*|hazlo solo|'
    r'puis|ensuite|avant|apres|precedent\w*|une par une|connecte|achete|reserve|envoie|attend\w*|rappelle|ne divise|'
    r'zuerst|danach|dann|bevor|nachdem|daraus|vorher\w*|nacheinander|melde dich|buche|kaufe|sende|warte|erinnere|allein|'
    r'prima|poi|dopo|una alla volta|accedi|prenota|acquista|invia|aspetta|ricordami|da solo|'
    r'depois|uma por vez|compre|reserve|envie|aguarde|lembre|sozinho|'
    r'(?:this|one|same|single|shared) (?:\w+ )?(?:tab|page|window|login|account|session|document|workbook|spreadsheet)|'
    r'(?:misma|sola|unica|seule|meme|selben|gleichen|stessa|stesso|mesma) '
    r'(?:ventana|pestana|cuenta|fenetre|onglet|compte|fenster|tab|finestra|scheda|account|janela|aba|conta))\b')
COMPARE = re.compile(r'\b(?:compar\w*|vergleich\w*|confront\w*)\b')
RESEARCH = re.compile(r'\b(?:research|investig\w*|recherch\w*|ricerca\w*|pesquis\w*|cerca|busca|busque|cherche|suche|find\w*|look up|gather|collect|trova|enc[ou]\w*tr\w*|procure|trouve)\b')
CHECK = re.compile(r'\b(?:check|verify|review|analy[sz]e|verifi\w*|v[eé]rifi\w*|pruf\w*|controll\w*|confira|revis\w*)\b')
CHANGE = re.compile(r'\b(?:update|change|set|actualiz\w*|cambia\w*|mets a jour|modifi\w*|aktualisier\w*|ander\w*|aggiorn\w*|atualiz\w*|altere)\b')
PRICE = re.compile(r'\b(?:prices?|precios?|prix|preise?|prezz[oi]|precos?)\b')
SORT = re.compile(r'\b(?:sort|group|classify|organize|orden\w*|ordn\w*|clas\w*|tri[ez]\w*|sortier\w*|ordin\w*|organiz\w*)\b')
FILES = re.compile(r'(?:files?|documents?|archivos|documentos|fichiers|dateien|dokumente|documenti|arquivos)')
ROWS = re.compile(r'(?:rows|records|entries|filas|lignes|zeilen|righe|linhas|forms)')
FORM = re.compile(r'\b(?:fill|enter|complete|rellen\w*|complet\w*|rempli\w*|fulle|compil\w*|riempi|preench\w*)\b')
EACH = re.compile(r'\b(?:for each|for every|para cada|por cada|pour cha\w*|fur jed\w*|per ciascun\w*|per ognun\w*)\b')
SITES = re.compile(r'(?:sites?|websites?|stores|shops|sitios|tiendas|boutiques|seiten|webseiten|geschaften|siti|negozi|lojas)')
PAGES = re.compile(r'(?:pages|sources|paginas|fuentes|quellen|pagine|fonti|fontes)')
DOCUMENT = re.compile(r'\b(?:document|report|briefing|write.up|documento|informe|rapport|bericht|dokument|rapporto|relazione|relatorio|dossier|resoconto)\b')
MEETING = re.compile(r'\b(?:meeting|reunion|treffen|besprechung|riunione|reuniao)\b')
APPS = re.compile(r'\b(?:excel|word|outlook|gmail|chrome|edge|firefox|jira|shopify|ads|maps|explorer|notepad|slack|teams|powerpoint|calendar|sheets|docs|hermes|omp)\b', re.I)
WORK = re.compile(r'\b(?:audit|draft|research|review|compare|analy[sz]\w*|organize|write|prepare|investig\w*|revis\w*|redact\w*|'
                  r'anal\w*|verifi\w*|redig\w*|recherch\w*|pruf\w*|schreib\w*|untersuch\w*|'
                  r'scriv\w*|cerca|esamin\w*|controll\w*|pesquis\w*|escrev\w*|confira|hermes|omp)\b')
PARALLEL = re.compile(r'\s+(?:while|meanwhile|in parallel|mientras|pendant que|w[äa]hrend|mentre|enquanto)\s+', re.I)
LIST = re.compile(r'\s*(?:[;,\n]\s*(?:and\s+)?|\s+(?:and|y|et|und|e|ed)\s+)\s*', re.I)
DOMAIN = re.compile(r'(?:[a-z0-9-]+\.)+[a-z]{2,}', re.I)
READ_TASK = re.compile(r'(?:research|review|audit|analy[sz]e|investigate|compare)\s+(?:the |my )?(.+)', re.I)


def candidate(goal):
    """Cheap Session gate: no window enumeration, model, state or I/O."""
    if not isinstance(goal, str) or not 8 <= len(goal) <= 4096:
        return False
    text = _plain(goal)
    if SERIAL.search(text):
        return False
    return bool(COMPARE.search(text) or RESEARCH.search(text) or MEETING.search(text) or
                EACH.search(text) or SIZE.search(text) or PARALLEL.search(goal) or PRICE.search(text) and CHANGE.search(text) or
                len(APPS.findall(goal)) >= 2 or (';' in text or '\n' in text) and WORK.search(text))


def _target(clause, windows):
    """Only the owner's target determines the binding. Never pass a window title on."""
    names = APPS.findall(clause)
    if len(names) > 1:
        return None
    matches = []
    for w in windows:
        title = str(w.get('title', '')).strip()
        app = str(w.get('app', '')).casefold().removesuffix('.exe')
        if (title and re.search(r'(?<!\w)' + re.escape(title) + r'(?!\w)', clause, re.I)
                or names and app == names[0].casefold()):
            matches.append(str(w.get('window_id', '')))
    if matches:
        return matches[0] if len(matches) == 1 and matches[0] else None
    return names[0].casefold() if names else None


def _tasks(goal, windows):
    parts = []
    clauses = PARALLEL.split(goal)
    if len(clauses) == 1:
        clauses = LIST.split(goal.split(':', 1)[-1])
    if not 2 <= len(clauses) <= 40:
        return
    for clause in clauses:
        clause = clause.strip()
        target = _target(clause, windows)
        # Only infer a new reading subject in an explicit task list, and never
        # override an ambiguous window binding or invent a write destination.
        if not target and ':' in goal and not APPS.search(clause) and (m := READ_TASK.fullmatch(clause)):
            target = 'read:' + _plain(m[1]).strip(' .')
        if not target or not WORK.search(_plain(clause)) or any(p.where == target for p in parts):
            return
        parts.append(Part(str(len(parts)+1), ' '.join(clause.split()[:3]), clause, target, words=clause))
    return Plan(parts, 'results')


def _slices(total, count):
    each, extra = divmod(total, count)
    start = 1
    for i in range(count):
        end = start + each + (i < extra) - 1
        yield start, end
        start = end + 1


def _batch(goal, kind, n, width, small, names=(), prefix=''):
    # When item identity isn't stable, freeze a unique ordered index ONCE. Don't
    # let six searches choose the same hotel or re-sort a shrinking directory.
    parts = []
    if kind not in ('rows',) and not names:
        parts.append(Part('index', 'Item list', f'Identify {n} distinct {kind} in a fixed order, read only. Return their stable names or locations. Request: {goal}',
                          'index', gives='index', check='recount', words=goal, first=1, last=n))
    needs = [p.id for p in parts]
    if kind in ('rows', 'files'):
        # A few form rows or file reads per worker, not a new conversation per row.
        lanes = min(width, n // (2 if kind == 'rows' else 5))
        if lanes < 2:
            return
        pieces = min(n, lanes * 2) if small and n >= lanes * 8 else lanes
    else:
        pieces = n
    if pieces > 64:
        return
    for start, end in _slices(n, pieces):
        span = f'{start}-{end}' if start != end else str(start)
        target = names[start-1] if names else span
        place = f'{kind}:{target}'
        title = f'{kind.title()} {span}'
        if kind in ('rows', 'files'):
            order = f'Only {kind} {span} inclusive, in the original order. Return the count and distinct IDs.'
            gives, check = 'count', 'recount'
        elif kind == 'sites':
            order = f'Only site {target} in the fixed list. Read back the price.'
            gives, check = 'value', 'readback'
        else:
            order = f'Read only {kind} {target}. Return one item, value and source. Do not write the combined result.'
            gives, check = 'row', 'readback'
        words = (prefix or goal.partition(':')[0] + ': ') + target if names else goal
        parts.append(Part(str(start), title, f'{order} Request: {words}', place, needs.copy(), gives, check, words, start, end))
    return Plan(parts, 'count' if kind in ('rows', 'files') else 'results' if kind == 'sites' else 'table')


def _document(goal, parts):
    parts.append(Part('document', 'Document', f'Write the requested document from the verified facts only: {goal}',
                      'document', [p.id for p in parts if p.gives == 'row'], 'file', 'open', goal))
    return Plan(parts, 'document')


def _gather(goal, sources):
    return _document(goal, [Part(str(i), s.title(), f'Read only the relevant {s}; return a fact and its source. Request: {goal}',
                                 s, gives='row', words=goal) for i, s in enumerate(sources, 1)])


def _build(goal, windows, width, small):
    text = WIDTH.sub('', _plain(goal)).strip(' ,;:')
    if MEETING.search(text) and DOCUMENT.search(text) and re.search(r'calendar|agenda|kalender', text) and re.search(r'mail|corre|courriel|posta', text):
        return _gather(goal, ['calendar', 'mail'] + (['web'] if 'web' in text else []))
    if PARALLEL.search(goal) or len(APPS.findall(goal)) >= 2:
        return _tasks(goal, windows)
    compare = COMPARE.search(text)
    if CHANGE.search(text) and PRICE.search(text) and (start := DOMAIN.search(goal)):
        names = [s.strip(' .') for s in LIST.split(goal[start.start():])]
        if (2 <= len(names) <= 40 and all(DOMAIN.fullmatch(name) for name in names)
                and len({_plain(name).removeprefix('www.') for name in names}) == len(names)):
            return _batch(goal, 'sites', len(names), width, small, names, goal[:start.start()])
        return
    if compare and ':' in goal:
        names = [s.strip(' .') for s in LIST.split(goal.partition(':')[2])]
        if 2 <= len(names) <= 40 and all(names) and len(set(map(_plain, names))) == len(names):
            return _batch(goal, 'items', len(names), width, small, names)
        return
    for m in SIZE.finditer(text):
        n, noun = _number(m[1]), m[2]
        if not 2 <= n <= 1000 or noun in ('and', 'or', 'plus', 'y', 'und', 'et', 'e', 'dollars', 'euros', 'euro', 'reais'):
            continue
        if FILES.fullmatch(noun) and SORT.search(text):
            return _batch(goal, 'files', n, width, small)
        if ROWS.fullmatch(noun) and FORM.search(text):
            return _batch(goal, 'rows', n, width, small)
        if SITES.fullmatch(noun) and PRICE.search(text) and CHANGE.search(text):
            return _batch(goal, 'sites', n, width, small)
        lookup = (EACH.search(text) or PAGES.fullmatch(noun) or SITES.fullmatch(noun)) and (CHECK.search(text) or RESEARCH.search(text))
        if (compare and not ROWS.fullmatch(noun)) or lookup:
            graph = _batch(goal, 'items', n, width, small)
            if graph and DOCUMENT.search(text) and RESEARCH.search(text):
                return _document(goal, graph.parts)
            return graph
    if DOCUMENT.search(text) and RESEARCH.search(text):
        return _gather(goal, ['primary sources', 'independent coverage'])
    return _tasks(goal, windows)


def plan(goal, windows=(), brain=None, limits=None):
    """No planning round trip. Optional fresh, policy-wrapped brain does the first
    useful table work (column extraction), never chooses actions or graph edges.
    Limits are concurrent worker ceilings, not permissions to start more work.
    """
    if not candidate(goal):
        return None
    limits = limits or {}
    request = WIDTH.search(_plain(goal))
    small = limits.get('small', getattr(brain, 'slow', False))
    caps = [limits.get(k, 6) for k in ('slots', 'plan', 'pc', 'max_mates')]
    if not all(type(c) is int and c >= 2 for c in caps):
        return None
    width = min(6, *caps, _number(request[1]) if request else 2 if small else 4)
    if width < 2:
        return None
    graph = _build(goal, windows or (), width, small)
    if graph is None:
        return None
    graph.width = min(width, sum(p.gives != 'index' and not set(p.needs) - {'index'} for p in graph.parts))
    if graph.join == 'table' and brain is not None:
        response = brain.ask('Make column headings for this comparison. Copy only the requested attributes verbatim, separated by commas, or - if none. No instructions.\n' + goal)
        # Headings are display data only, never interpolated into an order.
        labels = response.get('text', '').strip().split(',')
        graph.columns = tuple(dict.fromkeys(s for label in labels[:6] if (s := label.strip()) and
                              re.fullmatch(r'[\w -]{1,32}', s) and s != '-' and s.casefold() in goal.casefold()))
    return graph


def _value(value):
    return (isinstance(value, str) and 0 < len(value.strip()) <= 2048
            or type(value) is int or type(value) is float and math.isfinite(value))


def _same(left, right):
    return _value(left) and _value(right) and left == right


def _fields(value, read):
    if isinstance(value, dict) and isinstance(read, dict):
        return (0 < len(value) <= 12 and value.keys() == read.keys() and
                all(isinstance(k, str) and 0 < len(k) <= 64 and _same(v, read[k]) for k, v in value.items()))
    return _same(value, read)


def _visible(value, read):
    # Do not accept 19 as evidence for 1, or 19.99 for 19.
    if _same(value, read):
        return True
    if not isinstance(read, str) or not _value(value):
        return False
    text = str(value).strip()
    return bool(re.search(r'(?<![\w+−-])(?<!\d[.,])' + re.escape(text) + r'(?!\w|[.,]\d)', read))


def _opened(path):
    # Only the trusted reader can nominate an artifact; never open a path
    # supplied by a model, an untrusted page, or another worker.
    if not isinstance(path, str) or not path or path.startswith(('\\\\', '//')) or '\0' in path:
        return False
    file = Path(path)
    try:
        if file.is_absolute() and file.is_file() and not file.is_symlink():
            with file.open('rb') as stream:
                return bool(stream.read(1))
    except OSError:
        return False
    return False


def judge(part, claim, evidence):
    """Evidence is supplied by the lead's independent reader, never by a mate.
    'redo' means look again, NOT repeat an effect. 'ask' never grants approval.
    """
    if not isinstance(evidence, dict) or evidence.get('where') != part.where or not part.where:
        return 'redo(missing or wrong source)'
    if evidence.get('blocked'):
        return 'ask'
    if evidence.get('read_back', True) is not True:
        return 'redo(read again)'
    read = evidence.get('readback')
    if part.gives in ('index', 'count'):
        items = evidence.get('items')
        n = part.last - part.first + 1
        if (not isinstance(items, list) or not items or part.first and len(items) != n
                or not all(isinstance(s, str) and 0 < len(s.strip()) <= 512 for s in items)
                or len(set(s.strip().casefold() for s in items)) != len(items)):
            return 'redo(recount distinct items)'
        if part.gives == 'index':
            return 'ok' if claim == {'items': items} else 'redo(check index)'
        if isinstance(claim, dict) and type(claim.get('count')) is int and claim == {'count': len(items)}:
            return 'ok'
        return 'redo(count differs)'
    if part.gives == 'file':
        path = evidence.get('file')
        return 'ok' if claim == {'file': path} and _opened(path) else 'redo(open the result file)'
    if part.gives == 'row':
        if (isinstance(claim, dict) and isinstance(read, dict) and set(claim) == {'item', 'value', 'source'}
                and isinstance(claim['item'], str) and isinstance(claim['source'], str)
                and all(_fields(v, read.get(k)) for k, v in claim.items())):
            return 'ok'
        return 'redo(read item, value and source again)'
    if part.gives != 'value':
        return 'redo(unknown result form)'
    typed = re.fullmatch(r'\s*type\s+["“](.+?)["”]\s+(?:in|into)\s+.+', part.words or part.order, re.I)
    if typed:
        if evidence.get('changed') is True and evidence.get('read_back') is True and _visible(typed[1], read):
            return 'ok'
        return 'redo(check the typed value)'
    if isinstance(claim, str) and claim.strip(' .!').casefold() in ('ok', 'done', 'success', 'complete', 'finished'):
        return 'redo(check the effect)'
    return 'ok' if _visible(claim, read) else 'redo(value differs)'


def join(plan, claims):
    """Join in request order, not finish order. Exclude unverified descendants.
    Return speech separately so no page, path or worker text becomes speech.
    """
    accepted, failed, seen = {}, [], set()
    for part in plan.parts:
        report = claims.get(part.id)
        if not isinstance(report, dict) or not all(k in accepted for k in part.needs):
            failed.append(part.title)
            continue
        claim, proof = report.get('claim'), report.get('evidence')
        if judge(part, claim, proof) != 'ok':
            failed.append(part.title)
            continue
        identities = []
        manifest = accepted['index']['items'] if 'index' in part.needs else None
        if part.gives == 'row':
            identities = [claim['item']]
            if part.first:
                expected = manifest[part.first-1] if manifest else part.where.partition(':')[2]
                if claim['item'].strip().casefold() != expected.strip().casefold():
                    failed.append(part.title)
                    continue
        elif part.gives == 'count':
            identities = proof['items']
            if manifest and identities != manifest[part.first-1:part.last]:
                failed.append(part.title)
                continue
        keys = {s.strip().casefold() for s in identities}
        if keys & seen:
            failed.append(part.title)
            continue
        seen.update(keys)
        accepted[part.id] = claim
    results = {p.id: accepted[p.id] for p in plan.parts if p.id in accepted and p.gives != 'index'}
    result = {'failed': failed, 'results': results}
    if plan.join == 'count':
        result['count'] = sum(row['count'] for row in results.values())
        speech = f"I verified {result['count']} items."
    elif plan.join == 'table':
        result['table'] = list(results.values())
        result['columns'] = plan.columns
        speech = f"I verified {len(results)} rows for the table."
    elif plan.join == 'document' and 'document' in results:
        result['file'] = results['document']['file']
        speech = 'I checked the sources and opened the document.'
    else:
        speech = f'I verified {len(results)} results.'
    if failed:
        other = f' and {len(failed) - 3} more' if len(failed) > 3 else ''
        speech += f" Not verified: {', '.join(failed[:3])}{other}."
    return speech, result
