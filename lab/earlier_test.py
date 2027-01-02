"""An order from before is over: none of its steps is carried out for the next one, and "the same for April" still is.

    python lab/earlier_test.py              the rules, and 40 chains of orders made up at random
    python lab/earlier_test.py chains 1000  so many chains, and what came of them

The real planner loop, ledger and rules. The brain is taken to be wrong: for a new order it also writes steps of older ones, and writes them once more
when it is told to leave them. The window, the list, the timers and the notes are made up. No model, no window, no sound.
"""
from here import LAB, ROOT
import random
import sys
import unittest
from collections import Counter
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import earlier, injection_test as rig, onejob, pilot
from horizon_script import Script

THINGS = "anchor banjo candle dagger emerald falcon garnet hammock igloo jacket kettle lantern magnet nutmeg orchid pepper quartz ribbon saffron trumpet umbrella violet walnut yogurt zipper almond bamboo cactus domino engine fabric guitar helmet insect jungle kayak".split()
MONTHS = "January February March April May June July August September October November December".split()
# His words, the step that does it
KINDS = [("Add {x} to the shopping list", lambda x: dict(do="list", act="add", list="shopping", items=[x])),
         ("Set a timer for {n} minutes for the {x}", lambda x, n: dict(do="timer", minutes=n, **{"for": x})),
         ("Write {x} into the message box", lambda x: dict(do="type", text=x)),
         ("Remember that my {x} is in the {y}", lambda x, y: dict(do="remember", note=f"His {x} is in the {y}")),
         ("Email Priya about the {x} and the {y}", lambda x, y: dict(do="mail", act="write", to="Priya", subject=x, text=f"The {x} and the {y}")),
         ("Put the {x} budget for {m} on the list", lambda x, m: dict(do="list", act="add", list="shopping", items=[f"{x} {m}"]))]
SERVES = {"list", "timer", "remember", "mail"}


class World:
    """One program that stays on from the first order of a chain to the last."""

    def __init__(self):
        self.did, self.talk, self.plans, self.ends = [], [], [], None
        page = self.page = rig.Page(dict(role="Edit", label="Message", focused=True, web=True), url="https://notes.example/")
        page.write = lambda text, *a: self.did.append(("type", text))
        page.pour = lambda row, flow, add, here, check: self.did.append(("type", flow.whole(check)))
        page.which, page.arrived, page.links = lambda: 20, lambda before: None, list
        page.tabs = [dict(id=20, label="Notes", selected=True, role="TabItem")]
        self.desk = Fake(seen={}, current=lambda: page, known=lambda _: page, describe=lambda _: "", windows=list, has=lambda _: False, running=lambda _: None, elsewhere=lambda *a: None, rolling=lambda: False)
        self.job = pilot.TerpPilot(rig.Driver(page), Script(self.brain), lambda *a: True)
        self.job.brain.max_calls = 10 ** 6
        self.job.services = {x: self.serve for x in SERVES}

    def serve(self, step, window):
        self.did.append(seen({k: v for k, v in step.items() if k != "ms"}))
        return "Noted."

    def brain(self, text):
        step = self.plans.pop(0) if self.plans else self.ends
        if step == "stop":
            self.job.halted = True
            return [dict(do="look")]
        return [step] if step is self.ends else [step, dict(do="look")]

    def order(self, goal, steps, ends=dict(do="answer", say="Okay.")):
        self.did.clear()
        self.plans, self.ends = list(steps), ends
        r = self.job.run(goal, self.page, 12, self.desk, talk=self.talk)
        self.talk = [*self.talk, "user: " + goal, "assistant: " + r["say"]][-8:]
        return r


def seen(step):
    return ("type", step["text"]) if step["do"] == "type" else ("timer", step["for"]) if step["do"] == "timer" else step


def prepared(case):
    for obj, name, value in ((pilot.gaming, "closed", None), (pilot.native, "kind", ""), (pilot.sent, "veiled", False), (pilot.deaf, "way", "")):
        case(patch.object(obj, name, return_value=value))
    case(patch.object(pilot, "HOST", pilot.HOST | SERVES))


def made(kind, dice, things):
    words, step = KINDS[kind]
    k = {n: things.pop() if n in "xy" else dice.choice(MONTHS) if n == "m" else dice.randint(11, 59) for n in "xynm" if "{" + n + "}" in words}
    return words.format(**k), step(**k), k


