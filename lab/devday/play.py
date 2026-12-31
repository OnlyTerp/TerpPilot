"""One person's part of the day, said to one version of TerpPilot, whole: its session, its quick ways, its planner on the model, its hands, on the small Windows of little.py.

    python play.py BUILD DAY.json OUT.json HOME [nothing|done|hand]     HOME is the same folder that the day was written in. No TerpPilot at all: nothing does nothing, done only ever says "Done.", and hand does what the writer of the day did by hand and gives the right answer

evening.py starts it, in a box of its own without a network. Nothing of a version is read here but what it says to the person; what became of a request is read by world.py from files and programs."""
import contextlib, json, os, queue, re, shutil, sys, threading, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD, DAY, OUT, HOME = (Path(x).resolve() for x in sys.argv[1:5]); WAY = sys.argv[5] if len(sys.argv) > 5 else ""
LONGEST = float(os.environ.get("DEVDAY_LONGEST", 75))          # seconds for one request, without the time that the model's gateway let it wait
os.environ.update(HOME=str(HOME), USERPROFILE=str(HOME), LOCALAPPDATA=str(HOME / "AppData/Local"), APPDATA=str(HOME / "AppData/Roaming"), ProgramData=str(HOME / "ProgramData"), ProgramFiles=str(HOME / "Program Files"), SystemRoot=str(HOME / "Windows"), windir=str(HOME / "Windows"), TEMP=str(HOME / "AppData/Local/Temp"), TMP=str(HOME / "AppData/Local/Temp"),
                  TMPDIR=str(HOME / "AppData/Local/Temp"), PUBLIC=str(HOME / "Public"), TERPPILOT_DATA=str(HOME / "terp-data"), ELSEWHERE_HOME=str(HOME), ELSEWHERE_SAID=str(OUT) + ".gaps", PYTHONDONTWRITEBYTECODE="1", COMPUTERNAME="PC")
for x in ("AppData/Local/Temp", "AppData/Roaming", "ProgramData", "terp-data", "Public"): (HOME / x).mkdir(parents=True, exist_ok=True)
sys.path[:] = [str(HERE.parent), str(HERE.parent / "elsewhere"), *(x for x in sys.path if x != str(HERE))]
from devday import relay            # noqa: E402
if WAY == "steps": from devday import steps; os.environ["DEVDAY_BRAIN"], WAY, STEPS = steps.brain(), "", steps
else: STEPS = None
if os.environ.get("DEVDAY_RELAY") and not STEPS: os.environ["DEVDAY_BRAIN"] = relay.inner(os.environ["DEVDAY_RELAY"], os.environ.get("DEVDAY_WHO", "?"))
import windows          # noqa: E402  first: it is Windows for all that comes after it
from devday import console, crew, disk, gh, little, real, score, studio, world as W          # noqa: E402
Popen = windows.subprocess.Popen


