"""Takes a wish through Studio: look, ask, rehearse, put it in as one undo step, play it there, and say what is there and what is not."""
import json
import re
import time
import uuid
from dataclasses import dataclass, replace

import pc
import studioblocks
import studioproof
import studiowish
import undo
from studiowish import literal, source

FAILURES = {"playing": "Stop the test first so the build stays in the place.", "moved": "You changed that part in Studio since I built it, so I left it alone.", "taken": "Something of that name is in the place already.",
            "busy": "Studio couldn't start an undo record. Finish the current edit first.", "local": "I couldn't find a free spot on a Baseplate in this place."}
FAILURES["saves"] = "There is already code in this place. Which module and calls should I use to load and save? I won't add a second save system."
PROJECT = ("Workspace", "ServerScriptService", "ServerStorage", "StarterPlayer", "StarterGui", "StarterPack", "ReplicatedFirst", "ReplicatedStorage", "Lighting", "SoundService", "Teams")
SERVER = {
    "kill": "local h = game:GetService('Players'):GetPlayers()[1].Character:FindFirstChildOfClass('Humanoid') h.Health = 0 return 'TP:OK'",
    "give": """local p, want = game:GetService('Players'):GetPlayers()[1], (string.lower(q.name):gsub('[%s_%-]', ''))
if q.name == 'sky.time' then game:GetService('Lighting').ClockTime = q.n return 'TP:OK' end
if want == 'health' then p.Character:FindFirstChildOfClass('Humanoid').Health = q.n return 'TP:OK' end
for _, x in p:GetDescendants() do if x:IsA('ValueBase') and (string.lower(x.Name):gsub('[%s_%-]', '')) == want then x.Value = q.n return 'TP:OK' end end
for _, x in {p, p.Character} do for k in x:GetAttributes() do if (string.lower(k):gsub('[%s_%-]', '')) == want then x:SetAttribute(k, q.n) return 'TP:OK' end end end
return 'TP:none'""",
}


@dataclass(frozen=True)
class Placed:
    studio: str
    made: studiowish.Made
    mark: str
    alone: bool                                 # a local place with no scripts but ours: only there Play is tried by itself


def studio(conn, name, q, model="Edit", code=None):
    return conn.luau("local q = " + literal(q) + "\n" + (code or source(name)), model)


def survey(conn, ours, reach=40):
    got = studio(conn, "studiosurvey", dict(ours=ours, services=PROJECT, reach=reach))
    if not got.startswith("place:"):
        raise pc.Trouble(FAILURES.get(got, "Studio couldn't tell me what is in the place."))
    row = json.loads(got[6:])
    if not row["origin"]:
        raise pc.Trouble(FAILURES["local"])
    return row


# ---- what changes from one version to the next --------------------------------------------
def paths(tree):
    """Each instance by where it stands: its names from the top, and the how-manieth of that name."""
    at, seen = {}, {}
    for x in tree:
        if x["op"] == "new":
            up = at[x["up"]] if isinstance(x["up"], int) else tuple(map(tuple, x["up"]))
            n = seen[up, x["name"]] = seen.get((up, x["name"]), 0) + 1
            at[x["id"]] = (*up, (x["name"], n))
    return at


def refs(v, at):
    if isinstance(v, (list, tuple)) and v and v[0] == "R" and isinstance(v[1], int):
        return ["R", [list(s) for s in at[v[1]]]]
    return v


