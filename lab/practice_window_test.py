"""The first two minutes for real: the whole program with its windows, somebody who talks (computer-made clips) or types, and an ordinary window behind it that must stay as it is.

    TERPPILOT_LAB=practice python lab/aside.py lab/practice_window_test.py [folder for pictures] [scale=1.5] [size=420x460] [voice type silent looks film]

Real are the app, its bar, its windows and this PC's own ears. The model is a stand-in that writes down whether anybody asked it anything. No microphone, no sound, nobody's account.
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
from here import LAB, ROOT, SCRATCH
import ctypes, http.server, json, os, re, shutil, subprocess, sys, threading, time
from ctypes import wintypes as w
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import aside
from lab_chrome import port
OPTS = dict(x.split("=") for x in sys.argv[1:] if "=" in x); PARTS = [x for x in sys.argv[1:] if x in ("voice", "type", "silent", "looks", "film")] or ["voice", "type", "silent", "looks"]
SHOTS = Path(next((x for x in sys.argv[1:] if "=" not in x and x not in PARTS), SCRATCH + "/practice")); SHOTS.mkdir(parents=True, exist_ok=True)
OUT = Path(SCRATCH + "/practice-app"); shutil.rmtree(OUT, ignore_errors=True); (OUT / "clips").mkdir(parents=True); MODEL, PAGE = port(), port(); SCALE = float(OPTS.get("scale", 1))
(OUT / "setup.toml").write_text(f'[brain]\nuse = "local"\naddress = "http://127.0.0.1:{MODEL}/v1"\nmodel = "nobody"\n[voice]\nuse = "local"\n[ears]\ndevice = "cpu"\n[addons]\nleave_out = ["agents", "workers"]\n', "utf-8"); os.environ["TERPPILOT_SETUP"] = str(OUT / "setup.toml")
import app, dictate_say, rehearsal
u, bad, count, asked = ctypes.windll.user32, [], 0, []
SAID = dict(write="Write hello there.", fix="No, make that hello Sam.", send="Send it.", yes="Yes.", scroll="Keep scrolling up.", stop="Stop.", other="Open YouTube.", timer="Set a timer for ten minutes.", own="Write good morning.")


def check(name, ok, seen=""):
    global count
    count += 1; print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True); ok or bad.append(name)


def until(test, wait=12):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.03)
    return r


class Nobody(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.send_error(404)
    def do_POST(self):
        asked.append((time.time(), self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8", "replace")))
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for d in (dict(delta=dict(content='{"do":"answer","say":"Fine."}\n'), finish_reason=None), dict(delta={}, finish_reason="stop")): self.wfile.write(b"data: " + json.dumps(dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, **d)])).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")


class Pad:
    """An ordinary window of his, with something in it."""
    CODE = "import tkinter as t,sys;r=t.Tk();r.title('Shopping - Notes');r.geometry('760x520+60+60');x=t.Text(r,font=('Segoe UI',14));x.insert('1.0','Milk\\nBread\\n');x.pack(fill='both',expand=1);x.focus_force()\ndef k():open(sys.argv[1],'w').write(x.get('1.0','end-1c'));r.after(200,k)\nk();r.mainloop()"
    def __init__(self): self.file = OUT / "pad.txt"; self.p = subprocess.Popen([sys.executable, "-c", self.CODE, str(self.file)]); until(self.file.exists); time.sleep(1)
    text = property(lambda self: (time.sleep(.3), self.file.read_text())[1])


class Film:
    """What the whole screen shows, picture after picture, with the time."""
    def __init__(self, name): self.name, self.on, self.n = name, True, 0; self.dir = SHOTS / name; shutil.rmtree(self.dir, ignore_errors=True); self.dir.mkdir(parents=True); self.t = threading.Thread(target=self.run, daemon=True); self.t.start()
    def run(self):
        from PIL import ImageGrab
        self.began = time.perf_counter()
        while self.on:
            t = time.perf_counter() - self.began; ImageGrab.grab().save(self.dir / f"{round(1000 * t):06d}.jpg", quality=88); self.n += 1; time.sleep(max(0, .125 - (time.perf_counter() - self.began - t)))
    def end(self):
        import cv2
        self.on = False; self.t.join(); files = sorted(self.dir.glob("*.jpg")); first = cv2.imread(str(files[0])); out = cv2.VideoWriter(str(SHOTS / f"{self.name}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 8, (first.shape[1], first.shape[0]))
        at = 0
        for k in range(round(int(files[-1].stem) / 125)):           # every picture stays as long as it stood there
            while at + 1 < len(files) and int(files[at + 1].stem) <= 125 * k: at += 1
            out.write(cv2.imread(str(files[at])))
        out.release(); print(f"film {self.name}: {self.n} pictures in {int(files[-1].stem) / 1000:.1f} s", flush=True)


def steps(server):
    s, n = server.session, [0]
    def ask(**f):
        n[0] += 1; server.push(t="shell", do="test", id=n[0], **f); end = time.time() + 10
        while time.time() < end:
            for _, m in list(server.seen.queue):
                if m.get("t") == "test" and m.get("id") == n[0]: return m["out"]
            time.sleep(.01)
        raise RuntimeError(f"no answer to {f}")
    page, bar = lambda code: ask(window="practice", js=code), lambda code: ask(window="capsule", js=code)
    seen = lambda: page("[S.step,$('lead').textContent,$('say').textContent,$('note').textContent,$('field').textContent]")
    mark = [0]; fresh = lambda: mark.__setitem__(0, server.seen.qsize()); news = lambda: [m for _, m in list(server.seen.queue)[mark[0]:]]
    step = lambda name, wait=15: until(lambda: s.room and s.room.words()["step"] == name, wait) and until(lambda: seen()[0] == name and shown(name), 8)
    shown = lambda name: page("shown") in (rehearsal.TEXT["steps"][name]["say"], rehearsal.TEXT["steps"][name].get("press"))
    def key(window, *some):
        for k in some: ask(window=window, keys=[dict(type="keyDown", keyCode=k, modifiers=m) if (m := (["alt"] if k in "YN" and window == "capsule" and len(k) == 1 else [])) or len(k) > 1 else dict(type="char", keyCode=k)] + [dict(type="char", keyCode="\r")] * (k == "Return" and window == "practice") + [dict(type="keyUp", keyCode=k)] * (len(k) > 1 or bool(m)))
    def picture(name):
        from PIL import ImageGrab
        time.sleep(.5); at = SHOTS / f"{name}.png"
        if os.environ.get("TERPPILOT_HERE"): r = w.RECT(); u.GetWindowRect(w.HWND(server.windows["practice"]), ctypes.byref(r)); ImageGrab.grab(bbox=(r.left, r.top, r.right, r.bottom)).save(at)
        else: ask(window="practice", picture=str(at))
    def play(name): server.push(t="play", clip=name); until(lambda: [m for m in news() if m.get("t") == "clip end" and m.get("clip") == name], 15)
    def speaks(hiss=.0004):
        """Between two clips a real microphone is never quite silent, and one that is counts as switched off."""
        # The echo reference opens the same microphone with processing off. A second
        # pretend() would redirect every subsequent clip away from the primary track.
        bar("""navigator.mediaDevices.getUserMedia=async({audio})=>{
          if(audio.echoCancellation===false)return mic.clone();
          const d=ctx.createMediaStreamDestination(),o=ctx.createOscillator(),g=ctx.createGain();
          g.gain.value=%s;o.connect(g).connect(d);o.start();
          ctx.createMediaStreamSource(pretend()).connect(d);return d.stream
        };1""" % hiss)
    def begin(): fresh(); server.asks(dict(t="type", text="let me practise")); return until(lambda: s.room and s.room.shown and server.windows.get("practice"), 15) and until(lambda: page("!!W"), 8)
    def talk(): server.push(t="toggle"); return until(lambda: s.state == "live", 20)
    def hang(): server.push(t="toggle"); until(lambda: s.state != "live")
    def reads():
        """What Windows gives a screen reader of the practice window: (kind, name), and what is said by itself."""
        import comtypes, comtypes.client; comtypes.CoInitialize(); comtypes.client.GetModule("UIAutomationCore.dll"); from comtypes.gen import UIAutomationClient as U
        a = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=U.IUIAutomation); top = a.ElementFromHandle(server.windows["practice"]); all_ = top.FindAll(U.TreeScope_Subtree, a.CreateTrueCondition())
        return [(e.CurrentLocalizedControlType, e.CurrentName) for e in (all_.GetElement(i) for i in range(all_.Length)) if e.CurrentName]
    def shut(): s.room.close(); until(lambda: "practice" not in server.others.values()); time.sleep(.4)
    real = lambda: [m for m in news() if m.get("t") in ("job", "result", "hold")]
    pad = Pad(); s.desktop.current(); before = pad.text; speaks()
    size = OPTS.get("size")
    def resize():
        if size: a, b = map(int, size.split("x")); r = w.RECT(); h = w.HWND(server.windows["practice"]); u.GetWindowRect(h, ctypes.byref(r)); u.SetWindowPos(h, None, r.left, 40, round(a * SCALE), round(b * SCALE), 0x14); time.sleep(.6)
    fits = lambda: page("(()=>{const e=document.scrollingElement,h=$('say').getBoundingClientRect(),f=($('real').hidden?$('write'):$('real')).getBoundingClientRect();return [e.scrollWidth<=innerWidth,h.left>=0&&h.right<=innerWidth,f.bottom<=innerHeight+1,h.bottom<=f.top+1,$('real').scrollHeight<=$('real').clientHeight+1]})()")
    low = lambda: ask(state=True)
    def seated():
        """Its visible part, in real pixels, against the box of the chat and the window itself."""
        def rect(name): r = w.RECT(); u.GetWindowRect(w.HWND(server.windows[name]), ctypes.byref(r)); return r
        def look():
            c, p, k = rect("capsule"), rect("practice"), bar("devicePixelRatio"); top, bottom, x = bar("(()=>{const r=$('cap').getBoundingClientRect();return [r.top,r.bottom,(r.left+r.right)/2]})()"); under = page("($('real').hidden?$('write'):$('real')).getBoundingClientRect().bottom")
            seated.seen = dict(top=c.top + top * k, bottom=c.top + bottom * k, box=p.top + under * k, edge=p.bottom, middle=c.left + x * k, window=(p.left + p.right) / 2)
            return seated.seen["box"] <= seated.seen["top"] + 1 and seated.seen["bottom"] <= seated.seen["edge"] and abs(seated.seen["middle"] - seated.seen["window"]) < 12
        return until(look, 3)

    def voice(film=False):
        check("it opens, and his window keeps what is in it", begin(), server.windows); resize(); check("before a call it says where to press", seen()[0] == "talk", seen()); picture("1-talk"); movie = Film("lesson") if film else None; time.sleep(3 * film)
        calls = len(asked); check("Talk", talk()); check("the first sentence is there", step("write"), seen()); check("the bar stands in the window, under the box and over the edge", seated(), seated.seen); check("it knows that this is practice", bar("way") == "practice", bar("way")); picture("2-write"); check("all of it fits", all(fits()), fits()); time.sleep(1.2 * film)
        for name, then, shot in (("write", "fix", "3-fix"), ("fix", "send", "4-send"), ("send", "yes", "5-yes"), ("yes", "scroll", "6-scroll"), ("scroll", "stop", "7-stop")):
            play(name); check(f"\u201c{SAID[name]}\u201d", step(then), (seen(), s.room.heard)); picture(shot); check("  the bar covers nothing", seated(), seated.seen); check("  all of it fits", all(fits()), (then, fits()))
            if name == "write":
                check("  the primary microphone heard the clip", s.heard_from > 0, s.heard_from)
                check("  it shows his words, and not what only sounds like them", s.room.heard.startswith("Write hello there"), s.room.heard)
            if name == "send": check("  the real card asks, with both answers", bar("[holding,$('line').textContent,$('item').textContent,$('yes').textContent.slice(0,4)]")[:3] == [True, "Send to Sam?", "Hello Sam"], bar("[holding,$('line').textContent,$('item').textContent]"))
            if name == "yes": check("  the message stands in the chat", until(lambda: page("[...document.querySelectorAll('#talk p')].map(e=>e.textContent).join('|')").endswith("Hello Sam|" + rehearsal.TEXT["reply"])), page("$('talk').textContent.slice(-60)"))
            if name == "scroll": a = page("$('talk').scrollTop"); time.sleep(.6); check("  it moves by itself", page("$('talk').scrollTop") < a - 10, a)
            time.sleep((1.8 if name != "scroll" else .8) * film)
        play("stop"); until(lambda: not s.room.lesson.rolling); check("\u201cStop.\u201d: it stands still at once, and the bar says so", until(lambda: page("roll") == 0, .5) and until(lambda: bar("text[0]") == "Stopped", 1), (page("roll"), bar("text"))); check("that was all of it", step("over"), seen()); check("three things to try", until(lambda: page("document.querySelectorAll('.try').length") == 3), page("$('tries').textContent")); picture("8-over"); check("  all of it fits", all(fits()), fits())
        print("   to try:", page("[...document.querySelectorAll('.try')].map(e=>e.textContent)"), flush=True)
        check("nothing real happened", not real() and s.jobs.empty(), real()); check("no model was asked anything while it was open, and none ever saw a word of it", not [1 for t, _ in asked[calls:] if t < s.room.ended] and not [1 for _, x in asked if re.search(r"hello there|hello sam", x, re.I)], [(t - s.room.ended, x[-900:]) for t, x in asked[calls:]][:2]); check("his window is as it was", pad.text == before, pad.text); check("nothing of it in the log of the call", not any(re.search(r"hello there|hello sam", p.read_text("utf-8"), re.I) for p in (OUT / "data/calls").glob("*.jsonl")))
        time.sleep(2 * film); movie and movie.end(); fresh(); play("timer"); check("from here on it is real: the timer is set", until(lambda: [m for m in real() if m["t"] == "result" and m["status"] == "done"]), (real(), s.timers.list if hasattr(s.timers, "list") else "")); check("and the window makes room for it", until(lambda: "practice" not in server.others.values(), 5)); hang()

    def typed():
        check("once more, without a word", begin()); resize(); page("$('type').focus();1"); key("practice", "Return") if page("!$('type').hidden") else server.push(t="write"); check("one press, and the box on the bar has the cursor", until(lambda: bar("typing&&document.activeElement.id==='box'")), bar("[typing,document.activeElement.id]")); check("  it says so", until(lambda: seen()[1].startswith("Type")), seen()); picture("9-type")
        for text, then in (("write hello there", "fix"), ("no, make that hello Sam", "send"), ("send it", "yes")):
            until(lambda: bar("typing&&document.activeElement.id==='box'")); key("capsule", *text); key("capsule", "Return"); check(f"typed: {text}", step(then), (seen(), bar("[typing,$('box').value]")))
        check("the card has the keyboard", until(lambda: bar("keys&&holding")), bar("[keys,holding]")); picture("10-type-yes"); time.sleep(.9); key("capsule", "Y"); check("Alt + Y is his yes", step("scroll"), seen())
        for text, then in (("keep scrolling up", "stop"), ("stop", "over")): until(lambda: bar("typing&&document.activeElement.id==='box'")); key("capsule", *text); key("capsule", "Return"); check(f"typed: {text}", step(then), (seen(), bar("[typing,$('box').value]")))
        check("the first of the three has a key press", page("$('say').focus();1") and (key("practice", "Tab") or True) and page("document.activeElement.className") == "try", page("document.activeElement.className")); check("his window is as it was", pad.text == before, pad.text); key("practice", "Escape"); check("Escape closes it", until(lambda: "practice" not in server.others.values())); time.sleep(.5)

    def silent():
        speaks(0); begin(); resize(); talk(); check("not one sound from the microphone: it notices", until(lambda: page("$('type').classList.contains('go')"), 14), seen()); check("  and says so", rehearsal.TEXT["mute"] in seen()[3], seen()); picture("11-silent"); page("$('type').focus();1"); key("practice", "Return"); check("  one press, and he types", until(lambda: bar("typing")), bar("typing")); hang(); shut(); speaks()

    def looks():
        begin(); resize(); ask(window="practice", media=[dict(name="prefers-reduced-motion", value="reduce")]); talk(); step("write"); server.push(t="shell", do="reader", on=True); names = until(lambda: (x := reads()) and any("hello there" in n for _, n in x) and x, 8) or reads(); print("   a screen reader finds:", names[:12], flush=True)
        check("a screen reader finds the sentence, the button, the box and the chat by name", any(n == "Type instead" and k == "button" for k, n in names) and any(n == "Message to Sam" for _, n in names) and any("write hello there" in n for _, n in names) and any(n.startswith("Practice chat with Sam") for _, n in names), names)
        check("and hears each change by itself", "write hello there" in page("$('aloud').textContent") and page("$('aloud').getAttribute('role')") == "status", page("$('aloud').textContent")); play("own"); check("  what was heard, what was done, and what comes next", until(lambda: re.search(r"You said Write good morning.+Wrote .+Changed your mind", page("$('aloud').textContent"))), page("$('aloud').textContent")); check("less movement: it is there at once", until(lambda: seen()[4] == "Good morning", 3), seen()); check("  nothing moves by itself", page("document.getAnimations().length") == 0, page("document.getAnimations().length"))
        fresh(); play("other"); check("something else: it says what it heard, and does nothing", until(lambda: "youtube" in seen()[3].casefold()) and not real(), (seen(), real())); picture("12-other"); done = []
        threading.Thread(target=lambda: done.append(s.approve("Delete the order")), daemon=True).start(); check("a real question: the window says that it is one", step("real"), seen()); picture("13-real"); play("yes"); time.sleep(.5); check("  his spoken yes does not answer it", not done and s.pending, done); s.clicked(False, s.pending["card"]["of"]); check("  answered: practice goes on", until(lambda: done == [False]) and until(lambda: seen()[0] == "fix"), (done, seen())); ask(window="practice", media=[])
        home = low()["at"]; shut(); time.sleep(.6); check("closed: the bar is back where it lives", abs(low()["at"]["y"] - low()["home"]["y"]) < 60, (home, low()["at"], low()["home"])); hang()

    try:
        for name in PARTS: dict(voice=voice, film=lambda: voice(True), type=typed, silent=silent, looks=looks)[name]()
        trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the windows", not trouble, trouble)
    except Exception: import traceback; traceback.print_exc(); check("no surprises", False)
    finally: pad.p.kill()


def ready(server):
    try: steps(server)
    except Exception: import traceback; traceback.print_exc(); check("no surprises", False)
    print(f"{count - len(bad)}/{count}" + ("   FAILED: " + ", ".join(bad) if bad else ""), flush=True); server.closed.set()


if __name__ == "__main__":
    aside.unseen()
    m = http.server.ThreadingHTTPServer(("127.0.0.1", MODEL), Nobody); m.daemon_threads = True; threading.Thread(target=m.serve_forever, daemon=True).start()
    for name, text in SAID.items(): (dictate_say.OUT / f"practice-{name}-Zira.wav").unlink(missing_ok=True); dictate_say.clip("practice-" + name, "Zira", text); shutil.copy(dictate_say.OUT / f"practice-{name}-Zira.wav", OUT / "clips" / f"{name}.wav")
    server = app.Server(port=PAGE, clips=OUT / "clips", logs=OUT / "data" / "calls"); server.settings["language"] = "en"; leave = app.os._exit; app.os._exit = lambda code: leave(bool(bad) or code)
    app.main(server, OUT / "data", ("--test", *([f"--force-device-scale-factor={SCALE}"] if SCALE != 1 else [])), ready)
    leave(bool(bad))
