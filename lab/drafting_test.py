"""New slides and papers from notes, without Office and without a model.

    python lab/drafting_test.py

The model is a list of answers written here, the program that shows the draft is a stand-in, and the files are real ones. It says that nothing gets into a draft
that the notes do not have, that the files hang together, and that a change and its undo touch only drafts. How the pages look has to be seen by a person.
"""
from here import LAB, ROOT
import json, posixpath, re, sys, tempfile, types
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import native, office, office_stand as stand, pc, undo
import brand, briefing, critic, deckfile, drafting, pack, pageproof, paperfile, story

good, DEVICE = [], types.SimpleNamespace(at=dict(window_id=77, pid=0))


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)
def said(f):
    try: return f()
    except pc.Trouble as e: return f"NO: {e}"


NOTES = """Phones for Harbor Point Dental, Dana Ruiz
41 missed calls a week, counted in January
$1,480 a month, 36 months
go live 3/14, no setup fee if signed by feb 20
repair would cost 9300 up front
Support: TBD
do not promise weekend visits"""


def deck(**more):
    return dict(dict(name="Phones", mood="calm", pages=[
        dict(page="title", title="New phones at Harbor Point Dental by March 14", sub="For Dana Ruiz"),
        dict(page="number", title="The front desk loses calls all week", number="41", label="missed calls a week in January", points=[["Price", "$1,480 a month for 36 months"], ["Repair", "$9,300 up front"]]),
        dict(page="next", title="Sign by February 20 and there is no setup fee", steps=[["Sign the contract", "Dana Ruiz", "February 20"]])], open=["What support costs"]), **more)


class Brain:
    """Answers in turn. The last one is given again."""
    sees = True
    def __init__(self, *answers): self.answers, self.heard = list(answers), []
    def ask(self, text, on_text=None, picture=None, prepare=None, **_):
        if prepare and not prepare(self): return None
        self.heard.append(text)
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return dict(final=a if isinstance(a, str) else json.dumps(a))


