"""Does a step still go to what it was chosen for? The real rules of src/stepfresh.py on made-up readings: no window, no input.

    python lab/stepfresh_test.py

The same against real programs and a real Chrome is in lab/freshlive, for a disposable Windows PC.
"""
from here import LAB, ROOT
import sys
import time
import unittest
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import native, pilot, stepfresh


class Normal:
    """A normal window with invoices: on every line the same two buttons, and the words beside them as the older programs have them, with a place but no number."""
    blind, canvas, term, most = False, None, None, 250
    around, above = pilot.Window.around, pilot.Window.above

    def __init__(self, names, title="Invoices", clock="12:00:00", chosen=(), off=()):
        self.at, self.url, self.next, self.reads = dict(window_id=1, pid=2), "", None, 0
        self.show(names, title, clock, chosen, off)

    def show(self, names, title, clock, chosen, off):
        self.title, self.rows, self.stood, tree, self.seen_from = title, {}, [], ['- Window "Invoices"'], time.perf_counter()
        for n, name in enumerate(names):
            y = 40 * n
            for k, label in enumerate(("Open", "Delete")):
                i = len(self.rows)
                self.rows[i] = dict(role="Button", label=label, enabled=(n, label) not in off, element_index=i, element_token=f"{self.reads}:{i}", frame=dict(x=200 + 100 * k, y=y, w=90, h=30))
                tree.append(f'  - [{i}] Button "{label}"')
            self.stood.append(dict(role="Text", label=name, at=(20, y + 5, 150, y + 25)))
            tree.append(f'  - Text "{name}"')
        for name in chosen:
            i = len(self.rows)
            self.rows[i] = dict(role="ListItem", label=name, selected=True, enabled=True, element_index=i, frame=dict(x=500, y=20 * i, w=90, h=20))
        self.stood.append(dict(role="Text", label=clock, at=(400, 5, 480, 25)))
        self.tree = "\n".join(tree)

    @property
    def keeps(self):
        return type("Keeps", (), dict(of=staticmethod(lambda hwnd: type("Known", (), dict(stirred=0))())))

    def read(self):
        self.reads += 1
        if self.next:
            self.show(*self.next)
        self.seen_from = time.perf_counter()
        return self
    look = read


WAS = ["Alpha", "Beta", "Gamma"]
BETA = dict(Open=2, Delete=3)


