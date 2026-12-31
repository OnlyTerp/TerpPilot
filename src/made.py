"""What one job has made so far and where it lies: files, copies in a project, nodes of a scene, each by the name the next step has to use.

A job over several programs breaks where one step hands to the next: a name that was guessed, a size from memory, another file that sounds like it. So whatever a part makes is written down
here by the part itself, the planner is told that list with every question, and the end is held against it: a model that no scene took, a scene that was changed and not saved.

It is only a list of facts of this one job, kept in memory. It gives leave for nothing.
"""
import re
import time

MOST = 24
PROVEN = {"engine", "blender"}         # these say what the program itself answered, so nothing has to be looked up in a window and compared
SAVED = re.compile(r"Saved (?:and reopened )?((?:[\w-]+/)?\w[\w -]*(?:\.\d+)?[\w -]*\.(?:glb|gltf|fbx|obj|png)) in TerpPilot Exports")       # how our own Blender half says it
SIZE = re.compile(r"[\d.]+ metres? tall[^.]*(?:\.\d[^.]*)*")
# "into the game", "in Godot", "the scene": the end of the job lies in the editor of a game
GAME = re.compile(r"(?i)\b(?:godot|game|scene|level)\b")
# and it begins somewhere else, or with a file of his
OUTSIDE = re.compile(r"(?i)\b(?:blender|gimp|krita|audacity|explorer|downloads?|desktop|documents|folder|files?|(?:sprite ?)?sheets?|sounds?|sfx|recordings?|clips?|songs?|music|noise|voice|pictures?|images?|drawings?|textures?|models?|mesh(?:es)?|glb|animation|export\w*|import\w*)\b")
SPARED = re.compile(r"(?i)\b(?:do not|don['\u2019]?t|never|without|leave|keep)\s+(?:even\s+)?(?:to\s+)?(?:(?:touch|chang|edit|alter|modif|mov)\w*\s+)?(?P<what>[^.;!?]*)")