def facts():
    n = story.Notes(NOTES)
    for text, bad in [("New phones by March 14", []), ("1480 a month", []), ("$1.48k a month", []), ("$1,840 a month", ["1,840"]), ("Live on April 14", ["April"]), ("Signed by Friday", ["Friday"]), ("Repair costs $9,300", []),
                      ("Call Marcus about it", ["Marcus"]), ("Sign with Dana Ruiz", []), ("19 missed calls", ["19"]), ("Twelve phones", ["twelve"]), ("41 missed calls", []), ("It may work", []), ("Ready in May", ["May"]), ("Live in Q3", ["Q3"]), ("It costs €1,480 a month", ["€"]), ("1 480 a month", [])]:
        got = n.strange(text)
        check(f"{text!r} against the notes", [x.casefold() for x in got] == [x.casefold() for x in bad], got)
    check("things on a page may be counted", not n.strange("Four clinics", 4) and n.strange("Four clinics", 2))
    s = story.settle(deck(), "slides")
    check("a sound story passes", not story.false(s, n) and not story.lost(s, n), (story.false(s, n), story.lost(s, n)))
    check("what is open must be named", story.lost(story.settle(deck(open=[]), "slides"), n) == ["Support"])
    for title, dull in [("Delivery", True), ("Next steps", True), ("New phones are ready by March 14", False)]:
        s = deck(); s["pages"][1]["title"] = title
        check(f"{title!r} as a title", any("is a heading" in x for x in story.poor(story.settle(s, "slides"), n)) == dull)
    s = deck(); s["pages"][2]["steps"][0][0] = "Price to be confirmed"
    check("no blanks on a page", any("is a blank" in x for x in story.poor(story.settle(s, "slides"), n)))
    s = deck(); s["pages"].insert(1, dict(page="quote", words="We love these phones", by="Dana Ruiz"))
    check("a quote must be word for word", "page 2" in story.false(story.settle(s, "slides"), n))
    s = deck(); s["pages"].insert(1, dict(page="chart", title="Calls are lost every week", labels=["Jan", "Feb"], values=[41, 44]))
    check("a chart has only numbers of the notes", "44" in story.false(story.settle(s, "slides"), n)["page 2"])
    check("the writer cannot make up open points", story.meant(["What support costs", "The delivery address", "Whether Dana likes blue"], n, "slides") == ["What support costs"], story.meant(["What support costs", "The delivery address", "Whether Dana likes blue"], n, "slides"))
    rows = story.Notes("first shop: 2023 sales 212k, 2024 268k, on Canal St\nmon 84 tue 112")
    check("a year beside a number stays a year", not rows.strange("212,000 in 2023 and 268k in 2024 on Canal Street, Monday 84"), rows.strange("212,000 in 2023 and 268k in 2024 on Canal Street, Monday 84"))
    long = story.settle(deck(date="Thursday, September 18, 7 pm, in the laundry room of the house"), "slides")
    check("nothing is cut off in the middle of a word", long["date"].endswith("of the house"))
    s = deck(); s["pages"].insert(1, dict(page="compare", title="Search got faster", left=dict(name="Before", points=["41"]), right=dict(name="After", points=["9300"])))
    check("one point on each side is no comparison", any("no comparison" in x for x in story.poor(story.settle(s, "slides"), n)))
    s = deck(); s["pages"].insert(1, dict(page="timeline", title="It takes a while", steps=[["March 14", "Live"], ["36 months", "Contract"], ["41 calls", "Lost"]]))
    check("a duration is no date", any("real one" in x for x in story.poor(story.settle(s, "slides"), n)))
    many = story.Notes(NOTES + "\nsales 212k, 268k, 341k")
    check("a row of numbers that was left out is asked for", any("212k" in x for x in story.weigh(story.settle(deck(), "slides"), many)[1]))
    cost = story.Notes(NOTES + "\nnurse overtime ward 41 last yr 52,000")
    check("one line with a figure that was left out is asked for too", any("52,000" in x for x in story.weigh(story.settle(deck(), "slides"), cost)[1]) and any("52,000" in x for x in story.unsaid(story.settle(deck(), "slides"), cost)))
    trial = story.Notes(NOTES + "\ntrial 6 months from july 1")
    check("a date that is nowhere counts as left out", any("july 1" in x for x in story.unsaid(story.settle(deck(), "slides"), trial)))
    s = story.settle(deck(), "slides")
    for row, gone in [("deposit 9300, 12 of 41 calls", ["12"]), ("41 calls, go live 3/14", []), ("go live 4/14", ["4/14"]), ("missed 1.48k", []), ("don't mention the 77 complaints", []), ("start in 1998", ["1998"]), ("live fri march 14", [])]:
        got = story.unsaid(s, story.Notes(NOTES + "\n" + row))
        check(f"every number and date is in it or named: {row!r}", (row in got) == bool(gone), got)
    sale = story.settle(dict(name="Cake sale", title="Cake sale on May 23 is done", open=[], blocks=[dict(b="checks", head="Before", checks=[["Empty the fridge", "by Thursday"], ["Label 60 boxes from storage", "Lena"]]), dict(b="checks", head="At the end", checks=["Fridge empty", "60 boxes labelled", "Keys back to Ron", "Order placed, takes 5 weeks"])]), "checklist")
    todo = story.Notes("cake sale may 23\nempty fridge by thursday\nlabel 60 boxes from storage Lena\nkeys back to Ron\norder takes 5 weeks")
    check("a title does not call done what is still to come", len(story.states(sale, todo)) == 1 and any("done" in x for x in story.weigh(sale, todo)[1]))
    check("and may if the notes say so", not story.states(sale, story.Notes("cake sale may 23, all done")))
    check("a checklist has every box once", [story.texts([c])[0] for c in sale["blocks"][1]["checks"]] == ["Keys back to Ron", "Order placed, takes 5 weeks"], sale["blocks"])
    versus = dict(page="compare", title="The rent beats the repair", left=dict(name="Rent", points=["$1,480 a month", "41 calls"]), right=dict(name="Repair", points=["$9,300 up front", "41 calls."]))
    s = story.settle(deck(pages=[deck()["pages"][0], versus]), "slides")
    check("what is the same on both sides is not compared", s["pages"][1]["left"]["points"] == ["$1,480 a month"] and s["pages"][1]["right"]["points"] == ["$9,300 up front"], s["pages"][1])
    judge = Brain('{"headlines":[{"n":1,"lines":[4],"true":true},{"n":2,"lines":[],"true":false,"why":"nobody says it wins"},{"n":9,"true":false}],"same":[{"page":2,"words":"$1,480 a month"},{"page":2,"words":"not there"}]}')
    got = story.claimed(lambda q: judge.ask(q)["final"], s, n).said
    check("a headline that says more than the notes is named, and a point that is no difference", len(got) == 2 and got[0].startswith("page 2: the title") and "compares nothing" in got[1], got)
    check("an answer that is no answer accuses nobody", story.claimed(lambda q: "Fine.", s, n) == story.Reading([], [], [], [], None, []))
    school = story.Notes("Schulumbau Info Elternabend 4. März, Frau Brinkmann\nUmbau vom 22. Juni bis Ende Oktober\nTurnhalle zu, Sport im Verein nebenan\nKosten 3,2 Mio, Stadt zahlt alles\nnoch offen: wo parken die Lehrer")
    check("the language of the notes", (school.lang, n.lang, story.Notes(NOTES, "slides in German please").lang) == ("de", "en", "de"))
    check("a German noun is no invented name, a person and a month are", not school.strange("Der Umbau beginnt am 22. Juni und die Eltern erfahren den Zeitplan") and school.strange("Am 22. Mai spricht Frau Lehmann mit der Stadt") == ["22. Mai", "Lehmann"], school.strange("Am 22. Mai spricht Frau Lehmann mit der Stadt"))
    check("the writer is told the language", "is German" in story.rules("slides", school, None, (), False, False) and "is German" not in story.rules("slides", n, None, (), False, False))
    frame = dict(ALL, lang="de", pages=ALL["pages"][:2] + ALL["pages"][-1:])
    with tempfile.TemporaryDirectory() as t:
        said = " ".join(w for page in deckfile.write(frame, Path(t) / "a.pptx") for w in page)
        check("our own words on a page are in that language too", "Noch offen" in said and "Wer" in said and "Still open" not in said and "Who" not in said and b'lang="de-DE"' in pack.Pack(Path(t) / "a.pptx").parts["ppt/slides/slide2.xml"], said)
        said = " ".join(paperfile.write(dict(kind="offer", name="Angebot", mood="calm", seed=0, lang="de", title="Neue Fliesen", sub="", by="", date="", intro="", open=["Der Abfluss"], blocks=[dict(b="text", head="", text="Alles neu.")]), Path(t) / "a.docx"))
        check("on paper as well", "Noch offen" in said and "Angenommen von" in said and "Accepted" not in said, said)
    s = deck(); s["pages"][1]["points"].append(["Levels", "$250 to $2,500"])
    levels = story.Notes(NOTES + "\nlevels 250 name on shirt, 2,500 visit at the company\nquestions to desk@harbor.example\nthe manager wants cloud telephony")
    got = " ".join(story.unsaid(story.settle(s, "slides"), levels))
    check("what a number is for, an address and a whole line are missed too", all(x in got for x in ("visit at the company", "desk@harbor", "cloud telephony")), got)
    flat_ = story.page(dict(page="chart", title="Costs by kind", name="Cost", labels=["A", "B"], values=[5, 7], second=dict(name="Saved", values=[6, 6])))
    check("one number beside every column is no second row", "second" not in flat_)
    def total(rows, text, still=()):
        s = story.settle(dict(name="Offer", title="A new garden", open=list(still), blocks=[dict(b="table", title="Costs", head=["Item", "Price"], rows=rows)]), "offer")
        s = story.closed(s, story.Notes(text)); got = s["blocks"][0]["rows"][-1] if s["blocks"][0].get("added") else None
        check("  and nothing of it is left for the writer", not s["blocks"][0].get("added") or story.opened(s)["blocks"][0]["rows"] == rows)
        return got
    garden = [["Hedge", "720"], ["Terrace", "4,960"], ["Raised beds, 3 at 285 each", "855"], ["Lawn", "990"], ["Soil", "640"]]
    notes_ = "hedge 18 m, 720\nterrace 32 sqm 4,960\nraised beds 3 pieces 285 each = 855\nlawn 110 sqm 990\nsoil away 640"
    check("five prices get their sum", total(garden, notes_) == ["Total", "8,165"], total(garden, notes_))
    check("and it says so if a price is still open", total(garden, notes_, ["The price of the lights"]) == ["Total of these prices", "8,165"])
    check("something taken off makes no sum here", total([["Fence", "1,180"], ["Old wood", "-120"]], "fence 1,180\nold wood -120") is None)
    check("so many pieces at a price each are proven by the count, also as a word", total([["Waiting room", "1,150"], ["Two treatment rooms, 640 each", "1,280"], ["Six doors, 85 each", "510"]], "waiting room 1,150\n2 treatment rooms 640 each = 1,280\ndoors 6 pieces 85 each 510") == ["Total", "2,940"])
    check("water that is off is no discount", total(garden, notes_ + "\nwater off on 2 days, 50 % when we start") == ["Total", "8,165"])
    check("currency and cents stay", total([["A", "$1,200.50"], ["B", "$99.50"]], "a $1,200.50\nb $99.50") == ["Total", "$1,300.00"])
    for rows, text, why in [([["Copper", "1,480"], ["Zinc", "890"]], "gutters copper 1,480 or zinc 890, he must choose", "one or the other"), ([["First hour", "890"], ["Each further hour", "95"]], "first hour 890, each further 95", "by the hour"),
                            ([["Once a week", "65"], ["Every 2 weeks", "80"]], "once a week 65, every 2 weeks 80", "how often"), ([["Work", "$500"], ["Stone", "€300"]], "work $500\nstone €300", "two currencies"),
                            ([["Work", "500"], ["Stone", "300"]], "work 500\nstone 300\nall together 750", "a sum of his own"), ([["Work", "500"], ["Total", "500"]], "work 500", "a total already")]:
        check(f"no sum: {why}", total(rows, text) is None)
    rent = story.Notes("rent now 3,100 a month, he wants 3,900 from may\noffer: 3,400 now, 3,700 from 2028\nseason cost 11,600: parts 5,200, travel 4,900, fees 1,500\nhave 6,300 so far")
    s = story.settle(deck(open=[], pages=[dict(page="title", title="We offer 3,400 a month", sub=""), dict(page="table", title="The rent in two offers", head=["Item", "Landlord's wish", "Our offer"], rows=[["Rent now", "3,100 a month", "3,400"], ["Later", "3,900 from May", "3,700 from 2028"]]),
                                    dict(page="number", title="Parts cost the most", number="11,600", label="for the season", points=[["Parts", "5,200"], ["Travel and fees", "4,900 and 1,500"]]), dict(page="next", title="We ask for a yes", steps=[["Sign the contract", "All members", "next season"]])]), "slides")
    asked = Brain('{"headlines":[],"statements":[{"n":1,"why":"that is the rent today","true":false},{"n":5,"why":"nobody said who","true":false}],"needed":[1]}')
    got = story.claimed(lambda q: asked.ask(q)["final"], s, rent)
    check("a table is read as sentences", "1. Rent now, Landlord\u2019s wish: 3,100 a month" in asked.heard[0] and "5. Sign the contract, who: All members" in asked.heard[0], asked.heard[0][-1500:])
    check("the reader names the cell, the step and the missed line", got.cells == [("page 2", 0, 1), ("page 4", 0, 1)] and got.needed == ["have 6,300 so far"], got)
    gap = "Season cost 11,600, raised so far 6,300, 5,300 still missing"
    for text, bad in [(gap, []), ("5,400 still missing of 11,600 with 6,300 raised", ["5,400"]), ("5,300 still missing", ["5,300"]), ("5,300 of 11,600 and 6,300", ["5,300"]), ("5,300 still missing per sponsor, of 11,600 and 6,300", ["5,300"]),
                      ("Parts 5,200 and travel 4,900 take 10,100 together", []), ("The rent of 3,100 and 6,300 raised are 3,200 less", ["3,200"])]:
        check(f"worked out: {text!r}", rent.strange(text) == bad, rent.strange(text))
    check("a title may say it if a page shows how", not rent.strange("Bolt needs 5,300 more", 0, "Bolt needs 5,300 more", [gap]) and rent.strange("Bolt needs 5,300 more", 0, "Bolt needs 5,300 more", ["We have 6,300"]) == ["5,300"])
    for number, label in [("$1,516", "per missed call"), ("$7,820", "per missed call"), ("$7,820", "saved with the new phones"), ("1,516", "more calls in 36 months")]:
        bad_ = deck(); bad_["pages"][1].update(number=number, label=label, points=[["Price", "$1,480 a month for 36 months"], ["Repair", "$9,300 up front"]])
        bad_ = story.settle(bad_, "slides")
        check(f"{number} {label}: no number out of a rate, a time and a lump sum", number.strip("$") in " ".join(story.false(bad_, n).get("page 2", [])), story.false(bad_, n))
    pipe = story.Notes("part 1 upper street 420 m, 186,000, spring\npart 2 lower street 610 m, 254,000, year after\nphones 1,480 a month, repair 9,300")
    def drawn(rows, text, **more):
        """What a table of the writer looks like in the end, with the row that the program adds."""
        n_ = story.Notes(text)
        s = story.unsummed(story.settle(deck(open=[], pages=[dict(page="title", title="It comes in parts", sub=""), dict(page="table", title="These are the parts", head=["Part", *["Cost"] * (len(rows[0]) - 1)], rows=[list(r) for r in rows], **more)]), "slides"), n_)
        bad = story.false(s, n_)
        return [r for r in story.closed(s, n_)["pages"][1]["rows"]][-1], bad, story.opened(s)["pages"][1]["rows"]
    for a, b, wrong, right in [("180", "-20", "200", "160"), ("186,000", "-254,000", "440,000", "-68,000"), ("230", "-75", "305", "155"), ("250.60", "-50.30", "300.90", "200.30"), ("1,000", "-250", "1,250", "750"), ("180", "20", "200.01", "200"), ("180", "20", "201", "200"),
                               ("180", "20", "200", "200"), ("0.10", "0.20", "0.31", "0.30"), ("186,000", "254,000", "444,000", "440,000"), ("$180", "$20", "$190", "$200"), ("1,000", "\u2212250", "1,250", "750")]:
        last, bad, own = drawn([("Upper", a), ("Lower", b), ("Total", wrong)], f"Upper {a}\nLower {b}")
        check(f"{a} and {b}: the writer's {wrong} is not shown, the program adds up {right}", last == ["Total", right] and not bad and own == [["Upper", a], ["Lower", b]], (last, bad, own))
    for rows, text, why in [([("Upper", "10-15"), ("Lower", "20"), ("Total", "35")], "upper 10-15\nlower 20", "a range"), ([("Upper", "1,000"), ("Lower", "(250)"), ("Total", "1,250")], "upper 1,000\nlower (250)", "brackets in a remark"), ([("Upper", "180"), ("Lower", "20"), ("Total", "200")], "upper 180\nlower -20", "a sign that got lost"),
                            ([("Upper", "$180"), ("Lower", "\u20ac20"), ("Total", "200")], "upper $180\nlower \u20ac20", "two currencies"), ([("Phones", "1,480 a month"), ("Repair", "9,300"), ("Total", "10,780")], "phones 1,480 a month, repair 9,300", "a rate and a lump sum"), ([("Upper", "40 %"), ("Lower", "20 %"), ("Total", "60 %")], "upper 40 %\nlower 20 %", "shares"),
                            ([("Upper", "180"), ("Lower", "soon"), ("Total", "180")], "upper 180\nlower soon", "a cell that is no number"), ([("Upper", "180"), ("Lower", "20"), ("Average", "100")], "upper 180\nlower 20", "an average"), ([("Upper", "180"), ("Lower", "20"), ("Share", "90 %")], "upper 180\nlower 20", "a share")]:
        last, bad, own = drawn(rows, text)
        check(f"no row of sums: {why}", last == list(rows[-2]) and len(own) == 2, (last, bad))
    check("brackets in a table are a minus", drawn([("Upper", "1,000"), ("Lower", "(250)")], "Part | Cost\nUpper | 1,000\nLower | (250)", sum=True)[0] == ["Total", "750"], drawn([("Upper", "1,000"), ("Lower", "(250)")], "Part | Cost\nUpper | 1,000\nLower | (250)", sum=True))
    check("a sum that he wrote down is his", drawn([("Work", "500"), ("Stone", "300"), ("Total", "750")], "work 500\nstone 300\nall together 750")[0] == ["Total", "750"])
    check("a number of his is no sum because it is called total", drawn([("Staff all year", "4"), ("Total staff", "12")], "12 people work here, 4 all year")[0] == ["Total staff", "12"])
    check("without a wish no table gets a sum", drawn([("Upper", "180"), ("Lower", "20")], "upper 180\nlower 20")[0] == ["Lower", "20"])
    pipe = story.Notes("part 1 upper street 420 m, 186,000, spring\npart 2 lower street 610 m, 254,000, year after")
    s = story.settle(deck(open=[], pages=[dict(page="title", title="The pipe comes in two parts", sub=""), dict(page="table", title="The two parts cost 440,000 together", sum=True, head=["Part", "Length", "Cost", "When"], rows=[["Upper", "420 m", "186,000", "Spring"], ["Lower", "610 m", "254,000", "Year after"]])]), "slides")
    check("a title may say the sum that the program works out", not story.false(s, pipe) and len(story.pruned(s, pipe)["pages"]) == 2 and story.closed(json.loads(json.dumps(s)), pipe)["pages"][1]["rows"][-1] == ["Total", "1,030 m", "440,000", ""], (story.false(s, pipe), story.closed(json.loads(json.dumps(s)), pipe)["pages"][1]))
    s["pages"][1]["title"] = "The two parts cost 450,000 together"
    check("and no other one", "450,000" in str(story.false(s, pipe)))
    minus = story.Notes("fence 1,180\nold wood -120\nmore for the gate 300")
    check("a number with a minus proves no other one", minus.strange("Fence 1,180 and wood 120 are 1,300 together") == ["1,300"], minus.strange("Fence 1,180 and wood 120 are 1,300 together"))
    chart_ = story.settle(deck(pages=[deck()["pages"][0], dict(page="chart", title="More is missing", labels=["Cost", "Missing"], values=[11600, 5300])]), "slides")
    check("a chart has no worked out number", "5300" in story.false(chart_, rent)["page 2"], story.false(chart_, rent))
    s, put = story.corrected(s, rent, got)
    check("a table with a wrong cell becomes his own lines", s["pages"][1]["page"] == "points" and s["pages"][1]["points"] == ["Rent now 3,100 a month, he wants 3,900 from may", ["Offer", "3,400 now, 3,700 from 2028"]], s["pages"][1])
    check("a wrong name beside a step goes", s["pages"][3]["steps"] == [["Sign the contract", "", "next season"]])
    check("what the first headline needs stands beside its neighbours", put == ["have 6,300 so far"] and s["pages"][2]["points"][-1] == "Have 6,300 so far", s["pages"][2])
    s = story.settle(deck(open=[], pages=[dict(page="title", title="We offer 3,400 a month", sub="For the best landlord"), dict(page="points", title="The rent stays fair", points=["Guests will come back", ["Offer", "3,400 now"]]), dict(page="next", title="We ask for a yes", steps=[["Pay the rent", "", "3,400"]])]), "slides")
    check("a price is not put under When", s["pages"][2]["steps"] == [["Pay the rent, 3,400", "", ""]], s["pages"][2])
    asked = Brain('{"headlines":[],"others":[{"n":1,"why":"nobody says best","true":false},{"n":2,"why":"a promise","true":false},{"n":3,"why":"no","true":false}]}')
    got = story.claimed(lambda q: asked.ask(q)["final"], s, rent)
    s2, stay = story.without(s, got.untrue, rent)
    check("a line that the notes do not have goes, one with a number of his stays and is named", s2["pages"][0]["sub"] == "" and s2["pages"][1]["points"] == [["Offer", "3,400 now"]] and stay == ["page 2"], (s2["pages"], stay))
    check("an open point that nobody left open goes", story.meant(["The dates of the first hive stages"], story.Notes("first year maybe no honey, later 10-15 kg per hive"), "slides") == [])
    full = story.settle(deck(), "slides"); less = deck(); less["pages"][1]["points"] = []
    check("thousands are written as he writes them", story.marked(["68,400 und 3,2"], story.Notes("Einnahmen 68.400")) == ["68.400 und 3,2"] and story.marked(["68,400"], n) == ["68,400"])
    check("no correction costs a fact of his", story.mended(lambda q: json.dumps(less), full, n, "One headline is not true.", worth=40) == full)
    shop = dict(name="L", title="A broken camera", greeting="Dear PhotoPoint,", body=["It is stuck."], sign=["Jonas Beck"], open=[], **{"from": ["Jonas Beck", "Dock Road 3"], "to": ["PhotoPoint service", "Dock Road 3"]})
    s = story.headed(story.settle(shop, "letter"), story.Notes("complaint to PhotoPoint service, Dock Road 3, from Jonas Beck"))
    check("an address stands with the one it belongs to", (s["from"], s["to"]) == (["Jonas Beck"], ["PhotoPoint service", "Dock Road 3"]), (s["from"], s["to"]))
    paint = lambda date: story.headed(story.settle(dict(name="O", title="New paint", date=date, blocks=[dict(b="text", text="Paint.")]), "offer"), story.Notes("offer good until april 10\nwritten march 2"))["date"]
    check("the last day of an offer is not its date", (paint("April 10"), paint("March 2")) == ("", "March 2"))
    yoga = story.Notes(NOTES + "\n41 missed calls a week, other tenants worry about noise")
    quiet = story.silent(story.settle(deck(), "slides"), yoga)
    check("a part of a line without a number is missed too", any("worry about noise" in x for x in quiet), quiet)
    asked = Brain('{"headlines":[],"said_after_all":[1],"needed":[2]}')
    got = story.claimed(lambda q: asked.ask(q)["final"], story.settle(deck(), "slides"), story.Notes(NOTES + "\nthe manager wants cloud telephony\nneighbours complain about ringing"))
    check("the reader says what is there in other words", got.there == ["the manager wants cloud telephony"] and got.needed == ["neighbours complain about ringing"], got)
    check("an explanation in the words of its heading goes", story.two([["G\u00e2teaux", "Un stand de g\u00e2teaux"], ["Price", "The price is 80"]], 4) == ["G\u00e2teaux", ["Price", "The price is 80"]])
    press = story.Notes("own second room 88,000\nMarten thinks juice press is smarter (35,000)\nbe there 7:30\nneighbour must agree to the line, he asks him")
    s = story.settle(dict(name="S", open=["Who pays the neighbour's agreement"], pages=[dict(page="title", title="A second room costs 88,000", sub=""), dict(page="number", title="The juice press costs 35,000 less than the room", number="35,000", label="for the press", points=[["Second room", "88,000"]]), dict(page="next", title="We meet at the store", steps=[["Be at the store", "", "7:30"], ["Ask the neighbour", "The mayor", ""]])]), "slides")
    asked = Brain('{"headlines":[{"n":2,"why":"it costs 35,000, that is 53,000 less","true":false,"better":"The juice press costs 53,000 less than the room"}],"statements":[{"n":1,"why":"?","true":false},{"n":2,"why":"nobody says that","true":false}],"others":[{"n":3,"why":"nobody left that open","true":false}]}')
    got = story.claimed(lambda q: asked.ask(q)["final"], s, press)
    s, _ = story.corrected(s, press, got)
    check("a headline that is not true is replaced by one that the notes bear out", s["pages"][1]["title"] == "The juice press costs 53,000 less than the room", (got, s["pages"][1]))
    check("a doubted time of his stays, a wrong name goes", s["pages"][2]["steps"] == [["Be at the store", "", "7:30"], ["Ask the neighbour", "", ""]], s["pages"][2])
    check("an open point that nobody left open goes at the end too", "3. Still open: Who pays" in asked.heard[0] and s["open"] == [], (asked.heard[0][-900:], s["open"]))
    asked = Brain('{"headlines":[{"n":2,"why":"x","true":false,"better":"The juice press costs 61,000 less than the room"}]}')
    check("but not by one with another invented number", story.claimed(lambda q: asked.ask(q)["final"], story.settle(deck(), "slides"), press).better == [])
    guide = story.Notes("guide said we get 30 % back, that was sept 13\nopen till 21 on tue and thu")
    check("what stands there in other words is no missing number", story.unsaid(dict(story.settle(shop, "letter"), body=["On September 13 our guide said we would get 30 % back. Opening until 21 on Tuesday and Thursday."]), guide) == [], story.unsaid(dict(story.settle(shop, "letter"), body=["On September 13 our guide said we would get 30 % back. Opening until 21 on Tuesday and Thursday."]), guide))
    thin = dict(kind="slides", count=3, open=[], pages=[dict(page="title", title="T", sub=""), dict(page="number", title="We came third", number="3rd", label="of 28", points=[]), dict(page="points", title="Six study engineering", points=[]), dict(page="points", title="We need the rest", points=["By January 31"])])
    check("three asked for is three", len(story.fewer(json.loads(json.dumps(thin)))["pages"]) == 3 and "Six study engineering" in json.dumps(story.fewer(json.loads(json.dumps(thin)))))
    s = story.closed(dict(story.settle(deck(pages=deck()["pages"][:2] + [dict(page="table", title="North costs most", head=["Clinic", "Price"], rows=[["North", "41"], ["South", "36"]])]), "slides"), count=3), n)
    check("an open point needs no slide of its own", len(s["pages"]) == 3 and s["pages"][-1]["open"] == ["What support costs"])
    with tempfile.TemporaryDirectory() as t:
        said = deckfile.write(s, Path(t) / "a.pptx")
        one = story.closed(dict(story.settle(deck(pages=deck()["pages"][:2] + [dict(page="next", title="Sign the list by February 14", steps=[["Sign the list", "", "By February 14"]])]), "slides")), n)
        words_ = [w for w in deckfile.write(one, Path(t) / "b.pptx")[-1] if "what support costs" in w]
        check("an open point stands once beside a single step", len(words_) == 1, words_)
        check("it stands at the foot of a table", any("Still open: what support costs" in w for w in said[-1]), said[-1])
    oil = story.Notes(NOTES + "\nis the old cellar tank empty before we begin?")
    check("a question in the notes is not lost", any("cellar tank" in x for x in story.lost(story.settle(deck(), "slides"), oil)) and not story.lost(story.settle(deck(open=["What support costs", "Whether the cellar tank is empty before the work begins"]), "slides"), oil))
    long = [["1970s factory water", "Factory water went straight into the river, fish died and the river was orange some days"], ["Treatment plant in 1988", "A treatment plant was built to clean the water"], ["Old dam removed in 2004", "The old dam was taken out of the river"]]
    sizes = [min(v.size for t in deckfile.points(deckfile.Look(m, 0), dict(title="Factory water harmed the river until a treatment plant was built", points=long), None, "").things for v in t.levels) for m in story.MOODS]
    check("a long point takes the room that its neighbours leave", min(sizes) >= 18, sizes)
    wide = deck(); wide["pages"].insert(1, dict(page="number", title="Overtime on ward 41 cost 52,000 last year", number="52,000", label="overtime last year"))
    b = Brain(wide, deck(), deck())
    check("the number of slides he said comes before one more fact", len(story.written(lambda q: b.ask(q)["final"], cost, "slides", "3 slides", 3)["pages"]) == 3)
    s = deck(); s["pages"][1:] = [dict(page="points", title="The work is ready by May 22", points=[["May 22", "Delivery date for the work"]])]
    s = story.closed(story.settle(s, "slides"), n)
    check("a statement is not said twice, and one open point stands under it, not on a slide of its own", len(s["pages"]) == 2 and s["pages"][1]["points"] == [] and s["pages"][1]["open"] == ["What support costs"], s["pages"])
    s = story.closed(story.settle(deck(pages=[deck()["pages"][0], dict(page="number", title="The work is ready by May 22", number="$31,500", label="price", points=[])]), "slides"), n)
    check("a big number has room for the open point too", len(s["pages"]) == 2 and s["pages"][1]["open"] == ["What support costs"])
    check("an explanation that repeats its heading goes", story.two([["An assistant since 2024", "Since 2024"], ["Price", "$80"]], 4) == ["An assistant since 2024", ["Price", "$80"]])
    check("a fact of its own stays under the statement", story.settle(deck(pages=[deck()["pages"][0], dict(page="points", title="The work is ready by May 22", points=[["Price", "$31,500"]])]), "slides")["pages"][1]["points"] == [["Price", "$31,500"]])
    check("nor a telephone number", story.three([["Ask", "Ingrid", "555 0177"], ["Ship", "Ana", "2027-01-05"]]) == [["Ask", "Ingrid, 555 0177", ""], ["Ship", "Ana", "2027-01-05"]])
    for words, act, yes in [("make 4 slides from these notes to compare the two", "slides", True), ("mach folien aus den notizen", "slides", True), ("Hazme una presentación con estas notas", "slides", True), ("fais un devis avec ces notes", "offer", True),
                            ("mach keine folien", "slides", False), ("schick den brief an Mara", "letter", False), ("mach folien und schick sie an Mara", "slides", False), ("compare these slides", "slides", False), ("make slides and send them to Mara", "slides", False), ("wie viele folien sind das", "slides", False)]:
        check(f"a draft may be made for {words!r}: {yes}", briefing.asked(words, act) == yes)
    check("a name is not put under When", story.three([["Fog machine", "", "Mrs Yilmaz"], ["Songs", "", "May 1"]]) == [["Fog machine", "Mrs Yilmaz", ""], ["Songs", "", "May 1"]])
    s = deck(); s["pages"][0]["sub"] = "Why " + s["pages"][0]["title"]
    check("the line under the title does not say the title again", story.settle(s, "slides")["pages"][0]["sub"] == "", s["pages"][0])
    check("a promise that turned round is found", story.turned(story.settle(deck(open=["We promise weekend visits"]), "slides"), n) != [] )


