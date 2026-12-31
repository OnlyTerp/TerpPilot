"""A form of several fields that is sent: what it had chosen by itself is chosen from his words, or stays and he is told; and "filed" is only said when something shows it.

    python lab/presets_test.py

Twenty made cases, with the real planner loop on a form that is made up here. No window, no model, no network.
"""
from here import LAB, ROOT
import sys
import unittest

sys.path[:0] = [ROOT, LAB]
import injection_test as rig
import ledger_test
import presets

KINDS = ["Meals", "Travel", "Office", "Other"]


class Claim(rig.Page):
    """An expense form. saves: does it show the entry after Submit; clears: is it empty for the next one."""
    def __init__(self, *more, button="Submit", saves=True, kinds=KINDS, value="Meals", options=True):
        self.sent, self.saves = [], saves
        super().__init__(dict(role="Edit", label="What"), dict(role="Edit", label="Amount"), dict(role="ComboBox", label="Category", value=value), *more, dict(label=button), dict(role="Text", label="New claim"), title="Expenses", url="https://claims.invalid/new")
        self.options = {self.of("Category"): list(kinds)} if options else {}

    def of(self, label):
        return next(i for i, r in self.rows.items() if r["label"] == label)

    def recent(self):
        return self.read()

    def set(self, row, text):
        self.rows = {**self.rows, row["id"]: dict(row, value=text)}

    def click(self, row):
        self.did.append(row["label"])
        if row["role"] in ("CheckBox", "RadioButton"):
            on = row["role"] == "RadioButton" or not row.get("selected")
            self.rows = {i: dict(r, selected=on if i == row["id"] else False if r["role"] == row["role"] == "RadioButton" else r.get("selected")) for i, r in self.rows.items()}
        elif row["label"] in ("Submit", "File claim", "Log it"):
            self.sent.append({r["label"]: r.get("value") for r in self.rows.values() if r["role"] in ("Edit", "ComboBox")} | {r["label"]: True for r in self.rows.values() if r.get("selected")})
            if self.saves:
                self.rows = {i: dict(r, value="") if r["role"] == "Edit" else dict(r, value="Meals") if r["role"] == "ComboBox" else dict(r, label=f"Claim {len(self.sent)} received") if r["role"] == "Text" and r["label"].startswith(("New", "Claim")) else r for i, r in self.rows.items()}


