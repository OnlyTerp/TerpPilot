"""What a save leaves on disk in VS Code: it is looked at byte by byte and told, and never written over. Several lines that are typed stay several lines, in every program.
No window, no network.
"""
import sys
import contextlib
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import codewindow
import knobs
import letgo
import native
import openfile
import page
import pilot
import proof
import saves
from savename_test import FakeDriver, FakeWin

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


class WhichFile(unittest.TestCase):
    def test_a_name_alone_is_no_file(self):
        """VS Code without its mode for screen readers, and a tab that tells no path. The list of files shows one requirements.txt, and that need not be the open one."""
        with tempfile.TemporaryDirectory() as folder:
            other = Path(folder) / "requirements.txt"
            other.write_bytes(REQ_BEFORE)
            el = Box(CurrentName="The editor is not accessible at this time.", GetCurrentPattern=lambda pid: None)
            row = dict(id=None, el=el, web=True, role="Edit", label=el.CurrentName, value="", focused=True, unseen=True)
            win = Box(app="Code.exe", url=openfile.INSIDE + "workbench.html", title="requirements.txt - shop-api - Visual Studio Code", at=dict(window_id=55, pid=99), monaco=lambda r: False,
                      body=[dict(id=1, role="TreeItem", label="requirements.txt"), dict(id=2, role="Group", label=str(other)), dict(id=3, role="TabItem", label="requirements.txt, preview"), dict(id=4, role="Button", label="Ln 1, Col 1")])
            with patch.object(openfile, "unseen", return_value=[row]), patch.object(openfile, "tab", return_value=("", False)), patch.object(page, "client", return_value=Box(ElementFromHandle=lambda h: object())):
                file = openfile.of(win)
                self.assertEqual((file.name, file.path, file.text), ("requirements.txt", "", ""))
                self.assertFalse(file.whole)
                self.assertIn('{"do":"openfile"}', openfile.note(win))


def later(file, raw):
    """Somebody writes the file a second after it was looked at. Without that a text of the same length can have the same time as well."""
    was = file.stat().st_mtime_ns
    file.write_bytes(raw)
    os.utime(file, ns=(was + 10 ** 9,) * 2)


@contextlib.contextmanager
def saving(path, expect, **more):
    """A press of ctrl+s in VS Code with this file in front. Gives the window and the saving."""
    win = Box(at=dict(window_id=7, pid=0), app="Code.exe", url=openfile.INSIDE + "workbench.html", title=f"\u25cf {path.name} - shop-api - Visual Studio Code",
              rows={}, body=[], text="", labels=(), tap=1, read=lambda: win)
    u = Box(IsWindow=lambda h: True, IsWindowVisible=lambda h: True, IsWindowEnabled=lambda h: True, EnumWindows=lambda *a: None)
    fake = Box(u=u, c=native.c, w=native.w, PROC=lambda f: f, k=Box(OpenProcess=lambda *a: 0), popups=lambda h: [], home=lambda h: 0, title=lambda h: win.title, message=lambda h: ("", []), says=lambda h: False)
    with patch.object(saves, "native", fake), patch.object(proof, "native", fake), patch.object(openfile, "of", return_value=openfile.File(path.name, str(path), "", {})):
        yield win, saves.Save("ctrl+s", proof.Press(dict(do="key", keys="ctrl+s"), "ctrl+s", win), win, expect=expect, **more)


