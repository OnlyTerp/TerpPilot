"""What he wants made of the table or the notes in front, and the facts that a table gives. drafting.py makes it. Source files are read only."""
import collections
import re
import unicodedata

import office
import workbook
from pc import Trouble


def vocab(words):
    return frozenset(words.split())


# The topic of the notes can be anything. Constrain the requested action, number,
# and destination instead of asking every word in a project name to be known.
OFFER = vocab("offer proposal quotation quote bid estimate tender")
DECK = vocab("slides slide deck presentation powerpoint")
PAPERS = {"letter": vocab("letter"), "report": vocab("report"), "minutes": vocab("minutes"), "checklist": vocab("checklist checklists")}
HERE = vocab("this these it notes note here document text table sheet page selection draft them")
HEADINGS = vocab("heading headings headers titles subheadings")
MATCH = vocab("match same consistent uniform uniformly alike identical standardize standardise unify normalize "
              "normalise harmonize harmonise consistently align aligned consistency uniformity")
SHORTEN = vocab("shorter shorten trim tighten tighter condense reduce compress abridge pare prune briefer concise succinct")
CREATE = vocab("make turn put convert transform write prepare create draft generate build give draw compose "
               "shape organize lay summarize summarise distill split break present package craft whip design structure "
               "compile do spin set get use need want format take pull form assemble produce")
COPY = vocab("put place bring drop insert copy add paste take pull transfer include import get show use pop stick "
             "embed display grab carry")
EDIT = vocab("make fix align standardize standardise unify normalize normalise harmonize harmonise match format "
             "synchronize sync give get set keep apply use ensure adjust tidy bring change clean style need want")
BLOCK = vocab("not don't dont never can't cannot except instead exclude unless cancel stop avoid skip then "
              "why how whether should explain read tell review check compare undo "
              "send share email upload publish post print save export overwrite replace move delete remove clear "
              "pay buy sign push merge run execute download attach forward link links")
COUNT = re.compile(r"\b(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|first|second|third|fourth|fifth)\b")
POSITION = re.compile(r"\b(?:slide (?:number )?([1-9]|one|two|three|four|five|six|seven|eight|nine)|(first|second|third|fourth|fifth) slide)\b")
MENTION = re.compile(r"\b(?:" + "|".join(sorted(OFFER | DECK | HEADINGS | SHORTEN | set().union(*PAPERS.values()) | {"cut", "boil", "wordy", "fewer"})) + r")\b")
THING = r"(?:(?:the|this|that|my|these) )?(?:(?:whole|entire|new) )?(?:slides?|deck|presentation|offer|proposal|letter|report|minutes|checklist|draft|thing|text|wording|everything|it|this|that)"
WHERE = r"(?:slide (?:number )?(?P<n>\d\d?|" + "|".join(office.reflex.NUMBERS) + r")|the (?P<nth>first|second|third|fourth|fifth|last) slide)"
TONE = (r"(?:(?:a (?:bit|little|lot)|much|even|slightly|way) )?(?:(?:more|less) (?:serious|formal|casual|friendly|playful|fun|personal|professional|direct|confident|concise|wordy|technical|text|words|bold|sober|colou?rful|warm|punch|detailed|crowded)"
        r"|punchier|shorter|simpler|clearer|bolder|warmer|friendlier|calmer|stronger|tighter|snappier|lighter)")
OURS = r"(?:in|with|to|use|into|using) (?:our|my|the company) (?:(?:own|company|brand|corporate|house) )?(?:colou?rs?|brand(?:ing)?|look|style|template|logo|design|fonts?)"
CHANGES = [re.compile(x) for x in (
    rf"(?:make|get|turn|give|put|keep|do|rewrite|redo|set) (?:{THING}|{WHERE})(?: (?:be|sound|look|feel|read))? {TONE}(?: and {TONE})?(?: please)?", rf"{TONE}(?: and {TONE})?(?: (?:on|in|for) (?:{WHERE}|{THING}))?(?: please)?",
    rf"(?:put|make|do|redo|show|get|set|turn|change) {THING} {OURS}(?: please)?", rf"(?:put {THING} in|make {THING}|use|take|with|in|change {THING} to) (?:(?:the|our|my) )?(?:colou?rs? [0-9a-f]{{6}}|(?=[0-9]*[a-f])(?=[a-f]*[0-9])[0-9a-f]{{6}})(?: please)?", rf"(?:make|do|redo) {THING} (?:look )?(?:like|match) (?:our|my) (?:\w+ )?(?:template|brand|colou?rs?|style)(?: please)?", rf"{OURS}(?: please)?",
    rf"(?:add|write|give me|make|put in) (?:(?:some|short|brief|the|me) )*(?:speaker|speaking|presenter) notes(?: (?:to|for|on|under) (?:{WHERE}|(?:each|every|all)(?: of)?(?: the)? slides?|{THING}))?(?: please)?")]