class Rules(unittest.TestCase):
    def setUp(self):
        self.scope = (1, 1)
        self.enterContext(patch.object(native, "button_scope", lambda hwnd: self.scope))
        self.enterContext(patch.object(native, "title", lambda hwnd: self.window.title))
        self.enterContext(patch.object(stepfresh.Step, "stands", lambda step, row: False))          # Windows does not say, so it is read again

    def after(self, names=WAS, label="Delete", full=True, title="Invoices", clock="12:00:00", chosen=(), off=(), had=()):
        self.window = Normal(WAS, chosen=had)
        gate = stepfresh.Step(self.window, dict(do="click", id=BETA[label]), full=full)
        self.window.next = names, title, clock, chosen, off
        return gate.verify()

    def refused(self, *a, **k):
        with self.assertRaises(stepfresh.Stale):
            self.after(*a, **k)

    def test_nothing_changed(self):
        self.assertEqual(self.after(), 3)
        self.assertEqual(self.after(label="Open", full=False), 2)

    def test_the_line_of_somebody_else(self):
        for full, label in ((True, "Delete"), (False, "Open")):
            for names in (["Alpha", "Zeta", "Gamma"], ["Gamma", "Alpha", "Zeta"], ["Alpha", "Gamma"], []):
                with self.subTest(full=full, names=names):
                    self.refused(names, label, full)

    def test_it_is_followed_to_where_it_stands_now(self):
        self.assertEqual(self.after(["New", "Alpha", "Beta", "Gamma"]), 5)
        self.assertEqual(self.after(["Gamma", "Beta", "Alpha"], "Open", False), 2)
        self.assertEqual(self.after(["Beta", "Alpha", "Gamma"], "Open", False), 0)

    def test_two_lines_say_the_same(self):
        self.refused(["Beta", "Alpha", "Beta"])

    def test_a_clock_and_a_counter_go_on(self):
        self.assertEqual(self.after(clock="12:00:07"), 3)
        self.assertEqual([stepfresh.lines(x) for x in ("10:22:18.4", ":27", "0:31")], [[], [], []])
        self.assertEqual(stepfresh.lines("5 items"), stepfresh.lines("6 items"))
        self.assertNotEqual(stepfresh.lines("Delete these 5 items?"), stepfresh.lines("Delete these 6 items?"))

    def test_only_what_cannot_be_taken_back_minds_the_selection_and_the_title(self):
        self.refused(chosen=["b.txt"], had=["a.txt"])
        self.refused(title="Receipts")
        self.assertEqual(self.after(label="Open", full=False, title="Receipts"), 2)

    def test_a_mail_that_was_opened_is_the_same_row(self):
        """It lost its "(unread)", and Reply was not pressed, again and again."""
        same = stepfresh.same_chosen
        self.assertTrue(same(["(unread) Nora: Lunch"], ["Nora: Lunch"], {"Nora: Lunch", "Ben: Boat"}))
        self.assertTrue(same(["\u25cf Nora: Lunch"], ["Nora: Lunch"], {"Nora: Lunch"}))
        for was, now, there in ((["(unread) Nora: Lunch"], ["Nora: Lunch"], {"Nora: Lunch", "(unread) Nora: Lunch"}), (["(unread) Nora: Lunch"], ["Ben: Boat"], {"Ben: Boat"}), (["Pay Nora"], ["Nora"], {"Nora"}),
                                (["Nora: Lunch"], ["(unread) Nora: Lunch"], {"(unread) Nora: Lunch"}), (["(unread) Nora"], [], set()), (["(unread) Nora"], [""], {""}), (["(1) (2) Nora"], ["Nora"], {"Nora"})):
            self.assertFalse(same(was, now, there), (was, now))

    def test_off_by_now(self):
        self.refused(off=[(1, "Delete")])

    def test_a_question_came_up(self):
        self.window = Normal(WAS)
        gate = stepfresh.Step(self.window, dict(do="click", id=2))
        self.scope = (1, 2)
        with self.assertRaises(stepfresh.Stale):
            gate.verify()

    def test_a_minimized_window(self):
        self.scope = None
        self.assertEqual(self.after(), 3)
        self.refused(["Alpha", "Zeta", "Gamma"])

    def test_an_ordinary_step_that_stands_is_not_read_again(self):
        self.window = Normal(WAS)
        with patch.object(stepfresh.Step, "stands", lambda step, row: True):
            self.assertEqual(stepfresh.Step(self.window, dict(do="click", id=2)).verify(), 2)
            self.assertEqual(self.window.reads, 0)
            self.assertEqual(stepfresh.Step(self.window, dict(do="click", id=3), full=True).verify(), 3)
        self.assertEqual(self.window.reads, 1)

    def test_a_second_question_is_not_about_another_line(self):
        self.window = Normal(WAS)
        first = stepfresh.Step(self.window, dict(do="click", id=3), full=True)
        self.window.next = ["Alpha", "Zeta", "Gamma"], "Invoices", "12:00:00", (), ()
        again = stepfresh.Step(self.window.read(), dict(do="click", id=3), full=True)
        self.assertFalse(again.follows(first))
        self.assertTrue(first.follows(first))

    def test_his_own_words_in_a_box(self):
        step = stepfresh.Step.__new__(stepfresh.Step)
        step.row, step.mine, step.full, step.step = dict(role="Edit", label="Name", value="Ann"), False, False, dict(do="set")
        self.assertTrue(step.agrees(dict(step.row)))
        self.assertFalse(step.agrees(dict(step.row, value="Bob")))
        step.mine = True                        # what was typed for him a moment ago is no change
        self.assertTrue(step.agrees(dict(step.row, value="Bob")))

    def test_words(self):
        self.assertTrue(stepfresh.same_words("Like (12)", "Like (13)", False))
        self.assertTrue(stepfresh.same_words("XRX Xerox 2.1100 +0.3400", "XRX Xerox 2.1000 +0.3300", False))
        self.assertFalse(stepfresh.same_words("XRX Xerox 2.1100 +0.3400", "XRX Xerox 2.1000 +0.3300", True))
        for was, now in (("Python 3.12", "Python 3.13"), ("Save draft", "Publish"), ("Invoice 1001", "Invoice 1002")):
            self.assertFalse(stepfresh.same_words(was, now, False))


