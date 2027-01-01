"""Combined physical-input/freshness order through the real planner and act path. No native windows or hooks."""
from pathlib import Path
import sys
import time
from types import SimpleNamespace as Fake
import unittest
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import ledger_test as rig
import page
import pilot
import stepfresh
from fresh import Fresh

REAL_LIVE = stepfresh.Step.live

class Form(rig.Form, Fresh):
    canvas = None
    def __init__(self):
        super().__init__(fields={"Name": ""})
        self.trace = []
        self.seen_from = time.perf_counter()
    def read(self):
        self.trace.append("read")
        self.seen_from = time.perf_counter()
        return self
    def recent(self, *args): return self.read()

class Chat(Form):
    """A chat as a browser shows it: that the cursor is in the box it was filled into stands only in the next reading. What Enter does, the box with the cursor decides."""
    def __init__(self):
        super().__init__()
        self.rows = {1: dict(self.rows[1], label="Message"), 2: dict(self.rows[2], label="Send"), 3: dict(self.rows[3], label="Search", role="Edit", at=(0, 300, 200, 330))}
        self.cursor_in, self.name, self.filled, self.got = None, "Message", "Message", []
    def set(self, row, text):
        super().set(row, text)
        self.name = self.filled
        self.cursor_in = row["id"]
        self.keeps.of(self.at["window_id"]).stirred = time.perf_counter()
    def read(self):
        self.rows = {i: dict(r, focused=i == self.cursor_in, label=self.name if i == 1 else r["label"]) for i, r in self.rows.items()}
        return super().read()
    def key(self, keys):
        row = self.rows.get(self.cursor_in) or {}
        self.got.append((keys, row.get("label")))
        if row.get("label", "").startswith("Message") and row["value"]:
            self.sent.append(row["value"])
            self.rows = {**self.rows, 1: dict(self.rows[1], value="")}
    chord = key


class WebButtons(Form):
    """Same-label web controls with fake UIA elements so the real Step.live check and Page.signature run."""
    signature = page.Page.signature

    def __init__(self, label="Delete", *, count=2, role="Button"):
        super().__init__()
        self.label, self.count, self.role = label, count, role
        self.read_focus, self.live_focus, self.provider_error = 1, 1, None
        self.got, self.waits, self.reads = [], 0, 0
        self.on_read = self.on_wait = None
        self._build()

    def _el(self, i, at, focused):
        rect = Fake(left=at[0], top=at[1], right=at[2], bottom=at[3])
        props = {page.FOCUS: focused, page.PASSWORD: False, page.TOGGLE: None, page.PICKED: False, page.VALUE: "", page.CANFOCUS: True}
        def update(wanted):
            if self.provider_error is not None:
                raise self.provider_error
            return self._el(i, at, self.live_focus == i)
        return Fake(CachedName=self.label, CachedControlType=self.role, CachedIsEnabled=True,
                    CachedBoundingRectangle=rect, CurrentHasKeyboardFocus=focused,
                    GetCachedPropertyValue=props.get, GetRuntimeId=lambda: (42, i),
                    BuildUpdatedCache=update)

    def _build(self):
        self.rows = {}
        for i in range(1, self.count + 1):
            at = (0, 40 * i, 200, 40 * i + 30)
            focused = self.read_focus == i
            self.rows[i] = dict(id=i, role=self.role, label=self.label, value="", selected=None, enabled=True,
                                focused=focused, hint="", is_password=False, web=True, at=at,
                                el=self._el(i, at, focused))

    def read(self):
        self.reads += 1
        if self.on_read:
            self.on_read(self)
        self._build()
        return super().read()

    def key(self, keys, stay=None):
        if self.on_wait:
            self.on_wait(self)
        if stay is not None:
            self.waits += 1
            stay()
        self.got.append((keys, self.live_focus))

    chord = key


