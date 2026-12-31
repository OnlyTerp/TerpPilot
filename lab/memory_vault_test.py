"""Facts kept across days, each in its scope, and forgotten so that the disk can prove it. Notes into an Obsidian vault, read back. Only invented facts in temporary folders.

    python lab/memory_vault_test.py -v
"""
from here import ROOT
import os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ROOT)
import memory_vault as mv
import pc

DAY, START = 86400, 1_790_000_000
KEY = "sk-" + "proj" + "Zq7" * 8          # in pieces, so that nobody takes it for a real one


class Lab(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup)
        self.dir, self.now = Path(folder.name), START
        self.path = self.dir / "memory" / "vault.json"
        self.vault = self.fresh()

    def fresh(self):
        return mv.MemoryVault(self.path, clock=lambda: self.now)

    def on(self, day, text, scope="global", **more):
        self.now = START + day * DAY
        return self.vault.remember(text, scope=scope, source="user_spoken", **more)

    def texts(self, query="", vault=None, **more):
        return [x["text"] for x in (vault or self.fresh()).recall(query, **more)]

    def disk(self):
        return "".join(p.read_text("utf-8") for p in self.path.parent.iterdir())


class AcrossDays(Lab):
    def test_consolidated_and_read_again_after_a_restart(self):
        first = self.on(0, "The staging server is Heron", "project:alpha")
        again = self.on(3, "the staging server is heron.", "project:alpha")
        other = self.on(4, "The staging server is rebooted on Sundays", "project:alpha")
        late = self.on(30, "The deadline is in March", "project:alpha")
        made = self.vault.consolidate(older_than_days=7)
        self.assertEqual(len(made), 1)
        self.assertCountEqual(made[0]["ids"], [first["id"], again["id"], other["id"]])
        self.assertEqual((made[0]["first_day"], made[0]["last_day"]), (first["day"], other["day"]))
        self.assertEqual(made[0]["text"], f"{again['day']}: the staging server is heron.\n{other['day']}: The staging server is rebooted on Sundays")
        fresh = self.fresh()
        self.assertEqual(fresh.summaries(), made)
        heron, = fresh.recall("which server is heron", scope="project:alpha")[:1]
        self.assertEqual((heron["created_at"], heron["updated_at"], heron["day"]), (START, START + 3 * DAY, again["day"]))
        self.assertEqual([x["id"] for x in heron["from"]], [first["id"], again["id"]])
        self.assertEqual(self.texts("deadline", scope="project:alpha"), ["The deadline is in March"])
        self.assertNotIn(late["id"], made[0]["ids"])

    def test_a_later_run_adds_to_the_same_summary(self):
        self.on(0, "My dog is called Rex"); self.now += 10 * DAY; one, = self.vault.consolidate()
        self.on(11, "My dog is afraid of thunder"); self.now += 10 * DAY; two, = self.vault.consolidate()
        self.assertEqual(one["id"], two["id"])
        self.assertEqual(len(two["ids"]), 2)
        before = self.path.read_bytes()
        self.assertEqual(self.vault.consolidate(), [])
        self.assertEqual(self.path.read_bytes(), before)

    def test_what_differs_in_one_word_is_not_merged(self):
        for text in ("I like cilantro", "I don't like cilantro", "I like cilantro a lot"): self.on(0, text)
        self.now += 10 * DAY; self.vault.consolidate()
        self.assertEqual(len(self.texts("cilantro")), 3)

    def test_scopes_are_consolidated_apart(self):
        self.on(0, "The budget is 500", "project:alpha"); self.on(0, "The budget is 500", "project:beta")
        self.now += 10 * DAY
        self.assertEqual([x["scope"] for x in self.vault.consolidate(scope="project:alpha")], ["project:alpha"])
        self.assertEqual(len(self.vault.consolidate()), 1)
        self.assertEqual(len(self.vault.summaries()), 2)

    def test_ninety_days(self):
        self.on(0, "The gate code word is Lantern"); self.now = START + 90 * DAY
        self.assertEqual(len(self.texts("lantern")), 1)
        self.now += 1
        self.assertEqual(self.texts("lantern"), [])
        self.assertEqual(len(self.texts("lantern", days=None)), 1)


