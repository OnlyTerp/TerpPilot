"""Line edits on disk: openfile resolves blind/preview VS Code tabs, multi-line type does not mangle lines,
and saves verify exact byte-for-byte readback on disk, restoring original bytes and reporting on mismatch.
No window, no network.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import openfile
import page
import pilot
import proof
import saves

REQ_BEFORE = (
    b"flask==3.0.3\r\n"
    b"requests==2.31.0\r\n"
    b"pillow==11.3.0\r\n"
    b"urllib3==2.2.1\r\n"
    b"python-dateutil==2.9.0\r\n"
    b"gunicorn==22.0.0\r\n"
)

REQ_WANT = (
    b"flask==3.0.3\r\n"
    b"requests==2.32.4\r\n"
    b"pillow==11.3.0\r\n"
    b"urllib3==2.5.0\r\n"
    b"python-dateutil==2.9.0\r\n"
    b"gunicorn==23.0.0\r\n"
)


class OpenfileBlindPreview(unittest.TestCase):
    def test_blind_preview_tab_without_text_pattern_still_resolves_unique_explorer_path(self):
        """Reproduces c07: VS Code in non-screen-reader mode with preview tab 'requirements.txt, preview'."""
        with tempfile.TemporaryDirectory() as folder:
            req = Path(folder) / "requirements.txt"
            req.write_bytes(REQ_BEFORE)
            el = Box(
                CurrentName="The editor is not accessible at this time.",
                CurrentHasKeyboardFocus=False,
                GetCurrentPattern=lambda pid: None,  # no TextPattern in non-accessible mode
            )
            win = Box(
                app="Code.exe",
                url=openfile.INSIDE + "workbench.html",
                title="requirements.txt - shop-api - Visual Studio Code",
                at=dict(window_id=55, pid=99),
                body=[
                    dict(id=52, role="TreeItem", label="requirements.txt", focused=True),
                    dict(id=53, role="Group", label=str(req)),
                    dict(id=83, role="TabItem", label="requirements.txt, preview"),
                    dict(id=84, role="Group", label="requirements.txt"),
                    dict(id=113, role="Button", label="Ln 1, Col 1"),
                ],
                monaco=lambda r: False,
            )
            with (
                patch.object(openfile, "unseen", return_value=[dict(id=None, el=el, web=True, role="Edit", label=el.CurrentName, value="", focused=False, unseen=True)]),
                patch.object(openfile, "tab", return_value=("", False)),
                patch.object(page, "client", return_value=Box(ElementFromHandle=lambda h: object())),
            ):
                f = openfile.of(win)
                self.assertIsNotNone(f, "openfile.of returned None for non-accessible VS Code preview tab")
                self.assertEqual(f.path, str(req))
                self.assertTrue(f.saved)
                self.assertTrue(f.whole)
                self.assertTrue(f.blind)
                self.assertIn("requests==2.31.0", f.text)
                note = openfile.note(win)
                self.assertIn('{"do":"openfile"}', note)

    def test_duplicate_explorer_paths_are_never_guessed(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a", Path(folder) / "b"
            a.mkdir()
            b.mkdir()
            ra, rb = a / "requirements.txt", b / "requirements.txt"
            ra.write_bytes(REQ_BEFORE)
            rb.write_bytes(REQ_BEFORE)
            el = Box(CurrentName="The editor is not accessible at this time.", GetCurrentPattern=lambda pid: None)
            win = Box(
                app="Code.exe",
                url=openfile.INSIDE + "workbench.html",
                title="requirements.txt - shop-api - Visual Studio Code",
                at=dict(window_id=55, pid=99),
                body=[
                    dict(id=1, role="Group", label=str(ra)),
                    dict(id=2, role="Group", label=str(rb)),
                ],
                monaco=lambda r: False,
            )
            with (
                patch.object(openfile, "unseen", return_value=[dict(id=None, el=el, web=True, role="Edit", label=el.CurrentName, value="", focused=False, unseen=True)]),
                patch.object(openfile, "tab", return_value=("", False)),
                patch.object(page, "client", return_value=Box(ElementFromHandle=lambda h: object())),
            ):
                f = openfile.of(win)
                self.assertIsNotNone(f)
                self.assertEqual(f.path, "")


class ExactLineDiskReadback(unittest.TestCase):
    def test_apply_lines_preserves_eol_and_untouched_bytes(self):
        want = saves.apply_lines(
            REQ_BEFORE,
            [
                ("requests==2.31.0", "requests==2.32.4"),
                ("urllib3==2.2.1", "urllib3==2.5.0"),
                ("gunicorn==22.0.0", "gunicorn==23.0.0"),
            ],
        )
        self.assertEqual(want, REQ_WANT)

    def test_verify_and_restore_accepts_exact_and_restores_every_mismatch(self):
        with tempfile.TemporaryDirectory() as folder:
            req = Path(folder) / "requirements.txt"

            # Exact wanted lines differ; untouched lines & CRLF byte-for-byte identical.
            req.write_bytes(REQ_WANT)
            ok, why = saves.verify_and_restore(str(req), REQ_BEFORE, REQ_WANT)
            self.assertTrue(ok, why)
            self.assertEqual(why, "")
            self.assertEqual(req.read_bytes(), REQ_WANT)

            # c07 failure 1: mangled onto one line (newlines turned into spaces).
            mangled = b"flask==3.0.3 requests==2.32.4 pillow==11.3.0 urllib3==2.5.0 python-dateutil==2.9.0 gunicorn==23.0.0 "
            req.write_bytes(mangled)
            ok, why = saves.verify_and_restore(str(req), REQ_BEFORE, REQ_WANT)
            self.assertFalse(ok)
            self.assertIn("put", why.casefold())
            self.assertEqual(req.read_bytes(), REQ_BEFORE)

            # c07 failure 2: an untouched line (pillow) was also modified.
            wrong_line = REQ_WANT.replace(b"pillow==11.3.0", b"pillow==10.3.0")
            req.write_bytes(wrong_line)
            ok, why = saves.verify_and_restore(str(req), REQ_BEFORE, REQ_WANT)
            self.assertFalse(ok)
            self.assertEqual(req.read_bytes(), REQ_BEFORE)

            # c07 failure 3: CRLF silently rewritten to LF on untouched lines.
            lf_only = REQ_WANT.replace(b"\r\n", b"\n")
            req.write_bytes(lf_only)
            ok, why = saves.verify_and_restore(str(req), REQ_BEFORE, REQ_WANT)
            self.assertFalse(ok)
            self.assertEqual(req.read_bytes(), REQ_BEFORE)

            # c07 failure 4: extra unasked library added.
            extra_line = b"django==5.1.4\r\n" + REQ_WANT
            req.write_bytes(extra_line)
            ok, why = saves.verify_and_restore(str(req), REQ_BEFORE, REQ_WANT)
            self.assertFalse(ok)
            self.assertEqual(req.read_bytes(), REQ_BEFORE)

    def test_save_object_verifies_vscode_file_on_disk_and_restores_on_mismatch(self):
        """saves.Save must verify VS Code files on disk (not skip them as web pages) and restore on wrong lines."""
        with tempfile.TemporaryDirectory() as folder:
            req = Path(folder) / "requirements.txt"
            req.write_bytes(REQ_BEFORE)
            win = Box(
                at=dict(window_id=7, pid=0),
                app="Code.exe",
                url=openfile.INSIDE + "workbench.html",
                title="● requirements.txt - shop-api - Visual Studio Code",
                rows={},
                body=[],
                text="",
                labels=(),
                tap=1,
                read=lambda: win,
            )
            fake_u = Box(IsWindow=lambda h: True, IsWindowVisible=lambda h: True, IsWindowEnabled=lambda h: True, EnumWindows=lambda *a: None)
            fake_native = Box(u=fake_u, c=saves.native.c, w=saves.native.w, PROC=lambda f: f, k=Box(OpenProcess=lambda *a: 0), popups=lambda h: [], home=lambda h: 0, title=lambda h: win.title, message=lambda h: ("", []), says=lambda h: False)
            file_obj = openfile.File("requirements.txt", str(req), "", {})
            with (
                patch.object(saves, "native", fake_native),
                patch.object(proof, "native", fake_native),
                patch.object(openfile, "of", return_value=file_obj),
            ):
                press = proof.Press(dict(do="key", keys="ctrl+s"), "ctrl+s", win)
                s = saves.Save("ctrl+s", press, win, expect=(REQ_BEFORE, REQ_WANT))
                self.assertEqual(s.file, str(req))
                # Simulate VS Code writing wrong lines (mangled single line) and clearing the dot.
                req.write_bytes(b"flask==3.0.3 requests==2.32.4 pillow==11.3.0 urllib3==2.5.0 ")
                win.title = "requirements.txt - shop-api - Visual Studio Code"
                state = s.look(wait=0.05)
                self.assertEqual(state, "no")
                self.assertEqual(req.read_bytes(), REQ_BEFORE)
                self.assertIn("put", s.why.casefold())

                # Now simulate exact wanted bytes written to disk.
                win.title = "● requirements.txt - shop-api - Visual Studio Code"
                s2 = saves.Save("ctrl+s", press, win, expect=(REQ_BEFORE, REQ_WANT))
                req.write_bytes(REQ_WANT)
                win.title = "requirements.txt - shop-api - Visual Studio Code"
                self.assertEqual(s2.look(wait=0.05), "yes")
                self.assertEqual(s2.how, "the file")
                self.assertEqual(req.read_bytes(), REQ_WANT)


class VSCodeMultilineTypeGuard(unittest.TestCase):
    def test_multiline_type_in_nonempty_vscode_file_refused_and_never_collapses_lines(self):
        """Reproduces c07 brain[6]: typing whole requirements.txt into blind VS Code collapsed newlines to spaces."""
        written_calls = []

        class BlindVSCode:
            at = dict(window_id=88, pid=10)
            app = "Code.exe"
            url = openfile.INSIDE + "workbench.html"
            title = "requirements.txt - shop-api - Visual Studio Code"
            rows = {}
            body = []
            text = ""
            labels = ()
            blind = False
            painted = None
            old = False
            tap = 1

            def read(self):
                return self

            def recent(self):
                return self

            def cursor(self):
                return None  # non-screen-reader VS Code exposes no focused Edit row in body

            def typing(self):
                return True

            def lines(self, row):
                return True

            def monaco(self, row):
                return bool(row and row.get("unseen"))

            def write(self, text, many, *a, **kw):
                written_calls.append((text, many))

            def value_of(self, row):
                return ""

            def stir(self):
                return 0

            def describe(self):
                return self.title

        win = BlindVSCode()
        tp = pilot.TerpPilot(Box(call=lambda *a, **k: dict(ok=True, ms=1, text="")), Box(), lambda *a, **k: True)
        tp.window = win
        tp.goal = "raise the versions in requirements.txt"
        tp.order = tp.goal
        step = dict(do="type", text="flask==3.0.3\nrequests==2.32.4\npillow==11.3.0\n")
        file_obj = openfile.File("requirements.txt", r"C:\shop\requirements.txt", "", dict(role="Edit", unseen=True, focused=True))
        file_obj.text, file_obj.saved, file_obj.whole, file_obj.blind = REQ_BEFORE.decode(), True, True, True
        with (
            patch.object(openfile, "of", return_value=file_obj),
            patch.object(openfile, "box", return_value=file_obj.row),
            patch.object(openfile, "steers", return_value=""),
            patch.object(pilot, "runs", return_value=False),
        ):
            with self.assertRaises(pilot.Stop) as ctx:
                tp.act(step, win)
            self.assertIn("openfile", str(ctx.exception))
            self.assertEqual(written_calls, [])

            # Even when by_hand is explicitly set, on_page must preserve multi-line (many=True), never collapse \n to spaces.
            tp.by_hand = tp.goal
            tp.on_page(step, win, None)
            self.assertEqual(len(written_calls), 1)
            self.assertTrue(written_calls[0][1], "window.write called with many=False in VS Code, collapsing newlines to spaces")

    def test_note_file_edit_tracks_multiline_replacement_for_save_verification(self):
        with tempfile.TemporaryDirectory() as folder:
            req = Path(folder) / "requirements.txt"
            req.write_bytes(REQ_BEFORE)
            win = Box(
                at=dict(window_id=9, pid=0),
                app="Code.exe",
                url=openfile.INSIDE + "workbench.html",
                title="requirements.txt - shop-api - Visual Studio Code",
                tap=1,
            )
            tp = pilot.TerpPilot(Box(call=lambda *a, **k: dict(ok=True, ms=1, text="")), Box(), lambda *a, **k: True)
            with patch.object(openfile, "path_of", return_value=str(req)):
                tp.note_file_edit(win, "flask==3.0.3\nrequests==2.32.4\npillow==11.3.0\nurllib3==2.5.0\npython-dateutil==2.9.0\ngunicorn==23.0.0\n")
                expect = tp.file_expect(win)
            self.assertEqual(expect, (REQ_BEFORE, REQ_WANT))


if __name__ == "__main__":
    unittest.main()
