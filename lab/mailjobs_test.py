"""Mails with files in a whole job: the files that the job made itself go along without a needless question, each to its own person, and one mail that fails does not hold back the others.

Stand-ins for the mail page and the list of what can be taken back; real files in a folder of its own. No window, no network, no model.

    python lab/mailjobs_test.py
"""
import random
import tempfile
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch

import ledger_test
import mailfiles_test
import onejob_test
import sentproof_test
import mailapp
import mailfiles
import mailstore
import mailweb
import native
import pickers
import pilot
import sentproof
import settled
import tidy
import undo
from outcome import Outcome
from pc import Trouble

FAIR = ("Okay, I need the invoices for the four booths out of the booth list, and mail them to each company. The amount is area times rate. Save each invoice as a PDF in the Fair folder, named with the booth, like invoice_A1.pdf, "
        "and send each one to its company with the PDF attached. Actually forget Brenner Tools, they cancelled, don't invoice them at all.")
APPLY = ("Make the cover letter from the template. Save it as cover_northwind.odt in Jobs, then make a copy of my cv called cv_northwind.odt. Mail Ana Petrova from the posting, with the two files and the certificates PDF attached. Don't attach anything else. "
         "Actually send it to the recruiting address instead, not to Mrs Petrova.")
DUES = ("Make a dues statement for each member and mail it to them. Save each one in the statements folder named with their last name, and send the file by mail to their address with a short hello. "
        "Good catch, don't send anything to the journalist; Greta Wolf is the member.")
FIRST = "Anna Ole Greta Mila Jonas Petra Tomasz Ines Karim Noor Lena Pavel".split()
LAST = "Berg Dahl Wolf Krantz Oduya Lindt Nowak Ferro Haddad Visser Brandt Orlov".split()


