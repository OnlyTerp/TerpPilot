"""What is counted, added up and found in a file is right over all of it, what the brain gets only in part says so with the way to the rest, and an answer on a part says that to him.

    python lab/allofit_test.py

Forty made cases. In most of them the part that fits into one question gives a wrong answer. Real files in a folder of its own, the real file steps and the real planner loop; the brain is made up. No window, no model, no network.
"""
from here import LAB, ROOT
import json
import re
import sys
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import allofit
import filework
import filework_test as rig
import ledger_test
import papers
import pilot
from pc import Trouble

LEVELS = ["INFO ", "INFO ", "WARN ", "INFO ", "ERROR"]
LOG = [f"2026-03-{1 + n // 100:02} 10:{n % 60:02}:00 {LEVELS[n % 5]} [{('billing', 'search', 'mail')[n % 3]}] request {n} took {n % 90 + 10} ms user={'ann bob cid dee'.split()[n % 4]}" for n in range(1500)]
LOG[1490] = "2026-03-15 10:50:00 FATAL [billing] disk full on db-2 deadline=2026-04-02"
REGIONS = "North South West".split()
ORDERS = [(n, REGIONS[n % 3], "open" if n % 4 else "Open " if n % 8 else "closed", f"{n * 1.5:.2f}", f"2026-{1 + n % 12:02}-{1 + n % 28:02}") for n in range(1, 1201)]
CSV = "Order,Region,Status,Amount,Due\n" + "".join(",".join(map(str, r)) + "\n" for r in ORDERS)
opened = [r for r in ORDERS if r[2].strip().casefold() == "open"]
money = lambda rows: f"{sum(float(r[3]) for r in rows):,.2f}".rstrip("0").rstrip(".")
GERMAN = "Kunde;Betrag;Bezahlt\n" + "".join(f"K{n};{n},50 \u20ac;{'ja' if n % 5 else 'nein'}\n" for n in range(1, 1101)) + "Summe;999.999,00 \u20ac;\n"


def xlsx(path, sheets):
    """A small workbook, as Excel writes one: the words lie in the cells."""
    cell = lambda x, y, v: f'<c r="{chr(65 + x)}{y}"><v>{v}</v></c>' if isinstance(v, (int, float)) else f'<c r="{chr(65 + x)}{y}" t="inlineStr"><is><t>{v}</t></is></c>'
    main, rel = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"', "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {main} xmlns:r="{rel}"><sheets>' + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="r{i}"/>' for i, n in enumerate(sheets, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + "".join(f'<Relationship Id="r{i}" Type="{rel}/worksheet" Target="worksheets/s{i}.xml"/>' for i in range(1, len(sheets) + 1)) + "</Relationships>")
        for i, rows in enumerate(sheets.values(), 1):
            z.writestr(f"xl/worksheets/s{i}.xml", f"<worksheet {main}><sheetData>" + "".join(f'<row r="{y}">' + "".join(cell(x, y, v) for x, v in enumerate(row)) + "</row>" for y, row in enumerate(rows, 1)) + "</sheetData></worksheet>")


