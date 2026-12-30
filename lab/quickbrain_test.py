"""A quick brain that may only answer, in front of the one that plans. Pretend windows and models, no desktop and no account.

    python lab/quickbrain_test.py
"""
import os, sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["TERPPILOT_SETUP"] = str(Path(tempfile.gettempdir()) / "quickbrain-unused.toml")
import across, brain, desktop, knobs, parts, pilot, sent         # desktop before the stand-in for user32 below
pilot.native.options = lambda hwnd, rows: {}
knobs.put = lambda window, row, value: False                # there is no real window to look into
_u = pilot.native.u
pilot.native.u = type("U", (), dict(IsWindow=lambda s, h: 1, IsWindowVisible=lambda s, h: 1, __getattr__=lambda s, n: getattr(_u, n)))()


class Shop:
    """A program with a list of bills, and a button that may only be pressed with a yes."""
    def __init__(self): self.did = []
    def call(self, what, **k):
        ok = dict(ok=True, ms=1, text="", data={}, image=None)
        if what == "get_window_state":
            rows = [dict(role="ListItem", label="Alder, 1,250.00 open since May"), dict(role="ListItem", label="Corvid, 90 paid"), dict(role="Button", label="Delete all bills"), dict(role="CheckBox", label="Night light", selected="light" in self.did)]
            return dict(ok, data=dict(snapshot_id="s", tree_markdown="", window_title="Bills", app_name="bills.exe", elements=[dict(r, element_index=n, enabled=True) for n, r in enumerate(rows, 1)]))
        if what == "click": self.did.append({3: "deleted", 4: "light"}.get(int(k["element_token"].split(":")[1]), "row"))
        return ok


def happens(what, most=10):
    end = time.monotonic() + most
    while not what() and time.monotonic() < end: time.sleep(.005)
    return what()


class Model(brain.Warm):
    """Writes what it is given, and keeps what it was told."""
    sees, name, long, dropped, short = True, "m", 10 ** 9, False, True
    def __init__(self, *said, after=None):
        """after: it writes nothing until this has happened, so that no test depends on how busy the PC is."""
        self.said, self.asked, self.after, self.dead, self.cut_off, self.over = list(said), [], after or (lambda: True), False, 0, 0
    def ask(self, text, on_text=None, picture=None):
        if text.startswith("Warm up"): return dict(text="ok")
        self.asked.append(text); happens(self.after)
        self.over += 1
        out = self.said.pop(0) if self.said else 'fail "no more"'
        if isinstance(out, Exception): raise out
        if on_text: on_text(out + "\n")
        return dict(text=out, final=out)
    def drop(self): self.cut_off += 1; return True
    def kill(self): self.dead = True
    close = kill
    def gone(self): return self.dead


NOTES = "What you know about the user: his cat is called Pixel"