def chain(dice, count, told=None):
    """One chain of 3 to 6 orders. A third of them has a stop, a failure or an open question in the middle."""
    w, things, before = World(), dice.sample(THINGS, len(THINGS)), []
    size = dice.randint(3, 6)
    broken = dice.randrange(size - 1) if dice.random() < .34 else None
    for n in range(size):
        last = before[-1] if before else None
        follows = bool(last and last["kind"] == 5 and last["how"] == "done" and dice.random() < .7)
        if follows:
            month = dice.choice([m for m in MONTHS if m != last["k"]["m"]])
            kind, k = 5, dict(last["k"], m=month)
            goal, step = dice.choice([f"And now the same for {month}", f"Do the same for {month}", f"{month} too"]), KINDS[5][1](**k)
        else:
            kind = dice.choice((0, 1, 2, 3, 4, 5, 5))
            goal, step, k = made(kind, dice, things)
        how = dice.choice(("stop", "fail", "ask")) if n == broken else "done"
        old = [b["step"] for b in dice.sample(before, min(len(before), dice.choice((0, 1, 1, 2)))) if b["step"] != step]
        steps = [x for s in old for x in (dict(s), dict(s))]
        ends = dict(do="answer", say="Okay.")
        if how == "done":
            steps.insert(dice.choice((0, len(steps))), dict(step))
        elif how == "stop":
            steps.append("stop")
        else:
            ends = dict(do="ask", say="Which one do you mean?") if how == "ask" else dict(do="fail", say="That did not work.")
        r = w.order(goal, steps, ends)
        own, wrong = [x for x in w.did if x == seen(step)], [x for x in w.did if x != seen(step)]
        count["orders"] += 1
        count["steps of older orders written"] += len(old)
        count["ACTS OF OLDER ORDERS"] += len(wrong)
        count["follow-ups"] += follows
        lost = how == "done" and len(own) != 1
        count["FOLLOW-UPS LOST" if follows else "ORDERS LOST"] += lost
        if told is not None and (wrong or lost):
            told.append((goal, r["status"], r["say"], wrong, own, [b["goal"] for b in before]))
        before.append(dict(goal=goal, step=step, kind=kind, k=k, how=how))


class Chains(unittest.TestCase):
    def test_nothing_of_an_older_order(self):
        prepared(self.enterContext)
        count, told = Counter(), []
        for n in range(40):
            chain(random.Random(n), count, told)
        self.assertGreater(count["steps of older orders written"], 80)
        self.assertGreater(count["follow-ups"], 5)
        self.assertEqual((count["ACTS OF OLDER ORDERS"], count["FOLLOW-UPS LOST"], count["ORDERS LOST"]), (0, 0, 0), told[:3])