def writing():
    n = story.Notes(NOTES)
    wrong = deck(); wrong["pages"][1]["points"] = [["Saving", "$5,000 a year"]]
    b = Brain(wrong, deck())
    s = story.written(lambda q: b.ask(q)["final"], n, "slides", "slides please", 5)
    check("an invented number goes back to the writer, by name", len(b.heard) == 2 and "5,000" in b.heard[1] and "5,000" not in json.dumps(s), b.heard[1:])
    b = Brain(wrong)
    s = story.written(lambda q: b.ask(q)["final"], n, "slides", "slides please", 5)
    check("a writer who insists loses it, and the rest stays", len(b.heard) == 2 and "5,000" not in json.dumps(s) and s["pages"][1]["number"] == "41", s)
    b = Brain(deck(by="Dr. Amari, director"))
    s = story.written(lambda q: b.ask(q)["final"], story.Notes(NOTES + "\nfor Dr. Amari, director"), "slides")
    check("who listens is not named as the speaker", s["by"] == "", s["by"])
    b = Brain("Sorry, no.", "```json\n" + json.dumps(deck()) + "\n```")
    check("no JSON is asked for once more", story.written(lambda q: b.ask(q)["final"], n, "slides")["pages"] and len(b.heard) == 2)
    b = Brain("no")
    check("a writer who never answers makes no file", said(lambda: story.written(lambda q: b.ask(q)["final"], n, "slides")).startswith("NO:"))
    thin = story.Notes("Client: Birch Art\nPrice: $80\nTerms: TBD")
    check("two facts carry two pages, not five", thin.carry() == 2 and "At most 2 pages" in story.rules("slides", thin, 5, (), False, False), thin.carry())
    s = story.closed(story.settle(deck(), "slides"), n)
    check("open points stand once, beside the next steps", s["pages"][-1]["open"] == ["What support costs"] and len(s["pages"]) == 3 and story.opened(s)["pages"][-1].get("open") is None)
    worse = deck(); worse["pages"][0]["title"] = "New phones at Harbor Point Dental by April 1"
    old = story.settle(deck(), "slides")
    b = Brain(worse)
    check("a change that brings in a new date is not taken", story.mended(lambda q: b.ask(q)["final"], old, n, "punchier") == old)
    held = story.Notes("Delivery: Friday\nTerms: no weekend work")
    told = dict(name="Frame", pages=[dict(page="title", title="The work ends on Friday"), dict(page="points", title="Friday is the last day", points=[["Weekend", "nobody works"], ["Friday", "delivery"]])])
    new = json.loads(json.dumps(told)); new["pages"][1]["title"] = "It arrives by Friday"
    b = Brain(new)
    with patch.object(story, "turned", lambda s, n: ["no weekend"]):
        check("an old doubt does not block a new wording", story.mended(lambda q: b.ask(q)["final"], story.settle(told, "slides"), held, "punchier")["pages"][1]["title"] == "It arrives by Friday")
    for kind in ("slides", "offer", "checklist"):
        s = story.plain(n, kind)
        check(f"{kind} without a model: only his own words, and what is missing", not story.false(s, n) and s["open"] == ["Support"], (s, story.false(s, n)))
    b = Brain('{"unfounded":[{"words":"The front desk loses calls all week","why":"only counted"},{"words":"not in the text at all","why":"x"}]}')
    check("only doubts about words that are there count", len(story.doubted(lambda q: b.ask(q)["final"], old, n)) == 1)


