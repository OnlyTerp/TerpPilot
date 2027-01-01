"""New, unsaved reports from the front table or document. Source files are read only."""
import collections
import re

import office
import workbook
from pc import Trouble


def short(text, limit=175):
    text = workbook.clean(text)
    return text if len(text) <= limit else text[:limit - 3].rsplit(" ", 1)[0] + "..."


def plain(value):
    """What a cell shows, also from a program that keeps every number with a fraction: 3 and not 3.0."""
    return f"{value:.15g}" if isinstance(value, float) else workbook.clean(value)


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
        values = collections.Counter(text for _, row in table.rows() if (text := plain(row[i])))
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


def summary(out, parts, title):
    with out.turn(title):
        out.add("Summary", "title", "end")
        for head, text in parts:
            out.add(head, "heading 2", "end")
            out.add(text, "text", "end")
        if out.text() != ["Summary"] + [v for pair in parts for v in pair]:
            raise Trouble("the document did not keep the report as written")
        spots = out.spread()                    # a heading that is only a line of text is no heading
        if not all(out.styled(spots[i], "title" if not i else "heading 2" if i % 2 else "text") for i in range(len(spots))):
            raise Trouble("the headings of the report did not become headings")
    kept = out.kept()
    return lambda: out.back(title, kept)


def impress(out, parts, title):
    pages, frame = out.doc.getDrawPages(), out.ctl.getFrame()
    commands = out.made.createInstance("com.sun.star.frame.DispatchHelper")
    # insertNewByIndex bypasses native undo. Insert pages through the new draft's own frame
    # so one undo restores the untouched starter slide, including its original layout.
    starter = pages.getByIndex(0)
    with out.turn(title):
        for i, pair in enumerate(parts, 1):
            commands.executeDispatch(frame, ".uno:InsertPage", "", 0, [])
            slide = out.ctl.getCurrentPage()
            if slide.Number != i + 1:
                raise Trouble("Impress did not insert a new slide")
            slide.Layout = 20                 # blank
            width, height = slide.Width, slide.Height
            for j, text in enumerate(pair):
                shape = out.doc.createInstance("com.sun.star.drawing.TextShape")
                shape.setPosition(out.struct("awt.Point", X=width // 10, Y=height * (2 if not j else 4) // 10))
                shape.setSize(out.struct("awt.Size", Width=width * 8 // 10, Height=height * (2 if not j else 5) // 10))
                slide.add(shape)             # UNO XShapes, not a press on a window
                shape.CharHeight = 30.0 if not j else 22.0
                shape.CharColor = 0x194E77 if not j else 0x192D3D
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
    return back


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
    slides = act == "slides"
    if hasattr(app, "sheet"):
        box = workbook.selection(app)
        parts = figures(workbook.Table(box, app.values(box)))
    elif offline:
        parts = extracts(app)
    else:
        parts = written(sections, slides)
    if slides and len(parts) < 5:
        raise Trouble("select enough material for five distinct slides")
    if offline or hasattr(app, "sheet"):
        parts = [(short(head, 45), short(text)) for head, text in parts]
    if isinstance(app, office.Libre):
        desktop = app.made.createInstance("com.sun.star.frame.Desktop")
        kind = "simpress" if slides else "swriter"
        doc = desktop.loadComponentFromURL(f"private:factory/{kind}", "_blank", 0, [])
        out = (office.Libre if slides else office.Writer)(app.made, doc, doc.getCurrentController())
        back = impress(out, parts, title) if slides else summary(out, parts, title)
        name = "Impress" if slides else "Writer"
    elif slides:
        name = "PowerPoint"
        back = powerpoint(office.late.Dispatch("PowerPoint.Application"), parts)
    else:
        name = "Word"
        prog = office.late.Dispatch("Word.Application")
        doc = prog.Documents.Add()
        prog.Visible = True
        back = summary(office.Word(doc.ActiveWindow), parts, title)
    note = "Offline: I used extracts from the document. " if offline else ""
    return f"{note}Made {'five slides' if slides else 'a summary'} in {name}. The draft is not saved.", back
