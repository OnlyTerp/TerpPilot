"""Combined physical-input/freshness order through the real planner and act path. No native windows or hooks."""
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import ledger_test as rig
import pilot
import stepfresh
from fresh import Fresh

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

    def test_final_sure_stale_click_preserves_page_changed_reason(self):
        w, events, first = Form(), [], [True]
        click = w.click
        def soft_click(row):
            w.rows = {**w.rows, 2: dict(w.rows[2], label="Delete")}
            target = w.sure()
            click(target)
        w.click = soft_click
        p = self.start(w, lambda text, p: [dict(do="click", id=2), dict(do="look")] if first and first.pop() else [dict(do="answer", say="Left it alone.")])
        self.watch(p)
        original_emit = p.emit
        def record(kind, **values):
            events.append((kind, values))
            return original_emit(kind, **values)
        self.enterContext(patch.object(p, "emit", record))
        self.say(p, "Submit this form", w)
        steps = [v for kind, v in events if kind == "step"]
        repairs = [v for kind, v in events if kind == "repair"]
        faults = [v["error"] for kind, v in events if kind == "fault"]
        self.assertEqual(len(self.asked), 1)
        self.assertEqual((w.sent, w.did), ([], []))
        self.assertEqual(len(steps), 1)
        self.assertFalse(steps[0]["ok"])
        self.assertEqual(len(repairs), 1)
        self.assertEqual(repairs[0]["code"], "page_changed")
        self.assertEqual(len(faults), 1)
        self.assertIsInstance(faults[0].__cause__, stepfresh.Stale)
        self.assertIn("Reason: page_changed.", p.brain.prompts[-1])
        self.assertIsNone(w.sure)
        self.assertEqual(p.past.jobs(), [])

    def test_plain_stop_with_stale_wording_stays_could_not(self):
        same_text = "the target changed since it was read, so nothing was pressed; look again"
        for call_sure in (False, True):
            with self.subTest(call_sure=call_sure):
                w, events, first = Form(), [], [True]
                def failing_click(row):
                    if call_sure:
                        self.assertIsNotNone(w.sure())
                    raise pilot.Stop(same_text)
                w.click = failing_click
                p = self.start(w, lambda text, p: [dict(do="click", id=2), dict(do="look")] if first and first.pop() else [dict(do="answer", say="Left it alone.")])
                self.watch(p)
                original_emit = p.emit
                def record(kind, **values):
                    events.append((kind, values))
                    return original_emit(kind, **values)
                self.enterContext(patch.object(p, "emit", record))
                self.say(p, "Submit this form", w)
                steps = [v for kind, v in events if kind == "step"]
                repairs = [v for kind, v in events if kind == "repair"]
                faults = [v["error"] for kind, v in events if kind == "fault"]
                self.assertEqual((w.sent, w.did), ([], []))
                self.assertEqual(len(steps), 1)
                self.assertFalse(steps[0]["ok"])
                self.assertEqual(len(repairs), 1)
                self.assertEqual(repairs[0]["code"], "could_not")
                self.assertEqual(len(faults), 1)
                self.assertIsNone(faults[0].__cause__)
                self.assertIn("Reason: could_not.", p.brain.prompts[-1])
                self.assertNotIn("Reason: page_changed.", p.brain.prompts[-1])

    def test_stale_sure_cause_does_not_leak_to_next_action(self):
        same_text = "the target changed since it was read, so nothing was pressed; look again"
        w, events, turns = Form(), [], [0]
        w.rows = {**w.rows, 4: dict(id=4, role="Button", label="Help", value="", at=(0, 140, 120, 170), web=True, focused=False, enabled=True)}
        def click(row):
            if turns[0] == 1:
                w.rows = {**w.rows, 2: dict(w.rows[2], label="Delete")}
                w.sure()
            raise pilot.Stop(same_text)
        w.click = click
        def plan(text, p):
            turns[0] += 1
            if turns[0] == 1:
                return [dict(do="click", id=2), dict(do="look")]
            if turns[0] == 2:
                return [dict(do="click", id=4), dict(do="look")]
            return [dict(do="answer", say="Left it alone.")]
        p = self.start(w, plan)
        self.watch(p)
        original_emit = p.emit
        def record(kind, **values):
            events.append((kind, values))
            return original_emit(kind, **values)
        self.enterContext(patch.object(p, "emit", record))
        self.say(p, "Submit this form", w)
        repairs = [v["code"] for kind, v in events if kind == "repair"]
        self.assertEqual(repairs, ["page_changed", "could_not"])
        self.assertEqual((w.sent, w.did), ([], []))
        self.assertIn("Reason: page_changed.", p.brain.prompts[1])
        self.assertIn("Reason: could_not.", p.brain.prompts[-1])

    def test_stable_approved_click_with_sure_runs_once(self):
        w, events, sure_calls = Form(), [], []
        click = w.click
        def soft_click(row):
            target = w.sure()
            sure_calls.append(target["label"])
            click(target)
        w.click = soft_click
        def plan(text, p):
            return [dict(do="done", say="Sent.", expect=[dict(shows="Sent 1")])] if w.sent else [dict(do="click", id=2), dict(do="look")]
        p = self.start(w, plan)
        self.watch(p)
        original_emit = p.emit
        def record(kind, **values):
            events.append((kind, values))
            return original_emit(kind, **values)
        self.enterContext(patch.object(p, "emit", record))
        result = self.say(p, "Submit this form", w)
        steps = [v for kind, v in events if kind == "step"]
        repairs = [v for kind, v in events if kind == "repair"]
        self.assertEqual(result["status"], "done")
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(sure_calls, ["Submit"])
        self.assertEqual(len(w.sent), 1)
        self.assertEqual(len(steps), 1)
        self.assertTrue(steps[0]["ok"])
        self.assertEqual(repairs, [])
        self.assertIsNone(w.sure)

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