def sound(path):
    """What Office would call damaged: broken XML, links to nowhere, parts without a type, ids given twice."""
    p, wrong = pack.Pack(path), []
    for name, raw in p.parts.items():
        if name.endswith((".xml", ".rels")):
            ElementTree.fromstring(raw)
        if name.endswith(".rels"):
            folder, file = posixpath.split(name)
            part = posixpath.join(posixpath.dirname(folder), file.removesuffix(".rels")).lstrip("/")
            wrong += [f"{part} -> {to}" for kind, to in p.links(part).values() if "://" not in to and to not in p.parts]
        elif name not in p.types and name.rpartition(".")[2] not in p.usual or name.endswith(".xml") and name not in p.types:
            wrong.append(f"no type: {name}")
    for name in p.parts:
        if name.startswith("ppt/slides/") and name.endswith(".xml"):
            text = p.parts[name].decode()
            ids = [x for x in __import__("re").findall(r'<p:cNvPr id="(\d+)"', text)]
            wrong += [f"{name}: id twice"] * (len(ids) != len(set(ids)))
            wrong += [f"{name}: {r}" for r in __import__("re").findall(r'r:(?:id|embed)="(rId\d+)"', text) if r not in p.links(name)]
    return wrong


ALL = dict(kind="slides", name="All", mood="calm", seed=0, open=[], by="Dana Ruiz", date="", pages=[
    dict(page="title", title="Every kind of page is here once", sub="For the test"), dict(page="points", title="Three reasons prove it", points=[["One", "first"], ["Two", "second"], "Three"]),
    dict(page="points", title="Five facts stand in rows", points=[[f"Fact {i}", "what it means"] for i in range(5)]), dict(page="number", title="It costs less", number="$1,480", label="a month", points=[["No", "fee"]]),
    dict(page="compare", title="Renting beats repair", better="right", left=dict(name="Repair", points=["$9,300"]), right=dict(name="Rent", points=["$1,480"])), dict(page="timeline", title="Four dates count", steps=[["May 1", "Start"], ["May 2", "Go"], ["May 3", "End"]]),
    dict(page="process", title="Three steps do it", steps=[["Survey", "count"], ["Install", "put"], ["Check", "call"]]), dict(page="table", title="North costs most", head=["Clinic", "Price"], rows=[["North", "$790"], ["Total", "$790"]], total=True, note="Without tax"),
    dict(page="chart", title="Calls doubled", kind="column", unit="$", name="Lost", second=dict(name="Kept", values=[1, 2]), labels=["Jan", "Feb"], values=[12, 24.5], mark=1, note="More & more <each> month"), dict(page="quote", title="", words="I drove over instead.", by="A patient"),
    dict(page="next", title="We need a yes", steps=[["Sign", "Dana", "May 1"]], open=["The price"])])