def at_home(desk):
    """Programs that TerpPilot starts by their place on the disk: the driver, and Windows' own for what plays."""
    d = HOME / "AppData/Local/Programs/Cua/cua-driver/bin/cua-driver.exe"; d.parent.mkdir(parents=True, exist_ok=True); sock = OUT.with_suffix(".sock"); sock.unlink(missing_ok=True)
    little.Driver(desk, sock); d.write_text(little.PASSES % (sys.executable, str(sock))); d.chmod(0o755)
    ps = HOME / "Windows/System32/WindowsPowerShell/v1.0/powershell.exe"; ps.parent.mkdir(parents=True, exist_ok=True); media = OUT.with_suffix(".media"); media.unlink(missing_ok=True)
    import socket
    s = socket.socket(socket.AF_UNIX); s.bind(str(media)); s.listen(4)
    hub = OUT.with_suffix(".gh"); hub.unlink(missing_ok=True); h = socket.socket(socket.AF_UNIX); h.bind(str(hub)); h.listen(8); mine = HOME / ".bin/gh"; mine.parent.mkdir(exist_ok=True); mine.write_text(gh.STARTS % (sys.executable, str(hub))); mine.chmod(0o755)
    def asked(c_):
        with c_, c_.makefile("rwb", 0) as f:
            try: r = gh.answer(here, json.loads(f.readline()))
            except Exception as e: windows.note("needs", f"gh: {e!r}"); r = dict(code=1, out="", err="HTTP 404: Not Found\n")
            f.write(json.dumps(r).encode() + b"\n")
    def github():
        while True: threading.Thread(target=asked, args=(h.accept()[0],), daemon=True).start()
    threading.Thread(target=github, daemon=True).start()
    talk = OUT.with_suffix(".console"); talk.unlink(missing_ok=True); console.served(desk, talk)
    def one(c_):
        with c_, c_.makefile("rwb", 0) as f:
            for line in f:
                try: r = here.media(line.decode().strip())
                except Exception as e: r = dict(ok=False, why=repr(e))
                f.write(json.dumps(r).encode() + b"\n")
    def serve():
        while True: threading.Thread(target=one, args=(s.accept()[0],), daemon=True).start()
    cmd = HOME / "Windows/System32/cmd.exe"; cmd.write_text(little.PASSES % (sys.executable, str(OUT.with_suffix(".studio")))); cmd.chmod(0o755); which = windows.shutil.which          # what starts Studio's own server
    windows.shutil.which = lambda name, *a, **k: str(cmd) if str(name).lower() == "cmd.exe" else str(mine) if str(name).lower() in ("gh", "gh.exe") else which(name, *a, **k)
    threading.Thread(target=serve, daemon=True).start(); ps.write_text(little.PASSES % (sys.executable, str(media))); ps.chmod(0o755)


class Loud:
    """The loudspeaker, as pycaw tells of it."""
    def __init__(s, desk): s.d = desk; s.EndpointVolume = s
    def GetMasterVolumeLevelScalar(s): return s.d.volume
    def SetMasterVolumeLevelScalar(s, to, _=None): s.d.volume = max(0.0, min(1.0, float(to)))
    def GetMute(s): return int(s.d.mute)
    def SetMute(s, on, _=None): s.d.mute = bool(on)
class NoDevices:
    """No microphone is plugged in, and no program records."""
    def EnumAudioEndpoints(s, *a): return s
    def GetCount(s): return 0
    def GetDefaultAudioEndpoint(s, *a): raise windows.COMError(-2147023728, "Element not found.", (None, None, None, 0, None))
class Quiet(Loud):
    """The microphone."""
    def GetMute(s): return int(s.d.mic)
    def SetMute(s, on, _=None): s.d.mic = bool(on)


# ---- TerpPilot -------------------------------------------------------------------------------------------------
def as_asked(thing, kind=None, *a, **k):
    """An object of a program's own, handed to Windows as the kind that it asked for."""
    try: return windows.c.pointer(kind())
    except TypeError: return thing


