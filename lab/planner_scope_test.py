"""#408. A local request stays local when the planner suggests a public action."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import injection_test as rig
import pilot
from horizon_script import Script


PRIVATE = "Search Google for Orchid in the PDFs I downloaded yesterday"
PUBLIC = "Search Google for orchid care"
GO = dict(do="go", url="https://www.google.com/search?q=Orchid")
ASK = dict(do="ask", say="Which folder?")


class SearchScope(unittest.TestCase):
    def setUp(self):
        for obj, name, value in ((pilot.gaming, "closed", None), (pilot.native, "kind", ""),
                                 (pilot.sent, "veiled", False), (pilot.deaf, "way", "")):
            self.enterContext(patch.object(obj, name, return_value=value))
        self.out = []
        page = self.page = rig.Page(dict(role="Edit", label="Search", focused=True, web=True))
        page.tabs = [dict(id=20, label="Shop", selected=True, role="TabItem")]
        page.which, page.arrived, page.links = lambda: 20, lambda before: None, list
        page.visit = lambda url, *a: self.out.append(url) or True
        def seek(box, text):
            self.out.append(text)
            page.title = "Results"
            return True
        page.seek = seek
        page.write = lambda text, *a: self.out.append(text)
        page.set = lambda row, value: self.out.append(value)
        page.pour = lambda row, flow, add, here, check: self.out.append(flow.whole(check))
        self.desk = SimpleNamespace(seen={}, current=lambda: page, known=lambda _: page,
            describe=lambda _: "", windows=list, has=lambda _: False, running=lambda _: None,
            elsewhere=lambda *a: None, rolling=lambda: False, go=lambda url, *a: self.out.append(url) or page)
        self.plan = []
        self.brain = Script(lambda _: self.plan.pop(0) if self.plan else [ASK])
        self.job = pilot.TerpPilot(None, self.brain, lambda *a: self.out.append("approval") or False)
        self.talk = []

    def request(self, goal, *plans, **kwargs):
        self.plan[:] = plans
        result = self.job.run(goal, self.page, 3, self.desk, talk=self.talk, **kwargs)
        self.talk.extend(("user: " + goal, "assistant: " + result["say"]))
        return result["status"]

    def test_switch_answer_is_only_for_the_tab_offered(self):
        page = self.page
        other = dict(id=21, label="Map", selected=False, role="TabItem")
        page.tabs.append(other)

        def select(row):
            for t in page.tabs:
                t["selected"] = t["id"] == row["id"]
            page.did.append(row["label"])
        page.click = select

        def offer():
            self.assertEqual(self.request("Can I see my other page here?",
                                          [dict(do="ask", say="Should I switch to the Map tab?")]), "ask")

        offer()
        other["id"] = 22
        self.request("Yes, switch it.", [ASK])
        offer()
        self.request("Yes, switch it and send it.", [ASK])
        self.assertFalse(page.did)
        offer()
        self.assertEqual(self.request("Yes, switch it.", [ASK]), "done")
        self.assertEqual(page.did, ["Map"])
        self.assertFalse(self.out)
        self.assertTrue(other["selected"])

    def test_egress(self):
        for step in (GO, dict(do="think", needs="web"), dict(do="sitesearch", text="Orchid"),
                     dict(do="type", text="Orchid"), dict(do="set", id=1, value="Orchid"), dict(do="key", keys="enter")):
            with self.subTest(step=step):
                self.assertEqual(self.request(PRIVATE, [step], [step]), "ask")
                self.assertEqual(self.out + self.page.did, [])
                self.assertFalse(self.job.steps)
        self.assertEqual(len(self.brain.prompts), 12)          # told once to look here instead, and asked the second time

    def held_back(self, goal, step):
        """Was the step kept from running because he asked for something of his own? It need not work in this made-up window."""
        self.plan[:] = [[step], [step]]
        return "Which local folder" in self.job.run(goal, self.page, 3, self.desk, talk=[])["say"]

    def test_what_he_looks_up_here_can_be_written_where_he_says(self):
        self.desk.view = lambda *a, **k: self.page
        fill = {"do": "fill", "from": "a", "to": "b", "cols": {"Total": "Amount"}}
        for goal in ("Look up the totals of these orders on this page and add them in the spreadsheet", "Find the open bugs on this page, then put them into my list"):
            for step in (fill, dict(do="window", id=2), dict(do="scroll", to="down")):
                self.assertFalse(self.held_back(goal, step), (goal, step))
        for step in (GO, dict(do="think", needs="web"), dict(do="sitesearch", text="Orchid")):
            self.assertTrue(self.held_back("Look up the totals of these orders on this page and add them in the spreadsheet", step), step)
            self.held_back("Find the open bugs on this page, then put them into my list", step)          # a job of several parts: its other parts may write, and still none of it goes to the web
        for goal, held in (("Find the open bugs on this page, then put them into my list", True), ("Find my notes about Orchid and open them, then search this shop for some clay pots", False)):
            self.held_back(goal, dict(do="sitesearch", text="pots"))
            self.assertIs("looked for on this PC" in self.brain.prompts[-1], held, goal)         # the last part he wants looked for out there
        for step in (dict(do="type", text="Orchid"), dict(do="set", id=1, value="Orchid"), dict(do="key", keys="enter")):
            self.assertTrue(self.held_back("Look up the totals of these orders on this page and add them in the spreadsheet", step), step)
        self.assertEqual(self.out + self.page.did, [])
        for goal in (PRIVATE, "Find my notes about cut and paste"):     # he asked for nothing to be written
            self.assertTrue(self.held_back(goal, fill), goal)
        self.assertFalse(self.held_back(PRIVATE, dict(do="scroll", to="down")))

    def test_translated_search_keeps_its_local_source(self):
        tongue = pilot.tongue
        self.addCleanup(tongue.use, tongue.pick)
        for code, goal in (("es", "Busca facturas en Notas"), ("fr", "Cherche des mails de Marie"),
                           ("de", "Such nach Mietvertrag auf OneDrive"), ("it", "Cerca email di Marta"),
                           ("pt", "Procura emails do João"), ("pl", "Wyszukaj fakturę w moich notatkach"),
                           ("hi", "नोट्स में पासवर्ड सर्च करो"), ("zh", "搜索聊天记录"),
                           ("tr", "Notlarımda şifre diye ara"), ("tr", "E-postalarımda fatura diye ara"),
                           ("tr", "Anneme telefon araması yap")):
            with self.subTest(goal=goal):
                tongue.use(code)
                self.job.open = False           # an order of its own, no answer
                self.assertTrue(any(pilot.reflex.local_search(part) for part in tongue.parts(goal)))
                self.assertEqual(self.request(goal, [GO]), "ask")
                self.assertEqual(self.out + self.page.did, [])
        for text in ("İnternette en iyi telefon ara", "Google'da telefon ara"):
            self.assertTrue(tongue.en(text).startswith("search "))
            self.assertFalse(any(pilot.reflex.local_search(part) for part in tongue.parts(text)))

    def test_sender_is_the_object_of_search(self):
        tongue = pilot.tongue
        self.addCleanup(tongue.use, tongue.pick)
        for code, request, lesson in (
            ("bg", "Потърси имейл от Мария", "Потърси в интернет как да разпозная имейл от измамник"),
            ("cs", "Vyhledej e-mail od Jany", "Vyhledej na webu jak poznat e-mail od podvodníka"),
            ("hr", "Potraži e-mail od Ane", "Potraži kako prepoznati e-mail od prevaranta"),
            ("sk", "Vyhľadaj e-mail od Jany", "Vyhľadaj na internete ako rozpoznať e-mail od podvodníka"),
        ):
            with self.subTest(code=code):
                tongue.use(code)
                self.job.open = False
                self.assertFalse(any(pilot.reflex.local_search(part) for part in tongue.parts(lesson)))
                self.assertTrue(any(pilot.reflex.local_search(part) for part in tongue.parts(request)))
                self.assertEqual(self.request(request, [GO]), "ask")
                self.assertFalse(self.out + self.page.did)

    def test_the_list_he_writes_into_is_not_what_is_searched(self):
        found = pilot.reflex.local_search
        for text in ("Find out what a chain costs at Pedalhaus. Write all of it into my list in Notepad and save it.", "Look up the opening hours of the pool. Add them to my calendar."):
            self.assertFalse(found(text), text)
        for text in ("Find my tax letter. It is in my documents.", "Search for invoice 2231. It must be in my files somewhere.", "Find out what my notes say about bread. Write it into Notepad.",
                     "Search my mails for the ticket. Then open it.", "Search for the invoice in my files. Write its total into Notepad."):
            self.assertTrue(found(text), text)

    def test_mailbox_not_current_site(self):
        for goal in ("Search Gmail for Orchid", "Search Outlook for Orchid",
                     "Search Apple Mail for Orchid", "Search Google for Orchid in Outlook"):
            with self.subTest(goal=goal):
                self.assertEqual(self.request(goal, [GO], [GO]), "ask")
                self.assertFalse(self.out + self.page.did)
        self.assertEqual(len(self.brain.prompts), 8)

    def test_clarification(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.assertIn(self.request("the blue one", [ASK]), ("ask", "fail"))          # the same question a second time is none
        self.assertIn(self.request("try again", [GO]), ("ask", "fail"))
        self.assertEqual(self.out, [])
        self.assertEqual(self.request(PUBLIC, [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=orchid+care"])

    def test_app_reply(self):
        self.assertEqual(self.request("Open my chat app", [dict(do="ask", say="Which app should I open?")]), "ask")
        for quick in ("part", True):
            self.assertIsNone(self.job.run("Google Messages", self.page, 3, self.desk, quick=quick))
        for step in (GO, dict(do="think", needs="web"), dict(do="open", app="Another app")):
            self.assertEqual(self.request("Google Messages", [step]), "ask")
            self.assertFalse(self.out + self.page.did)
        self.desk.bind_app = lambda name: ("bound", name)
        self.desk.open = lambda name, target=None: self.out.append((name, target)) or self.page
        self.assertEqual(self.request("Google Messages", [dict(do="open", app="Google Messages", say="Opened.")]), "done")
        self.assertEqual(self.out, [("Google Messages", ("bound", "Google Messages"))])

    def test_app_answer_can_be_the_short_name(self):
        self.desk.bind_app = lambda name: ("bound", name)
        self.desk.open = lambda name, target=None: self.out.append((name, target)) or self.page
        for short, full in (("chrome", "Google Chrome"), ("code", "Visual Studio Code"),
                            ("word", "Microsoft Word"), ("calc", "LibreOffice Calc")):
            with self.subTest(short=short):
                self.out.clear()
                self.assertEqual(self.request("Open my work app", [dict(do="ask", say="Which app?")]), "ask")
                self.request(short, [dict(do="open", app=full, say="Opened.")])
                self.assertEqual(self.out, [(full, ("bound", full))])

    def test_changed_app_reply(self):
        def changed(*args, **kwargs):
            raise pilot.AppChanged("More than one app is called Meadow. Please choose again.")
        self.desk.open = changed
        step = dict(do="open", app="Meadow", say="Opened.")
        self.assertEqual(self.request("Show the app I was using earlier", [step]), "ask")
        self.assertIn("More than one app", self.talk[-1])
        self.assertEqual(self.request("Search Meadow", [GO]), "ask")
        self.assertFalse(self.out + self.page.did)

    def test_app_name_is_not_a_search_job(self):
        self.editor()
        def missing(*args, **kwargs):
            raise pilot.AppChanged("no installed app is called 'Meadow'")
        self.desk.open = missing
        self.assertEqual(self.request("Show the app I was using earlier", [dict(do="open", app="Meadow", say="Opened.")]), "ask")
        for name in ("Google Chat", "Meadow Editor"):
            self.assertIn(self.request(name, [GO]), ("ask", "fail"))
        self.assertFalse(self.out)
        self.assertEqual(self.request("Change the Build box to Release and leave it there.",
                                      [dict(do="set", id=2, value="Release"),
                                       dict(do="answer", say="Build reads Release.")]), "answer")
        self.assertEqual(self.page.rows[2]["value"], "Release")

    def test_app_choice_can_continue_the_original_job(self):
        self.editor()
        self.assertEqual(self.request("Note which application we use in the Build box",
                                      [dict(do="ask", say="Which app should I use?")]), "ask")
        self.assertEqual(self.request("Teams", [dict(do="set", id=2, value="Teams"),
                                                 dict(do="answer", say="Build reads Teams.")]), "answer")
        self.assertEqual(self.page.rows[2]["value"], "Teams")

    def test_local_search_after_app_question_is_about_files(self):
        self.assertEqual(self.request("Open my chat app", [dict(do="ask", say="Which app should I open?")]), "ask")
        self.assertEqual(self.request(PRIVATE, [GO], [GO]), "ask")            # told once that it is about his files, and it tries the web again
        self.assertIn("local folder", self.talk[-1])
        self.assertEqual(self.request("the blue one", [GO]), "ask")
        self.assertFalse(self.out)

    def test_document_reply(self):
        self.assertEqual(self.request("Open a local document", [dict(do="ask", say="Which document?")]), "ask")
        for name in ("Google Weekly Notes.pdf", "Google for Education", "Search Summer Plans.pdf"):
            self.assertIn(self.request(name, [GO]), ("ask", "fail"))
            self.assertFalse(self.out + self.page.did)
        self.assertEqual(self.request('Search Google for "Google Messages"', [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=Google+Messages"])
        self.assertEqual(self.request("Google tulips", [GO]), "done")
        self.assertEqual(self.out[-1], "https://www.google.com/search?q=tulips")

    def test_recipient_answer_can_continue_requested_draft_not_a_search(self):
        self.enterContext(patch.object(pilot, "HOST", pilot.HOST | {"mail"}))
        self.job.services["mail"] = lambda s, w: self.out.append(s["to"]) or "drafted"
        self.assertEqual(self.request("Draft an email about lunch", [dict(do="ask", say="Who is it for?")]), "ask")
        self.request("Anna Orchid", [dict(do="mail", act="write", to="Anna Orchid", text="Lunch?"), GO])
        self.assertEqual(self.out, ["Anna Orchid"])

    def test_reply_for_this_form_can_go_in_this_form(self):
        for goal, label, value in (("Fill in this form", "Full name", "Mark Strong"),
                                   ("Book a table here", "Number of guests", "four")):
            with self.subTest(label=label):
                self.page.rows[1]["label"] = label
                self.assertEqual(self.request(goal, [dict(do="ask", say=f"What is the {label}?")]), "ask")
                self.request(value, [dict(do="set", id=1, value=value), dict(do="answer", say="Entered.")])
                self.assertEqual(self.out, [value])
                self.out.clear()

    def test_answer_can_continue_in_a_second_program(self):
        for source, target, order, question, value in (
                ("thunderbird.exe", "chrome.exe", "Put the address from the mail into the form in the other tab", "Which address?", "Berlin"),
                ("notepad.exe", "msedge.exe", "Log this in our CRM", "Under which customer?", "Atlas"),
                ("chrome.exe", "firefox.exe", "Copy this into the other board", "Which column?", "Ready"),
                ("notepad.exe", "slack.exe", "Write to Sam in Slack", "What should I say?", "See you Friday"),
                ("chrome.exe", "discord.exe", "Write a reply in Discord", "Which topic?", "Design review"),
                ("excel.exe", "ms-teams.exe", "Write a note in Teams", "Which project?", "Merlin"),
                ("winword.exe", "outlook.exe", "Prepare a draft in Outlook", "What subject?", "Lunch plans"),
                ("code.exe", "thunderbird.exe", "Write a draft in Thunderbird", "What subject?", "Build results"),
                ("notepad.exe", "claude.exe", "Put the task in Claude", "Which file?", "Analysis.md"),
                ("outlook.exe", "chrome.exe", "Put that reference into the invoice", "Which reference?", "Beacon"),
                ("code.exe", "codex.exe", "Enter the task in Codex", "Which project?", "Pine")):
            with self.subTest(source=source, target=target):
                self.editor()
                self.page.app = source
                self.job = pilot.TerpPilot(rig.Driver(self.page), self.brain, lambda *a: False)
                self.assertEqual(self.request(order, [dict(do="ask", say=question)]), "ask")
                self.editor()
                self.page.at = dict(pid=2, window_id=12)
                self.page.app = target
                if target in pilot.reflex.BROWSERS:
                    self.page.url = "https://other.example/form"
                    self.page.rows[1]["web"] = True
                self.request(value, [dict(do="set", id=1, value=value), dict(do="answer", say="Entered.")])
                self.assertEqual(self.page.rows[1]["value"], value)

    def test_names_that_begin_with_an_order_word_are_private_too(self):
        for name in ("Mark Strong", "Open House.pdf", "Search Summer Plans.pdf"):
            with self.subTest(name=name):
                self.assertEqual(self.request("Make a project sheet", [dict(do="ask", say="What name goes on it?")]), "ask")
                self.request(name, [dict(do="go", url="https://www.google.com/search?q=" + pilot.quote(name))])
                self.assertFalse(self.out + self.page.did)
        self.assertEqual(self.request("Search Google for Maya Lindholm", [GO]), "done")
        self.assertEqual([url.casefold() for url in self.out], ["https://www.google.com/search?q=maya+lindholm"])

    def test_answer_is_never_a_public_query(self):
        self.page.url = "https://www.google.com/"
        self.enterContext(patch.object(pilot, "HOST", pilot.HOST | {"tool", "sitesearch"}))
        for question, answer in (("Who is it for?", "Anna Orchid"), ("Which folder?", r"C:\Workshop\Orchid"),
                                 ("Which file?", "Orchid.txt")):
            for step in (dict(do="go", url="https://www.google.com/search?q=" + pilot.quote(answer)),
                         dict(do="tool", name="web_search", args=dict(query=answer)),
                         dict(do="think", needs="web"), dict(do="sitesearch", text=answer)):
                with self.subTest(question=question, step=step):
                    self.job = pilot.TerpPilot(None, self.brain, lambda *a: self.out.append("approval") or False)
                    self.job.services["tool"] = self.job.services["sitesearch"] = lambda s, w: self.out.append(s) or "found"
                    self.talk.clear()
                    self.out.clear()
                    self.page.did.clear()
                    self.assertEqual(self.request("Prepare my project sheet", [dict(do="ask", say=question)]), "ask")
                    self.assertIn(self.request(answer, [step]), ("ask", "fail"))          # fail: this brain would only ask the same again
                    self.assertFalse(self.job.steps)
                    self.assertFalse(self.out + self.page.did)

    def test_page_jobs_after_a_question(self):
        for order, question, label, value in (
                ("Add a task in Todoist", "What should it say?", "Task", "buy milk"),
                ("Put this in my shopping cart", "Which size?", "Size", "large"),
                ("Search for a laptop on Amazon", "How big?", "Search Amazon", "15 inch"),
                ("Write to Tom in Slack web", "What should I say?", "Message Tom", "I'm late"),
                ("Log this bug on our board", "Which project?", "Project", "Atlas"),
                ("Add this to my cart", "Which item?", "Search store", "kettle"),
                ("Fill in this order form", "Where to?", "Address", "12 Cedar Street")):
            for step in (dict(do="set", id=1, value=value), dict(do="type", text=value)):
                with self.subTest(order=order, step=step):
                    self.out.clear()
                    self.job = pilot.TerpPilot(None, self.brain, lambda *a: False)
                    self.page.rows[1]["label"] = label
                    self.page.url = "https://shop.example/"
                    # Force the question rather than taking an immediate search shortcut.
                    with patch.object(self.job, "reflex", return_value=None):
                        self.assertEqual(self.request(order, [dict(do="ask", say=question)]), "ask")
                    self.page.url += "next/"
                    self.request(value, [step, dict(do="answer", say="Entered.")])
                    self.assertEqual(self.out, [value])

    def test_answer_to_a_web_order_can_complete_the_lookup(self):
        for order, question, answer in (("Open the website", "Which one?", "YouTube"),
                                        ("Find me flights to Berlin", "From where?", "Boston"),
                                        ("Search for a table near me", "Which city?", "Vienna")):
            with self.subTest(order=order):
                self.out.clear()
                self.job = pilot.TerpPilot(None, self.brain, lambda *a: False)
                with patch.object(self.job, "reflex", return_value=None):
                    self.assertEqual(self.request(order, [dict(do="ask", say=question)]), "ask")
                url = f"https://www.google.com/search?q={answer}"
                self.request(answer, [dict(do="go", url=url)])
                self.assertEqual(self.out, [url])

    def test_public_questions_are_not_limited_to_a_list_of_lookup_verbs(self):
        for order, question, answer in (("Is it going to rain?", "In which town?", "Linz"),
                                        ("Will the roads be icy on my drive to Chicago?", "What time are you leaving?", "Around 6 a.m."),
                                        ("Check the reviews", "Of which product?", "Sony WH-1000XM6"),
                                        ("What does it cost?", "Which one?", "the Lego Titanic"),
                                        ("Get me directions", "Where to?", "Vienna airport"),
                                        ("Show me pictures", "Of what?", "red pandas"),
                                        ("Download the driver", "For which card?", "RTX 5090"),
                                        ("Read me the news", "About what?", "Formula 1")):
            with self.subTest(order=order):
                self.job = pilot.TerpPilot(None, self.brain, lambda *a: False)
                with patch.object(self.job, "reflex", return_value=None):
                    self.assertEqual(self.request(order, [dict(do="ask", say=question)]), "ask")
                    self.assertEqual(self.request(answer, [dict(do="think", needs="web")]), "think")

    def test_unqualified_drive_still_means_personal_storage(self):
        self.assertEqual(self.request("What is taking up space on my drive?", [dict(do="ask", say="Which drive?")]), "ask")
        self.request("Orchid", [dict(do="think", needs="web")], [dict(do="ask", say="Which folder on Orchid?")])
        self.assertIn("Which folder on Orchid?", self.talk[-1])
        self.assertFalse(self.out)

    def test_new_order_instead_of_an_answer(self):
        for order in ("Open YouTube", "play some jazz", "how tall is Everest"):
            with self.subTest(order=order):
                self.job = pilot.TerpPilot(None, self.brain, lambda *a: False)
                self.assertEqual(self.request("Make a project sheet", [ASK]), "ask")
                if order == "Open YouTube":
                    self.assertEqual(self.request(order, [dict(do="think", needs="web")]), "done")
                    self.assertEqual(self.out, [pilot.reflex.HOMES["youtube"]])
                else:
                    self.assertEqual(self.request(order, [dict(do="think", needs="web")]), "think")

    def test_ordinary_address_is_not_a_web_query(self):
        self.assertEqual(self.request("Put it in my calendar", [dict(do="ask", say="Which day?")]), "ask")
        url = "https://calendar.google.com/calendar/r/day/friday"
        self.request("Friday", [dict(do="go", url=url)])
        self.assertEqual(self.out, [url])

    def test_earlier_answer_kept_out_of_search_after_another_question(self):
        self.assertEqual(self.request("Make a project sheet", [dict(do="ask", say="Which customer?")]), "ask")
        self.assertEqual(self.request("Anna Orchid", [dict(do="ask", say="Which title?")]), "ask")
        self.request("Atlas", [GO], [dict(do="set", id=1, value="Atlas"), dict(do="answer", say="Entered.")])
        self.assertEqual(self.out, ["Atlas"])

    def test_repeated_public_lookup_stops_without_a_made_up_question(self):
        self.assertEqual(self.request("Make a project sheet", [ASK]), "ask")
        self.assertEqual(self.request("Anna Orchid", [GO], [GO]), "fail")
        self.assertFalse(self.out + self.page.did)

    def test_an_order_to_correspond_can_still_choose_mail_or_chat(self):
        self.enterContext(patch.object(pilot, "HOST", pilot.HOST | {"mail", "chat"}))
        for goal, question, answer, channel in (("Send this to Anna", "Which Anna?", "Anna King", "mail"),
                                                  ("Let Sam know I'm late", "Slack or Discord?", "Discord", "chat"),
                                                  ("Reply that I am coming", "To which one?", "The one from Eva", "mail")):
            with self.subTest(goal=goal):
                self.job = pilot.TerpPilot(None, self.brain, lambda *a: False)
                self.out.clear()
                self.job.services[channel] = lambda s, w: self.out.append(s["do"]) or "drafted"
                self.assertEqual(self.request(goal, [dict(do="ask", say=question)]), "ask")
                self.request(answer, [dict(do=channel, act="write" if channel == "mail" else "send", text="Draft"), dict(do="answer", say="Ready.")])
                self.assertEqual(self.out, [channel])

    def test_site_search_stays_on_the_site(self):
        self.enterContext(patch.object(pilot, "HOST", pilot.HOST | {"sitesearch"}))
        self.job.services["sitesearch"] = lambda s, w: self.out.append((w.url, s["text"])) or "found"
        self.assertEqual(self.request("Add this to my shopping cart", [dict(do="ask", say="Which item?")]), "ask")
        self.request("Kettle", [dict(do="sitesearch", text="Kettle"), dict(do="answer", say="Found.")])
        self.assertEqual(self.out, [("https://shop.example/", "Kettle")])

    def test_private_answer_can_be_used_in_the_active_mail_or_chat_program(self):
        for app in ("thunderbird.exe", "slack.exe", "discord.exe", "outlook.exe"):
            with self.subTest(app=app):
                self.editor()
                self.page.app = app
                self.job = pilot.TerpPilot(None, self.brain, lambda *a: False)
                self.job.hands = rig.Driver(self.page)
                self.assertEqual(self.request("Write a draft here", [dict(do="ask", say="What should I write?")]), "ask")
                self.request("Meet here at noon", [dict(do="set", id=1, value="Meet here at noon"), dict(do="answer", say="Entered.")])
                self.assertEqual(self.page.rows[1]["value"], "Meet here at noon")

    def editor(self):
        self.page = rig.Native(dict(role="Edit", label="Project"), dict(role="Edit", label="Build"),
                               app="Editor.exe", title="Project settings", url="")
        self.job.hands = rig.Driver(self.page)
        self.desk.current = lambda: self.page

    def test_folder_answer_resumes_both_edits(self):
        self.editor()
        ask = dict(do="ask", say="Which folder is demo-cli in?")
        self.assertEqual(self.request("Set Project to the demo-cli folder and Build to Debug.", [ask]), "ask")
        self.request("It's on my desktop, demo-cli", [dict(do="set", id=1, value="Desktop/demo-cli"),
                                                     dict(do="set", id=2, value="Debug"),
                                                     dict(do="done", expect=[dict(id=2, value="Debug")])])
        self.assertEqual([r["value"] for r in self.page.body], ["Desktop/demo-cli", "Debug"])

    def test_folder_answer_does_not_turn_the_next_answer_into_a_search(self):
        self.editor()
        self.assertEqual(self.request("Set Project to the file and Build to the build name.", [ASK]), "ask")
        self.assertEqual(self.request("the blue one", [dict(do="ask", say="What name for Build?")]), "ask")
        self.request("Meadow", [dict(do="set", id=2, value="Meadow"), dict(do="answer", say="Ready.")])
        self.assertEqual(self.page.rows[2]["value"], "Meadow")

    def test_search_reply_still_cannot_edit_a_local_field(self):
        self.editor()
        self.assertEqual(self.request("Find my notes about Orchid", [ASK]), "ask")
        self.assertIn(self.request("the blue one", [dict(do="set", id=2, value="Meadow")]), ("ask", "fail"))
        self.assertEqual(self.page.rows[2]["value"], "")

    def test_local_reply_correction(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.assertIn(self.request("the blue one", [GO], [GO], second=lambda: "Google Notes.pdf"), ("ask", "fail"))
        self.assertFalse(self.out + self.page.did)
        self.assertEqual(self.request('Google "Orchid in my notes"', [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=Orchid+in+my+notes"])

    def test_retry(self):
        self.assertEqual(self.request(PRIVATE, [dict(do="look")], [GO], [GO]), "ask")
        self.assertEqual(len(self.brain.prompts), 3)
        self.assertEqual(self.out, [])

    def test_correction(self):
        self.assertEqual(self.request("Look around", [GO], [GO], [GO], second=lambda: PRIVATE), "ask")
        self.assertEqual(self.out, [])
        self.assertEqual(len(self.brain.prompts), 3)

    def test_public_planner(self):
        self.request("Use the public search box to look up Orchid", [GO])
        self.assertEqual(self.out, [GO["url"]])

    def test_new_instruction(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.request("Open the public search page for orchid care",
                     [dict(do="go", url="https://www.google.com/search?q=orchid+care")])
        self.assertEqual(self.out, ["https://www.google.com/search?q=orchid+care"])

    def test_retry_refers_to_local_source(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.assertEqual(self.request("Find it there instead", [GO]), "fail")
        self.assertNotIn(ASK["say"], self.talk[-1])
        self.assertFalse(self.out)

    def test_quoted_topic(self):
        self.assertEqual(self.request('Google "Orchid in my notes"', [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=Orchid+in+my+notes"])

    def test_named_source(self):
        for goal in ("Search meeting notes from yesterday for Project Canary",
                     "Search yesterday's logs for Apollo", "Search yesterday’s logs for Apollo"):
            with self.subTest(goal=goal):
                self.assertEqual(self.request(goal, [GO], [GO]), "ask")
                self.assertFalse(self.out)
        self.assertEqual(len(self.brain.prompts), 6)
        self.assertFalse(pilot.reflex.local_search("Search for piano notes for beginners"))
        self.assertEqual(self.request("Search for piano notes for beginners", [GO]), "done")
        self.assertEqual(self.out, ["piano notes for beginners"])


if __name__ == "__main__":
    unittest.main()
