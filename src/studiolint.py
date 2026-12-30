"""What can be seen in a Roblox place without running it: which script a line of Output means, what stands around it, and the slips
that need no model to find. A finding is a fact with its line. What it means for the error is not decided here."""
import difflib
import re
from dataclasses import dataclass, field

import studiowish
from studiowish import CLIENT_ONLY, SERVER_ONLY, SERVICES, api, tokens

OUTSIDE = SERVICES | set("""MarketplaceService DataStoreService HttpService TeleportService InsertService MessagingService MemoryStoreService AssetService BadgeService ContentProvider LogService TestService GroupService
PolicyService LocalizationService HapticService VRService Chat PhysicsService SocialService StarterPlayerScripts AvatarEditorService AnalyticsService ScriptContext Stats NetworkClient UserService TextService MaterialService""".split())
WORDS = set("and break do else elseif end false for function if in local nil not or repeat return then true until while continue type export".split())
GLOBAL = set("""game workspace script Vector3 Vector2 CFrame Color3 BrickColor UDim UDim2 NumberRange NumberSequence NumberSequenceKeypoint ColorSequence ColorSequenceKeypoint Enum TweenInfo Font PhysicalProperties Rect Ray Region3 Region3int16
RaycastParams OverlapParams PathWaypoint Random Instance DateTime Axes Faces Vector3int16 Vector2int16 task typeof time tick warn elapsedTime wait delay spawn print error assert pcall xpcall require select next pairs ipairs tostring tonumber type unpack
rawget rawset rawequal rawlen setmetatable getmetatable math string table coroutine os utf8 bit32 buffer vector debug shared _G _VERSION loadstring newproxy getfenv setfenv settings UserSettings plugin self stats collectgarbage gcinfo printidentity
SharedTable Content CatalogSearchParams FloatCurveKey RotationCurveKey DockWidgetPluginGuiInfo Secret File""".split())
HOMES = {"PlayerScripts": ("StarterPlayer", "StarterPlayerScripts"), "PlayerGui": ("StarterGui",), "Backpack": ("StarterPack",)}
COPY = {"StarterPlayer.StarterPlayerScripts": "PlayerScripts", "StarterGui": "PlayerGui", "StarterPack": "Backpack"}


@dataclass(eq=False)
class Node:
    name: str
    kind: str
    up: "Node | None" = None
    kids: list = field(default_factory=list)
    props: dict = field(default_factory=dict)
    source: str | None = None
    id: str = ""

    @property
    def path(self):
        names, x = [], self
        while x and x.kind != "DataModel":
            names.append(x.name)
            x = x.up
        return ".".join(reversed(names))

    def child(self, name):
        return next((k for k in self.kids if k.name == name), None)

    def under(self, path):
        return self.path == path or self.path.startswith(path + ".")

    @property
    def side(self):
        """Where Roblox runs it: server, client, both for a module, or "" when it never starts there."""
        if self.kind == "ModuleScript":
            return "both"
        client = self.kind == "LocalScript" or self.props.get("RunContext") == "Client"
        starts = (("StarterPlayer", "StarterGui", "StarterPack", "ReplicatedFirst") + (("ReplicatedStorage", "Workspace") if self.kind == "Script" else ())) if client else ("Workspace", "ServerScriptService", "StarterPack")
        if any(self.under(p) for p in starts) or self.tool:
            return "client" if client else "server"
        return ""

    @property
    def tool(self):
        x = self.up
        while x and x.kind != "Tool":
            x = x.up
        return x


@dataclass
class Place:
    top: Node
    all: list
    left: int = 0                               # things that were not listed

    @property
    def scripts(self):
        return [n for n in self.all if n.kind in ("Script", "LocalScript", "ModuleScript")]

    def at(self, *path):
        x = self.top
        for name in path:
            x = x and x.child(name)
        return x