class Scopes(Lab):
    def test_nothing_crosses(self):
        for scope, text in {"project:alpha": "The launch word is Osprey", "project:beta": "The launch is in Oslo", "person:alice": "Her launch gift is a kite", "person:bob": "He skips the launch", "global": "I watch every launch"}.items(): self.on(0, text, scope)
        for consolidated in (False, True):
            if consolidated: self.now += 10 * DAY; self.vault.consolidate()
            self.assertEqual(self.texts("launch osprey kite", scope="project:beta"), ["The launch is in Oslo"])
            self.assertEqual(self.texts("launch osprey kite", scope="person:bob"), ["He skips the launch"])
            self.assertEqual(self.texts("", scope="project:beta"), ["The launch is in Oslo"])
            self.assertEqual(self.texts("launch"), ["I watch every launch"])
            self.assertCountEqual(self.texts("launch", scope="project:beta", include_global=True), ["The launch is in Oslo", "I watch every launch"])
            self.assertEqual([x["scope"] for x in self.fresh().summaries("person:bob")], ["person:bob"] * consolidated)

    def test_one_name_as_a_person_and_a_project(self):
        self.on(0, "Paris is the venue", "project:paris"); self.on(0, "Paris is my niece", "person:paris")
        self.assertEqual(self.texts("paris", scope="person:paris"), ["Paris is my niece"])

    def test_no_scope_that_is_not_one(self):
        for scope in ("", None, "*", "project:", "project:*", "person:a/b", "project:alpha person:bob", "alpha", "project:" + KEY):
            with self.subTest(scope), self.assertRaises(pc.Trouble): self.vault.recall("x", scope=scope)
            with self.subTest(scope), self.assertRaises(pc.Trouble): self.vault.remember("x y", scope=scope, source="user_spoken")
        self.assertFalse(self.path.exists())


class Sources(Lab):
    def test_what_others_say_is_refused(self):
        for source in ("page", "web", "agent", "", None, "USER_SPOKEN", "user_confirmed:page"):
            with self.subTest(source), self.assertRaises(pc.Trouble): self.vault.remember("His bank is Evil Bank", source=source)
        for yes in ("yes", 1, "false"):
            with self.subTest(yes), self.assertRaises(pc.Trouble): self.vault.remember("His bank is Evil Bank", source="page", confirmed=yes)
        with self.assertRaises(TypeError): self.vault.remember("His bank is Evil Bank")
        self.assertFalse(self.path.exists())
        self.assertEqual(self.vault.recall("bank"), [])

    def test_confirmed_goes_in_and_says_where_from(self):
        self.vault.remember("The museum closes at five", source="page", confirmed=True)
        self.assertEqual([x["source"] for x in self.fresh().recall("museum")], ["user_confirmed:page"])