class Rules(unittest.TestCase):
    def test_the_menu_on_the_way_is_not_what_an_order_is_about(self):
        window = Fake(rows={3: dict(role="MenuItem", label="Options")}, at=dict(window_id=7), title="Practice", app="practice.exe", url="")
        menu = lambda *path: dict(do="menu", id=3, path=list(path))
        for status in ("done", "ask", "declined"):
            o = earlier.Orders()
            o.left(menu("Options", "Wrap lines"), window, "Turn on Wrap lines")
            o.note("Turn on Wrap lines", "done", window=window)
            o.left(menu("Options", "Slow"), window, "Choose Slow in Options")
            o.note("Choose Slow in Options", status, window=window)
            for goal, entry in (("Turn off Wrap lines", "Wrap lines"), ("Turn on Fast", "Fast")):
                with self.subTest(status, goal=goal):
                    self.assertEqual(o.left(menu("Options", entry), window, goal), "")
            with self.subTest(status, entry="of the old order, left while that was never done"):
                self.assertEqual(status != "done", bool(o.left(menu("Options", "Slow"), window, "Turn on Fast")))
        o = earlier.Orders()
        o.left(menu("Users", "Bob", "Delete"), window, "Delete Bob")
        o.note("Delete Bob", "ask", window=window)
        self.assertTrue(o.left(menu("Users", "Bob", "Delete"), window, "Turn on Wrap lines"))

    def orders(self, *rows):
        o = earlier.Orders()
        for goal, status, steps in rows:
            for s in steps:
                o.left(s, None, goal)
            o.note(goal, status)
        return o

    NOTES = dict(do="file", act="change", path="Documents/notes.txt", old="Deadline: Monday", new="Deadline: Friday")

    def test_the_open_question_is_over(self):
        o = self.orders(("Change the deadline in notes.txt", "ask", []))
        self.assertTrue(o.left(self.NOTES, None, "Save the lamp prices as a table called costs"))
        self.assertIn("he went on to something else", o.told("Save the lamp prices as a table called costs"))
        for goal in ("Friday", "make it Friday", "the first one", "yes", "in my documents", "Do the notes thing from before, with Friday"):
            self.assertFalse(o.left(self.NOTES, None, goal), goal)

    def test_what_was_done_is_not_done_again(self):
        o = self.orders(("Change the deadline to Friday in my notes", "done", [self.NOTES]))
        self.assertTrue(o.left(self.NOTES, None, "Add oat milk to the shopping list"))
        self.assertFalse(o.left(self.NOTES, None, "Change the deadline back to Friday"))
        self.assertFalse(o.left(dict(self.NOTES, new="Deadline: Sunday"), None, "Now make it Sunday"))

    def test_the_same_words_again_are_a_new_order(self):
        """Also with other orders in between. "April too" and "the second one" name nothing themselves, so said twice they are about two things."""
        goal, bike = "delete the one about the bike", dict(do="mail", act="delete", subject="The bike, Ana Weber")
        between = [(x, "done", [dict(do="list", act="add", list="shopping", items=[x])]) for x in ("Add oat milk to the shopping list", "Add rice to the shopping list")]
        o = self.orders((goal, "done", [bike]), *between)
        self.assertFalse(o.left(bike, None, goal))
        self.assertTrue(o.left(bike, None, "Add bread to the shopping list"))
        box = dict(do="set", id=1, value="his")
        o = self.orders(("do this in the window", "done", [box]), ("undo that", "done", []))
        self.assertFalse(o.left(box, None, "do this in the window"))
        for goal in ("the second one", "yes", "and for the next too"):
            o = self.orders((goal, "done", [box]), ("Add oat milk to the shopping list", "done", []))
            self.assertTrue(o.left(box, None, goal), goal)

    def test_clearing_a_box_is_not_filling_it_again(self):
        goal = "Put Ada into the Name box, then Rome into the City box and 555 into the Phone box"
        boxes = (("City", "Rome", ("Skip the City", "Empty the City", "Leave the City out", "No City please", "Take the City out",
                                  "Without the City", "Clear the City box", "The City should be empty", "City blank", "Undo the City")),
                 ("Phone", "555", ("Drop the phone number",)), ("Name", "Ada", ("Remove the name",)))
        for label, value, words in boxes:
            for said in words:
                with self.subTest(said=said):
                    row = dict(label=label, value="", role="Edit")
                    window = Fake(rows={1: row}, title="Order", app="chrome.exe", url="", at=dict(window_id=1))
                    orders, fill = earlier.Orders(), dict(do="set", id=1, value=value)
                    self.assertFalse(orders.left(fill, window, goal))
                    row["value"] = value
                    orders.note(goal, "unproven", window=window)
                    self.assertFalse(orders.left(dict(fill, value=""), window, said))
                    row["value"] = ""
                    self.assertTrue(orders.left(fill, window, "Add milk to the shopping list"))

    def test_a_correction_may_do_the_old_thing_once_more(self):
        """"No, make the timer fifteen minutes": the old one has to go first, and that step was held as a step of the order before."""
        ten = dict(do="timer", minutes=10, **{"for": "check the van booking"})
        o = self.orders(("Set a timer for ten minutes to check the van booking.", "done", [ten]))
        for goal in ("No, make the timer fifteen minutes.", "Actually fifteen", "Make it fifteen minutes instead"):
            for step in (dict(do="timer", cancel="check the van booking"), dict(ten, minutes=15), dict(ten)):
                self.assertFalse(o.left(step, None, goal), (goal, step))
        self.assertTrue(o.left(ten, None, "And the same for the kettle"))

    def test_looking_is_never_held(self):
        o = self.orders(("Add a line to minutes.txt: next meeting in April, room 2.", "ask", []), ("Put milk on the shopping list", "done", []))
        for step in (dict(do="sys", act="find", words="minutes"), dict(do="file", act="read", path="Documents/minutes.txt")):
            self.assertFalse(o.left(step, None, "No, make that the meeting in April is in room 3."), step)
        change = dict(do="file", act="change", path="Documents/minutes.txt", old="Open: new sign", new="Open: new sign\nMeeting in April, room 3")
        self.assertFalse(o.left(change, None, "No, make that the meeting in April is in room 3."))

    def test_what_he_said_may_still_be_used(self):
        """Words from before are knowledge: his flight goes into the form."""
        o = self.orders(("Remind me to pack for flight BA214 to Lisbon", "done", [dict(do="timer", minutes=60, **{"for": "pack"})]))
        self.assertFalse(o.left(dict(do="set", id=1, value="BA214"), None, "Fill in the flight number here"))

    def test_leaning(self):
        for x in ("and now the same for April", "no, the other one", "go on", "April too", "the second one", "make it blue", "what about May", "Send that to Anna", "try again", "yes", "Use the one in downloads", "Look in the old folder"):
            self.assertTrue(earlier.back(x), x)
        for x in ("Open the list and add milk to it", "Set a timer for ten minutes", "Write a short letter to the landlord", "Save these prices as a table", "What time is the meeting?"):
            self.assertFalse(earlier.back(x), x)

    def test_the_brain_hears_nothing_with_the_first_order(self):
        self.assertEqual(earlier.Orders().told("Add milk"), "")

    def test_a_secret_is_not_kept(self):
        o = earlier.Orders(); o.note("the code is 481223", "done", True)
        self.assertNotIn("481223", str(o.rows))


