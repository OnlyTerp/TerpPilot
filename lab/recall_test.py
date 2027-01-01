"""What he takes back never leaves for Hermes, OMP or T3 Code, and "no, I meant Hermes" moves it.

    python lab/recall_test.py             all of it
    python lab/recall_test.py meaning     which words take a request back
    python lab/recall_test.py session     the real Session and Agents, with a program that is reached slowly or at once
    python lab/recall_test.py senders     the last look in the real senders for the three programs
    python lab/recall_test.py busy        a PC so busy that his words are read and weighed seconds after he said them
    python lab/recall_test.py pieces [K N] a correction in one to three pieces, in six languages; or every N-th of them, from K
    python lab/recall_test.py race [A B]  the same with every step slowed down at random, 320 times, or only the runs from A to B

Made up: the three programs, the sound, the microphone and the clock of his words. Nothing on this PC is opened or sent.
"""
import random, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace as Fake

import rightperson_test as R
import agents, native, tongue
from agent_direct_test import Hub, Local, SCRATCH
from agent_connect.core import ConnectError
try:
    from agent_connect import leaving
except ImportError:                 # the code before this fix: it only asks whether the request was stopped
    leaving = Fake(listen=lambda c: None, last_look=lambda c: c())

check = R.check
native.locked = lambda: False
agents.parts.stays = lambda *a, **k: True
SCRATCH.mkdir(exist_ok=True, parents=True)


class Program(Local):
    """Reached after some seconds, like Hermes, or at once."""
    wait, stopped = 0.0, 0

    def out(self, make, text, cancelled):
        end = time.perf_counter() + self.wait
        while time.perf_counter() < end:
            if cancelled():
                raise ConnectError("Stopped, so nothing was sent.")
            time.sleep(.01)
        leaving.listen(cancelled)
        if leaving.last_look(cancelled):
            raise ConnectError("Stopped, so nothing was sent.")
        return make()

    def new(self, text, *, cancelled, **opts):
        return self.out(lambda: super(Program, self).new(text, cancelled=lambda: False, **opts), text, cancelled)

    def send(self, conv, text, *, cancelled, **opts):
        return self.out(lambda: super(Program, self).send(conv, text, cancelled=lambda: False), text, cancelled)


class Talk:
    def __init__(self, wait=0.0):
        c = self.c = R.Call(("a", "b"), "local", .05)
        s = self.s = c.s
        s.ears.hears_now = lambda: (s.ears.talking, time.perf_counter())
        self.sink, self.said = [], []
        s.voice.say = lambda t, **k: self.said.append(t)
        host = s.host
        host.data = Path(tempfile.mkdtemp(dir=SCRATCH))
        host.log = host.push = host.say = host.know = host.shell = lambda *a, **k: None
        apps = {a: Program(a, self.sink, host.data) for a in ("hermes", "omp", "t3")}
        for a in apps.values():
            a.wait = wait
        self.apps, self.a = apps, agents.Agents(host, Hub(apps))
        self.a.book = lambda *a, **k: Fake(shut=True, end=lambda **kw: None)
        self.a.follow, self.a.seen = lambda *a, **k: None, lambda *a, **k: "landed"
        host.addons = {"agents": self.a}

    def hear(self, text):
        now = time.perf_counter()
        self.s.heard_from = now
        self.s.turn_here(text, now - .4, now)

    def wait(self, most=12, still=1.6):
        """Until nothing has gone on for a while."""
        s, end, calm = self.s, time.perf_counter() + most, time.perf_counter()
        while time.perf_counter() < end and time.perf_counter() - calm < still:
            if s.active or not s.jobs.empty() or s.piece[0] or s.going:
                calm = time.perf_counter()
            time.sleep(.02)
        return self

    def until(self, what, most=8):
        end = time.perf_counter() + most
        while not what() and time.perf_counter() < end:
            time.sleep(.005)

    def apps_got(self):
        return [x[0] for x in self.sink]

    def seen(self):
        return dict(sent=self.sink, brain=self.c.brain.goals, said=self.said)


def talk(first, *then, wait=0.0, gap=.3, left=False, idle=False):
    t = Talk(wait)
    t.hear(first)
    idle or t.until(lambda: t.sink if left else t.s.active)
    for x in then:
        time.sleep(gap)
        t.hear(x)
    return t.wait()


