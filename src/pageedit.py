"""Small, reversible changes to an open document or presentation, through its own program."""
import contextlib
import math
import re

import briefing
import office
import pageproof
import workbook
from pc import Trouble


class Passage:
    """A paragraph, title or slide body. No document text is ever a command."""
    def __init__(self, spot, native, heading, page=0):
        self.spot, self.native, self.heading, self.page = spot, native, heading, page

    def words(self):
        return self.spot.getString() if self.native else self.spot.Text

    def write(self, text):
        if self.native:
            self.spot.setString(text)
        else:
            self.spot.Text = text

    def format(self, style=None):
        font = self.spot if self.native else self.spot.Font
        attrs = ("CharFontName", "CharHeight", "CharWeight", "CharColor", "CharUnderline", "CharPosture") if self.native else ("Name", "Size", "Bold", "Underline", "Italic")
        if style:
            for name, value in zip(attrs, style):
                if getattr(font, name) != value:
                    setattr(font, name, value)
            if not self.native:
                if self.page:
                    font.Color.RGB = style[-1]
                else:
                    font.Color = style[-1]
        values = tuple(getattr(font, a) for a in attrs)
        if not self.native:
            values += (font.Color.RGB if self.page else font.Color,)
        if None in values or 9999999 in values or -2 in values:
            raise Trouble("one heading has several styles. Give it a single style first")
        return values


def paragraphs(app, selected):
    if selected:
        if len(selected) != 1 or re.search(r"[\r\n\x07]", app.words(selected[0])):
            raise Trouble("select one passage in a paragraph or clear the selection for the whole document")
        yield Passage(selected[0], isinstance(app, office.Writer), False)
    elif isinstance(app, office.Writer):
        items = app.doc.getText().createEnumeration()
        while items.hasMoreElements():
            para = items.nextElement()
            if para.supportsService("com.sun.star.text.Paragraph") and para.getString().strip():
                heading = bool(re.fullmatch(r"Heading \d+", para.ParaStyleName)) or para.OutlineLevel > 0
                yield Passage(app.whole(para), True, heading)
    else:
        for n in range(1, app.doc.Paragraphs.Count + 1):
            para = app.doc.Paragraphs(n)
            r = para.Range
            if r.Text and not r.Text.endswith("\x07") and r.Text.strip():
                r.End -= 1
                yield Passage(r, False, 1 <= para.OutlineLevel <= 9)


def pages(app):
    if isinstance(app, office.Impress):
        slides = app.doc.getDrawPages()
        return [slides.getByIndex(i) for i in range(slides.getCount())]
    return [app.doc.Slides.Item(n) for n in range(1, app.doc.Slides.Count + 1)]


def passages(app, slides):
    for n, slide in enumerate(slides):
        if isinstance(app, office.Impress):
            for i in range(slide.getCount()):
                shape = slide.getByIndex(i)
                kind = shape.getShapeType().split(".")[-1]
                if kind in ("TitleTextShape", "SubtitleShape", "OutlinerShape", "TextShape") and shape.getString().strip():
                    yield Passage(shape, True, kind == "TitleTextShape", n)
        else:
            shapes = slide.Shapes
            for i in range(1, shapes.Count + 1):
                shape = shapes.Item(i)
                if shape.HasTextFrame and shape.TextFrame.HasText:
                    yield Passage(shape.TextFrame.TextRange, False, shapes.HasTitle and shapes.Title.Id == shape.Id, n)


def identity(app):
    if isinstance(app, office.Libre):
        return app.doc.RuntimeUID
    return app.doc.FullName, app.win.HWND


@contextlib.contextmanager
def change(app, title):
    if isinstance(app, office.PowerPoint):
        if app.prog.ActiveWindow.HWND != app.win.HWND or app.doc.ReadOnly:
            raise Trouble("bring the editable presentation to the front first")
        app.prog.StartNewUndoEntry()
        try:
            yield
        finally:
            app.prog.StartNewUndoEntry()
    else:
        with app.turn(title):
            yield


