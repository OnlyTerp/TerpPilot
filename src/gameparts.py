"""What comes into a game from somewhere else, and what it does there: a sheet that is cut into frames, a sound that is heard when something happens, a model at the right size on the ground.

    bring      the one file he means, from this project, from what this job made, from what he has marked in File Explorer, or from his own folders. A copy goes into the project, the original stays
    grid       how a sprite sheet is cut, read off the picture: nobody has to know the number of columns, and a guessed one is not taken
    do_when    a sound or an animation on an event of the game: a button, a touch, a key, a jump, or a signal of his own scripts
    settle     size, ground and neighbour of a model, measured in the scene
"""
import filecmp
import os
import re
import shutil
import subprocess
import time
import wave
from pathlib import Path

import door
import enginewords as say
import made
import native
import pc
import privacy
import taste
import undo
from pc import Trouble

SOME = r"(?:\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|sixteen|several|couple|few)"
PICTURES = r"(?:frames?|poses?|cells?|images?|pictures?|drawings?|steps?|ones)"
LEAVES = r"(?:skip\w*|leav\w+ (?:out|off)|drop\w*|without|except|minus|cut\w*|remov\w+|not|don['\u2019]t|ignor\w+)"
# How many frames, rows or metres is no number of things in the scene
COUNTS = re.compile(rf"(?i)\b(?:first|last|middle|final|opening) (?:a )?{SOME}\b(?: \w+)?|\b(?:second|other) (?:rows?|columns?|half|{PICTURES})\b|\b{SOME} (?:of )?(?:{PICTURES}|rows?|columns?|across|down|by|times|fps|met(?:re|er)s?|percent|seconds?|units?|decibels?)\b|\b{LEAVES}\b[^.,;!?]*(?:[.,;!?]|$)")
RANGE = re.compile(rf"(?i)\bthe (first|last) ({SOME})(?: {PICTURES})?(?= *(?:[.,;!?]|$|because\b|since\b|so\b|and\b|but\b|for\b|as\b|please\b|now\b|instead\b|in\b|of\b|from\b|on\b|at\b|to\b|look\w*\b))")
LARGEST = 400_000_000
ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
FOLDERS = dict(sound=("audio", "sounds", "sound", "sfx"), picture=("art", "sprites", "images", "textures", "graphics"), model=("models", "meshes", "props"))
PRESSED = {"press", "pressed", "click", "clicked", "clicks", "tap", "tapped", "presses"}
TOUCHED = {"touch", "touched", "touches", "enter", "entered", "enters", "collect", "collected", "collects", "pickup", "picked up", "hit", "hits", "body entered", "body_entered"}
BESIDES = re.compile(r"(?i)\b(?:both|two|three|four|five|six|several|a (?:few|row|couple)|either side|each side|one (?:on|at|by|in|left|right)|copies|another|also|as well|one more|(?<!a )(?<!per )(?<!each )second)\b|\btoo(?=\s*(?:[.,!?]|$))")          # he wants the new one next to the first. "Ten frames a second" is none of it
ALOFT = re.compile(r"(?i)\b(?:hang\w*|float\w*|hover\w*|fly\w*|air|sky|above|ceiling|wall|on top|over the|in (?:his|her|its|the) hand|hold\w*|carr\w*)\b")          # it does not stand on the floor then
CARRIES = {"CharacterBody3D", "RigidBody3D", "Skeleton3D", "BoneAttachment3D", "Camera3D", "XRController3D"}
STARTS = {"start", "starts", "begin", "begins", "ready", "game starts", "scene starts", "game start", "scene start", "autoplay"}
BODY = {"jump": "jumps", "jumps": "jumps", "jumped": "jumps", "land": "lands", "lands": "lands", "landed": "lands"}
SCRIPT = '''extends AudioStreamPlayer
## Plays when something happens in the game. Set what in the Inspector.

## The body this belongs to.
@export var body: NodePath = ^".."
## What the body does.
@export_enum("nothing", "jumps", "lands") var when := 0
## Or an action of the Input Map that is pressed.
@export var action := ""
## Or an area that something enters, and the name of who has to enter it. Empty: anybody.
@export var area: NodePath
@export var by := ""

var _stood := false
var _known := false


func _ready() -> void:
	if not area.is_empty():
		get_node(area).body_entered.connect(func(who: Node) -> void:
			if by == "" or who.name == by:
				play())


func _physics_process(_delta: float) -> void:
	if action != "" and Input.is_action_just_pressed(action):
		play()
	if when == 0:
		return
	var it := get_node(body)
	var stands: bool = it.is_on_floor()
	if _known and stands != _stood:
		if when == 2 and stands or when == 1 and not stands and it.velocity.dot(it.up_direction) > 0.0:
			play()
	_stood = stands
	_known = true
'''


def besides(text):
    """Does he want the new one next to the first? "Only the first six frames" and "skip that one too" speak of frames."""
    return BESIDES.search(COUNTS.sub(" ", str(text or "")))


def last_range(text, total):
    """The frames that he named last, as "only the first six" or "the last four". A new range counts from the first frame of the sheet, whatever was to be left out before.
    Nothing when he says more than that about them in the same breath, or when it is not clear that the later one takes the place of the earlier."""
    parts = [p for p in re.split(r"(?<=[.!?;])\s+|(?i:,?\s+(?=(?:actually|no wait|scratch that|on second thought)\b))", " ".join(str(text or "").split())) if p]
    named = [(i, m) for i, p in enumerate(parts) for m in RANGE.finditer(p) if not re.search(rf"(?i)\b(?:but|{LEAVES})(?: \w+)?\s*$", p[:m.start()])]
    if not named:
        return None
    at, m = named[-1]
    later = " ".join(parts[at:]).replace(m[0], " ", 1)
    if re.search(rf"(?i)\b(?:{LEAVES}|{PICTURES} (?:{SOME}|one\b)|back(?:wards?)?|revers\w+|then)\b", re.sub(r"(?i)\b(?:do not|don['\u2019]t|not) like\b", " ", later)):
        return None
    if len(named) > 1 and not made.MIND.match(parts[at]):
        return None
    n = int(m[2]) if m[2].isdigit() else ONES.get(m[2].casefold(), 0)
    if not 0 < n <= total:
        return None
    return list(range(1, n + 1)) if m[1].casefold() == "first" else list(range(total - n + 1, total + 1))


def said_numbers(text):
    """The whole numbers in his words, "six" as well as 6."""
    out = {int(x) for x in re.findall(r"(?<![\w.])\d{1,4}(?![\w.]*\d)", text)}
    return out | {ONES[w] for w in re.findall(r"[a-z]+", text.casefold()) if w in ONES}