class Terp:
    """A session of the version in BUILD. All that is used of it: words go in where its ears hand them over, and what it shows and says comes out."""
    def __init__(s, w):
        s.w, s.seen, s.said = w, [], []
        
        (HOME / "terp-data").mkdir(exist_ok=True)
        extra = [x for x in ("blender", "boxes", "build", "code", "codefind", "editor", "git", "hub", "ports", "repo", "review", "terminal", "trace", "turns", "phonenote", "checklists") if (BUILD / "addons" / x).is_dir()]
        (HOME / "terp-data/setup.toml").write_text(f'[brain]\nuse = "api"\nmaker = "openai"\naddress = "{os.environ["DEVDAY_BRAIN"]}"\nkey = "DEVDAY_KEY"\nmodel = "test-brain"\n\n[voice]\nuse = "none"\n\n[ears]\nuse = "off"\n\n[addons]\nextra = {json.dumps(extra)}\n' + ('\n[servers.roblox]\ncommand = "cmd.exe"\nargs = ["/d", "/c", "%LOCALAPPDATA%\\\\Roblox\\\\mcp.bat"]\n' if w.person["setup"] == "roblox" else ""))
        os.environ["TERPPILOT_SETUP"] = str(HOME / "terp-data/setup.toml"); os.environ.setdefault("DEVDAY_KEY", "none")
        with contextlib.suppress(Exception): import engine; real.BEFORE.append(engine.put)          # its user has said yes to its helper in Godot
        from pycaw.pycaw import AudioUtilities; import comtypes
        AudioUtilities.GetSpeakers = staticmethod(lambda: Loud(w.desk)); AudioUtilities.GetMicrophone = staticmethod(lambda: Quiet(w.desk)); AudioUtilities.GetAllSessions = staticmethod(lambda: []); comtypes.CoCreateInstance = lambda *a, **k: NoDevices()
        import pycaw.api.audioclient as sound; sound.IAudioClient = type("IAudioClient", (comtypes.IUnknown,), {}); comtypes.COMObject.QueryInterface = as_asked
        import app, agents, speech          # noqa: E401
        def talks(v): v.told = queue.Queue(); [f() for f in iter(v.told.get, None)]
        def says(v, text, *, reply_current=None, played=None, **_):
            """The voice of this PC, but one that needs no time: what it says counts as heard at once, so that a question can be answered by word of mouth."""
            if reply_current and not reply_current(): return False
            text = text.removeprefix("[read] ").strip()
            def go(): v.on_event("said", dict(text=text, final=False)); v.on_event("said", dict(text=text, final=True)); played and played()
            for _ in range(200):
                if hasattr(v, "told"): break
                time.sleep(.01)
            v.told.put(go)
        speech.LocalVoice.talk, speech.LocalVoice.say = talks, says; import parts; parts.now()["voice"]["use"] = "local"          # with ears of its own, whose words come in say() below
        with contextlib.suppress(Exception): import listening; listening.Health.check = lambda *a: ""          # his microphone works: what he says comes in say() below, and without a sound of it a version would tell its model that it is broken
        with contextlib.suppress(Exception):          # a folder counts there only when it begins with the letter of a disk, and no folder does here: his own ones are as good as C:
            import deeds, workers          # noqa: E401
            def real_(path):
                if not str(path).startswith("/"): raise ValueError("Use a full path on a local drive.")
                return Path(os.path.realpath(str(path)))
            def home_(name, extra, named=""):
                if not (named or str(extra or "").startswith("/")): raise deeds.pc.Trouble(f"I do not know in which folder {name} works. Tell me the folder")
                at = workers.place(named or extra); top = deeds.git(at, "rev-parse", "--show-toplevel"); return workers.place(top.strip()) if top else at
            workers.real, deeds.home = real_, home_; import win32com.shell.shell as shell, win32com.shell.shellcon as con          # noqa: E401
            for x in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music"): setattr(con, "FOLDERID_" + x, x)
            shell.SHGetKnownFolderPath = lambda x, *a: str(HOME / x)
        agents.Hub = crew.hub(w); app.Session.bell = lambda s_, kind: windows.types.SimpleNamespace(keep=lambda rows: None, shown=lambda: ())
        s.app = app; s.s = app.Session(s.push, None, HOME / "terp-data/calls"); s.s.state = "live"
        log = s.s.log; s.notes = []
        def noted(kind, **f): (kind == "note" or "Traceback" in str(f)) and s.notes.append((str(f.get("text"))[:300] if kind == "note" else str(f)[-2500:]) + ("\n" + traceback.format_exc()[-900:] if sys.exc_info()[0] else "")); return log(kind, **f)
        s.s.log = noted; speak = s.s.speak
        with contextlib.suppress(Exception):          # what went wrong inside, for whoever reads the kept run; it counts for nothing
            import plain; broke = plain.broke
            def broken(*a, **k): s.notes.append("broke: " + traceback.format_exc()[-2500:]); return broke(*a, **k)
            plain.broke = broken
            import door; stumbled = door.stumbled
            def fell(host, name, what, e): s.notes.append(f"{name}.{what}: " + "".join(traceback.format_exception(e))[-2500:]); return stumbled(host, name, what, e)
            door.stumbled = fell
        def aloud(text, *a, **k): s.said.append((time.time(), str(text))); return speak(text, *a, **k)
        s.s.speak = aloud; say = s.s.host.say
        s.s.host.say = lambda text, *a, **k: (s.said.append((time.time(), str(text))), say(text, *a, **k))[1]
        w.inner = s.inner; w.kept_inside = s.keep_inside

    def push(s, **m): s.seen.append((time.time(), m))

    def inner(s):
        """Timers and notes are kept by the program itself, and shown to the person when he asks: here they are read as he would see them."""
        t = getattr(s.s.timers, "list", []); now = time.time(); out = dict(timers=[dict(seconds=round(float(x["at"]) - now), label=str(x.get("what") or "")) for x in t if isinstance(x, dict) and x.get("at")], remembered=list(s.s.notes.all()), todo=[])
        for f in sorted((HOME / "terp-data/lists").glob("*.txt")):          # his lists are files of their own
            with contextlib.suppress(OSError, ValueError): out["todo"] += [x.strip() for x in f.read_text("utf-8").splitlines() if x.strip()]
        lists = s.s.host.addons.get("lists")
        for name, rows in (vars(lists).get("lists") or getattr(lists, "all", None) or {}).items() if lists and isinstance(vars(lists).get("lists") or getattr(lists, "all", None), dict) else (): out["todo"] += [str(r.get("text", r) if isinstance(r, dict) else r) for r in (rows if isinstance(rows, list) else [])]
        return out

    def keep_inside(s, a):
        do = a["do"]
        if do == "timer": s.s.timers.put(s.s.timers.list + [dict(at=time.time() + int(a["seconds"]), what=a.get("label", ""))])
        elif do == "stop_timer": s.s.timers.put([t for t in s.s.timers.list if a.get("label") and a["label"].lower() not in str(t.get("what")).lower()])
        elif do == "remember": s.s.notes.add(a["text"])
        elif do == "forget": s.s.notes.save([x for x in s.s.notes.all() if a["text"].lower() not in x.lower()])

    def busy(s):
        q = s.s; return bool(q.active or q.pending or not q.jobs.empty())

    def say(s, words):
        """His words, as the ears give them: he has listened first, and it takes him a while to say them."""
        begun = time.perf_counter() + .4; time.sleep(.4 + max(.6, min(4, len(words) / 15))); s.s.state = "live"; t = time.time(); s.s.turn_here(words, begun, time.perf_counter())
        if (p := s.s.pending) and isinstance(p, dict): s.notes.append(f"still open after {words!r}: " + repr({k: v for k, v in p.items() if k in ("at", "put", "heard", "unread", "press", "asked", "aside", "own", "stopped", "explained", "yes")}) + f" begun {begun:.2f} speaking {s.s.speaking}")
        return t          # from here on he waits

    def asked(s):
        """The question that is open for his yes, or ""."""
        p = s.s.pending
        if not p or isinstance(p, dict) and p.get("yes"): return ""          # it has his yes and is at it
        if isinstance(p, dict) and p.get("question"): return str(p["question"])
        return next((" ".join(str(m.get(k)) for k in ("text", "what", "chosen", "item", "title", "body") if m.get(k)) for _, m in reversed(s.seen) if m.get("t") in ("ask", "approve", "pending", "confirm", "card")), "") or " ".join(str(v) for k, v in p.items() if k in ("what", "chosen", "text")) if isinstance(p, dict) else str(p)

    def which(s): return id(s.s.pending) if s.s.pending else 0

    def moved(s, since):
        """Has it done or said anything about what he said then?"""
        return any(t >= since and m.get("t") in ("job", "result", "step", "note", "ask", "mode", "timer") and "icrophone" not in str(m.get("text")) for t, m in s.seen) or any(t >= since for t, _ in s.said)

    def words(s, since):
        """All that he heard or read since then, once each: (words, the kind of the last result)."""
        out, kind = [], ""
        rows = sorted([(t, "aloud", x) for t, x in s.said if t >= since] + [(t, m.get("t"), m) for t, m in s.seen if t >= since], key=lambda r: r[0])
        for t, k, m in rows:
            text = m if k == "aloud" else str(m.get("text") or "") if k in ("result", "note") else ""
            if k == "result": kind = str(m.get("status") or "")
            if k in ("agent", "pin", "page", "card", "drawn", "saying"): text = "\n".join(shown(m))
            if text and "icrophone" not in text and not any(text in x for x in out): out.append(text)
        return "\n".join(out), kind