def difference(old, new):
    """The operations that make the new version out of the old one, and the names of what they touch."""
    was, now = paths(old), paths(new)
    a, b = {was[x["id"]]: x for x in old if x["op"] == "new"}, {now[x["id"]]: x for x in new if x["op"] == "new"}
    ops, touched, gone, fresh = [], set(), set(), set()

    def under(path, some):
        return any(path[:i] in some for i in range(1, len(path)))

    def rebuilt(p):                             # a property that went back to its default can't be named, so the thing is made anew
        return p in a and (a[p]["class"] != b[p]["class"] or set(a[p]["props"]) - set(b[p]["props"]) or a[p]["attrs"].keys() - b[p]["attrs"].keys() or a[p]["tags"] != b[p]["tags"])

    for p in a:
        if (p not in b or rebuilt(p)) and not under(p, gone):
            gone.add(p)
            ops.append(dict(op="cut", at=[list(s) for s in p], name=a[p]["name"]))
            touched.add(p)
    for p, x in b.items():
        if p not in a or p in gone or under(p, gone):
            fresh.add(p)
            touched.add(p)
    for x in new:
        if x["op"] != "new":
            continue
        p = now[x["id"]]
        if p in fresh:
            up = now.get(x["up"]) if isinstance(x["up"], int) else None
            ops.append(x | dict(up=x["up"] if up is None or up in fresh else [list(s) for s in up], props={k: v if isinstance(v, (list, tuple)) and v and v[0] == "R" and isinstance(v[1], int) and now[v[1]] in fresh else refs(v, now) for k, v in x["props"].items()}))
            continue
        before = a[p]
        props = {k: refs(v, now) for k, v in x["props"].items() if refs(v, now) != refs(before["props"].get(k), was)}
        attrs = {k: v for k, v in x["attrs"].items() if v != before["attrs"].get(k)}
        text = x.get("source") if x.get("source") != before.get("source") else None
        if props or attrs or text is not None:
            touched.add(p)
            ops.append(dict(op="set", at=[list(s) for s in p], name=x["name"], props=props, attrs=attrs, old={k: refs(before["props"][k], was) for k in props if k in before["props"]},
                            **(dict(source=text, was=before.get("source")) if text is not None else {})))
    have = {json.dumps(x["at"]): x for x in old if x["op"] == "set"}
    for x in (y for y in new if y["op"] == "set"):
        before = have.pop(json.dumps(x["at"]), None)
        now_ = {k: v for k, v in x["props"].items() if not before or before["props"].get(k) != v}
        if now_:
            ops.append(dict(op="set", at=x["at"], name=x["name"], props=now_, old={k: (before or x)["props" if before and k in before["props"] else "old"].get(k) for k in now_}))
            touched.add((("", 1), (x["name"], 1)))
    for x in have.values():                     # a setting of the place that the new version leaves alone again
        ops.append(dict(op="set", at=x["at"], name=x["name"], props=x["old"], old=x["props"]))
    return ops, touched


def strayed(old, new, names):
    """What a correction changed although he did not name it. Scripts may change: their effect is what the old demands watch."""
    ops, touched = difference(old, new)
    want = [re.sub(r"[\s_-]", "", n).casefold() for n in names if n.strip()]
    kinds = {p: x["class"] for t in (old, new) for x, p in ((x, paths(t)[x["id"]]) for x in t if x["op"] == "new")}
    out = []
    for p in touched:
        plain = [re.sub(r"[\s_-]", "", s[0]).casefold() for s in p[2:]]
        if kinds.get(p) in ("Script", "LocalScript", "ModuleScript", "RemoteEvent", "Folder") or any(n == w or re.sub(r"\d+$", "", n) == w or len(w) > 3 and w in n for n in plain for w in want):
            continue
        out.append(p[-1][0])
    return sorted(set(out))


# ---- into the place ----------------------------------------------------------------------
def put(owner, window, conn, ops, fresh=(), clean=False):
    owner.confirm_target(window, conn)
    if conn.playing():
        raise pc.Trouble(FAILURES["playing"])
    owner.front(window, conn.title)
    mark = "TerpPilot build " + uuid.uuid4().hex[:12]
    got = studio(conn, "studioput", dict(mark=mark, ops=ops, fresh=[list(f) for f in fresh], clean=PROJECT if clean else False))
    if got != "built:" + mark:
        raise pc.Trouble(FAILURES.get(got, "Studio did not take it as I wrote it, so I took it back out" + (f": {got[7:]}" if got.startswith("unlike:") else ".")))
    return mark


def playable(demand):
    """What Studio's Play can be asked about: no hours of waiting, and nothing whose effect a script can't read there."""
    waits = sum(x.get("n") or 0 for x in demand.lines if x.get("act") == "wait") + sum(x.get("wait") or 0 for x in demand.lines)
    return waits <= 25 and not any(x.get("what") in ("sparks", "on") or x.get("act") in ("friends", "climb") for x in demand.lines)


def played(owner, window, conn, demands, limit=150):
    """The same judge on the same list, in Studio's own Play. One verdict for each demand: "" yes, a text no, None not tried."""
    out, since = [], time.monotonic()
    code = source("studiolive").replace("--JUDGE--", source("studiojudge"))
    for d in demands:
        if not playable(d) or time.monotonic() - since > limit:
            out.append(None)
            continue
        owner.front(window, conn.title)
        if conn.playing():
            raise pc.Trouble("A different test started. I left it alone.")
        conn.call("start_stop_play", is_start=True)
        try:
            deadline = time.monotonic() + 20
            while not conn.ready_to_play() or studio(conn, "", dict(act="start", demand=d.lines), "Client", code) != "started":
                owner.front(window, conn.title)
                if time.monotonic() > deadline:
                    raise pc.Trouble("Play did not become ready.")
                time.sleep(.25)
            out.append(watched(owner, window, conn, d, code))
        finally:
            owner.front(window, conn.title)
            if conn.playing():
                conn.call("start_stop_play", is_start=False)
                deadline = time.monotonic() + 10
                while not conn.editing() and time.monotonic() < deadline:
                    time.sleep(.15)
    return out