def place(data):
    top = Node("game", "DataModel")
    made = []
    for up, name, kind, *props in data["nodes"]:
        above = made[up - 1] if up else top
        x = Node(name, kind, above, props=props[0] if props and isinstance(props[0], dict) else {})
        above.kids.append(x)
        made.append(x)
    for s in data["scripts"]:
        x = made[s["node"] - 1]
        x.source, x.id = s.get("source"), s["id"]
    return Place(top, made, data.get("left", 0))


def script(place, name):
    """The script in Edit that a path from Output means. While it runs, most client scripts are copies that stand somewhere else."""
    parts = name.removeprefix("game.").split(".")
    exact = [s for s in place.scripts if s.path == ".".join(parts)]
    if exact:
        return exact[0] if len(exact) == 1 else None
    if parts[0] == "Players" and len(parts) > 3 and parts[2] in HOMES:
        path = ".".join((*HOMES[parts[2]], *parts[3:]))
        if (found := [s for s in place.scripts if s.path == path]):
            return found[0] if len(found) == 1 else None
    for n in range(len(parts) - 1, 0, -1):      # a copy of something that is cloned: its last names are the same
        tail = "." + ".".join(parts[-n:])
        if found := [s for s in place.scripts if s.path.endswith(tail)]:
            return found[0] if len(found) == 1 else None
    return None


# ---- what a class has -----------------------------------------------------------------------
def members(kind):
    found, old = set(), {}
    while kind and (c := api()["classes"].get(kind)):
        found |= set(c["props"]) | set(c["calls"]) | set(c["events"])
        old |= {k: v for k, v in c["old"].items() if k not in old}
        kind = c.get("up")
    return found, old


def isa(kind, base):
    while kind:
        if kind == base:
            return True
        kind = (api()["classes"].get(kind) or {}).get("up")
    return False


def closest(name, names, least=.74):
    """The one name that this is a slip of, or nothing when there is none or more than one."""
    names = [n for n in dict.fromkeys(names) if n != name]
    same = [n for n in names if n.casefold() == name.casefold()]
    if len(same) == 1:
        return same[0]
    rows = sorted(((difflib.SequenceMatcher(None, name.casefold(), n.casefold()).ratio(), n) for n in names), reverse=True)[:2]
    if rows and rows[0][0] >= least and (len(rows) < 2 or rows[0][0] - rows[1][0] > .04):
        return rows[0][1]


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    text: str
    wrong: str = ""                             # the word that is a slip, and what it was meant to be: only when nothing else is near
    right: str = ""