def grid(path):
    """(columns, rows, the last frame that is not empty) of a sheet, by the empty lines between its frames. Nothing if the picture does not show it."""
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        if im.width * im.height > 64_000_000:
            return None
        a = np.asarray(im.convert("RGBA")).astype(int)
    ink = a[..., 3] > 16 if (a[..., 3] <= 16).any() else (abs(a[..., :3] - a[0, 0, :3]).max(2) > 12)
    if not ink.any():
        return None

    def cuts(line, size):
        """The largest number of equal parts whose borders all run through nothing."""
        for n in range(min(64, size // 8), 1, -1):
            if size % n == 0:
                part = size // n
                full = [bool(line[i * part:(i + 1) * part].any()) for i in range(n)]
                if not any(line[i * part - 1] or line[i * part] for i in range(1, n)) and full[0] and sum(full) * 2 >= n and all(full[:sum(full)]):
                    return n
        return 1
    rows = cuts(ink.any(1), a.shape[0])
    cols = cuts(ink.any(0), a.shape[1])
    if (cols, rows) == (1, 1):
        return None
    w, h = a.shape[1] // cols, a.shape[0] // rows
    last = max((r * cols + c + 1 for r in range(rows) for c in range(cols) if ink[r * h:(r + 1) * h, c * w:(c + 1) * w].any()), default=0)
    return cols, rows, last


def loudest(path):
    """The peak of a recording in dBFS."""
    import numpy as np
    try:
        with wave.open(str(path)) as f:
            if f.getsampwidth() == 2 and f.getnframes() < 60_000_000:
                x = np.frombuffer(f.readframes(f.getnframes()), "<i2")
                return 20 * float(np.log10(max(1, np.abs(x.astype(int)).max()) / 32768)) if len(x) else None
    except (wave.Error, EOFError, OSError):
        pass
    if not shutil.which("ffmpeg"):
        return None
    raw = subprocess.run(["ffmpeg", "-v", "info", "-nostdin", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, errors="replace", timeout=30, creationflags=0x08000000 if os.name == "nt" else 0, stdin=subprocess.DEVNULL).stderr
    m = re.search(r"max_volume: (-?[\d.]+) dB", raw)
    return float(m[1]) if m else None
ONE_PLACE = 'He speaks of more than one place. Engine add with the one he means: "beside", or "to" or "upon", and that node of the scene, "ground":true'
# "Next to the Lamp block" is no wish for a wall
SOLID = re.compile(r"(?i)\b(?:solid|collisions?|colliders?|(?:walk|pass|go) through|block(?:s|ing)? (?:me|him|her|us|people|the way|(?:the )?players?)|(?:it|to|should|must|can) block)\b")


class Parts:
    """Of Engine in engine.py."""

    # ---- a file ------------------------------------------------------------------
    def words_(self):
        """All that he said for this job."""
        return " ".join(x for x in (getattr(self.host, "order", ""), getattr(self.host, "goal", ""), getattr(self.host, "asked", "")) if isinstance(x, str))

    def job(self):
        return made.of(self.host.terppilot)

    @staticmethod
    def own_folders():
        import system
        try:
            places = system.places()
        except OSError:                         # Windows does not say where they are
            return []
        return [Path(p) for k in ("downloads", "desktop", "documents", "pictures", "music") for p in places.get(k, [])]

    def marked(self):
        """What he has selected in the open File Explorer windows."""
        import carry
        out = []
        try:
            windows = self.host.desktop.windows()
        except Exception:
            return []
        for x in windows:
            if str(x.get("app_name", "")).casefold() == "explorer.exe" and native.kind(x["window_id"]) == "CabinetWClass" and not privacy.names.shut(x["window_id"]):
                out += [Path(p) for p in carry.shows(x["window_id"], "", selection=True)[1]]
        return out

    def bring(self, e, name, sort):
        copies = {}
        inside = self.prepare(e, name, sort, copies)
        self.copy_in(e, copies)
        return inside

    def prepare(self, e, name, sort, copies):
        """Resolve a project path without changing the project. Plans, including trial plans, can still fail or be superseded."""
        import engine
        ends, name = engine.SORTS[sort], str(name or "").strip().replace("\\", "/")
        every = engine.files(e.folder)
        known = lambda path: path.casefold().endswith(ends)
        inside = name.removeprefix("res://").casefold()
        here = [f for f in every if known(f) and (f if "/" in inside else f.rsplit("/", 1)[-1]).casefold() == inside]
        if len(here) == 1:
            return "res://" + here[0]
        if len(here) > 1:
            raise Trouble(f"there are several: {', '.join(here[:4])}. Give the whole path")
        if name.startswith("res://"):
            raise Trouble(f"There is no {sort} at {name} in the project")
        leaf = inside.rsplit("/", 1)[-1]
        exact = lambda paths: list(dict.fromkeys(p for p in paths if known(p.name) and p.name.casefold() == leaf and p.is_file()))
        rows = self.job().file(leaf)
        hits = [Path(x["path"]) for x in rows if known(x["path"]) and Path(x["path"]).is_file()]
        hits = hits[-1:] if hits and len({x.get("of") for x in rows}) == 1 else hits
        if not hits:
            marked = [p for p in self.marked() if known(p.name) and p.is_file()]
            hits = exact(marked) or ([p for p in marked if set(made.cut(Path(leaf).stem)) & set(made.cut(p.stem))] or marked if len(marked) == 1 and not Path(leaf).suffix else [])
        if not hits:
            part = (getattr(self.host, "addons", None) or {}).get("system")
            hits = exact(Path(x) for x in list(getattr(part, "found", None) or ())[:30])
            if not hits:
                roots = self.own_folders()
                if "/" in name and not name.startswith("res:"):
                    bits = name.split("/")
                    hits = [p for r in roots if r.name.casefold() == bits[0].casefold() and (p := r.joinpath(*bits[1:])).is_file() and known(p.name) and p.resolve().is_relative_to(r.resolve())]
                hits = hits or exact(p for r in roots if r.is_dir() for p in self.near_top(r))
        if not hits:
            stem = set(made.cut(Path(leaf).stem))
            like = [f for f in every if known(f) and stem & set(made.cut(Path(f).stem))]
            if len(like) == 1 and not Path(leaf).suffix:
                return "res://" + like[0]
            raise Trouble(f"I find no {sort} called {leaf} in the project, in what this job made or in his folders." + (f" In the project: {', '.join(like[:5])}." if like else "") + " Look with sys find, and use the exact name")
        if any(not filecmp.cmp(hits[0], other, shallow=False) for other in hits[1:]):
            raise Trouble(f"there are {len(hits)} files called {leaf}: {', '.join(p.parent.name for p in hits[:4])}. Which one?")
        return self.destination(e, hits[0], sort, every, copies)

    def do_check_media(self, e, s):
        """An internal read step, before committing to a file while speech can still be arriving."""
        if not getattr(s, "sources", None):
            raise Trouble("Use when, set stream or add with a file name")
        copies = {}
        checked = [self.prepare(e, name, sort, copies) for name, sort in s.sources]
        return "Checked the files for " + e.folder.name + ": " + ", ".join(Path(x).name for x in checked) + ". Nothing imported yet."

    def media(self, e):
        """The pictures, sounds and models that such a job can be about, by name: those of the project, those he has marked, and in his folders the ones that his words speak of."""
        import engine
        ends = tuple(x for k in ("sound", "picture", "model") for x in engine.SORTS[k])
        inside = [f for f in engine.files(e.folder) if f.casefold().endswith(ends) and not f.startswith("addons/")]
        want = {w for w in made.spoken_of(self.words_()) if len(w) > 2} - {"the", "and", "for", "with", "from", "into", "sound", "game", "scene", "godot", "blender", "picture", "sheet", "file"}
        marked = [p for p in self.marked() if p.name.casefold().endswith(ends)]
        outside = []
        for root in self.own_folders():
            if root.is_dir():
                outside += [p for p in self.near_top(root, 1500) if p.name.casefold().endswith(ends) and p not in marked and want & set(made.cut(p.stem)) and not privacy.names.hides(title=p.name)]
        names = lambda some, most: ", ".join(map(str, some[:most])) + (f" and {len(some) - most} more" if len(some) > most else "")
        return [x for x in (inside and f"Pictures, sounds and models in the project: {names(inside, 40)}.", marked and f"Marked in File Explorer: {names([p.name for p in marked], 20)}.",
                            outside and f"In his folders, by words of his: {names([f'{p.parent.name}/{p.name}' for p in outside], 16)}.") if x] + (["If two fit, take the one his words say. Only if they do not say, ask."] if inside or marked or outside else [])

    def blender(self, one=False):
        """How something comes out of the open Blender: by its own steps, not by a script about the file on the disk, which may be older. one: the hand-off of a single model was told already."""
        return [('For a new colour, a share of its size or several objects instead: ' if one else '') + 'Blender is open. With its window in front (window step), what he wants from it is {"do":"blender","words":"list the objects"}, then for each object {"do":"blender","words":"export a dark green copy of NAME 1.5 meters tall as glb"}, the colour before copy and the size only where he said one of that object, then add with that file name here. If the scene has an older copy of it, add asks him itself and puts the new one in its place. No script and no file run for that.'] if made.blender_open(self.host) else []

    @staticmethod
    def near_top(root, most=3000):
        """The files of a folder of his and of the folders in it, no deeper than three."""
        todo, seen = [(root, 0)], 0
        while todo and seen < most:
            at, deep = todo.pop(0)
            try:
                for x in os.scandir(at):
                    seen += 1
                    if x.name.startswith(".") or x.is_symlink():
                        continue
                    if x.is_dir(follow_symlinks=False):
                        if deep < 3 and not os.path.exists(os.path.join(x.path, "project.godot")):
                            todo.append((Path(x.path), deep + 1))
                    else:
                        yield Path(x.path)
            except OSError:
                continue

    def destination(self, e, path, sort, every, copies):
        import engine
        stamp = path.stat()
        if stamp.st_size > LARGEST:
            raise Trouble(f"{path.name} is too large to copy")
        for inside, (source, *_) in copies.items():
            if source == path:
                return inside
        same = [f for f in every if f.rsplit("/", 1)[-1].casefold() == path.name.casefold() or os.path.splitext(f)[1] == path.suffix and re.sub(r"\W+", "", Path(f).stem.casefold()) == re.sub(r"\W+", "", path.stem.casefold())]
        for f in same:
            if filecmp.cmp(e.folder / f, path, shallow=False):
                return "res://" + f
        beside = {}
        for f in every:
            if f.casefold().endswith(engine.SORTS[sort]) and not f.startswith("addons/"):
                beside[os.path.dirname(f)] = beside.get(os.path.dirname(f), 0) + 1
        tops = {x.name.casefold(): x.name for x in e.folder.iterdir() if x.is_dir()}
        folder = max(beside, key=beside.get) if beside else next((tops[n] for n in (*FOLDERS.get(sort, ()), "assets") if n in tops), FOLDERS.get(sort, ("assets",))[0])
        to = e.folder / folder / path.name
        n = 2
        model = any(x.get("model") == "Godot" for x in self.job().file(path.name))
        while to.exists() or "res://" + to.relative_to(e.folder).as_posix() in copies or model and Path(str(to) + ".import").exists():
            to, n = to.with_name(f"{path.stem}_{n}{path.suffix}"), n + 1
        inside = "res://" + to.relative_to(e.folder).as_posix()
        copies[inside] = path, stamp, sort, model
        return inside

    def copy_in(self, e, copies):
        if not copies:
            return
        def unchanged(a, b):
            return a.st_size == b.st_size and a.st_mtime_ns == b.st_mtime_ns
        for inside, (path, stamp, _, _) in copies.items():
            if not unchanged(path.stat(), stamp):
                raise Trouble(f"{path.name} changed before the import")
            if not (e.folder / inside.removeprefix("res://")).resolve().is_relative_to(e.folder.resolve()):
                raise Trouble("That folder leads outside the project")
        for inside, (path, stamp, sort, model) in copies.items():
            to = e.folder / inside.removeprefix("res://")
            with path.open("rb") as source:
                raw = source.read(stamp.st_size + 1)
                if len(raw) != stamp.st_size or not unchanged(os.fstat(source.fileno()), stamp):
                    raise Trouble(f"{path.name} changed during the import")
            door.before_effect(self.host.terppilot)
            if self.halt:
                raise Trouble("you stopped me before the import")
            self.copied(e, to, inside, path, raw, sort, model)
            del raw

    def copied(self, e, to, inside, path, raw, sort, model):
        fresh = not to.parent.exists()
        to.parent.mkdir(parents=True, exist_ok=True)
        # Godot 4.5's default GLB importer extracts a PNG while importing
        # the scene, starting a second "reimport" progress task inside the
        # first. Keep the sheet embedded (HANDLE_BINARY_EMBED_AS_UNCOMPRESSED).
        # Only for a fresh file we made, never change an existing import.
        card = Path(str(to) + ".import")
        if model:
            with card.open("x", encoding="utf-8", newline="\n") as f:
                f.write('[remap]\nimporter="scene"\ntype="PackedScene"\n\n[params]\ngltf/naming_version=2\ngltf/embedded_image_handling=3\n')
        try:
            with open(to, "xb") as f:
                if sort in ("sound", "model"):
                    self.job().copies[to] = inside
                f.write(raw)
        except OSError:
            if model:
                card.unlink(missing_ok=True)
            raise
        try:
            if not e.ask("scan", 30, wait_for=inside, any=True).get("imported"):
                raise Trouble(f"{to.name} is in the project now, but Godot could not read it")
        finally:
            undo.made(self.host, to.parent if fresh else [to, card] if model else to, f"{to.name} in the project")
        # A selected model still needs to be placed. Only the confirmed add
        # consumes it, not the import scan.
        self.job().note("file", inside, path=str(to), of=path.name)
        if not model:
            self.job().used(path)
            self.job().used(inside)
        self.took = f" I put a copy of {path.name} into {to.parent.name}."

    took = ""                                   # what bring() copied in, for the answer of this step

    # ---- whose node ----------------------------------------------------------------
    def linked(self, look, node):
        """Did he name this node, select it, or did this job make it? In a job of several steps nothing else is changed. Gives why not, or nothing."""
        goal = self.words_()
        if not made.crosses(goal):
            return ""
        path, title = node["path"], self.title(node, look)
        mine = {x["name"] for x in self.job() if x["kind"] == "node"}
        if any(path == m or path.startswith(m + "/") for m in mine):
            return ""
        have = made.spoken_of(goal)
        name = [w for w in made.cut(title) if not w.isdigit()] or [title.casefold()]
        if any(w and w <= set(made.cut(title)) for w in made.spared(goal)):
            return f"he wants {title} left alone"
        up = [w for part in path.split("/") for w in made.cut(part) if not w.isdigit()]
        if set(name) & have or path != "." and set(up) & have or path in look["chosen"]:
            return ""
        kind = " ".join(made.cut(re.sub(r"[23]D$", "", node["kind"])))
        alike = [n for n in look["nodes"] if n["kind"] == node["kind"]]
        if len(alike) == 1 and (set(kind.split()) & have or "AudioStreamPlayer" in node["kind"] and have & {"sound", "sfx", "speaker", "music", "audio", "voice", "play", "plays"}):
            return ""
        return f"he did not name {title}, and this job did not make it"

    def only_his(self, look, nodes):
        for n in nodes:
            if why := self.linked(look, n):
                raise Trouble(f"{why}, so it stays as it is. Change what he named, or something this job made; add a new node if there is none for it")

    # ---- a sheet ---------------------------------------------------------------------
    def cells(self, e, path, s):
        """(columns, rows, last frame with something on it, a remark). His own numbers count, else the picture, never a guess."""
        cols, rows = s.get("columns"), s.get("rows")
        try:
            seen = grid(e.folder / path.removeprefix("res://"))
        except (OSError, ValueError):
            seen = None
        numbers, order = said_numbers(self.words_()), self.words_()
        whole = all(type(v) is int and 1 <= v <= 1024 for v in (cols, rows))
        his = whole and cols in numbers and (rows in numbers or rows == 1)
        if his or whole and not seen:
            if whole and not his and not re.search(r"(?i)\b(?:row|strip|grid|columns?|across|sheet of)\b", order):
                raise Trouble("the picture has no gaps between its frames, so I cannot read the grid off it. How many columns and rows of frames are on that sheet?")
            return cols, rows, seen[2] if seen and seen[:2] == (cols, rows) else cols * rows, ""
        if not seen:
            raise Trouble("How many columns and rows of frames are on that sheet?")
        return *seen, "" if (cols, rows) == seen[:2] else f" The sheet has {seen[0]} columns and {seen[1]} rows."

    # ---- when something happens ------------------------------------------------------
    def level(self, e, s, paths, copies=None):
        if s.get("peak") is not None:
            if type(s["peak"]) not in (int, float) or not -60 <= s["peak"] <= 0:
                raise Trouble("peak is a level in dB, from -60 to 0")
            tops = [loudest(copies[p][0] if copies and p in copies else e.folder / p.removeprefix("res://")) for p in paths]
            if not tops or None in tops:
                raise Trouble("I could not measure how loud that recording is. Set volume_db instead")
            return round(s["peak"] - max(tops), 1)
        v = s.get("volume_db", s.get("volume"))
        if v is None:
            return None
        if type(v) not in (int, float) or not -80 <= v <= 24:
            raise Trouble("volume_db is a number from -80 to 24, 0 is as recorded")
        return v

    def do_when(self, e, s):
        """{"act":"when","on":"Oil","event":"pressed","play":"sizzle.ogg","volume_db":-6}"""
        e = self.helped(e)
        look = self.look(e)
        if not look["nodes"]:
            raise Trouble("no scene is open to put it in")
        by = {n["path"]: n for n in look["nodes"]}
        event = " ".join(str(s.get("event") or "").casefold().replace("_", " ").split())
        on = self.which(s["on"], look) if s.get("on") else None
        plays = s.get("play") or s.get("sound") or []
        plays = plays if isinstance(plays, list) else [plays]
        if not 0 <= len(plays) <= 32:
            raise Trouble("play is one sound or a list of them")
        target = self.which(s["of"], look) if s.get("of") else None
        if target and "AudioStreamPlayer" not in target["kind"] and "AnimatedSprite" not in target["kind"] and target["kind"] != "AnimationPlayer":
            raise Trouble(f"{self.title(target, look)} is a {target['kind']} and plays nothing. Leave \"of\" out, and a new sound player is made")
        if target and "AudioStreamPlayer" in target["kind"] or not target:
            if not plays and not target:
                raise Trouble('which sound? {"act":"when","on":...,"event":...,"play":"sound.ogg"}')
        if target:
            self.only_his(look, [target])
        if plays and target and "AudioStreamPlayer" not in target["kind"]:
            raise Trouble("Use a sound player for a recording, not an animation")
        action = str(s.get("action") or "")
        script, exports, signal = "", {}, ""
        if event in STARTS and not action:
            on, told = None, "the scene starts"
            if target and "AudioStreamPlayer" not in target["kind"]:
                raise Trouble('an animation that plays from the start is what "animate" makes. Set autoplay on that sprite')
        elif action or event in ("key", "action"):
            hits = [a for a in look["actions"] if a.casefold() == action.casefold()]
            if not hits and not action.startswith("ui_"):
                raise Trouble(f"there is no input action {action or event}. There is {', '.join(look['actions']) or 'none'}; {{\"act\":\"key\"}} makes one")
            exports, told = dict(action=hits[0] if hits else action), f"{action} is pressed"
        elif not on:
            raise Trouble('say "on": the node it happens to, and "event"')
        elif event in BODY:
            if "CharacterBody" not in on["kind"]:
                bodies = [n for n in look["nodes"] if "CharacterBody" in n["kind"]]
                raise Trouble(f"{self.title(on, look)} is no character that can jump." + (f" {self.title(bodies[0], look)} is one." if bodies else ""))
            bodies = [n for n in look["nodes"] if "CharacterBody" in n["kind"]]
            if len(bodies) > 1:
                said = made.spoken_of(self.words_())
                matches = [n for n in bodies if set(made.cut(self.title(n, look))) <= said]
                if matches != [on]:
                    import small
                    raise small.Which("Which character: " + ", ".join(n["path"] for n in bodies[:8]) + "?")
            exports, told = dict(when=1 if BODY[event] == "jumps" else 2), f"{self.title(on, look)} {BODY[event]}"
        else:
            signal = "pressed" if event in PRESSED else "body_entered" if event in TOUCHED else event.replace(" ", "_")
            own = e.ask("signals", node=on["path"])["signals"]
            if signal not in own or event in TOUCHED and event.replace(" ", "_") in own:
                signal = event.replace(" ", "_") if event.replace(" ", "_") in own else signal
            if signal not in own:
                raise Trouble(f"{self.title(on, look)} has no {signal}. It has {', '.join(own[:14])}")
            told = f"{self.title(on, look)} {'is pressed' if signal == 'pressed' else 'is touched' if signal == 'body_entered' else 'gives ' + signal}"
            who = str(s.get("by") or "")
            if signal == "body_entered" and not who:
                bodies = [n for n in look["nodes"] if "CharacterBody" in n["kind"]]
                who = bodies[0]["path"].rsplit("/", 1)[-1] if len(bodies) == 1 and bodies[0]["path"] != "." else ""
            if signal == "body_entered" and who:
                exports, told = dict(by=who, area=True), f"{who} touches {self.title(on, look)}"
        animation = str(s.get("animation") or "")
        if exports:
            if target and target.get("script"):
                if re.fullmatch(r"plays_when\d*\.gd", Path(target["script"]).name, re.I):
                    raise Trouble(f"{target['path']} is already wired. To replace only the recording use set stream on that player, then save. Do not edit the shared script")
                raise Trouble(f"{self.title(target, look)} has a script of its own. Leave \"of\" out for a new sound player")
            if target and target["kind"] != "AudioStreamPlayer":
                raise Trouble("On a key, a jump or a touch by one body I can start a sound of an AudioStreamPlayer. For an animation or a player in space change the script of the body: file read, then file change")
        under = target or (by.get(on["path"]) if event in BODY else self.which(s["to"], look) if s.get("to") else look["nodes"][0])
        copies = {}
        paths = [self.prepare(e, p, "sound", copies) for p in plays]
        volume = self.level(e, s, paths, copies)
        trigger = f"{on['path'] if on else ''} {event or action}"
        mine = [x for x in self.job() if x["kind"] == "node" and x.get("trigger") and x["name"] in by and (x["trigger"] == trigger or paths and x.get("sounds") == paths) and self.again(x)]
        name = say.named(str(s.get("name") or "")) and self.nice(s["name"]) if s.get("name") else self.nice(Path(paths[0]).stem if paths else "Sound")
        olds = [(dict(x), x["name"]) for x in mine]
        self.copy_in(e, copies)
        if exports:
            script = self.event_script(e)
        d = e.ask("when", node=on["path"] if on else "", source_uid=on.get("uid", "") if on else "", signal="" if exports else signal, start=event in STARTS and not action, target=target["path"] if target else "", uid=target.get("uid", "") if target else "", under=under["path"], name=name,
                  streams=paths, volume=volume, animation=animation, script=script, exports=exports, loop=s.get("loop"))
        self.keep(e, d, f"what happens when {told}")
        self.changed(e, look)
        path = d["target"]
        self.it = [path]
        self.job().note("node", path, plays=", ".join(p.rsplit("/", 1)[-1] for p in paths) or None, does=f"plays when {told}", trigger=trigger, sounds=paths, own=not target, wire=[on["path"], signal] if signal and on and not exports else [])
        for x in mine:                          # he changed his mind: the first one does not sound as well
            if x["name"] == path:
                continue
            if x.get("own"):
                self.keep(e, self.take_out(e, [x["name"]]), "the first sound")
                self.job().remove(x)
        for x in [dict(x, name=n) for x, n in olds if x.get("wire") and n == path and x["wire"] != [on["path"] if on else "", signal]]:
            self.keep(e, e.ask("unwire", node=x["wire"][0], signal=x["wire"][1], target=path), "the first connection")
        for p in paths:
            self.job().used(p)
        what = f"{'one of ' if len(paths) > 1 else ''}{', '.join(p.rsplit('/', 1)[-1] for p in paths)}" if paths else animation or path
        binding = f" Its Body is {d['body']} in the scene, not the shared script's default. To change just the recording use set stream on {path}, then save." if d.get("body") else ""
        return f"{path} plays {what}{f' at {volume:g} dB' if volume is not None else ''}{' in a loop' if s.get('loop') else ''} each time {told}." + binding + self.taken_in()

    def taken_in(self):
        said, self.took = self.took, ""
        return said

    @staticmethod
    def nice(text):
        import engine
        return engine.pascal(engine.flat(str(text))) or "Sound"

    def event_script(self, e, stem="plays_when", code=SCRIPT):
        """One script for all of them, written once."""
        import engine
        every = engine.files(e.folder)
        folder = next((os.path.dirname(f) for f in every if f.endswith(".gd") and not f.startswith("addons/")), "")
        for n in range(1, 20):
            inside = (folder + "/" if folder else "") + f"{stem}{'' if n == 1 else n}.gd"
            to = e.folder / inside
            if not to.exists():
                with open(to, "x", encoding="utf-8", newline="\n") as f:
                    f.write(code)
                undo.made(self.host, to, f"{to.name} in the project")
                return "res://" + inside
            if engine.read(to) == code:
                return "res://" + inside
        raise Trouble("there are too many scripts of that name")

    def instead_of(self, e, scene, path):
        """He changed his mind, and the same object came again: the one this job had put there goes, unless he wants several."""
        rows, leaf = self.job(), lambda x: str(x).rsplit("/", 1)[-1]
        of = {leaf(x["name"]): x.get("of") for x in rows if x["kind"] == "file" and x.get("of") and not str(x["name"]).startswith("res://")}
        thing = of.get(leaf(scene)) or leaf(scene)
        now = {n["path"] for n in self.look(e)["nodes"]}
        old = [x for x in rows if x["kind"] == "node" and x["name"] != path and x["name"] in now and thing in (of.get(x.get("of")), x.get("of")) and self.again(x, retry=True)]
        if not old:
            return ""
        d = self.take_out(e, [x["name"] for x in old])
        self.keep(e, d, f"the first {thing}")
        for x in old:
            rows.remove(x)
        return f" It takes the place of the {thing} that this job had put there before."

    def take_out(self, e, paths):
        """Nodes go from the scene. What was changed on them before has nothing to be compared with when it is saved."""
        if edit := getattr(self, "pending", None):
            edit["checks"] = {k: v for k, v in edit["checks"].items() if not any(k[0] == p or k[0].startswith(p + "/") for p in paths)}
        return e.ask("remove", nodes=paths)

    @staticmethod
    def thing(path):
        """What a model file was made from, by its name: models/Teddy-349e25_2.glb and Teddy-65300566.glb are Teddy."""
        return re.sub(r"(?:-(?:[0-9a-f]{6}|[0-9a-f]{8})|_\d+)+$", "", Path(str(path)).stem).casefold()

    def exported(self, names):
        """Which of these objects of Blender the open game has a copy of, by the names of its models."""
        import engine
        every = engine.editors()
        if len(every) != 1 or every[0].engine != "godot":
            return []
        have = {self.thing(f) for f in engine.files(every[0].folder) if f.casefold().endswith((".glb", ".gltf")) and not f.startswith("addons/")}
        return [n for n in names if n and self.thing(n + ".glb") in have]

    def older(self, e, look, request):
        """The node with an earlier export of the same object, if there is just one: he changed it in Blender, and the game gets the new one in its place."""
        scene, mine = request["scene"], {x["name"] for x in self.job() if x["kind"] == "node"}
        if request["count"] != 1 or not any(x.get("of") and not x["name"].startswith("res://") and self.thing(x["name"]) == self.thing(scene) for x in self.job() if x["kind"] == "file") or besides(self.words_()):
            return None
        old = [n for n in look["nodes"] if n.get("scene") and n["path"] not in mine | {"."} and n["scene"].casefold().endswith((".glb", ".gltf")) and n["scene"] != scene and self.thing(n["scene"]) == self.thing(scene)]
        if len(old) != 1 or old[0].get("script") or self.linked(look, old[0]):
            return None
        his = e.ask("inside", node=old[0]["path"])
        if his.get("his") or his.get("groups"):          # what he put into it would go with it
            raise Trouble(f"an older {self.title(old[0], look)} stands there with things of his in it: {', '.join(his['his'][:4]) or 'its groups'}. Nothing was added. Ask him whether that one goes, or whether both stay")
        return old[0]

    def in_place_of(self, e, look, old, path, s):
        """The new model stands where the older one stood, unless he said another place, and has its name."""
        if not any(s.get(k) for k in ("position", "beside", "upon")):
            self.keep(e, e.ask("settle", node=path, size={}, ground=s.get("ground") is True, beside="", position=None, like=old["path"]), "its place")
        name = self.title(old, look)
        self.keep(e, self.take_out(e, [old["path"]]), f"the older {name}")
        row = self.job().note("node", path)
        if path.rsplit("/", 1)[-1] != name and "/" not in path and "/" not in old["path"]:
            d = e.ask("rename", node=path, to=name)
            self.keep(e, d, f"the name {name}")
            row["name"] = d["now"]
            self.it = [d["now"]]
        return row["name"], f" It took the place of the older {name}."

    def on_floor(self, s, scene, path, look):
        """Does this new model belong on the floor, though nobody said so? Its middle would lie at floor height otherwise, half of it under it. Not what hangs or flies, and not what a figure carries."""
        above = {n["path"]: n.get("kind", "") for n in look["nodes"]}
        carried = any(above.get("/".join(path.split("/")[:n]), "") in CARRIES for n in range(1, path.count("/") + 1))
        return scene.casefold().endswith((".glb", ".gltf")) and not s.get("position") and not s.get("upon") and s.get("ground") is None and not carried and not ALOFT.search(self.words_())

    def elsewhere(self, e, sheet, before):
        """"Actually, put it on the coin instead of the lamp": the same sheet that this job had put on another node goes from there."""
        now = {n["path"] for n in self.look(e)["nodes"]}
        said = ""
        for path, row in before.items():
            if row["sheet"] != sheet or path == self.it[0] or path not in now or not self.again(row):
                continue
            self.keep(e, self.take_out(e, [path]) if row.get("own") else e.ask("unframe", node=path), "the first animation")
            self.job().remove(row)
            said += f" {path} does not have it any more."
        return said

    def feet(self, e, paths):
        """A model of this job was moved or sized by hand: where it stands now is measured, not guessed."""
        said = ""
        for row in self.job():
            if row["kind"] == "node" and row["name"] in paths and str(row.get("of") or "").casefold().endswith((".glb", ".gltf")):
                b = e.ask("settle", node=row["name"], size={}, ground=False, beside="", position=None)
                if b.get("box"):
                    x, y, z, wide, tall, deep = b["box"]
                    said += f" Measured: {round(tall, 3):g} m tall, its foot at height {round(y, 3):g}."
        return said

    # ---- a model in its place -----------------------------------------------------------
    stored = None                   # the editor, the scene and its step when this program saved it last
    recent_model = None             # a reference to the last selected row, not another history

    @staticmethod
    def model_summary(row):
        x, y, z = row["dimensions"]
        row["size"] = f"{y:.3g} m tall, {x:.3g} m wide, {z:.3g} m deep"
        row["does"] = ("solid" if row["solid"] else "not solid") + (f", {row['plays']} on W" if row.get("plays") else "")

    @staticmethod
    def model_reply(order):
        if (remark := taste.said(order)) and remark.what == "size":
            return "smaller" if remark.way == -1 else "bigger"
        t = " ".join(re.findall(r"\w+", (order or "").casefold()))
        t = re.sub(r"^(?:(?:oh|wait|hang on|huh|ugh|um|whoa|woah|okay|ok|hey|so|dude|man|wow|yo|uh|oops|yeah|nah) )+", "", t)
        if re.fullmatch(r"(?:why|how come) (?:can i|can we|can you|can players|i can|we can) (?:(?:still|just) )?(?:walk|go|run|pass) (?:right |straight )?through (?:it|this|that)", t):
            return "why"
        t = re.sub(r"^(?:(?:nope|actually|please|can you|could you|a bit|a little|make (?:it|that|this)|that s|thats|it s|its|this is|that|this|it|way|still|just|much|far|looks|is|a tad|kinda|really|seriously|like|so) )+", "", t)
        t = re.sub(r" (?:please|than that|now|though|thanks|man|dude)$", "", t)
        if t in ("smaller", "too big", "too large", "too tall", "huge", "massive", "shrink", "shrink it", "shrink that", "shrink it down"):
            return "smaller"
        if t in ("bigger", "larger", "grow", "enlarge", "too small", "too little", "too tiny", "tiny", "too short"):
            return "bigger"
        if t in ("solid", "block me", "stop me walking through it", "fix that collision"):
            return "solid"

    def same_model(self, e, window):
        row = self.recent_model
        return (row and e and e.engine == "godot" and e.ready() and row["editor"] == (e.pid, str(e.folder))
                and time.monotonic() - row["at"] < 120 and window and (window.app or "").casefold().startswith(("godot", "blender.exe")))

    def do_adjust_model(self, e, s):
        change = self.model_reply(self.direct_order())
        if not change or not self.same_model(e, self.window):
            raise Trouble("Ask right after placing the model and leave it selected")
        row, remark = self.recent_model, taste.said(self.direct_order())
        factor = {"smaller": .8, "bigger": 1.25}.get(change, 1) if not remark or change not in ("smaller", "bigger") else remark.times
        d = self.ask(e, "model_change", node=row["name"], uid=row["uid"], history=row["history"], step=row["step"],
                     scene=row["scene"], width=row["dimensions"][0], change=change, times=factor)
        if not d["changed"]:
            if d["solid"]:
                return f"{row['name']} already has a solid box. Check the player's collision mask and whether the game has restarted."
            return f"{row['name']} has no collision box. Say solid to stop players walking through it."
        self.keep(e, d, "the model change")
        row.update(step=d["step"], solid=d["solid"], at=time.monotonic(), dimensions=[v * factor for v in row["dimensions"]])
        self.model_summary(row)
        if not any(x is row for x in self.job()):
            self.job().append(row)
        self.changed(e, row)
        return self.do_save(e, {})

    @staticmethod
    def model_place(order):
        """Only a spoken landmark, not some other named thing he protected."""
        along = re.search(r"(?i)\b(?:along|down|lining|line|either side of|both sides of|by|beside|next to) (?:my |the |this |that )?(path|road|trail|walkway)\b", order)
        if along:
            return along[1], True
        text = re.sub(r"(?i)\b(?:by|right by|close by|alongside)\b(?! (?:pressing|hitting|tapping|holding)\b)", "beside", order)
        places = list(made.PLACE.finditer(text))
        if not places:
            return "", False
        if len(places) > 1 or not re.match(r"(?i)(next to|beside|near|close to) ", places[0][0]):
            raise Trouble(ONE_PLACE)
        return places[0][0], False

    def do_place_model(self, e, s):
        """A verified selection needs no planner-supplied file, clip, count or scale."""
        files = [x for x in self.job() if x.get("model") == "Godot" and not x["used"]]
        if len(files) != 1 or set(s) - {"do", "act", "came"}:
            raise Trouble("Export one Blender selection first and use place_model without arguments")
        row, order = files[0], self.direct_order() or ""
        if not row.get("of") or re.search(r"(?i)\b(?:do not|don['’]?t|never|without) (?:save|saving|import|add|place|put)|\b(?:file|export) only\b", order):
            raise Trouble("Ask to put the selection into the level and save it")
        step = dict(kind=row["name"], scene=True, name=row["of"], ground=True)
        place, _ = self.model_place(order)
        if place:
            words = set(made.cut(place))
            hits = self.outermost([n for n in self.look(e)["nodes"] if n["path"] != "." and set(made.cut(n["path"].rsplit("/", 1)[-1])) <= words])
            if len(hits) != 1:
                raise Trouble("I need one matching neighbour in this level")
            step["beside"] = hits[0]["path"]
        if re.search(r"(?i)\b(?:kit|trees|pines|oaks)\b", order):
            counts = self.model_counts(order)
            if len(counts) != 1:
                raise Trouble("How many pieces do you want?")
            step.update(kit=True, count=counts.pop())
        if re.search(r"(?i)\bw\b", order):
            step["walk"] = row.get("plays", "")
        if re.search(SOLID, order):
            step["solid"] = True
        self.do_add(e, step)
        if self.halt or order != self.direct_order():
            raise Trouble("The request changed before saving the level")
        if made.holds(order) and not re.search(r"(?i)\bsave (?:it|that|the (?:scene|level|game))\b", order):
            self.job().unsaved = ""             # nobody reminds the planner of it
            return f"{row['of']} is in the open scene now. It is not saved: he decides that."
        return self.do_save(e, {})

    @staticmethod
    def model_counts(order):
        return said_numbers(re.sub(r"(?i)\b(?:one|1) kit\b|\beach one\b|\b\d+(?:\.\d+)?\s*(?:met(?:re|er)s?|cm|m|studs?)\b", "", order))

    def model_options(self, e, s, look):
        """Bind optional game behaviour to the actual export and to his request, before copying anything."""
        solid, walk, kit = s.get("solid", False), s.get("walk", ""), s.get("kit", False)
        kind = str(s.get("kind", ""))
        files = [x for x in self.job().file(kind) if x.get("model")] if s.get("scene") else []
        if not (files or solid or walk or kit):
            return {}
        if (len(files) != 1 or files[0]["name"] != kind or files[0]["used"] or files[0]["model"] != "Godot"
                or any(type(x) is not bool for x in (solid, kit)) or not isinstance(walk, str)):
            raise Trouble("Use the exact GLB just exported from Blender")
        order = self.direct_order() or ""
        if not (solid or walk or kit) and (s.get("upon") or s.get("to") not in (None, "", ".", look["root"])):
            return {}                           # under or on top of a node he named: placed as any other model
        his = f"{made.earlier(self.host.terppilot)} {order}"                 # his answer to a question goes on with what he had asked for
        try:
            place, along = self.model_place(order)
        except Trouble:
            place, along = None, False
        if s.get("beside") and not (solid or walk or kit or re.search(SOLID, his)):
            words = set(made.cut(self.which(s["beside"], look)["path"].rsplit("/", 1)[-1]))
            if words <= set(made.cut(his)) and not words <= set(made.cut(place or "")):
                return {}                       # one of several places he spoke of, or the one from before his answer: placed as any other model
        if place is None:
            raise Trouble(ONE_PLACE)
        if not re.search(r"(?i)\b(?:into|bring|add|place|drop|put|park|stick|pop|plop|plant|throw|toss|import|level|project|scene|map|in my game|w)\b", his) and not place:
            raise Trouble("Exporting a file does not put it in a scene. Ask to place it in the level")
        if s.get("size") or s.get("position") or s.get("to") not in (None, "", ".", look["root"]):
            raise Trouble("Use the exported size, on the ground at the scene root")
        collision = re.search(SOLID, order)
        negative = re.search(r"(?i)\b(?:without|no|not|non|never|don['’]?t)[ -](?:(?:any|make it|add|enable) )?(?:solid|collisi\w*|collider)|"
                             r"\b(?:can|able to|want to|let (?:me|us|people|players)) (?:still |just )?(?:walk|pass|go) (?:right |straight )?through\b|"
                             r"\b(?:walk|pass)[- ]through (?:prop|decoration)|\bjust (?:for )?(?:decoration|scenery|looks)\b", order)
        if negative:
            solid = False
        elif (collision and not solid or solid and not collision) and not files[0].get("prop"):
            raise Trouble("Use solid only for a model he wants to block the player")
        else:
            solid = solid or files[0].get("prop", False)
        trees = re.search(r"(?i)\b(?:trees|pines|oaks)\b", order) and s.get("count", 1) != 1
        if trees:
            kit = True
        if kit != bool(trees or re.search(r"(?i)\bkit\b", order)):
            raise Trouble("A kit needs the number of pieces to place")
        if bool(walk) != bool(re.search(r"(?i)\bW\b", order)):
            raise Trouble("Name one clip to play on W")
        if kit:
            if (type(s.get("count")) is not int or not 1 <= s["count"] <= 128
                    or self.model_counts(order) != {s["count"]} or walk):
                raise Trouble("Give the number of static kit pieces to place")
        if not kit and s.get("count", 1) != 1:
            raise Trouble("Place one model, or give a kit and a count")
        beside = self.which(s["beside"], look)["path"] if s.get("beside") else ""
        if bool(beside) != bool(place) or (beside and not set(made.cut(beside.rsplit("/", 1)[-1])) <= set(made.cut(place))):
            raise Trouble("Give the neighbour he named for this model")
        source = self.ask(e, "model_setup")["source"]   # also checks the open 3D scene before copying
        if walk:
            clips = files[0].get("plays", "").split(", ")
            if walk.casefold() in ("walk", "walking") and len(clips) == 1 and clips[0].lower().startswith("walk"):
                walk = clips[0]
            named = re.search(rf"(?i)(?<!\w){re.escape(walk)}(?!\w)", order)
            unique_walk = len(clips) == 1 and walk.lower().startswith("walk") and re.search(r"(?i)\bwalk(?:s|ing)?\b", order)
            if (walk not in clips or not re.fullmatch(r"[\w-]{1,64}", walk) or not (named or unique_walk)
                    or re.search(r"(?i)\b(?:never|do not|don't|without|not) (?:play|bind|use|on|when|while)", order)):
                raise Trouble("Name one clip to play on W")
            if self.host.approve(f"Play {walk} on W in {look['scene']}", f"Save this input script in the project and attach it only to the new model:\n{source}") is not True:
                raise pc.Declined("I left the game alone")
            if order != self.direct_order() or self.halt:
                raise Trouble("The request changed before import")
        # Also tell helpers already running in an open project not to resize.
        return dict(model=dict(solid=solid, kit=kit, walk=walk, beside=beside, along=bool(along and kit),
                               auto=False, control=source if walk else ""))

    def settle(self, e, path, s):
        """Size, ground, neighbour. Gives what it measures afterwards."""
        want, at, on, spot = self.spot(s, self.look(e))
        return e.ask("settle", node=path, size=want, ground=s.get("ground") is True and not on, beside=at, position=spot, **(dict(upon=on) if on else {}))

    def spot(self, s, look, scene=""):
        """Where it goes and how big, checked before anything is added: a model that is in already, but in the wrong place, only leads to guessing."""
        size = s.get("size") if isinstance(s.get("size"), dict) else {}
        want = {k: v for k, v in size.items() if k in ("height", "width", "depth", "longest")}
        if size and len(want) != 1 or any(type(v) not in (int, float) or not 0 < v <= 10_000 for v in want.values()):
            raise Trouble('size takes one of height, width, depth or longest in metres: "size":{"height":1.5}')
        if want and not any(abs(v - x) <= .02 * x for v in want.values() for x in self.sizes_said()):
            leaf = scene.rsplit("/", 1)[-1].casefold()
            own = " ".join(str(x.get("size") or "") for x in self.job() if x["kind"] == "file" and x["name"].rsplit("/", 1)[-1].casefold() == leaf)
            if not any(abs(v - float(x)) <= .02 * float(x) for v in want.values() for x in re.findall(r"\d+(?:\.\d+)?", own)):
                raise Trouble("he gave no such size, and nothing was added. Leave size out: it keeps the size it has. Or ask him")
            s.pop("size")                       # that is how big it is anyway
            want = {}
        at, on = (self.which(s[k], look)["path"] if s.get(k) else "" for k in ("beside", "upon"))
        spot = s.get("position")
        if spot is not None and (not isinstance(spot, list) or len(spot) not in (2, 3) or any(type(v) not in (int, float) for v in spot)):
            raise Trouble("position takes two or three numbers")
        return want, at, on, spot

    def sizes_said(self):
        text = self.words_().casefold()
        text = re.sub(r"\b(" + "|".join(ONES) + r")\b", lambda m: str(ONES[m[0]]), text)
        text = re.sub(r"\b(an?|\d+) (met(?:er|re)s?) and (?:an? |1 )?(half|quarter)\b", lambda m: f"{1 if m[1][0] == 'a' else m[1]}{'.5' if m[3] == 'half' else '.25'} {m[2]}", text)
        text = re.sub(r"\b(a|1|2) thirds? of (?:a|1) (?=met)", lambda m: "0.667 " if m[1] == "2" else "0.333 ", re.sub(r"\b(?:a )?quarter of (?:a|1) (?=met)", "0.25 ", text))
        text = re.sub(r"\ban? (?:metre|meter)", "1 meter", re.sub(r"\bhalf an? ", "0.5 ", re.sub(r"(\d+) and a half", lambda m: m[1] + ".5", re.sub(r"(\d+) point (\d+)", r"\1.\2", text))))
        return [float(m[1]) / (100 if m[2].startswith("c") else 1) for m in re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?) ?-?(cm|centimet(?:er|re)s?|m|met(?:er|re)s?|units?)\b", text)]

    @staticmethod
    def is_ours(look):
        """Is the last change in this scene one of TerpPilot's? He may have changed something himself in between."""
        return str(look.get("top") or "").endswith("(TerpPilot)")

    def only_ours(self):
        """Is the open scene as this job left it, with nothing of his in it that is not stored?"""
        import engine
        every = engine.editors()
        try:
            look = every[0].ask("look", 1) if len(every) == 1 and every[0].engine == "godot" and every[0].ready() else {}
        except (Trouble, OSError):
            return False
        job = self.job()
        return bool(look and job.clean and job.step == look.get("step") and self.is_ours(look) and str(look.get("scene") or "").rsplit("/", 1)[-1] == job.unsaved)

    def again(self, row, retry=False):
        """Does a step take the place of this one of the same job? When he said something about it since. Two in one order are two.
        retry: without a new word of his it can also be the planner's second try, if his order leads to one of them only."""
        order, more = self.direct_order() or self.words_(), made.since(self.host.terppilot, row)
        if not more:
            name = self.thing(str(row.get("of") or row["name"]))
            return bool(row.get("half")) or retry and not (besides(order) or re.search(r"(?i)\b(?:each|every)\b", order) or len(made.PLACE.findall(order)) > 1
                                                           or len(re.findall(rf"(?i)\b{re.escape(name)}\b", order)) > 1 or re.search(rf"(?i)\b{re.escape(name)}e?s\b", order))
        if besides(more):
            return False
        names = set(made.cut(" ".join(str(row.get(k) or "") for k in ("name", "of", "sheet", "plays", "trigger"))))
        return bool(re.search(r"(?i)\b(?:it|that|this|them|one|instead|rather)\b", more) or {w for w in names if len(w) > 2 and not w.isdigit()} & made.spoken_of(more))

    def fresh_enough(self, kind):
        """He spoke of the size or the colour after this copy came out of Blender: then it is the wrong one, and a new one is made. With several objects it may be about another of them, so that is said once."""
        leaf = re.split(r"[\\/]", str(kind or ""))[-1].casefold()
        out = [x for x in self.job() if x["kind"] == "file" and x.get("of") and not x["name"].startswith("res://")]
        row = next((x for x in out if x["name"].rsplit("/", 1)[-1].casefold() == leaf), None)
        more = made.since(self.host.terppilot, row) if row and not row.get("told") else ""
        if re.search(r"(?i)\b(?:sizes?|met(?:re|er)s?|cm|tall|wide|high|big\w*|small\w*|large\w*|colou?r\w*|half|double|twice|percent|red|green|blue|yellow|orange|white|black|purple|pink|brown|gr[ae]y|silver|gold)\b", more):
            row["told"] = len({x["of"] for x in out}) > 1
            raise Trouble(f'export it again: he said "{more[:40]}..." after this copy was made. {{"do":"blender","words":"export a copy of {row["of"][:30]} as glb"}}, with the size and colour that hold now')

    def changed(self, e, look):
        """The scene differs from its file now. look: from before that. One that nobody had changed since it was opened, or since this program saved it, holds nothing of his that is not stored."""
        if not self.job().unsaved:
            self.job().clean = bool(look.get("scene")) and (look.get("step") == 1 or self.is_ours(look) and (getattr(e, "pid", None), look["scene"], look.get("step"), look.get("top")) == self.stored)
        elif self.job().unsaved != str(look.get("scene") or "").rsplit("/", 1)[-1] or not self.is_ours(look):
            self.job().clean = False
        self.job().unsaved = str(look.get("scene") or "the open scene").rsplit("/", 1)[-1]