class Site(unittest.TestCase):
    """The same on a page, where every part has a number that stays."""
    def page(self, names, extra=()):
        body = []
        for n, (id, name) in enumerate(names):
            body += [dict(id=id, role="Text", label=name, at=(20, 40 * n, 150, 40 * n + 20)), dict(id=id + 1, role="Button", label="Delete", at=(200, 40 * n, 290, 40 * n + 30))]
        return [*body, *(dict(id=900 + n, role="Text", label=x, at=(400, 0, 500, 20)) for n, x in enumerate(extra))]

    def meant(self, was, now, id=21, extra=((), ()), url="x", begun=None, inner=0):
        """was: the page as it was read. begun: as it was when the step began, now: right before the press. Each line is one part of the page.
        inner: the words in a line of a list have another number than the line, and only the line is in a reading."""
        step = stepfresh.Step.__new__(stepfresh.Step)
        step.page, step.mine, step.full = True, False, True
        step.then, step.window = type("W", (), dict(url="x", body=self.page(was, extra[0])))(), type("W", (), dict(url=url, body=self.page(now, extra[1])))()
        words = lambda rows: next(([(i + inner, name)] for i, name in rows if i + 1 == id), [])
        step.words, step.row = words(begun or was), next(r for r in step.then.body if r["id"] == id)
        with patch.object(stepfresh.Step, "group", staticmethod(lambda window, row: words(now))):
            return step.meant(next(r for r in step.window.body if r["id"] == id), id)

    ROWS = [(10, "Alpha"), (20, "Beta"), (30, "Gamma")]

    def test_live_page_state_changes_without_an_input_notice(self):
        from types import SimpleNamespace as Fake
        import page
        self.enterContext(patch.object(native, "button_scope", return_value=(1, 1)))
        self.enterContext(patch.object(page, "client", return_value=Fake(wanted=None)))
        for role, action, prop, old, new in (
                ("Edit", "set", page.VALUE, "Draft", "Revised draft"),
                ("Hyperlink", "click", page.VALUE, "https://example.org/a", "https://example.org/b"),
                ("RadioButton", "click", page.PICKED, False, True)):
            with self.subTest(role=role):
                def row(state):
                    el = Fake(CachedName="Choice", CachedControlType=role, CachedIsEnabled=True,
                              GetCachedPropertyValue={prop: state}.get)
                    return dict(id=1, role=role, label="Choice", enabled=True, el=el,
                                **({"selected": state} if prop == page.PICKED else {"value": state}))
                first, last = row(old), row(new)
                for r in (first, last):
                    r["el"].BuildUpdatedCache = lambda wanted: last["el"]
                window = Fake(tap=True, blind=False, canvas=None, at={"window_id": 1}, rows={1: first}, body=[first],
                              title="Form", url="x", keeps=Fake(of=lambda hwnd: Fake(stirred=0)))
                def read():
                    window.rows, window.body = {1: last}, [last]
                window.read = read
                gate = stepfresh.Step(window, dict(do=action, id=1))
                with self.assertRaises(stepfresh.Stale):
                    gate.verify()

    def test_tab_then_type_on_a_page(self):
        from types import SimpleNamespace as Fake
        import page
        self.enterContext(patch.object(native, "button_scope", return_value=(1, 1)))
        self.enterContext(patch.object(page, "client", return_value=Fake(wanted=None)))

        def follow(start=False, role="ComboBox", password=False, landed=True, step=None, change=None):
            def field(id, name, here):
                el = Fake(CachedName=name, CachedControlType=role, CachedIsEnabled=True, CurrentHasKeyboardFocus=here,
                          GetCachedPropertyValue={page.CANFOCUS: True, page.FOCUS: here, page.PASSWORD: password}.get)
                el.BuildUpdatedCache = lambda wanted: el
                return dict(id=id, role=role, label=name, enabled=True, focused=False, el=el, is_password=password, at=(0, 0, 50, 10))
            rows = {1: field(1, "Category", landed and not start or change == "stayed"), 2: field(2, "Order", landed and start)}
            rows[1]["focused"] = start
            if change == "date":
                rows[1] = field(1, "Date", False)
                rows[2] = dict(field(2, "Day", True), role="Spinner", part="d", at=(0, 0, 20, 10))
                rows[3] = dict(field(3, "Month", False), role="Spinner", part="m", at=(22, 0, 40, 10))
            window = Fake(tap=True, blind=False, canvas=None, at={"window_id": 1}, rows=rows, body=list(rows.values()),
                          title="Browse", url="x", seen_from=1, keeps=Fake(of=lambda hwnd: Fake(stirred=2)))
            tab = stepfresh.Step(window, dict(do="key", keys="tab"))
            tab.landing()
            gate = stepfresh.Step(window, step or dict(do="type", text="Books"))
            gate.after_tab(tab)
            target = 2 if change == "date" or start and change != "stayed" else 1
            window.rows = {i: dict(r, focused=i == target) for i, r in rows.items()}
            window.read = lambda: window
            if change == "another":
                window.rows[1]["focused"], window.rows[2]["focused"] = False, True
                window.rows[2]["label"] = "Category"       # even another box of the very same name
            if change == "late":
                window.rows[target]["el"].GetCachedPropertyValue = {page.FOCUS: False}.get
            if change == "user":
                gate.activity = Fake(mark=lambda hwnd: (1, 3))
            if change == "page":
                window.url = "y"
            if change == "approval":
                gate.full = True
            return gate.verify()

        self.assertIsNone(follow())
        self.assertIsNone(follow(start=True))
        self.assertIsNone(follow(role="Edit"))
        self.assertIsNone(follow(role="Edit", change="date", step=dict(do="type", text="12")))
        for wrong in (dict(landed=False), dict(start=True, landed=False, change="stayed"), dict(password=True), dict(role="Button"), dict(step=dict(do="key", keys="enter")),
                      dict(step=dict(do="type", text="Books\n")), *(dict(change=x) for x in ("another", "late", "user", "page", "approval"))):
            with self.subTest(wrong=wrong), self.assertRaises(stepfresh.Stale):
                follow(**wrong)

    def test_enter_right_behind_the_text(self):
        """"Write the message, press Enter" comes in one reply, and he said yes to it. The cursor is in that box since the first of the two, and nowhere else."""
        from types import SimpleNamespace as Fake
        self.enterContext(patch.object(native, "button_scope", return_value=(1, 1)))
        self.enterContext(patch.object(stepfresh.Step, "live", lambda *a: True))
        row = lambda id, label, focused=False, role="Edit", value="": dict(id=id, role=role, label=label, value=value, enabled=True, focused=focused)
        def enter(at, filled=2, stirred=1, label="Message", full=True, card=None, asks=True):
            window = Fake(tap=True, blind=False, canvas=None, at={"window_id": 1}, rows={1: row(1, "Search"), 2: row(2, "Message"), 3: row(3, "Send", role="Button")}, body=[], title="Chat", url="x", seen_from=0,
                          keeps=Fake(of=lambda hwnd: Fake(stirred=stirred)))
            def read():
                window.rows = {1: row(1, "Search", at == 1), 2: row(2, label, at == 2, value="Hello"), 3: row(3, "Send", at == 3, role="Button")}
            window.read = read
            gate = stepfresh.Step(window, dict(do="key", keys="enter"), full=full, filled=filled)
            if asks:                                # the window is read for the card, and then he says yes
                shown, label = label, card or label
                read()
                gate.early(None)
                gate.begin(window, gate.step)
                label = shown
            return gate.verify()
        for full in (True, False):
            for asks in (True, False):
                self.assertIsNone(enter(2, full=full, asks=asks))
                self.assertIsNone(enter(2, full=full, asks=asks, label="Message, draft"))      # its own name for the same box, once it is filled
        for wrong in (dict(at=1), dict(at=3), dict(at=2, filled=None), dict(at=2, filled=1), dict(at=2, stirred=0), dict(at=2, card="Message", label="Reply to all"), dict(at=3, filled=3)):
            with self.subTest(wrong=wrong), self.assertRaises(stepfresh.Stale):
                enter(**wrong)

    def test_the_same_line(self):
        self.assertTrue(self.meant(self.ROWS, self.ROWS))
        self.assertTrue(self.meant(self.ROWS, [(5, "New"), *self.ROWS]))
        self.assertTrue(self.meant(self.ROWS, self.ROWS[::-1]))
        self.assertTrue(self.meant(self.ROWS, self.ROWS, extra=(["Gold 101.2"], ["Gold 99.7"])))        # a price beside the list moves on

    def test_other_words_on_the_line(self):
        self.assertFalse(self.meant(self.ROWS, [(10, "Alpha"), (20, "Zeta"), (30, "Gamma")]))
        self.assertFalse(self.meant(self.ROWS, [(10, "Beta"), (20, "Gamma"), (30, "Alpha")]))
        self.assertFalse(self.meant(self.ROWS, self.ROWS, url="y"))
        later = [(10, "Alpha"), (20, "Zeta"), (30, "Gamma")]
        self.assertFalse(self.meant(self.ROWS, later, begun=later))         # while the model was still thinking
        self.assertFalse(self.meant(self.ROWS, later, begun=later, inner=500))
        self.assertTrue(self.meant(self.ROWS, self.ROWS, inner=500, extra=(["Ann: hello"], ["Bob: hi"])))

    def test_the_only_one_of_its_name(self):
        """A new recipient beside the only Send is another message, whenever it came."""
        self.assertTrue(self.meant([(20, "To: Alex")], [(20, "To: Alex")]))
        self.assertFalse(self.meant([(20, "To: Alex")], [(20, "To: Sam")]))
        self.assertFalse(self.meant([(20, "To: Alex")], [(20, "To: Sam")], begun=[(20, "To: Sam")]))

    def test_bulk_one_no_phantom_press_when_tap_aborts(self):
        """If tap() stops before clicking (Halt or GONE), one() must not record a press or half-state."""
        from types import SimpleNamespace as Fake
        import bulk, pilot

        def make_bulk(web, check_fn, now_fn=None):
            L = Fake(began=1, waited=0, first=0, report="", check=check_fn, touch=lambda *a: None)
            host = Fake(terppilot=L, hands=Fake(call=lambda *a, **k: (_ for _ in ()).throw(AssertionError("clicked"))))
            b = bulk.Bulk(host)
            b.terppilot, b.web, b.where, b.own, b.tapped, b.yes = L, web, 1, None, set(), (set(), set())
            b.window = Fake(at={"window_id": 1}, rows={}, his=lambda r: False, point=lambda r: (10, 10),
                            tap=lambda *a: (_ for _ in ()).throw(AssertionError("tapped")))
            b.find = lambda item: item["row"]
            b.gate = lambda item, row: None
            b.show = lambda row: None
            b.bring = lambda row, box=None: {}
            b.fits = lambda item: True
            b.moved = lambda where: False
            b.whole = lambda: []
            if now_fn is not None:
                b.now = now_fn
            return b

        # Case 1: Halt during tap() after highlight (L.check raises on the second call)
        calls = [0]
        def halt_on_tap():
            calls[0] += 1
            if calls[0] >= 2:
                raise pilot.Halt()
        b = make_bulk(True, halt_on_tap)
        row = dict(id=7, role="Button", label="Like", at=(0, 0, 20, 20))
        item = dict(parts=("Post 1",), row=row, box=None)
        with self.assertRaises(pilot.Halt):
            b.one(item, [], [item])
        self.assertEqual(b.pressed, [])
        self.assertEqual(b.half, "")
        self.assertEqual(b.tapped, set())

        # Case 2: Native control disappears right inside tap() -> GONE
        b2 = make_bulk(False, lambda: None, now_fn=lambda r, rows=None: None)
        row2 = dict(id=8, role="Button", label="Archive")
        item2 = dict(parts=("Row 1",), row=row2, box=None)
        why = b2.one(item2, [], [item2])
        self.assertEqual(why, bulk.GONE)
        self.assertEqual(b2.pressed, [])
        self.assertEqual(b2.half, "")
        self.assertEqual(b2.tapped, set())


if __name__ == "__main__":
    unittest.main(verbosity=1)