class NothingOfHisIsLost(unittest.TestCase):
    """Between our reading and our look at the saved file anybody can have written it. Whatever stands there then stays, byte for byte."""
    BEFORE, WANT = REQ_BEFORE, REQ_WANT
    OTHERS = dict(
        his_line=REQ_WANT + b"rich==13.9.4\r\n", his_line_and_not_ours=REQ_BEFORE + b"rich==13.9.4\r\n", formatter=REQ_WANT.replace(b"==", b" == "), git_checkout=b"flask==2.0.0\r\n",
        an_agent=REQ_WANT.replace(b"pillow==11.3.0", b"pillow==12.0.0"), line_ends=REQ_WANT.replace(b"\r\n", b"\n"), a_bom=b"\xef\xbb\xbf" + REQ_WANT, utf_16=REQ_WANT.decode().encode("utf-16"),
        no_last_line_end=REQ_WANT.rstrip(), emptied=b"", large=REQ_WANT * 40000)

    def test_what_others_wrote_stays(self):
        for who, theirs in self.OTHERS.items():
            with self.subTest(who=who), tempfile.TemporaryDirectory() as folder:
                file = Path(folder) / "requirements.txt"
                file.write_bytes(self.BEFORE)
                with saving(file, (self.BEFORE, self.WANT)) as (win, save):
                    later(file, theirs)
                    win.title = win.title[2:]
                    state = save.look(wait=.5)
                self.assertEqual(file.read_bytes(), theirs)
                self.assertNotEqual(state, "no")            # it is saved: only what is in it is not just ours
                if who not in ("emptied", "large"):
                    self.assertRegex(save.odd, "look at it|line ends")

    def test_gone_renamed_or_read_only(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "requirements.txt"
            file.write_bytes(self.BEFORE)
            with saving(file, (self.BEFORE, self.WANT)) as (win, save):
                file.rename(file.with_name("old.txt"))
                self.assertNotEqual(save.look(wait=.05), "yes")
            self.assertEqual([x.name for x in Path(folder).iterdir()], ["old.txt"])         # a file that he took away does not come back
            file.write_bytes(self.WANT + b"his")
            os.chmod(file, 0o444)
            self.assertIn("look at it", saves.besides(str(file), self.BEFORE, self.WANT))
            os.chmod(file, 0o666)

    def test_ours_alone_is_saved_without_a_word(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "requirements.txt"
            file.write_bytes(self.BEFORE)
            with saving(file, (self.BEFORE, self.WANT)) as (win, save):
                later(file, self.WANT)
                win.title = win.title[2:]
                self.assertEqual((save.look(wait=.5), save.how, save.odd), ("yes", "the file", ""))
            self.assertEqual(saves.besides(str(file), self.BEFORE, self.WANT), "")
            file.write_bytes(self.OTHERS["an_agent"])
            self.assertIn("(line 3)", saves.besides(str(file), self.BEFORE, self.WANT))


class WhatIsExpected(unittest.TestCase):
    def test_every_other_byte_stays(self):
        got = saves.apply_lines
        self.assertEqual(got(b"a\r\nb\nc\r\nd", "b\n", "x\ny\n"), b"a\r\nx\ny\nc\r\nd")            # mixed line ends, none at the end
        self.assertEqual(got(b"\xef\xbb\xbfa\r\nb\r\n", "b\n", "\u00e4\n"), b"\xef\xbb\xbfa\r\n\xc3\xa4\r\n")
        self.assertEqual(got(b"a\r\nb", "b", "b\nc"), b"a\r\nb\r\nc")
        self.assertIsNone(got(b"b\nb\n", "b\n", "c\n"))

    def editor(self, path):
        e = object.__new__(codewindow.Editor)
        e.me, e.hwnd, e.path = Box(file_edits={}), 7, str(path)
        return e

    def test_two_changes_in_a_row_and_what_he_had_not_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "a.txt"
            file.write_bytes(b"one\r\ntwo\r\n")
            e, kept = self.editor(file), lambda: next(iter(e.me.file_edits.values()), None)
            e.piece = "one\n", "1\n"
            e.expects(file.read_bytes(), "one\ntwo\n")
            e.piece = "two\n", "2\n"
            e.expects(file.read_bytes(), "1\ntwo\n")
            self.assertEqual(kept()[:2], (b"one\r\ntwo\r\n", b"1\r\n2\r\n"))
            e.piece = "2\n", "3\n"
            e.expects(file.read_bytes(), "1\nhis own line\n2\n")          # that line is in no file yet, so nobody knows what the saved one will look like
            self.assertIsNone(kept())


class SeveralLinesInOtherPrograms(unittest.TestCase):
    def test_lines_that_he_wants_at_the_end_are_kept(self):
        """"Write milk and bread below it" in Notepad, and then ctrl+s: what is typed at the cursor is not all of the file."""
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "shopping.txt"
            file.write_bytes(b"eggs\r\nrice\r\n")
            win = FakeWin(f"{file} - Notepad", "notepad.exe", [dict(id=1, role="Edit", label="Text Editor", value="eggs\nrice\n", focused=True)])
            me = pilot.TerpPilot(FakeDriver(win), Box(), lambda *a, **k: True)
            me.goal = me.order = "write milk and bread below it"
            with patch.object(knobs, "put", return_value=False), patch.object(letgo, "during", lambda *a: contextlib.nullcontext()), patch.object(native, "title", lambda h: win.title):
                me.act(dict(do="type", text="milk\nbread\n"), win)
                self.assertIsNone(me.file_expect(win))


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

            # Where VS Code lists its box, several lines go to the cursor as they always did.
            with patch.object(pilot.codetyped, "unseen", return_value=None), contextlib.suppress(Exception):
                tp.act(step, win)
            self.assertTrue(written_calls and written_calls.pop())

            # Even when by_hand is explicitly set, on_page must preserve multi-line (many=True), never collapse \n to spaces.
            tp.by_hand = tp.goal
            tp.on_page(step, win, None)
            self.assertEqual(len(written_calls), 1)
            self.assertTrue(written_calls[0][1], "window.write called with many=False in VS Code, collapsing newlines to spaces")


if __name__ == "__main__":
    unittest.main()
