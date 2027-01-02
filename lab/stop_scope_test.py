"""Stops choose an operation, never a sentence from a corpus. No windows or audio."""
from pathlib import Path
import sys
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent / "voice")]
import threading
import time
import unittest
import words
import tongue
from types import SimpleNamespace as Fake


def session(work=""):
    from rules import fresh
    s = fresh()
    s.alone = True
    s.voice.hush = lambda: False
    s.speak = s.told.append
    s.active = work
    s.later = lambda _: None
    s.played = s.doubtful = lambda *a, **k: False
    s.host.stop = lambda **k: None
    s.speaking, s.saying, s.stilled, s.cut = False, "", -9, -9
    s.ears.peak = s.near = .08
    s.terppilot.gone = lambda: False
    s.ringing, s.wake, s.spoken_at, s.timers = False, None, None, None
    return s


class Stops(unittest.TestCase):
    def tearDown(self):
        tongue.use("en")

    def test_idle_stop_it_belongs_to_the_foreground_once(self):
        from app import Errand
        s = session()
        began = time.perf_counter()
        s.settled("Stop it.", began, preview=True)
        self.assertTrue(s.jobs.empty())
        s.settled("Stop it.", began)
        self.assertEqual(s.jobs.get_nowait()[1], "Stop it.")
        s.settled("Stop it.", began)
        self.assertTrue(s.jobs.empty())
        self.assertFalse(s.stop_front("Stop it and close the terminal", time.perf_counter()))
        t = session()
        with t.looking_at("stop it") as turn:
            request = t.typed("stop it", turn, None, t.epoch, None)
        self.assertIsInstance(request, Errand)
        self.assertTrue(request.here)
        self.assertEqual(request.asks[0], "stop it")
        active = session("transcribe my video")
        self.assertFalse(active.stop_front("stop it", time.perf_counter()))
        self.assertTrue(active.jobs.empty())

    def test_named_work_and_other_work(self):
        for text, work in (("Cancel the print job.", "print the document"),
                           ("Put a stop to the backup.", "back up the folder"),
                           ("Stop the typing run.", "type the letter"),
                           ("Stop the amber export.", "export the amber report"),
                           ("Stop Chrome from downloading.", "download the file in Chrome"),
                           ("No, no — stop the scroll, not the download.", "scroll down the page")):
            with self.subTest(text=text):
                self.assertEqual(words.called_off(text, work), "")
                self.assertIsNone(words.called_off(text, "play the music"))
        self.assertIsNone(words.called_off("Stop reading.", "write a letter"))
        self.assertEqual(words.called_off("Stop clicking.", "send a message to Codex"), "")         # hands do every job, so that means all of it
        self.assertIsNone(words.called_off("Stop typing, don't stop playback.", "play a video"))

    def test_addon_stop_keeps_its_owner(self):
        from unittest.mock import patch
        import door
        # A part recognizes its own command without doing the step here.
        for text in ("Stop noticing", "Stop waiting for my agents", "Stop reading chat",
                     "Stop Discord from starting with Windows", "Stop listening to this PC",
                     "Stop saying every step"):
            s = session("a long job")
            asked = []
            s.host.addons["part"] = Fake(quick=lambda text, window: asked.append(text) or dict(do="part", act="stop"))
            self.assertIsNone(s.called_off(text, time.perf_counter()), text)
            self.assertTrue(asked, text)
            self.assertFalse(s.terppilot.halted, text)
            self.assertFalse(s.told, text)
        # A known matching live job still stops immediately; an unrelated
        # add-on recognizing the words must not steal that cancellation.
        s = session("download the file")
        s.host.addons["part"] = Fake(quick=lambda *a: dict(do="part", act="stop"))
        self.assertEqual(s.called_off("Stop the download", time.perf_counter()), "")
        self.assertTrue(s.terppilot.halted)
        s = session()
        s.host.addons["agents"] = Fake(cancellable=lambda: False, stop_notice=lambda: "", stop=lambda: None)
        with patch.object(door, "stumbled", side_effect=AssertionError("missing agent method")):
            self.assertEqual(s.called_off("Stop the agents", time.perf_counter()), "")
        self.assertFalse(s.terppilot.halted)

    def test_each_full_language(self):
        pairs = dict(en=("Stop the download.", "download the file"),
                     de=("Brich den Download ab.", "lade die Datei herunter"),
                     es=("Para la descarga.", "descarga el archivo"),
                     fr=("Arrête le téléchargement.", "télécharge le fichier"),
                     pt=("Para o download.", "baixe o arquivo"),
                     it=("Ferma il download.", "scarica il file"))
        for lang, (text, work) in pairs.items():
            tongue.use(lang)
            with self.subTest(lang=lang):
                self.assertEqual(words.called_off(text, work), "")
                self.assertIsNone(words.called_off(text, "play music"))

    def test_no_is_not_lost_behind_a_question_mark(self):
        for text in ("Please, no?", "Wait, don't send it?", "Are you sure? No!", "I'm serious, don't send it?", "No, why would you send it?"):
            with self.subTest(text=text):
                self.assertIs(words.verdict(text), False)
        for text in ("Why did you stop?", "Unrelated, but what time is it?", "Before I forget, what's 12 times 12?", "Should I cancel the download?"):
            with self.subTest(text=text):
                self.assertIsNone(words.verdict(text))
                self.assertIsNone(words.called_off(text, "download the file"))

    def test_polite_requests_and_informational_questions(self):
        samples = {
            "en": (("Can you stop?", "Could you please stop that?", "Will you stop already?", "Would you mind stopping?"),
                   ("When does it stop?", "Did it stop?", "Why did you stop?", "How do I stop the recording?", "What happens if I stop?")),
            "de": (("Kannst du aufhören?", "Könntest du bitte stoppen?"),
                   ("Wann hört es auf?", "Hat es aufgehört?", "Warum hast du aufgehört?", "Wie stoppe ich die Aufnahme?", "Was passiert, wenn ich stoppe?")),
            "es": (("¿Puedes parar?", "¿Podrías por favor parar?"),
                   ("¿Cuándo se detiene?", "¿Se detuvo?", "¿Por qué paraste?", "¿Cómo paro la grabación?", "¿Qué pasa si paro?")),
            "fr": (("Tu peux arrêter ?", "Pourrais-tu arrêter, s'il te plaît ?"),
                   ("Quand est-ce que ça s'arrête ?", "Est-ce arrêté ?", "Pourquoi as-tu arrêté ?", "Comment arrêter l'enregistrement ?", "Que se passe-t-il si j'arrête ?")),
            "pt": (("Pode parar?", "Poderia por favor parar?"),
                   ("Quando para?", "Já parou?", "Por que você parou?", "Como paro a gravação?", "O que acontece se eu parar?")),
            "it": (("Puoi fermarti?", "Potresti fermarti per favore?"),
                   ("Quando si ferma?", "Si è fermato?", "Perché ti sei fermato?", "Come fermo la registrazione?", "Cosa succede se mi fermo?")),
        }
        for lang, (requests, questions) in samples.items():
            tongue.use(lang)
            for text in requests:
                with self.subTest(lang=lang, request=text):
                    self.assertEqual(words.called_off(text, "download the file"), "")
                    s = session("download the file")
                    s.called_off(text, time.perf_counter())
                    self.assertTrue(s.terppilot.halted)
            for text in questions:
                with self.subTest(lang=lang, question=text):
                    self.assertIsNone(words.called_off(text, "download the file"))
                    self.assertIsNone(session().verdict(dict(what='Press "Send"'), text))

    def test_card_scope(self):
        from rules import fresh
        s = fresh()
        for label in ('Press "Send"', 'Press "Pay"', 'Press "Delete"'):
            p = dict(what=label, card={})
            for text in ("Stop it.", "Stop the thing.", "No, stop the timer."):
                with self.subTest(label=label, text=text):
                    self.assertIs(s.verdict(p, text), False)
            self.assertIsNone(s.verdict(p, "Cancel the timer."))
            self.assertIsNone(s.verdict(p, "Why did you cancel the timer?"))
        self.assertIs(s.verdict(dict(what='Press "Send"'), "Cancel the send."), False)
        self.assertIsNone(s.verdict(dict(what='Press "Send"'), "Forget the last ten minutes."))
        self.assertIs(s.verdict(dict(what='Press "Send"'), "Hold on, don't delete it."), False)

    def test_foreign_refusal_and_protected_object(self):
        samples = (
            ("de", "Nein, warum?", "Nicht die Musik stoppen — nur den Timer."),
            ("es", "No, ¿por qué?", "No pares la música, para el temporizador."),
            ("fr", "Non, pourquoi ?", "N'arrête pas la musique, arrête le minuteur."),
            ("pt", "Não, por quê?", "Só o backup, não o download."),
            ("it", "No, perché?", "Solo il backup, non il download."),
        )
        for lang, no, protected in samples:
            tongue.use(lang)
            with self.subTest(lang=lang):
                s = session()
                self.assertIs(words.verdict(no), False)
                self.assertIsNone(s.verdict(dict(what='Press "Send"'), protected))

    def test_plain_stop_modes_and_wake_phrase(self):
        for mode in ("", "dictate", "count", "hold"):
            for text in ("Stop.", "Hey TerpPilot, stop."):
                with self.subTest(mode=mode, text=text):
                    s = session("download the file")
                    s.mode = mode
                    stopped = []
                    s.dictation = Fake(on=mode == "dictate", model=None, drop=lambda: stopped.append("dictation"),
                                       add=lambda _: self.fail("A stop was dictated"))
                    now = time.perf_counter()
                    s.takes_turn(text, now - .1, now)
                    self.assertTrue(s.terppilot.halted)
                    self.assertTrue(s.terppilot.clear.is_set())
                    self.assertIn("dictation", stopped)

    def test_stop_before_job_dequeues_and_twice(self):
        s = session()
        s.jobs.put((s.epoch, "download the file", [], None))
        began = time.perf_counter()
        s.called_off("Stop.", began)
        self.assertNotEqual(s.epoch, 1)
        self.assertTrue(s.terppilot.halted)
        s.called_off("Stop.", time.perf_counter())
        self.assertTrue(s.terppilot.halted)
        self.assertEqual(s.jobs.queue[0][0], 1)  # its lease can never become current again

    def test_named_stop_late_listener_cannot_cancel_new_job(self):
        s = session("download the file")
        began = time.perf_counter()
        self.assertEqual(s.called_off("Stop the download.", began), "")
        self.assertTrue(s.terppilot.halted)
        s.active = "download another file"
        s.terppilot.halted = False
        epoch = s.epoch
        self.assertEqual(s.called_off("Stop the download.", began), "")
        self.assertEqual(s.epoch, epoch)
        self.assertFalse(s.terppilot.halted)
        s.called_off("Stop the download.", time.perf_counter())
        self.assertTrue(s.terppilot.halted)

    def test_named_channels_spare_other_work(self):
        s = session("download the file")
        s.speaking = True
        quiet = []
        s.voice.hush = lambda: quiet.append(True)
        self.assertEqual(s.called_off("Stop reading.", time.perf_counter()), "")
        self.assertEqual(quiet, [True])
        self.assertFalse(s.terppilot.halted)
        s.speaking = False
        s.called_off("Cancel the timer.", time.perf_counter())
        self.assertFalse(s.terppilot.halted)
        self.assertIn("No matching", s.told[-1])

    def test_quiet_and_goodbye_leave_the_job_and_the_card(self):
        """"Stop talking" is about its voice and "stop listening" about its ears: the job goes on, and an open card is neither a yes nor gone."""
        for card in (False, True):
            for text, what in (("Stop talking.", "hush"), ("Hey TerpPilot, stop talking.", "hush"), ("Stop listening.", "goodbye")):
                with self.subTest(text=text, card=card):
                    s, came = session("download the file"), []
                    s.set_mode = lambda to, *a, **k: came.append(to)
                    s.goodbye = lambda *a, **k: came.append("goodbye")
                    if card:
                        s.pending = p = dict(what='Press "Send"', done=threading.Event(), card={}, yes=False)
                    now = time.perf_counter()
                    s.takes_turn(text, now - .1, now)
                    self.assertEqual(came, [what])
                    self.assertFalse(s.terppilot.halted)
                    self.assertFalse(s.told)
                    if card:
                        self.assertIs(s.pending, p)
                        self.assertFalse(p["yes"])

    def test_active_task_and_unrelated_approval(self):
        s = session("download the file")
        s.pending = p = dict(what='Press "Send"', done=threading.Event(), card={})
        s.called_off("Stop the download.", time.perf_counter())
        self.assertTrue(s.terppilot.halted)
        self.assertFalse(p["done"].is_set())
        self.assertFalse(p.get("stopped"), "an unrelated card must remain usable for a fresh reading")

    def test_motion_stops_before_agent_bookkeeping(self):
        from unittest.mock import patch
        import app
        s = session("download the file")
        moving = dict(scroll=True, held=True, glide=True, dictation=True)
        s.terppilot.roll.stop = lambda: moving.update(scroll=False)
        s.dictation.drop = lambda: moving.update(dictation=False)
        observed = []
        s.host.addons["agents"] = Fake(stop=lambda: observed.append(dict(moving)))
        with patch.object(app.held, "let_go", side_effect=lambda: moving.update(held=False)), patch.object(app.glide, "let_go", side_effect=lambda: moving.update(glide=False)):
            s.stop(everybody=True)
        self.assertEqual(observed, [dict.fromkeys(moving, False)])

    def beside(self, work="", **kw):
        """A session with a teammate at work beside the PC and an answer of his agents that is waited for. What is left of both after a stop is in `on`."""
        import app
        s, on = session(work), {"mate", "agents"}
        s.epoch, on_stop = 1, lambda **k: on.intersection_update({"agents"} | {a.about["name"] for a in k.get("spare", ())})
        mate = Fake(about=dict(name="mate", may=[]))
        s.host.stop, s.host.busy, s.ringing = on_stop, lambda: "mate" in on, False
        s.host.addons["agents"] = Fake(cancellable=lambda: "agents" in on, letgo=lambda: None, stop=lambda: on.discard("agents"),
            stop_notice=lambda: "I stopped listening for it; Codex may still be working: use Stop in that app." if "agents" in on else "")
        from unittest.mock import patch
        p = patch.object(app.extras, "those", side_effect=lambda host, what: [mate] if what == "busy" and "mate" in on else [])
        p.start()
        self.addCleanup(p.stop)
        for k, v in kw.items():
            setattr(s, k, v)
        return s, on

    def test_plain_stop_ends_what_is_in_front_first(self):
        for way in ("said", "typed"):
            say = lambda s, text: s.called_off(text, time.perf_counter()) if way == "said" else s.written(text)
            for name, work, more in (("a job", "scroll down the page", {}), ("his voice", "", dict(speaking=True)),
                                     ("a card", "", dict(pending=dict(what='Press "Send"', done=threading.Event(), card={}, shown=0.0)))):
                with self.subTest(way=way, name=name):
                    s, on = self.beside(work, **more)
                    say(s, "Stop.")
                    self.assertTrue(s.terppilot.halted)
                    self.assertEqual(on, {"mate", "agents"})
                    self.assertFalse(s.told, "nobody asked for the agents")
                    s.active, s.speaking, s.pending = "", False, None
                    say(s, "Stop.")
                    self.assertFalse(on, "said again right away it ends the helpers as well")
                    self.assertIn("may still be working", " ".join(s.told))
            with self.subTest(way=way, name="nothing in front"):
                s, on = self.beside()
                say(s, "Stop.")
                self.assertFalse(on)
                self.assertIn("may still be working", " ".join(s.told))
            with self.subTest(way=way, name="everything"):
                s, on = self.beside("scroll down the page")
                say(s, "Stop everything.")
                self.assertFalse(on)
                self.assertIn("may still be working", " ".join(s.told))
            with self.subTest(way=way, name="a new job in between"):
                s, on = self.beside("scroll down the page")
                say(s, "Stop.")
                s.active, s.terppilot.halted = "open the shop", False
                say(s, "Stop.")
                self.assertTrue(s.terppilot.halted)
                self.assertEqual(on, {"mate", "agents"})
            with self.subTest(way=way, name="a teammate at his mouse"):
                s, on = self.beside("scroll down the page")
                s.terppilot.beside = {"mate"}
                say(s, "Stop.")
                self.assertEqual(on, {"agents"})

    def test_plain_stop_retires_wait_not_remote_turn(self):
        s = session()
        remote = dict(running=True, listening=True)
        def stop():
            remote["listening"] = False
        s.host.addons["agents"] = Fake(cancellable=lambda: True, stop=stop,
            stop_notice=lambda: "I stopped listening for it; OMP itself is still working: press Escape there.")
        s.called_off("Stop.", time.perf_counter())
        self.assertFalse(remote["listening"])
        self.assertTrue(remote["running"])
        self.assertIn("OMP itself is still working", s.told[-1])

    def test_real_agent_notice_names_external_work(self):
        from agents import Agents
        for app, name, control in (("omp", "OMP", "Escape"), ("t3", "T3 Code", "Stop"), ("hermes", "Hermes", "Hey Hermes, stop")):
            with self.subTest(app=app):
                a = Agents.__new__(Agents)
                a.lock = threading.RLock()
                a.open = {"turn": dict(conv=dict(app=app), gone=threading.Event())}
                notice = a.stop_notice()
                self.assertIn(name, notice)
                self.assertIn("may still be working", notice)
                self.assertIn(control, notice)
                a.open["turn"]["gone"].set()
                self.assertEqual(a.stop_notice(), "")

    def test_words_available_latency(self):
        times = []
        for _ in range(100):
            s = session("download the file")
            began = time.perf_counter()
            s.called_off("Stop.", began)
            times.append((time.perf_counter() - began) * 1000)
            self.assertTrue(s.terppilot.halted)
        self.assertLess(max(times), 50)
        print(f"synthetic words-to-local-stop ms: max={max(times):.3f}, p95={sorted(times)[94]:.3f}, n={len(times)}")


    def test_pointat_slow_mouse_movement_not_idle(self):
        import pointat
        trail = pointat.Trail(lambda: False, lambda: False, lambda x, y: None)
        # Resting at (100, 100) for 11s, then slowly aiming 2px per 30ms tick (67 px/s) to (180, 100)
        for i in range(367):
            trail.path.append((i * 0.03, 100, 100))
        t0 = 11.01
        for step in range(1, 41):
            trail.path.append((t0 + step * 0.03, 100 + step * 2, 100))
        rest = trail.moved(t0 + 40 * 0.03 + 0.5)
        self.assertIsNotNone(rest)
        self.assertLess(rest, 1.0)
        self.assertFalse(pointat.idle("this", rest))
        self.assertFalse(pointat.idle("that", rest, other=True))
        # Pure 2px micro-jitter around (100, 100) for >STILL remains idle
        jitter = pointat.Trail(lambda: False, lambda: False, lambda x, y: None)
        for i in range(400):
            jitter.path.append((i * 0.03, 100 + (i % 2) * 2, 100))
        self.assertTrue(pointat.idle("this", jitter.moved(12.0)))


if __name__ == "__main__":
    unittest.main()