def change(text):
    """An order about the draft in front: "less text", "make slide 3 punchier", "in our colours". Which slide, if he named one."""
    m = next(filter(None, (p.fullmatch(text) for p in CHANGES)), None)
    if not m or not m.groupdict().get("n") and re.search(r"\b(?:shorter|tighter|less wordy|more concise)\b", text):        # that has a way of its own in a document
        return None
    n, nth = m.groupdict().get("n"), m.groupdict().get("nth")
    n = -1 if nth == "last" else ("first", "second", "third", "fourth", "fifth").index(nth) + 1 if nth else int(n) if n and n.isdigit() else office.reflex.NUMBERS.get(n)
    return {"draft": "change", **({"slide": n} if n else {})}


def request(text):
    if order := change(text):
        return order
    if not MENTION.search(text):
        return None
    # The user may describe what *they* will do. Never infer permission for
    # delivery, or ignore a second instruction elsewhere in the same request.
    text = re.sub(r"\b(?:i|we) (?:can|could|will|plan to|need to) (?:send|email|attach(?: to an email)?)\b", "for later", text)
    text = re.sub(r"\b(?:and|but) (?:don't|do not) (?:change|alter|invent|add|lose) (?:any |the |new )*(?:facts|figures|details|numbers|amounts)$", "", text)
    text = text.replace("move a copy of ", "copy ")
    text = re.sub(r"\b(for (?:\w+ ){0,3})review\b", r"\1meeting", text)
    text = re.sub(r"^read ((?:\w+ ){0,6}notes) (?:and |then )(?=make |turn |create |write |build )", r"use \1 ", text)
    # Taking the source and placing it is one copy, not two permissions.
    text = re.sub(r"^((?:use|take|grab|pull|pick up) (?:\w+ ){0,12}(?:notes|chart|graph|table|sheet|spreadsheet|workbook)) and (?=put |place |make |turn |create |insert |copy |write )", r"\1 ", text)
    words = set(text.split())
    if (len(words) > 36 or words & BLOCK or text.startswith(("are ", "is ", "do the ", "can i ", "have ", "i have ", "was ", "does ", "would "))
            or re.search(r"\band (?:also |then )?(?:make|turn|create|add|put|change|edit|update|open|insert|copy|write|give|format|shorten)\b", text)):
        return None
    counts = COUNT.findall(text)
    kinds = words & {"chart", "graph", "table"}
    if "slide" in words and kinds:
        pos = POSITION.search(text)
        if pos and len(kinds) == len(counts) == 1 and words & COPY and not words & {"duplicate", "another", "different", "new"}:
            digit, ordinal = pos.groups()
            n = ("", "first", "second", "third", "fourth", "fifth").index(ordinal) if ordinal else int(digit) if digit.isdigit() else office.reflex.NUMBERS[digit]
            return {"draft": "table" if "table" in kinds else "chart", "slide": n}
        return None
    if words & HEADINGS:
        whole = not COUNT.search(re.sub(r"\b(?:one|1) page\b", "", text))
        command = text.startswith("match ") or words & EDIT - {"match"}
        if command and words & MATCH and whole and not words & {"only", "bigger", "smaller", "color", "colour"}:
            return {"draft": "headings"}
        return None
    several = [n for n in counts if n not in ("one", "1") and not re.search(rf"\b{n} (?:minutes?|hours?|pages?)\b", text)]
    if words & {"slides", "deck", "presentation"} and not words & {"pager", "page", "pages"} and not words & SHORTEN - {"summarize", "condense"}:
        n = number(several[0]) if several else None
        if len(several) == 1 and n and 2 <= n <= 15 and (words & CREATE or re.match(r"\w+ slides\b", text)):
            return {"draft": "slides", "count": n}
        if not counts and words & CREATE and words & HERE and not words & {"existing", "theme", "background"}:
            return {"draft": "slides"}
        return None
    if words & OFFER and words & CREATE and not words & DECK and not words & {"sheet", "spreadsheet"}:
        page = re.search(r"\b(?:one|1|single) (?:page|pager)\b", text)
        if page and not set(counts) - {"one", "1"} or not counts and "notes" in words and not words & SHORTEN:
            return {"draft": "offer"}
    if words & CREATE and words & HERE and not words & DECK and not kinds and not several:
        paper = [k for k, names in PAPERS.items() if words & names]
        if len(paper) == 1 and re.search(rf"\b(?:into|to|as|a|an|the|make|write|draft|create|prepare) (?:\w+ ){{0,3}}{paper[0]}\b", text) and not re.search(rf"\b(?:this|that|my|the) {paper[0]}\b(?! (?:from|out|of|to))", text):
            return {"draft": paper[0]}
    compact = words & SHORTEN or re.search(r"\b(?:cut (?:\w+ ){0,3}(?:down|back)|boil (?:\w+ ){0,2}down|less wordy|fewer words)\b", text)
    if (compact and not counts and not kinds and not words & HEADINGS
            and not words & {"price", "fee", "budget", "deadline", "size", "width", "height", "font", "duration", "time", "video", "image", "picture"}
            and (words & {"this", "that", "it", "draft", "document", "proposal", "offer", "wording", "text", "words", "copy", "writing",
                          "version", "passage", "paragraph", "selection", "section", "doc", "content", "slides", "deck", "presentation"}
                 or text in {"shorter", "shorten", "more concise", "tighter", "briefer"})):
        return {"draft": "shorter"}


