"""What is on this port, and what has this file open? It names the program. Closing it is a step of its own: after a yes, the way its X does it.
By force only after another yes, and never Windows' own programs or TerpPilot."""
import os
import re
import threading
import time

from .windows import PC

WINDOWS = set("system registry csrss wininit winlogon lsass services smss dwm svchost explorer fontdrvhost sihost audiodg wudfhost spoolsv taskhostw".split()) | {"memory compression", "system idle process"}
HIS = {"notepad", "mspaint"}                    # they lie in Windows' folder, and still they are the user's own work
NICE = dict(winword="Word", excel="Excel", powerpnt="PowerPoint", code="VS Code", msedge="Edge", node="Node.js", acrord32="Acrobat Reader", acrobat="Acrobat", mspaint="Paint", soffice="LibreOffice")
WAIT, SETTLE, LOOK = 6, .7, 2                   # seconds: for it to close, before believing that it stays free, and for finding a file
PORT = r"port (?P<port>\d{1,5})"
FILE = r"(?:the file |my file |my |the )?(?P<file>(?:[a-z]:[\\/])?[^\"<>|?*:]{1,150}?(?:\.| dot )(?!com\b|org\b|net\b|io\b)[a-z][a-z0-9]{1,4})"
SITE = re.compile(r"(?i)[\w.-]+\.(?:de|uk|ai|dev|app|co|eu|fr|nl|tv|me|gg)|(?:node|next|vue|react|express|three)\.js")          # "who is using claude.ai", "what's using node.js"
HOLDS = r"(?:holding|using|locking|blocking)(?: on to| up)?"
POLITE = re.compile(r"(?i)^(?:(?:hey|ok|okay|please|so|terp ?pilot|can you|could you|tell me|check)[,\s]+)*|[\s,]*(?:please|thanks|thank you|right now|now)?[\s.!?]*$")
SAYS = [(re.compile(f"(?i){p}"), step) for p, step in (
    (rf"(?:what|who|which (?:program|app|process))(?:'s| is|s)? (?:(?:running|listening) on|on|{HOLDS}|taking) {PORT}", dict(act="look")),
    (rf"is (?:anything|something|any program) (?:(?:running|listening) )?(?:on|using) {PORT}", dict(act="look")),
    (rf"why (?:can't|can not|cannot|won't it let me) (?:i )?(?:delete|remove|move|rename) {FILE}", dict(act="look")),
    (rf"(?:what|who|which (?:program|app|process))(?:'s| is|s)? {HOLDS} {FILE}", dict(act="look")),
    (rf"(?:what|who|which (?:program|app|process)) has {FILE} open", dict(act="look")),
    (rf"(?:free(?: up)?|(?:close|kill|end|stop) (?:what|whatever|what ever)(?:'s| is|s)? (?:running )?(?:on|{HOLDS})) {PORT}", dict(act="close")),
    (rf"(?:close|kill|end|stop) (?:what|whatever|what ever)(?:'s| is|s)? {HOLDS} {FILE}", dict(act="close")),
    (rf"force {PORT} free", dict(act="close", force=True)),
    (rf"force {FILE} free", dict(act="close", force=True)))]


def listed(names):
    names = list(dict.fromkeys(names))
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def loose(name):
    """"My report dot docx" is how "My-Report.docx" is said."""
    return re.sub(r"[\W_]+", "", re.sub(r"(?i) dot (?=\w+$)", ".", name)).casefold()


class Program:
    """One that uses the port or the file."""

    def __init__(self, pc, pid, windows_own=False):
        self.pid, seen = pid, pc.who(pid) if pid else ("", 0, "")
        self.gone = seen is None
        self.exe, self.began, script = seen or ("", 0, "")
        stem = re.sub(r"(?i)\.exe$", "", re.split(r"[\\/]", self.exe)[-1]).casefold()
        root = os.environ.get("SystemRoot", r"C:\Windows").casefold().rstrip("\\") + "\\"
        self.name = NICE.get(stem) or stem[:1].upper() + stem[1:]
        self.name += f" ({script})" if script else ""
        self.why = ""                           # why it is not closed here
        if stem == "explorer":
            self.name, self.why = "File Explorer", "it is a part of Windows. If it is the preview of the file, click another file"
        elif pid <= 4 or stem in WINDOWS or self.exe.casefold().startswith(root) and stem not in HIS:
            self.name, self.why = f"Windows itself ({self.name or 'System'})", "Windows needs it"
        elif not self.exe:
            self.name, self.why = f"a program that Windows does not name (process {pid})", "I cannot see what it is"
        elif windows_own or pc.service(pid):
            self.why = "it runs as a service. You can stop it in Windows' Services"

    same = property(lambda self: (self.pid, self.began))