class Reader:
    """One script, read from the top. Knows what a name stands for as long as that is plain to see."""

    def __init__(self, place, node, made):
        self.place, self.node, self.made = place, node, made
        self.seq = tokens(node.source or "")
        self.env, self.found, self.calls, self.links = {}, [], [], []
        self.client, self.last = node.side == "client", None
        self.read()

    def tok(self, i):
        return self.seq[i][0] if 0 <= i < len(self.seq) else ""

    def add(self, i, text, wrong="", right=""):
        f = Finding(self.node.path, self.seq[i][1], text, wrong, right or "")
        if f not in self.found:
            self.found.append(f)

    def child(self, x, name, i, sure, waits=False):
        """The child of that name, or a finding. `sure`: the script fails or waits for ever without it."""
        if x is None:
            return None
        if x == "player":
            return self.place.at(*HOMES[name]) if name in HOMES else None
        if hit := x.child(name):
            return hit
        have, old = members(x.kind)
        if not waits and name == "Parent":
            return x.up
        if not waits and (name in have or x.kind == "DataModel" and name in OUTSIDE | {"PlaceId", "GameId", "JobId"}):
            return None
        if not api()["classes"].get(x.kind) and x.kind != "DataModel":
            return None
        if name in self.made or self.place.left and x.path.startswith("Workspace") or x.path.startswith(("Players", "StarterPlayer.StarterCharacterScripts")):
            return None
        if not sure:
            return None
        if not waits and name in old:
            self.add(i, f"{name} of {x.kind} is old" + (f", today it is {old[name]}" if old[name] and old[name] != name else ""))
            return None
        kids = [k.name for k in x.kids]
        near = closest(name, kids if waits else kids + sorted(have))
        self.add(i, f"{x.path or 'game'} has no {name}. In it: {', '.join(dict.fromkeys(kids[:14])) or 'nothing'}" + (f". Closest: {near}" if near else "") + (". WaitForChild waits for ever" if waits else ""), name, near)
        return None

    def chain(self, i):
        """What the expression that starts here stands for: (node or None, class name or "", index behind it)."""
        t, x, cls = self.tok(i), None, ""
        j = i + 1
        if t == "game":
            x = self.place.top
        elif t == "workspace":
            x = self.place.at("Workspace")
        elif t == "script":
            x = self.node
        elif t in self.env:
            x, cls = self.env[t]
        elif t == "Instance" and self.tok(i + 1) == "." and self.tok(i + 2) == "new" and self.tok(i + 3) == "(":
            return None, self.tok(i + 4).strip("\"'"), self.close(i + 3)
        elif not re.fullmatch(r"[A-Za-z_]\w*", t):
            return None, "", j
        while True:
            if isinstance(x, Node):
                self.last = x
            t = self.tok(j)
            if t == "." and re.fullmatch(r"[A-Za-z_]\w*", self.tok(j + 1)):
                name = self.tok(j + 1)
                if x is not None and x != "player" and x.kind == "Players" and name == "LocalPlayer":
                    x, cls, j = "player" if self.client or self.node.kind == "ModuleScript" else None, "Player", j + 2
                    continue
                if x is None and cls and self.tok(j + 2) != "(":
                    self.known(cls, name, j + 1)
                if x == "player" and self.client and name in HOMES:
                    x, cls, j = self.child(x, name, j + 1, True), "", j + 2
                    continue
                x = self.child(x, name, j + 1, True)
                cls = ""
                j += 2
            elif t == "[" and self.tok(j + 1)[:1] in "\"'" and self.tok(j + 2) == "]":
                x, cls = self.child(x, self.tok(j + 1)[1:-1], j + 1, True), ""
                j += 3
            elif t == ":" and re.fullmatch(r"[A-Za-z_]\w*", self.tok(j + 1)) and self.tok(j + 2) in ("(", "{") or t == ":" and self.tok(j + 2)[:1] in ("'", '"') and self.tok(j + 2):
                call, end = self.tok(j + 1), self.close(j + 2) if self.tok(j + 2) in ("(", "{") else j + 3
                arg = self.tok(j + 3) if self.tok(j + 2) == "(" else self.tok(j + 2)
                plain = arg[:1] in ("'", '"') and self.tok(j + 4) != ".." and arg[1:-1] or ""         # not a name that is put together: "Coin" .. n
                self.calls.append((j + 1, i, call, x, cls, end))
                if call in ("GetService", "FindService") and x is self.place.top:
                    if plain and plain not in OUTSIDE:
                        near = closest(plain, OUTSIDE)
                        self.add(j + 3, f"there is no service {plain}" + (f". Closest: {near}" if near else ""), plain, near)
                    x, cls = self.place.at(plain), plain
                elif call == "WaitForChild" and plain:
                    x, cls = self.child(x, plain, j + 3, self.tok(j + 4) != ",", waits=True), ""
                elif call == "FindFirstChild" and plain:
                    deep = self.tok(j + 4) == "," and self.tok(j + 5) == "true"
                    if x not in (None, "player") and not deep and not x.child(plain) and plain not in self.made and x.kind != "DataModel" and not x.path.startswith("Players"):
                        near = closest(plain, [k.name for k in x.kids])
                        if near:
                            self.add(j + 3, f"{x.path} has no {plain}, so this gives nil. Closest: {near}", plain, near)
                    x, cls = (x.child(plain) if isinstance(x, Node) and not deep else None), ""
                elif call in ("FindFirstChildOfClass", "FindFirstChildWhichIsA", "IsA", "FindFirstAncestorOfClass", "FindFirstAncestorWhichIsA") and plain and plain not in api()["classes"] and plain not in OUTSIDE:
                    near = closest(plain, api()["classes"], .85)
                    if near:
                        self.add(j + 3, f"there is no class {plain}. Closest: {near}", plain, near)
                    x, cls = None, near or ""
                elif call == "Clone":
                    x, cls = None, x.kind if isinstance(x, Node) else cls
                else:
                    self.method(call, x, cls, j + 1)
                    x, cls = None, ""
                j = end
            else:
                break
        return x, x.kind if isinstance(x, Node) and not cls else cls, j

    def known(self, cls, name, i):
        """A property of something the script made itself."""
        have, old = members(cls)
        if have and name not in have and name not in old and name not in self.made:
            near = closest(name, have)
            if near:
                self.add(i, f"{cls} has no {name}. Closest: {near}", name, near)

    def method(self, call, x, cls, i):
        kind = x.kind if isinstance(x, Node) else cls
        have, old = members(kind) if kind else (set(), {})
        code = self.node.source
        if call in studiowish.methods() and (not have or call in have or x == "player") or re.search(rf"[.:]{call}\s*\(|\b{call}\s*=", re.sub(rf":{call}\s*\(", "", code)) and f"function" in code and re.search(rf"function\s+[\w.]*[.:]{call}\b|\b{call}\s*=\s*function", " ".join(s.source or "" for s in self.place.scripts)):
            return
        if re.search(rf"function\s+[\w.]*[.:]{call}\b|\b{call}\s*=\s*function", " ".join(s.source or "" for s in self.place.scripts)):
            return
        if call in old:
            self.add(i, f":{call}() is old" + (f", today it is {old[call]}" if old[call] and old[call] != call else " and gone"))
        elif have:
            near = closest(call, {m for m in have if m in studiowish.methods()} | set(have))
            self.add(i, f"{kind} has no method :{call}()" + (f". Closest: {near}" if near else ""), call, near)
        elif call not in studiowish.methods() and not any(call in c["old"] for c in api()["classes"].values()):
            near = closest(call, studiowish.methods(), .8)
            self.add(i, f"nothing in Roblox or in these scripts has a method :{call}()" + (f". Closest: {near}" if near else ""), call, near)

    def close(self, i):
        """The index behind the bracket that opens here."""
        pairs, depth = {"(": ")", "{": "}", "[": "]"}, 0
        want = pairs.get(self.tok(i))
        for j in range(i, len(self.seq)):
            t = self.tok(j)
            depth += (t == self.tok(i)) - (t == want)
            if not depth:
                return j + 1
        return len(self.seq)

    def read(self):
        seq, i, seen = self.seq, 0, set()
        while i < len(seq):
            t, before = seq[i][0], self.tok(i - 1)
            if t == "function":                 # what comes in under a name is no longer what was called so outside
                j = i + 1
                while j < len(seq) and self.tok(j) != "(":
                    j += 1
                for k in range(j, self.close(j)):
                    self.env.pop(self.tok(k), None)
                i = j
            elif t == "for":
                j = i + 1
                while j < len(seq) and self.tok(j) not in ("in", "=", "do"):
                    self.env.pop(self.tok(j), None)
                    j += 1
                i = j
            elif t == "local" and self.tok(i + 1) != "function" or before not in (".", ":") and re.fullmatch(r"[A-Za-z_]\w*", t) and t not in WORDS and self.tok(i + 1) == "=":
                j, names = i + (t == "local"), []
                while re.fullmatch(r"[A-Za-z_]\w*", self.tok(j)):
                    names.append(self.tok(j))
                    j += 1
                    if self.tok(j) == ":":      # a type
                        while self.tok(j) not in (",", "=") and j < len(seq) and seq[j][1] == seq[j - 1][1]:
                            j += 1
                    if self.tok(j) != ",":
                        break
                    j += 1
                if self.tok(j) != "=":
                    for n in names:
                        self.env.pop(n, None)
                    i = max(j, i + 1)
                    continue
                j += 1
                for n in names:
                    x, cls, end = self.chain(j)
                    seen.add(j)
                    while end < len(seq) and self.tok(end) != "," and seq[end][1] == seq[end - 1][1] and self.tok(end) not in ("local", "function", ";"):
                        end, x, cls = (self.close(end) if self.tok(end) in "({[" else end + 1), None, ""      # more than a plain chain: a sum, an `or`
                    old = self.env.get(n)
                    if x is None and not cls or old and t != "local" and old != (x, cls):
                        self.env.pop(n, None)
                    else:
                        self.env[n] = x, cls
                    if self.tok(end) != ",":
                        break
                    j = end + 1
                i += 1 + (t == "local")
                while i < len(seq) and self.tok(i) != "=":
                    i += 1
                i += 1
                if i in seen and self.tok(i) not in ("function", "{"):
                    i += 1
            elif t == "Enum" and self.tok(i + 1) == "." and self.tok(i + 3) == "." and before != ".":
                kinds, kind, item = api()["enums"], self.tok(i + 2), self.tok(i + 4)
                if kind in kinds and item not in kinds[kind] and re.fullmatch(r"[A-Z]\w*", item) and item != "GetEnumItems":
                    near = closest(item, kinds[kind])
                    self.add(i + 4, f"Enum.{kind} has no {item}" + (f". Closest: {near}" if near else ""), item, near)
                i += 5
            elif before not in (".", ":") and (t in self.env or t in ("game", "workspace", "script")):
                if i not in seen:
                    self.chain(i)
                i += 1
            elif t == ":" and before == ")" and re.fullmatch(r"[A-Za-z_]\w*", self.tok(i + 1)) and self.tok(i + 2) == "(":
                self.method(self.tok(i + 1), None, "", i + 1)
                self.calls.append((i + 1, i, self.tok(i + 1), None, "", self.close(i + 2)))
                i += 2
            elif t == ":" and re.fullmatch(r"[A-Za-z_]\w*", self.tok(i + 1)) and self.tok(i + 2) == "(" and re.fullmatch(r"[A-Za-z_]\w*", before) and self.tok(i - 2) in (".", ":") or t == ":" and re.fullmatch(r"[A-Za-z_]\w*", before) and before not in self.env and before not in ("game", "workspace", "script") and self.tok(i + 2) == "(":
                if (i + 1) not in {c[0] for c in self.calls}:
                    self.method(self.tok(i + 1), None, "", i + 1)
                    self.calls.append((i + 1, i - 1, self.tok(i + 1), None, "", self.close(i + 2)))
                i += 2
            else:
                i += 1
        self.names()
        self.events()

    def names(self):
        """Words that nothing in the script defines."""
        have = set(GLOBAL)
        for i, (t, _) in enumerate(self.seq):
            if t == "local" or t == "for":
                j = i + 1 + (self.tok(i + 1) == "function")
                while re.fullmatch(r"[A-Za-z_]\w*", self.tok(j)):
                    have.add(self.tok(j))
                    j += 1
                    while self.tok(j) and self.tok(j) not in (",", "=", "in") and self.tok(j - 1) != self.tok(j) and self.seq[j][1] == self.seq[j - 1][1] and self.tok(j) in (":", "<") + tuple(have):
                        j += 1
                    if self.tok(j) != ",":
                        break
                    j += 1
            elif t == "function":
                if self.tok(i + 1) != "(":
                    have.add(self.tok(i + 1))
                j = i + 1
                while j < len(self.seq) and self.tok(j) != "(":
                    j += 1
                have |= {self.tok(k) for k in range(j, self.close(j)) if self.tok(k - 1) in ("(", ",")}
            elif self.tok(i + 1) == "=" and self.tok(i - 1) not in (".", ":") and re.fullmatch(r"[A-Za-z_]\w*", t):
                have.add(t)
        own = have - GLOBAL
        for i, (t, _) in enumerate(self.seq):
            if re.fullmatch(r"[A-Za-z_]\w*", t) and t not in have and t not in WORDS and self.tok(i - 1) not in (".", ":", "::") and self.tok(i + 1) != "=" and not (self.tok(i + 1) == ":" and self.tok(i + 2) not in studiowish.methods()):
                near = closest(t, own | GLOBAL)
                self.add(i, f"{t} is defined nowhere in this script" + (f". Closest: {near}" if near else ""), t, near)

    def events(self):
        """Which remote is fired or heard here, what is connected twice, and what never gets its turn."""
        seq = self.seq
        depth, opened, handlers = 0, [], []     # handlers: (from, to, first line, params)
        loops = [i for i, (t, _) in enumerate(seq) if t == "while" and self.tok(i + 1) == "true"]
        level = []
        for i, (t, _) in enumerate(seq):
            level.append(depth)
            if t in ("function", "do", "repeat") or t in ("if",) and self.tok(i - 1) not in ("=", "(", ",", "return", "else", "..", "+", "-", "*", "/", "and", "or", "{", "then"):
                depth += 1
            elif t in ("if",) and self.tok(i - 1) in ("else", "then"):
                depth += 1
            elif t in ("end", "until"):
                depth = max(0, depth - 1)
        spots = {}
        for i, (t, line) in enumerate(seq):
            if t in ("Connect", "Once") and self.tok(i - 1) == ":" and self.tok(i + 1) == "(":
                k = i - 2
                while k > 0 and (self.tok(k) in (".", ":", ")", "(", "]", "[") or self.tok(k)[:1] in "\"'" or self.tok(k - 1) in (".", ":")) or self.tok(k - 1) in (".", ":") and k > 0:
                    k -= 1
                    if seq[k][1] != line:
                        k += 1
                        break
                what = "".join(self.tok(n) for n in range(k, i - 1))
                end = self.close(i + 1)
                params = []
                if self.tok(i + 2) == "function":
                    params = [self.tok(n) for n in range(i + 3, self.close(i + 3)) if re.fullmatch(r"[A-Za-z_]\w*", self.tok(n)) and self.tok(n - 1) in ("(", ",")]
                body = "".join(self.tok(n) for n in range(i + 2, end))
                if (what, body) in spots and what:
                    self.add(i, f"{what} is connected a second time with the same function, first in line {spots[what, body]}, so it runs twice each time")
                spots.setdefault((what, body), line)
                for a, b, first, theirs in handlers:
                    if a < i < b and self.tok(k) not in theirs and not any(self.tok(n) == "local" and self.tok(n + 1) == self.tok(k) for n in range(a, i)):
                        self.add(i, f"{what} is connected again each time the function connected in line {first} runs, and never let go")
                if level[i] == 0 and (w := next((n for n in range(i) if level[n] == 0 and seq[n][0] == "wait" and self.tok(n - 1) == "." and self.tok(n + 1) == "(" and re.fullmatch(r"\d+(?:\.\d+)?", self.tok(n + 2)) and float(self.tok(n + 2)) >= 1), None)) is not None:
                    self.add(i, f"line {line} connects {what} only after the wait of {self.tok(w + 2)} seconds in line {seq[w][1]}. What happens before that is missed")
                handlers.append((i + 1, end, line, params))
                self.links.append((i, what, params, line))
                for w in loops:
                    if w < i and level[w] == 0 and level[i] == 0 and "spawn" not in (self.tok(w - 3), self.tok(w - 4)):
                        self.add(i, f"line {line} is never reached: the loop in line {seq[w][1]} does not end")
        if self.node.side in ("server", "client"):
            wrong = CLIENT_ONLY - {"CurrentCamera"} if self.node.side == "server" else SERVER_ONLY
            for i, (t, _) in enumerate(seq):
                if t.strip("\"'") in wrong and (self.tok(i - 1) in (".", ":") or t[0] in "\"'" and self.tok(i - 2) in ("GetService",)):
                    self.add(i, f"{t.strip(chr(34) + chr(39))} does not work in a {self.node.kind}, which runs on the {self.node.side}")


