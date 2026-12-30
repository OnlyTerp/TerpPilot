"""An answer to our question about a job, and "actually, make it 380" right after it or while it runs, go on with that job.

The real planner loop, the real ledger and the real session with its work thread. The brain, the windows and the person are made up. No windows, sound or network.
"""
from here import LAB, ROOT
import json
import sys
import unittest

sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import app
import dont_test
import ledger_test
import onejob
from ledger_test import Form

BUILD = "The build of demo is dead again, can you get it running. Then set the Region to Frankfurt and the Size to small, run build.py once and show me the output."
FIELDS = dict(Region="Frankfurt", Size="small")


class Words(unittest.TestCase):
    def test_what_is_a_job_of_several_parts(self):
        for x in (BUILD, "Open the March list in the office folder, add up the last column, write the sum under it and save the file"):
            self.assertTrue(onejob.several(x), x)
        for x in ("open Spotify", "Find the notes about the roof", "turn on dark mode", "Open the March report and print it", "what is the weather in Rome tomorrow and is it going to rain there in the evening as well"):
            self.assertFalse(onejob.several(x), x)

    def test_what_belongs_to_it(self):
        asked = "Which folder is demo in?"
        for x in ("it's on my desktop", "the second one", "Desktop, demo", "keep the size as it is"):
            self.assertTrue(onejob.belongs(x, BUILD, asked, 20), x)
        for x in ("open Spotify", "what time is it", "play some jazz", "stop", "what's the weather?"):
            self.assertFalse(onejob.belongs(x, BUILD, asked, 20), x)
            self.assertFalse(onejob.belongs(x, BUILD, "", 20), x)
        for x in ("Actually, make the size large", "Wait, not Frankfurt, London", "Oh and also run the build twice", "Scratch the output, I don't need it"):
            self.assertTrue(onejob.belongs(x, BUILD, "", 20), x)
        self.assertFalse(onejob.belongs("it's on my desktop", BUILD, "", 20))               # nobody asked
        self.assertFalse(onejob.belongs("Actually, make the size large", BUILD, "", 3600))   # an hour ago
        self.assertFalse(onejob.belongs("Actually, open Spotify", BUILD, "", 20))


