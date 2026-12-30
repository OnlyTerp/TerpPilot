"""Marking text wherever it stands: far below, above, longer than a screen, in a frame, in a PDF, in VS Code. What is marked is asked of the page itself.

    python lab/farmark_test.py                                  which letters are meant, and nothing opens
    python lab/aside.py lab/farmark_test.py browser             the test Chrome on a hidden desktop
    python lab/aside.py lab/farmark_test.py code FOLDER         the VS Code in this folder. It takes the clipboard, so only on a Windows that is thrown away
"""
from here import LAB, ROOT, SCRATCH
import http.server, json, os, random, subprocess, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, str(more)[:1500], flush=True)
    ok or bad.append(what)


def told(f):
    from pc import Trouble
    try: return f()
    except Trouble as e: return f"Trouble: {e}"


LINE = "Note {0} speaks of ordinary things like bread and butter, and goes on for a while so that it fills a line or two of the page."
WANT = "You get your money back within \u201c14 days\u201d, if the parcel is unopened."


def rules():
    import farmark
    def means(text, what, to=None, code=False, titles=("Refunds", "Shipping", "Our shop")):
        got = told(lambda: farmark.span(text, what, to, code=code, titled=titles and (lambda a, b: text[a:b] in titles))); return got if isinstance(got, str) else text[slice(*got)]
    text = "\n".join(["Our shop", LINE.format(1), "Refunds", WANT, "Shipping", "We ship by train. Trains leave at dawn.", LINE.format(2), "The refund desk is closed on Sundays, and shipping is not."])
    check("exact words", means(text, "ship by train") == "ship by train", means(text, "ship by train"))
    check("plain quotes for the page's own", means(text, 'within "14 days", if') == "within \u201c14 days\u201d, if", means(text, 'within "14 days", if'))
    check("from here through there", means(text, "You get your", "ship by train.") == text[text.index("You get"):text.index(" Trains")], means(text, "You get your", "ship by train."))
    check("the end has to come after the beginning", means(text, "We ship by train", "You get your").startswith("Trouble: I do not see 'You get your' after"), means(text, "We ship by train", "You get your"))
    check("  all of it was given, and its end once more", means(text, "You get your money back within \u201c14 days\u201d, if the parcel is unopened.", "parcel is unopened") == WANT, means(text, WANT, "parcel is unopened"))
    check("the paragraph about something that one paragraph says", means(text, {"about": "money"}) == WANT, means(text, {"about": "money"}))
    check("  also in other forms of the word", means(text, {"about": "unopened parcels"}) == WANT, means(text, {"about": "unopened parcels"}))
    several = means(text, {"about": "refunds"})
    check("two could be meant: nothing is guessed, and he hears how both begin", "several places" in several and "You get your money" in several and "The refund desk" in several, several)
    only = text.rsplit("\n", 1)[0]
    check("a title says it: the text below", means(only, {"about": "the refunds"}) == WANT, means(only, {"about": "the refunds"}))
    got = means(only, {"about": "refunds"}, titles=None); check("  nobody can tell that it is a title: nothing is guessed", "several places" in got and '"Refunds"' in got and "You get your money" in got, got)
    lone = "Bread is fresh every day.\nRefunds take 14 days\nWe ship by train. It leaves at dawn."; got = means(lone, {"about": "refunds"}, titles=()); check("  a short line that is no title: the text below it is not taken for it", got.startswith("Trouble") and "Refunds take 14 days" in got, got)
    check("no paragraph says it", means(text, {"about": "parking"}).startswith("Trouble: no paragraph here says 'parking'"), means(text, {"about": "parking"}))
    check("the same words twice", "is there 2 times" in means(text, "speaks of ordinary things"), means(text, "speaks of ordinary things"))
    got = text[slice(*farmark.span(text, "speaks of ordinary things", shows=lambda a, b: a > 200))]; check("  but only one of them shows", got == "speaks of ordinary things" and farmark.span(text, "speaks of ordinary things", shows=lambda a, b: a > 200)[0] > 200, got)
    pdf = "Loaded\nYou get your money back within 14 days, if the parcel\r\nis unopened.\r\n\nWe ship by train.\r\n"
    check("a PDF: the lines of a paragraph belong together", means(pdf, {"about": "money"}) == "You get your money back within 14 days, if the parcel\r\nis unopened.", repr(means(pdf, {"about": "money"})))
    check("  and words go on in the next line", means(pdf, "if the parcel is unopened.") == "if the parcel\r\nis unopened.", repr(means(pdf, "if the parcel is unopened.")))
    code = "import os\n\n# money comes back here\ndef refund(x):\n    return -x\n\n\ndef ship(x):\n    return x\n"
    check("code: up to the empty line", means(code, {"about": "money"}, code=True) == "# money comes back here\ndef refund(x):\n    return -x", repr(means(code, {"about": "money"}, code=True)))
    check("nothing said", means(text, {}).startswith("Trouble: what is to be marked"), means(text, {}))
    class Doc:
        """A text program as office.py knows it. off: marks one word too few, as a program with other ideas of where a word ends."""
        off, on, app = 0, None, "Writer"
        def __init__(self, *lines): self.lines = lines
        def text(self): return list(self.lines)
        def find(self, words):
            whole, at, out = "\n".join(self.lines), 0, []
            while (at := whole.find(words, at)) >= 0: out.append((at, at + len(words))); at += len(words)
            return out
        def words(self, r): return "\n".join(self.lines)[slice(*r)]
        def mark(self, first, last): self.on = first[0], last[1] - self.off
        def marked(self): return [self.on] if self.on else []
        def unmark(self): self.on = None
        def titled(self, r): return self.words(r) == "Refunds"
    import office
    O = object.__new__(office.Office); lines = [LINE.format(1), "Refunds", WANT, "Bye", "Bye"]
    d = Doc(*lines); r = told(lambda: O.doc_mark(d, {"about": "refunds"}, {})); check("a document: the paragraph is marked", r == "Marked it." and d.words(d.on) == WANT, (r, d.on))
    d = Doc(*lines); r = told(lambda: O.doc_mark(d, "Refunds", {"to": "unopened."})); check("  over several paragraphs", r == "Marked it." and d.words(d.on) == "Refunds\n" + WANT, (r, d.on))
    d = Doc(*lines); d.off = 4; r = told(lambda: O.doc_mark(d, "Refunds", {})); check("  the program marked something else: that is taken away, and he is told", r.startswith("Trouble") and d.on is None, (r, d.on))
    d = Doc(*lines); r = told(lambda: O.doc_mark(d, "Bye", {})); check("  twice there: nothing is marked", r.startswith("Trouble") and d.on is None, (r, d.on))


