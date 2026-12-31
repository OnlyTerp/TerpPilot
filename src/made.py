"""What one job has made so far and where it lies: files, copies in a project, nodes of a scene, each by the name the next step has to use.

A job over several programs breaks where one step hands to the next: a name that was guessed, a size from memory, another file that sounds like it. So whatever a part makes is written down
here by the part itself, the planner is told that list with every question, and the end is held against it: a model that no scene took, a scene that was changed and not saved.

It is only a list of facts of this one job, kept in memory. It gives leave for nothing.
"""
import re
import time

from pc import Trouble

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
root = ""                           # the name of the open scene itself, also an everyday word such as Stage
away = False                        # is another program in front, such as Blender or a folder, while his one game editor stands behind it
asked = ""                          # for which order that was looked up
scene = set()                       # the names in the scene that is open in his game editor, each as its words. Engine keeps them, and they are only compared with


def crosses(goal):
    """Does this bring something of his into a game? Such a job is told the steps of the editor in whatever window it stands.
    "Use the bounce sound for when the Hero jumps" names no game, but Hero stands in the scene that is open."""
    goal = str(goal or "")
    return bool((away or OUTSIDE.search(goal)) and (GAME.search(goal) or scene and any(name <= set(cut(goal)) for name in scene)
                                                   or away and root and re.search(rf"(?i)\b(?:in|into|inside|on|onto|under|to)(?: (?:the|my|our|this))? {re.escape(root)}\b", goal)))


def into_game(goal):
    """For a step of Blender itself: that one is outside already, whichever window stands in front. "Put the kite next to KiteA", said in the game editor, names no other program."""
    goal = str(goal or "")
    return crosses(goal) or bool(scene and (GAME.search(goal) or any(name <= set(cut(goal)) for name in scene)))


MIND = re.compile(r"(?i)\W*(?:oh |ah |hm+ |um+ |and |but )?(?:actually|no\b|wait|sorry|hold on|scratch that|on second thoughts?|make (?:it|that|the)|let['\u2019]?s make|instead|rather|change (?:it|that))\b")


def corrects(goal, more):
    """He went on while such a job runs, "Actually, make it 1.5 metres tall": that is his order now, as what he said first is.
    What cannot be taken back is asked about, as words.adds has it."""
    import words
    return bool(MIND.match(more)) and not words.DEED.search(more) and crosses(goal)


def opened(names, other=False, goal="", top=""):
    """The scene that is open now, by the names of its nodes. Everyday words among them say nothing. other: he is in another program."""
    global scene, away, asked, root
    root = " ".join(w for w in cut(top) if not w.isdigit())
    asked = goal
    away = other and bool(names)
    scene = {frozenset(w) for n in names if (w := [x for x in cut(n) if not x.isdigit()]) and not set(w) <= COMMON and len("".join(w)) > 3}


class Made(list):
    """The things of one job, in the order in which they came."""
    clean = False                       # had the scene nothing unsaved of his when this job changed it first
    sent = False                        # was the planner sent from a script to the step of Blender already
    last = None                         # the node the last change was about, and its kind
    kept = False                        # was the planner told that a copy goes into the game and his Blender scene stays as it is
    step = 0                            # where the history of the scene stood after the last change of this job
    sent_back = False                   # was the planner told that the game does not have what he changed in Blender
    unsaved = ""                        # the scene that was changed and not saved since
    summary = ""                        # a measured result from a part, after a verified save

    def __init__(self, *some):
        super().__init__(*some)
        self.said = 0                   # how much he had said when a thing was made, in letters of his order: see since()
        self.edits = []                 # what was changed in Blender itself: when, and the object by its name if Blender said it
        self.ranges = set()             # the sheets for which the planner was told once that a later range replaces the first
        self.copies = {}                # new project files only, including imports that Godot refused

    def disclose(self, result):
        """Last of all, even when the final review replaces the planner's words."""
        if not self.copies:
            return
        names = [uri.removeprefix("res://") for path, uri in self.copies.items() if path.is_file()]
        if names:
            receipt = "Copies in the project: " + ", ".join(names) + "."
            say = result.get("say") or ""
            if receipt not in say:
                result["say"] = (receipt + " " + say if result.get("status") == "ask" else say + " " + receipt).strip()
            if result.get("status") == "stopped":
                result["report"] = True

    def with_summary(self, say, completed=()):
        """A handoff ends with its receipt. Other parts of a job can add to it."""
        if self.unsaved:
            return say
        if self.summary and completed and all(step["do"] in PROVEN for step in completed):
            # The planner may have written its ending before the part even ran.
            saved = completed[-1].get("came") or ""
            say = saved if self.summary in saved else self.summary
        elif self.summary and self.summary not in (say or ""):
            say = (self.summary + " " + (say or "")).strip()
        for row in self:
            if span := row.get("frame_span"):
                first, last = span
                frames = f"frames {first} to {last}" if first != last else f"frame {first}"
                sentence = f"For {row['name']}, I used {frames}."
                if sentence not in (say or ""):
                    say = ((say or "") + " " + sentence).strip()
        return say

    def note(self, kind, name, **facts):
        facts = {k: v for k, v in facts.items() if v not in (None, "")} | dict(said=self.said)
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
    pilot.made.said = len(str(getattr(pilot, "goal", "") or ""))
    return pilot.made