class WebChat(Chat):
    """Web chat box with fake UIA elements for set-then-Enter under the real Step.live check."""
    signature = page.Page.signature

    def __init__(self):
        super().__init__()
        self.live_focus, self.waits, self.on_wait = None, 0, None
        self._build()

    def _el(self, i, label, role, value, at, focused):
        rect = Fake(left=at[0], top=at[1], right=at[2], bottom=at[3])
        props = {page.FOCUS: focused, page.PASSWORD: False, page.TOGGLE: None, page.PICKED: False, page.VALUE: value, page.CANFOCUS: True}
        return Fake(CachedName=label, CachedControlType=role, CachedIsEnabled=True,
                    CachedBoundingRectangle=rect, CurrentHasKeyboardFocus=focused,
                    GetCachedPropertyValue=props.get, GetRuntimeId=lambda: (42, i),
                    BuildUpdatedCache=lambda wanted: self._el(i, label, role, value, at, self.live_focus == i))

    def _build(self):
        self.rows = {
            i: dict(r, web=True, focused=i == self.cursor_in, label=self.name if i == 1 else r["label"],
                    el=self._el(i, self.name if i == 1 else r["label"], r["role"], r.get("value", ""), r["at"], i == self.cursor_in))
            for i, r in self.rows.items()
        }

    def set(self, row, text):
        super().set(row, text)
        self.live_focus = row["id"]

    def read(self):
        self._build()
        return Form.read(self)

    def key(self, keys, stay=None):
        if self.on_wait:
            self.on_wait(self)
        if stay is not None:
            self.waits += 1
            stay()
        super().key(keys)

    chord = key


