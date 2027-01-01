"""Practice PDF forms for lab/pdfform_test.py: made-up fields, made-up people, written by hand so that they look like what other programs write."""


def esc(t): return str(t).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf(pages, form="", more=(), root="", trailer=""):
    """pages: [(content, [widget or (parent, [kids])], extra keys of the page)]. {P} in a widget is its page. more: objects that come first, their numbers begin at 6. form: what else stands in the form's own entry."""
    objs = [None, None, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>", "<</Type/Font/Subtype/Type1/BaseFont/ZapfDingbats>>", None, *more]; kids, fields = [], []
    add = lambda o: (objs.append(o), len(objs))[1]
    for content, widgets, *extra in pages:
        n = add(None); s = add(f"<</Length {len(content.encode('latin-1'))}>>stream\n{content}\nendstream"); shown = []
        for wid in widgets:
            if isinstance(wid, tuple):
                up = add(None); mine = [add(k.replace("{P}", f"{n} 0 R").replace("{UP}", f"{up} 0 R")) for k in wid[1]]; objs[up - 1] = wid[0].replace("{KIDS}", " ".join(f"{k} 0 R" for k in mine)); fields.append(up); shown += mine
            else: k = add(wid.replace("{P}", f"{n} 0 R")); fields.append(k); shown.append(k)
        objs[n - 1] = f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents {s} 0 R/Resources<</Font<</F1 3 0 R/ZaDb 4 0 R>>>>/Annots[{' '.join(f'{k} 0 R' for k in shown)}]{''.join(extra)}>>"; kids.append(n)
    objs[0] = "<</Type/Catalog/Pages 2 0 R" + ("/AcroForm 5 0 R" if fields or form else "") + root + ">>"; objs[1] = f"<</Type/Pages/Kids[{' '.join(f'{k} 0 R' for k in kids)}]/Count {len(kids)}>>"
    objs[4] = f"<</Fields[{' '.join(f'{k} 0 R' for k in fields)}]/DA(/Helv 0 Tf 0 g)/DR<</Font<</Helv 3 0 R/ZaDb 4 0 R>>>>{form}>>"
    out, at = "%PDF-1.7\n", []
    for n, o in enumerate(objs): at.append(len(out)); out += f"{n + 1} 0 obj{o}endobj\n"
    x = len(out); return (out + f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{a:010} 00000 n \n" for a in at) + f"trailer<</Size {len(objs) + 1}/Root 1 0 R{trailer}>>\nstartxref\n{x}\n%%EOF").encode("latin-1")


def text(*rows, size=10): return "".join(f"BT /F1 {row[3] if len(row) > 3 else size} Tf {row[0]} {row[1]} Td ({esc(row[2])}) Tj ET\n" for row in rows)
def line(x0, y, x1): return f"0.7 w {x0} {y} m {x1} {y} l S\n"
def square(x, y, d=9): return f"0.7 w {x} {y} {d} {d} re S\n"
def frame(x0, y0, x1, y1): return f"0.5 w {x0} {y0} {x1 - x0} {y1 - y0} re S\n"
def box(x0, y0, x1, y1, name, more="", kind="Tx"): return f"<</Type/Annot/Subtype/Widget/FT/{kind}/T({esc(name)})/Rect[{x0} {y0} {x1} {y1}]/F 4/P {{P}}/DA(/Helv 0 Tf 0 g){more}>>"


ON, OFF, NONE = 6, 7, "<</Length 0/Type/XObject/Subtype/Form/BBox[0 0 10 10]>>stream\n\nendstream"
TICK = "q BT /ZaDb 9 Tf 1 1.5 Td (4) Tj ET Q"
LOOKS = (f"<</Length {len(TICK)}/Type/XObject/Subtype/Form/BBox[0 0 10 10]/Resources<</Font<</ZaDb 4 0 R>>>>>>stream\n{TICK}\nendstream", NONE)
def tick(x, y, name, on="Yes", more=""): return f"<</Type/Annot/Subtype/Widget/FT/Btn/T({name})/Rect[{x} {y} {x + 10} {y + 10}]/F 4/P {{P}}/AS/Off/AP<</N<</{on} {ON} 0 R/Off {OFF} 0 R>>>>{more}>>"
def dot(x, y, on): return f"<</Type/Annot/Subtype/Widget/Parent {{UP}}/Rect[{x} {y} {x + 10} {y + 10}]/F 4/P {{P}}/AS/Off/AP<</N<</{on} {ON} 0 R/Off {OFF} 0 R>>>>>>"


def rental(**more):
    """A form as a good program makes it, with names that say nothing for some of its fields, two pages, and everything a field can be."""
    one = text((50, 800, "Rental application", 18), (50, 770, "Please fill in with block letters."), (50, 740, "Full name"), (320, 740, "Date of birth"), (50, 710, "Street and number"), (50, 680, "City"), (250, 680, "State"), (400, 680, "ZIP code"), (50, 650, "Phone"), (320, 650, "E-mail"),
               (50, 620, "Social security number"), (50, 590, "I am"), (105, 590, "single"), (175, 590, "married"), (245, 590, "divorced"), (65, 560, "I have a pet"), (65, 540, "I declare that all of this is true and complete"), (50, 510, "Anything else we should know"), (320, 510, "Monthly income"), (450, 510, "Yearly income")) + \
        frame(105, 736, 300, 752) + "".join(frame(*b) for b in ((390, 736, 545, 752), (145, 706, 545, 722), (80, 676, 230, 692), (285, 676, 380, 692), (450, 676, 545, 692), (90, 646, 300, 662), (360, 646, 545, 662), (170, 616, 305, 632), (50, 430, 300, 505), (320, 485, 430, 503), (450, 485, 545, 503)))
    two = text((50, 800, "Rental application, page 2"), (50, 740, "Name again"), (50, 700, "Signature of applicant"), (320, 700, "Date"), (50, 660, "Signature of landlord"), (50, 620, "Printed name of signer"), (50, 580, "Initials"))
    w1 = [box(105, 736, 300, 752, "Text1", "/TU(Full name of the applicant)"), box(390, 736, 545, 752, "Text2"), box(145, 706, 545, 722, "Text3"), box(80, 676, 230, 692, "Text4"),
          box(285, 676, 380, 692, "State", "/Ff 131072/Opt[[(CA)(California)][(NY)(New York)][(TX)(Texas)]]", "Ch"), box(450, 676, 545, 692, "Text5", "/MaxLen 5"), box(90, 646, 300, 662, "Phone"), box(360, 646, 545, 662, "Text7"),
          box(170, 616, 305, 632, "SSN", "/MaxLen 9/Ff 16777216"), ("<</FT/Btn/Ff 49152/T(Group1)/V/Off/Kids[{KIDS}]>>", [dot(90, 588, "0"), dot(160, 588, "1"), dot(230, 588, "2")]),
          tick(50, 558, "CB1"), tick(50, 538, "CB2", "On"), box(50, 430, 300, 505, "Notes", "/Ff 4096"), box(320, 485, 430, 503, "Income"), box(450, 485, 545, 503, "Total", "/AA<</C<</S/JavaScript/JS(event.value = 12 * this.getField\\('Income'\\).value)>>>>"),
          box(400, 780, 500, 795, "Office use", "/Ff 1/V(No. 4711)"), box(510, 780, 540, 795, "trap", "").replace("/F 4", "/F 2"), box(400, 760, 500, 775, "Portal password", "/Ff 8192")]
    w2 = [box(120, 736, 300, 752, "Text1b"), box(170, 690, 300, 715, "Sig1", kind="Sig"), box(350, 696, 450, 712, "Text9"), box(170, 650, 300, 675, "Text10", "/TU(Signature of landlord)"), box(170, 616, 300, 632, "Text11"), box(100, 576, 140, 592, "Text12")]
    return pdf([(one, w1), (two, w2)], more=LOOKS, **more)


def paper():
    """A form that is only printed: blanks made of underscores, dots and lines, squares to tick, empty boxes, and lines that are no blanks."""
    return pdf([(text((50, 800, "Club membership", 18), (50, 770, "Surname: ______________________   First name: __________________"), (50, 745, "Address"), (50, 715, "Born on ............................"), (50, 690, "Member number"), (65, 660, "Junior"), (145, 660, "Adult"), (225, 660, "Family"),
                     (50, 630, "1. Rules .......................... 4"), (50, 600, "Rules of the club", 14), (50, 570, "Members treat each other kindly and pay on time."), (90, 508, "Place, date"), (340, 508, "Signature of the member"), (320, 690, "Phone")) +
                 line(100, 743, 400) + square(50, 659) + square(130, 659) + square(210, 659) + line(50, 595, 545) + line(50, 520, 250) + line(300, 520, 500) + frame(130, 684, 300, 702) + frame(360, 684, 520, 702) + line(50, 560, 545), [])])


def tax():
    """Like a tax form: twelve fields whose names say nothing, small words above each box, one box per digit, circles in a row."""
    cell = lambda n, x0, y0, x1, y1, more="": box(x0, y0, x1, y1, f"topmostSubform[0].Page1[0].f1_{n:02}[0]", more)
    words = text((50, 800, "Employee's Withholding Statement", 16), (50, 780, "Give this form to your employer."), (50, 760, "1a First name and middle initial"), (250, 760, "Last name"), (420, 760, "1b Social security number"), (50, 725, "Home address (number and street)"), (50, 690, "City or town"),
                 (250, 690, "State"), (330, 690, "ZIP code"), (420, 690, "Daytime phone"), (50, 655, "1c"), (85, 655, "Single"), (185, 655, "Married filing jointly"), (335, 655, "Head of household"), (50, 625, "Employer's name"), (300, 625, "First date of employment"), (50, 590, "Number of dependents"),
                 (300, 590, "E-mail address"), (50, 540, "Sign here"), (60, 508, "Employee's signature (this form is not valid unless you sign it.)"), (400, 508, "Date"), size=8)
    boxes = [(50, 742, 245, 757), (250, 742, 415, 757), (420, 742, 545, 757), (50, 707, 545, 722), (50, 672, 245, 687), (250, 672, 325, 687), (330, 672, 415, 687), (420, 672, 545, 687), (50, 607, 290, 622), (300, 607, 545, 622), (50, 572, 290, 587), (300, 572, 545, 587)]
    more = {3: "/MaxLen 9/Ff 16777216", 7: "/MaxLen 5", 10: "/AA<</F<</S/JavaScript/JS(AFDate_FormatEx\\('mm/dd/yyyy'\\);)>>>>"}
    return pdf([(words + "".join(frame(*b) for b in boxes) + line(50, 520, 390) + line(395, 520, 545), [cell(n, *b, more.get(n, "")) for n, b in enumerate(boxes, 1)] +
                 [box(50, 520, 390, 536, "topmostSubform[0].Page1[0].f1_13[0]")] + [("<</FT/Btn/Ff 49152/T(topmostSubform[0].Page1[0].c1_1)/V/Off/Kids[{KIDS}]>>", [dot(70, 653, "1"), dot(170, 653, "2"), dot(320, 653, "3")])])], more=LOOKS)


def scan(): return pdf([(line(50, 700, 400), [])])
def waits(): return pdf([(text((50, 700, "Please wait... If this message is not eventually replaced, your viewer cannot show this type of form.")), [])], form="/XFA(<xdp/>)", root="/NeedsRendering true")
def signed(): return pdf([(text((50, 740, "Name"), (50, 700, "Signature")), [box(120, 736, 300, 752, "Name"), box(120, 690, 300, 715, "Sig", "/V<</Type/Sig/Filter/Adobe.PPKLite/ByteRange[0 1 2 3]/Contents<00>>>", "Sig")])], form="/SigFlags 3")


# ---- a second reader: Windows' own PDF engine, the one that is not used to write these files --------------------------
SHOW = r'''
param($from, $to, $page)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Data.Pdf.PdfDocument, Windows.Data.Pdf, ContentType=WindowsRuntime], [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime], [Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$ways = [System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
function Wait-For($job, $type) { $t = ($ways | ? { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0].MakeGenericMethod($type).Invoke($null, @($job)); $null = $t.Wait(-1); $t.Result }
$pdf = Wait-For ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync((Wait-For ([Windows.Storage.StorageFile]::GetFileFromPathAsync($from)) ([Windows.Storage.StorageFile])))) ([Windows.Data.Pdf.PdfDocument])
$s = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
$null = ($ways | ? { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0].Invoke($null, @($pdf.GetPage([int]$page).RenderToStreamAsync($s))).Wait(-1)
$in = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($s.GetInputStreamAt(0)); $out = [IO.File]::Create($to); $in.CopyTo($out); $out.Close(); "$($pdf.PageCount) pages"
'''


def drawn(path, png, page=0):
    """The page as Windows draws it. Gives the picture, or raises with what Windows said."""
    from check import out
    from pathlib import Path
    from PIL import Image
    script = Path(png).with_suffix(".ps1"); script.write_text(SHOW, "utf-8-sig")
    r = out(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(Path(path).resolve()), str(Path(png).resolve()), str(page)], text=True, timeout=60)
    script.unlink()
    if "pages" not in r.stdout: raise RuntimeError((r.stderr or r.stdout)[:500])
    return Image.open(png).convert("RGB")


def signature(path, paper=(250, 249, 245)):
    """A scribble on paper, as a phone takes a picture of it."""
    import math
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (900, 420), paper); d = ImageDraw.Draw(im)
    d.line([(180 + 5 * t, 210 + 90 * math.sin(t / 7) * math.cos(t / 23) - t / 3) for t in range(110)], fill=(24, 32, 120), width=9, joint="curve"); im.save(path); return path
