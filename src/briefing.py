"""Editable reports made from the front table or document. Source files are read only."""
import collections
import re

from deskwork import vocab
import office
import workbook
from pc import Trouble


# A closed vocabulary: a destination, negation, second command or different quantity
# must not get lost just because the request also mentions slides.
HERE = vocab("a an the my our me us this that it these those here for in from of on to as with into using based out "
             "and please open current selected highlighted all just active document doc draft presentation deck word writer "
             "powerpoint power point impress text slide slides offer proposal")
NOTES = HERE | vocab("use take turn convert transform write prepare make create draft generate build give draw compose "
                     "put together pull format shape organize lay condense summarize distill split break work arrange present "
                     "package craft whip design structure compile do spin set up down i want need i'd like can you "
                     "one 1 page pager single five 5 new business sales client commercial formal professional concise short "
                     "simple brief clean editable docx pptx quote quotation some following rough meeting project notes note "
                     "selection outline points bullet list content material information sheet table data spreadsheet file "
                     "ready template style fit only exactly long total that's across over")
HEADINGS = HERE | vocab("match fix align standardize standardise unify normalize normalise harmonize even clean up format style "
                        "synchronize sync give get set keep apply use ensure adjust tidy bring make across throughout whole "
                        "entire section every each headings headers titles look looks styles styling font fonts size formatting "
                        "same consistent consistently uniform uniformly matches like other have identical appearance alike "
                        "so they them their common single share be are formatted styled way one more visually equal line")
SHORTER = HERE | vocab("make shorten trim tighten condense cut reduce compress rewrite edit pare boil brief give keep use "
                       "whole entire bit little some more version down up back even much shorter short tighter briefer concise "
                       "compact succinct wording words fewer less wordy length keeping without losing changing any key details "
                       "facts important essential information meaning numbers points but same intact preserve retaining")
TRANSFER = HERE | vocab("put place bring drop insert copy add paste take pull transfer include import get show use pop stick "
                        "embed display grab carry over onto at sheet spreadsheet workbook excel calc marked data chart graph "
                        "table number directly right editable object first second third fourth fifth one two three four five "
                        "six seven eight nine 1 2 3 4 5 6 7 8 9")
SLIDE_NUMBERS = vocab("first second third fourth fifth one two three four five six seven eight nine 1 2 3 4 5 6 7 8 9")


def request(text):
    words = set(text.split())
    if text.startswith(("are ", "is ", "do the ", "can i ", "have ", "was ", "does ", "would ")):
        return None
    if words <= HEADINGS and words & {"headings", "headers", "titles"} and words & {
            "match", "same", "consistent", "uniform", "uniformly", "alike", "identical", "standardize", "standardise",
            "unify", "normalize", "normalise", "harmonize", "consistently"}:
        return {"draft": "headings"}
    if words <= SHORTER and words & {"shorter", "shorten", "trim", "tighten", "condense", "tighter", "briefer", "concise", "succinct"}:
        return {"draft": "shorter"}
    if "slide" in words and words <= TRANSFER:
        numbers = re.findall(r"\b(?:slide (?:number )?([1-9]|one|two|three|four|five|six|seven|eight|nine)|(first|second|third|fourth|fifth) slide)\b", text)
        kinds = words & {"chart", "graph", "table"}
        if len(numbers) == len(kinds) == 1 and len(words & SLIDE_NUMBERS) == 1:
            digit, ordinal = numbers[0]
            n = ("", "first", "second", "third", "fourth", "fifth").index(ordinal) if ordinal else int(digit) if digit.isdigit() else office.reflex.NUMBERS[digit]
            return {"draft": "table" if "table" in kinds else "chart", "slide": n}
    if not words <= NOTES:
        return None
    if words & {"offer", "proposal", "quote", "quotation"} and words & {"one", "1", "single", "notes"} and not words & {
            "slide", "slides", "presentation", "deck", "powerpoint", "five", "5", "sheet", "spreadsheet"}:
        return {"draft": "offer"}
    if words & {"five", "5"} and words & {"slide", "slides", "deck", "presentation"} and not words & {"page", "one", "1", "pager"}:
        return {"draft": "slides"}