def made(place):
    """Names of things that scripts make while the game runs."""
    names = {"leaderstats", "HumanoidRootPart", "Humanoid", "Head", "Handle"}
    for s in place.scripts:
        code = s.source or ""
        names |= set(re.findall(r"""\bName\s*=\s*["']([^"'\n]+)["']""", code)) | set(re.findall(r"""Instance\.new\(\s*["'](\w+)["']""", code))
        names |= {m for m in re.findall(r"""["'](\w[\w ]*)["']\s*[,})]""", code) if re.search(r"Instance\.new|\.Name\s*=", code) and not re.search(rf"""(?:WaitForChild|FindFirstChild|GetService)\(\s*["']{re.escape(m)}["']""", code)}
    return names


def findings(place, scripts=None):
    """Everything that stands out in these scripts, and in how they talk to each other."""
    names, out, fired, heard = made(place), [], {}, {}
    for s in place.scripts:
        if s.source is None:
            continue
        try:
            r = Reader(place, s, names)
        except (IndexError, RecursionError):    # half a script: Output says where it breaks off
            continue
        out += r.found
        if s.kind != "ModuleScript" and not s.side and s.source.strip():
            out.append(Finding(s.path, 1, f"a {s.kind} does not run in {s.path.split('.')[0]}"))
        if s.kind == "ModuleScript" and not re.search(r"(?m)^return\b", s.source):
            out.append(Finding(s.path, max(1, s.source.count("\n")), "this module returns nothing at its end, so require fails"))
        for at, start, call, x, cls, end in r.calls:
            if call in ("FireServer", "FireClient", "FireAllClients", "InvokeServer"):
                n = args(r, at + 1)
                fired.setdefault((name(r, start, at, x), "Server" if call.endswith("Server") else "Client"), []).append((s, r.seq[at][1], n))
        for i, what, params, line in r.links:
            if m := re.search(r"(?:^|[.:])On(Server|Client)Event$", what):
                r.last = None
                r.chain(start_of(r, i))
                key = r.last.path if r.last and r.last.kind.endswith("RemoteEvent") else what.rsplit(".", 1)[0]
                heard.setdefault((key, m[1]), []).append((s, line, params))
        for m in re.finditer(r"([\w.]+)\.On(Server|Client)Invoke\s*=", s.source):
            heard.setdefault((m[1], m[2]), []).append((s, s.source[:m.start()].count("\n") + 1, None))
    for key, rows in fired.items():
        if not match(key, heard):
            others = [k[0].split(".")[-1] for k in heard if k[1] == key[1]]
            out.append(Finding(rows[0][0].path, rows[0][1], f"{key[0]} is fired here, but no script listens to On{key[1]}Event of it" + (f". Listened to: {', '.join(dict.fromkeys(others))}" if others else "")))
        elif key[1] == "Server":
            for s, line, params in match(key, heard):
                for t, at, n in rows:
                    if params is not None and n is not None and params and len(params) == n and n and not re.search(r"(?i)^(?:pl|who|sender|user|_)", params[0]):
                        out.append(Finding(s.path, line, f"the first value that OnServerEvent gives is always the player. {t.name} line {at} sends {n}, so here {n + 1} come in"))
    for key, rows in heard.items():
        if not match(key, fired):
            others = [k[0].split(".")[-1] for k in fired if k[1] == key[1]]
            out.append(Finding(rows[0][0].path, rows[0][1], f"this waits for {key[0].split('.')[-1]}, but no script fires it to the {key[1].lower()}" + (f". Fired: {', '.join(dict.fromkeys(others))}" if others else "")))
    paths = {s.path for s in scripts} if scripts else None
    return [f for f in dict.fromkeys(out) if not paths or f.path in paths]


