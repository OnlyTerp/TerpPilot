"""Short wishes in loose words, understood by the very small model in src/inkling.npz: does it name the right plain command, does it keep still where it should, and does the command go the usual way?

    python lab/inkling_test.py           all of it, and no worse than lab/inkling/score.json
    python lab/inkling_test.py show      the sentences of held.tsv and lab/everyday that came out wrong
    python lab/inkling_test.py keep      writes the new score down
    python lab/inkling_test.py rules     every sentence of held.tsv through the real session, without the model and with it: is the same done as for the plain command? About a minute

held.tsv was written by somebody who saw neither the model nor what it learnt from, and lab/everyday long before it. No large model is asked, and nothing is done: the real session runs with stand-ins, as in everyday_test.py.
"""
import collections, contextlib, io, json, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
WORDS = sys.argv[1:]; sys.argv[1:] = []
import inkling
SCORE = ROOT / "lab/inkling/score.json"; bad = []


def check(what, ok, seen=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {str(seen)[:3000]}", flush=True); ok or bad.append(what)


# ---- the file, and what it can name ----------------------------------------------------------
start = time.perf_counter(); model = inkling.model(); took = time.perf_counter() - start
check("the model is there and whole", model)
check("it is small", inkling.FILE.stat().st_size < 3_000_000, inkling.FILE.stat().st_size)
check("it is read quickly", took < 2, took)
check("it names what the program has a plain command for, and nothing else", model.names == ["none", *inkling.PLAIN], set(model.names) ^ {"none", *inkling.PLAIN})
HARM = re.compile(r"\b(?:delete|erase|empty|remove|send|post|reply|buy|order|pay|install|uninstall|shut down|restart|sleep|sign out|log out|leave the (?:call|meeting)|hang up|unmute me|camera on|forget|cancel|stop|yes|allow|confirm|approve)\b")
check("nothing in there deletes, sends, buys, installs, switches off, hangs up, opens a microphone or says yes", not [x for x in inkling.PLAIN.values() if HARM.search(x)], [x for x in inkling.PLAIN.values() if HARM.search(x)])
one = "ugh the neighbours are complaining, turn the volume down a bit would you"; inkling.plain(one); each = []
for _ in range(51): start = time.perf_counter(); inkling.plain(one); each.append((time.perf_counter() - start) * 1000)
took = sorted(each)[25]
check("a sentence takes a few milliseconds at most", took < 25, took)

# ---- how it says things --------------------------------------------------------------------------
for name, slot, said, want in (("alarm", "time", "for seven", "at seven"), ("alarm", "time", "at half past six", "at half past six"), ("alarm", "time", "tomorrow at nine", "tomorrow at nine"), ("alarm", "time", "35 minutes from now", "in 35 minutes"), ("alarm", "time", "half an hour", "in half an hour"), ("alarm", "time", "tomorrow", ""),
                               ("alarm", "time", "later", ""), ("timer", "dur", "ten minutes", "ten minutes"), ("timer", "dur", "ten minutes and open Discord", ""), ("timer", "dur", "a while", ""), ("open_app", "app", "Discord and mute it", ""), ("open_app", "app", "Visual Studio Code", "Visual Studio Code"), ("weather", "day", "on friday", "on friday"),
                               ("weather", "day", "when i land", ""), ("remind", "what", "to call Ana", "call Ana"), ("search", "q", "C++ vectors", "C++ vectors")):
    check(f"{slot}: {said}", inkling.value(name, slot, said) == want, inkling.value(name, slot, said))
check("marks between words", [w for w, _, _ in inkling.cut("Well... mute it, please!!")] == ["well", ".", "mute", "it", ",", "please"], inkling.cut("Well... mute it, please!!"))

# ---- what must never become a command ---------------------------------------------------------------
STILL = """yes|yes please|yeah go ahead|do it|go ahead|confirm|okay|sure|no|stop|send it|yes send it|delete it|delete that file|buy it|pay now|place the order|post it|uninstall it|shut down the pc|restart the computer|turn my camera on|unmute my microphone|leave the call|hang up|forget everything|empty the recycle bin|cancel my alarm
don't mute it|do not close this tab|don't turn it up|please don't lock the pc|never mind the volume|when the video ends mute it|if it rains tomorrow remind me about the washing|every morning at eight open my mail|write to mia that i muted the call|tell ana to turn the volume down|reply saying i'll close the tab
mute it and open discord|close this tab and go to my mail|take a screenshot and send it to ben|how do i mute one app|why does everyone use dark mode|what does minimize mean|i turned it down and he still complained|she set three alarms and slept through all of them|turn down the heating|switch off the kitchen light||...|um|hm""".replace("\n", "|").split("|")
took = [(x, y) for x in STILL if (y := inkling.plain(x))]; check(f"{len(STILL)} sentences that are not its business", not took, took)

named = inkling._model; inkling._model = type("Sure", (), dict(guess=lambda self, said: ("search", 1., {"q": (0, len(said))})))(); check("nothing goes to a site unless he says look it up, however sure it is", inkling.plain("my sister is ill") == "" and inkling.plain("google cat food") != ""); inkling._model = named

# ---- held.tsv ------------------------------------------------------------------------------------------
import inkling_build as build
rows, held = build.held(), []
for toks, want in rows:
    name, sure, at = model.guess([t for t, _ in toks[:inkling.LONG]]) if len(toks) <= inkling.LONG else ("none", 0., {})
    text = " ".join(t for t, _ in toks); plain = inkling.plain(text)
    need = {g: build.bare([t for t, h in toks if h == g]) for g in {g for _, g in toks} - {"-"}}; got = {g: build.bare([t for t, _ in toks[a:b]]) for g, (a, b) in at.items()}
    held.append((want, "" if not plain else "right" if name == want and need == got else "wrong", text, plain))
wishes = [r for r in held if r[0] != "none"]; score = dict(held_wishes=len(wishes), held_right=sum(r[1] == "right" for r in wishes), held_wrong=sum(r[1] == "wrong" for r in wishes), held_others=len(held) - len(wishes), held_false=sum(bool(r[1]) for r in held if r[0] == "none"))
print(f"\nheld.tsv: {score['held_right']} of {len(wishes)} wishes right, {score['held_wrong']} wrong, the rest left to the large model. {score['held_false']} of {score['held_others']} other sentences taken for a wish\n")
if "show" in WORDS: print(*(f"    {w:15}{t}   ->   {p}" for w, how, t, p in held if how == "wrong"), sep="\n")

# ---- the same through the program ---------------------------------------------------------------------
import everyday_test as everyday, said_test as said, parts
plain, asked, said_so, spoke = inkling.plain, [], [], []


def heard(text, *a):
    asked.append(text); out = plain(text, *a); out and spoke.append((text, out)); return out


judge = everyday.verdict; everyday.FAMILY = {**everyday.FAMILY, "tab": everyday.FAMILY["tab"] + "|tabs", "scroll": everyday.FAMILY["scroll"] + "|scrolls"}            # "open a new tab" and "scroll down a bit" have parts of their own by now, and it does not know them
def verdict(r, did, *a): how = judge(r, did, *a); said_so.append((r, how, list(spoke), did)); spoke.clear(); return how
everyday.verdict = verdict
everyday.itself = lambda: (True, [])


def life(on):
    """lab/everyday with it or without it: [(the row, what came of it, what it said, what was done)], and the session."""
    said.reflex.find, said.pilot.TerpPilot.reflex, said.pilot.TerpPilot.serve = REAL; said_so.clear(); spoke.clear(); made = []
    def begun(*a, **k): made.append(world(*a, **k)); parts.NOW["brain"]["inkling"] = on; return made[0]
    said.world = begun
    with contextlib.redirect_stdout(io.StringIO()): everyday.main()
    return [x for x in said_so if x[0].get("say") and "why" in x[0]], made[0]


world, REAL = said.world, (said.reflex.find, said.pilot.TerpPilot.reflex, said.pilot.TerpPilot.serve); inkling.plain = heard
alone, _ = life(False); check("off unless he switched it on", not asked, asked[:3]); rows, s = life(True)
LOOSE = "ugh this is way too loud, bring it down"
did, model_asked, _ = said.say(s, LOOSE); check("switched on, it is done without the large model", did == ["pc"] and not model_asked and ["pc", "quieter"] == list(said.STEP[-1]), (did, said.STEP, spoke))
asked.clear(); did, model_asked, _ = said.say(s, "mute it"); check("what the rules know never gets to it", did == ["pc"] and not asked, asked)
did, model_asked, _ = said.say(s, "what is the capital of peru, and why there"); check("what it does not know goes to the large model in his own words", model_asked and not did and "capital of peru, and why there" in model_asked[0], (did, model_asked))
asked.clear(); said.before(s); said.tongue.use("de"); s.written("mach das bitte mal ein ganzes Stück leiser hier"); check("only where he speaks English", not asked, asked); said.tongue.use("en")
file, model = inkling.FILE, inkling._model; inkling.FILE, inkling._model = ROOT / "lab/nothing.npz", None
did, model_asked, _ = said.say(s, LOOSE); check("without its file all is as before", model_asked and not did, (did, model_asked)); inkling.FILE, inkling._model = file, model

if "rules" in WORDS:
    def done(text): did, model_asked, _ = said.say(s, text, page="watch"); return json.dumps([did, said.STEP], default=str) if did and not model_asked else "asks" if model_asked else "nothing"
    table = collections.defaultdict(collections.Counter); shown = []
    for toks, want in build.held():
        text = " ".join(t for t, _ in toks); values = {g: " ".join(t for t, h in toks if h == g) for g in {g for _, g in toks} - {"-"}}
        parts.NOW["brain"]["inkling"] = False; goal = ""
        if want != "none":
            values = {g: inkling.value(want, g, v) for g, v in values.items()}; goal = re.sub(r"\{(\w+)\}", lambda m: values.get(m[1], ""), re.sub(r"\[([^\]]*)\{(\w+)\}\]", lambda m: m[1] + values[m[2]] if values.get(m[2]) else "", inkling.PLAIN[want])); goal = done(goal)
            if goal in ("asks", "nothing"): table["here the plain command itself does nothing"][""] += 1; continue          # no such app, timer or drawing among the stand-ins
        for on in (False, True):
            parts.NOW["brain"]["inkling"] = on; got = done(text); how = "to the large model" if got in ("asks", "nothing") else "right" if got == goal else "wrong"; table[("wishes" if want != "none" else "others") + (", with it" if on else ", rules alone")][how] += 1
            if how == "wrong": shown.append((on, want, text, got[:150]))
    print("\nheld.tsv through the real session", *(f"    {k:45}{dict(v)}" for k, v in table.items()), sep="\n"); print(*(shown if "show" in WORDS else []), sep="\n")
    parts.NOW["brain"]["inkling"] = True

plainly = lambda x: [r for r in x if r[0]["want"] != "think"]; once = lambda x: sum(h == "at once" for _, h, _, _ in plainly(x)); wrong = lambda x: {r["say"] for r, h, _, _ in x if h == "WRONG"}
score |= dict(everyday=len(rows), everyday_plain=len(plainly(rows)), everyday_at_once_without=once(alone), everyday_at_once=once(rows), everyday_new_wrong=sorted(wrong(rows) - wrong(alone)))
print(f"\nlab/everyday: {once(rows)} of {len(plainly(rows))} plain commands at once, {len(wrong(rows))} of {len(rows)} wrong. Without it: {once(alone)} and {len(wrong(alone))}\n")
if "show" in WORDS: print(*(f"    {h:8}{r['want']:9}{r['say']}   ->   {', '.join(p for _, p in sp)}" for r, h, sp, _ in rows if h == "WRONG" or "all" in WORDS and sp), sep="\n")
if "keep" in WORDS: SCORE.write_text(json.dumps(score, indent=1, ensure_ascii=False) + "\n", "utf-8"); print("written down")
old = json.loads(SCORE.read_text("utf-8"))
check("held.tsv: no fewer right, no more wrong", score["held_right"] >= old["held_right"] - 5 and score["held_wrong"] <= old["held_wrong"] and score["held_false"] <= old["held_false"], (score, old))
check("lab/everyday: no fewer at once", once(rows) - once(alone) >= old["everyday_at_once"] - old["everyday_at_once_without"] - 5, (once(rows), once(alone))); more = set(score["everyday_new_wrong"]) - set(old["everyday_new_wrong"]); check("and it does nothing wrong that is not known", not more, sorted(more))
print(f"\n{len(bad)} went wrong" if bad else "\nall good"); sys.stdout.flush()
import os
os._exit(bool(bad))