def asked(goal, act):
    text = office.reflex.plain(goal)
    return (request(text) or {}).get("draft") == act or workbook.request(text) == act or (
        act == "summary" and re.search(r"\b(?:summary|summari[sz]e|recap)\b", text))


Plan = collections.namedtuple("Plan", "parts warning")
MISSING = re.compile(r"(?i)\b(?:tbd|tba|tbc|unknown|missing|pending|unconfirmed|unspecified|to be (?:set|determined|confirmed|decided)|not (?:set|known|provided|given|specified|available|confirmed))\b|_{2,}|\?{2,}")
COST = re.compile(r"(?i)\b(?:price|pricing|amount|cost|budget|bid|deposit|quote|rate|fee|fees|total|compensation|salary|pay|payment)\b|[$€£¥]|\b(?:usd|eur|gbp|dollars|euros)\b")
AMOUNT = re.compile(r"(?i)\d|\b(?:free|no charge|included|none|zero|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand)\b")
LABEL = re.compile(r"^([^:]{1,45}):(?:\s+|$)(.*)")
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


def price_line(head, body):
    label = r"(?i)\b(?:price|pricing|cost|fee|rate|fees|quote|bid|salary|compensation|total)\b"
    return re.search(label, head) or re.search(label, body) and re.search(r"(?i)\d|\b(?:free|no charge)\b", body)