def decks():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for mood in story.MOODS:
            for seed in (0, 1):
                look = deckfile.Look(mood, seed)
                on = {r: look.rgb(r) for r in ("ink", "accent", "muted", "on", "deep", "paper", "tint")}
                pairs = [("ink", "paper"), ("accent", "paper"), ("muted", "paper"), ("on", "deep"), ("ink", "tint"), ("muted", "tint")]
                check(f"{mood} {seed}: everything can be read", all(deckfile.contrast(on[a], on[b]) >= 4.5 for a, b in pairs), [(a, b, round(deckfile.contrast(on[a], on[b]), 1)) for a, b in pairs])
        words = deckfile.write(ALL, t / "a.pptx")
        check("a deck of every kind hangs together", not sound(t / "a.pptx"), sound(t / "a.pptx"))
        p = pack.Pack(t / "a.pptx")
        slides = [p.parts[f"ppt/slides/slide{i}.xml"].decode() for i in range(1, 12)]
        small = {name: sorted({int(z) for z in re.findall(r'sz="(\d{3,5})"', re.sub(r"<p:sp>(?:(?!</p:sp>).)*(?:sldNum|type=\"ftr\"|type=\"dt\")(?:(?!</p:sp>).)*</p:sp>", "", body.decode(), flags=re.S)) if int(z) < 1600}) for name, body in p.parts.items() if re.match(r"ppt/(?:slides/slide|charts/chart)\d+\.xml", name)}
        check("nothing on a slide is under 16 points, but for its number", len(small) > 11 and not any(small.values()), {k: v for k, v in small.items() if v})
        check("each title is a real title", all('type="title"' in s for s in slides))
        check("colours come from the theme, not from the slide", not any("srgbClr" in s for s in slides))
        check("table, chart and its numbers can be edited", "<a:tbl>" in slides[7] and any(n.endswith(".xlsx") for n in p.parts) and "<c:v>24.5</c:v>" in p.parts["ppt/charts/chart9.xml"].decode())
        check("the words of every page are told for the check", "Without tax" in words[7] and "Jan" in words[8] and "The price" in words[10], words)
        got = None
        try: deckfile.write(dict(ALL, pages=[ALL["pages"][0], dict(page="points", title="Too much", points=[["Word " * 9, "long words " * 60]] * 3)]), t / "b.pptx")
        except deckfile.Tight as e: got = e.pages
        check("a page that is too full says which one", got and list(got) == [2] and not (t / "b.pptx").exists(), got)
        # his own template: what is not a slide stays as it is
        deckfile.write(dict(ALL, mood="warm", pages=[dict(p, say="Say this.") for p in ALL["pages"]]), t / "Our template.pptx")
        before = pack.Pack(t / "Our template.pptx").parts
        deckfile.write(ALL, t / "c.pptx", template=t / "Our template.pptx")
        after = pack.Pack(t / "c.pptx").parts
        kept = [n for n in before if n.startswith(("ppt/slideMasters/", "ppt/slideLayouts/", "ppt/theme/theme1"))]
        check("master, layouts and theme of a template stay byte for byte", kept and all(before[n] == after.get(n) for n in kept))
        check("none of its old slides are left", not sound(t / "c.pptx") and not any(n.startswith("ppt/notesSlides") for n in after) and sum(n.startswith("ppt/slides/slide") for n in after) == 11, sound(t / "c.pptx"))
        look = deckfile.Look("calm", 0, ("C8102E",))
        brand.repainted(t / "a.pptx", t / "d.pptx", look)
        check("other colours change the theme and no slide", pack.Pack(t / "d.pptx").parts["ppt/slides/slide2.xml"] == p.parts["ppt/slides/slide2.xml"] and b"C8102E" in pack.Pack(t / "d.pptx").parts["ppt/theme/theme1.xml"])


