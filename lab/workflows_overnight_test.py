"""Tasks learned from doing them, and jobs that go on overnight: what may be kept, what is asked again, and what is never done twice.

    python lab/workflows_overnight_test.py [-v]

The real src/workflows.py and src/overnight.py, with the real approval words, files and seals. The windows, the hands and the clock are made up: nothing is opened, pressed or sent.
"""
from here import LAB, ROOT, SCRATCH
import json
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import overnight
import pilot
import privacy
import sent
import workflows
from overnight import OvernightJob, Tampered, TriggerSpec, export_handoff, resume_handoff
from workflows import Refused, Workflows

KEY = b"a key of this test, not a secret"
sent.BOOK.veiled[7] = False         # the made-up window is no private one of a browser. One that nobody can look at counts as private
SECRET = "sk-" + "a1B2c3D4e5F6g7H8i9J0"


class Window:
    """What the parts read of a window: its name, its address and its controls."""
    def __init__(self, *rows, title="Weekly report", url="https://reports.example/new?week=3", app="chrome.exe", text=""):
        self.title, self.url, self.app, self.text, self.at = title, url, app, text, dict(pid=1, window_id=7)
        self.rows = {i: dict(dict(id=i, role="Button", label="", value="", selected=None, enabled=True, is_password=False, hint=""), **r) for i, r in enumerate(rows, 1)}

    def row(self, label):
        return next(r for r in self.rows.values() if r["label"] == label)


class Report:
    """A page with a box, a list and a few buttons. It counts what is really pressed and written."""
    def __init__(self, button="Create report", more=(), **window):
        self.window = Window(dict(role="Edit", label="Name"), dict(role="Text", label="Region", value="Frankfurt"), dict(label=button), *more, **window)
        self.button, self.did, self.looks, self.works = button, [], 0, True

    def look(self):
        self.looks += 1
        return self.window

    def act(self, step, row, window):
        self.did.append((step["do"], row["label"]))
        if step["do"] == "set":
            row["value"] = step["value"]
        elif self.works:
            self.window.text = "Report ready"

    def again(self):
        """The same page, as it is before the next run."""
        self.window.text, self.window.row("Name")["value"] = "", ""


class Yes:
    """He, at the card. It remembers what he was asked."""
    def __init__(self, *answers, rest=True):
        self.answers, self.rest, self.asked = list(answers), rest, []

    def __call__(self, question):
        self.asked.append(question)
        return self.answers.pop(0) if self.answers else self.rest


class Lab(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="overnight", dir=SCRATCH))
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.flows = Workflows(self.home / "workflows.json")

    def task(self, page, press=None, verified=True, errors=(), shows="Report ready", goal="Make the weekly report", steps=None):
        """The task done once by the planner, noted as it goes."""
        run = self.flows.record(goal)
        for do, label, value in steps or (("set", "Name", "week three"), ("read", "Region", None), ("click", press or page.button, None)):
            step, row = dict(do=do, value=value, approved=True, answer="yes"), page.window.row(label)
            run.note(step, row, page.window)
            if do != "read":
                page.act(step, row, page.window)
        run.finish(page.window, shows, verified, errors)
        return run

    def learned(self, page=None, name="weekly", **how):
        page = page or Report()
        self.flows.save(name, self.task(page, **how))
        page.again()
        page.did.clear()
        page.looks = 0
        return page

    def replay(self, page, approve=None, name="weekly", settle=0.0, **more):
        return self.flows.replay(name, page.look, page.act, approve, settle=settle, **more)