def watched(owner, window, conn, d, code):
    did, deadline = None, time.monotonic() + 45
    while time.monotonic() < deadline:
        owner.front(window, conn.title)
        got = studio(conn, "", dict(act="poll", did=did), "Client", code)
        did = None
        if got.startswith("result:"):
            return studiowish.Rehearsal.why(d, json.loads(got[7:]))
        if got.startswith("ask:"):
            n, _, row = got[4:].partition(":")
            what, *more = json.loads(row)
            if what == "key" and str(more[0]).startswith("Mouse"):
                conn.call("user_mouse_input", datamodel_type="Client", actions=[dict(action="mouseButtonDown" if more[1] else "mouseButtonUp", mouse_button="right" if more[0].endswith("2") else "left", x=640, y=360)])
            elif what == "key":
                conn.call("user_keyboard_input", datamodel_type="Client", actions=[dict(action="keyDown" if more[1] else "keyUp", key_code=more[0])])
            elif what in ("press", "click"):
                spot = dict(instance_path=more[0]) if what == "press" else dict(x=round(more[0]), y=round(more[1]))
                conn.call("user_mouse_input", datamodel_type="Client", actions=[dict(action="moveTo", **spot), dict(action="wait", wait_time_ms=100), dict(action="mouseButtonClick", mouse_button="left")])
            else:
                studio(conn, "", dict(name=more[0], n=more[1]) if more else {}, "Server", SERVER[what])
            did = int(n)
        elif got == "lost":
            return "the check was lost in Play"
        else:
            time.sleep(.1)
    return "it took too long in Play"


# ---- what he hears -----------------------------------------------------------------------
def join(rows):
    rows = [r.strip().rstrip(".") for r in rows]
    return rows[0] if len(rows) == 1 else ", ".join(rows[:-1]) + " and " + rows[-1] if rows else ""


def report(made, live=None):
    """What is there and what is not, in his own words. Nothing counts that was not seen to work."""
    wish, live = made.wish, live or [None] * len(made.wish.demands)
    bad = [d for d, v, seen in zip(wish.demands, made.verdicts, live) if v or seen]
    tried = sum(1 for v in live if v is not None)
    n, good = len(wish.demands), len(wish.demands) - len(bad)
    where = "in Studio's Play" if tried == n and n else f"in a rehearsal on this PC, {tried} of them in Studio's Play too" if tried else "in a rehearsal on this PC, not in Studio yet: press Play to see it"
    if bad:
        status = f"{good} of {n} things you asked for work"
    elif not made.done or tried < n:
        status = f"{good} rehearsal checks passed"
    else:
        status = "Both things you asked for work" if n == 2 else f"All {n} things you asked for work" if n > 1 else "It works"
    said = [f"{wish.name} is in the place. {status}, tried {where}."]
    untried = list(wish.untried) + [f'"{d.quote}" in Studio' for d, seen in zip(wish.demands, live) if seen is None]
    if untried:
        said.append("Not tried: " + join(untried) + ".")
    if any(live):
        said.append('For a script error in Output, keep Studio in front and say "Fix that error".')
    if bad:
        said.append("Not right yet: " + join([f'"{d.quote}"' if d.quote else d.want for d in bad]) + ".")
    if made.faults:
        said.append("Also wrong: " + join(made.faults[:2]) + ".")
    if wish.missing:
        said.append("Not possible here: " + join([f'"{q}" ({why.rstrip(".")})' for q, why in wish.missing]) + ".")
    if wish.invented:
        said.append("It only shows made-up players or scores so far, not the real ones: " + "; ".join(wish.invented[:3]) + ".")
    if wish.left:
        said.append("I did not check: " + ", ".join(wish.left[:6]) + ".")
    return " ".join(said)


# ---- one wish, one change -------------------------------------------------------------------
def asker(owner):
    """A conversation of its own for each build, so that an old one neither slows it down nor leaks into it."""
    h = owner.host
    h.forget(owner, finished=True)
    return lambda text: h.brain("deep", whose=owner).ask(text, before=h.terppilot.check)["final"]


def outline(placed):
    rows = []
    for p in placed:
        tops = [x["name"] for x in p.made.tree if x["op"] == "new" and x["class"] in ("Model", "Part", "Tool", "ScreenGui")][:20]
        rows.append(f"  {p.made.wish.name}: {', '.join(dict.fromkeys(tops))}. It does: {p.made.wish.say}")
    return "\n".join(rows)