def text_plan(app, act, title, words=None):
    """words: {(page, the old ones): the new ones}, from the model. Without them "shorter" only takes wordy phrases out."""
    if hasattr(app, "sheet"):
        raise Trouble("bring the document or slides to the front")
    headings = act == "headings"
    deck = isinstance(app, (office.Impress, office.PowerPoint))
    slides = pages(app) if deck else []
    selected = [] if deck or headings else app.marked()
    spots = list(passages(app, slides) if deck else paragraphs(app, selected))
    targets = spots if words else [s for s in spots if s.heading == headings]
    if len(targets) < (2 if headings else 1):
        raise Trouble("use at least two named headings" if headings else "select some body text first")
    def snapshot():
        if deck:
            return tuple((p.page, p.words(), p.format() if p.heading else None) for p in passages(app, pages(app)))
        return tuple(app.text()), tuple((p.words(), p.format()) for p in paragraphs(app, []) if p.heading)
    def read(s):
        return s.format() if headings else s.words()
    before = snapshot()
    first = read(targets[0]) if headings else None
    changes = []
    for spot in targets:
        old = read(spot)
        new = first if headings else words.get((spot.page, old), old) if words else briefing.concise(old)
        if old != new:
            changes.append((spot, old, new))
    if not changes:
        raise Trouble("the headings already match" if headings else "I found nothing to change there without losing facts" if words else "I could not shorten that safely without dropping details")
    question = None
    if not headings:
        preview = "; ".join(f"{a} → {b}" for _, a, b in changes)
        question = office.Ask(f"{'Change' if words else 'Shorten'} {len(changes)} passages in this file", preview, (identity(app), before, preview))

    def write(s, value):
        if headings:
            s.format(value)
        else:
            s.write(value)
        if read(s) != value:
            raise Trouble("the program did not keep the change as written")

    def restore():
        # Some Impress shape properties bypass its undo manager. Revert just those
        # properties, and only if they are still exactly as this operation left them.
        for spot, old, new in changes:
            if read(spot) == new:
                write(spot, old)
        return snapshot() == before

    def go():
        try:
            with change(app, title):
                for spot, _, value in reversed(changes):
                    write(spot, value)
                if deck:
                    expected = [[] for _ in slides]
                    for p in spots:
                        expected[p.page].append(p.words())
                else:
                    expected = [app.text()]
                after = snapshot()
                pageproof.render(app, expected, deck)
                if after != snapshot():
                    raise Trouble("the file changed while I was checking it")
        except Exception:
            if deck:
                restore()
            raise

        def back():
            if snapshot() != after:
                return False
            if not isinstance(app, office.PowerPoint) and app.back(title, kept):
                return snapshot() == before or deck and restore()
            return deck and restore()
        kept = None if deck else app.kept()
        message = "Matched the headings to the first one." if headings else f"Changed {len(changes)} passages." if words else "Shortened the wording and kept the details."
        return briefing.Result(app, "the headings" if headings else "the wording", message, back)
    return question, go


def counterpart(app):
    """Never choose among background books or decks by title or recency."""
    sheet = hasattr(app, "sheet")
    if isinstance(app, office.Libre):
        desk = app.made.createInstance("com.sun.star.frame.Desktop")
        items = desk.getComponents().createEnumeration()
        service = "presentation.PresentationDocument" if sheet else "sheet.SpreadsheetDocument"
        matches = []
        while items.hasMoreElements():
            doc = items.nextElement()
            if doc.supportsService("com.sun.star." + service):
                ctl = doc.getCurrentController()
                if ctl and ctl.getFrame().getContainerWindow().isVisible():
                    matches.append((office.Impress if sheet else office.Calc)(app.made, doc, ctl))
    else:
        try:
            prog = office.pythoncom.GetActiveObject("PowerPoint.Application" if sheet else "Excel.Application")
            windows = office.late.Dispatch(prog.QueryInterface(office.pythoncom.IID_IDispatch)).Windows
            matches = [(office.PowerPoint if sheet else office.Excel)(windows.Item(i)) for i in range(1, windows.Count + 1) if windows.Item(i).Visible]
        except office.pythoncom.com_error:
            matches = []
    if len(matches) != 1:
        raise Trouble("leave one spreadsheet and one presentation open so I know which ones to use")
    return (app, matches[0]) if sheet else (matches[0], app)


def chart_data(model):
    data = model.getData()
    return tuple(data.getRowDescriptions()), tuple(data.getColumnDescriptions()), tuple(map(tuple, data.getData()))


def calc_chart(source):
    charts = source.sheet.getCharts()
    names = charts.getElementNames()
    if len(names) != 1:
        raise Trouble("use a sheet with one chart so I know which one to copy")
    chart = charts.getByName(names[0])
    model = chart.getEmbeddedObject()
    diagram = model.getDiagram()
    kind = diagram.getDiagramType()
    if kind not in {"com.sun.star.chart." + name + "Diagram" for name in ("Bar", "Line", "Pie", "Area", "XY")}:
        raise Trouble("choose a bar, line, area, scatter or pie chart")
    data = chart_data(model)
    if not data[2] or any(not math.isfinite(v) or abs(v) > 1e300 for row in data[2] for v in row):
        raise Trouble("the chart has a missing number. Fill it in on the sheet first")
    props = diagram.getPropertySetInfo()
    style = {p: getattr(diagram, p) for p in ("Vertical", "Stacked", "Percent", "DataRowSource") if props.hasPropertyByName(p)}
    heading = model.getTitle().String if model.HasMainTitle else ""
    return kind, data, style, heading


