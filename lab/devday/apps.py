"""The programs of a working day, as far as somebody at a desk can tell: files, an editor, terminals, a browser with its sites, music, notes. What they keep is real where a PC
keeps it as files (projects, git, what a command prints), and otherwise in World.state, so that a check reads what became of a request there and never asks TerpPilot.

Real programs stand in real.py (Godot, Blender) and studio.py (Roblox Studio's own protocol)."""
import contextlib, datetime, json, os, re, shlex, shutil, signal, subprocess, threading, time
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, unquote_plus, urlsplit
import windows
from devday.little import App, Node

N = Node
button = lambda name, do=None, **k: N("Button", name, do=do or (lambda: None), **k)
link = lambda name, url, do=None, **k: N("Hyperlink", name, url, do=do, **k)
text = lambda name, **k: N("Text", name, **k)
head = lambda name, level=2, **k: N("Text", name, level=level, **k)
box = lambda name, value, put, **k: N("Edit", name, value, put=put, **k)


# ---- files -----------------------------------------------------------------------------------------------------
class Dialog(App):
    """A box that asks something before the window behind it goes on. ways: what stands on its buttons, and what each does."""
    cls, full = "#32770", False
    def __init__(s, desk, owner, title, says, ways, field=None):
        super().__init__(desk, exe=owner.exe, title=title); s.owner, s.says, s.ways, s.field, s.box = owner, says, ways, field, (500, 300, 1200, 620); s.focus = "field" if field is not None else f"way:{next(iter(ways))}"
    def body(s):
        yield text(s.says)
        if s.field is not None: yield box("File name:", s.field, lambda v: setattr(s, "field", v), key="field", sends=lambda: s.end(next(iter(s.ways))))
        for name in s.ways: yield button(name, lambda name=name: s.end(name), key=f"way:{name}")
    def end(s, name): s.close(); s.ways[name](s.field) if s.ways[name] else None
    def combo(s, combo):
        if combo == "escape": s.close(); return
        return False


class Explorer(App):
    exe, cls = "explorer.exe", "CabinetWClass"
    def __init__(s, desk, world, folder): super().__init__(desk); s.world, s.folder, s.marked, s.name, s.past, s.sort = world, Path(folder), [], None, [], "name"
    def say_title(s): return f"{s.folder.name} - File Explorer"
    def items(s):
        try: every = [x for x in s.folder.iterdir() if not x.name.startswith(".")]
        except OSError: return []
        return sorted(every, key=lambda x: (not x.is_dir(), -x.stat().st_mtime if s.sort == "date" else x.name.lower()))
    def frame(s):
        yield N("ToolBar", "Commands", kids=[button("Back", s.back), button("Up", lambda: s.go(s.folder.parent)), box("Address Bar", str(s.folder), lambda v: s.go(Path(v)) if Path(v).is_dir() else False, key="address"), box("Search " + s.folder.name, "", lambda v: None, key="search")])
        yield N("ToolBar", "Actions", kids=[button("New folder", s.new), button("Cut", lambda: s.keep("cut")), button("Copy", lambda: s.keep("copy")), button("Paste", s.paste), button("Rename", s.rename, off=not s.marked), button("Delete", s.delete, off=not s.marked)])
    def body(s):
        kids = []
        for x in s.items():
            if s.name and s.name[0] == x: kids.append(box("Name", s.name[1], lambda v: s.name.__setitem__(1, v), key="rename", sends=s.renamed)); continue
            kids.append(N("ListItem", x.name, time.strftime("%d %b %H:%M", time.localtime(x.stat().st_mtime)), chosen=x in s.marked, key=f"file:{x.name}", do=lambda x=x: setattr(s, "marked", [x])))
        yield N("List", "Items View", kids=kids); yield text(f"{len(kids)} items")
    def go(s, to): s.past.append(s.folder); s.folder, s.marked, s.name, s.top = Path(to), [], None, 0; s.moved()
    def back(s):
        if s.past: s.folder = s.past.pop(); s.marked = []; s.moved()
    def pointed(s, n, kind, a):
        s.press(n)
        if kind == "double": s.opened()
    def opened(s):
        for x in s.marked[:1]: s.go(x) if x.is_dir() else s.world.open_file(x)
    def new(s):
        n = 1; at = s.folder / "New folder"
        while at.exists(): n += 1; at = s.folder / f"New folder ({n})"
        at.mkdir(); s.marked = [at]; s.rename()
    def rename(s):
        if s.marked: s.name = [s.marked[0], s.marked[0].name]; s.focus = "rename"; s.caret["rename"] = 0, len(s.marked[0].stem); s.moved()
    def renamed(s):
        old, new = s.name; s.name = None; to = old.parent / new.strip()
        if new.strip() and not to.exists(): old.rename(to); s.marked = [to]
        s.focus = ""; s.moved()
    def keep(s, how): s.world.carried = how, list(s.marked)
    def paste(s):
        how, them = s.world.carried or ("", [])
        for x in them:
            if x.exists(): (shutil.move if how == "cut" else shutil.copytree if x.is_dir() else shutil.copy2)(str(x), str(s.folder / x.name))
        s.moved()
    def delete(s):
        for x in s.marked: s.world.bin(x)
        s.marked = []; s.moved()
    def combo(s, combo):
        if combo == "enter" and s.name: return s.renamed()
        if s.name and combo != "escape": return False
        if combo == "escape": s.name = None; return
        do = {"enter": s.opened, "f2": s.rename, "delete": s.delete, "ctrl+c": lambda: s.keep("copy"), "ctrl+x": lambda: s.keep("cut"), "ctrl+v": s.paste, "ctrl+shift+n": s.new, "alt+left": s.back, "alt+up": lambda: s.go(s.folder.parent), "backspace": s.back, "ctrl+w": s.close,
              "ctrl+a": lambda: setattr(s, "marked", s.items()), "f5": lambda: None}.get(combo)
        return do() if do and not (s.cursor() and s.cursor().writes) else False