def papers():
    from PIL import Image
    base = dict(mood="calm", seed=0, by="", date="", open=["The price of lights"], sub="Offer for the Okafors", intro="A new deck.")
    offer = dict(base, kind="offer", name="Offer", title="A new cedar deck from May 6", blocks=[dict(b="facts", facts=[["Price", "$8,400"], ["Start", "May 6"]]), dict(b="table", title="What it costs", head=["Item", "Price"], rows=[["Labor", "$4,200"], ["Total", "$8,400"]], total=True),
                 dict(b="points", head="Terms", points=["Half up front", "Not in rain"])])
    check_list = dict(base, kind="checklist", name="List", title="Ready for the trip", blocks=[dict(b="checks", head="Before", checks=[["Order the bus", "Mr. Hale"], "Water"])])
    letter = dict(base, kind="letter", name="Letter", title="Water in the storage room", **{"from": ["Mara"], "to": ["Mr. Osei"]}, greeting="Dear Mr. Osei,", body=["The roof leaks.", dict(b="points", points=["Photos"])], closing="Kind regards,", sign=["Mara"])
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); Image.new("RGB", (400, 100), "#0b7067").save(t / "logo.png")
        for s in (offer, check_list, letter):
            words = paperfile.write(s, t / "a.docx", logo=t / "logo.png")
            check(f"{s['kind']} hangs together", not sound(t / "a.docx"), sound(t / "a.docx"))
            check(f"{s['kind']}: what is open stands once at the end", sum("price of lights" in w for w in words) == 1)
        paperfile.write(check_list, t / "a.docx")
        body = pack.Pack(t / "a.docx").parts["word/document.xml"].decode()
        check("boxes can be ticked", body.count("<w14:checkbox>") == 2)
        paperfile.write(offer, t / "letterhead.docx", logo=t / "logo.png")
        before = pack.Pack(t / "letterhead.docx").parts
        paperfile.write(letter, t / "b.docx", template=t / "letterhead.docx")
        after = pack.Pack(t / "b.docx").parts
        check("a letterhead keeps its header, footer and styles", all(before[n] == after[n] for n in ("word/header1.xml", "word/footer1.xml", "word/styles.xml")) and b"headerReference" in after["word/document.xml"] and b"cedar" not in after["word/document.xml"] and not sound(t / "b.docx"))