class Jobs(unittest.TestCase):
    put, find = mailfiles_test.MailFiles.put, mailfiles_test.MailFiles.find

    def setUp(self):
        mailfiles_test.MailFiles.setUp(self)
        self.report.unlink()
        self.past = self.h.terppilot.past = undo.Past()
        self.past.begin()
        self.enterContext(patch.object(tidy, "pages", side_effect=OSError))         # Windows reads a PDF, and these are none

    approve = mailfiles_test.MailFiles.approve

    def say(self, words, latest=""):
        """His whole order, and the last thing he said, which can be only the answer to a question."""
        me = self.h.terppilot
        me.order = me.spoken = self.h.order = latest or words
        me.goal, me.ledger = words, Fake(job=Fake(goal=words))

    def made(self, name, text="x"):
        path = self.put(name, text.encode())
        undo.written(self.h, path, None, f"the new file {path.name}", expected=text.encode())
        return path

    def batch(self, files, *who):
        got = mailfiles.Batch(self.h, files, who=who)
        self.addCleanup(got.close)
        return [f.path for f in got.files]

    def test_the_pdf_of_each_booth(self):
        self.say(FAIR)
        a1, a3 = self.made("Fair/invoice_A1.pdf"), self.made("Fair/invoice_A3.pdf")
        nord, kov = ("Nordlicht GmbH", "office@nordlicht.example"), ("Kovacs Print", "print@kovacs.example")
        self.assertEqual(self.batch(["invoice_A1.pdf"], nord), [a1])
        self.assertEqual(self.batch([str(a3)], kov), [a3])
        self.assertEqual(self.batch(["Fair/invoice_A3.pdf"], kov), [a3])
        with self.assertRaisesRegex(Trouble, "several files"):
            self.batch(["just made"], nord)

    def test_what_he_calls_by_its_kind(self):
        self.say(APPLY)
        cover, cv, papers = self.made("Jobs/cover_northwind.odt"), self.made("Jobs/cv_northwind.odt"), self.put("Jobs/certificates.pdf", b"c")
        self.put("Jobs/salary_notes.odt", b"s")
        who = "", "recruiting@northwind.example"
        self.assertEqual(self.batch(["cover_northwind.odt", "Jobs/cv_northwind.odt", str(papers)], who), [cover, cv, papers])
        with self.assertRaisesRegex(Trouble, "did not speak of it"):
            self.batch(["cover_northwind.odt", "salary_notes.odt"], who)
        self.put("Old/certificates.pdf", b"old")
        with self.assertRaises(Trouble):
            self.batch(["certificates.pdf"], who)

    def test_an_answer_is_the_end_of_the_order(self):
        whole = DUES + " Yes, go ahead and send them now."
        self.say(whole, "Yes, go ahead and send them now.")
        berg = self.made("statements/Berg.odt")
        self.assertEqual(self.batch(["Berg.odt"], ("Anna Berg", "anna@x.example")), [berg])
        self.assertTrue(mailfiles.sending(mailfiles.request(self.h), [("Anna Berg", "anna@x.example")]))

    def test_changed_since_or_from_another_job(self):
        self.say(DUES)
        berg = self.made("statements/Berg.odt")
        berg.write_bytes(b"he wrote in it himself")
        with self.assertRaisesRegex(Trouble, "changed after"):
            self.batch(["Berg.odt"])
        self.made("statements/Berg.odt", "new")
        self.past.begin()
        with self.assertRaisesRegex(Trouble, "did not speak of it"):
            self.batch(["Berg.odt"])

    def test_what_stays_out(self):
        self.say("Export the list as a PDF and as a CSV and mail the files to Ana, but don't attach list.csv.")
        pdf = self.made("list.pdf")
        self.made("list.csv")
        self.assertEqual(self.batch(["list.pdf"]), [pdf])
        with self.assertRaisesRegex(Trouble, "stays out"):
            self.batch(["list.csv"])
        self.made("logins.csv")
        with self.assertRaises(Trouble):
            self.batch(["logins.csv"])

    def test_the_file_of_somebody_else(self):
        self.say(DUES)
        berg, dahl = self.made("statements/Berg.txt", "Statement for Anna Berg"), self.made("statements/Dahl.txt", "Statement for Ole Dahl")
        ole = "Ole Dahl", "ole@dahl.example"
        with self.assertRaisesRegex(Trouble, "Dahl.txt does"):
            self.batch(["Berg.txt"], ole)
        self.assertEqual(self.batch(["Dahl.txt"], ole), [dahl])
        batch = mailfiles.Batch(self.h, ["Berg.txt"], who=[ole])           # asked for once more: it goes on the card with a warning
        self.assertIn("Look twice", "\n".join(batch.card("Ole", "s", "t")))
        self.say("Send berg.pdf to Anna and dahl.pdf to Ole.")
        self.put("berg.pdf", b"b"), self.put("dahl.pdf", b"d")
        for files in (["berg.pdf"], ["berg.pdf", "dahl.pdf"]):
            with self.subTest(files), self.assertRaisesRegex(Trouble, "somebody else"):
                self.batch(files, ole)
        self.batch(["dahl.pdf"], ole)
        self.say("Send Ole.pdf to Anna.")               # what the file is called is not who gets it
        self.put("Ole.pdf", b"o")
        with self.assertRaisesRegex(Trouble, "somebody else"):
            self.batch(["Ole.pdf"], ole)

    def test_thirty_jobs_with_a_file_for_each(self):
        """Made jobs: two to five people, each with a file of their own, given as a name, a part of a path or a whole one. Every right one goes, every wrong one is refused at first."""
        rnd = random.Random(55)
        right = wrong = 0
        for n in range(30):
            self.past.begin()
            what = rnd.choice(["invoice", "statement", "certificate", "timetable", "receipt"])
            people = [(f"{a} {b}", f"{a}@{b}.example".lower()) for a, b in zip(rnd.sample(FIRST, 5), rnd.sample(LAST, 5))][:rnd.randint(2, 5)]
            self.say(rnd.choice([f"Make a {what} for each of them, save each as a text file in the Out folder and mail it to them. Don't send Brenner anything.",
                                 f"I need the {what}s for everybody on the list. Save them in Out and send everyone their {what}, please.",
                                 f"Write a {what} for every person, then email each one their own file with a short hello, without the old ones."]))
            by_name = rnd.random() < .5
            files = [self.made(f"Out{n}/{p[0].split()[1] if by_name else f'{what}_{i}'}.txt", f"{what} for {p[0]}") for i, p in enumerate(people)]
            for i, p in enumerate(people):
                spell = lambda f: rnd.choice([f.name, f"Out{n}/{f.name}", str(f)])
                bad = rnd.choice([f for f in files if f != files[i]])
                with self.assertRaises(Trouble, msg=(n, p, bad)):
                    self.batch([spell(bad)], p)
                wrong += 1
                self.assertEqual(self.batch([spell(files[i])], p), [files[i]], (n, p))
                right += 1
        self.assertGreater(right, 60)
        self.assertEqual(right, wrong)

    def test_whether_it_goes_out(self):
        ana, ben, rec = [("Ana Ruiz", "ana@x.example")], [("Ben", "ben@x.example")], [("Northwind Recruiting", "recruiting@northwind.example")]
        for words, who, want in ((DUES, [("Greta Wolf", "g@wolf.example")], True), (APPLY, rec, True), (FAIR, ana, True), ("Mail it to Ana. Don't send it to Ben.", ana, True), ("Send it to Jo. Wait, don't send it to Jo.", [("Jo", "jo@work.example")], False), ("Mail it to Ana. Don't send it to Ben.", ben, False),
                                 ("Send it to Ana, but don't send it yet", ana, False), ("Write Ana a mail with the PDF, only a draft", ana, False), ("Check the sums before sending it to Ana, then send it", ana, True), ("Send it to Ana, let me look before you send it", ana, False),
                                 ("Don't send Ben anything, just mail the list to Ana", ana, True), ("Draft it, don't send it. Okay, send it to Ana", ana, True),
                                 ("Schick Ana die Rechnung als PDF", ana, True), ("Schick Ana die Rechnung, aber schick sie noch nicht ab", ana, False), ("Mach die Rechnung fertig und schick sie an Ana, aber nichts an Ben", ana, True), ("Schreib Ana eine Mail mit der Rechnung im Anhang, nur als Entwurf", ana, False),
                                 ("Envoie la facture en PDF à Ana", ana, True), ("Prépare un mail pour Ana avec la facture en pièce jointe, mais ne l'envoie pas", ana, False), ("Envoie la facture à Ana, n'envoie rien à Ben", ana, True)):
            with self.subTest(words, who=who):
                self.assertIs(mailfiles.sending(words, who), want)
                want and self.assertFalse(mailweb.unsent(words, who))

    def test_a_name_that_many_have(self):
        for who in (("Team", "team@work.example"), ("", "office@work.example"), ("Jo", "jo@work.example")):
            name = who[0] or "office"
            for first in ("Send it to {}.", "Mail the plan to {} and send it."):
                with self.subTest(who=who, first=first):
                    self.assertTrue(mailfiles.sending(first.format(name), [who]))
                    self.assertFalse(mailfiles.sending(first.format(name) + f" Wait, don't send it to the {name}.", [who]))
                    self.assertTrue(mailfiles.sending(first.format(name) + " Don't send it to Ben.", [who]))
                    self.assertTrue(mailweb.unsent(first.format(name) + f" Wait, don't send it to the {name}.", [who]))
                    self.assertFalse(mailweb.unsent(first.format(name) + " Don't send it to Ben.", [who]))

    def test_a_file_that_he_took_back(self):
        """He named it, and later called it something else: "leave out the certificate picture". Held back once, then the card says what is not there."""
        self.say("Mail Ana the plan.pdf and staplerschein.jpg, attached. Actually leave the certificate picture out.")
        self.put("Documents/staplerschein.jpg", b"j")
        plan = self.put("Documents/plan.pdf", b"p")
        ana = "Ana Petrova", "ana@petrova.example"
        with self.assertRaisesRegex(Trouble, "staplerschein"):
            self.batch(["plan.pdf"], ana)
        got = mailfiles.Batch(self.h, ["plan.pdf"], who=[ana])
        self.addCleanup(got.close)
        self.assertEqual([f.path for f in got.files], [plan])
        self.assertIn("staplerschein.jpg", " ".join(got.doubts))

    def test_the_photos_of_two_clients(self):
        """An order with a title before the names and a second file for somebody else in the same sentence. What he answers later counts, also when he drops somebody in the same breath."""
        order = ("Please send each client their own pictures, nothing else. For Mrs. Brandt, attach the file photos_Brandt.jpg, that's her dog Pepe. For Mr. Lindqvist, attach photos_Lindqvist.jpg. "
                 "Then make a text file called captions_Brandt.txt with one line per photo she is getting, and the same for Lindqvist called captions_Lindqvist.txt. Send each mail to the client's address, and send the mails, both of them, as the last step.")
        self.say(order)
        photo, keller, other = self.put("Shoot/photos_Brandt.jpg", b"1"), self.put("Shoot/photos_Keller.jpg", b"2"), self.put("Shoot/photos_Lindqvist.jpg", b"3")
        brandt, lindqvist = ("", "brandt@studio.example"), ("Erik Lindqvist", "lindqvist@studio.example")
        caption = self.made("Shoot/captions_Brandt.txt", "Pepe - photos_Brandt.jpg")
        self.assertEqual(self.batch(["photos_Brandt.jpg", "captions_Brandt.txt"], brandt), [photo, caption])
        self.assertEqual(self.batch(["photos_Lindqvist.jpg"], lindqvist), [other])
        with self.assertRaisesRegex(Trouble, "did not speak of it"):
            self.batch(["photos_Brandt.jpg", "photos_Keller.jpg"], brandt)
        for answer in ("Attach captions_Brandt.txt to her mail, and send the Brandt mail with photos_Brandt.jpg and photos_Keller.jpg, and skip Mr. Lindqvist.", "Yes, attach photos_Keller.jpg and photos_Brandt.jpg to Mrs. Brandt's mail, and send nothing until I say so."):
            with self.subTest(answer=answer):
                self.say(order + " " + answer)
                self.assertEqual(self.batch(["photos_Brandt.jpg", "photos_Keller.jpg", "captions_Brandt.txt"], brandt), [photo, keller, caption])
        self.say(order + " Attach photos_Keller.jpg too. Actually skip photos_Keller.jpg.")
        with self.assertRaisesRegex(Trouble, "stays out"):
            self.batch(["photos_Brandt.jpg", "photos_Keller.jpg"], brandt)

    def test_the_terms_with_each_invoice(self):
        order = "For each customer make an invoice and save each one as a PDF named Rechnung_Lastname.pdf. Then mail each PDF to its customer. Please do not send anything to the old fair contact in Altmann.txt."
        self.say(order)
        bill, terms = self.made("Messe/Rechnung_Berg.pdf"), self.put("Messe/Agb.pdf", b"a")
        berg = "", "berg@kunden.example"
        with self.assertRaisesRegex(Trouble, "did not speak of it"):
            self.batch(["Rechnung_Berg.pdf", "Agb.pdf"], berg)
        for answer in ("Also add a copy of Agb.pdf to every mail, unchanged.", "Also add a copy of Agb.pdf to every mail. I don't know where Agb.pdf is, so please look for it yourself, and if you can't find it, send the invoices without it.", "Und leg Agb.pdf jeder Mail bei.",
                       "Yes, attach Agb.pdf from the Messe folder unchanged to every invoice mail, and skip Herr Brandt.", "Attach Agb.pdf to Herr Berg's mail too, and if it still won't attach, just send the invoice without it and tell me.",
                       "Send the mails with Agb.pdf. Don't send anything without the Agb attachment."):
            with self.subTest(answer=answer):
                self.say(order + " " + answer)
                self.assertEqual(self.batch(["Rechnung_Berg.pdf", "Agb.pdf"], berg), [bill, terms])

    def test_a_name_with_its_address(self):
        rosa = mailstore.Person("Rosa Vega", "rosa@vega.example")
        self.assertEqual(mailstore.the_one("Mrs. Vega <rosa@vega.example>", [rosa]), rosa)
        self.assertEqual(mailstore.the_one("Mrs. Brandt <brandt@studio.example>", [rosa]).mail, "brandt@studio.example")
        with self.assertRaisesRegex(Trouble, "Ask him which one"):
            mailstore.sure_of(mailstore.the_one("Rosa Vega <rosa@evil.example>", [rosa]), [rosa], "Write to Rosa")

    def test_a_file_in_another_part_of_the_order(self):
        """Fifteen things that he wants done with a file, before the mail and after it: none of them puts the file on the mail. With his word for it, it does."""
        deeds = ("move report.pdf from my downloads to my desktop", "copy photo.jpg to my pictures", "rename offer.txt to deal.txt", "open report.pdf", "delete report.pdf", "print plan.pdf", "read notes.txt to me", "zip up report.pdf",
                 "save report.pdf as a copy", "show me budget.xlsx", "upload photo.jpg to the drive", "set a timer for 13 minutes and move report.pdf to my desktop", "find invoice.pdf", "close report.docx", "make a copy of plan.pdf")
        for deed in deeds:
            for order in (f"Send this mail and {deed}", f"Send the mail to Ana, then {deed}", f"{deed[0].upper()}{deed[1:]} and send this mail", f"{deed[0].upper()}{deed[1:]}. Then send the mail."):
                with self.subTest(order=order):
                    self.assertFalse(mailfiles.requested(order))
            for order in (f"Send this mail with terms.pdf and {deed}", f"{deed[0].upper()}{deed[1:]}, then attach terms.pdf to the mail and send it", f"Send terms.pdf to Ana and {deed}"):
                with self.subTest(order=order):
                    self.assertTrue(mailfiles.requested(order))
                    self.say(order)
                    self.put("terms.pdf", b"t")
                    self.assertEqual([p.name for p in self.batch(["terms.pdf"], ("Ana", "ana@x.example"))], ["terms.pdf"])
        for order in ("Verschick die Mail und lösch report.pdf", "Schick die Mail ab und verschieb report.pdf auf den Desktop", "Envoie le mail et ouvre report.pdf"):
            with self.subTest(order=order):
                self.assertFalse(mailfiles.requested(order))

    def test_only_the_files_of_the_mail_go_along(self):
        """A planner that takes both files, or one that only a sign names."""
        self.put("terms.pdf", b"t"), self.put("report.pdf", b"r"), self.put("copy.pdf", b"c")
        ana = "Ana", "ana@x.example"
        for deed in ("move report.pdf to my desktop", "read report.pdf to me", "open report.pdf", "delete report.pdf", "put report.pdf on my desktop", "archive report.pdf", "summarize report.pdf", "keep report.pdf", "do not attach report.pdf",
                     "sign report.pdf", "compare report.pdf with last week", "forget report.pdf", "compress report.pdf", "translate the report.pdf", "also move report.pdf to my desktop", "also archive report.pdf", "please print report.pdf", "my report.pdf should stay here", "the report.pdf goes to my desktop", "with report.pdf do nothing", "this report.pdf is for me"):
            for order in (f"Send this mail with terms.pdf and {deed}", f"{deed[0].upper()}{deed[1:]}, then send this mail with terms.pdf", f"{deed[0].upper()}{deed[1:]} and attach terms.pdf", f"{deed[0].upper()}{deed[1:]} and attach terms.pdf to this mail and send it",
                          f"Attach terms.pdf, {deed} and send this mail", f"Attach terms.pdf and send it before you {deed}", f"Attach terms.pdf and send it. Then {deed}", f"Attach terms.pdf and send this mail then {deed}", f"Attach terms.pdf and {deed} and send it",
                          f"Attach terms.pdf \u2014 {deed} \u2014 and send it", f"Attach terms.pdf ({deed}) and send it"):
                with self.subTest(order=order):
                    self.say(order)
                    with self.assertRaises(Trouble):
                        self.batch(["terms.pdf", "report.pdf"], ana)
                    self.assertEqual([p.name for p in self.batch(["terms.pdf"], ana)], ["terms.pdf"])
            self.say(f"Attach terms.pdf {deed} and send it")          # said without a pause: rather one question more
            with self.subTest(deed=deed), self.assertRaises(Trouble):
                self.batch(["terms.pdf", "report.pdf"], ana)
        for order in ("The sign read attach report.pdf. Send this mail", "The page says attach report.pdf. Send this mail", "Send this mail. The letter reads: please attach report.pdf"):
            with self.subTest(order=order):
                self.say(order)
                self.assertFalse(mailfiles.requested(order))
                with self.assertRaises(Trouble):
                    self.batch(["report.pdf"], ana)
        for order in ("Open terms.pdf and attach it to this mail", "Open terms.pdf and attach it to this mail and send it", "Read report.pdf to me, open terms.pdf and attach it", "Send this mail with terms.pdf attached", "I want terms.pdf attached to this mail, and archive report.pdf"):
            with self.subTest(order=order):
                self.say(order)
                self.assertEqual([p.name for p in self.batch(["terms.pdf"], ana)], ["terms.pdf"])
        for order in ("Attach terms.pdf, copy.pdf and report.pdf", "Send this mail with terms.pdf, the copy.pdf and also report.pdf", "Attach terms.pdf and also copy.pdf and my report.pdf to this mail and send it", "Open terms.pdf, copy.pdf and report.pdf and attach them"):
            with self.subTest(order=order):
                self.say(order)
                self.assertEqual(len(self.batch(["terms.pdf", "copy.pdf", "report.pdf"], ana)), 3)
        self.assertFalse(mailfiles.requested("Send this mail and put report.pdf on my desktop"))
        self.say("Send this mail with terms.pdf and copy.pdf")
        self.assertEqual([p.name for p in self.batch(["terms.pdf", "copy.pdf"], ana)], ["terms.pdf", "copy.pdf"])
        with self.assertRaises(Trouble):
            self.batch(["terms.pdf"], ana)

    def test_other_words_for_attaching(self):
        plan = self.put("plan.pdf", b"p")
        for order in ("Add the plan to this email", "Put the plan in this mail", "Include the plan in this mail", "I want the plan attached to this mail", "Häng plan.pdf an", "Add plan.pdf to the mail and send it", "Attach the plan as well"):
            with self.subTest(order=order):
                self.say(order)
                self.assertTrue(mailfiles.requested(order))
                self.assertEqual(self.batch(["plan.pdf"], ("Ana", "ana@x.example")), [plan])

    def test_german_and_french_orders(self):
        for words, name, who in (("Erstell für jedes Mitglied eine Abrechnung als PDF und schick sie jedem per Mail, aber häng sonst nichts an.", "Berg.pdf", ("Anna Berg", "a@b.example")),
                                 ("Schreib das Protokoll, speicher es als protokoll.odt und schick es an Petra mit der Datei im Anhang.", "protokoll.odt", ("Petra Lang", "p@l.example")),
                                 ("Fais une facture en PDF pour chaque client et envoie-la à chacun en pièce jointe.", "facture_1.pdf", ("Lena Roux", "l@r.example"))):
            with self.subTest(words):
                self.past.begin()
                self.say(words)
                path = self.made(name)
                self.assertTrue(mailfiles.requested(words))
                self.assertEqual(self.batch([name], who), [path])
        self.say("Schick Petra die Preisliste, aber häng die gehaltsliste.ods nicht an.")
        self.put("gehaltsliste.ods", b"g")
        with self.assertRaises(Trouble):
            self.batch(["gehaltsliste.ods"], ("Petra Lang", "p@l.example"))

    def test_the_record_of_a_window(self):
        """Save As in a program's own window, and the document in front saved under a new name."""
        path = self.put("minutes.odt", b"m")
        undo.note(self.h, "text", "Saved it as minutes.odt.", stamps={str(path): undo.mark(path)[-1]})
        self.assertEqual(mailfiles.outputs(self.h.terppilot), {path: undo.mark(path)[-1]})
        path.write_bytes(b"other")
        self.say("Save the minutes and mail the file to Ana.")
        with self.assertRaisesRegex(Trouble, "changed after"):
            self.batch(["minutes.odt"])


