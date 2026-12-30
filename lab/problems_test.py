"""Every problem of problems.py on the real bar: its sentence, its one button, and what that button does in the program. Chrome without a window, no model, no microphone; nothing of Windows is opened.
    python lab/problems_test.py [folder for pictures]"""
from here import ROOT
import re, sys, threading, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from playwright.sync_api import sync_playwright
import accounts, app, native, problems, voice, whynot
PAGE, SHOTS, failed = Path(ROOT) / "ui/capsule.html", sys.argv[1] if len(sys.argv) > 1 else "", []
FAKE = """window.OUT=[];window.shell={typing:async()=>true,muted(){},on(){},front(){},settings(){},mic:async()=>'granted'};
window.WebSocket=class{constructor(){window.S=this;this.readyState=1;setTimeout(()=>this.onopen&&this.onopen({}),20)}send(x){typeof x==='string'&&OUT.push(JSON.parse(x))}close(){}};
navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('no',window.WRONG||'NotAllowedError')};"""


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"   {more}"), flush=True); ok or failed.append(name)


def words():
    names = [p.name for p in problems.TABLE]
    check("each name once, and each button is one the bar knows", len(set(names)) == len(names) and all(p.to in problems.LABELS or re.fullmatch(r"settings/[a-z]+|routines|agents", p.to) for p in problems.TABLE))
    check("each example finds its own row, and no row before it takes it", all(next(q for q in problems.TABLE if q.says.match(p.example)) is p for p in problems.TABLE), [p.name for p in problems.TABLE if next((q for q in problems.TABLE if q.says.match(p.example)), None) is not p])
    said = [whynot.of_plan(k, who) for who in ("Claude", "ChatGPT") for k in ("limit", "credit", "region", "model", "denied", "out")] + [*voice.KNOWN[:-1], accounts.BILLED]
    check("the sentences that the program really writes are in it", all(map(problems.button, said)), [x for x in said if not problems.button(x)])
    page = PAGE.read_text("utf-8"); barred = re.search(r"const BARRED='([^']+)'", page)[1]; check("and the bar's own one about the microphone, with the same button", problems.button(barred) == {"page": "windows"} and "withAid(BARRED,'windows')" in page, barred)
    same = [dict(t="result", status="answer", text="Your Claude plan is used up for now."), dict(t="result", status="done", text="ChatGPT is signed out"), dict(t="saying", text="Your key is missing"), dict(t="note", text="The mail says: Claude is signed out"), dict(t="note", text="All good"), dict(t="note", text="Your key is missing")]
    check("an answer, a page's words behind others and an ordinary note get no button", all(problems.equip(dict(m)) == m for m in same), [problems.equip(dict(m)) for m in same])
    own = dict(t="note", text="Claude is signed out", page="settings/phrase"); check("who has a button of its own keeps it", problems.equip(dict(own)) == own)


def server():
    """What the program does with a click, with everything it would open written down instead."""
    s = app.Server.__new__(app.Server); s.did = []; s.session, s.stuck = None, None
    s.push = lambda **m: s.did.append(("panel", m.get("page")) if m.get("do") == "open-panel" else ("push", m["t"]))
    s.sign_in = lambda who: s.did.append(("sign in", who)); s.closed = threading.Event()
    return s


def shown(chrome):
    s, stages = server(), {}
    for p in problems.TABLE:
        start = p.name in ("no key", "start broke"); kinds = ("broken",) if start else ("failed",) if p.to in ("type",) or p.name.startswith("voice") else ("note", "result")
        for kind in kinds:
            b = chrome.new_page(viewport=dict(width=760, height=420)); wrong = []; b.on("pageerror", lambda e: wrong.append(str(e))); b.add_init_script(FAKE); b.goto(PAGE.as_uri() + "?k=x"); b.wait_for_timeout(120)
            say = lambda **m: b.evaluate("m=>S.onmessage({data:JSON.stringify(m)})", m)
            if start:
                m = dict(t="broken", head="Your key is missing", why="Click New there, name it KEY", waiting=True, **problems.button(p.example)) if p.name == "no key" else dict(t="broken", **app.unstarted(RuntimeError("The brain took too long to start")))
            else:
                say(t="ready", learned=3, voice="local"); say(t="key", name="Ctrl + Alt + J", write="Ctrl + Alt + K")
                m = problems.equip(dict(t=kind, why=p.example) if kind == "failed" else dict(t=kind, text=p.example, **(dict(status="error", ms=10) if kind == "result" else {})))
            say(**m); b.wait_for_timeout(200)
            main = lambda: b.evaluate("$('main').offsetParent?$('main').textContent:''"); want = problems.LABELS.get(p.to) or ("Settings" if p.to.startswith("settings/") else "Show")
            text = b.evaluate("$('line').innerText+' '+$('sub').textContent"); head = " ".join(re.findall(r"\w+", p.example)[:3])
            ok = head in " ".join(re.findall(r"\w+", text)) or start
            check(f"{p.name}, {kind}: it is said, with {want!r}", ok and main() == want and not wrong, (text, main(), wrong))
            if SHOTS and kind == kinds[0]: b.evaluate("document.body.style.background='#8b98a8'"); b.screenshot(path=str(Path(SHOTS) / f"{p.name.replace(' ', '-')}.png"))
            b.evaluate("OUT.length=0;$('main').click();1"); b.wait_for_timeout(120); out = [x for x in b.evaluate("OUT") if x["t"] in ("panel", "signin", "microphone", "retry", "offer", "type")]
            if p.to == "type":
                check("  the button opens the box to type in", not out and b.evaluate("typing"), out)
            else:
                s.did.clear(); opened = []; s.stuck = lambda: s.did.append(("start", "again"))
                with patch.object(native, "launch", opened.append), patch.object(app.renew, "up", lambda: None):
                    [s.asks(x) for x in out]; time.sleep(.05)
                stages[p.name] = got = [x for x in [*s.did, *(("windows", x) for x in opened)] if x[0] != "push"]
                want = [("windows", "ms-settings:privacy-microphone")] if p.to == "windows" else [("start", "again")] if p.to == "again" else [("sign in", p.to)] if p.to in problems.FIXES else [("panel", p.to)]
                check("  the button does that, once, and nothing else", len(out) == 1 and got == want, (out, got))
            b.close()


def pages(chrome):
    """The page a button leads to is there."""
    p = chrome.new_page(viewport=dict(width=1040, height=720)); wrong = []; p.on("pageerror", lambda e: wrong.append(str(e))); p.goto(PAGE.with_name("panel.html").as_uri() + "?preview=1"); panel = PAGE.with_name("panel.html").read_text("utf-8")
    for to in sorted({p.to for p in problems.TABLE if p.to not in problems.LABELS}):
        p.evaluate("x=>{location.hash=x}", to); p.wait_for_timeout(150); name, _, part = to.partition("/")
        check(f"{to}: that page opens", p.evaluate("page") == name and (not part or p.evaluate("x=>open.has('set '+x)", part)) and (not part or f"'{part}'" in panel) and not wrong, (p.evaluate("page"), wrong))
    p.close()


if __name__ == "__main__":
    words()
    with sync_playwright() as pw:
        try: chrome = pw.chromium.launch(channel="chrome")
        except Exception: chrome = pw.chromium.launch()
        shown(chrome); pages(chrome); chrome.close()
    print(f"{len(failed)} failed"); sys.exit(bool(failed))