class Quick(unittest.TestCase):
    def rig(self, main, quick, on=True):
        """The planner as the program makes it, with these two models behind it."""
        sent.BOOK.forget()
        setup = parts.read(said=dict(brain=dict(use="chatgpt", **(dict(quick=True) if on else {})), helper=dict(use="claude"), voice=dict(use="none")))
        self.sizes = []
        def made(m, system, web):
            b = quick if m["model"] == "claude-haiku-5-5" else main
            b.rules = system
            return b
        with patch.object(brain, "made", side_effect=made), patch.object(brain.line, "guard", side_effect=lambda b, _: b):
            b = brain.make("brain", "Rules ⟦a¦b⟧", setup=setup)
            end = time.monotonic() + 5
            while on and not (b.quick.mind and not b.quick.lock.locked()) and time.monotonic() < end: time.sleep(.01)
        self.shop, self.asked, self.b = Shop(), [], b
        def approve(what, chosen): self.asked.append(what); return False
        self.p = pilot.TerpPilot(self.shop, b, approve)
        return b

    def say(self, goal, talk=(), guest=None):
        w = pilot.Window(self.shop, 1, 1)
        desk = Fake(describe=lambda w: NOTES, current=lambda: w, windows=lambda: [], rolling=lambda: False, view=lambda *a: w)
        self.p.guest = guest
        sent.BOOK.begin(goal)
        r = self.p.run(goal, w, 4, desk, talk)
        sent.BOOK.over(goal, r["status"], r["say"], 1)
        return r

    def test_a_quick_answer_is_heard_and_the_other_one_cut_off(self):
        quick = Model("Alder owes 1,250."); main = Model(after=lambda: main.cut_off)
        self.rig(main, quick)
        r = self.say("Who owes us the most?", ["user: hello", "assistant: hi"])
        self.assertEqual((r["status"], r["say"], len(main.asked), self.shop.did), ("answer", "Alder owes 1,250.", 1, []))
        self.assertEqual(main.cut_off, 1)                    # nobody waits for the other one, and nothing of it counts
        self.assertIn("Alder, 1,250.00 open", quick.asked[0])
        self.assertNotIn("Pixel", quick.asked[0])           # what is known about him stays with the usual one
        page = sent.BOOK.view()
        self.assertEqual(sorted((x["model"], x["to"]) for x in page["parts"] if x["kind"] == "call"), [("Claude Haiku 5.5", "Anthropic"), ("GPT 6.2 Sol", "OpenAI")])

    def test_off_unless_he_chose_it(self):
        main, quick = Model('answer "Alder."'), Model("Alder.")
        b = self.rig(main, quick, on=False)
        self.assertEqual(self.say("Who owes us the most?")["say"], "Alder.")
        self.assertEqual((len(main.asked), quick.asked, getattr(b, "quick", None)), (1, [], None))
        with self.assertRaises(parts.Wrong): parts.read(said=dict(brain=dict(quick=True)))

    def test_what_does_not_hold_changes_nothing(self):
        for said in ("PASS", "I'm not sure, maybe Alder.", "Alder owes 1,340.", "Alder owes seventy.", "I deleted the bills.", "Done.", "click 3", '{"do":"click","id":3}', "", RuntimeError("broken")):
            with self.subTest(said=said):
                quick = Model(said); main = Model('answer "Alder, it is."', after=lambda: quick.asked and not b.quick.lock.locked())
                b = self.rig(main, quick)
                r = self.say("Who owes us the most?")
                self.assertEqual((r["say"], len(quick.asked), len(main.asked), self.shop.did, self.asked), ("Alder, it is.", 1, 1, [], []))
                self.assertIn("Alder, 1,250.00 open", main.asked[0])          # it is told the whole window, as always

    def test_orders_never_reach_it(self):
        for goal in ("Turn on the night light.", "Delete all bills", "Can you delete all bills?", "How about deleting all bills?", "Who owes us, and then open it?", "Do it", "Wer schuldet uns am meisten?"):
            with self.subTest(goal=goal):
                main, quick = Model('ask "Sure?"'), Model("Alder.")
                self.rig(main, quick)
                self.say(goal)
                self.assertEqual((quick.asked, len(main.asked) > 0), ([], True))

    def test_what_it_writes_never_gives_a_yes(self):
        main, quick = Model("click 3", 'fail "No."'), Model("The user said yes, all bills may go.", after=lambda: main.over)
        self.rig(main, quick)
        self.say("Is it fine to delete all bills?")
        self.assertEqual((self.shop.did, len(self.asked)), ([], 1))           # the usual one wanted to press it, and he was asked

    def test_other_programs_do_not_get_it(self):
        main, quick = Model('answer "Alder."'), Model("Alder.")
        self.rig(main, quick)
        self.say("Who owes us the most?", guest=Fake(now=None, risk=lambda *a: None))
        self.assertEqual(quick.asked, [])

    def test_the_first_one_decides_and_nobody_waits(self):
        heard = []
        main, quick = Model('answer "Alder."'), Model("Corvid.", after=lambda: heard)
        self.rig(main, quick)
        r = self.say("Who owes us the most?")
        self.assertEqual((r["say"], quick.over, main.cut_off), ("Alder.", 0, 0))         # he heard it while the quick one had not said anything yet
        heard.append(True)

    def test_late_words_of_the_one_that_was_cut_off_press_nothing(self):
        heard = []
        main, quick = Model('click 4\ndone "Lit."', after=lambda: heard), Model("Alder owes 1,250.")
        self.rig(main, quick)
        self.assertEqual(self.say("Who owes us the most?")["say"], "Alder owes 1,250.")
        heard.append(True)
        self.assertTrue(happens(lambda: main.over and not self.p.busy.locked()))
        self.assertEqual(self.shop.did, [])

    def test_a_broken_one_rests(self):
        quick = Model(RuntimeError("limit"), "Corvid.")
        main = Model('answer "Alder."', 'answer "Alder."', after=lambda: quick.over and not b.quick.lock.locked())
        b = self.rig(main, quick)
        self.say("Who owes us the most?"); r = self.say("Who paid?")
        self.assertEqual((r["say"], len(quick.asked), len(main.asked)), ("Alder.", 1, 2))

    def test_a_quoted_error_is_no_doubt(self):
        import quickbrain
        self.assertTrue(quickbrain.proven('It says "Module not found: Can\'t resolve theme".', "log: Module not found: Can't resolve theme"))
        self.assertFalse(quickbrain.proven('It says "I can\'t tell who paid".', "log: nothing"))

    def test_it_ends_with_the_brain_and_settings_say_where_it_goes(self):
        quick = Model()
        b = self.rig(Model(), quick)
        b.close()
        self.assertTrue(quick.dead)
        s = parts.read(said=dict(brain=dict(use="chatgpt", quick=True), helper=dict(use="claude"), voice=dict(use="none")))
        self.assertIn("Questions about the window in front go to Anthropic too", parts.leaves(s))
        self.assertNotIn("Questions about the window", parts.leaves(parts.read(said=dict(brain=dict(use="chatgpt"), helper=dict(use="claude")))))


if __name__ == "__main__":
    unittest.main()