class Addon:
    DO, WHOLE = {"ports"}, True                 # WHOLE: a file's name needs its dot
    PROMPT = """
    {"do":"ports","act":"look","port":3000}            which program uses a port on this PC
    {"do":"ports","act":"look","file":"report.docx"}   which program has a file open, so that it cannot be deleted, moved or renamed. file: its name, or its full path if you know it
    {"do":"ports","act":"close","port":3000}           closes that program, or "file" as above. Only when the user asked to close or free it: a question is look. It asks for their yes itself. "force":true only when closing it was tried and the user now wants it forced
    End with done and no expect.
    """

    def __init__(self, host):
        self.host, self.pc, self.halt, self.tried = host, PC(), threading.Event(), {}

    def quick(self, text, window):
        if len(text) > 220:
            return None
        said = POLITE.sub("", text.replace("\u2019", "'"))
        for rule, step in SAYS:
            if m := rule.fullmatch(said):
                got = m.groupdict()
                if re.search(r"(?i) (?:on|in|from|about|and|with) ", got.get("file") or "") or SITE.fullmatch(got.get("file") or ""):
                    return None                 # "my comment about node.js" is no file, and the planner can tell
                return dict(step, do="ports", **({"port": int(got["port"]), **({} if step.get("force") else {"more": True})} if got.get("port") else {"file": got["file"]}))
        return None

    def told(self, step):
        on = f"port {step['port']}" if step.get("port") else os.path.basename(str(step.get("file") or "a file"))
        return f"Asked to free {on}" if step.get("act") == "close" else f"Looked who uses {on}"

    def stop(self):
        self.halt.set()

    # ---- which one ----------------------------------------------------------
    def serve(self, step, window):
        self.halt.clear()
        act = str(step.get("act") or "look")
        if act not in ("look", "close"):
            raise RuntimeError(f"ports cannot {act}")
        if step.get("port"):
            port = str(step["port"]).strip()
            if not port.isdecimal() or not 1 <= int(port) <= 65535:
                raise RuntimeError("a port is a number from 1 to 65535")
            what = Port(self.pc, int(port))
        elif step.get("file"):
            what = File(self.pc, self.find(str(step["file"])))
        else:
            raise RuntimeError("I need the number of the port or the name of the file")
        return self.free(what, step.get("force") is True) if act == "close" else self.look(what)

    def find(self, said):
        """The full path of the file he means."""
        said = said.strip().strip('"')
        if re.match(r"[\\/]{2}", said):          # asking for it would already sign in at the other PC
            raise RuntimeError("I can only look at files on this PC")
        if os.path.isabs(said):
            if os.path.isdir(said):
                raise RuntimeError(f"{os.path.basename(said) or said} is a folder. I can only say it for one file")
            if not os.path.isfile(said):
                raise RuntimeError(f"there is no file {said}")
            return os.path.normpath(said)
        exact, near, end, late = [], [], time.monotonic() + LOOK, False
        for top in self.pc.places():
            if re.match(r"[\\/]{2}", top):
                continue
            for folder, inside, files in os.walk(top):
                inside[:] = [d for d in inside if d[:1] not in ".$" and d != "node_modules"]
                exact += [os.path.join(folder, f) for f in files if f.casefold() == said.casefold()]
                near += [os.path.join(folder, f) for f in files if loose(f) == loose(said)]
                late = time.monotonic() > end or self.halt.is_set()
                if late:
                    break
            if late:
                break
        found = list(dict.fromkeys(exact or near))
        if len(found) > 1:                      # the one that is open is the one that makes trouble
            held = [p for p in found[:20] if self.pc.on_file(p)]
            if len(held) != 1:
                raise RuntimeError(f"there are {len(found)} files called {os.path.basename(found[0])}, in {listed(os.path.basename(os.path.dirname(p)) for p in found[:4])}. Say it with the whole path")
            found = held
        if not found:
            raise RuntimeError(f"I did not find {said} " + ("in the time I had" if late else "in Desktop, Documents or Downloads") + ". Say it with the whole path")
        return found[0]

    def look(self, what):
        those = what.programs()
        if not those:
            return what.nobody()
        text = f"{listed(p.name for p in those)} {what.uses(len({p.name for p in those}))}."
        kept = next((p.why for p in self.guarded(those)), "")
        return text + (f" I do not close it: {kept}." if kept else f' To close it, say "{what.order}".')

    def guarded(self, those):
        """Those of them that stay, with the reason."""
        ours = self.pc.ours()
        for p in those:
            if p.pid in ours:
                p.name, p.why = f"{p.name}, which belongs to TerpPilot or was started by it,", "that could end TerpPilot"
        return [p for p in those if p.why]

    # ---- closing it ---------------------------------------------------------
    def free(self, what, force):
        those = what.programs()
        if not those:
            return what.nobody()
        if kept := self.guarded(those):
            raise RuntimeError(f"{listed(p.name for p in kept)} {what.uses(len(kept))}. I do not close that: {kept[0].why}")
        names, now = listed(p.name for p in those), time.monotonic()
        if not (force and all(now - self.tried.get(p.same, -9999) < 600 for p in those)):       # force is only for one that was asked nicely before
            before = {p.pid: what.pick(self.pc.windows(p.pid)) for p in those}
            n = sum(map(len, before.values()))
            if not self.host.approve(f"Close {names}, which {what.uses(len(those))}", f"This closes {n} of its windows. " * (n > 1) + "If it asks about unsaved work, you answer that yourself"):
                return f"{names} was left open."
            self.still(what, those)
            shown = [(p, [x for x in self.pc.windows(p.pid) if x[0] in {h for h, _ in before[p.pid]}]) for p in those]         # none that he was not asked about
            for p, _ in shown:
                self.tried[p.same] = time.monotonic()
            if any(ws for _, ws in shown):
                if not any([self.pc.close(h) for _, ws in shown for h, _ in ws]):
                    raise RuntimeError(f"Windows does not let me close {names}. It may run as administrator")
                if self.waited(what, those):
                    return self.over(what, names)
            if self.halt.is_set():
                return f"I stopped waiting. {names} was asked to close, and nothing was forced."
            left = [p for p, ws in shown if ws and p.same in {x.same for x in what.programs()}]
            if left:                            # it may show "Save changes?" right now, so this is no moment for a question about force
                raise RuntimeError(f"I asked {names} to close, but it still {what.uses(1)}. Look whether it asks you about saving. If it hangs, say \"{what.push}\"")
            those = [p for p in what.programs() if p.same in {x.same for x in those}]
            if not those:
                return self.over(what, names)
            names = listed(p.name for p in those)
            why = "It has no window that could be closed. "
        else:
            why = "It was asked to close and did not. "
        if not self.host.approve(f"Force {names} to end", why + "Anything unsaved in it is lost"):
            return f"{names} was not forced, so it still {what.uses(1)}."
        self.still(what, those)
        for p in those:
            self.pc.end(*p.same)
        if not self.waited(what, those):
            raise RuntimeError(f"{names} still {what.uses(1)}")
        return self.over(what, names)

    def still(self, what, those):
        """The yes was about these. Time went by since: other ones need another yes."""
        if self.halt.is_set():
            raise RuntimeError("stopped, nothing was closed")
        if {p.same for p in what.programs()} != {p.same for p in those}:
            raise RuntimeError(f"meanwhile something else happened with {what.name}, so I closed nothing. Ask me again")

    def waited(self, what, those):
        """Did all of them let go of it?"""
        end, ids = time.monotonic() + WAIT, {p.same for p in those}
        while any(p.same in ids for p in what.programs()):
            if time.monotonic() > end or self.halt.wait(.15):
                return False
        return True

    def over(self, what, names):
        """Read again, a moment later: some programs are started again at once by another one."""
        self.halt.wait(SETTLE)
        if again := what.programs():
            raise RuntimeError(f"{names} let go of {what.name}, but {listed(p.name for p in again)} {what.uses(len(again))} now. Something may have started it again")
        return what.is_free(names)


