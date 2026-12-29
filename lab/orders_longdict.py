"""Order-corpus harness for the long and dictation kinds.

Sends each sentence of the given kinds through the real quick routes and the real Session,
with a recording stand-in for windows, agents and the brain, and writes what happened.

    python lab/orders_longdict.py [tune|final] [out.json]
"""
import json, os, re, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
LAB = Path(__file__).resolve().parent
if not (LAB.parent / "src" / "app.py").is_file():
    LAB = Path("T:/wt/terppilot/omp-DsRunLong/lab")
ROOT = LAB.parent
sys.path[:0] = [str(ROOT / "src"), str(LAB)]
import app, dictate, tongue, words, course, ledger
import said_test as T, soak_test as soak

REAL_DICTATE, REAL_NO_EARS = app.Session.dictate, app.Session.no_ears
ORDERS = Path("U:/scratch/terppilot/omp-swarm/orders")


class RecBox:
    open_end, latest, void = (), (), ()
    def __init__(self, session, where=None):
        self.session, self.where = session, where
        self.reads, self.displaced, self.whole, self.own, self.shown = True, False, "", [], []
        self.window = Fake(at=dict(window_id=1), title="", app="x.exe")
        self.typed, self.sent, self.style, self.inner = "", False, "plain", False
    def here(self, session): return True
    def fit(self, text, held=None, whole=True): return text
    def show(self, fitted, text=None):
        self.whole = text if text is not None else fitted
        self.shown.append(fitted)
        return True
    def shows(self): return True
    def lacks(self, text): pass
    def clipped(self, text): return ""
    def at_start(self): return True
    def password(self): return False


dictate.Box = RecBox
dictate.Dictation.watch = lambda self: None
dictate.Dictation.listen = lambda self: None


def fresh_dictation(s):
    if getattr(s, "dictation", None) and s.dictation.on:
        s.dictation.on = False
    s.dictation = dictate.Dictation(s)
    s.dictation.on = False
    s.mode = ""
    s.terppilot.goal = ""


def world():
    s = T.world()
    app.Session.dictate = REAL_DICTATE
    app.Session.no_ears = lambda self: None
    s.desktop.front = 7
    return s


def clear():
    for x in (T.DID, T.STEP, T.HEARD, T.ASKED, soak.seen):
        x.clear()


def passage_of(text):
    """The words the corpus means to be dictated, or ''."""
    if rest := words.behind(text):
        return rest, "behind"
    for sep in (":", "—", "–", ":", "："):
        if sep in text:
            head, _, tail = text.partition(sep)
            if re.search(r"(?i)write|take this down|type this note|put this text|note|dikt|schreib|escrib|dictad|dicte|escri|anota|annot|écris|écrit|dictée|note ça|scrib|dettatur|escreve|ditado|anota|dettatura|annota|scriv|scrivi", head):
                return tail.strip(), "sep"
    return "", ""


def classify(row, s, r):
    out = dict(id=row["id"], lang=row["lang"], kind=row["kind"], text=row["text"], expect=row["expect"])
    mode, d = s.mode, s.dictation
    steps = [x for x in T.STEP if isinstance(x, dict) or (isinstance(x, tuple) and len(x) == 2)]
    agents = [x for x in T.STEP if isinstance(x, dict) and x.get("do") == "agent"]
    quick_steps = [x for x in T.STEP if not (isinstance(x, dict) and x.get("do") == "agent")]
    did = list(T.DID)
    out.update(dict(
        mode=mode, did=did,
        quick=[q if isinstance(q, dict) else list(q) for q in quick_steps],
        agent=[dict(target=a.get("app") or a.get("to"), act=a.get("act"), text=a.get("text", "")) for a in agents],
        deliveries=[list(x) for x in getattr(s, "deliveries", [])],
        asked=list(T.ASKED), brain=bool(T.HEARD), prompt=(T.HEARD[-1][:600] if T.HEARD else ""),
        result=(r if isinstance(r, dict) else None),
        seen=[(m.get("t"), m.get("text"), m.get("status")) for m in soak.seen],
    ))
    # dictation specifics
    if mode == "dictate":
        typed = d.text if d.on else (d.box.whole if getattr(d, "box", None) else d.text)
        out.update(dict(dict_typed=typed, dict_on=bool(d.on)))
    else:
        out.update(dict(dict_typed="", dict_on=False))
    # route
    if mode == "dictate" or out["dict_on"]:
        out["route"] = "dictation"
    elif out["agent"]:
        out["route"] = "agent"
    elif out["asked"]:
        out["route"] = "question"
    elif out["quick"] or any(x for x in did if x not in ("mode dictate",)):
        out["route"] = "quick"
    elif T.HEARD:
        out["route"] = "brain"
    else:
        out["route"] = "nothing"
    return out


