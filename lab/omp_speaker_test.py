"""Reply attribution with an in-memory speech sink and synthetic OMP cards."""
import unittest
from unittest.mock import Mock, patch

import agent_direct_test as fixture
from agent_connect.adapters.omp import OmpAdapter
from agents import native


class OmpSpeaker(unittest.TestCase):
    def setUp(self):
        fixture.Direct.setUp(self)
        self.enterContext(patch.object(native, "locked", return_value=False))

    @staticmethod
    def card(title="", cwd=r"C:\Synthetic\Work"):
        return OmpAdapter._live(dict(title=title, cwd=cwd, state="idle", id="sample", pid=1,
                                     changed=123, began=123, connection="fixture", target="synthetic"), 0)

    def answer(self, row):
        if row["app"] == "omp":
            self.apps["omp"].chats = [row]
        self.a.answered(dict(conv=row, team=None, since=0, turn=Mock()), "Tests passed.")
        return self.h.spoken[-1]

    def test_untitled(self):
        row = self.card()
        self.assertEqual(row["title"], "Work")
        self.assertEqual(self.answer(row), "OMP says: Tests passed.")
        self.assertEqual(self.h.pushed[-1]["name"], "Work")

    def test_untitled_repeat(self):
        self.answer(self.card())
        self.assertEqual(self.a.more(dict(again=True)), "OMP says: Tests passed.")

    def test_named(self):
        self.assertEqual(self.answer(self.card("Release")), "OMP in Release says: Tests passed.")
        self.assertEqual(self.a.more(dict(again=True)), "OMP in Release says: Tests passed.")

    def test_explicit_name_same_as_folder(self):
        self.assertEqual(self.answer(self.card("Work")), "OMP in Work says: Tests passed.")

    def test_new_chat_named_after_launch(self):
        ad = OmpAdapter()
        card = dict(title="", cwd=str(self.h.data), state="idle", id="sample", pid=1,
                    changed=123, began=123, connection="fixture", target="synthetic")
        cards = Mock(partial=False)
        cards.get.return_value = card
        with patch("agent_connect.adapters.omp.program", return_value="fixture"), \
                patch.object(ad, "connection", return_value="fixture"), patch.object(ad, "_start"), \
                patch.object(ad, "_cards", return_value=cards), patch.object(ad, "send", return_value={}):
            row = ad.new("Review the tests", title="Release", cwd=card["cwd"])
        self.assertEqual(self.answer(row), "OMP in Release says: Tests passed.")

    def test_legacy_folder_fallback(self):
        row = self.card()
        row.pop("_folder_title", None)
        self.assertEqual(self.answer(row), "OMP says: Tests passed.")

    def test_sensitive_title(self):
        self.assertEqual(self.answer(self.card("Build password=FictionalCanary")), "OMP says: Tests passed.")

    def test_same_name_two_harnesses(self):
        self.answer(self.apps["t3"].row(title="Build"))
        self.answer(self.card("Build"))
        self.assertEqual(self.h.spoken, ["Build says: Tests passed.", "OMP in Build says: Tests passed."])

    def test_paths(self):
        for path in (r"C:\Synthetic\Work", "/tmp/synthetic/work", r"\\share\synthetic\Work"):
            with self.subTest(path=path):
                self.a.answers.clear()
                self.assertEqual(self.answer(self.card(path)), "OMP says: Tests passed.")
                self.assertEqual(self.a.more(dict(again=True)), "OMP says: Tests passed.")

    def test_app_name(self):
        self.assertEqual(self.answer(self.card("OMP")), "OMP says: Tests passed.")

    def test_other_harness_speech_unchanged(self):
        self.assertEqual(self.answer(self.apps["hermes"].row(title="Build")), "Hermes in Build says: Tests passed.")
        self.assertEqual(self.answer(dict(self.apps["t3"].row(title="Build"), by="hermes")),
                         "Hermes in T3 Code, Build says: Tests passed.")

    def test_identical_names_and_replay(self):
        rows = [self.apps["t3"].row(title="Build"), self.apps["hermes"].row(title="Build"),
                self.card("Build")]
        live = [self.answer(row) for row in rows]
        self.assertEqual(len(set(live)), 3)
        replay = [self.a.more(dict(again=True, of=(r["app"], r["id"]))) for r in rows]
        self.assertEqual(live, replay)

    def test_harness_names_are_not_speakers(self):
        for title in ("OMP", "Hermes", "Hermes in Build", "OMP in Release"):
            with self.subTest(title=title):
                self.a.answers.clear()
                self.assertEqual(self.answer(self.apps["t3"].row(title=title)), "T3 Code says: Tests passed.")
                self.assertEqual(self.a.more(dict(again=True)), "T3 Code says: Tests passed.")

    def test_no_repeated_labels(self):
        for app, title, by, name in (
                ("hermes", "Hermes Agent", "", "Hermes"),
                ("hermes", "Chat 12", "", "Hermes Chat 12"),
                ("hermes", "Hermes in Build", "", "Hermes in Build"),
                ("t3", "T3 Code", "hermes", "Hermes in T3 Code"),
                ("t3", "New thread", "hermes", "Hermes in T3 Code"),
                ("t3", "Build", "hermes", "Hermes in T3 Code, Build"),
                ("omp", "OMP in Release", "", "OMP in Release")):
            with self.subTest(app=app, title=title):
                self.a.answers.clear()
                row = dict(self.apps[app].row(title=title), by=by)
                self.assertEqual(self.answer(row), f"{name} says: Tests passed.")
                self.assertEqual(self.a.more(dict(again=True)), f"{name} says: Tests passed.")

    def test_missed_answer_uses_spoken_label(self):
        prompt = dict(self.card("Draft the synthetic brief"), _binding=("test",))
        self.a._omp_prompt_chat = self.a.digest_identity(prompt)
        for row, speaker in (
                (prompt, "OMP"),
                (self.card(), "OMP"),
                (self.card("Work"), "OMP in Work"),
                (self.card("Build password=FictionalCanary"), "OMP"),
                (self.apps["hermes"].row(title=r"C:\Synthetic\Work"), "Hermes"),
                (self.apps["t3"].row(title="Build password=FictionalCanary"), "T3 Code")):
            with self.subTest(app=row["app"], title=row["title"]):
                self.a.answers.clear()
                if row["app"] == "omp":
                    self.apps["omp"].chats = [row]
                self.a.arrived(row, "Tests passed.", "Tests passed.", defer=True)
                expected = f"{speaker} answered: Tests passed."
                self.assertIn(expected, self.a.missed())
                self.assertEqual(self.a.unheard(), expected)
                self.assertFalse(self.a.missed())

    def test_missed_summary_omits_private_labels(self):
        for row in (self.apps["hermes"].row(title=r"C:\Synthetic\Work"),
                    self.card("Build password=FictionalCanary")):
            if row["app"] == "omp":
                self.apps["omp"].chats = [row]
            self.a.arrived(row, "Tests passed.", "Tests passed.", defer=True)
        self.assertIn("Answers came from Hermes and OMP.", self.a.missed())
        self.assertEqual(self.a.unheard(), "Answers came from Hermes and OMP.")

    def test_path_and_password_titles(self):
        for app, name in (("t3", "T3 Code"), ("hermes", "Hermes")):
            for title in (r"C:\Synthetic\Work", "/tmp/synthetic/work", "Build password=FictionalCanary"):
                with self.subTest(app=app, title=title):
                    self.a.answers.clear()
                    self.assertEqual(self.answer(self.apps[app].row(title=title)), f"{name} says: Tests passed.")
                    self.assertEqual(self.a.more(dict(again=True)), f"{name} says: Tests passed.")

    def test_unrelated_speakers(self):
        for app, title in (("t3", "T3 Code Patch"), ("codex", "Billing"), ("claude", "Pricing page")):
            with self.subTest(app=app):
                self.a.answers.clear()
                row = dict(self.apps["t3"].row(title=title), app=app)
                self.assertEqual(self.answer(row), f"{title} says: Tests passed.")
                self.assertEqual(self.a.more(dict(again=True)), f"{title} says: Tests passed.")

    def test_missed_long_answer_advances_cursor_and_told_time(self):
        import time
        row = self.apps["t3"].row(title="Build")
        body = " ".join(f"item{i}" for i in range(60)) + ". Final verdict."
        self.a.arrived(row, body, "", defer=True)
        ans = self.a.answers[("t3", row["id"])]
        ans["told"] = time.time() - 600
        report = self.a.unheard()
        self.assertIn("There is more.", report)
        self.assertGreater(ans["pos"], 0)
        rest_step = self.a.told_back("read the rest")
        self.assertIsNotNone(rest_step)
        self.assertEqual(rest_step["act"], "more")
        rest_text = self.a.more(rest_step)
        self.assertNotIn("item0 item1", rest_text)
        self.assertIn("Final verdict.", rest_text)


if __name__ == "__main__":
    unittest.main()