class Goes(ledger_test.Lab):
    def job(self, goal=BUILD, ends=None):
        w = Form(fields=FIELDS, button="Build")
        def plan(text, p):
            if not w.sets:
                return [dict(do="set", id=1, value="Frankfurt"), dict(do="look")]
            if len(p.brain.prompts) < 3:
                return [ends or dict(do="ask", say="Which folder is demo in?")]
            return [dict(do="fail", say="That is all I can do.")]
        p = self.start(w, plan)
        return p, w, self.say(p, goal, w)

    def test_the_answer_goes_on_with_the_job(self):
        p, w, r = self.job()
        self.assertEqual(r["status"], "ask")
        self.say(p, "it's on my desktop", w, ["user: " + BUILD, "assistant: Which folder is demo in?", "user: it's on my desktop"])
        told = p.brain.prompts[2]
        self.assertIn(json.dumps(BUILD + " it's on my desktop"), told.split("\n")[0])       # the whole job is the goal, not three words
        self.assertIn('You asked him \\"Which folder' if '\\"Which folder' in told else 'You asked him "Which folder', told)
        self.assertIn("Frankfurt", told[told.index("What this program knows"):] if "What this program knows" in told else "")     # and what was done is known
        self.assertNotIn("They are no part of this goal", told)

    def test_the_answer_may_lead_to_a_folder(self):
        """It was asked where the project is. He said it, and every step after that was refused with "Which local folder or file should I search?"."""
        p, w, _ = self.job()
        done = []
        p.host.owner = lambda do: self if do == "sys" else None
        p.serve = lambda step, window: (done.append(dict(step)), p.steps.append(dict(step)))
        p.brain.plan = lambda text: [dict(do="sys", act="file", n=1, how="open"), dict(do="look")] if not done else [dict(do="fail", say="Enough.")]
        r = self.say(p, "it's on my desktop", w, ["user: " + BUILD, "assistant: Which folder is demo in?"])
        self.assertEqual(([x["act"] for x in done], r["say"]), (["file"], "Enough."))

    def test_one_short_order_may_open_what_he_named(self):
        """The same for a request of one part: he says where it is, and it may be opened there. Nothing of it goes to the web."""
        for step, free in ((dict(do="sys", act="file", n=1, how="open"), True), (dict(do="tool", name="search", args={}), False), (dict(do="agent", act="ask", to=["Codex"], text="x"), False)):
            w, done = Form(fields=FIELDS, button="Build"), []
            p = self.start(w, lambda text, p: [dict(do="ask", say="Which folder is it in?")])
            self.say(p, "Open the demo", w)
            p.host.owner = lambda do: self if do == step["do"] else None
            p.serve = lambda s, window: (done.append(s["do"]), p.steps.append(dict(s)))
            p.brain.plan = lambda text: [step, dict(do="look")] if not done else [dict(do="fail", say="Enough.")]
            self.say(p, "it's in my documents", w, ["user: Open the demo", "assistant: Which folder is it in?"])
            self.assertEqual(bool(done), free, step)

    def test_a_change_right_after_the_end(self):
        p, w, _ = self.job(ends=dict(do="fail", say="I cannot find build.py."))
        self.say(p, "Actually, make the size large", w)
        told = p.brain.prompts[2]
        self.assertIn("It is still the same job: his last word wins", told)
        self.assertIn(json.dumps(BUILD + " Actually, make the size large"), told)

    def test_another_request_is_another_request(self):
        p, w, _ = self.job()
        self.say(p, "open the garden shed list", w)
        self.assertTrue(p.brain.prompts[2].startswith('Goal: "open the garden shed list"'), p.brain.prompts[2][:200])

    def test_what_went_out_is_not_sent_twice(self):
        """The job had sent something and then asked. After his answer the same press is held back."""
        w = Form(fields=FIELDS, button="Submit")
        goal = "Set the Region to Frankfurt and the Size to small, then submit the form, and after that write me what the answer says"
        def plan(text, p):
            if not w.sets:
                return [dict(do="set", id=1, value="Frankfurt"), dict(do="look")]
            if not w.sent:
                return [dict(do="click", id=3), dict(do="look")]
            if len(p.brain.prompts) == 3:
                return [dict(do="ask", say="Which answer do you mean?")]
            if len(p.brain.prompts) == 4:
                return [dict(do="set", id=1, value="Frankfurt"), dict(do="click", id=3), dict(do="look")]
            return [dict(do="fail", say="Enough.")]
        p = self.start(w, plan)
        self.say(p, goal, w)
        self.assertEqual(len(w.sent), 1)
        self.say(p, "the one in the window", w, ["user: " + goal, "assistant: Which answer do you mean?"])
        self.assertEqual(len(w.sent), 1, p.brain.prompts[-1])


class Typed(dont_test.Job):
    @staticmethod
    def errand():
        e = app.Errand()
        e.here = True
        return e


class While(unittest.TestCase):
    GOAL = "Write hello into the notes box of this page, press the Save button and then arrange the layout of the page"

    def test_a_change_typed_while_it_works(self):
        job = Typed("Actually, write goodbye into the notes", dont_test.SAVE, "before", "typed", goal=self.GOAL)
        self.assertTrue(job.ended)
        told = next((x for x in job.brain.prompts if "goodbye" in x), "")
        self.assertIn(json.dumps(self.GOAL + " Actually, write goodbye into the notes"), told)
        self.assertNotIn("Save", job.page.did[:job.page.did.index("Arrange")] if "Arrange" in job.page.did else [])        # what was planned without it did not run

    def test_another_order_waits_its_turn(self):
        job = Typed("Open the garden list", dont_test.SAVE, "before", "typed", goal=self.GOAL)
        self.assertFalse([x for x in job.brain.prompts if self.GOAL + " Open the garden list" in x])


if __name__ == "__main__":
    unittest.main()
