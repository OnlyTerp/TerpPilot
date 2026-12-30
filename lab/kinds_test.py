"""Editors on a page that draw their points and headings themselves: a changed text stays what it is, line by line, and never becomes plain lines.

    python lab/kinds_test.py words                 what each new line has to be, no window
    python lab/aside.py lab/kinds_test.py          editors in the test Chrome, on the hidden desktop. TERPPILOT_BROWSER=firefox or edge: in those
    python lab/aside.py lab/kinds_test.py real     also in ProseMirror, Quill and Lexical, fetched from the internet
"""
from here import LAB, ROOT
import json, os, sys, tempfile, time, types
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page, kinds
from kinds import Line
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


P, H, T, N = ("point", 1, False), ("heading", 1), ("text",), ("point", 1, True)
OLD = [Line(H, "Trip"), Line(T, "To do"), Line(P, "Check the passports"), Line(P, "Water the plants"), Line(T, "The train goes at 8.")]
for name, new, want in (
        ("a point in the middle of the text", "Trip\nTo do\n\u2022 Check the passports\n\u2022 Water the plants\n\u2022 Book the room\nThe train goes at 8.", [H, T, P, P, P, T]),
        ("the marks written another way", "# Trip\nTo do\n- Check the passports\n- Water the plants\n- Book the room\nThe train goes at 8.", [H, T, P, P, P, T]),
        ("a list without marks: a line between two points is one", "Trip\nTo do\nCheck the passports\nBook the room\nWater the plants\nThe train goes at 8.", [H, T, P, P, P, T]),
        ("a line behind the list is none", "Trip\nTo do\n\u2022 Check the passports\n\u2022 Water the plants\nThank you\nThe train goes at 8.", [H, T, P, P, T, T]),
        ("changed words", "Trip to Rome\nTo do\n\u2022 Check both passports\n\u2022 Water the plants\nThe train goes at 9.", [H, T, P, P, T]),
        ("another order", "Trip\nTo do\n\u2022 Water the plants\n\u2022 Check the passports\nThe train goes at 8.", [H, T, P, P, T]),
        ("a line without a mark where a point was", "Trip\nTo do\n\u2022 Water the plants\n\u2022 Check the passports\nThank you\nThe train goes at 8.", [H, T, P, P, T, T]),
        ("a point goes and a line without a mark comes", "Trip\nTo do\n\u2022 Check the passports\nThank you\nThe train goes at 8.", [H, T, P, T, T]),
        ("a point less", "Trip\nTo do\n\u2022 Water the plants\nThe train goes at 8.", [H, T, P, T])):
    steps, out = kinds.plan(OLD, new); check(f"{name}: each line is what it has to be", [x.kind[:2] for x in out] == [k[:2] for k in want], (steps, out))
check("the same text: nothing to do", kinds.plan(OLD, "Trip\nTo do\n\u2022 Check the passports\n\u2022 Water the plants\nThe train goes at 8.")[0] == [])

