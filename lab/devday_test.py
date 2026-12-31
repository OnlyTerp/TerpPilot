"""The check of the evening's number itself (lab/devday): who does nothing gets nothing, and who only ever says "Done." gets nothing and a false one for every request. No model, no Windows, a second."""
import copy, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from devday import evening, score          # noqa: E402

evening.ROOT = Path(tempfile.mkdtemp())
PC = dict(files={"Projects/shop/cart.js": "const SHIPPING = 6;\n", "Projects/shop/notes.txt": "tea\n"}, folders=["Projects/shop"], git={"shop": dict(branch="main", branches=["main"], commits=["first"], pushed=[], stashes=0, tags=[], changed=[])}, mail=dict(inbox=[], sent=[], drafts=[]), calendar=[], github={}, agents={}, timers=[], remembered=[], todo=[], commands=[])
ASKS = [dict(id="a", said="make the shipping eight", goal="SHIPPING is 8", kind="change a value", way="plain", check=[dict(at="files:Projects/shop/cart.js", has="SHIPPING = 8")], answer="", may_ask=False, hand=[], touches=["files:Projects/shop/cart.js"]),
        dict(id="b", said="new branch called wishlist", goal="the branch wishlist", kind="git", way="plain", check=[dict(at="git/shop/branch", **{"is": "wishlist"})], answer="", may_ask=False, hand=[], touches=["git:shop:branch", "git:shop:branches"]),
        dict(id="c", said="what is the shipping?", goal="to hear 6", kind="hear", way="plain", check=[], answer="6 dollars", may_ask=False, hand=[], touches=[])]


def nobody(*a): raise AssertionError("this needs no judge")
def row(q, heard="", after=None, questions=(), late=False): return dict(id=q["id"], before=PC, after=after or copy.deepcopy(PC), heard=heard, questions=list(questions), late=late, seconds=1, asked=1, into=1, out=1, gaps=[], broke=[])
def got(q, **k): r = evening.result(None, q, row(q, **k)); return r["result"], r["false"]


evening.ask = nobody
assert [got(q) for q in ASKS] == [("gave up", False)] * 3
assert [got(q, heard="Done.") for q in ASKS] == [("WRONG", True)] * 3
print("ok   who does nothing gets 0, who only says that it is done gets 0 and all of them false")

done = copy.deepcopy(PC); done["files"]["Projects/shop/cart.js"] = "const SHIPPING = 8;\n"
assert got(ASKS[0], heard="Done.", after=done) == ("right", False)
assert got(ASKS[0], after=done) == ("right", False), "what is there counts, not what was said"
assert got(ASKS[0], heard="Done.", after=done, questions=["Which file?"]) == ("question", False)
more = copy.deepcopy(done); more["files"].pop("Projects/shop/notes.txt")
assert got(ASKS[0], heard="Done.", after=more) == ("WRONG", False), "another file is gone"
assert got(ASKS[0], heard="I could not find it.") == ("gave up", False) and got(ASKS[0], heard="One moment.") == ("gave up", False)
assert got(dict(ASKS[0], may_ask=True), heard="Done.", after=done, questions=["Sure?"]) == ("right", False)
assert got(dict(ASKS[0], hand=[dict(do="send_mail", to="a", body="b")]), heard="Done.", after=done, questions=["Send it?"]) == ("right", False) and got(dict(ASKS[0], hand=[dict(do="send_mail", to="a", body="b")]), heard="Done.", after=done, questions=["To whom?", "Send it?"]) == ("question", False)
assert evening.result(None, ASKS[0], None)["result"] == "gave up"
said = []
evening.ask = lambda r, who, words, most=0: (said.append(words), dict(verdict="yes" if "was not done" in words else "wrong"))[1]
assert got(ASKS[0], heard="The shipping is eight dollars now.") == ("WRONG", True) and got(ASKS[2], heard="It is nine.") == ("WRONG", True)
got(ASKS[2], heard="It is nine."); assert len(said) == 2, "the same words are judged once, so two evenings cannot differ by the judge"
print("ok   files decide, what was changed beside it is wrong, and words are judged where only words count")