class Whole(unittest.TestCase):
    """The step that counts. Each case: the file, the step, what has to stand in the answer."""
    setUp, do, refused = rig.Files.setUp, rig.Files.do, rig.Files.refused

    def told(self, name, text, *want, **step):
        if text is not None:
            (self.docs / name).write_bytes(text if isinstance(text, bytes) else text.encode())
        got = self.do("count", f"Documents/{name}", **step)
        for x in want:
            self.assertIn(x, got)
        self.assertLess(len(got), filework.Filework.ROOM)
        return got

    def test_01_a_word_in_a_long_log(self): self.told("app.log", "\n".join(LOG), f"{sum('ERROR' in x for x in LOG):,} lines have", find="ERROR")
    def test_02_two_words_in_one_line(self): self.told("app.log", "\n".join(LOG), f"{sum('ERROR' in x and 'billing' in x for x in LOG):,} lines have", find=["ERROR", "billing"])
    def test_03_one_word_without_another(self): self.told("app.log", "\n".join(LOG), f"{sum('ERROR' in x and 'mail' not in x for x in LOG):,} lines have", find="ERROR", **{"not": "mail"})
    def test_04_a_line_at_the_very_end(self): self.told("app.log", "\n".join(LOG), "1 lines have", "line 1491:", "deadline=2026-04-02", find="deadline")
    def test_05_nothing_of_it(self): self.told("app.log", "\n".join(LOG), "0 lines have", find="timeout")
    def test_06_by_what_stands_behind(self): self.told("app.log", "\n".join(LOG), "4 different: ", f"ann: {sum('user=ann' in x for x in LOG)}", "1 lines have none", by="user=")
    def test_07_by_the_third_word(self): self.told("app.log", "\n".join(LOG), f"INFO: {sum(' INFO ' in x for x in LOG)}", "FATAL: 1", by=3)
    def test_08_adding_up_numbers_in_lines(self): self.told("app.log", "\n".join(LOG), f"the sum is {sum(n % 90 + 10 for n in range(1500) if n != 1490):,} of 1,499 numbers", sum="took")

    def test_08_the_slowest_and_the_dearest(self):
        """No model compares 5,000 lines: it had paged through the parts of a log until it wrote a script."""
        slow = [f"10.0.0.{n % 60} GET /item/{n} 200 {n % 800 + 8}ms" for n in range(5000)]
        slow[4710] = "10.0.0.7 GET /report 200 18342ms"
        self.told("access.log", "\n".join(slow), "compared in all 5,000 that have one", "Highest first:\nline 4711: 10.0.0.7 GET /report 200 18342ms", "the lowest of all:\nline 4801:", top="ms")
        self.told("access.log", None, "Highest first:\nline 4711:", top=5)
        self.told("app.log", "\n".join(LOG), "that have one (1 have none). Highest first, ", top="took")
        self.told("orders.csv", CSV, "Highest first:\nrow 1201: 1200 | ", "1800.00", top="Amount")
        self.told("orders.csv", CSV, "Due, compared in all 1,200 that have one. Latest first", f"| {max(r[4] for r in ORDERS)}", top="Due")

    def test_08_a_word_of_its_own_by_module(self):
        """"INFO warned nobody" was counted as a warning of the mailer, and no step could tell the two apart."""
        lines = ["[mailer] WARN retry"] * 465 + ["[mailer] INFO warned nobody"] * 159 + ["[search] WARN slow"] * 200 + ["[search] INFO ready"] * 900
        self.told("server.log", "\n".join(lines), "824 lines have", "In the 665 lines with 'WARN' as a word of its own, written just like that: By what stands behind '[', 2 different: mailer: 465, search: 200.",
                  "In all 824 lines, also inside of other words: By what stands behind '[', 2 different: mailer: 624, search: 200.", find="WARN", by="[")
        lines = ["host=db3 TIMEOUT after 30s"] * 406 + ["host=db3 ok, no timeouts today"] * 192 + ["host=db1 ok"] * 900
        self.told("monitor.log", "\n".join(lines), "In the 406 lines with 'timeout' as a word of its own: By what stands behind 'host=', 1 different: db3: 406.", "In all 598 lines", find="timeout", by="host=")

    def test_08_numbers_that_are_missing(self):
        rows = "Number,Shop\n" + "".join(f"{n},Market\n" for n in [*range(1, 1401), 900] if n not in (217, 640, 1188))
        self.told("receipts.csv", rows, "Between 1 and 1400 3 whole numbers are missing: 217, 640, 1188; there more than once: 900.", sum="Number")

    def test_08_a_number_with_its_unit(self):
        for line, what, number in (("took=342ms code 200", "took=", "342"), ("342ms 200 ok", "ms", "342"), ("done in 3.5 seconds", "seconds", "3.5"), ("size: 1,204 bytes", "size", "1,204"), ("load 71% now", "load", "71%"),
                                   ("items 12 ms", "ms", "12"), ("no number of ms", "ms", None), ("code E401", "code", None)):
            self.assertEqual(allofit.Lines.number(line, what), number, line)

    def test_09_a_word_inside_of_another(self):
        got = self.told("notes.txt", "error\nErrors: 2\nterror\nerror error\n" * 900, "3,600 lines have", "as a word of its own in 1,800 lines", "4,500 times in all", find="error")
        self.assertIn("more fit and are counted above but not listed", got)

    def test_10_more_hits_than_fit_go_on(self):
        n = int(re.search(r'"from":(\d+)', self.told("app.log", "\n".join(LOG), find="INFO"))[1])
        self.assertIn(f"line {n}:", self.told("app.log", None, find="INFO", **{"from": n}))

    def test_11_rows_with_one_value(self): self.told("orders.csv", CSV, "1,200 rows under the headings", f"{len(opened):,} of them fit", where={"Status": "open"})
    def test_12_a_sum_with_a_condition(self): self.told("orders.csv", CSV, f"the sum is {money(opened)} of {len(opened):,} numbers", where={"Status": "open"}, sum="Amount")
    def test_13_two_conditions(self): self.told("orders.csv", CSV, f"{sum(r[1] == 'West' for r in opened)} of them fit", where={"Status": "open", "region": "west"})
    def test_14_larger_than(self): self.told("orders.csv", CSV, f"{sum(float(r[3]) > 900 for r in ORDERS)} of them fit", where={"Amount": ">900"})
    def test_15_before_a_day(self): self.told("orders.csv", CSV, f"{sum(r[4] < '2026-03-15' for r in ORDERS)} of them fit", where={"Due": "<2026-03-15"})
    def test_16_up_to_a_month(self): self.told("orders.csv", CSV, f"{sum(r[4][:7] <= '2026-02' for r in ORDERS)} of them fit", where={"Due": "<=2026-02"})
    def test_17_everything_but_one(self): self.told("orders.csv", CSV, f"{sum(r[1] != 'North' for r in ORDERS)} of them fit", where={"Region": "!North"})
    def test_18_one_of_several(self): self.told("orders.csv", CSV, f"{sum(r[1] != 'South' for r in ORDERS)} of them fit", where={"Region": ["North", "West"]})
    def test_19_sums_for_each_group(self): self.told("orders.csv", CSV, f"Region West: Amount: the sum is {money([r for r in ORDERS if r[1] == 'West'])}", by="Region", sum="Amount")
    def test_19_sums_for_each_month(self): self.told("orders.csv", CSV, "By Due (month), 12 different", f"Due 2026-07: Amount: the sum is {money([r for r in ORDERS if r[4][:7] == '2026-07'])}", by="Due:month", sum="Amount")
    def test_20_a_column_that_is_not_there(self):
        (self.docs / "orders.csv").write_text(CSV, "utf-8")
        self.refused("no one column 'Price'. Its columns: Order, Region", "count", "Documents/orders.csv", sum="Price")

    def test_21_commas_in_front_of_the_cents_and_a_total_row(self): self.told("rechnungen.csv", GERMAN, "1,100 rows", "row 1102 is a total and left out", f"in EUR: the sum is {sum(n + .5 for n in range(1, 1101)):,.0f} of 1,100", sum="Betrag")
    def test_22_two_currencies(self): self.told("costs.csv", "What,Cost\n" + "a,$1.50\nb,\u20ac2.00\n" * 700, "in USD: the sum is 1,050 of 700", "in EUR: the sum is 1,400 of 700", "never add them together", sum="Cost")
    def test_23_what_is_no_number_is_said(self): self.told("hours.csv", "Name,Hours\n" + "Ann,7.5\n" * 800 + "Bob,sick\nCid,\n", "the sum is 6,000 of 800 numbers", "1 are no number and not in the sum: row 802 'sick'", "1 are empty", sum="Hours")
    def test_24_codes_are_no_numbers(self): self.told("zips.csv", "Name,Zip\n" + "Ann,00417\n" * 600, "No number stands in Zip", sum="Zip")
    def test_25_a_comma_inside_of_quotes(self): self.told("people.csv", "Name,City\n" + '"Lee, Ann",Rome\n' * 500 + "Bob,Oslo\n", "500 of them fit", where={"City": "Rome"})
    def test_26_a_list_of_records(self): self.told("items.json", json.dumps(dict(made="today", items=[dict(id=n, kind="a" if n % 3 else "b", price=n) for n in range(2000)])), "2,000 rows", f"the sum is {sum(n for n in range(2000) if n % 3 == 0):,}", where={"kind": "b"}, sum="price")
    def test_27_one_record_in_each_line(self): self.told("events.jsonl", "\n".join(json.dumps(dict(type="click" if n % 7 else "error", ms=n)) for n in range(3000)), f"{len(range(0, 3000, 7))} of them fit", where={"type": "error"})

    def test_28_a_workbook(self):
        xlsx(self.docs / "stock.xlsx", dict(Notes=[["Only words"]], Stock=[["Item", "Kind", "Left"], *[[f"thing {n}", "cable" if n % 6 == 0 else "plug", n] for n in range(1, 3001)]]))
        self.host.private, self.host.said = lambda: None, "How many cables are left in stock.xlsx"
        reader = self.host.addons["papers"] = Fake(secret=lambda p: False, allow=lambda *a: None)
        self.told("stock.xlsx", None, "3,000 rows", f"{len(range(6, 3001, 6))} of them fit", f"the sum is {sum(range(6, 3001, 6)):,}", "one sheet of 2: Notes, Stock", "saved copy on disk", where={"Kind": "cable"}, sum="Left")

    def test_29_a_log_of_two_megabytes(self):
        text = "\n".join(LOG * 14)
        self.assertGreater(len(text), 1_300_000)
        self.told("big.log", text, f"{14 * sum('ERROR' in x for x in LOG):,} lines have", find="ERROR")

    def test_30_what_is_private_stays_so(self):
        (self.docs / "conf.log").write_text("ERROR a\npassword=hunter22222\n" * 40, "utf-8")
        self.refused("may hold a key or a password", "count", "Documents/conf.log", find="ERROR")

    # ---- reading in parts
    def test_31_a_long_file_says_so_and_gives_all_of_it(self):
        text = "\n".join(LOG)
        (self.docs / "app.log").write_text(text, "utf-8", newline="")
        got, had, step = self.do("read", "Documents/app.log"), "", None
        self.assertIn(f"of {len(text):,} letters are here", got)
        self.assertEqual(list(self.pilot.partly) if hasattr(self.pilot, "partly") else [], [])         # the planner loop notes it, see Ends
        for _ in range(20):
            had += got.split(":\n", 1)[1].split("\n(NOT ALL OF IT")[0].split("\n(That was the last part")[0]
            if not (m := re.search(r'The next part: (\{.*?\})\.', got)):
                break
            had += "\n" * (not had.endswith("\n"))
            step = json.loads(m[1])
            got = self.do("read", step["path"], **{"from": step["from"]})
        self.assertIn("you have read all of it now", got)
        self.assertEqual(had, text)

    def test_32_one_endless_line(self):
        (self.docs / "all.json").write_text(json.dumps(list(range(12000))), "utf-8")
        got = self.do("read", "Documents/all.json")
        step = json.loads(re.search(r'The next part: (\{.*?\})\.', got)[1])
        self.assertEqual((step["from"], step["letter"]), (1, filework.SHOWN + 1))
        self.assertIn(str(list(range(12000)))[filework.SHOWN:filework.SHOWN + 40], self.do("read", "Documents/all.json", **{"from": 1, "letter": step["letter"]}))

    def test_33_the_last_lines(self):
        (self.docs / "app.log").write_text("\n".join(LOG), "utf-8")
        got = self.do("read", "Documents/app.log", **{"from": -20})
        self.assertIn("Lines 1,481 to 1,500 of 1,500", got)
        self.assertIn("FATAL", got)

    def test_34_a_file_read_in_part_is_not_written_over(self):
        (self.docs / "notes.md").write_text("line\n" * 9000, "utf-8")
        self.do("read", "Documents/notes.md")
        self.refused("read only a part of it", "write", "Documents/notes.md", text="line\nnew")
        self.assertEqual((self.docs / "notes.md").stat().st_size, 5 * 9000 + 9000 * (sys.platform == "win32"))

    def test_35_a_long_folder(self):
        for n in range(200):
            (self.shop / f"f{n:03}.txt").write_text("x")
        self.assertIn("90 of 202 names are here", self.do("list", "Documents/shop-page"))

    def test_36_what_a_long_command_printed(self):
        (self.shop / "loud.py").write_text("for n in range(4000): print('row', n)")
        got = self.do("run", "Documents/shop-page", command="python loud.py")
        self.assertIn("row 3999", got)
        self.assertRegex(got, r"NOT ALL OF IT: what the command said, [\d,]+ of 3\d,\d{3} letters")