class Notepad(App):
    exe, cls = "notepad.exe", "Notepad"
    def __init__(s, desk, world, file=None):
        super().__init__(desk); s.world, s.file, s.said = world, file and Path(file), Path(file).read_text("utf-8", "replace") if file and Path(file).is_file() else ""; s.kept, s.undone, s.focus = s.said, [], "text"
    def say_title(s): return ("*" if s.said != s.kept else "") + (s.file.name if s.file else "Untitled") + " - Notepad"
    def frame(s): yield N("MenuBar", "Application", kids=[N("MenuItem", x, do=lambda: None) for x in ("File", "Edit", "View")])
    def body(s): yield N("Document", "Text editor", s.said, put=s.put, key="text", lines=True, high=700)
    def put(s, v): s.undone.append(s.said); s.said = v.replace("\r\n", "\n").replace("\r", "\n")
    def save(s, name=None):
        if name: s.file = s.world.place(name, ".txt")
        if not s.file: return s.save_as()
        s.file.parent.mkdir(parents=True, exist_ok=True); s.file.write_text(s.said, "utf-8"); s.kept = s.said; s.moved()
    def save_as(s): s.desk.open(Dialog(s.desk, s, "Save as", "Save this file in Documents", {"Save": lambda v: s.save(v), "Cancel": None}, s.file.name if s.file else ""))
    def close(s):
        if s.said != s.kept and s.said.strip(): return s.desk.open(Dialog(s.desk, s, "Notepad", f"Do you want to save changes to {s.file.name if s.file else 'Untitled'}?", {"Save": lambda _: (s.save(), s.said == s.kept and s.desk.shut(s)), "Don't save": lambda _: s.desk.shut(s), "Cancel": None}))
        s.desk.shut(s)
    def undo(s):
        if s.undone: s.said = s.undone.pop(); s.caret.clear()
    def combo(s, combo):
        do = {"ctrl+s": s.save, "ctrl+shift+s": s.save_as, "ctrl+z": s.undo, "alt+f4": s.close, "ctrl+w": s.close, "ctrl+n": lambda: s.desk.open(Notepad(s.desk, s.world))}.get(combo); return do() if do else False
    def menu(s, path):
        want = [re.sub(r"[.\u2026&]|\t.*", "", x).strip().lower() for x in path]; do = {"save": s.save, "save as": s.save_as, "exit": s.close, "close": s.close, "undo": s.undo, "new": lambda: s.desk.open(Notepad(s.desk, s.world))}.get(want[-1]); return do() if do else False