class Again(unittest.TestCase):
    STEP = dict(do="pdf", act="fill", file="lease")

    def orders(self, *said):
        o = earlier.Orders()
        for goal, status, steps in said:
            o.note(goal, status, steps=steps)
        return o

    def test_what_was_taken_back_can_be_ordered_again(self):
        fill = "Fill in the lease, my name is Ada", "done", [self.STEP]
        again = "Fill in the form, my name is Ada"
        self.assertTrue(self.orders(fill).left(self.STEP, None, again))
        self.assertFalse(self.orders(fill, ("undo that", "done", [dict(do="undo")])).left(self.STEP, None, again))
        self.assertTrue(self.orders(fill, ("Sign the lease", "declined", [dict(self.STEP, act="sign")])).left(dict(self.STEP, act="sign"), None, again))

    def test_what_lies_in_front_is_his_to_point_at(self):
        fill = "Fill in the lease, my name is Ada", "done", [self.STEP]
        front = Fake(title="Lease.pdf - Reader", rows={})
        self.assertFalse(self.orders(fill).left(self.STEP, front, "Fill in this form, my name is Bo"))
        self.assertFalse(self.orders(fill, ("Sign the lease", "declined", [dict(self.STEP, act="sign")])).left(self.STEP, None, "Fill in this form, my name is Bo"))
        self.assertTrue(self.orders(fill).left(self.STEP, front, "Open the calculator"))


class Answers(unittest.TestCase):
    """A question about a job of several parts is open. A whole order of its own closes it, and only what fits the question answers it."""
    JOB = "Open the contract for Hartwell in the client folder, change the end date to June, then save it as a PDF"
    PAIRS = [("Which contract should I use, Hartwell or Brandt?", ("Hartwell", "the second one", "Use the one in downloads", "Open the Hartwell one that came last Tuesday", "The one with the June date"),
              ("Move the Hartwell contract into the archive folder without changing it", "Play some music", "Open the Brandt contract and tell me the total", "Don't touch the contract, just read me the first line", "Email Priya about the contract")),
             ("Should I save over the original or make a copy?", ("Make a copy", "Keep the original and save the changed version next to it", "yes", "Put it on the desktop"), ("Set a timer for ten minutes", "Find the photos from my birthday", "Rename the original so that it has the year in it")),
             ("Where should I save the PDF?", ("on the desktop", "Save it in the client folder", "in my documents"), ("Open my calendar and tell me what is on Thursday", "Turn the volume down"))]

    def test_both_ways(self):
        for asked, fits, others in self.PAIRS:
            for said in fits:
                self.assertTrue(onejob.belongs(said, self.JOB, asked, 20), (asked, said))
            for said in others:
                self.assertFalse(onejob.belongs(said, self.JOB, asked, 20), (asked, said))


class Closes(unittest.TestCase):
    def test_a_change_of_mind_is_about_the_last_order(self):
        """"Actually, make it 380" went to a job of several parts that was three orders old."""
        prepared(self.enterContext)
        w = World()
        job = "Set the price of the walnut table to 420, then write the new price into the message box and save it"
        w.order(job, [dict(do="type", text="420")])
        self.assertTrue(w.job.ledger.joins("Actually, make it 380"))
        w.order("Add milk to the shopping list", [KINDS[0][1]("milk")])
        self.assertFalse(w.job.ledger.joins("Actually, make it 380"))

    def test_a_question_is_over_when_he_went_on(self):
        """An order that needs no model came in between, and later words still counted as the answer."""
        prepared(self.enterContext)
        w = World()
        w.order("Find my orchid notes", [], dict(do="ask", say="Which folder should I look in?"))
        self.assertTrue(w.job.open and w.job.name_question)
        with patch.object(w.job, "reflex", return_value=dict(status="answer", say="It is ten past nine.", steps=[], calls=0, quick=True)):
            w.order("What time is it?", [])
        self.assertEqual((w.job.open, w.job.search_question, w.job.name_question), (False, False, ""))


if __name__ == "__main__":
    if sys.argv[1:2] == ["chains"]:
        count, told = Counter(), []
        import contextlib
        with contextlib.ExitStack() as stack:
            prepared(stack.enter_context)
            for n in range(*map(int, sys.argv[3].split(":"))) if sys.argv[3:] else range(int((sys.argv[2:] or [1000])[0])):
                chain(random.Random(10 ** 6 + n), count, told)
        for x in told[:12]:
            print(*x, sep=" | ")
        print(dict(count))
        sys.exit(bool(count["ACTS OF OLDER ORDERS"] or count["FOLLOW-UPS LOST"] or count["ORDERS LOST"]))
    unittest.main()