def meaning():
    import recall
    for text in ("No, wait.", "No.", "Wait.", "Hold on.", "No, wait, hold on.", "Don't send it.", "Not yet.", "Actually no.", "Don't send it yet.", "Nein, warte.", "Warte mal.", "Doch nicht.", "Moment.", "Schick es nicht.",
                 "No, espera.", "Espera.", "No lo env\u00edes.", "Non, attends.", "Attends.", "Ne l'envoie pas.", "N\u00e3o, espera.", "N\u00e3o envia.", "No, aspetta.", "Aspetta.", "Non inviarlo."):
        check(recall.meant(text) == "back", f"{text!r} takes it back", recall.meant(text))
    tongue.code = "en"
    for text, app in [("No, I meant Hermes.", "hermes"), ("No, Hermes.", "hermes"), ("I meant OMP.", "omp"), ("To T3 Code instead.", "t3"), ("Not OMP, Hermes.", "hermes"), ("Actually, make that Hermes.", "hermes"), ("Ask Hermes instead.", "hermes"),
                      ("No, tell Hermes to do it.", "hermes")]:
        check(recall.meant(text) == app, f"{text!r} moves it", recall.meant(text))
    for code, texts in dict(de=("Nein, ich meinte Hermes.", "Nein, Hermes.", "Lieber an Hermes."), es=("No, quise decir Hermes.", "No, a Hermes."), fr=("Non, je voulais dire Hermes.", "Non, \u00e0 Hermes."),
                            pt=("N\u00e3o, quis dizer Hermes.", "N\u00e3o, Hermes."), it=("No, intendevo Hermes.", "No, volevo dire Hermes.")).items():
        tongue.code = code
        for text in texts:
            check(recall.meant(text) == "hermes", f"{text!r} moves it", recall.meant(text))
    tongue.code = "en"
    check(recall.meant("No, check the build instead.") == "else", "another task")
    for text, what in [("No, not Hermes, T3 Code.", "t3"), ("No, not Hermes T3 Code.", "t3"), ("Not Hermes. T3 Code.", "t3"), ("Nein, nicht Hermes, sondern OMP.", "omp"), ("No, not Hermes.", "who"), ("No wait, ask OMT instead.", "who")]:
        check(recall.meant(text) == what, f"{text!r}: {what}", recall.meant(text))
    for code, texts in dict(en=("T3 Code, not Hermes.", "No, T3 Code, not Hermes.", "To T3 Code, not to Hermes.", "I said T3 Code.", "No, I said T3 Code.", "I said T3 Code, not Hermes.", "I want T3 Code, not Hermes.", "That was for T3 Code.", "Send it to T3 Code, not Hermes.",
                                "T3 Code instead of Hermes.", "Wrong one, T3 Code.", "Not to Hermes, to T3 Code.", "Actually T3 Code."), de=("Nein, nicht Hermes, T3 Code.", "T3 Code, nicht Hermes.", "Ich sagte T3 Code.", "Ich habe T3 Code gesagt."), es=("No, Hermes no, T3 Code.", "He dicho T3 Code."),
                            fr=("Non, pas Hermes, T3 Code.", "J'ai dit T3 Code."), it=("No, non Hermes, T3 Code.", "Ho detto T3 Code."), pt=("T3 Code, n\u00e3o Hermes.", "Eu disse T3 Code.")).items():
        tongue.code = code
        for text in texts:
            check(recall.meant(text) == "t3", f"{text!r} means T3 Code", recall.meant(text))
    tongue.code = "en"
    for text, what in [("Don't send it to Hermes.", "who"), ("Don\u2019t send that to Hermes.", "who"), ("Dont give it to Hermes.", "who"), ("Don't ask Hermes.", "who"), ("Don't send it to Hermes yet.", "who"), ("Please don't send this to Hermes.", "who"),
                       ("Don't send that to Hermes, send it to OMP.", "omp"), ("Don't use Hermes, use T3 Code.", "t3"), ("Don't send it to OMP, send it to T3 Code.", "t3")]:
        check(recall.meant(text, True, "hermes") == what, f"{text!r}, and Hermes has it: {what}", recall.meant(text, True, "hermes"))
    for text in ("Don't send it to OMP.", "Do not send it to OMP.", "Don't ask Hermes to push.", "Don't send it to Hermes' old address."):
        check(not recall.meant(text, True, "hermes"), f"{text!r} is about the task, and nobody else gets it", recall.meant(text, True, "hermes"))
    for text in ("I don't want it in Hermes.", "I don't want Hermes.", "Don't do it in Hermes.", "Don't wait for Hermes.", "Don't send it to Hermes."):
        check(not recall.meant(text, True, "omp"), f"{text!r}, and OMP has it: Hermes does not get it", recall.meant(text, True, "omp"))
    check((recall.within("Hey Hermes, draft a test plan. Don't send it to Hermes.") or "   ")[2] == "who", "the same in one breath", recall.within("Hey Hermes, draft a test plan. Don't send it to Hermes."))
    for text in ("A T3 Code.", "T3 Code.", "And T3 Code.", "Okay, Hermes.", "Use OMP."):
        check(not recall.meant(text, True, "hermes"), f"{text!r} alone takes nothing back", recall.meant(text, True, "hermes"))
    for text in ("No, I meant on P.", "No, I meant to MP.", "No, I meant O and P.", "I meant her mess.", "No, I said on P."):
        check(recall.meant(text) == "who", f"{text!r}: another app, but which?", recall.meant(text))
    for text in ("No, I meant the settings page.", "No, I meant the whole file.", "I meant Friday."):
        check(recall.meant(text) == "else", f"{text!r} names no app", recall.meant(text))
    for text in ("I said that Hermes is slow.", "Compare Hermes, not OMP.", "I said hello to Hermes.", "Is T3 Code open?", "T3 Code.", "Open T3 Code, not Chrome.", "Close Hermes, not T3 Code.", "Hermes is not OMP."):
        check(not recall.meant(text), f"{text!r} moves nothing", recall.meant(text))
    for text, what in [("Hey Hermes, check the build. No wait, ask OMP instead.", "omp"), ("Hey Hermes, check the build. No wait, ask OMP instead. dead.", "omp"), ("Hey Hermes, check the build. No wait, ask OMT instead.", "who"), ("Hey Hermes, no wait, hail and felist the open bugs.", "else")]:
        check((recall.within(text) or "   ")[2] == what, f"{text!r}: {what}", recall.within(text))
    for text in ("Hey Hermes, check the bill. No wait, Asco.", "Hey Hermes, check the bill. No way, Asco.", "Hey Hermes, check the bill. No way. Asco.", "Hey Hermes, check the build. No wait, ask.", "Hey Hermes, check the build. No wait. Ask.",
                 "Hey Hermes, check the bill. No wait, ask O-"):         # all from the logs of the real programs
        check((recall.within(text) or "   ")[2] == "who" and recall.within(text)[0] in ("Hey Hermes, check the bill.", "Hey Hermes, check the build."), f"{text!r}: he is asked who", recall.within(text))
    # He gives it to somebody else, and the name was not understood. The words are what small.en and base.en wrote for real clips of "ask OMP / T3 Code / Codex / Claude instead", so nobody can list them all:
    # whatever is not certain to change the task is held, and he is asked
    for rest in """No wait, just go and pee instead.|No wait, let's go MP instead.|No, wait. Just go and pee instead.|No wait, ask on P instead.|No wait, ask OMT instead.|No wait. Ask WMP instead.|No wait, ask and P-|No wait, ask a-
            No wait, ask a lumpy instead.|No wait, Vasco and P instead.|No wait, I'll go and pee instead.|No wait, ask Olenthe instead.|No wait, Oscar will empty instead.|No, wait, Telomep instead.|No, wait, hello and heat instead.|No, wait, tell her I'm here instead.
            No, wait, tell on the instead.|No wait, ST3 code instead.|No wait as T3 code instead.|No wait, ask T3's throat instead.|No wait, ask these three stars instead.|No wait, as to pre-code instead.|Actually no, as T-free code instead.|Actually no, ask key three code instead.
            No wait, ask Kovacs instead.|No wait, ask Huddison instead.|No wait, ask Kodak instead.|No wait, ask correct instead.|Wait no, give it to coax instead.|Wait no, give it to codecs instead.|Wait no, get it to Corace instead.
            No wait, ask Lord instead.|No wait, asked God instead.|No wait, ask Todd instead.|No wait, ask court instead.|Scratch that, muscle and pee instead.|Scratch that, asco and pea instead.|Scratch that, Oscar 1P instead.""".replace("\n", "|").split("|"):
        got = recall.within(text := f"Hey Hermes, check the bill. {rest.strip()}") or "   "
        check(got[2] in ("who", "t3") and got[0] == "Hey Hermes, check the bill.", f"{text!r}: held, and he is asked who", got)
    # The same take-back, written down as "No need to": real readings of small.en and base.en. In no_need.txt are 200 sentences that really mean it
    for rest in "to go and pee|to go MP|to ask OMP|ask OMP|to go in P|to go on P|to go empty|to go NP|to ask LMP|to ask your MP|ask or MP|ask Ol' Empy|to ask OMP'd|to go MP'd|asko MP|to ask O.M.P.|to ask Codex|to ask codecs|to ask T3 Code|to give it to Codex".split("|"):
        got = recall.within(f"Hey Hermes, check the bill. No need {rest} instead.")
        check(got and got[2] == "who" and got[1][2] == "check the bill.", f'"No need {rest} instead" goes to nobody unasked', got)
    real = [x for x in (Path(__file__).with_name("no_need.txt")).read_text("utf-8").splitlines() if x]
    held = [x for x in real if recall.within(f"Hey Hermes, {x}.")]
    check(len(real) == 200 and not held, f"{len(real)} real \"no need to\" go along", held)
    for text in ("Hey Hermes, check the bill no wait as go and pee instead", "Hey Hermes, check the bill, no way, ST3 co-instead.", "Hey Hermes, check the build actually know as T3 code instead"):
        check((recall.within(text) or "   ")[2] in ("who", "t3"), f"{text!r}, without a full stop: held", recall.within(text))
    for no in ("No wait, ", "No, wait. ", "Actually no, ", "Scratch that, ", "Wait no, "):
        for rest in """Spanish.|blue.|90.|Oscar.|green and red.|dark mode.|next Tuesday.|on Friday.|in Spanish.|the settings page.|the second one.|not the first.|not the first one.|only the last two.|two of them.|without the footer.|run the tests first.|fix the header first.
                make it shorter.|make it blue.|keep it.|call it beta.|leave the tests alone.|ask her.|ask her to check the header first.|use blue instead.|use the blue one instead.|use Rust instead.|use port 90 instead.|run pytest instead.|check the login page instead.|check the tests instead.
                make it green instead.|write tests instead.|let's use Postgres instead.|go with Python instead.|deploy to staging instead.|open Chrome instead.|try npm instead.|sort by date instead.|ask me instead.""".replace("\n", "|").split("|"):
            text = f"Hey Hermes, check the bill. {no}{rest.strip()}"
            check(recall.within(text) is None, f"{text!r} corrects the task, and goes along", recall.within(text))
    for text in ("Hey Hermes, translate it to French. No wait, Spanish.", "Hey Hermes, make it red. No wait, blue.", "Hey Hermes, call it alpha. No wait, beta.", "Hey Hermes, use port 80. No wait, 90.", "Hey Hermes, write the plan. No wait, run the tests first.",
                 "Hey Hermes, send it on Friday. No, Monday.", "Hey Hermes, rename it to map. No wait, ramp.", "Hey Hermes, add Anna. No wait, Oscar.", "Hey Hermes, ask him. No wait, ask her.", "Hey Hermes, tell me when it is done. No, tell me at once."):
        check(recall.within(text) is None, f"{text!r} corrects the task, and goes along", recall.within(text))
    check(recall.without("check the build. No wait, ask.") == "check the build." and recall.without("make it red. No wait, blue.") == "make it red. No wait, blue.", "what took it away from somebody is no part of the task")
    check(recall.called_again("Hey Hermes, no wait, hey OMP, list the open bugs.") == "hey OMP, list the open bugs.", "the last name he called counts")
    check(recall.meant("Anselt that.", True) == "back" and not recall.meant("Anselt that."), "a misheard \"cancel that\" counts only while it is here")
    for text in ("Actually, also run the linter.", "Wait for my okay before you push.", "Don't touch the tests.", "And then tell me.", "Also check the settings page.", "Make it shorter.", "No rush.", "No problem.", "Send that.", "Yes.", "Open Chrome.",
                 "Ask Hermes to check the build.", "Tell OMP to wait for the tests.", "What is Hermes doing?", "And make sure no test waits.", "Check that.", "Handle that."):
        check(not recall.meant(text, True), f"{text!r} is no such thing", recall.meant(text, True))
    for text in ("Hey Hermes, draft a test plan.", "Hey OMP, don't send it to staging.", "Hey Hermes, write a letter. No jokes.", "Hey OMP, compare it with Claude. No, Hermes.", "Hey Hermes, wait for the build, then deploy.", "Hey OMP, tell me: yes or no.", "Hey Hermes, review the login page. No wait, the settings page.", "Hey Hermes, no, wait for the build first.", "Hey Hermes, run the tests. No wait time is needed.", "Hey OMP, ask Hermes for the file.", "Hey Hermes, fix the login. Use OMP instead of curl."):
        check(recall.within(text) is None, f"{text!r} is one ordinary request", recall.within(text))