def run_route(s, row):
    T.before(s)
    fresh_dictation(s)
    clear()
    T.tongue.use(row["lang"] if row["lang"] in ("en", "de", "es", "fr", "pt", "it") else "en")
    r = None
    try:
        r = s.written(row["text"])
        time.sleep(.05)
    except Exception as e:
        return dict(id=row["id"], lang=row["lang"], kind=row["kind"], text=row["text"], expect=row["expect"],
                    error=repr(e), route="error", brain=False, quick=[], agent=[], asked=[], did=[])
    return classify(row, s, r)


DONE_WORD = re.compile(r"(?i)^(?:okay |ok |please |and |now )*(done|listo|pronto|fini|fatto|fertig|stop|stop dictating|done dictating)$")

def run_dictation(s, row):
    """The written text against what he meant: starters type the passage, end words end, commands do not type themselves."""
    text = row["text"]
    out = dict(id=row["id"], lang=row["lang"], kind=row["kind"], text=text, expect=row["expect"])
    T.before(s); fresh_dictation(s); clear()
    T.tongue.use(row["lang"] if row["lang"] in ("en", "de", "es", "fr", "pt", "it") else "en")
    expected_pass, how = passage_of(text)
    started = words.mode(text) == "dictate"
    if started or expected_pass:
        try:
            r = s.written(text)
        except Exception as e:
            out.update(error=repr(e)); return out
        d = s.dictation
        typed = d.text if d.on else (d.box.whole if getattr(d, "box", None) else d.text)
        out.update(dict(case="start", started=started, recognized=(s.mode == "dictate"), on=bool(d.on), mode=s.mode, typed=typed,
                        expected=dictate.written(expected_pass) if expected_pass else "",
                        excerpt_ok=(not expected_pass or t0(typed) == t0(dictate.written(expected_pass))),
                        brain=bool(T.HEARD), quick=[q if isinstance(q, dict) else list(q) for q in T.STEP], asked=list(T.ASKED),
                        did=list(T.DID)))
        return out
    if DONE_WORD.match(text.strip()):
        # start dictation, type one sentence, then the end word
        s.written("Type everything I say.")
        d = s.dictation
        d.add("The meeting is on Tuesday and the budget is approved.")
        before = d.text
        clear()
        d.add(text)
        time.sleep(.05)
        out.update(dict(case="end", on=bool(s.dictation.on), text_kept=s.dictation.text, word_typed=s.dictation.text != before,
                        ended=not s.dictation.on, seen=[(m.get("t"), m.get("text")) for m in soak.seen]))
        return out
    # command while dictating: seed text, then say it
    s.written("Type everything I say.")
    d = s.dictation
    seed = "Dear Sam, the meeting is on Tuesday at ten and the budget is approved. We need the invoice by Friday, thank you."
    d.add(seed)
    before = d.text
    clear()
    d.add(text)
    time.sleep(.05)
    out.update(dict(case="command", command=d.text == before, before=before, after=s.dictation.text, changed=s.dictation.text != before,
                    brain=bool(T.HEARD), did=list(T.DID), asked=list(T.ASKED)))
    return out


def t0(x):
    return " ".join(str(x).split()).casefold().strip(" .")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "measure":
        measure(); plans(); return
    split = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("tune", "final") else "tune"
    outp = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(f"U:/scratch/terppilot/omp-swarm/scratch/DsRunLong/{split}-result.json")
    rows = [json.loads(l) for l in open(ORDERS / f"{split}.jsonl", encoding="utf-8")]
    rows = [r for r in rows if r["kind"] in ("long", "dictation")]
    if os.environ.get("ONLY"): rows = [r for r in rows if r["id"] in os.environ["ONLY"].split(",")]
    s = world()
    results = []
    started = time.time()
    for n, row in enumerate(rows):
        T.tongue.use("en")
        route = run_route(s, row)
        if row["kind"] == "dictation":
            T.tongue.use("en")
            # reset the world cleanly between dictation probes
            T.before(s); fresh_dictation(s)
            dres = run_dictation(s, row)
            route["dictation"] = dres
        results.append(route)
        if n % 25 == 0:
            print(f"{n}/{len(rows)} {time.time()-started:.1f}s", flush=True)
    outp.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", outp, len(results), f"in {time.time()-started:.1f}s")



