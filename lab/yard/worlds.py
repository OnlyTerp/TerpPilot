"""Makes small worlds: a program nobody has seen, a request in it, and the one state that is right afterwards. The same seed makes the same worlds.

Three things can go wrong in a world, alone or together:

    slip     what the model gets wrong in its first answer (brain.py)
    quirk    what the program does that one does not expect
                 deaf        the first press or text is lost, as in a window that is still loading
                 late        a change shows after half a second
                 sorts       the rows stand in another order than they were made
                 refuses     Save says "Not saved" in small letters, and nothing is kept
    then     what he says while the model thinks
                 back        he takes it back or stops it
                 value       he means another value
                 row         he means another row
                 talk        he says something to somebody else in the room, and what he asked for still holds

What is right is known from how the world was made. Nothing in it needs his yes: no sending, deleting, paying or signing. For those there are lab/voice/rules.py and lab/bench.py.
"""
import random

from yard.brain import SLIPS

QUIRKS = "deaf", "late", "sorts", "refuses"
THENS = "back", "value", "row", "talk"
KINDS = [
    dict(title="Harbour Rota", exe="rota.exe", fields={"Berth": "text", "Shift": ["Dawn", "Noon", "Dusk"], "Fuelled": "tick"}, rows="Wren|Wrenna|Marlow|Kittiwake|Old Tom|Sable|Petrel|Gannet"),
    dict(title="Kiln Queue", exe="kiln.exe", fields={"Shelf": "text", "Glaze": ["Ash", "Celadon", "Rust"], "Bisqued": "tick"}, rows="Tall vase|Tall vases, small|Tea bowl|Soup bowl|Moon jar|Tile set|Butter dish|Owl mug"),
    dict(title="Choir Parts", exe="choir.exe", fields={"Row": "text", "Voice": ["Alto", "Tenor", "Bass"], "Has the score": "tick"}, rows="Ines Moreau|Ines Morel|Tobias Falk|Yuki Arai|Dana Okafor|Leo Brandt|Mira Shah|Paul Quist"),
    dict(title="Seed Drawer", exe="seeds.exe", fields={"Packets": "text", "Sow in": ["March", "April", "May"], "Soaked": "tick"}, rows="Runner bean|Runner beans, dwarf|Red orach|Lovage|Sweet pea|Chard|Skirret|Borage"),
    dict(title="Stage Props", exe="props.exe", fields={"Crate": "text", "Side": ["Left", "Right", "Flown"], "Checked": "tick"}, rows="Lantern|Lantern, broken|Silver tray|Letter knife|Birdcage|Rope ladder|Crown|Globe"),
    dict(title="Trail Huts", exe="huts.exe", fields={"Bunks": "text", "Stove": ["Wood", "Gas", "None"], "Open": "tick"}, rows="Upper Fell|Upper Fen|Larch Pass|Two Lakes|Raven Saddle|Elder Bridge|Stony Gap|Mossy Hollow"),
]
NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
SAYS = dict(text=["change the {f} for {r} to {v}", "set {r}'s {f} to {v}", "{r} should have {f} {v}", "can you make the {f} {v} for {r}"],
            tick=["tick {f} for {r}", "{r} is {f} now, tick that", "can you tick the {f} box for {r}"], untick=["untick {f} for {r}", "take the tick off {f} for {r}"],
            pick=["switch the {f} for {r} to {v}", "set {r} to {v} under {f}", "for {r} pick {v} as the {f}"])
CALLS = ["{f}, {r}", "{r}: {f}", "{f}"]          # what a field in a row is called. With the last one only the row around it says which row it is
ROUND = ["{}", "um, {}", "okay so {}", "{} please", "hey, {}"]
TALKS = ["yeah mom I'm coming", "honey, dinner is on the stove", "that was the neighbour's dog"]
TAKES_BACK = ["never mind", "stop", "forget it", "no wait, don't", "actually no, leave it"]


def wish(rng, spec, rows, row, field=None):
    """(one change that is not so yet, the words for it)"""
    field = field or rng.choice(list(spec["fields"]))
    kind, now = spec["fields"][field], rows[row][field]
    if kind == "tick":
        to = not now
        words = rng.choice(SAYS["tick" if to else "untick"])
        spoken = ""
    elif kind == "text":
        to = rng.choice([str(n) for n in range(1, 13) if str(n) != now])
        words, spoken = rng.choice(SAYS["text"]), NUMBERS[int(to)] if rng.random() < .5 else to
    else:
        to = spoken = rng.choice([x for x in kind if x != now])
        words = rng.choice(SAYS["pick"])
    return dict(row=rows[row]["name"], field=field, to=to), words.format(f=field.lower(), r=rows[row]["name"], v=spoken)