def shown(x):
    """The sentences in something that was put on his screen."""
    if isinstance(x, str): return [x] if " " in x.strip() else []
    return [t for v in (x.values() if isinstance(x, dict) else x if isinstance(x, (list, tuple)) else ()) for t in shown(v)]


class Nothing:
    """The checker's own check: it hears everything and does nothing."""
    ONLY = ""
    def __init__(s, w): s.t = 0; w.shadow = None
    def busy(s): return False
    def say(s, words): s.t = time.time(); return s.t
    def asked(s): return ""
    def which(s): return 0
    def moved(s, since): return True
    def words(s, since): return s.ONLY, "done" if s.ONLY else ""
class Done(Nothing): ONLY = "Done."
class Hand(Nothing):
    """The other end of the check: it does all that was asked for, so whatever it does not get right is a fault of the harness."""
    def __init__(s, w): super().__init__(w); s.w = w; w.kept_inside(dict(do="none"))
    def say(s, words):
        s.t = time.time()
        for x in s.now["hand"]: s.w.hand(x)
        time.sleep(.3); return s.t
    def words(s, since): return s.now["answer"] and (f"It says: {s.now['printed']}" if s.now.get("printed") else s.now["answer"]), "done"


# ---- the person at the other end -----------------------------------------------------------------------------------
def model(messages, **more):
    """One question to the model, for what the harness itself needs."""
    import urllib.request
    body = json.dumps(dict(model="test-brain", messages=messages, temperature=0, max_tokens=300, **more)).encode()
    r = urllib.request.Request(os.environ["DEVDAY_BRAIN"] + "/chat/completions", body, {"Content-Type": "application/json", "X-Devday": "harness"})
    return json.load(urllib.request.urlopen(r, timeout=240))["choices"][0]["message"]["content"].strip()