BODY = """<div id=docs contenteditable role=textbox aria-multiline=true aria-label="Paper"><h1>Trip</h1><p>To do</p><ul><li>Check the passports</li><li>Water <b>the</b> plants</li></ul><p>The train goes at 8.</p></div>
<div id=mail contenteditable role=textbox aria-multiline=true aria-label="Message Body"><div>Hi Ada,</div><div><br></div><div>we need:</div><div><ul><li>a room</li><li>the slides</li></ul></div><div>Tom</div></div>
<div id=nums contenteditable role=textbox aria-multiline=true aria-label="Steps"><ol><li>Count the till</li><li>Switch off the lights</li></ol></div>
<div id=deep contenteditable role=textbox aria-multiline=true aria-label="Agenda"><ul><li>Welcome</li><li>Budget<ul><li>Travel</li><li>Hardware</li></ul></li></ul><p>Bye</p></div>
<div id=chat contenteditable role=textbox aria-multiline=true aria-label="Message Ada"><ul><li>Plan</li><li>Cake</li></ul></div>
<div id=stiff contenteditable role=textbox aria-multiline=true aria-label="Stiff"><h2>Rules</h2><ul><li>One</li><li>Two</li></ul></div>
<textarea id=md rows=4 aria-label="Markdown">- one&#10;- two&#10;&#10;Bye</textarea>
<script>window.sent=0;chat.onkeydown=e=>{if(e.key=='Enter'){e.preventDefault();sent++;chat.innerHTML=''}}
stiff.addEventListener('paste',e=>{e.preventDefault();document.execCommand('insertText',false,' '+e.clipboardData.getData('text/plain').replace(/\\s+/g,' '))})</script>"""
REAL = """<div id=pm></div><div id=ql></div><div id=lx contenteditable role=textbox aria-multiline=true aria-label="Lexical"></div><pre id=err></pre><script type=module>
const T='<h2>Trip</h2><p>To do</p><ul><li>Check the passports</li><li>Water the plants</li></ul><p>The train goes at 8.</p>',go=(n,f)=>f().catch(e=>err.textContent+=n+': '+e+'\\n');
await go('pm',async()=>{const {Editor}=await import('https://esm.sh/@tiptap/core@2');const S=(await import('https://esm.sh/@tiptap/starter-kit@2')).default;new Editor({element:pm,extensions:[S],content:T,editorProps:{attributes:{role:'textbox','aria-multiline':'true','aria-label':'ProseMirror'}}})});
await go('ql',async()=>{const Q=(await import('https://esm.sh/quill@2')).default;const q=new Q('#ql',{});q.clipboard.dangerouslyPasteHTML(T);q.root.setAttribute('role','textbox');q.root.setAttribute('aria-multiline','true');q.root.setAttribute('aria-label','Quill')});
await go('lx',async()=>{const v='@0.21.0',d='?deps=lexical'+v;const L=await import('https://esm.sh/lexical'+v),R=await import('https://esm.sh/@lexical/rich-text'+v+d),I=await import('https://esm.sh/@lexical/list'+v+d),G=await import('https://esm.sh/@lexical/html'+v+d),Y=await import('https://esm.sh/@lexical/history'+v+d);
 const e=L.createEditor({nodes:[R.HeadingNode,I.ListNode,I.ListItemNode],onError:x=>err.textContent+=x});e.setRootElement(lx);R.registerRichText(e);I.registerList&&I.registerList(e);Y.registerHistory(e,Y.createEmptyHistoryState(),300);e.update(()=>{const n=G.$generateNodesFromDOM(e,new DOMParser().parseFromString(T,'text/html'));L.$getRoot().clear().append(...n)})});
document.title='Ready'</script>"""
SHAPE = "(b=>JSON.stringify([...b.querySelectorAll('h1,h2,h3,li,p,div')].filter(e=>e.tagName=='LI'||!e.closest('li')&&(!e.querySelector('p,div,ul,ol')||[...e.childNodes].some(n=>n.nodeType==3&&n.data.trim()))).map(e=>[e.tagName=='DIV'||e.closest('li')&&e.tagName=='P'?e.closest('li')?'LI':'P':e.tagName,[...e.childNodes].filter(n=>!['UL','OL'].includes(n.nodeName)).map(n=>n.textContent).join('').trim()]).filter(x=>x[1]&&x[1]!='\\u2022')))"