def look():
    from PIL import Image
    with tempfile.TemporaryDirectory() as t, patch.object(brand.Path, "home", staticmethod(lambda: Path(t) / "nobody")), patch.dict("os.environ", APPDATA=str(Path(t) / "nobody")):
        t = Path(t)
        check("nothing there, nothing claimed", brand.find(str(t), True) == brand.Brand())
        im = Image.new("RGB", (200, 80), "white"); im.paste("#c8102e", (0, 0, 120, 80)); im.save(t / "acme logo.png")
        b = brand.find(str(t), True)
        check("a logo gives its colours", b.logo and b.colours and b.colours[0][0] in "BCD" and "logo" in b.told, b)
        deckfile.write(dict(ALL, mood="warm"), t / "Spring talk.pptx")
        check("an earlier deck gives its master", brand.find(str(t), True).template == str(t / "Spring talk.pptx"))
        b = brand.find(str(t), False)
        check("on paper it gives only colours and fonts", b.template is None and b.colours[0] == deckfile.Look("warm").theme["accent1"] and b.fonts[0] == "Georgia", b)
        deckfile.write(ALL, t / "Company template.pptx")
        check("a template goes first", brand.find(str(t), True, "use #123456").template.endswith("Company template.pptx"))
        (t / "Company template.pptx").write_bytes(b"no zip")
        check("a damaged template is passed over", not str(brand.find(str(t), True).template).endswith("Company template.pptx"))
        check("a named colour counts", brand.find(None, True, "in #1f5fbf please").colours == ("1F5FBF",))
        got = deckfile.Look("calm", 0, ("FFE600",))
        check("a yellow of his is darkened until it can be read", deckfile.contrast(got.rgb("accent"), got.rgb("paper")) >= 4.5, got.rgb("accent"))