class Order(rig.Lab):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(stepfresh.native, "button_scope", lambda hwnd: (7, 1)))
        self.enterContext(patch.object(stepfresh.native, "titles", lambda: []))
        self.enterContext(patch.object(stepfresh.Step, "live", lambda *a: None))            # these two ask a real page
        self.enterContext(patch.object(stepfresh.Step, "group", staticmethod(lambda *a: [])))
        self.enterContext(patch.object(pilot.activity, "QUIET", .001))
    def watch(self, p):
        watch = pilot.activity.Watch()
        watch.ready = True
        self.enterContext(patch.object(p, "activity", watch, create=True))
        return watch

    def real_live(self):
        self.enterContext(patch.object(stepfresh.Step, "live", REAL_LIVE))
        self.enterContext(patch.object(page, "client", lambda: Fake(wanted=None)))
    def test_input_pause_precedes_freshness_and_unchanged_target_runs_once(self):
        w, first = Form(), [True]
        def plan(text, p):
            if first:
                first.pop(); w.trace.clear(); watch.record(w.at["window_id"])
            return [dict(do="done", say="Sent.", expect=[dict(shows="Sent 1")])] if w.sent else [dict(do="click", id=2), dict(do="look")]
        p = self.start(w, plan)
        watch = self.watch(p)
        original = p.emit
        def emit(kind, **values):
            if kind == "note" and "wait while you" in values.get("text", ""):
                w.trace.append("pause")
            return original(kind, **values)
        self.enterContext(patch.object(p, "emit", emit))
        result = self.say(p, "Submit this form", w)
        self.assertEqual(w.trace[0], "pause")
        self.assertEqual(len(w.sent), 1)
        self.assertEqual(result["status"], "done")
    def test_control_unchanged_but_user_input_during_final_read_cancels_press(self):
        w = Form()
        def plan(text, p):
            return [dict(do="answer", say="Left it alone.")] if "user_input" in text else [dict(do="click", id=2), dict(do="look")]
        p = self.start(w, plan)
        watcher = self.watch(p)
        verify = stepfresh.Step.verify
        def crossed(gate, *args):
            value = verify(gate, *args)
            watcher.record(w.at["window_id"])
            return value
        self.enterContext(patch.object(stepfresh.Step, "verify", crossed))
        self.say(p, "Submit this form", w)
        self.assertEqual(w.sent, [])
        self.assertIn("user_input", p.brain.prompts[-1])

    def test_no_point_from_a_picture_older_than_his_input(self):
        w = Form()
        p = self.start(w, lambda *_: [])
        watcher = self.watch(p)
        old = stepfresh.Step(w, dict(do="point", at=[40, 30]), watcher)
        watcher.record(w.at["window_id"])
        w.read()   # an approval read cannot make the old picture current
        with self.assertRaises(stepfresh.Stale):
            old.verify()
        stepfresh.Step(w, dict(do="point", at=[40, 30]), watcher).verify()

    def test_step_reason_is_independent_of_wording(self):
        for error, code in ((pilot.His("admin"), "administrator"), (pilot.No("No"), "not_confirmed"),
                            (pilot.UserInput("same"), "user_input"), (pilot.AppChanged("same"), "page_changed"),
                            (pilot.Stop("same"), "could_not")):
            self.assertEqual(pilot.step_code(error), code)

    def test_target_change_at_highlight_never_dispatches(self):
        w = Form()
        first = [True]
        p = self.start(w, lambda text, p: [dict(do="click", id=2), dict(do="look")] if first and first.pop() else [dict(do="answer", say="Left it alone.")])
        self.watch(p)
        original = p.touch
        def change(*args, **kwargs):
            original(*args, **kwargs)
            if not kwargs.get("hold"):       # after approval, at the final target highlight
                w.rows[2]["label"] = "Delete"
        self.enterContext(patch.object(p, "touch", change))
        self.say(p, "Submit this form", w)
        self.assertEqual(w.rows[2]["label"], "Delete")
        self.assertEqual(w.sent, [])
        self.assertIn("page_changed", p.brain.prompts[-1])

    def test_recipient_changes_after_approval_on_an_ungrouped_page(self):
        w = Form()
        w.rows[3].update(label="To: Alex", at=(210, 80, 340, 110))
        first = [True]
        p = self.start(w, lambda text, p: [dict(do="click", id=2), dict(do="look")] if first and first.pop() else [dict(do="answer", say="Left it alone.")])
        self.watch(p)
        def change(*args, **kwargs):
            if not kwargs.get("hold"):
                w.rows = {**w.rows, 3: dict(w.rows[3], label="To: Sam")}
        self.enterContext(patch.object(p, "touch", change))
        self.say(p, "Submit this form", w)
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(w.sent, [])
        self.assertEqual(w.rows[3]["label"], "To: Sam")
    def test_replan_does_not_offer_the_suffix_of_the_selected_name(self):
        for old, expected in (("North Team", 0), ("(unread) Team", 1)):
            with self.subTest(old=old):
                w = Form()
                w.rows[3].update(role="ListItem", label=old, selected=True)
                w.signature = lambda step: w.rows[3]["label"]
                attempts = []
                def plan(text, p):
                    if w.sent or len(attempts) == 3:
                        return [dict(do="answer", say="Finished.")]
                    attempts.append(1)
                    return [dict(do="click", id=2), dict(do="look")]
                def approve(what):
                    w.rows = {**w.rows, 3: dict(w.rows[3], label="Team")}
                    return True
                p = self.start(w, plan, yes=approve)
                self.watch(p)
                self.say(p, "Submit this form", w)
                self.assertEqual(len(w.sent), expected, self.asked)
                self.assertEqual(len(self.asked), 1 + expected)

    def test_ungrouped_send_beside_changing_status(self):
        for old, new in (("12:09:59", "12:10:00"), ("25 likes", "26 likes"), ("typing...", ""),
                         ("Saving draft...", "Draft saved"), ("Autosaving...", "Autosaved"), ("Like (25)", "Like (26)")):
            with self.subTest(old=old):
                w = Form()
                w.rows[2]["label"] = "Send"
                w.rows[3].update(label=old, at=(210, 80, 340, 110))
                def plan(text, p):
                    return [dict(do="done", say="Sent.", expect=[dict(shows="Sent 1")])] if w.sent else [dict(do="click", id=2), dict(do="look")]
                p = self.start(w, plan)
                self.watch(p)
                def change(*args, **kwargs):
                    if not kwargs.get("hold"):
                        w.rows = {**w.rows, 3: dict(w.rows[3], label=new if w.rows[3]["label"] == old else old)}
                with patch.object(p, "touch", change):
                    result = self.say(p, "Send this form", w)
                self.assertEqual((len(w.sent), len(self.asked)), (1, 1), (result["status"], result["say"], result["calls"]))

    def test_final_user_edit_is_kept_with_both_gates_enabled(self):
        w = Form()
        p = self.start(w, lambda text, p: [dict(do="set", id=1, value="robot text"), dict(do="look")])
        watch = self.watch(p)
        original = p.touch
        def change(*args, **kwargs):
            original(*args, **kwargs)
            w.rows[1]["value"] = "my own text"
            watch.record(w.at["window_id"])
        self.enterContext(patch.object(p, "touch", change))
        self.say(p, "Fill Name with robot text", w)
        self.assertEqual(w.rows[1]["value"], "my own text")
        self.assertEqual(w.sets, [])
        self.assertEqual(p.past.jobs("text"), [], "Undo would take back the user's own edit")

    def test_cancelled_highlight_leaves_no_press_in_undo(self):
        w = Form()
        p = self.start(w, lambda text, p: [dict(do="click", id=2), dict(do="look")])
        self.watch(p)
        def stop(*args, **kwargs):
            if not kwargs.get("hold"):
                p.halted = True
        self.enterContext(patch.object(p, "touch", stop))
        self.assertEqual(self.say(p, "Submit this form", w)["status"], "stopped")
        self.assertEqual(w.sent, [])
        self.assertEqual(p.past.jobs(), [])

    def test_the_list_is_drawn_anew_while_he_is_asked(self):
        """The page says the same line in other places. One yes, one press, on his line. A list has its dots, and only the words around the button tell of those."""
        for after, pressed in ((["Zoe", "Maya", "Theo", "Ana"], ["Theo"]), (["Maya", "Zoe", "Ana"], []), (["Maya", "Theodora", "Ana"], [])):
            with self.subTest(after=after):
                w, rounds, names = Form(), [], ["Maya", "Theo", "Ana"]
                def draw():             # the page writes other words into the lines it has, and the parts of the page keep their numbers
                    w.rows = {k: v for n, x in enumerate(names) for k, v in ((10 + n, dict(id=10 + n, role="Text", label=x, value="", at=(0, 40 * n, 100, 40 * n + 20), web=True, focused=False)),
                                                                             (20 + n, dict(id=20 + n, role="Button", label="Delete", value="", at=(110, 40 * n, 200, 40 * n + 20), web=True, focused=False, enabled=True)))}
                line = lambda id: w.rows[id - 10]["label"]
                w.around = lambda id: (line(id), "")
                w.whose, w.click = lambda id, alone=True: line(id), lambda row: w.sent.append(line(row["id"]))
                self.enterContext(patch.object(stepfresh.Step, "group", staticmethod(lambda window, row: [(row["id"] + 100, "\u2022"), (row["id"] - 10, line(row["id"]))])))
                draw()
                def plan(text, p):
                    rounds.append(text)
                    return [dict(do="click", id=21), dict(do="answer", say="Deleted.")] if len(rounds) == 1 else [dict(do="answer", say="I left it.")]
                def yes(what):
                    names[:] = after
                    draw()
                    return True
                p = self.start(w, plan, yes=yes)
                self.watch(p)
                result = self.say(p, "Delete Theo", w)
                self.assertEqual((w.sent, len(self.asked)), (pressed, 1), (result["say"], rounds[-1][:300]))

    def test_text_and_enter_in_one_reply_are_sent(self):
        """He said "send it", and yes to the card. The text stood in the box and was never sent, because the cursor had come there with it."""
        for keys in ("enter", "ctrl+enter"):
            for name in ("Message", "Message, draft"):
                with self.subTest(keys=keys, name=name):
                    w, rounds = Chat(), []
                    def plan(text, p):
                        rounds.append(text)
                        if len(rounds) == 1:
                            w.filled = name         # some boxes are called that once there is something in them
                            return [dict(do="set", id=1, value="Hello Ada"), dict(do="key", keys=keys), dict(do="answer", say="Sent.")]
                        return [dict(do="answer", say="I could not send it.")]
                    p = self.start(w, plan)
                    self.watch(p)
                    result = self.say(p, "Write Hello Ada and send it", w)
                    self.assertEqual((w.sent, len(rounds)), (["Hello Ada"], 1), (result["say"], w.got, rounds[-1][:200]))

    def test_enter_does_not_go_where_the_page_put_the_cursor(self):
        w, rounds = Chat(), []
        p = self.start(w, lambda text, p: [dict(do="set", id=1, value="Hello Ada"), dict(do="key", keys="enter"), dict(do="answer", say="Sent.")] if rounds.append(text) or len(rounds) == 1 else [dict(do="answer", say="I left it.")])
        self.watch(p)
        original = w.set
        def moves(row, text):
            original(row, text)
            w.cursor_in = 3
        w.set = moves
        self.say(p, "Write Hello Ada and send it", w)
        self.assertEqual((w.sent, w.got, w.sets), ([], [], [("Message", "Hello Ada")]))

    def test_same_label_web_key_swap_during_approval_never_dispatches(self):
        self.real_live()
        for keys in ("enter", "space"):
            with self.subTest(keys=keys):
                w, rounds = WebButtons("Delete"), []
                def plan(text, p):
                    rounds.append(text)
                    return [dict(do="key", keys=keys), dict(do="answer", say="Done.")] if len(rounds) == 1 else [dict(do="answer", say="Left it alone.")]
                def approve(what):
                    w.read_focus = w.live_focus = 2
                    return True
                p = self.start(w, plan, yes=approve)
                self.watch(p)
                self.say(p, f"Press {keys} on the focused Delete button", w)
                self.assertEqual(w.got, [])
                self.assertEqual(len(self.asked), 1)
                self.assertIn("page_changed", p.brain.prompts[-1])

    def test_same_label_web_key_swap_on_final_reread_never_dispatches(self):
        self.real_live()
        for keys in ("enter", "space"):
            with self.subTest(keys=keys):
                w, rounds = WebButtons("Delete"), []
                def plan(text, p):
                    rounds.append(text)
                    return [dict(do="key", keys=keys), dict(do="answer", say="Done.")] if len(rounds) == 1 else [dict(do="answer", say="Left it alone.")]
                p = self.start(w, plan)
                self.watch(p)
                verify = stepfresh.Step.verify
                def swap_on_verify(gate, *args):
                    def swap(win):
                        win.read_focus = win.live_focus = 2
                    w.on_read = swap
                    return verify(gate, *args)
                with patch.object(stepfresh.Step, "verify", swap_on_verify):
                    self.say(p, f"Press {keys} on the focused Delete button", w)
                self.assertEqual(w.got, [])
                self.assertEqual(len(self.asked), 1)
                self.assertIn("page_changed", p.brain.prompts[-1])

    def test_space_rejects_focus_loss_after_snapshot_without_approval(self):
        self.real_live()
        for swap_snapshot in (False, True):
            with self.subTest(swap_snapshot=swap_snapshot):
                w, rounds = WebButtons("Open"), []
                def plan(text, p):
                    rounds.append(text)
                    if len(rounds) == 1:
                        # Snapshot stays on 1 (live moved) or both snapshot and live moved to 2.
                        w.live_focus = 2
                        if swap_snapshot:
                            w.read_focus = 2
                        return [dict(do="key", keys="space"), dict(do="answer", say="Opened.")]
                    return [dict(do="answer", say="Left it alone.")]
                p = self.start(w, plan)
                self.watch(p)
                self.say(p, "Press space on the focused Open button", w)
                self.assertEqual(w.got, [])
                self.assertIn("page_changed", p.brain.prompts[-1])

    def test_web_key_focus_lost_or_provider_error_during_wait_never_dispatches(self):
        self.real_live()
        provider_err = page.comtypes.COMError(-2147220991, "UIA_E_ELEMENTNOTAVAILABLE", (None, None, None, 0, None))
        for keys in ("enter", "space", "ctrl+enter"):
            for cause in ("lost", "swapped", "provider_error"):
                with self.subTest(keys=keys, cause=cause):
                    w, rounds = WebButtons("Delete"), []
                    def on_wait(win, cause=cause):
                        if cause == "lost":
                            win.live_focus = None
                        elif cause == "swapped":
                            win.live_focus = 2
                        else:
                            win.provider_error = provider_err
                    w.on_wait = on_wait
                    def plan(text, p):
                        rounds.append(text)
                        return [dict(do="key", keys=keys), dict(do="answer", say="Done.")] if len(rounds) == 1 else [dict(do="answer", say="Left it alone.")]
                    p = self.start(w, plan)
                    self.watch(p)
                    self.say(p, f"Press {keys} on the focused Delete button", w)
                    self.assertEqual(w.got, [])
                    self.assertEqual(w.waits, 1)
                    self.assertEqual(len(self.asked), 1)

    def test_bound_key_dispatch_error_is_never_retried_without_stay(self):
        for error in (TypeError, ValueError):
            with self.subTest(error=error):
                calls = []
                def press(keys, stay=None):
                    if stay is not None:
                        stay()
                    calls.append(keys)
                    raise error("dispatch failed")
                with self.assertRaises(error):
                    pilot.TerpPilot.press_key(press, "enter", lambda: calls.append("checked"))
                self.assertEqual(calls, ["checked", "enter"])

    def test_web_key_stable_approved_target_delivers_once(self):
        self.real_live()
        for keys in ("enter", "space", "ctrl+enter"):
            with self.subTest(keys=keys):
                w, rounds = WebButtons("Delete"), []
                def plan(text, p):
                    rounds.append(text)
                    return [dict(do="key", keys=keys), dict(do="answer", say="Done.")] if len(rounds) == 1 else [dict(do="answer", say="Stopped.")]
                p = self.start(w, plan)
                self.watch(p)
                result = self.say(p, f"Press {keys} on the focused Delete button", w)
                self.assertEqual((result["status"], len(rounds)), ("answer", 1))
                self.assertEqual(len(self.asked), 1)
                self.assertEqual(w.got, [(keys, 1)])
                self.assertEqual(w.waits, 1)

    def test_web_key_preserves_window_shortcuts_tab_landing_and_web_set_then_enter(self):
        self.real_live()
        for keys in ("escape", "alt+space"):
            with self.subTest(shortcut=keys):
                w, rounds = WebButtons("Open"), []
                p = self.start(w, lambda text, p: [dict(do="key", keys=keys), dict(do="answer", say="Done.")] if rounds.append(text) or len(rounds) == 1 else [dict(do="answer", say="Stopped.")])
                self.watch(p)
                result = self.say(p, f"Press {keys}", w)
                self.assertEqual((result["status"], len(rounds)), ("answer", 1))
                self.assertEqual(w.got, [(keys, 1)])
                self.assertEqual(w.waits, 0)

        w, rounds = WebChat(), []
        p = self.start(w, lambda text, p: [dict(do="set", id=1, value="Hello Ada"), dict(do="key", keys="enter"), dict(do="answer", say="Sent.")] if rounds.append(text) or len(rounds) == 1 else [dict(do="answer", say="Stopped.")])
        self.watch(p)
        result = self.say(p, "Write Hello Ada and send it", w)
        self.assertEqual((result["status"], len(rounds), w.sent, w.waits), ("answer", 1, ["Hello Ada"], 1))

        w2, rounds2 = WebChat(), []
        w2.on_wait = lambda win: setattr(win, "live_focus", None)
        p2 = self.start(w2, lambda text, p: [dict(do="set", id=1, value="Hello Ada"), dict(do="key", keys="enter"), dict(do="answer", say="Sent.")] if rounds2.append(text) or len(rounds2) == 1 else [dict(do="answer", say="Left it.")])
        self.watch(p2)
        self.say(p2, "Write Hello Ada and send it", w2)
        self.assertEqual((w2.sent, w2.got, w2.waits), ([], [], 1))

        # Tab landing onto the next editable web field stays unaffected.
        w3 = WebChat()
        w3.cursor_in, w3.live_focus = None, 1
        w3._build()
        w3.rows[1]["el"].CurrentHasKeyboardFocus = True
        w3.keeps.of(w3.at["window_id"]).stirred = w3.seen_from + 1
        tab = stepfresh.Step(w3, dict(do="key", keys="tab"))
        self.assertIsNone(tab.key_id)
        tab.landing()
        typed = stepfresh.Step(w3, dict(do="type", text="Hello"))
        typed.after_tab(tab)
        w3.rows = {i: dict(r, focused=i == 1) for i, r in w3.rows.items()}
        self.assertIsNone(typed.verify())


if __name__ == "__main__":
    unittest.main(verbosity=2)