def since(pilot, row):
    """What he added to his order after this was made. A later step takes the place of an earlier one only for that: "a barrel by the door and a barrel by the window" are two."""
    return str(getattr(pilot, "goal", "") or "")[row.get("said", 0):].strip()


class Before:
    """The last thing the job before this one did: what "that" is when he says "that looks too big"."""
    def __init__(self, step, node, kind):
        self.do, self.node, self.kind = step.get("do"), node, kind
        self.words = str(step.get("words") or "")
        self.at = time.monotonic()
        self.brief = " ".join(str(step.get("came") or {k: v for k, v in step.items() if k in ("do", "act", "words", "of", "on", "to", "name", "kind", "value", "text")}).split())[:300]


LOOKS_ONLY = {"look", "scroll", "more", "peek", "window", "tab", "say", "plan", "sys", "web", "undo"}
KEEPS_ONLY = {"save", "run", "stop", "get", "find", "list", "read", "uses", "layers", "error", "selected"}


def over(pilot):
    """A new request begins, and the steps of the one before are still there. One that only looked, asked or saved leaves "that" as it was."""
    if pilot.guest:
        return
    if late := only_in_blender(pilot):
        pilot.apart = time.monotonic(), late[0]
    elif any(x["kind"] == "file" and x["used"] and x.get("of") == (getattr(pilot, "apart", None) or (0, ""))[1] for x in of(pilot)):
        pilot.apart = None                  # the game has it now
    did = [s for s in getattr(pilot, "steps", None) or () if s.get("do") not in LOOKS_ONLY and s.get("act") not in KEEPS_ONLY and not re.match(r"(?i)\s*(?:list|check)\b", str(s.get("words") or ""))]
    if did:
        last = getattr(of(pilot), "last", None) if did[-1].get("do") == "engine" else None
        pilot.lastly = Before(did[-1], *(last or ("", "")))


def before(pilot):
    was = getattr(pilot, "lastly", None)
    return was if was and time.monotonic() - was.at < 900 and not pilot.guest else None


def begin(pilot, goes_on, goal="", window=None):
    if not goes_on or not isinstance(getattr(pilot, "made", None), Made):
        pilot.made = Made()
    engine = (getattr(getattr(pilot, "host", None), "addons", None) or {}).get("engine")
    if goal and asked != goal and not pilot.guest and hasattr(engine, "scan"):       # another part had the first word on it, and then nobody has looked
        engine.scan(goal, window)


def media_sources(step):
    """Explicit media inputs of a pending editor step. Read-only lookup needs no guessed names."""
    sources = []
    for item in step["steps"] if step.get("act") == "each" else [step]:
        act = item.get("act")
        if act == "when":
            play = item.get("play") or item.get("sound") or []
            if not isinstance(play, list):
                play = [play]
            if len(play) <= 32:
                sources.extend((name, "sound") for name in play)
        elif act == "animate" and item.get("file"):
            sources.append((item["file"], "picture"))
        elif act == "set" and item.get("of") == "stream" and str(item.get("to")).casefold().endswith((".wav", ".ogg", ".mp3")):
            sources.append((item["to"], "sound"))
        elif act == "add" and item.get("scene") and str(item.get("kind")).lower().endswith((".gltf", ".glb")):
            sources.append((item["kind"], "model"))
    return sources