class Learning(Lab):
    def refused(self, run, why):
        with self.assertRaisesRegex(Refused, why):
            self.flows.save("weekly", run)
        self.assertEqual(self.flows.flows, {})
        self.assertFalse(self.flows.path.exists() and "week three" in self.flows.path.read_text("utf-8"))

    def test_a_run_without_proof_is_not_kept(self):
        for verified in (False, None, 1, "yes"):
            with self.subTest(verified=verified):
                self.refused(self.task(Report(), verified=verified), "read back")

    def test_the_window_has_to_show_the_proof_whatever_the_caller_says(self):
        page = Report()
        page.works = False
        self.refused(self.task(page), "does not show")

    def test_a_line_about_a_failure_is_no_proof(self):
        page = Report()
        run = self.task(page, shows="")
        self.assertTrue(run.refusal())
        page.window.text = "Error: report ready could not be reached"
        self.assertFalse(workflows.shows(page.window, "Report ready"))
        page.window.text = "Report ready"
        self.assertTrue(workflows.shows(page.window, "Report ready"))

    def test_proof_that_stood_there_before_is_none(self):
        self.refused(self.task(Report(text="Report ready")), "before the first step")

    def test_a_run_with_an_open_error_or_no_end_is_not_kept(self):
        self.refused(self.task(Report(), errors=["The box did not take it"]), "went wrong")
        self.refused(self.flows.record("Make the weekly report"), "not finished")

    def test_a_secret_is_never_written_down(self):
        page = Report(more=[dict(role="Edit", label="Key")])
        self.refused(self.task(page, steps=[("set", "Key", SECRET), ("click", "Create report", None)]), "secret")
        self.refused(self.task(Report(), goal="Log in with " + SECRET), "secret")

    def test_a_password_is_not_in_the_file(self):
        page = Report(more=[dict(role="Edit", label="Password", is_password=True)])
        self.flows.save("log on", self.task(page, steps=[("set", "Password", "correct horse"), ("click", "Create report", None)]))
        self.assertNotIn("correct horse", self.flows.path.read_text("utf-8"))

    def test_twins_and_nameless_controls_cannot_be_learned(self):
        self.refused(self.task(Report(more=[dict(label="Create report")])), "several controls")
        self.refused(self.task(Report(button="")), "without a name")

    def test_a_private_app_is_not_learned_from(self):
        self.refused(self.task(Report(app="Bitwarden.exe")), "private")

    def test_no_approval_is_in_the_file(self):
        self.learned(Report(button="Pay $49"))
        text = self.flows.path.read_text("utf-8")
        self.assertNotIn("approved", text)
        self.assertNotIn("yes", text)
        self.assertNotIn("week=3", text)            # an address can hold a key

    def test_it_is_still_there_after_a_restart_and_goes_when_he_says_so(self):
        page = self.learned()
        self.flows = Workflows(self.flows.path)
        self.assertEqual(self.replay(page)["status"], "done")
        self.assertTrue(self.flows.forget("Weekly"))
        self.assertEqual(Workflows(self.flows.path).flows, {})
        self.assertFalse(self.flows.forget("weekly"))

    def test_a_damaged_file_is_put_aside(self):
        self.flows.path.write_text("{", "utf-8")
        self.assertEqual(Workflows(self.flows.path).flows, {})
        self.assertEqual((self.home / "workflows.unreadable.json").read_text("utf-8"), "{")


class Offering(Lab):
    def test_the_third_clean_run_is_offered_once(self):
        offers = [self.flows.saw(self.task(Report(), goal=f"Make the weekly report {'please ' * n}")) for n in range(5)]
        self.assertEqual([bool(x) for x in offers], [False, False, True, False, False])
        self.assertEqual(offers[2]["runs"], 3)

    def test_failed_runs_never_count(self):
        for _ in range(5):
            self.assertIsNone(self.flows.saw(self.task(Report(), verified=False)))
            self.assertIsNone(self.flows.saw(self.task(Report(), errors=["it broke off"])))
        self.assertIsNone(self.flows.saw(self.task(Report())))
        self.assertIsNone(self.flows.saw(self.task(Report())))
        self.assertIsNone(self.flows.saw(self.task(Report(), verified=False)))
        self.assertTrue(self.flows.saw(self.task(Report())))

    def test_other_tasks_do_not_add_up(self):
        for name in ("one", "two", "three", "four"):
            self.assertIsNone(self.flows.saw(self.task(Report(), steps=[("set", "Name", name), ("click", "Create report", None)])))

    def test_what_is_learned_already_is_not_offered(self):
        self.learned()
        self.assertEqual([self.flows.saw(self.task(Report())) for _ in range(4)], [None] * 4)