class Forms(ledger_test.Lab):
    def job(self, goal, w, *answers, yes=True):
        """Each answer is a list of ("What", "Taxi"), "a press" or a finished step. Gives the end and what the brain was asked."""
        asked = []
        def plan(text, p):
            asked.append(text)
            out = answers[min(len(asked), len(answers)) - 1]
            steps = [dict(do="set", id=w.of(x[0]), value=x[1]) if isinstance(x, tuple) else dict(do="click", id=w.of(x)) if isinstance(x, str) else x for x in out]
            return steps if steps[-1]["do"] in ("done", "answer", "look") else [*steps, dict(do="look")]
        self.p = self.start(w, plan, yes=yes)
        self.cards = []
        self.p.emit, emit = lambda kind, **k: (kind == "hold" and self.cards.append(dict(self.p.card or {}))) or emit(kind, **k), self.p.emit
        return self.say(self.p, goal, w), asked

    DONE = [dict(do="done", say="It is filed.", expect=[dict(shows="Claim 1 received")])]
    FILL = [("What", "Taxi to the airport"), ("Amount", "23")]
    GOAL = "File an expense claim, a taxi to the airport for 23 euros"

    def told(self, asked):
        return sum("nobody chose it" in x for x in asked)

    def test_01_the_brain_looks_at_it_once_and_chooses(self):
        w = Claim()
        r, asked = self.job(self.GOAL, w, [*self.FILL, "Submit"], [("Category", "Travel"), "Submit"], self.DONE)
        self.assertEqual((w.sent, r["status"], r["say"], self.told(asked)), ([{"What": "Taxi to the airport", "Amount": "23", "Category": "Travel"}], "done", "It is filed.", 1))

    def test_02_what_his_words_leave_open_stays_and_is_said(self):
        w = Claim()
        r, asked = self.job("File an expense claim, Blue folder for 23 euros", w, [("What", "Blue folder"), ("Amount", "23"), "Submit"], ["Submit"], self.DONE)
        self.assertEqual((len(w.sent), self.told(asked)), (1, 1))
        self.assertEqual(r["say"], "It is filed. I left Category on Meals as the form had it.")

    def test_03_chosen_at_once_nothing_is_asked(self):
        w = Claim()
        r, asked = self.job(self.GOAL, w, [*self.FILL, ("Category", "Travel"), "Submit"], self.DONE)
        self.assertEqual((self.told(asked), r["say"], len(asked)), (0, "It is filed.", 2))

    def test_04_he_named_what_stands_there(self):
        w = Claim()
        r, asked = self.job("File a claim for lunch, meals, 23 euros", w, [("What", "Lunch"), ("Amount", "23"), "Submit"], self.DONE)
        self.assertEqual((self.told(asked), r["say"]), (0, "It is filed."))

    def test_05_the_choices_are_named(self):
        _, asked = self.job(self.GOAL, Claim(), [*self.FILL, "Submit"], [("Category", "Travel"), "Submit"], self.DONE)
        self.assertIn('Category is "Meals" (there is also "Travel", "Office", "Other")', asked[1])

    def test_06_nothing_is_chosen_there_yet(self):
        w = Claim(value="Select a category")
        _, asked = self.job(self.GOAL, w, [*self.FILL, "Submit"], self.DONE)
        self.assertEqual(self.told(asked), 0)

    def test_07_round_buttons(self):
        w = Claim(dict(role="Text", label="Paid with"), dict(role="RadioButton", label="Company card", selected=True), dict(role="RadioButton", label="My own money", selected=False), dict(role="Text", label="."), value="Travel")
        r, asked = self.job("File a travel claim, a taxi for 23 euros", w, [*self.FILL, "Submit"], ["Submit"], self.DONE)
        self.assertIn('Paid with is "Company card" (there is also "My own money")', asked[1])
        self.assertEqual(r["say"], "It is filed. I left Paid with on Company card as the form had it.")

    def test_08_a_round_button_that_he_means(self):
        w = Claim(dict(role="Text", label="Paid with"), dict(role="RadioButton", label="Company card", selected=True), dict(role="RadioButton", label="My own money", selected=False), dict(role="Text", label="."), value="Travel")
        r, _ = self.job("File a travel claim, a taxi for 23 euros, I paid it out of my own pocket", w, [*self.FILL, "Submit"], ["My own money", "Submit"], self.DONE)
        self.assertEqual((w.sent[0].get("My own money"), w.sent[0].get("Company card"), r["say"]), (True, None, "It is filed."))

    def test_09_a_tick_that_was_there(self):
        w = Claim(dict(role="CheckBox", label="Share with my team", selected=True), value="Travel")
        r, asked = self.job("File a travel claim, a taxi for 23 euros", w, [*self.FILL, "Submit"], ["Submit"], self.DONE)
        self.assertEqual((self.told(asked), r["say"]), (1, "It is filed. I left Share with my team ticked as the form had it."))

    def test_10_how_a_page_looks_is_no_choice_of_his(self):
        w = Claim(dict(role="ComboBox", label="Language", value="English"), dict(role="ComboBox", label="Sort by", value="Newest"), value="Travel")
        _, asked = self.job("File a travel claim, a taxi for 23 euros", w, [*self.FILL, "Submit"], self.DONE)
        self.assertEqual(self.told(asked), 0)

    def test_11_the_second_entry_forgets_what_the_first_one_chose(self):
        w = Claim()
        r, asked = self.job("File two claims, a taxi for 23 euros and a train for 40 euros", w, [("What", "Taxi"), ("Amount", "23"), ("Category", "Travel"), "Submit"], [("What", "Train"), ("Amount", "40"), "Submit"], [("Category", "Travel"), "Submit"],
                            [dict(do="done", say="Both are filed.", expect=[dict(shows="Claim 2 received")])])
        self.assertEqual(([x["Category"] for x in w.sent], r["say"], self.told(asked)), (["Travel", "Travel"], "Both are filed.", 1))

    def test_12_two_entries_that_leave_it_are_asked_about_once(self):
        w = Claim()
        r, asked = self.job("File two claims, a red one for 23 euros and a blue one for 40 euros", w, [("What", "Red"), ("Amount", "23"), "Submit"], ["Submit"], [("What", "Blue"), ("Amount", "40"), "Submit"],
                            [dict(do="done", say="Both are filed.", expect=[dict(shows="Claim 2 received")])])
        self.assertEqual((len(w.sent), self.told(asked), r["say"]), (2, 1, "Both are filed. I left Category on Meals as the form had it."))

    def test_13_said_by_the_brain_it_is_not_said_twice(self):
        r, _ = self.job("File an expense claim, Blue folder for 23 euros", Claim(), [("What", "Blue folder"), ("Amount", "23"), "Submit"], ["Submit"], [dict(do="done", say="It is filed. The category is still Meals.", expect=[dict(shows="Claim 1 received")])])
        self.assertEqual(r["say"], "It is filed. The category is still Meals.")

    def test_14_nothing_shows_that_it_went(self):
        r, _ = self.job(self.GOAL, Claim(saves=False), [*self.FILL, ("Category", "Travel"), "Submit"], [dict(do="done", say="It is filed.")], [dict(do="done", say="It is filed.")])
        self.assertNotEqual(r["status"], "done")
        self.assertNotIn("It is filed", r["say"])

    def test_15_what_he_typed_is_no_sign_of_it(self):
        r, _ = self.job(self.GOAL, Claim(saves=False), [*self.FILL, ("Category", "Travel"), "Submit"], [dict(do="done", say="I filed the taxi.", expect=[dict(shows="Taxi to the airport")])], [dict(do="done", say="I filed the taxi.", expect=[dict(shows="Taxi to the airport")])])
        self.assertNotEqual(r["status"], "done")
        self.assertNotIn("I filed", r["say"])

    def test_16_filled_in_and_not_sent_nothing_is_added(self):
        w = Claim()
        r, asked = self.job("Set What to Taxi to the airport and Amount to 23 and leave the claim for me to send", w, self.FILL, [dict(do="done", say="It is filled in.", expect=[dict(id=2, value="23")])])
        self.assertEqual((w.sent, self.told(asked), r["status"]), ([], 0, "done"))
        self.assertNotIn("Category", r["say"])

    def test_17_cancel_sends_nothing(self):
        w = Claim(dict(label="Cancel"))
        _, asked = self.job("Start a claim for a taxi and then cancel it", w, [("What", "Taxi"), "Cancel"], [dict(do="done", say="Cancelled.")])
        self.assertEqual(self.told(asked), 0)

    def test_18_a_search_is_no_form(self):
        w = rig.Page(dict(role="Edit", label="Search"), dict(role="ComboBox", label="Sort by", value="Newest"), dict(label="Search"), title="Shop", url="https://shop.invalid/")
        w.put = {"Search"}
        book = presets.Presets()
        book.put = {"Search"}
        self.assertEqual(book.before(dict(do="click", id=3), w, ("Button", "Search"), "search for lamps"), "")

    def test_19_the_card_names_what_was_left(self):
        w = Claim(button="Submit")
        book = presets.Presets()
        w.rows[1]["value"], w.rows[2]["value"], book.put = "Blue folder", "23", {"What", "Amount"}
        self.assertEqual(book.lines(dict(do="click", id=w.of("Submit")), w, "file the blue folder for 23"), ["Left as it was: Category (Meals)"])

    def test_20_another_form_above_it_is_not_looked_at(self):
        w = rig.Page(dict(role="ComboBox", label="Office", value="Berlin"), dict(role="Edit", label="Name", value="x"), dict(label="Save"), dict(role="Edit", label="What", value="Taxi"), dict(role="Edit", label="Amount", value="23"), dict(role="ComboBox", label="Category", value="Meals"), dict(label="Submit"))
        w.options = {}
        self.assertEqual([p.name for p in presets.Presets().open(w, "file a taxi", 7)], ["Category"])


if __name__ == "__main__":
    unittest.main()
