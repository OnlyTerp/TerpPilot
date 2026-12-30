"""A successful press is not necessarily a successful job. Same parts, helpful and lying windows."""
from here import LAB, ROOT, SCRATCH
import os, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]
if sys.platform != "win32":
    import native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
import appbook, formfill, outcome, pagelist, retouch, system, teamchat, undo
from formfill_test import Page, desk
from retouch_test import Pretend, bench
from teamchat_test import Lines, TALKS
from pc import Trouble


class Clock:
    now = 0

    def sleep(self, seconds):
        self.now += seconds

    def perf_counter(self):
        return self.now

    monotonic = perf_counter


def end(part, back):
    return outcome.of(back, part.PROOF)


def field(name, value, cheat=""):
    w = Page(("Edit", name), ("Edit", "Comments"))
    f, _, _ = desk(w)
    clock = Clock()
    def edit(r):
        if cheat == "prefix": r.update(value=value + " extra")
        if cheat == "half": r.update(value=value[:len(value) // 2])
        if cheat == "other": r.update(label="Billing address")
        if cheat == "page": w.url += "/other"
        if cheat == "rollback": w.stir = lambda: clock.now >= 1 and r.update(value="Old value")
    w.after = edit
    with patch.object(formfill, "time", clock):
        form = formfill.Form(w)
        return form.value(formfill.put(f.host, form, form.all[0], value))


def amend(text, request, cheat=False):
    w = Pretend(text)
    _, part = bench(w)
    put = retouch.Place.put
    def typing(place, new, marked):
        put(place, new, marked)
        if cheat:
            w.raw = w.raw.replace("\n", "").replace("Anna May", "AnnaMay")
            w.sel = [len(w.raw)] * 2
    with patch.object(retouch.Place, "put", typing), patch.object(undo, "until", lambda test, *args: test()):
        back = part.serve(part.quick(request, w), w)
    return end(part, back), w.text, part.outcome


def open_file(path, title, already=False):
    part = system.System.__new__(system.System)
    started, raised = [], []
    part.front = raised.append
    part.windows = lambda: [(3, 0, "reader.exe", title)] if started or already else []
    with patch.object(os, "startfile", started.append, create=True), patch.object(system, "starts", lambda p: False), \
            patch.object(system, "until", lambda test, *args: test()), patch.object(system.u, "IsWindow", lambda h: True):
        return end(part, part.open(str(path))), started, raised


def link(url, landed):
    row = dict(id=4, label="Details", value=url, role="Hyperlink", at=(0, 0, 40, 20))
    w = Fake(doc=True, rows={4: row}, body=[row], url="https://example.org/items", title="Products", tap=True)
    w.steady = lambda: w
    def press(step, page):
        page.url = landed
        page.title = "Updated"
        page.rows = {7: dict(row, id=7)}
    part = pagelist.Pagelist(Fake(terppilot=Fake(act=press, check=lambda: None, risk=lambda *a: None)))
    part.which = lambda *a: row
    with patch.object(pagelist, "inview", lambda *a: True):
        return end(part, part.serve(dict(do="listed", n=1), w)), part.outcome


def status(clear, works):
    class Profile(Lines):
        editing, shown = False, "Lunch" if clear else ""

        @property
        def body(self):
            rows = super().body
            user = next(x for x in rows if x["id"] == "user")
            if self.shown:
                user["label"] += ", " + self.shown
            if self.editing:
                rows += [dict(user, role="Edit", label="Status", id="status"), dict(user, id="save", label="Save")]
            return rows

        def click(self, row):
            if row["id"] == "save":
                self.editing = False
                if works:
                    self.shown = self.typed["status"]

        def set(self, row, text):
            self.typed[row["id"]] = text

    w = Profile(TALKS(), "design")
    part = teamchat.Teamchat(Fake(terppilot=Fake(check=lambda: None, past=undo.Past())))
    part.small = lambda *a: None
    def menu(*a):
        if clear and works:
            w.shown = ""
        w.editing = not clear
        return True
    part.menu = menu
    with patch.object(teamchat, "time", Clock()):
        return end(part, part.status(dict(clear=clear, text="" if clear else "Lunch"), "slack", w))


def chat(act, target, changed):
    class Chat(Lines):
        flag = ""
        @property
        def body(self):
            rows = super().body
            rows.append(dict(next(x for x in rows if x["id"] == "user"), id="mute", label="Notifications"))
            for r in rows:
                if r["id"] == "list " + changed and self.flag:
                    r["label"] += ", " + self.flag
            return rows
    w = Chat({target: ("channel", TALKS()["design"][1]), "other": ("channel", [])}, target)
    part = teamchat.Teamchat(Fake(terppilot=Fake(check=lambda: None, past=undo.Past())))
    part.small = lambda *a: None
    part.tools = lambda *a: True
    part.menu = lambda *a: setattr(w, "flag", "muted" if act == "mute" else "unread") or True
    with patch.object(teamchat, "time", Clock()):
        return end(part, getattr(part, act)({}, "slack", w))


class Proof(unittest.TestCase):
    def test_wrong_field_or_incomplete_value(self):
        for cheat in ("prefix", "half", "other", "page", "rollback"):
            with self.subTest(cheat=cheat), self.assertRaises(Trouble):
                field("Street", "West Branch", cheat)

    def test_list_boundary(self):
        result, text, told = amend("- One", "new line", True)
        self.assertEqual(text, "- One")
        self.assertEqual(result.status, "unsure", told)

    def test_spaces_are_part_of_the_edit(self):
        result, text, told = amend("Call Ada", "Replace Ada with Anna May", True)
        self.assertEqual(text, "Call AnnaMay")
        self.assertEqual(result.status, "unsure", told)

    def test_another_window_or_a_namesake(self):
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            path = Path(tmp, "project", "notes.txt")
            path.parent.mkdir(); path.touch()
            other = Path(tmp, path.name); other.touch()
            for name, old in (("Clock", False), (str(other), False), ("notes.txt", True), ("notes.txt", False)):
                with self.subTest(name=name, old=old):
                    result, started, raised = open_file(path, name + " - Reader", old)
                    self.assertEqual(started, [str(path)])
                    self.assertEqual((result.status, raised), ("unsure", []))

    def test_copy_batch_at_requested_destination(self):
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            root = Path(tmp)
            source = [root / "one.txt", root / "two.txt"]
            for path in source:
                path.write_text(path.stem)
            part = system.System.__new__(system.System)
            part.found = list(map(str, source))
            part.kept = {"done": []}
            part.host = Fake(terppilot=Fake(past=undo.Past()), said="copy these two files to Documents")
            part.files = system.Files.__new__(system.Files)
            for trick in ("another folder", "only one", "same size", "removed", "ok"):
                with self.subTest(trick=trick):
                    folder = root / trick / "Documents"
                    folder.mkdir(parents=True)
                    part.files.places = {"documents": [folder]}
                    def transfer(a, b, move, did, new, *, reserved):
                        self.assertFalse(move)
                        if trick == "only one" and a == str(source[1]):
                            return
                        if trick == "another folder":
                            b = str(folder.parent / Path(b).name)
                        def put(x, y, stop):
                            Path(y).write_bytes(Path(x).read_bytes() if trick != "same size" else b"BAD")
                        new[b] = {b: undo.copied_file(a, b, put, lambda: False)}
                        if trick == "removed" and a == str(source[1]):
                            (folder / source[0].name).unlink()
                    part.carry = transfer
                    result = end(part, part.do_file(dict(n=[1, 2], how="copy", to="documents"), None))
                    self.assertEqual(result.status, "done" if trick == "ok" else "unsure")
                    if trick == "ok":
                        self.assertEqual([p.read_text() for p in sorted(folder.iterdir())], ["one", "two"])

    def test_wrong_reader_or_wrong_executable(self):
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            path = Path(tmp, "project", "notes.txt")
            path.parent.mkdir(); path.touch()
            other = Path(tmp, "writer.exe"); other.touch()
            part = system.System.__new__(system.System)
            seen = []
            part.host = Fake(approve=lambda *a: True)
            part.front = seen.append
            part.windows = lambda: [(3, 1, "reader.exe", f"{path} - Reader")]
            with patch.object(system.tidy, "openers", lambda p: [("Writer", lambda: None)]), \
                    patch.object(system, "starts", lambda p: False), patch.object(system, "until", lambda test, *args: test()):
                with self.subTest("wrong app"):
                    self.assertEqual(end(part, part.open(str(path), "Writer")).status, "unsure")
                path = path.with_name("writer.exe"); path.touch()
                part.windows = lambda: [(4, 2, "writer.exe", "Writer")]
                with self.subTest("same exe elsewhere"), patch.object(os, "startfile", lambda path: None, create=True), \
                        patch.object(system, "starts", lambda p: True), patch.object(system.pointing, "stamp", lambda p: 1), \
                        patch.object(system, "program_path", lambda pid: str(other)):
                    self.assertEqual(end(part, part.open(str(path))).status, "unsure")
            self.assertEqual(seen, [])

    def test_presence_is_not_a_custom_status(self):
        class Away(Lines):
            @property
            def body(self):
                rows = super().body
                next(x for x in rows if x["id"] == "user")["label"] += ", away"
                return rows
        w = Away(TALKS(), "design")
        part = teamchat.Teamchat(Fake(terppilot=Fake(check=lambda: None, past=undo.Past())))
        part.small = lambda *a: None
        part.menu = lambda *a: True
        with patch.object(teamchat, "time", Clock()):
            self.assertEqual(end(part, part.status(dict(set="away"), "slack", w)).status, "unsure")

    def test_bookmark_and_shortcut(self):
        w = Fake(app="slack.exe", text="Inbox")
        w.read = lambda: w
        w.describe = lambda: w.text
        me = Fake(check=lambda: None, act=lambda *a: setattr(w, "text", "Inbox 2"))
        part = appbook.Appbook(Fake(terppilot=me, log=lambda *a, **kw: None, desktop=Fake(go=lambda *a: Fake(url="https://github.com/issues"))))
        with patch.object(undo, "went", lambda *a: None), patch.object(undo, "spot", lambda w: None), patch.object(appbook, "time", Clock()):
            search = appbook.Sure(go="https://github.com/issues?q=blue", told="Searched GitHub for blue")
            with self.subTest("ignored query"):
                self.assertEqual(end(part, part.serve(search, None)).status, "unsure")
            with self.subTest("unrelated badge"):
                shortcut = appbook.Sure(keys="ctrl+shift+t", told="Opened threads")
                self.assertEqual(end(part, part.serve(shortcut, w)).status, "unsure")
            with self.subTest("same words in a notification"):
                me.act = lambda *a: setattr(w, "text", "Robin mentioned threads")
                self.assertEqual(end(part, part.serve(shortcut, w)).status, "unsure")
            with self.subTest("new threads view"):
                def switch(*a):
                    w.text = "Threads"
                    w.body = [dict(role="Heading", label="Threads")]
                me.act = switch
                self.assertEqual(end(part, part.serve(shortcut, w)).status, "done")

    def test_redraw_or_different_destination(self):
        for path in ("items", "item/20", "item/2?colour=red", "login?next=/item/2"):
            with self.subTest(path=path):
                result, told = link("https://example.org/item/2?colour=blue", "https://example.org/" + path)
                self.assertEqual(result.status, "unsure", told)
                self.assertNotIn("Opened", told)

    def test_closed_status_dialog(self):
        for clear in (True, False):
            for works in (True, False):
                with self.subTest(clear=clear, works=works):
                    self.assertEqual(status(clear, works).status, "done" if works else "unsure")

    def test_menu_press_is_not_the_new_state(self):
        for act in ("mute", "unread"):
            for changed in ("other", ""):
                with self.subTest(act=act, changed=changed):
                    self.assertEqual(chat(act, "design", changed).status, "unsure")

    def test_one_hundred_ordinary_requests(self):
        count = 0
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            for n in range(20):
                name = f"Room {n} East"
                self.assertEqual(field("Street", name), name)
                result, text, told = amend("Meet here", f"Replace here with {name}")
                self.assertEqual((result.status, text), ("done", "Meet " + name))
                self.assertIn("Replaced", told)
                path = Path(tmp, f"Scene {n}.txt"); path.touch()
                result, started, raised = open_file(path, f"{path} - Reader")
                self.assertEqual((result.status, started, raised), ("done", [str(path)], [3]))
                url = f"https://example.org/item/{n}?colour=blue"
                result, told = link(url, url)
                self.assertEqual((result.status, told), ("done", "Opened Details."))
                channel = f"room-{n}"
                result = chat("mute" if n % 2 else "unread", channel, channel)
                self.assertEqual(result.status, "done", result)
                self.assertIn(channel, result)
                count += 5
        print(f"{count} ordinary requests with the right state and no doubt")


if __name__ == "__main__":
    unittest.main()