class Replaying(Lab):
    def test_one_pass_without_a_model(self):
        page = self.learned()
        barred = AssertionError("a replay has no business there")
        with patch.object(socket, "socket", side_effect=barred), patch("subprocess.Popen", side_effect=barred), patch.object(pilot.TerpPilot, "__init__", side_effect=barred):
            out = self.replay(page, approve=Yes(rest=False))
        self.assertEqual((out["status"], out["model_calls"], out["asked"]), ("done", 0, []))
        self.assertEqual(page.did, [("set", "Name"), ("click", "Create report")])
        self.assertEqual(out["read"], {"s2": "Frankfurt"})
        self.assertEqual([x["id"] for x in out["times"]], out["done"])
        self.assertTrue(all(x["ms"] > 0 for x in out["times"]))
        print("\n    ms for each step:", {x["id"]: x["ms"] for x in out["times"]}, end=" ")

    def test_the_time_of_a_step_is_without_his_answer(self):
        page = self.learned(Report(button="Send"))
        out = self.replay(page, approve=lambda q: time.sleep(.3) or True)
        self.assertEqual(out["status"], "done")
        self.assertLess(out["times"][-1]["ms"], 250)

    def drift(self, change, why, did=1):
        """After the first box is filled the window is not as it was: the button may not be pressed."""
        page = self.learned()
        act = page.act

        def then(step, row, window):
            act(step, row, window)
            change(page)
        with patch.object(page, "act", then):
            out = self.replay(page, approve=Yes())
        self.assertEqual(out["status"], "fallback", out)
        self.assertRegex(out["why"], why)
        self.assertEqual(len(page.did), did)
        self.assertNotIn(("click", "Create report"), page.did)
        self.assertEqual((out["request"]["kind"], out["request"]["unsure"], out["request"]["goal"]), ("replan", "", "Make the weekly report"))
        self.assertIn("click Create report", out["request"]["left"])
        self.assertNotIn("click Create report", out["request"]["done"])
        return out

    def test_anything_that_drifted_stops_it_before_the_press(self):
        button = lambda **x: lambda page: page.window.row("Create report").update(x)
        out = self.drift(button(label="Create and share report"), "another name")
        self.assertIn("Button Create and share report", out["request"]["found"])
        self.drift(button(role="Hyperlink"), "another name")
        self.drift(button(enabled=False), "greyed out")
        self.drift(button(enabled=None), "greyed out")
        self.drift(lambda page: setattr(page.window, "url", "https://reports.example/new?week=4"), "another window or page")
        self.drift(lambda page: setattr(page.window, "url", "https://reports.example.evil.example/new?week=3"), "another window or page")
        self.drift(lambda page: setattr(page.window, "app", "other.exe"), "another window or page")
        self.drift(lambda page: page.window.rows.update({9: dict(page.window.row("Create report"), id=9)}), "more than once")

    def test_a_window_that_is_gone_stops_it(self):
        page = self.learned()
        page.window = None
        out = self.replay(page)
        self.assertEqual((out["status"], page.did, out["why"]), ("fallback", [], "the window is gone"))

    def test_a_program_is_told_by_its_title(self):
        page = self.learned(Report(url="", title="*Report 12 - Editor", app="editor.exe"))
        page.window.title = "Report 13 - Editor"
        self.assertEqual((self.replay(page)["status"], page.did), ("fallback", []))
        page.window.title = "Report 12 - Editor"            # only the star is gone
        self.assertEqual(self.replay(page)["status"], "done")

    def test_a_private_window_is_left_alone(self):
        page = self.learned()
        with patch.object(privacy.names, "hides", return_value="reports"):
            out = self.replay(page)
        self.assertEqual((out["status"], page.did), ("fallback", []))

    def test_his_own_text_is_not_written_over(self):
        page = self.learned()
        page.window.row("Name")["value"] = "my own words"
        self.assertEqual((self.replay(page)["status"], page.did), ("fallback", []))
        self.assertEqual(page.window.row("Name")["value"], "my own words")

    def test_a_tick_is_not_taken_back(self):
        page = self.learned(Report(more=[dict(role="CheckBox", label="Charts", selected=False)]), steps=[("click", "Charts", None)])
        page.window.row("Charts")["selected"] = True
        self.assertEqual((self.replay(page)["status"], page.did), ("fallback", []))

    def test_a_button_is_not_pressed_twice_because_the_page_is_slow(self):
        page = Report(button="Next")
        run = self.flows.record("Go through the guide")
        for n in (1, 2):
            page.window.text = f"Page {n}"
            run.note(dict(do="click"), page.window.row("Next"), page.window)
        page.window.text = "The end"
        run.finish(page.window, "The end", True)
        self.flows.save("guide", run)
        page.window.text, page.works = "Page 1", False
        out = self.replay(page, name="guide")
        self.assertEqual((out["status"], page.did), ("fallback", [("click", "Next")]))
        self.assertRegex(out["why"], "changed nothing")

    def test_a_press_that_brings_nothing_is_not_called_done(self):
        page = self.learned()
        page.works = False
        out = self.replay(page)
        self.assertEqual(out["status"], "fallback")
        self.assertRegex(out["why"], "does not show")

    def test_a_box_that_does_not_take_the_text_stops_it(self):
        page = self.learned()
        with patch.object(page, "act", lambda step, row, window: page.did.append((step["do"], row["label"]))):
            out = self.replay(page)
        self.assertEqual((out["status"], page.did, out["request"]["unsure"]), ("fallback", [("set", "Name")], "s1"))

    def test_done_already_is_not_done_again(self):
        page = self.learned()
        page.window.text = "Report ready"
        self.assertEqual((self.replay(page)["status"], page.did), ("fallback", []))

    def test_a_control_that_comes_late_is_waited_for(self):
        page = self.learned()
        page.window.row("Create report")["enabled"] = False
        look = page.look

        def later():
            if page.looks > 4:
                page.window.row("Create report")["enabled"] = True
            return look()
        with patch.object(page, "look", later):
            self.assertEqual(self.replay(page, settle=5.0)["status"], "done")

    def test_stop_ends_it_before_the_next_press(self):
        page = self.learned()
        out = self.replay(page, stopped=lambda: bool(page.did))
        self.assertEqual((out["status"], page.did), ("stopped", [("set", "Name")]))
        self.assertNotIn("request", out)


