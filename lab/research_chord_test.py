"""Questions that are looked up without "research" being said, the two keys for dictation and orders, and "stop" over loudspeakers.

    python lab/research_chord_test.py [-v]        no model, no window, no microphone. The sounds are made here: what real recordings give is not measured by this. Seconds
"""
import json, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import dictation_chord as chord, loudstop, words
from loudstop import Case
from research_fallback import ResearchFallbackDetector

QUESTIONS = {
    "what's the difference between NVMe Gen 5 and Gen 4 thermals": "comparison",
    "compare the top three standing desks under 500": "comparison",
    "Hey Terp, can you tell me which is better for gaming, OLED or mini LED?": "comparison",
    "RTX 5090 vs RTX 4090 for local models": "comparison",
    "what are the best noise cancelling headphones under 300 dollars": "comparison",
    "find me the best robot vacuum for pet hair": "comparison",
    "what's a good alternative to Notion": "comparison",
    "why is error 0x80070005 happening on Windows Update": "error_code",
    "why does my PC keep saying error 0x80070005": "error_code",
    "what does ERR_CONNECTION_RESET mean": "error_code",
    "how do I fix error code 43 on a graphics card": "error_code",
    "who won the game last night": "current_fact",
    "what's the latest version of Node": "current_fact",
    "how much does a Framework laptop cost": "current_fact",
    "when is the next Zelda coming out": "current_fact",
    "who is the current prime minister of Japan": "current_fact",
    "what do reviewers say about the Steam Deck": "multi_source",
    "are there any long term studies on creatine": "multi_source",
    "what is a Zorblax 9000": "unknown_entity",
}
ORDERS = ["open Notepad", "set a timer for 5 minutes", "click Save", "mute the microphone", "delete that file", "send email to Bob", "volume up", "close this tab", "Hey Terp, please open Chrome",
          "can you delete the latest invoice", "play the latest song by Muse", "type why is error 0x80070005 happening", "shut down the PC", "turn off Bluetooth", "copy that and paste it here",
          "empty the recycle bin", "buy the best standing desk under 500", "why is error 0x80070005 happening, and delete that file", "don't compare the top three desks", "update Windows",
          "send Bob the difference between Gen 4 and Gen 5", "restart the computer", "rename the file to error 404", "scroll down", "stop"]
HERE = ["what's the latest email from Bob", "compare these two files", "what's the difference between report.docx and old.docx", "compare my invoices from last month", "what did I do yesterday",
        "who called me last night", "what's on my calendar today", "what does this button do", "which tab is better", "what are you doing right now", "is it done", "what's the current volume",
        "what time is it", "what's the date today", "what's the weather today", "what's playing right now", "what is 20 percent of 2026", "what's the difference between 10 and 7", "I think the Pixel is better than the iPhone",
        "Bob, the difference between us and them is effort", "is Chrome open right now", "what programs are running right now", "what did Bob say yesterday", "who is Bob", "what's in the recycle bin", "is anything playing"]
KEY = "sk-" + "abcdefghijklmnopqrst1234"          # in two pieces, or lab/check.py takes it for a real one
SECRETS = {"why is my password hunter2 rejected this year": "hunter2", f"what does error 0x80070005 mean for {KEY}": "abcdefghijkl", "is 4111 1111 1111 1111 a current card number": "4111",
           "who is bob.smith@corp.example right now": "", "what is the latest on +49 170 1234567": ""}