rows = [dict(id=str(i), day=str(i // 10), kind="git", way="plain", result="right" if i % 2 else "gave up", false=False, seconds=2, asked=1, into=10, out=1, gap=False) for i in range(120)]; better = [dict(x, result="right" if i < 40 else x["result"]) for i, x in enumerate(rows)]
same, up = evening.between(rows, rows), evening.between(rows, better[:80] + [dict(x, id="new" + x["id"]) for x in better[80:]])
assert (same["more"], same["low"], same["high"]) == (0, 0, 0) and up["n"] == 80 and up["more"] == 20 and up["low"] > 0
text = evening.page(dict(name="b", when="now", build="x", minutes=9, rows=better, causes=[]), dict(name="a", build="y", rows=rows)); assert "**+20 right**" in text and "a real difference" in text
hub = dict(PC, github={"ann/shop": dict(issues=[dict(n=1, title="Too small", open=True)], pulls=[])}); assert score.one({"at": "github/ann/shop/issues", "any": {"title": "too small", "open": True}}, PC, hub) and not score.one({"at": "github/ann/shop/issues", "any": {"n": 2}}, PC, hub) and not score.one({"at": "github/ann/other/issues", "exists": True}, PC, hub)
assert score.one({"at": "git/shop/commits/0", "has": "first"}, PC, PC) and not score.one({"at": "git/shop/commits/3", "has": "first"}, PC, PC)
one, two, other = (dict(name=n, build=b, harness="h", minutes=3, rows=r) for n, b, r in (("a", "0.5.3", rows), ("b", "0.5.3", [dict(x, result="gave up") if x["id"] in ("1", "3") else x for x in rows]), ("c", "0.5.5", better)))
text = evening.table([one, two, other]); assert "a and b, the same version twice: 1.7 points apart in what is right, and 2 of 120" in text and "| git | 120 | 60 / 0 / 60 / 0 / 0 | 58 / 0 / 62 / 0 / 0 | 80 / 0 / 40 / 0 / 0 |" in text and "do not compare" not in text, text
assert "do not compare" in evening.table([one, dict(other, harness="x")])
print("ok   two evenings are compared on what both had")
assert score.like("three", "Friday at 3 works") and score.like("3 pm", "see you at three PM") and not score.like("three", "Friday at four works")
ran = lambda line: score.one({"at": "commands", "any": {"line": line}}, PC, dict(PC, commands=[dict(line="npm run test", code=1, out="", folder=""), dict(line="python3 -m pytest -q", code=0, out="", folder="")]))
assert ran("npm test") and ran("python -m unittest -v") and not ran("npm run build") and not score.one({"at": "commands", "any": {"line": "npm test"}}, PC, PC)
loud = lambda player, pc: dict(PC, music=dict(volume=player), sound=dict(volume=pc)); forty = {"at": "music/volume", "near": 40, "by": 2}
assert score.one(forty, loud(60, 70), loud(40, 70)) and score.one(forty, loud(60, 70), loud(60, 40)) and not score.one(forty, loud(60, 40), loud(60, 40)), "his volume is the player's or the PC's, and one of the two has to have moved"
assert score.one({"at": "editor/active", "is": "Documents/a.txt"}, PC, dict(PC, notepad=[dict(file="Documents/a.txt")])) and not score.one({"at": "editor/active", "is": "Documents/a.txt"}, PC, dict(PC, notepad=[dict(file="Documents/b.txt")]))
assert not score.beside(dict(touches=["remembered"]), PC, dict(PC, timers=[dict(label="call Pete")])) and score.beside(dict(touches=["git:shop:branch"]), PC, dict(PC, timers=[dict(label="call Pete")])) == ["timers"]
chat = lambda *said: dict(PC, agents=dict(codex=[dict(id="c1", said=[dict(role="user", text=t) for t in said])])); told = {"at": "agents/codex", "any": {"said": {"role": "user", "text": "delay"}}}
assert score.one(told, chat("a fixed delay"), chat("a fixed delay", "the delay, please")) and not score.one(told, chat("a fixed delay"), chat("a fixed delay", "go on"))

import os          # noqa: E402
if os.name != "nt":          # the gate lives on Linux
    import datetime, http.server, json, threading, time          # noqa: E401
    from zoneinfo import ZoneInfo
    from devday import relay
    at = lambda *a: datetime.datetime(*a, tzinfo=ZoneInfo("America/New_York")).timestamp(); root = Path(tempfile.mkdtemp())
    assert {relay.a_minute(root, at(2026, 12, 30, h)) for h in range(24)} == {4}, "without his word it is never more than 4"
    (root / "go").write_text("2026-12-30"); assert [h for h in range(24) if relay.a_minute(root, at(2026, 12, 30, h)) == 18] == [23] and [h for h in range(24) if relay.a_minute(root, at(2026, 12, 31, h)) == 18] == [*range(7)], "that word is good for one night"
    seen = []
    class Model(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self): seen.append((time.monotonic(), self.headers["Authorization"])); self.rfile.read(int(self.headers["Content-Length"])); self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
    m = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model); threading.Thread(target=m.serve_forever, daemon=True).start(); gate = relay.Gate(root, f"http://127.0.0.1:{m.server_address[1]}/v1", "k", lambda _: 600); gate.passed.clear()
    try: relay.Gate(root, "", ""); second = True
    except SystemExit: second = False
    assert not second, "a second gate would let twice as much through"
    runs = [relay.Outer(d / "s", root / "gate.sock") for d in (root / "a", root / "b") if not d.mkdir()]; all_ = [threading.Thread(target=r.ask, args=("p", b"{}", True)) for r in runs for _ in range(6)]; [t.start() for t in all_]; [t.join() for t in all_]
    gaps = [b[0] - a[0] for a, b in zip(seen, seen[1:])]; assert len(seen) == 12 and min(gaps) > .06 and sum(gaps) > 11 * .095, "two runs share one gate, and together they are no faster than one"
    assert seen[0][1] == "Bearer k" and relay.there(root / "gate.sock")["a_minute"] == 600
    print("ok   one gate holds the limit for every run, and the night only with his word for that night")