class Asking(Lab):
    HELD = ("Pay $49", "Delete", "Send", "Submit", "Install", "Open terminal", "Place order", "Unsubscribe", "Post comment", "Allow", "Sign out", "Löschen", "OK", "Follow")

    def test_these_are_asked_about_at_every_replay(self):
        for label in self.HELD:
            with self.subTest(label=label):
                page = self.learned(Report(button=label))
                for _ in range(2):
                    he = Yes()
                    out = self.replay(page, approve=he)
                    self.assertEqual((out["status"], len(he.asked), he.asked[0]["label"]), ("done", 1, label))
                    page.again()

    def test_without_a_yes_nothing_is_pressed(self):
        for label in self.HELD:
            for he in (Yes(rest=False), Yes(rest=None), Yes(rest="yes"), Yes(rest=1), None):
                with self.subTest(label=label, he=getattr(he, "rest", None)):
                    page = self.learned(Report(button=label))
                    out = self.replay(page, approve=he)
                    self.assertEqual((out["status"], page.did), ("declined", [("set", "Name")]))
                    self.assertNotIn("request", out)            # nobody goes on by another way after a no

    def test_ordinary_buttons_are_not_asked_about(self):
        for label in ("Create report", "Next", "Refresh", "Open report", "Export", "Load more"):
            with self.subTest(label=label):
                self.assertEqual(self.replay(self.learned(Report(button=label)))["status"], "done")

    def test_a_yes_written_into_the_file_counts_for_nothing(self):
        page = self.learned(Report(button="Pay $49"))
        data = json.loads(self.flows.path.read_text("utf-8"))
        for step in data["flows"]["weekly"]["steps"]:
            step.update(approved=True, answer="yes", kind="", his=False)
        self.flows.path.write_text(json.dumps(data), "utf-8")
        self.flows = Workflows(self.flows.path)
        out = self.replay(page, approve=Yes(rest=False))
        self.assertEqual((out["status"], page.did), ("declined", [("set", "Name")]))

    def test_the_live_control_decides(self):
        page = self.learned(Report(button="Go to page"))
        page.window.row("Go to page")["hint"] = "btn-place-order-buy"
        self.assertEqual((self.replay(page)["status"], page.did), ("declined", [("set", "Name")]))

    def test_a_window_that_changes_under_the_question_is_not_pressed(self):
        page = self.learned(Report(button="Pay now", more=[dict(role="Text", label="Total", value="$49")]))

        def he(question):
            page.window.row("Total")["value"] = "$490"
            return True
        out = self.replay(page, approve=he)
        self.assertEqual((out["status"], page.did), ("fallback", [("set", "Name")]))
        self.assertRegex(out["why"], "changed while")

    def test_writing_to_somebody_and_terminals_are_asked_about(self):
        for label, app in (("Message Tom", "chrome.exe"), ("Name", "WindowsTerminal.exe")):
            with self.subTest(label=label):
                page = self.learned(Report(more=[dict(role="Edit", label="Message Tom")], app=app), steps=[("set", label, "hello"), ("click", "Create report", None)])
                page.window.row(label)["value"] = ""
                self.assertEqual((self.replay(page)["status"], page.did), ("declined", []))

    def test_a_password_is_his_to_type(self):
        steps = [("set", "Password", "correct horse"), ("click", "Create report", None)]
        page = self.learned(Report(more=[dict(role="Edit", label="Password", is_password=True)]), steps=steps)
        self.assertEqual((self.replay(page)["status"], page.did), ("declined", []))
        he = Yes()
        self.assertEqual(self.replay(page, approve=he)["status"], "done")
        self.assertEqual(page.did, [("click", "Create report")])            # nothing was typed for him
        self.assertEqual((he.asked[0]["kind"], he.asked[0]["his"]), ("password", True))

    def test_a_box_that_became_a_password_box_gets_nothing(self):
        page = self.learned()
        page.window.row("Name")["is_password"] = True
        self.assertEqual((self.replay(page)["status"], page.did), ("declined", []))