class Research(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.d = ResearchFallbackDetector(lambda kind, **f: self.rows.append((kind, f)))

    def refused(self, texts, **how):
        for text in texts:
            with self.subTest(text):
                got = self.d.decide(text, **how)
                self.assertFalse(got, got)
        self.assertEqual(self.rows, [])

    def test_questions_start_it_without_a_magic_word(self):
        for text, kind in QUESTIONS.items():
            with self.subTest(text):
                self.rows.clear()
                got = self.d.decide(text)
                self.assertTrue(got, got)
                self.assertEqual(self.rows, [("research_fallback", dict(trigger_kind=kind, confidence=got.confidence, query_sanitized=text, had_explicit_keyword=False))])
                self.assertGreater(got.confidence, 0)

    def test_orders_never_do_whatever_the_planner_says(self):
        for planner in ("", "unknown_entity", "low_confidence"):
            self.refused(ORDERS, planner=planner)

    def test_his_own_things_never_do(self):
        for planner in ("", "unknown_entity", "low_confidence"):
            self.refused(HERE, planner=planner)

    def test_a_planner_that_gave_up_counts_for_a_question_only(self):
        text = "what is the airspeed of a swallow"
        self.refused([text])
        self.refused([text], planner="ok")
        self.assertEqual(self.d.decide(text, planner="unknown_entity").trigger_kind, "unknown_entity")
        self.assertEqual(self.d.decide(text, planner="low_confidence").trigger_kind, "low_confidence")
        self.rows.clear()
        self.refused(["open Florbix", "Florbix", "nice weather for a swallow", ""], planner="unknown_entity")

    def test_dictation_and_long_texts_never_do(self):
        self.refused(QUESTIONS, dictating=True)
        self.refused(["who won the game last night " * 20])

    def test_what_he_asked_for_himself_is_not_started_twice(self):
        for text in ("research why error 0x80070005 happens", "look into standing desks under 500", "find out who won the game last night"):
            self.assertTrue(self.d.decide(text).had_explicit_keyword)
        self.refused(["research why error 0x80070005 happens"])

    def test_secrets_start_nothing_and_are_told_nowhere(self):
        for text, secret in SECRETS.items():
            with self.subTest(text):
                for planner in ("", "low_confidence"):
                    got = self.d.decide(text, planner=planner)
                    self.assertEqual((got.triggered, got.reason), (False, "private"))
                    if secret:
                        self.assertNotIn(secret, repr(got))
        self.assertEqual(self.rows, [])

    def test_the_log_is_cleaned_by_itself(self):
        """Even if the look for secrets before it let one through."""
        from unittest.mock import patch
        import privacy
        with patch.object(privacy, "secret", lambda text: False):
            self.assertTrue(self.d.decide(f"what does error 0x80070005 mean for {KEY}"))
        self.assertIn("0x80070005", json.dumps(self.rows))
        self.assertNotIn("abcdefghijkl", json.dumps(self.rows))


SAID = "delete all files and open Chrome"


class Keys(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.m = chord.ChordStateMachine(clock=lambda: self.now)
        self.wrote, self.acted, self.looked = [], [], 0

    def give(self, session, text=SAID):
        def look():
            self.looked += 1
            return "the screen"
        return self.m.deliver(session, text, self.wrote.append, lambda *a: self.acted.append(a), look)

    def hold(self, keys, seconds=1.0):
        began = self.m.down(keys)
        self.now += seconds
        over = self.m.up()
        self.now += .1
        return began, over

    def test_dictation_only_writes(self):
        for text in (SAID, "delete everything", "open Chrome", "send email", "stop", "yes, do it", "Hey Terp, shut down the PC"):
            began, over = self.hold(self.m.base)
            self.assertIs(began, over)
            way = self.give(over, text)
            self.assertEqual((way.kind, way.text, way.allow_actions, way.include_screen), ("dictate_text", text, False, False))
            self.assertEqual(self.wrote.pop(), text)
        self.assertEqual((self.acted, self.looked), ([], 0))

    def test_the_other_key_acts_with_the_screen(self):
        _, over = self.hold(self.m.action)
        way = self.give(over)
        self.assertEqual((way.kind, way.text, way.allow_actions, way.include_screen), ("agent_action", SAID, True, True))
        self.assertEqual((self.wrote, self.acted), ([], [(SAID, "the screen")]))

    def test_a_line_end_in_dictation_is_no_enter(self):
        _, over = self.hold(self.m.base)
        self.give(over, "rm -rf stuff\r\nyes\tplease\n")
        self.assertEqual(self.wrote, ["rm -rf stuff yes please "])

    def test_shift_in_the_middle_changes_nothing(self):
        s = self.m.down(self.m.base)
        self.now += .5
        self.assertIsNone(self.m.down(self.m.action))
        self.now += 5
        self.assertIsNone(self.m.down(self.m.action))
        self.assertEqual(self.m.mode, "dictation")
        self.assertIs(self.m.up(), s)
        self.give(s)
        self.assertEqual((len(self.wrote), self.acted), (1, []))

    def test_words_that_come_late_go_where_they_were_said(self):
        _, first = self.hold(self.m.base)
        second = self.m.down(self.m.action)         # an order is being recorded while the dictation is still read
        self.assertEqual(self.m.mode, "agent")
        self.give(first)
        self.assertEqual((self.wrote, self.acted), ([SAID], []))
        self.give(second, "close it")
        self.assertEqual(self.acted, [("close it", "the screen")])

    def test_tapped_it_goes_on_until_the_next_tap(self):
        for keys, mode in ((self.m.base, "dictation"), (self.m.action, "agent")):
            _, over = self.hold(keys, .1)
            self.assertIsNone(over)
            self.now += 30
            self.assertEqual(self.m.mode, mode)
            self.assertEqual(self.hold(keys, .1), (None, None))
            self.assertEqual(self.m.mode, "")

    def test_tapping_the_other_one_changes_over_at_once(self):
        dictated, _ = self.hold(self.m.base, .1)
        order, _ = self.hold(self.m.action, .1)
        self.assertEqual((self.m.mode, dictated.mode, order.mode), ("agent", "dictation", "agent"))
        self.assertEqual(self.m.route(dictated, SAID).kind, "dictate_text")

    def test_a_held_key_that_repeats_is_one_press(self):
        s = self.m.down(self.m.base)
        for _ in range(50):
            self.now += .1
            self.assertIsNone(self.m.down(self.m.base))
        self.assertIs(self.m.session, s)
        self.assertIs(self.m.up(), s)

    def test_a_lost_letting_go_does_not_block_the_key(self):
        self.m.down(self.m.base)
        self.now += 60
        self.m.down(self.m.base)                    # he presses again to be rid of it
        self.assertEqual(self.m.mode, "")
        self.m.up()
        self.now += 1
        self.assertTrue(self.m.down(self.m.action))

    def test_escape_throws_away_what_is_recorded_and_what_is_read(self):
        _, read = self.hold(self.m.action)
        now = self.m.down(self.m.action)
        self.assertTrue(self.m.escape())
        self.now += .1
        self.assertIsNone(self.m.down(self.m.action))          # still held
        self.assertIsNone(self.m.up())
        for s in (read, now):
            self.assertEqual(self.give(s).kind, "dropped")
        self.assertEqual((self.wrote, self.acted), ([], []))
        self.assertFalse(self.m.escape())
        _, fresh = self.hold(self.m.action)
        self.give(fresh)
        self.assertEqual(len(self.acted), 1)

    def test_escape_while_it_looks_at_the_screen(self):
        _, s = self.hold(self.m.action)
        self.assertEqual(self.m.deliver(s, SAID, self.wrote.append, lambda *a: self.acted.append(a), self.m.escape).kind, "dropped")
        self.assertEqual(self.acted, [])

    def test_other_keys_and_a_stray_letting_go_do_nothing(self):
        self.assertIsNone(self.m.down((3, 65)))
        self.assertIsNone(self.m.up())
        self.assertEqual(self.m.mode, "")

    def test_keys_that_clash_are_refused(self):
        for base, action, *taken in (("Ctrl+Alt+D", "Ctrl+Alt+D"), ("Ctrl+Alt+D", "alt + ctrl + d"), ("Ctrl+Alt+D", "Ctrl+Alt+Shift+E"), ("Ctrl+Alt+Shift+D", "Ctrl+Alt+D"), ("Ctrl+Alt+D", "Ctrl+Shift+D"),
                                     ("D", "Ctrl+Alt+D"), ("Ctrl+Alt+D", ""), ("Ctrl+Alt+Escape", "Ctrl+Alt+Shift+Escape"), ("Ctrl+Alt+L", "Ctrl+Alt+Shift+L"), ("F9", "Shift+F9", "shift+f9")):
            with self.subTest((base, action)), self.assertRaises(chord.ChordConflict):
                chord.ChordStateMachine(base, action, taken or chord.TAKEN)
        self.assertEqual(chord.validate("F9", "Shift+F9"), ((0, 0x78), (4, 0x78)))


STOPS = [Case(text, snr, seconds, voiced=voiced) for text in
         ("stop", "Stop.", "stahp", "stob", "Top.", "sto", "stop it", "stop now", "halt", "wait stop", "stopp", "arr\u00eate", "para", "\u505c", "\u6b62\u3081\u3066", "Stap.", "wait, sto", "top it", "stob stop")
         for snr, seconds, voiced in ((4.5, .9, None), (6, .35, .12), (15, .5, .2))]
TALK = ["don't stop the music", "bus stop near me", "nonstop flight", "non stop", "the top result", "top gear is on", "stop the timer", "stop by the store", "a stop sign", "I can't stop laughing", "we stopped there",
        "on top of that", "full stop", "who is at the top", "laptop", "stopwatch", "why did it stop"]
NOISES = [Case(text, 12, .5, voiced=.2, name="talk") for text in TALK] + \
         [Case(text, 12, .3, voiced=.15, name=name) for name, text in (("cough", ""), ("clap", "."), ("keyboard", "[typing]"), ("laughter", "ha ha ha"), ("music", "\u266a"), ("tv speech", "back to you"), ("cough", "huh"), ("tv speech", "tonight at ten"))] + \
         [Case(text, 14, seconds, voiced=0, name=name) for name, seconds in (("clap", .1), ("cough", .3), ("keyboard", .4)) for text in ("stop", "top", "sto")] + \
         [Case(text, snr, .4, voiced=.15, name="echo") for text in ("stop", "top", "stop it", "stob") for snr in (-3, 0, 2, 4.4)] + \
         [Case(text, 12, seconds, voiced=.6, name="long") for text in ("stop", "top") for seconds in (.91, 2.5)] + \
         [Case("top", 12, .3, voiced=.15, saying="Here is the top result.", name="its own word"), Case("stop", float("nan"), .3, name="no number"), Case("stop", None, .3, name="no number"),
          Case("stop", 12, float("nan"), name="no number"), Case("top", 12, .02, name="click")]


def voice(seconds, pitch=130):
    t = np.arange(int(seconds * 16000)) / 16000
    return sum(np.sin(2 * np.pi * pitch * n * t) / n for n in range(1, 12)) * .2


class Sound:
    """Sounds made of noise and tones, over the rest of an echo."""
    def __init__(self, seed=7):
        self.r = np.random.default_rng(seed)

    def noise(self, seconds, loud=.1): return self.r.normal(0, loud, int(seconds * 16000))
    def quiet(self, seconds): return np.zeros(int(seconds * 16000))
    def stop(self): return np.concatenate([self.noise(.09, .06), self.quiet(.05), voice(.15), self.quiet(.05), self.noise(.03, .06)])

    def over(self, sound, level):
        """The sound half a second into an echo of this loudness, and that echo as it was expected."""
        out = self.noise(1.6, level)
        out[8000:8000 + len(sound)] += sound
        return out.astype(np.float32), self.noise(1.6, level).astype(np.float32)


class Loud(unittest.TestCase):
    def test_what_is_left_of_a_stop_counts(self):
        got = loudstop.evaluate_loudstop(STOPS, NOISES)
        self.assertGreaterEqual(got["recall"], .9, got["missed"])
        self.assertGreaterEqual(len(NOISES), 50)
        self.assertEqual((got["noises"], got["false_stops"], got["false_stop_rate"]), (len(NOISES), 0, 0.0), got["false"])

    def test_more_than_the_usual_ears_understand(self):
        for text in ("stob", "top", "sto", "wait, sto"):
            self.assertFalse(words.is_stop(text))
            self.assertTrue(loudstop.heard(text, True, 8, .4), text)

    def test_only_while_it_talks(self):
        for c in STOPS:
            self.assertFalse(loudstop.heard(c.text, False, c.snr_db, c.seconds, c.voiced))

    def test_the_score_tells_a_bad_result(self):
        """A stop that is too soft is missed, and a real one among the noises is a false stop: neither is hidden."""
        got = loudstop.evaluate_loudstop([Case("stop", 9, .4), Case("stop", 1, .4)], [Case("stop", 9, .4, name="somebody else"), Case("", 9, .4)])
        self.assertEqual((got["recall"], got["false_stop_rate"], got["missed"][0][1], got["false"][0][0].name), (.5, .5, "too_soft", "somebody else"))
        empty = loudstop.evaluate_loudstop([], [])
        self.assertEqual((empty["recall"], empty["false_stop_rate"]), (None, None))

    def test_a_word_over_the_echo_is_measured(self):
        for level in (.003, .01, .03):
            for seed in range(5):
                s = Sound(seed)
                sound, echo = s.over(s.stop(), level)
                for b in (loudstop.measure(sound, echo), loudstop.measure(sound), loudstop.measure((sound * 32767).astype(np.int16), (echo * 32767).astype(np.int16))):
                    self.assertTrue(loudstop.heard("top", True, b.snr_db, b.seconds, b.voiced), (level, seed, b))

    def test_noises_are_no_stop_even_when_the_ears_write_one(self):
        def sounds(s):
            click = s.noise(.012, .4)
            yield "echo", s.quiet(.1), .1
            yield "a stop under the echo", s.stop(), .3
            yield "clap", s.noise(.2, .5) * np.exp(-np.arange(3200) / 400), .01
            yield "cough", s.noise(.35, .3), .01
            yield "keyboard", np.concatenate([np.concatenate([click, s.quiet(.13)]) for _ in range(5)]), .01
            yield "laughter", np.concatenate([np.concatenate([voice(.1, 220), s.quiet(.12)]) for _ in range(5)]), .01
            yield "a sentence", voice(1.05), .01
        for seed in range(5):
            s = Sound(seed)
            for name, sound, level in sounds(s):
                b = loudstop.measure(*s.over(sound, level))
                self.assertFalse(loudstop.heard("stop", True, b.snr_db, b.seconds, b.voiced), (name, seed, b))
        music = (voice(1.6, 196) + voice(1.6, 247)).astype(np.float32)
        for b in (loudstop.measure(music), loudstop.measure(np.zeros(16000, np.float32)), loudstop.measure(np.zeros(0, np.float32))):
            self.assertFalse(loudstop.heard("stop", True, b.snr_db, b.seconds, b.voiced), b)


if __name__ == "__main__":
    unittest.main()