# ---- terminals -----------------------------------------------------------------------------------------------------
class Shell:
    """A real bash, one command after the other, in a folder of the made-up home."""
    def __init__(s, world, folder, tell=lambda: None):
        s.world, s.folder, s.tell, s.out, s.line, s.p, s.ran = world, Path(folder), tell, "", "", None, []; s.pid = 0
        with contextlib.suppress(KeyError, OSError): s.own = windows.subprocess.Popen.__mro__[1]([str(world.desk.exe("powershell.exe"))], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); s.pid = s.own.pid
    prompt = property(lambda s: "" if s.p else f"PS {('~/' + str(s.folder.relative_to(s.world.home))).removesuffix('/.') if s.folder.is_relative_to(s.world.home) else s.folder}> ")
    shown = property(lambda s: s.out[-12000:] + s.prompt + s.line)
    def feed(s, letters):
        for x in letters.replace("\r\n", "\n").replace("\r", "\n"):
            if x == "\n": s.enter()
            else: s.line += x
        s.tell()
    def enter(s):
        line, s.line = s.line, ""
        if s.p:                      # it goes to the program that runs
            s.out += line + "\n"
            try: s.p.stdin.write((line + "\n").encode()); s.p.stdin.flush()
            except OSError: pass
            return
        s.out += s.prompt + line + "\n"
        if not line.strip(): return
        s.ran.append(dict(line=line.strip(), folder=str(s.folder), code=None, out="")); row = s.ran[-1]; s.world.state["commands"].append(row)
        if line.strip() in ("clear", "cls"): s.out = ""; row["code"] = 0; return
        mark = f"--{os.getpid()}-{len(s.ran)}--"; line = re.sub(r"^\s*(?:py|python)(?=\s|$)", "python3", line)
        s.p = p = windows.subprocess.Popen.__mro__[1](["bash", "-c", f"{line}\necho; echo {mark} $? \"$PWD\""], cwd=s.folder, env=s.world.env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        def read():
            for raw in iter(lambda: os.read(p.stdout.fileno(), 65536), b""):
                t = raw.decode("utf-8", "replace")
                if mark in (whole := row["out"] + t):
                    t2, _, end = whole.partition(mark); row["out"] = t2.rstrip("\n") + "\n" * bool(t2.strip()); code, _, folder = end.strip().partition(" ")
                    s.out = s.out[:row.get("at", len(s.out))] + row["out"]; row["code"] = int(code or 1); s.folder = Path(folder.splitlines()[0]) if folder and Path(folder.splitlines()[0]).is_dir() else s.folder
                else: row.setdefault("at", len(s.out)); s.out += t; row["out"] += t
                s.tell()
            p.wait(); s.p = None
            if row["code"] is None: row["code"] = p.returncode
            row.pop("at", None); s.tell()
        threading.Thread(target=read, daemon=True).start()
    def stop(s):
        if s.p:
            try: os.killpg(s.p.pid, signal.SIGINT)
            except OSError: pass
            s.out += "^C\n"
        else: s.out += s.prompt + s.line + "^C\n"; s.line = ""
        s.tell()
    def end(s):
        if s.pid: s.own.kill(); s.own.wait(); s.pid = 0
        if s.p:
            try: os.killpg(s.p.pid, signal.SIGKILL)
            except OSError: pass


def in_shell(sh, name, held):
    """What a key does in a terminal. False: nothing."""
    combo = "+".join([*sorted(held), name])
    if combo in ("enter", "ctrl+m", "ctrl+j"): sh.feed("\n")
    elif combo == "backspace": sh.line = sh.line[:-1]; sh.tell()
    elif combo == "ctrl+c": sh.stop()
    elif combo in ("escape", "ctrl+u"): sh.line = ""; sh.tell()
    elif combo == "up": sh.line = next((r["line"] for r in sh.ran[::-1]), sh.line); sh.tell()
    elif combo == "ctrl+l": sh.out = ""; sh.tell()
    elif combo in ("ctrl+v", "shift+ctrl+v", "ctrl+shift+v"): sh.feed(sh.world.desk.pasted())
    else: return False


class Terminal(App):
    exe, cls = "WindowsTerminal.exe", "CASCADIA_HOSTING_WINDOW_CLASS"
    def __init__(s, desk, world, folder): super().__init__(desk); s.world, s.tabs, s.at = world, [], 0; s.new(folder)
    shell = property(lambda s: s.tabs[s.at])
    def new(s, folder=None): s.tabs.append(Shell(s.world, folder or s.world.home, s.moved)); s.at = len(s.tabs) - 1; s.focus = "term"
    def say_title(s): return f"{s.shell.folder.name}"
    def frame(s): yield N("Tab", "", kids=[N("TabItem", f"{t.folder.name}", chosen=i == s.at, key=f"tab{i}", do=lambda i=i: setattr(s, "at", i)) for i, t in enumerate(s.tabs)] + [button("New Tab", s.new)])
    def body(s):
        t = s.shell; yield N("Custom", "Terminal", t.shown, term=True, cls="TermControl", key="term", canfocus=True, high=800, lines=True)
    def span(s, n): i = len(s.shell.out + s.shell.prompt + s.shell.line) if len(s.shell.out) <= 12000 else len(s.shell.shown); return i, i
    def type(s, t): s.shell.feed(t)
    def letters(s, t): s.shell.feed(t)
    def key(s, name, held):
        s.desk.log(s, "key", "+".join([*held, name]))
        if held == {"ctrl", "shift"} and name == "t": s.new()
        elif held == {"ctrl", "shift"} and name == "w": s.shut_tab()
        elif held == {"alt"} and name == "f4": s.close()
        elif len(name) == 1 and not held - {"shift"}: s.shell.feed(name.upper() if held else name)
        elif name == "space": s.shell.feed(" ")
        else: in_shell(s.shell, name, held)
        s.moved()
    def shut_tab(s):
        s.shell.end(); s.tabs.pop(s.at); s.at = max(0, s.at - 1)
        if not s.tabs: s.desk.shut(s)
    def close(s): [t.end() for t in s.tabs]; s.desk.shut(s)


# ---- the editor --------------------------------------------------------------------------------------------------------
class Code(App):
    """VS Code with one folder open: the same names for its parts, the same shortcuts, real files and a real terminal."""
    exe, cls, web = "Code.exe", "Chrome_WidgetWin_1", True
    PALETTE = {"File: Save": "ctrl+s", "File: Save All": "ctrl+k s", "Terminal: Create New Terminal": "ctrl+shift+`", "View: Toggle Terminal": "ctrl+`", "Terminal: Kill the Active Terminal Instance": "kill", "View: Toggle Primary Side Bar Visibility": "ctrl+b", "Go to File...": "ctrl+p", "Go to Line/Column...": "ctrl+g",
               "View: Close Editor": "ctrl+w", "Search: Find in Files": "ctrl+shift+f", "Find": "ctrl+f", "Tasks: Run Test Task": "test", "Debug: Start Debugging": "f5", "Format Document": "none", "View: Split Editor": "none", "Undo": "ctrl+z"}
    MENUS = {"File": {"New Text File": "ctrl+n", "Open File...": "ctrl+p", "Save": "ctrl+s", "Save All": "ctrl+k s", "Close Editor": "ctrl+w"}, "Edit": {"Undo": "ctrl+z", "Find": "ctrl+f", "Replace": "ctrl+h", "Find in Files": "ctrl+shift+f"}, "Selection": {"Select All": "ctrl+a"}, "View": {"Command Palette...": "ctrl+shift+p", "Terminal": "ctrl+`"},
             "Go": {"Go to File...": "ctrl+p", "Go to Line/Column...": "ctrl+g"}, "Run": {"Start Debugging": "f5"}, "Terminal": {"New Terminal": "ctrl+shift+`", "Run Task...": "test"}, "Help": {"Show All Commands": "ctrl+shift+p"}}
    def __init__(s, desk, world, folder=None):
        super().__init__(desk); s.drop, s.instead = None, ""; s.world, s.folder, s.files, s.at, s.had, s.terms, s.panel, s.side, s.ask, s.found, s.problems = world, Path(folder) if folder else None, {}, None, {}, [], False, True, None, None, ""; s.line = 1
    def say_title(s): return " - ".join(filter(None, (("\u25cf " if s.at and s.dirty(s.at) else "") + s.at.name if s.at else "", s.folder.name if s.folder else "", "Visual Studio Code")))
    def url(s): return "vscode-file://vscode-app/c:/Users/me/AppData/Local/Programs/Microsoft%20VS%20Code/resources/app/out/vs/code/electron-browser/workbench/workbench.html"
    def dirty(s, f): return s.files[f] != s.disk(f)
    @staticmethod
    def disk(f):
        try: return f.read_text("utf-8")
        except (OSError, ValueError): return None
    def show(s, file, line=None):
        if isinstance(file, Node): return super().show(file)
        file = Path(file)
        if not file.is_file(): return
        if file not in s.files or not s.had.get(file) or s.files[file] == s.had[file][-1]: s.files[file] = s.disk(file) or ""; s.had[file] = []
        s.at, s.focus = file, f"edit:{file}"; line and s.to(line); s.moved()
    def to(s, line):
        rows = s.files[s.at].split("\n"); line = max(1, min(int(line), len(rows))); s.line = line; i = sum(len(r) + 1 for r in rows[:line - 1]); s.caret[f"edit:{s.at}"] = i, i; s.focus = f"edit:{s.at}"
    def fresh(s):
        """What another program wrote is read again, unless it has changes of his own."""
        for f, now in list(s.files.items()):
            d = s.disk(f)
            if d is None: continue
            if not s.had.get(f) and d != now: s.files[f] = d; s.version += 1
    def tree(s): s.fresh(); return super().tree()
    def body(s):
        yield N("MenuBar", "", kids=[N("MenuItem", x, do=lambda x=x: setattr(s, "drop", None if s.drop == x else x)) for x in s.MENUS])
        if s.drop: yield N("Menu", s.drop, kids=[N("MenuItem", x, key=f"menu:{x}", do=lambda k=k: s.does(k)) for x, k in s.MENUS[s.drop].items()])
        if s.ask:
            what, said, rows = s.ask; yield box({"file": "Search files by name (append : to go to line or @ to go to symbol)", "command": "Type the name of a command to run.", "line": "Type a line number to go to", "symbol": "Go to Symbol in Editor", "find": "Find", "replace": "Find", "search": "Search: Type Search Term and press Enter to search"}[what], said, s.asked, key="ask", sends=s.answered, open=True)
            yield N("List", "Results", kids=[N("ListItem", str(r[0]), key=f"row{i}", do=r[1], chosen=not i) for i, r in enumerate(rows())])
            if what == "replace": yield box("Replace", s.instead, lambda v: setattr(s, "instead", v), key="instead"); yield N("ToolBar", "Find", kids=[button("Replace (Enter)", lambda: s.replace(1)), button("Replace All (Ctrl+Alt+Enter)", s.replace), text(f"{s.files.get(s.at, '').lower().count(said.lower())} results" if said else "No results")])
        if s.side and s.folder:
            every = sorted(x for x in s.folder.rglob("*") if x.is_file() and not any(p.startswith((".", "node_modules", "__pycache__")) for p in x.relative_to(s.folder).parts))[:60]
            yield N("Tree", "Files Explorer", kids=[N("TreeItem", str(x.relative_to(s.folder)), key=f"tree:{x}", do=lambda x=x: s.show(x), chosen=x == s.at) for x in every])
        yield N("Tab", "Editor actions", kids=[N("TabItem", f.name + (", unsaved" if s.dirty(f) else ""), kids=[N("Group", str(f), kids=[text(f.name)])], cls="tab active selected" if f == s.at else "tab", chosen=f == s.at, key=f"tab:{f}", do=lambda f=f: s.show(f)) for f in s.files])
        if s.at: yield box(f"{s.at.name}, Editor Group 1", s.files[s.at], lambda v: s.wrote(s.at, v), key=f"edit:{s.at}", lines=True, cls="native-edit-context", high=420)
        if s.found: yield N("Tree", "Search Results", kids=[N("TreeItem", f"{f.relative_to(s.folder)}:{n}: {row.strip()[:120]}", key=f"hit{i}", do=lambda f=f, n=n: s.show(f, n)) for i, (f, n, row) in enumerate(s.found)])
        if s.panel and s.terms:
            t = s.terms[-1]; yield N("ToolBar", "Terminal actions", kids=[button("New Terminal", s.new_term), button("Kill Terminal", s.kill)])
            yield N("Edit", f"Terminal {len(s.terms)}, bash", t.shown, put=lambda v: False, term=True, cls="xterm-helper-textarea", key="term", lines=True, high=220)
        a = s.caret.get(f"edit:{s.at}", (0, 0))[0] if s.at else 0; now = s.files.get(s.at, "")[:a]
        yield N("StatusBar", "Status", kids=[button(x, key=f"status{i}") for i, x in enumerate(filter(None, (s.world.branch(s.folder) if s.folder else "", f"Ln {now.count(chr(10)) + 1}, Col {len(now.rpartition(chr(10))[2]) + 1}" if s.at else "", "Spaces: 4", "UTF-8")))])
    def wrote(s, f, v): s.had.setdefault(f, []).append(s.files[f]); s.files[f] = v.replace("\r\n", "\n")
    def save(s, f=None):
        f = f or s.at
        if f: f.write_text(s.files[f], "utf-8", newline="\n"); s.had[f] = []
    def new_term(s): s.terms.append(Shell(s.world, s.folder or s.world.home, s.moved)); s.panel, s.focus = True, "term"
    def toggle(s):
        if s.panel and s.terms: s.panel, s.focus = False, f"edit:{s.at}"
        elif s.terms: s.panel, s.focus = True, "term"
        else: s.new_term()
    def kill(s):
        if s.terms: s.terms.pop().end()
        s.panel = bool(s.terms); s.focus = "term" if s.panel else f"edit:{s.at}"
    def test(s): s.toggle() if not s.panel else None; s.terms[-1].feed(s.world.test_command(s.folder) + "\n")
    def span(s, n):
        if n.id == "term" and s.terms: return (len(s.terms[-1].shown),) * 2
        return super().span(n)
    def type(s, t):
        if s.focus == "term" and s.terms and s.panel: return s.terms[-1].feed(t)
        super().type(t)
    def key(s, name, held):
        if s.focus == "term" and s.terms and s.panel and not (held == {"ctrl"} and name in "`pwsbg") and not held >= {"ctrl", "shift"}:
            s.desk.log(s, "key", "+".join([*held, name]))
            if in_shell(s.terms[-1], name, held) is not False: return s.moved()
        super().key(name, held)
    def asks(s, what, said=""): s.ask = [what, said, s.rows]; s.focus = "ask"; s.caret["ask"] = (len(said),) * 2
    def asked(s, v):
        s.ask[1] = v
        if s.ask[0] in ("command", "line", "symbol", "file"): s.ask[0] = {">": "command", ":": "line", "@": "symbol"}.get(v[:1], "file")          # it is one box, and the first sign says what for
    def rows(s):
        what, said, _ = s.ask; want = said.lstrip(">:@").strip().lower()
        if what == "line" and s.at: return [(f"Go to line {want}" if want.isdigit() else "Type a line number to go to from 1 to " + str(s.files[s.at].count(chr(10)) + 1), lambda: s.answered())]
        if what == "symbol" and s.at:
            rows = [(n, m[1]) for n, r in enumerate(s.files[s.at].split("\n"), 1) if (m := re.match(r"\s*(?:export\s+)?(?:async\s+)?(?:default\s+)?(?:def|class|func|function|local function|const|var|let)\s+([\w.:]+)", r))]; return [(name, lambda n=n: (setattr(s, "ask", None), s.to(n))) for n, name in rows if want in name.lower()][:30]
        if what == "command": return [(n, lambda k=k: s.does(k)) for n, k in s.PALETTE.items() if all(w in n.lower() for w in want.split())][:12]
        if what == "file" and s.folder:
            name, _, line = want.partition(":"); every = [x for x in s.folder.rglob("*") if x.is_file() and ".git" not in x.parts and all(w in str(x.relative_to(s.folder)).lower() for w in name.split())]
            return [(x.name + "  " + str(x.relative_to(s.folder).parent), lambda x=x: (setattr(s, "ask", None), s.show(x, int(line) if line.isdigit() else None))) for x in sorted(every, key=lambda x: (not x.name.lower().startswith(name), len(x.name)))[:12]]
        return []
    def does(s, k): s.ask = s.drop = None; {"kill": s.kill, "test": s.test, "ctrl+k s": lambda: [s.save(f) for f in s.files]}.get(k, lambda: s.combo(k))()
    def answered(s):
        what, said, rows = s.ask
        if what in ("file", "command", "symbol"): r = s.rows(); r and r[0][1]()
        elif what == "line": s.ask = None; m = re.search(r"\d+", said); m and s.at and s.to(m[0])
        elif what in ("find", "replace"):
            i = s.files.get(s.at, "").lower().find(said.lower(), s.caret.get(f"edit:{s.at}", (0, 0))[1]); i = i if i >= 0 else s.files.get(s.at, "").lower().find(said.lower())
            if i >= 0: s.caret[f"edit:{s.at}"] = i, i + len(said)
        elif what == "search": s.search(said)
        s.moved()
    def replace(s, most=-1):
        """The box with two lines: the first one is looked for, no matter how large its letters are, as VS Code does."""
        what = s.ask and s.ask[1]
        if what and s.at: s.wrote(s.at, re.sub(re.escape(what), lambda m: s.instead, s.files[s.at], count=max(0, most), flags=re.I))
        s.moved()
    def search(s, said):
        s.ask, s.found = None, []
        for f in sorted(s.folder.rglob("*")) if s.folder else ():
            if f.is_file() and ".git" not in f.parts and f.stat().st_size < 200000: s.found += [(f, n, r) for n, r in enumerate(f.read_text("utf-8", "replace").split("\n"), 1) if said.lower() in r.lower()]
        s.world.state["searched"].append(said)
    def combo(s, combo):
        def undo():
            if s.at and s.had.get(s.at): s.files[s.at] = s.had[s.at].pop(); s.caret.pop(f"edit:{s.at}", None)
        def shut():
            if s.at:
                gone = s.at; s.files.pop(gone); s.had.pop(gone, None); s.at = next(reversed(s.files), None); s.focus = f"edit:{s.at}"
        do = {"ctrl+s": s.save, "ctrl+z": undo, "ctrl+`": s.toggle, "ctrl+shift+`": s.new_term, "ctrl+p": lambda: s.asks("file"), "ctrl+shift+p": lambda: s.asks("command", ">"), "f1": lambda: s.asks("command", ">"), "ctrl+g": lambda: s.asks("line", ":"), "ctrl+shift+o": lambda: s.asks("symbol", "@"), "ctrl+f": lambda: s.asks("find"), "ctrl+h": lambda: s.asks("replace"), "ctrl+alt+enter": s.replace, "ctrl+shift+f": lambda: s.asks("search"),
              "ctrl+w": shut, "ctrl+f4": shut, "ctrl+b": lambda: setattr(s, "side", not s.side), "f5": lambda: s.run(), "alt+f4": s.close, "none": lambda: None}.get(combo)
        if combo == "escape": s.ask = s.found = s.drop = None; s.focus = f"edit:{s.at}"; return
        return do() if do else False
    def run(s): s.toggle() if not s.panel else None; s.terms[-1].feed(s.world.run_command(s.folder, s.at) + "\n")
    def menu(s, path): return s.does({"save": "ctrl+s", "save all": "ctrl+k s", "new terminal": "ctrl+shift+`"}[path[-1].lower().strip(".")]) if path[-1].lower().strip(".") in ("save", "save all", "new terminal") else False
    def close(s): [t.end() for t in s.terms]; s.desk.shut(s)


# ---- music ------------------------------------------------------------------------------------------------------------
class Music(App):
    """Spotify: what plays is in World.state["music"]."""
    exe, cls, web = "Spotify.exe", "Chrome_WidgetWin_1", True
    def __init__(s, desk, world): super().__init__(desk); s.world, s.query, s.view = world, "", "home"
    m = property(lambda s: s.world.state["music"])
    def find(s, m):
        """What the search finds: the songs that share the most words with it, as a search does that forgives a word too many. What nobody has heard of is found as well, by somebody."""
        want = set(re.findall(r"\w+", s.query.lower())) - {"by", "the", "a", "of", "and", "from", "playlist", "song"}; near = lambda t, n: len(want & set(re.findall(r"\w+", f"{t[0]} {t[1]} {n}".lower()))) + 2 * (t[0].lower() in s.query.lower())
        got = sorted(((-near(t, n), t) for n, ts in m["lists"].items() for t in ts if 2 * near(t, n) >= len(want) > 0), key=lambda x: x[0]); return [t for _, t in got] or [[s.query.title(), "Various Artists"]] * bool(s.query)
    def say_title(s): return f"{s.m['artist']} - {s.m['track']}" if s.m["playing"] else "Spotify Premium"
    def url(s): return "https://xpui.app.spotify.com/index.html"
    def body(s):
        m, w = s.m, s.world
        yield N("ToolBar", "", kids=[button("Home", lambda: setattr(s, "view", "home")), box("What do you want to play?", s.query, lambda v: (setattr(s, "query", v), setattr(s, "view", "search"))[0], key="search", sends=lambda: setattr(s, "view", "search"))])
        yield head("Your Library"); yield N("List", "Your Library", kids=[N("ListItem", n, "Playlist", key=f"list:{n}", kids=[button(f"Play {n}", lambda n=n: w.play(0, n))], do=lambda n=n: setattr(s, "view", n)) for n in m["lists"]])
        if s.view == "search": rows, title = s.find(m), "Songs"
        else: rows, title = m["lists"].get(s.view, []), s.view
        yield head(title); yield N("List", title, kids=[N("ListItem", f"{t} {a}", key=f"song:{i}", kids=[button(f"Play {t} by {a}", lambda t=t, a=a: w.play_song(t, a)), text(a)], do=lambda t=t, a=a: w.play_song(t, a)) for i, (t, a) in enumerate(rows)])
        yield N("Group", "Now playing bar", kids=[text(f"Now playing: {m['track']} by {m['artist']}"), button("Remove from Liked Songs" if [m["track"], m["artist"]] in m["liked"] else "Add to Liked Songs", w.like), button("Disable shuffle" if m["shuffle"] else "Enable shuffle", lambda: m.update(shuffle=not m["shuffle"])),
                 button("Previous", lambda: w.skip(-1)), button("Pause" if m["playing"] else "Play", lambda: m.update(playing=not m["playing"]), key="playpause"), button("Next", lambda: w.skip(1)), button("Disable repeat" if m["repeat"] else "Enable repeat", lambda: m.update(repeat=not m["repeat"])),
                 N("Slider", "Change volume", str(m["volume"]), put=lambda v: m.update(volume=max(0, min(100, round(float(re.sub(r"[^\d.]", "", v) or 0))))))])
    def combo(s, combo):
        do = {"space": lambda: s.m.update(playing=not s.m["playing"]), "ctrl+right": lambda: s.world.skip(1), "ctrl+left": lambda: s.world.skip(-1), "ctrl+l": lambda: s.take("search"), "ctrl+k": lambda: s.take("search"), "alt+f4": s.close, "ctrl+up": lambda: s.m.update(volume=min(100, s.m["volume"] + 10)), "ctrl+down": lambda: s.m.update(volume=max(0, s.m["volume"] - 10))}.get(combo)
        if combo == "space" and s.cursor() and s.cursor().writes: return False
        return do() if do else False


def landed(url):
    """Where a site sends the short form of its address, as in a real browser: a program that knows a page by its address has to see the real one."""
    p = re.fullmatch(r"(?i)(?:https?://)?(?:www\.)?(gmail\.com|mail\.google\.com|calendar\.google\.com|google\.com|youtube\.com|github\.com|docs\.python\.org|docs\.godotengine\.org|open\.spotify\.com)(/[^#?]*)?([?#].*)?", url)
    if not p: return url
    host, path, rest = p[1].lower(), p[2] or "/", p[3] or ""
    if host in ("gmail.com", "mail.google.com"): return url if path.startswith("/mail/u/") and rest else "https://mail.google.com/mail/u/0/" + (rest if rest.startswith("#") else "#inbox" if rest in ("", "?tab=rm&ogbl") or not rest.startswith("?") else rest)
    if host == "calendar.google.com" and path.rstrip("/") in ("", "/calendar", "/calendar/u/0", "/calendar/r", "/calendar/u/0/r"): return "https://calendar.google.com/calendar/u/0/r/week"
    if path == "/" and not rest: path = {"docs.python.org": "/3/", "docs.godotengine.org": "/en/stable/"}.get(host, "/")
    return "https://" + ("www." if host in ("google.com", "youtube.com") else "") + host + path + rest


# ---- the browser --------------------------------------------------------------------------------------------------------------
class Chrome(App):
    exe, cls, web = "chrome.exe", "Chrome_WidgetWin_1", True
    def __init__(s, desk, world, urls=("https://www.google.com/",)):
        super().__init__(desk); s.world, s.tabs, s.at, s.bar, s.next, s.shut_ = world, [], 0, None, 0, []
        for u in urls: s.new(u)
        s.at = 0
    tab = property(lambda s: s.tabs[s.at])
    def new(s, url="chrome://newtab/"): url = landed(url); s.next += 1; s.tabs.append(dict(id=s.next, url=url, past=[], on=[], st={})); s.at, s.bar, s.top = len(s.tabs) - 1, None, 0; s.focus = "bar" if url.startswith("chrome:") else "page"; s.note(url)
    def note(s, url): url.startswith("http") and s.world.state["visited"].append(url)
    def go(s, url):
        url = url.strip()
        if not re.match(r"\w+://", url): url = "https://" + url if re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", url) else "https://www.google.com/search?q=" + quote_plus(url)
        url = landed(url); t = s.tab; t["past"].append(t["url"]); t["on"], t["url"], t["st"] = [], url, {}; s.bar, s.top, s.focus = None, 0, "page"; s.note(url); s.moved()
    def travel(s, a, b):
        t = s.tab
        if t[a]: t[b].append(t["url"]); t["url"] = t[a].pop(); t["st"] = {}; s.top = 0; s.moved()
    def page(s, t=None):
        from devday import sites
        t = t or s.tab; return sites.page(s, t)
    def say_title(s): return s.page()[0] + " - Google Chrome"
    def url(s): return s.tab["url"]
    def frame(s):
        yield N("Tab", "", cls="TabStrip", kids=[N("TabItem", s.page(t)[0], cls="Tab", chosen=i == s.at, key=f"tab{t['id']}", kids=[N("Button", "Close", cls="TabCloseButton", key=f"x{t['id']}", do=lambda t=t: s.shut_tab(t))], do=lambda t=t: s.pick(t)) for i, t in enumerate(s.tabs)])
        yield N("ToolBar", "", cls="ToolbarView", kids=[button("Back", lambda: s.travel("past", "on"), cls="BackForwardButton", off=not s.tab["past"]), button("Forward", lambda: s.travel("on", "past"), cls="BackForwardButton", off=not s.tab["on"]), button("Reload", lambda: s.moved(), cls="ReloadButton", about="Reload this page"),
                 box("Address and search bar", s.bar if s.bar is not None else s.tab["url"] if s.tab["url"].startswith("http") else "", lambda v: setattr(s, "bar", v), cls="OmniboxViewViews", key="bar", sends=lambda: s.go(s.bar or s.tab["url"])), button("New Tab", s.new, cls="NewTabButton")])
    def body(s): yield from s.page()[1]
    def page_name(s): return s.page()[0]
    def pick(s, t): s.at, s.bar, s.top, s.focus = s.tabs.index(t), None, 0, "page"
    def shut_tab(s, t=None):
        t = t or s.tab; i = s.tabs.index(t); s.shut_.append(t); s.tabs.remove(t); s.at = max(0, s.at - (i < s.at or s.at >= len(s.tabs))); s.bar = None
        if not s.tabs: s.tabs = [t]; s.at = 0; s.desk.shut(s)
    def combo(s, combo):
        def again():
            if s.shut_: s.tabs.append(s.shut_.pop()); s.at = len(s.tabs) - 1
        do = {"ctrl+t": s.new, "ctrl+w": s.shut_tab, "ctrl+f4": s.shut_tab, "ctrl+shift+t": again, "ctrl+l": lambda: (s.take("bar"), s.caret.__setitem__("bar", (0, len(s.tab["url"])))), "alt+d": lambda: s.take("bar"), "f6": lambda: s.take("bar"), "alt+left": lambda: s.travel("past", "on"), "alt+right": lambda: s.travel("on", "past"), "f5": lambda: None, "ctrl+r": lambda: None,
              "ctrl+tab": lambda: s.pick(s.tabs[(s.at + 1) % len(s.tabs)]), "ctrl+shift+tab": lambda: s.pick(s.tabs[(s.at - 1) % len(s.tabs)]), "alt+f4": s.close, "ctrl+f": lambda: False, **{f"ctrl+{i}": lambda i=i: s.pick(s.tabs[min(i - 1, len(s.tabs) - 1)]) for i in range(1, 9)}, "ctrl+9": lambda: s.pick(s.tabs[-1])}.get(combo)
        if combo in ("k", "space") and "youtube.com/watch" in s.tab["url"] and not (s.cursor() and s.cursor().writes): v = s.world.state["video"]; v["playing"] = not v["playing"]; return
        if combo == "escape" and s.focus == "bar": s.bar, s.focus = None, "page"; return
        return do() if do else False
    def close(s): s.desk.shut(s)