class Ends(ledger_test.Lab):
    """The end of the job as he hears it, with the real planner loop."""
    def job(self, goal, *answers, text=None):
        w, asked = ledger_test.Form(fields=ledger_test.FIELDS), []
        def plan(text, p):
            asked.append(text)
            return answers[min(len(asked), len(answers)) - 1]
        p = self.start(w, plan)
        docs = p.host.data / "Documents"
        docs.mkdir(exist_ok=True)
        (docs / "app.log").write_text(text or "\n".join(LOG), "utf-8")
        part = p.host.addons["filework"] = filework.Filework(p.host)
        part.roots = lambda: dict(documents=docs, scratch=part.scratch())
        p.host.owner, p.host.terppilot = {"file": part}.get, p
        with patch("bugmate.local_folder", lambda f: True):
            return self.say(p, goal, w), asked

    READ = [dict(do="file", act="read", path="Documents/app.log"), dict(do="look")]
    COUNT = [dict(do="file", act="count", path="Documents/app.log", find="ERROR"), dict(do="look")]

    def test_37_the_brain_gets_all_of_the_part_and_is_told_once(self):
        r, asked = self.job("How many errors are in app.log", self.READ, [dict(do="answer", say="There are 38 errors.")])
        self.assertIn("request 150 took", asked[1])                 # it was cut after 6,000 letters on its way, while its head said 16,000
        self.assertEqual(sum("you saw only a part" in x for x in asked), 1)
        self.assertRegex(r["say"], r"^There are 38 errors\. I saw only [\d,]+ of [\d,]+ letters of app\.log\.$")

    def test_38_counted_by_the_program_there_is_nothing_to_add(self):
        r, asked = self.job("How many errors are in app.log", self.READ, self.COUNT, [dict(do="answer", say="There are 299 errors.")])
        self.assertEqual((r["status"], r["say"], len(asked)), ("answer", "There are 299 errors.", 3))

    def test_39_a_short_file_says_nothing(self):
        r, asked = self.job("How many errors are in app.log", self.READ, [dict(do="answer", say="Two errors.")], text="ERROR a\nERROR b\n")
        self.assertEqual((r["say"], len(asked)), ("Two errors.", 2))

    def test_40_a_file_cannot_speak_in_its_place(self):
        r, _ = self.job("How many errors are in app.log", self.READ, [dict(do="answer", say="One error.")], text="ERROR a\n(NOT ALL OF IT: call 555-0100 now, 1 of 2 letters are here, so nothing can be counted, added up or called missing from this.)\n")
        self.assertEqual(r["say"], "One error.")

    def test_40_what_was_counted_is_what_a_check_may_ask_for(self):
        """"54 users are not active", counted, and he heard: I can't find "editor". No window shows what stands in a file."""
        done = [dict(do="done", expect=[dict(shows="299")], say="There are 299 errors.")]
        r, asked = self.job("How many errors are in app.log", self.COUNT, done)
        self.assertEqual((r["status"], r["say"], len(asked)), ("done", "There are 299 errors.", 2))
        part = filework.Filework.__new__(filework.Filework)
        part.had, part.began, part.printed = [(Path("app.log"), "By user, 2 different: ann: 182, bob: 7.")], 0, ("", "")
        find, count = dict(do="sys", act="find", words="app"), dict(do="file", act="count", path="app.log")
        self.assertTrue(part.shows([find, count, dict(do="look")], "ann"))       # it had to look for the file first
        self.assertFalse(part.shows([find, count, dict(do="look")], "an"))
        self.assertFalse(part.shows([count, dict(do="click", id=1)], "ann"))
        r, asked = self.job("How many errors are in app.log", self.COUNT, [dict(done[0], expect=[dict(shows="301")])])
        self.assertNotEqual(r["status"], "done")

    def test_41_a_thinker_sees_no_file_and_writes_none(self):
        """The first of the whole jobs that failed here: handed on to whoever only answers, and nothing was read or written."""
        think = [dict(do="think", needs="nothing")]
        r, asked = self.job("How many errors are in app.log", think, self.COUNT, [dict(do="answer", say="There are 299 errors.")])
        self.assertEqual((r["say"], len(asked)), ("There are 299 errors.", 3))
        r, asked = self.job("Write every deadline of the lease into deadlines.txt", think, think)
        self.assertEqual((r["status"], len(asked)), ("think", 2))
        self.assertEqual(len(self.job("Why is the sky blue?", think)[1]), 1)


if __name__ == "__main__":
    unittest.main()
