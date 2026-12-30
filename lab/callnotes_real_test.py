"""Notes of a call with real sound: the invented calls are played over two virtual cables (one is what the PC plays, the other the microphone), a practice call holds the microphone in Chrome, and the real session listens with the real speech model.
Only on a test PC without a person: it opens Chrome and plays sound. Needs VB-CABLE as the default speaker, Hi-Fi Cable as the default microphone, and the sound files of the calls (cN.pc.wav, cN.mic.wav, made with several computer voices).

    python lab/callnotes_real_test.py calls FOLDER c1 c2 ...     plays them, asks the questions around them and writes OUT/cN.json
    python lab/callnotes_real_test.py share                      Chrome's own question what to share, with a yes and with a no
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import json, os, subprocess, sys, tempfile, threading, time, wave
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import app, callnotes, host, meetings, parts
import callnotes_test as base
OUT = Path(os.environ.get("TERPPILOT_OUT") or tempfile.mkdtemp(prefix="callnotes-")); OUT.mkdir(parents=True, exist_ok=True); until = base.until
STILL = []
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PLAY = r'''
import sys, threading, time, wave, numpy as np, sounddevice as sd
def load(p):
    with wave.open(p) as w: return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
def dev(name):
    api = next(i for i, h in enumerate(sd.query_hostapis()) if "WASAPI" in h["name"]); return next(i for i, d in enumerate(sd.query_devices()) if d["hostapi"] == api and d["name"].startswith(name) and d["max_output_channels"])
def out(path, name, rate, only):
    x = load(path); x = np.interp(np.arange(int(len(x) * rate / 16000)) * 16000 / rate, np.arange(len(x)), x).astype(np.float32); at = [0]; done = threading.Event(); rng = np.random.default_rng(1)
    def cb(o, n, t, s):
        y = x[at[0]:at[0] + n]; o[:] = (rng.normal(0, .0006, n) if only else 0)[:, None] if only else 0; o[:len(y)] += y[:, None]; at[0] += n
        if at[0] >= len(x): done.set()
    return sd.OutputStream(samplerate=rate, channels=2, dtype="float32", device=dev(name), callback=cb, latency="high", extra_settings=sd.WasapiSettings(exclusive=only)), done
a, da = out(sys.argv[1], "Speakers (VB-Audio Virtual Cable" if any(d["name"].startswith("Speakers (VB-Audio Virtual Cable") for d in sd.query_devices()) else "CABLE Input", 48000, False); b, db = out(sys.argv[2], "Hi-Fi Cable Input", 44100, True)
a.start(); b.start(); print("on", flush=True); da.wait(); db.wait(); time.sleep(.5)
'''
BUTTONS = ["mute me, my dog is barking", "unmute, sorry, I was on mute", "raise my hand, I wanna say something about the date", "put my hand down", "turn my camera off, I'm eating", "camera back on please", "unmute me, not yet", "leave the call, we're done here"]          # what the page of the call has to have done after each is read from the page
AROUND = ["what did they just say", "sorry what was that, I missed it", "who's talking right now", "are you still taking notes", "who promised what", "what do I have to do", "what did {b} say he'd do", "what did we decide", "any open questions", "recap the call", "put my tasks on my to-do list", "draft the follow-up email", "remind me of that before the next call", "what did they say about the parking garage", "stop taking notes", "recap the call", "what did we decide last time"]


def chrome(query):
    """The practice call, in the real Chrome with a new profile. Its address counts as Meet here."""
    meetings.SITES[:] = [(n, r"http://127\.0\.0\.1:\d+/call\.html\?as=meet\b", t) if n == "Meet" else (n, r, t) for n, r, t in meetings.SITES]
    import functools, http.server
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)), directory=str(Path(__file__).with_name("pages")))); threading.Thread(target=s.serve_forever, daemon=True).start()
    p = subprocess.Popen([CHROME, f"--user-data-dir={tempfile.mkdtemp(dir=OUT)}", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--use-fake-ui-for-media-stream" if "show" not in query else "--auto-accept-camera-and-microphone-capture", "--disable-features=CalculateNativeWinOcclusion", "--window-position=20,20", "--window-size=1100,700", "--remote-debugging-port=9444", "--remote-allow-origins=*", f"http://127.0.0.1:{s.server_port}/call.html?as=meet&{query}"])
    import lab_chrome as lc, urllib.request
    pages = lambda: next((x for x in json.loads(urllib.request.urlopen("http://127.0.0.1:9444/json", timeout=3).read()) if "call.html" in x["url"]), None)
    def there():
        try: return pages()
        except OSError: return None
    return p, lc.Tab(until(there, 30)["webSocketDebuggerUrl"])


def session(yes):
    import meetings_test as mt
    app.brains.make = host.make = lambda *a, **k: mt.Script(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"] = "none"; parts.NOW["ears"].update(use="auto", device="cpu"); parts.NOW["addons"]["use"] = ["callnotes", "listen", "hearsay", "meetings", "lists", "privacy", "system"]
    data = Path(tempfile.mkdtemp(dir=OUT)) / "data"; data.mkdir(); (data / "settings.json").write_text("{}", "utf-8"); seen, asked = [], []; s = app.Session(lambda **k: seen.append(k), set(), data / "calls"); s.voice.say, s.voice.know, s.state = lambda *a, **k: None, lambda t: None, "live"; s.notes.add("My name is Sam"); s.seen, s.questions, s.data_ = seen, asked, data
    s.approve = s.host.approve = s.terppilot.approve = lambda what, *a, **k: (asked.append(what), yes[0])[1]; s.ears.up.wait(120)
    s.desktop.only, s.desktop.mine = None, lambda pid: pid == os.getpid()             # the browser and the player were started from here, and are not this program all the same
    still = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(36000)"]); s.host.listen.skip = still.pid; STILL.append(still); return s


def calls():
    folder, opened = Path(sys.argv[2]), []; callnotes.os = Fake(startfile=opened.append, environ=os.environ)
    for key in sys.argv[3:]:
        call = json.loads((folder / f"{key}.json").read_text("utf-8")); people = [x for x in call["people"] if x != "Sam"]; page, tab = chrome("live&people=" + ",".join(people)); s = session([True]); c, rows = s.host.callnotes, []
        def go(text):
            t = time.perf_counter(); r = s.errand(text); rows.append(dict(said=text, answer=r["say"], ms=round(1000 * (time.perf_counter() - t)), status=r["status"])); return r
        busy = until(lambda: s.host.meetings.busy(), 20); print(key, "a call is seen:", busy, flush=True); go("take notes on this call"); player = subprocess.Popen([sys.executable, "-c", PLAY, str(folder / f"{key}.pc.wav"), str(folder / f"{key}.mic.wav")], stdout=subprocess.PIPE); player.stdout.readline(); long = wave.open(str(folder / f"{key}.pc.wav")); long = long.getnframes() / long.getframerate(); began = time.time(); cpu = time.process_time()
        time.sleep(long * .5); go("what did they just say"); time.sleep(max(0, long * .7 - (time.time() - began))); go("who promised what"); player.wait(long + 30); cpu = time.process_time() - cpu
        time.sleep(1); shown = c.take.shown if c.take else None
        for x in AROUND: go(x.replace("{b}", people[0]))
        for x in BUTTONS: had = len(json.loads(tab.js("JSON.stringify(did)"))); go(x); time.sleep(.3); rows[-1]["page"] = json.loads(tab.js("JSON.stringify(did)"))[had:]
        kept = sorted((s.data_ / "addons-data/callnotes").glob("20*.json")); take = callnotes.Take.of(json.loads(kept[-1].read_text("utf-8"))); lines, names, got = take.look(); how = base.score(call, got["tasks"], got["decided"], names)
        (OUT / f"{key}.json").write_text(json.dumps(dict(score=how, shown=shown, names=names, rows=rows, lines=lines, tasks=got["tasks"], decided=got["decided"], todo=s.host.lists.items("to-do"), mail=opened[-1:], cpu=round(cpu / long, 2)), ensure_ascii=False, indent=1), "utf-8")
        print(key, json.dumps(how, ensure_ascii=False), "names", names, "cores", round(cpu / long, 2), "slowest answer", max((x["ms"], x["said"]) for x in rows), flush=True); s.close(); page.kill(); subprocess.run(["taskkill", "/F", "/IM", "chrome.exe"], capture_output=True); time.sleep(2)


def share():
    note = subprocess.Popen(["notepad.exe"]); yes = [False]; page, tab = chrome("show&live"); s = session(yes); time.sleep(4); did = lambda: tab.js("JSON.stringify(did)"); m = s.host.meetings
    import native, page as page_; print("windows", [t for _, _, t in native.titles()][:8]); busy = until(m.busy, 15); print("call", busy, [(t, x, m.host.desktop.allowed(p), page_.address(h) if "chrome" in x else "") for h, p, t, x in m.windows()], [(x.app, x.joined, list(x.parts)) for x in m.calls()])
    def go(text): s.questions.clear(); t = time.perf_counter(); r = s.errand(text); print(f"{text!r}: {r['status']} {r['say']!r} {1000 * (time.perf_counter() - t):.0f} ms, asked {s.questions}, page {did()}", flush=True); return r
    go("share the notepad window"); base.check("a no: the page was never asked", "present" not in did()); yes[0] = True
    go("share the notepad window"); base.check("a yes: Chrome shows a window", until(lambda: "shows window" in did(), 5), did()); go("share the notepad window"); go("stop sharing"); base.check("stopped", "stopped" in did(), did())
    go("share my screen"); base.check("the whole screen", until(lambda: "shows monitor" in did(), 5), did()); go("stop sharing"); go("share the moon chart window"); page.kill(); note.kill(); s.close()


if __name__ == "__main__": dict(calls=calls, share=share)[sys.argv[1]](); [p.kill() for p in STILL]; sys.stdout.flush(); os._exit(bool(base.bad))