def number(word):
    return int(word) if word.isdigit() else office.reflex.NUMBERS.get(word)


NOUNS = dict(PAPERS, slides=DECK, offer=OFFER, summary=vocab("summary summarize summarise recap"), change=vocab(""))
# The planner knows every language, and here only the thing, a way to make it and no other order are looked for: German, Spanish, French, Italian, Portuguese, Dutch
ABROAD = dict(slides=vocab("folien prasentation praesentation diapositivas presentacion diapositives diaporama presentation presentazione diapositive apresentacao slides presentatie dias"),
              offer=vocab("angebot kostenvoranschlag oferta presupuesto cotizacion devis offre offerta preventivo orcamento proposta offerte"), letter=vocab("brief anschreiben carta lettre courrier lettera"),
              report=vocab("bericht informe rapport relazione relatorio verslag"), minutes=vocab("protokoll acta verbale ata notulen"), checklist=vocab("checkliste checklist"), summary=vocab("zusammenfassung resumen resume riassunto resumo samenvatting"))
MAKES = vocab("mach mache machen erstell erstelle erstellen schreib schreibe schreiben bau baue verwandle bereite haz hazme crea crear creame escribe escribeme prepara convierte fais faire cree creer ecris redige transforme "
              "fai fammi scrivi trasforma faz faca crie cria escreva escreve prepare maak schrijf")
OTHERWISE = vocab("nicht nie kein keine keinen schick schicke schicken send sende senden mail maile druck drucke losch losche loesche speicher speichere uberschreibe no nunca envia enviar enviale manda borra elimina imprime guarda sobrescribe "
                  "ne pas jamais envoie envoyer supprime enregistre non mai invia stampa cancella salva nao envie apague imprima niet stuur verwijder bewaar")
ASKING = re.compile(r"(?:what|who|when|where|why|how|which|is|are|was|were|does|did|do i|read|tell me|show me|find|count)\b")