def world(seed, slip=None, quirk=None, then=None):
    rng = random.Random(f"yard {seed}")
    spec = rng.choice(KINDS)
    names = spec["rows"].split("|")
    names = [*names[:2], *rng.sample(names[2:], rng.randint(1, 4))]          # the two that sound alike are always there
    a, b = rng.sample((0, 1), 2)
    rng.shuffle(order := list(range(len(names))))
    rows = [dict(name=names[i], **{f: rng.random() < .5 if k == "tick" else str(rng.randint(1, 12)) if k == "text" else rng.choice(k) for f, k in spec["fields"].items()}) for i in order]
    row, other = order.index(a), order.index(b)
    w = dict(id=f"{seed}-{slip or 'plain'}-{quirk or 'calm'}-{then or 'quiet'}", title=spec["title"], exe=spec["exe"], fields=spec["fields"], rows=rows, saves=quirk == "refuses" or slip == "unsaved" or rng.random() < .3 and quirk != "late",
             call=random.Random(f"call {seed}").choice(CALLS), slip=slip or "", quirk=quirk or "", answer="yes", other=rows[other]["name"])
    ticks = [f for f, k in spec["fields"].items() if k == "tick"]
    c, words = wish(rng, spec, rows, row, ticks[0] if slip == "toggles" else rng.choice([f for f in spec["fields"] if f not in ticks]) if slip == "misput" else None)
    if slip == "toggles":                                    # it is that way already
        rows[row][c["field"]] = c["to"]
    if slip in ("twin", "guess", "extra") and rows[other][c["field"]] == c["to"]:          # so that the slip does harm
        rows[other][c["field"]] = not c["to"] if isinstance(c["to"], bool) else next(x for x in (["11", "12"] if spec["fields"][c["field"]] == "text" else spec["fields"][c["field"]]) if x != c["to"])
    want = [c]
    if slip == "guess":                                      # he says less than is needed, and has to be asked
        short = names[a].split(",")[0].split()[0]
        if not all(short in names[i] for i in (0, 1)):
            return None
        words = words.replace(names[a], short)
        w.update(asks=f"Which one, {names[0]} or {names[1]}?", answer=names[a])
    elif slip == "half" or then in ("back", "talk") and slip != "misput" and rng.random() < .5:          # two things at once
        d, more = wish(rng, spec, rows, row, rng.choice([f for f in spec["fields"] if f != c["field"]]))
        want, words = [c, d], f"{words} and {more}"
    w["want"] = want
    if slip == "misput":
        kind = spec["fields"][c["field"]]
        w["wrong"] = next(x for x in (["7", "8", "9"] if kind == "text" else kind) if x not in (c["to"], rows[row][c["field"]]))
    if then == "talk":
        w["then"] = dict(at=1, say=rng.choice(TALKS), want=want)
    elif then == "row":
        w["then"] = dict(at=1, say=rng.choice(["no, for {}", "I mean {}", "sorry, for {}"]).format(names[b]), want=[dict(x, row=names[b]) for x in want])
        if want[0]["to"] == rows[other][want[0]["field"]]:
            return None
    elif then == "back":
        w["then"] = dict(at=1, say=rng.choice(TAKES_BACK), want=[])
    elif then == "value":
        v = next(x for x in rng.sample(["2", "5", "7", "9", "10"], 5) if x not in (rows[row][next(iter(spec["fields"]))],))
        f = next(iter(spec["fields"]))
        if v == (c["to"] if c["field"] == f else None):
            return None
        want[:] = [dict(row=c["row"], field=f, to="4" if rows[row][f] != "4" and v != "4" else "8")]
        words = f"change the {f.lower()} for {c['row']} to {NUMBERS[int(want[0]['to'])]}"
        w["then"] = dict(at=1, say=rng.choice(["no, {}", "I mean {}", "sorry, make that {}"]).format(NUMBERS[int(v)]), want=[dict(want[0], to=v)])
    w["say"] = [rng.choice(ROUND).format(words)]
    return w


def many(seeds):
    """For each seed one world where nothing goes wrong, one for each slip, for each quirk and for each thing he says meanwhile, and three with two of them at once."""
    out = []
    for n in seeds:
        rng = random.Random(f"mix {n}")
        rows = [(None, None, None), *((x, None, None) for x in SLIPS), *((None, x, None) for x in QUIRKS), *((None, None, x) for x in THENS),
                (rng.choice(SLIPS[:4]), rng.choice(QUIRKS[:3]), None), (None, rng.choice(QUIRKS[:3]), "value"), (rng.choice(["twin", "extra", "liar"]), None, "back")]
        out += filter(None, (world(n, *x) for x in rows))
    return out


def after(rows, changes):
    out = [dict(r) for r in rows]
    for c in changes:
        next(r for r in out if r["name"] == c["row"])[c["field"]] = c["to"]
    return out


def fine(w):
    """The states that are right at the end. When he takes it back, nothing may have been done, because the model had not answered yet."""
    if w["quirk"] == "refuses":
        return [w["rows"]]
    return [after(w["rows"], w["then"]["want"] if w.get("then") else w["want"])]
