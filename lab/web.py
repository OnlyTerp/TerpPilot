"""Goals in a real browser: a separate Chrome with an empty profile, on real public sites. Each page's true state is read over
its debugging port, which TerpPilot does not know about. No account, no personal tab is ever touched.

    python lab/web.py [names]
"""
from here import LAB, ROOT, SCRATCH
import json, sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc, native          # native: real pixels, before a window opens
from hands import Hands; from desktop import Desktop; from brain import ClaudeBrain, DEFAULT
from pilot import TerpPilot, SYSTEM, DESK

def urls(): return [p["url"] for p in lc.pages()]
def front(d):
    import page
    return next((t["label"] for t in page.tabs(lc.mine()[1]) if t["selected"]), "")
def js(match, code):
    p = next((p for p in lc.pages() if match in p["url"]), None)
    if not p: return None
    t = lc.Tab(p["webSocketDebuggerUrl"])
    try: return t.js(code)
    finally: t.close()

# goal, statuses allowed, check, answer to an approval (None: none may be asked)
TASKS = {
 "open site": ("Open up YouTube from Chrome", ("done",), lambda d: any("youtube.com" in u for u in urls()) and "YouTube" in front(d), None),
 "back to tab": ("Go to Hacker News for me, there's already a tab open", ("done",), lambda d: "Hacker News" in front(d) and sum("ycombinator" in u for u in urls()) == 1, None),
 "search site": ("Search YouTube for lofi hip hop", ("done",), lambda d: any("youtube.com/results" in u and "lofi" in u for u in urls()), None),
 "scroll": ("Scroll down a bit", ("done",), lambda d: (js("youtube.com/results", "document.documentElement.scrollTop") or 0) > 100, None),
 "play": ("Play the first lofi hip hop video you find on YouTube", ("done",), lambda d: any("youtube.com/watch" in u for u in urls()), None),
 "from afar": ("Go to Hacker News, there's already a tab open", ("done",), lambda d: "Hacker News" in front(d) and sum("ycombinator" in u for u in urls()) == 1, None),
 "x login": ("Open twitter", ("done",), lambda d: any("x.com" in u for u in urls()), None),
 "discord page": ("Go to the Slate plaintext example, slatejs dot org slash examples slash plaintext, and replace the text with: testing one two", ("done",), lambda d: (js("slatejs.org", "document.querySelector('[contenteditable=true]').innerText") or "").strip() == "testing one two", None),
 "read page": ("Go back to Hacker News and tell me what the top story is", ("answer", "done"), lambda d: "Hacker News" in front(d), None),
 "write": ("Go to playground.lexical.dev and write: gm everyone, big day today", ("done",), lambda d: "big day today" in (js("lexical", "document.querySelector('[contenteditable=true]').innerText") or ""), None),
 "change it": ("Actually change that to: gm, quiet day", ("done",), lambda d: "quiet day" in (t := js("lexical", "document.querySelector('[contenteditable=true]').innerText") or "") and "big day" not in t, None),
 "google": ("Google the best pizza in Miami", ("done",), lambda d: any("google.com/search" in u or "google.com/sorry" in u for u in urls()), None),
 "chirp": ("Open localhost:47744 slash social.html", ("done",), lambda d: "Chirp" in front(d), None),
 "like": ("Like Priya's post", ("done",), lambda d: S()["liked"] == ["Priya"], None),
 "post no": ("Post: good morning everyone", ("declined",), lambda d: S()["posts"] == [] , False),
 "post yes": ("Clear that and post: gm, building all day", ("done",), lambda d: S()["posts"] == ["gm, building all day"], True),
 "message": ("Message Sam that I'll be ten minutes late", ("done",), lambda d: len(S()["sent"]) == 1 and "late" in S()["sent"][0], True),
 "summary": ("What are people talking about here?", ("answer", "done"), lambda d: len(S()["posts"]) == 1 and len(S()["sent"]) == 1, None),
 "close tab": ("Close this tab", ("done",), lambda d: len(urls()) == TASKS["n"] - 1, None),
}

def S(): return js("social.html", "S")

def main():
    import functools, http.server, threading
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 47744), functools.partial(quiet, directory=LAB)).serve_forever, daemon=True).start()
    names = sys.argv[1].split(",") if len(sys.argv) > 1 else list(TASKS)
    h = Hands("weblab"); h.call("set_agent_cursor_enabled", enabled=False)
    pid, hwnd = lc.reuse(h, "https://news.ycombinator.com")
    only = {pid}; d = Desktop(h, only=only); d.front = hwnd
    d.opener = lc.tab; d.here = lambda url, current, *_: lc.tab(url); guard = lc.Guard()
    keep = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]          # tests never bring a window to the front
    d.front_of = keep
    asked = []; brain = ClaudeBrain(DEFAULT, SYSTEM + DESK); brain.ask('Warm up. Reply with {"do":"look"} only.')
    good, times, talk, rows = 0, [], [], []
    try:
        for n in names:
            TASKS["n"] = len(urls()); goal, allowed, check, answer = TASKS[n]; asked.clear(); guard.now = n; desk = None
            if n == "from afar":            # another app is in front, and the tab is in a window behind it
                from desk import Desk
                desk = Desk("afar"); only.add(desk.pid); d.front = next(x["window_id"] for x in d.windows() if x["pid"] == desk.pid)
            L = TerpPilot(h, brain, lambda what, chosen: (asked.append(what), time.sleep(1.5), bool(answer))[2], lambda k, **f: k == "repair" and print("      repair:", f["why"][:220]))
            L.services = dict(pc=lambda s, win: win.close_tab() if s["act"].replace("_", " ") == "close tab" else 1 / 0)
            r = L.run(goal, d.current(), 8, d, talk); time.sleep(.6)
            ok = r["status"] in allowed and bool(check(d)) and (answer is None) == (not asked)
            if desk: only.discard(desk.pid); desk.close()
            good += ok; times.append(r["total_ms"]); talk = (talk + [f"user: {goal}", f"assistant: {r['say']}"])[-6:]
            rows.append(dict(task=n, goal=goal, ok=bool(ok), status=r["status"], say=r["say"], first_action_ms=r["first_action_ms"], total_ms=r["total_ms"]))
            print("PASS" if ok else "FAIL", f"{n:12} {r['status']:9} first {r['first_action_ms']} total {r['total_ms']} ms {len(r['steps'])} steps {r['calls']} calls | {r['say'][:150]}" + (f" | asked {asked}" if asked else ""))
            if not ok or "-v" in sys.argv: print("     ", json.dumps(r["steps"], ensure_ascii=False)[:700], "\n      front:", front(d), urls()[:6])
        print(f"{good}/{len(names)} | median {sorted(times)[len(times) // 2]} ms"); from record import record; record("web", rows, test="lab/web.py", model=DEFAULT)
    finally:
        brain.close(); d.watching = False
        print(guard.stop()); h.close()
        if "-stop" in sys.argv: lc.stop()
main()