def session():
    tongue.code = "de"              # English counts in every language
    def one(name, ok, first, *then, **k):
        t = talk(first, *then, **k)
        check(ok(t) and not t.c.brain.goals, name, t.seen())
    cases = []
    for wait in (3.0, .9):
        for app, word in (("hermes", "Hermes"), ("omp", "OMP"), ("t3", "T3 Code")):
            for back in (["No, wait."], ["No.", "Wait."], ["Nein, warte."], ["Don't send it."]):
                cases.append((f"{word}, reached in {wait} s: {' '.join(back)}", lambda t, word=word: not t.sink and t.said == [f"I have not sent it to {word}."], f"Hey {word}, draft a test plan.", *back, dict(wait=wait)))
            cases.append((f"{word}, reached in {wait} s: Stop.", lambda t: not t.sink, f"Hey {word}, draft a test plan.", "Stop.", dict(wait=wait)))
        for moved in (["No, I meant Hermes."], ["No.", "I'm in Hermes."], ["No, tell Hermes to do it."], ["Nein, ich meinte Hermes."]):
            cases.append((f"moved in {wait} s: {' '.join(moved)}", lambda t: t.sink == [("hermes", "new", "draft a test plan.")], "Hey OMP, draft a test plan.", *moved, dict(wait=wait)))
    cases += [("said in one breath: to Hermes", lambda t: t.sink == [("hermes", "new", "draft a test plan.")], "Hey OMP, draft a test plan. No, I meant Hermes.", {}),
              ("said in one breath: not at all", lambda t: not t.sink and "not sent" in " ".join(t.said), "Hey OMP, draft a test plan. No, wait.", {}),
              ("in one breath: ask OMP instead", lambda t: t.sink == [("omp", "new", "check the build.")], "Hey Hermes, check the build. No wait, ask OMP instead.", {}),
              ("in one breath, and called anew", lambda t: t.sink == [("omp", "new", "list the open bugs.")], "Hey Hermes, no wait, hey OMP, list the open bugs.", {}),
              ("\"No wait\" was written as \"No need to\", and he says nothing more", lambda t: not t.sink and any("Who should get it" in x for x in t.said), "Hey Hermes, check the bill. No need to go and pee instead.", {}),
              ("the name was misheard: he is asked who, and says it", lambda t: t.sink == [("omp", "new", "check the build.")] and any("Who should get it" in x for x in t.said), "Hey Hermes, check the build. No wait, ask OMT instead.", "OMP.", dict(gap=4)),
              ("ruled out, and another named", lambda t: t.sink == [("t3", "a", "draft a test plan.")], "Hey Hermes, draft a test plan.", "No, not Hermes T3 Code.", dict(wait=3)),
              ("ruled out in two phrases", lambda t: t.sink == [("t3", "a", "draft a test plan.")], "Hey Hermes, draft a test plan.", "Not Hermes.", "T3 Code.", dict(wait=3)),
              ("don't send it to the one who has it", lambda t: not t.sink and t.said == ["I have not sent it. Who should get it?"], "Hey Hermes, draft a test plan.", "Don't send it to Hermes.", dict(wait=3)),
              ("don't send it there, send it to another", lambda t: t.sink == [("omp", "new", "draft a test plan.")], "Hey Hermes, draft a test plan.", "Don't send it to Hermes, send it to OMP.", dict(wait=3)),
              ("I said another one", lambda t: t.sink == [("t3", "a", "draft a test plan.")], "Hey Hermes, draft a test plan.", "I said T3 Code.", dict(wait=3)),
              ("nothing sent yet: the other one is asked what to do, and gets it", lambda t: t.sink == [("t3", "a", "check the build.")] and "What should T3 Code do?" in t.said, "Hey Hermes.", "No, not Hermes, T3 Code.", "check the build.", dict(gap=4, idle=True)),
              ("Hermes has it: T3 Code is offered", lambda t: t.apps_got() == ["hermes"] and t.said[-1] == "Hermes already has it. Should T3 Code get it as well?", "Hey Hermes, draft a test plan.", "T3 Code, not Hermes.", dict(left=True, gap=1)),
              ("Hermes has it, in two phrases", lambda t: t.apps_got() == ["hermes", "t3"], "Hey Hermes, draft a test plan.", "No, not Hermes.", "T3 Code.", dict(left=True, gap=1.5)),
              ("not understood, so nothing to take back", lambda t: not t.sink and t.said[-1] == "I have not sent it.", "Hey Hermes, fix the login. Use OMP instead of curl.", "No, wait.", dict(gap=5, idle=True)),
              ("ruled out in three phrases", lambda t: t.sink == [("t3", "a", "draft a test plan.")], "Hey Hermes, draft a test plan.", "No.", "Not Hermes.", "T3 Code.", dict(wait=3, gap=1)),
              ("ruled out in three phrases, and slowly", lambda t: t.sink == [("t3", "a", "draft a test plan.")], "Hey Hermes, draft a test plan.", "No.", "Not Hermes.", "T3 Code.", dict(wait=3, gap=2.5)),
              ("ruled out, and nobody else named", lambda t: not t.sink and "Who should get it" in t.said[-1], "Hey Hermes, draft a test plan.", "No.", "Not Hermes.", dict(wait=3, gap=1)),
              ("the one he has just refused does not get it for its name alone", lambda t: not t.sink and "Who should get it" in t.said[-1], "Hey Hermes, draft a test plan.", "No.", "I'm in Hermes.", dict(wait=3, gap=1)),
              ("another name, misheard: he is asked who, and says it", lambda t: t.sink == [("omp", "new", "draft a test plan.")] and "Hermes do" not in " ".join(t.said), "Hey Hermes, draft a test plan.", "No, I meant on P.", "OMP.", dict(wait=3, gap=2.5)),
              *((f"a second request that begins with a bare name: {name}", lambda t: sorted((a, x.rstrip(".").lower()) for a, _, x in t.sink) == [("hermes", "draft a test plan"), ("t3", "move the menu to the left side of the page")], "Hey Hermes, draft a test plan.", name, "move the menu", "to the left side of the page.", dict(wait=2, gap=.7))
                for name in ("A T3 Code.", "T3 Code.", "And T3 Code.", "Okay T3 Code.", "Und T3 Code.", "Hey T3 Code.")),
              ("a bare name and nothing behind it: the first one stays, and he is asked", lambda t: t.apps_got() == ["hermes"] and "What should T3 Code do?" in t.said, "Hey Hermes, draft a test plan.", "A T3 Code.", dict(wait=2)),
              ("a bare name, and then not Hermes", lambda t: t.sink == [("t3", "a", "draft a test plan.")], "Hey Hermes, draft a test plan.", "T3 Code.", "Not Hermes.", dict(wait=4, gap=1)),
              *((f"small.en writes no, wait as {x!r}", lambda t: not t.sink and t.said == ["I have not sent it to Hermes."], "Hey Hermes, draft a test plan.", x, dict(wait=3)) for x in ("No way.", "No way to.", "Now wait.", "No way, don't.", "No wait, don't-")),
              ("and in one breath", lambda t: not t.sink and "not sent" in " ".join(t.said), "Hey Hermes, draft a test plan. No way to.", {}),
              *((f"a misheard correction asks who: {x!r}", lambda t: not t.sink and t.said == ["I have not sent it. Who should get it?"], "Hey Hermes, draft a test plan.", x, dict(wait=3)) for x in ("No, not Hermey's T3 Cub.", "No.hermitst3 code", "No, I'm the door key.", "No, I never in P", "No Napermays T3 Code")),
              ("asked who, he says the same one after all", lambda t: not t.sink and t.said[-1] == "What should Hermes do?", "Hey Hermes, draft a test plan.", "No, I'm the door key.", "Hermes.", dict(wait=3, gap=2.5)),
              ("a misheard switch in one breath, and the name after it", lambda t: not t.sink and "I have not sent it. Who should get it?" in t.said and t.said[-1] == "What should OMP do?", "Hey Hermes, no way, hail him, he lists the open bugs.", "OMP.", dict(gap=4)),
              ("half of it in one piece, and the end in the next", lambda t: t.sink == [("omp", "new", "check the build.")], "Hey Hermes, check the build. No wait, ask.", "Ask OMP instead.", {}),
              ("half of it, and no more: he is asked", lambda t: not t.sink and t.said == ["I have not sent it. Who should get it?"], "Hey Hermes, check the bill. No wait, Asco.", {}),
              ("the same as two phrases", lambda t: not t.sink and t.said == ["I have not sent it. Who should get it?"], "Hey Hermes, check the bill.", "No wait, Asco.", dict(wait=3)),
              ("called another one behind it", lambda t: t.sink == [("omp", "new", "list the open bugs.")], "Hey Hermes, draft a test plan.", "No wait, hey OMP, list the open bugs.", dict(wait=3)),
              ("OMP has it: he is asked", lambda t: t.apps_got() == ["omp"] and t.said[-1] == "OMP already has it. Should Hermes get it as well?", "Hey OMP, draft a test plan.", "No, I meant Hermes.", dict(left=True)),
              ("OMP has it, and yes", lambda t: t.apps_got() == ["omp", "hermes"], "Hey OMP, draft a test plan.", "No, I meant Hermes.", "Yes.", dict(gap=1.2, left=True)),
              ("OMP has it, and no", lambda t: t.apps_got() == ["omp"], "Hey OMP, draft a test plan.", "No, I meant Hermes.", "No.", dict(gap=1.2, left=True)),
              ("too late for OMP", lambda t: t.apps_got() == ["omp"] and t.said[-1] == "OMP already has it. Press Escape there to stop it.", "Hey OMP, draft a test plan.", "No, wait.", dict(left=True)),
              ("another task", lambda t: not t.sink and "What should Hermes do?" in t.said[-1], "Hey Hermes, draft a test plan.", "No, check the build instead.", dict(wait=2))]
    for word, app in (("Hermes", "hermes"), ("OMP", "omp"), ("T3 Code", "t3")):
        cases.append((f"an ordinary request to {word} goes out", lambda t, app=app: t.apps_got() == [app], f"Hey {word}, draft a test plan.", {}))
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda c: one(c[0], *c[1:-1], **c[-1]), cases))

    t = Talk(.3)                    # he begins to speak before it leaves, and is heard after
    t.hear("Hey OMP, draft a test plan.")
    t.until(lambda: t.s.active)
    t.s.ears.talking = True
    time.sleep(1.4)
    early = list(t.sink)
    t.hear("No, I meant Hermes.")
    t.s.ears.talking = False
    t.wait()
    check(not early and t.apps_got() == ["hermes"], "while he is talking it waits for his words", (early, t.seen()))
    t = Talk(1.5)                   # two requests: only the newer one
    t.hear("Hey OMP, check the build.")
    t.until(lambda: t.s.active and t.s.going and t.s.going.begun)
    t.hear("Hey Hermes, draft a test plan.")
    t.until(lambda: not t.s.piece[0] and not t.s.jobs.empty(), 4)
    t.hear("No, wait.")
    t.wait()
    check(t.apps_got() == ["omp"], "of two requests only the newer one is taken back", t.seen())
    for back in (True, False, "and more", "cancel"):      # Hermes is busy: he takes it back while it waits
        t = Talk()
        ad, free = t.apps["hermes"], threading.Event()
        ad.chats = [ad.row(turn="one")]

        def after_turn(row, gone, ad=ad, free=free):
            while not free.wait(.02):
                if gone():
                    raise ConnectError("Stopped, so nothing was sent.")
            return ad.row()
        ad.after_turn = after_turn
        t.s.host.approve = lambda *a, **k: False
        t.a._unlocked_for_reply = lambda: True
        t.hear("Hey Hermes, check the build.")
        t.a.last["hermes"] = ad.chats[0], time.time()
        t.until(lambda: t.s.recalls.flight and t.s.recalls.flight.over)
        if back == "and more":      # he goes on, and that goes along with what is waiting
            t.hear("and list the risks.")
            t.until(lambda: "That goes along with it." in t.said)
        if back:
            if back == "cancel":
                t.s.recalls.flight.over -= 70
            t.hear("Cancel that." if back == "cancel" else "No, wait.")
        ad.chats = [ad.row()]
        free.set()
        t.wait()
        if back:
            check(t.s.recalls.flight.sent and (back != "and more" or "That goes along with it." in t.said) and not t.sink and t.said[-1] == "I have not sent it to Hermes.", f"taken back while it waits until Hermes is free ({back})", t.seen())
        else:
            check(t.apps_got() == ["hermes"], "and it goes out when he does not take it back", t.seen())
    t = Talk(3)                     # one taken back, and the same asked for again by another way: what he says now is about the new one
    t.hear("Hey Hermes, draft a test plan.")
    t.until(lambda: t.s.active)
    t.hear("No, wait.")
    t.until(lambda: not t.s.active)
    talked = t.s._VoiceHistory([])
    talked.entered = time.perf_counter_ns()
    t.s.jobs.put((t.s.epoch, "Hey Hermes, check the build.", talked, "local-final"))
    t.until(lambda: t.s.recalls.flight.body == "check the build.")
    t.hear("No, I meant OMP.")
    t.wait()
    check(t.sink == [("omp", "new", "check the build.")], "an old correction is never about a new request", t.seen())
    for back, sent, told in (("No, wait.", [], "I have not sent it to Hermes."), ("No, I meant OMP.", [("omp", "new", "draft a test plan.")], None)):
        for gap in (.2, 3.0):           # while it waits for the rest of his sentence, and while Hermes starts
            t = Talk(4)             # one that was not understood, and a proper one behind it: what he says now is about the proper one
            t.hear("Hey Hermes, fix the login. Use OMP instead of curl.")
            t.until(lambda: any("more than one destination" in x for x in t.said))
            t.until(lambda: not t.s.active)
            t.hear("Hey Hermes, draft a test plan.")
            t.until(lambda: t.s.active)
            time.sleep(gap)
            t.hear(back)
            t.wait()
            check(t.sink == sent and not t.c.brain.goals and (not told or t.said[-1] == told) and not any("What should" in x for x in t.said), f"after one that was not understood, {back!r} is about the new one ({gap} s)", t.seen())
    for second, app in (("Hey Hermes, list the open bugs.", "hermes"), ("Hey OMP, list the open bugs.", "omp")):
        t = Talk(1)                 # a second request at once, while the first one waits for the rest of his sentence
        ad = t.apps["hermes"]
        ad.new = lambda text, ad=ad, was=ad.new, **opts: (was(text, **opts), ad.chats.append(ad.row()) or ad.row())[0]
        t.hear("Hey Hermes, draft a test plan.")
        t.until(lambda: t.s.active)
        t.hear(second)
        t.wait()
        check([(a, x.rstrip(".").lower()) for a, _, x in t.sink] == [("hermes", "draft a test plan"), (app, "list the open bugs")] and not t.c.brain.goals, f"two requests right behind each other: {second}", t.seen())
    t = Talk(1)                     # the same app by its bare name again: a second request, in the chat that the first one opened
    ad = t.apps["hermes"]
    first_one = ad.new

    def opens(text, **opts):
        got = first_one(text, **opts)
        ad.chats = [ad.row()]
        return got
    ad.new = opens
    t.hear("Hey Hermes, draft a test plan.")
    t.until(lambda: t.s.active)
    t.hear("A Hermes.")
    time.sleep(.7)
    t.hear("list the open bugs.")
    t.wait()
    check([x.rstrip(".").lower() for _, _, x in t.sink] == ["draft a test plan", "list the open bugs"] and not t.c.brain.goals, "the same app by its bare name again", t.seen())
    t = Talk()                      # what he adds goes along when it is moved
    t.hear("Hey OMP, draft a test plan.")
    t.until(lambda: t.s.active)
    t.hear("and list the risks.")
    time.sleep(.4)
    t.hear("No, I meant Hermes.")
    t.wait()
    check(t.apps_got() == ["hermes"] and "list the risks" in t.sink[0][2], "what he added goes along to the other app", t.seen())
    t = Talk()                      # it is with OMP: these mean what they always did
    t.hear("Hey OMP, draft a test plan.")
    t.until(lambda: t.s.recalls.flight and t.s.recalls.flight.over)
    t.s.recalls.flight.left = False         # a program that never said whether it left
    for text in ("Undo that.", "Skip.", "Hold on a second.", "No, the other one."):
        check(not t.s.recalls.take(text, time.perf_counter()), f"{text!r} keeps its meaning when no message is on its way")
    took = []
    for _ in range(3):
        t, start = Talk(), time.perf_counter()
        t.s.jobs.put((t.s.epoch, "Hey OMP, draft a test plan.", [], "local-final"))
        t.until(lambda: t.sink)
        took.append(round(1000 * (time.perf_counter() - start)))
    check(max(took) < 1000, f"an ordinary request leaves at once: {took} ms", took)


