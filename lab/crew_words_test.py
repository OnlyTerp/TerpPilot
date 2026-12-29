"""What he says to several that work at once, and what they are called: in every language, without a window, a model or a sound.

    python lab/crew_words_test.py
"""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
sys.stdout.reconfigure(encoding="utf-8")
import tongue                                                           # noqa: E402
import words                                                            # noqa: E402

n, bad = 0, []


def ok(what, true):
    global n
    n += 1
    if not true:
        bad.append(what)


ROWS = [dict(id="b", name="blue", title="flights", state="working"), dict(id="c", name="coral", title="hotel", state="working"), dict(id="g1", name="green", title="budget", state="done"),
        dict(id="g2", name="green", title="invite", state="asks"), dict(id="v", name="violet", title="hotel mail", state="working")]
SAID = {
    "use six": dict(do="use", n=6), "Use six hands at once, please.": dict(do="use", n=6), "do it alone": dict(do="alone"), "just one hand": dict(do="alone"), "Who is working?": dict(do="who"), "how is everybody doing": dict(do="who"),
    "What is Blue doing?": dict(do="what", id="b"), "How far is Coral?": dict(do="what", id="c"), "Stop Blue.": dict(do="stop", id="b"), "Terp, stop purple": dict(do="stop", id="v"), "stop the choral one": dict(do="stop", id="c"),
    "Stop the hotel one": dict(do="stop", id="c"), "stop the one with the hotel": dict(do="stop", id="c"), "stop the mail one": dict(do="stop", id="v"), "show me Coral": dict(do="show", id="c"), "where's violet": dict(do="show", id="v"),
    "stop blue and coral": dict(do="stop", ids=["b", "c"]), "pause everybody": dict(do="pause"), "everybody carry on": dict(do="go"), "faster": dict(do="faster"), "hurry up": dict(do="faster"),
    # a colour that had a part before means the one at work now. Only its own title still finds the old one
    "stop green": dict(do="stop", id="g2"), "what is the budget one doing": dict(do="what", id="g1"),
    # these are for somebody else: everything ends, or it is an ordinary request
    "stop": None, "stop everything": None, "stop everybody": None, "stop the music": None, "stop the timer": None, "show me hotels in Rome": None, "show me flights to Rome tomorrow": None, "what is the weather doing": None, "open the calendar": None,
    "stop the hotel music": None, "is blue a nice colour": None, "use the second one": None}
for t, want in SAID.items():
    got = words.crew_order(t, ROWS)
    ok(f"{t!r} gives {got} instead of {want}", got == want)
two = [dict(id="a", name="blue", title="hotel in Rome", state="working"), dict(id="b", name="teal", title="hotel in Oslo", state="working")]
ok("two that fit are asked about, and none is stopped", words.crew_order("stop the hotel one", two) == dict(do="which", act="stop", ids=["a", "b"]))
for t in ("stop blue", "who is working", "faster", "use two", "pause everybody"):
    ok(f"nobody is at work: {t!r} is an ordinary request", words.crew_order(t) is None)
for t, want in {"Plan the trip to Lisbon, use six": (6, "Plan the trip to Lisbon"), "Use four and find prices for desks": (4, "find prices for desks"), "Find me a desk and do it alone": (1, "Find me a desk"), "plan it with six hands": (6, "plan it"),
                "open the mail and write to Ada": (None, "open the mail and write to Ada"), "use six": (None, "use six"), "Plan the trip, use the train": (None, "Plan the trip, use the train")}.items():
    ok(f"{t!r} gives {words.crew_wish(t)} instead of {want}", words.crew_wish(t) == want)

# in his language: whole sentences first, written down before the patterns were looked at
OWN = dict(
    de={"Stopp Blau": ("stop", "b"), "Halt den mit dem Hotel an": ("stop", "c"), "Was macht Koralle gerade?": ("what", "c"), "Zeig mir Violett": ("show", "v"), "Wer arbeitet gerade?": ("who", None), "Alle Pause!": ("pause", None), "schneller": ("faster", None), "Stopp die Musik": None},
    es={"Para a Azul": ("stop", "b"), "Para el del hotel": ("stop", "c"), "\u00bfQu\u00e9 hace Coral?": ("what", "c"), "Mu\u00e9strame a Violeta": ("show", "v"), "\u00bfQui\u00e9n est\u00e1 trabajando?": ("who", None), "Pausa a todos": ("pause", None), "Para la m\u00fasica": None},
    fr={"Arr\u00eate Bleu": ("stop", "b"), "Que fait Corail ?": ("what", "c"), "Montre-moi Violet": ("show", "v"), "Qui travaille ?": ("who", None), "Tout le monde en pause": ("pause", None), "Arr\u00eate la musique": None},
    it={"Ferma Blu": ("stop", "b"), "Cosa fa Corallo?": ("what", "c"), "Mostrami Viola": ("show", "v"), "Chi sta lavorando?": ("who", None), "Tutti in pausa": ("pause", None), "Ferma la musica": None},
    pt={"Para o Azul": ("stop", "b"), "O que est\u00e1 o Coral a fazer?": ("what", "c"), "O que o Coral est\u00e1 fazendo?": ("what", "c"), "Mostra-me o Violeta": ("show", "v"), "Quem est\u00e1 a trabalhar?": ("who", None), "Todos em pausa": ("pause", None), "Para a m\u00fasica": None})
for c, said in OWN.items():
    tongue.use(c)
    for t, want in said.items():
        got = words.crew_order(t, ROWS)
        ok(f"{c}: {t!r} gives {got} instead of {want}", got == (want and {k: v for k, v in dict(do=want[0], id=want[1]).items() if v}))

# every way that stands in the files finds itself, with every form of every name
for c in tongue.ALL:
    tongue.use(c)
    d = tongue.ALL[c].get("crew", {})
    lacks = {*"blue coral green violet amber teal one use alone who what stop show pause go".split()} - set(d)
    ok(f"[{c}.crew]: missing {lacks}", not lacks)
    if lacks:
        continue
    names = [tongue.plain(x) for k in "blue coral green violet amber teal".split() for x in d[k]]
    ok(f"[{c}.crew]: two of them are called the same", len(names) == len(set(names)))
    for word in (d[k][0] for k in "blue coral green violet amber teal".split()):
        ok(f"{c}: {word!r} alone would stop everything", not words.is_stop(word))
    every = [dict(id=k, name=k, title="", state="working") for k in "blue coral green violet amber teal".split()]
    for do in "use alone who what stop show pause go".split():
        for said in [s for p in d[do] for s in tongue.spread(p)]:
            for k in "blue coral green violet amber teal".split() if "{x}" in said else [""]:
                for form in d[k] if k else [""]:
                    t = said.replace("{n}", "6").replace("{x}", form)
                    got, want = words.crew_order(t, every), dict(do=do, **(dict(id=k) if k else dict(n=6) if do == "use" else {}))
                    ok(f"{c}: {t!r} gives {got} instead of {want}", got == want)
print(f"{n - len(bad)}/{n}", "crew words: all good" if not bad else "")
for x in bad[:40]:
    print("WRONG", x)
sys.exit(bool(bad))