class Port:
    def __init__(self, pc, port):
        self.pc, self.port, self.name = pc, port, f"port {port}"
        self.order, self.push = f"free port {port}", f"force port {port} free"

    def programs(self):
        return [p for pid in sorted(self.pc.on_port(self.port)) if not (p := Program(self.pc, pid)).gone]

    def uses(self, n):
        return f"use{'s' * (n == 1)} {self.name}"

    def pick(self, windows):
        return windows

    def nobody(self):
        return f"No program is using {self.name} on this PC."

    def is_free(self, names):
        return f"{names} let go of it. Port {self.port} is free now."


class File:
    def __init__(self, pc, path):
        self.pc, self.path, self.name = pc, path, os.path.basename(path)
        self.order, self.push = f"close whatever is holding {self.name}", f"force {self.name} free"

    def programs(self):
        return [p for pid, own in sorted(self.pc.on_file(self.path).items()) if not (p := Program(self.pc, pid, own)).gone]

    def uses(self, n):
        return f"{'has' if n == 1 else 'have'} {self.name} open"

    def pick(self, windows):
        """Only the window with this file in it, when its title says so. The other documents stay open."""
        either = "|".join(re.escape(x) for x in (self.name, os.path.splitext(self.name)[0]))
        return [x for x in windows if re.match(rf"(?i)[\s*\u25cf]*(?:{either})(?!\w)", x[1])] or windows

    def nobody(self):
        code = self.pc.deletable(self.path)
        if code == 32:
            return f"Something has {self.name} open, but Windows does not say which program. It may belong to another user or to Windows."
        if code == 5:
            return f"No program has {self.name} open. Windows says your account may not delete it."
        if code in (2, 3):
            return f"{self.name} is not there any more."
        return f"I found no program that has {self.name} open" + (", and nothing stops you from deleting it that I can see. Try it again." if not code else f". Windows gives error {code} for it.")

    def is_free(self, names):
        code = self.pc.deletable(self.path)
        if code == 0:
            return f"{names} let go of it. {self.name} is not in use any more."
        return f"{names} let go of it. " + self.nobody()