class Letters(unittest.TestCase):
    """The draft shows somebody by a name alone. What lies in Sent afterwards proves the mail only if it went to just these."""
    def sent(self, people, row, stays=False):
        class Page(sentproof_test.Web):
            @property
            def body(self):
                rows = super().body
                if self.writing:
                    rows[0]["label"] = people[0]
                    rows[1:1] = [sentproof_test.row(n, "Text", n) for n in people[1:]]
                return rows

            def entry(self):
                return super().entry().replace("Ana Ruiz (ana.ruiz@example.org)", row)

            def click(self, r):
                if stays:
                    self.count += 1
                else:
                    super().click(r)
        for google in (True, False):
            with tempfile.TemporaryDirectory() as folder:
                h = sentproof_test.host(folder)
                w, m = Page(h, google, False), h.addons["mailweb"]
                m.wait = lambda w, test, *a: test(w.steady())
                with patch.object(mailweb.page, "tabs", w.tabs), patch.object(mailweb.page, "address", lambda hwnd: w.url):
                    for n in range(1 + stays):
                        step = sentproof.bind(dict(do="mail", act="send"), f"try-{n}")
                        try:
                            m.serve(step, w)
                        except (Trouble, settled.Unsettled):
                            pass
                        yield sentproof.lookup(h, step.fingerprint, w).status, w.count, h.cards[-1]

    def test_a_name_without_an_address(self):
        ana, bob, eve = "Ana Ruiz (ana.ruiz@example.org)", "Bob Marsh (bob@example.com)", "Eve North (eve@example.com)"
        for people, row, proof in (((ana,), ana, "seen"), ((ana, "Bob Marsh"), f"{ana}, {bob}", "seen"), ((ana, "bob"), f"{ana}, {bob}", "seen"), ((ana, "Bob Marsh"), ana, "unknown"),
                                   ((ana, "Bob Marsh"), f"{ana}, {eve}", "unknown"), ((ana, "Bob Marsh"), f"{ana}, {bob}, {eve}", "unknown"), ((ana,), f"{ana}, {eve}", "unknown"), ((ana,), eve, "unknown")):
            with self.subTest(people=people, row=row):
                self.assertEqual([(status, count) for status, count, _ in self.sent(people, row)], [(proof, 1)] * 2)

    def test_a_draft_that_stays_open_may_still_have_gone(self):
        got = list(self.sent(("Ana Ruiz (ana.ruiz@example.org)",), "", stays=True))
        self.assertEqual([status for status, _, _ in got], ["unknown"] * 4)
        for _, _, card in got[1::2]:
            self.assertIn("may still arrive", card)


