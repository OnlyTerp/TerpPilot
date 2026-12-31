"""Looking at the finished pages the way a strict designer would who has never heard of them: only at the picture of each page, without what was planned.

What the numbers can tell, such as words that run off a page, is pageproof.py. This is for the rest: a page that is empty, crowded, lopsided or says nothing.
"""
import base64
import io
import json
import re

SIDE = 1560                     # pixels of one picture for the model, at most
EYES = """You are a strict art director. These are the finished pages of %(what)s that goes to a customer in an hour. Nobody told you what was intended: judge only what you see. The number of each page stands above it.

Grade every page from 1 to 5. 5: a good studio would sign it. 4: fine to send. 3: something should change first. 2 or 1: embarrassing.
Reasons for 3 or less: words cut off, on top of each other or touching an edge; a page with next to nothing on it; a wall of text; a title that names a topic but says nothing; the same thing said twice on a page or on two pages; a single word left alone in a column; something a stranger cannot understand, or that looks like a mistake, a note to oneself or a placeholder; steps, dates or numbers shown in a form that hides them.
No reason: plain colours, much white around a strong statement, the page number, a style you would have chosen differently. The first page of slides has only a title by intention, and a short list called "Still open" is there by intention too.

Answer with one JSON object and nothing else, "fault" and "change" up to 20 words, empty for 4 and 5. "change" may only be about words, about leaving out, joining or splitting, or about another form (a number, a table, a chart, a timeline, a comparison, steps):
{"pages":[{"page":1,"grade":4,"fault":"","change":""}, ...]}"""


def drawn(pdf):
    """The pages of a PDF, given as bytes, as pictures, by Windows itself."""
    import asyncio
    from PIL import Image
    from winrt.windows.data.pdf import PdfDocument, PdfPageRenderOptions
    from winrt.windows.storage.streams import DataReader, DataWriter, InMemoryRandomAccessStream

    async def pages():
        raw, out = InMemoryRandomAccessStream(), []
        writer = DataWriter(raw)
        writer.write_bytes(pdf)
        await writer.store_async()
        writer.detach_stream()
        raw.seek(0)
        doc = await PdfDocument.load_from_stream_async(raw)
        for i in range(doc.page_count):
            page, to, how = doc.get_page(i), InMemoryRandomAccessStream(), PdfPageRenderOptions()
            how.destination_width = SIDE // 2
            await page.render_with_options_to_stream_async(to, how)
            data = bytearray(to.size)
            reader = DataReader(to.get_input_stream_at(0))
            await reader.load_async(to.size)
            reader.read_bytes(data)
            out.append(Image.open(io.BytesIO(data)).convert("RGB"))
        return out
    return asyncio.run(pages())


def sheets(pictures):
    """[(numbers of the pages, one picture of up to nine slides or two papers)]"""
    from PIL import Image, ImageDraw, ImageFont
    font, out = ImageFont.load_default(size=22), []
    wide = pictures[0].width > pictures[0].height
    each, across = 9 if wide else 2, 3 if wide and len(pictures) > 4 else 2
    for at in range(0, len(pictures), each):
        some = pictures[at:at + each]
        w = SIDE // across - 12
        h = max(round(w * p.height / p.width) for p in some)
        sheet = Image.new("RGB", (SIDE, (len(some) + across - 1) // across * (h + 44) + 8), "#8d9298")
        for i, p in enumerate(some):
            x, y = 8 + i % across * (w + 8), i // across * (h + 44)
            ImageDraw.Draw(sheet).text((x + 2, y + 7), f"Page {at + i + 1}", fill="white", font=font)
            sheet.paste(p.resize((w, round(w * p.height / p.width))), (x, y + 38))
        raw = io.BytesIO()
        sheet.save(raw, "PNG")
        out.append((list(range(at + 1, at + 1 + len(some))), base64.b64encode(raw.getvalue()).decode()))
    return out


def judged(see, pictures, what):
    """pictures: from sheets(), one question for each. see(question, picture) asks a model that knows nothing about the draft. {page: (grade, fault, change)}"""
    out = {}
    for numbers, picture in pictures:
        answer = see(EYES % dict(what=what), picture)
        found = re.search(r"\{.*\}", answer, re.S)
        try:
            rows = json.loads(found[0])["pages"] if found else []
            for row in rows:
                if row.get("page") in numbers and type(row.get("grade")) is int and 1 <= row["grade"] <= 5:
                    out[row["page"]] = row["grade"], str(row.get("fault") or "")[:200], str(row.get("change") or "")[:200]
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
    return out


def complaint(grades):
    """What the writer is told. Nothing if every page may go out."""
    weak = [f"- page {n}: {fault}. {change}".strip() for n, (grade, fault, change) in sorted(grades.items()) if grade <= 3 and (fault or change)]
    return ("A strict designer has seen the pages, without knowing the notes. Take what helps the reader, as far as the notes allow it. Pages that he does not name stay word for word, and no fact gets lost. If he wants something that the notes do not have, leave the page out or join it with another one instead:\n" + "\n".join(weak)) if weak else ""


def worth(grades):
    """One number for a draft: the weakest page counts as much as all of them together."""
    marks = [g for g, _, _ in grades.values()]
    return min(marks) + sum(marks) / len(marks) if marks else 0