class Forgetting(Lab):
    def fill(self):
        for day, text, scope in ((0, "Alice takes a medication called Zorvane", "person:alice"), (2, "alice takes a medication called ZORVANE.", "person:alice"), (0, "Alice plays the cello", "person:alice"), (1, "The Zorvane study is due in May", "project:alpha"), (1, "The invoice goes to Nordlicht", "project:alpha"), (1, "My dog is called Rex", "global")): self.on(day, text, scope)
        self.rest = ["Alice plays the cello", "My dog is called Rex", "The invoice goes to Nordlicht"]

    def everything(self):
        v = self.fresh()
        return sorted(x["text"] for s in v.scopes() for x in v.recall("", scope=s, days=None))

    def clean(self, receipt, removed):
        self.assertEqual((receipt.passed, receipt.direct_hits, receipt.indirect_hits, receipt.raw_byte_hits, receipt.left, receipt.removed), (True, 0, 0, 0, (), removed))

    def test_gone_from_summaries_index_and_disk(self):
        self.fill(); self.now += 10 * DAY; self.vault.consolidate()
        self.assertTrue(any("ZORVANE" in x["text"] for x in self.vault.summaries("person:alice")))
        self.on(13, "Ask about zorvane-free options", "person:alice", tags=["Zorvane"])
        before = mv.verify_forgotten("Zorvane", self.path)
        self.assertFalse(before.passed)
        self.assertEqual((before.direct_hits, before.raw_byte_hits), (3, 4))
        self.assertGreater(before.indirect_hits, 3)
        self.clean(self.vault.forget("Zorvane"), 3)
        self.clean(mv.verify_forgotten("Zorvane", self.path), 0)
        self.assertNotIn("zorvane", self.disk().lower())
        self.assertNotIn("zorvane", str(self.fresh().index) + str(self.vault.index) + str(self.vault.summaries()))
        self.assertEqual(self.everything(), self.rest)

    def test_another_process_does_not_find_it(self):
        self.fill(); self.vault.forget("zorvane")
        code = "import sys; sys.path.insert(0, sys.argv[1]); import memory_vault as mv; r = mv.verify_forgotten('Zorvane', sys.argv[2]); v = mv.MemoryVault(sys.argv[2]); print(r.passed, len(v.recall('cello', scope='person:alice', days=None)))"
        self.assertEqual(subprocess.run([sys.executable, "-c", code, ROOT, str(self.path)], capture_output=True, text=True, timeout=60).stdout.split(), ["True", "1"])

    def test_only_in_one_scope(self):
        self.fill()
        self.clean(self.vault.forget("Zorvane", scope="person:alice"), 2)
        self.assertEqual(self.texts("zorvane", scope="project:alpha"), ["The Zorvane study is due in May"])
        whole = mv.verify_forgotten("Zorvane", self.path)
        self.assertEqual((whole.passed, whole.direct_hits, whole.raw_byte_hits), (False, 1, 1))

    def test_by_id_with_what_says_the_same(self):
        self.fill(); old = self.vault.recall("zorvane", scope="person:alice")[0]["id"]
        self.now += 10 * DAY; self.vault.consolidate()
        kept = next(x for x in self.vault.recall("zorvane", scope="person:alice"))
        self.assertIn(old, [x["id"] for x in kept["from"]])
        self.assertFalse(mv.verify_forgotten(old, self.path).passed)
        self.clean(self.vault.forget(old), 1)
        self.assertEqual(self.texts("zorvane", scope="person:alice", days=None), [])
        self.assertNotIn(old, self.disk())
        self.assertEqual(self.everything(), sorted([*self.rest, "The Zorvane study is due in May"]))

    def test_a_whole_summary_by_id(self):
        self.fill(); self.now += 10 * DAY
        made = next(x for x in self.vault.consolidate() if x["scope"] == "global")
        self.clean(self.vault.forget(made["id"]), 1)
        self.assertEqual(self.vault.summaries("global"), [])

    def test_ways_of_writing(self):
        for text, term in {"The code name is Blue-Orchid": "blue orchid", "The code name is BlueOrchid": "Blue Orchid", "Call me on (555) 010-4477": "5550104477", "The medication that Dora takes is new": "Dora's medication", "Two batteries are spare": "battery", "The dogs are fed at six": "dog", "The dog is fed at six": "dogs", "The axes are sharp": "axe", "The spare keys are in the shed": "key", "Zoë is my niece": "zoe",
                           "我喜欢喝茶": "茶", "Ich mag Käse": "kase", "I write C++ at night": "C++"}.items():
            with self.subTest(term):
                self.on(0, text); self.on(0, "Vitamin C helps me")
                self.assertFalse(mv.verify_forgotten(term, self.path).passed)
                self.assertTrue(self.vault.forget(term).passed)
                self.assertEqual(set(self.texts()), {"Vitamin C helps me"})

    def test_words_that_only_contain_it_stay(self):
        keep = ["Savannah is my cat", "The cartoon is fun", "The orchid is white"]
        for text in (*keep, "Anna drives a cart"): self.on(0, text)
        for term in ("Anna", "cart", "blue orchid"): self.assertTrue(self.vault.forget(term).passed, term)
        self.assertCountEqual(self.texts(), keep)

    def test_words_the_file_is_built_with(self):
        self.on(0, "The source of the text is a summary"); self.on(0, "I like tea")
        for term in ("source", "text", self.vault.facts[0]["day"], "version"): self.assertTrue(self.vault.forget(term).passed, term)
        self.assertEqual(self.texts(), ["I like tea"])

    def test_a_name_takes_its_scope_with_it(self):
        self.fill(); self.on(3, "Lunch with Alice was fun")
        self.clean(self.vault.forget("Alice"), 4)
        self.assertNotIn("alice", self.disk().lower())
        self.assertEqual(self.fresh().scopes(), ["global", "project:alpha"])

    def test_part_of_a_scopes_name_is_reported_and_not_wiped(self):
        self.on(0, "The deploy is on Friday", "project:launch-site")
        got = self.vault.forget("launch")
        self.assertEqual((got.passed, got.raw_byte_hits, got.left, got.removed), (False, 1, ("vault.json",), 0))
        self.assertEqual(len(self.texts("deploy", scope="project:launch-site")), 1)

    def test_too_small_a_word_wipes_nothing(self):
        self.fill()
        for term in ("", "  ", "the", "a", "?!", None):
            with self.subTest(term), self.assertRaises(pc.Trouble): self.vault.forget(term)
        self.assertEqual(len(self.vault.facts), 6)

    def test_an_open_vault_does_not_bring_it_back(self):
        self.fill(); other = self.fresh()
        self.vault.forget("Zorvane")
        self.assertEqual(other.recall("zorvane", scope="person:alice"), [])
        other.remember("The kite is red", source="user_spoken")
        self.clean(mv.verify_forgotten("Zorvane", self.path), 0)

    def test_leftovers_beside_it_are_found(self):
        self.fill(); self.vault.forget("Zorvane")
        for name in ("vault.json.tmp", "vault.tmp", "vault.json.bak"):
            stray = self.path.with_name(name); stray.write_text('{"text": "Alice takes Zorva', "utf-8")
            self.assertTrue(mv.verify_forgotten("Zorvane", self.path).passed)
            stray.write_text('{"text": "Alice takes Zorvane', "utf-8")
            got = mv.verify_forgotten("Zorvane", self.path)
            self.assertEqual((got.passed, got.direct_hits, got.raw_byte_hits, got.left), (False, 0, 1, (name,)))
            stray.unlink()

    def test_a_save_that_broke_off_is_cleared(self):
        self.fill(); self.path.with_name("vault.json.new").write_text("Alice takes Zorvane", "utf-8")
        self.clean(self.vault.forget("Zorvane"), 3)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["vault.json"])

    def test_a_vault_that_only_pretends(self):
        """The receipt has to come from the disk: here the save says yes and writes nothing."""
        self.fill()
        with patch.object(mv, "keep", lambda *a, **k: None): got = self.vault.forget("Zorvane")
        self.assertEqual((got.passed, got.direct_hits, got.raw_byte_hits), (False, 2, 3))

    def test_no_proof_without_the_file(self):
        self.assertFalse(mv.verify_forgotten("Zorvane", self.dir / "wrong.json").passed)
        self.fill(); self.path.write_text('{"version": 1, "facts": [{"text": "Zorvane"', "utf-8")
        got = mv.verify_forgotten("Zorvane", self.path)
        self.assertEqual((got.passed, got.raw_byte_hits), (False, 1))

    def test_a_failed_save_changes_nothing(self):
        self.fill(); before = self.path.read_bytes()
        with patch.object(Path, "replace", side_effect=OSError(28, "full")), self.assertRaises(pc.Busy): self.vault.forget("Zorvane")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(self.vault.recall("zorvane", scope="person:alice")), 1)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["vault.json"])

    def test_a_damaged_file_is_left_alone(self):
        self.fill(); self.path.write_text("{ not json", "utf-8")
        with self.assertRaises(pc.Trouble): self.on(5, "I like tea")
        with self.assertRaises(pc.Trouble): self.fresh()
        self.assertEqual(self.path.read_text("utf-8"), "{ not json")


