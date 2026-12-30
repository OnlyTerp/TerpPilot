"""A Studio that holds a whole place with broken scripts, for roblox_test.py and for measuring repairs. The code that TerpPilot sends runs in
studioworld.luau, the stand-in for Roblox, and Output gets the lines that Studio would write, with whole paths. No copy of Studio:
what it shows is that the loop reads, changes, plays and undoes the right thing."""
import json
import re
from pathlib import Path

import studiowish
from studiowish import literal

LAB = Path(__file__).resolve().parent
# What the rehearsal tells a model as advice. Studio says nothing of the kind
ADVICE = re.compile(r"is only the template|is changed in a LocalScript|nobody hears|has RequiresHandle|The Handle of|MoveTo does nothing|is deprecated|can't be tried out here|may not kick|instead of GetMouse|that a build may use|X\.service|of this build")


def world():
    """The stand-in, with errors as Studio writes them: the whole path of the script, and which side it was on."""
    text = studiowish.source("studioworld")
    for a, b in (("d.script = {side = where, name = d.props.Name}", "d.script = {side = where, name = path(x)}"),
                 ("chunk(get(x, 'Source'), d.props.Name, {script = x})", "chunk(get(x, 'Source'), path(x), {script = x})"),
                 ("ctx = {side = ctx.side, name = D(x).props.Name}", "ctx = {side = ctx.side, name = path(x)}"),
                 ("chunk(get(x, 'Source'), D(x).props.Name, {script = x})", "chunk(get(x, 'Source'), path(x), {script = x})"),
                 ("    local line = if text:find(where.name, 1, true) == 1 then text else `{where.name}: {text}`\n",
                  "    if text:find('^Infinite yield') then text ..= `\\nStack Begin\\nScript '{debug.info(3, 's')}', Line {debug.info(3, 'l')}\\nStack End` end\n    local line = `{where.side or 'server'}|{text}`\n"),
                 ("server = SERVER, errors = errors})()", "server = SERVER, errors = errors, heard = prints})()")):
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    return text


def launch(q, seconds=60):
    got = studiowish.launch(studiowish.world() + literal(q) + "\n" + world(), seconds)
    if got is None:
        return dict(bad="it never came to an end")
    try:
        return json.loads(got.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return dict(bad=(got.stderr or got.stdout).strip()[:400])


def output(errors):
    """Lines of Output, and what the logs of both sides hold."""
    lines, logs = [], dict(Client=[], Server=[])
    for e in errors:
        side, _, text = e.partition("|")
        if ADVICE.search(text):
            continue
        side = "Client" if side == "client" else "Server"
        text = re.sub(r"(?m)(^|')Player1\.", r"\1Players.Player1.", text)
        first, *frames = text.split("\n")
        at = re.match(r"([^:]+):(\d+): ", first)
        lines += [first + (f"  -  {side} - {at[1].split('.')[-1]}:{at[2]}" if at else f"  -  {side}"), *frames]
        logs[side].append(dict(message=first, messageType="MessageWarning" if first.startswith("Infinite yield") else "MessageError"))
    return lines, logs


def played(tree, texts, demand=None):
    """One demand in a world of its own, judged directly. For grading, not for the repair."""
    trees = [[x | dict(source=studiowish.guarded(texts[p])) if (p := at.get(x.get("id"))) in texts else x for x in tree] for at in [paths(tree)]]
    q = dict(name="x", trees=trees, writer=studiowish.source("studioput"), judge=studiowish.source("studiojudge"))
    if not demand:
        return launch(q | dict(mode="idle"))
    waits = sum(x.get("n") or 0 for x in demand.lines if x.get("act") == "wait")
    return launch(q | dict(mode="play", demand=demand.lines, limit=60 + waits + 14 * len(demand.lines)))


def paths(tree):
    """The full name of each script, by its number in the list."""
    where = {}
    for x in tree:
        if x["op"] == "new":
            where[x["id"]] = (where[x["up"]] if isinstance(x["up"], int) else ".".join(n for n, _ in x["up"])) + "." + x["name"]
    return {x["id"]: where[x["id"]] for x in tree if x["op"] == "new" and x["class"] in ("Script", "LocalScript", "ModuleScript")}


class Broken:
    """The official server's side of roblox.Connection."""

    def __init__(self, tree, texts, output="", name="Obby Rush"):
        self.tree, self.texts, self.output = tree, dict(texts), output
        self.instances = [dict(id="studio-1", name=name)]
        self.conf, self.stale = dict(command="cmd.exe", args=["/d", "/c", r"%LOCALAPPDATA%\Roblox\mcp.bat"]), False
        self.done, self.calls, self.plays, self.pending, self.playing, self.logs = [], [], [], [], False, None
        plain = {"list_roblox_studios": {}, "get_studio_state": {}, "get_console_output": {}, "start_stop_play": dict(is_start="boolean"), "execute_luau": dict(datamodel_type="string", code="string"),
                 "user_keyboard_input": dict(datamodel_type="string", actions="array"), "user_mouse_input": dict(datamodel_type="string", actions="array")}
        self.tools = {n: dict(name=n, inputSchema=dict(type="object", required=[*a, *(["studio_id"] if n != "list_roblox_studios" else [])], properties={k: dict(type=v) for k, v in a.items()} | dict(studio_id=dict(type="string")))) for n, a in plain.items()}

    def ready(self, check):
        check()
        return self

    def world(self, **q):
        got = launch(dict(mode="lab", lab=LAB.joinpath("studio_mend.luau").read_text("utf-8"), writer=studiowish.source("studioput"), tree=self.tree, texts=self.texts, done=self.done, **q))
        assert not got.get("bad"), got
        return got

    def test(self, start=None, live=None):
        got = self.world(guarded={p: studiowish.guarded(t) for p, t in self.texts.items()}, **(dict(start=start, live=live) if start else {}))
        lines, self.logs = output(got["errors"])
        self.output = "\n".join([*self.output.splitlines(), *(got["prints"] or []), *lines])
        self.plays.append(got)
        return got

    def ask(self, method, params, wait, check):
        check()
        name, args = params["name"], params["arguments"]
        self.calls.append(name)
        text = "done"
        if name == "list_roblox_studios":
            text = json.dumps(self.instances)
        elif name == "get_studio_state":
            text = json.dumps(dict(playState="Playing" if self.playing else "Edit", availableDataModels=["Client", "Server", "Edit"] if self.playing else ["Edit"]))
        elif name == "get_console_output":
            text = self.output
        elif name == "start_stop_play":
            assert self.playing != args["is_start"]
            self.playing, self.logs, self.pending = args["is_start"], None, []
        elif name == "execute_luau":
            code, model = args["code"], args["datamodel_type"]
            assert (model == "Edit") != self.playing
            if model == "Edit":
                got = self.world(edit=code)
                self.texts, self.done, text = {p: t for p, t in got["texts"].items()}, got["done"] or [], got["result"]
            elif "GetLogHistory" in code:
                if self.logs is None:
                    self.test()
                got = self.world(read=self.logs[model], code=code)
                self.output += "".join("\n" + p for p in got["prints"] or [])
                text = got["result"]
            elif '["act"]="start"' in code.splitlines()[0]:
                got = self.test(code, code.split("\n", 1)[1])
                self.pending = [f"TP:ask:{i}:{row}" for i, row in enumerate(got["asks"] or [], 1)] + [got.get("result") or "TP:lost"]
                text = "TP:started"
            elif model == "Client":
                text = self.pending.pop(0)
            else:
                text = "TP:OK"                  # values and hits that the check asked the server for: done in the one run above
        return dict(content=[dict(type="text", text=text)])