def start_of(r, i):
    """Where the chain begins whose :Connect stands at i."""
    k = i - 2
    while k > 0 and (r.tok(k - 1) in (".", ":") or r.tok(k) in (".", ":", ")", "(") or r.tok(k)[:1] in "\"'" and r.tok(k)):
        k -= 1
    return k


def name(r, start, at, x):
    if isinstance(x, Node):
        return x.path
    k = at - 2
    return r.tok(k) if re.fullmatch(r"\w+", r.tok(k)) else r.tok(start)


def match(key, rows):
    """By its path where both sides show it, by its last name otherwise."""
    last = key[0].split(".")[-1].casefold()
    return next((v for k, v in rows.items() if k == key), None) or next((v for k, v in rows.items() if k[1] == key[1] and k[0].split(".")[-1].casefold() == last), None)


def args(r, i):
    """How many values the call that opens at i hands over, or nothing when that can't be counted."""
    end, depth, n = r.close(i) - 1, 0, 1
    if end <= i + 1:
        return 0
    for k in range(i + 1, end):
        t = r.tok(k)
        depth += (t in "({[") - (t in ")}]")
        if t == "," and not depth:
            n += 1
        if t in ("...", "unpack"):
            return None
    return n


# ---- for the reader ---------------------------------------------------------------------------
def numbered(source):
    return "\n".join(f"{n:3} {line}" for n, line in enumerate(source.splitlines(), 1))