def senders():
    import recall
    from agent_connect import mailbox
    from agent_connect.adapters import t3
    from agent_connect.acp import ACP
    def flying(app="hermes"):
        f = recall.Flight(Fake(hears_now=lambda: (False, 0)), app, "x")
        c = lambda: False
        c.flight = f
        return f, c
    for late in (False, True):
        f, c = flying("omp")
        folder = tempfile.mkdtemp(dir=SCRATCH)
        if late:                    # it lies there and OMP has not fetched it yet
            threading.Timer(.2, f.take, ("back",)).start()
        else:
            f.take("back")
        try:
            got = mailbox.hand_over(folder, "x", dict(text="hello"), "omp", cancelled=c)
        except ConnectError as e:
            got = str(e)
        check(got == mailbox.STOPPED and f.withdrawn and not f.left and not list(Path(folder).glob("*.msg")), f"OMP's mailbox, taken back {'before OMP fetched it' if late else 'before'}", (got, vars(f)))

    read = Path(tempfile.mkdtemp(dir=SCRATCH)) / "read"
    command = [sys.executable, "-c", f"import sys,time; time.sleep(.05); d=sys.stdin.buffer.read(); open({str(read)!r},'wb').write(d); print('{{}}')"]
    ad = Fake(_home=str(SCRATCH), _spent=t3.T3._spent if hasattr(t3, "T3") else None, _family=None)
    kind = next(x for x in vars(t3).values() if isinstance(x, type) and "_handed" in vars(x))
    ad = kind.__new__(kind)
    ad._home = str(SCRATCH)
    import os
    f, c = flying("t3")
    ad._handed(command, b"hello", dict(os.environ), 20, c)
    check(f.left and read.read_bytes() == b"hello", "T3's command gets the text when nothing is taken back")
    read.unlink()
    f, c = flying("t3")
    threading.Timer(.1, f.take, ("back",)).start()
    try:
        got = ad._handed(command, b"hello", dict(os.environ), 20, c)
    except ConnectError as e:
        got = str(e)
    time.sleep(.5)
    check(not f.left and not read.exists() and "nothing was sent" in str(got), "T3's command is ended without the text when he took it back while it started", (got, read.exists()))

    script = read.parent / "t3.py"              # all of the way, with a real command that is started like T3's own
    script.write_text(f"import json, sys; d = sys.stdin.buffer.read(); open({str(read)!r}, 'ab').write(d); print(json.dumps(dict(ok=1)))", "utf-8")
    cmd = read.parent / "t3.cmd"
    cmd.write_text(f'@"{sys.executable}" "{script}" %*\r\n', "utf-8")
    ad._check_access, ad.available, ad._command = lambda: None, lambda: True, lambda: str(cmd)
    for back in (False, True):
        read.unlink(missing_ok=True)
        f, c = flying("t3")
        if back:
            threading.Timer(.15, f.take, ("back",)).start()
        try:
            got = ad._t3("thread", "send", "abc", "-", text="hello", cancelled=c)
        except ConnectError as e:
            got = str(e)
        time.sleep(.5)
        check(got == {"ok": 1} and read.read_bytes() == b"hello" and f.left if not back else not read.exists() and not f.left, f"T3's whole way, {'taken back while its command started: nothing' if back else 'written once'}", (got, read.exists()))

    f, c = flying()
    f.take("back")
    check(leaving.held(c, "turn"), "Hermes: held")
    wire = ACP.__new__(ACP)
    wire._condition, wire._closed, wire._call, wire._number, out = threading.Condition(), False, None, 0, []
    wire._send = lambda **k: out.append(k)
    try:
        wire.rpc("session/prompt", {}, timeout=1, cancelled=lambda: leaving.held(c, "turn"))
    except ConnectError as e:
        got = str(e)
    check(not out and got == "Stopped before sending to Hermes.", "Hermes' line: nothing is written after he took it back", (out, got))