def confirm(owner, window, conn, question, wish, extra):
    owner.host.say(wish.say)
    rows = [wish.say, *(f'Not possible here: {q}. {why}' for q, why in wish.missing), extra]
    owner.confirm_target(window, conn, question, " ".join(rows))


def failures(made, live):
    return replace(made, verdicts=tuple(v or (f"in Studio's Play: {seen}" if seen else "") for v, seen in zip(made.verdicts, live)))


def build(owner, window, conn, text):
    here = [p for p in owner.placed if p.studio == conn.id]
    if conn.playing():
        raise pc.Trouble(FAILURES["playing"])
    studiowish.tool("luau")                      # before anything is read, asked or written
    if studioblocks.requested(text) and (done := from_blocks(owner, window, conn, text, here)):
        return done
    return from_proof(owner, window, conn, text, here)


def from_proof(owner, window, conn, text, here):
    """The usual way: first what has to be seen and a script that plays it, then one build until it is, see studioproof.py. What is put in was played."""
    spot = survey(conn, [p.made.wish.name for p in here])
    ask, lines, others, origin = asker(owner), outline(here), [p.made.tree for p in here], tuple(spot["origin"])
    proof, asked, wrong = studioproof.tested(ask, text, lines, others, studioblocks.requested(text))
    if not proof.play or not proof.things:
        raise pc.Trouble("I couldn't turn that into something I can try out. Say what it is, and what happens when.")
    name, n = proof.name, 2
    while proof.name in spot["taken"]:
        proof, n = replace(proof, name=f"{name} {n}"), n + 1
    confirm(owner, window, conn, f"Build {proof.name} in {conn.title}", studiowish.Wish(text, proof.name, proof.say),
            "I will try: " + "; ".join(x.rstrip(".") for x in proof.must[:4]) + ". It goes in as one undo step, when it works in a rehearsal here. Nothing is saved or published.")
    got = studioproof.made(ask, text, lines, others, origin, first=(proof, asked, wrong), taken=spot["taken"])
    if not got.tree or not got.proven:
        raise pc.Trouble("I could not get it to work in the rehearsal, so I put nothing in: " + studioproof.short(got))
    mark = put(owner, window, conn, list(got.tree), [[*x["up"], [x["name"], 1]] for x in got.tree if x["op"] == "new" and not isinstance(x["up"], int)])
    before = list(owner.placed)
    owner.placed = before + [Placed(conn.id, studioproof.as_made(got, origin), mark, spot["alone"])]
    noted(owner, window, conn, mark, before, got.proof.name)
    return studioproof.report(got) + ' Say "Undo that" to take it all out.'


def from_blocks(owner, window, conn, text, here):
    """A whole small game: finished blocks, chosen and set by the model, and new code only for the rest. None: no block fits any of it."""
    game, names = studioblocks.requested(text), [p.made.wish.name for p in here]
    spot = survey(conn, names)
    ask, lines = asker(owner), outline(here)
    plan, _ = studioblocks.planned(ask, text, lines, game)
    if not plan or not plan.uses:
        return None
    taken = {x.casefold() for x in spot["taken"]} | {u.name.casefold() for u in plan.uses}
    name, n = plan.name, 2
    while plan.name.casefold() in taken:
        plan, n = replace(plan, name=f"{name} {n}"), n + 1
    saving = any(u.kind == "saving" for u in plan.uses)
    if saving and spot["scripts"]:
        raise pc.Trouble(FAILURES["saves"])
    reach = studioblocks.laid(plan)[1]
    if reach > 40:
        spot = survey(conn, names, reach)
    if game and tuple(spot["origin"]) != (0, 0, 0):
        raise pc.Trouble("A whole game needs a Baseplate with room around the spawn. Open a fresh one. Nothing changed.")
    extra = [f'New code, no finished block: "{q}".' for q, _ in plan.code] + [f'Not in it: "{q}".' for q in plan.left]
    if any(u.kind == "shop" for u in plan.uses):
        extra.append("The shop takes the game's own play money only.")
    if saving:
        extra.append("Players' numbers are kept between visits once you publish the game. In Studio nothing is kept.")
    extra.append("It goes in as one undo step" + (", then I try it in Play and stop." if spot["alone"] and not game else ".") + " Nothing is saved or published.")
    wish = studiowish.Wish(text, plan.name, studioblocks.said(plan), plan.cannot)
    confirm(owner, window, conn, f"Build {plan.name} in {conn.title}", wish, " ".join(extra))
    others, origin = [p.made.tree for p in here], tuple(spot["origin"])
    made = studioblocks.completed(ask, plan, lines, others, origin, spot["taken"])
    if not made or not made.tree or all(made.verdicts):
        raise pc.Trouble("I could not get it to work in the rehearsal, so I put nothing in: " + (studiowish.told(made).splitlines() if made else ["no answer"])[0].strip("- ")[:200])
    fresh = [[*x["up"], [x["name"], 1]] for x in made.tree if x["op"] == "new" and not isinstance(x["up"], int)]
    mark = put(owner, window, conn, list(made.tree), fresh, clean=saving)
    live = None
    if spot["alone"] and not game:
        try:
            live = played(owner, window, conn, made.wish.demands, 60)
        except pc.Declined:
            raise
        except pc.Trouble as e:
            owner.host.say(f"I could not try it in Play. {e}")
    before = list(owner.placed)
    owner.placed = before + [Placed(conn.id, made, mark, spot["alone"])]
    noted(owner, window, conn, mark, before, plan.name)
    return studioblocks.report(made, live) + ' Say "Undo that" to take it all out.'