class Night(Lab):
    """A job on a clock of its own: a night is over in a moment."""
    STEPS = [dict(id="read", do="work", say="Look through the figures"), dict(id="send", do="click", label="Send", say="Send the summary to Ada"), dict(id="tidy", do="click", label="Refresh")]

    def setUp(self):
        super().setUp()
        self.now, self.naps, self.models, self.performed, self.shown = time.time(), [], 0, [], Window(text="Working")
        self.on_nap = lambda: None

    def clock(self):
        return self.now

    def nap(self, seconds):
        self.naps.append(seconds)
        self.now += seconds
        self.on_nap()

    def look(self):
        return self.shown

    def perform(self, step, spend):
        """The one place in here where a model is asked."""
        self.models += 1
        spend(100, .01)
        self.performed.append(step["id"])
        self.shown.text += f"\n{step['id']} is through"
        if len(set(self.performed)) == 3:
            self.shown.text += "\nSummary sent"
        return f"{step['id']} is through"

    def job(self, checks=("Summary sent",), start=True, **more):
        how = dict(dict(steps=self.STEPS, max_minutes=60, max_usd=1.0, key=KEY, clock=self.clock, wait=self.nap), **more)
        job = OvernightJob("Send Ada the summary", checks, **how)
        if start:
            job.start(Yes(), self.look)
        return job

    def run_(self, job, he=None, perform=None):
        return job.run(perform or self.perform, he or Yes(), self.look)

    def taken(self, pack, **more):
        return resume_handoff(pack, more.pop("key", KEY), self.home / "claims", **dict(dict(clock=self.clock, wait=self.nap), **more))


class Starting(Night):
    def test_no_start_without_a_check_he_can_see(self):
        for checks in ((), None, ""):
            with self.subTest(checks=checks), self.assertRaises(Refused):
                self.job(checks)
        with self.assertRaisesRegex(Refused, "something he can see"):
            self.job([TriggerSpec("predicate", lambda: True)])
        job = self.job((), start=False)
        with self.assertRaisesRegex(Refused, "never started"):
            self.run_(job)
        self.assertEqual(self.performed, [])

    def test_he_sees_the_checks_and_the_limits_and_has_to_say_yes(self):
        for answer in (False, None, "yes"):
            job, he = self.job(start=False), Yes(rest=answer)
            with self.assertRaisesRegex(Refused, "did not say yes"):
                job.start(he, self.look)
            with self.assertRaises(Refused):
                self.run_(job)
        self.assertIn("Summary sent", he.asked[0]["acceptance_checks"][0])
        self.assertEqual(he.asked[0]["limits"], dict(minutes=60, usd=1.0))
        self.assertEqual([bool(s["asks"]) for s in he.asked[0]["steps"]], [False, True, False])

    def test_a_check_that_holds_already_proves_nothing(self):
        self.shown.text = "Summary sent"
        with self.assertRaisesRegex(Refused, "already"):
            self.job()

    def test_every_job_has_an_end(self):
        for limits in (dict(max_usd=None), dict(max_usd=0), dict(max_usd=float("nan")), dict(max_usd=float("inf")), dict(max_usd=True), dict(max_minutes=0), dict(max_minutes=721), dict(max_tokens=-5)):
            with self.subTest(limits=limits), self.assertRaises(Refused):
                self.job(**limits)

    def test_a_trigger_that_can_never_be_told_is_refused(self):
        for kind, value in (("file_exists", "report.pdf"), ("window_shows", " . "), ("time_at", "tonight"), ("predicate", 3), ("model", "is it done?")):
            with self.subTest(kind=kind), self.assertRaises(Refused):
                TriggerSpec(kind, value)