SENTENCES = dict(en=("No, not Hermes, T3 Code.", "T3 Code, not Hermes.", "No, I said T3 Code, not Hermes.", "No, T3 Code."), de=("Nein, nicht Hermes, sondern T3 Code.", "Ich meinte T3 Code, nicht Hermes."),
                 es=("No, no a Hermes, a T3 Code.", "T3 Code, no Hermes."), fr=("Non, pas Hermes, T3 Code.", "Non, je voulais dire T3 Code."), pt=("N\u00e3o, n\u00e3o Hermes, T3 Code.",), it=("No, non Hermes, T3 Code.", "Volevo dire T3 Code, non Hermes."))


def splits(text):
    """All ways to say it in one, two or three pieces, as the speech model writes them: each with a full stop. A name stays whole."""
    parts = text.replace("T3 Code", "T3_Code").split()
    for cuts in [()] + [(a,) for a in range(1, len(parts))] + [(a, b) for a in range(1, len(parts)) for b in range(a + 1, len(parts))]:
        ends = [0, *cuts, len(parts)]
        yield [(lambda x: x[0].upper() + x[1:])(" ".join(parts[a:b]).replace("_", " ").rstrip(",.") + ".") for a, b in zip(ends, ends[1:])]


def name_first():
    """"T3 Code." "Not." "Hermes.", slowly: what goes to Hermes waits while only the other name was said, and no longer than that."""
    tongue.code = "en"
    for gap in (2.5, 3.6):
        t = talk("Hey Hermes, draft a test plan.", "T3 Code.", "Not.", "Hermes.", wait=4, gap=gap)
        check("hermes" not in t.apps_got() and not t.c.brain.goals, f"a name, and what he means by it {gap} s later: Hermes gets nothing", t.seen())
    t = talk("Hey Hermes, draft a test plan.", "T3 Code.", wait=1, gap=.5)
    t.until(lambda: t.sink, 12)
    check(t.apps_got() == ["hermes"], "only a name and nothing behind it: the request goes out after a while", t.seen())
    t = Talk(1)
    t.hear("Hey Hermes, draft a test plan.")
    t.until(lambda: t.s.active)
    time.sleep(.5)
    t.hear("T3 Code.")
    time.sleep(2)
    t.s.stop()
    at = time.perf_counter()
    t.until(lambda: not t.s.active)
    check(time.perf_counter() - at < 1 and not t.sink, "a stop meanwhile ends it at once", (time.perf_counter() - at, t.seen()))
    t = talk("Hey Hermes, draft a test plan.", "T3 Code.", "Run the linter.", wait=1, gap=.5)
    t.until(lambda: len(t.sink) > 1, 6)
    check(t.apps_got() == ["hermes", "t3"], "a request behind the name: both get theirs, without that wait", t.seen())