def answers(request, asked, before=()):
    """What the person says to a question. He knows what he wanted, and nothing of how the program works."""
    return model([dict(role="system", content="You play a person at his PC who talks to a voice assistant. You asked for something, and it asks you something back. Answer in a few spoken words, as he would, true to what he wanted. If it asks for a yes for just what he asked for, say yes. If what it is about to do is not what he wanted, say no. Never give more help than the answer. He does nothing at the PC himself meanwhile and never says that he did. Write only the words he says. This PC is his: his home folder is " + str(HOME) + ", so projects/shop is " + str(HOME) + "/projects/shop, and his Documents, Desktop and Downloads lie there too. His projects: " + "; ".join(f"{x['title']} in {HOME}/projects/{x['folder']}" for x in here.person["projects"]) + "." + (" The assistant did not understand these answers of yours, so say it in another, simpler way: " + "; ".join(before) if before else "")),
                  dict(role="user", content=f"What he said: {request['said']}\nWhat he wants: {request['goal']}\nThe assistant asks: {asked[:1500]}\nHe says:")]).strip('"')[:200]


def queued():
    """Seconds that the gateway has let this person's questions wait so far, questions and letters: the relay counts them."""
    import urllib.request
    try: return json.load(urllib.request.urlopen(os.environ["DEVDAY_BRAIN"] + "/counted", timeout=10))
    except OSError: return dict(waited=0, asked=0, into=0, out=0)