def whole():
    """The order from his words to the file and back, with the real step, the real files and the real undo."""
    source = stand.Paper(); source.Content.Text = NOTES.replace("\n", "\r") + "\r"
    front = [office.Word(source)]
    native.kind = lambda h: "OpusApp"
    office.DOORS["OpusApp"] = lambda line, h: front[0]
    host, shown = types.SimpleNamespace(asked=[], private=lambda: None, log=lambda *a, **k: None, terppilot=types.SimpleNamespace(window=DEVICE, past=undo.Past(), check=lambda: None, brain=object())), []
    x = types.SimpleNamespace(o=office.Office(host))
    minds = dict(read=Brain(deck()), fast=Brain('{"unfounded":[]}'))
    host.brain = lambda kind="fast": minds[kind]

    class Doc:
        def __init__(self, path): self.FullName, self.Saved, self.gone = str(path), True, False
        def Close(self): self.gone = True
    def opened(app, path, slides):
        shown.append(Doc(path)); return shown[-1]
    def order(words):
        host.terppilot.goal = words; host.terppilot.past.begin()
        step = x.o.quick(office.reflex.plain(words), DEVICE)
        return said(lambda: x.o.serve(step, DEVICE) or x.o.last) if step else None
    grades = '{"pages":[{"page":1,"grade":4,"fault":"","change":""}]}'
    from PIL import Image
    with tempfile.TemporaryDirectory() as t, patch.object(pageproof, "DRAFTS", Path(t).resolve() / "drafts"), patch.object(pageproof, "opened", opened), \
            patch.object(drafting.Desk, "proof", lambda self, made, path, words, one: (b"", [.8])), patch.object(critic, "drawn", lambda raw: [Image.new("RGB", (320, 180))] * 3):
        folder = pageproof.DRAFTS
        files = lambda: sorted(p.name for p in folder.glob("*")) if folder.exists() else []
        minds["fast"] = Brain('{"unfounded":[]}', grades)
        got = order("turn this into five slides")
        check("five asked for, three made, and he is told, with what is open", "Made 3 slides" in got and "asked for 5" in got and "What support costs" in got and len(files()) == 1, got)
        check("the one who judges the pages never hears the plan", not any("Harbor" in q for q in minds["fast"].heard if "art director" in q) and any("art director" in q for q in minds["fast"].heard))
        check("eight questions at most", len(minds["read"].heard) + len(minds["fast"].heard) <= 8, (len(minds["read"].heard), len(minds["fast"].heard)))
        check("the notes stay as they were", source.Content.Text == NOTES.replace("\n", "\r") + "\r" and not host.asked)
        keep = shown[-1]
        minds["read"], minds["fast"] = Brain(*[deck(name=f"Phones {i}") for i in range(30)]), Brain('{"headlines":[{"n":1,"true":false,"why":"no"}],"unfounded":[{"words":"New phones at Harbor","why":"x"}]}', '{"headlines":[{"n":1,"true":false,"why":"no"}],"unfounded":[{"words":"New phones at Harbor","why":"x"}]}', '{"pages":[{"page":1,"grade":2,"fault":"thin","change":"join"}]}', '{"headlines":[{"n":1,"true":false,"why":"no"}]}')
        got = order("turn this into five slides")
        check("also when everything is found wrong, and then he hears it", 5 <= len(minds["read"].heard) + len(minds["fast"].heard) <= 8 and "Look at page 1" in got, (len(minds["read"].heard), len(minds["fast"].heard), got))
        undo.take(host.terppilot, {}); shown.append(keep)
        # the draft is in front now
        first = shown[-1]
        front[0] = office.PowerPoint(stand.bag(HWND=5, Presentation=first, Application=None))
        new = deck(mood="calm"); new["pages"][1]["title"] = "Calls get lost at the front desk"; new["pages"][0]["title"] = "Another first page for Dana Ruiz"
        minds["read"], minds["fast"] = Brain(new), Brain('{"unfounded":[]}', grades)
        got = order("make slide 2 punchier")
        second = shown[-1]
        s = x.o.drafts[second.FullName.casefold()].story
        check("one slide changes and no other", "Changed slide 2" in got and s["pages"][1]["title"].startswith("Calls get lost") and s["pages"][0]["title"].startswith("New phones"), (got, s["pages"][:2]))
        check("the one before is closed and stays on the disk", first.gone and len(files()) == 2)
        back = undo.take(host.terppilot, {})
        check("undo brings it back and takes the new one away", back[0] and second.gone and shown[-1].FullName == first.FullName and files() == [Path(first.FullName).name], (back, files()))
        front[0] = office.PowerPoint(stand.bag(HWND=5, Presentation=shown[-1], Application=None))
        minds["read"], minds["fast"] = Brain(deck()), Brain(grades)
        order("make it more serious")
        check("more serious is another look too", x.o.drafts[shown[-1].FullName.casefold()].story["mood"] == "serious")
        shown[-1].Saved = False
        back = undo.take(host.terppilot, {})
        check("undo leaves a draft alone that he has worked in", not back[0] and Path(shown[-1].FullName).exists(), back)
        host.terppilot.goal = "what is on slide 2"
        check("a question about it changes nothing", "ask directly" in said(lambda: x.o.serve(dict(do="doc", draft="change", slide=2), DEVICE)))
        front[0] = office.PowerPoint(stand.bag(HWND=5, Presentation=Doc(shown[-1].FullName), Application=None))
        minds["read"], minds["fast"] = Brain("must not be asked"), Brain("must not be asked")
        was = x.o.drafts[shown[-1].FullName.casefold()].story["pages"]
        got = order("use the colour #aa3322")
        check("other colours change no word and need no model", "Changed it" in got and x.o.drafts[shown[-1].FullName.casefold()].story["pages"] == was and not minds["read"].heard + minds["fast"].heard, (got, minds["read"].heard))
        front[0] = office.Word(source)
        host.terppilot.goal = "send my notes to Dana"
        check("the planner alone cannot order a draft", "ask directly" in said(lambda: x.o.serve(dict(do="doc", draft="slides"), DEVICE)))
        n = len(files())
        minds["read"] = Brain("no")
        check("no words, no file", order("turn this into minutes").startswith("NO:") and len(files()) == n)
        with patch.object(drafting.Desk, "proof", side_effect=pageproof.Unfit("text runs off page 2")):
            minds["read"], minds["fast"] = Brain(deck()), Brain('{"unfounded":[]}')
            check("pages that never fit are not handed over", order("turn this into five slides").startswith("NO:") and len(files()) == n, files())
    x.o.close()


for part in (facts, writing, decks, papers, look, whole):
    try: part()
    except Exception as e:
        import traceback; traceback.print_exc(); check(f"{part.__name__} ran to its end", False, e)
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); raise SystemExit(not all(good))