def busy():
    """What he said before anything went out wins, however long it takes until somebody has read it. Here his words are always late, and never by chance."""
    import recall
    tongue.code = "en"
    was = recall.meant

    def slowly(text, *a, **k):
        if text in ("Not Hermes.", "T3 Code Not Hermes."):
            time.sleep(1)                       # the name he said before is over with, and what these words do is not known yet
        return was(text, *a, **k)
    recall.meant = slowly
    try:
        t = talk("Hey Hermes, draft a test plan.", "T3 Code.", "Not Hermes.", wait=4, gap=2.5)
    finally:
        recall.meant = was
    check(t.sink == [("t3", "a", "draft a test plan.")], "the message is ready while his correction is being weighed", t.seen())

    def late(app, text, sent, noticed):
        """He says it while the app starts. noticed: whether somebody has heard that he talks, or the sound of that still waits. It is read 6 s later, when the message has long been ready."""
        t = Talk(1)
        s, at = t.s, []
        s.ears.hears_now = lambda: (s.ears.talking, at[0] if at else time.perf_counter())
        t.hear(f"Hey {app}, draft a test plan.")
        t.until(lambda: s.recalls.flight if "recalls" in s.__dict__ else None)
        at.append(time.perf_counter())
        s.ears.talking = noticed
        time.sleep(2.5)
        s.ears.talking = True
        time.sleep(3.5)
        early = list(t.sink)
        t.hear(text)
        at.clear()
        s.ears.talking = False
        t.wait()
        check(not early and t.sink == sent and not t.c.brain.goals, f"{app}, {text!r} is read 6 s late{'' if noticed else ', and nobody knew that he talks'}", (early, t.seen()))
    moved = [("t3", "a", "draft a test plan.")]
    cases = [(app, text, [], noticed) for app in ("Hermes", "OMP", "T3 Code") for text in ("No, cancel.", "Cancel that.", "Stop.", "No, wait.", "I meant the other one.", "No, the other one.") for noticed in (True, False)]
    cases += [("Hermes", text, moved, noticed) for text in ("No, I meant T3 Code.", "Not Hermes, T3 Code.") for noticed in (True, False)]
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda c: late(*c), cases))

    def flying():
        t = Talk(1)
        t.s.jobs.put((t.s.epoch, "Hey OMP, draft a test plan.", [], "local-final"))
        t.until(lambda: "recalls" in t.s.__dict__ and t.s.recalls.flight)
        return t, time.perf_counter()
    t, _ = flying()                             # typed, and it takes a while until it is looked at
    practised = t.s.practised
    t.s.practised = lambda *a, **k: time.sleep(2) or practised(*a, **k)
    t.s.written("No, wait.")
    t.wait()
    check(not t.sink and t.said == ["I have not sent it to OMP."], "typed before it went out, and looked at 2 s later", t.seen())
    t, start = flying()                         # somebody goes on and on, and all of it is heard in time: that holds nothing up for longer than before
    t.s.ears.talking = True
    t.until(lambda: t.sink, 12)
    took = time.perf_counter() - start
    check(t.apps_got() == ["omp"] and 4.5 < took < 7, f"a television holds it up for 4 s once it is ready: {took:.1f} s in all", t.seen())
    t.s.ears.talking = False
    t = Talk(1)                                 # the sound is not read at all, as while the speech model loads: he is waited for once, not again at the write
    old = time.perf_counter()
    t.s.ears.hears_now = lambda: (False, old)
    t.s.jobs.put((t.s.epoch, "Hey OMP, draft a test plan.", [], "local-final"))
    start = time.perf_counter()
    t.until(lambda: t.sink, 12)
    took = time.perf_counter() - start
    check(t.apps_got() == ["omp"] and took < recall.LISTEN * 1.5, f"sound that nobody reads holds it up once: {took:.1f} s in all", t.seen())
    unread, recall.UNREAD = recall.UNREAD, 2.0          # nobody ever reads it: then it stays here, and he is told
    try:
        t, now = flying()
        t.s.ears.talking, t.s.ears.hears_now = True, lambda: (t.s.ears.talking, now)
        t.until(lambda: t.s.recalls.flight.over)
        t.s.ears.talking = False
        t.wait()
        check(not t.sink and t.said == ["I have not sent it to OMP."], "words that nobody can read hold the message back, and he is told", t.seen())
    finally:
        recall.UNREAD = unread