def outline(place, words, most=140):
    """What stands in the place, as far as the scripts and he talk about it, one line each."""
    keep, words = set(), {w.casefold() for w in words}
    things = [n for n in place.all if n.kind not in ("Script", "LocalScript", "ModuleScript", "Terrain", "Camera", "Motor6D", "Weld", "WeldConstraint", "SpecialMesh", "Decal", "UICorner", "UIStroke", "UIPadding")]
    small = len(things) <= most
    for n in things:
        if small or n.name.casefold() in words or n.up.name.casefold() in words and len(n.up.kids) < 40:
            x = n
            while x and x.kind != "DataModel":
                keep.add(x)
                x = x.up
    rows, count = [], 0

    def walk(x, depth):
        nonlocal count
        for k in x.kids:
            if k not in keep or count >= most or not depth and not any(c in keep for c in k.kids):
                continue
            count += 1
            facts = ", ".join(f"{a} {str(v).lower() if isinstance(v, bool) else v}" for a, v in k.props.items() if not (a, v) in DULL)
            rows.append("  " * depth + f"{k.name} ({k.kind}" + (f": {facts}" if facts else "") + ")")
            walk(k, depth + 1)

    walk(place.top, 0)
    return "\n".join(rows)


DULL = {("CanTouch", True), ("Transparency", 0), ("Enabled", True), ("Visible", True), ("Active", True), ("RequiresHandle", True), ("HoldDuration", 0), ("Looped", False), ("Volume", .5), ("RunContext", "Legacy")}