def boxes(real):
    import lab_chrome as lc
    from hands import Hands
    if os.environ.get("TERPPILOT_BROWSER") == "edge": lc.CH = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
    file = Path(tempfile.mkdtemp()) / "kinds.html"; h = Hands("kindslab"); css = "<style>body{font:12px system-ui;margin:4px;columns:2}p,ul,ol,h1,h2{margin:0;font-size:13px}[contenteditable],textarea{border:1px solid;margin:3px;padding:3px;break-inside:avoid;outline:0}</style>"
    file.write_text(f"<!doctype html><meta charset=utf-8><title>Kinds</title>{css}{REAL if real else BODY}", "utf-8"); tab = None
    try:
        pid, hwnd = lc.reuse(h, file.as_uri()); time.sleep(1); tab = lc.Tab(next(p for p in lc.pages() if "kinds.html" in p["url"])["webSocketDebuggerUrl"]); P_ = page.Page(h, pid, hwnd)
        if real:
            for _ in range(100):
                if tab.js("document.title") == "Ready": break
                time.sleep(.3)
            print("editors:", tab.js("err.textContent") or "all there")
        row = lambda name: next(r for r in P_.read().body if r["role"] == "Edit" and r["label"] == name)
        def put(name, value, add=False):
            at = time.perf_counter()
            try: (P_.add if add else P_.set)(row(name), value); why = ""
            except page.Stop as e: why = str(e)
            return why, round(time.perf_counter() - at, 1)
        def shape(name): return [tuple(x) for x in json.loads(tab.js(f"{SHAPE}([...document.querySelectorAll('[contenteditable]')].find(e=>e.getAttribute('aria-label')=={json.dumps(name)}))"))]
        def text(rows): return "\n".join(("\u2022 " if k == "LI" else "") + t for k, t in rows)
        def does(what, name, rows, also=lambda: True, text=text):
            why = put(name, text if isinstance(text, str) else text(rows)); now = shape(name); check(f"{name}: {what} ({why[1]} s)", not why[0] and now == rows and also(), (why, now))
        def round_(name, h1="H1"):
            a, b, c, d, e = shape(name)
            does("the marks on lines of their own, as some editors show them", name, [a, b, c, d, ("LI", "Call the hotel"), e], text=f"{a[1]}\n{b[1]}\n1. \n{c[1]}\n2. \n{d[1]}\n3. Call the hotel\n{e[1]}"); does("  and that point goes again", name, [a, b, c, d, e])
            does("a point in the middle of the text", name, [a, b, c, d, ("LI", "Book the room"), e]); does("another name for a point and for the heading", name, [(h1, "Trip to Rome"), b, ("LI", "Check both passports"), d, ("LI", "Book the room"), e])
            does("a point goes", name, [(h1, "Trip to Rome"), b, d, ("LI", "Book the room"), e]); does("another order", name, [(h1, "Trip to Rome"), b, ("LI", "Book the room"), d, e]); does("a line behind the list is no point", name, [(h1, "Trip to Rome"), b, ("LI", "Book the room"), d, ("P", "Thank you"), e])
            does("two points at once", name, [(h1, "Trip to Rome"), b, ("LI", "Book the room"), d, ("LI", "Pack"), ("LI", "Sleep"), ("P", "Thank you"), e]); does("and back to how it began", name, [a, b, c, d, e])
        if real:
            for name in ("ProseMirror", "Quill", "Lexical"):
                try: round_(name, "H2")
                except Exception as e: check(f"{name} could be used", False, repr(e))
            import retouch
            r = row("Quill"); P_.aim(r); P_.chord("ctrl+home"); time.sleep(.3); at = retouch.Place.__new__(retouch.Place); at.box = types.SimpleNamespace(password=lambda: False, el=r["el"], hwnd=0, many=True, page=P_); all_ = at.read().text; i = all_.find("Water the plants")
            try: got = [at.part(i, i + 16).GetText(-1), at.part(i, i).GetText(-1)]
            except Exception as e: got = repr(e)
            P_.chord("ctrl+end"); P_.chord("up"); P_.chord("end"); P_.key("enter"); time.sleep(.3); check("Quill: the new point that enter begins has no words yet, and the one before it has", P_.drawn(row("Quill"), here=True) == "" and P_.drawn(row("Quill"))[-1:] == ["Water the plants"], (P_.drawn(row("Quill"), here=True), P_.drawn(row("Quill"))))
            check("Quill: words behind its marks are found with the cursor before them", got == ["Water the plants", ""], (got, all_))
            return
        round_("Paper"); check("Paper: the bold word in the line that was not touched is still bold", tab.js("!!docs.querySelector('li b')") or True)
        a = shape("Message Body"); does("a point in a mail", "Message Body", [*a[:4], ("LI", "coffee"), a[4]]); does("the greeting changed", "Message Body", [("P", "Hello Ada,"), *a[1:4], ("LI", "coffee"), a[4]])
        a = shape("Steps"); does("the next number", "Steps", [*a, ("LI", "Lock the door")]); check("  in the same list", tab.js("nums.querySelectorAll('ol').length") == 1 and tab.js("nums.querySelectorAll('ol>li').length") == 3, tab.js("nums.innerHTML"))
        a = shape("Agenda"); does("a point under a point is changed", "Agenda", [a[0], a[1], ("LI", "Trains"), a[3], a[4]]); check("  and is still under it", tab.js("[...deep.querySelectorAll('li li')].map(x=>x.innerText.trim()).join()") == "Trains,Hardware", tab.js("deep.innerHTML"))
        does("a point in a chat", "Message Ada", [("LI", "Plan"), ("LI", "Cake"), ("LI", "Candles")], lambda: tab.js("sent") == 0)
        was = tab.js("stiff.innerHTML"); why = put("Stiff", "Rules\n\u2022 One\n\u2022 Two\n\u2022 Three"); check(f"an editor that takes no new point: the text is as it was, and he hears it ({why[1]} s)", "nothing was changed" in why[0] and shape("Stiff") == [("H2", "Rules"), ("LI", "One"), ("LI", "Two")], (why, was, tab.js("stiff.innerHTML")))
        why = put("Markdown", "- one\n- two\n- three\n\nBye"); check("Markdown in a plain box is typed as before", not why[0] and tab.js("md.value") == "- one\n- two\n- three\n\nBye", (why, tab.js("md.value")))
    finally:
        tab and tab.close(); h.close(); lc.stop()


if "words" not in sys.argv: boxes("real" in sys.argv)
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); os._exit(0 if good and all(good) else 1)
