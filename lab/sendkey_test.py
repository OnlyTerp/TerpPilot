"""Write something and press Enter, in the boxes that people really use: Slack, Discord, WhatsApp, editors that change the text or make the box anew, a search, a form, Ctrl+Enter.

    TERPPILOT_LAB=sendkey python lab/aside.py lab/sendkey_test.py [slack,anew] [-v]

The real planner loop, page reading and keys in a real Chrome; only the model is scripted. Text and Enter come in one reply, as a quick model writes them, or in two,
or as two requests: "write it", and then "send it". What counts is what the page got.
The same without a Chrome is in stepfresh_test.py (test_enter_right_behind_the_text).
"""
import http.server, os, re, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
from hands import Hands; from desktop import Desktop; from pilot import TerpPilot
PORT, TALK = lc.PORT + 1100, "-v" in sys.argv
MSG = "The boat leaves at nine"
BOXES = dict(slack="Message to general", discord="Message #general", whatsapp="Type a message", search="Search", form="Your name")
# (page, its text, the key, what has to have arrived, is he asked first)
CASES = [(k, MSG, "enter", MSG, True) for k in ("slack", "discord", "whatsapp", "anew", "rename", "plain")] + [
    ("smart", 'Say "hi" to them :)', "enter", "Say \u201chi\u201d to them \U0001f642", True), ("ctrl", MSG, "ctrl+enter", MSG, True), ("search", "red lamp", "enter", "results for red lamp", False), ("form", "Ada", "enter", "Ada", None)]
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class Sure:
    """Stand-in brain that writes scripted steps with the current control ids. When a step is refused it does what a model would: the rest of it once more."""
    long, name, short, slow, dropped = 10 ** 9, "sure", True, False, False
    def __init__(self): self.answers, self.asked, self.ids = [], [], {}
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text)
        out = self.answers.pop(0) if self.answers else 'fail "I give up."'
        for k, n in re.findall(r'\[(\d+)\] \w+ "([^"]+)"', text): self.ids[n] = k
        TALK and print("      told", text[-900:].replace("\n", " / "), "\n      says", out, flush=True)
        on_text(re.sub(r"<([^>]+)>", lambda m: self.ids.get(m[1], "0"), out))
        return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write((HERE / "sendkey.html").read_bytes())
    def log_message(self, *a): pass


def main():
    wanted = next((a.split(",") for a in sys.argv[1:] if a != "-v"), None)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Serve); server.handle_error = lambda *a: None; threading.Thread(target=server.serve_forever, daemon=True).start()
    h, brain, asked, why = Hands("sendkeylab"), Sure(), [], []
    h.call("set_agent_cursor_enabled", enabled=False)
    L = TerpPilot(h, brain, lambda what, chosen: asked.append(what) or True, lambda kind, **f: kind == "repair" and why.append(str(f)[:200])); d = None
    try:
        pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{PORT}/chat?plain"); d = Desktop(h, only={pid}); d.front = hwnd; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
        def tried(kind, goals, answers):
            lc.reuse(h, f"http://127.0.0.1:{PORT}/chat?{kind}"); t = lc.Tab(next(p for p in lc.pages() if "/chat" in p["url"])["webSocketDebuggerUrl"])
            try:
                asked.clear(); why.clear(); brain.asked, brain.ids, r = [], {}, None
                for goal, said in zip(goals, answers): brain.answers = list(said); r = L.run(goal, d.current(), 6, d, [])
                time.sleep(.2); return r, t.js("S"), len(brain.asked)
            finally: t.close()
        for kind, text, key, want, ask in CASES:
            if wanted and kind not in wanted: continue
            box = BOXES.get(kind, "Message"); fill, press, end = f"set <{box}> {text!r}".replace("'", '"') if '"' not in text else f"set <{box}> \"{text.replace(chr(34), chr(92) + chr(34))}\"", f"key {key}", 'answer "Sent."'
            goal = f"Write {text} and send it" if ask else f"Look up {text}" if ask is False else f"My name is {text}, press enter"
            for how, goals, answers in (("in one reply", [goal], [[f"{fill}\n{press}\n{end}"] + [f"{press}\n{end}"] * (kind == "smart")]), ("in two", [goal], [[f"{fill}\nlook", f"{press}\n{end}"]]), ("as two requests", [f"Write {text} into the box, do not send it yet", "send it" if ask else "press enter"], [[f"{fill}\n{end}"], [f"{press}\n{end}"]])):
                r, s, calls = tried(kind, goals, answers)
                ok = s["sent"] == [want] and s["enter"].get("box") == 1 and not s["enter"].get("other") and (ask is None or bool(asked) == ask) and (kind == "smart" or calls == sum(map(len, answers)))         # smart: the box shows other letters than it was given, so the model is asked once more
                check(f"{kind}, text and {key} {how}: it arrives, once", ok, (s, r["status"], r["say"][:90], asked, why, calls))
        if not wanted or "steal" in wanted:
            r, s, calls = tried("steal", [f"Write {MSG} and send it"], [[f'set <Message> "{MSG}"\nkey enter\nanswer "Sent."']])
            check("the page puts the cursor into another box: Enter goes nowhere", not s["sent"] and not s["enter"], (s, r["status"], r["say"][:90], asked, why))
        if not wanted or "address" in wanted:       # nobody has to: "go" opens an address. But a model may do it as a person would
            lc.reuse(h, f"http://127.0.0.1:{PORT}/chat?plain"); asked.clear(); why.clear(); brain.asked, brain.ids = [], {}; to = f"127.0.0.1:{PORT}/chat?search"
            brain.answers = [f'key ctrl+l\ntype "{to}"\nkey enter\nanswer "It is open."']; r = L.run(f"Open {to}", d.current(), 6, d, [])
            for _ in range(30):
                if there := [p["url"] for p in lc.pages() if p["url"].endswith("?search")]: break
                time.sleep(.1)
            check("an address typed into the browser's bar, and Enter", there, ([p["url"] for p in lc.pages()], r["status"], r["say"][:120], asked, why, len(brain.asked)))
        print(f"{good}/{good + bad}")
    finally:
        L.brain.close(); d and setattr(d, "watching", False); h.close(); lc.stop()
    sys.stdout.flush(); os._exit(bool(bad))


main()