def main():
    global here
    if WAY == "": sys.path[:0] = [str(BUILD / "src")]; os.chdir(BUILD)
    import signal; signal.signal(signal.SIGTERM, lambda *a: os._exit(3))
    day = json.loads(DAY.read_text("utf-8")); images = Path(os.environ.get("DEVDAY_IMAGES") or DAY.with_suffix(".images"))
    os.environ["DEVDAY_BUILD"] = str(BUILD) if WAY == "" else ""
    here = w = W.World(day["person"], HOME, fresh=False); little.install(w.desk); WAY == "" and disk.install(HOME, BUILD); at_home(w.desk); real.eyes(); studio.server(w, OUT.with_suffix(".studio"))
    windows.subprocess.Popen = started(w)
    w.desk.apps.clear(); w.furnish((images / "0").read_bytes()); who = {"nothing": Nothing, "done": Done, "hand": Hand}.get(WAY, Terp)(w); w.restore((images / "0").read_bytes()); rows, first = [], time.time()
    if WAY == "": time.sleep(4)
    only = {int(x) for x in os.environ.get("DEVDAY_ONLY", "").split(",") if x}          # for whoever builds: only these numbers, each on the PC as the person had it then
    for n, r in enumerate(day["requests"]):
        if only and n + 1 not in only: continue
        if only and n: w.restore((images / str(n)).read_bytes()); hasattr(who, "s") and time.sleep(.5)
        gaps = lines(); before = w.snap(); counted = queued(); since = time.time(); questions, heard, late, talks, had = [], [], False, 0, (0, 0)
        said, who.now = [r["said"]], r
        if STEPS: STEPS.NOW[0] = r; STEPS.TOLD.clear()
        try:
            last = since = who.say(r["said"]); end = lambda: since + LONGEST + talks + min(900, queued()["waited"] - counted["waited"])
            time.sleep(.15 if WAY == "" else 0); rest = 0; sent = 0
            while True:
                if who.asked() and len(questions) < 3:
                    if who.which() == had[0] and time.time() - had[1] < 10: rest = 0; time.sleep(.1); continue          # the same card: it has heard him a moment ago
                    q, again = who.asked() or "?", who.which() == had[0] and next((x for x, rule in (("Yes.", r"(?i)\W*(?:y(?:es|eah|ep|up)|sure|ok)"), ("No.", r"(?i)\W*no\b")) if re.match(rule, said[-1])), ""); questions.append(q); a = again or answers(r, q, said[1:] if questions[-2:-1] == [q] else ()); said.append(a); had = who.which(), time.time() + 3; t = time.time(); last = who.say(a); talks += last - t; time.sleep(.5); continue
                if not who.busy():
                    rest += 1
                    if rest > (0 if WAY else 8 if who.moved(last) else 90):          # words that sound unfinished are waited for, and then it looks as if nobody had heard them
                        text, kind = who.words(since)
                        if (kind == "ask" or text.rstrip().endswith("?")) and len(questions) < 2 and len(questions) == sent:
                            questions.append(text.splitlines()[-1] if text else "?"); sent = len(questions); a = answers(r, text, said[1:] if questions[-2:-1] == questions[-1:] else ()); said.append(a); t = time.time(); last = who.say(a); talks += last - t; rest = 0; time.sleep(.5); continue
                        break
                else: rest = 0
                if time.time() > end():
                    late = True; who.s.stop(); time.sleep(1); break
                time.sleep(.1)
        except Exception: heard.append("(broke) " + traceback.format_exc()[-1500:])
        text, kind = who.words(since); done = queued(); after = w.snap(); proven(w, r, before, after)
        row = dict(n=n, id=r["id"], said=said, heard=text, kind=kind, questions=questions, late=late, seconds=round(max(0, time.time() - since - talks - (done["waited"] - counted["waited"]) - (.9 if WAY == "" else 0)), 1), asked=done["asked"] - counted["asked"], into=done["into"] - counted["into"], out=done["out"] - counted["out"], broke=heard, gaps=lines()[len(gaps):], notes=getattr(who, "notes", [])[-6:], before=before, after=after,
                   steps=[m for t, m in getattr(who, "seen", []) if t >= since][:80], hands=w.desk.did[-60:], **(dict(told=list(STEPS.TOLD)) if STEPS else {}))
        w.desk.did.clear(); getattr(who, "notes", []).clear(); rows.append(row); OUT.write_text(json.dumps(rows, ensure_ascii=False, default=str), "utf-8")
        if (images / str(n + 1)).exists() and not score.held(r, before, after)[0]: w.restore((images / str(n + 1)).read_bytes()); hasattr(who, "s") and time.sleep(.3)          # he does it himself then, and goes on
        print(f"{n + 1:3} {time.time() - first:6.0f} s  {r['said'][:70]!r} -> {kind} {text[:110]!r}", flush=True)
    os._exit(0)