class Secrets(Lab):
    def test_taken_out_before_it_is_written(self):
        self.on(0, f"The build uses {KEY} for uploads", tags=[KEY]); self.on(0, "My password is hunter2horse")
        self.now += 10 * DAY; self.vault.consolidate()
        for secret in (KEY, "hunter2horse"): self.assertNotIn(secret, self.disk())
        self.assertEqual(self.texts("build"), [f"The build uses {mv.privacy.GONE} for uploads"])
        with self.assertRaises(pc.Trouble): self.on(0, KEY)

    def test_typed_into_a_password_box_later(self):
        self.on(0, "The cat answers to Marmalade77"); self.now += 10 * DAY
        with patch.object(mv.privacy, "typed", {"Marmalade77"}): self.vault.consolidate()
        self.assertNotIn("Marmalade77", self.disk())


class Obsidian(Lab):
    def setUp(self):
        super().setUp(); self.notes = self.dir / "Vault"; self.notes.mkdir()

    def test_written_and_read_back(self):
        text = "# Plan\n\n- Käse, 茶\r\n- two\n"
        got = mv.write_obsidian_note(self.notes, "Projects/Alpha.md", text)
        self.assertTrue(got.verified); self.assertFalse(got.scrubbed)
        self.assertEqual((self.notes / "Projects/Alpha.md").read_bytes(), text.encode())
        self.assertEqual([p.name for p in (self.notes / "Projects").iterdir()], ["Alpha.md"])

    def test_secrets_stay_out(self):
        got = mv.write_obsidian_note(self.notes, "Keys.md", f"token\n{KEY}\nend")
        self.assertTrue(got.verified and got.scrubbed)
        self.assertEqual(got.path.read_text("utf-8"), f"token\n{mv.privacy.GONE}\nend")

    def test_no_way_out(self):
        for rel in ("../outside.md", "..\\outside.md", "a/../../outside.md", "a/../b.md", str(self.dir / "outside.md"), "/outside.md", "C:outside.md", "note.md:hidden.md", ".obsidian/plugins/x.md", "a/.trash/x.md", "note.txt", "main.js", "", "a//b.md", "CON.md", "x ./b.md", KEY + ".md"):
            with self.subTest(rel), self.assertRaises(pc.Trouble): mv.write_obsidian_note(self.notes, rel, "x")
        self.assertEqual(list(self.notes.iterdir()), [])
        self.assertFalse((self.dir / "outside.md").exists())
        with self.assertRaises(pc.Trouble): mv.write_obsidian_note(self.dir / "none", "a.md", "x")

    @unittest.skipUnless(os.name == "nt", "a junction is a thing of Windows")
    def test_no_way_out_through_a_link(self):
        out = self.dir / "elsewhere"; out.mkdir()
        import _winapi; _winapi.CreateJunction(str(out), str(self.notes / "link"))
        with self.assertRaises(pc.Trouble): mv.write_obsidian_note(self.notes, "link/a.md", "x")
        self.assertEqual(list(out.iterdir()), [])

    def test_his_note_is_not_written_over(self):
        (self.notes / "a.md").write_text("his", "utf-8")
        with self.assertRaises(pc.Trouble): mv.write_obsidian_note(self.notes, "a.md", "mine")
        self.assertEqual((self.notes / "a.md").read_text("utf-8"), "his")
        self.assertTrue(mv.write_obsidian_note(self.notes, "a.md", "mine", overwrite=True).verified)
        self.assertEqual((self.notes / "a.md").read_text("utf-8"), "mine")

    def test_what_arrives_differently_is_not_verified(self):
        real = mv.keep
        def cut(path, raw, **more): real(path, raw[:-1], **more)
        for name, broken in dict(cut=cut, lost=lambda *a, **k: None).items():
            with self.subTest(name), patch.object(mv, "keep", broken):
                got = mv.write_obsidian_note(self.notes, f"{name}.md", "all of it")
                self.assertFalse(got.verified); self.assertTrue(got.reason)

    def test_a_full_disk_is_not_verified(self):
        with patch.object(Path, "replace", side_effect=OSError(28, "full")): got = mv.write_obsidian_note(self.notes, "a.md", "x")
        self.assertEqual((got.verified, got.reason), (False, "the disk is full"))
        self.assertEqual(list(self.notes.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