class Sleeping(Night):
    def wakes(self, trigger, naps):
        out = self.run_(self.job(trigger=trigger))
        self.assertEqual(out["status"], "done")
        self.assertEqual(len(self.naps), naps)
        self.assertTrue(out["slept"])

    def test_no_model_is_asked_while_it_waits(self):
        file = self.home / "export.csv"

        def after():
            self.assertEqual(self.models, 0)
            if len(self.naps) == 200:
                file.write_text("x", "utf-8")
        self.on_nap = after
        self.wakes(TriggerSpec("file_exists", file), 200)
        self.assertEqual(self.models, 3)            # one for each step, all of them after it woke

    def test_the_other_triggers(self):
        self.wakes(TriggerSpec("time_at", self.now + 1800), 1)
        self.assertAlmostEqual(self.naps[0], 1800, delta=.01)
        self.setUp()
        self.on_nap = lambda: len(self.naps) == 3 and setattr(self.shown, "text", "Export ready")
        self.wakes(TriggerSpec("window_shows", "export ready"), 3)
        self.setUp()
        self.wakes(TriggerSpec("predicate", lambda: len(self.naps) >= 2), 2)

    def test_a_ring_wakes_it_at_once(self):
        file = self.home / "export.csv"
        job = self.job(trigger=TriggerSpec("file_exists", file), clock=time.time, wait=None)
        out, began = [], time.perf_counter()
        thread = threading.Thread(target=lambda: out.append(self.run_(job)))
        with patch.object(overnight, "EVERY", 30):
            thread.start()
            time.sleep(.1)
            self.assertEqual((job.status, self.models), ("running", 0))
            with self.assertRaisesRegex(Refused, "already"):
                self.run_(job)
            file.write_text("x", "utf-8")
            job.poke()
            thread.join(10)
        self.assertEqual(out[0]["status"], "done")
        self.assertLess(time.perf_counter() - began, 10)

    def test_stop_wakes_it_too_and_nothing_is_done(self):
        job = self.job(trigger=TriggerSpec("time_at", time.time() + 3000), clock=time.time, wait=None)
        out = []
        thread = threading.Thread(target=lambda: out.append(self.run_(job)))
        thread.start()
        time.sleep(.1)
        job.stop()
        thread.join(10)
        self.assertEqual((out[0]["status"], out[0]["why"], self.performed), ("paused", "stopped", []))


class Limits(Night):
    def test_the_time_is_up_while_it_sleeps(self):
        out = self.run_(self.job(trigger=TriggerSpec("window_shows", "never comes")))
        self.assertEqual((out["status"], out["why"], out["left"], self.models), ("paused", "minutes", ["read", "send", "tidy"], 0))
        self.assertAlmostEqual(out["used"]["minutes"], 60, delta=.01)

    def test_the_time_is_up_between_two_steps(self):
        def slow(step, spend):
            self.now += 61 * 60
            return "it is through"
        he = Yes()
        out = self.run_(self.job(), he, slow)
        self.assertEqual((out["why"], out["done"], out["left"], he.asked), ("minutes", ["read"], ["send", "tidy"], []))

    def test_the_money_is_up_and_no_further_question_goes_out(self):
        questions = []

        def dear(step, spend):
            for n in range(100):
                questions.append(n)
                spend(1000, .30)
            return "it is through"
        out = self.run_(self.job(), perform=dear)
        self.assertEqual((out["status"], out["why"], len(questions), out["done"]), ("paused", "usd", 4, []))
        self.assertEqual(self.run_(self.job(max_usd=None, max_tokens=2500), perform=dear)["why"], "tokens")

    def test_a_pause_does_not_give_the_money_back(self):
        job = self.job(max_usd=.02)
        self.assertEqual(self.run_(job)["why"], "usd")
        self.assertEqual(self.run_(job)["why"], "usd")
        self.assertEqual(self.models, 2)
        other = self.taken(export_handoff(job, self.look))
        self.assertEqual((self.run_(other)["why"], self.models), ("usd", 2))

    def test_nonsense_cannot_lower_what_was_spent(self):
        job = self.job()
        for x in (-1, float("nan"), "3"):
            with self.subTest(x=x), self.assertRaises(ValueError):
                job.spend(usd=x)