def notes(lines, kind):
    """Keep the original labels, amounts, qualifications and order. Never fill a gap with model prose."""
    slides = kind == "slides"
    entries = [workbook.clean(s) for line in lines for s in line.splitlines() if s.strip()]
    if slides and len(entries) < 5:
        entries = [s for line in entries for s in re.split(r"(?<=[.!?;])\s+", line)]
    if not entries or slides and len(entries) < 5:
        raise Trouble("select five points for the slides" if slides else "select the notes for the offer")
    if len(entries) > 24 or sum(map(len, entries)) > 4000:
        raise Trouble("select a shorter passage so all the details fit")
    parts, missing = [], []
    for line in entries:
        match = LABEL.fullmatch(line)
        head, body = (match[1].strip(), match[2]) if match else ("", line)
        numeric = (COST.search(head) and not re.search(r"(?i)\b(?:terms|method|schedule|conditions)\b", head)
                   or head.casefold() in ("quantity", "units", "count") or re.search(r"[$€£¥]\s*$", body))
        if not body or body in ("?", "-", "—") or MISSING.search(body) or numeric and not AMOUNT.search(body):
            missing.append(head or "details")
            body = (body + " " if body else "") + "[not provided]"
        parts.append((head, body))
    # "Save $80" is a saving, not an offer price. Only a price label or an
    # explicit statement about the price can supply that term.
    if not slides and not any(price_line(h, b) for h, b in parts):
        missing.append("price")
        parts.append(("Price", "[not provided]"))
    if slides:
        groups = []
        for i in range(5):
            group = parts[i * len(parts) // 5:(i + 1) * len(parts) // 5]
            head, body = group[0]
            if not head:
                # Don't repeat a quantity or turn a fragment into an assertion.
                lead, sep, rest = body.partition(" — ")
                if sep and rest and len(lead) <= 45:
                    head, body = lead, rest
                else:
                    head = "Notes"
            rest = [f"{h}: {b}" if h else b for h, b in group[1:]]
            groups.append((head, " ".join([body, *rest])))
        parts = groups
    warning = "Missing: " + ", ".join(dict.fromkeys(missing)) + "." if missing else ""
    return Plan(parts, warning)


def grounded(source, parts):
    import facts
    text = " ".join(v for pair in parts for v in pair)
    measure = re.compile(r"[-+−]?[£$€¥]?\d+(?:[.,:/-]\d+)*%?")
    if set(measure.findall(text)) - set(measure.findall(source)) or facts.measured(text).keys() - facts.measured(source).keys():
        raise Trouble("a number in the draft is not in the selected notes")
    must, _, extra = facts.turned(source, text, "summary")
    if must or extra:
        raise Trouble("the draft changes a fact from the notes")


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


Result = collections.namedtuple("Result", "app label message back expected", defaults=[None])


def appearance(source, out):
    """Start with the user's default template. Use the source's named styles for a Writer offer."""
    if isinstance(source, office.Writer):
        origin = source.doc.getStyleFamilies().getByName("ParagraphStyles")
        target = out.doc.getStyleFamilies().getByName("ParagraphStyles")
        for name in ("Title", "Heading 2", "Text body"):
            old, new = origin.getByName(name), target.getByName(name)
            for prop in ("CharFontName", "CharHeight", "CharWeight", "CharColor"):
                value = getattr(old, prop)
                if value != getattr(new, prop):
                    setattr(new, prop, value)
    elif isinstance(source, office.Word):
        for name in ("title", "heading 2", "text"):
            key = office.Word.STYLES[name]
            old, new = source.doc.Styles.Item(key).Font, out.doc.Styles.Item(key).Font
            for prop in ("Name", "Size", "Bold", "Italic", "Color"):
                value = getattr(old, prop)
                if value != getattr(new, prop):
                    setattr(new, prop, value)


def terms(out, rows):
    if isinstance(out, office.Writer):
        body = out.doc.getText()
        table = out.doc.createInstance("com.sun.star.text.TextTable")
        table.initialize(len(rows), 2)
        body.insertTextContent(body.getEnd(), table, False)
        for n, pair in enumerate(rows, 1):
            for col, value in zip("AB", pair):
                cell = table.getCellByName(f"{col}{n}")
                cell.setString(value)
                cur = cell.createTextCursor()
                cur.gotoEnd(True)
                cur.ParaStyleName = "Text body"
                if col == "A":
                    cur.CharWeight = 150.0
                if cell.getString() != value:
                    raise Trouble("Writer changed a value in the table")
    else:
        here = out.doc.Content.End - 1
        table = out.doc.Tables.Add(out.doc.Range(here, here), len(rows), 2)
        for n, pair in enumerate(rows, 1):
            for col, value in enumerate(pair, 1):
                cell = table.Cell(n, col).Range
                cell.Text = value
                if col == 1:
                    cell.Font.Bold = True
                if cell.Text.rstrip("\r\x07") != value:
                    raise Trouble("Word changed a value in the table")


def offer(source, out, parts, title):
    if any(s.strip() for s in out.text()):
        raise Trouble("the default template already has text. Choose a blank one with your styles")
    with out.turn(title):
        appearance(source, out)
        out.add("Offer", "title", "end")
        table = []
        for head, body in parts:
            if COST.search(head) or price_line(head, body) or re.search(r"(?i)\b(?:delivery|date|timing|terms|deadline|deposit|quantity|schedule|duration|validity)\b", head):
                table.append((head or "Details", body))
            else:
                if head:
                    out.add(head, "heading 2", "end")
                out.add(body, "text", "end")
        out.add("Terms", "heading 2", "end")
        terms(out, table)
    kept = out.kept()
    return lambda: out.back(title, kept)


def summary(out, parts, title):
    with out.turn(title):
        out.add("Summary", "title", "end")
        for head, text in parts:
            out.add(head, "heading 2", "end")
            out.add(text, "text", "end")
        if out.text() != ["Summary"] + [v for pair in parts for v in pair]:
            raise Trouble("the document did not keep the report as written")
    kept = out.kept()
    return lambda: out.back(title, kept)


def impress(out, parts, title):
    pages, frame = out.doc.getDrawPages(), out.ctl.getFrame()
    commands = out.made.createInstance("com.sun.star.frame.DispatchHelper")
    # insertNewByIndex bypasses native undo. Insert pages through the new draft's own frame
    # so one undo restores the untouched starter slide, including its original layout.
    starter = pages.getByIndex(0)
    if pages.getCount() != 1 or any(starter.getByIndex(j).getString() for j in range(starter.getCount())):
        raise Trouble("choose a blank presentation template with just one starter slide")
    with out.turn(title):
        for i, pair in enumerate(parts, 1):
            commands.executeDispatch(frame, ".uno:InsertPage", "", 0, [])
            slide = out.ctl.getCurrentPage()
            if slide.Number != i + 1:
                raise Trouble("Impress did not insert a new slide")
            slide.Layout = 1                  # the template's title and content placeholders
            fields = {slide.getByIndex(j).getShapeType().split(".")[-1]: slide.getByIndex(j) for j in range(slide.getCount())}
            for field, text in zip(("TitleTextShape", "OutlinerShape"), pair):
                if field not in fields:
                    raise Trouble("choose a template with title and content placeholders")
                shape = fields[field]
                shape.setString(text)
                if shape.getString() != text:
                    raise Trouble("Impress did not keep the slide text")
        out.ctl.setCurrentPage(starter)
        if out.ctl.getCurrentPage().Number != 1 or any(starter.getByIndex(j).getString() for j in range(starter.getCount())):
            raise Trouble("the starter slide changed")
        commands.executeDispatch(frame, ".uno:DeletePage", "", 0, [])
        if pages.getCount() != len(parts):
            raise Trouble("Impress did not keep the five slides")
    return lambda: out.back(title) and pages.getCount() == 1


def powerpoint(prog, parts):
    prog.Visible = True
    deck = prog.Presentations.Add()
    prog.StartNewUndoEntry()
    for i, (head, body) in enumerate(parts, 1):
        slide = deck.Slides.Add(i, 2)         # ppLayoutText
        slide.Shapes.Title.TextFrame.TextRange.Text = head
        slide.Shapes.Placeholders.Item(2).TextFrame.TextRange.Text = body

    def contents():
        return [(deck.Slides.Item(n).Shapes.Title.TextFrame.TextRange.Text,
                 deck.Slides.Item(n).Shapes.Placeholders.Item(2).TextFrame.TextRange.Text) for n in range(1, deck.Slides.Count + 1)]
    if contents() != parts:
        raise Trouble("PowerPoint did not keep all five slides")
    prog.StartNewUndoEntry()
    def back():
        if prog.ActiveWindow.HWND != deck.Windows.Item(1).HWND or contents() != parts:
            return False
        prog.CommandBars.ExecuteMso("Undo")
        return deck.Slides.Count == 0
    return deck, back


def written(sections, slides):
    """Planner text is literal data. Reject rather than silently cutting its conclusion."""
    if not isinstance(sections, list) or not (5 if slides else 1) <= len(sections) <= 5:
        raise Trouble("write five sections for slides or one to five for a summary")
    for pair in sections:
        if not isinstance(pair, list) or len(pair) != 2 or any(
                not isinstance(s, str) or not s.strip() or len(s) > limit or not s.isprintable()
                for s, limit in zip(pair, (45, 175))):
            raise Trouble("each section needs a short heading (45 characters) and one paragraph (175 characters)")
    return [tuple(pair) for pair in sections]


def create(app, act, title, sections, offline):
    slides, note = act == "slides", ""
    if hasattr(app, "sheet"):
        box = workbook.selection(app)
        parts = figures(workbook.Table(box, app.values(box)))
    elif offline and act == "summary":
        parts = extracts(app)
        note = "Offline: I used extracts from the document. "
    else:
        marked = app.marked()
        lines = list(map(app.words, marked)) if marked else app.text()
        if act == "summary":
            parts = written(sections, False)
            grounded("\n".join(lines), parts)
        else:
            parts, note = notes(lines, act)
            if sections is not None and written(sections, slides) != parts:
                raise Trouble("let me take the words directly from the notes")
    if slides and len(parts) != 5:
        raise Trouble("select enough material for five distinct slides")
    if isinstance(app, office.Libre):
        desktop = app.made.createInstance("com.sun.star.frame.Desktop")
        kind = "simpress" if slides else "swriter"
        doc = desktop.loadComponentFromURL(f"private:factory/{kind}", "_blank", 0, [])
        out = (office.Impress if slides else office.Writer)(app.made, doc, doc.getCurrentController())
        if slides:
            back = impress(out, parts, title)
    elif slides:
        prog = office.late.Dispatch("PowerPoint.Application")
        deck, back = powerpoint(prog, parts)
        out = office.PowerPoint(deck.Windows.Item(1))
    else:
        prog = office.late.Dispatch("Word.Application")
        doc = prog.Documents.Add()
        prog.Visible = True
        out = office.Word(doc.ActiveWindow)
    if not slides:
        back = offer(app, out, parts, title) if act == "offer" else summary(out, parts, title)
    expected = parts if slides else [[act.title(), *(s for pair in parts for s in pair if s)]]
    message = {"offer": "Made a one-page offer.", "summary": "Made a summary.", "slides": "Made five slides."}[act]
    return Result(out, "the new draft", f"{message} {note}".strip(), back, expected)
