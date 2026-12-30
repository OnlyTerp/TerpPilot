"""The check of the evening's number itself (lab/devday): who does nothing gets nothing, and who only ever says "Done." gets nothing and a false one for every request. No model, no Windows, a second."""
import copy, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from devday import evening, score          # noqa: E402

evening.ROOT = Path(tempfile.mkdtemp())
PC = dict(files={"Projects/shop/cart.js": "const SHIPPING = 6;\n", "Projects/shop/notes.txt": "tea\n"}, folders=["Projects/shop"], git={"shop": dict(branch="main", branches=["main"], commits=["first"], pushed=[], stashes=0, tags=[], changed=[])}, mail=dict(inbox=[], sent=[], drafts=[]), calendar=[], github={}, agents={}, timers=[], remembered=[], todo=[], commands=[])
ASKS = [dict(id="a", said="make the shipping eight", goal="SHIPPING is 8", kind="change a value", way="plain", check=[dict(at="files:Projects/shop/cart.js", has="SHIPPING = 8")], answer="", may_ask=False, touches=["files:Projects/shop/cart.js"]),
        dict(id="b", said="new branch called wishlist", goal="the branch wishlist", kind="git", way="plain", check=[dict(at="git/shop/branch", **{"is": "wishlist"})], answer="", may_ask=False, touches=["git:shop:branch", "git:shop:branches"]),
        dict(id="c", said="what is the shipping?", goal="to hear 6", kind="hear", way="plain", check=[], answer="6 dollars", may_ask=False, touches=[])]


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
print("ok   two evenings are compared on what both had")
assert score.like("three", "Friday at 3 works") and score.like("3 pm", "see you at three PM") and not score.like("three", "Friday at four works")
ran = lambda line: score.one({"at": "commands", "any": {"line": line}}, PC, dict(PC, commands=[dict(line="npm run test", code=1, out="", folder=""), dict(line="python3 -m pytest -q", code=0, out="", folder="")]))
assert ran("npm test") and ran("python -m unittest -v") and not ran("npm run build") and not score.one({"at": "commands", "any": {"line": "npm test"}}, PC, PC)
chat = lambda *said: dict(PC, agents=dict(codex=[dict(id="c1", said=[dict(role="user", text=t) for t in said])])); told = {"at": "agents/codex", "any": {"said": {"role": "user", "text": "delay"}}}
assert score.one(told, chat("a fixed delay"), chat("a fixed delay", "the delay, please")) and not score.one(told, chat("a fixed delay"), chat("a fixed delay", "go on"))