def excel_chart(source):
    charts = source.sheet.ChartObjects()
    if charts.Count != 1:
        raise Trouble("use a sheet with one chart so I know which one to copy")
    chart = charts.Item(1).Chart
    series = chart.SeriesCollection()
    values = [(str(series.Item(n).Name), tuple(series.Item(n).XValues), tuple(series.Item(n).Values)) for n in range(1, series.Count + 1)]
    if not values or any(not isinstance(v, (float, int)) or not math.isfinite(v) for _, _, ys in values for v in ys):
        raise Trouble("the chart has a missing number. Fill it in on the sheet first")
    return chart.ChartType, values


def room(deck, slide, printed):
    """Find a clear band below existing text and artwork, ignoring empty placeholders."""
    if isinstance(deck, office.Impress):
        w, h = slide.Width, slide.Height
        bottom = []
        for i in range(slide.getCount()):
            obj = slide.getByIndex(i)
            if obj.getShapeType() in ("com.sun.star.presentation.TitleTextShape", "com.sun.star.presentation.OutlinerShape"):
                continue        # the template reserves the whole slide; measure its actual ink below
            bottom.append(obj.getPosition().Y + obj.getSize().Height)
    else:
        w, h = deck.doc.PageSetup.SlideWidth, deck.doc.PageSetup.SlideHeight
        bottom = []
        for n in range(1, slide.Shapes.Count + 1):
            obj = slide.Shapes.Item(n)
            if obj.Type == 14 and obj.HasTextFrame:
                continue
            bottom.append(obj.Top + obj.Height)
    y = max(printed * h, max(bottom, default=0)) + h // 20
    if y > h * .59:
        raise Trouble("there isn't enough empty room. Leave the lower half of the slide free")
    return int(w // 10), int(y), int(w * .8), int(h * .94 - y)


def impress_object(deck, slide, area, chart, data):
    x, y, w, h = area
    kind = "OLE2Shape" if chart else "TableShape"
    shape = deck.doc.createInstance("com.sun.star.drawing." + kind)
    slide.add(shape)
    try:
        shape.setPosition(deck.struct("awt.Point", X=x, Y=y))
        shape.setSize(deck.struct("awt.Size", Width=w, Height=h))
        if chart:
            shape.CLSID = "12DCAE26-281F-416F-A234-C3086127382E"  # chart, not a link to the workbook
            model = shape.Model
            kind, (labels, columns, values), style, heading = data
            model.setDiagram(model.createInstance(kind))
            diagram = model.getDiagram()
            for prop, value in style.items():
                setattr(diagram, prop, value)
            model.HasMainTitle = bool(heading)
            if heading:
                model.getTitle().String = heading
            series = model.getData()
            series.setData(deck.matrix(values))
            series.setRowDescriptions(labels)
            series.setColumnDescriptions(columns)
            if chart_data(model) != data[1]:
                raise Trouble("the chart did not keep all its labels and values")
        else:
            model = shape.Model
            rows, cols = model.getRows(), model.getColumns()
            rows.insertByIndex(1, len(data) - 1)
            cols.insertByIndex(1, len(data[0]) - 1)
            # Impress gives the first cell the full object width and the rest
            # almost nothing. Set the grid itself, not just the outer shape.
            for c in range(len(data[0])):
                cols.getByIndex(c).Width = w // len(data[0])
            for r in range(len(data)):
                rows.getByIndex(r).Height = h // len(data)
            for r, row in enumerate(data):
                for c, text in enumerate(row):
                    cell = model.getCellByPosition(c, r)
                    cell.setString(text)
                    if cell.getString() != text:
                        raise Trouble("the slide did not keep the table values")
        shape.setSize(deck.struct("awt.Size", Width=w, Height=h))
        if shape.getPosition().Y + shape.getSize().Height > slide.Height:
            raise Trouble("the new object runs off the slide")
    except Exception:
        slide.remove(shape)
        raise
    return shape


def powerpoint_object(slide, area, chart, data):
    if chart:
        kind, series = data
        obj = slide.Shapes.AddChart2(-1, kind, *area)
    else:
        obj = slide.Shapes.AddTable(len(data), len(data[0]), *area)
    try:
        if chart:
            chart = obj.Chart
            # Remove only the new object's demonstration data. No clipboard, link or source file copy.
            chart.ChartData.Activate()
            book = chart.ChartData.Workbook
            try:
                book.Worksheets.Item(1).UsedRange.ClearContents()
                while chart.SeriesCollection().Count:
                    chart.SeriesCollection().Item(1).Delete()
                for name, labels, values in series:
                    if name.startswith("="):
                        raise Trouble("use a plain series label first")
                    item = chart.SeriesCollection().NewSeries()
                    item.Name, item.XValues, item.Values = name, labels, values
                    if (item.Name, tuple(item.XValues), tuple(item.Values)) != (name, labels, values):
                        raise Trouble("PowerPoint changed a chart value")
            finally:
                book.Close(True)
        else:
            for r, row in enumerate(data, 1):
                for c, text in enumerate(row, 1):
                    cell = obj.Table.Cell(r, c).Shape.TextFrame.TextRange
                    cell.Text = text
                    if cell.Text != text:
                        raise Trouble("PowerPoint changed a table value")
    except Exception:
        obj.Delete()
        raise
    return obj


def transfer(app, act, n, title):
    if not isinstance(app, (office.Calc, office.Excel, office.Impress, office.PowerPoint)):
        raise Trouble("bring the presentation or sheet to the front first")
    source, deck = counterpart(app)
    slides = pages(deck)
    if type(n) is not int or not 1 <= n <= len(slides):
        raise Trouble(f"choose a slide between 1 and {len(slides)}")
    slide, chart = slides[n - 1], act == "chart"
    native = isinstance(deck, office.Impress)
    if chart:
        data = calc_chart(source) if native else excel_chart(source)
    else:
        box = workbook.selection(source)
        if not 1 <= box[2] - box[0] <= 8 or not 1 <= box[3] - box[1] <= 5:
            raise Trouble("select two to nine rows and two to six columns including headings")
        data = [["[not provided]" if x in (None, "") else str(int(x)) if isinstance(x, float) and x.is_integer() else str(x) for x in row] for row in source.values(box)]
    target = deck.doc.getTitle() if native else deck.doc.Name
    name = source.doc.getTitle() if native else source.book.Name
    def count():
        return slide.getCount() if native else slide.Shapes.Count
    before = count()
    expected = [[] for _ in slides]
    for p in passages(deck, slides):
        expected[p.page].append(p.words())
    printed = pageproof.render(deck, expected, True)[n - 1]
    area = room(deck, slide, printed)
    state = (source.identity(), source.title(), identity(deck), n, len(slides), before, area, expected, data)
    question = office.Ask(f"Copy the {act} to slide {n}", f"{name}, {source.title()} → {target}", state)

    def go():
        if not chart:
            expected[n - 1].extend(s for row in data for s in row)
        elif native:
            # The model can have all its data while the rendered slide shows an
            # empty frame, a clipped caption or a chart with missing categories.
            kind, (labels, columns, _), style, heading = data
            if heading:
                expected[n - 1].append(heading)
            if not kind.endswith("XYDiagram"):
                expected[n - 1].extend(columns if style.get("DataRowSource") == 0 else labels)
        if native:
            deck.ctl.setCurrentPage(slide)
        def remove():
            if native:
                slide.remove(obj)
            else:
                obj.Delete()
            return count() == before
        with change(deck, title):
            obj = impress_object(deck, slide, area, chart, data) if native else powerpoint_object(slide, area, chart, data)
            try:
                if count() != before + 1:
                    raise Trouble("the presentation did not keep the new object")
                pageproof.render(deck, expected, True, chart=n if chart else None, table=None if chart else (n, data))
            except Exception:
                remove()
                raise
        def contents():
            if native:
                box = (obj.getPosition().X, obj.getPosition().Y, obj.getSize().Width, obj.getSize().Height)
                if chart:
                    values = chart_data(obj.Model)
                else:
                    model = obj.Model
                    values = [[model.getCellByPosition(x, y).getString() for x in range(model.getColumns().getCount())] for y in range(model.getRows().getCount())]
                return slide.Number, box, values
            if chart:
                series = obj.Chart.SeriesCollection()
                values = [(s.Name, tuple(s.XValues), tuple(s.Values)) for s in map(series.Item, range(1, series.Count + 1))]
            else:
                values = [[obj.Table.Cell(r, c).Shape.TextFrame.TextRange.Text for c in range(1, obj.Table.Columns.Count + 1)] for r in range(1, obj.Table.Rows.Count + 1)]
            return slide.SlideIndex, (obj.Left, obj.Top, obj.Width, obj.Height), values
        kept = contents()

        def back():
            if count() != before + 1 or contents() != kept:
                return False
            if native and deck.back(title) and count() == before:
                return True
            return count() == before + 1 and remove()
        warning = " Missing cells are marked not provided." if not chart and any("[not provided]" in row for row in data) else ""
        return briefing.Result(deck, f"the {act} on slide {n}", f"Copied an editable {act} to slide {n}.{warning}", back)
    return question, go


def blank_notes(slide, native):
    """Do not remove a slide with speaker notes, extra objects or comments."""
    if native:
        if slide.createAnnotationEnumeration().hasMoreElements():
            return False
        notes = slide.getNotesPage()
        if notes.getCount() != 2:
            return False
        shapes = {s.getShapeType(): s for s in map(notes.getByIndex, (0, 1))}
        return ("com.sun.star.presentation.PageShape" in shapes and "com.sun.star.presentation.NotesShape" in shapes
                and not shapes["com.sun.star.presentation.NotesShape"].getString())
    if slide.Comments.Count:
        return False
    shapes = slide.NotesPage.Shapes
    for i in range(1, shapes.Count + 1):
        s = shapes.Item(i)
        if s.Type != 14 or s.HasTextFrame and s.TextFrame.HasText:        # msoPlaceholder
            return False
    return True


def append_slide(app, heading, title):
    """One title slide, in the presentation that was approved. No Save As of the source."""
    if not isinstance(heading, str) or not heading.strip() or len(heading) > 160 or re.search(r"[\x00-\x1f]", heading):
        raise Trouble("give a short title for the new slide")
    native = isinstance(app, office.Impress)
    deck = app.doc.getDrawPages() if native else app.doc.Slides
    def count():
        return deck.getCount() if native else deck.Count
    before, target = count(), identity(app)
    name = app.doc.getTitle() if native else app.doc.Name
    question = office.Ask(f"Add slide {before + 1} at the end of {name}", heading, (target, before))

    def go():
        if identity(app) != target or count() != before:
            raise Trouble("the presentation changed before I could add the slide")
        def unchanged():
            if count() != before + 1 or identity(app) != target:
                return False
            last = deck.getByIndex(before) if native else deck.Item(before + 1)
            if native:
                return (slide.Number == before + 1 and last.getCount() == 1
                        and last.getByIndex(0).getShapeType().endswith(".TitleTextShape")
                        and last.getByIndex(0).getString() == heading)
            return last.SlideID == slide.SlideID and last.Shapes.Count == 1 and last.Shapes.Title.TextFrame.TextRange.Text == heading

        problem = None
        with change(app, title):
            slide = deck.insertNewByIndex(before) if native else deck.Add(before + 1, 11)    # ppLayoutTitleOnly
            try:
                if native:
                    slide.Layout = 19              # title only
                    shape = next((s for s in map(slide.getByIndex, range(slide.getCount())) if s.getShapeType().endswith(".TitleTextShape")), None)
                    if shape is None:
                        raise Trouble("the new slide has no title box")
                    shape.setString(heading)
                    app.ctl.setCurrentPage(slide)
                else:
                    slide.Shapes.Title.TextFrame.TextRange.Text = heading
                if not unchanged():
                    raise Trouble("the presentation did not keep that title on a new last slide")
            except (Trouble, AttributeError, office.pythoncom.com_error) as e:
                # Raising inside turn() would undo any concurrent edits in the same
                # Impress undo context. Once inserted, an unverified page stays.
                problem = e
        if problem:
            raise Trouble("I added a slide but could not verify its title. I left it in place for you to check.") from problem

        def back():
            try:
                if not unchanged() or not blank_notes(slide, native):
                    return False
            except (AttributeError, office.pythoncom.com_error):
                return False
            if native:
                # Impress records the layout and title but not insertNewByIndex.
                # Undoing that entry alone leaves a blank page in the deck.
                past = app.doc.getUndoManager()
                if not past.isUndoPossible() or past.getCurrentUndoActionTitle() != title:
                    return False
                deck.remove(slide)
            else:
                slide.Delete()
            return count() == before
        return briefing.Result(app, f"slide {before + 1}, {heading}", f"Added slide {before + 1}: {heading}.", back)
    return question, go


def plan(app, act, slide, title, words=None):
    if act in ("chart", "table"):
        return transfer(app, act, slide, title)
    return text_plan(app, act, title, words)