def meant(pilot, step):
    """Our Blender half makes a file for a game only if he wants one. "Put it in the arena" says so just where an arena stands in the open scene, and Blender cannot know that.
    The planner cannot claim it by itself."""
    if step.get("do") == "blender" and (part := (getattr(getattr(pilot, "host", None), "addons", None) or {}).get("blender")):
        getattr(part, "real", part).earlier = earlier(pilot)          # a size or a colour from there is his as well
    if step.get("do") == "blender" and isinstance(said := step.get("words"), str) and re.match(r"(?i)\s*export\b.*\bcopy\b.*\bas glb\b", said):
        bare = re.sub(r"(?i) for godot\b", "", said)
        step["words"] = re.sub(r"(?i)\bas glb\b", "as glb for godot", bare, count=1) if not pilot.guest and into_game(f"{earlier(pilot)} {getattr(pilot, 'goal', '')}") else bare
    elif step.get("do") == "blender" and step.get("words") and not pilot.guest and not of(pilot).kept and into_game(goal := f"{earlier(pilot)} {getattr(pilot, 'goal', '') or ''}".strip()) and not HIS_FILE.search(goal) and not LEAVES_IT.match(str(step["words"])):
        of(pilot).kept = not GAME.search(goal)          # only a name of the open scene says that it is about the game: then he may mean Blender after all, and the second try goes through
        raise Trouble("the game gets a copy, his Blender scene stays: " + copy_step(goal) + (". If he means his Blender file, send it again" if of(pilot).kept else ""))


def heard(pilot, step, back):
    """What our Blender half says it saved. The other parts note theirs themselves."""
    if step.get("do") != "blender" or not isinstance(back, str):
        return
    from pathlib import Path
    part = (getattr(getattr(pilot, "host", None), "addons", None) or {}).get("blender")
    if thing := getattr(getattr(part, "real", part), "touched", ""):
        of(pilot).edits.append((time.monotonic(), thing))
    for m in SAVED.finditer(str(back)):
        size = SIZE.search(str(back))
        row = of(pilot).note("file", m[1], path=str(Path.home() / "TerpPilot Exports" / m[1]), of=(re.search(r"(?i)copy of ([\w. -]+?),", str(back)) or ["", ""])[1], size=size and size[0].split(", scale")[0])
        if "Y up, -Z forward, bottom centre." in back:
            row["model"] = "Roblox" if m[1].endswith(".gltf") else "Godot"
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
        import taste
        at, name = getattr(pilot, "apart", None) or (0, "")
        if name and not pilot.guest and time.monotonic() - at < 900 and crosses(getattr(pilot, "goal", "")):
            return (f'\n"It" can be {name}, which he changed in the open Blender a moment ago. The game does not have that, and what stands there counts, no file has to be saved first: '
                    f'{{"do":"blender","words":"export a copy of {name} as glb"}}, then engine add, which puts it in the place of the older one after his yes.')
        return taste.planner(getattr(pilot, "goal", ""), (was := before(pilot)) and was.brief) if not pilot.steps else ""
    line = lambda x: f"{x['kind']} {x['name']}" + "".join(f", {k} {x[k]}" for k in ("of", "size", "where", "scene", "plays", "does") if x.get(k)) + (", in no scene yet" if x["kind"] == "file" and not x["used"] and x["name"].casefold().endswith((".glb", ".gltf")) else "")
    loose = next((x["name"] for x in some if x["kind"] == "file" and not x["used"] and x["name"].casefold().endswith((".glb", ".gltf"))), "")
    tip = f' From any window: {{"do":"engine","act":"add","kind":"{loose}","scene":true,"to":...,"name":...}}, nothing has to be found or copied before.' if loose and crosses(getattr(pilot, "goal", "")) else ""
    if loose and any(x.get("model") == "Godot" and not x["used"] for x in some):
        tip = ' For placement in his level use {"do":"engine","act":"place_model"} with no other arguments; it saves too.'
    return "\nMade in this job so far, use exactly these names: " + "; ".join(map(line, some)) + "." + tip + (f" {some.unsaved} is not saved." if some.unsaved else "")


def blind(pilot):
    """Was all of it done inside Godot or Blender? Their windows draw themselves and show no text, so a check of what stands there can never hold. What the program answered is the proof."""
    app = str(getattr(pilot.window, "app", "") or "").casefold()
    did = [s["do"] for s in pilot.steps if s["do"] not in ("look", "scroll", "more", "peek", "window", "sys")]
    return bool(did) and all(x in PROVEN for x in did) and app.startswith(("godot", "blender"))