def pieces(only=0, of=1):
    """However he breaks it up: never the one he ruled out, never both, never to the brain. It goes to the right one, or he is told that it has not gone."""
    import recall
    cases = [(code, x, gap) for code, texts in SENTENCES.items() for text in texts for n, x in enumerate(splits(text)) for gap in ((.4, 1.0, 1.7, 2.5) if n < 8 else ((.4, 1.0, 1.7, 2.5)[n % 4],))][only::of]
    tongue.code = "de"                      # one for all threads: the names and the words of a correction are known in each of the six
    asked, wrong, right = [], [], []

    def one(case):
        code, said, gap = case
        t = talk("Hey Hermes, draft a test plan.", *said, wait=4, gap=gap)
        got, told = t.apps_got(), " ".join(t.said)
        starts = recall.marked(said[0]) or "T3" in said[0]
        if "hermes" in got or len(got) > 1 or starts and t.c.brain.goals or not got and "have not sent it" not in told and starts:
            wrong.append((case, t.seen()))
        elif starts:
            (right if got == ["t3"] and t.sink[0][2] == "draft a test plan." else asked).append((case, t.seen()))
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(one, cases))
    check(not wrong, f"{len(cases)} ways to say it in pieces: {len(right)} moved, {len(asked)} held and asked", (len(wrong), wrong[:8]))
    check(len(right) > 9 * len(asked), "and nearly always it goes to the one he named", (len(asked), [(x[0], x[1]["said"], x[1]["sent"]) for x in asked[:12]]))


