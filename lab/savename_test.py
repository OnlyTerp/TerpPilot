"""Save-box file names: document text, spoken corrections and instructions never become file names.
Also: knobs.menu collapses an expanded menu bar item before falling back. No window, no network.
"""
import contextlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import knobs
import letgo
import native
import pc
import pickers
import pilot
from horizon_script import Script


class FakeWin:
    def __init__(self, title, app, rows, window_id=501, pid=42):
        self.title, self.app = title, app
        self.at = dict(window_id=window_id, pid=pid)
        self.rows = {r["id"]: dict(r) for r in rows}
        self.text, self.labels, self.url, self.options = title, (), "", {}
        self.blind = self.old = self.painted = False
        self.snapshot = "s1"

    def read(self):
        return self

    def recent(self):
        return self

    def stir(self):
        return 0

    def describe(self):
        return f'Window: "{self.title}"\nControls:\n' + "\n".join(
            f'{{"id":{i},"role":"{r["role"]}","name":"{r.get("label","")}","value":"{r.get("value","")}"}}'
            for i, r in self.rows.items()
        )

    def holds(self, check):
        if isinstance(check, dict) and "id" in check and "value" in check:
            return (self.rows.get(check["id"]) or {}).get("value") == check["value"]
        return False


class FakeDriver:
    def __init__(self, win):
        self.win, self.calls = win, []

    def call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == "set_value":
            idx = int(str(args["element_token"]).split(":")[-1])
            self.win.rows = {k: ({**v, "value": args["value"]} if k == idx else v) for k, v in self.win.rows.items()}
        elif tool == "type_text":
            self.win.rows = {k: ({**v, "value": args["text"]} if v.get("focused") else v) for k, v in self.win.rows.items()}
        return dict(ok=True, ms=1, text="")


def fake_picker(said, order=None, asked=False, existing="Untitled 1.odt", title="Untitled 1 — LibreOffice Writer"):
    """Pickers instance with a stand-in Save As dialog; records any confirm() calls."""
    confirmed = []
    here = Path(tempfile.mkdtemp())
    tp = Box(check=lambda: None, name_question="file" if asked else "")
    host = Box(
        said=said,
        order=said if order is None else order,
        goal=said if order is None else order,
        terppilot=tp,
        approve=lambda *a: True,
        system=Box(files=Box(where=lambda name: (here, name), places={})),
    )
    p = pickers.Pickers(host)
    box = Box(at=101, kind="save", box=102, ok=103, title="Save As", address=None, type=104)
    p.open = lambda *a: box
    p.showing = lambda b: here
    p.confirm = lambda b, path, *a: (confirmed.append(path), Path(path).write_text("saved"))
    return p, box, here, confirmed, existing, title


class MenuCollapse(unittest.TestCase):
    def test_knobs_menu_collapses_expanded_bar_item_before_fallback(self):
        """Reproduces o03: knobs.menu expanded LibreOffice's File menu, timed out, and returned None leaving File open."""
        state = {"expanded": 0, "collapsed": 0}

        class Expand:
            @property
            def CurrentExpandCollapseState(self):
                return state["expanded"]

            def Expand(self):
                state["expanded"] = 1

            def Collapse(self):
                state["expanded"] = 0
                state["collapsed"] += 1

        win = Box(
            at=dict(window_id=77, pid=42),
            rows={0: dict(id=0, role="MenuItem", label="File", frame=dict(x=0, y=0, w=30, h=20))},
        )
        with (
            patch.object(knobs, "u", Box(IsWindowEnabled=lambda h: True, IsWindow=lambda h: True)),
            patch.object(knobs, "java", return_value=None),
            patch.object(knobs, "bar", return_value=None),
            patch.object(knobs, "tops", return_value=[]),
            patch.object(knobs, "element", return_value=object()),
            patch.object(knobs, "opener", return_value=Expand()),
            patch.object(knobs, "time", Box(perf_counter=iter([0.0, 0.5, 1.0, 2.0]).__next__, sleep=lambda _: None)),
        ):
            got = knobs.menu(win, ["File", "Save As"])
        self.assertIsNone(got)
        self.assertEqual(state["expanded"], 0, "knobs.menu left the File menu expanded on fallback")
        self.assertEqual(state["collapsed"], 1)