def missing(ending, pilot, sent_on):
    """Why this is not the end yet, by the list alone, or nothing. Said once for each state of the job."""
    if ending.get("do") not in ("done", "answer") or pilot.guest:
        return ""
    some = of(pilot)
    goal = str(getattr(pilot, "goal", "") or "")
    key = len(pilot.steps)
    if len(sent_on) > 3 or key in sent_on:
        return ""
    if crosses(goal) and not HIS_FILE.search(goal) and (late := only_in_blender(pilot)) and not some.sent_back:
        some.sent_back = True
        return (f"{late[0]} was changed in Blender only, and the game does not have that. With Blender in front {{\"do\":\"blender\",\"words\":\"export a copy of {late[0]} as glb\"}}, then engine add with that file under the place he named, "
                "and save. If his words are about Blender alone, end the same way again")
    if not some:
        return ""
    transfer = any(x.get("model") == "Godot" for x in some) and not re.search(r"(?i)\bexport\b", goal)
    if (transfer or crosses(goal)) and (left := [x["name"] for x in some if x["kind"] == "file" and not x["used"] and x["name"].casefold().endswith((".glb", ".gltf"))]):
        return f"{', '.join(left)} was made for the game and is in no scene yet. Bring it in with engine add, scene true, under the node he named. If he did not want that, end the same way again"
    if some.unsaved and not (holds(goal) and not re.search(r"(?i)\b(?:and|then) save (?:it|that|the (?:scene|level|game)|everything)\b", goal)):
        return f'{some.unsaved} is changed but not saved, so the game does not have it yet: {{"do":"engine","act":"save"}}, then end the same way again'
    return ""


def scripted(pilot, script, since=0.0):
    """A script for Blender ran. What it left in the exports since then is of this job, as what our own half saves. If it saved his file, the objects that it takes by name were changed."""
    from pathlib import Path
    out = Path.home() / "TerpPilot Exports"
    for f in [*out.glob("*.*"), *out.glob("*/*.*")] if since and out.is_dir() else ():
        if f.suffix.casefold() in (".glb", ".gltf", ".fbx", ".obj") and f.is_file() and f.stat().st_mtime >= since:
            of(pilot).note("file", f.relative_to(out).as_posix(), path=str(f), of=f.stem)
    if re.search(r"\bsave(?:_as)?_mainfile\b", script):
        of(pilot).edits += [(time.monotonic(), name) for name in dict.fromkeys(re.findall(r"\bobjects(?:\.get\(|\[)\s*[\"']([^\"']{1,63})[\"']", script))]


def only_in_blender(pilot):
    """The objects that this job changed in Blender since the game got its copy, newest first."""
    some = of(pilot)
    if not some.edits or pilot.guest:
        return []
    sent = {str(x.get("of")): x["at"] for x in some if x["kind"] == "file" and x["used"] and x.get("of")}
    return list(dict.fromkeys(name for at, name in reversed(some.edits) if at > sent.get(name, 0)))


HOLDS = re.compile(r"(?i)\b(?:un)?sav\w*|\bstor(?:e|ed|ing)\b|\b(?:ask|check with|tell|show|wait for) me\b|\bbefore (?:you|anything|it)\b|\bfirst look|\blook at (?:it|that) (?:first|before)\b|\bpreview\b|\b(?:just|only) (?:to )?(?:try|test|see|look)\b|\btry (?:it )?out\b|\btempor\w+|\bfor (?:a moment|now)\b|\b(?:take|put) (?:it|that|them|this) (?:back|out|away)\b|\bundo\b|\bspeicher\w*|\bguard\w*|\benregistr\w*|\bsalv\w*")


def holds(goal):
    """Does he say anything himself about saving, or that it is only a try? Then nothing is saved on the strength of the job."""
    return bool(HOLDS.search(str(goal or "")))


def earlier(pilot):
    """What he had asked for before he answered a question of ours, oldest first. The answer goes on with it, also where it is a whole sentence and so an order by itself."""
    import mandate
    return "" if pilot.guest else " ".join(reversed(mandate.answered(str(getattr(pilot, "order", "") or ""), getattr(pilot, "talk", ()) or ())))


def saves(pilot, step):
    """Is saving part of what he ordered? He wants something of his in the game, this job put it into the open scene, and nothing unsaved of his own goes along with it."""
    some, engine = of(pilot), (getattr(getattr(pilot, "host", None), "addons", None) or {}).get("engine")
    return bool(step.get("do") == "engine" and not step.get("all_scenes") and some.unsaved and some.clean and not pilot.guest and crosses(his := f"{earlier(pilot)} {getattr(pilot, 'order', '')}")
                and not holds(f"{his} {getattr(pilot, 'goal', '')}") and hasattr(engine, "only_ours") and engine.only_ours())


def behind(pilot):
    """One sentence at the end, when what he changed in Blender is in his game as well, in its old form."""
    late = only_in_blender(pilot)
    engine = (getattr(getattr(pilot, "host", None), "addons", None) or {}).get("engine")
    try:
        late = late and engine.exported(late)
    except Exception:                           # no editor answers, and this is only a remark
        return ""
    return f'The game still has the old {late[0]}. Say "put it in the game" to change it there.' if late else ""


