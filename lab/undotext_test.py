"""Text put back after anything: he writes on in the same box, before "undo that", anywhere in it. What he wrote stays, what the program wrote goes, and what stood there before is back.

    python lab/undotext_test.py              thousands of made-up boxes, always the same ones, some seconds
    python lab/undotext_test.py look 60 7    looks for new ones, so many seconds long
    python lab/undotext_test.py tell 1234    one of them, with all that is known of it

Each letter knows who wrote it: he before, the program, or he afterwards. So what has to be there after the undo is known exactly. Where that cannot be told from the text alone, undo has to say that it left the box.
"""
import sys, random, time, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
import injection_test as I, native, undo
native.kind = lambda window_id: ""
undo.there = lambda hwnd: True
BEFORE = ["", "Milk", "Milk and eggs", "Hello Ann,", "Hello Ann, see you soon. ", "one\ntwo\nthree", "12", "It costs 12 euros", "ha ha", "- a\n- b\n", "Thanks Tom"]
OURS = ["Milk", "see you soon", "and bread", "ha", "a", "15", "Thanks", "Hello Ann, see you soon.", "one\ntwo", "x", "It costs 15 euros", "Best, Tom"]
HIS = ["z", " zed", "zed ", "Milk", " and bread", "7", ".", "\n", " ", "ha", "!", "Zoe\n"]


def text(cells): return "".join(c for c, _ in cells)
def flat(x): return " ".join(x.split())


class Box:
    """One box in a program, its letters each with whose they are."""
    def __init__(s, seed):
        r = s.r = random.Random(seed); s.was = [(c, "was") for c in r.choice(BEFORE)]; s.way = r.choice(("set", "add", "type", "type")); ours = [(c, "ours") for c in r.choice(OURS)]
        s.gone = []                          # what stood where the program wrote, and its place among the letters is where that is now
        if s.way == "set": s.gone, s.now, s.at = s.was, ours, 0
        elif s.way == "add": s.now = s.was + [(" ", "ours")] * bool(s.was and not s.was[-1][0].isspace()) + ours; s.at = len(s.was)
        else:
            a = r.randint(0, len(s.was)); b = a if r.random() < .6 else r.randint(a, len(s.was)); s.gone, s.now, s.at = s.was[a:b], s.was[:a] + ours + s.was[b:], a
        s.ours, s.written, s.edits, s.many = text(ours), text(s.now), [], sum(who == "ours" for _, who in s.now)
        s.page = I.Native(dict(role="Edit", label="Notes", value=text(s.was)), app="wordpad.exe", title="Notes")
        s.me = types.SimpleNamespace(past=undo.Past(), check=lambda: None, goal="undo that", act=s.act)

    def act(s, step, window): s.page.rows[step["id"]]["value"] = step["value"]

    def edit(s):
        """He puts something in, takes something out, or writes over it."""
        n, r = len(s.now), s.r; a = r.randint(0, n); b = a if r.random() < .6 else min(n, a + r.randint(1, 6)); new = [(c, "his") for c in (r.choice(HIS) if a == b or r.random() < .5 else "")]
        s.edits.append((a, text(s.now[a:b]), text(new))); s.now[a:b] = new

    def ideal(s):
        """What has to stand there afterwards. None: nothing of the program's is left whole, and what it had replaced has no place any more."""
        left = [i for i, (_, who) in enumerate(s.now) if who == "ours"]
        if not left: return None
        out = [c for c, who in s.now]; out[left[0]] = text(s.gone)
        for i in left[1:]: out[i] = ""
        return "".join(out)

    def run(s, edits):
        s.me.past.begin(); row = s.page.rows[1]; done = undo.about(s.me, dict(do=("set" if s.way == "add" else s.way), id=1, **({"text": s.ours} if s.way == "type" else {"value": s.ours}), **({"add": True} if s.way == "add" else {})), s.page, dict(row))
        row["value"] = s.written; done(dict(do=s.way, **({"text": s.ours} if s.way == "type" else {"value": s.ours})))
        for _ in range(edits): s.edit()
        had = row["value"] = text(s.now); s.me.past.begin(); s.said = undo.take(s.me, dict(do="undo")); got = row["value"]
        return had, got


def wrong(seed):
    """Two things may never be. All that is his, from before and from afterwards, is there when undo says that it is done; and when nobody has touched the box since, it is as it was before."""
    s = Box(seed); had, got = s.run(s.r.randint(0, 2)); s.had, s.got, s.want = had, got, s.ideal(); good = bool(s.said and s.said[0]); was = flat(text(s.was))
    if not s.edits: return None if flat(got) == was else "nobody touched it, and it does not go back", s
    if got == had: return None, s
    if not good: return "it says that it left the box, and changed it", s
    rest = list(got); lost = [c for c, who in s.now if who != "ours" and not c.isspace() and not (c in rest and (rest.remove(c) or True))]
    # he put the program's own words there once more, over the ones that it wrote: from the text alone nobody can tell which letters are his
    again = sum(who == "ours" for _, who in s.now) < s.many and any(had.startswith(s.ours, i) and {who for _, who in s.now[i:i + len(s.ours)]} not in ({"was"}, {"ours"}) for i in range(len(had)))
    return "letters of his are lost" if lost and not again else None, s


def told(what, s): return f"{what}\n   before  {text(s.was)!r}\n   {s.way:7} {s.ours!r} -> {s.written!r}\n   he then {s.edits} -> {s.had!r}\n   undo    {s.got!r}\n   ideal   {s.want!r}\n   said    {s.said}"


if __name__ == "__main__":
    if sys.argv[1:2] == ["tell"]: print(told(*wrong(int(sys.argv[2])))); sys.exit()
    look = sys.argv[1:2] == ["look"]; end, seed, found, n = time.time() + (float(sys.argv[2]) if look else 60), int(sys.argv[3]) * 10 ** 7 if look else 0, {}, 0
    while time.time() < end and (look or n < 20000):
        what, s = wrong(seed); n += 1
        if what:
            key = what, s.way; size = len(s.had) + len(text(s.was)) + 20 * len(s.edits)
            found.setdefault(key, []).append((size, seed, told(what, s)))
        seed += 1
    for key, all_ in found.items():
        print("FAIL", key[0], f"({key[1]}): {len(all_)} of {n}")
        for size, seed, t in sorted(all_)[:3 if look else 1]: print("  seed", seed, t)
    if not found: print("PASS", n, "boxes: what he wrote stays, and what was there is back")
    sys.exit(bool(found) and not look)