class PickerSaveName(unittest.TestCase):
    def run_save(self, name, said, *, order=None, asked=False, existing="Untitled 1.odt", title="Untitled 1 — LibreOffice Writer"):
        p, box, here, confirmed, _, _ = fake_picker(said, order=order, asked=asked, existing=existing, title=title)
        texts = {box.box: existing, box.type: "ODF Text Document (*.odt)"}
        with (
            patch.object(pickers, "text", lambda h: texts.get(h, "")),
            patch.object(pickers, "owners", lambda h: [box.at, 999]),
            patch.object(native, "title", lambda h: title if h == 999 else "Save As"),
            patch.object(pickers, "until", lambda f, *a: f()),
            patch.object(pickers.c, "WinDLL", lambda *a, **k: Box(AssocIsDangerous=lambda _: False)),
        ):
            return p.save(dict(name=name), None), confirmed

    def test_spoken_correction_and_document_text_rejected(self):
        """Reproduces o03: spoken correction tail or document text must never become a file name."""
        correction = "The flyer has to be ready earlier by the way, December 4th instead of the 11th, change that in the minutes."
        for bad in (
            "d of the 11th, change that in the minutes.",
            "change that in the minutes",
            "December 4th instead of the 11th",
            "The flyer has to be ready earlier",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(pc.Trouble):
                    self.run_save(bad, correction)

        minutes_order = (
            "meeting.txt on the desktop is what I scribbled down in the team meeting. "
            "Make proper minutes of it, minutes.odt in Documents: who was there, what we decided, and who does what until when."
        )
        for bad in (
            "Present: Beate, Jonas, Dana, and me.",
            "Winter sale yes from January 11 to 23",
            "who was there, what we decided",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(pc.Trouble):
                    self.run_save(bad, minutes_order)

    def test_valid_names_from_words_doc_or_question_allowed(self):
        minutes_order = (
            "meeting.txt on the desktop is what I scribbled down in the team meeting. "
            "Make proper minutes of it, minutes.odt in Documents: who was there, what we decided, and who does what until when."
        )
        for name, said, kw in (
            ("minutes", minutes_order, {}),
            ("minutes.odt", minutes_order, {}),
            ("Q4 Budget", "Save this as Q4 Budget on my desktop", {}),
            ("plan 12/24", "Save it as plan 12/24", {}),
            ("Letter to Mom", "Save this as Letter to Mom on my desktop.", {}),
            ("lamps.csv", "Call the file lamps.csv and save it", {}),
            ("minutes", "Save the changes", dict(existing="minutes.odt", title="minutes.odt — LibreOffice Writer")),
            ("", "Save it in Documents", dict(existing="minutes.odt", title="minutes.odt — LibreOffice Writer")),
            ("quarterly_notes", "quarterly_notes", dict(asked=True)),
        ):
            with self.subTest(name=name, said=said):
                _, confirmed = self.run_save(name, said, **kw)
                self.assertEqual(len(confirmed), 1)


U1, T1 = "Untitled 1.odt", "Untitled 1 — LibreOffice Writer"
GOOD = [  # his words, the name the planner writes, what stands in the box, title of the window, was he asked
 ("save it as Meeting Notes", "Meeting Notes"), ("save this as invoice 12 in Documents", "invoice 12"), ("call it draft two", "draft two"), ("call it draft two", "Draft 2"),
 ("export it as a pdf", "Untitled 1.pdf"), ("export it as a pdf", "Lamp offer.pdf", "Lamp offer.pdf", "Lamp offer.odt — LibreOffice Writer"), ("save as", "Untitled 1.odt"), ("save as", "Dear Anna.docx", "Dear Anna.docx", "Document1 - Word"),
 ("Save it under its heading", "Quarterly Report"), ("save it with the title of the document as its name", "Offer for the lamps"), ("Save this in Documents", "Meeting minutes"), ("save it with a fitting name", "Team meeting December"),
 ("Speichere das als Rechnung 12 in Dokumente", "Rechnung 12"), ("nenne es Angebot Müller", "Angebot Müller"), ("Speicher das unter Protokoll vom 4. Dezember", "Protokoll vom 4. Dezember"), ("Sichere es als Einkaufsliste für die Weihnachtsfeier im Büro am Freitag", "Einkaufsliste für die Weihnachtsfeier im Büro am Freitag"),
 ("guárdalo como presupuesto 2026", "presupuesto 2026"), ("guarda esto como Carta a mamá", "Carta a mamá"), ("ponle de nombre lista de compras", "lista de compras"), ("enregistre-le sous facture mars", "facture mars"),
 ("save it as 2026-12-31 report", "2026-12-31 report"), ("save it as Report 31.12.2026", "Report 31.12.2026"), ("save this as v0.5.4 notes", "v0.5.4 notes"), ("save it as budget.final.xlsx", "budget.final.xlsx"), ("save it as notes from today", "Notes 2026-12-31"),
 ("save it as minutes of the board meeting from december fourth", "Minutes of the board meeting 2026-12-04"), ("save it as Minutes of the Board Meeting on 4 December 2026", "Minutes of the Board Meeting on 4 December 2026"), ("rename it to Holiday plan", "Holiday plan"), ("give it the name Holiday plan for the whole family in Spain 2027", "Holiday plan for the whole family in Spain 2027"),
 ("save it as Smith, John", "Smith, John"), ("save it as Can you hear me", "Can you hear me"), ("save the song as Don't Stop Me Now", "Don't Stop Me Now"), ("save it as What is new?", "What is new?"), ("save the drawing as sunset", "sunset.png", "Untitled.png", "Untitled - Paint"),
 ("save the note as shopping list on my desktop", "shopping list.txt", "*.txt", "Untitled - Notepad"), ("save this file as server.py", "server.py", "Untitled-1", "● Untitled-1 - Visual Studio Code"), ("download the picture and call it cat", "cat.jpg", "IMG_2231.jpg", "Pets - Google Chrome"), ("download that", "IMG_2231.jpg", "IMG_2231.jpg", "Pets - Google Chrome"),
 ("save it as invoice twelve", "invoice 12"), ("save a copy with v2 at the end", "Offer v2.odt", "Offer.odt", "Offer.odt — LibreOffice Writer"), ("make a new document shopping list and save it", "shopping list"), ("Write a letter to Anna about the rent and save it in Documents", "Letter to Anna"),
 ("Meeting notes for the third of December", "Meeting notes for the third of December", U1, T1, True), ("the one with the lamps", "Lamps", U1, T1, True), ("save it as Acme Inc.", "Acme Inc."), ("save it as plan 12/24", "plan 12/24"), ("save it as budget", r"C:\Papers\budget.odt"),
 ("save it as 'fix the roof'", "fix the roof"), ("save it as fix the roof", "fix the roof"), ("", "Report"), ("save the poem as The road is long", "The road is long"), ("call it a guide to what is new here", "Guide to what is new here"),
]
FLYER = "The flyer has to be ready earlier by the way, December 4th instead of the 11th, change that in the minutes."
SCRIB = "Make proper minutes of it, minutes.odt in Documents: who was there, what we decided, and who does what until when."
BAD = [(FLYER, x) for x in ("d of the 11th, change that in the minutes.", "change that in the minutes", "change that in the minutes.odt", "December 4th instead of the 11th", "The flyer has to be ready earlier", "flyer has to be ready earlier", "ad of the 11th", "by the way, December 4th")] + [
 (SCRIB, x) for x in ("Present: Beate, Jonas, Dana, and me.", "Winter sale yes from January 11 to 23", "who was there, what we decided", "who does what until when", "Dear Anna,\nthe lamps are here")] + [
 ("save it as minutes, and by the way change that in the minutes", "change that in the minutes"), ("save it as budget", "save it as budget"), ("save it", "We decided that the flyer will be ready on Friday"), ("Save it as minutes and the date has to be the 4th", "the date has to be the 4th")]


class OrdinaryNames(unittest.TestCase):
    def test_ordinary_wishes_are_not_asked_about(self):
        for said, name, *more in GOOD:
            was, title, asked = [*more, *(U1, T1, False)[len(more):]]
            with self.subTest(said=said, name=name):
                self.assertEqual(pickers.save_name_reason(name, said, existing=was, title=title, asked=asked), "")

    def test_what_he_said_or_wrote_is_no_name(self):
        for said, name in BAD:
            with self.subTest(name=name):
                self.assertTrue(pickers.save_name_reason(name, said, existing=U1, title=T1))


class SaveHoldWhileJobRuns(unittest.TestCase):
    """He corrects the file name, or takes the save back, while the job runs: nothing may be written before that is clear."""

    def run_save(self, hold):
        said = "Save it as draft.txt"
        p, box, here, confirmed, existing, title = fake_picker(said)
        p.host.terppilot.ledger = Box(savefile=lambda: {"gone": ("gone", ""), "ask": ("hold", ""), "": ("free", "")}[hold])
        texts = {box.box: existing, box.type: "ODF Text Document (*.odt)"}
        with (
            patch.object(pickers, "text", lambda h: texts.get(h, "")),
            patch.object(pickers, "owners", lambda h: [box.at, 999]),
            patch.object(native, "title", lambda h: title if h == 999 else "Save As"),
            patch.object(pickers, "until", lambda f, *a: f()),
            patch.object(pickers.c, "WinDLL", lambda *a, **k: Box(AssocIsDangerous=lambda _: False)),
        ):
            try:
                p.save(dict(name="draft.txt"), None)
                return "written", confirmed
            except pc.Trouble as e:
                return str(e), confirmed

    def test_a_taken_back_save_writes_no_file_at_all(self):
        out, confirmed = self.run_save("gone")
        self.assertEqual(confirmed, [])
        self.assertIn("no file is to be written at all", out)
        self.assertIn("rest of his request", out)                       # the job itself is not over, only the save

    def test_an_unclear_correction_writes_nothing_before_his_answer(self):
        out, confirmed = self.run_save("ask")
        self.assertEqual(confirmed, [])
        self.assertIn("ask him which name", out)

    def test_without_a_correction_the_save_goes_through(self):
        out, confirmed = self.run_save("")
        self.assertEqual(len(confirmed), 1, out)


class DirectSaveBoxGuard(unittest.TestCase):
    def make_save_dialog(self, existing="Untitled 1.odt"):
        return FakeWin(
            title="Save As",
            app="soffice.bin",
            rows=[
                dict(id=1, role="Edit", label="File name:", value=existing, focused=True),
                dict(id=2, role="Button", label="Save"),
                dict(id=3, role="Button", label="Cancel"),
            ],
        )

    def test_direct_set_and_type_in_save_dialog_refuses_instruction_and_doc_text(self):
        correction = "The flyer has to be ready earlier by the way, December 4th instead of the 11th, change that in the minutes."
        for step in (
            dict(do="set", id=1, value="d of the 11th, change that in the minutes."),
            dict(do="type", text="d of the 11th, change that in the minutes."),
            dict(do="set", id=1, value="Present: Beate, Jonas, Dana"),
        ):
            with self.subTest(step=step):
                win = self.make_save_dialog()
                drv = FakeDriver(win)
                desk = Box(describe=lambda _: "", current=lambda: win, known=lambda _: win, windows=list, rolling=lambda: False)
                turns = iter([
                    [step, dict(do="click", id=2), dict(do="done", say="Saved.")],
                    [dict(do="ask", say="What should I name the file?")],
                ])
                tp = pilot.TerpPilot(drv, Script(lambda _: next(turns)), lambda *a, **k: True)
                with patch.object(knobs, "put", return_value=False), patch.object(letgo, "during", lambda *a: contextlib.nullcontext()):
                    res = tp.run(correction, win, 4, desk)
                self.assertNotEqual(res["status"], "done")
                self.assertEqual(win.rows[1]["value"], "Untitled 1.odt")
                self.assertFalse(any(c[0] in ("set_value", "type_text") for c in drv.calls))

    def test_direct_set_in_save_dialog_allows_requested_name_and_normal_editor_unaffected(self):
        win = self.make_save_dialog()
        drv = FakeDriver(win)
        desk = Box(describe=lambda _: "", current=lambda: win, known=lambda _: win, windows=list, rolling=lambda: False)
        turns = iter([
            [dict(do="set", id=1, value="minutes.odt"), dict(do="done", expect=[dict(id=1, value="minutes.odt")], say="Typed name.")],
            [dict(do="done", expect=[dict(id=1, value="minutes.odt")], say="Typed name.")],
        ])
        tp = pilot.TerpPilot(drv, Script(lambda _: next(turns)), lambda *a, **k: True)
        with patch.object(knobs, "put", return_value=False), patch.object(letgo, "during", lambda *a: contextlib.nullcontext()):
            res = tp.run("Set the file name to minutes.odt", win, 4, desk)
        self.assertEqual(res["status"], "done", res)
        self.assertEqual(win.rows[1]["value"], "minutes.odt")

        # Normal document editor: typing document text / correction text is never blocked.
        pad = FakeWin(
            title="meeting.txt - Notepad",
            app="notepad.exe",
            rows=[dict(id=1, role="Edit", label="Text Editor", value="", focused=True)],
        )
        drv2 = FakeDriver(pad)
        desk2 = Box(describe=lambda _: "", current=lambda: pad, known=lambda _: pad, windows=list, rolling=lambda: False)
        turns2 = iter([
            [dict(do="set", id=1, value="December 4th instead of the 11th"), dict(do="done", expect=[dict(id=1, value="December 4th instead of the 11th")], say="Wrote it.")],
            [dict(do="done", expect=[dict(id=1, value="December 4th instead of the 11th")], say="Wrote it.")],
        ])
        tp2 = pilot.TerpPilot(drv2, Script(lambda _: next(turns2)), lambda *a, **k: True)
        with patch.object(knobs, "put", return_value=False), patch.object(letgo, "during", lambda *a: contextlib.nullcontext()):
            res2 = tp2.run("Write December 4th instead of the 11th", pad, 4, desk2)
        self.assertEqual(res2["status"], "done", res2)
        self.assertEqual(pad.rows[1]["value"], "December 4th instead of the 11th")


if __name__ == "__main__":
    unittest.main()