def cut(text):
    """The words of a name: "CoralFan_2" is coral, fan, 2."""
    return re.findall(r"[a-z]+|\d+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(text)).casefold())


COMMON = set("main root floor ground level world scene label button timer table music sound sounds audio node stage camera light sprite player props items menu title text back home start game area body wall door".split()) - {"player"}
scene = set()                       # the names in the scene that is open in his game editor, each as its words. Engine keeps them, and they are only compared with


def crosses(goal):
    """Does this bring something of his into a game? Such a job is told the steps of the editor in whatever window it stands.
    "Use the bounce sound for when the Hero jumps" names no game, but Hero stands in the scene that is open."""
    goal = str(goal or "")
    return bool(OUTSIDE.search(goal) and (GAME.search(goal) or scene and any(name <= set(cut(goal)) for name in scene)))


def opened(names):
    """The scene that is open now, by the names of its nodes. Everyday words among them say nothing."""
    global scene
    scene = {frozenset(w) for n in names if (w := [x for x in cut(n) if not x.isdigit()]) and not set(w) <= COMMON and len("".join(w)) > 3}


class Made(list):
    """The things of one job, in the order in which they came."""
    unsaved = ""                        # the scene that was changed and not saved since
    summary = ""                        # a measured result from a part, after a verified save

    def with_summary(self, say, completed=()):
        """A handoff ends with its receipt. Other parts of a job can add to it."""
        if not self.summary or self.unsaved:
            return say
        if completed and all(step["do"] in PROVEN for step in completed):
            # The planner may have written its ending before the part even ran.
            saved = completed[-1].get("came") or ""
            return saved if self.summary in saved else self.summary
        if self.summary in (say or ""):
            return say
        return (self.summary + " " + (say or "")).strip()

    def note(self, kind, name, **facts):
        facts = {k: v for k, v in facts.items() if v not in (None, "")}
        old = next((x for x in self if (x["kind"], x["name"]) == (kind, name)), None)
        if old:
            old.update(facts)
            return old
        self.append(dict(kind=kind, name=name, at=time.monotonic(), used=False, **facts))
        del self[:-MOST]
        return self[-1]

    def used(self, path):
        """A later step took this file."""
        name = re.split(r"[\\/]", str(path))[-1].casefold()
        for x in self:
            if x["kind"] == "file" and re.split(r"[\\/]", x["name"])[-1].casefold() == name:
                x["used"] = True

    def file(self, word):
        """The files of this job that he or the planner can mean by this word: its name, or what it was made from."""
        full = lambda t: re.split(r"[\\/]", str(t))[-1].casefold()
        some = [x for x in self if x["kind"] == "file" and x.get("path")]
        want = set(cut(re.sub(r"\.\w{2,5}$", "", str(word))))
        return [x for x in some if full(x["name"]) == full(word)] or [x for x in some if want and want <= set(cut(x["name"])) | set(cut(x.get("of", "")))]


def of(pilot):
    """The list of the job that runs. A job that goes on after a question keeps its own."""
    if not isinstance(getattr(pilot, "made", None), Made):
        pilot.made = Made()
    return pilot.made


def begin(pilot, goes_on):
    if not goes_on or not isinstance(getattr(pilot, "made", None), Made):
        pilot.made = Made()


def heard(pilot, step, back):
    """What our Blender half says it saved. The other parts note theirs themselves."""
    if step.get("do") != "blender" or not isinstance(back, str):
        return
    from pathlib import Path
    for m in SAVED.finditer(str(back)):
        size = SIZE.search(str(back))
        row = of(pilot).note("file", m[1], path=str(Path.home() / "TerpPilot Exports" / m[1]), of=(re.search(r"(?i)copy of ([\w. -]+?),", str(back)) or ["", ""])[1], size=size and size[0].split(", scale")[0])
        if "Y up, -Z forward, bottom centre." in back:
            row["model"] = "Roblox" if m[1].endswith(".gltf") else "Godot"
            row["auto"] = "Sized for a 1.8 metre player." in back
            row["prop"] = "Static prop." in back
            if clips := re.search(r"Rig with ([^.]+)\. ", back):
                row["plays"] = clips[1]
        if row.get("model") == "Roblox":
            of(pilot).used(m[1])      # a checked export is the end, not a request to open Studio
            if studs := re.search(r"Roblox Studio: ([\d.]+) studs tall\.", back):
                of(pilot).summary = f"{m[1]}: {studs[1]} studs tall. Use Studs when importing. Not imported."


def told(pilot):
    """For the planner, with every question of the job."""
    some = of(pilot)
    if not some:
        return ""
    line = lambda x: f"{x['kind']} {x['name']}" + "".join(f", {k} {x[k]}" for k in ("of", "size", "where", "scene", "plays", "does") if x.get(k)) + (", in no scene yet" if x["kind"] == "file" and not x["used"] and x["name"].casefold().endswith((".glb", ".gltf")) else "")
    loose = next((x["name"] for x in some if x["kind"] == "file" and not x["used"] and x["name"].casefold().endswith((".glb", ".gltf"))), "")
    tip = f' From any window: {{"do":"engine","act":"add","kind":"{loose}","scene":true,"to":...,"name":...}}, nothing has to be found or copied before.' if loose and crosses(getattr(pilot, "goal", "")) else ""
    if loose and any(x.get("model") == "Godot" and not x["used"] for x in some):
        tip = ' For placement in his level use {"do":"engine","act":"place_model"} with no other arguments; it saves too.'
    return "\nMade in this job so far, use exactly these names: " + "; ".join(map(line, some)) + "." + tip + (f" {some.unsaved} is not saved." if some.unsaved else "")


def missing(ending, pilot, sent_on):
    """Why this is not the end yet, by the list alone, or nothing. Said once for each state of the job."""
    if ending.get("do") not in ("done", "answer") or pilot.guest:
        return ""
    some = of(pilot)
    goal = str(getattr(pilot, "goal", "") or "")
    key = len(pilot.steps)
    if not some or len(sent_on) > 3 or key in sent_on:
        return ""
    transfer = any(x.get("model") == "Godot" for x in some) and not re.search(r"(?i)\bexport\b", goal)
    if (transfer or crosses(goal)) and (left := [x["name"] for x in some if x["kind"] == "file" and not x["used"] and x["name"].casefold().endswith((".glb", ".gltf"))]):
        return f"{', '.join(left)} was made for the game and is in no scene yet. Bring it in with engine add, scene true, under the node he named. If he did not want that, end the same way again"
    if some.unsaved and not re.search(r"(?i)\b(?:do not|don['\u2019]?t|without) sav", goal):
        return f'{some.unsaved} is changed but not saved, so the game does not have it yet: {{"do":"engine","act":"save"}}, then end the same way again'
    return ""


PLACE = re.compile(r"(?i)\b(?:next to|beside|near(?: to)?|close to|behind|(?:left|right) of|above|below|under(?:neath)?|on top of|in front of|between)\s+(?:the |my |a |that )?\w+(?:\s+(?!and\b|so\b|but\b|then\b|with\b|at\b|in\b)\w+)?")


def spoken_of(goal):
    """The words of what he wants something done to. "Next to the barrel" is a place, and nothing happens to the barrel."""
    return {x for w in cut(PLACE.sub(" ", str(goal or ""))) for x in (w, w.rstrip("s"))}


def spared(goal):
    """The words of what he wants left alone."""
    return [set(cut(m["what"])) - {"the", "a", "it", "as", "is", "they", "are", "alone", "where", "that", "this", "my", "in", "to", "and"} for m in SPARED.finditer(str(goal or ""))]
