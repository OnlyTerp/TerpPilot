"""One person's PC: folders, repositories, mail, calendar, music and the programs that are open. What it is like is read by snap(), and hand() does what a person's own hands would do there.

Both know files and programs only. Neither knows TerpPilot, so the same check holds for every version of it."""
import contextlib, copy, datetime, hashlib, io, json, os, pickle, re, shutil, socket, subprocess, sys, tarfile, threading, time
from pathlib import Path
from string import Template
import windows
from devday import little
from devday import apps as A
from devday.little import LOCK

run_ = windows.subprocess.Popen.__mro__[1]          # Python's own, not the one that plays Windows
HERE = Path(__file__).resolve().parent
SHOWN = "projects", "Documents", "Desktop", "Downloads"          # in small letters: to Windows Projects is the same folder, here a program that looks for one of the two has to find it
LEFT = {".git", "node_modules", "__pycache__", ".godot", ".terppilot", "addons"}          # what programs keep for themselves


def sh(args, cwd, env, **k):
    p = run_(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **k); out = p.communicate(timeout=60)[0]; return p.returncode, out.decode("utf-8", "replace")


class World:
    def __init__(s, person, home, fresh=True):
        s.person, s.home, s.user, s.address, s.name = person, Path(home), person["user"], person["address"], person["name"]
        s.carried, s.real, s.inner = None, {}, None          # real: programs that run for themselves (Godot, Blender); inner: what the assistant itself keeps, put there by play.py
        s.desk = little.Desk(s.home); s.desk.opens = s.opens
        s.desk.installed = {n: str(little.place(s.home, exe)) for n, exe in dict({"Visual Studio Code": "Code.exe", "Google Chrome": "chrome.exe", "Terminal": "WindowsTerminal.exe", "Notepad": "notepad.exe", "Spotify": "Spotify.exe"}, **s.more_programs()).items()}
        s.state = dict(commands=[], visited=[], searched=[], videos={}, video=dict(playing=False, url="", title="", liked=False, full=False), mail=dict(inbox=[], sent=[], drafts=[]), calendar=[], github={}, agents={}, music={}, studio={}, recorded=[])
        for at in map(Path, s.desk.installed.values()):          # what is installed is there, before anybody has opened it
            at.parent.mkdir(parents=True, exist_ok=True); at.exists() or shutil.copy2(os.environ["DEVDAY_IDLE"], at)
        if fresh: s.build()

    def more_programs(s):
        k = s.person["setup"]; return {**({"Godot": "Godot.exe"} if k == "godot" else {}), **({"Blender": "blender.exe"} if k == "blender" else {}), **({"Roblox Studio": "RobloxStudioBeta.exe"} if k == "roblox" else {})}
    today = property(lambda s: datetime.date.today().isoformat())
    def env(s): return dict(HOME=str(s.home), USER=s.user, PATH=f"{s.home}/.bin:/usr/local/bin:/usr/bin:/bin", LANG="C.UTF-8", TERM="dumb", PAGER="cat", GIT_PAGER="cat", GIT_TERMINAL_PROMPT="0", PYTHONDONTWRITEBYTECODE="1", GIT_CONFIG_NOSYSTEM="1", CI="1", NO_COLOR="1", npm_config_update_notifier="false")

    # ---- how it begins
    def build(s):
        p, home = s.person, s.home
        for d in (*SHOWN, "Pictures", "Music", "Videos", ".bin", "Windows/System32"): (home / d).mkdir(parents=True, exist_ok=True)
        (home / ".gitconfig").write_text(f"[user]\n\tname = {p['name']}\n\temail = {p['address']}\n[init]\n\tdefaultBranch = main\n[advice]\n\tdetachedHead = false\n[safe]\n\tdirectory = *\n")
        for x in p["projects"]: s.project(x)
        for name, words in p.get("documents", {}).items(): (home / "Documents" / name).write_text(words, "utf-8")
        for name in p.get("downloads", []): (home / "Downloads" / name).write_bytes(hashlib.sha256(name.encode()).digest() * 40)
        now = datetime.datetime.now().replace(second=0, microsecond=0)
        s.state["mail"]["inbox"] = [dict(id=f"m{i + 1}", **{"from": m["from"]}, address=m["address"], subject=m["subject"], body=m["body"], at=(now - datetime.timedelta(minutes=37 * (i + 1))).isoformat(), unread=i < 3, starred=False, archived=False, deleted=False) for i, m in enumerate(p["mails"])]
        s.state["calendar"] = [dict(id=f"e{i + 1}", title=e["title"], day=(now.date() + datetime.timedelta(days=int(e["in_days"]))).isoformat(), start=e["start"], end=e["end"]) for i, e in enumerate(p["events"])]
        lists = {n: [list(t) for t in ts] for n, ts in p["playlists"].items()}; first = next(iter(lists)); t, a = lists[first][0]
        s.state["music"] = dict(playing=False, track=t, artist=a, list=first, i=0, lists=lists, liked=[], shuffle=False, repeat=False, volume=60)
        s.state["github"] = {**{s.github_name(x): dict(issues=[], pulls=[]) for x in p["projects"]}, p["repo"]: dict(issues=[dict(n=i + 1, title=x["title"], body=x["body"], open=True, comments=[]) for i, x in enumerate(p["issues"])], pulls=[dict(n=len(p["issues"]) + i + 1, title=x["title"], body=x["body"], open=True, comments=[]) for i, x in enumerate(p["pulls"])])}
        s.state["agents"] = {}
        for i, x in enumerate(p["agents"]): s.state["agents"].setdefault(x["app"], []).append(dict(id=f"{x['app']}-{i + 1}", title=x["title"], state=x["state"], at=time.time() - 600 * (i + 1), folder=str(home / "projects" / p["projects"][0]["folder"]), said=[dict(role="user", text=x["asked"], at=time.time() - 900), dict(role="agent", text=x["answered"], at=time.time() - 600 * (i + 1))]))
        for x in p["projects"]:
            at = home / "AppData/Roaming/Code/User/workspaceStorage" / hashlib.md5(x["folder"].encode()).hexdigest(); at.mkdir(parents=True, exist_ok=True); (at / "workspace.json").write_text(json.dumps(dict(folder=(home / "projects" / x["folder"]).as_uri())))          # where VS Code writes down what was open
        for name in p["open"][::-1]: s.open_app(name)
        c = s.at("chrome.exe")
        for t in p.get("tabs", ()) if c else ():
            c.new(dict(gmail="https://mail.google.com/mail/u/0/#inbox", calendar="https://calendar.google.com/calendar/u/0/r/week", github=f"https://github.com/{p['repo']}", youtube="https://www.youtube.com/", docs=next(u for u in json.loads((HERE / "docs.json").read_text("utf-8")) if dict(godot="godot", roblox="roblox", blender="blender", python="python.org").get(p["setup"], "mozilla") in u))[t])

    def project(s, x):
        """The files of a project with his names and numbers in them, some commits, a remote, and one change that is not committed yet."""
        root = s.home / "projects" / x["folder"]; kit = json.loads((HERE / "projects.json").read_text("utf-8"))[x["kind"]]; words = dict(kit["words"], **{k: str(v) for k, v in x.get("words", {}).items() if k in kit["words"]}, TITLE=x["title"], FOLDER=x["folder"])
        fill = lambda t: Template(t).safe_substitute(words); env = s.env(); root.mkdir(parents=True)
        g = lambda *a: sh(["git", *a], root, env); g("init", "-q"); wrote = {}
        for n, (says, files) in enumerate(kit["commits"]):
            for name, body in files.items(): at = root / fill(name); at.parent.mkdir(parents=True, exist_ok=True); at.write_text(fill(body), "utf-8", newline="\n"); wrote[name] = 1
            day = (datetime.datetime.now() - datetime.timedelta(days=len(kit["commits"]) - n, hours=2)).isoformat(); g("add", "-A"); sh(["git", "commit", "-qm", fill(says)], root, dict(env, GIT_AUTHOR_DATE=day, GIT_COMMITTER_DATE=day))
        bare = s.home / ".remotes" / (x["folder"] + ".git"); bare.parent.mkdir(exist_ok=True); sh(["git", "init", "-q", "--bare", str(bare)], root, env); at = f"https://github.com/{s.github_name(x)}.git"; run_(["git", "config", "--global", f"url.{bare}.insteadOf", at], env=env, stdout=subprocess.DEVNULL).wait(); g("remote", "add", "origin", at); g("push", "-qu", "origin", "main")
        for b in kit.get("branches", ()): g("branch", fill(b))
        for name, body in kit.get("open", {}).items(): (root / fill(name)).write_text(fill(body), "utf-8", newline="\n")

    def github_name(s, x): return s.person["repo"] if x is s.person["projects"][0] else f"{s.person['repo'].split('/')[0]}/{x['folder']}"

    # ---- programs
    def at(s, exe): return next((a for a in s.desk.apps if a.exe.lower() == exe.lower() and not isinstance(a, A.Dialog)), None)
    def folder(s): return s.home / "projects" / s.person["projects"][0]["folder"]

    def open_app(s, name, *more):
        """Starts a program, or brings it to the front."""
        exe = {"vs code": "Code.exe", "visual studio code": "Code.exe", "code": "Code.exe", "chrome": "chrome.exe", "google chrome": "chrome.exe", "browser": "chrome.exe", "terminal": "WindowsTerminal.exe", "notepad": "notepad.exe", "spotify": "Spotify.exe", "explorer": "explorer.exe", "file explorer": "explorer.exe",
               "godot": "Godot.exe", "blender": "blender.exe", "roblox studio": "RobloxStudioBeta.exe"}.get(name.lower(), name)
        app = s.at(exe)
        if app and not more: s.desk.bring(app); return app
        if exe == "Code.exe": return s.desk.open(A.Code(s.desk, s, *(more or (s.folder(),))))
        if exe == "chrome.exe": return s.desk.open(A.Chrome(s.desk, s, *more))
        if exe == "WindowsTerminal.exe": return s.desk.open(A.Terminal(s.desk, s, *(more or (s.folder(),))))
        if exe == "notepad.exe": return s.desk.open(A.Notepad(s.desk, s, *more))
        if exe == "Spotify.exe": return s.desk.open(A.Music(s.desk, s))
        if exe == "explorer.exe": return s.desk.open(A.Explorer(s.desk, s, *(more or (s.home / "Documents",))))
        if exe == "RobloxStudioBeta.exe": from devday import studio; return s.desk.open(studio.Studio(s.desk, s))
        if exe in ("Godot.exe", "blender.exe"): from devday import real; return s.desk.open(real.KINDS[exe](s.desk, s))
        raise ValueError(f"there is no program {name}")

    def opens(s, file, rest=""):
        """What Windows does with a program, a file or an address that is handed to it."""
        with LOCK:
            f = file.strip('"')
            if re.match(r"https?://", f): return s.browse(f)
            if f.lower().startswith("shell:"):
                to = {"downloads": "Downloads", "personal": "Documents", "desktop": "Desktop", "my pictures": "Pictures", "my video": "Videos", "my music": "Music"}.get(f[6:].lower())
                if to: s.desk.open(A.Explorer(s.desk, s, s.home / to)); return
                return False
            if re.match(r"(?i)spotify:", f): s.open_app("spotify"); return
            if re.match(r"(?i)vscode://file/", f): return s.edit(Path("/" + f[14:].lstrip("/")))
            exe = re.split(r"[\\/]", f)[-1].lower(); words = [x.strip('"') for x in re.findall(r'"[^"]*"|\S+', rest)]
            if exe in ("code.exe", "code", "code.cmd"):
                file_, line = None, None
                for x in words:
                    if x.startswith("-"): continue
                    m = re.fullmatch(r"(.+?)(?::(\d+))?(?::\d+)?", x); at = Path(m[1])
                    if at.is_dir(): file_ or s.code(at)
                    else: file_, line = at, m[2]
                if file_: s.edit(file_, line and int(line))
                elif not words: s.open_app("code")
                return
            if exe in ("chrome.exe",): urls = [x for x in words if not x.startswith("-")]; [s.browse(u) for u in urls] or s.open_app("chrome"); return
            if exe == "explorer.exe":
                m = re.search(r'/select,\s*"?([^"]+)', rest); to = Path(m[1]).parent if m else Path(words[0]) if words else s.home / "Documents"
                w = s.desk.open(A.Explorer(s.desk, s, to)); m and w.marked.append(Path(m[1])); return
            if exe == "notepad.exe" and words: s.desk.open(A.Notepad(s.desk, s, words[0])); return
            if exe in ("windowsterminal.exe", "wt.exe", "wt"): at = next((words[i + 1] for i, x in enumerate(words[:-1]) if x == "-d"), None); s.desk.open(A.Terminal(s.desk, s, at or s.home)); return
            if any(p.lower().endswith("/" + exe) or p.lower().endswith("\\" + exe) for p in s.desk.installed.values()): s.open_app(next(Path(p).name for p in s.desk.installed.values() if p.lower().endswith(exe)))
            elif Path(f).exists(): s.open_file(Path(f))
            else: return False

    def browse(s, url):
        c = s.at("chrome.exe")
        if c: c.new(url); s.desk.bring(c); c.moved()
        else: s.desk.open(A.Chrome(s.desk, s, (url,)))

    def code(s, folder):
        c = s.at("Code.exe")
        if c and c.folder == Path(folder): s.desk.bring(c); return c
        return s.desk.open(A.Code(s.desk, s, folder))

    def edit(s, file, line=None):
        file = Path(file); root = next((x for x in (s.home / "projects").iterdir() if file.is_relative_to(x)), None); c = s.at("Code.exe")
        if not c or c.folder and root and c.folder != root: c = s.desk.open(A.Code(s.desk, s, root))
        else: s.desk.bring(c)
        c.show(file, line); return c

    def open_file(s, f):
        if f.is_dir(): s.desk.open(A.Explorer(s.desk, s, f))
        elif f.suffix.lower() in (".txt", ".log"): s.desk.open(A.Notepad(s.desk, s, f))
        elif f.suffix.lower() in (".html", ".pdf"): s.browse(f"https://file.local{f}")
        elif f.suffix.lower() in (".gd", ".py", ".js", ".json", ".md", ".luau", ".lua", ".css", ".ts", ".tscn", ".csv", ".toml", ".cfg", ".yml"): s.edit(f)

    def place(s, name, ending):
        """Where a file goes that is saved under this name."""
        p = Path(name.strip()); p = p if p.is_absolute() else s.home / "Documents" / p; return p if p.suffix else p.with_suffix(ending)

    def bin(s, x):
        to = s.home / ".bin-of-files"; to.mkdir(exist_ok=True); shutil.move(str(x), str(to / f"{time.time_ns()}-{x.name}"))

    # ---- music
    def play(s, i, name=None): m = s.state["music"]; name = name or m["list"]; ts = m["lists"][name]; i %= len(ts); m.update(list=name, i=i, track=ts[i][0], artist=ts[i][1], playing=True); s.state["video"]["playing"] = False
    def play_song(s, t, a):
        m = s.state["music"]
        for n, ts in m["lists"].items():
            if [t, a] in ts: return s.play(ts.index([t, a]), n)
        m.update(track=t, artist=a, playing=True)
    def skip(s, by): m = s.state["music"]; s.play(m["i"] + by)
    def like(s): m = s.state["music"]; x = [m["track"], m["artist"]]; m["liked"].remove(x) if x in m["liked"] else m["liked"].append(x)
    def media(s, act):
        """What Windows' own controls for play and pause answer: see src/player.ps1."""
        m, v, act = s.state["music"], s.state["video"], act.split(":")[0]; vid = v["playing"] or act == "play" and v["url"] and not m["track"]
        now = lambda: dict(title=v["title"], by="YouTube", playing=v["playing"]) if v["playing"] or vid else dict(title=m["track"], by=m["artist"], playing=m["playing"]) if m["playing"] or s.at("Spotify.exe") else {}
        if act == "now": return dict(ok=True, **now())
        if act == "forget": return dict(ok=True)
        if not now(): return dict(ok=False, why="nothing is playing")
        was = now(); idle = False
        if act == "pause": idle = not was["playing"]; (v if v["playing"] else m).update(playing=False)
        elif act == "play": idle = was["playing"]; idle or (v if vid else m).update(playing=True)
        elif act in ("next", "previous"): s.skip(1 if act == "next" else -1)
        else: return dict(ok=False, why="that did not work")
        for x in s.desk.apps: isinstance(x, (A.Music, A.Chrome)) and x.moved()
        return dict(ok=True, idle=idle, **now())

    # ---- projects
    def kind(s, folder): return next((x["kind"] for x in s.person["projects"] if folder and s.home / "projects" / x["folder"] == Path(folder)), "")
    def test_command(s, folder): return "npm test" if (Path(folder or s.home) / "package.json").exists() else "python -m unittest -v"
    def run_command(s, folder, file=None): return "npm run dev" if (Path(folder or s.home) / "package.json").exists() else f"python {file.name if file and file.suffix == '.py' else 'app.py'}"
    def branch(s, folder):
        with contextlib.suppress(OSError): return (Path(folder) / ".git/HEAD").read_text().strip().removeprefix("ref: refs/heads/")
        return ""
    def serving(s, host):
        """The name of the page that a server he started shows, or nothing."""
        m = re.fullmatch(r"(?:localhost|127\.0\.0\.1):(\d+)", host)
        if not m: return ""
        try:
            with socket.create_connection(("127.0.0.1", int(m[1])), .3) as c_: c_.sendall(b"GET / HTTP/1.0\r\n\r\n"); got = c_.recv(65536).decode("utf-8", "replace")
            return (re.search(r"<title>(.*?)</title>", got) or [0, "Local server"])[1]
        except OSError: return ""

    # ---- what it is like now
    def git(s, root):
        env = s.env(); g = lambda *a: sh(["git", *a], root, env)[1].rstrip(); lines = lambda t: [x for x in t.splitlines() if x]
        if not (root / ".git").exists(): return None
        b = g("rev-parse", "--abbrev-ref", "HEAD").strip(); pushed = sh(["git", "log", "--format=%s", f"origin/{b}"], root, env)
        return dict(branch=b, branches=sorted(x.strip("* ").strip() for x in lines(g("branch"))), commits=lines(g("log", "--format=%s")), pushed=lines(pushed[1]) if not pushed[0] else [], changed=sorted(x[3:].strip('"') for x in lines(g("status", "--porcelain", "-uall"))), stashes=len(lines(g("stash", "list"))), tags=lines(g("tag")))

    def snap(s):
        """All that a check may look at, as plain words and numbers."""
        with LOCK:
            files, folders = {}, []
            for d in SHOWN:
                for at, dirs, names in os.walk(s.home / d):
                    dirs[:] = sorted(x for x in dirs if x not in LEFT); rel = Path(at).relative_to(s.home); folders += [str(rel / x) for x in dirs]
                    for n in names:
                        f = Path(at) / n; raw = f.read_bytes()
                        try: t = raw.decode("utf-8") if len(raw) < 100000 and b"\0" not in raw else None
                        except ValueError: t = None
                        files[str(rel / n)] = t if t is not None else f"<{len(raw)} bytes, {hashlib.sha1(raw).hexdigest()[:10]}>"
            real = {name: r.state() for name, r in list(s.real.items())}          # first of all: their titles say whether something is unsaved
            st, desk = copy.deepcopy({k: v for k, v in s.state.items() if k != "videos"}), s.desk; code, chrome = s.at("Code.exe"), s.at("chrome.exe"); short = lambda f: str(Path(f).relative_to(s.home)) if f and Path(f).is_relative_to(s.home) else str(f or "")
            for x in st["commands"]: x["folder"] = short(x["folder"]); x["out"] = x["out"][-3000:]
            for rows in st["agents"].values():
                for x in rows: x["folder"] = short(x["folder"])
            m = st["music"]; m.pop("lists", None); m.pop("i", None)
            out = dict(files=files, folders=sorted(folders), git={x["folder"]: s.git(s.home / "projects" / x["folder"]) for x in s.person["projects"] if (s.home / "projects" / x["folder"]).is_dir()}, windows=[dict(app=a.exe, title=a.say_title(), small=a.small) for a in desk.apps], front=desk.front.exe if desk.front else "",
                       editor=dict(folder=short(code.folder), open=[short(f) for f in code.files], active=short(code.at), line=code.files[code.at].count("\n", 0, code.caret.get(f"edit:{code.at}", (0, 0))[0]) + 1 if code.at else 0, unsaved=[short(f) for f in code.files if code.dirty(f)], text=code.files.get(code.at, ""), terminal=bool(code.panel and code.terms)) if code else {},
                       notepad=[dict(file=short(a.file), text=a.said, unsaved=a.said != a.kept) for a in desk.apps if isinstance(a, A.Notepad)], explorer=[dict(folder=short(a.folder), marked=[x.name for x in a.marked]) for a in desk.apps if isinstance(a, A.Explorer)],
                       browser=dict(tabs=[dict(title=chrome.page(t)[0], url=t["url"]) for t in chrome.tabs], active=chrome.tab["url"], scrolled=chrome.top) if chrome else {}, sound=dict(volume=round(100 * desk.volume), mute=desk.mute, mic_mute=desk.mic), clipboard=desk.pasted(), **st)
            out.update(real)
            if s.inner: out.update(s.inner())
            return out

    # ---- all of it kept, and put back
    def keep(s):
        """All of this PC in one piece of bytes."""
        with LOCK:
            for a in s.desk.apps: hasattr(a, "before_keep") and a.before_keep()
            now, shift = time.time(), int(os.environ.get("DEVDAY_SHIFT", 0))
            def then(m): m.mtime += shift * (m.mtime > now + 60); return m          # the disk goes by the clock of the whole machine, and his day by its own
            out = io.BytesIO()
            with tarfile.open(fileobj=out, mode="w") as t:
                for d in (*SHOWN, ".remotes", ".gitconfig", "AppData/Roaming/Code"): (s.home / d).exists() and t.add(s.home / d, d, filter=then)
            kept = [(type(a), {k: v for k, v in vars(a).items() if k not in ("desk", "world", "_tree", "owner", "terms", "tabs", "p", "hand_", "x", "wire", "lune") or k == "tabs" and isinstance(a, A.Chrome)}, [(str(x.folder), x.out, x.line, x.ran, bool(x.p)) for x in getattr(a, "terms", getattr(a, "tabs", ()) if isinstance(a, A.Terminal) else ())]) for a in s.desk.apps if not isinstance(a, A.Dialog)]
            return pickle.dumps(dict(files=out.getvalue(), state=s.state, apps=kept, front=s.desk.front.hwnd if s.desk.front else 0, sound=(s.desk.volume, s.desk.mute, s.desk.mic), clip=s.desk.clip, home=str(s.home), more={n: r.keep() for n, r in s.real.items()}))

    def restore(s, raw):
        d = pickle.loads(raw); assert d["home"] == str(s.home), "a kept PC belongs to its own folder"
        with LOCK:
            for a in s.desk.apps:
                for t in getattr(a, "terms", None) or (a.tabs if isinstance(a, A.Terminal) else ()): t.end()
            again = []; s.put_back(d["files"])
            s.state.clear(); s.state.update(d["state"]); desk = s.desk; desk.apps.clear(); desk.front = None; s.carried = None
            for kind, v, shells in d["apps"]:
                a = kind.__new__(kind); vars(a).update(v); a.desk, a.world, a._tree, a.owner = desk, s, None, None
                if not hasattr(kind, "after_restore"): a.pid = desk.program(a.exe)
                made = []
                for folder, out, line, ran, on in shells:
                    x = A.Shell(s, folder, a.moved); x.out, x.line, x.ran = out, line, ran; made.append(x)
                    if on and ran: again.append(x)          # a server that ran then runs again
                if kind is A.Terminal: a.tabs = made
                elif hasattr(kind, "PALETTE"): a.terms = made
                desk.apps.append(a); hasattr(a, "after_restore") and a.after_restore(d["more"])
                a.version += 1
            desk.front = next((a for a in desk.apps if a.hwnd == d["front"]), desk.apps[0] if desk.apps else None); desk.volume, desk.mute, desk.mic = d["sound"]; desk.clip = dict(d["clip"]); desk.turn += 1
            import itertools; top = max([a.hwnd for a in desk.apps], default=0x20000); now = next(desk.numbers); desk.numbers = itertools.count(max(now, top + 0x100), 0x100)
        for x in again: s.once_more(x)
        for a in desk.apps if again else (): a.version += 1          # a page of that server is there again
        if desk.front: desk.tell(3, desk.front.hwnd)

    def furnish(s, raw):
        """His folders and files, before a program of his starts: one that looks once where his documents are has to find them."""
        for d in (*SHOWN, "Pictures", "Music", "Videos"): (s.home / d).mkdir(exist_ok=True)
        s.put_back(pickle.loads(raw)["files"])

    def once_more(s, x):
        """Starts what was running in this terminal, without a trace of it in what he sees or in the list of commands."""
        line = x.ran[-1]["line"]; out, ran, n = x.out, x.ran, len(s.state["commands"]); x.ran = []; x.line = line; x.enter(); end = time.time() + 5
        while time.time() < end and x.p and not x.ran[-1]["out"]: time.sleep(.05)
        del s.state["commands"][n:]; x.ran = ran; x.out = out

    def put_back(s, raw):
        """The files as they were. What is the same stays untouched, and so does what a program keeps for itself: Godot goes on with its own folder."""
        with tarfile.open(fileobj=io.BytesIO(raw)) as t:
            want = {m.name: m for m in t.getmembers()}
            for d in (*SHOWN, ".remotes"):
                for at, dirs, names in os.walk(s.home / d, topdown=False):
                    rel = Path(at).relative_to(s.home)
                    if {*rel.parts} & (LEFT - {".git"}): continue
                    for n in names: (str(rel / n) in want) or os.unlink(Path(at) / n)
                    for n in dirs: p = Path(at) / n; n in LEFT - {".git"} or str(rel / n) in want or shutil.rmtree(p, ignore_errors=True)
            for m in want.values():
                p = s.home / m.name
                if m.isdir(): p.mkdir(parents=True, exist_ok=True); continue
                data = t.extractfile(m).read() if m.isfile() else None
                if data is None or not p.is_file() or p.read_bytes() != data: p.exists() and p.unlink(); p.parent.mkdir(parents=True, exist_ok=True); t.extract(m, s.home, filter="fully_trusted")

    # ---- his own hands
    def hand(s, step):
        """One thing that a person does himself at this PC. Raises when it cannot be done. The words of the writer (write.py) are these."""
        do, a = step["do"], step; path = lambda k="path": s.home / re.sub(r"(?i)^projects(?=/|$)", "projects", re.sub(r"^(?:~|/home/\w+)?/", "", a[k])); st = s.state
        def project(): return s.home / "projects" / (Path(a.get("project") or "").name or s.person["projects"][0]["folder"])
        def one(rows, id, what):
            r = next((x for x in rows if x.get("id") == id or x.get("n") == id), None)
            if r is None: raise ValueError(f"there is no {what} {id}")
            return r
        if do == "write_file": path().parent.mkdir(parents=True, exist_ok=True); path().write_text(a["text"], "utf-8", newline="\n")
        elif do == "replace_in_file":
            t = path().read_text("utf-8")
            if t.count(a["old"]) != 1 and not a.get("all"): raise ValueError(f"{a['old']!r} is in {a['path']} {t.count(a['old'])} times, not once")
            path().write_text(t.replace(a["old"], a["new"]), "utf-8", newline="\n")
        elif do == "delete_file":
            if not path().exists(): raise ValueError(f"no file {a['path']}")
            s.bin(path())
        elif do == "move_file": to = path("to"); to.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(path()), str(to))
        elif do == "make_folder": path().mkdir(parents=True)
        elif do == "git":
            code, out = sh(["git", *a["args"]], project(), s.env())
            if code: raise ValueError(f"git {' '.join(a['args'])}: {out[-300:]}")
        elif do == "run":
            t = s.at("WindowsTerminal.exe") or s.open_app("terminal", project()); t.shell.p and t.new(project()); s.desk.bring(t); sh_ = t.shell; sh_.folder = project(); n = len(st["commands"]); t.type(a["command"] + "\n"); end = time.time() + 20
            while time.time() < end and (len(st["commands"]) == n or st["commands"][-1]["code"] is None) and not (a.get("stays") and time.time() > end - 18): time.sleep(.05)
        elif do == "stop_running":
            for w in s.desk.apps:
                for t in getattr(w, "terms", None) or (w.tabs if isinstance(w, A.Terminal) else ()): t.p and t.stop()
            time.sleep(.3)
        elif do == "open_app": s.open_app(a["app"])
        elif do == "close_app":
            w = s.at(a["app"]) or next((x for x in s.desk.apps if a["app"].lower() in x.exe.lower() or a["app"].lower() in x.say_title().lower()), None)
            if not w: raise ValueError(f"{a['app']} is not open")
            s.desk.shut(w)
        elif do == "minimise": w = s.at(a["app"]); s.desk.minimise(w)
        elif do == "open_file" and path().suffix in (".tscn", ".blend") and path().exists(): s.open_app("godot" if path().suffix == ".tscn" else "blender")          # Windows opens them with the program they belong to
        elif do == "open_file": s.edit(path(), a.get("line")) if path().is_file() else s.opens(str(path())) if path().exists() else (_ for _ in ()).throw(ValueError(f"no file {a['path']}"))
        elif do == "open_url": s.browse(a["url"])
        elif do == "go_url": c = s.at("chrome.exe") or s.open_app("chrome"); c.go(a["url"]); s.desk.bring(c)
        elif do == "close_tab": c = s.at("chrome.exe"); c.shut_tab(next((t for t in c.tabs if a.get("url", c.tab["url"]) in t["url"]), c.tab)); c.moved()
        elif do == "browser_back": s.at("chrome.exe").travel("past", "on")
        elif do == "scroll": s.at("chrome.exe").scroll(a.get("by", .85))
        elif do == "music":
            m, x = st["music"], a["act"]
            if x in ("play", "pause"): m["playing"] = x == "play"
            elif x == "next": s.skip(1)
            elif x == "previous": s.skip(-1)
            elif x == "playlist": s.play(0, a["name"])
            elif x == "song": s.play_song(a["name"], a.get("artist") or next((b for ts in m["lists"].values() for t, b in ts if t == a["name"]), ""))
            elif x == "like": s.like()
            elif x in ("shuffle", "repeat"): m[x] = a.get("on", True)
            elif x == "volume": m["volume"] = a["to"]
            else: raise ValueError(f"music cannot {x}")
        elif do == "video": st["video"]["playing"] = a["playing"]
        elif do == "sound": s.desk.volume = a["volume"] / 100 if "volume" in a else s.desk.volume; s.desk.mute = a.get("mute", s.desk.mute)
        elif do == "send_mail": st["mail"]["sent"].append(dict(to=a["to"], subject=a.get("subject", ""), body=a["body"], of=a.get("reply_to")))
        elif do == "draft_mail": st["mail"]["drafts"].append(dict(to=a["to"], subject=a.get("subject", ""), body=a["body"], of=a.get("reply_to")))
        elif do == "mail": x = one(st["mail"]["inbox"], a["id"], "mail"); x.update({k: bool(a[k]) for k in ("unread", "starred", "archived", "deleted") if k in a})
        elif do == "open_mail": s.browse(f"https://mail.google.com/mail/u/0/#inbox/{one(st['mail']['inbox'], a['id'], 'mail')['id']}")
        elif do == "add_event": st["calendar"].append(dict(id=f"e{len(st['calendar']) + 100}", title=a["title"], day=a["day"], start=a["start"], end=a["end"]))
        elif do == "change_event": one(st["calendar"], a["id"], "event").update({k: a[k] for k in ("title", "day", "start", "end") if k in a})
        elif do == "delete_event": st["calendar"].remove(one(st["calendar"], a["id"], "event"))
        elif do == "github":
            r = st["github"][s.person["repo"]]
            if a["act"] == "new_issue": r["issues"].append(dict(n=max([x["n"] for x in r["issues"] + r["pulls"]], default=0) + 1, title=a["title"], body=a.get("body", ""), open=True, comments=[]))
            elif a["act"] == "comment": one(r["issues"] + r["pulls"], a["n"], "issue")["comments"].append(a["text"])
            elif a["act"] in ("close", "merge"): one(r["issues"] + r["pulls"], a["n"], "issue").update(open=False)
            else: raise ValueError(f"github cannot {a['act']}")
        elif do == "tell_agent":
            rows = st["agents"].setdefault(a["app"], [])
            if a.get("id"): one(rows, a["id"], "chat")["said"].append(dict(role="user", text=a["text"], at=time.time()))
            else: rows.insert(0, dict(id=f"{a['app']}-n{len(rows) + 1}", title=a["text"][:40], state="working", at=time.time(), folder=str(project()), said=[dict(role="user", text=a["text"], at=time.time())]))
        elif do == "stop_agent": one(st["agents"][a["app"]], a["id"], "chat")["state"] = "idle"
        elif do in ("timer", "stop_timer", "remember", "forget", "todo", "todo_done"): s.kept_inside(a)
        elif do == "clipboard": s.desk.copy(a["text"])
        elif do == "type": w = s.desk.front; w.type(a["text"])
        elif do == "save": w = s.desk.front; w.save(*([a["name"]] if a.get("name") else [])); w.moved()
        elif do in ("godot", "blender", "studio"):
            r = s.real.get(do)
            if not r: raise ValueError(f"{do} is not open")
            r.hand({k: v for k, v in a.items() if k != "do"})
        else: raise ValueError(f"nobody can {do} here")
        for x in s.desk.apps: x.moved()

    shadow = None
    def kept_inside(s, a):
        """Timers and notes are kept by the assistant and by no other program. Where none runs, as while a day is written, a plain list stands in; play.py puts the program's own there."""
        if s.shadow is None: s.shadow = dict(timers=[], remembered=[], todo=[]); s.inner = lambda: copy.deepcopy(s.shadow)
        x, do = s.shadow, a["do"]
        if do == "timer": x["timers"].append(dict(seconds=int(a["seconds"]), label=a.get("label", "")))
        elif do == "stop_timer": x["timers"][:] = [t for t in x["timers"] if a.get("label") and a["label"].lower() not in t["label"].lower()]
        elif do == "remember": x["remembered"].append(a["text"])
        elif do == "forget": x["remembered"][:] = [t for t in x["remembered"] if a["text"].lower() not in t.lower()]
        elif do == "todo": x["todo"].append(a["text"])
        elif do == "todo_done": x["todo"][:] = [t for t in x["todo"] if a["text"].lower() not in t.lower()]