def sheets():
    """A PDF of twelve pages."""
    import pdf_pages as p
    out = []
    for n in range(12):
        rows, y = [], 760
        for m in range(9):
            for l in (["You get your money back within 14 days, if the parcel", "is unopened."] if n * 9 + m == 70 else [f"Note {n * 9 + m} speaks of ordinary things like bread and butter, and it", f"goes on so that it fills line two of note {n * 9 + m}."]): rows.append((60, y, l)); y -= 14
            y -= 22
        out.append((p.text(*rows), [], ""))
    return p.pdf(out)


def code(folder):
    """VS Code from its ZIP, with a file of 400 pieces. What is marked is copied by the test itself, through the same keys a person uses."""
    import codewindow, native, pilot, strokes, strokes_test as st, page
    from hands import Hands
    from pathlib import Path
    here = Path(SCRATCH) / "farmark-code"; here.mkdir(parents=True, exist_ok=True); file = here / "shop.py"
    text = "import os\n\n" + "\n".join(f"def note_{n}(x):\n    # speaks of bread number {n}\n    return x + {n}\n\n" for n in range(400)).replace("    # speaks of bread number 250\n", "    # the money goes back within 14 days \U0001f600 \u00fc\n\ty = 1\n"); file.write_text(text, "utf-8", newline="\n")
    user = here / "data/User"; user.mkdir(parents=True, exist_ok=True); (user / "settings.json").write_text(json.dumps({"workbench.startupEditor": "none", "telemetry.telemetryLevel": "off", "update.mode": "none", "extensions.ignoreRecommendations": True, "chat.disableAIFeatures": True, "window.restoreWindows": "none", "editor.accessibilitySupport": "on"}))
    p = subprocess.Popen([str(Path(folder) / "Code.exe"), "--user-data-dir", str(here / "data"), "--extensions-dir", str(here / "ext"), "--skip-welcome", "--skip-release-notes", "--force-renderer-accessibility", "--disable-workspace-trust", str(here), str(file)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); h = Hands("farmark")
    try:
        end, it = time.time() + 60, None
        while time.time() < end and not it: time.sleep(1); it = next((x for x in native.titles() if x[1] == p.pid and "Visual Studio Code" in x[2]), None)
        if not it: check("VS Code opened", False, native.titles()); return
        time.sleep(6); g = page.Page(h, it[1], it[0]); g.app = "code.exe"; g.read(); host = st.Host(); me = pilot.TerpPilot(h, None, lambda *a: False); me.host = host; type(host).terppilot = me; type(host).owner = lambda self, do: None; me.person_working = lambda w: None; S = strokes.Strokes(host)
        end = time.time() + 30
        while not (area := next((r for r in g.steady().body if g.called(r) == "editor-instance" or r["role"] == "Edit" and "shop.py" in r["label"]), None)) and time.time() < end: time.sleep(.5)
        if not area: check("the editor is there", False, (native.title(it[0]), [(r["role"], r["label"][:30], g.called(r)) for r in g.body])); return
        g.tap(*g.point(area)); time.sleep(.5); g.steady()
        import borrow
        def marked():
            e = codewindow.Editor(me, g)
            with borrow.Clip(g) as e.clip: return told(lambda: (e.back(), e.selection())[1])
        piece = text[text.index("def note_250"):text.index("\n\n", text.index("def note_250"))]
        for name, step, want in (("VS Code: the paragraph about something, 1000 lines down", {"select": {"about": "money"}}, piece), ("  and up", {"select": "# speaks of bread number 3\n"}, None), ("  over many lines", {"select": "def note_20(x)", "to": "return x + 300"}, text[text.index("def note_20(x)"):text.index("return x + 300") + 14])):
            if want is None: step, want = {"select": "def note_3(x)"}, "def note_3(x)"
            t = time.perf_counter(); r = told(lambda: S.serve({"do": "drag", **step}, g)); ms = round(1000 * (time.perf_counter() - t)); has = marked(); check(name, r is None and has == want, (r, len(has), repr(has[:80]), f"{ms} ms"))
        check("  the file is as it was", file.read_text("utf-8") == text and "\u25cf" not in native.title(it[0]), native.title(it[0]))
    finally: subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True); h.close()          # a part of it that stays would take the next start for itself