def blender_open(host):
    """Does his Blender stand open, with our half reachable? Then what he sees there counts, not the file on the disk."""
    if "blender" not in (getattr(host, "addons", None) or {}):
        return False
    try:
        return any(str(x.get("app_name", "")).casefold() == "blender.exe" for x in host.desktop.windows())
    except Exception:
        return False


LIKE = re.compile(r"(?i)\b(?:same (?:height|size|width|length|depth)|as (?:tall|high|big|large|wide|long|deep|small) as|match\w*|equal\w*)\b")


def copy_step(goal):
    """The step for a copy. "The same height as the blue ball" is a number that Blender knows and he did not say."""
    return COPY if not LIKE.search(goal) else '{"do":"blender","words":"export a copy of NAME 0.8 meters tall as glb"}, the number as "list the objects" gives it'


def past_blender(host, args, script):
    """Why this script for Blender without a window does not run in a job over two programs, or nothing. It would read the file on the disk, which may be older than what he sees,
    and one that saves writes over the file he has open. The first try is sent to the step for it; what that step cannot do may still go by script."""
    pilot = host.terppilot
    goal = f"{earlier(pilot)} {getattr(pilot, 'goal', '')}"
    if not any(str(a) == "-P" or str(a).startswith("--python") for a in args) or not into_game(goal) or not blender_open(host):
        return ""
    if re.search(r"\bsave(?:_as)?_mainfile\b", script):
        return "that script writes over the file he has open in Blender. A copy is enough: " + copy_step(goal)
    if BESIDE.search(script) and "TerpPilot Exports" not in script and not WANTS_FILE.search(goal):
        from pathlib import Path
        return f"that script leaves a file beside his. Write it to {(Path.home() / 'TerpPilot Exports').as_posix()}, or use the step: export a copy of NAME as glb"
    some = of(pilot)
    if not some.sent:
        some.sent = True
        return "Blender is open, and what counts is there. " + copy_step(goal)
    return ""


BESIDE = re.compile(r"\bexport_(?:scene|mesh)\b|\bwm\.\w+_export\b|\bwrite_still\b|\bsave_render\b|\bshutil\.(?:copy\w*|move)\b|\bos\.(?:rename|replace)\b")
WANTS_FILE = re.compile(r"(?i)\b(?:export|save|keep|write|store)\b[^.;!?]*\b(?:glb|gltf|fbx|obj|file|copy|backup|folder|desktop|documents|downloads)\b")
LEAVES_IT = re.compile(r"(?i)\s*(?:export|list|show|tell|check|inspect|render|preview|what|which|how|undo|switch|(?:front|back|top|bottom|left|right) view|build|create|design|sculpt|model|generate|add|make (?:me )?(?:an?|some|two|three|\d+))\b")
COPY = '{"do":"blender","words":"export a copy of NAME 1.5 meters tall as glb"}, size or colour as he said'
HIS_FILE = re.compile(r"(?i)^\W*(?:(?:and|now|ok(?:ay)?|please|hey|so|then)\W+)*in (?:my |the )?blender\b|\b(?:just|only) in (?:my |the )?blender\b|\b(?:change|edit|keep|save)\b[^.;!?]*\bblender (?:file|scene)\b|\b(?:make|scale|resize|shrink|paint|colou?r|rotate|turn|rename|bevel) (?!sure)(?:(?!\b(?:made|built|modell?ed|drew|have)\b)[^.;!?])*\bin (?:my |the )?blender\b")          # "In Blender, make the teddy bigger"
PLACE = re.compile(r"(?i)\b(?:next to|beside|near(?: to)?|close to|behind|(?:left|right) of|above|below|under(?:neath)?|on top of|in front of|between)\s+(?:the |my |a |that )?\w+(?:\s+(?!and\b|so\b|but\b|then\b|with\b|at\b|in\b)\w+)?")


def spoken_of(goal):
    """The words of what he wants something done to. "Next to the barrel" is a place, and nothing happens to the barrel."""
    return {x for w in cut(PLACE.sub(" ", str(goal or ""))) for x in (w, w.rstrip("s"))}


def spared(goal):
    """The words of what he wants left alone."""
    return [set(cut(m["what"])) - {"the", "a", "it", "as", "is", "they", "are", "alone", "where", "that", "this", "my", "in", "to", "and"} for m in SPARED.finditer(str(goal or ""))]