def asked(goal, act):
    """Did he want this? A new draft and a new version of one are files of their own, so any wording that names the thing and a way to make it will do. The planner's word alone never does."""
    text = office.reflex.plain(goal)
    if (request(text) or {}).get("draft") == act or workbook.request(text) == act:
        return True
    folded = set(re.findall(r"\w+", "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))))
    if folded & ABROAD.get(act, set()) and folded & MAKES and not folded & OTHERWISE:
        return True
    words = set(re.sub(r"\b(to|that|which) (?:compare|explain|tell|review|check|read)\b", r"\1 show", text).split())        # what the slides are for, and no other order
    if act not in NOUNS or words & BLOCK:
        return False
    return not ASKING.match(text) if act == "change" else bool(words & NOUNS[act] and words & (CREATE | NOUNS["summary"]))


BRIEF = {"in order to": "to", "at this point in time": "now", "at the present time": "now", "due to the fact that": "because", "in the event that": "if",
         "for the purpose of": "for", "a total of": "", "in the amount of": "", "has the ability to": "can", "as a result of": "because of", "prior to": "before",
         "please note that": "", "please be advised that": "", "it is important to note that": "",
         "each and every": "each", "on a daily basis": "daily", "on a weekly basis": "weekly", "on a monthly basis": "monthly",
         "for the duration of": "during", "by means of": "by", "during the course of": "during", "in addition to": "besides",
         "the fact that": "that", "with regard to": "about", "in the near future": "soon", "as soon as possible": "ASAP"}
FILLER = re.compile(r"(?i)\b(" + "|".join(BRIEF) + r")\b ?")


def concise(text):
    def replace(m):
        word = BRIEF.get(m[1].casefold(), m[1])
        if not word:
            return ""
        return (word[:1].upper() + word[1:] if m[1][0].isupper() else word) + (" " if m[0].endswith(" ") else "")
    out = FILLER.sub(replace, text)
    if out and out[0].islower() and text[0].isupper():
        out = out[:1].upper() + out[1:]
    return out if out.strip() and len(out) < len(text) else text


def short(text, limit=175):
    text = workbook.clean(text)
    return text if len(text) <= limit else text[:limit - 3].rsplit(" ", 1)[0] + "..."


def figures(table):
    """Five independently useful sections. Do not turn sales into debt without payment data."""
    money = workbook.money
    count = sum(1 for _ in table.rows())
    amount, when, due, balance, customer = (table.col(k, True) for k in ("amount", "date", "due", "balance", "customer"))
    owing = balance is not None or amount is not None and any(table.col(k, True) is not None for k in ("paid", "status"))
    sections = [("Overview", f"{count:,} rows in {office.called(table.box)}. Fields: {', '.join(map(str, table.head))}.")]
    if amount is not None:
        table.one_currency()
        total = sum(table.number(y, row, amount) for y, row in table.rows())
        sections.append((str(table.head[amount]), f"Total: {money(total)}. Average per row: {money(total / count)}."))
    if (when is not None or due is not None) and (amount is not None or balance is not None):
        totals, date, value = table.months()
        peak = max(totals, key=totals.get)
        sections.append((f"{table.head[value]} by {table.head[date]}", f"Peak: {peak} at {money(totals[peak])}. Latest: " + "; ".join(f"{m}: {money(totals[m])}" for m in sorted(totals)[-4:])))
    if owing:
        outstanding = sum(left for _, _, left in table.balances())
        sections.append(("Balances", f"Net outstanding: {money(outstanding)}. " + (table.debtor() if customer is not None else "")))
        if due is not None:
            late = table.overdue()
            sections.append(("Overdue", f"{len(late):,} past due. Outstanding on those rows: {money(sum(v for _, v in late))}."))
    for i, heading in enumerate(table.head):
        if len(sections) == 5:
            break
        values = collections.Counter(workbook.clean(row[i]) for _, row in table.rows() if row[i] != "")
        if values:
            sections.append((str(heading), f"{len(values):,} distinct values. Most frequent: " + "; ".join(f"{k} ({n:,})" for k, n in values.most_common(3))))
    return sections


def extracts(app):
    """Keep complete sentences in reading order; favour those sharing the document's main terms."""
    marked = app.marked()
    lines = list(map(app.words, marked)) if marked else app.text()
    sentences = list(dict.fromkeys(workbook.clean(s) for line in lines for s in re.split(r"(?<=[.!?])\s+|[\r\n]+", line) if s.strip()))
    if not sentences:
        raise Trouble("select some text to summarize")
    count = min(5, len(sentences))
    keywords = [set(re.findall(r"[^\W\d_]{5,}", s.casefold())) for s in sentences]
    freq = collections.Counter(word for words in keywords for word in words)
    sections = []
    for i in range(count):
        group = range(i * len(sentences) // count, (i + 1) * len(sentences) // count)
        pick = max(group, key=lambda n: sum(freq[w] for w in keywords[n]) / max(1, len(keywords[n])) ** .5)
        sections.append((short(sentences[group.start], 45), sentences[pick]))
    return sections


Result = collections.namedtuple("Result", "app label message back")