def browser():
    import farmark, strokes, strokes_test as st, lab_chrome as lc, page
    from hands import Hands
    row = lambda n: "<p>" + LINE.format(n).replace("bread", f"<a href='#x{n}'>bread</a>").replace("butter", "<b>butter</b>") + "</p>"
    rows = lambda a, b: "".join(map(row, range(a, b))); want = f"<p id=want>{WANT.replace('money', '<i>money</i>')}</p>"
    long = "<p>The harbour list begins here. " + " ".join(f"Boat {n} sails at dawn." for n in range(700)) + " The harbour list ends here.</p>"
    pages = {"plain": rows(0, 60) + "<h2>Refunds</h2>" + want + rows(60, 120) + long + rows(120, 150), "box": "<div id=box style='height:400px;overflow:auto'>" + rows(0, 60) + want + rows(60, 90) + "</div>",
             "frame": "<p>Around it.</p><iframe src=/plain style='width:800px;height:420px'></iframe><p>Below it.</p>", "twice": rows(0, 40) + "<p>The door is green.</p>" + rows(40, 80) + "<p>The door is green.</p>"}
    class Site(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            name = self.path.strip("/"); body = sheets() if name == "far.pdf" else f"<!doctype html><meta charset=utf-8><title>Far {name}</title><style>body{{font:16px sans-serif}}</style>{pages.get(name, '')}".encode()
            self.send_response(200); self.send_header("Content-Type", "application/pdf" if name == "far.pdf" else "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass
    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start(); at, h = f"http://127.0.0.1:{web.server_port}/", Hands("farmark")
    try:
        p, hwnd = lc.start(h, at + "plain"); time.sleep(2); S = strokes.Strokes(st.Host()); g = tab = None
        def go(name):
            nonlocal g, tab
            tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"]); tab.js(f"location.href='{at}{name}';1"); time.sleep(4 if name == "far.pdf" else 1); tab.js("scrollTo(0,0);1"); g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; g.read()
        def mark(step, inside="document"):
            t = time.perf_counter(); r = told(lambda: S.serve({"do": "drag", **step}, g)); ms = round(1000 * (time.perf_counter() - t))
            return r, (tab.js(f"{inside}.getSelection().toString()") or "").replace("\n\n", "\n"), ms
        where = lambda inside="window": tab.js(f"(()=>{{const w={inside},r=w.getSelection().getRangeAt(0).getClientRects()[0];return r.bottom>0&&r.top<w.innerHeight}})()")
        go("plain")
        r, has, ms = mark({"select": {"about": "refunds"}}); check("the paragraph about something, far below", r is None and has == WANT and where(), (r, has, f"{ms} ms"))
        r, has, ms = mark({"select": "Note 3 speaks of ordinary things"}); check("and back up, far above", r is None and has == "Note 3 speaks of ordinary things" and where(), (r, has, f"{ms} ms"))
        r, has, ms = mark({"select": "The harbour list begins here.", "to": "harbour list ends here."}); check("longer than the window", r is None and has.startswith("The harbour list begins here. Boat 0") and has.endswith("Boat 699 sails at dawn. The harbour list ends here.") and where(), (r, len(has), f"{ms} ms"))
        r, has, ms = mark({"select": "Note 58 speaks", "to": "Note 62 speaks"}); check("over several paragraphs", r is None and has.startswith("Note 58 speaks") and has.endswith("Note 62 speaks") and WANT in has, (r, len(has), f"{ms} ms"))
        was = has; r, has, ms = mark({"select": "words that are not there"}); check("not there: told, and what he had marked stays", str(r).startswith("Trouble: I do not see") and has == was, (r, len(has)))
        rng, wrong = random.Random(7), []
        for _ in range(20):
            n = rng.randrange(150); say = f"Note {n} speaks of ordinary things like bread and butter, and goes on"; r, has, ms = mark({"select": say})
            if r or has != say or not where(): wrong.append((n, r, has[:60]))
        check("twenty places here and there, up and down", not wrong, wrong)
        class Deaf(farmark.Paper):
            """A page that does not let another program mark anything, so a hand has to."""
            def part(self, a, b): it = super().part(a, b); return Mute(it)
        class Mute:
            def __init__(self, it): self.it = it
            def Select(self): pass
            def Clone(self): return self.it.Clone()
            def __getattr__(self, name): return getattr(self.it, name)
        kept = farmark.Paper
        class Hand(Deaf):
            def raw(self, part): return part.it if isinstance(part, Mute) else part
            def edge(self, part, last=False): return super().edge(self.raw(part), last)
            def bring(self, part, last=False, beside=True): return super().bring(self.raw(part), last, beside)
            def pressable(self, part, last=False): return super().pressable(self.raw(part), last)
        farmark.Paper = Hand
        for name, step, ok in (("by hand, in pieces: from here to far below", {"select": "Note 20 speaks", "to": "Note 90 speaks"}, lambda x: x.startswith("Note 20 speaks") and x.endswith("Note 90 speaks")),
                               ("  and far above", {"select": "Note 2 speaks", "to": "Note 9 speaks"}, lambda x: x.startswith("Note 2 speaks") and x.endswith("Note 9 speaks")),
                               ("  longer than the window", {"select": "The harbour list begins here.", "to": "harbour list ends here."}, lambda x: x.startswith("The harbour list begins") and x.endswith("list ends here."))):
            r, has, ms = mark(step); check(name, r is None and ok(has), (r, len(has), has[:40], has[-40:], f"{ms} ms"))
        url = tab.js("location.href"); r, has, ms = mark({"select": "bread and butter, and goes on for a while so that it fills a line or two of the page.\nNote 41 speaks"}); check("  a link is where it begins: it is not pressed, and nothing stays marked", str(r).startswith("Trouble: I could not mark") and not has and tab.js("location.href") == url, (r, has[:60], tab.js("location.href")))
        farmark.Paper = kept
        go("box"); r, has, ms = mark({"select": {"about": "money"}}); check("in a part of the page that scrolls by itself", r is None and has == WANT and tab.js("box.scrollTop") > 500, (r, has, f"{ms} ms"))
        go("frame"); r, has, ms = mark({"select": {"about": "refunds"}}, "document.querySelector('iframe').contentDocument"); check("in a frame", r is None and has == WANT and where("document.querySelector('iframe').contentWindow"), (r, has, f"{ms} ms"))
        go("twice"); r, has, ms = mark({"select": "The door is green."}); check("twice there, both out of sight: he is told, and nothing is marked", "is there 2 times" in str(r) and not has, (r, has))
        tab.js("scrollTo(0,1e6);1"); time.sleep(.5); r, has, ms = mark({"select": "The door is green."}); check("  one of them shows: that one", r is None and has == "The door is green." and where(), (r, has, f"{ms} ms"))
        go("far.pdf")
        def pdf(step):
            t = time.perf_counter(); r = told(lambda: S.serve({"do": "drag", **step}, g)); ms = round(1000 * (time.perf_counter() - t)); main, inner = farmark.papers(g.doc); x = next((x for x in inner if "Note 0 speaks" in x.text), None); got = x and x.marked()
            return r, " ".join((got.GetText(-1) if got else "").split()), ms, bool(got and (x.edge(got) or x.edge(got, True)))
        r, has, ms, seen = pdf({"select": {"about": "money"}}); check("a PDF, eight pages down", r is None and has == "You get your money back within 14 days, if the parcel is unopened." and seen, (r, has, f"{ms} ms"))
        r, has, ms, seen = pdf({"select": "Note 3 speaks"}); check("  and back up", r is None and has == "Note 3 speaks" and seen, (r, has, f"{ms} ms"))
        r, has, ms, seen = pdf({"select": "Note 5 speaks", "to": "line two of note 80."}); check("  over many pages", r is None and has.startswith("Note 5 speaks") and has.endswith("line two of note 80.") and seen, (r, len(has), f"{ms} ms"))
    finally:
        lc.stop(); web.shutdown(); h.close()


if __name__ == "__main__":
    part = sys.argv[1:] or ["rules"]
    if "rules" in part: rules()
    if "browser" in part: browser()
    if "code" in part: code(part[-1])
    print("all good" if not bad else f"{len(bad)} wrong: {bad}", flush=True); os._exit(bool(bad))