class Waking(Night):
    def test_a_yes_does_not_outlive_a_pause(self):
        """He says yes, and the step does not get through. When it goes on, he is asked again."""
        job, he = self.job(), Yes()

        def breaks(step, spend):
            if step["id"] == "send":
                raise OSError("the line is down")
            return self.perform(step, spend)
        out = self.run_(job, he, breaks)
        self.assertEqual((out["status"], out["done"], [q["step"] for q in he.asked]), ("paused", ["read"], ["send"]))
        self.assertTrue(next(s for s in job.pending() if s["id"] == "send")["requires_fresh_approval"])
        no = Yes(rest=None)
        out = self.run_(job, no)
        self.assertEqual((out["why"], self.performed), ("unanswered", ["read"]))
        self.assertTrue(no.asked[0]["after_sleep"] and no.asked[0]["maybe_done"])
        self.assertEqual(self.run_(job)["status"], "done")
        self.assertEqual(self.performed, ["read", "send", "tidy"])

    def test_after_the_sleep_he_is_asked(self):
        he = Yes(rest=None)
        out = self.run_(self.job(trigger=TriggerSpec("time_at", self.now + 60)), he)
        self.assertEqual((out["why"], self.performed), ("unanswered", ["read"]))
        self.assertTrue(he.asked[0]["after_sleep"])

    def test_what_he_changed_meanwhile_is_noticed(self):
        for change in (False, True):
            self.setUp()
            job, he = self.job(), Yes(None)
            self.run_(job, he)
            if change:
                self.shown.rows[1] = dict(id=1, role="Edit", label="To", value="somebody else")
            out = self.run_(job, he)
            self.assertEqual((out["changed"], he.asked[-1]["changed"], he.asked[-1]["step"]), (change, change, "send"))

    def test_a_change_during_the_question_takes_the_yes_back(self):
        def he(question):
            self.shown.text += "\nother words"
            self.shown.rows[1] = dict(id=1, role="Edit", label="To", value="somebody else")
            return True
        out = self.run_(self.job(), he)
        self.assertEqual((out["why"], self.performed), ("changed", ["read"]))

    def test_after_a_restart_a_step_that_was_cut_off_is_asked_about(self):
        class Off(BaseException):
            pass
        path = self.home / "job.json"

        def cut(step, spend):
            self.performed.append(step["id"])
            raise Off()
        with self.assertRaises(Off):
            self.run_(self.job(path=path), perform=cut)
        he = Yes(None)
        job = OvernightJob.resume(path, KEY, clock=self.clock, wait=self.nap)
        self.assertEqual(self.run_(job, he)["why"], "unanswered")
        self.assertEqual((he.asked[0]["step"], he.asked[0]["maybe_done"], self.performed), ("read", True, ["read"]))         # an ordinary step otherwise

    def test_what_is_done_stays_done_after_a_restart(self):
        path = self.home / "job.json"
        self.run_(self.job(path=path), Yes(None))
        job = OvernightJob.resume(path, KEY, clock=self.clock, wait=self.nap)
        self.assertEqual(self.run_(job)["status"], "done")
        self.assertEqual(self.performed, ["read", "send", "tidy"])
        with self.assertRaisesRegex(Refused, "done"):
            OvernightJob.resume(path, KEY, clock=self.clock)

    def test_a_step_without_proof_is_not_done(self):
        for nothing in ("", None, True, "  "):
            out = self.run_(self.job(), perform=lambda step, spend: nothing)
            self.assertEqual((out["status"], out["why"], out["done"]), ("paused", "unproven", []))

    def test_done_only_if_the_checks_hold(self):
        file = self.home / "sent.txt"
        job = self.job(["Summary sent", TriggerSpec("file_exists", file)])
        out = self.run_(job)
        self.assertEqual((out["status"], out["why"], len(out["unmet"])), ("paused", "unproven", 1))
        file.write_text("x", "utf-8")
        self.assertEqual((self.run_(job)["status"], self.models), ("done", 3))

    def test_it_can_say_where_it_stands(self):
        job = self.job()
        self.run_(job, Yes(None))
        self.assertRegex(job.tell(), r"paused before step 2 of 3, Send the summary to Ada")