def race(first=0, last=320):
    """At every step a delay, each time another. Never both, never one that he had taken back before it left, and he is always told."""
    tongue.code = "de"
    def one(seed):
        dice = random.Random(seed)
        move = seed % 2
        t = Talk(dice.choice((0, 0, .1, .3, .6, 1)))
        s, a = t.s, t.a
        for of, names in ((s, ("called_off", "later", "turn_over", "deliver_turn", "took", "push")), (a, ("direct_request", "direct_run", "look", "still_open", "deliver", "new"))):
            for name in names:
                if hasattr(of, name) and dice.random() < .5:
                    def slow(f=getattr(of, name), w=dice.random() * .12):
                        def g(*x, **k):
                            time.sleep(w)
                            return f(*x, **k)
                        return g
                    setattr(of, name, slow())
        first, back = dice.choice(("Hermes", "OMP", "T3 Code")), dice.choice(("No, wait.", "No. Wait.", "Don't send it.", "Nein, warte."))
        if move:
            first, back = dice.choice(("OMP", "T3 Code")), dice.choice(("No, I meant Hermes.", "No, Hermes.", "Nein, ich meinte Hermes."))
        t.hear(f"Hey {first}, draft a test plan.")
        t.until(lambda: s.active or t.sink)
        time.sleep(dice.random() * 3.5)
        t.hear(back)
        had = len(t.sink)           # what had left when his words were done with
        t.wait(15)
        said, got = " ".join(t.said), t.apps_got()
        if move:
            ok = got == ["hermes"] or had and len(got) == 1 and "Should Hermes get it as well?" in said
        else:
            ok = len(got) == had and ("have not sent it" in said if not had else "already has it" in said or "may already have it" in said)
        return ok and not t.c.brain.goals, seed, first, back, had, t.seen()
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(one, range(first, last)))
    bad = [x[1:] for x in got if not x[0]]
    late = sum(bool(x[4]) for x in got)
    n = last - first
    check(not bad, f"{n} slowed runs, {n - late} taken back in time and {late} too late", (len(bad), bad[:6]))


if __name__ == "__main__":
    asked = sys.argv[1:]
    n = [int(x) for x in asked if x.isdigit()]
    for part in (meaning, session, senders, name_first, busy, pieces, race):
        if part.__name__ in asked or not set(asked) - {str(x) for x in n}:
            part(*n) if part in (pieces, race) else part()
    print(f"{sum(R.good)}/{len(R.good)}")
    import os
    sys.stdout.flush()
    os._exit(0 if all(R.good) else 1)