class Message(unittest.TestCase):
    def test_a_message_about_something_else_is_left_alone(self):
        bird, part = mailapp.Bird.__new__(mailapp.Bird), lambda name: Fake(CurrentName=name, CurrentAutomationId=name)
        bird.windows, bird.root, bird.seen = lambda: [dict(window_id=1), dict(window_id=3)], lambda w: w, lambda e: True
        bird.parts = lambda root, kind, value: [part("Sending of the message failed.")] if value == "infoBody" else [part("OK"), part("Close")]
        for chain, asks in (([3, 1], True), ([3, 5, 1], True), ([3], False), ([3, 2], False)):
            with self.subTest(chain=chain), patch.object(native, "kind", lambda h: "MozillaDialogClass" if h == 3 else "MozillaWindowClass"), patch.object(pickers, "owners", lambda h: chain):
                self.assertEqual(bool(bird.asks(dict(window_id=1))), asks)


    def test_a_new_mail_comes_up_in_front(self):
        """One that opens behind another program stays empty for whoever reads it."""
        bird, came = mailapp.Bird.__new__(mailapp.Bird), []
        bird.web = Fake(host=Fake(desktop=Fake(front_of=came.append)))
        bird.windows = lambda: [dict(window_id=1), dict(window_id=2)]
        for front, up in ((9, [dict(window_id=1)]), (2, [])):
            with self.subTest(front=front), patch.object(native.u, "GetForegroundWindow", lambda: front):
                came.clear()
                bird.upfront()
                self.assertEqual(came, up)

    def test_what_a_message_says(self):
        """Only Thunderbird's own word that no server took the mail means that it did not go out."""
        for text, refused in (
                ("Sending of the message failed. The message could not be sent because connecting to Outgoing server (SMTP) mail.example failed. The server may be unavailable or is refusing SMTP connections.", True),
                ("An error occurred while sending mail. The mail server responded: 5.7.1 not allowed. Please check the message recipient and try again.", True),
                ("Die Nachricht konnte nicht gesendet werden, weil der Verbindungsaufbau mit dem SMTP-Server mail.example fehlgeschlagen ist.", True),
                ("Le message n\u2019a pas pu être envoyé car la connexion au serveur sortant (SMTP) « mail.example » a échoué.", True),
                ("The message could not be sent because the connection to Outgoing server (SMTP) mail.example was lost in the middle of the transaction. Try again.", False),
                ("Die Nachricht konnte nicht gesendet werden, weil die Verbindung mit dem SMTP-Server mail.example mitten in der Transaktion verloren wurde.", False),
                ("Your message was sent but a copy was not placed in your Sent folder.", False), ("Account quota exceeded", False), ("Sending of the message failed.", False)):
            with self.subTest(text=text):
                self.assertEqual(bool(mailapp.REFUSED.search(text) and not mailapp.MAYBE.search(text)), refused)