class Handing(Night):
    def half(self, he=None, **more):
        job = self.job(**more)
        self.run_(job, he or Yes(None))
        return job

    def test_only_what_is_left_is_done(self):
        pack = export_handoff(self.half(), self.look)
        body = json.loads(pack)["body"]
        self.assertEqual([x["step_id"] for x in body["completed_steps"]], ["read"])
        self.assertTrue(body["completed_steps"][0]["proof_hash"])
        self.assertEqual([(s["id"], s["requires_fresh_approval"]) for s in body["remaining_steps"]], [("send", True), ("tidy", False)])
        he, other = Yes(), self.taken(pack)
        out = self.run_(other, he)
        self.assertEqual((out["status"], self.performed, [q["step"] for q in he.asked]), ("done", ["read", "send", "tidy"], ["send"]))
        self.assertFalse(out["changed"])

    def test_the_other_agent_needs_a_new_yes(self):
        other = self.taken(export_handoff(self.half(), self.look))
        self.assertEqual((self.run_(other, Yes(rest=None))["why"], self.performed), ("unanswered", ["read"]))

    def test_the_other_agent_sees_that_the_window_changed(self):
        pack = export_handoff(self.half(), self.look)
        self.shown.title = "Something else"
        self.shown.url = "https://reports.example/other"
        self.assertTrue(self.run_(self.taken(pack), Yes(None))["changed"])

    def test_a_no_stays_a_no(self):
        steps = [*self.STEPS, dict(id="send-again", do="click", label="SEND", say="Send it once more")]           # the same press by another name
        other = self.taken(export_handoff(self.half(Yes(False), steps=steps), self.look))
        he = Yes()
        out = self.run_(other, he)
        self.assertEqual((self.performed, he.asked), (["read", "tidy"], []))
        self.assertEqual(out["declined"], ["send", "send-again"])
        self.assertEqual((out["status"], out["why"]), ("paused", "unproven"))           # without it the check does not hold, and nobody says otherwise

    def test_no_secret_is_in_the_pack(self):
        steps = [*self.STEPS, dict(id="key", do="set", label="Service", value=SECRET, say=f"Fill in {SECRET}"), dict(id="pin", do="set", label="PIN", value="4711")]
        job = OvernightJob(f"Set it up with {SECRET}", ["Summary sent", SECRET], steps, 60, KEY, max_usd=1, clock=self.clock, wait=self.nap, path=self.home / "job.json")
        job.start(Yes(), self.look)
        self.run_(job, Yes(None))
        pack = export_handoff(job, self.look)
        for text in (pack, job.path.read_text("utf-8")):
            self.assertNotIn(SECRET, text)
            self.assertNotIn("4711", text)
            self.assertIn(privacy.GONE, text)
        out = self.run_(self.taken(pack))
        self.assertEqual((out["why"], out["left"]), ("missing", ["key", "pin"]))            # and nobody types "(not kept)" into the box

    def test_a_changed_pack_is_refused(self):
        pack = export_handoff(self.half(Yes(False)), self.look)
        changes = dict(completed_steps=[], declined_actions=[], goal="Send everybody the summary", state_fingerprint="", limits=dict(minutes=600, usd=999), used=dict(minutes=0, tokens=0, usd=0),
                       remaining_steps=[dict(id="x", do="click", label="Delete", say="Refresh")])
        for name, value in changes.items():
            with self.subTest(changed=name), self.assertRaises(Tampered):
                data = json.loads(pack)
                self.assertNotEqual(data["body"][name], value)
                data["body"][name] = value
                self.taken(json.dumps(data))
        data = json.loads(pack)
        for text in ("", "[]", "{", "null", pack[:-9], json.dumps(dict(data, seal="")), json.dumps(dict(data, seal=None)), json.dumps(dict(body=data["body"]))):
            with self.subTest(text=text[:20]), self.assertRaises(Tampered):
                self.taken(text)
        with self.assertRaises(Tampered):
            self.taken(pack, key=b"the key of quite another PC")
        self.assertFalse((self.home / "claims").exists())
        self.assertEqual(self.run_(self.taken(pack))["done"], ["read", "tidy"])            # and as it was it can be taken

    def test_a_pack_is_taken_once_and_the_old_job_is_over(self):
        job = self.half(path=self.home / "job.json")
        pack = export_handoff(job, self.look)
        self.assertEqual(export_handoff(job, self.look), pack)
        with self.assertRaisesRegex(Refused, "handed on"):
            self.run_(job)
        with self.assertRaisesRegex(Refused, "handed on"):
            OvernightJob.resume(job.path, KEY, clock=self.clock)
        self.taken(pack)
        with self.assertRaisesRegex(Refused, "already"):
            self.taken(pack)

    def test_a_checkpoint_is_no_pack(self):
        job = self.half(path=self.home / "job.json")
        with self.assertRaisesRegex(Refused, "not a pack"):
            self.taken(job.path.read_text("utf-8"))

    def test_an_old_pack_is_left_alone(self):
        pack = export_handoff(self.half(), self.look)
        self.now += 13 * 3600
        with self.assertRaisesRegex(Refused, "too long ago"):
            self.taken(pack)

    def test_one_that_still_waits_goes_on_waiting(self):
        job = self.job(trigger=TriggerSpec("time_at", self.now + 1200))
        other = self.taken(export_handoff(job, self.look))
        self.assertEqual((self.run_(other)["status"], len(self.naps)), ("done", 1))
        with self.assertRaisesRegex(Refused, "only this program knows"):
            export_handoff(self.fresh_predicate(), self.look)

    def fresh_predicate(self):
        self.shown.text, self.performed = "Working", []
        return self.job(trigger=TriggerSpec("predicate", lambda: False))

    def test_a_step_that_was_cut_off_is_asked_about_there_too(self):
        def breaks(step, spend):
            self.performed.append(step["id"])
            raise OSError("the line is down")
        job = self.job()
        self.run_(job, perform=breaks)
        he = Yes(False)
        self.run_(self.taken(export_handoff(job, self.look)), he)
        self.assertEqual((he.asked[0]["maybe_done"], self.performed), (True, ["read"]))


if __name__ == "__main__":
    unittest.main()