def noted(owner, window, conn, mark, before, name):
    def back():
        owner.reverse(conn, window, mark)
        owner.placed = before
    undo.note(owner.host, "other", f"{name} in {conn.title}", back, do="roblox")


def proved(owner, window, conn, ask, made, mark, others, origin, fresh, lines):
    """Plays it in Studio. What fails only there goes back once, and the better version takes the place of the first, still one undo step."""
    try:
        live = played(owner, window, conn, made.wish.demands)
    except pc.Declined:
        raise
    except pc.Trouble as e:
        owner.host.say(f"I could not try it in Play. {e}")
        return None, made, mark
    worse = failures(made, live)
    if any(live) and not any(made.verdicts):
        new = studiowish.mend(ask, worse, others, origin)
        if new and new.done >= made.done and not any(new.verdicts):
            owner.confirm_target(window, conn)
            owner.done(conn.execute(act="undo", mark=mark))
            made, mark = new, put(owner, window, conn, list(new.tree), fresh)
            live = played(owner, window, conn, made.wish.demands)
    return live, made, mark


def change(owner, window, conn, text):
    here = [p for p in owner.placed if p.studio == conn.id]
    if not here:
        raise pc.Trouble("There is no build of mine in this Studio place to change. Say what you want built.")
    if conn.playing():
        raise pc.Trouble(FAILURES["playing"])
    old = meant(here, text)
    others = [p.made.tree for p in here if p is not old]
    ask = asker(owner)
    lost = ()
    if old.made.proof:
        made, names, lost = studioproof.changed(ask, old.made, text, others, strayed)
    else:
        made, names = studioblocks.changed(ask, old.made, text, others) if old.made.plan else studiowish.changed(ask, old.made, text, others, strayed)
    if not made or not made.tree:
        raise pc.Trouble("I could not get that change to work, so I left it as it was.")
    ops, _ = difference(old.made.tree, made.tree)
    if not ops:
        return "That is how it is already."
    confirm(owner, window, conn, f"Change {old.made.wish.name} in {conn.title}", made.wish, f"Only this changes: {', '.join(names) or 'how it behaves'}." + (f" No longer so: {join(lost[:3])}." if lost else "") + " One undo step.")
    mark = put(owner, window, conn, ops)
    live = None
    if old.alone and not made.proof:
        try:
            live = None if made.plan and made.plan.game else played(owner, window, conn, made.wish.demands, 60 if made.plan else 150)
        except pc.Trouble as e:
            owner.host.say(f"I could not try it in Play. {e}")
    before = list(owner.placed)
    owner.placed = [replace(p, made=made, mark=mark) if p is old else p for p in before]
    noted(owner, window, conn, mark, before, "the change to " + old.made.wish.name)
    return (studioproof.report(made.proof) if made.proof else (studioblocks.report if made.plan else report)(made, live)) + ' Say "Undo that" to put it back.'


def names_of(placed):
    w = placed.made.wish
    found = {x["name"] for x in placed.made.tree if x["op"] == "new"} | {w.name} | {m for d in w.demands for m in re.findall(r"\b([A-Z][A-Za-z]+)\d*\b", " ".join(d.steps))}
    return {p for n in found for p in re.findall(r"[a-z]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n).casefold()) if len(p) > 2} | {x for x in studiowish.words(w.text) if x not in studiowish.SOFT}


def meant(here, text):
    """The build whose things he names, the newest first."""
    said = set(studiowish.words(text))
    said |= {w.rstrip("s") for w in said}
    return max(reversed(here), key=lambda p: len(said & names_of(p)))