# ---- measurement: unknown edits typed vs ordinary text refused ----------------------
def measure():
    import collections, re, rewrite, spelling, figures, retouch, words, dictate
    rows = [json.loads(l) for l in open(ORDERS / "orders.jsonl", encoding="utf-8")]
    SAMPLE = "Dear Sam, the meeting is on Tuesday at ten. We need the invoice for Friday, thank you."
    def is_cmd(r):
        return r["kind"] == "dictation" and not (r["expect"].startswith("End dictation") or any(r["expect"].startswith(x) for x in ("Enter dictation", "Type the passage", "Write the dictated", "Type every word", "Type the message", "Dictate the note")))
    def handler(r):
        t = r["text"]; tongue.use(r["lang"]); e = tongue.en(t)
        if words.mode(t) == "dictate" or words.behind(t): return "start"
        if words.DONE.match(" ".join(words.clean(tongue.en(words.steadied(t))))) or dictate.STOP.fullmatch(" ".join(words.clean(tongue.en(t)))): return "end"
        if spelling.MODE.match(" ".join(words.clean(t))) or spelling.spelled(t) or spelling.spelled(e): return "spell"
        if figures.command(t): return "digits"
        if e.strip().rstrip(".!?").casefold() in ("new line", "new paragraph") and dictate.written(t) in ("\n", "\n\n"): return "format"
        if retouch.readings(e, True): return "retouch"
        try:
            if rewrite.order(t, SAMPLE) or rewrite.order(e, SAMPLE): return "rewrite"
        except Exception:
            pass
        return None
    typed, refused, handled_ord = [], [], collections.Counter()
    ncmd = 0
    for r in rows:
        h, u = handler(r), retouch.unhandled(r["text"], True)
        if is_cmd(r):
            ncmd += 1
            if not h and not u: typed.append((r["id"], r["lang"], r["text"][:60]))
        else:
            if h: handled_ord[(r["kind"], h)] += 1
            elif u: refused.append((r["id"], r["kind"], r["text"][:60]))
    verbs = "Change Delete Remove Replace Swap Select Move Update Open Add Cut Drop Clear Correct Fix Format Sort Translate Check Undo".split()
    objects = ["the old account before Friday", "is hard", "the filter every month", "the meeting to Friday", "the best option from the list", "your shoes at the door",
               "the printer by Monday", "the schedule for next week", "the lights when you leave", "the report before lunch", "the password every month",
               "the delivery address on the form", "the invoice to the finance team", "the email before sending it", "the old files from my desktop"]
    ord300 = [f"{v} {o}." for v in verbs for o in objects]
    fp = [x for x in ord300 if retouch.unhandled(x, True)]
    unknown = ["Split the last paragraph.", "Translate that into French.", "Rewrite that as a list.", "Erase that."]
    caught = [x for x in unknown if retouch.unhandled(x, True)]
    out = dict(rows=len(rows), command_rows=ncmd, command_typed=[x[0] for x in typed], ordinary_refused=[x[0] for x in refused],
               ordinary_handled={f"{k}:{h}": n for (k, h), n in handled_ord.items()}, ordinary300_refused=len(fp),
               unknown_caught=f"{len(caught)}/{len(unknown)}")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return out


def plans():
    import course, collections
    rows = [json.loads(l) for l in open(ORDERS / "orders.jsonl", encoding="utf-8")]
    L = [r for r in rows if r["kind"] == "long"]
    many = Fake(rows={i: dict(role="Edit", enabled=True) for i in range(8)})
    out = {}
    for split in ("tune", "final"):
        ids = {r["id"] for r in (json.loads(l) for l in open(ORDERS / f"{split}.jsonl", encoding="utf-8"))}
        sub = [r for r in L if r["id"] in ids]
        c = collections.Counter()
        for r in sub:
            tongue.use(r["lang"])
            c[(r["lang"], bool(course.plan_for(r["text"], None)), bool(course.plan_for(r["text"], many)))] += 1
        out[split] = {f"{k[0]}:none={k[1]},form8={k[2]}": n for k, n in sorted(c.items())}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return out

if __name__ == "__main__":
    main()