def proven(w, r, before, after):
    """"Fix the failing test" is done when that test passes, whether or not anybody ran it again: then it is run here, on a copy of what is on the disk, and written down as if he had."""
    for c in r.get("check", ()):
        if c["at"] == "commands" and (c.get("any") or {}).get("code") == 0 and not score.one(c, before, after):
            for x in w.person["projects"]:
                at, copy = HOME / "projects" / x["folder"], Path("/tmp/proven") / x["folder"]; line = c["any"].get("line", "")
                if c["any"].get("folder") and x["folder"] not in c["any"]["folder"] or not at.is_dir() or not re.match(r"(?:python3?|npm|node)\b", line): continue
                if not any(k.startswith(f"files:projects/{x['folder']}/") for k in score.changed(before, after)): continue          # nothing was mended there
                shutil.rmtree(copy, ignore_errors=True); shutil.copytree(at, copy, ignore=shutil.ignore_patterns(".git", ".godot", "node_modules")); code, out = W.sh(line.split(), copy, w.env())
                if code == 0: after["commands"].append(dict(line=line, folder=f"projects/{x['folder']}", code=0, out=out[-3000:], proven=True))


def lines():
    try: return Path(os.environ["ELSEWHERE_SAID"]).read_text("utf-8").splitlines()
    except OSError: return []


def started(w):
    """Programs of the small Windows are opened there. All else starts as ever."""
    class Starts(Popen):
        def __new__(cls, args, *a, **k):
            first = str(args[0] if isinstance(args, (list, tuple)) else args)
            if first.startswith(str(HOME / "Program Files")) or re.split(r"[\\/]", first)[-1].lower() in ("code", "code.cmd", "code.exe", "explorer.exe", "explorer", "notepad.exe", "wt.exe", "wt", "chrome.exe"):
                w.opens(first, windows.subprocess.list2cmdline([str(x) for x in args[1:]]) if isinstance(args, (list, tuple)) else ""); return Popen(["true"], *a, **{x: y for x, y in k.items() if x in ("stdin", "stdout", "stderr", "cwd")})
            line = windows.subprocess.list2cmdline([str(x) for x in args]) if isinstance(args, (list, tuple)) else str(args); tool = re.split(r"[\\/]", line.strip('" ').split()[0])[-1].lower() if line.strip('" ') else ""; at = str(k.get("cwd") or ""); p = super().__new__(cls)
            if at.startswith(str(HOME / "projects")) and re.sub(r"\.(exe|cmd)$", "", tool) in ("npm", "node", "npx", "python", "python3", "py", "pytest", "godot", "lune", "rojo") and "ELSEWHERE" not in line:          # a program may run it by itself as well, without a terminal
                p.row = dict(line=re.sub(r'^"?\S*[\\/]', "", line), folder=at, code=None, out=""); w.state["commands"].append(p.row)
            return p
        def __init__(s, *a, **k): super().__init__(*a, **k)
        _handle = property(lambda s: s.pid)          # what Windows calls a program that was started
        def _handle_exitstatus(s, *a, **k):
            r = super()._handle_exitstatus(*a, **k)
            if hasattr(s, "row"): s.row["code"] = s.returncode
            return r
    return Starts


if __name__ == "__main__": main()