def related(place, first, words, most=60000):
    """The scripts that have to do with it, the one with the error first: who requires it, what it requires, who shares a remote or a thing with it."""
    first = [s for s in first if s and s.source is not None]
    shared = {n.name for n in place.all if n.kind in ("RemoteEvent", "RemoteFunction", "BindableEvent", "BindableFunction", "ModuleScript")}
    said = " ".join(s.source for s in first)
    links = {n for n in shared if re.search(rf"\b{re.escape(n)}\b", said)} | {s.name for s in first if s.kind == "ModuleScript"}
    things = {n.name for n in place.all if n.kind not in ("Folder",) and re.search(rf"\b{re.escape(n.name)}\b", said)} - links

    def weight(s):
        code, path = s.source, s.path.casefold()
        return (6 * sum(1 for n in links if re.search(rf"\b{re.escape(n)}\b", code) or s.name == n)
                + sum(1 for n in things if re.search(rf"\b{re.escape(n)}\b", code))
                + 3 * sum(1 for w in words if w in path) + sum(1 for w in words if w in code.casefold()))

    rest = sorted((s for s in place.scripts if s not in first and s.source and s.source.strip()), key=lambda s: (-weight(s), len(s.source)))
    out, used = list(first), sum(len(s.source) for s in first)
    for s in rest:
        if used + len(s.source) > most or len(out) >= 9 or first and not weight(s):
            continue
        out.append(s)
        used += len(s.source)
    return out
