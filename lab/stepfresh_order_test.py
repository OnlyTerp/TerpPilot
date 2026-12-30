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

if __name__ == "__main__":
    unittest.main(verbosity=2)