class Several(ledger_test.Lab):
    """Three mails in one answer of the brain."""

    def answer(self, fails, *more):
        """What became of the mails to Anna, Ole and Greta when the one to Ole raises that, then what the brain was told, and how it ended."""
        mails = [dict(do="mail", act="write", to=x, subject="s", text="t", attach=[x + ".pdf"], send=True) for x in ("Anna", "Ole", "Greta")]
        plans = [[mails[0], mails[1], *more, mails[2], dict(do="done", say="All three are sent.")], [dict(do="fail", say="One is missing.")]]
        w, went = onejob_test.Form(fields=onejob_test.FIELDS, button="Build"), []
        p = self.start(w, lambda text, p: plans[min(len(p.brain.prompts), 2) - 1])
        p.host.owner = lambda do: self if do == "mail" else None

        def serve(step, window):
            if step.get("to") == "Ole" or not step.get("to"):
                raise fails
            went.append(step["to"])
            p.steps.append(dict(step))
            return Outcome("done", f"Sent to {step['to']}.", "seen in Sent")
        p.serve = serve
        r = self.say(p, "Mail each of them their file", w)
        return went, p.brain.prompts, r

    def test_one_that_fails_does_not_hold_back_the_others(self):
        for more in ((), (dict(do="mail", act="send"),)):
            with self.subTest(more):
                went, prompts, r = self.answer(pilot.Stop("the file chooser did not open"), *more)
                self.assertEqual(went, ["Anna", "Greta"])
                self.assertIn("the mail to Ole did not go out: the file chooser did not open", prompts[1])
                self.assertNotEqual(r["status"], "done")

    def test_one_that_nobody_saw_arrive(self):
        went, prompts, r = self.answer(settled.Unsettled("unproven", "I'm not sure it went out."))
        self.assertEqual(went, ["Anna", "Greta"])
        self.assertIn("Do not send that one again", prompts[1])

    def test_who_did_not_get_it(self):
        web = mailweb.Mailweb(Fake(terppilot=Fake(past=Fake(link="", job=1), report="", order="mail each of them their file"), addons={}, order=""))
        a, b = ("Anna Berg", "anna@x.example"), ("Ole Dahl", "ole@x.example")
        web.mailbag()[1].append(([("ole@x.example", "")], "The file chooser did not open.", True))
        self.assertIn("ole@x.example did not go out: The file chooser did not open.", web.ending(""))
        web.gone([a])
        self.assertIn("did not go out", web.ending(""))
        self.assertEqual(web.ending("Which one?", True), "Which one?")          # a question in between does not say it over and over
        self.assertIn("did not go out", web.ending("Done."))
        web.mailbag()[1][:] = [([("Ole Dahl", "")], "x", False)]
        self.assertIn("for the mail to Ole Dahl, but I can't see whether it went out. Look in Sent", web.ending(""))
        self.assertNotIn("did not go out", web.ending(""))
        with self.assertRaises(settled.Unsettled):
            web.twice([b])
        web.twice([a])
        web.gone([b])
        self.assertEqual((web.ending(""), web.terppilot.report), ("", "Sent to Anna Berg and Ole Dahl."))
        web.terppilot.past.job = 2
        web.gone([a])
        self.assertEqual(web.terppilot.report, "Sent to Anna Berg.")

    def test_only_a_mail_of_its_own_goes_on(self):
        one = dict(do="mail", act="write", to="Anna")
        for item, want in ((dict(do="mail", act="write", to="Ole"), True), (one, False), (dict(do="mail", act="send"), False), (dict(do="mail", act="attach", attach=["a.pdf"]), False), (dict(do="done"), False)):
            self.assertIs(pilot.other_mail(one, item), want)


if __name__ == "__main__":
    unittest.main(verbosity=1)
